# Quản trị cloud risk

## Giới thiệu tình huống

Công ty giả định **Sao Mai Digital** cung cấp nền tảng thương mại điện tử và dịch vụ quản lý đơn hàng cho khách hàng doanh nghiệp. Hệ thống trước đây chạy trên hạ tầng tại trung tâm dữ liệu thuê ngoài. Công ty quyết định chuyển cổng khách hàng, API, dịch vụ xử lý đơn hàng và kho dữ liệu phân tích sang nền tảng đám mây để tăng khả năng mở rộng, rút ngắn thời gian triển khai và cải thiện khả năng phục hồi.

Chương trình chuyển đổi có sự tham gia của nhiều nhóm: công nghệ, vận hành, an toàn thông tin, quản trị rủi ro, pháp chế, mua sắm, chăm sóc khách hàng và nhà cung cấp dịch vụ đám mây. Một số thành phần được quản lý trực tiếp bởi Sao Mai; một số thành phần do nhà cung cấp vận hành; một số chức năng được tích hợp từ nhà cung cấp danh tính, cổng thanh toán và dịch vụ giám sát an ninh.

Sau giai đoạn đầu, nền tảng hoạt động ổn định và đạt mục tiêu triển khai. Tuy nhiên, rà soát GRC phát hiện một số vấn đề: trách nhiệm giữa khách hàng và nhà cung cấp chưa được chuyển thành ma trận kiểm soát đủ rõ; một số tài khoản quản trị chưa hoàn tất rà soát; bằng chứng khôi phục chưa bao phủ toàn bộ dịch vụ; hợp đồng chưa làm rõ thời gian thông báo một số loại sự cố; và chưa có quy trình đánh giá tác động khi nhà cung cấp thay đổi nhà thầu phụ hoặc địa điểm xử lý.

Ban điều hành yêu cầu xây dựng một chương trình quản trị cloud risk có thể giải trình, trong đó mỗi rủi ro gắn với tài sản, kịch bản, owner, kiểm soát, quyết định xử lý, rủi ro còn lại và bằng chứng. Bài học này sử dụng tình huống giả định để minh họa cách kết nối các thành phần của quản trị rủi ro an toàn thông tin thành một chương trình thực tế.

> **Lưu ý về dữ liệu tình huống:** Tên tổ chức, số liệu, mức rủi ro, mục tiêu dịch vụ và điều kiện hợp đồng trong bài đều là giả định phục vụ học tập. Chúng không mô tả một doanh nghiệp hoặc nhà cung cấp thực tế, cũng không phải kết luận pháp lý hay ngưỡng chuẩn áp dụng cho mọi tổ chức.

## 1. Bối cảnh kinh doanh và mục tiêu chuyển đổi

### 1.1. Hoạt động của tổ chức

Sao Mai Digital vận hành một nền tảng cho phép khách hàng tạo đơn hàng, theo dõi trạng thái giao dịch, quản lý người dùng và nhận báo cáo. Dịch vụ được cung cấp liên tục cho nhiều doanh nghiệp. Nền tảng lưu thông tin tài khoản, thông tin liên hệ, dữ liệu đơn hàng, lịch sử thao tác và dữ liệu vận hành. Thanh toán được xử lý bởi một đối tác chuyên trách; Sao Mai nhận trạng thái giao dịch và mã tham chiếu cần thiết cho quy trình nghiệp vụ.

Các mục tiêu kinh doanh của chương trình cloud gồm:

- Mở rộng năng lực khi lưu lượng tăng theo mùa hoặc theo chiến dịch.
- Giảm thời gian cung cấp môi trường mới và triển khai phiên bản.
- Tăng khả năng phục hồi khi một thành phần hoặc vùng dịch vụ gặp sự cố.
- Chuẩn hóa giám sát, quản lý cấu hình và quản lý truy cập.
- Duy trì khả năng truy xuất dữ liệu và hỗ trợ khách hàng trong suốt vòng đời dịch vụ.
- Kiểm soát chi phí theo mức sử dụng và tránh phụ thuộc không được quản lý.

### 1.2. Phạm vi chuyển đổi

Chương trình chuyển đổi đưa các thành phần sau lên cloud:

| Thành phần | Vai trò | Dữ liệu hoặc quyền liên quan | Mức trọng yếu giả định |
|---|---|---|---|
| Cổng khách hàng | Giao diện người dùng và quản lý tài khoản | Thông tin tài khoản, hồ sơ và trạng thái đơn hàng | Cao |
| API gateway | Tiếp nhận và định tuyến yêu cầu | Token, metadata giao dịch và dữ liệu yêu cầu | Cao |
| Dịch vụ xử lý đơn hàng | Xử lý nghiệp vụ và cập nhật trạng thái | Đơn hàng, khách hàng, lịch sử giao dịch | Trọng yếu |
| Cơ sở dữ liệu quản lý | Lưu dữ liệu nghiệp vụ chính | Dữ liệu khách hàng và đơn hàng | Trọng yếu |
| Object storage | Lưu tệp đính kèm, báo cáo và bản xuất | Tệp nghiệp vụ và dữ liệu xuất | Cao |
| Hệ thống phân tích | Tạo báo cáo và phân tích xu hướng | Dữ liệu đã chuẩn hóa hoặc giảm định danh theo mục đích | Trung bình đến cao |
| IAM và dịch vụ danh tính | Quản lý người dùng và quyền quản trị | Danh tính, nhóm quyền, thông tin xác thực | Trọng yếu |
| KMS và quản lý bí mật | Bảo vệ khóa và bí mật ứng dụng | Khóa mã hóa, token và secrets | Trọng yếu |
| Logging và SIEM | Thu thập, tương quan và cảnh báo | Nhật ký truy cập, vận hành và bảo mật | Cao |
| Backup và recovery | Sao lưu và khôi phục dịch vụ | Bản sao dữ liệu và cấu hình | Trọng yếu |

### 1.3. Phạm vi và ranh giới

Đánh giá cloud risk tập trung vào môi trường sản xuất, các thành phần hỗ trợ trực tiếp và những nhà cung cấp có quyền truy cập hoặc xử lý dữ liệu trong phạm vi dịch vụ. Môi trường thử nghiệm được đưa vào khi có dữ liệu thật, kết nối đến sản xuất hoặc quyền có thể ảnh hưởng đến môi trường sản xuất.

Phạm vi cũng bao gồm quy trình cấp quyền, thay đổi, triển khai, sao lưu, ứng phó sự cố, quản lý nhà cung cấp, theo dõi chi phí và kết thúc dịch vụ. Những hoạt động không thuộc chương trình cloud vẫn cần được ghi nhận là phụ thuộc hoặc ranh giới đánh giá để tránh kết luận bao phủ quá rộng.

## 2. Xác định bối cảnh, bên liên quan và khẩu vị rủi ro

### 2.1. Bên liên quan

| Bên liên quan | Mối quan tâm chính | Thông tin cần cung cấp |
|---|---|---|
| Ban điều hành | Liên tục dịch vụ, trách nhiệm và mức rủi ro tổng thể | Rủi ro trọng yếu, xu hướng, quyết định và nguồn lực |
| Chủ sở hữu dịch vụ | Chất lượng dịch vụ, trải nghiệm khách hàng và chi phí | SLA, sự cố, thay đổi và kế hoạch phục hồi |
| Chủ sở hữu dữ liệu | Phân loại, mục đích sử dụng, truy cập và lưu giữ | Luồng dữ liệu, quyền, vị trí và bằng chứng bảo vệ |
| An toàn thông tin | Kiểm soát kỹ thuật, giám sát và ứng phó | Kiến trúc, cấu hình, log, lỗ hổng và sự cố |
| Quản trị rủi ro/GRC | Khẩu vị, phương pháp đánh giá và theo dõi | Risk register, ngoại lệ, treatment và báo cáo |
| Pháp chế/tuân thủ/quyền riêng tư | Nghĩa vụ và điều kiện hợp đồng | Nguồn yêu cầu, phạm vi áp dụng và lịch sử quyết định |
| Mua sắm/quản lý nhà cung cấp | Điều khoản, năng lực và hiệu quả nhà cung cấp | SLA, báo cáo assurance, thay đổi và khắc phục |
| Vận hành và phát triển | Khả năng triển khai, thay đổi và khôi phục | Runbook, cấu hình, pipeline và kết quả kiểm thử |
| Khách hàng | Bảo vệ dữ liệu, tính sẵn sàng và minh bạch | Cam kết dịch vụ, thông báo sự cố và bằng chứng phù hợp |
| Nhà cung cấp cloud | Vận hành hạ tầng và dịch vụ được giao | Phạm vi trách nhiệm, báo cáo, thông báo và hỗ trợ |

