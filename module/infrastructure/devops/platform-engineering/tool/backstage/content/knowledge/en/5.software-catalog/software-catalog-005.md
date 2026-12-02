# Phân biệt UID nội bộ và định danh entity theo kind, namespace, name

## 1. Vì sao Software Catalog cần định danh rõ ràng?

Trong **DEVOPS_BACKSTAGE**, Software Catalog là nơi mô tả các thành phần phần mềm, API, hệ thống, tài nguyên hạ tầng và nhóm sở hữu. Một portal có thể chứa hàng trăm hoặc hàng nghìn entity. Các entity có thể được lấy từ nhiều repository, Git provider hoặc hệ thống đồng bộ khác nhau; chúng cũng có thể được cập nhật, gỡ đăng ký rồi nạp lại trong suốt vòng đời ứng dụng.

Để liên kết một component với owner, system, API hoặc resource, Backstage cần một cách xác định entity chính xác. Ví dụ, một dịch vụ có tên `payment-api` có thể tồn tại trong nhiều nhóm hoặc namespace; một API cũng có thể có cùng tên với một component. Chỉ dùng tên entity sẽ không đủ để phân biệt tất cả trường hợp.

Backstage có hai khái niệm thường dễ bị nhầm:

- **Entity reference (EntityRef):** định danh logic của entity bằng bộ ba `kind`, `namespace`, `name`. Đây là dạng định danh nên dùng khi tham chiếu entity trong Catalog, cấu hình, API hoặc giữa các hệ thống.
- **UID nội bộ (`metadata.uid`):** mã duy nhất do Catalog/database tạo khi entity được ghi nhận. Đây là trường đầu ra, có thể thay đổi theo vòng đời lưu trữ và không nên dùng làm định danh tham chiếu bền vững.

Mục tiêu của bài học là hiểu cách bộ ba định danh hoạt động, cách viết EntityRef đầy đủ và rút gọn, quy tắc namespace mặc định, vai trò của `metadata.uid`, và cách chọn đúng định danh khi viết `catalog-info.yaml`, xây quan hệ hoặc gọi Catalog API.

## 2. Entity trong Software Catalog có cấu trúc nào?

Một entity là bản ghi mô tả một đối tượng trong hệ sinh thái phần mềm. Descriptor thường được viết bằng YAML trong tệp `catalog-info.yaml`, sau đó Catalog tiếp nhận và xử lý thành entity đầu ra.

Ví dụ một Component:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  namespace: payments
  title: Payment API
  description: Dịch vụ xử lý thanh toán
spec:
  type: service
  lifecycle: production
  owner: group:default/team-payments
  system: system:payments/payment-platform
~~~

Các trường ở phần đầu có ý nghĩa khác nhau:

| Trường | Ý nghĩa | Có tham gia định danh entity? |
| --- | --- | --- |
| `apiVersion` | Phiên bản định dạng descriptor | Không |
| `kind` | Loại entity, ví dụ `Component`, `API`, `Group` | Có |
| `metadata.namespace` | Không gian tên của entity | Có |
| `metadata.name` | Tên kỹ thuật của entity | Có |
| `metadata.title` | Tên thân thiện để hiển thị trên UI | Không |
| `metadata.uid` | UID do Catalog/database sinh trong entity đầu ra | Không thuộc EntityRef |
| `metadata.etag` | Giá trị opaque thay đổi theo cập nhật, phục vụ kiểm soát phiên bản/cập nhật | Không |
| `spec` | Dữ liệu nghiệp vụ tùy theo kind | Không trực tiếp |

Với ví dụ trên, định danh logic đầy đủ là:

~~~text
component:payments/payment-api
~~~

Ở đây `Component` được chuyển thành dạng chuẩn hóa `component`; namespace là `payments`; name là `payment-api`. `title: Payment API` chỉ thay đổi cách hiển thị, không thay đổi định danh.

## 3. Entity reference là bộ ba kind, namespace, name

