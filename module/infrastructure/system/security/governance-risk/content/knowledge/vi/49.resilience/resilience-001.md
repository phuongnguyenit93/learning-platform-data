# Operational resilience

Operational resilience (khả năng chống chịu vận hành) là năng lực của tổ chức trong việc duy trì các dịch vụ quan trọng ở mức có thể chấp nhận khi xảy ra gián đoạn, thích ứng với điều kiện thay đổi và khôi phục hoạt động sau sự cố. Mục tiêu không phải là loại bỏ mọi sự cố, mà là bảo đảm tổ chức hiểu điều gì cần được duy trì, mức gián đoạn nào có thể chấp nhận, phụ thuộc nào có thể làm dịch vụ ngừng hoạt động và cách ứng phó khi các biện pháp phòng ngừa thất bại.

Gián đoạn có thể bắt nguồn từ tấn công mạng, lỗi phần mềm, cấu hình sai, mất điện, thiên tai, lỗi con người, nhà cung cấp ngừng dịch vụ, sự cố viễn thông, thiếu nhân sự hoặc sự kiện xảy ra đồng thời ở nhiều hệ thống. Một sự cố nhỏ ở thành phần dùng chung cũng có thể ảnh hưởng đến nhiều dịch vụ. Vì vậy, operational resilience cần nhìn toàn bộ hoạt động và các phụ thuộc của nó, thay vì chỉ xem xét khả năng sẵn sàng của một máy chủ hay ứng dụng.

Trong quản trị rủi ro an toàn thông tin, operational resilience kết nối quản trị rủi ro, an ninh mạng, quản lý dịch vụ, tính liên tục kinh doanh, phục hồi thảm họa, quản lý nhà cung cấp và ứng phó khủng hoảng. Tổ chức cần biết dịch vụ nào quan trọng, nguồn lực nào hỗ trợ dịch vụ, điểm thất bại nào có thể gây tác động lớn, ai ra quyết định khi gián đoạn và bằng chứng nào cho thấy phương án phục hồi hoạt động được trong thực tế.

## Operational resilience là gì?

Operational resilience là khả năng dự đoán, phòng bị, chống chịu, ứng phó, thích ứng, phục hồi và học hỏi từ các sự cố làm gián đoạn hoạt động. Phạm vi thường bao gồm con người, quy trình, công nghệ, dữ liệu, cơ sở vật chất, nhà cung cấp, đối tác và các điều kiện bên ngoài.

Một tổ chức có operational resilience tốt có thể:

- xác định những dịch vụ và kết quả cần được duy trì;
- hiểu các quy trình, hệ thống, dữ liệu và bên thứ ba hỗ trợ dịch vụ;
- xác định mức độ gián đoạn tối đa có thể chấp nhận;
- nhận diện kịch bản có thể làm dịch vụ vượt ngưỡng chịu đựng;
- xây dựng phương án phòng ngừa, ứng phó và phục hồi phù hợp;
- đưa ra quyết định nhanh khi thông tin chưa đầy đủ;
- kiểm thử các phương án trong điều kiện gần với thực tế;
- theo dõi điểm yếu, hành động khắc phục và rủi ro còn lại;
- cập nhật khả năng chống chịu khi dịch vụ, công nghệ hoặc môi trường thay đổi.

Khả năng chống chịu không đồng nghĩa với việc hệ thống không bao giờ ngừng hoạt động. Một dịch vụ vẫn có thể bị gián đoạn, nhưng tổ chức cần biết tác động sẽ diễn ra như thế nào, ai bị ảnh hưởng, thời gian nào là giới hạn, phương án nào cần kích hoạt và cách phục hồi an toàn.

## Phân biệt operational resilience với các khái niệm liên quan

Operational resilience có phạm vi rộng và kết nối nhiều năng lực chuyên môn. Các khái niệm dưới đây hỗ trợ lẫn nhau nhưng có trọng tâm khác nhau.

| Khái niệm | Trọng tâm | Mối quan hệ với operational resilience |
|---|---|---|
| Business continuity management (BCM) | Duy trì hoạt động kinh doanh khi xảy ra gián đoạn | Cung cấp phân tích tác động, chiến lược và kế hoạch duy trì hoạt động |
| Business continuity plan (BCP) | Hướng dẫn duy trì quy trình và dịch vụ trong sự cố | Là một phần của khả năng ứng phó và duy trì dịch vụ |
| Disaster recovery (DR) | Khôi phục công nghệ, dữ liệu và hạ tầng sau sự cố lớn | Hỗ trợ khôi phục các thành phần công nghệ của dịch vụ |
| Incident management | Phát hiện, phân loại, điều phối và xử lý sự cố | Giúp tổ chức kiểm soát sự kiện và giảm tác động ban đầu |
| Crisis management | Điều hành sự kiện nghiêm trọng có ảnh hưởng rộng và cần quyết định cấp cao | Xử lý quyết định chiến lược, truyền thông và phối hợp liên tổ chức |
| Cyber resilience | Duy trì và phục hồi năng lực trước các sự kiện an ninh mạng | Tập trung vào mối đe dọa và kiểm soát liên quan đến không gian mạng |
| High availability | Thiết kế hệ thống giảm gián đoạn ngoài dự kiến | Là một năng lực kỹ thuật hỗ trợ tính liên tục của dịch vụ |
| Operational risk management | Nhận diện và kiểm soát rủi ro từ quy trình, con người, hệ thống và sự kiện bên ngoài | Cung cấp cách đánh giá rủi ro làm suy giảm khả năng chống chịu |

Một kế hoạch DR có thể khôi phục cơ sở dữ liệu đúng thời hạn nhưng dịch vụ vẫn chưa hoạt động vì thiếu nhân sự, kết nối với nhà cung cấp hoặc quy trình xác minh giao dịch. Operational resilience xem xét kết quả dịch vụ đầu cuối, không chỉ trạng thái của từng thành phần công nghệ.

