# Thiết kế phục hồi pipeline khi tiến trình CI dừng giữa chừng

## 1. CI dừng không có nghĩa release đã thất bại

Một release Maven Central đi qua nhiều hệ thống: CI runner, build tool, nơi lưu artifact, Central Publisher Portal và Maven Central. Nếu runner timeout, job bị hủy, máy ảo mất kết nối hoặc workflow dừng, tiến trình có thể đã hoàn thành một phần ở hệ thống bên ngoài.

Ví dụ: CI gửi deployment bundle, Central nhận upload và tạo deployment ID, nhưng runner mất kết nối trước khi ghi ID vào log. Nếu chạy lại toàn bộ job, pipeline có thể upload cùng bundle lần thứ hai. Kết quả là có nhiều deployment cho cùng một release, gây khó kiểm soát và tạo request không cần thiết.

Thiết kế phục hồi cần trả lời:

1. Pipeline đã hoàn thành checkpoint nào?
2. Bundle nào đã được build, ký và upload?
3. Central đã nhận deployment chưa, deployment ID là gì?
4. Deployment đang PENDING, VALIDATING, VALIDATED, PUBLISHING, PUBLISHED hay FAILED?
5. Khi chạy lại, bước nào được tiếp tục và bước nào không được thực hiện lại?

**Nguyên tắc chính:** build và ký một lần cho một release candidate, lưu bundle cùng thông tin kiểm chứng ở nơi bền vững, ghi nhận deployment ID ngay sau upload, rồi phục hồi bằng cách đọc trạng thái Central trước khi quyết định hành động tiếp theo.

~~~mermaid
flowchart TD
    A["Commit/tag release"] --> B["Build, test, sign"]
    B --> C["Tạo bundle + SHA-256"]
    C --> D["Lưu bundle và release manifest"]
    D --> E["Upload một lần"]
    E --> F["Lưu deployment ID"]
    F --> G["Đọc trạng thái Central"]
    G --> H{"deploymentState"}
    H -->|PENDING / VALIDATING| I["Chờ và poll"]
    I --> G
    H -->|VALIDATED| J{"USER_MANAGED?"}
    J -->|Có| K["Approval rồi Publish"]
    J -->|Không| L["Theo dõi publish tự động"]
    K --> M["PUBLISHING"]
    L --> M
    M --> G
    H -->|PUBLISHED| N["Kiểm chứng repository và ghi release record"]
    H -->|FAILED| O["Lưu errors, điều tra và tạo deployment sửa"]
~~~

## 2. Phân biệt trạng thái CI và trạng thái deployment

Trạng thái job CI chỉ cho biết tiến trình trong runner. Trạng thái deployment do Central Publisher Portal quản lý và có thể tiếp tục thay đổi sau khi runner đã dừng.

| Tình huống | Trạng thái CI | Trạng thái Central có thể có | Cách hiểu |
| --- | --- | --- | --- |
| Runner dừng trước khi build xong | Failed/cancelled | Chưa có deployment | Có thể chạy lại build từ cùng commit |
| Build và bundle hoàn tất, chưa upload | Failed/cancelled | Chưa có deployment | Khôi phục bundle đã lưu rồi tiếp tục upload |
| Upload thành công, runner mất kết nối | Failed/unknown | PENDING hoặc VALIDATING | Central vẫn có thể đang xử lý deployment |
| Validation xong, job bị timeout | Failed/timeout | VALIDATED | Bundle đã qua validation; tiếp tục theo publishingType |
| Publish được gửi, runner bị hủy | Failed/cancelled | PUBLISHING hoặc PUBLISHED | Truy vấn trạng thái trước khi gửi lại lệnh |
| Job báo thành công | Success | Có thể PUBLISHED hoặc chỉ VALIDATED | Phải xem cấu hình waitUntil và trạng thái thực tế |

Không dùng BUILD SUCCESS làm bằng chứng duy nhất rằng artifact đã public. Central Publishing Maven Plugin mặc định chờ đến trạng thái validated; ở cấu hình mặc định, build có thể kết thúc thành công trong khi deployment còn chờ người dùng Publish. Muốn plugin đợi đến khi public, cần bật autoPublish=true cùng waitUntil=published.

## 3. Xây dựng checkpoint cho release pipeline

Một pipeline có khả năng phục hồi nên tách công việc thành các checkpoint có đầu vào, đầu ra và bằng chứng hoàn tất rõ ràng.

| Checkpoint | Công việc | Bằng chứng cần lưu | Khi chạy lại |
| --- | --- | --- | --- |
| C1 — Source locked | Xác định tag, commit SHA, version và danh sách GAV | Release manifest | Không đổi commit/version giữa các lần resume |
| C2 — Build verified | Compile, test, tạo JAR/POM/sources/Javadoc | Test reports, toolchain, build log | Chỉ build lại nếu chưa có bundle hợp lệ |
| C3 — Bundle ready | Ký artifact, tạo checksum, đóng ZIP | Bundle, SHA-256, file manifest | Dùng lại đúng bundle đã lưu |
| C4 — Uploaded | Gửi bundle đến Central | Deployment ID, deployment name, publishingType | Không upload lại nếu đã có ID |
| C5 — Validated | Central hoàn tất validation | Status response, errors nếu có | Poll status; không build/upload lại |
| C6 — Published | Central hoàn tất publish | Status PUBLISHED, PURL/GAV, timestamp | Chỉ làm bước hậu kiểm |
| C7 — Verified | Tải POM/JAR và chạy consumer smoke test | Consumer test log, release record | Chạy lại hậu kiểm mà không publish lần nữa |

