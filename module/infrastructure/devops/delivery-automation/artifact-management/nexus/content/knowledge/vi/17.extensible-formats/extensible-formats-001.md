# Đọc ma trận định dạng trước khi thiết kế kho mới

## 1. Vì sao cần đọc ma trận trước khi tạo repository?

Sonatype Nexus Repository là kho artifact đa định dạng. Ngoài Maven, npm và Docker, Nexus còn hỗ trợ nhiều hệ sinh thái như APT, Alpine, Ansible Galaxy, Conan, Conda, Go Modules, Helm, NuGet, PyPI, Raw, RubyGems, Rust/Cargo, Swift, Terraform và các định dạng khác.

Tuy nhiên, **một format được liệt kê là hỗ trợ không có nghĩa mọi loại repository của format đó đều khả dụng**. Cần phân biệt bốn câu hỏi:

1. Nexus có hỗ trợ format đó không?
2. Format có recipe **proxy**, **hosted**, **group** nào?
3. Recipe có được cung cấp trong edition/license và phiên bản đang chạy không?
4. Client, giao thức và toolchain của tổ chức có tương thích với cách Nexus triển khai format đó không?

Bài học thuộc chương **Định dạng mở rộng** của module vận hành Sonatype Nexus Repository. Mục tiêu là đọc đúng ma trận, kiểm tra recipe trong instance và chọn kiến trúc trước khi tạo repository, sửa CI hoặc chuyển đổi package manager.

Sau bài này, bạn có thể đọc ma trận format theo cột Proxy/Hosted/Group và edition; phân biệt hỗ trợ format với hỗ trợ từng repository type; kiểm tra giới hạn theo phiên bản, plugin cũ, database và entitlement; chọn type theo luồng publish/consume; xác định client/protocol, upstream URL và authentication; lập checklist thử nghiệm trước production.

> **Quy tắc thiết kế:** Đừng tạo repository chỉ vì nhìn thấy tên format. Hãy xác minh **format + type + edition/license + phiên bản + client compatibility + protocol/upstream** trước.

## 2. Format và repository type là hai trục độc lập

**Format** mô tả giao thức/layout mà Nexus cung cấp cho công cụ bên ngoài, ví dụ Maven2, npm, Docker, PyPI hoặc Raw.

**Repository type** mô tả vai trò lưu trữ và luồng dữ liệu:

| Type | Vai trò | Hành vi chính |
|---|---|---|
| **Proxy** | Truy cập và cache upstream | Nexus kiểm tra cache và có thể tải từ remote |
| **Hosted** | Lưu artifact tổ chức publish | CI/developer upload nội dung vào Nexus |
| **Group** | Gộp nhiều repository cùng format | Consumer dùng một URL; Nexus tìm qua các member theo thứ tự |

Một format có thể có đủ ba type, chỉ một hoặc hai type, hoặc có giới hạn theo version/edition. Ví dụ, Terraform được tài liệu Formats mô tả có proxy và hosted; không suy diễn có Terraform group. APT có proxy/hosted nhưng không có group. Vì vậy cần đọc từng cột thay vì chỉ tìm tên format.

~~~mermaid
flowchart TD
  F["Chọn format: ví dụ Conda"] --> V["Đọc bảng Formats"]
  V --> P{"Proxy có hỗ trợ?"}
  V --> H{"Hosted có hỗ trợ?"}
  V --> G{"Group có hỗ trợ?"}
  P --> E["Kiểm tra edition/license"]
  H --> E
  G --> E
  E --> R["Kiểm tra version/recipe trong Nexus"]
  R --> C["Kiểm tra client, protocol, upstream"]
  C --> D["Thử nghiệm rồi mới tạo production"]
~~~

## 3. Đọc ma trận Formats của Sonatype