## Xác định dịch vụ quan trọng

Điểm khởi đầu là xác định dịch vụ mà sự gián đoạn có thể gây tác động không thể chấp nhận đối với khách hàng, người dùng, tổ chức, thị trường hoặc các bên liên quan. Dịch vụ quan trọng có thể là dịch vụ hướng ra bên ngoài như thanh toán, giao dịch, chăm sóc khách hàng hoặc dịch vụ nội bộ thiết yếu như quản lý định danh, xử lý lương hay vận hành trung tâm dữ liệu.

Không nên đồng nhất dịch vụ quan trọng với hệ thống công nghệ quan trọng. Một dịch vụ thường đi qua nhiều quy trình và hệ thống. Một hệ thống dùng chung có thể hỗ trợ nhiều dịch vụ; ngược lại, một dịch vụ có thể tiếp tục ở mức giới hạn bằng quy trình thủ công hoặc phương án thay thế khi một hệ thống ngừng hoạt động.

### Tiêu chí xác định dịch vụ quan trọng

Tổ chức có thể đánh giá:

- số lượng và nhóm khách hàng hoặc người dùng bị ảnh hưởng;
- mức độ thiết yếu đối với hoạt động và nghĩa vụ của tổ chức;
- tác động tài chính, pháp lý, tuân thủ và hợp đồng;
- tác động đến quyền, an toàn và dữ liệu của cá nhân;
- ảnh hưởng đến đối tác, chuỗi cung ứng hoặc các dịch vụ khác;
- khả năng thay thế hoặc cung cấp phương án tạm thời;
- mức độ nhạy cảm về thời gian;
- hậu quả khi gián đoạn kéo dài hoặc xảy ra vào thời điểm cao điểm.

Một dịch vụ có thể quan trọng dù số người dùng ít nếu nó hỗ trợ một hoạt động thiết yếu hoặc xử lý dữ liệu có hậu quả nghiêm trọng khi bị gián đoạn.

~~~mermaid
flowchart TD
    A[Chọn dịch vụ quan trọng] --> B[Phân tích tác động và impact tolerance]
    B --> C[Lập bản đồ phụ thuộc]
    C --> D[Phân tích kịch bản gián đoạn]
    D --> E[Thiết kế chiến lược và phương án]
    E --> F[BCP, DR và cơ chế ứng phó]
    F --> G[Kiểm thử và diễn tập]
    G --> H{Đạt ngưỡng chịu đựng?}
    H -->|Không| I[Khắc phục điểm yếu và cập nhật kế hoạch]
    I --> C
    H -->|Có| J[Giám sát và rà soát thay đổi]
    J --> B
~~~

### Mô tả dịch vụ theo kết quả

Mô tả dịch vụ cần nêu kết quả mà người dùng cần nhận được, nhóm người dùng, thời gian phục vụ, kênh cung cấp và điều kiện tối thiểu để dịch vụ được xem là hoạt động. Ví dụ, “nền tảng thanh toán” quá rộng nếu không xác định giao dịch nào cần được xử lý, khả năng tiếp nhận giao dịch ở mức nào, cách xác nhận kết quả và cách xử lý giao dịch đang dở dang.

Một bản ghi dịch vụ có thể gồm:

- mã và tên dịch vụ;
- chủ sở hữu nghiệp vụ;
- nhóm khách hàng/người dùng;
- kết quả và chức năng cốt lõi;
- thời gian và kênh cung cấp;
- tiêu chí chất lượng tối thiểu;
- nghĩa vụ và cam kết liên quan;
- phụ thuộc chính;
- mức độ tác động khi gián đoạn;
- ngưỡng chịu đựng gián đoạn;
- kế hoạch và bằng chứng kiểm thử.

## Impact tolerance và mức gián đoạn có thể chấp nhận

Impact tolerance là ngưỡng tác động tối đa mà tổ chức xác định có thể chấp nhận đối với một dịch vụ quan trọng khi xảy ra gián đoạn. Ngưỡng cần mô tả hậu quả và mức độ dịch vụ suy giảm, có thể kết hợp thời gian, số lượng giao dịch, số người dùng, khối lượng dữ liệu hoặc mức độ sai lệch.

Impact tolerance khác với mục tiêu phục hồi kỹ thuật. RTO (Recovery Time Objective) là mục tiêu thời gian khôi phục một hệ thống hoặc quy trình; RPO (Recovery Point Objective) là mức mất dữ liệu theo thời gian mà tổ chức có thể chấp nhận trong khôi phục. Impact tolerance tập trung vào tác động đến dịch vụ đầu cuối và có thể cần xem xét nhiều thành phần, quy trình và phụ thuộc cùng lúc.

Ví dụ:

- Dịch vụ tiếp nhận giao dịch phải duy trì khả năng xử lý tối thiểu trong một khoảng thời gian xác định.
- Số giao dịch chưa được xác nhận không được vượt ngưỡng đã thống nhất.
- Dữ liệu giao dịch được khôi phục phải đáp ứng yêu cầu toàn vẹn và đối soát.
- Khách hàng cần được thông báo và có kênh thay thế khi dịch vụ chính bị gián đoạn.
- Một quy trình nội bộ có thể hoạt động thủ công trong thời gian giới hạn trước khi backlog gây ảnh hưởng không thể chấp nhận.

Ngưỡng cần dựa trên phân tích tác động và yêu cầu của các bên liên quan, không chỉ dựa trên năng lực hiện tại của hệ thống. Nếu đặt ngưỡng bằng thời gian mà hạ tầng hiện có thường phục hồi, tổ chức có thể vô tình biến giới hạn năng lực thành mức tác động được chấp nhận.

