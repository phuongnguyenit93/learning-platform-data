# Security impact assessment

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích mục đích của security impact assessment trong quy trình quản trị thay đổi.
- Nhận diện thay đổi có thể ảnh hưởng đến tính bảo mật, toàn vẹn, sẵn sàng và quyền riêng tư của tài sản.
- Xác định phạm vi, luồng dữ liệu, hệ thống, phụ thuộc và bên liên quan chịu tác động.
- Phân tích kịch bản đe dọa, điểm yếu mới, thay đổi bề mặt tấn công và hiệu lực kiểm soát.
- Đánh giá rủi ro trước và sau kiểm soát, xác định yêu cầu phê duyệt và điều kiện triển khai.
- Thiết kế biện pháp giảm thiểu, kiểm thử, kế hoạch quay lui và giám sát sau thay đổi.
- Lập hồ sơ bằng chứng để hỗ trợ quyết định go/no-go và truy vết trách nhiệm.

## 1. Security impact assessment là gì?

**Security impact assessment** (đánh giá tác động an toàn thông tin) là hoạt động xem xét có cấu trúc nhằm xác định một thay đổi dự kiến có thể ảnh hưởng như thế nào đến tài sản, dữ liệu, hệ thống, dịch vụ, kiểm soát và nghĩa vụ an toàn thông tin của tổ chức. Hoạt động này giúp phát hiện sớm rủi ro do thay đổi tạo ra, làm suy yếu kiểm soát hiện có hoặc làm thay đổi cách tổ chức vận hành và bảo vệ tài sản.

Thay đổi có thể là nâng cấp phần mềm, sửa cấu hình mạng, triển khai ứng dụng mới, thay đổi quyền truy cập, di chuyển dữ liệu, tích hợp API, thay nhà cung cấp, thay đổi kiến trúc, cập nhật chính sách, chuyển trung tâm dữ liệu hoặc điều chỉnh quy trình vận hành. Ngay cả một thay đổi nhỏ cũng có thể tạo tác động đáng kể nếu liên quan đến hệ thống trọng yếu, tài khoản đặc quyền hoặc dữ liệu nhạy cảm.

Ví dụ, nhóm vận hành đề xuất mở một cổng mạng để kết nối ứng dụng mới với cơ sở dữ liệu khách hàng. Nếu chỉ xem xét việc kết nối có hoạt động hay không, nhóm có thể bỏ qua việc cổng mới làm tăng bề mặt tấn công, cho phép truy cập từ vùng mạng rộng hơn dự kiến hoặc làm thay đổi đường đi của dữ liệu cá nhân. Đánh giá tác động bảo mật cần làm rõ nguồn kết nối, đích, giao thức, danh tính, dữ liệu, thời hạn, giám sát và phương án thu hồi.

Mục tiêu của đánh giá là cung cấp thông tin đủ tin cậy để người có thẩm quyền quyết định thay đổi có thể được phê duyệt, cần điều kiện bổ sung, phải thử nghiệm thêm, cần trì hoãn hay không được triển khai. Đây là một phần của quản trị thay đổi và quản trị rủi ro, không phải thủ tục ký xác nhận hình thức.

## 2. Vì sao cần đánh giá tác động bảo mật trước khi thay đổi?

Môi trường công nghệ và nghiệp vụ có nhiều thành phần liên kết. Một thay đổi ở một nơi có thể ảnh hưởng đến xác thực, phân quyền, luồng dữ liệu, giám sát, sao lưu, khả năng phục hồi hoặc trách nhiệm của nhà cung cấp ở nơi khác. Đánh giá trước thay đổi giúp tổ chức nhận diện tác động lan truyền trước khi chúng trở thành sự cố.

Hoạt động này giúp:

- **Bảo vệ tài sản:** xác định dữ liệu, hệ thống và quy trình có thể bị ảnh hưởng.
- **Giữ hiệu lực kiểm soát:** phát hiện khi thay đổi làm mất hoặc suy yếu một biện pháp bảo vệ đang hoạt động.
- **Giảm bề mặt tấn công:** xem xét cổng kết nối, API, tài khoản, dịch vụ và quyền mới được tạo.
- **Duy trì tính liên tục:** đánh giá tác động đến năng lực vận hành, sao lưu, phục hồi và phương án dự phòng.
- **Bảo vệ quyền riêng tư:** phát hiện thay đổi về loại dữ liệu, mục đích, bên nhận, địa điểm và thời hạn xử lý.
- **Đáp ứng nghĩa vụ:** xác định yêu cầu pháp lý, hợp đồng, chính sách và tiêu chuẩn bị ảnh hưởng.
- **Tránh chi phí khắc phục:** xử lý rủi ro trong giai đoạn thiết kế thường ít tốn kém hơn sau khi triển khai.
- **Tạo căn cứ phê duyệt:** giúp người quyết định hiểu rủi ro còn lại và điều kiện cần đáp ứng.
- **Tăng khả năng truy vết:** lưu lý do, đánh giá, phê duyệt, kết quả kiểm thử và quyết định triển khai.

Một thay đổi đã qua kiểm thử chức năng vẫn có thể không an toàn. Kiểm thử chức năng xác minh hệ thống làm đúng công việc nghiệp vụ; đánh giá tác động bảo mật xem thay đổi có tạo đường truy cập mới, làm lộ dữ liệu, phá vỡ kiểm soát hoặc tăng khả năng gián đoạn hay không.

## 3. Phạm vi và đối tượng đánh giá

Phạm vi cần được xác định theo thay đổi và các phụ thuộc liên quan. Không chỉ xem thành phần trực tiếp được sửa, mà cần xem các hệ thống, dữ liệu và quy trình có thể chịu ảnh hưởng.

### 3.1. Các đối tượng cần xem xét

| Đối tượng | Nội dung cần xem xét |
|---|---|
| Tài sản thông tin | Loại dữ liệu, mức độ nhạy cảm, chủ sở hữu và yêu cầu bảo vệ |
| Ứng dụng | Chức năng, cấu hình, xác thực, phân quyền, giao diện và phụ thuộc |
| Hạ tầng | Máy chủ, mạng, lưu trữ, đám mây, container và nền tảng ảo hóa |
| Danh tính và quyền | Tài khoản người dùng, tài khoản dịch vụ, quyền đặc quyền và cơ chế xác thực |
| Luồng dữ liệu | Nguồn, đích, giao thức, mã hóa, bên nhận và vị trí xử lý |
| Kiểm soát an toàn | Tường lửa, EDR, giám sát, ghi nhật ký, DLP, sao lưu và quản lý khóa |
| Quy trình nghiệp vụ | Hoạt động phụ thuộc, người dùng, thời gian xử lý và điểm kiểm soát |
| Nhà cung cấp | Quyền truy cập, trách nhiệm, subprocessor và nghĩa vụ hợp đồng |
| Vận hành và hỗ trợ | Quy trình triển khai, giám sát, ứng phó, khôi phục và hỗ trợ ngoài giờ |
| Nghĩa vụ tuân thủ | Pháp luật, hợp đồng, chính sách và tiêu chuẩn được áp dụng |

### 3.2. Xác định ranh giới thay đổi

Người đề xuất cần mô tả trạng thái hiện tại, trạng thái mong muốn, thành phần được thay đổi, thành phần không thay đổi nhưng có liên quan và các phụ thuộc. Một sơ đồ trước/sau có thể giúp làm rõ:

- Thành phần mới được thêm hoặc thành phần cũ bị loại bỏ.
- Kết nối mới, kết nối bị thay đổi và kết nối bị chấm dứt.
- Dữ liệu được chuyển, sao chép, biến đổi hoặc chia sẻ.
- Quyền truy cập được cấp, mở rộng, thu hẹp hoặc thu hồi.
- Kiểm soát được thay đổi, thay thế hoặc tạm dừng.
- Nhà cung cấp, địa điểm hoặc nhóm vận hành mới tham gia.

Nếu phạm vi chưa rõ, người đánh giá không thể xác định đầy đủ tác động. Khi có thông tin chưa xác minh, cần ghi rõ giả định và yêu cầu bổ sung trước khi phê duyệt thay đổi có rủi ro đáng kể.

