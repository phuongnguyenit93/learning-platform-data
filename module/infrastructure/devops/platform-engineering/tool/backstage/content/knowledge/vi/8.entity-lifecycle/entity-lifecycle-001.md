# Theo dõi entity từ nguồn gốc đến dữ liệu được công bố trong Catalog

## 1. Mục tiêu bài học

Trong module **DEVOPS_BACKSTAGE**, Backstage xây dựng cổng thông tin lập trình viên bằng cách kết hợp **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** thành trải nghiệm tự phục vụ. Catalog chỉ thực sự hữu ích khi người dùng biết một entity đến từ đâu, ai chịu trách nhiệm, dữ liệu được xử lý ra sao và trạng thái hiển thị có phản ánh nguồn hiện tại hay không.

Một entity không xuất hiện trong Catalog chỉ vì nhóm đã tạo file YAML. Entity phải đi qua quy trình đăng ký nguồn, phát hiện, xử lý, kiểm tra, liên kết quan hệ và lưu trữ. Sau đó Catalog tiếp tục làm mới dữ liệu khi nguồn thay đổi và xử lý khi nguồn bị gỡ bỏ.

Bài học thuộc chương **Vòng đời entity**, tập trung vào hành trình:

**Nguồn gốc → đăng ký/phát hiện → ingestion → processing → validation → stitching/relations → lưu Catalog → hiển thị và refresh.**

Sau bài này, người học có thể:

- Phân biệt entity descriptor, location, entity provider và entity đã được Catalog lưu.
- Mô tả các giai đoạn chính trong vòng đời entity.
- Giải thích vai trò của processor, policy, relation và Catalog refresh.
- Theo dõi thay đổi, lỗi xử lý, orphan entity và việc gỡ bỏ entity.
- Chẩn đoán tình trạng dữ liệu không đồng bộ giữa repository và giao diện Catalog.

## 2. Entity là gì và đâu là nguồn dữ liệu gốc?

**Entity** là đơn vị dữ liệu có cấu trúc trong Software Catalog. Các kind thường gặp gồm:

- **Component:** service, website, worker, thư viện hoặc thành phần phần mềm.
- **API:** hợp đồng giao tiếp được cung cấp hoặc tiêu thụ.
- **Resource:** database, queue, bucket hoặc tài nguyên hạ tầng.
- **System:** tập hợp các entity cùng phục vụ một sản phẩm/năng lực.
- **Domain:** phạm vi nghiệp vụ lớn.
- **Group/User:** thông tin tổ chức và người sở hữu.

Một entity thường được mô tả bằng YAML hoặc JSON theo descriptor format của Backstage. Ví dụ file `catalog-info.yaml` trong repository:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  namespace: commerce
  title: Orders API
  description: API tiếp nhận và quản lý vòng đời đơn hàng
  annotations:
    github.com/project-slug: acme/orders-api
spec:
  type: service
  lifecycle: production
  owner: group:commerce/orders-team
  system: system:commerce/commerce-platform
~~~

File này là **nguồn khai báo** do nhóm phát triển hoặc hệ thống quản lý nguồn sở hữu. Catalog backend đọc descriptor và xử lý nó để tạo dữ liệu Catalog. Dữ liệu hiển thị trong Catalog có thể bao gồm các trường được chuẩn hóa, quan hệ đã được tính toán và metadata do backend quản lý.

Vì vậy cần phân biệt:

| Khái niệm | Ý nghĩa |
| --- | --- |
| Descriptor/source | Nội dung do repository hoặc nguồn dữ liệu khai báo |
| Location | Địa chỉ hoặc nguồn mà Catalog dùng để đọc/phát hiện descriptor |
| Entity provider | Thành phần phát hiện/đồng bộ entity từ hệ thống bên ngoài |
| Catalog processing | Quy trình backend xử lý và kiểm tra entity |
| Catalog entity | Entity đã được xử lý và lưu trong Catalog |
| Entity relation | Quan hệ được xác định từ các reference giữa entity |