Mỗi checkpoint cần được ghi lại sau khi đầu ra đã được tạo và xác minh. Khi job bị dừng, pipeline đọc checkpoint cuối cùng và chỉ tiếp tục từ đó.

## 4. Lưu bundle và trạng thái ở nơi bền vững

### 4.1. Các tệp cần lưu

Một release candidate nên có cấu trúc lưu trữ tương tự:

~~~text
release-record/
├── central-bundle.zip
├── central-bundle.zip.sha256
├── release-manifest.json
├── deployment-state.json
├── build-info.txt
├── test-reports/
└── logs/
    ├── build.log
    ├── upload.log
    └── status-history.jsonl
~~~

Vai trò từng tệp:

- **central-bundle.zip:** đúng bundle đã được build và ký.
- **central-bundle.zip.sha256:** digest để xác nhận bundle không bị thay đổi khi chuyển giữa các job.
- **release-manifest.json:** commit, tag, GAV, toolchain và danh sách artifact.
- **deployment-state.json:** deployment ID, publishingType, trạng thái cuối đã quan sát và thời điểm cập nhật.
- **build-info.txt:** phiên bản JDK, Maven, plugin và runner.
- **test-reports/:** bằng chứng kiểm thử trước publish.
- **logs/:** log build/upload và lịch sử truy vấn trạng thái.

Không lưu Portal token, mật khẩu, GPG private key hoặc passphrase trong manifest, bundle artifact hay log. Secret phải được lấy lại từ secret store khi resume.

### 4.2. Ví dụ release manifest

~~~json
{
  "schemaVersion": 1,
  "releaseTag": "v1.2.0",
  "commit": "0123456789abcdef0123456789abcdef01234567",
  "gav": ["com.example.libs:slugify-core:1.2.0"],
  "toolchain": {
    "java": "17",
    "maven": "3.9.x",
    "centralPublishingPlugin": "0.12.0"
  },
  "bundle": {
    "file": "central-bundle.zip",
    "sha256": "replace-with-real-digest"
  },
  "deployment": {
    "name": "slugify-core-1.2.0-01234567",
    "id": null,
    "publishingType": "USER_MANAGED",
    "state": "BUNDLE_READY"
  }
}
~~~

Các giá trị trong ví dụ là dữ liệu minh họa. Pipeline phải ghi digest, commit, GAV và deployment ID thật. deployment.id ban đầu có thể là null; sau khi upload trả về ID, ghi và lưu manifest ngay.

### 4.3. Chọn nơi lưu trữ

Trong GitHub Actions, workflow artifacts cho phép lưu file do job tạo ra và tải lại ở job khác. Chúng phù hợp để chuyển bundle giữa các job và hỗ trợ chạy lại job trong cùng workflow.

GitHub mặc định giữ build logs và artifacts trong 90 ngày; thời hạn có thể được cấu hình. Xóa workflow run cũng xóa artifacts gắn với run đó. Vì vậy:

- Dùng workflow artifact cho luồng CI ngắn hạn.
- Dùng object storage hoặc kho release nội bộ có retention dài hơn cho bundle và release record cần lưu phục vụ audit.
- Ghi lại run ID, artifact name, digest và thời điểm hết hạn.
- Không chỉ dựa vào cache dependency để lưu bundle release; cache có mục tiêu tái sử dụng file, còn artifact có mục tiêu lưu đầu ra của job.

Đối với release quan trọng, bundle đã ký và manifest nên được lưu ở vị trí bất biến hoặc có versioning, giới hạn quyền ghi và có chính sách retention rõ ràng.

## 5. Tạo bundle mà chưa upload

Central Publishing Maven Plugin có tùy chọn skipUpload=true. Plugin vẫn stage artifact và tạo bundle, sau đó dừng trước khi upload. Đây là checkpoint phù hợp để CI lưu ZIP trước khi gọi Portal API.

Ví dụ cấu hình plugin trong profile dùng để chuẩn bị bundle:

~~~xml
<profile>
  <id>release-bundle-only</id>
  <build>
    <plugins>
      <plugin>
        <groupId>org.sonatype.central</groupId>
        <artifactId>central-publishing-maven-plugin</artifactId>
        <version>0.12.0</version>
        <extensions>true</extensions>
        <configuration>
          <publishingServerId>central</publishingServerId>
          <checksums>all</checksums>
          <skipUpload>true</skipUpload>
        </configuration>
      </plugin>
    </plugins>
  </build>
</profile>
~~~

Chạy profile:

~~~bash
mvn --batch-mode --no-transfer-progress \
  -Prelease-bundle-only \
  clean deploy
~~~

Bundle mặc định được tạo ở:

~~~text
target/central-publishing/central-bundle.zip
~~~

Sau khi tạo:

~~~bash
sha256sum target/central-publishing/central-bundle.zip \
  > target/central-publishing/central-bundle.zip.sha256
~~~

