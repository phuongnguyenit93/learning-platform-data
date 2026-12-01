# Cho phép truy cập liên project và kiểm soát danh sách được cấp quyền

Trong một quy trình CI/CD, một project có thể cần đọc mã nguồn, tải artifact hoặc lấy package từ một project khác. Ví dụ, project ứng dụng cần dùng thư viện cấu hình dùng chung; project triển khai cần tải artifact do project build tạo ra; hoặc pipeline của một repository cần gọi API của repository quản lý release.

GitLab cung cấp `CI_JOB_TOKEN` để job xác thực với một số tài nguyên GitLab. Khi truy cập liên project, project đích kiểm soát những project hoặc group nào được phép dùng job token của chúng thông qua **CI/CD job token allowlist**. Việc cấp quyền phải kết hợp danh sách cho phép, quyền của người khởi chạy pipeline và quyền của token đối với endpoint cụ thể.

Trong module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, người học thiết kế pipeline để build, kiểm thử, đóng gói và triển khai phần mềm an toàn. Bài này tập trung vào việc mở quyền truy cập giữa các project, quản lý allowlist, giới hạn endpoint bằng fine-grained permissions và theo dõi các lần xác thực.

## 1. Mô hình truy cập giữa project nguồn và project đích

Giả sử có hai project:

- **Project A – `apps/storefront`:** chứa ứng dụng và chạy pipeline.
- **Project B – `platform/shared-assets`:** chứa thư viện cấu hình hoặc artifact mà ứng dụng cần sử dụng.

Khi một job trong Project A dùng `CI_JOB_TOKEN` để đọc tài nguyên của Project B, Project B là **project đích**. Project A là **project nguồn** tạo ra token.

Điều cần nhớ là allowlist được cấu hình ở project đích. Nếu A cần truy cập B, hãy thêm A vào allowlist của B. Thêm B vào allowlist của A không mở quyền truy cập theo chiều ngược lại.

```mermaid
flowchart LR
  A["Project A: storefront"] -->|"Pipeline tạo CI_JOB_TOKEN"| T["CI_JOB_TOKEN"]
  T -->|"Yêu cầu đọc tài nguyên"| B["Project B: shared-assets"]
  B --> C{"Project A có trong allowlist?"}
  C -->|Có| D{"Người chạy job có quyền?"}
  C -->|Không| X["Từ chối"]
  D -->|Có| E{"Endpoint được phép?"}
  D -->|Không| X
  E -->|Có| F["Cho phép truy cập"]
  E -->|Không| X
```

Một yêu cầu liên project chỉ thành công khi các điều kiện liên quan đều được đáp ứng:

1. Project nguồn hoặc group chứa project nguồn được liệt kê trong allowlist của project đích, trừ trường hợp tài nguyên công khai/nội bộ được cấu hình cho phép truy cập rộng hơn.
2. Người khởi chạy pipeline có quyền cần thiết cho hành động trên project đích. Với tài nguyên private hoặc tính năng giới hạn cho project members, người này phải là thành viên có vai trò đủ quyền.
3. Endpoint hoặc tính năng đang truy cập hỗ trợ xác thực bằng `CI_JOB_TOKEN`.
4. Nếu project đích dùng fine-grained permissions, entry của project nguồn phải được cấp đúng quyền cho endpoint đó.
5. Cấu hình bảo mật cấp instance, nếu có, không chặn quyền truy cập.

Allowlist xác định project nguồn nào được phép đưa job token đến project đích. Nó không tự cấp vai trò Developer, Reporter hay quyền quản trị cho thành viên của project nguồn.

## 2. CI_JOB_TOKEN hoạt động như thế nào?

Khi một job chuẩn bị chạy, GitLab tạo một token riêng và đưa token vào biến môi trường `CI_JOB_TOKEN`. Token có thời hạn trong lúc job chạy; khi job kết thúc, quyền truy cập của token bị thu hồi.

Token nhận mức truy cập tương ứng với người khởi chạy pipeline, nhưng chỉ dùng được với một tập hợp tính năng và API được GitLab hỗ trợ. Nó không tương đương Personal Access Token và không thể mặc định gọi mọi REST API hoặc GraphQL API.

