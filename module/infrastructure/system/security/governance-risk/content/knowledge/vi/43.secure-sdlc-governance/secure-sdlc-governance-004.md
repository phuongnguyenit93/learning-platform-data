# Code review policy — Chính sách rà soát mã nguồn

Mã nguồn là nơi nhiều quyết định về bảo mật, quyền riêng tư, độ tin cậy và khả năng bảo trì được thể hiện trực tiếp. Một thay đổi nhỏ có thể mở rộng quyền truy cập, làm lộ thông tin xác thực, bỏ qua bước xác thực đầu vào hoặc thay đổi cách hệ thống xử lý dữ liệu. Nếu lỗi được đưa vào nhánh phát hành và triển khai, chi phí khắc phục thường cao hơn và phạm vi ảnh hưởng có thể lớn hơn.

**Code review** là hoạt động một hoặc nhiều người có năng lực xem xét thay đổi mã nguồn trước khi tích hợp vào nhánh hoặc phiên bản được kiểm soát. Mục đích là đánh giá tính đúng đắn, an toàn, dễ hiểu, phù hợp kiến trúc và khả năng kiểm thử của thay đổi; phát hiện lỗi và rủi ro; chia sẻ kiến thức; đồng thời tạo bằng chứng về quá trình phê duyệt.

**Code review policy** quy định khi nào phải rà soát, ai có thể thực hiện và phê duyệt, nội dung cần kiểm tra, cách xử lý phát hiện, điều kiện được tích hợp và bằng chứng phải lưu. Trong Secure SDLC governance, chính sách này kết nối yêu cầu bảo mật với hoạt động phát triển hằng ngày, giúp tổ chức áp dụng kiểm soát nhất quán theo mức độ rủi ro của thay đổi.

Chính sách tốt không biến code review thành thao tác bấm nút phê duyệt. Người rà soát cần hiểu mục đích và bối cảnh của thay đổi, kiểm tra phần mã có ý nghĩa, đánh giá tác động và yêu cầu xử lý các vấn đề trọng yếu trước khi tích hợp. Công cụ tự động có thể phát hiện một số lỗi, nhưng không thay thế việc xem xét logic nghiệp vụ, luồng dữ liệu, ranh giới tin cậy và tác động của thay đổi.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của code review trong Secure SDLC và governance.
- Xác định phạm vi, đối tượng và thời điểm bắt buộc rà soát mã nguồn.
- Phân định trách nhiệm của tác giả, reviewer, approver, chủ sở hữu mã và nhóm bảo mật.
- Thiết kế quy trình review dựa trên rủi ro, quy mô và mức độ nhạy cảm của thay đổi.
- Áp dụng tiêu chí rà soát chất lượng, bảo mật, quyền riêng tư và khả năng vận hành.
- Phân loại phát hiện, yêu cầu khắc phục và quản lý ngoại lệ.
- Tích hợp review với pull request, CI/CD, kiểm tra tự động và bảo vệ nhánh.
- Xác định bằng chứng, chỉ số và cơ chế cải tiến chính sách.

## 1. Code review policy là gì?

Code review policy là tập hợp quy tắc quản trị xác định cách tổ chức kiểm tra và phê duyệt thay đổi mã nguồn. Chính sách có thể được áp dụng cho ứng dụng, dịch vụ, thư viện, script, cấu hình hạ tầng dưới dạng mã, pipeline, mã kiểm thử và các thành phần phần mềm khác thuộc phạm vi tổ chức quản lý.

Chính sách cần làm rõ bốn câu hỏi:

1. **Cái gì phải được review?** Xác định repository, loại thay đổi, nhánh, hệ thống và mức rủi ro.
2. **Ai review và phê duyệt?** Xác định năng lực, số lượng người review, tính độc lập và thẩm quyền.
3. **Review những gì?** Xác định tiêu chí kỹ thuật, bảo mật, quyền riêng tư, kiến trúc, kiểm thử và vận hành.
4. **Khi nào được tích hợp?** Xác định điều kiện hoàn tất, phát hiện chưa xử lý, ngoại lệ và bằng chứng.

### Mục tiêu của code review

- Phát hiện lỗi logic, lỗi bảo mật và sai lệch so với yêu cầu.
- Kiểm tra thay đổi có tuân thủ kiến trúc, tiêu chuẩn và quy ước mã nguồn không.
- Giảm nguy cơ đưa bí mật, dữ liệu nhạy cảm hoặc cấu hình không an toàn vào repository.
- Bảo đảm thay đổi có kiểm thử phù hợp và có thể vận hành.
- Tạo sự hiểu biết chung về mã nguồn và giảm phụ thuộc vào một cá nhân.
- Ghi lại quyết định, nhận xét, phê duyệt và cách xử lý vấn đề.
- Hỗ trợ truy vết khi xảy ra lỗi, sự cố hoặc cần kiểm toán.

### Code review không thay thế các kiểm soát khác

Code review không tự chứng minh ứng dụng an toàn. Nó cần kết hợp với threat modeling, kiểm thử đơn vị, kiểm thử tích hợp, kiểm thử bảo mật, phân tích mã tĩnh, quét thành phần phụ thuộc, quản lý bí mật, kiểm soát build và kiểm thử trước phát hành. Mỗi hoạt động phát hiện một nhóm vấn đề khác nhau.

Một reviewer có thể bỏ sót lỗi do giới hạn thời gian hoặc thiếu ngữ cảnh. Công cụ phân tích có thể bỏ sót lỗi logic hoặc cảnh báo sai. Vì vậy, chính sách cần xác định các lớp kiểm soát bổ trợ và cách xử lý khi một lớp kiểm soát không khả dụng.

## 2. Phạm vi áp dụng

Phạm vi phải được xác định theo tài sản và quy trình phát triển mà tổ chức chịu trách nhiệm.

### Đối tượng thuộc phạm vi

- Mã nguồn ứng dụng web, mobile, desktop và backend.
- API, service, job nền, function và integration.
- Thư viện dùng chung, SDK và component nội bộ.
- Script triển khai, vận hành, migration và quản trị dữ liệu.
- Infrastructure as Code, container build file và cấu hình nền tảng.
- Pipeline CI/CD, workflow tự động và cấu hình build.
- Mã kiểm thử có khả năng truy cập dữ liệu hoặc môi trường thật.
- Thay đổi quyền, xác thực, mã hóa, logging và xử lý dữ liệu.
- Mã do nhà cung cấp hoặc đối tác phát triển theo hợp đồng.

### Đối tượng có thể cần quy trình riêng

Một số thành phần được sinh tự động, mã vendor không chỉnh sửa hoặc thay đổi cấu hình qua giao diện có thể cần kiểm soát tương đương nhưng không dùng quy trình pull request thông thường. Chính sách cần chỉ rõ cách xác minh, lưu bằng chứng và phê duyệt cho các trường hợp này.

### Phạm vi repository

Tổ chức nên duy trì danh mục repository có chủ sở hữu, phân loại mức độ quan trọng, loại dữ liệu, môi trường triển khai và yêu cầu review. Repository mới cần được đưa vào quản lý trước khi chứa mã hoặc bí mật thuộc phạm vi tổ chức.

### Mã nguồn bên ngoài

