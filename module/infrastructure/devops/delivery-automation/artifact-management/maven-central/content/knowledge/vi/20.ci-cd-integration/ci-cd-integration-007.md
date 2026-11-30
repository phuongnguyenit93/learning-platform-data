# Điều phối các lần chạy để không cùng xuất bản một tọa độ

Trong CI/CD, nhiều sự kiện có thể kích hoạt phát hành gần như cùng lúc: hai tag được tạo liên tiếp, maintainer bấm chạy lại workflow, hai pipeline cùng xử lý một release hoặc job retry sau khi mất kết nối. Nếu các job cùng upload một tọa độ Maven, chúng có thể tạo hai deployment cho cùng một phiên bản, ghi đè metadata của SNAPSHOT hoặc cạnh tranh cập nhật trạng thái repository.

Với release cố định, vấn đề nghiêm trọng hơn: Maven Central coi component đã công khai là bất biến. Một lần chạy có thể đã publish `com.acme.platform:date-utils:1.2.0`, trong khi lần chạy khác dùng cùng GAV nhưng chứa byte khác. Khi đó không thể sửa bằng cách upload đè cùng version. Pipeline cần điều phối theo tọa độ và lưu bằng chứng để biết một release đã được xử lý tới đâu.

Bài học thuộc chương **Tích hợp CI/CD** trong module quản lý artifact Maven Central. Module hướng dẫn quy trình sử dụng và xuất bản thư viện JVM, từ định danh GAV, xác minh namespace, chuẩn bị POM, ký artifact đến kiểm chứng bản phát hành bằng Maven, Gradle và CI/CD.

Sau bài học, bạn có thể:

- Nhận diện race condition khi nhiều workflow cùng publish một GAV.
- Thiết kế khóa đồng thời theo repository và tọa độ `groupId:artifactId:version`.
- Kết hợp concurrency lock với release ledger và kiểm soát idempotency.
- Cấu hình GitHub Actions, GitLab CI hoặc Jenkins để serialize bước publish.
- Điều phối release multi-module/BOM như một release set.
- Xử lý retry, timeout và trạng thái không xác định mà không upload mù lần nữa.

## 1. Race condition khi hai pipeline cùng publish

Giả sử hai workflow được kích hoạt gần như đồng thời cho cùng tọa độ:

```text
Workflow A                         Workflow B
-----------                         -----------
Build date-utils 1.2.0             Build date-utils 1.2.0
Prepare bundle A                   Prepare bundle B
Upload bundle A                    Upload bundle B
Portal processes A                 Portal processes B
Publish A                          Publish B
       \                             /
        \                           /
         cùng GAV, hai deployment
```

Hai workflow có thể khác nhau ở:

- Commit nguồn hoặc nội dung tag.
- Dependency đã resolve tại thời điểm build.
- Version plugin/compiler hoặc biến môi trường.
- Metadata POM được sinh từ thông tin Git.
- Artifact được ký hoặc đóng gói từ hai workspace khác nhau.

Hậu quả tùy repository và thời điểm:

| Tình huống | Rủi ro |
|---|---|
Hai job gửi cùng release GAV | Tạo deployment trùng, một job bị từ chối hoặc trạng thái khó đối soát |
Hai job dùng cùng GAV nhưng byte khác | Không xác định được artifact nào là bản release dự kiến; release đã công khai không thể ghi đè |
Hai job publish SNAPSHOT | Cùng cập nhật metadata snapshot; consumer có thể nhận bản không theo thứ tự mong muốn |
Job retry sau timeout | Lần upload đầu có thể đã thành công dù client không nhận được phản hồi; retry có thể tạo deployment thứ hai |
Multi-module publish song song | BOM có thể được công khai trước khi một số module mà nó quản lý đã sẵn sàng |

Vấn đề không chỉ là hai lệnh chạy cùng lúc. Pipeline cần biết **tọa độ nào đang được giữ chỗ, nội dung nào được phép phát hành và lần chạy trước đã kết thúc ở trạng thái nào**.

## 2. Chọn phạm vi khóa theo tọa độ

Với Maven, tọa độ cơ bản là:

```text
groupId:artifactId:version
```

Ví dụ:

```text
com.acme.platform:date-utils:1.2.0
```

Khóa điều phối nên gồm cả repository/đích publish và tọa độ:

```text
central-release:com.acme.platform:date-utils:1.2.0
```

Thêm tên repository/đích giúp tránh khóa nhầm giữa các môi trường hoặc repository độc lập. Với một artifact có nhiều classifier như JAR chính, sources JAR và Javadoc JAR, chúng thường thuộc cùng một release GAV; khóa theo GAV sẽ bảo vệ toàn bộ tập file của component.

| Phạm vi | Ví dụ khóa | Khi phù hợp |
|---|---|---|
Một GAV | `central:com.acme.platform:date-utils:1.2.0` | Các artifact được phát hành độc lập |
Một release set | `central:acme-platform:2.4.0` | BOM và nhiều module phải được upload/publish cùng đợt |
Toàn repository dự án | `central:acme-platform-release` | Dự án nhỏ, muốn đơn giản hóa điều phối trước khi tối ưu song song |

Khóa theo GAV cho phép hai artifact khác nhau phát hành song song. Khóa rộng hơn giảm mức song song nhưng dễ bảo đảm tính nhất quán của release set. Chọn phạm vi dựa trên quan hệ phụ thuộc giữa các component, không chỉ dựa trên tốc độ pipeline.

Nếu một bundle chứa BOM cùng nhiều module, cần bảo vệ toàn bộ release set. Có thể dùng một khóa release-set duy nhất hoặc reserve tất cả GAV trong một thao tác nguyên tử. Nếu phải lấy nhiều khóa riêng, sắp xếp tọa độ theo thứ tự cố định trước khi acquire để tránh deadlock.

## 3. Concurrency lock và release ledger là hai lớp khác nhau

**Concurrency lock** ngăn hai job cùng đi vào vùng publish tại một thời điểm. **Release ledger** ghi nhận tọa độ đã được reserve, digest của artifact và trạng thái phát hành. Cần cả hai.

Một lock đơn thuần không bảo đảm idempotency:

1. Job A lấy lock, publish GAV `1.2.0`, rồi nhả lock.
2. Job B đang chờ lấy lock sau đó.
3. Job B lấy được lock và vẫn có thể chạy publish lại cùng GAV.

Lock đã ngăn upload đồng thời, nhưng không ngăn lần publish lặp sau đó. Release ledger giải quyết phần này bằng cách kiểm tra trạng thái trước khi upload.

### Mẫu release ledger

Ledger có thể được lưu trong database, release service hoặc hệ thống lưu trữ có thao tác ghi nguyên tử. Một record tối thiểu:

| Trường | Ý nghĩa |
|---|---|
`repository` | Đích publish, ví dụ Central Portal |
`group_id` | Maven groupId |
`artifact_id` | Maven artifactId |
`version` | Maven version |
`source_ref` | Tag/commit nguồn |
`artifact_digest` | Digest của bundle hoặc manifest artifact |
`state` | Trạng thái điều phối nội bộ |
`deployment_id` | ID deployment do Central Portal trả về |
`created_at`, `updated_at` | Thời điểm tạo/cập nhật |
`owner_run_id` | Workflow/job đang giữ quyền xử lý |

Có thể dùng unique constraint trên `(repository, group_id, artifact_id, version)` để chỉ có một reservation cho một tọa độ. Với multi-module release, tạo một release-set record và các component record trong cùng transaction nếu database hỗ trợ.

### Trạng thái ledger gợi ý

| State nội bộ | Ý nghĩa | Xử lý tiếp |
|---|---|---|
`RESERVED` | Một job đã chiếm quyền phát hành tọa độ | Chỉ owner run được tiếp tục |
`BUILT` | Artifact và digest đã được chốt | So sánh với release request |
`UPLOADING` | Đang gửi bundle | Không cho job khác upload cùng tọa độ |
`UPLOADED` | Có deployment ID | Poll deployment, không upload lại |
`VALIDATED` | Portal validation đạt | Chờ approval hoặc publish tự động |
`PUBLISHING` | Đang công khai | Tiếp tục theo dõi |
`PUBLISHED` | Release đã công khai và hậu kiểm xong | Retry cùng digest có thể trả kết quả idempotent |
`FAILED_RETRYABLE` | Lỗi được xác định là có thể thử lại | Retry theo cùng reservation và cùng digest |
`FAILED_FINAL` | Lỗi cần thay đổi nội dung/cấu hình hoặc cần điều tra | Chặn retry tự động |

