# Quản lý token phân tích và quyền tối thiểu

Pipeline CI thường cần thông tin xác thực để checkout mã, tải dependency, gửi kết quả phân tích lên dịch vụ chất lượng hoặc cập nhật trạng thái pull request (PR). Những thông tin này thường được cung cấp dưới dạng token, service account hoặc credential do nền tảng quản lý. Nếu cấp quyền quá rộng, lưu token trong repository hoặc để mã từ PR không đáng tin cậy truy cập secret, một thay đổi build có thể trở thành đường dẫn để lộ thông tin hoặc chiếm quyền hệ thống.

Quản lý token an toàn cần bắt đầu từ nguyên tắc quyền tối thiểu: mỗi credential chỉ có quyền cần thiết cho một nhiệm vụ, trên đúng project hoặc repository, trong khoảng thời gian cần dùng. Token dùng để gửi báo cáo phân tích không cần quyền triển khai production; token đọc source không cần quyền quản trị repository; credential dùng trong PR từ fork không được tự động chia sẻ với mã bên ngoài tổ chức.

Trong đánh giá chất lượng mã liên tục, scanner, rule, quality profile và quality gate chỉ có thể tạo ra kết quả đáng tin cậy khi pipeline được xác thực đúng cách. Token phải được lưu, truyền, luân chuyển và thu hồi có kiểm soát; quyền đọc mã, gửi kết quả, ghi trạng thái PR và quản trị cấu hình cần được phân biệt rõ.

## 1. Nhận diện các loại credential trong pipeline

Không phải mọi token trong CI đều phục vụ cùng một mục đích. Trước khi tạo credential, hãy lập danh sách tác vụ mà pipeline cần thực hiện và xác định credential tương ứng.

| Loại credential | Mục đích | Quyền thường cần cân nhắc |
|---|---|---|
| Token checkout hoặc VCS | Clone/fetch repository, submodule hoặc dữ liệu Git cần thiết | Đọc đúng repository và ref cần kiểm tra |
| Token dịch vụ phân tích | Xác thực scanner khi gửi kết quả hoặc lấy cấu hình từ dịch vụ chất lượng | Phân tích/gửi báo cáo vào đúng project; quyền đọc cấu hình chỉ khi cần |
| Token tích hợp ALM/PR | Tạo hoặc cập nhật status check, comment hay decoration trên PR | Ghi đúng loại trạng thái trên repository/PR được phép |
| Credential registry | Tải package hoặc image từ registry riêng | Đọc package/image cần thiết; quyền publish chỉ dành cho job phát hành |
| Credential hạ tầng kiểm thử | Kết nối database, service hoặc môi trường test | Quyền giới hạn trên dữ liệu và môi trường thử nghiệm |
| Token quản trị | Tạo project, thay đổi rule/profile, quản lý license hoặc user | Chỉ dùng trong tác vụ quản trị riêng, không cấp cho pipeline PR thông thường |

Một nền tảng có thể dùng cùng một cơ chế token cho nhiều tác vụ, nhưng vẫn nên phân tách credential theo mục đích và phạm vi. Nếu scanner token đồng thời có quyền quản trị project và thay đổi quality gate, việc lộ token sẽ gây tác động lớn hơn mức cần thiết cho một lần phân tích.

### Phân biệt token đọc và token ghi

Pipeline có thể cần đọc mã nguồn và gửi báo cáo, nhưng hai hành động này không nhất thiết dùng cùng quyền:

- Đọc repository: cần quyền đọc source và lịch sử Git.
- Gửi báo cáo: cần quyền tạo hoặc cập nhật kết quả phân tích trong project được chỉ định.
- Ghi trạng thái PR: cần quyền cập nhật check/status hoặc comment trên nền tảng ALM.
- Thay đổi cấu hình: cần quyền quản lý rule, profile, gate hoặc project; thường không cần cho job phân tích hằng ngày.

Không cấp quyền ghi source, merge, xóa branch hay quản trị repository cho scanner chỉ vì scanner cần upload kết quả. Hãy xác minh mô hình quyền của sản phẩm và chọn quyền hẹp nhất đáp ứng tác vụ.

