# Đăng ký entity đầu tiên từ repository

> **Chương: Software Catalog.** Trong **DEVOPS_BACKSTAGE**, Software Catalog giúp lập trình viên khám phá service, API, tài nguyên và nhóm chịu trách nhiệm. Cách khởi đầu phổ biến là lưu descriptor `catalog-info.yaml` cùng source code trong Git repository, sau đó đăng ký descriptor để Backstage đọc và tạo entity. Bài này hướng dẫn toàn bộ quy trình từ chuẩn bị repository, khai báo metadata, đăng ký location đến xác minh entity và xử lý lỗi.

## 1. Mục tiêu và kết quả mong đợi

Sau bài thực hành, bạn có thể:

1. Chuẩn bị một repository có cấu trúc phù hợp để Backstage đọc entity descriptor.
2. Viết `catalog-info.yaml` tối thiểu cho một `Component` và hiểu những trường cần có.
3. Phân biệt repository, descriptor, location và entity.
4. Đăng ký descriptor từ giao diện Backstage hoặc qua cấu hình Catalog.
5. Kiểm tra entity đã được ingest, owner đã phân giải và source location đúng.
6. Chẩn đoán lỗi URL, Git credentials, YAML/schema, Catalog policy và xử lý bất đồng bộ.
7. Áp dụng quy tắc bảo mật và quản trị để chỉ cho phép nguồn repository đáng tin cậy tham gia Catalog.

Kết quả cuối cùng là một entity có định danh tương tự:

```text
component:default/hello-platform
```

Entity này xuất hiện trong Software Catalog với tên, mô tả, loại, vòng đời, owner và liên kết tới repository nguồn.

## 2. Hiểu đúng các đối tượng trong quy trình

Trước khi thao tác, cần phân biệt bốn khái niệm:

| Khái niệm | Ví dụ | Vai trò |
|---|---|---|
| **Repository** | `https://github.com/acme/hello-platform` | Nơi lưu source code, cấu hình và tài liệu |
| **Entity descriptor** | `catalog-info.yaml` | Tệp YAML mô tả một hoặc nhiều entity |
| **Location** | URL tới `catalog-info.yaml` trong Git | Nguồn mà Catalog được yêu cầu đọc |
| **Entity** | `component:default/hello-platform` | Bản ghi đã được Catalog xử lý, lưu và cung cấp qua API |

Đăng ký một repository không có nghĩa Backstage tự động quét mọi file YAML bên trong nó. Thông thường bạn đăng ký **đường dẫn tới descriptor** hoặc cấu hình một provider có trách nhiệm khám phá entity theo quy tắc riêng.

Luồng cơ bản:

```mermaid
flowchart TD
  A["Git repository"] --> B["catalog-info.yaml"]
  B --> C["Register Existing Component<br/>hoặc catalog.locations"]
  C --> D["Catalog Location"]
  D --> E["Đọc file từ Git"]
  E --> F["Parse YAML + validate"]
  F --> G["Catalog processors"]
  G --> H["Lưu entity + relations"]
  H --> I["Catalog API"]
  I --> J["Software Catalog UI"]
  F -->|"Lỗi"| X["Processing error"]
```

**Điểm quan trọng:** giao diện có thể phản hồi rằng location đã được tiếp nhận trước khi entity hoàn tất xử lý. Hãy đợi Catalog processing hoàn tất và kiểm tra entity page/trạng thái processing để xác nhận kết quả.

## 3. Điều kiện trước khi đăng ký

### 3.1 Backstage và Catalog đã hoạt động

Bạn cần một Backstage portal mà:

- Frontend có trang **Catalog** và chức năng đăng ký entity nếu muốn dùng UI.
- Backend đã cài và đăng ký Catalog plugin.
- Catalog backend có thể truy cập repository URL từ môi trường đang chạy.
- Người thao tác có quyền đăng ký location theo policy của tổ chức.
- Nếu repository private, backend có Git integration/credentials phù hợp để đọc file.

Nếu portal không có mục **Register Existing Component**, có thể nhóm đã ẩn chức năng này hoặc thay bằng quy trình đăng ký qua pull request/provider. Hãy dùng quy trình được portal hỗ trợ.

### 3.2 Repository có thể được Backstage đọc

Ví dụ dùng GitHub:

```text
https://github.com/acme/hello-platform
```

Backstage backend phải truy cập được host Git từ mạng của môi trường triển khai. Một repository public thường có thể đọc mà không cần credential riêng; repository private cần integration và quyền đọc tương ứng.

