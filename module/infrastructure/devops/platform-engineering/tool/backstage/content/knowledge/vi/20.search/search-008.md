# Phối hợp permission framework để giới hạn nội dung được tìm thấy

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích cách Backstage Search lập chỉ mục và trả kết quả từ Catalog, TechDocs cùng các nguồn khác.
2. Phân biệt bộ lọc khi lập chỉ mục, bộ lọc truy vấn và authorization theo người dùng.
3. Mô tả vai trò của `DocumentCollatorFactory.visibilityPermission` và `IndexableDocument.authorization.resourceRef`.
4. Dùng `catalog.entity.read` cùng conditional permission để chỉ hiển thị entity do người dùng sở hữu.
5. Xây dựng policy theo owner, annotation hoặc quy tắc phân loại nội dung.
6. Gắn search document với Catalog entity để permission policy đánh giá quyền theo từng tài nguyên.
7. Kiểm thử kết quả tìm kiếm qua frontend và backend API, bao gồm các trường hợp truy cập trực tiếp.
8. Nhận biết giới hạn giữa việc ẩn search result và bảo vệ nội dung ở API hoặc storage.

> **Ngữ cảnh DEVOPS_BACKSTAGE:** Developer portal kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; đồng thời tích hợp công cụ DevOps, quản lý danh tính và triển khai an toàn. Search giúp developer tìm service, API, template và tài liệu. Permission framework bổ sung ngữ cảnh truy cập để kết quả phù hợp với danh tính và quyền của người đang tìm kiếm.

## 1. Search và Permission giải quyết hai việc khác nhau

Backstage Search lập chỉ mục nội dung từ nhiều nguồn. Search backend nhận tài liệu từ các collator, đưa chúng vào search engine rồi xử lý truy vấn của người dùng.

Các nguồn tích hợp phổ biến:

- **Software Catalog:** entity như Component, API, System, Group và Template.
- **TechDocs:** trang tài liệu Markdown đã được generate thành website tĩnh.
- **Các plugin khác:** nội dung từ nguồn nội bộ hoặc hệ thống bên ngoài thông qua custom collator.

Một luồng tìm kiếm khái quát:

```mermaid
flowchart TD
    CATALOG[Software Catalog] --> CC[Catalog collator]
    TECHDOCS[TechDocs] --> TC[TechDocs collator]
    CUSTOM[Internal content] --> XC[Custom collator]
    CC --> INDEX[Search index]
    TC --> INDEX
    XC --> INDEX
    USER[User query] --> AUTH[Permission framework]
    AUTH --> FILTER[Authorized search]
    INDEX --> FILTER
    FILTER --> RESULTS[Visible search results]
```

Search và Permission có trách nhiệm riêng:

- Search tìm các tài liệu phù hợp với từ khóa, loại kết quả và filter.
- Permission policy quyết định người dùng được đọc loại tài nguyên nào.
- Search backend thực thi quyết định đó khi trả kết quả.
- Frontend hiển thị danh sách kết quả đã được backend cho phép.

Một query đúng từ khóa không có nghĩa người dùng được đọc mọi tài liệu khớp query. Ngược lại, một tài liệu bị loại khỏi kết quả tìm kiếm vẫn có thể được truy cập qua URL hoặc API riêng nếu endpoint đó không thực thi authorization.

## 2. Phân biệt ba loại filter

Đây là điểm cần hiểu rõ trước khi cấu hình quyền tìm kiếm.

| Cơ chế | Thời điểm áp dụng | Mục đích | Có phải authorization? |
| --- | --- | --- | --- |
| Collator filter | Khi lập chỉ mục | Chọn tập entity hoặc tài liệu được đưa vào index | Không |
| Search query/filter | Khi người dùng tìm kiếm | Thu hẹp kết quả theo từ khóa, loại hoặc thuộc tính | Không |
| Permission decision | Khi backend xử lý truy vấn | Xác định tài liệu nào người dùng được phép thấy | Có |

### 2.1. Collator filter

Ví dụ chỉ lập chỉ mục Component production và API:

```yaml
search:
  collators:
    catalog:
      filter:
        kind: ['Component', 'API']
        spec.lifecycle: production
```

Filter này áp dụng cho tất cả người dùng và loại bỏ tài liệu khỏi tập index theo điều kiện cấu hình. Nó phù hợp khi tổ chức không muốn tìm kiếm một số loại entity, nhưng không thể thay thế quyền riêng tư theo user hoặc group.

### 2.2. Search query và UI filter

Người dùng có thể chọn loại kết quả như Catalog hoặc TechDocs, nhập từ khóa, hoặc dùng filter do frontend cung cấp. Những filter này chỉ thay đổi phạm vi truy vấn mà người dùng yêu cầu.

Không dựa vào filter trên giao diện để bảo vệ dữ liệu. Người dùng có thể gọi Search API trực tiếp hoặc tạo query khác bằng công cụ HTTP.

### 2.3. Permission theo người dùng

Permission framework có thể đưa ra quyết định khác nhau cho cùng một tài liệu tùy theo danh tính người truy cập. Ví dụ:

- Thành viên nhóm Payments được tìm thấy entity do nhóm Payments sở hữu.
- Thành viên nhóm Commerce được tìm thấy entity do nhóm Commerce sở hữu.
- Entity có annotation `company.com/visibility: public` được các user mà policy cho phép đọc nội dung public tìm thấy.

Đây là lớp cần dùng khi yêu cầu là giới hạn nội dung tìm được theo quyền.

## 3. Permission framework: policy, resource và condition

Permission framework tách hai trách nhiệm:

1. **Policy:** nhận permission request cùng thông tin user và trả quyết định.
2. **Plugin backend:** thực thi quyết định trên tài nguyên mà plugin quản lý.

Có hai nhóm permission:

- **Basic permission:** quyết định ALLOW hoặc DENY cho một hành động không gắn với một resource cụ thể.
- **Resource permission:** quyết định có thể phụ thuộc vào resource đang được đọc hoặc thay đổi. Policy có thể trả về conditional decision để plugin đánh giá từng resource.

Catalog định nghĩa `catalog.entity.read` là resource permission có resource type `catalog-entity`. Khi người dùng không được cấp quyền đọc entity, entity sẽ được xem như không tồn tại trong Catalog API và giao diện Catalog.

Catalog cung cấp các condition thường dùng:

| Condition | Mục đích |
| --- | --- |
| `isEntityOwner` | Kiểm tra user có phải owner của entity không |
| `hasAnnotation` | Kiểm tra annotation và giá trị của nó |
| `isEntityKind` | Kiểm tra kind của entity |
| `hasMetadata` | Kiểm tra metadata |
| `hasSpec` | Kiểm tra trường trong spec |
| `hasLabel` | Kiểm tra label |

Các condition có thể kết hợp bằng `allOf` hoặc `anyOf`. Ví dụ `allOf` yêu cầu mọi điều kiện cùng đúng; `anyOf` chỉ cần một điều kiện đúng.

## 4. Search document được liên kết với resource như thế nào?

Search hỗ trợ hai thuộc tính quan trọng ở collator và document.

### 4.1. visibilityPermission của collator

`DocumentCollatorFactory` có thuộc tính tùy chọn `visibilityPermission`. Permission này điều khiển khả năng nhìn thấy các resource gắn với tài liệu do collator tạo ra.

```ts
import { catalogEntityReadPermission } from '@backstage/plugin-catalog-common/alpha';

export class InternalRunbookCollator {
  public readonly type = 'internal-runbooks';

  public readonly visibilityPermission = catalogEntityReadPermission;

  // getCollator() trả về stream các search document
}
```

Nếu permission là resource permission, mỗi document cần chỉ ra resource mà permission sẽ kiểm tra.
Với Basic permission, quyết định áp dụng chung cho tập kết quả thuộc collator; với ResourcePermission, Search dùng resource reference của từng document để đánh giá quyền theo tài nguyên.

### 4.2. authorization.resourceRef của document

Một search document có thể gắn với entity reference:

```ts
import { stringifyEntityRef } from '@backstage/catalog-model';
import { IndexableDocument } from '@backstage/plugin-search-common';

const document: IndexableDocument = {
  title: 'Payment Service Runbook',
  text: 'Hướng dẫn vận hành và xử lý sự cố của Payment Service.',
  location: '/catalog/default/component/payment-service',
  authorization: {
    resourceRef: stringifyEntityRef(paymentServiceEntity),
  },
};
```

`resourceRef` phải trỏ đến đúng resource mà permission policy hiểu được. Trong ví dụ, document được bảo vệ bằng quyền đọc Catalog entity `component:default/payment-service`.

Với tài liệu được tạo từ một Catalog entity, dùng entity reference đầy đủ gồm kind, namespace và name. Với nội dung không thuộc Catalog, cần chọn permission và resource model phù hợp với plugin cung cấp nội dung.

### 4.3. Catalog collator đã tích hợp quyền đọc entity

Catalog collator mặc định dùng `catalogEntityReadPermission` làm `visibilityPermission` và gắn `authorization.resourceRef` của từng document với entity reference tương ứng.

Vì vậy, khi policy giới hạn `catalog.entity.read`, Search có thể áp dụng cùng quyết định đó cho kết quả Catalog. Người dùng không thấy một entity trong search nếu họ không được phép đọc entity đó.

Đối với custom collator, cần khai báo `visibilityPermission` và gắn `authorization.resourceRef` một cách nhất quán. Thiếu một trong hai phần có thể khiến search document không được kiểm tra theo resource policy mà bạn mong muốn.

## 5. Chuẩn bị permission backend và identity

Trước khi viết policy, cần có:

- Permission backend được đăng ký trong backend.
- Permission policy module được khởi tạo và sử dụng.
- `permission.enabled: true` trong cấu hình.
- Identity resolver cung cấp membership/ownership của user.
- Catalog và Search backend được đăng ký đúng plugin/module.

Ví dụ cấu hình:

```yaml
permission:
  enabled: true
```

Backend cần có Permission plugin và custom policy module. Với backend system mới, cấu trúc đăng ký thường có dạng:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-permission-backend'));
backend.add(
  import('@internal/backstage-plugin-permission-backend-module-custom'),
);

backend.start();
```

Tên package module ở trên là ví dụ. Dùng tên package thực tế được tạo trong repository của Backstage instance.

Identity resolver cần ánh xạ user đăng nhập sang entity User và Group tương ứng. Permission policy có thể lấy `ownershipEntityRefs` từ `UserInfoService`. Nếu user không có identity hoặc không có ownership claims, policy cần xử lý trường hợp đó rõ ràng.

## 6. Policy mẫu: chỉ tìm thấy Catalog entity do mình sở hữu

Giả sử DEVOPS_BACKSTAGE muốn giới hạn Catalog search results theo owner. User thuộc nhóm Payments chỉ nhìn thấy entity mà họ sở hữu; user thuộc nhóm Commerce nhìn thấy entity do Commerce sở hữu.

Ví dụ policy:

```ts
import { UserInfoService } from '@backstage/backend-plugin-api';
import {
  AuthorizeResult,
  isPermission,
  PolicyDecision,
} from '@backstage/plugin-permission-common';
import {
  catalogConditions,
  createCatalogConditionalDecision,
} from '@backstage/plugin-catalog-backend/alpha';
import { catalogEntityReadPermission } from '@backstage/plugin-catalog-common/alpha';
import {
  PermissionPolicy,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';

export class CatalogSearchPermissionPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    if (isPermission(request.permission, catalogEntityReadPermission)) {
      const ownershipRefs = user
        ? (await this.userInfo.getUserInfo(user.credentials))
            .ownershipEntityRefs
        : [];

      return createCatalogConditionalDecision(
        request.permission,
        catalogConditions.isEntityOwner({
          claims: ownershipRefs,
        }),
      );
    }

    return { result: AuthorizeResult.ALLOW };
  }
}
```

Điểm quan trọng:

- `isPermission` thu hẹp kiểu permission về đúng `catalogEntityReadPermission`.
- `UserInfoService` lấy ownership claims từ credentials của user.
- `catalogConditions.isEntityOwner` tạo condition dựa trên owner của entity.
- `createCatalogConditionalDecision` trả conditional decision để Catalog đánh giá từng entity.
- User không có ownership claim sẽ không khớp điều kiện owner.

Đây là policy mẫu tập trung vào quyền đọc Catalog để minh họa Search. Khi triển khai thực tế, cần hợp nhất với toàn bộ policy hiện hữu của tổ chức; không để nhánh ALLOW mặc định vô tình cấp quyền cho những permission khác mà tổ chức muốn giới hạn.

## 7. Policy nâng cao: cho phép nội dung public hoặc nội dung do nhóm sở hữu

Một quy tắc thường gặp là cho phép tất cả người dùng thấy entity được đánh dấu public, còn entity khác chỉ hiển thị với owner.

Ví dụ:

```ts
const ownershipRefs = user
  ? (await this.userInfo.getUserInfo(user.credentials)).ownershipEntityRefs
  : [];

