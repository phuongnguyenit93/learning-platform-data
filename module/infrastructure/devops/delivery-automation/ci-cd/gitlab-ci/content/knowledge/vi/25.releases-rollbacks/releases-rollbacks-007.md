# Quay lui bằng sản phẩm đã biết thay vì dựng lại từ đầu

Khi một bản phát hành gây lỗi production, nhóm vận hành cần khôi phục dịch vụ nhanh và có thể kiểm chứng. Một cách làm dễ nghĩ đến là checkout commit cũ rồi chạy lại quy trình build. Tuy nhiên, build lại cùng source không bảo đảm tạo ra đúng sản phẩm đã chạy tốt trước đó. Phiên bản dependency, base image, compiler, build tool, package registry hoặc biến cấu hình có thể đã thay đổi. Kết quả mới có thể khác binary đã được kiểm thử và phát hành lần trước.

Quay lui đáng tin cậy hơn khi triển khai lại đúng sản phẩm đã biết là tốt (known-good artifact): container image theo digest, package theo version bất biến hoặc binary đã được lưu và xác minh từ lần build trước. Pipeline cần ghi nhận mối liên hệ giữa source commit, artifact, kiểm thử, cấu hình triển khai và môi trường. Khi có sự cố, nhóm chọn một release đã được chấp nhận, xác minh định danh artifact rồi triển khai lại sản phẩm đó mà không dựng lại từ source.

Bài học này thuộc module thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Trong chương Phát hành và quay lui, người học sẽ thiết kế quy trình build một lần, lưu trữ đầu ra bất biến, chọn bản known-good, quay lui có kiểm soát và xử lý những thay đổi dữ liệu hoặc cấu hình không thể đảo ngược đơn giản.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao build lại source cũ không tương đương triển khai lại artifact đã kiểm thử.
- Phân biệt source revision, artifact version, image tag và image digest.
- Thiết kế quy trình build một lần rồi promote cùng artifact qua các môi trường.
- Lưu release manifest để truy vết source, artifact, digest và kết quả kiểm thử.
- Chọn một bản known-good và triển khai lại bằng job rollback.
- Kiểm soát quyền, phê duyệt và tuần tự hóa thao tác quay lui production.
- Đánh giá khả năng tương thích của database, schema, configuration và external state.
- Xác minh dịch vụ sau rollback và lưu lại lịch sử sự cố.

## Vì sao không nên build lại khi rollback?

Giả sử phiên bản 2.8.4 chạy tốt trong production. Sau đó phiên bản 2.8.5 được phát hành nhưng gây lỗi. Nhóm tìm lại commit của 2.8.4 và chạy pipeline build lần nữa. Dù source giống nhau, đầu ra có thể khác vì:

- Dependency được khai báo bằng version range hoặc lockfile không được dùng đúng cách.
- Base image được tham chiếu bằng tag mutable như latest.
- Package registry đã thay đổi hoặc loại bỏ phiên bản dependency cũ.
- Compiler, runtime, plugin hoặc build tool đã được cập nhật.
- Build script lấy dữ liệu từ mạng hoặc dùng timestamp, random seed và trạng thái môi trường.
- Build arguments, feature flags hoặc cấu hình đóng gói khác lần phát hành ban đầu.
- Runner hoặc hệ điều hành đã thay đổi.

Vì vậy, source commit chỉ cho biết mã nguồn đầu vào. Nó không phải bằng chứng rằng binary hoặc image được tạo lại sẽ giống hệt artifact từng chạy tốt.

Triết lý phù hợp cho release là:

1. Build artifact một lần từ source revision đã xác định.
2. Kiểm thử chính artifact đó.
3. Lưu artifact vào registry hoặc kho package có version bất biến.
4. Ghi lại digest, checksum và metadata của lần build.
5. Promote cùng artifact qua staging và production.
6. Khi cần rollback, triển khai lại artifact đã lưu và đã được chấp nhận.

Build lại có thể cần thiết để tạo bản vá mới, nhưng đó là một lần phát hành mới. Khi cần khôi phục nhanh, ưu tiên khôi phục đúng sản phẩm đã được kiểm thử trước đó.

