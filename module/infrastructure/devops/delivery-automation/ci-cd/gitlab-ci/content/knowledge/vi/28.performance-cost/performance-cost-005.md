# `GIT_DEPTH`, tag và yêu cầu lịch sử của công cụ phiên bản

Bài học thuộc chương **Hiệu năng và chi phí** của mô-đun `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Mô-đun hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Mỗi job GitLab CI cần lấy source code về Runner trước khi chạy script. Với repository lớn, tải toàn bộ lịch sử Git có thể làm tăng thời gian checkout, lượng dữ liệu truyền qua mạng và dung lượng lưu trên Runner. Git shallow clone giải quyết vấn đề này bằng cách chỉ lấy một phần lịch sử commit. GitLab CI điều khiển độ sâu checkout bằng biến `GIT_DEPTH`.

Shallow clone giúp các job chỉ cần source code hiện tại chạy nhanh hơn. Tuy nhiên, một số công cụ phiên bản cần nhiều hơn một snapshot: chúng cần tag trước đó, commit ancestry, merge base hoặc lịch sử thay đổi để tính version, tạo changelog, phân tích blame hay so sánh nhánh. Nếu độ sâu quá nhỏ, job có thể chạy thành công với source code nhưng đưa ra kết quả phiên bản sai hoặc thất bại vì không tìm thấy commit/tag cần thiết.

## 1. Git history và shallow clone

Git lưu lịch sử dưới dạng các commit liên kết với commit cha. Mỗi commit mô tả trạng thái repository tại một thời điểm và tham chiếu tới commit trước đó. Tag là một ref có tên trỏ tới một object, thường là commit, dùng để đánh dấu mốc như `v1.4.0` hoặc `release-2026.12`.

Một clone đầy đủ chứa lịch sử commit mà remote cung cấp cùng các ref được fetch. Shallow clone chỉ chứa lịch sử tới một ranh giới nhất định. Ví dụ:

```bash
git clone --depth 1 https://git.example.com/team/app.git
```

Lệnh trên lấy commit đầu nhánh được clone cùng snapshot cần thiết, nhưng không lấy toàn bộ các commit cha. Repository được đánh dấu là shallow; các lệnh cần đi ngược xa hơn có thể không nhìn thấy lịch sử trước ranh giới đó.

`GIT_DEPTH` cho phép đặt độ sâu clone/fetch của GitLab Runner:

```yaml
variables:
  GIT_DEPTH: "20"
```

Với cấu hình trên, Runner chỉ lấy một phần lịch sử ở độ sâu 20 commit theo cách Git fetch shallow. Giá trị nhỏ giảm dữ liệu cần tải, nhưng không bảo đảm đủ lịch sử cho mọi công cụ. Hãy chọn depth dựa trên yêu cầu thật của job thay vì mặc định rằng 20 commit luôn đủ.

## 2. Cách đặt `GIT_DEPTH`

`GIT_DEPTH` có thể được khai báo ở cấp pipeline hoặc cấp job. Giá trị `0` yêu cầu checkout đầy đủ lịch sử, không dùng shallow clone.

| Giá trị | Hành vi | Trường hợp thường dùng |
| --- | --- | --- |
| `1` | Chỉ lấy lịch sử rất nông, gần như snapshot của commit cần chạy | Lint, unit test hoặc build không cần lịch sử |
| Số nhỏ như `10` hoặc `20` | Lấy số lượng commit giới hạn | Test/build thông thường, nếu công cụ không cần ancestry xa |
| Số lớn hơn | Lấy thêm lịch sử commit | Phân tích thay đổi hoặc công cụ cần nhiều commit gần đây |
| `0` | Lấy toàn bộ lịch sử | Release version, changelog, `git describe`, công cụ cần merge base hoặc blame đầy đủ |

Ví dụ đặt depth mặc định cho pipeline:

```yaml
variables:
  GIT_DEPTH: "20"

lint:
  stage: test
  script:
    - ./scripts/lint.sh

unit_tests:
  stage: test
  script:
    - ./scripts/unit-tests.sh
```

Nếu một job cần full history, có thể override biến ở cấp job:

```yaml
calculate_release_version:
  stage: release
  variables:
    GIT_DEPTH: "0"
  script:
    - git fetch --tags origin
    - git rev-parse --is-shallow-repository
    - git describe --tags --abbrev=0 "$CI_COMMIT_SHA"
    - ./scripts/calculate-version.sh
