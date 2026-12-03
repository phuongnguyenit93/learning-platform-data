# Risk cho hệ thống legacy

## 1. Mục tiêu case study

Case study này phân tích cách một tổ chức nhận diện, đánh giá và xử lý rủi ro an toàn thông tin đối với một **hệ thống legacy (hệ thống cũ)** vẫn đang hỗ trợ hoạt động nghiệp vụ quan trọng. Hệ thống legacy thường có tuổi đời dài, kiến trúc khó thay đổi, tài liệu không đầy đủ, phụ thuộc vào công nghệ hoặc nhà cung cấp cũ và có thể không còn nhận được bản vá bảo mật theo chu kỳ thông thường.

Một hệ thống cũ không mặc nhiên là hệ thống không an toàn. Rủi ro phụ thuộc vào dữ liệu, chức năng, mức độ phơi lộ, quyền truy cập, phụ thuộc, khả năng giám sát, khả năng khôi phục và thời gian tổ chức dự kiến tiếp tục sử dụng. Hệ thống đã hết hỗ trợ có thể vẫn vận hành ổn định, nhưng tổ chức cần hiểu rõ những kiểm soát nào không còn hiệu quả, rủi ro nào đang tồn tại và điều kiện nào phải đạt trước khi tiếp tục vận hành.

Sau khi học case study, người học có thể:

- Mô tả bối cảnh và ranh giới của hệ thống legacy.
- Nhận diện tài sản, dữ liệu, chủ sở hữu và phụ thuộc.
- Xây dựng risk scenario từ điểm yếu và bối cảnh vận hành.
- Đánh giá likelihood, impact và mức rủi ro theo phương pháp đã chọn.
- Phân biệt rủi ro vốn có, kiểm soát hiện tại và rủi ro còn lại.
- So sánh các phương án giữ lại, cô lập, khắc phục, thay thế hoặc ngừng hệ thống.
- Xây dựng treatment plan có owner, thời hạn, bằng chứng và điều kiện chuyển cấp.
- Trình bày quyết định quản trị và cơ chế theo dõi cho lãnh đạo.

Case study sử dụng dữ liệu giả định. Các con số, mức đánh giá và thời hạn chỉ minh họa cách lập luận; tổ chức thực tế phải thay bằng dữ liệu, khẩu vị rủi ro, nghĩa vụ và thẩm quyền đã được phê duyệt.

## 2. Bối cảnh tổ chức và hệ thống

Doanh nghiệp giả định **Công ty An Phú** cung cấp dịch vụ phân phối và thanh toán cho mạng lưới đại lý. Hệ thống **Legacy Settlement System (LSS)** được triển khai từ nhiều năm trước để tiếp nhận giao dịch, tính số tiền phải đối soát và tạo tệp thanh toán cho ngân hàng đối tác.

LSS vẫn hỗ trợ quy trình cuối ngày. Nếu hệ thống ngừng hoạt động, doanh nghiệp có thể không xác nhận được số dư đại lý, chậm thanh toán và phải xử lý thủ công. Một số nhân viên nghiệp vụ có kinh nghiệm lâu năm hiểu các bước xử lý ngoại lệ, nhưng tài liệu vận hành không được cập nhật đầy đủ.

Tình trạng hiện tại theo hồ sơ giả định:

- Ứng dụng là hệ thống nguyên khối chạy trên máy chủ tại trung tâm dữ liệu của doanh nghiệp.
- Hệ điều hành và một số thành phần nền tảng đã hết vòng đời hỗ trợ thông thường.
- Cơ sở dữ liệu lưu thông tin giao dịch, mã đại lý, thông tin đối soát và một số dữ liệu định danh.
- Ứng dụng kết nối với hệ thống ERP, dịch vụ định danh nội bộ, máy chủ tệp và ngân hàng đối tác.
- Một số thao tác quản trị dựa vào tài khoản dịch vụ có quyền rộng.
- Quy trình triển khai thay đổi còn phụ thuộc vào nhà cung cấp duy trì hệ thống.
- Việc kiểm thử khôi phục đã thực hiện nhưng không đủ bao phủ toàn bộ quy trình đầu cuối.
- Dự án thay thế LSS đã được đề xuất nhưng chưa có ngân sách và kế hoạch chuyển đổi được phê duyệt đầy đủ.

Hệ thống vẫn đang hoạt động và chưa có bằng chứng xác nhận đã xảy ra xâm nhập. Tuy nhiên, việc hết hỗ trợ, phụ thuộc cũ và thiếu bằng chứng về một số kiểm soát tạo ra mức phơi nhiễm cần được đánh giá.

## 3. Vấn đề quản trị cần giải quyết

Ban điều hành đặt ra ba câu hỏi:

1. Có thể tiếp tục vận hành LSS trong thời gian chờ thay thế hay không?
2. Những biện pháp nào cần triển khai ngay để giảm rủi ro trong giai đoạn chuyển tiếp?
3. Điều kiện, thời hạn và bằng chứng nào phải có để lãnh đạo chấp thuận tiếp tục sử dụng?

Đội công nghệ đề nghị giữ hệ thống vì quy trình nghiệp vụ phụ thuộc vào LSS và việc thay thế có thể mất nhiều tháng. Nhóm an toàn thông tin lưu ý rằng nền tảng hết hỗ trợ, quyền dịch vụ rộng và khả năng giám sát chưa đầy đủ. Bộ phận nghiệp vụ lo ngại thay đổi nhanh có thể làm sai lệch dữ liệu đối soát hoặc ảnh hưởng lịch thanh toán.

Đây là tình huống cần quyết định dựa trên rủi ro và bằng chứng. Không nên mặc định rằng hệ thống phải tắt ngay hoặc được phép tiếp tục vô thời hạn. Tổ chức cần xác định biện pháp tạm thời, mức rủi ro còn lại, thời hạn chuyển đổi và người có thẩm quyền chấp nhận.

## 4. Xác định ranh giới và mục đích sử dụng

Trước khi đánh giá, nhóm cần mô tả rõ hệ thống nằm ở đâu trong quy trình nghiệp vụ.

**Mục đích:** tiếp nhận dữ liệu giao dịch đã được xác nhận, tính toán kết quả đối soát, tạo báo cáo và chuẩn bị dữ liệu thanh toán cho bước phê duyệt tiếp theo.

