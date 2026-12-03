# Access exception — Quản trị ngoại lệ truy cập

Trong hoạt động vận hành, đôi khi một người dùng, nhóm hoặc tài khoản dịch vụ cần quyền truy cập vượt khỏi cấu hình chuẩn đã được phê duyệt. Ví dụ, kỹ sư hỗ trợ cần quyền quản trị trong thời gian xử lý sự cố; chuyên gia dữ liệu cần truy cập một tập dữ liệu ngoài vai trò thông thường; hoặc nhà cung cấp cần kết nối có kiểm soát để khắc phục lỗi. Nhu cầu có thể hợp lý, nhưng việc cấp quyền ngoài chuẩn làm thay đổi rủi ro mà tổ chức đang chấp nhận.

**Access exception (ngoại lệ truy cập)** là quyết định có thời hạn, có phạm vi và có người chịu trách nhiệm, cho phép một danh tính thực hiện quyền truy cập khác với chính sách, tiêu chuẩn hoặc cấu hình IAM thông thường trong điều kiện được xác định. Ngoại lệ phải có lý do nghiệp vụ, đánh giá rủi ro, biện pháp kiểm soát bù đắp, cấp phê duyệt phù hợp, giám sát và điều kiện kết thúc.

Ngoại lệ truy cập không phải là quyền mặc định mới. Nó chỉ áp dụng cho danh tính, tài nguyên, hành động, mục đích và khoảng thời gian đã được phê duyệt. Khi nhu cầu kết thúc, quyền ngoại lệ phải được thu hồi và xác minh. Nếu nhu cầu trở thành thường xuyên, tổ chức cần đánh giá lại vai trò hoặc thiết kế quyền chuẩn thay vì gia hạn ngoại lệ vô thời hạn.

Trong module SECURITY_GOVERNANCE_RISK, quản trị ngoại lệ truy cập kết nối IAM với khẩu vị rủi ro, phân tách nhiệm vụ, quản lý rủi ro, giám sát kiểm soát và bằng chứng kiểm toán. Mục tiêu là xử lý nhu cầu hợp lệ mà vẫn duy trì trách nhiệm giải trình và giới hạn rủi ro.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích ngoại lệ truy cập và phân biệt với yêu cầu cấp quyền thông thường, quyền khẩn cấp và chấp nhận rủi ro.
- Xác định phạm vi, loại ngoại lệ và các điều kiện cần xem xét.
- Đánh giá lý do nghiệp vụ, mức độ nhạy cảm, tác động và rủi ro của quyền vượt chuẩn.
- Đề xuất biện pháp kiểm soát bù đắp tương xứng với rủi ro.
- Phân định trách nhiệm yêu cầu, đánh giá, phê duyệt, cấp quyền và giám sát.
- Thiết lập thời hạn, điều kiện gia hạn, rà soát và thu hồi.
- Quản lý quyền truy cập khẩn cấp theo cơ chế break-glass.
- Lưu bằng chứng và sử dụng chỉ số để cải thiện quản trị ngoại lệ.

## 1. Ngoại lệ truy cập là gì?

Chính sách IAM xác định cách tổ chức tạo, cấp, thay đổi, rà soát và thu hồi quyền truy cập. Chính sách có thể quy định vai trò chuẩn, quyền tối thiểu, xác thực đa yếu tố, phân tách nhiệm vụ, thời hạn phiên, điều kiện truy cập từ xa và yêu cầu phê duyệt.

Ngoại lệ phát sinh khi nhu cầu cụ thể không thể đáp ứng bằng quyền chuẩn hoặc quy trình thông thường. Ví dụ, một quản trị viên ứng dụng cần tạm thời đọc log nhạy cảm để điều tra sự cố, trong khi vai trò vận hành thông thường không cho phép truy cập dữ liệu đó.

Một ngoại lệ hợp lệ cần trả lời được các câu hỏi:

1. Ai hoặc danh tính nào cần quyền?
2. Cần truy cập tài nguyên nào và thực hiện hành động gì?
3. Vì sao quyền chuẩn không đáp ứng được nhu cầu?
4. Quyền cần thiết trong bao lâu và vào thời điểm nào?
5. Rủi ro nào phát sinh khi cấp quyền?
6. Kiểm soát nào sẽ giảm thiểu rủi ro?
7. Ai đánh giá, ai phê duyệt và ai xác minh việc thu hồi?
8. Bằng chứng nào chứng minh quyền chỉ được sử dụng trong phạm vi cho phép?

### Các thành phần của một ngoại lệ

- **Danh tính:** người dùng, tài khoản dịch vụ, workload identity hoặc danh tính nhà cung cấp.
- **Tài nguyên:** hệ thống, ứng dụng, dữ liệu, môi trường, tenant hoặc vùng mạng.
- **Hành động:** đọc, ghi, sửa, xóa, xuất dữ liệu, cấu hình, quản trị hoặc thực thi.
- **Điều kiện:** thiết bị, vị trí, mạng, phương thức xác thực, phiên và yêu cầu giám sát.
- **Thời hạn:** thời điểm bắt đầu, hết hạn và các cửa sổ được phép sử dụng.
- **Lý do:** nhu cầu nghiệp vụ, sự cố, nghĩa vụ hoặc tình huống đặc biệt.
- **Rủi ro và kiểm soát:** đánh giá rủi ro vốn có, biện pháp bù đắp và rủi ro còn lại.
- **Trách nhiệm:** người yêu cầu, chủ sở hữu tài nguyên, người phê duyệt và người giám sát.
- **Bằng chứng:** yêu cầu, quyết định, cấu hình, nhật ký và xác nhận thu hồi.

## 2. Phân biệt ngoại lệ truy cập với các hoạt động IAM khác

Phân biệt đúng giúp tránh dùng quy trình ngoại lệ cho những nhu cầu có thể xử lý bằng cơ chế chuẩn.

| Hoạt động | Bản chất | Cách quản trị |
|---|---|---|
| Yêu cầu cấp quyền thông thường | Người dùng cần quyền thuộc vai trò hoặc nhiệm vụ đã định nghĩa | Quy trình request/approval và provisioning chuẩn |
| Thay đổi vai trò | Công việc hoặc trách nhiệm thay đổi lâu dài | Cập nhật role, entitlement và hồ sơ nhân sự |
| Ngoại lệ truy cập | Cần quyền khác chuẩn trong phạm vi đặc biệt | Đánh giá rủi ro, phê duyệt ngoại lệ, giới hạn và hết hạn |
| Quyền đặc quyền | Quyền có khả năng thay đổi hệ thống hoặc dữ liệu quan trọng | PAM, phê duyệt, giám sát phiên và rà soát đặc biệt |
| Truy cập khẩn cấp | Quyền cần kích hoạt nhanh để xử lý sự cố hoặc bảo vệ hoạt động | Break-glass, ghi nhận lý do, giám sát và review hồi cứu |
| Chấp nhận rủi ro | Người có thẩm quyền chấp nhận rủi ro còn lại theo quy định | Hồ sơ risk acceptance, thời hạn và điều kiện xem xét |
| Miễn trừ kiểm soát | Cho phép không áp dụng một kiểm soát cụ thể | Quy trình exception của kiểm soát tương ứng; có thể liên quan IAM nhưng phạm vi rộng hơn |

### Ngoại lệ không đồng nghĩa với chấp nhận mọi rủi ro