## Phân biệt source, tag và digest

Các định danh sau có vai trò khác nhau:

| Định danh | Mô tả | Có đủ để xác định chính xác sản phẩm không? |
|---|---|---|
| Commit SHA | Định danh revision trong Git | Chưa đủ; cùng source có thể tạo artifact khác nhau |
| Release version | Nhãn phát hành do nhóm quản lý, ví dụ 2.8.4 | Chỉ đủ nếu version được ánh xạ bất biến tới artifact |
| Image tag | Nhãn trong container registry, ví dụ app:2.8.4 | Không nhất thiết; tag có thể bị ghi đè |
| Image digest | Hash nội dung image manifest, ví dụ sha256:... | Có; xác định nội dung image đã lưu |
| Package checksum | Hash của package hoặc binary | Có thể xác minh file đã tải đúng với file đã phát hành |

Tag dễ đọc và thuận tiện cho con người, nhưng không phải lúc nào cũng bất biến. Nếu ai đó push một image mới lên tag 2.8.4, việc triển khai lại theo tag đó có thể lấy nội dung khác. Với container, ghi lại digest và triển khai theo digest giúp xác định chính xác image:

~~~text
registry.example.com/team/app@sha256:0123456789abcdef...
~~~

Với package hoặc binary, lưu version cùng checksum và xác minh checksum sau khi tải. Không chỉ dựa vào tên file hoặc tên tag.

## Lưu artifact và release manifest

Artifact cần được lưu ở nơi có thời hạn lưu phù hợp với vòng đời hỗ trợ của sản phẩm. Tùy loại đầu ra, có thể dùng:

- GitLab Container Registry cho container image.
- GitLab Package Registry cho package theo hệ sinh thái hoặc generic package.
- Kho artifact chuyên dụng hoặc object storage cho binary, bundle và manifest.
- Job artifacts cho đầu ra trung gian hoặc bằng chứng của một pipeline, với chính sách expire rõ ràng.

Không xem job artifact có thời hạn ngắn là kho lưu trữ duy nhất cho bản phát hành cần rollback trong nhiều tháng. Kiểm tra retention policy, quyền xóa, quy tắc dọn registry và khả năng khôi phục khi registry gặp sự cố.

### Release manifest

Mỗi lần phát hành nên tạo một manifest ghi lại những gì đã được build và kiểm thử. Ví dụ:

~~~yaml
release:
  version: "2.8.4"
  source:
    project: "acme/product"
    commit: "a1b2c3d4e5f6"
  artifact:
    type: "container"
    image: "registry.example.com/acme/product@sha256:0123456789abcdef..."
  build:
    pipeline_id: "18452"
    job_id: "99127"
    builder_version: "buildkit-vX"
  verification:
    unit_tests: "passed"
    integration_tests: "passed"
    image_scan: "passed"
  deployed:
    environment: "production"
    deployment_id: "deploy-2.8.4"
~~~

Đây là ví dụ cấu trúc minh họa; manifest thực tế cần dùng giá trị do pipeline thu thập, không điền thủ công theo phỏng đoán. Không đưa token, password hoặc private key vào manifest. Lưu manifest cùng release trong kho có quyền truy cập và retention phù hợp.

Manifest giúp trả lời:

- Artifact được build từ project và commit nào?
- Pipeline và job nào tạo ra artifact?
- Artifact có digest hoặc checksum gì?
- Những kiểm thử và kiểm tra bảo mật nào đã chạy?
- Artifact đã từng được triển khai vào môi trường nào?
- Bản release nào là bản known-good gần nhất?

### Bảo đảm artifact không bị thay thế

Để có thể rollback đúng sản phẩm:

- Dùng tag duy nhất theo commit hoặc release version; cấu hình registry hạn chế ghi đè nếu nền tảng hỗ trợ.
- Ghi image digest ngay sau khi push và lưu trong manifest.
- Không dùng latest làm định danh release hoặc rollback.
- Giới hạn quyền push và delete trên registry; job deploy chỉ cần quyền pull nếu có thể.
- Bảo vệ package version và manifest khỏi bị sửa ngoài quy trình phát hành.
- Bật retention hoặc immutability policy phù hợp với yêu cầu audit.
- Kiểm tra chữ ký hoặc provenance nếu quy trình có sử dụng.