**Phạm vi gồm:**

- Ứng dụng LSS và các dịch vụ nền tảng trực tiếp hỗ trợ.
- Cơ sở dữ liệu giao dịch và dữ liệu cấu hình.
- Tài khoản người dùng, tài khoản dịch vụ và quyền quản trị.
- Tệp đầu vào, đầu ra và kênh truyền dữ liệu.
- Máy chủ, mạng, lưu trữ, backup và môi trường khôi phục.
- Tích hợp ERP, định danh nội bộ và ngân hàng đối tác.
- Quy trình vận hành, đối soát, xử lý ngoại lệ và hỗ trợ nhà cung cấp.

**Ngoài phạm vi trực tiếp:** hệ thống bán hàng tại đại lý và nền tảng ngân hàng đối tác. Tuy nhiên, các thành phần này vẫn là phụ thuộc hoặc bên liên quan cần được ghi nhận trong phân tích.

Ranh giới này giúp tránh đánh giá chỉ máy chủ mà bỏ qua luồng dữ liệu, con người, quy trình và đối tác. Nó cũng xác định chính xác phần nào doanh nghiệp có quyền cấu hình và phần nào phụ thuộc vào vendor.

## 5. Tài sản, dữ liệu và chủ sở hữu

Nhóm đánh giá lập danh mục tài sản ban đầu:

| Tài sản | Chức năng | Phân loại/độ trọng yếu giả định | Owner |
|---|---|---|---|
| Ứng dụng LSS | Tính toán và tạo kết quả đối soát | Hệ thống nghiệp vụ trọng yếu | Chủ sở hữu nghiệp vụ thanh toán |
| Cơ sở dữ liệu LSS | Lưu giao dịch và kết quả đối soát | Confidential, tính toàn vẹn cao | Data owner nghiệp vụ |
| Máy chủ ứng dụng | Chạy thành phần LSS | Production critical | IT infrastructure owner |
| Máy chủ cơ sở dữ liệu | Lưu và xử lý dữ liệu giao dịch | Production critical | Database/platform owner |
| Tài khoản dịch vụ | Cho phép ứng dụng và tác vụ trao đổi dữ liệu | Privileged/service identity | IAM owner và application owner |
| Tệp đầu vào/đầu ra | Trao đổi dữ liệu với ERP và đối tác | Confidential | Payment operations |
| Backup và bản sao | Hỗ trợ khôi phục | Confidential, integrity critical | Backup owner |
| Tài liệu vận hành | Hướng dẫn xử lý và khôi phục | Internal | Service owner |
| Hợp đồng hỗ trợ | Quy định phạm vi hỗ trợ vendor | Contractual record | Vendor manager |

Danh mục phải được xác minh với CMDB, cloud/on-prem inventory, database owner, hợp đồng và người trực tiếp vận hành. Nếu chưa rõ owner, cần ghi trạng thái chưa xác định và giao người làm rõ; không tự gán một nhóm bất kỳ làm chủ sở hữu.

## 6. Phân tích luồng dữ liệu và phụ thuộc

Luồng xử lý giả định:

1. Hệ thống nguồn chuyển dữ liệu giao dịch đến vùng tiếp nhận.
2. LSS kiểm tra định dạng và tính hợp lệ của dữ liệu.
3. LSS tính toán số tiền đối soát theo quy tắc nghiệp vụ.
4. Kết quả được lưu trong cơ sở dữ liệu.
5. Nhân viên nghiệp vụ rà soát các trường hợp ngoại lệ.
6. LSS tạo tệp đầu ra để bước phê duyệt thanh toán tiếp tục.
7. Báo cáo và log được lưu để đối chiếu, điều tra và kiểm toán.

Các phụ thuộc chính:

| Phụ thuộc | Tác động nếu không sẵn sàng | Cách xác minh |
|---|---|---|
| ERP và nguồn giao dịch | Dữ liệu đầu vào thiếu hoặc đến muộn | Kiểm tra lịch truyền, đối soát số bản ghi |
| Identity provider | Người dùng hợp lệ không thể truy cập hoặc quyền không được xác minh | Kiểm tra xác thực, nhóm và tài khoản dự phòng |
| Network/file transfer | Tệp đầu vào/đầu ra không truyền được | Kiểm tra luồng kết nối và log truyền |
| Database | Không thể tính toán hoặc ghi nhận kết quả | Kiểm tra backup, replication và khả năng phục hồi |
| Nhà cung cấp hỗ trợ | Thiếu chuyên môn để xử lý lỗi nền tảng | Kiểm tra hợp đồng, SLA và người hỗ trợ |
| Ngân hàng đối tác | Không hoàn tất bước thanh toán | Xác nhận kênh dự phòng và quy trình xử lý ngoại lệ |
| Nhân sự nghiệp vụ chủ chốt | Không xử lý được trường hợp ngoại lệ | Xác định người thay thế và tài liệu quy trình |

Nhóm cũng cần kiểm tra phụ thuộc chung. Nếu ERP, định danh và LSS cùng phụ thuộc một hạ tầng mạng hoặc nguồn điện, một sự cố tại điểm chung có thể ảnh hưởng đồng thời nhiều thành phần.

## 7. Đánh giá hiện trạng kiểm soát

Nhóm rà soát các kiểm soát hiện có dựa trên cấu hình, log, hồ sơ thay đổi và phỏng vấn owner. Kết quả sơ bộ giả định:

| Miền kiểm soát | Hiện trạng | Khoảng trống cần xác minh |
|---|---|---|
| Quản lý tài khoản | Có tài khoản cá nhân và tài khoản dịch vụ | Một số tài khoản dịch vụ có quyền rộng; owner chưa rõ |
| Xác thực | Có định danh nội bộ | Chưa có bằng chứng MFA cho mọi đường truy cập quản trị |
| Phân quyền | Có phân quyền ứng dụng | Một số quyền cũ chưa được rà soát theo vai trò hiện tại |
| Hardening và patching | Có cấu hình nền tảng | Hệ điều hành/thành phần hết hỗ trợ không còn nhận bản vá thông thường |
| Network segmentation | Có phân vùng mạng | Quy tắc cũ và luồng quản trị cần rà soát lại |
| Logging | Có log ứng dụng và hệ điều hành | Thiếu một số sự kiện quản trị và cảnh báo tập trung |
| Backup | Có backup định kỳ | Bằng chứng kiểm thử restore đầu cuối còn thiếu |
| Change management | Có quy trình yêu cầu thay đổi | Tài liệu thay đổi lịch sử không đồng nhất |
| Vendor management | Có hợp đồng hỗ trợ | Chưa xác minh đầy đủ thời gian phản hồi và hỗ trợ khi sự cố nghiêm trọng |
| BCP/DR | Có tài liệu khôi phục | Chưa kiểm thử toàn bộ chuỗi đối soát và xử lý tồn đọng |