Người khởi chạy job có thể là người push commit, người chạy manual job hoặc chủ sở hữu scheduled pipeline. Khi token truy cập project đích, GitLab kiểm tra quyền của người này đối với tài nguyên được yêu cầu. Vì vậy, một pipeline chạy bằng tài khoản có quyền thấp có thể không tải được tài nguyên dù project nguồn đã được thêm vào allowlist.

Ví dụ, người khởi chạy có quyền Reporter ở Project B có thể tải một số artifact được phép đọc. Nếu job cần thực hiện hành động yêu cầu Developer hoặc Maintainer, allowlist không thể nâng quyền của người đó lên mức cao hơn.

Các đặc điểm quan trọng:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| Thời hạn | Token chỉ hợp lệ khi job đang chạy. |
| Danh tính quyền | Quyền dựa trên người khởi chạy pipeline. |
| Phạm vi tài nguyên | Chỉ các tính năng và endpoint được GitLab hỗ trợ. |
| Truy cập liên project | Project nguồn phải nằm trong allowlist của project đích nếu tài nguyên yêu cầu giới hạn này. |
| GraphQL | Không dùng `CI_JOB_TOKEN` để xác thực GraphQL request. |
| Hết hạn | Không lưu token để dùng lại sau khi job hoàn tất. |

## 3. Cấu hình CI/CD job token allowlist

Mỗi project có allowlist riêng. Theo mặc định, allowlist của project chỉ chứa chính project đó. Khi cần cho một project khác truy cập, người có quyền quản lý project đích thêm project nguồn hoặc group nguồn vào danh sách.

Thực hiện trên **project đích**:

1. Mở project cần chia sẻ tài nguyên.
2. Chọn **Settings > CI/CD**.
3. Mở phần **Job token permissions**.
4. Trong mục **CI/CD job token allowlist**, chọn **Add**.
5. Chọn **Group or project**.
6. Nhập đường dẫn đầy đủ của group hoặc project nguồn, ví dụ `apps/storefront`.
7. Xác nhận thêm vào allowlist.

Người cấu hình cần có vai trò Maintainer hoặc Owner trên project đích. Với project nguồn private hoặc internal, người thực hiện thao tác cũng cần có quyền truy cập phù hợp ở project nguồn.

Trên GitLab Self-Managed và GitLab Dedicated, quản trị viên instance có thể áp dụng chính sách bắt buộc dùng allowlist cho tất cả project. Tùy cấu hình instance, mục cho phép mọi group/project truy cập có thể không xuất hiện. Không tắt allowlist chỉ để khắc phục lỗi truy cập; cách này mở rộng phạm vi token và làm giảm khả năng giới hạn pipeline nguồn.

Ví dụ: nếu pipeline trong `apps/storefront` cần tải artifact từ `platform/shared-assets`, mở Settings của `platform/shared-assets` và thêm `apps/storefront` vào allowlist.

Sau khi cấu hình, job của project nguồn có thể dùng token để xác thực với các tài nguyên được phép của project đích. Hãy thử đúng thao tác cần dùng, chẳng hạn tải artifact hoặc đọc repository, để xác nhận quyền đã khớp.

### Thêm project hay thêm group?

Có thể thêm một project cụ thể hoặc cả group:

| Lựa chọn | Phạm vi được phép | Khi nên dùng |
| --- | --- | --- |
| Project | Chỉ pipeline từ project được chỉ định | Một ứng dụng hoặc một repository cụ thể cần truy cập. |
| Group | Tất cả project trong group và các subgroup ở mọi cấp | Nhiều project trong một nhóm sản phẩm cần cùng truy cập tài nguyên. |

Khi thêm group, phạm vi bao gồm cả project được tạo trong group hoặc subgroup đó sau này. GitLab kiểm tra quan hệ group tại thời điểm token được sử dụng. Vì vậy, thêm một group lớn có thể mở quyền cho những repository mới mà người cấu hình chưa xem xét.

GitLab hiện giới hạn tối đa 200 group entries và 200 project entries trong allowlist; hai giới hạn được tính riêng. Nếu danh sách gần đạt giới hạn, xem lại các entry trùng lặp hoặc cân nhắc cấu trúc group phù hợp.

