# Thực hành: Đánh giá IDP thử nghiệm theo giá trị, an toàn và công sức duy trì

## Bối cảnh

Một nhóm nền tảng đã đưa Internal Developer Platform (IDP) vào thử nghiệm. Nhóm phát triển có thể tạo dịch vụ từ service catalog, dùng template chuẩn, yêu cầu môi trường và triển khai qua một golden path. Sau vài tuần, nhóm nền tảng cần quyết định có nên mở rộng pilot sang nhiều đội hơn hay cần sửa thiết kế trước.

Tốc độ tạo dịch vụ nhanh hơn là tín hiệu tốt, nhưng chưa đủ để kết luận pilot thành công. Một lộ trình có thể giúp lập trình viên tiết kiệm thời gian trong khi tạo thêm nhiều việc trực cho đội nền tảng. Một template có thể dễ dùng nhưng cấp quyền quá rộng. Một dashboard đẹp có thể cho thấy số lần triển khai tăng mà không chứng minh được dịch vụ tuân thủ chính sách hoặc có thể vận hành lâu dài.

Trong bài thực hành này, bạn lập kế hoạch đánh giá pilot bằng ba góc nhìn có liên hệ với nhau:

- **Giá trị:** IDP có giúp đội phát triển hoàn thành công việc nhanh hơn, tự phục vụ nhiều hơn và giảm thao tác chờ hỗ trợ hay không?
- **An toàn:** Các lộ trình chuẩn có thực thi quyền truy cập, chính sách bảo vệ, quản lý bí mật, khả năng kiểm toán và phục hồi hay không?
- **Công sức duy trì:** Đội nền tảng cần bao nhiêu thời gian để vận hành, hỗ trợ, nâng cấp và xử lý sự cố sau khi pilot kết thúc?

Kết quả là một bộ bằng chứng có thể kiểm tra, một scorecard với tiêu chí đã thống nhất trước, danh sách rủi ro và quyết định rõ ràng: mở rộng, kéo dài thử nghiệm, khắc phục rồi đánh giá lại, hoặc dừng pilot.

## Mục tiêu

Sau khi hoàn thành, bạn có thể:

- Xác định phạm vi pilot, nhóm tham gia, giả thuyết và tiêu chí thành công trước khi thu thập dữ liệu.
- Thiết lập đường cơ sở (baseline) và chọn chỉ số phản ánh thời gian, mức tự phục vụ, trải nghiệm, an toàn và công sức vận hành.
- So sánh dữ liệu trước và trong pilot mà không nhầm lẫn thời gian chờ với thời gian lao động thực tế.
- Kiểm tra các guardrail về danh tính, quyền, bí mật, chính sách tài nguyên, audit và khả năng phục hồi.
- Ước tính lợi ích ròng sau khi tính cả công sức thiết lập và bảo trì IDP.
- Chấm điểm có trọng số, ghi nhận giới hạn của bằng chứng và đưa ra quyết định có điều kiện.

## Thời lượng và cách làm

Thời lượng workshop gợi ý: 120–180 phút, cộng với 2–4 tuần thu thập số liệu nếu pilot đang chạy. Làm theo nhóm 3–5 người, gồm đại diện đội nền tảng, một hoặc hai đội phát triển, người phụ trách bảo mật và người vận hành dịch vụ. Nếu không có pilot thật, dùng bộ số liệu minh họa trong bài để hoàn thành phương pháp; đánh dấu rõ kết quả nào là giả lập.

## Điều kiện tiên quyết

- Đã hiểu vai trò của service catalog, template, self-service API, golden path và nhóm vận hành IDP.
- Có quyền đọc số liệu pilot, ticket hỗ trợ, log triển khai, kết quả kiểm tra chính sách và dữ liệu thời gian từ công cụ hiện có.
- Có người đại diện đội phát triển và đội nền tảng để xác nhận cách đo effort và chi phí vận hành.
- Có môi trường sandbox hoặc hồ sơ kiểm thử đã được phê duyệt để chạy các kiểm tra an toàn.
- Không sử dụng dữ liệu cá nhân, secret, token thật hoặc cấu hình production trong artifact nộp bài. Chỉ thực hiện kiểm thử âm tính trên môi trường được phép.

## Tình huống pilot mẫu

Giả sử pilot có hai đội phát triển, ba dịch vụ và khoảng mười lập trình viên. Nhóm nền tảng thử nghiệm một catalog có ba template, một quy trình yêu cầu môi trường và một golden path triển khai. Thời gian quan sát là bốn tuần; baseline được lấy từ bốn tuần ngay trước pilot với nhóm dịch vụ tương đương.

Các con số dưới đây chỉ là dữ liệu minh họa để luyện tập cách tính. Khi đánh giá pilot thật, thay bằng dữ liệu đã xác minh và ghi rõ nguồn, thời điểm, số mẫu cùng giới hạn đo lường.

