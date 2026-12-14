# Tách cấu hình công khai khỏi thông tin xác thực và dữ liệu nhạy cảm

Pipeline CI/CD cần nhiều loại dữ liệu để hoạt động: tên môi trường, cờ tính năng, địa chỉ dịch vụ, tham số build, token truy cập, khóa ký, thông tin kết nối và dữ liệu kiểm thử. Những giá trị này không có cùng mức độ nhạy cảm. Nếu đưa tất cả vào file cấu hình, biến môi trường hoặc tham số workflow mà không phân loại, secret có thể bị commit vào repository, in ra log, đóng gói trong image hoặc lưu trong artifact. Ngược lại, nếu giấu cả cấu hình thông thường trong secret store, việc review, tái lập build và kiểm toán sẽ khó khăn hơn.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần phân biệt rõ **cấu hình không chứa bí mật**, **thông tin xác thực (secret/credential)** và **dữ liệu nhạy cảm**. Mỗi loại cần vị trí lưu trữ, quyền truy cập, vòng đời và cách truyền vào job phù hợp. Mục tiêu là để pipeline có đủ thông tin vận hành, đồng thời chỉ tiến trình được phép mới có thể sử dụng dữ liệu nhạy cảm trong thời gian cần thiết.

## 1. Phân biệt ba nhóm dữ liệu

### 1.1. Cấu hình không chứa bí mật

Cấu hình không chứa bí mật mô tả cách ứng dụng hoặc pipeline hoạt động nhưng không cho phép người đọc trực tiếp xác thực, giải mã hay truy cập trái phép vào tài nguyên. Ví dụ:

- Tên môi trường như `development`, `staging`, `production`.
- Cờ tính năng, chế độ chạy, timeout, số lần retry và giới hạn tài nguyên.
- Phiên bản runtime, tên job, tên service và tham số build không nhạy cảm.
- Đường dẫn file cấu hình, tên queue, tên bucket hoặc tên registry khi chính sách phân loại cho phép công khai trong repository.
- Cấu hình kiểm tra, ngưỡng chất lượng và định nghĩa security gate.

Những giá trị này thường có thể được version hóa cùng mã nguồn để review, so sánh và tái lập. Tuy nhiên, một giá trị không phải mật khẩu vẫn có thể nhạy cảm theo ngữ cảnh. Tên nội bộ, topology mạng, endpoint quản trị hoặc thông tin về môi trường chưa công bố có thể giúp đối tượng xấu lập bản đồ hệ thống. Hãy áp dụng phân loại dữ liệu của tổ chức trước khi xem một cấu hình là công khai.

### 1.2. Thông tin xác thực và secret

Secret là dữ liệu có thể cấp quyền, chứng minh danh tính hoặc giúp giải mã dữ liệu được bảo vệ. Ví dụ:

- Mật khẩu, API key, access token, refresh token và session cookie.
- Khóa riêng SSH, khóa ký artifact, khóa mã hóa và private key của chứng thư.
- Credential database, registry, cloud, cluster và tài khoản dịch vụ.
- Token do hệ thống CI cấp có quyền ghi repository, phát hành package hoặc triển khai.
- Thông tin dùng để kết nối VPN, proxy có xác thực hoặc dịch vụ quản trị.

Secret phải được lưu trong secret manager hoặc kho credential được tổ chức phê duyệt. Không đưa secret thật vào file cấu hình version hóa, mã nguồn, Dockerfile, tham số dòng lệnh, URL, log, báo cáo hoặc artifact. Không xem việc đổi tên biến thành `*_SECRET` là một biện pháp bảo vệ; giá trị vẫn cần được lưu và truyền qua kênh có kiểm soát.

### 1.3. Dữ liệu nhạy cảm không phải credential

Dữ liệu nhạy cảm có thể không cấp quyền truy cập nhưng vẫn gây hại nếu bị tiết lộ hoặc sửa đổi. Ví dụ gồm dữ liệu cá nhân, dữ liệu khách hàng, dữ liệu production, bản dump database, log chứa thông tin định danh, báo cáo lỗ hổng chưa công bố, cấu hình bảo mật nội bộ và metadata phát hành. Cần phân loại theo mức độ ảnh hưởng, giới hạn quyền đọc, mã hóa khi lưu/truyền và đặt thời hạn lưu giữ.

