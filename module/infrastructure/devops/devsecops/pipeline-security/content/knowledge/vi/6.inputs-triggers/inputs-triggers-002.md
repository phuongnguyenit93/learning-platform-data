# Nội dung nào được thực thi và danh tính nào được cấp theo từng sự kiện

Một pipeline CI/CD có thể được kích hoạt bởi pull request, push, tag phát hành, lịch chạy, thao tác thủ công hoặc webhook từ hệ thống bên ngoài. Mỗi sự kiện mang theo một ngữ cảnh khác nhau: ai yêu cầu chạy, mã nguồn nào được kiểm tra, định nghĩa workflow nào được sử dụng và job có thể nhận những quyền gì. Nếu pipeline chỉ kiểm tra rằng một workflow đã chạy thành công mà không xác định đúng ngữ cảnh sự kiện, nó có thể thực thi mã chưa được tin cậy bằng danh tính có quyền cao.

Thiết kế an toàn cần tách ba câu hỏi. **Sự kiện nào đã kích hoạt pipeline?** **Mã và định nghĩa workflow nào sẽ được thực thi?** **Danh tính nào được cấp cho từng job và danh tính đó được phép làm gì?** Không thể suy ra câu trả lời cho hai câu hỏi sau chỉ từ tên sự kiện hoặc tài khoản đã nhấn nút chạy. Chính sách phải ràng buộc sự kiện với nguồn mã, revision workflow, quyền job, secret và môi trường đích.

## 1. Sự kiện là đầu vào của quyết định bảo mật

Trigger quyết định pipeline bắt đầu khi nào. Payload của sự kiện thường chứa dữ liệu như repository, ref, commit SHA, tên nhánh, người tạo pull request, nội dung commit, tag, thông tin phát hành hoặc tham số webhook. Một phần dữ liệu do người dùng, người đóng góp hoặc hệ thống bên ngoài kiểm soát. Vì vậy, payload phải được coi là đầu vào cần xác minh.

Ví dụ, một pull request có thể đến từ fork công khai và chứa mã, script kiểm thử hoặc thay đổi workflow do người ngoài tạo. Một push lên nhánh được bảo vệ thường đã qua review theo quy trình repository, nhưng vẫn cần xác minh chính xác commit và workflow. Một lần chạy thủ công có thể do người có quyền khởi chạy yêu cầu, nhưng các input họ nhập vẫn cần kiểm tra và quyền triển khai production cần được kiểm soát riêng.

Không nên đồng nhất các khái niệm sau:

- **Event:** loại sự kiện và payload đã kích hoạt pipeline.
- **Actor:** người dùng hoặc ứng dụng tạo ra sự kiện, hoặc yêu cầu thao tác.
- **Source revision:** commit/ref mà job thực sự checkout và xử lý.
- **Workflow revision:** phiên bản định nghĩa pipeline đang được thực thi.
- **Job identity:** danh tính máy hoặc token mà job dùng để gọi repository, registry, cloud hay môi trường triển khai.
- **Approver:** người hoặc nhóm đã phê duyệt một bước được bảo vệ.

Một actor có quyền ghi repository không có nghĩa mọi mã do actor đó gửi đều được tin cậy. Một commit đã được review không có nghĩa job build được phép triển khai. Một job có token hợp lệ cũng không có nghĩa token đó được phép truy cập mọi tài nguyên. Mỗi thuộc tính phải được xác minh theo chính sách tương ứng.

## 2. Phân loại sự kiện và mức độ tin cậy

Các nền tảng có tên trigger và quy tắc thực thi riêng. Bảng sau mô tả cách đánh giá ở mức khái quát; khi triển khai phải đối chiếu tài liệu nền tảng, đặc biệt là revision workflow, commit được checkout, quyền token mặc định và cách xử lý secret.

