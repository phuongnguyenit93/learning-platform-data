# Sử dụng quan hệ sở hữu để hiển thị trách nhiệm

## 1. Mục tiêu bài học

Một developer portal chỉ hữu ích khi người dùng biết **phần mềm nào đang tồn tại và ai chịu trách nhiệm về nó**. Khi một service gặp sự cố, có thay đổi API hoặc cần phê duyệt triển khai, kỹ sư phải tìm được đúng nhóm phụ trách mà không cần dò nhiều repository, danh sách nhân sự hay kênh trao đổi.

Trong Backstage, Software Catalog mô tả trách nhiệm bằng metadata ownership. Một entity như Component, API, Resource hoặc System có thể khai báo trường `spec.owner` trỏ tới User hoặc Group. Catalog xử lý tham chiếu này thành quan hệ `ownedBy`; từ entity owner có thể khám phá các entity mà người dùng hoặc nhóm sở hữu qua quan hệ `ownerOf`.

Bài học thuộc chương **Tổ chức và danh tính** của module **DEVOPS_BACKSTAGE**. Nội dung tập trung vào cách dùng quan hệ sở hữu để hiển thị trách nhiệm trong Catalog, lọc phần mềm theo owner và kết nối metadata với danh tính tổ chức. Sau bài này, bạn có thể:

- Giải thích vai trò của `spec.owner` trong mô hình Catalog.
- Phân biệt entity User, Group và owner của một Component.
- Khai báo ownership bằng entity reference đúng kind, namespace và name.
- Đọc quan hệ `ownedBy` và `ownerOf` từ hai phía.
- Hiển thị owner trên trang entity và tìm các component do một nhóm quản lý.
- Dùng ownership trong Software Templates để tạo metadata nhất quán.
- Phân biệt trách nhiệm sở hữu trong Catalog với quyền truy cập và quyền thực thi.

## 2. Vì sao cần hiển thị trách nhiệm sở hữu?

### 2.1. Những câu hỏi thường gặp

Khi tổ chức có hàng trăm service, người phát triển thường cần trả lời:

- Service `payments-api` do nhóm nào phát triển và vận hành?
- Ai cần được thông báo khi API thay đổi?
- Nhóm Payments hiện sở hữu những Component nào?
- Một Resource database có owner nào để phối hợp bảo trì?
- Service nào chưa có owner rõ ràng?
- Template tạo service mới có thể yêu cầu người dùng chọn đúng owner ngay từ đầu không?

Nếu metadata ownership được khai báo và duy trì, Catalog có thể hiển thị câu trả lời trên trang entity, cung cấp liên kết đến trang Group/User và hỗ trợ lọc theo owner. Điều này giảm thời gian tìm đầu mối, giúp onboarding và xử lý sự cố có trách nhiệm rõ ràng.

### 2.2. Ownership là metadata có thể khám phá

Ownership trong Catalog biểu thị **đơn vị hoặc cá nhân chịu trách nhiệm đối với entity**. Nó là thông tin quản trị gắn với phần mềm, không phải bản ghi cấp quyền truy cập.

Ví dụ:

| Entity | Owner phù hợp | Lý do |
| --- | --- | --- |
| Component `payments-api` | Group `payments` | Nhóm duy trì service lâu dài |
| API `payments-api` | Group `payments` | Nhóm quản lý hợp đồng và thay đổi API |
| Resource `payments-db` | Group `payments-platform` hoặc nhóm DBA | Đơn vị chịu trách nhiệm tài nguyên |
| Tool thử nghiệm của một cá nhân | User cụ thể | Trách nhiệm thực sự thuộc một người |
| System `checkout` | Group `checkout` | Nhóm điều phối toàn hệ thống |

Với service production, Group thường là owner bền vững hơn một User cụ thể vì nhân sự có thể thay đổi. Owner là User vẫn hữu ích khi tài sản thực sự do một cá nhân quản lý, chẳng hạn prototype hoặc công cụ cá nhân.

