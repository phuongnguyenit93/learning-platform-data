# Khai báo tên, namespace, mô tả, nhãn và annotation trong Backstage Software Catalog

## 1. Mục tiêu bài học

Trong module **DEVOPS_BACKSTAGE**, Backstage được dùng để xây dựng cổng thông tin lập trình viên, kết hợp **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** thành trải nghiệm tự phục vụ. Software Catalog là nơi tập hợp thông tin có cấu trúc về các thành phần phần mềm, API, tài nguyên và nhóm sở hữu. Để Catalog có thể nhận diện và trình bày đúng một entity, nhóm cần khai báo metadata nhất quán.

Bài này thuộc chương **Software Catalog**, tập trung vào năm nội dung trong descriptor của entity:

- **name**: định danh ổn định của entity.
- **namespace**: không gian tên dùng để phân biệt các entity cùng tên.
- **description**: mô tả ngắn gọn chức năng hoặc mục đích.
- **labels**: tập nhãn dạng khóa/giá trị phục vụ phân loại.
- **annotations**: metadata dạng khóa/giá trị dành cho công cụ và tích hợp.

Sau bài học, người học có thể viết một file `catalog-info.yaml`, giải thích các trường metadata, tạo entity reference đúng định dạng và kiểm tra entity đã được Catalog ingest.

## 2. Entity descriptor có cấu trúc như thế nào?

Backstage biểu diễn một đối tượng trong Software Catalog bằng một **entity**. Entity thường được khai báo trong YAML descriptor, phổ biến có tên `catalog-info.yaml`. Cấu trúc tổng quát:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: commerce
  title: Payments API
  description: API xử lý thanh toán cho nền tảng thương mại
  labels:
    platform.example.com/tier: critical
  annotations:
    github.com/project-slug: acme/payments-api
spec:
  type: service
  lifecycle: production
  owner: group:commerce/payments-team
~~~

Các phần ở cấp cao nhất có ý nghĩa khác nhau:

| Trường | Ý nghĩa |
| --- | --- |
| `apiVersion` | Phiên bản schema của entity descriptor. Với entity Backstage phổ biến, giá trị là `backstage.io/v1alpha1`. |
| `kind` | Loại entity, ví dụ `Component`, `API`, `Resource`, `System`, `Domain`, `Group`, `User` hoặc `Location`. |
| `metadata` | Định danh, thông tin hiển thị và metadata mở rộng của entity. |
| `spec` | Các thuộc tính theo schema của từng `kind`, chẳng hạn `type`, `lifecycle`, `owner` và quan hệ. |

Chủ đề bài này nằm trong `metadata`. Tuy nhiên, khi khai báo một Component thực tế, cần nhớ `spec` cũng mô tả ngữ nghĩa nghiệp vụ. Ví dụ, **owner** của Component thường được khai báo tại `spec.owner`, không phải `metadata.owner`.

## 3. name: định danh máy đọc được của entity

`metadata.name` là tên định danh của entity trong Catalog. Tên này được dùng trong entity reference, liên kết giữa các entity và các thao tác tra cứu. Vì vậy, nên chọn tên ổn định, ngắn gọn, dễ đọc và không phụ thuộc vào tên hiển thị trên giao diện.

Ví dụ:

~~~yaml
metadata:
  name: payments-api
~~~

Một số quy tắc thực hành:

- Dùng chữ thường, chữ số và dấu phân cách phù hợp; ưu tiên dạng slug như `payments-api`, `customer-portal`, `orders-database`.
- Không đưa tên cá nhân, tên sprint hoặc thông tin dễ thay đổi vào định danh.
- Tránh đổi `name` chỉ để sửa cách trình bày; dùng `metadata.title` cho tên thân thiện với người dùng.
- Trong cùng một loại entity và namespace, không tạo hai entity có cùng định danh.

`name` không phải tên package npm, tên repository hay tên Kubernetes resource một cách mặc định. Có thể chọn cùng một chuỗi cho các hệ thống đó để dễ liên kết, nhưng cần coi nó là định danh Catalog theo quy ước của tổ chức.

### name và title khác nhau

