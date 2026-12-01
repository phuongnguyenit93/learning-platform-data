# Xử lý quan hệ tới entity chưa tồn tại

## 1. Mục tiêu bài học

Software Catalog của Backstage mô tả phần mềm bằng các entity và quan hệ giữa chúng. Một Component có thể khai báo owner là Group, thuộc System, cung cấp API hoặc phụ thuộc Resource. Các tham chiếu này giúp developer portal trả lời câu hỏi ai sở hữu service, hệ thống gồm những thành phần nào và thay đổi một API sẽ ảnh hưởng tới những consumer nào.

Một vấn đề thường gặp là **entity nguồn đã được Catalog nhận nhưng entity đích mà nó tham chiếu chưa tồn tại trong Catalog**. Ví dụ, Component khai báo owner là `group:default/payments` nhưng Group `payments` chưa được đồng bộ; hoặc service khai báo phụ thuộc Resource `resource:default/orders-db` trong khi descriptor của database chưa được ingest.

Bài học này hướng dẫn cách nhận diện và xử lý những quan hệ như vậy trong vòng đời entity. Sau bài này, bạn có thể:

- Phân biệt entity reference hợp lệ về cú pháp với entity đích thực sự tồn tại.
- Nhận diện quan hệ treo (dangling reference) và hiểu ảnh hưởng của nó đến việc điều hướng trong Catalog.
- Kiểm tra entity nguồn, entity đích, relation và processing status qua giao diện hoặc Catalog API.
- Sửa tham chiếu sai, bổ sung entity còn thiếu hoặc điều chỉnh nguồn đồng bộ.
- Xử lý việc đổi tên, chuyển namespace và ngừng sử dụng entity mà không để lại quan hệ cũ.
- Thiết lập quy trình kiểm tra chất lượng metadata để phát hiện reference không được phân giải.

Trong module **DEVOPS_BACKSTAGE**, việc duy trì các quan hệ chính xác giúp Software Catalog trở thành bản đồ đáng tin cậy cho ownership, Software Templates, TechDocs và các tích hợp DevOps.

## 2. Entity reference và entity đích là hai việc khác nhau

### 2.1. Reference mô tả một định danh

Một entity thường được tham chiếu bằng cấu trúc:

```text
<kind>:<namespace>/<name>
```

Ví dụ:

| Reference | Entity được mong đợi |
| --- | --- |
| `component:default/payments-api` | Component `payments-api` |
| `group:default/payments` | Group `payments` |
| `system:default/checkout` | System `checkout` |
| `api:default/payments-api` | API `payments-api` |
| `resource:default/orders-db` | Resource `orders-db` |

Reference cho Catalog biết **đích dự kiến là entity nào**. Nó không tự tạo entity đó, cũng không đảm bảo rằng nguồn dữ liệu của entity đích đã được đăng ký hoặc đồng bộ.

### 2.2. Một descriptor có thể tham chiếu tới entity chưa tồn tại

Ví dụ Component sau khai báo owner, System, API và Resource:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: Service xử lý thanh toán
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/checkout
  providesApis:
    - api:default/payments-api
  dependsOn:
    - resource:default/orders-db
```

Giả sử Catalog đã ingest Component `payments-api` nhưng chưa ingest Group `payments`, System `checkout`, API `payments-api` và Resource `orders-db`. Khi đó, metadata nguồn đã có các reference, nhưng một số đích chưa thể được mở hoặc khám phá như entity đầy đủ.

Điểm cần nhớ:

- Reference có thể đúng cú pháp nhưng trỏ tới entity chưa được ingest.
- Catalog không tự sinh Group, System, API hay Resource chỉ vì một Component nhắc đến chúng.
- Quan hệ metadata và sự tồn tại của entity đích là hai điều cần kiểm tra riêng.
- Việc xử lý/hiển thị relation cụ thể còn phụ thuộc processor, provider và phiên bản Catalog; hãy kiểm tra response thực tế thay vì chỉ suy luận từ file YAML.

### 2.3. Quan hệ treo (dangling reference)

Một **dangling reference** là tham chiếu từ entity nguồn tới một entity đích không thể tìm thấy trong Catalog tại thời điểm kiểm tra.

```mermaid
flowchart LR
    C["Component: payments-api<br/>Đã ingest"]
    G["Group: payments<br/>Chưa tồn tại"]
    S["System: checkout<br/>Chưa tồn tại"]
    R["Resource: orders-db<br/>Chưa tồn tại"]

    C -. "ownedBy" .-> G
    C -. "partOf" .-> S
    C -. "dependsOn" .-> R
