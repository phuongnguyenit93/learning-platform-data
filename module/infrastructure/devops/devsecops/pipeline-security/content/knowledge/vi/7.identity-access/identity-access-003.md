# Quyền đọc mã, ghi mã, công bố gói và triển khai là các quyền khác nhau

Trong module **DEVSECOPS_PIPELINE_SECURITY**, danh tính và quyền truy cập phải được thiết kế theo từng hành động trong pipeline. Đọc mã nguồn, thay đổi repository, công bố package và triển khai phần mềm là bốn năng lực khác nhau. Một job cần tải source để chạy test không cần quyền ghi repository; một job publish package không cần quyền merge mã; một job deploy không nhất thiết cần quyền ghi package hoặc thay đổi source.

Nếu dùng chung một token hoặc tài khoản có tất cả các quyền trên, bất kỳ bước nào bị xâm nhập cũng có thể trở thành đường sửa mã, thay thế package hoặc triển khai phần mềm. Phân tách quyền giúp giới hạn tác động của lỗi cấu hình, dependency độc hại, action bị chiếm quyền hoặc mã chưa tin cậy trong pull request.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt quyền đọc source, ghi source, publish package và deploy theo tài nguyên, hành động và phạm vi.
- Xác định danh tính phù hợp cho người dùng, service account và workload identity trong từng giai đoạn CI/CD.
- Áp dụng quyền tối thiểu, credential ngắn hạn, phạm vi hẹp và điều kiện cấp quyền theo môi trường.
- Tách job build, review, publish và deploy để một token không sở hữu toàn bộ chuỗi phát hành.
- Thiết kế approval, audit và quy trình thu hồi quyền để truy vết ai hoặc workload nào đã thực hiện hành động.

## 1. Bốn nhóm quyền có mục đích khác nhau

Quyền truy cập luôn gắn với một danh tính, một tài nguyên và một hành động. Tên role hoặc token chỉ là cách nền tảng biểu diễn quyết định đó. Khi thiết kế pipeline, hãy mô tả quyền bằng câu hỏi cụ thể: danh tính nào được làm gì, trên tài nguyên nào, trong điều kiện nào và trong bao lâu?

| Nhóm quyền | Hành động điển hình | Tài nguyên | Ví dụ sử dụng |
|---|---|---|---|
| Đọc mã (source read) | Clone/fetch, đọc metadata, tải source và tham chiếu commit | Repository, nhánh, tag, pull request | Job build/test cần lấy mã để biên dịch và kiểm tra. |
| Ghi mã (source write) | Push commit, tạo/cập nhật nhánh hoặc tag, sửa nội dung repository | Repository và ref cụ thể | Bot cập nhật phiên bản hoặc automation tạo thay đổi đã được kiểm soát. |
| Công bố gói (package publish) | Upload package, container image hoặc release asset; cập nhật metadata package | Package/namespace/registry cụ thể | Job publish đưa artifact đã qua gate vào registry. |
| Triển khai (deploy) | Thay đổi workload đang chạy, cấu hình runtime hoặc hạ tầng đích | Environment, cluster, project, subscription hoặc service | Job deploy đưa một digest đã xác minh tới staging hoặc production. |

Các quyền có thể liên quan nhưng không thay thế nhau. Ví dụ, đọc repository không tự cấp quyền publish package. Ghi package không tự cho phép triển khai package đó lên production. Có quyền deploy cũng không có nghĩa danh tính được phép sửa source hoặc thay thế artifact trong registry.

### Phân biệt quyền theo khả năng thực tế

- **Đọc mã** cho phép lấy dữ liệu từ repository. Tuy nhiên, nếu repository chứa mã nguồn bí mật hoặc cấu hình nhạy cảm, quyền đọc vẫn cần được giới hạn theo repository và nhóm người dùng.
- **Ghi mã** có thể thay đổi nội dung mà các job sau sẽ build. Quyền này có thể tác động đến toàn bộ người dùng phần mềm, nên cần review, bảo vệ nhánh và audit.
- **Publish package** thay đổi những gì người tiêu dùng tải về. Quyền ghi registry có thể cho phép phát hành phiên bản mới, ghi đè tag hoặc thay đổi metadata tùy hệ thống.
- **Deploy** tác động đến hệ thống đang chạy. Phạm vi quyền phải gắn với environment và tài nguyên cụ thể; production thường cần điều kiện phê duyệt và kiểm soát bổ sung.