| Loại sự kiện | Đầu vào cần xem xét | Chính sách thường phù hợp |
|---|---|---|
| Pull request từ fork hoặc nguồn ngoài | Mã, workflow, script, tên nhánh, metadata và artifact có thể do người ngoài kiểm soát | Chạy kiểm tra trong môi trường cô lập, quyền đọc tối thiểu, không cấp secret phát hành |
| Pull request trong cùng repository | Người tạo có thể có quyền ghi, nhưng thay đổi vẫn chưa được hợp nhất và có thể sửa workflow | Giữ quyền hạn chế; yêu cầu review và kiểm tra thay đổi workflow trước khi tin cậy |
| Push lên nhánh được bảo vệ | Commit đã qua điều kiện bảo vệ của repository | Có thể chạy build tin cậy hơn sau khi xác minh nhánh, commit và workflow revision |
| Push lên nhánh không được bảo vệ | Người có quyền ghi nhánh có thể thay đổi mã hoặc cấu hình | Giới hạn quyền; không mặc định được phát hành hoặc truy cập production |
| Tag hoặc release | Tag có thể trỏ đến commit bất kỳ nếu quyền tạo tag không được kiểm soát | Bảo vệ quy tắc tag, xác minh commit đích và người tạo, yêu cầu gate phát hành |
| Chạy theo lịch | Trigger thường chạy theo cấu hình đã lưu trên nhánh mặc định hoặc revision nền tảng quy định | Review cấu hình lịch, giới hạn secret, bảo vệ khỏi thay đổi lịch và kiểm toán định kỳ |
| Chạy thủ công | Người khởi chạy và các input được nhập | Xác minh quyền khởi chạy, kiểm tra input, phê duyệt môi trường riêng cho thao tác nhạy cảm |
| Webhook hoặc sự kiện từ hệ thống khác | Payload, chữ ký, nguồn gửi, thời điểm và khả năng phát lại | Xác thực chữ ký, giới hạn nguồn, kiểm tra thời gian/nonce và xác minh đối tượng được tham chiếu |
| Sự kiện sau workflow khác | Kết quả, artifact hoặc metadata từ workflow trước | Xác minh nguồn workflow, run, commit và artifact; không tự động tin đầu ra của workflow nguồn |

Mức tin cậy không chỉ phụ thuộc loại trigger. Ví dụ, push vào nhánh được bảo vệ có thể có độ tin cậy cao hơn pull request, nhưng nếu workflow được gọi từ một action chưa ghim hoặc runner bị chiếm quyền thì pipeline vẫn có thể bị xâm nhập. Ngược lại, một pull request có thể được kiểm tra kỹ trong sandbox mà không cần cấp quyền phát hành.

## 3. Xác định chính xác mã nguồn và workflow được thực thi

Một sự kiện có thể tham chiếu nhiều revision: commit của nhánh nguồn, commit đích, merge commit tạm thời, commit được checkout và revision workflow. Các giá trị này không phải lúc nào cũng giống nhau. Đối với pull request, nền tảng có thể chạy trên head commit hoặc một merge ref được tạo để mô phỏng việc hợp nhất. Cần ghi rõ mã nào đã được kiểm tra và mã nào được dùng để tạo artifact.

Các câu hỏi cần trả lời cho mỗi job:

1. Repository nào là nguồn của mã được checkout?
2. Commit SHA thực tế được build hoặc kiểm tra là gì?
3. Ref nguồn là nhánh, tag hay merge ref nào?
4. Workflow được nạp từ revision nào và ai có thể sửa revision đó?
5. Action, plugin, script và image nào được thực thi, với phiên bản hoặc digest nào?
6. Artifact được tạo có gắn với đúng commit và workflow revision đã qua kiểm tra không?

Không nên dùng tên nhánh hoặc tag làm định danh duy nhất cho nội dung. Nhánh và tag có thể được di chuyển hoặc cập nhật; commit SHA và digest giúp định danh nội dung cụ thể. Khi nền tảng cung cấp metadata sự kiện, hãy lấy từ ngữ cảnh đã xác thực của nền tảng, sau đó đối chiếu với commit thực tế trong workspace.

Đối với pull request, nếu mục tiêu là kiểm tra kết quả hợp nhất dự kiến, cần bảo đảm commit được test tương ứng với merge result mà chính sách yêu cầu. Nếu mục tiêu là kiểm tra riêng nội dung người đóng góp, cần ghi nhận head SHA. Khi phát hành, artifact phải được tạo từ commit đã được chấp nhận và phải có provenance liên kết đến chính commit đó. Không lấy báo cáo test từ một commit rồi triển khai artifact được build từ commit khác mà không có bước kiểm tra tương ứng.