Phê duyệt quyền truy cập ngoại lệ không tự động cho phép vi phạm pháp luật, hợp đồng, nghĩa vụ bảo vệ dữ liệu hoặc yêu cầu bắt buộc. Nếu có nghĩa vụ không thể miễn trừ, yêu cầu phải bị từ chối hoặc được chuyển sang phương án tuân thủ khác.

### Ngoại lệ không phải cách cấp quyền lâu dài

Nếu một nhiệm vụ xuất hiện thường xuyên và có thể dự đoán, tổ chức nên xem xét thiết kế vai trò, quy trình hoặc kiến trúc quyền phù hợp. Ngoại lệ lặp lại có thể cho thấy role model thiếu chính xác hoặc quy trình nghiệp vụ chưa được thiết kế tốt.

## 3. Phạm vi áp dụng

Ngoại lệ truy cập có thể liên quan đến nhiều loại danh tính và tài nguyên.

### Danh tính con người

- Nhân viên cần quyền ngoài vai trò hiện tại.
- Nhân sự hỗ trợ hoặc trực vận hành.
- Chuyên gia kiểm toán, điều tra hoặc tư vấn.
- Nhân sự tạm thời, thực tập hoặc cộng tác viên.
- Nhân viên nhà cung cấp hoặc đối tác.

### Danh tính phi con người

- Tài khoản dịch vụ.
- Workload identity, service principal hoặc application identity.
- Tài khoản tự động hóa và pipeline.
- Tài khoản tích hợp hệ thống.
- Tác nhân phần mềm cần quyền đặc biệt trong một nhiệm vụ.

Ngoại lệ cho danh tính phi con người vẫn phải có chủ sở hữu chịu trách nhiệm, mục đích, phạm vi, thời hạn hoặc điều kiện kết thúc, quản lý bí mật và giám sát. Không được tạo tài khoản dùng chung vô chủ để né quy trình.

### Tài nguyên và môi trường

- Hệ thống sản xuất và môi trường chứa dữ liệu thật.
- Cơ sở dữ liệu, kho dữ liệu và nền tảng phân tích.
- Hệ thống quản trị danh tính và quyền đặc quyền.
- Hạ tầng cloud, mạng, container và nền tảng triển khai.
- Repository, công cụ CI/CD và kho artifact.
- Hệ thống tài chính, nhân sự, khách hàng và dữ liệu cá nhân.
- Cổng hỗ trợ, VPN, VDI và công cụ truy cập từ xa.

### Loại quyền

Ngoại lệ có thể liên quan quyền đọc, ghi, xóa, xuất, chia sẻ, quản trị, thay đổi cấu hình, tạo danh tính, cấp quyền cho người khác hoặc truy cập dữ liệu ngoài phạm vi thông thường. Quyền có khả năng cấp tiếp quyền cho danh tính khác cần được xem xét đặc biệt.

## 4. Nguyên tắc quản trị ngoại lệ

### Quyền tối thiểu

Chỉ cấp các hành động và tài nguyên cần cho mục đích đã nêu. Nếu người dùng chỉ cần đọc log, không cấp quyền quản trị toàn bộ hệ thống.

### Có thời hạn và tự động kết thúc

Ngoại lệ phải có ngày hết hạn hoặc điều kiện kết thúc xác định. Ưu tiên cấp quyền theo phiên hoặc theo thời gian ngắn phù hợp với nhiệm vụ. Hệ thống cần hỗ trợ tự động thu hồi khi hết hạn.

### Danh tính cá nhân và truy vết

Mỗi hành động cần gắn với một danh tính xác định. Hạn chế tài khoản dùng chung; nếu một cơ chế kỹ thuật đặc biệt buộc phải sử dụng, cần có kiểm soát định danh người kích hoạt, quản lý bí mật và ghi log đầy đủ.

### Phê duyệt độc lập

Người yêu cầu không tự phê duyệt ngoại lệ của mình. Chủ sở hữu tài nguyên, quản lý nghiệp vụ và người có thẩm quyền rủi ro cần tham gia theo mức độ ảnh hưởng.

### Kiểm soát bù đắp

Khi không thể đáp ứng một yêu cầu chuẩn, phải xác định biện pháp khác để giảm rủi ro. Biện pháp cần có người chịu trách nhiệm, cách vận hành và bằng chứng kiểm tra.

### Minh bạch và có thể kiểm toán

Lý do, quyết định, cấu hình quyền, thời điểm sử dụng, hoạt động giám sát và kết quả thu hồi phải được ghi lại.

### Không gia hạn tự động

Gia hạn là một quyết định mới. Người phê duyệt cần xem xét nhu cầu còn tồn tại, hoạt động thực tế, sự kiện bất thường và khả năng thay thế bằng quyền chuẩn.

### Rà soát theo rủi ro

Ngoại lệ truy cập tới dữ liệu nhạy cảm, môi trường sản xuất, quyền quản trị hoặc khả năng cấp quyền cho người khác cần kiểm tra sâu hơn và giám sát chặt hơn.

## 5. Các loại ngoại lệ truy cập thường gặp

### Ngoại lệ về vai trò

Người dùng cần một entitlement nằm ngoài role được gán. Ví dụ, nhân viên hỗ trợ cần đọc một phần dữ liệu nghiệp vụ để điều tra ticket.

### Ngoại lệ về mức đặc quyền

Người dùng cần quyền quản trị hoặc quyền có khả năng thay đổi cấu hình, tạo tài khoản, thay đổi chính sách hay truy cập dữ liệu nhạy cảm.

### Ngoại lệ về phân tách nhiệm vụ

Một cá nhân cần thực hiện hai bước thông thường phải do hai người khác nhau đảm nhiệm, chẳng hạn vừa tạo vừa phê duyệt giao dịch. Đây là ngoại lệ có rủi ro gian lận và cần kiểm soát đặc biệt.

### Ngoại lệ về thời gian

Quyền được sử dụng ngoài giờ, trong cửa sổ bảo trì hoặc trong một khoảng thời gian khác với lịch thông thường.

### Ngoại lệ về vị trí hoặc thiết bị

Truy cập từ địa điểm, mạng hoặc thiết bị không thuộc cấu hình thông thường. Cần đánh giá xác thực, trạng thái thiết bị và khả năng giám sát.

### Ngoại lệ về phương thức xác thực

Người dùng không thể sử dụng phương thức xác thực chuẩn trong một tình huống đặc biệt. Việc thay thế MFA, thiết bị xác thực hoặc điều kiện xác thực cần được kiểm soát chặt và có thời hạn.

### Ngoại lệ về dữ liệu

Người dùng cần xem, xuất hoặc xử lý dữ liệu ngoài phạm vi phân loại hoặc mục đích thông thường. Cần đánh giá quyền riêng tư, mục đích, tối thiểu hóa và nghĩa vụ lưu giữ.

### Ngoại lệ cho nhà cung cấp

Nhân sự bên ngoài cần quyền truy cập hệ thống nội bộ hoặc môi trường sản xuất để hỗ trợ. Phải gắn quyền với hợp đồng, phạm vi công việc, người bảo trợ nội bộ và điều kiện kết thúc.

### Ngoại lệ cho tài khoản dịch vụ

Một workload cần quyền bổ sung tạm thời để hoàn thành migration, tích hợp hoặc tác vụ đặc biệt. Phải có chủ sở hữu kỹ thuật và giới hạn tài nguyên/hành động.