## 4. Những thay đổi cần đánh giá tác động bảo mật

Tổ chức nên xác định tiêu chí kích hoạt đánh giá trong chính sách quản trị thay đổi. Một số nhóm thay đổi thường cần được xem xét:

| Nhóm thay đổi | Ví dụ | Tác động có thể phát sinh |
|---|---|---|
| Kiến trúc hệ thống | Chuyển từ máy chủ nội bộ sang đám mây | Thay đổi miền tin cậy, vị trí dữ liệu và trách nhiệm vận hành |
| Kết nối mạng | Mở cổng, thay VLAN, thêm VPN hoặc peering | Tăng bề mặt tấn công và thay đổi phân đoạn |
| Danh tính và quyền | Thêm vai trò quản trị, thay cơ chế đăng nhập | Mở rộng quyền hoặc làm suy yếu xác thực |
| Ứng dụng | Phát hành phiên bản mới, thêm API | Lỗi logic, lộ dữ liệu hoặc xác thực sai |
| Cơ sở dữ liệu | Thay schema, quyền truy cập hoặc cơ chế sao lưu | Mất toàn vẹn, lộ dữ liệu hoặc không thể phục hồi |
| Mã hóa | Thay thuật toán, khóa hoặc dịch vụ quản lý khóa | Mất khả năng truy cập dữ liệu hoặc suy giảm bảo vệ |
| Nhà cung cấp | Thêm SaaS, subprocessor hoặc dịch vụ hỗ trợ | Thay đổi luồng dữ liệu và phụ thuộc bên ngoài |
| Dữ liệu | Chuyển dữ liệu cá nhân sang mục đích hoặc địa điểm mới | Tác động quyền riêng tư và nghĩa vụ pháp lý |
| Giám sát | Thay SIEM, EDR, log pipeline hoặc cảnh báo | Mất khả năng phát hiện hoặc điều tra |
| Sao lưu và phục hồi | Thay nền tảng sao lưu hoặc chính sách lưu giữ | Mất bản sao, tăng thời gian phục hồi |
| Thiết bị và OT | Kết nối thiết bị công nghiệp vào mạng doanh nghiệp | Lan truyền sự cố giữa môi trường IT và OT |
| Quy trình | Thay đổi bước phê duyệt hoặc xử lý sự cố | Bỏ sót kiểm soát và không rõ trách nhiệm |

Không phải mọi thay đổi đều cần một đánh giá chuyên sâu như nhau. Tổ chức có thể sử dụng đánh giá rút gọn cho thay đổi chuẩn, lặp lại, rủi ro thấp đã được phê duyệt trước, nhưng cần có tiêu chí rõ và cơ chế chuyển sang đánh giá đầy đủ khi phạm vi hoặc rủi ro thay đổi.

## 5. Phân biệt security impact assessment với các hoạt động liên quan

| Hoạt động | Trọng tâm | Quan hệ với đánh giá tác động bảo mật |
|---|---|---|
| Change impact assessment | Tác động tổng thể đến nghiệp vụ, kỹ thuật, chi phí, lịch và vận hành | Security impact assessment là phần tập trung vào an toàn thông tin |
| Risk assessment | Nhận diện và đánh giá rủi ro theo kịch bản, khả năng và tác động | Cung cấp phương pháp để đánh giá rủi ro do thay đổi tạo ra |
| Threat modeling | Nhận diện tài sản, ranh giới tin cậy, tác nhân đe dọa và đường tấn công | Có thể là kỹ thuật phân tích sâu cho thay đổi kiến trúc hoặc ứng dụng |
| Vulnerability assessment | Tìm điểm yếu kỹ thuật trong hệ thống hoặc thành phần | Cung cấp bằng chứng về điểm yếu trước hoặc sau thay đổi |
| Penetration testing | Kiểm tra khả năng khai thác trong phạm vi được phép | Là một phương pháp kiểm chứng cho thay đổi có rủi ro cao |
| Privacy impact assessment | Đánh giá tác động đến quyền và dữ liệu cá nhân | Cần phối hợp khi thay đổi ảnh hưởng mục đích, loại dữ liệu, bên nhận hoặc cách xử lý |
| Business impact analysis | Xác định hậu quả gián đoạn và yêu cầu phục hồi nghiệp vụ | Hỗ trợ đánh giá tính sẵn sàng và mức độ trọng yếu |
| Security review | Rà soát thiết kế hoặc cấu hình theo tiêu chí bảo mật | Có thể là một thủ tục nằm trong đánh giá tác động |

Các hoạt động này bổ trợ nhau. Một thay đổi chuyển dữ liệu cá nhân sang nhà cung cấp mới có thể cần đánh giá tác động bảo mật, đánh giá quyền riêng tư, đánh giá nhà cung cấp và rà soát hợp đồng. Không nên coi một cuộc kiểm thử kỹ thuật là bằng chứng thay thế cho toàn bộ các đánh giá đó.

## 6. Nguyên tắc thực hiện đánh giá

### 6.1. Đánh giá theo rủi ro

Độ sâu đánh giá cần tương xứng với mức độ nhạy cảm của tài sản, tác động của thay đổi, độ phức tạp, mức độ phơi lộ và khả năng phục hồi. Thay đổi trên môi trường thử nghiệm không chứa dữ liệu thật có thể cần mức kiểm tra thấp hơn thay đổi trên hệ thống thanh toán hoặc kho dữ liệu khách hàng.

### 6.2. Đánh giá trước khi triển khai

Đánh giá cần diễn ra đủ sớm để có thể thay đổi thiết kế. Nếu chỉ thực hiện sau khi triển khai, tổ chức có thể phải chấp nhận gián đoạn, chi phí quay lui hoặc rủi ro đã phát sinh.

### 6.3. Dựa trên trạng thái thực tế

Không chỉ xem tài liệu thiết kế. Cần đối chiếu cấu hình, sơ đồ, quyền, dữ liệu và kiểm soát đang hoạt động. Những giả định về hệ thống hiện tại cần được xác minh bởi chủ sở hữu kỹ thuật hoặc bằng chứng.

### 6.4. Xem xét toàn bộ vòng đời

Đánh giá không kết thúc ở thời điểm phê duyệt. Cần xem xét triển khai, kiểm thử, vận hành, giám sát, quay lui và thu hồi quyền tạm thời sau khi hoàn thành.

### 6.5. Giữ độc lập và trách nhiệm rõ ràng

Người đề xuất cung cấp thông tin và chịu trách nhiệm về nội dung thay đổi. Người có chuyên môn an toàn thông tin đánh giá rủi ro. Chủ sở hữu tài sản hoặc nghiệp vụ xác nhận tác động. Người có thẩm quyền quyết định chấp nhận rủi ro và phê duyệt triển khai.

### 6.6. Ghi nhận giả định và giới hạn

Nếu thiếu sơ đồ, dữ liệu kiểm thử, thông tin nhà cung cấp hoặc kết quả rà soát, cần ghi rõ giới hạn. Không nên diễn đạt kết luận mạnh hơn bằng chứng có thể hỗ trợ.

## 7. Quy trình đánh giá tác động bảo mật

Một quy trình tham khảo gồm các bước sau:

### Bước 1: Tiếp nhận yêu cầu thay đổi

Thu thập mã thay đổi, người đề xuất, mục đích, lý do, thời gian, hệ thống, môi trường, phạm vi và kế hoạch triển khai. Xác định thay đổi là chuẩn, thông thường hay khẩn cấp theo chính sách.

### Bước 2: Sàng lọc mức độ cần đánh giá

Áp dụng câu hỏi sàng lọc về dữ liệu, quyền truy cập, kết nối, kiến trúc, nhà cung cấp, kiểm soát và tính trọng yếu. Xác định thay đổi có cần đánh giá đầy đủ, đánh giá chuyên môn bổ sung hoặc thủ tục rút gọn.

### Bước 3: Xác định tài sản và chủ sở hữu

Liệt kê tài sản, dữ liệu, hệ thống, dịch vụ và quy trình bị ảnh hưởng. Xác định chủ sở hữu tài sản, chủ sở hữu nghiệp vụ, quản trị hệ thống và bên chịu trách nhiệm.

