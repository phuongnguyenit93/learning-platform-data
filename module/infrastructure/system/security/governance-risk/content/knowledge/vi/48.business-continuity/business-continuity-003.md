# Critical business service

Trong chương **Liên tục kinh doanh**, **Critical Business Service (CBS)** là dịch vụ kinh doanh mà sự gián đoạn vượt quá giới hạn tổ chức có thể chịu đựng sẽ gây tác động không thể chấp nhận đối với khách hàng, người sử dụng, thị trường, nghĩa vụ của tổ chức hoặc hoạt động thiết yếu. Xác định đúng dịch vụ trọng yếu giúp tổ chức tập trung phân tích tác động, quản lý phụ thuộc và xây dựng năng lực duy trì hoặc khôi phục những kết quả quan trọng nhất khi xảy ra gián đoạn.

Trong module **SECURITY_GOVERNANCE_RISK**, quản trị dịch vụ kinh doanh trọng yếu kết nối Business Impact Analysis (BIA), quản trị rủi ro, quản lý tài sản, an toàn thông tin, quản lý nhà cung cấp và kế hoạch liên tục kinh doanh. Đơn vị cần hiểu dịch vụ được cung cấp cho ai, kết quả nào phải được duy trì, thời gian gián đoạn nào có thể chấp nhận, những nguồn lực nào hỗ trợ dịch vụ và các tình huống nào có thể làm dịch vụ thất bại. Một danh sách ứng dụng quan trọng hoặc hệ thống có mức phân loại cao chưa đủ để xác định CBS; điểm xuất phát phải là dịch vụ và tác động đối với người nhận dịch vụ.

## 1. Critical Business Service là gì?

**Critical Business Service** là dịch vụ mà tổ chức cung cấp cho khách hàng, người dùng, đối tác hoặc một nhóm thụ hưởng, có mức độ quan trọng cao đến mức việc gián đoạn kéo dài hoặc suy giảm nghiêm trọng có thể gây hậu quả không thể chấp nhận.

Một dịch vụ kinh doanh thường tạo ra một kết quả mà người nhận có thể nhận biết, chẳng hạn:
- Khách hàng có thể thực hiện và nhận xác nhận thanh toán.
- Người dân có thể tiếp cận dịch vụ công thiết yếu.
- Bệnh nhân có thể được tiếp nhận và điều trị.
- Khách hàng có thể truy cập và quản lý tài khoản.
- Đơn vị kinh doanh có thể nhận, xử lý và giao đơn hàng.
- Nhân viên có thể nhận lương đúng kỳ.
- Đối tác có thể gửi và nhận dữ liệu giao dịch theo cam kết.

Tính trọng yếu không chỉ phụ thuộc vào doanh thu. Một dịch vụ có thể ít tạo doanh thu trực tiếp nhưng vẫn trọng yếu vì liên quan đến an toàn con người, quyền lợi khách hàng, nghĩa vụ pháp lý, hoạt động thị trường hoặc khả năng duy trì chức năng thiết yếu.

Có thể mô tả CBS bằng bốn yếu tố:
1. **Người nhận dịch vụ:** khách hàng, người dùng, đối tác, cơ quan hoặc nhóm thụ hưởng.
2. **Kết quả dịch vụ:** điều mà người nhận cần có hoặc cần thực hiện.
3. **Phạm vi và điều kiện cung cấp:** kênh, địa điểm, thời gian, nhóm khách hàng và mức dịch vụ.
4. **Tác động khi gián đoạn:** hậu quả theo thời gian và mức độ suy giảm.

## 2. Phân biệt dịch vụ kinh doanh trọng yếu với các khái niệm khác

Những khái niệm dưới đây có liên quan nhưng không thể thay thế cho nhau.

| Khái niệm | Trọng tâm | Ví dụ |
|---|---|---|
| Critical Business Service | Kết quả dịch vụ quan trọng cung cấp cho người nhận | Xử lý thanh toán cho khách hàng |
| Business Process | Chuỗi hoạt động để tạo ra kết quả | Tiếp nhận lệnh, kiểm tra, ghi sổ và đối soát |
| Product | Sản phẩm hoặc gói giá trị được cung cấp | Ứng dụng ngân hàng số |
| Business Function | Chức năng hoặc đơn vị nội bộ | Vận hành, tài chính, chăm sóc khách hàng |
| IT Service | Năng lực công nghệ hỗ trợ người dùng hoặc hệ thống | Dịch vụ định danh, API gateway, database |
| Application / System | Thành phần công nghệ thực hiện chức năng | Hệ thống xử lý giao dịch |
| Critical Asset | Tài sản cần bảo vệ vì ảnh hưởng đến mục tiêu | Cơ sở dữ liệu giao dịch hoặc khóa ký |
| Critical Activity | Hoạt động mà việc gián đoạn có thể ảnh hưởng đáng kể | Xác thực và ghi nhận giao dịch |

Một CBS có thể được hỗ trợ bởi nhiều quy trình, nhiều hệ thống và nhiều đơn vị. Ngược lại, một hệ thống có thể hỗ trợ nhiều CBS. Vì vậy, không nên coi danh sách ứng dụng quan trọng là danh sách dịch vụ kinh doanh trọng yếu.

Ví dụ, ứng dụng ngân hàng số là một kênh cung cấp dịch vụ. Các dịch vụ kinh doanh có thể bao gồm xem số dư, chuyển tiền và thanh toán. Nếu ứng dụng bị lỗi nhưng khách hàng vẫn có thể thực hiện chuyển tiền qua kênh khác, tác động đối với dịch vụ chuyển tiền có thể khác với tác động khi toàn bộ năng lực xử lý thanh toán bị gián đoạn.

## 3. Vì sao cần xác định Critical Business Service?

Xác định CBS giúp tổ chức biết cần ưu tiên duy trì điều gì khi nguồn lực bị hạn chế hoặc xảy ra gián đoạn lớn.

Các mục tiêu chính:
- Xác định dịch vụ có khả năng gây tác động nghiêm trọng nếu gián đoạn.
- Tập trung BIA và đánh giá rủi ro vào kết quả kinh doanh quan trọng.
- Xác định giới hạn gián đoạn và mức suy giảm có thể chấp nhận.
- Nhận diện hệ thống, dữ liệu, con người, địa điểm và nhà cung cấp phụ thuộc.
- Xác định thứ tự khôi phục và phân bổ nguồn lực.
- Thiết kế phương án liên tục kinh doanh và phục hồi phù hợp.
- Làm rõ trách nhiệm của service owner và các đơn vị hỗ trợ.
- Tạo cơ sở cho kiểm thử kịch bản và đánh giá khả năng chống chịu.
- Hỗ trợ báo cáo lãnh đạo, khách hàng, kiểm toán và cơ quan có thẩm quyền khi áp dụng.

