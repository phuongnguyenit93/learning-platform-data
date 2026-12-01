# Xử lý trạng thái tải, rỗng, lỗi và từ chối quyền

## 1. Mục tiêu và bối cảnh

Frontend plugin của Backstage thường hiển thị dữ liệu lấy từ Software Catalog, TechDocs, CI/CD, Kubernetes, Git provider hoặc API riêng của tổ chức. Dữ liệu có thể chưa tải xong, không tồn tại, rỗng hợp lệ, lỗi do mạng, hoặc bị từ chối vì người dùng không có quyền. Mỗi trường hợp cần cách trình bày và hành động tiếp theo khác nhau.

Nếu plugin chỉ có hai trạng thái “có dữ liệu” và “không có dữ liệu”, người dùng sẽ khó phân biệt:

- Hệ thống vẫn đang tải.
- Service chưa có bản ghi nào.
- Bộ lọc hiện tại không tìm thấy kết quả.
- Request thất bại do backend hoặc upstream.
- Người dùng chưa đăng nhập hoặc không được phép xem.
- Dữ liệu cũ vẫn đang hiển thị trong lúc refresh.

Những trạng thái này ảnh hưởng trực tiếp tới khả năng vận hành. Ví dụ, trang deployment trống có thể bị hiểu nhầm là không có deployment, trong khi thực tế request trả 403. Một spinner chạy vô hạn có thể che lỗi 401. Nút retry không giải quyết được trường hợp người dùng chưa được cấp quyền.

Bài học thuộc chương **Plugin frontend** của module DEVOPS_BACKSTAGE, tập trung vào cách thiết kế trạng thái giao diện khi plugin tải và trình bày dữ liệu. Sau bài học, bạn có thể:

1. Mô hình hóa trạng thái request thành các nhánh loading, success, empty, error và denied.
2. Phân biệt trạng thái tải dữ liệu với trạng thái kiểm tra permission.
3. Hiển thị loading, empty state, error state và access-denied state phù hợp.
4. Xử lý retry, refresh, timeout, stale data và request bị hủy.
5. Dùng Utility API và permission hooks của Backstage đúng mục đích.
6. Kiểm thử các nhánh UI bằng API mocks và React Testing Library.

## 2. Mô hình trạng thái giao diện

### 2.1. Các trạng thái cần phân biệt

Một data view tối thiểu cần các trạng thái sau:

| Trạng thái | Ý nghĩa | Giao diện phù hợp |
| --- | --- | --- |
| `loading` | Request đầu tiên chưa hoàn tất | Skeleton hoặc progress kèm ngữ cảnh |
| `success` | Có dữ liệu để hiển thị | Bảng, danh sách, card hoặc biểu đồ |
| `empty` | Request thành công nhưng tập dữ liệu rỗng | Empty state giải thích và gợi ý bước tiếp theo |
| `error` | Request thất bại vì mạng, backend, upstream hoặc dữ liệu không hợp lệ | Thông báo lỗi và hành động retry phù hợp |
| `denied` | Người dùng đã được xác định nhưng không có quyền truy cập | Access-denied state, hướng dẫn xin quyền hoặc liên hệ owner |
| `notFound` | Resource được yêu cầu không tồn tại hoặc không còn khả dụng | Thông báo resource không tìm thấy, liên kết quay lại |

`denied` thường được phát hiện từ permission check hoặc HTTP 403; `notFound` thường tương ứng HTTP 404. Tuy nhiên, backend có thể cố ý trả 404 thay cho 403 để không tiết lộ resource có tồn tại hay không. Frontend phải tuân theo contract của backend thay vì tự suy diễn.

### 2.2. State machine cho request

Luồng thông thường:

```mermaid
stateDiagram-v2
    [*] --> loading
    loading --> success: Có dữ liệu
    loading --> empty: Thành công, không có bản ghi
    loading --> denied: Không được phép
    loading --> notFound: Không tìm thấy resource
    loading --> error: Request thất bại
    success --> loading: Refresh toàn bộ
    success --> refreshing: Refresh nền
    refreshing --> success: Nhận dữ liệu mới
    refreshing --> error: Refresh lỗi, giữ dữ liệu cũ
    empty --> loading: Thay filter hoặc refresh
    error --> loading: Retry
    denied --> loading: Quyền thay đổi hoặc user thử lại
    notFound --> loading: Resource được tạo lại hoặc đổi target
```

State machine cần phân biệt lần tải đầu với refresh nền. Khi đã có dữ liệu, một lần refresh không nhất thiết phải xóa toàn bộ nội dung và hiển thị màn hình trắng. Có thể giữ dữ liệu cũ, hiển thị progress nhỏ và thông báo thời điểm cập nhật.

