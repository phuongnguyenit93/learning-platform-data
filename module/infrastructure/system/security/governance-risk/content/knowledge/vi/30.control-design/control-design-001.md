# Control design

## Thiết kế kiểm soát trong quản trị rủi ro an toàn thông tin

**Control design (thiết kế kiểm soát)** là quá trình xác định mục tiêu, cách thức, phạm vi, trách nhiệm và bằng chứng của một biện pháp kiểm soát để biện pháp đó xử lý một nguyên nhân hoặc hậu quả rủi ro cụ thể. Một kiểm soát được thiết kế tốt phải chỉ ra điều gì cần được ngăn chặn, phát hiện hoặc khắc phục; ai hoặc hệ thống nào thực hiện; khi nào và trên phạm vi nào; điều kiện nào được xem là đạt; và tổ chức sẽ chứng minh hiệu quả bằng cách nào.

Trong module **SECURITY_GOVERNANCE_RISK**, thiết kế kiểm soát nối kết quả nhận diện và đánh giá rủi ro với các biện pháp bảo vệ có thể triển khai, vận hành và kiểm chứng. Kiểm soát cần được thiết kế theo kịch bản rủi ro, tài sản, mục tiêu nghiệp vụ, khẩu vị rủi ro và nghĩa vụ áp dụng. Việc chọn một công cụ hoặc viết một chính sách mới chưa đủ để chứng minh rủi ro đã được xử lý; tổ chức cần xác định rõ kiểm soát sẽ thay đổi likelihood, impact hay cả hai, đồng thời xác định cách kiểm tra kết quả.

Ví dụ, rủi ro tài khoản quản trị cloud bị chiếm quyền không được xử lý đầy đủ chỉ bằng yêu cầu “bật MFA”. Thiết kế cần xác định tài khoản nào thuộc phạm vi, phương thức MFA nào được chấp nhận, tài khoản dịch vụ xử lý ra sao, ai phê duyệt ngoại lệ, quyền quản trị được cấp trong bao lâu, phiên truy cập được ghi nhận thế nào và bằng chứng nào xác nhận mọi tài khoản liên quan đã được bảo vệ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích control design và phân biệt thiết kế kiểm soát với triển khai, vận hành và kiểm tra hiệu quả.
- Chuyển một kịch bản rủi ro thành mục tiêu kiểm soát có thể kiểm chứng.
- Lựa chọn loại kiểm soát và cách triển khai phù hợp với nguyên nhân, hậu quả và bối cảnh.
- Xác định phạm vi, owner, trigger, tần suất, tiêu chí đạt, ngoại lệ và bằng chứng.
- Thiết kế kiểm soát phòng ngừa, phát hiện, khắc phục và phục hồi theo nhiều lớp.
- Đánh giá tính đầy đủ, tính khả thi, độ tin cậy và các phụ thuộc của thiết kế.
- Xây dựng đặc tả kiểm soát, ma trận liên kết rủi ro và kế hoạch kiểm tra.

## 1. Control design là gì?

Kiểm soát (control) là biện pháp duy trì hoặc thay đổi rủi ro. Kiểm soát có thể là chính sách, quy trình, phân công trách nhiệm, cấu hình kỹ thuật, cơ chế tự động, kiểm tra thủ công hoặc kết hợp nhiều cách. Thiết kế kiểm soát xác định cách biện pháp cần hoạt động để đạt mục tiêu đã định.

Một thiết kế kiểm soát tối thiểu cần trả lời:

- **Mục tiêu:** rủi ro hoặc điều kiện nào cần được kiểm soát?
- **Cơ chế:** kiểm soát sẽ ngăn chặn, phát hiện, giới hạn hay khắc phục điều gì?
- **Phạm vi:** tài sản, người dùng, giao dịch, hệ thống, môi trường và nhà cung cấp nào được bao phủ?
- **Trigger và tần suất:** kiểm soát chạy khi nào, theo sự kiện hay theo lịch?
- **Trách nhiệm:** ai sở hữu, ai thực hiện, ai rà soát và ai phê duyệt ngoại lệ?
- **Tiêu chí:** điều kiện nào chứng minh kiểm soát đã hoạt động đúng?
- **Bằng chứng:** thông tin nào được lưu để xác minh hoạt động và kết quả?
- **Xử lý sai lệch:** điều gì xảy ra khi kiểm soát thất bại hoặc phát hiện ngoại lệ?

### Thiết kế, triển khai và vận hành là ba giai đoạn khác nhau

| Giai đoạn | Câu hỏi | Ví dụ với kiểm soát MFA |
|---|---|---|
| Thiết kế (design) | Cơ chế được xác định có đủ để xử lý rủi ro không? | Yêu cầu MFA chống phishing cho mọi tài khoản quản trị con người, có quy trình riêng cho tài khoản dịch vụ và ngoại lệ |
| Triển khai (implementation) | Kiểm soát đã được cấu hình và đưa vào sử dụng đúng phạm vi chưa? | Chính sách Conditional Access đã được áp dụng cho tenant và các tài khoản thuộc phạm vi |
| Vận hành (operation) | Kiểm soát có hoạt động nhất quán theo thiết kế qua thời gian không? | Báo cáo định kỳ xác nhận tài khoản mới được áp chính sách, ngoại lệ được rà soát và cảnh báo được xử lý |

Một kiểm soát có thể được thiết kế đúng nhưng triển khai thiếu phạm vi. Kiểm soát có thể được triển khai đầy đủ nhưng không vận hành ổn định. Vì vậy, không nên dùng bằng chứng ở một giai đoạn để kết luận thay cho các giai đoạn còn lại.

## 2. Bắt đầu từ rủi ro và mục tiêu kiểm soát

Thiết kế kiểm soát cần bắt đầu từ kịch bản rủi ro. Nếu mục tiêu kiểm soát không gắn với rủi ro, tổ chức có thể triển khai nhiều hoạt động nhưng không làm giảm mức phơi nhiễm quan trọng.

Một kịch bản rủi ro nên nêu:

1. Tài sản hoặc dịch vụ chịu ảnh hưởng.
2. Tác nhân hoặc nguồn gây ra.
3. Điểm yếu, điều kiện hoặc cơ hội dẫn đến sự kiện.
4. Sự kiện có thể xảy ra.
5. Hậu quả đối với tổ chức, khách hàng hoặc các bên liên quan.
6. Phạm vi và thời hạn đánh giá.

Ví dụ: “Nếu tài khoản quản trị cloud không được bảo vệ bằng xác thực mạnh và quyền tối thiểu, thông tin xác thực bị lộ có thể cho phép tác nhân truy cập tài nguyên production, thay đổi cấu hình hoặc lấy dữ liệu khách hàng.”

Từ kịch bản này, có thể tạo nhiều mục tiêu kiểm soát:

- Chỉ danh tính đã xác minh và được cấp quyền mới có thể truy cập chức năng quản trị.
- Quyền quản trị chỉ được cấp theo nhu cầu, có thời hạn và được phê duyệt.
- Thay đổi nhạy cảm cần được xác nhận độc lập.
- Hoạt động quản trị phải được ghi nhận và bảo vệ khỏi sửa đổi trái phép.
- Truy cập bất thường phải được phát hiện và xử lý trong thời hạn quy định.
- Có khả năng thu hồi quyền và khôi phục cấu hình khi phát hiện lạm dụng.

