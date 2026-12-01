# Thiết kế kiểm thử theo chức năng portal và ranh giới tích hợp

## 1. Mục tiêu kiểm thử DEVOPS_BACKSTAGE

DEVOPS_BACKSTAGE xây dựng cổng thông tin lập trình viên kết hợp Software Catalog, metadata sở hữu, Software Templates, TechDocs, plugin và các công cụ DevOps. Vì portal tổng hợp dữ liệu từ nhiều hệ thống, chất lượng không thể được xác nhận chỉ bằng việc một trang React render thành công. Cần kiểm tra cả luồng nghiệp vụ mà developer thực hiện, dữ liệu đi qua các ranh giới tích hợp và quyền mà mỗi vai trò được phép sử dụng.

Bài học này tập trung vào cách thiết kế kiểm thử theo chức năng portal và ranh giới tích hợp. Mục tiêu là biến yêu cầu sản phẩm thành kịch bản có thể thực thi, xác định đúng tầng kiểm thử, tạo dữ liệu đại diện, kiểm tra hành vi thành công và thất bại, rồi đưa các kiểm tra quan trọng vào CI.

Một kế hoạch kiểm thử tốt phải trả lời được:

1. Developer có tìm được đúng service, API, owner và tài liệu không?
2. Catalog có ingest, chuẩn hóa và cập nhật entity đúng không?
3. Template có tạo được repository và đăng ký entity với metadata chính xác không?
4. TechDocs có build, publish, điều hướng và hiển thị đúng phiên bản tài liệu không?
5. Authentication và authorization có bảo vệ đúng chức năng và dữ liệu không?
6. Plugin có trao đổi đúng hợp đồng với backend và hệ thống DevOps không?
7. Portal có xử lý được timeout, rate limit, dữ liệu thiếu và sự cố của hệ thống ngoài không?
8. Hành vi vẫn đúng khi dữ liệu tăng, nhiều người dùng thao tác đồng thời hoặc backend chạy nhiều instance không?

Phạm vi gồm kiểm thử unit, component, API contract, integration, end-to-end, security, reliability, performance và accessibility. Các ví dụ dùng tình huống **payment-service** làm service mẫu trong DEVOPS_BACKSTAGE.

## 2. Chuyển yêu cầu portal thành tiêu chí kiểm thử

Không bắt đầu bằng danh sách test case rời rạc. Hãy bắt đầu từ chức năng, vai trò sử dụng, dữ liệu đầu vào, kết quả quan sát được và ranh giới hệ thống có liên quan.

### 2.1. Mẫu yêu cầu có thể kiểm thử

Một yêu cầu nên có các phần:

| Thành phần | Câu hỏi |
| --- | --- |
| Actor | Ai thực hiện: developer, service owner, platform engineer hay admin? |
| Preconditions | Entity, identity, permission, template hoặc integration nào phải tồn tại? |
| Action | Người dùng hoặc hệ thống thực hiện thao tác gì? |
| Expected result | Kết quả nào hiển thị hoặc được lưu? |
| Negative result | Điều gì xảy ra khi thiếu quyền, thiếu dữ liệu hoặc provider lỗi? |
| Boundary | Chức năng gọi Catalog, Scaffolder, TechDocs hay hệ thống ngoài nào? |
| Evidence | Có thể xác nhận kết quả bằng UI, API, database, log hoặc audit event nào? |

Ví dụ yêu cầu:

> Service owner có thể mở Component payment-service, xem owner team-payments, đọc TechDocs và kiểm tra trạng thái deployment nếu có quyền xem.

Tiêu chí kiểm thử:

- Entity có kind Component, namespace và owner đúng.
- Entity page hiển thị đúng owner relation.
- Link TechDocs mở tài liệu của đúng entity.
- Deployment plugin truy vấn đúng external resource ID.
- User được phép xem dữ liệu sẽ thấy trạng thái.
- User không có quyền không nhận được dữ liệu qua API dù họ thử gọi endpoint trực tiếp.
- Nếu provider deployment timeout, UI hiển thị trạng thái lỗi có thể hiểu được và không hiển thị dữ liệu cũ như thể vừa được cập nhật.

### 2.2. Ma trận chức năng chính

| Chức năng portal | Hành vi cần xác minh | Ranh giới tích hợp |
| --- | --- | --- |
| Software Catalog | Tìm, lọc, mở entity, xem relation | Catalog API, entity providers, processors |
| Ownership | Hiển thị owner, team và thành viên | Catalog relations, identity provider |
| Software Templates | Validate input, chạy task, publish repository, đăng ký entity | Scaffolder, action, Git provider, Catalog |
| TechDocs | Build, publish, mở tài liệu, chuyển trang | TechDocs builder, publisher, storage, Catalog |
| Authentication | Đăng nhập, logout, identity mapping | OIDC/OAuth provider, sign-in resolver |
| Authorization | Ẩn/cho phép hành động theo policy | Permission framework, backend plugin |
| DevOps integrations | Hiển thị pipeline, quality, deployment, cluster | Git, CI, SonarQube, Kubernetes, Argo CD |
| Plugin navigation | Mở page/tab/card đúng route | Frontend extension, route ref, backend API |
| Portal operations | Đồng bộ, refresh, scheduled tasks | Scheduler, database, cache, logging |

### 2.3. Điều kiện chấp nhận cần đo được

Tránh tiêu chí mơ hồ như “Catalog hoạt động tốt”. Thay bằng điều kiện cụ thể:

- Khi tìm payment-service, kết quả có entity ref component:default/payment-service.
- Kết quả chỉ chứa entity phù hợp với filter kind/owner đã chọn.
- Mỗi Component production có owner hợp lệ theo quy ước dữ liệu.
- Template tạo repository có tên và visibility theo input được duyệt.
- Catalog entity được đăng ký sau khi publish thành công.
- TechDocs link trả đúng tài liệu của entity, không trỏ sang service khác.
- API trả 403 khi user không có permission tương ứng.
- Khi Git provider trả 429, plugin không gửi vòng lặp request liên tục.
- Khi backend không thể truy cập provider, portal hiển thị lỗi và giữ nguyên trạng thái dữ liệu có timestamp rõ ràng.

## 3. Chiến lược kiểm thử theo tầng

Mỗi tầng xác minh một loại rủi ro. Dùng tầng thấp cho logic nhanh và tầng cao cho luồng tích hợp có giá trị lớn.

