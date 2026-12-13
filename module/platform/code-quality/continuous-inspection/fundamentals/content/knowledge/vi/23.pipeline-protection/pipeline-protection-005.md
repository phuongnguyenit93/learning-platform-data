# Bảo vệ mã nguồn, báo cáo và dữ liệu nhạy cảm trong log

Pipeline continuous inspection thường cần đọc source code, tải dependency, chạy test, phân tích lỗ hổng và gửi report đến hệ thống quản lý chất lượng. Trong quá trình đó, runner có thể tiếp cận token, credential, biến môi trường, đường dẫn nội bộ, đoạn mã nguồn và chi tiết vulnerability. Nếu log in toàn bộ môi trường, artifact được chia sẻ công khai hoặc job chạy mã từ pull request không tin cậy với quyền ghi repository, pipeline có thể trở thành đường rò rỉ dữ liệu và credential.

Bảo vệ pipeline vì vậy cần bao gồm cả mã nguồn, dữ liệu phân tích, report, log, artifact, secret và quyền của từng job. Bài học này thuộc phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, hướng dẫn thiết kế biện pháp bảo vệ theo nguyên tắc quyền tối thiểu, phân tách vùng tin cậy, kiểm soát đầu ra và truy vết hoạt động trong CI.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện dữ liệu nhạy cảm có thể xuất hiện trong source, report, artifact và log.
- Phân loại dữ liệu theo mức độ nhạy cảm và đối tượng được phép truy cập.
- Cấp quyền tối thiểu cho runner, workflow, scanner và bot.
- Quản lý secret bằng secret store hoặc cơ chế cấp credential ngắn hạn.
- Ngăn token, password, private key và dữ liệu cá nhân xuất hiện trong log.
- Bảo vệ report phân tích, coverage, vulnerability và artifact theo quyền truy cập phù hợp.
- Tách job xử lý mã không tin cậy khỏi job có quyền truy cập secret hoặc ghi repository.
- Bảo vệ runner, cache, dependency và artifact khỏi truy cập chéo hoặc thay thế trái phép.
- Thiết lập retention, audit và quy trình xử lý khi nghi ngờ lộ credential.

## 2. Xác định tài sản cần bảo vệ

Không chỉ secret mới là dữ liệu nhạy cảm. Báo cáo static analysis có thể tiết lộ cấu trúc hệ thống, đường dẫn file, dependency và vị trí vulnerability. Log build có thể chứa command, environment variable, URL nội bộ hoặc dữ liệu test. Source code riêng tư cũng có thể bị lộ khi upload nhầm artifact hoặc gửi đến scanner không được phê duyệt.

| Tài sản | Ví dụ | Rủi ro khi lộ hoặc bị sửa trái phép |
|---|---|---|
| **Source code** | Repository, source archive, generated source, patch và diff. | Lộ logic nghiệp vụ, cấu trúc hệ thống, IP hoặc điểm yếu chưa công bố. |
| **Credentials/secrets** | API token, password, SSH key, signing key, database credential. | Truy cập trái phép vào repository, registry, cloud hoặc hệ thống production. |
| **Build/test data** | Test fixtures, database dumps, request/response samples. | Lộ dữ liệu cá nhân, dữ liệu khách hàng hoặc thông tin nội bộ. |
| **Quality reports** | Findings, vulnerability details, source locations, code snippets, coverage. | Tiết lộ điểm yếu và chi tiết triển khai cho người không có quyền. |
| **Logs** | Build output, scanner logs, stack traces, environment và command output. | Secret hoặc dữ liệu nhạy cảm bị lưu trữ, tìm kiếm và chia sẻ ngoài dự kiến. |
| **Artifacts** | Binary, package, test report, SARIF, coverage XML, SBOM. | Bị tải xuống, thay thế hoặc sử dụng trong release không đúng nguồn. |
| **Pipeline configuration** | Workflow YAML, build scripts, scanner settings, environment mapping. | Kẻ tấn công thay đổi quyền, bỏ qua kiểm tra hoặc chuyển dữ liệu ra ngoài. |
| **Cache** | Dependency cache, build cache, generated outputs. | Dữ liệu chéo giữa job/repository hoặc artifact bị đầu độc. |
| **Metadata** | Repository names, internal URLs, branch names, infrastructure paths. | Tiết lộ cấu trúc nội bộ và hỗ trợ hoạt động dò tìm hệ thống. |

### Phân loại dữ liệu trước khi thiết kế quyền

Một cách phân loại đơn giản:

- **Public:** được phép công bố, ví dụ report đã được làm sạch và phê duyệt để chia sẻ.
- **Internal:** chỉ dành cho nhân viên hoặc nhóm có quyền, ví dụ summary chất lượng không chứa chi tiết nhạy cảm.
- **Confidential:** giới hạn theo project/team, ví dụ source code riêng tư, report vulnerability hoặc log nội bộ.
- **Restricted:** truy cập rất hạn chế, ví dụ production credentials, signing keys, dữ liệu cá nhân nhạy cảm hoặc thông tin incident đang xử lý.

Tên mức phân loại có thể khác theo chính sách tổ chức. Điều quan trọng là xác định owner, người được truy cập, cách lưu trữ, cách truyền và thời hạn giữ cho từng loại dữ liệu.

## 3. Nguyên tắc bảo vệ pipeline

### Quyền tối thiểu (least privilege)

Mỗi job chỉ nhận quyền cần thiết cho nhiệm vụ của nó. Job chạy unit test không cần quyền publish package; job upload report không cần quyền ghi source; job đọc repository không cần quyền quản trị settings.

### Phân tách vùng tin cậy

Mã từ nhánh nội bộ đã được kiểm soát, mã từ fork bên ngoài và workflow được bảo vệ không có cùng mức độ tin cậy. Không chạy mã PR không tin cậy trong job có secret hoặc token ghi quyền cao.

### Giảm dữ liệu và thời gian tồn tại

Chỉ thu thập và lưu những dữ liệu cần thiết. Hạn chế nội dung log, giới hạn artifact retention và xóa secret/temporary files sau khi job kết thúc.

### Bảo vệ tính toàn vẹn

Artifact, report và trạng thái gate phải gắn với đúng repository, commit SHA và run identity. Không dùng artifact từ job không tin cậy làm đầu vào cho job đặc quyền nếu chưa xác minh nguồn và tính toàn vẹn.

### Có thể truy vết

Ghi nhận ai hoặc workflow nào truy cập, tạo, tải xuống, thay đổi hoặc phê duyệt report và artifact nhạy cảm. Audit log không được chứa chính secret cần bảo vệ.

## 4. Bảo vệ quyền truy cập source code

Runner và scanner thường cần checkout source. Hãy xác định chính xác quyền cần có:

- Chỉ cấp quyền đọc repository cho job build/test/analysis nếu job không cần ghi.
- Không dùng token quản trị hoặc personal access token có quyền rộng chỉ để checkout.
- Giới hạn token theo repository, scope và thời hạn nếu nền tảng hỗ trợ.
- Tách quyền đọc source khỏi quyền publish package, tạo comment hoặc cập nhật status.
- Hạn chế chia sẻ source archive và report chứa source snippets ra ngoài tổ chức.
- Chỉ upload source đến scanner/server đã được phê duyệt và có chính sách bảo vệ dữ liệu phù hợp.
- Không đưa source hoặc artifact riêng tư vào dịch vụ phân tích công khai nếu chưa được tổ chức cho phép.

### Checkout không có nghĩa mọi job đều được tin cậy

Một job có thể đọc source nhưng không nên mặc định được phép đọc secret. Một test script hoặc build plugin trong repository có thể thực thi command tùy ý trong runner. Vì vậy, nếu job checkout mã không tin cậy, hãy coi toàn bộ code được thực thi trong job đó là có thể tác động đến workspace, process và network mà job được cấp.

### Source từ fork

PR từ fork có thể chứa thay đổi trong source, build script, test, plugin hoặc workflow. Nếu runner chạy những thành phần này với credential nhạy cảm, code có thể cố gắng đọc hoặc gửi credential ra ngoài. Hãy dùng event/workflow an toàn theo hướng dẫn của CI provider, giới hạn quyền token và không cấp secrets cho job thực thi mã từ fork.

## 5. Quản lý secret an toàn

Secret bao gồm token, password, private key, certificate, webhook secret, database credential và các giá trị có thể cấp quyền truy cập.

### Không lưu secret trong source hoặc pipeline config

Không commit secret vào:

- Source code, test fixture hoặc file cấu hình.
- Workflow YAML, build script hoặc Dockerfile.
- Command line, URL hoặc query string.
- Log, screenshot, report hoặc artifact.
- Issue/PR comment và tài liệu chia sẻ rộng.

Pipeline config chỉ nên tham chiếu đến secret store hoặc cơ chế cấp credential, không chứa giá trị bí mật.

### Dùng secret store hoặc identity ngắn hạn

- Lưu secret trong secret manager của CI hoặc vault được tổ chức phê duyệt.
- Cấp credential cho đúng job và đúng environment.
- Ưu tiên credential ngắn hạn hoặc identity federation/OIDC khi dịch vụ hỗ trợ.
- Giới hạn scope và audience của token theo tài nguyên cần truy cập.
- Không truyền secret đến job không cần dùng.
- Xoay vòng và thu hồi credential theo chính sách.