### 2.2. Khẩu vị rủi ro minh họa

Ban điều hành thống nhất một số nguyên tắc khẩu vị rủi ro cho dịch vụ:

- Không chấp nhận truy cập trái phép có chủ đích vào dữ liệu khách hàng khi tổ chức có thể triển khai kiểm soát hợp lý để ngăn ngừa hoặc phát hiện.
- Không chấp nhận việc sử dụng tài khoản quản trị chung không truy vết được trong môi trường sản xuất.
- Chỉ chấp nhận gián đoạn dịch vụ trong giới hạn đã được phê duyệt cho từng quy trình.
- Chỉ chấp nhận rủi ro còn lại khi có owner, căn cứ, thời hạn và cấp phê duyệt phù hợp.
- Không dùng quyết định nội bộ để miễn một nghĩa vụ pháp lý hoặc hợp đồng không cho phép miễn.
- Chấp nhận một mức rủi ro vận hành có kiểm soát khi thử nghiệm thay đổi, nếu phạm vi, dữ liệu, thời gian và khả năng quay lui được giới hạn.

Các nguyên tắc này cần được cụ thể hóa thành ngưỡng và quyền quyết định trong chính sách của tổ chức. Chúng không phải một thang điểm chung cho mọi doanh nghiệp.

### 2.3. Mục tiêu phục hồi và dịch vụ

Đối với hệ thống xử lý đơn hàng, tình huống giả định đặt mục tiêu khôi phục dịch vụ trong vòng bốn giờ và giới hạn mất dữ liệu tối đa mười lăm phút đối với dữ liệu giao dịch trọng yếu. Mục tiêu sẵn sàng dịch vụ được quản lý qua SLA riêng. Các mục tiêu này phải được xác nhận bởi business owner, liên kết với phân tích tác động kinh doanh và được kiểm chứng bằng diễn tập; không thể chỉ dựa vào cấu hình dịch vụ của nhà cung cấp.

## 3. Kiến trúc cloud và mô hình trách nhiệm chung

### 3.1. Mô hình dịch vụ

Trong tình huống, Sao Mai sử dụng kết hợp các năng lực cloud:

- Dịch vụ hạ tầng để triển khai một số thành phần cần quyền kiểm soát hệ điều hành và mạng.
- Dịch vụ nền tảng được quản lý cho cơ sở dữ liệu, hàng đợi và một số thành phần ứng dụng.
- Dịch vụ lưu trữ đối tượng, sao lưu, quản lý khóa và giám sát.
- Dịch vụ phần mềm bên ngoài cho danh tính, thanh toán và hỗ trợ một số hoạt động vận hành.

Mỗi mô hình dịch vụ có ranh giới trách nhiệm khác nhau. Khi dùng dịch vụ được quản lý, nhà cung cấp có thể chịu trách nhiệm vận hành nền tảng bên dưới, nhưng Sao Mai vẫn phải cấu hình đúng quyền, dữ liệu, kết nối, phân loại, giám sát và cách sử dụng dịch vụ.

### 3.2. Luồng dữ liệu chính

```mermaid
flowchart LR
    U[Khách hàng] --> W[Cổng khách hàng]
    W --> A[API gateway]
    A --> O[Dịch vụ xử lý đơn hàng]
    O --> D[(Cơ sở dữ liệu quản lý)]
    O --> P[Đối tác thanh toán]
    O --> S[Object storage]
    I[Nhà cung cấp danh tính] --> W
    I --> A
    K[KMS và secrets] --> O
    D --> B[Backup và recovery]
    S --> B
    W --> L[Logging và SIEM]
    A --> L
    O --> L
    D --> L
```

Sơ đồ là mô hình khái quát. Khi triển khai thực tế, cần bổ sung luồng quản trị, luồng hỗ trợ từ nhà cung cấp, mạng riêng, vùng dự phòng, hệ thống phát triển, pipeline triển khai và các kết nối liên tổ chức.

### 3.3. Shared responsibility model

Mô hình trách nhiệm chung mô tả phần việc của nhà cung cấp cloud và phần việc của khách hàng. Ranh giới cụ thể phụ thuộc loại dịch vụ và điều khoản hợp đồng.

| Lĩnh vực | Nhà cung cấp cloud thường chịu trách nhiệm | Sao Mai thường chịu trách nhiệm |
|---|---|---|
| Bảo vệ trung tâm dữ liệu | Cơ sở vật lý, kiểm soát ra vào và hạ tầng vật lý | Xác minh phạm vi báo cáo và điều kiện dịch vụ |
| Hạ tầng nền | Phần cứng, lớp ảo hóa và dịch vụ nền theo mô hình cung cấp | Chọn dịch vụ, cấu hình và sử dụng đúng cách |
| Hệ điều hành | Tùy IaaS/PaaS; có thể chỉ chịu trách nhiệm nền tảng | Vá lỗi và cấu hình khi phần này thuộc trách nhiệm khách hàng |
| Danh tính và quyền | Cung cấp cơ chế IAM và bảo vệ nền tảng | Quản lý người dùng, vai trò, MFA, quyền tối thiểu và rà soát |
| Dữ liệu | Bảo vệ hạ tầng lưu trữ theo dịch vụ | Phân loại, mục đích, quyền truy cập, mã hóa, lưu giữ và xóa |
| Mạng và cấu hình | Cung cấp năng lực mạng và kiểm soát nền | Thiết kế phân đoạn, luật truy cập và cấu hình kết nối |
| Logging | Cung cấp dịch vụ log theo hợp đồng | Bật nguồn log, chọn phạm vi, lưu giữ, cảnh báo và xử lý |
| Sao lưu | Cung cấp chức năng hoặc dịch vụ backup theo lựa chọn | Thiết kế chính sách, kiểm tra tính đầy đủ và thử khôi phục |
| Ứng phó sự cố | Điều tra phần hạ tầng thuộc phạm vi nhà cung cấp và thông báo theo điều khoản | Phân loại tác động đến tổ chức, khách hàng và thực hiện ứng phó nội bộ |
| Nhà thầu phụ | Quản lý chuỗi cung ứng của nhà cung cấp theo cam kết | Đánh giá thay đổi, dữ liệu, phụ thuộc và quyền kiểm tra |

### 3.4. Rủi ro khi hiểu sai trách nhiệm

Nếu nhóm vận hành cho rằng nhà cung cấp cloud tự động bật mọi kiểm soát bảo mật, các cấu hình của khách hàng có thể bị bỏ trống. Ngược lại, nếu tổ chức giả định phải tự quản lý những thành phần đã thuộc trách nhiệm của nhà cung cấp, có thể phát sinh nỗ lực trùng lặp nhưng vẫn không xác minh đúng bằng chứng. Ma trận trách nhiệm cần ghi rõ theo từng dịch vụ, không chỉ dùng một sơ đồ chung cho toàn bộ cloud.

## 4. Nhận diện tài sản, dữ liệu và phụ thuộc

### 4.1. Danh mục tài sản

Nhóm GRC phối hợp với kiến trúc và vận hành xây dựng danh mục tài sản. Mỗi tài sản có mã định danh, owner, môi trường, mức trọng yếu, dữ liệu xử lý, phụ thuộc và nhà cung cấp liên quan.

| Asset ID | Tài sản | Owner | Dữ liệu/chức năng | Phụ thuộc chính |
|---|---|---|---|---|
| AST-101 | Cổng khách hàng | Product owner | Hồ sơ tài khoản và đơn hàng | IAM, API gateway, database |
| AST-102 | API gateway | Platform owner | Token và định tuyến yêu cầu | IAM, network, logging |
| AST-103 | Order service | Application owner | Xử lý đơn hàng | Database, queue, KMS |
| AST-104 | Order database | Data owner | Dữ liệu nghiệp vụ chính | KMS, backup, network |
| AST-105 | Object storage | Data owner | Tệp đính kèm và báo cáo | IAM, KMS, backup |
| AST-106 | IAM | Identity owner | Danh tính và quyền | Identity provider, logging |
| AST-107 | KMS | Security owner | Khóa mã hóa | IAM, secrets, recovery process |
| AST-108 | SIEM/log platform | Security operations owner | Nhật ký và cảnh báo | Log sources, network, storage |
| AST-109 | Backup service | Infrastructure owner | Bản sao dữ liệu và cấu hình | Database, object storage, KMS |

