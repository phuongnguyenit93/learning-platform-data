# Chọn điểm kiểm soát trước khi artifact không còn có thể sửa

## 1. Vì sao phải chọn đúng điểm kiểm soát?

Phát hành thư viện JVM lên Maven Central là một thao tác có hậu quả lâu dài. Trước khi công bố, nhóm có thể sửa POM, build lại JAR, ký lại artifact, tạo deployment bundle mới và chạy validation lại. Sau khi một release đã được publish công khai, artifact gắn với tọa độ GAV đó được xem là bất biến: không thể đơn giản upload một JAR khác để ghi đè cùng groupId, artifactId và version.

Ví dụ, nhóm đã phát hành:

~~~text
com.example:telemetry-core:1.5.0
~~~

Sau đó phát hiện JAR thiếu một class public hoặc POM khai báo sai dependency. Không nên cố publish một file mới với cùng GAV 1.5.0. Cách xử lý thông thường là sửa mã nguồn/metadata, tăng version lên 1.5.1, build và phát hành một release mới; đồng thời thông báo cho người dùng về bản bị ảnh hưởng.

Vì vậy, câu hỏi vận hành quan trọng là: **những kiểm tra nào phải hoàn tất trước khi chuyển deployment sang trạng thái công khai?**

Trong module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, vòng đời triển khai đi từ build, chuẩn bị bundle, upload, validation, publish đến kiểm chứng consumer. Bài học này tập trung vào các điểm kiểm soát ở từng giai đoạn, đặc biệt là cổng phê duyệt cuối trước khi publish.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao release đã publish trên Maven Central cần được coi là bất biến theo GAV.
2. Phân biệt kiểm tra trước upload, Portal validation, kiểm tra trước publish và kiểm chứng sau publish.
3. Chọn điểm dừng phù hợp cho quy trình USER_MANAGED hoặc AUTOMATIC.
4. Thiết kế approval gate dựa trên GAV, deployment ID, kết quả validation và consumer test.
5. Xử lý release sai bằng version mới và thông tin hướng dẫn migration.
6. Lưu bằng chứng release để truy vết ai duyệt, bundle nào được gửi và artifact nào đã công bố.

## 2. Hiểu ranh giới có thể sửa và không thể sửa

Vòng đời phát hành có một ranh giới quan trọng: **trước khi publish**, deployment có thể được kiểm tra và dừng lại; **sau khi publish**, release đã được công bố và không nên xem repository công khai như một nơi có thể thay nội dung tùy ý.

| Giai đoạn | Có thể sửa nội dung release? | Cách xử lý phù hợp |
| --- | --- | --- |
| Source code chưa build | Có | Sửa code, test và tạo build mới |
| Artifact/bundle ở staging nội bộ | Có | Build lại, ký lại, tạo checksum và bundle mới |
| Bundle đã upload, đang validation | Chưa công khai | Đọc kết quả; nếu sai, không publish và xử lý deployment |
| Deployment VALIDATED, chưa publish | Chưa công khai | Chạy kiểm tra cuối, duyệt hoặc drop nếu không dùng |
| Deployment PUBLISHING | Đang công bố | Không tạo upload trùng; theo dõi trạng thái và xử lý theo kết quả Portal |
| Deployment PUBLISHED | Release đã công khai | Không ghi đè cùng GAV; sửa bằng version mới |

Một deployment có thể được Portal nhận và validation thành công nhưng chưa được công bố. Đối với luồng USER_MANAGED, trạng thái VALIDATED là điểm dừng có giá trị: nhóm có thể kiểm tra bundle và yêu cầu người có thẩm quyền duyệt trước khi gọi Publish.

Khi deployment ở PUBLISHED, nhóm cần kiểm tra khả năng tiêu thụ thực tế. Nếu phát hiện lỗi, hãy chuẩn bị một release mới; không giả định có thể xóa hoặc thay file cũ theo cách của một repository nội bộ.

## 3. Các cổng kiểm soát trong toàn bộ vòng đời

Một quy trình an toàn thường có các cổng sau:

~~~mermaid
flowchart TD
    A["Chọn commit và version release"] --> B["Gate 1: source, version, metadata"]
    B --> C["Build, test, package, sign"]
    C --> D["Gate 2: kiểm tra artifact và bundle"]
    D --> E["Upload deployment bundle"]
    E --> F["Portal validation"]
    F --> G{"Validation đạt?"}
    G -->|Không| H["Giữ lỗi, sửa nguồn và tạo bundle mới"]
    H --> C
    G -->|Có| I["Gate 3: consumer test và phê duyệt"]
    I --> J{"Được phép publish?"}
    J -->|Không| K["Giữ USER_MANAGED hoặc drop nếu không cần điều tra"]
    J -->|Có| L["Publish"]
    L --> M["Theo dõi PUBLISHED"]
    M --> N["Gate 4: kiểm chứng consumer và lưu release record"]
~~~

Mỗi gate cần có:

- **Điều kiện vào:** artifact hoặc deployment đang ở trạng thái nào.
- **Bằng chứng:** log, kết quả test, POM, checksum, validation result hoặc approval.
- **Người/quy trình quyết định:** CI tự động hay người có thẩm quyền.
- **Điều kiện dừng:** trường hợp nào phải chặn publish.
- **Kết quả:** pass, fail hoặc chờ bổ sung thông tin.

Không phải gate nào cũng cần một người bấm nút. Các kiểm tra lặp lại và xác định được có thể tự động hóa; quyết định phát hành công khai cần theo chính sách quản trị release của tổ chức.

## 4. Gate 1 — Chốt nguồn, GAV và version trước khi build

Sai sót ở định danh hoặc nguồn mã thường lan qua mọi bước sau. Trước khi tạo artifact, xác nhận:

1. Commit/tag được chọn là nguồn chính thức của release.
2. groupId thuộc namespace đã xác minh và tài khoản/pipeline có quyền phát hành.
3. artifactId đúng với tên thư viện đã công bố.
4. version là release cụ thể, không phải hậu tố -SNAPSHOT.
5. Quy tắc chuyển đổi Git tag và version đã rõ, ví dụ tag v1.5.0 tương ứng version 1.5.0.
6. Mỗi module trong multi-module build có GAV và dependency đúng.
7. Release notes mô tả đúng version và thay đổi dự kiến.

### Kiểm tra version và tag

~~~text
Git tag:        v1.5.0
Git commit:     8d9c... (commit được tag trỏ tới)
Maven version:  1.5.0
Artifact:       com.example:telemetry-core:1.5.0
~~~

Không chỉ kiểm tra chuỗi tag; phải xác minh tag trỏ đúng commit được CI checkout. Nếu pipeline cho phép build lại từ một tag đã di chuyển, nguồn tạo artifact có thể không còn xác định được. Nên bảo vệ tag release theo chính sách repository và ghi lại commit SHA trong release record.

### Kiểm tra namespace và quyền

Token hợp lệ không chứng minh quyền phát hành GAV. Cần xác nhận:

- Namespace đã được xác minh trên Central Publisher Portal.
- Tài khoản hoặc tổ chức có quyền publish namespace đó.
- Pipeline sử dụng đúng Portal user token và secret scope.
- Không có module con vô tình dùng groupId nằm ngoài phạm vi đã xác minh.

Nếu bất kỳ điều kiện nào chưa đạt, dừng trước upload. Không dùng một release thật để thử quyền trên namespace chưa được xác nhận.

## 5. Gate 2 — Kiểm tra artifact và bundle trước upload

Sau khi build và ký, hãy kiểm tra chính các file cuối cùng sẽ được gửi. Các kiểm tra nên bao gồm:

### Nội dung artifact

- JAR chính chứa class/resource đúng package và đúng API.
- Nếu mục tiêu là library, không đóng gói nhầm Spring Boot executable JAR chứa class trong BOOT-INF/classes.
- POM đúng GAV, packaging, dependency, license, developers và SCM.
- Parent POM và dependency liên quan có thể resolve từ repository công khai sau khi publish.
- Sources JAR và Javadoc JAR có mặt theo yêu cầu cho loại artifact.
- Classifier đúng; không kèm file test/debug hoặc archive nội bộ ngoài ý muốn.

### Tính toàn vẹn và chữ ký

- Chữ ký detached PGP/GPG tương ứng với đúng nội dung file.
- Fingerprint của public key được đối chiếu với nguồn tin cậy của dự án.
- Checksum được tạo sau bước cuối cùng làm thay đổi file.
- Không có private key, passphrase, Portal token hoặc settings.xml chứa credentials trong bundle.

### Cấu trúc deployment bundle