| Trường | Mục đích | Ví dụ |
| --- | --- | --- |
| `metadata.name` | Định danh ổn định, dùng trong entity reference | `payments-api` |
| `metadata.title` | Tên hiển thị thân thiện, có thể có khoảng trắng và cách viết hoa | `Payments API` |

Ví dụ:

~~~yaml
metadata:
  name: customer-portal
  title: Customer Portal
~~~

Nếu không khai báo `title`, giao diện hoặc consumer có thể dùng `name` làm nhãn hiển thị. Không dùng `title` thay cho `name`, vì các quan hệ và reference cần định danh chuẩn.

## 4. namespace: phân vùng định danh Catalog

`metadata.namespace` bổ sung một phạm vi tên cho entity. Entity reference đầy đủ có dạng:

~~~text
<kind>:<namespace>/<name>
~~~

Ví dụ:

~~~text
component:commerce/payments-api
component:default/payments-api
api:commerce/payments-api
~~~

Ba reference trên biểu diễn ba định danh khác nhau: namespace khác nhau tạo phạm vi khác nhau; `kind` cũng là một phần của định danh. Do đó, `component:commerce/payments-api` không đồng nhất với `api:commerce/payments-api`.

### Namespace mặc định

Nếu không khai báo `metadata.namespace`, Backstage sử dụng namespace mặc định `default` cho entity. Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: notifications-api
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
~~~

Entity trên có reference `component:default/notifications-api`. Khi tổ chức có nhiều nhóm, nhiều đơn vị hoặc nhiều nguồn catalog cùng dùng tên tương tự, khai báo namespace tường minh giúp reference dễ hiểu và tránh nhầm lẫn.

### Namespace không phải Kubernetes namespace

Hai khái niệm có mục đích khác nhau:

| Catalog namespace | Kubernetes namespace |
| --- | --- |
| Phân vùng định danh entity trong Software Catalog | Phân vùng tài nguyên trong Kubernetes cluster |
| Nằm ở `metadata.namespace` | Nằm trong manifest Kubernetes, thường ở `metadata.namespace` của resource |
| Tham gia entity reference, ví dụ `component:commerce/payments-api` | Dùng để tổ chức workload như Pod, Service, Deployment |

Không nên tự động sao chép Kubernetes namespace sang Catalog namespace nếu hai khái niệm không cùng quy ước. Nếu cần thể hiện cluster hoặc namespace triển khai, hãy dùng metadata/annotation hoặc một entity Resource phù hợp với mô hình của tổ chức.

### Khi nào nên khai báo namespace?

- Dùng `default` khi dự án nhỏ và quy ước tổ chức không cần phân vùng tên riêng.
- Dùng namespace theo đơn vị, tổ chức hoặc phạm vi quản trị khi có khả năng trùng tên hoặc cần phân biệt nguồn entity.
- Thống nhất cách đặt namespace trước khi tạo nhiều descriptor; thay đổi namespace về sau sẽ ảnh hưởng đến entity reference và các quan hệ đang trỏ tới entity.

Namespace không phải một trường để ghi owner. Người sở hữu vẫn được mô tả bằng quan hệ phù hợp trong `spec.owner`.

## 5. description: mô tả chức năng và phạm vi

`metadata.description` là phần diễn giải ngắn gọn để người dùng hiểu entity làm gì. Description nên trả lời được câu hỏi: **Thành phần này phục vụ mục đích nào và nằm trong phạm vi nào?**

Ví dụ:

~~~yaml
metadata:
  name: payments-api
  title: Payments API
  description: API tiếp nhận và xử lý giao dịch thanh toán cho nền tảng thương mại
~~~

Một description hữu ích:

- Mô tả năng lực hoặc trách nhiệm chính, không chỉ lặp lại tên entity.
- Dùng ngôn ngữ cụ thể, tránh các câu chung chung như “dịch vụ quan trọng” hoặc “ứng dụng của công ty”.
- Không chứa mật khẩu, token, URL nội bộ nhạy cảm hoặc thông tin vận hành cần kiểm soát quyền.
- Được cập nhật khi phạm vi của thành phần thay đổi đáng kể.

