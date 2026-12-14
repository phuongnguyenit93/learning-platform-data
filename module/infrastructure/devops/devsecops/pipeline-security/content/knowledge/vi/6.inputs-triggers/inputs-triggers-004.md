# Không nâng mức tin cậy chỉ vì yêu cầu đến từ người có tài khoản

Trong module `DEVSECOPS_PIPELINE_SECURITY`, pipeline CI/CD tiếp nhận yêu cầu từ nhiều tác nhân: developer, maintainer, bot, webhook, hệ thống lịch chạy và workflow khác. Một yêu cầu có thể được gửi bằng tài khoản hợp lệ hoặc token hợp lệ nhưng nội dung vẫn có thể nguy hiểm, sai ngữ cảnh hoặc bị kiểm soát bởi kẻ tấn công. Vì vậy, **xác thực được người gửi không đồng nghĩa với việc phải tin cậy mã, dữ liệu hay hành động mà yêu cầu đề nghị pipeline thực hiện**.

Một tài khoản có quyền mở pull request có thể gửi mã độc trong pull request. Một maintainer có thể vô tình chạy lệnh trên dữ liệu do người khác cung cấp. Một bot được cấp token có thể bị chiếm quyền. Một comment được đăng bởi người dùng đã đăng nhập vẫn có thể chứa chuỗi gây injection. Nếu pipeline tự động nâng quyền chỉ vì sự kiện đến từ một tài khoản hợp lệ, ranh giới giữa danh tính và nội dung bị xóa bỏ.

## 1. Phân biệt danh tính, quyền và mức độ tin cậy

Khi đánh giá một yêu cầu, cần tách ít nhất bốn câu hỏi:

1. **Xác thực (authentication):** Hệ thống xác định tài khoản hoặc dịch vụ nào đã gửi yêu cầu bằng cách nào?
2. **Ủy quyền (authorization):** Danh tính đó được phép thực hiện hành động nào trên tài nguyên nào?
3. **Tính toàn vẹn và nguồn gốc (integrity/provenance):** Mã và dữ liệu đi kèm đến từ đâu, có bị thay đổi không, và có gắn với đúng revision hoặc lần chạy không?
4. **Mức độ tin cậy của nội dung và ngữ cảnh thực thi:** Có thể chạy hoặc sử dụng dữ liệu đó trong job có quyền gì, trên runner nào, với secret nào?

Một phiên đăng nhập hợp lệ chỉ cung cấp bằng chứng về danh tính tại thời điểm xác thực. Nó không chứng minh rằng tài khoản không bị chiếm, thiết bị không bị xâm nhập, token chưa bị lộ, nội dung yêu cầu an toàn hoặc người gửi có thẩm quyền phê duyệt một bản phát hành cụ thể.

| Khái niệm | Điều có thể kết luận | Điều không thể tự kết luận |
|---|---|---|
| Tài khoản đã xác thực | Nền tảng đã chấp nhận credential của tài khoản | Mọi nội dung do tài khoản gửi đều an toàn |
| Người dùng có quyền ghi repository | Người dùng có thể thực hiện một số thao tác ghi theo policy | Người dùng được phép đọc secret production hoặc triển khai production |
| Pull request được tạo bởi maintainer | Tác nhân tạo pull request là maintainer theo dữ liệu nền tảng | Mọi commit trong pull request đã được review và chấp thuận |
| Comment đến từ thành viên tổ chức | Danh tính người bình luận thuộc tổ chức | Nội dung comment là lệnh hợp lệ để chạy shell hoặc bỏ qua security gate |
| Token được cấp bởi CI | Token được nền tảng phát hành cho một job | Mã chạy trong job an toàn hoặc token không thể bị lạm dụng |
| Artifact được tải từ workflow khác | Artifact có một nguồn tải cụ thể | Artifact đã được tạo bởi workflow tin cậy hoặc không bị thay thế |

