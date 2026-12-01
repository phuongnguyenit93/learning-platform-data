# Điều tra entity không xuất hiện, processing lỗi hoặc nguồn bị trùng

Software Catalog chỉ hữu ích khi entity được đăng ký từ nguồn đáng tin cậy, xử lý thành công và duy trì được quan hệ chính xác với các thành phần khác. Trong thực tế, developer có thể không tìm thấy service vừa đăng ký, trang Catalog hiển thị lỗi processing, owner hoặc dependency không resolve, hoặc cùng một entity xuất hiện từ nhiều repository/location. Những triệu chứng này thường bắt nguồn từ các giai đoạn khác nhau của luồng ingestion nên cần điều tra theo từng lớp.

Bài học này thuộc chương **Xử lý sự cố** của module DEVOPS_BACKSTAGE. Module hướng dẫn xây dựng developer portal với Backstage, kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; đồng thời thực hành phát triển plugin, tích hợp công cụ DevOps, quản lý danh tính và triển khai portal an toàn. Bài học tập trung điều tra entity không xuất hiện, processing lỗi hoặc nguồn bị trùng; xác định điểm hỏng từ location/provider đến parser, processor và relation; khôi phục nguồn metadata có thẩm quyền; và xác minh Catalog sau khi sửa.

## 1. Mục tiêu điều tra

Sau bài này, người học có thể:

1. Mô tả luồng dữ liệu từ Catalog location/provider tới entity được hiển thị.
2. Phân biệt entity không được ingest, entity có processing error và entity có relation chưa resolve.
3. Điều tra lỗi YAML, schema, entity reference, quyền truy cập repository và discovery filter.
4. Nhận diện nhiều nguồn khai báo cùng entity reference.
5. Xác định nguồn sự thật và xử lý duplicate mà không tạo thêm entity giả.
6. Điều tra entity stale/orphan và chu kỳ refresh.
7. Dùng Backstage UI, Catalog API và backend logs để thu thập bằng chứng.
8. Sửa metadata qua nguồn quản lý chính thức và xác minh kết quả.
9. Bảo vệ Catalog ingestion khỏi nguồn không đáng tin và metadata chứa secret.

## 2. Bối cảnh: service vừa đăng ký nhưng không xuất hiện

Đội Commerce vừa tạo repository Java Spring Boot có file catalog-info.yaml cho service order-service. Developer đăng ký repository qua Catalog Import và thấy thông báo hoàn tất. Tuy nhiên, khi tìm trong Catalog, entity không xuất hiện. Một đồng nghiệp khác lại nhìn thấy entity có owner Unknown, còn trang entity cũ vẫn trỏ tới repository đã archive.

Có thể tồn tại nhiều lỗi độc lập:

- Repository URL không được Catalog backend truy cập.
- File descriptor nằm sai branch hoặc sai path.
- Catalog location đã được đăng ký nhưng parser không đọc được YAML.
- Entity descriptor thiếu field bắt buộc hoặc dùng kind không hợp lệ.
- Entity được tạo nhưng owner reference trỏ tới Group chưa tồn tại.
- Hai repository cùng khai báo Component có cùng namespace/name.
- Discovery provider tiếp tục phát hiện repository cũ.
- Một entity bị orphan sau khi location nguồn bị xóa.

Thông báo Import thành công thường chỉ xác nhận một bước trong workflow. Cần kiểm tra entity đã được ingest, xử lý và lưu hay chưa.

## 3. Hiểu luồng ingestion của Software Catalog

Một mô hình tổng quát:

~~~mermaid
flowchart TD
    A["Source: repository / URL / directory"] --> B["Location registration or Entity Provider"]
    B --> C["Read and parse descriptor"]
    C --> D["Validate entity schema"]
    D --> E["Processors and entity references"]
    E --> F["Catalog storage and stitching"]
    F --> G["Catalog API"]
    G --> H["Backstage UI"]
    C --> X["Read / parse error"]
    D --> Y["Schema / validation error"]
    E --> Z["Reference / processing issue"]
    F --> W["Conflict / stale / orphan"]
~~~

Các thành phần chính:

- **Source:** repository, URL, file hoặc hệ thống danh tính chứa metadata.
- **Location:** chỉ dẫn để Catalog biết cần đọc descriptor ở đâu.
- **Entity Provider:** thành phần đồng bộ entity từ nguồn bên ngoài như repository discovery hoặc directory.
- **Parser/Reader:** lấy nội dung và phân tích descriptor.
- **Validator:** kiểm tra cấu trúc và schema của entity.
- **Processor:** chuẩn hóa entity, xử lý annotation và tạo relation từ reference.
- **Catalog storage/stitching:** lưu entity và tổng hợp quan hệ/trạng thái.
- **Catalog API/UI:** cung cấp entity cho portal.

Không phải mọi cấu hình đều dùng cùng một đường ingestion. Static location, Catalog Import và Entity Provider có cách quản lý nguồn khác nhau. Khi điều tra, xác định entity đến từ đường nào trước khi sửa.

