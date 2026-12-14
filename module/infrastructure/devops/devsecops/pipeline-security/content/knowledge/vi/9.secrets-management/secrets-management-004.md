# Giữ bí mật ngoài Git, ảnh máy chạy và gói kết quả

Pipeline CI/CD cần credential để tải dependency riêng tư, ký artifact, đẩy package lên registry hoặc triển khai ứng dụng. Những credential này thường được gọi là secret: token, mật khẩu, khóa API, khóa riêng, chứng thư, connection string và thông tin xác thực khác. Nếu secret xuất hiện trong Git, ảnh máy chạy (machine image) hoặc gói kết quả (artifact), nó có thể tồn tại lâu hơn job đã sử dụng, bị sao chép qua nhiều hệ thống và khó thu hồi hết.

Quản lý secret an toàn đòi hỏi kiểm soát toàn bộ vòng đời: nơi lưu, cách cấp cho job, thời gian tồn tại, nơi có thể bị sao chép, cách phát hiện rò rỉ và quy trình thu hồi. Git, image runner và artifact đều có đặc tính lưu trữ hoặc phân phối khác nhau, nhưng cùng một nguyên tắc áp dụng: chỉ đưa secret vào đúng tiến trình cần dùng, trong thời gian cần thiết, qua kênh được kiểm soát; không đóng gói secret vào đầu ra có thể được lưu hoặc chia sẻ.

## 1. Vì sao Git, image và artifact là nơi rò rỉ đặc biệt nguy hiểm

Một secret có thể được đưa vào pipeline có chủ ý, nhưng sau đó bị lưu ngoài dự kiến. File `.env` được commit rồi xóa ở commit sau vẫn còn trong lịch sử Git. Token được thêm vào image trong lúc build có thể còn trong layer cũ dù file đã bị xóa ở layer mới. File cấu hình được tạo trong workspace có thể bị gom vào artifact vì bước đóng gói dùng wildcard. Log che một chuỗi secret có thể vẫn để lộ giá trị đã encode, chia nhỏ hoặc biến đổi.

Các nơi cần kiểm soát gồm:

- **Git và lịch sử repository:** file cấu hình, script, commit, tag, branch, pull request, fork, mirror và bản clone.
- **Ảnh máy chạy:** AMI hoặc VM image, image container của runner, image build, snapshot đĩa, template máy và layer của image.
- **Workspace và cache:** thư mục làm việc, home directory, package manager cache, build cache, temporary file và volume dùng chung.
- **Gói kết quả:** binary, package, container image, archive, log, test report, crash dump, SBOM, manifest và metadata.
- **Dịch vụ lưu trữ:** artifact store, registry, object storage, cache backend, backup và hệ thống phân phối nội bộ.
- **Công cụ quan sát:** log tập trung, trace, telemetry, error report và bản ghi lệnh của runner.

Secret rò rỉ ở một nơi có thể lan sang nhiều bản sao. Ví dụ, file cấu hình được commit có thể xuất hiện trong fork, mirror và backup; image runner được nhân bản cho nhiều job có thể mang cùng một khóa; artifact bị tải xuống vào máy cá nhân có thể tiếp tục tồn tại sau khi quyền truy cập bị thu hồi. Vì vậy, xóa một file ở repository hiện tại không hoàn tất xử lý rò rỉ.

## 2. Phân biệt secret với cấu hình không nhạy cảm

Không phải mọi giá trị cấu hình đều là secret. URL dịch vụ công khai, tên môi trường, feature flag hoặc ID dự án có thể không cần bảo vệ như mật khẩu. Ngược lại, một giá trị không mang tên “password” vẫn có thể cấp quyền truy cập, chẳng hạn URL có embedded credential, token trong query string, private key hoặc cookie phiên.

Hãy phân loại theo khả năng cấp quyền và tác động nếu bị lộ:

| Nhóm dữ liệu | Ví dụ | Cách xử lý |
|---|---|---|
| Secret xác thực | Password, API token, access key, refresh token | Lưu trong secret manager; cấp theo job và thời hạn ngắn; không đưa vào Git/image/artifact |
| Khóa mật mã | Private signing key, SSH private key, TLS private key | Giữ trong KMS/HSM hoặc dịch vụ ký; hạn chế xuất khóa; kiểm toán thao tác ký |
| Chứng thư và cấu hình kết nối | Client certificate, connection string có credential | Bảo vệ phần bí mật; cấp file tạm có quyền chặt nếu ứng dụng yêu cầu |
| Dữ liệu nhạy cảm | Dump chứa dữ liệu người dùng, log có thông tin xác thực | Giới hạn truy cập, giảm dữ liệu, mã hóa và thời hạn lưu |
| Cấu hình không nhạy cảm | Tên môi trường, endpoint công khai, cờ build | Quản lý bằng cấu hình có review; vẫn kiểm tra tính toàn vẹn |

Một giá trị được đánh dấu là “secret” trong giao diện CI không tự bảo đảm nó được giữ bí mật ở mọi bước. Khi secret được đưa vào shell, process con, file, cache hoặc artifact, các hệ thống đó có thể lưu hoặc phát tán giá trị. Cần đánh giá toàn bộ đường đi sau khi secret được cấp.

## 3. Giữ secret ngoài Git và lịch sử repository

Không commit secret vào repository, kể cả repository private. Quyền truy cập có thể mở rộng theo thời gian; clone, fork, mirror, backup và bản tải về tạo thêm bản sao khó kiểm soát. Lịch sử Git giữ lại nội dung cũ sau khi file bị xóa hoặc sửa, nên việc sửa commit mới không loại bỏ secret đã từng được đưa vào repository.

Các biện pháp phòng ngừa:

- Lưu secret trong secret manager hoặc kho credential được quản lý; trong CI, tham chiếu secret theo tên thay vì ghi giá trị vào file cấu hình.
- Thêm file chứa secret cục bộ như `.env`, private key và file credential vào `.gitignore`, đồng thời cung cấp file mẫu chỉ chứa tên biến hoặc giá trị giả.
- Dùng secret scanning ở pre-commit, pull request và trên lịch sử repository; bật cơ chế phát hiện ở nền tảng lưu trữ mã nếu có.
- Bảo vệ branch, yêu cầu review và kiểm tra thay đổi đối với file cấu hình, workflow, script và file ignore.
- Tránh ghi secret vào test fixture, ví dụ tài liệu, snapshot, log kiểm thử hoặc file cấu hình mặc định.
- Dùng credential giả lập hoặc credential dành riêng cho môi trường test thay cho secret production.
- Kiểm tra cả file đã theo dõi, file mới chưa theo dõi và nội dung được sinh trước khi commit.

Ví dụ cấu trúc repository:

```text
service/
  .env.example       # Chỉ chứa tên biến và giá trị minh họa
  .gitignore         # Loại file secret cục bộ khỏi Git
  config/
    app.example.yml  # Không có credential thật
  src/
  ci/
```

File `.gitignore` là một biện pháp hỗ trợ, không phải ranh giới bảo mật. Nó không tự loại bỏ file đã được Git theo dõi, không ngăn người dùng thêm file bằng thao tác cưỡng bức và không quét secret trong nội dung khác. Cần kết hợp kiểm tra trạng thái repository, scanning và quy trình review.

Ví dụ nội dung ignore:

```gitignore
.env
.env.*
!.env.example
*.pem
*.key
credentials.json
service-account*.json
```

Danh sách mẫu phải được điều chỉnh theo dự án. Không ignore mọi file `*.pem` một cách máy móc nếu repository cần chứng thư công khai đã được kiểm soát; thay vào đó phân biệt rõ private key, certificate public và fixture giả lập. Quan trọng là không đưa private key hoặc credential thật vào Git.

## 4. Phát hiện secret trước và sau khi commit

