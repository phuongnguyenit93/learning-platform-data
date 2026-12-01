# Tự động nạp catalog từ repository và kiểm chứng cập nhật metadata

> **Chương:** Thực hành  
> **Học phần:** **DEVOPS_BACKSTAGE** — xây dựng cổng thông tin lập trình viên với Backstage, kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ. Bài thực hành tập trung đưa metadata của service từ repository vào Software Catalog tự động, sau đó cập nhật repository và xác minh portal phản ánh đúng thay đổi.

## 1. Mục tiêu và kết quả cần đạt

Trong bài này, bạn cấu hình Backstage để tự tìm repository trong GitHub organization có chứa file **catalog-info.yaml**, đăng ký entity vào Software Catalog và kiểm tra chu trình đồng bộ khi metadata thay đổi.

Sau khi hoàn thành, bạn có thể:

1. Giải thích vai trò của entity descriptor, Catalog Location, provider và catalog processor.
2. Tạo file catalog-info.yaml mô tả một Component với owner, system, lifecycle và annotations.
3. Cấu hình GitHub integration và GitHub discovery provider để tự động phát hiện repository.
4. Đăng ký provider vào Catalog backend và giới hạn repository được quét.
5. Kiểm tra entity, source location, ownership relation và metadata trên Backstage UI.
6. Thay đổi metadata trong repository, chờ đồng bộ và xác minh portal cập nhật.
7. Chẩn đoán lỗi credential, branch/path, schema, owner reference, schedule và entity trùng.
8. Áp dụng quyền truy cập tối thiểu và quy trình review an toàn cho nguồn metadata.

**Kết quả cuối:** Component **orders-api** xuất hiện trong Software Catalog từ repository đã được provider phát hiện. Khi catalog-info.yaml được cập nhật trên branch đã cấu hình, các trường metadata mới được phản ánh trên entity tương ứng mà không cần nhập lại entity thủ công.

## 2. Mô hình hoạt động

Software Catalog lưu các entity mô tả phần mềm và quan hệ giữa chúng. Một entity thường được khai báo bằng YAML descriptor đặt trong source repository. Với GitHub discovery provider, Backstage định kỳ tìm repository phù hợp trong organization, phát hiện file catalog descriptor và đưa các location tương ứng vào Catalog.

Luồng tổng quát:

~~~mermaid
flowchart TD
    A["GitHub organization"] --> B["Repository discovery provider"]
    B --> C["Tìm catalog-info.yaml"]
    C --> D["Catalog Location"]
    D --> E["Catalog processing"]
    E --> F["Validate descriptor"]
    F --> G["Resolve entity references"]
    G --> H["Software Catalog"]
    H --> I["Backstage UI / API"]
    J["Commit metadata update"] --> A
    I --> K["Verify updated fields and relations"]
    K --> H
~~~

Các thành phần có trách nhiệm khác nhau:

| Thành phần | Vai trò |
|---|---|
| catalog-info.yaml | Khai báo entity và metadata trong repository |
| GitHub integration | Cung cấp kết nối tới GitHub API và credential |
| GitHub discovery provider | Tìm repository phù hợp và tạo/cập nhật catalog locations |
| Catalog Location | Chỉ ra nguồn descriptor mà Catalog cần đọc |
| Catalog processor | Đọc, validate, chuẩn hóa descriptor và phân giải reference |
| Software Catalog | Lưu entity cùng quan hệ đã xử lý |
| Backstage UI | Hiển thị entity, owner, system, source và metadata |

Cần phân biệt **repository discovery** với **entity processing**. Discovery tìm repository và nguồn descriptor; Catalog processing đọc nội dung YAML tại location và cập nhật entity. Repository mới có thể phải chờ chu kỳ discovery, trong khi location đã biết có thể được refresh để đọc nội dung mới.

## 3. Chuẩn bị môi trường lab

### 3.1. Yêu cầu

- Một Backstage app đã chạy được với backend Catalog.
- Một GitHub organization dành cho lab.
- Một repository trong organization, ví dụ **orders-api**, có quyền đọc từ Backstage backend.
- Branch mặc định hoặc branch phát hành đã thống nhất, ví dụ **main**.
- Một GitHub token hoặc GitHub App credential có quyền tối thiểu để đọc organization/repository metadata và nội dung descriptor.
- Một Group entity đã có trong Catalog để làm owner, ví dụ **group:default/platform-team**.
- Quyền truy cập Backstage UI và backend logs.