Một descriptor có thể hợp lệ về cú pháp nhưng chưa được đăng ký; một location đã đăng ký có thể chứa descriptor không hợp lệ; một entity được ingest có thể vẫn có lỗi hoặc thiếu quan hệ. Theo dõi vòng đời giúp xác định chính xác trạng thái của từng trường hợp.

## 3. Bức tranh tổng thể của vòng đời entity

~~~mermaid
flowchart TD
  Repo["Repository / nguồn dữ liệu"]
  Register["Đăng ký Location<br/>hoặc cấu hình Provider"]
  Discover["Phát hiện entity và nguồn"]
  Read["Đọc descriptor<br/>YAML / JSON"]
  Process["Catalog processors<br/>đọc, chuẩn hóa, làm giàu"]
  Validate["Schema validation<br/>và entity policies"]
  Stitch["Stitching<br/>chuẩn hóa entity, relation, metadata"]
  Persist["Lưu entity và trạng thái<br/>trong Catalog database"]
  Publish["Catalog API / UI<br/>theo quyền truy cập"]
  Refresh["Refresh / đồng bộ lại"]
  Change["Nguồn thay đổi"]
  Remove["Nguồn bị gỡ / entity bị loại bỏ"]
  Error["Processing errors<br/>và trạng thái lỗi"]
  Repo --> Register --> Discover --> Read --> Process --> Validate --> Stitch --> Persist --> Publish
  Persist --> Refresh
  Refresh --> Discover
  Repo --> Change --> Refresh
  Register --> Remove
  Read -. lỗi .-> Error
  Process -. lỗi .-> Error
  Validate -. từ chối .-> Error
~~~

Sơ đồ thể hiện các trách nhiệm chính, không phải cam kết thứ tự gọi hook nội bộ giống nhau ở mọi phiên bản Backstage. Catalog backend có cơ chế refresh và xử lý entity theo pipeline của phiên bản đang chạy; khi phát triển plugin hoặc processor, hãy dùng API đúng phiên bản.

Có thể chia vòng đời thành sáu giai đoạn:

1. **Khai báo và sở hữu nguồn:** descriptor nằm trong repository hoặc dữ liệu được quản lý bởi hệ thống bên ngoài.
2. **Đăng ký/phát hiện:** Catalog biết cần đọc nguồn nào thông qua location hoặc provider.
3. **Xử lý và kiểm tra:** parser, processors, schema và policies tham gia xử lý entity.
4. **Stitching và persistence:** Catalog hoàn thiện metadata/relations và lưu entity.
5. **Công bố:** người dùng và plugin đọc entity qua Catalog API/UI theo quyền được cấp.
6. **Duy trì vòng đời:** refresh khi nguồn thay đổi, xử lý lỗi, orphan hoặc gỡ bỏ entity.

## 4. Giai đoạn 1 — Khai báo và quản lý nguồn gốc

### 4.1. Descriptor nằm cạnh mã nguồn

Một quy ước phổ biến là đặt `catalog-info.yaml` tại root repository của Component:

~~~text
orders-api/
├── catalog-info.yaml
├── package.json
├── src/
└── docs/
    ├── mkdocs.yml
    └── index.md
~~~

Lợi ích:

- Metadata thay đổi cùng mã nguồn và được review qua pull request.
- Team owner có thể cập nhật owner, mô tả, tags, annotations và quan hệ.
- Catalog có thể đọc descriptor từ repository theo location/provider đã cấu hình.
- Software Templates có thể tạo sẵn descriptor theo quy ước tổ chức.

Descriptor cần có owner và metadata theo quy ước của tổ chức. Không nên nhúng token, mật khẩu, private key hoặc thông tin vận hành nhạy cảm vào file vì nội dung có thể được lưu trong Git và hiển thị qua Catalog.

### 4.2. Đăng ký Location