## 2. Áp dụng nguyên tắc quyền tối thiểu

Quyền tối thiểu (least privilege) nghĩa là một danh tính chỉ có những quyền cần thiết để hoàn thành nhiệm vụ được giao. Khi áp dụng cho CI, cần giới hạn theo ít nhất bốn chiều:

1. **Hành động:** chỉ đọc, phân tích, ghi status, tải package hay phát hành artifact?
2. **Tài nguyên:** repository, project chất lượng, branch, môi trường hoặc registry nào?
3. **Thời gian:** credential tồn tại bao lâu, có thể cấp ngắn hạn theo job không?
4. **Ngữ cảnh thực thi:** job chạy từ nhánh tin cậy, PR nội bộ hay PR đến từ fork bên ngoài?

Ví dụ, một job phân tích PR có thể cần đọc source và gửi kết quả vào project chất lượng. Nó không cần quyền ghi vào nhánh nguồn, tạo release, đọc secret production hoặc thay đổi cấu hình tổ chức. Một job phát hành artifact có thể cần quyền publish, nhưng quyền đó nên được cấp riêng ở stage phát hành có điều kiện bảo vệ.

### Tách danh tính theo nhiệm vụ

Nên dùng danh tính dịch vụ hoặc token riêng cho các nhóm công việc có rủi ro khác nhau:

- Token phân tích CI.
- Token tích hợp PR/ALM.
- Token đọc registry.
- Credential test environment.
- Credential publish/release.
- Danh tính quản trị cấu hình.

Việc tách danh tính giúp giới hạn tác động khi một token bị lộ và cho phép thu hồi một quyền mà không làm dừng toàn bộ pipeline. Không nhất thiết phải tạo một token cho từng lệnh; hãy phân tách theo ranh giới quyền và rủi ro thực tế.

### Dùng project token hoặc service account khi phù hợp

Nếu sản phẩm hỗ trợ token giới hạn theo project hoặc service account, ưu tiên chúng cho pipeline thay vì token cá nhân có toàn bộ quyền của một kỹ sư. Danh tính dùng trong CI nên có chủ sở hữu rõ ràng, mục đích, thời hạn và quy trình thay thế.

Token cá nhân thường gắn với vòng đời của người tạo. Khi người đó chuyển nhóm hoặc rời tổ chức, pipeline có thể hỏng hoặc quyền vẫn tồn tại ngoài dự kiến. Danh tính dịch vụ được quản lý tập trung giúp việc kiểm toán và luân chuyển rõ ràng hơn. Tuy nhiên, service account vẫn phải được giới hạn quyền và giám sát như mọi credential khác.

## 3. Lưu token trong secret store của CI

Token không được đặt trực tiếp trong mã nguồn, file cấu hình build, file YAML pipeline, Dockerfile, script hoặc tài liệu. Hãy lưu chúng trong cơ chế quản lý secret của nền tảng CI hoặc secret manager được tổ chức phê duyệt.

Một secret store phù hợp thường hỗ trợ:

- Mã hóa dữ liệu khi lưu trữ và truyền tải.
- Kiểm soát người hoặc nhóm được phép tạo, đọc và cập nhật secret.
- Truyền secret vào job theo phạm vi được khai báo.
- Mask giá trị trong log ở mức nền tảng hỗ trợ.
- Audit log cho thao tác quản lý và truy cập.
- Rotation, expiry hoặc tích hợp với secret manager bên ngoài.

Masking log là lớp bảo vệ bổ sung, không phải bảo đảm tuyệt đối. Một script có thể mã hóa, cắt nhỏ hoặc biến đổi token khiến bộ lọc không nhận ra. Vì vậy, nguyên tắc chính vẫn là không in secret, không bật shell tracing ở bước nhạy cảm và không để job không tin cậy nhận secret.

### Ví dụ truyền secret vào job

Ví dụ dưới đây minh họa cách tham chiếu secret do CI quản lý. Cú pháp `${{ secrets... }}` chỉ là dạng minh họa của một số nền tảng; thay bằng cú pháp và cơ chế secret tương ứng trong môi trường thực tế.

