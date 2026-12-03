# Segregation trong IAM

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích nguyên tắc segregation of duties (SoD) và vai trò của nó trong quản trị danh tính và quyền truy cập (IAM).
- Nhận diện xung đột nhiệm vụ trong quy trình nghiệp vụ, quản trị hệ thống và vận hành bảo mật.
- Phân biệt SoD tĩnh, SoD động, kiểm soát phòng ngừa và kiểm soát phát hiện.
- Xây dựng ma trận xung đột, ánh xạ vai trò và xác định tổ hợp quyền không phù hợp.
- Thiết kế quy trình yêu cầu, phê duyệt, cấp quyền, rà soát và thu hồi quyền có tính độc lập.
- Quản lý quyền đặc quyền, tài khoản dịch vụ và truy cập khẩn cấp theo nguyên tắc SoD.
- Xử lý ngoại lệ bằng kiểm soát bù đắp, giám sát và phê duyệt đúng thẩm quyền.
- Theo dõi hiệu lực SoD bằng bằng chứng và chỉ số có thể kiểm chứng.

## 1. Segregation trong IAM là gì?

**Segregation of duties (SoD)**, hay phân tách nhiệm vụ, là nguyên tắc thiết kế công việc và quyền truy cập sao cho một cá nhân không thể tự mình thực hiện toàn bộ các bước quan trọng của một hoạt động có khả năng tạo ra sai sót, gian lận, lạm dụng quyền hoặc che giấu hành vi. Trong IAM, SoD được áp dụng bằng cách phân chia vai trò, quyền và trách nhiệm giữa những người hoặc nhóm độc lập.

Ví dụ, một nhân viên có thể tạo yêu cầu cấp quyền truy cập hệ thống, nhưng người đó không nên tự phê duyệt yêu cầu và tự cấp quyền cho chính mình. Một người khác có thẩm quyền cần xem xét mục đích, phạm vi và mức độ phù hợp trước khi nhóm IAM thực hiện cấp quyền. Sau đó, quyền quan trọng cần được rà soát định kỳ bởi chủ sở hữu phù hợp.

SoD không chỉ áp dụng cho quy trình tài chính. Trong quản trị an toàn thông tin, các xung đột có thể xuất hiện khi cùng một người vừa phát triển mã nguồn, vừa phê duyệt thay đổi và triển khai lên môi trường sản xuất; vừa quản trị hệ thống, vừa có quyền xóa nhật ký; vừa quản lý tài khoản, vừa tự phê duyệt quyền đặc quyền; hoặc vừa vận hành kiểm soát, vừa tự xác nhận kiểm soát đó hoạt động hiệu quả.

Mục tiêu của SoD là giảm khả năng một cá nhân có thể tự khởi tạo, thực hiện và che giấu một hành động quan trọng mà không có sự kiểm tra độc lập. Nguyên tắc này không loại bỏ hoàn toàn rủi ro thông đồng hoặc sai sót, nhưng tạo ra các điểm kiểm tra và trách nhiệm rõ ràng.

## 2. Vì sao SoD quan trọng trong IAM?

IAM quản lý danh tính, xác thực và quyền truy cập đến ứng dụng, dữ liệu, hạ tầng và dịch vụ. Nếu một danh tính được cấp quá nhiều quyền hoặc có thể kiểm soát nhiều bước trong cùng quy trình, tổ chức có thể mất khả năng ngăn ngừa và phát hiện hành vi không phù hợp.

SoD giúp tổ chức:

- **Ngăn ngừa lạm dụng quyền:** hạn chế một người tự tạo, tự phê duyệt và tự thực hiện giao dịch nhạy cảm.
- **Giảm gian lận và sai sót:** tạo cơ chế kiểm tra chéo giữa người khởi tạo, người phê duyệt và người thực hiện.
- **Bảo vệ tính toàn vẹn:** giảm khả năng sửa dữ liệu, cấu hình hoặc giao dịch mà không có kiểm tra độc lập.
- **Bảo vệ tính bảo mật:** ngăn một cá nhân tích lũy quyền truy cập rộng hơn nhu cầu công việc.
- **Tăng khả năng truy trách nhiệm:** xác định ai yêu cầu, ai phê duyệt, ai cấp quyền và ai rà soát.
- **Hỗ trợ kiểm toán và tuân thủ:** cung cấp bằng chứng rằng quyền xung đột được ngăn chặn hoặc giám sát.
- **Giảm rủi ro nội bộ:** kiểm soát việc sử dụng quyền hợp lệ cho mục đích không hợp lệ.
- **Tăng chất lượng thiết kế vai trò:** tránh tạo vai trò chứa nhiều quyền không tương thích.

Một hệ thống có MFA, mật khẩu mạnh và nhật ký đầy đủ vẫn có thể có rủi ro SoD. Những biện pháp đó giúp xác minh danh tính và ghi nhận hành động, nhưng không nhất thiết ngăn một người có quyền thực hiện nhiều bước xung đột.

## 3. Các khái niệm nền tảng

### 3.1. Danh tính, tài khoản và quyền

- **Danh tính (identity):** đại diện cho một người, dịch vụ, thiết bị hoặc thực thể cần được quản lý trong tổ chức.
- **Tài khoản (account):** phương tiện kỹ thuật mà danh tính sử dụng để truy cập hệ thống.
- **Quyền (permission):** khả năng thực hiện một hành động cụ thể trên tài nguyên, chẳng hạn đọc, tạo, sửa, xóa, phê duyệt hoặc quản trị.
- **Vai trò (role):** tập hợp quyền được nhóm theo chức năng công việc hoặc trách nhiệm.
- **Quyền đặc quyền (privileged access):** quyền có khả năng thay đổi cấu hình, quản trị hệ thống, truy cập dữ liệu nhạy cảm hoặc kiểm soát hoạt động của người khác.

SoD cần xem xét quyền thực tế được gán cho danh tính, kể cả quyền kế thừa qua nhóm, vai trò, nhóm lồng nhau, quyền tạm thời và tài khoản dùng chung. Chỉ xem tên vai trò trong danh mục có thể bỏ sót tổ hợp quyền xung đột.

### 3.2. Xung đột nhiệm vụ

Xung đột nhiệm vụ xảy ra khi một người hoặc một danh tính có thể thực hiện hai hay nhiều hành động mà khi kết hợp sẽ tạo rủi ro không phù hợp. Xung đột có thể nằm trong một ứng dụng hoặc trải qua nhiều hệ thống.

Ví dụ:

- Tạo nhà cung cấp và phê duyệt thanh toán cho chính nhà cung cấp đó.
- Tạo người dùng và tự phê duyệt quyền quản trị cho tài khoản đó.
- Phát triển phần mềm, phê duyệt phát hành và triển khai lên sản xuất.
- Quản trị hệ thống và có quyền xóa hoặc sửa nhật ký kiểm toán của chính mình.
- Tạo quy tắc kiểm soát truy cập và tự xác nhận quy tắc đáp ứng chính sách.

### 3.3. Độc lập trong kiểm tra

Người kiểm tra cần đủ độc lập với hoạt động được kiểm tra. Nếu một người vừa thực hiện giao dịch vừa xác nhận giao dịch của chính mình, điểm kiểm tra không còn tạo ra sự bảo đảm cần thiết.