## 6. Khi nào không nên chấp nhận ngoại lệ?

Một số yêu cầu cần bị từ chối hoặc thiết kế lại.

- Yêu cầu vi phạm pháp luật, nghĩa vụ hợp đồng hoặc lệnh bảo toàn dữ liệu.
- Không xác định được người dùng, chủ sở hữu hoặc người chịu trách nhiệm.
- Không có mục đích nghiệp vụ hợp lệ hoặc phạm vi quá mơ hồ.
- Yêu cầu quyền rộng hơn đáng kể so với nhiệm vụ và không có lý do thuyết phục.
- Không thể ghi nhận hoặc truy vết hành động.
- Không có biện pháp giảm thiểu cho rủi ro nghiêm trọng.
- Người yêu cầu từ chối điều kiện giám sát hoặc xác thực bắt buộc.
- Quyền có thể gây hậu quả nghiêm trọng vượt khẩu vị rủi ro và không có cấp thẩm quyền phù hợp để xử lý.
- Ngoại lệ được yêu cầu lặp đi lặp lại nhưng không có kế hoạch khắc phục nguyên nhân.
- Tài khoản hoặc hệ thống không được quản lý, không thể xác minh trạng thái bảo mật.

Nếu một yêu cầu không thể chấp nhận, người xử lý cần ghi rõ lý do và đề xuất phương án thay thế như sử dụng tài khoản có quyền giới hạn, nhờ người có quyền thực hiện thao tác, tạo báo cáo đã lọc hoặc thay đổi quy trình nghiệp vụ.

## 7. Đánh giá rủi ro của ngoại lệ

Đánh giá rủi ro cần dựa trên quyền được yêu cầu, tài nguyên, danh tính, điều kiện truy cập và hậu quả nếu quyền bị sử dụng sai.

### Xác định bối cảnh

Thu thập:

- Danh tính và trạng thái nhân sự/nhà cung cấp.
- Mục đích và nhiệm vụ cụ thể.
- Tài nguyên và môi trường.
- Hành động được yêu cầu.
- Loại và độ nhạy cảm của dữ liệu.
- Thời gian, địa điểm, thiết bị và mạng.
- Quyền hiện có và các quyền liên quan.
- Hệ thống có ghi log và hỗ trợ thu hồi không.
- Mức độ quan trọng của dịch vụ và phụ thuộc.

### Xác định mối đe dọa và kịch bản

Ví dụ:

- Tài khoản bị chiếm dụng và dùng để xuất dữ liệu.
- Người dùng cố ý vượt phạm vi nhiệm vụ.
- Quyền quản trị bị dùng để thay đổi log hoặc tạo tài khoản ẩn.
- Nhà cung cấp tiếp tục truy cập sau khi kết thúc hợp đồng.
- Tài khoản dịch vụ bị lộ bí mật và dùng để di chuyển ngang.
- Một người vừa tạo vừa phê duyệt giao dịch, dẫn đến gian lận không bị phát hiện.
- Quyền tạm thời không tự hết hạn và trở thành quyền tồn tại lâu dài.

### Đánh giá tác động

Xem xét tác động đến:

- Tính bí mật của thông tin.
- Tính toàn vẹn của dữ liệu và cấu hình.
- Tính sẵn sàng của hệ thống.
- Quyền và lợi ích của cá nhân.
- Khách hàng và hoạt động kinh doanh.
- Nghĩa vụ pháp lý, hợp đồng và tuân thủ.
- Khả năng điều tra, phát hiện và khôi phục.

### Đánh giá khả năng xảy ra

Xem xét mức độ hấp dẫn của tài nguyên, khả năng khai thác quyền, mức bảo vệ danh tính, trạng thái thiết bị, chất lượng giám sát, lịch sử sự cố và thời gian quyền tồn tại.

### Rủi ro vốn có và rủi ro còn lại

Rủi ro vốn có được đánh giá trước khi áp dụng biện pháp bù đắp. Rủi ro còn lại được đánh giá sau khi xem xét hiệu lực của các biện pháp. Quyết định ngoại lệ cần dựa trên rủi ro còn lại và thẩm quyền chấp nhận phù hợp.

### Ví dụ bảng đánh giá

| Kịch bản | Tác động | Kiểm soát cần cân nhắc |
|---|---|---|
| Nhà cung cấp dùng quyền quản trị ngoài mục đích | Thay đổi hệ thống hoặc truy cập dữ liệu trái phép | Tài khoản cá nhân, JIT, MFA, PAM, giới hạn phiên và giám sát |
| Nhân viên xuất dữ liệu vượt phạm vi | Lộ dữ liệu cá nhân hoặc bí mật kinh doanh | Bộ lọc dữ liệu, quyền chỉ đọc, hạn mức xuất, phê duyệt và DLP |
| Quyền không hết hạn | Truy cập kéo dài sau khi nhu cầu kết thúc | Hết hạn tự động, owner, nhắc hạn và rà soát |
| Một người thực hiện hai bước kiểm soát | Gian lận hoặc sai sót không được phát hiện | Người kiểm tra độc lập, hạn mức và đối soát |
| Tài khoản dịch vụ có quyền quá rộng | Lạm dụng hoặc di chuyển ngang khi bí mật bị lộ | Scope hẹp, secret vault, rotation và giám sát hành vi |

## 8. Biện pháp kiểm soát bù đắp

Kiểm soát bù đắp là biện pháp giảm rủi ro khi một yêu cầu chuẩn không thể đáp ứng trong trường hợp cụ thể. Biện pháp phải thực sự kiểm soát được kịch bản rủi ro và có thể xác minh.

### Kiểm soát danh tính và xác thực

- Dùng danh tính cá nhân thay vì tài khoản dùng chung.
- Bắt buộc MFA hoặc phương thức mạnh hơn theo mức rủi ro.
- Xác minh thiết bị và trạng thái tuân thủ.
- Giới hạn vị trí, mạng hoặc điều kiện truy cập khi phù hợp.
- Sử dụng tài khoản tạm thời và tự động hết hạn.

### Giới hạn quyền

- Chỉ cấp quyền đọc nếu không cần ghi.
- Giới hạn theo đối tượng, tenant, bản ghi hoặc trường dữ liệu.
- Dùng Just-in-Time (JIT) hoặc Just-Enough-Administration (JEA).
- Tách quyền thực hiện và quyền phê duyệt.
- Hạn chế thao tác xóa, xuất dữ liệu hoặc thay đổi cấu hình.
- Cấm cấp quyền tiếp cho danh tính khác nếu không có nhu cầu được duyệt.

### Kiểm soát phiên và truy cập đặc quyền

- Dùng Privileged Access Management (PAM).
- Yêu cầu phê duyệt trước khi mở phiên.
- Ghi nhận lệnh, thao tác hoặc phiên truy cập theo khả năng hệ thống.
- Giới hạn thời lượng phiên và tự động ngắt khi hết hạn.
- Sử dụng jump host hoặc môi trường truy cập được kiểm soát.
- Yêu cầu người giám sát độc lập trong thao tác nhạy cảm.

### Giám sát và phát hiện

- Tăng mức ghi log trong thời gian ngoại lệ.
- Cảnh báo khi truy cập ngoài thời gian hoặc phạm vi.
- Theo dõi xuất dữ liệu, thay đổi quyền và thao tác quản trị.
- Rà soát hoạt động sau mỗi phiên với quyền rủi ro cao.
- Đối chiếu hoạt động với ticket hoặc nhiệm vụ đã phê duyệt.