Dùng repository thử nghiệm hoặc repository đã được phê duyệt. Không đưa token, password, private key hay dữ liệu production nhạy cảm vào Git.

### 3.2. Xác định thông tin lab

| Thông tin | Giá trị ví dụ |
|---|---|
| GitHub host | github.com |
| Organization | acme-platform |
| Repository | orders-api |
| Catalog descriptor path | /catalog-info.yaml |
| Branch | main |
| Component name | orders-api |
| Initial owner | group:default/platform-team |
| System | commerce |

Thay các giá trị ví dụ bằng giá trị thực trong môi trường lab. Tên repository trong URL GitHub có thể giữ kiểu chữ theo SCM; metadata.name của entity nên dùng chữ thường và dấu gạch ngang theo quy ước định danh Catalog.

### 3.3. Kiểm tra Group owner

Catalog cần phân giải được entity reference trong spec.owner. Mở Catalog và tìm **Group:default/platform-team**.

Nếu Group chưa tồn tại, tạo hoặc đồng bộ Group từ nguồn danh tính/organization đã được quản lý trước khi kiểm tra Component. Không dùng owner reference chỉ tồn tại dưới dạng chuỗi nhưng không có entity tương ứng.

## 4. Tạo entity descriptor trong repository

Tại root của repository orders-api, tạo file catalog-info.yaml:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  title: Orders API
  description: API quản lý vòng đời đơn hàng cho nền tảng commerce.
  tags:
    - java
    - commerce
    - backend
  annotations:
    github.com/project-slug: acme-platform/orders-api
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
  system: commerce
~~~

Annotation backstage.io/techdocs-ref là tùy chọn và chỉ nên giữ khi repository có cấu trúc TechDocs hợp lệ, chẳng hạn mkdocs.yml và tài liệu tương ứng. Bài này tập trung vào Catalog; nếu chưa chuẩn bị TechDocs, có thể bỏ annotation đó.

### 4.1. Ý nghĩa các field

| Field | Ý nghĩa | Cách kiểm chứng |
|---|---|---|
| apiVersion | Phiên bản schema entity | Có giá trị được Backstage hỗ trợ |
| kind | Loại entity | Component cho service trong ví dụ |
| metadata.name | Định danh ổn định của entity | Tạo entity ref component:default/orders-api |
| metadata.title | Tên hiển thị | Hiện trên trang Catalog |
| metadata.description | Mô tả chức năng | Hiện trong danh sách và trang chi tiết |
| metadata.tags | Nhãn phân loại | Dùng tìm kiếm/lọc |
| metadata.annotations | Metadata tích hợp công cụ | Liên kết repository hoặc TechDocs |
| spec.type | Phân loại Component | service trong ví dụ |
| spec.lifecycle | Giai đoạn vòng đời | production trong ví dụ |
| spec.owner | Entity chịu trách nhiệm | Reference đến Group/User đã có |
| spec.system | System mà Component thuộc về | Reference đến System đã có |

metadata.name là một phần của identity. Nếu đổi field này, Catalog có thể coi đó là entity khác, không phải một lần cập nhật metadata thông thường. Trong bài thực hành, giữ metadata.name là orders-api.

### 4.2. Kiểm tra YAML trước khi commit

- Thụt lề bằng spaces, không dùng tab.
- apiVersion, kind và metadata.name có mặt.
- spec.owner trỏ tới Group/User tồn tại.
- spec.system trỏ tới System tồn tại nếu khai báo.
- Annotation dùng đúng key và repository slug.
- Không chứa token hoặc secret.
- Không có hai descriptor tạo cùng entity ref ngoài chủ đích.

Commit file lên branch đã chọn. Ví dụ:

~~~bash
git add catalog-info.yaml
git commit -m "Add Backstage catalog metadata for orders-api"
git push origin main
~~~

Nếu branch dùng trong cấu hình không phải main, thay lệnh và cấu hình cho thống nhất.

## 5. Cài và đăng ký GitHub discovery provider

Backstage backend cần có module GitHub Catalog provider tương thích với phiên bản Backstage đang dùng.

### 5.1. Thêm package

Trong cấu trúc Backstage dùng backend package riêng, thêm module vào packages/backend:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-github
~~~