Không gộp các quyền này thành một role chung như “CI admin” nếu công việc thực tế chỉ cần một phần nhỏ. Nếu nền tảng không cung cấp role đủ chi tiết, hãy bổ sung ranh giới bằng service account riêng, project/namespace riêng, policy ở registry hoặc cloud IAM và workflow riêng.

## 2. Danh tính con người, service account và workload identity

Pipeline có thể thực hiện hành động thay mặt con người hoặc tự động. Cần xác định rõ danh tính nào thực sự gọi API và credential được cấp từ đâu.

| Loại danh tính | Đặc điểm | Cách sử dụng phù hợp |
|---|---|---|
| Danh tính con người | Gắn với nhân viên/cộng tác viên, có MFA/SSO và vòng đời tài khoản | Review, approval, quản trị theo vai trò và thao tác khẩn cấp có kiểm soát. |
| Service account | Tài khoản không gắn trực tiếp với một người, thường dùng token/key lâu dài | Chỉ dùng khi nền tảng không hỗ trợ cơ chế liên kết danh tính; giới hạn scope, lưu trong secret manager và xoay vòng. |
| Workload identity | Danh tính được cấp cho job hoặc workload dựa trên token liên kết, thường ngắn hạn | Truy cập cloud, registry hoặc dịch vụ ngoài bằng OIDC/federation với trust policy cụ thể. |
| Ứng dụng tích hợp | GitHub App, GitLab integration hoặc ứng dụng SCM có permission riêng | Tự động hóa repository qua quyền được cấp rõ ràng và phạm vi cài đặt giới hạn. |

Không nên dùng tài khoản cá nhân của maintainer làm credential cho pipeline. Khi người đó rời tổ chức hoặc đổi vai trò, pipeline có thể bị gián đoạn; đồng thời khó xác định hành động nào do con người và hành động nào do automation thực hiện. Danh tính tự động cần có chủ sở hữu, mục đích, phạm vi, thời hạn và quy trình thu hồi riêng.

### Ưu tiên credential ngắn hạn

Token tĩnh và khóa dài hạn có thể bị sao chép, lưu trong log hoặc tồn tại lâu sau khi job kết thúc. Khi nền tảng hỗ trợ, hãy dùng OIDC hoặc cơ chế federation để job nhận credential ngắn hạn từ nhà cung cấp đích.

Trust policy của nhà cung cấp cần ràng buộc những claim có ý nghĩa, chẳng hạn:

- Issuer và audience đúng.
- Tổ chức và repository cụ thể.
- Workflow hoặc reusable workflow đã được phê duyệt.
- Ref hoặc trạng thái nhánh phù hợp.
- Environment, ví dụ `staging` hoặc `production`.
- Thời gian sống và quyền trên tài nguyên đích.

Chỉ kiểm tra tên tổ chức là quá rộng nếu nhiều repository trong tổ chức có mức độ tin cậy khác nhau. Một workflow từ repository thử nghiệm không nên nhận cùng quyền cloud với workflow phát hành production chỉ vì chúng thuộc cùng tổ chức.

## 3. Quyền đọc mã nguồn

Phần lớn job build, test, lint và scan cần quyền đọc repository. Quyền này thường đủ để checkout source và đọc metadata cần thiết. Cấp thêm quyền ghi chỉ để action checkout hoạt động là dấu hiệu cần rà soát cấu hình.

Các nguyên tắc nên áp dụng:

- Cấp quyền đọc đúng repository và đúng phạm vi ref cần thiết.
- Đặt quyền mặc định của token CI ở mức thấp nhất, sau đó khai báo quyền cho từng job.
- Với GitHub Actions, có thể dùng `contents: read` cho job checkout source; các nền tảng khác có cơ chế repository read tương đương.
- Tắt lưu credential vào cấu hình Git nếu các bước sau không cần push bằng credential đó.
- Không cấp secret hoặc quyền đọc repository khác cho job xử lý pull request từ fork.
- Dùng runner cách ly để mã được checkout không thể đọc credential còn sót lại từ job trước.
- Ghi nhận repository, commit SHA và danh tính workload trong log build để liên kết kết quả với nguồn.

Ví dụ job kiểm tra mã chỉ cần quyền đọc nội dung repository:

```yaml
permissions: {}

jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@<FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Run checks
        run: ./scripts/verify.sh
```