**Location** mô tả nguồn chứa một hoặc nhiều descriptor mà Catalog cần đọc. Có thể đăng ký một URL trỏ trực tiếp tới file, hoặc một location dạng repository/directory theo khả năng và cấu hình của backend.

Ví dụ cấu hình location URL:

~~~yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/orders-api/blob/main/catalog-info.yaml
      rules:
        - allow: [Component]
~~~

Đây là ví dụ minh họa. Cấu hình location thực tế phụ thuộc SCM integration, backend permissions, loại location và chính sách Catalog của tổ chức. Không mở rộng allow rule quá mức; chỉ cho phép kind cần thiết từ nguồn tin cậy.

Có thể đăng ký location thông qua giao diện Import của Backstage hoặc API/quy trình tự động hóa do tổ chức thiết lập. Việc đăng ký cho Catalog biết nguồn cần đọc; nó không tự bảo đảm mọi descriptor trong nguồn đều hợp lệ.

### 4.3. Entity Provider

Với hệ thống lớn, đăng ký từng repository thủ công không đủ thuận tiện. **Entity provider** có thể khám phá hoặc đồng bộ entity từ một nguồn bên ngoài, ví dụ:

- SCM provider quét tổ chức/repository để tìm descriptor.
- CMDB hoặc service registry cung cấp danh sách service.
- Nguồn identity đồng bộ Group và User.
- Nền tảng nội bộ phát hiện workload/resource và chuyển metadata sang Catalog.

Provider quản lý tập entity mà nó sở hữu và phát ra thay đổi theo cơ chế của Catalog. Cần xác định rõ provider nào là nguồn sự thật và cách provider biểu diễn việc thêm, cập nhật, loại bỏ entity.

### 4.4. Location và Provider khác nhau

| Tiêu chí | Location | Entity Provider |
| --- | --- | --- |
| Mục tiêu | Khai báo một nguồn cụ thể để Catalog đọc | Tự động phát hiện/đồng bộ entity từ nguồn bên ngoài |
| Phạm vi | Có thể là một descriptor hoặc nguồn chứa nhiều descriptor | Thường quản lý một tập entity theo chu kỳ hoặc sự kiện |
| Cách dùng | Import một repository/file, khai báo location | Đồng bộ tổ chức Git, CMDB, identity source |
| Vòng đời | Được đăng ký và có thể được unregister | Provider phát ra các thay đổi theo quyền sở hữu |

Không nên tạo location thủ công cho từng entity nếu provider đã quản lý cùng nguồn, trừ khi có chủ đích rõ. Một entity có nhiều nguồn quản lý có thể gây xung đột ownership hoặc khó hiểu khi gỡ bỏ.

## 5. Giai đoạn 2 — Ingestion và phát hiện entity

Sau khi nguồn được đăng ký hoặc provider phát hiện, Catalog bắt đầu đọc descriptor.

Ở bước này cần phân biệt:

- **Nguồn có thể truy cập:** backend có quyền đọc repository/URL/API.
- **Descriptor được phát hiện:** Catalog biết file hoặc record cần xử lý.
- **Entity được parse:** dữ liệu YAML/JSON được chuyển thành cấu trúc entity.
- **Entity có thể xử lý:** dữ liệu đủ thông tin để chuyển qua các bước tiếp theo.

Các vấn đề thường gặp:

| Vấn đề | Dấu hiệu | Hướng xử lý |
| --- | --- | --- |
| URL sai hoặc file không tồn tại | Backend không đọc được descriptor | Kiểm tra target, branch, path và quyền truy cập |
| Repository private | Local mở được nhưng backend không truy cập được | Cấu hình credential/service integration phía backend |
| File không được provider phát hiện | Repository tồn tại nhưng entity không xuất hiện | Kiểm tra discovery filter, branch, path và quyền SCM |
| Location không được phép | Import bị từ chối theo rule/permission | Kiểm tra allowed location/kind và policy bảo mật |
| Nội dung không phải YAML/JSON hợp lệ | Parse error | Kiểm tra encoding, indentation, duplicate key và cấu trúc |

