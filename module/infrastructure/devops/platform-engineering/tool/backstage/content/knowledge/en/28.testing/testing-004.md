# Kiểm thử UI plugin với trạng thái tải, lỗi và thiếu quyền

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt trạng thái tải dữ liệu, tải permission, lỗi, bị từ chối quyền và không có dữ liệu.
- Thiết kế UI có phản hồi rõ ràng trong từng trạng thái.
- Dùng `renderInTestApp` và `renderTestApp` để kiểm thử component trong Backstage app.
- Mock Utility API và API riêng của plugin bằng `mockApis`.
- Dùng React Testing Library để chờ kết quả bất đồng bộ và kiểm tra UI qua role, label và nội dung hiển thị.
- Kiểm thử permission bằng `usePermission` và `RequirePermission`.
- Kiểm thử hành vi khi API pending, reject, retry hoặc trả dữ liệu.
- Kiểm thử extension của Frontend System bằng `createExtensionTester`.
- Thiết kế test accessibility và tránh để UI che giấu lỗi bảo mật.
- Phân biệt component tests, extension tests và end-to-end tests.

## 1. Vì sao phải kiểm thử các trạng thái của UI?

Một plugin trong **DEVOPS_BACKSTAGE** có thể hiển thị trạng thái deployment, thông tin service, build history hoặc nút restart workload. Dữ liệu thường được tải bất đồng bộ từ backend; quyền thực hiện thao tác lại được xác định bởi Permission Framework.

Một component chỉ được kiểm thử ở trạng thái thành công vẫn có thể gặp nhiều vấn đề khi chạy thật:

- Người dùng nhìn thấy trang trống trong lúc request đang chạy.
- Request thất bại nhưng UI không giải thích được cách khôi phục.
- Nút restart xuất hiện trước khi permission được xác minh.
- Người không có quyền vẫn có thể kích hoạt một thao tác từ UI.
- Lỗi của permission service bị hiển thị như thể người dùng không có quyền.
- UI giữ dữ liệu cũ của entity trước khi dữ liệu entity mới tải xong.

Vì vậy, cần kiểm tra toàn bộ vòng đời của một vùng giao diện: đang tải, tải thành công, không có dữ liệu, lỗi tải dữ liệu, đang kiểm tra quyền, bị từ chối và được phép thực hiện thao tác.

## 2. Phân biệt các trạng thái cần kiểm thử

Không gộp tất cả trường hợp không hiển thị dữ liệu thành một trạng thái duy nhất.

| Trạng thái | Ý nghĩa | UI nên thể hiện |
| --- | --- | --- |
| Loading data | Request lấy dữ liệu đang chạy | Progress hoặc skeleton, có thông báo đang tải |
| Loading permission | Permission Framework chưa trả quyết định | Không cho thực hiện action; có thể hiển thị đang kiểm tra quyền |
| Success | Dữ liệu đã tải thành công | Nội dung và các hành động phù hợp |
| Empty | Request thành công nhưng không có dữ liệu | Empty state và hướng dẫn bước tiếp theo |
| Data error | Backend hoặc network trả lỗi | Thông báo dễ hiểu, nút thử lại nếu phù hợp |
| Permission denied | Policy trả quyết định DENY | Ẩn hoặc disable action, giải thích thiếu quyền |
| Permission error | Không thể lấy quyết định do permission service lỗi | Báo không thể xác minh quyền; giữ action ở trạng thái disabled |
| Action error | Người dùng có quyền nhưng thao tác thất bại | Giữ ngữ cảnh, hiển thị lỗi và hướng dẫn retry |

**DENY và error là hai kết quả khác nhau.** DENY là một quyết định hợp lệ của policy. Permission error có thể do backend permission không sẵn sàng, timeout hoặc lỗi kết nối. Không hiển thị thông báo “Bạn không có quyền” khi chưa nhận được quyết định.

### 2.1. Quy tắc cho loading state

- Cho người dùng biết dữ liệu nào đang được tải.
- Dùng progress indicator hoặc skeleton có ý nghĩa, không để vùng nội dung trống.
- Giữ layout ổn định để tránh nhảy nội dung.
- Với action phụ thuộc permission, không cho phép click khi permission còn đang loading.
- Không dùng timeout cố định trong test để giả lập request chậm; hãy điều khiển Promise trong mock.

### 2.2. Quy tắc cho error state

- Thông báo lỗi bằng ngôn ngữ người dùng hiểu được.
- Giữ lại ngữ cảnh của trang hoặc entity đang xem.
- Cho phép retry khi thao tác có thể thực hiện an toàn.
- Không đưa stack trace, access token hoặc chi tiết nội bộ vào nội dung hiển thị.
- Phân biệt lỗi đọc dữ liệu với lỗi thực hiện action.