`<FULL_COMMIT_SHA>` là chỗ giữ chỗ cần thay bằng SHA đầy đủ đã được kiểm tra. Ví dụ không cấp quyền ghi repository, publish package hoặc deploy. Nếu script kiểm tra thực thi mã từ pull request, vẫn phải coi mã đó là không tin cậy và chạy trong runner phù hợp.

## 4. Quyền ghi mã nguồn

Ghi mã là quyền thay đổi source hoặc trạng thái repository. Một bot có thể cần quyền này để tạo pull request cập nhật dependency, sửa file version hoặc commit kết quả tự động. Tuy nhiên, bot không nên có quyền push trực tiếp vào nhánh được bảo vệ nếu mục đích công việc chỉ là đề xuất thay đổi.

Thiết kế quyền ghi an toàn:

1. Cấp quyền ghi trên repository cần thiết, không cấp toàn tổ chức nếu không có nhu cầu.
2. Giới hạn nhánh và loại ref mà automation có thể thay đổi.
3. Ưu tiên tạo pull request để con người hoặc policy tự động review thay vì push thẳng vào nhánh phát hành.
4. Bảo vệ nhánh bằng required review, CODEOWNERS, status check và hạn chế bypass.
5. Tách bot cập nhật source khỏi bot publish package và deploy.
6. Ghi audit commit, ref, actor, workflow run và lý do thay đổi.
7. Dùng token ngắn hạn và thu hồi ngay khi workflow không còn cần quyền ghi.

Ví dụ, bot cập nhật dependency có thể cần đọc repository và tạo nhánh/pull request. Bot đó không cần khóa ký hoặc quyền deploy production. Nếu nền tảng yêu cầu quyền `contents: write` để tạo commit, hãy giới hạn token ở repository tương ứng và vẫn để branch protection áp dụng cho nhánh đích.

### Quyền ghi không đồng nghĩa quyền bypass

Một số nền tảng cho phép tài khoản có quyền ghi nhưng vẫn phải tuân thủ branch protection; một số vai trò quản trị hoặc cấu hình bypass có thể vượt qua policy. Cần đánh giá cả permission của actor lẫn danh sách actor được phép bypass. Không dùng quyền admin làm giải pháp tiện lợi cho automation.

Nếu bot cần cập nhật nhánh tự động, hãy tạo luồng riêng với policy rõ ràng: loại file được phép sửa, nhánh đích, status check bắt buộc, cách review và giới hạn tốc độ. Không để nội dung tùy ý do job không tin cậy tạo ra được commit vào nhánh phát hành.

## 5. Quyền công bố package và artifact

Publish là hành động đưa một package hoặc image vào registry để các hệ thống khác tải về. Đây là quyền ghi vào chuỗi cung ứng phần mềm. Một package độc hại có thể được phân phối rộng ngay cả khi repository nguồn không bị thay đổi.

Job publish nên:

- Chạy từ revision đã được chấp nhận theo policy phát hành.
- Dùng artifact đã được build và kiểm tra trước đó, tham chiếu bằng digest bất biến.
- Xác minh provenance, chữ ký, SBOM và security gate trước khi upload.
- Có token ghi chỉ cho package hoặc namespace cần publish.
- Không có quyền ghi source repository nếu không cần thao tác đó.
- Không có quyền deploy production nếu publish chỉ đưa package vào registry.
- Ghi nhận package name, version, digest, registry, workflow identity và thời điểm publish.
- Bảo vệ quyền ghi đè/xóa version; ưu tiên registry có chính sách immutable version hoặc retention phù hợp.

### Phân biệt publish với quyền quản trị registry

Token publish nên có quyền đẩy package vào một namespace cụ thể. Quyền quản trị registry có thể bao gồm xóa package, đổi quyền, thay đổi retention hoặc quản lý namespace; các quyền này rộng hơn nhiều so với nhu cầu upload một bản phát hành.

Đối với container image, triển khai nên tham chiếu digest thay vì chỉ dùng tag có thể thay đổi như `latest`. Với package version, cần có quy tắc không ghi đè phiên bản đã phát hành hoặc một cơ chế xác minh tương đương. Nếu registry không hỗ trợ bất biến, hãy ghi digest trong manifest phát hành và xác minh lại trước khi deploy.

### Ví dụ job publish riêng