### Phân biệt impact tolerance, RTO và RPO

| Chỉ tiêu | Câu hỏi trả lời | Phạm vi |
|---|---|---|
| Impact tolerance | Tác động đến dịch vụ có thể kéo dài hoặc tăng đến mức nào trước khi trở nên không thể chấp nhận? | Dịch vụ đầu cuối và các kết quả đối với người dùng/bên liên quan |
| RTO | Hệ thống hoặc quy trình cần được khôi phục trong thời gian bao lâu? | Thành phần công nghệ hoặc quy trình cụ thể |
| RPO | Có thể chấp nhận mất dữ liệu tối đa ở mức nào khi phục hồi? | Dữ liệu và điểm khôi phục |
| SLA | Mức dịch vụ nào được cam kết với khách hàng hoặc đối tác? | Quan hệ dịch vụ và điều khoản hợp đồng |

Các chỉ tiêu cần liên kết với nhau. Nếu RTO của hệ thống thanh toán dài hơn impact tolerance của dịch vụ thanh toán, kiến trúc hoặc phương án thay thế chưa đáp ứng ngưỡng chống chịu. Nếu RPO cho phép mất dữ liệu lớn hơn mức sai lệch giao dịch có thể chấp nhận, cần thay đổi chiến lược sao lưu, replication hoặc đối soát.

## Lập bản đồ các phụ thuộc

Sau khi xác định dịch vụ quan trọng và ngưỡng tác động, tổ chức cần lập bản đồ các nguồn lực hỗ trợ dịch vụ. Mapping cho biết dịch vụ phụ thuộc vào ai, quy trình nào, hệ thống nào, dữ liệu nào, địa điểm nào và nhà cung cấp nào.

Các nhóm phụ thuộc thường gồm:

- **Con người:** nhân sự chủ chốt, kỹ năng, người thay thế, quyền truy cập và khả năng làm việc từ xa.
- **Quy trình:** bước xử lý, phê duyệt, đối soát, kiểm tra và chuyển giao.
- **Công nghệ:** ứng dụng, máy chủ, cloud, mạng, thiết bị, API và hệ thống định danh.
- **Dữ liệu:** dữ liệu giao dịch, cấu hình, bản sao lưu, khóa và metadata.
- **Cơ sở vật chất:** văn phòng, trung tâm dữ liệu, nguồn điện, thiết bị và đường truyền.
- **Nhà cung cấp:** cloud provider, SaaS, viễn thông, xử lý thanh toán, hỗ trợ và nhà cung cấp phụ.
- **Bên ngoài:** ngân hàng đối tác, cơ quan, khách hàng, hạ tầng thị trường và điều kiện địa phương.

Mapping cần thể hiện mối quan hệ và điểm tập trung. Nếu ba dịch vụ quan trọng cùng phụ thuộc một dịch vụ định danh, sự cố ở thành phần dùng chung có thể ảnh hưởng đồng thời cả ba. Nếu chỉ lập danh sách từng dịch vụ riêng lẻ, tổ chức có thể bỏ qua rủi ro tương quan này.

### Ví dụ bản đồ dịch vụ

| Thành phần | Phụ thuộc của dịch vụ thanh toán | Câu hỏi về khả năng chống chịu |
|---|---|---|
| Nhân sự | Vận hành thanh toán, hỗ trợ khách hàng, xử lý sự cố | Có người thay thế và cơ chế truy cập khẩn cấp không? |
| Quy trình | Xác thực, kiểm tra gian lận, ghi nhận, đối soát | Có quy trình thủ công hoặc hàng đợi an toàn không? |
| Ứng dụng | API, dịch vụ thanh toán, cổng quản trị | Có phương án chuyển vùng hoặc rollback không? |
| Dữ liệu | Hồ sơ giao dịch, trạng thái, khóa và cấu hình | Có backup, integrity check và đối soát sau khôi phục không? |
| Hạ tầng | Cloud, mạng, DNS, định danh | Có điểm lỗi đơn lẻ hoặc phụ thuộc chung không? |
| Nhà cung cấp | Cổng thanh toán, cloud, viễn thông | Có SLA, đầu mối sự cố và phương án thay thế không? |
| Người dùng | Khách hàng, đối tác, bộ phận hỗ trợ | Có thông báo, kênh thay thế và hướng dẫn xử lý giao dịch dở dang không? |

Mapping phải được cập nhật khi thêm hệ thống, thay đổi nhà cung cấp, di chuyển dữ liệu, thay đổi nhân sự chủ chốt hoặc mở rộng dịch vụ. Bản đồ cũ có thể tạo cảm giác an toàn giả nếu không phản ánh kiến trúc và quy trình thực tế.

## Phân tích kịch bản gián đoạn

Kịch bản giúp tổ chức kiểm tra khả năng chống chịu trong các điều kiện có thể xảy ra. Không nên chỉ kiểm thử sự cố đơn lẻ, dễ dự đoán. Cần xem xét sự kiện nghiêm trọng nhưng hợp lý, kết hợp nhiều điểm lỗi hoặc kéo dài hơn dự kiến.

Ví dụ về kịch bản:

- cloud region hoặc dịch vụ nền tảng bị gián đoạn;
- tài khoản quản trị bị chiếm quyền và cần cô lập môi trường;
- ransomware làm mất khả năng sử dụng hệ thống và bản sao dữ liệu trực tuyến;
- lỗi cập nhật phần mềm làm sai lệch giao dịch;
- nhà cung cấp SaaS ngừng dịch vụ hoặc bị sự cố bảo mật;
- mất kết nối viễn thông hoặc điện tại địa điểm vận hành;
- thiếu nhân sự chủ chốt trong thời gian kéo dài;
- dữ liệu bị hỏng hoặc không thể xác minh tính toàn vẹn sau phục hồi;
- sự cố tại một nhà cung cấp phụ ảnh hưởng nhiều dịch vụ;
- nhiều sự kiện xảy ra đồng thời, làm hạn chế năng lực ứng phó.