Một rủi ro có thể cần nhiều mục tiêu kiểm soát. Ngược lại, một kiểm soát dùng chung có thể hỗ trợ nhiều rủi ro, nhưng cần xác định phạm vi và quan hệ rõ ràng để tránh tuyên bố bao phủ quá mức.

### Viết mục tiêu kiểm soát có thể kiểm chứng

Mục tiêu kiểm soát nên mô tả kết quả cần đạt thay vì chỉ nêu hoạt động. So sánh:

| Mô tả chưa đủ rõ | Mục tiêu kiểm soát rõ hơn |
|---|---|
| Tăng cường bảo mật tài khoản | Mọi tài khoản quản trị con người trong tenant production phải sử dụng phương thức MFA được phê duyệt trước khi được cấp quyền quản trị |
| Rà soát quyền thường xuyên | Quyền truy cập của người dùng và tài khoản dịch vụ được chủ sở hữu xác nhận theo chu kỳ quy định; quyền không còn nhu cầu phải được thu hồi trong SLA |
| Theo dõi thay đổi | Mọi thay đổi cấu hình production thuộc phạm vi phải có yêu cầu, người phê duyệt, người thực hiện và bản ghi kết quả có thể truy xuất |
| Sao lưu dữ liệu | Dữ liệu trọng yếu được sao lưu theo lịch đáp ứng mục tiêu phục hồi, bản sao được bảo vệ độc lập và khả năng khôi phục được kiểm thử theo kế hoạch |

Mục tiêu nên dùng động từ và điều kiện có thể kiểm tra như “chỉ cho phép”, “phải được phê duyệt”, “được ghi nhận”, “được đối soát”, “được khôi phục trong thời hạn”. Tránh từ chung chung như “đầy đủ”, “thường xuyên” hoặc “an toàn” nếu không có định nghĩa kèm theo.

## 3. Nguyên tắc thiết kế kiểm soát

### 3.1. Dựa trên rủi ro

Kiểm soát cần xử lý nguyên nhân, đường xảy ra hoặc hậu quả của kịch bản. Một biện pháp không liên quan trực tiếp đến rủi ro có thể tiêu tốn nguồn lực mà không tạo ra mức giảm rủi ro đáng kể.

### 3.2. Tương xứng với mức độ trọng yếu

Phạm vi, độ mạnh, tần suất và mức độc lập của kiểm soát cần tương xứng với giá trị tài sản, hậu quả và khẩu vị rủi ro. Một thao tác ít ảnh hưởng có thể chỉ cần xác nhận đơn giản; thay đổi khóa mã hóa hoặc quyền quản trị production có thể cần phê duyệt độc lập, kiểm thử và giám sát đặc biệt.

### 3.3. Phòng thủ nhiều lớp

Không nên phụ thuộc vào một kiểm soát duy nhất cho một kịch bản trọng yếu. Có thể kết hợp kiểm soát phòng ngừa, phát hiện, ứng phó và phục hồi để nếu một lớp thất bại, lớp khác vẫn giúp hạn chế sự kiện hoặc hậu quả.

### 3.4. Quyền tối thiểu và phân tách nhiệm vụ

Người dùng, dịch vụ và thành phần chỉ nên có quyền cần thiết cho nhiệm vụ. Các hoạt động nhạy cảm cần phân tách người khởi tạo, người phê duyệt và người thực hiện khi phù hợp để giảm gian lận, sai sót và lạm dụng quyền.

### 3.5. An toàn theo mặc định

Thiết kế nên mặc định từ chối truy cập khi chưa xác minh, tắt chức năng không cần thiết, giới hạn quyền ban đầu và yêu cầu phê duyệt trước khi mở rộng phạm vi. Không nên dựa vào việc người dùng tự chọn cấu hình an toàn.

### 3.6. Có thể đo và kiểm chứng

Kiểm soát phải tạo ra trạng thái hoặc bằng chứng có thể xác minh. Nếu tổ chức không thể xác định kiểm soát đã chạy trên phạm vi nào, ai thực hiện và kết quả ra sao, việc kết luận hiệu quả sẽ rất khó.

### 3.7. Độc lập phù hợp

Với kiểm soát trọng yếu, người thực hiện hoặc nguồn tạo bằng chứng cần có mức độc lập phù hợp. Ví dụ, người tạo giao dịch không nên là người duy nhất phê duyệt giao dịch; log quản trị không nên chỉ được lưu ở nơi cùng tài khoản quản trị có thể xóa.

### 3.8. Duy trì được trong vận hành

Thiết kế cần tính đến nhân lực, kỹ năng, chi phí, khối lượng công việc, khả năng tích hợp và thay đổi hệ thống. Một quy trình quá phức tạp có thể bị bỏ qua hoặc tạo ra nhiều ngoại lệ.

### 3.9. Tôn trọng quyền riêng tư và giảm dữ liệu

Kiểm soát giám sát cần thu thập thông tin đủ cho mục tiêu bảo mật, có giới hạn truy cập, thời hạn lưu và mục đích sử dụng rõ ràng. Không nên thu thập dữ liệu nhạy cảm quá mức chỉ để tạo bằng chứng.

## 4. Phân loại kiểm soát để lựa chọn thiết kế

Một kiểm soát có thể được phân loại theo chức năng, cách triển khai, phạm vi hoặc vai trò. Các cách phân loại này bổ sung cho nhau.

### 4.1. Theo chức năng

| Loại kiểm soát | Mục tiêu | Ví dụ |
|---|---|---|
| Phòng ngừa (preventive) | Ngăn sự kiện hoặc điều kiện rủi ro xuất hiện | MFA, quyền tối thiểu, phê duyệt trước khi triển khai |
| Phát hiện (detective) | Nhận biết sự kiện, sai lệch hoặc kiểm soát thất bại | Cảnh báo đăng nhập bất thường, đối soát, rà soát log |
| Khắc phục (corrective) | Sửa trạng thái sai và xử lý nguyên nhân | Thu hồi quyền, sửa cấu hình, khắc phục lỗ hổng |
| Phục hồi (recovery) | Khôi phục dịch vụ hoặc dữ liệu về trạng thái đáng tin | Restore backup, failover, phục hồi cấu hình |
| Chỉ đạo (directive) | Hướng dẫn hành vi và trách nhiệm cần tuân thủ | Chính sách, quy trình, hướng dẫn vận hành |
| Răn đe (deterrent) | Làm giảm động cơ thực hiện hành vi không phù hợp | Thông báo giám sát, xử lý vi phạm theo quy định |
| Bù trừ (compensating) | Giảm rủi ro khi kiểm soát chuẩn chưa thể áp dụng | Cô lập mạng và giám sát tăng cường cho hệ thống cũ |

Một kiểm soát có thể có nhiều chức năng. Ví dụ, cảnh báo đăng nhập bất thường là kiểm soát phát hiện; khi kết hợp khóa tài khoản tự động, nó còn hỗ trợ ngăn sự kiện tiếp tục.

### 4.2. Theo cách triển khai

