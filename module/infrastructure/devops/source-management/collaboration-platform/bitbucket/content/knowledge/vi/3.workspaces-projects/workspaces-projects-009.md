# Quy ước đặt tên, quyền sở hữu và bàn giao quản trị trên Bitbucket

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xây dựng quy ước đặt tên nhất quán cho **workspace, project, repository, nhóm quyền, branch và tag** trên Bitbucket.
2. Phân biệt **chủ sở hữu nghiệp vụ**, **người phụ trách kỹ thuật** và **tài khoản có quyền quản trị** trên nền tảng.
3. Thiết kế ma trận trách nhiệm, phân quyền tối thiểu và cơ chế người thay thế khi một maintainer hoặc quản trị viên vắng mặt.
4. Thực hiện quy trình **bàn giao quản trị** gồm kiểm kê, chuyển trách nhiệm, xác minh quyền truy cập, thay thế thông tin xác thực và thu hồi quyền cũ.
5. Nhận diện tác động của đổi tên, chuyển nhóm sở hữu hoặc thay đổi quyền đối với pull request, Bitbucket Pipelines, webhook, runner và quy trình phát hành.

Bài thuộc chương **Workspace và project** của mô-đun **COLLABORATION_BITBUCKET**. Trọng tâm là cách tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git và quyền truy cập, để những bước tiếp theo như quản lý branch, pull request, code review, merge checks, Pipelines và bảo mật mã nguồn có người chịu trách nhiệm rõ ràng.

> **Phạm vi:** Các ví dụ hướng tới **Bitbucket Cloud**. Bitbucket Data Center, các gói dịch vụ và cấu hình Atlassian có thể dùng tên vai trò, phạm vi quyền và cơ chế quản lý người dùng khác. Các tên và cấu hình trong bài là **đề xuất quản trị**, không mặc định là tính năng hoặc quy tắc mà Bitbucket tự áp dụng.

## 1. Vì sao cần quy ước và quyền sở hữu ngay từ đầu?

Giả sử tổ chức có năm nhóm phát triển, mỗi nhóm tự tạo repository theo sở thích:

- `NewRepo`, `service-final`, `app2` và `backend-copy` không cho biết hệ thống hoặc chức năng.
- Repo có chủ sở hữu là một tài khoản cá nhân đã nghỉ việc.
- Không rõ ai được sửa branch restrictions, phê duyệt PR hoặc quản lý khóa triển khai.
- Một pipeline hoặc webhook vẫn dùng token do người cũ tạo, nhưng không ai biết phạm vi quyền và thời hạn của nó.

Hệ quả không chỉ là khó tìm mã. Một thay đổi nhỏ cũng có thể bị chậm do không biết ai phải review, ai có quyền khắc phục lỗi CI/CD hoặc ai chịu trách nhiệm khi production gặp sự cố.

**Quy ước đặt tên** giúp nhận diện tài nguyên. **Quyền sở hữu** xác định ai chịu trách nhiệm về tài nguyên đó. **Bàn giao quản trị** bảo đảm trách nhiệm và khả năng vận hành tiếp tục khi nhân sự, nhóm hoặc phạm vi sản phẩm thay đổi. Cả ba thành phần cần được thiết kế cùng nhau.

### 1.1. Các cấp đối tượng cần quản trị

```mermaid
flowchart TB
    O["Tổ chức / đơn vị quản trị danh tính<br/>(nếu có)"] --> W["Workspace: acme-engineering"]
    W --> P1["Project: COMMERCE<br/>Commerce Platform"]
    W --> P2["Project: PLATFORM<br/>Platform Services"]
    P1 --> R1["Repository: checkout-api"]
    P1 --> R2["Repository: catalog-api"]
    P2 --> R3["Repository: shared-ci-templates"]
    P2 --> R4["Repository: infra-modules"]
    R1 --> G["Branch • PR • Pipeline • Webhook"]
```

Ở Bitbucket Cloud:

| Cấp | Câu hỏi quản trị chính | Ví dụ |
| --- | --- | --- |
| **Tổ chức/danh tính Atlassian** | Ai quản lý tài khoản, chính sách đăng nhập và vòng đời nhân sự nếu tổ chức có cấu hình này? | Nhóm quản trị danh tính doanh nghiệp. |
| **Workspace** | Nhóm/tổ chức nào tập hợp repository và quản lý thành viên, quyền truy cập? | `acme-engineering`. |
| **Project** | Các repository thuộc dòng sản phẩm hoặc năng lực nào? | `COMMERCE` – Commerce Platform. |
| **Repository** | Mã và lịch sử thay đổi của dịch vụ/thành phần nào? | `checkout-api`. |
| **Branch/PR** | Thay đổi nào đang phát triển, được ai review và hợp nhất theo chính sách gì? | `feature/COM-142-tax-rule`. |
| **Tích hợp** | Hệ thống nào có thể đọc mã, chạy CI/CD hoặc thực hiện hành động thông qua token/webhook/runner? | Bitbucket Pipelines, dịch vụ kiểm thử. |

Quyền quản trị Atlassian organization, quyền quản trị workspace, quyền repository và quyền dịch vụ tích hợp **không nên được coi là đồng nhất**. Hãy xác minh tính năng và vai trò thực tế của môi trường triển khai.

## 2. Thiết kế quy ước đặt tên

Một quy ước hiệu quả cần **dễ đọc, dễ đoán, nhất quán và bền vững** khi thay đổi nhân sự hoặc công nghệ. Tên nên mô tả trách nhiệm lâu dài của thành phần, không gắn với một người hoặc một chiến dịch ngắn hạn.

### 2.1. Quy tắc chung

Đề xuất bộ nguyên tắc:

1. Dùng từ ngắn, có ý nghĩa và phổ biến trong tổ chức; thống nhất ngôn ngữ đặt tên trong toàn bộ workspace.
2. Với **slug** dùng trong URL và lệnh Git, ưu tiên chữ thường, số và dấu gạch ngang `-` nếu giao diện cho phép.
3. Không dùng khoảng trắng, ký tự đặc biệt hoặc dấu tiếng Việt trong slug nếu không cần thiết; **tên hiển thị** có thể thân thiện hơn.
4. Không đặt tên theo chủ tài khoản cá nhân, trạng thái tạm thời (`new`, `latest`, `final-v2`), tên máy hoặc mật khẩu.
5. Tránh tên quá chung (`backend`, `repo1`) hoặc quá chi tiết về cấu trúc triển khai dễ đổi (`java8-service-prod-final`).
6. Có từ điển viết tắt được nhóm thống nhất: `api`, `web`, `infra`, `docs`, `sdk`. Không dùng hai chữ viết tắt khác nhau cho cùng khái niệm.
7. Kiểm tra giới hạn, tính duy nhất và ký tự hợp lệ của trường trong giao diện Bitbucket **trước khi tạo**, vì slug, project key và branch Git có quy tắc khác nhau.

### 2.2. Quy ước workspace

Workspace là ranh giới cộng tác và quản lý tài nguyên quan trọng. Tên cần thể hiện **đơn vị hoặc phạm vi dài hạn**.

| Tình huống | Tên gợi ý | Vì sao |
| --- | --- | --- |
| Workspace chính của bộ phận kỹ thuật | `acme-engineering` | Ổn định dù thành viên thay đổi. |
| Workspace sandbox được quản lý | `acme-dev-sandbox` | Phân biệt vùng thử nghiệm với vùng vận hành chính. |
| Workspace của một người cụ thể | `anhs-team-final` | **Không khuyến nghị**: khó bàn giao và hiểu sai quyền sở hữu. |
| Workspace không rõ mục đích | `workspace-02` | **Không khuyến nghị**: thiếu ngữ cảnh sử dụng. |

Không tạo workspace mới cho từng microservice hoặc từng môi trường chỉ vì muốn chia tên đẹp. Quyết định tách workspace cần căn cứ **ranh giới quyền truy cập, chính sách quản trị, vòng đời tài nguyên và nhu cầu cô lập**, sau khi cân nhắc chi phí vận hành.

**Tên hiển thị và slug:** Một số trường tên hiển thị có thể khác với định danh dùng trong URL. Hãy ghi rõ cả hai trong tài liệu quản trị. Không giả định đổi tên hiển thị sẽ tự động giữ nguyên hoặc thay đổi mọi URL và tích hợp theo cách mong muốn.

### 2.3. Quy ước project và project key

Project nhóm các repository liên quan đến một sản phẩm, miền nghiệp vụ hoặc nền tảng dùng chung. Project nên đủ rộng để có ý nghĩa quản trị nhưng đủ hẹp để biết đội chịu trách nhiệm.

| Project display name | Project key minh họa | Nhóm repository |
| --- | --- | --- |
| Commerce Platform | `COMMERCE` | `checkout-api`, `catalog-api`, `order-events` |
| Identity Services | `IDENTITY` | `auth-api`, `identity-web` |
| Platform Engineering | `PLATFORM` | `infra-modules`, `ci-templates` |

Project key là **định danh riêng** với tên hiển thị và cần tuân thủ ràng buộc của giao diện/phiên bản Bitbucket đang dùng. Nếu dùng mã issue tracker như `COM-142`, cần xác nhận mã đó thuộc hệ thống issue nào; **project key của Bitbucket và project key của Jira không nhất thiết giống nhau**.

Không dùng project như một cách thay thế chính sách quyền truy cập khi nền tảng/gói dịch vụ không hỗ trợ phân quyền mong muốn ở cấp đó. Tài liệu quản trị phải ghi rõ quyền được áp dụng ở **workspace, project hoặc repository** nào.

### 2.4. Quy ước repository

Mẫu tên đơn giản:

```text
<domain>-<component>[-<kind>]
```

Trong đó:

- `domain`: lĩnh vực hoặc sản phẩm nếu cần phân biệt, ví dụ `order`, `payment`, `identity`.
- `component`: dịch vụ hoặc thư viện cụ thể, ví dụ `checkout`, `events`, `client`.
- `kind`: loại thành phần khi hữu ích, ví dụ `api`, `web`, `infra`, `sdk`, `docs`.

Ví dụ có chủ đích:

| Repository | Chứa gì? | Owner đề xuất |
| --- | --- | --- |
| `checkout-api` | API xử lý thanh toán/đặt hàng | Nhóm Checkout. |
| `catalog-web` | Ứng dụng web hiển thị danh mục | Nhóm Catalog. |
| `payment-events` | Schema và thành phần xử lý sự kiện thanh toán | Nhóm Payments. |
| `infra-modules` | Module IaC dùng chung | Nhóm Platform. |
| `ci-templates` | Mẫu pipeline dùng chung | Nhóm Platform/DevEx. |

**Không lặp thông tin không cần thiết.** Nếu repo đã nằm trong project Commerce và mọi người đều biết bối cảnh, `checkout-api` thường rõ hơn `company-commerce-team-checkout-api-service`. Tuy nhiên, nếu thường xuyên tìm kiếm hoặc chuyển repo giữa các project, tiền tố miền có thể giúp tránh trùng tên và mất ngữ cảnh.

**Repository name không chứng minh quyền sở hữu.** Dù tên có `platform`, vẫn cần ghi rõ đội chịu trách nhiệm vận hành, dữ liệu mà repo ảnh hưởng, quy trình duyệt và đầu mối xử lý sự cố.

### 2.5. Quy ước branch, tag và tên nhóm quyền

Những quy ước dưới đây giúp liên kết công việc quản lý mã với PR và CI/CD:

| Đối tượng | Mẫu gợi ý | Ví dụ | Ghi chú |
| --- | --- | --- | --- |
| Feature branch | `feature/<issue>-<slug>` | `feature/COM-142-cart-validation` | Mỗi thay đổi nên có mục tiêu rõ. |
| Bug fix branch | `fix/<issue>-<slug>` | `fix/COM-155-duplicate-order` | Phân biệt sửa lỗi với tính năng. |
| Hotfix branch | `hotfix/<issue>-<slug>` | `hotfix/COM-201-payment-timeout` | Gắn quy trình xử lý khẩn cấp. |
| Nhánh chính | `main` | `main` | Có thể dùng tên khác nếu repo đã có; tránh đổi tùy tiện. |
| Release tag | `v<major>.<minor>.<patch>` | `v2.3.1` | Phù hợp nếu sản phẩm theo Semantic Versioning. |
| Nhóm maintainer | `bb-<team>-maintainers` | `bb-checkout-maintainers` | Nhận diện nhóm có quyền quản lý repo theo chính sách. |
| Nhóm reviewer | `bb-<team>-reviewers` | `bb-checkout-reviewers` | Quyền xem/xét duyệt phải kiểm tra trong nền tảng. |

Các chuỗi trong bảng chỉ là quy ước nội bộ, **không tự tạo quyền**. Một branch tên `hotfix/*` cũng không mặc nhiên được phép bỏ qua merge checks. Khi cấu hình branch restrictions, trigger pipeline và quy tắc tên, hãy bảo đảm pattern trùng với tên nhánh thực tế.

Nếu nhóm dùng tên issue trong branch, cần chọn một chuẩn duy nhất và thống nhất với hệ thống quản lý công việc. Tránh nhúng dữ liệu khách hàng, bí mật, thông tin cá nhân vào tên nhánh hoặc tiêu đề PR vì chúng thường xuất hiện trong log và lịch sử hoạt động.

## 3. Tách quyền sở hữu khỏi quyền kỹ thuật trên nền tảng

Một tổ chức có thể có repo `checkout-api` do **nhóm Checkout sở hữu nghiệp vụ**, trong khi **người quản trị workspace** thuộc nhóm Platform. Hai vai trò này không thể thay thế nhau.

| Vai trò quản trị đề xuất | Trách nhiệm | Có bắt buộc là vai trò riêng trong Bitbucket không? |
| --- | --- | --- |
| **Business owner / service owner** | Xác định mục tiêu, mức độ rủi ro, yêu cầu bảo mật, người phê duyệt thay đổi lớn. | Không; là trách nhiệm tổ chức. |
| **Technical owner / maintainer** | Phụ trách kiến trúc, chất lượng mã, review, test và xử lý sự cố kỹ thuật. | Không nhất thiết; có thể được ánh xạ sang quyền repository và nhóm. |
| **Workspace administrator** | Quản lý cấu hình workspace, thành viên và quyền thuộc phạm vi cho phép. | Có quyền quản trị tương ứng trên Bitbucket, tùy phiên bản/gói. |
| **Repository administrator** | Quản lý cài đặt và các quyền ở repository khi được cấp. | Là quyền kỹ thuật; phạm vi và tên gọi cần kiểm tra. |
| **Security / identity administrator** | Quản lý danh tính, chính sách xác thực, thu hồi truy cập và đánh giá sự cố. | Có thể thuộc Atlassian organization/IdP hoặc hệ thống khác. |
| **CI/CD owner** | Chịu trách nhiệm pipeline, runner, bí mật triển khai và quyền truy cập môi trường. | Là trách nhiệm vận hành trải qua nhiều hệ thống. |
| **Backup owner** | Tiếp quản khi owner chính vắng mặt hoặc rời nhóm. | Do tổ chức phân công; phải có quyền phù hợp khi cần dùng. |

**Quyền hệ thống trả lời “ai có thể thực hiện thao tác?”; ownership trả lời “ai chịu trách nhiệm bảo đảm thao tác được thực hiện đúng?”**. Một cá nhân có quyền admin chưa chắc là người có thẩm quyền quyết định thay đổi nghiệp vụ.

### 3.1. Ma trận trách nhiệm RACI minh họa

RACI: **R – Responsible** (thực hiện), **A – Accountable** (chịu trách nhiệm cuối cùng), **C – Consulted** (được tham vấn), **I – Informed** (được thông báo).

| Hoạt động | Service owner | Tech lead | Workspace admin | Security/Identity | CI/CD owner |
| --- | --- | --- | --- | --- | --- |
| Chấp thuận tạo repository chứa dịch vụ mới | A | R | C | C | I |
| Tạo repo, áp dụng quy ước và cấu hình quyền ban đầu | C | A | R | C | I |
| Chọn chính sách review và merge checks | A | R | C | C | C |
| Quản lý kết nối CI/CD và quyền triển khai | C | C | I | C | A/R |
| Rà soát quyền thành viên định kỳ | A | C | R | C | I |
| Thu hồi quyền khi nhân sự rời nhóm | I | C | R | A | R (với token/runner liên quan) |
| Phê duyệt bàn giao ownership | A | R | R | C | C |

Đây là **ví dụ về phân công**, không phải phân quyền cố định của Bitbucket. Với các dòng có nhiều bên thực hiện, nhóm cần ghi rõ đơn vị điều phối và đầu ra; mỗi quyết định phải có **một người/vai trò A rõ ràng** trong ma trận áp dụng thực tế. Có thể điều chỉnh RACI cho tổ chức nhỏ, miễn không để hoạt động quan trọng thiếu người chịu trách nhiệm.

### 3.2. Phân quyền tối thiểu theo nhóm

Thay vì cấp quyền trực tiếp cho từng người ở nhiều repo, ưu tiên quản lý **nhóm** nếu workspace và phương thức quản trị danh tính hỗ trợ:

```text
Workspace: acme-engineering
Project: COMMERCE
Repository: checkout-api

Nhóm trách nhiệm nội bộ:
  bb-workspace-admins       -> quản trị workspace khi được cấp quyền
  bb-checkout-maintainers   -> quản lý cài đặt/merge theo chính sách
  bb-checkout-contributors  -> tạo nhánh và đóng góp mã
  bb-checkout-reviewers     -> review PR trong phạm vi được phép
  bb-security-auditors      -> truy cập chỉ đọc nếu chính sách cho phép
```

