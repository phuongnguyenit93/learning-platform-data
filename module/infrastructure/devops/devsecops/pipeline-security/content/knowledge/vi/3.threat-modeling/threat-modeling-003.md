# Nguy cơ sửa tệp pipeline để thay đổi hành vi hoặc lấy quyền

Trong `DEVSECOPS_PIPELINE_SECURITY`, tệp pipeline là một phần của mặt phẳng điều khiển bảo mật. Workflow YAML, script build, file cấu hình triển khai và tham chiếu tới action hoặc plugin quyết định mã nào được chạy, điều kiện nào được bỏ qua, runner nào được sử dụng và credential nào có thể được cấp. Vì vậy, một thay đổi nhỏ trong các tệp này có thể làm thay đổi toàn bộ mức độ tin cậy của pipeline dù mã ứng dụng không thay đổi.

Mô hình đe dọa cần xem việc sửa tệp pipeline là một con đường tấn công độc lập. Kẻ tấn công có thể tìm cách đưa thay đổi độc hại vào nhánh được tin cậy, khiến workflow chạy trong ngữ cảnh đặc quyền, lấy secret, bỏ qua security gate, thay thế artifact hoặc triển khai nội dung không được phê duyệt. Mục tiêu của phân tích là xác định ai có thể thay đổi hành vi pipeline, đường thay đổi đi qua đâu, quyền nào có thể bị tác động và kiểm soát nào ngăn hoặc phát hiện được hành vi đó.

## 1. Phạm vi và tài sản cần bảo vệ

Không giới hạn việc khảo sát ở thư mục workflow. Cần đưa vào phạm vi mọi tệp hoặc nguồn cấu hình có thể tác động tới quyết định thực thi hay quyền hạn của pipeline:

| Tài sản | Ví dụ | Tác động nếu bị sửa trái phép |
|---|---|---|
| Định nghĩa workflow | Workflow YAML, pipeline definition, trigger, job, step và điều kiện phụ thuộc | Chạy job ngoài dự kiến, bỏ qua bước kiểm tra hoặc kích hoạt hành động đặc quyền sai thời điểm. |
| Script và cấu hình build | Makefile, shell script, build file, Dockerfile, build arguments | Thực thi lệnh không được review, thay đổi nội dung artifact hoặc đọc dữ liệu trong môi trường build. |
| Cấu hình kiểm tra | Quy tắc test, SAST, dependency scan, secret scan và ngưỡng severity | Làm kiểm tra không chạy, không bắt lỗi hoặc trả kết quả có vẻ đạt dù điều kiện chưa được đáp ứng. |
| Cấu hình quyền và danh tính | Permission block, service account, OIDC trust policy, environment mapping | Cấp quyền ghi repository, registry hoặc cloud rộng hơn nhu cầu. |
| Tham chiếu thành phần bên ngoài | Action, plugin, reusable workflow, container image và script tải từ xa | Đưa mã bên ngoài vào miền thực thi hoặc thay đổi hành vi khi tham chiếu trôi nổi. |
| Cấu hình phát hành và triển khai | Release manifest, deploy script, chart, IaC và policy | Đẩy sai artifact, thay đổi môi trường đích hoặc mở rộng phạm vi triển khai. |
| Bằng chứng và nhật ký | Cấu hình audit, báo cáo gate, attestation và kết quả job | Làm mất khả năng truy vết, che giấu thay đổi hoặc khiến quyết định phát hành thiếu căn cứ. |

Tài sản cần bảo vệ không chỉ là tính toàn vẹn của tệp. Hãy xác định cả tính bí mật của secret, tính sẵn sàng của pipeline, tính toàn vẹn của artifact, danh tính người phê duyệt và trạng thái mong muốn của hệ thống đích. Một workflow bị sửa có thể tác động đồng thời tới nhiều tài sản này.

## 2. Tác nhân, động cơ và điểm xâm nhập

Các tác nhân có thể là người ngoài gửi pull request, tài khoản nhà phát triển bị chiếm quyền, người có quyền ghi repository nhưng thiếu ý định hoặc năng lực review phù hợp, maintainer của action/plugin bên ngoài, hoặc tài khoản tự động bị lộ. Không nên mặc định mọi người có quyền merge đều có quyền thay đổi cơ chế phát hành.