### 2.3. Quy tắc cho permission state

Một action chỉ nên được bật sau khi permission được xác minh và kết quả là ALLOW.

Với resource permission, phải truyền đúng entity reference hoặc resource reference. `usePermission` trả về `allowed: false` khi `resourceRef` chưa có; điều này không có nghĩa policy đã từ chối người dùng. Hook dùng stale-while-revalidate để giảm hiện tượng nhấp nháy khi kiểm tra lại permission.

Nếu muốn ẩn hẳn một vùng giao diện khi người dùng không được phép, có thể dùng `RequirePermission`:

~~~tsx
import { RequirePermission } from '@backstage/plugin-permission-react';

<RequirePermission
  permission={deploymentRestartPermission}
  resourceRef={entityRef}
  errorPage={<p>You cannot restart this deployment.</p>}
>
  <RestartDeploymentAction />
</RequirePermission>
~~~

Dùng `usePermission` khi component cần tự trình bày loading, error và disabled states. Dùng `RequirePermission` khi muốn bảo vệ toàn bộ vùng UI và cung cấp nội dung thay thế khi không được phép.

## 3. Thiết kế component có thể kiểm thử

Ví dụ, plugin Deployment hiển thị trạng thái của một Catalog Component và cho phép restart workload.

Giả sử package dùng chung của plugin đã export:

- `deploymentApiRef`: API đọc trạng thái và gửi lệnh restart.
- `deploymentRestartPermission`: ResourcePermission cho phép restart một deployment.

API contract minh họa:

~~~ts
export type DeploymentStatus = {
  state: 'healthy' | 'failed';
  version: string;
};

export interface DeploymentApi {
  getStatus(entityRef: string): Promise<DeploymentStatus | undefined>;
  restart(entityRef: string): Promise<void>;
}
~~~

### 3.1. Component xử lý loading, error và permission

~~~tsx
import { useCallback, useEffect, useState } from 'react';
import { useApi } from '@backstage/frontend-plugin-api';
import { usePermission } from '@backstage/plugin-permission-react';
import {
  deploymentApiRef,
  deploymentRestartPermission,
} from '@internal/plugin-deployment-react';
import type {
  DeploymentApi,
  DeploymentStatus,
} from '@internal/plugin-deployment-react';

export function DeploymentPanel({ entityRef }: { entityRef: string }) {
  const api = useApi(deploymentApiRef);
  const {
    loading: permissionLoading,
    allowed: canRestart,
    error: permissionError,
  } = usePermission({
    permission: deploymentRestartPermission,
    resourceRef: entityRef,
  });

  const [status, setStatus] = useState<DeploymentStatus>();
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState(false);
  const [restarting, setRestarting] = useState(false);
  const [actionError, setActionError] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError(false);

    try {
      setStatus(await api.getStatus(entityRef));
    } catch {
      setLoadError(true);
    } finally {
      setLoading(false);
    }
  }, [api, entityRef]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleRestart = async () => {
    setRestarting(true);
    setActionError(false);

    try {
      await api.restart(entityRef);
      await load();
    } catch {
      setActionError(true);
    } finally {
      setRestarting(false);
    }
  };

  if (loading) {
    return (
      <p role="status" aria-live="polite">
        Loading deployment status…
      </p>
    );
  }

  if (loadError) {
    return (
      <section>
        <p role="alert">Could not load deployment status.</p>
        <button type="button" onClick={() => void load()}>
          Retry
        </button>
      </section>
    );
  }

  if (!status) {
    return <p>No deployment status is available.</p>;
  }

  return (
    <section aria-label="Deployment">
      <p>Deployment status: {status.state}</p>
      <p>Version: {status.version}</p>

      {permissionLoading && (
        <p role="status" aria-live="polite">
          Checking restart permission…
        </p>
      )}

      {permissionError && (
        <p role="alert">
          Could not verify permission. Restart is unavailable.
        </p>
      )}

      {!permissionLoading && !permissionError && !canRestart && (
        <p>You do not have permission to restart this deployment.</p>
      )}

      <button
        type="button"
        disabled={
          permissionLoading ||
          Boolean(permissionError) ||
          !canRestart ||
          restarting
        }
        onClick={() => void handleRestart()}
      >
        {restarting ? 'Restarting…' : 'Restart deployment'}
      </button>

      {actionError && (
        <p role="alert">Restart failed. Check the deployment and retry.</p>
      )}
    </section>
  );
}
~~~

