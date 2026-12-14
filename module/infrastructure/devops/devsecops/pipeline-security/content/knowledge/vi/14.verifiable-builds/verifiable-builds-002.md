# Kiểm tra tham chiếu checkout và tránh dựng nhầm nguồn

Một pipeline chỉ tạo ra bản dựng có thể kiểm chứng khi nó biết chính xác mã nguồn nào đã được lấy và thực thi. Cùng một workflow có thể chạy theo push, pull request, tag, lịch hoặc thao tác thủ công; mỗi loại sự kiện có thể cung cấp ref và commit khác nhau. Nếu workflow dựa vào một tên nhánh mặc định, checkout nhầm repository, dùng tag có thể thay đổi hoặc lấy artifact từ một lần chạy khác, kết quả build có thể không tương ứng với thay đổi đã được review.

Trong phần **Bản dựng có kiểm chứng** của module `DEVSECOPS_PIPELINE_SECURITY`, bài học này tập trung vào **kiểm tra tham chiếu checkout và tránh dựng nhầm nguồn**. Phạm vi module là bảo vệ toàn bộ pipeline CI/CD từ nguồn mã và định nghĩa workflow đến runner, dependency, secret và artifact phát hành. Do đó, cần xác định rõ repository, ref, commit SHA và ngữ cảnh sự kiện; xác minh checkout thực tế; sau đó liên kết đúng nguồn với kết quả kiểm thử, provenance và artifact phát hành.

## 1. Vì sao phải xác minh nguồn checkout?

Checkout là bước đưa source code vào môi trường thực thi. Nếu bước này lấy sai nguồn, mọi bước sau có thể chạy thành công nhưng tạo ra bằng chứng cho một commit khác với commit dự định. Một scanner có thể báo cáo sạch cho mã cũ, một test có thể chạy trên nhánh cơ sở thay vì thay đổi pull request, hoặc job publish có thể đóng gói artifact được tạo từ tag đã bị di chuyển.

Các hậu quả thường gặp:

- **Dựng nhầm commit:** workflow lấy mã ở đầu nhánh tại thời điểm chạy thay vì commit cụ thể đã kích hoạt workflow.
- **Nhầm merge ref và head ref:** pull request có thể được kiểm thử trên merge commit tổng hợp hoặc trên commit riêng của nhánh đóng góp. Hai lựa chọn trả lời hai câu hỏi khác nhau.
- **Nhầm repository:** checkout mặc định repository hiện tại trong khi workflow cần lấy một repository nguồn khác hoặc một fork cụ thể.
- **Nhầm ngữ cảnh sự kiện:** job được kích hoạt bởi `workflow_run`, `pull_request_target` hoặc `workflow_dispatch` có thể có `github.sha` và `github.ref` khác điều người viết workflow suy đoán.
- **Dùng ref có thể thay đổi:** branch và tag là tên tham chiếu; chúng có thể trỏ sang commit khác theo thời gian.
- **Thiếu lịch sử hoặc tag:** shallow checkout có thể làm bước xác minh phiên bản, merge-base hoặc tag ancestry thất bại hoặc đưa ra kết luận không đầy đủ.
- **Bỏ sót nguồn phụ:** submodule, Git LFS hoặc script tải ngoài có thể bổ sung nội dung không được ghi nhận trong source commit chính.

Một lần build có thể tái lập cần ghi được tối thiểu: repository nguồn, commit SHA đầy đủ, ref/sự kiện kích hoạt, workflow revision, các nguồn phụ và digest artifact đầu ra.

## 2. Phân biệt repository, ref và commit

Ba khái niệm này phải được kiểm tra riêng:

| Thuộc tính | Ý nghĩa | Ví dụ | Điều cần xác minh |
|---|---|---|---|
| Repository | Nơi chứa lịch sử và nội dung mã | `ORG/APP` | Chủ sở hữu, repository đúng, có phải fork hay không |
| Ref | Tên trỏ đến một vị trí trong repository | `refs/heads/main`, `refs/tags/v2.4.0` | Sự kiện nào chọn ref, ai có thể thay đổi ref |
| Commit SHA | Định danh nội dung commit trong lịch sử Git | SHA đầy đủ 40 ký tự hex | Checkout thực tế có đúng SHA đã được phê duyệt không |

Ref là tên có thể di chuyển. Commit SHA là định danh nội dung cụ thể trong lịch sử Git. Với build phát hành, nên resolve ref thành commit SHA và lưu SHA đó trong metadata. Khi cần tái lập, checkout chính commit đã ghi nhận thay vì resolve lại tên branch/tag ở thời điểm sau.

