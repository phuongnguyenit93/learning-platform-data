# Sử dụng entity reference đầy đủ hoặc rút gọn trong Backstage

## 1. Entity reference dùng để làm gì?

**Software Catalog** của Backstage lưu trữ các entity mô tả phần mềm và những thành phần liên quan như Component, API, System, Resource, Group và User. Các entity liên kết với nhau qua những trường tham chiếu: một Component thuộc về một Group sở hữu, nằm trong một System, phụ thuộc vào Resource hoặc cung cấp một API.

Để những liên kết này không phụ thuộc vào tên hiển thị hay vị trí của file YAML, Backstage sử dụng **entity reference** — một định danh có cấu trúc xác định chính xác entity được nhắc tới. Ví dụ:

```text
component:default/payments-api
group:default/platform-team
system:default/payments
api:default/payments-http
```

Trong module **DEVOPS_BACKSTAGE**, Catalog là nền tảng kết nối metadata sở hữu với Software Templates, TechDocs và các tích hợp DevOps. Khi template tạo service mới, nó cần ghi đúng owner; khi người dùng xem một Component, portal cần tìm đúng System, API hoặc Resource liên quan. Entity reference giúp các plugin trao đổi những định danh ổn định theo cùng một quy ước.

Một entity reference không phải tên hiển thị, URL repository, đường dẫn YAML hay ID tự sinh của database. Nó xác định entity theo ba thành phần: **kind**, **namespace** và **name**.

## 2. Cấu trúc của entity reference

Dạng đầy đủ của một entity reference là:

```text
<kind>:<namespace>/<name>
```

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `kind` | Loại entity trong Catalog | `component`, `group`, `user`, `system`, `api`, `resource` |
| `namespace` | Không gian tên để phân biệt entity cùng kind và name | `default`, `payments`, `platform` |
| `name` | Tên định danh entity trong namespace và kind đó | `payments-api`, `platform-team`, `payments` |

Ví dụ `component:default/payments-api` được đọc như sau: entity có kind `Component`, thuộc namespace `default`, tên `payments-api`.

Ba thành phần kết hợp tạo thành định danh. Vì thế, các reference dưới đây có thể chỉ tới những entity khác nhau:

```text
component:default/payments-api
component:payments/payments-api
resource:default/payments-api
```

Hai dòng đầu khác namespace; dòng thứ ba khác kind. Không thể dùng riêng `payments-api` để phân biệt cả ba trường hợp.

### Namespace `default`

Backstage dùng namespace mặc định là `default` khi entity không khai báo namespace. Do đó, một entity descriptor như sau:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
```

có định danh đầy đủ:

```text
component:default/payments-api
```

Nếu khai báo `metadata.namespace: payments`, định danh đầy đủ sẽ là `component:payments/payments-api`. Namespace là một phần của identity, không phải nhãn trang trí. Khi nhiều nhóm quản lý entity cùng tên, namespace giúp tránh va chạm và làm rõ phạm vi quản lý.

## 3. Reference đầy đủ và reference rút gọn

Backstage cho phép một số dạng viết tắt khi ngữ cảnh đã xác định kind hoặc namespace mặc định. Việc rút gọn không thay đổi entity đích nếu các giá trị mặc định được áp dụng đúng.

| Dạng viết | Ví dụ | Cách hiểu |
| --- | --- | --- |
| Đầy đủ | `component:default/payments-api` | Có đủ kind, namespace và name |
| Bỏ namespace | `component:payments-api` | Kind là `component`, namespace được hiểu là `default` |
| Bỏ kind | `default/payments-api` | Namespace là `default`, kind lấy từ ngữ cảnh hoặc `defaultKind` |
| Chỉ name | `payments-api` | Kind và namespace đều phải được xác định từ ngữ cảnh hoặc giá trị mặc định |

Một reference rút gọn chỉ an toàn khi bên đọc biết rõ các giá trị mặc định. Ví dụ, `payments-api` trong một trường đang chờ `Component` có thể được hiểu là `component:default/payments-api`; cùng chuỗi đó trong một trường chờ `API` có thể được hiểu thành `api:default/payments-api`.

Vì vậy:

- Dùng reference đầy đủ trong metadata liên kết giữa entity, dữ liệu được lưu lâu dài, tích hợp backend và những nơi có thể mất ngữ cảnh.
- Dùng reference rút gọn khi giao diện hoặc API đã quy định rõ kind/namespace mặc định và người nhập hiểu được quy ước.
- Không loại bỏ namespace hoặc kind khỏi một giá trị chỉ vì hiện tại repository chỉ có một entity trùng tên. Sau này Catalog có thể chứa entity cùng tên ở namespace khác.

## 4. Entity reference xuất hiện ở đâu trong Software Catalog?

Reference thường xuất hiện trong `spec` của entity descriptor để tạo quan hệ giữa các entity. Ví dụ một Component của hệ thống thanh toán:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: default
  description: API xử lý thanh toán
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
  system: system:default/payments
  dependsOn:
    - component:default/customer-profile
    - resource:default/payments-db
  providesApis:
    - api:default/payments-http
```

