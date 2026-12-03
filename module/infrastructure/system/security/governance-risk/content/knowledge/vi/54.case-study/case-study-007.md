# Board reporting

## Tình huống: Báo cáo rủi ro an toàn thông tin cho Hội đồng quản trị

Tình huống dưới đây mô phỏng cách một doanh nghiệp tổng hợp thông tin quản trị rủi ro an toàn thông tin thành báo cáo cho Hội đồng quản trị (HĐQT). Mục tiêu là giúp HĐQT hiểu các rủi ro có thể ảnh hưởng đến chiến lược, khách hàng, dịch vụ và nghĩa vụ của tổ chức; đánh giá mức độ hiệu quả của kiểm soát; xem xét xu hướng; và đưa ra quyết định về khẩu vị rủi ro, nguồn lực hoặc mức chấp nhận rủi ro.

Toàn bộ tên doanh nghiệp, số liệu, ngưỡng và sự kiện trong case study là giả định phục vụ học tập. Khi áp dụng thực tế, tổ chức cần thay bằng dữ liệu đã được xác minh, khẩu vị rủi ro được phê duyệt và quy định báo cáo của mình.

## 1. Bối cảnh doanh nghiệp

Công ty Sao Việt là một doanh nghiệp giả định cung cấp nền tảng phần mềm quản lý đơn hàng và dữ liệu khách hàng cho các doanh nghiệp vừa và nhỏ. Nền tảng chạy trên hạ tầng cloud, tích hợp với cổng thanh toán, dịch vụ email, nhà cung cấp hỗ trợ khách hàng và một số API của đối tác.

Doanh nghiệp có ba dịch vụ quan trọng:

- **Nền tảng đơn hàng:** tiếp nhận, xử lý và cập nhật trạng thái đơn hàng cho khách hàng doanh nghiệp.
- **Quản lý hồ sơ khách hàng:** lưu thông tin liên hệ, cấu hình tài khoản và lịch sử tương tác.
- **Tích hợp đối tác:** trao đổi dữ liệu đơn hàng và trạng thái giao dịch với các hệ thống bên ngoài.

Sự gián đoạn kéo dài có thể khiến khách hàng không thể xử lý đơn, chậm giao hàng, mất khả năng tra cứu thông tin và tăng khối lượng hỗ trợ. Việc dữ liệu bị tiết lộ hoặc sửa đổi trái phép có thể gây thiệt hại cho khách hàng, phát sinh nghĩa vụ hợp đồng và làm suy giảm niềm tin.

Ban điều hành chịu trách nhiệm vận hành hằng ngày. HĐQT giám sát chiến lược, mức chấp nhận rủi ro, năng lực quản trị và những vấn đề vượt thẩm quyền điều hành. Ủy ban rủi ro hỗ trợ HĐQT xem xét các vấn đề chuyên sâu giữa các kỳ họp.

## 2. Yêu cầu của HĐQT

Sau một số thay đổi nền tảng và mở rộng dịch vụ, HĐQT yêu cầu báo cáo quý phải trả lời được sáu câu hỏi:

1. Những rủi ro an toàn thông tin nào có thể ảnh hưởng đáng kể đến mục tiêu kinh doanh?
2. Rủi ro nào đang vượt khẩu vị hoặc có xu hướng xấu đi?
3. Các kiểm soát trọng yếu có thực sự hoạt động và có bằng chứng không?
4. Sự cố, phát hiện kiểm toán và ngoại lệ đang thay đổi như thế nào?
5. Ban điều hành đang xử lý vấn đề gì, ai chịu trách nhiệm và khi nào hoàn tất?
6. HĐQT cần đưa ra quyết định hoặc yêu cầu giám sát nào?

HĐQT không yêu cầu xem toàn bộ log, danh sách lỗ hổng hay từng ticket vận hành. Những dữ liệu này là đầu vào để quản lý phân tích. Báo cáo cấp HĐQT cần chuyển chúng thành tác động, xu hướng, mức độ vượt ngưỡng, lựa chọn xử lý và quyết định cần thiết.

## 3. Phạm vi và nguyên tắc lập báo cáo

Giám đốc An toàn thông tin (CISO) phối hợp với bộ phận GRC, chủ sở hữu rủi ro, công nghệ, vận hành, quyền riêng tư, pháp chế và quản lý nhà cung cấp để chuẩn bị báo cáo. Phạm vi quý giả định gồm:

- ba dịch vụ quan trọng nêu trên;
- các tài sản cloud và ứng dụng hỗ trợ dịch vụ;
- dữ liệu khách hàng và dữ liệu đơn hàng;
- kiểm soát IAM, vulnerability management, backup, logging, change management và third-party risk;
- sự cố, ngoại lệ, phát hiện và hành động khắc phục trong kỳ.

Báo cáo áp dụng các nguyên tắc:

- **Tập trung vào tác động:** diễn giải rủi ro bằng ảnh hưởng đến khách hàng, dịch vụ, dữ liệu, tài chính, pháp lý và uy tín.
- **Nêu rõ khẩu vị:** so sánh rủi ro còn lại với ngưỡng đã được phê duyệt.
- **Phân biệt dữ kiện và nhận định:** chỉ rõ số liệu đã xác minh, ước tính, giả định và điểm chưa chắc chắn.
- **Không che khoảng trống dữ liệu:** nêu rõ phạm vi chưa được đo hoặc bằng chứng còn thiếu.
- **Gắn trách nhiệm và hành động:** mỗi vấn đề trọng yếu có risk owner, control owner, mốc thời gian và cơ chế chuyển cấp.
- **Yêu cầu quyết định cụ thể:** nêu HĐQT cần phê duyệt, yêu cầu hoặc ghi nhận điều gì.

## 4. Dữ liệu đầu vào

Nhóm GRC thu thập dữ liệu từ các nguồn đã được phân công. Bảng sau mô tả ví dụ về dữ liệu và cách sử dụng.