Kiểm tra bundle, checksum và các file chữ ký trước khi upload. Lưu cả ZIP lẫn SHA-256 dưới dạng workflow artifact hoặc release storage.

Lưu ý:

- skipUpload tạo bundle nhưng không gửi đến Central.
- skipPublishing loại artifact của module khỏi bundle; nó không phải tùy chọn tạo bundle rồi bỏ qua upload.
- Không bật skipUpload trong job publish thật nếu job đó kỳ vọng plugin tự upload.
- Khi dùng API ở bước sau, cần upload đúng bundle đã lưu; không build lại hoặc ký lại trong job resume.

## 6. Upload một lần và lưu deployment ID

### 6.1. Gọi Publisher API

Portal Publisher API nhận bundle qua POST /api/v1/publisher/upload. Request dùng multipart/form-data với trường bundle. Khi thành công, API trả HTTP 201 và nội dung response là deployment ID.

Portal user token được tạo từ Central Portal. Giá trị header Authorization: Bearer ... là Base64 của username:password của user token. Lấy giá trị này từ secret store; không ghi nó vào file hoặc log.

Ví dụ Bash:

~~~bash
set -euo pipefail
set +x

BUNDLE="target/central-publishing/central-bundle.zip"
DEPLOYMENT_NAME="slugify-core-1.2.0-01234567"

test -s "$BUNDLE"
sha256sum --check "$BUNDLE.sha256"

DEPLOYMENT_ID="$(
  curl --fail-with-body --silent --show-error \
    --request POST \
    --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
    --form "bundle=@$BUNDLE" \
    "https://central.sonatype.com/api/v1/publisher/upload?name=$DEPLOYMENT_NAME&publishingType=USER_MANAGED"
)"

test -n "$DEPLOYMENT_ID"
printf '%s\n' "$DEPLOYMENT_ID" > deployment-id.txt
~~~

CENTRAL_AUTH_B64 phải được cấp từ secret store. Không bật curl -v hoặc shell tracing khi xử lý credential.

### 6.2. Ghi trạng thái ngay sau upload

Sau khi nhận ID, ghi các trường:

~~~json
{
  "deployment": {
    "name": "slugify-core-1.2.0-01234567",
    "id": "28570f16-da32-4c14-bd2e-c1acc0782365",
    "publishingType": "USER_MANAGED",
    "state": "UPLOADED"
  }
}
~~~

Đây là ví dụ ID minh họa. Pipeline cần cập nhật file trạng thái, lưu lại vào artifact/storage và ghi ID vào workflow output để các job tiếp theo dùng.

Có một cửa sổ lỗi rất nhỏ: Central có thể nhận upload và trả ID, nhưng runner dừng trước khi ghi ID vào storage. Nếu điều này xảy ra, trạng thái upload là **không xác định**. Đừng tự động gửi lại POST upload. Hãy tìm deployment theo tên và thời điểm trong Portal UI, xác định ID đã được tạo, rồi tiếp tục từ ID đó. Nếu không xác định được, chờ kiểm tra dịch vụ hoặc liên hệ Central Support trước khi quyết định upload lại.

Tên deployment nên có GAV/version cùng một phần nhận diện commit hoặc release run để dễ tra cứu. Không dùng tên chung như Release cho mọi lần chạy.

## 7. Khôi phục bằng deployment ID

### 7.1. Truy vấn trạng thái

Sau khi có deployment ID, gọi endpoint status bằng phương thức POST:

~~~bash
curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
~~~

Response có trường deploymentState, và khi thất bại có thể có thêm errors.

| Trạng thái | Ý nghĩa | Cách resume |
| --- | --- | --- |
| PENDING | Đã upload, đang chờ validation | Chờ và poll lại |
| VALIDATING | Validation service đang xử lý | Chờ và poll lại |
| VALIDATED | Validation đạt | USER_MANAGED: review/approval rồi Publish; AUTOMATIC: tiếp tục theo dõi |
| PUBLISHING | Đang đồng bộ lên Maven Central | Chờ và poll lại; không gửi publish lần nữa |
| PUBLISHED | Đã publish | Bỏ qua upload/publish, chạy hậu kiểm |
| FAILED | Deployment gặp lỗi; có errors | Lưu lỗi, điều tra; tạo bundle/deployment sửa theo quy trình |

### 7.2. Hàm truy vấn trạng thái

Ví dụ Bash với jq:

~~~bash
STATUS_JSON="$(
  curl --fail-with-body --silent --show-error \
    --request POST \
    --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
    "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
)"

STATE="$(printf '%s' "$STATUS_JSON" | jq -r '.deploymentState')"
printf 'Deployment %s is %s\n' "$DEPLOYMENT_ID" "$STATE"
printf '%s\n' "$STATUS_JSON" >> status-history.jsonl
~~~

Lưu response cùng timestamp trong release record. Không chỉ lưu trạng thái cuối; lịch sử giúp phân biệt deployment đang chờ, đã publish hay thất bại.

### 7.3. Chờ với backoff có giới hạn

Không gọi status API trong vòng lặp quá dày. Dùng khoảng chờ có giới hạn thời gian tổng:

~~~bash
attempt=0
max_attempts=30
PUBLISHING_TYPE="USER_MANAGED"

