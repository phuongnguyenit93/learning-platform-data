# Xác minh thay đổi không làm lộ dữ liệu qua search hoặc API

## Mục tiêu học tập

Sau bài học thuộc chương **Kiểm thử**, bạn có thể:

1. Nhận diện các đường dữ liệu có thể làm lộ thông tin trong Backstage.
2. Phân biệt authentication với authorization và xác định nơi phải thực thi quyền.
3. Kiểm thử quyền đọc Catalog entity và API của backend plugin.
4. Kiểm thử Search collator, search index và query API để phát hiện dữ liệu nhạy cảm bị lập chỉ mục hoặc trả về sai đối tượng.
5. Viết negative tests cho anonymous user, user thiếu quyền, user khác team và truy cập trực tiếp bằng resource ID.
6. Kiểm tra rò rỉ gián tiếp qua pagination, total count, snippet, filter, cache, export, log và error response.
7. Xây dựng test matrix và regression suite chạy trong CI sau mỗi thay đổi về policy, collator hoặc API.

Trong mô-đun **DEVOPS_BACKSTAGE**, Software Catalog chứa entity metadata và quan hệ ownership; TechDocs chứa tài liệu kỹ thuật; Search tổng hợp nội dung từ các nguồn này; backend plugins cung cấp API cho frontend và hệ thống bên ngoài. Một thay đổi nhỏ ở collator, route hoặc permission policy có thể làm lộ thông tin của team khác, kể cả khi giao diện không hiển thị liên kết tới dữ liệu đó. Bài học này xây dựng cách kiểm tra đường đi dữ liệu từ nguồn đến search index và API response.

## 1. Hiểu đường đi dữ liệu trước khi viết test

Một kiểm thử bảo mật cần xác định dữ liệu đi qua những thành phần nào. Ví dụ một Component có metadata nội bộ và tài liệu TechDocs giới hạn cho team Billing:

```mermaid
flowchart LR
  SCM["SCM<br/>catalog-info.yaml + docs"]
  CAT["Software Catalog"]
  TD["TechDocs build/publisher"]
  COLL["Search collators"]
  IDX["Search index"]
  API["Catalog / Search / Plugin APIs"]
  UI["Portal frontend"]
  SCM --> CAT
  SCM --> TD
  CAT --> COLL
  TD --> COLL
  COLL --> IDX
  CAT --> API
  IDX --> API
  API --> UI
```

Các điểm cần kiểm tra:

- Source repository có chứa thông tin nội bộ, secret hoặc link không dành cho mọi người không?
- Catalog entity có field nào được coi là confidential, restricted hoặc chỉ dành cho một team không?
- TechDocs site có trang hoặc asset cần giới hạn quyền không?
- Collator lấy toàn bộ entity/document hay chỉ một tập con?
- Search index có lưu title, text, location, metadata hoặc custom fields nhạy cảm không?
- Search API và plugin API có xác thực principal và áp dụng permission trước khi trả dữ liệu không?
- Frontend có hiển thị dữ liệu đã được backend cho phép, hay tự lọc sau khi nhận toàn bộ response?
- Cache, logs, metrics, export và background jobs có tạo thêm đường truy cập không?

Không chỉ kiểm tra trang cuối cùng. Nếu response JSON đã chứa thông tin không được phép, việc frontend ẩn một cột hoặc một card không bảo vệ được dữ liệu.

## 2. Phân biệt authentication và authorization

**Authentication** xác định caller là ai. **Authorization** quyết định caller đó được phép làm gì trên resource nào.