Secret scanning tìm các chuỗi có hình dạng credential hoặc dùng quy tắc nhận diện riêng của nhà cung cấp. Có thể chạy tại nhiều điểm:

1. **Trên máy phát triển:** hook pre-commit giúp ngăn vô tình thêm secret.
2. **Trong pull request:** quét diff và file được thêm hoặc sửa trước khi hợp nhất.
3. **Trên repository:** quét định kỳ branch, tag và lịch sử theo khả năng công cụ.
4. **Trong artifact và image:** quét file, layer, cấu hình và metadata trước khi phát hành.
5. **Trên hệ thống log:** phát hiện mẫu credential trong log hoặc telemetry, có cơ chế che dữ liệu phù hợp.

Không có công cụ nào phát hiện được mọi secret. Credential tùy biến, giá trị đã mã hóa, token bị chia nhỏ hoặc chuỗi nằm trong định dạng nhị phân có thể bị bỏ sót. Vì vậy, scanning phải bổ sung cho việc giới hạn nơi secret được phép xuất hiện. Một kết quả quét sạch chỉ cho biết công cụ không phát hiện mẫu thuộc phạm vi của nó.

Khi công cụ phát hiện secret, cần phân loại xem đó là credential thật, fixture giả hay chuỗi không nhạy cảm. Với credential thật, ưu tiên thu hồi hoặc xoay vòng ngay; sau đó mới xử lý lịch sử và bản sao. Không chỉ xóa chuỗi khỏi file mới rồi tiếp tục sử dụng credential cũ.

## 5. Vì sao không nhúng secret vào ảnh máy chạy

Ảnh máy chạy giúp chuẩn hóa môi trường runner: hệ điều hành, runtime, compiler, agent và công cụ build. Nếu secret được đưa vào image để tiện sử dụng, mọi máy được tạo từ image có thể nhận cùng credential. Image còn có thể được sao chép vào registry, snapshot, backup hoặc cache. Người có quyền tải image hoặc kiểm tra layer có thể trích xuất secret mà không cần chạy job.

Không đưa các dữ liệu sau vào image nền hoặc image runner:

- SSH private key, cloud access key, service account key và API token.
- File `.env`, credential helper, package manager token hoặc file cấu hình chứa mật khẩu.
- Chứng thư có private key hoặc file keystore chứa khóa không được bảo vệ.
- Token đăng nhập registry, cookie phiên hoặc thông tin xác thực của tài khoản dịch vụ.
- Secret được copy vào image trong build rồi bị xóa ở một layer sau.

Image nền nên chứa phần mềm và cấu hình không bí mật, có thể tái tạo và kiểm soát phiên bản. Khi job cần truy cập một dịch vụ, hãy cấp credential lúc chạy từ secret manager hoặc federation. Mỗi job nhận danh tính riêng, và runner nên được hủy hoặc làm sạch sau khi job kết thúc.

## 6. Secret có thể tồn tại trong layer dù file đã bị xóa

Container image được tạo từ nhiều layer. Một lệnh `COPY` hoặc `RUN` có thể tạo layer chứa secret; lệnh xóa file ở layer sau chỉ tạo thay đổi mới, không nhất thiết loại bỏ dữ liệu khỏi layer trước. Người có image có thể tải và kiểm tra các layer cũ.

Ví dụ không an toàn:

```dockerfile
# Không an toàn: secret bị ghi vào layer của image
COPY deploy-token.txt /tmp/deploy-token.txt
RUN deploy-tool login --token-file /tmp/deploy-token.txt
RUN rm -f /tmp/deploy-token.txt
```

Xóa file ở lệnh cuối không chứng minh token đã biến mất khỏi image. Cách đúng là không đưa token vào build context hoặc layer. Nếu build cần secret để tải dependency riêng tư, sử dụng cơ chế secret mount của build engine và xác minh secret không được ghi vào layer, cache hoặc log.

Ví dụ minh họa với BuildKit:

```dockerfile
# syntax=docker/dockerfile:1.7
FROM build-base:stable AS build
WORKDIR /src
COPY package-manifest.json package-lock.json ./
RUN --mount=type=secret,id=package_token \
    PACKAGE_TOKEN_FILE=/run/secrets/package_token \
    ./ci/install-private-dependencies.sh
COPY . .
RUN ./ci/build.sh
```

Secret mount chỉ cung cấp file cho bước build trong thời gian lệnh chạy; nó không tự bảo đảm script không sao chép hoặc in secret. Script phải đọc secret từ file được mount, tránh echo nội dung và không ghi credential vào cấu hình package manager tồn tại trong layer. Cần kiểm tra cache, log và output của build để chắc chắn secret không bị lưu ngoài ý muốn.

## 7. Phân biệt build-time secret và runtime secret

Build-time secret chỉ cần trong lúc tạo artifact, ví dụ token đọc package registry riêng tư hoặc khóa truy cập nguồn phụ thuộc. Runtime secret chỉ cần khi ứng dụng đang chạy, ví dụ credential kết nối cơ sở dữ liệu hoặc khóa gọi dịch vụ. Hai loại này có vòng đời và nơi cấp khác nhau.

| Loại | Ví dụ | Cách cấp phù hợp | Điều cần tránh |
|---|---|---|---|
| Build-time | Token đọc package registry | Secret mount tạm thời hoặc credential ngắn hạn trong job build | Ghi vào image, layer, build arg, cache hoặc file cấu hình được đóng gói |
| Signing | Quyền ký package hoặc container | KMS/HSM hoặc dịch vụ ký với danh tính workload | Copy private key vào runner image hoặc artifact |
| Publish-time | Quyền ghi registry phát hành | OIDC/workload identity hoặc token ngắn hạn cho job publish | Dùng chung token quản trị dài hạn giữa các workflow |
| Deploy-time | Credential triển khai vào một môi trường | Federation theo workflow và environment, quyền giới hạn | Nhúng credential vào image hoặc gói release |
| Runtime application | DB password, API credential của ứng dụng | Secret manager/runtime platform cấp cho workload khi khởi động | Đưa secret production vào artifact hoặc image ứng dụng |

Một artifact có thể được triển khai ở nhiều môi trường. Nếu secret production đã được đóng gói trong artifact, artifact sẽ mang credential đó đến mọi nơi được tải hoặc kiểm tra. Hãy tạo artifact không chứa runtime secret; môi trường đích cấp secret khi ứng dụng khởi chạy thông qua secret manager hoặc cơ chế cấu hình runtime.

## 8. Cấp secret cho job theo nguyên tắc tối thiểu

Job chỉ nên nhận secret cần cho nhiệm vụ cụ thể. Job lint hoặc unit test thường không cần credential production. Job tải dependency riêng tư có thể chỉ cần quyền đọc một namespace package. Job deploy cần quyền cập nhật một ứng dụng trong một môi trường, không cần quyền quản trị toàn cloud account.

Một số nguyên tắc:

- Chỉ khai báo secret ở job hoặc step cần dùng, không đưa toàn bộ secret vào cấp workflow.
- Dùng secret riêng theo môi trường và mục đích; tránh tái sử dụng cùng một token cho dev, staging và production.
- Ưu tiên OIDC/workload identity để nhận credential ngắn hạn khi nhà cung cấp hỗ trợ.
- Giới hạn token theo repository, workflow, ref, audience và environment theo claims đáng tin.
- Không cấp secret cho pull request từ fork hoặc job chạy mã chưa được tin cậy.
- Tách job chạy mã không tin cậy khỏi job có secret; không dùng chung workspace hoặc runner có thể đọc lẫn nhau.
- Xoay vòng và thu hồi credential theo vòng đời, thay đổi nhân sự, sự cố và chính sách của hệ thống.