### 2.3. Giá trị trong developer portal

```mermaid
flowchart LR
    C["Catalog Component<br/>payments-api"]
    O["Owner: Group payments"]
    G["Trang Group<br/>Payments Team"]
    L["Danh sách entity<br/>Group sở hữu"]
    A["API / Resource / System<br/>liên quan"]
    C -->|"ownedBy"| O
    O --> G
    G -->|"ownerOf"| L
    C --> A
```

Từ trang Component, người dùng có thể tìm owner. Từ trang Group, người dùng có thể khám phá các entity mà nhóm chịu trách nhiệm. Khi kết hợp với quan hệ System, API và Resource, thông tin owner tạo ra đường đi rõ ràng từ service đến đầu mối phụ trách và các phần liên quan.

## 3. Mô hình User, Group và Owner

### 3.1. User entity

User đại diện cho một người trong tổ chức. Descriptor có thể chứa tên hiển thị, email, ảnh và các Group mà người đó là thành viên.

```yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: linh
  description: Kỹ sư phát triển dịch vụ thanh toán
spec:
  profile:
    displayName: Linh Nguyen
    email: linh@example.com
  memberOf:
    - payments
```

Trong ví dụ, User có entity reference:

```text
user:default/linh
```

`memberOf` khai báo các Group mà User thuộc về. Group tương ứng cũng cần được ingest để Catalog có thể xử lý quan hệ thành viên. Các trường hồ sơ giúp giao diện hiển thị thông tin người phụ trách; chỉ đưa dữ liệu cá nhân mà tổ chức cho phép công bố trong portal.

### 3.2. Group entity

Group đại diện cho một nhóm, team hoặc đơn vị trong tổ chức. Ví dụ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
  description: Nhóm phát triển và vận hành dịch vụ thanh toán
spec:
  type: team
  profile:
    displayName: Payments Team
    email: payments@example.com
  parent: engineering
  children: []
  members:
    - linh
```

Entity reference của Group là:

```text
group:default/payments
```

Group có thể chứa User và Group con. `parent`, `children` và `members` giúp mô tả cấu trúc tổ chức. Ví dụ này dùng short reference trong cùng namespace mặc định; khi mô hình có nhiều namespace, hãy dùng reference đầy đủ để tránh nhầm lẫn.

### 3.3. Owner trên entity phần mềm

Trường `spec.owner` tham chiếu đến User hoặc Group chịu trách nhiệm. Ví dụ Component:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: API xử lý thanh toán
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
```

Trong ví dụ, owner là Group `payments`. Entity reference `group:default/payments` phải trỏ đến entity Group được Catalog nhận diện. Nếu Group chưa được ingest hoặc reference sai, giao diện có thể không điều hướng được tới trang owner và quan hệ không được hoàn thiện như mong đợi.

`spec.owner` không phải chuỗi tên hiển thị tự do. Hãy dùng entity reference có kind và namespace rõ ràng để Catalog biết owner là User hay Group nào.

### 3.4. Group ownership hay User ownership?

| Tiêu chí | Group owner | User owner |
| --- | --- | --- |
| Trách nhiệm lâu dài | Phù hợp với service và tài sản production | Có thể thay đổi khi cá nhân chuyển nhóm/nghỉ việc |
| Điều phối công việc | Đại diện cho cả team | Chỉ ra một đầu mối cá nhân |
| On-call và vận hành | Thường gắn với nhóm trực | Phù hợp khi trách nhiệm thực sự cá nhân |
| Thay đổi nhân sự | Cập nhật thành viên Group | Có thể cần đổi owner của nhiều entity |
| Khuyến nghị | Mặc định phù hợp với phần mềm do team quản lý | Dùng khi có lý do rõ ràng |

Không nên chọn owner chỉ vì người tạo repository là người đầu tiên xuất hiện trong hệ thống. Owner phải phản ánh nhóm hoặc cá nhân có trách nhiệm thực tế với vòng đời của entity.

## 4. Quan hệ ownership trong Catalog graph

