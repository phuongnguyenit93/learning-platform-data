# Kiểm tra trải nghiệm khi thiếu metadata hoặc tích hợp chưa được cấu hình

## Mục tiêu học tập

Sau bài học thuộc chương **Giao diện catalog**, bạn có thể:

1. Kiểm tra trang danh sách và trang chi tiết entity khi metadata tùy chọn chưa có.
2. Phân biệt dữ liệu trống với entity bị lỗi processing, đang chờ xử lý hoặc bị bộ lọc ẩn.
3. Xác định vì sao tab/card tích hợp không xuất hiện khi plugin, backend, annotation hay nguồn dữ liệu chưa sẵn sàng.
4. Kiểm tra TechDocs, Kubernetes, API docs và liên kết SCM theo từng lớp cấu hình.
5. Thiết kế empty state và thông báo thiếu dữ liệu giúp người dùng hiểu bước tiếp theo.

Trong mô-đun **DEVOPS_BACKSTAGE**, Software Catalog là điểm bắt đầu để lập trình viên tìm service, owner, API, tài liệu và công cụ DevOps. Dữ liệu thực tế không phải lúc nào cũng đầy đủ: một Component có thể chưa có mô tả, tag hoặc liên kết tài liệu; một plugin có thể chưa được cài; backend có thể chưa kết nối cluster; hoặc annotation liên kết với hệ thống ngoài chưa được khai báo. Bài học này hướng dẫn kiểm tra trải nghiệm trong các tình huống đó và xác định chính xác lớp cần xử lý.

## 1. Xem giao diện Catalog như kết quả của nhiều lớp

Một trang entity không chỉ phụ thuộc vào descriptor. Trải nghiệm người dùng được tạo bởi nhiều lớp phối hợp:

```mermaid
flowchart TB
  SOURCE["Descriptor / Entity Provider<br/>metadata, relations, annotations"]
  CATALOG["Catalog Backend<br/>ingestion, processing, stitching"]
  ENTITY["Final Entity"]
  FRONT["Catalog Frontend<br/>list, filters, entity page"]
  EXT["Frontend Extensions<br/>cards, tabs, actions"]
  BACK["Backend Integrations<br/>API, credentials, permissions"]
  SYSTEM["External Systems<br/>Git, Kubernetes, CI/CD, TechDocs storage"]
  USER["Developer Experience"]
  SOURCE --> CATALOG
  CATALOG --> ENTITY
  ENTITY --> FRONT
  ENTITY --> EXT
  EXT --> BACK
  BACK --> SYSTEM
  FRONT --> USER
  EXT --> USER
```

Khi một thông tin không xuất hiện, cần xác định nó thuộc lớp nào:

| Lớp | Ví dụ | Dấu hiệu khi thiếu |
| --- | --- | --- |
| Metadata nguồn | description, tags, spec.owner, annotation | Một trường hoặc liên kết không có giá trị |
| Catalog processing | YAML, schema, entity reference, processor | Entity pending, failed hoặc có processing error |
| Frontend extension | Tab TechDocs, Kubernetes, API docs, card tùy chỉnh | Tab/card không được cài hoặc không khớp filter |
| Backend integration | Catalog API, TechDocs backend, Kubernetes backend, SCM integration | UI có thể hiện nhưng không lấy được dữ liệu |
| Hệ thống ngoài | Git provider, cluster, pipeline, object storage | Kết nối, credential, quyền hoặc dữ liệu nguồn có vấn đề |
| Authorization | Permission policy và quyền ở hệ thống đích | Người dùng không thấy hoặc không thực hiện được một thao tác |

Một tab không xuất hiện không tự động có nghĩa entity sai. Một card hiện nhưng không có dữ liệu cũng không chứng minh backend đã kết nối thành công. Kiểm thử cần ghi nhận trạng thái mong đợi ở từng lớp.

## 2. Chuẩn bị entity thử nghiệm có metadata tối thiểu

Để kiểm tra hành vi khi thiếu metadata tùy chọn, hãy tạo một Component hợp lệ nhưng cố ý bỏ các trường như description, tags, system và annotation tích hợp.

Ví dụ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: invoice-api-sparse
  namespace: default
spec:
  type: service
  lifecycle: production
  owner: group:default/team-billing