- Archive dùng định dạng được Portal hỗ trợ.
- Đường dẫn Maven repository layout nằm ở root archive.
- Tên file khớp GAV và classifier.
- Bundle không chứa version cũ, file backup hoặc thư mục build thừa.
- Kích thước archive nằm trong giới hạn upload hiện hành.
- Có thể liệt kê và giải nén thử bằng công cụ cục bộ.

Ví dụ kiểm tra ZIP:

~~~bash
unzip -t central-bundle.zip
unzip -l central-bundle.zip
~~~

Gate này nên chạy trước khi cấp quyền upload cho job phát hành. Nếu thất bại, sửa build hoặc bundle rồi tạo lại chữ ký/checksum; không chỉnh file sau khi ký.

## 6. Gate 3 — Đọc Portal validation result

Sau upload, Central Publisher Portal tạo deployment ID và kiểm tra bundle. Validation có thể phát hiện các lỗi về:

- Repository layout và tên file.
- POM và GAV.
- File artifact bắt buộc.
- Chữ ký và checksum.
- Namespace/quyền publish.
- Metadata và policy của Central.

Các trạng thái chính:

| Trạng thái | Diễn giải | Quyết định |
| --- | --- | --- |
| PENDING | Đã nhận bundle, chờ xử lý | Chờ |
| VALIDATING | Đang kiểm tra | Chờ |
| VALIDATED | Validation đạt | Có thể chuyển sang gate kiểm tra cuối |
| PUBLISHING | Đang công bố | Theo dõi, không upload trùng |
| PUBLISHED | Đã công bố | Chạy kiểm chứng sau publish |
| FAILED | Validation hoặc publish lỗi | Chặn phát hành tiếp, đọc lỗi và xử lý |

**Upload thành công không đồng nghĩa validation thành công. Validation thành công cũng không đồng nghĩa đã publish.**

Khi FAILED, giữ deployment ID, lỗi, bundle checksum và log. Nếu cần Sonatype hỗ trợ điều tra, không drop deployment trước khi được hướng dẫn hoặc trước khi xác định dữ liệu đó không còn cần thiết.

### Xem validation result như một bằng chứng

Approval gate nên lưu:

- Deployment ID và deployment name.
- GAV/PURL được Portal trả về.
- Trạng thái và thời điểm quan sát.
- Validation errors/warnings nếu có.
- Bundle checksum đã upload.
- CI run và commit nguồn.

Không chỉ lưu dòng “upload succeeded” trong log. Người duyệt cần thấy đúng deployment đang chờ publish và nội dung của nó.

## 7. Gate 4 — Kiểm thử consumer trước khi publish

Với deployment đã VALIDATED, nhóm có thể dùng download endpoint của deployment để kiểm tra artifact trước khi công bố:

~~~text
https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>/download/
~~~

Endpoint này có thể được cấu hình làm Maven/Gradle repository tạm cho consumer test. Nó cho phép xác nhận dependency thực tế trước khi người phát hành bấm Publish.

### Những gì consumer test nên xác nhận

1. Resolve đúng GAV và classifier từ deployment đã validation.
2. Compile được khi import class public của thư viện.
3. Dependency bắc cầu được resolve với version/scope mong muốn.
4. API hoạt động trong một ứng dụng consumer độc lập.
5. Sources/Javadoc có thể được IDE hoặc công cụ phù hợp nhận diện khi đó là yêu cầu của release.
6. POM không phụ thuộc vào parent hoặc repository nội bộ không được công bố.
7. Consumer không cần một file local hoặc cache chỉ tồn tại trên máy build của producer.

Ví dụ consumer Maven:

~~~xml
<repositories>
    <repository>
        <id>central-deployment-test</id>
        <url>https://central.sonatype.com/api/v1/publisher/deployment/DEPLOYMENT_ID/download/</url>
    </repository>
</repositories>

<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>telemetry-core</artifactId>
        <version>1.5.0</version>
    </dependency>
</dependencies>
~~~

DEPLOYMENT_ID là placeholder cần được thay bằng deployment ID đã lưu. Nếu repository yêu cầu xác thực, cung cấp Portal user token qua cấu hình riêng của máy/CI; không ghi token vào POM consumer hoặc commit vào Git.

Consumer test không thay thế Portal validation. Nó kiểm tra khả năng sử dụng thực tế mà validation cấu trúc có thể không bao phủ, đặc biệt là dependency graph và API public.

## 8. Gate 5 — Phê duyệt trước khi publish

