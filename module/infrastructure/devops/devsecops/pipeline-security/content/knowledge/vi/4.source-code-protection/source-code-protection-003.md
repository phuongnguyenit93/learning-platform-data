# Yêu cầu xem xét thay đổi đối với tệp pipeline và script thực thi

Trong `DEVSECOPS_PIPELINE_SECURITY`, thay đổi đối với workflow, script build hoặc cấu hình triển khai có thể thay đổi mã nào được thực thi, quyền nào được cấp và artifact nào được phát hành. Vì vậy, quy trình review phải xem các tệp này là thành phần bảo mật quan trọng của hệ thống. Một pull request chỉ thay đổi vài dòng YAML hoặc shell vẫn có thể mở rộng quyền của runner, làm mất security gate, đưa secret vào log hoặc cho phép triển khai từ nguồn chưa được xác minh.

Yêu cầu xem xét cần xác định rõ **tệp nào cần người có chuyên môn phê duyệt, ai có quyền phê duyệt, những nội dung nào phải được kiểm tra và bằng chứng nào chứng minh quy trình đã được thực hiện**. Review phải gắn với đúng phiên bản thay đổi cuối cùng và được thực thi bởi nền tảng quản lý mã nguồn hoặc policy có kiểm soát. Nhãn “approved” hay lời xác nhận trong phần mô tả pull request không tự chứng minh rằng các điều kiện bảo mật đã được đáp ứng.

## 1. Xác định phạm vi tệp cần review đặc biệt

Không chỉ các file có tên workflow mới ảnh hưởng tới pipeline. Hãy lập danh mục toàn bộ tệp trực tiếp hoặc gián tiếp điều khiển hành vi thực thi, quyền, kiểm tra và phát hành.

| Nhóm tệp | Ví dụ | Vì sao cần review chuyên môn |
|---|---|---|
| Định nghĩa pipeline | Workflow YAML, pipeline definition, job/step, trigger và điều kiện | Có thể thay đổi sự kiện kích hoạt, thứ tự job, runner được chọn và hành động được thực thi. |
| Script được pipeline gọi | Shell, PowerShell, Python, Makefile, task runner và script đóng gói | Có thể thực thi lệnh, xử lý đầu vào, đọc biến môi trường hoặc thay đổi artifact. |
| Cấu hình build và container | Dockerfile, build arguments, build context, cấu hình builder và toolchain | Có thể thay đổi nguồn tải, lệnh build, quyền build và nội dung image. |
| Cấu hình kiểm tra | SAST, DAST, dependency scan, secret scan, test, policy và ngưỡng severity | Có thể làm kiểm tra không chạy, thay đổi ngưỡng hoặc khiến lỗi bị coi là thành công. |
| Thành phần pipeline bên ngoài | Action, plugin, reusable workflow, container image và script tải từ xa | Có thể đưa mã mới vào runner với quyền của job. |
| Quyền và danh tính | Permission block, service account, OIDC trust policy, runner group và environment mapping | Có thể mở rộng quyền đọc/ghi, truy cập secret hoặc triển khai. |
| Phát hành và triển khai | Release script, manifest, Helm chart, Terraform, Kubernetes YAML và deploy policy | Có thể thay artifact, môi trường, tài nguyên hoặc phạm vi thay đổi production. |
| Bằng chứng và ngoại lệ | Security gate policy, allowlist, suppression file, waiver và cấu hình audit | Có thể bỏ qua phát hiện, làm giảm mức bảo vệ hoặc làm mất khả năng truy vết. |

Danh mục phải bao gồm cả file được gọi gián tiếp. Ví dụ, workflow gọi `./ci/build.sh`; thay đổi `build.sh` có thể quan trọng như thay đổi workflow. Một script có thể gọi script khác, tải công cụ hoặc đọc cấu hình từ thư mục khác. Người review cần nhìn được chuỗi phụ thuộc đủ rộng để hiểu tác động thực tế.

Các chính sách nằm ngoài repository cũng cần chủ sở hữu và quy trình review tương ứng. Branch protection, quyền quản trị runner, secret mapping, environment approval, identity trust policy và cấu hình registry có thể thay đổi hành vi pipeline dù không xuất hiện trong diff của pull request. Cần quản lý các thay đổi đó qua hệ thống cấu hình có audit và yêu cầu phê duyệt tương đương.