Workflow revision cũng quan trọng như source revision. Một pull request có thể thay đổi file workflow. Nếu nền tảng thực thi định nghĩa workflow do pull request cung cấp trong khi job có secret hoặc quyền cao, người đóng góp có thể thay đổi hành vi pipeline. Cần review thay đổi workflow, hạn chế quyền theo trigger và dùng cơ chế bảo vệ phù hợp của nền tảng. Với workflow dùng chung, ghim revision bất biến để caller có thể xác định logic thực sự được chạy.

## 4. Danh tính actor và danh tính thực thi là hai việc khác nhau

Actor là người hoặc ứng dụng tạo sự kiện. Danh tính thực thi là credential mà job sử dụng khi tương tác với hệ thống khác. Hai danh tính này có mục đích khác nhau và không nên được dùng thay thế cho nhau.

Ví dụ, một kỹ sư có quyền tạo release tag có thể kích hoạt workflow. Workflow sau đó chạy bằng một service identity được cấp quyền đọc registry và triển khai vào một môi trường. Việc actor có quyền tạo tag không tự động chứng minh service identity chỉ được phép triển khai artifact đúng tag đó. Hệ thống cần ràng buộc token hoặc OIDC identity với repository, workflow, ref và environment được phép.

Với mỗi job, xác định:

- Danh tính actor và nguồn sự kiện.
- Danh tính máy hoặc service principal mà job dùng.
- Tài nguyên và thao tác mà danh tính máy được phép truy cập.
- Thời hạn credential và điều kiện thu hồi.
- Cách liên kết hành động của job với actor, run, commit và artifact trong log kiểm toán.

Không tạo một tài khoản dùng chung có quyền quản trị để mọi job sử dụng. Không truyền token từ job này sang job khác qua artifact, cache hoặc output. Job cần quyền riêng nên tự nhận credential từ hệ thống cấp quyền theo danh tính và điều kiện của chính job đó.

## 5. Cấp quyền theo sự kiện và theo job

Quyền cần được xác định ở cấp job và theo mục đích. Một workflow có thể chứa job kiểm tra, build, ký artifact và triển khai; mỗi job có yêu cầu khác nhau. Nếu quyền được cấp rộng ở cấp workflow, một job chạy mã chưa tin cậy có thể thừa hưởng quyền mà chỉ job phát hành cần.

| Công việc | Quyền tối thiểu thường cần | Quyền cần giữ ngoài phạm vi |
|---|---|---|
| Kiểm tra pull request | Đọc mã, chạy test, gửi trạng thái kiểm tra | Secret production, ghi registry phát hành, triển khai |
| Quét mã và dependency | Đọc mã, đọc lockfile, gửi báo cáo | Quyền quản trị repository, quyền ghi artifact phát hành nếu không cần |
| Build từ nhánh được bảo vệ | Đọc commit, tải dependency, ghi artifact vào vùng build theo phạm vi | Quyền triển khai production hoặc quản trị cloud không liên quan |
| Ký hoặc phát hành | Đọc artifact, yêu cầu ký bằng danh tính được phép, ghi registry phát hành | Chạy tùy ý nội dung không tin cậy hoặc truy cập tài nguyên ngoài phạm vi release |
| Triển khai | Đọc digest đã xác minh, nhận credential ngắn hạn cho một môi trường | Ghi đè artifact, thay đổi policy hoặc triển khai sang môi trường khác |

Nếu nền tảng hỗ trợ quyền token theo job, hãy khai báo rõ từng quyền. Đặt mặc định hạn chế nhất có thể và chỉ mở rộng tại job cần thiết. Với quyền cloud, ưu tiên workload identity hoặc OIDC thay cho khóa truy cập dài hạn. Điều kiện tin cậy của OIDC cần ràng buộc issuer, audience, repository, workflow, ref hoặc environment theo khả năng nền tảng. Không chấp nhận mọi token từ cùng một tổ chức nếu chỉ một workflow phát hành được phép deploy.

Quyền có thể phụ thuộc sự kiện, nhưng không nên dùng tên sự kiện đơn lẻ làm điều kiện cấp toàn bộ secret. Ví dụ, `push` có thể xảy ra trên nhánh thử nghiệm hoặc nhánh được bảo vệ. Cần kiểm tra thêm repository, ref, commit, workflow revision và policy. Với triển khai production, điều kiện môi trường và phê duyệt phải được đánh giá độc lập.