Đây là **điểm kiểm soát cuối cùng trước khi release được công bố** trong quy trình USER_MANAGED.

Người duyệt nên xác nhận:

- Deployment ID khớp release record.
- Deployment name và toàn bộ GAV/PURL đúng với release dự kiến.
- Portal validation đã đạt.
- Consumer test đạt trên môi trường độc lập.
- Git tag/commit, release notes và version khớp nhau.
- Artifact checksum/signature được lưu và kiểm chứng.
- Không còn lỗi blocker hoặc cảnh báo chưa được đánh giá.
- Thời điểm phát hành phù hợp và người chịu trách nhiệm đã được xác định.

### Mẫu bảng quyết định

| Điều kiện | Pass/Fail | Bằng chứng |
| --- | --- | --- |
| GAV và namespace đúng |  | POM, Portal namespace |
| Source tag và commit đúng |  | Git tag, commit SHA |
| Bundle đúng cấu trúc |  | Bundle listing, checksum |
| Chữ ký/checksum hợp lệ |  | Kết quả verify |
| Portal validation đạt |  | Deployment ID, state |
| Consumer test đạt |  | CI run, test report |
| Release notes đúng |  | Release document |
| Người có thẩm quyền duyệt |  | Approval record |

Chỉ khi tất cả điều kiện bắt buộc đều pass mới chuyển deployment sang publish. Nếu có điều kiện chưa rõ, giữ deployment ở trạng thái chờ và yêu cầu bổ sung bằng chứng.

### Vì sao USER_MANAGED hữu ích?

USER_MANAGED giữ deployment ở VALIDATED sau khi validation thành công để người phát hành quyết định Publish. Cơ chế này tạo khoảng dừng cho consumer test và phê duyệt.

Với Maven plugin, cấu hình autoPublish=false là cách giữ publish thủ công; với Publisher API, publishingType=USER_MANAGED là lựa chọn tương ứng. Khi đã duyệt, người có quyền có thể Publish trong Portal hoặc gọi endpoint publish theo quy trình kiểm soát.

## 9. Khi nào có thể dùng AUTOMATIC?

AUTOMATIC phù hợp khi tổ chức đã tự động hóa đủ các điều kiện bắt buộc và không cần điểm duyệt thủ công sau validation.

Chỉ cân nhắc tự động publish khi:

- Tag release được bảo vệ và chỉ workflow release tin cậy mới chạy.
- GAV/namespace được kiểm tra tự động.
- Build, unit test, integration test và metadata validation đều đạt.
- Bundle được ký và kiểm tra checksum.
- Portal validation là bắt buộc.
- Consumer test trước publish đã chạy tự động nếu quy trình yêu cầu.
- Có cơ chế dừng release khi kiểm tra thất bại.
- Deployment ID, trạng thái và bundle checksum được lưu.
- Quyền sử dụng token bị giới hạn cho job phát hành.

Nếu pipeline chưa có khả năng xác định chính xác deployment nào đang được publish hoặc không lưu được bằng chứng, giữ chế độ USER_MANAGED.

### Bảng chọn chế độ

| Tình huống | Chế độ phù hợp |
| --- | --- |
| Thư viện mới, release đầu tiên | USER_MANAGED |
| Thay đổi public API hoặc dependency lớn | USER_MANAGED |
| Release có tác động tương thích rộng | USER_MANAGED |
| Pipeline đã có đầy đủ kiểm thử, kiểm soát và audit | Có thể cân nhắc AUTOMATIC |
| Cần người quản lý xác nhận thời điểm công bố | USER_MANAGED |
| Chỉ muốn kiểm tra bundle | Upload để validation, chưa publish |

Không nên bật AUTOMATIC chỉ để rút ngắn thời gian pipeline. Tốc độ không bù được việc thiếu kiểm soát trước một hành động công bố không thể đảo ngược theo cách thông thường.

## 10. Gate 6 — Kiểm chứng sau khi trạng thái là PUBLISHED

Sau publish, công việc chưa kết thúc. Cần xác nhận artifact đã được phân phối và consumer có thể sử dụng.

Các kiểm tra:

1. Publisher API trả PUBLISHED hoặc Portal hiển thị trạng thái publish hoàn tất.
2. GAV/PURL khớp với release record.
3. Thử resolve từ Maven Central bằng một consumer sạch, không dựa vào local install của producer.
4. Build consumer bằng Maven và/hoặc Gradle theo phạm vi hỗ trợ.
5. Kiểm tra class public, dependency bắc cầu và classifier.
6. Kiểm tra README/release notes hướng dẫn đúng tọa độ mới.
7. Lưu kết quả smoke test và thời điểm xác nhận.