Với mỗi kịch bản, cần xác định nguyên nhân, diễn biến có thể xảy ra, dịch vụ và phụ thuộc bị ảnh hưởng, thời gian tác động, khả năng phát hiện, quyết định cần đưa ra và cách dịch vụ có thể vượt impact tolerance.

Một cấu trúc mô tả hữu ích:

**Sự kiện khởi phát → thành phần/phụ thuộc bị ảnh hưởng → suy giảm dịch vụ → hậu quả đối với người dùng và tổ chức → ngưỡng có thể bị vượt → phương án ứng phó/phục hồi.**

Kịch bản cần đủ cụ thể để kiểm tra nhưng không nên dự đoán chính xác mọi bước của một sự cố. Mục tiêu là kiểm tra khả năng thực hiện quyết định và duy trì dịch vụ trong điều kiện khó khăn.

## Chiến lược tăng cường operational resilience

Không có một biện pháp đơn lẻ bảo đảm khả năng chống chịu. Tổ chức cần kết hợp phòng ngừa, phát hiện, ứng phó, phục hồi và thích ứng.

### Thiết kế giảm điểm lỗi đơn lẻ

- loại bỏ hoặc giảm phụ thuộc vào một thành phần duy nhất;
- phân tách vùng lỗi và giới hạn phạm vi ảnh hưởng;
- triển khai dự phòng ở các lớp cần thiết;
- tránh dùng chung thông tin xác thực và quyền quản trị không cần thiết;
- quản lý năng lực và giới hạn tải;
- đánh giá rủi ro tập trung ở nhà cung cấp hoặc vùng cloud.

### Bảo vệ dữ liệu và khả năng khôi phục

- duy trì bản sao lưu phù hợp với mức quan trọng;
- bảo vệ bản sao khỏi sửa đổi hoặc xóa trái phép;
- kiểm tra khả năng phục hồi dữ liệu và ứng dụng;
- bảo đảm có khóa, cấu hình và tài liệu cần thiết để khôi phục;
- xác minh tính toàn vẹn và đối soát sau phục hồi;
- xác định quy trình khôi phục khi tài khoản hoặc môi trường chính bị xâm phạm.

### Tăng cường khả năng phát hiện

- giám sát trạng thái dịch vụ và các phụ thuộc;
- thu thập log đủ để điều tra và xác định tác động;
- cảnh báo theo ngưỡng dịch vụ và hành vi bất thường;
- theo dõi dung lượng, độ trễ, lỗi và hàng đợi;
- xác định đầu mối trực và cơ chế chuyển cấp;
- kiểm tra khả năng hoạt động của công cụ giám sát trong sự cố.

### Chuẩn bị phương án thay thế

- quy trình thủ công có giới hạn và được kiểm soát;
- kênh giao tiếp thay thế;
- nhà cung cấp hoặc vùng dự phòng;
- khả năng chuyển tải hoặc giảm chức năng;
- quy trình ưu tiên giao dịch và khách hàng;
- kế hoạch vận hành khi thiếu nhân sự hoặc cơ sở vật chất.

Phương án thay thế cần được đánh giá rủi ro. Một quy trình thủ công không có kiểm soát có thể tạo gian lận, sai sót hoặc vi phạm quyền riêng tư. Một vùng dự phòng không được kiểm thử có thể không đáp ứng khi cần kích hoạt.

## Business continuity và disaster recovery

Business continuity (BC) tập trung duy trì các hoạt động và dịch vụ thiết yếu trong khi gián đoạn đang diễn ra. Disaster recovery (DR) tập trung khôi phục hệ thống, dữ liệu và hạ tầng sau sự cố. Hai năng lực cần được thiết kế đồng bộ để tổ chức không chỉ khôi phục công nghệ mà còn khôi phục được kết quả nghiệp vụ.

BCP thường mô tả:

- điều kiện kích hoạt và người có quyền tuyên bố;
- dịch vụ và hoạt động ưu tiên;
- vai trò, đầu mối và cơ chế liên lạc;
- phương án duy trì hoạt động thay thế;
- quy trình xử lý backlog và giao dịch tồn đọng;
- cách thông báo cho người dùng, khách hàng và đối tác;
- điều kiện quay lại hoạt động bình thường.

DR plan thường mô tả:

- hệ thống, dữ liệu và môi trường cần khôi phục;
- thứ tự khôi phục theo phụ thuộc;
- bản sao lưu, replication và điểm khôi phục;
- RTO/RPO của từng thành phần;
- quyền, khóa, cấu hình và tài liệu cần thiết;
- người thực hiện và cơ chế phê duyệt;
- bước kiểm tra tính toàn vẹn và an toàn;
- tiêu chí chuyển lại hoạt động chính thức.

BCP và DR cần dùng chung giả định, danh sách liên hệ, mức ưu tiên và tiêu chí dịch vụ. Nếu BCP yêu cầu duy trì dịch vụ trong khi DR khôi phục cơ sở dữ liệu theo thứ tự khác, hai kế hoạch có thể xung đột. Cần kiểm tra trình tự khôi phục dựa trên dịch vụ đầu cuối và các phụ thuộc.

### Business Impact Analysis (BIA)

BIA giúp xác định hoạt động nào quan trọng, hậu quả của gián đoạn theo thời gian và nguồn lực cần thiết để duy trì hoặc khôi phục. BIA cần được thực hiện cùng chủ sở hữu nghiệp vụ và các nhóm hỗ trợ.

