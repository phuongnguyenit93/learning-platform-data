# Kiểm tra điều kiện sử dụng Packages của Bitbucket Cloud

> **Mô-đun:** `COLLABORATION_BITBUCKET` — tổ chức cộng tác phát triển qua workspace, Git repository, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật để quản lý thay đổi mã và phát hành theo nhóm.  
> **Chương:** Gói và bản phát hành  
> **Phạm vi:** **Bitbucket Cloud Packages** (native package registries), không phải Bitbucket Data Center, Git LFS hay mục Downloads. Ví dụ tên workspace, repository, package, domain doanh nghiệp và dữ liệu tính toán đều **giả định**.  
> **Mốc kiểm tra tài liệu:** tháng 12/2026. Packages đã **General Availability từ ngày 03/12/2025**; thông tin “chỉ container / miễn phí beta” trong các bài giới thiệu cũ **không còn là trạng thái hiện hành**. Kiểm tra lại chính sách billing và tính khả dụng thực tế của workspace khi triển khai.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **Bitbucket Packages** giải quyết nhu cầu gì và phân biệt registry với Git tags, repository Downloads, Git LFS và Pipelines artifacts.
2. Kiểm tra điều kiện **Standard/Premium plan**, tình trạng subscription, liên kết workspace với **Atlassian organization** và quyền truy cập giao diện Packages.
3. Nhận diện năm hệ package hiện được Atlassian tài liệu hóa: **container (Docker/OCI), npm, Maven, PyPI, NuGet**; chọn loại tương ứng hệ sinh thái dự án.
4. Hiểu registry dùng **workspace-level namespace**, nhưng mỗi package được **liên kết tới một repository** để thừa hưởng quyền.
5. Xác định chính xác ai được tạo package record, publish/push, pull/install, xóa version hoặc thay visibility.
6. Phân biệt **Private** mặc định và **Internal** để chia sẻ read-only cho thành viên workspace không có quyền đọc repository nguồn.
7. Chọn phương án xác thực đúng: Atlassian API token với `read:package:bitbucket` / `write:package:bitbucket`, hoặc native Pipelines variables dành cho repository đang chạy.
8. Kiểm tra tương thích package manager, URL registry, mạng/proxy/TLS, chính sách image tags, kích thước upload và quyền CI/CD trước khi thử publish.
9. Đọc hạn mức **Packages Storage** và **Packages Network**, nhận biết điều kiện tính vượt mức và cách xác thực thông tin billing mới nhất.
10. Lập quyết định **GO / NO-GO / NEEDS VERIFICATION**, kiểm thử tối thiểu trên môi trường lab, tìm nguyên nhân lỗi và hoàn thành checklist vận hành an toàn.

## 1. Bitbucket Packages là gì?

**Bitbucket Packages** là dịch vụ package registry được tích hợp vào **Bitbucket Cloud**, giúp nhóm lưu trữ, quản lý, phân phối các phiên bản phần mềm ngay bên cạnh source code và Bitbucket Pipelines.

Một thay đổi điển hình:

```mermaid
flowchart LR
    DEV["Developer: branch + PR"] --> REVIEW["Code review + merge checks"]
    REVIEW --> CI["Bitbucket Pipelines / CI"]
    CI --> TEST["Build + test + scan"]
    TEST --> PKG["Publish package version"]
    PKG --> REG["Bitbucket Packages registry"]
    REG --> STAGE["Deploy staging"]
    STAGE --> PROD["Promote/consume tại production"]
```

**Packages không tự động làm mọi khâu này.** Registry chỉ lưu/phân phối artifacts. Việc compile, test, code review, approve, ký artifact, deploy và rollback phải được pipeline và quy trình nhóm thiết kế riêng.

### 1.1. Một package có những thành phần nào?

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Workspace | `acme-engineering` | Namespace registry của tổ chức |
| Repository liên kết | `checkout-api` | Nguồn kế thừa quyền của package |
| Package type | `Container`, `npm`, `Maven`, `PyPI`, `NuGet` | Hệ quản lý package |
| Package name | `checkout-api` hoặc `@commerce/checkout-client` | Định danh package |
| Version/tag | `v1.4.2`, `1.4.2`, digest | Phiên bản để consumer cài/pull |
| Visibility | `Private` hoặc `Internal` | Ai được đọc package |
| Published by | Tài khoản/token hoặc CI | Nguồn publish và khả năng truy vết |
| Storage/network use | GB stored / GB transferred | Hai đại lượng tính sử dụng của Packages |

Tên package không nhất thiết trùng tên Git repository. Một repository có thể phát hành nhiều package nếu thiết kế cho phép; một package record phải liên kết đúng repository ngay khi được tạo.

### 1.2. Lược sử để tránh dùng thông tin lỗi thời

| Thời điểm | Trạng thái / thay đổi được công bố |
| --- | --- |
| 30/09/2025 | Open beta container registry cho tập workspace đủ điều kiện |
| **03/12/2025** | Bitbucket Packages **Generally Available**, chuyển sang mô hình trả phí dựa trên storage và network |
| 13/04/2026 | Bổ sung **Maven** và **npm** |
| 24/06/2026 | Bổ sung **PyPI** và **NuGet**, tổng cộng năm loại registry |
| 12/2026 | Tài liệu hỗ trợ hiện hành liệt kê đủ năm loại; điều kiện plan/giá phải kiểm tra theo workspace và billing agreement |

Bài blog beta “chỉ hỗ trợ container” và “miễn phí trong giai đoạn thử nghiệm” là **thông tin lịch sử**, không thể dùng để kết luận về Packages ở thời điểm hiện tại.