Backstage xác định duy nhất một entity trong Catalog bằng ba thành phần:

~~~text
      kind          namespace        name
        |               |              |
        v               v              v
  component       : payments      / payment-api
  <---------------- EntityRef ---------------->
  component:payments/payment-api
~~~

Mỗi phần giải quyết một kiểu trùng lặp:

- **Kind** phân biệt loại đối tượng. `component:default/payment-api` khác `api:default/payment-api`, dù cùng namespace và name.
- **Namespace** phân vùng tên trong cùng kind. `component:payments/payment-api` khác `component:default/payment-api`.
- **Name** xác định đối tượng cụ thể bên trong một cặp kind và namespace.

Vì vậy, Catalog cho phép các entity có cùng name nếu chúng khác kind hoặc namespace. Quy tắc duy nhất là name phải duy nhất trong phạm vi một kind và một namespace tại cùng thời điểm.

### 3.1. EntityRef dạng chuỗi

Định dạng chuỗi tổng quát:

~~~text
[<kind>:][<namespace>/]<name>
~~~

Trong đó:

- `kind:` là phần tùy chọn, theo sau bởi dấu hai chấm.
- `namespace/` là phần tùy chọn, theo sau bởi dấu gạch chéo.
- `name` là phần bắt buộc.

Ví dụ:

| Chuỗi | Ý nghĩa |
| --- | --- |
| `component:payments/payment-api` | Đầy đủ kind, namespace và name |
| `payments/payment-api` | Có namespace và name; kind được suy ra từ ngữ cảnh |
| `component:payment-api` | Có kind và name; namespace lấy theo mặc định của ngữ cảnh |
| `payment-api` | Chỉ có name; kind và namespace phụ thuộc ngữ cảnh |

Các dạng rút gọn hữu ích trong descriptor YAML vì một số field đã biết trước kind hoặc namespace mặc định. Nhưng khi gửi EntityRef qua API, event, protocol, lưu trữ hoặc tích hợp với hệ thống khác, hãy dùng **đầy đủ cả ba phần** để không phụ thuộc vào ngữ cảnh của bên nhận.

### 3.2. Chuẩn hóa chữ hoa/thường

Entity name và namespace được so sánh không phân biệt chữ hoa/thường. Trong EntityRef chuẩn để trao đổi giữa hệ thống, Backstage khuyến nghị chuyển cả ba phần về chữ thường theo locale `en-US`. Bên nhận cũng nên xử lý tham chiếu không phân biệt chữ hoa/thường để tránh lỗi khi bên gửi không tuân thủ quy ước.

Ví dụ, các chuỗi sau được hiểu là cùng một định danh sau chuẩn hóa:

~~~text
Component:Payments/Payment-API
component:payments/payment-api
COMPONENT:PAYMENTS/PAYMENT-API
~~~

Trong code, dùng hàm chuẩn hóa của Backstage thay vì tự viết logic lowercase vì hàm có thể xử lý cả namespace mặc định:

~~~ts
import { stringifyEntityRef } from '@backstage/catalog-model';

const entityRef = stringifyEntityRef({
  kind: 'Component',
  namespace: 'Payments',
  name: 'Payment-API',
});

// component:payments/payment-api
~~~

### 3.3. Quy tắc hợp lệ của name và namespace

Theo quy tắc mặc định của Catalog:

| Thành phần | Quy tắc mặc định |
| --- | --- |
| Entity name | Từ 1 đến 63 ký tự; gồm chữ và số, có thể phân tách bằng `-`, `_` hoặc `.` |
| Namespace | Tối đa 63 ký tự; gồm chữ và số, có thể phân tách bằng dấu gạch ngang `-` |
| Tính duy nhất | Name duy nhất trong từng cặp kind + namespace |
| Chữ hoa/thường | So sánh không phân biệt; namespace được hiển thị dạng chữ thường ở hầu hết nơi |