Không nên ghi “control không tồn tại” chỉ vì chưa tìm thấy bằng chứng trong một lần rà soát. Cần phân biệt control chưa được thiết kế, chưa triển khai, chưa vận hành, chưa có bằng chứng hoặc chưa được kiểm tra.

## 8. Nhận diện risk scenario

Nhóm sử dụng cấu trúc: **nguyên nhân/điều kiện → sự kiện rủi ro → hậu quả**. Cách viết này giúp liên kết điểm yếu với mục tiêu bị ảnh hưởng.

Các kịch bản chính:

| ID | Risk scenario | Tài sản/mục tiêu bị ảnh hưởng |
|---|---|---|
| R-01 | Do nền tảng hết hỗ trợ và không còn bản vá thông thường, điểm yếu chưa được khắc phục có thể bị khai thác, dẫn đến truy cập trái phép hoặc gián đoạn LSS | Tính bảo mật, toàn vẹn và sẵn sàng |
| R-02 | Do tài khoản dịch vụ có quyền rộng và owner chưa rõ, credential bị lộ hoặc bị lạm dụng có thể cho phép thao tác vượt nhu cầu nghiệp vụ | Dữ liệu giao dịch và hệ thống liên quan |
| R-03 | Do log chưa đầy đủ, hoạt động trái phép hoặc thay đổi cấu hình có thể không được phát hiện kịp thời | Khả năng phát hiện và điều tra |
| R-04 | Do phụ thuộc vào nhà cung cấp và tài liệu cũ, lỗi nghiêm trọng có thể kéo dài khi thiếu chuyên môn hoặc hỗ trợ | Tính sẵn sàng và thời gian phục hồi |
| R-05 | Do quy trình backup/restore chưa được kiểm thử đầu cuối, dữ liệu hoặc dịch vụ có thể không khôi phục trong mục tiêu cần thiết | Tính toàn vẹn và liên tục nghiệp vụ |
| R-06 | Do luồng tệp và quy tắc đối soát cũ khó kiểm soát, dữ liệu có thể bị sai lệch hoặc xử lý trùng khi có lỗi/khôi phục | Tính toàn vẹn và độ chính xác thanh toán |
| R-07 | Do thay đổi khẩn cấp hoặc thủ công thiếu dấu vết, cấu hình production có thể sai lệch và tạo gián đoạn | Tính ổn định và khả năng truy vết |
| R-08 | Do kế hoạch thay thế chưa được phê duyệt đầy đủ, hệ thống có thể tiếp tục tồn tại ngoài thời hạn kiểm soát dự kiến | Rủi ro tích lũy và phụ thuộc dài hạn |

Không nên mô tả risk chỉ bằng nhãn “hệ thống cũ” hoặc “không an toàn”. Risk scenario cần cho thấy sự kiện nào có thể xảy ra, điều kiện nào làm tăng khả năng và hậu quả cụ thể đối với dịch vụ.

## 9. Phương pháp đánh giá rủi ro

Case study dùng thang định tính 5 mức để minh họa:

**Likelihood (khả năng xảy ra):**

| Mức | Diễn giải |
|---|---|
| 1 – Rare | Hiếm, cần nhiều điều kiện đồng thời và có kiểm soát mạnh |
| 2 – Unlikely | Ít khả năng trong bối cảnh hiện tại |
| 3 – Possible | Có thể xảy ra, tồn tại điều kiện hoặc tiền lệ phù hợp |
| 4 – Likely | Có khả năng cao trong thời kỳ đánh giá |
| 5 – Almost certain | Gần như chắc chắn hoặc có dấu hiệu lặp lại thường xuyên |

**Impact (tác động):**

| Mức | Diễn giải |
|---|---|
| 1 – Insignificant | Ảnh hưởng rất nhỏ, xử lý trong hoạt động thường ngày |
| 2 – Minor | Ảnh hưởng giới hạn, ít tác động đến khách hàng hoặc nghĩa vụ |
| 3 – Moderate | Gián đoạn hoặc sai lệch đáng kể nhưng có thể khôi phục trong năng lực thông thường |
| 4 – Major | Ảnh hưởng lớn đến dịch vụ, dữ liệu, khách hàng hoặc nghĩa vụ |
| 5 – Severe | Tác động rất nghiêm trọng, vượt khả năng chịu đựng hoặc ảnh hưởng mục tiêu trọng yếu |

Điểm tham khảo có thể tính bằng \(L \times I\), nhưng đây là thang thứ bậc chứ không phải xác suất hay tổn thất tài chính chính xác. Tổ chức phải sử dụng ma trận và ngưỡng được phê duyệt; không diễn giải điểm 20 là rủi ro gấp đôi điểm 10.

## 10. Đánh giá rủi ro vốn có

Trước khi tính đến kiểm soát, nhóm ước lượng mức rủi ro vốn có dựa trên bối cảnh và kịch bản:

| Risk ID | Likelihood | Impact | Điểm tham khảo | Nhận định |
|---|---:|---:|---:|---|
| R-01 | 4 | 5 | 20 | Nền tảng hết hỗ trợ, tài sản trọng yếu và có dữ liệu nhạy cảm |
| R-02 | 3 | 5 | 15 | Quyền rộng làm tăng hậu quả nếu credential bị lạm dụng |
| R-03 | 4 | 4 | 16 | Khoảng trống log làm giảm khả năng phát hiện và điều tra |
| R-04 | 3 | 4 | 12 | Phụ thuộc vendor và kiến thức cũ có thể kéo dài khôi phục |
| R-05 | 3 | 5 | 15 | Chưa đủ bằng chứng về khả năng restore toàn bộ dịch vụ |
| R-06 | 3 | 5 | 15 | Sai lệch giao dịch có thể gây hậu quả tài chính và đối soát |
| R-07 | 3 | 4 | 12 | Thay đổi thủ công có thể tạo sai lệch không được truy vết |
| R-08 | 4 | 4 | 16 | Chậm thay thế có thể kéo dài phơi nhiễm ngoài dự kiến |