| Cách triển khai | Đặc điểm | Điểm cần cân nhắc |
|---|---|---|
| Thủ công (manual) | Con người thực hiện hoặc rà soát | Có thể linh hoạt nhưng dễ sai sót, phụ thuộc năng lực và bằng chứng |
| Tự động (automated) | Hệ thống thực hiện theo quy tắc hoặc cấu hình | Nhất quán và mở rộng tốt, nhưng phụ thuộc logic, cấu hình và nền tảng |
| Kết hợp (hybrid) | Hệ thống phát hiện/đề xuất, con người phê duyệt hoặc xử lý | Cần xác định rõ ranh giới trách nhiệm và xử lý ngoại lệ |

### 4.3. Theo phạm vi áp dụng

- **Kiểm soát quản trị:** chính sách, khẩu vị, phân quyền, giám sát và cơ chế phê duyệt.
- **Kiểm soát chung về CNTT (IT general controls):** quản lý truy cập, thay đổi, vận hành, sao lưu và bảo vệ nền tảng.
- **Kiểm soát ứng dụng:** kiểm tra đầu vào, phê duyệt giao dịch, xác thực, đối soát và xử lý lỗi trong ứng dụng.
- **Kiểm soát dữ liệu:** phân loại, mã hóa, kiểm tra toàn vẹn, lưu giữ và xóa dữ liệu.
- **Kiểm soát vật lý:** kiểm soát khu vực, thiết bị, nguồn điện và môi trường.

### 4.4. Theo vị trí trong chuỗi xử lý

Kiểm soát có thể được đặt ở nguồn, đường truyền, điểm tiếp nhận, điểm xử lý hoặc đầu ra. Ví dụ với giao dịch:

1. Xác thực người khởi tạo tại nguồn.
2. Kiểm tra chữ ký và tính hợp lệ khi truyền.
3. Xác minh giới hạn và quyền tại API.
4. Yêu cầu phê duyệt trước khi ghi sổ.
5. Đối soát kết quả và cảnh báo sai lệch.

Đặt kiểm soát ở nhiều điểm có thể tạo lớp bảo vệ, nhưng cần tránh lặp lại không cần thiết hoặc tạo ra xung đột quy tắc.

## 5. Đầu vào cần có trước khi thiết kế

Thiết kế có chất lượng cần dựa trên dữ liệu đủ tin cậy. Trước khi đề xuất biện pháp, nhóm thiết kế nên thu thập:

- Risk ID, mô tả kịch bản, nguyên nhân và hậu quả.
- Tài sản, dữ liệu, dịch vụ, chủ sở hữu và mức độ trọng yếu.
- Likelihood, impact, mức rủi ro hiện tại và độ tin cậy.
- Khẩu vị, tolerance, giới hạn và nghĩa vụ liên quan.
- Kiểm soát hiện có, phạm vi, ngoại lệ và kết quả kiểm tra.
- Kiến trúc, luồng dữ liệu, giao diện và phụ thuộc kỹ thuật.
- Yêu cầu nghiệp vụ, hiệu năng, khả năng sẵn sàng và trải nghiệm người dùng.
- Năng lực nhân sự, ngân sách, công cụ và thời hạn.
- Ràng buộc pháp lý, hợp đồng, quyền riêng tư và yêu cầu khách hàng.
- Sự cố, phát hiện kiểm toán, lỗ hổng và bài học trước đó.

Nếu thông tin quan trọng còn thiếu, cần ghi rõ giả định và kế hoạch xác minh. Không nên thiết kế kiểm soát trên giả định rằng danh mục tài sản hoặc tài khoản đã đầy đủ khi chưa có bằng chứng.

## 6. Quy trình thiết kế kiểm soát

Một quy trình có thể triển khai theo các bước sau:

1. **Xác nhận kịch bản rủi ro:** thống nhất tài sản, tác nhân, điều kiện, sự kiện, hậu quả và phạm vi.
2. **Xác định mục tiêu kiểm soát:** mô tả kết quả cần đạt để ngăn, phát hiện hoặc giảm hậu quả.
3. **Xác định yêu cầu:** liên kết khẩu vị, nghĩa vụ, chính sách, tiêu chuẩn và yêu cầu nghiệp vụ.
4. **Phân tích kiểm soát hiện có:** xác định biện pháp đã có, khoảng trống, ngoại lệ và điểm phụ thuộc.
5. **Tạo phương án:** xem xét thay đổi quy trình, con người, kiến trúc, cấu hình và công nghệ.
6. **Đánh giá phương án:** so sánh mức giảm rủi ro, tính khả thi, chi phí, tác động vận hành và rủi ro thứ cấp.
7. **Đặc tả kiểm soát:** ghi phạm vi, owner, trigger, tần suất, bước thực hiện, tiêu chí đạt, bằng chứng và xử lý sai lệch.
8. **Rà soát thiết kế:** kiểm tra tính đầy đủ, khả năng kiểm chứng, phân tách nhiệm vụ và phụ thuộc.
9. **Phê duyệt và triển khai:** đưa kiểm soát vào quy trình quản lý thay đổi và phân bổ nguồn lực.
10. **Kiểm tra và đánh giá lại:** xác minh thiết kế, triển khai, vận hành và residual risk.

~~~mermaid
flowchart TD
    A[Risk scenario và bối cảnh] --> B[Mục tiêu kiểm soát]
    B --> C[Yêu cầu và nghĩa vụ]
    C --> D[Phân tích kiểm soát hiện có]
    D --> E[Tạo phương án thiết kế]
    E --> F[Đánh giá hiệu quả, chi phí và rủi ro thứ cấp]
    F --> G[Đặc tả owner, phạm vi, trigger và bằng chứng]
    G --> H[Rà soát và phê duyệt]
    H --> I[Triển khai theo change management]
    I --> J[Kiểm tra và đánh giá residual risk]
    J --> K[Theo dõi, cải tiến và rà soát lại]
~~~

### Phân tích khoảng trống kiểm soát

Nhóm thiết kế cần so sánh trạng thái hiện tại với mục tiêu. Khoảng trống có thể là:

- Chưa có kiểm soát cho một nguyên nhân quan trọng.
- Có kiểm soát nhưng phạm vi chưa đầy đủ.
- Có quy trình nhưng không có owner hoặc người rà soát độc lập.
- Có cấu hình nhưng ngoại lệ không được quản lý.
- Có log nhưng không có cảnh báo hoặc quy trình xử lý.
- Có backup nhưng chưa thử khôi phục.
- Có báo cáo nhưng dữ liệu nguồn không đầy đủ hoặc không thể truy xuất.

Khoảng trống cần được mô tả cụ thể để thiết kế mới giải quyết đúng vấn đề. Không nên mặc định rằng thêm một công cụ mới sẽ xử lý được mọi khoảng trống.

## 7. Đặc tả một kiểm soát

Đặc tả kiểm soát là mô tả đủ chi tiết để người triển khai, người vận hành và người kiểm tra hiểu cùng một cách. Một đặc tả tốt thường có các thành phần:

| Thành phần | Nội dung |
|---|---|
| Control ID và tên | Mã ổn định và tên ngắn gọn |
| Control objective | Kết quả kiểm soát cần đạt |
| Risk linkage | Risk ID, nguyên nhân và hậu quả được xử lý |
| Control activity | Các bước hoặc cơ chế cụ thể |
| Control type | Phòng ngừa, phát hiện, khắc phục, phục hồi hoặc kết hợp |
| Implementation | Thủ công, tự động hoặc kết hợp |
| Scope | Hệ thống, tài khoản, dữ liệu, giao dịch, môi trường và ngoại lệ |
| Trigger/frequency | Theo sự kiện, thời gian, giao dịch hoặc thay đổi |
| Control owner | Người chịu trách nhiệm về thiết kế và hiệu quả |
| Operator/reviewer | Người thực hiện và người rà soát |
| Input/source | Dữ liệu hoặc tín hiệu đầu vào |
| Decision rule | Điều kiện, quy tắc và ngưỡng xử lý |
| Output/action | Kết quả, cảnh báo, phê duyệt hoặc hành động |
| Evidence | Bản ghi, log, báo cáo, ticket hoặc kết quả kiểm tra |
| Exception handling | Cách xin, phê duyệt, giới hạn và đóng ngoại lệ |
| Failure handling | Hành động khi kiểm soát không chạy hoặc phát hiện sai lệch |
| SLA/timeliness | Thời hạn thực hiện và xử lý phát hiện |
| Dependencies | Nền tảng, nhà cung cấp, danh mục và kiểm soát khác |
| Metrics | Chỉ số và ngưỡng đánh giá |
| Review date | Ngày rà soát và trigger cập nhật |

Không phải kiểm soát nào cũng cần cùng độ chi tiết. Kiểm soát tự động có thể cần đặc tả logic, cấu hình và xử lý lỗi; kiểm soát thủ công có thể cần hướng dẫn thao tác, tiêu chí chọn mẫu, bằng chứng phê duyệt và yêu cầu độc lập.

## 8. Thiết kế phạm vi và độ bao phủ

Một kiểm soát chỉ có hiệu quả đối với phần nằm trong phạm vi và thực sự được bao phủ. Thiết kế cần xác định rõ tổng thể, điều kiện áp dụng và cách nhận biết phần bị bỏ sót.

### Các câu hỏi về phạm vi

- Những hệ thống, môi trường và tài khoản nào thuộc phạm vi?
- Có bao gồm tài khoản đặc quyền, tài khoản dịch vụ, tài khoản khẩn cấp và tài khoản nhà cung cấp không?
- Có bao gồm dữ liệu bản sao, kho dữ liệu, log và môi trường thử nghiệm không?
- Những loại giao dịch hoặc thay đổi nào cần kiểm soát?
- Có đơn vị, vùng địa lý hoặc nhà cung cấp nào được loại trừ không?
- Danh mục nguồn nào được dùng để xác định tổng thể?
- Ai xác nhận tính đầy đủ của danh mục và theo chu kỳ nào?

### Độ bao phủ không chỉ là tỷ lệ cấu hình

Ví dụ, báo cáo cho thấy 98% tài khoản đã bật MFA. Con số này chưa cho biết 2% còn lại có phải là tài khoản quản trị có quyền cao nhất hay không. Nếu nhóm tài khoản bị bỏ sót là nhóm có impact lớn, mức bao phủ 98% vẫn có thể không đáp ứng mục tiêu.

Nên phân tích độ bao phủ theo mức trọng yếu, loại tài khoản, môi trường và quyền. Ngoại lệ phải có owner, lý do, biện pháp bù trừ và ngày hết hạn.

## 9. Thiết kế trigger, tần suất và thời điểm kiểm soát

Tần suất kiểm soát cần phù hợp với tốc độ thay đổi của rủi ro và thời gian mà tổ chức có thể chịu được trước khi phát hiện hoặc xử lý sai lệch.

Các kiểu kích hoạt:

- **Theo sự kiện:** khi tạo tài khoản, thay đổi quyền, triển khai code hoặc thay đổi dữ liệu nhạy cảm.
- **Theo giao dịch:** với từng giao dịch, lệnh thanh toán hoặc yêu cầu có giá trị vượt ngưỡng.
- **Theo lịch:** hằng ngày, hằng tuần, hằng tháng hoặc theo kỳ rà soát.
- **Theo trạng thái:** khi một chỉ số vượt ngưỡng hoặc kiểm soát nền tảng mất hiệu lực.
- **Theo thay đổi:** khi kiến trúc, nhà cung cấp, dữ liệu hoặc nghĩa vụ thay đổi.

Ví dụ, kiểm soát phê duyệt quyền quản trị cần chạy trước khi cấp quyền; rà soát quyền có thể chạy theo lịch; cảnh báo truy cập bất thường cần chạy gần thời gian thực; thu hồi quyền cần được kích hoạt khi người dùng nghỉ việc hoặc thay đổi nhiệm vụ.

Không nên chọn tần suất chỉ theo sự tiện lợi của đội vận hành. Cần so sánh tần suất với thời gian phát hiện, thời gian khai thác có thể xảy ra, tốc độ lan truyền và mục tiêu dịch vụ.

## 10. Thiết kế quy tắc, ngưỡng và xử lý ngoại lệ

Một kiểm soát cần quy định điều kiện nào được xem là bình thường, điều kiện nào cần cảnh báo và điều kiện nào phải chặn hoặc chuyển cấp.

Ví dụ với thay đổi quyền:

- Yêu cầu phải có ticket hoặc bản ghi được phê duyệt.
- Người yêu cầu không được tự phê duyệt yêu cầu của mình.
- Quyền được cấp theo vai trò và thời hạn xác định.
- Quyền khẩn cấp phải có lý do, người phê duyệt và rà soát sau sử dụng.
- Quyền hết hạn phải tự động thu hồi hoặc tạo cảnh báo để xử lý.
- Mọi ngoại lệ phải có owner, biện pháp bù trừ và ngày hết hạn.

### Xử lý ngoại lệ

Thiết kế cần xác định:

1. Ai được phép đề xuất ngoại lệ?
2. Thông tin và bằng chứng nào phải cung cấp?
3. Ai đánh giá và ai phê duyệt?
4. Ngoại lệ áp dụng cho phạm vi và thời hạn nào?
5. Kiểm soát bù trừ nào được yêu cầu?
6. Ai theo dõi điều kiện và thời hạn?
7. Điều gì xảy ra khi ngoại lệ hết hạn hoặc điều kiện thất bại?

Ngoại lệ không được trở thành cách vận hành mặc định. Nếu một ngoại lệ lặp lại thường xuyên, cần xem lại thiết kế kiểm soát, quy trình hoặc kiến trúc để xử lý nguyên nhân.

## 11. Thiết kế bằng chứng kiểm soát

Bằng chứng cần chứng minh kiểm soát được thiết kế, triển khai và vận hành trên phạm vi đã xác định. Bằng chứng tốt phải có nguồn, thời điểm, phạm vi, người chịu trách nhiệm và khả năng truy xuất.

| Loại bằng chứng | Ví dụ | Điều cần xác minh |
|---|---|---|
| Chính sách/quy trình | Quy định cấp quyền, quy trình thay đổi | Phiên bản, phê duyệt, ngày hiệu lực và phạm vi |
| Cấu hình hệ thống | IAM policy, firewall rule, baseline | Nguồn cấu hình, thời điểm trích xuất và đối tượng áp dụng |
| Log/audit trail | Log đăng nhập, thay đổi quyền, triển khai | Tính đầy đủ, đồng bộ thời gian, bảo vệ khỏi sửa/xóa |
| Ticket/phê duyệt | Yêu cầu thay đổi, phê duyệt giao dịch | Người yêu cầu, người phê duyệt, thời điểm và kết quả |
| Báo cáo kiểm soát | Báo cáo rà soát quyền, kết quả đối soát | Tổng thể, tiêu chí, ngoại lệ và xử lý sai lệch |
| Kết quả kiểm thử | Restore test, access test, failover test | Phạm vi, điều kiện, kết quả và người xác nhận |
| Đào tạo/xác nhận | Hoàn thành đào tạo, cam kết chính sách | Đối tượng, nội dung, thời điểm và mức hoàn thành |