Các quy tắc tên có thể được cấu hình theo chính sách tổ chức. Do đó, khi tên entity bị từ chối, cần kiểm tra quy tắc của Catalog đang triển khai thay vì giả định mọi Backstage instance đều giữ nguyên bộ quy tắc mặc định.

## 4. Namespace và giá trị mặc định

Namespace là không gian tên mà entity thuộc về. Trường `metadata.namespace` trong descriptor là tùy chọn; nếu bỏ qua, entity được đặt vào namespace `default`.

Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: order-api
spec:
  type: service
  lifecycle: production
  owner: group:team-orders
~~~

Entity ở trên có định danh:

~~~text
component:default/order-api
~~~

Namespace cho phép nhiều ngữ cảnh nhập dữ liệu có cùng tên entity mà không xung đột. Chẳng hạn tổ chức có thể đồng bộ nhân sự từ HR vào namespace `default`, đồng thời nhập user/group từ GitHub Enterprise vào namespace `ghe`. Hai Group có cùng name vẫn có định danh khác nhau:

~~~text
group:default/platform
group:ghe/platform
~~~

### 4.1. Namespace không phải ranh giới phân quyền

Namespace chỉ giới hạn phạm vi duy nhất của name. Nó không tự tạo tenant, không cô lập dữ liệu và không cấp quyền truy cập. Nếu tổ chức dùng namespace để phân loại nguồn hoặc môi trường, vẫn phải thiết kế authorization và kiểm soát API riêng.

Không nên hiểu `payments`, `ghe` hoặc `default` là các vùng bảo mật chỉ vì chúng khác nhau. Một plugin hoặc người dùng có thể nhìn thấy entity nào còn phụ thuộc vào quyền và cấu hình truy cập của hệ thống.

### 4.2. Namespace mặc định của EntityRef phụ thuộc ngữ cảnh

Một điểm quan trọng: khi bỏ namespace khỏi EntityRef, giá trị mặc định không phải lúc nào cũng giống nhau. Nó được quyết định bởi field đang phân tích tham chiếu và ngữ cảnh gọi parser.

Ví dụ trong descriptor:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  namespace: payments
spec:
  type: service
  lifecycle: production
  owner: group:team-payments
  system: payment-platform
  providesApis:
    - payment-api
    - shared/refund-api
~~~

Các tham chiếu được diễn giải theo ngữ cảnh field:

| Field | Chuỗi được viết | EntityRef được diễn giải |
| --- | --- | --- |
| `spec.owner` | `group:team-payments` | `group:default/team-payments` |
| `spec.system` | `payment-platform` | `system:payments/payment-platform` |
| `spec.providesApis` | `payment-api` | `api:payments/payment-api` |
| `spec.providesApis` | `shared/refund-api` | `api:shared/refund-api` |

Trong các field owner, kind được chỉ rõ hoặc mặc định là Group/User theo schema; namespace mặc định của owner là `default`. Trong các quan hệ như system và providesApis, kind có thể được suy ra từ field và namespace mặc định theo entity nguồn. Vì vậy, không nên áp dụng một quy tắc “thiếu namespace luôn là default” cho mọi tham chiếu.

Khi muốn code dễ đọc và tránh nhầm namespace, hãy ghi đầy đủ EntityRef ngay trong descriptor:

~~~yaml
spec:
  owner: group:default/team-payments
  system: system:payments/payment-platform
  providesApis:
    - api:payments/payment-api
    - api:shared/refund-api
~~~

## 5. UID nội bộ: metadata.uid là gì?

`metadata.uid` là mã định danh duy nhất toàn cục được Catalog/database tự sinh khi entity lần đầu được đưa vào cơ sở dữ liệu. Trường này được cung cấp trong entity đầu ra khi đọc từ Catalog; nó **không phải dữ liệu đầu vào mà người viết `catalog-info.yaml` tự đặt**.

Ví dụ response Catalog có thể chứa:

~~~json
{
  "kind": "Component",
  "metadata": {
    "uid": "2152f463-549d-4d8d-a94d-ce2b7676c6e2",
    "namespace": "payments",
    "name": "payment-api",
    "title": "Payment API"
  },
  "spec": {
    "type": "service",
    "lifecycle": "production",
    "owner": "group:default/team-payments"
  }
}
~~~