Các điểm xâm nhập thường gặp gồm:

- Pull request từ fork hoặc nhánh do người đóng góp kiểm soát, trong đó thay đổi cả mã ứng dụng và workflow.
- Commit trực tiếp vào nhánh phát triển hoặc nhánh phát hành do bảo vệ nhánh và review chưa đầy đủ.
- Thay đổi script, build file, container build context hoặc file cấu hình được workflow gọi gián tiếp.
- Cập nhật action, plugin, reusable workflow, image hoặc dependency của công cụ pipeline.
- Tham số đầu vào từ webhook, issue, pull request title/body, tag, branch name hoặc metadata bên ngoài được ghép vào lệnh shell hay biểu thức điều kiện.
- Tài khoản bot, token tự động hoặc quy trình đồng bộ mã có quyền ghi rộng.
- Cấu hình môi trường, secret mapping hoặc trust policy được quản lý ngoài repository nhưng có thể thay đổi độc lập.

Phân tích cần ghi nhận cả thay đổi trực tiếp và thay đổi gián tiếp. Ví dụ, một workflow có thể không đổi nhưng script mà workflow gọi đã bị sửa; một file workflow có thể không đổi nhưng action tham chiếu theo tag đã được cập nhật ở nguồn bên ngoài.

## 3. Mô hình luồng tin cậy

Sơ đồ sau cho thấy cách thay đổi từ repository có thể ảnh hưởng đến quyền và hệ thống đích. Các điểm kiểm soát phải bảo vệ cả đường đưa thay đổi vào lẫn lúc workflow thực thi thay đổi đó.

```mermaid
flowchart TD
    Actor[Người đóng góp / tài khoản bị chiếm quyền] --> Change[Pull request hoặc commit]
    Change --> Review[Review và bảo vệ nhánh]
    Review --> Repo[Repository: workflow, script, cấu hình]
    Repo --> Event[Trigger và bộ điều phối]
    Event --> Runner[Runner thực thi]
    Runner --> Secret[Token và secret được cấp]
    Runner --> Gate[Build, test, scan và security gate]
    Runner --> Artifact[Artifact và provenance]
    Gate --> Decision[Quyết định phát hành]
    Artifact --> Decision
    Decision --> Publish[Publish / deploy]
    Publish --> Target[Registry và hệ thống đích]
    Repo -.-> Audit[Audit log và bằng chứng]
    Event -.-> Audit
    Runner -.-> Audit
    Decision -.-> Audit
```

Ở mỗi mũi tên, hãy hỏi dữ liệu hoặc quyền nào được chuyển giao, bên nào kiểm soát đầu vào, bên nhận xác minh bằng cách nào và có bằng chứng gì để điều tra. Review một pull request là một kiểm soát đầu vào; kiểm tra quyền và nguồn sự kiện khi workflow chạy là kiểm soát thực thi; xác minh artifact trước khi triển khai là kiểm soát đầu ra. Các lớp này bổ trợ cho nhau.

## 4. Các kịch bản đe dọa tiêu biểu