```yaml
jobs:
  quality-analysis:
    steps:
      - name: Run analysis
        env:
          ANALYSIS_TOKEN: ${{ secrets.ANALYSIS_TOKEN }}
        run: ./gradlew qualityScan
```

Build task hoặc scanner phải được cấu hình để đọc `ANALYSIS_TOKEN` theo cơ chế được công cụ hỗ trợ. Không ghi giá trị token vào `build.gradle`, `pom.xml`, `gradle.properties` đã commit hoặc tham số được in ra log.

### Tránh truyền token qua command line nếu có lựa chọn an toàn hơn

Một số công cụ nhận token bằng tham số như `-Dtoken=...`. Tham số tiến trình có thể xuất hiện trong log debug, danh sách process hoặc thông tin chẩn đoán tùy hệ điều hành và runner. Ưu tiên biến môi trường, file secret tạm thời với quyền đọc hạn chế, stdin hoặc cơ chế credential provider chính thức nếu công cụ hỗ trợ.

Nếu buộc phải dùng tham số dòng lệnh, hãy kiểm tra tài liệu công cụ và runner, không bật echo hoặc `set -x`, tránh in command đã mở rộng biến, và xóa file tạm sau khi hoàn tất. Không giả định rằng secret store tự động bảo vệ mọi nơi token được truyền tiếp.

## 4. Giới hạn phạm vi secret theo job và môi trường

Không phải job nào trong pipeline cũng cần cùng một tập secret. Hãy cấp secret đúng lúc và đúng nơi cần dùng.

| Job | Secret có thể cần | Secret nên tránh cấp |
|---|---|---|
| Checkout source nội bộ | Token đọc repository nếu token mặc định không đủ | Token quản trị hoặc publish |
| Format/lint trên mã | Thường không cần secret | Token phân tích hoặc credential production nếu không có tác vụ upload |
| Unit test cô lập | Thường không cần credential bên ngoài | Secret production và token quản trị |
| Integration test | Credential thử nghiệm giới hạn theo môi trường | Credential truy cập dữ liệu production |
| Upload analysis | Token gửi kết quả tới project chất lượng | Quyền sửa source, merge hoặc quản trị tổ chức |
| PR decoration | Token ghi status/comment trên PR nếu cần | Quyền ghi source hoặc tạo release |
| Publish package | Token publish vào registry được chỉ định | Token scanner có quyền rộng |
| Deploy | Credential triển khai theo môi trường và phê duyệt | Token phân tích dùng chung |

Nếu một job chỉ chạy formatter hoặc unit test không cần mạng, không cấp secret cho nó. Giảm số job có thể đọc token sẽ giảm số nơi cần kiểm soát và điều tra khi có sự cố.

### Tách môi trường

Credential cho development, staging và production nên tách biệt. Một token dùng ở môi trường thử nghiệm không nên có quyền truy cập production. Nếu pipeline có stage phát hành hoặc triển khai, chỉ cấp credential sau khi các điều kiện cần thiết đã đạt và người có thẩm quyền phê duyệt theo chính sách.

## 5. Xử lý PR từ fork và mã không đáng tin cậy

PR từ fork có thể chứa mã, script build hoặc cấu hình do người ngoài repository kiểm soát. Nếu pipeline chạy các script đó trong job có secret, mã có thể đọc biến môi trường, đọc file trong workspace hoặc gửi dữ liệu ra ngoài. Đây là một rủi ro quan trọng khi bật phân tích PR tự động.

Các nguyên tắc cần áp dụng:

- Không cấp secret nhạy cảm cho job thực thi mã từ fork hoặc nguồn chưa tin cậy.
- Không chạy script, build plugin hoặc test do PR kiểm soát trong ngữ cảnh có quyền ghi repository hoặc quyền quản trị.
- Dùng quyền mặc định chỉ đọc cho bước cần lấy mã nếu nền tảng hỗ trợ.
- Tách bước thực thi mã PR khỏi bước có quyền upload báo cáo hoặc cập nhật trạng thái tin cậy.
- Dùng cơ chế phê duyệt hoặc workflow tin cậy theo hướng dẫn của nền tảng nếu cần quyền bổ sung.
- Giới hạn network egress, runner và quyền filesystem cho job xử lý mã không đáng tin cậy khi có thể.