### 4.1. `ownedBy` và `ownerOf`

Khi Component khai báo:

```yaml
spec:
  owner: group:default/payments
```

Catalog có thể biểu diễn quan hệ:

```text
component:default/payments-api
    -- ownedBy -->
group:default/payments
```

Từ phía Group, quan hệ đối ứng là:

```text
group:default/payments
    -- ownerOf -->
component:default/payments-api
```

Hai relation là hai góc nhìn của cùng một quan hệ ownership:

| Entity đang xem | Relation | Target |
| --- | --- | --- |
| Component `payments-api` | `ownedBy` | Group `payments` |
| Group `payments` | `ownerOf` | Component `payments-api` |

Thông thường, người khai báo chỉ cần đặt `spec.owner` trên entity nguồn. Catalog xử lý và xây dựng relation tương ứng; không thêm một field `ownerOf` tùy ý vào Group để mô phỏng chiều ngược.

### 4.2. Ownership cùng các quan hệ khác

Một entity có thể vừa thuộc một owner, vừa thuộc System, cung cấp API và phụ thuộc Resource:

```mermaid
flowchart TB
    G["Group: payments"]
    S["System: checkout"]
    C["Component: payments-api"]
    A["API: payments-api"]
    R["Resource: payments-db"]

    C -->|"ownedBy"| G
    C -->|"partOf"| S
    C -->|"providesApi"| A
    C -->|"dependsOn"| R
```

Các quan hệ này trả lời các câu hỏi khác nhau:

- `ownedBy`: ai chịu trách nhiệm?
- `partOf`: Component thuộc System nào?
- `providesApi`: Component cung cấp API nào?
- `dependsOn`: Component phụ thuộc Resource hoặc entity nào?

Không nên dùng quan hệ `partOf` thay cho ownership. Một Component có thể là một phần của System nhưng owner của Component và owner của System có thể khác nhau.

### 4.3. Điều kiện để quan hệ ownership được phân giải

Để ownership hoạt động tốt:

1. Entity nguồn có `spec.owner` hợp lệ.
2. Reference có đúng kind, namespace và name.
3. Entity User/Group đích đã được đưa vào Catalog.
4. Nguồn dữ liệu của User/Group có thể đồng bộ và processing thành công.
5. Entity nguồn được refresh sau khi metadata thay đổi.

Nếu thiếu Group hoặc User đích, reference không tự tạo ra entity. Hãy kiểm tra cả descriptor và Catalog API trước khi kết luận lỗi thuộc giao diện.

## 5. Hiển thị owner trên giao diện Catalog

### 5.1. Trang chi tiết Component

Khi entity có owner hợp lệ, trang chi tiết Catalog có thể hiển thị trường Owner cùng các metadata như mô tả, lifecycle, loại Component, tags và liên kết. Trong cấu hình giao diện Catalog phổ biến, thông tin này thường nằm trong khu vực About/Overview.

Người dùng có thể:

1. Mở **Catalog**.
2. Tìm Component `payments-api`.
3. Mở trang chi tiết entity.
4. Quan sát trường **Owner**.
5. Chọn liên kết owner để mở trang Group `payments`.
6. Từ trang Group, xem các entity do Group sở hữu nếu trang entity và các card quan hệ tương ứng được cấu hình.

Vị trí, tên card và bố cục cụ thể phụ thuộc phiên bản frontend và cấu hình entity page của app. Nếu portal dùng trang entity tùy chỉnh, nhóm phát triển cần đảm bảo phần About/ownership vẫn được đưa vào layout.

### 5.2. Hiển thị trên trang Group

Trang Group giúp người dùng hiểu nhóm là ai và đang chịu trách nhiệm cho những phần mềm nào. Một trang Group có thể cung cấp:

- Tên hiển thị và mô tả nhóm.
- Email hoặc liên kết liên hệ đã được tổ chức phê duyệt.
- Danh sách thành viên.
- Group cha/con.
- Danh sách entity có relation `ownerOf`.
- Liên kết tới System, Component, API hoặc Resource liên quan.