### Giảm thiểu dữ liệu

- Cung cấp dữ liệu đã ẩn danh hoặc giả danh khi đủ dùng.
- Giới hạn tập dữ liệu, trường dữ liệu và thời gian truy cập.
- Cung cấp báo cáo tổng hợp thay cho quyền truy vấn trực tiếp.
- Hạn chế tải xuống hoặc lưu cục bộ.
- Dùng môi trường kiểm thử với dữ liệu giả lập.

### Kiểm soát quy trình

- Yêu cầu người thứ hai xác nhận thao tác.
- Thực hiện đối soát độc lập sau giao dịch.
- Yêu cầu ticket và bằng chứng cho từng hành động.
- Giới hạn ngoại lệ theo một cửa sổ bảo trì.
- Có phương án quay lui và người giám sát.

### Chọn biện pháp phù hợp

Không phải cứ thêm nhiều biện pháp là rủi ro giảm tương ứng. Biện pháp cần nhắm vào kịch bản cụ thể, có thể vận hành trong thời gian ngoại lệ và không tạo ra rủi ro mới. Ví dụ, bật ghi màn hình phiên quản trị nhưng không bảo vệ log hoặc không có người rà soát thì hiệu lực kiểm soát có thể thấp.

## 9. Quy trình yêu cầu và phê duyệt ngoại lệ

Quy trình cần nhất quán để người yêu cầu biết thông tin cần cung cấp và người phê duyệt có đủ cơ sở ra quyết định.

1. **Gửi yêu cầu:** nêu danh tính, tài nguyên, hành động, mục đích và thời hạn.
2. **Kiểm tra đầy đủ:** xác minh owner, sponsor, trạng thái danh tính và thông tin nghiệp vụ.
3. **Xác định chính sách bị lệch:** chỉ rõ quyền hoặc điều kiện chuẩn nào không thể đáp ứng.
4. **Đánh giá rủi ro:** phân tích tác động, kịch bản lạm dụng và rủi ro vốn có.
5. **Đề xuất kiểm soát:** xác định biện pháp bù đắp, giám sát và điều kiện thu hồi.
6. **Thẩm định:** IAM, an toàn thông tin, chủ sở hữu dữ liệu hoặc pháp chế tham gia khi cần.
7. **Phê duyệt:** người có thẩm quyền quyết định theo mức rủi ro và khẩu vị rủi ro.
8. **Cấp quyền:** triển khai đúng danh tính, tài nguyên, hành động và thời hạn.
9. **Giám sát:** theo dõi sử dụng, cảnh báo và điều kiện phát sinh.
10. **Rà soát hoặc gia hạn:** xác nhận nhu cầu vẫn tồn tại và kiểm soát còn hiệu lực.
11. **Thu hồi:** vô hiệu hóa quyền và bí mật liên quan khi hết hạn hoặc không còn nhu cầu.
12. **Đóng hồ sơ:** lưu bằng chứng, xác nhận thu hồi và ghi nhận bài học.

### Thông tin tối thiểu trong biểu mẫu yêu cầu

- Mã yêu cầu và ngày gửi.
- Người dùng hoặc định danh workload.
- Quản lý trực tiếp và sponsor nghiệp vụ.
- Hệ thống, môi trường, dữ liệu và tài nguyên.
- Vai trò/quyền hiện tại và quyền ngoại lệ yêu cầu.
- Hành động cụ thể cần thực hiện.
- Lý do quyền chuẩn không đáp ứng.
- Ngày bắt đầu, ngày hết hạn và cửa sổ sử dụng.
- Đánh giá tác động và kịch bản rủi ro.
- Biện pháp bù đắp và cách giám sát.
- Người đánh giá và người phê duyệt.
- Điều kiện thu hồi và tiêu chí hoàn tất.

### Kiểm tra tính đầy đủ

Yêu cầu mơ hồ như “cần admin để hỗ trợ” không đủ cơ sở phê duyệt. Người yêu cầu cần nêu thao tác cụ thể, môi trường, thời gian và kết quả mong muốn. Nếu chưa rõ quyền tối thiểu, IAM hoặc chủ sở hữu hệ thống cần làm rõ trước khi cấp.

## 10. Thẩm quyền phê duyệt

Thẩm quyền cần được xác định theo loại quyền, mức nhạy cảm của tài nguyên, tác động và mức rủi ro còn lại.

### Các bên tham gia

| Vai trò | Trách nhiệm |
|---|---|
| Người yêu cầu | Nêu mục đích, phạm vi, thời hạn và cam kết tuân thủ |
| Quản lý/sponsor | Xác nhận nhu cầu nghiệp vụ và thời gian cần quyền |
| Chủ sở hữu tài nguyên | Xác nhận phạm vi dữ liệu, hệ thống và điều kiện truy cập |
| IAM | Kiểm tra role, entitlement, xung đột quyền và triển khai kỹ thuật |
| An toàn thông tin | Đánh giá rủi ro, kiểm soát bù đắp và giám sát |
| Privacy/DPO | Đánh giá tác động khi liên quan dữ liệu cá nhân |
| Pháp chế/compliance | Xem xét nghĩa vụ pháp lý, hợp đồng và yêu cầu bắt buộc |
| Người có thẩm quyền rủi ro | Phê duyệt hoặc từ chối rủi ro còn lại theo thẩm quyền |
| Vận hành/Service owner | Theo dõi hoạt động, điều phối và xác minh kết thúc |

### Nguyên tắc phân quyền phê duyệt

- Người yêu cầu không tự phê duyệt.
- Chủ sở hữu tài nguyên xác nhận phạm vi và mục đích truy cập.
- Quyền đặc quyền hoặc dữ liệu nhạy cảm cần cấp phê duyệt cao hơn.
- Ngoại lệ vi phạm phân tách nhiệm vụ cần đánh giá gian lận và đối soát độc lập.
- Rủi ro vượt thẩm quyền của quản lý trực tiếp phải được chuyển cấp.
- Người cấp quyền kỹ thuật không tự thay thế quyết định chấp nhận rủi ro.

### Ma trận minh họa

| Loại yêu cầu | Phê duyệt tối thiểu tham khảo | Kiểm soát bổ sung |
|---|---|---|
| Quyền đọc dữ liệu nội bộ ít nhạy cảm | Quản lý và owner dữ liệu | Hạn mức thời gian, log truy cập |
| Quyền ghi lên hệ thống nghiệp vụ | Quản lý và owner hệ thống | Test/đối soát, giới hạn hành động |
| Truy cập dữ liệu cá nhân nhạy cảm | Owner dữ liệu và cấp được ủy quyền; privacy tham vấn khi cần | Giảm thiểu dữ liệu, log và kiểm soát xuất |
| Quyền quản trị sản xuất | Owner hệ thống và cấp phê duyệt rủi ro phù hợp | PAM, JIT, MFA, giám sát phiên |
| Ngoại lệ phân tách nhiệm vụ | Chủ sở hữu quy trình và cấp có thẩm quyền | Kiểm tra độc lập, hạn mức và đối soát |
| Truy cập nhà cung cấp | Sponsor nội bộ và owner hệ thống; security theo mức rủi ro | Danh tính cá nhân, thiết bị, thời hạn và giám sát |
| Break-glass | Cơ chế khẩn cấp được phê duyệt trước; review hồi cứu | Alert, ghi log và xác minh sau sử dụng |