Nếu artifact đã bị xóa hoặc không còn truy cập được, không thể khôi phục chính xác chỉ từ một tag hoặc commit. Cần có backup hoặc chính sách lưu trữ đủ dài cho những release còn trong thời gian hỗ trợ.

## Build một lần, promote cùng artifact

Pipeline nên tách build khỏi deploy. Job build tạo image hoặc package, đẩy lên registry và ghi digest. Các job deploy ở staging và production lấy đúng digest đó. Như vậy, sản phẩm đã chạy qua kiểm thử staging cũng là sản phẩm được đưa lên production.

Ví dụ rút gọn:

~~~yaml
stages:
  - build
  - test
  - deploy

build_image:
  stage: build
  script:
    - ./ci/build-and-push-image.sh "$CI_COMMIT_SHA"
    - ./ci/write-release-manifest.sh "$CI_COMMIT_SHA"
  artifacts:
    paths:
      - release-manifest.yml
    expire_in: 30 days

test_image:
  stage: test
  needs:
    - job: build_image
      artifacts: true
  script:
    - ./ci/test-image-from-manifest.sh release-manifest.yml

deploy_staging:
  stage: deploy
  needs:
    - job: build_image
      artifacts: true
    - job: test_image
  environment:
    name: staging
  script:
    - ./ci/deploy-from-manifest.sh release-manifest.yml
~~~

Các script trong ví dụ là script của project cần được triển khai và kiểm thử. Điều quan trọng là build tạo manifest một lần; test và deploy đọc cùng manifest để lấy image digest. Job deploy không chạy build lại.

Job artifact trong ví dụ chỉ chuyển manifest giữa các job trong pipeline. Image thực tế nằm trong registry. Nếu manifest phải được dùng cho rollback sau thời hạn 30 ngày, cần lưu nó trong release catalog hoặc package registry có retention dài hơn.

## Xác định bản known-good

Known-good là một release đã được chấp nhận và có đủ bằng chứng để triển khai lại. Không phải cứ là phiên bản đứng ngay trước phiên bản hiện tại thì mặc nhiên an toàn.

Tiêu chí lựa chọn:

- Artifact còn tồn tại trong registry hoặc kho package.
- Digest hoặc checksum khớp với manifest đã lưu.
- Release đã từng vượt qua các kiểm thử bắt buộc.
- Release từng chạy ổn định trong môi trường phù hợp hoặc được xác nhận bởi quy trình phát hành.
- Database schema và cấu hình hiện tại còn tương thích với phiên bản đó.
- Không có lỗ hổng bảo mật hoặc lý do khác khiến release cũ bị cấm triển khai.
- Có thể xác định chính xác commit, artifact, cấu hình và migration đi kèm.

Có thể duy trì danh mục release gần nhất:

| Version | Artifact digest | Trạng thái | Ghi chú |
|---|---|---|---|
| 2.8.2 | sha256:aaa... | Known-good | Đã chạy production ổn định |
| 2.8.3 | sha256:bbb... | Known-good | Đã chạy production ổn định |
| 2.8.4 | sha256:ccc... | Current | Đang chạy |
| 2.8.5 | sha256:ddd... | Rejected | Lỗi startup sau deploy |

Khi 2.8.5 gặp lỗi, nhóm có thể chọn 2.8.4 nếu trạng thái dữ liệu hiện tại vẫn tương thích. Nếu 2.8.4 có vấn đề đã biết hoặc schema đã thay đổi không tương thích, chọn bản khác hoặc thực hiện roll-forward bằng bản vá.

## Thiết kế job rollback trong GitLab CI/CD

Rollback nên là một job riêng, có tên rõ ràng, gắn với environment production và sử dụng cùng cơ chế tuần tự hóa với job deploy bình thường. Job này nhận một release ID đã được phê duyệt, truy xuất manifest từ release catalog, xác minh artifact rồi triển khai lại.

Ví dụ:

~~~yaml
stages:
  - deploy