Cũng cần xác minh repository. Một SHA không tự nói lên nó thuộc repository nào hoặc có phải nguồn đã được phê duyệt hay không. Cùng một commit có thể xuất hiện trong nhiều fork. Bằng chứng build nên liên kết repository URI/ID, ref, commit và danh tính workflow/builder.

## 3. Hiểu ngữ cảnh checkout theo từng sự kiện

Các biến ngữ cảnh như `github.sha` và `github.ref` được xác định theo sự kiện. Không nên giả định chúng luôn là commit của nhánh nguồn mà người đóng góp đang nghĩ tới.

| Sự kiện | Ngữ cảnh thường gặp | Điểm cần chú ý |
|---|---|---|
| `push` lên branch | `github.sha` là commit được push; `github.ref` là ref branch | Có thể checkout chính xác SHA đã kích hoạt thay vì đầu branch hiện tại |
| `push` tag | `github.sha` là commit được tag; `github.ref` là ref tag | Tag có thể bị di chuyển nếu quyền và policy cho phép; cần bảo vệ tag và ghi SHA đã resolve |
| `pull_request` | Checkout mặc định thường dùng merge ref tổng hợp `refs/pull/<number>/merge` | Kiểm thử merge result; nếu muốn kiểm tra head commit, phải chọn rõ head SHA |
| `pull_request_target` | Workflow chạy trong ngữ cảnh repository đích và ref cơ sở | Không checkout rồi thực thi mã PR không tin cậy trong job có quyền/secret của base repository |
| `workflow_dispatch` | Ref được chọn khi người dùng khởi chạy workflow | Kiểm tra ai được phép chạy, ref được chọn và commit thực tế |
| `schedule` | Thường chạy theo default branch | Không suy ra rằng lịch sử hoặc commit là phiên bản release; ghi nhận branch/commit thực tế |
| `workflow_run` | Workflow sau được kích hoạt bởi một run khác; context của nó có thể là default branch | Artifact từ workflow nguồn phải được liên kết với đúng run, repository, head SHA và kiểm tra như dữ liệu không tin cậy |

### Pull request: merge commit hay head commit?

Với `pull_request`, checkout mặc định của GitHub Actions thường kiểm thử merge commit tổng hợp giữa nhánh cơ sở và nhánh đóng góp. Điều này giúp trả lời: thay đổi sẽ hoạt động thế nào khi được tích hợp vào base branch hiện tại?

Nếu mục tiêu là kiểm tra riêng nội dung của nhánh đóng góp, workflow có thể checkout `github.event.pull_request.head.sha`. Khi đó cần ghi nhận đây là head commit và hiểu rằng kết quả không đại diện cho merge result. Nếu lấy mã từ fork, phải xác định repository chứa head commit; không mặc định SHA đó tồn tại trong repository base.

Hai lựa chọn có mục tiêu khác nhau:

- **Merge ref:** kiểm thử trạng thái tích hợp dự kiến với base branch.
- **Head SHA:** kiểm thử commit của nhánh đóng góp độc lập.

Không dùng kết quả của một lựa chọn để tuyên bố đã kiểm tra lựa chọn còn lại. Với job PR, luôn coi mã nguồn là không tin cậy: không cấp secret production, không cấp quyền ghi hoặc OIDC nếu không cần, và không chạy trên runner đặc quyền.

## 4. Chọn ref bất biến cho build phát hành

Branch như `main` và tag như `v2.4.0` là tên tham chiếu thuận tiện cho con người, nhưng có thể thay đổi. Build phát hành nên resolve tên đó thành SHA cụ thể và giữ SHA làm đầu vào của các bước sau.

Các nguyên tắc:

- Dùng commit SHA từ sự kiện đã được xác minh làm `ref` cho checkout.
- Với tag phát hành, kiểm tra tag được tạo từ commit đã review, bảo vệ quyền tạo/di chuyển/xóa tag và ghi lại commit SHA mà tag trỏ tới.
- Không resolve lại `main` ở một job sau rồi giả định đó vẫn là commit đã được test ở job trước.
- Không dùng `latest`, branch name hoặc tag mutable làm định danh duy nhất của artifact.
- Nếu nhiều job cần cùng source, truyền SHA đã xác minh qua output/metadata và kiểm tra lại trong từng job.
- Nếu workflow checkout repository khác, khai báo repository rõ ràng và xác minh owner/ID cùng commit.

Một artifact có thể được tạo từ commit A, nhưng khi job publish chạy sau đó, `main` đã tiến lên commit B. Nếu job publish checkout `main` lần nữa, nó có thể đóng gói B trong khi báo cáo test/provenance trước đó thuộc A. Giữ một SHA bất biến xuyên suốt workflow giúp tránh sai lệch này.