Ma trận này là ví dụ để thiết kế quy trình. Tổ chức cần quy định thẩm quyền chính thức, ngưỡng rủi ro và vai trò thay thế trong chính sách nội bộ.

## 11. Cấp quyền ngoại lệ an toàn

Sau khi được phê duyệt, IAM hoặc quản trị hệ thống phải triển khai chính xác nội dung quyết định.

### Xác minh danh tính

Kiểm tra tài khoản thuộc đúng người hoặc workload, đang hoạt động, có sponsor và không bị khóa. Với nhà cung cấp, đối chiếu trạng thái hợp đồng và người bảo trợ nội bộ.

### Triển khai quyền

- Gán đúng entitlement hoặc role ngoại lệ.
- Giới hạn tài nguyên và hành động.
- Thiết lập thời hạn hết hiệu lực.
- Bật xác thực và điều kiện truy cập đã phê duyệt.
- Gắn quyền với ticket hoặc mã ngoại lệ.
- Cấu hình log và cảnh báo.
- Không dùng quyền cao hơn vì thuận tiện triển khai.

### Kiểm tra sau cấp

Xác minh quyền thực tế trên hệ thống trùng với quyết định. Kiểm tra cả quyền kế thừa, nhóm, role lồng nhau, quyền gián tiếp và khả năng truy cập qua API hoặc tài khoản dịch vụ.

### Thông báo điều kiện sử dụng

Người được cấp quyền cần được thông báo mục đích, thời hạn, hành động được phép, hoạt động bị cấm, yêu cầu giám sát và đầu mối báo sự cố. Nếu quyền chỉ dùng trong một cửa sổ, cần làm rõ thời điểm có thể kích hoạt.

## 12. Giám sát trong thời gian ngoại lệ

Giám sát phải tương xứng với quyền và rủi ro. Mục tiêu là phát hiện sử dụng sai phạm vi, hành vi bất thường và việc kiểm soát bù đắp không còn hiệu lực.

### Nội dung theo dõi

- Thời điểm đăng nhập và kết thúc phiên.
- Địa chỉ mạng, thiết bị và phương thức xác thực.
- Tài nguyên được truy cập.
- Hành động đọc, ghi, xóa, xuất hoặc thay đổi cấu hình.
- Thay đổi quyền và tạo danh tính mới.
- Truy cập ngoài cửa sổ đã phê duyệt.
- Thao tác bị từ chối hoặc hành vi bất thường.
- Tắt logging, thay đổi cấu hình giám sát hoặc xóa bằng chứng.

### Cảnh báo

Có thể tạo cảnh báo khi:

- Truy cập từ thiết bị hoặc vị trí không được phép.
- Sử dụng quyền ngoài thời gian đã duyệt.
- Xuất dữ liệu vượt ngưỡng.
- Truy cập nhiều tài nguyên không liên quan đến nhiệm vụ.
- Tạo tài khoản, token hoặc quyền mới.
- Thay đổi log, chính sách IAM hoặc cấu hình bảo vệ.
- Tài khoản ngoại lệ không hoạt động trong thời gian dài nhưng vẫn còn quyền.

### Rà soát hoạt động

Với quyền rủi ro cao, người giám sát cần đối chiếu log với ticket và mục đích đã phê duyệt. Nếu có dấu hiệu sử dụng sai, phải tạm dừng hoặc thu hồi quyền và kích hoạt quy trình ứng phó phù hợp.

### Giới hạn của giám sát

Log không tự chứng minh mọi hành động đều hợp lệ. Cần bảo đảm log đầy đủ, đồng bộ thời gian, bảo vệ khỏi sửa đổi và có người hoặc hệ thống phân tích. Nếu không thể giám sát một quyền có rủi ro cao, cần giảm phạm vi hoặc từ chối ngoại lệ.

## 13. Thời hạn, rà soát và gia hạn

Thời hạn phải phản ánh khoảng thời gian thực sự cần thiết để hoàn thành nhiệm vụ.

### Thiết lập thời hạn

- Chọn thời điểm bắt đầu rõ ràng.
- Đặt ngày và giờ hết hạn.
- Ưu tiên quyền theo phiên hoặc theo yêu cầu JIT.
- Tự động thu hồi khi hết hạn.
- Tránh ngày hết hạn mở hoặc quyền không thời hạn.
- Đặt thời gian tối đa theo mức rủi ro trong chính sách.

### Rà soát trước khi hết hạn

Hệ thống hoặc owner cần nhắc trước khi hết hạn để đánh giá nhu cầu. Rà soát cần xác nhận:

- Nhiệm vụ còn tồn tại không?
- Quyền đã được sử dụng như thế nào?
- Có phát hiện hoặc cảnh báo bất thường không?
- Biện pháp bù đắp còn hiệu lực không?
- Có thể chuyển sang vai trò chuẩn hoặc phương án khác không?
- Có cần giảm quyền hoặc rút ngắn thời hạn không?

### Điều kiện gia hạn

Gia hạn phải có lý do mới hoặc xác nhận nhu cầu tiếp tục, đánh giá hoạt động đã diễn ra và phê duyệt theo thẩm quyền. Không được gia hạn chỉ vì hệ thống chưa tự thu hồi hoặc người dùng vẫn đang giữ quyền.

### Ngoại lệ lặp lại

Nếu cùng một người hoặc nhóm liên tục xin một quyền tương tự, IAM cần phân tích nguyên nhân. Có thể cần thiết kế role mới, cải tiến quy trình, bổ sung chức năng hỗ trợ hoặc thay đổi kiến trúc.

## 14. Thu hồi và đóng ngoại lệ

Ngoại lệ phải kết thúc đúng thời điểm và được xác minh trên hệ thống thực tế.

### Điều kiện thu hồi

- Đến ngày hết hạn.
- Nhiệm vụ hoàn thành.
- Người dùng thay đổi vị trí hoặc rời tổ chức.
- Hợp đồng nhà cung cấp kết thúc.
- Mục đích truy cập không còn hợp lệ.
- Phát hiện hành vi bất thường hoặc vi phạm điều kiện.
- Biện pháp bù đắp không còn hoạt động.
- Rủi ro vượt ngưỡng chấp nhận.

### Các bước thu hồi

1. Vô hiệu hóa entitlement hoặc role ngoại lệ.
2. Kết thúc phiên đang hoạt động nếu phù hợp.
3. Thu hồi token, khóa, chứng thư hoặc thông tin xác thực liên quan.
4. Gỡ quyền nhóm, role lồng nhau và quyền kế thừa.
5. Thu hồi quyền trên hệ thống tích hợp hoặc nhà cung cấp phụ.
6. Kiểm tra tài khoản không còn truy cập bằng đường thay thế.
7. Lưu bằng chứng và xác nhận của owner.
8. Đóng ticket và cập nhật sổ đăng ký ngoại lệ.

### Xác minh thu hồi

Không chỉ dựa vào trạng thái trong công cụ IAM. Cần kiểm tra quyền hiệu lực trên ứng dụng, cloud, database, VPN, API và các hệ thống có bản sao entitlement. Nếu quyền chưa thể thu hồi, phải tạo hành động khắc phục, giới hạn tạm thời và chuyển cấp.

### Rà soát sau thu hồi