## 2. Phân loại mức độ nhạy cảm của thay đổi

Không phải mọi thay đổi pipeline đều có cùng mức rủi ro. Có thể dùng ma trận sau để xác định reviewer và bằng chứng tối thiểu. Tổ chức cần điều chỉnh cấp độ theo kiến trúc, mức độ quan trọng của hệ thống và khả năng của nền tảng.

| Mức | Ví dụ thay đổi | Yêu cầu review gợi ý |
|---|---|---|
| Thông thường | Sửa thông báo, tên job hoặc tài liệu không ảnh hưởng logic thực thi | Một reviewer có hiểu biết về thành phần liên quan; kiểm tra tự động cơ bản. |
| Ảnh hưởng hành vi | Thêm/sửa bước build, test, script, dependency hoặc điều kiện job | Reviewer sở hữu pipeline hoặc build; kiểm tra diff của toàn bộ script được gọi; pipeline validation bắt buộc. |
| Nhạy cảm về bảo mật | Thay trigger, permission, secret mapping, runner pool, action bên ngoài, scanner hoặc security gate | Reviewer chuyên môn về bảo mật/pipeline; review độc lập; policy check; kiểm tra rõ tác động quyền và ranh giới tin cậy. |
| Đặc quyền phát hành | Thay publish, ký artifact, release, deploy, production environment hoặc trust policy | Phê duyệt độc lập từ chủ sở hữu phát hành/bảo mật; phê duyệt môi trường theo chính sách; xác minh artifact và quyền; audit đầy đủ. |

Khi một pull request chạm nhiều nhóm tệp, áp dụng yêu cầu cao nhất trong các nhóm đó. Nếu không thể xác định tác động của một thay đổi, hãy tạm xếp nó vào mức nhạy cảm hơn cho tới khi người sở hữu giải thích được luồng thực thi và quyền liên quan.

## 3. Quyền sở hữu và phân công reviewer

Mỗi nhóm tệp quan trọng cần có chủ sở hữu rõ ràng. Chủ sở hữu phải hiểu cách thành phần được thực thi, quyền mà nó sử dụng và hệ thống nào chịu tác động. Có thể phân công theo vai trò như sau:

| Vai trò | Trách nhiệm khi review |
|---|---|
| Chủ sở hữu pipeline/build | Kiểm tra logic workflow, dependency, runner, script và khả năng tái lập của build. |
| Chủ sở hữu bảo mật | Kiểm tra quyền, secret, trust boundary, security gate, thành phần bên ngoài và rủi ro chuỗi cung ứng. |
| Chủ sở hữu phát hành/vận hành | Kiểm tra artifact đầu vào, môi trường đích, phạm vi triển khai, phê duyệt và khả năng rollback. |
| Chủ sở hữu ứng dụng | Xác nhận thay đổi phù hợp với quy trình build/test/deploy của ứng dụng và không làm sai giả định vận hành. |
| Người quản trị repository | Bảo đảm branch protection, CODEOWNERS, required checks và quyền bypass được cấu hình đúng. |

Một người có thể đảm nhiệm nhiều vai trò trong nhóm nhỏ, nhưng với thay đổi có thể cấp quyền production hoặc thay đổi chính sách bảo mật, nên có sự phê duyệt độc lập. Người tạo thay đổi không nên tự phê duyệt thay đổi của mình. Bot có thể chạy kiểm tra tự động nhưng không thay thế reviewer chịu trách nhiệm về tác động.

### Dùng CODEOWNERS hoặc cơ chế sở hữu tương đương

File CODEOWNERS giúp gắn đường dẫn với nhóm/người có trách nhiệm review. Ví dụ dưới đây dùng cú pháp thường gặp ở nền tảng hỗ trợ CODEOWNERS; tên nhóm và đường dẫn cần điều chỉnh theo repository thực tế.