```

Biến ở cấp job có thể ghi đè biến mặc định của pipeline. Nhờ vậy, các job lint/test vẫn checkout nông, còn job tính version có đầy đủ lịch sử. `GIT_DEPTH` cũng có thể được đặt trong cấu hình CI/CD của project; hãy kiểm tra giá trị hiệu lực khi kết quả checkout không như mong đợi.

## 3. Lợi ích và chi phí của shallow clone

Shallow clone thường giảm:

- Dữ liệu Git cần truyền từ remote về Runner.
- Thời gian checkout trước khi script bắt đầu.
- Dung lượng `.git` trong workspace tạm.
- I/O và thời gian khởi tạo trên Runner có disk hoặc network hạn chế.

Điều này hữu ích khi pipeline có nhiều job lặp lại việc checkout cùng repository. Tuy nhiên, mức tiết kiệm phụ thuộc kích thước repository, số lượng object, packfile, mạng và cache của Runner. Repository có ít commit hoặc file history lớn vẫn có thể cần thời gian tải đáng kể.

Shallow clone có chi phí chức năng:

- Không nhìn thấy commit cha nằm ngoài ranh giới shallow.
- `git describe` có thể không tìm được tag gần nhất trong lịch sử bị cắt.
- Changelog dựa trên tag trước có thể thiếu commit.
- `git merge-base` có thể không tìm được tổ tiên chung nếu commit cần thiết chưa được fetch.
- Công cụ phân tích blame có thể báo thiếu lịch sử hoặc tạo kết quả không đầy đủ.
- Bộ tính version dựa trên commit count hoặc ancestry có thể tính sai.

Không nên tối ưu checkout bằng depth nhỏ hơn yêu cầu của công cụ. Một pipeline nhanh nhưng tạo sai version release hoặc bỏ sót commit trong changelog sẽ gây chi phí khắc phục lớn hơn thời gian checkout tiết kiệm được.

## 4. Phân biệt commit history và tag refs

Commit history và tag refs có liên quan nhưng là hai phần khác nhau:

- **Commit history:** chuỗi commit và quan hệ cha/con để Git đi ngược từ commit hiện tại.
- **Tag refs:** các tên như `v1.2.0` trỏ tới commit/object cụ thể.

Job có thể có commit hiện tại nhưng không có tag trước đó trong local repository. Khi đó `git tag --list` có thể không hiển thị tag mong muốn hoặc `git describe` không tìm thấy mốc version.

Để lấy tag refs từ remote, có thể chạy:

```bash
git fetch --tags origin
git tag --list --sort=-version:refname | head -n 10
```

`git fetch --tags` yêu cầu Git fetch tag refs từ remote `origin`. Tuy nhiên, chỉ lấy tag refs không đồng nghĩa với việc toàn bộ commit ancestry đã có sẵn. Nếu tag cần thiết trỏ tới commit nằm ngoài shallow boundary, các lệnh cần lịch sử từ tag tới commit hiện tại vẫn có thể thiếu dữ liệu.

Với công cụ release cần xác định tag trước đó một cách tin cậy, hãy dùng `GIT_DEPTH: "0"` và fetch tag refs. Cần bảo đảm tag release được đẩy lên remote và không bị xóa/di chuyển tùy tiện.

## 5. `git describe` và tag gần nhất

`git describe` tạo một tên mô tả commit dựa trên tag gần nhất có thể đi tới từ commit đó. Ví dụ:

```bash
git describe --tags --always
```

Kết quả có thể là `v2.3.0-5-g1a2b3c4`, nghĩa là commit hiện tại cách tag `v2.3.0` năm commit và có short SHA tương ứng. Công cụ có thể dùng chuỗi này để hiển thị build version.

Mặc định `git describe` ưu tiên annotated tag; tùy chọn `--tags` cho phép xét cả lightweight tag. Nếu repository dùng lightweight tag và quên `--tags`, kết quả có thể không như mong đợi.

Trong shallow clone, tag gần nhất có thể nằm ngoài lịch sử đã fetch. Khi đó `git describe` có thể trả về SHA với `--always`, hoặc báo không tìm thấy tên tag nếu không có fallback. Không nên dùng fallback SHA như một release version chính thức nếu quy ước phát hành yêu cầu semantic version.

Ví dụ kiểm tra release tag:

```bash
git describe --tags --abbrev=0 "$CI_COMMIT_SHA"
```

Lệnh trên tìm tag gần nhất có thể đi tới từ commit được chỉ định. Nó cần tag refs và ancestry đủ để đi tới tag đó. Với job phát hành, hãy checkout full history và xác minh kết quả trước khi đóng gói hoặc publish.

## 6. Công cụ phiên bản cần lịch sử Git như thế nào?

Không phải công cụ nào cũng cần full history. Yêu cầu phụ thuộc cách công cụ tính toán:

| Công cụ/tác vụ | Thông tin Git cần | Ảnh hưởng của shallow clone |
| --- | --- | --- |
| Compile/build thông thường | Source code tại commit hiện tại | Thường không cần lịch sử sâu |
| Unit test/lint | Source code và cấu hình hiện tại | Thường chạy tốt với depth nhỏ |
| `git describe` | Tag gần nhất và commit ancestry | Có thể thiếu tag hoặc ancestry |
| Semantic version từ tag | Tag trước, commit sau tag và thứ tự lịch sử | Có thể tính version sai hoặc không tìm được release trước |
| Changelog theo release | Danh sách commit giữa hai tag | Có thể bỏ sót commit ngoài depth |
| `git log`/`git rev-list --count` | Các commit trong khoảng cần phân tích | Số commit bị giới hạn bởi shallow boundary |
| `git merge-base` | Tổ tiên chung của hai nhánh/commit | Có thể không tìm thấy merge base |
| `git blame`/SCM analysis | Lịch sử thay đổi của dòng code | Kết quả blame có thể không đầy đủ |
| `git bisect` | Dải commit đủ để tìm commit gây lỗi | Không thể duyệt commit bị thiếu |
| SonarQube SCM blame | Lịch sử SCM phù hợp với phạm vi phân tích | Phân tích blame có thể bị cảnh báo/thiếu dữ liệu |

Hãy đọc yêu cầu của phiên bản công cụ đang dùng. Một số công cụ cho phép cấu hình shallow history hoặc giới hạn phạm vi phân tích; số khác yêu cầu repository đầy đủ. Không giả định mọi công cụ có tên “version” đều cần full clone, cũng không giả định shallow clone luôn tương thích.

## 7. Semantic versioning và release automation

Các công cụ release thường xác định version tiếp theo dựa trên tag gần nhất và các commit kể từ tag đó. Ví dụ, công cụ có thể đọc commit message theo quy ước Conventional Commits để quyết định tăng major, minor hay patch.

Nếu job chỉ nhìn thấy 20 commit gần nhất nhưng tag release gần nhất cách đó 80 commit, công cụ có thể:

- Không tìm được tag gốc để tính khoảng commit.
- Bỏ qua commit cũ hơn giới hạn depth.
- Đưa ra changelog thiếu nội dung.
- Tính version tiếp theo không đúng với lịch sử release.

Vì vậy, job release nên có lịch sử và tag đầy đủ. Ví dụ:

```yaml
release:
  stage: release
  image: node:22-alpine
  variables:
    GIT_DEPTH: "0"
  script:
    - git fetch --tags origin
    - git tag --list --sort=-version:refname | head -n 10
    - npm ci
    - npx semantic-release
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