Component này tách ba luồng:

1. `api.getStatus` tải dữ liệu deployment.
2. `usePermission` kiểm tra quyền restart cho đúng entity.
3. `api.restart` thực hiện action sau khi người dùng đã được phép.

Permission error được hiển thị riêng với permission denied. Khi không thể xác minh quyền, nút restart vẫn disabled. Khi policy trả DENY, UI giải thích người dùng không có quyền. Khi policy trả ALLOW, nút mới có thể được kích hoạt.

Trong implementation production, cần xử lý request cũ khi `entityRef` thay đổi, ví dụ dùng AbortSignal hoặc request sequence guard để response của entity trước không ghi đè dữ liệu entity hiện tại. Có thể giữ dữ liệu cũ trong lúc refresh nếu UI hiển thị rõ đó là dữ liệu trước lần cập nhật.

## 4. Công cụ kiểm thử UI của Backstage

Frontend System cung cấp package `@backstage/frontend-test-utils`:

| Helper | Mục đích |
| --- | --- |
| `renderInTestApp` | Render React component bên trong một Backstage test app |
| `renderTestApp` | Render frontend extensions trong một test app |
| `createExtensionTester` | Tạo môi trường test cho một extension |
| `mockApis` | Tạo fake hoặc Jest mock cho Utility APIs |
| `TestApiProvider` | Cung cấp API mock cho component render độc lập |

React Testing Library cung cấp các công cụ truy vấn và tương tác:

| Công cụ | Khi nào dùng |
| --- | --- |
| `getByRole` | Phần tử phải xuất hiện ngay sau render |
| `queryByRole` | Kiểm tra phần tử không tồn tại |
| `findByRole` | Chờ phần tử xuất hiện bất đồng bộ |
| `waitFor` | Chờ một điều kiện hoặc assertion trở thành đúng |
| `userEvent` | Mô phỏng thao tác người dùng như click, type và tab |

Trong Backstage monorepo, thêm `@backstage/frontend-test-utils` và các thư viện testing cần thiết vào đúng workspace package. Giữ phiên bản package tương thích với release train Backstage của ứng dụng.

## 5. Mock API của plugin

Component sử dụng `useApi(deploymentApiRef)` nên test cần cung cấp một implementation giả của Deployment API.

~~~ts
import type { DeploymentApi } from '@internal/plugin-deployment-react';

function createDeploymentApi() {
  return {
    getStatus: jest.fn().mockResolvedValue({
      state: 'healthy',
      version: '1.4.2',
    }),
    restart: jest.fn().mockResolvedValue(undefined),
  } satisfies jest.Mocked<DeploymentApi>;
}
~~~

Truyền mock qua tùy chọn `apis` của `renderInTestApp`:

~~~tsx
import { renderInTestApp, mockApis } from '@backstage/frontend-test-utils';

const api = createDeploymentApi();

await renderInTestApp(
  <DeploymentPanel entityRef="component:default/orders-api" />,
  {
    apis: [
      [deploymentApiRef, api],
      mockApis.permission({ authorize: 'ALLOW' }),
    ],
  },
);
~~~

Mảng `apis` nhận fake, Jest mock hoặc tuple `[apiRef, implementation]`. API mock được đưa vào app context nên component có thể dùng `useApi` như khi chạy trong app thật.

### 5.1. Khi nào dùng fake và khi nào dùng Jest mock?

- Fake có hành vi đơn giản và hữu ích khi test cần một implementation hoạt động.
- Jest mock phù hợp khi cần kiểm soát Promise, mô phỏng lỗi hoặc xác minh một method đã được gọi.
- Với API riêng của plugin, tạo helper mock dùng chung để các test không phải tự viết lại implementation.

Không gọi API thật từ unit test. Test cần có kết quả lặp lại được, không phụ thuộc network, trạng thái CI/CD hoặc permission policy của môi trường bên ngoài.

## 6. Kiểm thử trạng thái tải dữ liệu

Một Promise chưa hoàn tất giúp kiểm tra UI trong lúc request còn đang chạy.

~~~tsx
import { screen } from '@testing-library/react';
import { renderInTestApp, mockApis } from '@backstage/frontend-test-utils';