## 4. Phân biệt năm nhóm triệu chứng

| Triệu chứng | Dấu hiệu | Lớp cần điều tra |
| --- | --- | --- |
| Entity không xuất hiện | Không tìm thấy theo kind/name | Registration, provider discovery, source access, parse |
| Processing error | Entity hoặc location có lỗi xử lý | YAML, schema, reader, processor, reference |
| Relation thiếu | Entity tồn tại nhưng owner/API/dependency không liên kết | Entity reference và entity đích |
| Duplicate/conflict | Nhiều nguồn khai báo cùng định danh | Source ownership, location/provider overlap |
| Stale/orphan | Entity không cập nhật hoặc còn tồn tại sau khi nguồn biến mất | Refresh, provider reconciliation, orphan lifecycle |

Không dùng cùng một cách sửa cho cả năm nhóm. Ví dụ, thêm lại location sẽ không giải quyết duplicate nếu hai location vẫn cùng phát một entity reference.

## 5. Xác định entity identity trước khi tìm duplicate

Catalog định danh entity dựa trên tổ hợp:

~~~text
kind + namespace + metadata.name
~~~

Ví dụ:

| Entity reference | Định danh |
| --- | --- |
| component:default/order-service | Component, namespace default, name order-service |
| component:commerce/order-service | Component, namespace commerce, name order-service |
| resource:default/order-service | Resource, namespace default, name order-service |

Ba entity trên không cùng một định danh vì kind hoặc namespace khác nhau. Ngược lại, hai descriptor cùng khai báo Component trong namespace default với name order-service sẽ cùng trỏ tới một entity identity dù repository hoặc URL khác nhau.

### Kiểm tra identity

1. Xác nhận kind.
2. Xác nhận namespace; nếu không khai báo, kiểm tra namespace mặc định.
3. Xác nhận metadata.name.
4. Chuẩn hóa entity reference theo định dạng Catalog.
5. Tìm mọi location/provider có thể phát identity đó.

Đừng đổi namespace hoặc name chỉ để hết cảnh báo duplicate. Việc đổi identity có thể làm hỏng link, relation, template output, TechDocs association hoặc tham chiếu từ service khác.

## 6. Entity không xuất hiện: kiểm tra theo thứ tự

### Bước 1 — Xác nhận nguồn đăng ký

Hỏi:

- Entity được đăng ký qua Catalog Import, static location hay discovery provider?
- Repository hoặc URL nào là nguồn?
- Branch/ref nào được đọc?
- Descriptor nằm ở path nào?
- Location có còn tồn tại trong cấu hình/provider không?
- Có bị xóa hoặc bị policy từ chối không?

Lưu lại URL nguồn, thời điểm đăng ký và identity của người thực hiện.

### Bước 2 — Kiểm tra nguồn có thể truy cập

Catalog backend là thành phần đọc repository, không phải browser của người dùng. Developer có thể mở repository private trong trình duyệt nhưng backend vẫn không có credential.

Kiểm tra:

- DNS và TLS từ network của Backstage backend.
- Repository private/public và quyền đọc.
- Credential/integration được cấu hình cho backend.
- URL đúng định dạng và trỏ tới nội dung thô mà reader hỗ trợ.
- Branch/ref và path đúng chữ hoa/chữ thường.
- Rate limit hoặc API quota của Git provider.
- Proxy/firewall/egress policy.

Không gửi token cá nhân qua chat hoặc đưa token vào URL. Dùng integration credential hoặc secret store của backend theo policy.

### Bước 3 — Xác minh file descriptor

Kiểm tra:

- Tên file đúng với discovery convention nếu provider yêu cầu.
- File nằm trong branch/path đã đăng ký.
- Nội dung là YAML hợp lệ.
- Có một entity descriptor đúng cấu trúc.
- File không rỗng hoặc bị merge conflict.
- Encoding là UTF-8 và không có ký tự bất thường ở đầu file.

### Bước 4 — Kiểm tra Catalog processing

Mở Catalog UI và xem trạng thái processing/location. Kiểm tra backend logs theo timestamp, location URL, entity reference hoặc request/correlation ID. Phân biệt lỗi đọc source, parse YAML, validation schema và processor.

### Bước 5 — Refresh và xác minh

Sau khi sửa nguồn, yêu cầu refresh theo cơ chế được portal cho phép hoặc chờ provider poll/reconciliation. Sau đó xác minh qua Catalog API và UI. Không kết luận chỉ dựa trên việc file trong Git đã đổi.

## 7. Lỗi repository URL và private source

Một URL có thể mở được trong browser nhưng backend không thể đọc do:

- Browser dùng session đăng nhập cá nhân.
- Repository yêu cầu token nhưng backend chưa có integration.
- URL là trang HTML thay vì raw descriptor.
- Git provider redirect sang login hoặc URL mới.
- Backend egress bị chặn.
- TLS certificate chain không được trust.
- URL trỏ tới branch/tag đã bị xóa.
- Provider discovery chỉ quét một số organization/project.