### Bước 4: Mô tả trạng thái trước và sau

Ghi lại kiến trúc, luồng dữ liệu, quyền, cấu hình và kiểm soát hiện tại; sau đó mô tả trạng thái dự kiến. Làm rõ những thay đổi trong ranh giới tin cậy, kết nối và quyền.

### Bước 5: Nhận diện mối đe dọa và kịch bản rủi ro

Xem xét lạm dụng quyền, truy cập trái phép, rò rỉ dữ liệu, sửa đổi sai lệch, gián đoạn, mất nhật ký, lỗi cấu hình, phụ thuộc bên thứ ba và các kịch bản liên quan.

### Bước 6: Đánh giá kiểm soát hiện có và khoảng trống

Xác định kiểm soát nào tiếp tục hiệu lực, kiểm soát nào bị thay đổi, kiểm soát mới cần thiết và kiểm soát nào có thể bị vô hiệu hóa trong quá trình triển khai.

### Bước 7: Đánh giá rủi ro và biện pháp xử lý

Đánh giá khả năng, tác động và mức rủi ro theo phương pháp của tổ chức. Đề xuất tránh, giảm, chuyển giao hoặc chấp nhận rủi ro theo thẩm quyền.

### Bước 8: Xác định điều kiện phê duyệt

Ghi rõ kiểm thử bắt buộc, phê duyệt chuyên môn, giới hạn triển khai, giám sát tăng cường, kế hoạch quay lui và điều kiện dừng.

### Bước 9: Phê duyệt và triển khai có kiểm soát

Người có thẩm quyền xem xét rủi ro còn lại và các điều kiện. Chỉ triển khai khi các điều kiện bắt buộc đã được đáp ứng hoặc ngoại lệ được phê duyệt đúng thẩm quyền.

### Bước 10: Xác minh sau triển khai và đóng thay đổi

Kiểm tra cấu hình thực tế, quyền, luồng dữ liệu, nhật ký, cảnh báo và kết quả kiểm thử. Xác nhận kiểm soát hoạt động, thu hồi quyền tạm thời, xử lý sai lệch và cập nhật hồ sơ.

~~~mermaid
flowchart TD
    A[Tiếp nhận yêu cầu thay đổi] --> B[Sàng lọc mức độ]
    B --> C[Xác định tài sản và phạm vi]
    C --> D[So sánh trạng thái trước và sau]
    D --> E[Nhận diện kịch bản đe dọa]
    E --> F[Đánh giá kiểm soát và rủi ro]
    F --> G[Đề xuất biện pháp và điều kiện]
    G --> H[Phê duyệt theo thẩm quyền]
    H --> I[Triển khai và kiểm thử]
    I --> J[Xác minh sau triển khai]
    J --> K[Đóng thay đổi và theo dõi]
~~~

## 8. Sàng lọc và phân loại thay đổi

Sàng lọc giúp xác định mức độ đánh giá cần thiết. Một biểu mẫu sàng lọc có thể sử dụng các câu hỏi sau:

| Câu hỏi | Nếu có, cần xem xét |
|---|---|
| Thay đổi có tạo, sửa hoặc xóa luồng dữ liệu không? | Nguồn, đích, mã hóa, bên nhận và vị trí xử lý |
| Có dữ liệu cá nhân hoặc dữ liệu nhạy cảm không? | Quyền riêng tư, mục đích, thời hạn và nghĩa vụ |
| Có mở kết nối mạng hoặc API mới không? | Phân đoạn, xác thực, giới hạn truy cập và giám sát |
| Có thay đổi danh tính hoặc quyền đặc quyền không? | Phê duyệt, SoD, MFA, thời hạn và nhật ký |
| Có thay đổi kiến trúc hoặc nền tảng không? | Ranh giới tin cậy, miền lỗi và phụ thuộc |
| Có nhà cung cấp hoặc subprocessor mới không? | Thẩm định, hợp đồng, dữ liệu và quyền kiểm toán |
| Có thay đổi kiểm soát bảo mật không? | Khoảng trống kiểm soát và biện pháp thay thế |
| Có ảnh hưởng dịch vụ trọng yếu không? | BIA, RTO/RPO, dự phòng và quay lui |
| Có yêu cầu pháp lý hoặc hợp đồng mới không? | Pháp chế, tuân thủ và bằng chứng |
| Có thể gây gián đoạn hoặc mất dữ liệu không? | Sao lưu, kiểm thử, cửa sổ triển khai và phục hồi |

### 8.1. Phân loại theo mức độ

| Loại thay đổi | Đặc điểm | Cách đánh giá |
|---|---|---|
| Chuẩn (standard) | Lặp lại, phạm vi rõ, rủi ro thấp, quy trình đã được phê duyệt trước | Dùng mẫu và điều kiện chuẩn; kiểm tra định kỳ tính phù hợp |
| Thông thường (normal) | Cần đánh giá riêng, có thể ảnh hưởng hệ thống hoặc kiểm soát | Đánh giá tác động đầy đủ theo phạm vi và mức rủi ro |
| Khẩn cấp (emergency) | Cần xử lý nhanh để khôi phục hoặc giảm hậu quả nghiêm trọng | Đánh giá rút gọn trước nếu có thể, phê duyệt khẩn cấp và hậu kiểm bắt buộc |

Không nên gán loại standard chỉ vì thay đổi đã từng được thực hiện. Nếu phiên bản, phạm vi, dữ liệu, quyền hoặc phụ thuộc khác với mẫu đã duyệt, cần đánh giá lại.

### 8.2. Điều kiện chuyển sang đánh giá đầy đủ

Thay đổi ban đầu được sàng lọc thấp cần chuyển sang đánh giá đầy đủ nếu phát hiện:

- Dữ liệu nhạy cảm hoặc hệ thống trọng yếu nằm ngoài phạm vi ban đầu.
- Quyền quản trị hoặc kết nối mới có phạm vi rộng.
- Kiểm soát hiện tại không thể duy trì sau thay đổi.
- Nhà cung cấp hoặc subprocessor mới tham gia.
- Phát sinh ngoại lệ về mã hóa, nhật ký, sao lưu hoặc xác thực.
- Kết quả kiểm thử cho thấy tác động lớn hơn dự kiến.
- Thay đổi có thể ảnh hưởng nghĩa vụ pháp lý hoặc hợp đồng.

## 9. Phân tích tài sản, dữ liệu và luồng xử lý

Đánh giá cần xác định dữ liệu nào được tạo, truy cập, truyền, lưu, sao chép hoặc xóa sau thay đổi. Một sơ đồ luồng dữ liệu đơn giản thường hữu ích hơn mô tả chung.

### 9.1. Xác định dữ liệu

Với mỗi tập dữ liệu, ghi nhận:

- Chủ sở hữu và mục đích sử dụng.
- Nhóm chủ thể dữ liệu nếu có.
- Mức độ nhạy cảm và yêu cầu phân loại.
- Nguồn tạo và hệ thống lưu trữ.
- Bên nhận và mục đích chia sẻ.
- Vị trí lưu trữ, xử lý và sao lưu.
- Thời hạn lưu giữ và cách xóa.
- Yêu cầu mã hóa, che giấu hoặc giảm thiểu dữ liệu.

### 9.2. Xác định luồng dữ liệu

Đối chiếu trạng thái trước và sau thay đổi:

- Có nguồn dữ liệu mới hoặc đích mới không?
- Có thêm bản sao, bộ nhớ đệm hoặc bản ghi nhật ký chứa dữ liệu không?
- Dữ liệu có đi qua mạng công cộng hoặc nhà cung cấp mới không?
- Có thay đổi giao thức, định dạng hoặc cơ chế mã hóa không?
- Có dữ liệu nào được dùng cho mục đích mới không?
- Có thay đổi quyền truy cập của nhân viên hoặc bên ngoài không?

### 9.3. Ví dụ luồng dữ liệu

Một ứng dụng mới gửi thông tin đơn hàng đến nền tảng phân tích bên ngoài. Đánh giá cần xác định trường dữ liệu nào được gửi, có chứa thông tin nhận dạng không, dữ liệu được mã hóa ra sao, nhà cung cấp lưu ở đâu, ai có thể truy cập, subprocessor nào tham gia và khi nào dữ liệu được xóa. Nếu mục đích chỉ là thống kê, có thể xem xét giảm thiểu hoặc tổng hợp dữ liệu trước khi gửi.

