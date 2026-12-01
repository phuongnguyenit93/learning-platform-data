# Vai trò của entity policies, processors và schema validation trong Backstage Catalog

## 1. Mục tiêu bài học

Trong module **DEVOPS_BACKSTAGE**, Backstage được dùng để xây dựng cổng thông tin lập trình viên, kết hợp **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** thành trải nghiệm tự phục vụ. Software Catalog chỉ hữu ích khi dữ liệu được nạp có cấu trúc, nhất quán và đáng tin cậy. Một entity YAML có thể đúng cú pháp nhưng sai schema; có thể đúng schema nhưng vi phạm quy ước nội bộ; hoặc thiếu thông tin cần thiết để hình thành quan hệ trong Catalog.

Backstage cung cấp nhiều cơ chế để xử lý các vấn đề đó. Ba khái niệm cần phân biệt:

- **Schema validation** kiểm tra cấu trúc và kiểu dữ liệu của entity theo schema của Catalog.
- **Entity policies** áp dụng quy tắc chấp nhận dữ liệu, ví dụ bắt buộc Component có owner hợp lệ hoặc chỉ cho phép một tập giá trị lifecycle.
- **Catalog processors** xử lý, chuẩn hóa, làm giàu entity, đọc location và phát sinh quan hệ hoặc thông tin hỗ trợ Catalog.

Sau bài này, người học có thể chọn đúng cơ chế cho một yêu cầu, mô tả luồng ingestion, viết ví dụ policy/processor ở mức phù hợp và biết cách chẩn đoán entity bị từ chối hoặc được nạp thiếu dữ liệu.

## 2. Ba cơ chế giải quyết ba lớp vấn đề

| Cơ chế | Câu hỏi chính | Công việc điển hình | Ví dụ |
| --- | --- | --- | --- |
| Schema validation | Entity có đúng cấu trúc mà Catalog hiểu không? | Kiểm tra kind, field, kiểu dữ liệu, cấu trúc bắt buộc | `metadata.name` phải là chuỗi; `spec` phải phù hợp schema của kind |
| Entity policy | Entity có đáp ứng quy tắc quản trị của tổ chức không? | Từ chối dữ liệu vi phạm policy, áp dụng ràng buộc nghiệp vụ | Mọi Component production phải có owner; lifecycle phải thuộc tập cho phép |
| Catalog processor | Entity cần được đọc, chuẩn hóa, làm giàu hoặc liên kết như thế nào? | Xử lý entity trong pipeline, tạo relation, emit error/location hoặc thông tin phụ trợ | Chuẩn hóa metadata, bổ sung quan hệ từ annotation, xử lý location |

Một cách ghi nhớ:

- **Schema** kiểm tra hình dạng và kiểu dữ liệu.
- **Policy** quyết định dữ liệu có được chấp nhận theo quy tắc hay không.
- **Processor** thực hiện công việc xử lý dữ liệu để Catalog hiểu và liên kết entity.

Các cơ chế phối hợp với nhau. Không nên cố dùng processor để thay thế toàn bộ validation, hoặc dùng policy để thực hiện các tác vụ đọc repository, gọi API và làm giàu dữ liệu.

## 3. Nhìn vào luồng ingestion của Catalog

Một entity có thể đến từ file `catalog-info.yaml` trong repository, URL location, discovery provider hoặc một nguồn dữ liệu được tích hợp. Catalog tiếp nhận location/entity, xử lý nội dung, kiểm tra và lưu trạng thái cùng các quan hệ đã phân giải.

~~~mermaid
flowchart TD
  Source["Nguồn dữ liệu<br/>catalog-info.yaml / URL / provider"]
  Location["Location và entity được phát hiện"]
  Parse["Đọc và parse YAML/JSON"]
  Normalize["Chuẩn hóa dữ liệu đầu vào"]
  Process["Catalog processors<br/>đọc, biến đổi, làm giàu, emit relation"]
  Validate["Schema validation<br/>cấu trúc và kiểu dữ liệu"]
  Policy["Entity policies<br/>quy tắc chấp nhận của tổ chức"]
  Store["Catalog database<br/>entity, relation, location, status"]
  UI["Software Catalog UI / API"]
  Error["Processing errors / status"]
  Source --> Location --> Parse --> Normalize --> Process --> Validate --> Policy
  Policy --> Store --> UI
  Parse -. lỗi .-> Error
  Process -. lỗi .-> Error
  Validate -. lỗi .-> Error
  Policy -. từ chối .-> Error