Không nên suy ra quyền chỉ từ tên nhóm: `bb-checkout-reviewers` được gọi là “reviewers” nhưng **quyền đọc, viết, phê duyệt và merge** vẫn phải được xác minh bằng cấu hình Bitbucket. Các cấp quyền chính xác có thể thay đổi theo Bitbucket Cloud/Data Center và gói dịch vụ.

Nguyên tắc vận hành:

- Chỉ cấp quyền **đọc** cho đối tượng cần quan sát mã, quyền **ghi** cho người thực sự phải đóng góp, quyền **quản trị** cho người chịu trách nhiệm cấu hình.
- Giảm cấp quyền trực tiếp nếu có thể; chuyển người dùng giữa các nhóm giúp dễ kiểm soát khi bàn giao.
- Tránh đặt quyền admin vào một người duy nhất. Cần có người hoặc quy trình thay thế đã được phê duyệt, không dùng chung tài khoản cá nhân.
- Giới hạn khả năng push trực tiếp vào nhánh chính bằng branch restrictions và dùng merge checks/review theo mức rủi ro.
- Rà soát **quyền hiệu lực** thay vì chỉ nhìn tên vai trò: một người có thể được cấp quyền từ nhiều cấp hoặc nhiều nhóm.
- Khi dùng Atlassian organization và hệ thống danh tính doanh nghiệp (SSO/SCIM hoặc tương đương), xác định rõ **nơi quản lý nhóm và quyền** để tránh cập nhật sai lớp.

> **Ví dụ rủi ro:** Reviewer được phê duyệt PR theo quy trình nhưng vô tình cũng có quyền bỏ qua kiểm tra nhánh ở một cấp khác. Việc có đủ approval không còn là bảo vệ hiệu quả nếu các đường bypass không được quản trị. Cần kiểm tra cả cài đặt restriction lẫn danh sách người có quyền đặc biệt.

## 4. Mỗi repository phải có hồ sơ ownership

Một bản ghi ownership có thể được quản lý trong danh mục nội bộ/tài liệu dự án. Bản ghi phải **có thể tra cứu được bởi người có trách nhiệm**, duy trì theo thay đổi và không chứa bí mật.

### 4.1. Các trường nên quản lý

| Trường | Mục đích | Ví dụ |
| --- | --- | --- |
| Workspace + project + repository | Định danh duy nhất tài nguyên trong phạm vi tổ chức | `acme-engineering / COMMERCE / checkout-api` |
| URL repository | Truy cập đúng repo và tránh nhầm slug | URL Bitbucket lấy từ giao diện |
| Business/service owner | Người chịu trách nhiệm sản phẩm hoặc dịch vụ | Nhóm Checkout, vai trò Product Owner |
| Technical owner | Nhóm chịu trách nhiệm kỹ thuật | Checkout Engineering |
| Primary maintainer và backup | Đầu mối liên hệ chính/thay thế | Vai trò hoặc nhóm liên lạc được quản lý |
| Workspace/repo admin | Ai có quyền quản trị và quản lý nhóm? | `bb-workspace-admins`, `bb-checkout-maintainers` |
| Phân loại dữ liệu | Mức độ nhạy cảm của mã, log và tích hợp | Internal |
| Branch chính và chính sách merge | Quy trình đưa mã vào dòng phát hành | `main`, yêu cầu PR + test |
| CI/CD và môi trường | Job, runner, secret, quyền triển khai có liên quan | Pipeline test và staging |
| Tích hợp | Webhook, token, ứng dụng bên ngoài | Webhook tới dịch vụ CI |
| Kênh hỗ trợ và runbook | Cách liên hệ khi pipeline lỗi, repo mất quyền | Kênh hỗ trợ nội bộ |
| Ngày rà soát gần nhất | Bằng chứng hồ sơ vẫn được bảo trì | Ngày trong kỳ rà soát |

Ví dụ một bản ghi kỹ thuật tối giản dưới dạng YAML **chỉ để minh họa tài liệu ownership** (không phải file cấu hình Bitbucket và không chứa thông tin xác thực):

```yaml
repository:
  workspace: acme-engineering
  project_key: COMMERCE
  slug: checkout-api
  default_branch: main

ownership:
  service_owner: checkout-product
  technical_owner: checkout-engineering
  primary_maintainer: checkout-maintainers
  backup_team: platform-engineering

governance:
  visibility: private
  change_process: pull-request
  ci_owner: checkout-engineering
  escalation: internal-checkout-oncall
  last_reviewed: "2026-12-01"
```

Ngày chỉ minh họa; khi áp dụng phải dùng ngày rà soát có thật. Hạn chế dùng email cá nhân làm đầu mối duy nhất; nên có kênh hỗ trợ hoặc nhóm thay thế có thể tiếp quản.

### 4.2. Điều kiện hoàn thành khi tạo mới repository

Khi khởi tạo repo, không dừng ở bước “Create repository”. Đầu ra quản trị tối thiểu gồm:

1. Định danh workspace/project/repo theo quy ước, chọn đúng mức riêng tư.
2. Nhóm owner kỹ thuật và service owner xác nhận trách nhiệm.
3. Primary và backup maintainer cùng cơ chế liên hệ/escalation.
4. Quyền truy cập theo nhóm được kiểm tra; tối thiểu một người có khả năng quản trị hợp lệ khi owner vắng mặt.
5. Nhánh chính, quy tắc PR, branch restrictions/merge checks đã được thiết kế phù hợp với tính năng đang có.
6. README chỉ dẫn mục đích repository, cách chạy thử, cách đóng góp hoặc nơi tìm runbook.
7. Pipeline/tích hợp/bí mật (nếu có) có owner và tài liệu về mục đích, phạm vi quyền.
8. Hồ sơ ownership được đăng ký vào nơi đội ngũ tra cứu và có kỳ rà soát.

Không bắt buộc tạo đầy đủ CI/CD cho một repo tài liệu nhỏ, nhưng nếu có pipeline/runner hoặc webhook thì phải biết ai quản lý chúng.