Nội dung có thể gồm:

- dịch vụ, hoạt động và kết quả cần duy trì;
- nhóm người dùng và bên liên quan;
- tác động theo thời gian nếu dịch vụ bị gián đoạn;
- khối lượng giao dịch hoặc công việc tồn đọng;
- phụ thuộc về con người, quy trình, dữ liệu, công nghệ và nhà cung cấp;
- thời gian phục hồi mong muốn và mức mất dữ liệu có thể chấp nhận;
- nguồn lực tối thiểu để vận hành tạm thời;
- nghĩa vụ và cam kết có liên quan.

Tác động cần xem xét theo nhiều chiều như tài chính, vận hành, pháp lý, quyền riêng tư, khách hàng, uy tín và an toàn. Một dịch vụ có thể chưa tạo thiệt hại tài chính ngay trong vài giờ đầu nhưng vẫn gây tác động nghiêm trọng nếu dữ liệu bị mất hoặc khách hàng không thể thực hiện quyền, nghĩa vụ của họ.

## Incident management và crisis management

Incident management xử lý sự kiện và sự cố ở cấp vận hành: phát hiện, phân loại, điều phối, ngăn chặn, khắc phục và khôi phục. Crisis management điều hành tình huống nghiêm trọng có tác động rộng, cần quyết định cấp cao, phối hợp nhiều bên và truyền thông nhất quán.

Operational resilience cần liên kết hai năng lực này với BCP và DR:

1. **Phát hiện:** xác định dấu hiệu bất thường, mức độ và dịch vụ bị ảnh hưởng.
2. **Phân loại:** xác định sự kiện là sự cố kỹ thuật, an ninh mạng, dữ liệu, nhà cung cấp hay sự kiện vật lý; đánh giá mức độ nghiêm trọng.
3. **Kích hoạt điều phối:** chỉ định incident commander hoặc người chỉ huy; huy động nhóm chuyên môn.
4. **Đánh giá tác động dịch vụ:** so sánh tình trạng thực tế với impact tolerance và mức suy giảm.
5. **Chọn phương án:** cô lập, chuyển tải, giảm chức năng, dùng quy trình thay thế hoặc kích hoạt BCP/DR.
6. **Điều hành khủng hoảng:** chuyển cấp khi tác động vượt ngưỡng hoặc cần quyết định về khách hàng, pháp lý, nguồn lực hay truyền thông.
7. **Khôi phục:** xác minh an toàn, toàn vẹn dữ liệu, năng lực vận hành và sự sẵn sàng của các phụ thuộc.
8. **Trở lại bình thường:** chuyển dịch vụ theo kế hoạch, xử lý backlog, đối soát và thông báo.
9. **Rút kinh nghiệm:** phân tích nguyên nhân, hiệu lực kiểm soát và hành động cải tiến.

Trong sự cố an ninh mạng, khôi phục nhanh không được làm tái đưa môi trường bị xâm phạm vào hoạt động. Cần xác minh phạm vi, loại bỏ nguyên nhân, kiểm tra tính toàn vẹn, thay đổi thông tin xác thực khi cần và giám sát tăng cường sau khi phục hồi.

### Cơ chế điều hành sự cố

Tổ chức cần xác định rõ:

- ai có quyền tuyên bố sự cố nghiêm trọng hoặc kích hoạt BCP/DR;
- ai điều phối kỹ thuật và ai điều phối nghiệp vụ;
- ai quyết định giảm chức năng hoặc tạm ngừng dịch vụ;
- ai phê duyệt chuyển đổi sang môi trường dự phòng;
- ai phụ trách truyền thông nội bộ và bên ngoài;
- ai đánh giá nghĩa vụ pháp lý, hợp đồng và thông báo;
- ai xác nhận dịch vụ đủ điều kiện quay lại bình thường.

Vai trò cần có người thay thế và kênh liên lạc ngoài hệ thống chính. Nếu hệ thống email, chat hoặc danh bạ nội bộ bị ảnh hưởng, nhóm ứng phó cần có phương án liên lạc độc lập đã được kiểm thử.

## Quản lý nhà cung cấp và phụ thuộc bên thứ ba

Nhà cung cấp có thể là một phần không thể thiếu của dịch vụ quan trọng. Tổ chức cần hiểu khả năng chống chịu của nhà cung cấp và tác động nếu nhà cung cấp ngừng hoạt động, bị tấn công hoặc không thể hỗ trợ.

Đánh giá nhà cung cấp nên xem xét:

- dịch vụ và thành phần mà nhà cung cấp cung cấp;
- mức độ trọng yếu và khả năng thay thế;
- vị trí xử lý, dữ liệu và quyền truy cập;
- nhà cung cấp phụ và điểm tập trung trong chuỗi cung ứng;
- năng lực BCP/DR và kết quả diễn tập;
- RTO/RPO và SLA được cam kết;
- đầu mối thông báo và phối hợp sự cố;
- quyền nhận báo cáo, audit hoặc bằng chứng assurance;
- khả năng xuất dữ liệu, chuyển đổi và kết thúc dịch vụ.

Hợp đồng cần quy định trách nhiệm thông báo, hỗ trợ khôi phục, bảo toàn bằng chứng, cung cấp thông tin, xử lý dữ liệu và phối hợp diễn tập khi phù hợp. Cam kết SLA của nhà cung cấp cần được so sánh với impact tolerance của dịch vụ tổ chức. Nếu nhà cung cấp chỉ cam kết phục hồi sau thời gian dài hơn ngưỡng của dịch vụ, tổ chức cần biện pháp thay thế hoặc điều chỉnh kiến trúc.

### Rủi ro tập trung và phụ thuộc chung