return createCatalogConditionalDecision(
  request.permission,
  {
    anyOf: [
      catalogConditions.isEntityOwner({
        claims: ownershipRefs,
      }),
      catalogConditions.hasAnnotation({
        annotation: 'company.com/visibility',
        value: 'public',
      }),
    ],
  },
);
```

Entity public có thể khai báo:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: developer-portal
  annotations:
    company.com/visibility: public
spec:
  type: website
  lifecycle: production
  owner: group:platform-engineering
```

Entity nội bộ không cần annotation public và chỉ được phép đọc nếu user có ownership claim phù hợp.

Trước khi dùng annotation như một thuộc tính bảo mật, hãy kiểm soát ai được sửa descriptor và quy trình review thay đổi. Nếu bất kỳ contributor nào cũng có thể tự thêm `visibility: public`, điều kiện policy sẽ không bảo vệ được nội dung theo ý định của tổ chức.

## 8. Dùng permission cho custom search collator

Một plugin nội bộ có thể lập chỉ mục runbook, ADR hoặc tài liệu vận hành. Nếu nội dung gắn với Catalog entity, custom collator có thể sử dụng quyền đọc Catalog.

Ví dụ document:

```ts
import { stringifyEntityRef } from '@backstage/catalog-model';
import { IndexableDocument } from '@backstage/plugin-search-common';

const runbookDocument: IndexableDocument = {
  title: 'Payment Service Incident Runbook',
  text: 'Quy trình xử lý sự cố và khôi phục Payment Service.',
  location: '/catalog/default/component/payment-service',
  authorization: {
    resourceRef: stringifyEntityRef(paymentServiceEntity),
  },
};
```

Collator factory khai báo permission:

```ts
import { Readable } from 'node:stream';
import { catalogEntityReadPermission } from '@backstage/plugin-catalog-common/alpha';
import { DocumentCollatorFactory } from '@backstage/plugin-search-common';

export class RunbookCollatorFactory implements DocumentCollatorFactory {
  public readonly type = 'internal-runbooks';

  public readonly visibilityPermission = catalogEntityReadPermission;

  async getCollator(): Promise<Readable> {
    return Readable.from([runbookDocument]);
  }
}
```

Với cách này, policy owner của Catalog entity được dùng để lọc runbook gắn với entity đó. Nếu một document gắn với nhiều resource, hãy xác định rõ một resource đại diện hoặc thiết kế permission rule riêng; không gắn một reference không liên quan chỉ để vượt qua type check.

Nếu tài liệu có mô hình quyền riêng, hãy tạo permission/resource type tương ứng thay vì ép mọi loại nội dung vào `catalog.entity.read`. Ví dụ, tài liệu tuân thủ có thể cần quyền theo system, domain, classification hoặc group được phê duyệt.

## 9. TechDocs: giới hạn search result và quyền đọc tài liệu

TechDocs có collator riêng để lập chỉ mục trang tài liệu. Kiểu `TechDocsDocument` có trường authorization resource reference tùy chọn, có thể liên kết kết quả tài liệu với entity Catalog.

