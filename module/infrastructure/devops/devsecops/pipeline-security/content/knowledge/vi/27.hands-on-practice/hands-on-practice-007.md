# Chuyển bí mật ra khỏi mã, log và gói kết quả

Secret thường đi vào pipeline qua nhiều đường: file cấu hình được commit, biến môi trường, command line, debug output, test report, cache, artifact, container layer hoặc metadata của build. Xóa một dòng khỏi source không đủ nếu credential đã được ghi vào Git history, log CI, image layer hoặc package được upload. Khi một secret từng xuất hiện ở nơi mà người không được phép có thể đọc, phải coi nó đã bị lộ và đánh giá việc revoke/rotate, kể cả khi sau đó đã xóa bản sao hiển thị.

Bài thực hành này hướng dẫn chuyển secret khỏi source code và các đầu ra build, đưa việc cấp credential về secret manager hoặc workload identity, kiểm tra các đường rò rỉ và xác minh rằng log/artifact không còn chứa giá trị nhạy cảm. Bài tập sử dụng secret canary trong sandbox, không dùng credential production. Người học sẽ inventory, loại bỏ, quét, rotate, kiểm thử và lưu evidence cho từng bước.

Mục tiêu là để source chỉ chứa tên tham chiếu hoặc cấu hình không nhạy cảm; job chỉ nhận credential đúng lúc và đúng scope; log, cache, test output và artifact không chứa secret; và mọi lần truy cập được audit. Masking log là lớp giảm thiểu bổ sung, không thay thế việc ngăn secret đi vào output.

## 1. Kết quả cần đạt

Sau bài thực hành, người học có thể:

- Nhận diện secret trong source, Git history, workflow, log và output.
- Phân loại credential theo owner, scope, lifetime và mức nhạy cảm.
- Chuyển secret sang secret manager hoặc workload identity.
- Chỉ inject credential vào job/step cần dùng.
- Tránh đưa secret vào command line, debug output, test report hoặc build metadata.
- Ngăn secret lọt vào cache, artifact và container image layer.
- Quét source, history, logs và package trước khi phát hành.
- Rotate/revoke credential đã bị lộ.
- Kiểm chứng redaction và secret scanning bằng canary.
- Thu thập audit evidence mà không ghi lại secret value.

Bài thực hành chỉ đạt khi secret không còn xuất hiện trong các bề mặt đã kiểm tra, credential cũ đã được xử lý theo mức độ phơi lộ và pipeline vẫn thực hiện được nhiệm vụ bằng cơ chế cấp quyền mới.

## 2. Chuẩn bị sandbox và secret canary

Tạo môi trường thử nghiệm riêng:

- Repository sandbox với branch thử nghiệm.
- Secret manager hoặc vault sandbox.
- Một canary secret có giá trị tổng hợp, không có quyền truy cập production.
- CI workflow chạy trên runner test.
- Artifact store và cache namespace test.
- Container registry sandbox nếu có build image.
- Log sink có audit.
- Test ID duy nhất để liên kết kết quả.

Canary phải đủ giống một credential về định dạng để kiểm tra scanner/redaction nhưng không được dùng được để xác thực với hệ thống thật. Không sử dụng password, API key, signing key hoặc cloud token production làm fixture. Lưu canary value trong secret manager test, không đưa vào source hoặc lệnh terminal.

## 3. Inventory các bề mặt có thể chứa secret

Trước khi sửa, lập danh sách các vị trí secret có thể xuất hiện:

| Bề mặt | Ví dụ |
|---|---|
| Source working tree | File cấu hình, script, test fixture, sample env |
| Git history | Commit cũ, tag, branch và merge commit |
| Workflow | YAML, action input, environment và command |
| Runtime process | Environment variable, command argument, process list |
| Log | stdout/stderr, debug trace, shell tracing, exception |
| Test output | JUnit/XML, coverage, snapshot, screenshot |
| Cache | Home directory, package config, workspace, compiler cache |
| Artifact | ZIP, binary, report, SBOM, deployment bundle |
| Container image | Build argument, ENV, copied file và layer cũ |
| Build metadata | Provenance parameter, label, annotation và build log |
| External system | Ticket, chat, dashboard, paste, monitoring event |