### 2.3. Phân biệt empty với error

Empty là kết quả hợp lệ của một request thành công. Ví dụ:

- Component chưa có deployment history.
- User chưa tạo template task nào.
- Bộ lọc không khớp bản ghi.
- Catalog query trả về danh sách rỗng.

Error là khi plugin không lấy được kết quả đáng tin cậy. Ví dụ:

- Network offline hoặc request timeout.
- Backend trả 500 hoặc upstream trả 503.
- Token hết hạn.
- Response không đúng schema mong đợi.

Không chuyển mọi lỗi thành `[]`. Nếu API lỗi rồi frontend coi như danh sách rỗng, người dùng sẽ nhận thông tin sai rằng không có resource.

### 2.4. Phân biệt empty dataset và empty filter result

Hai trường hợp này cũng nên có thông điệp riêng:

- **Chưa có dữ liệu:** “Service chưa có deployment nào.” Có thể gợi ý cách tạo deployment nếu user có quyền.
- **Không có kết quả theo bộ lọc:** “Không có deployment phù hợp với bộ lọc hiện tại.” Có thể cung cấp nút xóa filter.

Không hiển thị nút “Create” nếu người dùng không có quyền tạo resource. Empty state không phải lý do để bỏ qua authorization.

## 3. Tách trạng thái tải dữ liệu và trạng thái permission

### 3.1. Permission loading không phải data loading

Plugin có thể cần hỏi Permission Framework trước khi tải dữ liệu hoặc hiển thị action. Hai request này có vòng đời riêng:

1. Kiểm tra permission đang được xử lý.
2. Nếu permission được cho phép, bắt đầu tải dữ liệu.
3. Nếu permission bị từ chối, hiển thị access-denied state.
4. Nếu permission service lỗi, thể hiện trạng thái không xác định hoặc lỗi kiểm tra quyền theo policy của ứng dụng.

Không dùng một spinner chung cho cả permission và data nếu điều đó khiến người dùng không biết plugin đang chờ bước nào. Với thao tác nhạy cảm, không tải dữ liệu trước khi biết user được phép xem resource.

### 3.2. Dùng usePermission

`usePermission` từ `@backstage/plugin-permission-react` trả về trạng thái bất đồng bộ gồm `loading` và `allowed`. Với resource permission, truyền `resourceRef` để policy có thể đánh giá đúng resource:

```tsx
import { usePermission } from '@backstage/plugin-permission-react';
import { deploymentReadPermission } from '../permissions';

export function DeploymentCard({ entityRef }: { entityRef: string }) {
  const {
    loading: permissionLoading,
    allowed,
    error: permissionError,
  } = usePermission({
    permission: deploymentReadPermission,
    resourceRef: entityRef,
  });

  if (permissionLoading) {
    return <DeploymentPermissionLoading />;
  }

  if (permissionError) {
    return <PermissionCheckFailed />;
  }

  if (!allowed) {
    return <DeploymentAccessDenied />;
  }

  return <DeploymentData entityRef={entityRef} />;
}
```

`deploymentReadPermission` là resource permission do plugin khai báo. `entityRef` phải là định danh entity đã được xác định, ví dụ `component:default/payment-api`. Khi `resourceRef` chưa có, `allowed` luôn là false; vì vậy cần chờ resource reference sẵn sàng trước khi kết luận bị từ chối.

`usePermission` sử dụng stale-while-revalidate để giảm nhấp nháy UI khi quyết định quyền được cập nhật. Dù vậy, backend vẫn phải enforce permission trên mọi route bảo vệ dữ liệu hoặc mutation. Kiểm tra ở frontend chỉ giúp ẩn/disable thành phần và báo sớm cho người dùng.

### 3.3. Dùng RequirePermission cho vùng UI

Nếu một khu vực chỉ dành cho user có permission, có thể dùng `RequirePermission`:

```tsx
import { RequirePermission } from '@backstage/plugin-permission-react';
import { deploymentRestartPermission } from '../permissions';

export function DeploymentActions({ entityRef }: { entityRef: string }) {
  return (
    <RequirePermission
      permission={deploymentRestartPermission}
      resourceRef={entityRef}
      errorPage={<DeploymentActionAccessDenied />}
    >
      <RestartDeploymentButton entityRef={entityRef} />
    </RequirePermission>
  );
}
```