Để Search thực sự áp dụng quyền cho loại kết quả TechDocs, hãy xác nhận collator của phiên bản đang cài khai báo `visibilityPermission` tương ứng và document được gắn `authorization.resourceRef`. Trường authorization trên document là thông tin định danh resource; tự nó không tạo ra một permission check.

Điều này hữu ích để giới hạn search result theo quyền đọc entity. Tuy nhiên, phải phân biệt hai đường truy cập:

1. **Search API:** trả về danh sách kết quả. Search backend có thể lọc tài liệu theo `visibilityPermission` và `authorization.resourceRef`.
2. **TechDocs backend/storage:** phục vụ HTML, ảnh, CSS và các file tĩnh của site. Permission của Search không tự bảo vệ các endpoint hoặc URL storage này.

Backstage Threat Model mô tả TechDocs mặc định hiển thị cho người dùng Backstage và nêu việc giới hạn site có thể liên quan đến quyền xem Catalog. Điều này không tương đương với một permission độc lập cho nội dung tài liệu. Nếu yêu cầu là cho mọi người tìm thấy metadata Component nhưng chỉ một số nhóm được đọc runbook, cần xác minh cơ chế bảo vệ thực tế của phiên bản TechDocs đang triển khai. Không coi việc ẩn kết quả tìm kiếm hoặc ẩn tab frontend là kiểm soát truy cập đầy đủ.

Với tài liệu nhạy cảm:

- Đặt storage ở chế độ private; chỉ TechDocs backend được quyền đọc object.
- Không tạo URL public hoặc pre-signed URL tồn tại quá lâu cho tài liệu nội bộ.
- Kiểm tra endpoint TechDocs trực tiếp bằng user không có quyền.
- Nếu cần quyền đọc docs độc lập với Catalog metadata, dùng một lớp backend/proxy có authorization trước khi trả file, hoặc một giải pháp tài liệu có access control được hỗ trợ.
- Kiểm tra cả đường dẫn ảnh, file đính kèm và search index, không chỉ trang `index.html`.

Search permission giúp kết quả phù hợp với quyền. Nó không thay thế authorization tại nơi nội dung thực sự được phục vụ.

## 10. Lập chỉ mục, thay đổi policy và độ trễ

Search collator thu thập tài liệu theo lịch. Catalog và TechDocs collator có lịch chạy mặc định; có thể điều chỉnh theo tần suất thay đổi nội dung.

Một số nguyên tắc vận hành:

- Search index có thể chứa tài liệu mà user hiện tại không được phép thấy.
- Authorization được áp dụng khi truy vấn dựa trên permission policy và resource reference.
- Thay đổi owner hoặc annotation cần được cập nhật trong Catalog; collator sẽ làm mới search document theo lịch.
- Thay đổi policy có thể thay đổi kết quả hiển thị mà không cần build lại nội dung tài liệu, miễn là resource reference và permission metadata đã chính xác.
- Khi đổi collator type hoặc resource mapping, cần kiểm tra index cũ và lịch rebuild để tránh tài liệu còn sót.

Không dùng việc xóa document khỏi index làm biện pháp thay thế cho authorization theo user. Index cần được dùng chung, còn quyền đọc phải được đánh giá theo danh tính của request.

## 11. Kiểm thử permission và search

Kiểm thử phải đi qua backend API, không chỉ quan sát giao diện.

| Người dùng | Owner entity | Annotation | Kết quả mong muốn |
| --- | --- | --- | --- |
| Thành viên Payments | `group:default/payments` | Không có | Thấy entity Payments |
| Thành viên Commerce | `group:default/payments` | Không có | Không thấy entity Payments |
| Thành viên bất kỳ | `group:default/platform` | `public` | Thấy entity public |
| Anonymous | Không có | Không có | Không thấy entity nội bộ |
| Thành viên Payments | `group:default/payments` | Không có | Thấy runbook gắn với entity nếu collator dùng cùng resource permission |

Các bước kiểm thử:

1. Tạo ít nhất hai user thuộc hai Group khác nhau trong Catalog.
2. Tạo entity public và entity nội bộ có owner khác nhau.
3. Đảm bảo Catalog collator đã index entity.
4. Đăng nhập từng user và tìm cùng một từ khóa.
5. Gọi trực tiếp Search backend API với identity tương ứng và xác nhận kết quả.
6. Gọi Catalog API trực tiếp để kiểm tra entity bị từ chối có bị ẩn như mong đợi.
7. Gọi endpoint TechDocs và URL file tĩnh bằng user không có quyền.
8. Thử thay đổi owner, annotation và permission policy; xác nhận kết quả sau khi Catalog và Search refresh.
9. Kiểm tra log không ghi access token hoặc dữ liệu nhạy cảm.

### Ma trận kiểm thử âm

- User không thuộc owner group không được thấy entity private.
- User không có identity không được cấp ownership claim.
- Search API không trả document bị policy DENY.
- Thay filter UI hoặc gọi API trực tiếp không làm lộ document.
- Một document không có `authorization.resourceRef` không được mặc định xem là đã được bảo vệ bởi resource permission.
- Endpoint nội dung không được bảo vệ phải được xem là lỗi cần xử lý, ngay cả khi search result đã bị ẩn.

## 12. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Entity bị ẩn với cả owner | Identity resolver không trả ownership claims đúng | Kiểm tra User entity, Group membership và `UserInfoService` |
| Search vẫn trả entity private | Collator không khai báo `visibilityPermission` hoặc document thiếu `resourceRef` | Kiểm tra factory và authorization metadata |
| UI ẩn kết quả nhưng Search API vẫn trả | Chỉ lọc ở frontend | Thực thi permission ở backend và kiểm thử API trực tiếp |
| Tài liệu bị lọc nhầm | `resourceRef` trỏ sai entity hoặc namespace | Dùng entity reference đầy đủ và xác minh entity đích |
| Entity public vẫn không tìm thấy | Annotation không khớp điều kiện hoặc index chưa refresh | Kiểm tra annotation, policy condition và lịch collator |
| Policy owner không hoạt động | Group membership chưa được resolve | Kiểm tra identity resolver và quan hệ `memberOf` |
| Search index không có kết quả mới | Collator chưa chạy hoặc filter index loại tài liệu | Kiểm tra scheduler, log và collator filter |
| TechDocs search result bị ẩn nhưng URL docs vẫn mở | Search permission không bảo vệ TechDocs content endpoint | Bảo vệ backend/storage độc lập và kiểm thử trực tiếp |
| Policy thay đổi nhưng kết quả không đổi | Search document không mang resource reference phù hợp hoặc request đi qua backend chưa dùng policy mới | Kiểm tra collator, permission backend và deployment |
| Mọi loại nội dung bị chặn | Policy dùng DENY hoặc condition quá rộng | Thu hẹp permission cụ thể và rà soát các nhánh policy |

## 13. Bài thực hành: giới hạn search result theo ownership

**Bối cảnh:** DEVOPS_BACKSTAGE có hai nhóm `platform-engineering` và `payments`. Portal chứa metadata service, API và runbook. Nhóm muốn mọi người tìm được tài liệu public, còn tài liệu nội bộ chỉ hiển thị với owner.

**Nhiệm vụ:**

1. Bật Permission framework và đăng ký custom permission policy.
2. Xác nhận identity resolver ánh xạ user sang Group chính xác.
3. Tạo hai Component có owner khác nhau và một Component có annotation `company.com/visibility: public`.
4. Dùng policy `catalog.entity.read` với condition `isEntityOwner`.
5. Mở rộng policy bằng `anyOf` để cho phép entity public.
6. Kiểm tra Catalog collator có `visibilityPermission` và document có `authorization.resourceRef`.
7. Tạo custom collator cho runbook và gắn resource reference tới Component sở hữu.
8. Tìm cùng từ khóa bằng user Payments, user Platform và user không có quyền.
9. Gọi trực tiếp Search API để xác nhận backend lọc kết quả.
10. Gọi trực tiếp TechDocs endpoint và file asset để kiểm tra giới hạn quyền thực tế.
11. Ghi lại những nơi cần authorization bổ sung ngoài Search.
12. Đề xuất quy tắc owner, public annotation và classification dùng chung trong portal.