Trong ví dụ này:

- `spec.owner` trỏ tới Group chịu trách nhiệm sở hữu Component.
- `spec.system` trỏ tới System mà Component thuộc về.
- `spec.dependsOn` liệt kê các Component hoặc Resource mà service phụ thuộc.
- `spec.providesApis` trỏ tới API mà Component cung cấp.
- Annotation TechDocs cho biết nơi chứa tài liệu được build theo cấu hình TechDocs của repository.

Các reference trên chỉ tạo được quan hệ Catalog có ý nghĩa khi entity đích được Catalog nhận diện và các loại quan hệ được hỗ trợ. Viết đúng chuỗi reference không tự tạo entity còn thiếu; Catalog cần ingest descriptor tương ứng qua location hoặc provider đã cấu hình.

### Quan hệ giữa entity

```mermaid
flowchart TD
    G[Group<br/>group:default/platform-team] -->|owns| C[Component<br/>component:default/payments-api]
    S[System<br/>system:default/payments] -->|groups| C
    C -->|dependsOn| D[Component<br/>component:default/customer-profile]
    C -->|dependsOn| R[Resource<br/>resource:default/payments-db]
    C -->|providesApis| A[API<br/>api:default/payments-http]
```

Nhờ reference, Catalog có thể tạo các relation để người dùng duyệt từ owner tới các service do nhóm phụ trách, từ System tới các Component, hoặc từ Component tới dependency và API liên quan. Đây là cơ sở để dashboard ownership và trải nghiệm developer portal phản ánh cùng một đồ thị phần mềm.

## 5. Parse và stringify reference trong TypeScript

Trong plugin, nên dùng các hàm của package `@backstage/catalog-model` để phân tích và tạo entity reference. Tránh tự tách chuỗi bằng `split(':')` hoặc `split('/')`, vì reference có thể ở dạng rút gọn và cần áp dụng default kind/namespace.

### Phân tích reference đầy đủ

```ts
import { parseEntityRef } from '@backstage/catalog-model';

const ref = parseEntityRef('component:default/payments-api');

console.log(ref.kind);
console.log(ref.namespace); // default
console.log(ref.name);      // payments-api
```

`parseEntityRef` chuyển chuỗi thành đối tượng có các trường `kind`, `namespace` và `name`. Với reference rút gọn, truyền default rõ ràng để kết quả không phụ thuộc vào giả định ngầm:

```ts
import { parseEntityRef } from '@backstage/catalog-model';

const ref = parseEntityRef('payments-api', {
  defaultKind: 'Component',
  defaultNamespace: 'default',
});
```

Ở đây, chuỗi `payments-api` được diễn giải trong ngữ cảnh Component thuộc namespace `default`. Nếu caller không biết chắc kind hoặc namespace, hãy yêu cầu reference đầy đủ thay vì đoán.

### Chuyển đối tượng thành reference đầy đủ

Khi có entity object và cần tạo chuỗi định danh để lưu hoặc truyền sang API khác, dùng `stringifyEntityRef`:

```ts
import { stringifyEntityRef } from '@backstage/catalog-model';

const entityRef = stringifyEntityRef({
  kind: 'Component',
  namespace: 'default',
  name: 'payments-api',
});

// component:default/payments-api
```

Với entity lấy từ Catalog, có thể tạo reference từ các trường định danh của nó:

```ts
import { stringifyEntityRef } from '@backstage/catalog-model';
import type { Entity } from '@backstage/catalog-model';

export function toEntityRef(entity: Entity): string {
  return stringifyEntityRef({
    kind: entity.kind,
    namespace: entity.metadata.namespace ?? 'default',
    name: entity.metadata.name,
  });
}
```

`stringifyEntityRef` giúp định dạng theo quy ước chung và giảm nguy cơ tạo chuỗi sai do thiếu thành phần. Trong ứng dụng thực tế, ưu tiên các helper của catalog model thay vì tự xây dựng reference bằng nối chuỗi.

### So sánh entity reference

Không so sánh entity object với một chuỗi reference hoặc chỉ so sánh `metadata.name`. Hãy chuẩn hóa cả hai về cùng định dạng trước khi so sánh:

```ts
import {
  parseEntityRef,
  stringifyEntityRef,
} from '@backstage/catalog-model';

const selected = parseEntityRef('component:default/payments-api');
const current = {
  kind: 'Component',
  namespace: 'default',
  name: 'payments-api',
};

const isSameEntity =
  stringifyEntityRef(selected) === stringifyEntityRef(current);
```

Kết quả so sánh chỉ có ý nghĩa khi cả hai giá trị được diễn giải với cùng quy tắc chuẩn hóa. Nếu dữ liệu đến từ nguồn người dùng nhập, cần validate và xử lý lỗi parse trước khi sử dụng.

## 6. Dùng reference đầy đủ trong entity YAML

Với dữ liệu được lưu trong Catalog, nên ghi rõ kind và namespace của các entity liên quan. Ví dụ Group sở hữu service:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: platform-team
  namespace: default
spec:
  type: team
  profile:
    displayName: Platform Team
  children: []
```

Entity Component tham chiếu Group bằng reference đầy đủ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: default
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
```

Giá trị `metadata.name` là `platform-team`, còn `profile.displayName` là `Platform Team`. `spec.owner` phải trỏ tới entity định danh `Group`, không phải chuỗi display name. Hai giá trị có mục đích khác nhau: display name dành cho người dùng, entity reference dành cho quan hệ máy có thể phân giải.

Khi owner là một User thay vì Group, reference phải nêu đúng kind và namespace của User. Trong nhiều tổ chức, Group được dùng làm owner để tránh gắn ownership vào một cá nhân; lựa chọn mô hình nào phụ thuộc quy trình quản trị và danh tính của tổ chức.

## 7. Entity reference trong Software Templates

Software Templates thường yêu cầu người tạo chọn owner cho service mới. Backstage Scaffolder có thể dùng trường `OwnerPicker` để người dùng chọn entity từ Catalog. Ví dụ phần schema của template:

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
        title: Nhóm sở hữu
        type: string
        ui:field: OwnerPicker
        ui:options:
          catalogFilter:
            kind: Group
```

Giá trị `owner` do picker trả về là entity reference, thường ở dạng đầy đủ. Template có thể truyền giá trị đó vào descriptor được sinh ra:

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

Ví dụ minh họa cú pháp template và field picker; cần bảo đảm phiên bản Scaffolder và schema UI của repository hỗ trợ field/options đang dùng. Với custom picker hoặc input text thông thường, đừng giả định người dùng đã chọn một entity hợp lệ. Cần xác minh reference được trả về có đúng kind, namespace và entity tồn tại theo quy trình Catalog của tổ chức.

Khi template tạo repository, metadata owner được ghi vào `catalog-info.yaml`. Catalog ingest descriptor đó để liên kết Component với Group; trang entity và dashboard ownership sau đó dùng cùng reference. Nếu template lưu display name như `Platform Team` vào `spec.owner`, quan hệ có thể không phân giải được.

## 8. Reference đầy đủ trong API và giao diện plugin

API giữa các plugin nên truyền entity reference thay vì chỉ truyền tên. Ví dụ, backend endpoint có thể nhận query parameter `entityRef` để xác định entity cần thao tác:

```text
GET /api/portal/service-health?entityRef=component%3Adefault%2Fpayments-api
```

Trong URL, ký tự `:` và `/` được URL-encode. Backend cần parse giá trị, xác thực định dạng và kiểm tra caller có quyền xem dữ liệu entity đó. Entity reference là định danh, **không phải bằng chứng phân quyền**; biết reference của một service không có nghĩa người dùng được phép truy cập mọi thông tin liên quan.

Ở frontend, khi người dùng chọn một entity từ Catalog, có thể tạo chuỗi định danh từ object trước khi gọi API:

```tsx
import type { Entity } from '@backstage/catalog-model';
import { stringifyEntityRef } from '@backstage/catalog-model';

