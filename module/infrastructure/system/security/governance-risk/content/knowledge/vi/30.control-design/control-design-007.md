# Segregation of duties

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích nguyên tắc phân tách nhiệm vụ (segregation of duties - SoD) và vai trò của nguyên tắc này trong thiết kế kiểm soát.
- Nhận diện các nhiệm vụ xung đột có thể tạo cơ hội gian lận, sai sót hoặc che giấu hành vi trái phép.
- Phân biệt phân tách nhiệm vụ với phân quyền theo vai trò, phê duyệt nhiều cấp và rà soát độc lập.
- Thiết kế ma trận xung đột nhiệm vụ, quy tắc cấp quyền và quy trình kiểm tra SoD.
- Lựa chọn kiểm soát bù đắp khi không thể phân tách hoàn toàn do quy mô hoặc yêu cầu vận hành.
- Quản lý ngoại lệ, quyền khẩn cấp và bằng chứng để duy trì hiệu lực của kiểm soát.

## 1. Segregation of duties là gì?

**Segregation of duties (SoD)**, hay phân tách nhiệm vụ, là nguyên tắc thiết kế công việc và quyền truy cập sao cho một cá nhân không nắm toàn bộ các bước quan trọng của một giao dịch hoặc quy trình có thể tạo ra, phê duyệt, thực hiện và che giấu sai phạm. Các nhiệm vụ có xung đột được phân bổ cho những người hoặc vai trò khác nhau, nhờ đó một hành động quan trọng cần có sự tham gia hoặc kiểm tra của nhiều bên.

Trong quản trị rủi ro an toàn thông tin, SoD giúp hạn chế việc một người vừa tạo thay đổi vừa tự phê duyệt, vừa cấp quyền vừa tự xác nhận quyền đó hợp lệ, hoặc vừa thực hiện giao dịch vừa sửa hồ sơ để che giấu giao dịch. Nguyên tắc này áp dụng cho cả hoạt động nghiệp vụ và hoạt động kỹ thuật như quản trị danh tính, quản lý thay đổi, vận hành hạ tầng, phát triển phần mềm, xử lý dữ liệu và ứng phó sự cố.

Ví dụ, trong quy trình cấp quyền truy cập dữ liệu nhạy cảm, người yêu cầu quyền không nên đồng thời là người phê duyệt yêu cầu đó. Người quản trị có thể thực hiện việc cấp quyền sau khi nhận được phê duyệt hợp lệ, nhưng cần có cơ chế ghi nhận và kiểm tra để bảo đảm quyền được cấp đúng phạm vi. Khi một người có thể tự yêu cầu, tự phê duyệt, tự cấp quyền và tự xóa nhật ký, tổ chức khó phát hiện hoặc ngăn chặn việc lạm dụng.

SoD là một kiểm soát tổ chức và quản trị quyền. Nó giảm khả năng một cá nhân đơn lẻ thực hiện trọn vẹn hành vi sai phạm, đồng thời tạo cơ hội phát hiện sai sót qua sự tham gia của người khác. SoD không loại bỏ hoàn toàn gian lận hoặc thông đồng; hiệu lực còn phụ thuộc vào tính độc lập thực chất, chất lượng phê duyệt, nhật ký, giám sát và xử lý ngoại lệ.

## 2. Vì sao cần phân tách nhiệm vụ?

Một quy trình thường gồm nhiều hoạt động có mức độ nhạy cảm khác nhau: khởi tạo, xác minh, phê duyệt, thực hiện, ghi nhận, đối soát và rà soát. Nếu một người nắm nhiều bước xung đột, người đó có thể tạo giao dịch không hợp lệ, tự phê duyệt, thực hiện và che giấu giao dịch mà không có người độc lập kiểm tra.

SoD hỗ trợ tổ chức:

- **Ngăn ngừa lạm dụng quyền:** giảm khả năng một cá nhân tự tạo và hoàn tất một hành động nhạy cảm.
- **Giảm sai sót:** tạo thêm điểm kiểm tra để phát hiện nhầm lẫn trước khi hậu quả lan rộng.
- **Tăng khả năng truy trách nhiệm:** xác định ai yêu cầu, ai phê duyệt, ai thực hiện và ai rà soát.
- **Bảo vệ tài sản và dữ liệu:** hạn chế việc một người có thể thay đổi dữ liệu, quyền truy cập và bằng chứng liên quan cùng lúc.
- **Hỗ trợ phát hiện:** tạo dấu vết và đối chiếu độc lập giữa các bước trong quy trình.
- **Đáp ứng yêu cầu quản trị:** hỗ trợ chính sách nội bộ, nghĩa vụ hợp đồng, quy định và kỳ vọng kiểm toán.

SoD đặc biệt quan trọng với các hoạt động có quyền đặc quyền, giao dịch tài chính, dữ liệu cá nhân, dữ liệu nhạy cảm, thay đổi hệ thống trọng yếu và quy trình có khả năng ảnh hưởng nhiều đơn vị.