Nếu nền tảng CI có cơ chế environment protection, hãy yêu cầu phê duyệt trước khi job nhận secret production. Phê duyệt phải gắn với môi trường và bản phát hành cụ thể. Một biến input như `DEPLOY_PROD=true` không thay thế việc kiểm tra người phê duyệt hoặc quyền của job.

## 9. Truy xuất secret từ secret manager khi chạy

Secret manager tập trung vòng đời và quyền truy cập của secret. Thay vì lưu giá trị trong Git hoặc image, job xác thực với secret manager bằng danh tính workload, sau đó lấy đúng secret cần thiết. Có thể dùng credential ngắn hạn và chính sách theo path, project, environment hoặc tên secret.

Luồng tham khảo:

```mermaid
sequenceDiagram
    participant Job as CI job
    participant CI as CI identity issuer
    participant SM as Secret manager
    participant Target as Registry hoặc môi trường đích
    Job->>CI: Yêu cầu token cho audience secret manager
    CI-->>Job: Token danh tính ngắn hạn
    Job->>SM: Xác thực và yêu cầu secret theo policy
    SM->>SM: Kiểm tra issuer, subject, workflow và quyền đọc
    SM-->>Job: Secret được cấp trong phạm vi cho phép
    Job->>Target: Thực hiện tác vụ cần secret
    Job->>Job: Xóa tham chiếu tạm và kết thúc job
```

Secret manager cần xác thực cả workload lẫn quyền đọc secret cụ thể. Không cho phép một token chỉ cần đọc registry lại có quyền đọc toàn bộ secret của tổ chức. Nên có audit log cho biết secret nào được truy cập, bởi principal nào, từ workflow/run nào và vào thời điểm nào; log không được chứa giá trị secret.

Ví dụ pseudocode:

```sh
set -eu

# Lấy secret qua danh tính workload đã được xác minh.
# Giá trị được giữ trong file tạm với quyền hạn chế nếu công cụ cần file.
umask 077
secret_file="$(mktemp)"
trap 'rm -f "$secret_file"' EXIT

secret-manager read --name "package-read-token" > "$secret_file"
PACKAGE_TOKEN_FILE="$secret_file" ./ci/fetch-private-dependencies.sh
```

Đây là ví dụ minh họa; cách xác thực với secret manager và xử lý file tạm cần theo nền tảng thực tế. Nếu thư viện hỗ trợ nhận secret qua file descriptor hoặc pipe, ưu tiên cách đó để tránh lưu file. `trap` hỗ trợ dọn dẹp khi shell kết thúc bình thường, nhưng không phải cơ chế xóa an toàn tuyệt đối trên mọi filesystem hoặc khi runner bị dừng đột ngột. Runner tạm thời và phân vùng workspace vẫn rất quan trọng.

## 10. Không để secret đi vào build context, cache và output

Build context thường được gửi đến daemon hoặc dịch vụ build. Nếu context chứa `.env`, file key hoặc thư mục credential, chúng có thể được gửi đi ngay cả khi Dockerfile không dùng trực tiếp. Dùng `.dockerignore` hoặc cơ chế loại trừ tương ứng để loại file nhạy cảm, đồng thời kiểm tra context thực tế.

Ví dụ `.dockerignore`:

```dockerignore
.git
.env
.env.*
!.env.example
*.pem
*.key
credentials.json
.ssh/
.aws/
```

Danh sách này cần điều chỉnh theo cấu trúc dự án và không thay thế kiểm tra artifact. Build context có thể được tạo bởi script hoặc công cụ khác, vì vậy cần xác nhận file secret không nằm trong tập file gửi cho builder.

Cache cũng có thể lưu file cấu hình package manager, token, biến môi trường hoặc output trung gian. Không cache thư mục có chứa secret. Nếu công cụ cần cache dependency riêng tư, hãy bảo đảm cache chỉ lưu nội dung package đã tải và không giữ credential; phân vùng cache theo repository và mức tin cậy, đồng thời giới hạn quyền đọc/ghi.