Độc lập không nhất thiết có nghĩa là hai người thuộc hai phòng ban khác nhau trong mọi tình huống. Điều quan trọng là người phê duyệt hoặc rà soát không bị chi phối bởi lợi ích của hành động, có thẩm quyền phù hợp và có đủ thông tin để đánh giá.

## 4. Các dạng phân tách nhiệm vụ

### 4.1. Phân tách theo giai đoạn quy trình

Một quy trình thường có thể được chia thành các giai đoạn:

1. Khởi tạo yêu cầu.
2. Xác minh nhu cầu và phạm vi.
3. Phê duyệt.
4. Thực hiện hoặc cấp quyền.
5. Kiểm tra kết quả.
6. Rà soát định kỳ.
7. Thu hồi hoặc kết thúc.

Tùy mức rủi ro, các giai đoạn này nên được phân cho các vai trò độc lập. Ví dụ, người yêu cầu không tự phê duyệt; người cấp quyền không tự quyết định nhu cầu nghiệp vụ; người rà soát không chỉ dựa vào xác nhận của người được cấp quyền.

### 4.2. Phân tách theo chức năng

Phân tách chức năng chia các quyền có mục đích khác nhau, chẳng hạn:

- Quản trị người dùng và quản trị chính sách bảo mật.
- Phát triển phần mềm và triển khai sản xuất.
- Vận hành hệ thống và kiểm toán độc lập.
- Tạo giao dịch và phê duyệt giao dịch.
- Quản lý khóa và sử dụng khóa để thực hiện thao tác nhạy cảm.

### 4.3. Phân tách theo cấp thẩm quyền

Một số hành động cần nhiều cấp phê duyệt hoặc sự đồng thuận của nhiều vai trò. Ví dụ, thay đổi quyền quản trị toàn cục có thể cần chủ sở hữu hệ thống và người có thẩm quyền an toàn thông tin cùng phê duyệt.

Phân tách theo cấp thẩm quyền cần dựa trên mức độ tác động. Không nên yêu cầu nhiều cấp phê duyệt cho mọi thao tác nhỏ vì có thể làm chậm công việc và tạo ra tình trạng phê duyệt hình thức.

### 4.4. Phân tách giữa vận hành và giám sát

Người vận hành kiểm soát không nên là người duy nhất xác nhận kiểm soát đó hoạt động. Ví dụ, quản trị viên hệ thống có thể chịu trách nhiệm cấu hình nhật ký, nhưng việc rà soát tính đầy đủ và khả năng chống sửa đổi của nhật ký cần có vai trò giám sát độc lập.

## 5. SoD tĩnh và SoD động

### 5.1. SoD tĩnh (Static SoD)

SoD tĩnh ngăn một danh tính được gán đồng thời các vai trò hoặc quyền xung đột, bất kể người đó thực hiện giao dịch nào tại thời điểm đó.

Ví dụ, một người không được đồng thời có vai trò “Tạo nhà cung cấp” và “Phê duyệt thanh toán”. Hệ thống IAM hoặc ứng dụng cần phát hiện tổ hợp quyền trước khi cấp và từ chối hoặc chuyển ngoại lệ theo quy trình.

SoD tĩnh phù hợp với xung đột có tính lâu dài, nơi chỉ cần sở hữu đồng thời hai quyền đã tạo ra khả năng lạm dụng đáng kể.

### 5.2. SoD động (Dynamic SoD)

SoD động kiểm soát tổ hợp hành động được thực hiện trong cùng một giao dịch, phiên làm việc hoặc khoảng thời gian. Một người có thể có quyền thực hiện hai nhiệm vụ trong những hoàn cảnh khác nhau, nhưng không được thực hiện cả hai trong cùng một trường hợp.

Ví dụ, một nhân viên có thể tạo yêu cầu hoàn tiền và một người khác phê duyệt yêu cầu đó. Trong tổ chức nhỏ, một người có thể được phép thực hiện cả hai chức năng trong các giao dịch khác nhau, nhưng hệ thống phải ngăn người đó phê duyệt chính yêu cầu do mình tạo.

SoD động thường cần được thực thi trong ứng dụng nghiệp vụ vì IAM tập trung có thể không hiểu ngữ cảnh của từng giao dịch.

### 5.3. So sánh

| Tiêu chí | SoD tĩnh | SoD động |
|---|---|---|
| Đối tượng kiểm soát | Tổ hợp quyền hoặc vai trò được gán | Tổ hợp hành động trong giao dịch/phiên |
| Thời điểm kiểm tra | Khi yêu cầu hoặc cấp quyền | Khi thực hiện hành động |
| Ví dụ | Không cho một người có đồng thời quyền tạo nhà cung cấp và phê duyệt thanh toán | Không cho người tạo giao dịch tự phê duyệt chính giao dịch đó |
| Nơi thực thi | IAM, IGA hoặc cơ chế quản lý vai trò | Ứng dụng nghiệp vụ, workflow hoặc hệ thống giao dịch |
| Hạn chế | Có thể không nhận biết ngữ cảnh của giao dịch | Cần dữ liệu định danh và kiểm soát nhất quán trong từng ứng dụng |

Một chương trình SoD trưởng thành thường kết hợp cả hai. SoD tĩnh hạn chế khả năng tích lũy quyền xung đột; SoD động kiểm soát việc sử dụng quyền trong ngữ cảnh cụ thể.

## 6. SoD phòng ngừa và SoD phát hiện

### 6.1. Kiểm soát phòng ngừa

Kiểm soát phòng ngừa ngăn xung đột xuất hiện hoặc ngăn hành động không phù hợp trước khi hoàn tất. Ví dụ:

- Ma trận xung đột được kiểm tra trước khi cấp vai trò.
- Workflow yêu cầu người phê duyệt độc lập với người yêu cầu.
- Hệ thống từ chối giao dịch nếu người tạo trùng người phê duyệt.
- Quyền đặc quyền chỉ được cấp tạm thời sau phê duyệt.
- Tài khoản quản trị không được phép sửa hoặc xóa nhật ký bảo mật.

### 6.2. Kiểm soát phát hiện

Kiểm soát phát hiện tìm ra xung đột hoặc hành động không phù hợp sau khi quyền đã được cấp hoặc giao dịch đã diễn ra. Ví dụ:

- Rà soát quyền định kỳ.
- Phân tích nhật ký để tìm người thực hiện và phê duyệt cùng một giao dịch.
- Báo cáo tổ hợp vai trò xung đột.
- Giám sát việc sử dụng quyền khẩn cấp.
- Kiểm tra độc lập các thay đổi trên môi trường sản xuất.

### 6.3. Khi nào cần kết hợp?

Với quyền có tác động rất lớn, nên ưu tiên phòng ngừa và bổ sung giám sát phát hiện. Nếu hệ thống cũ chưa hỗ trợ ngăn xung đột, kiểm soát phát hiện có thể là biện pháp bù đắp tạm thời, nhưng cần xác định tần suất, người rà soát, tiêu chí cảnh báo và cách xử lý phát hiện.

Không nên xem báo cáo phát hiện là kiểm soát hiệu quả nếu không có người chịu trách nhiệm xem xét và xử lý ngoại lệ. Một báo cáo được tạo tự động nhưng không được đọc không làm giảm rủi ro.

## 7. Nhận diện xung đột SoD trong quy trình

Để xác định xung đột, cần hiểu quy trình nghiệp vụ và các quyền kỹ thuật hỗ trợ quy trình đó. Không nên bắt đầu chỉ bằng danh sách vai trò hiện có vì vai trò có thể được thiết kế sai hoặc không phản ánh công việc thực tế.

