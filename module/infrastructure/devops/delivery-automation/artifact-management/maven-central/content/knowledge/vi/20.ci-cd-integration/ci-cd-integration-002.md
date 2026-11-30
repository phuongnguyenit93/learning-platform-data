# Xác định tác nhân phát hành từ tag hoặc yêu cầu thủ công đã được kiểm soát

## 1. Vì sao pipeline phải xác định rõ ai khởi tạo release?

Một pipeline có thể build và upload thư viện Maven Central thành công nhưng vẫn thiếu bằng chứng quan trọng: ai đã yêu cầu phát hành, họ phát hành commit nào, dựa trên tag hay yêu cầu thủ công, ai phê duyệt, workflow nào đã chạy và danh tính nào đã ký artifact.

Nếu pipeline chỉ kiểm tra rằng branch hoặc version có tên giống release, bất kỳ người có quyền chạy workflow hoặc đẩy tag đều có thể vô tình kích hoạt phát hành. Một workflow thủ công cũng có thể được chạy từ branch chưa được review, với commit không thuộc nhánh chính hoặc version không khớp POM. Khi đó, quy trình release có thể dùng signing key và publishing token để công bố code chưa được phê duyệt.

CI/CD cần xác định **tác nhân khởi tạo**, **nguồn kích hoạt**, **đối tượng được phát hành**, **người phê duyệt** và **danh tính thực thi của pipeline**. Đây là các danh tính khác nhau và cần được ghi nhận riêng.

Trong module quản lý artifact Maven Central, quy trình này bảo vệ việc phân phối thư viện JVM có nguồn gốc rõ ràng. Bài học tập trung vào hai đường kích hoạt:

- **Tag release được bảo vệ:** người có quyền tạo/push tag release đã ký, trỏ tới commit được review trên nhánh được bảo vệ.
- **Yêu cầu thủ công có kiểm soát:** maintainer chọn version và commit cụ thể từ giao diện CI, cung cấp lý do/ticket, sau đó workflow kiểm tra và chờ phê duyệt ở release environment.

Sau bài học, người học có thể thiết kế điều kiện kích hoạt release, xác minh tag và commit, kiểm soát workflow thủ công, tách quyền build khỏi quyền publish, lưu release provenance và tránh phát hành trùng khi rerun.

## 2. Phân biệt các danh tính trong một lần phát hành

Không nên gom mọi thông tin thành một trường actor. Một release có thể liên quan tới nhiều chủ thể:

| Danh tính | Ý nghĩa | Ví dụ bằng chứng |
| --- | --- | --- |
| Trigger initiator | Người hoặc bot khởi tạo event làm workflow chạy | Event payload, actor của push hoặc manual dispatch |
| Tag pusher | Tài khoản đẩy ref tag lên repository | Push event/audit log của nền tảng Git |
| Tagger | Tên/email ghi bên trong annotated tag object | Metadata của Git tag; không nhất thiết là người push tag |
| Manual requester | Người gửi yêu cầu release từ UI/API | User identity và inputs của workflow run |
| Approver | Người duyệt protected environment hoặc deployment | Approval/deployment audit log |
| Workflow identity | Workflow, repository, ref và commit chứa định nghĩa workflow | Workflow name, workflow ref/SHA, run ID |
| CI execution identity | Runner hoặc service account thực thi job | Runner identity, OIDC subject hoặc service account |
| Signing identity | OpenPGP key đã ký artifact | Fingerprint public key |
| Publishing identity | Portal token/account dùng upload deployment | Secret reference/account identity và deployment ID |

Ví dụ: một maintainer tạo tag v1.4.0; workflow được bot CI thực thi; một release manager khác duyệt environment; job ký bằng khóa có fingerprint đã công bố; Portal nhận bundle dưới publishing token của tổ chức. Đây là một chuỗi bằng chứng, không phải một danh tính duy nhất.

### 2.1. Trigger actor không đồng nghĩa với tagger

Git tag có thể là lightweight tag hoặc annotated tag. Annotated tag chứa tên, email và thời gian tagger; các trường này do người tạo tag ghi vào object và không chứng minh tài khoản nào đã push tag lên server.