Ví dụ giả định project đã cấu hình semantic-release và quyền publish/tag phù hợp. Công cụ release có thể tạo tag mới; chỉ chạy ở ref được phép và không cấp credential publish cho job merge request không tin cậy.

## 8. Tạo changelog từ tag và commit

Changelog thường so sánh hai mốc release. Ví dụ:

```bash
PREVIOUS_TAG="$(git describe --tags --abbrev=0 "$CI_COMMIT_BEFORE_SHA")"
git log --pretty=format:'- %s (%h)' "${PREVIOUS_TAG}..${CI_COMMIT_SHA}"
```

Đoạn lệnh minh họa cách lấy tag gần nhất có thể đi tới từ commit trước và liệt kê commit sau tag tới commit hiện tại. Trong pipeline thực tế, cần xử lý trường hợp `CI_COMMIT_BEFORE_SHA` rỗng hoặc là SHA toàn số 0, ví dụ pipeline đầu tiên của branch, tag pipeline hoặc pipeline được tạo từ nguồn khác. Có thể dùng tag release gần nhất trên default branch làm mốc theo chính sách dự án.

Nếu không biết tag gần nhất, hãy dừng job với thông báo rõ ràng hoặc áp dụng quy tắc bootstrap được định nghĩa trước. Không tự tạo changelog rỗng và phát hành như thể đã phân tích đầy đủ.