## 3. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Quan hệ với SoD |
|---|---|---|
| Segregation of duties | Phân chia nhiệm vụ xung đột giữa các cá nhân hoặc vai trò | Nguyên tắc kiểm soát cốt lõi |
| Least privilege | Chỉ cấp quyền tối thiểu cần thiết để thực hiện công việc | Giảm quyền không cần thiết, hỗ trợ SoD |
| Role-based access control (RBAC) | Cấp quyền thông qua vai trò được định nghĩa | Là cơ chế kỹ thuật để thực thi phân tách quyền |
| Maker-checker | Một người khởi tạo, người khác kiểm tra hoặc phê duyệt | Một mẫu triển khai SoD phổ biến |
| Dual control | Hai người cùng tham gia một hành động nhạy cảm theo quy tắc đã định | Có thể là một kiểm soát bổ sung trong quy trình SoD |
| Independent review | Người độc lập kiểm tra hoạt động hoặc kết quả đã thực hiện | Là kiểm soát phát hiện hoặc bù đắp khi không thể phân tách đầy đủ |
| Privileged access management | Quản lý tài khoản và quyền đặc quyền | Hạn chế, giám sát và kiểm soát việc sử dụng quyền mạnh |

RBAC không tự động bảo đảm SoD. Nếu một người được gán đồng thời hai vai trò xung đột, hệ thống vẫn có thể cho phép họ thực hiện cả hai nhiệm vụ. Ngược lại, một quy trình SoD có thể được thực hiện bằng phân công nhân sự, phê duyệt, quy trình đối soát và giám sát ngay cả khi hệ thống chưa có chức năng tự động kiểm tra xung đột.

Maker-checker thường được áp dụng cho từng giao dịch: người tạo yêu cầu khác với người duyệt. SoD có phạm vi rộng hơn, xem xét toàn bộ nhiệm vụ, quyền và khả năng kết hợp giữa nhiều bước trong một quy trình. Dual control thường yêu cầu hai người cùng hiện diện hoặc cùng xác nhận đối với hành động đặc biệt nhạy cảm, chẳng hạn mở két khóa hoặc khôi phục khóa mã hóa. Independent review có thể giúp phát hiện sai lệch sau khi xảy ra, nhưng không tương đương với việc ngăn một người tự thực hiện các bước xung đột.

## 4. Nhận diện nhiệm vụ xung đột

Nhiệm vụ xung đột (conflicting duties) là những hoạt động khi cùng được một cá nhân kiểm soát có thể tạo cơ hội thực hiện hoặc che giấu hành vi trái phép, gian lận hay sai sót đáng kể. Việc nhận diện cần dựa trên luồng công việc thực tế, quyền hệ thống và hậu quả có thể xảy ra.

### 4.1. Các nhóm nhiệm vụ thường cần phân tách

| Nhóm nhiệm vụ | Tình huống xung đột điển hình | Rủi ro phát sinh |
|---|---|---|
| Yêu cầu và phê duyệt | Người tạo yêu cầu tự phê duyệt | Giao dịch hoặc quyền truy cập không có sự xem xét độc lập |
| Phê duyệt và thực hiện | Người phê duyệt tự thực hiện thay đổi mà không có kiểm tra | Phê duyệt sai phạm vi hoặc thực hiện ngoài nội dung được duyệt |
| Thực hiện và đối soát | Người thực hiện giao dịch tự đối soát kết quả | Sai sót hoặc giao dịch bất thường không được phát hiện |
| Quản lý quyền và sử dụng quyền | Người cấp quyền tự cấp cho mình hoặc tự phê duyệt quyền của mình | Lạm dụng quyền truy cập và khó quy trách nhiệm |
| Phát triển và triển khai | Nhà phát triển tự đưa mã nguồn lên môi trường sản xuất | Đưa mã chưa được kiểm thử hoặc thay đổi trái phép vào vận hành |
| Quản trị hệ thống và kiểm tra nhật ký | Người quản trị có thể sửa hoặc xóa nhật ký hoạt động của chính mình | Hành vi đặc quyền khó bị truy vết |
| Tạo nhà cung cấp và thanh toán | Người tạo hồ sơ nhà cung cấp đồng thời phê duyệt và thực hiện thanh toán | Tạo nhà cung cấp giả hoặc chuyển tiền không hợp lệ |
| Quản lý khóa và sử dụng khóa | Một người kiểm soát toàn bộ thành phần cần thiết để truy cập khóa nhạy cảm | Lạm dụng hoặc làm mất kiểm soát khóa mật mã |
| Quản lý sao lưu và xác minh khôi phục | Người vận hành tự xác nhận bản sao lưu và kết quả khôi phục | Bản sao lưu lỗi hoặc không thể khôi phục bị bỏ sót |
| Điều tra và đóng sự cố | Người bị xem xét tự quyết định kết luận và đóng sự cố liên quan đến mình | Xung đột lợi ích và che giấu nguyên nhân |

### 4.2. Phân tích theo chuỗi giao dịch

Một cách hiệu quả để tìm xung đột là chia quy trình thành các bước và hỏi ai có thể thực hiện từng bước. Ví dụ, quy trình thay đổi cấu hình sản xuất có thể gồm:

1. Đề xuất thay đổi và nêu lý do.
2. Đánh giá tác động, rủi ro và kế hoạch quay lui.
3. Phê duyệt thay đổi.
4. Thực hiện thay đổi.
5. Kiểm tra kết quả và xác nhận dịch vụ hoạt động.
6. Đối chiếu nhật ký và đóng yêu cầu.

Nếu cùng một người có thể đề xuất, phê duyệt, triển khai và tự xác nhận, khả năng phát hiện thay đổi sai hoặc trái phép sẽ giảm. Tổ chức cần xác định bước nào phải độc lập, bước nào có thể cùng một vai trò thực hiện và bằng chứng nào chứng minh sự phân tách.

### 4.3. Xem xét cả quyền kỹ thuật và quyền nghiệp vụ