### 7.1. Phân tích quy trình từ đầu đến cuối

Với mỗi quy trình, ghi nhận:

- Các bước và giao dịch quan trọng.
- Người hoặc vai trò khởi tạo.
- Người kiểm tra và phê duyệt.
- Người thực hiện thay đổi trên hệ thống.
- Người đối soát hoặc rà soát kết quả.
- Dữ liệu, tài sản và giá trị có thể bị ảnh hưởng.
- Cách phát hiện và xử lý sai lệch.

### 7.2. Xác định hành động nhạy cảm

Hành động nhạy cảm thường bao gồm tạo, sửa, xóa, phê duyệt, phát hành, cấp quyền, thay đổi cấu hình, quản lý khóa, truy cập dữ liệu hàng loạt hoặc tắt kiểm soát.

### 7.3. Xác định tổ hợp có thể tạo rủi ro

Xem xét liệu một cá nhân có thể:

- Tạo một đối tượng rồi tự phê duyệt đối tượng đó.
- Thay đổi dữ liệu rồi tự xác nhận kết quả.
- Thực hiện giao dịch rồi sửa bằng chứng về giao dịch.
- Cấp quyền cho chính mình hoặc người khác mà không có kiểm tra.
- Tắt kiểm soát hoặc cảnh báo trước khi thực hiện hành động.
- Quản trị môi trường sản xuất và thay đổi nhật ký để che giấu thao tác.

### 7.4. Xem xét quyền kế thừa

Quyền xung đột có thể đến từ vai trò trực tiếp, nhóm, nhóm lồng nhau, quyền kế thừa từ thư mục, nhóm quản trị, quyền mặc định hoặc tài khoản dùng chung. Cần phân tích quyền hiệu lực (effective access), không chỉ quyền được gán trực tiếp.

### 7.5. Xem xét tài khoản phi con người

Tài khoản dịch vụ, tài khoản tự động hóa, API key và danh tính workload cũng có thể tạo xung đột. Ví dụ, một pipeline vừa có quyền phê duyệt thay đổi vừa có quyền triển khai sản xuất có thể bỏ qua điểm kiểm tra độc lập. Cần xác định chủ sở hữu, mục đích, quyền, bí mật xác thực và cơ chế giám sát.

## 8. Ma trận xung đột SoD

Ma trận xung đột (SoD conflict matrix) mô tả các quyền hoặc nhiệm vụ không nên được một danh tính nắm giữ đồng thời. Ma trận giúp chuyển nguyên tắc quản trị thành quy tắc có thể triển khai và kiểm tra.

### 8.1. Ví dụ ma trận xung đột

| Quyền/nhiệm vụ A | Quyền/nhiệm vụ B | Rủi ro khi kết hợp | Kiểm soát tham khảo |
|---|---|---|---|
| Tạo nhà cung cấp | Phê duyệt thanh toán | Tạo nhà cung cấp giả và tự chuyển tiền | Phê duyệt độc lập, đối soát và cảnh báo giao dịch |
| Tạo yêu cầu mua hàng | Phê duyệt yêu cầu của chính mình | Tự tạo nhu cầu và tự cho phép chi tiêu | Người phê duyệt độc lập theo hạn mức |
| Tạo tài khoản người dùng | Phê duyệt quyền cho tài khoản đó | Tự cấp quyền hoặc tạo tài khoản không được kiểm soát | Workflow tách người yêu cầu và người phê duyệt |
| Quản trị IAM | Rà soát quyền của chính mình | Tự xác nhận quyền đặc quyền là phù hợp | Chủ sở hữu hệ thống hoặc người rà soát độc lập |
| Phát triển mã nguồn | Triển khai mã lên sản xuất | Đưa mã chưa được kiểm tra vào môi trường trọng yếu | CI/CD có phê duyệt và kiểm soát phát hành độc lập |
| Quản trị hệ thống | Xóa/sửa nhật ký kiểm toán | Che giấu hành động quản trị | Gửi log đến kho độc lập, hạn chế quyền sửa |
| Tạo giao dịch | Phê duyệt cùng giao dịch | Gian lận hoặc sai sót không được kiểm tra | SoD động ở tầng giao dịch |
| Quản lý khóa | Tự sử dụng khóa để giải mã dữ liệu nhạy cảm | Truy cập dữ liệu không được giám sát | Phê duyệt kép, HSM và log độc lập |
| Cấu hình kiểm soát | Tự kiểm thử và xác nhận kiểm soát | Tự đánh giá công việc của mình | Kiểm thử độc lập hoặc rà soát chéo |
| Quản lý bản sao lưu | Xóa bản sao và phê duyệt xóa | Làm mất khả năng phục hồi | Phê duyệt kép, immutable backup và giám sát |

Ma trận trên là ví dụ. Tổ chức cần xác định xung đột dựa trên quy trình, mức độ tác động, quyền thực tế và khả năng phát hiện. Không nên sao chép nguyên mẫu mà không kiểm tra tên quyền và cách vận hành trong hệ thống của mình.

### 8.2. Mức độ xung đột

Có thể phân loại xung đột theo mức:

- **Nghiêm trọng:** tổ hợp quyền có thể tạo hoặc che giấu tác động lớn đến tài chính, dữ liệu nhạy cảm, hệ thống trọng yếu hoặc kiểm soát bảo mật.
- **Cao:** tổ hợp quyền có khả năng gây tác động đáng kể nhưng có một số kiểm soát độc lập hạn chế rủi ro.
- **Trung bình:** có xung đột nhưng phạm vi, khả năng lạm dụng hoặc tác động được giới hạn.
- **Thấp:** xung đột có tác động hạn chế và có kiểm soát phù hợp.

Định nghĩa mức độ cần được tổ chức phê duyệt và áp dụng nhất quán. Mức độ không nên chỉ dựa trên tên vai trò; cần xét phạm vi dữ liệu, quyền thực thi, giá trị giao dịch, khả năng che giấu và kiểm soát bù đắp.

### 8.3. Quy tắc xung đột nhiều hơn hai quyền

Một số rủi ro chỉ xuất hiện khi kết hợp ba hoặc nhiều quyền. Ví dụ, một người có thể không tự tạo và phê duyệt giao dịch cùng lúc, nhưng nếu họ có quyền tạo giao dịch, thay đổi người thụ hưởng và xóa nhật ký, họ vẫn có thể tạo rủi ro tổng hợp. Ma trận cần hỗ trợ quy tắc tổ hợp phức hợp khi quy trình yêu cầu.

## 9. Thiết kế vai trò theo nguyên tắc SoD

Vai trò nên được thiết kế theo công việc và trách nhiệm, với quyền tối thiểu cần thiết. Nếu một vai trò chứa quá nhiều quyền, việc phân tách ở cấp người dùng có thể không còn hiệu quả.

### 9.1. Phân tích công việc trước khi tạo vai trò

Xác định nhiệm vụ, dữ liệu, ứng dụng, hành động và thẩm quyền của từng nhóm công việc. Phân biệt nhiệm vụ thực hiện, nhiệm vụ phê duyệt và nhiệm vụ giám sát.

### 9.2. Xây dựng vai trò theo chức năng