Nếu không xác định dịch vụ ở cấp kết quả, tổ chức có thể đầu tư khôi phục một hệ thống nhanh nhưng vẫn không thể cung cấp dịch vụ vì thiếu nhân sự, dữ liệu, nhà cung cấp hoặc quy trình nghiệp vụ.

## 4. Nguyên tắc xác định dịch vụ trọng yếu

Việc xác định CBS nên tuân theo các nguyên tắc:

- **Bắt đầu từ người nhận dịch vụ:** xác định kết quả mà khách hàng hoặc nhóm thụ hưởng cần.
- **Đánh giá theo tác động:** trọng yếu được quyết định bởi hậu quả khi gián đoạn, không chỉ bởi chi phí hoặc độ phức tạp kỹ thuật.
- **Xem xét theo thời gian:** tác động có thể tăng dần sau vài phút, vài giờ hoặc vài ngày.
- **Xem xét suy giảm một phần:** dịch vụ có thể vẫn hoạt động nhưng ở công suất, chất lượng hoặc phạm vi thấp hơn.
- **Bao gồm toàn bộ kênh cung cấp:** ứng dụng, chi nhánh, tổng đài, API và quy trình thủ công.
- **Theo dõi phụ thuộc xuyên tổ chức:** bao gồm nhà cung cấp, nhà thầu phụ và dịch vụ dùng chung.
- **Có căn cứ và người phê duyệt:** quyết định trọng yếu phải có dữ liệu, giả định và thẩm quyền.
- **Rà soát khi thay đổi:** dịch vụ có thể trở nên trọng yếu hơn khi tăng quy mô, thêm dữ liệu hoặc thay đổi mô hình kinh doanh.
- **Tránh đánh giá cô lập:** xem xét tác động đồng thời đến nhiều dịch vụ khi dùng chung tài nguyên.

## 5. Tiêu chí đánh giá mức độ trọng yếu

Tổ chức cần định nghĩa tiêu chí theo bối cảnh, khẩu vị rủi ro và nghĩa vụ áp dụng. Các chiều thường được xem xét gồm:

| Chiều đánh giá | Câu hỏi cần trả lời |
|---|---|
| Khách hàng và người thụ hưởng | Bao nhiêu người bị ảnh hưởng? Họ có phương án thay thế không? |
| An toàn và sức khỏe | Sự gián đoạn có thể gây nguy hiểm hoặc làm chậm dịch vụ thiết yếu không? |
| Tài chính | Tổn thất, giao dịch bị treo hoặc chi phí khắc phục có thể đạt mức nào? |
| Pháp lý và tuân thủ | Có nghĩa vụ bắt buộc, thời hạn hoặc điều kiện hoạt động bị ảnh hưởng không? |
| Thị trường và đối tác | Có thể gây gián đoạn chuỗi cung ứng, thanh toán hoặc hoạt động của đối tác không? |
| Danh tiếng và niềm tin | Mức độ mất niềm tin và tác động dài hạn có thể ra sao? |
| Hoạt động nội bộ | Những chức năng nào không thể tiếp tục khi dịch vụ ngừng? |
| Dữ liệu | Có nguy cơ mất, sai lệch, không truy cập hoặc tiết lộ dữ liệu không? |
| Khả năng thay thế | Có kênh, nhà cung cấp hoặc quy trình thay thế khả thi không? |
| Phạm vi địa lý | Sự cố ảnh hưởng một địa điểm, một vùng hay toàn tổ chức? |

Mỗi tiêu chí cần có thang đo và ngưỡng rõ. Ví dụ, tác động đến khách hàng có thể được đo theo số lượng, loại khách hàng, mức độ thiết yếu và thời gian không thể sử dụng dịch vụ. Tác động pháp lý cần ghi nghĩa vụ cụ thể và hậu quả, không chỉ dùng nhãn “cao”.

## 6. Phân biệt criticality với business priority

**Business priority** thể hiện thứ tự ưu tiên trong kế hoạch hoặc phân bổ nguồn lực. **Criticality** phản ánh mức độ nghiêm trọng của hậu quả nếu dịch vụ bị gián đoạn.

Một dự án có thể được ưu tiên cao vì thời hạn ra mắt, nhưng dịch vụ sau khi ra mắt chưa chắc là CBS. Ngược lại, một dịch vụ vận hành ổn định nhiều năm có thể là CBS dù không có dự án thay đổi nào đang diễn ra.

Khi lập danh sách, cần ghi riêng:
- Mức trọng yếu của dịch vụ.
- Ưu tiên khôi phục khi xảy ra sự cố.
- Mức độ phụ thuộc và khả năng thay thế.
- Mức độ rủi ro hiện tại.
- Yêu cầu phục hồi đã được phê duyệt.

Không nên dùng một điểm số duy nhất để thay thế mọi quyết định. Một dịch vụ có mức tác động cao nhưng có phương án thay thế tốt có thể có chiến lược phục hồi khác với dịch vụ cùng mức tác động nhưng không có phương án thay thế.

## 7. Xác định ranh giới của dịch vụ

Một dịch vụ chỉ có thể được đánh giá nhất quán khi ranh giới được xác định rõ.

Cần mô tả:
- Tên dịch vụ và kết quả cung cấp.
- Nhóm khách hàng hoặc người thụ hưởng.
- Điểm bắt đầu và điểm kết thúc của dịch vụ.
- Kênh cung cấp và kênh hỗ trợ.
- Địa điểm, khu vực và khung thời gian.
- Sản phẩm hoặc tính năng nằm trong phạm vi.
- Quy trình chính và hoạt động hỗ trợ.
- Đơn vị sở hữu và các đơn vị tham gia.
- Điều kiện thành công, suy giảm và thất bại.
- Các dịch vụ hoặc nhà cung cấp bên ngoài có liên quan.

Ranh giới nên được diễn đạt theo kết quả mà người nhận thấy. Ví dụ, dịch vụ “thực hiện thanh toán trực tuyến” có thể bắt đầu khi khách hàng gửi lệnh thanh toán hợp lệ và kết thúc khi kết quả được xác nhận, ghi nhận và phản ánh đúng cho các bên liên quan. Ranh giới này có thể bao gồm xác thực, kiểm tra hạn mức, xử lý giao dịch, kết nối mạng thanh toán, ghi sổ và thông báo kết quả.