Credential ngắn hạn giúp giảm thời gian một token bị lạm dụng nếu bị lộ. Tuy nhiên, nó vẫn cần quyền tối thiểu và không nên được cấp cho code không tin cậy.

### Truyền secret vào process

Ưu tiên cơ chế secret injection được CI provider hỗ trợ. Hạn chế đặt secret trực tiếp trong command argument vì command line có thể xuất hiện trong process listing hoặc log. Biến môi trường tiện dụng nhưng không tự động an toàn: process con có thể đọc toàn bộ environment, và lệnh debug có thể in chúng ra. Chỉ expose secret cho process thực sự cần, tránh dump environment và dùng file tạm với permission chặt nếu tool yêu cầu file credential.

### Ví dụ cấu hình khái niệm

```yaml
jobs:
  analyze:
    permissions:
      contents: read
    steps:
      - name: Checkout
        uses: approved-checkout-action

      - name: Run scanner
        env:
          SCANNER_TOKEN: secret-store-reference
        run: scanner --report report.sarif
```

Đây là YAML khái niệm, không phải cấu hình chạy trực tiếp cho một CI provider. Cú pháp tham chiếu secret và quyền thực tế phải theo nền tảng đang dùng. Chỉ job scanner được cấp token; checkout/test job không nhận token nếu không cần.

## 6. Không để secret xuất hiện trong log

Log giúp điều tra nhưng cũng là một kênh rò rỉ phổ biến. Secret có thể xuất hiện do command echo, debug mode, exception, HTTP request dump, test failure hoặc tool in toàn bộ environment.

### Những hành vi cần tránh

- Bật shell tracing như `set -x` trong bước có secret.
- Dùng `echo`, `Write-Host` hoặc `print` để kiểm tra token/password.
- In toàn bộ environment hoặc cấu hình runtime.
- Chạy tool ở verbose/debug mode mà không kiểm tra nội dung log.
- Ghi URL chứa token trong query string.
- In request/response body có dữ liệu cá nhân hoặc credential.
- Đưa secret vào stack trace, assertion message hoặc test fixture.
- Upload log nguyên bản lên nơi công khai hoặc không giới hạn quyền.

### Masking không phải biện pháp duy nhất

CI provider thường có tính năng masking/redaction cho secret đã đăng ký. Đây là lớp bảo vệ hữu ích nhưng không bảo đảm mọi dạng mã hóa, biến đổi hoặc chia nhỏ secret đều được che. Một secret được encode, nối chuỗi hoặc xuất hiện trong format lạ có thể không được mask. Do đó:

- Không cố tình in secret rồi dựa vào masking.
- Hạn chế log ngay từ nguồn.
- Làm sạch dữ liệu trước khi ghi log hoặc publish artifact.
- Kiểm tra log của các tool bên thứ ba.
- Không dùng dữ liệu production thật trong test log nếu không cần.

### Log an toàn nên ghi gì?

Ghi thông tin đủ điều tra nhưng không tiết lộ dữ liệu nhạy cảm:

- Run ID, job ID, commit SHA và tool version.
- Tên bước, trạng thái, duration và exit code.
- Artifact ID/path nội bộ đã được kiểm soát.
- Số lượng test/findings và summary đã làm sạch.
- Error category và mã tham chiếu để truy cập log chi tiết có quyền.

Ví dụ, ghi “Scanner authentication failed (request ID: …)” hữu ích hơn việc dump toàn bộ HTTP headers hoặc token.

## 7. Bảo vệ quality reports và security findings

Quality report có thể chứa thông tin mà attacker có thể dùng để hiểu cấu trúc ứng dụng và tìm điểm yếu. Ví dụ:

- File path và package nội bộ.
- Đoạn code snippet quanh vulnerability.
- Loại dữ liệu đầu vào và sink nguy hiểm.
- Dependency có phiên bản dễ bị khai thác.
- Architecture graph, module names và internal endpoints.
- Test names, fixture identifiers hoặc dữ liệu mẫu.
- Source locations của secret hoặc insecure configuration.

### Kiểm soát truy cập report

- Giới hạn quyền xem report theo repository, project hoặc team.
- Tách report tổng hợp dành cho người đọc rộng khỏi chi tiết vulnerability.
- Không publish raw scanner report ra public artifact storage.
- Kiểm soát quyền tải xuống, chia sẻ link và thời hạn link.
- Không gắn report nhạy cảm vào PR công khai hoặc comment có người ngoài truy cập.
- Dùng link đến hệ thống phân tích có xác thực thay vì copy toàn bộ finding vào log.

