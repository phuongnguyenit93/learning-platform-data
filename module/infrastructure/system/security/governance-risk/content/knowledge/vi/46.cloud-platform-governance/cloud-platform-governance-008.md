# Cloud exception

Cloud exception là quyết định có kiểm soát cho phép một dịch vụ, workload, tài khoản cloud hoặc nhóm tài nguyên sai khác tạm thời hoặc có điều kiện so với một chính sách, tiêu chuẩn, kiến trúc tham chiếu hay guardrail cloud đã được tổ chức phê duyệt. Ngoại lệ thường phát sinh khi nền tảng cloud, dịch vụ được chọn, yêu cầu nghiệp vụ hoặc giai đoạn chuyển đổi chưa thể đáp ứng đầy đủ một kiểm soát theo cách thông thường.

Ngoại lệ không làm mất đi rủi ro và không tự động miễn trừ nghĩa vụ pháp lý, hợp đồng hoặc yêu cầu bắt buộc. Nó ghi nhận rằng tổ chức đã hiểu sai khác, đánh giá tác động, lựa chọn biện pháp bù trừ, xác định người có thẩm quyền chấp nhận rủi ro còn lại và đặt thời hạn xem xét. Nếu không có phạm vi, chủ sở hữu, kiểm soát thay thế và điều kiện kết thúc, ngoại lệ dễ trở thành một lỗ hổng governance kéo dài.

Trong quản trị rủi ro an toàn thông tin, cloud exception cần được quản lý xuyên suốt từ lúc phát hiện sai khác đến khi khắc phục, thu hồi hoặc phê duyệt lại. Quá trình này đặc biệt quan trọng với môi trường nhiều tài khoản, subscription hoặc project; dịch vụ dùng chung; dữ liệu nhạy cảm; workload trọng yếu; và kiến trúc có nhiều nhà cung cấp.

## Cloud exception là gì?

Cloud exception là một bản ghi và quyết định chính thức cho một sai khác được xác định khỏi baseline cloud. Baseline có thể bao gồm chính sách bảo mật, tiêu chuẩn cấu hình, yêu cầu định danh, quy tắc mạng, mã hóa, logging, backup, vị trí dữ liệu, quy trình vận hành hoặc guardrail được áp dụng bằng policy-as-code.

Ví dụ:

- Một workload cũ chưa thể dùng danh tính workload hiện đại và cần dùng cơ chế xác thực chuyển tiếp trong thời gian di trú.
- Một dịch vụ cloud chưa hỗ trợ khóa do khách hàng quản lý theo cách tổ chức yêu cầu; nhóm cần đánh giá lựa chọn dịch vụ hoặc biện pháp bảo vệ thay thế.
- Một luồng logging cần tạm thời gửi đến vùng lưu trữ khác trong khi nền tảng tập trung chưa sẵn sàng.
- Một ứng dụng cần cổng mạng riêng trong thời gian chuyển đổi; phạm vi, nguồn truy cập và thời hạn phải được giới hạn.
- Một dịch vụ dùng chung chưa đáp ứng đầy đủ tiêu chuẩn tagging hoặc tự động hóa vận hành, nhưng vẫn cần biện pháp truy vết và chủ sở hữu thay thế.

Ngoại lệ cần chỉ rõ yêu cầu nào không được đáp ứng, tài nguyên nào bị ảnh hưởng, vì sao không thể đáp ứng ngay và trong điều kiện nào sai khác được chấp nhận. Một yêu cầu chung như “xin miễn chính sách cloud” không đủ để đánh giá.

## Phân biệt exception với change, waiver và risk acceptance

Các khái niệm này liên quan nhưng có mục đích khác nhau:

| Khái niệm | Mục đích | Hồ sơ hoặc quyết định cần có |
|---|---|---|
| Cloud exception | Cho phép sai khác khỏi baseline hoặc guardrail trong phạm vi và thời hạn xác định | Yêu cầu ngoại lệ, đánh giá rủi ro, biện pháp bù trừ, phê duyệt, thời hạn và điều kiện đóng |
| Change request | Kiểm soát việc thay đổi cấu hình, kiến trúc, dịch vụ hoặc môi trường | Phạm vi thay đổi, đánh giá tác động, kế hoạch triển khai, kiểm thử và rollback |
| Waiver | Miễn hoặc điều chỉnh một yêu cầu theo thẩm quyền và căn cứ được xác định | Yêu cầu được miễn, lý do, phạm vi, thẩm quyền, thời hạn và điều kiện |
| Risk acceptance | Quyết định chấp nhận rủi ro còn lại sau khi đã đánh giá và xem xét biện pháp | Kịch bản rủi ro, tác động, rủi ro còn lại, người chấp nhận và ngày rà soát |
| Deviation | Mô tả trạng thái thực tế khác với tiêu chuẩn hoặc cấu hình kỳ vọng | Sai khác, bằng chứng, mức độ ảnh hưởng và kế hoạch xử lý |

Một cloud exception có thể cần cả change request và risk acceptance. Ví dụ, thay đổi cấu hình mạng để đáp ứng một ngoại lệ là một change; quyết định chấp nhận rủi ro còn lại thuộc về risk owner; bản ghi exception theo dõi thời hạn và điều kiện của sai khác. Không nên dùng một loại hồ sơ để thay thế các quyết định khác nhau.

## Vì sao ngoại lệ cloud phát sinh?

Các nguyên nhân thường gặp gồm:

- **Giới hạn dịch vụ:** nhà cung cấp chưa hỗ trợ một chức năng, vùng hoặc cơ chế kiểm soát cần thiết.
- **Di trú hệ thống cũ:** ứng dụng legacy chưa thể đáp ứng baseline mới nếu không thay đổi kiến trúc hoặc mã nguồn.
- **Yêu cầu nghiệp vụ đặc thù:** workload cần một cấu hình riêng để đáp ứng hiệu năng, tính sẵn sàng hoặc tích hợp.
- **Chuyển đổi nền tảng:** kiểm soát mới chưa được triển khai đồng đều trong thời gian chuyển đổi.
- **Phụ thuộc bên thứ ba:** dịch vụ hoặc nhà cung cấp phụ không đáp ứng một tiêu chí trong baseline.
- **Thiếu năng lực hoặc nguồn lực:** đội dự án chưa có khả năng hoàn thành kiểm soát đúng thời hạn.
- **Thiết kế baseline chưa phù hợp:** tiêu chuẩn chung không phản ánh đúng một trường hợp sử dụng hợp lệ.
- **Ứng phó khẩn cấp:** cần hành động tạm thời để khôi phục dịch vụ hoặc giảm tác động của sự cố.