rollback_production:
  stage: deploy
  image: alpine:3.20
  environment:
    name: production
    deployment_tier: production
  resource_group: production
  when: manual
  allow_failure: false
  script:
    - test -n "$ROLLBACK_RELEASE_ID"
    - ./ci/fetch-release-manifest.sh "$ROLLBACK_RELEASE_ID" > rollback-manifest.yml
    - ./ci/verify-release-manifest.sh rollback-manifest.yml
    - ./ci/verify-artifact-digest.sh rollback-manifest.yml
    - ./ci/deploy-from-manifest.sh rollback-manifest.yml
    - ./ci/verify-production-health.sh
~~~

Đây là khung triển khai; các script phải truy xuất catalog và xác minh manifest theo quy trình của tổ chức. Biến ROLLBACK_RELEASE_ID chỉ nên chọn một release đã có trong danh mục tin cậy. Không nhận image reference tùy ý từ người dùng rồi triển khai trực tiếp.

Các điểm cần chú ý:

- when: manual tạo thao tác thủ công để người có quyền khởi chạy rollback.
- allow_failure: false làm job manual có tính blocking theo ngữ cảnh job này; nhóm cần chọn rõ việc pipeline phải chờ rollback hay không.
- environment:name: production gắn thao tác với environment production để áp dụng chính sách bảo vệ môi trường.
- resource_group: production tuần tự hóa rollback với các job khác cùng dùng resource group đó trong project.
- Script lấy manifest và xác minh digest trước khi deploy.
- Health check chạy sau khi triển khai để xác nhận dịch vụ đã hồi phục.

Protected environment và deployment approvals cần được cấu hình trong project. Một job manual đơn thuần không tự giới hạn người có quyền bấm nút. Hạn chế ai được chạy rollback, ai được phê duyệt và ref nào được phép tạo job.

### Chọn release ID an toàn

Release ID có thể được chọn qua biến pipeline hoặc một danh sách release được quản lý. Nếu cho người dùng nhập biến:

- Kiểm tra ID theo định dạng cho phép.
- Tra cứu ID trong release catalog tin cậy.
- Từ chối release không tồn tại, đã bị thu hồi hoặc không được phê duyệt.
- Xác minh project, môi trường và artifact digest trong manifest.
- Không dùng chuỗi do người dùng nhập trực tiếp làm shell command hoặc image name.

Nếu quy trình yêu cầu kiểm soát chặt hơn, tạo job rollback theo từng release đã được catalog phê duyệt hoặc dùng một hệ thống release controller để chọn version.

## Rollback container image

Với container, cách ổn định là deploy image theo digest thay vì chỉ dùng tag. Manifest của release lưu image digest:

~~~yaml
artifact:
  image: "registry.example.com/acme/product@sha256:0123456789abcdef..."
~~~

Script deploy đọc manifest và cập nhật workload bằng image reference này. Khi rollback, script đọc manifest của release known-good và áp dụng lại digest tương ứng. Không cần checkout source cũ hoặc build image mới.

Nếu nền tảng triển khai dùng Kubernetes, thao tác có thể cập nhật image của Deployment hoặc khôi phục revision trước đó. Dù dùng rollout undo hay cập nhật image trực tiếp, cần xác nhận image cũ còn tồn tại và đúng digest. Rollout undo của Kubernetes chỉ khôi phục cấu hình workload đã lưu; nó không tự đảo ngược database migration hoặc side effect bên ngoài.

Sau khi cập nhật, theo dõi rollout status, readiness/liveness probe, error rate, latency và log. Nếu image cũ không tương thích với dữ liệu hoặc cấu hình hiện tại, rollback ứng dụng có thể làm tình trạng nghiêm trọng hơn.

## Rollback package và binary

Với package hoặc binary, giữ version bất biến trong package registry. Mỗi bản phát hành nên có:

- Package version.
- Checksum hoặc chữ ký.
- Source commit và pipeline/job tạo package.
- Metadata về runtime hoặc nền tảng đích.
- Kết quả kiểm thử.
- Manifest triển khai.

Job rollback tải đúng version từ package registry, kiểm tra checksum/chữ ký rồi cài đặt lại. Không tải một file cùng tên từ thư mục build dùng chung mà không xác minh nguồn gốc.

