# Phân biệt user credentials và service credentials trong backend

> **Chương: Xác thực.** Trong **DEVOPS_BACKSTAGE**, backend nhận request từ lập trình viên đang dùng portal, backend plugin khác hoặc một tác vụ chạy theo lịch. Những request này không đại diện cho cùng một danh tính. Phân biệt **user credentials** và **service credentials** giúp plugin giữ đúng người khởi tạo, thực thi quyền phù hợp, gọi plugin khác an toàn và ghi audit có ý nghĩa.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt user principal và service principal trong mô hình credentials của Backstage.
2. Giải thích vai trò của `httpAuth`, `auth` và `userInfo` trong backend system.
3. Trích xuất credentials từ HTTP request và giới hạn loại principal được chấp nhận.
4. Chọn đúng danh tính khi plugin gọi Catalog hoặc plugin backend khác.
5. Phân biệt lời gọi thay mặt người dùng với tác vụ nền chạy bằng danh tính của plugin.
6. Không nhầm Backstage service credentials với token GitHub, GitLab, Kubernetes hoặc API key của hệ thống ngoài.
7. Thiết kế authorization, audit, logging và xử lý lỗi theo loại principal.
8. Tránh dùng service identity cho thao tác người dùng, cache token hoặc gọi `userInfo` với service credentials.

## 2. Credentials đại diện cho ai?

Backstage backend sử dụng credentials để xác định **principal** (chủ thể đang gọi). Hai loại quan trọng trong bài này là:

- **User credentials:** đại diện cho một người dùng đã được xác thực và ánh xạ thành danh tính Backstage.
- **Service credentials:** đại diện cho một backend plugin/service đang gọi một backend plugin khác.

Request từ trình duyệt sau khi người dùng đăng nhập thường đi vào backend với user credentials. Job chạy theo lịch không có người dùng trực tiếp khởi tạo; khi job gọi plugin khác, nó có thể dùng service credentials của plugin đang chạy job.

### 2.1 So sánh nhanh

| Thuộc tính | User credentials | Service credentials |
|---|---|---|
| Đại diện cho | Người dùng Backstage | Backend plugin/service |
| Ví dụ chủ thể | `user:default/alex` | Plugin `delivery` |
| Nguồn thường gặp | Sign-in flow và identity resolver | Auth service của backend |
| Ngữ cảnh sử dụng | Request do người dùng khởi tạo | Tác vụ nền hoặc lời gọi plugin-to-plugin |
| Dữ liệu nhận diện | User principal, user entity ref | Service principal, định danh service |
| Mục đích chính | Giữ ngữ cảnh người dùng xuyên request | Xác thực danh tính backend caller |
| Có thể gọi `userInfo`? | Có | Không |
| Có tự cấp quyền mọi hành động? | Không | Không |

Cả hai đều là credentials được Backstage xác minh. Khác biệt nằm ở **chủ thể được đại diện** và cách hệ thống áp dụng quyền cho chủ thể đó.

### 2.2 Phân biệt credentials với token của hệ thống ngoài

Không phải mọi chuỗi có tên token đều là Backstage credentials:

| Loại thông tin xác thực | Dùng để |
|---|---|
| Backstage user credentials | Xác định người dùng gọi backend |
| Backstage service credentials | Xác định plugin/service gọi backend |
| GitHub App token / GitHub PAT | Gọi GitHub API theo quyền của App hoặc account |
| GitLab access token | Gọi GitLab API |
| Kubernetes service account token | Gọi Kubernetes API |
| Database credential | Kết nối database |
| API key của CMDB/monitoring | Gọi API của hệ thống tương ứng |

Backstage service credentials không phải token đa năng để gửi tới GitHub hoặc Kubernetes. Khi backend gọi hệ thống ngoài, hãy dùng cơ chế credential mà hệ thống đó yêu cầu: SCM integration, service account, workload identity, OAuth delegation hoặc secret phù hợp.

## 3. Các core services xử lý credentials

Ở backend system mới, các core services thường được inject vào backend plugin:

- `coreServices.httpAuth`: trích xuất credentials đã được xác minh từ HTTP request.
- `coreServices.auth`: kiểm tra principal, tạo credentials và phát token cho lời gọi plugin-to-plugin.
- `coreServices.userInfo`: lấy thêm thông tin về user principal, ví dụ user entity ref và ownership entity refs.
- `coreServices.httpRouter`: đăng ký route và chính sách xác thực áp dụng cho route.