| Tầng | Phạm vi | Công cụ thường dùng | Tần suất |
| --- | --- | --- | --- |
| Unit | Mapper, validator, policy helper, business logic | Jest hoặc test runner của workspace | Mỗi thay đổi |
| Component | UI, tương tác, trạng thái loading/error | React Testing Library, Backstage test utilities | Mỗi thay đổi |
| API contract | Request/response, schema và error mapping | Jest, MSW, schema validator | Mỗi thay đổi hoặc mỗi contract change |
| Integration | Catalog, Scaffolder, TechDocs, database và provider adapter | Backend test utilities, test database, MSW | Mỗi PR |
| End-to-end | Luồng developer xuyên portal | Playwright hoặc công cụ browser tương đương | PR chính, nightly hoặc trước release |
| Non-functional | Security, performance, reliability, accessibility | DAST/SAST, load test, axe và quan sát runtime | Theo lịch và trước release |

### 3.1. Test pyramid

~~~mermaid
flowchart TD
    E2E["End-to-end: luồng developer xuyên portal"]
    INT["Integration: Catalog, Scaffolder, TechDocs, providers"]
    CONTRACT["Contract: API, entity schema, provider response"]
    COMPONENT["Component: UI, permission state, interaction"]
    UNIT["Unit: validation, mapping, business rules"]
    E2E --> INT
    INT --> CONTRACT
    CONTRACT --> COMPONENT
    COMPONENT --> UNIT
~~~

Unit test nên chiếm số lượng lớn vì nhanh và dễ xác định nguyên nhân lỗi. E2E test ít hơn nhưng phải đại diện cho các hành trình quan trọng như tạo service mới hoặc xem deployment của một Component. Không dùng E2E để lặp lại mọi trường hợp biên đã được kiểm tra ở unit/API test.

### 3.2. Chọn tầng phù hợp

- Quy tắc chuyển entity annotation thành external resource ID: unit test.
- Card hiển thị loading và lỗi: component test.
- Frontend gửi request đúng endpoint và xử lý 429: API interaction test với MSW.
- Catalog processor đọc descriptor và tạo relation: integration test.
- Template tạo repository rồi đăng ký Catalog entity: integration hoặc E2E test.
- Developer đăng nhập, tìm service, mở TechDocs và xem pipeline: E2E test.
- API không tiết lộ dữ liệu khi user bị deny: backend authorization integration test.

## 4. Thiết kế môi trường kiểm thử

Backstage là ứng dụng tích hợp nhiều service, vì vậy môi trường test phải kiểm soát được các dependency và dữ liệu.

### 4.1. Các môi trường

| Môi trường | Mục đích | Dữ liệu và dependency |
| --- | --- | --- |
| Unit/component | Kiểm tra logic và UI nhanh | Fixture/fake/mock, không kết nối provider thật |
| Integration local | Kiểm tra plugin và database | Database test, MSW hoặc container provider giả |
| CI | Xác minh mỗi thay đổi | Dependency được pin version, dữ liệu seed xác định |
| Staging | Xác minh cấu hình gần production | Sandbox Git/CI/Argo CD/Kubernetes, credential riêng |
| Production smoke | Xác minh sau triển khai | Read-only synthetic check, không tạo/xóa tài nguyên thật |

Không dùng production token hoặc repository thật cho test tạo/xóa resource. Với provider không có sandbox, dùng mock server hoặc test double ở ranh giới adapter.

### 4.2. Kiểm soát cấu hình

- Tách app-config.test.yaml, cấu hình local và staging theo mục đích.
- Inject secret từ CI secret store hoặc secret manager.
- Không commit token, private key, password hoặc kubeconfig.
- Cố định phiên bản plugin và provider SDK trong test pipeline.
- Dùng endpoint mock rõ ràng; chặn outbound network không mong muốn trong unit/component test.
- Ghi lại phiên bản schema và fixture để khi test fail có thể tái hiện.

### 4.3. Tránh test phụ thuộc môi trường

Test không nên phụ thuộc thời gian thực, DNS công cộng, dữ liệu trên GitHub production hoặc thứ tự thực thi suite. Dùng fixed clock, fake ID, fixture versioned và mock response. Với test cần database, tạo schema riêng và dọn dữ liệu sau mỗi test hoặc dùng transaction rollback.

## 5. Mô hình dữ liệu và fixture dùng chung

Fixture nên phản ánh các entity và quan hệ phổ biến của một developer portal.

### 5.1. Component fixture

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-service
  namespace: default
  description: Handles payment authorization and settlement
  tags:
    - java
    - spring-boot
  annotations:
    github.com/project-slug: acme/payment-service
    backstage.io/techdocs-ref: dir:.
    jenkins.io/job-full-name: production:payments/main
    sonarqube.org/project-key: payment-service
    backstage.io/kubernetes-id: payment-service
spec:
  type: service
  lifecycle: production
  owner: group:default/team-payments
  system: system:default/commerce
  providesApis:
    - payment-api
~~~

Fixture này minh họa entity có các metadata phục vụ nhiều plugin. Khi dùng trong test, chỉ giữ annotation mà chức năng đang kiểm tra thực sự cần; tránh một fixture khổng lồ khiến test khó hiểu.

### 5.2. Group và User fixture

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: team-payments
  namespace: default
spec:
  type: team
  children: []
~~~

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: developer
  namespace: default
spec:
  profile:
    displayName: Platform Developer
    email: developer@example.test
  memberOf:
    - team-payments
~~~

Các entity fixture phải có relation nhất quán. Nếu Component trỏ tới group:default/team-payments, Group phải tồn tại hoặc test phải chủ động xác minh cách Catalog xử lý relation tới entity chưa được ingest.

### 5.3. Quy tắc đặt fixture

- Entity ref phải rõ namespace, kind và name.
- Annotation phải phản ánh đúng external resource ID giả lập.
- Fixture nên có dữ liệu hợp lệ và dữ liệu lỗi riêng.
- Không dùng cùng một entity name cho nhiều test chạy song song trong shared database.
- Đặt ngày/giờ cố định khi test lifecycle hoặc expiry.
- Tạo fixture cho entity thiếu owner, owner không tồn tại, annotation sai và duplicate location.

## 6. Kiểm thử Software Catalog

Catalog là nguồn metadata trung tâm của portal. Cần kiểm tra cả quá trình ingest và trải nghiệm developer dùng dữ liệu đã được chuẩn hóa.