**Lưu ý:** Browser của người dùng truy cập được repository không có nghĩa backend Catalog cũng truy cập được. Việc đọc nguồn diễn ra trong môi trường backend và cần credential/cấu hình tương ứng.

## 6. Giai đoạn 3 — Processing, schema validation và policy

Sau khi entity được phát hiện, Catalog processing áp dụng các bước xử lý phù hợp.

### 6.1. Catalog processors

Processors tham gia pipeline để xử lý location/entity, chuẩn hóa hoặc làm giàu dữ liệu và phát sinh thông tin liên quan như relation. Ví dụ:

- Xử lý location trỏ tới file descriptor khác.
- Chuẩn hóa metadata theo quy ước.
- Đọc annotation có định dạng được hỗ trợ và tạo relation.
- Phát hiện lỗi xử lý hoặc nguồn dữ liệu không hợp lệ.

Processor nên có hành vi xác định, an toàn khi chạy lặp lại và tránh side effect không cần thiết. Khi gọi dịch vụ bên ngoài, cần giới hạn nguồn, xác thực, timeout, xử lý lỗi và không log secret.

### 6.2. Schema validation

Schema validation kiểm tra entity theo schema của kind. Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
spec:
  type: service
  lifecycle: production
  owner: group:commerce/orders-team
~~~

Nếu đặt `metadata.name` thành object hoặc đặt `labels` thành array thay vì map key/value, entity có thể không vượt qua validation. Schema kiểm tra cấu trúc và kiểu dữ liệu; nó không tự chứng minh owner đang thực sự chịu trách nhiệm.

### 6.3. Entity policies

Entity policies áp dụng các điều kiện chấp nhận theo quy ước tổ chức. Ví dụ:

- Component phải có owner.
- Lifecycle chỉ nhận giá trị đã công bố.
- Component production phải thuộc System.
- Namespace hoặc annotation phải tuân theo quy định.

Ví dụ minh họa policy:

~~~ts
import type { Entity } from '@backstage/catalog-model';
import type { EntityPolicy } from '@backstage/plugin-catalog-node';

export class RequireOwnerPolicy implements EntityPolicy {
  async enforce(entity: Entity): Promise<void> {
    if (entity.kind !== 'Component') {
      return;
    }

    const owner = entity.spec?.owner;
    if (typeof owner !== 'string' || owner.trim() === '') {
      throw new Error('Component must declare spec.owner');
    }
  }
}
~~~

API đăng ký policy thay đổi theo thế hệ backend và phiên bản Catalog. Ví dụ trên minh họa logic kiểm tra; cần dùng đúng cách đăng ký policy của phiên bản dự án. Kiểm tra owner có tồn tại và relation có được resolve là công việc bổ sung ở tầng Catalog processing/relation, không chỉ kiểm tra chuỗi.

### 6.4. Kết quả processing

Entity có thể được xử lý thành công, có cảnh báo/lỗi xử lý hoặc bị từ chối bởi validation/policy. Khi gặp lỗi, hãy xem thông tin processing status và log backend. Không nên sửa dữ liệu bằng cách bỏ qua policy hoặc tắt processor khi chưa xác định nguyên nhân.

## 7. Giai đoạn 4 — Stitching, relations và metadata do Catalog quản lý

Sau các bước xử lý, Catalog hoàn thiện entity để có thể lưu và truy vấn. Một phần quan trọng là **stitching**: kết hợp dữ liệu entity với thông tin quan hệ và metadata do Catalog tính toán/quản lý.

Ví dụ Component khai báo:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  namespace: commerce
spec:
  type: service
  lifecycle: production
  owner: group:commerce/orders-team
  system: system:commerce/commerce-platform
  providesApis:
    - api:commerce/orders-http-api
  dependsOn:
    - resource:commerce/orders-db
~~~