```mermaid
flowchart TD
  B["Browser / caller"] --> R["Backstage HTTP router"]
  R --> V["Framework xác minh request credentials"]
  V --> H["httpAuth.credentials(req)"]
  H --> P{"Principal type?"}
  P -->|"user"| U["User credentials"]
  P -->|"service"| S["Service credentials"]
  U --> UI["userInfo.getUserInfo()"]
  U --> AU["Authorization theo user + resource"]
  S --> SA["Authorization theo service identity"]
  UI --> APP["Plugin nghiệp vụ"]
  AU --> APP
  SA --> APP
  APP --> OUT["Response / lời gọi backend khác"]
```

Trong backend system hiện đại, framework kiểm tra credentials theo auth policy của HTTP router trước khi request tới handler. `httpAuth.credentials(req)` được gọi khi plugin cần **đọc, kiểm tra hoặc truyền tiếp** danh tính caller. Không cần gọi hàm này chỉ để xác nhận token hợp lệ nếu plugin không cần sử dụng credentials trong handler.

Mặc định, HTTP auth service chấp nhận user và service credentials, ngoại trừ limited-access credentials. Route có thể giới hạn loại principal bằng tùy chọn `allow`. Policy route cụ thể có thể được điều chỉnh qua `httpRouter`; vì vậy cần xem cấu hình route thay vì giả định mọi endpoint đều có cùng chính sách.

## 4. User credentials: giữ danh tính người khởi tạo

### 4.1 User principal hình thành như thế nào?

Người dùng đăng nhập bằng auth provider như GitHub, Google, Microsoft hoặc OIDC. Backstage auth backend xử lý sign-in và resolver ánh xạ danh tính từ provider sang một User entity ref trong Backstage, ví dụ:

```text
user:default/alex
```

Sau sign-in, request từ frontend có thể mang Backstage user credentials tới backend. Plugin không nên tự suy đoán người dùng từ email, header do trình duyệt gửi hoặc query parameter. Hãy dùng credentials đã được framework xác minh.

User credentials của Backstage không đồng nghĩa raw OAuth access token của GitHub/Google. Token truy cập dịch vụ ngoài có flow và scope riêng.

### 4.2 Chỉ chấp nhận request từ người dùng

Ví dụ một route chỉ phục vụ thao tác do người dùng thực hiện:

```ts
router.post('/deployments/preview', async (req, res) => {
  const userCredentials = await httpAuth.credentials(req, {
    allow: ['user'],
  });

  // TypeScript biết userCredentials là user principal.
  // Tiếp tục kiểm tra quyền với deployment/resource cụ thể.
  const result = await previewDeployment({
    caller: userCredentials,
    request: req.body,
  });

  res.status(200).json(result);
});
```

`allow: ['user']` làm hai việc:

1. Từ chối request chỉ có service credentials.
2. Giúp TypeScript biết credentials trả về là user principal.

Điều này hữu ích khi route cần thông tin người dùng, ví dụ yêu cầu phê duyệt, thay đổi owner hoặc thao tác deployment có trách nhiệm cá nhân. Việc chỉ chấp nhận user principal vẫn **chưa phải** authorization đầy đủ; plugin cần kiểm tra người dùng có quyền với tài nguyên và hành động đó không.

### 4.3 Lấy thông tin User và ownership

`userInfo` cung cấp thông tin được trích xuất từ user credentials:

```ts
const userCredentials = await httpAuth.credentials(req, {
  allow: ['user'],
});

const user = await userInfo.getUserInfo(userCredentials);

logger.info('Authenticated Backstage user', {
  userEntityRef: user.userEntityRef,
  ownershipEntityRefs: user.ownershipEntityRefs,
});
```

Thông tin thường hữu ích:

- `userEntityRef`: entity ref của người dùng.
- `ownershipEntityRefs`: các entity mà người dùng hoặc nhóm người dùng thuộc về sở hữu theo dữ liệu identity/ownership của Backstage.

Có thể dùng thông tin này làm đầu vào cho permission policy hoặc logic nghiệp vụ. Không nên tự kết luận rằng có ownership ref là được phép làm mọi hành động; quyền cần được đánh giá theo permission system và tài nguyên cụ thể.

`userInfo` chỉ làm việc với user principal. Nếu truyền service credentials, lời gọi không hợp lệ. Với endpoint chấp nhận cả hai loại credentials, phải kiểm tra principal trước khi gọi `userInfo`.

## 5. Service credentials: danh tính của backend plugin

