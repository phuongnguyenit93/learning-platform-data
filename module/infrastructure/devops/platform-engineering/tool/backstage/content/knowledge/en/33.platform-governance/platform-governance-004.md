# Quy định chủ sở hữu cho entity, template, plugin và tài liệu

## 1. Vì sao cần quy định ownership trong Backstage?

Backstage Software Catalog tập hợp thông tin về service, API, resource, system, team và các thành phần nền tảng. Software Templates giúp lập trình viên tự phục vụ; plugin kết nối portal với công cụ DevOps; TechDocs đưa tài liệu kỹ thuật tới đúng nơi làm việc. Khi các đối tượng này không có chủ sở hữu rõ ràng, tổ chức khó biết ai chịu trách nhiệm vận hành, xử lý lỗ hổng, duyệt thay đổi, cập nhật tài liệu hoặc tiếp nhận sự cố.

Ownership trong Backstage cần được quản trị như một hợp đồng vận hành. Mỗi entity, template, plugin và bộ tài liệu cần có một đội chịu trách nhiệm lâu dài, kênh liên hệ, quy trình chuyển giao và bằng chứng kiểm tra định kỳ.

Sau bài học, người học có thể:

- Thiết kế mô hình ownership dựa trên User và Group trong Software Catalog.
- Dùng **spec.owner** và các relation do Catalog tạo để thể hiện quyền sở hữu.
- Đặt owner cho Component, API, Resource, System, Domain và Template theo schema của từng loại entity.
- Biểu diễn ownership của plugin một cách nhất quán trong Catalog.
- Gắn tài liệu TechDocs với entity và đội sở hữu entity đó.
- Phân biệt ownership metadata với authorization và approval.
- Xây dựng quy tắc kiểm tra owner trong CI và quy trình Catalog.
- Xử lý entity mồ côi, owner không còn hoạt động, chuyển giao team và offboarding.
- Thiết lập RACI, audit, SLA và quy trình xem xét ownership định kỳ.

## 2. Những khái niệm cần phân biệt

Các vai trò dưới đây có thể do cùng một người hoặc nhiều đội đảm nhiệm, nhưng không nên gộp thành một khái niệm:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Accountable owner | Đội chịu trách nhiệm cuối cùng về vòng đời và kết quả của tài sản | group:default/payments-team |
| Maintainer | Người trực tiếp duy trì code, cấu hình hoặc nội dung | Thành viên trong payments-team |
| Technical contact | Kênh nhận câu hỏi kỹ thuật | Slack/Teams channel hoặc issue tracker |
| Business owner | Đơn vị chịu trách nhiệm về mục tiêu nghiệp vụ | Product group |
| Approver | Người có thẩm quyền phê duyệt một hành động cụ thể | Release approver |
| Operator/on-call | Người hoặc đội xử lý cảnh báo và sự cố | On-call rotation |
| Requester | Người tạo yêu cầu hoặc khởi chạy template | Developer sử dụng portal |

Một người khởi chạy Software Template không mặc nhiên là owner của Component mới. Người tạo tài liệu cũng không mặc nhiên là người chịu trách nhiệm duy trì nội dung sau khi họ chuyển nhóm.

## 3. Mô hình ownership trong Software Catalog

### 3.1. User và Group

Backstage Catalog biểu diễn người dùng và nhóm bằng entity:

- User: **user:default/alex**.
- Group: **group:default/platform-engineering**.

Group thường đại diện cho một đội hoặc đơn vị có trách nhiệm lâu dài. User đại diện cho cá nhân. Đối với tài sản production, nên dùng Group làm accountable owner để ownership không mất đi khi một cá nhân nghỉ việc hoặc chuyển nhóm.

Group có thể có quan hệ cha/con và danh sách thành viên. Nguồn dữ liệu User/Group thường đến từ identity provider hoặc catalog provider được tổ chức cấu hình. Không nên duy trì một danh sách thành viên thủ công trong nhiều nơi nếu identity provider đã là nguồn sự thật.

### 3.2. Entity reference

Entity reference xác định duy nhất một entity bằng kind, namespace và name:

~~~text
group:default/platform-engineering
component:default/payments-api
template:default/create-service
~~~

Khi điền owner, dùng entity reference đầy đủ hoặc dạng rút gọn được schema/namespace mặc định hỗ trợ. Trong metadata dùng chung giữa nhiều namespace, reference đầy đủ giúp tránh nhầm lẫn.

### 3.3. Trường spec.owner

Với các loại entity có hỗ trợ trường owner trong schema của chúng, spec.owner xác định entity chịu trách nhiệm. Catalog có thể tạo các relation như:

- ownedBy: entity hiện tại được sở hữu bởi entity owner.
- ownerOf: owner có quyền sở hữu entity tương ứng.

Relation được tạo từ dữ liệu entity và processor của Catalog. Có thể truy vấn relation để xem các tài sản của một Group hoặc owner của một Component.

Không tự thêm spec.owner vào mọi loại entity nếu schema không định nghĩa field đó. Hãy kiểm tra schema của kind và phiên bản Backstage đang chạy. Ownership chính nên dùng field chuẩn khi có; custom annotation chỉ bổ sung các vai trò hoặc thông tin mà schema chuẩn không biểu diễn.

### 3.4. Ownership không đồng nghĩa quyền truy cập