while [ "$attempt" -lt "$max_attempts" ]; do
  STATUS_JSON="$(
    curl --fail-with-body --silent --show-error \
      --request POST \
      --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
      "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
  )"

  STATE="$(printf '%s' "$STATUS_JSON" | jq -r '.deploymentState')"
  printf '%s\n' "$STATUS_JSON" >> status-history.jsonl

  case "$STATE" in
    PUBLISHED|FAILED)
      break
      ;;
    VALIDATED)
      if [ "$PUBLISHING_TYPE" = "USER_MANAGED" ]; then
        break
      fi
      ;;
    PENDING|VALIDATING|PUBLISHING)
      ;;
    *)
      echo "Unknown deployment state: $STATE" >&2
      exit 2
      ;;
  esac

  sleep 10
  attempt=$((attempt + 1))
done

if [ "$attempt" -ge "$max_attempts" ]; then
  echo "Polling window ended; preserve deployment ID and resume later."
  exit 10
fi
~~~

Đây là ví dụ đơn giản với khoảng chờ cố định để dễ đọc. Trong thực tế, đặt PUBLISHING_TYPE theo manifest. Với USER_MANAGED, dừng tại VALIDATED để chờ approval; với AUTOMATIC, tiếp tục poll vì Portal có thể chuyển từ VALIDATED sang PUBLISHING. Pipeline production có thể dùng exponential backoff, jitter và giới hạn tổng thời gian. Khi hết thời gian poll, giữ deployment ID và trạng thái đã quan sát; lần chạy sau tiếp tục truy vấn cùng ID.

Không diễn giải timeout của job polling thành deployment FAILED. Runner có thể dừng trong khi Central vẫn đang xử lý.

## 8. Chỉ Publish khi trạng thái cho phép

### 8.1. USER_MANAGED

Với USER_MANAGED (mặc định), khi deployment đạt VALIDATED, cần có quyết định phát hành. Có thể Publish qua Portal UI hoặc gọi:

~~~bash
curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$DEPLOYMENT_ID"
~~~

API có thể trả HTTP 204 No Content khi yêu cầu được chấp nhận. Điều đó chưa phải bằng chứng publish hoàn tất; tiếp tục truy vấn status đến PUBLISHED.

Nếu runner dừng ngay sau request Publish, không gửi lại ngay. Truy vấn status trước:

- PUBLISHING: chờ tiếp.
- PUBLISHED: hoàn tất, chuyển sang hậu kiểm.
- VALIDATED: request Publish có thể chưa được tiếp nhận; sau khi xác nhận đúng ID và phê duyệt, mới gửi lại.
- FAILED: đọc errors và dừng để điều tra.

### 8.2. AUTOMATIC

Với AUTOMATIC, Portal tự tiếp tục publish sau khi validation đạt. Pipeline chỉ cần theo dõi deployment đến PUBLISHED hoặc FAILED. Không gọi endpoint publish thủ công cho deployment automatic.

### 8.3. Ghi nhận approval

Nếu tổ chức yêu cầu người phê duyệt, đặt approval gate trước thao tác Publish. Người duyệt cần thấy ít nhất:

- Release tag và commit SHA.
- GAV/PURL trong deployment.
- Bundle SHA-256.
- Validation result.
- Kết quả consumer smoke test nếu có.
- Deployment ID và publishingType.

Nếu job dừng sau approval nhưng trước Publish, lần chạy tiếp theo cần kiểm tra deployment vẫn VALIDATED và approval vẫn hợp lệ theo chính sách tổ chức. Không mặc định approval cũ áp dụng cho một bundle hoặc commit khác.

## 9. Ví dụ GitHub Actions: lưu bundle và hỗ trợ resume

Ví dụ dưới đây minh họa hai giai đoạn: build tạo bundle rồi lưu thành workflow artifact; job publish tải lại đúng bundle, xác minh digest và gửi lên Portal.

~~~yaml
name: Maven Central Release

on:
  push:
    tags:
      - "v*"
  workflow_dispatch:

concurrency:
  group: central-release-${{ github.repository }}
  cancel-in-progress: false

permissions:
  contents: read
  actions: read

jobs:
  prepare:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"
          cache: maven

      - name: Build and create bundle
        run: |
          mvn --batch-mode --no-transfer-progress \
            -Prelease-bundle-only clean deploy

      - name: Create digest and manifest
        run: |
          cd target/central-publishing
          sha256sum central-bundle.zip > central-bundle.zip.sha256
          printf '%s\n' "$GITHUB_SHA" > commit.txt
          printf '%s\n' "$GITHUB_REF_NAME" > release-tag.txt

      - name: Save release bundle
        uses: actions/upload-artifact@v4
        with:
          name: central-release-${{ github.run_id }}
          path: |
            target/central-publishing/central-bundle.zip
            target/central-publishing/central-bundle.zip.sha256
            target/central-publishing/commit.txt
            target/central-publishing/release-tag.txt
          retention-days: 90

  publish:
    needs: prepare
    runs-on: ubuntu-latest
    environment: maven-central-release
    steps:
      - uses: actions/download-artifact@v4
        with:
          name: central-release-${{ github.run_id }}
          path: release-bundle

      - name: Verify saved bundle
        working-directory: release-bundle
        run: sha256sum --check central-bundle.zip.sha256

      - name: Upload to Central once
        id: upload
        env:
          CENTRAL_AUTH_B64: ${{ secrets.CENTRAL_AUTH_B64 }}
        run: |
          set -euo pipefail
          set +x
          DEPLOYMENT_NAME="release-$GITHUB_REF_NAME-$GITHUB_SHA"
          DEPLOYMENT_ID="$(
            curl --fail-with-body --silent --show-error \
              --request POST \
              --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
              --form "bundle=@release-bundle/central-bundle.zip" \
              "https://central.sonatype.com/api/v1/publisher/upload?name=$DEPLOYMENT_NAME&publishingType=USER_MANAGED"
          )"
          test -n "$DEPLOYMENT_ID"
          printf '%s\n' "$DEPLOYMENT_ID" > deployment-id.txt
          printf 'deployment_id=%s\n' "$DEPLOYMENT_ID" >> "$GITHUB_OUTPUT"

      - name: Persist deployment checkpoint
        uses: actions/upload-artifact@v4
        with:
          name: central-state-${{ github.run_id }}
          path: deployment-id.txt
          retention-days: 90