Muốn biết ai đã đẩy tag, cần dùng actor của push event hoặc audit log của nền tảng Git. Muốn xác minh tag object được ký bởi khóa được phép, cần kiểm tra chữ ký tag và đối chiếu fingerprint của signer.

Không dùng git log author/committer, tagger name hoặc email trong tag để thay thế danh tính đã xác thực của người khởi tạo event.

### 2.2. Ghi nhận actor và người rerun

Một số nền tảng phân biệt người khởi tạo run đầu tiên với người yêu cầu chạy lại. Ví dụ trong GitHub Actions:

- github.actor là actor gắn với lần khởi tạo workflow ban đầu.
- github.triggering_actor là actor đã kích hoạt run hiện tại, bao gồm thao tác rerun.

Khi rerun, hai giá trị có thể khác nhau. Quyền của run vẫn được đánh giá theo actor ban đầu trong một số trường hợp, vì vậy không nên chỉ ghi một giá trị rồi kết luận ai đã yêu cầu rerun.

Ghi cả hai trường nếu nền tảng cung cấp, cùng run_id, run_attempt, event name, ref và workflow SHA. Đối với approver, lấy dữ liệu từ deployment/environment approval record thay vì suy đoán từ actor của job.

## 3. Đường kích hoạt thứ nhất: tag release được bảo vệ

### 3.1. Quy ước tag

Một quy ước phổ biến là dùng tag có tiền tố v và version release:

```text
v1.4.0
v1.5.0-rc.1
v2.0.0
```

Tên tag phải ánh xạ chính xác tới version mà POM hoặc Gradle publication tạo ra. Ví dụ v1.4.0 tương ứng project version 1.4.0; không publish artifact version 1.4.0-SNAPSHOT dưới tag v1.4.0.

Tùy chính sách dự án, có thể cho phép prerelease như 1.5.0-rc.1. Hãy định nghĩa rõ prerelease có được publish lên Maven Central hay chỉ được dùng trong repository thử nghiệm. Không để regex tag tự quyết định chính sách phát hành.

### 3.2. Chỉ cho phép người có thẩm quyền tạo tag

Thiết lập tag protection/ruleset cho pattern release, ví dụ v*:

- Chỉ release maintainer hoặc bot phát hành được tạo tag khớp pattern.
- Ngăn cập nhật/force-move tag đã tồn tại.
- Ngăn xóa tag release theo chính sách lưu trữ.
- Yêu cầu tag trỏ tới commit trên nhánh được bảo vệ.
- Bật review bắt buộc cho thay đổi code trước khi commit được merge.
- Ghi audit log của thao tác tạo tag.

Không coi việc tên tag bắt đầu bằng v là kiểm soát quyền. Điều kiện bảo vệ phải được cấu hình ở nền tảng Git, còn pipeline cần xác minh lại tag/ref/commit trước khi dùng signing key hoặc publishing token.

Ngoài tag ruleset, tổ chức có thể duy trì allowlist actor trong repository/org variable. Pipeline đối chiếu tài khoản tạo event với danh sách này; tag ruleset vẫn là lớp kiểm soát chính vì allowlist trong script không ngăn được thao tác tạo tag ở phía Git server.

### 3.3. Ưu tiên annotated và signed tag

Annotated tag lưu metadata của lần gắn nhãn; signed annotated tag còn có chữ ký để xác minh người ký tag theo khóa đã tin cậy.

Tạo annotated tag:

```bash
git tag -a v1.4.0 -m "Release 1.4.0"
git push origin v1.4.0
```

Nếu chính sách yêu cầu signed tag, dùng:

```bash
git tag -s v1.4.0 -m "Release 1.4.0"
git verify-tag v1.4.0
git push origin v1.4.0
```

Pipeline có thể kiểm tra loại tag và chữ ký:

```bash
git cat-file -t "refs/tags/v1.4.0"
git verify-tag v1.4.0
git rev-parse "v1.4.0^{commit}"
```

Lệnh git cat-file -t trả về tag cho annotated tag; lightweight tag trỏ thẳng tới commit và không có tag object để ký. git verify-tag chỉ xác minh chữ ký theo keyring hiện có. Pipeline vẫn cần xác nhận fingerprint signer thuộc allowlist khóa được tổ chức chấp thuận.