### 4.2. Phân loại dữ liệu

Tổ chức xác định các nhóm dữ liệu trong phạm vi:

- Dữ liệu tài khoản và thông tin liên hệ khách hàng.
- Dữ liệu đơn hàng và trạng thái giao dịch.
- Mã tham chiếu từ đối tác thanh toán.
- Tệp đính kèm và báo cáo do khách hàng tải lên.
- Nhật ký truy cập, nhật ký ứng dụng và sự kiện bảo mật.
- Bí mật ứng dụng, token, khóa và thông tin cấu hình nhạy cảm.

Mỗi nhóm cần owner, mục đích xử lý, mức phân loại, vị trí lưu, thời hạn lưu, quyền truy cập và điều kiện chia sẻ. Dữ liệu thanh toán nhạy cảm được giả định do đối tác thanh toán xử lý; Sao Mai cần xác minh luồng thực tế để bảo đảm hệ thống của mình không lưu hoặc nhận dữ liệu vượt phạm vi dự kiến.

### 4.3. Xác định phụ thuộc

Một dịch vụ có thể phụ thuộc vào IAM, DNS, KMS, mạng, logging, nhà cung cấp thanh toán và đội hỗ trợ. Nếu một phụ thuộc dùng chung bị gián đoạn, nhiều chức năng có thể cùng bị ảnh hưởng. Danh mục phụ thuộc giúp xác định điểm lỗi chung, thứ tự phục hồi và rủi ro tập trung.

### 4.4. Xác minh tính đầy đủ

Danh mục cần được đối chiếu với cloud account/subscription, CMDB, repository triển khai, hệ thống IAM, hợp đồng, sơ đồ mạng và danh sách nhà cung cấp. Không nên coi một bảng tính do một nhóm tự duy trì là nguồn đầy đủ nếu chưa đối chiếu các nguồn khác.

## 5. Nhận diện kịch bản rủi ro cloud

Nhóm đánh giá không chỉ liệt kê lỗ hổng kỹ thuật mà xây dựng kịch bản mô tả nguyên nhân, sự kiện và hậu quả. Kịch bản cần gắn với tài sản, dữ liệu, dịch vụ và mục tiêu kinh doanh.

### 5.1. Kịch bản truy cập trái phép

Do tài khoản quản trị có quyền rộng và một số phiên truy cập chưa được bảo vệ bằng MFA, thông tin xác thực bị lộ có thể bị sử dụng để truy cập môi trường sản xuất, thay đổi cấu hình hoặc đọc dữ liệu khách hàng.

### 5.2. Kịch bản cấu hình lưu trữ sai

Do cấu hình quyền truy cập của object storage không được kiểm tra đầy đủ khi triển khai, dữ liệu hoặc tệp đính kèm có thể bị truy cập vượt phạm vi dự kiến, dẫn đến tiết lộ thông tin và nghĩa vụ xử lý hậu quả.

### 5.3. Kịch bản mất dữ liệu hoặc khôi phục không đạt

Do backup được cấu hình nhưng chưa kiểm thử phục hồi toàn bộ dịch vụ, một sự cố xóa nhầm, hỏng dữ liệu hoặc gián đoạn có thể khiến tổ chức không khôi phục được trong mục tiêu đã phê duyệt.

### 5.4. Kịch bản lỗ hổng ở thành phần dùng chung

Do một thành phần nền tảng hoặc thư viện dùng chung có lỗ hổng nghiêm trọng và việc đánh giá ảnh hưởng không đầy đủ, nhiều dịch vụ có thể bị ảnh hưởng trước khi tổ chức triển khai biện pháp giảm thiểu.

### 5.5. Kịch bản thiếu khả năng phát hiện

Do nguồn log không được bật đồng nhất, thời gian lưu không đủ hoặc cảnh báo không có owner, hoạt động bất thường có thể không được phát hiện kịp thời; thời gian điều tra và khôi phục kéo dài.

### 5.6. Kịch bản rủi ro nhà cung cấp

Do nhà cung cấp thay đổi nhà thầu phụ hoặc địa điểm xử lý mà thông tin không được chuyển đến Sao Mai đúng lúc, dữ liệu có thể được xử lý trong điều kiện khác với đánh giá và hợp đồng ban đầu.

### 5.7. Kịch bản gián đoạn dịch vụ cloud

Do sự cố ở vùng dịch vụ, lỗi cấu hình hoặc phụ thuộc định danh dùng chung, nền tảng có thể không phục vụ được khách hàng trong thời gian dài hơn mục tiêu phục hồi.

### 5.8. Kịch bản mất kiểm soát chi phí

Do tài nguyên được cấp phát không có owner, giới hạn hoặc cảnh báo, mức sử dụng cloud tăng nhanh làm chi phí vượt ngân sách và có thể ảnh hưởng khả năng duy trì dịch vụ.

## 6. Đánh giá rủi ro và ưu tiên xử lý

### 6.1. Phương pháp đánh giá định tính

Sao Mai sử dụng thang minh họa 1–5 cho khả năng và tác động. Điểm rủi ro = Khả năng × Tác động. Tổ chức định nghĩa các dải điểm và tiêu chí cụ thể trong phương pháp nội bộ; bảng dưới chỉ minh họa cách ghi nhận.

| Điểm | Khả năng xảy ra | Tác động |
|---|---|---|
| 1 | Hiếm, cần nhiều điều kiện đặc biệt | Không đáng kể, ảnh hưởng cục bộ |
| 2 | Ít khả năng, có kiểm soát giảm thiểu | Nhỏ, phục hồi trong hoạt động thường lệ |
| 3 | Có thể xảy ra trong điều kiện vận hành bình thường | Đáng kể, ảnh hưởng khách hàng hoặc quy trình quan trọng |
| 4 | Có khả năng xảy ra hoặc đã có dấu hiệu | Lớn, gián đoạn đáng kể hoặc ảnh hưởng dữ liệu quan trọng |
| 5 | Đã xảy ra thường xuyên hoặc dễ bị kích hoạt | Rất lớn, ảnh hưởng diện rộng hoặc mục tiêu trọng yếu |

### 6.2. Risk register minh họa

| Risk ID | Kịch bản | Tài sản | Khả năng | Tác động | Điểm vốn có | Ưu tiên |
|---|---|---|---:|---:|---:|---|
| CR-01 | Tài khoản quản trị bị chiếm dụng | IAM, production | 3 | 5 | 15 | Cao |
| CR-02 | Quyền object storage cấu hình sai | Object storage | 3 | 5 | 15 | Cao |
| CR-03 | Không khôi phục được dữ liệu trong mục tiêu | Database, backup | 3 | 4 | 12 | Cao |
| CR-04 | Lỗ hổng thành phần dùng chung không được xử lý kịp | API, runtime, platform | 3 | 4 | 12 | Cao |
| CR-05 | Log thiếu làm chậm phát hiện và điều tra | SIEM, ứng dụng | 3 | 4 | 12 | Cao |
| CR-06 | Thay đổi nhà thầu phụ làm thay đổi rủi ro dữ liệu | Dịch vụ nhà cung cấp | 2 | 4 | 8 | Trung bình-cao |
| CR-07 | Sự cố cloud làm gián đoạn dịch vụ vượt mục tiêu | Nền tảng tổng thể | 2 | 5 | 10 | Cao |
| CR-08 | Chi phí cloud tăng ngoài dự kiến | Tài nguyên cloud | 3 | 3 | 9 | Trung bình |

Điểm số giúp so sánh và ưu tiên, nhưng không thay thế phán đoán. Một nghĩa vụ bắt buộc, một rủi ro có tác động rất lớn hoặc một điều kiện khẩu vị không thể chấp nhận có thể cần xử lý ngay cả khi phép nhân tạo ra điểm không cao.

### 6.3. Phân biệt rủi ro vốn có và rủi ro còn lại

Rủi ro vốn có được đánh giá trước khi tính đến các kiểm soát liên quan. Rủi ro còn lại phản ánh tình trạng sau khi xem xét các kiểm soát đang hoạt động và có bằng chứng. Kiểm soát mới chỉ nằm trong kế hoạch không được tính như đã giảm rủi ro. Tổ chức cũng cần ghi riêng rủi ro dự kiến sau khi hoàn thành các hành động.