Xung đột không chỉ xuất hiện trong giao diện ứng dụng. Một người có thể không có quyền phê duyệt trên màn hình nhưng lại có quyền trực tiếp sửa cơ sở dữ liệu, thay đổi cấu hình hoặc gọi giao diện quản trị để bỏ qua bước phê duyệt. Vì vậy, phân tích SoD cần xem xét:

- Quyền trong ứng dụng nghiệp vụ.
- Quyền hệ điều hành, cơ sở dữ liệu, mạng và nền tảng đám mây.
- Tài khoản quản trị, tài khoản dịch vụ và thông tin xác thực dùng chung.
- Khả năng thay đổi mã nguồn, cấu hình, quy tắc phê duyệt hoặc nhật ký.
- Quyền truy cập vào môi trường sao lưu và công cụ khôi phục.
- Quyền quản trị danh tính và khả năng gán vai trò cho người dùng.

## 5. Nguyên tắc thiết kế SoD

### 5.1. Tập trung vào rủi ro và nhiệm vụ xung đột

Không phải mọi nhiệm vụ đều cần tách thành người riêng. Tổ chức nên ưu tiên những tổ hợp quyền có thể gây hậu quả nghiêm trọng hoặc làm mất khả năng phát hiện. Việc phân tách cần có căn cứ từ kịch bản rủi ro, yêu cầu pháp lý, chính sách và mức độ trọng yếu của quy trình.

### 5.2. Tách quyền tạo, phê duyệt và thực hiện

Với giao dịch hoặc thay đổi quan trọng, người khởi tạo nên khác người phê duyệt; người thực hiện cần bị giới hạn trong nội dung đã được duyệt. Khi phù hợp, người đối soát hoặc xác minh cần độc lập với người thực hiện.

### 5.3. Không để người tự kiểm soát chính mình

Người có quyền quản trị hoặc thực hiện hành động nhạy cảm không nên là người duy nhất kiểm tra nhật ký, phê duyệt ngoại lệ hoặc xác nhận hiệu lực kiểm soát liên quan đến chính hành động đó. Nếu không thể tách hoàn toàn, cần có giám sát độc lập và bằng chứng không thể sửa đổi tùy tiện.

### 5.4. Kết hợp phân tách nhiệm vụ với quyền tối thiểu

SoD kiểm soát sự kết hợp nhiệm vụ; least privilege giới hạn phạm vi quyền cần thiết. Hai nguyên tắc bổ trợ nhau. Một người chỉ có một vai trò nhưng vai trò đó có quyền quá rộng vẫn có thể tạo rủi ro lớn. Ngược lại, hai vai trò riêng biệt nếu cùng được cấp cho một người có thể làm mất hiệu lực SoD.

### 5.5. Thiết kế theo quy mô và khả năng vận hành

Đơn vị nhỏ có thể không đủ nhân sự để tách mọi bước. Khi đó, cần phân biệt nhiệm vụ xung đột trọng yếu với nhiệm vụ có thể kết hợp, áp dụng kiểm soát bù đắp và ghi nhận ngoại lệ. Không nên tạo quy trình phân tách không thể vận hành hoặc khiến nhân viên phải dùng chung tài khoản để hoàn thành công việc.

### 5.6. Duy trì sự độc lập thực chất

Hai người khác nhau trên danh sách chưa chắc tạo ra kiểm tra độc lập. Nếu cùng một người quản lý có thể chỉ đạo cả người thực hiện và người phê duyệt, hoặc người phê duyệt không có đủ thông tin và thời gian xem xét, kiểm soát có thể chỉ mang tính hình thức. Cần đánh giá quyền hạn, quan hệ báo cáo, năng lực và khả năng phản biện của người kiểm tra.

## 6. Ma trận xung đột nhiệm vụ

Ma trận SoD (SoD matrix) ghi nhận các nhiệm vụ, quyền hoặc vai trò không nên được kết hợp trên cùng một cá nhân. Ma trận giúp tổ chức chuyển nguyên tắc chung thành quy tắc cụ thể để thiết kế vai trò, cấp quyền, kiểm tra và xử lý ngoại lệ.

### 6.1. Ví dụ ma trận đơn giản

Giả sử quy trình quản lý thay đổi sản xuất có bốn nhiệm vụ:

- A: Tạo yêu cầu thay đổi.
- B: Phê duyệt thay đổi.
- C: Triển khai thay đổi.
- D: Xác minh và đóng thay đổi.

Ma trận xung đột minh họa:

| Kết hợp nhiệm vụ | Xung đột? | Lý do |
|---|---|---|
| A + B | Có | Người đề xuất không được tự phê duyệt nhu cầu của mình |
| B + C | Có điều kiện | Người phê duyệt không nên tự triển khai thay đổi nhạy cảm nếu không có kiểm tra độc lập |
| C + D | Có | Người triển khai không nên là người duy nhất xác minh kết quả và đóng yêu cầu |
| A + C | Có điều kiện | Người đề xuất và triển khai có thể cùng tham gia thay đổi nhỏ theo quy trình chuẩn, nhưng cần phê duyệt và kiểm tra độc lập |
| A + D | Có | Người đề xuất không nên tự xác nhận kết quả cuối cùng của yêu cầu |
| B + D | Có điều kiện | Người phê duyệt có thể kiểm tra trạng thái tổng thể, nhưng không nên là người duy nhất xác nhận chất lượng thay đổi do mình duyệt |

Các tổ hợp trong bảng chỉ là ví dụ. Tổ chức cần xác định xung đột dựa trên quyền thực tế, mức độ rủi ro, loại thay đổi và yêu cầu kiểm soát. Một tổ hợp có thể bị cấm hoàn toàn, bị hạn chế theo điều kiện hoặc được cho phép khi có kiểm soát bù đắp.