## 5. Bàn giao quản trị: chuyển trách nhiệm có kiểm chứng

Các tình huống phổ biến:

- Tech lead chuyển sang nhóm khác hoặc nghỉ việc.
- Nhóm Platform tiếp nhận repository vốn do một nhóm sản phẩm quản lý.
- Workspace bị tái cơ cấu hoặc sản phẩm chuyển từ nhóm thử nghiệm sang nhóm vận hành.
- Chủ sở hữu token/runner cũ không còn đủ quyền, nhưng pipeline vẫn phải chạy.
- Cần tiếp quản khẩn cấp khi người quản trị chính không thể truy cập.

**Bàn giao thành công** không chỉ là thêm tên người mới vào một nhóm. Người nhận cần **biết mình sở hữu tài nguyên nào, có thể thực hiện trách nhiệm gì và có đường khôi phục khi sự cố xảy ra**.

### 5.1. Giai đoạn A — Kiểm kê và xác nhận phạm vi

Người bàn giao và người nhận cùng lập danh sách trong đúng phạm vi được ủy quyền:

| Hạng mục | Câu hỏi bắt buộc |
| --- | --- |
| Workspace và project | Workspace nào, project nào? Các repo nào thuộc phạm vi? |
| Người/quyền truy cập | Ai hiện có quyền quản trị, ghi, review, merge, bypass? Quyền đến từ nhóm/cấp nào? |
| Branch/release | Nhánh chính là gì? Có branch restrictions, merge checks, tag hoặc lịch phát hành nào? |
| CI/CD | Pipeline nào đang chạy? Ai chỉnh được cấu hình, secrets và deployment permissions? |
| Webhook và tích hợp | Những endpoint và hệ thống ngoài nào nhận sự kiện? Ai sở hữu endpoint và thông tin xác thực? |
| Runner | Có self-hosted runner không? Ai giữ hạ tầng, cập nhật bảo mật và quyền mạng? |
| Bí mật/tài khoản dịch vụ | Token, SSH/deploy key, biến bảo mật có owner, phạm vi và phương án luân chuyển không? |
| Phụ thuộc khác | Có Jenkins, Jira, registry, Terraform, cơ sở dữ liệu hoặc môi trường triển khai liên kết không? |
| Vận hành | Runbook, cảnh báo, kênh trực, người phê duyệt sự cố và cơ chế rollback ở đâu? |

Phải xác định rõ **đích bàn giao**: chuyển quyền nghiệp vụ, quyền quản trị kỹ thuật, quyền triển khai, hay toàn bộ? Chuyển ownership mà không quản lý các token liên quan khiến quyền tác động thực tế vẫn nằm ở chủ cũ.

### 5.2. Giai đoạn B — Xác nhận người nhận và cấu hình quyền

1. Service owner hoặc đầu mối được ủy quyền phê duyệt phạm vi bàn giao và danh sách người nhận.
2. Xác định **primary owner** và **backup owner** mới, kênh liên hệ và thời điểm áp dụng.
3. Người quản trị hợp lệ cấp quyền qua cơ chế phù hợp: thành viên workspace/nhóm, quyền repo hoặc hệ thống quản lý danh tính.
4. Người nhận đăng nhập bằng **tài khoản của chính mình**, kiểm tra có thể đọc repository, xem cấu hình thuộc trách nhiệm và thực hiện các thao tác quản trị được cấp.
5. Nếu việc quản lý admin có tách biệt giữa Bitbucket workspace và Atlassian organization, phối hợp đúng nhóm quản trị ở từng cấp.
6. Không chuyển quyền bằng cách chia sẻ mật khẩu, phiên đăng nhập hoặc khóa SSH cá nhân của người bàn giao.

**Thứ tự quan trọng:** Cấp và kiểm tra quyền cho người nhận **trước khi** thu hồi quyền của người cũ. Nếu thu hồi admin cuối cùng khi chưa kiểm chứng quyền thay thế, có thể phải nhờ bộ phận hỗ trợ khôi phục quyền truy cập.

### 5.3. Giai đoạn C — Bàn giao các tích hợp DevOps

Bản ghi quyền sở hữu chỉ có giá trị khi các thành phần vận hành tiếp tục hoạt động:

**Bitbucket Pipelines**

- Xem file `bitbucket-pipelines.yml` và xác nhận nhánh/sự kiện nào kích hoạt pipeline quan trọng.
- Xác định ai sở hữu biến bảo mật ở phạm vi workspace/repository/deployment theo cấu hình thực tế.
- Kiểm tra quyền triển khai staging/production, người phê duyệt và đường rollback.
- Thực hiện chạy kiểm thử theo môi trường được cho phép; không dùng production làm nơi thử ngẫu nhiên.

**Webhook**

- Liệt kê URL endpoint, loại sự kiện đang đăng ký, chủ hệ thống nhận và phương thức xác minh yêu cầu.
- Kiểm tra hệ thống nhận vẫn chạy và người nhận bàn giao có quyền cấu hình/kiểm tra log khi sự kiện thất bại.
- Nếu webhook dùng secret gắn với chủ cũ, phối hợp thay thế an toàn và kiểm thử lại.

**Runner**

- Xác nhận máy chủ/nhóm hạ tầng phụ trách runner, phương thức cập nhật và giám sát.
- Kiểm tra runner còn đăng ký và có thể thực thi job thử nghiệm phù hợp.
- Rà soát quyền mạng, tài khoản dịch vụ, secret và phạm vi pipeline có thể sử dụng runner.

**Token, key và tài khoản dịch vụ**

- Lập danh sách theo **định danh, mục đích, owner, phạm vi quyền, thời hạn**; không chép giá trị bí mật vào biên bản.
- Ưu tiên cơ chế xác thực dành cho tích hợp hoặc tài khoản dịch vụ do tổ chức quản lý khi sản phẩm/chính sách hỗ trợ.
- Thay thế và thu hồi token/khóa gắn với tài khoản cá nhân cũ theo quy trình chuyển đổi đã được thử nghiệm.
- Nếu nghi bí mật bị lộ, xử lý theo quy trình ứng phó sự cố thay vì chỉ chuyển ownership trên giấy.

