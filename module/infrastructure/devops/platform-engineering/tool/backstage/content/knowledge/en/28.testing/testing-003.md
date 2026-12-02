# Kiểm thử entity descriptor, quan hệ và quy tắc catalog

## 1. Mục tiêu kiểm thử Software Catalog

Software Catalog là nguồn dữ liệu trung tâm mô tả phần mềm, API, tài nguyên, hệ thống, domain và tổ chức. Dữ liệu đi vào Catalog từ `catalog-info.yaml`, static locations, SCM providers hoặc hệ thống nội bộ. Trước khi frontend và plugin sử dụng, Catalog phải đọc descriptor, áp dụng quy tắc, xác thực entity, chạy processors, tạo relations và stitch dữ liệu thành entity cuối cùng.

Một descriptor có thể parse thành YAML hợp lệ nhưng vẫn không hợp lệ theo schema. Một entity có thể đúng schema nhưng bị từ chối bởi quy tắc ingestion. Một entity được chấp nhận nhưng relation trỏ tới target chưa tồn tại. Một processor có thể bổ sung annotation hoặc relation sai mà chỉ lộ ra khi đọc entity đã được stitch.

Trong module **DEVOPS_BACKSTAGE**, kiểm thử Catalog cần xác nhận được:

- Descriptor có đúng cấu trúc, kind, apiVersion, metadata và spec.
- Entity references được chuẩn hóa đúng namespace/kind.
- Catalog Rules cho phép đúng loại entity từ đúng location.
- Processor validation, enrichment và relation generation hoạt động như thiết kế.
- Relations được trả về đúng chiều, đúng `targetRef` và có inverse relation khi phù hợp.
- Entity được truy vấn qua Catalog API sau khi processing và stitching hoàn tất.
- Dữ liệu lỗi, duplicate, dangling relation và cập nhật từ nguồn ngoài có hành vi dự kiến.

## 2. Phân biệt các tầng cần kiểm thử

Không dùng một bài test duy nhất để kết luận toàn bộ Catalog đúng. Mỗi tầng có hợp đồng và lỗi riêng:

| Tầng | Nội dung kiểm tra | Công cụ/điểm kiểm tra |
| --- | --- | --- |
| YAML parsing | Cú pháp YAML, nhiều document, placeholder và parse errors | Parser test hoặc Catalog location dry-run |
| Entity schema | Envelope, metadata, kind, apiVersion và spec | `POST /validate-entity` |
| Catalog Rules | Kind nào được ingest từ location nào | `catalog.rules`, location rules, `POST /locations?dryRun=true` |
| Entity Policy | Field format, namespace mặc định và schema policy | Unit test policy hoặc validate endpoint |
| Processor | Enrichment, custom kind validation, emitted entities/relations | Unit test processor |
| Processing/stitching | Entity cuối cùng, status và relations | Catalog backend integration test |
| Catalog API | Query, entity reference, `relations.targetRef`, pagination | `supertest` hoặc API contract test |
| Regression | Thay đổi descriptor, processor hoặc config không phá graph cũ | Fixture catalog và regression suite |

Một YAML parse thành công chưa chứng minh entity sẽ được Catalog chấp nhận. Tương tự, `POST /validate-entity` kiểm tra schema của entity được gửi lên; nó không thay thế bài test ingestion location, provider, processor và quan hệ cuối cùng.

## 3. Vòng đời entity và vị trí đặt assertion

Catalog xử lý entity theo ba giai đoạn lớn:

1. **Ingestion:** Entity provider hoặc location reader đưa raw entity vào hệ thống.
2. **Processing:** Policies và processors xác thực, làm giàu, biến đổi entity, phát sinh child entities, errors và relations.
3. **Stitching:** Catalog tổng hợp dữ liệu do processors phát ra và tạo final entity phục vụ API.

~~~mermaid
flowchart TD
    SRC[catalog-info.yaml / external source] --> ING[Ingestion]
    ING --> RAW[Raw entity]
    RAW --> POL[Entity policies]
    POL --> PROC[Processors]
    PROC -->|valid entity| REL[Relations / child entities]
    PROC -->|errors| ERR[Processing status and errors]
    REL --> ST[Stitching]
    ST --> FINAL[Final entity]
    FINAL --> API[Catalog API]
    ERR --> API
~~~

Entity chưa xuất hiện trong Catalog API ngay khi provider gửi raw data. Vì vậy:

- Test parser/schema ngay sau khi tạo descriptor.
- Test processor trực tiếp để xác minh logic thuần.
- Test relations qua final entity sau khi Catalog processing/stitching hoàn tất.
- Không giả định `POST /locations` trả về nghĩa là toàn bộ entity đã sẵn sàng để query.

Catalog có tính eventual consistency. Trong integration test, dùng polling có deadline để chờ entity hoặc relation đạt trạng thái mong đợi, không dùng một khoảng sleep cố định rồi giả định backend đã xử lý xong.

## 4. Entity descriptor có cấu trúc gì?

Descriptor YAML và entity JSON có cùng semantics. Một descriptor cơ bản có envelope:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: default
  description: Payment processing service
  labels:
    example.com/tier: critical
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
  system: payments-platform
~~~

Các field cần kiểm tra:

| Field | Mục đích | Assertion điển hình |
| --- | --- | --- |
| `apiVersion` | Phiên bản model của kind | Đúng version được hỗ trợ |
| `kind` | Loại entity | Nằm trong tập kind được phép |
| `metadata.name` | Định danh entity | Có giá trị và đúng quy tắc tên |
| `metadata.namespace` | Phân vùng định danh | Được chuẩn hóa hoặc mặc định đúng |
| `metadata.labels` | Dữ liệu phân loại | Key/value là string và đúng format |
| `metadata.annotations` | Metadata tích hợp | Key hợp lệ, value là string |
| `spec` | Dữ liệu riêng của kind | Đủ field bắt buộc và đúng kiểu |