Nếu dự án không yêu cầu signed tag, vẫn phải kiểm soát người tạo tag, bảo vệ tag ref và xác minh commit. Khi đó không ghi nhận rằng tag đã được xác thực mật mã.

### 3.4. Xác minh commit và version

Trước khi build:

1. Đọc tag name và loại event.
2. Bỏ tiền tố v theo quy ước để lấy version dự kiến.
3. Xác minh tag tồn tại và trỏ tới commit cụ thể.
4. Xác minh commit đó thuộc lịch sử nhánh được bảo vệ, ví dụ main.
5. Xác minh commit đã qua review và CI test theo chính sách.
6. Đọc version thực tế từ Maven/Gradle project metadata.
7. So sánh version project với version lấy từ tag.
8. Từ chối version SNAPSHOT trên đường release.

Ví dụ kiểm tra commit là ancestor của nhánh chính:

```bash
git fetch origin main --no-tags
git merge-base --is-ancestor "$TARGET_SHA" origin/main
```

Lệnh trả exit code 0 khi commit mục tiêu là ancestor của origin/main. Thay main bằng nhánh release được bảo vệ của dự án nếu chính sách cho phép phát hành từ nhánh khác.

Không build từ một branch name có thể di chuyển sau thời điểm trigger. Sau khi xác minh, checkout đúng commit SHA bất biến và ghi SHA đó vào provenance.

## 4. Đường kích hoạt thứ hai: yêu cầu thủ công có kiểm soát

### 4.1. Khi nào cần manual dispatch?

Manual dispatch hữu ích khi release cần một người có thẩm quyền chủ động chọn thời điểm phát hành, ví dụ:

- Phát hành hotfix sau khi hoàn tất kiểm thử.
- Phát hành một commit đã được duyệt nhưng không muốn tự động phát hành mọi tag.
- Tái tiếp tục một quy trình release đã dừng trước bước publish.
- Chạy release theo lịch phối hợp với thay đổi tài liệu hoặc thông báo sản phẩm.

Manual dispatch là một nguồn trigger, không phải một quyền miễn kiểm tra. Người gửi request chỉ đề xuất version và commit; pipeline vẫn xác minh target, chạy test, tạo artifact và chờ approval theo chính sách.

### 4.2. Inputs cần thiết

Một yêu cầu thủ công nên có một tập input nhỏ, có ý nghĩa:

| Input | Mục đích | Quy tắc xác minh |
| --- | --- | --- |
| version | Version release cần tạo | Đúng định dạng dự án, không chứa SNAPSHOT, khớp project metadata |
| target_sha | Commit chính xác cần phát hành | SHA hợp lệ, tồn tại và thuộc nhánh được bảo vệ |
| change_ticket | Liên kết yêu cầu với quy trình review/change | Không rỗng, theo định dạng ticket nội bộ nếu có |
| release_note (tùy chọn) | Mô tả ngắn thay đổi | Không chứa secret hoặc nội dung không được phép công khai |

Không thêm input như skip_tests, disable_signing, publish_anyway, repository_url tùy ý hoặc lệnh shell tự do vào workflow production. Các tùy chọn đó cho phép người gửi request thay đổi chính sách kiểm soát từ giao diện.

Không nhận private key, passphrase hoặc publishing token dưới dạng workflow input. Credential chỉ được cấp qua secret manager/protected environment.

### 4.3. Chạy workflow từ ref được bảo vệ

Workflow thủ công phải được định nghĩa và chạy từ default branch hoặc release branch được bảo vệ. Không cho phép người gửi chọn một branch tùy ý có thể chứa bản sửa workflow làm thay đổi điều kiện kiểm soát.

Input target_sha cho biết commit cần build; nó không quyết định workflow definition nào được tin cậy. Pipeline cần:

1. Xác nhận workflow run đang dùng ref được phép.
2. Fetch target commit từ repository chính thức.
3. Xác minh commit thuộc nhánh được bảo vệ.
4. Checkout target SHA để build.
5. Xác minh version metadata khớp input version.
6. Lưu người yêu cầu và ticket vào release record.

### 4.4. Phê duyệt độc lập

Sau khi preflight và build/test thành công, publish job nên gắn với protected environment, ví dụ maven-central-production.