```

Sơ đồ biểu diễn tình huống nguồn đã có metadata nhưng các đích chưa được Catalog phân giải. Đường nét đứt chỉ trạng thái minh họa, không phải một kiểu relation riêng trong Backstage.

Khi entity đích chưa có, người dùng có thể thấy reference trong metadata hoặc relation response nhưng không thể mở một trang entity đầy đủ cho đích đó. Nếu entity đích được ingest sau này, Catalog có thể hoàn thiện việc điều hướng và biểu diễn quan hệ đối ứng theo cơ chế stitching. Không cần tạo một khai báo inverse thủ công để “bù” cho entity còn thiếu.

## 3. Những nguyên nhân thường gặp

### 3.1. Entity đích chưa được đăng ký

Repository có Component descriptor nhưng Group/User hoặc Resource descriptor chưa được thêm vào Catalog. Trường hợp này thường gặp khi onboarding một service mới, trong khi danh mục tổ chức hoặc hạ tầng chưa được đồng bộ.

Ví dụ: team đã tạo `catalog-info.yaml` cho `payments-api` nhưng quy trình đồng bộ Group từ identity provider chưa chạy.

### 3.2. Nguồn đã tồn tại nhưng chưa được ingest

Entity đích có file YAML trong Git, nhưng Catalog chưa biết vị trí của file. Nguyên nhân có thể là:

- Chưa đăng ký Catalog location.
- Entity provider chưa được cấu hình cho repository hoặc tổ chức đó.
- Provider chưa chạy lần đồng bộ tiếp theo.
- Location có rule chỉ cho phép một số kind nên entity đích bị loại.
- Repository private nhưng integration credential không đọc được nguồn.
- Đường dẫn hoặc branch của descriptor không đúng.

### 3.3. Reference sai kind, namespace hoặc name

Ví dụ file khai báo:

```yaml
spec:
  owner: group:default/payments
```

nhưng entity đích thực tế là `group:platform/payments-platform`. Hai reference này không tương đương: khác namespace và name. Tương tự, `user:default/payments` không thể thay thế Group `group:default/payments`.

Khi kiểm tra, so sánh đủ ba phần: **kind, namespace và name**. Nếu không khai báo namespace trong entity descriptor, Catalog thường dùng namespace mặc định `default`; hãy kiểm tra entity thực tế để tránh tự suy đoán.

### 3.4. Entity đích đã bị đổi tên hoặc xóa

Một nhóm đổi tên, một database được thay thế hoặc một System được tách thành hai System mới có thể khiến các Component vẫn giữ reference cũ. Nếu entity đích cũ đã bị xóa khỏi Catalog, các nguồn chưa cập nhật có thể tạo ra quan hệ treo.

Đây là lỗi vòng đời dữ liệu: việc đổi tên/xóa một entity cần đi cùng kế hoạch cập nhật các entity tham chiếu tới nó.

### 3.5. Provider chỉ đồng bộ một phần dữ liệu

Một nguồn có thể chứa nhiều entity nhưng provider chỉ khám phá một phạm vi nhất định. Ví dụ, provider đọc repository service nhưng không đồng bộ Group; hoặc location chỉ cho phép Component và API trong khi nguồn còn có Resource.

Cần kiểm tra phạm vi provider, rule cho phép kind, credential, lịch refresh và log đồng bộ. Đừng kết luận entity không tồn tại chỉ vì không tìm thấy ở một location đơn lẻ.

## 4. Cách xác định entity đích có thực sự tồn tại

### 4.1. Tìm trong giao diện Catalog

1. Mở trang **Catalog**.
2. Tìm theo tên entity đích, ví dụ `payments`.
3. Lọc theo kind tương ứng, ví dụ Group.
4. Mở kết quả và xác nhận namespace, name, owner và metadata.
5. Nếu không có kết quả, kiểm tra các nguồn Catalog location/provider có trách nhiệm đưa entity đó vào.

Tìm theo tên hiển thị có thể gây nhầm nếu có nhiều entity cùng tên ở namespace khác nhau. Khi xử lý reference, hãy xác minh entity reference đầy đủ.

### 4.2. Kiểm tra entity nguồn qua Catalog API

Ví dụ backend local chạy ở cổng `7007`:

```bash
curl -i http://localhost:7007/api/catalog/entities/by-name/component/default/payments-api
```

Nếu Component tồn tại, response trả về entity metadata và có thể chứa trường `relations`. Đọc các relation để biết Catalog đang ghi nhận reference nào và targetRef trỏ tới đâu.

Có thể chỉ lấy các trường cần xem bằng `jq`:

```bash
curl -s http://localhost:7007/api/catalog/entities/by-name/component/default/payments-api |
  jq '{name: .metadata.name, owner: .spec.owner, relations: .relations}'