Không đưa `relations`, `status` hoặc `metadata.uid` vào descriptor như dữ liệu do người viết quản lý. Relations và status là output read-only do Catalog processors tạo; UID được Catalog gán và không phải định danh ổn định để dùng trong fixture hoặc external reference.

## 5. Kiểm thử schema theo từng kind

Mỗi kind có schema và yêu cầu riêng. Không kiểm tra mọi entity chỉ bằng một bộ field chung:

| Kind | Những field thường cần kiểm tra |
| --- | --- |
| `Component` | `spec.type`, `spec.lifecycle`, `spec.owner` |
| `API` | `spec.type`, `spec.lifecycle`, `spec.owner`, `spec.definition` |
| `Resource` | `spec.type`, `spec.owner` |
| `System` | `spec.owner`; `spec.domain` nếu khai báo |
| `Domain` | `spec.owner`; `spec.subdomainOf` nếu khai báo |
| `Group` | `spec.type`, `spec.children`; `spec.members` nếu khai báo |
| `User` | `spec.memberOf`; profile nếu có |
| `Template` | API version và các field Scaffolder tương ứng |

Hãy lấy schema theo Backstage version đang sử dụng. Ví dụ, `Template` có API version riêng so với Component; không copy nguyên `apiVersion` của Component sang mọi kind.

Một số field như `spec.type` là taxonomy do tổ chức quy định. Catalog có thể chấp nhận nhiều giá trị, nhưng plugin có thể bật hành vi riêng theo type. Nên có test cho taxonomy được phép của tổ chức ở tầng policy/processor hoặc lint riêng.

## 6. Kiểm thử metadata và quy tắc định danh

`metadata.name` là một phần của entity reference và phải duy nhất theo bộ ba kind, namespace, name. Quy tắc mặc định không phân biệt hoa thường và giới hạn ký tự/độ dài; organization có thể thay đổi một số field validators.

Các ca kiểm thử nên có:

- Tên hợp lệ ở giới hạn độ dài tối thiểu/tối đa.
- Tên có chữ hoa và kiểm tra uniqueness không phân biệt hoa thường.
- Tên có dấu cách, slash hoặc colon.
- Namespace bị bỏ trống và trường hợp namespace mặc định.
- Hai entity cùng name nhưng khác kind.
- Hai entity cùng kind/name nhưng khác namespace.
- Hai descriptor cùng định danh được ingest từ hai location khác nhau.

Không dùng `metadata.uid` làm khóa fixture ổn định. Unregister rồi register lại cùng descriptor có thể tạo UID khác. Dùng entity reference dạng `component:default/payments-api` để truy vấn và so sánh.

## 7. Kiểm thử labels, annotations, links và tags

Labels và annotations đều là key/value string nhưng phục vụ mục đích khác nhau:

- Labels phù hợp với phân loại và lọc entity.
- Annotations phù hợp với metadata tích hợp, URL hoặc identifier của hệ thống ngoài.
- Links là đường dẫn hiển thị cho người dùng, không nên được dùng làm nguồn quyền hoặc logic nghiệp vụ nếu không có contract riêng.
- Tags là các chuỗi phục vụ phân loại/tìm kiếm.

Ví dụ descriptor:

~~~yaml
metadata:
  name: payments-api
  labels:
    example.com/tier: critical
    example.com/data-class: confidential
  annotations:
    github.com/project-slug: acme/payments-api
  tags:
    - payments
    - production
  links:
    - url: https://ops.example.test/services/payments
      title: Operations dashboard
      type: dashboard
~~~

Test:

- Label/annotation key có prefix và name hợp lệ.
- Value đúng kiểu string.
- Prefix dành riêng `backstage.io/` không bị dùng sai mục đích.
- Link có URL hợp lệ và title/type đúng contract của tổ chức.
- Processor thêm annotation mà không xóa metadata có sẵn.
- Processor chạy lại nhiều lần không tạo giá trị lặp hoặc ghi đè dữ liệu người dùng ngoài ý muốn.

## 8. Kiểm thử entity references

Entity reference là định danh chuẩn của entity, thường có dạng:

~~~text
kind:namespace/name
~~~

Ví dụ:

~~~text
component:default/payments-api
group:default/payments-team
resource:default/payments-db
api:default/payments-api
~~~

Các field như `spec.owner`, `spec.system`, `spec.dependsOn`, `spec.providesApis`, `spec.consumesApis`, `spec.parent` hoặc `spec.members` có thể chứa reference. Reference rút gọn có semantics mặc định về kind hoặc namespace; vì vậy nên dùng full reference trong fixture tích hợp để assertion rõ ràng.

Khi kiểm thử code xử lý entity reference, dùng helper trong `@backstage/catalog-model` như `parseEntityRef`, `stringifyEntityRef` hoặc helper tương ứng của version đang cài. Không tự tách chuỗi bằng dấu slash hoặc colon vì entity reference có quy tắc normalize và default namespace.

## 9. Kiểm thử quan hệ: descriptor không chứa relations

`relations` là root field read-only trong final entity JSON. Descriptor YAML không khai báo `relations`; Catalog processors đọc các field như `spec.owner`, `spec.system`, `spec.dependsOn` rồi suy ra relation và gắn chúng vào entity cuối cùng.

Ví dụ descriptor khai báo:

~~~yaml
spec:
  owner: group:default/payments-team
  system: system:default/payments-platform
  dependsOn:
    - resource:default/payments-db
  providesApis:
    - api:default/payments-api
~~~

Sau processing, API có thể trả:

~~~json
{
  "relations": [
    {
      "type": "ownedBy",
      "targetRef": "group:default/payments-team"
    },
    {
      "type": "partOf",
      "targetRef": "system:default/payments-platform"
    },
    {
      "type": "dependsOn",
      "targetRef": "resource:default/payments-db"
    },
    {
      "type": "providesApi",
      "targetRef": "api:default/payments-api"
    }
  ]
}
~~~

Test cần đọc `relations` từ Catalog API và so sánh `type` cùng `targetRef`. Relation response hiện hành dùng `targetRef`; không dựa vào field `target` cũ hoặc compatibility setting đã bị loại bỏ.

## 10. Các well-known relations cần kiểm thử

Catalog có một số cặp relation phổ biến:

| Relation từ entity nguồn | Relation ngược | Field descriptor thường tạo ra |
| --- | --- | --- |
| `ownedBy` | `ownerOf` | `spec.owner` |
| `partOf` | `hasPart` | `spec.system`, `spec.domain` |
| `dependsOn` | `dependencyOf` | `spec.dependsOn` |
| `providesApi` | `apiProvidedBy` | `spec.providesApis` |
| `consumesApi` | `apiConsumedBy` | `spec.consumesApis` |
| `parentOf` | `childOf` | `spec.parent`, `spec.children` |
| `memberOf` | `hasMember` | `spec.memberOf` |

Quan hệ có hướng: `A.ownedBy.B` và `B.ownerOf.A` là hai relation ở hai entity khác nhau. Khi test inverse relation, query cả source và target entity sau stitching; đừng chỉ kiểm tra một phía.

Không phải mọi cặp relation đều có thể suy ra từ một field đơn giản hoặc áp dụng cho mọi kind. Dùng descriptor format và well-known relations docs để chọn assertion đúng cho từng kind.

Relation `ownedBy` chủ yếu thể hiện trách nhiệm sở hữu để hiển thị trong Backstage. Không dùng riêng relation này làm cơ chế cấp quyền trong hệ thống runtime; authorization cần được kiểm tra bằng policy và quyền của hệ thống đích.

## 11. Fixture graph cho DEVOPS_BACKSTAGE

Một fixture nhỏ nhưng có nhiều cạnh giúp kiểm tra entity graph tốt hơn một Component đơn lẻ. Có thể dùng các entity:

| Entity ref | Kind | Quan hệ mong đợi |
| --- | --- | --- |
| `domain:default/commerce` | Domain | Được sở hữu bởi payments-team |
| `group:default/payments-team` | Group | Sở hữu System, Component, API và Resource |
| `system:default/payments-platform` | System | Thuộc domain commerce |
| `component:default/payments-api` | Component | Thuộc System, cung cấp API, phụ thuộc Resource |
| `api:default/payments-api` | API | Được Component cung cấp |
| `resource:default/payments-db` | Resource | Là dependency của Component |

Ví dụ `catalog-info.yaml` nhiều document:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments-team
spec:
  type: team
  children: []
  members: []
---
apiVersion: backstage.io/v1alpha1
kind: Domain
metadata:
  name: commerce
spec:
  owner: group:default/payments-team
---
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: payments-platform
spec:
  owner: group:default/payments-team
  domain: domain:default/commerce
---
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: payments-db
spec:
  type: database
  owner: group:default/payments-team
  system: system:default/payments-platform
---
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments-team
  definition: |
    openapi: 3.0.0
    info:
      title: Payments API
      version: 1.0.0
    paths: {}
---
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
  system: system:default/payments-platform
  providesApis:
    - api:default/payments-api
  dependsOn:
    - resource:default/payments-db
~~~

Fixture này có thể được dùng cho schema, ingestion, relation, query và regression tests. Nếu test chạy với Catalog Rules tùy chỉnh, phải allow các kind có trong fixture.

## 12. Kiểm thử YAML parsing và nhiều documents

Một file Catalog có thể chứa một hoặc nhiều YAML documents, được phân tách bằng `---`. Kiểm thử parsing cần bao gồm:

- YAML hợp lệ với một entity.
- YAML hợp lệ với nhiều entity.
- Thiếu `apiVersion`, `kind`, `metadata` hoặc `metadata.name`.
- Sai indentation, scalar/list/object sai cấu trúc.
- Nhiều YAML document nhưng một document bị lỗi.
- Placeholder `$text`, `$json`, `$yaml` nếu location/processor hỗ trợ.
- File include/reference tương đối nếu nguồn có cấu trúc nhiều file.

Đừng chỉ parse YAML bằng một thư viện generic rồi kết luận descriptor hợp lệ. YAML parser chỉ xác nhận cú pháp; Catalog schema và processor mới kiểm tra semantics của entity.

## 13. Kiểm thử schema bằng Catalog API

Catalog API cung cấp `POST /validate-entity` để kiểm tra entity gửi lên có lỗi schema hay không. Request gồm `location` và `entity`:

~~~ts
import request from 'supertest';

it('validates a valid Component descriptor', async () => {
  const { server } = await startCatalogTestBackend();

  const response = await request(server)
    .post('/api/catalog/validate-entity')
    .send({
      location: 'url:https://git.example.test/acme/payments/catalog-info.yaml',
      entity: {
        apiVersion: 'backstage.io/v1alpha1',
        kind: 'Component',
        metadata: { name: 'payments-api' },
        spec: {
          type: 'service',
          lifecycle: 'production',
          owner: 'group:default/payments-team',
        },
      },
    });

  expect(response.status).toBe(200);
});
~~~