Mẫu ghi chép:

```markdown
# Search permission design

Permission:
- Name: ...
- Resource type: ...
- Collator type: ...
- visibilityPermission: ...

Resource mapping:
- Search document: ...
- authorization.resourceRef: ...
- Catalog entity: ...

Policy:
- User identity source: ...
- Ownership claims: ...
- Public condition: ...
- Default decision: ...

Validation:
- Owner search result: ...
- Non-owner search result: ...
- Public search result: ...
- Direct Search API result: ...
- Direct Catalog API result: ...
- Direct TechDocs URL result: ...

Security:
- Search index: ...
- TechDocs storage: ...
- Backend authorization: ...
- Audit/logging: ...
```

### Tiêu chí tự đánh giá

- Phân biệt đúng collator filter, query filter và authorization.
- Hiểu `visibilityPermission` và `authorization.resourceRef`.
- Policy dùng đúng ownership claims và Catalog conditions.
- Search backend lọc kết quả theo user.
- Kiểm thử trực tiếp Search API và Catalog API.
- Không coi frontend filter là security boundary.
- Phân biệt search result access với quyền đọc nội dung TechDocs.
- Có phương án bảo vệ endpoint và storage cho nội dung nhạy cảm.

## 14. Kết nối với các năng lực DEVOPS_BACKSTAGE

Permission-aware search là một phần trong trải nghiệm self-service của portal:

- **Software Catalog:** chỉ hiển thị entity theo quyền đọc và ownership.
- **Metadata sở hữu:** dùng Group membership để quyết định tài liệu nào xuất hiện với user.
- **TechDocs:** tìm runbook và tài liệu kiến trúc theo entity, đồng thời kiểm tra quyền đọc nội dung ở backend/storage.
- **API Catalog:** giúp developer khám phá API mà họ được phép đọc.
- **Software Templates:** giới hạn template hoặc tài liệu hướng dẫn theo nhóm được phép sử dụng.
- **DevOps integration:** kiểm soát kết quả tìm kiếm từ pipeline, deployment và tài liệu vận hành nội bộ.
- **Identity và governance:** thống nhất ownership, annotation classification và policy giữa các plugin.

Khi collator gắn mỗi tài liệu với resource phù hợp và backend thực thi policy tại thời điểm truy vấn, Search có thể dùng chung index nhưng vẫn trả kết quả theo danh tính người dùng. Với nội dung nhạy cảm, cần bảo vệ cả API và storage chứa nội dung gốc để quyền tìm kiếm và quyền đọc không bị tách rời.

## Tài liệu tham khảo

Tài liệu chính thức của Backstage:

- [Backstage Search](https://backstage.io/docs/features/search/): tổng quan Search, search engines và các nguồn nội dung.
- [Getting Started with Search](https://backstage.io/docs/features/search/getting-started/): cài Search frontend/backend và đăng ký collators.
- [Search Collators](https://backstage.io/docs/features/search/collators/): Catalog/TechDocs collators, filter và lịch indexing.
- [DocumentCollatorFactory API](https://backstage.io/api/next/interfaces/_backstage_plugin-search-common.DocumentCollatorFactory.html): `visibilityPermission` của collator.
- [Permission Concepts](https://backstage.io/docs/permissions/concepts/): policy, resource, rule và conditional decision.
- [Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/): `catalogConditions`, `createCatalogConditionalDecision` và `UserInfoService`.
- [Catalog Permissions](https://backstage.io/api/stable/variables/_backstage_plugin-catalog-common.plugins_catalog-common_src_alpha.catalogEntityReadPermission.html): `catalog.entity.read` và hành vi ẩn entity khi bị từ chối.
- [TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/): cách TechDocs Reader lấy file từ backend/storage và lưu ý về bảo vệ storage.
- [TechDocs access-control discussion](https://github.com/backstage/backstage/issues/34211): thảo luận về nhu cầu permission riêng cho nội dung TechDocs.