### 5.1 Service principal là gì?

Service credentials đại diện cho một backend service/plugin trong Backstage. Ví dụ plugin `delivery` cần gọi Catalog để đọc entity trong một tác vụ nền. Không có người dùng trực tiếp ở request context đó; plugin có thể gọi bằng danh tính service của chính nó.

Service credentials phù hợp cho:

- Job chạy theo lịch.
- Tác vụ đồng bộ hoặc indexing do backend khởi tạo.
- Plugin-to-plugin call không có user request đứng phía trước.
- Một số webhook/service caller đã được xác thực theo cơ chế service phù hợp.

Service principal không phải một người dùng ẩn danh và cũng không đại diện cho mọi thành viên của một team. Nó xác định backend service nào đang gọi.

### 5.2 Lấy credentials của plugin hiện tại

Backend `auth` service có phương thức `getOwnServiceCredentials()`:

```ts
const serviceCredentials = await auth.getOwnServiceCredentials();
```

Credentials này có thể được dùng làm principal nguồn khi tạo request token tới plugin khác. Không tự tạo chuỗi bearer token hoặc tự ký JWT bằng code nghiệp vụ; dùng Auth service để tạo credentials đúng chuẩn.

### 5.3 Service-to-service token tới plugin đích

Ví dụ plugin `delivery` gọi Catalog bằng danh tính của chính plugin:

```ts
const serviceCredentials = await auth.getOwnServiceCredentials();

const { token } = await auth.getPluginRequestToken({
  onBehalfOf: serviceCredentials,
  targetPluginId: 'catalog',
});

const catalogBaseUrl = await discovery.getBaseUrl('catalog');

const response = await fetch(
  catalogBaseUrl + '/entities/by-name/component/default/payments-service',
  {
    headers: {
      Authorization: 'Bearer ' + token,
    },
  },
);

if (!response.ok) {
  throw new Error('Catalog request failed: HTTP ' + response.status);
}
```

Luồng này tạo token dành cho plugin đích `catalog`. Backend plugin dùng token đó trong header Authorization khi gọi API nội bộ.

Một số điểm cần nhớ:

- `targetPluginId` phải là ID của plugin đích.
- Dùng Discovery service để tìm base URL của plugin, tránh hardcode host/port.
- Token được tạo cho request cụ thể và cần được tạo ngay trước khi gọi.
- Không lưu token vào database, cache, file cấu hình hoặc log để dùng lại về sau.
- Plugin đích vẫn thực hiện kiểm tra authorization theo policy của nó.

### 5.4 Tác vụ nền không có HTTP request

Ví dụ một scheduler job định kỳ cần đọc Catalog để lập chỉ mục:

```ts
async function refreshIndex() {
  const serviceCredentials = await auth.getOwnServiceCredentials();

  const { token } = await auth.getPluginRequestToken({
    onBehalfOf: serviceCredentials,
    targetPluginId: 'catalog',
  });

  const catalogBaseUrl = await discovery.getBaseUrl('catalog');

  const response = await fetch(catalogBaseUrl + '/entities', {
    headers: {
      Authorization: 'Bearer ' + token,
    },
  });

  if (!response.ok) {
    throw new Error('Catalog request failed: HTTP ' + response.status);
  }

  const entities = await response.json();
  await updateSearchIndex(entities);
}
```

Ở đây plugin là chủ thể khởi tạo công việc. Dùng user credentials giả định sẽ sai vì không có người dùng nào yêu cầu job tại thời điểm chạy.

## 6. Lựa chọn danh tính khi plugin gọi plugin khác

Đây là quyết định quan trọng trong thiết kế backend: **lời gọi đang tiếp tục thực hiện yêu cầu của người dùng hay đang chạy công việc riêng của plugin?**

### 6.1 On behalf of user: giữ nguyên caller

Ví dụ người dùng mở trang Delivery, yêu cầu plugin `delivery` lấy dữ liệu từ Catalog. Plugin `delivery` nên truyền tiếp danh tính người dùng khi gọi Catalog:

```ts
router.get('/components/:name', async (req, res) => {
  const callerCredentials = await httpAuth.credentials(req);

  const { token } = await auth.getPluginRequestToken({
    onBehalfOf: callerCredentials,
    targetPluginId: 'catalog',
  });

  const catalogBaseUrl = await discovery.getBaseUrl('catalog');
  const entityName = encodeURIComponent(req.params.name);

  const response = await fetch(
    catalogBaseUrl + '/entities/by-name/component/default/' + entityName,
    {
      headers: {
        Authorization: 'Bearer ' + token,
      },
    },
  );

  if (!response.ok) {
    res.status(response.status).json({ error: 'CATALOG_REQUEST_FAILED' });
    return;
  }

  res.json(await response.json());
});
```