### 9.4. Bản đồ luồng dữ liệu phải phản ánh trạng thái sau thay đổi

Không nên chỉ đính kèm sơ đồ kiến trúc cũ. Cần cập nhật sơ đồ thể hiện điểm kết nối, ranh giới tin cậy, thành phần mới, vị trí xử lý và nơi áp dụng kiểm soát. Nếu có phần chưa xác minh, cần ghi rõ để người phê duyệt hiểu giới hạn.

## 10. Đánh giá tác động đến tính bảo mật, toàn vẹn và sẵn sàng

Mô hình CIA (Confidentiality, Integrity, Availability) giúp tổ chức xem xét các thuộc tính bảo vệ cốt lõi.

### 10.1. Tính bảo mật (confidentiality)

Đánh giá liệu thay đổi có làm tăng khả năng người không được phép xem, trích xuất hoặc chia sẻ dữ liệu hay không.

Các câu hỏi:

- Có thêm người dùng, tài khoản dịch vụ hoặc nhà cung cấp được truy cập không?
- Quyền mới có tuân thủ least privilege và segregation of duties không?
- Có dữ liệu nhạy cảm được chuyển sang môi trường hoặc địa điểm mới không?
- Có thay đổi xác thực, mã hóa hoặc quản lý khóa không?
- Nhật ký hoặc dữ liệu có bị hiển thị trong môi trường không phù hợp không?

### 10.2. Tính toàn vẹn (integrity)

Đánh giá liệu thay đổi có làm tăng khả năng sửa, xóa hoặc tạo dữ liệu sai lệch hay không.

Các câu hỏi:

- Ai có thể thay đổi dữ liệu và cấu hình?
- Có kiểm tra tính hợp lệ, chữ ký, checksum hoặc đối soát không?
- Quy trình phê duyệt có được duy trì không?
- Có thể phát hiện và truy vết thay đổi trái phép không?
- Việc chuyển đổi dữ liệu có bảo toàn cấu trúc và quan hệ không?

### 10.3. Tính sẵn sàng (availability)

Đánh giá liệu thay đổi có thể làm dịch vụ gián đoạn hoặc giảm khả năng phục hồi hay không.

Các câu hỏi:

- Có điểm lỗi đơn mới hoặc phụ thuộc nhà cung cấp mới không?
- Có ảnh hưởng đến tải, dung lượng hoặc hiệu năng không?
- Sao lưu và phục hồi có tiếp tục hoạt động không?
- RTO/RPO có còn đáp ứng yêu cầu nghiệp vụ không?
- Có kế hoạch quay lui và năng lực vận hành thủ công không?

### 10.4. Tác động quyền riêng tư

Khi thay đổi ảnh hưởng dữ liệu cá nhân, cần xem xét thêm tính cần thiết, mục đích, minh bạch, giới hạn dữ liệu, quyền cá nhân, bên nhận, địa điểm và thời hạn lưu giữ. Đánh giá tác động bảo mật không tự động thay thế đánh giá tác động quyền riêng tư nếu pháp luật hoặc chính sách yêu cầu.

### 10.5. Bảng đánh giá ví dụ

| Thuộc tính | Trước thay đổi | Sau thay đổi | Câu hỏi cần xác minh |
|---|---|---|---|
| Bảo mật | Chỉ ứng dụng nội bộ truy cập dữ liệu | Thêm API cho đối tác | Xác thực, giới hạn dữ liệu và giám sát đã đủ chưa? |
| Toàn vẹn | Giao dịch được phê duyệt trong ứng dụng | Dữ liệu được đồng bộ tự động | Có xác thực nguồn, chống gửi lặp và đối soát không? |
| Sẵn sàng | Một cụm dịch vụ nội bộ | Phụ thuộc API bên ngoài | Có timeout, retry, circuit breaker và phương án dự phòng không? |
| Quyền riêng tư | Dữ liệu lưu trong phạm vi hiện tại | Dữ liệu được chuyển đến bên xử lý mới | Vai trò, căn cứ, địa điểm và hợp đồng đã được đánh giá chưa? |

## 11. Nhận diện mối đe dọa và kịch bản rủi ro

Đánh giá tác động cần đi xa hơn việc liệt kê thay đổi kỹ thuật. Người đánh giá nên mô tả các cách thay đổi có thể bị lạm dụng, bị cấu hình sai hoặc thất bại trong điều kiện vận hành.

### 11.1. Các nhóm mối đe dọa

- Truy cập trái phép do quyền mới quá rộng hoặc xác thực yếu.
- Lộ dữ liệu do luồng dữ liệu hoặc bên nhận mới không được kiểm soát.
- Sửa đổi sai lệch do quy trình đồng bộ hoặc phân quyền không phù hợp.
- Gián đoạn do lỗi cấu hình, quá tải hoặc phụ thuộc dịch vụ bên ngoài.
- Mất khả năng phát hiện do nhật ký hoặc cảnh báo bị thay đổi.
- Lạm dụng quyền đặc quyền trong quá trình triển khai.
- Lỗi phần mềm hoặc thành phần dễ bị khai thác được đưa vào môi trường.
- Rủi ro chuỗi cung ứng từ nhà cung cấp, thư viện hoặc subprocessor.
- Mất dữ liệu do chuyển đổi, xóa hoặc sao lưu không đúng.
- Rủi ro nội bộ do quy trình phê duyệt hoặc phân tách nhiệm vụ bị bỏ qua.

### 11.2. Cấu trúc kịch bản rủi ro

Một kịch bản có thể mô tả theo cấu trúc:

**Do [mối đe dọa hoặc điều kiện], [điểm yếu/thay đổi] có thể dẫn đến [sự kiện], gây [tác động] đối với [tài sản hoặc mục tiêu].**

Ví dụ: “Do API đối tác mới chỉ kiểm tra khóa truy cập mà không ràng buộc phạm vi dữ liệu theo khách hàng, một khóa bị lộ có thể cho phép truy xuất hồ sơ của nhiều khách hàng, gây lộ dữ liệu cá nhân và vi phạm nghĩa vụ hợp đồng.”

### 11.3. Kỹ thuật threat modeling

Với thay đổi phức tạp, có thể dùng mô hình hóa mối đe dọa để:

- Xác định tài sản và ranh giới tin cậy.
- Xác định tác nhân, mục tiêu và khả năng của họ.
- Liệt kê điểm vào, luồng dữ liệu và giao diện.
- Xem xét các kịch bản giả mạo, sửa đổi, chối bỏ, tiết lộ, từ chối dịch vụ và nâng quyền.
- Liên kết kịch bản với kiểm soát hiện có và biện pháp bổ sung.

Mô hình hóa cần tập trung vào kiến trúc và thay đổi thực tế. Không nên tạo danh sách đe dọa chung chung mà không liên kết với thành phần hoặc đường tấn công cụ thể.

## 12. Đánh giá kiểm soát hiện có và khoảng trống

Thay đổi có thể tạo kiểm soát mới, làm thay đổi kiểm soát hiện có hoặc vô tình loại bỏ một lớp bảo vệ. Cần lập bản đồ kiểm soát trước và sau thay đổi.

| Nhóm kiểm soát | Câu hỏi đánh giá |
|---|---|
| Quản lý danh tính | Có định danh riêng, MFA, least privilege và quy trình thu hồi không? |
| Phân tách nhiệm vụ | Người đề xuất, phê duyệt, triển khai và xác minh có được phân tách phù hợp không? |
| Phân đoạn mạng | Luồng mới có giới hạn nguồn, đích, cổng và giao thức không? |
| Mã hóa | Dữ liệu khi truyền và khi lưu có được bảo vệ; ai quản lý khóa? |
| Ghi nhật ký | Sự kiện quan trọng có được ghi, bảo vệ và chuyển đến nơi giám sát không? |
| Phát hiện | Quy tắc cảnh báo có được cập nhật cho hành vi mới không? |
| Bảo vệ đầu cuối | EDR, chống mã độc và kiểm soát thiết bị có bao phủ thành phần mới không? |
| Quản lý lỗ hổng | Thành phần mới có được quét, vá và theo dõi không? |
| Sao lưu và phục hồi | Dữ liệu mới có trong phạm vi sao lưu và kiểm thử khôi phục không? |
| Quản lý cấu hình | Cấu hình có chuẩn, kiểm soát thay đổi và phát hiện sai lệch không? |
| Ứng phó sự cố | Đầu mối, playbook và quyền điều tra có được cập nhật không? |
| Nhà cung cấp | Nghĩa vụ, bằng chứng, subprocessor và quyền kiểm toán đã rõ chưa? |