Description là văn bản dành cho người đọc. Không nên nhét dữ liệu máy đọc được như mã môi trường, phiên bản runtime hoặc ID pipeline vào description; các dữ liệu có cấu trúc phù hợp hơn với labels, annotations hoặc trường `spec`.

## 6. labels: phân loại entity bằng cặp khóa/giá trị

`metadata.labels` là một map gồm các cặp **key: value** dạng chuỗi. Nhóm Platform có thể dùng labels để biểu diễn các thuộc tính phân loại ổn định, phục vụ tìm kiếm, lọc, quy tắc quản trị hoặc tích hợp riêng.

Ví dụ:

~~~yaml
metadata:
  name: payments-api
  labels:
    platform.example.com/tier: critical
    platform.example.com/runtime: java
    platform.example.com/data-classification: confidential
    platform.example.com/team: payments
~~~

Trong ví dụ, các nhãn biểu diễn tier vận hành, runtime, phân loại dữ liệu và nhóm phụ trách. Đây là taxonomy do tổ chức định nghĩa; các key dùng prefix domain để tránh va chạm với nhãn của plugin hoặc hệ thống khác.

### Quy ước thiết kế labels

1. **Chọn tập giá trị có kiểm soát:** ví dụ `tier` chỉ nhận `critical`, `standard` hoặc `experimental` theo quy ước nội bộ.
2. **Dùng key nhất quán:** cùng một khái niệm phải dùng cùng key trên mọi entity; tránh lúc dùng `team`, lúc dùng `owner-team`, lúc dùng `squad`.
3. **Giữ value ngắn gọn:** labels phù hợp cho phân loại và so sánh; phần giải thích dài nên đưa vào description hoặc tài liệu.
4. **Không dùng label làm định danh:** tên entity và entity reference vẫn là cơ sở nhận diện.
5. **Không mã hóa bí mật:** label có thể xuất hiện trong giao diện và API Catalog, vì vậy chỉ chứa dữ liệu được phép chia sẻ.

Key có thể dùng prefix dạng domain, chẳng hạn `platform.example.com/tier`. Phần prefix giúp thể hiện bên sở hữu quy ước và giảm xung đột tên. Với dự án thực tế, thay `example.com` bằng domain do tổ chức kiểm soát. Value là chuỗi; nếu có ký tự đặc biệt hoặc có nguy cơ YAML diễn giải thành boolean/số, hãy đặt trong dấu nháy.

### Labels khác tags như thế nào?

Backstage còn có `metadata.tags`, là danh sách chuỗi tự do:

~~~yaml
metadata:
  tags:
    - payments
    - java
    - customer-facing
  labels:
    platform.example.com/tier: critical
    platform.example.com/runtime: java
~~~

| Labels | Tags |
| --- | --- |
| Map khóa/giá trị | Danh sách chuỗi |
| Phù hợp với thuộc tính có tên và taxonomy rõ ràng | Phù hợp với từ khóa khám phá linh hoạt |
| Một key có một value trong entity | Có thể có nhiều tag độc lập |
| Ví dụ: `platform.example.com/tier: critical` | Ví dụ: `payments`, `java` |

Không cần tạo label cho mọi tag. Dùng labels khi cần quy ước có cấu trúc; dùng tags khi muốn bổ sung từ khóa để người dùng khám phá entity.

## 7. annotations: metadata dành cho công cụ và tích hợp

`metadata.annotations` cũng là map khóa/giá trị, nhưng mục đích chính là gắn thông tin máy đọc được cho các plugin hoặc công cụ bên ngoài. Annotation thường trỏ tới repository, dashboard, tài liệu, hệ thống CI/CD hoặc thông tin tích hợp.

Ví dụ:

~~~yaml
metadata:
  name: payments-api
  annotations:
    github.com/project-slug: acme/payments-api
    backstage.io/techdocs-ref: dir:.
~~~

Các annotation trong ví dụ có ý nghĩa:

- `github.com/project-slug`: định danh repository theo quy ước tích hợp GitHub; plugin GitHub có thể dùng để liên kết dữ liệu repository.
- `backstage.io/techdocs-ref`: chỉ nguồn tài liệu TechDocs. Giá trị `dir:.` biểu thị thư mục hiện tại theo quy ước TechDocs khi cấu hình builder phù hợp.

