# Đọc annotation managed-by-location và origin-location trong Backstage

## 1. Mục tiêu và bối cảnh

Software Catalog không chỉ lưu nội dung entity mà còn theo dõi **entity được đưa vào Catalog từ đâu và nguồn nào đang quản lý nó**. Thông tin provenance này đặc biệt hữu ích khi một entity được nạp từ Git repository, một Location trung gian, cấu hình khởi động của Backstage hoặc một hệ thống bên ngoài thông qua Entity Provider.

Backstage thể hiện thông tin đó qua hai annotation hệ thống:

- `backstage.io/managed-by-location`
- `backstage.io/managed-by-origin-location`

Tên chương trình học của bài gọi ngắn annotation thứ hai là “origin-location”. **Tên khóa chính thức trong Backstage là `backstage.io/managed-by-origin-location`**; không có khóa chuẩn `backstage.io/origin-location` tương đương trong danh sách well-known annotations hiện hành.

Bài học thuộc chương **Vòng đời entity** của module `DEVOPS_BACKSTAGE`. Sau khi hoàn thành, bạn có thể:

1. Đọc và diễn giải hai annotation provenance trên một entity đã được Catalog xử lý.
2. Phân biệt location đang trực tiếp cung cấp entity với location đăng ký ban đầu dẫn đến entity được tạo.
3. Nhận biết trường hợp hai giá trị bằng nhau và trường hợp khác nhau do delegation hoặc bootstrap.
4. Hiểu định dạng location reference và tránh phân tích chuỗi sai cách.
5. Dùng provenance để tìm nguồn metadata, điều tra lỗi và xác định thao tác cập nhật hoặc gỡ đăng ký phù hợp.
6. Phân biệt hai annotation này với `backstage.io/source-location`, `backstage.io/view-url` và `backstage.io/edit-url`.

## 2. Location reference và provenance trong Catalog

### 2.1. Location là điểm vào của dữ liệu

Backstage Catalog tiếp nhận entity thông qua các nguồn được đăng ký. Một nguồn có thể là:

- URL trỏ tới file descriptor trong Git.
- `Location` entity trỏ tới một hoặc nhiều descriptor khác.
- Vị trí cấu hình tĩnh trong `app-config.yaml`.
- Nguồn dữ liệu do Entity Provider cung cấp, chẳng hạn HR, LDAP hoặc hệ thống quản lý tài sản.

Catalog xử lý entity qua các giai đoạn ingestion, processing và stitching trước khi trả entity hoàn chỉnh qua API. Trong quá trình này, Catalog ghi nhận thông tin về nguồn quản lý để có thể theo dõi vòng đời entity.

Một **location reference** có dạng tổng quát:

```text
<type>:<target>
```

Ví dụ:

```text
url:https://github.com/acme/payments/blob/main/catalog-info.yaml
file:/workspace/backstage/catalog/payment-api.yaml
bootstrap:bootstrap
```

`type` cho biết loại location; `target` là giá trị phụ thuộc loại đó. Target có thể chứa dấu hai chấm, ví dụ `https://`, nên không được mặc định rằng chuỗi luôn chỉ có hai phần khi tách bằng `:`.

Location reference là định danh nguồn mà Catalog dùng trong quá trình ingestion và quản lý entity. Nó không nhất thiết là một URL HTTP, cũng không bảo đảm trỏ tới đúng một file duy nhất.

### 2.2. Hai câu hỏi provenance khác nhau

Khi đọc entity, hãy tách hai câu hỏi:

| Annotation | Câu hỏi cần trả lời | Ý nghĩa |
| --- | --- | --- |
| `backstage.io/managed-by-location` | Nguồn nào hiện trực tiếp quản lý/cung cấp entity này? | Location mà entity được lấy từ đó trong luồng xử lý hiện tại |
| `backstage.io/managed-by-origin-location` | Việc đăng ký nguồn nào ban đầu đã dẫn đến entity này được đưa vào Catalog? | Location gốc khởi phát chuỗi ingestion |