Với GitHub, cấu hình integration được đặt phía backend trong cấu hình ứng dụng. Mẫu khái quát:

```yaml
integrations:
  github:
    - host: github.com
      # Credentials do môi trường backend cung cấp.
      # Không commit token/private key vào repository.
      apps:
        - appId: ${GITHUB_APP_ID}
          clientId: ${GITHUB_CLIENT_ID}
          clientSecret: ${GITHUB_CLIENT_SECRET}
          webhookSecret: ${GITHUB_WEBHOOK_SECRET}
          privateKey: ${GITHUB_PRIVATE_KEY}
```

Đây là cấu trúc minh họa cho GitHub App integration; chi tiết bắt buộc phụ thuộc phiên bản và phương thức xác thực đang dùng. Secret phải được cấp qua secret manager hoặc cơ chế environment injection an toàn của backend. Chỉ cấp quyền đọc nội dung repository cần thiết cho Catalog.

Nếu dùng GitLab, Bitbucket hoặc Git host nội bộ, cấu hình integration và URL reader sẽ khác. Đừng lấy cấu hình GitHub áp dụng nguyên xi cho provider khác.

### 3.3 Xác định owner trước khi tạo descriptor

Một Component thường có `spec.owner`. Hãy chọn Group/User đã có trong Catalog, ví dụ:

```text
group:default/platform-team
```

Nếu entity Group chưa được nạp, hãy dùng owner đã tồn tại hoặc thực hiện quy trình đăng ký Group theo chính sách. Chỉ ghi chuỗi owner vào YAML không tự tạo ra Group và cũng không tự cấp quyền cho thành viên của nhóm.

## 4. Tạo repository mẫu

Trong repository sandbox `hello-platform`, đặt descriptor ở gốc repository:

```text
hello-platform/
├── catalog-info.yaml
├── README.md
├── src/
│   └── ...
└── docs/
    └── ...
```

Tên file mặc định phổ biến là `catalog-info.yaml`, nhưng Catalog không tự tìm file này trong mọi repository nếu location/provider chưa được cấu hình. Có thể đặt descriptor ở thư mục con, miễn là bạn đăng ký đúng URL và các quy tắc của portal cho phép.

Để tập trung vào đăng ký Catalog, bài này chỉ cần file descriptor và README. Source code thực tế không bắt buộc để Catalog tạo entity.

### 4.1 Viết descriptor đầu tiên

Tạo `catalog-info.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: hello-platform
  title: Hello Platform
  description: Service mẫu dùng để đăng ký vào Backstage Software Catalog
  tags:
    - demo
    - platform
  annotations:
    github.com/project-slug: acme/hello-platform
spec:
  type: service
  lifecycle: experimental
  owner: group:default/platform-team
```

Thay `acme/hello-platform` bằng tổ chức và repository thực tế. Nếu portal không dùng GitHub integration, bỏ annotation `github.com/project-slug` hoặc thay bằng annotation phù hợp với provider đang cài.

Giải thích:

- `apiVersion` chọn định dạng entity descriptor của Catalog.
- `kind: Component` cho biết đây là một thành phần phần mềm.
- `metadata.name` tạo định danh `component:default/hello-platform` nếu namespace mặc định là `default`.
- `title` và `description` giúp người dùng hiểu entity trong giao diện.
- `tags` hỗ trợ phân loại và tìm kiếm.
- `annotations` cung cấp metadata cho plugin tích hợp; annotation không tự kích hoạt plugin nếu plugin đó chưa được cấu hình.
- `spec.type` và `spec.lifecycle` phân loại service và giai đoạn vòng đời.
- `spec.owner` liên kết service với nhóm chịu trách nhiệm.

### 4.2 Chọn namespace và owner

Nếu cần namespace tường minh:

```yaml
metadata:
  name: hello-platform
  namespace: platform
```

Khi đó entity ref là:

```text
component:platform/hello-platform
```

Namespace ảnh hưởng tới định danh và các tham chiếu. Nếu đổi namespace, hãy cập nhật các liên kết ở nơi khác. Không nhầm namespace của entity với namespace Kubernetes.

Nếu owner là một Group khác, dùng entity reference đầy đủ:

```yaml
spec:
  owner: group:default/platform-team
```

Owner cần tồn tại trong Catalog để quan hệ được phân giải. Nếu nhóm được đồng bộ từ IdP, ưu tiên dùng Group do nguồn danh tính chính thức quản lý.

### 4.3 Kiểm tra trước khi commit