### 6.2. Quy tắc phân loại xung đột

Có thể dùng ba loại quy tắc:

| Loại | Ý nghĩa | Cách xử lý |
|---|---|---|
| Xung đột không được phép | Tổ hợp quyền tạo rủi ro không thể chấp nhận hoặc vi phạm yêu cầu bắt buộc | Không cấp đồng thời; phải thay đổi phân công hoặc quyền |
| Xung đột có điều kiện | Có thể kết hợp trong trường hợp cụ thể nếu đáp ứng kiểm soát bổ sung | Yêu cầu phê duyệt ngoại lệ, giới hạn phạm vi và giám sát |
| Không xung đột đáng kể | Tổ hợp không tạo ra rủi ro trọng yếu theo tiêu chí đã xác định | Có thể cấp theo quy trình thông thường, vẫn rà soát khi bối cảnh đổi |

Quy tắc phải nêu rõ vai trò hoặc quyền nào tạo xung đột, phạm vi áp dụng, mức độ nghiêm trọng, kiểm soát bù đắp được chấp nhận và người có quyền phê duyệt ngoại lệ.

### 6.3. Từ nhiệm vụ đến vai trò và quyền hệ thống

Ma trận cần được liên kết với danh mục vai trò và quyền kỹ thuật. Một quy trình có thể dùng tên vai trò khác nhau giữa các hệ thống, vì vậy cần ánh xạ nhiệm vụ nghiệp vụ sang quyền thực tế. Ví dụ, vai trò “Quản lý dữ liệu” có thể bao gồm quyền phê duyệt truy cập trong cổng IAM; vai trò “Quản trị nền tảng” có thể có khả năng gán quyền trực tiếp. Nếu không phân tích quyền nền, ma trận có thể bỏ sót xung đột.

## 7. Áp dụng SoD trong các quy trình phổ biến

### 7.1. Cấp và thu hồi quyền truy cập

Quy trình nên phân biệt người yêu cầu, người quản lý xác nhận nhu cầu, chủ sở hữu dữ liệu phê duyệt và quản trị viên thực hiện cấp quyền. Người dùng không được tự phê duyệt quyền của mình. Quyền đặc quyền cần có kiểm soát chặt hơn, thời hạn phù hợp và giám sát việc sử dụng.

Khi thu hồi quyền, người quản lý hoặc bộ phận nhân sự xác nhận sự kiện thay đổi vai trò/nghỉ việc; hệ thống IAM hoặc quản trị viên thực hiện thu hồi; một cơ chế giám sát xác minh quyền đã bị loại bỏ khỏi các hệ thống liên quan. Người có quyền quản trị danh tính không nên tự quyết định rằng tài khoản của chính mình không cần rà soát.

### 7.2. Phát triển và triển khai phần mềm

Nhà phát triển có thể viết mã và kiểm thử trong môi trường phát triển, nhưng việc đưa thay đổi lên môi trường sản xuất cần được kiểm soát. Tùy mức độ rủi ro, người phê duyệt phát hành, người triển khai và người xác minh sau triển khai nên được phân tách.

Pipeline triển khai có thể tự động kiểm tra phê duyệt, kết quả kiểm thử và chữ ký phát hành. Tuy nhiên, cần quản lý quyền sửa pipeline, bí mật triển khai và tài khoản có thể bỏ qua các điều kiện. Người phát triển không nên có khả năng đơn phương sửa quy tắc kiểm soát rồi tự triển khai mã vào sản xuất.

### 7.3. Quản lý thay đổi hạ tầng

Người yêu cầu thay đổi cần mô tả mục đích, phạm vi và kế hoạch quay lui. Người có thẩm quyền đánh giá tác động và phê duyệt. Nhóm vận hành thực hiện trong phạm vi được duyệt; người khác hoặc cơ chế giám sát xác nhận kết quả. Thay đổi khẩn cấp có thể dùng luồng rút gọn nhưng vẫn cần lưu lý do, người phê duyệt khẩn cấp và rà soát sau thay đổi.

### 7.4. Sao lưu và khôi phục

Người vận hành sao lưu có thể theo dõi tác vụ, nhưng việc xác minh khả năng khôi phục cần có kiểm tra độc lập hoặc quy trình kiểm thử được ghi nhận. Quyền xóa bản sao lưu, thay đổi chính sách lưu giữ và quản lý khóa cần được phân tách khi mức rủi ro yêu cầu. Nếu một người có thể xóa dữ liệu sản xuất, xóa bản sao lưu và xóa nhật ký, tổ chức có nguy cơ mất cả dữ liệu lẫn khả năng điều tra.

### 7.5. Nhà cung cấp và thanh toán

Người đề xuất nhà cung cấp không nên đồng thời tự tạo hồ sơ, phê duyệt hợp đồng, xác nhận hàng hóa/dịch vụ và thực hiện thanh toán. Các bước này cần được phân chia để giảm rủi ro nhà cung cấp giả, thay đổi thông tin tài khoản nhận tiền hoặc thanh toán không có căn cứ.

### 7.6. Quản lý sự cố và điều tra

Người phát hiện sự cố, người điều phối ứng phó, người phân tích bằng chứng và người phê duyệt đóng sự cố có thể là các vai trò khác nhau. Nếu sự cố liên quan đến tài khoản hoặc hành động của một quản trị viên, việc điều tra và xem xét bằng chứng cần được giao cho người độc lập. Nhật ký cần được bảo vệ khỏi sửa đổi bởi người đang bị điều tra.