Trong luồng đơn giản, một URL location được đăng ký trực tiếp qua Catalog mà không đi qua bootstrap hoặc Location trung gian, nên cả hai annotation thường có cùng giá trị. Nếu nguồn được đăng ký từ `app-config.yaml` hoặc location ban đầu trỏ tới một `Location` khác, nguồn trực tiếp và nguồn khởi phát có thể khác nhau.

Có thể nhớ:

- **Managed by**: “entity được lấy và quản lý trực tiếp từ đâu?”
- **Managed by origin**: “việc đăng ký nào ban đầu đã khiến entity xuất hiện?”

`origin` ở đây nói về nguồn đăng ký trong Catalog, không đồng nghĩa với Git origin remote, tác giả commit, repository chứa mã nguồn hay nơi tạo ra hạ tầng vật lý.

## 3. Đọc từng annotation

### 3.1. `backstage.io/managed-by-location`

Ví dụ:

```yaml
metadata:
  annotations:
    backstage.io/managed-by-location: url:https://github.com/acme/payments/blob/main/catalog-info.yaml
```

Annotation này chứa location reference của nguồn mà Catalog lấy entity. Catalog tự thêm annotation khi fetch entity từ một location đã đăng ký; trong descriptor YAML thông thường, người viết **không cần tự khai báo** khóa này.

Một location có thể cung cấp nhiều entity, vì vậy đây là quan hệ nhiều entity cùng trỏ về một nguồn. Không nên suy luận rằng mỗi entity nhất thiết phải có một location riêng.

Khi xem annotation này, có thể dùng nó để:

- Xác định URL/file hoặc provider đang cấp dữ liệu cho entity.
- Tìm nơi cần sửa metadata nguồn.
- Phân biệt entity do một location trung gian cung cấp với entity được đăng ký trực tiếp.
- Hỗ trợ điều tra vì sao một entity được cập nhật lại hoặc biến mất sau khi nguồn thay đổi.

### 3.2. `backstage.io/managed-by-origin-location`

Ví dụ:

```yaml
metadata:
  annotations:
    backstage.io/managed-by-origin-location: url:https://github.com/acme/platform-catalog/blob/main/locations.yaml
```

Annotation này chứa location reference của **đăng ký ban đầu** dẫn đến entity được tạo. Trong trường hợp đơn giản, nó bằng `backstage.io/managed-by-location`. Khi một location được đăng ký rồi tiếp tục khai báo hoặc ủy quyền tới location khác, hai giá trị có thể khác nhau:

- `managed-by-location` cho biết nguồn trực tiếp cung cấp descriptor entity.
- `managed-by-origin-location` giữ dấu vết của location đã khởi đầu chuỗi đăng ký.

Một trường hợp phổ biến là `bootstrap:bootstrap`: location gốc được đăng ký từ `app-config.yaml` của một Backstage installation, sau đó location này dẫn đến file hoặc location con. Entity cuối cùng có thể được quản lý trực tiếp từ URL con nhưng vẫn giữ origin là bootstrap location.

### 3.3. Không tự ghi hai annotation hệ thống vào descriptor thông thường

Với entity được Catalog lấy từ registered Location, hai annotation provenance do Catalog tự gắn. Không nên chép giá trị mẫu vào `catalog-info.yaml` để “ép” Catalog nhận một nguồn cụ thể; làm vậy sẽ gây hiểu nhầm giữa metadata do tác giả khai báo và metadata do Catalog quản lý.

Có một ngoại lệ kỹ thuật cần phân biệt: **custom Entity Provider** tự tạo entity thay vì để Catalog đọc từ Location thông thường. Theo hướng dẫn phát triển provider hiện hành, mỗi `DeferredEntity` do provider phát ra cần có cả hai annotation location phù hợp. Ví dụ provider có thể dùng location reference riêng như `hr-user:https://hr.example.com/api/users` để thể hiện nguồn dữ liệu HR. Đây là trách nhiệm của code provider, không phải lý do để người viết `catalog-info.yaml` thông thường tự thêm các khóa này.