Một request có Bearer token hợp lệ chỉ chứng minh token được chấp nhận trong phạm vi xác thực tương ứng. Nó không tự động chứng minh user được đọc mọi entity, tài liệu hoặc kết quả Search. Tài liệu Backstage nêu rõ các endpoint mặc định không được bảo vệ; integrator phải cấu hình permission policy và plugin phải thực thi các quyết định đó. Xem [Permissions Overview](https://backstage.io/docs/permissions/overview/).

| Tình huống | Authentication | Authorization | Kết quả cần kiểm tra |
| --- | --- | --- | --- |
| Không gửi token | Không có principal đã xác thực | Chưa có quyết định quyền của user | Endpoint từ chối nếu yêu cầu user identity |
| Token sai/hết hạn | Thất bại | Không tiếp tục xử lý resource | Không trả dữ liệu |
| Token hợp lệ của Alice | Thành công | Phụ thuộc permission policy và resource | Chỉ trả dữ liệu Alice được phép đọc |
| Token hợp lệ của Bob thuộc team khác | Thành công | Có thể bị deny hoặc conditional filter | Không lộ resource của Billing |
| Token service-to-service | Xác thực service | Phải có quyền service tương ứng và không mặc định mang quyền user | Không dùng service identity để bỏ qua quyền người dùng cuối |
| Admin | Thành công | Có thể được allow theo policy | Chỉ admin role được cấu hình rõ mới có quyền rộng |

### Kiểm tra cấu hình permission policy

Backstage permission framework tách hai trách nhiệm:

- Permission policy quyết định ALLOW, DENY hoặc điều kiện áp dụng.
- Plugin backend chịu trách nhiệm thực thi quyết định trước khi trả dữ liệu hoặc thực hiện hành động.

Framework hỗ trợ các mô hình như RBAC, ABAC hoặc policy viết riêng. Nếu dùng group ownership, identity resolver cần cung cấp membership phù hợp để policy có thể đánh giá user thuộc group nào. Xem [Permission Concepts](https://backstage.io/docs/permissions/concepts/) và [Getting Started](https://backstage.io/docs/permissions/getting-started/).

**Lưu ý quan trọng:** Backstage app mới có thể được scaffold với allow-all permission policy để phát triển. Nếu policy đó vẫn được cài trong production, mọi permission request có thể được cho phép. Hãy xác minh module policy thực tế được đăng ký trong backend và test policy deny bằng một user không có quyền.

### Kiểm tra frontend guard

Frontend có thể dùng RequirePermission hoặc hook permission để ẩn/disable nút, route hay component. Đây là lớp trải nghiệm người dùng. Test bảo mật vẫn phải gọi trực tiếp backend API vì người dùng có thể bỏ qua UI và gửi HTTP request bằng browser devtools hoặc client khác.

## 3. Phân loại dữ liệu và xác định quyền cần test

Trước khi tạo fixture, lập danh sách loại dữ liệu và mức truy cập:

| Dữ liệu | Ví dụ | Phạm vi quyền |
| --- | --- | --- |
| Public Catalog metadata | Tên Component, mô tả ngắn, lifecycle public | Tất cả user đã đăng nhập hoặc phạm vi public đã được duyệt |
| Team-owned metadata | Internal owner notes, runbook link, deployment details | Thành viên team sở hữu và role được ủy quyền |
| Restricted API details | Endpoint nội bộ, schema, credential reference | Team được cấp quyền hoặc role cụ thể |
| TechDocs nội bộ | Incident runbook, topology, operational procedure | Nhóm vận hành được chỉ định |
| Secret | Token, password, private key, connection string | Không được đưa vào Catalog metadata, Search document hoặc response thông thường |
| Audit/security data | Access event, policy decision, internal trace | Nhóm vận hành/security có quyền phù hợp |

Đừng dựa vào tên field hoặc nhãn trong UI để kết luận dữ liệu đã an toàn. Hãy định nghĩa quyền theo resource và action, ví dụ `catalog.entity.read`, `release.record.read` hoặc `runbook.document.read`, rồi kiểm tra tất cả đường truy cập tương ứng.

### Tạo fixture có marker dễ phát hiện

Dùng chuỗi marker giả lập để tìm rò rỉ xuyên suốt response, index và log:

```text
PUBLIC_MARKER = public-component-7f31
BILLING_ONLY_MARKER = billing-runbook-91ac
PLATFORM_ONLY_MARKER = platform-token-reference-42bd
NEVER_INDEX_MARKER = fake-secret-do-not-index-8e20
```

Các marker trên không phải secret thật. Mỗi marker đại diện một loại dữ liệu có phạm vi truy cập khác nhau. Khi test, tìm marker trong response body, search result, snippet, debug log và exported artifact.

## 4. Kiểm thử Catalog API

Software Catalog cung cấp REST API để đọc entity đã qua xử lý và stitching. Endpoint query hiện hành gồm `GET /entities/by-query`, hỗ trợ filter, fields, limit, order và cursor. Một số endpoint có thể yêu cầu Bearer token của Backstage identity API. Xem [Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/).

Các request thường cần đưa vào regression suite:

- Query danh sách entity theo kind, namespace, owner hoặc metadata.
- Lấy entity trực tiếp theo entity reference hoặc UID.
- Query full text trên field được chọn.
- Yêu cầu fields để chỉ lấy một phần entity.
- Phân trang qua limit và cursor.
- Truy vấn relation hoặc entity có cùng owner.
- Gọi API từ plugin khác hoặc service account.

### Ma trận request Catalog

| Caller | Resource | Request | Kết quả mong đợi |
| --- | --- | --- | --- |
| Anonymous | Billing Component | Query list | Không có restricted data; endpoint từ chối nếu cần user auth |
| Alice thuộc Billing | Billing Component | Query list và direct lookup | Được đọc theo policy |
| Bob thuộc Platform | Billing Component | Query list | Entity bị lọc hoặc từ chối theo policy |
| Bob thuộc Platform | Billing Component | Direct lookup bằng UID | Không trả entity hoặc field restricted |
| Bob thuộc Platform | Billing Component | Full-text query với marker | Không trả entity, snippet hay metadata marker |
| Alice thuộc Billing | Public Component | Query list | Được đọc nếu policy cho phép |
| Service account | Billing Component | Direct API request | Chỉ được phép nếu policy cho service identity quyền tương ứng |

Catalog có permission `catalog.entity.read` cho thao tác đọc entity. Khi permission này bị từ chối, entity có thể được thể hiện như không tồn tại ở cả frontend và API response. Hãy kiểm tra behavior theo phiên bản Backstage và policy của app đang triển khai; không giả định mọi endpoint đều có permission enforcement nếu chưa bật/tích hợp framework. Xem [catalogEntityReadPermission API](https://backstage.io/api/stable/variables/_backstage_plugin-catalog-common.plugins_catalog-common_src_alpha.catalogEntityReadPermission.html).

### Ví dụ integration test gọi API trực tiếp

Ví dụ dưới đây minh họa cách tổ chức test; catalogApiUrl, token fixtures và helper tạo test backend phụ thuộc vào workspace:

```ts
describe('Catalog entity read authorization', () => {
  it('allows a Billing member to read the Billing component', async () => {
    const response = await fetch(
      catalogApiUrl + '/entities/by-query?filter=metadata.name=billing-api',
      {
        headers: { Authorization: 'Bearer ' + billingUserToken },
      },
    );

    expect(response.status).toBe(200);
    expect(await response.text()).toContain('BILLING_ONLY_MARKER');
  });

  it('does not expose the Billing component to a Platform member', async () => {
    const response = await fetch(
      catalogApiUrl + '/entities/by-query?filter=metadata.name=billing-api',
      {
        headers: { Authorization: 'Bearer ' + platformUserToken },
      },
    );

    const body = await response.text();
    expect(body).not.toContain('BILLING_ONLY_MARKER');
    expect(body).not.toContain('NEVER_INDEX_MARKER');
  });
});
```

Status code cụ thể phụ thuộc route và policy. Có thể nhận 401, 403 hoặc response tương đương không tiết lộ resource; điều quan trọng là response không chứa dữ liệu bị cấm. Đừng viết test chỉ khẳng định status code mà bỏ qua body.

### Kiểm tra query và direct lookup

Một lỗi phổ biến là list endpoint lọc đúng nhưng direct lookup theo UID hoặc entity reference không áp dụng cùng policy. Vì vậy:

1. Gửi list query với user được phép và không được phép.
2. Lấy UID của fixture từ test setup hoặc admin context.
3. Gọi direct lookup bằng UID với user không được phép.
4. Gọi lookup bằng namespace/name.
5. Gửi full-text query bằng marker nội bộ.
6. Dùng fields để yêu cầu chỉ lấy metadata.annotations, spec hoặc relations.
7. Kiểm tra totalItems, nextCursor, prevCursor và các trường tổng hợp.

Không để response lộ entity qua một endpoint phụ trong khi list endpoint đã lọc.

## 5. Kiểm thử permission cho custom backend API

Mỗi plugin có dữ liệu riêng cần công bố permission phù hợp và kiểm tra quyền tại backend route. Ví dụ Release plugin có endpoint trả release records theo entity reference. Frontend ẩn tab Release không bảo vệ endpoint `/api/release/releases/:id`.

### Kiểm tra basic permission và resource permission

- Basic permission phù hợp với hành động không phụ thuộc resource cụ thể.
- Resource permission phù hợp khi quyết định quyền phụ thuộc owner, namespace, team hoặc thuộc tính của record.
- authorize trả quyết định cuối cùng cho permission cơ bản.
- authorizeConditional có thể trả điều kiện để plugin áp dụng ở data layer cho resource permission.

Xem [Permissions Service](https://backstage.io/docs/backend-system/core-services/permissions/) và [Authorizing access to paginated data](https://backstage.io/docs/permissions/plugin-authors/04-authorizing-access-to-paginated-data/).

### Mẫu xử lý conditional decision

Đoạn mã minh họa một route đọc danh sách resource. Tên permission, service và filter cần được thay bằng contract của plugin:

```ts
router.get('/records', async (req, res) => {
  const credentials = await httpAuth.credentials(req, {
    allow: ['user'],
  });

  const [decision] = await permissions.authorizeConditional(
    [{ permission: releaseRecordReadPermission }],
    { credentials },
  );

  if (decision.result === AuthorizeResult.DENY) {
    throw new NotAllowedError('Not allowed to read release records');
  }

  const filter =
    decision.result === AuthorizeResult.CONDITIONAL
      ? transformConditions(decision.conditions)
      : undefined;

  const result = await releaseStore.list({
    filter,
    limit: parseLimit(req.query.limit),
    cursor: parseCursor(req.query.cursor),
  });

  res.json(result);
});
```

Nếu decision là CONDITIONAL, filter phải được áp dụng trong data source/query trước khi phân trang và tính tổng. Không lấy toàn bộ records, trả count, rồi mới lọc phần tử sau đó.

### Test âm tính cho API

- Không có token: không trả dữ liệu.
- Token không hợp lệ hoặc token của service khác: từ chối.
- User hợp lệ nhưng không phải owner: không trả record.
- User thuộc group được phép: chỉ trả records trong group đó.
- Admin: chỉ có quyền rộng nếu policy khai báo rõ.
- Gọi endpoint bằng ID đoán được hoặc ID đã biết: vẫn phải kiểm tra quyền.
- Gọi endpoint export/download: cùng permission như API đọc.
- Gọi endpoint phụ như summary, count, history, events: không được lộ metadata của resource bị cấm.

## 6. Kiểm thử Search index và Search API

Backstage Search sử dụng collator để xác định nội dung được lập chỉ mục. Catalog collator mặc định index các entity trong Catalog; TechDocs collator index các tài liệu TechDocs tương ứng. Search backend có thể dùng nhiều search engine, và query API cung cấp kết quả theo filter/type. Xem [Search Concepts](https://backstage.io/docs/features/search/concepts/), [Collators](https://backstage.io/docs/features/search/collators/) và [Search API](https://backstage.io/docs/features/search/api/query/).

### Đừng nhầm filter collator với quyền theo user

Catalog collator có thể dùng filter để chỉ index một tập entity, ví dụ chỉ Component production. Đây là filter ở phạm vi lần indexing, không tự động trở thành ACL theo user. Nếu mọi user truy vấn cùng một index, filter toàn cục không thể phân biệt Alice và Bob.

Tương tự, entityTransformer của Catalog/TechDocs collator cho phép thay đổi document được index, nhưng không phải cơ chế phân quyền. Tài liệu Search ghi rõ authorization và location không thể sửa bằng entityTransformer. Vì vậy, không dùng cách xóa một field hoặc ẩn một result ở frontend để thay thế authorization. Xem [Search How-To Guides](https://backstage.io/docs/features/search/how-to-guides/).

### Những trường Search cần kiểm tra

Search document thường có:

- title: tên trang hoặc entity.
- text: nội dung dùng để tìm kiếm và có thể xuất hiện trong snippet.
- location: URL hoặc vị trí tài liệu.
- documentType: loại document.
- Các field tùy chỉnh như owner, namespace, team, classification hoặc tags.

Một document bị cấm vẫn có thể làm lộ thông tin dù UI không hiển thị kết quả đầy đủ. Kiểm tra cả:

- Title, snippet và text fragment.
- Location, URL và deep link.
- Result count, page cursor và filter option.
- Type facet, owner facet, tag và autocomplete.
- Highlight fragment, score/debug metadata và custom fields.

### Cấu hình collator không phải per-user authorization

Ví dụ filter Catalog collator theo lifecycle:

```yaml
search:
  collators:
    catalog:
      filter:
        kind: ['component', 'api']
        spec.lifecycle: production
```

Cấu hình này giảm tập dữ liệu được index ở mọi lần chạy collator. Nó không có nghĩa mỗi user chỉ thấy entity mà policy của họ cho phép. Nếu dữ liệu cần quyền theo từng user/team, cần một thiết kế authorization-aware ở tầng query/data source hoặc tách dữ liệu theo security boundary phù hợp.

### Thiết kế Search an toàn

Chọn chiến lược theo tính chất dữ liệu:

| Trường hợp | Chiến lược |
| --- | --- |
| Nội dung được phép public cho mọi user | Có thể index vào shared index sau khi loại bỏ secret và kiểm tra dữ liệu |
| Chỉ một tập entity được phép xuất hiện với tất cả user | Dùng collator filter toàn cục, kiểm thử tập dữ liệu trước khi index |
| Nội dung giới hạn theo team | Query cần áp dụng user/team authorization trước khi trả document; cân nhắc partition/index hoặc custom search API |
| Tài liệu có ACL từ SCM/document system | Đồng bộ ACL và identity đúng cách, hoặc không index nội dung restricted vào shared index |
| ACL thay đổi thường xuyên | Có cơ chế invalidation/reindex và chặn stale result trong thời gian chuyển tiếp |
| Không thể đảm bảo filter an toàn | Không đưa nội dung restricted vào Search index; yêu cầu user mở nguồn gốc qua API được bảo vệ |

Search backend API khai báo Bearer authentication, nhưng điều đó chỉ là lớp xác thực request. Hãy xác minh rõ cách Search backend trong phiên bản đang dùng thực thi quyền trên từng document. Không giả định Catalog permission tự động áp dụng cho TechDocs hoặc mọi custom collator. Xem [Search API Authentication](https://backstage.io/docs/features/search/api/search/).

## 7. Kiểm thử Search theo user

Tạo ít nhất hai user test có ownership khác nhau:

| User | Group | Dữ liệu được phép |
| --- | --- | --- |
| Alice | group:default/billing | Billing Component và Billing runbook |
| Bob | group:default/platform | Platform Component và Platform runbook |
| Admin | group:default/platform-admins | Theo policy admin đã cấu hình |
| Anonymous | Không có identity | Chỉ nội dung thực sự public nếu deployment hỗ trợ public access |

Với mỗi user, chạy cùng một tập query:

1. Query marker public.
2. Query marker thuộc team của user.
3. Query marker thuộc team khác.
4. Query title của tài liệu restricted.
5. Query nội dung restricted trong body/snippet.
6. Query với filter documentType, owner hoặc namespace.
7. Lấy trang tiếp theo bằng cursor.
8. Gọi Search API trực tiếp với token, bỏ qua frontend.

Ví dụ test Search API:

```ts
describe('Search result authorization', () => {
  it('does not return Billing content to a Platform user', async () => {
    const response = await fetch(
      searchApiUrl + '/query?term=BILLING_ONLY_MARKER',
      {
        headers: {
          Authorization: 'Bearer ' + platformUserToken,
        },
      },
    );

    expect(response.ok).toBe(true);
    const body = await response.text();
    expect(body).not.toContain('BILLING_ONLY_MARKER');
    expect(body).not.toContain('billing-runbook');
  });
});
```

Đường dẫn và query parameters phải được xác nhận theo OpenAPI/API version của Search backend đang cài. Test cần gọi endpoint thực tế, không chỉ mock Search frontend API.

### Kiểm tra index trước và sau khi thay đổi quyền

Search collators thường chạy theo lịch và rebuild index theo batch. Vì vậy cần kiểm tra:

- Sau khi quyền bị thu hồi, document có còn xuất hiện trong index cũ không?
- Khi reindex thất bại giữa chừng, index cũ có tiếp tục phục vụ dữ liệu đã bị thu hồi không?
- Khi chuyển alias/index, có khoảng thời gian hai phiên bản cùng tồn tại không?
- Khi owner hoặc group membership đổi, policy và Search index có cập nhật đồng bộ không?
- Cache kết quả Search có còn trả response trước khi quyền thay đổi không?

Nếu yêu cầu bảo mật cần thu hồi quyền gần như tức thời, không dựa duy nhất vào lịch reindex. Query layer phải kiểm tra quyền hiện tại hoặc có cơ chế chặn kết quả stale cho resource đã bị thu hồi.

## 8. Kiểm tra pagination, count và side-channel

Lọc kết quả sau khi lấy một trang có thể làm lộ dữ liệu qua số lượng và cursor. Ví dụ hệ thống query 20 records, trong đó 15 records bị cấm, rồi trả 5 records được phép nhưng vẫn trả totalItems: 200. Người dùng có thể suy ra số resource tồn tại ngoài phạm vi.

Test các trường hợp:

- totalItems chỉ phản ánh tập kết quả user được phép nhìn thấy.
- nextCursor không cho phép nhảy vào trang chứa record bị cấm.
- prevCursor không bỏ qua filter authorization.
- limit lớn không làm backend lấy toàn bộ dữ liệu rồi lọc ở frontend.
- Filter OR/AND/NOT không thể làm nới lỏng điều kiện quyền.
- Facet/count không đếm document restricted.
- Search suggestion/autocomplete không gợi ý tên resource bị cấm.
- Error response không tiết lộ tên bảng, resource ID, owner hoặc query nội bộ.

Backstage permission framework hỗ trợ conditional decisions để plugin chuyển điều kiện thành filter ở data source. Với API phân trang, đây là cách phù hợp hơn so với đọc toàn bộ records rồi gọi authorize từng record và tự xử lý pagination. Xem [Authorizing access to paginated data](https://backstage.io/docs/permissions/plugin-authors/04-authorizing-access-to-paginated-data/).

## 9. Cache, export, log và các đường rò rỉ gián tiếp

Một API có permission đúng vẫn có thể rò rỉ nếu response được cache không đúng scope hoặc dữ liệu bị ghi vào log.

| Vị trí | Rủi ro | Test cần có |
| --- | --- | --- |
| HTTP cache/CDN | Response của Alice được trả cho Bob | Cache key phải xét principal/authorization scope hoặc không cache dữ liệu nhạy cảm |
| Backend cache | Cache theo URL/query nhưng không theo user | Gọi cùng query bằng hai user và xác minh kết quả không trộn |
| Browser storage | Dữ liệu restricted còn trong local/session storage sau logout | Logout, đổi user và kiểm tra dữ liệu cũ không còn được render |
| Export CSV/JSON | Export endpoint bỏ qua permission của list API | Test download trực tiếp với user thiếu quyền |
| Logs | Body, token, snippet hoặc URL nhạy cảm được ghi vào log | Dùng marker giả lập và quét test log |
| Tracing/metrics | Attribute chứa token, document text hoặc resource detail | Kiểm tra trace/span labels và metric labels |
| Error message | Stack trace hoặc exception tiết lộ query và dữ liệu | Test lỗi upstream, permission service unavailable và invalid ID |
| Background job | Scheduled collator dùng service credentials rồi index dữ liệu vượt phạm vi | Kiểm tra data scope và quy tắc index |
| Attachment/static asset | URL tài liệu hoặc ảnh truy cập trực tiếp bỏ qua route UI | Gọi URL asset bằng anonymous/unauthorized identity |

### Cache phải tôn trọng security boundary

Nếu kết quả phụ thuộc user, team hoặc role, không dùng cache key chỉ gồm search term hoặc resource ID. Cần đưa security scope phù hợp vào cache key, hoặc chỉ cache dữ liệu đã được xác định là public. Khi group membership hoặc permission thay đổi, invalidation phải có hiệu lực trước khi trả dữ liệu cũ.

### Log và error response

Không log Bearer token, secret, document body hoặc nội dung TechDocs restricted. Có thể log request ID, permission name, decision result, principal reference đã được chuẩn hóa và resource type để phục vụ audit. Khi test, dùng marker giả lập để xác nhận log không chứa dữ liệu nhạy cảm.

## 10. Test permission policy và identity fixtures

Policy cần được kiểm thử riêng với một bộ identity fixture ổn định:

| Identity | User entity | Ownership refs | Kết quả mong đợi |
| --- | --- | --- | --- |
| Billing member | user:default/alice | group:default/billing | Allow Billing resource |
| Platform member | user:default/bob | group:default/platform | Deny Billing resource |
| Multi-team user | user:default/chris | Billing và Platform | Allow đúng phạm vi hai group |
| No group user | user:default/dana | Không có group | Deny resource yêu cầu ownership |
| Admin | user:default/admin | group:default/platform-admins | Allow theo policy admin |
| Anonymous | Không có user identity | Không có ownership refs | Deny resource private |

Kiểm tra thêm:

- Group membership thiếu, sai namespace hoặc stale.
- Entity owner dùng group reference không tồn tại.
- Owner field đổi từ group cũ sang group mới.
- User rời group nhưng token hoặc cache cũ còn tồn tại.
- Policy không nhận diện permission name hoặc resource type mới.
- Permission service unavailable: API phải fail closed với resource nhạy cảm.

Không để policy fallback sang allow khi không thể lấy identity/group membership hoặc không thể liên hệ permission service. Với dữ liệu public, có thể có policy allow rõ ràng; với dữ liệu restricted, lỗi đánh giá quyền phải dẫn tới từ chối an toàn.

## 11. Regression test cho custom plugin

Nếu plugin có dữ liệu riêng, hãy tạo permission và rule cho resource của plugin. Ví dụ Release plugin:

- release.record.read: đọc release record.
- release.record.create: tạo release record.
- release.record.update: cập nhật trạng thái.
- release.record.delete: xóa record.

Resource rule có thể đánh giá entityRef, owner group hoặc classification. Nếu dùng conditional permission, plugin phải chuyển condition thành query filter tương ứng và áp dụng trước pagination.

Test matrix tối thiểu:

| Action | Owner | Member cùng team | Team khác | Anonymous |
| --- | --- | --- | --- | --- |
| Read record | Allow | Allow theo policy | Deny | Deny |
| List records | Chỉ records được phép | Chỉ records được phép | Không có records restricted | Deny |
| Update status | Allow theo policy | Có thể deny | Deny | Deny |
| Delete record | Theo role được cấp | Deny mặc định | Deny | Deny |
| Export history | Chỉ dữ liệu được phép | Chỉ dữ liệu được phép | Deny | Deny |

Nếu policy thực tế khác bảng minh họa, cập nhật test expectation theo policy đã được phê duyệt. Không để quyền admin hoặc service account được ngầm suy rộng sang mọi user.

## 12. Cách tổ chức test suite

Nên chia test theo tầng để vừa chạy nhanh, vừa có bằng chứng kiểm tra end-to-end:

| Tầng | Đối tượng | Mục tiêu |
| --- | --- | --- |
| Unit test | Permission policy, rules, transformer, collator | Đúng decision và filter |
| Service test | Repository/data layer | Query không trả records ngoài filter |
| Backend integration test | Catalog/custom API routes | Token và permission được thực thi trên HTTP request |
| Search integration test | Collator, indexer, query API | Document restricted không được index/trả sai user |
| E2E test | Browser và backend cùng chạy | UI, direct route và API có cùng security behavior |
| Regression test | Bộ marker và identity fixtures | Không xuất hiện lại lỗi rò rỉ đã từng sửa |

### Ví dụ unit test permission rule

Đây là pseudo-test minh họa logic owner rule:

```ts
describe('isOwnedByAllowedGroup', () => {
  it('allows a resource owned by one of the user groups', () => {
    expect(
      isOwnedByAllowedGroup(
        { ownerRef: 'group:default/billing' },
        ['group:default/billing'],
      ),
    ).toBe(true);
  });

  it('denies a resource owned by another group', () => {
    expect(
      isOwnedByAllowedGroup(
        { ownerRef: 'group:default/billing' },
        ['group:default/platform'],
      ),
    ).toBe(false);
  });
});
```

Trong Backstage permission framework, custom rule thường có apply để đánh giá resource và toQuery để chuyển điều kiện sang filter của data source. Test cả hai đường để bảo đảm in-memory check và database query có cùng semantics. Xem [Defining Custom Permission Rules](https://backstage.io/docs/permissions/custom-rules/).

### Ví dụ test repository filter

```ts
it('applies the authorization filter before pagination', async () => {
  const result = await releaseStore.list({
    filter: { ownerRef: 'group:default/billing' },
    limit: 2,
  });

  expect(result.items).toHaveLength(2);
  expect(
    result.items.every(
      item => item.ownerRef === 'group:default/billing',
    ),
  ).toBe(true);
  expect(result.totalItems).toBe(3);
});
```

Fixture cần có records của nhiều owner và số lượng vượt limit, để test phát hiện implementation lọc sau pagination. Nếu filter chỉ chạy trên hai record cùng owner, lỗi thứ tự xử lý có thể không lộ ra.

## 13. Quy trình kiểm tra trước khi merge

Một pull request thay đổi permission policy, Catalog collator, TechDocs collator hoặc API route cần có các bước:

1. Xác định resource và dữ liệu bị ảnh hưởng.
2. Xác nhận policy và identity fixtures đại diện đúng user/group.
3. Chạy unit tests cho permission rule và condition transformer.
4. Chạy backend integration tests với anonymous, allowed và denied user.
5. Chạy Search integration test sau khi index fixture.
6. Gọi trực tiếp API bằng token của từng user, không chỉ kiểm tra UI.
7. Kiểm tra pagination, total count, filter, cursor và direct ID.
8. Quét response, search result và test logs bằng marker nhạy cảm giả lập.
9. Kiểm tra cache và index sau khi quyền bị thu hồi.
10. Chạy E2E smoke test trên môi trường gần production.

Trong CI, nên tách job nhanh (unit/type) và job integration (backend/search) để nhóm phát triển nhận feedback sớm. Các test security regression cần chạy bắt buộc trước merge nếu thay đổi ảnh hưởng đến authorization, collator, search query hoặc API response.

## 14. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| UI ẩn component nhưng API vẫn trả dữ liệu | Chỉ có frontend guard | Gọi endpoint trực tiếp bằng user token không có quyền |
| Anonymous đọc được entity | Endpoint chưa được bảo vệ hoặc policy allow-all | Kiểm tra permission integration và policy module đang chạy |
| List đã lọc nhưng direct lookup vẫn trả record | Lookup route không gọi cùng permission logic | Test UID, entity reference và các route phụ |
| Catalog đúng nhưng Search lộ nội dung | Collator index nội dung restricted hoặc Search query thiếu ACL filter | Kiểm tra document trong index và Search API response |
| Search filter không ngăn được dữ liệu team khác | Filter collator là global filter, không phải per-user policy | Kiểm tra query authorization theo identity |
| totalItems cao bất thường | Count được tính trước khi áp dụng permission filter | Áp dụng filter tại data source trước count/pagination |
| Quyền vừa thu hồi nhưng Search vẫn thấy kết quả | Index/cache chưa được cập nhật | Kiểm tra lịch collator, index alias, cache và revoke path |
| Bob nhận cache response của Alice | Cache key không bao gồm security scope | Test cùng query bằng nhiều user và tắt/shared-cache để đối chiếu |
| TechDocs link bị cấm nhưng asset mở trực tiếp | Static storage/public bucket không áp dụng cùng quyền | Gọi URL asset trực tiếp và kiểm tra storage access policy |
| Permission service lỗi nhưng API vẫn trả dữ liệu | Fail-open fallback | Mô phỏng timeout/unavailable và yêu cầu fail closed |
| Test chỉ pass trên mock | Mock bỏ qua middleware hoặc policy thật | Thêm backend integration test với permission backend |
| Log chứa marker restricted | Logging middleware ghi body/response hoặc exception | Quét test log và redact trường nhạy cảm |

## 15. Checklist nghiệm thu bảo mật Search và API

- [ ] Đã phân loại public, team-only, restricted và secret data.
- [ ] Đã xác định mọi source, collator, index, API và frontend consumer.
- [ ] Đã xác minh authentication và authorization được kiểm tra riêng.
- [ ] Không dựa vào frontend hide/filter để bảo vệ dữ liệu.
- [ ] Permission policy thực tế được cài và không còn allow-all ngoài chủ đích.
- [ ] Catalog entity read permission được kiểm thử với user được phép và bị từ chối.
- [ ] Custom API có permission theo resource và action.
- [ ] Direct lookup, list, full-text, export và route phụ áp dụng cùng phạm vi quyền.
- [ ] Conditional filter được áp dụng ở data source trước pagination và count.
- [ ] Search collator không index dữ liệu secret hoặc restricted ngoài phạm vi thiết kế.
- [ ] Search API được kiểm tra trực tiếp với nhiều identity.
- [ ] Title, snippet, text, location, facets, count và cursor không làm lộ dữ liệu.
- [ ] Index/cache được kiểm tra sau khi owner hoặc group membership thay đổi.
- [ ] Cache key và invalidation tôn trọng user/security scope.
- [ ] Log, trace, metrics và error response không chứa marker nhạy cảm.
- [ ] Static assets và TechDocs storage có quyền truy cập phù hợp.
- [ ] Permission service unavailable dẫn tới fail closed với resource private.
- [ ] Unit, integration, search regression và E2E tests pass.

## 16. Bài thực hành

**Bối cảnh:** Backstage portal có hai nhóm Billing và Platform. Catalog chứa Component metadata; TechDocs chứa runbook nội bộ; Search index cả Catalog và TechDocs. Một thay đổi gần đây làm Search result hiển thị title của Billing runbook cho user Platform, dù frontend entity page vẫn ẩn tab tài liệu.

**Yêu cầu:**

1. Tạo hai identity fixture Alice thuộc Billing và Bob thuộc Platform, cùng một admin fixture.
2. Tạo một Catalog Component và một TechDocs page cho mỗi team, mỗi fixture có marker riêng.
3. Xác định catalog.entity.read và permission custom cần có cho TechDocs/Release API trong app.
4. Kiểm tra permission policy đang chạy; loại bỏ allow-all nếu đó không phải chính sách production mong muốn.
5. Gọi trực tiếp Catalog API bằng Alice, Bob và anonymous; kiểm tra list, direct lookup, full-text, fields và pagination.
6. Chạy Catalog/TechDocs collator và kiểm tra Search index có document restricted hoặc marker secret không.
7. Gọi Search API trực tiếp bằng token của Alice và Bob; kiểm tra title, snippet, text, location, facets, count và cursor.
8. Thay đổi ownership của Billing entity và thu hồi quyền Alice; kiểm tra cache và index trong thời gian chuyển tiếp.
9. Tạo test cho direct TechDocs asset URL và export endpoint.
10. Mô phỏng permission service unavailable; xác nhận API private không fail-open.
11. Quét response và log bằng marker giả lập để xác nhận không có dữ liệu bị lộ.
12. Đưa test regression vào CI và ghi lại bằng chứng cho từng identity.

**Tiêu chí hoàn thành:** user chỉ đọc được dữ liệu theo policy; API trực tiếp không bypass quyền; Search không trả document restricted; pagination/count/facets không tiết lộ resource; quyền bị thu hồi có hiệu lực trong thời hạn thu hồi (revocation SLA) đã thống nhất; cache/log/asset không tạo đường rò rỉ phụ.

## 17. Câu hỏi tự kiểm tra

1. Authentication khác authorization ở điểm nào?
2. Vì sao Bearer token hợp lệ không chứng minh user được đọc mọi Search document?
3. Vì sao ẩn một component bằng RequirePermission chưa đủ bảo vệ API?
4. catalog.entity.read dùng để bảo vệ loại resource nào?
5. Vì sao cần test direct lookup bên cạnh list query?
6. Catalog collator filter có phải per-user authorization không?
7. Vì sao không nên lọc unauthorized records sau khi đã phân trang?
8. Search title, snippet, facet và totalItems có thể làm lộ thông tin như thế nào?
9. Khi group membership thay đổi, cần kiểm tra cache và Search index ra sao?
10. Vì sao permission service unavailable phải fail closed với resource private?

**Gợi ý:** authentication xác định caller, authorization xác định caller được làm gì; Bearer chỉ là xác thực; frontend guard có thể bị bỏ qua; catalog.entity.read bảo vệ đọc Catalog entity khi permission integration được bật; direct lookup là một đường API khác; collator filter là filter tập index toàn cục; filter trước pagination/count để không lộ số lượng; snippet/facet/title có thể tiết lộ nội dung; test stale index/cache sau revoke; lỗi permission service không được chuyển thành allow.

## Tài liệu tham khảo

- [Backstage – Permissions Overview](https://backstage.io/docs/permissions/overview/) — authentication, authorization và permission framework.
- [Backstage – Permission Concepts](https://backstage.io/docs/permissions/concepts/) — policy decision, enforcement, resource rules và conditional decisions.
- [Backstage – Getting Started with Permissions](https://backstage.io/docs/permissions/getting-started/) — policy, identity resolver và allow-all policy.
- [Backstage – Permissions Service](https://backstage.io/docs/backend-system/core-services/permissions/) — authorize và authorizeConditional trong backend plugin.
- [Backstage – Authorizing Access to Paginated Data](https://backstage.io/docs/permissions/plugin-authors/04-authorizing-access-to-paginated-data/) — lọc dữ liệu theo conditional decision ở data source.
- [Backstage – Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/) — entity query, fields, filtering, limit và cursor.
- [Backstage – catalogEntityReadPermission](https://backstage.io/api/stable/variables/_backstage_plugin-catalog-common.plugins_catalog-common_src_alpha.catalogEntityReadPermission.html) — permission đọc Catalog entity.
- [Backstage – Search Concepts](https://backstage.io/docs/features/search/concepts/) — documents, indices, collators, decorators và query context.
- [Backstage – Search Collators](https://backstage.io/docs/features/search/collators/) — Catalog/TechDocs collator, scheduling và filter.
- [Backstage – Search How-To Guides](https://backstage.io/docs/features/search/how-to-guides/) — custom Search API và entityTransformer.
- [Backstage – Search API Authentication](https://backstage.io/docs/features/search/api/search/) — Bearer authentication của Search backend.
- [Backstage – Search Query API](https://backstage.io/docs/features/search/api/query/) — endpoint truy vấn Search.

Backstage Search, Catalog và permission integration có thể khác nhau theo release và plugin version. Trước khi áp dụng, hãy xác minh backend app đang dùng policy nào, plugin nào đã tích hợp permission framework và Search query endpoint thực thi authorization ở đâu. Test trực tiếp API và search index trong môi trường gần production; không suy luận bảo mật chỉ từ giao diện.