Một kiểm soát được ghi trong chính sách chưa đủ để chứng minh nó hoạt động. Cần xem xét cấu hình, phạm vi triển khai, chủ sở hữu, bằng chứng và kết quả kiểm thử. Nếu thay đổi tạm thời tắt một kiểm soát, cần xác định lý do, thời hạn, biện pháp bù đắp và người phê duyệt.

## 13. Đánh giá rủi ro trước và sau biện pháp

Đánh giá tác động cần phân biệt rủi ro trước khi áp dụng biện pháp xử lý và rủi ro còn lại sau khi biện pháp được thiết kế hoặc triển khai.

### 13.1. Rủi ro vốn có

Rủi ro vốn có (inherent risk) là mức rủi ro của kịch bản khi chưa tính đến hiệu lực của các kiểm soát được xem xét. Nó giúp người đánh giá hiểu quy mô tác động và khả năng xảy ra nếu thay đổi tạo ra một điểm yếu mà không có biện pháp bảo vệ.

### 13.2. Rủi ro còn lại

Rủi ro còn lại (residual risk) là mức rủi ro vẫn tồn tại sau khi tính đến các kiểm soát và biện pháp xử lý. Không nên tự động giảm mức rủi ro chỉ vì một biện pháp được ghi trong kế hoạch. Cần xác định biện pháp đã triển khai hay chưa, phạm vi bao phủ, cách kiểm thử và bằng chứng vận hành.

### 13.3. Ma trận khả năng và tác động minh họa

| Mức | Khả năng xảy ra | Tác động |
|---|---|---|
| 1 - Thấp | Hiếm gặp trong điều kiện đã biết | Ảnh hưởng nhỏ, dễ phục hồi, không tác động đáng kể đến dữ liệu hoặc dịch vụ |
| 2 - Hạn chế | Có thể xảy ra nhưng không thường xuyên | Ảnh hưởng cục bộ, có thể xử lý bằng nguồn lực hiện có |
| 3 - Trung bình | Có cơ sở để dự kiến xảy ra trong vòng đời hệ thống | Ảnh hưởng đáng kể đến một đơn vị hoặc một nhóm dữ liệu |
| 4 - Cao | Có khả năng xảy ra trong điều kiện vận hành hoặc đe dọa hiện tại | Ảnh hưởng lớn đến dịch vụ, dữ liệu hoặc nghĩa vụ |
| 5 - Rất cao | Dễ xảy ra hoặc đã có dấu hiệu rõ | Ảnh hưởng nghiêm trọng, lan rộng hoặc khó phục hồi |

Một cách tính đơn giản là:

\[
\text{Điểm rủi ro} = \text{Khả năng} \times \text{Tác động}
\]

Nếu dùng thang 1 đến 5 cho mỗi chiều, điểm có thể nằm trong khoảng 1 đến 25. Tổ chức cần định nghĩa ngưỡng thấp, trung bình, cao và nghiêm trọng trong phương pháp đã phê duyệt. Điểm số chỉ hỗ trợ so sánh và ưu tiên; cần ghi rõ kịch bản, căn cứ đánh giá và giới hạn.

### 13.4. Đánh giá tác động không chỉ dựa vào điểm tổng

Hai kịch bản có cùng điểm số có thể cần quyết định khác nhau. Ví dụ, rủi ro lộ dữ liệu cá nhân quy mô lớn có thể cần xử lý khác rủi ro gián đoạn ngắn ở môi trường thử nghiệm. Cần xem xét tác động pháp lý, hợp đồng, quyền con người, khả năng phục hồi và mức độ vượt khẩu vị.

### 13.5. Chấp nhận rủi ro

Nếu rủi ro còn lại vượt khẩu vị hoặc giới hạn, thay đổi cần được xử lý, thiết kế lại hoặc chuyển cấp theo thẩm quyền. Người đề xuất không tự chấp nhận rủi ro cho tài sản mà họ không sở hữu. Quyết định chấp nhận cần ghi rõ kịch bản, điểm số hoặc mức đánh giá, lý do, kiểm soát bù đắp, thời hạn, điều kiện rà soát và người có thẩm quyền.

## 14. Thiết kế biện pháp giảm thiểu

Biện pháp cần liên kết trực tiếp với kịch bản rủi ro. Có thể áp dụng một hoặc nhiều cách:

### 14.1. Tránh rủi ro

Điều chỉnh thiết kế hoặc loại bỏ phần thay đổi tạo rủi ro không thể chấp nhận. Ví dụ, không chuyển dữ liệu nhận dạng sang dịch vụ bên ngoài nếu chưa có căn cứ và kiểm soát phù hợp.

### 14.2. Giảm khả năng xảy ra

- Giới hạn quyền truy cập và áp dụng MFA.
- Phân đoạn mạng, giới hạn nguồn và đích kết nối.
- Xác thực API, kiểm tra quyền theo từng đối tượng dữ liệu.
- Rà soát mã nguồn, kiểm thử bảo mật và quét lỗ hổng.
- Áp dụng cấu hình chuẩn, quản lý bí mật và quản lý khóa.
- Tách quyền triển khai khỏi quyền phê duyệt.

### 14.3. Giảm tác động

- Mã hóa và giảm thiểu dữ liệu.
- Giới hạn phạm vi dữ liệu được chia sẻ.
- Tách miền quản trị và bảo vệ bản sao lưu.
- Thiết lập giới hạn tải, circuit breaker và phương án vận hành dự phòng.
- Chuẩn bị quy trình thu hồi khóa, tài khoản hoặc kết nối khẩn cấp.
- Duy trì phương án phục hồi và truyền thông sự cố.

### 14.4. Tăng khả năng phát hiện

- Ghi nhật ký sự kiện liên quan đến thay đổi.
- Cập nhật cảnh báo cho luồng dữ liệu và hành vi mới.
- Theo dõi quyền đặc quyền và kết nối bên ngoài.
- Thiết lập giám sát cấu hình và phát hiện sai lệch.
- Kiểm tra định kỳ các điều kiện bảo mật sau triển khai.

### 14.5. Chuyển giao hoặc chia sẻ rủi ro

Hợp đồng, bảo hiểm hoặc thỏa thuận dịch vụ có thể phân bổ một phần trách nhiệm hoặc tổn thất. Tuy nhiên, chuyển giao không loại bỏ rủi ro kỹ thuật, trách nhiệm pháp lý hoặc nghĩa vụ của tổ chức. Cần kiểm tra phạm vi bảo hiểm, điều khoản loại trừ, giới hạn bồi thường và năng lực thực tế của bên nhận.

### 14.6. Kiểm soát bù đắp

Nếu chưa thể triển khai kiểm soát lý tưởng, có thể dùng kiểm soát bù đắp trong thời gian giới hạn. Ví dụ, nếu chưa tích hợp được xác thực mạnh cho một giao diện cũ, có thể giới hạn nguồn truy cập, đặt gateway, giám sát tăng cường và yêu cầu chuyển đổi theo thời hạn. Kiểm soát bù đắp cần có chủ sở hữu, tiêu chí hiệu lực, bằng chứng và ngày hết hạn.

## 15. Yêu cầu kiểm thử bảo mật

Kiểm thử cần chứng minh thay đổi hoạt động theo thiết kế và không làm suy yếu các thuộc tính bảo mật. Phạm vi kiểm thử phụ thuộc loại thay đổi và mức rủi ro.