### 6.1. Ingestion và parsing

Các tình huống:

| Đầu vào | Kết quả mong đợi |
| --- | --- |
| Descriptor hợp lệ | Entity được ingest |
| Thiếu apiVersion hoặc kind | Bị từ chối hoặc ghi nhận validation error |
| Thiếu metadata.name | Không tạo entity hợp lệ |
| Owner không theo entity ref hợp lệ | Validation/processor xử lý theo policy |
| Annotation không hợp lệ | Entity hoặc processor báo lỗi theo schema |
| Location không truy cập được | Ingestion báo lỗi, không giả vờ đã cập nhật |
| Entity được cập nhật | Metadata mới được phản ánh sau refresh |
| Entity bị xóa khỏi source | Lifecycle/cleanup tuân theo chính sách Catalog |

Kiểm tra parser, entity provider, processor và Catalog backend riêng. Nếu tất cả được test trong một E2E test, rất khó xác định lỗi nằm ở YAML descriptor, source location hay processor.

### 6.2. Entity identity và uniqueness

Catalog entity được nhận diện bằng entity ref chuẩn hóa. Test:

- Cùng entity ref được cập nhật thay vì tạo bản ghi thứ hai.
- Hai entity khác namespace có thể cùng tên mà không bị nhập nhằng.
- Kind khác nhau không bị coi là cùng entity.
- Cách viết hoa/thường được chuẩn hóa theo quy tắc entity ref.
- Entity alias hoặc relation không làm mất định danh gốc.

Ví dụ unit test cho helper xây entity ref:

~~~ts
describe('entity reference mapping', () => {
  it('builds a canonical component reference', () => {
    expect(
      toEntityRef({
        kind: 'Component',
        namespace: 'Default',
        name: 'Payment-Service',
      }),
    ).toBe('component:default/payment-service');
  });
});
~~~

toEntityRef là helper minh họa thuộc code của plugin; khi triển khai thực tế có thể dùng entity reference utilities được export từ Backstage catalog model package.

### 6.3. Relations và ownership

Kiểm tra relation như:

- Component ownedBy Group.
- Group hasMember User.
- Component partOf System.
- Component providesApi API.
- Component dependsOn Resource hoặc Component khác.

Test cả chiều relation và entity ref đích. Owner hiển thị trong UI phải trỏ tới entity tồn tại và có thể mở được, trừ trường hợp nghiệp vụ chủ động cho phép owner chưa được đồng bộ.

### 6.4. Search, filter và pagination

Kịch bản kiểm thử:

- Search theo entity name, title, description và tag.
- Filter theo kind, type, lifecycle, owner và namespace.
- Kết hợp nhiều filter.
- Không có kết quả.
- Kết quả nhiều trang và điều hướng trang.
- Entity bị loại khỏi kết quả khi không còn thỏa filter.
- Search không làm lộ entity mà người dùng không được phép truy cập nếu ứng dụng có áp dụng quyền ở tầng này.

Kiểm tra API pagination và UI pagination với tập dữ liệu đủ lớn. Đừng chỉ xác minh trang đầu; lỗi thường xuất hiện khi page token, sort order hoặc filter được giữ lại không nhất quán.

### 6.5. Refresh và lifecycle

Catalog entity có thể thay đổi khi source được cập nhật. Test:

- Refresh entity location thành công.
- Refresh khi source timeout hoặc trả 404.
- Metadata mới thay metadata cũ theo đúng policy.
- Entity không còn được source quản lý được xử lý theo lifecycle rule.
- Không xóa nhầm entity do một lần provider lỗi tạm thời.
- Task refresh chạy lặp lại không tạo duplicate.

## 7. Kiểm thử Ownership và Organization

Ownership giúp developer biết ai chịu trách nhiệm cho service. Sai owner gây lỗi routing sự cố, approval và quyền thao tác.

### 7.1. Mapping identity sang Catalog User

Identity provider trả subject/user ID, email hoặc claims. Backstage sign-in resolver ánh xạ danh tính đó sang entity User. Test:

- User hợp lệ được map sang đúng entity ref.
- Email không duy nhất không được dùng làm định danh thiếu kiểm soát.
- User không có Catalog entity được xử lý theo policy.
- Identity provider trả claim thiếu hoặc sai định dạng.
- User đã bị disable hoặc không còn thuộc organization.
- Group membership được cập nhật và relation thay đổi tương ứng.

### 7.2. Owner resolution

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Component có owner Group hợp lệ | Owner link mở đúng Group |
| Component có owner User hợp lệ | Owner link mở đúng User |
| Owner không tồn tại | Có cảnh báo/validation rõ ràng |
| Owner bị xóa | Relation được xử lý theo policy, không hiển thị stale link |
| User rời Group | Membership được cập nhật sau sync |
| Group đổi tên | Entity ref và relation được cập nhật theo migration policy |

### 7.3. Kiểm thử quyền dựa trên ownership

Ownership metadata không tự động là authorization policy. Nếu portal quy định chỉ owner được deploy hoặc chỉnh sửa resource, cần test permission policy ở backend:

- Owner có quyền đúng scope.
- Non-owner bị deny.
- Platform admin được phép theo policy.
- Owner của service A không được thao tác service B.
- Group membership mới có hiệu lực sau lần đồng bộ identity theo thiết kế.

Không chỉ test việc ẩn nút ở frontend. Gọi trực tiếp API/action bằng user không có quyền và xác nhận backend từ chối.

## 8. Kiểm thử Software Templates và Scaffolder

Software Templates là luồng tự phục vụ có nhiều side effect: validate input, chạy actions, tạo repository, ghi file, publish source và đăng ký entity vào Catalog. Cần kiểm thử từng bước và kiểm thử toàn bộ workflow.

### 8.1. Kiểm tra form và parameter schema

Test:

- Required field không được bỏ trống.
- Pattern/enum/minimum/maximum được áp dụng.
- Default value được điền đúng.
- Conditional field xuất hiện theo lựa chọn.
- Secret field không bị render lại trong output/log.
- Input sai được báo ở đúng field.
- User không được gửi giá trị ngoài allowlist nếu backend phải giới hạn.

### 8.2. Kiểm thử action

Mỗi Scaffolder action nên có test riêng cho:

- Input schema và output schema.
- Happy path.
- Missing/invalid input.
- Provider trả lỗi.
- Permission/credential không đủ.
- Network timeout hoặc rate limit.
- Retry có gây tạo duplicate resource hay không.
- Secret có bị log hoặc đưa vào action output không.

Ví dụ kiểm tra action function theo hướng dependency injection:

~~~ts
describe('publish repository action', () => {
  it('publishes the repository requested by the template', async () => {
    const provider = {
      createRepository: jest.fn().mockResolvedValue({
        remoteUrl: 'https://git.example/acme/payment-service',
      }),
    };

    const result = await publishRepository({
      provider,
      owner: 'acme',
      name: 'payment-service',
      visibility: 'private',
    });

    expect(provider.createRepository).toHaveBeenCalledWith({
      owner: 'acme',
      name: 'payment-service',
      visibility: 'private',
    });
    expect(result.remoteUrl).toContain('/payment-service');
  });
});
~~~

publishRepository là business action minh họa. Trong plugin thật, mock provider hoặc API client mà action sử dụng; tránh gọi Git provider production trong unit test.

### 8.3. Kiểm thử workflow template

Một workflow template nên được xác minh theo thứ tự:

1. Parameter form nhận đúng input.
2. Fetch/render skeleton tạo đúng file.
3. Action kiểm tra và tạo repository.
4. Publish action trả remote URL đúng.
5. Catalog registration ghi entity descriptor với owner và annotation đúng.
6. Kết quả task hiển thị link repository và entity.
7. Khi bước giữa thất bại, lỗi được hiển thị và trạng thái task phản ánh failure.

Không chỉ kiểm tra task có status completed. Hãy kiểm tra repository và entity cuối cùng tồn tại với nội dung, owner, lifecycle và annotation chính xác.

### 8.4. Side effect và rollback

Nếu publish repository thành công nhưng Catalog registration thất bại, hệ thống có thể để lại repository chưa được đăng ký. Test cần xác minh:

- Task failure có chỉ ra bước thất bại.
- Có hướng dẫn retry hoặc cleanup.
- Retry không tạo repository trùng.
- Cleanup không xóa repository đã được người dùng bắt đầu sử dụng.
- Partial completion được ghi nhận rõ.

Scaffolder không mặc định biến nhiều external action thành một transaction ACID. Thiết kế workflow phải chấp nhận partial failure và có cách reconcile.

### 8.5. Quyền sử dụng template

Test template có thể được xem bởi nhóm nào, ai được chạy, ai được tạo repository public/private và ai được phép dùng action nhạy cảm. Kiểm tra authorization cả ở template visibility lẫn backend action/provider.

## 9. Kiểm thử TechDocs

TechDocs đưa tài liệu kỹ thuật vào entity context. Kiểm thử phải bao phủ source discovery, build, publish, storage và trải nghiệm đọc.

### 9.1. Source metadata và discovery

Test:

- Component có backstage.io/techdocs-ref hợp lệ.
- Descriptor trỏ đúng repository/path.
- Entity không có TechDocs source được xử lý bằng empty state.
- Source không tồn tại hoặc không truy cập được.
- Catalog annotation được cập nhật thì TechDocs source mới được sử dụng.
- Hai entity khác nhau không bị trỏ nhầm tài liệu do cache key sai.

### 9.2. Build và publish

Các trường hợp:

- MkDocs config hợp lệ.
- File mkdocs.yml thiếu hoặc sai.
- Navigation trỏ tới file không tồn tại.
- Markdown link/image hợp lệ và không hợp lệ.
- Plugin/documentation dependency không được cài.
- Build thành công nhưng publisher/storage thất bại.
- Tài liệu lớn vượt giới hạn được cấu hình.

Build test nên dùng repository fixture nhỏ và deterministic. Không phụ thuộc vào Internet hoặc package registry công cộng trong mỗi unit test.

### 9.3. Rendering và navigation

Kiểm tra:

- Entity page có tab TechDocs khi entity có docs.
- Navigation hiển thị đúng mục và hierarchy.
- Internal link mở đúng trang.
- Anchor heading hoạt động.
- Code block và hình ảnh hiển thị.
- Search index tìm được nội dung.
- Mobile layout và accessibility cơ bản.
- Tài liệu không tồn tại hiển thị trạng thái dễ hiểu.

### 9.4. Version và cache

Nếu hệ thống có versioned docs, test mỗi phiên bản hiển thị đúng source và link. Khi tài liệu được cập nhật, cache invalidation phải khiến phiên bản mới xuất hiện mà không làm mất tài liệu cũ đang được tham chiếu theo policy.

Không cache nội dung nhạy cảm vượt phạm vi quyền truy cập. Nếu TechDocs public trong portal nội bộ, cần xác minh authentication/authorization ở tầng storage hoặc proxy phù hợp với mô hình bảo mật.

## 10. Kiểm thử Authentication và Authorization

Authentication xác định user là ai; authorization quyết định user được làm gì. Hai khái niệm phải có test riêng.

### 10.1. Authentication test

- Đăng nhập thành công với identity provider được cấu hình.
- Callback chứa state/nonce hợp lệ.
- Token hết hạn hoặc chữ ký không hợp lệ bị từ chối.
- Logout xóa session theo thiết kế.
- Resolver ánh xạ đúng identity sang Backstage User.
- User không có entity hoặc claim cần thiết được xử lý an toàn.
- Provider tạm thời không khả dụng trả lỗi có thể quan sát, không tạo identity giả.

### 10.2. Authorization matrix

| Vai trò | Catalog read | Chạy template | Deploy | Quản trị integration |
| --- | --- | --- | --- | --- |
| Developer | Theo policy | Template được cấp | Không mặc định | Không |
| Service owner | Theo policy | Template được cấp | Service thuộc quyền | Không |
| Platform engineer | Theo policy | Có thể quản lý template | Theo policy | Theo policy |
| Portal admin | Theo policy | Theo policy | Theo policy | Có quyền quản trị |
| Guest/anonymous | Chỉ dữ liệu public được phép | Không | Không | Không |

Ma trận thực tế phải được định nghĩa theo permission policy của tổ chức. Bảng này là điểm khởi đầu để biến vai trò thành test case.

### 10.3. Kiểm tra deny path