Với mã nguồn mở, mã vendor hoặc mã được sinh bởi công cụ, tổ chức cần xác định trách nhiệm kiểm tra, giấy phép, nguồn gốc, tính toàn vẹn và rủi ro chuỗi cung ứng. Việc mã được cung cấp từ bên ngoài không loại bỏ nhu cầu đánh giá trước khi sử dụng.

## 3. Nguyên tắc quản trị

Chính sách nên dựa trên các nguyên tắc sau:

### Rà soát trước khi tích hợp

Thay đổi phải được review và đáp ứng điều kiện bắt buộc trước khi hợp nhất vào nhánh được bảo vệ. Việc review sau khi triển khai chỉ là hoạt động phát hiện bổ sung, không thay thế kiểm soát trước tích hợp.

### Phân tách vai trò phù hợp

Tác giả không tự phê duyệt thay đổi của chính mình khi chính sách yêu cầu review độc lập. Với thay đổi trọng yếu, người phê duyệt cần có chuyên môn và thẩm quyền phù hợp.

### Tương xứng với rủi ro

Thay đổi ảnh hưởng đến xác thực, phân quyền, dữ liệu nhạy cảm, mật mã, ranh giới tin cậy hoặc hạ tầng sản xuất cần mức rà soát cao hơn thay đổi tài liệu hoặc giao diện ít rủi ro.

### Tập trung vào thay đổi và bối cảnh

Reviewer cần hiểu yêu cầu, vấn đề cần giải quyết, tác động đến hệ thống và các giả định. Chỉ đọc diff mà không hiểu bối cảnh có thể bỏ qua lỗi thiết kế hoặc tác động ngoài phạm vi dòng mã.

### Nhận xét cụ thể và có thể hành động

Nhận xét nên chỉ ra vị trí, vấn đề, lý do và cách xác minh. Tránh nhận xét cảm tính hoặc không liên quan đến tiêu chí review.

### Có thể truy vết

Yêu cầu, thay đổi, reviewer, phê duyệt, kiểm thử, phát hiện và kết quả xử lý cần liên kết với nhau trong công cụ được quản lý.

### Cải tiến liên tục

Tổ chức cần phân tích lỗi lọt qua review, phát hiện lặp lại, thời gian review và phản hồi của nhóm phát triển để cải thiện tiêu chí và hướng dẫn.

## 4. Phân loại thay đổi theo mức độ rủi ro

Không phải mọi thay đổi đều cần cùng số lượng reviewer hoặc cùng chiều sâu. Phân loại rủi ro giúp sử dụng thời gian review hiệu quả và tập trung vào phần có thể gây hậu quả lớn.

### Yếu tố phân loại

- Mức độ quan trọng của ứng dụng hoặc dịch vụ.
- Loại dữ liệu được xử lý và độ nhạy cảm.
- Thay đổi có ảnh hưởng xác thực, phân quyền hoặc quản lý phiên không.
- Có thay đổi ranh giới tin cậy, API công khai hoặc luồng dữ liệu không.
- Có thay đổi mật mã, khóa, secret hoặc cơ chế bảo vệ không.
- Có thay đổi truy vấn dữ liệu, migration hoặc quyền database không.
- Có thay đổi hạ tầng, cloud, network, container hoặc pipeline không.
- Mức độ phức tạp, phạm vi diff và khả năng đảo ngược.
- Khả năng ảnh hưởng đến nhiều dịch vụ hoặc khách hàng.
- Mức độ tự động hóa và độ tin cậy của kiểm thử hiện có.

### Ma trận mức độ minh họa

| Mức | Ví dụ | Yêu cầu review tham khảo |
|---|---|---|
| Thấp | Sửa tài liệu, đổi nội dung hiển thị tĩnh, refactor không đổi hành vi đã được chứng minh | Một reviewer phù hợp hoặc cơ chế kiểm tra theo quy định repository |
| Trung bình | Thay đổi logic nghiệp vụ thông thường, API nội bộ hoặc truy vấn không nhạy cảm | Ít nhất một reviewer độc lập và kiểm thử liên quan |
| Cao | Thay đổi xác thực, phân quyền, dữ liệu cá nhân, API công khai, xử lý thanh toán hoặc tích hợp bên thứ ba | Reviewer có chuyên môn phù hợp; kiểm tra bảo mật và kiểm thử tăng cường |
| Rất cao | Thay đổi mật mã, trust boundary, quản trị đặc quyền, pipeline phát hành, hạ tầng sản xuất hoặc cơ chế bảo vệ diện rộng | Nhiều reviewer hoặc phê duyệt chuyên môn theo quy định; kiểm thử và bằng chứng bổ sung |

Các mức và số lượng reviewer phải được tổ chức phê duyệt. Không nên coi bảng minh họa là yêu cầu pháp lý hoặc ngưỡng dùng chung cho mọi dự án.

### Trường hợp bắt buộc nâng mức review

Một thay đổi nhỏ về số dòng vẫn có thể có rủi ro cao nếu sửa quyền truy cập, kiểm tra chữ ký, xử lý token hoặc xác thực đầu vào. Quy mô diff không phải yếu tố duy nhất để xác định mức review.

### Thay đổi khẩn cấp

Nếu cần sửa lỗi khẩn cấp, tổ chức có thể áp dụng quy trình khẩn cấp đã phê duyệt với kiểm soát bù đắp, ghi nhận lý do và review hồi cứu trong thời hạn xác định. Không được biến quy trình khẩn cấp thành cách bỏ qua review thường xuyên.

## 5. Vai trò và trách nhiệm

Phân định vai trò giúp tránh trường hợp không ai chịu trách nhiệm hoặc tác giả tự xác nhận toàn bộ thay đổi.

| Vai trò | Trách nhiệm |
|---|---|
| Author/tác giả | Mô tả thay đổi, liên kết yêu cầu, tự kiểm tra, viết test và phản hồi nhận xét |
| Reviewer | Đánh giá chất lượng, bảo mật, tính đúng đắn và mức độ đáp ứng tiêu chí |
| Approver | Xác nhận thay đổi đáp ứng điều kiện tích hợp theo thẩm quyền |
| Code owner | Chịu trách nhiệm về chất lượng và phạm vi mã nguồn hoặc thành phần được giao |
| Tech lead/architect | Xem xét tác động kiến trúc, thiết kế và phụ thuộc liên hệ |
| Security champion/AppSec | Hỗ trợ đánh giá rủi ro, threat model và vấn đề bảo mật chuyên sâu |
| QA/test engineer | Đánh giá chiến lược kiểm thử, độ bao phủ và kết quả kiểm thử |
| DevOps/platform | Đánh giá pipeline, cấu hình triển khai, hạ tầng và khả năng vận hành |
| Product/business owner | Làm rõ mục tiêu, hành vi mong đợi và tác động nghiệp vụ |
| Repository administrator | Cấu hình quyền, branch protection, quy tắc phê duyệt và lưu vết |

### Tác giả

Tác giả cần cung cấp mô tả ngắn gọn, mục đích, phạm vi, rủi ro đã xem xét, cách kiểm thử và hướng dẫn reviewer tập trung vào phần quan trọng. Tác giả chịu trách nhiệm sửa lỗi và cập nhật test sau khi nhận nhận xét.