Dùng package manager và quy trình quản lý dependency của repository. Giữ version tương thích với các package Backstage hiện tại; không tự nâng toàn bộ Backstage trong bài lab.

### 5.2. Đăng ký module trong backend

Với backend system mới, mở packages/backend/src/index.ts và thêm module:

~~~ts
backend.add(import('@backstage/plugin-catalog-backend-module-github'));
~~~

Đặt dòng đăng ký cạnh các module backend khác. Không thêm trùng cùng module nếu dự án đã đăng ký nó.

Nếu dự án đang dùng backend legacy, cách đăng ký provider khác theo cấu trúc và phiên bản Catalog backend. Hãy dùng hướng dẫn của đúng phiên bản dự án; không trộn cú pháp backend mới với backend legacy.

### 5.3. Kiểm tra module đã được nạp

Khởi động lại backend theo quy trình phát triển của dự án và kiểm tra log startup. Nếu module không được nạp, provider github sẽ không chạy dù file cấu hình YAML hợp lệ.

Không nhầm GitHub integration với discovery provider: integration cấu hình kết nối/credential; discovery provider thực hiện việc tìm repository.

## 6. Cấu hình GitHub integration và credential

Trong app-config.yaml hoặc cấu hình môi trường tương ứng, thêm GitHub integration:

~~~yaml
integrations:
  github:
    - host: github.com
      token: TOKEN_FROM_SECRET_ENV
~~~

TOKEN_FROM_SECRET_ENV là ký hiệu thay thế. Khi cấu hình thật, tham chiếu biến môi trường/secret store theo cơ chế cấu hình của Backstage, ví dụ biến môi trường GITHUB_TOKEN. Thiết lập secret trong secret manager hoặc môi trường chạy backend. Không commit giá trị token thật vào app-config.yaml, Docker image, log hoặc repository.

### 6.1. Quyền GitHub cần thiết

Cấp quyền tối thiểu để provider đọc organization và repository mà nó cần phát hiện. Với fine-grained token/GitHub App, thường cần quyền đọc metadata và nội dung repository, cùng quyền đọc organization/repository listing tương ứng với cách provider được cấu hình. Với private repositories, quyền phải bao phủ đúng các repository mục tiêu.

Không dùng token có quyền ghi source repository nếu provider chỉ cần discovery/read. Tuân theo chính sách GitHub organization và quy trình cấp credential của tổ chức.

### 6.2. GitHub Enterprise

Nếu dùng GitHub Enterprise, cấu hình host phải khớp hostname thực tế và provider phải trỏ đúng integration. Không dùng github.com cho repository ở host riêng.

## 7. Cấu hình tự động phát hiện repository

Thêm provider config vào app-config.yaml:

~~~yaml
catalog:
  providers:
    github:
      production:
        organization: acme-platform
        catalogPath: /catalog-info.yaml
        filters:
          branch: main
          repository: '.*'
        schedule:
          frequency:
            minutes: 30
          timeout:
            minutes: 3
          initialDelay:
            seconds: 15
~~~

production là provider ID do dự án đặt tên; có thể chọn tên khác miễn nhất quán. Ví dụ này yêu cầu provider quét repository trong organization acme-platform, tìm file ở root của branch main và chạy theo lịch.

### 7.1. Giới hạn repository được phát hiện

Biểu thức repository: '.*' có thể bao phủ tất cả repository đáp ứng điều kiện khác. Trong môi trường dùng thật, nên giới hạn bằng pattern hoặc policy phù hợp, ví dụ chỉ quét các repository có tiền tố service- hoặc nhóm repository được quản lý. Kiểm tra cú pháp filter của phiên bản provider đang cài đặt trước khi dùng biểu thức phức tạp.

Ví dụ filter repository có tiền tố service-:

~~~yaml
filters:
  branch: main
  repository: '^service-.*'
~~~

Nếu repository có tên orders-api thì pattern trên không khớp. Chọn pattern phù hợp với naming convention thực tế.

### 7.2. Nhiều organization hoặc branch

Mỗi provider ID có thể cấu hình một phạm vi discovery riêng theo khả năng của module/version. Nếu cần quét nhiều organization, khai báo từng provider entry và bảo đảm host/credential phù hợp. Nếu branch chính là trunk hoặc develop, cập nhật filters.branch theo branch muốn làm nguồn sự thật.

