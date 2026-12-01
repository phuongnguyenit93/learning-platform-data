# Tìm kiếm và lọc entity theo kind, type, owner hoặc lifecycle

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Tìm một entity trong Software Catalog bằng tên và tổ hợp bộ lọc.
2. Phân biệt **kind** (loại thực thể), **type** (phân loại của thực thể), **owner** (chủ sở hữu) và **lifecycle** (giai đoạn vòng đời).
3. Hiểu các bộ lọc mặc định của Catalog UI và lý do một entity có thể chưa xuất hiện trong danh sách.
4. Dùng entity reference đầy đủ để lọc theo User, Group, namespace và quan hệ sở hữu.
5. Chuyển thao tác lọc trên UI thành truy vấn Catalog API để dùng trong script, báo cáo hoặc plugin.
6. Tùy chỉnh bộ lọc Catalog phù hợp với nhu cầu khám phá service của tổ chức.

> **Ngữ cảnh DEVOPS_BACKSTAGE:** Portal kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; đồng thời tích hợp công cụ DevOps, quản lý danh tính và triển khai an toàn. Khi Catalog có nhiều Component, API, System, Group và Resource, tìm kiếm và lọc đúng giúp developer nhanh chóng xác định service, team chịu trách nhiệm, mức độ trưởng thành và tài nguyên cần hỗ trợ.

## 1. Catalog UI giúp tìm gì?

Software Catalog là danh mục các entity mô tả hệ sinh thái phần mềm của tổ chức. Một entity có thể đại diện cho:

- **Component:** service, website, library hoặc một phần mềm có thể theo dõi.
- **API:** giao diện mà Component cung cấp hoặc sử dụng.
- **System:** nhóm Component và Resource cùng phối hợp để thực hiện một chức năng.
- **Domain:** nhóm System thuộc cùng miền nghiệp vụ hoặc kỹ thuật.
- **Resource:** tài nguyên hạ tầng hoặc tài nguyên phụ trợ.
- **Group và User:** nhóm và người dùng trong tổ chức.
- **Location:** vị trí hoặc nguồn đăng ký entity.
- **Template:** Software Template dùng để tạo tài nguyên mới.

Danh sách kind cụ thể phụ thuộc mô hình entity và các plugin mà tổ chức cài đặt. Catalog cũng có thể mở rộng bằng custom kind.