- User được allow thực hiện action.
- User bị deny nhận lỗi phù hợp.
- User không thể gọi trực tiếp backend endpoint để bỏ qua frontend.
- Entity khác namespace/owner không bị truy cập nhầm.
- Permission API timeout hoặc lỗi không được mặc định thành allow.
- Không rò rỉ dữ liệu trong error body hoặc log.

Fail closed là nguyên tắc cho thao tác nhạy cảm: nếu hệ thống không xác định được quyền, không tự cấp quyền.

## 11. Kiểm thử ranh giới tích hợp DevOps

Mỗi plugin tích hợp cần một adapter chịu trách nhiệm chuyển đổi giữa mô hình Backstage và API của provider. Test adapter độc lập giúp không để cấu trúc response bên ngoài lan vào component.

### 11.1. Ma trận provider

| Provider | Dữ liệu portal | Tình huống cần kiểm tra |
| --- | --- | --- |
| GitHub/GitLab | Repository, pull request, source location | Private repo, 404, token hết hạn, rate limit |
| Jenkins/GitHub Actions | Pipeline và build status | Job không tồn tại, build đang chạy, provider timeout |
| Kubernetes | Deployment, Pod, Service và metrics | RBAC deny, cluster unavailable, resource không có label |
| SonarQube | Quality gate, issue và metric | Project key sai, token thiếu quyền, response thiếu field |
| Argo CD | Application và sync/health status | App không tồn tại, token invalid, app selector không match |

### 11.2. Contract test

Contract test xác minh adapter gửi request đúng và hiểu response theo hợp đồng provider:

- HTTP method, path và query parameter đúng.
- Authentication header được tạo từ credential runtime.
- Pagination được xử lý đầy đủ.
- Provider response được validate trước khi mapping.
- Error code được chuyển thành lỗi domain phù hợp.
- Field optional không làm plugin crash.
- Provider API version thay đổi được phát hiện qua contract fixture.

Lưu response mẫu đã được làm sạch secret và dữ liệu cá nhân trong fixture. Khi provider thay đổi API, cập nhật contract test và mapping cùng lúc.

### 11.3. Không để provider response đi thẳng vào UI

Ví dụ adapter chuẩn hóa deployment status:

~~~ts
type DeploymentStatus = 'healthy' | 'degraded' | 'unknown';

function mapProviderHealth(value: string | undefined): DeploymentStatus {
  switch (value?.toLowerCase()) {
    case 'healthy':
    case 'ok':
      return 'healthy';
    case 'degraded':
    case 'unhealthy':
      return 'degraded';
    default:
      return 'unknown';
  }
}

describe('mapProviderHealth', () => {
  it.each([
    ['Healthy', 'healthy'],
    ['ok', 'healthy'],
    ['Degraded', 'degraded'],
    ['unhealthy', 'degraded'],
    [undefined, 'unknown'],
    ['new-provider-state', 'unknown'],
  ])('maps %s to %s', (input, expected) => {
    expect(mapProviderHealth(input)).toBe(expected);
  });
});
~~~

Mapping rõ ràng giúp provider thêm trạng thái mới mà UI vẫn có fallback an toàn.

### 11.4. Network failure và rate limit

Test:

- DNS/connect timeout.
- TLS certificate không hợp lệ.
- HTTP 401/403.
- HTTP 404.
- HTTP 429 và Retry-After.
- HTTP 5xx.
- Response body rỗng hoặc sai JSON.
- Response quá lớn hoặc vượt pagination limit.

Retry chỉ áp dụng cho lỗi transient và phải có giới hạn. Không retry vô hạn lỗi authentication/authorization. Cache có thể giảm tải provider nhưng phải có TTL, invalidation và timestamp rõ ràng.

## 12. Kiểm thử plugin frontend và backend

Frontend plugin chịu trách nhiệm trình bày; backend plugin thường chịu trách nhiệm xác thực với provider, mapping dữ liệu và áp dụng policy. Cần test hai phía cùng hợp đồng API.

### 12.1. Frontend component

Test:

- Loading, success, empty, error và retry state.
- Entity context đúng.
- Annotation hoặc entity ref được chuyển thành query đúng.
- Link mở đúng external resource.
- Permission deny không hiển thị thao tác bị cấm.
- UI vẫn dùng được khi response có field optional bị thiếu.
- Accessible name, keyboard navigation và responsive layout.

### 12.2. Backend route

Test:

- Request hợp lệ trả schema đúng.
- Missing/invalid parameter trả status code phù hợp.
- User không có quyền bị từ chối.
- Provider lỗi được mapping thành response ổn định.
- Không trả token, stack trace hoặc credential trong response.
- Pagination, cache và timeout hoạt động theo cấu hình.

### 12.3. Kiểm thử tích hợp hai phía

Dùng MSW hoặc mock server để frontend gửi request thật theo đường API client và nhận response có kiểm soát. Backend integration test dùng provider fake để xác minh request đi qua adapter. Một E2E test staging xác minh cấu hình và routing thật sau khi các lớp thấp đã đạt.

Không mock backend route trong mọi test rồi kết luận integration hoàn chỉnh. Cần ít nhất một nhóm test chạy qua backend route và service implementation thật với dependency giả.

## 13. API contract và schema validation

API contract là cam kết giữa frontend, backend và consumer khác. Hợp đồng cần bao gồm cả response thành công lẫn lỗi.

### 13.1. Kiểm tra request/response

Với mỗi endpoint, xác định:

- HTTP method và path.
- Authentication requirement.
- Permission requirement.
- Query/path/body schema.
- Success response schema.
- Error response schema.
- Pagination và sorting.
- Timeout và rate limit.
- Backward compatibility.

Ví dụ contract:

~~~json
{
  "entityRef": "component:default/payment-service",
  "status": "healthy",
  "revision": "abc123",
  "updatedAt": "2026-11-30T10:00:00.000Z"
}
~~~

Test schema:

~~~ts
it('accepts a valid deployment status response', () => {
  const result = deploymentStatusSchema.safeParse({
    entityRef: 'component:default/payment-service',
    status: 'healthy',
    revision: 'abc123',
    updatedAt: '2026-11-30T10:00:00.000Z',
  });

  expect(result.success).toBe(true);
});
~~~

deploymentStatusSchema là schema do plugin định nghĩa. Dùng JSON Schema, Zod hoặc validator đang được dự án chuẩn hóa; không tạo thêm thư viện validation riêng nếu Backstage package hiện tại đã cung cấp schema cần dùng.

### 13.2. Tương thích ngược