Không cấu hình provider quét mọi branch nếu nhiều branch chứa descriptor thử nghiệm hoặc metadata chưa được duyệt.

### 7.3. Quy tắc Catalog

Catalog backend áp dụng allowlist entity kind. Kiểm tra catalog.rules của dự án cho phép các kind mà lab sử dụng, tối thiểu là Component và các kind liên quan như Group/System nếu cần phân giải owner/system.

Ví dụ minh họa:

~~~yaml
catalog:
  rules:
    - allow:
        - Component
        - API
        - Resource
        - System
        - Domain
        - Group
        - User
~~~

Đây là cấu hình minh họa; hợp nhất với rules hiện tại của dự án thay vì ghi đè mất các kind hợp lệ khác. Không mở rộng allowlist tùy tiện.

## 8. Chạy discovery và xác minh lần nạp đầu tiên

Sau khi cấu hình module, integration và provider:

1. Kiểm tra backend khởi động không có lỗi parse config.
2. Xác nhận module GitHub provider được nạp.
3. Xác nhận credential có thể đọc organization.
4. Xác nhận repository orders-api nằm trong filter và đúng branch.
5. Xác nhận catalog-info.yaml nằm đúng path.
6. Chờ chu kỳ discovery đầu tiên hoặc lịch đã cấu hình.
7. Mở Software Catalog trên Backstage UI.
8. Tìm orders-api và mở entity detail.

Entity reference kỳ vọng:

**Component:default/orders-api**

### 8.1. Kiểm tra các trường hiển thị

| Vị trí | Kết quả mong đợi |
|---|---|
| Entity title | Orders API |
| Description | API quản lý vòng đời đơn hàng cho nền tảng commerce. |
| Kind | Component |
| Type | service |
| Lifecycle | production |
| Owner | Group platform-team |
| System | commerce nếu System entity đã có |
| Tags | java, commerce, backend |
| Source | Location liên kết repository và catalog-info.yaml |
| Repository annotation | GitHub project slug đúng |

Nếu owner không có link hoặc relation ownedBy không được tạo, kiểm tra Group entity và reference. Chuỗi owner hợp lệ về cú pháp vẫn có thể không phân giải nếu Group chưa được nạp.

### 8.2. Kiểm tra quan hệ

Catalog xử lý entity reference để tạo quan hệ giữa Component và owner/System. Mở trang entity và kiểm tra:

- Component được sở hữu bởi Group mong muốn.
- Component thuộc System mong muốn nếu khai báo.
- Link repository trỏ tới đúng repository.
- Entity source/location phản ánh descriptor trong repository.

Không chỉ kiểm tra title. Một entity có thể xuất hiện trong Catalog nhưng owner hoặc system reference bị lỗi.

## 9. Thay đổi metadata và kiểm chứng đồng bộ

Đây là phần trọng tâm của bài thực hành. Thay đổi metadata trong source repository và kiểm tra entity hiện có được cập nhật.

### 9.1. Cập nhật descriptor

Sửa catalog-info.yaml trên branch đã cấu hình:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  title: Orders API
  description: API xử lý đơn hàng, trạng thái giao hàng và đối soát cho nền tảng commerce.
  tags:
    - java
    - commerce
    - backend
    - order-management
  annotations:
    github.com/project-slug: acme-platform/orders-api
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/commerce-team
  system: commerce
~~~

Trong lần cập nhật này:

- Description được làm rõ hơn.
- Thêm tag order-management.
- Owner chuyển từ group:default/platform-team sang group:default/commerce-team.
- Entity identity Component:default/orders-api được giữ nguyên.

Trước khi đổi owner, xác nhận Group commerce-team đã tồn tại trong Catalog. Nếu chưa, nạp Group từ nguồn tổ chức được quản lý trước.

Commit và push thay đổi:

~~~bash
git add catalog-info.yaml
git commit -m "Update orders-api catalog ownership and metadata"
git push origin main
~~~

### 9.2. Chờ provider và Catalog xử lý thay đổi

Với repository đã được phát hiện, Catalog đang lưu location của descriptor. Khi source thay đổi, Catalog cần refresh location/entity để đọc nội dung mới. Provider cũng tiếp tục chạy theo schedule để phát hiện thay đổi về repository hoặc location.