### Reviewer

Reviewer cần có hiểu biết phù hợp với loại thay đổi, xem xét độc lập và chỉ phê duyệt khi có đủ thông tin. Reviewer cần khai báo xung đột lợi ích hoặc giới hạn chuyên môn nếu không thể đánh giá đầy đủ.

### Code owner

Code owner chịu trách nhiệm về tiêu chuẩn và chất lượng của vùng mã. Với vùng nhạy cảm, có thể yêu cầu code owner bắt buộc phê duyệt hoặc yêu cầu nhóm bảo mật tham gia.

### Approver

Approver chịu trách nhiệm quyết định tích hợp theo chính sách. Phê duyệt không đồng nghĩa reviewer đã kiểm tra mọi dòng hoặc bảo đảm tuyệt đối không còn lỗi; quyết định cần dựa trên phạm vi và bằng chứng đã có.

### Phân tách nhiệm vụ

Với thay đổi trọng yếu, tác giả không nên là người duy nhất review và merge. Quyền bỏ qua branch protection hoặc sửa quy tắc review cần được giới hạn, ghi nhật ký và rà soát.

## 6. Điều kiện để một thay đổi được gửi review

Một pull request (PR) hoặc merge request (MR) cần có đủ thông tin để reviewer hiểu và kiểm tra.

### Nội dung bắt buộc

- Tiêu đề phản ánh thay đổi.
- Mô tả vấn đề và mục tiêu.
- Liên kết ticket, yêu cầu hoặc quyết định thiết kế.
- Phạm vi file, thành phần và dịch vụ bị ảnh hưởng.
- Tóm tắt thay đổi hành vi.
- Phân loại rủi ro hoặc nhãn nhạy cảm nếu áp dụng.
- Kết quả kiểm thử và cách tái hiện.
- Tác động đến dữ liệu, quyền truy cập và giao diện tích hợp.
- Thay đổi cấu hình, migration, feature flag hoặc secret.
- Ảnh chụp hoặc ví dụ đầu ra khi cần.
- Kế hoạch rollback hoặc giảm thiểu nếu thay đổi có rủi ro.
- Người có thể trả lời câu hỏi về thiết kế.

### Kích thước thay đổi

PR nhỏ, có phạm vi rõ thường dễ review hơn. Thay đổi lớn nên được chia thành các bước hợp lý hoặc có tài liệu thiết kế trước. Không nên chia nhỏ theo cách che giấu phụ thuộc hoặc làm mất bối cảnh giữa các phần.

### Tách refactor khỏi thay đổi hành vi

Khi có thể, tách refactor thuần túy khỏi thay đổi logic để reviewer nhận biết nơi hành vi thay đổi. Nếu cần kết hợp, mô tả rõ phần nào là refactor và phần nào làm thay đổi hành vi.

### Không gửi bí mật vào PR

Không đưa mật khẩu, token, private key, dữ liệu khách hàng thật hoặc thông tin nhạy cảm vào mô tả, comment, ảnh chụp hay test fixture. Nếu phát hiện secret đã được commit, cần xử lý như một sự kiện lộ bí mật: thu hồi/thay thế, đánh giá phạm vi và bảo toàn bằng chứng phù hợp.

## 7. Quy trình code review chuẩn

Một quy trình có thể triển khai theo các bước sau:

1. **Chuẩn bị:** tác giả hoàn thành thay đổi, tự kiểm tra và chạy test phù hợp.
2. **Tạo PR/MR:** cung cấp mô tả, yêu cầu liên quan, phạm vi và mức rủi ro.
3. **Kiểm tra tự động:** CI chạy build, test, lint, phân tích mã và các kiểm tra bắt buộc.
4. **Phân công reviewer:** chọn người có chuyên môn và đủ độc lập.
5. **Hiểu bối cảnh:** reviewer đọc yêu cầu, thiết kế, luồng dữ liệu và phạm vi thay đổi.
6. **Kiểm tra diff:** xem xét logic, bảo mật, quyền riêng tư, kiến trúc và khả năng vận hành.
7. **Ghi nhận phát hiện:** phân loại nhận xét, nêu căn cứ và yêu cầu xử lý.
8. **Tác giả phản hồi:** sửa mã, bổ sung test hoặc giải thích bằng chứng.
9. **Review lại:** reviewer kiểm tra phần sửa và các tác động liên quan.
10. **Phê duyệt:** người có thẩm quyền xác nhận các điều kiện bắt buộc đã đạt.
11. **Tích hợp:** hệ thống chỉ cho phép merge khi quy tắc bảo vệ nhánh được đáp ứng.
12. **Lưu bằng chứng:** giữ lịch sử review, kết quả kiểm tra, phê duyệt và liên kết commit.

### Luồng review

Yêu cầu thay đổi → tác giả chuẩn bị PR → kiểm tra tự động → phân công reviewer → đánh giá và nhận xét → sửa và kiểm tra lại → phê duyệt → merge vào nhánh được bảo vệ → lưu dấu vết.

Nếu phát hiện vấn đề nghiêm trọng, quy trình phải dừng trước bước phê duyệt. Không nên merge trước rồi hứa sửa sau đối với lỗi bảo mật hoặc điều kiện bắt buộc chưa đạt.

## 8. Tiêu chí rà soát chất lượng mã nguồn

Reviewer cần đánh giá tính đúng đắn và khả năng duy trì của thay đổi.

### Tính đúng đắn

- Logic có đáp ứng yêu cầu và xử lý đúng các trường hợp biên không?
- Có lỗi điều kiện, vòng lặp, trạng thái hoặc xử lý bất đồng bộ không?
- Có xử lý đúng lỗi và timeout không?
- Có thể gây race condition, deadlock hoặc mất dữ liệu không?
- Hành vi có nhất quán với các thành phần liên quan không?

### Khả năng đọc và bảo trì

- Tên biến, hàm và module có phản ánh trách nhiệm không?
- Hàm có quá dài hoặc có nhiều trách nhiệm không?
- Logic có lặp lại hoặc tạo phụ thuộc không cần thiết không?
- Comment có giải thích lý do và giới hạn thay vì lặp lại mã không?
- Có xử lý cấu hình theo cách nhất quán không?
- Thay đổi có làm tăng độ phức tạp không cần thiết không?

### Kiến trúc và thiết kế

- Có tuân thủ ranh giới module và nguyên tắc phân lớp không?
- Có tạo phụ thuộc vòng hoặc coupling quá chặt không?
- Có thay đổi API, schema hoặc giao diện tương thích không?
- Có ảnh hưởng khả năng mở rộng và hiệu năng không?
- Có làm thay đổi trust boundary hoặc luồng dữ liệu không?

### Xử lý lỗi và khả năng phục hồi

- Lỗi có được xử lý an toàn và nhất quán không?
- Có retry không giới hạn hoặc retry gây tác động lặp không?
- Có timeout và circuit breaker phù hợp không?
- Có xử lý rollback hoặc trạng thái một phần không?
- Có tránh lộ dữ liệu nhạy cảm trong thông báo lỗi không?

### Kiểm thử