```

### 4.3. Kiểm tra entity đích

Thử truy vấn entity đích theo đúng kind, namespace và name:

```bash
# Group owner
curl -i http://localhost:7007/api/catalog/entities/by-name/group/default/payments

# System
curl -i http://localhost:7007/api/catalog/entities/by-name/system/default/checkout

# Resource
curl -i http://localhost:7007/api/catalog/entities/by-name/resource/default/orders-db
```

Nếu API trả về entity, kiểm tra nội dung và relations của nó. Nếu không tìm thấy, kiểm tra lại reference và nguồn ingest. Phản hồi 404 cho biết entity không có tại endpoint/định danh được hỏi; nó không tự chỉ ra nguyên nhân là thiếu file, sai namespace hay provider chưa đồng bộ.

### 4.4. Phân biệt lỗi tìm thấy entity với lỗi xử lý descriptor

| Dấu hiệu | Ý nghĩa có thể có | Hành động |
| --- | --- | --- |
| Entity nguồn trả về bình thường, target API không tìm thấy | Reference đích đang treo hoặc target dùng định danh khác | Kiểm tra source descriptor và target sources |
| Entity nguồn có processing error | Descriptor hoặc processor có vấn đề | Đọc processing errors và sửa nguồn gây lỗi |
| Cả source và target đều không tìm thấy | Location/provider chưa đưa các entity vào Catalog | Kiểm tra đăng ký nguồn và quyền đọc |
| Target tồn tại nhưng relation không có | Field nguồn sai, không được xử lý hoặc quan hệ không được tạo | Kiểm tra schema của kind, field và processor |
| Target tồn tại ở namespace khác | Reference dùng sai namespace | Cập nhật reference về đúng entity |
| API trả dữ liệu mới nhưng UI còn cũ | Giao diện/cache hoặc refresh chưa cập nhật | Tải lại, kiểm tra response và thời điểm đồng bộ |

Một reference trỏ tới entity chưa tồn tại không nhất thiết đồng nghĩa YAML của entity nguồn sai cú pháp. Hãy đọc processing status và API response để phân biệt lỗi cấu trúc với lỗi thiếu dữ liệu đích.

## 5. Quy trình xử lý theo từng tình huống

### 5.1. Bổ sung entity đích còn thiếu

Nếu entity đích là một phần hợp lệ của Catalog, hãy tạo descriptor hoặc cấu hình provider tương ứng.

Ví dụ bổ sung Group `payments`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
  description: Nhóm phát triển và vận hành thanh toán
spec:
  type: team
  profile:
    displayName: Payments Team
  children: []
  members: []
```

Sau đó:

1. Đặt descriptor ở repository hoặc nguồn quản lý metadata có thẩm quyền.
2. Đăng ký location hoặc cấu hình entity provider để Catalog đọc được nguồn.
3. Kiểm tra credential, branch, path và rule cho phép kind Group.
4. Chờ hoặc kích hoạt refresh theo cơ chế provider/location đang dùng.
5. Tìm Group trong Catalog và xác nhận entity reference.
6. Mở lại Component nguồn để kiểm tra relation đã được xử lý/hiển thị đúng chưa.

Không tạo Group trùng lặp nếu tổ chức đã có Group tương ứng được đồng bộ từ identity provider. Hãy sửa nguồn hoặc reference để thống nhất với entity chuẩn.

### 5.2. Sửa reference sai

Nếu entity đích đã tồn tại nhưng reference trong Component bị sai, sửa metadata tại nguồn có thẩm quyền.

Trước:

```yaml
spec:
  owner: group:default/payment
```

Sau, nếu entity chuẩn là `group:default/payments`:

```yaml
spec:
  owner: group:default/payments
```

Sau khi thay đổi, commit theo quy trình review của repository và đợi Catalog ingest lại entity. Không sửa trực tiếp database của Catalog để ép relation về đúng; lần processing sau có thể ghi đè thay đổi thủ công và làm mất khả năng truy vết.

### 5.3. Cập nhật namespace

Giả sử Group thực tế là `group:platform/payments` thay vì `group:default/payments`. Hãy cập nhật các entity nguồn tham chiếu tới Group đó:

```yaml
spec:
  owner: group:platform/payments
```

Kiểm tra các Component, API và Resource liên quan. Nếu nhiều repository dùng cùng một reference cũ, nên tìm và sửa tập trung qua pull request hoặc quy trình quản lý metadata; không chỉ sửa một entity khiến graph vẫn còn các relation treo khác.

### 5.4. Xóa relation đã lỗi thời

Nếu dependency không còn tồn tại, xóa hoặc thay field tạo relation tại entity nguồn.

Ví dụ Component không còn phụ thuộc database cũ:

```yaml
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  dependsOn:
    - resource:default/payments-db-v2
```

Sau khi cập nhật, Catalog sẽ xử lý lại metadata và phản ánh quan hệ mới theo pipeline. Hãy xác nhận không còn entity nào hợp lệ vẫn cần database cũ trước khi loại bỏ reference. Việc xóa một dòng dependsOn không thay thế quy trình decommission database thực tế.

### 5.5. Entity đích là hệ thống ngoài Catalog

Không phải mọi tài nguyên bên ngoài đều cần tạo entity. Nếu mục tiêu chỉ là cung cấp đường dẫn tới dashboard, trang quản trị hoặc tài liệu bên ngoài, dùng metadata.links hoặc annotation mà plugin hỗ trợ có thể phù hợp hơn.

Ví dụ:

```yaml
metadata:
  links:
    - url: https://monitoring.example.com/services/payments-api
      title: Service dashboard
      icon: dashboard
```

Nếu cần mô tả tài nguyên ngoài như một dependency có quan hệ, hãy tạo Resource entity và quản lý vòng đời của nó. Nếu chỉ cần điều hướng, link có thể đơn giản và chính xác hơn một entity giả không có nguồn dữ liệu.

## 6. Quan hệ đối ứng khi target chưa tồn tại

### 6.1. Relation nguồn và target

Một relation có thể được đọc theo dạng:

```json
{
  "type": "ownedBy",
  "targetRef": "group:default/payments"
}
```

type cho biết hướng relation từ entity nguồn; targetRef cho biết entity đích dự kiến. Khi target chưa được Catalog ingest, bạn không thể mở một entity Group đầy đủ từ reference đó.

Khi Group được ingest và reference khớp, Catalog có thể hiển thị quan hệ đối ứng từ Group về Component. Ví dụ:

```text
Component -- ownedBy --> Group
Group     -- ownerOf --> Component
```

Đừng tự thêm ownerOf vào descriptor của Group để bù cho Group chưa tồn tại hoặc để sửa một relation bị treo. Hãy làm cho hai entity nguồn/đích tồn tại và khai báo quan hệ theo field chuẩn; Catalog xử lý quan hệ theo model của nó.

### 6.2. Các cặp relation cần kiểm tra