Ghi nguồn, owner, access scope, retention và cách kiểm tra. Đừng chỉ tìm tên file quen thuộc như .env; secret có thể nằm trong file JSON, YAML, XML, shell script, notebook hoặc test fixture.

## 4. Phân loại secret và xác định owner

Với mỗi credential, ghi:

- Secret ID hoặc resource reference, không ghi value.
- Owner/team chịu trách nhiệm.
- Hệ thống đích và permission.
- Môi trường được phép dùng.
- Consumer/job được phép đọc.
- Lifetime, rotation interval và expiry.
- Cách revoke và khôi phục.
- Audit source.
- Nơi lưu trữ được phê duyệt.

Phân biệt credential đọc source, đọc package, publish, sign, deploy và runtime application. Không dùng một token rộng cho nhiều mục đích. Nếu một secret không có owner hoặc không xác định được nơi sử dụng, điều tra trước khi xóa hoặc rotate để tránh làm gián đoạn dịch vụ ngoài dự kiến.

## 5. Thay secret hard-coded bằng tham chiếu

Source code chỉ nên chứa tên cấu hình hoặc reference tới secret manager. Không commit giá trị credential.

Ví dụ không an toàn:

~~~python
API_TOKEN = "REPLACE_WITH_REAL_SECRET"
client = ApiClient(token=API_TOKEN)
~~~

Cách dùng biến môi trường được inject lúc runtime:

~~~python
import os

api_token = os.environ["SERVICE_API_TOKEN"]
client = ApiClient(token=api_token)
~~~

Trong thực tế, biến SERVICE_API_TOKEN phải được cấp từ secret manager cho đúng job và chỉ trong thời gian cần thiết. Không đặt giá trị mặc định giả như chuỗi rỗng rồi tiếp tục chạy khi thiếu credential; fail rõ ràng để tránh hành vi không xác định.

Không ghi secret vào file cấu hình được commit. Nếu ứng dụng cần file cấu hình, tạo file tạm trong workspace được bảo vệ, giới hạn permission, không upload vào artifact và xóa sau khi dùng.

## 6. Cấp secret từ secret manager ở đúng thời điểm

Ưu tiên lấy credential khi job chạy thay vì lưu lâu dài trong repository hoặc runner.

Thiết kế:

- Dùng workload identity/OIDC nếu secret manager hỗ trợ federation.
- Ràng buộc issuer, audience, repository, workflow, ref và environment.
- Chỉ cho principal đúng đọc secret resource cụ thể.
- TTL ngắn và tự hết hạn sau job.
- Không cấp secret cho job chạy mã từ fork hoặc branch chưa tin cậy.
- Inject ở step cần dùng thay vì toàn workflow.
- Tách secret theo môi trường và chức năng.
- Audit mỗi lần đọc, deny, rotate và revoke.

Nếu buộc dùng token tĩnh, lưu trong secret manager của nền tảng CI, giới hạn scope, đặt expiry và rotation. Không đặt token trong repository variable thông thường nếu nền tảng phân biệt variable công khai và secret.

## 7. Giới hạn phạm vi inject trong workflow

Một credential chỉ nên tồn tại trong context của step cần nó. Không đưa secret vào toàn bộ job nếu các step checkout, test, scan hoặc upload không cần truy cập.

Ví dụ cấu trúc khái niệm:

~~~yaml
jobs:
  deploy-test:
    permissions:
      id-token: write
    steps:
      - name: Verify release metadata
        run: ./ci/verify-release.sh

      - name: Deploy with scoped credential
        env:
          DEPLOY_TOKEN: SECRET_MANAGER_REFERENCE_FOR_SANDBOX
        run: ./ci/deploy-test.sh
~~~