- Chờ provider schedule nếu vừa thêm repository mới hoặc thay đổi điều kiện discovery.
- Với entity/location đã tồn tại, dùng chức năng Refresh trên trang Catalog nếu UI/permission của phiên bản triển khai hỗ trợ.
- Theo dõi backend logs để xác nhận fetch và processing thành công.
- Đợi Catalog processing hoàn tất rồi tải lại entity detail.

Thời gian cập nhật phụ thuộc schedule, cache, tốc độ GitHub API và hàng đợi xử lý Catalog. Không giả định commit vừa push sẽ xuất hiện tức thì.

### 9.3. Bằng chứng cần ghi lại

| Bằng chứng | Trước cập nhật | Sau cập nhật |
|---|---|---|
| Entity ref | Component:default/orders-api | Giữ nguyên |
| Description | Mô tả ban đầu | Mô tả mới |
| Tags | java, commerce, backend | Có thêm order-management |
| Owner | platform-team | commerce-team |
| Source repository | acme-platform/orders-api | Vẫn đúng repository |
| Processing status | Thành công | Refresh/processing thành công |
| Relations | ownedBy platform-team | ownedBy commerce-team |

Chụp hoặc ghi nhận entity detail trước và sau cập nhật. Ghi commit SHA, thời điểm push, thời điểm Catalog refresh và kết quả hiển thị để có thể truy vết.

### 9.4. Phân biệt metadata update với entity identity change

Nếu đổi metadata.name từ orders-api sang orders-service, Catalog coi đó là entity ref mới. Entity cũ có thể được loại bỏ khi source được xử lý lại và entity mới được tạo. Đây không phải phép rename đơn giản trên cùng identity; cần kiểm tra các reference và liên kết khác đang trỏ tới entity cũ.

Bài lab chỉ thay description, tags và owner để chứng minh cập nhật metadata mà không thay identity.

## 10. Kiểm tra qua Catalog API và backend logs

Có thể dùng Catalog UI hoặc API của môi trường để xác minh. API endpoint và authentication phụ thuộc phiên bản Backstage cùng cấu hình backend.

Ví dụ gọi Catalog entities endpoint từ môi trường đã đăng nhập/được cấp quyền:

~~~bash
curl -H "Authorization: Bearer $BACKSTAGE_TOKEN" \
  "http://localhost:7007/api/catalog/entities/by-name/component/default/orders-api"
~~~

Nếu môi trường không cho gọi trực tiếp bằng bearer token, dùng session/auth flow được triển khai. Không đặt token thật vào shell history hoặc ghi token vào báo cáo lab.

Kết quả cần đối chiếu:

- kind là Component.
- metadata.name vẫn là orders-api.
- metadata.description và metadata.tags có giá trị mới.
- spec.owner là group:default/commerce-team.
- relations có quan hệ owner tương ứng khi Group đã được resolve.
- metadata.annotations và source location vẫn trỏ đúng repository.

Nếu endpoint theo phiên bản không hỗ trợ route by-name trên, dùng API reference của Catalog backend trong bản Backstage đang cài hoặc kiểm tra qua UI. Không suy ra endpoint từ ví dụ nếu route không tồn tại.

### 10.1. Kiểm tra backend logs

Tìm log theo các từ khóa liên quan:

- GitHub provider ID.
- Organization và repository.
- Catalog location URL.
- Fetch/refresh operation.
- Entity validation hoặc processing error.
- GitHub API rate limit hoặc permission denied.

Không bật debug log chứa credential hoặc request header nhạy cảm trong production.