UID có vẻ phù hợp để làm khóa vì nó duy nhất toàn cục. Tuy nhiên, Backstage cảnh báo không xem UID là định danh ổn định và không dùng nó làm tham chiếu bên ngoài.

Ví dụ: một entity được đăng ký từ `catalog-info.yaml`, sau đó location chứa entity bị unregister. Nếu cùng descriptor được đăng ký lại, Catalog có thể tạo UID mới dù `kind`, `namespace` và `name` vẫn giữ nguyên. Người dùng nhìn thấy cùng một entity logic, nhưng UID nội bộ đã đổi.

Vì thế:

- Không ghi `metadata.uid` vào file `catalog-info.yaml`.
- Không dùng UID làm khóa bền vững trong cấu hình tích hợp, event hoặc dữ liệu nghiệp vụ bên ngoài.
- Không lưu URL liên kết dài hạn dựa vào UID nếu có thể dùng EntityRef.
- Dùng EntityRef đầy đủ để nhận diện entity xuyên hệ thống.

### 5.1. UID vẫn có mục đích trong Catalog API

Catalog API có endpoint tra cứu theo UID, ví dụ:

~~~http
GET /api/catalog/entities/by-uid/{uid}
~~~

Endpoint này hữu ích khi một quy trình đã có UID từ kết quả Catalog và cần lấy bản ghi tương ứng. API cũng có thao tác xóa entity theo UID trong một số trường hợp như xử lý entity mồ côi.

Tuy nhiên, sự tồn tại của endpoint `by-uid` không biến UID thành định danh bền vững. Entity đang được một Location hoặc nguồn dữ liệu sống quản lý có thể xuất hiện trở lại sau khi bị xóa. Để gỡ một entity đang được nguồn quản lý, thông thường phải unregister Location hoặc điều chỉnh nguồn dữ liệu tạo ra nó.

### 5.2. Phân biệt UID và etag

Entity output còn có thể chứa `metadata.etag`. ETag là chuỗi opaque thay đổi khi entity được cập nhật, thường dùng để kiểm soát thao tác cập nhật/xóa theo phiên bản và tránh ghi đè dữ liệu đã thay đổi.

| Trường | Vai trò | Có dùng làm định danh logic? |
| --- | --- | --- |
| `metadata.uid` | UID do database sinh | Không |
| `metadata.etag` | Dấu phiên bản thay đổi theo cập nhật | Không |
| `kind + namespace + name` | EntityRef logic của Catalog | Có |
| `metadata.title` | Nhãn hiển thị thân thiện | Không |

Đừng nhầm một chuỗi duy nhất hoặc khó đoán với một định danh có ý nghĩa và ổn định. UID dùng cho thao tác nội bộ/API cụ thể; etag dùng để kiểm soát phiên bản; EntityRef dùng để xác định entity.

## 6. EntityRef trong quan hệ giữa các entity

Software Catalog dùng EntityRef để mô tả quan hệ như sở hữu, thuộc system, cung cấp API hoặc phụ thuộc tài nguyên.

Ví dụ Component thanh toán:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  namespace: payments
  description: Dịch vụ xử lý giao dịch thanh toán
spec:
  type: service
  lifecycle: production
  owner: group:default/team-payments
  system: system:payments/payment-platform
  providesApis:
    - api:payments/payment-api
  consumesApis:
    - api:shared/customer-api
  dependsOn:
    - resource:payments/payment-db
    - component:payments/payment-ledger
~~~

Các EntityRef cần có entity tương ứng trong Catalog để tạo nên đồ thị quan hệ đầy đủ. Ví dụ:

| EntityRef | Entity đích | Vai trò |
| --- | --- | --- |
| `group:default/team-payments` | Group | Nhóm sở hữu component |
| `system:payments/payment-platform` | System | Hệ thống chứa component |
| `api:payments/payment-api` | API | API do component cung cấp |
| `api:shared/customer-api` | API | API component sử dụng |
| `resource:payments/payment-db` | Resource | Database phụ thuộc |
| `component:payments/payment-ledger` | Component | Component phụ thuộc |

Catalog có thể tạo quan hệ như `ownedBy`, `partOf`, `providesApi`, `consumesApi` và `dependsOn` từ những khai báo này. Các quan hệ được biểu diễn bằng target EntityRef đầy đủ, giúp UI và API nối đúng entity ngay cả khi name trùng nhau giữa namespace hoặc kind.

Lưu ý: `spec.owner` mô tả trách nhiệm sở hữu trong Catalog. Nó hữu ích để người dùng biết nhóm liên hệ và ai chịu trách nhiệm duy trì phần mềm, nhưng tự nó không phải chính sách phân quyền cho runtime, Kubernetes hoặc cloud.

## 7. Dạng compound reference và các hàm hỗ trợ

Ngoài chuỗi, EntityRef có thể được biểu diễn bằng object:

~~~ts
const ref = {
  kind: 'Component',
  namespace: 'payments',
  name: 'payment-api',
};
~~~

Đây là dạng **compound reference**. Có thể gặp nó trong code Backstage, nhưng khi truyền qua protocol hoặc giữa plugin với hệ thống ngoài, dạng chuỗi thường rõ ràng và dễ vận chuyển hơn.

### 7.1. Phân tích EntityRef

`parseEntityRef` chuyển chuỗi thành object gồm kind, namespace và name. Có thể truyền giá trị mặc định cho những phần bị lược bỏ:

~~~ts
import { parseEntityRef } from '@backstage/catalog-model';

const ref = parseEntityRef('team-payments', {
  defaultKind: 'Group',
  defaultNamespace: 'default',
});

// {
//   kind: 'Group',
//   namespace: 'default',
//   name: 'team-payments'
// }
~~~

Không nên phân tích EntityRef bằng cách tự `split(':')` hoặc `split('/')` ở mọi nơi. Cú pháp rút gọn phụ thuộc ngữ cảnh; hàm parser có thể xử lý quy tắc mặc định và định dạng hợp lệ.

### 7.2. Tạo EntityRef chuẩn

`stringifyEntityRef` chuyển object hoặc entity thành chuỗi chuẩn, chuyển các phần về chữ thường và thêm namespace mặc định nếu cần:

~~~ts
import { stringifyEntityRef } from '@backstage/catalog-model';

const ref = stringifyEntityRef({
  kind: 'Component',
  namespace: 'Payments',
  name: 'Payment-API',
});

// component:payments/payment-api
~~~

Khi xây API client, event publisher hoặc lưu EntityRef trong dữ liệu tích hợp, hãy tạo giá trị bằng hàm này. Điều đó giảm lỗi do viết hoa/thường không nhất quán và thiếu namespace.

### 7.3. So sánh EntityRef

Khi cần so sánh hai EntityRef, không nên so sánh chuỗi thô do có thể khác kiểu chữ hoặc khác cách viết tắt. Hãy chuẩn hóa hai giá trị về dạng đầy đủ trước khi so sánh hoặc dùng helper so sánh tương ứng trong package `@backstage/catalog-model`.

Ví dụ về ý tưởng:

~~~ts
const left = stringifyEntityRef({
  kind: 'Component',
  namespace: 'payments',
  name: 'payment-api',
});

const right = stringifyEntityRef({
  kind: 'component',
  namespace: 'Payments',
  name: 'Payment-API',
});

const sameEntity = left === right; // true
~~~

Trong ứng dụng thật, nếu đang làm việc với object Entity, nên dùng helper chuẩn của catalog model để lấy và so sánh reference thay vì sao chép logic chuẩn hóa vào nhiều package.

## 8. EntityRef trong Catalog API

Các endpoint đọc entity theo định danh logic sử dụng đầy đủ bộ ba:

~~~http
GET /api/catalog/entities/by-name/{kind}/{namespace}/{name}
~~~

Ví dụ:

~~~http
GET /api/catalog/entities/by-name/component/payments/payment-api
~~~

Khi cần lấy nhiều entity theo tham chiếu, có thể dùng endpoint batch:

~~~http
POST /api/catalog/entities/by-refs
Content-Type: application/json

{
  "entityRefs": [
    "component:payments/payment-api",
    "api:shared/customer-api",
    "group:default/team-payments"
  ],
  "fields": [
    "kind",
    "metadata.namespace",
    "metadata.name",
    "spec",
    "relations"
  ]
}
~~~

Nếu cần tìm entity theo UID, Catalog có endpoint riêng `/entities/by-uid/{uid}`. Hai kiểu truy vấn giải quyết hai mục đích khác nhau:

| API | Đầu vào | Trường hợp sử dụng |
| --- | --- | --- |
| `by-name/{kind}/{namespace}/{name}` | EntityRef logic đầy đủ | Tra cứu một entity theo định danh chuẩn |
| `by-refs` | Danh sách EntityRef | Lấy một nhóm entity đã biết |
| `by-uid/{uid}` | UID từ entity output | Tra cứu bản ghi theo UID trong quy trình đã có UID |

Các route ví dụ trên giả định Catalog API được expose dưới prefix `/api/catalog` theo cấu hình backend thông dụng. Khi triển khai có thể có base URL hoặc proxy khác; cần dùng đúng URL của backend instance.

## 9. Lỗi định danh thường gặp

| Tình huống | Vì sao sai hoặc nguy hiểm | Cách xử lý |
| --- | --- | --- |
| Chỉ lưu `metadata.name` | Có thể trùng giữa kind hoặc namespace | Lưu EntityRef đầy đủ |
| Dùng `metadata.title` làm khóa | Title chỉ dành cho hiển thị, có thể thay đổi và trùng | Dùng `metadata.name` trong bộ ba định danh |
| Dùng `metadata.uid` làm khóa bên ngoài | UID có thể đổi khi unregister và register lại | Dùng EntityRef |
| Bỏ namespace trong tích hợp | Bên nhận có thể suy ra namespace khác | Gửi `kind:namespace/name` |
| Giả định namespace luôn là `default` | Một số field mặc định namespace theo entity nguồn | Ghi rõ namespace hoặc truyền context khi parse |
| Viết khác kiểu chữ giữa các hệ thống | So sánh chuỗi thô có thể thất bại | Dùng `stringifyEntityRef` |
| Đổi tên entity nhưng giữ reference cũ | EntityRef mới đã thay đổi | Cập nhật tất cả tham chiếu tới entity |
| Coi namespace là tenant bảo mật | Namespace chỉ phân biệt tên | Dùng authorization và isolation riêng |
| Ghi `uid` vào YAML đầu vào | UID do Catalog sinh, không phải trường người dùng cung cấp | Xóa khỏi descriptor, đọc UID từ API nếu quy trình cần |

### Tình huống: hai dịch vụ cùng tên

Giả sử Catalog có:

~~~text
component:default/payment-api
component:payments/payment-api
api:payments/payment-api
~~~

Ba entity trên có thể cùng tồn tại vì bộ ba định danh khác nhau. Nếu một Software Template chỉ nhận `payment-api` rồi lưu vào hệ thống ngoài, hệ thống đó không đủ thông tin để biết đang nói đến entity nào. Template nên yêu cầu hoặc tạo ra EntityRef đầy đủ, chẳng hạn:

~~~yaml
parameters:
  - title: Entity cần liên kết
    required:
      - entityRef
    properties:
      entityRef:
        title: Entity reference
        type: string
        description: Ví dụ component:payments/payment-api
~~~

Trong template thực tế, có thể dùng picker hoặc validation chuyên biệt thay cho input string tự do để người dùng chọn entity đã tồn tại. Dù giao diện nhập liệu thế nào, giá trị được lưu và gửi qua hệ thống khác vẫn nên là EntityRef chuẩn.