Ví dụ dưới đây minh họa job publish package sau khi security gate thành công:

```yaml
jobs:
  publish:
    needs: [build, security_gate]
    if: ${{ github.ref == 'refs/heads/main' }}
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write
    steps:
      - name: Download verified artifact
        uses: actions/download-artifact@<FULL_COMMIT_SHA>
        with:
          name: release-package
      - name: Verify digest and provenance
        run: ./trusted-tools/verify-artifact --manifest release-manifest.json
      - name: Publish package
        run: ./trusted-tools/publish-package --manifest release-manifest.json
```

Ví dụ dùng `packages: write` cho thao tác publish và `contents: read` để đọc nội dung repository khi cần. Các action và công cụ trong ví dụ phải được pin/đưa từ nguồn tin cậy. Điều kiện kiểm tra chuỗi `github.ref` chỉ là một lớp; cần xác minh nhánh được bảo vệ và policy phát hành thực tế. Token không nên được dùng để ghi source hoặc deploy production.

## 6. Quyền triển khai theo môi trường

Deploy làm thay đổi trạng thái của hệ thống đang chạy. Quyền triển khai cần giới hạn theo môi trường, project, cluster, namespace hoặc service cụ thể. Staging và production là hai miền quyền khác nhau; credential của staging không nên có khả năng thay đổi production.

Một mô hình quyền deploy tốt thường có:

- Danh tính riêng cho từng môi trường, chẳng hạn `deploy-staging` và `deploy-production`.
- Quyền chỉ trên cluster/namespace/service cần triển khai.
- Credential ngắn hạn, ưu tiên OIDC/federation.
- Trust policy ràng buộc repository, workflow, ref và environment.
- Required reviewer hoặc approval độc lập cho production.
- Chỉ deploy artifact theo digest đã qua xác minh, không build lại từ source trong job deploy.
- Audit người phê duyệt, actor thực thi, digest, environment, thời điểm và kết quả.
- Quyền rollback có phạm vi và điều kiện rõ ràng; không biến rollback thành quyền quản trị toàn bộ hệ thống.

Job deploy không cần quyền `contents: write` hoặc `packages: write` nếu chỉ kéo một digest đã có từ registry và áp dụng nó vào environment. Nếu hệ thống đích yêu cầu credential đọc registry, cấp quyền đọc đúng package/namespace; không cấp quyền ghi package chỉ vì cùng một token được dùng trong pipeline khác.

### Ví dụ deploy với environment protection và OIDC

```yaml
jobs:
  deploy_production:
    needs: [verify_release]
    environment: production
    runs-on: ubuntu-latest
    permissions:
      id-token: write
    steps:
      - name: Deploy verified digest
        run: ./trusted-tools/deploy-by-digest
```

Job này chỉ yêu cầu quyền tạo OIDC token. Cloud IAM hoặc nền tảng triển khai vẫn phải xác minh claim của token và giới hạn quyền trên tài nguyên production. `environment: production` cần được cấu hình required reviewer, branch/tag restriction và các quy tắc bảo vệ phù hợp. Việc khai báo environment trong YAML tự nó không tạo ra approval nếu môi trường đích chưa được cấu hình.

## 7. Ma trận quyền theo giai đoạn pipeline

Ma trận sau là một mẫu tham chiếu. Tùy nền tảng, một hành động có thể cần thêm quyền đọc metadata hoặc ghi trạng thái check; hãy cấp đúng quyền cần thiết sau khi xác minh yêu cầu kỹ thuật.

| Giai đoạn/job | Đọc source | Ghi source | Publish package | Deploy | Secret/credential |
|---|---:|---:|---:|---:|---|
| Pull request validation | Có, phạm vi repository | Không | Không | Không | Không có secret nhạy cảm; token chỉ đọc. |
| Build và test | Có | Không | Không | Không | Thường không cần; nếu cần thì secret thử nghiệm riêng. |
| Scan và tổng hợp báo cáo | Có hoặc chỉ đọc artifact | Không | Không | Không | Không secret; token ghi kết quả scan nếu thật sự cần, scope hẹp. |
| Bot tạo pull request | Có | Có, repository/nhánh giới hạn | Không | Không | Token ngắn hạn hoặc GitHub App token với quyền cần thiết. |
| Verify release | Đọc metadata/source nếu cần | Không | Không | Không | Quyền đọc artifact/provenance; không credential ghi. |
| Publish package | Đọc metadata/source nếu cần | Không | Có, package/namespace cụ thể | Không | Token ghi registry ngắn hạn; không quyền deploy. |
| Deploy staging | Không cần ghi source | Không | Không; chỉ đọc artifact nếu cần | Có, staging | OIDC/credential staging riêng. |
| Deploy production | Không cần ghi source | Không | Không; chỉ đọc artifact nếu cần | Có, production | OIDC/credential production sau approval. |