Với ngoại lệ đặc quyền hoặc liên quan dữ liệu nhạy cảm, cần xem xét log trong suốt thời gian sử dụng để xác nhận không có hành động ngoài phạm vi. Nếu phát hiện dấu hiệu vi phạm, mở quy trình sự cố và bảo toàn bằng chứng.

## 15. Truy cập khẩn cấp và break-glass

Break-glass là cơ chế truy cập đặc biệt để xử lý tình huống khẩn cấp khi quy trình thông thường không đáp ứng được thời gian cần thiết. Cơ chế này thường liên quan quyền rất cao, do đó phải được thiết kế, thử nghiệm và giám sát trước khi xảy ra sự cố.

### Khi nào sử dụng

- Hệ thống định danh chính không khả dụng.
- Sự cố nghiêm trọng đe dọa tính sẵn sàng hoặc an toàn hệ thống.
- Cần khôi phục dịch vụ nhưng quyền quản trị thông thường không thể sử dụng.
- Cần ngăn chặn thiệt hại đang diễn ra và không thể chờ quy trình phê duyệt chuẩn.

### Thiết kế tài khoản khẩn cấp

- Có số lượng tài khoản tối thiểu cần thiết.
- Chủ sở hữu và người được phép kích hoạt được xác định.
- Thông tin xác thực được bảo vệ và kiểm kê.
- Có cơ chế phát hiện khi tài khoản được sử dụng.
- Có quy trình thay đổi bí mật sau khi kích hoạt khi phù hợp.
- Quyền và phạm vi sử dụng được giới hạn tối đa có thể.
- Tài khoản được kiểm tra định kỳ để bảo đảm sẵn sàng.

### Sử dụng break-glass

Người kích hoạt phải ghi nhận tình huống, thời điểm, mục tiêu và hành động. Khi hệ thống cho phép, cần thông báo tức thời cho đầu mối giám sát. Mọi hành động phải được lưu log và review sau sự kiện.

### Review hồi cứu

Sau khi sử dụng:

- Xác định ai đã kích hoạt và lý do.
- Đối chiếu log với hành động được thực hiện.
- Kiểm tra thay đổi cấu hình, dữ liệu và quyền.
- Xác định bí mật có cần rotation không.
- Thu hồi hoặc khóa quyền khẩn cấp khi không còn cần.
- Ghi nhận ngoại lệ, tác động và bài học.

### Kiểm thử sẵn sàng

Tài khoản break-glass cần được kiểm tra theo lịch để xác nhận thông tin xác thực, quyền và quy trình thông báo hoạt động. Việc kiểm thử phải có kế hoạch, tránh vô tình kích hoạt thao tác trên môi trường sản xuất.

## 16. Quản trị ngoại lệ phân tách nhiệm vụ

Ngoại lệ SoD thường nhạy cảm vì một người có thể thực hiện nhiều bước vốn được thiết kế để kiểm tra lẫn nhau.

### Ví dụ

- Một người vừa tạo vừa phê duyệt giao dịch.
- Một người vừa phát triển vừa triển khai thay đổi lên sản xuất.
- Một người vừa cấp quyền vừa tự xác nhận quyền đã được cấp đúng.
- Một người vừa sửa dữ liệu vừa kiểm tra đối soát.

### Đánh giá rủi ro

Xem xét khả năng gian lận, che giấu sai sót, giá trị giao dịch, mức độ ảnh hưởng, tần suất và khả năng phát hiện độc lập.

### Kiểm soát bù đắp

- Người thứ hai phê duyệt sau khi thao tác.
- Đối soát độc lập theo giao dịch hoặc theo lô.
- Giới hạn giá trị, số lượng hoặc thời gian.
- Cảnh báo và báo cáo ngoại lệ.
- Rà soát nhật ký bởi người không tham gia giao dịch.
- Tách quyền trên hệ thống khi có thể.

### Điều kiện kết thúc

Ngoại lệ SoD cần thời hạn ngắn, kế hoạch khắc phục và người chịu trách nhiệm. Nếu không thể thiết lập kiểm soát bù đắp đủ mạnh, yêu cầu phải bị từ chối.

## 17. Quản trị ngoại lệ cho nhà cung cấp và bên thứ ba

Truy cập của nhà cung cấp có thể tạo thêm rủi ro do danh tính, thiết bị, môi trường và chuỗi cung ứng nằm ngoài kiểm soát trực tiếp của tổ chức.

### Điều kiện trước khi cấp

- Có hợp đồng hoặc căn cứ dịch vụ hợp lệ.
- Có sponsor nội bộ và owner hệ thống.
- Danh tính cá nhân được xác minh.
- Phạm vi công việc và thời hạn rõ ràng.
- Thiết bị và phương thức kết nối đáp ứng điều kiện.
- Nghĩa vụ bảo mật và xử lý dữ liệu đã được xác định.
- Quyền truy cập được giới hạn theo dịch vụ và nhiệm vụ.

### Trong thời gian truy cập

- Ưu tiên kết nối qua cổng hoặc môi trường được kiểm soát.
- Bật MFA và giám sát phiên theo mức rủi ro.
- Không cho phép dùng chung tài khoản.
- Giới hạn tải xuống và sao chép dữ liệu.
- Theo dõi thay đổi quyền và hoạt động đặc quyền.
- Xác nhận sponsor còn chịu trách nhiệm.

### Khi kết thúc

Thu hồi tài khoản, token, chứng thư, VPN và quyền trên mọi hệ thống. Đối chiếu với trạng thái hợp đồng và yêu cầu xử lý dữ liệu. Xác minh nhân sự nhà cung cấp không còn truy cập qua tài khoản khác hoặc nhà cung cấp phụ.

## 18. Quản trị ngoại lệ cho tài khoản dịch vụ và workload

Tài khoản phi con người thường hoạt động tự động và có thể tồn tại lâu nếu không có owner rõ ràng.

### Nội dung cần xác định

- Chủ sở hữu kỹ thuật và chủ sở hữu nghiệp vụ.
- Workload hoặc ứng dụng sử dụng danh tính.
- Tài nguyên và hành động cần thiết.
- Môi trường và lịch chạy.
- Cách lưu trữ và xoay vòng bí mật.
- Phụ thuộc và hệ thống gọi.
- Cơ chế giám sát và phát hiện hành vi bất thường.
- Điều kiện kết thúc hoặc thay thế.

### Kiểm soát

- Ưu tiên workload identity hoặc cơ chế danh tính ngắn hạn.
- Hạn chế quyền theo tài nguyên và hành động.
- Tránh dùng credential tĩnh lâu dài.
- Lưu bí mật trong secret manager phù hợp.
- Ghi log hoạt động và cảnh báo khi vượt mẫu sử dụng.
- Xoay vòng hoặc thu hồi bí mật khi có thay đổi hoặc nghi ngờ lộ.
- Rà soát owner và sự cần thiết định kỳ.

### Ngoại lệ tồn tại lâu

Nếu một tích hợp cần quyền kéo dài, tổ chức phải đánh giá liệu đây có thực sự là ngoại lệ hay là quyền chuẩn của workload. Không nên để trạng thái ngoại lệ kéo dài mà không có rà soát.

## 19. Sổ đăng ký ngoại lệ và bằng chứng

Tổ chức cần một nơi quản lý tập trung để biết ngoại lệ nào đang hiệu lực, ai chịu trách nhiệm và khi nào phải rà soát.

### Trường dữ liệu đề xuất