Từ các reference, Catalog có thể xây dựng các relation như:

- Component thuộc System.
- Component được sở hữu bởi Group.
- Component cung cấp API.
- Component phụ thuộc Resource.

Entity reference thường có dạng:

~~~text
<kind>:<namespace>/<name>
~~~

Ví dụ `component:commerce/orders-api`, `group:commerce/orders-team`, `system:commerce/commerce-platform`. Nếu bỏ namespace, Catalog dùng namespace mặc định `default`; vì vậy nên thống nhất namespace trong toàn tổ chức.

### Metadata do Catalog quản lý

Catalog có thể bổ sung metadata phục vụ định danh, versioning, nguồn quản lý và trạng thái. Một số annotation hệ thống phổ biến có thể bao gồm:

- `backstage.io/managed-by-location`: thông tin location quản lý entity.
- `backstage.io/managed-by-origin-location`: nguồn gốc location ban đầu trong các luồng quản lý liên quan.
- `backstage.io/orphan`: đánh dấu entity được xác định là orphan.

Tên và hành vi chi tiết phụ thuộc phiên bản và luồng xử lý. Các trường/annotation do Catalog quản lý không nên được sửa thủ công trong descriptor nếu tài liệu Backstage quy định chúng là metadata nội bộ. Khi điều tra, có thể dùng chúng để hiểu entity đến từ đâu và trạng thái ra sao.

## 8. Giai đoạn 5 — Persistence và công bố trong Catalog

Khi processing hoàn tất, Catalog lưu entity cùng thông tin liên quan vào backend storage. Người dùng và plugin có thể truy vấn dữ liệu qua Catalog API hoặc giao diện Software Catalog.

**Công bố trong Catalog không đồng nghĩa dữ liệu được công khai trên Internet.** Khả năng xem entity phụ thuộc cấu hình ứng dụng, permission policies, authentication và các lớp truy cập khác. Namespace, Domain hoặc System không tự tạo ranh giới bảo mật.

### Những gì người dùng thấy

Trên trang entity, người dùng có thể xem:

- Tên, title, description, kind và namespace.
- Owner, lifecycle, type, tags và labels.
- Domain/System liên quan.
- API được cung cấp hoặc tiêu thụ.
- Resource và dependency.
- Annotation/links mà plugin tương ứng hiểu.
- TechDocs hoặc liên kết repository nếu đã cấu hình.

Giao diện có thể hiển thị khác nhau tùy plugin được cài, quyền người dùng và cấu hình portal.

### Catalog API

Các plugin có thể truy vấn Catalog API để tìm entity hoặc relation thay vì đọc trực tiếp file trong repository. Ví dụ về ý tưởng truy vấn:

~~~ts
// Minh họa truy vấn từ một client đã được cấu hình trong ứng dụng
const entities = await catalogApi.getEntities({
  filter: {
    kind: 'Component',
    'metadata.namespace': 'commerce',
  },
});
~~~

Đoạn code chỉ minh họa mục tiêu truy vấn. Cú pháp filter và API client cần đối chiếu với package Catalog client/version đang dùng. Plugin nên dùng API được hỗ trợ, không truy cập trực tiếp database nội bộ của Catalog.

## 9. Giai đoạn 6 — Refresh khi nguồn thay đổi

Catalog không chỉ ingest một lần. Backend thường refresh entity theo chu kỳ hoặc theo cơ chế provider để phát hiện thay đổi từ nguồn.

Ví dụ nhóm phát triển cập nhật descriptor:

~~~diff
 metadata:
   name: orders-api
-  description: API quản lý đơn hàng
+  description: API quản lý vòng đời đơn hàng và trạng thái giao dịch
 spec:
   owner: group:commerce/orders-team
~~~

Khi nguồn được refresh:

1. Catalog/provider phát hiện nguồn hoặc entity có thay đổi.
2. Descriptor được đọc và xử lý lại.
3. Schema, policy và processor áp dụng theo pipeline.
4. Relations/metadata được tính toán lại nếu cần.
5. Entity đã lưu được cập nhật và giao diện/API phản ánh trạng thái mới sau khi refresh thành công.