### Không biến workflow có quyền cao thành bộ chạy mã PR

Một số nền tảng có sự kiện hoặc chế độ workflow chạy với quyền của repository đích để xử lý metadata PR. Nếu dùng loại workflow này, không checkout rồi thực thi mã của PR không tin cậy trong cùng ngữ cảnh có secret hoặc quyền ghi. Có thể xử lý metadata và cập nhật trạng thái trong một job tin cậy, còn build/test mã PR chạy trong job riêng không có secret.

Nếu cần upload kết quả phân tích từ mã fork, hãy dùng kiến trúc được nhà cung cấp hỗ trợ, chẳng hạn một bước trung gian nhận artifact đã xác minh và chỉ có quyền upload giới hạn. Không tự chuyển token bí mật qua artifact hoặc cache để nối hai job. Artifact có thể bị thay thế hoặc chứa nội dung do job không tin cậy tạo ra; cần xác minh nguồn gốc, quyền truy cập và tính toàn vẹn trước khi dùng.

### Khi scanner cần token để phân tích PR

Hãy xác định scanner cần token cho hành động nào: tải rule, đọc metadata, gửi kết quả hay cập nhật PR. Nếu token chỉ cần để upload, đừng đưa nó vào tiến trình build hoặc test thực thi mã PR. Nếu sản phẩm không hỗ trợ tách các bước này, đánh giá một cơ chế tích hợp an toàn khác hoặc giới hạn PR được phép chạy phân tích có credential.

## 6. Quyền API và quyền ghi trạng thái PR

Phân tích mã và cập nhật giao diện PR là hai hành động riêng. Token gửi báo cáo vào dịch vụ chất lượng không nhất thiết có quyền ghi check/status lên Git platform. Ngược lại, token ghi status không nhất thiết có quyền đọc toàn bộ source hoặc quản lý project phân tích.

Khi cấu hình tích hợp, xác định:

- API cần gọi và hành động cụ thể (đọc metadata, tạo check, cập nhật status, tạo comment).
- Repository hoặc organization được phép truy cập.
- Quyền read/write tối thiểu theo mô hình scope của nền tảng.
- Chủ sở hữu ứng dụng tích hợp và cách audit thao tác.
- Cách token được cấp cho CI và thời điểm hết hạn.

Nếu nền tảng hỗ trợ GitHub App, GitLab project/group access token, Azure service connection, Bitbucket repository/workspace token hoặc cơ chế tương đương, hãy chọn loại danh tính có phạm vi phù hợp và xem tài liệu quyền của đúng sản phẩm. Tên scope và quyền thay đổi theo nền tảng; không sao chép một bộ scope từ hệ thống khác.

Không cấp quyền `write` toàn tổ chức nếu chỉ cần cập nhật trạng thái trên một repository. Nếu nền tảng chỉ cung cấp quyền rộng hơn mức cần thiết, ghi nhận giới hạn, giảm số repository được cài ứng dụng và cân nhắc phương án tích hợp khác.

## 7. Không để secret rò rỉ qua log, artifact và cache

Secret có thể bị lộ ngoài source code. Những nơi thường bị bỏ sót gồm log, file cấu hình sinh ra, test report, crash dump, artifact, cache và thông tin chẩn đoán.

### Log và shell

- Không dùng `echo`, `Write-Host` hoặc lệnh tương tự để in token.
- Tránh bật `set -x`, verbose tracing hoặc debug mode ở bước có secret.
- Không in toàn bộ environment variables khi xử lý lỗi.
- Không đưa token vào URL, query string hoặc thông báo lỗi.
- Kiểm tra plugin/build task không log credential khi khởi chạy scanner.

### Artifact và cache

