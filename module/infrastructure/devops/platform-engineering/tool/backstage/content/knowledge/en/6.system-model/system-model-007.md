# Khai báo phụ thuộc bằng dependsOn và các trường quan hệ hỗ trợ

> **Học phần:** DEVOPS_BACKSTAGE  
> **Chương:** Mô hình hệ thống  
> **Mục tiêu:** Xây dựng cổng thông tin lập trình viên với Backstage, kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ. Bài học tập trung mô hình hóa quan hệ giữa các entity để người dùng hiểu một component cần gì, cung cấp API nào, thuộc hệ thống nào và liên hệ với đội nào.

## 1. Tại sao cần khai báo quan hệ trong Software Catalog?

Một Software Catalog hữu ích cần mô tả nhiều hơn tên và mô tả của từng dịch vụ. Khi một đội vận hành portal, họ cần trả lời những câu hỏi như:

- payments-api phụ thuộc database và dịch vụ nào?
- Component nào đang sử dụng API định danh?
- API nào được một component cung cấp?
- Một component thuộc System nào và do Group nào chịu trách nhiệm?
- Nếu một Resource gặp sự cố, những component nào có thể bị ảnh hưởng?
- Một nhóm có những thành viên và nhóm con nào?

Backstage biểu diễn những mối liên hệ này bằng **entity relations**. Các quan hệ được hình thành từ trường trong spec của entity, sau đó Catalog đưa chúng vào mô hình dữ liệu để giao diện và plugin có thể đọc, hiển thị hoặc truy vấn.

spec.dependsOn là trường thường dùng để mô tả phụ thuộc giữa các Component và Resource. Tuy nhiên, một mô hình tốt còn cần những trường quan hệ khác như providesApis, consumesApis, system, subcomponentOf, owner và các quan hệ tổ chức.

Ví dụ, một dịch vụ thanh toán có thể:

- phụ thuộc một dịch vụ định danh và một database;
- tiêu thụ API định danh;
- cung cấp API thanh toán cho các component khác;
- thuộc System thương mại;
- được Group Payments sở hữu.

Nếu chỉ ghi tên dịch vụ mà bỏ qua các quan hệ này, Catalog vẫn có thể liệt kê entity nhưng khó thể hiện cấu trúc và tác động giữa các phần của hệ thống.

## 2. Entity reference và quan hệ có hướng

Một relation trong Catalog có ba phần quan trọng:

| Thành phần | Ý nghĩa |
| --- | --- |
| Source entity | Entity đang khai báo hoặc mang quan hệ |
| Relation type | Loại quan hệ, ví dụ dependsOn, ownedBy, consumesApi |
| Target reference | Entity ở đầu bên kia của quan hệ |

Relation có **hướng**. Nếu component A phụ thuộc resource B, quan hệ đi từ A đến B với loại dependsOn. Ở chiều ngược lại, B có quan hệ dependencyOf trỏ về A.

~~~mermaid
flowchart LR
  A["Component<br/>payments-api"] -->|"dependsOn"| B["Resource<br/>payments-db"]
  B -->|"dependencyOf"| A
  A -->|"consumesApi"| C["API<br/>identity-api"]
  C -->|"apiConsumedBy"| A
  D["Component<br/>identity-service"] -->|"providesApi"| C
  C -->|"apiProvidedBy"| D
~~~

Trong sơ đồ:

- payments-api cần payments-db để hoạt động.
- payments-api sử dụng API định danh.
- identity-service cung cấp API định danh.

Relation ngược giúp người dùng đi theo cả hai chiều. Khi xem database, họ có thể tìm component nào phụ thuộc vào database đó; khi xem component, họ có thể xem những thành phần mà component cần.

### 2.1. Entity reference có cấu trúc như thế nào?

Entity reference đầy đủ thường có dạng:

~~~text
kind:namespace/name
~~~

Ví dụ:

~~~text
component:default/payments-api
resource:default/payments-db
api:default/identity-api
group:default/payments
system:default/commerce
~~~

Các phần có ý nghĩa:

- kind xác định loại entity: Component, Resource, API, Group, System...
- namespace phân vùng tên entity; nhiều Catalog nhỏ chỉ dùng namespace default.
- name là tên kỹ thuật trong metadata.name, không phải metadata.title.