## 5. Ví dụ: checkout chính xác commit của sự kiện push

Ví dụ sau dành cho workflow build khi có push lên `main`. Action checkout được ghim vào commit SHA đầy đủ đã review; placeholder phải được thay bằng SHA thực tế trước khi dùng.

```yaml
name: build

on:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  build:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout event commit
        uses: actions/checkout@<40_HEX_COMMIT_SHA>
        with:
          ref: ${{ github.sha }}
          fetch-depth: 1
          persist-credentials: false

      - name: Verify checked out source
        shell: bash
        run: |
          expected="$GITHUB_SHA"
          actual="$(git rev-parse HEAD)"
          test "$actual" = "$expected"
          printf 'SOURCE_SHA=%s\n' "$actual"

      - name: Build
        run: ./ci/build.sh
```

Bước xác minh so sánh commit đang checkout với SHA của sự kiện. Nếu hai giá trị khác nhau, job dừng trước khi build. `persist-credentials: false` ngăn credential do checkout thiết lập được giữ trong cấu hình Git của workspace sau bước lấy mã. `fetch-depth: 1` đủ cho việc xác minh SHA đơn giản; nếu cần tag ancestry, changelog hoặc merge-base, hãy lấy lịch sử cần thiết và vẫn xác minh `HEAD`.

Không nên chỉ in SHA rồi tiếp tục khi sai khác. So sánh phải là điều kiện bắt buộc và trả mã lỗi khác 0 khi không khớp. Trong workflow thực tế, nên ghi repository URI/ID, ref và SHA vào metadata build cùng với workflow run ID.

## 6. Checkout head commit của pull request một cách có chủ đích

Nếu mục tiêu là kiểm thử head commit của pull request, có thể chỉ rõ SHA trong event payload. Ví dụ tối giản:

```yaml
name: pull-request-check

on:
  pull_request:

permissions:
  contents: read

jobs:
  test-head:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout pull request head
        uses: actions/checkout@<40_HEX_COMMIT_SHA>
        with:
          ref: ${{ github.event.pull_request.head.sha }}
          fetch-depth: 1
          persist-credentials: false

      - name: Verify head commit
        shell: bash
        run: |
          expected="${{ github.event.pull_request.head.sha }}"
          actual="$(git rev-parse HEAD)"
          test "$actual" = "$expected"

      - name: Run unprivileged tests
        run: ./ci/test.sh
```

Đây là ví dụ về chọn head SHA; khi head commit đến từ fork, checkout action phải lấy được commit từ repository chứa commit đó. Nếu cấu hình `repository` để lấy fork, giá trị repository từ event phải được xem là dữ liệu đầu vào cần kiểm tra và job vẫn phải chạy với quyền tối thiểu. Không truyền secret hoặc credential có quyền ghi vào job này.

Nếu mục tiêu là kiểm thử kết quả merge, hãy giữ checkout mặc định của `pull_request` hoặc chỉ rõ merge ref phù hợp, sau đó ghi nhận SHA merge thực tế. Đừng đặt tên báo cáo là “head commit verified” khi job thực tế đã kiểm thử merge ref.

## 7. Những nguồn phụ cần xác minh

Commit của repository chính chưa mô tả toàn bộ dữ liệu build nếu workflow sử dụng submodule, Git LFS hoặc tải thêm tài nguyên.

**Submodule:** `.gitmodules` chỉ ra URL và path của repository phụ; commit gitlink trong repository chính xác định phiên bản submodule. Review thay đổi `.gitmodules`, xác minh host/owner, giao thức và commit của từng submodule. Không để URL submodule có thể trỏ sang nguồn ngoài không được phê duyệt. Ghi nhận SHA của submodule trong metadata build.

**Git LFS:** Git commit chứa pointer file; nội dung lớn được tải từ LFS server. Cần xác minh endpoint LFS, quyền truy cập và object hash. Không coi pointer trong Git là bằng chứng duy nhất rằng object đã tải là đáng tin.

**Dependency và package:** Dùng lockfile, pin phiên bản và xác minh integrity/hash. Ghi nhận registry và nguồn package. Một checkout đúng commit vẫn có thể cài dependency khác nếu lockfile bị bỏ qua hoặc package manager resolve phiên bản mới.

**Container base image:** Pin image bằng digest thay vì tag có thể thay đổi. Ghi nhận digest image nền và image cuối. Nếu build trong container, xác minh cả image toolchain lẫn source được mount vào.