## 4. Trường hợp hai annotation giống và khác nhau

### 4.1. Đăng ký trực tiếp một file

Giả sử người vận hành đăng ký trực tiếp URL của descriptor qua Catalog, không thông qua location cha hoặc bootstrap:

Entity `Component:default/payment-api` được đọc trực tiếp từ file đó. Trong entity đã xử lý, phần annotation provenance có thể có dạng:

```yaml
metadata:
  name: payment-api
  annotations:
    backstage.io/managed-by-location: url:https://github.com/acme/payments/blob/main/catalog-info.yaml
    backstage.io/managed-by-origin-location: url:https://github.com/acme/payments/blob/main/catalog-info.yaml
```

Hai giá trị bằng nhau vì không có location trung gian trong luồng đăng ký. Đây là tình huống dễ gặp nhất khi một repository đăng ký trực tiếp `catalog-info.yaml`.

### 4.2. Location gốc ủy quyền tới location con

Giả sử một location gốc được đăng ký từ `locations.yaml`, nội dung dẫn tới descriptor ở repository dịch vụ:

```yaml
# locations.yaml (ví dụ mô tả nguồn đăng ký)
apiVersion: backstage.io/v1alpha1
kind: Location
metadata:
  name: payments-catalog
spec:
  type: url
  targets:
    - https://github.com/acme/payments/blob/main/catalog-info.yaml
```

Khi Catalog xử lý location gốc và đi tiếp tới file `catalog-info.yaml`, entity `payment-api` có thể mang hai giá trị khác nhau:

```yaml
metadata:
  name: payment-api
  annotations:
    backstage.io/managed-by-location: url:https://github.com/acme/payments/blob/main/catalog-info.yaml
    backstage.io/managed-by-origin-location: url:https://github.com/acme/platform-catalog/blob/main/locations.yaml
```

Đọc kết quả:

1. Descriptor của `payment-api` được lấy trực tiếp từ URL trong repository `payments`.
2. Việc đưa nó vào Catalog bắt đầu từ location `locations.yaml` trong repository `platform-catalog`.
3. `managed-by-location` chỉ nguồn trực tiếp.
4. `managed-by-origin-location` giữ nguồn đăng ký ban đầu.

Ví dụ này minh họa ý nghĩa của delegation; chuỗi location reference thực tế phụ thuộc cách location được đăng ký và loại provider mà Backstage sử dụng.

### 4.3. Bootstrap từ app-config.yaml

Giả sử URL được khai báo trong cấu hình tĩnh của Backstage:

```yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/payments/blob/main/catalog-info.yaml
```

Location được khởi tạo từ cấu hình cài đặt có thể mang origin reference:

```text
bootstrap:bootstrap
```

Entity cuối cùng có thể có:

```yaml
metadata:
  annotations:
    backstage.io/managed-by-location: url:https://github.com/acme/payments/blob/main/catalog-info.yaml
    backstage.io/managed-by-origin-location: bootstrap:bootstrap
```

Điều này cho biết file Git là nguồn trực tiếp của entity, còn cấu hình cài đặt Backstage là nơi khởi phát đăng ký. Vì thế, khi cần thay đổi hoặc gỡ nguồn, người vận hành cần hiểu cả location trực tiếp lẫn location gốc.

## 5. Cách đọc và sử dụng trong thực tế

### 5.1. Đọc từ entity trong Catalog

Mở trang entity trong Backstage, xem phần metadata/annotations hoặc dữ liệu entity JSON do Catalog API trả về. Tìm đúng hai khóa:

```text
metadata.annotations["backstage.io/managed-by-location"]
metadata.annotations["backstage.io/managed-by-origin-location"]
```

Ghi lại cả hai giá trị trước khi thực hiện thao tác quản trị. Không chỉ nhìn một URL rồi mặc định đó là repository mã nguồn hoặc vị trí duy nhất có thể sửa entity.

### 5.2. Lần ngược nguồn metadata