- Test có phản ánh yêu cầu và các trường hợp biên không?
- Có kiểm thử lỗi, quyền bị từ chối và dữ liệu không hợp lệ không?
- Test có ổn định, độc lập và có thể chạy lại không?
- Có kiểm thử hồi quy cho hành vi hiện tại không?
- Có test cho migration, rollback và tương thích không?

## 9. Tiêu chí rà soát bảo mật

Reviewer cần xem xét cách thay đổi tương tác với dữ liệu, người dùng, hệ thống và các ranh giới tin cậy.

### Xác thực và quản lý phiên

- Danh tính người dùng hoặc service có được xác minh đúng không?
- Có chấp nhận token hết hạn, chữ ký không hợp lệ hoặc issuer không tin cậy không?
- Có kiểm tra audience, scope, issuer và thời hạn khi phù hợp không?
- Session có được tạo, gia hạn và kết thúc an toàn không?
- Có vô tình ghi token hoặc thông tin xác thực vào log không?

### Phân quyền

- Kiểm tra quyền được thực hiện ở phía tin cậy hay chỉ ở giao diện?
- Có kiểm tra quyền trên từng đối tượng và hành động không?
- Có nguy cơ IDOR/BOLA hoặc truy cập chéo tenant không?
- Quyền mặc định có bị mở rộng không?
- Tài khoản dịch vụ có quyền vượt nhu cầu không?
- Quyền quản trị và thao tác nhạy cảm có được kiểm soát không?

### Kiểm tra đầu vào và xử lý đầu ra

- Dữ liệu đầu vào có được xác thực theo kiểu, độ dài, phạm vi và định dạng không?
- Có nguy cơ injection, command execution hoặc template injection không?
- Có encode đầu ra đúng ngữ cảnh để giảm XSS không?
- Có kiểm tra đường dẫn và tên file để tránh path traversal không?
- Có giới hạn kích thước, số lượng và tốc độ yêu cầu không?
- Có xử lý dữ liệu không tin cậy từ hệ thống bên ngoài không?

### Truy cập dữ liệu và truy vấn

- Truy vấn có tham số hóa và giới hạn quyền không?
- Có kiểm tra tenant, chủ sở hữu và phạm vi bản ghi không?
- Có tránh trả về trường nhạy cảm không cần thiết không?
- Có xử lý transaction và tính toàn vẹn dữ liệu không?
- Migration có bảo vệ dữ liệu hiện hữu và có phương án khôi phục không?

### Mật mã và bí mật

- Có dùng thư viện và thuật toán được tổ chức chấp thuận không?
- Có tự triển khai thuật toán mật mã không cần thiết không?
- Khóa có được lưu trong hệ thống quản lý bí mật phù hợp không?
- Có hard-code secret, key, password hoặc token không?
- Có dùng random an toàn cho token hoặc nonce không?
- Có xử lý vòng đời khóa, rotation và quyền truy cập không?

### Logging và giám sát

- Sự kiện bảo mật quan trọng có được ghi nhận không?
- Log có tránh chứa mật khẩu, token, dữ liệu cá nhân hoặc bí mật không?
- Dữ liệu log có được làm sạch để tránh log injection không?
- Có correlation ID hoặc thông tin cần thiết để điều tra không?
- Log có thể bị người dùng thường sửa hoặc xóa không?

### Giao tiếp và API

- TLS và xác minh chứng thư có được cấu hình phù hợp không?
- API có xác thực, phân quyền, schema validation và rate limiting không?
- Có kiểm tra nguồn gốc webhook và tính toàn vẹn thông điệp không?
- Có chống replay hoặc duplicate request khi cần không?
- Có giới hạn dữ liệu trả về và thông tin lỗi không?

### Phụ thuộc và chuỗi cung ứng phần mềm

- Thư viện mới có nguồn gốc rõ và được phê duyệt không?
- Phiên bản có lỗ hổng đã biết hoặc hết hỗ trợ không?
- License có phù hợp không?
- Có khóa phiên bản và kiểm tra tính toàn vẹn artifact không?
- Thay đổi dependency có ảnh hưởng chuỗi phụ thuộc bắc cầu không?
- Có cập nhật SBOM hoặc hồ sơ thành phần khi quy trình yêu cầu không?

### Cấu hình và hạ tầng

- Cấu hình có mở public access hoặc quyền rộng ngoài dự kiến không?
- Secret có bị ghi vào image, repository hoặc state file không?
- Security group, firewall, storage policy và IAM có giới hạn phù hợp không?
- Container có chạy với quyền cần thiết tối thiểu không?
- Pipeline có thể bị sửa để bỏ qua kiểm tra hoặc lấy secret không?

### Quyền riêng tư

- Thay đổi có thu thập thêm dữ liệu cá nhân không?
- Mục đích, thời gian lưu và bên nhận có thay đổi không?
- Có lộ dữ liệu qua log, telemetry, analytics hoặc test fixture không?
- Có ảnh hưởng quyền truy cập, sửa, xóa hoặc lựa chọn của cá nhân không?
- Có cần cập nhật đánh giá tác động quyền riêng tư không?

## 10. Tiêu chí theo loại thay đổi

Checklist chung cần được bổ sung theo bối cảnh của thành phần.

| Loại thay đổi | Điểm cần tập trung |
|---|---|
| Xác thực/đăng nhập | Chống brute force, MFA, quản lý session, token, reset credential và thông báo lỗi |
| Phân quyền | Kiểm tra quyền phía server, object-level authorization, tenant isolation và quyền đặc biệt |
| API | Xác thực, phân quyền, validation, rate limit, CORS, schema và xử lý lỗi |
| Database/migration | Quyền truy vấn, transaction, bảo toàn dữ liệu, rollback và phân loại dữ liệu |
| Upload/download | Kiểu file, dung lượng, lưu trữ, tên file, quét nội dung và quyền tải |
| Mật mã | Thuật toán, thư viện, quản lý khóa, nonce, rotation và xử lý lỗi |
| Logging/telemetry | Tránh dữ liệu nhạy cảm, bảo vệ log, retention và khả năng điều tra |
| Infrastructure as Code | IAM, network exposure, encryption, public endpoint, secret và drift |
| CI/CD | Quyền runner, secret, artifact integrity, approval gate và bảo vệ nhánh |
| Container/Kubernetes | User privilege, image source, capabilities, secret, network policy và runtime |
| Tích hợp bên thứ ba | Xác minh chữ ký, timeout, retry, dữ liệu chia sẻ, quyền và xử lý lỗi |
| AI/ML | Nguồn dữ liệu, quyền sử dụng, rò rỉ dữ liệu, logging prompt, model artifact và giám sát đầu ra |

## 11. Phân loại nhận xét và phát hiện

Không phải mọi nhận xét đều có cùng mức độ. Phân loại rõ giúp tác giả biết vấn đề nào phải xử lý trước khi merge.

### Mức độ tham khảo