## 9. Merge base và so sánh nhánh

Một số job cần xác định commit chung gần nhất giữa nhánh nguồn và nhánh đích. Lệnh `git merge-base` tìm commit tổ tiên chung của hai commit.

Ví dụ trong merge request pipeline:

```bash
if [ -n "${CI_MERGE_REQUEST_DIFF_BASE_SHA:-}" ]; then
  git cat-file -e "${CI_MERGE_REQUEST_DIFF_BASE_SHA}^{commit}"
  git diff --name-only \
    "$CI_MERGE_REQUEST_DIFF_BASE_SHA" \
    "$CI_COMMIT_SHA"
fi
```

`CI_MERGE_REQUEST_DIFF_BASE_SHA` là mốc base của diff merge request. `git cat-file -e` xác minh object commit có trong local repository trước khi so sánh. Nếu object không tồn tại do shallow boundary, job cần fetch/deepen lịch sử hoặc dùng full history theo yêu cầu.

Nếu script tự tính merge base bằng `git merge-base`, cần bảo đảm cả hai nhánh/commit liên quan đều đã được fetch và tổ tiên chung nằm trong repository. Chỉ fetch commit head của nhánh nguồn có thể không đủ.

## 10. Tag pipeline và `CI_COMMIT_TAG`

Khi pipeline được tạo từ Git tag, GitLab cung cấp biến `CI_COMMIT_TAG` chứa tên tag. Biến `CI_COMMIT_SHA` trỏ tới commit mà tag pipeline đang build.

Ví dụ:

```yaml
package_release:
  stage: package
  variables:
    GIT_DEPTH: "0"
  script:
    - test -n "$CI_COMMIT_TAG"
    - git fetch --tags origin
    - git tag --points-at "$CI_COMMIT_SHA"
    - ./scripts/package.sh "$CI_COMMIT_TAG"
  rules:
    - if: '$CI_COMMIT_TAG'
```

Job này chỉ chạy trong tag pipeline. `git tag --points-at` liệt kê tag trỏ chính xác tới commit hiện tại. Nếu repository có nhiều tag cùng trỏ tới một commit, script cần áp dụng quy tắc chọn tag rõ ràng.

Không suy ra tag release từ tên branch. Tag và branch là hai loại ref khác nhau, có quy tắc bảo vệ và vòng đời riêng. Nếu pipeline cần xác minh chữ ký tag, hãy fetch tag, kiểm tra tag object và xác minh chữ ký theo trust store/key policy của tổ chức.

## 11. Khi nào chỉ cần fetch thêm tag, khi nào cần full history?

Chọn biện pháp nhỏ nhất đáp ứng yêu cầu:

| Nhu cầu | Cách xử lý gợi ý |
| --- | --- |
| Job chỉ build/test source hiện tại | Giữ `GIT_DEPTH` nhỏ |
| Job cần liệt kê tag hiện có nhưng không đi ngược lịch sử | `git fetch --tags origin`; xác minh tag cần thiết có mặt |
| `git describe` cần tag trước đó và ancestry đầy đủ | Dùng `GIT_DEPTH: "0"`, fetch tags |
| Changelog/semantic version dựa trên toàn bộ commit kể từ release trước | Dùng full history và tag refs |
| Job cần merge base nằm ngoài depth | Fetch đủ hai ref và deepen/unshallow, hoặc dùng full history |
| Công cụ SCM yêu cầu blame đầy đủ | Dùng full history theo hướng dẫn công cụ |

Fetch tag refs không phải lúc nào cũng thay thế full history. Ngược lại, nếu công cụ chỉ cần một tag đã biết và commit target nằm trong shallow boundary, có thể chỉ cần fetch tag đó. Hãy xác minh bằng lệnh Git thay vì đoán từ việc pipeline đã checkout thành công.

## 12. Mở rộng shallow repository trong script