| Kịch bản | Cách hành vi pipeline bị thay đổi | Hậu quả có thể xảy ra | Kiểm soát trọng tâm |
|---|---|---|---|
| Bỏ qua security gate | Sửa điều kiện job, loại bỏ bước scan, làm gate không bắt buộc hoặc biến lỗi scanner thành trạng thái thành công. | Mã có lỗ hổng hoặc dependency rủi ro được phát hành. | Review bắt buộc cho cấu hình CI; policy gate được bảo vệ độc lập; kiểm tra trạng thái bắt buộc ở phía phát hành. |
| Lấy secret qua job | Thêm bước đọc biến môi trường, thay đổi quyền token hoặc chạy script không tin cậy trong job có secret. | Lộ token, khóa ký, credential registry hoặc thông tin truy cập cloud. | Không cấp secret cho job không tin cậy; quyền theo job; credential ngắn hạn; cách ly runner; giám sát truy cập secret. |
| Leo thang quyền | Thay permission, runner label, environment hoặc trust condition để job nhận quyền ghi/deploy. | Ghi repository, phát hành package hoặc thay đổi tài nguyên ngoài phạm vi. | Quyền tối thiểu; review hai người; policy ngoài workflow; ràng buộc danh tính liên kết theo repository/ref/workflow. |
| Thực thi mã từ đầu vào | Đưa dữ liệu pull request hoặc webhook vào shell, expression hoặc đường dẫn được thực thi. | Command injection, chạy mã ngoài dự kiến trong runner. | Tránh nội suy dữ liệu không tin cậy vào lệnh; truyền qua input an toàn; xác thực và mã hóa dữ liệu; chạy trong sandbox. |
| Thay thế thành phần pipeline | Đổi action/plugin/image hoặc reusable workflow sang phiên bản không được xác minh. | Mã độc bên ngoài chạy với quyền của job. | Ghim phiên bản bất biến hoặc digest; xác minh nguồn; review cập nhật; danh mục thành phần được phép. |
| Làm sai lệch artifact | Sửa lệnh build, nguồn tải, bước đóng gói hoặc đường dẫn artifact. | Artifact không tương ứng commit đã review hoặc bị cấy nội dung. | Build có thể tái lập khi phù hợp; digest; provenance; kiểm tra artifact ở phía publish/deploy. |
| Che giấu bằng chứng | Thay đổi bước upload log, báo cáo hoặc attestation; xóa dấu vết trong workspace. | Không thể chứng minh điều gì đã chạy hoặc ai đã phát hành. | Log tập trung; quyền ghi append-only; audit cấu hình; đối chiếu log giữa repository, orchestrator và đích. |

### Kịch bản A: pull request thay đổi workflow

Một pull request thêm bước mới vào workflow kiểm tra và thay đổi quyền token. Nếu người review chỉ xem phần mã ứng dụng, thay đổi workflow có thể được merge mà không được nhận diện. Khi workflow chạy, bước mới nhận quyền của job và có thể truy cập tài nguyên vốn dành cho pipeline tin cậy.

Phân tích cần xác định: ai được sửa workflow; ai review thay đổi; thay đổi có kích hoạt trên fork hay không; token và secret nào xuất hiện trong job; runner có quyền mạng gì; và hành động nào có thể được thực hiện bằng credential đó. Kiểm soát phù hợp gồm bảo vệ đường dẫn workflow bằng CODEOWNERS hoặc cơ chế tương đương, review độc lập, quyền mặc định chỉ đọc, không cấp secret cho pull request không tin cậy và runner cách ly.

### Kịch bản B: thay đổi script được workflow gọi

Workflow có thể chỉ gọi `./ci/build.sh`, trong khi script này nằm ở thư mục khác. Một pull request thay đổi script để tải thêm công cụ, thay đổi đầu ra hoặc thực hiện lệnh ngoài dự kiến. Người review chỉ nhìn workflow sẽ không thấy thay đổi quyền thực thi này.

Hãy truy vết toàn bộ chuỗi phụ thuộc từ workflow đến script, file cấu hình, container image và công cụ được gọi. Review phải bao phủ các tệp có ảnh hưởng tới build/deploy; runner phải giới hạn mạng và quyền; artifact đầu ra cần được xác định bằng digest và gắn với commit đã kiểm tra.

### Kịch bản C: điều kiện phát hành bị nới lỏng

Một thay đổi cấu hình khiến job publish chạy trên mọi nhánh hoặc bỏ qua kết quả scan khi scanner không phản hồi. Pipeline vẫn có thể hoàn tất và tạo cảm giác quy trình đã thành công, nhưng điều kiện phát hành đã bị suy yếu.

Các điều kiện quan trọng nên được kiểm tra tại ranh giới có quyền phát hành, sử dụng chính sách được quản lý độc lập khi nền tảng hỗ trợ. Kết quả thiếu hoặc lỗi phải được xử lý theo nguyên tắc fail closed đối với hành động đặc quyền, trừ khi có ngoại lệ được phê duyệt, giới hạn thời gian và ghi lại đầy đủ.

### Kịch bản D: tham chiếu action hoặc workflow bên ngoài bị thay đổi

Một tệp pipeline có thể giữ nguyên dòng tham chiếu dạng tag nhưng nội dung tại tag đó thay đổi. Khi workflow gọi thành phần bên ngoài, mã mới có thể chạy với token và secret của job. Đây là rủi ro chuỗi cung ứng xuất phát từ cấu hình pipeline.