Khi API được mở rộng:

- Field mới nên optional nếu consumer cũ không thể được cập nhật đồng thời.
- Không đổi meaning của field cũ mà không đổi version/contract.
- Test consumer với response thiếu field mới.
- Test producer không trả field ngoài schema nếu policy yêu cầu strict.
- Duy trì fixture cho phiên bản provider được hỗ trợ.

## 14. End-to-end test theo hành trình developer

E2E test phải phản ánh việc developer sử dụng portal từ đầu tới cuối. Không cần bao phủ mọi biến thể; chọn hành trình đại diện và các điểm rủi ro cao.

### 14.1. Hành trình tìm và hiểu một service

1. Developer đăng nhập.
2. Mở Software Catalog.
3. Tìm payment-service.
4. Lọc theo Component và production.
5. Mở entity page.
6. Xác minh owner team-payments, lifecycle và system.
7. Mở TechDocs.
8. Mở link repository và API.

Expected result: entity ref và relation đúng, link không trỏ nhầm resource, nội dung tài liệu khớp entity.

### 14.2. Hành trình tạo service mới

1. Developer mở Create.
2. Chọn template service.
3. Điền tên, owner, lifecycle, system và repository visibility.
4. Submit form.
5. Theo dõi task progress.
6. Xác minh repository được tạo.
7. Xác minh catalog-info.yaml có metadata đúng.
8. Xác minh Catalog entity được đăng ký.
9. Mở entity và đọc TechDocs.

Expected result: repository và Catalog entity cùng trỏ tới một service, owner chính xác, task result có link tới các tài nguyên.

### 14.3. Hành trình theo dõi deployment

1. Service owner mở Component.
2. Chọn tab CI/CD hoặc Deployment.
3. Portal gọi backend plugin.
4. Backend xác thực với provider.
5. Adapter mapping status.
6. UI hiển thị trạng thái và timestamp.
7. User mở link pipeline hoặc Argo CD application.

Expected result: status đúng, timestamp có ý nghĩa, external link đúng host và user không có quyền không xem được dữ liệu bị hạn chế.

### 14.4. Hành trình bị từ chối quyền

1. Developer đăng nhập bằng user không thuộc owner.
2. Mở entity service.
3. Thử thao tác deploy hoặc thay đổi resource.
4. Frontend ẩn/disable hành động theo policy.
5. Gửi request trực tiếp tới backend endpoint.

Expected result: backend vẫn trả deny, không thực hiện side effect và không rò rỉ dữ liệu trong response.

### 14.5. Sơ đồ luồng E2E

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant UI as Backstage Portal
    participant Cat as Catalog
    participant Scaf as Scaffolder
    participant Git as Git Provider
    participant Docs as TechDocs
    participant CI as CI/CD Provider

    Dev->>UI: Đăng nhập và mở Create
    UI->>Scaf: Submit template parameters
    Scaf->>Git: Tạo repository và publish files
    Git-->>Scaf: Repository URL
    Scaf->>Cat: Đăng ký catalog-info.yaml
    Cat-->>UI: Component entity được ingest
    Dev->>UI: Mở Component
    UI->>Docs: Tải TechDocs
    Docs-->>UI: Tài liệu của Component
    UI->>CI: Lấy pipeline/deployment status
    CI-->>UI: Status và link
    UI-->>Dev: Hiển thị trang service hoàn chỉnh
~~~

## 15. Kiểm thử Security

Developer portal tập trung metadata và quyền truy cập vào nhiều hệ thống. Security test cần bao phủ cả dữ liệu hiển thị, action và endpoint backend.

### 15.1. Secret handling

- Không có token trong frontend bundle.
- Không có token trong Catalog annotation hoặc entity spec.
- Không ghi secret vào Scaffolder task log.
- Secret không xuất hiện trong task output.
- Error response không echo request header hoặc credential.
- Fixture dùng secret giả và không dùng credential thật.

### 15.2. SSRF và endpoint validation

Nếu plugin nhận URL từ entity annotation hoặc user input, test:

- Chỉ host được allowlist mới được truy cập.
- Từ chối loopback, private network và cloud metadata endpoint theo policy.
- Từ chối scheme không hỗ trợ.
- Redirect không được vượt allowlist.
- URL được parse/normalize trước khi validate.
- DNS rebinding và redirect behavior được cân nhắc ở adapter/network layer.

### 15.3. Authorization bypass

- Thử gọi API trực tiếp khi UI ẩn action.
- Thay entity ref trong request để truy cập service khác.
- Thay namespace, owner hoặc resource ID.
- Gửi permission request với scope bị chỉnh sửa.
- Kiểm tra backend không tin role/owner do client tự gửi.

### 15.4. Input và output

- Kiểm tra XSS trong entity description, docs title và provider response.
- Kiểm tra path traversal trong file path hoặc docs source.
- Kiểm tra template input khi dùng làm repository name, branch hoặc path.
- Giới hạn kích thước input và response.
- Không render HTML tùy ý từ provider nếu chưa sanitize.

## 16. Kiểm thử Reliability và lỗi hệ thống ngoài

Portal cần hiển thị trạng thái có thể tin cậy ngay cả khi provider không khả dụng.

### 16.1. Fault injection matrix

| Lỗi giả lập | Hành vi mong đợi |
| --- | --- |
| Provider timeout | Request kết thúc trong timeout đã cấu hình; UI báo lỗi |
| Provider trả 429 | Backoff có giới hạn; không tạo request storm |
| Provider trả 500 | Lỗi được log và mapping ổn định |
| Database unavailable | Backend trả lỗi phù hợp; không báo success |
| Catalog refresh thất bại | Entity cũ không bị xóa nhầm do lỗi tạm thời |
| TechDocs storage lỗi | UI báo tài liệu tạm không khả dụng |
| Scheduler task timeout | Lần chạy sau an toàn nhờ idempotency/checkpoint |
| Backend restart giữa workflow | Task có thể được reconcile hoặc retry theo thiết kế |

### 16.2. Retry, cache và stale data

Test retry có giới hạn và jitter với lỗi transient. Với cache:

- Xác minh cache hit và miss.
- Xác minh TTL.
- Xác minh invalidation sau cập nhật.
- Không trả dữ liệu cũ mà không thể hiện timestamp.
- Không dùng cache key thiếu entity ref hoặc tenant scope.