| Loại kiểm thử | Mục đích | Ví dụ |
|---|---|---|
| Kiểm thử chức năng | Xác minh chức năng nghiệp vụ | API trả đúng dữ liệu theo yêu cầu |
| Kiểm thử phân quyền | Xác minh người dùng chỉ truy cập dữ liệu được phép | Người dùng A không đọc được hồ sơ của người dùng B |
| Kiểm thử xác thực | Xác minh cơ chế đăng nhập và token | Token hết hạn hoặc sai chữ ký bị từ chối |
| Kiểm thử cấu hình | Xác minh cấu hình bảo mật | Cổng không cần thiết bị đóng, mã hóa được bật |
| Quét lỗ hổng | Tìm điểm yếu đã biết trong thành phần | Quét máy chủ, thư viện và container mới |
| Kiểm thử bảo mật ứng dụng | Kiểm tra lỗi logic và luồng dữ liệu | Kiểm tra injection, kiểm soát truy cập và xử lý lỗi |
| Kiểm thử xâm nhập | Đánh giá khả năng khai thác trong phạm vi cho phép | Kiểm thử API hoặc thành phần mới có mức rủi ro cao |
| Kiểm thử tích hợp | Kiểm tra giao tiếp và phụ thuộc | Xác minh xác thực hai chiều giữa ứng dụng và dịch vụ |
| Kiểm thử phục hồi | Xác minh khả năng khôi phục | Khôi phục dữ liệu sau chuyển đổi schema |
| Kiểm thử giám sát | Xác minh log và cảnh báo | Sự kiện truy cập bất thường được gửi đến SIEM |

Kết quả kiểm thử cần gắn với phiên bản, môi trường, dữ liệu thử nghiệm, người thực hiện, phạm vi và phát hiện. Nếu có lỗi chưa khắc phục, cần đánh giá tác động, biện pháp tạm thời và người có thẩm quyền quyết định.

## 16. Kế hoạch triển khai và quay lui

Đánh giá bảo mật cần liên kết với kế hoạch triển khai. Một thay đổi an toàn về thiết kế vẫn có thể gây rủi ro nếu triển khai sai, thiếu giám sát hoặc không thể quay lui.

### 16.1. Nội dung kế hoạch triển khai

- Các bước triển khai theo thứ tự.
- Người thực hiện và người phê duyệt.
- Cửa sổ thay đổi và thông báo cho bên liên quan.
- Điều kiện tiên quyết và phụ thuộc.
- Bản sao lưu hoặc điểm khôi phục trước thay đổi.
- Kiểm tra trước, trong và sau triển khai.
- Chỉ số giám sát và ngưỡng dừng.
- Kênh liên lạc và đầu mối ứng phó.
- Cách xử lý lỗi và quyết định quay lui.

### 16.2. Tiêu chí quay lui

Tiêu chí cần đo được hoặc mô tả rõ, ví dụ:

- Xác thực hoặc phân quyền không hoạt động theo yêu cầu.
- Phát hiện truy cập trái phép hoặc rò rỉ dữ liệu.
- Nhật ký bảo mật không được ghi hoặc chuyển tiếp.
- Dịch vụ vượt ngưỡng lỗi hoặc thời gian phản hồi cho phép.
- Sao lưu hoặc khôi phục không đáp ứng tiêu chí.
- Kết nối mới tạo ra phạm vi truy cập rộng hơn phê duyệt.
- Kiểm soát trọng yếu bị vô hiệu hóa ngoài dự kiến.

### 16.3. Quay lui phải được kiểm tra

Kế hoạch quay lui cần xác định cách khôi phục cấu hình, dữ liệu, quyền và kết nối. Không nên giả định có thể quay lui nếu thay đổi schema dữ liệu, định dạng hoặc khóa làm trạng thái cũ không tương thích. Cần thử nghiệm trong môi trường phù hợp và lưu bằng chứng.

### 16.4. Không xóa dấu vết

Khi quay lui, cần bảo toàn nhật ký, cấu hình trước/sau, kết quả kiểm thử và lý do quyết định. Không xóa dữ liệu hoặc log cần cho điều tra sự cố. Nếu thay đổi thất bại, hồ sơ phải phản ánh tình trạng và hành động đã thực hiện.

## 17. Thay đổi khẩn cấp

Thay đổi khẩn cấp có thể cần thiết để khôi phục dịch vụ, xử lý lỗ hổng nghiêm trọng hoặc ngăn hậu quả đang diễn ra. Thời gian gấp không loại bỏ nhu cầu xem xét rủi ro, nhưng có thể yêu cầu quy trình rút gọn.

### 17.1. Đánh giá trước trong khả năng cho phép

Trước khi triển khai, xác định tối thiểu:

- Mục đích khẩn cấp và sự kiện kích hoạt.
- Hệ thống, dữ liệu và phạm vi bị ảnh hưởng.
- Rủi ro chính nếu thực hiện và nếu không thực hiện.
- Người phê duyệt khẩn cấp.
- Biện pháp bảo vệ tối thiểu.
- Cách kiểm tra kết quả và tiêu chí quay lui.
- Đầu mối liên lạc và giám sát sau triển khai.

### 17.2. Hậu kiểm bắt buộc

Sau khi xử lý tình huống, cần hoàn thiện hồ sơ, xác minh cấu hình thực tế, rà soát quyền tạm thời, kiểm tra nhật ký và đánh giá rủi ro còn lại. Hậu kiểm cần được thực hiện trong thời hạn do chính sách quy định.

### 17.3. Ngăn lạm dụng quy trình khẩn cấp

Nếu cùng một loại thay đổi thường xuyên được gọi là khẩn cấp, cần tìm nguyên nhân như lập kế hoạch kém, thiếu quy trình chuẩn hoặc quản lý lỗ hổng chậm. Quy trình khẩn cấp không nên trở thành cách thường xuyên để bỏ qua phê duyệt và kiểm soát.

## 18. Phê duyệt, điều kiện go/no-go và quản lý ngoại lệ

Người phê duyệt cần có đủ thông tin để hiểu phạm vi thay đổi, tác động, rủi ro còn lại và bằng chứng. Có thể thiết lập các cổng quyết định:

| Cổng quyết định | Điều kiện |
|---|---|
| Đủ thông tin để đánh giá | Phạm vi, chủ sở hữu, tài sản, dữ liệu và kiến trúc đã được mô tả |
| Đủ kiểm soát để phê duyệt | Kịch bản rủi ro được đánh giá, biện pháp có chủ sở hữu và tiêu chí kiểm chứng |
| Đủ điều kiện triển khai | Phê duyệt cần thiết, kiểm thử, sao lưu, giám sát và quay lui đã sẵn sàng |
| Đủ điều kiện đóng | Kiểm tra sau triển khai đạt, sai lệch được xử lý, quyền tạm thời được thu hồi |

### 18.1. Điều kiện go

Có thể cho phép triển khai khi:

- Phạm vi và tác động đã được xác định.
- Rủi ro còn lại nằm trong giới hạn được phép hoặc đã được chấp nhận đúng thẩm quyền.
- Kiểm soát bắt buộc đã được triển khai hoặc có biện pháp bù đắp hợp lệ.
- Kết quả kiểm thử đáp ứng tiêu chí.
- Kế hoạch giám sát và quay lui khả thi.
- Các bên liên quan đã xác nhận trách nhiệm.

### 18.2. Điều kiện no-go

Không nên triển khai khi:

- Chưa xác định được dữ liệu hoặc hệ thống bị ảnh hưởng.
- Có rủi ro nghiêm trọng chưa có biện pháp xử lý hoặc quyết định chấp nhận hợp lệ.
- Kiểm soát bắt buộc bị vô hiệu hóa mà chưa có biện pháp thay thế.
- Kết quả kiểm thử cho thấy lỗi trọng yếu chưa được xử lý.
- Không có phương án phục hồi cho thay đổi có nguy cơ gây mất dữ liệu hoặc gián đoạn lớn.
- Thiếu phê duyệt hoặc nghĩa vụ pháp lý/hợp đồng chưa được giải quyết.

### 18.3. Quản lý ngoại lệ