**Script tải ngoài:** Không chạy script từ URL không pin. Tải từ nguồn chính thức, xác minh checksum/chữ ký và lưu phiên bản/digest. Tránh lệnh kiểu tải script mới nhất rồi thực thi ngay trong job có quyền cao.

**Generated code và sub-build:** Nếu bước build tạo mã hoặc gọi repository khác, ghi lại đầu vào, công cụ và phiên bản. Không để một bước tự lấy branch mới nhất từ repository phụ mà không khai báo trong manifest.

## 8. Tránh dựng nhầm nguồn giữa các workflow

Một số trigger và mô hình nhiều workflow dễ gây nhầm nguồn:

- **Workflow sau `workflow_run`:** workflow nhận sự kiện cần đọc metadata của run nguồn, xác minh repository, workflow name/ID, event, branch, head SHA và run ID. Chỉ tải artifact gắn với đúng run đã xác minh. Artifact từ run PR/fork phải được coi là không tin cậy và không thực thi trong job có secret/OIDC.
- **Workflow dispatch:** ghi nhận ref người dùng chọn, kiểm tra người khởi chạy có quyền và xác minh commit được resolve. Nếu workflow phát hành chỉ cho phép `main` hoặc tag đã ký, enforce bằng policy và environment protection.
- **Tag release:** kiểm tra tag trỏ tới commit đã được phê duyệt. Với annotated tag, có thể xác minh chữ ký tag nếu tổ chức yêu cầu; vẫn cần kiểm tra commit đích và quyền tạo tag.
- **Reusable workflow:** workflow được gọi cần được ghim vào SHA; ghi nhận revision của cả caller và reusable workflow. Không giả định repository caller và repository reusable workflow là cùng một nguồn.
- **Multi-repository build:** khai báo rõ repository, ref và SHA của từng nguồn. Không để job lấy repository phụ theo tên branch mặc định.

Nếu một workflow cần dùng artifact từ workflow khác, nên coi artifact là dữ liệu không tin cậy cho đến khi xác minh run metadata, source commit, digest và nội dung. Việc artifact được upload bởi một workflow cùng organization không chứng minh nó được tạo bởi nguồn đã được review.

## 9. Kiểm tra checkout trước khi build

Một bước xác minh nguồn có thể kiểm tra các thuộc tính sau:

- Repository remote đúng với repository được phép.
- `HEAD` bằng commit SHA đã chọn từ sự kiện hoặc manifest phát hành.
- Ref gốc được ghi nhận; không suy luận ref chỉ từ tên thư mục hoặc branch local.
- Working tree sạch trước khi build, trừ những thay đổi sinh ra bởi bước setup đã được khai báo.
- Submodule được khởi tạo đúng commit đã ghi trong repository chính.
- Git LFS object tải đúng và có thể truy xuất hash.
- Lockfile và dependency source không bị sửa sau checkout.
- Các script hoặc binary tải ngoài được pin và xác minh.
- Workflow revision và action/toolchain version được ghi nhận.

Ví dụ lệnh kiểm tra cơ bản trong Bash:

```bash
set -euo pipefail

EXPECTED_SHA="$EXPECTED_SOURCE_SHA"
ACTUAL_SHA="$(git rev-parse HEAD)"
test "$ACTUAL_SHA" = "$EXPECTED_SHA"

git status --porcelain
git remote -v
git show -s --format='commit=%H%nsubject=%s' HEAD
```

Trong pipeline thực tế, đặt `EXPECTED_SOURCE_SHA` từ giá trị đã xác thực ở bước trước và fail nếu biến không có hoặc không phải SHA hợp lệ. `git status --porcelain` cần được kiểm tra theo policy; nếu checkout hoặc setup chủ động tạo file, hãy tách và ghi nhận các thay đổi đó. Không bỏ qua output chỉ vì build vẫn chạy được.

Nếu cần kiểm tra repository remote, đừng chỉ so khớp chuỗi tên có thể viết hoa/thường hoặc alias. Chuẩn hóa URL theo quy ước của tổ chức và xác minh owner/repository ID nếu nền tảng cung cấp. Remote URL cũng không thay thế bằng chứng về danh tính repository nếu URL có thể được chuyển hướng hoặc đổi chủ.

## 10. Gắn nguồn checkout với provenance và artifact

Bằng chứng build cần chỉ ra chính xác source nào đã tạo artifact. Một bản provenance hữu ích nên chứa:

| Trường | Giá trị cần ghi |
|---|---|
| Source repository | URI và ID repository đã xác minh |
| Source ref | Branch/tag/event ref tại thời điểm chạy |
| Source commit | SHA đầy đủ đã checkout và xác minh |
| Pull request metadata | PR number, head repository/SHA và merge SHA nếu áp dụng |
| Workflow identity | Repository, workflow path, workflow revision và run ID |
| Builder identity | Nền tảng, runner group/identity, image/toolchain version |
| External inputs | Submodule SHA, LFS object, dependency lockfile, base image digest |
| Artifact | Digest bất biến và tên artifact |
| Verification | Test, scan, policy gate và chữ ký/attestation liên quan |

Trước khi publish hoặc deploy, xác minh provenance trỏ tới repository, commit, workflow và builder được phép. Digest phải khớp đúng artifact được tải và triển khai. Nếu artifact được chuyển qua nhiều job, không rebuild một bản khác rồi dùng provenance cũ cho bản mới.

Đối với pull request, provenance cần phân biệt head SHA và merge SHA. Nếu test chạy merge ref nhưng artifact phát hành được build từ head commit, ghi rõ hai giá trị và quy tắc tạo artifact. Không gộp chúng thành một trường “source SHA” mơ hồ.

## 11. Các lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Checkout `main` thay vì event SHA | Build có thể lấy commit mới hơn commit kích hoạt | Checkout SHA cụ thể và xác minh `HEAD` |
| Dùng `github.sha` mà không hiểu event | Có thể lấy merge SHA, base SHA hoặc context không như dự kiến | Viết rõ semantics cho từng trigger và ghi metadata |
| Checkout tag mutable rồi không ghi SHA | Lần build sau có thể lấy commit khác | Bảo vệ tag, resolve và lưu commit SHA |
| `workflow_run` tải artifact mới nhất | Có thể lấy artifact của run/repository khác | Ràng buộc artifact vào run ID, repository, head SHA và digest |
| `pull_request_target` checkout PR rồi chạy script | Mã không tin cậy chạy trong workflow có quyền cao | Không thực thi PR code trong context đặc quyền |
| Không xác minh submodule/LFS | Build có thể dùng nội dung phụ không đúng nguồn | Ghi và kiểm tra submodule SHA, LFS endpoint/object |
| Rebuild ở job publish | Artifact khác với artifact đã test | Truyền artifact bất biến, xác minh digest và provenance |
| Checkout repo phụ theo branch mặc định | Dependency source có thể thay đổi độc lập | Khai báo repository/ref/SHA cho từng nguồn |

## 12. Checklist trước khi chấp nhận một bản dựng

- **Repository:** Có xác định đúng repository/owner và nguồn fork hay không?
- **Trigger:** Workflow được kích hoạt bởi sự kiện nào? Ref và SHA có đúng semantics của sự kiện đó?
- **Ref:** Checkout dùng ref nào? Ref có thể di chuyển không? SHA đã được resolve và lưu lại chưa?
- **Pull request:** Đã phân biệt head SHA với merge SHA? Job có chạy mã không tin cậy mà nhận secret/quyền đặc biệt không?
- **Workflow run:** Nếu dùng `workflow_run`, artifact có gắn với đúng repository, workflow, run ID và head SHA không?
- **Checkout action:** Action được pin SHA đã review? Credential checkout có được giữ lại không cần thiết?
- **Nguồn phụ:** Submodule, LFS, package, image và script tải ngoài có nguồn và digest xác định?
- **Working tree:** `HEAD`, remote và trạng thái workspace đã được kiểm tra trước build?
- **Provenance:** Repository, ref, commit, workflow revision, builder và artifact digest có được ghi nhận?
- **Phát hành:** Artifact publish/deploy có đúng digest đã test và được xác minh?
- **Audit:** Có thể tái lập nguồn build và truy vết người/sự kiện đã kích hoạt không?

Security gate nên dừng build hoặc phát hành nếu repository không đúng allowlist, SHA checkout không khớp SHA dự kiến, nguồn phụ không xác minh được, artifact không liên kết với run/commit đã kiểm tra hoặc provenance thiếu trường bắt buộc. Ngoại lệ cần có owner, lý do, phạm vi và thời hạn; không cho phép job tự bỏ qua kiểm tra nguồn.

## Kết luận

Kiểm tra checkout là bước nền tảng để chứng minh bản dựng được tạo từ đúng mã đã được review. Hãy xác minh repository, hiểu ref theo từng trigger, checkout commit SHA bất biến, phân biệt PR head với merge ref, kiểm tra nguồn phụ và liên kết artifact với provenance. Khi mọi job sử dụng cùng một định danh nguồn đã xác minh, kết quả test, security gate và bản phát hành mới có thể được đối chiếu và kiểm toán một cách đáng tin cậy.