Với thao tác quan trọng, có thể dùng `usePermission` để disable nút và giải thích lý do; dùng `RequirePermission` khi toàn bộ vùng UI nên được ẩn với user không có quyền. Cả hai chỉ là lớp UX. Backend route/action vẫn phải kiểm tra quyền.

### 3.4. Khi permission service gặp lỗi

Không được coi lỗi khi gọi Permission Framework là `allowed: true`. Khi chưa xác minh được quyền, hãy giữ trạng thái không cho phép thực hiện action. UI có thể:

- Hiển thị “Không thể xác minh quyền lúc này”.
- Cho phép tải lại permission state bằng cơ chế phù hợp của plugin hoặc tải lại trang.
- Giữ action disabled cho tới khi có kết quả hợp lệ.
- Báo lỗi qua Error API nếu đây là lỗi bất thường cần theo dõi.

Đừng gộp “bị từ chối” và “không thể kiểm tra quyền” thành cùng một thông điệp nếu người dùng cần biết có thể xin quyền hay cần thử lại sau.

## 4. Loading state

### 4.1. Dùng skeleton cho lần tải đầu

Skeleton phù hợp khi người dùng biết loại nội dung sắp xuất hiện, ví dụ:

- Placeholder cho hàng trong bảng deployment.
- Khung card health.
- Placeholder cho biểu đồ metric.

Progress indicator phù hợp cho thao tác ngắn, ít cấu trúc hoặc khi nội dung không có bố cục cố định. Dùng spinner toàn trang cho request nhỏ có thể khiến UI mất ổn định và làm người dùng nghĩ ứng dụng bị treo.

### 4.2. Hiển thị ngữ cảnh tải

Thông báo loading nên mô tả dữ liệu đang được tải:

- “Đang tải deployment history…”
- “Đang kiểm tra quyền xem logs…”
- “Đang cập nhật trạng thái pipeline…”

Nếu request có thể kéo dài, hiển thị trạng thái chờ có ý nghĩa và không để progress animation chạy vô hạn mà không có thông tin. Có thể cung cấp nút hủy nếu thao tác cho phép.

### 4.3. Refresh nền và stale data

Khi đã có dữ liệu, refresh nền nên giữ nội dung hiện tại:

```tsx
type DataView<T> =
  | { status: 'loading' }
  | { status: 'empty'; updatedAt: number }
  | { status: 'success'; data: T; updatedAt: number }
  | { status: 'error'; error: Error; previousData?: T };

// Khi refresh, giữ previousData và hiển thị progress nhỏ.
// Chỉ thay nội dung khi nhận được response mới hợp lệ.
```

Nếu refresh lỗi nhưng có `previousData`, có thể tiếp tục hiển thị dữ liệu cũ kèm nhãn “Không thể cập nhật; dữ liệu lần cuối lúc …”. Không gắn màu xanh hoặc nhãn healthy cho dữ liệu đã quá hạn. Với màn hình ra quyết định production, cần hiển thị rõ độ mới của dữ liệu.

## 5. Empty state

### 5.1. Empty state phải giải thích nguyên nhân

Một empty state tốt trả lời:

1. Hiện tại có gì? Không có deployment, task, alert hay tài liệu nào?
2. Vì sao danh sách trống? Chưa tạo, chưa ingest, hay filter không khớp?
3. Người dùng có thể làm gì tiếp theo?

Ví dụ:

```text
Chưa có deployment nào
Service này chưa ghi nhận lần triển khai nào trong môi trường staging.
Khi có release đầu tiên, lịch sử triển khai sẽ xuất hiện ở đây.
```

### 5.2. Empty state có hành động

Nếu có hành động tiếp theo:

- Nút “Tạo tài liệu” khi user có permission tạo tài liệu.
- Nút “Xóa bộ lọc” khi filter không có kết quả.
- Liên kết tới hướng dẫn onboarding khi service chưa có metadata.
- Liên kết tới owner khi dữ liệu phải do nhóm khác cung cấp.

Nếu user không có quyền, không trình bày CTA như thể họ có thể thực hiện. Có thể thay bằng hướng dẫn liên hệ owner hoặc yêu cầu access.

### 5.3. Empty response và lỗi cấu hình

Một API trả danh sách rỗng có thể là hợp lệ, nhưng nếu plugin mong đợi ít nhất một cấu hình bắt buộc thì đó có thể là lỗi cấu hình. Ví dụ API trả 200 với `items: []` vì service chưa đăng ký pipeline; giao diện nên nói “Chưa kết nối pipeline” nếu contract có trạng thái này, thay vì chỉ hiển thị “Không có dữ liệu”.

Hãy phân biệt:

- Dữ liệu nghiệp vụ rỗng.
- Chưa cấu hình integration.
- Không tìm thấy entity.
- User không được phép xem.
- Backend trả response không đúng contract.

## 6. Error state và phân loại lỗi

### 6.1. Nhóm lỗi thường gặp

| Lỗi | Ý nghĩa | Hướng xử lý UI |
| --- | --- | --- |
| 400 / `InputError` | Input không hợp lệ | Hiển thị field/parameter cần sửa |
| 401 / `AuthenticationError` | Chưa đăng nhập hoặc credential hết hạn | Hướng dẫn đăng nhập lại hoặc kết nối provider |
| 403 / `NotAllowedError` | Không có quyền | Access denied; không retry vô ích |
| 404 / `NotFoundError` | Resource không tồn tại hoặc bị che giấu | Báo không tìm thấy, quay lại Catalog |
| 409 / `ConflictError` | Trạng thái resource xung đột | Làm mới dữ liệu và yêu cầu người dùng xem lại |
| 429 | Rate limit | Tôn trọng `Retry-After`, retry có backoff |
| 5xx / `ServiceUnavailableError` | Backend/upstream tạm thời lỗi | Retry có giới hạn, hiển thị trạng thái dịch vụ |
| Network/timeout | Không nhận được response | Kiểm tra kết nối, cho retry |
| Parse/schema error | Response không đúng định dạng mong đợi | Báo lỗi tải dữ liệu, ghi nhận lỗi kỹ thuật |

Không đưa raw stack trace, upstream HTML error page hoặc credential vào UI. Thông báo người dùng nên ngắn, còn log kỹ thuật cần có error type, request/correlation ID và plugin context.

### 6.2. Dùng ResponseError để nhận diện HTTP failure

Backstage package `@backstage/errors` cung cấp `ResponseError.fromResponse` để chuyển HTTP response không thành công thành lỗi có `statusCode`, `statusText`, `body` và `cause`:

```tsx
import { ResponseError } from '@backstage/errors';

async function loadDeployments(url: string): Promise<Deployment[]> {
  const response = await fetch(url);

  if (!response.ok) {
    throw await ResponseError.fromResponse(response);
  }

  return (await response.json()) as Deployment[];
}
```

Hàm này tiêu thụ response body để parse lỗi. Vì vậy, hãy kiểm tra `response.ok` trước khi gọi. Nếu backend trả lỗi theo Backstage ErrorResponse format, `cause` có thể được nhận diện bằng các guard như `NotAllowedError.is(error.cause)` hoặc `NotFoundError.is(error.cause)`.

### 6.3. Không coi mọi 403 là lỗi hệ thống

403 thường là permission denial và cần thông điệp riêng. Không nên hiển thị “Server đang gặp sự cố” hoặc nút retry chung. Nếu người dùng cần quyền:

- Nêu resource bị giới hạn nếu policy cho phép tiết lộ tên resource.
- Cho biết nhóm owner hoặc đường dẫn xin quyền.
- Không lộ dữ liệu đã bị chặn trong message, URL hoặc log frontend.

Nếu 403 xuất hiện sau khi `usePermission` đã trả allowed, quyền có thể đã bị thu hồi giữa hai request hoặc backend policy khác với frontend policy. Hãy coi backend là nguồn quyết định cuối cùng và cập nhật UI sang denied.

### 6.4. Phân biệt 401 và 403

- 401: caller chưa được xác thực hợp lệ; có thể cần sign in hoặc refresh credential.
- 403: caller đã được xác thực nhưng không được phép thực hiện operation.

Nếu hệ thống cố ý trả 404 để che resource, frontend phải hiển thị theo contract đó và không suy luận rằng resource chắc chắn không tồn tại.

### 6.5. Lỗi khi tải nền

Khi một tác vụ nền thất bại nhưng nội dung chính vẫn hiển thị, có thể:

- Giữ nội dung hiện tại.
- Hiển thị inline message hoặc toast ngắn.
- Ghi nhận lỗi qua Error API nếu cần quan sát.
- Cho retry riêng tác vụ nền.

Backstage Error API phù hợp để báo các lỗi bất đồng bộ cần app xử lý/thu thập. Nếu lỗi có thể giải thích ngay tại form hoặc panel, ưu tiên inline feedback; có thể gửi Error API ở chế độ hidden để phục vụ telemetry khi cần.

## 7. Tải dữ liệu qua Utility API của Backstage

### 7.1. Dùng API ref thay vì tự cấu hình endpoint rải rác

Backstage Utility APIs cung cấp các khả năng dùng chung như:

- Discovery: tìm base URL của backend plugin.
- Fetch: gửi request và tích hợp cơ chế xác thực của Backstage.
- Identity: đọc danh tính user đang đăng nhập.
- Error: báo lỗi bất đồng bộ cho app và hệ thống thu thập lỗi.
- Permission: kiểm tra quyền thông qua Permission Framework.

Trong frontend system mới, các API lõi được nhóm trong `coreApis` từ `@backstage/frontend-plugin-api`. `useApi` lấy implementation đã đăng ký theo API ref:

```tsx
import { coreApis, useApi } from '@backstage/frontend-plugin-api';

export function PluginHeader() {
  const configApi = useApi(coreApis.config);
  const title = configApi.getString('app.title');

  return <h2>{title}</h2>;
}
```

`useApi` lấy Utility API, không tự quản lý trạng thái request dữ liệu của plugin. Request vẫn cần được điều khiển bằng state/hook riêng hoặc data-fetching library. Nếu API ref chưa được đăng ký, `useApi` có thể throw; hãy xử lý đây như lỗi wiring/configuration qua Error Boundary.

### 7.2. Dùng Discovery API và Fetch API

Ví dụ component tải danh sách deployment từ backend plugin có ID `deployments`:

```tsx
import { useEffect, useState } from 'react';
import { coreApis, useApi } from '@backstage/frontend-plugin-api';
import { ResponseError, toError } from '@backstage/errors';

type Deployment = {
  id: string;
  service: string;
  environment: string;
  status: string;
};

type ViewState =
  | { kind: 'loading' }
  | { kind: 'empty' }
  | { kind: 'success'; items: Deployment[] }
  | { kind: 'denied' }
  | { kind: 'notFound' }
  | { kind: 'error'; error: Error };

export function DeploymentList({ entityRef }: { entityRef: string }) {
  const discoveryApi = useApi(coreApis.discovery);
  const fetchApi = useApi(coreApis.fetch);
  const errorApi = useApi(coreApis.error);
  const [reloadKey, setReloadKey] = useState(0);
  const [state, setState] = useState<ViewState>({ kind: 'loading' });

  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    async function load() {
      setState({ kind: 'loading' });

      try {
        const baseUrl = await discoveryApi.getBaseUrl('deployments');
        const response = await fetchApi.fetch(
          baseUrl + '/entities/' + encodeURIComponent(entityRef) + '/deployments',
          { signal: controller.signal },
        );

        if (!response.ok) {
          throw await ResponseError.fromResponse(response);
        }

        const items = (await response.json()) as Deployment[];
        if (!active) return;

        setState(
          items.length === 0
            ? { kind: 'empty' }
            : { kind: 'success', items },
        );
      } catch (cause) {
        if (!active || controller.signal.aborted) return;

        const error = toError(cause);
        if (ResponseError.is(cause) && cause.statusCode === 403) {
          setState({ kind: 'denied' });
          return;
        }
        if (ResponseError.is(cause) && cause.statusCode === 404) {
          setState({ kind: 'notFound' });
          return;
        }

        errorApi.post(error, { hidden: true });
        setState({ kind: 'error', error });
      }
    }

    void load();
    return () => {
      active = false;
      controller.abort();
    };
  }, [discoveryApi, fetchApi, errorApi, entityRef, reloadKey]);

  switch (state.kind) {
    case 'loading':
      return <DeploymentLoading />;
    case 'empty':
      return <DeploymentEmpty />;
    case 'denied':
      return <DeploymentAccessDenied />;
    case 'notFound':
      return <DeploymentNotFound />;
    case 'error':
      return (
        <DeploymentLoadError
          onRetry={() => setReloadKey(value => value + 1)}
        />
      );
    case 'success':
      return <DeploymentTable items={state.items} />;
  }
}
```

`Discovery API` lấy base URL theo plugin ID; `Fetch API` gửi request tới backend và có thể tự chèn thông tin xác thực theo cấu hình của Backstage. Ví dụ dùng route riêng theo entity reference để response 404 có thể mang nghĩa entity không tồn tại; route thực tế do backend plugin định nghĩa. Không đặt token vào URL hoặc query string.

`AbortController` hủy request khi component unmount hoặc dependency thay đổi. Biến `active` ngăn response cũ cập nhật state sau khi request mới đã bắt đầu. Đây là hai lớp bảo vệ hữu ích khi user đổi entity/filter nhanh.

### 7.3. Tương thích với frontend system legacy

Nhiều Backstage app vẫn dùng frontend system cũ. Trong plugin legacy, các API ref thường được import riêng từ `@backstage/core-plugin-api`:

```tsx
import {
  discoveryApiRef,
  errorApiRef,
  fetchApiRef,
  useApi,
} from '@backstage/core-plugin-api';

export function LegacyDeploymentPanel() {
  const discoveryApi = useApi(discoveryApiRef);
  const fetchApi = useApi(fetchApiRef);
  const errorApi = useApi(errorApiRef);

  // Dùng các API này trong hook tải dữ liệu của component.
  return <DeploymentPanelContent />;
}
```

Không trộn API refs và cách wiring của hai frontend system một cách tùy tiện. Chọn import theo hệ thống mà app/plugin đang dùng và theo version của Backstage. Frontend system mới đã ổn định từ version 1.0 của các package framework tương ứng; tài liệu hiện hành khuyến nghị migration dần sang hệ thống mới.

### 7.4. Khi nào dùng Suspense và Error Boundary?

Trong frontend system mới:

- Page/extension boundary cung cấp Suspense fallback để tải extension hoặc promise-valued API.
- Error Boundary cô lập lỗi render hoặc lỗi khởi tạo không được xử lý bên trong component.
- `useApi` với API ref có kiểu promise có thể suspend khi promise đang pending và throw khi khởi tạo thất bại.

Các boundary này không thay thế state xử lý request nghiệp vụ như danh sách deployment rỗng, HTTP 403 hoặc 503. Những kết quả dự kiến của API cần được bắt và biểu diễn thành UI state ở component. Dùng Error Boundary cho lỗi không mong đợi hoặc lỗi render; dùng inline state cho lỗi request mà người dùng có thể hiểu và xử lý.

## 8. Render state rõ ràng và dễ tiếp cận

### 8.1. Mỗi state có nội dung và hành động riêng

Ví dụ cách trình bày:

| State | Nội dung | Hành động |
| --- | --- | --- |
| Loading | “Đang tải deployment…” | Không cần action; tránh nút disabled không giải thích |
| Empty | “Chưa có deployment cho service này.” | Tạo release hoặc xem hướng dẫn nếu có quyền |
| Error | “Không thể tải deployment lúc này.” | Retry, xem mã request nếu có |
| Denied | “Bạn chưa có quyền xem deployment.” | Liên hệ owner hoặc yêu cầu quyền |
| Not found | “Không tìm thấy service hoặc deployment.” | Quay lại Catalog hoặc kiểm tra URL |
| Success | Hiển thị dữ liệu và thời điểm cập nhật | Refresh, filter, mở chi tiết |

Không dùng cùng một component có nội dung chung “Something went wrong” cho cả denied, empty và not found. Mỗi trạng thái cần giúp user biết điều gì đã xảy ra và bước tiếp theo nào có ý nghĩa.

### 8.2. Giữ thông báo ngắn và có ngữ cảnh

Thông báo tốt:

- “Không thể tải lịch sử deployment. Hãy thử lại sau.”
- “Bạn không có quyền xem logs của Component này.”
- “Không có kết quả phù hợp với bộ lọc hiện tại.”
- “Dữ liệu được cập nhật lần cuối lúc 14:32; lần refresh mới nhất thất bại.”

Thông báo không tốt:

- “Error.”
- “Failed.”
- “403 Forbidden: AuthorizationError at line 42…”
- “No data” khi thực tế request lỗi.

Không hiển thị raw error message từ upstream nếu message có thể chứa hostname nội bộ, query, token hoặc thông tin nhạy cảm.

### 8.3. Accessibility

Trạng thái cần được screen reader nhận biết:

- Loading có thể dùng `role="status"` và `aria-live="polite"`.
- Lỗi cần người dùng chú ý có thể dùng `role="alert"` hoặc alert component tương ứng.
- Nút Retry phải có label rõ ràng, ví dụ “Thử tải deployment lại”.
- Không chỉ dùng màu sắc để phân biệt denied, error và success.
- Khi chuyển sang access-denied hoặc error state, giữ focus hợp lý; không tự động giật focus khi refresh nền.
- Skeleton không nên thay thế toàn bộ nội dung ngữ nghĩa trong thời gian dài.

### 8.4. Retry và refresh

Retry phù hợp với lỗi tạm thời như network timeout hoặc 503. Không retry tự động vô hạn:

- 400: sửa input.
- 401: xác thực lại.
- 403: xin quyền hoặc kiểm tra policy.
- 404: kiểm tra resource reference.
- 409: đọc lại state và giải quyết conflict.
- 429: tôn trọng `Retry-After` và backoff.
- 5xx/network: retry có giới hạn, tăng dần khoảng chờ và có jitter.