| Nguồn | Dữ liệu đầu vào | Cách dùng trong báo cáo |
|---|---|---|
| Risk register | Kịch bản, điểm rủi ro, owner, khẩu vị, kế hoạch xử lý | Chọn rủi ro trọng yếu và xác định xu hướng |
| Control inventory | Mục tiêu, phạm vi, owner, tần suất, trạng thái | Đánh giá độ bao phủ và sức khỏe kiểm soát |
| Control testing | Mẫu kiểm tra, kết quả, phát hiện, bằng chứng | Xác minh thiết kế và vận hành |
| Incident register | Sự cố, mức độ, tác động, nguyên nhân, hành động | Nhận diện sự kiện đã xảy ra và bài học |
| Vulnerability platform | Lỗ hổng, tài sản, mức nghiêm trọng, thời hạn xử lý | Đánh giá mức phơi bày và backlog |
| IAM/PAM | Tài khoản đặc quyền, MFA, quyền, kết quả rà soát | Đánh giá rủi ro truy cập |
| Backup/DR | Job backup, restore test, RTO/RPO và lỗi | Đánh giá khả năng phục hồi |
| Third-party register | Nhà cung cấp trọng yếu, đánh giá, ngoại lệ, sự cố | Đánh giá rủi ro chuỗi cung ứng |
| Audit/finding tracker | Phát hiện, mức độ, nguyên nhân, hạn khắc phục | Theo dõi vấn đề độc lập và hành động |
| Finance/business data | Chi phí, dịch vụ, khách hàng, tác động hoạt động | Chuyển vấn đề kỹ thuật thành tác động kinh doanh |

Mỗi nguồn có người chịu trách nhiệm, thời điểm chốt dữ liệu và quy tắc xác minh. Nếu dữ liệu từ một công cụ chưa bao phủ một môi trường hoặc một đơn vị, phạm vi thiếu phải được ghi trong báo cáo. Không được suy luận rằng không có phát hiện đồng nghĩa không có rủi ro.

## 5. Kiểm tra dữ liệu trước khi tổng hợp

Trước khi đưa số liệu vào báo cáo, nhóm GRC thực hiện các bước:

1. Đối chiếu phạm vi tài sản với inventory và danh sách dịch vụ quan trọng.
2. Kiểm tra mã rủi ro, mã kiểm soát, owner và quan hệ liên kết.
3. Kiểm tra kỳ dữ liệu, thời điểm cập nhật và nguồn chính thức.
4. Phát hiện bản ghi trùng, thiếu, quá hạn hoặc trạng thái không nhất quán.
5. Đối chiếu kết quả dashboard với bằng chứng nguồn hoặc mẫu kiểm tra.
6. Xác nhận các phát hiện trọng yếu với owner và nhóm chuyên môn.
7. Ghi rõ giả định, điểm chưa xác minh và giới hạn của dữ liệu.

Ví dụ, tỷ lệ MFA cần có mẫu số là số tài khoản đặc quyền thuộc phạm vi, không phải tổng số người dùng trong thư mục định danh. Tỷ lệ backup thành công cần được phân biệt với tỷ lệ dịch vụ có thể khôi phục, vì job backup chạy thành công không chứng minh dữ liệu và ứng dụng đã được khôi phục đúng.

## 6. Khẩu vị rủi ro và phương pháp xếp hạng

Trong tình huống này, HĐQT đã phê duyệt nguyên tắc rằng rủi ro an toàn thông tin còn lại đối với dịch vụ quan trọng cần ở mức thấp hoặc trung bình. Điểm từ 10 trở lên trên thang 5x5 phải được chuyển cấp để xem xét kế hoạch xử lý và quyết định. Đây là ngưỡng minh họa của case study, không phải chuẩn chung.

Nhóm GRC sử dụng điểm khả năng xảy ra và tác động từ 1 đến 5. Điểm rủi ro bằng khả năng xảy ra nhân với tác động. Cách chấm điểm cần có mô tả định tính và được áp dụng nhất quán; phép nhân chỉ hỗ trợ phân loại, không thay thế phân tích kịch bản.

| Điểm | Khả năng xảy ra | Tác động |
|---|---|---|
| 1 | Hiếm | Không đáng kể |
| 2 | Ít khả năng | Hạn chế |
| 3 | Có thể xảy ra | Đáng kể |
| 4 | Nhiều khả năng | Nghiêm trọng |
| 5 | Gần như chắc chắn hoặc đã có xu hướng rõ | Rất nghiêm trọng |

Phân loại minh họa:

| Điểm tổng | Mức | Cách xử lý |
|---|---|---|
| 1–4 | Thấp | Quản lý theo quy trình thông thường |
| 5–9 | Trung bình | Theo dõi theo chu kỳ và duy trì kiểm soát |
| 10–14 | Cao | Có kế hoạch xử lý, owner và thời hạn; báo cáo Ủy ban rủi ro |
| 15–25 | Rất cao | Chuyển cấp khẩn, xem xét biện pháp tức thời và quyết định cấp cao |

Điểm rủi ro vốn có phản ánh kịch bản trước khi tính hiệu lực kiểm soát. Điểm rủi ro còn lại phản ánh mức rủi ro sau khi xem xét kiểm soát đang hoạt động và có bằng chứng. Không giảm điểm chỉ vì một hành động đã được đề xuất hoặc một công cụ đã được mua.

## 7. Danh mục rủi ro trọng yếu

Sau khi đối chiếu risk register, nhóm GRC chọn năm kịch bản có tác động đáng kể đến các dịch vụ quan trọng. Điểm số dưới đây là ví dụ giả định cho kỳ báo cáo.

| Mã | Kịch bản rủi ro | Rủi ro vốn có | Rủi ro còn lại | So với khẩu vị | Xu hướng |
|---|---|---:|---:|---|---|
| R-01 | Ransomware hoặc phá hoại làm gián đoạn nền tảng đơn hàng | 20 (4x5) | 12 (3x4) | Vượt ngưỡng | Tăng |
| R-02 | Tài khoản đặc quyền bị chiếm quyền và lạm dụng | 20 (4x5) | 8 (2x4) | Trong ngưỡng | Ổn định |
| R-03 | Nhà cung cấp cloud hoặc dịch vụ dùng chung bị gián đoạn | 16 (4x4) | 12 (3x4) | Vượt ngưỡng | Tăng |
| R-04 | Dữ liệu khách hàng bị lộ do cấu hình hoặc chia sẻ sai | 15 (3x5) | 10 (2x5) | Vượt ngưỡng | Ổn định |
| R-05 | Lỗ hổng nghiêm trọng bị khai thác trên hệ thống hướng Internet | 16 (4x4) | 9 (3x3) | Trong ngưỡng, sát giới hạn | Giảm nhẹ |