~~~

Sơ đồ mô tả các **trách nhiệm logic**, không phải cam kết thứ tự gọi chính xác của mọi hook trong mọi phiên bản Backstage. Chi tiết pipeline và thời điểm một processor/policy được gọi phụ thuộc API của phiên bản Catalog đang sử dụng. Khi viết plugin hoặc policy tùy chỉnh, cần kiểm tra interface tương ứng trong phiên bản dependency của dự án.

Ở mức vận hành, nhóm cần hiểu các điểm chính:

1. **Nguồn dữ liệu** xác định entity hoặc location cần được ingest.
2. **Parser** đọc nội dung và tạo dữ liệu entity.
3. **Processors** tham gia xử lý entity, đọc location hoặc bổ sung thông tin.
4. **Validation và policies** bảo đảm entity thỏa schema và quy tắc chấp nhận.
5. **Catalog persistence** lưu entity cùng relation và trạng thái xử lý.
6. **UI/API** cung cấp dữ liệu đã được Catalog xử lý cho người dùng và các plugin.

Nếu entity không xuất hiện trong Catalog, hãy xác định nó dừng ở bước nào thay vì chỉ sửa YAML theo phỏng đoán.

## 4. Schema validation: kiểm tra cấu trúc entity

### 4.1. Schema bảo đảm điều gì?

Schema mô tả cấu trúc entity hợp lệ đối với một `kind`. Nó có thể xác định:

- Những trường nào được phép hoặc bắt buộc.
- Kiểu dữ liệu của từng trường: string, object, array, boolean hoặc kiểu khác.
- Cấu trúc lồng nhau của `metadata` và `spec`.
- Những giới hạn về định dạng hoặc giá trị được schema hỗ trợ.

Ví dụ Component descriptor:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  description: API quản lý đơn hàng
spec:
  type: service
  lifecycle: production
  owner: group:commerce/orders-team
~~~

Một số lỗi cấu trúc dễ gặp:

~~~yaml
# Sai: name không phải chuỗi
metadata:
  name:
    value: orders-api
~~~

~~~yaml
# Sai: labels phải là map các chuỗi key/value,
# không phải danh sách object tùy ý
metadata:
  labels:
    - tier: critical
~~~

~~~yaml
# Sai: owner được khai báo theo schema Component ở spec,
# không phải một field tùy ý dưới metadata
metadata:
  name: orders-api
  owner: commerce-team
~~~

Các ví dụ trên minh họa lỗi hình dạng. Schema cụ thể còn phụ thuộc `kind`, phiên bản entity model và schema mở rộng của Catalog.

### 4.2. Schema validation không hiểu toàn bộ ý nghĩa nghiệp vụ

Giả sử schema chấp nhận:

~~~yaml
spec:
  type: service
  lifecycle: experimental
  owner: group:commerce/orders-team
~~~

Nhưng tổ chức quy định mọi Component thuộc môi trường production phải có lifecycle `production` và owner đã được xác nhận. Đây là quy tắc nghiệp vụ/quan hệ, không chỉ là kiểm tra kiểu dữ liệu.

Schema có thể kiểm tra `lifecycle` là chuỗi; policy có thể kiểm tra giá trị đó nằm trong tập cho phép và đáp ứng điều kiện theo ngữ cảnh. Việc owner reference có tồn tại và resolve được còn liên quan tới quá trình xử lý relation và trạng thái Catalog.

### 4.3. Schema cho custom kind

Nếu tổ chức tạo custom entity kind, cần cung cấp schema tương ứng để Catalog biết cấu trúc hợp lệ. Không nên tự tạo kind mới chỉ để thêm vài trường vào Component; ưu tiên các trường/extension hiện có khi phù hợp. Custom kind cần được thiết kế cùng:

- Tên kind và ý nghĩa rõ ràng.
- Schema có phiên bản và ví dụ hợp lệ/không hợp lệ.
- Cách tạo, ingest, cập nhật và xóa entity.
- Cách biểu diễn relation tới các entity chuẩn.
- Quyền sở hữu và hỗ trợ lâu dài.

Custom kind là một phần của mô hình dữ liệu Catalog, nên thay đổi schema cần được review như thay đổi hợp đồng dữ liệu.

## 5. Entity policies: áp dụng quy tắc chấp nhận dữ liệu

### 5.1. Policy dùng cho việc gì?

Entity policy là lớp quy tắc bổ sung trên entity, thường được dùng để thực thi chuẩn quản trị của tổ chức. Ví dụ:

- Component phải có `spec.owner`.
- Component production phải có `spec.system`.
- `spec.lifecycle` chỉ được nhận các giá trị đã công bố.
- Namespace phải thuộc danh sách namespace được quản lý.
- Entity thuộc một nhóm kind nhất định phải có annotation do tổ chức yêu cầu.

Policy nên kiểm tra dữ liệu và **chấp nhận hoặc từ chối** theo một điều kiện rõ ràng. Policy không nên tự gọi Git provider, query CMDB hoặc thực hiện side effect như tạo repository. Các tác vụ đó thuộc provider, processor hoặc service tích hợp phù hợp.

### 5.2. Ví dụ policy bắt buộc Component có owner

API của Catalog có thay đổi theo phiên bản. Trong backend Catalog, một policy thường triển khai interface `EntityPolicy` từ package Catalog backend node API. Ví dụ minh họa phần logic kiểm tra:

~~~ts
import type { Entity } from '@backstage/catalog-model';
import type { EntityPolicy } from '@backstage/plugin-catalog-node';

export class RequireComponentOwnerPolicy implements EntityPolicy {
  async enforce(entity: Entity): Promise<void> {
    if (entity.kind !== 'Component') {
      return;
    }

    const owner = entity.spec?.owner;
    if (typeof owner !== 'string' || owner.trim().length === 0) {
      throw new Error(
        'Component must declare spec.owner as an entity reference',
      );
    }
  }
}
~~~

**Giải thích:**

- Policy chỉ áp dụng với `Component`; các kind khác được bỏ qua.
- `spec.owner` phải có giá trị chuỗi không rỗng.
- Khi điều kiện không đạt, policy ném lỗi để entity bị từ chối theo cơ chế policy của Catalog.

Ví dụ này kiểm tra **sự hiện diện và hình dạng sơ bộ** của owner. Nó chưa chứng minh entity reference trỏ tới Group/User đang tồn tại. Kiểm tra quan hệ cần dựa trên dữ liệu Catalog đã ingest và cơ chế relation/reference resolution phù hợp; không biến một chuỗi hợp lệ thành bằng chứng ownership.

### 5.3. Ví dụ policy giới hạn lifecycle

~~~ts
import type { Entity } from '@backstage/catalog-model';
import type { EntityPolicy } from '@backstage/plugin-catalog-node';

const allowedLifecycles = new Set([
  'experimental',
  'production',
  'deprecated',
]);

export class ComponentLifecyclePolicy implements EntityPolicy {
  async enforce(entity: Entity): Promise<void> {
    if (entity.kind !== 'Component') {
      return;
    }

    const lifecycle = entity.spec?.lifecycle;
    if (
      typeof lifecycle !== 'string' ||
      !allowedLifecycles.has(lifecycle)
    ) {
      throw new Error(
        'Component spec.lifecycle must be experimental, production, or deprecated',
      );
    }
  }
}
~~~

Tập giá trị trong ví dụ là taxonomy minh họa của tổ chức. Cần thống nhất với metadata dictionary và các component hiện có trước khi bật policy ở chế độ chặn. Nếu dữ liệu cũ đang dùng `prod` hoặc `live`, hãy có kế hoạch migration trước.

### 5.4. Đăng ký policy

Trong backend Catalog, policy được gắn vào quá trình xây dựng Catalog processor/pipeline bằng API mà phiên bản đang sử dụng cung cấp. Ở một số thế hệ backend, builder cho phép thêm policy bằng phương thức dạng `addEntityPolicy(...)`; vị trí và cách đăng ký cụ thể cần kiểm tra với phiên bản package của ứng dụng.