Không đưa secret vào job output, artifact manifest, test report hoặc biến môi trường được export cho job sau. Job sau cần credential thì phải tự nhận từ secret manager bằng danh tính riêng. Không dùng artifact làm phương tiện truyền secret giữa các job.

## 11. Ngăn secret xuất hiện trong log và báo cáo

Log thường được lưu lâu, được lập chỉ mục và chia sẻ cho nhiều người hơn workspace. Secret có thể xuất hiện do lệnh bật debug, in biến môi trường, stack trace, error message, HTTP request header hoặc công cụ package manager hiển thị URL có token.

Thực hành an toàn:

- Không dùng `set -x`, verbose/debug mode hoặc dump toàn bộ environment trong job có secret trừ khi đã đánh giá và che dữ liệu phù hợp.
- Không echo secret, command line chứa secret hoặc URL có credential.
- Không đưa token vào đối số process nếu hệ điều hành hoặc công cụ giám sát có thể hiển thị command line.
- Cấu hình logger để loại header `Authorization`, cookie và trường nhạy cảm trước khi ghi.
- Tránh đưa secret vào exception message, test snapshot, report hoặc trace.
- Dùng cơ chế masking của CI như lớp bảo vệ bổ sung, không coi đó là biện pháp duy nhất.
- Kiểm tra log và artifact đầu ra trong thử nghiệm với secret giả để xác nhận không bị rò.

Masking thường dựa trên việc tìm giá trị đã đăng ký. Nếu secret được base64, URL-encode, chia thành nhiều đoạn hoặc biến đổi, masking có thể không nhận diện được. Cách an toàn nhất là tránh tạo log chứa giá trị nhạy cảm ngay từ đầu.

## 12. Kiểm tra gói kết quả trước khi xuất bản

Artifact là đầu ra có thể được lưu, tải xuống, ký, chia sẻ hoặc triển khai. Trước khi xuất bản, pipeline cần xác định rõ file nào được phép đưa vào gói và file nào phải bị loại. Không nên dùng wildcard quá rộng như đóng gói toàn bộ workspace nếu workspace có thể chứa `.env`, file tạm, credential hoặc log debug.

Ưu tiên allowlist file đầu ra:

```text
release-package/
  bin/service
  config/app.example.yml
  docs/
  manifest.json
```

Không đóng gói:

- `.env`, file secret, token, private key và credential helper.
- Thư mục home, `.ssh`, `.aws`, `.config` hoặc thư mục cache của runner.
- File tạm, crash dump, core dump hoặc log debug có thể chứa dữ liệu nhạy cảm.
- Test fixture chứa credential thật hoặc dữ liệu sản xuất.
- File cấu hình nội bộ không thuộc bản phát hành.

Trước khi publish, quét file tree và nội dung archive; kiểm tra tên, loại file, kích thước và metadata. Với container image, quét tất cả layer và cấu hình image, không chỉ filesystem cuối cùng. Với package, kiểm tra cả file nén lồng nhau nếu quy trình cho phép. Nếu phát hiện secret, dừng phát hành, cách ly artifact và điều tra nguồn tạo.

## 13. Kiểm soát secret trong container image và metadata

Container image có thể rò secret qua nhiều bề mặt:

- Layer filesystem, kể cả layer không còn xuất hiện trong filesystem cuối.
- Dockerfile history hoặc build command có chứa giá trị.
- Image environment variables và labels.
- Build arguments được ghi vào metadata hoặc cache tùy builder.
- File cấu hình package manager hoặc credential helper.
- Log build, provenance hoặc attestation nếu script đưa secret vào tham số.

Không truyền secret qua `ARG` hoặc `ENV` để sử dụng trong Dockerfile. Các giá trị đó có thể xuất hiện trong metadata, history, config hoặc bị giữ trong image. Dùng secret mount dành cho build, giới hạn quyền truy cập và bảo đảm script không sao chép giá trị vào layer. Runtime secret nên được cấp khi container chạy từ secret manager hoặc nền tảng điều phối.