~~~

Đây là skeleton minh họa, chưa phải workflow production hoàn chỉnh. Bước Persist deployment checkpoint cho thấy cách lưu ID thành workflow artifact; production nên ghi thêm manifest trạng thái, publishingType, bundle digest và log vào storage bền vững, rồi thêm job poll/publish/hậu kiểm. Secret CENTRAL_AUTH_B64 phải được tạo từ Portal user token và lưu trong GitHub Actions Secrets hoặc Environment Secrets. Khi resume, ưu tiên chạy lại job publish thất bại hoặc workflow resume riêng; không chạy lại job prepare một cách mù quáng sau khi deployment đã được tạo.

### 9.1. Resume từ workflow run cũ

Nếu job publish bị dừng nhưng job prepare đã hoàn tất:

1. Mở đúng workflow run.
2. Xác định artifact theo run ID.
3. Tải bundle và digest từ cùng run.
4. Xác minh SHA-256.
5. Đọc deployment ID từ release record nếu upload đã xảy ra.
6. Truy vấn Central status và tiếp tục từ trạng thái hiện tại.

GitHub Actions cho phép chạy lại toàn bộ workflow hoặc chỉ các job thất bại trong khoảng thời gian hỗ trợ của run. Artifact cũng có thời hạn lưu trữ; nếu run đã cũ hoặc artifact hết hạn, khôi phục bundle từ kho release storage thay vì build tùy tiện từ nhánh hiện tại.

### 9.2. Workflow dispatch riêng cho resume

Với hệ thống release lớn, có thể tạo workflow riêng nhận deployment ID:

~~~yaml
name: Resume Maven Central Release

on:
  workflow_dispatch:
    inputs:
      deployment_id:
        description: Existing Central deployment ID
        required: true
        type: string

permissions:
  contents: read

concurrency:
  group: central-release-resume
  cancel-in-progress: false

jobs:
  resume:
    runs-on: ubuntu-latest
    environment: maven-central-release
    steps:
      - name: Inspect deployment
        env:
          CENTRAL_AUTH_B64: ${{ secrets.CENTRAL_AUTH_B64 }}
          DEPLOYMENT_ID: ${{ inputs.deployment_id }}
        run: |
          curl --fail-with-body --silent --show-error \
            --request POST \
            --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
            "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
~~~

Workflow này chỉ minh họa bước kiểm tra trạng thái. Bước tiếp theo phải rẽ nhánh theo deploymentState và publishingType: poll nếu đang xử lý, Publish sau approval nếu VALIDATED và USER_MANAGED, hoặc chạy hậu kiểm nếu PUBLISHED. Không thực hiện upload trong workflow resume trừ khi đã xác minh chắc chắn deployment trước chưa được tạo.

## 10. Dùng Central Publishing Maven Plugin trong pipeline

Nếu không cần tự quản lý API call, có thể để Central Publishing Maven Plugin xử lý upload và chờ trạng thái.

Ví dụ cấu hình tự động publish:

~~~xml
<plugin>
  <groupId>org.sonatype.central</groupId>
  <artifactId>central-publishing-maven-plugin</artifactId>
  <version>0.12.0</version>
  <extensions>true</extensions>
  <configuration>
    <publishingServerId>central</publishingServerId>
    <checksums>all</checksums>
    <autoPublish>true</autoPublish>
    <waitUntil>published</waitUntil>
    <waitPollingInterval>10</waitPollingInterval>
    <waitMaxTime>3600</waitMaxTime>
  </configuration>
</plugin>
~~~

- autoPublish=true: tự publish sau khi validation đạt.
- waitUntil=published: giữ Maven process chờ đến khi deployment được công bố.
- waitPollingInterval: khoảng cách giữa các lần plugin kiểm tra.
- waitMaxTime: giới hạn thời gian chờ.

Nếu runner bị dừng trong lúc plugin đang chờ, Central có thể vẫn đang xử lý. Tìm deployment ID trong log đã lưu hoặc Portal Deployments, sau đó dùng Publisher API để kiểm tra trạng thái. Không khởi chạy lại mvn deploy ngay khi chưa biết trạng thái lần upload trước.