Quyền phải gắn với hành động và tài nguyên cụ thể. Một maintainer có thể được phép hợp nhất mã nhưng không nhất thiết được tự phê duyệt triển khai production. Một bot có thể mở pull request cập nhật dependency nhưng không cần quyền phát hành. Một người có thể yêu cầu chạy test nhưng không được chọn tùy ý runner có quyền truy cập nội bộ.

## 2. Mô hình đánh giá yêu cầu trước khi cấp quyền

Không nên gán một nhãn “trusted user” chung cho mọi yêu cầu của một tài khoản. Hãy đánh giá theo từng sự kiện và từng hành động. Một yêu cầu chỉ được chuyển vào job đặc quyền khi tất cả điều kiện liên quan đều đạt.

Mô hình đánh giá có thể gồm các yếu tố sau:

- **Danh tính tác nhân:** người, bot hay dịch vụ nào đã khởi tạo sự kiện; credential có được quản lý và còn hiệu lực không?
- **Quyền của tác nhân:** tác nhân được phép mở yêu cầu, sửa mã, hợp nhất, tạo tag, phê duyệt hay triển khai?
- **Nguồn sự kiện:** pull request, push, tag, comment, dispatch, schedule hay workflow khác?
- **Nguồn mã:** repository, nhánh, commit SHA, tag và trạng thái bảo vệ tương ứng.
- **Nguồn dữ liệu:** title, body, branch name, tham số, file đính kèm, artifact hoặc cache có thể do ai kiểm soát?
- **Điều kiện kiểm soát:** review, status check, security gate, approval, chữ ký hoặc policy nào đã đạt?
- **Ngữ cảnh thực thi:** job chạy trên runner nào, có quyền gì, truy cập secret và mạng đến đâu?

```mermaid
flowchart TD
    A[Nhận sự kiện hoặc yêu cầu] --> B[Xác thực danh tính và nguồn]
    B --> C{Tác nhân được phép yêu cầu hành động?}
    C -- Không --> X[Từ chối và ghi audit]
    C -- Có --> D[Phân loại dữ liệu và revision]
    D --> E{Đầu vào đạt điều kiện kiểm tra?}
    E -- Không --> X
    E -- Có --> F[Chọn job và runner theo mức tin cậy]
    F --> G[Cấp quyền tối thiểu theo job]
    G --> H{Có yêu cầu đặc quyền hoặc production?}
    H -- Có --> I[Kiểm tra gate và phê duyệt độc lập]
    H -- Không --> J[Thực thi trong phạm vi giới hạn]
    I --> K{Được phê duyệt?}
    K -- Không --> X
    K -- Có --> J
    J --> L[Kiểm tra đầu ra và ghi audit]
```

Sơ đồ này nhấn mạnh rằng xác thực là một bước trong quá trình đánh giá. Ngay cả khi danh tính hợp lệ và có quyền tạo yêu cầu, pipeline vẫn phải phân loại nội dung, kiểm tra revision, chọn môi trường thực thi và cấp quyền theo nhiệm vụ.

## 3. Vì sao tài khoản hợp lệ vẫn có thể gửi yêu cầu không đáng tin cậy

Có nhiều tình huống khiến yêu cầu từ tài khoản hợp lệ không thể được coi là an toàn:

**Tài khoản bị chiếm quyền.** Kẻ tấn công có thể sử dụng session, token hoặc credential hợp lệ để mở pull request, tạo tag, bình luận hoặc kích hoạt workflow. Log sẽ ghi nhận danh tính hợp lệ nhưng ý định thực tế không phải của chủ tài khoản.

**Người dùng có quyền hợp lệ nhưng đầu vào có thể gây hại.** Contributor được phép mở pull request có thể gửi mã kiểm thử nhằm đọc biến môi trường, sửa cache hoặc làm lộ dữ liệu. Quyền mở pull request không bao gồm quyền sử dụng secret của pipeline.

**Bot có quyền rộng hơn nhiệm vụ.** Bot cập nhật dependency có thể chỉ cần tạo pull request. Nếu token của bot có quyền ghi repository, tạo tag và truy cập package registry, sự cố ở bot có thể ảnh hưởng đến phát hành.