Có thể có độ trễ đồng bộ/index sau khi Portal báo publish thành công. Nếu consumer chưa resolve ngay, kiểm tra tọa độ, repository URL và thử lại sau một khoảng hợp lý; không lập tức upload lại cùng GAV.

### Mẫu consumer Maven

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>telemetry-core</artifactId>
    <version>1.5.0</version>
</dependency>
~~~

Consumer độc lập có thể chạy:

~~~bash
mvn -U clean verify
~~~

Nếu cần kiểm tra bằng Gradle:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example:telemetry-core:1.5.0")
}
~~~

Sau đó chạy build/test consumer. Kết quả này xác nhận artifact có thể được tiêu thụ qua repository công khai; nó không thay thế các bước xác minh chữ ký hoặc audit nguồn gốc.

## 11. Nếu phát hiện sai sau khi publish

Không sửa trực tiếp file đã công bố dưới cùng GAV. Cách xử lý cần phụ thuộc loại lỗi:

| Lỗi phát hiện | Hành động |
| --- | --- |
| Bug trong implementation | Sửa code, test và phát hành version mới |
| Thiếu class/API hoặc resource | Sửa artifact và phát hành version mới |
| POM sai dependency/scope | Sửa metadata và phát hành version mới |
| License/SCM/description sai | Xác minh thông tin, phát hành version mới với metadata đúng và thông báo thay đổi |
| Chữ ký hoặc checksum không khớp trước publish | Dừng publish, build/ký lại và tạo bundle mới |
| Bundle sai nhưng chưa publish | Không publish deployment đó; sửa và upload deployment mới |
| Consumer chưa resolve do đồng bộ | Kiểm tra status, URL, GAV và chờ phân phối; không tạo version trùng để thử |

### Phát hành bản sửa lỗi

Ví dụ release 1.5.0 có lỗi dependency:

1. Giữ release record của 1.5.0 và ghi nhận vấn đề.
2. Sửa POM hoặc build configuration trong source.
3. Tăng version theo chính sách, ví dụ 1.5.1.
4. Cập nhật tag, changelog và release notes.
5. Chạy lại toàn bộ gate trước upload và trước publish.
6. Phát hành 1.5.1.
7. Thông báo người dùng nên nâng cấp và mô tả ảnh hưởng của 1.5.0.

Nếu lỗi nghiêm trọng, phát hành hướng dẫn giảm thiểu hoặc migration. Không giả định rằng người dùng sẽ tự biết cần bỏ version lỗi.

## 12. Lưu bằng chứng và release record

Mỗi release cần một record liên kết source, bundle, deployment và kết quả tiêu thụ. Ví dụ:

~~~json
{
  "service": "DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL",
  "gav": [
    "com.example:telemetry-core:1.5.0"
  ],
  "gitTag": "v1.5.0",
  "gitCommit": "<commit-sha>",
  "ciRun": "<ci-run-id-or-url>",
  "bundleName": "central-bundle.zip",
  "bundleSha256": "<sha256>",
  "deploymentName": "telemetry-core-1.5.0",
  "deploymentId": "<deployment-uuid>",
  "publishingType": "USER_MANAGED",
  "validationState": "VALIDATED",
  "approval": {
    "decision": "APPROVED",
    "approvedAt": "<utc-timestamp>",
    "approver": "<approved-identity>"
  },
  "publishState": "PUBLISHED",
  "consumerTest": {
    "result": "PASS",
    "ciRun": "<consumer-test-run>"
  }
}
~~~

Đây là cấu trúc minh họa. Thay placeholder bằng dữ liệu thực tế và tuân theo chính sách lưu trữ/audit của tổ chức.

Không ghi Portal username/password, Bearer token, private key hoặc passphrase vào release record. Deployment ID không phải credential nhưng cần được lưu đủ lâu để đối chiếu; lịch sử deployment trong Portal có thể được dọn theo chính sách retention của Sonatype.

## 13. Ví dụ thiết kế pipeline có approval gate

Một pipeline USER_MANAGED có thể được chia thành các job:

~~~yaml
stages:
  - prepare
  - build
  - package
  - upload
  - validate
  - consumer-test
  - approve
  - publish
  - verify