Với release cần phê duyệt thủ công, giữ autoPublish=false và chờ validated; sau đó dùng job có approval gate để Publish. Khi Maven build báo thành công ở chế độ này, release vẫn có thể đang ở VALIDATED.

## 11. Quy tắc retry và idempotency

Không phải mọi bước trong pipeline đều an toàn để retry như nhau.

| Thao tác | Có thể retry? | Cách làm |
| --- | --- | --- |
| Download bundle từ artifact storage | Có | Tải lại cùng artifact và xác minh digest |
| Kiểm tra SHA-256 | Có | Chạy lại bất kỳ lúc nào |
| Truy vấn deployment status | Có | Retry có backoff, lưu timestamp và response |
| Build/test trước upload | Có điều kiện | Dùng cùng commit, toolchain và cấu hình đã pin |
| Tạo bundle mới sau khi đã ký | Không dùng để resume deployment cũ | Chỉ tạo candidate mới nếu cần sửa; tạo digest và chữ ký mới |
| POST upload | Không retry mù | Xác định request trước đã tạo deployment hay chưa |
| POST publish | Kiểm tra status trước | Nếu PUBLISHING/PUBLISHED thì không gửi lại |
| Consumer smoke test | Có | Chạy lại mà không upload/publish lần nữa |

Publisher API được tài liệu hóa bằng endpoint upload và deployment ID; không nên tự giả định POST upload có idempotency key. Vì vậy, request upload bị timeout trước khi nhận response là trường hợp cần điều tra, không phải tín hiệu để tự động gửi lại ngay.

Sonatype đã nêu việc retry quá dồn dập có thể tạo lượng request lớn và kích hoạt abuse detection. Đặt giới hạn số lần retry, khoảng chờ và log rõ deployment ID để tránh biến lỗi mạng tạm thời thành vòng upload lặp.

## 12. Xử lý các tình huống gián đoạn thường gặp

| Tình huống | Dấu hiệu | Cách phục hồi |
| --- | --- | --- |
| Runner chết khi compile/test | Không có bundle hợp lệ | Chạy lại từ cùng commit/tag |
| Runner chết sau khi ký, trước khi lưu bundle | Có file target cục bộ nhưng chưa có artifact bền vững | Kiểm tra đầy đủ file; nếu runner mất thì build lại từ cùng commit và pin toolchain |
| Bundle đã lưu, chưa upload | Có ZIP và SHA-256, chưa có deployment ID | Khôi phục ZIP, xác minh digest, upload một lần |
| Upload timeout, không có ID | Không biết Central đã nhận request chưa | Tra cứu Deployments theo tên/thời gian; không gửi POST mới cho tới khi xác định |
| Có ID, job dừng ở PENDING | Status trả PENDING | Poll lại cùng ID |
| Có ID, job dừng ở VALIDATING | Central đang kiểm tra | Chờ và poll; không upload lại |
| VALIDATED nhưng job dừng | USER_MANAGED đang chờ publish | Review, approval rồi Publish bằng ID hiện có |
| PUBLISHING nhưng runner chết | Request publish đã được nhận | Poll đến PUBLISHED hoặc FAILED; không gửi publish lần nữa |
| PUBLISHED nhưng bước hậu kiểm chưa chạy | Central đã công bố artifact | Chạy lại consumer verification, ghi release record |
| FAILED | Có errors | Giữ bằng chứng, điều tra và tạo deployment sửa |
| Token hết hạn hoặc bị thu hồi | API trả lỗi xác thực | Cấp token hợp lệ; giữ deployment ID và truy vấn lại |
| Artifact CI đã hết hạn | Không còn tải được bundle từ workflow run | Khôi phục từ release storage; chỉ rebuild khi có thể xác minh commit/toolchain |
| Có nhiều workflow cùng release | Hai run cùng upload GAV/version | Serialize release job bằng concurrency group |

### 12.1. Upload timeout và trạng thái không xác định

Đây là tình huống nguy hiểm nhất vì client không biết server đã nhận request hay chưa.

Trình tự xử lý:

1. Ghi lại deployment name, GAV, commit SHA, thời điểm và log request không chứa secret.
2. Kiểm tra trang Deployments của Central Publisher Portal.
3. Tìm deployment có tên/thời gian tương ứng.
4. Nếu tìm thấy, lấy deployment ID và truy vấn status.
5. Nếu không thấy, chờ một khoảng hợp lý và kiểm tra lại trước khi kết luận request chưa được tạo.
6. Nếu vẫn không xác định được, dùng kênh hỗ trợ Sonatype để làm rõ trước khi upload lại.

Không gửi lại POST upload chỉ vì runner không nhận được response. Timeout phía client không chứng minh server chưa tạo deployment.

### 12.2. FAILED và bảo toàn bằng chứng

Khi deployment FAILED:

- Lưu toàn bộ JSON response, đặc biệt trường errors.
- Giữ bundle gốc, SHA-256, manifest, log build và log upload.
- Không Drop deployment nếu đang cần Sonatype hỗ trợ điều tra; deployment files có thể hữu ích cho support.
- Sửa lỗi trong source/build configuration.
- Tạo bundle mới, ký lại file đã thay đổi, tạo checksum mới và upload thành deployment mới.