### Phân biệt lỗi 401, 403 và 404

| Tình trạng | Ý nghĩa thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| 401 Unauthorized | Thiếu hoặc credential không hợp lệ | Backend integration, token expiry, auth flow |
| 403 Forbidden | Đã nhận diện nhưng không đủ quyền hoặc bị policy chặn | Repository permission, org policy, API scope |
| 404 Not Found | Sai path/ref hoặc provider che giấu repository không được phép đọc | Repo slug, branch, file path, access |
| 429 Too Many Requests | Bị rate limit | Poll frequency, provider quota, backoff |
| 5xx | Git provider/proxy/backend gặp lỗi | Provider status, network, retry và logs |

Status code là tín hiệu, không phải kết luận cuối cùng. Một số Git provider trả 404 cho tài nguyên private mà caller không được phép xem.

### Checklist nguồn private

- [ ] Backstage backend có integration đúng host.
- [ ] Credential thuộc service identity được quản lý.
- [ ] Credential chỉ có quyền đọc repository cần thiết.
- [ ] URL target không chứa token hoặc password.
- [ ] Backend có network route tới Git provider.
- [ ] Branch và path được provider hỗ trợ.
- [ ] Rate limit và retry policy được quan sát.
- [ ] Audit log ghi được hoạt động đọc source.

## 8. Lỗi YAML và entity schema

Một file YAML hợp lệ về cú pháp chưa chắc là một entity hợp lệ theo Catalog schema.

Ví dụ descriptor Component tối thiểu:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: order-service
  description: Spring Boot service xử lý đơn hàng
spec:
  type: service
  lifecycle: production
  owner: group:default/team-commerce
~~~

Các lỗi thường gặp:

- Thiếu apiVersion hoặc dùng API version không được hỗ trợ.
- kind sai chính tả hoặc không đúng entity kind.
- metadata.name không tuân thủ quy tắc định danh.
- spec bị thiếu hoặc sai kiểu dữ liệu.
- owner là chuỗi tự do thay vì entity reference.
- providesApis/dependsOn dùng scalar khi schema yêu cầu array.
- YAML indentation sai.
- Dùng tab thay spaces.
- Giá trị có dấu hai chấm hoặc ký tự đặc biệt nhưng không quote đúng.
- Copy nhiều descriptor vào một file nhưng cấu trúc không đúng.

### Ví dụ lỗi indentation

Sai:

~~~yaml
spec:
type: service
  lifecycle: production
~~~

Đúng:

~~~yaml
spec:
  type: service
  lifecycle: production
~~~

### Kiểm tra trước khi đăng ký

- Dùng YAML parser/validator trong CI hoặc editor.
- Kiểm tra schema của entity kind.
- Kiểm tra field bắt buộc và kiểu dữ liệu.
- Kiểm tra entity reference với Catalog hiện có.
- Review thay đổi metadata cùng pull request.

Không tự thêm field lạ để né schema error. Đối chiếu với entity model và phiên bản Backstage mà portal đang chạy.

## 9. Lỗi entity reference và relation không resolve

Entity có thể xuất hiện bình thường nhưng relation owner, system hoặc dependency không được tạo vì reference sai hoặc entity đích chưa có.

Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: order-service
spec:
  type: service
  lifecycle: production
  owner: group:default/team-commerce
  system: system:default/order-platform
  providesApis:
    - api:default/order-api
  dependsOn:
    - resource:default/orders-db
~~~

Các reference trên chỉ tạo relation mong muốn khi entity đích tương ứng tồn tại và được Catalog xử lý.

### Kiểm tra owner

1. Mở Group reference.
2. Xác nhận kind là Group, namespace và name đúng.
3. Kiểm tra directory provider có đồng bộ Group đó không.
4. Kiểm tra Group không bị disable/removed theo nguồn.
5. Xác nhận owner relation trên Component.

### Kiểm tra System/API/Resource

- System reference phải trỏ tới System entity.
- providesApis phải trỏ tới API entity.
- dependsOn phải dùng đúng kind của entity đích.
- consumesApis chỉ dùng khi Component thực sự tiêu thụ API.
- Namespace phải khớp; không tự giả định mọi entity đều nằm ở default.

Một relation thiếu không nhất thiết có nghĩa toàn bộ entity bị invalid. Kiểm tra entity processing status riêng với relation graph.

## 10. Entity xuất hiện nhưng có processing error

Processing error có thể phát sinh ở nhiều giai đoạn:

| Giai đoạn | Ví dụ lỗi | Bằng chứng cần xem |
| --- | --- | --- |
| Read source | URL timeout, 401, TLS error | Backend logs, source URL, integration |
| Parse | YAML syntax error, unsupported document | Parser error và file line |
| Validate | Schema thiếu field hoặc sai type | Validation message và entity kind |
| Process | Annotation/processor không xử lý được | Processor name, error stack, plugin config |
| Resolve reference | Entity đích không tồn tại hoặc sai kind | Entity reference và Catalog search |
| Stitch/store | Conflict, ownership hoặc storage issue | Entity status, provider logs, backend database health |