it('shows loading state while deployment data is pending', async () => {
  let resolveStatus!: (value: DeploymentStatus) => void;

  const pendingStatus = new Promise<DeploymentStatus>(resolve => {
    resolveStatus = resolve;
  });

  const api = createDeploymentApi();
  api.getStatus.mockReturnValue(pendingStatus);

  await renderInTestApp(
    <DeploymentPanel entityRef="component:default/orders-api" />,
    {
      apis: [
        [deploymentApiRef, api],
        mockApis.permission({ authorize: 'ALLOW' }),
      ],
    },
  );

  expect(screen.getByRole('status')).toHaveTextContent(
    'Loading deployment status',
  );

  resolveStatus({ state: 'healthy', version: '1.4.2' });

  expect(
    await screen.findByText('Deployment status: healthy'),
  ).toBeInTheDocument();
});
~~~

Test kiểm tra cả hai thời điểm:

1. Request chưa hoàn tất và UI có loading message.
2. Promise hoàn tất và UI hiển thị dữ liệu.

Không chỉ kiểm tra spinner xuất hiện. Hãy xác nhận loading state biến mất khi request hoàn thành và dữ liệu mới được hiển thị.

## 7. Kiểm thử lỗi tải dữ liệu và retry

Mock API reject một lần, sau đó trả dữ liệu thành công:

~~~tsx
import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderInTestApp, mockApis } from '@backstage/frontend-test-utils';

it('shows an error and retries the failed request', async () => {
  const user = userEvent.setup();
  const api = createDeploymentApi();

  api.getStatus
    .mockRejectedValueOnce(new Error('Backend unavailable'))
    .mockResolvedValueOnce({
      state: 'healthy',
      version: '1.4.2',
    });

  await renderInTestApp(
    <DeploymentPanel entityRef="component:default/orders-api" />,
    {
      apis: [
        [deploymentApiRef, api],
        mockApis.permission({ authorize: 'ALLOW' }),
      ],
    },
  );

  expect(await screen.findByRole('alert')).toHaveTextContent(
    'Could not load deployment status',
  );

  await user.click(screen.getByRole('button', { name: 'Retry' }));

  expect(
    await screen.findByText('Deployment status: healthy'),
  ).toBeInTheDocument();

  expect(api.getStatus).toHaveBeenCalledTimes(2);
});
~~~

Test này xác nhận UI có thông báo lỗi, nút retry hoạt động và component gọi lại API. Không assert vào message lỗi nội bộ như stack trace; hãy assert nội dung mà người dùng thực sự nhìn thấy.

Nếu API trả lỗi 403, cần kiểm tra thiết kế quyền của endpoint. Backend có thể trả lỗi authorization cho một request không được phép; frontend nên hiển thị thông điệp phù hợp với chính sách của plugin.

### 7.1. Kiểm thử empty state

API có thể trả thành công nhưng không có deployment cho entity:

~~~tsx
it('shows an empty state when no deployment exists', async () => {
  const api = createDeploymentApi();
  api.getStatus.mockResolvedValueOnce(undefined);

  await renderInTestApp(
    <DeploymentPanel entityRef="component:default/orders-api" />,
    {
      apis: [
        [deploymentApiRef, api],
        mockApis.permission({ authorize: 'ALLOW' }),
      ],
    },
  );

  expect(
    await screen.findByText('No deployment status is available.'),
  ).toBeInTheDocument();
});
~~~

## 8. Kiểm thử permission bị từ chối

`mockApis.permission` cho phép trả quyết định ALLOW hoặc DENY. Mặc định helper này trả ALLOW; test thiếu quyền cần cấu hình DENY rõ ràng.

~~~tsx
import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderInTestApp, mockApis } from '@backstage/frontend-test-utils';

it('disables restart when permission is denied', async () => {
  const user = userEvent.setup();
  const api = createDeploymentApi();

  await renderInTestApp(
    <DeploymentPanel entityRef="component:default/orders-api" />,
    {
      apis: [
        [deploymentApiRef, api],
        mockApis.permission({ authorize: 'DENY' }),
      ],
    },
  );

  expect(
    await screen.findByText(
      'You do not have permission to restart this deployment.',
    ),
  ).toBeInTheDocument();

  const restartButton = screen.getByRole('button', {
    name: 'Restart deployment',
  });

  expect(restartButton).toBeDisabled();

  await user.click(restartButton);

  expect(api.restart).not.toHaveBeenCalled();
});
~~~

Test xác nhận:

- UI giải thích người dùng không có quyền.
- Nút restart bị disabled.
- Không có request restart nào được gửi khi người dùng click vào nút disabled.

Nếu thiết kế của plugin chọn ẩn action thay vì disable, hãy dùng `queryByRole` để xác nhận button không xuất hiện. Cả hai cách đều hợp lệ khi phù hợp với UX; điều quan trọng là không để action có thể được kích hoạt khi bị từ chối.