Tần suất refresh và thời gian dữ liệu xuất hiện phụ thuộc provider, location, backend configuration và tải hệ thống. Không nên cam kết một thời gian cập nhật cố định nếu chưa cấu hình và đo thực tế.

### Những thay đổi cần theo dõi

| Thay đổi ở nguồn | Tác động có thể có trong Catalog |
| --- | --- |
| Đổi description/title | Nội dung hiển thị được cập nhật |
| Đổi owner | Relation ownership thay đổi; cần kiểm tra Group/User mới |
| Đổi System | Relation thuộc System được cập nhật |
| Thêm/bỏ API hoặc Resource reference | Quan hệ cung cấp/tiêu thụ/phụ thuộc thay đổi |
| Đổi location/branch/path | Catalog có thể cần đọc nguồn mới hoặc cập nhật nguồn quản lý |
| Xóa descriptor | Entity có thể bị loại bỏ khi nguồn quản lý phát ra thay đổi tương ứng |
| Provider không còn phát hiện entity | Catalog xử lý việc entity không còn thuộc tập provider quản lý theo semantics của provider |

Không sửa trực tiếp dữ liệu trong Catalog database để ép UI cập nhật. Hãy sửa nguồn sở hữu hoặc cấu hình provider/location rồi để Catalog xử lý lại.

## 10. Orphan entity, unregister và xóa entity

### 10.1. Orphan entity là gì?

Một entity có thể trở thành **orphan** khi không còn được entity khác tham chiếu theo cách Catalog dùng để xác định quan hệ liên quan. Ví dụ, một Component từng thuộc System nhưng System đã bị xóa hoặc quan hệ bị gỡ bỏ. Catalog có thể đánh dấu entity orphan để người quản trị biết cần xem xét.

Orphan không nhất thiết có nghĩa entity hỏng hoặc không còn được sử dụng. Một Component gốc, độc lập hoặc chưa được liên kết từ entity khác có thể cần được giữ lại theo mô hình tổ chức. Hãy xem orphan status như tín hiệu quản trị, không phải lệnh xóa tự động.

### 10.2. Vì sao entity trở thành orphan?

- System hoặc Domain tham chiếu bị gỡ bỏ.
- Component được chuyển sang System khác nhưng reference cũ chưa được cập nhật.
- Entity nguồn bị xóa hoặc provider không còn phát hiện nó.
- Owner/Group bị loại bỏ hoặc đồng bộ thất bại.
- Quan hệ giữa các entity bị thay đổi hoặc không resolve được.

### 10.3. Quy trình xử lý orphan

1. Xác định entity reference và nguồn quản lý.
2. Kiểm tra repository/descriptor hoặc nguồn provider còn tồn tại không.
3. Xác nhận entity còn được sử dụng và có owner chịu trách nhiệm.
4. Nếu entity còn hợp lệ, bổ sung quan hệ hoặc khôi phục nguồn.
5. Nếu entity không còn được sử dụng, thực hiện quy trình unregister/delete theo quyền và chính sách tổ chức.
6. Xác minh Catalog đã refresh và không còn relation/reference sai.

### 10.4. Unregister location và xóa entity

Unregister một location là thao tác loại bỏ nguồn quản lý khỏi Catalog. Các entity được quản lý bởi location đó có thể bị loại bỏ hoặc cần xử lý theo cơ chế ownership/source tracking của Catalog. Với provider, provider phải phát ra thay đổi theo hợp đồng quản lý tập entity của nó.

Trước khi unregister:

- Xác định những entity nào được location/provider quản lý.
- Kiểm tra entity có nguồn khác đang quản lý hay không.
- Đánh giá quan hệ phụ thuộc và ảnh hưởng tới người dùng.
- Xác nhận quyền thực hiện và thông báo cho owner.
- Sau thao tác, kiểm tra trạng thái entity, relation và các trang liên quan.