| Nhóm | Ví dụ | Nơi lưu phù hợp | Cách kiểm soát chính |
|---|---|---|---|
| Cấu hình không bí mật | Cờ tính năng, timeout, phiên bản tool, tham số build | Repository, file cấu hình được review, biến pipeline thông thường | Review thay đổi, kiểm soát integrity và quyền ghi |
| Secret/credential | Token, mật khẩu, khóa riêng, API key | Secret manager, kho credential CI hoặc hệ thống quản lý khóa | Quyền tối thiểu, thời hạn ngắn, audit, rotation và thu hồi |
| Dữ liệu nhạy cảm | Dữ liệu khách hàng, log riêng tư, báo cáo bảo mật | Kho dữ liệu được phê duyệt, storage mã hóa hoặc hệ thống quản lý hồ sơ | Phân loại, giới hạn truy cập, mã hóa, masking và retention |

Một file có thể chứa nhiều nhóm dữ liệu. Khi đó hãy tách các trường nhạy cảm ra khỏi file hoặc áp dụng quyền bảo vệ theo mức nhạy cảm cao nhất của nội dung được lưu.

## 2. Xác định dữ liệu theo vòng đời pipeline

Việc phân loại cần được thực hiện từ lúc tạo cấu hình đến khi artifact và log bị xóa. Hãy lập danh mục cho từng giai đoạn:

1. **Repository:** file YAML/JSON/TOML, `.env`, lockfile, script, workflow, manifest và file mẫu.
2. **Điều phối workflow:** input thủ công, biến cấp repository/tổ chức, context của sự kiện và tham số reusable workflow.
3. **Runner:** biến môi trường, file tạm, workspace, cache, process argument, shell history và credential helper.
4. **Build/test:** dependency, package hook, dữ liệu fixture, cấu hình test, token truy cập dịch vụ và dữ liệu được tải xuống.
5. **Đóng gói:** Docker build context, image layer, binary, archive, SBOM, provenance, log và báo cáo.
6. **Phát hành/triển khai:** credential registry/cloud, tham số môi trường, secret runtime, manifest và bản ghi phê duyệt.
7. **Vận hành và lưu trữ:** log triển khai, telemetry, crash dump, backup, artifact cũ và bản sao lưu.

Ở mỗi giai đoạn, trả lời: dữ liệu đến từ đâu, ai tạo, ai đọc, tiến trình nào sử dụng, dữ liệu được ghi ở đâu, có thể tồn tại bao lâu và cách xóa/thu hồi là gì. Một secret có thể an toàn trong secret manager nhưng bị lộ khi được truyền vào lệnh shell hoặc ghi vào file nằm trong artifact.

## 3. Lưu cấu hình không bí mật trong repository

Đưa cấu hình không bí mật vào repository giúp thay đổi có lịch sử, review và có thể tái lập. Nên dùng cấu trúc rõ ràng, tách cấu hình theo môi trường và tránh sao chép cùng một giá trị ở nhiều nơi.

Ví dụ cấu trúc:

```text
config/
  defaults.yaml
  development.yaml
  staging.yaml
  production.yaml
.env.example
.gitignore
```

Ví dụ `config/staging.yaml`:

```yaml
app:
  environment: staging
  log_level: info
  request_timeout_seconds: 15
  retry_limit: 2

features:
  new_checkout: false

services:
  catalog_url: https://catalog.staging.example.invalid
  database_secret_ref: secret://staging/catalog/database
```

Các URL và tham chiếu trong ví dụ chỉ minh họa cấu trúc. Trong hệ thống thật, hãy phân loại endpoint và tên tài nguyên theo chính sách của tổ chức. Trường `database_secret_ref` chỉ là tham chiếu để ứng dụng hoặc pipeline lấy secret từ kho được phép; nó không chứa credential.