### Tách summary và raw report

Summary có thể cho biết gate pass/fail, số findings theo mức độ và link đến dashboard. Raw report chứa file paths, code snippets và chi tiết vulnerability nên cần quyền hẹp hơn. Không phải mọi developer hoặc external contributor đều cần tải raw report.

### Kiểm tra report trước khi publish

Trước khi upload, xác minh:

- Report thuộc đúng repository, branch, commit SHA và run ID.
- Không có token, password, private key hoặc dữ liệu cá nhân.
- Source snippets và vulnerability details được chia sẻ đúng đối tượng.
- Artifact không chứa file tạm, cache hoặc workspace không liên quan.
- Metadata không tiết lộ internal URL hoặc thông tin không cần thiết.

## 8. Bảo vệ artifact và file đầu ra

Artifact có thể gồm binary, package, test report, coverage, SARIF, SBOM, scanner logs và file debug. Artifact cần kiểm soát cả tính bí mật lẫn tính toàn vẹn.

### Quy tắc bảo vệ

- Dùng artifact storage được tổ chức phê duyệt và quyền truy cập theo project.
- Đặt retention theo mục đích; không giữ log/report nhạy cảm vô thời hạn.
- Tránh upload toàn bộ workspace; chỉ chọn file cần thiết.
- Không đóng gói `.env`, credential files, local config hoặc thư mục chứa secret.
- Gắn artifact với commit SHA, build ID, tool version và checksum khi phù hợp.
- Giới hạn quyền ghi/xóa artifact và audit các thao tác quan trọng.
- Không dùng artifact từ PR không tin cậy trong job có quyền cao nếu chưa xác minh nguồn và nội dung.

### Tránh artifact substitution

Nếu workflow đặc quyền tải artifact do job không tin cậy tạo ra, attacker có thể thay nội dung artifact để tác động đến bước sau. Job sử dụng artifact cần xác minh repository, workflow, run identity, commit SHA và loại artifact mong đợi. Với artifact thực thi hoặc được đưa vào release, cần kiểm soát nguồn, integrity và quy trình promotion rõ ràng.

### Retention theo mục đích

| Loại artifact | Cách lưu trữ gợi ý |
|---|---|
| Build logs ngắn hạn | Giữ đủ để điều tra CI và theo retention chung của repository. |
| PR test/coverage reports | Giữ trong thời gian review và audit cần thiết. |
| Raw vulnerability reports | Giới hạn quyền và retention theo chính sách security. |
| Release packages | Lưu trong registry chính thức với version và integrity metadata. |
| Debug dumps/test data | Chỉ lưu khi cần, làm sạch dữ liệu và đặt thời hạn ngắn. |

Thời hạn cụ thể do tổ chức và nghĩa vụ pháp lý quyết định; không có một con số phù hợp cho mọi loại artifact.

## 9. Xử lý pull request từ fork và mã không tin cậy

PR từ fork hoặc nguồn ngoài có thể sửa bất kỳ file nào trong repository, bao gồm build script, test, workflow và dependency configuration. Khi CI chạy mã đó, runner cần được xem như đang thực thi input không tin cậy.

### Nguyên tắc an toàn

- Không cấp repository write token, deployment credential hoặc production secret cho job chạy mã từ fork.
- Dùng quyền đọc tối thiểu để checkout và phân tích source.
- Không chạy workflow đặc quyền trên cùng runner/workspace sau khi đã thực thi code không tin cậy.
- Dùng runner ephemeral hoặc workspace mới cho từng job khi có thể.
- Giới hạn network egress của job không tin cậy nếu nền tảng hỗ trợ.
- Không cho phép PR sửa điều kiện bảo vệ hoặc workflow được tin cậy rồi tự chạy với quyền cao.
- Kiểm tra kỹ cơ chế trigger có quyền đặc biệt của CI provider.

Một số nền tảng có event dành cho PR và event có quyền của repository đích. Nếu dùng event đặc quyền để đọc nội dung PR, tuyệt đối không checkout và thực thi trực tiếp mã PR trong cùng job đang có secret hoặc quyền ghi. Hãy tách bước đọc metadata an toàn khỏi bước thực thi mã không tin cậy, và tuân theo hướng dẫn bảo mật chính thức của provider.

### Phân tách workflow theo mức tin cậy

| Workflow/job | Nguồn input | Quyền nên có |
|---|---|---|
| PR validation | Source/patch từ PR, có thể từ fork. | Read-only, không có secret triển khai hoặc token ghi. |
| Trusted branch CI | Commit trên nhánh được bảo vệ. | Chỉ quyền cần thiết cho build/test/analysis. |
| Publish/release | Artifact đã được xác minh và phê duyệt. | Quyền publish/deploy riêng, chỉ sau gate và approval. |
| Security reporting | Report từ scanner được xác thực. | Quyền ghi report vào hệ thống phù hợp, không cần quyền source write nếu không dùng. |