### 6.4. Phân tích định lượng hỗ trợ quyết định

Với rủi ro trọng yếu, nhóm có thể ước lượng khoảng tổn thất để so sánh chi phí kiểm soát. Ví dụ giả định, một kịch bản gián đoạn hoặc tiết lộ dữ liệu có thể gây tổn thất từ 1 đến 3 tỷ đồng cho mỗi sự kiện; tần suất dự kiến từ 0,2 đến 0,4 sự kiện mỗi năm. Khoảng tổn thất kỳ vọng năm khi đó vào khoảng 200 triệu đến 1,2 tỷ đồng.

Đây chỉ là ước lượng minh họa có độ bất định lớn. Khi dùng thực tế, cần nêu nguồn dữ liệu, cách tính, giả định về tần suất, chi phí trực tiếp/gián tiếp và tránh cộng trùng các thành phần tổn thất. Phân tích định lượng hỗ trợ quyết định đầu tư, không tạo ra độ chính xác giả.

## 7. Lựa chọn phương án xử lý rủi ro

Với mỗi kịch bản, risk owner xem xét bốn hướng xử lý: giảm thiểu, tránh, chuyển giao hoặc chấp nhận. Chuyển giao qua hợp đồng hoặc bảo hiểm không loại bỏ hoàn toàn trách nhiệm và rủi ro vận hành.

### 7.1. CR-01 – Truy cập quản trị

**Phương án:** bắt buộc MFA cho truy cập quản trị, dùng danh tính riêng, áp dụng quyền tối thiểu, cấp quyền theo thời hạn, quản lý tài khoản khẩn cấp, ghi log phiên và rà soát quyền định kỳ.

**Owner:** Identity owner và platform owner.

**Bằng chứng:** chính sách IAM, danh sách role, cấu hình MFA, ticket phê duyệt, log truy cập, kết quả rà soát và bằng chứng thu hồi.

**Điều kiện hoàn tất:** không còn tài khoản quản trị dùng chung không có ngoại lệ hợp lệ; các đường truy cập quản trị trong phạm vi đều được xác minh.

### 7.2. CR-02 – Cấu hình object storage

**Phương án:** dùng cấu hình mặc định hạn chế truy cập công khai, phân tách bucket theo mục đích, rà soát policy, mã hóa, kiểm tra cấu hình tự động và giám sát thay đổi quyền.

**Owner:** Cloud security owner và data owner.

**Bằng chứng:** baseline cấu hình, kết quả kiểm tra posture, policy, log thay đổi và mẫu kiểm tra quyền.

**Điều kiện hoàn tất:** mọi bucket trong phạm vi có owner, phân loại, quyền được rà soát và cảnh báo khi cấu hình lệch baseline.

### 7.3. CR-03 – Sao lưu và khôi phục

**Phương án:** xác định RTO/RPO theo dịch vụ, phân loại dữ liệu, bảo vệ bản sao, tách quyền xóa, kiểm thử khôi phục định kỳ và thực hiện diễn tập phục hồi toàn bộ luồng nghiệp vụ.

**Owner:** Infrastructure owner và business continuity owner.

**Bằng chứng:** lịch backup, log, chính sách lưu giữ, kết quả kiểm thử, biên bản diễn tập và thời gian thực tế.

**Điều kiện hoàn tất:** kiểm thử chứng minh dịch vụ khôi phục trong mục tiêu đã phê duyệt và dữ liệu nhất quán.

### 7.4. CR-04 – Lỗ hổng thành phần dùng chung

**Phương án:** duy trì inventory thành phần, theo dõi cảnh báo, phân loại theo mức độ và khả năng khai thác, đặt thời hạn xử lý, kiểm thử bản vá và có biện pháp tạm thời khi chưa thể vá.

**Owner:** Application security owner và platform owner.

**Bằng chứng:** inventory, kết quả quét, ticket xử lý, phê duyệt thay đổi và kết quả xác minh sau vá.

**Điều kiện hoàn tất:** thành phần trong phạm vi có owner, lỗ hổng được xử lý theo SLA và ngoại lệ có thời hạn cùng kiểm soát bù đắp.

### 7.5. CR-05 – Thiếu khả năng phát hiện

**Phương án:** xác định nguồn log bắt buộc, đồng bộ thời gian, bảo vệ tính toàn vẹn, lưu giữ phù hợp, tạo use case cảnh báo và diễn tập quy trình điều tra.

**Owner:** Security operations owner.

**Bằng chứng:** log source inventory, cấu hình, dashboard, cảnh báo, ticket điều tra và kết quả kiểm thử.

**Điều kiện hoàn tất:** nguồn trọng yếu được kết nối, cảnh báo có owner và sự kiện thử nghiệm được phát hiện theo mục tiêu.

### 7.6. CR-06 – Nhà thầu phụ và thay đổi xử lý dữ liệu

**Phương án:** cập nhật danh mục nhà thầu phụ, điều khoản thông báo thay đổi, thẩm định trước khi chấp thuận, yêu cầu chuyển tiếp nghĩa vụ và quyền kiểm tra phù hợp.

**Owner:** Vendor manager, legal và privacy owner.

**Bằng chứng:** hợp đồng, danh sách nhà thầu phụ, đánh giá tác động, thông báo thay đổi và báo cáo assurance.

**Điều kiện hoàn tất:** thay đổi có thể truy xuất, được đánh giá trước khi áp dụng khi hợp đồng yêu cầu và có quyết định đúng thẩm quyền.

### 7.7. CR-07 – Gián đoạn cloud

**Phương án:** thiết kế dự phòng theo mục tiêu dịch vụ, xác định phụ thuộc chung, diễn tập chuyển vùng hoặc khôi phục, duy trì phương án giao tiếp khách hàng và kế hoạch chuyển đổi.

**Owner:** Service owner và business continuity owner.

**Bằng chứng:** BIA, kiến trúc dự phòng, runbook, kết quả diễn tập, SLA và báo cáo sự cố.

**Điều kiện hoàn tất:** phương án đã được kiểm thử trong phạm vi phù hợp và các phụ thuộc quan trọng có người chịu trách nhiệm.

### 7.8. CR-08 – Chi phí cloud

**Phương án:** gắn owner và nhãn cho tài nguyên, đặt ngân sách và cảnh báo, rà soát bất thường, kiểm tra tài nguyên không sử dụng và phê duyệt thay đổi có tác động lớn.

**Owner:** FinOps lead và service owner.

**Bằng chứng:** báo cáo chi phí, phân bổ theo dịch vụ, cảnh báo, quyết định ngân sách và kết quả tối ưu.

**Điều kiện hoàn tất:** tài nguyên trọng yếu có owner và ngưỡng giám sát, ngoại lệ chi phí được phê duyệt.

## 8. Thiết kế kiểm soát và mô hình vận hành

### 8.1. Nhóm kiểm soát phòng ngừa

- Danh tính riêng cho người dùng và tài khoản quản trị.
- MFA và quyền tối thiểu.
- Phân tách môi trường và mạng theo chức năng.
- Baseline cấu hình bảo mật cho dịch vụ cloud.
- Quản lý secrets và khóa qua dịch vụ được phê duyệt.
- Quy trình thay đổi có đánh giá rủi ro, kiểm thử và phê duyệt.
- Kiểm tra mã nguồn, dependency và cấu hình trong pipeline triển khai.
- Phân loại dữ liệu và phê duyệt luồng chia sẻ.

### 8.2. Nhóm kiểm soát phát hiện

- Thu thập log từ IAM, API, database, storage và control plane.
- Cảnh báo thay đổi quyền, cấu hình công khai hoặc hoạt động quản trị bất thường.
- Quét lỗ hổng và kiểm tra posture theo lịch.
- Đối chiếu tài khoản và tài sản với nguồn chuẩn.
- Theo dõi SLA, KRI, phát hiện assurance và sự cố nhà cung cấp.
- Rà soát hành động khắc phục quá hạn.

### 8.3. Nhóm kiểm soát khắc phục và phục hồi

- Quy trình ứng phó sự cố và phân loại tác động.
- Thu hồi quyền hoặc bí mật bị nghi ngờ lộ.
- Khôi phục dữ liệu và dịch vụ từ bản sao đã xác minh.
- Quay lui thay đổi và cô lập thành phần bị ảnh hưởng.
- Kế hoạch truyền thông với khách hàng và bên liên quan.
- Phân tích nguyên nhân gốc và theo dõi hành động phòng ngừa.