**Nội dung được người khác kiểm soát.** Maintainer có thể kích hoạt workflow bằng một comment hoặc tham số được tạo bởi contributor. Tác nhân kích hoạt và tác nhân kiểm soát dữ liệu không nhất thiết là cùng một người.

**Yêu cầu hợp lệ nhưng sai ngữ cảnh.** Một người có quyền chạy workflow test có thể chọn nhầm môi trường production nếu pipeline cho phép nhập tên môi trường tự do. Việc có quyền kích hoạt không đồng nghĩa với quyền chọn mọi đích triển khai.

**Trạng thái đã thay đổi sau review.** Một pull request có thể nhận thêm commit sau khi được review. Nếu approval không còn gắn với đúng revision, pipeline có thể chạy mã chưa được xem xét dưới điều kiện đã được chấp thuận trước đó.

Do đó, không dùng tên tài khoản, membership của tổ chức hoặc trạng thái đăng nhập làm tín hiệu duy nhất để quyết định mức đặc quyền của job.

## 4. Phân loại sự kiện và dữ liệu đi kèm

Mỗi loại sự kiện có đặc điểm về tác nhân, dữ liệu và khả năng kiểm soát khác nhau. Cấu hình cần chọn job và quyền phù hợp cho từng loại.

| Sự kiện | Dữ liệu cần xem là chưa tin cậy | Cách xử lý phù hợp |
|---|---|---|
| Pull request từ fork | Mã nguồn, title, body, branch name, commit, file thay đổi | Chạy kiểm tra với quyền tối thiểu, không cấp secret phát hành, dùng runner cô lập |
| Pull request nội bộ | Mã và tham số do contributor kiểm soát; trạng thái có thể thay đổi | Áp dụng review và status check; không mặc nhiên cấp secret chỉ vì cùng tổ chức |
| Push lên nhánh được bảo vệ | Commit đã qua policy nhưng mã vẫn có thể có lỗi hoặc hành vi nguy hiểm | Chạy build tin cậy với quyền cần thiết; tách publish/deploy và kiểm chứng đầu ra |
| Tạo tag hoặc release | Tag, release metadata, commit được tag và người tạo | Bảo vệ quyền tạo tag; xác minh tag trỏ đến commit được phép và đúng quy trình |
| Workflow dispatch | Input thủ công, ref được chọn, người kích hoạt | Kiểm tra quyền hành động, allowlist ref và input; bảo vệ môi trường đặc quyền |
| Issue/PR comment | Nội dung comment, lệnh, tham số hoặc đường dẫn | Parse theo cú pháp cho phép; xác minh quyền riêng cho lệnh; không đưa trực tiếp vào shell |
| Schedule | Revision được checkout và trạng thái workflow tại thời điểm chạy | Chỉ chạy trên ref xác định; giữ quyền tối thiểu và kiểm tra thay đổi cấu hình |
| Webhook bên ngoài | Payload, header, ID và dữ liệu do bên gửi tạo | Xác minh chữ ký, chống replay, kiểm tra schema và quyền của từng hành động |
| Workflow completion | Metadata và artifact từ workflow trước | Xác minh workflow nguồn, run ID, repository, ref, commit và digest trước khi sử dụng |

Một sự kiện đến từ hệ thống CI chính thức vẫn có thể mang dữ liệu do người dùng kiểm soát. Nền tảng đảm bảo nguồn sự kiện và danh tính theo cơ chế của nó; ứng dụng vẫn phải xác định trường nào do người dùng có thể sửa và cách xử lý chúng.

## 5. Kiểm soát pull request và workflow có đặc quyền

Pull request là ví dụ điển hình cho sự khác nhau giữa danh tính người gửi và độ tin cậy của mã. Một contributor có tài khoản hợp lệ có thể đề xuất thay đổi, nhưng mã trong pull request chưa được chấp thuận để chạy với secret hoặc quyền phát hành.

Thiết kế an toàn thường tách hai loại công việc:

- **Kiểm tra pull request:** checkout revision cần kiểm tra, chạy test và phân tích trong runner cô lập; token chỉ đọc nếu cần; không cấp secret production, quyền ghi registry hoặc quyền triển khai.
- **Build/phát hành tin cậy:** chỉ chạy trên revision đã được hợp nhất hoặc tag phát hành được bảo vệ; tạo artifact, SBOM và provenance; dùng danh tính ngắn hạn để publish sau khi các gate đạt.

Không gộp kiểm thử mã từ pull request với bước phát hành có đặc quyền trong cùng một job. Nếu cần tái sử dụng kết quả build, hãy lưu artifact theo lần chạy và xác minh nguồn gốc, commit SHA cùng digest trước khi job tin cậy sử dụng.

### Cẩn trọng với `pull_request_target`

Trong GitHub Actions, `pull_request_target` chạy workflow theo ngữ cảnh của nhánh cơ sở và có thể nhận token hoặc secret của repository theo cấu hình. Sự kiện này hữu ích cho các thao tác metadata có kiểm soát, chẳng hạn gắn nhãn hoặc phản hồi pull request. Tuy nhiên, nếu workflow checkout mã từ nhánh pull request rồi thực thi script, action hoặc build command của nhánh đó, mã chưa tin cậy có thể chạy trong job có quyền cao.

Nếu dùng `pull_request_target`:

1. Chỉ thực hiện thao tác metadata tối thiểu cần thiết.
2. Không checkout và thực thi mã từ head của pull request trong job có secret hoặc token ghi.
3. Không chạy script, action hoặc cấu hình build được lấy từ pull request.
4. Kiểm tra người yêu cầu và quyền cần thiết trước khi ghi comment, label hoặc thay đổi metadata.
5. Nếu cần kiểm thử mã pull request, chuyển sang workflow `pull_request` với quyền thấp và runner riêng.

Tương tự, workflow được kích hoạt bởi `workflow_run` có thể chạy trong ngữ cảnh tin cậy hơn workflow trước. Artifact hoặc output do workflow trước tạo ra vẫn phải được coi là dữ liệu không tin cậy cho đến khi xác minh đúng repository, workflow, run ID, ref, commit SHA và digest. Không tự động thực thi script hoặc binary tải từ artifact chỉ vì workflow nguồn đã kết thúc thành công.

## 6. Xử lý input thủ công, comment và webhook

Các input thủ công thường được gửi bởi người đã đăng nhập, nhưng giá trị của chúng vẫn là dữ liệu đầu vào. Một workflow dispatch có thể được khởi chạy bởi maintainer, song tham số `environment`, `ref`, `package`, `command` hoặc `target` vẫn cần kiểm tra.

Hãy dùng allowlist cho những giá trị có tập lựa chọn xác định. Ví dụ, môi trường chỉ có thể là `staging` hoặc `production`; tên service phải khớp danh sách service đã cấu hình; ref phải là nhánh hoặc tag được phép. Từ chối giá trị không hợp lệ thay vì tự động chuẩn hóa theo cách có thể đổi ý nghĩa.

Với lệnh qua comment, cần tách hai bước: xác thực người gửi có quyền yêu cầu hành động cụ thể, và phân tích nội dung comment theo cú pháp hạn chế. Một người có quyền comment không nhất thiết có quyền chạy lệnh triển khai. Không dùng `contains()` đơn giản hoặc so sánh chuỗi lỏng lẻo để nhận diện lệnh nhạy cảm; tránh trường hợp văn bản trích dẫn hoặc nội dung thảo luận vô tình kích hoạt hành động.

Với webhook, xác minh chữ ký trên đúng raw request body theo cơ chế của nhà cung cấp, kiểm tra timestamp hoặc cơ chế chống replay nếu có, và xác thực schema trước khi xử lý. Chữ ký chứng minh payload đến từ bên giữ secret ký webhook và không bị thay đổi trên đường truyền; nó không chứng minh mọi trường trong payload là an toàn hoặc người gửi có quyền thực hiện mọi hành động. Vẫn cần kiểm tra authorization và nội dung.