Ưu tiên thêm đúng project nguồn cần thiết. Chỉ thêm cả group khi tất cả project trong phạm vi đó thực sự được tin cậy và có nhu cầu truy cập.

## 4. Allowlist không thay thế quyền của người khởi chạy

Có hai lớp kiểm soát độc lập:

- **Allowlist:** xác định pipeline từ project/group nào có thể dùng job token để yêu cầu tài nguyên của project đích.
- **Quyền của người khởi chạy:** xác định người khởi chạy pipeline có quyền thực hiện hành động trên tài nguyên đích hay không. Với project private hoặc tính năng chỉ dành cho members, người này cần là thành viên có vai trò phù hợp.

Ví dụ:

- Project A đã nằm trong allowlist của Project B.
- Người X chạy pipeline ở Project A.
- Người X không phải thành viên của Project B.

Với tài nguyên private hoặc tính năng chỉ dành cho project members, allowlist đã khớp nhưng yêu cầu vẫn bị từ chối vì người X không có quyền trên Project B. Tài nguyên public có thể có quy tắc visibility khác như phần sau trình bày.

Nếu người X là Reporter của Project B và job chỉ cần tải artifact được Reporter phép đọc, yêu cầu có thể thành công. Nếu job cần ghi vào repository, người X phải có quyền ghi phù hợp và các cài đặt cho phép job token push cũng phải được bật.

Khi xử lý lỗi quyền, kiểm tra cả project nguồn, project đích và danh tính người khởi chạy pipeline. Đừng chỉ kiểm tra allowlist.

## 5. Giới hạn quyền theo endpoint bằng fine-grained permissions

Allowlist truyền thống xác định project hoặc group nào được phép truy cập project đích. **Fine-grained permissions** bổ sung lớp kiểm soát theo endpoint REST API, giúp giới hạn token chỉ đọc hoặc thực hiện những nhóm hành động cụ thể.

Fine-grained permissions cho CI/CD job token:

- Có trên GitLab.com, GitLab Self-Managed và GitLab Dedicated.
- Thuộc các tier Free, Premium và Ultimate.
- Được giới thiệu dưới dạng experiment ở GitLab 17.10, chuyển sang beta ở 18.0 và Generally Available từ GitLab 18.3.

Để cấu hình, cần có vai trò Maintainer hoặc Owner trên project đích và bật sử dụng fine-grained permissions cho project:

1. Mở **Settings > CI/CD > Job token permissions** của project đích.
2. Bật sử dụng fine-grained permissions nếu project đang tắt.
3. Trong **CI/CD job token allowlist**, chọn **Add** hoặc mở entry cần cấu hình.
4. Chọn project hoặc group nguồn.
5. Chọn **Fine-grained permissions**.
6. Cấp quyền cho những API endpoint cần thiết.
7. Lưu cấu hình.

Một số quyền thường gặp:

| Permission | Phạm vi sử dụng |
| --- | --- |
| `READ_REPOSITORIES` | Đọc repository, branch, tag, commit và raw file qua các endpoint được hỗ trợ. |
| `READ_JOBS` | Xem job và tải artifact qua các endpoint được hỗ trợ. |
| `READ_PACKAGES` | Đọc package và tải package file. |
| `READ_MERGE_REQUESTS` | Đọc merge request và notes. |
| `READ_PIPELINES` | Đọc thông tin pipeline và bridge jobs. |
| `READ_RELEASES` | Đọc release và release assets. |
| `READ_ENVIRONMENTS` | Đọc environment. |
| `READ_DEPLOYMENTS` | Đọc deployment. |
| `ADMIN_PACKAGES` | Thực hiện các thao tác quản trị package được liệt kê trong tài liệu, như tạo, cập nhật hoặc xóa package. |
| `ADMIN_RELEASES` | Tạo, cập nhật hoặc xóa release và release links qua endpoint được hỗ trợ. |

Tên quyền và danh sách endpoint có thể thay đổi theo phiên bản GitLab. Hãy xem danh sách endpoint chính thức trước khi cấp quyền.

Ví dụ: pipeline của Project A chỉ cần tải artifact từ Project B. Entry của A trong allowlist của B có thể được cấp `READ_JOBS`. Nếu job còn cần đọc repository file, cấp thêm `READ_REPOSITORIES` khi endpoint cần dùng được tài liệu liệt kê trong nhóm này.