Ví dụ luồng:

~~~sh
./ci/download-package.sh "$ROLLBACK_RELEASE_ID" ./rollback/app.tar.gz
sha256sum --check ./rollback/app.tar.gz.sha256
./ci/install-package.sh ./rollback/app.tar.gz
./ci/verify-service.sh
~~~

Các lệnh là minh họa; cần bảo đảm checksum được lấy từ manifest đáng tin cậy hoặc chữ ký được xác minh bằng khóa công khai tin cậy. Nếu checksum và package đều tải từ cùng một nguồn đã bị xâm nhập, checksum đơn thuần không chứng minh nguồn gốc.

## Database migration và trạng thái không thể quay lui đơn giản

Rollback ứng dụng không đồng nghĩa rollback toàn bộ hệ thống. Database migration, queue message, file upload, dữ liệu người dùng và lời gọi đến hệ thống bên ngoài có thể đã thay đổi trạng thái theo cách không thể đảo ngược.

Ví dụ, phiên bản mới thêm cột database rồi ghi dữ liệu vào cột đó. Phiên bản cũ có thể không hiểu cấu trúc mới hoặc bỏ qua dữ liệu vừa ghi. Nếu migration xóa cột hoặc đổi định dạng dữ liệu, triển khai lại binary cũ có thể gây lỗi.

### Expand-contract migration

Một cách giảm rủi ro là triển khai schema theo nhiều bước tương thích:

1. **Expand:** thêm cột hoặc bảng mới mà phiên bản ứng dụng cũ vẫn có thể hoạt động.
2. **Dual compatibility:** phát hành ứng dụng mới có thể đọc/ghi theo cách tương thích trong giai đoạn chuyển tiếp.
3. **Backfill:** chuyển dữ liệu cũ sang cấu trúc mới bằng tác vụ có thể theo dõi và chạy lại an toàn.
4. **Switch:** chuyển ứng dụng sang dùng cấu trúc mới sau khi đã xác minh dữ liệu.
5. **Contract:** chỉ xóa cấu trúc cũ sau khi không còn phiên bản ứng dụng nào cần nó và thời gian rollback đã kết thúc.

Trong khoảng thời gian cần rollback, giữ schema tương thích với cả phiên bản hiện tại và phiên bản trước. Tránh chạy destructive migration cùng lúc với lần deploy đầu tiên nếu chưa có kế hoạch phục hồi dữ liệu.

### Khi nào cần roll-forward?

Rollback có thể không an toàn nếu:

- Database migration đã xóa hoặc biến đổi dữ liệu không thể phục hồi.
- Dữ liệu mới đã được ghi theo định dạng chỉ phiên bản mới hiểu.
- Hệ thống bên ngoài đã nhận side effect không thể hủy.
- Phiên bản cũ có lỗ hổng bảo mật nghiêm trọng.
- Artifact cũ không còn tương thích với API hoặc dịch vụ phụ thuộc.

Trong trường hợp này, nhóm có thể chọn roll-forward: triển khai một bản sửa mới dựa trên phiên bản hiện tại, giữ dữ liệu và schema đang có. Quyết định rollback hay roll-forward phải dựa trên khả năng tương thích và tác động dữ liệu, không chỉ dựa trên việc có artifact cũ.

## Rollback configuration và feature flags

Một sự cố có thể đến từ cấu hình hoặc feature flag chứ không phải binary. Nếu hệ thống hỗ trợ, có thể tắt feature flag gây lỗi hoặc khôi phục cấu hình về version đã biết tốt trước khi rollback toàn bộ ứng dụng.

Quản lý configuration như một sản phẩm có version:

- Lưu cấu hình theo release hoặc commit.
- Ghi lại ai thay đổi, khi nào và ở môi trường nào.
- Xác thực schema và giá trị trước khi áp dụng.
- Không lưu secrets dạng plaintext trong manifest.
- Có thể khôi phục version cấu hình trước đó.
- Kiểm tra cấu hình cũ còn tương thích với binary hiện tại hay không.

Feature flag giúp giảm phạm vi tác động khi tính năng mới gây lỗi. Tuy nhiên, tắt flag không thay thế việc sửa dữ liệu đã bị thay đổi hoặc khôi phục một dịch vụ đã hỏng.