```

Ví dụ này giữ lại các trường bắt buộc của Component (spec.type, spec.lifecycle, spec.owner) và bỏ metadata tùy chọn. team-billing cần là Group tồn tại trong Catalog để kiểm tra liên kết owner hoàn chỉnh.

So sánh với một Component có metadata phong phú:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: invoice-api
  namespace: default
  title: Invoice API
  description: API phát hành và tra cứu hóa đơn
  tags:
    - java
    - spring-boot
  annotations:
    github.com/project-slug: example-org/invoice-api
    backstage.io/techdocs-ref: dir:.
    backstage.io/kubernetes-id: invoice-api
spec:
  type: service
  lifecycle: production
  owner: group:default/team-billing
  system: billing-platform
```

Hai entity cho phép so sánh UI trong cùng môi trường. Không đưa root field status vào descriptor để giả lập trạng thái xử lý; Catalog processors tạo status trong final entity theo kết quả xử lý.

### Phân biệt trường bắt buộc và tùy chọn

Với kind Component, các trường spec.type, spec.lifecycle và spec.owner là bắt buộc theo descriptor format. spec.system, spec.providesApis, spec.consumesApis, spec.dependsOn, metadata.description, metadata.tags và metadata.annotations là các trường tùy chọn thường gặp.

Điều này tạo ra hai nhóm kiểm thử khác nhau:

- **Thiếu metadata tùy chọn:** entity vẫn có thể được xử lý và hiển thị; UI cần trình bày thông tin còn lại một cách rõ ràng.
- **Thiếu trường bắt buộc hoặc sai schema:** entity có thể không được xử lý thành công; cần kiểm tra lỗi Catalog thay vì coi đây là empty state thông thường.

Không nên cố ý bỏ spec.owner khỏi Component để thử giao diện empty state, vì đây là lỗi descriptor. Muốn kiểm tra liên kết owner không tồn tại, hãy giữ trường owner hợp lệ về cú pháp nhưng tham chiếu tới một Group chưa được đăng ký; đây là tình huống khác với bỏ trường owner.

## 3. Kiểm tra trang danh sách Catalog

Catalog index page thường hiển thị các entity cùng bộ lọc theo kind, type, owner, lifecycle, tag, namespace và processing status. Cấu hình ban đầu của bộ lọc có thể khiến entity không xuất hiện trong danh sách hiện tại dù entity vẫn tồn tại.

Trong trải nghiệm mặc định được tài liệu Backstage mô tả, danh sách ban đầu thường lọc Kind = Component, Owner = Owned và Processing Status = normal. Tùy phiên bản và cấu hình frontend, giá trị ban đầu có thể được thay đổi.

### Khi entity không xuất hiện

Kiểm tra lần lượt:

1. Chuyển Owner từ Owned sang All để không giới hạn theo ownership của người đăng nhập.
2. Chuyển Kind sang loại entity cần tìm, hoặc xem tất cả kind nếu giao diện hỗ trợ.
3. Kiểm tra Namespace; entity có thể nằm ngoài default.
4. Xóa bộ lọc lifecycle, type, tag và chuỗi tìm kiếm.
5. Kiểm tra Processing Status; danh sách chỉ hiển thị entity ở trạng thái bình thường nếu bộ lọc đang đặt như vậy.
6. Kiểm tra entity có thật sự tồn tại trong Catalog API hay chưa.

Ví dụ, một Component có owner team-billing có thể không xuất hiện trong chế độ Owned nếu User hiện tại không thuộc Group đó. Đây là hành vi lọc theo ownership, không phải bằng chứng Component đã bị xóa.

### Khi cột thông tin bị trống

Trang danh sách Component thường có các cột như Name, System, Owner, Type, Lifecycle, Description, Tags và Actions. Một số trường là tùy chọn. Hãy xác nhận:

- Name vẫn có thể nhận diện entity.
- Owner và Type phản ánh metadata đã khai báo.
- System trống nếu Component không khai báo spec.system.
- Description và Tags không có giá trị khi descriptor không cung cấp.
- Các hành động View/Edit chỉ xuất hiện hoặc hoạt động theo cấu hình, integration và quyền hiện có.