## 6. Xử lý pull request và mã từ nguồn chưa tin cậy

Pull request là một đầu vào quan trọng vì mục tiêu của nó là đề xuất thay đổi trước khi được hợp nhất. Nội dung có thể chứa mã chạy khi test, script build, test fixture, file cấu hình hoặc thay đổi workflow. Người tạo pull request không cần quyền truy cập repository để đưa nội dung đó vào runner nếu repository cho phép kiểm tra đóng góp từ fork.

Thiết kế an toàn nên:

- Chạy job pull request trên runner tạm thời hoặc môi trường cô lập phù hợp với mức rủi ro.
- Cấp quyền đọc cần thiết; không cung cấp secret phát hành, token cloud hoặc credential production.
- Không chạy các script do pull request cung cấp trong job có quyền ghi registry hoặc triển khai.
- Review riêng thay đổi workflow, script build, action và cấu hình runner.
- Giới hạn network egress và khả năng truy cập dịch vụ nội bộ khi mã kiểm thử không cần các quyền đó.
- Làm sạch workspace, cache, tiến trình và credential sau job.
- Chỉ dùng kết quả từ pull request như báo cáo chưa tin cậy cho đến khi xác minh nguồn và nội dung.

Một số nền tảng có trigger chạy workflow theo ngữ cảnh repository đích để phục vụ thao tác như gắn nhãn hoặc phản hồi pull request. Cơ chế kiểu này có thể sử dụng workflow và quyền từ nhánh mặc định, trong khi payload lại tham chiếu mã do người ngoài gửi. Đây là ranh giới nhạy cảm: không checkout rồi thực thi mã pull request trong workflow có secret hoặc token ghi. Nếu cần thao tác đặc quyền trên pull request, hãy tách job xử lý metadata tin cậy khỏi job chạy mã không tin cậy, kiểm tra payload và chỉ thực hiện các thao tác cố định, có giới hạn.

Ví dụ riêng với GitHub Actions: `pull_request_target` thường chạy workflow trong ngữ cảnh repository đích và có thể có quyền/secret mà `pull_request` từ fork không có. Không checkout và chạy mã của pull request trong job `pull_request_target` có quyền cao. Đây là ví dụ nền tảng cụ thể; nền tảng khác có thể có cơ chế tương tự với tên và quy tắc khác.

## 7. Push, nhánh được bảo vệ và sự kiện hợp nhất

Push lên nhánh được bảo vệ thường là điểm phù hợp để bắt đầu quy trình build đáng tin hơn, sau khi repository đã áp dụng review bắt buộc, status check, giới hạn bypass và quy tắc bảo vệ workflow. Tuy vậy, cần xác minh nhánh thực sự được bảo vệ và commit đã được chấp nhận. Tên nhánh như `main` không tự chứng minh chính sách bảo vệ đang bật hoặc không có người được phép bỏ qua.

Với push lên nhánh không được bảo vệ, có thể chạy test và build phục vụ phát triển, nhưng nên giới hạn quyền ghi registry phát hành và quyền triển khai. Nếu cần lưu artifact để chia sẻ, dùng vùng lưu trữ riêng và đánh dấu rõ mức tin cậy. Không để artifact từ nhánh thử nghiệm được job production chọn chỉ bằng tên hoặc tag dễ trùng.

Khi dùng sự kiện sau hợp nhất hoặc merge queue, cần xác định commit nào được kiểm tra và commit nào được đưa vào nhánh đích. Merge queue có thể tạo một ref hoặc commit tạm thời để chạy kiểm tra tích hợp. Gate cần gắn với đúng kết quả đó và chính sách phải xác định cách build lại hoặc quảng bá artifact sau khi hợp nhất thật.

## 8. Tag, release và bảo vệ quy trình phát hành

Tag phát hành thường được dùng làm tín hiệu bắt đầu đóng gói hoặc triển khai. Tuy nhiên, tag là tên tham chiếu; nếu quyền tạo, di chuyển hoặc xóa tag không được kiểm soát, tag có thể trỏ đến commit ngoài dự kiến. Tên tag như `v2.4.0` không đủ làm bằng chứng rằng mã đã qua review.

Để bảo vệ luồng release:

1. Áp dụng quy tắc bảo vệ tag hoặc quyền tạo release tag theo nhóm được phép.
2. Xác minh tag trỏ đến commit đã hợp nhất vào nhánh được bảo vệ hoặc đáp ứng chính sách phát hành.
3. Ghi lại actor, repository, tag, commit SHA và workflow revision.
4. Build artifact từ commit SHA đã xác minh, không chỉ checkout lại tên tag ở thời điểm sau.
5. Tạo SBOM, provenance và chữ ký gắn với digest artifact.
6. Yêu cầu gate bảo mật và phê duyệt môi trường trước triển khai.
7. Ghi nhận digest thực tế được triển khai và người phê duyệt.

Nếu tag bị xóa và tạo lại, hoặc release được sửa sau khi phát hành, cần có log và chính sách xử lý rõ ràng. Không tự động tin rằng mọi tag mang tiền tố `v` đều là release hợp lệ. Với repository có nhiều nhánh hoặc nhiều sản phẩm, phạm vi tag được phép cần được định nghĩa rõ.

## 9. Chạy thủ công và input do người dùng nhập

Workflow thủ công hữu ích cho phát hành có kiểm soát, bảo trì hoặc chạy lại tác vụ. Tuy nhiên, quyền của người khởi chạy và giá trị input là hai vấn đề riêng. Một người có quyền khởi chạy workflow có thể nhập tên môi trường, package, ref hoặc tham số. Giá trị đó vẫn cần xác thực, và thao tác nhạy cảm cần phê duyệt hoặc quyền riêng.

Các nguyên tắc:

- Giới hạn ai có thể khởi chạy workflow theo phạm vi repository và môi trường.
- Khai báo kiểu, giá trị mặc định và allowlist cho input; tránh nhận chuỗi shell hoặc đường dẫn script tùy ý.
- Xác minh ref và commit được yêu cầu; không để input tự chọn một commit chưa qua điều kiện bảo vệ cho release.
- Không dùng input như bằng chứng phê duyệt. Người khởi chạy không tự động trở thành approver hợp lệ.
- Với production, sử dụng environment protection hoặc cơ chế phê duyệt tương đương và ràng buộc phê duyệt với artifact digest cụ thể.
- Ghi lại người yêu cầu, input đã chuẩn hóa, commit, artifact và người phê duyệt.

Ví dụ: một workflow cho phép người vận hành chọn `staging` hoặc `production`. Giá trị `production` chỉ xác định môi trường mục tiêu được yêu cầu. Hệ thống vẫn cần kiểm tra người đó có quyền, commit có hợp lệ, security gate đạt và approver được chỉ định đã chấp thuận hay chưa.

## 10. Lịch chạy và trigger định kỳ

Scheduled workflow thường chạy theo cấu hình lưu trong repository hoặc nhánh mặc định mà nền tảng quy định. Đây là cơ chế phù hợp cho quét dependency, kiểm tra drift hoặc bảo trì định kỳ. Tuy nhiên, nếu lịch chạy có quyền truy cập secret hoặc hệ thống nội bộ, thay đổi workflow có thể làm thay đổi hành vi của mọi lần chạy sau.

Hãy bảo vệ file workflow và script liên quan bằng review bắt buộc. Giới hạn quyền của scheduled job theo đúng mục tiêu. Nếu chỉ cần kiểm tra dependency, không cấp quyền triển khai. Tránh để lịch chạy thực thi nội dung lấy từ nhánh hoặc URL không được kiểm soát. Với lịch chạy có thể trùng lặp, hãy thiết kế thao tác idempotent hoặc có khóa chống chạy đồng thời để tránh hai job cùng thay đổi một tài nguyên.

Scheduled workflow có thể chạy khi không có người trực tiếp yêu cầu. Vì vậy, log cần cho biết trigger là lịch, workflow revision nào được dùng và danh tính máy nào thực hiện. Cần có chủ sở hữu theo dõi lỗi và rà soát định kỳ quyền, secret cùng lịch chạy.

## 11. Webhook và sự kiện từ hệ thống bên ngoài

Webhook có thể thông báo khi có bản phát hành, cảnh báo bảo mật, yêu cầu triển khai hoặc thay đổi trong hệ thống khác. Payload bên ngoài không được tin cậy chỉ vì đến từ một URL đã biết. Cần xác thực nguồn gửi và bảo vệ khỏi giả mạo, phát lại hoặc thay đổi payload.