## 11. Xử lý sự cố thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Không thấy repository | Provider chưa đăng ký hoặc filter không khớp | Kiểm tra module backend, provider ID, organization, branch và regex |
| Repository có nhưng không có entity | Sai catalogPath, file không nằm trên branch đã chọn hoặc YAML không hợp lệ | Mở raw file trên đúng branch; kiểm tra path/case và schema |
| Provider không kết nối GitHub | Token thiếu quyền, sai host hoặc hết hạn | Kiểm tra secret, GitHub integration và quyền read tối thiểu |
| Private repo không được phát hiện | Credential không có quyền truy cập repository | Cấp quyền đọc đúng repository/org và kiểm tra app installation |
| Entity báo processing error | YAML sai, field không đúng schema hoặc kind bị chặn | Xem processing error và catalog rules |
| Owner không resolve | Group/User chưa có trong Catalog hoặc reference sai namespace/name | Nạp owner entity và xác minh entity ref |
| Metadata cũ sau commit | Chưa tới schedule, location chưa refresh hoặc processing đang chờ | Refresh entity/location nếu được phép, kiểm tra schedule và logs |
| Có hai entity trùng tên | Nhiều source khai báo cùng entity ref | Kiểm tra locations và chuẩn hóa một nguồn sở hữu |
| Entity biến mất sau thay đổi | Descriptor bị xóa, provider filter không còn khớp hoặc repository mất quyền truy cập | Kiểm tra source, branch, filter và provider event |
| API rate limit | Quét quá nhiều repository hoặc lịch chạy quá dày | Thu hẹp filter, điều chỉnh schedule và xem quota |
| TechDocs link không hoạt động | Annotation trỏ tới thư mục không có cấu hình/docs | Kiểm tra mkdocs.yml và TechDocs build; bỏ annotation nếu chưa dùng |

### 11.1. Phân biệt lỗi discovery và lỗi processing

Nếu repository không xuất hiện như một location, điều tra discovery/provider trước: organization, filter, credential, schedule và GitHub API.

Nếu location đã tồn tại nhưng entity không hợp lệ hoặc không cập nhật, điều tra Catalog processing: fetch URL, YAML/schema, entity reference, catalog rules và processor logs.

Phân biệt hai lớp giúp tránh thay đổi credential khi lỗi thực tế chỉ là YAML sai, hoặc sửa descriptor khi provider chưa từng phát hiện repository.

## 12. Bảo mật và quản trị nguồn metadata

Metadata trong Catalog ảnh hưởng cách người dùng tìm service, liên hệ owner và điều hướng công cụ. Vì vậy, cần quản trị nguồn dữ liệu như một phần của platform engineering.

### 12.1. Credential

- Lưu GitHub token/App credential trong secret manager.
- Chỉ cấp quyền read cần thiết.
- Xoay vòng credential và có owner chịu trách nhiệm.
- Không đưa token vào catalog-info.yaml, Git history hoặc TechDocs.
- Không log Authorization header hoặc secret environment.

### 12.2. Kiểm soát repository discovery

- Giới hạn organization và repository filter theo phạm vi được quản lý.
- Chỉ quét branch có quy trình review rõ.
- Yêu cầu pull request review cho thay đổi catalog-info.yaml.
- Đặt owner hợp lệ và kiểm tra Group/User reference.
- Theo dõi entity không có owner, entity trùng và source bị stale.
- Có quy trình gỡ repository khỏi Catalog khi archive/delete.

### 12.3. Quyền trên Backstage

Authentication xác định người dùng là ai; authorization quyết định họ có thể xem hoặc thao tác gì. Không giả định mọi người dùng portal đều được quyền refresh, đăng ký hoặc sửa mọi entity. Áp dụng permission policy theo vai trò và quy trình quản trị của tổ chức.

Repository descriptor là dữ liệu đầu vào từ SCM. Chỉ chấp nhận repository thuộc phạm vi tin cậy và có code review phù hợp. Không đặt credential hoặc nội dung nhạy cảm trong metadata hiển thị rộng.

## 13. Bài thực hành mở rộng

Sau khi hoàn thành Component orders-api, thực hiện các bài kiểm tra sau trong lab:

### Bài A — Thêm repository thứ hai

1. Tạo repository inventory-api trong cùng organization.
2. Thêm catalog-info.yaml với entity name duy nhất.
3. Đảm bảo owner và system đã tồn tại.
4. Chờ discovery schedule.
5. Xác nhận entity mới xuất hiện mà không đăng ký location thủ công.

**Kết quả mong đợi:** provider tự phát hiện repository thứ hai và Catalog tạo Component tương ứng.

### Bài B — Kiểm tra filter

1. Tạo một repository không có catalog-info.yaml.
2. Tạo một repository có descriptor trên branch khác branch cấu hình.
3. Tạo một repository tên không khớp regex filter.
4. Chạy/đợi discovery.
5. So sánh repository nào được phát hiện và giải thích lý do.

**Kết quả mong đợi:** chỉ repository đáp ứng organization, branch, path và filter được discovery provider xử lý.

### Bài C — Kiểm tra owner reference sai