Các state này là mô hình nội bộ minh họa, không phải tên state của Central Publisher API. Lưu riêng `deploymentState` mà Portal trả về để đối chiếu.

### Quy tắc idempotency

Khi một job yêu cầu publish:

1. Tính digest cho bundle/manifest artifact đã chốt.
2. Thực hiện reserve tọa độ bằng thao tác nguyên tử.
3. Nếu chưa có record, tạo reservation và gắn owner run.
4. Nếu record đã `PUBLISHED` và digest trùng, trả về kết quả đã phát hành; không upload lại.
5. Nếu record đã tồn tại với digest khác, từ chối và yêu cầu version mới.
6. Nếu record đang `UPLOADING`, `UPLOADED` hoặc `PUBLISHING`, job mới chờ hoặc đọc trạng thái; không khởi động một upload độc lập.
7. Nếu trạng thái trước chưa rõ do timeout, truy vấn Portal bằng deployment ID hoặc đối soát repository trước khi quyết định retry.

Với release cố định, cùng GAV nhưng khác digest phải là lỗi cần xử lý. Không dùng “last writer wins” cho artifact release.

## 4. Luồng publish có điều phối

```text
Tag được bảo vệ / release được phê duyệt
                  |
                  v
         Build + test + sign
                  |
                  v
        Chốt bundle và SHA-256
                  |
                  v
       Acquire lock theo GAV/set
                  |
                  v
        Reserve/check release ledger
             /           \
      Đã PUBLISHED     Chưa phát hành
      cùng digest           |
          |                 v
      Skip upload       Upload một lần
                            |
                            v
                     Lưu deployment ID
                            |
                            v
                     Poll Portal status
                            |
                 +----------+----------+
                 |                     |
              FAILED                VALIDATED
                 |                     |
          Lưu lỗi, dừng         Approval / auto policy
                                       |
                                       v
                                  PUBLISHING
                                       |
                                       v
                                   PUBLISHED
                                       |
                                       v
                                Hậu kiểm + ledger
                                       |
                                       v
                                   Release lock
```

Khóa phải được giữ trong suốt vùng tới hạn: kiểm tra ledger, upload, ghi deployment ID, theo dõi kết quả và cập nhật trạng thái cuối. Nếu chỉ khóa riêng lệnh upload nhưng bỏ khóa trước khi lưu deployment ID, một job khác có thể lọt vào khoảng trống đó.

Đối với quy trình cần thời gian chờ Portal lâu, có thể dùng lease lock có gia hạn định kỳ. Lease cần fencing token hoặc owner token để một job cũ hết lease không thể tiếp tục ghi trạng thái sau khi job mới đã nhận quyền. Không dùng lease ngắn hơn thời gian upload/publish mà không có heartbeat và fencing.

## 5. Cấu hình GitHub Actions

GitHub Actions hỗ trợ `concurrency` ở cấp workflow hoặc job. Ví dụ dưới đây dùng một group chung theo tag để các workflow release cùng tag trong repository không publish đồng thời:

```yaml
name: Publish Maven artifact

on:
  push:
    tags:
      - "v*"
concurrency:
  group: central-release-${{ github.ref_name }}
  cancel-in-progress: false

jobs:
  publish:
    if: startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.ref }}

      - name: Verify tag matches project version
        run: ./ci/verify-release-coordinate.sh $GITHUB_REF_NAME

      - name: Build and verify
        run: ./mvnw --batch-mode clean verify

      - name: Publish through release gate
        run: ./ci/publish-with-ledger.sh
        env:
          CENTRAL_TOKEN_USERNAME: ${{ secrets.CENTRAL_TOKEN_USERNAME }}
          CENTRAL_TOKEN_PASSWORD: ${{ secrets.CENTRAL_TOKEN_PASSWORD }}
```

Concurrency group trong ví dụ dùng prefix chung và tên tag, vì vậy các workflow trong cùng repository phát hành cùng tag sẽ chia sẻ một khóa. Nếu cùng một GAV có thể được phát hành từ nhiều tag hoặc nhiều repository, hãy chuẩn hóa khóa theo GAV đã được kiểm tra và dùng release ledger/lock service dùng chung; không lấy tọa độ trực tiếp từ input chưa xác thực. Secret được tham chiếu qua GitHub Secrets.

Lưu ý về GitHub concurrency:

- Chỉ một run trong cùng concurrency group được chạy tại một thời điểm.
- `cancel-in-progress: false` giữ run đang chạy khi có run mới.
- GitHub có thể thay thế run đang pending bằng run pending mới hơn; không bảo đảm FIFO cho mọi lần chạy.
- Concurrency group không phải release ledger và không phát hiện hai run khác digest nếu chúng lần lượt chạy.
- Nếu nhiều repository cần khóa chung một tọa độ, concurrency của một repository không đủ; dùng release service/database dùng chung.

Nếu workflow phát hành một release set gồm BOM và nhiều module, dùng group ở cấp release-set, ví dụ `central-acme-platform-2.4.0`, thay vì chỉ khóa module đầu tiên.

## 6. Cấu hình GitLab CI với resource_group

GitLab CI có `resource_group` để serialize các job cùng dùng một tài nguyên. Ví dụ:

```yaml
publish_release:
  stage: deploy
  image: maven:3.9-eclipse-temurin-17
  rules:
    - if: '$CI_COMMIT_TAG'
  resource_group: "central-$GROUP_ID-$ARTIFACT_ID-$CI_COMMIT_TAG"
  script:
    - ./mvnw --batch-mode clean verify
    - ./ci/publish-with-ledger.sh
  variables:
    GIT_STRATEGY: fetch
  environment:
    name: maven-central
```

Trong thực tế, `GROUP_ID` và `ARTIFACT_ID` phải được khai báo ở project/group variables hoặc lấy từ metadata đã kiểm tra. Không cho phép giá trị do người gọi tùy ý nhập mà không xác nhận với POM.

`resource_group` serialize job dùng cùng resource group trong phạm vi project GitLab. Có thể cấu hình process mode của resource group qua API để điều khiển thứ tự xử lý job; thứ tự mặc định không nên được hiểu là FIFO. Nếu cần phối hợp giữa nhiều GitLab project, hãy dùng một dịch vụ khóa hoặc release ledger dùng chung.

Protected tags, protected environments và protected variables cần được cấu hình cùng nhau để chỉ pipeline release đã được phê duyệt mới truy cập Central token.

## 7. Cấu hình Jenkins với Lockable Resources

Jenkins có thể dùng Lockable Resources Plugin để khóa theo tọa độ:

```groovy
pipeline {
    agent any

    parameters {
        string(name: 'GROUP_ID', defaultValue: 'com.acme.platform')
        string(name: 'ARTIFACT_ID', defaultValue: 'date-utils')
        string(name: 'VERSION', defaultValue: '1.2.0')
    }

    stages {
        stage('Build and verify') {
            steps {
                sh './mvnw --batch-mode clean verify'
            }
        }

        stage('Publish') {
            steps {
                script {
                    def resourceName = 'central-' + params.GROUP_ID + '-' + params.ARTIFACT_ID + '-' + params.VERSION
                    lock(resource: resourceName) {
                        withCredentials([
                            usernamePassword(
                                credentialsId: 'central-portal-token',
                                usernameVariable: 'CENTRAL_TOKEN_USERNAME',
                                passwordVariable: 'CENTRAL_TOKEN_PASSWORD'
                            )
                        ]) {
                            sh './ci/publish-with-ledger.sh'
                        }
                    }
                }
            }
        }
    }
}
```

Tên credential `central-portal-token` là ID minh họa trong Jenkins Credentials. Đảm bảo plugin Lockable Resources đã được cài và quyền tạo/đặt resource bị giới hạn. Nếu resource động không được khai báo trước, kiểm tra chính sách plugin và cấu hình resource theo tài liệu Jenkins đang sử dụng.

Đối với Jenkins controller chạy nhiều agent, lock phải do plugin quản lý tập trung; không dùng file lock cục bộ trên agent vì hai agent có thể không chia sẻ filesystem.

## 8. Kết hợp Maven và Gradle với release gate chung

Concurrency của CI chỉ là lớp ngoài. Cả Maven và Gradle nên gọi cùng một release gate để áp dụng cùng quy tắc reserve, digest và trạng thái.

### Maven

```sh
./mvnw --batch-mode clean verify
./ci/create-release-bundle.sh
./ci/publish-with-ledger.sh \
  --repository central \
  --group-id com.acme.platform \
  --artifact-id date-utils \
  --version 1.2.0 \
  --bundle build/release/central-bundle.zip
```