`startCatalogTestBackend` là helper của test suite do nhóm dự án tạo để khởi động Catalog backend bằng `startTestBackend`; helper này không phải API built-in của Backstage. Trong test thực tế, đăng ký `catalogPlugin()` và các module/config cần thiết trong `features`.

Viết thêm ca invalid entity: bỏ `metadata.name`, đặt `spec.owner` thành object hoặc thiếu field bắt buộc của kind. Xác minh status và lỗi validation theo contract của Backstage version đang dùng. Endpoint này không chứng minh entity đã được ingest, rules đã cho phép hoặc relations đã được stitch.

## 14. Kiểm thử Catalog Rules

Catalog Rules kiểm soát kind nào được phép ingest. Mặc định Catalog cho phép `Component`, `API` và `Location`. Khi khai báo `catalog.rules`, cấu hình mới thay thế default rules; cần đưa các kind mặc định trở lại nếu vẫn muốn dùng.

Ví dụ:

~~~yaml
catalog:
  rules:
    - allow:
        - Component
        - API
        - Location
        - Template
  locations:
    - type: url
      target: https://git.example.test/acme/org-data.yaml
      rules:
        - allow:
            - Group
~~~

Test matrix:

| Input | Rule | Kết quả mong đợi |
| --- | --- | --- |
| Component từ location thường | Global allow Component | Được ingest |
| Template từ location thường | Global allow Template | Được ingest |
| Group từ `org-data.yaml` | Location-specific allow Group | Được ingest |
| Group từ location khác | Không có rule cho Group | Bị từ chối |
| User từ location thường | Không có rule cho User | Bị từ chối |
| Bất kỳ kind nào | `catalog.rules: []` | Không kind nào được phép |

Test riêng trường hợp quên thêm `Component`, `API`, `Location` khi cấu hình global rules; đây là lỗi cấu hình phổ biến khiến các descriptor trước đó hợp lệ đột nhiên không còn được ingest.

Rule khai báo trực tiếp dưới một entry trong `catalog.locations` áp dụng cho static location đó. Hãy test trường hợp này bằng cách khởi động test backend với đúng config location và xác nhận entity được/không được ingest từ location tương ứng; đừng suy luận kết quả chỉ từ một request đăng ký location động.

## 15. Dry-run location trước khi ghi Catalog

Catalog API hỗ trợ `POST /locations?dryRun=true`. Endpoint thực hiện validation location nhưng không ghi location vào database. Nếu validation thành công, response có thể chứa `entities` được đọc từ location.

~~~ts
it('accepts a location containing the expected entity kinds', async () => {
  const response = await request(server)
    .post('/api/catalog/locations?dryRun=true')
    .send({
      type: 'url',
      target: 'https://git.example.test/acme/payments/catalog-info.yaml',
    });

  expect(response.status).toBe(201);
  expect(response.body.entities).toEqual(
    expect.arrayContaining([
      expect.objectContaining({
        kind: 'Component',
        metadata: expect.objectContaining({ name: 'payments-api' }),
      }),
    ]),
  );
});
~~~

Ví dụ cần có URL reader/integration test double phục vụ nội dung fixture ở URL giả. `dryRun=true` giúp kiểm tra location và nội dung mà không để lại registration trong database; vẫn cần test ingestion thật ở một số integration cases để kiểm tra processing và stitching.

## 16. Kiểm thử location analysis và quyền truy cập

`POST /analyze-location` cho phép Catalog phân tích location, chạy location analyzers và có thể thực hiện một phần pipeline ở chế độ dry-run để gợi ý entity files hoặc field cần nhập.

Khi Permission Framework được bật, caller cần quyền `catalog.location.analyze`. Bài test cần kiểm tra:

- Caller được cấp permission có thể phân tích location.
- Caller thiếu permission bị từ chối.
- URL ngoài allowlist không được đọc.
- Analyzer nhận đúng SCM integration và file name.
- `existingEntityFiles` phản ánh entity đã đăng ký hoặc chưa đăng ký.
- Phân tích không ghi entity/location ngoài ý muốn.

Location analysis có thể dùng UrlReader và integration trong service context. Giới hạn `backend.reading.allow` và test allowlist host để không biến test location thành một SSRF path.

## 17. Kiểm thử custom EntityPolicy

`EntityPolicy` áp dụng validation hoặc mutation cho entity khi đi vào Catalog. `enforce(entity)` trả entity đã kiểm tra/biến đổi, `undefined` nếu policy không xử lý hoặc throw nếu entity phải bị từ chối.

Các policy built-in thường gặp:

- `SchemaValidEntityPolicy`
- `FieldFormatEntityPolicy`
- `DefaultNamespaceEntityPolicy`
- `GroupDefaultParentEntityPolicy`
- `NoForeignRootFieldsEntityPolicy`

Nếu tổ chức có custom policy, test policy như pure function:

~~~ts
describe('CompanyEntityPolicy', () => {
  it('normalizes the default namespace', async () => {
    const result = await policy.enforce({
      apiVersion: 'backstage.io/v1alpha1',
      kind: 'Component',
      metadata: { name: 'payments-api' },
      spec: {
        type: 'service',
        lifecycle: 'production',
        owner: 'payments-team',
      },
    } as Entity);

    expect(result?.metadata.namespace).toBe('default');
  });

  it('rejects an invalid company label', async () => {
    await expect(
      policy.enforce(invalidEntity),
    ).rejects.toThrow();
  });
});
~~~