### 8.4. Kiểm soát quản trị

Các kiểm soát kỹ thuật cần được hỗ trợ bởi chính sách, phân công trách nhiệm, đào tạo, quản lý ngoại lệ, rà soát nhà cung cấp, assurance độc lập và báo cáo lãnh đạo. Nếu thiếu owner hoặc quyền quyết định, công cụ có thể tạo nhiều cảnh báo nhưng không ai chịu trách nhiệm xử lý.

## 9. Quản trị nhà cung cấp cloud

### 9.1. Phân tầng nhà cung cấp

Nhà cung cấp cloud được xếp mức trọng yếu cao do hỗ trợ nhiều dịch vụ, lưu trữ dữ liệu và có ảnh hưởng lớn đến khả năng vận hành. Các nhà cung cấp danh tính, thanh toán, giám sát và nhà thầu phụ cũng được phân tầng theo dữ liệu, quyền truy cập, khả năng thay thế và mức độ phụ thuộc.

### 9.2. Nội dung hợp đồng cần quản lý

- Phạm vi dịch vụ, trách nhiệm và ranh giới shared responsibility.
- SLA, thời gian thông báo sự cố và kênh liên lạc.
- Quyền kiểm toán hoặc nhận báo cáo assurance phù hợp.
- Bảo vệ dữ liệu, địa điểm xử lý và quản lý nhà thầu phụ.
- Quyền truy cập hỗ trợ, ghi log và bảo toàn bằng chứng.
- Sao lưu, khôi phục, liên tục kinh doanh và hỗ trợ sự cố.
- Thông báo thay đổi dịch vụ hoặc điều kiện ảnh hưởng trọng yếu.
- Trả dữ liệu, xóa dữ liệu, hỗ trợ chuyển đổi và chấm dứt.

Các điều khoản phải được pháp chế xác nhận theo hợp đồng thực tế. Danh sách trên là nội dung quản trị cần xem xét, không phải mẫu điều khoản pháp lý dùng nguyên văn.

### 9.3. Monitoring định kỳ

| Nội dung | Tần suất giả định | Owner nội bộ | Bằng chứng |
|---|---|---|---|
| SLA và sẵn sàng dịch vụ | Hằng tháng | Service owner | Báo cáo SLA, sự cố và thời gian gián đoạn |
| Lỗ hổng và phát hiện trọng yếu | Hằng tháng hoặc theo sự kiện | Security owner | Báo cáo lỗ hổng và kế hoạch khắc phục |
| Báo cáo assurance/chứng nhận | Hằng năm hoặc khi có thay đổi | GRC/vendor manager | Báo cáo, phạm vi và ngoại lệ |
| Nhà thầu phụ/địa điểm | Theo thông báo và rà soát định kỳ | Vendor manager/legal | Danh sách và đánh giá thay đổi |
| Khôi phục và liên tục | Theo kế hoạch kiểm thử | Business continuity owner | Kết quả diễn tập và hành động |
| Hành động khắc phục | Hằng tháng | Risk owner | Action tracker và bằng chứng xác minh |

Tần suất cần được điều chỉnh theo hợp đồng, mức rủi ro và thay đổi. Sự cố nghiêm trọng hoặc thay đổi trọng yếu cần kích hoạt rà soát ngoài lịch.

### 9.4. Đánh giá báo cáo assurance

Khi nhận báo cáo của nhà cung cấp, Sao Mai kiểm tra pháp nhân và dịch vụ được bao phủ, thời kỳ, địa điểm, ngoại lệ, phát hiện, complementary user entity controls và các thay đổi sau kỳ báo cáo. Nếu báo cáo không bao phủ dịch vụ đang dùng hoặc quá cũ, cần yêu cầu bằng chứng bổ sung hoặc đánh giá khác phù hợp.

## 10. Quản lý ngoại lệ và workflow GRC

### 10.1. Trường hợp cần ngoại lệ

Một số thành phần cũ chưa thể áp dụng MFA trực tiếp trong thời gian chuyển đổi. Đơn vị đề xuất ngoại lệ có thời hạn, giới hạn người dùng và yêu cầu truy cập qua gateway đã có MFA. Đây là yêu cầu ngoại lệ trước, không phải cách ghi nhận một sai lệch đã xảy ra.

### 10.2. Dữ liệu của hồ sơ ngoại lệ

Hồ sơ cần có Exception ID, Control ID, System ID, requester, risk owner, control owner, phạm vi, nguyên nhân, risk statement, đánh giá khả năng/tác động, biện pháp bù đắp, action owner, ngày hiệu lực, ngày hết hạn, approver và bằng chứng.

### 10.3. Workflow phê duyệt

1. Requester gửi hồ sơ và chọn tài sản/kiểm soát từ danh mục.
2. GRC kiểm tra tính đầy đủ và phân loại.
3. System owner và control owner xác minh phạm vi, nguyên nhân và phương án thay thế.
4. Risk owner đánh giá rủi ro còn lại.
5. Security, legal hoặc privacy rà soát theo tính chất yêu cầu.
6. Approver quyết định theo ma trận thẩm quyền.
7. Evidence verifier xác minh điều kiện trước khi chuyển Active.
8. Workflow nhắc rà soát, cảnh báo hết hạn và theo dõi khắc phục.
9. Ngoại lệ được đóng, gia hạn hợp lệ hoặc thu hồi có ghi dấu vết.

### 10.4. Nguyên tắc không tự động phê duyệt

Nền tảng GRC có thể tự động phân công, kiểm tra trường, nhắc hạn và tính điểm theo phương pháp đã phê duyệt. Nền tảng không tự quyết định chấp nhận rủi ro trọng yếu chỉ dựa vào điểm số hoặc sự im lặng của approver. Quyết định phải có người chịu trách nhiệm và căn cứ.

## 11. Kịch bản sự cố và ứng phó

### 11.1. Tình huống giả định

Hệ thống giám sát phát hiện hoạt động đăng nhập quản trị bất thường vào môi trường sản xuất. Nhóm an toàn thông tin nghi ngờ một thông tin xác thực có thể đã bị lộ. Chưa có bằng chứng xác nhận dữ liệu khách hàng bị truy cập, nhưng tài khoản có quyền thay đổi cấu hình và xem một số dữ liệu nhạy cảm.

### 11.2. Kích hoạt và phân loại

Incident manager mở hồ sơ sự cố, xác định thời điểm, tài khoản, hệ thống, phạm vi quyền và các hoạt động liên quan. Risk owner đánh giá kịch bản và tác động tiềm tàng. Legal/privacy được thông báo để xem xét nghĩa vụ liên quan nếu có dữ liệu hoặc khách hàng bị ảnh hưởng.

### 11.3. Kiểm soát tức thời

- Hạn chế hoặc thu hồi quyền của tài khoản nghi ngờ theo quy trình.
- Bảo toàn log và dữ liệu phục vụ điều tra.
- Xác minh các phiên truy cập, thay đổi cấu hình và hoạt động liên quan.
- Tăng giám sát cho nhóm tài khoản và hệ thống tương tự.
- Bảo đảm dịch vụ thiết yếu tiếp tục hoạt động an toàn.

Các hành động cần được thực hiện bởi người có thẩm quyền theo playbook và ghi lại thời điểm, lý do cùng kết quả. Không thay đổi bằng chứng hoặc xóa log trong quá trình xử lý.

### 11.4. Đánh giá phạm vi và thông báo

Nhóm điều tra xác định dữ liệu nào có thể đã bị truy cập, thời gian phơi nhiễm, mức độ ảnh hưởng và các bên liên quan. Legal/privacy xác định yêu cầu thông báo theo nguồn nghĩa vụ thực tế; không suy đoán thời hạn hoặc đối tượng thông báo khi chưa xác minh.

### 11.5. Khôi phục và phòng ngừa tái diễn

Sau khi kiểm soát tài khoản, nhóm kiểm tra tính toàn vẹn cấu hình, rà soát các quyền tương tự, xác minh bí mật và token liên quan, cập nhật quy tắc phát hiện và thực hiện đánh giá sau sự cố. Hành động được liên kết với Incident ID, Risk ID, Control ID và Exception ID nếu có.

### 11.6. Báo cáo và bài học

