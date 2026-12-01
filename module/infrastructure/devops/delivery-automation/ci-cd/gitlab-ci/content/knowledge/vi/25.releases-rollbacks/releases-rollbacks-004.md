# Thăng hạng cùng sản phẩm qua môi trường thử nghiệm và production

Một bản phát hành an toàn cần được kiểm thử trong môi trường gần với production trước khi phục vụ người dùng thật. Với GitLab CI/CD, pipeline có thể build sản phẩm một lần, lưu artifact có định danh rõ ràng, triển khai artifact đó lên staging, chạy kiểm tra sau triển khai rồi mới cho phép thăng hạng cùng phiên bản lên production.

Nguyên tắc quan trọng là **build một lần, triển khai nhiều môi trường**. Staging và production cần nhận cùng một binary hoặc container image đã được kiểm thử. Nếu build lại ở mỗi môi trường, kết quả có thể khác vì dependency, thời điểm build, biến môi trường hoặc công cụ đã thay đổi. Khi đó, kết quả staging không còn chứng minh cho sản phẩm thực sự được đưa lên production.

Bài này hướng dẫn xác định danh tính bản phát hành, truyền cùng artifact qua các môi trường, đặt quality gate, bảo vệ production và chuẩn bị đường quay lui.

## 1. Phân biệt build, deploy và release

Ba hoạt động có liên quan nhưng có mục tiêu khác nhau:

| Hoạt động | Mục tiêu | Kết quả |
|---|---|---|
| Build/package | Biên dịch mã, cài dependency đã khóa, đóng gói ứng dụng và tạo metadata. | Binary, package hoặc container image có phiên bản xác định. |
| Deploy | Đưa một artifact đã tạo lên một môi trường cụ thể. | Một deployment record gắn với môi trường và phiên bản được triển khai. |
| Release | Quyết định phiên bản nào được cung cấp cho người dùng và theo cách nào. | Bản phát hành được phê duyệt, có ghi nhận phiên bản và bằng chứng kiểm thử. |

GitLab tạo deployment record khi job khai báo environment và thực hiện deployment. GitLab lưu lịch sử deployment theo môi trường để nhóm biết phiên bản nào đang chạy. Việc deploy thành công chưa tự chứng minh tính năng đã được bật cho mọi người dùng; hệ thống có thể dùng feature flag hoặc rollout theo tỷ lệ để kiểm soát thời điểm phát hành chức năng.

## 2. Dùng một artifact cho toàn bộ quá trình thăng hạng

Luồng phát hành nên có một danh tính duy nhất từ lúc build đến khi chạy ở production:

~~~mermaid
flowchart TD
    A["Commit đã được chấp nhận"] --> B["Build/package một lần"]
    B --> C["Lưu artifact và metadata"]
    C --> D["Kiểm thử artifact"]
    D --> E["Deploy staging"]
    E --> F["Smoke test và xác nhận"]
    F --> G["Phê duyệt production"]
    G --> H["Deploy cùng artifact lên production"]
    H --> I["Health check và theo dõi"]
    I --> J["Giữ phiên bản trước để rollback"]
~~~

Artifact có thể là:

- Container image trong GitLab Container Registry.
- Binary hoặc installer có phiên bản trong Generic Package Registry.
- Package theo định dạng npm, Maven, PyPI hoặc NuGet trong Package Registry.
- Job artifact khi chỉ cần truyền kết quả giữa các job trong cùng pipeline và thời gian lưu phù hợp.

Với container image, tag theo commit SHA giúp truy vết nguồn build. Tuy nhiên, tag là nhãn có thể bị ghi đè. Khi cần nhận diện chính xác nội dung image, hãy lưu và triển khai theo **digest**, ví dụ:

~~~text
registry.example.com/platform/catalog-api@sha256:8b2f...e91a
~~~

Digest định danh nội dung image. Nếu staging và production cùng pull theo một digest, hai môi trường nhận đúng cùng một image. Các biến cấu hình và secret có thể khác theo môi trường, nhưng không nên bake chúng vào image khi build.

## 3. Chọn nơi lưu artifact

Không phải mọi đầu ra của pipeline đều nên lưu cùng một cách:

| Nhu cầu | Nơi lưu phù hợp | Lý do |
|---|---|---|
| Chuyển build output từ job build sang job test/deploy trong cùng pipeline | Job artifacts | Gắn với pipeline, dễ truyền giữa các stage. |
| Lưu binary có version để nhiều pipeline hoặc hệ thống khác tải | Generic Package Registry hoặc Package Registry | Có phiên bản và vòng đời độc lập với pipeline. |
| Lưu container image để triển khai | Container Registry | Quản lý image và tag; triển khai theo digest để cố định nội dung. |
| Tăng tốc tải dependency và có thể tạo lại khi mất | Cache | Cache không phải nguồn phát hành đáng tin cậy. |
| Lưu test report, coverage hoặc SBOM dạng report | Artifacts reports và paths | GitLab có thể hiển thị hoặc phân tích report; file paths giúp tải bằng chứng. |

Job artifacts thích hợp để truyền sản phẩm giữa các job của cùng pipeline. Nếu production có thể được phê duyệt nhiều ngày sau staging, thời hạn artifact phải đủ dài. Với release cần tồn tại sau pipeline hoặc được thăng hạng qua nhiều pipeline, lưu sản phẩm trong registry có version ổn định. Không dùng cache làm kho phát hành vì cache có thể bị xóa hoặc thay thế.

Nếu dùng Container Registry, kiểm tra cleanup policy để image đang được tham chiếu bởi release không bị xóa. Nếu dùng Package Registry, đặt version bất biến hoặc chính sách xử lý package trùng lặp phù hợp.

## 4. Gắn danh tính và bằng chứng cho mỗi bản phát hành

Mỗi artifact cần truy ngược được về mã nguồn và quy trình đã tạo nó. Một release manifest có thể ghi:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| Source commit | a81f...d20c | Xác định mã nguồn đã build. |
| Pipeline ID | 84521 | Tìm pipeline và log tạo artifact. |
| Artifact reference | catalog-api@sha256:... | Xác định chính xác binary/image. |
| Version | 2.4.0-rc.3 | Tên phiên bản cho người vận hành. |
| Build time | 2026-12-01T09:30:00Z | Ghi nhận thời điểm tạo. |
| Test result | passed | Cho biết bộ kiểm thử nào đã hoàn tất. |
| SBOM/checksum | Tên file và SHA-256 | Hỗ trợ kiểm kê thành phần và xác minh tính toàn vẹn. |

Manifest có thể được lưu cùng artifact hoặc trong Package Registry. Không đưa secret, access token hay giá trị biến nhạy cảm vào manifest. Nếu tạo checksum cho file, lưu checksum cùng version và xác minh lại trước khi deploy.

Một bản phát hành chỉ được thăng hạng khi artifact và bằng chứng kiểm thử cùng trỏ đến một source commit và một phiên bản. Không lấy test report của pipeline A để phê duyệt artifact do pipeline B build.

## 5. Pipeline mẫu: build một lần, staging trước, production sau

Ví dụ sau dùng Docker Buildx để build và push image một lần. Build metadata cung cấp digest; job ghi image reference theo digest vào file artifact. Các job staging và production đều đọc file đó để deploy cùng image.

~~~yaml
stages:
  - build
  - verify
  - staging
  - production

build_release_image:
  stage: build
  image: docker:27.5.1-cli
  services:
    - name: docker:27.5.1-dind
      alias: docker
  variables:
    DOCKER_HOST: tcp://docker:2376
    DOCKER_TLS_CERTDIR: "/certs"
  before_script:
    - apk add --no-cache jq
    - printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
  script:
    - docker buildx create --name ci-builder --driver docker-container --use
    - docker buildx inspect --bootstrap
    - docker buildx build --push --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" --metadata-file build-metadata.json .
    - IMAGE_DIGEST="$(jq -r '."containerimage.digest"' build-metadata.json)"
    - test -n "$IMAGE_DIGEST"
    - printf '%s@%s\n' "$CI_REGISTRY_IMAGE" "$IMAGE_DIGEST" > image-reference.txt
    - printf 'SOURCE_COMMIT=%s\n' "$CI_COMMIT_SHA" > release.env
    - printf 'IMAGE_REFERENCE=%s@%s\n' "$CI_REGISTRY_IMAGE" "$IMAGE_DIGEST" >> release.env
  artifacts:
    paths:
      - image-reference.txt
      - build-metadata.json
    reports:
      dotenv: release.env
    expire_in: 30 days
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