### 5.4. Giai đoạn D — Kiểm chứng độc lập

Người nhận tự thực hiện hoặc chứng kiến một số bài kiểm tra đại diện (trong repo/môi trường thử nghiệm hoặc nhánh được cấp phép):

| Bài kiểm tra | Bằng chứng mong đợi |
| --- | --- |
| Đăng nhập và xem repo private | Người nhận truy cập được bằng tài khoản của mình. |
| Xem/cập nhật cấu hình được phân quyền | Có thể thao tác trong giới hạn vai trò mới, không cần tài khoản người cũ. |
| Tạo nhánh và PR thử nghiệm | Có thể tham gia luồng code review theo chính sách. |
| Kiểm tra merge checks | PR chưa đủ điều kiện bị chặn hoặc hiện cảnh báo đúng như cấu hình/gói dịch vụ thực tế. |
| Pipeline CI chạy thành công | Kết quả gắn với commit và log có thể được người nhận xem. |
| Kiểm tra webhook/runner có liên quan | Có bằng chứng sự kiện được nhận hoặc job test thực thi đúng, không lộ secret. |
| Thử phương án escalation/khôi phục | Người nhận biết liên hệ ai khi mất quyền hoặc pipeline hỏng. |

**Không thử quyền phá hủy để “chắc chắn là admin”.** Dùng thao tác đọc, chỉnh sửa có thể hoàn tác hoặc môi trường thử nghiệm, và ghi nhận phần chưa thể thử vào biên bản.

### 5.5. Giai đoạn E — Thu hồi quyền cũ và chốt bàn giao

Sau khi người nhận xác minh thành công:

1. Cập nhật ownership record, runbook, kênh trực, người phê duyệt và đầu mối hỗ trợ.
2. Thu hồi quyền nhóm/repository/workspace không còn cần thiết của người bàn giao, theo ngày hiệu lực đã thống nhất.
3. Thay thế thông tin xác thực/tích hợp phụ thuộc chủ cũ và kiểm tra lại tác động lên CI/CD.
4. Kiểm tra không còn webhook, runner, token hoặc deployment permission “mồ côi”.
5. Lưu ngày, phạm vi, bằng chứng kiểm tra, người phê duyệt và các hạng mục còn mở trong hệ thống quản lý thay đổi nội bộ.
6. Xác nhận lại ít nhất một người có quyền tiếp quản khi người quản trị chính vắng mặt.

```mermaid
flowchart TD
    A["Xác định phạm vi<br/>và owner mới"] --> B["Kiểm kê repo, quyền,<br/>pipeline, webhook, runner"]
    B --> C["Phê duyệt<br/>bàn giao"]
    C --> D["Cấp quyền cho<br/>người nhận"]
    D --> E["Người nhận tự kiểm chứng<br/>repo và tích hợp"]
    E --> F{"Kiểm chứng đạt?"}
    F -- "Chưa" --> G["Khắc phục quyền/tích hợp<br/>và thử lại"]
    G --> E
    F -- "Đạt" --> H["Luân chuyển secret,<br/>thu hồi quyền cũ"]
    H --> I["Cập nhật ownership,<br/>biên bản và lịch rà soát"]
```

**Điều kiện đóng bàn giao:** Có owner chính và dự phòng, quyền hợp lệ, CI/CD quan trọng hoạt động hoặc có phương án xử lý đã được chấp nhận, quyền cũ được thu hồi, biên bản có thể tra cứu và các rủi ro còn tồn tại được giao người xử lý.

## 6. Thay đổi tên hoặc cơ cấu workspace/project/repository có rủi ro gì?

Quy ước tên nên được thống nhất sớm vì đổi tên/di chuyển tài nguyên có thể ảnh hưởng:

- **Git remote URLs:** Máy của developer, CI bên ngoài hoặc script triển khai có thể còn dùng URL cũ.
- **Webhook và tích hợp API:** Bộ lọc repository, workspace slug, đường dẫn hoặc ID có thể được lưu trong cấu hình ngoài.
- **Pipeline và runner:** Trigger, biến môi trường, deployment permissions hoặc cấu hình runner có thể phụ thuộc repo/workspace.
- **Quyền truy cập:** Repository chuyển phạm vi quản trị có thể cần cấu hình lại nhóm và branch restrictions.
- **Tài liệu:** README, wiki, dashboard, runbook, link PR/issue và bảng theo dõi phát hành có thể tham chiếu tên cũ.

Không giả định Bitbucket sẽ chuyển hướng mọi URL cũ hoặc tự động chuyển toàn bộ quyền/tích hợp sau đổi tên. Hành vi phụ thuộc loại thao tác và phiên bản sản phẩm.

### Quy trình đổi tên có kiểm soát

1. **Xác định lý do:** Tên cũ sai chính tả, thay đổi sản phẩm hay chỉ đổi người phụ trách? Nếu chỉ đổi owner, thường **không cần đổi slug**.
2. **Kiểm kê phụ thuộc:** URL remote, ứng dụng CI/CD, webhook, runner, scanner, tài liệu, deployment config và API client.
3. **Đánh giá quyền:** Ai có thể đổi tên, chuyển project/workspace? Ảnh hưởng đến mức riêng tư và quyền hiệu lực thế nào?
4. **Chọn thời điểm và phương án khôi phục:** Thông báo cho nhóm, tránh giai đoạn phát hành nhạy cảm.
5. **Thực hiện thao tác được hỗ trợ:** Dùng khả năng chính thức của Bitbucket và quyền hợp lệ; không tự suy diễn rằng có thể di chuyển repo giữa mọi workspace bằng một cú nhấp.
6. **Cập nhật client và tích hợp:** Ví dụ khi URL remote đã đổi và được xác minh:

   ```bash
   git remote -v
   git remote set-url origin git@bitbucket.org:acme-engineering/checkout-api.git
   git ls-remote origin
   ```

   Lệnh chỉ mang tính minh họa. Thay URL bằng địa chỉ mới thực sự lấy từ giao diện và bảo đảm repository đã được chuyển/đổi đúng.