Nhóm quyền liên quan thành vai trò có phạm vi rõ ràng. Tránh tạo vai trò “siêu người dùng” chỉ vì thuận tiện cấp quyền. Với quyền đặc quyền, tách vai trò quản trị theo nền tảng hoặc nhiệm vụ khi có thể.

### 9.3. Kiểm tra tổ hợp vai trò

Trước khi gán vai trò, kiểm tra tổ hợp với ma trận SoD. Nếu một người cần nhiều vai trò, cần đánh giá xem có xung đột không, có thể tách nhiệm vụ hay dùng quyền tạm thời không.

### 9.4. Tách vai trò kỹ thuật và nghiệp vụ

Người quản trị kỹ thuật có thể quản lý cấu hình hệ thống nhưng không nhất thiết được quyền phê duyệt giao dịch nghiệp vụ. Người phê duyệt nghiệp vụ không nên có quyền sửa cấu hình kỹ thuật để bỏ qua kiểm soát.

### 9.5. Kiểm soát vai trò kế thừa và nhóm lồng nhau

Cần kiểm tra quyền hiệu lực sau khi áp dụng kế thừa. Hai vai trò riêng lẻ có thể không xung đột, nhưng một nhóm lồng nhau hoặc vai trò mặc định có thể bổ sung quyền khiến tổ hợp trở nên không phù hợp.

## 10. SoD trong vòng đời danh tính

SoD cần được áp dụng xuyên suốt Joiner-Mover-Leaver (JML), không chỉ ở thời điểm cấp quyền ban đầu.

### 10.1. Joiner - nhân sự mới

Khi tạo danh tính mới, quyền cần dựa trên vai trò công việc đã được xác định. Quy trình cần kiểm tra:

- Người yêu cầu và người phê duyệt có độc lập không?
- Vai trò mặc định có chứa quyền xung đột không?
- Quyền đặc quyền có được cấp riêng và có thời hạn không?
- Có tài khoản hoặc quyền kế thừa từ mẫu người dùng không phù hợp không?

### 10.2. Mover - thay đổi vị trí

Khi nhân sự chuyển nhóm hoặc thay đổi trách nhiệm, quyền cũ cần được rà soát và thu hồi trước hoặc đồng thời với việc cấp quyền mới. Nếu chỉ cộng quyền mới mà không loại bỏ quyền cũ, người dùng có thể tích lũy tổ hợp xung đột.

Ví dụ, nhân viên chuyển từ vai trò phát triển sang vận hành có thể vẫn giữ quyền ghi mã nguồn và triển khai sản xuất. Quy trình chuyển vị trí cần đánh giá cả quyền cũ, quyền mới và xung đột phát sinh khi kết hợp.

### 10.3. Leaver - nhân sự rời tổ chức

Khi nhân sự rời tổ chức, cần thu hồi quyền, vô hiệu hóa tài khoản, thu hồi token và khóa, chuyển giao tài khoản dịch vụ thuộc quyền quản lý và xử lý quyền khẩn cấp. Việc không thu hồi đúng hạn có thể để lại danh tính không còn chủ sở hữu nhưng vẫn có quyền thực hiện hành động xung đột.

### 10.4. Rà soát định kỳ

Chủ sở hữu cần rà soát quyền hiệu lực, tổ hợp xung đột, quyền không sử dụng và ngoại lệ còn hiệu lực. Tần suất nên dựa trên mức độ rủi ro, ví dụ quyền đặc quyền và hệ thống trọng yếu cần rà soát thường xuyên hơn quyền đọc dữ liệu ít nhạy cảm.

## 11. SoD trong quản trị quyền đặc quyền

Quyền đặc quyền có thể thay đổi cấu hình, tạo tài khoản, đọc dữ liệu nhạy cảm, tắt kiểm soát hoặc ảnh hưởng nhiều hệ thống. Vì vậy, SoD đối với quyền đặc quyền cần được thiết kế chặt chẽ.

### 11.1. Tách quản trị và sử dụng thông thường

Quản trị viên nên dùng tài khoản riêng cho công việc thường ngày và công việc đặc quyền. Tài khoản đặc quyền cần được kiểm soát, giám sát và chỉ sử dụng cho nhiệm vụ được phê duyệt.

### 11.2. Tách cấp quyền khỏi phê duyệt

Người quản trị IAM hoặc PAM thực hiện cấp quyền theo yêu cầu đã được phê duyệt; họ không nên tự phê duyệt quyền cho chính mình. Thay đổi vai trò quản trị quan trọng cần có phê duyệt độc lập và bằng chứng.

### 11.3. Giám sát độc lập

Nhật ký hoạt động đặc quyền cần được chuyển đến hệ thống hoặc kho mà quản trị viên được giám sát không thể tự ý sửa hoặc xóa. Người rà soát cần có quyền xem log nhưng không có quyền thay đổi bằng chứng.

### 11.4. Just-in-Time và quyền tạm thời

Just-in-Time (JIT) cấp quyền đặc quyền trong thời gian cần thiết, sau khi đáp ứng điều kiện phê duyệt. Hết thời hạn, quyền tự động bị thu hồi. JIT giảm thời gian tồn tại của quyền nhưng vẫn cần kiểm tra SoD trong lúc cấp và giám sát phiên sử dụng.

### 11.5. Break-glass và truy cập khẩn cấp

Tài khoản break-glass được dùng khi cơ chế truy cập thông thường không khả dụng hoặc có tình huống khẩn cấp. Quyền này cần được bảo vệ, giới hạn người giữ thông tin xác thực, ghi nhận lý do sử dụng, cảnh báo ngay và hậu kiểm độc lập. Người sử dụng break-glass không nên tự phê duyệt hoặc tự đóng hồ sơ rà soát phiên của mình.

## 12. SoD cho tài khoản dịch vụ và tự động hóa

Tài khoản dịch vụ, API key, workload identity và pipeline tự động không phải con người nhưng vẫn có thể thực hiện hành động nhạy cảm. Nếu một pipeline có quyền thay đổi mã, phê duyệt phát hành và triển khai sản xuất, quy trình có thể thiếu điểm kiểm tra độc lập dù không có người trực tiếp thực hiện từng bước.

Các nguyên tắc cần áp dụng:

- Mỗi tài khoản dịch vụ có chủ sở hữu và mục đích cụ thể.
- Quyền chỉ giới hạn ở tác vụ cần thiết.
- Tách danh tính dùng để xây dựng, kiểm thử, phê duyệt và triển khai.
- Bí mật xác thực được lưu trong kho quản lý bí mật, có luân chuyển và thu hồi.
- Thay đổi pipeline hoặc quyền cần phê duyệt độc lập.
- Log của tác vụ tự động được bảo vệ và liên kết với phiên bản, người khởi tạo.
- Tài khoản không còn sử dụng phải được vô hiệu hóa và thu hồi quyền.
- Quyền của workload được cấp ngắn hạn hoặc theo phiên khi nền tảng hỗ trợ.

Không nên dùng một tài khoản dịch vụ dùng chung cho nhiều ứng dụng nếu việc đó làm mất khả năng xác định chủ sở hữu và truy vết hành động. Nếu buộc phải dùng danh tính kỹ thuật chung, cần có cơ chế gắn từng hành động với tác vụ, pipeline hoặc người khởi tạo.

## 13. Thực thi SoD trong hệ thống IAM và ứng dụng

### 13.1. Quản trị danh tính và quyền (IGA)