Một số trường cho phép viết reference rút gọn và áp dụng kind hoặc namespace mặc định. Khi học cách mô hình hóa và khi cần tránh nhầm lẫn giữa các loại entity trùng tên, nên dùng reference đầy đủ. Đặc biệt, không suy đoán kind của target chỉ từ tên như payments-db; hãy kiểm tra entity đích và schema của trường đang sử dụng.

Tên trong reference phải khớp với entity thực tế trong Catalog. Nếu namespace hoặc kind không đúng, relation có thể trỏ đến một định danh khác với entity mà người viết mong muốn.

## 3. Khai báo phụ thuộc bằng spec.dependsOn

spec.dependsOn là một danh sách entity reference mô tả những Component hoặc Resource mà entity hiện tại cần để hoạt động. Đây là quan hệ tổng quát, có thể dùng để mô tả ví dụ:

- Một website cần một thư viện component trong quá trình build.
- Một backend service sử dụng database.
- Một component cần một service nội bộ để thực hiện nghiệp vụ.
- Một resource phụ thuộc một resource nền tảng khác.

Ví dụ payments-api phụ thuộc một component định danh và một resource database:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: API xử lý thanh toán
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/commerce
  dependsOn:
    - component:default/identity-service
    - resource:default/payments-db
~~~

Hai phần tử trong dependsOn có cùng vai trò về mặt cú pháp: mỗi phần tử là một entity reference. Loại entity được ghi rõ để Catalog và người đọc hiểu đúng target.

Với descriptor trên, relation được tạo theo hướng:

~~~text
component:default/payments-api
  --dependsOn--> component:default/identity-service

component:default/payments-api
  --dependsOn--> resource:default/payments-db
~~~

Ở phía target, relation ngược tương ứng là:

~~~text
component:default/identity-service
  --dependencyOf--> component:default/payments-api

resource:default/payments-db
  --dependencyOf--> component:default/payments-api
~~~

Relation ngược được Catalog tạo trong mô hình quan hệ. Người viết không cần tự thêm một trường relations vào descriptor để tạo ra nó.

### 3.1. Phân biệt dependsOn và dependencyOf

Hai tên này biểu diễn hai hướng nhìn của cùng một ý nghĩa phụ thuộc:

| Field trong descriptor | Cách đọc từ entity hiện tại | Relation được tạo |
| --- | --- | --- |
| spec.dependsOn: [B] | A cần B | A dependsOn B; B dependencyOf A |
| spec.dependencyOf: [A] | Entity hiện tại là dependency của A | B dependencyOf A; A dependsOn B |

Ví dụ, nếu muốn khai báo từ phía database rằng payments-api sử dụng nó, có thể mô tả:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: payments-db
spec:
  type: database
  owner: group:default/payments
  dependencyOf:
    - component:default/payments-api
~~~

Hai cách biểu diễn đều có thể mô tả quan hệ. Trong một hệ thống, nên chọn cách khai báo nhất quán theo nguồn thông tin có thẩm quyền và tránh để nhiều repository cùng quản lý một quan hệ theo các hướng khác nhau. Việc khai báo cả hai phía cho cùng một cạnh thường làm tăng công sức đồng bộ và dễ tạo dữ liệu khó bảo trì.

### 3.2. Chọn đúng loại dependency

dependsOn diễn tả nhu cầu phụ thuộc tổng quát, không tự mô tả mọi chi tiết kỹ thuật của dependency. Ví dụ, quan hệ này không tự cho biết:

- API nào được gọi hoặc endpoint cụ thể;
- dependency có bắt buộc ở runtime hay chỉ trong build;
- phiên bản tối thiểu/tối đa của thư viện;
- timeout, retry, SLA hoặc mức độ quan trọng;
- trạng thái health của dependency;
- dependency có thể thay thế bằng hệ thống khác hay không.

Nếu cần các thông tin này, hãy dùng API entity definition, metadata bổ sung theo quy ước tổ chức, hệ thống quản lý service dependency chuyên biệt hoặc plugin tích hợp. Không nên nhồi mọi thuộc tính vận hành vào một danh sách dependsOn.

dependsOn cũng không tự động quét mã nguồn để suy ra quan hệ. Người sở hữu hệ thống cần khai báo hoặc đồng bộ quan hệ từ một nguồn dữ liệu có thẩm quyền.

## 4. Các trường quan hệ hỗ trợ thường dùng