export function openServiceHealth(entity: Entity) {
  const entityRef = stringifyEntityRef({
    kind: entity.kind,
    namespace: entity.metadata.namespace ?? 'default',
    name: entity.metadata.name,
  });

  return fetch(
    `/api/portal/service-health?entityRef=${encodeURIComponent(entityRef)}`,
  );
}
```

Đoạn code tập trung minh họa việc truyền identity. Ứng dụng Backstage thực tế nên dùng API discovery/fetch phù hợp của nền tảng để xử lý base URL, authentication và các middleware; không hardcode origin hoặc bỏ qua API client của hệ thống.

## 9. Lỗi thường gặp khi dùng reference

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Entity relation không xuất hiện | `spec.owner`, `spec.system` hoặc dependency trỏ sai reference | Kiểm tra kind, namespace và name của entity đích |
| Reference chỉ có name nhưng parse sai kind | Caller không truyền `defaultKind` phù hợp | Dùng reference đầy đủ hoặc đặt default kind rõ ràng |
| Entity được tạo trong namespace khác dự kiến | `metadata.namespace` khác `default` hoặc bị bỏ qua khi tạo reference | Kiểm tra namespace của entity nguồn và entity đích |
| Hai entity trùng tên gây chọn nhầm | Chỉ dùng `metadata.name` hoặc reference rút gọn | So sánh và lưu reference đầy đủ |
| Owner không được Catalog phân giải | Dùng display name hoặc Group chưa được ingest | Dùng `group:<namespace>/<name>` và xác nhận Group tồn tại |
| `parseEntityRef` ném lỗi | Chuỗi rỗng, sai cú pháp hoặc dữ liệu không hợp lệ | Validate input, xử lý lỗi parse và thông báo rõ cho người dùng |
| Reference bị ghép sai khi có slash/colon | Tự parse bằng `split` | Dùng `parseEntityRef` và `stringifyEntityRef` |
| Template tạo entity nhưng thiếu owner | Input tùy chọn hoặc custom field không trả reference | Đánh dấu owner bắt buộc và validate trước khi render descriptor |
| API tìm được entity nhưng người gọi không được phép xem | Nhầm entity reference với quyền truy cập | Enforce authentication/authorization ở backend |

### Phân biệt lỗi định dạng và lỗi phân giải

Hai trường hợp sau không giống nhau:

- **Reference sai cú pháp:** parser không thể diễn giải chuỗi thành kind, namespace và name.
- **Reference hợp lệ nhưng entity không tồn tại trong Catalog:** parser có thể phân tích thành công, nhưng Catalog không có entity tương ứng hoặc chưa ingest location chứa entity đó.

Trong xử lý lỗi, hãy báo đúng nguyên nhân. Sửa cú pháp không giải quyết việc thiếu entity; ngược lại, ingest thêm một entity không sửa được một chuỗi reference bị sai định dạng.

## 10. Thực hành với một quan hệ ownership

Thực hiện trong môi trường Backstage phát triển hoặc repository mẫu:

1. Tạo hoặc xác định một Group có `kind: Group`, `metadata.name: platform-team` và namespace `default`.
2. Tạo một Component có `metadata.name: payments-api` và `spec.owner: group:default/platform-team`.
3. Đăng ký location chứa các descriptor vào Catalog theo quy trình của môi trường.
4. Mở Catalog, tìm Component và kiểm tra quan hệ owner được hiển thị đúng Group.
5. Trong một TypeScript playground hoặc test của plugin, parse `component:default/payments-api` rồi stringify lại để kiểm tra reference đầy đủ.
6. Parse `payments-api` với `defaultKind: 'Component'` và `defaultNamespace: 'default'`; so sánh kết quả với reference đầy đủ.
7. Thử một reference sai cú pháp và một reference đúng cú pháp nhưng chưa có entity trong Catalog; quan sát hai loại lỗi khác nhau.
8. Nếu có Software Template, cấu hình OwnerPicker chỉ cho phép chọn Group và xác nhận descriptor được sinh ra lưu reference đầy đủ.

Ví dụ test đơn giản cho parse/stringify:

```ts
import {
  parseEntityRef,
  stringifyEntityRef,
} from '@backstage/catalog-model';