Nếu không thể cấu hình `GIT_DEPTH` ở cấp job, có thể mở rộng shallow repository trong script sau khi Runner checkout. Ví dụ:

```bash
if [ "$(git rev-parse --is-shallow-repository)" = "true" ]; then
  git fetch --unshallow --tags origin
else
  git fetch --tags origin
fi
```

`git fetch --unshallow` yêu cầu remote cung cấp phần lịch sử còn thiếu và chuyển repository khỏi trạng thái shallow. Cách này cần remote `origin` truy cập được, credential fetch hợp lệ và server cho phép tải lịch sử. Nó cũng làm job tải thêm dữ liệu trong lúc script đang chạy.

Với release job quan trọng, nên đặt `GIT_DEPTH: "0"` trước bước checkout để Runner lấy đúng lịch sử ngay từ đầu. Mở rộng trong script phù hợp hơn cho job có logic tự kiểm tra depth hoặc khi cần khôi phục một trường hợp đặc biệt.

## 13. Kiểm tra repository trong job

Trước khi gọi công cụ versioning, có thể thêm bước chẩn đoán:

```bash
echo "Commit: $(git rev-parse HEAD)"
echo "Shallow: $(git rev-parse --is-shallow-repository)"
echo "Recent commits:"
git log -5 --oneline --decorate
echo "Available tags:"
git tag --list --sort=-version:refname | head -n 10
```

Nếu cần một tag cụ thể:

```bash
git show-ref --verify "refs/tags/v2.3.0"
git cat-file -e "v2.3.0^{commit}"
```

Hai lệnh kiểm tra tag ref và commit mà tag trỏ tới. Nếu tag là annotated tag, ref trỏ tới tag object, còn `^{commit}` yêu cầu Git peel tag tới commit đích.

Không in toàn bộ lịch sử hoặc toàn bộ tag ra log production nếu repository rất lớn; chỉ ghi thông tin cần thiết để chẩn đoán. Log cũng không nên chứa URL remote có credential hoặc token nhúng trong đó.

## 14. Kết hợp `GIT_DEPTH` với `GIT_STRATEGY`

`GIT_STRATEGY` điều khiển cách Runner lấy source code; `GIT_DEPTH` điều khiển độ sâu lịch sử. Hai biến có mục tiêu khác nhau:

| Biến | Giá trị thường gặp | Ý nghĩa |
| --- | --- | --- |
| `GIT_STRATEGY` | `clone` | Tạo working copy mới trước khi chạy job |
| `GIT_STRATEGY` | `fetch` | Tái sử dụng working copy và fetch thay đổi; thường nhanh hơn khi workspace có thể dùng lại |
| `GIT_STRATEGY` | `none` | Bỏ qua thao tác Git checkout của Runner; job tự chịu trách nhiệm về source |
| `GIT_DEPTH` | `1`, `20`, `0` | Độ sâu lịch sử Git được lấy |

Ví dụ:

```yaml
release_history:
  stage: release
  variables:
    GIT_STRATEGY: "clone"
    GIT_DEPTH: "0"
  script:
    - git fetch --tags origin
    - ./scripts/create-release-notes.sh
```

`clone` có thể hữu ích nếu muốn đảm bảo working copy mới và tránh trạng thái shallow cũ được tái sử dụng. Đổi lại, nó luôn tạo working copy mới nên có thể tốn thời gian và dữ liệu hơn `fetch`. Trong nhiều trường hợp, chỉ cần `GIT_DEPTH: "0"` là đủ; hãy dùng `clone` khi có lý do liên quan tới trạng thái workspace hoặc cách Runner fetch.

`GIT_STRATEGY: none` không phù hợp với job cần lịch sử Git trừ khi script tự chuẩn bị repository đầy đủ và xác minh nguồn dữ liệu. Không dùng `none` để tối ưu thời gian rồi giả định `git describe` vẫn hoạt động.

## 15. Submodule có depth riêng

Nếu repository dùng Git submodule, độ sâu của submodule có thể được điều khiển bằng `GIT_SUBMODULE_DEPTH`. Không nên giả định `GIT_DEPTH` luôn đặt đúng độ sâu cho tất cả repository con.

Ví dụ:

```yaml
variables:
  GIT_DEPTH: "20"
  GIT_SUBMODULE_STRATEGY: recursive
  GIT_SUBMODULE_DEPTH: "5"
```