7. **Kiểm thử trước khi đóng:** Clone mới, fetch, push trên nhánh thử nghiệm được phép, PR, pipeline, webhook và các đường dẫn phụ thuộc.
8. **Ghi nhận thay đổi:** Cập nhật danh mục ownership, tài liệu và lịch sử quyết định.

**Không dùng `git push --force` để giải quyết sự cố sai URL hoặc mất quyền.** Force push không sửa cài đặt remote/permission và có thể ghi đè lịch sử nhánh.

## 7. Tình huống thực tế: bàn giao repository khi trưởng nhóm chuyển việc

### Bối cảnh

Nhóm Checkout sở hữu repo `checkout-api` trong project `COMMERCE` thuộc workspace `acme-engineering`. Trưởng nhóm cũ đang có quyền repository admin; một pipeline triển khai staging dùng thông tin xác thực mà người đó quản lý. Trưởng nhóm mới bắt đầu nhiệm vụ sau một tuần. Nhóm dự kiến tiếp tục phát hành trong thời gian chuyển giao.

**Mục tiêu:** Không gián đoạn quyền review/merge và pipeline staging; bảo đảm người mới thực hiện được các nhiệm vụ quản trị mà không phụ thuộc tài khoản người cũ.

### Kịch bản bàn giao

| Thời điểm | Việc thực hiện | Người điều phối | Bằng chứng |
| --- | --- | --- | --- |
| Trước bàn giao | Kiểm kê repo, nhóm quyền, rules cho `main`, pipeline, webhook và secret liên quan. | Tech lead cũ + Platform | Danh sách tài nguyên và rủi ro. |
| Trước bàn giao | Xác nhận người nhận, backup và phê duyệt của service owner. | Service owner | Quyết định bàn giao. |
| Trong bàn giao | Workspace/repo admin hợp lệ cấp quyền phù hợp cho người nhận. | Workspace admin | Quyền truy cập được người nhận tự kiểm tra. |
| Trong bàn giao | Người nhận thực hiện PR test; xem trạng thái CI; kiểm tra quyền cấu hình theo phạm vi được giao. | Tech lead mới | PR và kết quả kiểm thử. |
| Trong bàn giao | CI/CD owner chuyển secret/tích hợp khỏi thông tin xác thực cá nhân nếu có thể; thử lại staging. | CI/CD owner | Pipeline run thành công. |
| Sau kiểm chứng | Thu hồi quyền không cần thiết của người cũ, cập nhật liên hệ và runbook. | Workspace admin + Security | Nhật ký thay đổi quyền và ownership record. |
| Kết thúc | Người nhận và service owner xác nhận bàn giao, liệt kê hạng mục còn mở. | Service owner | Biên bản đã chấp thuận. |

### Nếu phát hiện lỗi trong lúc bàn giao?

Ví dụ: người mới có thể xem repo nhưng **không thể truy cập cài đặt deployment**. Không kết luận rằng việc bàn giao đã hoàn tất. Trước tiên xác định quyền nào đang thiếu, quyền đó được quản lý ở lớp nào và ai được phép cấp; sau đó thử lại với tài khoản người nhận.

Nếu token triển khai phụ thuộc tài khoản cũ, cần lên lịch thay thế bằng cơ chế do nhóm quản lý và chạy kiểm chứng staging. Không sao chép token cũ vào file hoặc chat để “dùng tạm”. Nếu phát hiện đã có bí mật bị lộ, chuyển sang xử lý bảo mật theo quy trình của tổ chức.

**Bài học rút ra:** Repository không cần đổi tên chỉ vì tech lead thay đổi. Điểm cần thay đổi là ownership record, phân quyền, người chịu trách nhiệm vận hành và các thông tin xác thực liên quan.

## 8. Những sai lầm thường gặp và cách phòng tránh

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Tên repository theo tên người, “mới”, “final” | Khó tìm và không bền khi người phụ trách thay đổi | Đặt theo miền nghiệp vụ và trách nhiệm thành phần. |
| Không phân biệt display name, slug và project key | Nhầm URL, script và tích hợp khi đổi tên | Ghi rõ từng định danh và kiểm tra trong Bitbucket. |
| Chỉ một người có quyền admin | Mất khả năng vận hành khi người đó nghỉ/vắng | Có backup admin được duyệt và cơ chế khôi phục. |
| Gán owner theo tên cá nhân nhưng không có nhóm chịu trách nhiệm | Không có đường escalation hoặc người tiếp quản | Ghi service owner, technical owner và backup team. |
| Cấp admin hàng loạt để “khỏi bị chặn” | Tăng khả năng chỉnh nhầm/chiếm quyền | Phân quyền tối thiểu; kiểm tra quyền hiệu lực. |
| Dùng chung tài khoản quản trị | Không truy vết được người thao tác | Cấp tài khoản cá nhân hợp lệ và nhóm quyền; hạn chế tài khoản dịch vụ theo mục đích. |
| Bàn giao chỉ gồm tài liệu và danh sách password | Quyền/tích hợp cũ vẫn tồn tại hoặc thất lạc | Có thử nghiệm bằng tài khoản mới, luân chuyển secret, thu hồi quyền cũ. |
| Đổi workspace/repository slug mà không kiểm tra CI/CD | Fetch/push, webhook, deploy có thể ngừng chạy | Kiểm kê, cập nhật phụ thuộc và chạy kiểm tra end-to-end. |
| Tin rằng “approved PR” đồng nghĩa mọi merge checks đã thực sự được cưỡng chế | Bỏ qua kiểm soát do cấu hình/gói khác nhau | Xem chính sách hiện hành và thử hành vi chặn merge thực tế. |

## 9. Bài thực hành: thiết kế quản trị và mô phỏng bàn giao