Nếu provider lỗi nhưng UI hiển thị cache cũ, cần ghi rõ thời điểm cập nhật gần nhất và phân biệt trạng thái stale với trạng thái healthy vừa được xác nhận.

### 16.3. Idempotency

Các thao tác tạo repository, đăng ký entity và cập nhật inventory cần có test chạy lặp lại:

- Không tạo hai repository cùng tên.
- Không tạo hai Catalog entity cùng entity ref.
- Không ghi đè revision mới bằng revision cũ.
- Retry sau partial failure tiếp tục từ checkpoint hoặc reconcile đúng.
- Trigger scheduled task hai lần không tạo side effect ngoài ý muốn.

## 17. Kiểm thử Performance và khả năng mở rộng

Không chỉ đo tốc độ trang chủ. Hãy xác định các điểm nóng của portal:

- Catalog search với số entity lớn.
- Entity page gọi nhiều plugin cùng lúc.
- Scaffolder task chạy song song.
- TechDocs build và storage.
- Provider API có rate limit.
- Scheduled task đồng bộ toàn bộ inventory.

### 17.1. Chỉ số cần theo dõi

| Chỉ số | Ý nghĩa |
| --- | --- |
| p50/p95/p99 latency | Thời gian phản hồi theo percentile |
| Request rate | Số request mỗi giây |
| Error rate | Tỷ lệ request lỗi |
| Catalog query duration | Thời gian search/filter |
| Scaffolder queue/task duration | Thời gian chờ và chạy template |
| TechDocs build duration | Thời gian build tài liệu |
| Provider latency/rate-limit | Hiệu năng và giới hạn hệ thống ngoài |
| Memory/CPU | Tài nguyên backend/frontend |
| Cache hit ratio | Mức hiệu quả cache |

### 17.2. Kịch bản tải

- Tăng số lượng entity từ nhỏ tới quy mô dự kiến.
- Search/filter đồng thời từ nhiều user.
- Mở entity page có nhiều plugin card.
- Chạy nhiều template song song trong giới hạn.
- Tạo nhiều TechDocs build cùng lúc.
- Giả lập provider chậm và rate limit.
- Chạy scheduled task trong lúc có traffic người dùng.

Không đặt ngưỡng hiệu năng tùy ý. Lấy baseline từ môi trường staging gần production, xác định SLO theo nhu cầu portal và theo dõi xu hướng qua nhiều lần chạy.

## 18. Kiểm thử Accessibility và trải nghiệm

Portal cần sử dụng được bằng bàn phím, screen reader và nhiều kích thước màn hình.

Test:

- Mỗi page có heading hierarchy hợp lý.
- Link và button có accessible name.
- Tab có focus indicator.
- Form template có label và error message liên kết đúng field.
- Dialog có focus management và đóng được bằng bàn phím.
- Trạng thái loading/error được thông báo qua live region phù hợp.
- Màu trạng thái không phải tín hiệu duy nhất.
- Table/list có semantics phù hợp.
- Responsive layout không làm mất hành động quan trọng.

Dùng automated accessibility checks để phát hiện lỗi phổ biến, sau đó kiểm tra thủ công các luồng keyboard và screen reader trọng yếu. Automated scan không chứng minh toàn bộ trải nghiệm đã accessible.

## 19. Test data, isolation và cleanup

Test integration thường tạo entity, repository hoặc task. Nếu dữ liệu không được cô lập, suite có thể flaky và làm bẩn môi trường.

### 19.1. Quy tắc isolation

- Mỗi test tạo entity ref riêng hoặc namespace riêng.
- Dùng repository sandbox riêng theo run ID.
- Không chia sẻ task state mutable giữa test.
- Reset MSW handlers và mock call history.
- Dùng database schema/transaction riêng.
- Dọn external test resource trong afterEach/finally.
- Cleanup phải có allowlist và chỉ xóa resource do test tạo.

### 19.2. Synthetic test data

Dữ liệu giả nên đại diện các trường hợp:

- Service mới chưa có owner.
- Service production có owner/team/system đầy đủ.
- API và Resource liên kết với Component.
- Entity có annotation provider hợp lệ.
- Entity có annotation sai hoặc thiếu.
- User thuộc nhiều Group.
- Template tạo repository private.
- TechDocs source có nhiều trang và link nội bộ.

Không sao chép dữ liệu khách hàng hoặc secret production vào fixture. Nếu cần dữ liệu gần thực tế, anonymize và loại bỏ token, email thật, hostname nội bộ nhạy cảm.

### 19.3. Cleanup an toàn

Cleanup phải biết chính xác resource do test tạo. Dùng label/prefix như e2e-run-id hoặc metadata marker trong sandbox. Không dùng wildcard rộng có thể xóa repository hoặc entity của người khác.

## 20. Tổ chức CI và release gates

Pipeline nên phản hồi nhanh với lỗi đơn giản và dành test tốn thời gian cho stage phù hợp.

~~~mermaid
flowchart TD
    PR["Pull request"] --> LINT["Lint, typecheck, format"]
    LINT --> UNIT["Unit + component tests"]
    UNIT --> CONTRACT["API/entity/provider contract tests"]
    CONTRACT --> INTEGRATION["Backend integration tests"]
    INTEGRATION --> BUILD["Build frontend/backend"]
    BUILD --> E2E["Critical E2E journeys"]
    E2E --> SECURITY["Security and accessibility checks"]
    SECURITY --> GATE{"Release gates pass?"}
    GATE -->|No| FIX["Report failure and fix"]
    GATE -->|Yes| STAGE["Deploy staging and smoke test"]
    STAGE --> PROD["Production release"]
~~~

### 20.1. Gợi ý stage

| Stage | Kiểm tra | Gate |
| --- | --- | --- |
| Fast feedback | Lint, typecheck, unit, component | Bắt buộc mỗi PR |
| Contract | API schema, entity descriptor, provider fixture | Bắt buộc mỗi PR có thay đổi contract |
| Integration | Catalog, Scaffolder, TechDocs, database, backend routes | Bắt buộc trước merge |
| Build | Frontend/backend production build | Bắt buộc trước merge |
| E2E | Hành trình tìm service, tạo service, xem deployment | Bắt buộc cho release candidate |
| Security | Dependency scan, secret scan, authorization tests, DAST phù hợp | Bắt buộc theo policy |
| Accessibility | Automated scan và keyboard smoke | Bắt buộc cho page/flow thay đổi |
| Performance | Load test và baseline comparison | Nightly hoặc trước release lớn |
| Staging smoke | Provider sandbox và cấu hình triển khai | Bắt buộc trước production |