- Không upload file chứa token, file `.env`, credential helper hoặc cấu hình có secret.
- Không đưa secret vào cache key; cache key có thể xuất hiện trong log hoặc metadata.
- Không lưu file secret tạm trong thư mục được thu thành artifact.
- Hạn chế quyền tải artifact và đặt thời hạn lưu phù hợp.
- Kiểm tra báo cáo test và log scanner trước khi chia sẻ ra ngoài nhóm.

### Container và process

- Không bake token vào Docker image hoặc layer build.
- Không truyền secret qua build argument nếu có thể lưu trong image history hoặc cache.
- Mount secret ở thời điểm chạy với quyền đọc hạn chế.
- Xóa file tạm sau khi sử dụng và bảo đảm runner được dọn sạch.
- Tránh dùng workspace dùng chung giữa job có mức tin cậy khác nhau.

Một token bị mask trong log vẫn có thể bị đọc bởi tiến trình khác chạy cùng user hoặc cùng runner. Cần cô lập job theo mức tin cậy và dọn runner sau khi chạy, đặc biệt với self-hosted runner.

## 8. Rotation, expiry và thu hồi token

Token không nên tồn tại vô thời hạn. Rotation (luân chuyển) thay credential cũ bằng credential mới; expiry giới hạn thời gian credential còn hiệu lực; revocation thu hồi quyền sử dụng khi không còn cần hoặc khi nghi ngờ bị lộ.

Một quy trình rotation có thể gồm:

1. Xác định token, chủ sở hữu, nơi sử dụng, quyền và ngày hết hạn.
2. Tạo token mới với cùng phạm vi tối thiểu hoặc hẹp hơn.
3. Lưu token mới vào secret store và cập nhật đúng pipeline/job.
4. Chạy thử một pipeline kiểm tra để xác nhận scanner hoặc tích hợp hoạt động.
5. Thu hồi token cũ sau khi xác nhận không còn job nào sử dụng.
6. Kiểm tra log/audit để phát hiện lần sử dụng token cũ sau thời điểm chuyển đổi.
7. Cập nhật inventory và lịch rotation tiếp theo.

Không nên thu hồi token cũ trước khi cập nhật và xác minh token mới nếu điều đó làm gián đoạn pipeline đang vận hành, trừ khi token cũ bị nghi ngờ lộ và cần thu hồi khẩn cấp. Trong sự cố, ưu tiên chặn khả năng sử dụng tiếp, sau đó khôi phục pipeline bằng credential mới.

### Khi nào cần thu hồi ngay?

- Token xuất hiện trong Git history, log, artifact hoặc ticket công khai.
- Runner hoặc máy lưu token bị xâm nhập hoặc thất lạc.
- Người sở hữu token rời tổ chức và token cá nhân không còn được phép dùng.
- Token có quyền vượt quá nhu cầu hoặc bị cấp nhầm cho nguồn không tin cậy.
- Có dấu hiệu truy cập bất thường hoặc sử dụng từ môi trường lạ.
- Dự án hoặc tích hợp đã ngừng sử dụng credential.

Xóa token khỏi file hiện tại không đủ nếu nó từng được commit hoặc xuất hiện trong log. Cần thu hồi/rotate token trước, sau đó xử lý lịch sử Git và artifact theo quy trình ứng phó của tổ chức.

## 9. Ưu tiên credential ngắn hạn và cơ chế cấp tự động

Nếu nền tảng CI và dịch vụ đích hỗ trợ, credential ngắn hạn có thể giảm rủi ro so với token tĩnh tồn tại lâu dài. Ví dụ, workload identity hoặc OIDC có thể cho phép job chứng minh danh tính với dịch vụ bên ngoài và nhận credential có thời hạn.

Một luồng cấp quyền ngắn hạn thường gồm:

1. Runner nhận danh tính workload từ CI provider.
2. Runner gửi token định danh có chữ ký đến identity provider được cấu hình.
3. Dịch vụ xác minh issuer, audience, repository, branch, environment hoặc claim được yêu cầu.
4. Dịch vụ cấp credential ngắn hạn với quyền giới hạn.
5. Job dùng credential trong thời gian cần thiết; credential hết hạn sau đó.