Ví dụ ở mức khái niệm:

~~~ts
catalogBuilder
  .addEntityPolicy(new RequireComponentOwnerPolicy())
  .addEntityPolicy(new ComponentLifecyclePolicy());
~~~

Đoạn trên chỉ thể hiện ý tưởng đăng ký. Đừng sao chép trực tiếp vào backend mới nếu ứng dụng đã dùng backend system/extension point khác; hãy dùng API Catalog backend tương ứng và kiểm tra ví dụ của đúng phiên bản Backstage.

### 5.5. Policy nên có thông báo lỗi hữu ích

Một policy tốt giúp nhóm phát triển sửa dữ liệu nhanh:

- Nêu rõ kind và field bị vi phạm.
- Nêu giá trị hoặc điều kiện mong đợi.
- Đưa ra ví dụ descriptor hợp lệ hoặc liên kết tới tài liệu quy ước.
- Không đưa token, secret hoặc dữ liệu nhạy cảm vào error message.
- Tránh thông báo quá chung như `Invalid entity`.

Policy cũng cần có chiến lược áp dụng: bắt đầu ở chế độ cảnh báo hoặc báo cáo nếu hệ thống hỗ trợ, thống kê vi phạm, sau đó mới chặn khi nhóm đã có thời gian sửa dữ liệu.

## 6. Catalog processors: xử lý và làm giàu entity

### 6.1. Processor chịu trách nhiệm gì?

Catalog processor là thành phần tham gia vào pipeline xử lý entity. Tùy hook/interface và phiên bản, processor có thể:

- Đọc hoặc xử lý location và nội dung được tham chiếu.
- Chuẩn hóa hoặc biến đổi entity trước/sau các bước xử lý khác.
- Bổ sung dữ liệu có thể xác định từ nguồn đáng tin cậy.
- Emit relation giữa entity.
- Emit lỗi hoặc thông tin liên quan tới quá trình xử lý.
- Hỗ trợ tích hợp một định dạng hoặc nguồn dữ liệu vào Catalog.

Ví dụ, một processor có thể đọc annotation chứa ID của hệ thống CMDB, tra cứu dữ liệu được cấp quyền và bổ sung relation/metadata đã được xác minh. Nếu nhiệm vụ chỉ là từ chối Component thiếu owner, entity policy là lựa chọn dễ hiểu hơn.

### 6.2. Ví dụ chuẩn hóa metadata trong processor

Processor API có nhiều hook và thay đổi theo phiên bản. Để tránh tạo một đoạn code trông như API copy/paste nhưng không đúng với phiên bản dự án, ví dụ sau mô tả **logic xử lý** bằng TypeScript thuần:

~~~ts
import type { Entity } from '@backstage/catalog-model';

export function normalizeComponentTitle(entity: Entity): Entity {
  if (entity.kind !== 'Component') {
    return entity;
  }

  const title = entity.metadata.title;
  if (typeof title === 'string' && title.trim().length > 0) {
    return entity;
  }

  const name = entity.metadata.name;
  return {
    ...entity,
    metadata: {
      ...entity.metadata,
      title: name
        .split('-')
        .map(part => part.charAt(0).toUpperCase() + part.slice(1))
        .join(' '),
    },
  };
}
~~~

Hàm trên minh họa một phép biến đổi thuần: nếu Component chưa có title thì tạo title tạm từ name. Trong hệ thống thật, hãy cân nhắc liệu việc tự sinh title có phù hợp với quy ước nội dung hay không. Nếu title là dữ liệu cần owner xác nhận, nên báo lỗi/cảnh báo thay vì tự đoán.

Để biến logic thành Catalog processor, cần triển khai interface processor và hook tương ứng của phiên bản Backstage đang dùng, rồi đăng ký processor vào Catalog backend. Không gọi trực tiếp hàm này như một processor nếu chưa tích hợp vào pipeline.

### 6.3. Processor phát sinh relation