| Trường | Nội dung |
|---|---|
| Mã ngoại lệ | Định danh duy nhất |
| Danh tính | Người dùng hoặc workload |
| Owner/sponsor | Người chịu trách nhiệm nghiệp vụ và kỹ thuật |
| Tài nguyên | Hệ thống, dữ liệu, môi trường |
| Quyền chuẩn | Quyền được phép theo role thông thường |
| Quyền ngoại lệ | Hành động và phạm vi được cấp |
| Lý do | Nhu cầu và mục tiêu |
| Mức rủi ro | Rủi ro vốn có và rủi ro còn lại |
| Kiểm soát bù đắp | Biện pháp, người vận hành và cách xác minh |
| Phê duyệt | Người phê duyệt và thời điểm |
| Thời hạn | Ngày bắt đầu, ngày hết hạn, cửa sổ sử dụng |
| Giám sát | Log, cảnh báo và người rà soát |
| Trạng thái | Requested, assessed, approved, active, expired, revoked, closed |
| Bằng chứng | Ticket, quyết định, cấu hình và xác nhận thu hồi |

### Hồ sơ cần lưu

- Yêu cầu ban đầu và lý do.
- Đánh giá rủi ro và phân tích xung đột quyền.
- Quyết định phê duyệt hoặc từ chối.
- Cấu hình thực tế và kết quả xác minh sau cấp.
- Log sử dụng và kết quả rà soát.
- Gia hạn, thay đổi phạm vi và phê duyệt liên quan.
- Bằng chứng thu hồi và đóng.
- Báo cáo sự cố hoặc phát hiện nếu có.

### Bảo vệ hồ sơ

Hồ sơ ngoại lệ có thể chứa thông tin về tài khoản đặc quyền, hệ thống nhạy cảm và lỗ hổng kiểm soát. Cần giới hạn quyền truy cập, bảo vệ tính toàn vẹn và lưu giữ theo chính sách hồ sơ. Không đưa mật khẩu, token hoặc khóa bí mật vào ticket hay sổ đăng ký.

## 20. Chỉ số theo dõi hiệu quả

Chỉ số giúp đánh giá mức độ kiểm soát và nhận diện những ngoại lệ đang tích tụ.

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Số ngoại lệ đang hiệu lực | Quy mô quyền vượt chuẩn hiện tại | Phân tích theo hệ thống, owner và mức rủi ro |
| Tỷ lệ ngoại lệ có ngày hết hạn | Mức độ kiểm soát thời hạn | Mục tiêu là mọi ngoại lệ đều có điều kiện kết thúc |
| Tỷ lệ thu hồi đúng hạn | Hiệu lực offboarding | Đối chiếu quyết định với quyền thực tế |
| Số ngoại lệ quá hạn | Quyền có nguy cơ tồn tại kéo dài | Chuyển cấp và xử lý ngay |
| Tỷ lệ gia hạn | Mức độ phụ thuộc vào ngoại lệ | Tìm nguyên nhân cần thiết kế lại role |
| Thời gian xử lý yêu cầu | Hiệu quả quy trình | Cân bằng tốc độ với chất lượng đánh giá |
| Tỷ lệ ngoại lệ có kiểm soát bù đắp | Mức độ giảm thiểu rủi ro | Đánh giá cả hiệu lực thực tế |
| Số phát hiện sử dụng sai phạm vi | Tín hiệu về kiểm soát và hành vi | Liên kết với quy trình incident |
| Tỷ lệ break-glass được review hồi cứu | Mức độ trách nhiệm giải trình | Kiểm tra đầy đủ và đúng hạn |
| Số ngoại lệ lặp lại theo cùng nguyên nhân | Dấu hiệu thiếu hụt role model hoặc quy trình | Tạo kế hoạch khắc phục gốc |

Không nên chỉ đặt mục tiêu giảm số ngoại lệ. Một quy trình quá khó có thể khiến người dùng tìm cách chia sẻ tài khoản hoặc bỏ qua kiểm soát. Cần xem xét chất lượng yêu cầu, rủi ro, mức tuân thủ và trải nghiệm vận hành cùng nhau.

## 21. Ví dụ: nhà cung cấp cần quyền quản trị sản xuất

Một nhà cung cấp hỗ trợ nền tảng giao dịch cần truy cập môi trường sản xuất để xử lý lỗi hiệu năng. Hợp đồng cho phép hỗ trợ kỹ thuật nhưng chính sách nội bộ yêu cầu quyền quản trị phải được phê duyệt riêng.

### Yêu cầu

Sponsor nội bộ tạo ticket, xác định hai kỹ sư hỗ trợ, cụm hệ thống, thao tác cần thực hiện và cửa sổ bảo trì hai giờ. Yêu cầu nêu rõ vì sao quyền đọc log và quyền vận hành thông thường không đủ.

### Đánh giá

Owner hệ thống xác định quyền quản trị có thể thay đổi cấu hình và truy cập dữ liệu. Security đánh giá nguy cơ tài khoản bị chiếm dụng, thao tác vượt phạm vi và ảnh hưởng đến tính sẵn sàng. Kiểm tra hợp đồng, trạng thái nhân sự và thiết bị được sử dụng.

### Kiểm soát bù đắp

- Mỗi kỹ sư dùng tài khoản cá nhân và MFA.
- Quyền được cấp JIT qua PAM.
- Chỉ cho phép truy cập cụm liên quan trong cửa sổ bảo trì.
- Phiên được ghi log và giám sát.
- Thao tác thay đổi cấu hình cần người nội bộ xác nhận.
- Tài khoản tự hết hạn sau hai giờ.

### Kết thúc

Sau khi hoàn tất, IAM xác minh quyền đã bị thu hồi, phiên đã kết thúc và không còn token hoặc nhóm quyền phụ. Owner rà soát log, đối chiếu ticket và đóng ngoại lệ.

## 22. Ví dụ: nhân viên cần xuất dữ liệu ngoài vai trò

Một chuyên viên phân tích cần xuất dữ liệu giao dịch chi tiết để điều tra sai lệch báo cáo. Vai trò chuẩn chỉ cho phép xem dữ liệu tổng hợp.

### Đánh giá

Owner dữ liệu xác định mục đích, phạm vi giao dịch, trường dữ liệu cần thiết và thời hạn. Privacy xem xét dữ liệu cá nhân có thể xuất hiện. Nhóm phân tích xác nhận liệu báo cáo đã ẩn danh hoặc tập dữ liệu giảm thiểu có đáp ứng được không.

### Phương án

Ưu tiên tạo tập dữ liệu giới hạn theo khoảng thời gian và trường cần thiết, loại bỏ thông tin nhận dạng không cần thiết, chỉ cấp quyền đọc và lưu trong vùng làm việc được kiểm soát. Nếu vẫn cần dữ liệu định danh, yêu cầu phải có phê duyệt phù hợp và hạn chế tải xuống.

### Theo dõi

Ghi nhận truy vấn, người truy cập, dữ liệu xuất, nơi lưu và thời điểm xóa. Khi điều tra hoàn tất, thu hồi quyền và xử lý bản sao dữ liệu theo quy định.

## 23. Ví dụ: ngoại lệ phân tách nhiệm vụ trong tình huống thiếu nhân sự

Một đơn vị nhỏ chỉ có một nhân viên tài chính trực trong ngày nghỉ lễ. Quy trình thông thường yêu cầu một người lập lệnh thanh toán và người khác phê duyệt.

### Rủi ro