## Kiểm tra sau rollback

Rollback chỉ được xem là hoàn tất khi dịch vụ đã được xác minh. Không dừng ở trạng thái job xanh.

Các kiểm tra nên gồm:

- Workload đã chạy đúng image digest hoặc package version đã chọn.
- Deployment rollout hoàn tất và tất cả instance cần thiết đã healthy.
- Health endpoint và smoke test thành công.
- Error rate, latency và tỷ lệ request thành công trở lại ngưỡng chấp nhận.
- Queue không bị tích tụ bất thường; consumer xử lý được message.
- Database và migration state tương thích với ứng dụng đang chạy.
- Các tích hợp ngoài hệ thống hoạt động bình thường.
- Log không còn lặp lại lỗi đã kích hoạt rollback.

Theo dõi đủ lâu để phát hiện lỗi xuất hiện chậm. Nếu health check thất bại, dừng các lần deploy tự động tiếp theo, giữ lại log và xác định phương án tiếp theo thay vì lặp rollback liên tục.

## Kiểm soát concurrency và lịch sử deployment

Rollback và deploy mới không nên ghi đè nhau. Dùng cùng một resource group cho tất cả job thay đổi production:

~~~yaml
deploy_production:
  stage: deploy
  resource_group: production
  environment:
    name: production
  script:
    - ./ci/deploy-current-release.sh

rollback_production:
  stage: deploy
  resource_group: production
  environment:
    name: production
  when: manual
  script:
    - ./ci/rollback-known-good.sh
~~~

Resource group tuần tự hóa các job cùng nhóm trong phạm vi project. Nó không khóa deployment được khởi chạy từ project khác hoặc công cụ bên ngoài. Nếu nhiều pipeline/project cùng quản lý một môi trường, cần một cơ chế khóa hoặc release controller dùng chung.

Giữ lịch sử gồm:

- Release đang chạy trước và sau thao tác.
- Artifact digest/version được triển khai.
- Người yêu cầu và người phê duyệt rollback.
- Pipeline/job URL và thời điểm thực hiện.
- Lý do, incident ID và kết quả health check.
- Database/configuration change có liên quan.

Thông tin này giúp audit và hỗ trợ quyết định có nên thử lại release mới hay không.

## Ví dụ quy trình phát hành và quay lui

Giả sử release 2.8.5 được triển khai nhưng tỷ lệ lỗi tăng. Release catalog vẫn lưu manifest của 2.8.4 và 2.8.3.

Quy trình xử lý:

1. Dừng hoặc hạn chế rollout 2.8.5 để không tăng số instance lỗi.
2. Xác định phạm vi sự cố và kiểm tra liệu lỗi đến từ code, config, database hay dependency.
3. Kiểm tra manifest 2.8.4, trạng thái known-good, image digest và compatibility với database hiện tại.
4. Tạo yêu cầu rollback gắn incident ID và chọn release 2.8.4.
5. Người có quyền production phê duyệt job rollback.
6. Pipeline lấy manifest đã lưu, xác minh digest và triển khai image 2.8.4.
7. Chạy smoke test, health check và theo dõi metrics.
8. Ghi nhận kết quả, thời gian phục hồi và nguyên nhân sự cố.
9. Sau khi dịch vụ ổn định, tạo bản sửa mới và phát hành theo quy trình build/test thông thường.

Không build lại 2.8.4 trong lúc xử lý sự cố. Nếu manifest hoặc artifact 2.8.4 không còn tin cậy, không dùng nó chỉ vì số version thấp hơn; chọn một release khác đã xác minh hoặc roll-forward.

## Lỗi thường gặp và cách khắc phục

### Rollback bằng tag latest

Tag latest có thể đã trỏ sang image mới. Lưu digest trong release manifest và deploy theo digest bất biến.

### Checkout commit cũ rồi build lại

Build lại có thể thay đổi dependency, base image hoặc toolchain. Lấy artifact đã lưu của release known-good và xác minh checksum/digest.

### Artifact đã hết hạn hoặc bị xóa