Không tái sử dụng runner hoặc credential của job PR không tin cậy cho job release. Tách trust boundary là điều kiện quan trọng để giảm khả năng leo thang quyền.

## 10. Bảo vệ runner và workspace

Runner là môi trường thực thi code, tool và script. Nếu runner dùng chung lâu dài, dữ liệu từ job trước có thể còn trong filesystem, process, cache hoặc credential store.

Biện pháp:

- Ưu tiên runner ephemeral hoặc tái tạo sạch theo job.
- Tách runner pool theo repository, trust level hoặc môi trường.
- Không chạy job untrusted và privileged job trên cùng host nếu không có isolation đủ mạnh.
- Xóa workspace và temporary credentials sau khi job hoàn tất.
- Hạn chế quyền filesystem và network của process.
- Cập nhật OS image, runner agent, build tools và scanner plugins.
- Không chạy container với privileged mode hoặc mount host socket nếu không có lý do được phê duyệt.
- Giới hạn quyền truy cập metadata service và cloud credentials từ runner.
- Theo dõi runner image drift và cấu hình không được phê duyệt.

Self-hosted runner cần được bảo vệ như hạ tầng nội bộ. Chúng có thể có network access hoặc quyền truy cập tài nguyên mà hosted runner không có. Không nên dùng runner self-hosted có quyền production cho PR công khai hoặc mã chưa tin cậy.

## 11. Bảo vệ cache và dependency

Cache giúp pipeline nhanh hơn nhưng có thể trở thành kênh chia sẻ dữ liệu hoặc đầu độc artifact.

### Rủi ro cache

- Job không tin cậy ghi cache được job đặc quyền sử dụng sau đó.
- Cache chứa file cấu hình hoặc credential ngoài dự kiến.
- Key cache quá rộng khiến nhiều branch/repository dùng chung dữ liệu.
- Dependency bị thay thế hoặc nội dung cache không khớp lockfile.
- Cache tồn tại lâu sau khi dependency hoặc runner image đã thay đổi.

### Kiểm soát cache

- Phân tách cache theo repository, branch/trust level và dependency key phù hợp.
- Không cache secret, token hoặc file chứa credential.
- Tránh cho untrusted job ghi vào cache được privileged job tin cậy.
- Dùng lockfile, checksum và dependency verification khi hệ sinh thái hỗ trợ.
- Giới hạn quyền ghi/xóa cache và thời gian tồn tại.
- Xóa hoặc rotate cache khi nghi ngờ bị đầu độc.
- Không dùng cache làm nguồn có thẩm quyền cho release artifact.

Cache cần được xem là dữ liệu đầu vào có thể ảnh hưởng kết quả build. Nếu integrity không được xác minh, pipeline có thể chạy code hoặc phân tích artifact không đúng nguồn.

## 12. Bảo vệ scanner và dịch vụ phân tích

Scanner có thể gửi report đến server hoặc SaaS để lưu findings, source snippets và metric. Khi tích hợp, cần đánh giá:

- Dịch vụ có được tổ chức phê duyệt không?
- Source/report được truyền và lưu ở khu vực nào?
- Ai có quyền truy cập project và raw findings?
- Credential scanner có scope tối thiểu và thời hạn phù hợp không?
- Kết nối có dùng TLS và xác minh endpoint không?
- Có chính sách retention, deletion và incident response không?
- Scanner có gửi telemetry hoặc upload source ngoài dự kiến không?
- Plugin/action/container image có nguồn gốc và version đáng tin cậy không?

Nếu scanner chỉ cần upload kết quả, không nên cấp quyền ghi source repository. Nếu analyzer cần source upload, hãy xác nhận data processing policy và phạm vi project trước khi bật.

### Bảo vệ plugin, action và container image

- Pin phiên bản hoặc immutable digest khi nền tảng hỗ trợ.
- Chỉ dùng action/plugin/container từ nguồn được phê duyệt.
- Review quyền và script được thực thi bởi action bên thứ ba.
- Theo dõi security advisories và cập nhật theo quy trình.
- Hạn chế token truyền qua nhiều action không cần thiết.
- Không dùng tag thay đổi liên tục cho bước có quyền cao nếu không kiểm soát được nội dung thực tế.

## 13. Log masking, redaction và lưu trữ log

Log cần đủ chi tiết để debug nhưng không được trở thành kho lưu secret.

### Thiết kế log an toàn