Khi một nhóm sở hữu nhiều Component, trang Group là điểm vào để xem phạm vi trách nhiệm của nhóm. Nếu entity không xuất hiện trong danh sách, kiểm tra relation `ownerOf` từ Group và `ownedBy` từ Component.

### 5.3. Tùy chỉnh trang entity

Backstage cho phép app lắp ghép các card và tab cho entity page. Với frontend plugin Catalog truyền thống, một card About có thể được đưa vào Overview để hiển thị metadata chung, trong đó có Owner. Ví dụ minh họa trong cấu hình entity page:

```tsx
import { EntityAboutCard } from '@backstage/plugin-catalog';
import Grid from '@material-ui/core/Grid';

const overviewContent = (
  <Grid container spacing={3} alignItems="stretch">
    <Grid item xs={12} md={6}>
      <EntityAboutCard variant="gridItem" />
    </Grid>
  </Grid>
);
```

Đây là ví dụ cho cách tổ chức trang theo API frontend plugin tương ứng; imports, route composition và extension API có thể khác giữa các thế hệ frontend system. Nếu dự án sử dụng frontend system mới, hãy lắp extension/card tương đương theo phiên bản đang dùng. Mục tiêu của phần UI là hiển thị owner từ entity metadata và cho phép người dùng điều hướng đến entity owner.

Không hard-code tên nhóm như `Payments Team` trong React component. Lấy owner từ Catalog entity giúp thông tin hiển thị nhất quán khi ownership thay đổi.

## 6. Tìm kiếm và lọc phần mềm theo owner

### 6.1. Lọc trên Catalog UI

Trang Catalog thường cung cấp bộ lọc theo owner để người dùng thu hẹp danh sách Component. Người dùng có thể chọn Group `payments` để xem những entity thuộc trách nhiệm của nhóm.

Luồng thao tác:

1. Mở Catalog.
2. Chọn loại entity cần xem, ví dụ Component.
3. Mở bộ lọc Owner.
4. Chọn Group `payments`.
5. Kiểm tra danh sách kết quả và mở một Component để xác minh owner.

Tên và vị trí bộ lọc phụ thuộc phiên bản UI và cách cấu hình trang Catalog. Điều quan trọng là bộ lọc dựa trên metadata ownership đã được ingest, không phải dựa vào chuỗi tên nhóm được hard-code.

### 6.2. Truy vấn bằng Catalog API

Có thể lọc entity theo trường `spec.owner`. Ví dụ:

```http
GET /api/catalog/entities?filter=kind=component&filter=spec.owner=group:default/payments
```

Ví dụ với backend local:

```bash
curl -s "http://localhost:7007/api/catalog/entities?filter=kind=component&filter=spec.owner=group:default/payments"
```

Truy vấn trả về các entity phù hợp với kind và owner filter. Nếu cần kiểm tra ownership đã được Catalog xử lý thành relation, hãy đọc thêm `relations` trong entity response; lọc theo `spec.owner` và kiểm tra relation là hai bước xác minh bổ sung cho nhau.

### 6.3. Truy vấn Group và danh sách entity sở hữu

Lấy Group theo định danh:

```bash
curl -s http://localhost:7007/api/catalog/entities/by-name/group/default/payments
```

Trong response, kiểm tra `relations` có relation `ownerOf` trỏ tới các Component mong đợi hay không. Sau đó lấy một Component cụ thể và xác nhận relation `ownedBy` trỏ về Group.

Ví dụ cấu trúc relation rút gọn:

```json
{
  "type": "ownerOf",
  "targetRef": "component:default/payments-api"
}
```

Response là dữ liệu minh họa; số lượng entity và các relation thực tế phụ thuộc metadata được ingest.

## 7. Kết nối ownership với User identity

### 7.1. User trong Catalog và người đăng nhập

Cần phân biệt hai khái niệm:

- **User entity:** bản ghi metadata trong Software Catalog, ví dụ `user:default/linh`.
- **Identity đã đăng nhập:** danh tính mà Backstage xác định từ authentication provider và resolver.

Hai khái niệm cần được ánh xạ phù hợp để portal biết người dùng hiện tại tương ứng với User entity nào và những Group nào người đó thuộc về. Nếu User trong Catalog có tên khác với entity reference do sign-in resolver trả về, các chức năng phụ thuộc ownership/identity có thể không hoạt động như mong đợi.

### 7.2. Liên kết User với Group

Một Group có thể khai báo thành viên:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
spec:
  type: team
  children: []
  members:
    - user:default/linh
```

Hoặc User khai báo nhóm mà họ thuộc về:

```yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: linh
spec:
  profile:
    displayName: Linh Nguyen
  memberOf:
    - payments
```

Chọn một nguồn dữ liệu có thẩm quyền và cấu hình provider/processor phù hợp để tránh khai báo mâu thuẫn ở nhiều nơi. Group/User từ hệ thống tổ chức hoặc identity provider thường cần được đồng bộ vào Catalog thay vì cập nhật thủ công ở từng repository.

### 7.3. Ownership và quyền truy cập

`spec.owner` không tự động cấp quyền đọc, ghi, deploy hoặc xem dữ liệu nhạy cảm. Đây là metadata trách nhiệm. Backstage authentication xác định danh tính; permission framework/policy và quyền ở hệ thống đích quyết định người dùng được phép làm gì.

Ví dụ:

- Group `payments` sở hữu `payments-api`.
- Thành viên Group có thể được liên kết với User entity trong Catalog.
- Một thành viên không mặc nhiên được cấp quyền production chỉ vì thuộc Group.
- Quyền chạy template, xem secret hoặc triển khai vẫn phải được kiểm soát bởi backend permission policy và công cụ CI/CD/cloud.

Không dùng danh sách `members` hoặc `spec.owner` như cơ chế authorization thay thế. Hãy cấu hình quyền riêng cho hành động nhạy cảm.

## 8. Dùng Software Templates để thu thập owner đúng ngay từ đầu

Một nguyên nhân phổ biến khiến Catalog thiếu owner là template tạo repository không yêu cầu người dùng chọn nhóm chịu trách nhiệm. Software Templates có thể yêu cầu owner khi khởi tạo Component.

Ví dụ fragment của Scaffolder template:

```yaml
parameters:
  - title: Thông tin service
    required:
      - name
      - owner
    properties:
      name:
        title: Tên service
        type: string
      owner:
        title: Nhóm chịu trách nhiệm
        type: string
        ui:field: OwnerPicker
        ui:options:
          allowedKinds:
            - Group
```

`OwnerPicker` giúp người dùng chọn owner từ Catalog thay vì tự nhập chuỗi. Trong template hoàn chỉnh, tham số này được đưa vào descriptor sinh ra:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ parameters.name }}
spec:
  type: service
  lifecycle: experimental
  owner: ${{ parameters.owner }}
```

Ví dụ chỉ minh họa phần schema và descriptor; template thực tế cần khai báo đầy đủ `apiVersion`, `kind`, `metadata`, `spec`, các bước tạo repository và đăng ký entity. Sau khi Scaffolder tạo repository, Catalog cần ingest `catalog-info.yaml` để Component xuất hiện với owner được chọn.

Lợi ích:

- Giảm lỗi gõ sai entity reference.
- Đảm bảo service mới có owner ngay từ đầu.
- Thống nhất cách đặt owner trên repository.
- Hỗ trợ onboarding theo team và System.
- Tạo nền tảng cho dashboard ownership và quy trình vận hành.

## 9. Duy trì chất lượng ownership

### 9.1. Quy ước metadata

Tổ chức nên xác định các quy ước dễ kiểm tra:

- Component production phải có owner.
- Owner phải tham chiếu tới User hoặc Group hợp lệ.
- Ưu tiên Group cho service do team quản lý.
- Group cần có tên hiển thị và kênh liên hệ được phê duyệt.
- Thành viên Group cần được đồng bộ từ nguồn có thẩm quyền.
- Thay đổi owner phải đi cùng quy trình review metadata.
- Repository hoặc service chuyển nhóm phải cập nhật `spec.owner`.
- Entity đã ngừng sử dụng cần chuyển giao hoặc xóa ownership theo quy trình decommission.

### 9.2. Phát hiện entity thiếu owner

Có thể dùng Catalog API để tìm các entity Component thiếu trường owner, sau đó giao cho nhóm platform hoặc owner nguồn dữ liệu xử lý. Ví dụ lọc entity Component:

```http
GET /api/catalog/entities?filter=kind=component
```

Client/job hậu kiểm có thể duyệt danh sách trả về và phân loại entity có `spec.owner` rỗng hoặc thiếu, sau đó tạo báo cáo. Không nên tự gán tất cả entity thiếu owner cho một Group mặc định vì điều đó làm sai lệch trách nhiệm.

Có thể mở rộng kiểm tra:

- Owner reference có đúng kind và namespace không?
- Owner entity có tồn tại trong Catalog không?
- Owner là Group có thông tin liên hệ và thành viên không?
- Entity có owner nhưng Group không có relation `ownerOf` mong đợi không?
- Repository đã chuyển team nhưng metadata còn owner cũ không?

### 9.3. Quy trình chuyển giao ownership

Khi service chuyển từ Group `payments` sang Group `checkout`:

1. Xác nhận nhóm mới chấp nhận trách nhiệm.
2. Đảm bảo Group `checkout` tồn tại trong Catalog.
3. Cập nhật `spec.owner` trong nguồn metadata có thẩm quyền.
4. Review và merge thay đổi.
5. Chờ Catalog refresh/processing.
6. Kiểm tra Component có `ownedBy` trỏ tới Group mới.
7. Kiểm tra Group cũ không còn `ownerOf` Component đó.
8. Cập nhật runbook, on-call và quyền hệ thống ngoài theo quy trình tổ chức.

Catalog phản ánh ownership metadata sau khi đồng bộ; các hệ thống phân quyền, CI/CD và on-call có thể cần quy trình cập nhật riêng.

## 10. Troubleshooting ownership

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Owner trống trên trang Component | Thiếu `spec.owner` hoặc entity chưa refresh | Kiểm tra descriptor và Catalog API |
| Owner hiển thị nhưng không mở được trang Group | Group chưa ingest hoặc reference sai | Truy vấn `group:namespace/name` |
| Component không xuất hiện khi lọc theo Group | Owner filter khác metadata thực tế | Kiểm tra `spec.owner` và namespace |
| Group không liệt kê Component | Relation `ownerOf` chưa được xử lý hoặc Group/source chưa cập nhật | Kiểm tra relations ở cả hai entity |
| User đăng nhập nhưng không liên kết đúng User entity | Resolver và Catalog User reference không khớp | Kiểm tra sign-in resolver và entity reference |
| User không xuất hiện trong Group | Group/User membership metadata không đồng bộ | Kiểm tra `members`, `memberOf` và provider |
| Người dùng tưởng owner có quyền deploy | Nhầm ownership với authorization | Kiểm tra permission policy và quyền CI/CD |
| Service chuyển team nhưng vẫn hiện owner cũ | Repository metadata chưa cập nhật hoặc Catalog chưa refresh | Kiểm tra nguồn có thẩm quyền và thời điểm đồng bộ |
| Template sinh owner sai | Người dùng nhập tay hoặc OwnerPicker không giới hạn loại entity | Kiểm tra template parameter và `allowedKinds` |

Quy trình điều tra nên bắt đầu từ metadata nguồn, sau đó kiểm tra User/Group entity, Catalog relations, API response và cuối cùng là giao diện. Nếu API trả đúng owner nhưng UI không hiển thị, kiểm tra cấu hình entity page và component frontend.

## 11. Bài thực hành: hiển thị trách nhiệm của nhóm Payments