Lý do về chi phí, tiến độ hoặc tiện lợi có thể được xem xét trong quyết định, nhưng không tự chứng minh rằng ngoại lệ là an toàn. Người yêu cầu cần giải thích các lựa chọn đã xem xét, chi phí và tác động của từng lựa chọn, cũng như lý do chọn biện pháp đề xuất.

## Phạm vi và loại ngoại lệ

Tổ chức cần xác định nhóm ngoại lệ được phép xem xét và nhóm không thể miễn trừ. Có thể phân loại theo nội dung sai khác:

| Nhóm ngoại lệ | Ví dụ phạm vi | Rủi ro cần xem xét |
|---|---|---|
| Identity and access | MFA, danh tính workload, quyền quản trị, truy cập hỗ trợ | Chiếm quyền, lạm dụng đặc quyền, khó truy vết |
| Network and exposure | Kết nối công khai, private endpoint, phân đoạn mạng, egress | Mở rộng bề mặt tấn công, truy cập ngoài phạm vi |
| Data protection | Mã hóa, quản lý khóa, phân loại, masking, lưu giữ | Tiết lộ dữ liệu, mất kiểm soát hoặc xử lý sai mục đích |
| Logging and monitoring | Nguồn log, thời hạn lưu, vị trí lưu, cảnh báo | Không phát hiện hoặc không điều tra được sự cố |
| Configuration and posture | Baseline cấu hình, policy-as-code, tagging, drift | Cấu hình không an toàn, thiếu truy vết và kiểm soát |
| Resilience | Backup, replication, RTO/RPO, vùng dự phòng | Mất dữ liệu, gián đoạn hoặc khôi phục không đạt |
| Vulnerability and workload | Bản vá, image, runtime, thành phần legacy | Khai thác lỗ hổng và lan truyền trong môi trường |
| Third-party and service limits | Dịch vụ SaaS/PaaS, nhà cung cấp phụ, tính năng chưa hỗ trợ | Phụ thuộc, thiếu bằng chứng và giới hạn kiểm soát |

Ngoại lệ cũng có thể được phân loại theo thời gian:

- **Tạm thời:** có ngày hết hạn và kế hoạch khắc phục cụ thể.
- **Trong giai đoạn chuyển tiếp:** gắn với một mốc di trú hoặc thay đổi kiến trúc.
- **Dài hạn có rà soát:** chỉ xem xét khi có lý do cấu trúc, biện pháp thay thế ổn định và người có thẩm quyền chấp nhận.
- **Khẩn cấp:** được phê duyệt theo cơ chế ứng phó nhanh và phải rà soát lại sau hành động.

Ngoại lệ dài hạn không nên được gia hạn tự động. Nếu một sai khác tồn tại lâu dài, tổ chức cần xem xét sửa baseline, thay dịch vụ, tái kiến trúc hoặc chấp nhận rủi ro theo quy trình chính thức.

## Những yêu cầu không thể được miễn bằng ngoại lệ nội bộ

Ngoại lệ nội bộ không thể tự xóa bỏ nghĩa vụ pháp luật, điều kiện giấy phép, cam kết hợp đồng hoặc yêu cầu bắt buộc của khách hàng. Nếu baseline nội bộ nghiêm ngặt hơn yêu cầu bắt buộc, tổ chức có thể xem xét điều chỉnh baseline theo governance phù hợp; nhưng không được ghi ngoại lệ để hợp thức hóa việc vi phạm nghĩa vụ bên ngoài.

Trước khi xem xét, cần xác định:

- yêu cầu là chính sách nội bộ hay nghĩa vụ bắt buộc;
- nguồn, phiên bản, phạm vi và thời điểm áp dụng;
- có điều khoản hợp đồng hoặc cam kết chứng nhận liên quan không;
- có điều kiện thay thế được pháp luật hoặc bên liên quan cho phép không;
- ai có chuyên môn và thẩm quyền xác nhận cách hiểu.

Nếu nghĩa vụ chưa rõ, cần chuyển pháp chế, tuân thủ hoặc chủ sở hữu hợp đồng xác minh. Trạng thái phù hợp có thể là “chờ xác minh”, không phải “đã được miễn”.

## Mô hình trách nhiệm dùng chung trong cloud

Cloud exception phải được đánh giá theo mô hình trách nhiệm dùng chung (shared responsibility model). Nhà cung cấp cloud chịu trách nhiệm cho một số lớp hạ tầng và dịch vụ; khách hàng chịu trách nhiệm cho các cấu hình, danh tính, dữ liệu và workload thuộc phạm vi của mình. Phần trách nhiệm thay đổi theo mô hình IaaS, PaaS và SaaS.

| Mô hình | Nhà cung cấp thường chịu trách nhiệm | Khách hàng thường chịu trách nhiệm |
|---|---|---|
| IaaS | Cơ sở vật lý, phần cứng, mạng nền tảng và lớp ảo hóa theo dịch vụ | Hệ điều hành khách hàng quản lý, workload, cấu hình mạng, danh tính, dữ liệu và kiểm soát ứng dụng |
| PaaS | Hạ tầng, hệ điều hành hoặc runtime được quản lý và một phần nền tảng | Mã ứng dụng, cấu hình dịch vụ, danh tính, dữ liệu, quyền truy cập và thiết lập bảo vệ được cung cấp |
| SaaS | Ứng dụng và phần lớn nền tảng vận hành | Người dùng, quyền truy cập, cấu hình tenant, dữ liệu, tích hợp, thiết bị đầu cuối và cách sử dụng dịch vụ |