### 20.2. Flaky test policy

- Không retry test thất bại vô hạn để làm pipeline xanh.
- Ghi lại test name, environment, seed và artifact khi fail.
- Phân loại lỗi test, lỗi sản phẩm và lỗi môi trường.
- Có owner và thời hạn xử lý flaky test.
- Không bỏ qua test security hoặc permission chỉ vì đôi lúc chậm.
- Chỉ quarantine test khi đã tạo ticket, có người chịu trách nhiệm và có phương án kiểm tra thay thế.

## 21. Quản lý coverage và traceability

Coverage là tín hiệu hỗ trợ, không phải mục tiêu duy nhất. 100% line coverage vẫn có thể bỏ sót permission bypass hoặc workflow thất bại.

Nên theo dõi:

- Requirement có test case liên kết.
- Test case có tầng và owner.
- Critical journey có E2E.
- API contract có consumer/producer test.
- Permission matrix có allow và deny case.
- External provider có fixture cho success và failure.
- Regression bug có test ngăn tái diễn.

### 21.1. Ma trận traceability mẫu

| Requirement | Unit/component | Contract/integration | E2E |
| --- | --- | --- | --- |
| Catalog tìm đúng Component | Search mapping/filter | Catalog query | Tìm và mở payment-service |
| Owner hiển thị đúng | Entity ref mapper | Catalog relation | Mở owner từ entity page |
| Template tạo service | Parameter/action validation | Git publish + Catalog registration | Tạo service mới |
| TechDocs đúng entity | Source resolver | Builder/publisher/storage | Mở tài liệu từ entity |
| Deploy chỉ owner được phép | Permission UI state | Backend permission | User owner và non-owner |
| Provider lỗi được xử lý | Error mapper | Adapter contract | Mở tab khi provider sandbox trả lỗi |

Khi requirement thay đổi, cập nhật cả acceptance criteria và test liên quan. Test cũ không còn phù hợp phải được sửa hoặc xóa có chủ đích, tránh giữ lại assertion sai.

## 22. Troubleshooting kiểm thử portal

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
| --- | --- | --- |
| Component test thiếu Backstage context | Render component bằng React Testing Library thuần | Dùng test app wrapper hoặc provider phù hợp |
| Catalog test không tạo relation | Fixture thiếu entity đích hoặc owner ref sai | Kiểm tra entity ref, namespace và fixture liên quan |
| Entity không xuất hiện trong search | Location chưa ingest hoặc filter sai | Kiểm tra ingestion state, kind/type và query |
| Scaffolder task fail sau publish | Catalog registration hoặc action tiếp theo lỗi | Kiểm tra task log, output và external side effect |
| Retry tạo repository trùng | Action không idempotent | Dùng unique name, lookup/reconcile trước khi create |
| TechDocs link trả 404 | Annotation/path hoặc publish location sai | Kiểm tra source ref, build output và storage URL |
| Permission test luôn allow | Mock policy không được inject hoặc default fake allow | Kiểm tra API mock và backend policy |
| E2E test flaky | Dữ liệu dùng chung, sleep cố định hoặc provider thật | Dùng isolated fixture, wait theo state và sandbox |
| Provider adapter test pass nhưng UI sai | Mapping/contract giữa backend và frontend không khớp | Kiểm tra response schema và component state |
| Test pass local nhưng fail CI | Environment variable, timezone, dependency hoặc race | Cố định env/clock/version và lưu artifact |
| Search chậm khi tải lớn | Query thiếu index hoặc pagination không hiệu quả | Đo query, inspect plan và profile backend |
| TechDocs cũ sau publish | Cache key/TTL/invalidation sai | Kiểm tra storage path và cache invalidation |

## 23. Bài thực hành tổng hợp

Thiết kế và thực hiện bộ kiểm thử cho hành trình tạo và vận hành payment-service trong DEVOPS_BACKSTAGE.

1. Tạo fixture Component, API, Resource, Group và User.
2. Kiểm tra Catalog ingest descriptor, relation và ownership.
3. Kiểm tra search/filter theo kind, owner và lifecycle.
4. Kiểm tra template form với input hợp lệ và không hợp lệ.
5. Mock Git provider và kiểm tra action publish repository.
6. Kiểm tra Catalog registration sau publish.
7. Build TechDocs từ fixture repository và kiểm tra navigation/link.
8. Mock CI/CD provider trả healthy, running, failed, 429 và timeout.
9. Kiểm tra backend adapter mapping và frontend status component.
10. Tạo authorization matrix cho developer, owner, platform engineer và guest.
11. Kiểm tra API deny trực tiếp khi user không có permission.
12. Viết E2E test tạo service, mở entity, đọc TechDocs và xem deployment.
13. Chạy security checks cho secret leakage, SSRF và input validation.
14. Chạy performance test cho Catalog search và entity page có nhiều plugin.
15. Đưa unit, component, contract, integration và E2E vào đúng CI stage.
16. Ghi lại traceability từ requirement tới test và regression bug.

**Kết quả mong đợi:** người học có thể thiết kế một chiến lược kiểm thử có thể truy vết từ yêu cầu portal tới bằng chứng thực thi; kiểm tra Catalog, ownership, Scaffolder, TechDocs, authentication/authorization và DevOps integrations tại đúng ranh giới; đồng thời đánh giá security, reliability, performance và trải nghiệm developer trước khi phát hành.

## Tài liệu tham khảo

- [Backstage – Testing](https://backstage.io/docs/)
- [Backstage – Software Catalog](https://backstage.io/docs/features/software-catalog/)
- [Backstage – Software Templates](https://backstage.io/docs/features/software-templates/)
- [Backstage – TechDocs](https://backstage.io/docs/features/techdocs/)
- [Backstage – Permission Framework](https://backstage.io/docs/permissions/overview/)
- [Backstage – Backend System](https://backstage.io/docs/backend-system/)
- [Backstage – Frontend System](https://backstage.io/docs/frontend-system/)
- [React Testing Library](https://testing-library.com/docs/react-testing-library/intro/)
- [Mock Service Worker](https://mswjs.io/docs/)
- [Playwright – Best Practices](https://playwright.dev/docs/best-practices)
- [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/)
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/)