1. Trong lab, thay owner thành một Group chưa tồn tại.
2. Commit và chờ Catalog processing.
3. Kiểm tra processing error hoặc relation bị thiếu.
4. Tạo/nạp Group hợp lệ từ nguồn quản trị.
5. Refresh và xác nhận relation ownedBy được phân giải.

**Kết quả mong đợi:** người học phân biệt lỗi cú pháp descriptor với lỗi reference không resolve.

### Bài D — Kiểm tra entity identity

1. Lưu lại entity ref hiện tại.
2. Thực hiện thử nghiệm đổi metadata.name trên branch lab.
3. Quan sát Catalog nhận diện entity mới và xử lý source cũ.
4. Khôi phục metadata.name ban đầu.
5. Ghi lại ảnh hưởng tới các entity reference.

**Kết quả mong đợi:** hiểu rằng metadata.name là identity, không phải trường hiển thị có thể đổi tùy ý.

## 14. Checklist nghiệm thu

- [ ] GitHub integration trỏ đúng host và credential được lấy từ secret.
- [ ] GitHub discovery module đã được đăng ký trong Catalog backend.
- [ ] Provider ID, organization, branch, path và schedule được cấu hình.
- [ ] Repository nằm trong filter và có catalog-info.yaml hợp lệ.
- [ ] Component xuất hiện tự động trong Software Catalog.
- [ ] Entity ref, title, description, tags và annotations đúng.
- [ ] Owner và System reference resolve được.
- [ ] Source location liên kết tới đúng repository.
- [ ] Đã commit cập nhật metadata trên đúng branch.
- [ ] Catalog hiển thị description/tags/owner mới sau refresh/processing.
- [ ] Entity identity vẫn giữ nguyên trong lần cập nhật metadata.
- [ ] Backend logs không còn processing error liên quan.
- [ ] Credential không bị commit hoặc ghi vào log.
- [ ] Repository filter và permission phù hợp phạm vi tổ chức.

## 15. Câu hỏi tự kiểm tra

1. GitHub integration và GitHub discovery provider khác nhau ở nhiệm vụ nào?
2. catalog-info.yaml có vai trò gì trong Software Catalog?
3. Vì sao phải bảo đảm Group được nạp trước khi dùng nó làm spec.owner?
4. Discovery provider khác Catalog processing như thế nào?
5. Nếu repository vừa được tạo nhưng chưa xuất hiện trong Catalog, cần kiểm tra những điều kiện nào?
6. Khi sửa description và tags, vì sao entity ref vẫn giữ nguyên?
7. Nếu đổi metadata.name, Catalog có thể xử lý entity như thế nào?
8. Tại sao discovery schedule quá dày có thể gây rate limit?
9. Cần quyền GitHub nào ở mức nguyên tắc để provider đọc repository?
10. Làm sao phân biệt lỗi repository discovery với lỗi descriptor processing?
11. Vì sao không nên commit token vào app config?
12. Bằng chứng nào chứng minh metadata update đã được Catalog xử lý thành công?

**Gợi ý đối chiếu:** (1) Integration cung cấp kết nối/credential; provider tìm repository và location. (2) Descriptor khai báo entity và metadata. (3) Catalog cần entity đích để resolve reference và tạo relation. (4) Discovery tìm source; processing đọc, validate và lưu entity. (5) Kiểm tra module, credential, organization, filter, branch, path và schedule. (6) kind/namespace/name tạo identity, còn description/tags là metadata có thể cập nhật. (7) Có thể tạo entity ref mới và loại bỏ entity cũ khi source được refresh. (8) Quét nhiều repository liên tục tiêu thụ GitHub API quota. (9) Quyền read metadata/content và quyền đọc organization/repository listing đúng phạm vi. (10) Location không xuất hiện là discovery; location có nhưng entity lỗi là processing. (11) Token là secret, có nguy cơ lộ qua Git/history/log. (12) Commit SHA, refresh/processing thành công, entity detail có giá trị mới và owner relation được resolve.

---

**Nguyên tắc vận hành:** repository được quản lý là nguồn sự thật cho metadata của Component; provider chịu trách nhiệm tự phát hiện repository, Catalog chịu trách nhiệm validate và phân giải entity. Một lần cập nhật chỉ được xem là hoàn tất khi source, processing status, metadata hiển thị và các quan hệ owner/system đều được xác minh.