Job artifacts có thể hết hạn theo expire_in hoặc bị dọn theo chính sách instance. Lưu release artifact và manifest trong registry/package repository có retention dài hạn; kiểm tra khả năng restore.

### Manifest không khớp artifact

Xác minh digest hoặc checksum sau khi tải. Kiểm tra manifest được tạo và lưu bởi pipeline đáng tin cậy, không bị sửa cùng artifact.

### Phiên bản cũ không tương thích database

Kiểm tra migration và dữ liệu đã ghi sau deploy. Dùng expand-contract, backup/restore có kiểm soát hoặc chọn roll-forward nếu rollback có thể làm mất dữ liệu.

### Rollback job bị chạy song song với deploy

Dùng cùng resource group cho mọi job thay đổi environment. Nếu nhiều project cùng deploy một môi trường, bổ sung khóa điều phối dùng chung.

### Job rollback chạy nhưng không có quyền

Kiểm tra protected environment, quyền người dùng, protected refs, quyền pull artifact và quyền cập nhật hệ thống đích. Không khắc phục bằng cách cấp token quản trị rộng cho mọi Runner.

### Job xanh nhưng dịch vụ vẫn lỗi

Job có thể chỉ xác nhận lệnh deploy thành công. Thêm health check, smoke test và theo dõi metrics sau rollout; xác minh database và tích hợp bên ngoài.

## Quy trình thiết kế rollback

Khi xây dựng khả năng rollback cho một ứng dụng, hãy thực hiện theo thứ tự:

1. Xác định loại artifact được phát hành và nơi lưu trữ lâu dài.
2. Chọn định danh bất biến: image digest hoặc package version kèm checksum/chữ ký.
3. Tạo release manifest liên kết source commit, pipeline, artifact, kiểm thử và deployment.
4. Thiết kế pipeline build một lần, kiểm thử artifact rồi promote cùng artifact qua môi trường.
5. Duy trì danh mục release known-good và chính sách retention.
6. Tạo job rollback có quyền hạn, approval, environment và resource group phù hợp.
7. Xác minh release ID, manifest và artifact trước khi triển khai.
8. Đánh giá database migration, configuration, feature flags và side effects.
9. Chạy health check, smoke test và theo dõi metrics sau rollback.
10. Ghi lại incident, người phê duyệt, digest đã triển khai và kết quả phục hồi.
11. Diễn tập rollback định kỳ để xác nhận artifact còn tồn tại và quy trình có thể thực hiện trong thời gian yêu cầu.

## Ghi nhớ

- Build lại source cũ không bảo đảm tạo ra cùng artifact đã được kiểm thử.
- Build một lần, lưu artifact bất biến và promote cùng sản phẩm qua các môi trường.
- Commit SHA và release tag không thay thế image digest hoặc package checksum.
- Release manifest liên kết source, pipeline, artifact, kiểm thử và môi trường đã triển khai.
- Rollback lấy artifact từ release known-good, xác minh định danh rồi triển khai lại; không build lại trong quy trình khôi phục.
- Protected environment, approval và resource group giúp kiểm soát ai được rollback và tránh thao tác deploy đồng thời trong cùng project.
- Rollback ứng dụng không tự đảo ngược database migration, dữ liệu, queue hoặc side effect bên ngoài.
- Dùng expand-contract để duy trì khả năng tương thích trong cửa sổ rollback; chọn roll-forward nếu dữ liệu không thể quay lại an toàn.
- Kiểm tra health, metrics và tích hợp sau rollback; job deploy xanh chưa đủ chứng minh dịch vụ đã hồi phục.

## Câu hỏi tự kiểm tra

1. Vì sao build lại cùng commit có thể tạo ra artifact khác với lần phát hành trước?
2. Image tag và image digest khác nhau như thế nào khi chọn artifact để rollback?
3. Release manifest cần chứa những thông tin nào để xác định một bản known-good?
4. Vì sao job rollback nên dùng cùng resource group với job deploy production?
5. Một database migration đã xóa cột mà phiên bản cũ cần dùng. Vì sao rollback binary có thể làm hệ thống lỗi hơn?
6. Khi nào nên chọn roll-forward thay vì rollback?