Ghim action, reusable workflow và image vào phiên bản bất biến hoặc digest đã xác minh; kiểm tra nguồn phát hành và quyền của thành phần; cập nhật qua quy trình review có kiểm soát. Chỉ dùng thành phần cần thiết và hạn chế quyền mà job cấp cho chúng.

## 5. Phân tích theo STRIDE

STRIDE là cách phân loại mối đe dọa để tránh bỏ sót nhóm rủi ro. Khi áp dụng cho tệp pipeline, hãy gắn từng loại với tài sản, điểm xâm nhập và kiểm soát cụ thể.

| Nhóm | Ví dụ trong pipeline | Câu hỏi đánh giá |
|---|---|---|
| Spoofing – giả mạo | Commit, tag, webhook hoặc danh tính workflow bị giả mạo; job giả làm nguồn được tin cậy. | Hệ thống xác minh danh tính và nguồn sự kiện bằng cơ chế nào? |
| Tampering – sửa đổi | Workflow, script, gate, artifact hoặc cấu hình deploy bị thay đổi. | Thay đổi được review, phát hiện và xác minh tính toàn vẹn ra sao? |
| Repudiation – chối bỏ | Người thay đổi phủ nhận commit hoặc hành động phát hành; log thiếu liên kết. | Có thể truy vết người yêu cầu, người duyệt, commit, run và digest không? |
| Information disclosure – lộ thông tin | Secret bị đọc từ job hoặc ghi vào log/artifact. | Job nào nhìn thấy secret? Dữ liệu log được che và kiểm soát truy cập thế nào? |
| Denial of service – từ chối dịch vụ | Workflow bị sửa để tạo vòng lặp, tiêu thụ runner hoặc chặn phát hành. | Có giới hạn concurrency, thời gian, quota và cơ chế dừng an toàn không? |
| Elevation of privilege – leo thang đặc quyền | Job kiểm tra nhận quyền publish/deploy hoặc token ghi rộng. | Quyền được cấp theo job, môi trường và danh tính nào? Ai có thể thay đổi chính sách cấp quyền? |

STRIDE giúp phân loại, nhưng không thay thế phân tích đường tấn công. Một thay đổi workflow có thể đồng thời là Tampering, dẫn tới Information disclosure và Elevation of privilege. Cần ghi nhận chuỗi sự kiện và tác động cuối cùng thay vì ép mỗi kịch bản vào một nhãn duy nhất.

## 6. Quy trình lập mô hình đe dọa cho tệp pipeline

Thực hiện theo các bước sau khi đánh giá một repository hoặc một hệ thống CI/CD:

1. **Xác định phạm vi.** Liệt kê workflow, script được gọi, cấu hình build/deploy, action/plugin, runner, secret, artifact store và môi trường đích. Ghi rõ thành phần nằm trong repository và thành phần được quản lý bên ngoài.
2. **Xác định tài sản và chủ sở hữu.** Với mỗi tệp quan trọng, xác định ai có quyền sửa, ai review, ai phê duyệt và hệ thống nào thực thi nội dung đó. Đánh dấu tài sản có thể phát hành hoặc cấp quyền.
3. **Vẽ luồng dữ liệu và danh tính.** Theo dõi pull request, commit, webhook, tham số, token, secret, cache, artifact, provenance và quyết định deploy. Đánh dấu mọi điểm mà dữ liệu chưa tin cậy đi vào job có quyền.
4. **Xác định tác nhân và giả định tin cậy.** Xem xét người ngoài, tài khoản bị chiếm quyền, bot, maintainer bên thứ ba và lỗi cấu hình. Ghi rõ giả định như “chỉ nhánh protected được publish” và xác minh giả định đó ở nơi thực thi.
5. **Lập kịch bản tấn công.** Với mỗi điểm xâm nhập, mô tả điều kiện cần, hành động của kẻ tấn công, quyền có thể đạt được, tài sản bị tác động và bằng chứng có thể quan sát. Bao gồm thay đổi trực tiếp lẫn thay đổi qua script hoặc dependency.
6. **Đánh giá rủi ro.** Ước lượng khả năng khai thác, mức quyền có thể đạt, phạm vi ảnh hưởng và mức độ phát hiện. Ưu tiên kịch bản có thể lấy secret, bỏ gate, thay artifact hoặc triển khai production.
7. **Chọn kiểm soát và người chịu trách nhiệm.** Ghép mỗi rủi ro với kiểm soát phòng ngừa, phát hiện và ứng phó; chỉ định chủ sở hữu cùng bằng chứng xác minh. Tránh ghi một kiểm soát chung như “review code” nếu chưa nêu đường dẫn và loại thay đổi cần review.
8. **Kiểm chứng và cập nhật.** Thử các tình huống an toàn trong môi trường thử nghiệm, xác nhận gate từ chối đúng, kiểm tra log và cập nhật mô hình khi workflow, runner, quyền hoặc thành phần bên ngoài thay đổi.