## 8. Quy trình triển khai SoD

### Bước 1: Xác định phạm vi và quy trình trọng yếu

Chọn quy trình, hệ thống, dữ liệu hoặc nhóm quyền cần áp dụng SoD. Ưu tiên hoạt động có giao dịch giá trị cao, dữ liệu nhạy cảm, quyền đặc quyền, khả năng thay đổi môi trường sản xuất hoặc ảnh hưởng đến nhiều dịch vụ.

### Bước 2: Lập bản đồ nhiệm vụ và quyền

Liệt kê các bước nghiệp vụ, vai trò, người thực hiện, quyền ứng dụng và quyền kỹ thuật. Xác định ai có thể tạo, phê duyệt, thực hiện, sửa dữ liệu, thay đổi cấu hình, đối soát và đóng hồ sơ.

### Bước 3: Phân tích rủi ro và tổ hợp xung đột

Với từng cặp hoặc nhóm nhiệm vụ, xem xét khả năng tạo, thực hiện và che giấu hành động trái phép. Đánh giá hậu quả, khả năng xảy ra, yêu cầu bắt buộc và khả năng phát hiện. Phân loại xung đột thành không được phép, có điều kiện hoặc không đáng kể theo phương pháp đã duyệt.

### Bước 4: Thiết kế vai trò và ma trận SoD

Ánh xạ nhiệm vụ vào vai trò và quyền hệ thống. Xác định tổ hợp không được gán cho cùng một cá nhân, quy tắc kiểm tra trước khi cấp quyền và điều kiện ngoại lệ. Tránh tạo quá nhiều vai trò nhỏ khiến quản trị phức tạp hoặc khuyến khích cấp quyền trực tiếp ngoài hệ thống.

### Bước 5: Xác định kiểm soát bù đắp

Nếu không thể tách nhiệm vụ hoàn toàn, xác định biện pháp bổ sung có thể giảm rủi ro đến mức chấp nhận được. Kiểm soát bù đắp cần độc lập, có tần suất, phạm vi, tiêu chí và bằng chứng rõ ràng.

### Bước 6: Triển khai kỹ thuật và quy trình

Thiết lập vai trò, quy tắc cấp quyền, luồng phê duyệt, nhật ký, cảnh báo và quy trình vận hành. Kiểm thử các trường hợp hợp lệ, xung đột, ngoại lệ và quyền khẩn cấp trước khi đưa vào sử dụng.

### Bước 7: Rà soát quyền và kiểm tra hiệu lực

So sánh quyền thực tế với ma trận SoD, kiểm tra người dùng có tổ hợp xung đột, rà soát tài khoản đặc quyền và xác minh các kiểm soát bù đắp. Thực hiện định kỳ và khi có thay đổi vai trò, tổ chức, hệ thống hoặc nhà cung cấp.

### Bước 8: Quản lý ngoại lệ và cải tiến

Ghi nhận ngoại lệ, lý do, phạm vi, người phê duyệt, thời hạn và biện pháp giám sát. Đánh giá lại khi điều kiện thay đổi. Thu hồi quyền hoặc chấm dứt ngoại lệ khi không còn cần thiết.

## 9. Kiểm soát bù đắp khi không thể phân tách hoàn toàn

Trong tổ chức nhỏ hoặc môi trường vận hành liên tục, một người có thể cần thực hiện nhiều nhiệm vụ do thiếu nhân sự hoặc yêu cầu phản ứng nhanh. Không nên bỏ qua xung đột chỉ vì khó bố trí người khác. Tổ chức cần đánh giá rủi ro và áp dụng kiểm soát bù đắp phù hợp.

Ví dụ về kiểm soát bù đắp:

- Người độc lập rà soát giao dịch hoặc thay đổi sau khi thực hiện.
- Nhật ký được chuyển đến hệ thống lưu trữ mà người thực hiện không có quyền sửa hoặc xóa.
- Quyền đặc quyền chỉ được kích hoạt trong thời gian ngắn qua cơ chế cấp quyền just-in-time.
- Phiên truy cập đặc quyền được ghi hình hoặc ghi lại lệnh và có người giám sát.
- Các giao dịch vượt ngưỡng được báo cáo tự động đến quản lý độc lập.
- Đối soát dữ liệu với nguồn độc lập hoặc xác nhận từ bên thứ ba.
- Yêu cầu hai người cùng xác nhận đối với thao tác có hậu quả lớn.

Một kiểm soát bù đắp chỉ có giá trị khi nó thực sự giảm rủi ro của xung đột. Ví dụ, nếu người thực hiện tự tạo báo cáo rồi tự rà soát, việc ký xác nhận không tạo ra tính độc lập. Nếu nhật ký có thể bị chính người quản trị xóa, việc lưu nhật ký trên cùng hệ thống chưa chắc là kiểm soát bù đắp đủ mạnh.

### 9.1. Tiêu chí đánh giá kiểm soát bù đắp

| Tiêu chí | Câu hỏi cần trả lời |
|---|---|
| Độc lập | Người kiểm tra có độc lập với người thực hiện và có quyền phản biện không? |
| Phạm vi | Kiểm soát bao phủ tất cả giao dịch hoặc hành động xung đột không? |
| Tần suất | Kiểm tra đủ sớm để hạn chế hậu quả hay chỉ phát hiện sau thời gian dài? |
| Chất lượng thông tin | Người kiểm tra có dữ liệu đầy đủ, chính xác và không bị người thực hiện thao túng không? |
| Năng lực | Người kiểm tra có đủ hiểu biết để nhận diện sai lệch không? |
| Xử lý ngoại lệ | Sai lệch được điều tra, khắc phục và chuyển cấp như thế nào? |
| Bằng chứng | Có thể chứng minh kiểm soát đã thực hiện và kết quả ra sao không? |