| Field nguồn | Relation từ nguồn | Relation đối ứng trên target |
| --- | --- | --- |
| spec.owner | ownedBy | ownerOf |
| spec.system | partOf | hasPart |
| spec.domain trên System | partOf | hasPart |
| spec.dependsOn | dependsOn | dependencyOf |
| spec.providesApis | providesApi | apiProvidedBy |
| spec.consumesApis | consumesApi | apiConsumedBy |
| spec.members trên Group | hasMember | memberOf |
| spec.parent trên Group | childOf | parentOf |

Khi target chưa tồn tại, kiểm tra source relation trước để biết chính xác entity nào đang được tham chiếu. Sau khi target xuất hiện, mở target và xác nhận relation ngược tương ứng.

## 7. Vòng đời của reference khi entity thay đổi

### 7.1. Khi tạo entity mới

Một quy trình onboarding ổn định nên đưa entity đích và entity nguồn vào Catalog theo trình tự có thể kiểm soát:

1. Xác định các entity nền tảng cần có, ví dụ Group và System.
2. Đảm bảo các entity đó đã có nguồn metadata chuẩn.
3. Tạo Component descriptor với owner/system/API/resource reference đúng.
4. Đăng ký hoặc đồng bộ descriptor của Component.
5. Kiểm tra entity và relations sau khi processing.

Nếu nguồn provider đồng bộ không đồng thời, có thể tồn tại một khoảng thời gian Component đã xuất hiện nhưng Group hoặc System chưa được ingest. Điều này cần được nhận diện là trạng thái đồng bộ chưa hoàn tất.

### 7.2. Khi đổi tên entity

Đổi tên entity làm thay đổi entity reference. Ví dụ Group từ `group:default/payments` thành `group:default/payment-platform`. Các Component còn tham chiếu tên cũ cần được cập nhật.

Quy trình an toàn:

- Xác định entity reference cũ và mới.
- Tìm các entity đang tham chiếu reference cũ.
- Cập nhật owner, membership hoặc relation field trong nguồn có thẩm quyền.
- Đưa entity mới vào Catalog và xác nhận tồn tại.
- Đồng bộ các entity nguồn.
- Kiểm tra quan hệ từ cả hai phía.
- Chỉ loại bỏ entity cũ sau khi các tham chiếu hợp lệ đã chuyển xong.

Không giả định đổi metadata.name sẽ tự động sửa mọi file đang tham chiếu entity đó.

### 7.3. Khi ngừng sử dụng entity

Trước khi xóa Group, System, API hoặc Resource, hãy kiểm tra các entity phụ thuộc và quyết định:

- Chuyển owner sang Group mới.
- Chuyển Component sang System thay thế.
- Cập nhật consumer sang API version mới.
- Di chuyển dependency sang Resource mới.
- Loại bỏ reference nếu quan hệ không còn đúng.
- Đưa entity vào trạng thái deprecation theo quy ước tổ chức trước khi xóa nguồn.

Catalog phản ánh metadata được ingest. Xóa entity khỏi nguồn có thể khiến entity biến mất sau khi provider/location cập nhật, nhưng không thay thế quy trình decommission service, database hoặc API trong môi trường runtime.

### 7.4. Chuyển tiếp và xóa có kiểm soát

```mermaid
flowchart TD
    A["Phát hiện reference tới entity không tìm thấy"]
    B["Xác minh kind / namespace / name"]
    C{"Entity đích có nguồn hợp lệ?"}
    D["Bổ sung hoặc khôi phục entity target"]
    E["Sửa reference ở entity source"]
    F["Xóa relation lỗi thời khỏi metadata"]
    G["Refresh / đồng bộ Catalog"]
    H["Kiểm tra source relation và target inverse"]
    I["Đóng việc xử lý"]
    A --> B --> C
    C -->|"Có"| D
    C -->|"Không, target không thuộc Catalog"| E
    D --> G
    E --> G
    C -->|"Quan hệ không còn hợp lệ"| F
    F --> G
    G --> H --> I
```