Điểm này là đánh giá giả định phục vụ thảo luận. Trong thực tế, cần có dữ liệu về sự cố, threat intelligence phù hợp, exposure, loại dữ liệu, kiểm soát hiện tại và thời gian tồn tại của hệ thống.

## 11. Đánh giá kiểm soát hiện tại và residual risk

Nhóm không tự động trừ điểm chỉ vì một kiểm soát được ghi trong chính sách. Cần đánh giá control đã được thiết kế, triển khai và vận hành có bằng chứng hay chưa.

Ví dụ với R-02:

- **Rủi ro vốn có:** tài khoản dịch vụ có quyền rộng có thể bị lạm dụng để truy cập hoặc thay đổi dữ liệu.
- **Kiểm soát hiện tại:** credential được lưu trong kho nội bộ; quyền đã được giới hạn một phần; có log ứng dụng.
- **Khoảng trống:** chưa xác định owner cho mọi tài khoản, quyền cũ chưa rà soát, log hoạt động đặc quyền chưa đầy đủ.
- **Residual risk:** vẫn cao cho đến khi xác minh owner, thu hẹp quyền và kiểm tra log.

Đánh giá sơ bộ sau khi xem xét kiểm soát:

| Risk ID | Rủi ro vốn có | Kiểm soát hiện tại | Residual risk giả định | Lý do |
|---|---|---|---|---|
| R-01 | Critical | Phân đoạn mạng một phần, hạn chế truy cập từ xa | High | Hết hỗ trợ vẫn còn; kiểm soát bù trừ chưa thay thế được bản vá |
| R-02 | High | Vault và quy trình cấp quyền chưa đầy đủ | High | Quyền rộng và owner chưa rõ |
| R-03 | Critical | Log cơ bản và giám sát một phần | High | Thiếu nguồn log trọng yếu và cảnh báo |
| R-04 | High | Hợp đồng hỗ trợ và nhóm vận hành nội bộ | Medium-High | Phụ thuộc kiến thức vendor và tài liệu chưa đủ |
| R-05 | High | Backup định kỳ | High | Chưa chứng minh khả năng restore đầu cuối |
| R-06 | High | Đối soát thủ công và kiểm tra nghiệp vụ | Medium-High | Cần xác minh tính toàn vẹn, chống trùng và truy vết |
| R-07 | High | Change request và phê duyệt một phần | Medium-High | Hồ sơ lịch sử và cấu hình chưa đồng bộ |
| R-08 | High | Đã có đề xuất thay thế | High | Chưa có ngân sách, owner và mốc chuyển đổi được phê duyệt |

Residual risk phải được xem xét theo khẩu vị và thẩm quyền. Với hệ thống trọng yếu, điểm số tổng hợp không đủ để quyết định nếu một kịch bản có thể gây tác động nghiêm trọng đến khách hàng hoặc nghĩa vụ.

## 12. Xác định khoảng cách so với khẩu vị rủi ro

Giả sử khẩu vị rủi ro đã được phê duyệt quy định:

- Không chấp nhận truy cập trái phép đã xác nhận vào dữ liệu giao dịch.
- Không chấp nhận hệ thống trọng yếu vận hành mà không có khả năng phát hiện và điều tra thay đổi đặc quyền ở mức tối thiểu đã quy định.
- Mọi dịch vụ trọng yếu phải có phương án khôi phục được kiểm thử trong giới hạn đã phê duyệt.
- Việc tiếp tục sử dụng công nghệ hết hỗ trợ phải có đánh giá rủi ro, kiểm soát bù trừ, owner, thời hạn và phê duyệt đúng thẩm quyền.

Đối chiếu sơ bộ:

| Điều kiện khẩu vị | Hiện trạng LSS | Khoảng cách |
|---|---|---|
| Truy cập dữ liệu phải được kiểm soát | Có phân quyền nhưng quyền cũ chưa rà soát đầy đủ | Chưa đủ bằng chứng về quyền tối thiểu |
| Hoạt động đặc quyền phải truy vết | Log chưa bao phủ một số hoạt động quản trị | Không đáp ứng mục tiêu giám sát đầy đủ |
| Phải có khả năng khôi phục | Có backup nhưng chưa kiểm thử toàn bộ dịch vụ | Chưa chứng minh đáp ứng mục tiêu |
| Công nghệ hết hỗ trợ phải được quản lý ngoại lệ | Đã nhận diện nhưng hồ sơ chuyển tiếp chưa đầy đủ | Thiếu thời hạn, điều kiện và phê duyệt chính thức |

Kết luận: LSS có các residual risk vượt hoặc chưa chứng minh nằm trong khẩu vị. Tổ chức cần mở action và chuyển cấp quyết định. Việc chưa có sự cố được xác nhận không làm mất yêu cầu xử lý khoảng trống kiểm soát.

## 13. Phân tích nguyên nhân gốc

Nhóm phân tích nguyên nhân ở ba lớp:

**Nguyên nhân kỹ thuật**

- Kiến trúc nguyên khối khó cập nhật từng thành phần.
- Công nghệ nền tảng hết hỗ trợ và thiếu đường nâng cấp tương thích.
- Log và monitoring được thiết kế theo yêu cầu cũ.
- Tài khoản dịch vụ tích lũy quyền qua nhiều lần thay đổi.

**Nguyên nhân quy trình**

- Không có vòng đời end-of-life rõ cho ứng dụng và nền tảng.
- Tài liệu cấu hình, luồng dữ liệu và vận hành chưa được cập nhật.
- Kiểm thử restore tập trung vào backup thành công, chưa xác minh quy trình nghiệp vụ đầu cuối.
- Change record lịch sử không đầy đủ nên khó truy vết một số cấu hình.

**Nguyên nhân quản trị**

- Chưa có một owner chịu trách nhiệm đầu cuối cho kế hoạch thay thế.
- Ngân sách và mốc chuyển đổi chưa được quyết định.
- Chưa có ngưỡng theo dõi rủi ro legacy và cơ chế báo cáo định kỳ.
- Phụ thuộc kiến thức vào một số cá nhân và vendor.