Khi `managed-by-location` là `url:...`, mở location đó bằng công cụ Git hoặc trình duyệt phù hợp, rồi tìm entity descriptor có `kind`, `metadata.namespace` và `metadata.name` tương ứng. Nếu giá trị là `file:...`, đó có thể là file cục bộ trong môi trường phát triển hoặc test. Nếu là `bootstrap:bootstrap` hoặc một scheme riêng của provider, cần xem cấu hình hoặc logic của nguồn đó để hiểu cách truy xuất.

Sau khi xác định location trực tiếp, so sánh với origin:

- Nếu giống nhau: luồng thường đi thẳng từ nguồn đã đăng ký đến entity.
- Nếu khác nhau: tìm `Location` trung gian, bootstrap entry hoặc provider đã khởi phát luồng.
- Nếu scheme không quen thuộc: tìm provider/location handler tương ứng; không tự giả định đó là URL HTTP.

### 5.3. Dùng provenance khi cập nhật entity

Nếu metadata hiển thị sai hoặc cũ:

1. Đọc cả hai annotation và xác định location trực tiếp.
2. Tìm file nguồn hoặc provider tạo ra entity.
3. Sửa descriptor tại nguồn có thẩm quyền, hoặc sửa hệ thống upstream nếu entity do provider đồng bộ.
4. Để Catalog xử lý lại theo cơ chế refresh/schedule/event của nguồn đó.
5. Đọc lại entity sau khi processing hoàn tất để xác nhận metadata mới và kiểm tra lỗi xử lý.

Không nên sửa trực tiếp annotation provenance trong entity API để thay thế việc sửa nguồn. Khi Catalog xử lý lại, annotation có thể được tạo lại từ registered location/provider.

## 6. Annotation trong custom Entity Provider

### 6.1. Provider chịu trách nhiệm khai báo nguồn

Entity Provider lấy dữ liệu từ hệ thống ngoài rồi chuyển thành entity để Catalog xử lý. Ví dụ: provider đồng bộ User từ HR, Group từ LDAP hoặc Resource từ cloud inventory. Với luồng này, không có một `catalog-info.yaml` được Catalog fetch trực tiếp để tự xác định location.

Vì vậy, mỗi `DeferredEntity` do provider phát ra phải chứa hai annotation provenance:

- `backstage.io/managed-by-location`
- `backstage.io/managed-by-origin-location`

Provider chọn location reference phù hợp với nguồn dữ liệu. Ví dụ, provider đồng bộ nhân sự từ API HR có thể dùng:

```text
hr-user:https://hr.example.com/api/users
```

Ví dụ TypeScript rút gọn:

```typescript
import {
  ANNOTATION_LOCATION,
  ANNOTATION_ORIGIN_LOCATION,
  UserEntity,
} from '@backstage/catalog-model';

const sourceRef = 'hr-user:https://hr.example.com/api/users';

const user: UserEntity = {
  apiVersion: 'backstage.io/v1alpha1',
  kind: 'User',
  metadata: {
    name: 'alex-nguyen',
    annotations: {
      [ANNOTATION_LOCATION]: sourceRef,
      [ANNOTATION_ORIGIN_LOCATION]: sourceRef,
    },
  },
  spec: {
    profile: {
      displayName: 'Alex Nguyen',
      email: 'alex@example.com',
    },
    memberOf: [],
  },
};
```

Trong ví dụ, hai annotation bằng nhau vì provider lấy entity trực tiếp từ một nguồn HR. Nếu provider có bước phân cấp nguồn riêng, giá trị origin cần phản ánh location khởi phát phù hợp. Không dùng URL giả hoặc giá trị không thể giải thích; location reference cần giúp người vận hành nhận diện nguồn thực.

### 6.2. `locationKey` không phải hai annotation provenance

Khi gọi `EntityProviderConnection.applyMutation`, mỗi entity có thể đi kèm `locationKey`. Đây là khóa opaque dùng để **giải quyết xung đột và xác định bucket quản lý của provider**, không phải một annotation hiển thị cho người dùng.

