# Thu thập lỗi frontend và source maps

Một stack trace như `at n (app.a1b2.js:1:18204)` xác nhận lỗi đã xảy ra, nhưng khó cho biết cần sửa file nào. Để điều tra hiệu quả, ứng dụng cần thu được lỗi có stack, gắn đúng bối cảnh phiên và release, rồi dùng source map tương ứng với bundle đang chạy để trả vị trí đã biến đổi về mã nguồn.

Trong chương RUM và Session Replay của module Datadog, bài học này xây dựng luồng từ lỗi JavaScript đến vị trí mã nguồn có thể sử dụng. Nội dung gồm lỗi tự động, lỗi đã được xử lý, quan hệ với RUM/Error Tracking, hai cách ghép source map và cách xác minh sau build. Các tên dịch vụ, domain và phiên bản dưới đây là ví dụ cho môi trường lab.

## 1. Hai công việc độc lập nhưng phải nối đúng

```mermaid
flowchart LR
    C[Mã nguồn ứng dụng] --> B[Build và minify]
    B --> J[JavaScript được triển khai]
    B --> M[Source maps]
    J --> E[Lỗi trong trình duyệt]
    E --> R[Browser SDK thu lỗi và bối cảnh]
    R --> D[Datadog RUM / Error Tracking]
    M --> U[Upload artifact đúng build]
    U --> D
    D --> S[Stack có vị trí nguồn để điều tra]
```

Có hai đường cần hoạt động:

1. **Đường telemetry:** trình duyệt → Browser SDK → Datadog.
2. **Đường artifact:** hệ thống build → source maps và metadata/Debug ID → Datadog.

Upload source map thành công không chứng minh trình duyệt đã gửi lỗi. Nhìn thấy error event cũng chưa chứng minh bản đồ nguồn khớp với file JavaScript gây lỗi.

Ví dụ:

```text
Đã có error event
+ có stack minified
+ source map đúng bundle và phương thức ghép
→ có cơ sở để giải mã vị trí stack

Chưa có error event
+ upload rất nhiều source maps
→ vẫn chưa có lỗi để điều tra
```

Khi kiểm tra hệ thống, xác minh từng đường trước rồi kiểm tra điểm nối giữa chúng.

## 2. Xác định loại lỗi cần quan sát

### 2.1. Nguồn lỗi Browser SDK