Không dùng chuỗi giả như healthy, production-ready hoặc một owner mặc định để lấp chỗ trống. Nếu một trường quan trọng với tổ chức, hãy báo thiếu metadata và hướng dẫn người sở hữu bổ sung ở nguồn có thẩm quyền.

### Cấu hình bộ lọc mặc định

Với new frontend system, bộ lọc và trang Catalog được cấu hình qua extensions trong app-config.yaml. Ví dụ đổi bộ lọc Kind ban đầu:

```yaml
app:
  extensions:
    - catalog-filter:catalog/kind:
        config:
          initialFilter: component
    - catalog-filter:catalog/list:
        config:
          initialFilter: all
```

Có thể tắt một số filter mặc định:

```yaml
app:
  extensions:
    - catalog-filter:catalog/lifecycle: false
    - catalog-filter:catalog/tag: false
    - catalog-filter:catalog/processing-status: false
```

Đây là cấu hình của new frontend system. Ứng dụng còn dùng legacy frontend system có cách tùy chỉnh CatalogIndexPage khác; không sao chép cấu hình extension của frontend mới vào ứng dụng cũ mà chưa kiểm tra phiên bản.

## 4. Kiểm tra trang chi tiết entity

Khi mở một Component, hãy kiểm tra từng vùng của trang:

| Khu vực | Dữ liệu thường thấy | Khi metadata hoặc tích hợp thiếu |
| --- | --- | --- |
| Header | Entity name/title, kind, tags, actions | Có thể dùng tên entity khi thiếu title; không được hiện undefined |
| About | Description, owner, lifecycle, type, system, domain | Trường tùy chọn có thể trống; owner cần được kiểm tra riêng |
| Relations | Owner, System, API, dependency, subcomponent | Quan hệ không được khai báo sẽ không có; target thiếu cần điều tra |
| Links | Liên kết tài liệu, repository, dashboard | Không có link khi metadata hoặc integration mapping chưa khai báo |
| TechDocs | Tài liệu kỹ thuật | Có thể không có tab hoặc trang tài liệu nếu chưa bật TechDocs |
| Kubernetes | Workload và trạng thái cluster | Chỉ có khi plugin, backend, annotation và dữ liệu cluster phù hợp |
| API docs | Contract và provider/consumer | Cần API entity, quan hệ và frontend extension tương ứng |

Entity Presentation API có thể hiển thị tên thân thiện dựa trên metadata.title hoặc spec.profile.displayName. Nếu không có dữ liệu đó, UI vẫn cần fallback ổn định từ entity reference. Khi viết card tùy chỉnh, nên dùng EntityDisplayName hoặc useEntityPresentation thay vì tự nối chuỗi ref ở mọi nơi.

### Quan hệ và owner

Khi Component khai báo spec.owner, Catalog tạo relation ownedBy tới User hoặc Group. Nếu entity owner chưa tồn tại, người dùng có thể không mở được trang hồ sơ owner hoặc thấy thông tin quan hệ chưa đầy đủ. Kiểm tra cả hai entity và targetRef.

Mở phần Relations rồi dùng Catalog Graph để xem chiều quan hệ. Bộ lọc Kind, Relations, Max Depth và Direction giúp thu hẹp sơ đồ. Nếu không có quan hệ nào được khai báo, giao diện không nên tự suy ra dependency từ tên repository hoặc tag.

## 5. Phân biệt thiếu metadata với lỗi processing

Đây là điểm quan trọng nhất khi kiểm tra trải nghiệm. Một entity thiếu description nhưng vẫn có thể hợp lệ; một entity thiếu trường bắt buộc có thể không xuất hiện trong Catalog.

| Trạng thái | Ý nghĩa | Cách kiểm tra |
| --- | --- | --- |
| Metadata tùy chọn không có | Entity vẫn có thể hợp lệ, chỉ thiếu thông tin hiển thị | Mở final entity và so sánh descriptor |
| Relation target không tồn tại | Tham chiếu không dẫn tới entity đích | Kiểm tra Group/System/API/Resource được tham chiếu |
| Pending | Entity đã được phát hiện hoặc xếp hàng nhưng chưa xử lý xong | Kiểm tra trạng thái Catalog và thời gian chờ |
| Failed | YAML/schema/processor có lỗi ngăn entity được xử lý | Đọc processing error và raw entity |
| Orphan | Entity mất liên kết quản lý từ nguồn cha | Kiểm tra location/provider và nguồn phát entity |
| Entity bình thường nhưng bị lọc | UI filter không bao gồm entity | Xóa bộ lọc và truy vấn lại |