## 8. Xác định mức dịch vụ và các trạng thái suy giảm

Một dịch vụ không chỉ có hai trạng thái hoạt động hoặc ngừng hoạt động. Cần mô tả các mức cung cấp để đánh giá tác động chính xác.

Ví dụ:
- **Hoạt động bình thường:** đáp ứng đầy đủ phạm vi, chất lượng và thời gian cam kết.
- **Suy giảm:** vẫn cung cấp nhưng chậm, thiếu tính năng hoặc giới hạn số lượng giao dịch.
- **Chỉ duy trì tối thiểu:** chỉ xử lý nhóm giao dịch hoặc đối tượng ưu tiên.
- **Ngừng một kênh:** một kênh không hoạt động nhưng kênh khác vẫn đáp ứng.
- **Ngừng hoàn toàn:** không thể cung cấp kết quả dịch vụ.
- **Khôi phục từng phần:** dịch vụ hoạt động trở lại nhưng còn backlog hoặc giới hạn.

Cần xác định mức dịch vụ tối thiểu có thể chấp nhận (Minimum Business Continuity Objective hoặc thuật ngữ tương đương theo phương pháp của tổ chức). Mức tối thiểu phải đủ để giảm tác động không thể chấp nhận, không nhất thiết tương đương công suất bình thường.

## 9. Business Impact Analysis cho Critical Business Service

**Business Impact Analysis (BIA)** là quá trình phân tích cách gián đoạn ảnh hưởng đến hoạt động và mục tiêu của tổ chức theo thời gian, từ đó xác định ưu tiên, yêu cầu phục hồi và nguồn lực cần thiết.

Với CBS, BIA nên tập trung vào:
1. Kết quả dịch vụ và nhóm người nhận.
2. Mức độ tác động khi dịch vụ suy giảm hoặc ngừng.
3. Tốc độ tác động tăng theo thời gian.
4. Thời gian tối đa có thể chịu gián đoạn.
5. Mức dịch vụ tối thiểu cần duy trì.
6. Dữ liệu và giao dịch cần bảo toàn.
7. Nguồn lực và phụ thuộc cần thiết.
8. Các phương án thay thế hoặc xử lý thủ công.
9. Hệ quả nếu phục hồi không đúng thứ tự.
10. Điều kiện để trở lại hoạt động bình thường.

BIA cần có sự tham gia của business owner, operations, technology, security, risk, compliance, vendor management và các đơn vị liên quan. Không nên để nhóm IT tự quyết định mức trọng yếu của dịch vụ chỉ dựa trên kiến trúc hệ thống.

## 10. Đánh giá tác động theo thời gian

Tác động của gián đoạn thường tăng theo thời gian. Một dịch vụ có thể chịu được vài phút gián đoạn nhưng gây hậu quả lớn khi kéo dài nhiều giờ.

Ví dụ về diễn tiến tác động:

| Thời gian gián đoạn | Tác động có thể xuất hiện |
|---|---|
| 0–15 phút | Tăng lỗi giao dịch, người dùng thử lại, hàng đợi bắt đầu tăng |
| 15–60 phút | Khách hàng không hoàn thành giao dịch, tổng đài nhận nhiều yêu cầu |
| 1–4 giờ | Backlog tăng, đối tác bị ảnh hưởng, phát sinh xử lý thủ công |
| 4–8 giờ | Có thể vi phạm cam kết dịch vụ hoặc thời hạn nghiệp vụ |
| 8–24 giờ | Tổn thất tài chính, ảnh hưởng rộng đến khách hàng và đối tác |
| Trên 24 giờ | Có thể phát sinh hậu quả pháp lý, niềm tin và khả năng duy trì hoạt động nghiêm trọng |

Các mốc trên chỉ minh họa cách phân tích. Tổ chức cần xây dựng đường cong tác động từ dữ liệu thực tế, hợp đồng, nghĩa vụ và đặc điểm dịch vụ. Một số dịch vụ có ngưỡng tác động rất ngắn; một số dịch vụ khác có thể duy trì bằng phương án thay thế lâu hơn.

## 11. Impact tolerance, MTPD, RTO và RPO

Các mục tiêu thời gian cần được phân biệt để tránh dùng sai trong BIA và kế hoạch phục hồi.

| Thuật ngữ | Ý nghĩa | Câu hỏi trả lời |
|---|---|---|
| Impact tolerance | Mức gián đoạn hoặc suy giảm tối đa mà tổ chức có thể chịu trước khi hậu quả trở nên không thể chấp nhận | Dịch vụ có thể chịu đến mức nào trước khi gây hại không thể chấp nhận? |
| MTPD / MAO | Thời gian gián đoạn tối đa có thể chịu theo phương pháp BCP của tổ chức | Sau bao lâu hoạt động không còn khả năng chấp nhận? |
| RTO | Mục tiêu thời gian khôi phục một hệ thống, quy trình hoặc dịch vụ sau gián đoạn | Cần khôi phục trong bao lâu? |
| RPO | Mức mất dữ liệu tối đa có thể chấp nhận, biểu thị theo thời gian | Có thể mất dữ liệu của khoảng thời gian nào? |
| MBCO | Mức hoạt động tối thiểu cần duy trì trong thời gian gián đoạn | Cần duy trì tối thiểu năng lực nào? |

Impact tolerance thường được xác định ở cấp dịch vụ và gắn với tác động đối với người nhận. RTO và RPO thường được dùng để thiết kế năng lực phục hồi cho hệ thống, dữ liệu và thành phần hỗ trợ. MTPD/MAO là thuật ngữ trong nhiều phương pháp BCP; cách dùng cụ thể có thể khác giữa các tổ chức.

Các mục tiêu phải nhất quán. Nếu impact tolerance của dịch vụ là 4 giờ nhưng một hệ thống phụ thuộc cần 10 giờ để phục hồi, kiến trúc hiện tại chưa đáp ứng yêu cầu. Nếu RPO của database lớn hơn mức mất dữ liệu dịch vụ có thể chịu, cần thay đổi phương án sao lưu, replication hoặc xử lý giao dịch.

## 12. Xác định mức dịch vụ tối thiểu

Mức dịch vụ tối thiểu cần mô tả được điều gì phải tiếp tục hoạt động trong tình huống suy giảm.