Environment có thể yêu cầu:

- Reviewer thuộc nhóm release manager.
- Người phê duyệt khác với requester nếu chính sách yêu cầu separation of duties.
- Branch/tag được phép deploy.
- Chỉ job thuộc workflow được tin cậy mới truy cập environment secrets.
- Approval record được lưu cùng deployment/run ID.

Tách bước build/test khỏi bước publish giúp job kiểm thử không cần quyền đọc publishing token hoặc signing secret. Chỉ publish job đã được duyệt mới nhận credential để ký và upload.

## 5. Ví dụ GitHub Actions: nhận diện tag hoặc manual dispatch

Ví dụ dưới đây minh họa một workflow có hai nguồn kích hoạt. Thay main, quy tắc version và phần kiểm tra metadata theo dự án. Trong production, pin action bên thứ ba bằng commit SHA đầy đủ thay vì chỉ dùng tag phiên bản.

```yaml
name: Maven Central Release

on:
  push:
    tags:
      - "v*"
  workflow_dispatch:
    inputs:
      version:
        description: "Release version, ví dụ 1.4.0"
        required: true
        type: string
      target_sha:
        description: "Commit SHA đã được duyệt"
        required: true
        type: string
      change_ticket:
        description: "Ticket/change request"
        required: true
        type: string

permissions:
  contents: read

jobs:
  preflight:
    runs-on: ubuntu-latest
    outputs:
      version: ${{ steps.identity.outputs.version }}
      target_sha: ${{ steps.identity.outputs.target_sha }}
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Identify and validate release request
        id: identity
        env:
          EVENT_NAME: ${{ github.event_name }}
          EVENT_REF: ${{ github.ref }}
          EVENT_REF_NAME: ${{ github.ref_name }}
          EVENT_SHA: ${{ github.sha }}
          INPUT_VERSION: ${{ inputs.version }}
          INPUT_SHA: ${{ inputs.target_sha }}
          CHANGE_TICKET: ${{ inputs.change_ticket }}
          TRIGGER_ACTOR: ${{ github.actor }}
          TRIGGERING_ACTOR: ${{ github.triggering_actor }}
          RELEASE_ACTORS: ${{ vars.RELEASE_ACTORS }}
        run: |
          set -euo pipefail

          if [ "$EVENT_NAME" = "push" ]; then
            case "$EVENT_REF" in
              refs/tags/v*) ;;
              *) echo "Release requires a v-prefixed tag"; exit 1 ;;
            esac

            tag="$EVENT_REF_NAME"
            version="$(printf '%s' "$tag" | sed 's/^v//')"
            target_sha="$EVENT_SHA"

            tag_type="$(git cat-file -t "refs/tags/$tag")"
            test "$tag_type" = "tag"
            git verify-tag "$tag"
            tag_sha="$(git rev-parse "$tag^{commit}")"
            test "$tag_sha" = "$target_sha"

          elif [ "$EVENT_NAME" = "workflow_dispatch" ]; then
            test "$EVENT_REF" = "refs/heads/main"
            test -n "$CHANGE_TICKET"
            version="$INPUT_VERSION"
            target_sha="$INPUT_SHA"

          else
            echo "Unsupported release trigger"
            exit 1
          fi

          for actor in "$TRIGGER_ACTOR" "$TRIGGERING_ACTOR"; do
            case " $RELEASE_ACTORS " in
              *" $actor "*) ;;
              *) echo "Actor is not allowed to request or rerun a release"; exit 1 ;;
            esac
          done

          [[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?$ ]]
          case "$version" in
            *SNAPSHOT*|*snapshot*)
              echo "A release version cannot be SNAPSHOT"
              exit 1
              ;;
          esac

          [[ "$target_sha" =~ ^[0-9a-f]{40}$ ]]
          git cat-file -e "$target_sha^{commit}"
          git fetch origin main --no-tags
          git merge-base --is-ancestor "$target_sha" origin/main

          echo "version=$version" >> "$GITHUB_OUTPUT"
          echo "target_sha=$target_sha" >> "$GITHUB_OUTPUT"
          echo "trigger_actor=$TRIGGER_ACTOR" >> "$GITHUB_OUTPUT"
          echo "triggering_actor=$TRIGGERING_ACTOR" >> "$GITHUB_OUTPUT"
```