Nếu kiểm soát bù đắp không đáp ứng các tiêu chí trọng yếu, cần giảm phạm vi quyền, thay đổi quy trình hoặc trình cấp có thẩm quyền xem xét rủi ro còn lại. Không nên dùng một ngoại lệ kéo dài làm giải pháp mặc định.

## 10. Quản lý ngoại lệ SoD và quyền khẩn cấp

### 10.1. Ngoại lệ SoD

Ngoại lệ SoD là trường hợp một cá nhân được phép giữ hoặc sử dụng tổ hợp nhiệm vụ xung đột trong phạm vi và thời hạn xác định. Ngoại lệ có thể cần thiết trong giai đoạn chuyển đổi, hỗ trợ kỹ thuật, xử lý sự cố hoặc khi thiếu nhân sự. Ngoại lệ không tự động hợp lệ chỉ vì người quản lý đã biết.

Hồ sơ ngoại lệ nên ghi:

- Người dùng, vai trò, hệ thống và tổ hợp quyền xung đột.
- Lý do nghiệp vụ và thời gian cần ngoại lệ.
- Rủi ro cụ thể và hậu quả có thể xảy ra.
- Kiểm soát bù đắp, người giám sát và tần suất rà soát.
- Người phê duyệt theo thẩm quyền.
- Ngày bắt đầu, ngày hết hạn và điều kiện thu hồi.
- Bằng chứng theo dõi và kết quả rà soát.

Ngoại lệ cần có thời hạn và được rà soát trước khi hết hạn. Gia hạn phải có căn cứ mới và phê duyệt lại. Nếu nhu cầu đã kết thúc, quyền phải được thu hồi ngay theo quy trình.

### 10.2. Quyền khẩn cấp (break-glass access)

Quyền khẩn cấp cho phép một người được cấp quyền đặc biệt trong tình huống cần khôi phục dịch vụ hoặc ngăn hậu quả nghiêm trọng. Quyền này cần được thiết kế riêng, giới hạn phạm vi và có giám sát sau sử dụng.

Kiểm soát tham khảo gồm:

- Chỉ kích hoạt khi đáp ứng điều kiện khẩn cấp đã định nghĩa.
- Yêu cầu phê duyệt trước nếu thời gian và tình huống cho phép; nếu không, ghi nhận lý do và phê duyệt sau theo quy trình khẩn cấp.
- Cấp quyền trong thời gian ngắn nhất cần thiết và tự động hết hạn khi có thể.
- Ghi nhật ký đầy đủ, bảo vệ nhật ký khỏi người sử dụng quyền khẩn cấp.
- Gửi cảnh báo đến đầu mối độc lập và rà soát ngay sau khi sử dụng.
- Thu hồi quyền, thay đổi thông tin xác thực nếu cần và lưu kết quả hậu kiểm.

Quyền khẩn cấp không nên trở thành đường truy cập thường xuyên để bỏ qua quy trình SoD. Tần suất sử dụng bất thường cần được điều tra và có thể cho thấy quy trình thông thường hoặc năng lực vận hành chưa phù hợp.

## 11. Tự động hóa kiểm tra SoD

Với tổ chức có nhiều người dùng, vai trò và hệ thống, việc kiểm tra xung đột thủ công có thể tốn thời gian và bỏ sót tổ hợp quyền. Công cụ quản trị danh tính hoặc quản trị truy cập có thể hỗ trợ kiểm tra SoD khi cấp quyền và trong quá trình rà soát định kỳ.

Các chức năng có thể gồm:

- Kiểm tra xung đột trước khi gán vai trò hoặc quyền mới.
- Phát hiện người dùng đang giữ các quyền tạo thành tổ hợp xung đột.
- Đánh giá tác động khi thay đổi vai trò hoặc chuyển vị trí công việc.
- Tạo cảnh báo khi quyền xung đột xuất hiện do thay đổi nhóm hoặc kế thừa quyền.
- Quản lý ngoại lệ, ngày hết hạn và người phê duyệt.
- Tạo báo cáo và bằng chứng cho hoạt động rà soát.

Tự động hóa chỉ đáng tin cậy khi ma trận xung đột được cập nhật, danh mục quyền phản ánh hệ thống thực tế và dữ liệu người dùng chính xác. Nếu ma trận sai hoặc ánh xạ quyền không đầy đủ, công cụ có thể báo động giả hoặc bỏ sót xung đột. Cần kiểm thử quy tắc, rà soát ngoại lệ và kiểm tra quyền thực tế ở các hệ thống nền.

### 11.1. Kiểm tra trước khi cấp quyền và rà soát sau cấp

Kiểm tra trước cấp quyền (preventive check) giúp chặn tổ hợp xung đột ngay khi yêu cầu được gửi. Rà soát sau cấp (detective review) tìm các xung đột phát sinh từ thay đổi tổ chức, gán quyền trực tiếp, tài khoản dịch vụ hoặc cấu hình ngoài luồng.

Hai cơ chế cần kết hợp. Chỉ kiểm tra trước cấp có thể bỏ sót quyền được cấp trực tiếp ở hệ thống không tích hợp; chỉ rà soát định kỳ có thể để xung đột tồn tại quá lâu trước khi phát hiện.