| Mức | Ý nghĩa | Cách xử lý |
|---|---|---|
| Blocker/Critical | Lỗi có thể gây xâm phạm nghiêm trọng, vượt quyền, lộ dữ liệu hoặc làm mất kiểm soát trọng yếu | Không phê duyệt; khắc phục và review lại |
| High | Lỗi bảo mật hoặc đúng đắn có tác động đáng kể trong điều kiện thực tế | Phải khắc phục trước merge trừ khi có quy trình ngoại lệ hợp lệ và được cấp đúng thẩm quyền |
| Medium | Vấn đề có thể tạo rủi ro hoặc lỗi trong một số điều kiện | Xử lý trước merge hoặc ghi thành hành động có chủ sở hữu theo chính sách |
| Low | Cải thiện chất lượng, khả năng đọc hoặc độ bền vững | Có thể xử lý trong thay đổi hiện tại hoặc backlog |
| Informational | Câu hỏi, gợi ý hoặc thông tin không chặn tích hợp | Thảo luận và ghi nhận khi hữu ích |

### Phân biệt lỗi và sở thích cá nhân

Nhận xét nên gắn với yêu cầu, tiêu chuẩn, khả năng bảo trì hoặc rủi ro. Không nên chặn thay đổi chỉ vì reviewer thích cách viết khác nếu cách hiện tại đáp ứng chuẩn và không tạo vấn đề thực tế.

### Khi reviewer không chắc chắn

Reviewer có thể yêu cầu thêm test, tài liệu, chuyên gia hoặc kiểm tra bổ sung. Nếu không đủ chuyên môn để kết luận về mật mã, quyền riêng tư hoặc kiến trúc trọng yếu, cần chuyển đến người có năng lực phù hợp thay vì phê duyệt dựa trên giả định.

## 12. Phản hồi và xử lý nhận xét

Review là quá trình trao đổi kỹ thuật. Cần có cách phản hồi rõ ràng và tôn trọng.

### Nhận xét tốt

Một nhận xét tốt:

- Chỉ ra vị trí hoặc hành vi cụ thể.
- Nêu lý do và tác động.
- Liên hệ với tiêu chí hoặc rủi ro.
- Đề xuất hướng sửa hoặc cách xác minh khi phù hợp.
- Phân biệt yêu cầu bắt buộc với gợi ý.

### Tác giả phản hồi

Tác giả cần trả lời từng nhận xét, sửa mã hoặc giải thích căn cứ. Khi sửa, nên cập nhật test và mô tả những thay đổi liên quan. Không nên chỉ resolve comment mà không có hành động hoặc giải thích.

### Reviewer xác minh lại

Reviewer kiểm tra commit mới, đánh giá tác động phụ và xác nhận vấn đề đã được giải quyết. Nếu sửa đổi làm thay đổi phạm vi đáng kể, cần review lại các phần liên quan.

### Bất đồng kỹ thuật

Nếu không thống nhất, hai bên nên đối chiếu yêu cầu, bằng chứng, tiêu chuẩn và rủi ro. Có thể nhờ tech lead, code owner hoặc security champion phân xử. Bất đồng trọng yếu cần được ghi nhận cùng quyết định và người chịu trách nhiệm.

## 13. Điều kiện phê duyệt và tích hợp

Một thay đổi chỉ được merge khi đáp ứng các điều kiện bắt buộc.

### Điều kiện tối thiểu

- Có mô tả và liên kết yêu cầu.
- Có reviewer đủ năng lực và độc lập theo mức rủi ro.
- Đạt số lượng phê duyệt theo quy định repository.
- Code owner đã phê duyệt nếu vùng mã yêu cầu.
- Các kiểm tra CI bắt buộc đã đạt.
- Không còn phát hiện Blocker/Critical chưa xử lý.
- Các phát hiện High được xử lý hoặc có ngoại lệ được phê duyệt đúng thẩm quyền.
- Test phù hợp đã chạy và kết quả có thể truy vết.
- Không có secret hoặc dữ liệu nhạy cảm bị đưa vào thay đổi.
- Tài liệu, migration và cấu hình liên quan được cập nhật.

### Bảo vệ nhánh

Repository cần cấu hình branch protection hoặc cơ chế tương đương để:

- Yêu cầu PR/MR thay vì push trực tiếp vào nhánh bảo vệ.
- Yêu cầu số lượng phê duyệt tối thiểu.
- Yêu cầu code owner khi áp dụng.
- Yêu cầu CI status checks thành công.
- Hủy hiệu lực phê duyệt khi có commit mới nếu rủi ro yêu cầu.
- Hạn chế quyền bypass.
- Ghi log hành động quản trị.

### Không tự phê duyệt

Tác giả không được tính là reviewer độc lập cho chính thay đổi của mình khi chính sách yêu cầu phê duyệt độc lập. Nếu công cụ cho phép self-approval, cần cấu hình chặn hoặc có kiểm soát bù đắp được phê duyệt.

### Merge queue và tích hợp liên tục

Với repository có nhiều thay đổi đồng thời, merge queue có thể giúp kiểm tra trạng thái tích hợp trên nền mã mới nhất. Tổ chức cần bảo đảm test và review áp dụng cho đúng commit được merge, tránh tình trạng phê duyệt một phiên bản nhưng tích hợp phiên bản khác.

## 14. Tích hợp với CI/CD và kiểm tra tự động

Tự động hóa giúp kiểm tra nhất quán và giảm công việc lặp lại.

### Kiểm tra có thể tự động hóa

- Build và unit test.
- Lint và format.
- Static Application Security Testing (SAST).
- Software Composition Analysis (SCA).
- Secret scanning.
- Infrastructure as Code scanning.
- Container image scanning.
- License policy check.
- Kiểm tra test coverage hoặc quality gate.
- Kiểm tra policy-as-code.

### Nguyên tắc xử lý kết quả tự động

Kết quả cần có ngưỡng, chủ sở hữu và quy trình xử lý false positive. Không nên tắt toàn bộ kiểm tra vì một số cảnh báo sai. Ngoại lệ cần có lý do, phạm vi, người phê duyệt và ngày hết hạn.

### Công cụ không thay thế reviewer

SAST có thể phát hiện mẫu code nguy hiểm nhưng khó hiểu đầy đủ mục đích nghiệp vụ. SCA có thể nhận diện dependency dễ bị tổn thương nhưng không tự quyết định liệu cách sử dụng có khai thác được lỗ hổng. Secret scanning có thể phát hiện chuỗi giống secret nhưng vẫn cần xác minh và xử lý. Reviewer cần xem kết quả công cụ cùng bối cảnh.

### Bảo vệ pipeline

Pipeline và workflow cũng là mã cần review. Cần kiểm tra quyền runner, nguồn action/plugin, cách truyền secret, quyền phát hành, bảo vệ artifact và khả năng một PR không tin cậy truy cập thông tin xác thực.

## 15. Review cho mã nhạy cảm và thay đổi trọng yếu

Một số vùng mã cần yêu cầu review tăng cường hoặc chuyên gia.

### Vùng nhạy cảm

- Xác thực, phân quyền và quản lý danh tính.
- Mật mã, quản lý khóa và chữ ký.
- Xử lý dữ liệu cá nhân hoặc dữ liệu nhạy cảm.
- Thanh toán, giao dịch và dữ liệu tài chính.
- API công khai và giao tiếp liên hệ thống.
- Multi-tenant isolation.
- Quản trị cloud, network, firewall và IAM.
- Pipeline phát hành và cơ chế ký artifact.
- Logging, audit trail và cơ chế phát hiện.
- Xử lý sự cố và chức năng khôi phục.