Ba rủi ro R-01, R-03 và R-04 đang vượt ngưỡng chuyển cấp. R-05 nằm trong ngưỡng nhưng cần theo dõi vì backlog bản vá chưa đạt mục tiêu. R-02 có điểm còn lại thấp hơn ngưỡng, song vẫn cần duy trì kiểm soát đặc quyền và rà soát ngoại lệ.

### Phân tích từng rủi ro

**R-01 – Gián đoạn do ransomware hoặc phá hoại.** Nền tảng đơn hàng phụ thuộc vào ứng dụng, cơ sở dữ liệu, danh tính, cloud và bản sao lưu. Kiểm soát hiện có gồm EDR, phân đoạn mạng, backup, giám sát và kế hoạch DR. Rủi ro còn lại ở mức 12 do một dịch vụ quan trọng chưa hoàn tất kiểm thử khôi phục đầu cuối và một số quyền quản trị chưa được rà soát đúng hạn. Ban điều hành cần hoàn tất restore test, xác minh tính độc lập của bản sao và kiểm tra quy trình cô lập.

**R-02 – Chiếm quyền tài khoản đặc quyền.** MFA, PAM, phê duyệt quyền và giám sát đăng nhập đã giảm đáng kể khả năng xảy ra. Tuy nhiên, còn bốn tài khoản đặc quyền chưa đáp ứng MFA theo chuẩn nội bộ; các tài khoản này đang được kiểm soát bằng biện pháp chuyển tiếp có thời hạn. Cần loại bỏ ngoại lệ hoặc chứng minh biện pháp thay thế hoạt động trước khi hết hạn.

**R-03 – Gián đoạn nhà cung cấp cloud hoặc dịch vụ dùng chung.** Các dịch vụ quan trọng phụ thuộc vào một số thành phần cloud, DNS và dịch vụ định danh. Phương án dự phòng đã có nhưng chưa được kiểm thử đầy đủ trong kịch bản nhiều phụ thuộc cùng suy giảm. Rủi ro còn lại là 12. Ban điều hành cần trình bày phương án giảm tập trung, kiểm thử failover và xác nhận trách nhiệm phối hợp với nhà cung cấp.

**R-04 – Lộ dữ liệu khách hàng.** Rủi ro đến từ cấu hình lưu trữ, quyền chia sẻ, API và tài khoản hỗ trợ. Kiểm soát phân loại, mã hóa, rà soát quyền và giám sát xuất dữ liệu đã được triển khai nhưng bằng chứng rà soát của một số tích hợp đối tác chưa đầy đủ. Cần hoàn tất đánh giá quyền truy cập, rà soát luồng dữ liệu và xác minh điều kiện chia sẻ.

**R-05 – Khai thác lỗ hổng.** Quét lỗ hổng và quy trình vá lỗi đã hoạt động, nhưng tỷ lệ khắc phục trong SLA thấp hơn mục tiêu. Rủi ro còn lại là 9, gần ngưỡng chuyển cấp. Cần ưu tiên tài sản hướng Internet, lỗ hổng có khả năng khai thác và hệ thống hỗ trợ dịch vụ trọng yếu.

## 8. Sức khỏe kiểm soát trọng yếu

Nhóm GRC tổng hợp các chỉ số kiểm soát từ hệ thống nguồn. Mục tiêu là cho thấy liệu biện pháp đang giảm rủi ro có hoạt động trong phạm vi cần thiết hay không.

| Kiểm soát / chỉ số | Kết quả kỳ này | Mục tiêu | Đánh giá | Ý nghĩa đối với rủi ro |
|---|---:|---:|---|---|
| MFA cho tài khoản đặc quyền | 196/200 = 98% | 100% | Cần cải thiện | Còn 4 tài khoản có ngoại lệ, liên quan R-02 |
| Lỗ hổng nghiêm trọng được xử lý trong SLA | 87/100 = 87% | >=95% | Yếu | Backlog làm tăng phơi bày, liên quan R-05 và R-01 |
| Restore test dịch vụ trọng yếu đạt | 9/10 = 90% | 100% | Một phần hiệu quả | Một dịch vụ chưa chứng minh khả năng phục hồi, liên quan R-01 |
| Rà soát quyền đặc quyền đúng kỳ | 94% | 100% | Cần cải thiện | Một số quyền chưa được xác nhận, liên quan R-02 và R-04 |
| Đánh giá nhà cung cấp trọng yếu còn hiệu lực | 8/10 = 80% | 100% | Yếu | Hai nhà cung cấp chưa có hồ sơ đánh giá cập nhật, liên quan R-03 và R-04 |

Kết quả không nên được gộp thành một điểm trung bình duy nhất. Mỗi chỉ số có mẫu số, mức độ trọng yếu và ý nghĩa khác nhau. Ví dụ, 98% MFA có thể trông tốt nhưng bốn tài khoản còn lại đều là tài khoản đặc quyền và cần được xem xét theo mức độ quyền, phạm vi truy cập và biện pháp bù trừ.

### Phát hiện và hành động khắc phục

Trong kỳ, tổ chức có 14 phát hiện mức cao đang mở; 5 phát hiện đã quá hạn và 3 phát hiện lặp lại từ kỳ trước. Trong số này, hai phát hiện liên quan đến kiểm thử khôi phục, hai liên quan đến rà soát quyền và một liên quan đến hồ sơ nhà cung cấp. Các phát hiện còn lại được phân bổ giữa quản lý lỗ hổng và cấu hình cloud.