File `.env.example` có thể liệt kê tên biến và giá trị mẫu không nhạy cảm:

```dotenv
APP_ENV=development
LOG_LEVEL=debug
REQUEST_TIMEOUT_SECONDS=15
DATABASE_URL=
DATABASE_PASSWORD=
```

Không điền mật khẩu, token hay URL kết nối có nhúng credential vào file mẫu. File `.env` dùng cho máy phát triển cần được loại khỏi version control bằng `.gitignore`, nhưng quy tắc ignore không xóa một file đã được commit trước đó. Nếu secret từng được commit, phải coi là đã lộ và thực hiện thu hồi/rotation.

## 4. Lưu và quản lý secret

Secret cần có nguồn lưu trữ được phê duyệt và một chủ sở hữu chịu trách nhiệm. Có thể dùng secret manager của cloud, hệ thống quản lý khóa hoặc kho credential tích hợp trong nền tảng CI. Dù lựa chọn công cụ nào, cần kiểm tra quyền truy cập, audit, mã hóa, thời hạn, rotation, khả năng thu hồi và phương thức cấp secret cho workload.

### 4.1. Phạm vi secret

Phạm vi lưu trữ nên nhỏ nhất có thể:

- Secret ở cấp repository chỉ dùng cho workflow của repository đó.
- Secret cấp môi trường chỉ được cấp khi job chạy đúng môi trường và đã qua yêu cầu bảo vệ.
- Secret cấp tổ chức chỉ dành cho trường hợp nhiều repository thực sự cần dùng chung và có chính sách kiểm soát rõ ràng.
- Secret của từng ứng dụng hoặc workload được tách riêng để có thể thu hồi mà không ảnh hưởng tích hợp khác.

Không sao chép một credential production sang development, staging và nhiều repository chỉ để thuận tiện. Dùng danh tính và credential riêng theo môi trường để giới hạn tác động nếu một nơi bị xâm nhập.

### 4.2. Cấp credential ngắn hạn

Ưu tiên workload identity/OIDC hoặc cơ chế tương đương để job chứng minh nguồn gốc và nhận credential tạm thời. Policy của hệ thống đích nên ràng buộc issuer, audience, repository, workflow, nhánh hoặc môi trường và quyền được cấp. Tránh cho mọi job trong cùng tổ chức nhận cùng một vai trò cloud rộng.

Nếu bắt buộc dùng token dài hạn, ghi rõ chủ sở hữu, mục đích, phạm vi, ngày tạo, hạn dùng, lịch rotation và cách thu hồi. Đặt nhắc trước ngày hết hạn, kiểm tra việc sử dụng và xóa credential không còn cần thiết. Không lưu token trong biến cấu hình thông thường hoặc trong file được tải xuống từ repository.

### 4.3. Mã hóa và kiểm soát truy cập

Secret cần được bảo vệ khi lưu và khi truyền. Dùng cơ chế mã hóa của secret manager, TLS cho kết nối và quyền đọc giới hạn theo workload. Mã hóa ở trạng thái lưu trữ không đủ nếu mọi job đều có thể giải mã; danh tính và policy truy cập vẫn là kiểm soát chính. Khóa mã hóa nên được quản lý riêng và quyền sử dụng khóa cần được audit.

Không dùng Base64 như một biện pháp mã hóa. Base64 chỉ biểu diễn dữ liệu ở dạng khác và có thể giải mã mà không cần khóa. Một Kubernetes Secret được lưu dưới dạng Base64 cũng không tự động trở thành dữ liệu an toàn; cần cấu hình encryption at rest cho datastore, RBAC, hạn chế quyền đọc và bảo vệ đường truyền.

## 5. Truyền secret vào job một cách có kiểm soát

Secret chỉ nên được đưa vào bước thực sự cần sử dụng. Tránh đặt secret ở cấp workflow nếu nhiều job không cần đến nó. Dùng cơ chế secret injection của nền tảng hoặc lấy credential tạm thời trực tiếp từ secret manager bằng danh tính workload.

Ví dụ cấu hình CI ở mức khái niệm:

```yaml
jobs:
  validate:
    permissions:
      source: read
    steps:
      - run: run-tests

  publish:
    needs: validate
    environment: staging
    permissions:
      source: read
      artifact: write
    secrets:
      registry_token: ${{ secrets.STAGING_REGISTRY_TOKEN }}
    steps:
      - run: publish-artifact
```

Đây là ví dụ minh họa, cú pháp và cách truyền secret phụ thuộc nền tảng. Ý định bảo mật là job `validate` không cần credential registry nên không được cấp secret đó; chỉ job publish có nhiệm vụ ghi artifact mới nhận quyền tương ứng. Với nền tảng hỗ trợ OIDC, có thể thay token tĩnh bằng credential ngắn hạn được cấp theo danh tính job.

Khi sử dụng secret trong script:

- Không nối secret trực tiếp vào chuỗi lệnh hoặc URL có thể xuất hiện trong log tiến trình.
- Tránh bật chế độ debug, trace shell hoặc dump toàn bộ environment trong job có secret.
- Không truyền secret qua command-line argument nếu hệ điều hành hoặc công cụ có thể hiển thị danh sách tiến trình.
- Ưu tiên cơ chế đọc từ biến môi trường hoặc file tạm có quyền truy cập hạn chế, tùy yêu cầu của công cụ.
- Xóa file tạm và credential helper sau khi sử dụng; đảm bảo workspace không được chia sẻ với job có mức tin cậy khác.
- Không cho tiến trình xử lý mã không đáng tin chạy trong cùng job hoặc cùng phạm vi quyền với secret nhạy cảm.

Che giá trị trong log là lớp bảo vệ bổ sung. Cơ chế masking có thể không nhận diện được secret đã mã hóa, cắt nhỏ, biến đổi hoặc in qua một định dạng khác. Biện pháp chính là hạn chế nơi secret được cấp và những tiến trình có thể đọc nó.

## 6. Giữ secret ngoài Docker image và artifact

Docker build và các hệ thống đóng gói có thể vô tình lưu secret trong build context, layer, history, cache hoặc file được copy vào image. Không đặt credential trong Dockerfile bằng chỉ thị `ENV` hoặc `ARG` với kỳ vọng chúng sẽ tự biến mất sau build. Không commit file `.env` vào build context.

Một số nguyên tắc:

- Loại `.env`, khóa riêng, file credential và dữ liệu nhạy cảm khỏi build context bằng `.dockerignore` hoặc cơ chế tương đương.
- Không ghi secret vào layer bằng lệnh `COPY`, `RUN`, `ENV` hoặc file cấu hình được đóng gói.
- Dùng cơ chế secret mount của build engine được hỗ trợ để cấp secret trong đúng bước cần dùng; kiểm tra secret không bị ghi vào layer/cache hoặc log.
- Giữ image nền và dependency được pin theo digest khi phù hợp; kiểm tra nội dung image trước khi phát hành.
- Chỉ đưa cấu hình runtime không bí mật vào image; inject secret khi workload khởi chạy từ secret manager hoặc hệ thống điều phối.
- Quét image, archive, package và artifact để phát hiện credential hoặc dữ liệu nhạy cảm bị đóng gói nhầm.

Ví dụ `.dockerignore`:

```text
.env
.env.*
!.env.example
*.pem
*.key
secrets/
credentials/
```

Danh sách ignore cần phù hợp cấu trúc thực tế. Nếu build context được tạo từ thư mục khác hoặc file được tải trong job, hãy kiểm tra đường đi đó nữa. `.dockerignore` giảm khả năng gửi nhầm file vào build context nhưng không thay thế secret scanning hoặc kiểm tra image sau build.

## 7. Tách cấu hình build-time và runtime

Build-time configuration ảnh hưởng đến quá trình biên dịch hoặc đóng gói; runtime configuration ảnh hưởng đến ứng dụng khi chạy. Phân biệt hai nhóm để tránh đưa secret runtime vào artifact cố định.