## 9. Kiểm thử permission loading

Permission request cũng là thao tác bất đồng bộ. Cần xác nhận nút không được bật trước khi policy trả ALLOW.

~~~tsx
import { screen, waitFor } from '@testing-library/react';
import { renderInTestApp, mockApis } from '@backstage/frontend-test-utils';
import { AuthorizeResult } from '@backstage/plugin-permission-common';
import type { PolicyDecision } from '@backstage/plugin-permission-common';

it('keeps restart disabled until permission is resolved', async () => {
  let resolvePermission!: (decision: PolicyDecision) => void;

  const pendingPermission = new Promise<PolicyDecision>(resolve => {
    resolvePermission = resolve;
  });

  const permissionApi = mockApis.permission.mock({
    authorize: jest.fn(() => pendingPermission),
  });

  const api = createDeploymentApi();

  await renderInTestApp(
    <DeploymentPanel entityRef="component:default/orders-api" />,
    {
      apis: [
        [deploymentApiRef, api],
        permissionApi,
      ],
    },
  );

  expect(
    await screen.findByText('Checking restart permission…'),
  ).toBeInTheDocument();

  const restartButton = screen.getByRole('button', {
    name: 'Restart deployment',
  });

  expect(restartButton).toBeDisabled();

  resolvePermission({ result: AuthorizeResult.ALLOW });

  await waitFor(() => {
    expect(restartButton).toBeEnabled();
  });
});
~~~

Ở đây, `mockApis.permission.mock` tạo Jest mock cho Permission API. Test giữ Promise ở trạng thái pending, kiểm tra button disabled rồi mới resolve permission thành ALLOW.

Không chỉ test DENY. Nếu component hiển thị action trong lúc permission loading, người dùng có thể nhìn thấy một nút mà policy chưa xác nhận họ được phép sử dụng.

## 10. Kiểm thử permission service error

Permission service có thể lỗi hoặc không phản hồi. Trường hợp này không phải một quyết định DENY.

Hook `usePermission` trả về các thuộc tính `loading`, `allowed` và `error`. Khi request lỗi, component cần giữ action disabled và hiển thị thông báo rằng chưa thể xác minh quyền.

Có thể mô phỏng lỗi bằng Jest mock:

~~~tsx
const permissionApi = mockApis.permission.mock({
  authorize: jest.fn().mockRejectedValue(
    new Error('Permission backend unavailable'),
  ),
});
~~~

Khi dùng SWR trong hook permission, test lỗi có thể cần cấu hình retry behavior để kết quả xác định. Ví dụ, đặt `shouldRetryOnError: false` trong `SWRConfig` bao quanh component trong test. Sau đó xác nhận:

- UI hiển thị thông báo không thể xác minh quyền.
- Nút action vẫn disabled.
- UI không hiển thị thông điệp “Bạn không có quyền” như thể policy đã trả DENY.

Nếu sản phẩm có chức năng thử lại permission, hãy kiểm thử cả lần retry và trường hợp permission service hồi phục.

## 11. Kiểm thử action thành công và action error

Khi permission được ALLOW, test cần xác nhận thao tác gọi đúng API với đúng resource reference.

~~~tsx
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderInTestApp, mockApis } from '@backstage/frontend-test-utils';

it('restarts the selected deployment when allowed', async () => {
  const user = userEvent.setup();
  const api = createDeploymentApi();
  const entityRef = 'component:default/orders-api';

  await renderInTestApp(
    <DeploymentPanel entityRef={entityRef} />,
    {
      apis: [
        [deploymentApiRef, api],
        mockApis.permission({ authorize: 'ALLOW' }),
      ],
    },
  );

  const restartButton = await screen.findByRole('button', {
    name: 'Restart deployment',
  });

  await user.click(restartButton);

  await waitFor(() => {
    expect(api.restart).toHaveBeenCalledWith(entityRef);
  });
});
~~~

Với action error, dùng `api.restart.mockRejectedValueOnce` để mô phỏng lỗi. Xác nhận UI hiển thị thông báo lỗi và người dùng có thể thử lại nếu thao tác đó an toàn.

Đối với action có thể bị gửi lặp, cần bảo đảm backend có cơ chế idempotency hoặc kiểm tra trạng thái trước khi thực hiện lại. UI retry không thay thế cơ chế an toàn của backend.

## 12. Kiểm thử extension thay vì chỉ component

Component test xác nhận logic và trạng thái của React component. Extension test xác nhận component được đăng ký đúng trong Frontend System và hoạt động trong app harness.

Với một page extension:

~~~tsx
import { screen } from '@testing-library/react';
import {
  createExtensionTester,
  renderInTestApp,
  mockApis,
} from '@backstage/frontend-test-utils';
import { deploymentOverviewPage } from './plugin';

it('renders the deployment page extension', async () => {
  const tester = createExtensionTester(deploymentOverviewPage);

  await renderInTestApp(tester.reactElement(), {
    apis: [mockApis.permission({ authorize: 'ALLOW' })],
  });

  expect(
    await screen.findByRole('heading', { name: 'Deployments' }),
  ).toBeInTheDocument();
});
~~~

Nếu cần kiểm thử nhiều extension cùng nhau, dùng `createExtensionTester(extension).add(otherExtension)`. Điều này hữu ích khi một page nhận header, action hoặc content extension từ plugin khác.

Với entity card hoặc entity content, dùng `renderTestApp` cùng test entity page và các extension cần kiểm tra. Test cần xác nhận entity filter, route và API context đều hoạt động đúng.

## 13. Kiểm thử accessibility và nội dung hiển thị

Test UI nên truy vấn theo cách người dùng và công nghệ hỗ trợ nhìn thấy component:

- Loading indicator dùng role `status` và thông báo có thể đọc bằng screen reader.
- Error message dùng role `alert` khi cần thông báo ngay.
- Button có accessible name rõ ràng.
- Disabled action phải có trạng thái disabled thật của HTML, không chỉ đổi màu.
- Focus không bị mất sau khi retry hoặc khi dữ liệu được tải lại.
- Nội dung trạng thái không chỉ dựa vào màu sắc.

Ví dụ:

~~~tsx
expect(screen.getByRole('status')).toHaveTextContent(
  'Loading deployment status',
);

expect(screen.getByRole('alert')).toHaveTextContent(
  'Could not load deployment status',
);

expect(
  screen.getByRole('button', { name: 'Restart deployment' }),
).toBeDisabled();
~~~

Ưu tiên `getByRole`, `getByLabelText` và `getByText` cho nội dung người dùng nhìn thấy. Tránh truy vấn theo class CSS hoặc cấu trúc DOM nội bộ vì chúng dễ làm test hỏng khi thay đổi layout.

## 14. Tránh các lỗi phổ biến trong async UI tests

| Lỗi trong test | Vì sao không ổn | Cách sửa |
| --- | --- | --- |
| Dùng getByText ngay sau request async | Nội dung chưa xuất hiện | Dùng findByText hoặc findByRole |
| Dùng sleep cố định | Test chậm và không ổn định | Điều khiển Promise và dùng waitFor |
| Không mock API | Test phụ thuộc network thật | Cung cấp mock qua apis |
| Mock permission mặc định ALLOW cho mọi test | Không kiểm tra nhánh DENY | Tạo permission mock riêng cho từng trường hợp |
| Không kiểm tra permission loading | Có thể lộ action trước khi quyết định có hiệu lực | Dùng Promise pending trong mock |
| Xem permission error như DENY | Người dùng nhận thông báo sai | Hiển thị lỗi xác minh quyền riêng |
| Chỉ kiểm tra button bị ẩn | Có thể bỏ sót action vẫn gọi API được | Xác nhận backend được bảo vệ và action không được gọi |
| Dùng cùng mock state cho nhiều test | Test có thể ảnh hưởng lẫn nhau | Tạo mock mới trong mỗi test |
| Assert vào class hoặc snapshot lớn | Test phụ thuộc chi tiết trình bày | Assert role, accessible name và nội dung quan trọng |
| Không kiểm tra retry | Người dùng có thể không phục hồi được sau lỗi | Mô phỏng reject rồi resolve và kiểm tra lần gọi tiếp theo |

### 14.1. Dùng findBy và waitFor đúng mục đích

- Dùng `findByRole` khi chờ một phần tử xuất hiện.
- Dùng `queryByRole` khi kiểm tra một phần tử không xuất hiện.
- Dùng `waitFor` khi chờ một điều kiện khác như mock API được gọi hoặc button chuyển sang enabled.
- Dùng `userEvent` để mô phỏng hành động người dùng.

Không bọc mọi assertion trong `waitFor`. Assertion đồng bộ nên dùng trực tiếp `getByRole` hoặc `getByText`.

### 14.2. Không để test chỉ pass vì UI không render

Một test có thể pass sai nếu component crash hoặc không render nội dung do thiếu API provider. Hãy xác nhận test app không báo lỗi, các heading chính xuất hiện và mock API được gọi như dự kiến.