| Khái niệm | Mục đích | Ví dụ |
| --- | --- | --- |
| `managed-by-location` | Ghi location reference trực tiếp trong entity metadata | `hr-user:https://hr.example.com/api/users` |
| `managed-by-origin-location` | Ghi location reference gốc dẫn đến entity | `hr-user:https://hr.example.com/api/users` |
| `locationKey` | Khóa nội bộ để provider xác định entity thuộc bucket nào khi mutation | `hr-user:production` |

Provider nên dùng `locationKey` ổn định và duy nhất theo provider instance. Nếu hai provider cùng phát ra một entity reference (kind, namespace, name), location key giúp Catalog ngăn provider khác chiếm quyền cập nhật entity không thuộc bucket của nó.

### 6.3. Đồng bộ toàn phần và delta

Provider có thể cập nhật bucket bằng hai kiểu mutation:

- **Full mutation** thay toàn bộ tập entity mà provider đang quản lý bằng snapshot mới. Phù hợp khi provider có thể đọc toàn bộ dữ liệu từ hệ thống ngoài.
- **Delta mutation** chỉ thêm/cập nhật entity mới và loại bỏ entity đã biến mất. Phù hợp với nguồn phát sự kiện hoặc webhook.

Khi provider loại một entity khỏi bucket, Catalog có thể xóa entity đó cùng các entity con do processing sinh ra nếu chúng không còn được nguồn nào khác giữ lại. Vì vậy, logic xóa của provider cần dựa trên dữ liệu nguồn có thẩm quyền và được kiểm tra cẩn thận.

## 7. Phân biệt với các annotation chỉ vị trí mã nguồn hoặc liên kết

Hai annotation provenance dễ bị nhầm với các khóa khác:

| Annotation | Ý nghĩa | Câu hỏi được trả lời |
| --- | --- | --- |
| `backstage.io/managed-by-location` | Location trực tiếp quản lý/cung cấp entity | Catalog lấy metadata entity từ đâu? |
| `backstage.io/managed-by-origin-location` | Location đăng ký ban đầu dẫn đến entity | Luồng đăng ký bắt đầu từ đâu? |
| `backstage.io/source-location` | Location mã nguồn của entity, thường là Component | Mã nguồn của phần mềm nằm ở đâu? |
| `backstage.io/view-url` | URL xem metadata chuẩn tắc của entity | Tôi xem descriptor/metadata nguồn ở đâu? |
| `backstage.io/edit-url` | URL chỉnh sửa nguồn metadata | Tôi sửa descriptor ở đâu? |

Ví dụ Component được quản lý từ một catalog repository trung tâm, trong khi mã nguồn thực nằm trong repository dịch vụ:

```yaml
metadata:
  annotations:
    backstage.io/managed-by-location: url:https://github.com/acme/platform-catalog/blob/main/payments.yaml
    backstage.io/managed-by-origin-location: url:https://github.com/acme/platform-catalog/blob/main/payments.yaml
    backstage.io/source-location: url:https://github.com/acme/payments/
    backstage.io/view-url: https://github.com/acme/platform-catalog/blob/main/payments.yaml
    backstage.io/edit-url: https://github.com/acme/platform-catalog/edit/main/payments.yaml
```

Đây là ví dụ về ý nghĩa các trường, không phải hướng dẫn tự ghi hai annotation managed-by vào descriptor thông thường. `source-location`, `view-url` và `edit-url` có mục đích khác và có thể được tổ chức khai báo khi phù hợp.

## 8. Vòng đời Location và ảnh hưởng khi gỡ đăng ký

### 8.1. Sửa nguồn trước, không sửa dấu vết

Nếu entity có metadata sai, hãy cập nhật file hoặc hệ thống upstream đang được location quản lý. Sau đó để Catalog refresh hoặc provider chạy lại. Hai annotation provenance được Catalog/provider tạo theo nguồn; chỉnh chúng bằng tay không thay đổi nguồn thật và có thể bị ghi đè ở lần xử lý kế tiếp.

### 8.2. Phân biệt static location và location đăng ký động