Lời gọi này giữ nguyên principal ban đầu trong chuỗi plugin-to-plugin. Nếu caller là user, plugin đích nhận ngữ cảnh user; nếu caller là service, ngữ cảnh service được giữ lại. Chỉ dùng cách này khi endpoint cho phép các loại caller đó.

### 6.2 On behalf of own service: plugin tự khởi tạo

Ví dụ job đồng bộ chạy mỗi giờ, không xuất phát từ request người dùng. Khi gọi Catalog, plugin dùng credentials của chính mình:

```ts
const { token } = await auth.getPluginRequestToken({
  onBehalfOf: await auth.getOwnServiceCredentials(),
  targetPluginId: 'catalog',
});
```

Đây là lựa chọn đúng cho tác vụ nền độc lập. Không dùng user credentials được lưu từ một request trước đó để chạy job về sau.

### 6.3 Bảng quyết định

| Tình huống | Principal phù hợp | Lý do |
|---|---|---|
| Người dùng xem entity qua plugin Delivery | User credentials của request | Giữ caller và quyền người dùng |
| Người dùng yêu cầu tạo deployment preview | User credentials | Ghi nhận người yêu cầu và kiểm tra quyền |
| Job định kỳ đồng bộ Catalog | Service credentials của plugin | Công việc do backend tự khởi tạo |
| Plugin A gọi plugin B theo request của user | User/service credentials lấy từ request | Giữ principal ban đầu |
| Plugin A chạy batch rồi gọi plugin B | Own service credentials | Không có user caller |
| GitHub action tạo repository | SCM credential/service account phù hợp | Backstage service token không phải GitHub token |

```mermaid
sequenceDiagram
  actor User as Người dùng
  participant FE as Frontend
  participant A as Plugin Delivery
  participant B as Catalog
  participant Job as Scheduler
  User->>FE: Xem Component
  FE->>A: Request với user credentials
  A->>A: httpAuth.credentials(req)
  A->>B: Request token onBehalfOf=user
  B-->>A: Catalog response theo caller context
  A-->>FE: Kết quả
  Job->>A: Chạy batch theo lịch
  A->>A: auth.getOwnServiceCredentials()
  A->>B: Request token onBehalfOf=service
  B-->>A: Catalog response theo service context
```

## 7. Endpoint chấp nhận user và service credentials

Một số endpoint cần phục vụ cả frontend user và backend service caller. Trong trường hợp đó, không nên giả định mọi credentials đều là user.

Ví dụ:

```ts
router.get('/status', async (req, res) => {
  const credentials = await httpAuth.credentials(req);

  if (auth.isPrincipal(credentials, 'user')) {
    const user = await userInfo.getUserInfo(credentials);

    res.json({
      callerType: 'user',
      userEntityRef: user.userEntityRef,
    });
    return;
  }

  if (auth.isPrincipal(credentials, 'service')) {
    res.json({
      callerType: 'service',
    });
    return;
  }

  res.status(401).json({ error: 'UNSUPPORTED_PRINCIPAL' });
});
```

`auth.isPrincipal` giúp kiểm tra và thu hẹp kiểu principal. Khi endpoint cho phép cả hai, cần xác định rõ mỗi loại được làm gì. Ví dụ user có thể xem trạng thái deployment của service mà họ có quyền truy cập, còn service caller chỉ được gọi endpoint health/integration đã định nghĩa.

Không nên mở rộng quyền service caller chỉ vì một số job nội bộ cần truy cập. Tạo policy theo plugin, action và tài nguyên thay vì một quy tắc “mọi service đều được phép”.

## 8. Authentication và authorization là hai bước riêng

Authentication trả lời: **caller là ai?** Authorization trả lời: **caller đó có được phép làm việc này không?**

Ví dụ:

- `httpAuth.credentials(req)` trích xuất credentials đã được xác minh.
- `auth.isPrincipal(credentials, 'user')` hoặc `'service'` xác định loại principal.
- `userInfo.getUserInfo(credentials)` lấy thông tin user principal.
- Permission framework hoặc policy nghiệp vụ quyết định quyền đọc/ghi tài nguyên.
- Plugin đích tiếp tục kiểm tra quyền khi nhận request service-to-service.