Nhiều dịch vụ có thể cùng phụ thuộc một nhà cung cấp cloud, dịch vụ định danh, nền tảng DNS, viễn thông hoặc cổng thanh toán. Việc dùng nhiều vùng hoặc nhiều tài khoản không nhất thiết loại bỏ rủi ro nếu chúng vẫn phụ thuộc cùng một mặt phẳng quản lý, nhà cung cấp phụ hoặc cơ sở vật chất.

Tổ chức cần nhận diện:

- nhà cung cấp hoặc nền tảng hỗ trợ nhiều dịch vụ quan trọng;
- phụ thuộc chung về danh tính, mạng, DNS, khóa và quản lý cấu hình;
- nhà cung cấp phụ mà tổ chức không có quan hệ hợp đồng trực tiếp;
- giới hạn khả năng chuyển dịch vụ hoặc xuất dữ liệu;
- thời gian và chi phí thay thế;
- khả năng nhiều nhà cung cấp cùng chịu ảnh hưởng bởi một sự kiện.

Đa dạng hóa nhà cung cấp có thể giảm tập trung nhưng cũng làm tăng độ phức tạp, chi phí tích hợp và rủi ro vận hành. Cần đánh giá liệu phương án đa dạng hóa có thực sự tạo tính độc lập và có thể vận hành trong tình huống khẩn cấp.

## Kiểm thử và diễn tập operational resilience

Kế hoạch chỉ chứng minh ý định. Kiểm thử và diễn tập mới cung cấp bằng chứng về khả năng thực hiện. Tổ chức cần xây dựng chương trình kiểm thử dựa trên mức độ quan trọng, kịch bản, thay đổi và các điểm yếu đã phát hiện.

Các hình thức thường dùng:

- **Tabletop exercise:** các vai trò thảo luận kịch bản, quyết định, luồng thông tin và trách nhiệm.
- **Walkthrough:** đi qua từng bước của kế hoạch để kiểm tra tính đầy đủ và khả năng hiểu.
- **Technical recovery test:** kiểm tra khôi phục hệ thống, dữ liệu, cấu hình và quyền.
- **Failover test:** chuyển dịch vụ sang môi trường dự phòng và xác minh hoạt động.
- **Backup restore test:** khôi phục dữ liệu từ bản sao và xác minh tính toàn vẹn.
- **Supplier exercise:** phối hợp diễn tập với nhà cung cấp và các bên phụ thuộc.
- **Scenario-based resilience test:** mô phỏng một sự kiện có tác động đến nhiều thành phần và kiểm tra dịch vụ đầu cuối.

Phạm vi kiểm thử cần phù hợp với rủi ro và được kiểm soát để không gây gián đoạn ngoài dự kiến. Kiểm thử trên môi trường thật cần phê duyệt, giới hạn phạm vi, giám sát và phương án dừng. Kết quả không đạt phải được ghi nhận thành hành động khắc phục, có người phụ trách và thời hạn.

### Thiết kế kịch bản kiểm thử

Một kịch bản nên nêu:

1. dịch vụ và impact tolerance cần kiểm tra;
2. sự kiện khởi phát và giả định;
3. phụ thuộc và thành phần bị ảnh hưởng;
4. thời điểm và điều kiện bắt đầu;
5. mục tiêu kiểm thử và tiêu chí thành công;
6. vai trò tham gia và quyền quyết định;
7. dữ liệu, môi trường và phạm vi được phép;
8. cách đo thời gian, khối lượng và mức suy giảm;
9. điều kiện dừng và phương án an toàn;
10. cách ghi nhận bằng chứng và hành động sau kiểm thử.

Không nên chỉ đo thời gian bật máy chủ dự phòng. Cần xác minh người dùng có thực hiện được chức năng cốt lõi, giao dịch có chính xác, dữ liệu có đầy đủ, kiểm soát bảo mật còn hoạt động và nhóm hỗ trợ có thể xử lý vấn đề.

## Governance và trách nhiệm

Operational resilience cần được quản trị ở cấp lãnh đạo và triển khai trong các đơn vị nghiệp vụ, công nghệ và hỗ trợ. Chủ sở hữu dịch vụ chịu trách nhiệm về kết quả và impact tolerance; các nhóm kỹ thuật chịu trách nhiệm về năng lực hệ thống; các chức năng chuyên môn tư vấn và giám sát; lãnh đạo quyết định nguồn lực và rủi ro vượt thẩm quyền.

| Vai trò | Trách nhiệm chính |
|---|---|
| Hội đồng quản trị/ban điều hành | Phê duyệt định hướng, mức chấp nhận tác động, nguồn lực và giám sát rủi ro trọng yếu |
| Service owner/business owner | Xác định dịch vụ quan trọng, impact tolerance, ưu tiên và quyết định nghiệp vụ |
| Resilience/BCM lead | Điều phối khung resilience, BIA, BCP, diễn tập và báo cáo |
| IT/SRE/Platform owner | Thiết kế độ sẵn sàng, backup, DR, monitoring và năng lực phục hồi |
| Information Security | Đánh giá rủi ro an ninh, bảo vệ dữ liệu, ứng phó và xác minh phục hồi an toàn |
| Data owner/privacy/legal | Đánh giá tác động dữ liệu, quyền riêng tư, nghĩa vụ và thông báo |
| Procurement/vendor manager | Theo dõi phụ thuộc, hợp đồng, năng lực và bằng chứng của nhà cung cấp |
| Incident commander/crisis lead | Điều phối ứng phó và chuyển cấp trong sự cố |
| Risk owner | Chịu trách nhiệm về rủi ro còn lại và quyết định trong thẩm quyền |
| Internal audit/assurance | Đánh giá độc lập thiết kế và hiệu lực của governance, kế hoạch và bằng chứng |