### Bằng chứng cần phù hợp với mục tiêu

Ảnh chụp màn hình có thể cho thấy một cấu hình tại một thời điểm, nhưng chưa chứng minh cấu hình bao phủ toàn bộ tài khoản hoặc được duy trì. Một biên bản rà soát có chữ ký chưa chứng minh người rà soát đã xem đủ danh sách. Cần liên kết bằng chứng với tổng thể, tiêu chí và cách xử lý ngoại lệ.

### Bảo vệ bằng chứng

Bằng chứng có thể chứa dữ liệu cá nhân, thông tin hệ thống hoặc chi tiết nhạy cảm. Thiết kế cần quy định:

- Quyền truy cập và phân tách người tạo, người sửa, người xem.
- Thời hạn lưu giữ và cách xóa theo chính sách.
- Tính toàn vẹn, dấu thời gian và khả năng truy xuất.
- Vị trí lưu trữ độc lập khi cần.
- Cách che hoặc giảm dữ liệu nhạy cảm trong báo cáo.

## 12. Đánh giá tính đầy đủ và hiệu quả thiết kế

**Design effectiveness** là đánh giá xem nếu kiểm soát được triển khai và vận hành đúng như mô tả, nó có đủ khả năng đạt mục tiêu và xử lý rủi ro hay không.

Người rà soát thiết kế nên hỏi:

- Mục tiêu kiểm soát có liên kết rõ với nguyên nhân hoặc hậu quả rủi ro không?
- Kiểm soát có xử lý đúng đường xảy ra của kịch bản không?
- Phạm vi có bao phủ mọi tài sản và trường hợp trọng yếu không?
- Có thể bị bỏ qua, vô hiệu hóa hoặc vượt qua bằng quyền khác không?
- Người thực hiện và người phê duyệt có được phân tách phù hợp không?
- Trigger và tần suất có đủ nhanh so với tốc độ rủi ro không?
- Quy tắc và ngưỡng có rõ, nhất quán và không mâu thuẫn không?
- Ngoại lệ và lỗi vận hành có cơ chế xử lý không?
- Bằng chứng có thể chứng minh hoạt động và kết quả không?
- Kiểm soát có phụ thuộc vào một nền tảng hoặc một người duy nhất không?
- Có rủi ro thứ cấp hoặc tác động bất lợi đến nghiệp vụ không?

### Kiểm tra bằng kịch bản

Có thể dùng walkthrough hoặc tabletop để kiểm tra thiết kế:

1. Chọn một kịch bản rủi ro thực tế.
2. Mô phỏng điều kiện kích hoạt.
3. Theo dõi kiểm soát có chạy đúng phạm vi và thời điểm không.
4. Kiểm tra ai nhận cảnh báo, ai quyết định và ai xử lý.
5. Xem bằng chứng nào được tạo ra.
6. Mô phỏng trường hợp kiểm soát thất bại hoặc nền tảng phụ thuộc không sẵn sàng.
7. Ghi khoảng trống và điều chỉnh thiết kế.

Walkthrough giúp phát hiện lỗ hổng logic trước khi triển khai. Tuy nhiên, nó không thay thế kiểm tra cấu hình thực tế và kiểm tra vận hành sau triển khai.

## 13. Phân biệt design effectiveness, implementation và operating effectiveness

Ba khía cạnh này cần được đánh giá riêng:

| Khía cạnh | Nội dung kiểm tra | Ví dụ bằng chứng |
|---|---|---|
| Design effectiveness | Thiết kế có đủ để đạt mục tiêu nếu vận hành đúng không? | Đặc tả kiểm soát, phân tích rủi ro, walkthrough, phê duyệt thiết kế |
| Implementation | Kiểm soát đã được cấu hình hoặc đưa vào quy trình đúng như thiết kế chưa? | Cấu hình production, quy trình đã ban hành, danh sách phạm vi, biên bản triển khai |
| Operating effectiveness | Kiểm soát có chạy đúng, đủ và nhất quán qua thời gian không? | Mẫu giao dịch, log, báo cáo định kỳ, ticket ngoại lệ và kết quả xử lý |

Ví dụ, quy trình yêu cầu rà soát quyền mỗi quý có thể được thiết kế phù hợp. Nếu danh sách tài khoản nguồn không bao gồm tài khoản dịch vụ, implementation chưa đầy đủ. Nếu ba kỳ liên tiếp không có người owner hoàn thành rà soát đúng hạn, operating effectiveness không đạt.

## 14. Thiết kế kiểm soát theo nhóm rủi ro

### 14.1. Danh tính và truy cập

Mục tiêu có thể là chỉ danh tính được xác minh, có nhu cầu và được phê duyệt mới được cấp quyền phù hợp.

Thiết kế nên xem xét:

- Nguồn danh tính chuẩn và quy trình xác minh.
- Phân quyền theo vai trò và nguyên tắc tối thiểu.
- MFA theo mức nhạy cảm và loại danh tính.
- Cấp quyền theo thời hạn và thu hồi khi thay đổi nhiệm vụ.
- Phân tách người yêu cầu, phê duyệt và cấp quyền.
- Rà soát định kỳ, xử lý tài khoản không hoạt động và ngoại lệ.
- Log và cảnh báo cho hoạt động đặc quyền.

### 14.2. Quản lý thay đổi và phát hành

Mục tiêu là thay đổi được kiểm soát, kiểm thử và có thể truy vết.

Thiết kế nên quy định:

- Yêu cầu thay đổi có mục đích, phạm vi và đánh giá tác động.
- Phê duyệt độc lập theo mức độ trọng yếu.
- Kiểm thử và tiêu chí nghiệm thu trước khi triển khai.
- Tách quyền phát triển và quyền triển khai production.
- Quản lý phiên bản, artifact và dependency.
- Kế hoạch rollback và xác minh sau triển khai.
- Xử lý thay đổi khẩn cấp và rà soát sau thực hiện.

### 14.3. Tính toàn vẹn dữ liệu

Mục tiêu là dữ liệu và giao dịch chỉ được tạo hoặc thay đổi theo quy tắc và thẩm quyền.

Thiết kế có thể gồm:

- Kiểm tra định dạng, miền giá trị và ràng buộc nghiệp vụ.
- Xác thực nguồn, chữ ký hoặc tính toàn vẹn của thông điệp khi phù hợp.
- Phê duyệt kép cho thay đổi nhạy cảm.
- Đối soát giữa nguồn và hệ thống nhận.
- Log thay đổi độc lập và lịch sử phiên bản.
- Cơ chế phát hiện thay đổi bất thường, giao dịch trùng hoặc replay.
- Quy trình sửa sai và khôi phục dữ liệu đáng tin cậy.

### 14.4. Tính sẵn sàng và phục hồi

Mục tiêu là dịch vụ có thể duy trì hoặc phục hồi trong giới hạn đã xác định.