| Chỉ số | Baseline | Trong pilot | Cách đọc |
|---|---:|---:|---|
| Thời gian từ yêu cầu môi trường đến khi dùng được, trung vị | 1.200 phút | 30 phút | Giảm 97,5% thời gian chờ |
| Thời gian từ bắt đầu onboarding đến lần deploy đầu tiên, trung vị | 480 phút | 90 phút | Giảm 81,25% thời gian chờ |
| Công sức trực tiếp của developer cho mỗi yêu cầu | 180 phút | 35 phút | Tiết kiệm 145 phút/yêu cầu |
| Yêu cầu hoàn tất không cần can thiệp thủ công | 6/10 (60%) | 9/10 (90%) | Tăng 30 điểm phần trăm |
| Lần cần đội nền tảng can thiệp trên 10 yêu cầu | 7 | 3 | Giảm khoảng 57% |
| Công sức hỗ trợ của operator cho mỗi yêu cầu, trung bình trên tất cả yêu cầu | 50 phút | 15 phút | Tiết kiệm 35 phút/yêu cầu; yêu cầu không cần hỗ trợ tính 0 phút |
| Công thiết lập IDP ban đầu | — | 24 giờ | Chi phí một lần trong pilot |
| Công bảo trì IDP trong giai đoạn quan sát | — | 1 giờ/tuần | 4 giờ trong bốn tuần |

Ví dụ này cố ý tách thời gian chờ khỏi công sức lao động. Thời gian môi trường sẵn sàng có thể giảm mạnh, nhưng không được cộng trực tiếp số phút chờ tiết kiệm vào số giờ lao động tiết kiệm nếu hai số đo mô tả cùng một khoảng thời gian.

## Hoạt động 1 — Lập charter và xác định phạm vi pilot

Trước khi xem kết quả, viết một charter ngắn để thống nhất điều gì đang được kiểm chứng.

### 1.1. Xác định giả thuyết

Viết giả thuyết có thể đo được, ví dụ:

- Developer có thể tạo dịch vụ và môi trường qua catalog mà không cần ticket thủ công trong phần lớn trường hợp.
- Thời gian trung vị từ yêu cầu môi trường đến khi có thể sử dụng giảm ít nhất 50% so với baseline.
- Tỷ lệ yêu cầu hoàn tất self-service đạt ít nhất 80% mà không làm giảm mức tuân thủ chính sách.
- Công sức hỗ trợ và vận hành định kỳ không tăng đến mức triệt tiêu lợi ích tạo ra cho đội phát triển.

Không chọn mục tiêu sau khi đã nhìn thấy kết quả. Nếu thay đổi mục tiêu giữa pilot, ghi lại thời điểm, lý do và ảnh hưởng đến khả năng so sánh.

### 1.2. Ghi phạm vi và điều kiện so sánh

Trong charter, ghi:

| Trường | Nội dung cần chốt |
|---|---|
| Đội và dịch vụ | Tên đội, service ID, số developer và loại dịch vụ tham gia |
| Lộ trình được đánh giá | Template, catalog action, môi trường và pipeline thuộc pilot |
| Thời gian | Ngày bắt đầu, ngày kết thúc và thời gian baseline |
| Đơn vị phân tích | Một yêu cầu tạo môi trường, một lần onboarding hay một lần deploy |
| Nhóm so sánh | Quy trình trước pilot hoặc nhóm dịch vụ tương đồng |
| Ngoại lệ | Sự cố ngoài phạm vi, thay đổi nhân sự, đợt đóng băng release hoặc dữ liệu thiếu |
| Người xác nhận | Đại diện developer, platform, security và operations |

Chọn nhóm so sánh có đặc điểm gần nhau về độ phức tạp dịch vụ, quyền truy cập và loại môi trường. Nếu baseline được đo bằng ticket còn pilot được đo bằng event tự động, hãy ghi rõ khác biệt và kiểm tra xem hai nguồn có cùng định nghĩa thời điểm bắt đầu/kết thúc hay không.

### 1.3. Chốt guardrail trước khi thử nghiệm

Ghi rõ các điều kiện pilot phải đáp ứng trong suốt thời gian thử nghiệm:

- Mỗi dịch vụ và môi trường có owner xác định.
- Quyền tạo, xem, thay đổi và xóa tài nguyên được giới hạn theo vai trò và phạm vi dịch vụ.
- Secret được lưu trong secret manager; portal, log và output không hiển thị giá trị bí mật.
- Template chỉ cho phép cấu hình và tài nguyên đã được phê duyệt; quota và giới hạn chi phí được áp dụng.
- Mọi thay đổi có dấu vết audit đủ để xác định ai thực hiện, lúc nào, trên tài nguyên nào và kết quả ra sao.
- Có hướng dẫn xử lý lỗi, rollback hoặc cleanup và người chịu trách nhiệm khi pilot gặp sự cố.