Trang [Formats](https://help.sonatype.com/en/formats.html) là điểm bắt đầu để xem Nexus hỗ trợ format nào và type nào tương ứng. Bảng có các cột Format, Description, Proxy, Hosted và Group.

- **Proxy:** có thể cache nguồn từ xa?
- **Hosted:** có thể lưu artifact tổ chức publish?
- **Group:** có thể gộp repository cùng format thành endpoint chung?

Đọc từng dòng theo nhu cầu. Cần mirror package bên ngoài thì kiểm tra Proxy; phát hành package nội bộ thì kiểm tra Hosted; muốn một URL cho nhiều nguồn thì kiểm tra Group. Nếu cần cả publish nội bộ lẫn cache upstream, cần Hosted + Proxy; Group là lựa chọn bổ sung nếu được hỗ trợ.

### 3.1. Ví dụ cách đọc một số format

Bảng dưới đây mô tả các trường hợp đại diện từ trang Formats hiện hành, không thay thế việc tra cứu toàn bộ bảng khi triển khai:

| Format | Proxy | Hosted | Group | Cách đọc thiết kế |
|---|---:|---:|---:|---|
| Alpine | Có | Có | Có | Cache, lưu package nội bộ và hợp nhất nguồn |
| Ansible Galaxy | Có | Có | Có | Tổ chức collections nội bộ và upstream |
| APT | Có | Có | Không | Dùng endpoint proxy/hosted riêng |
| CocoaPods | Có | Không | Không | Proxy theo giới hạn format; không thiết kế hosted/group |
| Composer (PHP) | Có | Có | Có | Kết hợp package nội bộ và upstream |
| Conan | Có | Có | Có | Tổ chức C/C++ package qua hosted/proxy/group |
| Conda | Có | Có | Có | Xác minh version vì Conda Group được thêm ở bản mới |
| Raw | Có | Có | Có | HTTP storage linh hoạt, không tự áp package layout |
| RubyGems | Có | Có | Có | Cache và host gem, group endpoint nếu cần |
| Rust/Cargo | Có | Có | Có | Xác minh tương thích/plugin cũ |
| Swift | Có | Có | Có | Kiểm tra cách Xcode/SwiftPM truy cập registry |
| Terraform | Có | Có | Không | Proxy/hosted; không suy ra group |

Ký hiệu “Có/Không” phản ánh bảng Formats tại thời điểm biên soạn. **Ma trận online và recipe của đúng instance mới là căn cứ cuối cùng** vì Sonatype có thể bổ sung format/type hoặc thay đổi theo version/edition.

### 3.2. Đọc cả ghi chú trong mô tả format

Một số giới hạn nằm trong phần mô tả hoặc trang chuyên biệt chứ không nằm ở dấu tick:

- CocoaPods format không đồng nghĩa với Apple Swift Package Manager; đây là hệ sinh thái khác nhau.
- Rust/Cargo có cảnh báo không tương thích với Community plugin cũ; cần kiểm tra migration path.
- Một format có thể chỉ hỗ trợ một số kiểu client/protocol hoặc yêu cầu version tối thiểu.
- Trang format có thể ghi rõ “NEW IN” version đối với repository type mới.

Không chỉ copy dấu tick. Mở trang chuyên biệt của format và đọc Requirements, Limitations, Authentication, Client Configuration và Repository Creation.

## 4. Ma trận format và edition/license

Bảng Formats cho biết repository type; **Feature Matrix** và trang edition giải thích capability có ở tier nào. Hai nguồn khác nhau:

| Tài liệu | Câu hỏi trả lời |
|---|---|
| [Formats](https://help.sonatype.com/en/formats.html) | Format có Proxy/Hosted/Group hay không? |
| [Nexus Repository Feature Matrix](https://help.sonatype.com/en/nexus-repository-feature-matrix.html) | Feature có ở Community/Pro/Pro+ hay không? |
| [Nexus Repository Tiers and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html) | Capability theo edition/tier và deployment model |
| Trang chuyên biệt của format | Điều kiện client, protocol, upstream và version |
| Recipe list của Nexus instance | Cấu hình thực tế có thể tạo trên instance này không? |

Không trộn hai ma trận thành một kết luận đơn giản. Một format có thể xuất hiện trong nhiều distributions nhưng các tính năng bảo mật, HA, cloud blob, federation hoặc policy nâng cao phụ thuộc edition. Một capability được cấp quyền cũng không có nghĩa recipe/type của format khác được bật.

### 4.1. Kiểm tra Community, Pro, Pro+ và Enterprise

Tên tier và entitlement có thể thay đổi. Dùng trang [Nexus Repository Tiers and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html) để xác nhận license hiện tại.

Trước khi chốt kiến trúc, xác minh edition/plan, license và trạng thái entitlement, Feature Matrix, hosted/proxy/group recipe trong UI/API, giới hạn operational/usage và add-on entitlement riêng nếu có.

Không dùng kết quả trên Nexus Cloud để kết luận Nexus self-hosted Community có cùng feature set. Account admin cũng không thể bật feature bị license giới hạn.

## 5. Version có thể làm thay đổi ma trận

Nexus bổ sung repository type theo phiên bản. Tài liệu chuyên biệt có thể đánh dấu thời điểm hỗ trợ mới. Ví dụ trên tài liệu Sonatype hiện hành:

- **Go Hosted Repository** được ghi là mới trong Nexus Repository **3.93.0**.
- **Conda Group Repository** được ghi là mới trong Nexus Repository **3.92.0**.

Hai instance cùng edition nhưng khác version có thể hiển thị recipe khác nhau.

### 5.1. Ví dụ: Go

Tài liệu [Create a Go Repository](https://help.sonatype.com/en/create-a-go-repository.html) mô tả Go proxy với remote storage như `https://proxy.golang.org`, Go hosted để lưu artifact nội bộ và Go group để kết hợp repository tương thích. Hosted được ghi **NEW IN 3.93.0**.

Nếu Nexus ở version thấp hơn, không thấy Go Hosted recipe có thể là giới hạn version chứ không phải lỗi quyền. Không tạo Raw repository rồi tuyên bố tương đương Go hosted. Kiểm tra upgrade path, client support và cấu hình module path. Nếu chưa thể nâng cấp, xác định giải pháp lưu trữ thay thế được hỗ trợ và ghi rõ trade-off.

### 5.2. Ví dụ: Conda

Tài liệu [Create a Conda Repository](https://help.sonatype.com/en/create-a-conda-repository.html) ghi Conda Group là **NEW IN 3.92.0**. Nếu tổ chức chỉ dùng Conda proxy và hosted trên version cũ, đừng mặc định group có sẵn. Kiểm tra recipe sau upgrade và thử `conda`/`mamba` client với channel URL thực tế.

### 5.3. Ma trận quyết định trước upgrade

| Câu hỏi | Nếu chưa đạt |
|---|---|
| Version hiện tại có recipe cần dùng? | Cân nhắc upgrade hoặc topology khác |
| Version đích hỗ trợ client/protocol? | Tạo lab và kiểm thử trước rollout |
| Upgrade yêu cầu database/runtime/storage gì? | Lập kế hoạch migration/backup |
| Plugin cũ có xung đột format mới? | Xác minh tương thích/migration |
| Có thể rollback version/config/data? | Chưa nâng cấp production |

Đánh giá database, Java/runtime, plugin, blob store, reverse proxy, backup/restore và client trước upgrade.

## 6. Chọn repository type theo nhu cầu

| Nhu cầu | Type nên xem xét | Ví dụ |
|---|---|---|
| Tải package từ nguồn ngoài và cache | Proxy | Maven Central, npm registry, PyPI upstream |
| Publish package/library của tổ chức | Hosted | Maven releases, npm package, Go module khi version hỗ trợ |
| Một URL resolve nhiều nguồn | Group | maven-public, npm group, Cargo group |
| Format không có Group | Proxy + Hosted URL riêng | APT hoặc Terraform |
| HTTP file storage linh hoạt | Raw | Binary, installer, generated site |
| Namespace/private policy khác | Hosted riêng hoặc group riêng | Package team nhạy cảm |
| Upstream cần credentials riêng | Proxy riêng | Registry đối tác |
| Version hiện tại thiếu recipe | Chưa tạo production | Upgrade hoặc giải pháp được hỗ trợ |

Không nhất thiết tạo đủ Hosted/Proxy/Group. Nếu format chỉ hỗ trợ Proxy và tổ chức chỉ cần cache upstream, tạo Proxy. Nếu format có Hosted nhưng không Group, dùng URL Hosted cho publish và URL Proxy cho download. Nếu Group không tạo giá trị rõ ràng, giữ URL riêng.

Với Raw, tự định nghĩa naming convention, checksum, retention và metadata vì Nexus không áp package layout chuyên biệt như Maven.

## 7. Kiểm tra protocol và client trước khi tạo repository

Dấu tick trong matrix chỉ cho biết type được hỗ trợ; nó không thay thế kiểm thử package manager.

| Lĩnh vực | Cần xác minh |
|---|---|
| Client | Package manager/tool version nào được hỗ trợ? |
| Protocol | REST, HTTP endpoint, registry API hay protocol riêng? |
| Layout | Path/namespace/version được quy ước thế nào? |
| Metadata | Index, manifest, checksum, signature được tạo/refresh ra sao? |
| Authentication | Client hỗ trợ Basic/Bearer/token kiểu nào? |
| TLS | CA/certificate trust và hostname hợp lệ? |
| Publish | Publish vào hosted trực tiếp hay có write routing đặc biệt? |
| Resolve | Có thể dùng group URL không? |
| Upstream | URL remote, credentials, proxy/rate limits có hoạt động? |
| Cache | Component age, metadata age, negative cache có tác động? |
| Compatibility | Plugin, OS, CPU architecture, database/runtime có giới hạn? |

### 7.1. Xác thực không đồng nhất giữa mọi format

Nexus hỗ trợ nhiều cơ chế authentication, nhưng standard client của từng format khác nhau. Trang [Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html) có bảng Basic/Bearer theo format.

Không mặc định mọi client gửi bearer token được. Nếu client chỉ hỗ trợ Basic, xác nhận cách dùng service account token theo hướng dẫn. Không lưu token trong file đã commit. Thử đúng client version và account có quyền tối thiểu; xác minh 401/403 ở Nexus và reverse proxy.

### 7.2. Upstream không chỉ là một URL

Với Proxy, đánh giá remote URL, quyền truy cập upstream, credentials, rate limit, metadata/artifact access, TLS trust, routing rule, cache path và hành vi khi upstream outage.

## 8. Đọc recipe trong Nexus UI

Theo [Creating Repositories](https://help.sonatype.com/en/creating-repositories.html), quản trị viên cần privilege phù hợp để tạo repository; UI yêu cầu chọn format và repository type trong lựa chọn khả dụng.

1. Mở **Settings → Repositories → Create Repository** (Nexus One UI); Classic UI có menu tương đương.
2. Chọn format mục tiêu.
3. Quan sát recipe/type xuất hiện: Proxy, Hosted, Group.
4. Chọn recipe và đọc trường bắt buộc/tuỳ chọn.
5. Ghi remote storage, blob store, member repositories, connector/endpoint, authentication và cache settings.
6. Kiểm tra field nào bị ẩn/không khả dụng do edition/version.
7. Cancel nếu chỉ kiểm tra; không tạo production repository trước khi hoàn tất thiết kế.

**Recipe list là bằng chứng về khả năng thao tác của instance đang chạy**. Nếu khác tài liệu, kiểm tra edition/license, quyền admin và version trước khi kết luận.

### 8.1. Khi recipe không xuất hiện

| Nguyên nhân | Cách xác minh |
|---|---|
| Format không hỗ trợ type | Đọc đúng hàng/cột Formats |
| Nexus version quá cũ | Xem version và ghi chú NEW IN |
| Edition/entitlement không đủ | Feature Matrix/license |
| User thiếu quyền repository-admin-add | Kiểm tra repository admin privilege |
| Plugin format cũ/xung đột | Plugin compatibility/migration docs |
| UI filter hoặc chọn sai format | Chọn lại đúng format |
| Tài liệu cho version khác | Dùng docs/API reference phù hợp release |

Đừng tạo Raw repository để lách một format thiếu hỗ trợ nếu client cần protocol, metadata, authentication hoặc API chuyên biệt. Raw không tự biến thành registry chuẩn.

## 9. Ví dụ thiết kế theo nhu cầu

### 9.1. APT: hosted và proxy, không group

~~~text
apt-internal (hosted)
apt-ubuntu-proxy (proxy)
~~~

Vì bảng Formats hiện không có Group cho APT, consumer dùng endpoint phù hợp cho từng nguồn hoặc một lớp cấu hình ngoài đã được thiết kế; không tạo APT group bằng cách suy rộng từ Maven. Kiểm tra layout distribution, metadata Release/Packages, signature và client source list.

### 9.2. Terraform: proxy và hosted

Terraform trong bảng Formats có proxy và hosted, không có group. Thiết kế cần phân biệt nguồn module/provider cần proxy với nội dung nội bộ cần hosted, đồng thời xác minh Terraform registry protocol và namespace/hostname mapping. Không giả định Terraform group tồn tại.

### 9.3. Raw: HTTP file storage

Raw là format linh hoạt, không áp package layout bắt buộc. Có thể dùng Raw hosted để phát hành installer/binary hoặc Raw proxy để cache file upstream nếu version hỗ trợ. Tổ chức cần tự định nghĩa naming/version, metadata/manifest, SHA-256/signature, quyền upload/download, cleanup/retention và cách CI publish.

Không gọi Raw repository là Maven/npm/OCI registry: package manager không tự hiểu protocol của Raw.

### 9.4. Go và Conda: recipe phụ thuộc version

Nếu yêu cầu Go Hosted hoặc Conda Group, xác minh version tối thiểu theo trang hướng dẫn format trước khi tạo. Thử client thực tế trong lab sau upgrade; không dừng ở việc thấy format tổng thể xuất hiện trên Formats.

## 10. Quy trình thiết kế repository theo ma trận

~~~mermaid
flowchart TD
  A["Xác định hệ sinh thái và client"] --> B["Tra trang Formats"]
  B --> C["Chọn Proxy / Hosted / Group"]
  C --> D{"Type có hỗ trợ?"}
  D -->|Không| E["URL riêng / giải pháp được hỗ trợ / upgrade"]
  D -->|Có| F["Tra Feature Matrix và edition/license"]
  F --> G{"Entitlement đủ?"}
  G -->|Không| E
  G -->|Có| H["Kiểm tra version và recipe trong instance"]
  H --> I{"Recipe và client tương thích?"}
  I -->|Không| E
  I -->|Có| J["Thiết kế upstream, RBAC, storage, cache"]
  J --> K["Lab create/publish/resolve/verify"]
  K --> L["Review rồi mới triển khai production"]
~~~

### 10.1. Phiếu thiết kế

~~~yaml
repositoryDesign:
  format: "conda"
  nexusVersion: "VERSION_FROM_INSTANCE"
  edition: "EDITION_FROM_LICENSE"
  client:
    tool: "conda"
    version: "VERSION_FROM_CLIENT"
  requiredTypes:
    - proxy
    - hosted
    - group
  matrixChecked: true
  recipeCheckedInInstance: true
  upstream:
    required: true
    url: "UPSTREAM_URL"
  auth:
    method: "AUTH_METHOD_SUPPORTED_BY_CLIENT"
  storage:
    blobStore: "BLOB_STORE_NAME"
  decision:
    status: "approved-for-lab"
    notes: "Production decision after validation."
~~~

Đây là mẫu nội bộ, không phải Nexus API payload. Không điền token/password. Chỉ chuyển trạng thái approved sau khi kiểm tra ma trận, entitlement, recipe và client.

## 11. Checklist trước production

| Nhóm | Kiểm tra | Bằng chứng |
|---|---|---|
| Format | Format tồn tại trên trang Formats | Hàng format và mô tả |
| Repository type | Proxy/Hosted/Group đúng cột | Dấu hỗ trợ và recipe |
| Edition | Entitlement đủ cho feature | Feature Matrix/license |
| Version | Có recipe ở version đang chạy | Version và UI/API |
| Client | Package manager được hỗ trợ | Lệnh resolve/publish lab |
| Protocol | URL/path/metadata phù hợp | Request/log và client result |
| Upstream | Remote URL/auth/TLS/rate-limit | Proxy test |
| Storage | Blob store/capacity/backup | Monitoring/restore test |
| RBAC | Publish/read/delete đúng role | Permission tests |
| Cache | Metadata/component/negative cache phù hợp | Cache hit/miss/refresh test |
| Group | Format có group, member order rõ | Group configuration |
| Security | Token, signature, SBOM/policy theo yêu cầu | CI secret handling và scan |
| Operations | Cleanup, monitoring, recovery, owner | Runbook và RTO/RPO |

## 12. Troubleshooting khi thiết kế sai format/type

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Không thấy Proxy/Hosted/Group recipe | Type không hỗ trợ, version/license hoặc privilege | Đối chiếu Formats và instance |
| Tạo proxy nhưng không publish được | Format chỉ có Proxy hoặc target không phải Hosted | Kiểm tra cột Hosted |
| Có hosted nhưng client không resolve | Path/metadata/protocol/auth sai | Format-specific client guide |
| Client resolve trực tiếp nhưng group lỗi | Group không hỗ trợ, member order/permissions sai | Kiểm tra Group column/config |
| Cùng format nhưng môi trường khác nhau | Nexus version, edition/plugin khác | Thu thập version và entitlement |
| Recipe mới không có sau upgrade | Upgrade chưa hoàn tất, plugin xung đột | Startup logs và compatibility |
| 401/403 | Client auth method/role không phù hợp | Token matrix và RBAC |
| Proxy 404 dù upstream có package | Remote path, metadata age, negative cache, routing | Kiểm tra upstream/cache |
| Upload thành công nhưng consumer không thấy | Publish sai hosted, group thiếu member, metadata | Tra hosted asset và group |
| Dùng Raw thay registry chuẩn | Client cần protocol/layout chuyên biệt | Dùng format chuyên dụng |
| Upgrade tạo regression | Client/protocol/plugin/database compatibility | Lab upgrade và rollback |

### 12.1. Trình tự điều tra

1. Ghi Nexus version, edition/license và client version.
2. Ghi format, type và recipe đã chọn.
3. Tra Formats để xác định type có hỗ trợ.
4. Tra Feature Matrix để xác định entitlement.
5. Xem UI/API có recipe tương ứng không.
6. Đọc format-specific documentation và compatibility notes.
7. Tái hiện bằng client thật trong lab.
8. Phân loại lỗi: unsupported type, auth, path/protocol, upstream/cache hoặc storage.
9. Chỉ thay đổi production sau khi có kết quả thử nghiệm và phương án rollback.

## 13. Bài thực hành: đọc ma trận trước khi thiết kế

**Mục tiêu:** chọn đúng repository type cho các nhu cầu khác nhau.

### Bài A — So sánh APT và Terraform

1. Mở trang Formats.
2. Xác định Proxy/Hosted/Group cho APT.
3. Làm tương tự cho Terraform.
4. Viết topology đáp ứng publish nội bộ và cache upstream.
5. Giải thích vì sao không tạo group cho format thiếu hỗ trợ.

### Bài B — Version gate cho Go và Conda

1. Mở trang Go Repository và ghi version NEW IN cho Hosted.
2. Mở trang Conda Repository và ghi version NEW IN cho Group.
3. So sánh với Nexus version của lab.
4. Xác định recipe cần dùng có xuất hiện trong UI không.
5. Viết phương án nếu version chưa hỗ trợ.

### Bài C — Raw hay format chuyên biệt?

1. Giả lập nhu cầu lưu installer nội bộ qua HTTP download.
2. Thiết kế Raw hosted với path, checksum và retention.
3. Giả lập nhu cầu publish Maven dependency.
4. So sánh vì sao Raw không thay Maven hosted.
5. Xác định consumer thực tế gọi endpoint nào.

### Bài D — Bằng chứng trước khi tạo production

Hoàn thiện phiếu thiết kế phần 10.1, đính kèm link ma trận, feature matrix, trang format-specific, Nexus version và output thử nghiệm client. Reviewer khác phải tái hiện được lý do chọn Proxy/Hosted/Group.

### Tiêu chí PASS

| Tiêu chí | PASS khi... |
|---|---|
| Format | Xác định đúng hệ sinh thái/client/protocol |
| Type | Đọc đúng từng cột Proxy/Hosted/Group |
| Edition | Kiểm tra entitlement thay vì suy từ instance khác |
| Version | Nhận diện recipe phụ thuộc version |
| Client | Có test resolve/publish bằng tool thực tế |
| Protocol | Hiểu path, metadata và auth |
| Thiết kế | Chọn topology đúng yêu cầu, không tạo type không hỗ trợ |
| Evidence | Có link tài liệu và phiếu quyết định review được |

## 14. Câu hỏi tự kiểm tra

1. **Format và repository type khác nhau gì?** Format là protocol/layout; type là vai trò Proxy/Hosted/Group.
2. **Format xuất hiện trong bảng nghĩa là có cả ba type?** Không, đọc từng cột.
3. **Formats có thay thế Feature Matrix không?** Không; một bảng mô tả type theo format, bảng kia capability theo edition.
4. **Vì sao cần Nexus version?** Một số recipe mới chỉ có từ version nhất định.
5. **Go Hosted được ghi nhận mới từ version nào?** 3.93.0 trong tài liệu hiện hành.
6. **Conda Group được ghi nhận mới từ version nào?** 3.92.0 trong tài liệu hiện hành.
7. **APT có group theo bảng Formats đang tra không?** Không.
8. **Terraform có group theo bảng Formats đang tra không?** Không.
9. **Raw có thay Maven/NuGet registry không?** Không tự động; Raw không cung cấp package protocol/metadata chuyên biệt.
10. **Recipe không xuất hiện, có chắc do license?** Không; có thể do version, type, privilege hoặc plugin.
11. **Mọi client hỗ trợ Bearer token không?** Không; kiểm tra bảng authentication theo format/client.
12. **Proxy có phải backup upstream không?** Không; cache có age/retention, upstream có thể đổi/xóa nội dung.
13. **Group order có quan trọng không?** Có, Nexus tìm member tuần tự và trả match đầu tiên.
14. **Trước production cần bằng chứng gì?** Format/type matrix, entitlement, recipe, client smoke test, RBAC, cache và storage.
15. **Khi nào chọn Raw?** Khi cần lưu/phục vụ file linh hoạt và có thể tự định nghĩa metadata, naming và integrity.

## Tài liệu tham khảo chính thức

- [Formats](https://help.sonatype.com/en/formats.html): danh sách format và cột Proxy/Hosted/Group.
- [Nexus Repository Feature Matrix](https://help.sonatype.com/en/nexus-repository-feature-matrix.html): feature theo Community/Pro/Pro+.
- [Nexus Repository Tiers and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html): entitlement/edition.
- [Creating Repositories](https://help.sonatype.com/en/creating-repositories.html): quy trình tạo repository và privilege.
- [Repository Types](https://help.sonatype.com/en/repository-types.html): hành vi hosted/proxy/group và member order.
- [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): field thay đổi theo format/type.
- [Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html): authentication theo format.
- [Create a Go Repository](https://help.sonatype.com/en/create-a-go-repository.html): Go Hosted mới trong 3.93.0.
- [Create a Conda Repository](https://help.sonatype.com/en/create-a-conda-repository.html): Conda Group mới trong 3.92.0.
- [Repository Management](https://help.sonatype.com/en/repository-management.html): quản lý và privilege repository.

*Tên format, dấu hỗ trợ, entitlement và recipe có thể thay đổi theo release. Ví dụ version trích từ tài liệu Sonatype hiện hành tại thời điểm biên soạn. Trước khi tạo production repository, xác minh lại trên ma trận online, feature matrix và UI/API của đúng Nexus instance.*