Ban điều hành đã chỉ định owner và thời hạn cho các phát hiện. Tuy nhiên, các hành động chỉ được xem là hoàn tất sau khi có bằng chứng triển khai và kết quả retest hoặc xác minh độc lập phù hợp. Việc đóng ticket chưa đủ để kết luận kiểm soát đã phục hồi.

## 9. Sự cố và tín hiệu cảnh báo trong kỳ

Incident register ghi nhận bảy sự kiện an toàn thông tin và vận hành có liên quan đến phạm vi báo cáo:

- một lần gián đoạn dịch vụ tích hợp trong 38 phút do lỗi tại một thành phần phụ thuộc của nhà cung cấp; dịch vụ được khôi phục trong ngưỡng tác động đã xác định, nhưng sự kiện cho thấy rủi ro tập trung ở R-03;
- hai cấu hình chia sẻ dữ liệu không phù hợp được phát hiện trong quá trình rà soát trước khi có bằng chứng truy cập trái phép;
- bốn lần đăng nhập bất thường bị hệ thống giám sát phát hiện và chặn, không ghi nhận truy cập thành công trong phạm vi điều tra.

Trong kỳ giả định, chưa xác nhận sự cố làm lộ dữ liệu khách hàng ở mức trọng yếu. Tuy nhiên, không nên diễn giải điều này thành bằng chứng rằng rủi ro dữ liệu bằng không. Các phát hiện cấu hình và thiếu sót rà soát quyền vẫn cần được xử lý.

### Xu hướng so với kỳ trước

| Chỉ báo | Kỳ trước | Kỳ này | Diễn giải |
|---|---:|---:|---|
| Rủi ro còn lại vượt ngưỡng | 2 | 3 | Tăng do phụ thuộc cloud và kết quả kiểm thử khôi phục |
| Phát hiện mức cao đang mở | 11 | 14 | Tăng; cần kiểm tra nguyên nhân và khả năng đóng đúng hạn |
| Phát hiện mức cao quá hạn | 3 | 5 | Suy giảm kỷ luật khắc phục |
| MFA tài khoản đặc quyền | 96% | 98% | Cải thiện nhưng chưa đạt mục tiêu 100% |
| Restore test dịch vụ trọng yếu đạt | 100% | 90% | Giảm do một dịch vụ không đạt tiêu chí |
| Đánh giá nhà cung cấp trọng yếu còn hiệu lực | 90% | 80% | Hai hồ sơ đánh giá chưa cập nhật |

Xu hướng cho thấy một số kiểm soát đã cải thiện, nhưng rủi ro tổng thể chưa giảm tương ứng. Việc tăng tỷ lệ MFA không bù được việc suy giảm khả năng phục hồi và đánh giá nhà cung cấp. HĐQT cần nhìn cả các chỉ số dẫn dắt và kết quả thực tế, thay vì dựa vào một chỉ số tích cực riêng lẻ.

## 10. Bản tóm tắt điều hành mẫu

Dưới đây là nội dung mẫu có thể xuất hiện ở trang đầu của báo cáo HĐQT.

### Báo cáo rủi ro an toàn thông tin – Quý giả định

**Đánh giá chung: Cần tăng cường giám sát và xử lý ba rủi ro vượt khẩu vị.**

Năm rủi ro trọng yếu được theo dõi. Ba rủi ro có điểm còn lại từ 10 trở lên, tập trung ở khả năng phục hồi trước ransomware, phụ thuộc nhà cung cấp cloud và bảo vệ dữ liệu khách hàng. Hai rủi ro còn lại nằm trong ngưỡng nhưng vẫn cần duy trì kiểm soát và theo dõi xu hướng.

Các kiểm soát có tiến bộ ở MFA đặc quyền, đạt 98% so với 96% kỳ trước. Tuy nhiên, tỷ lệ xử lý lỗ hổng nghiêm trọng trong SLA chỉ đạt 87%, thấp hơn mục tiêu 95%; restore test dịch vụ trọng yếu đạt 90%, thấp hơn mục tiêu 100%; đánh giá nhà cung cấp trọng yếu còn hiệu lực đạt 80%. Có 14 phát hiện mức cao đang mở, trong đó 5 phát hiện quá hạn.

Trong kỳ có một lần gián đoạn dịch vụ tích hợp kéo dài 38 phút, hai cấu hình chia sẻ dữ liệu không phù hợp được phát hiện trước khi có bằng chứng truy cập trái phép và bốn lần đăng nhập bất thường bị chặn. Chưa xác nhận sự cố lộ dữ liệu trọng yếu. Các sự kiện vẫn cho thấy cần cải thiện kiểm soát nhà cung cấp, cấu hình và quyền truy cập.

**Các vấn đề cần HĐQT quan tâm:**

1. Yêu cầu ban điều hành trình kế hoạch khắc phục ba rủi ro vượt khẩu vị, có nguồn lực, người chịu trách nhiệm và mốc kiểm tra.
2. Ưu tiên năng lực kiểm thử khôi phục đầu cuối cho dịch vụ trọng yếu và xử lý điểm phụ thuộc cloud dùng chung.
3. Yêu cầu hoàn tất đánh giá hai nhà cung cấp trọng yếu và báo cáo phương án giảm rủi ro tập trung.
4. Theo dõi việc xử lý năm phát hiện mức cao quá hạn và các ngoại lệ đặc quyền trước kỳ báo cáo tiếp theo.

**Quyết định đề xuất:** HĐQT ghi nhận ba rủi ro vượt ngưỡng, yêu cầu ban điều hành trình kế hoạch xử lý và ngân sách ưu tiên tại kỳ họp tiếp theo; mọi chấp nhận rủi ro vượt thẩm quyền cần được chuyển cấp theo chính sách.

## 11. Từ dữ liệu vận hành đến thông điệp cho HĐQT

Nhóm GRC không nên chuyển nguyên danh sách kỹ thuật vào phần điều hành. Cần diễn giải theo chuỗi:

**Dữ kiện → kiểm soát → kịch bản rủi ro → tác động kinh doanh → xu hướng/khẩu vị → hành động → quyết định cần thiết.**