Giá trị SECRET_MANAGER_REFERENCE_FOR_SANDBOX chỉ là placeholder mô tả cơ chế inject; không phải secret value. Nền tảng cần resolve reference qua secret manager hoặc broker được phê duyệt. Không truyền secret vào step xác minh metadata nếu step đó không cần.

Với workflow thật, dùng cú pháp secret reference chính thức của nền tảng và kiểm tra permission hiệu lực. Không in environment ra log để xác nhận secret đã được cấp.

## 8. Tránh đưa secret vào command line và process metadata

Một số hệ điều hành và công cụ có thể hiển thị command argument trong process list, audit hoặc diagnostic output. Không truyền secret trực tiếp như một argument nếu có cách an toàn hơn.

Tránh:

~~~sh
deploy-tool --token SECRET_VALUE --target sandbox
~~~

Ưu tiên:

- Environment variable được inject trong scope hẹp.
- File descriptor hoặc secret file tạm với permission hạn chế nếu công cụ hỗ trợ.
- Stdin qua kênh không ghi log nếu công cụ hỗ trợ an toàn.
- Workload identity để tool lấy token ngắn hạn.
- Secret broker cung cấp credential trực tiếp cho client.

Kiểm tra tool có dump command line, environment hoặc config khi lỗi không. Environment variable cũng có thể bị đọc bởi process cùng user hoặc bị ghi vào crash dump; scope và runner isolation vẫn cần thiết.

## 9. Ngăn secret xuất hiện trong log

Masking không bảo đảm mọi dạng secret đều được che. Secret có thể bị encode, chia thành nhiều phần, ghi qua stderr, nằm trong exception hoặc xuất hiện dưới tên biến khác.

Thực hành:

- Không dùng echo, print hoặc cat để hiển thị secret.
- Không dump toàn bộ environment.
- Tắt shell tracing khi có credential trong scope.
- Không bật debug mode của SDK/client khi chưa đánh giá.
- Không log HTTP Authorization header, cookie hoặc request body nhạy cảm.
- Redact tại nguồn trước khi gửi log.
- Giới hạn quyền đọc raw log.
- Kiểm tra cả stdout, stderr và diagnostic log.
- Dùng canary để kiểm tra masking và detector.
- Không đưa secret vào exception message hoặc test assertion.

Masking là biện pháp dự phòng. Nếu secret value đã được ghi vào log, coi là phơi lộ, xác định ai có thể đọc, thời gian lưu và bản sao downstream, rồi rotate/revoke theo policy.

## 10. Xử lý shell tracing và debug mode

Shell tracing có thể in command đã mở rộng biến môi trường. Debug flag của framework cũng có thể ghi request, header hoặc config.

Trước step dùng credential:

- Tắt tracing hoặc verbose mode.
- Kiểm tra wrapper script không bật tracing lại.
- Không dùng debug flag trong production-like workflow.
- Không dump environment khi lỗi.
- Đặt trap/error handler không in command chứa secret.
- Kiểm tra log của action và plugin bên thứ ba.
- Xác minh diagnostic bundle không bao gồm credential.

Ví dụ, trong shell có thể tắt tracing trước khi gọi công cụ nhạy cảm:

~~~sh
set +x
./ci/deploy-test.sh
~~~

Đây chỉ là một kiểm soát cho shell tracing; không ngăn ứng dụng tự ghi secret. Phải kiểm tra log thực tế của tool và wrapper.

## 11. Giữ secret khỏi test report và test fixture

Test có thể vô tình ghi environment, request header, config hoặc response chứa credential vào report.

Kiểm soát:

- Không dùng secret thật trong unit/integration test fixture.
- Dùng mock hoặc canary không có quyền thật.
- Không chụp environment vào JUnit/XML report.
- Redact request/response trước khi ghi snapshot.
- Không đưa token vào assertion failure message.
- Không lưu screenshot có credential.
- Không bật HTTP wire logging với dữ liệu nhạy cảm.
- Quét report và coverage output trước khi upload.
- Giới hạn retention và quyền truy cập test artifact.