- Dùng structured logging với field đã xác định thay vì dump object tùy ý.
- Redact token, password, authorization header, private key và dữ liệu cá nhân trước khi ghi.
- Tránh log request/response body mặc định.
- Không in command chứa secret hoặc URL có credential.
- Giới hạn log level verbose/debug trong production CI.
- Kiểm tra output của test framework, compiler, scanner và dependency tools.
- Dùng correlation ID thay cho payload nhạy cảm khi điều tra.
- Hạn chế người có quyền xem log và đặt retention theo phân loại dữ liệu.

### Ví dụ log an toàn

```text
run_id=ci-4821
commit=7a91c2d
step=static-analysis
status=error
reason=authentication_failed
request_id=req-83f1
```

Log này đủ để tìm lần chạy và request tương ứng trong hệ thống có quyền, nhưng không ghi token hoặc request header.

### Khi phát hiện secret trong log

1. Hạn chế quyền truy cập hoặc gỡ log/artifact theo quy trình incident.
2. Xác định secret có thể đã bị truy cập hoặc tải xuống bởi ai.
3. Thu hồi hoặc rotate credential ngay theo mức độ rủi ro.
4. Kiểm tra audit log của dịch vụ mà secret có thể truy cập.
5. Xác định nguồn phát sinh: command, debug output, test, scanner hay action.
6. Sửa pipeline và kiểm thử lại bằng dữ liệu giả.
7. Ghi nhận incident và thông báo cho owner theo chính sách.

Xóa chuỗi khỏi log không làm secret cũ an toàn trở lại. Nếu credential có khả năng bị lộ, phải xem xét thu hồi/rotate; việc xóa bản log có thể cần phối hợp với admin và chính sách retention.

## 14. Bảo vệ report và annotation trong pull request

Report có thể được hiển thị dưới dạng PR summary, check run, annotation hoặc comment. Trước khi publish, hãy xác định audience:

- PR nội bộ chỉ cho thành viên repository hay có external contributor?
- Fork PR có thể xem check summary và annotation nào?
- Raw vulnerability details có được hiển thị công khai không?
- Bot có quyền tạo comment hoặc cập nhật status ở repository nào?
- Link report có yêu cầu xác thực và kiểm tra quyền không?

### Nội dung nên đưa vào PR

Summary có thể hiển thị trạng thái gate, số lượng findings theo nhóm, metric và hướng dẫn xử lý. Chi tiết exploitability, source snippets hoặc đường dẫn nội bộ có thể được đặt trong dashboard hạn chế quyền.

Không đưa secret hoặc dữ liệu khách hàng vào inline comment. Với finding nhạy cảm, dùng mô tả tối thiểu và link đến hệ thống security có quyền. Bot chỉ nên có quyền ghi check/comment cần thiết, không nên dùng token admin.

## 15. Phân quyền và tách quyền theo job

Một pipeline có thể có nhiều job với nhu cầu khác nhau. Cấp một token quyền rộng cho toàn workflow làm tăng blast radius nếu một bước bị compromise.

| Job | Quyền thường cần | Quyền nên tránh nếu không cần |
|---|---|---|
| Checkout/build | Read repository, read dependency registry. | Repository write, release/deploy, production access. |
| Unit/integration test | Read source, test services giả lập hoặc sandbox. | Production database, production API keys. |
| Static analysis | Read source/build output, upload report đến scanner. | Ghi source repository hoặc deploy. |
| Publish check status | Quyền cập nhật check/status tối thiểu. | Admin repository hoặc quyền xóa branch. |
| Publish package | Quyền publish đúng package/repository sau gate. | Quyền quản trị toàn tổ chức. |
| Deploy | Credential cho environment và scope được phê duyệt. | Dùng chung với job PR hoặc test không tin cậy. |

Nếu CI provider chỉ cấp quyền ở mức workflow, hãy tách workflow hoặc job theo cơ chế permission granularity của nền tảng. Cần kiểm tra token thực tế mà job nhận được, không chỉ nhìn cấu hình khai báo.

## 16. Artifact promotion và release integrity

Kết quả CI chỉ có ý nghĩa nếu artifact phát hành là artifact đã được kiểm tra. Không nên build lại bằng cấu hình khác sau khi gate pass mà không chạy lại kiểm tra tương ứng.

Một quy trình promotion an toàn có thể:

1. Build artifact từ commit được xác định.
2. Gắn commit SHA, build ID, dependency metadata và checksum.
3. Chạy test, scanner và quality gate trên đúng artifact/source revision.
4. Lưu artifact vào registry có quyền truy cập và integrity controls.
5. Sau approval, promote cùng artifact đã xác minh sang môi trường tiếp theo.
6. Ghi nhận ai phê duyệt và artifact digest được phát hành.