Giải pháp Identity Governance and Administration (IGA) có thể quản lý yêu cầu quyền, workflow phê duyệt, chứng nhận quyền, phân tích xung đột và báo cáo ngoại lệ. Quy tắc SoD cần được cấu hình dựa trên ma trận đã được chủ sở hữu nghiệp vụ và an toàn thông tin phê duyệt.

### 13.2. Role-Based Access Control (RBAC)

RBAC gán quyền thông qua vai trò. SoD có thể được kiểm tra ở cấp vai trò bằng cách xác định các cặp hoặc tổ hợp vai trò không được gán đồng thời cho cùng danh tính.

### 13.3. Attribute-Based Access Control (ABAC)

ABAC quyết định truy cập dựa trên thuộc tính như danh tính, thiết bị, vị trí, thời gian, mức phân loại dữ liệu và ngữ cảnh. ABAC có thể hỗ trợ điều kiện sử dụng quyền, nhưng cần quy tắc rõ để không tạo ra ngoại lệ không kiểm soát. SoD vẫn cần được xem xét ở cấp tổ hợp trách nhiệm và giao dịch.

### 13.4. Privileged Access Management (PAM)

PAM hỗ trợ quản lý tài khoản đặc quyền, cấp quyền tạm thời, lưu thông tin xác thực, kiểm soát phiên và ghi nhật ký. PAM giúp thực thi một số kiểm soát SoD nhưng không tự xác định được mọi xung đột nghiệp vụ; cần liên kết với quy trình phê duyệt và ma trận quyền.

### 13.5. Kiểm soát tại ứng dụng

Ứng dụng nghiệp vụ cần thực thi SoD động nếu xung đột phụ thuộc vào giao dịch. IAM tập trung có thể ngăn gán vai trò xung đột nhưng không phải lúc nào cũng biết một người đang phê duyệt chính giao dịch do họ tạo.

### 13.6. Nguồn dữ liệu quyền hiệu lực

Để phát hiện xung đột, tổ chức cần tổng hợp quyền từ:

- Tài khoản trực tiếp và nhóm người dùng.
- Nhóm lồng nhau và quyền kế thừa.
- Vai trò ứng dụng và quyền cục bộ.
- Quyền quản trị nền tảng và hệ điều hành.
- Quyền tạm thời và quyền khẩn cấp.
- Tài khoản dịch vụ và danh tính workload.
- Quyền được cấp qua nhà cung cấp hoặc bên thứ ba.

Nếu dữ liệu quyền không đầy đủ hoặc đồng bộ chậm, kết quả phân tích SoD có thể bỏ sót xung đột. Cần ghi nhận nguồn, thời điểm đồng bộ và giới hạn bao phủ.

## 14. Quy trình quản lý SoD

### Bước 1: Xác định phạm vi

Chọn quy trình, hệ thống, dữ liệu và nhóm danh tính cần áp dụng SoD. Ưu tiên quy trình có giao dịch giá trị cao, dữ liệu nhạy cảm, quyền đặc quyền hoặc khả năng gây tác động lớn.

### Bước 2: Lập bản đồ quy trình và nhiệm vụ

Mô tả các bước, hành động, người thực hiện, người phê duyệt, người giám sát và bằng chứng. Xác định nơi một người có thể tự khởi tạo, thực hiện và che giấu hành động.

### Bước 3: Nhận diện quyền và vai trò

Thu thập quyền thực tế từ IAM, ứng dụng, hạ tầng, nhóm và tài khoản đặc quyền. Ánh xạ quyền kỹ thuật với nhiệm vụ nghiệp vụ.

### Bước 4: Xác định xung đột

Xây dựng ma trận các cặp hoặc tổ hợp quyền không tương thích. Ghi rõ kịch bản rủi ro, tác động, mức độ và căn cứ.

### Bước 5: Phê duyệt ma trận

Chủ sở hữu quy trình, chủ sở hữu hệ thống, IAM và an toàn thông tin rà soát. Pháp chế, tuân thủ hoặc kiểm soát nội bộ tham gia khi có nghĩa vụ đặc thù.

### Bước 6: Thiết kế vai trò và quy tắc

Tách vai trò, giới hạn quyền, xác định workflow phê duyệt và quy tắc kiểm tra trước khi cấp quyền. Đưa SoD tĩnh vào IGA/IAM và SoD động vào ứng dụng khi cần.

### Bước 7: Phân tích quyền hiện có

Chạy phân tích trên quyền hiệu lực để tìm xung đột đang tồn tại. Phân biệt xung đột thực tế, xung đột tiềm tàng và kết quả sai do dữ liệu quyền chưa đầy đủ.

### Bước 8: Xử lý xung đột

Thu hồi quyền không cần thiết, tách nhiệm vụ, thay đổi vai trò hoặc áp dụng kiểm soát bù đắp được phê duyệt. Không để ngoại lệ không có chủ sở hữu hoặc thời hạn.

### Bước 9: Giám sát và rà soát

Theo dõi yêu cầu mới, thay đổi vai trò, quyền tạm thời, giao dịch nhạy cảm và ngoại lệ. Rà soát định kỳ để phát hiện quyền tích lũy hoặc thay đổi quy trình.

### Bước 10: Cải tiến

Phân tích xung đột lặp lại, phát hiện kiểm toán, sự cố và thay đổi công nghệ. Cập nhật ma trận, vai trò, workflow và hướng dẫn người dùng.

~~~mermaid
flowchart TD
    A[Xác định phạm vi và quy trình] --> B[Lập bản đồ nhiệm vụ]
    B --> C[Thu thập quyền hiệu lực]
    C --> D[Nhận diện tổ hợp xung đột]
    D --> E[Phê duyệt ma trận SoD]
    E --> F[Thiết kế vai trò và quy tắc]
    F --> G[Phân tích quyền hiện có]
    G --> H{Có xung đột?}
    H -->|Có| I[Thu hồi, tách quyền hoặc ngoại lệ]
    H -->|Không| J[Cho phép theo workflow]
    I --> K[Giám sát và rà soát]
    J --> K
    K --> L[Cập nhật ma trận và cải tiến]
~~~

## 15. Quy trình yêu cầu và phê duyệt quyền có SoD

Một quy trình cấp quyền nên bảo đảm các bước có trách nhiệm và dấu vết rõ ràng.

| Giai đoạn | Vai trò chính | Kiểm soát SoD |
|---|---|---|
| Yêu cầu | Người dùng hoặc quản lý trực tiếp | Người yêu cầu nêu mục đích và phạm vi; không tự phê duyệt |
| Xác nhận nhu cầu | Chủ sở hữu dữ liệu/dịch vụ | Xác nhận quyền phù hợp với công việc và mức độ nhạy cảm |
| Kiểm tra xung đột | IAM/IGA hoặc cơ chế chính sách | Phát hiện tổ hợp quyền xung đột trước khi cấp |
| Phê duyệt rủi ro | Người có thẩm quyền | Người phê duyệt độc lập với người yêu cầu và người cấp quyền |
| Cấp quyền | Nhóm IAM/vận hành | Chỉ cấp đúng phạm vi đã duyệt, lưu dấu vết thực hiện |
| Xác minh | Chủ sở hữu hoặc kiểm soát độc lập | Kiểm tra quyền thực tế và điều kiện đã được đáp ứng |
| Rà soát | Chủ sở hữu quyền | Xác nhận quyền còn cần thiết và không tạo xung đột mới |
| Thu hồi | IAM/vận hành | Thu hồi đúng hạn, lưu bằng chứng và xử lý quyền kế thừa |