Trong ví dụ, signed annotated tag là điều kiện bắt buộc cho trigger push. Hãy cấu hình public signing key tin cậy trong preflight runner trước lệnh git verify-tag; sau đó kiểm tra fingerprint signer theo allowlist. Nếu dự án không dùng signed tag, thay điều kiện đó bằng policy đã được phê duyệt và ghi rõ mức xác minh thực tế.

Biến RELEASE_ACTORS là repository/org variable chứa danh sách username được phép, phân tách bằng dấu cách, ví dụ release-manager release-bot. Đặt giá trị này trong cấu hình nền tảng; không nhận allowlist từ workflow input. Kiểm tra actor ở ví dụ là lớp bổ sung cho tag protection và manual access policy.

Job preflight không nhận signing key hoặc publishing token. Output chỉ gồm version, commit SHA và thông tin actor cần cho các job sau. Với tag-triggered run, workflow file trong commit được tag có thể cũ hơn workflow hiện hành; release quan trọng nên gọi reusable release workflow đã được pin vào ref/SHA tin cậy hoặc có kiểm tra version/policy của workflow trước khi cấp quyền publish.

### 5.1. Build và test từ commit đã xác minh

Job tiếp theo checkout đúng SHA output từ preflight:

```yaml
  verify:
    needs: preflight
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ needs.preflight.outputs.target_sha }}
      - name: Build and test
        env:
          EXPECTED_VERSION: ${{ needs.preflight.outputs.version }}
        run: |
          set -euo pipefail
          PROJECT_VERSION="$(./mvnw -q -DforceStdout help:evaluate -Dexpression=project.version)"
          test "$PROJECT_VERSION" = "$EXPECTED_VERSION"
          case "$PROJECT_VERSION" in
            *SNAPSHOT*|*snapshot*) echo "Release project version cannot be SNAPSHOT"; exit 1 ;;
          esac
          ./mvnw -B clean verify
```

Với Gradle, dùng Gradle Wrapper và task kiểm tra của dự án, ví dụ ./gradlew clean check. Nên cung cấp một task/project property có thể đọc version đã cấu hình, rồi so sánh với version output từ preflight; không chỉ tin input hoặc tên tag. Trong cả hai trường hợp, chạy kiểm tra trên checkout target SHA, không phải branch HEAD.

Job này không cần Central Portal token. Nếu cần ký trong giai đoạn verify theo cấu hình build, chỉ cấp signing credential cho protected release context sau khi policy cho phép; không đưa secret vào build từ pull request hoặc ref không tin cậy.

### 5.2. Publish sau khi environment được duyệt

Publish job phụ thuộc preflight và verify, đồng thời dùng protected environment:

```yaml
  publish:
    needs: [preflight, verify]
    runs-on: ubuntu-latest
    environment: maven-central-production
    concurrency:
      group: release-${{ needs.preflight.outputs.version }}
      cancel-in-progress: false
    permissions:
      contents: read
    steps:
      - name: Publish approved release
        run: |
          echo "Run the project's signing and Central Publisher Portal upload steps here"
```

Ví dụ rút gọn không chứa lệnh upload thực tế. Trong workflow thật, bước publish cần lấy đúng artifact đã được verify, ký theo quy trình, tạo bundle, upload lên Central Publisher Portal, lưu deployment ID và chờ validation. Token và signing secret chỉ được cấp cho job/environment này.

Không build lại từ branch HEAD trong publish job. Publish đúng artifact được tạo từ target SHA đã xác minh và đã qua verify. Nếu pipeline phải build lại, cần ràng buộc lại commit, toolchain, dependency và checksum rồi chạy đủ kiểm tra trước khi upload.

## 6. Tương đương trên nền tảng CI khác

Tên biến khác nhau giữa GitHub Actions, GitLab CI, Jenkins hoặc nền tảng nội bộ. Tuy nhiên, dữ liệu cần thu thập vẫn tương tự:

| Khái niệm | GitHub Actions | GitLab CI (ví dụ) |
| --- | --- | --- |
| Nguồn trigger | github.event_name | CI_PIPELINE_SOURCE |
| Tag ref | github.ref_type, github.ref_name | CI_COMMIT_TAG |
| Commit được build | github.sha hoặc input đã xác minh | CI_COMMIT_SHA hoặc SHA được chọn có kiểm tra |
| Actor | github.actor, github.triggering_actor | GITLAB_USER_LOGIN và pipeline/job audit |
| Manual trigger | workflow_dispatch | Web/manual pipeline hoặc manual job |
| Bảo vệ release | Tag ruleset, protected environment | Protected tags, protected environment và deployment approvals |

Đây là bản đồ khái niệm, không phải thay thế cho tài liệu biến môi trường của từng phiên bản nền tảng. Đối với GitLab, cần phân biệt pipeline được tạo từ push, web, api, trigger hay schedule; CI_COMMIT_TAG có giá trị khi pipeline chạy cho tag. Với manual job trong một pipeline đã tồn tại, người bấm job có thể khác người tạo pipeline, vì vậy lưu cả pipeline actor và deployment/job approval audit nếu nền tảng cung cấp.

Trong Jenkins hoặc CI nội bộ, lấy actor từ hệ thống xác thực và audit log của controller, không tự tạo biến actor từ tham số người dùng nhập.

## 7. Chính sách xác minh cho từng nguồn kích hoạt

### 7.1. Tag-triggered release

Trước khi build:

- [ ] Event là push tag, ref khớp pattern release đã bảo vệ.
- [ ] Người/bot push tag thuộc nhóm được phép.
- [ ] Tag là annotated tag; chữ ký hợp lệ nếu policy yêu cầu.
- [ ] Fingerprint signer nằm trong allowlist.
- [ ] Tag không bị di chuyển hoặc tái sử dụng.
- [ ] Tag trỏ tới commit cụ thể thuộc nhánh được bảo vệ.
- [ ] Version lấy từ tag khớp project metadata.
- [ ] Version không phải SNAPSHOT.
- [ ] Không có deployment đã publish cho cùng GAV cần xử lý trước.

### 7.2. Manual release request

Trước khi build:

- [ ] Workflow được chạy từ default/release branch được bảo vệ.
- [ ] Requester có quyền yêu cầu release.
- [ ] Version có định dạng hợp lệ và chưa được publish.
- [ ] Target SHA tồn tại và thuộc nhánh được bảo vệ.
- [ ] Change ticket hoặc lý do release đã được ghi nhận.
- [ ] Inputs không cho phép bỏ qua test, signing hoặc Portal validation.
- [ ] Build/test chạy từ target SHA bất biến.
- [ ] Protected environment có reviewer phù hợp.
- [ ] Approval record được lưu và có thể truy vết.

### 7.3. Tách người yêu cầu và người phê duyệt

Với thư viện ảnh hưởng nhiều consumer hoặc release có rủi ro cao, áp dụng separation of duties:

1. Requester đề xuất version và commit.
2. CI kiểm tra ref, commit, version và quality gates.
3. Release reviewer xem artifact inventory, test result và provenance.
4. Approver duyệt protected environment.
5. Publish job ký và upload bằng quyền tối thiểu.
6. CI xác minh trạng thái Portal và ghi deployment ID.

Không cho phép một input approved=true thay thế approval record do nền tảng CI tạo. Approval phải được xác thực bởi cơ chế environment/deployment protection.

## 8. Ngăn rerun, replay và phát hành trùng

Workflow có thể được rerun do timeout, người vận hành bấm lại hoặc job bị hủy. Một lần rerun không có nghĩa là một release mới được phép tạo deployment mới.

Trước khi upload:

1. Tạo release identity từ GAV, target commit SHA và workflow run.
2. Kiểm tra Central Publisher Portal xem version đã có deployment hay đã PUBLISHED chưa.
3. Nếu có deployment, truy vấn trạng thái bằng deployment ID.
4. Nếu đang PENDING/VALIDATING/PUBLISHING, tiếp tục theo dõi deployment hiện tại.
5. Nếu VALIDATED, kiểm tra đúng GAV và chỉ publish deployment hiện tại sau approval.
6. Nếu PUBLISHED, dừng upload và chạy bước hậu kiểm.
7. Nếu FAILED, lưu lỗi và tạo candidate mới theo quy trình đã duyệt.
8. Chỉ upload mới khi đã chứng minh lần trước không tạo deployment hoặc đã có quyết định xử lý rõ ràng.