Một use case quan trọng là tạo quan hệ giữa entity dựa trên dữ liệu đã được xác minh. Ví dụ, Component có thể cung cấp API; processor hoặc Catalog model có thể phát sinh relation tương ứng từ khai báo `spec.providesApis`.

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
spec:
  type: service
  lifecycle: production
  owner: group:commerce/orders-team
  providesApis:
    - orders-http-api
~~~

Khi API entity được đăng ký và reference resolve được, Catalog có thể thể hiện quan hệ giữa Component và API. Thông thường, hãy dùng các field chuẩn của descriptor trước khi viết processor tùy chỉnh. Processor riêng chỉ cần thiết khi dữ liệu nguồn hoặc quy tắc quan hệ không được mô hình chuẩn đáp ứng.

## 7. Chọn đúng cơ chế cho từng yêu cầu

| Yêu cầu | Cơ chế phù hợp | Vì sao |
| --- | --- | --- |
| `metadata.name` phải là chuỗi theo schema | Schema validation | Kiểm tra cấu trúc và kiểu dữ liệu |
| Component phải khai báo owner | Entity policy | Quy tắc chấp nhận theo governance |
| Lifecycle chỉ nhận các giá trị đã phê duyệt | Entity policy hoặc schema mở rộng phù hợp | Kiểm soát taxonomy của tổ chức |
| Đọc YAML từ repository và location | Catalog ingestion/processor/provider | Xử lý nguồn dữ liệu |
| Chuẩn hóa field từ một nguồn đáng tin cậy | Processor hoặc provider trước khi entity được xử lý | Biến đổi/làm giàu dữ liệu |
| Tạo quan hệ Component cung cấp API | Field chuẩn và relation processing | Dùng mô hình Catalog có sẵn |
| Kiểm tra owner reference có được resolve | Catalog relation/processing và kiểm tra dữ liệu Catalog | Cần biết entity đích có tồn tại hay không |
| Không cho phép entity có annotation chứa secret | Security scanning/policy phù hợp | Quy tắc bảo mật; cần tránh log lộ giá trị |
| Thêm một kind mới có cấu trúc riêng | Custom entity schema và hỗ trợ ingestion tương ứng | Catalog cần biết schema của kind |

Quy tắc chọn nhanh:

1. Nếu câu hỏi là **“field có đúng hình dạng không?”**, xem schema.
2. Nếu câu hỏi là **“entity có đáp ứng tiêu chuẩn tổ chức không?”**, xem entity policy.
3. Nếu câu hỏi là **“Catalog cần làm gì với dữ liệu này?”**, xem processor hoặc provider.
4. Nếu câu hỏi là **“entity có quan hệ tới entity nào?”**, ưu tiên field/relations chuẩn; chỉ mở rộng khi mô hình hiện tại không đủ.

## 8. Phân biệt processor, provider và policy

Ngoài ba khái niệm chính, Catalog còn có **entity provider**. Provider chịu trách nhiệm đưa entity hoặc location từ một nguồn bên ngoài vào Catalog, ví dụ SCM discovery, CMDB hoặc một hệ thống quản lý dịch vụ. Processor tham gia xử lý entity sau khi nguồn đã được đưa vào pipeline.

| Thành phần | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| Entity provider | Đồng bộ/phát hiện entity từ nguồn dữ liệu | Quét repository của tổ chức để tìm descriptor |
| Processor | Xử lý entity/location, chuẩn hóa, làm giàu, phát sinh relation | Đọc location, bổ sung quan hệ từ metadata |
| Entity policy | Chấp nhận hoặc từ chối entity theo quy tắc | Bắt buộc owner cho Component |
| Schema validation | Xác nhận cấu trúc theo schema | Kiểm tra `spec` đúng kiểu và cấu trúc |

Ví dụ luồng:

~~~mermaid
flowchart LR
  SCM["Git repositories"] --> Provider["Entity provider<br/>phát hiện catalog-info.yaml"]
  Provider --> Catalog["Catalog ingestion"]
  Catalog --> Processor["Processors<br/>xử lý entity và relation"]
  Processor --> Schema["Schema validation"]
  Schema --> Policy["Entity policies"]
  Policy --> DB["Catalog database"]