Location có thể được cấu hình tĩnh trong `app-config.yaml` hoặc được đăng ký động qua Catalog API/giao diện:

- **Static location** trong `catalog.locations` được quản lý bởi cấu hình cài đặt. Tài liệu Backstage nêu rõ chúng không thể được gỡ qua Catalog locations API; muốn bỏ nguồn phải xóa mục tương ứng khỏi cấu hình và triển khai lại.
- **Dynamic location** được đăng ký qua Catalog có thể được gỡ bằng cơ chế unregister tương ứng. Trước khi gỡ, cần xem origin và các entity con được sinh ra từ location đó.
- **Entity Provider** quản lý bucket riêng; cập nhật hoặc loại entity thông qua mutation của provider, không xem nó như một URL Location thông thường.

### 8.3. Gỡ một location có thể ảnh hưởng nhiều entity

Một location gốc có thể dẫn tới một `Location` entity và nhiều Component/API/Resource ở các file con. Nếu gỡ nguồn gốc, Catalog có thể xóa cả các entity được sinh ra từ nhánh đó, miễn là không còn nguồn khác giữ chúng. Không nên chỉ nhìn entity đang mở rồi đoán rằng unregister chỉ ảnh hưởng một bản ghi.

Ngược lại, nếu một entity không còn được nguồn cha tham chiếu, nó có thể trở thành **orphan**. Catalog có thể thêm annotation `backstage.io/orphan: 'true'` để biểu thị trạng thái này. Đây là annotation khác, do Catalog tự quản lý; không tự ghi nó vào descriptor. Tùy `catalog.orphanStrategy`, entity orphan có thể được giữ lại hoặc tự động dọn theo chính sách.

Xóa trực tiếp một entity vẫn đang được location/provider hoạt động quản lý thường không giải quyết được nguồn gốc: nó có thể được xử lý và xuất hiện lại ở lần refresh tiếp theo. Trước khi xóa, hãy xác định nguồn quản lý và cập nhật/gỡ nguồn đó theo đúng cơ chế.

### 8.4. Quy trình an toàn trước khi unregister

1. Ghi nhận entity reference đầy đủ: kind, namespace và name.
2. Đọc cả `managed-by-location` và `managed-by-origin-location`.
3. Xác định location gốc có dẫn tới các entity khác hay không.
4. Kiểm tra xem entity có được một location hoặc provider khác quản lý không.
5. Xác nhận với owner của nguồn và đánh giá ảnh hưởng đến các entity con.
6. Thay đổi cấu hình, Location descriptor hoặc dữ liệu upstream tại nguồn có thẩm quyền.
7. Chờ Catalog xử lý, sau đó kiểm tra orphan status, entity graph và kết quả cuối.

## 9. Troubleshooting

| Hiện tượng | Nguyên nhân có thể | Hướng điều tra |
| --- | --- | --- |
| Hai annotation có cùng giá trị | Entity được đăng ký trực tiếp từ một location | Đây là kết quả bình thường khi không có delegation |
| Hai annotation khác nhau | Có Location trung gian hoặc bootstrap registration | Lần ngược origin để tìm nguồn khởi phát; kiểm tra location trực tiếp để tìm descriptor |
| Giá trị không bắt đầu bằng `url:` | Nguồn dùng loại location khác hoặc scheme riêng của provider | Xác định loại location/provider; không mặc định đó là URL |
| Target chứa nhiều dấu `:` | URL hoặc target có định dạng riêng | Parse theo quy ước `<type>:<target>`; không dùng thao tác split đơn giản thành đúng hai phần |
| Entity Provider phát entity nhưng Catalog không hiển thị | Thiếu annotation location bắt buộc hoặc provider không gửi mutation đúng | Kiểm tra cả hai annotation, `locationKey`, log provider và processing errors |
| Entity thay đổi rồi quay lại giá trị cũ | Nguồn có thẩm quyền chưa được sửa hoặc provider vẫn đồng bộ dữ liệu cũ | Sửa nguồn upstream, kiểm tra lịch refresh và lần mutation gần nhất |
| Entity xuất hiện lại sau khi xóa | Location/provider vẫn đang quản lý và phát entity | Gỡ hoặc cập nhật nguồn quản lý trước khi xóa entity |
| Unregister một location làm mất nhiều entity | Location là root của nhiều entity được xử lý từ các file con | Khôi phục/đăng ký lại nguồn nếu cần, rồi thiết kế lại ranh giới Location |
| Entity có `backstage.io/orphan: 'true'` | Không còn nguồn cha giữ entity hoạt động | Xác minh entity còn cần thiết, sau đó reclaim hoặc xóa theo chính sách orphan |