`GIT_SUBMODULE_STRATEGY` quyết định Runner có fetch submodule hay không và có đệ quy qua submodule lồng nhau không. Nếu công cụ versioning cần lịch sử hoặc tag của submodule, hãy kiểm tra depth và tag refs trong từng submodule riêng. Nếu submodule chỉ được dùng như source snapshot, depth nhỏ thường đủ.

## 16. Tác động tới SonarQube và phân tích SCM

Một số công cụ phân tích mã nguồn dùng Git history để xác định blame, tác giả và thay đổi liên quan tới từng dòng. SonarQube có thể cảnh báo khi checkout shallow vì không thể lấy đủ SCM blame. Điều này có thể làm thiếu thông tin cho tính năng phân tích hoặc báo cáo thay đổi.

Nếu scanner yêu cầu full clone, hãy cấu hình riêng job scan:

```yaml
sonarqube_scan:
  stage: analyze
  variables:
    GIT_DEPTH: "0"
  script:
    - ./mvnw --batch-mode verify sonar:sonar
```

Hãy đối chiếu yêu cầu của phiên bản SonarScanner/SonarQube và cấu hình SCM exclusion. Không phải mọi phân tích đều cần toàn bộ history, nhưng nếu scanner báo shallow clone hoặc thiếu blame, tăng depth theo hướng dẫn chính thức của phiên bản đang sử dụng.

## 17. Tổ chức depth theo từng loại job

Một pipeline có thể áp dụng chiến lược hỗn hợp:

```yaml
variables:
  GIT_DEPTH: "20"

stages:
  - verify
  - analyze
  - release

lint:
  stage: verify
  script:
    - ./scripts/lint.sh

unit_tests:
  stage: verify
  script:
    - ./scripts/test.sh

sonarqube_scan:
  stage: analyze
  variables:
    GIT_DEPTH: "0"
  script:
    - ./scripts/sonar-scan.sh

release_notes:
  stage: release
  variables:
    GIT_DEPTH: "0"
  script:
    - git fetch --tags origin
    - ./scripts/generate-changelog.sh
```

Lint và unit test dùng depth nhỏ vì chỉ cần source hiện tại. Sonar scan và release notes dùng full history vì cần thông tin SCM. Cách chia này cân bằng thời gian checkout với yêu cầu chính xác của từng công cụ.

Nếu nhiều job cần full history, cân nhắc một job chuẩn bị metadata (ví dụ changelog hoặc version manifest) rồi truyền kết quả qua artifact. Tuy nhiên, không nên truyền một kết quả version đã tính từ shallow history sai; job tạo metadata vẫn cần đủ lịch sử và tag.

## 18. Các lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `git describe` không tìm thấy tag | Tag refs chưa được fetch hoặc tag nằm ngoài shallow history | `git fetch --tags origin`; dùng `GIT_DEPTH: "0"` nếu cần ancestry |
| Changelog thiếu commit | Depth nhỏ hơn khoảng giữa hai release | Tăng depth đủ lớn hoặc dùng full history |
| Semantic version không tăng đúng | Công cụ không thấy tag trước hoặc commit liên quan | Checkout full history, fetch tags và xác minh mốc release |
| `git merge-base` không tìm thấy kết quả | Thiếu commit của nhánh nguồn/đích hoặc shallow boundary cắt mất ancestor | Fetch cả hai ref và deepen/unshallow |
| SonarQube cảnh báo shallow clone | Scanner không có đủ SCM history/blame | Dùng `GIT_DEPTH: "0"` cho job scan nếu phiên bản yêu cầu |
| `git log --since` cho kết quả thiếu | Lịch sử bị giới hạn bởi depth | Tăng depth theo khoảng thời gian cần phân tích hoặc dùng full history |
| Tag pipeline không thấy tag | Tag ref không có trong local repository hoặc remote fetch bị hạn chế | Fetch tag, kiểm tra `git show-ref` và quyền truy cập remote |
| Release job chạy lâu hơn sau khi đặt depth 0 | Full history tải nhiều object hơn | Chỉ đặt full depth ở job cần thiết; tối ưu network/cache và repository size |
| Submodule thiếu lịch sử | `GIT_SUBMODULE_DEPTH` quá nhỏ hoặc strategy chưa phù hợp | Cấu hình depth và strategy riêng cho submodule |
| `git fetch --unshallow` thất bại | Repository không shallow, remote không truy cập được hoặc server không cung cấp history | Kiểm tra `git rev-parse --is-shallow-repository`, remote và quyền fetch |