Ngoại lệ cần ghi rõ yêu cầu không đáp ứng, lý do, phạm vi, thời hạn, rủi ro, kiểm soát bù đắp, người phê duyệt và điều kiện đóng. Ngoại lệ không nên được duy trì vô thời hạn. Khi hết hạn hoặc bối cảnh thay đổi, cần đánh giá lại.

## 19. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm trong đánh giá |
|---|---|
| Người đề xuất thay đổi | Mô tả mục tiêu, phạm vi, thiết kế, tác động dự kiến và kế hoạch triển khai |
| Chủ sở hữu dịch vụ/nghiệp vụ | Xác định mức độ trọng yếu, ảnh hưởng người dùng và điều kiện vận hành |
| Chủ sở hữu tài sản/dữ liệu | Xác nhận phân loại, mục đích, quyền truy cập và yêu cầu bảo vệ |
| Kiến trúc sư/CNTT | Cung cấp sơ đồ, phụ thuộc, cấu hình và đánh giá kỹ thuật |
| An toàn thông tin | Phân tích kịch bản, kiểm soát, rủi ro và yêu cầu kiểm thử |
| Quyền riêng tư/pháp chế | Đánh giá nghĩa vụ dữ liệu, hợp đồng và pháp luật khi có liên quan |
| Vận hành | Chuẩn bị triển khai, giám sát, sao lưu, quay lui và hậu kiểm |
| CAB hoặc hội đồng thay đổi | Xem xét thay đổi theo thẩm quyền và mức độ rủi ro |
| Chủ sở hữu rủi ro | Quyết định xử lý hoặc chấp nhận rủi ro trong phạm vi thẩm quyền |
| Kiểm toán nội bộ | Đánh giá độc lập tính đầy đủ và hiệu lực của quy trình, không vận hành thay đổi |

Một người có thể đảm nhiệm nhiều vai trò trong tổ chức nhỏ, nhưng cần quản lý xung đột lợi ích và phân tách các bước quan trọng. Người triển khai không nên tự phê duyệt thay đổi có rủi ro cao và tự xác nhận hiệu lực của chính mình nếu quy trình yêu cầu kiểm tra độc lập.

## 20. Hồ sơ và bằng chứng cần lưu

Hồ sơ đánh giá cần cho phép người rà soát hiểu thay đổi là gì, rủi ro nào được xem xét, ai quyết định và kết quả sau triển khai ra sao.

| Hồ sơ/bằng chứng | Nội dung |
|---|---|
| Yêu cầu thay đổi | Mã, mục đích, người đề xuất, thời gian và phạm vi |
| Mô tả trước/sau | Kiến trúc, cấu hình, luồng dữ liệu và quyền |
| Danh mục tài sản | Hệ thống, dữ liệu, chủ sở hữu và mức độ trọng yếu |
| Sàng lọc | Câu trả lời, phân loại và lý do chọn mức đánh giá |
| Kịch bản rủi ro | Mối đe dọa, điểm yếu, sự kiện và hậu quả |
| Đánh giá kiểm soát | Kiểm soát hiện có, khoảng trống và biện pháp bổ sung |
| Đánh giá rủi ro | Khả năng, tác động, rủi ro vốn có và rủi ro còn lại |
| Ý kiến chuyên môn | An toàn thông tin, quyền riêng tư, pháp chế và kiến trúc |
| Phê duyệt | Người phê duyệt, thời điểm, điều kiện và quyết định |
| Kết quả kiểm thử | Phạm vi, môi trường, kết quả, lỗi và xử lý |
| Kế hoạch triển khai/quay lui | Bước thực hiện, giám sát, ngưỡng dừng và khôi phục |
| Xác minh sau triển khai | Cấu hình thực tế, quyền, log, cảnh báo và kiểm soát |
| Ngoại lệ | Lý do, thời hạn, kiểm soát bù đắp và người chấp nhận |
| Đóng thay đổi | Kết quả, vấn đề còn lại, hành động tiếp theo và người xác nhận |

Hồ sơ cần được lưu theo chính sách quản lý tài liệu và phân loại thông tin. Không đính kèm bí mật, mật khẩu hoặc dữ liệu cá nhân thật nếu không cần thiết. Bằng chứng nên có nguồn, thời điểm, phiên bản và người cung cấp để có thể truy xuất.

## 21. Chỉ số theo dõi hiệu lực đánh giá

Chỉ số giúp tổ chức hiểu quy trình có phát hiện rủi ro kịp thời và có kiểm soát được thay đổi sau triển khai hay không.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Tỷ lệ thay đổi thuộc diện đánh giá có hồ sơ đầy đủ | Mức độ tuân thủ quy trình | Kiểm tra chất lượng nội dung, không chỉ sự hiện diện của biểu mẫu |
| Tỷ lệ thay đổi được đánh giá trước triển khai | Khả năng phát hiện rủi ro sớm | Phân tích riêng thay đổi khẩn cấp |
| Số thay đổi phải quay lui do vấn đề bảo mật | Dấu hiệu chất lượng đánh giá hoặc kiểm thử | Xem nguyên nhân và mức độ tác động |
| Tỷ lệ phát hiện kiểm thử được xử lý trước triển khai | Hiệu lực cổng phê duyệt | Xác định cách xử lý ngoại lệ |
| Số ngoại lệ bảo mật đang còn hiệu lực | Quy mô rủi ro được chấp nhận có điều kiện | Theo dõi thời hạn và kiểm soát bù đắp |
| Tỷ lệ hậu kiểm hoàn tất đúng hạn | Hiệu lực kiểm soát sau thay đổi | Đặc biệt quan trọng với thay đổi khẩn cấp |
| Số sự cố liên quan đến thay đổi | Kết quả an toàn sau triển khai | Liên kết sự cố với mã thay đổi và nguyên nhân |
| Tỷ lệ thay đổi có kế hoạch quay lui đã kiểm thử | Mức độ sẵn sàng phục hồi | Không chỉ kiểm tra có tài liệu |
| Tỷ lệ quyền tạm thời được thu hồi đúng hạn | Hiệu lực kiểm soát sau triển khai | Đối chiếu hệ thống thực tế |
| Số thay đổi không đăng ký được phát hiện | Mức độ bao phủ của quản trị thay đổi | Phân tích nguyên nhân ngoài luồng |

Mỗi chỉ số cần định nghĩa, nguồn dữ liệu, kỳ đo, người chịu trách nhiệm và ngưỡng hành động. Không nên đặt mục tiêu bằng không thay đổi khẩn cấp hoặc không có ngoại lệ; cần bảo đảm chúng được kiểm soát, ghi nhận và phê duyệt phù hợp.

## 22. Ví dụ thực tế: tích hợp API với nhà cung cấp bên ngoài

Một doanh nghiệp muốn tích hợp hệ thống quản lý đơn hàng với nền tảng chăm sóc khách hàng của nhà cung cấp SaaS. Thay đổi cho phép nền tảng SaaS nhận mã đơn hàng, trạng thái giao hàng, tên và thông tin liên hệ để nhân viên hỗ trợ có thể trả lời khách hàng.

### 22.1. Mô tả thay đổi

- Thêm API kết nối từ hệ thống đơn hàng đến nền tảng SaaS.
- Tạo tài khoản dịch vụ và khóa API.
- Truyền dữ liệu đơn hàng và thông tin liên hệ.
- Cho phép nhân viên hỗ trợ của nhà cung cấp truy cập một phần hồ sơ.
- Ghi nhận giao dịch API và hoạt động truy cập trong nhật ký.

### 22.2. Tài sản và tác động

Dữ liệu liên hệ và lịch sử đơn hàng có thể là dữ liệu cá nhân hoặc dữ liệu nghiệp vụ nhạy cảm. Hệ thống đơn hàng là dịch vụ trọng yếu đối với hoạt động giao hàng. Nền tảng SaaS trở thành một bên tiếp nhận và xử lý dữ liệu mới, đồng thời tạo phụ thuộc vào API và dịch vụ định danh của nhà cung cấp.

### 22.3. Kịch bản rủi ro