Không xóa entity trực tiếp trong database. Dùng API/UI/quy trình quản lý location/provider được hỗ trợ bởi phiên bản Backstage đang chạy.

## 11. Xử lý lỗi và theo dõi sức khỏe ingestion

Một entity có thể không được công bố như mong đợi do lỗi ở bất kỳ giai đoạn nào. Phân loại lỗi theo nguồn giúp rút ngắn thời gian điều tra:

| Giai đoạn | Lỗi điển hình | Cần kiểm tra |
| --- | --- | --- |
| Source | Repository/file bị xóa, branch sai, quyền SCM thiếu | URL, credential, branch, file path |
| Registration | Location chưa được đăng ký hoặc rule từ chối | Location, provider config, allowed kinds |
| Parsing | YAML/JSON sai cú pháp | Indentation, encoding, duplicate key |
| Processing | Processor lỗi hoặc external API timeout | Plugin config, log, retry, network |
| Validation | Sai schema hoặc vi phạm entity policy | Kind schema, field, policy error |
| Stitching/relations | Owner/System/API/Resource không resolve | Entity reference, namespace, entity đích |
| Persistence/API | Lỗi database, truy vấn hoặc permission | Backend logs, storage health, auth/permission |
| Refresh | Entity chưa cập nhật hoặc stale | Provider schedule, refresh status, nguồn hiện tại |

### Quan sát ở mức entity

Khi điều tra một entity, ghi lại:

- Entity reference đầy đủ: ví dụ `component:commerce/orders-api`.
- Location/provider quản lý entity.
- Thời điểm nguồn thay đổi gần nhất.
- Processing status và lỗi mới nhất.
- Owner chịu trách nhiệm.
- Quan hệ tới Domain/System/API/Resource.
- Thay đổi descriptor gần nhất trong repository.

### Quan sát ở mức hệ thống

Nhóm Platform nên theo dõi:

- Số lượng entity được ingest theo kind và source.
- Số entity đang có processing errors.
- Thời gian refresh và thời gian xử lý trung bình.
- Provider/location bị lỗi hoặc không cập nhật.
- Số entity orphan và thời gian tồn tại orphan.
- Tỷ lệ Component có owner/System hợp lệ.
- Tỷ lệ metadata quan trọng được cập nhật theo quy ước.

Không chỉ đo số entity. Catalog có hàng nghìn entity nhưng phần lớn không có owner hoặc relation sai vẫn là một Catalog chất lượng thấp.

## 12. Ví dụ vòng đời của Orders API

Giả sử team Commerce sở hữu repository `acme/orders-api`.

**Bước 1 — Khai báo:** Team thêm `catalog-info.yaml` vào root repository với name, namespace, owner, System và API/Resource reference.

**Bước 2 — Đăng ký:** Repository được import hoặc phát hiện bởi SCM entity provider.

**Bước 3 — Ingestion:** Catalog đọc descriptor qua location/provider.

**Bước 4 — Processing/validation:** Processor xử lý location và entity; schema kiểm tra cấu trúc; policy kiểm tra owner và lifecycle.

**Bước 5 — Stitching:** Catalog xác định relation tới Group, System, API và Resource.

**Bước 6 — Persistence/publication:** Entity được lưu và hiển thị trong Software Catalog theo quyền truy cập.

**Bước 7 — Refresh:** Team đổi description hoặc chuyển System; Catalog đọc lại nguồn và cập nhật entity/relations.

**Bước 8 — Retirement:** Khi Orders API được thay thế, owner cập nhật lifecycle thành deprecated, công bố System thay thế và xử lý các dependency. Khi repository/descriptor không còn được quản lý, team thực hiện unregister theo quy trình và xác minh Catalog đã xử lý việc loại bỏ.