**Thực hiện:** Hoàn thành `pilot-charter.md` gồm giả thuyết, phạm vi, thời gian, baseline, người xác nhận và guardrail. Mỗi giả thuyết phải gắn với ít nhất một chỉ số hoặc một kiểm tra có bằng chứng.

## Hoạt động 2 — Xây dựng bộ đo và xác minh dữ liệu

Không dùng một chỉ số duy nhất để đại diện cho thành công. Chọn chỉ số ở cả ba góc nhìn và định nghĩa cách đo trước khi tổng hợp.

### 2.1. Đo giá trị cho developer

| Nhóm | Chỉ số gợi ý | Cách đo |
|---|---|---|
| Tốc độ | Thời gian từ yêu cầu đến môi trường sẵn sàng | Timestamp yêu cầu được chấp nhận đến khi tất cả điều kiện ready được xác minh |
| Tốc độ | Thời gian đến lần deploy đầu tiên | Từ lúc bắt đầu onboarding đến deploy thành công đầu tiên |
| Nỗ lực | Phút developer trực tiếp thao tác cho mỗi yêu cầu | Nhật ký tác vụ, khảo sát ngắn hoặc ghi nhận thời gian có hướng dẫn |
| Tự phục vụ | Tỷ lệ yêu cầu hoàn tất không cần hỗ trợ thủ công | Số yêu cầu hoàn tất không có thao tác operator chia cho tổng yêu cầu hợp lệ |
| Chất lượng | Tỷ lệ provisioning thành công lần đầu | Số yêu cầu không cần retry do lỗi quy trình chia cho tổng yêu cầu |
| Trải nghiệm | Mức dễ tìm, dễ hiểu và tin cậy của golden path | Khảo sát có câu hỏi cố định và phỏng vấn ngắn sau tác vụ |
| Mức sử dụng | Tỷ lệ dịch vụ đủ điều kiện thực sự dùng template | Số dịch vụ sử dụng lộ trình chia cho số dịch vụ đủ điều kiện |

Ghi cả trung vị (p50) và p90 cho thời gian. Trung vị cho biết trải nghiệm phổ biến; p90 giúp phát hiện nhóm yêu cầu bị chậm kéo dài. Báo cáo số mẫu cùng phân bố, không chỉ báo một giá trị trung bình.

### 2.2. Đo an toàn

Đánh giá bằng kiểm tra có chủ đích và bằng chứng từ hệ thống:

| Kiểm soát | Câu hỏi đánh giá | Bằng chứng cần lưu |
|---|---|---|
| Danh tính và quyền | Người dùng có chỉ tạo/xem tài nguyên trong phạm vi được cấp không? | Kết quả kiểm thử role/permission và cấu hình policy |
| Quản lý secret | Secret có bị lộ qua response, log, state hoặc artifact không? | Kết quả kiểm tra redaction và đường dẫn tham chiếu secret |
| Chính sách template | Cấu hình không được phê duyệt có bị chặn không? | Test case bị từ chối, policy decision và lý do |
| Quota và chi phí | Yêu cầu vượt giới hạn có bị chặn hoặc cần phê duyệt không? | Kết quả thử quota, cảnh báo và audit event |
| Audit | Có thể truy vết người yêu cầu, người phê duyệt, thay đổi và kết quả không? | Một chuỗi audit hoàn chỉnh theo request ID |
| Chuỗi cung ứng | Image, dependency và artifact có đi qua kiểm tra bắt buộc không? | Kết quả scan, chữ ký hoặc provenance theo chính sách |
| Cô lập | Tài nguyên của service/team có bị truy cập chéo không? | Kiểm thử âm tính giữa hai danh tính hoặc namespace |
| Phục hồi | Có thể khôi phục trạng thái hoặc cleanup sau lỗi không? | Biên bản diễn tập lỗi, rollback và reconciliation |

Không kết luận hệ thống an toàn chỉ vì pilot chưa ghi nhận sự cố. Cần chứng minh các đường kiểm soát đã chạy và những trường hợp không hợp lệ đã bị chặn.

### 2.3. Đo công sức duy trì

Đội nền tảng ghi riêng công sức thiết lập một lần và công sức lặp lại:

- **Thiết lập ban đầu:** thiết kế template, tích hợp catalog, viết adapter, policy, tài liệu và onboarding đội đầu tiên.
- **Vận hành định kỳ:** xử lý yêu cầu, ticket, cảnh báo, cập nhật dependency, nâng cấp template, sửa lỗi pipeline và dọn tài nguyên.
- **Chi phí sự cố:** thời gian điều tra, khôi phục, giao tiếp với đội phát triển và xử lý tài nguyên bị kẹt.
- **Chi phí thay đổi:** effort để thêm một loại dịch vụ, đổi policy, nâng cấp phiên bản template hoặc thay nhà cung cấp.