spec.owner là metadata trách nhiệm. Nó không tự cấp quyền sửa repository, đọc secret, tạo deployment hoặc phê duyệt production. Authorization cần được thực thi bởi Backstage Permission Framework, API đích, SCM, CI/CD và hệ thống IAM.

Ví dụ:

- payments-team là owner của payments-api.
- Developer có thể đọc trang Catalog của payments-api.
- Chỉ một số thành viên hoặc service identity được phép tạo release.
- Production deployment vẫn cần approval theo change policy.

Không dùng quan hệ owner như một ACL duy nhất nếu hệ thống có yêu cầu bảo mật hoặc phân tách nhiệm vụ.

## 4. Chuẩn hóa ownership cho từng loại tài sản

| Tài sản | Cách biểu diễn | Owner chịu trách nhiệm |
| --- | --- | --- |
| Component/service | Catalog Component với owner | Code, runtime, SLO và lifecycle |
| API | Catalog API với owner nếu schema hỗ trợ | Contract, versioning, compatibility |
| Resource | Catalog Resource với owner nếu schema hỗ trợ | Hạ tầng hoặc tài nguyên được quản lý |
| System | Catalog System với owner | Ranh giới hệ thống và phối hợp các component |
| Domain | Catalog Domain với owner | Nhóm năng lực nghiệp vụ |
| Software Template | Template entity với owner | Chất lượng template, action, policy và hỗ trợ |
| Backstage plugin | Đại diện plugin bằng Component hoặc mô hình catalog đã chuẩn hóa | Code, release, permission, dependency và hỗ trợ |
| TechDocs | Tài liệu gắn với Catalog entity | Nội dung, độ chính xác và lịch cập nhật của entity owner |

Không phải mọi loại tài sản đều có một kind riêng trong Catalog. Đặc biệt, Backstage core không cung cấp một kind Plugin phổ quát để đại diện mọi plugin đã cài. Tổ chức có thể đại diện một plugin như Component, dùng custom kind có schema được quản lý, hoặc dùng metadata liên kết với một Component sở hữu package.

## 5. Quy định ownership cho Group và User

### 5.1. Group phải có owner và cấu trúc rõ ràng

Một Group cần có:

- Entity reference ổn định.
- Display name và mô tả trách nhiệm.
- Type phù hợp, ví dụ team hoặc department.
- Thành viên và quan hệ cha/con được đồng bộ.
- Kênh liên hệ hoặc link tới trang team nếu có.
- Quy trình tiếp nhận ownership khi nhóm đổi tên hoặc giải thể.

Ví dụ Group:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments-team
  namespace: default
  title: Payments Team
  description: Đội chịu trách nhiệm các dịch vụ thanh toán
  links:
    - url: https://intranet.example.test/teams/payments
      title: Team handbook
      icon: dashboard
spec:
  type: team
  profile:
    displayName: Payments Team
    email: payments-team@example.test
  children: []
  members:
    - alex
    - sam
~~~

Đây là ví dụ catalog descriptor. Trong hệ thống thực tế, danh sách thành viên nên đến từ nguồn identity/Group provider được chọn. Không tạo một bản sao thủ công nếu provider sẽ ghi đè dữ liệu đó ở lần refresh tiếp theo.

### 5.2. User entity không nên là owner duy nhất của tài sản quan trọng

User có thể làm maintainer hoặc technical contact. Với service production, Group thường phù hợp hơn làm owner chính. Nếu một tài sản chỉ có một người duy trì, cần kế hoạch bổ sung người thay thế và chuyển giao.

### 5.3. Group membership phải đồng bộ với identity provider

Kiểm tra:

- User được resolve thành entity đúng.
- Group membership cập nhật khi nhân sự chuyển team.
- Group entity không giữ thành viên đã offboard.
- Nested group/parent-child relationship được xử lý theo policy.
- Entity reference trong owner vẫn trỏ tới Group đang tồn tại.

Không dùng email làm entity reference. Email có thể đổi; entity name/reference nên ổn định và có quy trình migration nếu phải đổi.

## 6. Ownership cho Component, API, Resource, System và Domain

### 6.1. Component/service

Component thường là đơn vị quan trọng nhất đối với developer portal. Owner chịu trách nhiệm về repository, build, deploy, dependency, SLO, on-call, security findings và vòng đời service.

Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: default
  title: Payments API
  description: API xử lý giao dịch thanh toán
  annotations:
    backstage.io/techdocs-ref: dir:.
    platform.example.com/support-channel: '#team-payments'
    platform.example.com/on-call: payments-primary
    platform.example.com/ownership-review: '2026-12-01'
  tags:
    - backend
    - payments
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
  system: payments-platform
  dependsOn:
    - resource:default/payments-database
~~~

Các annotation ví dụ thuộc namespace platform.example.com minh họa quy ước riêng của tổ chức. Chỉ sử dụng domain mà tổ chức kiểm soát; không dùng namespace của bên thứ ba. spec.owner vẫn là ownership chính; annotation cung cấp kênh hỗ trợ, on-call và ngày review.

### 6.2. API

API có thể được sở hữu bởi đội cung cấp contract. Consumer có thể thuộc các đội khác. Owner cần duy trì:

- Schema và tài liệu contract.
- Versioning/deprecation policy.
- Compatibility tests.
- Authentication/authorization requirements.
- SLA/SLO và liên hệ khi có breaking change.

Nếu API schema của phiên bản Backstage đang dùng hỗ trợ owner, điền owner theo entity reference. Nếu không, liên kết API với Component/System owner và ghi rõ quy ước của tổ chức; không tự mở rộng schema core một cách tùy tiện.

### 6.3. Resource

Resource đại diện hạ tầng hoặc tài nguyên phụ thuộc như database, bucket, queue, cluster hoặc managed service. Owner chịu trách nhiệm về:

- Capacity, backup và recovery.
- Access policy và secret rotation.
- Cost allocation.
- Lifecycle và decommission.
- Security patch và incident response.

Với tài nguyên do một service sử dụng nhưng Platform team vận hành, phân biệt platform operator và workload owner bằng metadata/quan hệ rõ ràng. Không gán tất cả resource cho một đội chỉ vì đội đó quản trị cloud account.

### 6.4. System và Domain

System nhóm các Component/API/Resource có liên hệ về chức năng. Domain mô tả nhóm năng lực nghiệp vụ rộng hơn. Owner của System/Domain chịu trách nhiệm về ranh giới và phối hợp, nhưng không nhất thiết thay thế owner vận hành của từng Component.

Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: payments-platform
  namespace: default
spec:
  owner: group:default/payments-team
  domain: commerce
~~~

Nếu một System gồm nhiều đội, chọn một accountable owner duy nhất và ghi các đội contributor/support trong metadata hoặc tài liệu governance. Tránh gán nhiều owner chính không có quy tắc phân xử.

## 7. Quy định owner cho Software Template

Software Template là một tài sản nền tảng có thể tạo ra nhiều repository và service. Owner của template chịu trách nhiệm về:

- Mục tiêu và nhóm người dùng được hỗ trợ.
- Input schema và validation.
- Built-in/custom action được gọi.
- Security boundary và permission.
- Repository skeleton, default config và dependency.
- Documentation, versioning và deprecation.
- Test template và kiểm tra tương thích Backstage.
- Hỗ trợ người dùng khi task thất bại.

### 7.1. Trường owner trong Template entity

Ví dụ:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: create-service
  title: Tạo service theo chuẩn nền tảng
  description: Khởi tạo repository và đăng ký Catalog
  tags:
    - service
    - platform
spec:
  owner: group:default/platform-engineering
  type: service
  parameters:
    - title: Service information
      required:
        - name
      properties:
        name:
          type: string
          minLength: 3
          maxLength: 40
  steps:
    - id: log
      name: Validate request
      action: debug:log
      input:
        message: 'Creating ${{ parameters.name }}'
~~~

Schema và version API cần khớp với Backstage release line của tổ chức. Owner metadata giúp người dùng biết đội chịu trách nhiệm cho template; nó không cấp quyền chạy template hoặc action.

### 7.2. Phân biệt template owner và generated component owner

Template owner là đội duy trì quy trình tạo service. Owner của Component mới là đội sẽ vận hành service được tạo. Hai đội có thể khác nhau.

Không hard-code mọi service mới thành platform-engineering chỉ vì template thuộc Platform team. Hãy yêu cầu requester chọn owner trong danh sách Group được phép hoặc xác định owner qua quy tắc onboarding đã phê duyệt.

### 7.3. Kiểm soát template thay đổi quyền

Thay đổi template có thể làm action tạo repository, cấp quyền hoặc gửi deployment request. Cần:

- Code review bởi template owner.
- Security review khi thay đổi quyền/credential hoặc side effect.
- Test schema và action contract.
- Kiểm tra owner của generated entity.
- Kiểm tra policy cho production hoặc tài nguyên nhạy cảm.
- Version/deprecation notice khi thay đổi breaking.

## 8. Quy định ownership cho Backstage plugin

### 8.1. Plugin không mặc nhiên là Catalog kind

Backstage plugin thường là package frontend, backend hoặc module. Software Catalog không mặc định có một kind Plugin chung cho mọi package. Để quản trị ownership, chọn một cách biểu diễn thống nhất:

1. Đại diện plugin/package bằng một Component entity.
2. Ghi package name, repository, runtime và plugin type bằng annotation.
3. Liên kết Component plugin với System của developer portal.
4. Dùng custom entity kind chỉ khi tổ chức có schema, processor, permission và tooling duy trì nó.

Đối với phần lớn đội Platform Engineering, dùng Component là cách dễ tích hợp với Catalog, relation và TechDocs nhất.

### 8.2. Ví dụ Component đại diện plugin

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: scaffolder-deployment-plugin
  namespace: default
  title: Scaffolder Deployment Integration
  description: Tích hợp deployment request vào Software Templates
  annotations:
    platform.example.com/package-name: '@company/backstage-plugin-scaffolder-deployment'
    platform.example.com/plugin-kind: backend-module
    platform.example.com/source-repository: https://github.com/example/backstage-plugins
    backstage.io/techdocs-ref: dir:.
  links:
    - url: https://github.com/example/backstage-plugins
      title: Source repository
spec:
  type: backstage-plugin
  lifecycle: production
  owner: group:default/platform-engineering
  system: developer-portal
~~~