~~~mermaid
sequenceDiagram
  participant Team as Commerce Team
  participant Git as Git Repository
  participant Provider as Catalog Location/Provider
  participant Catalog as Catalog Backend
  participant User as Developer Portal
  Team->>Git: Commit catalog-info.yaml
  Provider->>Git: Discover/read descriptor
  Provider->>Catalog: Emit location/entity
  Catalog->>Catalog: Process, validate, stitch
  Catalog->>Catalog: Persist entity and relations
  User->>Catalog: Query Catalog API
  Catalog-->>User: Entity + relations + status
  Team->>Git: Update owner/system/description
  Provider->>Catalog: Refresh changed source
  Catalog->>Catalog: Reprocess and update
~~~

## 13. Bài tập thực hành

**Tình huống:** Nhóm Platform quản lý các entity `orders-api`, `payments-api`, `commerce-platform` và `orders-db`. Dữ liệu được khai báo trong Git. Sau một lần tái cấu trúc, Orders API không còn hiển thị System cũ, owner bị báo lỗi và Catalog hiển thị processing error.

**Yêu cầu:**

1. Vẽ luồng từ repository đến entity được hiển thị trong Catalog.
2. Xác định location hoặc provider đang quản lý Orders API.
3. Kiểm tra descriptor, schema và entity policies.
4. Kiểm tra owner Group và System reference có tồn tại, đúng namespace không.
5. Xác định processor nào có thể tạo relation hoặc biến đổi metadata.
6. Giải thích stitching và persistence trong trường hợp này.
7. Đề xuất cách refresh sau khi sửa descriptor.
8. Phân biệt orphan entity với entity đã bị xóa khỏi nguồn.
9. Lập quy trình unregister an toàn khi repository không còn được duy trì.

**Tiêu chí hoàn thành:** Người học chỉ ra được entity dừng ở giai đoạn nào, nguồn dữ liệu nào cần sửa, quan hệ nào cần khôi phục và cách xác minh Catalog đã cập nhật. Không sửa database trực tiếp hoặc xóa entity khi chưa xác nhận ownership.

## 14. Checklist vận hành vòng đời entity

- [ ] Mỗi entity có nguồn khai báo hoặc provider sở hữu rõ ràng.
- [ ] Location/provider có quyền đọc nguồn và chỉ phát hiện kind cần thiết.
- [ ] Descriptor có định dạng và schema hợp lệ.
- [ ] Processor/policy áp dụng đúng mục tiêu và phiên bản.
- [ ] Owner, Domain, System, API và Resource reference resolve được.
- [ ] Entity processing status không có lỗi chưa xử lý.
- [ ] Metadata do Catalog quản lý không bị sửa thủ công trong source.
- [ ] Refresh phản ánh thay đổi từ nguồn đúng như mong đợi.
- [ ] Orphan entity được rà soát và có owner xử lý.
- [ ] Unregister/delete có đánh giá nguồn sở hữu và quan hệ phụ thuộc.
- [ ] Catalog API/UI hiển thị đúng theo permission.
- [ ] Có chỉ số ingestion, refresh, error và orphan để theo dõi.

## 15. Ghi nhớ

Vòng đời entity bắt đầu từ **nguồn khai báo hoặc provider**, đi qua **đăng ký, ingestion, processing, validation, stitching và persistence**, sau đó được **công bố qua Catalog API/UI** và tiếp tục refresh theo thay đổi của nguồn. Location/provider xác định nguồn; processors xử lý dữ liệu; schema và policies kiểm tra tính hợp lệ; stitching tạo entity hoàn chỉnh cùng relations. Theo dõi source ownership, processing status, refresh và orphan giúp Catalog luôn phản ánh kiến trúc hiện tại và có thể truy vết khi dữ liệu gặp lỗi.

## Tài liệu tham khảo

- [Backstage — Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/)
- [Backstage — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage — Catalog Concepts](https://backstage.io/docs/features/software-catalog/)
- [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/)
- [Backstage — Well-known Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/)