## 12. Kiểm tra hiệu lực SoD và bằng chứng

Để đánh giá SoD, cần kiểm tra cả thiết kế và vận hành.

**Kiểm tra thiết kế** xem ma trận có nhận diện đúng nhiệm vụ xung đột, quy tắc có bao phủ quyền thực tế, cấp phê duyệt có độc lập và ngoại lệ có giới hạn hay không.

**Kiểm tra hiệu lực vận hành** xem tổ chức có thực sự ngăn tổ hợp xung đột, rà soát quyền đúng hạn, xử lý ngoại lệ và thu hồi quyền khi hết nhu cầu hay không.

Bằng chứng có thể gồm:

- Sơ đồ quy trình và ma trận nhiệm vụ xung đột đã được phê duyệt.
- Danh mục vai trò, quyền ứng dụng, quyền nền tảng và ánh xạ người dùng.
- Kết quả kiểm tra xung đột trước khi cấp quyền.
- Hồ sơ yêu cầu, phê duyệt, thực hiện và xác minh giao dịch.
- Báo cáo rà soát quyền định kỳ và bằng chứng xử lý sai lệch.
- Hồ sơ ngoại lệ, phê duyệt, kiểm soát bù đắp và ngày hết hạn.
- Nhật ký sử dụng quyền đặc quyền và quyền khẩn cấp.
- Bằng chứng thu hồi quyền khi nhân sự chuyển vai trò hoặc nghỉ việc.
- Kết quả kiểm thử và rà soát độc lập.

Khi chọn mẫu, cần bao gồm các quyền nhạy cảm, tài khoản đặc quyền, người dùng có nhiều vai trò, ngoại lệ đang hoạt động và các thay đổi trong kỳ. Một báo cáo không phát hiện xung đột không đủ chứng minh SoD hiệu quả nếu dữ liệu quyền thiếu hoặc ma trận chưa bao phủ hệ thống.

## 13. Chỉ số theo dõi SoD

Chỉ số giúp theo dõi mức độ tuân thủ và chất lượng của cơ chế phân tách. Một số chỉ số tham khảo:

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Số người dùng có tổ hợp quyền xung đột | Quy mô xung đột đang tồn tại | Phân loại theo mức độ và hệ thống; không chỉ nhìn tổng số |
| Tỷ lệ yêu cầu quyền bị chặn do xung đột | Hiệu quả phát hiện trước khi cấp | Cần xem cả trường hợp chặn nhầm và yêu cầu bị xử lý ngoài luồng |
| Tỷ lệ rà soát quyền hoàn thành đúng hạn | Mức độ thực hiện rà soát định kỳ | Cần kiểm tra chất lượng và hành động sau rà soát |
| Số ngoại lệ SoD quá hạn | Ngoại lệ chưa được đóng hoặc phê duyệt lại | Cần có người chịu trách nhiệm và ngày xử lý |
| Thời gian trung bình xử lý xung đột | Tốc độ loại bỏ hoặc giảm rủi ro | Nên phân tích riêng theo mức độ nghiêm trọng |
| Số lần sử dụng quyền khẩn cấp | Tần suất sử dụng cơ chế break-glass | Tăng bất thường có thể cho thấy quy trình thường lệ có vấn đề |
| Tỷ lệ quyền được thu hồi đúng hạn | Hiệu lực khi nhân sự chuyển vai trò hoặc nghỉ việc | Cần đối chiếu với hệ thống thực tế và tài khoản phụ |
| Số phát hiện kiểm toán lặp lại về SoD | Mức độ khắc phục nguyên nhân gốc | Phân tích theo đơn vị, quy trình và chủ sở hữu kiểm soát |

Chỉ số cần có định nghĩa, nguồn dữ liệu, kỳ đo, người chịu trách nhiệm và ngưỡng hành động. Không nên đặt mục tiêu bằng không ngoại lệ nếu tổ chức có nhu cầu vận hành khẩn cấp hợp lệ; điều quan trọng là ngoại lệ được phê duyệt đúng, giới hạn và giám sát.

## 14. Ví dụ thực hành: phân tách nhiệm vụ trong quản trị quyền truy cập

Một tổ chức quản lý kho dữ liệu khách hàng tập trung. Các nhóm nghiệp vụ có thể yêu cầu quyền xem hoặc xuất dữ liệu; nhóm nền tảng quản trị hệ thống; nhóm an toàn thông tin giám sát truy cập. Tổ chức nhận thấy một số quản trị viên vừa có quyền gán vai trò vừa có thể phê duyệt yêu cầu quyền của chính mình.

**Rủi ro:** quản trị viên có thể tự cấp quyền rộng, truy cập dữ liệu vượt nhu cầu và xóa hoặc thay đổi bằng chứng truy cập nếu quyền quản trị nhật ký cũng nằm trong phạm vi của họ.

**Thiết kế SoD đề xuất:**

1. Người dùng hoặc quản lý đơn vị gửi yêu cầu truy cập, nêu mục đích, phạm vi dữ liệu và thời hạn.
2. Chủ sở hữu dữ liệu đánh giá nhu cầu và phê duyệt hoặc từ chối.
3. Quản trị viên IAM thực hiện cấp quyền theo vai trò đã được duyệt.
4. Hệ thống ghi nhật ký cấp quyền và hoạt động truy cập vào kho nhật ký được bảo vệ độc lập.
5. Nhóm an toàn thông tin hoặc chức năng giám sát độc lập rà soát các quyền đặc quyền và cảnh báo bất thường.
6. Chủ sở hữu dữ liệu rà soát định kỳ quyền của người dùng trong phạm vi mình quản lý.