## 10. Nguyên tắc thiết kế định danh cho DEVOPS_BACKSTAGE

1. **Dùng EntityRef làm định danh logic:** luôn ưu tiên `kind:namespace/name` khi lưu hoặc trao đổi entity giữa plugin và hệ thống.
2. **Dùng namespace có chủ đích:** để entity ở `default` khi không có nhu cầu phân biệt nguồn; tạo namespace bổ sung khi có nguy cơ trùng tên hoặc cần nhóm nguồn dữ liệu.
3. **Không dùng namespace thay cho quyền:** phân quyền phải được cấu hình riêng.
4. **Không phụ thuộc UID:** UID chỉ hữu ích trong một số thao tác API nội bộ đã có giá trị UID; không dùng làm khóa dài hạn.
5. **Giữ name ổn định:** đổi name hoặc namespace sẽ thay EntityRef và có thể làm đứt các quan hệ, URL hoặc dữ liệu tích hợp.
6. **Chuẩn hóa ở ranh giới hệ thống:** dùng `parseEntityRef` và `stringifyEntityRef` thay vì tự tách chuỗi.
7. **Phân biệt title và name:** title phục vụ con người; name phục vụ định danh kỹ thuật.
8. **Xác minh entity đích:** kiểm tra owner, system, API hoặc resource tham chiếu đã được nạp vào Catalog.
9. **Không gán UID trong descriptor:** để Catalog tự quản lý metadata đầu ra.
10. **Thiết kế migration khi đổi định danh:** cập nhật tất cả EntityRef tham chiếu và các tích hợp phụ thuộc trước khi đổi name/namespace.

## 11. Bài thực hành định hướng

Giả sử tổ chức có hai nguồn dữ liệu: danh mục nhân sự nội bộ và GitHub Enterprise. Cả hai đều có nhóm tên `platform`. Đồng thời, hai nhóm sản phẩm đều có component `payment-api`.

Hãy thực hiện:

1. Xác định các EntityRef cho hai Group `platform` thuộc namespace `default` và `ghe`.
2. Tạo hai Component cùng tên `payment-api` nhưng thuộc namespace khác nhau.
3. Viết descriptor cho component ở namespace `payments`, chỉ rõ owner trong namespace `default`, system trong namespace `payments`, API trong namespace `shared`.
4. Phân tích các dạng rút gọn `team-payments`, `group:team-payments`, `shared/customer-api` và `api:shared/customer-api` trong ngữ cảnh tương ứng.
5. Dùng `parseEntityRef` và `stringifyEntityRef` để tạo EntityRef chuẩn chữ thường.
6. Đọc entity từ Catalog API, quan sát `metadata.uid` và `metadata.etag`; giải thích tại sao không dùng hai trường này làm định danh logic.
7. Thử unregister rồi đăng ký lại cùng một descriptor và so sánh UID mới với EntityRef.
8. Dùng API `by-name` để tra cứu entity bằng bộ ba kind, namespace, name.

**Kết quả mong đợi:** người học giải thích được tại sao EntityRef gồm ba thành phần, vì sao namespace ảnh hưởng đến tính duy nhất, cách Backstage suy ra giá trị mặc định theo ngữ cảnh, và vì sao UID nội bộ không thay thế EntityRef trong quan hệ hay tích hợp dài hạn.

## Tài liệu tham khảo

- [Backstage – Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage – Entity References](https://backstage.io/docs/features/software-catalog/references/)
- [Backstage – Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/)
- [Backstage – Get Entity by Name](https://backstage.io/docs/features/software-catalog/api/get-entity-by-name/)
- [Backstage – stringifyEntityRef API](https://backstage.io/api/stable/functions/_backstage_catalog-model.index.stringifyEntityRef.html)
- [Backstage – parseEntityRef API](https://backstage.io/api/next/functions/_backstage_catalog-model.index.parseEntityRef.html)