Nguyên nhân gốc cần được xác minh bằng phỏng vấn, hồ sơ, log và quyết định trước đây. Không nên quy trách nhiệm cá nhân chỉ từ việc hệ thống đã cũ; cần xác định vì sao vòng đời công nghệ và kiểm soát không được cập nhật.

## 14. So sánh các phương án xử lý

Tổ chức xem xét năm phương án:

| Phương án | Mô tả | Lợi ích | Rủi ro/chi phí |
|---|---|---|---|
| A. Giữ nguyên | Tiếp tục vận hành như hiện tại | Chi phí và thay đổi ngắn hạn thấp | Residual risk cao, khó chứng minh kiểm soát |
| B. Giữ có kiểm soát bù trừ | Cô lập, thu hẹp quyền, tăng giám sát, kiểm thử restore và giới hạn thời gian | Giảm phơi lộ trong khi duy trì nghiệp vụ | Không loại bỏ rủi ro nền tảng hết hỗ trợ; cần vận hành kỷ luật |
| C. Nâng cấp tại chỗ | Nâng nền tảng và thành phần ứng dụng trong kiến trúc hiện tại | Có thể kéo dài vòng đời và giảm một số rủi ro | Rủi ro tương thích, thời gian thử nghiệm và phụ thuộc vendor |
| D. Thay thế theo giai đoạn | Xây nền tảng mới, chuyển từng chức năng/dữ liệu và đối soát song song | Giảm phụ thuộc legacy và có thể cải thiện kiểm soát lâu dài | Chi phí, phức tạp chuyển đổi và nguy cơ sai lệch dữ liệu |
| E. Ngừng dịch vụ | Dừng LSS và chuyển nghiệp vụ sang phương án khác | Loại bỏ phụ thuộc hệ thống cũ | Chỉ khả thi nếu quy trình thay thế đã sẵn sàng; có thể ảnh hưởng hoạt động |

### 14.1. Vì sao không chọn giữ nguyên?

Giữ nguyên không giải quyết các khoảng trống đã nhận diện. Việc hệ thống vẫn hoạt động không chứng minh khả năng chống chịu hoặc khả năng điều tra khi có sự cố. Phương án này chỉ có thể được xem xét trong thời gian rất ngắn nếu có lý do đặc biệt, biện pháp bảo vệ tức thời và phê duyệt phù hợp.

### 14.2. Vì sao không tắt ngay?

Tắt LSS khi chưa có phương án thay thế có thể làm gián đoạn đối soát và thanh toán, tạo tác động nghiệp vụ lớn hơn. Quyết định dừng cần dựa trên đánh giá tác động, khả năng chuyển đổi và kế hoạch phục hồi. Nếu xuất hiện nguy cơ nghiêm trọng đang diễn ra, tổ chức vẫn có thể phải cô lập hoặc tạm dừng một phần theo incident response và thẩm quyền.

### 14.3. Phương án đề xuất

Case study chọn **phương án B kết hợp D**:

- Triển khai kiểm soát bù trừ ngay để giảm rủi ro trong giai đoạn chuyển tiếp.
- Phê duyệt chương trình thay thế theo giai đoạn với owner, ngân sách, mốc và điều kiện nghiệm thu.
- Đặt ngày kết thúc vận hành legacy và điều kiện gia hạn rất rõ.
- Không mở rộng phạm vi hoặc thêm chức năng mới trên LSS nếu chưa có đánh giá và phê duyệt.

Đây là quyết định giả định để minh họa. Tổ chức thực tế cần so sánh chi phí, tác động, nghĩa vụ và năng lực trước khi chọn phương án.

## 15. Thiết kế kiểm soát bù trừ

Trong thời gian chờ thay thế, nhóm đề xuất các biện pháp sau:

| Miền | Biện pháp bù trừ | Bằng chứng cần có | Owner |
|---|---|---|---|
| Network | Cô lập vùng LSS, chỉ cho phép luồng cần thiết từ nguồn đã xác định | Network rule review, flow log | Network owner |
| Remote access | Hạn chế truy cập quản trị qua kênh trung gian được kiểm soát | Access configuration, session log | Infrastructure owner |
| IAM | Rà soát tài khoản, thu hẹp quyền dịch vụ, gán owner và xác thực tăng cường phù hợp | Access review, service account inventory | IAM owner |
| Logging | Thu thập log hệ điều hành, ứng dụng, database và hoạt động đặc quyền vào nơi tập trung | Log source coverage, alert test | SOC/logging owner |
| Endpoint/server | Tăng giám sát, kiểm soát phần mềm và thay đổi trên máy chủ | Monitoring report, change record | Server owner |
| Vulnerability | Đánh giá điểm yếu, áp dụng biện pháp giảm thiểu có thể thực hiện và theo dõi ngoại lệ | Assessment, remediation/exception record | Security owner |
| Data protection | Hạn chế xuất dữ liệu, bảo vệ tệp trao đổi và xác minh quyền truy cập | Data flow review, access logs | Data owner |
| Backup/restore | Bảo vệ bản sao và kiểm thử khôi phục toàn bộ quy trình nghiệp vụ | Restore test, reconciliation evidence | Backup và business owner |
| Change governance | Kiểm soát chặt thay đổi, kiểm thử và rollback | Approved change, test result | Change manager |
| Vendor | Xác minh đầu mối, thời gian phản hồi, quyền hỗ trợ và kế hoạch chuyển giao kiến thức | Contract/SLA review, support test | Vendor manager |

Kiểm soát bù trừ cần có tiêu chí hiệu lực và lịch xác minh. Chỉ ghi “đã tăng giám sát” là chưa đủ; phải xác định nguồn log, độ bao phủ, người xử lý cảnh báo và bằng chứng thử nghiệm.

## 16. Kế hoạch thay thế theo giai đoạn

Kế hoạch thay thế được chia thành các giai đoạn có cổng quyết định:

### Giai đoạn 0 – Ổn định và kiểm soát rủi ro chuyển tiếp

- Xác nhận inventory, owner, luồng dữ liệu và quyền.
- Hoàn thành các biện pháp bù trừ ưu tiên cao.
- Kiểm thử restore và quy trình đối soát.
- Thiết lập KRI, exception và báo cáo định kỳ.
- Phê duyệt charter, ngân sách và owner của chương trình thay thế.

**Cổng ra:** residual risk được đánh giá, biện pháp khẩn cấp có bằng chứng và kế hoạch thay thế được phê duyệt.