Annotation chỉ có tác dụng khi consumer biết và xử lý key tương ứng. Thêm một key tùy ý không tự động tạo dashboard, cấp quyền hay kích hoạt tích hợp. Khi dùng annotation do plugin định nghĩa, hãy kiểm tra tài liệu plugin và yêu cầu cấu hình tương ứng.

### Labels và annotations có cùng kiểu dữ liệu nhưng khác ý định

| Tiêu chí | Labels | Annotations |
| --- | --- | --- |
| Cấu trúc | Map chuỗi sang chuỗi | Map chuỗi sang chuỗi |
| Mục đích | Phân loại entity theo thuộc tính có kiểm soát | Cung cấp metadata mở rộng cho consumer/công cụ |
| Ví dụ | `platform.example.com/tier: critical` | `github.com/project-slug: acme/payments-api` |
| Người tiêu thụ | Quy tắc phân loại, lọc, tìm kiếm, tích hợp nội bộ | Plugin, integration, TechDocs hoặc automation hiểu key |
| Cách đặt key | Ưu tiên taxonomy nhất quán | Ưu tiên convention do plugin/hệ thống tích hợp công bố |

Không dùng annotation để thay thế labels cho những thuộc tính phân loại phổ biến. Ngược lại, không đưa URL repository hoặc mã định danh của hệ thống ngoài vào một label chỉ vì cả hai đều là cặp khóa/giá trị.

### Annotation không phải nơi lưu secret

Entity metadata có thể được hiển thị qua giao diện và API Catalog. Vì vậy, không đặt access token, mật khẩu, private key, kubeconfig hoặc credential vào annotations. Hãy lưu secret trong secret manager/CI environment và cấp quyền truy cập qua backend hoặc integration tương ứng.

## 8. Ví dụ đầy đủ cho một Component

Giả sử nhóm Commerce đăng ký dịch vụ xử lý thanh toán. Descriptor có thể như sau:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: commerce
  title: Payments API
  description: API tiếp nhận và xử lý giao dịch thanh toán cho nền tảng thương mại
  tags:
    - payments
    - java
    - customer-facing
  labels:
    platform.example.com/tier: critical
    platform.example.com/runtime: java
    platform.example.com/data-classification: confidential
  annotations:
    github.com/project-slug: acme/payments-api
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:commerce/payments-team
  system: commerce-platform
~~~

Giải thích:

| Trường | Giá trị | Ý nghĩa |
| --- | --- | --- |
| `apiVersion` | `backstage.io/v1alpha1` | Schema entity Backstage |
| `kind` | `Component` | Một thành phần phần mềm |
| `metadata.name` | `payments-api` | Định danh ổn định |
| `metadata.namespace` | `commerce` | Phân vùng entity theo Commerce |
| `metadata.title` | `Payments API` | Tên hiển thị |
| `metadata.description` | Mô tả API thanh toán | Giúp người dùng hiểu chức năng |
| `metadata.labels` | tier/runtime/data-classification | Thuộc tính phân loại có cấu trúc |
| `metadata.annotations` | GitHub slug, TechDocs ref | Metadata cho integration/consumer |
| `metadata.tags` | payments, java, customer-facing | Từ khóa khám phá |
| `spec.owner` | `group:commerce/payments-team` | Nhóm chịu trách nhiệm |
| `spec.system` | `commerce-platform` | System mà Component thuộc về |

Entity reference của Component là:

~~~text
component:commerce/payments-api
~~~

Lưu ý: `spec.owner` và `spec.system` là các entity reference. Các entity được tham chiếu cần tồn tại trong Catalog hoặc được Catalog resolve theo quy trình phù hợp. Chỉ điền chuỗi owner không có nghĩa là Backstage tự tạo Group tương ứng.

## 9. Khai báo descriptor ở đâu và làm sao để Catalog nhận diện?