Một quy trình tiếp nhận nên:

- Xác minh chữ ký webhook bằng secret hoặc khóa được quản lý, dùng so sánh an toàn và đúng thuật toán mà nhà cung cấp quy định.
- Kiểm tra timestamp hoặc nonce để giảm nguy cơ phát lại nếu giao thức hỗ trợ.
- Giới hạn kích thước payload, kiểu nội dung và các trường được chấp nhận.
- Kiểm tra định danh repository, project, release hoặc artifact được tham chiếu với danh sách cho phép.
- Không thực thi lệnh hoặc chọn môi trường dựa trực tiếp trên chuỗi payload.
- Chuyển yêu cầu sang job có quyền tối thiểu; job đó tự xác minh lại đối tượng trước khi thao tác.
- Lưu event ID, nguồn, thời điểm, kết quả xác minh và quyết định xử lý.

Nếu webhook chỉ chứa một URL artifact, pipeline cần xác minh domain, quyền truy cập, digest và provenance trước khi tải hoặc sử dụng. Không tải và chạy nội dung từ URL chỉ vì chữ ký webhook hợp lệ; chữ ký xác thực thông điệp, không chứng minh nội dung được tham chiếu an toàn.

## 12. Workflow được kích hoạt bởi workflow khác

Một workflow có thể bắt đầu sau khi workflow khác hoàn tất. Cách phối hợp này hữu ích cho chuỗi kiểm tra và phát hành, nhưng sự kiện hoàn tất không tự chứng minh kết quả của workflow trước là đáng tin. Workflow nguồn có thể chạy trên nhánh không được bảo vệ, có thể bị sửa hoặc tạo artifact từ đầu vào không tin cậy.

Workflow nhận cần xác minh:

- Repository, workflow ID/revision và danh tính nguồn.
- Run ID, attempt, event, ref và commit của lần chạy nguồn.
- Trạng thái hoàn tất và các job bắt buộc thực sự đạt.
- Artifact ID và digest thuộc đúng run, không chỉ đúng tên.
- Provenance, chữ ký và chính sách phát hành nếu artifact sẽ đi vào môi trường tin cậy hơn.

Không dùng một trigger kiểu “workflow hoàn tất” để cấp secret hoặc triển khai ngay mà không kiểm tra nguồn. Tách việc đọc metadata khỏi việc thực thi artifact. Nếu workflow nguồn có thể do pull request điều khiển, workflow nhận phải coi đầu ra là dữ liệu không tin cậy cho đến khi xác minh đầy đủ.

## 13. Danh tính OIDC và điều kiện tin cậy theo ngữ cảnh

OIDC cho phép job nhận token định danh từ nền tảng CI và dùng token đó để yêu cầu credential ngắn hạn từ cloud hoặc dịch vụ khác. Đây là cách giảm phụ thuộc vào khóa dài hạn, nhưng chỉ an toàn khi trust policy kiểm tra đúng claims.

Các claims có thể hữu ích tùy nền tảng gồm issuer, audience, subject, repository, repository owner, workflow, ref, environment, event hoặc actor. Không phải nền tảng nào cũng cung cấp cùng trường hoặc bảo đảm cùng ngữ nghĩa. Cần đọc tài liệu của issuer và nhà cung cấp đích, sau đó ràng buộc các thuộc tính phù hợp với thao tác cần cấp.

Ví dụ chính sách khái quát:

```text
Allow deploy identity only when:
  issuer       = trusted CI issuer
  audience     = deployment service
  repository   = approved repository
  workflow     = approved release workflow
  ref          = protected release ref
  environment  = production
```

Đây là mô tả logic, không phải cú pháp trust policy cụ thể. Một chính sách thực tế cần dùng claims mà nền tảng phát hành token thật sự cung cấp. Nếu chỉ kiểm tra repository mà không ràng buộc workflow hoặc ref, nhiều job khác trong cùng repository có thể nhận cùng quyền. Nếu subject thay đổi theo cách nền tảng định dạng, policy có thể vô tình quá rộng hoặc quá hẹp; cần kiểm thử token mẫu và xem log quyết định cấp quyền.

Không nên đưa actor vào trust policy như điều kiện duy nhất. Actor có thể khởi tạo sự kiện, nhưng job vẫn có thể thực thi workflow hoặc mã khác. Hãy dùng claims phản ánh nguồn và ngữ cảnh thực thi, rồi bổ sung phê duyệt người dùng ở lớp môi trường khi cần.