## 19. Quy trình lựa chọn `GIT_DEPTH`

Khi thiết kế pipeline, có thể thực hiện theo trình tự:

1. Liệt kê các job và công cụ chạy trong từng job.
2. Xác định công cụ chỉ cần source hiện tại hay cần tag, commit ancestry, merge base, blame hoặc changelog.
3. Đọc yêu cầu history của đúng phiên bản công cụ.
4. Đặt depth nhỏ cho job không cần lịch sử; dùng `0` cho job cần full history.
5. Với job phụ thuộc tag, fetch tag refs rõ ràng và xác minh tag cần thiết.
6. Thêm bước chẩn đoán `git rev-parse --is-shallow-repository`, tag và commit khi cần.
7. Kiểm tra kết quả version/changelog trên tag pipeline và merge request pipeline.
8. Theo dõi thời gian checkout và điều chỉnh depth sau khi đã xác nhận tính chính xác.

Không tăng depth theo cảm tính nếu lỗi thực chất do tag chưa được fetch. Cũng không chỉ fetch tag nếu công cụ cần commit ancestry bị cắt. Hãy xác định phần dữ liệu Git còn thiếu trước khi chọn biện pháp.

## 20. Tình huống tự kiểm tra

**Tình huống 1:** Job lint chỉ cần source code của commit hiện tại. Có cần đặt `GIT_DEPTH: "0"` không?

**Trả lời:** Thường không. Có thể dùng depth nhỏ để giảm thời gian checkout và dữ liệu tải về, miễn script và công cụ không cần history.

**Tình huống 2:** Job release dùng `git describe --tags` nhưng không tìm thấy tag trước đó dù commit hiện tại đã checkout thành công. Cần kiểm tra gì?

**Trả lời:** Kiểm tra tag refs bằng `git tag --list`, fetch tags bằng `git fetch --tags origin`, và kiểm tra repository có shallow bằng `git rev-parse --is-shallow-repository`. Nếu tag nằm ngoài shallow history, dùng `GIT_DEPTH: "0"`.

**Tình huống 3:** Vì sao `git fetch --tags` chưa chắc giải quyết được mọi lỗi do shallow clone?

**Trả lời:** Fetch tag refs chỉ lấy tên tag và object liên quan; shallow boundary vẫn có thể cắt mất commit ancestry cần thiết để đi từ commit hiện tại tới tag hoặc merge base. Công cụ cần full ancestry thì phải fetch thêm lịch sử hoặc dùng full clone.

**Tình huống 4:** Một pipeline có lint, unit test, SonarQube scan và release changelog. Nên đặt depth thế nào?

**Trả lời:** Lint/unit test có thể dùng depth nhỏ. SonarQube scan và release changelog cần theo yêu cầu SCM/tag của công cụ; nếu cần full history thì override `GIT_DEPTH: "0"` ở hai job đó.

**Tình huống 5:** Sau khi đặt `GIT_DEPTH: "0"`, release job vẫn không tìm thấy tag. Những nguyên nhân nào cần xem xét?

**Trả lời:** Kiểm tra tag đã được push lên remote chưa, job có fetch tag refs không, remote `origin` và quyền truy cập có đúng không, tag có trỏ tới commit liên quan không và script có lọc sai pattern tag không.

## Kết luận

`GIT_DEPTH` kiểm soát lượng lịch sử Git mà GitLab Runner lấy về. Depth nhỏ giúp job build/test giảm thời gian checkout và dữ liệu truyền tải; `GIT_DEPTH: "0"` cung cấp full history cho công cụ cần tag, ancestry, merge base, blame, semantic version hoặc changelog. Tag refs và commit history là hai phần khác nhau: `git fetch --tags` giúp lấy tag, nhưng không phải lúc nào cũng khôi phục ancestry đã bị cắt bởi shallow boundary. Hãy đặt depth theo từng job, xác minh trạng thái shallow và tag trong pipeline, rồi cân bằng hiệu năng với độ chính xác của công cụ phiên bản.