### Ví dụ: chuyển dữ liệu từ comment qua biến môi trường

Ví dụ không an toàn:

```yaml
- name: Run requested task
  run: ./ci/task.sh "${{ github.event.comment.body }}"
```

Comment có thể chứa ký tự làm thay đổi cú pháp shell hoặc tham số của script. Cách an toàn hơn là đưa dữ liệu vào biến môi trường và để chương trình phân tích theo cú pháp đã định nghĩa:

```yaml
- name: Parse requested task
  env:
    COMMENT_BODY: ${{ github.event.comment.body }}
  run: ./ci/parse-task.sh
```

Biến môi trường giảm nguy cơ nội suy trực tiếp vào mã shell nhưng không tự xác thực quyền hoặc tính hợp lệ của lệnh. `parse-task.sh` vẫn phải chấp nhận một tập lệnh rõ ràng, kiểm tra từng tham số và từ chối input ngoài schema. Job cũng phải có quyền thấp nhất phù hợp với hành động được phép.

## 7. Gắn approval với đúng revision và đúng hành động

Phê duyệt là một quyết định có phạm vi. Approval cho một pull request, một release hoặc một deployment chỉ có ý nghĩa khi xác định được nội dung và hành động đã được phê duyệt.

Với pull request, approval cần gắn với revision cụ thể. Nếu có commit mới sau review, yêu cầu kiểm tra lại theo chính sách repository. Không coi approval cũ là chấp thuận vô thời hạn cho mọi nội dung tiếp theo.

Với release, cần xác minh tag trỏ đến commit đã được phép phát hành, các kiểm tra bắt buộc gắn với đúng commit đó và artifact được tạo từ revision tương ứng. Nếu tag có thể bị di chuyển, bảo vệ quyền tạo/sửa tag và ghi lại commit SHA cùng digest artifact.

Với production deployment, cần phân biệt:

- Người có quyền kích hoạt workflow.
- Người có quyền phê duyệt deployment.
- Danh tính máy được cấp quyền triển khai.
- Người có quyền thay đổi policy môi trường hoặc danh sách approver.

Không nên để một chủ thể có thể tự thay đổi nội dung, tự phê duyệt và tự triển khai mà không có kiểm soát độc lập đối với môi trường nhạy cảm. Phê duyệt nên xác nhận một artifact theo digest, một môi trường đích và một thay đổi cụ thể. Nếu artifact hoặc đích thay đổi sau approval, cần đánh giá lại.

## 8. Cấp quyền sau khi đánh giá, không cấp trước rồi hy vọng an toàn

Một lỗi thiết kế phổ biến là cấp token hoặc secret rộng cho workflow rồi dựa vào điều kiện `if` ở các bước sau để ngăn sử dụng. Mã có thể chạy trước bước kiểm tra, action có thể truy cập biến môi trường, hoặc một bước bị cấu hình sai có thể làm lộ credential.

Thiết kế tốt hơn gồm:

1. Đặt quyền mặc định workflow ở mức thấp nhất có thể.
2. Chỉ bật quyền bổ sung trong job cần nó.
3. Đặt điều kiện chạy ở cấp job để job có đặc quyền không được khởi chạy trong sự kiện không phù hợp.
4. Chỉ đưa secret vào môi trường/job sau khi điều kiện và approval được đáp ứng.
5. Dùng credential ngắn hạn, giới hạn tài nguyên và thu hồi sau khi hoàn tất.
6. Tách runner và workspace theo mức tin cậy; không tái sử dụng dữ liệu do job không tin cậy ghi.
7. Ghi log quyết định cấp quyền và hành động thực tế.

Điều kiện ở cấp job là một lớp kiểm soát quan trọng nhưng không thay thế policy nền tảng. Branch protection, environment protection, OIDC trust policy và quyền registry cần được cấu hình ở nơi có thẩm quyền tương ứng. Khi điều kiện được lặp lại ở nhiều lớp, cần bảo đảm chúng nhất quán và không có đường kích hoạt phụ bỏ qua lớp kiểm soát chính.