Tên spec.type là taxonomy do tổ chức lựa chọn; nó không phải một kind Plugin mới. Annotation phải được định nghĩa và dùng nhất quán trong policy, dashboard và CI.

### 8.3. Frontend và backend package có thể có owner khác nhau

Một plugin có thể gồm frontend package, backend plugin/module, API client và infrastructure. Nếu các thành phần do các đội khác nhau duy trì, hãy tạo Component riêng hoặc ghi contributor/support rõ ràng. Vẫn cần một accountable owner cho tích hợp tổng thể để điều phối compatibility và release.

### 8.4. Trách nhiệm của plugin owner

- Theo dõi Backstage compatibility và package dependencies.
- Quản lý release, changelog và security advisories.
- Duy trì permissions và backend routes.
- Quản lý credential/integration config ở backend.
- Test frontend/backend contract.
- Duy trì docs, examples và migration guide.
- Theo dõi usage, errors và deprecation.
- Xử lý incident phát sinh từ plugin.

Không coi đội cài package là owner nếu họ không có khả năng sửa code hoặc xử lý sự cố của package.

## 9. Quy định ownership cho TechDocs và tài liệu kỹ thuật

### 9.1. Tài liệu gắn với Catalog entity

TechDocs tạo và hiển thị tài liệu gắn với entity trong Software Catalog. Entity thường khai báo annotation:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
~~~

Tài liệu thuộc repository/source của entity. Vì vậy, ownership chính thường kế thừa từ owner của Component/API/System hoặc entity liên quan. TechDocs không cần một owner độc lập chỉ để hiển thị trang tài liệu.

Nếu một bộ tài liệu phục vụ nhiều Component, xác định một entity tài liệu/chủ thể sở hữu phù hợp hoặc một owner accountable. Không để tài liệu dùng chung trở thành tài sản vô chủ vì mỗi đội nghĩ đội khác đang quản lý.

### 9.2. Trách nhiệm của documentation owner

- Tính chính xác của kiến trúc và runbook.
- Hướng dẫn onboarding và local development.
- SLO, alert, recovery và incident procedure.
- API usage, dependency và compatibility.
- Data classification và xử lý thông tin nhạy cảm.
- Phiên bản tài liệu và thời điểm rà soát.
- Broken links, build warnings và TechDocs publish failures.

### 9.3. Không nhầm tài liệu công khai với tài liệu được phép truy cập

spec.owner hoặc TechDocs annotation không tự bảo vệ nội dung nhạy cảm. Nếu docs chứa thông tin nội bộ, kiến trúc bảo mật hoặc hướng dẫn vận hành hạn chế, cần kiểm soát access ở portal, storage, reverse proxy hoặc hệ thống xác thực tương ứng.

Không đưa secret, private key, token, dữ liệu khách hàng hoặc cấu hình production nhạy cảm vào docs source. Permission trên Catalog entity không nên được giả định là đã bảo vệ mọi file trong object storage.

### 9.4. Tài liệu không có Catalog entity

Nếu một bộ tài liệu độc lập chưa gắn với Component, tạo một entity đại diện phù hợp theo taxonomy của tổ chức hoặc đưa nó vào entity đang sở hữu. Ghi owner, source location, repository và review date. Tránh quản lý ownership chỉ bằng một dòng trong README không thể truy vấn tập trung.

## 10. Chuẩn hóa custom annotations

Dùng field chuẩn như spec.owner khi có. Custom annotations chỉ bổ sung thông tin mà Catalog schema không biểu diễn trực tiếp.

Ví dụ quy ước:

| Annotation | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| platform.example.com/support-channel | Kênh hỗ trợ | #team-payments |
| platform.example.com/on-call | Rotation hoặc service route | payments-primary |
| platform.example.com/business-owner | Entity reference của business owner | group:default/commerce-product |
| platform.example.com/security-contact | Kênh liên hệ security | #security-platform |
| platform.example.com/ownership-review | Ngày review gần nhất | 2026-12-01 |
| platform.example.com/source-repository | Repository nguồn | URL repo |
| platform.example.com/data-classification | Nhãn phân loại dữ liệu | confidential |

Annotation values là chuỗi. Nếu cần dữ liệu có kiểu phức tạp, dùng field/extension được schema hỗ trợ hoặc một tài liệu governance chuyên biệt thay vì nhét JSON tùy ý vào annotation.

Quy tắc đặt tên:

- Dùng domain namespace mà tổ chức sở hữu.
- Định nghĩa ý nghĩa và allowed values.
- Duy trì một dictionary dùng chung.
- Tránh tạo nhiều annotation gần nghĩa.
- Có owner của schema/metadata convention.
- Version và deprecate annotation cũ có kế hoạch.

## 11. Mô hình RACI cho ownership

RACI giúp phân biệt người thực hiện, người chịu trách nhiệm cuối cùng, người được tham vấn và người được thông báo.

| Hoạt động | Asset owner | Platform team | Security | Developer/requester |
| --- | --- | --- | --- | --- |
| Đăng ký Component owner | A/R | C | I | R |
| Duy trì Catalog schema/convention | C | A/R | C | I |
| Duy trì Software Template | C | A/R | C | I |
| Duy trì plugin platform-wide | C | A/R | C | I |
| Cập nhật service TechDocs | A/R | C | C | R |
| Duyệt production access policy | C | R | A | I |
| Chuyển giao owner | A/R | C | I | R |
| Audit owner coverage | R | A | C | I |