OIDC không tự động làm mọi kết nối an toàn. Trust policy phải giới hạn đúng tổ chức, repository, branch, workflow và audience. Nếu policy chấp nhận mọi repository hoặc mọi branch, một job không đáng tin cậy vẫn có thể lấy credential. Không phải mọi scanner hoặc dịch vụ chất lượng đều hỗ trợ workload identity; hãy xác minh khả năng tương thích.

Nếu phải dùng token tĩnh, hãy giới hạn scope, đặt expiry nếu có, lưu trong secret store, theo dõi ngày rotation và không chia sẻ giữa nhiều môi trường hoặc mục đích khác nhau.

## 10. Kiểm tra quyền và hành vi khi token không hợp lệ

Một pipeline an toàn cần kiểm tra cả trường hợp token hoạt động và trường hợp token thiếu, hết hạn hoặc không đủ quyền.

Các tình huống nên thử trong môi trường kiểm thử:

- Token không tồn tại: job phải báo thiếu cấu hình mà không in secret.
- Token hết hạn hoặc bị thu hồi: scanner trả lỗi xác thực rõ ràng và không công bố gate đạt.
- Token chỉ có quyền đọc: upload report hoặc cập nhật status phải thất bại có kiểm soát.
- Token bị giới hạn sai project: không thể ghi báo cáo vào project khác.
- Token PR chỉ có quyền ghi status: không thể ghi source hoặc thay đổi cấu hình repository.
- Secret không được cấp cho fork PR: workflow vẫn chạy các kiểm tra an toàn không cần secret và thể hiện rõ bước bị bỏ qua.

Không nên biến lỗi xác thực thành cảnh báo không chặn rồi tiếp tục như thể phân tích đã hoàn tất. Nếu scanner không upload được kết quả, trạng thái đúng là analysis incomplete hoặc failed theo quy ước dự án. Quality gate chưa có dữ liệu không được xem là passed.

### Phân biệt lỗi xác thực và lỗi phân tích

| Trạng thái | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Authentication failed | Token sai, hết hạn, bị thu hồi hoặc không được truyền | Kiểm tra secret reference và trạng thái credential mà không in giá trị |
| Authorization denied | Token hợp lệ nhưng thiếu scope hoặc tài nguyên không được cấp | Xác minh quyền cần thiết và thu hẹp phạm vi đúng project |
| Project not found/access denied | Project key sai hoặc token không có quyền trên project | Kiểm tra mapping và project binding |
| Upload failed | Kết nối, quota, dịch vụ đích hoặc API lỗi | Lưu log đã loại secret, thử lại theo chính sách và không giả định gate đạt |
| Analysis incomplete | Scanner không hoàn tất hoặc báo cáo thiếu | Khắc phục nguyên nhân và chạy lại trên cùng commit |
| Quality gate failed | Phân tích hoàn tất nhưng điều kiện chất lượng không đạt | Xem finding và metric; không sửa quyền token để vượt gate |

## 11. Audit và inventory credential

Một tổ chức có nhiều repository thường có nhiều token, ứng dụng tích hợp và service account. Nếu không có inventory, khó biết credential nào còn được sử dụng, ai chịu trách nhiệm và cần thu hồi ở đâu.

Inventory nên ghi metadata, không ghi giá trị token:

| Trường | Ví dụ thông tin cần lưu |
|---|---|
| Credential ID | Tên secret hoặc định danh trong secret manager |
| Mục đích | Upload analysis, checkout source, PR status hoặc registry read |
| Chủ sở hữu | Nhóm chịu trách nhiệm và liên hệ vận hành |
| Hệ thống đích | Repository, project chất lượng, registry hoặc môi trường |
| Scope/quyền | Các hành động và tài nguyên được phép |
| Nguồn cấp | CI secret store, secret manager hoặc OIDC trust |
| Thời hạn | Ngày tạo, expiry và kỳ rotation |
| Vị trí sử dụng | Pipeline/job hoặc environment được phép tham chiếu |
| Audit | Ngày kiểm tra quyền gần nhất và lịch sử thay đổi |
| Trạng thái | Active, rotation pending, revoked hoặc retired |