### Pending và Failed

Catalog Unprocessed Entities plugin cung cấp giao diện xem entity đang pending hoặc failed:

- Pending: entity đang chờ processing hoặc được phát hiện nhưng chưa xử lý xong.
- Failed: entity có lỗi parse hoặc validation khiến processing không hoàn tất.
- Raw view: xem định nghĩa entity đầu vào dưới dạng JSON để điều tra.

Plugin này không phải lúc nào cũng được cài sẵn. Với new frontend system, cần backend module @backstage/plugin-catalog-backend-module-unprocessed, frontend package @backstage/plugin-catalog-unprocessed-entities và bật route page:catalog-unprocessed-entities. Nếu không có trang này, có thể kiểm tra log/backend events hoặc Catalog API theo quyền quản trị.

Ví dụ bật route:

```yaml
app:
  extensions:
    - page:catalog-unprocessed-entities
```

Với legacy frontend system, route được đăng ký thủ công. Cấu hình trên dành cho new frontend system.

### Relation thiếu target là soft error

Một relation như ownedBy hoặc dependsOn có thể trỏ tới entity chưa được ingest. Đây thường là soft error của mô hình dữ liệu, không nên làm processor chủ động ném lỗi để hủy toàn bộ entity. Hãy giữ Component hiển thị, chỉ rõ quan hệ chưa resolve và hướng dẫn bổ sung entity đích hoặc sửa reference.

Nếu owner Group chưa được đồng bộ, kiểm tra organization provider và namespace của Group. Nếu spec.owner viết sai kind, namespace hoặc name, sửa descriptor ở nguồn có thẩm quyền. Không tự tạo một Group giả chỉ để làm mất cảnh báo.

## 6. Kiểm tra khi plugin hoặc integration chưa được cấu hình

Một integration thường cần nhiều điều kiện cùng đúng. Dùng ma trận sau để phân biệt:

| Điều kiện | Câu hỏi kiểm tra |
| --- | --- |
| Frontend plugin | Package đã được cài và extension/tab có được nạp không? |
| Entity filter | Tab/card có filter theo kind, annotation hoặc field nào? |
| Descriptor metadata | Entity có annotation, relation hoặc link mà plugin cần không? |
| Backend plugin | Backend API tương ứng đã được cài và đăng ký chưa? |
| Integration config | Host, endpoint, cluster locator, storage hoặc provider đã cấu hình chưa? |
| Credential và quyền | Token, service identity, permission và network access có hợp lệ không? |
| Dữ liệu ngoài | Repository, cluster, pipeline, tài liệu hoặc API thực sự có dữ liệu không? |
| Frontend authorization | Người dùng có quyền xem hoặc chạy hành động đó không? |

### Ví dụ 1: TechDocs chưa sẵn sàng

TechDocs hiển thị tài liệu gắn với entity. Để có trải nghiệm đầy đủ, kiểm tra:

1. Frontend TechDocs extension/plugin đã được cài và hiển thị trên entity page.
2. Backend @backstage/plugin-techdocs-backend đã được đăng ký.
3. Builder, generator và storage phù hợp đã được cấu hình.
4. Entity có annotation backstage.io/techdocs-ref hoặc cơ chế tham chiếu TechDocs được hỗ trợ.
5. Repository có mkdocs.yml và thư mục tài liệu (mặc định là docs/) với index.md.
6. Quy trình build/publish đã tạo site và đẩy lên storage mà backend đọc được.

Ví dụ annotation:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
```

Nếu annotation chưa có, entity có thể không được xem là có TechDocs. Nếu annotation có nhưng tab không hiện, kiểm tra extension/filter và frontend system. Nếu tab hiện nhưng tài liệu không tải được, kiểm tra backend, pipeline build, storage và quyền truy cập. Không kết luận TechDocs đã hoạt động chỉ vì thấy tab.

### Ví dụ 2: Kubernetes tab không xuất hiện

Kubernetes plugin thường thêm tab trên trang entity khi có Kubernetes resources liên quan. Việc hiển thị phụ thuộc annotation và cấu hình filter; backend còn cần kết nối cluster và có thể truy vấn workload.

Ví dụ annotation:

```yaml
metadata:
  annotations:
    backstage.io/kubernetes-id: invoice-api
    backstage.io/kubernetes-namespace: billing