Một bảng ghi nhận rủi ro tối thiểu có thể dùng cấu trúc sau:

| Trường | Nội dung cần ghi |
|---|---|
| ID / kịch bản | Mã định danh và mô tả ngắn về thay đổi pipeline bị lạm dụng. |
| Tài sản / điểm vào | Tệp, secret, runner, artifact hoặc môi trường liên quan; nguồn đưa thay đổi vào. |
| Tác nhân / điều kiện | Ai có thể thực hiện, cần quyền hoặc điều kiện gì. |
| Đường tấn công | Các bước từ thay đổi tới hành động hoặc tài sản bị tác động. |
| Tác động | Lộ secret, thay artifact, bỏ gate, publish trái phép, deploy hoặc gián đoạn dịch vụ. |
| Kiểm soát | Phòng ngừa, phát hiện, ứng phó và người chịu trách nhiệm. |
| Bằng chứng | Review record, policy result, audit event, run ID, commit, digest và kết quả kiểm tra. |
| Rủi ro còn lại | Điều kiện chưa được xử lý, mức ưu tiên và thời hạn khắc phục. |

## 7. Kiểm soát phòng ngừa, phát hiện và ứng phó

### Phòng ngừa thay đổi trái phép

- Bảo vệ nhánh phát hành, yêu cầu review độc lập và cấm force push hoặc merge trực tiếp theo chính sách.
- Dùng CODEOWNERS hoặc cơ chế tương đương cho workflow, script build, cấu hình deploy, policy và file quản lý dependency của pipeline.
- Yêu cầu review lại khi có thay đổi trong đường dẫn nhạy cảm; không cho phép người tạo thay đổi tự phê duyệt thay đổi của mình nếu chính sách yêu cầu độc lập.
- Giới hạn quyền ghi repository, quyền quản trị branch protection và quyền thay đổi secret/environment.
- Ghim action, reusable workflow, image và công cụ bên ngoài vào phiên bản bất biến hoặc digest đã xác minh.
- Tách quyền kiểm tra khỏi quyền publish/deploy; không cấp secret đặc quyền cho workflow xử lý mã chưa tin cậy.

### Phát hiện thay đổi và hành vi bất thường

- Theo dõi thay đổi trong thư mục workflow, script build, cấu hình scanner, quyền job và deployment manifest.
- Cảnh báo khi permission, runner group, environment, trigger hoặc tham chiếu thành phần bên ngoài thay đổi.
- Đối chiếu lịch sử repository với cấu hình thực tế của orchestrator và policy bên ngoài.
- Lưu log tập trung về người thay đổi, người review, commit, workflow run, danh tính runner, secret access event nếu nền tảng hỗ trợ và digest artifact.
- Kiểm tra định kỳ workflow không còn dùng, action không được phép, quyền dư thừa và runner có thể được job không tin cậy truy cập.

### Ứng phó khi phát hiện tệp pipeline bị sửa trái phép

1. Dừng hoặc vô hiệu hóa workflow/job có nguy cơ phát hành; khóa quyền publish/deploy liên quan theo quy trình ứng phó.
2. Bảo toàn commit, pull request, workflow run, log runner, audit event, artifact và provenance để phục vụ điều tra.
3. Xác định secret, token và danh tính nào có thể đã bị truy cập; thu hồi hoặc xoay vòng credential bị ảnh hưởng.
4. Xác minh artifact đã tạo hoặc triển khai trong khoảng thời gian nghi vấn; cô lập hoặc rollback theo quy trình vận hành.
5. Khôi phục tệp từ phiên bản đã xác minh, review lại toàn bộ chuỗi script và thành phần phụ thuộc, sau đó kiểm tra security gate.
6. Chỉ mở lại quyền phát hành khi chủ sở hữu xác nhận nguyên nhân đã được xử lý và có bằng chứng kiểm chứng.