Các field trong spec được chọn theo ý nghĩa của quan hệ. Không nên dùng dependsOn cho mọi liên kết chỉ vì nó là trường quen thuộc.

### 4.1. Quan hệ API: providesApis và consumesApis

Dùng khi muốn mô hình hóa API entity một cách rõ ràng:

- providesApis: Component hoặc System cung cấp API nào?
- consumesApis: Component hoặc System sử dụng API nào?

Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: identity-service
spec:
  type: service
  lifecycle: production
  owner: group:default/identity
  providesApis:
    - api:default/identity-api
~~~

Component khác tiêu thụ API đó:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  consumesApis:
    - api:default/identity-api
~~~

API cũng được mô tả bằng entity riêng:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: identity-api
  description: API xác thực danh tính nội bộ
spec:
  type: openapi
  lifecycle: production
  owner: group:default/identity
  system: system:default/identity
  definition: |
    openapi: 3.0.0
    info:
      title: Identity API
      version: 1.0.0
    paths: {}
~~~

Các relation thường được tạo:

| Field nguồn | Relation từ source | Relation ngược |
| --- | --- | --- |
| providesApis | providesApi | apiProvidedBy |
| consumesApis | consumesApi | apiConsumedBy |

Sử dụng API entity riêng giúp Catalog biểu diễn hợp đồng API, định dạng như OpenAPI/AsyncAPI/GraphQL, owner và các component cung cấp hoặc tiêu thụ hợp đồng đó. consumesApis thể hiện việc tiêu thụ API rõ nghĩa hơn việc ghi API như một dependency chung.

### 4.2. Quan hệ phân cấp: system và subcomponentOf

spec.system xác định System mà entity thuộc về. Component, API hoặc Resource có thể dùng trường này để gắn với một System. System có thể thuộc một Domain thông qua spec.domain.

spec.subcomponentOf biểu diễn một Component là bộ phận của Component cha.

Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-worker
spec:
  type: service
  lifecycle: production
  owner: group:default/commerce
  system: system:default/commerce
  subcomponentOf: component:default/checkout-platform
~~~

Các field này tạo quan hệ thuộc về như partOf và quan hệ ngược hasPart. Chúng giúp mô hình hóa cấu trúc tổ chức và sản phẩm.

Không nhầm lẫn:

- system: component thuộc một System ở mức sản phẩm/hệ thống.
- subcomponentOf: component là một phần của Component khác.
- dependsOn: component cần một component hoặc resource khác để hoạt động.

Một component có thể vừa thuộc một System, vừa là subcomponent của một Component, vừa phụ thuộc nhiều Resource. Ba quan hệ trả lời ba câu hỏi khác nhau.

### 4.3. Quan hệ sở hữu: owner

spec.owner tham chiếu tới User hoặc Group chịu trách nhiệm cuối cùng với entity. Ví dụ:

~~~yaml
spec:
  owner: group:default/payments
~~~

Catalog thường tạo relation:

- ownedBy: entity hiện tại thuộc trách nhiệm của User/Group.
- ownerOf: User/Group là chủ sở hữu của entity.

Owner giúp người dùng biết liên hệ với đội nào khi có sự cố hoặc cần thay đổi. **Owner không tự động cấp quyền runtime.** Plugin hoặc backend vẫn cần kiểm tra authorization theo chính sách riêng của tổ chức.

### 4.4. Quan hệ tổ chức: memberOf, parent và children

Các entity User và Group có thể mô tả quan hệ thành viên và cấu trúc nhóm:

- spec.memberOf: User hoặc Group là thành viên của Group nào.
- spec.parent và spec.children: mô tả cấu trúc cha/con của Group trong các trường hợp phù hợp với schema.

Các relation tương ứng thường gồm:

| Field | Relation từ entity hiện tại | Relation ngược |
| --- | --- | --- |
| memberOf | memberOf | hasMember |
| parent / children | childOf / parentOf | parentOf / childOf |

Ví dụ một User thuộc Group Payments:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: linh.nguyen
spec:
  profile:
    displayName: Linh Nguyen
  memberOf:
    - group:default/payments
~~~

Các relation tổ chức thường được tạo từ nguồn identity provider hoặc catalog location được cấu hình. Khi đồng bộ người dùng và nhóm từ LDAP/SCIM/SSO, cần hiểu rõ nguồn nào là nguồn sự thật để tránh tạo hai bản ghi nhóm hoặc quan hệ membership mâu thuẫn.