~~~

Provider giải quyết câu hỏi **lấy dữ liệu từ đâu và đồng bộ entity nào**; processor giải quyết **xử lý entity ra sao**; policy giải quyết **entity có được chấp nhận không**.

## 9. Thiết kế policy và processor an toàn

Các thành phần xử lý Catalog thường chạy trong backend với quyền truy cập hệ thống. Vì vậy, thiết kế cần chú ý:

### Giới hạn nguồn và quyền truy cập

- Chỉ gọi nguồn dữ liệu đã được cấu hình và cho phép.
- Dùng service authentication/authorization phù hợp khi gọi API nội bộ.
- Không lấy URL tùy ý từ annotation rồi gọi trực tiếp mà không kiểm tra nguồn; tránh SSRF và truy cập metadata endpoint ngoài ý muốn.
- Không ghi token hoặc response nhạy cảm vào log.

### Tính lặp lại và hiệu năng

- Xử lý cùng một entity nhiều lần phải cho kết quả ổn định khi nguồn dữ liệu không đổi.
- Tránh tạo relation trùng lặp hoặc làm thay đổi dữ liệu không liên quan.
- Dùng cache/rate limit có kiểm soát khi gọi dịch vụ ngoài.
- Đặt timeout và xử lý lỗi mạng; không để một integration chậm làm nghẽn toàn bộ ingestion.
- Không thực hiện side effect khó đảo ngược trong hook xử lý entity.

### Khả năng quan sát

- Log processor/policy với tên thành phần và entity reference.
- Phân biệt lỗi parse, lỗi schema, policy rejection, lỗi external integration và lỗi relation resolution.
- Cung cấp thông báo có thể hành động cho owner.
- Theo dõi số entity lỗi, thời gian xử lý, retry và tỷ lệ dữ liệu không đạt chuẩn.

### Quy trình rollout

1. Thử policy/processor trên tập entity đại diện trong môi trường development.
2. Chạy báo cáo vi phạm trên dữ liệu hiện có.
3. Sửa descriptor và migration trước khi bật enforcement.
4. Bật policy có phạm vi rõ ràng, theo dõi lỗi và khả năng rollback.
5. Cập nhật TechDocs và Software Templates để người dùng tạo dữ liệu đúng từ đầu.

## 10. Kiểm tra và chẩn đoán entity không được ingest

Khi một entity không xuất hiện hoặc hiển thị trạng thái lỗi:

1. **Kiểm tra nguồn:** location/provider có phát hiện đúng repository và file không?
2. **Kiểm tra cú pháp:** YAML có parse được không? Có sai indent, kiểu dữ liệu hoặc duplicate key không?
3. **Kiểm tra schema:** `apiVersion`, `kind`, `metadata`, `spec` có hợp lệ theo schema không?
4. **Kiểm tra processor:** processor có ném lỗi, không xử lý location hoặc tạo dữ liệu sai không?
5. **Kiểm tra policy:** entity có bị từ chối bởi policy nào? Error message nói rõ field/điều kiện không?
6. **Kiểm tra reference:** owner, System, API và Resource có đúng kind/namespace/name và được Catalog nhận diện không?
7. **Kiểm tra trạng thái Catalog:** xem processing status, errors và log backend tương ứng.

### Bảng triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
| --- | --- | --- |
| Entity không được parse | YAML sai cú pháp hoặc URL không đọc được | Kiểm tra location, nội dung file và log đọc nguồn |
| Báo lỗi schema | Field sai kiểu, sai vị trí hoặc không phù hợp kind | So sánh descriptor với schema của kind |
| Entity bị policy từ chối | Thiếu owner hoặc giá trị ngoài taxonomy | Xem thông báo policy và sửa descriptor/metadata |
| Entity xuất hiện nhưng thiếu relation | Reference sai hoặc entity đích chưa được ingest | Kiểm tra namespace, kind, name và relation processing |
| Entity liên tục chuyển trạng thái lỗi | Processor/provider gọi nguồn ngoài không ổn định | Kiểm tra timeout, retry, credentials và log |
| Metadata bị thay đổi ngoài dự kiến | Processor đang normalize/enrich dữ liệu | Kiểm tra thứ tự xử lý và nguồn dữ liệu gốc |
| Ingestion chậm | Processor gọi API đồng bộ hoặc xử lý quá nhiều entity | Đo thời gian từng integration, cache và giới hạn concurrency |