Fine-grained permissions chỉ áp dụng cho những endpoint đã được GitLab hỗ trợ và liệt kê. Tài liệu GitLab cũng có danh sách endpoint không có fine-grained permission; các endpoint đó không bị giới hạn bởi quyền fine-grained trong entry. Vì vậy, hãy kiểm tra danh sách này khi thiết kế ranh giới bảo mật, đặc biệt với API có thao tác ghi hoặc xóa.

## 6. Dùng CI_JOB_TOKEN để gọi API project khác

Khi gọi REST API, GitLab khuyến nghị truyền token qua HTTP header `JOB-TOKEN`. Không đặt token trong query string của URL vì URL có thể xuất hiện trong log hoặc hệ thống ghi nhận request.

Ví dụ, Project A tải artifact của job `build` trong branch `main` của Project B:

```yaml
download_shared_artifact:
  stage: build
  variables:
    SHARED_PROJECT_ID: "2468"
  script:
    - 'curl --fail --location --header "JOB-TOKEN: $CI_JOB_TOKEN" "$CI_API_V4_URL/projects/$SHARED_PROJECT_ID/jobs/artifacts/main/download?job=build" --output shared-artifacts.zip'
    - unzip shared-artifacts.zip -d shared-artifacts
```

Trong ví dụ:

- `SHARED_PROJECT_ID` là ID của project đích, được khai báo trong project hoặc group variables phù hợp.
- `CI_API_V4_URL` là URL gốc của REST API.
- `CI_JOB_TOKEN` được tạo riêng cho job.
- Endpoint tải artifact cần được hỗ trợ bởi CI_JOB_TOKEN; nếu project dùng fine-grained permissions, entry cần quyền `READ_JOBS`.
- Project nguồn phải được allowlist của project đích cho phép, và người khởi chạy pipeline phải có quyền tải artifact.

Không ghi token ra log và không bật shell trace khi xử lý credential. Nếu cần kiểm tra biến, chỉ kiểm tra token có tồn tại hay không, không in giá trị.

Có thể dùng cùng cách xác thực với endpoint đọc repository file, merge request, package hoặc release khi endpoint đó hỗ trợ CI_JOB_TOKEN và entry có đúng quyền fine-grained.

## 7. Tải artifact bằng needs:project

GitLab hỗ trợ `needs:project` để tải artifact từ job trong pipeline của project khác. Keyword này phù hợp khi một ứng dụng phụ thuộc vào artifact do project dùng chung tạo ra.

`needs:project` có các điều kiện đáng chú ý:

- Có trên GitLab Premium và Ultimate.
- Tải artifact từ tối đa 5 job ở các pipeline khác.
- Cần khai báo project path, job, ref và `artifacts: true`.
- Lấy artifact từ lần chạy thành công gần nhất của job được chỉ định trên ref.
- Không chờ pipeline đang chạy trên ref đó hoàn tất.
- Người chạy pipeline cần ít nhất quyền Reporter trên project/group đích, hoặc project/group đích phải có visibility công khai phù hợp.
- Khi dùng CI_JOB_TOKEN để tải artifact từ project khác, project nguồn phải nằm trong allowlist của project đích.

Ví dụ:

```yaml
use_shared_assets:
  stage: build
  needs:
    - project: platform/shared-assets
      job: publish-assets
      ref: main
      artifacts: true
  script:
    - ls -lah
    - ./scripts/build-application.sh
```

GitLab tải artifact của job `publish-assets` từ lần chạy thành công gần nhất trên branch `main` của project `platform/shared-assets` trước khi script của job hiện tại chạy.

Vì `needs:project` không chờ pipeline upstream đang chạy, có thể xảy ra tình huống ứng dụng tải artifact thành công cũ trong khi bản mới đang build. Nếu quy trình yêu cầu đúng artifact của một phiên bản cụ thể, hãy dùng ref/tag bất biến hoặc cơ chế versioning rõ ràng và bảo đảm job phát hành đã hoàn tất trước khi tải.

Không dùng `needs:project` trong cùng job với `trigger`. Không tải artifact từ job chạy song song bằng `parallel` theo cách này; kiểm tra giới hạn của keyword trước khi thiết kế dependency.