### Gradle

```sh
./gradlew clean check
./gradlew publishToMavenLocal
./ci/create-release-bundle.sh
./ci/publish-with-ledger.sh \
  --repository central \
  --group-id com.acme.platform \
  --artifact-id date-utils \
  --version 1.2.0 \
  --bundle build/release/central-bundle.zip
```

Các script trong ví dụ là giao diện giả định của release gate nội bộ, không phải lệnh có sẵn của Maven hoặc Gradle. Mục tiêu là để mọi công cụ build dùng chung một cơ chế khóa và ledger; không tạo hai cách publish độc lập với chính sách khác nhau.

Nếu Central Publishing Maven Plugin hoặc Gradle publishing plugin tự thực hiện upload, hãy đặt task/command upload bên trong vùng khóa và tích hợp bước ghi ledger trước/sau task. Không chạy song song hai publisher cho cùng publication.

## 9. Xử lý retry và timeout an toàn

Lỗi khó nhất là client timeout sau khi upload nhưng trước khi nhận deployment ID. Không thể biết ngay server đã nhận bundle hay chưa. Nếu pipeline upload lại ngay, có thể tạo deployment thứ hai.

Quy trình recovery:

1. Đánh dấu ledger `UPLOAD_OUTCOME_UNKNOWN`, không xóa reservation.
2. Kiểm tra log HTTP/client đã lưu và tìm deployment ID nếu response có ghi nhận.
3. Nếu có deployment ID, gọi Publisher API status để đối soát.
4. Nếu không có ID, kiểm tra Central Portal theo thời điểm, deployment name và PURL nếu có thể.
5. Nếu Portal đã nhận bundle, gắn deployment ID vào ledger và tiếp tục poll; không upload lại.
6. Chỉ retry upload khi đã xác định request trước không tạo deployment.

Không coi timeout là bằng chứng upload thất bại. Tương tự, không coi client job bị hủy là bằng chứng Portal đã dừng xử lý.

### Phân loại retry

| Lỗi | Hành động |
|---|---|
HTTP timeout sau khi gửi body | Trạng thái không xác định; đối soát Portal trước |
HTTP 401/403 | Không retry liên tục; sửa token/quyền |
Validation `FAILED` | Sửa artifact/POM/signature, tạo bundle mới và version mới nếu nội dung GAV release đã bị dùng |
Portal `PUBLISHING` | Tiếp tục poll; không upload lại |
Portal `PUBLISHED` | Ghi ledger hoàn tất; retry cùng digest trả kết quả idempotent |
Lỗi mạng trước khi gửi request | Có thể retry theo backoff nếu client chứng minh request chưa được gửi |
HTTP 5xx | Đối soát deployment trước; retry có backoff và giới hạn số lần |

Với release cố định, không thay đổi bundle sau khi đã ký. Nếu digest khác với record đã reserve, dừng và tạo version mới theo chính sách versioning. Với SNAPSHOT, cùng version có thể thay đổi theo thiết kế nhưng vẫn nên serialize update metadata và ghi digest/build timestamp để truy vết.

## 10. Điều phối release multi-module và BOM

Một release platform có thể chứa:

```text
com.acme.platform:acme-platform-bom:2.4.0
com.acme.platform:acme-core:2.4.0
com.acme.platform:acme-json:2.4.0
com.acme.platform:acme-http:2.4.0
```

Nếu upload từng module độc lập và publish ngay, consumer có thể thấy BOM trước khi các JAR đã được công khai. Cách an toàn hơn là tạo một release set:

1. Build và test toàn bộ reactor/project.
2. Chốt GAV và digest cho từng component.
3. Reserve release-set ID cùng danh sách GAV trong một transaction.
4. Tạo một bundle có BOM và các module thuộc cùng release.
5. Upload bundle một lần, lưu deployment ID.
6. Chờ validation cho toàn bộ component.
7. Review danh sách PURL và publish deployment.
8. Hậu kiểm BOM và từng module sau khi published.
9. Đánh dấu release set hoàn tất trong ledger.

Nếu repository/publisher không hỗ trợ một bundle atomic cho toàn bộ release set, phải công bố thứ tự phụ thuộc rõ ràng: publish các module trước, kiểm tra chúng có thể tải, rồi mới publish BOM tham chiếu tới chúng. Không để BOM trở thành entry point công khai trước khi dependency được quản lý đã tồn tại.