test_release_image:
  stage: verify
  image: docker:27.5.1-cli
  services:
    - name: docker:27.5.1-dind
      alias: docker
  variables:
    DOCKER_HOST: tcp://docker:2376
    DOCKER_TLS_CERTDIR: "/certs"
  needs:
    - job: build_release_image
      artifacts: true
  before_script:
    - printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
  script:
    - IMAGE_REF="$(cat image-reference.txt)"
    - docker pull "$IMAGE_REF"
    - ./scripts/test-image.sh "$IMAGE_REF"
    - ./scripts/security-check-image.sh "$IMAGE_REF"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

deploy_staging:
  stage: staging
  image: alpine:3.22
  needs:
    - job: build_release_image
      artifacts: true
    - job: test_release_image
      artifacts: false
  script:
    - IMAGE_REF="$(cat image-reference.txt)"
    - ./scripts/deploy.sh --environment staging --image "$IMAGE_REF"
    - ./scripts/smoke-test.sh staging
  environment:
    name: staging
    deployment_tier: staging
    url: https://staging.example.com
  resource_group: staging
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

deploy_production:
  stage: production
  image: alpine:3.22
  needs:
    - job: build_release_image
      artifacts: true
    - job: deploy_staging
      artifacts: false
  script:
    - IMAGE_REF="$(cat image-reference.txt)"
    - ./scripts/deploy.sh --environment production --image "$IMAGE_REF"
    - ./scripts/smoke-test.sh production
  environment:
    name: production
    deployment_tier: production
    url: https://app.example.com
  resource_group: production
  when: manual
  allow_failure: false
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
~~~