Nếu test cần xác minh secret được inject, chỉ kiểm tra trạng thái hiện diện hoặc thực hiện request tới endpoint sandbox. Không in giá trị secret ra để so sánh.

## 12. Ngăn secret lọt vào artifact và gói phát hành

Artifact có thể tồn tại lâu hơn job và được chia sẻ rộng hơn source repository.

Trước khi upload:

- Dùng allowlist file/path cần đóng gói.
- Không archive toàn bộ workspace nếu không cần.
- Loại trừ file .env, credential config, private key, token cache và temporary files.
- Quét archive sau khi tạo.
- Kiểm tra metadata, manifest, debug symbol và embedded config.
- Không đưa raw log vào release package.
- Không upload file secret tạm.
- Tính digest và lưu scan result.
- Chỉ publish sau khi secret scan đạt policy.

Không chỉ quét tên file. Credential có thể nằm trong source map, binary string, generated config, test fixture hoặc file bị đổi tên. Quét nội dung và kiểm tra file list trước promotion.

## 13. Ngăn secret lọt vào cache

Cache có thể giữ credential file hoặc config được tạo trong lúc job chạy. Job khác có thể restore cache và đọc dữ liệu đó.

Thực hành:

- Không cache home directory hoặc workspace toàn bộ.
- Exclude secret file, credential helper và package config có token.
- Không cache thư mục chứa cloud config hoặc kubeconfig.
- Tách cache theo trust domain.
- Không cho job untrusted restore cache từ job có secret.
- Kiểm tra symlink và file permission.
- Quét cache fixture bằng canary.
- Khi phát hiện secret, quarantine entry và đánh giá consumer đã restore.

Xóa workspace không đồng nghĩa cache đã sạch. Kiểm tra remote cache, runner local cache, Docker layer cache và package manager cache.

## 14. Bảo vệ secret trong container build

Container image có thể lưu secret trong layer ngay cả khi Dockerfile xóa file ở layer sau. Build argument và ENV cũng có thể xuất hiện trong image config, history hoặc build metadata.

Tránh:

~~~dockerfile
ARG PRIVATE_TOKEN
ENV PRIVATE_TOKEN=PRIVATE_TOKEN
COPY .env /app/.env
RUN install-private-dependency
~~~

Sử dụng secret mount của build engine hoặc tải dependency trước bằng một bước riêng có credential scope hẹp. Đảm bảo secret không được ghi vào layer, image config, build log hoặc cache. Multi-stage build giúp giảm file cuối nhưng không tự bảo đảm secret không tồn tại trong intermediate layer/cache.

Kiểm tra:

- Image history và config.
- Intermediate build stage.
- Exported build cache.
- Build log.
- Final filesystem.
- Registry metadata.
- SBOM và provenance parameters.

Nếu secret từng được lưu trong image layer, xóa tag không đủ; layer có thể vẫn tồn tại trong registry hoặc cache. Cần xử lý credential và artifact theo incident procedure.

## 15. Quét secret trong working tree và Git history

Secret scanner cần chạy ở nhiều thời điểm:

- Pre-commit/pre-push để phản hồi sớm.
- Pull request để chặn secret mới.
- Default branch và release branch.
- Scheduled scan trên repository.
- Git history để tìm credential cũ.
- Artifact, test report và package trước publish.

Nếu phát hiện secret trong working tree, xóa giá trị, thay bằng reference và xác minh không còn bản sao. Nếu secret đã commit, xóa khỏi file hiện tại không xóa các commit cũ. Cần coi credential là bị lộ, revoke/rotate trước; việc rewrite history chỉ là bước giảm khả năng truy cập về sau và phải phối hợp với người dùng repository.

Không chỉ tìm bằng regex cố định. Dùng entropy detection, provider-specific pattern và custom detector phù hợp. Kiểm tra false positive có review và không suppress rộng.

## 16. Xử lý secret đã commit vào Git history

Khi secret xuất hiện trong commit:

1. Xác định loại secret, owner, resource và permission.
2. Ghi commit SHA, file/path, branch/tag và thời điểm phát hiện.
3. Revoke hoặc rotate credential ngay theo incident policy.
4. Kiểm tra audit để xác định có sử dụng trái phép không.
5. Thay source bằng secret reference hoặc cấu hình không nhạy cảm.
6. Quét toàn bộ history, tag và branch để tìm bản sao.
7. Nếu được phê duyệt, rewrite history theo quy trình repository.
8. Thông báo contributor về rebase/clone update cần thiết.
9. Kiểm tra fork, mirror, artifact và cache có chứa bản cũ không.
10. Chạy secret scan lại và giữ evidence.

Không trì hoãn rotation chỉ vì đang chờ rewrite history. Không force-push lịch sử repository dùng chung nếu chưa có kế hoạch phối hợp và phê duyệt. Rewrite history không thể thu hồi bản clone hoặc fork đã tải trước đó.

## 17. Thiết lập secret scanning và policy gate

Secret scanning cần được đặt ở nhiều lớp:

- Local developer tooling.
- Pull request/status check.
- Server-side push protection nếu nền tảng hỗ trợ.
- Default branch scheduled scan.
- CI artifact/package scan.
- Container image scan.
- Git history scan.
- Log and report scanning khi phù hợp.

Gate cần fail khi phát hiện credential có khả năng hoạt động và chưa có exception hợp lệ. Exception phải có owner, scope, lý do, thời hạn và evidence. Không cho contributor tự suppress finding của chính pull request mà không có review.

Nếu scanner unavailable hoặc report incomplete, xử lý theo policy fail-closed cho release. Không coi scan không chạy là không có secret.

## 18. Kiểm tra masking bằng canary

Dùng canary secret trong sandbox để xác minh hệ thống có ngăn lộ dữ liệu hay không.

Quy trình:

1. Tạo canary trong secret manager sandbox.
2. Cấp cho một step test đúng scope.
3. Chạy ứng dụng test có log an toàn.
4. Kiểm tra log sink, job output, report và artifact không chứa canary value.
5. Chạy negative test để principal ngoài scope không đọc được canary.
6. Kiểm tra secret scanner và log detector nhận diện được fixture khi đặt vào test file cố ý.
7. Ghi decision và event ID, không ghi canary value vào report.
8. Revoke/xóa canary theo retention sandbox.

Tách test redaction khỏi test detection. Redaction test chứng minh secret không xuất hiện trong log đầu ra; detection test chứng minh hệ thống phát hiện khi canary được đưa vào một fixture kiểm thử. Không dùng giá trị production.

## 19. Rotation và revocation khi secret bị phơi lộ

Nếu credential đã xuất hiện trong source, log, cache hoặc artifact mà người không được phép có thể truy cập, coi là compromised.

Quy trình:

- Xác định credential ID và hệ thống đích.
- Đánh giá scope, permission và thời gian phơi lộ.
- Revoke token/session có thể thu hồi ngay.
- Rotate key/password/API token theo quy trình.
- Cập nhật secret manager và consumer.
- Xác minh credential cũ bị từ chối.
- Kiểm tra audit usage trong khoảng thời gian liên quan.
- Tìm bản sao trong log, artifact, cache, image và Git history.
- Xóa/quarantine bản sao theo retention và incident policy.
- Theo dõi consumer để bảo đảm không còn dùng credential cũ.

Với signing key hoặc credential có thể ảnh hưởng supply chain, đánh giá cả artifact đã ký và release đã triển khai. Có thể cần revoke trust, re-sign hoặc phát hành lại theo quy trình.

## 20. Kiểm tra secret không xuất hiện trong build metadata

Một số công cụ ghi input vào build metadata, provenance, label, annotation hoặc diagnostic output. Secret có thể lọt vào metadata nếu được truyền qua command argument hoặc build parameter.

Kiểm tra:

- Build argument và parameter.
- Provenance invocation metadata.
- OCI image labels/annotations.
- Package metadata.
- SBOM fields.
- Build scan report.
- CI job summary.
- Deployment manifest.
- Tool debug output.