## 10. Bài tập thực hành

Một Backstage portal có ba nguồn:

- `app-config.yaml` đăng ký Location của catalog trung tâm.
- Location trung tâm tham chiếu tới `catalog-info.yaml` của `payment-api`.
- Một Entity Provider đồng bộ User từ hệ thống HR.

Hãy thực hiện:

1. Dự đoán hai annotation của `payment-api` trong trường hợp đăng ký trực tiếp.
2. Giải thích vì sao giá trị origin có thể là `bootstrap:bootstrap` khi đăng ký bắt đầu từ cấu hình cài đặt.
3. Phân biệt `managed-by-location` với `managed-by-origin-location` khi catalog trung tâm tham chiếu tới repository dịch vụ.
4. Mô tả hai annotation mà Entity Provider HR cần gắn lên User entity.
5. Giải thích vai trò của `locationKey` và vì sao nó không thay thế location reference trong annotation.
6. Xác định thao tác nào cần thực hiện nếu muốn ngừng đồng bộ một User hoặc gỡ Location trung tâm.
7. Giải thích vì sao `backstage.io/source-location` không thể thay thế `managed-by-location`.

**Tiêu chí hoàn thành:** đọc đúng nguồn trực tiếp và nguồn gốc đăng ký, phân biệt được location với source code URL, biết annotation nào do Catalog tự thêm, và đánh giá được tác động vòng đời trước khi unregister hoặc xóa entity.

## Tài liệu tham khảo chính thức