Không phải yêu cầu nào cũng cần tất cả vai trò ở một cấp riêng biệt. Tổ chức có thể gộp một số bước đối với quyền rủi ro thấp, nhưng các hành động nhạy cảm cần duy trì tính độc lập phù hợp.

## 16. Xử lý xung đột và ngoại lệ SoD

Không phải mọi xung đột đều có thể loại bỏ hoàn toàn. Tổ chức nhỏ có thể thiếu nhân sự để tách mọi nhiệm vụ; hệ thống cũ có thể không hỗ trợ quy tắc; hoặc một vai trò chuyên môn có thể cần quyền rộng để xử lý sự cố. Khi đó, ngoại lệ phải được quản lý có kiểm soát.

### 16.1. Thứ tự ưu tiên xử lý

1. **Loại bỏ quyền không cần thiết:** thu hồi quyền dư thừa hoặc không còn phù hợp.
2. **Tách nhiệm vụ:** chuyển một phần công việc hoặc quyền cho người độc lập.
3. **Thiết kế lại vai trò:** tách quyền thành các vai trò riêng và kiểm tra tổ hợp.
4. **Giới hạn theo thời gian/ngữ cảnh:** dùng JIT, quyền theo phiên hoặc SoD động.
5. **Áp dụng kiểm soát bù đắp:** giám sát độc lập, phê duyệt kép, đối soát hoặc hậu kiểm.
6. **Chấp nhận rủi ro có điều kiện:** chỉ khi biện pháp khác không khả thi và người có thẩm quyền chấp thuận.

### 16.2. Thành phần của một ngoại lệ

| Trường | Nội dung |
|---|---|
| Mã ngoại lệ | Định danh duy nhất |
| Danh tính và vai trò | Người hoặc tài khoản có xung đột |
| Quyền xung đột | Các quyền/nhiệm vụ tạo ra xung đột |
| Lý do nghiệp vụ | Vì sao cần duy trì tổ hợp quyền |
| Kịch bản rủi ro | Hành động có thể xảy ra và hậu quả |
| Kiểm soát bù đắp | Cách phát hiện/ngăn chặn và bằng chứng |
| Người phê duyệt | Người có thẩm quyền chấp nhận rủi ro |
| Chủ sở hữu theo dõi | Người chịu trách nhiệm giám sát ngoại lệ |
| Thời hạn | Ngày bắt đầu, ngày hết hạn và mốc rà soát |
| Điều kiện đóng | Quyền được tách/thu hồi hoặc kiểm soát thay thế được triển khai |
| Trạng thái | Đề xuất, được duyệt, đang theo dõi, quá hạn hoặc đã đóng |

### 16.3. Kiểm soát bù đắp phải có hiệu lực

Một kiểm soát bù đắp cần:

- Nhắm trực tiếp vào rủi ro do xung đột tạo ra.
- Có người thực hiện độc lập với hành động cần giám sát.
- Có tần suất phù hợp với mức độ và tốc độ phát sinh giao dịch.
- Có nguồn dữ liệu đầy đủ và đáng tin cậy.
- Có tiêu chí rõ để xác định bất thường.
- Có quy trình xử lý và chuyển cấp.
- Có bằng chứng về việc rà soát và kết quả.

Ví dụ, nếu một nhân viên vừa tạo vừa xử lý giao dịch do quy mô nhóm nhỏ, người quản lý độc lập có thể rà soát toàn bộ giao dịch của nhân viên đó vào cuối ngày, đối chiếu với chứng từ và phê duyệt. Nếu chỉ kiểm tra ngẫu nhiên hàng quý trong khi giao dịch có thể gây thiệt hại ngay, kiểm soát có thể không đủ kịp thời.

### 16.4. Không dùng ngoại lệ vô thời hạn

Ngoại lệ cần ngày hết hạn và được rà soát lại khi vai trò, nhiệm vụ, hệ thống hoặc mức rủi ro thay đổi. Nếu ngoại lệ liên tục được gia hạn, cần đánh giá lại thiết kế tổ chức và khả năng tự động hóa để loại bỏ nguyên nhân gốc.

## 17. Rà soát quyền và chứng nhận truy cập

Access review hoặc access certification là hoạt động để chủ sở hữu xác nhận quyền đang được cấp có còn cần thiết, phù hợp và không tạo xung đột không thể chấp nhận hay không.

Một đợt rà soát SoD nên kiểm tra:

- Người dùng còn làm công việc tương ứng không?
- Vai trò và quyền có đúng phạm vi nhiệm vụ không?
- Có quyền xung đột mới do thay đổi vị trí hoặc dự án không?
- Có tài khoản không hoạt động hoặc không rõ chủ sở hữu không?
- Quyền đặc quyền có còn cần thiết không?
- Ngoại lệ có còn lý do, phê duyệt và kiểm soát bù đắp không?
- Bằng chứng rà soát có phản ánh quyết định thực tế không?

### 17.1. Rà soát theo rủi ro

Quyền quản trị, quyền phê duyệt giao dịch giá trị cao và quyền truy cập dữ liệu nhạy cảm nên được rà soát thường xuyên hơn. Quyền đọc thông tin ít nhạy cảm có thể áp dụng chu kỳ dài hơn nếu rủi ro cho phép.

### 17.2. Người rà soát phải hiểu quyền

Không nên gửi danh sách mã quyền khó hiểu rồi yêu cầu quản lý bấm “giữ” hoặc “thu hồi”. Cần mô tả chức năng, hệ thống, dữ liệu, mức rủi ro và xung đột có thể phát sinh để người rà soát đưa ra quyết định có căn cứ.

### 17.3. Theo dõi hành động sau rà soát

Quyết định thu hồi cần được thực hiện và xác minh. Trạng thái “đã rà soát” không đồng nghĩa quyền đã được thu hồi. Cần liên kết quyết định với ticket, nhật ký thay đổi và trạng thái quyền hiệu lực.

## 18. Giám sát giao dịch và phát hiện vi phạm SoD

Một số xung đột chỉ có thể phát hiện qua hành vi thực tế. Tổ chức có thể phân tích log và dữ liệu giao dịch để tìm:

- Cùng một người tạo và phê duyệt một giao dịch.
- Người cấp quyền cũng là người được cấp quyền.
- Tài khoản đặc quyền thực hiện hành động ngoài cửa sổ được phê duyệt.
- Người triển khai thay đổi cũng tự phê duyệt thay đổi.
- Người quản trị sửa hoặc xóa log liên quan đến hoạt động của mình.
- Tài khoản dịch vụ thực hiện hành động vượt quá nhiệm vụ được giao.
- Một người sử dụng nhiều tài khoản để né quy tắc SoD.

### 18.1. Liên kết danh tính qua nhiều tài khoản

Một cá nhân có thể dùng tài khoản thường, tài khoản quản trị, tài khoản nhà thầu hoặc tài khoản khẩn cấp. Nếu hệ thống phân tích chỉ xem từng tài khoản riêng lẻ, có thể bỏ sót xung đột. Cần có cơ chế liên kết danh tính với tài khoản, nhưng vẫn bảo vệ thông tin xác thực và dữ liệu cá nhân.

### 18.2. Giám sát và cảnh báo