Ranh giới cụ thể cần được xác minh theo từng dịch vụ và hợp đồng. Không nên suy luận chỉ từ tên IaaS/PaaS/SaaS vì mỗi dịch vụ có thể phân chia trách nhiệm khác nhau.

Khi một kiểm soát thuộc trách nhiệm nhà cung cấp, khách hàng cần xem xét bằng chứng phù hợp như tài liệu dịch vụ, báo cáo assurance, chứng nhận, cam kết hợp đồng, thông báo sự cố và thông tin phạm vi. Nếu nhà cung cấp không công khai chi tiết kỹ thuật, có thể cần cơ chế bằng chứng thay thế hoặc đánh giá rủi ro phụ thuộc. Việc nhà cung cấp quản lý một lớp không có nghĩa toàn bộ rủi ro ở lớp đó biến mất.

## Đánh giá rủi ro của ngoại lệ

Đánh giá rủi ro cần mô tả kịch bản cụ thể thay vì chỉ ghi “không đáp ứng baseline”. Một cấu trúc hữu ích là:

**Điều kiện hoặc điểm yếu → sự kiện có thể xảy ra → tài sản/dịch vụ bị ảnh hưởng → hậu quả.**

Ví dụ: “Do workload chưa hỗ trợ danh tính dịch vụ không có mật khẩu, thông tin xác thực tĩnh được lưu trong cấu hình triển khai; nếu repository hoặc pipeline bị truy cập trái phép, kẻ tấn công có thể dùng thông tin này để truy cập môi trường sản xuất và đọc dữ liệu khách hàng.”

Đánh giá cần xem xét:

- tài sản, dữ liệu, workload, tenant, tài khoản và vùng cloud bị ảnh hưởng;
- mức nhạy cảm, khối lượng và chủ sở hữu dữ liệu;
- mức độ phơi bày Internet, mạng nội bộ và kết nối liên tài khoản;
- quyền của danh tính hoặc dịch vụ liên quan;
- khả năng khai thác và mức độ dễ dàng lạm dụng;
- kiểm soát hiện có và khả năng phát hiện;
- tác động đến bí mật, toàn vẹn, sẵn sàng và quyền riêng tư;
- tác động pháp lý, hợp đồng, tài chính và hoạt động;
- phụ thuộc nhà cung cấp và khả năng thay thế;
- thời gian tồn tại của sai khác và khả năng khắc phục.

Không nên đánh giá khả năng chỉ dựa trên việc “chưa từng xảy ra”. Nếu ngoại lệ mở rộng quyền truy cập hoặc giảm khả năng giám sát, mức phơi bày có thể tăng dù chưa có sự cố. Cần ghi giả định, dữ liệu đầu vào, mức độ không chắc chắn và lý do cho kết quả đánh giá.

### Rủi ro vốn có và rủi ro còn lại

Rủi ro vốn có là mức rủi ro trước khi tính đến các biện pháp kiểm soát liên quan. Rủi ro còn lại là mức rủi ro sau khi áp dụng kiểm soát hiện có và biện pháp bù trừ được xác minh. Không nên giảm điểm rủi ro chỉ vì biện pháp đã được đề xuất; cần có bằng chứng rằng biện pháp được triển khai và hoạt động.

Khi ngoại lệ kéo dài, rủi ro còn lại có thể thay đổi do dữ liệu tăng, hệ thống kết nối thêm, quyền người dùng mở rộng, mối đe dọa mới hoặc kiểm soát suy giảm. Vì vậy, đánh giá cần có ngày xem xét lại và sự kiện kích hoạt đánh giá sớm.

## Biện pháp bù trừ (compensating controls)

Biện pháp bù trừ là kiểm soát thay thế hoặc bổ sung nhằm giảm khả năng xảy ra hoặc tác động của rủi ro khi yêu cầu chuẩn chưa thể đáp ứng. Biện pháp phải xử lý đúng kịch bản rủi ro và có thể kiểm chứng.

Ví dụ:

| Kiểm soát chuẩn chưa đáp ứng | Rủi ro | Biện pháp bù trừ có thể xem xét |
|---|---|---|
| Workload chưa hỗ trợ danh tính workload hiện đại | Lộ hoặc lạm dụng thông tin xác thực tĩnh | Lưu secret trong vault, giới hạn phạm vi và thời hạn, xoay vòng tự động, cấm ghi vào repository, giám sát sử dụng và có kế hoạch loại bỏ |
| Chưa triển khai được private endpoint | Dịch vụ có thể bị truy cập từ mạng công cộng | Giới hạn nguồn mạng, xác thực mạnh, MFA, WAF khi phù hợp, giám sát truy cập và giới hạn chức năng công khai |
| Log chưa tích hợp được vào nền tảng tập trung | Chậm phát hiện hoặc thiếu bằng chứng điều tra | Lưu log tại nguồn có kiểm soát truy cập, bảo vệ tính toàn vẹn, cảnh báo tại chỗ, đồng bộ thời gian và quy trình chuyển log định kỳ |
| Dịch vụ chưa hỗ trợ khóa do khách hàng quản lý | Khả năng kiểm soát khóa bị giới hạn | Đánh giá cơ chế mã hóa và quản lý khóa của nhà cung cấp, giảm dữ liệu, phân quyền, tăng giám sát và xem xét dịch vụ thay thế |
| Ứng dụng cũ chưa thể vá ngay | Khai thác lỗ hổng đã biết | Cô lập mạng, giảm bề mặt truy cập, vô hiệu hóa chức năng dễ bị ảnh hưởng, giám sát chuyên biệt và đặt mốc nâng cấp |
| Backup chưa đáp ứng tiêu chuẩn mới | Khó khôi phục hoặc mất dữ liệu | Bổ sung bản sao độc lập, kiểm soát xóa, kiểm thử phục hồi và xác định RPO/RTO tạm thời |

Biện pháp bù trừ cần được đánh giá về:

- mức độ giảm rủi ro so với kiểm soát chuẩn;
- phạm vi và điều kiện hoạt động;
- khả năng bị vô hiệu hóa hoặc vượt qua;
- mức phụ thuộc vào thao tác thủ công;
- độ tin cậy của log và bằng chứng;
- tác động phụ đến hiệu năng hoặc tính sẵn sàng;
- người vận hành, tần suất kiểm tra và cách phát hiện thất bại;
- khả năng duy trì trong toàn bộ thời hạn ngoại lệ.

Một biện pháp chỉ có giá trị khi được triển khai, cấu hình đúng, giám sát và kiểm tra. Cam kết “sẽ tăng giám sát” chưa phải là kiểm soát nếu không có người phụ trách, nguồn log, quy tắc cảnh báo và bằng chứng.

## Quy trình yêu cầu và phê duyệt cloud exception

Một quy trình có thể được tổ chức theo các bước sau:

1. **Phát hiện sai khác:** từ cloud posture management, policy-as-code, audit, thiết kế kiến trúc, dự án hoặc vận hành.
2. **Tạo yêu cầu:** ghi rõ baseline, điều khoản, tài nguyên, chủ sở hữu, lý do và thời hạn mong muốn.
3. **Sàng lọc:** xác định ngoại lệ có thuộc loại được xem xét hay liên quan yêu cầu không thể miễn.
4. **Đánh giá tác động:** phân tích dữ liệu, dịch vụ, kiến trúc, shared responsibility, phụ thuộc và nghĩa vụ.
5. **Đề xuất biện pháp:** xác định lựa chọn khắc phục, thay thế, giới hạn phạm vi hoặc biện pháp bù trừ.
6. **Đánh giá rủi ro còn lại:** kiểm tra hiệu lực biện pháp và mức rủi ro so với khẩu vị.
7. **Tham vấn chuyên môn:** an toàn thông tin, cloud platform, kiến trúc, quyền riêng tư, pháp chế, tuân thủ và chủ sở hữu dịch vụ.
8. **Phê duyệt:** risk owner hoặc change authority có thẩm quyền quyết định theo mức rủi ro và chính sách.
9. **Triển khai điều kiện:** thực hiện biện pháp bù trừ, giới hạn và yêu cầu giám sát trước hoặc trong thời gian ngoại lệ.
10. **Theo dõi và đóng:** rà soát định kỳ, khắc phục sai khác, thu hồi ngoại lệ hoặc trình gia hạn có căn cứ.

~~~mermaid
flowchart TD
    A[Phát hiện sai khác cloud] --> B[Tạo yêu cầu ngoại lệ]
    B --> C[Sàng lọc loại yêu cầu và nghĩa vụ]
    C --> D{Có thể xem xét ngoại lệ?}
    D -->|Không| E[Từ chối và lập kế hoạch tuân thủ]
    D -->|Có| F[Đánh giá tác động và rủi ro]
    F --> G[Thiết kế biện pháp bù trừ]
    G --> H[Đánh giá rủi ro còn lại]
    H --> I[Tham vấn và phê duyệt có thẩm quyền]
    I --> J{Quyết định}
    J -->|Từ chối| E
    J -->|Phê duyệt| K[Triển khai điều kiện và ghi sổ ngoại lệ]
    K --> L[Giám sát và rà soát định kỳ]
    L --> M{Đã khắc phục hoặc đến hạn?}
    M -->|Đã khắc phục| N[Xác minh và đóng ngoại lệ]
    M -->|Đến hạn, chưa khắc phục| O[Đánh giá lại và trình gia hạn]
    O --> L
~~~

Nếu thay đổi cấu hình cloud là cần thiết để tạo biện pháp bù trừ hoặc khắc phục, cần thực hiện change management tương ứng. Phê duyệt exception không tự động cho phép triển khai mọi thay đổi kỹ thuật liên quan.

## Nội dung của một hồ sơ exception

Hồ sơ cần đủ thông tin để người phê duyệt hiểu sai khác, phạm vi, rủi ro và điều kiện. Một mẫu có thể gồm:

| Trường | Nội dung |
|---|---|
| Exception ID | Mã định danh duy nhất |
| Requester và ngày yêu cầu | Người đề xuất, đơn vị và thời điểm |
| Risk owner | Người chịu trách nhiệm về rủi ro còn lại |
| Cloud owner/service owner | Chủ sở hữu tài khoản, subscription, project, workload hoặc dịch vụ |
| Baseline/control reference | Chính sách, tiêu chuẩn, guardrail hoặc điều khoản không đáp ứng |
| Mô tả sai khác | Trạng thái hiện tại, trạng thái yêu cầu và lý do |
| Phạm vi tài nguyên | Organization, account, subscription, project, region, service, resource, environment và tenant |
| Dữ liệu và phân loại | Loại dữ liệu, mức nhạy cảm, chủ sở hữu và luồng dữ liệu |
| Mô hình dịch vụ | IaaS/PaaS/SaaS, shared responsibility và nhà cung cấp phụ |
| Lựa chọn đã xem xét | Khắc phục, thay dịch vụ, thay kiến trúc, giới hạn phạm vi hoặc ngoại lệ |
| Đánh giá rủi ro | Kịch bản, khả năng, tác động, rủi ro vốn có và còn lại |
| Biện pháp bù trừ | Kiểm soát, chủ sở hữu, cách kiểm tra và bằng chứng |
| Căn cứ và tham vấn | Nghĩa vụ, ý kiến chuyên môn, hợp đồng và giả định |
| Quyết định | Phê duyệt, phê duyệt có điều kiện, yêu cầu bổ sung hoặc từ chối |
| Approver và thẩm quyền | Người quyết định, cấp phê duyệt và ngày quyết định |
| Thời hạn | Ngày bắt đầu, ngày hết hạn và ngày rà soát |
| Kế hoạch khắc phục | Hành động, mốc, người phụ trách và tiêu chí hoàn tất |
| Giám sát | Chỉ báo, tần suất, ngưỡng và người nhận cảnh báo |
| Trạng thái | Draft, assessment, pending approval, approved, remediation, expired, rejected hoặc closed |