### Giai đoạn 1 – Thiết kế nền tảng mới

- Xác định yêu cầu nghiệp vụ, dữ liệu, bảo mật và vận hành.
- Thiết kế kiến trúc, IAM, logging, backup, resilience và tích hợp.
- Đánh giá nhà cung cấp và shared responsibility nếu dùng dịch vụ ngoài.
- Xây dựng kế hoạch chuyển dữ liệu và kiểm thử đối soát.

**Cổng ra:** thiết kế được review, risk assessment hoàn thành và các control trọng yếu có owner.

### Giai đoạn 2 – Xây dựng và kiểm thử

- Xây dựng chức năng theo từng phạm vi.
- Kiểm thử chức năng, bảo mật, hiệu năng, tích hợp và khôi phục.
- Đối chiếu kết quả tính toán giữa LSS và nền tảng mới.
- Kiểm tra khả năng truy vết và xử lý ngoại lệ.

**Cổng ra:** tiêu chí nghiệm thu đạt, phát hiện trọng yếu được xử lý hoặc có quyết định đúng thẩm quyền.

### Giai đoạn 3 – Chuyển đổi có kiểm soát

- Chuyển dữ liệu theo kế hoạch được phê duyệt.
- Chạy song song trong thời gian đã xác định nếu phù hợp.
- Đối soát số lượng, tổng giá trị và trạng thái giao dịch.
- Có phương án rollback hoặc dừng chuyển đổi.
- Theo dõi sát sau cutover.

**Cổng ra:** business owner xác nhận kết quả và dữ liệu, risk owner xác nhận residual risk, change authority phê duyệt chuyển trạng thái.

### Giai đoạn 4 – Ngừng và loại bỏ legacy

- Xác nhận không còn quy trình hoặc tích hợp phụ thuộc LSS.
- Thu hồi tài khoản, khóa và kết nối.
- Lưu trữ hoặc hủy dữ liệu theo chính sách và nghĩa vụ.
- Xóa tài nguyên theo quy trình được phê duyệt.
- Chấm dứt hoặc điều chỉnh hợp đồng hỗ trợ.
- Cập nhật inventory, CMDB, risk register và tài liệu vận hành.

**Cổng ra:** có bằng chứng decommission, không còn phụ thuộc hoạt động và hồ sơ được cập nhật.

## 17. Kế hoạch hành động và ưu tiên

Các hành động cần được sắp xếp theo mức độ rủi ro, khả năng giảm thiểu và phụ thuộc:

| ID | Hành động | Ưu tiên | Owner | Thời hạn giả định | Tiêu chí hoàn thành |
|---|---|---|---|---|---|
| A-01 | Xác minh và thu hẹp quyền tài khoản dịch vụ | Critical | IAM/Application owner | 10 ngày | Tài khoản có owner, mục đích và quyền tối thiểu được xác minh |
| A-02 | Hoàn thiện phân đoạn mạng và luồng được phép | High | Network owner | 20 ngày | Luồng ngoài phạm vi bị chặn và có log kiểm tra |
| A-03 | Bổ sung log quản trị và kiểm thử cảnh báo | Critical | SOC/Logging owner | 10 ngày | Nguồn log trọng yếu có coverage và alert test |
| A-04 | Kiểm thử restore và đối soát đầu cuối | Critical | Backup/Business owner | 30 ngày | Kết quả restore và dữ liệu được business owner xác nhận |
| A-05 | Rà soát dữ liệu, luồng tệp và quyền xuất | High | Data owner | 20 ngày | Data flow và access review được phê duyệt |
| A-06 | Đánh giá vendor support và chuyển giao kiến thức | High | Vendor manager | 30 ngày | Đầu mối, SLA và tài liệu hỗ trợ được xác nhận |
| A-07 | Phê duyệt chương trình thay thế LSS | Critical | Executive sponsor | 45 ngày | Charter, ngân sách, owner và milestone được phê duyệt |
| A-08 | Thiết lập KRI và báo cáo legacy risk | Medium | Risk function | 15 ngày | Dashboard và escalation trigger được duyệt |

Thời hạn trong bảng là giả định để minh họa. Tổ chức phải xác định thời hạn dựa trên mức phơi lộ, nguồn lực và khả năng triển khai. Nếu không thể hoàn thành đúng hạn, owner phải báo cáo nguyên nhân, rủi ro trong thời gian chờ và phương án tạm thời.

## 18. KRI và cơ chế theo dõi

Để không biến kiểm soát chuyển tiếp thành công việc một lần, tổ chức thiết lập chỉ số theo dõi:

| KRI | Cách đo | Ngưỡng/cảnh báo minh họa | Hành động |
|---|---|---|---|
| Tài khoản dịch vụ không có owner | Số tài khoản trong inventory thiếu owner | Mục tiêu bằng 0 cho tài khoản có quyền production | Chuyển cấp IAM và service owner |
| Nguồn log trọng yếu không gửi dữ liệu | Số nguồn log mất kết nối và thời gian gián đoạn | Bất kỳ nguồn trọng yếu mất log ngoài cửa sổ được duyệt | SOC xác minh và khôi phục |
| Finding Critical/High quá hạn | Số finding chưa được xác minh khắc phục | Theo ngưỡng khẩu vị đã phê duyệt | Escalate risk owner |
| Kết quả restore | Tỷ lệ kiểm thử đạt tiêu chí | Không đạt bất kỳ tiêu chí trọng yếu nào | Mở remediation và kiểm thử lại |
| Phụ thuộc vendor chưa có phương án | Số phụ thuộc trọng yếu không có owner/contingency | Không chấp nhận phụ thuộc trọng yếu chưa được đánh giá | Vendor manager và business owner xử lý |
| Tiến độ thay thế | Milestone trễ và thời gian legacy tiếp tục hoạt động | Trễ mốc cổng quyết định đã duyệt | Executive sponsor xem xét nguồn lực và breach |

Ngưỡng chính thức cần được liên kết với risk appetite statement. Báo cáo phải phân biệt dữ liệu chưa có, dữ liệu lỗi và kết quả đạt; không coi không có số liệu là không có rủi ro.

## 19. Quyết định quản trị giả định

Sau khi xem xét phân tích, ban điều hành giả định đưa ra quyết định:

1. Cho phép LSS tiếp tục vận hành có điều kiện trong giai đoạn chuyển tiếp.
2. Phê duyệt các biện pháp bù trừ ưu tiên cao và yêu cầu xác minh bằng evidence.
3. Không cho phép mở rộng chức năng hoặc thêm luồng dữ liệu mới nếu chưa qua đánh giá thay đổi.
4. Giao một executive sponsor và một service owner chịu trách nhiệm đầu cuối cho chương trình thay thế.
5. Yêu cầu trình charter, ngân sách và milestone trong thời hạn đã định.
6. Đưa residual risk vào risk register và báo cáo định kỳ cho cấp có thẩm quyền.
7. Mọi ngoại lệ phải có phạm vi, owner, biện pháp bù trừ, ngày hết hạn và người phê duyệt.
8. Nếu kiểm soát trọng yếu không đạt, có dấu hiệu xâm nhập hoặc impact tolerance bị đe dọa, phải kích hoạt escalation/incident process và xem xét hạn chế hoặc tạm dừng dịch vụ.

Quyết định này không phải tuyên bố hệ thống an toàn hoặc chấp nhận mọi rủi ro. Nó là quyết định tiếp tục có điều kiện trong phạm vi và thời hạn được kiểm soát, với trách nhiệm báo cáo và điều kiện xem xét lại.

## 20. Điều kiện chấp nhận rủi ro và điều kiện dừng

Nếu tổ chức chấp nhận residual risk trong thời gian chuyển tiếp, hồ sơ phải nêu rõ:

- Risk scenario và tài sản bị ảnh hưởng.
- Mức rủi ro vốn có và residual risk.
- Khoảng cách so với khẩu vị.
- Lý do chưa thể loại bỏ rủi ro ngay.
- Kiểm soát bù trừ và evidence hiệu lực.
- Người chịu trách nhiệm và cấp phê duyệt.
- Thời hạn chấp nhận và ngày rà soát.
- Kế hoạch giảm thiểu/chuyển đổi.
- Điều kiện thu hồi quyết định.

Các điều kiện dừng hoặc escalation ngay có thể gồm:

- Có bằng chứng đáng tin cậy về truy cập trái phép hoặc thay đổi dữ liệu.
- Không thể giám sát các hoạt động đặc quyền trọng yếu trong thời gian vượt ngưỡng.
- Kiểm thử khôi phục thất bại và không có phương án thay thế khả thi.
- Phát hiện điểm yếu có thể gây tác động nghiêm trọng mà không có biện pháp bù trừ đủ hiệu lực.
- Vendor không thể hỗ trợ trong thời gian cần thiết và không có năng lực thay thế.
- Dịch vụ vượt impact tolerance hoặc có nguy cơ vi phạm nghĩa vụ.

Khi điều kiện dừng xuất hiện, incident commander, service owner và người có thẩm quyền cần áp dụng playbook phù hợp. Không đợi đến kỳ báo cáo tiếp theo.

## 21. Bằng chứng cần lưu

Hồ sơ đánh giá và quyết định nên bao gồm:

- Mô tả dịch vụ, ranh giới và sơ đồ kiến trúc.
- Inventory tài sản, dữ liệu, tài khoản và phụ thuộc.
- Data flow và phân loại dữ liệu.
- Kết quả đánh giá rủi ro, giả định và phương pháp.
- Bằng chứng kiểm soát hiện tại và control gap.
- Hồ sơ vulnerability/end-of-life và đánh giá vendor.
- Kết quả kiểm tra quyền, log, network và backup.
- Biên bản BIA, restore test và đối soát nghiệp vụ.
- Risk treatment plan và KRI.
- Quyết định phê duyệt, exception và điều kiện.
- Bằng chứng khắc phục và kiểm tra lại.
- Tiến độ thay thế, cutover và decommission.

Mỗi bằng chứng cần có nguồn, thời điểm, phạm vi, phiên bản và người xác nhận. Tài liệu chứa dữ liệu giao dịch hoặc thông tin cá nhân cần được phân loại, hạn chế truy cập và lưu theo chính sách.

## 22. Mẫu hồ sơ đánh giá rủi ro legacy

YAML dưới đây minh họa cấu trúc quản lý. Mọi mã, mức đánh giá, ngày và giá trị đều giả định.

~~~yaml
assessment:
  assessment_id: LSS-RISK-2026-01
  title: Đánh giá rủi ro Legacy Settlement System
  service: SECURITY_GOVERNANCE_RISK
  assessment_date: 2026-12-03
  assessor: Security and enterprise risk team
  status: Draft for governance review

system:
  system_id: LSS-001
  name: Legacy Settlement System
  business_purpose: Tính toán và hỗ trợ đối soát giao dịch
  business_owner: Chủ sở hữu nghiệp vụ thanh toán
  technical_owner: IT infrastructure owner
  lifecycle_status: End-of-support components
  environment: Production
  data_classification:
    - Confidential
  criticality: High

dependencies:
  - ERP
  - Internal identity provider
  - File transfer service
  - Banking partner
  - Legacy support vendor

risks:
  - risk_id: R-01
    scenario: Nền tảng hết hỗ trợ bị khai thác dẫn đến truy cập trái phép hoặc gián đoạn
    inherent_likelihood: 4
    inherent_impact: 5
    inherent_score: 20
    current_controls:
      - Partial network segmentation
      - Restricted remote access
    gaps:
      - No routine vendor security patch for unsupported components
      - Compensating controls need validation
    residual_rating: High
    owner: Infrastructure owner
    treatment: Mitigate and replace

  - risk_id: R-02
    scenario: Tài khoản dịch vụ có quyền rộng bị lạm dụng
    inherent_likelihood: 3
    inherent_impact: 5
    inherent_score: 15
    current_controls:
      - Internal credential store
    gaps:
      - Owner inventory incomplete
      - Privileges not fully reviewed
    residual_rating: High
    owner: IAM owner
    treatment: Reduce

  - risk_id: R-05
    scenario: Backup không khôi phục được dịch vụ và dữ liệu trong mục tiêu
    inherent_likelihood: 3
    inherent_impact: 5
    inherent_score: 15
    current_controls:
      - Scheduled backup
    gaps:
      - End-to-end restore test incomplete
    residual_rating: High
    owner: Backup and business owner
    treatment: Test and improve