## 9. Tình huống minh họa: maintainer kích hoạt workflow từ yêu cầu bên ngoài

Giả sử một contributor mở pull request và ghi comment “deploy staging”. Maintainer đăng nhập hợp lệ và muốn dùng workflow dispatch hoặc comment command để yêu cầu triển khai bản kiểm thử.

Một thiết kế không an toàn sẽ coi việc maintainer kích hoạt là đủ để chạy script lấy branch name từ pull request, checkout mã đó, đọc secret và triển khai. Trong chuỗi này, người kích hoạt là maintainer nhưng nội dung mã và branch name vẫn do contributor kiểm soát. Job có thể chạy mã chưa được kiểm tra với quyền triển khai.

Thiết kế an toàn hơn thực hiện các bước sau:

1. Workflow kiểm tra danh tính maintainer và xác nhận họ có quyền yêu cầu triển khai staging theo policy.
2. Comment hoặc input được parse theo schema cố định; chỉ chấp nhận action `deploy-staging` và định danh pull request hợp lệ.
3. Pipeline lấy metadata từ API đáng tin cậy, xác định repository và commit SHA cụ thể; không dùng chuỗi branch tùy ý làm lệnh shell.
4. Mã pull request được build/test trong runner cô lập, không có secret triển khai.
5. Artifact được tạo và lưu theo digest; kết quả kiểm tra gắn với commit SHA và run ID.
6. Job triển khai chỉ nhận artifact đã xác minh, dùng danh tính staging riêng và quyền cập nhật phạm vi hẹp.
7. Nếu yêu cầu chuyển sang production, phải đi qua gate và approval production độc lập.
8. Log ghi lại người yêu cầu, commit, digest, môi trường, approver và danh tính máy đã triển khai.

Trong tình huống này, maintainer được xác thực và có thể được ủy quyền yêu cầu một hành động. Nhưng mã, tham số và artifact vẫn được đánh giá theo nguồn gốc, tính toàn vẹn và policy trước khi được sử dụng trong ngữ cảnh có quyền.

## 10. Ghi nhận và kiểm toán quyết định tin cậy

Để điều tra khi có sự cố, cần lưu được vì sao một yêu cầu được chấp nhận và quyền nào đã được cấp. Log nên liên kết các thông tin sau:

- Event ID, loại sự kiện, thời điểm và nguồn gửi.
- Danh tính tác nhân, loại credential hoặc cơ chế xác thực ở mức metadata.
- Repository, ref, commit SHA, tag và trạng thái bảo vệ.
- Workflow file/revision, job ID, run ID và runner identity.
- Input đã được kiểm tra và quyết định authorization; tránh ghi secret hoặc dữ liệu nhạy cảm không cần thiết.
- Quyền token/role, secret reference và thời gian credential có hiệu lực.
- Security gate, kết quả scan, approval, người phê duyệt và lý do ngoại lệ.
- Artifact digest, provenance, SBOM và registry đích.
- Môi trường, danh tính triển khai, kết quả và thời điểm triển khai.

Log cần được lưu ở nơi job không thể tùy ý sửa hoặc xóa. Không ghi giá trị token, secret hoặc payload nhạy cảm vào audit log. Có thể ghi tên tham chiếu secret, danh tính truy cập, thời điểm và kết quả để hỗ trợ điều tra mà không tiết lộ credential.

Khi phát hiện yêu cầu đáng ngờ, giữ lại event ID, run ID, commit SHA, digest và log liên quan. Thu hồi token hoặc session có nguy cơ bị lộ, tạm dừng trigger đặc quyền nếu cần, kiểm tra các artifact đã tạo và xác định những môi trường đã nhận triển khai. Không chỉ dựa vào tên tài khoản trong log để kết luận chủ tài khoản là người thực hiện hành động.

## 11. Những lỗi cần tránh