Thiết kế nên liên kết với mức trọng yếu, RTO, RPO, phụ thuộc và mục tiêu dịch vụ. Cần xem xét dự phòng, backup, bảo vệ bản sao, kiểm thử restore, failover, năng lực vận hành và điều kiện quay lại hệ thống chính.

Không nên coi việc tạo backup là bằng chứng đủ về khả năng phục hồi. Cần kiểm thử dữ liệu có thể khôi phục, đúng thời điểm và không bị ảnh hưởng bởi cùng nguyên nhân gây sự cố.

### 14.5. Nhà cung cấp và bên thứ ba

Mục tiêu là dịch vụ bên ngoài đáp ứng yêu cầu bảo mật và liên tục trong phạm vi đã thỏa thuận.

Thiết kế có thể gồm:

- Phân tầng nhà cung cấp theo mức độ trọng yếu.
- Due diligence trước khi ký và trước khi cấp quyền.
- Điều khoản bảo mật, thông báo sự cố, quyền kiểm toán và hỗ trợ điều tra.
- Kiểm soát tài khoản nhà cung cấp và truy cập từ xa.
- Giám sát thay đổi, bên thầu phụ và vị trí xử lý dữ liệu.
- Đánh giá assurance định kỳ và xử lý phát hiện.
- Kế hoạch exit, xuất dữ liệu và thu hồi quyền.

## 15. Lựa chọn kiểm soát thủ công, tự động hoặc kết hợp

Không có cách triển khai tốt nhất cho mọi trường hợp. Cần lựa chọn theo tần suất, khối lượng, độ phức tạp, khả năng giải thích và mức độ cần phán đoán.

| Tiêu chí | Thủ công | Tự động | Kết hợp |
|---|---|---|---|
| Khối lượng lớn | Có thể tốn nhân lực | Phù hợp nếu dữ liệu và quy tắc ổn định | Tự động sàng lọc, con người xử lý trường hợp ngoại lệ |
| Phán đoán ngữ cảnh | Linh hoạt hơn | Khó nếu quy tắc không thể mã hóa | Con người quyết định trong giới hạn rõ |
| Tính nhất quán | Phụ thuộc đào tạo và hướng dẫn | Có thể nhất quán nếu cấu hình đúng | Cần quản lý logic và quyết định thủ công |
| Rủi ro lỗi | Sai sót thao tác hoặc bỏ sót | Lỗi logic, cấu hình hoặc nền tảng | Có thể giảm một số lỗi nhưng tăng phụ thuộc |
| Bằng chứng | Biên bản, checklist, phê duyệt | Log, cấu hình, báo cáo máy | Cần liên kết bằng chứng tự động và phê duyệt |
| Khả năng mở rộng | Giới hạn bởi nhân lực | Thường mở rộng tốt | Phụ thuộc năng lực xử lý ngoại lệ |

Với kiểm soát tự động, cần thiết kế quản lý thay đổi đối với rule, quyền truy cập, giám sát lỗi, kiểm tra dữ liệu đầu vào và cơ chế xử lý khi hệ thống kiểm soát không sẵn sàng. Tự động hóa không loại bỏ nhu cầu quản trị; nó chuyển một phần rủi ro sang logic, cấu hình và nền tảng thực thi.

## 16. Kiểm soát dùng chung và phụ thuộc

Một kiểm soát có thể được dùng bởi nhiều hệ thống, ví dụ IAM, logging, endpoint protection, vulnerability management hoặc backup. Thiết kế cần xác định phạm vi từng hệ thống và rủi ro nếu nền tảng kiểm soát thất bại.

Các câu hỏi cần xem xét:

- Kiểm soát dùng chung có bao phủ mọi hệ thống và môi trường không?
- Có cấu hình hoặc ngoại lệ riêng ở từng đơn vị không?
- Ai là owner của nền tảng và ai chịu trách nhiệm cho từng hệ thống sử dụng?
- Bằng chứng có phân biệt phạm vi theo từng hệ thống không?
- Nếu nền tảng chung ngừng hoạt động, kiểm soát thay thế nào được kích hoạt?
- Có thể tách quyền quản trị của nền tảng kiểm soát khỏi hệ thống production không?
- Có kiểm tra độc lập đối với các thành phần trọng yếu không?

Ví dụ, nền tảng logging tập trung có thể giúp phát hiện hoạt động bất thường trên nhiều hệ thống. Nếu tài khoản quản trị logging có quyền xóa log của mọi hệ thống, một sự cố danh tính có thể đồng thời làm suy yếu cả khả năng phát hiện và bằng chứng điều tra. Thiết kế cần tách quyền, lưu bản sao độc lập và giám sát việc thay đổi cấu hình logging.

## 17. Rủi ro thứ cấp do kiểm soát tạo ra

Kiểm soát có thể làm giảm một rủi ro nhưng tạo ra rủi ro khác. Cần đánh giá tác động phụ trong thiết kế.

| Kiểm soát | Rủi ro thứ cấp có thể phát sinh | Cách xử lý trong thiết kế |
|---|---|---|
| Phê duyệt nhiều bước | Chậm xử lý công việc khẩn cấp | Có luồng khẩn cấp, giới hạn và rà soát sau |
| MFA bắt buộc | Mất thiết bị xác thực có thể khóa người dùng | Có quy trình khôi phục danh tính được kiểm soát |
| Logging mở rộng | Tạo thêm dữ liệu nhạy cảm và chi phí lưu trữ | Giảm dữ liệu, phân quyền và giới hạn thời gian lưu |
| Tự động khóa tài khoản | Khóa nhầm tài khoản dịch vụ quan trọng | Có kiểm thử, allowlist có kiểm soát và cơ chế mở khóa |
| Mã hóa | Mất khóa có thể làm dữ liệu không thể đọc | Quản lý vòng đời khóa, sao lưu và kiểm thử phục hồi |
| Phân đoạn mạng | Luồng hợp lệ bị chặn, ảnh hưởng dịch vụ | Kiểm thử luồng, quản lý thay đổi và giám sát lỗi |
| Dịch vụ bảo mật bên ngoài | Tạo phụ thuộc nhà cung cấp | Due diligence, SLA, exit plan và phương án thay thế |

Rủi ro thứ cấp cần được đưa vào risk register hoặc hồ sơ thiết kế để đánh giá và xử lý. Không nên giả định rằng một biện pháp kiểm soát chỉ có lợi ích và không có tác động phụ.

## 18. Vai trò và trách nhiệm trong control design

Thiết kế kiểm soát thường cần nhiều vai trò phối hợp:

| Vai trò | Trách nhiệm |
|---|---|
| Risk owner | Xác định rủi ro cần xử lý, mục tiêu và mức rủi ro còn lại |
| Control owner | Chịu trách nhiệm thiết kế, duy trì và cung cấp bằng chứng kiểm soát |
| Control designer/architect | Chuyển mục tiêu thành cơ chế, phạm vi, logic và yêu cầu kỹ thuật |
| Process owner | Xác nhận quy trình nghiệp vụ, trigger, ngoại lệ và tác động vận hành |
| System/asset owner | Xác nhận tài sản, kiến trúc, phụ thuộc và phạm vi áp dụng |
| Security/risk function | Cung cấp phương pháp, challenge thiết kế và đánh giá tính phù hợp |
| Operator | Thực hiện kiểm soát theo quy trình |
| Reviewer/assurance | Kiểm tra thiết kế, triển khai hoặc vận hành theo mức độc lập phù hợp |
| Cấp phê duyệt | Phê duyệt thiết kế, nguồn lực, ngoại lệ và chấp nhận rủi ro theo thẩm quyền |