User credentials hợp lệ không đồng nghĩa người dùng có quyền deploy production. Service credentials hợp lệ cũng không đồng nghĩa plugin được phép truy cập mọi API của Catalog.

Một kiểm tra quyền nên xét ít nhất:

1. Principal là user hay service?
2. Principal cụ thể là ai?
3. Action nào đang được yêu cầu: read, create, update, delete, deploy?
4. Tài nguyên nào bị tác động: entity, repository, environment, cluster?
5. Permission policy có cho phép principal thực hiện action trên resource đó không?

Đừng chỉ dựa vào nút giao diện hoặc một giá trị `spec.owner` trong Catalog. Backend cần thực hiện authorization tại ranh giới API.

## 9. Phân biệt service credentials với credential của hệ thống ngoài

Một backend plugin có thể cần gọi cả plugin Backstage và dịch vụ ngoài. Hai luồng cần credentials khác nhau.

```mermaid
flowchart TD
  P["Backstage plugin"] -->|"Backstage request token"| CAT["Backstage Catalog plugin"]
  P -->|"GitHub App / PAT"| GH["GitHub API"]
  P -->|"Service account / workload identity"| K8S["Kubernetes API"]
  P -->|"API key / OAuth client"| CMDB["CMDB API"]
  P -->|"DB connection credentials"| DB["Database"]
```

| Đích gọi | Cơ chế phù hợp |
|---|---|
| Backstage plugin khác | `auth.getPluginRequestToken(...)` |
| GitHub/GitLab | SCM integration hoặc OAuth/delegated credentials phù hợp |
| Kubernetes | Service account hoặc workload identity được cấu hình cho cluster |
| CMDB | API credential/OAuth client của CMDB |
| Database | Database service và secret cấu hình tương ứng |

Không gửi Backstage plugin token đến GitHub hoặc Kubernetes trừ khi hệ thống đích được thiết kế để xác minh loại token đó. Tương tự, không đưa GitHub PAT vào header để gọi Catalog.

### 9.1 Khi cần gọi hệ thống ngoài thay mặt người dùng

Nếu nghiệp vụ yêu cầu thao tác GitHub dưới danh tính người dùng (ví dụ tạo pull request bằng quyền của chính người dùng), hãy dùng OAuth delegation/user token flow được SCM provider và frontend/backend integration hỗ trợ.

Nếu thao tác là tự động hóa của portal (ví dụ template tạo repository trong organization bằng service account), dùng credential dịch vụ được cấp đúng scope. Cần ghi lại ai khởi tạo task và credential nào thực hiện hành động; hai danh tính đó có thể khác nhau.

## 10. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Dùng `getOwnServiceCredentials()` cho request do user khởi tạo | Mất ngữ cảnh caller và có thể làm sai đánh giá permission/audit | Dùng credentials lấy từ request làm `onBehalfOf` |
| Dùng user credentials cho job chạy theo lịch | Job phụ thuộc vào session/token của người dùng và có thể hết hạn | Dùng own service credentials |
| Gọi `userInfo` với service principal | Lỗi vì service principal không phải user | Kiểm tra `auth.isPrincipal` hoặc chỉ cho phép user |
| Mọi endpoint đều chấp nhận cả hai principal | Service caller có thể vào API dành riêng cho user | Giới hạn `allow` và định nghĩa policy riêng |
| Tự parse JWT trong plugin | Dễ bỏ sót xác minh hoặc phụ thuộc cấu trúc token nội bộ | Dùng `httpAuth` và `auth` services |
| Cache token plugin-to-plugin | Token hết hạn hoặc sai ngữ cảnh quyền | Tạo token ngay trước request |
| Gửi Backstage service token tới SCM | Hệ thống ngoài không xác minh được token hoặc thiết kế trust sai | Dùng SCM integration/OAuth/service credential của SCM |
| Tin `spec.owner` là quyền truy cập | Người dùng có thể vượt quyền nếu backend không kiểm tra | Thực thi permission ở backend |
| Log toàn bộ credentials/header | Lộ token và danh tính nhạy cảm | Chỉ log principal type/ref và request ID khi cần |
| Chuyển mọi lỗi auth thành 500 | Khó phân biệt Unauthorized, Forbidden và lỗi upstream | Ánh xạ lỗi đúng và không lộ chi tiết bí mật |

## 11. Bài thực hành: xây dựng endpoint giữ đúng caller