RACI này là ví dụ. Mỗi tổ chức cần chỉ định đúng một accountable role cho từng quyết định và thống nhất khi một tài sản có nhiều contributor.

## 12. Quy trình tạo mới và gán owner

Một quy trình onboarding tài sản có thể gồm:

1. Developer tạo service bằng Software Template.
2. Template yêu cầu owner Group từ danh sách được phép.
3. Backend kiểm tra Group tồn tại và người yêu cầu có quyền đề xuất ownership.
4. Template tạo repository và Catalog descriptor.
5. CI validate entity schema, owner reference và metadata bắt buộc.
6. Catalog ingest entity và tạo ownership relation.
7. Owner Group nhận thông báo hoặc task xác nhận trách nhiệm.
8. TechDocs được build/publish và liên kết với entity.
9. Dashboard ownership hiển thị tài sản mới.

Không cho phép người dùng gửi một string bất kỳ làm owner mà không kiểm tra entity tồn tại. Cũng không nên để template tự chọn Group admin làm owner mặc định cho tất cả service.

### 12.1. Owner selection trong template

Form có thể hiển thị danh sách Group hợp lệ hoặc dùng bước backend lookup. Chỉ cho phép Group thuộc taxonomy đã duyệt:

~~~yaml
parameters:
  - title: Ownership
    required:
      - owner
    properties:
      owner:
        title: Đội chịu trách nhiệm
        type: string
        description: Chọn Group sẽ vận hành service sau khi tạo
        ui:field: OwnerPicker
~~~

OwnerPicker trong ví dụ là custom field extension nếu dự án có triển khai; không phải mặc định được cài ở mọi Backstage. Có thể dùng select field được populate từ Catalog API hoặc custom field validator.

Backend phải kiểm tra lại owner trước khi tạo tài nguyên. Không tin giá trị form vì task input có thể được gửi trực tiếp hoặc bị thay đổi.

## 13. Ownership validation trong CI

CI có thể chặn descriptor thiếu owner hoặc trỏ tới Group không hợp lệ trước khi merge.

Các kiểm tra gợi ý:

- YAML parse và Catalog entity schema validation.
- Entity reference của owner đúng format.
- Owner Group tồn tại trong Catalog snapshot hoặc registry được CI truy cập.
- Group có type hợp lệ và không bị archived.
- Component production có support/on-call metadata bắt buộc.
- Template có owner và tài liệu hỗ trợ.
- Plugin package có source repository và accountable owner.
- TechDocs source tồn tại và build thành công.
- Custom annotation thuộc dictionary được duyệt.

Ví dụ logic kiểm tra (pseudocode):

~~~typescript
type OwnershipRecord = {
  entityRef: string;
  ownerRef?: string;
  lifecycle?: string;
  kind: string;
};

function validateOwnership(
  entity: OwnershipRecord,
  knownGroups: Set<string>,
): string[] {
  const errors: string[] = [];

  if (!entity.ownerRef) {
    errors.push(`${entity.entityRef}: thiếu owner`);
  } else if (!knownGroups.has(entity.ownerRef)) {
    errors.push(`${entity.entityRef}: owner không tồn tại trong Catalog`);
  }

  if (
    entity.lifecycle === 'production' &&
    !entity.ownerRef
  ) {
    errors.push(`${entity.entityRef}: production entity phải có owner`);
  }

  return errors;
}
~~~

Đây là pseudocode để minh họa quy tắc. Trong implementation thật, đọc owner từ đúng vị trí schema của từng kind, chuẩn hóa entity reference bằng Backstage utilities và lấy Group data từ nguồn đáng tin cậy. Không giả định mọi kind có cùng một cấu trúc spec.owner.

### 13.1. Không biến CI thành nguồn sự thật thứ hai

CI chỉ kiểm tra descriptor so với Catalog/identity snapshot. Nguồn sự thật của Group membership vẫn là identity provider hoặc catalog provider được chọn. Nếu CI dùng snapshot cũ, cần hiển thị thời điểm đồng bộ và tránh false negative.

## 14. Enforcement trong Catalog và Permission Framework

### 14.1. Validation và processing

Catalog entity được kiểm tra theo schema và xử lý qua processor/provider. Có thể mở rộng quy trình ingest hoặc CI để phát hiện metadata không hợp lệ. Không nên giả định Catalog core tự thực thi mọi quy tắc ownership riêng của tổ chức.

### 14.2. Permission policy

Backstage Permission Framework cho phép ứng dụng và plugin đánh giá quyền. Chính sách có thể dựa trên user/group, entity ownership, resource và action. Tuy nhiên:

- Quy tắc phải được triển khai trong permission policy và plugin tương ứng.
- Một số endpoint/API cần enforcement riêng.
- UI ẩn nút không thay thế kiểm tra quyền ở backend.
- spec.owner chỉ là input cho policy, không phải policy tự động.
- External API phải kiểm tra credential/service identity và approval của chính nó.

Ví dụ: policy có thể cho thành viên payments-team cập nhật metadata của payments-api; nhưng không nên vì vậy cho phép mọi thành viên tạo production deployment hoặc đọc mọi secret của service.

### 14.3. Tách ownership và approval