## 5. Bảng tổng hợp field và relation

Bảng dưới đây tóm tắt các quan hệ phổ biến trong mô hình Catalog mặc định. Field được hỗ trợ phụ thuộc vào kind, apiVersion, schema và processor đang xử lý entity.

| Field trong spec | Entity thường khai báo | Target | Relation từ source | Relation ngược |
| --- | --- | --- | --- | --- |
| dependsOn | Component, Resource | Component, Resource | dependsOn | dependencyOf |
| dependencyOf | Component, Resource | Component, Resource | dependencyOf | dependsOn |
| providesApis | Component, System | API | providesApi | apiProvidedBy |
| consumesApis | Component, System | API | consumesApi | apiConsumedBy |
| system | Component, API, Resource | System | partOf | hasPart |
| subcomponentOf | Component | Component | partOf | hasPart |
| domain | System | Domain | partOf | hasPart |
| owner | Nhiều kind | Group, User | ownedBy | ownerOf |
| memberOf | User, Group | Group | memberOf | hasMember |
| parent / children | Group | Group | childOf / parentOf | parentOf / childOf |

Lưu ý: Bảng là bản đồ khái niệm để chọn đúng quan hệ. Hãy kiểm tra descriptor format và schema của từng kind trước khi thêm field. Không phải mọi field đều được phép trên mọi entity type.

## 6. Mô hình hóa một hệ thống thanh toán hoàn chỉnh

Giả sử portal cần mô tả một phần của hệ thống thương mại:

- payments-api: component xử lý giao dịch thanh toán.
- payments-db: resource lưu dữ liệu giao dịch.
- identity-service: component xác thực.
- identity-api: API do identity-service cung cấp.
- commerce: System gom nhóm các component liên quan đến thương mại.

### 6.1. Component thanh toán

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: Xử lý giao dịch và trạng thái thanh toán
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/commerce
  dependsOn:
    - component:default/identity-service
    - resource:default/payments-db
  consumesApis:
    - api:default/identity-api
  providesApis:
    - api:default/payments-api
~~~

### 6.2. Resource database

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: payments-db
  description: PostgreSQL database lưu giao dịch thanh toán
spec:
  type: database
  owner: group:default/payments
  system: system:default/commerce
~~~

### 6.3. Component định danh

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: identity-service
  description: Dịch vụ xác thực và quản lý danh tính
spec:
  type: service
  lifecycle: production
  owner: group:default/identity
  system: system:default/commerce
  providesApis:
    - api:default/identity-api
~~~

### 6.4. API định danh

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: identity-api
  description: Hợp đồng API xác thực nội bộ
spec:
  type: openapi
  lifecycle: production
  owner: group:default/identity
  system: system:default/commerce
  definition: |
    openapi: 3.0.0
    info:
      title: Identity API
      version: 1.0.0
    paths: {}
~~~

Các descriptor là những entity độc lập. Chúng có thể nằm trong cùng repository hoặc ở các location được Catalog ingest, miễn là reference và quyền truy cập nguồn dữ liệu được cấu hình đúng.

### 6.5. Đồ thị kết quả mong đợi

~~~mermaid
flowchart TB
  Payments["Component<br/>payments-api"]
  Identity["Component<br/>identity-service"]
  DB[("Resource<br/>payments-db")]
  IdentityAPI["API<br/>identity-api"]
  PaymentAPI["API<br/>payments-api"]
  System["System<br/>commerce"]

  Payments -->|"dependsOn"| Identity
  Payments -->|"dependsOn"| DB
  Payments -->|"consumesApi"| IdentityAPI
  Identity -->|"providesApi"| IdentityAPI
  Payments -->|"providesApi"| PaymentAPI

  Payments -->|"partOf"| System
  Identity -->|"partOf"| System
  DB -->|"partOf"| System
  IdentityAPI -->|"partOf"| System
~~~

Sơ đồ mô tả các cạnh theo chiều quan hệ được tạo từ descriptor. Khi xem từ entity ở đầu bên kia, Catalog có thể cung cấp relation ngược tương ứng. Đồ thị không tự nói rằng một API đang khỏe, database có sẵn hay một request đang đi qua component nào; nó chỉ mô tả các quan hệ đã được khai báo và xử lý.

## 7. Field relations và root field relations khác nhau thế nào?

Một điểm dễ nhầm là spec.dependsOn với root field relations.