Nếu phải rebuild, cần xác minh build có tái lập hoặc chạy lại các kiểm tra bắt buộc. Không dùng tên file giống nhau làm bằng chứng hai artifact là một.

## 17. Retention, xóa dữ liệu và quyền truy cập

Log, report và artifact có thể được sao chép sang nhiều hệ thống: CI provider, object storage, scanner server, log aggregator và issue tracker. Cần lập bản đồ nơi dữ liệu được lưu.

Với mỗi loại dữ liệu, xác định:

- Owner và nhóm được truy cập.
- Mục đích thu thập và trường dữ liệu cần giữ.
- Nơi lưu, encryption và quyền tải xuống.
- Retention period và điều kiện xóa.
- Backup/replica có áp dụng cùng chính sách không.
- Cách xử lý legal hold hoặc incident investigation nếu có.
- Cách thu hồi link/token truy cập.

Không nên giữ raw report vô thời hạn chỉ vì storage còn chỗ. Ngược lại, log phục vụ audit hoặc điều tra có thể cần thời gian lưu theo chính sách. Hãy để security, legal và data owner xác định yêu cầu cho dữ liệu nhạy cảm.

## 18. Audit và giám sát hoạt động pipeline

Audit trail giúp trả lời ai đã chạy workflow, dùng credential nào, tạo artifact nào và ai đã phê duyệt ngoại lệ.

Các sự kiện đáng ghi nhận:

- Workflow/job bắt đầu, kết thúc, bị hủy hoặc retry.
- Repository/commit/run identity được xử lý.
- Credential identity hoặc role được sử dụng, không ghi giá trị secret.
- Artifact/report được tạo, tải xuống, thay thế hoặc xóa.
- Quyền repository, secret, runner hoặc environment được thay đổi.
- Quality gate bị override hoặc accepted risk được phê duyệt.
- Runner image, action/plugin hoặc policy version được nâng cấp.

Audit log cần chống sửa đổi trái phép, giới hạn quyền truy cập và tránh ghi payload nhạy cảm. Theo dõi các dấu hiệu bất thường như job PR truy cập secret, artifact được tải bởi actor không mong đợi hoặc token được dùng ngoài thời gian workflow.

## 19. Ví dụ thiết kế pipeline theo vùng tin cậy

Một repository nhận PR từ contributor bên ngoài và có workflow phát hành package. Có thể tách thành ba nhóm:

```mermaid
flowchart TD
    A[External or internal PR] --> B[Untrusted validation job]
    B --> C[Read-only checkout]
    C --> D[Build and tests without secrets]
    D --> E[Sanitized test and quality summary]
    E --> F[PR status / annotations]

    G[Protected branch commit] --> H[Trusted CI job]
    H --> I[Build and full analysis]
    I --> J[Quality gate]
    J --> K[Verified artifact + digest]

    K --> L[Approved release workflow]
    L --> M[Short-lived publish identity]
    M --> N[Package registry]
```

### Diễn giải

- PR validation chạy code không tin cậy với quyền đọc tối thiểu và không có production secrets.
- Summary được làm sạch trước khi publish lên PR.
- Protected branch CI chạy đầy đủ checks theo policy và tạo artifact gắn với commit.
- Release workflow chỉ nhận artifact đã xác minh, có approval và identity ngắn hạn.
- Publish credential không xuất hiện trong PR job hoặc test job.

Đây là kiến trúc tham chiếu. Cách cấu hình event, permission, artifact transfer và approval phải tuân theo nền tảng CI thực tế.

## 20. Xử lý sự cố lộ secret hoặc dữ liệu

Khi nghi ngờ secret, source hoặc report bị lộ, ưu tiên giảm tác động và giữ bằng chứng cần thiết.

Quy trình tham khảo:

1. **Phân loại sự cố:** loại dữ liệu, mức quyền, hệ thống có thể bị truy cập và phạm vi thời gian.
2. **Containment:** thu hồi/rotate credential, tắt workflow hoặc quyền truy cập liên quan khi cần.
3. **Bảo toàn bằng chứng:** giữ audit metadata và incident logs theo quy trình, tránh sao chép secret sang ticket công khai.
4. **Xác định phạm vi:** xem run ID, actor, artifact downloads, log access và dịch vụ mà credential có thể truy cập.
5. **Làm sạch:** xóa hoặc hạn chế log/artifact có dữ liệu nhạy cảm theo chính sách; kiểm tra bản sao và retention.
6. **Khắc phục nguyên nhân:** sửa script, permissions, masking/redaction, runner isolation hoặc workflow trigger.
7. **Xác minh:** chạy test với secret giả, kiểm tra log/artifact mới và xác nhận credential cũ không còn hiệu lực.
8. **Rút kinh nghiệm:** cập nhật runbook, alert và quy trình review.