Tạo `catalog-info.yaml` trong repository của Component là một cách phổ biến để đặt descriptor cạnh mã nguồn. Tuy nhiên, **chỉ tạo file chưa có nghĩa entity đã tự xuất hiện trong Catalog**. Catalog backend cần biết location chứa descriptor thông qua quy trình đăng ký/import hoặc cấu hình location phù hợp.

Một quy trình phổ biến:

1. Đặt `catalog-info.yaml` ở root repository của dịch vụ.
2. Commit descriptor cùng mã nguồn.
3. Đăng ký repository/location qua giao diện Import trong Backstage hoặc cơ chế quản lý location của tổ chức.
4. Catalog backend đọc descriptor, xác thực và xử lý entity theo processor/provider đã cấu hình.
5. Mở Software Catalog, tìm entity theo namespace và name; kiểm tra metadata, owner và quan hệ.

Ví dụ cấu hình location tĩnh trong cấu hình Catalog (chỉ là ví dụ, URL cần thay bằng nguồn thật và phù hợp với cơ chế truy cập của backend):

~~~yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/payments-api/blob/main/catalog-info.yaml
~~~

Tùy loại SCM và cách triển khai, tổ chức có thể dùng discovery provider, URL location, entity provider hoặc luồng import. Không nên đăng ký cùng một entity nhiều lần từ nhiều nguồn không cần thiết, vì có thể tạo xung đột hoặc cảnh báo ownership/location.

## 10. Kiểm tra chất lượng metadata

Trước khi merge descriptor, kiểm tra theo các nhóm sau:

| Kiểm tra | Câu hỏi |
| --- | --- |
| Cấu trúc | Có `apiVersion`, `kind`, `metadata` và các trường bắt buộc theo schema không? |
| Định danh | `name` có ổn định, hợp lệ và không trùng trong cùng kind/namespace không? |
| Namespace | Có dùng namespace đúng quy ước không? Có chủ ý dùng `default` hay namespace riêng? |
| Hiển thị | `title` và `description` có giúp người dùng hiểu entity không? |
| Labels | Key có thống nhất? Value có thuộc tập giá trị được nhóm định nghĩa? |
| Annotations | Key có được plugin/consumer hỗ trợ? Giá trị có đúng format mà consumer yêu cầu? |
| Quan hệ | `spec.owner`, `spec.system` và các reference có trỏ tới entity phù hợp không? |
| Bảo mật | Có token, mật khẩu, private key hoặc dữ liệu nhạy cảm trong metadata không? |
| Ingest | Location đã được đăng ký và entity có xuất hiện trong Catalog không? |

### Lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng tên hiển thị có dấu cách trong `metadata.name` | Reference khó hợp lệ hoặc không theo quy ước định danh | Dùng slug như `payments-api`, chuyển tên thân thiện sang `title` |
| Không hiểu namespace bị bỏ trống | Entity được đặt trong namespace mặc định `default` | Khai báo `metadata.namespace` nếu cần phạm vi riêng |
| Dùng Catalog namespace như Kubernetes namespace | Quan hệ và phân loại entity bị hiểu sai | Phân biệt namespace định danh Catalog với namespace triển khai |
| Đưa owner vào `metadata.owner` | Catalog không tạo quan hệ owner theo schema Component chuẩn | Khai báo `spec.owner` bằng entity reference |
| Dùng labels cho URL hoặc chuỗi mô tả dài | Taxonomy khó quản trị và khó tái sử dụng | Dùng annotation hoặc description tùy mục đích |
| Thêm annotation tùy ý rồi chờ plugin tự hoạt động | Không có consumer xử lý key đó | Dùng convention plugin hỗ trợ hoặc phát triển consumer tương ứng |
| Ghi `enabled: true` không có dấu nháy vào map annotation/label | YAML có thể parse thành boolean thay vì chuỗi | Dùng `enabled: "true"` |
| Đưa token vào annotation | Secret có thể lộ qua UI/API và lịch sử Git | Thu hồi credential, lưu secret trong hệ thống chuyên dụng |
| Có file YAML nhưng entity không xuất hiện | Location chưa được đăng ký, lỗi parse hoặc processor từ chối | Kiểm tra location, trạng thái ingestion và log Catalog backend |