Hồ sơ nên liên kết đến ticket thay đổi, risk register, tài sản cloud, hợp đồng, bằng chứng kiểm soát và các ngoại lệ liên quan. Không nên lưu thông tin nhạy cảm như secret, khóa riêng hoặc thông tin xác thực trực tiếp trong bản ghi; chỉ tham chiếu đến kho được kiểm soát.

## Thẩm quyền phê duyệt và phân tách nhiệm vụ

Người phê duyệt cần có thẩm quyền tương xứng với mức rủi ro và phạm vi ảnh hưởng. Mô hình phân cấp có thể dựa trên:

- mức phân loại dữ liệu;
- mức độ trọng yếu của dịch vụ;
- phạm vi tài khoản, subscription, project hoặc organization;
- mức độ phơi bày và đặc quyền;
- thời hạn ngoại lệ;
- nghĩa vụ pháp lý, hợp đồng và cam kết với khách hàng;
- mức rủi ro còn lại so với khẩu vị;
- khả năng lan truyền sang workload hoặc tenant khác.

| Vai trò | Trách nhiệm |
|---|---|
| Requester | Mô tả nhu cầu, lý do, phạm vi và lựa chọn đã xem xét |
| Cloud/platform owner | Xác nhận kiến trúc, cấu hình, phạm vi tài nguyên và khả năng thực hiện |
| Security/risk specialist | Đánh giá kịch bản rủi ro, biện pháp bù trừ và bằng chứng |
| Data owner/privacy/legal/compliance | Đánh giá ảnh hưởng đến dữ liệu, quyền riêng tư, nghĩa vụ và hợp đồng khi liên quan |
| Service/business owner | Đánh giá nhu cầu nghiệp vụ và hậu quả nếu không có ngoại lệ |
| Risk owner | Chấp nhận hoặc từ chối rủi ro còn lại trong thẩm quyền |
| Approving authority | Phê duyệt theo ma trận thẩm quyền và điều kiện |
| Control operator | Triển khai, vận hành và cung cấp bằng chứng cho biện pháp bù trừ |
| Assurance/audit | Kiểm tra độc lập quy trình, hồ sơ và hiệu lực; không thay người sở hữu rủi ro |

Requester không nên tự phê duyệt ngoại lệ của mình. Người triển khai kiểm soát không nên là người duy nhất xác nhận hiệu lực của kiểm soát. Nếu một cá nhân kiêm nhiều vai trò do quy mô tổ chức, cần có rà soát độc lập phù hợp với mức rủi ro.

Các ngoại lệ có phạm vi tổ chức, dữ liệu nhạy cảm, quyền quản trị rộng hoặc rủi ro cao cần được chuyển cấp theo chính sách. CAB, cloud governance board hoặc risk committee có thể xem xét và khuyến nghị; quyết định cuối cùng phải thuộc người hoặc cơ quan được giao thẩm quyền.

## Thời hạn, điều kiện và gia hạn

Ngoại lệ phải có thời hạn cụ thể. Thời hạn cần đủ để hoàn thành kế hoạch khắc phục nhưng ngắn nhất có thể theo rủi ro. Ngày hết hạn không phải một trường thông tin hình thức; nó là điều kiện để tổ chức đánh giá lại và quyết định tiếp tục, thay đổi hoặc thu hồi ngoại lệ.

Một phê duyệt có thể kèm điều kiện:

- giới hạn số lượng tài nguyên hoặc workload;
- chỉ áp dụng ở môi trường phi sản xuất;
- cấm xử lý một số loại dữ liệu;
- giới hạn quyền, nguồn truy cập hoặc thời gian hoạt động;
- bắt buộc bật logging, cảnh báo hoặc kiểm tra bổ sung;
- yêu cầu kiểm thử hoặc xác minh trước một mốc;
- yêu cầu hoàn thành di trú hoặc nâng cấp trước ngày hết hạn;
- tự động tắt chức năng hoặc thu hồi quyền khi hết hạn.

Gia hạn cần được xem như một quyết định mới, có đánh giá cập nhật. Requester cần nêu tiến độ khắc phục, lý do chưa hoàn tất, thay đổi về mối đe dọa và phạm vi, hiệu lực biện pháp bù trừ, sự cố đã xảy ra và thời gian cần thêm. Không nên gia hạn chỉ vì chưa có người xử lý.

Nếu ngoại lệ hết hạn mà chưa có phê duyệt mới, tổ chức cần thực hiện hành động đã quy định trước: thu hồi cấu hình, giới hạn chức năng, chuyển workload sang trạng thái an toàn hoặc chuyển cấp xử lý. Không nên để ngoại lệ tự động tiếp tục chỉ vì không có cảnh báo.

## Quản lý ngoại lệ trong môi trường cloud nhiều tài khoản

Trong môi trường cloud quy mô lớn, ngoại lệ có thể áp dụng cho một resource, workload, project, subscription, account hoặc cả một nhóm nền tảng. Phạm vi càng rộng thì tác động và nguy cơ lan truyền càng lớn.

Tổ chức cần:

- xác định định danh tài nguyên và môi trường chính xác;
- gắn ngoại lệ với owner, tag hoặc metadata có thể truy vấn;
- phân biệt production, staging, development và sandbox;
- giới hạn vùng, dịch vụ và loại tài nguyên được phép;
- tránh wildcard hoặc ngoại lệ cấp organization nếu không cần thiết;
- liên kết với policy-as-code và cloud security posture management;
- theo dõi tài nguyên mới phát sinh trong phạm vi;
- phát hiện khi tài nguyên vượt ra ngoài phạm vi được phê duyệt;
- tự động cảnh báo trước ngày hết hạn.

Ngoại lệ cho một workload không nên được sao chép sang workload khác mà không đánh giá. Dù dùng cùng một mẫu kiến trúc, dữ liệu, quyền, mức phơi bày và phụ thuộc có thể khác nhau.

### Guardrail và policy-as-code

Guardrail giúp ngăn cấu hình vi phạm baseline hoặc yêu cầu đánh giá trước khi triển khai. Khi có ngoại lệ, tổ chức cần thiết kế cơ chế biểu diễn ngoại lệ có thể kiểm soát, chẳng hạn:

- mã exception ID được tham chiếu trong metadata tài nguyên;
- phạm vi resource hoặc policy cụ thể;
- ngày hết hạn được kiểm tra tự động;
- điều kiện bổ sung được xác minh bằng policy hoặc pipeline;
- mọi thay đổi phạm vi đều tạo cảnh báo hoặc yêu cầu review;
- quyền bypass được giới hạn và ghi log.

Không nên tắt toàn bộ guardrail chỉ để hỗ trợ một ngoại lệ hẹp. Cần giới hạn ngoại lệ ở đúng kiểm soát và tài nguyên được phê duyệt, đồng thời giữ các kiểm soát khác hoạt động.

## Những miền kiểm soát cloud cần xem xét

### Identity và quyền đặc quyền

Ngoại lệ liên quan đến IAM cần xem xét danh tính người dùng và workload, MFA, quyền tối thiểu, quyền tạm thời, quản lý secret, tài khoản break-glass và log quản trị. Nếu một workload chưa hỗ trợ cơ chế danh tính chuẩn, cần giảm quyền, giới hạn nơi sử dụng secret, xoay vòng và theo dõi bất thường. Không nên dùng tài khoản dùng chung hoặc quyền quản trị rộng như một biện pháp chuyển tiếp không thời hạn.

### Network và bề mặt phơi bày

Ngoại lệ mạng cần xác định nguồn, đích, giao thức, cổng, môi trường và thời hạn. Nếu cần mở truy cập công khai, cần đánh giá xác thực, WAF hoặc biện pháp tương đương, giới hạn chức năng, rate limiting, giám sát và phương án đóng. Rule mạng cần có owner và được rà soát sau khi nhu cầu kết thúc.

### Data protection và quản lý khóa

Ngoại lệ về mã hóa hoặc khóa cần xem xét loại dữ liệu, vị trí, đường truyền, quyền truy cập, cơ chế mã hóa của nhà cung cấp, quản lý khóa và khả năng thu hồi. Nếu không đáp ứng yêu cầu khóa do khách hàng quản lý, cần đánh giá lựa chọn dịch vụ khác, giảm dữ liệu, phân quyền và bằng chứng độc lập. Với nghĩa vụ bắt buộc hoặc cam kết hợp đồng, cần xác minh trước khi phê duyệt.

### Logging, monitoring và incident response

Nếu log chưa tập trung, cần bảo đảm log vẫn được tạo, bảo vệ khỏi sửa/xóa trái phép, có thời gian đồng bộ, có người theo dõi và có thể truy xuất khi điều tra. Cần kiểm tra cảnh báo tại nguồn, quy trình chuyển tiếp và thời gian lưu phù hợp. Ngoại lệ không được làm mất khả năng phát hiện sự cố mà không có biện pháp thay thế được đánh giá.

### Vulnerability và patch management

Ngoại lệ về bản vá cần ghi phiên bản, lỗ hổng, mức phơi bày, tài sản, khả năng khai thác, biện pháp cô lập và mốc nâng cấp. Nếu nhà cung cấp không còn hỗ trợ phiên bản, cần xem xét thay thế hoặc ngừng dịch vụ; biện pháp bù trừ chỉ nên được dùng trong thời gian chuyển tiếp có kiểm soát.

### Backup, resilience và disaster recovery

Ngoại lệ về backup cần đánh giá tính độc lập của bản sao, quyền xóa, khả năng chống ransomware, thời gian lưu và kết quả thử phục hồi. Nếu chưa đạt RTO/RPO, cần ghi tác động nghiệp vụ, phương án tạm thời, giới hạn dịch vụ và người chấp nhận rủi ro.

### Data residency và nhà cung cấp

Ngoại lệ về vị trí dữ liệu hoặc nhà cung cấp phụ cần được đánh giá với pháp chế, quyền riêng tư, hợp đồng và chủ sở hữu dữ liệu. Cần xác định vị trí thực tế, quyền truy cập hỗ trợ, luồng chuyển, cơ chế bảo vệ và bằng chứng. Không nên suy luận rằng vùng cloud được chọn là vị trí duy nhất dữ liệu có thể được xử lý.

## Theo dõi ngoại lệ và phát hiện sai khác

Sau khi phê duyệt, tổ chức cần theo dõi cả ngoại lệ đã ghi nhận và sai khác mới phát sinh. Việc giám sát có thể kết hợp:

- cloud security posture management (CSPM) để phát hiện cấu hình không phù hợp;
- policy-as-code để kiểm tra guardrail trong pipeline và môi trường;
- asset inventory để xác định tài nguyên thuộc phạm vi;
- IAM analytics để phát hiện quyền bất thường;
- logging và SIEM để theo dõi hoạt động;
- vulnerability management để theo dõi lỗ hổng;
- ticket/workflow để quản lý điều kiện và thời hạn;
- báo cáo nhà cung cấp và kết quả assurance.

Mỗi ngoại lệ cần có chỉ báo cụ thể. Ví dụ, với ngoại lệ cho phép truy cập quản trị từ mạng công cộng, chỉ báo có thể gồm nguồn truy cập ngoài danh sách, đăng nhập không dùng MFA, phiên kéo dài quá thời hạn, hoạt động ngoài cửa sổ hỗ trợ hoặc log bị gián đoạn.

Khi biện pháp bù trừ không hoạt động, phạm vi vượt quá phê duyệt hoặc xuất hiện sự cố, cần đánh giá lại ngay. Tổ chức có thể thu hồi ngoại lệ, giới hạn tài nguyên, cô lập workload hoặc chuyển cấp theo quy trình incident/risk management.

## Sổ đăng ký cloud exception

Exception register là nguồn theo dõi tập trung giúp lãnh đạo và các nhóm kiểm soát biết tổ chức đang chấp nhận những sai khác nào, rủi ro còn lại ra sao và khi nào cần xử lý.

Register nên hỗ trợ các góc nhìn:

- ngoại lệ đang chờ đánh giá hoặc phê duyệt;
- ngoại lệ đang có hiệu lực theo mức rủi ro;
- ngoại lệ sắp hết hạn hoặc đã quá hạn;
- ngoại lệ có biện pháp bù trừ chưa được xác minh;
- ngoại lệ lặp lại theo cùng một baseline hoặc nền tảng;
- ngoại lệ ảnh hưởng dữ liệu nhạy cảm hoặc dịch vụ trọng yếu;
- ngoại lệ gắn với nhà cung cấp hoặc giới hạn dịch vụ;
- ngoại lệ đã đóng và lý do đóng.

Register cần có liên kết đến risk register, tài sản cloud, control catalog, change record và bằng chứng. Cần lưu lịch sử thay đổi để có thể truy xuất ai đã tạo, sửa, phê duyệt, gia hạn hoặc đóng ngoại lệ.

## Đóng ngoại lệ và xác minh khắc phục

Ngoại lệ được đóng khi sai khác đã được loại bỏ hoặc quyết định governance không còn hiệu lực. Một quy trình đóng có thể gồm:

1. xác nhận hành động khắc phục đã hoàn thành;
2. kiểm tra cấu hình thực tế và phạm vi tài nguyên;
3. chạy lại policy check hoặc kiểm thử liên quan;
4. xác minh biện pháp bù trừ có thể được gỡ an toàn;
5. thu hồi quyền, rule, secret hoặc cấu hình tạm thời;
6. cập nhật baseline, inventory, tài liệu kiến trúc và register;
7. ghi bằng chứng, người xác minh và ngày đóng;
8. theo dõi sau đóng để phát hiện sai khác tái diễn.

Nếu sai khác không thể được khắc phục vì giới hạn lâu dài của dịch vụ, tổ chức cần xem xét tái phân loại thành quyết định thiết kế có kiểm soát hoặc thay đổi baseline thông qua governance chính thức. Không nên giữ một ngoại lệ tạm thời vô thời hạn chỉ bằng cách gia hạn lặp lại.

Khi ngoại lệ bị từ chối hoặc thu hồi, cần xác định hành động kỹ thuật tương ứng. Việc đổi trạng thái hồ sơ thành rejected hoặc revoked không tự động đóng cổng mạng, thu hồi quyền hay xóa cấu hình; cần có change record và xác minh thực tế.

## Chỉ số theo dõi chương trình cloud exception

Chỉ số nên cho thấy mức độ phơi bày, thời gian tồn tại, chất lượng xử lý và hiệu lực biện pháp. Một số chỉ số tham khảo:

| Chỉ số | Ý nghĩa | Cách diễn giải |
|---|---|---|
| Số ngoại lệ đang có hiệu lực theo mức rủi ro | Tổng mức sai khác được chấp nhận | Phân tách theo domain, môi trường, tài sản và loại kiểm soát |
| Tỷ lệ ngoại lệ có risk owner và approver hợp lệ | Mức độ rõ trách nhiệm | Xác minh thẩm quyền thực tế, không chỉ có tên |
| Tỷ lệ ngoại lệ có ngày hết hạn | Khả năng kiểm soát thời gian | Ngoại lệ không thời hạn cần được rà soát riêng |
| Số ngoại lệ quá hạn | Rủi ro tồn tại ngoài quyết định hiện hành | Theo dõi hành động tự động, chủ sở hữu và chuyển cấp |
| Thời gian tồn tại trung vị | Tốc độ loại bỏ sai khác | Phân tích theo nguyên nhân và mức rủi ro |
| Tỷ lệ biện pháp bù trừ được xác minh | Hiệu lực của kiểm soát thay thế | Dựa trên bằng chứng vận hành |
| Tỷ lệ gia hạn | Mức độ khắc phục chưa hoàn tất | Gia hạn nhiều lần có thể cho thấy baseline hoặc kế hoạch chưa phù hợp |
| Tỷ lệ ngoại lệ tái diễn | Chất lượng xử lý nguyên nhân gốc | Nhóm theo dịch vụ, nền tảng và kiểm soát |
| Số sự cố liên quan đến ngoại lệ | Mức rủi ro đã hiện thực hóa | Phân tích nguyên nhân và hiệu lực kiểm soát |
| Tỷ lệ ngoại lệ đóng có bằng chứng | Chất lượng quy trình đóng | Kiểm tra cấu hình thực tế và thu hồi kiểm soát tạm thời |

Không nên dùng số lượng ngoại lệ thấp làm chỉ báo duy nhất về mức an toàn. Con số thấp có thể do không phát hiện sai khác hoặc nhóm dự án không báo cáo. Cần đối chiếu với kết quả CSPM, audit, policy-as-code, sự cố và mức độ bao phủ tài sản.

## Ví dụ: ngoại lệ logging cho workload cloud

Một workload xử lý giao dịch nội bộ đang chuyển sang nền tảng cloud mới. Baseline yêu cầu log quản trị và log truy cập dữ liệu phải được chuyển về nền tảng giám sát tập trung. Trong giai đoạn đầu, dịch vụ logging tập trung chưa hỗ trợ loại log của nền tảng mới, nên nhóm dự án đề nghị ngoại lệ trong thời gian chuyển đổi.

Requester xác định workload, tài khoản, vùng, loại dữ liệu, nguồn log và baseline liên quan. Đánh giá rủi ro cho thấy nếu log không được tập trung, đội an toàn thông tin có thể phát hiện chậm hoạt động quản trị bất thường và thiếu bằng chứng khi điều tra. Nhóm xem xét phương án trì hoãn di trú, dùng một dịch vụ log khác hoặc áp dụng kiểm soát tạm thời.

Ngoại lệ được đề xuất trong phạm vi một workload và có thời hạn ngắn gắn với mốc tích hợp. Biện pháp bù trừ gồm bật đầy đủ log tại nguồn, gửi bản sao đến kho lưu trữ riêng có kiểm soát truy cập và bảo vệ tính toàn vẹn, đồng bộ thời gian, thiết lập cảnh báo tại chỗ cho các sự kiện quản trị, chỉ định người theo dõi hằng ngày và kiểm tra khả năng truy xuất log định kỳ.