| Loại | Ví dụ | Cách quản lý |
|---|---|---|
| Build-time không bí mật | Phiên bản compiler, target platform, cờ tối ưu, revision nguồn | Version hóa hoặc ghi trong provenance để tái lập build |
| Build-time secret | Token tải dependency riêng tư, credential ký trong bước phát hành | Cấp tạm thời cho đúng bước, dùng secret mount hoặc workload identity; không lưu vào layer |
| Runtime không bí mật | Log level, feature flag, endpoint công khai, timeout | Lưu trong cấu hình môi trường được review và quản lý phiên bản |
| Runtime secret | Mật khẩu database, API token, private key dịch vụ | Inject lúc chạy từ secret manager, quyền theo service account và rotation độc lập |
| Dữ liệu runtime nhạy cảm | Dữ liệu khách hàng, file tải lên, log riêng tư | Lưu trong kho dữ liệu được bảo vệ, không đóng gói vào image |

Một artifact nên có thể promote qua development, staging và production mà không cần build lại chỉ để nhúng credential hoặc endpoint riêng. Cấu hình môi trường được cung cấp khi triển khai, còn digest artifact được giữ nguyên. Nếu một thay đổi cấu hình ảnh hưởng logic hoặc tính toàn vẹn phát hành, nó cần được review, version hóa và liên kết với lần triển khai.

## 8. Kiểm soát dữ liệu nhạy cảm trong test, log và artifact

Job test thường cần dữ liệu đại diện nhưng không nhất thiết cần dữ liệu production thật. Ưu tiên fixture tổng hợp, dữ liệu đã ẩn danh hoặc tập dữ liệu được phê duyệt. Không sao chép database production vào runner để tiện kiểm thử nếu chưa có cơ chế bảo vệ, phê duyệt và giới hạn truy cập.

Log và báo cáo cần được xem như đầu ra có thể chứa dữ liệu nhạy cảm. Tránh ghi header xác thực, connection string, request body có thông tin cá nhân, biến môi trường hoặc file cấu hình đầy đủ. Áp dụng masking ở nguồn, phân quyền đọc log, thời hạn lưu giữ và quy trình xóa. Với báo cáo lỗ hổng chưa công bố, giới hạn người đọc và không đính kèm vào artifact công khai.

Artifact cần được kiểm tra trước khi publish:

- Quét secret và dữ liệu nhạy cảm trong file, archive, image layer và metadata.
- Kiểm tra nội dung đóng gói có file `.env`, khóa riêng, credential helper, dump hoặc log ngoài dự kiến không.
- Xác định quyền đọc/ghi registry và đảm bảo artifact phát hành được tham chiếu bằng digest bất biến.
- Lưu SBOM, provenance và kết quả quét theo chính sách; tránh đưa secret vào các tài liệu bằng chứng này.
- Kiểm soát thời hạn lưu artifact và cách xóa an toàn đối với dữ liệu nhạy cảm.

## 9. Phát hiện secret và ngăn tái xuất hiện

Secret scanning nên được áp dụng ở nhiều lớp:

1. **Trước commit:** hook hoặc công cụ trên máy phát triển giúp phát hiện credential trong thay đổi.
2. **Pull request:** quét diff và file mới để chặn secret trước khi merge.
3. **Lịch sử repository:** kiểm tra lịch sử commit khi cần, vì secret có thể vẫn còn trong commit cũ sau khi bị xóa khỏi nhánh hiện tại.
4. **Pipeline và artifact:** quét log, image, package, archive, SBOM và báo cáo trước khi publish.
5. **Kho secret và audit:** theo dõi việc tạo, đọc, thay đổi, rotation và thu hồi credential.

Không phụ thuộc vào một công cụ duy nhất. Mỗi công cụ có thể có false positive, bỏ sót định dạng hoặc không phát hiện secret đã biến đổi. Kết quả cần có người xử lý, quy trình xác minh và thời hạn khắc phục. Khi phát hiện secret trong repository, xóa khỏi file hiện tại là chưa đủ: phải thu hồi hoặc xoay vòng credential, đánh giá lịch sử, fork, cache, log và artifact có thể đã chứa giá trị đó.