Audit log nên giúp xác định ai tạo, cập nhật, đọc hoặc thu hồi credential nếu nền tảng hỗ trợ. Không ghi giá trị token vào inventory hoặc ticket. Định kỳ rà soát token không còn được sử dụng, quyền dư thừa và secret được chia sẻ qua nhiều repository.

## 12. Ví dụ: cấu hình scanner với token giới hạn

Giả sử một dự án Java dùng Gradle và cần gửi kết quả phân tích lên dịch vụ chất lượng. Cách tổ chức nên bảo đảm token chỉ có quyền phân tích trên project được chỉ định và được lấy từ secret store của CI.

Ví dụ pipeline khái niệm:

```yaml
jobs:
  static-analysis:
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: checkout-action

      - name: Run tests and analysis
        env:
          ANALYSIS_TOKEN: ${{ secrets.QUALITY_ANALYSIS_TOKEN }}
        run: |
          ./gradlew test jacocoTestReport
          ./gradlew qualityScan
```

Tên action, permission và cú pháp secret là minh họa; cần thay bằng cơ chế của nền tảng CI và scanner thực tế. `qualityScan` phải được cấu hình đọc token từ môi trường hoặc credential provider được hỗ trợ. Nếu scanner yêu cầu token ở tham số khác, không in command sau khi mở rộng biến.

Một thiết kế tốt hơn có thể tách test khỏi upload analysis:

- Job test chạy mã PR trong môi trường không có token phân tích.
- Job upload chỉ chạy trong ngữ cảnh tin cậy, nhận artifact đã được xác minh và có token giới hạn để gửi kết quả.
- Job cập nhật PR status dùng một credential khác, chỉ có quyền ghi check/status nếu cần.

Việc tách này cần phù hợp với cách scanner hoạt động và bảo đảm artifact không bị thay thế bởi job không tin cậy. Nếu không thể tách an toàn, hãy dùng cơ chế PR integration chính thức hoặc hạn chế cấp token theo chính sách tổ chức.

## 13. Checklist quản lý token và quyền tối thiểu

- [ ] Đã lập danh sách token và credential theo từng tác vụ của pipeline.
- [ ] Mỗi token có chủ sở hữu, mục đích, tài nguyên và thời hạn rõ ràng.
- [ ] Token phân tích chỉ có quyền cần thiết trên project tương ứng.
- [ ] Quyền đọc source, gửi report, ghi PR status và quản trị được tách riêng khi có thể.
- [ ] Dùng service account hoặc project token thay token cá nhân khi sản phẩm hỗ trợ.
- [ ] Secret được lưu trong secret store; không xuất hiện trong source, build file hoặc log.
- [ ] Chỉ job cần thiết mới nhận secret; job lint/test không cần credential thì không được cấp.
- [ ] PR từ fork hoặc mã không tin cậy không thể đọc secret hoặc dùng quyền ghi.
- [ ] Không truyền token qua command line, URL, artifact hoặc cache nếu có phương thức an toàn hơn.
- [ ] Shell tracing, debug log và environment dump được kiểm soát ở bước nhạy cảm.
- [ ] Credential tách theo môi trường development, staging và production.
- [ ] Có quy trình expiry, rotation, revocation và xử lý sự cố khi token lộ.
- [ ] Đã xem xét OIDC/workload identity hoặc credential ngắn hạn nếu được hỗ trợ.
- [ ] Có kiểm tra lỗi thiếu token, hết hạn và thiếu quyền; analysis incomplete không bị coi là gate passed.
- [ ] Inventory và audit log được cập nhật mà không lưu giá trị token.

Quản lý token phân tích và quyền tối thiểu giúp pipeline thực hiện đúng nhiệm vụ mà không mở rộng quyền truy cập ngoài nhu cầu. Khi credential được phân tách theo tác vụ, lưu trong secret store, giới hạn theo repository/project và không cấp cho mã không tin cậy, nhóm giảm nguy cơ rò rỉ và giới hạn tác động khi có sự cố. Rotation, audit và kiểm tra lỗi xác thực hoàn thiện vòng kiểm soát để đánh giá chất lượng mã liên tục hoạt động an toàn và có thể truy vết.