Với refresh nền, giữ dữ liệu cũ nếu an toàn, ghi lại `updatedAt` và thông báo nếu dữ liệu stale. Với dữ liệu nhạy cảm hoặc trạng thái có ảnh hưởng production, có thể yêu cầu refresh thành công trước khi cho phép action tiếp theo.

### 8.5. Hủy request và tránh race condition

Khi user đổi entity, filter hoặc route:

1. Abort request cũ nếu API hỗ trợ `AbortSignal`.
2. Đánh dấu request cũ không còn active.
3. Chỉ cho response thuộc request hiện tại cập nhật state.
4. Không hiển thị lỗi “request aborted” như lỗi hệ thống.

Nếu nhiều request chạy song song, dùng request ID hoặc sequence counter để xác định response mới nhất. Không để response của entity trước ghi đè nội dung entity hiện tại.

## 9. Kiểm thử các trạng thái UI

### 9.1. Kiểm thử theo state matrix

Mỗi data view nên có test cho ít nhất các trường hợp:

| Kịch bản | Assertion chính |
| --- | --- |
| Request pending | Loading indicator xuất hiện |
| Response 200 có dữ liệu | Nội dung dữ liệu được render |
| Response 200 danh sách rỗng | Empty state xuất hiện, không có error alert |
| Response 401 | Authentication message hoặc luồng sign-in phù hợp |
| Response 403 | Access-denied state; không hiển thị dữ liệu |
| Response 404 | Not-found state |
| Response 500/503 | Error state và retry action |
| Network reject | Error state, không bị treo spinner |
| Retry thành công | Error được thay bằng success/empty |
| Unmount khi request pending | Request được abort hoặc response bị bỏ qua |
| Hai request chạy liên tiếp | Response cũ không ghi đè response mới |
| Permission loading/denied/allowed | UI action phản ánh đúng từng quyết định |

### 9.2. Dùng mockApis và renderInTestApp

Frontend test utilities cung cấp `mockApis` để giả lập Utility API. Có thể mock discovery/fetch và truyền chúng vào `renderInTestApp`:

```tsx
import { screen } from '@testing-library/react';
import { mockApis, renderInTestApp } from '@backstage/frontend-test-utils';

it('shows the empty state when the backend returns no deployments', async () => {
  const discovery = mockApis.discovery.mock({
    getBaseUrl: async () => 'http://example.com/api/deployments/',
  });
  const fetch = mockApis.fetch.mock({
    fetch: async () =>
      new Response(JSON.stringify([]), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
  });

  await renderInTestApp(
    <DeploymentList entityRef="component:default/payment-api" />,
    {
      apis: [discovery, fetch, mockApis.error({ collect: true })],
    },
  );

  expect(
    await screen.findByText(/chưa có deployment/i),
  ).toBeInTheDocument();
});
```

Đây là khung test minh họa. Điều chỉnh tên component, message và backend route theo plugin. `mockApis.fetch.mock` cho phép kiểm soát response hoặc mô phỏng lỗi; `mockApis.error({ collect: true })` thu thập lỗi để test không bật alert toàn app.

### 9.3. Giả lập permission

`mockApis.permission` có thể nhận kết quả authorization cố định hoặc handler. Dùng nó để test cả allow và deny:

- Khi permission trả ALLOW, component data được mount và request dữ liệu bắt đầu.
- Khi permission trả DENY, access-denied state xuất hiện và component tải dữ liệu không được mount.
- Khi permission đang pending, UI hiển thị permission loading.
- Khi backend trả 403 sau khi frontend đã nhận ALLOW, UI chuyển sang denied.

Test phải xác nhận cả nội dung lẫn side effect. Ví dụ khi DENY, kiểm tra fetch API không được gọi nếu thiết kế yêu cầu kiểm tra quyền trước khi tải.

### 9.4. Test Error Boundary riêng

Tạo test cho lỗi render/khởi tạo Utility API bị throw để xác nhận Error Boundary hiển thị fallback và phần còn lại của portal vẫn hoạt động. Không dùng Error Boundary test thay cho HTTP error test; 403/404/503 là kết quả request mà component cần xử lý trực tiếp.