### Quy tắc điều tra

1. Ghi nguyên văn processing error và timestamp.
2. Xác định entity reference/location liên quan.
3. Tìm lỗi đầu tiên trong chuỗi logs; lỗi sau có thể chỉ là hệ quả.
4. Xác định processor/plugin nào tạo lỗi.
5. Kiểm tra cấu hình và phiên bản plugin tương ứng.
6. Tạo bản sửa nhỏ trong nguồn metadata.
7. Refresh/reconcile rồi xác minh lại.

Không xóa entity rồi đăng ký lại ngay khi gặp processing error. Làm vậy có thể che mất bằng chứng và gây thêm location hoặc duplicate.

## 11. Duplicate entity: nguyên nhân và dấu hiệu

Duplicate thường xuất hiện khi nhiều location/provider phát cùng entity identity. Ví dụ:

- Developer đăng ký repository trực tiếp qua Catalog Import.
- Platform team đồng thời khai báo URL đó trong static locations.
- GitHub discovery provider cũng quét repository và phát hiện catalog-info.yaml.
- Một repository catalog copy descriptor của repository ứng dụng.
- Fork hoặc archived repository vẫn chứa descriptor cùng name/namespace.

### Ví dụ

Repository ứng dụng:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: order-service
  namespace: default
spec:
  type: service
  lifecycle: production
  owner: group:default/team-commerce
~~~

Repository catalog khác lại khai báo một Component cùng identity nhưng owner và metadata khác. Hai nguồn có thể tạo conflict hoặc kết quả không xác định theo cách cấu hình/provider/version của Catalog.

### Dấu hiệu cần kiểm tra

- Entity status báo conflict hoặc processing issue.
- Entity metadata có managed-by location/origin annotations khác nhau.
- Cùng entity reference xuất hiện trong nhiều nguồn đăng ký.
- Entity liên tục đổi metadata sau refresh.
- Owner/description/repository link không nhất quán.
- Xóa một location nhưng entity vẫn được nguồn khác phát lại.

Các annotation managed-by có thể do Catalog tự quản lý. Dùng chúng làm manh mối truy vết nguồn; không chỉnh tay hoặc copy vào descriptor như cách ép Catalog chọn một nguồn.

## 12. Quy trình giải quyết duplicate an toàn

1. Xác định entity identity chính xác: kind, namespace, name.
2. Liệt kê tất cả location/provider có thể phát identity đó.
3. So sánh nội dung descriptor, owner, source repository và lifecycle.
4. Xác định nguồn sự thật được tổ chức công nhận.
5. Chọn một đường quản lý entity nhất quán.
6. Loại bỏ đăng ký trùng hoặc điều chỉnh provider scope bằng thay đổi được review.
7. Nếu thực sự là hai thành phần độc lập, xác định identity riêng có ý nghĩa và cập nhật references.
8. Refresh/reconcile.
9. Xác minh entity, owner, relations và source annotations.
10. Theo dõi thêm một chu kỳ refresh để bảo đảm duplicate không quay lại.

### Chọn nguồn sự thật

Nguồn authoritative có thể là:

- Repository của service chứa catalog-info.yaml.
- Repository catalog do platform team quản lý.
- Directory/provider đồng bộ Group và User.
- Discovery provider có quy tắc ownership rõ.

Không có quy tắc bắt buộc mọi tổ chức phải dùng một loại source. Điều quan trọng là mỗi entity có owner nguồn rõ ràng và không bị nhiều cơ chế cùng quản lý.

### Khi nào đổi entity name hoặc namespace?

Chỉ đổi khi mô hình tổ chức hoặc ranh giới phần mềm thực sự thay đổi, không phải để né duplicate. Trước khi đổi:

- Liệt kê entity references đang trỏ tới identity cũ.
- Cập nhật Component, API, Resource và System liên quan.
- Kiểm tra link từ TechDocs, template và plugin.
- Xác định redirect/migration hoặc thời gian duy trì entity cũ nếu cần.
- Thông báo owner và người dùng portal.

## 13. Static location, Catalog Import và discovery provider

Ba cách đưa metadata vào Catalog có lifecycle khác nhau.

### Static catalog location

Location được khai báo trong cấu hình backend. Ưu điểm là platform team kiểm soát nguồn; nhược điểm là thay đổi cấu hình có thể cần deploy backend và dễ bị trùng nếu đồng thời bật discovery.

Kiểm tra:

- Location target.
- URL type/reader support.
- Backend credential.
- Config environment thực tế.
- Có cùng target ở nhiều config file/overlay không.
- Thời điểm backend load config.

### Catalog Import

Developer đăng ký descriptor qua giao diện. Cần kiểm tra:

- User có quyền register location không.
- Target URL có nằm trong allowed hosts/policy không.
- URL trỏ đúng file descriptor.
- Location được lưu và gắn với entity nào.
- Có location cũ hoặc đăng ký lặp không.

Catalog Import không nên trở thành cơ chế bỏ qua review ownership hoặc security policy.

### Discovery provider

Provider quét repository theo organization/project, branch và path đã cấu hình. Kiểm tra:

- Organization/project scope.
- Repository allowlist/denylist.
- Branch mặc định.
- File pattern và path.
- Repository visibility và permission.
- Polling/webhook status.
- Pagination/rate limit.
- Provider reconciliation và cách xử lý repository bị archive.

Nếu một repository bị phát hiện bởi cả discovery và import thủ công, cần thống nhất một đường quản lý.

## 14. Entity Provider và nguồn dữ liệu bên ngoài

Một số Catalog entity được phát từ provider thay vì location thủ công, ví dụ:

- GitHub/GitLab repository discovery.
- LDAP hoặc identity directory.
- Kubernetes inventory.
- Cloud resource inventory.
- Hệ thống service registry.

Khi entity không xuất hiện:

1. Xác nhận provider đã được đăng ký trong backend.
2. Kiểm tra provider có chạy/được schedule không.
3. Kiểm tra credential và scope.
4. Kiểm tra filter, pagination và API quota.
5. Xem provider logs và số entity đã emit.
6. Kiểm tra provider có phát entity đúng kind/namespace/name không.
7. Kiểm tra reconciliation có xóa entity không còn trong nguồn theo policy.

Không sửa descriptor tĩnh nếu entity thực tế do provider quản lý. Cần sửa nguồn dữ liệu hoặc provider config.

## 15. Entity stale và orphan

Entity stale là metadata không còn phản ánh nguồn hiện tại. Entity orphan thường là entity không còn được quản lý bởi location/provider hoặc không còn được tham chiếu theo cơ chế Catalog của phiên bản đang chạy.

Triệu chứng:

- Repository đã archive nhưng Component vẫn còn.
- Owner đã đổi nhưng Catalog hiển thị owner cũ.
- API definition không cập nhật sau release.
- Resource đã retire nhưng vẫn xuất hiện trong dependency graph.
- Location bị xóa nhưng entity chưa biến mất.

### Kiểm tra lifecycle

- Entity đến từ static location hay provider?
- Nguồn còn tồn tại và có quyền đọc không?
- Provider có reconciliation/removal semantics nào?
- Có entity khác còn tham chiếu tới nó không?
- Có policy giữ entity retired để tra cứu không?
- Có cache hoặc refresh delay không?

Không xóa entity chỉ vì repository bị archive. Có thể cần đánh dấu lifecycle phù hợp, chuyển ownership hoặc giữ metadata lịch sử theo policy.

### Xử lý stale entity

1. So sánh Catalog metadata với nguồn authoritative.
2. Xác định entity còn được sử dụng hay không.
3. Cập nhật descriptor hoặc provider source.
4. Nếu retire, cập nhật lifecycle/ownership và quan hệ phụ thuộc.
5. Thực hiện removal theo quy trình được phép.
6. Kiểm tra entity references còn trỏ tới identity đã xóa không.

## 16. Catalog API hỗ trợ điều tra

Catalog REST API hữu ích để xác nhận entity theo identity, thay vì chỉ dựa vào kết quả tìm kiếm UI.

Ví dụ lấy Component:

~~~bash
curl -sS \
  http://localhost:7007/api/catalog/entities/by-name/component/default/order-service
~~~

Tìm entity theo kind:

~~~bash
curl -sS \
  'http://localhost:7007/api/catalog/entities?filter=kind=component'
~~~

Tìm Group owner:

~~~bash
curl -sS \
  http://localhost:7007/api/catalog/entities/by-name/group/default/team-commerce
~~~

Các endpoint trên minh họa instance local. API query/filter và authentication có thể thay đổi theo phiên bản/cấu hình Backstage. Tham chiếu API documentation của đúng bản đang chạy khi dùng trong automation.

### Kiểm tra entity response

Quan sát:

- kind.
- metadata.name và namespace.
- metadata.annotations.
- spec.owner/system/providesApis/dependsOn.
- relations được Catalog suy ra.
- status/processing information nếu API trả về.
- source/managed-by metadata.

Nếu API trả 404, xác minh lại identity và nguồn ingestion. Nếu API trả entity nhưng UI không hiển thị, kiểm tra filter, permission, entity kind hoặc frontend query.

### Dùng query có kiểm soát

Không export toàn bộ Catalog nếu chỉ cần điều tra một entity. Dùng filter theo kind, namespace hoặc metadata phù hợp; hạn chế dữ liệu nhạy cảm và tuân thủ quyền truy cập.

## 17. Backend logs và correlation

Khi điều tra lỗi processing, backend logs thường cung cấp thông tin mà UI không hiển thị đầy đủ.