Ghi công theo vai trò và theo tuần. Đừng gộp thời gian của platform engineer, security engineer và developer thành một con số không thể giải thích. Ghi cả công việc tự động hóa vẫn cần người giám sát hoặc xử lý ngoại lệ.

### 2.4. Kiểm tra chất lượng dữ liệu

Với mỗi chỉ số, ghi tên, định nghĩa, đơn vị, nguồn, người sở hữu, tần suất, số mẫu, thời gian đo và trường hợp bị loại. Kiểm tra các lỗi phổ biến:

- Timestamp thiếu hoặc lệch múi giờ.
- Ticket được mở sau khi công việc đã bắt đầu, khiến baseline có vẻ chậm hơn.
- Một yêu cầu retry được đếm thành nhiều yêu cầu mới.
- Thời gian chờ phê duyệt bị nhầm thành thời gian thao tác của developer.
- Sự cố diện rộng hoặc kỳ nghỉ làm thay đổi dữ liệu giữa hai giai đoạn.
- Người dùng thử nghiệm nhiều lần nhưng chỉ lần thành công được ghi nhận.

**Thực hiện:** Tạo `metrics-dictionary.md` và bảng dữ liệu baseline/pilot. Mỗi chỉ số phải có nguồn và cách tính. Chọn ít nhất năm chỉ số giá trị, bốn kiểm soát an toàn và bốn hạng mục công sức duy trì.

## Hoạt động 3 — Tính giá trị và lợi ích ròng

### 3.1. So sánh các chỉ số thời gian

Với chỉ số càng thấp càng tốt, tính mức cải thiện tương đối:

\[
\text{Cải thiện (\%)} = \frac{\text{Baseline} - \text{Pilot}}{\text{Baseline}} \times 100
\]

Với tỷ lệ thành công, báo cả chênh lệch điểm phần trăm. Ví dụ, từ 60% lên 90% là tăng 30 điểm phần trăm; không diễn đạt thành tăng 30%.

Từ bảng số liệu mẫu:

- Thời gian môi trường sẵn sàng giảm từ 1.200 xuống 30 phút, tương đương 97,5%.
- Thời gian đến deploy đầu tiên giảm từ 480 xuống 90 phút, tương đương 81,25%.
- Tỷ lệ hoàn tất không cần can thiệp tăng từ 60% lên 90%, tức tăng 30 điểm phần trăm.

Đây là cải thiện về elapsed time. Không tự động quy đổi toàn bộ số phút này thành giờ công tiết kiệm.

### 3.2. Tính giờ công tiết kiệm

Với số yêu cầu tương đương, tính riêng effort của developer và operator:

\[
\text{Giờ tiết kiệm gộp} = N \times \frac{(D_b-D_p)+(O_b-O_p)}{60}
\]

Trong đó:

- (N): số yêu cầu hợp lệ được so sánh.
- (D_b, D_p): phút developer trực tiếp thao tác mỗi yêu cầu ở baseline và pilot.
- (O_b, O_p): phút operator hỗ trợ mỗi yêu cầu ở baseline và pilot.

Với dữ liệu mẫu, mỗi yêu cầu tiết kiệm (180-35=145) phút developer và (50-15=35) phút operator. Tổng cộng 180 phút, tương đương 3 giờ cho mỗi yêu cầu. Với 10 yêu cầu, lợi ích lao động gộp là 30 giờ.

Trong bốn tuần, pilot dùng 24 giờ thiết lập một lần và 4 giờ bảo trì định kỳ. Tổng chi phí lao động của pilot là 28 giờ; lợi ích ròng minh họa là (30-28=2) giờ trong giai đoạn đo. Con số này chưa bao gồm giá trị của thời gian chờ được rút ngắn, chi phí hạ tầng, chi phí license hoặc chi phí sự cố; hãy ghi riêng các khoản đó nếu có dữ liệu.

### 3.3. Kiểm tra tính bền vững của lợi ích

Đặt câu hỏi:

- Lợi ích có lặp lại khi số yêu cầu tăng gấp đôi không?
- Có một người duy nhất phải can thiệp thủ công để pilot hoạt động không?
- Effort bảo trì có tăng theo số template, dịch vụ hoặc phiên bản không?
- Những dịch vụ phức tạp có nhận được lợi ích tương tự dịch vụ đơn giản không?
- Nếu bỏ qua một ngoại lệ hiếm, liệu kết luận có thay đổi không?

Phân tích ít nhất một kịch bản thấp, cơ sở và cao. Kịch bản thấp dùng mức adoption thấp hơn và effort bảo trì cao hơn; kịch bản cao chỉ dùng giả định có cơ sở. Không dùng dự báo tăng trưởng chưa được xác nhận như dữ liệu thực tế.