Trước khi push, rà soát:

- YAML có indentation nhất quán; `metadata.name` nằm bên trong `metadata`.
- Có đủ `apiVersion`, `kind`, `metadata.name`.
- `kind` và `spec` phù hợp với schema.
- `tags` là danh sách chuỗi; `annotations` là map key/value dạng chuỗi.
- Owner reference có đúng kind, namespace và name.
- Không có token, password, private key hoặc thông tin bí mật trong descriptor.
- Annotation repository khớp repository thực tế.
- File được đặt trong branch và path mà Backstage có thể đọc.

Có thể kiểm tra cú pháp YAML bằng công cụ lint/IDE của dự án. Tuy nhiên parse YAML thành công chưa chứng minh entity hợp lệ với Catalog schema hoặc policy.

## 5. Đẩy descriptor lên Git

Lưu và commit file trong branch phù hợp:

```bash
git add catalog-info.yaml
git commit -m "Add Backstage catalog descriptor"
git push origin <branch>
```

Sau khi push, xác định URL trỏ trực tiếp tới file descriptor trong repository. Ví dụ dạng GitHub:

```text
https://github.com/acme/hello-platform/blob/main/catalog-info.yaml
```

Nếu descriptor nằm ở thư mục con:

```text
https://github.com/acme/hello-platform/blob/main/service/catalog-info.yaml
```

Dùng branch đã được đẩy lên remote và có thể đọc được. URL của trang repository gốc không thay thế URL file descriptor khi form đăng ký yêu cầu một catalog file cụ thể.

Với Git provider khác, đường dẫn có thể có dạng khác. Dùng URL file mà Backstage URL reader/integration của môi trường hỗ trợ; không tự chuyển sang raw URL nếu hướng dẫn của provider không yêu cầu.

## 6. Cách A — Đăng ký từ giao diện Backstage

Đây là cách phù hợp khi portal cho phép lập trình viên đăng ký entity thủ công.

### 6.1 Mở chức năng đăng ký

1. Đăng nhập vào Backstage portal.
2. Mở **Catalog**.
3. Chọn **Register Existing Component** hoặc nút đăng ký có tên tương đương.
4. Dán URL trỏ tới file `catalog-info.yaml` đã commit, ví dụ `https://github.com/acme/hello-platform/blob/main/catalog-info.yaml`.
5. Tiếp tục để Backstage đọc file và hiển thị bước xem trước/kiểm tra nếu UI hỗ trợ.

Tên nút, route và các bước xác nhận phụ thuộc frontend/plugin version và customization của portal. Nếu không có chức năng này, chuyển sang cách cấu hình location hoặc quy trình nội bộ.

### 6.2 Kiểm tra bản xem trước

Trước khi xác nhận, đối chiếu dữ liệu được nhận diện:

| Trường | Giá trị mong đợi |
|---|---|
| Kind | `Component` |
| Namespace | `default` |
| Name | `hello-platform` |
| Title | `Hello Platform` |
| Type | `service` |
| Lifecycle | `experimental` |
| Owner | `group:default/platform-team` |

Nếu UI báo không đọc được file, kiểm tra URL, branch, path và quyền đọc của backend. Nếu đọc được YAML nhưng báo lỗi descriptor, kiểm tra cấu trúc và schema. Nếu thiếu owner, xác minh Group đã được nạp.

### 6.3 Xác nhận đăng ký

Sau khi dữ liệu hợp lệ và bạn có quyền:

1. Bấm **Register** hoặc thao tác xác nhận tương đương.
2. Ghi lại thông báo và URL entity/location nếu được cung cấp.
3. Quay lại Catalog và tìm `hello-platform`.
4. Mở entity page và đợi processing hoàn tất.
5. Kiểm tra owner, tags, annotations và liên kết source location.

Một thông báo location đã được thêm chỉ xác nhận bước đăng ký nguồn. Nếu entity chưa xuất hiện, xem processing status và backend logs thay vì submit đi submit lại nhiều lần.

## 7. Cách B — Đăng ký bằng catalog.locations trong cấu hình

Trong môi trường phát triển hoặc với các entity nền tảng được quản trị tập trung, có thể khai báo location trong cấu hình backend.

Ví dụ:

```yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/hello-platform/blob/main/catalog-info.yaml
      rules:
        - allow: [Component]
```

Một số môi trường dùng URL reader/integration riêng hoặc yêu cầu dạng URL khác cho Git host. Hãy dùng định dạng mà Backstage version và integration đang triển khai hỗ trợ.