Đối với nhiều khóa GAV, dùng một khóa release-set duy nhất thường đơn giản hơn việc lấy từng khóa. Nếu bắt buộc lấy khóa riêng, sắp xếp khóa theo chuỗi GAV trước khi acquire, giữ toàn bộ tới khi release set được ghi trạng thái cuối và release theo thứ tự ngược.

## 11. Bảo vệ nguồn kích hoạt và quyền publish

Concurrency lock không thay thế kiểm soát quyền. Pipeline release nên:

- Chỉ chạy từ protected tag hoặc workflow được phê duyệt.
- Kiểm tra tag khớp chính xác version trong Maven POM/Gradle project.
- Không cấp publishing token cho pull request từ fork hoặc nhánh không tin cậy.
- Dùng environment approval hoặc protected environment cho bước công khai.
- Tách quyền build/test khỏi quyền publish; build không cần credential Central.
- Giới hạn quyền sửa workflow, secrets và release tag.
- Ghi commit, tag, digest, deployment ID và người phê duyệt.
- Không in token, private key, passphrase hoặc file settings có credential ra log.

Nếu dùng reusable workflow hoặc release service tập trung, kiểm tra repository caller có được phép gọi workflow và có quyền yêu cầu publish tọa độ tương ứng hay không. Không tin các input `groupId`, `artifactId`, `version` nếu chúng không được đối chiếu với POM và artifact đã build.

## 12. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
Hai job upload cùng GAV gần như đồng thời | Chưa có concurrency group/lock theo tọa độ | Thêm lock ở cấp repository + GAV hoặc release set |
Job B chạy sau A và upload lại cùng release | Chỉ có lock, chưa có ledger/idempotency | Kiểm tra ledger; cùng digest đã published thì skip, digest khác thì fail |
Retry tạo deployment thứ hai | Upload trước timeout nhưng server đã nhận | Đối soát deployment ID/status trước khi upload lại |
GitHub pending run biến mất | Concurrency group chỉ giữ một pending run và run mới hơn thay thế | Không dùng concurrency làm hàng đợi release bền vững; dùng release ledger/queue |
Hai repo cùng publish cùng GAV | Lock scope chỉ trong một repo/project | Dùng lock service/database chung cho mọi publisher |
BOM công khai trước module | Publish từng component không có release-set gate | Gom bundle hoặc publish dependency trước, BOM sau |
Job cũ tiếp tục ghi ledger sau khi lease hết | Không có fencing token/owner validation | Dùng lease có fencing và kiểm tra owner trước mỗi transition |
SNAPSHOT consumer nhận metadata không như mong muốn | Nhiều publisher ghi cùng snapshot version | Serialize publish, tránh build song song ghi metadata và ghi nhận digest |
Workflow chạy sai version | Tag và POM/Gradle version không khớp | Kiểm tra release coordinate trước khi acquire/publish |
Lock bị giữ mãi sau crash | Không có timeout/lease/recovery owner | Dùng lease có heartbeat và quy trình reconcile trạng thái |

## 13. Checklist thiết kế pipeline

### Trước khi publish

- [ ] Trigger chỉ nhận tag/branch release được bảo vệ.
- [ ] Version trong tag khớp version trong POM/Gradle.
- [ ] Build, test, metadata và chữ ký hoàn tất trước upload.
- [ ] Bundle đã chốt và có SHA-256 manifest.
- [ ] Lock key chứa repository và GAV hoặc release-set ID.
- [ ] Release ledger reserve tọa độ bằng thao tác nguyên tử.
- [ ] Digest đã được so sánh với mọi record release hiện có.

### Trong khi publish

- [ ] Chỉ owner run giữ lock được phép upload.
- [ ] Deployment ID được lưu ngay sau upload response.
- [ ] Timeout chuyển sang trạng thái outcome unknown để reconcile.
- [ ] Poll Portal status tới trạng thái kết thúc.
- [ ] Job khác cùng tọa độ không thể upload độc lập.
- [ ] Release set multi-module được kiểm tra đủ component trước publish.

### Sau khi publish