### RACI tham khảo

| Hoạt động | Risk owner | Control owner | Designer/engineering | Security/risk | Approver |
|---|---|---|---|---|---|
| Xác định mục tiêu kiểm soát | A/R | C | C | C | I |
| Đề xuất phương án | C | A | R | C | I |
| Đặc tả phạm vi và hoạt động | C | A | R | C | I |
| Rà soát thiết kế | C | A | C | R/C | I |
| Phê duyệt thiết kế và nguồn lực | R/đề xuất | C | C | C | A |
| Triển khai | I | A | R | C | I |
| Kiểm tra hiệu quả | C | C | C | R hoặc reviewer độc lập | I |
| Đánh giá residual risk | A/R | C | C | C/challenge | I hoặc A theo ngưỡng |

RACI cần được điều chỉnh theo cơ cấu tổ chức. Với kiểm soát trọng yếu, người phê duyệt không nên đồng thời là người duy nhất tự xác minh hiệu quả của kiểm soát.

## 19. Chỉ số đánh giá chất lượng thiết kế và kiểm soát

Chỉ số nên phản ánh cả chất lượng thiết kế, độ bao phủ, hiệu quả vận hành và khả năng xử lý sai lệch.

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Tỷ lệ kiểm soát trọng yếu có đặc tả đầy đủ | Mức hoàn thiện tài liệu thiết kế | Xác định kiểm soát thiếu owner, phạm vi hoặc bằng chứng |
| Tỷ lệ tài sản/tài khoản thuộc phạm vi được bao phủ | Mức độ coverage | Phát hiện nhóm trọng yếu bị bỏ sót |
| Tỷ lệ kiểm soát có owner và reviewer | Mức rõ ràng về trách nhiệm | Giảm phụ thuộc vào một cá nhân |
| Tỷ lệ kiểm soát tự động có giám sát lỗi | Khả năng phát hiện khi cơ chế tự động thất bại | Theo dõi nền tảng và cấu hình |
| Tỷ lệ ngoại lệ còn hiệu lực | Mức phụ thuộc vào ngoại lệ | Rà soát nguyên nhân và thời hạn |
| Tỷ lệ phát hiện được xử lý đúng SLA | Hiệu quả phản ứng sau khi kiểm soát phát hiện sai lệch | Xác định điểm nghẽn vận hành |
| Số lỗi thiết kế tái diễn | Chất lượng thiết kế và cải tiến | Phân tích nguyên nhân gốc |
| Tỷ lệ kiểm soát được kiểm tra đúng kỳ | Kỷ luật assurance | Theo dõi phạm vi kiểm tra |
| Mức giảm residual risk đã xác minh | Kết quả quản trị rủi ro | Đối chiếu với bằng chứng, không chỉ trạng thái dự án |

Không nên chỉ đo số lượng kiểm soát hoặc số tài liệu đã ban hành. Một hệ thống có nhiều kiểm soát vẫn có thể có khoảng trống nếu các biện pháp không bao phủ kịch bản trọng yếu hoặc phụ thuộc vào cùng một nền tảng.

## 20. Ví dụ thực hành: thiết kế kiểm soát cho tài khoản quản trị cloud

Một tổ chức vận hành hệ thống CRM trên cloud và lưu dữ liệu khách hàng. Đánh giá rủi ro cho thấy một số tài khoản quản trị có quyền rộng, có thể truy cập từ Internet và chưa được rà soát thường xuyên. Kịch bản là thông tin xác thực bị lộ, cho phép tác nhân truy cập production, thay đổi cấu hình hoặc lấy dữ liệu.

### Bước 1: Mục tiêu kiểm soát

- Chỉ danh tính quản trị đã xác minh mới được truy cập.
- Quyền quản trị được cấp theo nhu cầu và thời hạn.
- Thao tác nhạy cảm được phê duyệt và truy vết.
- Hoạt động bất thường được phát hiện và xử lý.
- Quyền có thể được thu hồi nhanh khi có sự cố hoặc thay đổi nhiệm vụ.

### Bước 2: Thiết kế các lớp kiểm soát

| Lớp | Kiểm soát | Mục tiêu |
|---|---|---|
| Phòng ngừa | MFA chống phishing và Conditional Access | Giảm khả năng sử dụng thông tin xác thực bị lộ |
| Phòng ngừa | Just-in-time access và quyền tối thiểu | Giảm thời gian và phạm vi quyền đặc quyền |
| Phòng ngừa | Phê duyệt độc lập cho thao tác nhạy cảm | Giảm lạm dụng quyền và sai sót |
| Phát hiện | Log phiên quản trị và cảnh báo hành vi bất thường | Phát hiện truy cập ngoài mẫu hoặc thay đổi bất thường |
| Khắc phục | Thu hồi phiên và quyền khi có dấu hiệu xâm nhập | Hạn chế tiếp tục truy cập |
| Phục hồi | Khôi phục cấu hình và dữ liệu từ nguồn có kiểm chứng | Giảm hậu quả khi cấu hình hoặc dữ liệu bị thay đổi |

### Bước 3: Đặc tả một kiểm soát

**Control ID:** IAM-PRIV-01  
**Tên:** Xác thực mạnh cho tài khoản quản trị con người  
**Mục tiêu:** Ngăn tài khoản quản trị con người truy cập tenant production nếu chưa đáp ứng phương thức xác thực được phê duyệt.  
**Phạm vi:** Tất cả tài khoản quản trị con người thuộc tenant production, gồm tài khoản nội bộ và tài khoản nhà cung cấp.  
**Hoạt động:** Áp dụng chính sách Conditional Access yêu cầu MFA chống phishing; chặn phương thức không đáp ứng; ghi nhận đăng nhập và ngoại lệ.  
**Trigger:** Mỗi lần đăng nhập và mỗi lần cấp mới hoặc thay đổi vai trò quản trị.  
**Owner:** IAM control owner.  
**Reviewer:** Security assurance hoặc người được phân công độc lập.  
**Bằng chứng:** Danh sách tài khoản từ nguồn IAM, báo cáo chính sách, log đăng nhập, danh sách ngoại lệ và kết quả kiểm tra.  
**Ngoại lệ:** Chỉ được đề xuất khi có lý do kỹ thuật, biện pháp bù trừ, owner và ngày hết hạn; phê duyệt theo chính sách.  
**Xử lý sai lệch:** Chặn truy cập hoặc thu hồi quyền, tạo ticket, điều tra và báo risk owner.  
**Tiêu chí đạt:** Mọi tài khoản con người trong phạm vi tuân thủ; mọi ngoại lệ được ghi nhận, phê duyệt, giới hạn và rà soát đúng hạn.

### Bước 4: Kiểm tra thiết kế

Nhóm rà soát xác minh danh sách tài khoản có bao gồm tài khoản nhà cung cấp và tài khoản quản trị ở các subscription hay không; kiểm tra khả năng bỏ qua chính sách bằng tài khoản cục bộ; xem xét quy trình khôi phục khi người dùng mất thiết bị xác thực; và kiểm tra log có được lưu độc lập với quyền quản trị production không.