Nếu có khả năng credential đã bị truy cập, không chỉ xóa log rồi tiếp tục. Cần đánh giá và thu hồi credential theo quy trình security incident của tổ chức.

## 21. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng token quyền rộng cho mọi job. | Một script bị compromise có thể truy cập nhiều tài nguyên. | Tách job và cấp quyền tối thiểu theo nhiệm vụ. |
| Coi masking là bảo đảm secret không lộ. | Secret biến đổi hoặc được in trong format khác có thể lọt log. | Ngăn log từ nguồn, redact và kiểm tra artifact. |
| Chạy PR từ fork với secrets. | Mã không tin cậy có thể truy cập credential. | Dùng workflow read-only, không secret và runner cách ly. |
| Upload toàn bộ workspace làm artifact. | Có thể chứa `.env`, cache, key hoặc dữ liệu không liên quan. | Chọn file đầu ra cụ thể và scan trước khi upload. |
| Publish raw vulnerability report công khai. | Tiết lộ vị trí và chi tiết điểm yếu. | Phân quyền raw report; chỉ publish summary đã làm sạch. |
| Dùng runner lâu dài cho cả job tin cậy và không tin cậy. | Workspace/process/cache có thể bị dùng chéo. | Dùng runner ephemeral và tách trust pool. |
| Chia sẻ cache giữa PR không tin cậy và release job. | Cache poisoning hoặc rò dữ liệu giữa job. | Tách cache theo trust level và xác minh integrity. |
| Dùng artifact PR cho release mà không xác minh. | Artifact có thể bị thay thế hoặc không thuộc commit đã kiểm tra. | Kiểm tra run identity, SHA, digest và approval. |
| Giữ log/report vô thời hạn. | Tăng thời gian và phạm vi phơi lộ dữ liệu. | Đặt retention theo phân loại và mục đích. |
| Xóa secret khỏi log nhưng không rotate credential. | Credential cũ vẫn có thể bị sử dụng. | Thu hồi/rotate và kiểm tra audit access. |

## 22. Checklist bảo vệ mã nguồn, report và log

### Dữ liệu và quyền truy cập

- [ ] Đã phân loại source, report, log, artifact và metadata.
- [ ] Có owner, audience và retention cho từng loại dữ liệu.
- [ ] Source và raw vulnerability report chỉ được chia sẻ với người có quyền.
- [ ] Summary công khai đã được làm sạch và không chứa chi tiết nhạy cảm.
- [ ] Link report yêu cầu xác thực và kiểm tra quyền phù hợp.

### Secret và log

- [ ] Không có secret trong source, workflow config, command, URL hoặc fixture.
- [ ] Secret được lấy từ secret store hoặc identity ngắn hạn.
- [ ] Chỉ job cần mới nhận credential.
- [ ] Không bật shell tracing hoặc dump environment trong job có secret.
- [ ] Log được redaction; masking chỉ là lớp bổ sung.
- [ ] Không ghi request/response body nhạy cảm hoặc payload khách hàng.
- [ ] Có quy trình revoke/rotate khi phát hiện lộ secret.

### Runner, artifact và mã không tin cậy

- [ ] PR từ fork chạy không có secret và token write.
- [ ] Job untrusted không dùng chung runner/workspace với job privileged.
- [ ] Runner được làm sạch hoặc ephemeral theo trust level.
- [ ] Cache được phân tách và không chia sẻ từ untrusted sang privileged job.
- [ ] Artifact được chọn lọc, gắn SHA/run identity và kiểm tra integrity.
- [ ] Release chỉ promote artifact đã xác minh và được phê duyệt.

### Vận hành và audit

- [ ] Scanner/plugin/action được phê duyệt và pin version phù hợp.
- [ ] Audit ghi nhận run, actor, artifact và thay đổi quyền mà không ghi secret.
- [ ] Log/report có retention và access policy rõ.
- [ ] Có alert hoặc quy trình điều tra truy cập bất thường.
- [ ] Có runbook xử lý secret leak và data exposure.

Bảo vệ pipeline continuous inspection là bảo vệ toàn bộ đường đi của dữ liệu, từ source checkout đến scanner, report, log và artifact. Khi dữ liệu được phân loại, mỗi job chỉ có quyền cần thiết, secret không xuất hiện trong đầu ra, mã không tin cậy được cách ly và artifact được gắn với đúng revision, pipeline có thể cung cấp bằng chứng chất lượng mà không mở rộng rủi ro rò rỉ hoặc lạm dụng quyền.