Quy tắc phát hiện cần nêu rõ hành động, người thực hiện, người phê duyệt, đối tượng, thời gian và mức độ. Cảnh báo cần được chuyển đến nhóm độc lập có trách nhiệm điều tra. Cần xác định cách xử lý dương tính giả, trường hợp hợp lệ và hành vi đáng ngờ.

### 18.3. Điều tra và xử lý

Khi phát hiện vi phạm SoD, cần:

1. Bảo toàn log và bằng chứng liên quan.
2. Xác định danh tính thực, tài khoản, quyền và giao dịch.
3. Kiểm tra phê duyệt, ngoại lệ và mục đích nghiệp vụ.
4. Đánh giá tác động và khả năng có hành vi lạm dụng.
5. Thu hồi hoặc giới hạn quyền nếu cần theo quy trình.
6. Chuyển cấp cho chủ sở hữu rủi ro, an toàn thông tin hoặc điều tra nội bộ.
7. Ghi nhận nguyên nhân, hành động khắc phục và bài học.

Không nên kết luận gian lận chỉ từ việc một người có tổ hợp quyền xung đột. Xung đột là điều kiện rủi ro; cần điều tra bằng chứng hành vi trước khi đưa ra kết luận về ý định hoặc vi phạm.

## 19. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Chủ sở hữu quy trình nghiệp vụ | Xác định nhiệm vụ, hành động nhạy cảm và xung đột trong quy trình |
| Chủ sở hữu hệ thống/dữ liệu | Xác nhận quyền, phạm vi truy cập và mức độ tác động |
| Chủ sở hữu vai trò | Duy trì định nghĩa vai trò, quyền và điều kiện gán |
| IAM/IGA | Vận hành workflow, kiểm tra xung đột, cấp/thu hồi quyền và báo cáo |
| An toàn thông tin | Xây dựng nguyên tắc, tiêu chí rủi ro và giám sát kiểm soát bảo mật |
| Quản lý trực tiếp | Xác nhận nhu cầu công việc và rà soát quyền của nhân viên |
| Người phê duyệt | Đưa ra quyết định độc lập, đúng thẩm quyền và có căn cứ |
| Nhóm vận hành | Thực hiện thay đổi quyền theo yêu cầu được phê duyệt |
| Quản lý rủi ro/tuân thủ | Theo dõi ngoại lệ, khẩu vị và nghĩa vụ áp dụng |
| Kiểm toán nội bộ | Đánh giá độc lập thiết kế và hiệu lực SoD |

Không nên để nhóm IAM tự quyết định toàn bộ xung đột nghiệp vụ nếu họ không sở hữu quy trình. IAM cung cấp cơ chế và dữ liệu kỹ thuật; chủ sở hữu nghiệp vụ xác định nhiệm vụ không tương thích; an toàn thông tin và quản lý rủi ro hỗ trợ đánh giá tác động.

## 20. Chỉ số theo dõi hiệu lực SoD

Chỉ số giúp tổ chức đánh giá mức độ bao phủ, tốc độ xử lý và chất lượng kiểm soát.

| Chỉ số | Ý nghĩa | Lưu ý diễn giải |
|---|---|---|
| Số tổ hợp xung đột đang tồn tại | Quy mô xung đột quyền hiện tại | Phân loại theo mức độ, hệ thống và chủ sở hữu |
| Tỷ lệ xung đột nghiêm trọng có biện pháp xử lý | Mức độ xử lý rủi ro ưu tiên | Kiểm tra biện pháp đã triển khai và có hiệu lực |
| Tỷ lệ yêu cầu quyền được kiểm tra SoD trước cấp | Mức bao phủ phòng ngừa | Đối chiếu log yêu cầu với kết quả cấp quyền |
| Số ngoại lệ còn hiệu lực và quá hạn | Rủi ro được chấp nhận có điều kiện | Theo dõi chủ sở hữu, thời hạn và bằng chứng |
| Thời gian xử lý xung đột | Tốc độ khắc phục | Phân tích theo mức độ và nguyên nhân |
| Tỷ lệ quyền đặc quyền được rà soát đúng hạn | Hiệu lực giám sát quyền nhạy cảm | Kiểm tra cả kết quả thu hồi |
| Số vi phạm SoD trong giao dịch | Hành động thực tế vượt quy tắc | Phân biệt lỗi quy trình, cấu hình và hành vi đáng ngờ |
| Tỷ lệ quyết định rà soát được thực hiện | Mức độ hoàn tất sau chứng nhận | Đối chiếu quyết định với quyền hiệu lực |
| Số tài khoản không rõ chủ sở hữu | Khoảng trống trách nhiệm | Ưu tiên tài khoản có quyền cao |
| Tỷ lệ quy tắc SoD có chủ sở hữu và ngày rà soát | Chất lượng quản trị ma trận | Quy tắc lỗi thời có thể tạo cảnh báo sai hoặc bỏ sót |

Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, kỳ đo, người chịu trách nhiệm và ngưỡng chuyển cấp. Số lượng xung đột tăng có thể do tổ chức mở rộng phạm vi phát hiện tốt hơn; cần xem cùng mức độ, thời gian tồn tại và hiệu quả xử lý.

## 21. Hồ sơ và bằng chứng cần lưu

Một chương trình SoD cần có bằng chứng để chứng minh quy tắc được thiết kế, triển khai, vận hành và rà soát.

- Chính sách SoD và nguyên tắc phân tách nhiệm vụ.
- Sơ đồ quy trình và danh sách nhiệm vụ nhạy cảm.
- Ma trận xung đột, định nghĩa mức độ và người phê duyệt.
- Danh mục vai trò, quyền và ánh xạ quyền với nhiệm vụ.
- Kết quả phân tích quyền hiệu lực và nguồn dữ liệu.
- Hồ sơ yêu cầu, phê duyệt, cấp và thu hồi quyền.
- Kết quả access review và bằng chứng thực hiện quyết định.
- Hồ sơ ngoại lệ, kiểm soát bù đắp và quyết định chấp nhận rủi ro.
- Log giao dịch, cảnh báo và kết quả điều tra.
- Bằng chứng kiểm thử quy tắc SoD trong IAM và ứng dụng.
- Lịch sử thay đổi ma trận, vai trò và workflow.
- Báo cáo chỉ số, phát hiện kiểm toán và hành động khắc phục.

Hồ sơ cần có nguồn, thời điểm, người thực hiện và phiên bản. Log phải được bảo vệ khỏi sửa đổi trái phép, đặc biệt khi có khả năng quản trị viên hệ thống cũng là đối tượng được giám sát.

## 22. Ví dụ thực tế: phân tách nhiệm vụ trong cấp quyền quản trị

Một doanh nghiệp có hệ thống quản lý đơn hàng và cơ sở dữ liệu khách hàng. Nhóm hỗ trợ kỹ thuật cần quyền quản trị để xử lý sự cố; nhóm IAM quản lý tài khoản; chủ sở hữu ứng dụng chịu trách nhiệm nghiệp vụ; an toàn thông tin giám sát quyền đặc quyền.

### 22.1. Rủi ro ban đầu

Trong quy trình cũ, một quản trị viên có thể tạo tài khoản mới, tự thêm tài khoản vào nhóm quản trị, thay đổi cấu hình và xóa log cục bộ. Không có bước phê duyệt độc lập cho quyền quản trị. Người quản trị có thể vừa thực hiện hành động vừa làm giảm khả năng phát hiện hành động đó.

### 22.2. Thiết kế SoD