### Quy tắc code owner

Tổ chức có thể chỉ định code owner cho thư mục hoặc thành phần nhạy cảm. Thay đổi ở vùng này phải có phê duyệt của code owner hoặc nhóm chuyên môn được ủy quyền.

### Review chuyên sâu

Với thay đổi mật mã, trust boundary, quyền quản trị hoặc xử lý dữ liệu quy mô lớn, cần xem xét threat model, thiết kế, kiểm thử bảo mật và tác động vận hành. Nếu rủi ro vượt năng lực nhóm phát triển, cần tham vấn AppSec hoặc chuyên gia phù hợp.

### Kiểm soát thay đổi diện rộng

Thay đổi ảnh hưởng nhiều repository hoặc dịch vụ cần xác định thứ tự triển khai, tương thích, khả năng rollback và cách xác minh sau triển khai. Có thể yêu cầu một design review trước khi review từng PR.

## 16. Ngoại lệ và review khẩn cấp

Không phải lúc nào cũng có thể hoàn thành quy trình chuẩn, nhưng ngoại lệ phải được kiểm soát.

### Trường hợp có thể xem xét ngoại lệ

- Sửa lỗi sản xuất khẩn cấp để ngăn thiệt hại đang diễn ra.
- Khôi phục dịch vụ trọng yếu khi quy trình review đầy đủ không khả thi trong thời gian yêu cầu.
- Thay đổi giới hạn có rủi ro thấp trong môi trường bị cô lập.
- Công cụ review hoặc CI bị gián đoạn và cần phương án tạm thời.

### Điều kiện ngoại lệ

- Lý do và phạm vi rõ ràng.
- Rủi ro được đánh giá.
- Người phê duyệt có thẩm quyền.
- Kiểm soát bù đắp được xác định.
- Bằng chứng thay đổi và kiểm thử được lưu.
- Review hồi cứu có thời hạn.
- Ngoại lệ có ngày hết hạn và người theo dõi.

### Review hồi cứu

Sau khi xử lý khẩn cấp, cần review lại thay đổi, kiểm tra log, test, cấu hình và tác động. Nếu phát hiện vấn đề, lập hành động khắc phục và đánh giá liệu có cần rollback hoặc thông báo sự cố.

### Không dùng ngoại lệ để hợp thức hóa vi phạm

Ngoại lệ không được dùng để bỏ qua nghĩa vụ pháp lý, cam kết hợp đồng hoặc kiểm soát bắt buộc. Nếu điều kiện không cho phép ngoại lệ, cần dừng thay đổi hoặc trình cấp có thẩm quyền xử lý theo quy trình phù hợp.

## 17. Bằng chứng và hồ sơ review

Bằng chứng giúp chứng minh quy trình đã được thực hiện và hỗ trợ điều tra khi có lỗi hoặc sự cố.

### Hồ sơ cần lưu

- Mã PR/MR và repository.
- Commit hash và nhánh nguồn/đích.
- Ticket, yêu cầu và quyết định thiết kế liên quan.
- Tác giả và reviewer.
- Thời điểm review và phê duyệt.
- Nhận xét, phản hồi và trạng thái xử lý.
- Kết quả CI, test và công cụ bảo mật.
- Phê duyệt code owner hoặc chuyên gia.
- Ngoại lệ, lý do và người phê duyệt.
- Kết quả merge và phiên bản tích hợp.

### Chất lượng bằng chứng

Bằng chứng cần có nguồn gốc, thời điểm, tính đầy đủ và khả năng truy vết. Một ảnh chụp màn hình đơn lẻ có thể không đủ nếu không thể xác định commit, repository hoặc người phê duyệt. Ưu tiên dữ liệu được lưu trong hệ thống quản lý phiên bản và CI có kiểm soát quyền.

### Lưu giữ và bảo vệ

Thời gian lưu giữ cần phù hợp với chính sách hồ sơ, yêu cầu hợp đồng và nghĩa vụ áp dụng. Quyền sửa hoặc xóa lịch sử review cần được giới hạn. Với repository nhạy cảm, cần có audit log và cơ chế bảo vệ tính toàn vẹn.

### Liên kết với sự cố

Khi phát hiện lỗ hổng trong mã đã phát hành, tổ chức cần truy ngược PR, reviewer, kết quả kiểm tra, phiên bản triển khai và quyết định ngoại lệ. Mục đích là tìm nguyên nhân hệ thống và cải thiện kiểm soát, không chỉ quy trách nhiệm cá nhân.

## 18. Chỉ số đo lường hiệu quả

Chỉ số giúp tổ chức đánh giá code review có được thực hiện đúng, có phát hiện vấn đề và có hỗ trợ chất lượng phát triển hay không.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Tỷ lệ thay đổi thuộc phạm vi được review | Mức độ tuân thủ chính sách | Phải xác định đúng tổng thể thay đổi |
| Tỷ lệ PR có reviewer độc lập | Mức độ phân tách vai trò | Không chỉ đếm số lượt approve |
| Thời gian chờ review | Khả năng đáp ứng luồng phát triển | Không khuyến khích phê duyệt vội |
| Thời gian từ nhận xét đến xử lý | Tốc độ giải quyết vấn đề | Phân loại theo mức độ |
| Số phát hiện bảo mật theo mức độ | Tín hiệu về vấn đề được phát hiện | Số lượng cao có thể do phát hiện tốt hơn |
| Tỷ lệ phát hiện lặp lại | Hiệu quả cải tiến | Cần chuẩn hóa taxonomy |
| Tỷ lệ lỗi lọt sau review | Khả năng phát hiện trước tích hợp | Cần liên kết với incident/defect |
| Tỷ lệ CI/security gate đạt | Tình trạng kiểm tra tự động | Theo dõi false positive và bypass |
| Số ngoại lệ và ngoại lệ quá hạn | Mức độ phụ thuộc vào quy trình ngoại lệ | Cần theo dõi lý do và chủ sở hữu |
| Tỷ lệ review vùng nhạy cảm có chuyên gia | Mức độ bao phủ review tăng cường | Phải xác định vùng nhạy cảm |

Không nên dùng số lượng comment hoặc thời gian review làm thước đo duy nhất. Review nhanh nhưng bỏ sót lỗi không phải hiệu quả; nhiều comment về định dạng không đồng nghĩa chất lượng bảo mật cao. Cần kết hợp chỉ số quy trình với kết quả lỗi, sự cố và phản hồi của nhóm.

## 19. Ví dụ: review thay đổi phân quyền API

Một nhóm phát triển bổ sung endpoint cho phép quản lý tải báo cáo giao dịch. Endpoint nhận một report ID và trả về dữ liệu tương ứng. Báo cáo có thể chứa thông tin khách hàng và dữ liệu tài chính.

### Bối cảnh và rủi ro

Thay đổi liên quan dữ liệu nhạy cảm và API. Rủi ro chính là người dùng có thể thay report ID để tải báo cáo của người khác, hoặc chỉ kiểm tra quyền ở giao diện mà không kiểm tra phía server.

### Tác giả chuẩn bị

Tác giả liên kết yêu cầu, mô tả phạm vi, xác định vai trò được phép truy cập và cung cấp test cho trường hợp được phép, bị từ chối và truy cập chéo tenant.