Ví dụ với dịch vụ thanh toán:
- Tiếp tục xử lý một số loại giao dịch thiết yếu.
- Ưu tiên giao dịch của nhóm khách hàng hoặc kênh quan trọng.
- Giới hạn giá trị hoặc số lượng giao dịch.
- Tạm dừng tính năng không thiết yếu.
- Cung cấp xác nhận trạng thái và hướng dẫn khách hàng.
- Ghi nhận giao dịch chờ để đối soát sau khi phục hồi.

MBCO cần xác định:
- Phạm vi khách hàng hoặc đối tượng ưu tiên.
- Loại giao dịch hoặc chức năng được duy trì.
- Công suất tối thiểu.
- Chất lượng và thời gian phản hồi.
- Điều kiện kiểm soát và phê duyệt.
- Cách xử lý backlog và giao dịch tồn.
- Thời gian có thể duy trì mức hoạt động tối thiểu.

Mức dịch vụ tối thiểu phải khả thi về nhân sự, công nghệ, dữ liệu và nhà cung cấp. Không nên ghi một mục tiêu cao hơn năng lực thực tế mà không có phương án đầu tư hoặc kiểm thử.

## 13. Lập bản đồ phụ thuộc của dịch vụ

Một CBS thường phụ thuộc vào nhiều nguồn lực. Service mapping giúp xác định những gì cần hoạt động để cung cấp kết quả.

Các nhóm phụ thuộc:
- **Con người:** nhân sự vận hành, chuyên gia, người phê duyệt và đầu mối khẩn cấp.
- **Quy trình:** tiếp nhận, xử lý, kiểm soát, đối soát và hỗ trợ.
- **Công nghệ:** ứng dụng, máy chủ, cloud, mạng, API, database và thiết bị.
- **Dữ liệu:** dữ liệu giao dịch, danh mục, khóa, cấu hình và bản sao lưu.
- **Địa điểm:** văn phòng, trung tâm dữ liệu, chi nhánh và địa điểm làm việc thay thế.
- **Nhà cung cấp:** cloud provider, viễn thông, thanh toán, SOC và nhà thầu phụ.
- **Thông tin:** tài liệu vận hành, runbook, danh bạ và hướng dẫn.
- **Dịch vụ nội bộ:** IAM, DNS, email, logging, monitoring và service desk.

Sơ đồ phụ thuộc nên thể hiện quan hệ hai chiều: dịch vụ phụ thuộc vào thành phần nào và một thành phần dùng chung có thể ảnh hưởng đến những dịch vụ nào.

~~~mermaid
flowchart TD
    A["Critical Business Service: Thanh toán"] --> B["Quy trình xử lý giao dịch"]
    A --> C["Kênh khách hàng"]
    A --> D["Vận hành và hỗ trợ"]
    B --> E["Payment application / API"]
    B --> F["Core ledger và database"]
    B --> G["Kết nối ngân hàng / mạng thanh toán"]
    C --> H["Internet / Mobile / Web"]
    D --> I["SOC và Incident Response"]
    E --> J["Cloud platform"]
    F --> K["Backup và key management"]
    G --> L["Nhà cung cấp kết nối"]
    D --> M["Nhân sự trực và runbook"]
~~~

Bản đồ cần có owner, nguồn dữ liệu và ngày cập nhật. Sơ đồ kiến trúc kỹ thuật có thể là một đầu vào, nhưng service map phải cho thấy tác động của thành phần đến kết quả dịch vụ.

## 14. Xác định điểm lỗi đơn và phụ thuộc dùng chung

Một điểm lỗi đơn (Single Point of Failure - SPOF) là thành phần mà khi thất bại có thể làm dịch vụ không thể tiếp tục, trong khi không có phương án thay thế đủ hiệu lực.

Các ví dụ:
- Một nhà cung cấp viễn thông duy nhất cho kênh giao dịch.
- Một tài khoản quản trị hoặc một người duy nhất nắm quyền khôi phục.
- Một region cloud duy nhất cho ứng dụng và backup.
- Một khóa mã hóa không có cơ chế khôi phục phù hợp.
- Một dịch vụ định danh dùng chung cho nhiều hệ thống.
- Một nhà thầu phụ vận hành thành phần không thể thay thế nhanh.

Cần xem xét cả điểm lỗi kỹ thuật lẫn tổ chức. Một quy trình có hai hệ thống dự phòng nhưng chỉ một nhân sự biết vận hành vẫn có thể có SPOF về năng lực.

Đánh giá nên ghi:
- Thành phần và dịch vụ bị ảnh hưởng.
- Mức phụ thuộc và thời gian thay thế.
- Khả năng phát hiện và chuyển đổi.
- Điều kiện để phương án dự phòng hoạt động.
- Bằng chứng kiểm thử.
- Hành động giảm phụ thuộc và owner.

## 15. Quản lý phụ thuộc nhà cung cấp và chuỗi cung ứng

Một nhà cung cấp có thể hỗ trợ nhiều CBS hoặc một CBS có thể phụ thuộc nhiều nhà cung cấp. Cần đánh giá khả năng lan truyền khi nhà cung cấp hoặc nhà thầu phụ gặp sự cố.

Các nội dung:
- Danh sách nhà cung cấp trực tiếp và nhà thầu phụ trọng yếu.
- Dịch vụ và thành phần họ cung cấp.
- Dữ liệu và quyền truy cập.
- Địa điểm cung cấp và xử lý dữ liệu.
- SLA, RTO/RPO và điều khoản thông báo.
- Khả năng khôi phục và báo cáo assurance.
- Kế hoạch thay thế và chuyển đổi.
- Mức độ tập trung vào một provider.
- Quyền audit, cung cấp bằng chứng và hỗ trợ điều tra.
- Nghĩa vụ khi kết thúc hợp đồng.

Không nên giả định SLA của nhà cung cấp bằng với mục tiêu liên tục của CBS. SLA có thể đo mức cung cấp một thành phần, trong khi dịch vụ kinh doanh cần kết quả tổng thể qua nhiều thành phần và nhiều tổ chức.

## 16. Phân loại và xếp hạng dịch vụ

Tổ chức có thể dùng các mức trọng yếu để phân loại dịch vụ, nhưng cần định nghĩa tiêu chí và cơ chế phê duyệt.

Ví dụ:

| Mức | Mô tả | Hướng quản lý |
|---|---|---|
| Critical | Gián đoạn vượt ngưỡng có thể gây hậu quả không thể chấp nhận đối với khách hàng, hoạt động thiết yếu hoặc nghĩa vụ | BIA chi tiết, impact tolerance, chiến lược phục hồi, kiểm thử kịch bản và giám sát lãnh đạo |
| High | Tác động lớn nhưng có thể chịu gián đoạn dài hơn hoặc có phương án thay thế hữu hiệu | BIA, mục tiêu phục hồi, kế hoạch liên tục và kiểm thử định kỳ |
| Medium | Tác động có giới hạn, có thể duy trì bằng phương án thủ công hoặc dịch vụ thay thế | Kế hoạch xử lý gián đoạn phù hợp, ưu tiên phục hồi sau dịch vụ trọng yếu |
| Low | Tác động thấp, ít phụ thuộc và dễ thay thế | Quy trình khôi phục cơ bản và quản lý theo chuẩn |

Không nên gán mức chỉ theo điểm trung bình. Một dịch vụ có tác động nghiêm trọng đến an toàn hoặc nghĩa vụ bắt buộc có thể cần được xếp Critical dù các chiều khác thấp. Cần ghi rõ lý do, dữ liệu và người phê duyệt.

## 17. Quy trình xác định Critical Business Service

Quy trình thực tế có thể gồm 10 bước:

~~~mermaid
flowchart TD
    A["Thu thập danh mục dịch vụ"] --> B["Mô tả người nhận và kết quả"]
    B --> C["Xác định ranh giới và kênh"]
    C --> D["Đánh giá tác động theo thời gian"]
    D --> E["Xác định impact tolerance và MBCO"]
    E --> F["Lập bản đồ phụ thuộc"]
    F --> G["Đánh giá điểm lỗi đơn và phương án thay thế"]
    G --> H["Xếp hạng và đề xuất CBS"]
    H --> I["Rà soát liên chức năng và phê duyệt"]
    I --> J["Đăng ký, giám sát và rà soát lại"]
~~~

### Bước 1: Thu thập danh mục dịch vụ

Lấy đầu vào từ danh mục sản phẩm, dịch vụ khách hàng, quy trình nghiệp vụ, SLA, hợp đồng, CMDB, danh mục nhà cung cấp và các đơn vị vận hành. Không suy ra CBS chỉ từ danh mục hệ thống.

### Bước 2: Mô tả người nhận và kết quả

Viết mô tả ngắn theo cấu trúc: tổ chức cung cấp kết quả gì, cho ai, qua kênh nào và trong điều kiện nào.

### Bước 3: Xác định ranh giới

Xác định điểm bắt đầu, kết thúc, phạm vi chức năng, địa lý, thời gian và các kênh thay thế.

### Bước 4: Đánh giá tác động theo thời gian

Xem xét hậu quả khi dịch vụ ngừng hoặc suy giảm trong các khoảng thời gian phù hợp với đặc thù nghiệp vụ.

### Bước 5: Xác định impact tolerance và MBCO

Đề xuất mức gián đoạn/suy giảm tối đa và mức dịch vụ tối thiểu cần duy trì. Ghi căn cứ và giả định.

### Bước 6: Lập bản đồ phụ thuộc

Xác định quy trình, con người, hệ thống, dữ liệu, địa điểm, nhà cung cấp và dịch vụ nội bộ cần thiết.

### Bước 7: Đánh giá SPOF và phương án thay thế

Kiểm tra thành phần không có dự phòng, thời gian chuyển đổi và khả năng vận hành phương án thủ công.

### Bước 8: Xếp hạng và đề xuất CBS

So sánh với tiêu chí, ngưỡng và khẩu vị. Ghi lý do cho việc đưa vào hoặc loại khỏi danh sách trọng yếu.

### Bước 9: Rà soát liên chức năng và phê duyệt

Business owner, operations, risk, security, technology, compliance và vendor management xác nhận phần trách nhiệm của mình. Cấp có thẩm quyền phê duyệt danh sách.

### Bước 10: Đăng ký, giám sát và rà soát lại

Đưa dịch vụ vào CBS Register, gắn owner, BIA, service map, continuity plan, KRI và ngày review.

## 18. Critical Business Service Register

CBS Register là hồ sơ chuẩn ghi nhận các dịch vụ trọng yếu và cơ sở quản trị của chúng.

Các trường gợi ý:

| Nhóm | Trường dữ liệu | Mục đích |
|---|---|---|
| Định danh | CBS ID, tên dịch vụ, mô tả | Nhận diện thống nhất |
| Người nhận | Nhóm khách hàng, người thụ hưởng, đối tác | Xác định đối tượng chịu tác động |
| Kết quả | Outcome, chức năng và kênh cung cấp | Mô tả dịch vụ thực tế |
| Phạm vi | Pháp nhân, đơn vị, địa lý, thời gian | Xác định ranh giới |
| Trọng yếu | Criticality, tiêu chí và rationale | Giải thích quyết định |
| Tác động | BIA, impact dimensions, time profile | Ghi tác động theo thời gian |
| Tolerance | Impact tolerance, MTPD/MAO, MBCO | Đặt giới hạn và mức duy trì |
| Phục hồi | RTO/RPO và recovery priority | Chuyển yêu cầu thành mục tiêu kỹ thuật |
| Phụ thuộc | Process, people, technology, data, site, supplier | Lập bản đồ nguồn lực |
| Rủi ro | Risk ID, SPOF, concentration, residual risk | Liên kết quản trị rủi ro |
| Kiểm soát | Continuity control, monitoring, test | Theo dõi năng lực chống chịu |
| Trách nhiệm | Service owner, process owner, approver | Xác định accountability |
| Vòng đời | Ngày phê duyệt, ngày review, thay đổi | Duy trì tính cập nhật |

Register cần có mã định danh ổn định và liên kết với BIA, Business Continuity Plan, Disaster Recovery Plan, Asset Register, Vendor Register, Risk Register và Incident Register.

## 19. Chiến lược liên tục kinh doanh cho CBS

Sau khi xác định CBS và phụ thuộc, tổ chức lựa chọn chiến lược duy trì hoặc phục hồi. Chiến lược phải đáp ứng impact tolerance và khả năng thực tế.

Các nhóm chiến lược:
- **Phòng ngừa:** giảm xác suất gián đoạn bằng kiểm soát, bảo trì, phân tách và quản lý thay đổi.
- **Dự phòng:** có năng lực thay thế như site dự phòng, region khác hoặc nhà cung cấp thứ hai.
- **Chuyển đổi:** chuyển tải, giao dịch hoặc nhân sự sang kênh khác.
- **Hoạt động tối thiểu:** duy trì chức năng thiết yếu với công suất giới hạn.
- **Thủ công:** dùng quy trình dự phòng có kiểm soát khi công nghệ không khả dụng.
- **Khôi phục:** khôi phục hệ thống, dữ liệu, quy trình và backlog.
- **Thoát hoặc thay thế:** chuyển khỏi nhà cung cấp hoặc nền tảng không còn đáp ứng.