## 15. Kiểm thử với Frontend System và phiên bản Backstage

Backstage v1.57.0 đưa Frontend System lên mốc 1.0. Các public API của `@backstage/frontend-plugin-api`, `@backstage/frontend-app-api` và `@backstage/frontend-test-utils` đã ổn định theo package versioning policy.

Release này cũng siết chặt frontend tests:

- `renderInTestApp`, `renderTestApp` và `createExtensionTester` throw khi test app hoặc extension tree báo lỗi.
- Lỗi được xem là ngoài dự kiến sẽ làm test fail, kể cả trường hợp runtime app trước đây chỉ log warning.
- Có thể dùng `isExpectedError` cho lỗi đã biết và chủ động chấp nhận trong test.
- API overrides phải được truyền qua tùy chọn `apis`; không tạo factory xung đột qua `extensions`.
- Storage, toast và error APIs có fake mặc định cô lập theo test app; test cần hiển thị hoặc kiểm tra notification phải dùng API instance phù hợp.

Khi nâng cấp lên v1.57, rà soát test đang phụ thuộc vào ancestor loading UI, API mock cũ hoặc notification mặc định. Không dùng `isExpectedError` để che lỗi setup chưa được xử lý. [Backstage v1.57.0 Release Notes](https://backstage.io/docs/releases/v1.57.0/)

### 15.1. Frontend System mới

Với plugin dùng Frontend System mới, ưu tiên:

- `renderInTestApp` cho component.
- `createExtensionTester` cho extension riêng lẻ.
- `renderTestApp` khi cần render nhiều extension trong cùng một app harness.
- `mockApis` cho core Utility APIs và permission API.

### 15.2. Plugin dùng frontend system cũ

Các plugin cũ có thể vẫn dùng `@backstage/test-utils` và các API từ `@backstage/core-plugin-api`. Hãy dùng test helpers tương ứng với frontend system của app đang chạy. Không trộn component providers của hai hệ thống chỉ để làm một test pass.

Khi migrate, kiểm tra API refs, permission provider, router context và các helper test đã được thay đổi. Giữ một bộ test ở cấp component để bảo vệ behavior độc lập với quá trình migration.

## 16. Kiểm thử end-to-end với permission thật

Mock API phù hợp để kiểm tra component và các nhánh UI. Nó không chứng minh permission policy thực tế, backend authorization hoặc cấu hình app đã được tích hợp đúng.

Với luồng quan trọng như restart deployment, nên có E2E test chạy với Backstage app và permission backend thật:

1. Đăng nhập bằng user được phép restart.
2. Mở entity page của service.
3. Xác nhận action restart xuất hiện và enabled.
4. Thực hiện thao tác và xác nhận backend nhận đúng resource.
5. Đăng nhập bằng user không có quyền.
6. Xác nhận action bị ẩn hoặc disabled.
7. Gửi request trực tiếp tới backend để xác nhận backend từ chối thao tác.
8. Kiểm tra lỗi permission service hoặc backend unavailable được hiển thị rõ ràng.

Không chỉ dựa vào việc frontend ẩn nút. Backend route phải tự kiểm tra permission trước khi thực hiện side effect. Người dùng có thể gửi HTTP request trực tiếp mà không cần đi qua UI.

## 17. Ma trận test cho UI plugin

Với một deployment panel, có thể dùng ma trận sau làm tiêu chí hoàn thành:

| Data API | Permission API | Action | Kết quả cần xác nhận |
| --- | --- | --- | --- |
| Pending | Pending | Restart | Hiển thị loading; button disabled |
| Success | ALLOW | Restart | Dữ liệu hiện; button enabled; gọi restart |
| Success | DENY | Restart | Hiển thị thiếu quyền; button disabled; không gọi restart |
| Success | Permission error | Restart | Hiển thị lỗi xác minh; button disabled |
| Reject | ALLOW | Không thao tác | Hiển thị data error và retry |
| Success | ALLOW | Restart reject | Hiển thị action error |
| Empty | ALLOW | Không thao tác | Hiển thị empty state |
| Success | ALLOW | Restart success | Tải lại trạng thái và hiển thị kết quả mới |

Một test suite tốt không cần lặp lại mọi tổ hợp ở mọi component. Hãy kiểm thử từng trạng thái ở component sở hữu logic đó, sau đó có một số integration/E2E test cho các luồng quan trọng.

## 18. Quy trình viết test cho UI plugin

1. **Liệt kê state:** data loading, permission loading, success, empty, data error, permission error, denied và action error.
2. **Xác định API boundary:** API nào cần mock, API nào là permission API.
3. **Viết component test:** render component trong test app và xác nhận nội dung theo role.
4. **Điều khiển async:** dùng Promise pending, resolve hoặc reject để tạo từng trạng thái.
5. **Mock permission:** kiểm tra ALLOW, DENY, pending và error.
6. **Kiểm tra action:** dùng userEvent và xác nhận API chỉ được gọi khi được phép.
7. **Kiểm tra accessibility:** role, accessible name, alert, status, disabled và focus.
8. **Kiểm tra extension:** render extension trong test app với route và API cần thiết.
9. **Chạy E2E:** xác nhận policy thật và backend authorization cho action quan trọng.
10. **Rà soát khi nâng cấp:** kiểm tra thay đổi test helpers và API mocks theo release train.

## 19. Bài tập thực hành

### Bài tập A — Kiểm thử loading state

Deployment panel tải trạng thái từ API bất đồng bộ.

Yêu cầu:

1. Tạo API mock trả về Promise pending.
2. Render component bằng `renderInTestApp`.
3. Xác nhận loading indicator có role status.
4. Resolve Promise và xác nhận dữ liệu xuất hiện.
5. Xác nhận loading indicator biến mất.

### Bài tập B — Kiểm thử lỗi và retry

API deployment trả lỗi ở lần đầu và thành công ở lần thứ hai.

Yêu cầu:

1. Dùng `mockRejectedValueOnce` và `mockResolvedValueOnce`.
2. Xác nhận thông báo lỗi có role alert.
3. Dùng userEvent click Retry.
4. Xác nhận dữ liệu xuất hiện và API được gọi hai lần.

### Bài tập C — Kiểm thử thiếu quyền

User hiện tại không có quyền restart workload.

Yêu cầu:

1. Cấu hình `mockApis.permission({ authorize: 'DENY' })`.
2. Xác nhận UI giải thích thiếu quyền.
3. Xác nhận nút restart disabled hoặc không được render.
4. Xác nhận API restart không được gọi.

### Bài tập D — Kiểm thử permission loading và error

Permission API chưa trả quyết định hoặc bị lỗi.

Yêu cầu:

1. Mock authorize bằng Promise pending.
2. Xác nhận nút restart disabled khi đang kiểm tra quyền.
3. Resolve thành ALLOW và xác nhận nút được bật.
4. Tạo một test khác để permission API reject.
5. Xác nhận permission error được phân biệt với DENY.

### Bài tập E — Kiểm thử extension và backend authorization

Deployment page được đăng ký như một frontend extension. Backend route restart cũng có permission check.

Yêu cầu:

1. Dùng `createExtensionTester` để kiểm thử page extension.
2. Dùng `renderInTestApp` hoặc `renderTestApp` để cung cấp API mocks.
3. Kiểm tra user được phép và user bị từ chối.
4. Chạy E2E test với permission backend thật.
5. Gửi request trực tiếp tới backend bằng user không có quyền và xác nhận server trả kết quả từ chối.

## 20. Ghi nhớ

Kiểm thử UI plugin cần xác nhận người dùng nhìn thấy trạng thái đúng khi dữ liệu hoặc permission chưa sẵn sàng, khi request lỗi và khi policy từ chối thao tác. Hãy tách data error, permission error và permission denied để tránh thông báo sai hoặc vô tình bật action.

`renderInTestApp`, `renderTestApp`, `createExtensionTester` và `mockApis` cung cấp môi trường test phù hợp với Frontend System. Dùng Promise pending/reject để kiểm tra trạng thái bất đồng bộ, React Testing Library để assert theo role và userEvent để mô phỏng thao tác. Với thao tác nhạy cảm, luôn kiểm thử backend authorization bằng E2E test; UI permission chỉ cải thiện trải nghiệm và không thay thế bảo vệ phía server.

## Tài liệu chính thức để đối chiếu

- [Testing Frontend Plugins](https://backstage.io/docs/next/frontend-system/building-plugins/testing/)
- [Testing with Utility APIs](https://backstage.io/docs/frontend-system/utility-apis/testing/)
- [Frontend Components with Authorization](https://backstage.io/docs/permissions/plugin-authors/05-frontend-authorization/)
- [usePermission API](https://backstage.io/api/stable/functions/_backstage_plugin-permission-react.usePermission.html)
- [Backstage v1.57.0 Release Notes](https://backstage.io/docs/releases/v1.57.0/)
- [Testing with Jest](https://backstage.io/docs/plugins/testing/)
- [React 18 Migration — Testing](https://backstage.io/docs/tutorials/react18-migration/)