Lưu ý:

- Đây là ví dụ **bổ sung** vào `catalog.locations` hiện có; không ghi đè danh sách location của project.
- `type: url` thể hiện Catalog đọc descriptor qua URL.
- `target` phải trỏ tới đúng file YAML.
- `rules` giới hạn kind được chấp nhận từ location.
- Cấu hình được backend nạp khi khởi động; có thể cần restart hoặc rollout theo cách triển khai.

Cách này hữu ích cho seed data, entity nền tảng và môi trường demo. Với hàng trăm repository, việc duy trì URL thủ công trong config có thể khó mở rộng; nên cân nhắc entity provider hoặc tự động hóa đăng ký theo quy trình quản trị.

### 7.1 So sánh hai cách đăng ký

| Tiêu chí | UI Register | Cấu hình `catalog.locations` |
|---|---|---|
| Ai thao tác | Người dùng có quyền trên portal | Người quản trị/nhóm vận hành cấu hình backend |
| Thay đổi nguồn | Đăng ký qua giao diện | Thay đổi file cấu hình và triển khai |
| Phù hợp | Onboarding entity riêng lẻ, thử nghiệm | Seed entity, location được quản lý tập trung |
| Theo dõi thay đổi | Qua UI, location và audit/log tùy môi trường | Qua Git/config deployment |
| Mở rộng nhiều repo | Cần quy trình và quyền phù hợp | Dễ dài dòng nếu liệt kê thủ công |

Một phương án khác là **Entity Provider**: plugin tích hợp lấy danh sách entity từ hệ thống nguồn, đồng bộ theo lịch hoặc sự kiện và quản lý tập entity mà provider sở hữu. Đây là lựa chọn phù hợp khi muốn khám phá repository tự động ở quy mô tổ chức. Entity provider không đồng nghĩa với việc Catalog tự động quét mọi repository trên Git host.

## 8. Xác minh entity đã được đăng ký

Sau khi đăng ký, mở Catalog và tìm `hello-platform`. Entity ref mong đợi:

```text
component:default/hello-platform
```

Kiểm tra từng phần:

1. **Kind:** Component.
2. **Name/title:** `hello-platform` / `Hello Platform`.
3. **Description:** mô tả service mẫu.
4. **Type/lifecycle:** `service` / `experimental`.
5. **Owner:** `platform-team` và liên kết tới Group.
6. **Tags:** `demo`, `platform`.
7. **Source location:** link tới repository/file descriptor đúng branch.
8. **Annotations:** metadata GitHub nếu plugin/integration đang dùng.

Nếu entity hiển thị nhưng owner không mở được, có thể Group chưa được đăng ký hoặc reference không khớp. Nếu entity page có link repository sai, kiểm tra annotation và URL descriptor.

### 8.1 Kiểm tra qua Catalog API

Catalog API có thể được dùng để xác minh entity đã được xử lý. Một endpoint thường gặp:

```http
GET /api/catalog/entities/by-name/component/default/hello-platform
```

URL đầy đủ phụ thuộc base URL backend và reverse proxy của portal. Dùng API client/cơ chế xác thực phù hợp; tránh chia sẻ access token hoặc cookie khi gửi kết quả kiểm tra.

Response entity đã xử lý có thể chứa các field như `metadata`, `spec`, `relations` và metadata nguồn. Không giả định response giống hệt nội dung YAML vì processor có thể bổ sung quan hệ và các field hệ thống.

### 8.2 Kiểm tra source location và processing status

Catalog có thể hiển thị thông tin nguồn hoặc trạng thái xử lý trong entity page/API. Xác minh:

- Entity được tạo từ đúng location đã đăng ký.
- URL source đang trỏ tới branch/file mong muốn.
- Không có lỗi parse, validation hoặc processor.
- Các entity reference quan trọng đã được phân giải.

Một descriptor có thể được đọc thành công nhưng vẫn có warning do relation không tìm thấy entity đích. Xử lý warning bằng cách nạp entity đích hoặc sửa reference.

## 9. Cập nhật descriptor sau khi đăng ký

Một lợi ích của việc đặt descriptor cùng repository là metadata có thể được review và cập nhật qua pull request.

Ví dụ đổi mô tả:

```diff
-  description: Service mẫu dùng để đăng ký vào Backstage Software Catalog
+  description: Service mẫu quản lý vòng đời thanh toán trong môi trường thử nghiệm
```

Quy trình:

1. Tạo branch và thay đổi `catalog-info.yaml`.
2. Mở pull request theo quy trình review của repository.
3. Merge vào branch mà Catalog location đang theo dõi.
4. Chờ Catalog refresh/processing theo cấu hình.
5. Mở entity và xác nhận description mới.

Không phải mọi thay đổi đều xuất hiện tức thời. Tần suất refresh, cơ chế webhook, provider hoặc catalog processing phụ thuộc cấu hình. Nếu nguồn thay đổi nhưng entity chưa cập nhật, kiểm tra location refresh và log Catalog.

### 9.1 Đổi tên entity cần thận trọng

`metadata.name` là một phần định danh entity. Đổi `hello-platform` thành `platform-hello` có thể được Catalog xem là entity mới và làm thay đổi các reference đang trỏ tới entity cũ.

Trước khi đổi tên:

- Tìm các Component/API/Resource đang tham chiếu tới entity.
- Cập nhật owner, system, dependency hoặc link liên quan nếu cần.
- Kiểm tra dashboard, plugin hoặc automation có lưu entity ref.
- Lập kế hoạch xử lý entity cũ và chuyển tiếp liên kết.

Chỉ sửa `metadata.title` nếu mục tiêu đơn giản là thay tên hiển thị.

## 10. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
|---|---|---|
| Không thấy nút Register | Portal ẩn chức năng hoặc thiếu frontend route | Hỏi quy trình đăng ký của portal, dùng cách được hỗ trợ |
| Không tải được URL | Sai host/path/branch hoặc backend không có network access | Mở URL từ môi trường phù hợp, kiểm tra DNS/TLS/egress |
| 404 khi đọc descriptor | File chưa push, sai tên hoặc sai path | Kiểm tra URL file trên remote và branch |
| 401/403 từ Git host | Repository private hoặc integration thiếu quyền | Kiểm tra Git App/token ở backend, cấp quyền đọc tối thiểu |
| UI đọc được YAML nhưng Register bị từ chối | Thiếu quyền đăng ký hoặc Catalog policy chặn | Kiểm tra permission/policy và allow rules |
| YAML parse error | Indentation, dấu nháy hoặc kiểu dữ liệu sai | Sửa cú pháp và kiểm tra lại file |
| Invalid entity descriptor | Thiếu field gốc hoặc spec sai kind/schema | Đối chiếu descriptor format của kind |
| Owner không có liên kết | Group/User chưa có trong Catalog hoặc ref sai | Nạp entity owner và kiểm tra namespace/name |
| Entity đã tồn tại | Location khác đã đăng ký cùng entity | Tìm nguồn có thẩm quyền, tránh đăng ký trùng |
| Location được thêm nhưng entity chưa xuất hiện | Catalog processing chưa xong hoặc có lỗi | Kiểm tra processing status và backend log |
| Entity không cập nhật sau merge | Refresh chưa chạy hoặc branch location khác | Kiểm tra target branch, refresh interval và webhook/provider |
| Link repository sai | Annotation hoặc source URL lỗi | Đối chiếu slug tổ chức/repo và URL descriptor |
| Entity xuất hiện nhưng Docs lỗi | TechDocs chưa cấu hình hoặc chưa publish | Kiểm tra annotation, mkdocs, generator và publisher |

### 10.1 Thứ tự debug có hệ thống

1. **Kiểm tra URL:** file có tồn tại trên remote, đúng branch và đúng path không?
2. **Kiểm tra quyền:** Backstage backend có đọc được repository không? Credential có đúng host và scope không?
3. **Kiểm tra descriptor:** YAML parse được và đủ trường cần thiết không?
4. **Kiểm tra policy:** kind có được phép từ location này không? Người dùng có quyền đăng ký không?
5. **Kiểm tra processing:** location có được tiếp nhận? entity có lỗi processor/schema không?
6. **Kiểm tra reference:** owner và dependency có trỏ tới entity tồn tại không?
7. **Kiểm tra refresh:** Catalog đã đọc phiên bản descriptor mới nhất chưa?

Dùng Browser DevTools để xem request của frontend và backend logs để theo dõi Catalog. Khi chia sẻ lỗi, chỉ cung cấp URL không chứa credential, entity ref, mã trạng thái và đoạn log đã loại bỏ thông tin bí mật.

## 11. Bảo mật và quản trị nguồn đăng ký

Đăng ký repository tạo ra một luồng đọc dữ liệu từ Git vào backend. Đây là ranh giới tin cậy cần quản lý.