```

Kiểm tra:

- Frontend package @backstage/plugin-kubernetes đã được cài.
- Backend @backstage/plugin-kubernetes-backend đã được cài và đăng ký.
- Entity có backstage.io/kubernetes-id hoặc cách liên kết được cấu hình.
- Workload trong cluster có label tương ứng theo quy tắc Kubernetes plugin.
- Cluster locator tìm được cluster, authentication strategy hợp lệ và service account có quyền đọc.
- Filter của entity-content không loại entity này.

Ví dụ filter cho new frontend system:

```yaml
app:
  extensions:
    - entity-content:kubernetes/kubernetes:
        config:
          filter:
            metadata.annotations.backstage.io/kubernetes-id:
              $exists: true
```

Không có annotation có thể khiến tab bị ẩn theo filter. Có annotation nhưng backend hoặc cluster chưa cấu hình thì tab có thể xuất hiện mà không tải được workload. Hai trường hợp cần thông báo khác nhau.

### Ví dụ 3: Liên kết repository không xuất hiện

Một số plugin hoặc card SCM dùng annotation như github.com/project-slug để xác định repository. Nếu annotation thiếu, plugin không biết repository nào cần truy vấn. Nếu annotation có nhưng không truy cập được, hãy kiểm tra:

- integrations.github hoặc integration tương ứng có host đúng không.
- Backend/plugin có credential đọc repository không.
- Repository slug, host và URL có khớp SCM instance không.
- Token hoặc GitHub App có quyền đọc repository không.
- Network và rate limit có cho phép request không.

Không nên tạo link repository bằng cách đoán từ metadata.name; tên entity có thể không trùng tên repository.

### Ví dụ 4: API docs không có nội dung

API docs cần API entity có contract hợp lệ và quan hệ provider/consumer phù hợp. Nếu Component chưa khai báo providesApis hoặc consumesApis, danh sách API liên quan có thể trống. Nếu API entity tồn tại nhưng spec.definition thiếu hoặc không đọc được, tab có thể không có nội dung contract.

Kiểm tra:

1. API entity có trong Catalog và có spec.type, spec.lifecycle, spec.owner, spec.definition hợp lệ.
2. Component có relation tới API nếu muốn hiển thị provider/consumer.
3. Frontend plugin API docs đã được cài và extension tương ứng được nạp.
4. Filter của card/tab có khớp với kind API hoặc Component cần hiển thị không.

## 7. Kiểm tra cấu hình entity page và extension filter

Trong new frontend system, entity page được ghép từ các extension như card và content tab. Một extension có thể chỉ xuất hiện với entity phù hợp thông qua filter.

Ví dụ filter hiển thị một card chỉ cho Component có annotation GitHub:

```yaml
filter:
  kind: component
  metadata.annotations.github.com/project-slug:
    $exists: true
```

Predicate query hỗ trợ toán tử như $exists, $in, $all, $any, $not và $contains. Dùng filter để giới hạn card/tab vào đúng loại entity, tránh tạo tab rỗng cho mọi loại tài sản.

Ví dụ tổ chức nhóm tab và đặt tên hiển thị cho entity page:

```yaml
app:
  extensions:
    - page:catalog/entity:
        config:
          showNavItemIcons: true
          groups:
            - overview:
                title: Tổng quan
                icon: dashboard
            - operations:
                title: Vận hành
                icon: verified
            - documentation:
                title: Tài liệu
                icon: description