describe('entity reference', () => {
  it('round-trips a full reference', () => {
    const parsed = parseEntityRef('component:default/payments-api');
    expect(stringifyEntityRef(parsed)).toBe(
      'component:default/payments-api',
    );
  });

  it('resolves a short name using explicit defaults', () => {
    const parsed = parseEntityRef('payments-api', {
      defaultKind: 'Component',
      defaultNamespace: 'default',
    });
    expect(stringifyEntityRef(parsed)).toBe(
      'component:default/payments-api',
    );
  });
});
```

Đây là test minh họa cho package `@backstage/catalog-model`; cần chạy trong workspace có dependency và test runner đã cấu hình. Test parse/stringify kiểm tra định dạng và quy tắc mặc định, còn việc entity có thực sự tồn tại cần kiểm tra qua Catalog API hoặc integration test.

## 11. Quy tắc lựa chọn reference

| Ngữ cảnh | Cách dùng khuyến nghị | Lý do |
| --- | --- | --- |
| `spec.owner`, `spec.system`, `spec.dependsOn` | Reference đầy đủ | Dữ liệu được lưu và cần phân giải ổn định |
| Template OwnerPicker | Chấp nhận reference do picker trả về; kiểm tra kind/namespace theo yêu cầu | UI đã có ngữ cảnh lựa chọn từ Catalog |
| Ô nhập tên đơn giản | Chỉ cho phép dạng rút gọn nếu kind/default đã cố định và có validation | Tránh hiểu nhầm tên entity |
| API giữa frontend và backend | Reference đầy đủ | Không phụ thuộc default ẩn ở hai phía |
| So sánh hai entity | Parse/normalize rồi stringify cùng quy tắc | Không nhầm entity trùng name |
| Log hoặc audit | Ghi reference đầy đủ khi cần định danh entity | Dễ truy vết owner và đối tượng tác động |

Một quy ước hữu ích là **dùng reference đầy đủ làm dạng lưu trữ và trao đổi chuẩn**, chỉ chấp nhận reference rút gọn tại biên giao diện khi ngữ cảnh đã xác định. Quy tắc này giảm lỗi khi portal lớn dần, thêm namespace mới hoặc có nhiều plugin cùng trao đổi dữ liệu Catalog.

## 12. Checklist và tiêu chí hoàn thành

Trước khi đưa một entity reference vào Catalog hoặc plugin, hãy xác nhận:

- [ ] Biết rõ kind của entity đích (`Component`, `Group`, `System`, `API`, `Resource` hoặc loại phù hợp).
- [ ] Namespace của entity được xác định; không mặc định `default` nếu metadata khai báo namespace khác.
- [ ] Name lấy từ `metadata.name`, không lấy nhầm display name hoặc tên repository.
- [ ] Reference lưu trong metadata/contract có đủ kind, namespace và name.
- [ ] Nếu dùng dạng rút gọn, caller đã truyền `defaultKind`/`defaultNamespace` hoặc có ngữ cảnh tương đương rõ ràng.
- [ ] Code dùng `parseEntityRef` và `stringifyEntityRef`, không tự tách chuỗi.
- [ ] Entity đích đã được Catalog ingest; cú pháp hợp lệ không thay thế việc xác nhận entity tồn tại.
- [ ] API kiểm tra quyền truy cập riêng; entity reference không phải token hoặc permission.
- [ ] Software Template lưu owner reference đúng định dạng và kiểm tra loại entity được phép chọn.
- [ ] Có test cho reference đầy đủ, reference rút gọn, giá trị không hợp lệ và các namespace khác nhau khi cần.

Người học hoàn thành chủ đề **Software Catalog — Sử dụng entity reference đầy đủ hoặc rút gọn** khi có thể giải thích cấu trúc `kind:namespace/name`, xác định lúc nào có thể bỏ kind/namespace, dùng helper của `@backstage/catalog-model` để parse và stringify, và tạo được quan hệ owner giữa Component với Group. Đây là kỹ năng nền tảng để metadata sở hữu, Software Templates và các plugin trong **DEVOPS_BACKSTAGE** cùng tham chiếu chính xác một entity.