Một token có tất cả các quyền đọc/ghi source, publish package và deploy thường cho thấy ranh giới giữa các giai đoạn chưa được thiết kế đúng. Nếu công cụ buộc phải dùng một credential có nhiều quyền, hãy cân nhắc proxy/service trung gian thực thi thao tác hẹp, hoặc thay đổi cách tích hợp để tách danh tính.

## 8. Tách quyền trong GitHub Actions

GitHub Actions cung cấp `GITHUB_TOKEN` với quyền có thể khai báo qua `permissions`. Khi một quyền được chỉ định, các quyền không được nêu sẽ bị đặt thành `none` theo cơ chế của nền tảng. Có thể đặt quyền mặc định ở cấp workflow rồi thu hẹp hoặc mở rộng tối thiểu ở từng job.

Ví dụ cấu trúc tách ba nhóm công việc:

```yaml
permissions: {}

jobs:
  build:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Build source
        run: ./scripts/build.sh

  publish:
    needs: [build, security_gate]
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write
    steps:
      - name: Publish verified package
        run: ./trusted-tools/publish-package

  deploy:
    needs: [publish]
    environment: production
    runs-on: ubuntu-latest
    permissions:
      id-token: write
    steps:
      - name: Deploy approved digest
        run: ./trusted-tools/deploy-by-digest
```

Đây là sơ đồ cấu trúc, cần bổ sung cơ chế truyền artifact/digest và xác minh provenance giữa các job. `security_gate` phải là job thực sự tồn tại và có kết quả được kiểm tra. Job `publish` cần xác minh đúng artifact trước khi ghi registry. Job `deploy` cần lấy digest đã publish và xác minh lại; không nên giả định rằng `needs: publish` tự động chứng minh package an toàn. Các công cụ thực thi cần đến từ image hoặc nguồn đã được kiểm soát.

Các quyền `contents`, `packages` và `id-token` đại diện cho các năng lực khác nhau. `id-token: write` chỉ cho phép workflow yêu cầu token OIDC; quyền thực tế trên cloud được quyết định bởi trust policy và IAM của nhà cung cấp. Không cấp `id-token: write` cho mọi job nếu chỉ job publish hoặc deploy cần federation.

## 9. RBAC, ABAC và phạm vi tài nguyên

RBAC (Role-Based Access Control) gán quyền theo vai trò như reader, contributor, maintainer, package publisher hoặc deployer. Đây là cách dễ quản lý khi các vai trò ổn định và có thể định nghĩa rõ trách nhiệm.

ABAC (Attribute-Based Access Control) bổ sung điều kiện dựa trên thuộc tính của danh tính, tài nguyên và ngữ cảnh. Ví dụ, một workload chỉ được deploy nếu repository đúng, workflow đã phê duyệt, ref thuộc nhánh được bảo vệ, environment là staging hoặc production đã được duyệt và thời điểm token còn hiệu lực.

| Cơ chế | Điểm mạnh | Giới hạn cần lưu ý |
|---|---|---|
| RBAC | Dễ hiểu, dễ phân công và audit theo vai trò | Vai trò quá rộng có thể gom nhiều quyền không cần thiết. |
| ABAC/conditional policy | Giới hạn theo repository, ref, environment, actor và điều kiện runtime | Cần quản lý thuộc tính và policy nhất quán; cấu hình sai có thể mở rộng quyền ngoài dự kiến. |
| Resource-scoped token | Giới hạn token vào repository, package hoặc project cụ thể | Cần theo dõi vòng đời token và đảm bảo scope không bị thay đổi. |
| Environment protection | Thêm approval và điều kiện trước khi cấp credential triển khai | Chỉ có hiệu lực khi environment và trust policy được cấu hình đúng. |

Nên kết hợp RBAC với điều kiện theo ngữ cảnh. Ví dụ, một người có vai trò deployer vẫn chỉ được triển khai production khi yêu cầu đã được phê duyệt và artifact digest đạt policy. Một workload identity chỉ được phép deploy từ workflow phát hành cụ thể, không phải mọi workflow trong tổ chức.