Owner có thể là người đề xuất hoặc reviewer, nhưng một số hành động cần approver độc lập. Ví dụ:

- Thay đổi owner của chính mình.
- Chuyển service production sang Group khác.
- Thay permission của plugin.
- Cấp quyền truy cập tài nguyên nhạy cảm.
- Phê duyệt release production.

Định nghĩa separation of duties theo risk policy. Không mặc định mọi owner đều có quyền admin trên mọi hệ thống liên quan.

## 15. Chuyển giao ownership

Ownership thay đổi khi service chuyển đội, sản phẩm tái cấu trúc, plugin được platform team tiếp quản hoặc tài liệu chuyển sang một đơn vị khác.

Quy trình handover:

1. Xác định tài sản và toàn bộ dependency liên quan.
2. Xác nhận Group nhận ownership tồn tại và có thành viên active.
3. Đội cũ và đội mới thống nhất phạm vi trách nhiệm.
4. Bàn giao repository, pipeline, alert, dashboard, runbook, secrets references và access.
5. Kiểm tra đội mới có quyền vận hành và xử lý incident.
6. Cập nhật spec.owner và custom ownership metadata trong source of truth.
7. Review/merge theo policy và chờ Catalog ingest.
8. Xác minh relation ownedBy/ownerOf mới.
9. Cập nhật TechDocs, support channel và on-call routing.
10. Thu hồi quyền của đội cũ khi không còn cần thiết.
11. Ghi audit record và ngày hiệu lực.

Không chỉ đổi spec.owner mà bỏ quên alert routing, repository permission hoặc tài liệu vận hành. Ownership metadata và quyền thực tế cần được đồng bộ.

## 16. Offboarding, giải thể Group và owner không còn hoạt động

Các tình huống thường gặp:

- Group bị xóa hoặc đổi tên.
- Team không còn thành viên active.
- Owner user đã offboard.
- Team giải thể sau tái cấu trúc.
- Plugin/package không còn maintainer.
- Template vẫn được dùng nhưng đội tạo template đã chuyển trách nhiệm.

Quy trình xử lý:

1. Phát hiện owner reference không còn resolve hoặc Group không còn thành viên.
2. Tạo danh sách tài sản chịu ảnh hưởng.
3. Xác định accountable Group thay thế.
4. Đánh giá incident/on-call và security impact trong thời gian chuyển tiếp.
5. Chuyển quyền repository, pipeline, cloud resource và docs.
6. Cập nhật owner trong source of truth.
7. Refresh Catalog và xác minh relation.
8. Thu hồi identity/credential không còn cần.
9. Ghi exception nếu chưa tìm được owner mới và đặt expiry rõ ràng.

Không gán hàng loạt tài sản về một Group mặc định chỉ để xóa cảnh báo orphan. Nếu chưa có owner, đánh dấu trạng thái cần remediation và escalate tới platform governance.

## 17. Orphaned entity và ownership health

Một entity được coi là orphan hoặc cần review khi:

- Không có owner trong schema.
- Owner reference không resolve.
- Owner Group không còn active.
- Group không có thành viên phù hợp.
- Support channel hoặc on-call không tồn tại.
- Review date quá hạn.
- Repository không còn hoạt động nhưng lifecycle vẫn production.
- TechDocs source không tồn tại hoặc build liên tục thất bại.

### 17.1. Ownership health score

Có thể xây dashboard với các chỉ số:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Owner coverage | Tỷ lệ entity bắt buộc có owner |
| Owner resolution | Tỷ lệ owner reference resolve được |
| Active group coverage | Tỷ lệ owner Group có thành viên active |
| Contact coverage | Tỷ lệ production entity có support/on-call |
| Review freshness | Tỷ lệ ownership được review đúng hạn |
| Handover completeness | Tỷ lệ chuyển giao có đủ evidence |
| TechDocs freshness | Tỷ lệ tài liệu build được và chưa quá hạn review |

Không nên chỉ dùng một điểm tổng. Dashboard cần hiển thị tài sản cụ thể, mức độ rủi ro, owner hiện tại và hành động cần thực hiện.

### 17.2. SLA remediation

Ví dụ policy:

- Production entity không có owner: xử lý ưu tiên cao trong một ngày làm việc.
- Owner Group không resolve: triage trong hai ngày làm việc.
- TechDocs runbook production quá hạn: owner xác nhận lịch cập nhật.
- Plugin không có maintainer: không nhận thêm integration mới cho tới khi có owner.

Các con số phải được tổ chức phê duyệt theo khả năng vận hành; đây là gợi ý để xây policy, không phải mặc định Backstage.

## 18. Governance cho plugin và integration

Plugin có thể truy cập Catalog, SCM, CI/CD, cloud, secrets hoặc deployment API. Ownership cần gắn với quyền và rủi ro:

- Owner chịu trách nhiệm package, dependency và release.
- Security reviewer đánh giá quyền, input, output và data exposure.
- Platform team chịu trách nhiệm compatibility với Backstage runtime.
- Integration owner chịu trách nhiệm credential, quota và external API contract.
- On-call route xác định người xử lý plugin/backend failures.

Trước khi cài hoặc nâng cấp plugin:

1. Xác định source repository và maintainer.
2. Xác minh package provenance và release cadence.
3. Kiểm tra permission scopes và secret handling.
4. Kiểm tra frontend/backend compatibility.
5. Xác định owner và escalation contact.
6. Ghi plugin Component hoặc metadata registry theo convention.
7. Thêm tài liệu vận hành và rollback.

Không dùng một owner chung cho toàn bộ plugin ecosystem nếu trách nhiệm từng plugin khác nhau. Nhưng phải có một Platform Portal owner điều phối compatibility tổng thể.

## 19. Governance cho TechDocs

Tài liệu phải có owner chịu trách nhiệm nội dung, không chỉ owner chịu trách nhiệm build pipeline.

| Loại tài liệu | Owner chính | Review trigger |
| --- | --- | --- |
| Service overview | Component owner | Kiến trúc hoặc capability đổi |
| API reference | API provider/owner | Contract/version thay đổi |
| Runbook | Service on-call owner | Alert, recovery hoặc dependency đổi |
| Plugin integration guide | Plugin owner | Package/API/config đổi |
| Template guide | Template owner | Input/action/output thay đổi |
| Security procedure | Security owner phối hợp asset owner | Policy/threat model đổi |

CI có thể kiểm tra:

- mkdocs.yml tồn tại và cấu hình hợp lệ.
- TechDocs source annotation trỏ đúng vị trí.
- Build không lỗi.
- Link nội bộ và ảnh tồn tại.
- Không chứa secret hoặc credential.
- Có owner/review metadata theo convention.
- Runbook quan trọng có review date.

TechDocs build thành công không chứng minh nội dung đúng. Owner vẫn phải xác nhận accuracy và freshness.

## 20. Audit và bằng chứng ownership

Mỗi thay đổi owner cần có:

- Entity reference.
- Owner cũ và owner mới.
- Change/PR ID.
- Người đề xuất và reviewer/approver.
- Lý do chuyển giao.
- Thời điểm có hiệu lực.
- Catalog refresh result.
- Quyền repository/integration đã bàn giao.
- On-call/support channel mới.

Không chỉ dựa vào Catalog hiện tại để điều tra lịch sử. Giữ Git history, PR review, audit event và change record theo retention policy.

Ví dụ change record:

~~~yaml
changeId: GOV-2026-0042
entityRef: component:default/payments-api
previousOwner: group:default/commerce-platform
newOwner: group:default/payments-team
requestedBy: user:default/alex
approvedBy: user:default/platform-lead
reason: Service ownership transferred after team reorganization
effectiveAt: '2026-12-01T09:00:00Z'
verification:
  catalogRelationUpdated: true
  repositoryAccessTransferred: true
  onCallRoutingUpdated: true
  techDocsReviewed: true
~~~

Đây là cấu trúc minh họa cho change record, không phải Catalog entity schema. Lưu record trong hệ thống change management/Git phù hợp với quy trình của tổ chức.

## 21. Ví dụ truy vấn và kiểm tra ownership

Có thể dùng Catalog UI hoặc Catalog API/Client để tìm entity và relation.

Ví dụ trong code dùng Catalog API client:

~~~typescript
const entities = await catalogApi.getEntities({
  filter: {
    kind: 'Component',
  },
});

const missingOwner = entities.items.filter(entity => {
  const spec = entity.spec as Record<string, unknown> | undefined;
  return !spec?.owner;
});
~~~

Đoạn code chỉ minh họa kiểm tra Component. Trong production, cần xét schema của từng kind, chuẩn hóa owner reference, xử lý pagination và phân biệt entity không bắt buộc owner với entity thiếu metadata. Không quét toàn bộ Catalog bằng một request nếu dữ liệu lớn.

Để kiểm tra Group cụ thể, tìm entity theo reference và xác nhận:

- Group tồn tại.
- Entity status/processing không có lỗi.
- Thành viên được đồng bộ.
- Các entity sở hữu có relation phù hợp.
- Support channel và on-call còn hoạt động.

## 22. Bài thực hành: xây dựng ownership policy cho developer portal

### Bối cảnh

Portal có:

- 12 Components production.
- 4 APIs.
- 3 Systems.
- 2 Software Templates.
- 5 Backstage plugins/integrations.
- TechDocs cho từng Component.

Một số entity đang thiếu owner; plugin deployment có owner cá nhân đã nghỉ nhóm; template tạo service mới đang gán mọi Component cho platform team; một số runbook đã quá hạn review.

### Phần A — Kiểm kê và phân loại

1. Export danh sách entity từ Catalog.
2. Nhóm theo Component/API/System/Template và plugin Component.
3. Ghi owner reference, lifecycle, support channel và review date.
4. Xác định orphan, unresolved owner và Group không active.
5. Lập danh sách TechDocs chưa có source hoặc owner rõ ràng.

**Deliverable:** ownership inventory và risk list.

### Phần B — Chuẩn hóa owner

1. Chọn accountable Group cho từng tài sản.
2. Kiểm tra Group entity và membership.
3. Xác định business owner, maintainer, approver và on-call contact.
4. Đề xuất custom annotation cho thông tin bổ sung.
5. Không dùng annotation thay thế spec.owner khi schema hỗ trợ.

**Deliverable:** ownership matrix và metadata dictionary.

### Phần C — Cập nhật template/plugin/docs