### Bối cảnh

Nhóm platform muốn trang Catalog hiển thị rõ ai chịu trách nhiệm về service thanh toán. Group `payments` quản lý Component `payments-api` và API `payments-api`; User `linh` là thành viên của Group.

### Các bước thực hiện

1. Tạo hoặc đồng bộ User entity `user:default/linh`.
2. Tạo hoặc đồng bộ Group entity `group:default/payments` và thêm User `linh` làm thành viên.
3. Tạo Component `payments-api` với `spec.owner: group:default/payments`.
4. Đưa các descriptor vào Catalog qua location/provider phù hợp.
5. Mở Component trên Catalog UI và xác nhận Owner hiển thị là Payments Team.
6. Chọn liên kết Owner để mở Group page.
7. Kiểm tra Group page hiển thị thông tin nhóm, thành viên và các entity sở hữu.
8. Gọi Catalog API lấy Component; xác minh relation `ownedBy`.
9. Gọi Catalog API lấy Group; xác minh relation `ownerOf`.
10. Thử lọc Component theo owner Group `payments`.
11. Tạo fragment Software Template có `OwnerPicker`, giới hạn chọn Group và sinh `spec.owner`.
12. Thay owner sang Group khác theo quy trình review, sau đó xác minh giao diện cập nhật sau refresh.

### Tiêu chí hoàn thành

- User và Group entity có entity reference hợp lệ.
- Component có `spec.owner` trỏ tới Group đúng.
- Trang Component hiển thị owner rõ ràng và điều hướng được tới Group.
- Trang Group cho phép khám phá các entity mà nhóm sở hữu.
- Catalog API trả relation `ownedBy` và `ownerOf` đúng target.
- Có thể lọc Component theo owner.
- Template thu thập owner từ Catalog và sinh metadata phù hợp.
- Người học phân biệt ownership metadata với quyền truy cập thực tế.

### Câu hỏi tự kiểm tra

1. Vì sao service production thường nên có Group owner?
2. `spec.owner` cần chứa loại giá trị nào?
3. `ownedBy` và `ownerOf` khác nhau ở góc nhìn nào?
4. Vì sao Group owner phải tồn tại trong Catalog?
5. Làm thế nào để tìm Component do một Group quản lý?
6. Vì sao `spec.owner` không tự cấp quyền deploy?
7. OwnerPicker giúp cải thiện chất lượng metadata như thế nào?

## 12. Nguyên tắc hiển thị trách nhiệm trong Backstage

- Khai báo `spec.owner` trên entity theo trách nhiệm thực tế.
- Ưu tiên Group cho service và tài sản do team vận hành; dùng User khi trách nhiệm thực sự thuộc cá nhân.
- Đồng bộ User/Group từ nguồn danh tính có thẩm quyền.
- Đảm bảo owner reference phân giải được và Catalog tạo relation đúng.
- Hiển thị owner trên trang entity, liên kết tới Group/User và hỗ trợ lọc theo owner.
- Dùng Software Templates để thu thập owner khi khởi tạo repository.
- Kiểm tra ownership ở cả Component và Group qua Catalog API.
- Duy trì metadata khi đổi nhóm hoặc decommission service.
- Dùng authentication, permission policy và quyền hệ thống đích để kiểm soát truy cập; không dùng ownership làm cơ chế cấp quyền.

## Tài liệu tham khảo

- [Backstage — Software Catalog System Model](https://backstage.io/docs/features/software-catalog/system-model/): mô hình entity, User, Group, ownership và relation.
- [Backstage — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/): khai báo entity và trường owner.
- [Backstage — Catalog Concepts](https://backstage.io/docs/features/software-catalog/): cách Catalog xử lý và hiển thị entity.
- [Backstage — Authentication](https://backstage.io/docs/auth/): xác thực và liên kết danh tính người dùng.
- [Backstage — Scaffolder](https://backstage.io/docs/features/software-templates/): tạo project và thu thập metadata qua template.