| Kịch bản | Nguyên nhân/thay đổi | Tác động |
|---|---|---|
| Lộ dữ liệu qua API | Khóa API bị lộ hoặc quyền truy xuất quá rộng | Người không được phép đọc dữ liệu nhiều khách hàng |
| Truy cập sai hồ sơ | API không kiểm tra quyền theo từng mã khách hàng | Nhân viên có thể xem dữ liệu ngoài phạm vi cần thiết |
| Sửa dữ liệu sai lệch | API cho phép ghi trạng thái đơn hàng ngoài mục đích | Thông tin giao hàng bị thay đổi trái phép |
| Gián đoạn tích hợp | Nền tảng SaaS hoặc API không khả dụng | Nhân viên hỗ trợ thiếu thông tin xử lý yêu cầu |
| Mất khả năng điều tra | Nhật ký API không được chuyển hoặc bảo vệ | Khó xác định nguồn truy cập và phạm vi ảnh hưởng |
| Rủi ro bên xử lý | Subprocessor hoặc đội hỗ trợ có quyền truy cập ngoài dự kiến | Dữ liệu được tiếp cận hoặc xử lý ngoài phạm vi |

### 22.4. Biện pháp đề xuất

- Dùng tài khoản dịch vụ riêng, quyền tối thiểu và khóa có thời hạn/luân chuyển.
- Xác thực mạnh giữa hai hệ thống và giới hạn nguồn kết nối.
- Kiểm tra quyền theo từng đối tượng dữ liệu ở phía API.
- Chỉ truyền trường dữ liệu cần thiết; cân nhắc che giấu dữ liệu không cần cho hỗ trợ.
- Chỉ cho phép đọc nếu nghiệp vụ không cần ghi dữ liệu.
- Giới hạn tốc độ, kích thước yêu cầu và phát hiện hành vi bất thường.
- Mã hóa khi truyền, bảo vệ bí mật và giới hạn người có quyền truy cập.
- Gửi nhật ký đến hệ thống giám sát độc lập và kiểm thử cảnh báo.
- Đánh giá DPA, vị trí xử lý, subprocessor và thời hạn lưu giữ.
- Kiểm thử phân quyền, token hết hạn, lỗi xác thực, truy cập chéo khách hàng và quay lui.

### 22.5. Điều kiện phê duyệt và đóng

Trước triển khai, chủ sở hữu dữ liệu xác nhận trường dữ liệu và mục đích; an toàn thông tin xác nhận kiểm soát API; pháp chế/quyền riêng tư rà soát nghĩa vụ khi có liên quan; chủ sở hữu dịch vụ xác nhận phương án vận hành khi API lỗi. Sau triển khai, nhóm vận hành xác minh quyền thực tế, nhật ký, cảnh báo và kết quả kiểm thử. Khóa hoặc quyền tạm thời không còn cần thiết phải được thu hồi.

Nếu nền tảng SaaS không thể đáp ứng kiểm soát truy cập theo từng khách hàng hoặc không cung cấp đủ thông tin về bên xử lý phụ, rủi ro cần được đánh giá lại trước khi mở rộng dữ liệu.

## 23. Những sai lầm thường gặp

- **Đánh giá quá muộn:** chỉ xem xét bảo mật sau khi thiết kế hoặc triển khai đã hoàn tất.
- **Chỉ xem thành phần thay đổi:** bỏ qua hệ thống, dữ liệu và kiểm soát phụ thuộc.
- **Dùng biểu mẫu chung chung:** ghi “không ảnh hưởng bảo mật” mà không có căn cứ.
- **Chỉ xem CIA ở mức khẩu hiệu:** không gắn thuộc tính với tài sản và kịch bản cụ thể.
- **Bỏ qua quyền riêng tư:** thêm luồng dữ liệu cá nhân nhưng không xem xét mục đích, bên nhận và địa điểm.
- **Tin vào tài liệu thiết kế:** không xác minh cấu hình và quyền thực tế.
- **Đánh giá điểm rủi ro thiếu nhất quán:** không định nghĩa thang đo hoặc không giải thích căn cứ.
- **Giảm điểm vì biện pháp mới chỉ nằm trên kế hoạch:** chưa kiểm tra việc triển khai và hiệu lực.
- **Bỏ qua nhà cung cấp và subprocessor:** không đánh giá chuỗi xử lý và phụ thuộc.
- **Không có tiêu chí go/no-go:** thay đổi được triển khai dù điều kiện bảo mật chưa đạt.
- **Không kiểm thử quay lui:** kế hoạch phục hồi không khả thi khi dữ liệu hoặc schema đã thay đổi.
- **Lạm dụng thay đổi khẩn cấp:** dùng quy trình khẩn cấp để né phê duyệt thường lệ.
- **Không hậu kiểm:** không xác minh quyền tạm thời, nhật ký, cảnh báo và cấu hình sau triển khai.
- **Đóng hồ sơ chỉ dựa trên lời xác nhận:** thiếu bằng chứng cho thấy kiểm soát hoạt động đúng.
- **Không cập nhật hồ sơ rủi ro:** tác động mới không được chuyển vào risk register hoặc danh mục kiểm soát.

## 24. Bài tập tự kiểm tra

**Tình huống:** Một tổ chức dự kiến chuyển cơ sở dữ liệu nhân sự từ máy chủ nội bộ sang dịch vụ cơ sở dữ liệu được quản lý trên nền tảng đám mây. Dữ liệu gồm thông tin định danh, hợp đồng lao động, thông tin lương và hồ sơ nghỉ phép. Nhà cung cấp sẽ vận hành bản vá nền tảng và sao lưu; nhóm CNTT nội bộ vẫn quản lý cấu hình ứng dụng và tài khoản truy cập. Dự án muốn hoàn thành trong một cửa sổ bảo trì ngắn. Hiện tại, quy trình sao lưu được kiểm thử hằng quý và nhật ký truy cập được lưu trong hệ thống SIEM nội bộ.

Hãy thực hiện các yêu cầu sau:

1. Xác định phạm vi, tài sản, chủ sở hữu và các bên liên quan cần tham gia đánh giá.
2. So sánh luồng dữ liệu, quyền quản trị, vị trí xử lý và kiểm soát trước/sau thay đổi.
3. Xây dựng ít nhất bốn kịch bản rủi ro liên quan đến bảo mật, toàn vẹn, sẵn sàng và quyền riêng tư.
4. Xác định các kiểm soát cần có đối với mã hóa, khóa, IAM, nhật ký, sao lưu và subprocessor.
5. Đề xuất phương pháp kiểm thử và tiêu chí go/no-go.
6. Xác định kế hoạch quay lui, điều kiện dừng và bằng chứng cần lưu.
7. Nêu cách đánh giá rủi ro còn lại và thẩm quyền chấp nhận.

Một phương án phù hợp cần xác định dữ liệu nhân sự có độ nhạy cảm cao, đánh giá vị trí và quyền truy cập của nhà cung cấp, trách nhiệm quản lý khóa, phạm vi sao lưu và khả năng truy cập nhật ký. Cần kiểm thử xuất/nhập dữ liệu, toàn vẹn bản ghi, quyền truy cập theo vai trò, khôi phục trong RTO/RPO, chuyển nhật ký và thu hồi quyền hỗ trợ. Cửa sổ bảo trì ngắn không được làm mất bước phê duyệt hoặc kiểm thử trọng yếu. Nếu chưa chứng minh được khả năng khôi phục hoặc kiểm soát quyền truy cập, cần điều chỉnh lịch hoặc phạm vi triển khai và chuyển cấp rủi ro theo thẩm quyền.

## Kết luận

Security impact assessment giúp tổ chức hiểu thay đổi dự kiến ảnh hưởng thế nào đến tài sản, dữ liệu, hệ thống, kiểm soát và nghĩa vụ an toàn thông tin. Đánh giá hiệu quả cần xác định phạm vi và trạng thái trước/sau, phân tích luồng dữ liệu và kịch bản đe dọa, kiểm tra khoảng trống kiểm soát, đánh giá rủi ro còn lại và đặt điều kiện phê duyệt rõ ràng. Kết quả phải được liên kết với kiểm thử, kế hoạch triển khai, quay lui và xác minh sau thay đổi. Khi được thực hiện xuyên suốt vòng đời thay đổi, hoạt động này giúp giảm rủi ro phát sinh, duy trì hiệu lực kiểm soát và cung cấp bằng chứng cho quyết định quản trị.