## 14. Bảng quyết định sự kiện, mã nguồn và danh tính

Bảng dưới đây có thể dùng làm điểm khởi đầu khi lập ma trận chính sách. Nhóm vận hành cần điều chỉnh theo repository, loại sản phẩm, nền tảng và mức rủi ro.

| Sự kiện | Mã được phép chạy | Secret và danh tính | Đích có thể tác động |
|---|---|---|---|
| Pull request ngoài | Mã đề xuất, trong runner cô lập | Không có secret phát hành; token chỉ đọc | Báo cáo kiểm tra và trạng thái PR |
| Pull request nội bộ | Mã đề xuất sau kiểm tra; quyền vẫn hạn chế | Token đọc hoặc quyền báo cáo tối thiểu | Báo cáo review; không deploy |
| Push nhánh không bảo vệ | Commit của nhánh, theo policy phát triển | Danh tính build giới hạn; không có credential production | Artifact thử nghiệm hoặc registry dev riêng |
| Push nhánh được bảo vệ | Commit đã qua review và gate | Danh tính build có quyền ghi artifact theo phạm vi | Registry build/release theo chính sách |
| Tag/release được bảo vệ | Commit đích đã xác minh | Danh tính release/ký có điều kiện; phê duyệt riêng | Registry phát hành; triển khai sau gate |
| Chạy thủ công | Ref/commit được xác minh và input theo allowlist | Danh tính job riêng; người khởi chạy không thay thế approver | Môi trường được cho phép sau phê duyệt |
| Lịch chạy | Workflow revision đã review trên nguồn quy định | Service identity tối thiểu, credential ngắn hạn | Báo cáo, quét hoặc bảo trì theo nhiệm vụ |
| Webhook | Payload đã xác thực; đối tượng tham chiếu được xác minh | Danh tính job riêng, không tin payload để cấp quyền | Chỉ tài nguyên được policy cho phép |
| Workflow hoàn tất | Run và artifact nguồn đã xác minh | Consumer identity theo nhiệm vụ | Bước kế tiếp sau khi kiểm tra provenance và gate |

Điểm quan trọng của ma trận là mối liên hệ giữa nguồn mã, trigger và quyền. Nếu một sự kiện có thể chạy mã không tin cậy thì job tương ứng không được mang quyền có thể gây tác động lớn khi mã đó bị kiểm soát. Khi cần nâng mức tin cậy, phải có một điểm chuyển giao rõ ràng: review, merge vào nhánh bảo vệ, build lại từ commit đã chấp nhận, xác minh artifact và phê duyệt.

## 15. Ví dụ pseudocode về phân tách theo sự kiện

Ví dụ sau mô tả ý tưởng độc lập nền tảng. Tên trigger, điều kiện và quyền cần điều chỉnh theo CI provider cụ thể.

```yaml
jobs:
  pull_request_validation:
    on: pull_request
    source: proposed_commit
    runner: ephemeral_untrusted
    permissions:
      repository: read
      pull_request_status: write_scoped
    secrets: none
    steps:
      - validate_workflow_changes
      - run_tests
      - run_static_analysis
      - publish_review_report

  protected_build:
    on: protected_branch_push
    source: verified_commit_sha
    runner: ephemeral_build
    permissions:
      repository: read
      build_registry: write_scoped
    identity: build_identity
    steps:
      - checkout_verified_commit
      - resolve_locked_dependencies
      - build_once
      - generate_sbom_and_provenance
      - publish_immutable_digest

  release_deploy:
    on: protected_release_tag
    source: verified_release_commit
    runner: ephemeral_deploy
    permissions:
      release_registry: read_scoped
      production: environment_scoped
    identity: short_lived_deploy_identity
    approval: required
    steps:
      - verify_tag_and_commit
      - verify_artifact_digest_signature_and_provenance
      - evaluate_security_gate
      - deploy_exact_approved_digest
      - record_deployment_evidence
```

Ví dụ thể hiện ba miền tin cậy. Pull request chỉ chạy kiểm tra và tạo báo cáo. Build trên nhánh được bảo vệ tạo artifact có digest và provenance. Release xác minh tag, commit và artifact trước khi nhận danh tính triển khai ngắn hạn. Quyền được cấp theo job và mục đích, còn điều kiện production yêu cầu phê duyệt độc lập.