Chiến lược cần đánh giá cả điều kiện kích hoạt, năng lực, chi phí, nhân sự, dữ liệu và thời gian chuẩn bị. Một phương án dự phòng chỉ có giá trị khi có thể kích hoạt và vận hành trong điều kiện sự cố thực tế.

## 20. Liên kết CBS với Business Continuity Plan và Disaster Recovery

Business Continuity Plan (BCP) mô tả cách duy trì hoạt động ở mức chấp nhận được trong khi gián đoạn diễn ra. Disaster Recovery Plan (DRP) tập trung khôi phục công nghệ, hệ thống và dữ liệu. Hai kế hoạch cần hỗ trợ cùng một kết quả dịch vụ.

| Thành phần | Trọng tâm | Câu hỏi |
|---|---|---|
| CBS Register | Dịch vụ nào trọng yếu | Cần bảo vệ kết quả nào? |
| BIA | Tác động và ưu tiên | Gián đoạn ảnh hưởng thế nào theo thời gian? |
| BCP | Duy trì nghiệp vụ | Làm sao tiếp tục ở mức tối thiểu? |
| DRP | Khôi phục công nghệ | Hệ thống và dữ liệu được khôi phục ra sao? |
| Incident Response Plan | Xử lý sự kiện | Làm sao phát hiện, kiểm soát và điều tra sự cố? |
| Crisis Management Plan | Quyết định cấp lãnh đạo | Ai điều phối và truyền thông khi khủng hoảng? |

Một DRP có thể khôi phục database đúng RTO nhưng CBS vẫn chưa hoạt động nếu thiếu nhân sự, nhà cung cấp kết nối hoặc quy trình đối soát. Cần kiểm thử end-to-end ở cấp dịch vụ, không chỉ kiểm tra từng thành phần riêng lẻ.

## 21. Kiểm thử khả năng chống chịu của dịch vụ

Kiểm thử cần chứng minh dịch vụ có thể duy trì hoặc phục hồi trong kịch bản phù hợp, trong phạm vi impact tolerance đã xác định.

Các loại kiểm thử:
- Tabletop exercise để kiểm tra quyết định và phối hợp.
- Kiểm thử BCP và quy trình thủ công.
- Restore test cho dữ liệu và hệ thống.
- Failover test giữa vùng hoặc địa điểm.
- Kiểm thử mất nhà cung cấp hoặc kết nối.
- Kiểm thử mất nhân sự chủ chốt.
- Kiểm thử suy giảm công suất hoặc backlog tăng cao.
- Kiểm thử khôi phục toàn bộ chuỗi dịch vụ.
- Diễn tập truyền thông với khách hàng và đối tác.

Kịch bản nên xem xét nhiều sự cố đồng thời, ví dụ mất cloud region cùng lúc nhà cung cấp viễn thông suy giảm. Kết quả kiểm thử cần ghi phạm vi, giả định, thời gian thực tế, điểm thất bại, hành động khắc phục và người chịu trách nhiệm.

## 22. Quản lý sự cố ảnh hưởng đến CBS

Khi CBS bị gián đoạn hoặc có nguy cơ vượt impact tolerance, tổ chức cần có cơ chế nhận diện, phân loại, escalation và điều phối.

Quy trình ở mức khái quát:
1. Phát hiện sự kiện qua monitoring, nhân viên, khách hàng hoặc nhà cung cấp.
2. Xác định CBS, phạm vi, kênh và nhóm người nhận bị ảnh hưởng.
3. Đánh giá mức suy giảm và thời gian đã gián đoạn.
4. So sánh với ngưỡng escalation và impact tolerance.
5. Kích hoạt incident response, BCP hoặc crisis management khi cần.
6. Phân công incident commander và service owner.
7. Ưu tiên bảo vệ con người, dữ liệu và giao dịch.
8. Kích hoạt phương án thay thế hoặc mức dịch vụ tối thiểu.
9. Thông báo cho khách hàng, đối tác và cơ quan theo nghĩa vụ áp dụng.
10. Theo dõi khôi phục, xử lý backlog và xác minh kết quả.
11. Thực hiện post-incident review và cập nhật BIA, risk và service map.

Không nên chờ đến khi vượt impact tolerance mới bắt đầu escalation. Cần có ngưỡng cảnh báo sớm để đội vận hành có thời gian kích hoạt phương án.

## 23. Giám sát và chỉ báo rủi ro của CBS

CBS cần được giám sát bằng cả chỉ số kỹ thuật và chỉ số kết quả dịch vụ.

| Chỉ số / KRI | Ví dụ cách đo | Ý nghĩa |
|---|---|---|
| Service availability | Thời gian dịch vụ sẵn sàng / tổng thời gian theo định nghĩa | Đo khả năng cung cấp |
| Transaction success rate | Giao dịch thành công / tổng giao dịch hợp lệ | Đo kết quả thực tế |
| Backlog age | Tuổi của yêu cầu hoặc giao dịch chưa xử lý | Phát hiện nguy cơ vượt tolerance |
| Recovery time | Thời gian từ gián đoạn đến mức dịch vụ mục tiêu | So với mục tiêu phục hồi |
| Data loss window | Khoảng dữ liệu bị mất hoặc phải tái tạo | So với RPO |
| Capacity headroom | Năng lực còn lại so với nhu cầu | Phát hiện nguy cơ quá tải |
| Supplier health | SLA, incident và tình trạng nhà cung cấp trọng yếu | Theo dõi phụ thuộc |
| Dependency test coverage | Tỷ lệ phụ thuộc trọng yếu đã được kiểm thử | Đo độ bao phủ |
| Open continuity actions | Số hành động kiểm thử hoặc audit còn mở | Theo dõi điểm yếu |
| Impact tolerance proximity | Mức thời gian hoặc suy giảm còn lại trước ngưỡng | Cảnh báo escalation |
| Manual workaround readiness | Tình trạng nhân sự, tài liệu và công cụ thủ công | Đánh giá khả năng duy trì |

Cần định nghĩa công thức, nguồn dữ liệu, tần suất và owner. Một chỉ số availability cao không chứng minh dịch vụ đạt kết quả nếu giao dịch bị treo hoặc khách hàng không thể hoàn thành mục tiêu.

## 24. Quản trị thay đổi và rà soát lại CBS