Sơ đồ là quy trình quyết định ở mức vận hành. Trước khi xóa entity hoặc dependency thật, cần phối hợp với owner và quy trình thay đổi tương ứng.

## 8. Tự động phát hiện reference không được phân giải

### 8.1. Kiểm tra tĩnh trong repository

Một script hoặc CI job có thể:

1. Đọc các entity descriptor trong phạm vi repository/tổ chức.
2. Thu thập các reference từ field như owner, system, domain, dependsOn, providesApis, consumesApis, members, parent.
3. Tạo tập entity reference được khai báo.
4. So sánh tập reference đích với tập entity hiện có từ các nguồn chuẩn.
5. Báo cáo reference không có target hoặc target không đúng kind/namespace.

Kiểm tra tĩnh chỉ chính xác khi biết đầy đủ nguồn entity. Nếu Group/User được quản lý bởi identity provider và Resource đến từ provider hạ tầng, CI của một repository đơn lẻ không có đủ dữ liệu để kết luận target không tồn tại.

### 8.2. Kiểm tra sau ingestion

Một job hậu kiểm có thể truy vấn Catalog API để lấy entity và relation đã xử lý. Với từng targetRef, job kiểm tra target có thể được tìm thấy qua endpoint entity theo định danh hay không. Kết quả có thể phân loại:

- **Resolved:** target tồn tại và đúng reference.
- **Missing:** target không tìm thấy trong Catalog.
- **Wrong target:** cùng tên nhưng sai kind hoặc namespace.
- **Stale:** reference trỏ đến entity đã ngừng dùng.
- **Out of scope:** target nằm ngoài phạm vi Catalog theo thiết kế, nên nên dùng link/annotation thay thế.

Job nên tạo báo cáo và giao cho owner xử lý, không tự động xóa reference hoặc entity production.

### 8.3. Chính sách chất lượng metadata

Một tổ chức có thể quy định:

- Component production phải có owner tồn tại.
- Owner phải là Group/User hợp lệ theo mô hình tổ chức.
- System và Domain phải có target khi trường tương ứng được khai báo.
- API/Resource dependency phải trỏ đến entity được quản lý hoặc có ngoại lệ rõ ràng.
- Reference cũ phải được cập nhật trong thời hạn sau khi đổi tên/deprecate.
- Pull request thay đổi metadata phải được review bởi nhóm sở hữu hoặc platform team.

Các rule này nên phản ánh quy ước thực tế; không bắt buộc mọi Component phải có đầy đủ mọi relation nếu mô hình sản phẩm không cần chúng.

## 9. Tình huống thực tế và hướng xử lý

| Tình huống | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| Group chưa đồng bộ | Component có owner, Group không tìm thấy | Kiểm tra identity provider/entity provider hoặc bổ sung Group từ nguồn chuẩn |
| System chưa đăng ký | Component có spec.system, System không có trong Catalog | Đăng ký System descriptor hoặc sửa reference |
| API được khai báo nhưng chưa ingest | Component có providesApis, API không tìm thấy | Bổ sung API entity và xác minh definition |
| Database Resource bị đổi tên | Component vẫn phụ thuộc Resource cũ | Cập nhật dependsOn sang Resource mới sau khi xác minh migration |
| Sai namespace | Target cùng tên nhưng reference không resolve | Dùng entity reference đúng namespace |
| Provider loại bỏ kind | File có Group nhưng location chỉ cho phép Component/API | Điều chỉnh allow rules hoặc dùng provider phù hợp |
| Repository private | Provider/location không đọc được file đích | Cấp integration credential tối thiểu và kiểm tra log |
| Entity ngoài phạm vi quản lý | Reference trỏ tới hệ thống không đăng ký trong Catalog | Dùng link/annotation hoặc quản lý một Resource entity rõ ràng |
| Entity đã deprecate | Source vẫn trỏ tới target cũ | Chuyển reference và thực hiện cleanup sau khi kiểm chứng |

## 10. Bài thực hành: khắc phục owner và dependency bị thiếu

### Bối cảnh

Catalog đã có Component `orders-api` với metadata:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
spec:
  type: service
  lifecycle: production
  owner: group:default/orders
  system: system:default/fulfillment
  dependsOn:
    - resource:default/orders-db