Giữ thứ tự policy phù hợp với contract: schema validation cần chạy trước policy phụ thuộc vào cấu trúc TypeScript hợp lệ. Khi thay đổi field validators hoặc policy mặc định, thêm regression fixture cho dữ liệu cũ đang tồn tại trong Catalog.

## 18. Kiểm thử custom Catalog Processor

Processor chạy trên mọi entity trong processing loop. Ba method thường có vai trò:

| Method | Vị trí | Kiểm thử |
| --- | --- | --- |
| `preProcessEntity` | Trước schema/kind validation | Enrichment không làm mất field cũ |
| `validateEntityKind` | Sau pre-processing và basic validation | Kind được nhận diện, schema custom đúng/sai |
| `postProcessEntity` | Sau khi entity hợp lệ | Relations, metadata hoặc child entities được phát ra đúng |

Ví dụ processor validation:

~~~ts
async validateEntityKind(entity: Entity): Promise<boolean> {
  if (entity.kind !== 'Component') {
    return false;
  }

  if (
    entity.spec?.type === 'website' &&
    (!entity.metadata.links || entity.metadata.links.length === 0)
  ) {
    throw new Error(
      'Website Component must include at least one metadata link',
    );
  }

  return true;
}
~~~

Unit test nên bao gồm:

- Kind không thuộc processor trả `false`, không chiếm quyền xử lý kind khác.
- Kind được hỗ trợ và hợp lệ trả `true`.
- Kind được hỗ trợ nhưng sai schema throw lỗi rõ ràng.
- `preProcessEntity` giữ nguyên annotations/labels đã có.
- `postProcessEntity` chỉ phát relation/child entity cho đúng kind và apiVersion.
- Processor có tính deterministic và idempotent qua nhiều processing cycles.

Không kiểm tra processor bằng cách gọi Catalog API trong chính processor. Processor được gọi liên tục cho mọi entity; gọi ngược Catalog trong vòng xử lý có thể gây tải lớn, race condition và dữ liệu dao động.

## 19. Kiểm thử thứ tự processor và priority

Processor có priority mặc định là `20`; số nhỏ hơn chạy trước. Nếu processor A bổ sung annotation mà processor B đọc, phải xác định thứ tự và test nó.

Test:

- Hai processor có priority khác nhau chạy đúng thứ tự.
- Processor không có priority dùng default.
- Cấu hình `catalog.processorOptions.<processorName>.priority` thay đổi thứ tự như mong đợi.
- Processor bị disable không chạy.
- Processor trả entity mới nhưng giữ các field không liên quan.

Không phụ thuộc thứ tự registration giữa các module khác nhau nếu framework không bảo đảm thứ tự đó. Nếu có dependency, dùng priority có chủ đích và integration test toàn bộ module set.

## 20. Kiểm thử relations và inverse relations

Trong fixture graph, kiểm tra ít nhất hai phía:

~~~ts
expect(component.relations).toEqual(
  expect.arrayContaining([
    {
      type: 'ownedBy',
      targetRef: 'group:default/payments-team',
    },
    {
      type: 'partOf',
      targetRef: 'system:default/payments-platform',
    },
    {
      type: 'dependsOn',
      targetRef: 'resource:default/payments-db',
    },
    {
      type: 'providesApi',
      targetRef: 'api:default/payments-api',
    },
  ]),
);

expect(group.relations).toContainEqual({
  type: 'ownerOf',
  targetRef: 'component:default/payments-api',
});
~~~

Thêm assertion tương ứng cho `ownerOf`, `hasPart`, `dependencyOf`, `apiProvidedBy`, `apiConsumedBy`, `parentOf`/`childOf` và `memberOf`/`hasMember` khi fixture có các quan hệ đó.

Dùng matcher không phụ thuộc thứ tự mảng relation. Catalog không cam kết relation list được sắp theo thứ tự mà descriptor khai báo.

## 21. Kiểm thử dangling relations và eventual consistency

Một relation có thể trỏ tới entity chưa tồn tại trong Catalog. Ví dụ Component khai báo `spec.owner: group:default/payments-team` trước khi Group được ingest. Đây là dangling relation; bản thân việc target chưa xuất hiện không nhất thiết làm entity nguồn invalid.

Không viết processor hard validation bằng cách query Catalog để kiểm tra target tồn tại. Catalog là hệ thống eventually consistent; nếu entity thay đổi theo thời gian, hard-fail có thể khiến descriptor cũ đột nhiên không được ingest và gây race condition.

Test nên tách hai kỳ vọng:

- Relation source được tạo với `targetRef` chính xác, kể cả khi target chưa có trong index.
- Khi target được ingest và stitching hoàn tất, entity đích có inverse relation nếu model/processor hỗ trợ.

Nếu tổ chức muốn cảnh báo relation bị dangling, thực hiện ở reporting/health check hoặc lint pipeline riêng, thay vì chặn ingestion cho lỗi tham chiếu mềm. Chỉ hard-fail khi shape sai đến mức consumer không thể xử lý an toàn, ví dụ `spec.owner` là number thay vì string.

## 22. Kiểm thử custom relations và custom kinds

Nếu cần kind riêng như `Technology`, có thể viết custom processor với schema validator và relation emission. Dùng `apiVersion` thuộc namespace của tổ chức, ví dụ `example.com/v1alpha1`; không tạo version mới trong namespace `backstage.io`.

Test custom processor:

- `validateEntityKind` chỉ nhận đúng `apiVersion` + `kind`.
- JSON Schema từ chối field sai kiểu hoặc field bắt buộc bị thiếu.
- `postProcessEntity` phát relation đúng source/target reference.
- Relation type không xung đột với well-known relation.
- Consumer plugin có thể đọc custom kind và relation contract.