Một người có thể kiêm nhiều vai trò ở tổ chức nhỏ, nhưng cần xác định quyền quyết định, người thay thế và cách xử lý xung đột lợi ích. Người xây dựng kế hoạch không nên là nguồn xác nhận duy nhất về hiệu lực của kế hoạch.

### Liên kết với risk management

Operational resilience cần được liên kết với risk register và quy trình xử lý rủi ro:

- ghi nhận rủi ro làm dịch vụ vượt impact tolerance;
- liên kết rủi ro với dịch vụ, tài sản và phụ thuộc;
- xác định kiểm soát phòng ngừa, phát hiện và phục hồi;
- đánh giá rủi ro vốn có và rủi ro còn lại;
- giao chủ sở hữu và thời hạn xử lý;
- chuyển cấp rủi ro vượt khẩu vị hoặc ngưỡng;
- cập nhật sau sự cố, diễn tập và thay đổi.

Chấp nhận rủi ro không đồng nghĩa với chấp nhận vi phạm nghĩa vụ bắt buộc. Nếu không thể giảm rủi ro xuống mức mong muốn, tổ chức cần xem xét thay đổi dịch vụ, giới hạn hoạt động, tăng phương án thay thế hoặc chuyển cấp theo governance.

## Chỉ số theo dõi operational resilience

Chỉ số cần giúp tổ chức biết dịch vụ quan trọng có nằm trong ngưỡng chịu đựng hay không, phụ thuộc nào đang tạo rủi ro và năng lực phục hồi có được kiểm chứng không. Nên kết hợp chỉ số kết quả, chỉ số cảnh báo sớm và bằng chứng kiểm thử.

| Chỉ số | Ý nghĩa | Lưu ý khi diễn giải |
|---|---|---|
| Tỷ lệ dịch vụ quan trọng có impact tolerance được phê duyệt | Mức độ bao phủ quản trị dịch vụ | Cần kiểm tra ngưỡng có căn cứ từ BIA và được owner chấp nhận |
| Tỷ lệ dịch vụ có mapping phụ thuộc cập nhật | Khả năng nhìn thấy các nguồn lực hỗ trợ | Kiểm tra cả nhà cung cấp phụ và điểm lỗi dùng chung |
| Số lần vượt impact tolerance | Mức độ gián đoạn vượt giới hạn | Phân tích theo dịch vụ, nguyên nhân và hậu quả |
| RTO/RPO đạt trong kiểm thử | Khả năng khôi phục kỹ thuật | So sánh với yêu cầu đầu cuối và chất lượng dữ liệu sau khôi phục |
| Tỷ lệ kiểm thử/diễn tập đạt tiêu chí | Hiệu lực của kế hoạch và năng lực thực hiện | Không chỉ đếm số cuộc diễn tập; cần xem mục tiêu và phát hiện |
| Số hành động khắc phục quá hạn | Khoảng trống chưa được xử lý | Ưu tiên hành động ảnh hưởng dịch vụ trọng yếu |
| Tỷ lệ nhà cung cấp trọng yếu được đánh giá resilience | Mức độ bao phủ chuỗi cung ứng | Cần xác minh năng lực và bằng chứng, không chỉ bảng câu hỏi |
| Thời gian phát hiện và điều phối sự cố | Năng lực nhận biết và tổ chức ứng phó | Xem chất lượng phân loại và quyết định, không chỉ tốc độ |
| Tỷ lệ phương án thay thế được kiểm chứng | Khả năng duy trì khi phương án chính thất bại | Kiểm tra quy trình, nhân sự, dữ liệu và kiểm soát |
| Số điểm lỗi đơn lẻ trọng yếu chưa có xử lý | Mức tập trung rủi ro | Theo dõi kế hoạch loại bỏ hoặc giảm ảnh hưởng |

Chỉ số cần có định nghĩa, nguồn dữ liệu, chủ sở hữu, tần suất, ngưỡng cảnh báo và hành động khi vượt ngưỡng. Một tỷ lệ kiểm thử đạt cao không chứng minh toàn bộ chương trình hiệu quả nếu kịch bản quá dễ hoặc không bao phủ dịch vụ và phụ thuộc quan trọng.

## Ví dụ: duy trì dịch vụ thanh toán khi cloud region bị gián đoạn

Một doanh nghiệp cung cấp dịch vụ thanh toán trực tuyến. Dịch vụ phụ thuộc vào ứng dụng web, API, cơ sở dữ liệu giao dịch, dịch vụ định danh, DNS, cloud platform, cổng thanh toán đối tác, viễn thông và đội vận hành. Dịch vụ được xác định là quan trọng vì khách hàng và đối tác cần xử lý giao dịch liên tục.

Trong BIA, chủ sở hữu dịch vụ xác định tác động theo thời gian: giao dịch bị treo, khách hàng không thể xác nhận thanh toán, đội hỗ trợ tăng tải và nguy cơ đối soát sai tăng lên. Impact tolerance được mô tả bằng mức thời gian gián đoạn, số giao dịch chưa xác nhận và yêu cầu toàn vẹn dữ liệu. RTO/RPO của từng thành phần được xác định để hỗ trợ ngưỡng dịch vụ.

Mapping cho thấy ứng dụng và cơ sở dữ liệu có thể chuyển vùng, nhưng DNS và một số chức năng định danh vẫn phụ thuộc vào dịch vụ dùng chung. Cổng thanh toán đối tác có quy trình xử lý giao dịch không đồng bộ. Nhóm nhận diện điểm tập trung này và bổ sung phương án liên lạc, xác minh trạng thái giao dịch cũng như quy trình xử lý hàng đợi.