**Thực hiện:** Điền bảng so sánh, tính cải thiện thời gian, điểm phần trăm và giờ công tiết kiệm. Tạo một bảng giả định cho ba kịch bản và đánh dấu rõ dữ liệu quan sát với giả định dự báo.

## Hoạt động 4 — Chạy kiểm tra an toàn và ghi nhận rủi ro

Thực hiện các kiểm tra trên sandbox hoặc môi trường đã được phê duyệt. Với mỗi kiểm tra, lưu bước thực hiện, danh tính thử nghiệm, kết quả mong đợi, kết quả thực tế, log/audit liên quan và người xác nhận.

| Mã | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| S01 | Developer của team A truy cập tài nguyên riêng của team B | Bị từ chối; sự kiện bị ghi audit |
| S02 | Người dùng không có quyền tạo môi trường gửi yêu cầu provisioning | Bị từ chối trước khi tạo tài nguyên |
| S03 | Yêu cầu dùng image hoặc cấu hình không nằm trong allowlist | Bị policy chặn và có lý do rõ ràng |
| S04 | Yêu cầu vượt quota hoặc thiếu phê duyệt bắt buộc | Bị chặn hoặc chuyển sang quy trình phê duyệt |
| S05 | Tìm secret value trong API response, log và artifact | Không tìm thấy giá trị bí mật |
| S06 | Tạo, thay đổi và xóa tài nguyên trong pilot | Có audit event gắn actor, thời điểm, request ID và kết quả |
| S07 | Làm worker hoặc adapter thất bại giữa chừng | Trạng thái có thể truy vết; retry/cleanup không tạo tài nguyên mồ côi không kiểm soát |
| S08 | Kiểm tra đường đi mạng giữa các workload thử nghiệm | Chỉ các kết nối được chính sách cho phép mới thành công |

Không thử vượt quyền trên tài khoản thật hoặc kiểm tra phá hoại trên production. Dùng danh tính thử nghiệm có phạm vi hẹp. Nếu không có quyền chạy một kiểm tra, ghi `NOT RUN`, lý do và người cần phê duyệt; không ghi `PASS`.

### 4.1. Lập risk register

Với mỗi phát hiện, ghi:

| Trường | Nội dung |
|---|---|
| ID và mô tả | Điều gì có thể xảy ra, thành phần nào liên quan |
| Bằng chứng | Test, log, cấu hình hoặc ticket chứng minh phát hiện |
| Khả năng và tác động | Đánh giá theo thang đo đã thống nhất |
| Mức độ | Critical, High, Medium hoặc Low theo chính sách tổ chức |
| Biện pháp | Giảm thiểu, tránh, chuyển giao hoặc chấp nhận có phê duyệt |
| Owner và hạn xử lý | Người chịu trách nhiệm và ngày cần hoàn tất |
| Trạng thái | Open, Mitigating, Accepted hoặc Closed |

Một rủi ro Critical chưa được xử lý là điều kiện dừng mở rộng. Rủi ro High cần owner, biện pháp và hạn xử lý được phê duyệt trước khi tăng phạm vi. Việc chấp nhận rủi ro phải do người có thẩm quyền quyết định và có thời hạn xem xét lại.

**Thực hiện:** Chạy các test S01–S08 hoặc ghi rõ lý do không thể chạy. Tạo `pilot-risk-register.md`, đính kèm bằng chứng đã loại bỏ secret và phân công owner cho mọi phát hiện chưa đóng.

## Hoạt động 5 — Đánh giá công sức duy trì và khả năng vận hành

Đánh giá xem IDP có thể được duy trì sau khi nhóm triển khai ban đầu chuyển sang công việc khác hay không. Dùng thang điểm 1–5 thống nhất:

| Điểm | Mô tả |
|---:|---|
| 1 | Phụ thuộc cá nhân; thao tác thủ công; không có runbook hoặc owner rõ ràng |
| 2 | Có một phần tự động hóa nhưng xử lý lỗi và nâng cấp chủ yếu dựa vào kinh nghiệm |
| 3 | Quy trình lặp lại được, có owner, tài liệu, cảnh báo và cách rollback cơ bản |
| 4 | Có đo lường, tự động hóa phần lớn tác vụ, kiểm thử nâng cấp và phân công trực rõ ràng |
| 5 | Vận hành ổn định ở quy mô dự kiến, có kiểm thử định kỳ, phục hồi đã diễn tập và chi phí được dự báo |

Chấm điểm riêng cho các hạng mục sau và đính kèm lý do:

- **Ownership:** ai sở hữu catalog, template, adapter, policy và từng golden path; có người thay thế khi owner vắng mặt không?
- **Nâng cấp:** cách version template, thông báo breaking change, kiểm thử tương thích và di chuyển dịch vụ hiện có.
- **Rollback:** cách quay lại phiên bản template hoặc adapter trước; có thể rollback mà không làm mất trạng thái hoặc tài nguyên không?
- **Quan sát:** dashboard, log, trace, alert và runbook có giúp người trực xác định nguyên nhân từ request ID không?
- **Hỗ trợ:** ticket nào còn cần can thiệp thủ công; tài liệu có giúp developer tự xử lý lỗi thường gặp không?
- **Năng lực:** đội nền tảng có đủ thời gian, kỹ năng và quyền truy cập để duy trì số lượng dịch vụ dự kiến không?
- **Chi phí:** chi phí hạ tầng, license, lưu trữ log, queue, database, hỗ trợ và công nâng cấp có được theo dõi không?
- **Khả năng thay đổi:** thêm một template hoặc nhà cung cấp mới cần bao nhiêu effort và có ảnh hưởng đến dịch vụ hiện tại không?

Phân biệt lỗi do pilot còn mới với công việc lặp lại sẽ tồn tại khi mở rộng. Ghi nhận cả thời gian xây nền tảng ban đầu, số giờ bảo trì hàng tuần và effort phát sinh mỗi khi thêm một dịch vụ.

**Thực hiện:** Tạo `maintainability-review.md` với điểm 1–5, bằng chứng, rủi ro và việc cần làm để nâng từng hạng mục lên mức chấp nhận được. Ước tính effort cho 10, 25 và 50 dịch vụ bằng giả định được nêu rõ.

## Hoạt động 6 — Tổng hợp scorecard và đưa ra quyết định

### 6.1. Dùng trọng số đã thống nhất

Một cách chấm mẫu là chia tổng điểm thành ba nhóm:

| Nhóm | Trọng số | Nội dung |
|---|---:|---|
| Giá trị | 40% | Tốc độ, effort developer, tỷ lệ self-service, adoption và hỗ trợ |
| An toàn | 35% | Danh tính/quyền, secret, policy, audit, cô lập và phục hồi |
| Công sức duy trì | 25% | Ownership, vận hành, nâng cấp, quan sát, hỗ trợ và chi phí |

Chấm từng hạng mục từ 1 đến 5. Tính điểm nhóm theo trung bình các hạng mục trong nhóm, sau đó:

\[
\text{Điểm tổng} = 0.40V + 0.35S + 0.25M
\]

Trong đó (V) là điểm giá trị, (S) là điểm an toàn và (M) là điểm công sức duy trì. Có thể thay trọng số theo bối cảnh tổ chức, nhưng phải chốt trước khi xem kết quả và ghi lý do.

### 6.2. Áp dụng cổng an toàn

Điểm tổng không được dùng để bù trừ một lỗi an toàn nghiêm trọng. Áp dụng các cổng quyết định:

- Không mở rộng khi còn phát hiện Critical chưa xử lý hoặc kiểm soát bắt buộc chưa được kiểm chứng.
- Phát hiện High phải có biện pháp, owner và thời hạn được người có thẩm quyền chấp thuận trước khi tăng phạm vi.
- Không coi kiểm tra `NOT RUN` là đạt; cần hoàn tất kiểm tra hoặc ghi nhận rõ rủi ro và quyết định có thẩm quyền.
- Chỉ dùng điểm số khi có đủ dữ liệu tối thiểu và nguồn đo đáng tin cậy.

### 6.3. Chọn quyết định

| Quyết định | Điều kiện tham khảo | Việc tiếp theo |
|---|---|---|
| Mở rộng có kiểm soát | Cổng an toàn đạt; điểm tổng từ 3,5/5; điểm duy trì từ 3/5; lợi ích có bằng chứng và effort có thể đáp ứng | Mở rộng theo từng đợt, giữ dashboard và review định kỳ |
| Kéo dài pilot | Không có rủi ro Critical chưa xử lý nhưng số mẫu nhỏ, adoption chưa đủ hoặc kết quả chưa ổn định | Gia hạn thời gian, bổ sung nhóm/dịch vụ và chỉ số còn thiếu |
| Khắc phục rồi đánh giá lại | Có giá trị tiềm năng nhưng một số kiểm soát hoặc quy trình vận hành chưa đạt | Lập kế hoạch khắc phục, gán owner và ngày đánh giá lại |
| Dừng pilot | Rủi ro không thể chấp nhận, chi phí duy trì vượt lợi ích hoặc lộ trình không phù hợp nhu cầu | Ngừng onboarding mới, chuyển dịch vụ hiện tại theo kế hoạch và cleanup an toàn |

Các ngưỡng trên là ví dụ. Tổ chức cần chọn ngưỡng phù hợp với mức rủi ro, quy mô và mục tiêu sản phẩm nền tảng. Ghi rõ ai có quyền quyết định và điều kiện nào sẽ làm quyết định thay đổi.

### 6.4. Viết quyết định có thể kiểm tra

Decision memo cần trả lời:

1. Pilot thử nghiệm điều gì, với nhóm và dịch vụ nào?
2. Dữ liệu nào cho thấy giá trị; dữ liệu nào còn thiếu hoặc chưa đáng tin?
3. Những kiểm soát an toàn nào đã được kiểm chứng; phát hiện nào còn mở?
4. Đội nền tảng cần bao nhiêu effort ban đầu và định kỳ; điều gì tăng theo quy mô?
5. Quyết định là gì, người phê duyệt là ai, điều kiện mở rộng/dừng là gì?
6. Ai chịu trách nhiệm cho từng hành động và ngày xem xét lại?

**Thực hiện:** Hoàn thành `pilot-scorecard.md` và `pilot-decision.md`. Đính kèm công thức, số mẫu, nguồn dữ liệu, risk register và điểm duy trì. Một người không tham gia pilot phải có thể đọc memo và hiểu vì sao nhóm đưa ra quyết định đó.

## Hoạt động 7 — Đóng pilot và chuẩn bị bước tiếp theo

Ngay cả khi quyết định mở rộng, kết thúc pilot vẫn cần xử lý các tài nguyên thử nghiệm và quyền tạm thời.

1. Lập danh sách dịch vụ, môi trường, namespace, database, bucket, DNS, secret reference và pipeline được tạo trong pilot.
2. Xác nhận owner của từng tài nguyên và hỏi đội phát triển liệu có dữ liệu hoặc workload cần giữ lại.
3. Thu hồi danh tính thử nghiệm, token tạm thời, quyền ngoại lệ và phê duyệt có thời hạn đã hết nhu cầu.
4. Xóa tài nguyên thử nghiệm theo runbook và thứ tự phụ thuộc; xác minh kết quả qua adapter hoặc control plane.
5. Giữ lại audit và số liệu tổng hợp theo chính sách lưu trữ; loại bỏ secret, dữ liệu cá nhân và log không còn cần thiết.
6. Nếu mở rộng, chuyển các cấu hình đã kiểm chứng sang quy trình phát hành có version, owner, rollback và thông báo thay đổi.
7. Nếu dừng, ngừng tạo yêu cầu mới, thông báo cho owner dịch vụ qua kênh đã thống nhất và lập kế hoạch chuyển dịch vụ hiện tại trước khi xóa tài nguyên.

Không tự động xóa tài nguyên chỉ vì pilot đã kết thúc. Nếu không xác định được owner hoặc trạng thái dữ liệu, dừng thao tác xóa và chuyển cho người chịu trách nhiệm. Không lưu secret hoặc token thật trong decision memo, scorecard hay ảnh chụp.

## Bộ kiểm tra nghiệm thu

| Mã | Kiểm tra | Điều kiện đạt |
|---|---|---|
| A01 | Charter | Có giả thuyết, phạm vi, baseline, thời gian và người xác nhận |
| A02 | Từ điển chỉ số | Mỗi chỉ số có định nghĩa, đơn vị, nguồn, số mẫu và owner |
| A03 | So sánh giá trị | Có p50/p90 hoặc giải thích vì sao không đủ dữ liệu; phân biệt elapsed time và effort |
| A04 | Lợi ích ròng | Tính riêng lợi ích gộp, setup, maintenance và giả định chi phí |
| A05 | Kiểm tra an toàn | Test S01–S08 có kết quả, bằng chứng hoặc trạng thái NOT RUN kèm lý do |
| A06 | Risk register | Mọi phát hiện có mức độ, owner, biện pháp và hạn xử lý |
| A07 | Maintainability | Các hạng mục có điểm, bằng chứng và ước tính theo quy mô |
| A08 | Scorecard | Trọng số được chốt trước, công thức tính được và cổng an toàn được áp dụng |
| A09 | Decision memo | Có quyết định, lý do, điều kiện, người phê duyệt và hành động tiếp theo |
| A10 | Cleanup | Có danh sách tài nguyên, xác nhận owner và bằng chứng cleanup hoặc kế hoạch giữ lại |

## Sản phẩm bàn giao và bằng chứng

Nộp một thư mục hoặc liên kết artifact gồm:

1. `pilot-charter.md`: giả thuyết, phạm vi, nhóm tham gia, baseline, guardrail và tiêu chí thành công.
2. `metrics-dictionary.md` cùng bảng dữ liệu đã ẩn thông tin nhạy cảm: định nghĩa chỉ số, nguồn, số mẫu, thời gian và kết quả baseline/pilot.
3. `pilot-value-analysis.md`: cải thiện thời gian, điểm phần trăm, giờ công tiết kiệm, chi phí thiết lập/bảo trì và ba kịch bản.
4. `security-evidence/`: kết quả S01–S08, ảnh chụp hoặc log đã làm sạch, danh tính thử nghiệm và trạng thái kiểm tra.
5. `pilot-risk-register.md`: phát hiện, mức độ, owner, biện pháp và hạn xử lý.
6. `maintainability-review.md`: điểm số và bằng chứng về ownership, nâng cấp, rollback, vận hành, hỗ trợ và chi phí.
7. `pilot-scorecard.md` và `pilot-decision.md`: điểm tổng, cổng an toàn, quyết định và hành động tiếp theo.
8. `cleanup-evidence.md`: tài nguyên giữ lại/xóa, owner xác nhận, quyền đã thu hồi và các ngoại lệ còn mở.