### Reviewer kiểm tra

- Endpoint xác thực danh tính và kiểm tra scope phù hợp.
- Server xác minh người dùng có quyền với report ID cụ thể.
- Dữ liệu được giới hạn theo tenant và quyền nghiệp vụ.
- ID không được coi là bí mật hoặc cơ chế phân quyền.
- Lỗi không tiết lộ sự tồn tại của báo cáo thuộc người khác.
- Log ghi nhận truy cập nhạy cảm nhưng không chứa dữ liệu đầy đủ.
- Test bao gồm truy cập hợp lệ, không hợp lệ và thay đổi ID.

### Phát hiện và xử lý

Nếu reviewer phát hiện chỉ kiểm tra người dùng đã đăng nhập mà không kiểm tra quyền trên đối tượng, đây là phát hiện bảo mật nghiêm trọng. PR không được phê duyệt cho đến khi tác giả bổ sung kiểm tra quyền phía server và test hồi quy.

### Bằng chứng

Hồ sơ gồm PR, liên kết yêu cầu, review comment, commit sửa, test kết quả, phê duyệt và CI status.

## 20. Ví dụ: review thay đổi pipeline phát hành

Một nhóm sửa workflow CI/CD để tự động triển khai container lên môi trường sản xuất. Thay đổi này có thể ảnh hưởng quyền phát hành và bí mật của hệ thống.

Reviewer cần kiểm tra:

- Workflow có chạy từ nhánh và sự kiện được phép không?
- Pull request không tin cậy có thể truy cập secret sản xuất không?
- Runner có quyền vượt mức cần thiết không?
- Artifact có được xác định bằng digest hoặc cơ chế toàn vẹn phù hợp không?
- Có phê duyệt triển khai và phân tách trách nhiệm không?
- Secret có bị in ra log hoặc truyền qua tham số không an toàn không?
- Có kiểm soát nguồn action và phiên bản dependency không?
- Có ghi nhận phiên bản triển khai và khả năng rollback không?

Nếu workflow cho phép PR từ fork truy cập credential triển khai, cần chặn tích hợp và sửa quyền pipeline trước khi phê duyệt. Review cần xem xét cả cấu hình workflow và quyền thực tế của runner.

## 21. Quản trị xung đột lợi ích và chất lượng review

Review cần đủ độc lập để phát hiện vấn đề. Quan hệ công việc hoặc áp lực thời gian có thể làm giảm chất lượng phán đoán.

### Xung đột lợi ích

Người review cần thông báo nếu họ là tác giả, người phê duyệt yêu cầu có liên quan trực tiếp hoặc có lợi ích khiến việc đánh giá thiếu khách quan. Tổ chức có thể chỉ định reviewer khác hoặc tăng cường kiểm tra độc lập.

### Review theo nhóm

Với thay đổi phức tạp, có thể chia vai trò: một người xem xét logic nghiệp vụ, một người xem xét bảo mật và một người xem xét kiến trúc hoặc vận hành. Cần có người tổng hợp kết luận và bảo đảm không bỏ sót trách nhiệm.

### Tránh review hình thức

Không nên chỉ dựa vào số lượt approve. Reviewer cần có thời gian, thông tin và năng lực. PR quá lớn, mô tả thiếu hoặc liên tục yêu cầu review gấp là dấu hiệu chất lượng review có thể suy giảm.

### Học hỏi từ lỗi

Khi lỗi lọt vào sản xuất, xem xét vì sao review không phát hiện: thiếu tiêu chí, thiếu test, reviewer không đủ chuyên môn, áp lực thời gian, thay đổi quá lớn hay công cụ không cảnh báo. Dùng kết quả để cập nhật checklist và đào tạo.

## 22. Quản lý chính sách và tiêu chuẩn repository

Chính sách cấp tổ chức cần được chuyển thành quy tắc cụ thể ở repository và nhóm phát triển.

### Nội dung cấu hình repository

- Chủ sở hữu và nhóm quản lý.
- Mức độ rủi ro và vùng mã nhạy cảm.
- Nhánh được bảo vệ.
- Số lượng phê duyệt tối thiểu.
- Code owner bắt buộc.
- Kiểm tra CI bắt buộc.
- Quy tắc hủy phê duyệt khi có commit mới.
- Quyền merge và bypass.
- Yêu cầu ký commit hoặc artifact nếu áp dụng.
- Thời gian lưu hồ sơ và audit log.

### Template PR

Template có thể yêu cầu tác giả ghi:

- Vấn đề và mục tiêu.
- Thay đổi chính.
- Yêu cầu liên quan.
- Phân loại rủi ro.
- Dữ liệu và quyền bị ảnh hưởng.
- Test đã chạy.
- Kiểm tra bảo mật đã thực hiện.
- Migration, cấu hình và rollback.
- Những phần cần reviewer tập trung.

### Checklist theo ngữ cảnh

Repository có thể duy trì checklist riêng cho API, dữ liệu, hạ tầng, xác thực hoặc pipeline. Checklist cần ngắn, cập nhật và liên kết với tiêu chuẩn nội bộ; tránh tạo danh sách dài khiến reviewer đánh dấu máy móc.

### Quản lý thay đổi chính sách

Chính sách cần có chủ sở hữu, phiên bản, ngày hiệu lực, người phê duyệt và lịch rà soát. Khi thay đổi tiêu chí hoặc công cụ, cần thông báo và đào tạo cho nhóm phát triển.

## 23. Đào tạo và năng lực reviewer

Năng lực review cần được phát triển theo loại hệ thống và rủi ro.

### Năng lực cơ bản

- Đọc hiểu ngôn ngữ và framework của dự án.
- Hiểu kiến trúc và quy trình phát triển.
- Biết kiểm tra logic, test và xử lý lỗi.
- Hiểu các lỗi bảo mật phổ biến.
- Biết dùng công cụ quản lý phiên bản và review.
- Ghi nhận nhận xét rõ ràng, tôn trọng.

### Năng lực chuyên sâu

Reviewer cho vùng nhạy cảm có thể cần hiểu xác thực, phân quyền, mật mã, bảo vệ dữ liệu, cloud security, secure coding, threat modeling hoặc an toàn chuỗi cung ứng.

### Đào tạo và xác nhận

Tổ chức có thể dùng khóa học, workshop, review mẫu, diễn tập tình huống và mentoring. Việc được chỉ định làm code owner hoặc security reviewer cần dựa trên năng lực và kinh nghiệm phù hợp, không chỉ dựa vào chức danh.

### Chia sẻ tri thức

Các phát hiện có tính hệ thống nên được chuyển thành hướng dẫn, secure coding pattern, test mẫu hoặc quy tắc tự động. Không nên chỉ lưu comment trong một PR rồi để nhóm khác lặp lại lỗi.

## 24. Rà soát định kỳ và cải tiến

Chính sách cần được rà soát khi hệ thống, mối đe dọa hoặc cách phát triển thay đổi.

### Sự kiện kích hoạt rà soát