Trong descriptor YAML, người quản lý Catalog khai báo các trường đầu vào như:

~~~yaml
spec:
  dependsOn:
    - resource:default/payments-db
~~~

Catalog xử lý entity và tạo relation. Entity đọc từ Catalog API có thể có dạng:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
spec:
  type: service
  dependsOn:
    - resource:default/payments-db
relations:
  - type: dependsOn
    targetRef: resource:default/payments-db
~~~

relations ở root là dữ liệu quan hệ do Catalog tạo và trả về. Đây là field chỉ đọc trong descriptor thông thường; không tự ghi relations vào catalog-info.yaml để thay thế spec.dependsOn. Các processor có thể suy ra quan hệ từ nhiều nguồn khác nhau, ví dụ metadata entity, file CODEOWNERS hoặc processor mở rộng. Khi viết plugin tiêu thụ mô hình Catalog, nên dùng relation đã được Catalog cung cấp như nguồn dữ liệu quan hệ, thay vì giả định một field trong YAML là nguồn duy nhất.

Một entity có thể có relation dù quan hệ đó không đến trực tiếp từ field mà người viết đang xem. Do đó, plugin nên xử lý relations có thể vắng mặt, relation chưa được tạo hoặc target chưa được đồng bộ.

## 8. Đọc quan hệ trong plugin và giao diện portal

Khi một plugin cần hiển thị dependency, nó có thể đọc entity lấy từ Catalog API rồi lọc các relation phù hợp.

Ví dụ TypeScript minh họa cách lấy các dependency trực tiếp từ entity:

~~~typescript
type EntityRelation = {
  type: string;
  targetRef: string;
};

type CatalogEntitySummary = {
  kind: string;
  metadata: {
    name: string;
    namespace?: string;
  };
  relations?: EntityRelation[];
};

function getDependencies(entity: CatalogEntitySummary): string[] {
  return (entity.relations ?? [])
    .filter(relation => relation.type === 'dependsOn')
    .map(relation => relation.targetRef);
}
~~~

Đoạn code chỉ minh họa cách đọc dữ liệu đã nhận; trong plugin thật nên dùng type của Catalog entity từ package Backstage tương ứng với phiên bản đang dùng. Không nên tự dựng một type riêng nếu đã có kiểu chính thức.

Một trang entity có thể trình bày:

- Danh sách dependency trực tiếp.
- Danh sách component phụ thuộc vào entity hiện tại (dependencyOf).
- API được cung cấp và API được tiêu thụ.
- System, Domain và owner.
- Liên kết đến entity đích để điều hướng.

Một số cách hiển thị hữu ích:

| Cách hiển thị | Khi nào hữu ích |
| --- | --- |
| Danh sách quan hệ | Xem nhanh component cần gì hoặc cung cấp gì |
| Đồ thị dependency | Hiểu mối liên hệ giữa nhiều service/resource |
| Trang entity đích | Điều tra một dependency cụ thể |
| Bộ lọc theo relation type | Tập trung vào API, ownership hoặc phụ thuộc |
| Tìm kiếm ngược | Tìm những component bị ảnh hưởng khi một resource gặp sự cố |

Có thể sử dụng Catalog Graph plugin hoặc tự xây giao diện đồ thị tùy nhu cầu. Khi hiển thị dependency bậc nhiều, cần kiểm soát số node, xử lý vòng lặp và phân biệt dependency trực tiếp với dependency gián tiếp. Không nên suy diễn dependency gián tiếp chỉ bằng cách nhìn một cạnh.

## 9. Mở rộng relation cho custom entity kind

Mô hình mặc định có những kind và relation phổ biến. Tổ chức có thể muốn khai báo kind riêng, ví dụ Technology, Platform hoặc DataProduct. Khi đó cần mở rộng Catalog model để schema biết field nào tạo relation và relation nào được phép nối hai kind.

Ví dụ ý tưởng: một Component phụ thuộc Technology:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: customer-portal
spec:
  type: website
  owner: group:default/customer-experience
  dependsOn:
    - technology:default/react
~~~

Không nên giả định technology tự được chấp nhận trong dependsOn của mô hình mặc định. Field schema có thể giới hạn allowedKinds và Catalog cần biết kind Technology.

Với các phiên bản hỗ trợ Catalog model layers, có thể khai báo kind, schema, relation field và relation pair trong model layer. Ví dụ API model layer hiện được tài liệu Backstage đánh dấu alpha; cần kiểm tra phiên bản trước khi dùng:

~~~typescript
model.addRelationPair({
  fromKind: ['Component', 'Resource'],
  toKind: 'Technology',
  description: 'A component or resource depends on a technology.',
  forward: { type: 'dependsOn', title: 'depends on' },
  reverse: { type: 'dependencyOf', title: 'dependency of' },
});
~~~

Đoạn trên chỉ minh họa phần relation pair. Schema của field cũng phải cho phép target kind tương ứng. Relation pair xác định cặp relation thuận/ngược; nó không tự thay thế quy tắc allowedKinds của field.

Nếu dự án dùng cơ chế Catalog extension dựa trên processor thay vì model layer, hãy triển khai và đăng ký processor theo hướng dẫn của phiên bản đó. Không trộn API alpha của model layer với ví dụ processor cũ mà không xác minh tương thích.

## 10. Kiểm tra và xử lý lỗi quan hệ

Khi một dependency không xuất hiện trong giao diện, kiểm tra theo thứ tự:

1. **Descriptor:** field có nằm dưới spec và đúng chính tả không?
2. **Kind:** entity nguồn có hỗ trợ field này không?
3. **Reference:** kind, namespace và name có đúng không?
4. **Target:** entity đích đã được đăng ký/ingest vào Catalog chưa?
5. **Schema:** target kind có nằm trong allowedKinds của field không?
6. **Processor/model:** Catalog có processor hoặc model layer tạo relation đó không?
7. **Readback:** entity trả về từ Catalog API có relation mong đợi không?
8. **UI/plugin:** giao diện có đang lọc đúng relation type và đúng chiều không?

Các lỗi thường gặp:

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Không thấy dependency | Field đặt sai vị trí hoặc entity chưa được re-ingest | Kiểm tra spec.dependsOn, location và trạng thái refresh |
| Relation trỏ sai entity | Reference rút gọn bị hiểu theo default kind/namespace khác mong đợi | Dùng reference đầy đủ kind:namespace/name |
| Target không mở được | Entity đích chưa tồn tại hoặc chưa được ingest | Kiểm tra tên, namespace và nguồn Catalog của target |
| API không hiện ở danh sách dependency | Dùng dependsOn cho API thay vì consumesApis | Khai báo consumesApis và entity API phù hợp |
| Chỉ thấy một chiều | Model/custom kind chưa khai báo relation pair phù hợp hoặc UI chỉ lọc một loại relation | Kiểm tra relation pair, model layer và relation trả về |
| Owner hiển thị sai | spec.owner không trỏ đến User/Group đúng | Kiểm tra entity reference và nguồn đồng bộ identity |
| Component bị gắn nhầm System | spec.system sai namespace/name hoặc System chưa được đồng bộ | Kiểm tra entity System và relation partOf |
| Đồ thị quá rối | Khai báo quan hệ quá rộng hoặc UI tải toàn bộ cạnh | Giới hạn cấp độ, loại relation và số node hiển thị |

Không xóa quan hệ chỉ để làm đồ thị dễ nhìn. Hãy giữ quan hệ có ý nghĩa và dùng bộ lọc hoặc cách trình bày phù hợp để người dùng tập trung vào thông tin cần thiết.

## 11. Bài thực hành: mô hình hóa dependency của Payments

### Yêu cầu

Tạo một nhóm descriptor cho payments-api, payments-db, identity-service và identity-api. Mục tiêu là thể hiện dependency, API consumption/provision, ownership và System.

### Các bước

1. Tạo entity payments-api với owner group:default/payments và system system:default/commerce.
2. Khai báo dependsOn tới identity-service và payments-db.
3. Khai báo consumesApis tới identity-api.
4. Khai báo providesApis tới payments-api (API entity).
5. Tạo entity payments-db với kind Resource, type database và owner phù hợp.
6. Tạo entity identity-service với providesApis tới identity-api.
7. Tạo entity identity-api với kind API, type phù hợp và definition mẫu.
8. Đăng ký các descriptor vào Catalog thông qua location được cấu hình.
9. Đọc entity qua Catalog API hoặc giao diện và kiểm tra relation thuận/ngược.
10. Mở trang entity database và xác định component nào có dependencyOf trỏ tới database.

### Câu hỏi tự kiểm tra