```text
# Workflow và logic điều phối pipeline
/.github/workflows/          @platform-security @build-platform

# Script build, test và đóng gói
/ci/                         @build-platform
/scripts/build/              @build-platform
/Makefile                    @build-platform

# Cấu hình kiểm tra và policy
/security/pipeline-policy/   @security-engineering
/security/scanners/          @security-engineering

# Phát hành và triển khai
/release/                    @release-engineering @security-engineering
/deploy/                     @release-engineering
/infra/                      @cloud-platform

# Chính file quy định quyền sở hữu cũng cần được bảo vệ
/.github/CODEOWNERS          @repository-admins @security-engineering
```

Trong nhiều nền tảng, quy tắc khớp sau cùng có thể ghi đè quy tắc trước; cần kiểm tra tài liệu của nền tảng để tránh vô tình làm mất reviewer bắt buộc. CODEOWNERS chỉ tạo yêu cầu sở hữu khi branch protection hoặc quy tắc tương đương thực thi việc phê duyệt của code owner. Cần bảo vệ chính file CODEOWNERS, cấu hình branch protection và nhóm reviewer, nếu không người sửa có thể thay đổi cơ chế bảo vệ rồi tự merge.

Không dùng một nhóm quá rộng làm owner cho mọi thứ nếu nhóm đó không có chuyên môn hoặc không thể phản hồi. Rà soát thành viên nhóm định kỳ, loại tài khoản không còn hoạt động và bảo đảm có người thay thế khi owner vắng mặt. Đường dẫn nhạy cảm bị bỏ sót trong CODEOWNERS cũng là một lỗ hổng quy trình.

## 4. Cấu hình bắt buộc để review có hiệu lực

Yêu cầu review phải được nền tảng thực thi. Các kiểm soát thường cần cấu hình gồm:

- Bảo vệ nhánh chính và nhánh phát hành; chặn push trực tiếp hoặc force push trái chính sách.
- Yêu cầu số lượng phê duyệt phù hợp với mức nhạy cảm; bắt buộc code owner review đối với đường dẫn được bảo vệ.
- Yêu cầu phê duyệt từ người khác người tạo pull request; không tính approval của người tạo.
- Hủy hoặc yêu cầu phê duyệt lại khi có commit mới thay đổi nội dung đã review (dismiss stale approvals hoặc cơ chế tương đương).
- Yêu cầu các cuộc hội thoại review quan trọng được giải quyết trước khi merge.
- Yêu cầu pipeline lint, policy check và security checks hoàn tất thành công trước khi merge.
- Giới hạn quyền bypass cho quản trị viên, bot và quy trình khẩn cấp; mọi bypass phải có lý do và audit event.
- Với thay đổi triển khai, yêu cầu phê duyệt môi trường độc lập trước khi cấp credential hoặc thực thi hành động đặc quyền.

Tên gọi và khả năng của từng thiết lập khác nhau theo nền tảng. Điều cần kiểm chứng là trạng thái cuối cùng: ai có thể merge, ai có thể bỏ qua rule, approval có còn hợp lệ sau commit mới hay không, và job đặc quyền có thực sự bị chặn khi required check thất bại.

## 5. Nội dung reviewer cần kiểm tra

Review không chỉ tìm lỗi cú pháp. Reviewer phải hiểu thay đổi ảnh hưởng đến trigger, quyền, dữ liệu, runner, security gate và artifact như thế nào. Checklist dưới đây có thể dùng cho từng pull request.

### Trigger và nguồn sự kiện

- Sự kiện nào có thể kích hoạt workflow sau thay đổi? Push, pull request, tag, schedule, webhook hay workflow khác?
- Workflow có thể chạy từ fork hoặc nhánh chưa được review không? Nếu có, quyền và runner được giới hạn ra sao?
- Tham số từ pull request, issue, webhook, tag hoặc branch name có được xác thực trước khi dùng không?
- Điều kiện lọc nhánh/tag có thể bị đánh lừa bởi tên ref, biểu thức hoặc trường metadata không đáng tin không?
- Có đường kích hoạt thủ công hoặc workflow tái sử dụng nào bỏ qua điều kiện bảo vệ không?

### Quyền và secret

- Quyền token có được khai báo tối thiểu theo từng job không? Có quyền ghi nào mới được thêm không?
- Job nào nhìn thấy secret? Secret có bị truyền vào job xử lý mã chưa tin cậy, log, artifact hoặc output không?
- Credential có thời hạn ngắn và giới hạn đúng repository, workflow, ref, môi trường hoặc tài nguyên không?
- Thay đổi có mở rộng quyền runner, service account, OIDC trust hoặc quyền quản trị không?
- Có thể tách quyền build, publish, ký và deploy thành các danh tính độc lập không?