Không truyền secret value làm build parameter. Dùng secret mount hoặc identity federation để tool lấy credential ngoài metadata. Trước khi publish attestation hoặc SBOM, quét các field có thể chứa input nhạy cảm và xác minh không có token/password.

## 21. Kiểm tra secret trong output của action và plugin

Action, plugin hoặc reusable workflow có thể ghi log riêng, tạo file hoặc gửi telemetry. Đánh giá:

- Revision được pin và source đã review.
- Input có chứa secret không.
- Action có log toàn bộ input không.
- Output có echo token hoặc response header không.
- Temporary file có bị upload/cache không.
- Action có truyền secret cho subprocess không cần thiết không.
- Telemetry gửi tới endpoint nào.
- Error handler có dump request/response không.

Chỉ cấp secret cho action thật sự cần. Nếu không tin cậy hoặc không thể xác minh cách xử lý credential, thay bằng tool được quản lý hoặc chạy trong job có scope hẹp hơn.

## 22. Ma trận kiểm thử allow/deny và scan

| Trường hợp | Kết quả mong muốn |
|---|---|
| Source chứa secret canary trong PR test fixture | Scanner phát hiện và gate xử lý theo policy |
| Source chỉ chứa secret reference | Allow nếu policy đạt |
| Job đúng scope đọc canary từ vault sandbox | Allow và audit |
| Job ngoài scope đọc canary | Deny và audit |
| Log chứa canary value | Redaction/detection test fail |
| Test report có canary | Artifact bị chặn hoặc được làm sạch theo policy |
| Cache chứa canary | Quarantine và xử lý credential |
| Artifact archive chứa credential | Publish bị chặn |
| Image layer chứa secret | Image bị quarantine; rotate credential |
| Git history chứa credential đã revoke | Finding vẫn được ghi nhận và xử lý history |
| Secret scanner unavailable | Release gate không báo pass |
| Credential cũ sau rotation | Authentication bị từ chối |
| Secret reference hết hạn/không resolve | Job fail rõ ràng, không dùng fallback hard-coded |

Mỗi test cần ghi test ID, source, principal, resource, decision, scanner version, policy version và evidence reference. Không lưu giá trị canary trong kết quả.

## 23. Ví dụ pipeline kiểm tra trước khi đóng gói

Quy trình khái niệm:

~~~text
Checkout source
    |
    v
Secret scan working tree and diff
    |
    v
Build with scoped secret-manager access only if required
    |
    v
Run tests without printing environment or credentials
    |
    v
Create artifact from an explicit file allowlist
    |
    v
Scan artifact, reports and image layers
    |
    v
Verify no secret finding remains
    |
    v
Publish candidate with digest and provenance
~~~

Secret scan cần chạy trước và sau build vì build tool có thể tạo file mới. Artifact scan cần bao phủ archive và image layers phù hợp. Nếu scanner báo incomplete, không promote theo policy.

## 24. Evidence cần lưu cho bài thực hành

Evidence record nên chứa:

- Test ID và repository/commit.
- Workflow revision, run ID và job name.
- Secret ID/reference, không ghi value.
- Principal và permission scope.
- Secret manager policy version.
- Scan tool/version, rule set và result.
- Các bề mặt đã quét: working tree, history, log, cache, artifact, image.
- Expected/actual decision.
- Audit event ID và correlation ID.
- Credential rotation/revocation record.
- Artifact digest và quarantine/publish result.
- Cleanup status và thời điểm.
- Reviewer và control owner.

Giữ raw evidence trong kho được kiểm soát. Nếu cần tạo report đã redact, liên kết report với raw record bằng digest. Không đưa secret value vào ticket, chat hoặc W4 report.

## 25. Cleanup và xác minh sau thực hành

Sau khi test:

- Revoke canary và token test.
- Xóa file tạm chứa secret nếu có.
- Xóa cache fixture và artifact test theo retention.
- Xóa image test hoặc quarantine theo quy trình.
- Dọn workspace và runner tạm.
- Kiểm tra log và report không chứa canary.
- Xác minh credential cũ bị từ chối nếu có rotation.
- Kiểm tra không còn environment variable hoặc process dùng secret.
- Giữ audit evidence cần thiết.
- Ghi cleanup owner và kết quả.