Báo cáo sau sự cố nêu dòng thời gian, tác động đã xác minh, giới hạn điều tra, nguyên nhân, quyết định, hành động và người chịu trách nhiệm. Ban điều hành xem xét liệu khẩu vị rủi ro, thiết kế IAM, giám sát và điều khoản nhà cung cấp có cần thay đổi.

## 12. Liên tục kinh doanh và khả năng phục hồi cloud

### 12.1. Phân tích tác động kinh doanh

Business impact analysis xác định quy trình trọng yếu, thời gian gián đoạn có thể chấp nhận, dữ liệu cần khôi phục, phụ thuộc và hậu quả nếu không phục hồi. Kết quả phải được business owner xác nhận và liên kết với mục tiêu RTO/RPO.

### 12.2. Thiết kế sao lưu

Chính sách sao lưu cần xác định dữ liệu, tần suất, thời gian lưu, mã hóa, quyền xóa, vị trí bản sao, khả năng bất biến và người chịu trách nhiệm. Bản sao lưu cần được bảo vệ khỏi cùng tài khoản hoặc cùng lỗi có thể ảnh hưởng dữ liệu chính.

### 12.3. Kiểm thử khôi phục

Kiểm thử cần bao gồm khôi phục dữ liệu, cấu hình, danh tính, khóa, mạng và các phụ thuộc ứng dụng. Chỉ kiểm tra tác vụ backup thành công không chứng minh toàn bộ dịch vụ có thể khôi phục.

### 12.4. Kịch bản gián đoạn nhà cung cấp

Tổ chức xác định cách liên lạc, thông tin trạng thái, phương án vận hành giảm chức năng, thứ tự phục hồi và điều kiện chuyển vùng hoặc chuyển nhà cung cấp. Phương án cần được kiểm thử ở mức phù hợp, có owner và kết quả được ghi nhận.

### 12.5. Bằng chứng phục hồi

Lưu kịch bản thử nghiệm, phạm vi, thời gian bắt đầu/kết thúc, dữ liệu được xác minh, lỗi, quyết định và hành động. Nếu mục tiêu không đạt, cần ghi rõ chênh lệch, đánh giá rủi ro và kế hoạch cải thiện.

## 13. Đo lường và giám sát rủi ro cloud

### 13.1. KRI minh họa

| KRI | Định nghĩa minh họa | Trigger cần xem xét |
|---|---|---|
| Tài khoản quản trị chưa MFA | Số tài khoản quản trị trong phạm vi chưa có MFA | Bất kỳ tài khoản sản xuất không có ngoại lệ hợp lệ |
| Quyền đặc quyền quá hạn | Số quyền tạm thời chưa thu hồi sau ngày hết hạn | Có quyền quá hạn hoặc owner không xác nhận |
| Cấu hình lưu trữ lệch baseline | Số bucket hoặc vùng lưu trữ không đạt baseline | Có cấu hình làm tăng khả năng truy cập ngoài dự kiến |
| Lỗ hổng nghiêm trọng quá hạn | Số lỗ hổng vượt SLA khắc phục | Có lỗ hổng có khả năng khai thác trong phạm vi trọng yếu |
| Bao phủ log | Tỷ lệ nguồn log trọng yếu được kết nối và kiểm tra | Nguồn trọng yếu mất log hoặc không có owner |
| Kiểm thử khôi phục không đạt | Số lần kiểm thử không đạt mục tiêu | RTO/RPO vượt mục tiêu đã phê duyệt |
| Hành động nhà cung cấp quá hạn | Số hành động khắc phục quá hạn theo mức trọng yếu | Phát hiện nghiêm trọng không có biện pháp tạm thời |
| Thay đổi nhà thầu phụ chưa đánh giá | Số thay đổi chưa hoàn tất đánh giá tác động | Có thay đổi trước khi hoàn tất bước cần thiết theo hợp đồng |
| Chi phí bất thường | Chênh lệch chi phí so với ngưỡng và dự báo | Tăng đột biến chưa có owner giải thích |

### 13.2. KPI và SLA

Ngoài KRI, tổ chức theo dõi tỷ lệ thay đổi thành công, thời gian xử lý ticket, tỷ lệ rà soát quyền đúng hạn, thời gian phản hồi sự cố, độ sẵn sàng và mức đáp ứng yêu cầu hỗ trợ. Cần định nghĩa công thức, mẫu số, nguồn dữ liệu, owner và chu kỳ đo.

### 13.3. Dashboard theo đối tượng

- Ban điều hành: rủi ro cao, xu hướng, quyết định quá hạn và mức độ phù hợp khẩu vị.
- Risk owner: kịch bản, kiểm soát, rủi ro còn lại, action và ngoại lệ.
- Security operations: cảnh báo, lỗ hổng, sự cố, log coverage và thời gian xử lý.
- Service owner: SLA, khả năng phục hồi, phụ thuộc và chi phí.
- Vendor manager: báo cáo nhà cung cấp, phát hiện, thay đổi và hành động mở.

### 13.4. Chất lượng dữ liệu chỉ số

Dashboard chỉ đáng tin khi dữ liệu nguồn đầy đủ và định nghĩa nhất quán. Cần kiểm tra nguồn log, phạm vi tài khoản, thời điểm cập nhật, xử lý dữ liệu thiếu và lịch sử thay đổi công thức. Không nên dùng màu xanh của dashboard thay cho đánh giá rủi ro.

## 14. Assurance và kiểm tra độc lập

### 14.1. Mục tiêu assurance

Sao Mai lập kế hoạch đánh giá độc lập để xác minh các kiểm soát cloud có được thiết kế và vận hành như kỳ vọng. Ưu tiên gồm IAM, cấu hình lưu trữ, logging, backup, quản lý thay đổi và giám sát nhà cung cấp.

### 14.2. Bằng chứng cần kiểm tra

- Kiến trúc và ma trận shared responsibility.
- Chính sách và baseline cấu hình.
- Danh sách tài khoản, quyền và log truy cập.
- Báo cáo posture, lỗ hổng và thay đổi.
- Kết quả backup, restore và diễn tập.
- Hợp đồng, báo cáo assurance và danh sách nhà thầu phụ.
- Risk register, exception register và quyết định phê duyệt.
- Incident log, biên bản rà soát và hành động khắc phục.

### 14.3. Đánh giá thiết kế và vận hành

Đánh giá thiết kế xác định kiểm soát có thể xử lý đúng kịch bản không. Đánh giá vận hành xác định kiểm soát có được thực hiện đúng, đủ phạm vi và nhất quán trong thời kỳ kiểm tra không. Ví dụ, chính sách yêu cầu rà soát quyền hằng tháng chỉ chứng minh tiêu chí; biên bản, dữ liệu quyền, quyết định giữ/thu hồi và bằng chứng thực hiện mới hỗ trợ kết luận vận hành.

### 14.4. Giới hạn kết luận

Kết luận phải nêu phạm vi, thời kỳ, mẫu, tiêu chí và giới hạn. Không suy rộng kết quả kiểm tra một tài khoản hoặc một môi trường cho toàn bộ cloud estate. Assurance cung cấp mức độ tin cậy có căn cứ, không bảo đảm không còn rủi ro.

## 15. Regulatory mapping cho dịch vụ cloud

### 15.1. Xác định nguồn và phạm vi

Legal và compliance lập inventory các nguồn có thể áp dụng dựa trên pháp nhân, thị trường, hoạt động, loại dữ liệu, hợp đồng và vai trò của Sao Mai. Nguồn cần được xác minh từ bản chính thức và theo dõi phiên bản, ngày hiệu lực cùng điều khoản chuyển tiếp.

### 15.2. Phân rã nghĩa vụ

Các chủ đề mapping có thể gồm bảo vệ dữ liệu, kiểm soát truy cập, lưu giữ hồ sơ, thông báo sự cố, quản lý nhà cung cấp, khả năng liên tục và quyền kiểm tra. Mỗi nghĩa vụ được gán Obligation ID, nguồn, điều kiện áp dụng, owner và ngày rà soát.

### 15.3. Liên kết nghĩa vụ với kiểm soát