### Script và lệnh thực thi

- Script nào được gọi trực tiếp hoặc gián tiếp? Tất cả script liên quan có nằm trong diff và được review không?
- Dữ liệu đầu vào có được ghép trực tiếp vào shell command, PowerShell expression hoặc đường dẫn thực thi không?
- Có lệnh tải và chạy mã từ URL, package không ghim phiên bản hoặc nguồn không được xác minh không?
- Script có ghi file ra ngoài workspace, thay đổi host, tạo process nền hoặc sửa cấu hình runner không?
- Exit code và lỗi của bước bảo mật có được xử lý rõ ràng? Có trường hợp lỗi bị nuốt hoặc biến thành thành công không?

### Runner và thành phần bên ngoài

- Job có được chuyển sang runner pool khác hoặc nhận quyền mạng/host mới không?
- Runner có dùng chung với job ít tin cậy hay repository khác không?
- Action, plugin, reusable workflow và image có được ghim vào phiên bản bất biến hoặc digest đã xác minh không?
- Thay đổi có thêm container privileged, socket host, volume mount hoặc quyền quản trị không?
- Cache và workspace có thể mang dữ liệu từ job không tin cậy sang job đặc quyền không?

### Security gate và artifact

- Những kiểm tra nào được thêm, bỏ, thay ngưỡng hoặc chuyển thành tùy chọn?
- Scanner không chạy, timeout hoặc không tạo báo cáo sẽ được xử lý như thế nào?
- Ngoại lệ/suppression có phạm vi, lý do, người duyệt và thời hạn không?
- Artifact có được xác định bằng digest và gắn với commit, workflow, run ID và builder identity không?
- Job publish/deploy có xác minh lại nguồn gốc, chữ ký hoặc provenance và trạng thái gate không?
- Thay đổi có làm build lại artifact ở bước phát hành, khiến nội dung khác với bản đã kiểm thử không?

### Triển khai và kiểm toán

- Môi trường đích và tài nguyên bị tác động có được giới hạn đúng không?
- Có yêu cầu phê duyệt môi trường độc lập trước khi cấp credential production không?
- Job có ghi lại người yêu cầu, người duyệt, danh tính thực thi, digest và kết quả không?
- Có thể rollback và xác định chính xác phiên bản trước/sau không?
- Log có bị lộ secret hoặc cho phép job sửa/xóa bằng chứng của chính nó không?

## 6. Quy trình review đề xuất

Một quy trình nhất quán giúp reviewer hiểu thay đổi và giữ lại bằng chứng có thể kiểm toán.

1. **Người tạo khai báo phạm vi.** Mô tả mục đích, danh sách tệp pipeline/script bị ảnh hưởng, trigger liên quan, quyền mới, runner, secret, security gate và môi trường đích. Nêu rõ thay đổi gián tiếp tới script hoặc thành phần bên ngoài.
2. **Hệ thống phân loại đường dẫn.** CODEOWNERS hoặc policy tự động xác định nhóm owner và cấp review dựa trên các tệp thay đổi. Nếu pull request chạm nhiều miền, yêu cầu đầy đủ owner tương ứng.
3. **Kiểm tra tự động trước review.** Chạy formatter/linter, workflow validation, policy-as-code, phát hiện secret, kiểm tra tham chiếu action/image, và kiểm tra thay đổi quyền hoặc trigger. Kết quả phải hiển thị rõ và lưu theo commit.
4. **Reviewer kiểm tra diff và luồng thực thi.** Đọc cả file được gọi gián tiếp; xác định đầu vào, quyền, trạng thái runner, artifact và hệ thống đích. Yêu cầu giải thích khi có thay đổi không rõ mục đích hoặc thiếu bằng chứng.
5. **Kiểm thử trong ngữ cảnh an toàn.** Thực hiện dry run, test pipeline hoặc thử với dữ liệu giả trong môi trường cách ly. Không thử thay đổi chưa review trên runner có secret production.
6. **Phê duyệt gắn với commit cụ thể.** Sau khi sửa theo review, hệ thống yêu cầu approval mới theo chính sách. Không coi approval trước đó còn hợp lệ nếu diff thay đổi.
7. **Merge và ghi nhận.** Chỉ merge khi required checks, owner approvals và điều kiện nhánh đều đạt. Lưu commit, reviewer, thời điểm, kết quả policy và ngoại lệ nếu có.
8. **Theo dõi sau merge.** Quan sát lần chạy đầu tiên, quyền được cấp, artifact digest và kết quả phát hành; đối chiếu hành vi thực tế với mục tiêu của pull request.