## 10. Phân tách nhiệm vụ và ngăn tự phê duyệt

Separation of duties (SoD) giảm nguy cơ một danh tính vừa tạo thay đổi vừa tự xác nhận và phát hành thay đổi đó. Trong CI/CD, có thể tách các trách nhiệm:

- Người viết mã đề xuất thay đổi; reviewer hoặc CODEOWNER đánh giá thay đổi nhạy cảm.
- Job build/test tạo đầu ra; security gate đánh giá kết quả theo policy.
- Job publish dùng token registry riêng sau khi gate đạt.
- Người có thẩm quyền hoặc policy phê duyệt production; job deploy dùng workload identity riêng.
- Quản trị viên quyền và quản trị viên audit log không nên là cùng một vai trò không có giám sát độc lập.

Không phải mọi tổ chức đều cần người phê duyệt thủ công cho mọi bản phát hành. Có thể dùng approval tự động dựa trên policy, miễn là điều kiện độc lập, có thể kiểm toán và không bị kiểm soát bởi chính mã đang được đánh giá. Ví dụ, một workflow từ pull request không được phép tự thay đổi điều kiện để bỏ qua security gate của chính nó.

Với trường hợp khẩn cấp, quy trình break-glass phải có danh tính riêng, thời hạn, lý do, audit độc lập và hậu kiểm. Không sử dụng tài khoản quản trị chung được nhiều người chia sẻ vì sẽ làm mất khả năng quy trách nhiệm.

## 11. Vòng đời cấp, rà soát và thu hồi quyền

Quyền cần được quản lý từ lúc tạo đến khi thu hồi. Một token từng cần thiết cho release cũ có thể không còn phù hợp sau khi pipeline thay đổi. Danh tính của nhân viên, service account và ứng dụng cũng có thể tồn tại lâu hơn nhu cầu thực tế.

Quy trình quản lý vòng đời nên gồm:

1. **Yêu cầu:** ghi rõ chủ sở hữu, mục đích, tài nguyên, hành động và thời hạn cần quyền.
2. **Phê duyệt:** người có thẩm quyền xác nhận quyền có phù hợp với nhiệm vụ không; quyền nhạy cảm cần review độc lập.
3. **Cấp quyền:** dùng role và scope hẹp nhất, ưu tiên token ngắn hạn hoặc workload identity.
4. **Giám sát:** ghi nhận lần sử dụng, tài nguyên bị truy cập, lỗi xác thực và hành động có đặc quyền.
5. **Rà soát định kỳ:** đối chiếu quyền thực tế với công việc; loại bỏ quyền không sử dụng hoặc vượt phạm vi.
6. **Thu hồi:** vô hiệu hóa token, khóa, app grant hoặc membership khi hết hạn, thay đổi vai trò, có dấu hiệu lộ credential hoặc workflow bị ngừng.
7. **Xác minh:** kiểm tra credential cũ không còn hoạt động và không có bản sao thay thế ngoài quy trình.

Không chỉ kiểm tra danh sách secret trong kho. Cần rà soát cả quyền IAM, deploy key, OAuth grant, app installation, runner group, environment reviewer và role trong registry/cloud. Một token bị xóa khỏi secret manager nhưng vẫn còn quyền qua một app hoặc service account khác chưa giải quyết hết rủi ro.

## 12. Audit và bằng chứng về quyền

Mỗi hành động quan trọng cần liên kết được danh tính, quyền, tài nguyên và kết quả. Log chỉ ghi “workflow thành công” không đủ để chứng minh ai đã publish package hoặc deploy artifact nào.

Thông tin audit nên bao gồm:

- Danh tính con người hoặc workload identity thực hiện hành động.
- Nguồn cấp credential, scope/role và claim được dùng để xác thực.
- Repository, commit SHA, workflow identity, run ID và environment.
- Package name, version, registry và digest khi publish.
- Artifact digest, provenance, chữ ký và kết quả security gate.
- Tài nguyên đích, hành động deploy, người phê duyệt và kết quả triển khai.
- Thời điểm cấp, sử dụng, hết hạn hoặc thu hồi credential.
- Sự kiện bypass, ngoại lệ, từ chối và thay đổi policy.