## 8. Truy cập repository khác và Git clone

Một job có thể cần clone repository private khác, chẳng hạn project chứa script triển khai hoặc cấu hình dùng chung. GitLab hỗ trợ xác thực HTTPS bằng username `gitlab-ci-token` và password là `CI_JOB_TOKEN`.

Ví dụ:

```yaml
fetch_shared_config:
  stage: prepare
  script:
    - 'git clone "https://gitlab-ci-token:$CI_JOB_TOKEN@gitlab.example.com/platform/shared-config.git"'
    - 'test -f shared-config/deploy/base.yml'
```

Project `apps/storefront` cần nằm trong allowlist của `platform/shared-config`. Người khởi chạy job phải có quyền đọc repository đích. Nếu dùng fine-grained permissions cho REST API, lưu ý rằng thao tác Git clone và endpoint REST có thể chịu các quy tắc quyền khác nhau; hãy kiểm tra hỗ trợ cụ thể của GitLab thay vì suy ra quyền clone chỉ từ một API scope.

Không bật `set -x`, không in URL chứa token và không lưu token vào file cấu hình lâu dài. Dùng Runner được cô lập phù hợp, đặc biệt khi job xử lý mã nguồn không đáng tin cậy. Token ngắn hạn vẫn có thể bị đánh cắp nếu Runner hoặc tiến trình của job bị xâm nhập.

## 9. Trường hợp project public và internal

Một số tài nguyên của project public hoặc internal có thể được truy cập bằng CI_JOB_TOKEN từ project không nằm trong allowlist, tùy visibility của tính năng và quyền người dùng.

Các tài nguyên có thể liên quan gồm:

- Repository.
- Job artifacts.
- Container registry.
- Package registry.
- Releases.
- Deployments và environments.

Project đích có thể giới hạn một số tính năng chỉ hiển thị cho project members trong **Settings > General > Visibility, project features, permissions**. Quyền tải artifact chịu cài đặt visibility của CI/CD.

Với project internal, nếu người khởi chạy job là external user, token chỉ có thể truy cập khi người đó là thành viên của project internal. Thêm project nguồn vào allowlist không làm thay đổi điều kiện thành viên này.

Với project private, thông thường cần allowlist và quyền thành viên tương ứng. Hãy kiểm tra visibility của từng tài nguyên vì quyền xem repository, artifact, package và release có thể được cấu hình khác nhau.

## 10. Cho phép job token push sang repository khác

Thông thường, CI_JOB_TOKEN dùng cho các thao tác đọc và một số API được GitLab cho phép. GitLab hiện hỗ trợ cấu hình nâng cao để job token từ project được allowlist có thể push commit sang repository của project đích.

Tính năng **Allow cross-project Git push requests from allowlisted projects** Generally Available từ GitLab 19.1. Đây là tính năng nâng cao, cần kiểm tra phiên bản instance trước khi dùng.

Để push từ Project A sang Project B, tất cả điều kiện sau phải đúng:

1. Project B bật **Allow Git push requests to the repository**.
2. Project B bật **Allow cross-project Git push requests from allowlisted projects**.
3. Job token allowlist của Project B đang được bật.
4. Project A hoặc group chứa A nằm trong allowlist của B.
5. Nếu entry dùng fine-grained permissions, quyền **Read and write for Repositories** phải được cấp; hoặc entry dùng default permissions.
6. Người khởi chạy pipeline trong Project A có ít nhất vai trò Developer trên Project B.

Sau khi cấu hình, job có thể dùng Git HTTPS để push với username `gitlab-ci-token` và password `CI_JOB_TOKEN`, theo hướng dẫn GitLab. Một điểm quan trọng: khi push thành công bằng job token, GitLab không kích hoạt pipeline mới trong project đích.

Không bật tính năng push liên project cho project được cấu hình làm pull mirror, đặc biệt khi pipeline chạy theo cập nhật mirror. Chủ sở hữu repository upstream có thể tìm cách sử dụng token của pipeline để đẩy commit vào project mirror.

Nếu nhu cầu chỉ là tải cấu hình hoặc artifact, không bật quyền push. Hãy chỉ cấp quyền ghi khi workflow thực sự cần cập nhật repository đích, chẳng hạn GitOps hoặc tự động cập nhật version file.