**Bối cảnh:** Tổ chức giả định có hai nhóm, **Commerce** và **Platform**, cùng dùng Bitbucket Cloud. Commerce chịu trách nhiệm `checkout-api` và `catalog-web`; Platform duy trì `ci-templates` và `infra-modules`. Một maintainer của Commerce sẽ chuyển nhóm. Bạn cần chuẩn bị hồ sơ và kế hoạch bàn giao.

### Phần A — Thiết kế quy ước tên

1. Đề xuất một workspace, hai project, bốn repository theo quy tắc nêu ở phần 2.
2. Đặt tên ít nhất ba nhóm quyền cho developer, maintainer và người rà soát bảo mật.
3. Đưa ra mẫu tên feature/fix branch và ví dụ tag phát hành; giải thích vì sao không đưa tên cá nhân hoặc secret vào tên nhánh.
4. Viết một đoạn quy tắc ngắn (5–8 câu) để thành viên mới áp dụng khi tạo repository.

### Phần B — Thiết kế quyền sở hữu

1. Điền ownership record cho repo `checkout-api` gồm service owner, technical owner, primary/backup, nhánh chính, người quản lý CI/CD và kênh escalation.
2. Lập bảng quyền mong muốn: **read, write, administer, review/merge, deploy** cho các nhóm. Nêu rõ quyền nào được thiết lập trong Bitbucket và quyền nào thuộc hệ thống CI/CD hoặc quản trị danh tính bên ngoài.
3. Đặt quy định cho `main`: PR, review, kết quả CI và trường hợp khẩn cấp; ghi chú rằng khả năng cưỡng chế check phụ thuộc cấu hình/gói dịch vụ.

### Phần C — Mô phỏng bàn giao

1. Tạo checklist kiểm kê repo, quyền, pipeline, webhook, runner và secret.
2. Xác định ai phê duyệt bàn giao và ai là người nhận dự phòng.
3. Trình bày ít nhất ba bài kiểm tra **người nhận phải tự xác minh** trước khi thu hồi quyền cũ.
4. Soạn tiêu chí đóng bàn giao và danh sách rủi ro chưa giải quyết (nếu có).

**Nếu có workspace thực hành được cấp phép:** Có thể tạo repository demo private và thử kiểm tra quyền bằng tài khoản hợp lệ, không tự cấp admin trên tài nguyên dùng chung. **Nếu chỉ học lý thuyết:** Nộp sơ đồ và bảng quản trị mô phỏng; không cần tạo token, webhook hay runner thật.

### Tiêu chí đánh giá

| Tiêu chí | Đạt yêu cầu khi |
| --- | --- |
| Quy ước tên | Tên thể hiện đúng mục đích, thống nhất, không phụ thuộc cá nhân và phân biệt được display name/slug/key. |
| Ownership | Có service owner, technical owner, primary và backup rõ ràng. |
| Phân quyền | Thể hiện nguyên tắc tối thiểu và xác định chính xác nơi cấu hình mỗi loại quyền. |
| Handoff | Có kiểm kê, phê duyệt, cấp quyền trước, thử nghiệm, thu hồi quyền cũ và lưu bằng chứng. |
| DevOps | Đề cập tác động lên PR, merge checks, pipeline, webhook, runner, secret và phát hành. |
| Bảo mật | Không chia sẻ thông tin xác thực cá nhân hoặc dùng thao tác phá hủy để chứng minh quyền. |

## 10. Câu hỏi tự kiểm tra

**1. Vì sao không nên đặt tên repo theo người phụ trách?**  
Vì con người có thể chuyển vai trò, trong khi repository cần giữ định danh có ý nghĩa lâu dài. Ownership nên là bản ghi có thể cập nhật, không nhúng cứng vào slug.

**2. Project key có luôn giống Jira project key không?**  
Không. Hai hệ thống có các trường và ràng buộc riêng; chỉ dùng chung quy ước khi tổ chức đã xác minh và quyết định.

**3. Một người có quyền admin có đồng nghĩa người đó là service owner?**  
Không. Admin là quyền kỹ thuật. Service owner có trách nhiệm cuối cùng về phạm vi dịch vụ và các quyết định nghiệp vụ theo cơ cấu tổ chức.

**4. Vì sao phải cấp quyền người nhận trước khi thu hồi người bàn giao?**  
Để tránh mất khả năng truy cập và quản trị khi quyền cũ bị xóa, đồng thời có thể kiểm tra quyền mới trước lúc chốt.

**5. Chỉ thay tên owner trong tài liệu đã đủ chưa?**  
Chưa. Cần xem quyền hiệu lực, tài khoản, token/secret, pipeline, webhook, runner, runbook và khả năng tự vận hành của người nhận.

**6. Có cần đổi repo slug khi tech lead chuyển nhóm không?**  
Thông thường không. Nếu chức năng repository và phạm vi tổ chức vẫn giữ nguyên, cập nhật ownership và quyền phù hợp là đủ; đổi slug sẽ tạo thêm rủi ro cho tích hợp.

**7. Cách kiểm tra bàn giao hiệu quả hơn việc chia sẻ password là gì?**  
Người nhận đăng nhập bằng tài khoản của mình, xác minh khả năng đọc/cấu hình được cấp phép, thử quy trình PR và pipeline trên nhánh/môi trường phù hợp, sau đó thu hồi quyền của người cũ.

## Tóm tắt

Một cấu trúc Bitbucket dễ vận hành cần **tên rõ ràng**, **quyền sở hữu có người chịu trách nhiệm** và **quy trình bàn giao kiểm chứng được**. Workspace định nghĩa ranh giới cộng tác, project nhóm tài nguyên, repository lưu mã, trong khi ownership record cho biết ai quản lý chất lượng và hoạt động DevOps. Quyền truy cập cần tuân thủ nguyên tắc tối thiểu; khi bàn giao phải kiểm kê, cấp quyền, thử bằng tài khoản người nhận, luân chuyển bí mật và thu hồi quyền cũ. Các thói quen này giúp nhóm tiếp tục review, tích hợp và phát hành ổn định dù nhân sự hoặc cơ cấu tổ chức thay đổi.