| Hoạt động | Vai trò chịu trách nhiệm | Điểm kiểm soát |
|---|---|---|
| Yêu cầu quyền | Kỹ sư hỗ trợ hoặc quản lý trực tiếp | Nêu sự cố, hệ thống, phạm vi và thời hạn |
| Xác nhận nhu cầu | Chủ sở hữu ứng dụng | Xác nhận quyền cần thiết và môi trường |
| Đánh giá rủi ro | An toàn thông tin/IAM theo quy trình | Kiểm tra xung đột và điều kiện truy cập |
| Phê duyệt | Người quản lý có thẩm quyền độc lập | Không phải người yêu cầu hoặc người cấp quyền |
| Cấp quyền | Nhóm IAM/PAM | Cấp quyền JIT, đúng phạm vi và thời hạn |
| Thực hiện | Kỹ sư hỗ trợ | Dùng tài khoản đặc quyền riêng, phiên được ghi nhận |
| Giám sát | SOC hoặc nhóm giám sát độc lập | Nhận log từ kho tập trung không do quản trị viên kiểm soát |
| Hậu kiểm | Chủ sở hữu ứng dụng và người rà soát độc lập | Xác nhận thay đổi, thu hồi quyền và xử lý sai lệch |

### 22.3. Kiểm soát bổ sung

- Tài khoản quản trị riêng, không dùng cho email hoặc công việc thông thường.
- Quyền cấp theo phiên, tự hết hạn sau thời gian được duyệt.
- Phê duyệt kép cho thay đổi quyền toàn cục hoặc hành động phá hủy dữ liệu.
- Log phiên được lưu ở hệ thống độc lập.
- Cảnh báo khi quyền được mở rộng, log bị gián đoạn hoặc tài khoản khẩn cấp được sử dụng.
- Rà soát quyền và ngoại lệ theo chu kỳ phù hợp.

### 22.4. Kết quả cần xác minh

Tổ chức cần kiểm tra người yêu cầu không thể tự phê duyệt; nhóm IAM không tự cấp quyền cho chính mình; quyền JIT tự thu hồi; log được lưu độc lập; và quyết định hậu kiểm được thực hiện. Chỉ có sơ đồ quy trình mới chưa đủ chứng minh SoD hoạt động. Cần kiểm tra các yêu cầu và phiên truy cập thực tế.

## 23. Những sai lầm thường gặp

- **Chỉ phân tách theo chức danh:** không kiểm tra quyền hiệu lực trong ứng dụng và nhóm lồng nhau.
- **Chỉ kiểm tra lúc cấp quyền:** bỏ qua quyền tích lũy khi nhân viên chuyển vị trí.
- **Không phân biệt SoD tĩnh và động:** dùng IAM để kiểm tra tổ hợp vai trò nhưng bỏ qua xung đột trong từng giao dịch.
- **Ma trận quá chung:** không ánh xạ quy tắc vào quyền kỹ thuật và quy trình thực tế.
- **Ma trận quá rộng:** tạo nhiều xung đột không có ý nghĩa, gây cảnh báo giả và mệt mỏi phê duyệt.
- **Người yêu cầu tự phê duyệt:** mất tính độc lập của điểm kiểm tra.
- **Quản trị viên tự rà soát quyền của mình:** người được kiểm soát cũng là người xác nhận kiểm soát.
- **Bỏ qua tài khoản dịch vụ:** pipeline hoặc API có thể nắm quyền xung đột nhưng không có chủ sở hữu.
- **Coi JIT là giải pháp đầy đủ:** quyền tạm thời vẫn cần phê duyệt, giới hạn và giám sát.
- **Ngoại lệ không thời hạn:** xung đột được chấp nhận mà không có kế hoạch loại bỏ.
- **Kiểm soát bù đắp không độc lập:** người thực hiện giao dịch cũng là người rà soát.
- **Không kiểm tra việc thu hồi:** hệ thống ghi nhận quyết định nhưng quyền vẫn còn hiệu lực.
- **Kết luận gian lận chỉ từ xung đột:** nhầm điều kiện rủi ro với bằng chứng về hành vi.
- **Không bảo vệ log:** người có quyền xung đột có thể thay đổi bằng chứng giám sát.

## 24. Bài tập tự kiểm tra

**Tình huống:** Một tổ chức có quy trình triển khai ứng dụng nội bộ. Nhóm phát triển có quyền sửa mã nguồn và tạo yêu cầu phát hành. Nhóm vận hành có quyền triển khai lên môi trường sản xuất. Một số thành viên phát triển được cấp quyền quản trị pipeline để xử lý lỗi. Pipeline có thể chạy kiểm thử, phê duyệt tự động theo điều kiện và triển khai. Log pipeline hiện được lưu trong cùng nền tảng mà quản trị viên pipeline có thể cấu hình.

Hãy thực hiện các yêu cầu sau:

1. Xác định các nhiệm vụ và quyền có khả năng xung đột trong quy trình.
2. Phân biệt xung đột SoD tĩnh với xung đột chỉ xuất hiện trong một lần phát hành.
3. Xây dựng ma trận xung đột và đánh giá mức độ rủi ro.
4. Đề xuất cách phân tách vai trò phát triển, phê duyệt, quản trị pipeline và triển khai.
5. Xác định kiểm soát bổ sung đối với tài khoản dịch vụ và log pipeline.
6. Đề xuất cách xử lý khi một kỹ sư cần quyền quản trị khẩn cấp để khôi phục pipeline.
7. Nêu bằng chứng cần thu thập để xác minh SoD hoạt động sau khi thay đổi.

Một phương án phù hợp cần xem xét cả quyền của con người và pipeline. Người phát triển không nên tự phê duyệt và triển khai thay đổi của mình nếu quy trình yêu cầu kiểm tra độc lập. Quản trị viên pipeline không nên có khả năng tự sửa hoặc xóa toàn bộ bằng chứng về hoạt động của pipeline. Có thể tách quyền cấu hình pipeline, phê duyệt phát hành và triển khai; dùng phê duyệt độc lập, nhánh bảo vệ, quyền JIT và log chuyển đến kho ngoài quyền quản trị pipeline. Truy cập khẩn cấp cần có người phê duyệt phù hợp nếu tình huống cho phép, ghi nhận lý do, cảnh báo và hậu kiểm độc lập. Bằng chứng gồm cấu hình quyền, workflow, lịch sử phê duyệt, log phát hành, thời hạn quyền và kết quả rà soát.

## Kết luận

Segregation trong IAM là cách tổ chức phân chia nhiệm vụ và quyền truy cập để một cá nhân không thể tự thực hiện toàn bộ các bước nhạy cảm mà thiếu kiểm tra độc lập. Quản lý SoD hiệu quả cần hiểu quy trình nghiệp vụ, ánh xạ quyền thực tế, xây dựng ma trận xung đột, thiết kế vai trò phù hợp và thực thi cả kiểm soát tĩnh lẫn động. SoD phải bao phủ danh tính con người, tài khoản đặc quyền và tài khoản dịch vụ; đồng thời được duy trì qua vòng đời JML, rà soát quyền, giám sát giao dịch và quản lý ngoại lệ. Khi mỗi xung đột có chủ sở hữu, biện pháp xử lý, thời hạn và bằng chứng, tổ chức có thể giảm khả năng lạm dụng quyền và tăng tính giải trình trong quản trị truy cập.