Datadog phân biệt nguồn như `source` cho exception/promise rejection chưa xử lý, `custom` cho `addError()`, `console` cho `console.error()`, `report` cho ReportingObserver và `agent` cho lỗi SDK. [Collecting Browser Errors](https://docs.datadoghq.com/error_tracking/frontend/collecting_browser_errors/).

| Trường hợp | Ví dụ | Cách tiếp cận |
| --- | --- | --- |
| Exception chưa xử lý | Handler truy cập thuộc tính của `undefined` | Kiểm tra khả năng thu tự động của SDK |
| Promise rejection chưa xử lý | Promise bị reject mà không có handler | Đối chiếu event source và stack |
| Exception đã bắt | `catch` chuyển sang giao diện fallback | Báo thủ công nếu cần quan sát |
| Lỗi render được framework bắt | Error boundary giữ ứng dụng không sập toàn bộ | Instrument điểm framework xử lý |
| HTTP thất bại | Request trả 503 | Xem resource và quyết định có tạo lỗi ứng dụng không |
| Thất bại nghiệp vụ dự kiến | Người dùng nhập thiếu trường bắt buộc | Không mặc định coi mọi trường hợp là exception hệ thống |

Cần thống nhất điều gì đáng được coi là lỗi cần xử lý. Nếu mọi validation dự kiến đều phát cùng một exception nghiêm trọng, dữ liệu dễ ngập nhiễu và che lỗi thực sự.

### 2.2. Exception và promise rejection không phải một cơ chế browser duy nhất

JavaScript đồng bộ có thể phát `error` event; một promise không có rejection handler dùng `unhandledrejection`. Việc bắt lỗi trong code làm thay đổi khả năng nó đi tới cơ chế global. [MDN: Window error](https://developer.mozilla.org/en-US/docs/Web/API/Window/error_event), [MDN: unhandledrejection](https://developer.mozilla.org/en-US/docs/Web/API/Window/unhandledrejection_event).

Không cần tự thêm một bộ listener global chỉ để sao chép mọi lỗi nếu SDK đã quan sát nguồn đó. Làm vậy có thể khiến một sự cố được báo nhiều lần. Chỉ bổ sung instrumentation khi đã xác định khoảng trống cụ thể.

### 2.3. RUM error event khác với issue trong Error Tracking

RUM giữ bối cảnh lỗi trong hành trình. Error Tracking xử lý và nhóm các lỗi đủ điều kiện thành issue. Theo tài liệu hiện hành, các nguồn `source`, `custom`, `report` và `console` có stack có thể được Error Tracking xử lý; không phải mọi loại event hay lỗi từ extension đều trở thành issue. [Browser Error Tracking](https://docs.datadoghq.com/error_tracking/frontend/browser/).

Vì vậy:

```text
Không thấy issue
≠ chắc chắn SDK không gửi event

Thấy error event
≠ chắc chắn mọi điều kiện nhóm issue đều đã có
```

Khi điều tra, kiểm tra error source, stack, scope, chính sách dữ liệu và sản phẩm đang xem. Đừng sửa source map khi lỗi thực tế là thiếu stack hoặc chưa có event.

## 3. Thu lỗi với danh tính ứng dụng và release rõ ràng

### 3.1. Khởi tạo Browser SDK sớm trong phạm vi thích hợp

Ví dụ một ứng dụng Vite trong lab đã cài và quản lý phiên bản `@datadog/browser-rum`:

```javascript
import { datadogRum } from '@datadog/browser-rum';

const releaseVersion = import.meta.env.VITE_APP_VERSION;

datadogRum.init({
  applicationId: '<APPLICATION_ID>',
  clientToken: '<CLIENT_TOKEN>',
  site: '<DATADOG_SITE>',

  service: 'storefront-web',
  env: 'lab',
  version: releaseVersion,

  sessionSampleRate: 100,
  sessionReplaySampleRate: 0,
  trackResources: true,
  trackUserInteractions: true,

  trackingConsent: 'not-granted',
  defaultPrivacyLevel: 'mask',
});

export function applyObservabilityPreference(allowed) {
  datadogRum.setTrackingConsent(
    allowed ? 'granted' : 'not-granted'
  );
}
```

Thay application/site/client token bằng cấu hình lab đúng. Hàm preference cần nối với luồng lựa chọn thực tế của ứng dụng. Sự kiện trước khi SDK khởi tạo hoặc khi chưa được phép thu có thể không xuất hiện. [Browser client-side setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/setup/client/), [Browser advanced configuration](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/advanced_configuration/).

Đặt `sessionReplaySampleRate: 0` không tắt việc thu lỗi RUM. Source map cũng không đòi hỏi phải có Session Replay để giải mã một stack phù hợp.

Giá trị 100% ở đây phục vụ xác minh trong lab. Khi áp dụng thực tế, cần chọn sampling theo lưu lượng và mục tiêu, đồng thời biết phiên nào có thể không được thu.

### 3.2. Dùng một release ID được quản lý từ build

Ví dụ:

```text
service = storefront-web
env     = lab
version = web-2026.11.29-build1042
```

Dùng cùng release ID trong các bước cần tham chiếu bản build. Không lấy “latest” làm định danh chung cho nhiều bundle khác nhau nếu cần phân biệt mã nguồn.

Vite thay các biến `import.meta.env` theo cơ chế build; biến có tiền tố `VITE_` được đưa vào mã phía client. Vì vậy, `VITE_APP_VERSION` có thể dùng cho metadata công khai của build, nhưng không đặt API key upload vào một biến `VITE_`. [Vite: Env Variables and Modes](https://vite.dev/guide/env-and-mode).

Đối với lab, pipeline cần kiểm tra release ID không rỗng trước build. Đừng để code fallback âm thầm thành `unknown`, rồi dùng một version khác để upload source maps.

### 3.3. Tách client token và khóa upload

Browser sử dụng client token cho SDK. CI dùng thông tin xác thực dành cho upload artifact, lưu trong cơ chế secret của CI. Không nhúng API key hoặc application key quản trị vào frontend.

Nếu có thêm Browser Logs SDK, cấu hình của nó là một đường thu riêng; nó có thể chạy độc lập với RUM. Không suy rằng bật RUM đồng nghĩa đã thu mọi log trình duyệt. [Browser Log Collection](https://docs.datadoghq.com/logs/log_collection/javascript/).

Cần nhất quán `service` và `version` giữa các nguồn mà bạn muốn đối chiếu. Mỗi nguồn vẫn có sampling, routing và giới hạn riêng.

## 4. Báo lỗi đã được xử lý mà không làm mất stack gốc

### 4.1. Ưu tiên truyền đối tượng Error

Ví dụ tính giỏ hàng trong ứng dụng:

```javascript
import { datadogRum } from '@datadog/browser-rum';

export function calculateCartTotal(items) {
  if (!Array.isArray(items)) {
    throw new TypeError('Cart items must be an array');
  }

  return items.reduce(
    (total, item) => total + item.unitPrice * item.quantity,
    0
  );
}

export function calculateCartForDisplay(items) {
  try {
    return {
      ok: true,
      total: calculateCartTotal(items),
    };
  } catch (caught) {
    const error = caught instanceof Error
      ? caught
      : new Error('Unexpected cart calculation failure');

    datadogRum.addError(error, {
      feature: 'cart',
      operation: 'calculate_total',
      recovery: 'fallback',
    });

    return {
      ok: false,
      total: null,
    };
  }
}
```

`addError(error, context)` cho phép báo lỗi đã bắt cùng bối cảnh. Trong ví dụ, fallback tiếp tục được trả cho UI; telemetry bổ sung không thay thế logic phục hồi. [Thu lỗi thủ công](https://docs.datadoghq.com/error_tracking/frontend/collecting_browser_errors/).

Đối tượng Error chứa các thông tin như tên, message và stack khi môi trường cung cấp. Chỉ gửi một chuỗi có thể làm mất bằng chứng về nơi lỗi gốc được tạo. [MDN: Error](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Error).

So sánh:

```javascript
// Giữ đối tượng gốc và stack khi đã có Error.
datadogRum.addError(caughtError, {
  operation: 'calculate_total',
});

// Chỉ có thông điệp tổng quát; có thể thiếu stack nguồn hữu ích.
datadogRum.addError('Cart failed');
```

Nếu giá trị bị throw không phải Error, việc tạo Error tại điểm bắt chỉ cho vị trí mới ở điểm báo. Không giả vờ nó chứa stack của vị trí throw trước đó. Tốt hơn là chuẩn hóa cách tạo exception trong phần mã mình kiểm soát.

### 4.2. Context nên hữu hạn và có mục đích

Thông tin phù hợp trong ví dụ:

| Thuộc tính | Giá trị minh họa | Lợi ích |
| --- | --- | --- |
| `feature` | `cart` | Khoanh vùng chức năng |
| `operation` | `calculate_total` | Biết công việc đang thực hiện |
| `recovery` | `fallback` | Biết có phục hồi hay không |
| `payment_provider` | Một tên provider đã chuẩn hóa | Điều tra nhánh tích hợp nếu liên quan |
| `http_status` | 503 | Bối cảnh trạng thái phản hồi khi có |

Không đưa toàn bộ giỏ, email, token hoặc response body vào context chỉ vì dễ làm. Error message có ID hoặc giá trị biến đổi liên tục cũng gây khó đọc và khó so sánh.

Một message ổn định như `Cart summary request failed` và các trường được kiểm soát thường hữu ích hơn chuỗi ghép đầy đủ URL, người dùng và payload.

### 4.3. Đặt một điểm sở hữu việc báo lỗi

Một lỗi có thể đi qua nhiều lớp:

```text
HTTP client
→ service frontend
→ component
→ global handler
```

Nếu mỗi lớp đều báo rồi rethrow, dữ liệu có thể tăng nhiều lần cho cùng một thất bại. Tổ chức quy ước:

- Lớp nào thực sự xử lý thì quyết định có báo hay không.
- Lớp chỉ truyền lỗi lên không mặc định báo thêm.
- Bối cảnh nghiệp vụ được gắn ở nơi hiểu hoạt động.
- Hạn chế đồng thời `console.error`, `addError` và rethrow cho cùng mục đích thu thập.

Không dùng dedup chỉ dựa vào message để gộp mọi sự kiện, vì hai lỗi cùng message có thể xảy ra ở hai vị trí khác nhau.

## 5. HTTP lỗi và lỗi JavaScript cần được phân biệt

### 5.1. Fetch không tự reject vì mọi status lỗi

`fetch()` có thể trả Response cho HTTP 404 hoặc 503; cần kiểm tra `response.ok` hoặc status nếu ứng dụng muốn biến chúng thành thất bại. Rejection còn có các nguyên nhân khác như lỗi mạng. [MDN: Using Fetch](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch).

Browser RUM từ các phiên bản hiện đại không tự biến mọi Fetch/XHR thất bại thành RUM error; request vẫn có thể được thu dưới dạng resource với trạng thái. Nếu cần error event ứng dụng, báo có chủ đích. [Browser SDK upgrade: RUM errors](https://docs.datadoghq.com/real_user_monitoring/guide/browser-sdk-upgrade/).

Ví dụ:

```javascript
import { datadogRum } from '@datadog/browser-rum';

export async function loadCartSummary() {
  try {
    const response = await fetch('/api/cart/summary');

    if (!response.ok) {
      const error = new Error('Cart summary request failed');
      error.name = 'CartSummaryHttpError';

      datadogRum.addError(error, {
        feature: 'cart',
        operation: 'load_summary',
        http_status: response.status,
      });

      return { ok: false };
    }

    return {
      ok: true,
      value: await response.json(),
    };
  } catch (caught) {
    const error = caught instanceof Error
      ? caught
      : new Error('Cart summary could not be loaded');

    datadogRum.addError(error, {
      feature: 'cart',
      operation: 'load_summary',
    });

    return { ok: false };
  }
}
```

Ví dụ chủ động báo thất bại của một tác vụ quan trọng. Nó không yêu cầu tạo error cho mọi status của mọi endpoint; cần chính sách theo ngữ nghĩa ứng dụng, chẳng hạn một response 404 có thể là tình huống dự kiến.

Stack của `CartSummaryHttpError` xác định điểm frontend phát hiện thất bại. Nó không tự chứa stack của backend gây 503. Muốn điều tra backend, cần request correlation/APM hoặc logs phù hợp.

### 5.2. Đừng biến nguồn lỗi thành một thùng chung

Một error event custom và resource event của cùng request phục vụ hai góc nhìn khác nhau. Chúng không nhất thiết là “thu trùng sai”; điều quan trọng là không cộng chúng như hai người dùng hoặc hai nghiệp vụ thất bại.

Tương tự, một console error dạng chuỗi có thể thiếu stack đủ hữu ích. Source map không thể tạo lại vị trí chương trình gốc nếu telemetry không cung cấp frame để ánh xạ.

## 6. Framework có thể bắt lỗi trước global handler

### 6.1. React Error Boundary là một điểm instrument

React Error Boundary có thể bắt lỗi render trong cây con và hiển thị fallback. Nó không bắt mọi loại lỗi, chẳng hạn mọi event handler, mọi tác vụ bất đồng bộ hoặc lỗi trong chính boundary. [React: Catching rendering errors](https://react.dev/reference/react/Component#catching-rendering-errors-with-an-error-boundary).

Nếu ứng dụng đã có boundary, có thể thêm báo lỗi ở hook tương ứng:

```javascript
componentDidCatch(error, info) {
  datadogRum.addError(error, {
    feature: 'cart',
    recovery: 'error_boundary',
    react_component_stack: info.componentStack,
  });
}
```

Đây là phần bổ sung vào boundary hiện có, chưa phải toàn bộ component. Nó giữ Error gốc cho JavaScript stack và đưa component stack vào context để điều tra. Không mặc định mọi chuỗi trong context đều được giải mã như `error.stack`.

Datadog có hướng dẫn riêng cho việc instrument boundary, gồm cách biểu diễn component stack và cause. Chọn cách phù hợp với SDK/framework đang dùng thay vì chồng thêm nhiều handler cùng báo một lỗi. [React error boundaries trong Datadog](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/collecting_browser_errors/).

### 6.2. Môi trường phát triển có thể khác production

Trong dev, framework hoặc công cụ có thể hiển thị thêm lỗi, dùng source map trực tiếp và chạy các đường kiểm tra riêng. Một lỗi đã đọc được khi chạy dev server không chứng minh pipeline source maps cho bundle production đã đúng.

Bài xác minh phải dùng bản build đã minify, đúng đường phân phối và phiên bản SDK dự định dùng. Nếu không, người học có thể tưởng source map upload hoạt động trong khi trình duyệt chỉ đang chạy mã nguồn dev dễ đọc sẵn.

## 7. Source map làm gì và không làm gì?

### 7.1. Ánh xạ vị trí mã đã biến đổi về vị trí nguồn

Trong quá trình build, TypeScript/JSX có thể được chuyển sang JavaScript, bundle và minify. Một dòng nguồn không còn tương ứng trực tiếp với một dòng trong file triển khai.

Source map ghi quan hệ giữa vị trí sinh ra và vị trí nguồn; các trường phổ biến gồm `sources`, `names`, `mappings` và `sourcesContent`. [Đặc tả source map ECMA-426](https://tc39.es/ecma426/).

Ví dụ minh họa:

```text
Stack được thu:
  n (https://static.lab.example.com/assets/cart.a1b2.js:1:18204)

Sau khi ghép đúng source map:
  calculateCartTotal (src/cart/calculateTotal.ts:42:11)
```

Tên hàm và dòng trên chỉ minh họa kết quả mong muốn, không phải một map có thật. Khi thực hành, đối chiếu vị trí hiện ra với mã nguồn của chính build đã dùng.

### 7.2. Source map không chứa trạng thái runtime đầy đủ

Map không khôi phục:

- Giá trị mọi biến tại thời điểm lỗi.
- Request/response chưa được thu.
- Một session chưa được gửi.
- Mã nguồn chính xác nếu map thuộc build khác.
- Nguyên nhân backend chỉ từ stack frontend.
- Lịch sử thao tác trước lỗi nếu chưa có dữ liệu tương ứng.

Nếu muốn biết đối số khiến hàm thất bại, cần bối cảnh ứng dụng thích hợp hoặc tái hiện với dữ liệu thử. Không đưa mọi dữ liệu runtime vào telemetry để bù cho việc thiếu quy trình điều tra.

### 7.3. Mã nguồn và bundle phải thuộc cùng artifact

Build hai lần từ cùng commit có thể cho kết quả khác nếu dependency, biến môi trường, plugin hoặc cấu hình khác. Do đó, lấy source map từ một build “gần giống” không đủ.

Một nguyên tắc vận hành:

```text
Build một lần
→ giữ bundle và source map đi cùng nhau
→ thực hiện các biến đổi cần thiết theo thứ tự đã định
→ upload và triển khai đúng bộ artifact đó
```

Nếu build lại sau khi upload, cần đối xử như một artifact mới và xác minh lại. Không dùng việc hash tên file trông giống nhau làm bằng chứng duy nhất.

## 8. Sinh source maps trong build

### 8.1. Ví dụ Vite với source map tách file

```javascript
// vite.config.js
import { defineConfig } from 'vite';

export default defineConfig({
  build: {
    sourcemap: 'hidden',
  },
});
```

Vite có các lựa chọn `true`, `inline` và `hidden`. `hidden` tạo map tách file nhưng không thêm comment tham chiếu map vào bundle như chế độ thông thường. [Vite build.sourcemap](https://vite.dev/config/build-options#build-sourcemap).

Điều này không tự ngăn server phục vụ file `.map`. Nếu đóng gói toàn bộ `dist` lên public CDN, map vẫn có thể hiện diện. Muốn giữ map ngoài phạm vi public, tổ chức bước đóng gói/triển khai phù hợp sau khi đã giữ artifact cần thiết cho upload.

Không đưa API key vào cấu hình thay thế biến frontend. Một secret dùng khi build chỉ nên đi tới công cụ upload, không đi vào `define`, context RUM hay file JavaScript được phục vụ.

### 8.2. Kiểm tra đầu ra trước upload

Ví dụ bố cục:

```text
dist/
  index.html
  assets/
    index.a1b2.js
    index.a1b2.js.map
    cart.c3d4.js
    cart.c3d4.js.map
```

Cần xác nhận:

1. Có map cho các chunk có thể gây lỗi.
2. Map có thông tin ánh xạ có ích.
3. Mã nguồn cần thiết được đưa vào theo yêu cầu công cụ.
4. Bundle và map thuộc cùng lượt build.
5. Không bỏ quên lazy chunk chỉ tải ở một route.
6. Đường dẫn output khớp cách sẽ triển khai.

Datadog yêu cầu source maps có `sourcesContent` trong hướng dẫn upload JavaScript và có giới hạn kích thước artifact. Kiểm tra giới hạn hiện hành khi bundle lớn; không đợi đến production mới phát hiện upload bị từ chối. [Upload JavaScript Source Maps](https://docs.datadoghq.com/real_user_monitoring/guide/upload-javascript-source-maps/).

Với TypeScript hoặc nhiều tầng biến đổi, phải duy trì chuỗi source map qua các công cụ. Chỉ bật một tùy chọn trong compiler đầu tiên chưa chứng minh map cuối cùng vẫn trỏ về file TypeScript gốc.

## 9. Chọn một phương thức ghép source map

Datadog hiện hỗ trợ Debug ID và cách dựa trên service/version/path. Chọn theo khả năng SDK, build và hệ thống hiện có; không trộn các tham số của hai cách trong cùng lượt upload.

| Cách | Khóa liên kết chính | Điểm cần giữ đúng |
| --- | --- | --- |
| Debug ID | Định danh gắn vào bundle tương ứng | SDK gửi được ID; ID/artifact upload khớp bundle triển khai |
| Service/version/path | Danh tính event và URL/path bundle | Service, release version và đường phân phối khớp |

Debug ID được Datadog khuyến nghị cho cấu hình mới. Tài liệu hiện yêu cầu RUM Browser SDK 7.6.0+ hoặc Browser Logs SDK 7.10.0+ cho đường tương ứng; build plugin có yêu cầu phiên bản riêng. [Source Maps build plugin](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/build_plugins/source_maps/).

Metadata service/version vẫn có ích để tìm release và đội sở hữu dù dùng Debug ID. Debug ID giải quyết liên kết artifact, không thay thế mọi bối cảnh vận hành.

## 10. Phương án A: Debug ID trong CI

### 10.1. Chuỗi bước

Giả sử CI đã cài phiên bản `datadog-ci` được cố định và phù hợp; các lệnh dưới được thực hiện trong project lab, không phải ở máy người dùng production.

```bash
export VITE_APP_VERSION=web-2026.11.29-build1042

npm ci
npm run build

datadog-ci sourcemaps inject ./dist/assets

# Tao lai SRI/compression/signature neu quy trinh co su dung.
# Khong thay doi noi dung JavaScript sau buoc inject.

datadog-ci sourcemaps upload ./dist/assets --debug-id
```

Công cụ upload lấy khóa từ môi trường CI, chẳng hạn `DD_API_KEY`; cấu hình `DD_SITE` theo site đích. Giá trị secret được hệ thống CI cấp, không ghi trực tiếp trong script hoặc in ra log. [Datadog CI authentication](https://github.com/DataDog/datadog-ci), [Sourcemaps command](https://raw.githubusercontent.com/DataDog/datadog-ci/master/packages/base/src/commands/sourcemaps/README.md).

Đường CLI Debug ID hiện yêu cầu `datadog-ci` 5.24.0+ theo tài liệu. Không truyền `--service`, `--release-version` hoặc `--minified-path-prefix` cùng `--debug-id`. [Upload source maps bằng Debug ID](https://docs.datadoghq.com/real_user_monitoring/guide/upload-javascript-source-maps/).

`inject` thay đổi bundle/map tại chỗ. Việc inject phải diễn ra trước các artifact phụ thuộc byte như SRI, file nén, chữ ký hoặc checksum; bộ JavaScript đã inject dùng để upload cũng phải là bộ được triển khai. [Sourcemaps command reference](https://raw.githubusercontent.com/DataDog/datadog-ci/master/packages/base/src/commands/sourcemaps/README.md).

Đừng chạy inject sau khi đã phát hành bundle lên CDN, rồi chỉ upload map mới trong CI. Trình duyệt lúc đó vẫn có thể chạy file không chứa ID cần thiết.

### 10.2. Plugin build là lựa chọn thay cho lệnh inject/upload riêng

Với bundler được hỗ trợ, Datadog build plugin có thể inject Debug ID và upload trong build. Ví dụ phần cấu hình cho Vite:

```javascript
import { defineConfig } from 'vite';
import { datadogVitePlugin } from '@datadog/vite-plugin';

export default defineConfig({
  build: {
    sourcemap: 'hidden',
  },
  plugins: [
    datadogVitePlugin({
      auth: {
        apiKey: process.env.DATADOG_API_KEY,
        site: 'datadoghq.com',
      },
      sourcemaps: {
        debugId: true,
        upload: true,
        bailOnError: true,
      },
    }),
  ],
});
```

Mẫu này dùng đường plugin, không đồng thời yêu cầu pipeline phía trên. Thay site đúng tổ chức và quản lý phiên bản plugin phù hợp; hỗ trợ Debug ID của build plugin được tài liệu ghi từ 3.3.0+. [Datadog build plugins](https://github.com/DataDog/build-plugins).

`bailOnError: true` minh họa chính sách coi lỗi upload là lỗi build trong lab. Tổ chức có thể chọn chính sách phát hành khác, nhưng phải làm lỗi upload hiển thị và có người xử lý; không để việc “build thành công” che mất artifact quan sát bị thiếu.

Plugin upload không thay thế việc cấu hình bundler sinh map. Kiểm tra cả hai đầu thay vì chỉ thấy plugin trong file cấu hình rồi cho rằng đã hoàn tất.

## 11. Phương án B: ghép theo service, release version và path

Phù hợp khi hệ thống đang dùng đường ghép này hoặc chưa đáp ứng yêu cầu Debug ID. Bộ artifact của phương án này cần được build theo cấu hình phù hợp, không phải bundle đã inject Debug ID rồi chuyển tùy tiện sang cách khác.

### 11.1. Service và version phải khớp event

Ví dụ event từ runtime:

```text
service: storefront-web
version: web-2026.11.29-build1042
bundle URL:
  https://static.lab.example.com/assets/cart.c3d4.js
```

Nếu upload từ thư mục `dist/assets`:

```bash
datadog-ci sourcemaps upload ./dist/assets \
  --service storefront-web \
  --release-version web-2026.11.29-build1042 \
  --minified-path-prefix https://static.lab.example.com/assets
```

CLI ghép đường tương đối của file trong thư mục được quét với prefix đã chỉ định. Service và release version phải khớp dữ liệu event tương ứng. [Sourcemaps upload reference](https://raw.githubusercontent.com/DataDog/datadog-ci/master/packages/base/src/commands/sourcemaps/README.md).

Đây là ví dụ khác với phương án Debug ID. Không copy cả hai đoạn vào một job rồi upload cùng bộ artifact hai cách mà không xác định cơ chế đang dùng.

### 11.2. Thư mục gốc và prefix phải được chọn cùng nhau

| Thư mục upload | File tương đối | Prefix | URL được kỳ vọng |
| --- | --- | --- | --- |
| `dist/assets` | `cart.c3d4.js` | `https://static.lab.example.com/assets` | `https://static.lab.example.com/assets/cart.c3d4.js` |
| `dist` | `assets/cart.c3d4.js` | `https://static.lab.example.com` | Cùng URL trên |
| `dist` | `assets/cart.c3d4.js` | `https://static.lab.example.com/assets` | Có nguy cơ dư đoạn `assets/assets` |

Bảng minh họa cách lập đường dẫn, không phải mọi rewrite CDN đều được suy ra từ filesystem. Lấy URL từ stack hoặc request thực tế của trình duyệt để đối chiếu.

Nếu CDN đổi domain hoặc asset có base path khác, mở lại quy tắc mapping. Một prefix đúng ở localhost có thể sai khi đi qua CDN.

### 11.3. Release không phải nhãn để tái sử dụng tùy ý

Giả sử upload version `build1042` cho một bundle, sau đó rebuild mã khác nhưng vẫn dùng cùng version. Bạn đã làm mất tính phân biệt của khóa ghép.

Datadog lưu ý upload lại source map cùng version không đơn giản ghi đè bản cũ. Cần quản lý release artifact bất biến và thay định danh khi nội dung build thay đổi. [Lưu ý upload lại source maps](https://docs.datadoghq.com/real_user_monitoring/guide/upload-javascript-source-maps/).

Với rollback, triển khai lại artifact đã lưu cùng metadata của artifact đó. Không đổi `version` thành tên release mới chỉ vì job rollback vừa chạy, trong khi nội dung JavaScript vẫn là build cũ.

### 11.4. Source code context và repository links là lớp bổ sung

Giải mã file/line, hiển thị đoạn source và mở repository là các trải nghiệm có điều kiện cấu hình khác nhau. Datadog có Source Code Context plugin để gắn metadata phục vụ hiển thị source trong Error Tracking; source maps vẫn cung cấp phần ánh xạ. [Source Code Context](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/build_plugins/source_code_context/).

Nếu stack đã ra file nguồn nhưng thiếu liên kết repository, hãy kiểm tra metadata Git và tích hợp code thay vì kết luận toàn bộ source map sai.

## 12. Xác minh bằng một lỗi trong bundle minified

### 12.1. Không chỉ kiểm tra log upload

Cần ba bằng chứng độc lập:

| Bằng chứng | Điều nó chứng minh |
| --- | --- |
| Job upload thành công, có artifact đúng | Đường artifact đã gửi dữ liệu theo cấu hình |
| Error event từ build triển khai | Đường telemetry hoạt động và có stack |
| Frame giải mã trỏ đúng file/vị trí | Hai đường đã nối đúng cho lỗi kiểm chứng |

Trang RUM Debug Symbols cho phép xem các debug symbols đã upload và hỗ trợ điều tra stack chưa giải mã. Đó là nơi kiểm tra phía Datadog, bổ sung cho log CI. [RUM Debug Symbols](https://docs.datadoghq.com/real_user_monitoring/guide/debug-symbols/).

Một lệnh `find` kiểm tra file local không chứng minh Datadog đã nhận artifact. Ngược lại, có một map trên UI chưa chứng minh map đó thuộc bundle browser đang chạy.

### 12.2. Tạo lỗi lab từ code ứng dụng

Ví dụ thêm một nút kiểm chứng trong môi trường lab:

```javascript
import { datadogRum } from '@datadog/browser-rum';

export function triggerLabSourceMapError() {
  try {
    throw new Error('Lab frontend source-map verification');
  } catch (error) {
    datadogRum.addError(error, {
      feature: 'observability_lab',
      operation: 'verify_source_map',
    });
  }
}
```

Gắn hàm vào nút thử trong ứng dụng lab và build theo pipeline đã chọn. Lỗi được tạo trong code của bundle, giúp có frame thuộc artifact cần xác minh.

Nếu chỉ gõ `throw new Error()` trong DevTools Console, stack có thể trỏ tới đoạn code nhập tay, không nằm trong bundle được map. Trường hợp đó không kiểm chứng đúng đường source map của ứng dụng.

Thông điệp lỗi thử không chứa dữ liệu người dùng. Sau xác minh, bỏ cơ chế kích hoạt khỏi bản phát hành không cần nó theo quy trình ứng dụng.

### 12.3. Kiểm tra trong RUM/Error Tracking

Trong ứng dụng đúng:

1. Chọn môi trường, version và time range của lần thử.
2. Chọn loại Error event trong RUM Explorer.
3. Tìm thông điệp lỗi lab.
4. Xem source, type, message và stack gốc.
5. Kiểm tra frame thuộc bundle đã triển khai.
6. Xem kết quả giải mã và đối chiếu mã nguồn của artifact.
7. Kiểm tra issue nếu đủ điều kiện Error Tracking.
8. Mở session/view, resource hoặc replay khả dụng để có thêm bối cảnh.

Ví dụ query khi các attribute tương ứng có sẵn:

```text
service:storefront-web env:lab version:web-2026.11.29-build1042
@error.message:"Lab frontend source-map verification"
```

Chọn Error trong bộ chọn loại sự kiện thay vì tìm trên toàn bộ session rồi nhầm message không có trong phạm vi đó. [Search RUM Events](https://docs.datadoghq.com/real_user_monitoring/explorer/search/).

Với Debug ID, kiểm tra bundle và artifact đúng ID theo công cụ đang dùng. Với service/version/path, so chính xác ba thành phần; không chỉ nhìn một tên release tương tự.

## 13. Khi chỉ thấy “Script error.”

Một script tải khác origin có thể bị trình duyệt hạn chế chi tiết lỗi. `crossorigin` và response CORS của nơi phục vụ script ảnh hưởng khả năng nhìn lỗi, khác với việc đã có source maps trên Datadog. [MDN: crossorigin](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/crossorigin).

Ví dụ cho một classic script trong lab:

```html
<script
  src="https://static.lab.example.com/assets/app.a1b2.js"
  crossorigin="anonymous">
</script>
```

Phía server/CDN phục vụ file phải trả chính sách CORS thích hợp, ví dụ cho origin ứng dụng được phép:

```http
Access-Control-Allow-Origin: https://shop.lab.example.com
```

Đây là ví dụ để giải thích hai phía cần tương thích, không phải chỉ dẫn thêm header tùy tiện cho mọi API. CORS là cơ chế browser dựa trên header và origin. [MDN: CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS).

Trình tự điều tra:

1. Xác định script và origin thực tế.
2. Kiểm tra cách script được tải.
3. Kiểm tra response header trên file đang được browser nhận.
4. Xác nhận browser có cung cấp filename/line/stack sau khi cấu hình đúng.
5. Sau đó mới tiếp tục kiểm tra source map.

Nếu telemetry chỉ có thông điệp mơ hồ và thiếu frame, upload thêm map không tự bổ sung những chi tiết bị browser chặn.

## 14. Lọc nhiễu và giữ dữ liệu chẩn đoán cần thiết

### 14.1. beforeSend hoạt động trước khi gửi event

Datadog cho phép chỉnh một số thuộc tính, bổ sung context hoặc bỏ một số event trong `beforeSend`. Chỉ sửa các field được hỗ trợ và kiểm tra hành vi với phiên bản SDK thực tế. [Enrich and Control RUM Data](https://docs.datadoghq.com/real_user_monitoring/guide/enrich-and-control-rum-data/).

Ví dụ chọn bỏ một lỗi lab đã biết, sau khi đã thống nhất chính sách:

```javascript
beforeSend(event) {
  const isExpectedLabNoise =
    event.type === 'error' &&
    event.error.message === 'Expected lab-only cancellation';

  if (isExpectedLabNoise) {
    return false;
  }

  return true;
}
```

Đây là ví dụ khớp hẹp. Không lọc mọi lỗi có chữ `TypeError`, mọi lỗi mạng hoặc mọi message chứa “cancel” nếu chưa biết ý nghĩa. Một filter quá rộng có thể làm dashboard đẹp hơn bằng cách mất bằng chứng.

Không thay đổi tùy tiện stack/URL/metadata dùng ghép artifact chỉ để xóa một chuỗi; cần giữ khả năng map và kiểm tra lại kết quả sau redaction.

### 14.2. Ignore issue khác với ngừng thu RUM error

Đưa một issue vào trạng thái bỏ qua hoặc áp rule trong Error Tracking không tự tương đương việc không gửi RUM error event. Hai luồng có ý nghĩa quản lý khác nhau; muốn loại ở nguồn cần cơ chế phù hợp như `beforeSend` theo phạm vi. [Collecting Browser Errors](https://docs.datadoghq.com/error_tracking/frontend/collecting_browser_errors/).

Vì vậy, hãy ghi rõ mục tiêu:

```text
Không muốn thông báo về issue này
≠ không muốn nhóm issue
≠ không muốn giữ session
≠ không muốn thu event ở browser
```

Chọn cơ chế theo điều cần đạt, tránh thay đổi nhiều lớp cùng lúc rồi không biết dữ liệu biến mất ở đâu.

### 14.3. Đếm tác động theo phiên, không chỉ theo event

Một session có thể phát 1.000 lỗi do vòng lặp. Một nghìn error events không tự có nghĩa 1.000 khách hàng bị ảnh hưởng.

Khi triage, đặt các thông tin cạnh nhau:

- Số lần lỗi và số session/view liên quan.
- Version và thời điểm bắt đầu tăng.
- Phân bố browser/device.
- Hành động hoặc chức năng bị ảnh hưởng.
- Khả năng phục hồi và kết quả nghiệp vụ.
- Mức độ tin cậy của dữ liệu thu/giữ.

Source map giúp xác định vị trí mã, còn quyết định ưu tiên cần cả tác động người dùng và ngữ cảnh vận hành.

## 15. Chẩn đoán source map theo từng lớp

| Hiện tượng | Nguyên nhân cần kiểm tra | Bằng chứng nên lấy |
| --- | --- | --- |
| Không có error event | SDK chưa chạy, chưa cho phép thu, sampling hoặc đường gửi lỗi | Cấu hình, intake request và phiên lab |
| Có event nhưng không có stack | Gửi chuỗi, browser hạn chế hoặc giá trị lỗi không có frame | Đối tượng lỗi và nguồn tạo |
| Lỗi thủ công không xuất hiện | Điểm catch không chạy hoặc cấu hình collection | Thao tác lab và đường code |
| Chỉ thấy Script error. | Hạn chế cross-origin | Script tag và response CORS |
| Có map nhưng vẫn minified | Sai artifact hoặc khóa ghép | Bundle browser, Debug ID hoặc service/version/path |
| Chỉ một lazy route không giải mã | Thiếu chunk/map của route | Danh sách artifact của build |
| Debug ID không xuất hiện | SDK chưa hỗ trợ hoặc bundle chưa inject | Phiên bản SDK và file triển khai |
| Upload thành công nhưng không tìm đúng map | Sai site/application/định danh hoặc tìm sai phạm vi | Cấu hình upload và Debug Symbols |
| Tên file nguồn sai dòng | Map khác build hoặc biến đổi sau build | Chuỗi artifact và checksum nội bộ |
| Chỉ thiếu code context/repo link | Thiếu metadata bổ sung | Source Code Context/Git integration |
| Có quá nhiều bản sao lỗi | Nhiều lớp cùng báo | Đường catch, console, addError và rethrow |
| Sau release lỗi giảm về 0 đột ngột | Hết lỗi hoặc mất thu thập | Lượng session/view và tín hiệu health |

Một thứ tự kiểm tra hữu ích:

```text
1. Có event không?
2. Event có frame hữu ích không?
3. Frame thuộc bundle nào?
4. Bundle đang dùng cách ghép nào?
5. Artifact có ở đúng site không?
6. Khóa ghép và nội dung có khớp không?
7. Frame giải mã có đúng nguồn của build không?
```

Đừng bắt đầu bằng cách rebuild và upload lại mọi map. Nếu browser vẫn giữ bundle cũ trong cache, rebuild mới có thể làm tình hình khó đối chiếu hơn. Trước hết xác định file đang chạy.

## 16. Bài thực hành có thể lặp lại

### 16.1. Phạm vi và chuẩn bị

Dùng một ứng dụng web lab, chọn một đường build được hỗ trợ và một phương thức ghép source map.

Ghi lại:

| Mục | Ví dụ |
| --- | --- |
| Service | `storefront-web` |
| Môi trường | `lab` |
| Release | `web-2026.11.29-build1042` |
| Bundler | Vite với cấu hình map phù hợp |
| SDK | Phiên bản đã kiểm tra hỗ trợ |
| Phương thức ghép | Debug ID hoặc service/version/path |
| Vị trí triển khai | Domain/path lab cụ thể |
| Lỗi thử | `Lab frontend source-map verification` |

Không dùng lỗi có dữ liệu cá nhân để làm mẫu. Chuẩn bị đủ quyền xem application và artifact upload trong môi trường lab.

### 16.2. Lần A: lỗi chưa xử lý

Tạo một thao tác lab gây exception chưa xử lý từ code bundle sau khi SDK đã hoạt động. Xác nhận error event và stack. Quan sát nó có trở thành issue tương ứng hay không.

Mục tiêu là thấy đường tự động, không thêm handler global mới cùng lúc. Ghi lại source và vị trí frame.

### 16.3. Lần B: lỗi được catch

Cho cùng tác vụ được catch và trả fallback. So sánh khi không báo thủ công với khi `addError` được gọi ở điểm xử lý.

Mục tiêu là nhận ra “ứng dụng không crash” không đồng nghĩa không có thất bại đáng quan sát. Đồng thời xác nhận không báo cùng lỗi nhiều lần từ các lớp khác.

### 16.4. Lần C: source map đúng artifact

Build bản minified với map, upload theo cách đã chọn và triển khai đúng artifact. Kích hoạt lỗi thử trong ứng dụng, rồi xem frame giải mã.

Kết quả cần ghi:

```text
Event đã nhận: có
Stack thuộc bundle lab: có
Artifact đã upload: có
Khóa ghép khớp: có
Frame nguồn trỏ đúng file của build: có
```

Một thông báo “upload completed” chưa đủ thay cho các dòng còn lại.

### 16.5. Lần D: tạo một mismatch có kiểm soát

Trong một build lab riêng, cố ý dùng metadata/path không khớp ở phương án service/version, hoặc dùng bundle không cùng bộ Debug ID theo thiết kế thực hành. Đừng sửa artifact production.

Dự đoán triệu chứng trước khi chạy:

```text
Error event vẫn có thể xuất hiện
nhưng source map không được chọn đúng
hoặc stack chưa giải mã như kỳ vọng
```

Dùng quy trình chẩn đoán để xác định đúng lớp. Sau đó tạo một build/định danh lab hợp lệ mới theo chính sách artifact, không ghi đè mù bản phát hành cũ.

### 16.6. Kết thúc

Khôi phục cấu hình lab, bỏ nút tạo lỗi nếu không còn dùng, dừng các tác vụ thử và lưu ghi chép về artifact/metadata. Một người khác cần có thể tái hiện xác minh chỉ từ build ID, đường triển khai và kịch bản thử.

Không tuyên bố hoàn tất vì không còn thấy lỗi. Hoàn tất bài thực hành khi đã chứng minh được một error event từ bundle minified đi đến đúng vị trí mã nguồn.

## 17. Những quy ước nên đưa vào quy trình phát hành

1. Mỗi build có định danh rõ và giữ bundle/map đi cùng nhau.
2. Chọn một phương thức ghép được SDK/build hỗ trợ.
3. Dùng phiên bản công cụ được quản lý thay vì thay đổi ngẫu nhiên giữa các job.
4. Upload trước khi cần điều tra lỗi của release mới.
5. Thực hiện inject trước SRI/compression/chữ ký nếu dùng Debug ID.
6. Không sửa JavaScript sau khi đã chốt artifact quan sát và triển khai.
7. Có một phép kiểm chứng lab/canary dùng lỗi từ code thực.
8. Gắn owner cho bước upload và xử lý lỗi pipeline.
9. Giữ chính sách map/source phù hợp với phạm vi truy cập.
10. Xác nhận collection vẫn hoạt động sau thay đổi filter, SDK hoặc release.

Đây là đề xuất vận hành cho bài học. Có thể điều chỉnh theo quy trình của tổ chức, nhưng phải giữ được quan hệ kiểm chứng giữa sự kiện, bundle và source map.

## 18. Tự kiểm tra cách hiểu

1. **Có source map upload rồi thì mọi lỗi sẽ có stack đầy đủ không?**  
   Không. Cần event có frame phù hợp và artifact khớp; map không tạo dữ liệu runtime chưa được thu.

2. **Tại sao nên gửi Error gốc vào addError?**  
   Để giữ stack và thông tin của lỗi khi đã có, thay vì chỉ còn message tổng quát.

3. **Fetch trả HTTP 503 có tự reject promise không?**  
   Không chỉ vì status đó. Ứng dụng cần kiểm tra phản hồi và xác định cách báo thất bại.

4. **Debug ID có thay thế service/version trong mọi việc không?**  
   Nó phục vụ ghép artifact; service/version vẫn cần cho lọc, release và điều tra.

5. **Có thể inject sau khi đã sinh SRI rồi deploy nguyên mọi file không?**  
   Không nên. Inject đổi byte JavaScript nên phải tổ chức lại các artifact phụ thuộc byte.

6. **Tại sao upload từ dist với prefix /assets có thể sai?**  
   Nếu file tương đối đã có đoạn assets, đường ghép có thể bị lặp. Cần đối chiếu URL runtime.

7. **hidden source map có bảo đảm file map không public không?**  
   Không. Nó không thêm comment map vào bundle; phạm vi file được server phục vụ là việc khác.

8. **Lỗi trong DevTools Console có kiểm chứng source map bundle không?**  
   Thường không, nếu frame chỉ thuộc đoạn code nhập tay. Hãy tạo lỗi từ mã của bản build lab.

9. **Ignore issue có tự loại toàn bộ RUM error không?**  
   Không. Quản lý issue và thu event ở browser là các lớp khác nhau.

Thu thập lỗi frontend có ích khi lỗi giữ được stack và bối cảnh cần thiết; source map có ích khi nó khớp chính artifact đang chạy. Kiểm chứng cả hai đường và điểm nối sẽ giúp chuyển một dòng minified khó đọc thành vị trí mã nguồn mà đội ứng dụng có thể điều tra.