Security specialist đánh giá biện pháp và rủi ro còn lại; chủ sở hữu dịch vụ xác nhận tác động; risk owner có thẩm quyền phê duyệt với điều kiện tích hợp logging tập trung trước ngày hết hạn. Exception register liên kết đến tài nguyên, change record và bằng chứng kiểm tra. Hệ thống workflow gửi cảnh báo trước hạn.

Khi connector được hỗ trợ, nhóm triển khai tích hợp theo change management, kiểm tra độ đầy đủ và khả năng truy vấn log, xác minh cảnh báo, sau đó gỡ biện pháp tạm thời theo kế hoạch. Người xác minh cập nhật bằng chứng và đóng ngoại lệ. Nếu mốc tích hợp không đạt, nhóm phải trình đánh giá lại trước ngày hết hạn; ngoại lệ không tự động kéo dài.

## Ví dụ: ngoại lệ danh tính workload cho ứng dụng legacy

Một ứng dụng cũ đang chạy trên máy ảo cloud chưa thể chuyển ngay sang cơ chế danh tính workload không dùng mật khẩu. Ứng dụng cần thông tin xác thực để truy cập một dịch vụ dữ liệu. Nhóm ứng dụng đề nghị tiếp tục dùng secret tĩnh trong thời gian tái cấu trúc.

Đánh giá xác định rủi ro secret bị lộ qua file cấu hình, log, bản sao máy ảo hoặc pipeline. Nhóm cân nhắc thay đổi ứng dụng ngay, dùng proxy danh tính hoặc giới hạn thời gian cho giải pháp chuyển tiếp. Nếu chưa thể thay ứng dụng, biện pháp bù trừ có thể gồm lưu secret trong vault, chỉ cho workload cụ thể đọc, không lưu trên đĩa hoặc repository, xoay vòng tự động, giới hạn quyền của secret, giới hạn mạng, giám sát truy cập và kiểm tra việc sử dụng.

Ngoại lệ cần gắn với một instance hoặc nhóm instance cụ thể, một dịch vụ đích và một mốc tái cấu trúc. Chủ sở hữu ứng dụng chịu trách nhiệm kế hoạch loại bỏ secret tĩnh; platform team xác minh cấu hình vault và quyền; security team theo dõi log và ngoại lệ. Nếu secret bị lộ hoặc xuất hiện truy cập bất thường, ngoại lệ được xem xét lại ngay và quy trình ứng phó sự cố được kích hoạt khi cần.

Ví dụ này cho thấy biện pháp bù trừ không biến secret tĩnh thành thiết kế lý tưởng. Nó chỉ giảm rủi ro trong một giai đoạn giới hạn, trong khi tổ chức vẫn phải theo dõi kế hoạch loại bỏ nguyên nhân.

## Những sai lầm thường gặp

- **Coi ngoại lệ là miễn trừ rủi ro:** hồ sơ được duyệt nhưng không có biện pháp bù trừ hoặc người theo dõi.
- **Mô tả phạm vi quá rộng:** ngoại lệ cấp account hoặc organization trong khi nhu cầu chỉ áp dụng cho một workload.
- **Không xác định đúng nghĩa vụ:** dùng ngoại lệ nội bộ để bỏ qua yêu cầu pháp lý, hợp đồng hoặc cam kết bắt buộc.
- **Chỉ nêu lý do tiến độ:** không phân tích lựa chọn, hậu quả và khả năng thay đổi thiết kế.
- **Đề xuất biện pháp nhưng không kiểm chứng:** không có cấu hình, log, test hoặc bằng chứng vận hành.
- **Để requester tự phê duyệt:** thiếu phân tách nhiệm vụ và người chịu trách nhiệm về rủi ro còn lại.
- **Không đặt ngày hết hạn:** ngoại lệ tạm thời trở thành trạng thái vĩnh viễn.
- **Gia hạn tự động:** không xem xét thay đổi về phạm vi, mối đe dọa, sự cố và tiến độ khắc phục.
- **Tắt guardrail quá rộng:** một ngoại lệ hẹp làm mất hiệu lực của nhiều kiểm soát khác.
- **Không theo dõi tài nguyên phát sinh:** tài nguyên mới nằm ngoài phạm vi nhưng được hưởng ngoại lệ cũ.
- **Chỉ dựa vào báo cáo nhà cung cấp:** không xác minh phạm vi dịch vụ, trách nhiệm khách hàng và các kiểm soát phía mình.
- **Đóng hồ sơ mà không gỡ cấu hình tạm:** trạng thái register đã đóng nhưng sai khác vẫn tồn tại.
- **Không phân tích ngoại lệ lặp lại:** cùng một sai khác xuất hiện liên tục nhưng baseline, kiến trúc hoặc dịch vụ không được cải thiện.

## Tự kiểm tra một cloud exception

Trước khi phê duyệt, hãy xác nhận yêu cầu baseline và nguồn nghĩa vụ đã rõ; ngoại lệ thuộc loại có thể xem xét; phạm vi tài nguyên, dữ liệu, môi trường và thời hạn được giới hạn; mô hình trách nhiệm cloud được xác định; kịch bản rủi ro có căn cứ; các lựa chọn khắc phục hoặc thay thế đã được xem xét; biện pháp bù trừ xử lý đúng rủi ro và có bằng chứng; rủi ro còn lại nằm trong giới hạn được phép; risk owner và approver có thẩm quyền; điều kiện, chỉ báo giám sát và ngày hết hạn được ghi; ngoại lệ được liên kết với tài sản, change record và register; gia hạn cần đánh giá lại; và việc đóng sẽ xác minh cấu hình thực tế cùng thu hồi biện pháp tạm thời. Nếu không thể trả lời ai chấp nhận rủi ro, sai khác ảnh hưởng đến tài nguyên nào, kiểm soát nào thay thế yêu cầu chuẩn và khi nào ngoại lệ kết thúc, hồ sơ chưa đủ cơ sở để phê duyệt.