**Nguồn chính:** [Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/), [GA announcement](https://www.atlassian.com/blog/bitbucket/bitbucket-packages-container-registry), [Maven/npm announcement](https://www.atlassian.com/blog/bitbucket/bitbucket-packages-now-supports-maven-and-npm), [PyPI/NuGet announcement](https://www.atlassian.com/blog/bitbucket/bitbucket-packages-adds-pypi-and-nuget-support).

## 2. Phân biệt Packages với các tính năng gần giống

Trong chương “Gói và bản phát hành”, cần tránh coi bất kỳ nơi nào chứa file cũng là **package registry**.

| Tính năng | Mục tiêu chính | Có metadata package + version + package-manager protocol? | Phù hợp khi |
| --- | --- | --- | --- |
| **Bitbucket Packages** | Phát hành/tiêu thụ container và language packages | **Có**, theo năm registry type được hỗ trợ | Docker/OCI, Maven, npm, PyPI, NuGet |
| **Git tag** | Đánh dấu commit trong Git | Không tự chứa image/package đã build | Gắn phiên bản nguồn với commit |
| **Pipelines artifact** | Chuyển/lưu output của build trong workflow CI | Không thay registry để phân phối lâu dài | Truyền báo cáo test, binaries giữa steps |
| **Repository Downloads** | Lưu file tải xuống gắn repo | Không cung cấp tương đương mọi API registry | Đính kèm file ZIP/tài liệu có giới hạn |
| **Git LFS** | Quản lý file lớn versioned theo Git | Không thay registry npm/Maven/Docker | Binary assets đi cùng lịch sử Git |
| **External registry** | Dịch vụ bên thứ ba như registry doanh nghiệp | Theo chức năng dịch vụ ngoài | Khi loại package, region, SLA hoặc policy không được Packages đáp ứng |

**Ví dụ:** nhóm phát hành source tag `v1.4.2` nhưng Docker image từ pipeline vẫn có thể thất bại chưa được push. Ngược lại, registry có image `v1.4.2` không tự bảo đảm Git tag đã được tạo hoặc PR đạt merge checks. Cần một quy trình liên kết **commit SHA → build → package version/digest → environment**.

## 3. Điều kiện số 1: thuê bao Bitbucket Cloud phù hợp

Tài liệu chính thức [Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/) nêu Packages yêu cầu **Standard hoặc Premium**. **Free plan không đáp ứng điều kiện gói dịch vụ này.**

### 3.1. Kiểm tra plan của workspace

1. Đăng nhập Bitbucket Cloud vào **đúng workspace** được nhóm sử dụng.
2. Mở **Workspace settings**.
3. Tìm **Plans and billing / Plan details** (tên mục có thể khác nếu workspace đã chuyển sang hệ thống billing mới).
4. Xác nhận plan đang là **Standard** hoặc **Premium** và còn hiệu lực.
5. Ghi lại tình trạng **monthly/annual**, trạng thái trial/contract và ai là billing administrator.
6. Với workspace liên kết organization, có thể xem tại **admin.atlassian.com → Billing / Subscriptions** nếu tài khoản được cấp quyền.
7. Không tự mua/gia hạn/nâng cấp plan nếu chưa được tổ chức phê duyệt.

### 3.2. Monthly và annual: vì sao cần kiểm tra riêng?

- Các bài blog **2025 và đầu 2026** mô tả Packages lúc mới ra mắt chỉ dùng cho **Standard/Premium trả theo tháng**, annual support khi ấy chưa sẵn sàng.
- Trang Packages hiện hành nêu **Standard hoặc Premium**, không nên áp dụng vĩnh viễn hạn chế từ bài beta cũ.
- Tài liệu [Bitbucket Licensing](https://www.atlassian.com/licensing/bitbucket) hiện có hướng dẫn tính overage của **annual plans từ 03/12/2026**.
- Vì điều khoản chuyển đổi, lịch rollout và hợp đồng khác nhau, với **annual subscription** phải xác minh trực tiếp Packages có khả dụng trên workspace và điều kiện billing trong **Atlassian Administration** hoặc hỏi Atlassian Support/account team nếu chưa rõ.

**Kết luận đúng:** Standard/Premium là điều kiện nền. Với annual plan hoặc workspace có billing đặc thù, **không kết luận có/không chỉ từ một bài blog đã cũ**.

### 3.3. Bảng trạng thái

| Kết quả kiểm tra | Đánh giá |
| --- | --- |
| Workspace Free | **NO-GO** cho native Packages theo điều kiện plan hiện hành |
| Standard/Premium đang hiệu lực, Packages hiện trong UI | **PASS điều kiện plan**, tiếp tục kiểm tra các điều kiện khác |
| Trial Standard/Premium | **VERIFY** tính khả dụng và hạn mức của chính trial/workspace |
| Annual Standard/Premium, UI không hiện Packages | **VERIFY** plan rollout/contract với billing admin/Support |
| Subscription quá hạn hoặc đang bị deactivated | **NO-GO/NEEDS REMEDIATION** trước khi phát hành |
| Không có quyền xem billing | **UNKNOWN**, nhờ billing/workspace admin cung cấp bằng chứng |

Không dùng khả năng clone/push code Git làm bằng chứng Packages đã được bật: Git repositories tồn tại cả ở Free plan.

## 4. Điều kiện số 2: workspace gắn với Atlassian organization

Atlassian giới thiệu yêu cầu **liên kết Bitbucket workspace với Atlassian organization** để truy cập các tính năng mới, trong đó có Packages, đồng thời quản trị billing và quyền tập trung.

### 4.1. Quy trình xác minh

1. Xác định workspace **slug** thực, ví dụ `acme-engineering`.
2. Nhờ workspace/organization admin kiểm tra workspace đã **liên kết với Atlassian organization phù hợp** hay chưa.
3. Xác minh organization là tổ chức đúng của công ty (có thể có nhiều Atlassian organizations).
4. Kiểm tra quyền quản lý billing và quyền quản trị workspace vẫn thuộc đúng owner.
5. Nếu chưa link, làm theo tài liệu chính thức và **được phê duyệt**, tránh liên kết nhầm organization rồi khó phân quyền/billing.
6. Vào lại Packages UI sau khi trạng thái liên kết được xác nhận.

Tài liệu [Linking Your Bitbucket Cloud Workspace to an Atlassian Organization](https://support.atlassian.com/bitbucket-cloud/kb/linking-your-bitbucket-cloud-workspace-to-an-atlassian-organization/) nêu deadline lịch sử **15/03/2026**, cùng đợt tự liên kết cho một số paid workspaces sau thời điểm đó. **Deadline này là sự kiện năm 2026, không phải bước thao tác mới cần chờ đến tương lai.** Kiểm tra **trạng thái thực tế của workspace hiện nay** thay vì đoán vì từng có migration.

### 4.2. Sai lầm cần tránh

- Chỉ tạo Jira project hoặc Atlassian account **không chứng minh** Bitbucket workspace đã liên kết đúng organization.
- Workspace được link **không đồng nghĩa** tất cả repositories đều tự có package record.
- Người là organization admin không nhất thiết tự có đủ quyền thao tác trên **mọi repository** nếu mô hình quyền đã được giới hạn.
- Không dùng billing của workspace A để kết luận Packages hoạt động cho workspace B nếu tình trạng link/plan khác nhau.

## 5. Điều kiện số 3: chọn đúng loại registry được hỗ trợ

**Tính đến mốc kiểm tra của bài**, Atlassian mô tả năm hệ registry:

| Loại | Artifact điển hình | Client chính thức / tài liệu | Địa chỉ registry ví dụ |
| --- | --- | --- | --- |
| **Container (Docker/OCI)** | Docker image, OCI container image | Docker CLI, registry clients theo giới hạn hỗ trợ | `crg.apkg.io` |
| **npm** | Thư viện JavaScript/TypeScript | npm đi cùng Node.js 20+, Yarn v2+ theo hướng dẫn | `npm.apkg.io/<workspace>` |
| **Maven** | Java/JVM JAR và Maven artifacts | Maven (`mvn`), Gradle | `maven.apkg.io/<workspace>` |
| **PyPI** | Python wheel/source distribution | `pip`, `twine`, `uv`, Poetry theo hướng dẫn | `pypi.apkg.io/<workspace>` |
| **NuGet** | Thư viện .NET `.nupkg` | .NET/NuGet client theo tài liệu registry | Xem endpoint chính xác trong hướng dẫn NuGet |

**Quan trọng:** danh sách nói về **package protocols hiện được hỗ trợ**, không đồng nghĩa Packages là ổ đĩa tùy ý nhận mọi ZIP, WAR/EAR không đúng định dạng registry, mọi image OCI artifact và mọi extension của package manager.

### 5.1. Đặt câu hỏi trước khi chọn

- Dự án đang dùng Docker image, Java library, Node library, Python package hay .NET library?
- Phiên bản client của nhóm có nằm trong nhóm **Atlassian chính thức hỗ trợ** không?
- Cần chỉ **pull/install** hay cần **publish/push**? Scope và quyền khác nhau.
- Có cần proxy npm public/PyPI public thành upstream mirror? **Không tự giả định Packages hỗ trợ mọi tính năng upstream caching/mirror**.
- Có yêu cầu snapshot, immutability, retention, signatures, SBOM, vulnerability scanning hay OCI manifest-specific APIs?
- Có cần public anonymous package distribution? Phải kiểm tra visibility; **Private/Internal không phải public anonymous registry**.
- Registry nào đang là nguồn phân phối thực sự cho staging/production, và phương án rollback khi thiếu network/permissions?

### 5.2. Các tài liệu theo loại

- [Working with the container registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-container-registry/)
- [Working with the npm registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-npm-registry/)
- [Working with the Apache Maven registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/)
- [Working with the PyPI registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-pypi-registry/)
- [Working with the NuGet registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-nuget-registry/)

## 6. Điều kiện số 4: repository liên kết và quyền truy cập

Packages dùng **namespace ở cấp workspace**, nhưng mỗi **package record phải gắn với một repository** để kế thừa quyền truy cập. Không thể chỉ có workspace và token rồi tùy ý push một package name mới mà chưa tạo đúng record theo quy trình.

### 6.1. Ma trận quyền theo repository

| Quyền của người dùng trên repository liên kết | Thao tác thông thường với Packages |
| --- | --- |
| **Admin** | Tạo package record liên kết repo, quản lý package và xóa package |
| **Write** | Publish/push package version, xóa version/tag theo loại registry được hỗ trợ |
| **Read** | Pull/install/consume package có quyền đọc |
| **Không có quyền đọc repo** | Không truy cập Private package của repo đó; có thể đọc package **Internal** nếu là workspace member phù hợp |
| **Không là thành viên workspace** | Không được giả định có quyền đọc Internal |
| **Token không đủ scope** | Không thể dùng API registry tương ứng dù người dùng có quyền trong UI |

Tài liệu registry cụ thể có thể giới hạn khác nhau giữa **xóa toàn package**, **xóa một version** và **xóa tag**, do đó phải đọc trang theo loại.

### 6.2. Quyền tạo record khác quyền publish

**Repository admin** thường cần tạo **package record ban đầu**. Sau khi record liên kết repo được tạo, người có **Write** có thể publish theo scope/credential hợp lệ.

Ví dụ:

```text
Workspace: acme-engineering
Repository: checkout-api
Package record: checkout-api (Container)
Package visibility: Private

Repository admin:
  tạo record, quản trị package

Developer có Write:
  publish crg.apkg.io/acme-engineering/checkout-api:v1.2.0

QA có Read:
  docker pull image đó nếu được cấp package read token

Người không có quyền:
  không được pull package Private chỉ vì biết image name
```

Không tự thay tên repository trong quyền package để “chuyển package” nếu chưa biết tính năng hỗ trợ và rủi ro theo lifecycle. Package được liên kết ngay từ lúc tạo để phân quyền đúng.

## 7. Điều kiện số 5: xác định Private hay Internal

**Private** là mặc định. Khi muốn chia sẻ artifact giữa các repo mà vẫn giữ source code riêng tư, Atlassian bổ sung visibility **Internal**.

| Tiêu chí | Private | Internal |
| --- | --- | --- |
| Ai được đọc? | Người có quyền đọc repository liên kết | **Thành viên workspace** có thể đọc dù không được quyền xem repository nguồn |
| Quyền publish/xóa | Theo quyền Write/Admin của repo | Vẫn cần Write/Admin của repo theo thao tác |
| Có lộ source code repository? | Không thay quyền source | **Không tự mở quyền đọc source repo** |
| Có thể pull anonymous từ Internet? | Không | **Không**; Internal không phải Public |
| Trường hợp dùng | App riêng, secrets/artifact hạn chế | Thư viện/image nội bộ chia sẻ trong workspace |
| Ai điều chỉnh visibility? | Quản trị viên repo theo UI | Quản trị viên repo có thể thay Private/Internal |

Khi package Internal, thành viên không có quyền vào repo nguồn có thể **xem/pull/install package** nhưng không nhất thiết thấy tên repo nguồn trong breadcrumbs/URL/package details. Điều này **không đồng nghĩa package không thể chứa metadata hoặc thông tin nhạy cảm bên trong artifact**.

### 7.1. Thí dụ kiểm tra quyền

```text
Repository auth-service: Private, nhóm Security có quyền Read/Write.
Package: @commerce/auth-client

Private:
  Dev thuộc repo payments không có quyền auth-service -> không đọc package.

Internal:
  Dev là workspace member nhưng không có quyền auth-service -> có thể cài package.
  Dev đó vẫn không thể push version nếu thiếu Write repo auth-service.
```

**Bài toán bảo mật:** Internal mở rộng người dùng **artifact** trong toàn workspace, vì vậy phải review nội dung package: không chứa token, config production, customer data hoặc source code không được phép tái phân phối.

## 8. Điều kiện số 6: xác thực và quyền token

Quyền repository chỉ là **một phần** của việc truy cập. CLI bên ngoài Bitbucket cần **credential hợp lệ** để giao tiếp với registry.

Atlassian tài liệu hóa hai phương án chính:

1. **Atlassian API token** với scopes Packages, dùng từ máy developer hoặc CI/CD bên ngoài Bitbucket Pipelines.
2. **Native Bitbucket Pipelines integration** với biến `BITBUCKET_PACKAGES_USERNAME` và `BITBUCKET_PACKAGES_TOKEN` do Bitbucket cấp khi chạy step trong repo.

### 8.1. API token có scope phù hợp

Tạo token tại [Atlassian account API tokens](https://id.atlassian.com/manage-profile/security/api-tokens):

1. Đăng nhập đúng Atlassian account được phép truy cập repo.
2. Chọn **Create API token with scopes**.
3. Đặt tên mô tả mục đích, ví dụ `checkout-packages-read-lab`.
4. Chọn thời hạn sử dụng theo chính sách an toàn của tổ chức.
5. Với **pull/install**, chọn `read:package:bitbucket`.
6. Với **push/publish**, bổ sung `write:package:bitbucket` theo nhu cầu.
7. Lưu token trong password manager/secret manager hoặc protected CI variable.
8. Không dán token vào source, PR, issue, screenshot, shell history hoặc chat.
9. Định kỳ rotate/revoke khi người phụ trách rời nhóm hoặc credential bị lộ.

**Token scope không thể vượt quyền repository/visibility của tài khoản sở hữu.** Có write scope nhưng người dùng chỉ có Read repo vẫn không được phép xuất bản phiên bản khi policy yêu cầu Write.

### 8.2. Ma trận xác thực và quyền

| Tài khoản/quyền | Token scope | Hành vi mong đợi |
| --- | --- | --- |
| Repo Read, package Private | `read:package:bitbucket` | Pull/install được package liên kết |
| Repo Read | Chỉ `write:package:bitbucket`, thiếu read theo API client cần | Không giả định có đủ quyền cho mọi thao tác đọc |
| Repo Write | `read:package:bitbucket` | Pull được; không tự đủ quyền publish |
| Repo Write | Có `write:package:bitbucket` | Publish nếu package record đã có và mọi điều kiện khác đạt |
| Repo Admin | Scope phù hợp và package type đã hỗ trợ | Tạo package record trên UI; manage package theo phân quyền |
| Không có repo Read, là workspace member | Read scope + package Internal | Có thể consume package Internal |
| Không có repo Read, không phải workspace member | Read scope | Không được suy ra có quyền package Internal/Private |
| Credentials hết hạn/revoked | Bất kỳ | Registry trả lỗi auth; phải rotate, không tắt bảo mật |

Chú ý: các registry clients (Docker, npm, pip, Gradle, dotnet) có **cách cấu hình username/password riêng**. Đừng lấy ví dụ Docker login áp nguyên vào `.npmrc` hoặc Maven `settings.xml`.

### 8.3. Tránh credential trong script và logs

Không dùng:

```bash
# KHÔNG LÀM:
# docker login crg.apkg.io -u my-user -p ACTUAL_SECRET
# echo ACTUAL_SECRET
# set -x
# cat ~/.npmrc
```

Lệnh `docker login -p ...` có thể khiến token xuất hiện trong process list hoặc logs của shell. Với client hỗ trợ stdin, dùng `--password-stdin` và nguồn biến bảo mật.

## 9. Điều kiện số 7: tạo package record trước khi publish

Với các registry được Bitbucket Packages hỗ trợ, quy trình thường là **tạo record trên Bitbucket trước**, rồi mới publish qua package manager.

### 9.1. Các bước trên UI

1. Xác minh workspace đạt Standard/Premium và đã linked organization.
2. Người **repository admin** đăng nhập workspace đúng.
3. Ở thanh điều hướng trên cùng, chọn **Create → Package**.
4. Chọn **Package type** (Container, npm, Maven, PyPI hoặc NuGet).
5. Đặt **package name** theo quy tắc của loại registry.
6. Với Maven, nhập **Group ID** và **Artifact ID** tương ứng.
7. Chọn **Repository** sẽ được liên kết; xác minh đúng repo và quyền admin.
8. Chọn **Private** hoặc **Internal** theo chính sách.
9. Chọn **Create** rồi kiểm tra package xuất hiện trong **Packages**.
10. Chỉ khi record tồn tại và tên đã được thống nhất, cho pipeline/developer publish version thử nghiệm.

Nếu UI của từng registry khác đôi chút, dùng trang hướng dẫn **theo đúng package type**. Không tìm “Create package record” qua lệnh Git CLI vì Git push và registry publish là hai cơ chế khác.

### 9.2. Chọn tên package theo hệ sinh thái

| Loại | Ví dụ tên | Kiểm tra trước |
| --- | --- | --- |
| Container | `checkout-api` | Workspace prefix, tên image đã có hay chưa |
| npm | `@commerce/checkout-client` | Scope npm, tên dự án và người sở hữu |
| Maven | `com.acme.commerce:checkout-client` | `groupId` + `artifactId`, versioning |
| PyPI | `checkout-common` | Package name normalization và trùng tên |
| NuGet | `Commerce.Checkout.Client` | Package ID/case/version theo NuGet |

Các tên chỉ minh họa; **đừng chạy publish tên của công ty thật khi chưa được cấp quyền**. Nếu registry chưa có package record, cần kiểm tra quyền admin/tên/loại chứ không mặc định tăng quyền API token.

### 9.3. Khi không có nút Create → Package

Kiểm tra theo thứ tự:

1. Workspace đang mở có đúng không?
2. Plan Standard/Premium còn hiệu lực không?
3. Organization linking và gói billing đã hoàn tất chưa?
4. Bạn có quyền repository admin không?
5. Có phải đang xem nhầm repo/project trong workspace khác?
6. Packages đã khả dụng cho subscription, billing cadence và rollout cụ thể chưa?
7. Có policies/permission hoặc lỗi UI đang áp dụng không?

Một người không thấy nút **Create** vì thiếu quyền admin **không chứng minh** workspace không hỗ trợ Packages. Nhờ admin đủ quyền xác nhận thay vì cấp Admin rộng một cách tùy tiện.

## 10. Điều kiện số 8: cấu hình registry client và kết nối mạng

Trước khi publish, client phải kết nối được **đúng registry hostname**, xác minh TLS và có credential được phép. Các hostname Atlassian công bố:

| Loại | Registry host |
| --- | --- |
| Container | `crg.apkg.io` |
| npm | `npm.apkg.io` |
| Maven | `maven.apkg.io` |
| PyPI | `pypi.apkg.io` |
| NuGet | Đọc trang NuGet chính thức để lấy URL được cập nhật |

### 10.1. Kiểm tra ở đúng nơi chạy

Một developer laptop trên VPN có thể truy cập registry trong khi Bitbucket-hosted Pipeline hoặc self-hosted runner không có route/proxy tương đương. Mỗi bối cảnh cần kiểm tra riêng:

| Nơi chạy | Câu hỏi |
| --- | --- |
| Developer local | DNS/TLS/HTTPS registry từ laptop có hoạt động? |
| Bitbucket-hosted Pipelines | Job có quyền package, đúng registry URL và scope không? |
| Linux Docker runner | Build container và Docker daemon/service có egress tới `*.apkg.io` không? |
| Linux/Windows Shell runner | Proxy, CA và OS service identity có đúng không? |
| Server triển khai | Có thể pull/install phiên bản đã xuất bản từ mạng production không? |
| External CI | Token đã cấp scope Packages và không bị lộ trong logs không? |

### 10.2. Test không làm thay đổi registry

Trên môi trường được phép, có thể kiểm tra DNS, HTTPS:

```bash
# Host ví dụ; chạy trên máy/runner lab có công cụ tương ứng.
getent hosts crg.apkg.io

# Docker registry v2 có thể trả 401 khi chưa xác thực: đó là kết quả
# HTTP hợp lý chứng tỏ đã có kết nối và server yêu cầu authentication.
curl --silent --show-error --head \
  --connect-timeout 5 --max-time 15 \
  https://crg.apkg.io/v2/
```

**Đừng yêu cầu phải có HTTP 200 cho `/v2/` khi chưa gửi token**. HTTP 401 có thể là challenge hợp lệ của registry; kiểm tra headers và xác thực ở bước sau. Lỗi `Could not resolve host`, TLS/CA failure, connection timeout và HTTP 403 có các nguyên nhân khác nhau.

### 10.3. Proxy, DNS, TLS

- Cho phép HTTPS outbound tới các registry domains cần dùng theo policy.
- Với Docker daemon và Docker-in-Docker, kiểm tra proxy/trust store của **thành phần thật sự thực hiện pull/push**, không chỉ runner agent.
- Với npm/Java/Python/.NET, kiểm tra package manager proxy, root CA, môi trường và certificate chain.
- Tránh dùng `curl -k`, `NODE_TLS_REJECT_UNAUTHORIZED=0`, tắt SSL validation của pip/Maven hoặc `insecure-registries` để “sửa” lỗi thật.
- Không đặt API token trong URL registry để tránh lộ qua logs, clipboard, browser history và proxy.
- Đừng cho phép runner có quyền publish package production chạy PR từ nguồn không tin cậy không qua review.

## 11. Điều kiện số 9: tích hợp Bitbucket Pipelines

Theo tài liệu [Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/), Bitbucket Pipelines cung cấp **hai biến mặc định** khi dùng native Packages integration:

- `BITBUCKET_PACKAGES_USERNAME`
- `BITBUCKET_PACKAGES_TOKEN`

Các credential này được **giới hạn trong repository đang chạy pipeline**, chỉ cho phép tương tác với packages liên kết cùng repository đó. **Không mặc định rằng pipeline repo A có thể publish/pull private packages của repo B** bằng native credential của A. Với cross-repository consumption, phải thiết kế visibility/credentials phù hợp và xác minh quyền.

### 11.1. Lợi ích so với API token tự tạo

| Cách xác thực | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Native Pipelines vars | Không cần tự tạo/lưu token riêng cho package của cùng repo; liên kết package với pipeline đã publish | Scoped theo repository đang chạy; không tự mở quyền cross-repo |
| API token có scope Packages | Dùng từ local/CI ngoài theo account/permissions | Cần bảo vệ, rotate/expiry; người sở hữu phải có quyền phù hợp |
| Token ghi thẳng trong YAML | Không có ưu điểm an toàn | **Không được dùng** vì lộ vào Git/history |
| Chỉ dùng Git SSH key | Phù hợp cho Git clone/push | **Không đủ** để đăng nhập các registry HTTP package manager |

### 11.2. Minh họa cách push container trong Pipelines

Ví dụ YAML dưới đây **chỉ dành cho repository lab**, package record `checkout-api` (Container) **đã được tạo và liên kết đúng repo**, Pipelines đã bật và có `Dockerfile` được review. Không tự đưa vào pipeline production.

```yaml
image: atlassian/default-image:4

pipelines:
  custom:
    packages-publish-lab:
      - step:
          name: Publish lab container
          services:
            - docker
          script:
            - test -n "$BITBUCKET_PACKAGES_USERNAME"
            - test -n "$BITBUCKET_PACKAGES_TOKEN"
            - test -n "$BITBUCKET_WORKSPACE"
            - test -n "$BITBUCKET_COMMIT"
            - printf '%s' "$BITBUCKET_PACKAGES_TOKEN" | docker login crg.apkg.io --username "$BITBUCKET_PACKAGES_USERNAME" --password-stdin
            - IMAGE_TAG="$(printf '%.12s' "$BITBUCKET_COMMIT")"
            - docker build -t "crg.apkg.io/$BITBUCKET_WORKSPACE/checkout-api:$IMAGE_TAG" .
            - docker push "crg.apkg.io/$BITBUCKET_WORKSPACE/checkout-api:$IMAGE_TAG"
```

**Giới hạn và điều kiện của ví dụ:**

- `custom` phải được người dùng có quyền khởi chạy có chủ đích; lệnh **docker push tạo một version/tag và có thể phát sinh chi phí storage**.
- Thay `checkout-api` bằng package record hợp lệ, không mặc định repository slug chính là package name.
- `BITBUCKET_COMMIT` dùng để tạo tag ngắn và giúp truy vết; có thể xảy ra va chạm lý thuyết nếu chỉ dùng 12 ký tự, production nên có chiến lược tag/digest đầy đủ.
- Biến native credentials được Bitbucket cấp; **không in giá trị**; phương thức `--password-stdin` tránh truyền token như tham số CLI.
- Khi shell login, Docker có thể ghi credential vào cấu hình của step; không đưa thư mục cấu hình Docker vào artifacts hoặc cache.
- Cần bật Docker service và có quyền sử dụng tính năng theo gói/runner phù hợp.
- Publish thành công **không tự đồng nghĩa** image đã qua security scan, ký release hoặc được triển khai production.

### 11.3. Truy vết pipeline

Khi package được publish bằng native Pipelines authentication, Bitbucket có thể hiển thị **pipeline đã tạo package version** trên phần chi tiết. Dùng thông tin này để nối:

```text
PR / Git commit SHA
    -> Pipelines run
    -> Package version / container digest
    -> Deployment run
    -> Release notes / change ticket
```

Cần lưu lại digest hoặc version **bất biến** cho triển khai. Không chỉ dùng tag `latest` vì tag có thể thay đổi theo thời gian nếu không có immutable tag rules.

## 12. Điều kiện số 10: hạn mức sử dụng và chi phí

Sau giai đoạn beta, Packages không nên được coi là **miễn phí vô hạn**. Atlassian tính hai chỉ số riêng:

- **Packages Storage**: GB artifact/container image/language packages đang lưu trữ.
- **Packages Network**: GB dữ liệu download/egress từ registry trong chu kỳ billing.

### 12.1. Allowance theo plan công bố

Theo [Bitbucket Licensing](https://www.atlassian.com/licensing/bitbucket) và [Manage your plan and billing](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/) tại mốc kiểm tra:

| Chỉ tiêu | Standard | Premium |
| --- | ---: | ---: |
| Packages storage included | **1 GB** | **2 GB** |
| Packages network included mỗi tháng | **5 GB** | **7 GB** |
| Storage vượt hạn mức (đơn giá công bố) | **USD 0,35/GB/tháng** | **USD 0,35/GB/tháng** |
| Network vượt hạn mức (đơn giá công bố) | **USD 0,70/GB** | **USD 0,70/GB** |

**Bảng chỉ là đơn giá/allowances tại mốc tài liệu được kiểm tra**, không phải báo giá ràng buộc cho workspace cụ thể; chi phí thực phụ thuộc hợp đồng, currency, taxes, billing migration, mức ưu đãi và các allowance/usage packs.

### 12.2. Meter tính trên organization và trong chuyển đổi billing

Atlassian đang chuyển quản trị usage-based billing về **Atlassian Administration**. Tài liệu nêu rollout của một số workspace trả theo tháng từ **26/10/2026 đến dự kiến cuối 03/2027**. Mô hình mới gộp allowances theo **organization**, giữa các workspaces đã liên kết, nhưng giao diện/billing context của mỗi tài khoản có thể khác trong quá trình chuyển đổi.

Vì vậy:

1. Xác định organization và subscription của workspace.
2. Tại **admin.atlassian.com → Usage → Meters**, xem **Packages Storage** và **Packages Network** nếu đã có quyền.
3. Hoặc **Workspace settings → Plans and billing** để kiểm tra số liệu workspace/repository khi giao diện hỗ trợ.
4. Xác minh allowances còn lại sau khi tính chung các workspaces/subscriptions liên quan.
5. Xem **spend controls / pay-as-you-go limits**, alert và người nhận thông báo vượt mức.
6. Đối chiếu ngày chốt chu kỳ và giá theo hợp đồng trước khi tính ngân sách.

### 12.3. Ví dụ tính vượt mức

**Giả định độc lập:** một organization chỉ có **một** Standard workspace được tính trên cùng meter, không có prepaid packs hoặc allowance bổ sung, và trong kỳ đo:

- Storage đang tính: **4 GB**.
- Packages Network: **10 GB**.
- Standard allowance: 1 GB storage + 5 GB network.
- Overage giá tham khảo: USD 0,35/GB/tháng storage và USD 0,70/GB network.

```text
Storage vượt = max(0, 4 - 1) = 3 GB
Network vượt = max(0, 10 - 5) = 5 GB

Storage overage minh họa = 3 × 0,35 = 1,05 USD
Network overage minh họa = 5 × 0,70 = 3,50 USD
Tổng minh họa = 4,55 USD trước thuế/điều chỉnh hợp đồng
```

Đây chỉ là **bài tập số học** cho một kỳ/điều kiện giả định. Storage có thể được tính theo mức sử dụng qua thời gian và chia sẻ blob/layers; không nên lấy tổng `docker images` trên laptop để suy ra hóa đơn registry. Với organization có nhiều workspaces, allowances thực tế có thể được gộp.

### 12.4. Vì sao network có thể tăng mạnh?

Nếu một image 1 GB được kéo về 100 lần bởi runners và deployment hosts, network egress có thể lớn hơn nhiều so với storage cho một bản image. Tương tự, package Maven/PyPI/npm được tải lại liên tục từ CI có thể tăng network usage.

Khi lựa chọn triển khai:

- Cân nhắc cache packages/image layers phù hợp, nhưng **không cache secrets**.
- Tránh rebuild và republish một tag vô hạn.
- Dọn version/tag cũ theo retention policy và tác động đến rollback.
- Theo dõi mức tiêu thụ theo thời gian và ngưỡng cảnh báo.
- Không tự xóa package production khi chưa đánh giá consumer nào vẫn cần version đó.

### 12.5. Xóa và chi phí: hiệu ứng không tức thời

Đối với **container registry**, xóa image tag không nhất thiết giải phóng storage ngay: nhiều tags/manifests có thể cùng tham chiếu blob/layer; background **garbage collection** thực hiện dọn các blob không còn được tham chiếu. Vì vậy không kết luận “đã xóa tag thì hóa đơn phải giảm ngay lập tức”.

Tài liệu Packages cũng nêu khi **xóa repository**, các packages liên kết có thể **không truy cập được** nhưng được giữ trong hệ thống **tối đa 30 ngày và vẫn tính storage charge**; tên image có thể chưa tái sử dụng được trong thời gian đó. Ngược lại, với **xóa workspace**, tài liệu nói packages được giữ tạm tới 30 ngày nhưng không tính storage cho thời gian giữ này. Nếu dự định xóa repo, cân nhắc dọn packages theo đúng quyền/quy trình **trước khi xóa repo**, đồng thời tránh mất bản release còn dùng.

Nguồn: [Working with the container registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-container-registry/), [Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/).

## 13. Điều kiện số 11: giới hạn kỹ thuật và tính an toàn của release

Packages đã hỗ trợ nhiều định dạng, nhưng **không có nghĩa tương thích 100% với mọi API/feature của registry bên ngoài**.

### 13.1. Giới hạn container registry cần kiểm tra

Theo hướng dẫn Atlassian:

| Điểm kiểm tra | Giá trị/giới hạn được công bố | Hậu quả thực tế |
| --- | --- | --- |
| Maximum size mỗi image layer | **32 GB** | Layer lớn hơn có thể bị từ chối |
| Upload timeout | **7 phút** | Đường mạng chậm hoặc image/layer quá lớn dễ lỗi |
| OCI compatibility | **Chưa hỗ trợ 100%** | Không giả định mọi thao tác OCI Registry API đều dùng được |
| Direct DELETE API | **Không hỗ trợ** theo trang hướng dẫn | Dùng cách xóa do Bitbucket UI hỗ trợ |
| Registry tags APIs | Có giới hạn/không hỗ trợ theo hướng dẫn | Không tự sao chép scripts quản trị OCI registry khác |
| Tag delete và storage | Blob/layer có thể dùng chung; GC chạy nền | Storage không giảm ngay khi xóa tag |

**Không suy ra “32 GB cho cả image” từ giới hạn 32 GB mỗi layer.** Kích thước và thời gian upload vẫn phụ thuộc network, scanner, base images, registry policy và quotas.

### 13.2. Immutable container tags

Theo [Set up and use immutable tags in the container registry](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-immutable-tags-in-the-container-registry/):

- Mặc định container tags có thể **mutable** (tag có thể trỏ sang image digest khác).
- **Workspace admin** có thể chọn bảo vệ **tất cả tags** hoặc **một số tags khớp quy tắc RE2**.
- Tag đã bảo vệ không được ghi đè; xóa tag bảo vệ bị hạn chế, ngoại lệ cho workspace admin theo chính sách.
- Quy tắc ảnh hưởng **toàn workspace** và chỉ áp dụng **container registry**, **không tự áp dụng** cho npm/Maven/PyPI/NuGet.
- Nên đặc biệt cân nhắc immutable tags cho `v1.2.0`, `release-2026-12`, `prod` hoặc tag release ổn định, theo quy trình thật.

**Điều kiện kiểm tra:** team có cần bảo đảm tag release không bị overwrite không? Nếu có, phải kiểm tra **workspace-level immutable tag settings** trước lần publish. Không thể thay hoàn toàn quy tắc này bằng cam kết “mọi người sẽ không push lại tag”.

### 13.3. Tính toàn vẹn, provenance và security

Một version đã xuất hiện trong Packages **không tự bảo đảm**:

- Mã đã qua merge checks và code review.
- CI chạy test trên **đúng source commit**.
- Artifact không chứa vulnerability hoặc embedded credentials.
- Artifact được ký, có SBOM hoặc đạt policy supply-chain.
- Image tag không bị overwrite khi tag đang mutable.
- Production deploy dùng đúng digest/version đã được kiểm thử.
- Tất cả consumers đã có thể pull qua VPN/firewall/registry policy.

Xây dựng checklist release riêng: **commit SHA, build run, test status, scan result, package version/digest, approval, deployment environment, rollback artifact**.

## 14. Quy trình xác nhận GO / NO-GO trước khi sử dụng Packages

Một đội muốn đưa Packages vào release workflow cần câu trả lời **đủ bằng chứng** chứ không chỉ “giao diện có nút Packages”.

### 14.1. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Muốn dùng Bitbucket Packages"] --> PLAN{"Workspace Standard/Premium hợp lệ?"}
    PLAN -- "Không" --> NO["NO-GO: xử lý plan/billing"]
    PLAN -- "Có" --> ORG{"Linked đúng Atlassian organization?"}
    ORG -- "Chưa / không rõ" --> VERIFY["VERIFY: workspace/org admin kiểm tra"]
    ORG -- "Có" --> TYPE{"Loại package được hỗ trợ?"}
    TYPE -- "Không" --> ALT["NO-GO cho native registry: đánh giá external registry"]
    TYPE -- "Có" --> REPO{"Repository admin tạo record?"}
    REPO -- "Không" --> ROLE["VERIFY: quyền repo và tên package"]
    REPO -- "Có" --> AUTH{"Scope/visibility/token phù hợp?"}
    AUTH -- "Không" --> FIX["VERIFY: cấp đúng quyền tối thiểu"]
    AUTH -- "Có" --> BILL{"Đã duyệt quotas, chi phí, retention?"}
    BILL -- "Không" --> BUDGET["VERIFY: billing admin xác nhận"]
    BILL -- "Có" --> LAB["Thử pull/publish trong repo lab"]
    LAB --> TEST{"Test thực tế đạt?"}
    TEST -- "Không" --> DIAG["Chẩn đoán network, registry, auth"]
    TEST -- "Có" --> GO["GO: triển khai theo policy có review"]
```

### 14.2. Checklist tiền triển khai

| # | Điều kiện | Ai xác nhận | Bằng chứng đủ tốt | Trạng thái |
| --- | --- | --- | --- | --- |
| 1 | Bitbucket **Cloud**, workspace đúng | Repo owner | URL và workspace slug | PASS/FAIL/UNKNOWN |
| 2 | Plan **Standard/Premium** hoạt động | Billing admin | Plan details/subscription | PASS/FAIL/UNKNOWN |
| 3 | Annual/contract/rollout (nếu áp dụng) | Billing/admin/Support | Subscription + Packages UI | PASS/FAIL/UNKNOWN |
| 4 | Workspace linked đúng organization | Workspace/org admin | Link status đã kiểm tra | PASS/FAIL/UNKNOWN |
| 5 | Registry type được hỗ trợ | Tech lead | Docs theo package type | PASS/FAIL/UNKNOWN |
| 6 | Package name/namespace phù hợp | Package owner | Quy ước tên, không xung đột | PASS/FAIL/UNKNOWN |
| 7 | Repository liên kết đúng | Repo admin | Package record UI | PASS/FAIL/UNKNOWN |
| 8 | Quyền tạo record (Admin) | Repo admin | Admin role tương ứng | PASS/FAIL/UNKNOWN |
| 9 | Quyền publish/consume | Repo owner | Write/Read + visibility | PASS/FAIL/UNKNOWN |
| 10 | Token scopes/expiry phù hợp | CI/security owner | Scopes read/write, vault reference | PASS/FAIL/UNKNOWN |
| 11 | CI native token dùng đúng repo | CI owner | Biến hiện diện và thử trong lab | PASS/FAIL/UNKNOWN |
| 12 | Network/proxy/TLS tương thích | Runner/network owner | HTTP/TLS check từ môi trường thật | PASS/FAIL/UNKNOWN |
| 13 | Package manager version tương thích | Maintainer | Phiên bản client được hỗ trợ | PASS/FAIL/UNKNOWN |
| 14 | Quota và spend controls được duyệt | Billing admin | Packages Storage/Network meters | PASS/FAIL/UNKNOWN |
| 15 | Chính sách tags/versions/retention | Release owner | Quy ước release và immutable rules | PASS/FAIL/UNKNOWN |
| 16 | Test tạo/publish/pull trên **lab** | Developer/CI owner | Build/run ID + package version | PASS/FAIL/UNKNOWN |
| 17 | Truy vết commit và kiểm soát release | Tech lead/SRE | SHA → pipeline → digest/version | PASS/FAIL/UNKNOWN |
| 18 | Kế hoạch thu hồi/xóa/rollback | SRE/release owner | Runbook, owner, version fallback | PASS/FAIL/UNKNOWN |

**Cách chấm:** ghi **PASS** chỉ khi có bằng chứng trong đúng workspace/repo; **FAIL** khi điều kiện không đạt; **UNKNOWN** khi không có quyền hoặc chưa xác minh. Đừng chuyển UNKNOWN thành PASS dựa trên dự đoán.

### 14.3. Mẫu kết luận

```text
Workspace: acme-engineering (giả định)
Repository: checkout-api-training (giả định)
Package type: Container
Plan: Standard/Premium — cần có bằng chứng thực tế
Organization link: verified / not verified
Repository Admin: verified / not verified
Package record: created / missing
Visibility: Private / Internal
Publish/Read permissions: verified / not verified
Authentication: native Pipelines / API token
Network/TLS: verified / not verified
Current Packages Storage / Network allowance: (theo billing)
Retention/immutable rules: approved / pending
Trial publish/pull outcome: pass / fail / not attempted
Decision: GO / NO-GO / NEEDS VERIFICATION
Owner and date:
```

## 15. Bảng chẩn đoán lỗi điều kiện sử dụng

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra đúng |
| --- | --- | --- |
| Không thấy mục Packages | Plan Free, billing/organization chưa sẵn sàng, thiếu quyền hoặc rollout khác | Kiểm tra đúng workspace, plan, linked org, quyền |
| Workspace Standard nhưng không dùng được | Subscription/trial/annual migration hoặc org linking chưa xác minh | Billing admin kiểm tra subscription, Support nếu cần |
| Có menu Packages nhưng không có Create | Không có repository admin role | Nhờ repo admin kiểm tra, không cấp workspace Admin vô điều kiện |
| Tạo package bị từ chối | Chưa chọn repo đúng, tên không hợp lệ/trùng, quyền admin thiếu | Đọc lỗi UI và docs registry type |
| Push báo package/image not found | Chưa tạo package record, sai tên hoặc workspace slug | Kiểm tra record/namespace/repository |
| Docker push `401 Unauthorized` | Chưa login, token hết hạn/không hỗ trợ auth | Kiểm tra login và token lifecycle |
| Docker push `403 Forbidden` | Thiếu Write repo hoặc scope write:package | Xem repo role + token scopes |
| Docker pull Private bị 403 | User không có Read repo hoặc thiếu read scope | Kiểm tra linked repository |
| Workspace member không pull Internal được | Không thuộc workspace tương ứng, thiếu auth hoặc package còn Private | Xem visibility, membership và read scope |
| Native Pipelines token không dùng được cho repo B | Native auth chỉ scoped package của repo đang chạy | Dùng visibility/credential cross-repo phù hợp |
| Token có write scope nhưng publish fail | Scope không thay quyền Write repo hoặc package chưa tạo | So cả hai điều kiện |
| Maven/npm/pip/NuGet login thất bại | Sai registry URL, client config/username format/token | Mở hướng dẫn đúng registry type |
| npm package không xuất hiện | Package scope/name không khớp record hoặc publish chưa đạt | Kiểm tra `package.json`, scope registry và log |
| Maven version không resolve | Group ID/artifact ID/repo URL sai, credentials thiếu | Kiểm tra `pom.xml`, settings, registry URL |
| PyPI package không cài được | Package normalization/version, index URL hoặc auth sai | Kiểm tra `pip`/`twine`/`uv` theo docs |
| NuGet source/auth sai | Sai source URL hoặc token/client version | Xem docs NuGet và package source |
| Registry DNS không phân giải | Network/proxy/firewall hoặc hostname sai | DNS từ chính runner/consumer |
| Registry TLS certificate error | Proxy interception hoặc CA trust sai | Kiểm tra chain/CA, không tắt TLS verify |
| Push image layer lớn thất bại | Vượt 32 GB/layer hoặc upload timeout 7 phút | Kiểm tra sizes, mạng và tối ưu Dockerfile |
| Không xóa được immutable tag | Workspace-level immutable protection | Đọc rules; chỉ workspace admin xử lý ngoại lệ |
| Không thấy trace pipeline trên package version | Publish từ CLI ngoài native Pipelines auth hoặc metadata chưa cập nhật | Kiểm tra cách auth và pipeline run |
| Package version đã xóa nhưng storage chưa giảm | Shared blobs và GC chạy nền | Theo dõi meter sau cleanup, không xóa hàng loạt |
| Storage/network charge tăng bất ngờ | Nhiều phiên bản, pulls thường xuyên, organization pooling | Xem Usage → Meters, downloads và usage trend |
| Repo bị xóa nhưng package name chưa dùng lại được | Retention tối đa 30 ngày sau repo deletion | Kiểm tra policy, liên hệ Support trước khi tạo trùng |
| Có package nhưng deployment fail | Host deploy không có auth/route hoặc image/version không hợp lệ | Test pull từ deployment environment và kiểm tra digest |
| Package chứa credentials | Artifact bị đóng gói nhầm secret | Thu hồi/rotate secret, xử lý incident và package theo policy |

### 15.1. Cách khoanh vùng lỗi

1. **Plan & organization:** menu/tính năng có khả dụng không?
2. **Repository linkage:** record đã tồn tại chưa, có đúng repo không?
3. **RBAC:** người thao tác có Admin/Write/Read phù hợp không?
4. **Token scopes:** read/write package có đúng và token còn hạn không?
5. **Client/endpoint:** registry hostname, package type, package ID và version đúng không?
6. **Network/TLS:** client thực sự kết nối được registry không?
7. **Runtime:** Docker layers, upload time, Gradle/npm/pip/dotnet behavior có tương thích không?
8. **Usage/retention:** quota/spend control/immutable rules có chặn không?
9. **Downstream:** publish xong nhưng consumer có lấy được và đúng artifact không?

Đừng “sửa nhanh” bằng cách công khai repository, chuyển package thành Internal, cấp Admin cho bot hoặc tắt SSL verification khi nguyên nhân chưa rõ.

## 16. Case study: đánh giá Packages cho nhóm Commerce

### 16.1. Bối cảnh

Nhóm quản lý:

```text
Workspace: acme-engineering
Repository A: checkout-api (private)
Repository B: order-service (private)
Package cần tạo: checkout-api (Container)
Consumer: staging deployment của checkout-api
Artifact dự kiến: image v1.4.2
Pipeline: Bitbucket Pipelines chạy cùng repo A
```

Business goal: build image từ commit đã review, lưu lại version để staging/production pull chính xác. Nhóm muốn giữ artifact private và không cần registry bên ngoài nếu Packages đáp ứng.

### 16.2. Cách kiểm tra tuần tự

| Bước | Tình huống giả định | Quyết định |
| --- | --- | --- |
| 1 | Workspace đang Premium, billing hoạt động | Plan PASS |
| 2 | Workspace linked organization đúng | Organization PASS |
| 3 | Container registry nằm trong năm loại hỗ trợ | Type PASS |
| 4 | Tech lead chỉ có Write, không phải repo Admin | **Không tự tạo record**; nhờ repo Admin |
| 5 | Repo Admin tạo `checkout-api`, visibility Private | Package record PASS |
| 6 | Pipeline repo A có native variables | Thử trong job lab sau khi review |
| 7 | Docker build+tests đạt, push `v1.4.2` thành công | Publish PASS |
| 8 | Staging host có token phù hợp nhưng chưa mở egress tới `crg.apkg.io` | **NO-GO cho deployment** đến khi network được duyệt |
| 9 | Network sau kiểm tra đã mở, staging pull theo digest | Consume PASS |
| 10 | Release policy yêu cầu immutable tag | Workspace admin cấu hình rules trước production |
| 11 | Billing admin xem usage và đặt alert | Cost control PASS |
| 12 | Security xác nhận image scan/commit provenance | Release readiness PASS |

**Bài học:** “publish được” là điều kiện cần nhưng chưa đủ để “sử dụng Packages cho release production”. Cần thêm consumer access, compliance, cost và rollback.

### 16.3. Khi dùng Internal để chia sẻ giữa repo

Sau đó nhóm `order-service` muốn tiêu thụ thư viện `@commerce/checkout-client` do repo A xuất bản, nhưng không được đọc source của repo A. Hai lựa chọn:

- **Private** và cấp Read repo A nếu chính sách cho phép.
- **Internal** để toàn bộ members workspace có thể đọc package nhưng **không mở source repo A**.

Trước khi chọn Internal, kiểm tra artifact không chứa mã hoặc dữ liệu chỉ dành cho một nhóm nhỏ. **Internal mở rộng phạm vi artifact**, không phải “private chỉ cho repo B”.

### 16.4. Phương án không phù hợp

Nếu doanh nghiệp yêu cầu **kho trung tâm cho loại artifact không nằm trong năm registry**, chẳng hạn lưu trực tiếp backup database/ZIP deployment không theo package protocol, không tự ép thành Bitbucket Packages. Đánh giá repository Downloads, artifact store hoặc registry bên thứ ba theo nhu cầu chức năng, retention, replication, data residency và policy.

## 17. Bài thực hành: kiểm tra điều kiện không tạo chi phí ngoài ý muốn

### 17.1. Chuẩn bị

Sử dụng **workspace/repository lab** có quyền được cấp. Không tự nâng plan, tạo token production hoặc publish package thật khi chưa được phê duyệt. Nếu thiếu quyền, hoàn thành bài theo hình thức **đánh giá lý thuyết và mô phỏng**, không bỏ qua kiểm soát.

1. Xác định workspace slug và repository liên kết, ghi chúng vào bảng bài tập.
2. Nhờ admin xác minh plan và org link; không lưu screenshot chứa billing secrets.
3. Chọn loại registry **Container** hoặc **npm** cho lab, dùng tên package thử nghiệm không trùng tên sản phẩm thật.
4. Ghi chính sách visibility dự kiến và đối tượng được phép consume.
5. Xác minh ai có Admin để tạo record, ai có Write publish, ai có Read pull.
6. Dự tính storage/network của lab và chọn ngưỡng ngân sách, người phê duyệt.
7. Ghi rõ khi nào cần tránh publish (ví dụ chưa có billing approval, chưa có quyền hoặc package type không hỗ trợ).

### 17.2. Nhiệm vụ A — điều kiện sản phẩm

- Giải thích vì sao Free plan không đủ cho native Packages.
- Nêu cách tìm plan và kiểm tra linked organization.
- Liệt kê đủ năm registry hiện được hỗ trợ.
- So sánh package registry với Git tags và Downloads.
- Nếu thấy bài blog nói Packages chỉ có container, xác định ngày bài blog và thông tin đã thay đổi.

### 17.3. Nhiệm vụ B — quyền và visibility

Điền bảng sau theo tài khoản lab (đây là **bài tự kiểm tra**, không ghi account ID/secret thật):

| Vai trò | Có quyền tạo record? | Có quyền publish? | Có quyền pull Private? | Có quyền pull Internal? |
| --- | --- | --- | --- | --- |
| Admin repo | ? | ? | ? | ? |
| Write repo | ? | ? | ? | ? |
| Read repo | ? | ? | ? | ? |
| Workspace member không có repo Read | ? | ? | ? | ? |
| Người ngoài workspace | ? | ? | ? | ? |

Giải thích vì sao `write:package:bitbucket` **không tự biến** người không có quyền Write thành publisher.

### 17.4. Nhiệm vụ C — kiểm tra xác thực và registry

1. Kiểm tra tài liệu registry type cần dùng.
2. Nêu token scopes cho consumer và publisher.
3. So sánh native Pipelines authentication với API token cho CI ngoài.
4. Trình bày cách xác minh kết nối `https://crg.apkg.io/v2/` mà không gửi token và vì sao HTTP 401 có thể là phản hồi hợp lệ.
5. Nếu lab đủ điều kiện và được phê duyệt, tạo **package record** bằng UI.
6. Tạo **một version nhỏ, không chứa secret**, publish và pull từ một môi trường lab.
7. Ghi version/digest, commit SHA và pipeline run nếu được hiển thị.
8. Nếu chưa được duyệt publish, **không thực hiện bước 5–7**, ghi trạng thái “Not attempted — waiting for authorization” và vẫn hoàn thành checklist điều kiện.

### 17.5. Nhiệm vụ D — kiểm soát chi phí và release

1. Tra allowances của Standard và Premium tại mốc hiện hành.
2. Tính chi phí vượt mức minh họa cho 4 GB storage, 10 GB network trong giả định chỉ có một Standard workspace/organization và không có packs.
3. Giải thích vì sao xóa một tag container không nhất thiết giảm storage ngay.
4. Xác định ai có quyền đặt immutable container tag rules.
5. Kiểm tra có thể truy vết package version tới pipeline/commit không.
6. Đề xuất retention và rollback trước khi dọn artifacts.
7. Lập kết luận GO / NO-GO / NEEDS VERIFICATION với bằng chứng.

### 17.6. Rubric đánh giá

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| Plan & billing | Biết Standard/Premium và trạng thái subscription |
| Organization | Kiểm tra link với đúng organization |
| Package types | Kể đúng năm registry, chọn theo use case |
| Repository linkage | Hiểu record tạo trước khi publish và gắn repo |
| Permission | Admin/Write/Read phân biệt đúng |
| Visibility | Private vs Internal, hiểu không phải Public |
| Authentication | read/write scopes, token expiry, native Pipelines hạn repo |
| Network | Kiểm tra registry DNS/TLS/proxy từ đúng context |
| Quota | Biết Storage/Network và cost overage mẫu |
| Release integrity | Commit SHA, pipeline, version/digest, immutable tags |
| Security | Không ghi secret; không mở quyền hoặc TLS quá mức |
| Kết luận | GO/NO-GO/VERIFY có lý do và owner |

## 18. Câu hỏi tự kiểm tra

1. Bitbucket Packages khác Git tags và Pipelines artifacts ở điểm nào?
2. Packages đã Generally Available từ ngày nào?
3. Vì sao bài viết beta năm 2025 không phản ánh đầy đủ các loại registry hiện nay?
4. Packages hiện hỗ trợ mấy registry types? Kể tên.
5. Free plan có đáp ứng điều kiện Packages không?
6. Với Standard/Premium annual plan, tại sao phải kiểm tra workspace và billing thực tế thay vì lặp quy định beta cũ?
7. Việc liên kết Bitbucket workspace với Atlassian organization quan trọng thế nào?
8. Namespace package ở cấp workspace hay repository?
9. Mỗi package record được liên kết với đối tượng nào?
10. Ai có quyền tạo package record ban đầu?
11. Ai có quyền publish version? Ai được pull?
12. Token có `write:package:bitbucket` nhưng account chỉ có Read repo có đủ quyền push không?
13. Visibility mặc định của package mới là gì?
14. Internal package có cho phép thành viên workspace không có quyền repo nguồn đọc artifact không?
15. Internal có đồng nghĩa anonymous public download không?
16. Dùng scope nào khi chỉ muốn pull/install?
17. Vì sao nên dùng token có expiry và lưu trong secret manager?
18. Khi nào nên dùng `BITBUCKET_PACKAGES_USERNAME` và `BITBUCKET_PACKAGES_TOKEN`?
19. Native Pipelines credentials có tự mở quyền package của repository khác không?
20. Tại sao cần tạo record trên UI trước khi publish package?
21. HTTP 401 từ `/v2/` không có token luôn có nghĩa network hỏng không?
22. Packages Storage khác Packages Network như thế nào?
23. Standard và Premium có bao nhiêu GB storage/network included theo tài liệu được kiểm tra?
24. Cách tính minh họa overage 4 GB storage, 10 GB traffic trên Standard là bao nhiêu?
25. Vì sao network cost tăng khi cùng package được tải nhiều lần?
26. Container registry giới hạn mỗi layer bao nhiêu GB, và upload timeout bao lâu?
27. Container tag `latest` có mặc định immutable không?
28. Ai quản lý immutable tag rules và nó có áp dụng Maven/npm không?
29. Vì sao xóa container tag không lập tức giải phóng storage?
30. Repo bị xóa có thể làm packages còn tồn tại và ảnh hưởng billing thế nào?
31. Tại sao package publish thành công chưa chứng minh production đã sẵn sàng?
32. Những bằng chứng tối thiểu để đưa ra quyết định GO là gì?
33. Nếu thiếu quyền xem plan, cần ghi PASS hay UNKNOWN?
34. Khi package type không hỗ trợ hoặc network production chưa đạt, nên GO hay NO-GO?

## 19. Tài liệu tham khảo chính thức

### Khả dụng, điều kiện và quyền

- [Atlassian Support — Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/): plan Standard/Premium, registry types, repo-linked packages, Private/Internal, Admin/Write/Read, API token scopes và native Pipelines variables.
- [Atlassian — Linking Your Bitbucket Cloud Workspace to an Atlassian Organization](https://support.atlassian.com/bitbucket-cloud/kb/linking-your-bitbucket-cloud-workspace-to-an-atlassian-organization/): yêu cầu linking, giai đoạn migration và quản trị.
- [Atlassian — Bitbucket Licensing](https://www.atlassian.com/licensing/bitbucket): bảng allowances, pricing/overage, organization meters và annual plans.
- [Atlassian Support — Manage your plan and billing](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/): xem plan, subscription, billing administrators, usage meters và spend controls.
- [Atlassian Support — API token permissions](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/): scopes của token hiện hành.

### Định dạng package và phát hành

- [Atlassian — Working with the container registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-container-registry/): `crg.apkg.io`, tạo image record, Docker push/pull, layer/upload limits, xóa tags và garbage collection.
- [Atlassian — Set up and use immutable tags](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-immutable-tags-in-the-container-registry/): workspace rules, quyền admin và tag immutability.
- [Atlassian — Working with the npm registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-npm-registry/): npm package record, npm/Yarn clients, auth và publish.
- [Atlassian — Working with the Apache Maven registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/): Maven/Gradle, groupId/artifactId, `settings.xml` và version lifecycle.
- [Atlassian — Working with the PyPI registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-pypi-registry/): pip/twine/uv/Poetry, index URL và token.
- [Atlassian — Working with the NuGet registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-nuget-registry/): package source NuGet, client/auth và publish.
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): Bitbucket Pipelines variables và quy tắc bảo mật.

### Thông báo theo thời điểm (không thay thế documentation hiện hành)

- [03/12/2025 — Bitbucket Packages generally available](https://www.atlassian.com/blog/bitbucket/bitbucket-packages-container-registry).
- [13/04/2026 — Maven and npm support](https://www.atlassian.com/blog/bitbucket/bitbucket-packages-now-supports-maven-and-npm).
- [24/06/2026 — PyPI and NuGet support](https://www.atlassian.com/blog/bitbucket/bitbucket-packages-adds-pypi-and-nuget-support).

> **Ghi nhớ:** Để sử dụng **Bitbucket Cloud Packages** đúng và an toàn, hãy xác minh **Standard/Premium plan → linked Atlassian organization → registry type được hỗ trợ → package record gắn repository → Admin/Write/Read và Private/Internal → token đúng scopes → client/network/TLS → quota & billing → phát hành thử và truy vết release**. Không suy diễn từ bài beta cũ, không dùng token ghi cứng, không coi artifact đã publish là release đủ điều kiện triển khai, và chỉ kết luận **GO** khi từng điều kiện quan trọng có bằng chứng.