- **Allowlist nguồn:** giới hạn Git host, organization, project hoặc domain được phép đăng ký theo chính sách.
- **Giới hạn URL:** không cho phép người dùng tùy ý khiến backend truy cập địa chỉ nội bộ hoặc endpoint không tin cậy. Áp dụng policy/URL reader phù hợp để giảm nguy cơ SSRF.
- **Credential tối thiểu:** Git integration chỉ cần quyền đọc nội dung repository mà Catalog cần; không cấp quyền admin nếu không có yêu cầu.
- **Secret phía server:** token/private key không được lưu trong `catalog-info.yaml`, annotation, frontend config hoặc task output.
- **Review thay đổi:** descriptor có thể ảnh hưởng ownership và khám phá phần mềm; review thay đổi như code, đặc biệt với owner, system, lifecycle và annotation.
- **Quản lý nguồn có thẩm quyền:** xác định repository/provider nào sở hữu entity để tránh nhiều location cùng ghi một danh tính.
- **Theo dõi và thu hồi:** có quy trình xóa location/entity khi repository bị archive, chuyển tổ chức hoặc không còn được quản lý.
- **Không đồng nhất metadata với quyền:** owner trong Catalog giúp tìm người chịu trách nhiệm, nhưng backend permission policy mới quyết định người dùng có được thực hiện hành động nhạy cảm hay không.

Trong môi trường doanh nghiệp, không nên mở chức năng đăng ký URL tự do cho mọi người nếu backend chưa có policy bảo vệ nguồn. Một pull request vào repository catalog trung tâm hoặc provider đồng bộ có kiểm soát có thể phù hợp hơn.

## 12. Bài thực hành

### Nhiệm vụ

Đăng ký một service tên `hello-platform` từ repository sandbox vào Catalog.

### Các bước

1. Tạo repository sandbox và thêm `catalog-info.yaml` theo mẫu ở mục 4.
2. Chọn một Group owner đã tồn tại trong Catalog; nếu chưa có, đăng ký Group qua quy trình được phép.
3. Commit và push descriptor lên branch mà Backstage có thể đọc.
4. Dùng **Register Existing Component** để đăng ký URL file; nếu portal không hỗ trợ, khai báo location theo cấu hình được quản trị.
5. Chờ processing và tìm `component:default/hello-platform`.
6. Kiểm tra metadata, owner, tags, annotation và source location.
7. Thay đổi description qua pull request, merge và xác nhận Catalog cập nhật.
8. Thử một lỗi có kiểm soát ở sandbox (ví dụ sai owner reference), quan sát processing warning/error rồi sửa lại.

### Tiêu chí hoàn thành

- Entity xuất hiện trong Catalog với định danh đúng.
- Metadata hiển thị như descriptor.
- Owner được phân giải tới Group/User hợp lệ.
- Source location trỏ đúng repository và file.
- Bạn giải thích được cách đăng ký đã dùng và luồng backend xử lý.
- Bạn xác định được nơi kiểm tra khi URL, credentials, schema hoặc policy gặp lỗi.
- Không có secret trong repository descriptor hoặc log chia sẻ.

### Câu hỏi tự kiểm tra

1. Khác nhau giữa repository URL, descriptor URL, location và entity ref là gì?
2. Vì sao đăng ký URL repository gốc không nhất thiết đăng ký được Component?
3. Khi nào dùng UI Register, khi nào dùng cấu hình `catalog.locations` hoặc Entity Provider?
4. Nếu Catalog đã tiếp nhận location nhưng chưa có entity, cần xem trạng thái nào?
5. Vì sao private repository cần credential ở backend?
6. Đổi `metadata.name` khác đổi `metadata.title` ở điểm nào?
7. Vì sao không nên cho phép mọi người đăng ký URL tùy ý vào Catalog?

## 13. Tài liệu tham khảo

- [Software Catalog — Registering Components](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Software Catalog — Locations](https://backstage.io/docs/features/software-catalog/configuration/)
- [Software Catalog — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Software Catalog — External Integrations](https://backstage.io/docs/integrations/)
- [Backstage — Catalog Model](https://backstage.io/docs/features/software-catalog/catalog-model/)

> **Lưu ý phiên bản:** tên nút đăng ký, URL reader, Git integration, catalog rules và cách quản lý location có thể khác giữa các phiên bản Backstage hoặc portal đã tùy biến. Kiểm tra tài liệu và policy của instance đang sử dụng. Bài tập này tập trung vào đăng ký một descriptor từ repository; chưa thực hiện vòng Content QA chuyên môn.