Nếu component đã PUBLISHED, version đã phát hành là bất biến. Không dùng cùng version để thay bytes; phát hành version mới và hướng dẫn consumer nâng cấp.

## 13. Kiểm soát concurrency và hủy workflow

Hai workflow cùng phát hành một namespace hoặc GAV có thể tạo race condition: một job đang upload trong khi job khác cũng upload, hoặc job mới hủy job cũ giữa lúc Central đã nhận request.

Với GitHub Actions, dùng concurrency group để giới hạn các release job chạy đồng thời:

~~~yaml
concurrency:
  group: central-release-${{ github.repository }}
  cancel-in-progress: false
~~~

cancel-in-progress=false tránh hủy một release job đang chạy chỉ vì có run mới trong cùng group. Nếu cần xếp hàng nhiều run đang chờ, kiểm tra cấu hình queue của GitHub Actions; mặc định chỉ giữ một run pending trong group và run pending cũ có thể bị thay thế khi có run mới.

Các nguyên tắc vận hành:

- Không dùng cancel-in-progress=true cho job đang upload/publish release.
- Dùng group theo repository hoặc namespace nếu các module cùng chia sẻ release boundary.
- Không chạy song song hai pipeline cho cùng GAV/version.
- Nếu cần hủy, ưu tiên dừng trước checkpoint upload hoặc chờ xác nhận trạng thái Central trước khi dừng.
- Khi runner đã bị hủy, job resume phải đọc deployment state thay vì mặc định chạy lại toàn bộ pipeline.

## 14. Lập lịch sử trạng thái và release record

Một file status-history.jsonl có thể ghi mỗi lần quan sát:

~~~json
{"at":"2026-11-30T08:00:00Z","deploymentId":"example-id","state":"PENDING","source":"publisher-api"}
{"at":"2026-11-30T08:00:10Z","deploymentId":"example-id","state":"VALIDATING","source":"publisher-api"}
{"at":"2026-11-30T08:01:10Z","deploymentId":"example-id","state":"VALIDATED","source":"publisher-api"}
{"at":"2026-11-30T08:02:00Z","deploymentId":"example-id","state":"PUBLISHING","source":"publisher-api"}
{"at":"2026-11-30T08:03:30Z","deploymentId":"example-id","state":"PUBLISHED","source":"publisher-api"}
~~~

Đây là dữ liệu minh họa. Lịch sử thật phải lấy timestamp từ pipeline và response thực tế.

Release record cuối nên lưu:

- GAV/PURL và version.
- Commit SHA, tag và repository URL.
- Bundle SHA-256 và artifact storage URI.
- Deployment ID, deployment name và publishingType.
- Trạng thái cuối cùng cùng thời điểm.
- Toolchain (JDK, Maven, plugin) và workflow run ID.
- Kết quả validation, consumer test và release approval.
- Người/pipeline khởi tạo và người phê duyệt nếu có.

Sonatype dọn các deployment cũ khỏi trang Deployments sau 90 ngày. Do đó, giữ deployment ID và release record trong hệ thống audit của tổ chức thay vì xem Portal history là kho lưu trữ vĩnh viễn.

## 15. Diễn tập phục hồi trước khi dùng production

Một pipeline chỉ được xem là có thể phục hồi khi đã thử dừng ở từng checkpoint và chứng minh lần chạy sau tiếp tục đúng trạng thái.

| Điểm dừng mô phỏng | Kết quả mong đợi khi resume |
| --- | --- |
| Sau build/test | Chạy lại build từ commit cố định |
| Sau tạo bundle | Tải bundle, xác minh SHA-256, không build lại |
| Sau upload nhưng trước khi ghi ID | Tra cứu Portal theo deployment name, không upload mù |
| Sau khi ghi ID ở PENDING | Poll cùng deployment ID |
| Trong VALIDATING | Chờ cùng deployment |
| Sau VALIDATED, trước Publish | Approval rồi Publish cùng ID |
| Trong PUBLISHING | Poll cùng ID đến trạng thái cuối |
| Sau PUBLISHED, trước consumer test | Chỉ chạy consumer test và ghi release record |

Nên thực hiện một lần diễn tập với deployment thử nghiệm hoặc môi trường không phát hành công khai. Cố tình kết thúc runner sau từng checkpoint, sau đó kiểm tra:

- Bundle có khôi phục được không?
- Digest có khớp không?
- Deployment ID có được lưu không?
- Workflow có tránh upload trùng không?
- Pipeline có phân biệt VALIDATED với PUBLISHED không?
- Consumer verification có thể chạy độc lập với upload/publish không?

## 16. Checklist thiết kế pipeline có thể phục hồi

### Trước upload

- [ ] Tag, commit SHA, GAV và toolchain được khóa trong release manifest.
- [ ] Build/test hoàn tất.
- [ ] JAR, POM, sources/Javadoc và chữ ký đã được kiểm tra.
- [ ] Bundle được tạo một lần và có SHA-256.
- [ ] Bundle và manifest được lưu ở nơi bền vững.
- [ ] Secret không nằm trong artifact hoặc log.

### Khi upload

- [ ] Deployment name nhận diện được GAV và release run.
- [ ] Chọn rõ USER_MANAGED hay AUTOMATIC.
- [ ] Chỉ gửi POST upload một lần khi chưa có deployment.
- [ ] Ghi deployment ID ngay sau HTTP 201.
- [ ] Lưu ID vào state store và workflow artifact.