Tìm theo:

- Thời điểm import/refresh.
- Location URL.
- Entity reference.
- Provider name.
- Processor name.
- Error class/message.
- Request/correlation ID.

### Ví dụ log giả định

~~~text
catalog processing failed
location=https://git.example.com/commerce/order-service/blob/main/catalog-info.yaml
entity=component:default/order-service
stage=parse
error=YAML mapping values are not allowed in this context
~~~

Log này hướng tới lỗi YAML parser. Nếu stage là read, kiểm tra URL/credential/network. Nếu stage là processor, xác định plugin processor và input metadata. Không chỉ tìm chuỗi order-service vì có thể có nhiều entity cùng tên ở namespace khác.

### Bảo vệ log

- Không log access token, private key hoặc credential.
- Redact header Authorization và query secret.
- Hạn chế quyền đọc log backend.
- Giữ timestamp/timezone và correlation ID.
- Tuân thủ retention của tổ chức.

## 18. Security khi ingest metadata

Catalog ingestion là một trust boundary: backend đọc nội dung từ repository hoặc URL và có thể hiển thị metadata cho nhiều người dùng portal.

Rủi ro:

- URL độc hại hoặc không được phép khiến backend truy cập mạng nội bộ.
- Repository không đáng tin khai báo owner hoặc annotation gây hiểu nhầm.
- Metadata vô tình chứa secret hoặc PII.
- Discovery provider quét quá rộng.
- Import permission cho phép user đăng ký nguồn tùy ý.
- Backend credential có quyền rộng hơn cần thiết.

### Kiểm soát đề xuất

- Giới hạn allowed locations/hosts theo policy.
- Dùng backend integration credential có least privilege.
- Kiểm soát repository discovery scope.
- Yêu cầu review descriptor và owner changes.
- Không đưa secret vào catalog-info.yaml.
- Audit thao tác register/refresh và thay đổi provider config.
- Tách quyền đăng ký location khỏi quyền quản trị backend.
- Theo dõi URL reader/egress để giảm SSRF risk.
- Cập nhật Backstage và plugin theo quy trình patching.

Không tin một owner reference chỉ vì metadata tự khai báo. Với workflow cấp quyền, xác minh owner/identity qua nguồn authoritative và permission policy riêng.

## 19. Sửa lỗi theo nguồn sự thật

Trước khi sửa, xác định nơi dữ liệu được quản lý.

| Nguồn | Sửa ở đâu | Tránh làm |
| --- | --- | --- |
| Repository descriptor | Pull request trong repo sở hữu | Chỉnh entity trực tiếp trong database Catalog |
| Static locations | Config repository/deployment config | Thêm location thứ hai để ép refresh |
| Discovery provider | Provider scope, credentials, filters | Tạo descriptor duplicate |
| Identity directory | Directory/source of truth | Tạo Group/User giả trong repo ứng dụng |
| API contract repository | Source contract và review | Chỉ sửa bản hiển thị trong Catalog |
| Kubernetes/cloud provider | Runtime source/provider config | Sửa entity sinh tự động bằng tay |

Nếu entity được provider quản lý, manual edit có thể bị lần sync sau ghi đè. Ghi lại source, owner và remediation PR.

## 20. Quy trình khắc phục entity không xuất hiện

1. Xác nhận entity reference mong muốn.
2. Xác định đường ingestion: location, import hay provider.
3. Kiểm tra source URL, branch/path và quyền đọc từ backend.
4. Xác minh descriptor tồn tại và YAML parse được.
5. Kiểm tra schema của kind.
6. Kiểm tra backend logs và processing stage.
7. Khắc phục source hoặc provider config.
8. Refresh/reconcile theo cơ chế của hệ thống.
9. Query entity qua Catalog API.
10. Xác minh UI, owner và relations.
11. Ghi lại root cause và preventive action.

## 21. Quy trình khắc phục duplicate entity

1. Chuẩn hóa kind, namespace và name để xác định identity.
2. Tìm location/provider đang phát identity đó.
3. So sánh descriptor và managed-by metadata.
4. Xác định owner/source authoritative.
5. Thống nhất một đường quản lý.
6. Sửa source/config qua pull request hoặc change được review.
7. Refresh/reconcile.
8. Kiểm tra conflict status và relation graph.
9. Chờ thêm một chu kỳ provider refresh.
10. Xác minh duplicate không xuất hiện lại.

Nếu hai thành phần thực sự độc lập, tạo identity khác có ý nghĩa và cập nhật tất cả references. Không đổi name chỉ để che duplicate.

## 22. Tình huống thực hành A — Entity không xuất hiện sau Catalog Import

**Bối cảnh:** Developer đăng ký repository order-service. UI báo location đã được tạo nhưng không tìm thấy Component.

### Điều tra