## 11. Theo dõi và kiểm toán truy cập

GitLab cung cấp **Job token authentication log** trong phần Job token permissions để project đích theo dõi những project khác đã dùng CI_JOB_TOKEN xác thực với project.

Cách xem:

1. Mở project đích.
2. Chọn **Settings > CI/CD**.
3. Mở **Job token permissions**.
4. Tìm mục **Authentication log**.
5. Xem danh sách project đã xác thực hoặc tải CSV để phân tích đầy đủ hơn.

Authentication log được giới thiệu từ GitLab 17.6. Giao diện hiển thị tối đa 100 sự kiện; có thể tải CSV để xem đầy đủ khi có nhiều sự kiện. Một lần xác thực mới có thể mất tối đa khoảng 5 phút mới xuất hiện.

Dùng log để:

- Xác nhận project nguồn thực sự đã truy cập project đích.
- Phát hiện project không còn nhu cầu nhưng vẫn đang dùng token.
- Kiểm tra sau khi thay đổi allowlist hoặc fine-grained permissions.
- Hỗ trợ điều tra khi xuất hiện truy cập không mong muốn.

Nên rà soát allowlist định kỳ. Khi một project chuyển nhóm, ngừng sử dụng hoặc thay đổi vai trò, cập nhật entry tương ứng để tránh giữ quyền lâu hơn nhu cầu.

## 12. Những lỗi thường gặp khi truy cập liên project

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| API trả về 401 hoặc 403 | Token hết hạn, người khởi chạy không có quyền hoặc project nguồn chưa được allowlist | Xác nhận job đang chạy, allowlist của project đích và quyền người khởi chạy. |
| Project nguồn đã có trong allowlist nhưng vẫn bị từ chối | Allowlist không cấp quyền thành viên hoặc quyền hành động | Thêm người khởi chạy vào project đích với vai trò phù hợp. |
| Tải artifact bị từ chối | Job token không có quyền đọc artifact hoặc visibility giới hạn | Kiểm tra CI/CD visibility, quyền Reporter trở lên nếu dùng `needs:project`, và `READ_JOBS` nếu fine-grained permissions được bật. |
| Clone repository private thất bại | Project nguồn không nằm trong allowlist của project đích hoặc người chạy không có quyền đọc | Kiểm tra đúng chiều allowlist và quyền đọc repository. |
| API endpoint không hoạt động dù đã cấp fine-grained permission | Endpoint không nằm trong danh sách được CI_JOB_TOKEN hỗ trợ hoặc cấp sai permission | Tra bảng endpoint và permission name trong tài liệu fine-grained permissions. |
| Token không dùng được sau khi job kết thúc | CI_JOB_TOKEN hết hạn theo vòng đời job | Tạo yêu cầu trong job mới; không lưu token để dùng lại. |
| Một project mới trong group bất ngờ có thể truy cập | Group entry bao phủ mọi subgroup và project mới trong phạm vi | Thu hẹp allowlist về từng project nếu không muốn cấp quyền cho toàn group. |
| Cross-project push bị từ chối | Thiếu một trong hai cài đặt push, allowlist hoặc quyền Developer của người chạy | Kiểm tra đầy đủ điều kiện cross-project push ở project đích. |
| Không thấy sự kiện trong Authentication log ngay lập tức | Log có độ trễ cập nhật | Chờ tối đa khoảng 5 phút rồi kiểm tra lại hoặc tải CSV. |

## 13. Ví dụ tổng hợp: ứng dụng lấy artifact từ project thư viện

Một nhóm duy trì hai project:

- `apps/storefront`: build và kiểm thử ứng dụng.
- `platform/shared-assets`: tạo artifact chứa file cấu hình và schema dùng chung.

Pipeline của storefront cần tải artifact `publish-assets` từ branch `main` của shared-assets.

**Bước 1 – Cấu hình project đích**

Trong `platform/shared-assets`, người có quyền Maintainer hoặc Owner:

- Mở Settings > CI/CD > Job token permissions.
- Thêm `apps/storefront` vào CI/CD job token allowlist.
- Nếu fine-grained permissions được bật, cấp `READ_JOBS` cho entry của storefront.
- Xác nhận người khởi chạy pipeline của storefront có quyền Reporter hoặc cao hơn trong shared-assets.