Các lệnh trong **scripts/** đại diện cho công cụ triển khai và kiểm thử của dự án; cần thay bằng lệnh thực tế của nền tảng đang dùng. Runner cho hai job Docker phải hỗ trợ Docker-in-Docker và được cấu hình phù hợp với chính sách bảo mật của tổ chức.

Điểm cần chú ý trong pipeline:

1. **build_release_image** build image một lần, push lên registry và lưu digest.
2. **test_release_image** pull image theo digest để kiểm thử đúng sản phẩm đã build.
3. **deploy_staging** lấy cùng file **image-reference.txt**, triển khai staging rồi chạy smoke test.
4. **deploy_production** chỉ xuất hiện trên default branch được bảo vệ, chờ staging thành công và yêu cầu người có quyền chạy job manual.
5. Cả hai deployment job dùng cùng digest. Không có lệnh build trong job staging hoặc production.

Job artifact ở đây có thời hạn 30 ngày để minh họa việc chuyển file tham chiếu trong cùng pipeline. Nếu thời gian chờ phê duyệt production có thể dài hơn, tăng thời hạn hoặc lưu manifest trong Package Registry. Image cần được giữ trong Container Registry ít nhất bằng thời gian hỗ trợ release và rollback.

## 6. Triển khai cùng artifact nhưng cấu hình riêng theo môi trường

Staging và production có thể cần endpoint, database, số replica hoặc giới hạn tài nguyên khác nhau. Những giá trị này nên được cấp lúc deploy, không được đóng gói thành hai image riêng.

| Cấu hình | Staging | Production |
|---|---|---|
| Environment name | staging | production |
| API endpoint | URL staging | URL production |
| Database | Database thử nghiệm | Database production |
| Replica/resources | Quy mô kiểm thử | Quy mô vận hành |
| Secret | Credential staging | Credential production |
| Image | Cùng digest | Cùng digest |

Khai báo CI/CD variables với environment scope phù hợp để job chỉ nhận cấu hình dành cho môi trường của nó. Production secrets nên là protected variables và chỉ được cấp cho protected refs. Không đặt secret trong Dockerfile, image layer, build argument, manifest hoặc artifact.

Nếu dùng external secrets hoặc cloud workload identity, hãy cấp quyền riêng theo environment. Staging không nên dùng credential có thể thay đổi dữ liệu production. Job deploy production chỉ cần quyền tối thiểu để cập nhật đúng tài nguyên.

## 7. Dùng environment để theo dõi deployment

Keyword **environment** tạo liên kết giữa job và môi trường đích. Mỗi deployment thành công được ghi trong lịch sử môi trường, giúp người vận hành xem commit, job và thời điểm triển khai.

Ví dụ:

~~~yaml
deploy_staging:
  script:
    - ./scripts/deploy.sh staging
  environment:
    name: staging
    deployment_tier: staging
    url: https://staging.example.com
~~~

GitLab hỗ trợ các deployment tier **development**, **testing**, **staging**, **production** và **other**. Khai báo **deployment_tier** giúp GitLab phân loại chính xác môi trường, nhất là khi tên nội bộ không chứa từ khóa quen thuộc như production hoặc staging.

GitLab có thể theo dõi các merge request mới được đưa vào giữa hai deployment nếu environment có tên phù hợp hoặc tier là staging/production. Điều này hỗ trợ người review hiểu bản phát hành hiện tại gồm những thay đổi nào.

## 8. Bảo vệ production bằng quyền và phê duyệt

Một job manual chỉ tạo điểm dừng trong pipeline; nó không tự giới hạn ai có thể deploy. Để bảo vệ môi trường production, cấu hình **protected environment**:

1. Mở **Settings > CI/CD** trong project.
2. Mở phần **Protected environments**.
3. Chọn **Protect an environment** và chọn **production**.
4. Cấu hình **Allowed to deploy** cho nhóm vận hành hoặc vai trò được phép.
5. Nếu cần, cấu hình các approval rules cho deployment.

Protected environments giúp giới hạn người được phép triển khai môi trường quan trọng. Tính năng này thuộc GitLab Premium và Ultimate. Người có quyền cập nhật cấu hình protected environment cần vai trò Maintainer hoặc Owner.

Deployment approvals cũng thuộc Premium và Ultimate. Khi bật approval rules, deployment bị chặn cho đến khi đủ số người duyệt. Sau khi được duyệt, GitLab không tự chạy deployment job; người có quyền vẫn phải khởi chạy job. Mặc định, người kích hoạt pipeline không thể tự phê duyệt deployment đó, trừ khi quản trị viên bật tùy chọn cho phép.

Approval nên xem xét bằng chứng cụ thể:

- Pipeline và commit SHA tạo artifact.
- Digest hoặc package version sẽ được triển khai.
- Kết quả unit/integration/security tests.
- Smoke test trên staging.
- SBOM, checksum hoặc chữ ký nếu quy trình yêu cầu.
- Kế hoạch rollback và người trực vận hành.

Không dùng phê duyệt thủ công để thay thế kiểm thử tự động. Approval là quyết định chấp nhận rủi ro sau khi có bằng chứng, không phải bằng chứng rằng artifact đã được kiểm thử.

## 9. Kiểm soát thứ tự và thời điểm deploy

Hai pipeline có thể cùng triển khai một môi trường. Nếu không có khóa, job của pipeline mới và cũ có thể chạy đồng thời hoặc hoàn tất sai thứ tự.

Sử dụng **resource_group** để tuần tự hóa thao tác:

~~~yaml
deploy_production:
  resource_group: production
  environment:
    name: production
  script:
    - ./scripts/deploy.sh production
~~~

Mọi job trong cùng project có thể thay đổi production cần dùng cùng resource group key. GitLab cũng có cài đặt **Prevent outdated deployment jobs** để ngăn một deployment job cũ ghi đè phiên bản mới đã triển khai. Cài đặt này đặc biệt quan trọng khi các pipeline chạy song song hoặc có manual deployment tồn tại lâu.

Nếu tổ chức có thời gian cấm phát hành, cấu hình **Deploy freeze** để ngăn deploy trong khoảng thời gian đã định. Job release vẫn có thể được tạo, nhưng deployment không nên vượt qua freeze window khi chính sách đang có hiệu lực.

Resource group chỉ khóa trong phạm vi project. Nếu nhiều project cùng cập nhật một môi trường, cần project triển khai trung tâm hoặc cơ chế khóa ngoài có phạm vi dùng chung.

## 10. Kiểm tra sau deploy và quyết định rollout

Staging thành công là điều kiện cần, nhưng chưa đủ để production an toàn. Sau mỗi lần deploy, hãy kiểm tra:

- Health endpoint trả trạng thái mong đợi.
- Smoke test xác nhận luồng quan trọng hoạt động.
- Log không có lỗi nghiêm trọng mới.
- Error rate, latency và saturation không vượt ngưỡng.
- Kết nối database, queue và dịch vụ phụ thuộc hoạt động.
- Phiên bản image/digest đang chạy đúng với release manifest.

Với hệ thống có rủi ro cao, có thể rollout theo từng nhóm instance hoặc một tỷ lệ người dùng nhỏ. Feature flags giúp tách thời điểm deploy code khỏi thời điểm bật chức năng. Nếu số liệu sau rollout xấu đi, dừng rollout hoặc tắt flag trước khi ảnh hưởng lan rộng.

Không chỉ kiểm tra HTTP 200 của trang chủ. Smoke test nên đi qua một số luồng nghiệp vụ đại diện và kiểm tra kết quả thực tế.

## 11. Chuẩn bị rollback trước khi phát hành

Rollback là triển khai lại một phiên bản đã biết ổn định. Cần lưu lại image digest hoặc package version của deployment trước để có thể triển khai lại đúng artifact đó.

Một quy trình rollback nên xác định:

1. Phiên bản hiện tại đang gặp lỗi và mức ảnh hưởng.
2. Phiên bản trước đã được xác nhận ổn định.
3. Artifact cũ còn tồn tại trong registry hoặc kho release.
4. Cấu hình môi trường và schema database tương thích với phiên bản cũ.
5. Người có quyền thực hiện rollback và cách xác minh sau rollback.

GitLab có lịch sử deployment và thao tác rollback từ trang **Operate > Environments**. Khi rollback deployment về một commit cụ thể, GitLab tạo một deployment record mới với job ID riêng, trỏ đến commit được chọn. Quy trình deploy thực tế phải được định nghĩa trong script của deployment job.

GitLab chạy các deployment jobs khi rollback. Nếu một job trước đó tạo artifact cần thiết cho deployment, artifact đó có thể phải được tạo lại thủ công từ trang pipeline. Ví dụ, nếu Terraform plan và apply nằm ở hai job khác nhau, cần chạy lại job tạo plan phù hợp trước khi apply.

Với container deployment, nên thiết kế script nhận một image reference cụ thể để rollback về digest trước đó. Không build lại source cũ rồi giả định image mới tạo ra giống hệt image đã phát hành.

### Migration database cần kế hoạch riêng

Rollback ứng dụng không tự đảo ngược schema database. Một migration có thể đã xóa cột hoặc đổi định dạng dữ liệu mà phiên bản cũ không đọc được.

Với thay đổi schema quan trọng, ưu tiên chiến lược **expand and contract**:

1. Thêm cột hoặc cấu trúc mới nhưng vẫn giữ cấu trúc cũ.
2. Deploy ứng dụng có thể đọc/ghi tương thích với cả hai dạng.
3. Chuyển dữ liệu và kiểm tra kết quả.
4. Chỉ xóa cấu trúc cũ ở một release sau khi không còn phiên bản nào cần dùng.

Trước release có migration rủi ro, chuẩn bị backup, kiểm tra khả năng phục hồi và xác định rõ migration nào có thể đảo ngược. Không chạy lệnh rollback schema tự động nếu chưa biết tác động lên dữ liệu người dùng.

## 12. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Staging và production chạy khác nhau dù cùng commit | Mỗi môi trường build lại image hoặc package. | Build một lần, lưu digest/version và deploy đúng artifact đó. |
| Production không tìm thấy artifact | Job artifact đã hết hạn hoặc pipeline khác không truy cập được artifact. | Dùng Package/Container Registry cho release dài hạn hoặc tăng thời hạn artifact. |
| Image tag trỏ đến nội dung khác | Tag bị ghi đè bởi pipeline khác. | Lưu và deploy theo digest, bảo vệ tag phát hành và kiểm tra cleanup policy. |
| Production job xuất hiện trên branch không tin cậy | Rules chưa giới hạn protected ref hoặc protected environment chưa cấu hình. | Giới hạn rules và bảo vệ environment/variables/Runner. |
| Manual job vẫn cho người không phù hợp deploy | Chỉ dùng when: manual mà chưa bảo vệ environment. | Cấu hình Allowed to deploy và approval rules. |
| Approval đã đủ nhưng deployment chưa chạy | GitLab không tự khởi chạy job sau approval. | Người có quyền chạy deployment job sau khi đủ phê duyệt. |
| Pipeline cũ ghi đè phiên bản mới | Deployment job chạy sai thứ tự. | Dùng resource_group và bật Prevent outdated deployment jobs. |
| Rollback ứng dụng nhưng lỗi database vẫn còn | Schema đã thay đổi theo cách phiên bản cũ không tương thích. | Dùng expand-and-contract, backup và kế hoạch migration riêng. |
| Rollback không có file build cần thiết | Deployment job cần artifact từ job trước đã hết hạn hoặc chưa chạy lại. | Tạo lại artifact cần thiết hoặc dùng package/image đã lưu theo version. |
| Health check xanh nhưng người dùng vẫn gặp lỗi | Kiểm tra quá nông hoặc chưa đi qua luồng nghiệp vụ. | Bổ sung smoke test và theo dõi error rate/latency theo chức năng. |

## 13. Bài thực hành

Trong project thử nghiệm, tạo pipeline phát hành một ứng dụng container:

1. Cấu hình job build tạo image và push theo commit SHA.
2. Lấy digest của image, ghi vào release manifest cùng commit SHA và pipeline ID.
3. Lưu manifest làm job artifact; giữ image trong Container Registry.
4. Tạo job test pull image theo digest, chạy kiểm thử và security check.
5. Tạo deployment job staging dùng digest từ manifest; chạy smoke test sau deploy.
6. Tạo deployment job production dạng manual, chỉ chạy trên protected default branch.
7. Cấu hình protected environment cho production và giới hạn người được deploy.
8. Nếu gói GitLab hỗ trợ, cấu hình approval rules và xác nhận job chỉ chạy sau khi đủ phê duyệt và có người khởi chạy.
9. Xác nhận staging và production dùng cùng image digest nhưng nhận cấu hình/secret riêng.
10. Tạo một bản phát hành mới có lỗi trong môi trường thử nghiệm; triển khai lại digest trước đó và kiểm tra lịch sử deployment.
11. Ghi lại commit, pipeline ID, artifact digest, test report, người phê duyệt, deployment ID và kết quả health check.

Không dùng production thật trong bài thực hành. Dùng hai môi trường giả lập hoặc hai namespace thử nghiệm và secret không có quyền truy cập dữ liệu thật.

## 14. Tự kiểm tra

- [ ] Tôi phân biệt build, deploy và release.
- [ ] Tôi giải thích được nguyên tắc build một lần và thăng hạng cùng artifact.
- [ ] Tôi biết khi nào dùng job artifact, Package Registry và Container Registry.
- [ ] Tôi nhận diện artifact bằng version, commit SHA và digest.
- [ ] Tôi biết vì sao tag image không thay thế digest khi cần định danh nội dung chính xác.
- [ ] Tôi truyền cùng artifact qua staging và production mà không build lại.
- [ ] Tôi cấp cấu hình và secret riêng theo environment.
- [ ] Tôi biết dùng environment, deployment_tier và deployment history.
- [ ] Tôi phân biệt manual job, protected environment và deployment approvals.
- [ ] Tôi dùng resource_group và Prevent outdated deployment jobs để tránh deploy chồng lấn hoặc lùi phiên bản.
- [ ] Tôi có smoke test, health check và tiêu chí dừng rollout.
- [ ] Tôi biết rollback cần artifact cũ, deployment script và kế hoạch tương thích database.

## Tài liệu tham khảo

- [GitLab Docs: Deployments](https://docs.gitlab.com/ci/environments/deployments/)
- [GitLab Docs: Deployment safety](https://docs.gitlab.com/ci/environments/deployment_safety/)
- [GitLab Docs: Protected environments](https://docs.gitlab.com/ci/environments/protected_environments/)
- [GitLab Docs: Deployment approvals](https://docs.gitlab.com/ci/environments/deployment_approvals/)
- [GitLab Docs: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab Docs: Environments](https://docs.gitlab.com/ci/environments/)