Không nên tắt toàn bộ policy hoặc processor chỉ để làm entity xuất hiện. Hãy xác định nguyên nhân cụ thể và sửa đúng lớp xử lý.

## 11. Bài tập thực hành

**Tình huống:** Nhóm Platform muốn chuẩn hóa dữ liệu Software Catalog:

- Mọi Component phải có `spec.owner`.
- Component chỉ được dùng lifecycle `experimental`, `production` hoặc `deprecated`.
- Component production phải khai báo `spec.system`.
- Một số repository lưu thêm annotation chứa mã dịch vụ từ CMDB; nhóm muốn dùng mã này để liên kết với hệ thống quản lý tài sản.

**Yêu cầu:**

1. Xác định điều kiện nào thuộc schema, điều kiện nào thuộc entity policy.
2. Viết policy kiểm tra owner và lifecycle cho Component.
3. Mô tả cách kiểm tra quan hệ owner/system có resolve được.
4. Thiết kế processor hoặc integration đọc CMDB service ID từ annotation; kiểm tra nguồn dữ liệu, quyền gọi, timeout và lỗi.
5. Xác định khi nào nên dùng provider thay vì processor cho dữ liệu CMDB.
6. Thiết kế thông báo lỗi để nhóm phát triển biết chính xác field cần sửa.
7. Lập kế hoạch rollout policy trên dữ liệu hiện có trước khi bật enforcement.

**Tiêu chí hoàn thành:** Người học giải thích được ranh giới giữa cấu trúc, quy tắc chấp nhận và xử lý/làm giàu dữ liệu; có thể chỉ ra cơ chế đúng cho từng yêu cầu và mô tả cách kiểm tra entity bị lỗi.

## 12. Checklist khi phát triển Catalog extension

- [ ] Schema đúng với `kind` và version entity đang sử dụng.
- [ ] Entity policy chỉ kiểm tra quy tắc chấp nhận có định nghĩa rõ.
- [ ] Processor chỉ thực hiện xử lý/làm giàu cần thiết và dùng hook đúng phiên bản.
- [ ] Provider được dùng khi cần phát hiện/đồng bộ entity từ nguồn bên ngoài.
- [ ] Không dùng policy thay thế processor/provider hoặc ngược lại.
- [ ] Error message nêu entity reference và field/điều kiện vi phạm.
- [ ] External call có xác thực, timeout, giới hạn nguồn và xử lý lỗi.
- [ ] Không log hoặc lưu secret trong metadata.
- [ ] Xử lý lặp lại ổn định và không tạo relation trùng.
- [ ] Có kiểm tra owner/reference và trạng thái ingestion.
- [ ] Có báo cáo dữ liệu hiện tại trước khi bật policy chặn.
- [ ] Tài liệu và Software Templates hướng dẫn khai báo đúng.

## 13. Ghi nhớ

**Schema validation** xác nhận entity có cấu trúc hợp lệ; **entity policies** áp dụng tiêu chuẩn chấp nhận của tổ chức; **Catalog processors** xử lý, chuẩn hóa, làm giàu entity và tạo thông tin quan hệ; **entity providers** phát hiện/đồng bộ entity từ nguồn bên ngoài. Chọn đúng lớp giúp pipeline ingestion dễ hiểu, dễ kiểm tra và dễ vận hành. Trong DEVOPS_BACKSTAGE, các cơ chế này giúp Software Catalog duy trì metadata sở hữu và mô hình hệ thống đáng tin cậy cho các nhóm phát triển.

## Tài liệu tham khảo

- [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/)
- [Backstage — Catalog Concepts](https://backstage.io/docs/features/software-catalog/life-of-an-entity/)
- [Backstage — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage — Catalog Backend](https://backstage.io/docs/features/software-catalog/configuration/)
- [Backstage — Backend Plugins and Modules](https://backstage.io/docs/backend-system/architecture/plugins/)