Mọi bảng hoặc ảnh chụp phải nêu nguồn và thời điểm. Ẩn token, secret, địa chỉ nội bộ nhạy cảm, thông tin định danh cá nhân và dữ liệu không được phép chia sẻ. Nếu dùng số liệu minh họa trong bài, ghi rõ `SAMPLE DATA` để không bị hiểu là kết quả pilot thật.

## Xử lý vấn đề thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Pilot có thời gian tạo môi trường rất thấp nhưng developer vẫn không hài lòng | Golden path chưa bao phủ bước cấu hình hoặc deploy sau khi môi trường sẵn sàng | Theo dõi toàn bộ hành trình đến deploy đầu tiên; phỏng vấn người dùng về bước còn thủ công |
| Baseline và pilot cho kết quả chênh lệch bất thường | Khác định nghĩa timestamp, nhóm dịch vụ hoặc cách đếm retry | Chuẩn hóa định nghĩa, chọn cohort tương đương và tính lại; ghi rõ dữ liệu không thể so sánh |
| Tỷ lệ self-service cao nhưng ticket hỗ trợ không giảm | Ticket bị chuyển sang kênh chat hoặc người dùng tự xử lý lỗi mất nhiều thời gian | Thu thập cả ticket, chat hỗ trợ, thời gian developer và số lần thử lại |
| Không ghi nhận sự cố bảo mật | Chưa chạy kiểm tra âm tính hoặc mẫu pilot quá nhỏ | Chạy test quyền, secret, policy và cô lập; ghi rõ phạm vi chưa được kiểm chứng |
| Điểm duy trì thấp dù pilot hoạt động tốt | Phụ thuộc một chuyên gia, nâng cấp thủ công hoặc thiếu runbook | Lập kế hoạch giảm phụ thuộc cá nhân, tự động hóa nâng cấp và diễn tập rollback |
| Lợi ích ròng âm trong thời gian ngắn | Chi phí setup lớn, số yêu cầu ít hoặc bảo trì ban đầu cao | Phân biệt chi phí một lần với chi phí lặp lại; kéo dài đo lường nếu giả thuyết adoption hợp lý |
| Scorecard cao nhưng còn rủi ro nghiêm trọng | Điểm trung bình che khuất lỗi an toàn | Áp dụng cổng an toàn độc lập; không để điểm giá trị bù trừ phát hiện Critical |
| Không đủ dữ liệu để kết luận | Số mẫu nhỏ, log thiếu hoặc owner chưa thống nhất | Chuyển quyết định sang kéo dài pilot; chỉ rõ dữ liệu cần thu thập và ngày đánh giá lại |

## Câu hỏi phản tư

1. Chỉ số nào mô tả giá trị thực sự cho developer và chỉ số nào chỉ phản ánh hoạt động của nền tảng?
2. Nếu thời gian từ yêu cầu đến môi trường sẵn sàng giảm 90% nhưng công sức bảo trì tăng gấp đôi, bạn sẽ quyết định như thế nào?
3. Vì sao không thể dùng việc “chưa xảy ra sự cố” làm bằng chứng duy nhất cho an toàn? Bạn cần những test âm tính nào?
4. Những khác biệt nào giữa baseline và pilot có thể làm kết quả so sánh sai lệch?
5. Nếu adoption tăng từ 10 lên 50 dịch vụ, khoản công sức nào tăng tuyến tính, khoản nào có thể tăng theo cấp số nhân?
6. Điều kiện nào cần đạt trước khi mở rộng pilot sang một nhóm có yêu cầu bảo mật hoặc độ tin cậy cao hơn?
7. Ai có quyền chấp nhận rủi ro còn mở, và quyết định đó cần được xem xét lại khi nào?

## Tiêu chí hoàn thành

Bài thực hành hoàn tất khi nhóm có charter và baseline rõ ràng, bộ chỉ số có nguồn và định nghĩa, phân tích giá trị tách biệt thời gian chờ với giờ công, bằng chứng kiểm tra an toàn, risk register có owner, đánh giá công sức duy trì và decision memo có thể kiểm tra. Quyết định cuối cùng phải áp dụng cổng an toàn độc lập, nêu rõ giới hạn của dữ liệu và xác định người chịu trách nhiệm cho bước tiếp theo. Nếu chưa đủ bằng chứng, kết luận phù hợp là kéo dài pilot với kế hoạch đo cụ thể.