## 7. Kiểm tra tự động bổ trợ cho review

Người review không thể tự phát hiện mọi lỗi cấu hình trong diff lớn. Nên kết hợp review với kiểm tra máy có thể lặp lại và áp dụng thành required status check.

| Kiểm tra tự động | Ví dụ phát hiện | Cách sử dụng kết quả |
|---|---|---|
| Workflow lint/validation | Sai schema, job không thể chạy, tham chiếu thiếu hoặc điều kiện không hợp lệ | Chặn merge khi cấu hình không hợp lệ. |
| Policy-as-code | Quyền ghi rộng, trigger không được phép, runner production bị dùng sai | Chặn thay đổi vi phạm policy; yêu cầu owner xử lý ngoại lệ có kiểm soát. |
| Secret scanning | Secret vô tình được thêm vào file hoặc script | Chặn merge và xử lý credential có nguy cơ đã bị lộ. |
| Dependency/action pinning | Action hoặc image dùng tag trôi nổi, nguồn không được phép hoặc phiên bản chưa phê duyệt | Yêu cầu ghim phiên bản/digest và review cập nhật. |
| Static analysis cho script | Lệnh nguy hiểm, shell injection pattern, xử lý lỗi không an toàn | Tạo phát hiện có vị trí và mức độ để reviewer đánh giá. |
| Diff-aware security check | Security gate bị xóa, ngưỡng bị nới, permission hoặc deploy condition thay đổi | Tự động yêu cầu reviewer bảo mật hoặc chặn theo policy. |
| Pipeline simulation | Trigger/job graph khác dự kiến hoặc job đặc quyền chạy với nguồn không hợp lệ | Kiểm chứng điều kiện chạy trong môi trường thử nghiệm. |

Không nên xem kết quả “không phát hiện” là bằng chứng đầy đủ nếu scanner không chạy hoặc không tạo báo cáo. Pipeline cần phân biệt `pass`, `fail`, `error` và `not run`; đối với gate bắt buộc, trạng thái không xác định phải chặn hành động đặc quyền hoặc yêu cầu ngoại lệ được phê duyệt.

## 8. Ví dụ về thay đổi quyền cần review

Giả sử một pull request thêm quyền ghi package cho job kiểm tra. Reviewer nên hỏi vì sao job verify cần quyền đó, package nào được ghi, liệu job có xử lý mã từ fork không và quyền có thể bị dùng để thay thế package chính thức không.

Ví dụ dưới đây là cấu hình khái niệm, không phải cú pháp của một nền tảng cụ thể:

```yaml
jobs:
  verify:
    permissions:
      repository: read
      package: none
    runner: isolated-untrusted

  publish:
    needs: [verify]
    permissions:
      package: write
    runner: isolated-publisher
    environment: release
```

Reviewer cần xác minh nền tảng thật sự áp dụng quyền theo từng job, `verify` không nhận quyền thừa ở cấp workflow, và `publish` chỉ chạy khi nguồn, artifact, security gate cùng phê duyệt đáp ứng chính sách. Một ví dụ YAML có vẻ hợp lý không đủ nếu cấu hình nền tảng hoặc token thực tế vẫn cấp quyền rộng hơn.

## 9. Xử lý ngoại lệ và thay đổi khẩn cấp

Có trường hợp cần sửa pipeline khẩn cấp để khôi phục dịch vụ hoặc xử lý lỗ hổng đang bị khai thác. Quy trình khẩn cấp cần được định nghĩa trước, gồm người có quyền kích hoạt, phạm vi thay đổi được phép, cách ghi nhận lý do và thời hạn xem xét lại.

Các nguyên tắc nên áp dụng:

- Chỉ người/nhóm được chỉ định mới được dùng cơ chế break-glass; không mở quyền bypass chung cho toàn bộ maintainer.
- Ghi lại ticket hoặc incident, commit, người thực hiện, người phê duyệt, phạm vi, lý do và thời điểm.
- Giữ thay đổi ở phạm vi tối thiểu và thời gian ngắn nhất; tránh mở rộng quyền lâu dài để giải quyết sự cố tạm thời.
- Nếu không thể có review trước, yêu cầu review độc lập ngay sau thay đổi theo thời hạn được quy định; ghi nhận rõ đây là ngoại lệ.
- Kiểm tra lại security gate, quyền runner, secret và artifact sau khi khôi phục.
- Thu hồi quyền bypass và đóng ngoại lệ khi hết nhu cầu; theo dõi để bảo đảm không còn cấu hình tạm thời.

Ngoại lệ phải gắn với người chịu trách nhiệm và bằng chứng. Một ngoại lệ không có thời hạn hoặc không được rà soát lại sẽ trở thành đường tắt thường trực quanh quy trình bảo vệ.

## 10. Bằng chứng và kiểm toán review

Để chứng minh thay đổi pipeline được xem xét đúng cách, cần lưu tối thiểu:

| Bằng chứng | Nội dung cần có |
|---|---|
| Pull request/merge request | Mục đích, danh sách tệp, mô tả tác động, liên kết ticket/incident và commit cuối cùng. |
| Review record | Người review, vai trò/owner, nhận xét, phê duyệt hoặc yêu cầu sửa và thời điểm. |
| Required checks | Kết quả lint, policy, secret scan, workflow validation và các security gate liên quan tới commit. |
| Cấu hình bảo vệ | Lịch sử CODEOWNERS, branch protection, quyền bypass, required reviewer và environment approval. |
| Ngoại lệ | Lý do, phạm vi, người phê duyệt, thời hạn, biện pháp bù và kết quả review sau đó. |
| Kết quả sau merge | Workflow run ID, danh tính runner, quyền được cấp, artifact digest, provenance và hành động triển khai. |

Log cần được lưu ở hệ thống có quyền truy cập hạn chế và khả năng chống sửa/xóa bởi job đang được review. Có thể dùng audit log của nền tảng quản lý mã, hệ thống CI và hệ thống đích để nối người thay đổi với artifact cuối cùng. Thời hạn lưu phải đáp ứng nhu cầu điều tra và chính sách tổ chức.

## 11. Checklist cho reviewer và chủ sở hữu repository

- [ ] Các tệp workflow, script được gọi gián tiếp và cấu hình phát hành liên quan đã được nhận diện.
- [ ] Mỗi đường dẫn nhạy cảm có owner phù hợp và reviewer thực sự có chuyên môn.
- [ ] CODEOWNERS hoặc cơ chế tương đương được branch protection thực thi; chính file sở hữu cũng được bảo vệ.
- [ ] Người tạo không tự phê duyệt; approval được làm mới khi diff thay đổi theo chính sách.
- [ ] Trigger, nguồn sự kiện và dữ liệu đầu vào được kiểm tra về mức độ tin cậy.
- [ ] Quyền token, secret, runner, mạng và identity chỉ ở mức cần thiết.
- [ ] Script không nội suy dữ liệu chưa tin cậy vào lệnh; lỗi và exit code được xử lý rõ ràng.
- [ ] Action, image và reusable workflow được ghim vào phiên bản bất biến hoặc digest đã xác minh.
- [ ] Security gate, ngưỡng và ngoại lệ được xem xét; lỗi scanner không bị coi là thành công.
- [ ] Artifact được gắn digest, commit, run ID và provenance; job publish/deploy xác minh lại trước khi hành động.
- [ ] Phê duyệt môi trường và quyền triển khai được thực thi độc lập.
- [ ] Required checks, review record, bypass và kết quả sau merge được lưu để kiểm toán.

Yêu cầu review chỉ có giá trị khi nó bao phủ toàn bộ đường thực thi và được nền tảng thực thi nhất quán. Khi một thay đổi có thể ảnh hưởng tới quyền, secret, runner, security gate hoặc hệ thống đích, reviewer phải hiểu được tác động đó và để lại bằng chứng gắn với đúng commit được phát hành.