## 10. Quản lý cấu hình theo môi trường và thay đổi

Cấu hình development, staging và production nên có cấu trúc nhất quán nhưng giá trị riêng theo môi trường. Không sao chép credential giữa các môi trường. Dùng tên tham chiếu secret ổn định để ứng dụng biết cần lấy credential nào, còn secret thực tế được cấp từ hệ thống quản lý tương ứng.

Thay đổi cấu hình không bí mật vẫn có thể làm thay đổi hành vi bảo mật. Ví dụ: tắt TLS verification, mở debug, thay đổi endpoint, tăng quyền service account, giảm ngưỡng security gate hoặc đổi registry nguồn. Vì vậy:

- Lưu cấu hình trong repository và yêu cầu review theo mức độ ảnh hưởng.
- Dùng code owner cho cấu hình bảo mật, endpoint quản trị, policy và manifest triển khai.
- Kiểm tra schema, giá trị hợp lệ và policy trước khi áp dụng.
- So sánh cấu hình dự kiến với cấu hình thực tế ở môi trường đích.
- Ghi revision cấu hình, người phê duyệt, thời điểm và lần triển khai liên quan.
- Giới hạn quyền thay đổi cấu hình production; áp dụng phê duyệt khi cần.

Không lưu giá trị nhạy cảm dưới dạng plaintext chỉ vì file cấu hình được mã hóa trong repository. Nếu dùng encrypted file configuration, cần quản lý khóa giải mã riêng, giới hạn ai và job nào có thể giải mã, audit việc sử dụng và bảo đảm plaintext không bị ghi vào log hoặc artifact.

## 11. Rotation, thu hồi và phản ứng khi lộ dữ liệu

Secret có vòng đời: tạo, cấp, sử dụng, xoay vòng, hết hạn và thu hồi. Xây dựng quy trình rotation trước khi sự cố xảy ra. Với credential tự động, nên dùng credential ngắn hạn để giảm nhu cầu xoay vòng thủ công; với khóa dài hạn, xác định chủ sở hữu, lịch thay đổi và cách triển khai khóa mới mà không gây gián đoạn.

Khi nghi ngờ secret hoặc dữ liệu nhạy cảm bị lộ:

1. Xác định loại dữ liệu, nguồn tạo, repository/job/runner/artifact có thể đã chứa nó và phạm vi thời gian.
2. Thu hồi hoặc xoay vòng credential ngay theo mức độ rủi ro; vô hiệu hóa token/session bị ảnh hưởng.
3. Kiểm tra audit log để xác định danh tính đã đọc hoặc sử dụng credential, tài nguyên đã truy cập và hành động phát sinh.
4. Tìm giá trị bị lộ trong lịch sử Git, fork, log, cache, image, package, artifact và bản sao lưu theo quy trình ứng phó.
5. Xóa hoặc hạn chế quyền truy cập đối với bản sao không còn cần; phối hợp chủ sở hữu dữ liệu nếu có thông tin cá nhân hoặc dữ liệu khách hàng.
6. Build lại artifact từ nguồn đã xác minh nếu image/package có thể chứa secret; kiểm tra digest và provenance trước khi phát hành lại.
7. Xác định nguyên nhân gốc, bổ sung secret scanning, thay đổi phạm vi quyền và cập nhật hướng dẫn để tránh tái diễn.

Xóa một commit khỏi nhánh hiện tại không đảm bảo secret đã biến mất khỏi lịch sử, clone, fork, cache hoặc artifact. Credential đã xuất hiện ở nơi người khác có thể đọc phải được coi là đã lộ cho đến khi được thu hồi hoặc thay thế.

## 12. Ví dụ luồng cấu hình và secret an toàn

Sơ đồ dưới đây mô tả cách cấu hình không bí mật đi cùng mã nguồn, trong khi credential được cấp từ secret manager cho job cần sử dụng. Artifact chỉ mang ứng dụng và metadata đã được kiểm tra; secret runtime được cung cấp khi triển khai hoặc khi workload khởi chạy.