Nếu cùng một người thực hiện cả hai bước, giao dịch sai hoặc gian lận có thể không được phát hiện trước khi thanh toán.

### Biện pháp bù đắp

- Giới hạn số tiền và loại giao dịch.
- Chỉ cho phép thanh toán cho danh sách người nhận đã xác minh.
- Yêu cầu phê duyệt độc lập sau giao dịch trong thời hạn ngắn.
- Tạo cảnh báo cho mọi giao dịch thuộc ngoại lệ.
- Đối soát bởi quản lý không tham gia lập lệnh.
- Giới hạn ngoại lệ trong một ngày và ghi rõ người trực.

### Quyết định

Chủ sở hữu quy trình và cấp có thẩm quyền đánh giá rủi ro còn lại trước khi phê duyệt. Nếu không có người kiểm tra độc lập hoặc không thể giới hạn giao dịch, cần trì hoãn hoặc dùng phương án vận hành khác.

## 24. Những sai lầm thường gặp

**Không đặt ngày hết hạn.** Quyền ngoại lệ có thể tồn tại lâu sau khi nhiệm vụ kết thúc.

**Mô tả lý do chung chung.** Không thể đánh giá rủi ro nếu yêu cầu chỉ ghi “phục vụ công việc”.

**Cấp quyền rộng vì thuận tiện.** Quyền admin toàn hệ thống có thể vượt xa nhu cầu thực tế.

**Để người yêu cầu tự phê duyệt.** Thiếu độc lập làm suy yếu trách nhiệm giải trình.

**Chỉ kiểm tra nhóm IAM mà không kiểm tra quyền hiệu lực.** Quyền kế thừa hoặc tích hợp khác có thể vẫn cho phép truy cập.

**Gia hạn theo thói quen.** Ngoại lệ lặp lại cần được xem xét lại về vai trò và thiết kế quy trình.

**Không theo dõi sử dụng.** Quyết định phê duyệt không chứng minh quyền được dùng đúng mục đích.

**Không kiểm tra tài khoản dịch vụ.** Workload và token có thể duy trì quyền sau khi người dùng đã rời đi.

**Dùng break-glass cho công việc thường ngày.** Cơ chế khẩn cấp mất ý nghĩa nếu được sử dụng như đường truy cập thông thường.

**Chỉ thu hồi tài khoản chính.** Token, khóa, phiên và quyền ở hệ thống phụ có thể còn hiệu lực.

**Chấp nhận rủi ro vượt thẩm quyền.** Người phê duyệt phải có thẩm quyền tương ứng với rủi ro còn lại.

**Không lưu bằng chứng.** Tổ chức không thể chứng minh ai đã phê duyệt, quyền nào đã được cấp và khi nào được thu hồi.

## 25. Checklist quản trị ngoại lệ truy cập

Trước khi cấp quyền:

1. Danh tính và owner đã được xác định chưa?
2. Mục đích nghiệp vụ có cụ thể và hợp lệ không?
3. Quyền chuẩn nào không đáp ứng nhu cầu?
4. Tài nguyên, hành động và môi trường đã được giới hạn chưa?
5. Thời điểm bắt đầu và hết hạn đã rõ chưa?
6. Rủi ro vốn có và rủi ro còn lại đã được đánh giá chưa?
7. Có biện pháp bù đắp khả thi và người chịu trách nhiệm không?
8. Thẩm quyền phê duyệt có phù hợp không?
9. Có xung đột phân tách nhiệm vụ không?
10. Điều kiện xác thực, thiết bị và mạng đã được xác định chưa?

Trong thời gian sử dụng:

11. Quyền thực tế có đúng quyết định không?
12. Log, cảnh báo và người giám sát đã sẵn sàng chưa?
13. Hoạt động có phù hợp mục đích và cửa sổ được duyệt không?
14. Có sự kiện làm thay đổi rủi ro hoặc nhu cầu không?
15. Việc rà soát trước hết hạn đã được lên lịch chưa?

Khi kết thúc:

16. Quyền, phiên, token và khóa đã được thu hồi chưa?
17. Quyền kế thừa và tích hợp phụ đã được kiểm tra chưa?
18. Log đã được rà soát và lưu giữ chưa?
19. Bằng chứng thu hồi đã được xác nhận chưa?
20. Ngoại lệ đã được đóng hoặc có hành động còn mở với owner và hạn xử lý chưa?

## Tự kiểm tra

**Tình huống:** Một quản trị viên ứng dụng xin quyền truy cập cơ sở dữ liệu sản xuất trong ba mươi ngày để hỗ trợ nhóm phân tích. Yêu cầu chỉ ghi “cần xử lý ticket”, không nêu bảng dữ liệu, hành động hay thời hạn sử dụng cụ thể. Quản lý trực tiếp đã đồng ý qua tin nhắn. Nhóm vận hành đề xuất dùng tài khoản admin chung vì cấp quyền cá nhân mất thời gian.

Hãy xác định:

- Yêu cầu hiện tại thiếu thông tin nào?
- Vì sao tin nhắn đồng ý của quản lý chưa đủ?
- Nên làm rõ quyền tối thiểu và thời hạn ra sao?
- Những kiểm soát bù đắp nào phù hợp?
- Vì sao tài khoản admin chung tạo thêm rủi ro?
- Điều kiện nào phải đạt trước khi cấp và đóng ngoại lệ?

**Gợi ý trả lời:** Yêu cầu thiếu danh tính/tài khoản cụ thể, ticket và mục đích chi tiết, bảng hoặc tập dữ liệu, hành động đọc/ghi/xuất, môi trường, thời gian cần quyền, đánh giá tác động và biện pháp giám sát. Cần owner dữ liệu và owner hệ thống xác nhận phạm vi, IAM kiểm tra quyền hiện có, Security đánh giá rủi ro và cấp có thẩm quyền phê duyệt. Ưu tiên tài khoản cá nhân, quyền chỉ đọc và phạm vi dữ liệu giới hạn; dùng JIT hoặc quyền theo phiên nếu có thể. Có thể áp dụng MFA, PAM, giới hạn mạng/thiết bị, log truy vấn, cảnh báo xuất dữ liệu và rà soát độc lập. Tài khoản admin chung làm mất khả năng quy trách nhiệm, khó thu hồi theo người và tăng nguy cơ lạm dụng. Chỉ cấp sau khi phê duyệt đầy đủ, cấu hình đúng và xác minh; khi nhiệm vụ kết thúc hoặc hết hạn phải thu hồi quyền, rà soát log và lưu bằng chứng đóng.

## Kết luận

Quản trị ngoại lệ truy cập giúp tổ chức xử lý nhu cầu đặc biệt mà vẫn duy trì quyền tối thiểu, trách nhiệm giải trình và khả năng kiểm toán. Mỗi ngoại lệ cần gắn với một danh tính, tài nguyên, hành động, mục đích và thời hạn cụ thể; được đánh giá rủi ro và phê duyệt đúng thẩm quyền; có biện pháp bù đắp và giám sát; đồng thời được rà soát, thu hồi và xác minh khi kết thúc. Ngoại lệ lặp lại cần dẫn đến cải tiến role model hoặc quy trình, còn quyền khẩn cấp phải được kiểm soát và review hồi cứu. Khi các quyết định này được quản lý xuyên suốt vòng đời, tổ chức có thể đáp ứng nhu cầu vận hành mà không để quyền vượt chuẩn trở thành rủi ro tồn tại lâu dài.