Ví dụ với backup:

- **Dữ kiện:** 9/10 dịch vụ trọng yếu đạt restore test.
- **Kiểm soát:** một dịch vụ chưa chứng minh được khả năng khôi phục theo tiêu chí.
- **Kịch bản:** ransomware hoặc lỗi vận hành khiến dữ liệu và ứng dụng không thể khôi phục đúng hạn.
- **Tác động:** khách hàng không thể xử lý đơn hàng; backlog tăng; dữ liệu giao dịch có thể cần đối soát.
- **Khẩu vị:** rủi ro còn lại liên quan dịch vụ trọng yếu vượt ngưỡng đã phê duyệt.
- **Hành động:** hoàn tất kiểm thử, sửa quy trình và xác minh bản sao lưu.
- **Quyết định:** HĐQT ưu tiên nguồn lực và yêu cầu báo cáo tiến độ theo mốc.

Ví dụ với nhà cung cấp:

- **Dữ kiện:** chỉ 8/10 nhà cung cấp trọng yếu có đánh giá còn hiệu lực; một thành phần dùng chung đã gây gián đoạn.
- **Kiểm soát:** quy trình đánh giá bên thứ ba và phương án thay thế chưa bao phủ đầy đủ.
- **Kịch bản:** nhà cung cấp hoặc dịch vụ phụ ngừng hoạt động, ảnh hưởng nhiều dịch vụ cùng lúc.
- **Tác động:** gián đoạn tích hợp, chậm xử lý đơn và tăng chi phí vận hành.
- **Khẩu vị:** điểm rủi ro còn lại là 12, vượt ngưỡng chuyển cấp.
- **Hành động:** cập nhật đánh giá, kiểm thử failover, xác định phụ thuộc chung và phương án thay thế.
- **Quyết định:** HĐQT yêu cầu ban điều hành báo cáo phương án giảm tập trung và mức đầu tư cần thiết.

## 12. Quyết định và yêu cầu giám sát của HĐQT

HĐQT cần tập trung vào các quyết định thuộc trách nhiệm giám sát và phân bổ nguồn lực. Việc chọn cấu hình kỹ thuật, giao ticket hoặc quyết định thứ tự vá từng máy chủ thuộc ban điều hành và chủ sở hữu kiểm soát theo thẩm quyền.

| Vấn đề | Lựa chọn quản trị | Đề xuất của ban điều hành | Vai trò của HĐQT |
|---|---|---|---|
| Khả năng phục hồi dịch vụ trọng yếu | Bổ sung nguồn lực kiểm thử và khắc phục; chấp nhận rủi ro tạm thời; hoặc giới hạn dịch vụ | Ưu tiên kiểm thử đầu cuối, khắc phục restore test chưa đạt và báo cáo kết quả | Phê duyệt ưu tiên nguồn lực nếu vượt ngân sách được giao; giám sát rủi ro vượt ngưỡng |
| Phụ thuộc cloud và dịch vụ dùng chung | Giữ nguyên kiến trúc; bổ sung dự phòng; hoặc đầu tư giảm tập trung | Lập bản đồ phụ thuộc, kiểm thử failover và trình phương án cùng chi phí | Yêu cầu phương án giảm rủi ro tập trung và theo dõi mốc thực hiện |
| Nhà cung cấp trọng yếu | Chấp nhận đánh giá trễ; tăng giám sát; hoặc thay đổi nhà cung cấp | Hoàn tất hai đánh giá còn thiếu và rà soát điều khoản khôi phục/sự cố | Giám sát việc xử lý nhà cung cấp trọng yếu và rủi ro còn lại |
| Tài khoản đặc quyền | Gia hạn ngoại lệ; triển khai biện pháp thay thế; hoặc thu hồi quyền | Đưa bốn tài khoản về chuẩn, mọi gia hạn phải có đánh giá và phê duyệt mới | Xác nhận nguyên tắc không chấp nhận ngoại lệ quá hạn nếu thuộc thẩm quyền HĐQT |
| Phát hiện mức cao quá hạn | Tăng nguồn lực; chấp nhận rủi ro; hoặc giảm phạm vi hoạt động | Lập kế hoạch xử lý theo mức tác động và xác minh độc lập | Yêu cầu owner, thời hạn và báo cáo chuyển cấp đối với vấn đề vượt khẩu vị |

### Mẫu quyết định cần ghi nhận

Mỗi quyết định nên được ghi bằng câu rõ ràng, có người chịu trách nhiệm và mốc kiểm tra. Ví dụ:

- **Quyết định:** yêu cầu ban điều hành hoàn tất kiểm thử phục hồi đầu cuối cho dịch vụ trọng yếu chưa đạt.
- **Người chịu trách nhiệm:** COO phối hợp CIO và chủ sở hữu dịch vụ.
- **Thời hạn:** trình kết quả và bằng chứng tại kỳ họp Ủy ban rủi ro kế tiếp.
- **Tiêu chí hoàn tất:** kiểm thử đạt các tiêu chí đã phê duyệt, bao gồm dữ liệu toàn vẹn, chức năng cốt lõi, quyền truy cập, log và khả năng vận hành.
- **Chuyển cấp:** nếu không đạt mốc, trình nguyên nhân, tác động, phương án thay thế và quyết định về rủi ro còn lại.

## 13. Phân định trách nhiệm giữa HĐQT và ban điều hành

Báo cáo tốt giúp HĐQT giám sát mà không thay thế trách nhiệm điều hành. Một mô hình tham khảo:

| Vai trò | Trách nhiệm trong board reporting |
|---|---|
| HĐQT | Phê duyệt định hướng và khẩu vị rủi ro; giám sát rủi ro trọng yếu; yêu cầu giải trình; quyết định vấn đề thuộc thẩm quyền |
| Ủy ban rủi ro/kiểm toán | Xem xét chuyên sâu, chất vấn giả định, theo dõi phát hiện và đề xuất nội dung trình HĐQT |
| CEO/ban điều hành | Chịu trách nhiệm tổng thể về quản lý rủi ro, nguồn lực và thực hiện quyết định |
| CISO | Tổng hợp bức tranh an toàn thông tin, thách thức đánh giá, báo cáo xu hướng và đề xuất xử lý |
| CRO/GRC | Duy trì phương pháp, risk register, kiểm soát, chất lượng dữ liệu và quy trình báo cáo |
| CIO/CTO | Cung cấp dữ liệu về nền tảng, vận hành, kiến trúc, khắc phục và năng lực phục hồi |
| Risk owner | Chịu trách nhiệm đánh giá và xử lý rủi ro trong phạm vi được giao |
| Control owner | Duy trì thiết kế, vận hành và bằng chứng kiểm soát |
| Internal audit | Đánh giá độc lập và báo cáo phát hiện theo điều lệ kiểm toán |

HĐQT cần nhận được thông tin đầy đủ và kịp thời để thực hiện giám sát. Ban điều hành chịu trách nhiệm về tính chính xác của dữ liệu, hiệu lực hành động và việc chuyển cấp. CISO hoặc GRC không nên trở thành người duy nhất sở hữu mọi rủi ro an toàn thông tin; trách nhiệm phải nằm ở các đơn vị sở hữu dịch vụ, quy trình và tài sản.

## 14. Ngưỡng chuyển cấp và báo cáo ngoài chu kỳ

Báo cáo quý không đủ để xử lý mọi sự kiện. Tổ chức cần xác định điều kiện báo cáo ngay hoặc chuyển cấp ngoài chu kỳ, ví dụ:

- rủi ro còn lại vượt ngưỡng được HĐQT phê duyệt;
- sự cố có khả năng ảnh hưởng đáng kể đến dữ liệu, dịch vụ trọng yếu hoặc khách hàng;
- kiểm soát trọng yếu thất bại và không có biện pháp bù trừ đủ hiệu lực;
- phát hiện nghiêm trọng quá hạn hoặc lặp lại mà không có kế hoạch khả thi;
- nhà cung cấp trọng yếu mất khả năng cung cấp dịch vụ hoặc có sự cố ảnh hưởng dữ liệu;
- ngoại lệ hết hạn nhưng vẫn còn hiệu lực trên môi trường;
- thông tin mới làm thay đổi đáng kể đánh giá rủi ro hoặc nghĩa vụ của tổ chức.

Ngưỡng cần nêu ai đánh giá, ai có quyền kích hoạt báo cáo, kênh liên lạc, thời hạn thông báo và người nhận. Khi có nghĩa vụ thông báo pháp lý hoặc hợp đồng, pháp chế và chức năng liên quan cần xác định thời hạn và nội dung theo yêu cầu áp dụng.

## 15. Nhịp báo cáo và theo dõi hành động

Một mô hình nhịp báo cáo minh họa:

| Nhịp | Nội dung | Người nhận |
|---|---|---|
| Hàng tuần | Sự cố nghiêm trọng, lỗ hổng có mức phơi bày cao, hành động khẩn | Ban điều hành, CISO, owner liên quan |
| Hàng tháng | KRI, control health, ngoại lệ, phát hiện quá hạn và xu hướng | Ban điều hành, Ủy ban rủi ro theo ngưỡng |
| Hàng quý | Top risks, mức khẩu vị, xu hướng, sự cố, assurance và quyết định | HĐQT/Ủy ban rủi ro |
| Ngoài chu kỳ | Sự cố hoặc thay đổi vượt ngưỡng, rủi ro nghiêm trọng, nghĩa vụ thông báo | Người có thẩm quyền theo quy trình escalation |

Mỗi hành động được HĐQT yêu cầu cần được đưa vào action tracker với mã, nội dung, owner, ngày đến hạn, trạng thái, bằng chứng và cơ chế xác minh. Tại kỳ họp sau, báo cáo cần phân biệt hành động đã hoàn tất, đang thực hiện, quá hạn và được đề nghị thay đổi. Nếu hành động quá hạn, phải nêu nguyên nhân, tác động đến rủi ro và quyết định cần thiết.

## 16. Cấu trúc một board pack hiệu quả

Bộ tài liệu trình HĐQT có thể được tổ chức theo thứ tự sau:

1. **Trang tóm tắt điều hành:** đánh giá chung, ba vấn đề cần quan tâm, quyết định cần đưa ra.
2. **Bản đồ rủi ro:** top risks, điểm vốn có/còn lại, khẩu vị, xu hướng và owner.
3. **Sức khỏe kiểm soát:** kiểm soát trọng yếu, mức bao phủ, kiểm thử, bằng chứng và phát hiện.
4. **Sự cố và thay đổi:** sự kiện trọng yếu, tác động, nguyên nhân, bài học và hành động.
5. **Nhà cung cấp và khả năng chống chịu:** phụ thuộc trọng yếu, kết quả kiểm thử, điểm tập trung và phương án thay thế.
6. **Kế hoạch xử lý:** hành động, owner, thời hạn, phụ thuộc, nguồn lực và trạng thái.
7. **Quyết định/đề nghị:** nội dung cần phê duyệt, ghi nhận hoặc yêu cầu báo cáo lại.
8. **Phụ lục:** định nghĩa chỉ số, phương pháp chấm điểm, phạm vi, nguồn và bằng chứng tham chiếu.

Một trang điều hành nên giới hạn số vấn đề nổi bật. Các chi tiết kỹ thuật có thể đặt trong phụ lục hoặc tài liệu đọc trước. Nếu mọi chỉ số đều được tô màu và nhấn mạnh như nhau, HĐQT sẽ khó nhận ra điều gì thực sự cần chú ý.

### Cách viết thông điệp theo mức độ