Việc rollback tệp workflow không tự thu hồi token đã lộ và cũng không làm artifact đã phát hành trở nên đáng tin cậy. Phản ứng phải bao phủ cả cấu hình, credential, artifact và trạng thái hệ thống đích.

## 8. Ví dụ về kiểm soát thay đổi workflow

Giả sử repository có các thư mục `ci/`, `scripts/build/` và `deploy/`. Nhóm có thể thiết lập chính sách review riêng cho các đường dẫn này, yêu cầu ít nhất một reviewer có trách nhiệm về pipeline, đồng thời áp dụng kiểm tra tự động để phát hiện thay đổi quyền hoặc tham chiếu action không được ghim.

Ví dụ cấu hình dưới đây chỉ minh họa ý tưởng kiểm soát quyền sở hữu tệp; cú pháp phải điều chỉnh theo nền tảng quản lý mã nguồn:

```text
# Quy tắc sở hữu minh họa
/.github/workflows/       @platform-security
/ci/                      @build-platform
/scripts/build/           @build-platform
/deploy/                  @release-engineering
/security/pipeline-policy/ @security-engineering
```

Quy tắc sở hữu chỉ có tác dụng khi nền tảng thực thi yêu cầu review tương ứng và quyền quản trị không thể tùy tiện bỏ qua. Cần kiểm tra cả thay đổi tới chính file quy tắc sở hữu, branch protection và nhóm reviewer. Nếu cùng một người có thể sửa policy, tắt yêu cầu review và merge thay đổi, ranh giới kiểm soát vẫn có thể bị vượt qua.

Một kiểm tra tự động có thể phát hiện các dấu hiệu như quyền ghi mới, trigger mới, job deploy được thêm, action dùng tag trôi nổi hoặc security scan bị loại bỏ. Kết quả kiểm tra cần được áp dụng như required status check và có chủ sở hữu; chỉ tạo cảnh báo không đủ nếu pipeline vẫn cho phép publish.

## 9. Tiêu chí xác nhận mô hình đe dọa

Mô hình được xem là có thể sử dụng khi nhóm trả lời được các câu hỏi sau và có bằng chứng tương ứng:

- [ ] Đã liệt kê toàn bộ workflow, script, cấu hình và thành phần bên ngoài có thể thay đổi hành vi pipeline.
- [ ] Đã xác định ai có thể sửa, review, phê duyệt và thay đổi chính sách bảo vệ các tệp đó.
- [ ] Đã mô tả đường đi từ pull request/commit tới runner, secret, artifact và hệ thống đích.
- [ ] Đã phân tích nguy cơ bỏ gate, lấy secret, leo thang quyền, thay artifact và che giấu bằng chứng.
- [ ] Job xử lý đầu vào chưa tin cậy không nhận quyền phát hành hoặc credential production.
- [ ] Thay đổi workflow và script nhạy cảm có review bắt buộc và kiểm tra độc lập.
- [ ] Điều kiện phát hành được xác minh tại phía job có quyền, gắn với nguồn và digest artifact.
- [ ] Thành phần pipeline bên ngoài được ghim và kiểm tra nguồn gốc.
- [ ] Log có thể nối người thay đổi, người duyệt, commit, lần chạy, danh tính thực thi và artifact.
- [ ] Có quy trình dừng pipeline, thu hồi credential, xác minh artifact và khôi phục sau sự cố.

Mô hình đe dọa cần được cập nhật khi thêm workflow, runner, quyền, trigger, thành phần bên ngoài hoặc môi trường triển khai. Việc sửa tệp pipeline là thay đổi đối với cơ chế thực thi và ranh giới quyền hạn; do đó, mỗi thay đổi nhạy cảm cần được review, kiểm chứng và lưu bằng chứng tương xứng với tác động của nó.