| Nghĩa vụ minh họa | Kiểm soát liên quan | Bằng chứng |
|---|---|---|
| Hạn chế truy cập dữ liệu | IAM, MFA, quyền tối thiểu, rà soát và thu hồi | Danh sách quyền, ticket, log và biên bản rà soát |
| Bảo vệ dữ liệu khi lưu/truyền | Mã hóa, quản lý khóa và cấu hình kênh truyền | Cấu hình, key management record và kết quả kiểm tra |
| Quản lý sự cố | Phân loại, escalation, điều tra và thông báo | Incident timeline, quyết định và hồ sơ thông báo |
| Quản lý nhà cung cấp | Thẩm định, điều khoản, monitoring và đánh giá thay đổi | Due diligence, hợp đồng, báo cáo assurance và biên bản |
| Duy trì khả năng phục hồi | Backup, restore, BCP/DR và diễn tập | Kết quả kiểm thử, RTO/RPO và action tracker |

Các nghĩa vụ trên là nhóm chủ đề minh họa. Legal/compliance phải xác định điều khoản thực tế và phạm vi áp dụng trước khi kết luận tổ chức đáp ứng một yêu cầu cụ thể.

### 15.4. Quản lý khoảng trống

Khoảng trống được liên kết với Risk ID và Action ID. Trạng thái cần phân biệt chưa mapping, đã mapping nhưng chưa xác minh, triển khai một phần, có bằng chứng và đã xác minh hiệu lực. Một chính sách chung không chứng minh mọi dịch vụ cloud đã triển khai kiểm soát.

## 16. Kế hoạch triển khai và quản trị chương trình

### 16.1. Lộ trình 90 ngày minh họa

| Giai đoạn | Công việc | Kết quả cần có |
|---|---|---|
| Ngày 1–15 | Xác định phạm vi, owner, tài sản, dữ liệu, nhà cung cấp và mục tiêu dịch vụ | Scope, asset inventory, dependency map, governance roles |
| Ngày 16–30 | Xây risk register, shared responsibility matrix, khẩu vị và tiêu chí đánh giá | Risk profile, RACI, risk treatment decisions |
| Ngày 31–45 | Thiết kế baseline, IAM, logging, storage, backup và monitoring | Control design, control owners, evidence requirements |
| Ngày 46–60 | Hoàn thiện hợp đồng/monitoring nhà cung cấp, workflow ngoại lệ và regulatory mapping | Supplier plan, exception workflow, obligation map |
| Ngày 61–75 | Kiểm thử khôi phục, diễn tập sự cố, xác minh kiểm soát và xử lý khoảng trống ưu tiên | Test evidence, incident exercise report, remediation tracker |
| Ngày 76–90 | Assurance độc lập, báo cáo lãnh đạo và chốt kế hoạch cải tiến | Assurance findings, residual risk report, next-quarter plan |

Lộ trình cần điều chỉnh theo quy mô, độ phức tạp, năng lực và nghĩa vụ thực tế. Mốc 90 ngày không có nghĩa mọi rủi ro phải được đóng trong thời gian này.

### 16.2. Cơ chế quản trị

- Nhóm điều hành chương trình xem xét tiến độ, phụ thuộc và vấn đề vượt thẩm quyền.
- Risk committee xem xét rủi ro trọng yếu, ngoại lệ và rủi ro còn lại vượt ngưỡng.
- Cloud governance forum thống nhất kiến trúc, baseline và thay đổi có ảnh hưởng rộng.
- Service review theo dõi SLA, sự cố, nhà cung cấp và hành động.
- Assurance độc lập đánh giá theo kế hoạch, không vận hành thay các owner.

### 16.3. Quản lý quyết định

Mỗi quyết định trọng yếu cần có nội dung, phương án đã cân nhắc, rủi ro, người phê duyệt, điều kiện, ngày hiệu lực và ngày rà soát. Quyết định ngoài cuộc họp cần được ghi nhận vào hệ thống chính thức, không chỉ nằm trong trao đổi cá nhân.

## 17. Kết quả sau giai đoạn đầu

Sau khi triển khai các hoạt động ưu tiên, Sao Mai có thể báo cáo trạng thái giả định như sau:

| Risk ID | Kiểm soát chính đã triển khai | Rủi ro còn lại minh họa | Trạng thái |
|---|---|---:|---|
| CR-01 | MFA, danh tính riêng, quyền tạm thời và rà soát | 6 | Đang giám sát |
| CR-02 | Baseline storage, kiểm tra cấu hình và cảnh báo | 5 | Đã xác minh mẫu trọng yếu |
| CR-03 | Backup tách quyền và kiểm thử khôi phục | 6 | Cần mở rộng kiểm thử |
| CR-04 | Inventory, SLA vá lỗi và quy trình ngoại lệ | 6 | Đang xử lý một số thành phần cũ |
| CR-05 | Log coverage, use case và trực giám sát | 5 | Đang theo dõi chất lượng cảnh báo |
| CR-06 | Danh mục nhà thầu phụ và điều khoản thông báo | 4 | Cần rà soát định kỳ |
| CR-07 | Runbook phục hồi và diễn tập phụ thuộc | 6 | Cần kiểm thử tình huống diện rộng |
| CR-08 | Budget alert, tag và owner tài nguyên | 4 | Đang theo dõi xu hướng |

Điểm rủi ro còn lại chỉ là số liệu giả định theo thang nội bộ của tình huống. Việc giảm điểm phải dựa trên bằng chứng về kiểm soát đã triển khai và vận hành; không được tự giảm điểm chỉ vì action đã được tạo.

### 17.1. Những điểm chưa được coi là hoàn tất

- Kiểm thử phục hồi chưa bao phủ toàn bộ phụ thuộc liên dịch vụ.
- Một số thành phần cũ vẫn cần ngoại lệ có thời hạn.
- Cần xác minh chất lượng log ở một số nguồn mới triển khai.
- Một số điều khoản nhà cung cấp cần được rà soát khi gia hạn.
- Cần kiểm tra khả năng chuyển đổi dữ liệu và thu hồi quyền khi kết thúc dịch vụ.

### 17.2. Quyết định của ban điều hành

Ban điều hành quyết định ưu tiên nguồn lực cho kiểm thử phục hồi toàn dịch vụ, nâng cấp thành phần cũ, hoàn thiện giám sát log và tăng cường quản lý nhà thầu phụ. Các ngoại lệ còn lại được giới hạn theo phạm vi và thời hạn, có risk owner cùng cấp phê duyệt rõ ràng. Những rủi ro vượt khẩu vị phải được giảm thiểu hoặc trình quyết định theo thẩm quyền, không được giữ lại chỉ vì dự án đã chuyển sang vận hành.

## 18. Bài học quản trị từ tình huống

### 18.1. Bắt đầu từ tài sản và luồng dữ liệu

Không thể đánh giá cloud risk chỉ từ danh sách dịch vụ cloud. Cần biết dữ liệu nào được xử lý, ai sở hữu, dịch vụ phụ thuộc vào đâu và ai có quyền truy cập. Inventory và data flow là cơ sở cho việc đánh giá tác động.

### 18.2. Shared responsibility phải được cụ thể hóa

Một tuyên bố chung rằng “nhà cung cấp bảo mật cloud” không đủ. Mỗi dịch vụ cần xác định ranh giới, người cấu hình, người vận hành, người giám sát và bằng chứng. Trách nhiệm của khách hàng thay đổi theo IaaS, PaaS và SaaS.

### 18.3. Rủi ro cần được diễn đạt thành kịch bản

“Cloud không an toàn” không phải risk statement có thể quản lý. Kịch bản cần nêu nguyên nhân, sự kiện và hậu quả để lựa chọn kiểm soát và đánh giá rủi ro còn lại.

### 18.4. Kiểm soát cần có owner và bằng chứng

Một baseline hoặc chính sách chỉ là thiết kế. Cần chứng minh kiểm soát được triển khai, vận hành đúng phạm vi và có người xử lý sai lệch.

### 18.5. Nhà cung cấp cần được giám sát trong suốt vòng đời

Thẩm định ban đầu không đủ. Tổ chức cần theo dõi SLA, báo cáo assurance, sự cố, lỗ hổng, thay đổi, nhà thầu phụ, khả năng phục hồi và điều kiện kết thúc.

### 18.6. Ngoại lệ cần có điểm kết thúc

Ngoại lệ không có thời hạn và kế hoạch khắc phục dễ trở thành trạng thái thường trực. Workflow cần tách phê duyệt với kích hoạt, theo dõi điều kiện và xử lý khi hết hạn.

### 18.7. Phục hồi cần được kiểm thử

Có bản sao lưu không đồng nghĩa có khả năng khôi phục. Phải kiểm tra dữ liệu, khóa, danh tính, mạng, ứng dụng và phụ thuộc theo mục tiêu dịch vụ.