```

Icon dạng chuỗi phải tồn tại trong Icons API/icon bundle của ứng dụng. Nếu icon không được cài, không nên dùng ví dụ này như một cấu hình hoàn chỉnh.

Với legacy frontend system, entity page thường được ghép trong code React bằng các component và điều kiện riêng. Khi kiểm tra, cần xác định ứng dụng đang dùng frontend system nào trước khi sửa extension hoặc route.

## 8. Quy trình kiểm thử trải nghiệm đầu cuối

Thực hiện theo trình tự sau để không nhầm lỗi UI với lỗi dữ liệu:

1. **Chọn fixture:** một Component đầy đủ và một Component hợp lệ nhưng thiếu metadata tùy chọn.
2. **Kiểm tra Catalog index:** tìm entity, xóa filter Owner/Kind/Namespace/Processing Status và kiểm tra cột trống.
3. **Mở entity page:** ghi nhận header, About, Relations, Links và các tab.
4. **Đối chiếu descriptor:** xác nhận field nào thật sự có, field nào thiếu và annotation nào được khai báo.
5. **Đọc final entity:** so sánh metadata, spec, relations và status từ Catalog API.
6. **Nếu entity không xuất hiện:** kiểm tra Unprocessed Entities, pending/failed, location/provider và processing errors.
7. **Kiểm tra từng integration:** frontend extension, entity filter, annotation, backend, credential, permission và dữ liệu ngoài.
8. **Thử quyền người dùng khác:** xác nhận filter ownership và authorization không làm người dùng nhầm rằng entity bị mất.
9. **Đánh giá empty state:** thông báo có giải thích nguyên nhân và hướng xử lý cụ thể không?
10. **Lưu kết quả:** ghi rõ entity ref, môi trường, user/role, trạng thái cấu hình, kết quả mong đợi và thực tế.

### Ma trận test case

| ID | Dữ liệu hoặc cấu hình | Kết quả mong đợi | Điều cần xác minh |
| --- | --- | --- | --- |
| UI-01 | Component có metadata đầy đủ | Header, About, owner, relations và các integration tương ứng hiển thị | Baseline |
| UI-02 | Thiếu description và tags | Entity vẫn hiển thị; vùng mô tả/tag trống hoặc có empty state rõ | Không hiện undefined |
| UI-03 | Thiếu spec.system | Component vẫn hiển thị; không có liên kết System | Không tự suy ra System |
| UI-04 | Owner Group chưa tồn tại | Entity được xử lý theo chính sách Catalog; relation target cần được điều tra | Group ref, namespace, processing |
| UI-05 | Thiếu spec.owner | Component thất bại validation theo descriptor format | Unprocessed/Failed, không coi là metadata tùy chọn |
| UI-06 | Entity đang pending | Không xuất hiện như entity bình thường cho tới khi processing xong | Pending state và thời gian |
| UI-07 | YAML sai cú pháp | Entity không xuất hiện; có processing/parse error | Raw entity và lỗi |
| UI-08 | Không có TechDocs annotation | TechDocs không được coi là đã bật cho entity | Annotation và filter |
| UI-09 | Có TechDocs annotation nhưng chưa build/publish | Tab/link có thể hiện nhưng nội dung chưa sẵn sàng | Backend, generator, storage |
| UI-10 | Không có Kubernetes annotation | Tab có thể bị ẩn theo filter | Entity annotation và filter |
| UI-11 | Có Kubernetes annotation nhưng backend chưa kết nối cluster | Không có workload hoặc hiện lỗi tải phù hợp | Backend, cluster locator, auth |
| UI-12 | Thiếu GitHub project slug | Card/link SCM không xác định được repository | Annotation và integration |
| UI-13 | API entity thiếu contract | Không hiển thị nội dung API definition | spec.definition và processing |
| UI-14 | Owner filter là Owned, user không thuộc owner | Entity không nằm trong danh sách đang lọc | Chuyển Owner sang All |
| UI-15 | Người dùng không có permission | Thao tác bị ẩn/disable hoặc backend từ chối theo thiết kế | Frontend UX và backend enforcement |

## 9. Thiết kế empty state và thông báo thiếu dữ liệu

Một empty state tốt phải trả lời ba câu hỏi:

1. **Điều gì đang thiếu?** Metadata, entity liên quan, plugin, cấu hình backend hay dữ liệu hệ thống ngoài?
2. **Ảnh hưởng gì?** Một vùng thông tin không khả dụng, hay entity chưa được Catalog xử lý?
3. **Ai có thể xử lý và ở đâu?** Owner sửa descriptor, Platform team cấu hình plugin, hay administrator cấp quyền?

### Ví dụ thông báo phù hợp

| Tình huống | Thông báo nên hướng tới |
| --- | --- |
| Thiếu description | “Chưa có mô tả cho component. Owner có thể bổ sung metadata.description trong descriptor.” |
| Không có System | “Component chưa được gắn vào System. Có thể bổ sung spec.system nếu thuộc một hệ thống đã đăng ký.” |
| Owner không resolve | “Không tìm thấy Group/User được tham chiếu. Kiểm tra entity ref và nguồn đồng bộ tổ chức.” |
| Chưa bật TechDocs | “Tài liệu chưa được cấu hình cho entity này. Cần khai báo nguồn TechDocs và publish site.” |
| Kubernetes chưa kết nối | “Dữ liệu Kubernetes chưa sẵn sàng. Kiểm tra annotation, backend và cấu hình cluster.” |
| Processing failed | “Catalog không xử lý được entity. Mở chi tiết lỗi để sửa descriptor hoặc nguồn dữ liệu.” |
| Không có kết quả theo filter | “Không có entity phù hợp với bộ lọc hiện tại. Thử đổi Owner, Kind hoặc Namespace.” |

### Nguyên tắc hiển thị

- Giữ các thông tin còn hợp lệ để người dùng vẫn hiểu entity là gì.
- Dùng fallback rõ ràng cho title/display name; tránh giá trị null, undefined hoặc raw exception.
- Ẩn tab khi entity không thuộc phạm vi của integration, nếu tab không có ý nghĩa khi thiếu dữ liệu.
- Hiện trạng thái “chưa cấu hình” khi người dùng cần biết một capability có thể được bật nhưng chưa sẵn sàng.
- Phân biệt “không có dữ liệu”, “không có quyền” và “không kết nối được”.
- Đưa hướng dẫn sửa về đúng nguồn có thẩm quyền; không cho người dùng sửa metadata do provider quản lý.
- Không hiển thị dữ liệu giả như pipeline thành công, pod healthy hoặc tài liệu đã publish khi backend chưa xác minh.

## 10. Phân biệt vấn đề UI với vấn đề Catalog và hệ thống ngoài

Khi một card hoặc tab bị trống, dùng bảng chẩn đoán:

| Quan sát | Lớp có khả năng gặp vấn đề | Bước kiểm tra |
| --- | --- | --- |
| Entity không có trong Catalog | Filter hoặc Catalog ingestion | Xóa filter, kiểm tra location và unprocessed entities |
| Entity có nhưng owner trống | Descriptor hoặc Group/User provider | Đọc spec.owner, relation và entity đích |
| Entity có owner ref nhưng click ra 404 | User/Group entity thiếu | Kiểm tra organization sync và namespace |
| Tab không xuất hiện | Frontend plugin hoặc filter | Kiểm tra package, extension, entity kind và annotation |
| Tab xuất hiện nhưng loading/error | Backend plugin hoặc external integration | Kiểm tra backend logs, credential, endpoint và quyền |
| Tab có dữ liệu nhưng sai entity | Mapping/annotation/selector | Kiểm tra ID, label, namespace và resource selector |
| UI cũ nhưng Catalog API mới | Frontend query/cache | Tải lại trang, kiểm tra cache và plugin query |
| Một user thấy entity, user khác không thấy | Owner filter hoặc permission | So sánh identity, ownership refs và policy |

Catalog API là điểm đối chiếu hữu ích khi cần xác định dữ liệu cuối cùng mà frontend nhận. So sánh response với descriptor và trạng thái của hệ thống ngoài để biết lỗi phát sinh trước hay sau Catalog.

## 11. Bài thực hành

**Bối cảnh:** portal có Component invoice-api, nhưng mô tả, System, TechDocs và Kubernetes integration chưa hoàn thiện. Nhóm Platform muốn xác định những gì lập trình viên sẽ nhìn thấy và cần bổ sung cấu hình nào.

**Yêu cầu:**

1. Tạo một Component hợp lệ với spec.type, spec.lifecycle, spec.owner, nhưng không có description, tags, System hoặc annotation tích hợp.
2. Mở Catalog index, kiểm tra bộ lọc mặc định và xác nhận entity có thể bị ẩn khi Owner filter không phù hợp.
3. Mở entity page và ghi nhận vùng About, Relations, Links, TechDocs, Kubernetes.
4. Bổ sung annotation TechDocs nhưng chưa publish site; kiểm tra khác biệt giữa tab có mặt và tài liệu tải được.
5. Bổ sung backstage.io/kubernetes-id nhưng chưa cấu hình backend/cluster; kiểm tra thông báo và log.
6. Xóa spec.owner để tạo trường hợp descriptor không hợp lệ; xem cách tìm lỗi ở Unprocessed Entities hoặc backend.
7. Khôi phục owner và tham chiếu tới Group chưa tồn tại; kiểm tra soft error và trang owner.
8. Viết đề xuất empty state cho ba tình huống: thiếu metadata, integration chưa cấu hình và processing failed.

**Tiêu chí hoàn thành:** người học phân biệt được optional metadata với trường bắt buộc; biết xóa filter trước khi kết luận entity biến mất; kiểm tra được frontend/backend/annotation/credential/data source; thông báo lỗi hướng dẫn đúng người xử lý.

## 12. Câu hỏi tự kiểm tra

1. Vì sao một Component không có trong danh sách Catalog chưa chắc đã bị xóa?
2. Những trường nào của Component là bắt buộc theo descriptor format?
3. Thiếu description khác gì thiếu spec.owner?
4. Một entity pending và một entity failed khác nhau như thế nào?
5. Vì sao thiếu entity Group có thể làm trải nghiệm owner không hoàn chỉnh?
6. Kubernetes tab không xuất hiện có thể do những lớp nào?
7. Có TechDocs annotation nhưng không đọc được tài liệu thì cần kiểm tra những gì?
8. Vì sao cần phân biệt “chưa cấu hình”, “không có dữ liệu” và “không có quyền”?

**Gợi ý:** kiểm tra filter trước; Component cần type, lifecycle và owner; thiếu description là metadata tùy chọn còn thiếu owner là lỗi schema; pending đang chờ còn failed có lỗi processing; owner cần User/Group entity; Kubernetes cần frontend, backend, annotation, cluster và quyền; TechDocs cần source, build, backend và storage; empty state phải nói đúng nguyên nhân.

## Tài liệu tham khảo

- [Backstage – Software Catalog](https://backstage.io/docs/features/software-catalog/) — cách Catalog hiển thị và tích hợp tooling.
- [Backstage – Viewing the Catalog](https://backstage.io/docs/getting-started/viewing-catalog/) — bộ lọc ban đầu, cột thông tin và thao tác trên entity.
- [Backstage – Catalog Customization](https://backstage.io/docs/features/software-catalog/catalog-customization/) — filter, entity page, extension và cấu hình new frontend system.
- [Backstage – Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/) — trường bắt buộc/tùy chọn và cấu trúc Component.
- [Backstage – Entity Presentation](https://backstage.io/docs/features/software-catalog/entity-presentation/) — fallback và cách hiển thị tên entity.
- [Backstage – Viewing Entity Relationships](https://backstage.io/docs/getting-started/viewing-entity-relationships/) — Relations và Catalog Graph.
- [Backstage – Unprocessed Entities](https://backstage.io/docs/next/features/software-catalog/unprocessed-entities/) — trạng thái pending/failed và raw entity; kiểm tra khả năng hỗ trợ theo phiên bản.
- [Backstage – Catalog FAQ](https://backstage.io/docs/features/software-catalog/faq/) — xử lý soft errors và trải nghiệm khi thiếu User/Group.
- [Backstage – Creating and Publishing TechDocs](https://backstage.io/docs/features/techdocs/creating-and-publishing/) — annotation, MkDocs và quy trình publish.
- [Backstage – Kubernetes Installation](https://backstage.io/docs/features/kubernetes/installation/) — frontend/backend plugin và filter cho Kubernetes tab.

Các ví dụ cấu hình trong bài chủ yếu dùng new frontend system. Ứng dụng Backstage dùng legacy frontend system cần cách đăng ký route, page và extension tương ứng. Package, API và hành vi UI có thể thay đổi theo release; hãy đối chiếu tài liệu đúng phiên bản trước khi áp dụng.