| Cách viết chưa hữu ích | Cách viết hướng đến quyết định |
|---|---|
| Có 14 phát hiện mức cao | Có 14 phát hiện mức cao đang mở, 5 quá hạn; hai phát hiện ảnh hưởng khả năng phục hồi dịch vụ trọng yếu. Ban điều hành cần hoàn tất kế hoạch và xác minh trước kỳ họp tới. |
| Tỷ lệ backup đạt 99,5% | Job backup thành công 99,5%, nhưng một dịch vụ trọng yếu chưa đạt restore test; khả năng khôi phục đầu cuối chưa được chứng minh. |
| Nhà cung cấp có rủi ro cao | Hai trong mười nhà cung cấp trọng yếu chưa có đánh giá cập nhật; một thành phần dùng chung đã gây gián đoạn. Rủi ro còn lại vượt ngưỡng và cần phương án giảm tập trung. |
| MFA đạt 98% | Còn bốn tài khoản đặc quyền chưa đáp ứng MFA; cần loại bỏ ngoại lệ theo thời hạn và xác minh quyền truy cập. |

Thông điệp tốt nêu con số, mẫu số, tác động, giới hạn và hành động. Tránh dùng từ như “đã xử lý” nếu chưa có bằng chứng xác minh hoặc “an toàn” khi chỉ mới kiểm tra một phần phạm vi.

## 17. Câu hỏi HĐQT có thể đặt ra

HĐQT có thể dùng các câu hỏi sau để kiểm tra chất lượng phân tích và mức độ sẵn sàng:

- Rủi ro nào có thể gây gián đoạn lớn nhất cho dịch vụ và khách hàng? Điều gì đã thay đổi so với kỳ trước?
- Ba rủi ro vượt khẩu vị có kế hoạch xử lý khả thi chưa? Rủi ro còn lại sau hành động sẽ ở mức nào?
- Những kiểm soát trọng yếu nào chưa được kiểm thử hoặc thiếu bằng chứng?
- Vì sao tỷ lệ khắc phục lỗ hổng chỉ đạt 87%? Backlog tập trung ở tài sản nào và có kiểm soát bù trừ không?
- Dịch vụ chưa đạt restore test có thể duy trì hoạt động bằng cách nào? Tác động sẽ tăng ra sao nếu thời gian gián đoạn kéo dài?
- Phụ thuộc cloud nào có thể ảnh hưởng đồng thời nhiều dịch vụ? Kịch bản failover đã được kiểm thử chưa?
- Hai nhà cung cấp chưa được đánh giá có xử lý dữ liệu hoặc hỗ trợ dịch vụ trọng yếu không?
- Các ngoại lệ đặc quyền có owner, ngày hết hạn và biện pháp thay thế đã được xác minh chưa?
- Năm phát hiện mức cao quá hạn có nguyên nhân hệ thống nào? Ai chịu trách nhiệm đóng và ai xác minh?
- Có quyết định nào cần HĐQT đưa ra ngay để tránh rủi ro vượt ngưỡng?

Ban điều hành cần trả lời bằng dữ kiện, lựa chọn và hành động. Nếu chưa có câu trả lời, cần nêu rõ dữ liệu còn thiếu, người chịu trách nhiệm và ngày sẽ cung cấp.

## 18. Những lỗi thường gặp khi báo cáo cho HĐQT

- **Quá nhiều chi tiết kỹ thuật:** trình bày log, CVE, tên máy chủ hoặc ticket mà không giải thích tác động và quyết định.
- **Chỉ báo cáo điểm số:** đưa heatmap nhưng không có kịch bản, xu hướng, giả định và người chịu trách nhiệm.
- **Không nêu khẩu vị rủi ro:** báo điểm cao/thấp mà không cho biết ngưỡng nào được phê duyệt.
- **Che thiếu dữ liệu:** dùng tỷ lệ bao phủ một phần như thể đại diện toàn bộ tổ chức.
- **Đánh đồng sự cố bằng không với rủi ro bằng không:** không có sự cố được xác nhận không chứng minh kiểm soát hiệu quả.
- **Tập trung vào chỉ số dễ đo:** báo số lượng bản vá hoặc job backup mà không kiểm tra phạm vi và kết quả đầu cuối.
- **Gộp các vấn đề khác trọng yếu:** điểm trung bình che khuất kiểm soát trọng yếu thất bại.
- **Không phân biệt owner:** không rõ ai chịu trách nhiệm về rủi ro, ai vận hành kiểm soát và ai xác minh.
- **Báo cáo hành động mà không báo kết quả:** ticket đóng nhưng chưa retest hoặc chưa chứng minh rủi ro giảm.
- **Không đưa ra quyết định cần thiết:** HĐQT nhận nhiều số liệu nhưng không biết cần phê duyệt hoặc yêu cầu điều gì.
- **Không cập nhật ngoài chu kỳ:** chờ đến báo cáo quý dù rủi ro đã vượt ngưỡng hoặc có sự cố nghiêm trọng.
- **Dùng ngôn ngữ chắc chắn quá mức:** kết luận kiểm soát tốt khi mẫu nhỏ, dữ liệu cũ hoặc bằng chứng không đầy đủ.

## 19. Bài tập thực hành

Bạn là chuyên viên GRC được giao chuẩn bị một trang báo cáo cho Ủy ban rủi ro trước khi trình HĐQT. Dùng dữ liệu giả định trong case study và hoàn thành các nhiệm vụ:

1. Chọn ba rủi ro cần đưa lên đầu trang. Giải thích dựa trên điểm còn lại, khẩu vị, xu hướng và tác động.
2. Viết một thông điệp điều hành tối đa 120 từ, nêu đánh giá chung và những thay đổi quan trọng trong kỳ.
3. Chọn ba chỉ số kiểm soát cần nêu. Với mỗi chỉ số, ghi kết quả, mục tiêu, mẫu số, rủi ro liên quan và hành động.
4. Đề xuất hai quyết định hoặc yêu cầu giám sát thuộc thẩm quyền HĐQT.
5. Lập action tracker cho ba hành động ưu tiên, có owner, thời hạn, bằng chứng hoàn tất và điều kiện chuyển cấp.
6. Nêu ít nhất hai giới hạn dữ liệu hoặc giả định cần công khai trong báo cáo.

### Gợi ý đáp án