```mermaid
flowchart TD
    A[Repository: code + non-secret config] --> B[CI validation]
    B --> C[Build job]
    D[Secret manager] -. short-lived credential .-> C
    C --> E[Scan package / image]
    E --> F[Artifact + digest + provenance]
    F --> G[Artifact registry]
    G --> H[Deploy job]
    I[Environment approval] -.-> H
    D -. runtime secret reference .-> H
    H --> J[Runtime workload]
    K[Environment config] --> H
```

Trong hệ thống thực tế, hãy xác minh rằng job build chỉ nhận credential tải dependency hoặc ký khi thật sự cần, job deploy chỉ nhận quyền triển khai đúng môi trường, và runtime workload chỉ đọc secret được gán cho service account của nó. Đường nét đứt trong sơ đồ thể hiện việc cấp quyền hoặc secret; cần audit độc lập với luồng artifact.

## 13. Checklist tách cấu hình và dữ liệu nhạy cảm

- [ ] Đã phân loại cấu hình không bí mật, secret/credential và dữ liệu nhạy cảm.
- [ ] File cấu hình version hóa không chứa mật khẩu, token, private key hoặc connection string có credential.
- [ ] `.env`, file khóa và credential local bị loại khỏi commit và build context; file mẫu chỉ chứa placeholder.
- [ ] Secret được lưu trong secret manager hoặc kho credential được phê duyệt, có owner và quyền đọc hạn chế.
- [ ] Secret được tách theo repository, workload và môi trường; job chỉ nhận giá trị cần thiết.
- [ ] Ưu tiên workload identity/OIDC và credential ngắn hạn; token dài hạn có owner, expiry, rotation và quy trình thu hồi.
- [ ] Secret không được in ra log, truyền qua tham số dễ lộ hoặc ghi vào workspace/cache/artifact.
- [ ] Dockerfile/image build không đóng gói secret trong layer, history hoặc build context.
- [ ] Cấu hình build-time và runtime được phân biệt; secret runtime được inject lúc chạy.
- [ ] Test sử dụng dữ liệu tổng hợp/đã ẩn danh khi phù hợp; log và báo cáo được phân quyền và đặt retention.
- [ ] Secret scanning được chạy trước commit/merge và trên artifact; có người xử lý phát hiện.
- [ ] Artifact được quét nội dung, định danh bằng digest và lưu provenance không chứa secret.
- [ ] Cấu hình môi trường và thay đổi policy có review, kiểm tra schema và audit.
- [ ] Có quy trình rotation, thu hồi, điều tra và xử lý bản sao secret trong lịch sử/log/artifact.

## 14. Hồ sơ cần lưu để kiểm toán

Đối với mỗi pipeline và môi trường, lưu các thông tin có thể kiểm chứng:

1. **Danh mục cấu hình:** tên file/biến, phân loại dữ liệu, repository hoặc hệ thống lưu trữ, chủ sở hữu và quy trình review.
2. **Danh mục secret:** tên tham chiếu, secret manager, workload được phép đọc, phạm vi, thời hạn, rotation và cách thu hồi. Không ghi giá trị secret vào hồ sơ.
3. **Bản đồ luồng dữ liệu:** secret hoặc dữ liệu nhạy cảm được cấp ở job nào, qua kênh nào, được sử dụng ở đâu và có thể lưu lại ở vị trí nào.
4. **Bằng chứng kiểm soát:** kết quả secret scan, audit log, policy truy cập, kết quả quét artifact, digest và provenance.
5. **Ngoại lệ và khắc phục:** lý do, phạm vi, người phê duyệt, thời hạn, hành động giảm thiểu và trạng thái hoàn tất.

Rà soát lại khi thêm biến cấu hình, secret, runner, tích hợp, dependency, môi trường hoặc bước phát hành mới. Việc tách cấu hình không bí mật khỏi credential và dữ liệu nhạy cảm giúp thay đổi được review minh bạch, giảm rủi ro rò rỉ và giữ cho artifact có thể kiểm chứng từ nguồn đến môi trường chạy.