## 10. Các lỗi thiết kế thường gặp

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Mọi lỗi đều chuyển thành danh sách rỗng | Người dùng tưởng không có dữ liệu | Tách empty và error |
| Spinner không có timeout hoặc thông tin | UI trông như bị treo | Có deadline, error state và retry |
| Chỉ ẩn nút ở frontend | Backend vẫn có thể bị gọi trực tiếp | Enforce permission ở backend |
| 403 hiển thị như lỗi server | Người dùng retry vô ích | Hiển thị access denied |
| 401 hiển thị như 403 | User không biết cần đăng nhập lại | Tách authentication và authorization |
| Retry vô hạn | Tăng tải upstream và tạo vòng lặp | Backoff, giới hạn retry, tôn trọng 429 |
| Refresh xóa toàn bộ dữ liệu | Nhấp nháy và mất ngữ cảnh | Giữ stale data khi phù hợp |
| Response cũ ghi đè response mới | Hiển thị nhầm entity/filter | Abort hoặc kiểm tra request ID |
| Raw error được đưa lên UI | Lộ thông tin kỹ thuật/nhạy cảm | Map sang thông báo thân thiện |
| Error Boundary bắt cả lỗi nghiệp vụ | Mất cơ hội hiển thị inline recovery | Bắt HTTP error trong data layer |

## 11. Quy trình vận hành mẫu cho DEVOPS_BACKSTAGE

Giả sử frontend plugin hiển thị deployment history của `payment-api`:

1. Trang nhận entity reference `component:default/payment-api`.
2. Plugin gọi `usePermission` với resource permission và entity reference.
3. Trong lúc permission đang loading, hiển thị thông báo kiểm tra quyền.
4. Nếu bị DENY, hiển thị access-denied state và không tải deployment history.
5. Nếu ALLOW, plugin lấy base URL bằng Discovery API và gọi backend bằng Fetch API.
6. Trong lần tải đầu, hiển thị skeleton; response 200 có dữ liệu sẽ render bảng.
7. Response 200 rỗng hiển thị empty state; response 403 chuyển sang denied; 404 hiển thị not found; 5xx/network hiển thị error và retry.
8. Khi user refresh, giữ dữ liệu cũ nếu policy cho phép và hiển thị thời điểm cập nhật.
9. Nếu request cũ bị hủy do đổi Component, bỏ qua response cũ.
10. Error bất thường được báo qua Error API; lỗi có thể khắc phục ngay được trình bày inline.

Quy trình này giúp người dùng phân biệt dữ liệu rỗng, dữ liệu cũ, lỗi upstream và quyền truy cập, đồng thời giữ hành vi nhất quán giữa các trang plugin.

## 12. Bài tập thực hành

Một frontend plugin tên `deployment-dashboard` hiển thị rollout status, lịch sử deploy và nút xem logs cho từng Component. Một số Component thuộc nhóm Payments, một số thuộc nhóm SRE; user chỉ được xem dữ liệu theo permission policy.

Hãy thực hiện:

1. Thiết kế state union cho loading, success, empty, error, denied và notFound.
2. Viết component kiểm tra `deploymentReadPermission` bằng `usePermission`.
3. Chỉ tải deployment data sau khi permission được ALLOW.
4. Dùng Discovery API và Fetch API để gọi backend.
5. Phân loại 401, 403, 404, 409, 429, 5xx và network timeout.
6. Thiết kế empty state riêng cho “chưa có deployment” và “filter không có kết quả”.
7. Thêm retry có giới hạn, refresh nền và xử lý request bị hủy.
8. Viết test cho permission deny, empty response, backend error và retry success.
9. Kiểm tra UI bằng keyboard và screen reader cho loading/error/denied.

**Tiêu chí hoàn thành:** người dùng luôn biết plugin đang tải, không có dữ liệu, gặp lỗi hay bị từ chối quyền; không nhầm empty với error; dữ liệu nhạy cảm không được tải khi chưa có quyền; backend vẫn enforce authorization; retry và refresh không gây race condition; các trạng thái được kiểm thử.

## Tài liệu tham khảo chính thức

- [Backstage – Building Frontend Plugins](https://backstage.io/docs/frontend-system/building-plugins/)
- [Backstage – Consuming Utility APIs](https://backstage.io/docs/frontend-system/utility-apis/consuming/)
- [Backstage – Frontend Components with Authorization](https://backstage.io/docs/permissions/plugin-authors/05-frontend-authorization/)
- [Backstage – usePermission API](https://backstage.io/api/stable/functions/_backstage_plugin-permission-react.usePermission.html)
- [Backstage – Frontend Extensions: Suspense and Error Boundaries](https://backstage.io/docs/frontend-system/architecture/extensions/)
- [Backstage – Error Handling](https://backstage.io/docs/common-libraries/errors/)
- [Backstage – Testing with Utility APIs](https://backstage.io/docs/frontend-system/utility-apis/testing/)