### Khi resume

- [ ] Tải đúng bundle và xác minh SHA-256.
- [ ] Nếu đã có deployment ID, truy vấn status trước mọi hành động.
- [ ] PENDING/VALIDATING/PUBLISHING được poll có backoff.
- [ ] VALIDATED chỉ Publish khi publishingType là USER_MANAGED và đã có approval.
- [ ] PUBLISHED chuyển thẳng sang hậu kiểm.
- [ ] FAILED giữ lại errors và bằng chứng; sửa bằng deployment mới.
- [ ] Timeout sau upload/publish không kích hoạt retry mù.

### Sau publish

- [ ] Central status là PUBLISHED.
- [ ] POM/JAR có thể tải từ Maven Central.
- [ ] Consumer Maven/Gradle resolve và chạy smoke test.
- [ ] Lưu deployment ID, bundle digest, workflow run ID và release record.
- [ ] Artifact và trạng thái được giữ theo retention policy dài hạn.

## 17. Bài tập thực hành

1. Tạo Maven project thử nghiệm, cấu hình Central Publishing Maven Plugin với skipUpload=true, tạo bundle và lưu SHA-256.
2. Upload bundle thử nghiệm bằng Publisher API. Ghi deployment ID ngay sau response và lưu vào file trạng thái.
3. Dừng tiến trình CI giả lập sau upload. Tạo job resume chỉ nhận deployment ID, gọi status API và ghi trạng thái.
4. Mô phỏng timeout khi upload: giả sử client không nhận được response. Viết runbook tra cứu deployment theo tên và thời điểm trước khi retry.
5. Mô phỏng job dừng ở VALIDATED với USER_MANAGED. Thiết kế approval gate rồi Publish bằng deployment ID cũ.
6. Mô phỏng job dừng ở PUBLISHING. Chứng minh workflow chỉ poll status mà không gửi lại lệnh Publish.
7. Tạo deployment FAILED trong môi trường thử nghiệm. Lưu errors, giữ bằng chứng và upload bundle sửa như một deployment mới.
8. Tạo GitHub Actions workflow gồm prepare/publish/resume jobs. Lưu bundle thành workflow artifact và xác minh digest khi download.
9. Mô phỏng artifact hết hạn. Khôi phục bundle từ kho release storage và kiểm tra SHA-256.
10. Viết release recovery record gồm checkpoint cuối, deployment ID, trạng thái Central, hành động resume và kết quả cuối.

## 18. Câu hỏi tự đánh giá

1. Vì sao CI job failed không chứng minh Central deployment failed?
2. Những checkpoint tối thiểu nào cần được lưu để resume release?
3. Vì sao cần lưu chính bundle đã ký thay vì build lại khi chạy resume?
4. skipUpload=true khác skipPublishing=true như thế nào?
5. HTTP 201 từ Publisher API trả về dữ liệu nào và vì sao phải lưu ngay?
6. Khi upload timeout mà chưa có deployment ID, tại sao không nên POST upload lại ngay?
7. PENDING, VALIDATING, VALIDATED, PUBLISHING, PUBLISHED và FAILED dẫn đến hành động resume khác nhau ra sao?
8. Khi USER_MANAGED đạt VALIDATED, pipeline cần điều kiện nào trước khi Publish?
9. Khi AUTOMATIC đạt VALIDATED, pipeline cần làm gì tiếp?
10. Vì sao timeout sau lệnh Publish cần truy vấn status trước khi gửi lại?
11. GitHub workflow artifacts khác dependency cache ở mục đích sử dụng nào?
12. Vì sao release record cần lưu deployment ID, bundle digest và commit SHA?
13. Sonatype cảnh báo điều gì về retry quá dồn dập?
14. Nếu deployment đã PUBLISHED nhưng consumer test thất bại, pipeline nên xử lý như thế nào?
15. Cần diễn tập những điểm dừng nào trước khi đưa cơ chế resume vào production?

## Tài liệu tham khảo

- Sonatype — [Publish Portal API](https://central.sonatype.org/publish/publish-portal-api/): upload bundle, deployment ID, status, publish/drop và manual testing.
- Sonatype — [Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): skipUpload, autoPublish, waitUntil, waitMaxTime và waitPollingInterval.
- Sonatype — [Why Was My Publishing Access Removed?](https://central.sonatype.org/faq/publish-access-removed/): cảnh báo retry quá dồn dập có thể kích hoạt abuse detection.
- Sonatype — [What Happened to My Deployments?](https://central.sonatype.org/faq/what-happened-to-my-deployments/): deployment cũ được dọn khỏi Portal sau 90 ngày.
- GitHub — [Workflow Artifacts](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflow-artifacts): lưu và chia sẻ artifact giữa các job; phân biệt artifact và cache.
- GitHub — [Managing Workflow Runs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs): rerun workflow/job, cancel run và tải artifact.
- GitHub — [Removing Workflow Artifacts](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/remove-workflow-artifacts): retention, thời hạn mặc định và expiration của workflow artifacts.
- GitHub — [Control Workflow Concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency): giới hạn chạy đồng thời và chính sách hủy/queue.