Concurrency group theo version giúp tránh hai workflow cùng publish một GAV đồng thời. Tuy nhiên, concurrency không thay thế kiểm tra Portal vì hai run có thể đến từ hệ thống hoặc workflow khác nhau.

Không cho phép sửa nội dung và upload lại cùng version release đã PUBLISHED. Maven Central release là bất biến; tạo version mới nếu cần sửa artifact.

## 9. Release provenance và audit record

Sau preflight, build và publish, lưu một release record tối thiểu:

| Trường | Nội dung |
| --- | --- |
| Trigger type | push_tag hoặc manual_dispatch |
| Trigger actor | User/bot khởi tạo event |
| Tag | Tag name và tag object SHA nếu có |
| Tag signer | Fingerprint ký tag, nếu dùng signed tag |
| Manual requester | Actor và change ticket, nếu là manual |
| Approver | Danh tính người duyệt protected environment |
| Target commit | Commit SHA được build |
| Workflow identity | Repository, workflow path, workflow ref/SHA |
| CI run | Run ID, attempt, URL và timestamp |
| Toolchain | JDK, Maven/Gradle, plugin versions |
| GAV | GroupId, artifactId, version |
| Artifact checksums | SHA-256 của POM/JAR/Sources/Javadoc/bundle |
| Signing identity | Fingerprint khóa ký artifact |
| Publishing identity | Account/secret reference, không lưu token thô |
| Portal deployment | Deployment ID, trạng thái validation và publish |

Release record nên được lưu trong hệ thống audit/artifact storage có quyền truy cập phù hợp. Không lưu private key, passphrase, publishing token hoặc bearer token trong provenance.

## 10. Sơ đồ luồng phát hành

### 10.1. Tag-triggered

```mermaid
flowchart TD
    A["Release maintainer tạo tag vX.Y.Z"] --> B["Protected tag rule"]
    B --> C["Push event / actor identity"]
    C --> D["Verify tag, signer, commit, version"]
    D --> E{"Preflight pass?"}
    E -- "No" --> F["Stop và ghi audit"]
    E -- "Yes" --> G["Build + test từ commit SHA"]
    G --> H["Protected release approval"]
    H --> I["Sign + upload"]
    I --> J["Portal validation"]
    J --> K["Publish và hậu kiểm"]
```

### 10.2. Manual dispatch

```mermaid
flowchart TD
    A["Maintainer gửi version + target SHA + ticket"] --> B["Workflow từ protected branch"]
    B --> C["Xác thực requester và inputs"]
    C --> D["Verify commit ancestry + project version"]
    D --> E{"Preflight pass?"}
    E -- "No" --> F["Stop và ghi audit"]
    E -- "Yes" --> G["Build + test từ target SHA"]
    G --> H["Reviewer duyệt protected environment"]
    H --> I["Sign + upload"]
    I --> J["Portal validation"]
    J --> K["Publish và hậu kiểm"]
```

Hai luồng hội tụ ở cùng một release pipeline sau khi đã xác minh actor, ref, commit và version. Cùng một bộ quality gate, signing policy và Portal validation phải áp dụng cho cả hai.

## 11. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Tag đúng pattern nhưng pipeline từ chối | Tag là lightweight hoặc chữ ký không hợp lệ | Tạo annotated/signed tag theo policy và xác minh signer |
| Tagger đúng tên nhưng actor không được phép | Metadata tagger không phải danh tính push đã xác thực | Dùng push event/audit log và tag protection |
| Tag trỏ tới commit ngoài main | Tag được tạo từ branch chưa review | Từ chối preflight, tạo tag trên commit đã merge |
| Version tag khác POM/Gradle | Release metadata chưa đồng bộ | Sửa version config, tạo candidate/tag mới theo policy |
| Manual dispatch chạy từ feature branch | Ref workflow không được bảo vệ | Chỉ cho phép dispatch từ default/release branch |
| Manual target SHA không tồn tại | SHA sai hoặc không được fetch | Kiểm tra repository/ref và xác minh lại SHA |
| Manual target SHA không thuộc main | Request chọn commit chưa review | Từ chối yêu cầu và dùng commit đã merge |
| Người yêu cầu cũng tự duyệt release | Thiếu separation of duties | Bật required reviewer và chính sách approver độc lập |
| Rerun tạo deployment thứ hai | Pipeline không reconcile Portal state | Tra deployment theo GAV/name/run trước khi upload |
| Actor log thiếu người rerun | Chỉ ghi actor ban đầu | Ghi actor, triggering actor, run ID và run attempt |
| Pull request có thể đọc signing secret | Secret được cấp ở workflow không tin cậy | Chỉ cấp secrets trong protected release environment |