Dịch vụ có thể thay đổi trọng yếu khi:
- Thêm sản phẩm, kênh hoặc nhóm khách hàng.
- Mở rộng địa bàn hoặc giờ cung cấp.
- Thay đổi quy trình hoặc mô hình vận hành.
- Chuyển hệ thống lên cloud hoặc thay nhà cung cấp.
- Thay đổi kiến trúc, dữ liệu hoặc tích hợp.
- Sáp nhập, tách đơn vị hoặc thay đổi pháp nhân.
- Thay đổi nghĩa vụ pháp lý, hợp đồng hoặc SLA.
- Tăng quy mô giao dịch hoặc mức độ phụ thuộc.
- Xuất hiện sự cố hoặc kết quả kiểm thử cho thấy tolerance không phù hợp.

Quy trình thay đổi nên yêu cầu:
1. Xác định CBS bị ảnh hưởng.
2. Đánh giá tác động đến người nhận và kết quả dịch vụ.
3. Cập nhật BIA và impact tolerance nếu cần.
4. Cập nhật service map và phụ thuộc.
5. Đánh giá rủi ro và kiểm soát mới.
6. Xác nhận năng lực BCP/DRP và nguồn lực.
7. Kiểm thử trước khi đưa thay đổi vào vận hành.
8. Phê duyệt và cập nhật register.

Rà soát định kỳ cần được thực hiện theo chính sách, đồng thời theo sự kiện. Không nên chờ đến kỳ BIA hằng năm nếu dịch vụ vừa thay đổi đáng kể.

## 25. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Board / Executive management | Phê duyệt khẩu vị, danh sách CBS và giám sát khả năng chống chịu |
| Business service owner | Chịu trách nhiệm tổng thể về kết quả và mức trọng yếu của dịch vụ |
| Process owner | Quản lý quy trình tạo ra kết quả dịch vụ |
| Business continuity manager | Điều phối BIA, BCP, diễn tập và cải tiến |
| Risk / GRC | Hỗ trợ đánh giá, khẩu vị, register và báo cáo |
| IT / Service owner | Quản lý hệ thống, SLA, vận hành và phục hồi |
| Security / CISO function | Đánh giá rủi ro an toàn thông tin và kiểm soát bảo vệ |
| Data owner | Xác định dữ liệu, chất lượng, quyền và yêu cầu phục hồi |
| Vendor manager | Quản lý phụ thuộc và cam kết của nhà cung cấp |
| Incident commander | Điều phối ứng phó khi sự cố ảnh hưởng dịch vụ |
| Crisis management team | Đưa ra quyết định cấp tổ chức và điều phối truyền thông |
| Internal audit | Đánh giá độc lập thiết kế và hiệu lực theo phạm vi |

Business service owner chịu trách nhiệm về dịch vụ tổng thể, kể cả khi một phần được thuê ngoài. Các owner công nghệ và nhà cung cấp chịu trách nhiệm đối với thành phần thuộc phạm vi của họ; cần có cơ chế phối hợp và báo cáo rõ ràng.

## 26. Báo cáo quản trị và bằng chứng

Một hồ sơ CBS cần cho phép truy nguyên từ quyết định trọng yếu đến BIA, phụ thuộc, kế hoạch và kết quả kiểm thử.

Các hồ sơ cần duy trì:
- CBS Register và quyết định phê duyệt.
- Service description và service boundary.
- BIA và đường cong tác động theo thời gian.
- Impact tolerance, MTPD/MAO, RTO, RPO và MBCO.
- Service map, data flow và dependency map.
- Risk Register và các kịch bản rủi ro.
- Business Continuity Plan và Disaster Recovery Plan.
- Danh sách nhà cung cấp và hợp đồng hỗ trợ.
- Kết quả kiểm thử, diễn tập và post-exercise action.
- KRI, dashboard và báo cáo sự cố.
- Biên bản rà soát, thay đổi và phê duyệt.
- Hồ sơ truyền thông và liên hệ khẩn cấp.

Bằng chứng cần có phiên bản, ngày, phạm vi, người lập và người phê duyệt. Nếu một mục tiêu phục hồi chỉ tồn tại trong tài liệu mà chưa được kiểm thử, cần ghi rõ đây là mục tiêu thiết kế, chưa phải năng lực đã chứng minh.

## 27. Ví dụ: Critical Business Service xử lý thanh toán

Một tổ chức cung cấp dịch vụ thanh toán số cho khách hàng cá nhân và doanh nghiệp. Khách hàng sử dụng ứng dụng, website và API đối tác để khởi tạo giao dịch.

### 27.1. Mô tả dịch vụ

- **Tên:** Dịch vụ xử lý thanh toán.
- **Người nhận:** Khách hàng, đối tác chấp nhận thanh toán và đơn vị quyết toán.
- **Kết quả:** Giao dịch hợp lệ được tiếp nhận, xác thực, xử lý, ghi nhận và trả kết quả chính xác.
- **Kênh:** Ứng dụng, website và API.
- **Phạm vi:** Giao dịch trong phạm vi dịch vụ và thị trường đã xác định.

### 27.2. Đánh giá tác động

Các chiều tác động gồm:
- Khách hàng không thể thanh toán hoặc không biết giao dịch thành công hay thất bại.
- Giao dịch bị treo hoặc xử lý trùng.
- Đối tác không thể đối soát.
- Backlog tăng và gây quá tải khi phục hồi.
- Nghĩa vụ hợp đồng hoặc quy định có thể bị ảnh hưởng.
- Niềm tin của khách hàng giảm nếu thông tin trạng thái không chính xác.

### 27.3. Đề xuất tolerance và mức tối thiểu

Tổ chức xác định các ngưỡng dựa trên BIA, hợp đồng và dữ liệu giao dịch thực tế. Ví dụ minh họa:
- Dịch vụ không được gián đoạn vượt ngưỡng thời gian đã phê duyệt.
- Khi suy giảm, ưu tiên giao dịch thiết yếu và thông báo trạng thái rõ ràng.
- Không xác nhận thành công khi chưa có kết quả xử lý đáng tin cậy.
- Giao dịch chờ phải được lưu để đối soát và xử lý sau phục hồi.
- Mức mất dữ liệu phải nằm trong RPO được phê duyệt.

Các giá trị cụ thể cần được xác định từ BIA và năng lực kiểm thử; không lấy các con số minh họa làm tiêu chuẩn chung.

### 27.4. Lập bản đồ phụ thuộc