prepare:
  script:
    - verify_release_tag_and_gav

build:
  script:
    - mvn clean verify

package:
  script:
    - create_sources_javadoc_and_signatures
    - create_deployment_bundle
    - verify_bundle_and_checksum

upload:
  script:
    - upload_bundle_to_central
    - save_deployment_id

validate:
  script:
    - poll_deployment_until_validated_or_failed

consumer-test:
  script:
    - resolve_from_validated_deployment
    - run_consumer_tests

approve:
  when: manual
  script:
    - verify_release_record_and_approval

publish:
  script:
    - publish_approved_deployment
    - poll_until_published

verify:
  script:
    - resolve_from_maven_central
    - run_public_consumer_smoke_test
    - archive_release_record
~~~

Đây là pseudocode YAML mô tả các giai đoạn, không phải file pipeline chạy trực tiếp trên một CI vendor cụ thể. Các script cần được triển khai bằng công cụ của tổ chức. Điểm quan trọng là job publish chỉ được chạy sau approve, và phải dùng deployment ID đã lưu ở job upload.

### Các nguyên tắc điều phối

- Không tạo deployment ID mới ở job publish.
- Không publish nếu state chưa VALIDATED.
- Không publish nếu consumer test fail.
- Không cho pull request không tin cậy truy cập Portal token.
- Không retry upload mù khi request trước timeout.
- Không đánh dấu release hoàn tất trước PUBLISHED và consumer smoke test.

## 14. Bài tập tự kiểm tra

**Câu 1.** Vì sao cần điểm kiểm soát trước khi publish lên Maven Central?

*Đáp án:* Vì release công khai gắn với GAV cần được xem là bất biến; không thể thay nội dung cùng GAV như một file trong kho nội bộ.

**Câu 2.** VALIDATED có nghĩa artifact đã được publish chưa?

*Đáp án:* Chưa. Nó cho biết bundle đã qua validation. Với USER_MANAGED, deployment còn chờ Publish.

**Câu 3.** Vì sao cần consumer test trên deployment đã validation?

*Đáp án:* Để kiểm tra khả năng resolve GAV, API public và dependency graph trước khi công bố release.

**Câu 4.** Khi nào có thể cân nhắc AUTOMATIC?

*Đáp án:* Khi toàn bộ gate, kiểm thử, phân quyền, audit và điều kiện dừng đã được tự động hóa và tổ chức cho phép publish không cần duyệt thủ công.

**Câu 5.** Một JAR 1.5.0 đã publish nhưng thiếu class public. Có thể upload lại cùng GAV không?

*Đáp án:* Không. Sửa lỗi và phát hành version mới, ví dụ 1.5.1, đồng thời thông báo người dùng.

**Câu 6.** CI timeout sau upload nhưng trước khi lưu deployment ID. Có nên upload lại ngay?

*Đáp án:* Không. Kiểm tra Portal và request context trước để tránh tạo deployment trùng lặp.

**Câu 7.** Sau khi Portal báo PUBLISHED, có cần kiểm tra consumer không?

*Đáp án:* Có. Cần xác nhận consumer sạch có thể resolve và sử dụng artifact từ Maven Central.

## 15. Tài liệu tham khảo chính thức

- Sonatype Central — Publishing Requirements: https://central.sonatype.org/publish/requirements/
- Sonatype Central — Central Publisher Portal Guide: https://central.sonatype.org/publish/publish-portal-guide/
- Sonatype Central — Publishing by Using the Maven Plugin: https://central.sonatype.org/publish/publish-portal-maven/
- Sonatype Central — Publishing by Using the Portal Publisher API: https://central.sonatype.org/publish/publish-portal-api/
- Sonatype Central — Uploading a Deployment Bundle: https://central.sonatype.org/publish/publish-portal-upload/
- Apache Maven — Maven Repository Layout: https://maven.apache.org/repositories/layout.html

**Điều cần ghi nhớ:** Gate cuối trước Publish phải xác nhận đúng GAV, source commit, bundle checksum, Portal validation, consumer test và approval. Dùng USER_MANAGED khi cần người duyệt; chỉ chọn AUTOMATIC khi các kiểm soát đã được tự động hóa đáng tin cậy. Sau khi PUBLISHED, kiểm tra consumer và lưu release record. Nếu phát hiện lỗi sau phát hành, sửa bằng version mới thay vì cố ghi đè artifact cùng GAV.