### Bước 5: Kiểm tra triển khai và vận hành

Sau khi triển khai, nhóm kiểm tra cấu hình trên tenant, lấy mẫu tài khoản và thử đăng nhập theo các trường hợp được phép và bị chặn. Trong các kỳ tiếp theo, nhóm rà soát tài khoản mới, ngoại lệ, cảnh báo và thời gian xử lý sai lệch. Chỉ khi bằng chứng cho thấy phạm vi và hoạt động đáp ứng mục tiêu, tổ chức mới đánh giá lại residual risk.

## 21. Mẫu đặc tả kiểm soát

Có thể sử dụng mẫu sau khi thiết kế một kiểm soát mới hoặc cải tiến kiểm soát hiện có:

| Trường | Nội dung cần ghi |
|---|---|
| Control ID/name | Mã và tên kiểm soát |
| Linked risk(s) | Risk ID và kịch bản được xử lý |
| Control objective | Kết quả cần đạt |
| Risk mechanism | Nguyên nhân/đường xảy ra/hậu quả mà kiểm soát tác động |
| Control type | Phòng ngừa, phát hiện, khắc phục, phục hồi hoặc kết hợp |
| Implementation type | Thủ công, tự động hoặc kết hợp |
| Scope | Tài sản, hệ thống, dữ liệu, tài khoản, môi trường và loại giao dịch |
| Activity/logic | Các bước, quy tắc, ngưỡng và quyết định |
| Trigger/frequency | Điều kiện kích hoạt và tần suất |
| Owner/operator/reviewer | Người sở hữu, thực hiện và rà soát |
| Inputs/outputs | Dữ liệu đầu vào và kết quả đầu ra |
| Evidence | Bằng chứng, nguồn, vị trí lưu và thời hạn lưu |
| Exception process | Điều kiện, phê duyệt, bù trừ và ngày hết hạn |
| Failure response | Hành động khi kiểm soát không chạy hoặc không đạt |
| Dependencies | Hệ thống, dữ liệu, nhà cung cấp và kiểm soát phụ thuộc |
| Metrics/thresholds | Chỉ số, ngưỡng và SLA |
| Design review | Người rà soát, ngày và kết quả |
| Implementation/operation test | Kế hoạch kiểm tra triển khai và vận hành |
| Review trigger | Thay đổi hoặc sự kiện yêu cầu đánh giá lại |

## 22. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Bắt đầu từ công cụ thay vì kịch bản rủi ro | Công cụ có thể không xử lý nguyên nhân hoặc hậu quả chính | Xác định risk scenario và control objective trước |
| Mục tiêu kiểm soát quá chung | Không thể kiểm tra hoặc nghiệm thu | Mô tả kết quả, phạm vi và tiêu chí đạt cụ thể |
| Không xác định tổng thể | Một số tài khoản, hệ thống hoặc giao dịch bị bỏ sót | Dùng nguồn danh mục có owner và kiểm tra tính đầy đủ |
| Chỉ có kiểm soát phòng ngừa | Không phát hiện được khi phòng ngừa thất bại | Bổ sung phát hiện, ứng phó và phục hồi phù hợp |
| Dùng cùng một người yêu cầu và phê duyệt | Tăng nguy cơ gian lận và sai sót | Thiết kế phân tách nhiệm vụ và kiểm tra độc lập |
| Không thiết kế ngoại lệ | Ngoại lệ trở thành đường bỏ qua kiểm soát | Có quy trình, owner, bù trừ và thời hạn |
| Coi log là bằng chứng đầy đủ | Log có thể thiếu, bị sửa hoặc không được xử lý | Bảo vệ log, xác minh phạm vi và liên kết cảnh báo với hành động |
| Tự động hóa mà không giám sát lỗi | Kiểm soát có thể ngừng chạy mà không ai biết | Theo dõi trạng thái, cảnh báo và xử lý lỗi nền tảng |
| Thiết kế không xét phụ thuộc | Một lỗi nền tảng có thể làm nhiều kiểm soát thất bại | Lập bản đồ phụ thuộc và phương án thay thế |
| Đóng dự án là kết luận kiểm soát hiệu quả | Chưa có bằng chứng vận hành qua thời gian | Phân biệt design, implementation và operating effectiveness |
| Bỏ qua rủi ro thứ cấp | Kiểm soát tạo ra gián đoạn hoặc điểm tập trung mới | Đánh giá tác động phụ trước và sau triển khai |
| Không cập nhật khi kiến trúc thay đổi | Kiểm soát không còn phù hợp với phạm vi | Gắn rà soát thiết kế với change management |

## Tự kiểm tra

Trước khi phê duyệt một thiết kế kiểm soát, hãy tự hỏi:

- Kịch bản rủi ro và mục tiêu kiểm soát đã được liên kết rõ chưa?
- Kiểm soát tác động đến likelihood, impact hay cả hai?
- Loại kiểm soát và cách triển khai có phù hợp với bối cảnh không?
- Phạm vi có bao phủ tài sản, môi trường, tài khoản và phụ thuộc trọng yếu không?
- Trigger, tần suất, ngưỡng và SLA có đủ rõ không?
- Người yêu cầu, phê duyệt, thực hiện và rà soát có được phân tách phù hợp không?
- Ngoại lệ, lỗi kiểm soát và tình huống khẩn cấp có cách xử lý không?
- Bằng chứng có thể chứng minh phạm vi, thời điểm và kết quả không?
- Kiểm soát dùng chung có điểm phụ thuộc hoặc điểm lỗi đơn lẻ nào không?
- Rủi ro thứ cấp và tác động đến nghiệp vụ đã được đánh giá chưa?
- Có cách kiểm tra design effectiveness, implementation và operating effectiveness không?
- Owner, chỉ số và trigger rà soát lại đã được xác định chưa?

Nếu câu trả lời còn thiếu, cần ghi rõ khoảng trống và người chịu trách nhiệm hoàn thiện. Một thiết kế kiểm soát tốt phải có thể giải thích, triển khai, vận hành, kiểm tra và điều chỉnh khi bối cảnh thay đổi.

## Kết luận

Control design là quá trình chuyển kịch bản rủi ro thành mục tiêu và cơ chế kiểm soát có thể triển khai, vận hành và kiểm chứng. Thiết kế cần dựa trên nguyên nhân và hậu quả rủi ro, mức độ trọng yếu, khẩu vị, nghĩa vụ, kiến trúc và khả năng vận hành. Nó phải xác định rõ loại kiểm soát, phạm vi, trigger, tần suất, owner, quy tắc, ngoại lệ, bằng chứng và cách xử lý khi kiểm soát thất bại.

Tổ chức cần phân biệt hiệu quả thiết kế với việc triển khai và vận hành thực tế; kết hợp các lớp phòng ngừa, phát hiện, khắc phục và phục hồi; xem xét kiểm soát dùng chung, phụ thuộc và rủi ro thứ cấp; đồng thời kiểm tra hiệu quả bằng bằng chứng phù hợp. Khi thiết kế được liên kết với risk register và được rà soát theo thay đổi, kiểm soát trở thành một phần có thể giải trình của hệ thống quản trị rủi ro an toàn thông tin.