Trong kịch bản cloud region bị gián đoạn, incident commander đánh giá phạm vi, chủ sở hữu dịch vụ quyết định chuyển sang chế độ suy giảm có kiểm soát, nhóm kỹ thuật kích hoạt DR, nhóm nghiệp vụ thông báo khách hàng và bộ phận hỗ trợ xử lý giao dịch chưa xác nhận. Trước khi nhận giao dịch mới, nhóm xác minh tính nhất quán cơ sở dữ liệu, trạng thái giao dịch với đối tác và khả năng ghi log.

Diễn tập cho thấy DNS cache kéo dài hơn dự kiến và một số cảnh báo không hoạt động ở vùng dự phòng. Nhóm ghi nhận hành động để điều chỉnh TTL, bổ sung giám sát độc lập và kiểm tra lại. Chỉ sau khi xác minh các điều kiện, phương án mới được coi là đạt. Ví dụ cho thấy khả năng chống chịu được đánh giá ở kết quả dịch vụ và sự phối hợp giữa công nghệ, nghiệp vụ và đối tác.

## Ví dụ: ransomware ảnh hưởng hệ thống dữ liệu

Một tổ chức phát hiện nhiều máy chủ không thể truy cập dữ liệu và có dấu hiệu tài khoản đặc quyền bị lạm dụng. Các nhóm kỹ thuật cần cô lập môi trường để ngăn lan rộng, nhưng việc cô lập cũng làm gián đoạn một số dịch vụ quan trọng.

Nhóm ứng phó xác định dịch vụ và dữ liệu bị ảnh hưởng, kích hoạt quy trình sự cố an ninh mạng và chuyển cấp khi tác động có nguy cơ vượt impact tolerance. BCP xác định hoạt động nào có thể tiếp tục qua quy trình thay thế; DR chuẩn bị khôi phục từ bản sao đã được bảo vệ. Nhóm không khôi phục ngay vào môi trường chưa được xác minh mà trước hết điều tra phạm vi, loại bỏ quyền truy cập bị xâm phạm, kiểm tra tính sạch của bản sao và xác minh tính toàn vẹn.

Chủ sở hữu nghiệp vụ ưu tiên dịch vụ theo tác động, pháp chế/quyền riêng tư đánh giá nghĩa vụ thông báo, truyền thông điều phối thông tin cho người dùng và đối tác. Sau phục hồi, nhóm đối soát dữ liệu, theo dõi tăng cường và đánh giá các điểm yếu trong quyền truy cập, backup và giám sát. Bài học được chuyển thành hành động có chủ sở hữu và thời hạn.

## Những sai lầm thường gặp

- **Chỉ tập trung vào hạ tầng:** máy chủ phục hồi nhưng dịch vụ vẫn không hoạt động vì thiếu dữ liệu, nhân sự, quy trình hoặc nhà cung cấp.
- **Không xác định dịch vụ quan trọng:** ưu tiên khôi phục theo danh sách hệ thống thay vì tác động đến người dùng và nghiệp vụ.
- **Đặt impact tolerance theo năng lực hiện có:** ngưỡng phản ánh giới hạn kỹ thuật hiện tại thay vì mức tác động có thể chấp nhận.
- **Nhầm RTO/RPO với impact tolerance:** chỉ đo khôi phục thành phần mà không xác minh kết quả dịch vụ đầu cuối.
- **Mapping phụ thuộc không đầy đủ:** bỏ qua nhà cung cấp phụ, dịch vụ dùng chung hoặc phụ thuộc về con người.
- **Chỉ kiểm thử một thành phần:** không kiểm tra quy trình nghiệp vụ, dữ liệu, đối tác và giao tiếp.
- **Dùng backup chưa kiểm chứng:** có bản sao nhưng không thể khôi phục hoặc dữ liệu không toàn vẹn.
- **Không kiểm tra phương án liên lạc độc lập:** hệ thống liên lạc chính gặp sự cố cùng lúc với dịch vụ.
- **Không quản lý rủi ro tập trung:** nhiều dịch vụ cùng phụ thuộc một nền tảng hoặc nhà cung cấp.
- **Không liên kết BCP với DR:** khôi phục công nghệ không đáp ứng thứ tự ưu tiên nghiệp vụ.
- **Không diễn tập với nhà cung cấp:** giả định bên thứ ba sẽ hỗ trợ đúng thời hạn nhưng chưa kiểm chứng.
- **Không theo dõi hành động sau diễn tập:** phát hiện được ghi nhận nhưng không có người xử lý hoặc ngày hoàn tất.
- **Chỉ đo số lần diễn tập:** không đánh giá kết quả, mức suy giảm và khả năng đáp ứng impact tolerance.

## Tự kiểm tra operational resilience

Trước khi xác nhận một dịch vụ quan trọng có khả năng chống chịu phù hợp, hãy kiểm tra dịch vụ và kết quả cần duy trì đã được mô tả; impact tolerance có căn cứ và được phê duyệt; BIA phản ánh tác động theo thời gian; mapping bao phủ con người, quy trình, công nghệ, dữ liệu, cơ sở vật chất và nhà cung cấp; kịch bản gián đoạn có tính thực tế; điểm lỗi đơn lẻ và rủi ro tập trung đã được đánh giá; BCP, DR, incident và crisis management được liên kết; RTO/RPO hỗ trợ impact tolerance; phương án thay thế có kiểm soát; nhà cung cấp có nghĩa vụ và bằng chứng phù hợp; vai trò và quyền quyết định rõ; diễn tập kiểm tra dịch vụ đầu cuối; hành động khắc phục được theo dõi; và chỉ số phản ánh hiệu lực thực tế. Nếu tổ chức không thể xác định dịch vụ nào cần duy trì, mức gián đoạn nào có thể chấp nhận hoặc cách chứng minh phương án phục hồi hoạt động, chương trình operational resilience chưa đủ cơ sở để bảo vệ dịch vụ quan trọng.