### 18.8. Báo cáo cần hỗ trợ quyết định

Lãnh đạo cần biết rủi ro nào vượt khẩu vị, kiểm soát nào chưa hiệu quả, ngoại lệ nào sắp hết hạn và nguồn lực nào cần bổ sung. Một dashboard nhiều chỉ số nhưng không có owner hoặc hành động sẽ ít giá trị.

## 19. Bộ hồ sơ quản trị cần duy trì

Tình huống đề xuất duy trì các hồ sơ sau và liên kết bằng mã định danh ổn định:

| Hồ sơ | Nội dung chính | Owner đề xuất |
|---|---|---|
| Cloud scope and architecture | Phạm vi, sơ đồ, dịch vụ, luồng dữ liệu và phụ thuộc | Cloud architect |
| Asset and data inventory | Tài sản, dữ liệu, owner, phân loại và vị trí | Asset/Data owner |
| Shared responsibility matrix | Ranh giới trách nhiệm theo dịch vụ | Cloud service owner |
| Risk register | Kịch bản, đánh giá, treatment và residual risk | Risk owner |
| Control library | Mục tiêu, mô tả, tần suất và owner kiểm soát | Control owner |
| Supplier register | Nhà cung cấp, dịch vụ, phân tầng và hợp đồng | Vendor manager |
| Supplier monitoring records | SLA, báo cáo, sự cố, thay đổi và khắc phục | Service owner |
| Exception register | Ngoại lệ, quyết định, điều kiện và thời hạn | GRC coordinator |
| Incident records | Dòng thời gian, tác động, xử lý và bài học | Incident manager |
| BCP/DR evidence | BIA, runbook, kiểm thử và kết quả phục hồi | Business continuity owner |
| Regulatory mapping | Nguồn, nghĩa vụ, kiểm soát và bằng chứng | Legal/Compliance |
| Assurance reports | Phạm vi, tiêu chí, phát hiện và kết luận | Assurance/Internal audit |
| Action tracker | Owner, thời hạn, phụ thuộc và bằng chứng đóng | Action owner |
| Decision log | Quyết định, căn cứ, approver và ngày rà soát | Governance secretary |

Các hồ sơ nên tham chiếu lẫn nhau qua Asset ID, System ID, Risk ID, Control ID, Supplier ID, Exception ID, Incident ID và Action ID. Việc liên kết giúp truy vấn tác động khi một tài sản, nhà cung cấp hoặc kiểm soát thay đổi.

## 20. Bài tập phân tích tình huống

Hãy sử dụng bối cảnh Sao Mai Digital để hoàn thành các nhiệm vụ sau. Người học nên nêu giả định, căn cứ và bằng chứng cần có; không chỉ đưa ra kết luận một câu.

### Bài tập 1: Phạm vi và tài sản

Chọn một dịch vụ cloud trong sơ đồ và lập danh sách tài sản, dữ liệu, owner, phụ thuộc, nhà cung cấp và môi trường liên quan. Xác định những thành phần chưa có đủ thông tin và cách xác minh.

### Bài tập 2: Shared responsibility

Chọn ba kiểm soát gồm IAM, backup và logging. Xác định phần việc của nhà cung cấp, phần việc của Sao Mai, bằng chứng cần nhận từ mỗi bên và người chịu trách nhiệm xác minh.

### Bài tập 3: Risk statement

Viết ba kịch bản rủi ro theo cấu trúc nguyên nhân – sự kiện – hậu quả. Mỗi kịch bản cần liên kết với tài sản, mục tiêu kinh doanh và owner.

### Bài tập 4: Đánh giá và ưu tiên

Sử dụng thang khả năng/tác động 1–5 để đánh giá ba kịch bản. Giải thích giả định, lý do chọn điểm và điều kiện khiến điểm số thay đổi. Nêu trường hợp cần ưu tiên do nghĩa vụ hoặc khẩu vị dù điểm tổng hợp không cao.

### Bài tập 5: Treatment plan

Chọn một rủi ro và đề xuất phương án giảm thiểu, tránh, chuyển giao hoặc chấp nhận. Ghi kiểm soát, owner, thời hạn, chi phí/nguồn lực, bằng chứng và tiêu chí xác minh.

### Bài tập 6: Ngoại lệ

Thiết kế một exception record cho ứng dụng chưa hỗ trợ MFA. Xác định điều kiện phê duyệt, biện pháp bù đắp, ngày hết hạn, trigger thu hồi và người xác minh trước khi Active.

### Bài tập 7: Giám sát nhà cung cấp

Thiết kế kế hoạch monitoring cho nhà cung cấp cloud trọng yếu với ít nhất ba KPI/KRI, nguồn dữ liệu, tần suất, ngưỡng cảnh báo, owner và hành động khi vượt ngưỡng.

### Bài tập 8: Ứng phó sự cố

Xây dựng dòng công việc khi phát hiện truy cập quản trị bất thường. Nêu bước phân loại, bảo toàn bằng chứng, hạn chế quyền, đánh giá tác động, thông báo, khôi phục và bài học sau sự cố.

### Bài tập 9: Assurance

Lập kế hoạch kiểm tra độc lập cho một kiểm soát. Xác định mục tiêu, phạm vi, tiêu chí, quần thể, phương pháp lấy mẫu, bằng chứng và giới hạn kết luận.

### Bài tập 10: Báo cáo lãnh đạo

Chuẩn bị báo cáo một trang gồm ba rủi ro trọng yếu, trạng thái kiểm soát, rủi ro còn lại, ngoại lệ sắp hết hạn, hành động quá hạn và ba quyết định cần ban điều hành xem xét.

## 21. Khung tham khảo để trình bày kết quả

Một bản trình bày tình huống hoàn chỉnh có thể sử dụng cấu trúc sau:

1. **Bối cảnh và phạm vi:** dịch vụ, pháp nhân, dữ liệu, hệ thống và bên liên quan.
2. **Tài sản và phụ thuộc:** inventory, data flow, owner và shared responsibility.
3. **Khẩu vị và tiêu chí:** mục tiêu dịch vụ, ngưỡng rủi ro và phương pháp đánh giá.
4. **Risk register:** kịch bản, khả năng, tác động, rủi ro vốn có và còn lại.
5. **Treatment:** kiểm soát, owner, thời hạn, chi phí và bằng chứng.
6. **Nhà cung cấp:** hợp đồng, SLA, assurance, nhà thầu phụ và monitoring.
7. **Ngoại lệ:** workflow, phê duyệt, điều kiện, thời hạn và audit trail.
8. **Ứng phó và phục hồi:** incident response, BCP/DR và kết quả kiểm thử.
9. **Assurance và tuân thủ:** mapping nghĩa vụ, bằng chứng và phát hiện.
10. **Quản trị và quyết định:** trách nhiệm, dashboard, hành động và vấn đề cần lãnh đạo quyết định.

Kết quả cần chỉ ra mối liên hệ giữa rủi ro, kiểm soát, owner và bằng chứng. Không nên trình bày các danh sách rời rạc mà không giải thích chúng hỗ trợ quyết định nào.

## Kết luận

Tình huống Sao Mai Digital cho thấy quản trị cloud risk là một chương trình liên kết giữa bối cảnh kinh doanh, tài sản, dữ liệu, phụ thuộc, mô hình trách nhiệm chung, đánh giá kịch bản, xử lý rủi ro, quản lý nhà cung cấp, ngoại lệ, ứng phó sự cố, liên tục kinh doanh và assurance. Tổ chức cần biết rõ dữ liệu nào được xử lý, ai có quyền, thành phần nào do nhà cung cấp vận hành và kiểm soát nào vẫn thuộc trách nhiệm của mình. Mỗi rủi ro cần có owner, phương án xử lý, tiêu chí hoàn tất, rủi ro còn lại và bằng chứng. Monitoring và workflow giúp duy trì trách nhiệm trong vận hành; kiểm thử phục hồi và assurance cung cấp xác minh về hiệu lực; báo cáo GRC giúp lãnh đạo ưu tiên nguồn lực và quyết định trong giới hạn khẩu vị. Cloud không tự loại bỏ rủi ro: mức độ an toàn phụ thuộc vào cách tổ chức thiết kế, cấu hình, vận hành, giám sát và giải trình các quyết định trong toàn bộ vòng đời dịch vụ.