Catalog index page thường có vùng bộ lọc ở cạnh danh sách và bảng kết quả ở vùng nội dung. Developer có thể kết hợp tìm theo tên với các tiêu chí kind, type, owner, lifecycle, namespace, tag và processing status. [Filtering the Catalog](https://backstage.io/docs/getting-started/filter-catalog/).

```mermaid
flowchart TD
    USER[Developer mở Catalog] --> NAME[Tìm theo tên]
    USER --> FILTER[Chọn các bộ lọc]
    FILTER --> KIND[kind]
    FILTER --> TYPE[type]
    FILTER --> OWNER[owner]
    FILTER --> LIFE[lifecycle]
    FILTER --> EXTRA[namespace / tag / processing status]
    NAME --> QUERY[Catalog query]
    KIND --> QUERY
    TYPE --> QUERY
    OWNER --> QUERY
    LIFE --> QUERY
    EXTRA --> QUERY
    QUERY --> RESULT[Danh sách entity phù hợp]
    RESULT --> DETAIL[Entity detail page]
    DETAIL --> REL[Relations / Links / TechDocs / plugin actions]
```

Mỗi bộ lọc trả lời một câu hỏi khác nhau. Nếu dùng nhầm trường hoặc hiểu sai ý nghĩa của bộ lọc, kết quả có thể thiếu entity hoặc đưa ra danh sách không đúng mục đích.

## 2. Hiểu bốn bộ lọc chính

### 2.1. Kind: entity thuộc lớp nào?

**kind** xác định loại thực thể mà Catalog đang mô tả. Đây là lớp entity ở cấp cao nhất, được khai báo trong descriptor:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
spec:
  type: service
```

Trong ví dụ này:

- **kind: Component** cho biết đây là một Component.
- **spec.type: service** cho biết Component này thuộc loại service.

Một số kind phổ biến trong Catalog:

| Kind | Ý nghĩa | Ví dụ sử dụng |
| --- | --- | --- |
| Component | Phần mềm có thể triển khai hoặc sử dụng | payment-api, customer-portal |
| API | Hợp đồng API | payments-http-api |
| System | Nhóm Component/Resource cùng phục vụ một chức năng | checkout |
| Domain | Nhóm System theo miền nghiệp vụ | commerce |
| Resource | Tài nguyên hạ tầng hoặc phụ trợ | payments-database |
| Group | Nhóm tổ chức | platform-engineering |
| User | Người dùng | jane.doe |
| Location | Nguồn đăng ký entity | payments-catalog |
| Template | Mẫu tạo tài nguyên | create-node-service |

Khi chọn **Kind = Component**, Catalog chỉ hiển thị các Component. Nếu đang tìm một API contract hoặc một Group, hãy đổi kind tương ứng trước khi điều chỉnh các bộ lọc còn lại.

### 2.2. Type: entity thuộc phân loại nào?

**type** là phân loại cụ thể hơn, thường được khai báo ở **spec.type**. Các giá trị type phụ thuộc kind và quy ước của tổ chức.

Ví dụ với Component:

| Type | Ý nghĩa thường gặp | Ví dụ |
| --- | --- | --- |
| service | Backend service, thường cung cấp API | payment-api |
| website | Website hoặc frontend application | customer-portal |
| library | Thư viện phần mềm | payment-sdk |

Tổ chức có thể định nghĩa thêm type phù hợp với kiến trúc của mình, chẳng hạn worker, cli, mobile-app hoặc data-pipeline. Các giá trị này là quy ước metadata của tổ chức; hãy kiểm tra descriptor và schema thực tế để biết type nào được sử dụng.

Danh sách Type trong UI phụ thuộc kind đang chọn và các type đã được đăng ký cho kind đó. Vì vậy:

- Chọn **Kind = Component** có thể hiển thị các type service, website, library.
- Chuyển sang **Kind = API** có thể làm danh sách Type thay đổi.
- Nếu entity không khai báo **spec.type**, entity đó có thể không xuất hiện khi lọc một giá trị type cụ thể.

**Không nhầm kind với type:** Component là lớp entity; service là cách phân loại một Component.

### 2.3. Owner: ai chịu trách nhiệm cho entity?

**owner** xác định User hoặc Group chịu trách nhiệm cho entity. Trong descriptor, thông tin này thường được khai báo tại **spec.owner**:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
spec:
  type: service
  owner: group:default/platform-engineering
```

Ở đây, payment-api thuộc trách nhiệm của Group platform-engineering trong namespace default.

Owner có thể là User hoặc Group. Để lọc chính xác, cần có entity User/Group tương ứng trong Catalog và tham chiếu phải đúng. Entity reference đầy đủ có dạng:

```text
<kind>:<namespace>/<name>
```

Ví dụ:

- group:default/platform-engineering
- group:default/payments
- user:default/jane.doe

Trong Catalog UI, Owner picker cho phép chọn người hoặc nhóm sở hữu. Danh sách có thể bao gồm bộ lọc đặc biệt **Owned**, **All** và các owner cụ thể.

- **Owned:** hiển thị entity thuộc phạm vi ownership của người đang đăng nhập, dựa trên Backstage identity và ownership references.
- **All:** hiển thị entity thuộc mọi owner mà người dùng có thể xem.
- **Một Group/User cụ thể:** chỉ hiển thị entity do owner đã chọn chịu trách nhiệm.

**Owned không phải là giá trị được khai báo trong spec.owner.** Đây là lựa chọn tiện ích của giao diện dựa trên identity của người dùng hiện tại. Nếu membership của người dùng chưa được đồng bộ hoặc resolver không phát hành đúng ownership references, danh sách Owned có thể không phản ánh nhóm mà người dùng kỳ vọng.

### 2.4. Lifecycle: entity đang ở giai đoạn nào?

**lifecycle** mô tả giai đoạn tồn tại hoặc mức độ trưởng thành của entity. Với Component, các giá trị thường gặp là:

| Lifecycle | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| experimental | Đang thử nghiệm, còn thay đổi hoặc chưa có cam kết vận hành đầy đủ | Tìm service thử nghiệm cần đánh giá |
| production | Đã được đưa vào vận hành, có owner và được duy trì | Tìm service đang phục vụ người dùng |
| deprecated | Đang được loại bỏ hoặc không khuyến khích sử dụng mới | Lập kế hoạch migration và thay thế |

Ví dụ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
```

Lifecycle là metadata do tổ chức quản lý. Nó không tự động được suy ra từ trạng thái deployment, trạng thái CI/CD hoặc độ sẵn sàng của service.

**Lifecycle khác Processing Status:**

- **lifecycle** mô tả vòng đời sản phẩm/phần mềm.
- **processing status** cho biết Catalog có xử lý entity bình thường hay entity đang orphaned/in error.

Một Component production vẫn có thể có processing error. Ngược lại, entity experimental vẫn có thể được Catalog xử lý hoàn toàn bình thường.

## 3. Bắt đầu tìm kiếm trong Catalog UI

### 3.1. Hiểu bộ lọc mặc định

Trong ứng dụng Backstage độc lập, Catalog thường bắt đầu với các lựa chọn mặc định sau:

| Bộ lọc | Giá trị ban đầu thường gặp | Tác động |
| --- | --- | --- |
| Kind | Component | Chỉ hiển thị Component |
| Type | All | Không giới hạn type |
| Owner | Owned | Chỉ hiển thị entity thuộc phạm vi người dùng |
| Lifecycle | Các giá trị lifecycle có trong Catalog | Cho phép chọn giai đoạn |
| Processing Status | normal | Ẩn entity đang orphaned hoặc có error |
| Namespace | Giá trị phụ thuộc namespace được chọn trong UI | Giới hạn theo namespace |

Các giá trị mặc định này có thể được tùy chỉnh. Nếu bạn mở Catalog và không thấy một service, hãy kiểm tra **Owner = Owned** và **Processing Status = normal** trước khi kết luận entity chưa được đăng ký. [Viewing the Catalog](https://backstage.io/docs/next/getting-started/viewing-catalog/).

### 3.2. Tìm theo tên

Ô **Filter** cho phép nhập một đoạn ký tự liên tiếp trong tên entity. Khi nhập, danh sách sẽ loại các entity có tên không chứa đoạn ký tự đó.

Ví dụ:

- Nhập payment để tìm các entity có tên chứa payment.
- Nhập api để thu hẹp danh sách các entity có tên chứa api.
- Xóa nội dung Filter để bỏ điều kiện tìm theo tên.

Tìm theo tên hữu ích khi đã biết một phần tên Component hoặc API. Nếu muốn tìm theo description, annotation hoặc các trường metadata khác, hãy dùng Catalog API với full-text filter và chỉ định rõ các trường cần tìm.

### 3.3. Kết hợp các bộ lọc

Một quy trình tìm kiếm điển hình:

1. Chọn **Kind = Component**.
2. Chọn **Type = service**.
3. Chọn **Owner = group:default/payments**.
4. Chọn **Lifecycle = production**.
5. Nhập payment vào ô Filter nếu muốn giới hạn theo tên.
6. Xem kết quả, mở entity phù hợp và kiểm tra thông tin chi tiết.

Khi kết hợp nhiều tiêu chí, mục đích là thu hẹp tập entity theo tất cả điều kiện đang chọn. Nếu không có kết quả, lần lượt bỏ từng điều kiện để xác định bộ lọc nào đang loại entity cần tìm.

## 4. Ví dụ thực tế trong DEVOPS_BACKSTAGE

Giả sử Catalog của tổ chức có các entity:

| Entity | Kind | Type | Owner | Lifecycle |
| --- | --- | --- | --- | --- |
| payment-api | Component | service | payments | production |
| payment-worker | Component | worker | payments | production |
| customer-portal | Component | website | customer-experience | production |
| payment-sdk | Component | library | platform-engineering | experimental |
| legacy-payment-api | Component | service | payments | deprecated |
| payments-http-api | API | openapi | payments | — |

### 4.1. Tìm backend service đang chạy production

Mục tiêu: tìm service do nhóm payments sở hữu và đang ở lifecycle production.

Chọn:

- Kind: Component
- Type: service
- Owner: group:default/payments
- Lifecycle: production

Kết quả mong đợi: payment-api.

payment-worker bị loại vì type là worker; legacy-payment-api bị loại vì lifecycle là deprecated; payments-http-api bị loại vì kind là API.

### 4.2. Tìm các entity cần migration

Mục tiêu: xác định service đã bị deprecated để lập kế hoạch thay thế.

Chọn:

- Kind: Component
- Type: service
- Lifecycle: deprecated

Sau đó có thể chọn một Owner cụ thể để giới hạn phạm vi migration theo nhóm phụ trách.

### 4.3. Tìm tài sản của một nhóm

Mục tiêu: kiểm kê tất cả entity mà platform-engineering chịu trách nhiệm.

Chọn:

- Owner: group:default/platform-engineering
- Kind: All hoặc lần lượt chọn từng kind cần kiểm tra.
- Lifecycle: không giới hạn nếu muốn kiểm kê toàn bộ vòng đời.

Sau khi mở từng Component, kiểm tra các relation tới System, API, Resource và các service phụ thuộc. Danh sách Owner chỉ giúp xác định trách nhiệm; nó không cho biết toàn bộ topology của hệ thống.

### 4.4. Tìm theo tên nhưng không nhớ loại entity

Nếu chỉ nhớ từ khóa payment mà không biết đó là Component hay API:

1. Chọn Owner = All.
2. Bỏ giới hạn Kind hoặc thử lần lượt các kind có liên quan.
3. Tìm payment trong Filter.
4. Quan sát cột Kind và Type để xác định entity cần mở.

Cách này hữu ích khi tên service, API contract và tài liệu có chung một tiền tố.

## 5. Đọc kết quả và xác nhận entity

Sau khi lọc, hãy đọc các cột của Catalog table trước khi mở chi tiết.

Với Component, các cột thường gặp gồm:

| Cột | Ý nghĩa |
| --- | --- |
| Name | Tên Component |
| System | System mà Component thuộc về |
| Owner | User hoặc Group chịu trách nhiệm |
| Type | Phân loại Component |
| Lifecycle | Giai đoạn vòng đời |
| Description | Mô tả ngắn |
| Tags | Từ khóa phục vụ khám phá |

Các cột có thể thay đổi theo kind, phiên bản frontend và cấu hình của tổ chức. [Viewing the Catalog](https://backstage.io/docs/next/getting-started/viewing-catalog/).

Khi mở một entity, hãy kiểm tra:

- **About:** description, owner, tags, lifecycle, domain và metadata.
- **Relations:** entity liên quan như owner, System, API, Resource hoặc dependency.
- **Links:** liên kết tới repository, dashboard, runbook hoặc tài liệu.
- **TechDocs:** tài liệu kỹ thuật nếu Component được cấu hình và tài liệu đã được build/publish.
- **Actions:** các hành động như xem descriptor, chỉnh sửa metadata hoặc thao tác do plugin cung cấp.

Nếu Owner trong bảng không như mong muốn, kiểm tra spec.owner trong descriptor và User/Group entity được tham chiếu. Nếu Lifecycle trống, entity có thể chưa khai báo spec.lifecycle; không nên suy ra lifecycle từ trạng thái triển khai.

## 6. Tìm kiếm bằng Catalog API

Catalog UI phù hợp cho thao tác khám phá hằng ngày. Với báo cáo, script, automation hoặc plugin, có thể dùng Catalog REST API để tái sử dụng cùng các điều kiện lọc.

### 6.1. Endpoint truy vấn entity

Endpoint hiện được khuyến nghị cho truy vấn entity là:

```text
GET /api/catalog/entities/by-query
```

Trong môi trường local, Catalog backend thường có base URL:

```text
http://localhost:7007/api/catalog
```

Trong production, base URL thường dựa trên backend.baseUrl của tổ chức cộng với /api/catalog. Một số endpoint yêu cầu Backstage Bearer token; hãy sử dụng token do Backstage identity API cấp, không dùng GitHub access token thay thế. [Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/).

### 6.2. Cú pháp filter

Mỗi filter set chứa các điều kiện phân tách bằng dấu phẩy:

- Các điều kiện trong cùng một filter set được kết hợp bằng **AND**.
- Nhiều tham số filter tạo thành nhiều filter set; chỉ cần một set khớp là entity được trả về (**OR** giữa các set).
- Mỗi điều kiện có dạng key=value hoặc chỉ key để kiểm tra trường tồn tại.
- Các phép so khớp filter không phân biệt chữ hoa/chữ thường.

Ví dụ: tìm tất cả Component có type service:

```text
/api/catalog/entities/by-query?filter=kind=component,spec.type=service
```

Tìm User và Group trong namespace default bằng hai filter set:

```text
/api/catalog/entities/by-query?filter=kind=user,metadata.namespace=default&filter=kind=group,metadata.namespace=default
```

Ví dụ thứ hai có nghĩa là (kind=user AND namespace=default) OR (kind=group AND namespace=default).

### 6.3. Lọc theo Owner và Lifecycle

Owner thường được biểu diễn trong entity relation ownedBy. Để tìm Component do Group payments sở hữu và đang ở production:

```text
/api/catalog/entities/by-query?filter=kind=component,spec.type=service,relations.ownedBy=group:default/payments,spec.lifecycle=production
```

Các điều kiện cùng nằm trong một filter set nên phải đồng thời đúng.

Có thể tìm các entity theo relation tới User hoặc Group bằng entity reference đầy đủ. Không chỉ dùng tên rút gọn payments, vì có thể có nhiều entity cùng tên ở các namespace hoặc kind khác nhau.

### 6.4. Full-text search theo tên

API hỗ trợ tìm chuỗi con không phân biệt chữ hoa/chữ thường trong các trường entity. Hãy chỉ định rõ các trường cần tìm bằng fullTextFilterFields, tránh giả định mặc định tìm trên mọi trường.

Ví dụ tìm Component có tên chứa payment:

```text
/api/catalog/entities/by-query?filter=kind=component&fullTextFilterTerm=payment&fullTextFilterFields=metadata.name
```

Tìm theo tên hoặc tiêu đề:

```text
/api/catalog/entities/by-query?filter=kind=system&fullTextFilterTerm=platform&fullTextFilterFields=metadata.name,metadata.title
```

Kết hợp tìm kiếm văn bản với điều kiện owner:

```text
/api/catalog/entities/by-query?filter=kind=component,relations.ownedBy=group:default/platform-engineering&fullTextFilterTerm=api&fullTextFilterFields=metadata.name
```

### 6.5. Ví dụ gọi API từ terminal

Ví dụ Bash dùng biến môi trường để tránh ghi token trực tiếp trong lệnh:

```bash
curl --get "$BACKSTAGE_URL/api/catalog/entities/by-query" \
  --data-urlencode "filter=kind=component,spec.type=service,relations.ownedBy=group:default/payments,spec.lifecycle=production" \
  --data-urlencode "limit=100" \
  --data-urlencode "orderField=metadata.name,asc" \
  -H "Authorization: Bearer $BACKSTAGE_TOKEN"
```

Trong đó:

- BACKSTAGE_URL là base URL của portal/backend theo topology triển khai.
- BACKSTAGE_TOKEN là Backstage identity token được cấp hợp lệ.
- filter kết hợp kind, type, owner và lifecycle.
- limit giới hạn số entity trong một lần trả về.
- orderField sắp xếp theo tên tăng dần.

API trả về danh sách entity cùng thông tin phân trang. Nếu không truyền limit, endpoint hiện hành mặc định trả về tối đa 20 entity mỗi trang. Nếu có nhiều kết quả, cần xử lý nextCursor để lấy trang tiếp theo. Theo tài liệu API hiện hành, full-text filtering bằng fullTextFilterTerm/fullTextFilterFields không kết hợp với cursor pagination: khi gửi cursor, các tham số full-text filter sẽ bị bỏ qua. Nếu cần phân trang một tập kết quả tìm kiếm văn bản lớn, hãy kiểm tra khả năng truy vấn của phiên bản Backstage đang dùng và thiết kế luồng tìm kiếm phù hợp.

### 6.6. Khi nào nên dùng UI, khi nào dùng API?

| Nhu cầu | Cách phù hợp |
| --- | --- |
| Developer tìm nhanh một service | Catalog UI |
| Xem entity thuộc nhóm mình | Owner = Owned |
| Kiểm kê service production của một team | UI hoặc Catalog API |
| Tạo báo cáo định kỳ cho nhiều nhóm | Catalog API và script |
| Xây dashboard hoặc plugin riêng | Catalog API |
| Tìm entity theo nhiều field metadata | Catalog API full-text filter |
| Xử lý danh sách entity lớn | Catalog API có pagination |

## 7. Tùy chỉnh bộ lọc Catalog cho tổ chức

Bộ lọc mặc định phù hợp với nhiều portal, nhưng tổ chức có thể muốn mở Catalog ở một kind khác, hiển thị toàn bộ entity ngay từ đầu hoặc thêm bộ lọc theo metadata nội bộ.

### 7.1. Cấu hình bộ lọc mặc định trong frontend system mới

Trong frontend system mới, Catalog index page và các bộ lọc được cấu hình thông qua extensions trong app-config.yaml.

Ví dụ mở Catalog với Kind là domain và danh sách Owner mặc định là all:

```yaml
app:
  extensions:
    - catalog-filter:catalog/kind:
        config:
          initialFilter: domain
    - catalog-filter:catalog/list:
        config:
          initialFilter: all
```

Cấu hình này thay đổi trạng thái ban đầu của UI. Nó không thay đổi dữ liệu Catalog, không cấp thêm quyền truy cập và không làm entity mới tự xuất hiện.

### 7.2. Ẩn bộ lọc không cần thiết

Có thể tắt một số bộ lọc mặc định trong frontend system mới:

```yaml
app:
  extensions:
    - catalog-filter:catalog/lifecycle: false
    - catalog-filter:catalog/tag: false
    - catalog-filter:catalog/processing-status: false
```

Chỉ ẩn bộ lọc khi tổ chức có lý do UX rõ ràng. Ví dụ, bỏ Processing Status có thể khiến người vận hành khó phát hiện entity orphaned hoặc entity có lỗi. Bỏ Lifecycle có thể làm developer khó nhận biết service đã deprecated.

### 7.3. Tạo custom filter

Khi cần lọc theo metadata riêng, chẳng hạn spec.securityTier, có thể tạo custom filter bằng CatalogFilterBlueprint từ @backstage/plugin-catalog-react/alpha.

Ý tưởng triển khai:

1. Xác định field metadata có schema và quy ước rõ ràng.
2. Tạo picker để người dùng chọn giá trị.
3. Tạo Catalog filter extension bằng CatalogFilterBlueprint.
4. Đăng ký extension qua frontend module của plugin Catalog.
5. Kiểm thử bộ lọc với entity thiếu field, giá trị không hợp lệ và nhiều namespace.

CatalogFilterBlueprint thuộc API alpha; cần đối chiếu phiên bản Backstage đang dùng trước khi áp dụng. Tài liệu Catalog Customization hiện hành mô tả cách đăng ký custom filter và cấu hình extension. [Catalog Customization](https://backstage.io/docs/features/software-catalog/catalog-customization/).

### 7.4. Frontend system cũ và mới

Tài liệu customization hiện hành được viết cho **new frontend system**. Nếu ứng dụng vẫn dùng old frontend system, cách tùy chỉnh CatalogIndexPage, table columns và filter layout có thể khác.

Không sao chép nguyên ví dụ extension của frontend system mới vào app cũ. Hãy xác định frontend system của repository và dùng đúng tài liệu tương ứng. Nếu tự dựng lại toàn bộ Catalog page, cần theo dõi thay đổi của Catalog plugin để tránh bản tùy chỉnh bị lệch so với chức năng mặc định theo thời gian.

## 8. Chẩn đoán khi không tìm thấy entity

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Không thấy service dù biết tên | Kind không phải Component hoặc ô Filter còn từ khóa cũ | Chọn All hoặc đúng kind, xóa Filter |
| Chỉ thấy một phần service | Owner đang là Owned | Chuyển Owner sang All hoặc chọn Group cụ thể |
| Không thấy service production | Lifecycle bị giới hạn hoặc entity không khai báo lifecycle | Bỏ filter Lifecycle, kiểm tra spec.lifecycle |
| Type dropdown không có giá trị mong muốn | Kind đang chọn không phù hợp hoặc type chưa được dùng/đăng ký | Kiểm tra spec.type trong entity của kind đó |
| Entity có owner nhưng không xuất hiện khi chọn Group | spec.owner sai entity reference hoặc Group chưa có trong Catalog | Kiểm tra spec.owner, namespace và Group entity |
| Entity mới đăng ký nhưng chưa xuất hiện | Catalog chưa xử lý xong hoặc Location/provider lỗi | Kiểm tra entity status và backend processing errors |
| Không thấy entity orphaned/error | Processing Status đang ở normal | Chọn trạng thái orphaned hoặc in error |
| Kết quả khác giữa UI và API | UI còn bộ lọc mặc định hoặc API query khác điều kiện | So sánh Kind, Owner, Namespace, Lifecycle và filter sets |
| Tìm payment nhưng không thấy description có chữ đó | Ô Filter UI chủ yếu tìm theo tên | Dùng Catalog API full-text filter và chỉ định field |
| Chọn owner đúng nhưng kết quả rỗng | Membership/ownership relation chưa được đồng bộ hoặc owner chọn sai namespace | Kiểm tra User/Group entity và relation ownedBy |

Khi chẩn đoán, nên gỡ từng bộ lọc theo thứ tự: **Owner → Lifecycle → Type → Kind → Namespace → Processing Status → tên**. Khi danh sách xuất hiện trở lại, bạn đã xác định được điều kiện gây loại entity.

## 9. Bài thực hành: tìm và kiểm kê service thanh toán

**Bối cảnh:** DEVOPS_BACKSTAGE có Catalog gồm nhiều service, website, library, API và Group. Nhóm payments cần kiểm kê các backend service production, xác định service deprecated và rà soát các entity có processing error.

**Nhiệm vụ:**

1. Mở Catalog UI và ghi lại các giá trị bộ lọc ban đầu.
2. Chuyển Owner từ Owned sang All, xác nhận số lượng entity thay đổi.
3. Lọc Kind = Component, Type = service, Owner = group:default/payments, Lifecycle = production.
4. Tìm service có tên chứa payment.
5. Chuyển Lifecycle sang deprecated và lập danh sách service cần migration.
6. Chọn Processing Status để tìm entity orphaned hoặc in error; ghi lại owner và source của từng entity.
7. Mở một Component và kiểm tra About, Relations, Links và TechDocs.
8. Viết truy vấn Catalog API tương ứng với bộ lọc production service của nhóm payments.
9. Thêm điều kiện full-text search theo metadata.name và sắp xếp theo tên.
10. Giải thích vì sao Owned có thể không hiển thị toàn bộ entity của một team khi membership hoặc identity claims chưa được đồng bộ.
11. Đề xuất bộ lọc mặc định và custom filter hữu ích cho nhóm Platform Engineering.

Mẫu ghi chép:

```markdown
# Catalog search exercise

- Catalog URL: ...
- Initial Kind: ...
- Initial Owner: ...
- Initial Processing Status: ...

Search objective:
- Kind: Component
- Type: service
- Owner: group:default/payments
- Lifecycle: production
- Name contains: payment

Results:
| Entity | Owner | Type | Lifecycle | Processing status |
| --- | --- | --- | --- | --- |
| ... | ... | ... | ... | ... |

API query:
- Endpoint: ...
- Filter set: ...
- Full-text fields: ...
- Pagination: ...

Troubleshooting:
- Missing entities: ...
- Ownership mapping: ...
- Lifecycle metadata: ...
- Processing errors: ...

Recommended Catalog defaults:
- Kind: ...
- Owner: ...
- Custom filters: ...
```

### Tiêu chí tự đánh giá

- Giải thích đúng khác biệt giữa kind và type.
- Dùng đúng entity reference khi lọc theo owner.
- Phân biệt Owner = Owned với owner được khai báo trong spec.owner.
- Không nhầm lifecycle với processing status hoặc CI/CD health.
- Biết gỡ bộ lọc mặc định khi kết quả rỗng.
- Viết được API query với điều kiện AND/OR chính xác.
- Xác định được khi nào cần custom filter và khi nào chỉ cần dùng bộ lọc mặc định.

## 10. Kết nối với các năng lực DEVOPS_BACKSTAGE

Tìm kiếm và lọc Catalog là điểm bắt đầu để developer khám phá các năng lực khác:

- **Software Catalog:** tìm Component, API, System, Resource và quan hệ giữa chúng.
- **Metadata sở hữu:** xác định team chịu trách nhiệm và các service thuộc nhóm.
- **Software Templates:** tìm Template phù hợp để tạo service hoặc tài nguyên mới.
- **TechDocs:** mở tài liệu kỹ thuật từ entity đã tìm thấy.
- **Plugin DevOps:** đi từ Component tới pipeline, deployment, dashboard hoặc repository.
- **Vận hành nền tảng:** lọc entity production, deprecated, orphaned hoặc có processing error để lập kế hoạch bảo trì.

Một Catalog hữu ích cần metadata nhất quán. Nếu spec.type, spec.owner và spec.lifecycle được khai báo tùy tiện, bộ lọc không thể tạo ra kết quả đáng tin cậy. Vì vậy, nhóm Platform Engineering cần định nghĩa quy ước metadata, đồng bộ User/Group, kiểm tra entity và hướng dẫn các nhóm cập nhật descriptor qua quy trình Git của họ.

## Tài liệu tham khảo

Tài liệu chính thức của Backstage:

- [Filtering the Catalog](https://backstage.io/docs/getting-started/filter-catalog/): tìm theo name, kind, type, owner, lifecycle, processing status và namespace.
- [Viewing the Catalog](https://backstage.io/docs/next/getting-started/viewing-catalog/): bộ lọc mặc định, cột thông tin và trang chi tiết entity.
- [Catalog Customization](https://backstage.io/docs/features/software-catalog/catalog-customization/): cấu hình filter extension, custom filter và tùy chỉnh Catalog page trong frontend system mới.
- [Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/): endpoint entities/by-query, filter sets, full-text search, ordering và pagination.
- [Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/): cấu trúc entity, spec.type, spec.owner và spec.lifecycle.
- [Entity References](https://backstage.io/docs/features/software-catalog/references/): cú pháp entity reference với kind, namespace và name.