**Ba rủi ro ưu tiên:** R-01 và R-03 đều có điểm còn lại 12 và xu hướng tăng; R-04 có điểm 10, vượt ngưỡng chuyển cấp và liên quan dữ liệu khách hàng. R-05 có điểm 9, trong ngưỡng nhưng sát giới hạn nên cần theo dõi cùng backlog lỗ hổng.

**Thông điệp điều hành mẫu:** Ba trong năm rủi ro trọng yếu đang vượt ngưỡng, chủ yếu liên quan khả năng phục hồi, phụ thuộc cloud và bảo vệ dữ liệu. Tỷ lệ MFA đã cải thiện lên 98%, nhưng xử lý lỗ hổng trong SLA chỉ đạt 87%, restore test đạt 90% và đánh giá nhà cung cấp đạt 80%. Có 14 phát hiện mức cao đang mở, 5 quá hạn. Ban điều hành cần ưu tiên kiểm thử khôi phục, giảm phụ thuộc dùng chung, hoàn tất đánh giá nhà cung cấp và xử lý các ngoại lệ đặc quyền.

**Ba chỉ số nên nêu:** restore test 9/10 vì một dịch vụ trọng yếu chưa chứng minh khả năng khôi phục; xử lý lỗ hổng 87/100 vì thấp hơn mục tiêu 95%; đánh giá nhà cung cấp 8/10 vì hai nhà cung cấp trọng yếu chưa có đánh giá còn hiệu lực. Có thể chọn MFA 196/200 thay cho một chỉ số nếu báo cáo tập trung vào quyền đặc quyền.

**Hai quyết định HĐQT:** yêu cầu kế hoạch có nguồn lực và thời hạn để xử lý ba rủi ro vượt ngưỡng; yêu cầu phương án giảm rủi ro tập trung cloud và bằng chứng kiểm thử failover được trình tại kỳ họp tiếp theo. HĐQT có thể phê duyệt ngân sách nếu vượt thẩm quyền điều hành.

**Action tracker mẫu:**

| Hành động | Owner | Thời hạn minh họa | Bằng chứng đóng |
|---|---|---|---|
| Hoàn tất restore test đầu cuối cho dịch vụ chưa đạt | CIO và service owner | Trước kỳ họp Ủy ban rủi ro kế tiếp | Kết quả test, đối soát dữ liệu, xác nhận chức năng và retest |
| Cập nhật đánh giá hai nhà cung cấp trọng yếu và phương án giảm tập trung | Vendor manager và cloud owner | Trong 30 ngày | Hồ sơ đánh giá, bản đồ phụ thuộc, kết quả failover và kế hoạch xử lý |
| Loại bỏ bốn ngoại lệ MFA hoặc trình đánh giá lại trước hạn | IAM owner và CISO | Trước ngày hết hạn ngoại lệ | Báo cáo MFA, quyền đã thu hồi/cấu hình, phê duyệt và xác minh |

**Giới hạn dữ liệu:** các điểm rủi ro và ngưỡng trong tình huống là giả định; phạm vi đánh giá nhà cung cấp chỉ gồm mười nhà cung cấp được xác định là trọng yếu; tỷ lệ MFA chỉ áp dụng cho 200 tài khoản đặc quyền trong inventory; chưa có sự cố lộ dữ liệu trọng yếu được xác nhận trong kỳ không có nghĩa là không có rủi ro.

## 20. Tiêu chí đánh giá bài thực hành

Một báo cáo thực hành đạt yêu cầu khi:

- chọn đúng rủi ro dựa trên tác động, xu hướng và khẩu vị, không chỉ dựa vào điểm cao;
- trình bày số liệu có mẫu số, mục tiêu, kỳ và phạm vi;
- phân biệt dữ kiện, giả định và nhận định;
- liên kết kiểm soát yếu với kịch bản rủi ro và hậu quả kinh doanh;
- nêu rõ owner, hành động, thời hạn và bằng chứng xác minh;
- đưa ra quyết định thuộc thẩm quyền HĐQT, không đẩy các tác vụ vận hành chi tiết lên HĐQT;
- công khai giới hạn dữ liệu và không tuyên bố an toàn tuyệt đối.

## 21. Luồng tổng hợp và trình báo cáo

Sơ đồ sau mô tả cách thông tin đi từ dữ liệu vận hành đến quyết định và vòng theo dõi của HĐQT.

~~~mermaid
flowchart TD
    A[Thu thập dữ liệu GRC và vận hành] --> B[Kiểm tra phạm vi, chất lượng và bằng chứng]
    B --> C[Đánh giá rủi ro và sức khỏe kiểm soát]
    C --> D[Liên kết tác động, khẩu vị và xu hướng]
    D --> E[CISO và ban điều hành rà soát]
    E --> F[Ủy ban rủi ro xem xét, chất vấn]
    F --> G[HĐQT ghi nhận hoặc ra quyết định]
    G --> H[Giao owner, nguồn lực và thời hạn]
    H --> I[Theo dõi, xác minh và đánh giá lại]
    I --> A
~~~

Sơ đồ nhấn mạnh báo cáo là một chu kỳ quản trị. Việc trình bày trước HĐQT không kết thúc trách nhiệm; quyết định phải được chuyển thành hành động, được xác minh và phản ánh trong kỳ báo cáo tiếp theo.

## Kết luận của case study

Báo cáo cho HĐQT có giá trị khi biến dữ liệu rủi ro và kiểm soát thành bức tranh về khả năng đạt mục tiêu, mức độ vượt khẩu vị và những lựa chọn cần quyết định. Với tình huống Sao Việt, điểm cần chú ý không chỉ là ba rủi ro vượt ngưỡng mà còn là sự liên hệ giữa khả năng phục hồi, phụ thuộc nhà cung cấp, quyền truy cập, dữ liệu và kỷ luật khắc phục. HĐQT đặt định hướng, khẩu vị và giám sát; ban điều hành chịu trách nhiệm triển khai và giải trình; chủ sở hữu rủi ro và kiểm soát cung cấp bằng chứng về kết quả. Chu kỳ báo cáo chỉ hoàn chỉnh khi quyết định được theo dõi đến khi hành động có hiệu lực và rủi ro được đánh giá lại.