- [Backstage – Well-known Annotations on Catalog Entities](https://backstage.io/docs/features/software-catalog/well-known-annotations/)
- [Backstage – The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/)
- [Backstage – Custom Entity Providers](https://backstage.io/docs/features/software-catalog/external-integrations/entity-providers/)
- [Backstage – Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/)

## 4. Trường hợp hai annotation giống và khác nhau

### 4.1. Đăng ký trực tiếp một file

Giả sử `app-config.yaml` đăng ký trực tiếp descriptor:

```yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/payments/blob/main/catalog-info.yaml
```

Entity `Component:default/payment-api` được đọc trực tiếp từ file đó. Trong entity đã xử lý, phần annotation provenance có thể có dạng:

```yaml
metadata:
  name: payment-api
  annotations:
    backstage.io/managed-by-location: url:https://github.com/acme/payments/blob/main/catalog-info.yaml
    backstage.io/managed-by-origin-location: url:https://github.com/acme/payments/blob/main/catalog-info.yaml
```

Hai giá trị bằng nhau vì không có location trung gian trong luồng đăng ký. Đây là tình huống dễ gặp nhất khi một repository đăng ký trực tiếp `catalog-info.yaml`.

### 4.2. Location gốc ủy quyền tới location con

Giả sử một location gốc được đăng ký từ `locations.yaml`, nội dung dẫn tới descriptor ở repository dịch vụ:

```yaml
# locations.yaml (ví dụ mô tả nguồn đăng ký)
apiVersion: backstage.io/v1alpha1
kind: Location
metadata:
  name: payments-catalog
spec:
  type: url
  targets:
    - https://github.com/acme/payments/blob/main/catalog-info.yaml
```

Khi Catalog xử lý location gốc và đi tiếp tới file `catalog-info.yaml`, entity `payment-api` có thể mang hai giá trị khác nhau:

```yaml
metadata:
  name: payment-api
  annotations:
    backstage.io/managed-by-location: url:https://github.com/acme/payments/blob/main/catalog-info.yaml
    backstage.io/managed-by-origin-location: url:https://github.com/acme/platform-catalog/blob/main/locations.yaml
```

Đọc kết quả:

1. Descriptor của `payment-api` được lấy trực tiếp từ URL trong repository `payments`.
2. Việc đưa nó vào Catalog bắt đầu từ location `locations.yaml` trong repository `platform-catalog`.
3. `managed-by-location` chỉ nguồn trực tiếp.
4. `managed-by-origin-location` giữ nguồn đăng ký ban đầu.

Ví dụ này minh họa ý nghĩa của delegation; chuỗi location reference thực tế phụ thuộc cách location được đăng ký và loại provider mà Backstage sử dụng.

### 4.3. Bootstrap từ app-config.yaml

Một location có thể bắt đầu từ cấu hình của Backstage installation. Trong trường hợp đó, origin reference có thể là:

```text
bootstrap:bootstrap
```

Nếu bootstrap location dẫn đến một URL Git, entity cuối cùng có thể có:

```yaml
metadata:
  annotations:
    backstage.io/managed-by-location: url:https://github.com/acme/payments/blob/main/catalog-info.yaml
    backstage.io/managed-by-origin-location: bootstrap:bootstrap
```

Điều này cho biết file Git là nguồn trực tiếp của entity, còn cấu hình cài đặt Backstage là nơi khởi phát đăng ký. Vì thế, khi cần thay đổi hoặc gỡ nguồn, người vận hành cần hiểu cả location trực tiếp lẫn location gốc.

## 5. Cách đọc và sử dụng trong thực tế

### 5.1. Đọc từ entity trong Catalog

Mở trang entity trong Backstage, xem phần metadata/annotations hoặc dữ liệu entity JSON do Catalog API trả về. Tìm đúng hai khóa:

```text
metadata.annotations["backstage.io/managed-by-location"]
metadata.annotations["backstage.io/managed-by-origin-location"]
```

Ghi lại cả hai giá trị trước khi thực hiện thao tác quản trị. Không chỉ nhìn một URL rồi mặc định đó là repository mã nguồn hoặc vị trí duy nhất có thể sửa entity.

### 5.2. Lần ngược nguồn metadata

Khi `managed-by-location` là `url:...`, mở location đó bằng công cụ Git hoặc trình duyệt phù hợp, rồi tìm entity descriptor có `kind`, `metadata.namespace` và `metadata.name` tương ứng. Nếu giá trị là `file:...`, đó có thể là file cục bộ trong môi trường phát triển hoặc test. Nếu là `bootstrap:bootstrap` hoặc một scheme riêng của provider, cần xem cấu hình hoặc logic của nguồn đó để hiểu cách truy xuất.

Sau khi xác định location trực tiếp, so sánh với origin:

- Nếu giống nhau: luồng thường đi thẳng từ nguồn đã đăng ký đến entity.
- Nếu khác nhau: tìm `Location` trung gian, bootstrap entry hoặc provider đã khởi phát luồng.
- Nếu scheme không quen thuộc: tìm provider/location handler tương ứng; không tự giả định đó là URL HTTP.

### 5.3. Dùng provenance khi cập nhật entity

Nếu metadata hiển thị sai hoặc cũ:

1. Đọc cả hai annotation và xác định location trực tiếp.
2. Tìm file nguồn hoặc provider tạo ra entity.
3. Sửa descriptor tại nguồn có thẩm quyền, hoặc sửa hệ thống upstream nếu entity do provider đồng bộ.
4. Để Catalog xử lý lại theo cơ chế refresh/schedule/event của nguồn đó.
5. Đọc lại entity sau khi processing hoàn tất để xác nhận metadata mới và kiểm tra lỗi xử lý.

Không nên sửa trực tiếp annotation provenance trong entity API để thay thế việc sửa nguồn. Khi Catalog xử lý lại, annotation có thể được tạo lại từ registered location/provider.