1. Sửa template để yêu cầu owner của generated Component.
2. Xác minh backend kiểm tra owner reference.
3. Đại diện plugin bằng Component hoặc convention đã duyệt.
4. Gắn TechDocs với entity qua source annotation.
5. Xác minh tài liệu có owner, support contact và review date.

**Deliverable:** catalog descriptors và template change proposal.

### Phần D — Kiểm tra và enforcement

1. Viết CI check phát hiện owner thiếu hoặc không resolve.
2. Test permission policy với user thuộc và không thuộc owner Group.
3. Xác minh owner không tự động có quyền production.
4. Kiểm tra template không cho phép requester tự gán Group tùy ý.
5. Tạo dashboard owner coverage và review freshness.

**Deliverable:** validation report, policy test results và dashboard specification.

### Phần E — Chuyển giao và audit

1. Chuyển plugin owner từ cá nhân đã offboard sang Group mới.
2. Bàn giao repository, credential references, on-call và docs.
3. Cập nhật Catalog source và chờ ingestion.
4. Xác minh relation mới và thu hồi quyền cũ.
5. Ghi change record có approver và evidence.

**Deliverable:** handover record và audit trail.

## 23. Mẫu ownership inventory

| Entity reference | Kind | Owner | Owner active? | Support/on-call | Docs | Review date | Action |
| --- | --- | --- | --- | --- | --- | --- | --- |
| component:default/payments-api | Component | group:default/payments-team | Yes | payments-primary | TechDocs | 2026-12-01 | Keep |
| template:default/create-service | Template | group:default/platform-engineering | Yes | platform-help | Guide | 2026-11-15 | Review |
| component:default/deployment-plugin | Component | user:default/former-maintainer | No | Missing | TechDocs | 2026-06-01 | Transfer |

Các hàng là dữ liệu ví dụ. Inventory thực tế phải lấy từ Catalog và nguồn identity hiện hành.

## 24. Tiêu chí đánh giá

| Tiêu chí | Điểm | Bằng chứng |
| --- | ---: | --- |
| Mô hình User/Group và entity reference chính xác | 10 | Group/User descriptors |
| Ownership cho Component/API/Resource/System/Domain | 15 | Catalog metadata và relation |
| Ownership cho Software Template và generated Component | 15 | Template descriptor và policy |
| Biểu diễn ownership của plugin đúng mô hình | 10 | Plugin Component/metadata convention |
| TechDocs gắn entity và có owner duy trì | 10 | Source annotation, docs review |
| CI validation và permission enforcement | 15 | Test results và validation report |
| Handover/offboarding/orphan remediation | 15 | Handover record và audit |
| Inventory/dashboard/checklist | 10 | Báo cáo ownership health |
| **Tổng** | **100** | |

**Điều kiện không đạt:** dùng owner cá nhân làm owner duy nhất cho toàn bộ production assets mà không có kế hoạch dự phòng; nhầm owner metadata với authorization; giả định Plugin là kind core có sẵn; hoặc cho rằng TechDocs annotation tự bảo vệ tài liệu nhạy cảm.

## 25. Checklist quản trị ownership

### Catalog entity

- [ ] Entity có owner theo schema của kind.
- [ ] Owner reference resolve tới User/Group hợp lệ.
- [ ] Production asset có accountable Group.
- [ ] Group membership được đồng bộ từ nguồn identity.
- [ ] Support channel/on-call được cập nhật.
- [ ] System/Domain relation phản ánh cấu trúc trách nhiệm.

### Software Template

- [ ] Template có owner là Group chịu trách nhiệm duy trì.
- [ ] Template owner khác generated component owner được phân biệt.
- [ ] Owner input được kiểm tra ở backend.
- [ ] Action/permission/security policy có reviewer phù hợp.
- [ ] Có tài liệu, test và quy trình deprecation.

### Plugin

- [ ] Plugin được biểu diễn theo convention đã duyệt.
- [ ] Có accountable owner và maintainer.
- [ ] Package/repository/version được truy vết.
- [ ] Permission, credential và integration được review.
- [ ] Có compatibility, support và rollback guide.

### TechDocs

- [ ] Docs gắn với Catalog entity phù hợp.
- [ ] Source annotation trỏ đúng repository/path.
- [ ] Entity owner chịu trách nhiệm nội dung.
- [ ] Runbook và security docs có review date.
- [ ] Không chứa secret hoặc dữ liệu nhạy cảm.
- [ ] Access control được thực thi ở hệ thống phù hợp.

### Governance lifecycle

- [ ] Có quy trình onboarding, handover và offboarding.
- [ ] Orphan/unresolved owner được phát hiện.
- [ ] Exception có owner tạm thời và expiry.
- [ ] Ownership changes có review và audit.
- [ ] Dashboard theo dõi coverage và freshness.
- [ ] Có SLA và escalation cho tài sản production.

**Ghi nhớ:** Mỗi tài sản cần một đội chịu trách nhiệm rõ ràng và có thể liên hệ được. Dùng Group làm accountable owner, Catalog field/relation để biểu diễn ownership, custom annotation cho thông tin bổ sung, và CI/permission policy để thực thi quy định. Template, plugin và TechDocs cần owner phù hợp với vòng đời riêng; mọi lần chuyển giao phải cập nhật metadata, quyền vận hành, tài liệu và audit evidence.