- Thay đổi kiến trúc hoặc công nghệ.
- Bổ sung ngôn ngữ, framework hoặc nền tảng mới.
- Xuất hiện lỗ hổng nghiêm trọng hoặc lỗi lọt qua review.
- Thay đổi yêu cầu pháp lý, hợp đồng hoặc tiêu chuẩn.
- Thay đổi mô hình làm việc, đội ngũ hoặc nhà cung cấp.
- CI/CD hoặc công cụ review thay đổi.
- Tỷ lệ ngoại lệ, bypass hoặc phát hiện lặp lại tăng.

### Đánh giá hiệu lực

Kiểm tra mẫu PR, mức tuân thủ branch protection, chất lượng nhận xét, xử lý phát hiện, bằng chứng và kết quả sau triển khai. Cần xem cả những thay đổi được merge qua đường khẩn cấp hoặc bypass.

### Hành động cải tiến

Có thể cập nhật checklist, bổ sung test, thay đổi quyền repository, đào tạo reviewer, điều chỉnh số lượng phê duyệt hoặc cải thiện tự động hóa. Mỗi hành động cần chủ sở hữu và cách xác minh hiệu lực.

## 25. Những sai lầm thường gặp

**Coi một lượt approve là bằng chứng đủ.** Phê duyệt không có ý nghĩa nếu reviewer không có năng lực, thời gian hoặc thông tin.

**Review chỉ theo số dòng thay đổi.** Một dòng sửa quyền hoặc xác thực có thể tạo rủi ro lớn hơn hàng trăm dòng tài liệu.

**Không cung cấp bối cảnh.** Reviewer khó đánh giá nếu thiếu yêu cầu, thiết kế, luồng dữ liệu và cách kiểm thử.

**Để tác giả tự phê duyệt thay đổi trọng yếu.** Điều này làm suy yếu tính độc lập và khả năng phát hiện sai sót.

**Chỉ kiểm tra style.** Định dạng và naming hữu ích nhưng không thay thế kiểm tra logic, quyền, dữ liệu và ranh giới tin cậy.

**Phụ thuộc hoàn toàn vào công cụ tự động.** Công cụ có thể bỏ sót lỗi logic hoặc phát hiện sai; cần người xem xét kết quả và bối cảnh.

**Merge khi còn phát hiện nghiêm trọng.** Điều này chuyển rủi ro chưa được xử lý sang môi trường tích hợp hoặc sản xuất.

**Không kiểm tra lại sau khi sửa.** Phê duyệt cũ có thể không còn phù hợp với commit mới.

**Cho phép bypass không kiểm soát.** Quyền bỏ qua review có thể vô hiệu hóa chính sách.

**Không quản lý secret trong review.** Bí mật có thể bị lộ trong diff, comment, test hoặc log.

**Không lưu bằng chứng.** Tổ chức khó truy vết quyết định và điều tra khi lỗi xảy ra.

**Đánh giá reviewer bằng tốc độ.** Áp lực thời gian có thể khuyến khích review hời hợt.

## 26. Checklist code review

Reviewer có thể sử dụng checklist sau và điều chỉnh theo loại thay đổi:

1. Tôi đã hiểu mục đích và yêu cầu của thay đổi chưa?
2. Phạm vi và mức rủi ro đã được xác định chưa?
3. Logic có đúng và xử lý trường hợp biên không?
4. Thay đổi có phù hợp kiến trúc và quy ước không?
5. Xác thực và phân quyền có được kiểm tra ở phía tin cậy không?
6. Dữ liệu đầu vào, đầu ra và truy vấn có được xử lý an toàn không?
7. Có secret, token hoặc dữ liệu nhạy cảm trong diff/test/log không?
8. Mật mã và quản lý khóa có tuân theo tiêu chuẩn không?
9. API, tích hợp và dependency có rủi ro mới không?
10. Log và thông báo lỗi có an toàn và hữu ích không?
11. Thay đổi có ảnh hưởng quyền riêng tư hoặc thời gian lưu dữ liệu không?
12. Test có bao phủ hành vi đúng, lỗi và trường hợp bị từ chối không?
13. Migration, rollback và khả năng vận hành đã được xem xét chưa?
14. Kết quả CI và công cụ bảo mật đã đạt chưa?
15. Các phát hiện đã được xử lý hoặc có ngoại lệ hợp lệ chưa?
16. Người review và approver có độc lập, đủ năng lực không?
17. Bằng chứng và liên kết commit có thể truy vết không?

## Tự kiểm tra

**Tình huống:** Một PR thay đổi endpoint cập nhật hồ sơ khách hàng. Tác giả bổ sung trường role trong request và dùng giá trị này để quyết định người gọi có thể chỉnh sửa hồ sơ nào. PR đã có một lượt approve, unit test hiện tại vẫn đạt, nhưng chưa có test truy cập chéo người dùng. Trong cùng PR, tác giả cũng thay đổi pipeline để bỏ qua một bước security scan khi nhánh có tiền tố hotfix.

Hãy xác định:

- Những rủi ro bảo mật và governance nào cần được review?
- Vì sao unit test hiện tại và một lượt approve chưa đủ?
- Reviewer cần yêu cầu test hoặc bằng chứng nào?
- Thay đổi pipeline có cần reviewer chuyên môn riêng không?
- Khi nào PR được phép merge và ngoại lệ khẩn cấp cần điều kiện gì?

**Gợi ý trả lời:** Trường role do client gửi không thể được tin cậy làm căn cứ phân quyền; server cần xác định danh tính và quyền từ nguồn tin cậy, kiểm tra quyền trên từng hồ sơ và tenant. Cần test truy cập hợp lệ, không hợp lệ, truy cập chéo người dùng/tenant và thay đổi role giả mạo. Unit test hiện tại không chứng minh kiểm soát truy cập đúng nếu không bao phủ các kịch bản đó. Một lượt approve chỉ đủ khi đáp ứng chính sách, reviewer độc lập và có năng lực phù hợp. Thay đổi pipeline có thể làm mất lớp kiểm soát bảo mật, cần review bởi code owner hoặc người phụ trách CI/CD và kiểm tra quyền bypass, log, nhánh được áp dụng và cách khôi phục scan. PR không nên merge khi còn lỗi phân quyền hoặc cơ chế bỏ qua security scan chưa được đánh giá. Nếu là hotfix khẩn cấp, cần người có thẩm quyền phê duyệt, phạm vi tối thiểu, biện pháp bù đắp, bằng chứng và review hồi cứu trong thời hạn rõ ràng.

## Kết luận

Code review policy giúp tổ chức đưa kiểm soát chất lượng và bảo mật vào từng thay đổi mã nguồn. Chính sách cần xác định phạm vi, phân loại rủi ro, vai trò độc lập, quy trình review, tiêu chí kỹ thuật và bảo mật, cách xử lý phát hiện, điều kiện tích hợp và bằng chứng. Review phải gắn với yêu cầu và bối cảnh, được hỗ trợ bởi kiểm thử và công cụ tự động, đồng thời có cơ chế ngoại lệ rõ ràng cho tình huống khẩn cấp. Tổ chức cần theo dõi chất lượng review, phân tích lỗi lọt và cập nhật hướng dẫn để kiểm soát tiếp tục phù hợp với hệ thống và mối đe dọa. Khi review được thực hiện có trách nhiệm và có thể truy vết, nó trở thành một kiểm soát thiết thực trong Secure SDLC governance.