### Kiểm tra YAML và kiểm tra trong Catalog

Đầu tiên, xác nhận YAML hợp lệ bằng công cụ kiểm tra YAML trong workflow của repository. Sau đó xác minh ở tầng Catalog: descriptor đã được đăng ký, entity được ingest và các quan hệ được resolve. Hai bước này khác nhau: YAML hợp lệ không bảo đảm entity thỏa schema Backstage hoặc mọi reference đều tồn tại.

Khi kiểm tra trong giao diện, đối chiếu:

- Entity được mở đúng theo `kind`, `namespace`, `name`.
- Title và description hiển thị như mong muốn.
- Labels, annotations và tags có đúng giá trị.
- Owner/System hiển thị thành quan hệ hợp lệ.
- TechDocs hoặc liên kết repository hoạt động nếu đã cấu hình integration tương ứng.

## 11. Bài tập thực hành

**Tình huống:** Nhóm Platform cần đưa ba Component vào Software Catalog:

- `orders-api` thuộc namespace `commerce`, xử lý đơn hàng.
- `identity-service` thuộc namespace `platform`, cung cấp xác thực nội bộ.
- `developer-portal` thuộc namespace `platform`, là ứng dụng Backstage của tổ chức.

**Yêu cầu:**

1. Tạo descriptor cho từng Component với `apiVersion`, `kind`, `metadata.name`, `metadata.namespace`, `title` và `description`.
2. Thiết kế ít nhất hai labels dùng chung cho cả ba entity, ví dụ `platform.example.com/tier` và `platform.example.com/runtime`.
3. Thêm annotation repository phù hợp với SCM đang dùng; nếu có TechDocs, khai báo `backstage.io/techdocs-ref` theo cấu trúc tài liệu thực tế.
4. Dùng `metadata.tags` cho từ khóa khám phá, không biến tags thành bản sao của labels.
5. Khai báo `spec.owner` bằng entity reference của Group đã được đăng ký.
6. Đăng ký location và xác nhận cả ba entity xuất hiện trong Catalog.

**Tiêu chí hoàn thành:** Mỗi entity có định danh duy nhất, namespace đúng quy ước, mô tả có ích, labels thống nhất, annotations có consumer phù hợp và không chứa secret. Các quan hệ owner được resolve thành entity thực.

## 12. Checklist trước khi merge

- [ ] `apiVersion` và `kind` đúng với entity cần khai báo.
- [ ] `metadata.name` là định danh ổn định; `metadata.title` dùng cho tên hiển thị.
- [ ] `metadata.namespace` được chọn có chủ ý; hiểu rõ mặc định `default`.
- [ ] `metadata.description` mô tả chức năng cụ thể, không chứa dữ liệu nhạy cảm.
- [ ] Labels dùng key/value thống nhất và có quy ước giá trị.
- [ ] Annotations dùng key có consumer hỗ trợ và value đúng định dạng.
- [ ] Tags chỉ dùng làm từ khóa khám phá.
- [ ] `spec.owner` và các quan hệ tham chiếu entity hợp lệ.
- [ ] Descriptor đã được đăng ký làm Catalog location và ingestion thành công.
- [ ] Không có token, mật khẩu, private key hoặc secret trong metadata.

## 13. Ghi nhớ

Trong Software Catalog, `metadata.name` và `metadata.namespace` xác định **entity là ai**; `title` và `description` giúp con người hiểu entity; `labels` cung cấp taxonomy có cấu trúc; `annotations` kết nối entity với công cụ và hệ thống khác. `tags` hỗ trợ khám phá bằng từ khóa, còn quyền sở hữu Component thường nằm trong `spec.owner`.

Khi nhóm áp dụng quy ước metadata nhất quán, Software Catalog trở thành nguồn thông tin đáng tin cậy cho developer portal, Software Templates, TechDocs và các tích hợp DevOps.

## Tài liệu tham khảo

- [Backstage — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage — Well-known Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/)
- [Backstage — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/)
- [Backstage — Catalog Concepts](https://backstage.io/docs/features/software-catalog/)
- [Backstage — Register Existing Components](https://backstage.io/docs/features/software-catalog/configuration/)