| Lỗi | Rủi ro | Biện pháp kiểm soát |
|---|---|---|
| Tin mọi yêu cầu từ thành viên tổ chức | Tài khoản nội bộ bị chiếm hoặc gửi dữ liệu độc hại | Đánh giá từng event, quyền và nội dung riêng biệt |
| Dùng quyền người gửi thay cho quyền hành động | Maintainer có thể kích hoạt chức năng vượt phạm vi được phép | Authorization theo hành động, tài nguyên và môi trường |
| Pull request chạy với secret | Mã chưa được chấp thuận có thể đọc hoặc làm lộ credential | Job PR không secret, quyền thấp và runner cô lập |
| `pull_request_target` checkout và chạy mã PR | Mã từ PR chạy trong ngữ cảnh có quyền cao | Chỉ thao tác metadata; kiểm thử mã trong workflow quyền thấp |
| Workflow đặc quyền thực thi artifact từ workflow khác | Artifact không tin cậy có thể được thực thi với quyền cao | Xác minh nguồn, run ID, commit, digest; không chạy trực tiếp mã chưa xác minh |
| Dùng comment làm lệnh shell | Nội dung comment có thể gây injection | Parse cú pháp allowlist, truyền qua biến môi trường và kiểm tra quyền |
| Tin tag hoặc branch name do người dùng nhập | Tham chiếu có thể đổi hoặc chứa dữ liệu không hợp lệ | Ánh xạ đến ref được phép và ghi nhận commit SHA bất biến |
| Approval không gắn với revision | Mã thay đổi sau review vẫn có thể được phát hành | Yêu cầu review lại khi revision thay đổi; xác minh SHA trước build/deploy |
| Cấp secret ở cấp workflow | Nhiều job không cần thiết có thể truy cập secret | Secret theo job/môi trường và credential ngắn hạn |
| Chỉ ghi actor mà không ghi input và revision | Khó xác định nội dung thực sự được xử lý | Ghi event, run, commit, digest và quyết định policy |

## 12. Checklist trước khi nâng quyền cho một yêu cầu

- [ ] Danh tính tác nhân được xác thực bằng cơ chế phù hợp và có thể truy vết.
- [ ] Tác nhân được ủy quyền cho đúng hành động và tài nguyên, không chỉ có tài khoản hợp lệ.
- [ ] Loại sự kiện và nguồn kích hoạt được phân loại rõ.
- [ ] Nội dung do người dùng kiểm soát như title, body, branch, tag, comment và dispatch input được xem là dữ liệu chưa tin cậy.
- [ ] Repository, ref và commit SHA được xác định; approval gắn với đúng revision.
- [ ] Job chạy mã chưa tin cậy không nhận secret phát hành, quyền ghi registry hoặc quyền production.
- [ ] Runner, workspace và cache được tách theo mức tin cậy.
- [ ] Action, workflow dùng lại, dependency và artifact có nguồn gốc/định danh có thể xác minh.
- [ ] `pull_request_target`, `workflow_run` và trigger gián tiếp đã được rà soát đường cấp quyền.
- [ ] Input được kiểm tra schema, allowlist và ngữ nghĩa trước khi dùng trong lệnh hoặc lựa chọn tài nguyên.
- [ ] Secret và token chỉ được cấp sau khi điều kiện và approval phù hợp đạt.
- [ ] Security gate, provenance và digest được xác minh trước publish/deploy.
- [ ] Người kích hoạt, người phê duyệt và danh tính máy được phân biệt trong policy và audit.
- [ ] Log ghi đủ event, run, revision, quyền, artifact và môi trường mà không tiết lộ secret.

Một tài khoản hợp lệ chỉ chứng minh rằng một danh tính đã gửi yêu cầu qua cơ chế được chấp nhận. Mức tin cậy của yêu cầu còn phụ thuộc vào quyền cụ thể, nguồn mã, tính toàn vẹn của dữ liệu, điều kiện phê duyệt và ngữ cảnh thực thi. Khi pipeline giữ riêng các quyết định này, một tài khoản bị chiếm hoặc một đầu vào độc hại khó có thể tự biến thành quyền truy cập secret, phát hành artifact hay triển khai production.