Gửi audit log tới hệ thống độc lập với repository và môi trường triển khai. Hạn chế quyền sửa/xóa log; đồng bộ thời gian và lưu định danh để tương quan giữa SCM, CI, registry, cloud IAM và hệ thống triển khai.

## 13. Các sai lầm phân quyền thường gặp

| Sai lầm | Tác động | Cách khắc phục |
|---|---|---|
| Dùng một PAT cá nhân cho toàn pipeline | Quyền phụ thuộc tài khoản người dùng và có thể quá rộng | Dùng GitHub App, service identity hoặc workload identity với scope riêng. |
| Token build có `contents: write` | Mã chạy trong build có thể sửa repository | Chỉ cấp `contents: read` cho build; tách job tạo PR/commit. |
| Token publish có quyền admin registry | Job publish có thể xóa package hoặc thay đổi quyền | Cấp quyền ghi package/namespace cụ thể, tách quản trị registry. |
| Token deploy dùng chung staging và production | Xâm nhập staging có thể ảnh hưởng production | Danh tính và trust policy riêng cho từng environment. |
| Job báo cáo có secret production | Parser hoặc action xử lý báo cáo có thể làm lộ credential | Không cấp secret; nếu cần upload report, dùng token riêng chỉ ghi kết quả. |
| Cấp OIDC cho mọi job | Nhiều workload có thể yêu cầu credential ngoài dự kiến | Chỉ cấp `id-token: write` cho job cần federation và giới hạn claim ở phía đích. |
| Dùng tag package có thể thay đổi để deploy | Artifact có thể bị thay thế sau khi kiểm tra | Dùng digest, chữ ký và provenance; xác minh trước deploy. |
| Cho bot bypass branch protection | Bot có thể đưa thay đổi chưa review vào nhánh chính | Cho bot tạo PR và tuân thủ status check/review như thay đổi khác. |
| Không rà soát app installation và deploy key | Quyền ngoài token CI vẫn có thể ghi mã hoặc deploy | Kiểm kê và audit mọi danh tính, ứng dụng, khóa và grant. |

## 14. Checklist thiết kế quyền cho pipeline

- [ ] Đã lập danh sách danh tính người dùng, service account, app và workload identity.
- [ ] Quyền đọc mã được tách khỏi quyền ghi mã; build/test chỉ có quyền đọc khi phù hợp.
- [ ] Bot ghi mã chỉ được thao tác trên repository/ref cần thiết và tuân thủ branch protection.
- [ ] Quyền publish giới hạn theo package/namespace; không bao gồm quyền quản trị registry hoặc deploy production.
- [ ] Quyền deploy giới hạn theo environment và tài nguyên đích; staging và production dùng danh tính riêng.
- [ ] Mỗi job khai báo token permission tối thiểu; quyền không dùng được đặt thành none hoặc cơ chế tương đương.
- [ ] Secret chỉ được truyền cho job cần dùng, với scope và thời gian sống phù hợp.
- [ ] OIDC trust policy ràng buộc issuer, audience, repository, workflow, ref và environment cần thiết.
- [ ] Artifact được xác minh bằng digest, chữ ký, provenance và security gate trước publish/deploy.
- [ ] Có approval hoặc policy độc lập cho hành động nhạy cảm và quy trình break-glass được kiểm soát.
- [ ] Audit liên kết được actor/workload, scope, artifact digest, package, environment và kết quả hành động.
- [ ] Quyền, token, app grant, deploy key và service account được rà soát và thu hồi định kỳ.

Nếu một quyền chưa có chủ sở hữu, mục đích hoặc thời hạn rõ ràng, cần xem lại trước khi cấp. Với quyền đang tồn tại, ghi nhận tài nguyên, đường tấn công có thể xảy ra, mức độ ảnh hưởng và bước thu hẹp quyền.

## Kết luận

Đọc mã, ghi mã, công bố package và triển khai là những năng lực riêng, gắn với các tài nguyên và rủi ro khác nhau. Pipeline an toàn cấp quyền đọc cho job build, quyền ghi cho automation cần thay đổi source, quyền publish cho job phát hành và quyền deploy cho workload được phép tác động tới từng environment. Khi các quyền này dùng danh tính riêng, scope hẹp, credential ngắn hạn, approval phù hợp và audit đầy đủ, một bước bị xâm nhập sẽ khó lan sang toàn bộ chuỗi phát hành.