Dịch vụ phụ thuộc:
- Quy trình tiếp nhận và xác thực giao dịch.
- Payment API, database và ledger.
- IAM, KMS và secret management.
- Cloud platform, network và DNS.
- Nhà cung cấp kết nối ngân hàng.
- SIEM, SOC và incident response.
- Nhân sự vận hành, đối soát và hỗ trợ khách hàng.
- Backup, replica và vùng phục hồi.

### 27.5. Chiến lược và kiểm thử

Tổ chức xây dựng:
- Năng lực dự phòng cho thành phần trọng yếu.
- Kênh xử lý tối thiểu khi một kênh bị gián đoạn.
- Quy trình xử lý giao dịch chờ và chống trùng.
- Backup và restore test.
- Failover exercise.
- Phương án liên hệ nhà cung cấp và đối tác.
- Runbook truyền thông và cập nhật trạng thái cho khách hàng.

Kết quả diễn tập được đối chiếu với impact tolerance. Nếu thời gian thực tế vượt ngưỡng hoặc dữ liệu không thể đối soát, cần mở hành động khắc phục và đánh giá lại rủi ro.

## 28. Những sai lầm thường gặp

- **Đồng nhất CBS với hệ thống quan trọng:** bỏ qua kết quả dịch vụ và người nhận.
- **Chỉ xét doanh thu:** không xem xét an toàn, quyền lợi khách hàng và nghĩa vụ.
- **Mô tả dịch vụ quá rộng:** không xác định được ranh giới và owner.
- **Không đánh giá tác động theo thời gian:** chỉ ghi một mức High/Medium/Low.
- **Nhầm RTO với impact tolerance:** mục tiêu kỹ thuật không phản ánh đầy đủ mức tác động dịch vụ.
- **Không xác định MBCO:** không biết phải duy trì chức năng nào khi suy giảm.
- **Bỏ qua phụ thuộc ngoài tổ chức:** không xem nhà cung cấp, nhà thầu phụ và dịch vụ dùng chung.
- **Chỉ lập sơ đồ kỹ thuật:** không liên kết thành phần với kết quả dịch vụ.
- **Không kiểm tra SPOF:** giả định có dự phòng vì có nhiều máy chủ hoặc nhiều vùng.
- **Không kiểm thử end-to-end:** từng hệ thống đạt mục tiêu nhưng dịch vụ vẫn không phục hồi.
- **Không có owner:** register có tên dịch vụ nhưng không có người chịu trách nhiệm.
- **Không cập nhật sau thay đổi:** BIA và service map nhanh chóng lỗi thời.
- **Dùng SLA nhà cung cấp thay cho yêu cầu dịch vụ:** bỏ qua phần phụ thuộc còn lại.
- **Coi kế hoạch là năng lực đã chứng minh:** không kiểm thử hoặc không lưu kết quả.

## 29. Checklist xác định và quản trị Critical Business Service

1. Dịch vụ có được mô tả theo kết quả mà khách hàng hoặc người thụ hưởng cần không?
2. Người nhận, kênh, phạm vi và ranh giới dịch vụ đã rõ chưa?
3. Tiêu chí trọng yếu có bao gồm tác động khách hàng, tài chính, pháp lý, hoạt động và an toàn không?
4. Tác động có được phân tích theo thời gian và các mức suy giảm không?
5. Impact tolerance, MTPD/MAO, RTO, RPO và MBCO có được phân biệt và phê duyệt không?
6. BIA có dựa trên dữ liệu, hợp đồng, nghĩa vụ và giả định được ghi nhận không?
7. Service map có bao phủ con người, quy trình, công nghệ, dữ liệu, địa điểm và nhà cung cấp không?
8. SPOF, concentration risk và phương án thay thế đã được đánh giá chưa?
9. CBS có service owner và các owner phụ thuộc rõ ràng không?
10. BCP, DRP và Incident Response có hỗ trợ cùng một kết quả dịch vụ không?
11. Kịch bản kiểm thử có phản ánh gián đoạn thực tế và nhiều phụ thuộc đồng thời không?
12. Kết quả kiểm thử có được so sánh với impact tolerance và có action khắc phục không?
13. KRI và ngưỡng escalation có thể cảnh báo trước khi vượt tolerance không?
14. Thay đổi dịch vụ, dữ liệu, kiến trúc và nhà cung cấp có kích hoạt đánh giá lại không?
15. Register, BIA, service map, kế hoạch và evidence có liên kết và được cập nhật không?

## 30. Bài tập thực hành

Một tổ chức cung cấp dịch vụ quản lý hồ sơ khách hàng và xử lý yêu cầu hỗ trợ trực tuyến. Dịch vụ được cung cấp qua ứng dụng web, mobile, tổng đài và API cho đối tác. Hệ thống chạy trên cloud, sử dụng nhà cung cấp định danh, nền tảng email, dịch vụ SMS và nhà thầu hỗ trợ kỹ thuật.

Hãy xây dựng hồ sơ Critical Business Service:
1. Mô tả kết quả dịch vụ và nhóm người nhận.
2. Xác định ranh giới, kênh và các mức suy giảm.
3. Đề xuất tiêu chí xác định mức trọng yếu.
4. Phân tích tác động theo thời gian đối với khách hàng, hoạt động, tài chính và nghĩa vụ.
5. Đề xuất impact tolerance và MBCO có căn cứ.
6. Xác định RTO/RPO cho các hệ thống hỗ trợ và kiểm tra tính nhất quán.
7. Lập service map gồm con người, quy trình, công nghệ, dữ liệu, địa điểm và nhà cung cấp.
8. Tìm SPOF, phụ thuộc dùng chung và phương án thay thế.
9. Đề xuất BCP, DRP và kịch bản kiểm thử end-to-end.
10. Xác định service owner, KRI, ngưỡng escalation và lịch rà soát.

Kết quả cần được ghi trong CBS Register và liên kết với BIA, Risk Register, Asset Register, Vendor Register, BCP và DRP. Mọi mục tiêu chưa được kiểm thử cần được ghi là chưa xác minh.

Critical Business Service giúp tổ chức xác định chính xác kết quả nào cần được bảo vệ khi xảy ra gián đoạn. Khi dịch vụ được mô tả từ góc nhìn người nhận, tác động được phân tích theo thời gian, giới hạn chịu đựng được phê duyệt, phụ thuộc được lập bản đồ và năng lực duy trì/phục hồi được kiểm thử, tổ chức có thể ưu tiên nguồn lực đúng chỗ và quản trị khả năng chống chịu dựa trên bằng chứng.