transitional_controls:
  - control_id: TC-01
    description: Thu hẹp luồng mạng được phép
    owner: Network owner
    evidence_required: Approved rule review and flow logs
  - control_id: TC-02
    description: Rà soát tài khoản dịch vụ
    owner: IAM owner
    evidence_required: Inventory, owner and access review
  - control_id: TC-03
    description: Khôi phục log quản trị tập trung
    owner: SOC/logging owner
    evidence_required: Coverage report and alert test
  - control_id: TC-04
    description: Kiểm thử restore và đối soát
    owner: Backup and business owner
    evidence_required: Restore report and reconciliation sign-off

decision:
  proposed_option: Controlled operation with compensating controls and phased replacement
  approver: Authorized executive risk authority
  approval_status: Pending
  conditions:
    - High-priority controls verified
    - Residual risk formally reviewed
    - Replacement charter and funding approved
    - No scope expansion without change approval

review:
  next_review_date: 2027-01-15
  triggers:
    - Security incident
    - Critical control failure
    - Restore test failure
    - Replacement milestone delay
    - New legal or contractual requirement
~~~

Mẫu này không thay thế risk register chính thức. Hồ sơ thực tế cần liên kết đến mã tài sản, control, evidence, action và quyết định được lưu trong hệ thống quản trị của tổ chức.

## 23. Bài học rút ra

Từ case study có thể rút ra các bài học:

1. Tuổi đời hệ thống là tín hiệu cần đánh giá, không phải kết luận rủi ro.
2. Cần đánh giá dịch vụ và kết quả nghiệp vụ, không chỉ máy chủ hoặc ứng dụng.
3. Hết hỗ trợ làm thay đổi khả năng xử lý điểm yếu; kiểm soát bù trừ phải có bằng chứng.
4. Quyền dịch vụ, logging và khả năng khôi phục thường là các điểm cần xác minh sớm.
5. Backup thành công không đồng nghĩa dịch vụ khôi phục thành công.
6. Phụ thuộc vendor và kiến thức cá nhân có thể tạo rủi ro liên tục kinh doanh.
7. Quyết định tiếp tục vận hành cần có điều kiện, thời hạn và cấp phê duyệt.
8. Kế hoạch thay thế cần được quản lý như một chương trình có owner, ngân sách và cổng quyết định.
9. Residual risk phải được đánh giá lại khi kiểm soát thay đổi hoặc khi có bằng chứng mới.
10. Decommission cũng cần quản trị: thu hồi quyền, dữ liệu, kết nối và hợp đồng.

## 24. Câu hỏi thảo luận

1. Vì sao không thể kết luận hệ thống legacy có rủi ro cao chỉ dựa vào tuổi đời?
2. Nếu hệ thống không thể vá, những kiểm soát bù trừ nào có thể giảm phơi lộ và giới hạn tác động?
3. Bằng chứng nào cần có để kết luận phân đoạn mạng và giám sát thực sự hiệu quả?
4. Khi nào tổ chức nên nâng cấp tại chỗ, thay thế theo giai đoạn hoặc ngừng hệ thống?
5. Ai có thẩm quyền chấp nhận residual risk và điều kiện nào không thể miễn trừ?
6. Nếu restore test thất bại nhưng hệ thống vẫn đang hoạt động, tổ chức cần chuyển cấp ra sao?
7. Làm thế nào để phát hiện phụ thuộc vào một cá nhân hoặc vendor duy nhất?
8. Khi chuyển dữ liệu sang nền tảng mới, cần kiểm soát tính toàn vẹn và khả năng đối soát như thế nào?
9. Những chỉ số nào giúp lãnh đạo nhận biết rủi ro legacy đang tăng?
10. Khi nào quyết định tiếp tục vận hành phải được xem xét lại ngay?

## 25. Checklist đánh giá hệ thống legacy

- [ ] Mục đích, ranh giới và dịch vụ nghiệp vụ được mô tả rõ.
- [ ] Có business owner, technical owner, data owner và risk owner.
- [ ] Inventory tài sản, dữ liệu, tài khoản và phụ thuộc được xác minh.
- [ ] Vòng đời hỗ trợ của hệ điều hành, ứng dụng và thành phần được xác định.
- [ ] Luồng dữ liệu và kết nối được lập bản đồ.
- [ ] Quyền người dùng, tài khoản dịch vụ và quyền đặc quyền được rà soát.
- [ ] Network segmentation và remote access được xác minh.
- [ ] Logging, alerting và khả năng điều tra được kiểm tra.
- [ ] Backup, restore và đối soát đầu cuối được thử nghiệm.
- [ ] Vendor support, hợp đồng và chuyển giao kiến thức được đánh giá.
- [ ] Risk scenario, likelihood, impact và residual risk được ghi nhận.
- [ ] Khoảng cách so với risk appetite được xác định.
- [ ] Có phương án xử lý và kiểm soát bù trừ cho giai đoạn chuyển tiếp.
- [ ] Exception có owner, điều kiện, thời hạn và phê duyệt.
- [ ] Kế hoạch thay thế/ngừng hệ thống có ngân sách, milestone và cổng quyết định.
- [ ] KRI, trigger escalation và lịch rà soát được thiết lập.
- [ ] Bằng chứng và quyết định được lưu có thể truy vết.
- [ ] Có điều kiện dừng hoặc xem xét lại khi rủi ro tăng.

## 26. Kết luận

Quản trị rủi ro hệ thống legacy đòi hỏi tổ chức hiểu rõ dịch vụ nghiệp vụ, tài sản, dữ liệu, phụ thuộc và các kiểm soát đang thực sự hoạt động. Case study cho thấy nền tảng hết hỗ trợ, quyền dịch vụ rộng, khoảng trống giám sát và kiểm thử khôi phục chưa đầy đủ có thể tạo residual risk vượt khẩu vị dù hệ thống chưa ghi nhận sự cố. Tổ chức cần xác minh bằng chứng, triển khai kiểm soát bù trừ có thời hạn, giao owner, thiết lập KRI và phê duyệt kế hoạch thay thế với các cổng quyết định rõ ràng. Quyết định tiếp tục vận hành chỉ có cơ sở khi phạm vi, điều kiện, trách nhiệm và cách chuyển cấp được xác định; đồng thời phải có kế hoạch kết thúc phụ thuộc legacy và xác minh decommission đầy đủ.