## 12. Checklist trước khi cho phép publish job

- [ ] Nguồn trigger là tag được bảo vệ hoặc manual dispatch được kiểm soát.
- [ ] Actor khởi tạo và event type đã được ghi lại.
- [ ] Với tag: ref, tag object, signer và commit đã được xác minh theo policy.
- [ ] Với manual: requester, version, target SHA và ticket đã được xác minh.
- [ ] Workflow chạy từ protected branch/ref.
- [ ] Target commit thuộc nhánh được bảo vệ và đã qua review.
- [ ] Project version khớp version yêu cầu.
- [ ] Version không phải SNAPSHOT.
- [ ] Build/test đã chạy từ commit SHA cố định.
- [ ] Artifact candidate và checksum được lưu trước publish.
- [ ] Protected environment đã được approver có thẩm quyền duyệt.
- [ ] Signing secret và Portal token chỉ được cấp cho publish job.
- [ ] Workflow đã kiểm tra Portal để tránh deployment trùng.
- [ ] Provenance ghi actor, approver, commit, workflow, GAV và fingerprint.

## 13. Bài thực hành và câu hỏi tự đánh giá

### Bài 1 — kiểm tra tag release

Một repository nhận push tag v1.4.0. Hãy xác định các trường cần đọc từ event, cách phân biệt tagger với pusher, cách kiểm tra annotated/signed tag, cách xác minh commit thuộc main và cách đối chiếu version với POM.

### Bài 2 — kiểm soát manual dispatch

Thiết kế workflow input gồm version, target SHA và change ticket. Nêu điều kiện từ chối khi workflow chạy từ feature branch, SHA không thuộc main, version là SNAPSHOT hoặc project metadata không khớp.

### Bài 3 — phân tách quyền

Một maintainer gửi manual release request, CI build thành công, release manager duyệt environment và service account upload bundle. Hãy lập release record cho từng danh tính và giải thích vì sao signing fingerprint không thay thế approver identity.

### Bài 4 — xử lý rerun

Một publish job timeout sau khi gửi bundle nhưng trước khi nhận deployment ID. Khi rerun, workflow phải tìm deployment hiện có và quyết định tiếp tục polling, publish hoặc retry. Hãy thiết kế nhánh xử lý để không tạo deployment trùng.

### Câu hỏi tự đánh giá

1. Trigger actor khác tagger và tag pusher như thế nào?
2. Vì sao tên tag đúng pattern chưa đủ để cho phép phát hành?
3. Signed annotated tag chứng minh điều gì và không chứng minh điều gì?
4. Manual dispatch cần kiểm tra những input nào trước khi build?
5. Vì sao workflow thủ công phải chạy từ ref được bảo vệ?
6. Protected environment approval bổ sung kiểm soát gì?
7. Vì sao build/test job không nên nhận publishing token?
8. github.actor và github.triggering_actor khác nhau thế nào khi rerun?
9. Làm thế nào để liên kết tag/commit, GAV, checksum, signer fingerprint và deployment ID?
10. Vì sao concurrency group không thay thế việc kiểm tra trạng thái Portal?

Release pipeline đáng tin cậy phải chứng minh được ai yêu cầu phát hành, code nào được chọn, ai phê duyệt và artifact nào đã được ký, upload. Khi tag và manual request cùng đi qua một bộ preflight, quality gate và approval policy, tổ chức có thể tự động hóa phát hành mà vẫn giữ quyền kiểm soát và khả năng truy vết.