Không xóa evidence cần cho incident hoặc audit. Nếu test phát hiện secret trong output, giữ metadata và bản evidence được bảo vệ trước khi cleanup.

## 26. Những sai lầm thường gặp

- **Chỉ xóa secret khỏi file hiện tại:** Git history và fork vẫn có thể chứa giá trị cũ.
- **Chỉ dựa vào log masking:** secret vẫn có thể nằm trong artifact, cache hoặc process metadata.
- **Inject secret ở workflow scope:** nhiều step không cần vẫn có thể đọc.
- **Dùng command-line argument:** credential có thể xuất hiện trong process list hoặc audit.
- **Bật shell tracing:** command expansion có thể ghi secret.
- **Archive toàn workspace:** file tạm và credential config lọt vào package.
- **Dùng Docker ARG/ENV:** secret có thể nằm trong layer hoặc image metadata.
- **Chỉ scan source:** bỏ sót Git history, logs, reports, cache và image.
- **Không rotate credential đã commit:** xóa file không thu hồi quyền đã lộ.
- **Tin action bên thứ ba:** action có thể log hoặc truyền input.
- **Không kiểm tra cache:** secret tồn tại sau cleanup workspace.
- **Coi scanner unavailable là pass:** không có bằng chứng source/output sạch.

## 27. Tiêu chí hoàn thành

Bài thực hành đạt khi:

1. Secret inventory có owner, scope, consumer và rotation path.
2. Không còn hard-coded active credential trong working tree.
3. Secret cũ đã commit được đánh giá và revoke/rotate nếu cần.
4. Workflow chỉ inject secret vào job/step có nhu cầu.
5. Fork/untrusted job không đọc được secret nhạy cảm.
6. OIDC/workload identity được ràng buộc theo repository, workflow và environment.
7. Command line, debug trace và exception không ghi secret.
8. Log, test report và job summary không chứa canary.
9. Cache và workspace không giữ credential.
10. Artifact archive và image layer không chứa secret.
11. Build metadata, SBOM và provenance không lộ credential.
12. Secret scanning chạy trên source, history và output cần thiết.
13. Scanner unavailable hoặc incomplete không bị coi là pass.
14. Rotation/revocation được xác minh ở service đích.
15. Audit ghi access/deny và rotation event.
16. Cleanup hoàn tất và evidence được bảo vệ.
17. Regression test ngăn secret quay lại source hoặc output.

Nếu secret xuất hiện trong bất kỳ bề mặt nào mà actor ngoài scope có thể đọc, coi đó là finding. Không đánh dấu hoàn thành chỉ vì đã xóa giá trị khỏi source hoặc vì log UI đã mask nó.

## 28. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ quản lý secret trong pipeline:

- **OWASP Secrets Management Cheat Sheet:** lưu trữ, truy cập, rotation và xử lý secret.
- **OWASP CI/CD Security Cheat Sheet:** bảo vệ credential trong workflow, runner và artifact.
- **GitHub Actions Security Hardening:** quản lý secrets, token permission và untrusted input.
- **GitLab CI/CD variables documentation:** protected/masked variables và scope.
- **Docker BuildKit documentation:** secret mounts và tránh lưu secret trong image layer.
- **NIST SP 800-57:** quản lý khóa mật mã và vòng đời credential.
- **NIST SP 800-53 Rev. 5:** access control, authenticator management và audit.
- **NIST SP 800-218, SSDF:** bảo vệ build và release process.

Cách inject secret, masking và scan phụ thuộc nền tảng cùng phiên bản. Hãy xác minh behavior thực tế bằng canary trong sandbox, kiểm tra service-side audit và quét mọi output được giữ lại. Mục tiêu là credential chỉ tồn tại trong đúng context cần dùng, còn source, log, cache, artifact và image phát hành không chứa giá trị bí mật.