```

Nhưng khi tìm trong Catalog, bạn chỉ thấy Component; Group `orders`, System `fulfillment` và Resource `orders-db` chưa được tìm thấy.

### Các bước thực hiện

1. Gọi Catalog API để lấy Component `orders-api`; ghi lại `spec.owner`, `spec.system`, `spec.dependsOn` và `relations`.
2. Gọi API theo entity reference của Group, System và Resource; xác định target nào thực sự chưa tồn tại.
3. Kiểm tra nguồn metadata chuẩn của từng target: Group từ hệ thống tổ chức, System từ repository platform, Resource từ repo hạ tầng hoặc provider.
4. Nếu target hợp lệ nhưng chưa ingest, đăng ký location hoặc cấu hình provider để Catalog đọc nguồn.
5. Nếu target đã đổi tên, cập nhật reference của Component theo định danh chuẩn.
6. Nếu dependency không còn tồn tại, xác nhận với owner rồi loại bỏ hoặc thay reference trong metadata nguồn.
7. Chờ/trigger refresh theo cơ chế đồng bộ; xác minh các target có thể truy vấn bằng API.
8. Mở Component và từng target; kiểm tra `ownedBy`/`ownerOf`, `partOf`/`hasPart`, `dependsOn`/`dependencyOf`.
9. Lưu lại nguyên nhân gốc và cách khắc phục để đưa vào checklist onboarding.

### Tiêu chí hoàn thành

- Xác định được chính xác reference nào bị treo.
- Phân biệt target chưa ingest với reference sai.
- Bổ sung/sửa nguồn metadata đúng, không tạo entity trùng.
- Catalog API tìm được target sau khi đồng bộ.
- Quan hệ từ source và chiều đối ứng trên target được xác minh.
- Không sửa trực tiếp database của Catalog để ép relation.
- Không để lại secret hoặc thông tin kết nối nhạy cảm trong descriptor.

### Câu hỏi tự kiểm tra

1. Vì sao một reference đúng cú pháp vẫn có thể trỏ tới entity chưa tồn tại?
2. Khi target API trả 404, những nguyên nhân nào cần được kiểm tra?
3. Vì sao không nên khai báo relation inverse thủ công để bù target còn thiếu?
4. Khi đổi tên Group, những Component nào cần được cập nhật?
5. Khi nào nên dùng metadata link thay vì tạo một entity reference?
6. Vì sao CI tĩnh trong một repository có thể không biết Group/User từ identity provider?

## 11. Nguyên tắc xử lý quan hệ tới entity chưa tồn tại

- Kiểm tra đầy đủ **kind, namespace và name** của target.
- Xác minh entity nguồn, entity đích và processing status độc lập.
- Đưa entity còn thiếu vào Catalog qua nguồn metadata có thẩm quyền hoặc sửa reference sai.
- Không tạo entity giả, không sửa trực tiếp Catalog database và không khai báo inverse thủ công để che lỗi.
- Khi đổi tên hoặc xóa entity, chuyển các reference trước rồi mới cleanup.
- Dùng Catalog API để xác minh target và relation ở hai phía.
- Tự động kiểm tra metadata khi số lượng entity lớn, nhưng giao kết quả cho owner xử lý.
- Chỉ tạo relation tới những entity có ý nghĩa trong mô hình Catalog; dùng link cho tài nguyên ngoài phạm vi quản lý.

## Tài liệu tham khảo

- [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/): khái niệm entity, reference và cách sử dụng Catalog.
- [Backstage — System Model](https://backstage.io/docs/features/software-catalog/system-model/): các kind và quan hệ giữa entity.
- [Backstage — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/): định dạng entity descriptor và cách khai báo reference.
- [Backstage — Catalog Architecture](https://backstage.io/docs/features/software-catalog/architecture/): ingestion, processing, stitching và lưu trữ.
- [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/): locations, providers và rule cấu hình nguồn dữ liệu.
- [Backstage — Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/): truy vấn entity và kiểm tra dữ liệu Catalog.