1. Ghi lại location URL và thời điểm import.
2. Xác minh branch là main và file nằm ở root repository.
3. Kiểm tra backend integration có quyền đọc repository private.
4. Kiểm tra Catalog location/processing status.
5. Đọc backend log để phân biệt 401/403, 404, parse hoặc validation.
6. Xác minh entity kind/name/namespace.
7. Sửa source descriptor hoặc quyền đọc đúng nguyên nhân.
8. Refresh và query entity bằng Catalog API.

### Kết quả mong đợi

- Location được đọc thành công.
- Component xuất hiện với identity đúng.
- Owner reference resolve.
- Processing không còn lỗi.
- Repository link trỏ đúng source.

## 23. Tình huống thực hành B — Owner Unknown và dependency thiếu

**Bối cảnh:** order-service xuất hiện nhưng Owner hiển thị Unknown, API và database không xuất hiện trong relation graph.

### Điều tra

1. Đọc spec.owner, spec.system, providesApis và dependsOn.
2. Kiểm tra entity reference có đúng kind/namespace/name không.
3. Tìm Group, System, API và Resource tương ứng qua Catalog API.
4. Kiểm tra Group có được identity provider đồng bộ không.
5. Kiểm tra API/Resource descriptor đã được đăng ký chưa.
6. Đối chiếu processing status và relation graph.
7. Sửa reference hoặc đăng ký entity đích từ nguồn có thẩm quyền.
8. Refresh và xác minh relation.

### Kết quả mong đợi

- Owner là Group hợp lệ.
- Component thuộc đúng System.
- providesApi trỏ tới API entity thực tế.
- dependsOn trỏ tới Resource tồn tại.
- Không có reference giả để làm đẹp trang Catalog.

## 24. Tình huống thực hành C — Hai repository cùng khai báo order-service

**Bối cảnh:** order-service được đăng ký qua Catalog Import. Sau đó GitHub discovery provider phát hiện cùng repository; platform-catalog cũng có bản copy descriptor với cùng identity nhưng owner khác.

### Điều tra

1. Chuẩn hóa identity component:default/order-service.
2. Liệt kê import location, static location và discovery provider.
3. Xem managed-by source annotations và backend logs.
4. So sánh owner, repository URL, lifecycle và dependencies.
5. Hỏi platform/service owner để xác định nguồn authoritative.
6. Chọn repository ứng dụng hoặc catalog repo làm nguồn duy nhất.
7. Gỡ đường đăng ký trùng hoặc thu hẹp provider scope qua change được review.
8. Refresh/reconcile.
9. Xác minh entity có metadata đúng và conflict đã hết.
10. Chờ một chu kỳ discovery để chắc duplicate không quay lại.

### Kết quả mong đợi

- Một entity identity có nguồn quản lý rõ ràng.
- Owner và repository link nhất quán.
- Không còn conflict do nhiều nguồn phát cùng identity.
- Các relation hiện hữu vẫn resolve.

## 25. Tình huống thực hành D — Entity cũ còn sau khi repository archive

**Bối cảnh:** repository legacy đã archive nhưng Component vẫn xuất hiện và developer nghĩ Catalog bị stale.

### Điều tra

1. Xác định entity do static location, manual import hay provider quản lý.
2. Kiểm tra source còn được cấu hình hoặc provider còn phát entity không.
3. Xác định entity có cần giữ để tra cứu hay phải retire.
4. Kiểm tra service thay thế và dependency references.
5. Trao đổi với owner về lifecycle/retirement.
6. Cập nhật source metadata hoặc provider reconciliation theo policy.
7. Xác minh entity không bị xóa ngoài ý muốn và relation được cập nhật.

Không xóa entity chỉ vì repository archived. Portal có thể cần giữ thông tin service đã retired để hỗ trợ incident, audit hoặc migration.

## 26. Dashboard và chỉ số sức khỏe Catalog

Để phát hiện sớm lỗi ingestion, platform team nên quan sát:

- Số location/provider đang hoạt động.
- Số entity được emit/ingest theo provider.
- Processing error count và loại lỗi.
- Thời gian từ source change tới Catalog refresh.
- Repository fetch failure và API rate limit.
- Entity conflict/duplicate count.
- Orphan/stale entity count theo policy.
- Provider reconciliation duration.
- Catalog API latency/error.
- Số location import bị từ chối theo permission/policy.

### Alert có thể hành động

| Alert | Ý nghĩa | Hành động |
| --- | --- | --- |
| Provider không emit entity mới | Discovery/sync có thể bị kẹt | Kiểm tra provider schedule, credential, quota |
| Processing error tăng | Source/schema/plugin regression | Xem top error và entity/location |
| Repository fetch 401/403 tăng | Credential hoặc permission đổi | Kiểm tra integration và least privilege |
| Duplicate/conflict tăng | Nhiều nguồn cùng phát entity | Kiểm tra location/provider overlap |
| Refresh delay tăng | Catalog metadata có thể stale | Kiểm tra backend load và provider queue |
| Catalog API error tăng | UI/automation không đọc được catalog | Kiểm tra backend/storage và dependency |