Quy trình kiểm tra image nên bao gồm:

1. Kiểm tra Dockerfile/build definition để phát hiện `COPY` hoặc `ADD` file credential và tham số nhạy cảm.
2. Quét build context để tìm file secret trước khi build.
3. Quét image cuối và layer để phát hiện mẫu credential.
4. Kiểm tra image config, environment, labels và history.
5. Xác minh build cache không chứa secret có thể được phục hồi bởi job khác.
6. Lưu digest image, kết quả quét và provenance; chỉ publish khi gate đạt.

Không nên dựa vào một scanner duy nhất. Một số secret có định dạng tùy biến hoặc nằm trong binary, file nén lồng nhau và dữ liệu đã mã hóa. Hãy kết hợp quy trình build không đưa secret vào context, chính sách Dockerfile, quét layer và kiểm toán quyền truy cập.

## 14. Gói kết quả, SBOM và provenance không được chứa credential

SBOM và provenance hỗ trợ truy nguyên thành phần và cách artifact được tạo. Chúng nên chứa metadata cần thiết như tên package, version, digest, nguồn commit, workflow và builder identity. Không đưa token, private key, password, nội dung secret hoặc URL có credential vào trường mô tả, tham số build, annotation hay log được đính kèm.

Trước khi tạo và lưu attestation:

- Kiểm tra tham số build và environment không chứa secret.
- Loại bỏ header, query parameter hoặc URL có embedded credential khỏi metadata.
- Chỉ ghi ID tham chiếu secret hoặc tên secret logic nếu cần truy nguyên, không ghi giá trị.
- Xem xét các trường do script hoặc tool tùy chỉnh sinh ra.
- Bảo vệ khóa ký trong KMS/HSM hoặc dịch vụ ký; không đính kèm private key vào artifact.
- Xác minh artifact và attestation không chứa file credential trước khi phát hành.

Chữ ký artifact không bảo đảm artifact không có secret. Chữ ký chỉ chứng minh mối quan hệ với khóa ký và nội dung được ký. Security gate cần có kiểm tra riêng về secret và nội dung package.

## 15. Xử lý khi secret đã lọt vào Git, image hoặc artifact

Khi phát hiện secret thật, ưu tiên giảm khả năng sử dụng credential bị lộ. Xóa file hoặc rewrite lịch sử là việc dọn dẹp dữ liệu; nó không thu hồi quyền mà credential đang đại diện.

Quy trình ứng phó nên:

1. Xác định loại secret, chủ sở hữu, hệ thống đích, quyền và thời hạn.
2. Thu hồi hoặc xoay vòng credential ngay theo khả năng của hệ thống; tạo credential thay thế có phạm vi hẹp.
3. Kiểm tra log truy cập để xác định credential có bị sử dụng ngoài dự kiến không.
4. Xác định mọi bản sao: Git history, fork, mirror, clone, image, layer, snapshot, cache, artifact store, backup và log.
5. Cách ly hoặc thu hồi image/artifact bị ảnh hưởng; ngăn pipeline tiếp tục triển khai chúng.
6. Làm sạch repository hoặc lịch sử theo quy trình của tổ chức sau khi credential đã bị vô hiệu hóa.
7. Xây dựng lại image và artifact từ nguồn sạch, xác minh digest và provenance mới.
8. Rà soát nguyên nhân, cập nhật scanning, allowlist đóng gói, secret injection và quyền job.

Nếu private signing key bị lộ, cần đánh giá cả chữ ký đã tạo và khả năng tin cậy của artifact liên quan. Nếu token cloud bị lộ, xem xét phạm vi quyền và các thao tác đã thực hiện trong thời gian hiệu lực. Nếu secret xuất hiện trong image runner, cần thay image, vô hiệu hóa image cũ và xác định các runner được tạo từ image đó.