- [ ] Deployment đạt `PUBLISHED`.
- [ ] Artifact được tải lại và hash khớp manifest.
- [ ] Chữ ký được xác minh bằng fingerprint tin cậy.
- [ ] Consumer smoke test resolve đúng GAV.
- [ ] Ledger ghi `PUBLISHED`, deployment ID, digest, tag và commit.
- [ ] Lock được giải phóng sau khi trạng thái cuối được ghi.
- [ ] Retry cùng digest trả kết quả idempotent; digest khác bị từ chối.

## 14. Bài tập tự kiểm tra

**Bài 1.** Hai workflow cùng publish `com.acme.platform:date-utils:1.2.0`. Chỉ thêm concurrency group có đủ ngăn lần chạy thứ hai publish lại sau khi lần đầu kết thúc không?

**Đáp án:** Không. Concurrency chỉ serialize các lần chạy đồng thời. Cần release ledger hoặc reservation có unique constraint để phát hiện GAV đã `PUBLISHED`; cùng digest thì skip, digest khác thì fail.

**Bài 2.** Upload Central Portal timeout sau khi client đã gửi bundle. Có nên chạy lại lệnh upload ngay không?

**Đáp án:** Không. Server có thể đã nhận bundle nhưng client mất response. Giữ reservation, tìm deployment ID/status trong Portal và chỉ retry khi xác định request trước không tạo deployment.

**Bài 3.** GitHub Actions dùng `cancel-in-progress: false`. Có bảo đảm tất cả release pending chạy theo thứ tự tạo không?

**Đáp án:** Không. GitHub concurrency chỉ giữ một run đang chạy và một run pending; pending mới có thể thay pending cũ. Nếu cần hàng đợi FIFO bền vững, dùng release queue hoặc ledger riêng.

**Bài 4.** BOM và ba module được publish thành bốn deployment độc lập. Làm sao tránh consumer thấy BOM trước các module?

**Đáp án:** Gom BOM và module vào một release bundle nếu quy trình hỗ trợ; nếu không, publish và hậu kiểm module trước, sau đó mới publish BOM. Điều phối bằng release-set lock.

**Bài 5.** Hai lần chạy cùng GAV có digest khác nhau nhưng lần đầu đã `PUBLISHED`. Có nên cho lần thứ hai upload để “cập nhật” không?

**Đáp án:** Không. Release cố định trên Maven Central là bất biến. Từ chối lần chạy thứ hai và phát hành version mới theo chính sách versioning.

## 15. Quy trình vận hành đề xuất

1. **Xác thực nguồn kích hoạt.** Chỉ nhận tag/workflow release đã được bảo vệ và phê duyệt.
2. **Kiểm tra tọa độ.** Đối chiếu GAV trong POM/Gradle với tag và input của workflow.
3. **Build một lần.** Test, đóng gói, ký và tạo manifest digest cho bundle bất biến.
4. **Acquire lock.** Khóa theo repository + GAV hoặc release set.
5. **Reserve ledger.** Kiểm tra record hiện có, digest và trạng thái; từ chối nội dung xung đột.
6. **Upload một lần.** Lưu deployment ID ngay khi có phản hồi.
7. **Theo dõi Portal.** Poll validation/publishing; không upload lại khi trạng thái còn đang xử lý.
8. **Publish và hậu kiểm.** Xác nhận `PUBLISHED`, hash/chữ ký và consumer resolution.
9. **Commit ledger.** Lưu trạng thái cuối, digest, deployment ID, tag, commit và approval.
10. **Giải phóng lock.** Chỉ nhả sau khi trạng thái đã được ghi; retry dùng cùng digest phải idempotent.

## Tài liệu tham khảo

- [GitHub Actions — Control workflow concurrency](https://docs.github.com/en/actions/using-jobs/using-concurrency)
- [GitLab CI — Resource groups](https://docs.gitlab.com/ci/resource_groups/)
- [Jenkins — Lockable Resources Plugin](https://plugins.jenkins.io/lockable-resources/)
- [Sonatype — Central Publisher Portal API](https://central.sonatype.org/publish/publish-portal-api/)
- [Sonatype — Publishing requirements and immutability](https://central.sonatype.org/publish/requirements/)

Điều phối phát hành an toàn cần cả **serialize** và **idempotency**. Khóa ngăn hai job ghi cùng tọa độ cùng lúc; ledger xác định GAV đã được xử lý bằng nội dung nào và ngăn retry phát hành một release khác dưới cùng version. Với release multi-module, quản lý cả release set để BOM và các thư viện được công khai nhất quán.