Không đặt alert chỉ theo tổng error count nếu không có entity/provider context. Cần dashboard drill-down để owner biết phải xử lý ở đâu.

## 27. Runbook điều tra Catalog

### Triage

1. Ghi entity reference hoặc location URL.
2. Xác định triệu chứng: missing, processing error, relation missing, duplicate hay stale.
3. Ghi timestamp, actor và lần refresh gần nhất.
4. Thu thập Catalog UI state, API response và backend logs.
5. Không xóa location/entity trước khi lưu bằng chứng.

### Phân loại

1. Xác định đường ingestion.
2. Kiểm tra source access.
3. Kiểm tra YAML/parser/schema.
4. Kiểm tra entity reference/processor.
5. Kiểm tra duplicate source và provider scope.
6. Kiểm tra refresh/orphan lifecycle.

### Khắc phục

1. Chọn nguồn sự thật.
2. Tạo thay đổi nhỏ trong đúng source/config.
3. Review owner, permission và security impact.
4. Refresh/reconcile.
5. Query Catalog API và xác minh UI.
6. Kiểm tra relation và source annotations.
7. Chờ chu kỳ refresh tiếp theo để xác nhận lỗi không quay lại.

### Đóng sự cố

1. Ghi root cause và contributing factors.
2. Ghi source PR/config change.
3. Lưu trước/sau processing status.
4. Ghi entity reference và owner xác nhận.
5. Bổ sung CI validation, provider filter hoặc alert còn thiếu.
6. Cập nhật runbook nếu có bước mới.

## 28. Bảng kiểm nghiệm thu sau khắc phục

| Hạng mục | Điều kiện đạt |
| --- | --- |
| Identity | Kind, namespace và name đúng |
| Source | Một nguồn authoritative được xác định |
| Access | Backend đọc được repository/URL bằng identity phù hợp |
| Descriptor | YAML parse và schema validation thành công |
| Processing | Không còn processing error liên quan |
| Owner | Reference tới Group/User tồn tại |
| Relations | System/API/Resource references resolve |
| Duplicate | Không còn nguồn khác phát cùng identity ngoài thiết kế |
| Refresh | Metadata cập nhật sau refresh/reconcile |
| UI/API | Entity được tìm thấy và response đúng |
| Security | Không có secret/PII không cần thiết trong metadata/log |
| Lifecycle | Orphan/stale entity được xử lý theo policy |

## 29. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Đăng ký lại location ngay khi entity chưa xuất hiện | Tạo thêm source và có thể duplicate | Điều tra location/processing hiện tại trước |
| Chỉ kiểm tra repository trong browser | Bỏ sót backend thiếu credential/network | Kiểm tra từ Backstage backend |
| Xem YAML parse được là entity hợp lệ | Schema validation vẫn có thể fail | Kiểm tra schema theo kind |
| Sửa entity trực tiếp trong Catalog storage | Lần refresh ghi đè và mất source of truth | Sửa repository/provider nguồn |
| Tạo Group giả để owner hết Unknown | Ownership sai và khó audit | Đồng bộ Group từ directory authoritative |
| Đổi entity name để né conflict | Hỏng references và link | Tìm và loại bỏ source duplicate |
| Xóa entity stale ngay | Mất lịch sử và làm gãy dependency | Xác định retirement policy và owner |
| Bỏ qua managed-by metadata | Không tìm ra nguồn phát entity | Dùng source annotations/logs để truy vết |
| Cho phép import URL tùy ý | Tăng SSRF và metadata injection risk | Allowed locations và permission policy |
| Log token để debug 401 | Lộ credential | Redact và kiểm tra integration an toàn |

## 30. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Vẽ và giải thích luồng Catalog ingestion.
2. Phân loại entity missing, processing error, relation missing, duplicate và stale/orphan.
3. Xác định entity identity theo kind/namespace/name.
4. Điều tra repository access, branch/path, YAML và schema.
5. Dùng Catalog UI/API và backend logs để tìm nguyên nhân.
6. Phân biệt lỗi location với lỗi Entity Provider.
7. Xác định nhiều nguồn phát cùng entity reference.
8. Chọn nguồn sự thật và loại bỏ duplicate an toàn.
9. Khôi phục owner, API, System và Resource relations.
10. Xử lý entity stale/orphan theo lifecycle policy.
11. Áp dụng access control, allowed locations và secret redaction.
12. Viết runbook và kiểm tra Catalog sau khi refresh/reconcile.

Khi entity không xuất hiện hoặc bị lỗi, hãy xác định chính xác giai đoạn ingestion đang thất bại trước khi sửa. Một nguồn metadata có thể đọc được nhưng sai schema; một entity có thể tồn tại nhưng relation chưa resolve; và một entity đúng vẫn có thể bị nhiều provider cùng phát. Truy vết bằng entity identity, source location, provider logs và processing status giúp sửa đúng nguồn sự thật, giữ Catalog nhất quán và tránh tạo thêm duplicate trong developer portal.