### Bối cảnh

Plugin `delivery` cần cung cấp endpoint xem Component trong Catalog. Người dùng có thể gọi endpoint qua frontend; một scheduler job cũng cần đọc Catalog để cập nhật index.

### Phần A — User request

1. Inject `coreServices.httpAuth`, `coreServices.userInfo`, `coreServices.auth` và `coreServices.discovery`.
2. Tạo route `GET /components/:name`.
3. Trích xuất user credentials bằng `httpAuth.credentials(req, { allow: ['user'] })`.
4. Lấy `userEntityRef` và `ownershipEntityRefs` khi cần.
5. Tạo plugin request token với `onBehalfOf` là user credentials, `targetPluginId: 'catalog'`.
6. Dùng Discovery tìm Catalog base URL và gọi API entity.
7. Thực thi permission check trước khi trả dữ liệu nhạy cảm.

### Phần B — Background job

1. Tạo scheduler task chạy theo lịch.
2. Lấy `auth.getOwnServiceCredentials()`.
3. Tạo request token tới Catalog bằng service credentials.
4. Gọi API Catalog và cập nhật index.
5. Ghi log plugin ID, task ID, loại principal và kết quả; không ghi token.

### Phần C — Kiểm thử

| Test case | Kết quả mong đợi |
|---|---|
| User credentials gọi route user-only | Request được chấp nhận sau auth và permission check |
| Service credentials gọi route user-only | Bị từ chối |
| Service credentials gọi route cho phép service | Được xử lý theo service policy |
| User credentials được truyền tới Catalog | Catalog nhận ngữ cảnh user |
| Background job gọi Catalog | Catalog nhận service principal của plugin |
| Service principal gọi `userInfo` | Bị từ chối/không thực hiện |
| Token cũ được tái sử dụng sau thời gian dài | Thiết kế phải tránh trường hợp này; tạo token mới trước request |
| Backstage token gửi tới GitHub API | Không dùng cách này; phải dùng SCM credential |

### Tiêu chí hoàn thành

- Phân biệt rõ user principal và service principal.
- Endpoint chỉ nhận đúng loại caller mà nghiệp vụ yêu cầu.
- User request giữ nguyên caller khi gọi plugin khác.
- Background job dùng own service credentials.
- `userInfo` chỉ được gọi với user credentials.
- Plugin-to-plugin token được tạo ngay trước khi gọi và không lưu trữ.
- Authorization được kiểm tra ở backend.
- Credentials của SCM/Kubernetes/CMDB được tách khỏi Backstage credentials.

### Câu hỏi tự kiểm tra

1. User credentials và service credentials khác nhau ở principal nào?
2. Vì sao `httpAuth.credentials(req, { allow: ['user'] })` hữu ích cho endpoint dành cho người dùng?
3. `userInfo.getUserInfo()` có thể nhận service credentials không? Vì sao?
4. Khi một request của user đi qua hai backend plugin, vì sao nên dùng `onBehalfOf` với credentials từ request?
5. Khi nào dùng `auth.getOwnServiceCredentials()`?
6. Vì sao không nên lưu token trả về từ `getPluginRequestToken()` để dùng lại?
7. Backstage service credentials có thể dùng để gọi GitHub API không?
8. Vì sao authentication thành công chưa đủ để cho phép deploy?
9. Nếu endpoint chấp nhận cả user và service, cần phân nhánh authorization như thế nào?

## 12. Tài liệu tham khảo

- [Backstage — Authentication](https://backstage.io/docs/auth/)
- [Backstage — Auth Service](https://backstage.io/docs/backend-system/core-services/auth/)
- [Backstage — HTTP Auth Service](https://backstage.io/docs/backend-system/core-services/http-auth/)
- [Backstage — User Info Service](https://backstage.io/docs/backend-system/core-services/user-info/)
- [Backstage — HTTP Router Service](https://backstage.io/docs/backend-system/core-services/http-router/)
- [Backstage — Service-to-Service Auth](https://backstage.io/docs/auth/service-to-service-auth/)
- [Backstage — Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/)

> **Lưu ý phiên bản:** ví dụ dùng backend system mới và core services hiện hành. Các ứng dụng Backstage cũ có thể dùng API auth/identity khác; khi chuyển đổi, đối chiếu package và hướng dẫn migration của phiên bản đang chạy. Bài này tập trung vào phân biệt user credentials và service credentials trong backend; chưa thực hiện vòng Content QA chuyên môn.