Một lựa chọn khác là Catalog Model Layers, nhưng đây là alpha feature và API có thể thay đổi giữa releases. Model layer cho phép khai báo JSON Schema và relation pairs. Nếu dùng, pin package versions, kiểm tra compatibility khi nâng cấp và test inverse relation cho từng kind pair. Model layer không tự động mở rộng `allowedKinds` của relation field.

## 23. Kiểm thử Entity Provider và Processor đúng vai trò

Entity provider và processor đều tham gia Catalog ingestion nhưng có trách nhiệm khác nhau:

| Thành phần | Nên dùng khi | Kiểm thử trọng tâm |
| --- | --- | --- |
| Entity provider | Đồng bộ entity từ hệ thống nguồn theo lịch hoặc webhook | Full snapshot, delta, add/update/remove, duplicate ownership |
| Processor | Đọc location type riêng, enrich, validate hoặc tạo relation | Transform, validation, emitted data, deterministic behavior |
| Static location | Nguồn cố định trong app config | Location rules, file/url read, duplicate descriptors |

Nếu nguồn ngoài đã có hệ thống authoritative và cần đồng bộ định kỳ, ưu tiên Entity Provider thay vì viết processor đi gọi API bên ngoài ở mỗi processing cycle. Provider cần test add/update/delete và đảm bảo hai provider không cùng sở hữu một entity reference.

## 24. Kiểm thử duplicate entities và location lifecycle

Catalog theo dõi nguồn sở hữu entity. Các trường hợp cần test:

- Hai descriptor cùng `kind/namespace/name` từ hai location.
- Hai lần register cùng location.
- Location bị unregister và entity con được xóa.
- Location bị thay đổi target.
- Provider báo remove entity.
- Processor ngừng emit child entity và child trở thành orphan.
- Orphan cleanup theo `catalog.orphanStrategy`.

`POST /locations` trả `409 Conflict` khi location đã tồn tại. Với entity được location/provider quản lý, không nên chỉ xóa entity trực tiếp rồi kỳ vọng nó biến mất vĩnh viễn; nguồn authoritative có thể khiến entity xuất hiện lại. Hãy unregister location hoặc yêu cầu provider loại entity khỏi tập dữ liệu của nó.

## 25. Kiểm thử readonly mode và cấu hình Catalog

Khi `catalog.readonly: true`, Catalog không cho đăng ký hoặc xóa locations qua Catalog API. Đây là cấu hình thường dùng khi Backstage chỉ mirror một nguồn dữ liệu authoritative.

Test cấu hình:

- `readonly: false` hoặc không khai báo: registration flow hoạt động theo policy.
- `readonly: true`: location register/delete API bị chặn theo contract.
- Static locations vẫn được đọc từ config.
- Provider có thể đồng bộ dữ liệu theo cơ chế của provider.
- Không có plugin khác phụ thuộc vào API register/delete location bị vô hiệu hóa.

Kiểm tra cấu hình `catalog.processorOptions`, `catalog.providerOptions`, `catalog.rules`, `catalog.locations` và `catalog.orphanStrategy` trong test backend bằng `mockServices.rootConfig` hoặc config fixture riêng.

## 26. Kiểm thử Catalog API và entity query

Catalog API trả về final entities sau processing và stitching. Những endpoint thường dùng trong test:

| Endpoint | Mục đích |
| --- | --- |
| `GET /entities/by-name/{kind}/{namespace}/{name}` | Đọc một entity theo reference |
| `GET /entities/by-query` | Query entities theo filter |
| `POST /entities/by-refs` | Lấy nhiều entity theo refs |
| `POST /validate-entity` | Validate entity schema |
| `POST /locations?dryRun=true` | Validate location mà không ghi DB |
| `POST /refresh` | Yêu cầu refresh entity |
| `GET /locations` | Kiểm tra location đã đăng ký |

Ví dụ truy vấn entity:

~~~ts
const response = await request(server)
  .get('/api/catalog/entities/by-name/component/default/payments-api');

expect(response.status).toBe(200);
expect(response.body.metadata.name).toBe('payments-api');
expect(response.body.relations).toEqual(
  expect.arrayContaining([
    expect.objectContaining({
      type: 'dependsOn',
      targetRef: 'resource:default/payments-db',
    }),
  ]),
);
~~~

Khi query nhiều entity, dùng `fields` để chỉ lấy phần cần assertion và `limit`/cursor cho dữ liệu lớn. Không viết test phụ thuộc vào thứ tự mặc định của kết quả nếu không truyền `orderField`.

## 27. Integration test bằng startTestBackend và supertest

`@backstage/backend-test-utils` cung cấp `startTestBackend` để khởi động backend harness cùng mock core services. Server trả về có thể được gọi bằng `supertest`.

~~~ts
import { startTestBackend, mockServices } from '@backstage/backend-test-utils';
import request from 'supertest';
import { catalogPlugin } from '@backstage/plugin-catalog-backend';

describe('Catalog API integration', () => {
  it('validates entity schema through the Catalog API', async () => {
    const { server } = await startTestBackend({
      features: [
        catalogPlugin(),
        mockServices.rootConfig.factory({
          data: {
            catalog: {
              rules: [
                {
                  allow: [
                    'Component',
                    'API',
                    'Location',
                    'Group',
                    'User',
                    'Resource',
                    'System',
                    'Domain',
                  ],
                },
              ],
            },
          },
        }),
      ],
    });

    const response = await request(server)
      .post('/api/catalog/validate-entity')
      .send({
        location: 'url:https://git.example.test/acme/payments/catalog-info.yaml',
        entity: {
          apiVersion: 'backstage.io/v1alpha1',
          kind: 'Component',
          metadata: { name: 'payments-api' },
          spec: {
            type: 'service',
            lifecycle: 'production',
            owner: 'group:default/payments-team',
          },
        },
      });

    expect(response.status).toBe(200);
  });
});
~~~