**Tổ hợp cần ngăn:** một người vừa yêu cầu vừa phê duyệt quyền của chính mình; quản trị viên vừa cấp quyền vừa sửa hoặc xóa nhật ký độc lập; người dùng vừa thực hiện truy cập vừa tự xác nhận nhu cầu còn hợp lệ.

**Ngoại lệ:** khi cần cấp quyền khẩn cấp để khôi phục dịch vụ, quyền được kích hoạt có thời hạn, cảnh báo gửi đến đầu mối độc lập và hoạt động được hậu kiểm ngay sau khi kết thúc tình huống.

**Bằng chứng:** yêu cầu truy cập, phê duyệt của chủ sở hữu dữ liệu, nhật ký cấp quyền, nhật ký sử dụng, báo cáo rà soát và hồ sơ ngoại lệ. Tổ chức cần kiểm tra cả quyền quản trị nền tảng và quyền trực tiếp trên kho dữ liệu để bảo đảm không có đường cấp quyền ngoài quy trình.

## 15. Những sai lầm thường gặp

- **Chỉ tách chức danh mà không tách quyền:** hai người có chức danh khác nhau nhưng cùng có thể thực hiện và phê duyệt một hành động.
- **Chỉ kiểm tra trong ứng dụng:** bỏ qua quyền cơ sở dữ liệu, hệ điều hành, đám mây, tài khoản dịch vụ và quyền quản trị nền.
- **Coi maker-checker là đủ cho mọi quy trình:** không xem xét quyền sửa dữ liệu, nhật ký, đối soát và đóng hồ sơ.
- **Để một người kiểm tra chính mình:** người thực hiện có thể tự tạo báo cáo hoặc tự phê duyệt kết quả rà soát.
- **Dùng chung tài khoản:** không xác định được ai thực hiện từng bước và làm suy yếu trách nhiệm cá nhân.
- **Ma trận SoD lỗi thời:** không cập nhật khi quy trình, hệ thống, vai trò hoặc quyền thay đổi.
- **Ngoại lệ không có thời hạn:** quyền xung đột tồn tại lâu dài mà không được xem xét lại.
- **Kiểm soát bù đắp hình thức:** có chữ ký hoặc báo cáo nhưng thiếu tính độc lập, phạm vi và bằng chứng.
- **Chỉ kiểm tra trước cấp quyền:** bỏ sót quyền được gán trực tiếp, quyền kế thừa hoặc thay đổi ngoài luồng.
- **Tự động hóa ma trận sai:** công cụ không phát hiện đúng vì danh mục vai trò và quyền không đầy đủ.
- **Không hậu kiểm quyền khẩn cấp:** quyền break-glass được sử dụng nhưng không thu hồi hoặc rà soát sau sự kiện.
- **Không xử lý nguyên nhân lặp lại:** xung đột liên tục phát sinh do thiết kế vai trò hoặc quy trình không phù hợp.

## 16. Bài tập tự kiểm tra

**Tình huống:** Một công ty cho phép nhóm phát triển quản lý mã nguồn và tạo bản phát hành. Nhóm vận hành có quyền triển khai lên môi trường sản xuất. Tuy nhiên, một số thành viên phát triển cũng được cấp quyền triển khai khẩn cấp để xử lý lỗi ngoài giờ. Nhật ký triển khai được lưu trên cùng nền tảng mà nhóm phát triển có quyền quản trị. Việc phê duyệt phát hành được thực hiện qua một kênh riêng.

Hãy thực hiện các yêu cầu sau:

1. Xác định các nhiệm vụ trong quy trình phát triển, phê duyệt, triển khai và xác minh.
2. Chỉ ra những tổ hợp quyền có thể tạo xung đột và giải thích rủi ro.
3. Đề xuất ma trận SoD cho nhóm phát triển, người phê duyệt và nhóm vận hành.
4. Đề xuất kiểm soát bù đắp cho quyền triển khai khẩn cấp ngoài giờ.
5. Xác định cách bảo vệ nhật ký để người triển khai không thể tự sửa hoặc xóa bằng chứng.
6. Nêu bằng chứng và chỉ số cần dùng để rà soát hiệu lực SoD.

Một phương án phù hợp cần phân tách quyền phát triển, phê duyệt và triển khai; giới hạn quyền khẩn cấp theo thời gian và tình huống; ghi nhận người kích hoạt, lý do và nội dung triển khai; gửi nhật ký đến nơi lưu trữ độc lập; đồng thời yêu cầu hậu kiểm bởi người không tham gia triển khai. Nếu không thể loại bỏ hoàn toàn quyền khẩn cấp, ngoại lệ phải có người phê duyệt, kiểm soát bù đắp và ngày rà soát.

## Kết luận

Segregation of duties là nguyên tắc phân chia các nhiệm vụ xung đột để một cá nhân không thể đơn phương thực hiện và che giấu hành động nhạy cảm. Tổ chức cần phân tích quy trình và quyền thực tế, xây dựng ma trận xung đột, kết hợp quyền tối thiểu với kiểm tra độc lập, đồng thời quản lý ngoại lệ và quyền khẩn cấp có thời hạn. Hiệu lực SoD phải được xác minh bằng dữ liệu quyền, hồ sơ phê duyệt, nhật ký và bằng chứng rà soát. Khi được thiết kế và duy trì phù hợp, SoD giúp giảm cơ hội lạm dụng quyền, tăng khả năng phát hiện sai lệch và củng cố trách nhiệm trong quản trị rủi ro.