## 16. Kiểm toán sự kiện và điều tra sai lệch

Để điều tra một lần chạy, log cần liên kết được sự kiện, actor, source revision, workflow revision, job identity và artifact. Một bản ghi hữu ích nên có:

- Event type, event ID, thời điểm và nguồn gửi.
- Actor hoặc ứng dụng khởi tạo, cùng danh tính đã xác minh nếu có.
- Repository, ref, commit SHA và thông tin merge/tag liên quan.
- Workflow revision, job, runner image và action/plugin revision.
- Quyền token hoặc claims OIDC đã dùng, trong phạm vi không lưu credential bí mật.
- Secret scope hoặc danh tính secret manager được yêu cầu; chỉ ghi metadata truy cập cần thiết.
- Security gate, kết quả kiểm tra, phê duyệt và ngoại lệ.
- Artifact ID, digest, chữ ký, provenance và môi trường triển khai.

Khi phát hiện một job chạy với quyền sai hoặc một sự kiện không mong đợi kích hoạt phát hành, cần dừng các lần chạy liên quan, thu hồi credential có thể bị ảnh hưởng, xác định artifact đã tạo và kiểm tra môi trường đã nhận artifact. So sánh event payload, workflow revision, source SHA và claims danh tính giúp xác định liệu sai lệch đến từ trigger, cấu hình, quyền hay dữ liệu trung gian.

Không ghi token, private key, secret hoặc payload nhạy cảm đầy đủ vào log. Lưu ID, hash hoặc trường tối thiểu cần thiết để truy nguyên. Bảo vệ log khỏi sửa đổi bởi chính job đang được kiểm toán và giới hạn người có thể xem thông tin nhạy cảm.

## 17. Danh sách rà soát khi thêm hoặc thay đổi trigger

Trước khi bật trigger hoặc thay đổi điều kiện, hãy kiểm tra:

- [ ] Đã xác định ai có thể tạo sự kiện và trường nào trong payload do họ kiểm soát.
- [ ] Đã xác định chính xác source revision và workflow revision sẽ được thực thi.
- [ ] Mã từ pull request hoặc nguồn ngoài chạy trong runner cô lập với quyền tối thiểu.
- [ ] Không cấp secret phát hành hoặc credential production cho job xử lý mã chưa tin cậy.
- [ ] Điều kiện nhánh, tag, repository và event được xác minh theo metadata tin cậy.
- [ ] Input thủ công và payload webhook được kiểm tra kiểu, phạm vi, chữ ký và tính mới khi cần.
- [ ] Job identity được cấp riêng theo nhiệm vụ, với token ngắn hạn và trust policy đủ hẹp.
- [ ] OIDC claims ràng buộc đúng repository, workflow, ref và environment theo khả năng nền tảng.
- [ ] Workflow được kích hoạt bởi workflow khác xác minh run, producer và artifact nguồn.
- [ ] Phê duyệt production gắn với artifact digest cụ thể và được ghi nhận.
- [ ] Log lưu được event, actor, commit, workflow, identity, gate và kết quả triển khai.
- [ ] Khi thiếu dữ liệu xác minh hoặc policy không đạt, pipeline dừng theo hành vi đã định.

## 18. Nguyên tắc áp dụng

Hãy thiết kế trigger dựa trên nguồn và mức tin cậy của nội dung sẽ chạy. Xác định riêng actor, commit, workflow revision và danh tính job; sau đó cấp quyền tối thiểu theo nhiệm vụ. Pull request và webhook cần được xem là nguồn đầu vào chưa tin cậy cho đến khi xác minh; push, tag, lịch và thao tác thủ công cũng cần điều kiện bảo vệ phù hợp. Không để loại sự kiện hoặc người nhấn nút chạy tự động quyết định quyền production.

Một pipeline an toàn duy trì liên kết có thể kiểm toán giữa sự kiện, mã được thực thi, danh tính được cấp, artifact được tạo và môi trường bị tác động. Khi mỗi liên kết được xác minh độc lập, pipeline có thể xử lý nhiều loại sự kiện mà vẫn giữ được ranh giới tin cậy và giới hạn tác động của một lần chạy bị xâm nhập.