Đây là khung test minh họa; tên export và cách đăng ký feature cần khớp package version của Backstage app. Test schema endpoint không phải integration test relation. Để kiểm thử relations, thêm fixture location/provider và custom modules cần thiết, chờ final entity xuất hiện rồi query `relations` qua API.

## 28. Chờ processing hoàn tất trong integration tests

Không nên dùng:

~~~ts
await new Promise(resolve => setTimeout(resolve, 5000));
~~~

Khoảng chờ cố định làm test chậm khi backend nhanh và flaky khi backend chậm. Dùng `waitFor` với timeout và polling interval rõ ràng:

~~~ts
import { waitFor } from '@testing-library/react';

await waitFor(
  async () => {
    const response = await request(server)
      .get('/api/catalog/entities/by-name/component/default/payments-api');

    expect(response.status).toBe(200);
    expect(response.body.relations).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          type: 'ownedBy',
          targetRef: 'group:default/payments-team',
        }),
      ]),
    );
  },
  {
    timeout: 15_000,
    interval: 250,
  },
);
~~~

Nếu test thất bại, lấy thêm `/entities/by-name/...` hoặc query processing status để biết entity chưa xuất hiện, bị reject hay processing error. Không tăng timeout vô hạn để che lỗi processor.

## 29. Kiểm tra processing status và error reporting

Entity có thể mang `status.items` để phản ánh thông tin từ processing pipeline. Lỗi Catalog thường xuất hiện dưới type `backstage.io/catalog-processing`, với level như `error` hoặc `warning`.

Test:

- Descriptor hợp lệ không có processing error.
- Descriptor sai schema có processing error/status theo contract.
- Processor throw lỗi có message có thể chẩn đoán.
- Entity trước đó hợp lệ không bị thay bằng phiên bản lỗi không hoàn chỉnh theo semantics Catalog.
- Sau khi sửa descriptor và refresh, lỗi được giải quyết.
- Warning không bị hiểu nhầm thành entity schema failure.

Không đưa `status` root vào descriptor fixture. Status là dữ liệu read-only do processing pipeline gắn vào final entity.

## 30. Regression matrix cho thay đổi Catalog

Khi thay schema, processor, Catalog Rules hoặc model layer, chạy lại các nhóm test:

| Thay đổi | Regression bắt buộc |
| --- | --- |
| Đổi schema của Component | Fixture cũ, field bắt buộc, type, lifecycle và owner |
| Đổi entity name/namespace validators | Name boundary, URL-safe refs, case-insensitive uniqueness |
| Đổi `catalog.rules` | Default kinds, custom kinds, location-specific allowlist |
| Đổi processor | Pre-process idempotency, validation, priority, errors |
| Đổi relation generation | Forward/inverse relation, targetRef, dangling refs |
| Đổi entity provider | Add/update/remove, duplicate ownership, orphan cleanup |
| Đổi model layer | JSON Schema, relation pairs, allowedKinds và version compatibility |
| Đổi Catalog API consumer | targetRef, fields/filter/pagination và error contract |

Nếu đang có dữ liệu Catalog production, thêm fixture lấy từ những descriptor đại diện đã được ẩn thông tin nhạy cảm. Mục tiêu là phát hiện thay đổi schema khiến entity cũ hợp lệ trước đây bắt đầu lỗi khi được processing lại.

## 31. Troubleshooting

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| YAML parse được nhưng không xuất hiện trong Catalog | Kind không được allow, location không đọc được hoặc processing fail | Kiểm tra dry-run, location rules và processing status |
| `POST /validate-entity` pass nhưng entity không được ingest | Endpoint chỉ kiểm tra schema; rule/location/provider còn fail | Test `POST /locations?dryRun=true` và ingestion thật |
| Group bị từ chối dù entity đúng schema | Global `catalog.rules` không allow Group | Thêm Group vào global hoặc location-specific rule |
| Component/API mặc định không được ingest sau khi cấu hình rules | `catalog.rules` thay thế defaults | Khôi phục Component, API và Location trong allowlist |
| Relation không xuất hiện trong YAML | Relations là output của processors | Query final entity sau processing |
| Relation có `target` nhưng không có `targetRef` | Consumer dùng API contract cũ | Cập nhật assertion sang `targetRef` |
| Inverse relation không có | Kind pair không được hỗ trợ hoặc model layer chưa khai báo pair | Kiểm tra well-known relation/model layer |
| Relation target chưa tồn tại | Entity chưa được ingest hoặc reference sai | Phân biệt dangling reference với processing error |
| Processor làm Catalog chậm | Gọi Catalog/upstream cho từng entity trong mỗi cycle | Giảm công việc, cache hoặc chuyển sync sang Entity Provider |
| Test relation chập chờn | Assertion trước khi stitching hoàn tất | Poll API với deadline |
| Entity xuất hiện lại sau khi delete | Location/provider vẫn sở hữu entity | Unregister location hoặc provider emit removal |
| UID fixture thay đổi | Entity bị unregister/register lại | Dùng entityRef thay UID |
| Duplicate entity bị skip | Nhiều descriptor cùng định danh | Kiểm tra kind/namespace/name và source locations |
| Custom kind không được nhận | Processor không nhận đúng apiVersion/kind hoặc schema sai | Kiểm tra `validateEntityKind` và JSON Schema |