Không đưa secret bị lộ vào ticket hoặc báo cáo điều tra. Ghi loại credential, ID, vị trí, thời gian, digest hoặc fingerprint phù hợp; lưu giá trị nhạy cảm trong hệ thống xử lý sự cố có quyền hạn chế nếu thực sự cần.

## 16. Vai trò và trách nhiệm trong vòng đời secret

Quản lý secret là trách nhiệm phối hợp giữa nhóm phát triển, nhóm nền tảng CI/CD, nhóm bảo mật và chủ sở hữu hệ thống đích. Cần có người chịu trách nhiệm cho từng secret, nơi lưu, chính sách cấp và quy trình xoay vòng.

| Vai trò | Trách nhiệm chính |
|---|---|
| Chủ sở hữu ứng dụng | Xác định secret ứng dụng cần, quyền tối thiểu và thời hạn; phối hợp xoay vòng |
| Nhóm nền tảng CI/CD | Cấu hình secret manager integration, runner, masking, quyền job và artifact policy |
| Nhóm bảo mật | Định nghĩa tiêu chuẩn, scanning, ngoại lệ, giám sát và quy trình ứng phó |
| Chủ sở hữu cloud/registry | Giới hạn trust policy, permission policy, resource policy và audit |
| Người review workflow | Kiểm tra thay đổi trigger, secret scope, build context, image và bước publish |

Mỗi secret nên có mục đích, owner, hệ thống đích, phạm vi quyền, nơi lưu, workflow được phép dùng, thời hạn hoặc lịch xoay vòng và hướng dẫn thu hồi. Secret không còn dùng cần được thu hồi thay vì để tồn tại như credential dự phòng không có chủ sở hữu.

## 17. Checklist trước khi build và phát hành

Trước khi cho phép pipeline tạo image hoặc artifact phát hành, hãy xác nhận:

- [ ] Repository không chứa secret thật trong file hiện tại hoặc lịch sử đã được quét theo chính sách.
- [ ] File mẫu và tài liệu chỉ dùng placeholder; file secret cục bộ được ignore và không được theo dõi.
- [ ] Secret được lấy từ secret manager hoặc federation trong job cần dùng.
- [ ] Job không tin cậy không nhận secret phát hành hoặc credential production.
- [ ] Runner image và image build không chứa private key, token, `.env` hoặc credential helper.
- [ ] Secret không được truyền qua Docker build args, image ENV, layer, cache hoặc build context.
- [ ] Build-time secret và runtime secret được tách riêng.
- [ ] Workspace, cache và file tạm không giữ credential sau job.
- [ ] Log, trace, test report và crash dump không chứa secret hoặc dữ liệu xác thực.
- [ ] Artifact được đóng gói theo allowlist và quét trước khi publish.
- [ ] Container image được kiểm tra layer, config, history và digest.
- [ ] SBOM/provenance chỉ chứa metadata cần thiết, không chứa credential.
- [ ] Artifact được gắn digest bất biến và kết quả kiểm tra secret.
- [ ] Có quy trình thu hồi/xoay vòng và xác định bản sao nếu phát hiện rò rỉ.

## 18. Nguyên tắc áp dụng

Không lưu secret trong Git, image runner, image ứng dụng hoặc gói kết quả. Git history, container layer, cache và artifact có thể giữ dữ liệu lâu sau khi file bị xóa hoặc job kết thúc. Hãy lưu secret trong hệ thống quản lý chuyên dụng, cấp cho job theo danh tính và quyền tối thiểu, ưu tiên credential ngắn hạn, đồng thời giữ build-time secret tách khỏi runtime secret.

Trước khi tạo image hoặc artifact, kiểm tra build context, layer, metadata, cache, log và danh sách file được đóng gói. Khi secret bị lộ, thu hồi hoặc xoay vòng credential trước, sau đó xác định và xử lý toàn bộ bản sao. Cách tiếp cận này bảo vệ cả giá trị secret lẫn chuỗi cung ứng artifact, từ lúc pipeline lấy đầu vào đến khi phần mềm được phát hành và triển khai.