**Bước 2 – Tạo job tải artifact**

Trong `.gitlab-ci.yml` của storefront:

```yaml
stages:
  - prepare
  - build

download_shared_assets:
  stage: prepare
  needs:
    - project: platform/shared-assets
      job: publish-assets
      ref: main
      artifacts: true
  script:
    - 'test -d shared-config'
    - 'find shared-config -maxdepth 2 -type f'
  artifacts:
    paths:
      - shared-config/
    expire_in: 1 hour

build_storefront:
  stage: build
  needs:
    - job: download_shared_assets
      artifacts: true
  script:
    - ./scripts/build.sh
```

Trong ví dụ, job `download_shared_assets` tải artifact từ lần chạy thành công gần nhất của `publish-assets` trên branch `main`. Job `build_storefront` nhận artifact đã được tải trong pipeline hiện tại.

Vì `needs:project` không chờ upstream pipeline đang chạy, nhóm cần bảo đảm artifact mong muốn đã được publish trước khi storefront bắt đầu. Nếu artifact phải khớp với phiên bản release, hãy dùng tag/ref ổn định thay vì phụ thuộc vào branch thay đổi liên tục.

**Bước 3 – Xác nhận và kiểm toán**

Sau khi pipeline chạy:

- Kiểm tra log của job để xác nhận artifact đã tải.
- Kiểm tra pipeline user có quyền phù hợp trong project đích.
- Mở Authentication log của shared-assets để xác nhận storefront đã dùng CI_JOB_TOKEN.
- Nếu job nhận 403, kiểm tra allowlist, vai trò Reporter và fine-grained permission `READ_JOBS`.
- Nếu không tìm thấy artifact, xác nhận job `publish-assets` đã thành công trên ref được khai báo.

## 14. Checklist trước khi mở quyền liên project

- [ ] Xác định project nguồn tạo CI_JOB_TOKEN và project đích chứa tài nguyên.
- [ ] Cấu hình allowlist tại project đích, thêm đúng project hoặc group nguồn.
- [ ] Đánh giá phạm vi nếu thêm group vì entry bao gồm cả subgroup và project mới trong group.
- [ ] Xác nhận người khởi chạy pipeline là thành viên của project đích.
- [ ] Xác nhận vai trò của người khởi chạy đủ để thực hiện hành động cần thiết.
- [ ] Xác nhận endpoint hoặc tính năng hỗ trợ CI_JOB_TOKEN.
- [ ] Bật fine-grained permissions và chỉ cấp endpoint cần dùng khi phù hợp.
- [ ] Kiểm tra endpoint không có fine-grained permission trước khi xem đó là ranh giới bảo mật.
- [ ] Không truyền token qua URL query string, không in token ra log và không dùng token sau khi job kết thúc.
- [ ] Kiểm tra visibility của project và các tính năng như artifacts, packages hoặc repository.
- [ ] Chỉ bật cross-project Git push khi thực sự cần và đáp ứng đủ điều kiện phiên bản, cài đặt, allowlist và quyền người dùng.
- [ ] Không bật cross-project push cho project pull mirror.
- [ ] Kiểm tra Authentication log và rà soát allowlist định kỳ.

## 15. Tài liệu tham khảo

- [CI/CD job token](https://docs.gitlab.com/ci/jobs/ci_job_token/) — vòng đời token, quyền truy cập, allowlist, Git clone, REST API, cross-project push và authentication log.
- [Fine-grained permissions for CI/CD job tokens](https://docs.gitlab.com/ci/jobs/fine_grained_permissions/) — cách cấp quyền theo endpoint và danh sách API được hỗ trợ.
- [CI/CD YAML syntax reference — needs:project](https://docs.gitlab.com/ci/yaml/) — tải artifact từ project khác, tier, giới hạn và quyền người chạy pipeline.
- [Troubleshooting job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts_troubleshooting/) — kiểm tra quyền và allowlist khi tải artifact liên project thất bại.
- [CI/CD job token scope API](https://docs.gitlab.com/api/project_job_token_scopes/) — quản lý scope và allowlist bằng API.