Thứ tự điều tra nên là **YAML parse → location/source → Catalog Rules → entity schema/policy → processor → processing status → stitching/relations → Catalog API**.

## 32. Bài thực hành

Xây dựng bộ kiểm thử Catalog cho DEVOPS_BACKSTAGE:

1. Tạo fixture graph gồm Group, Domain, System, Component, API và Resource.
2. Viết descriptor tests cho envelope, metadata, labels, annotations và spec.
3. Tạo ca invalid: thiếu owner, sai kind, sai apiVersion, metadata.name không hợp lệ và reference sai format.
4. Gọi `POST /validate-entity` để kiểm tra schema.
5. Cấu hình `catalog.rules` cho các kind cần thiết và kiểm tra location-specific rules.
6. Gọi `POST /locations?dryRun=true` để kiểm tra location mà không ghi DB.
7. Viết unit tests cho custom processor `preProcessEntity` và `validateEntityKind`.
8. Ingest fixture vào Catalog test backend.
9. Poll final entity qua Catalog API.
10. Kiểm tra `ownedBy`, `ownerOf`, `partOf`, `hasPart`, `dependsOn`, `dependencyOf`, `providesApi` và `apiProvidedBy`.
11. Thử relation trỏ tới target chưa tồn tại và xác nhận đây là dangling relation, không phải hard schema error.
12. Thêm target entity, chờ stitching và kiểm tra inverse relation.
13. Thử duplicate location, duplicate entity reference, unregister và orphan cleanup.
14. Viết regression suite cho thay đổi Catalog Rules hoặc processor.

Bảng ghi nhận:

| Hạng mục | Kết quả cần xác nhận | Ghi nhận |
| --- | --- | --- |
| Descriptor schema | Field bắt buộc và kiểu dữ liệu được kiểm tra | ... |
| Entity reference | Kind/namespace/name được chuẩn hóa đúng | ... |
| Catalog Rules | Kind/location được allow hoặc reject đúng | ... |
| Policy | Entity policy trả đúng kết quả | ... |
| Processor | Enrichment và validation deterministic | ... |
| Relations | Forward/inverse relation đúng targetRef | ... |
| Dangling refs | Không hard-fail chỉ vì target chưa tồn tại | ... |
| Stitching | Final entity có đủ metadata/relations | ... |
| Catalog API | Query/filter/fields trả đúng contract | ... |
| Lifecycle | Duplicate, unregister và orphan cleanup đúng | ... |
| Regression | Fixture cũ vẫn hợp lệ sau thay đổi | ... |

## 33. Checklist trước khi merge Catalog changes

- [ ] Fixture dùng đúng `apiVersion` và `kind` cho từng entity.
- [ ] `metadata.name` và namespace có test boundary/uniqueness.
- [ ] Required fields của từng kind được kiểm tra.
- [ ] Labels, annotations, links và tags có test format.
- [ ] Entity references dùng full refs trong integration fixtures.
- [ ] Descriptor không chứa `relations`, `status` hoặc `metadata.uid`.
- [ ] `POST /validate-entity` được dùng đúng phạm vi schema validation.
- [ ] `POST /locations?dryRun=true` kiểm tra location mà không ghi database.
- [ ] Catalog Rules giữ lại default kinds khi khai báo global allowlist.
- [ ] Location-specific rules chỉ cấp kind cần thiết.
- [ ] Custom policy/processor có unit tests.
- [ ] Processor không query Catalog trong processing loop.
- [ ] Processor deterministic và idempotent.
- [ ] Relation tests đọc final entity sau stitching.
- [ ] Assertion dùng `targetRef`, không dùng relation `target` cũ.
- [ ] Forward/inverse relations được kiểm tra ở cả hai entity.
- [ ] Dangling relation không bị nhầm với schema invalid.
- [ ] Provider tests bao phủ add/update/remove và ownership.
- [ ] Integration tests dùng polling có deadline thay vì sleep cố định.
- [ ] Processing errors/status được kiểm tra và có thể chẩn đoán.
- [ ] Regression fixtures bao phủ dữ liệu cũ trước khi thay schema/rules.
- [ ] Alpha Catalog Model Layer APIs được pin version và có compatibility tests nếu sử dụng.

Người học hoàn thành chủ đề **Kiểm thử — Kiểm thử entity descriptor, quan hệ và quy tắc catalog** khi có thể kiểm tra descriptor từ cú pháp đến schema, phân biệt policy với Catalog Rules và processor, xác minh relation được tạo sau processing/stitching, xử lý đúng dangling references và xây dựng integration tests ổn định cho Catalog API. Đây là nền tảng để **DEVOPS_BACKSTAGE** giữ Software Catalog nhất quán khi số lượng Component, API, Resource, Group và tích hợp DevOps tăng lên.

## Tài liệu tham khảo

- [Backstage — Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage — The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/)
- [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/)
- [Backstage — Custom Processors](https://backstage.io/docs/features/software-catalog/external-integrations/processors/)
- [Backstage — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/)
- [Backstage — Catalog FAQ](https://backstage.io/docs/features/software-catalog/faq/)
- [Backstage — Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/)
- [Backstage — Extending the Catalog Model](https://backstage.io/docs/features/software-catalog/extending-the-model/)
- [Backstage — Catalog Model Layers (Alpha)](https://backstage.io/docs/features/software-catalog/catalog-model-layers/)
- [Backstage — Testing Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/testing/)
- [Backstage — EntityPolicy API](https://backstage.io/api/stable/types/_backstage_catalog-model.index.EntityPolicy.html)