- payments-api phụ thuộc payments-db được khai báo ở field nào?
- Tại sao identity-api nên được tham chiếu bằng consumesApis?
- Khi payments-api có dependsOn trỏ đến payments-db, relation ngược trên database có tên gì?
- Vì sao không nên tự thêm root field relations vào descriptor YAML?
- spec.owner có tự cấp quyền triển khai production cho Group Payments không?
- Nếu Technology là custom kind, cần kiểm tra những gì trước khi dùng nó làm target của dependency?

### Tiêu chí hoàn thành

| Tiêu chí | Bằng chứng |
| --- | --- |
| Entity reference đúng | Kind, namespace và name trỏ đến entity mong muốn |
| Dependency đúng chiều | payments-api có relation dependsOn tới database và identity service |
| Quan hệ API rõ ràng | identity-service cung cấp và payments-api tiêu thụ identity-api |
| Relation ngược tồn tại | Database có dependencyOf tới payments-api |
| System và owner hợp lý | Các entity hiển thị đúng System và Group sở hữu |
| Plugin đọc được dữ liệu | Component hiển thị đúng relation từ Catalog response |

## 12. Những nhầm lẫn cần tránh

- **Nhầm dependsOn với consumesApis:** dùng consumesApis khi quan hệ là tiêu thụ một API entity.
- **Nhầm system với dependsOn:** thuộc một System không có nghĩa entity phụ thuộc vào System đó theo nghĩa vận hành.
- **Nhầm owner với authorization:** owner biểu diễn trách nhiệm, không phải chính sách cấp quyền.
- **Tự ghi relations trong descriptor:** relation là dữ liệu do Catalog tạo, descriptor khai báo field trong spec.
- **Coi relation là trạng thái runtime:** Catalog relation không xác nhận database đang online hoặc API đang hoạt động.
- **Dùng reference rút gọn không kiểm soát:** reference đầy đủ giúp tránh nhầm kind và namespace.
- **Giả định mọi custom kind đều có relation ngược:** cần schema và model/processor khai báo cặp quan hệ phù hợp.
- **Khai báo dependency mà không có owner:** quan hệ có thể đúng về kỹ thuật nhưng không có đội chịu trách nhiệm cập nhật khi hệ thống thay đổi.

## 13. Checklist trước khi đưa relation vào Catalog dùng chung

- [ ] Xác định rõ entity nguồn và entity đích của từng quan hệ.
- [ ] Chọn đúng field theo ý nghĩa: dependency, API, ownership, membership hay hierarchy.
- [ ] Dùng reference đúng kind:namespace/name, đặc biệt khi entity nằm khác namespace.
- [ ] Kiểm tra target kind có được schema của field cho phép.
- [ ] Kiểm tra entity đích đã được ingest và có định danh ổn định.
- [ ] Không ghi root field relations vào descriptor YAML thông thường.
- [ ] Kiểm tra cả relation thuận và relation ngược từ Catalog response.
- [ ] Đồng bộ ownership và membership với nguồn danh tính có thẩm quyền.
- [ ] Không dùng owner relation thay cho authorization.
- [ ] Phân biệt dependency khai báo với health, SLA và runtime telemetry.
- [ ] Nếu thêm custom kind, khai báo schema, allowed kinds và relation pair/processor theo phiên bản Backstage.
- [ ] Review thay đổi descriptor qua Git để có lịch sử và người chịu trách nhiệm.

## Tài liệu tham khảo

- [Backstage — Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/): cấu trúc entity, field của từng kind và relation được sinh ra.
- [Backstage — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/): ý nghĩa và chiều của các relation phổ biến.
- [Backstage — Catalog Model Layers](https://backstage.io/docs/features/software-catalog/catalog-model-layers/): mở rộng kind, schema và relation pair; tính năng được đánh dấu alpha trong tài liệu hiện hành.
- [Backstage — Entity References](https://backstage.io/docs/features/software-catalog/references/): cách tham chiếu entity trong Catalog.
- [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/): tài liệu về Software Catalog và các cách khám phá entity.

> **Lưu ý phiên bản:** Schema field, relation pair và cơ chế mở rộng Catalog có thể thay đổi theo phiên bản Backstage. Các ví dụ ở đây sử dụng descriptor format backstage.io/v1alpha1 và mô hình relation phổ biến; hãy đối chiếu tài liệu của phiên bản mà repository đang khóa trước khi áp dụng.
