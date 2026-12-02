# Che nội dung, giới hạn dữ liệu và xử lý consent

RUM và Session Replay có thể giúp điều tra trải nghiệm người dùng mà không cần gửi mọi nội dung người dùng nhìn thấy hoặc nhập vào. Để đạt điều đó, ứng dụng phải kiểm soát đồng thời dữ liệu DOM được ghi, metadata của events, danh tính/context và thời điểm cho phép thu.

Bài này tập trung vào Browser RUM và Browser Session Replay trong Datadog. Mục tiêu là thiết kế cấu hình có thể kiểm chứng bằng dữ liệu tổng hợp, không coi một tùy chọn masking hay một cookie banner là đủ cho mọi đường dữ liệu.

## 1. Phân biệt bốn lớp kiểm soát

| Lớp | Câu hỏi | Cơ chế thường dùng |
|---|---|---|
| Consent | Có được bắt đầu/tiếp tục thu theo quyết định của ứng dụng không? | `trackingConsent`, `setTrackingConsent` và tích hợp CMP |
| Nội dung Replay | Phần nào của giao diện được ghi, che hoặc ẩn? | Privacy level, DOM overrides và lựa chọn recording |
| Metadata RUM | URL, action name, error và custom context có dữ liệu gì? | Thiết kế schema, nhãn ổn định, `beforeSend` |
| Phạm vi/volume/lưu giữ | Thu bao nhiêu, giữ bao lâu, ai được xem? | Sampling, retention, quyền truy cập và quy trình xử lý dữ liệu |

Các lớp bổ sung cho nhau. Ví dụ:

- Replay có thể che ô nhập email nhưng email vẫn nằm trong query string.
- RUM event đã scrub URL nhưng custom action vẫn gửi nguyên form.
- Replay sampling bằng 0 vẫn có thể để RUM thu views/errors/resources.
- Trạng thái consent trong một tab chưa tự trở thành trạng thái trong mọi tab hoặc lần navigation sau.

Datadog cung cấp các cơ chế kiểm soát; ứng dụng chịu trách nhiệm lựa chọn dữ liệu, cấu hình và tích hợp quyết định của người dùng. Yêu cầu áp dụng cho sản phẩm phải được chuyển thành chính sách cụ thể của tổ chức; một đoạn code SDK không tự xác lập toàn bộ yêu cầu đó. [RUM data security](https://docs.datadoghq.com/data_security/real_user_monitoring/).

## 2. Lập bản đồ những nơi dữ liệu có thể đi ra

```mermaid
flowchart LR
    U[DOM và hoạt động người dùng] --> R[Replay recorder]
    U --> E[RUM events]
    C[Context do code cung cấp] --> E
    N[URLs và network metadata] --> E
    R --> M[Mask hoặc hide tại SDK]
    E --> F[Schema và beforeSend]
    M --> I[Đường gửi đã được cho phép]
    F --> I
    I --> D[Datadog và quyền xem dữ liệu]
```

Ngoài nội dung hiển thị trên page, kiểm tra các nguồn sau:

| Nguồn | Ví dụ dữ liệu ngoài ý muốn |
|---|---|
| URL path/query/hash | User ID, email, reset token hoặc nội dung tìm kiếm |
| Action name | Tên khách hàng lấy từ label hoặc text của phần tử |
| Custom action/global/view context | Object người dùng, cart, form hay API response đầy đủ |
| Error message/stack | Giá trị input, SQL hoặc URL có query nhạy cảm |
| Resource URL/referrer | Token ở query, đường dẫn tài liệu riêng |
| User/account identity | Email hoặc định danh trực tiếp không cần thiết |
| DOM mới được render | Thông tin xác nhận sau submit không còn nằm trong input |
| Thành phần bên thứ ba | Widget, iframe, ảnh hoặc cách render có cơ chế thu khác |

Bắt đầu bằng việc không tạo URL hoặc thông báo lỗi chứa secret. Scrubbing ở telemetry là một lớp bổ sung; dữ liệu nằm trong URL vẫn có thể đi tới server logs, browser history hoặc những SDK khác.

Không dùng việc SDK che password input làm bằng chứng rằng bản sao của password trong custom context cũng được che. Các bản sao đi qua những đường thu độc lập.

## 3. Chọn privacy level của Replay một cách tường minh

Browser Session Replay hỗ trợ các mức cấu hình chính:

| Giá trị | Ý nghĩa khái quát |
|---|---|
| `mask` | Che nội dung theo chế độ masking rộng, giữ hình dạng để điều tra |
| `mask-user-input` | Che phần lớn giá trị form, còn text khác có thể được ghi |
| `allow` | Cho phép nội dung hiển thị không bị che theo mức này, vẫn có các hạn chế riêng của SDK |

Masking của Replay được thực hiện tại SDK: nội dung đã mask không được gửi ở dạng gốc qua đường recording đó. Không thể dùng Replay để mở lại nguyên văn dữ liệu đã bị mask. [Session Replay privacy configuration](https://docs.datadoghq.com/session_replay/privacy_options/?platform=browser#configuration).

Đặt giá trị rõ trong code khi chính sách yêu cầu:

```javascript
datadogRum.init({
  // Các giá trị application/site và cấu hình khác của ứng dụng.
  defaultPrivacyLevel: 'mask'
});
```

Khối trên chỉ minh họa một tùy chọn trong lần `init` đầy đủ; không gọi `init` lần hai để đổi riêng tùy chọn.

### Kiểm tra SDK major trước khi dựa vào defaults

Migration guide v7 ghi `defaultPrivacyLevel` chuyển sang `mask-user-input`, trong khi các ví dụ/nhánh tài liệu cũ có thể nói mặc định là `mask`. Khi muốn giữ masking rộng, đặt `defaultPrivacyLevel: 'mask'` và pin phiên bản SDK để kiểm chứng. [Browser SDK v7 privacy defaults](https://docs.datadoghq.com/real_user_monitoring/guide/browser-sdk-upgrade/#new-default-for-defaultprivacylevel).

Không nâng major rồi chỉ xác nhận ứng dụng vẫn khởi động. So lại recording và event payload của những vùng nhạy cảm vì privacy defaults hoặc cách tính tên action có thể thay đổi.

### `mask-user-input` không che mọi thông tin người dùng

Một email có thể được người dùng nhập vào form rồi được render thành dòng “Đã gửi tới …” ở vùng text. Che input chưa chắc che vùng text xác nhận. Tương tự, địa chỉ giao hàng, số dư, tên tài liệu hoặc ảnh hồ sơ có thể hiển thị ngoài form.

Với màn hình có nhiều dữ liệu cá nhân, chọn default rộng hơn và mở từng vùng tĩnh đã biết cần dùng. Không áp `allow` trên một container lớn chỉ để thấy một nhãn nút.

## 4. Override DOM ở phạm vi nhỏ

Browser SDK cho phép đặt privacy bằng attribute như `data-dd-privacy="mask"` hoặc các classes privacy tương ứng. `hidden` thay vùng được chỉ định bằng một block trong recording, thay vì chỉ che text. [DOM privacy overrides](https://docs.datadoghq.com/session_replay/privacy_options/?platform=browser#override-an-html-element).

Ví dụ với dữ liệu hoàn toàn tổng hợp:

```html
<header data-dd-privacy="allow">
  <h1>Trang lab quan sát đơn hàng</h1>
  <p>Nhãn giao diện tĩnh đã được chọn để hiển thị.</p>
</header>

<section data-dd-privacy="mask">
  <p>Tên tổng hợp: FAKE_CUSTOMER_NAME_731</p>
  <input type="text" value="FAKE_INPUT_VALUE_924" aria-label="Dữ liệu lab">
</section>

<section data-dd-privacy="hidden">
  <p>FAKE_PRIVATE_PANEL_512</p>
</section>
```

Privacy override chỉ ảnh hưởng cách SDK thu recording, không phải thuộc tính CSS làm ẩn phần tử khỏi người dùng thật. Người dùng trên page lab vẫn thấy các vùng này; người xem Replay nhìn thấy cách che/ẩn tương ứng.

Đặt overrides ngay khi component xuất hiện. Nếu render text trước rồi mới gắn privacy attribute ở bước sau, bạn tạo khoảng thời gian nội dung có thể bị quan sát theo cấu hình cũ.

Tài liệu Browser nêu một số inputs nhạy cảm như password/email/tel và các trường autocomplete thanh toán luôn được mask. Dù vậy, vẫn kiểm tra loại input và những bản sao dữ liệu ngoài input. [Browser Replay privacy restrictions](https://docs.datadoghq.com/session_replay/privacy_options/?platform=browser#privacy-restrictions).

Với iframe, Shadow DOM, canvas hoặc widget bên thứ ba, kiểm chứng theo khả năng SDK và cách render thực. Không suy ra một attribute trên component cha chắc chắn xử lý được mọi cơ chế hiển thị lồng bên trong.

## 5. Tên action và metadata cần chính sách riêng

Auto action names có thể dựa vào text/attributes của phần tử. Đặt `data-dd-action-name` bằng một nhãn ổn định giúp giữ ý nghĩa kỹ thuật mà không chứa dữ liệu khách hàng:

```html
<button data-dd-action-name="Open order details">
  Mở chi tiết cho FAKE_CUSTOMER_731
</button>
```

Nhãn override được chọn có thể vẫn hiện dù các action names khác bị mask. Vì vậy override cũng phải được xem là dữ liệu sẽ gửi, không đưa tên/email vào đó. SDK v7 bật privacy cho action names theo defaults mới; các SDK cũ cần đối chiếu tùy chọn và phiên bản. [Control action names](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/tracking_user_actions/#manage-information-being-collected).

Với custom events, chọn trường ngay tại nơi phát:

```javascript
datadogRum.addAction('order_details_opened', {
  flow: 'orders',
  result: 'loaded',
  ui_variant: 'standard'
});
```

Không truyền `currentUser`, `formValues`, `response.data` hoặc toàn bộ đối tượng exception vào context chỉ để tiện debug. Một allowlist nhỏ theo câu hỏi điều tra thường dễ kiểm chứng hơn việc phát mọi thứ rồi cố tìm các trường nhạy cảm để xóa.

Giữ IDs có cardinality cao cho nhu cầu đối soát đã được xác định, không làm tên action/view. Một ID ngẫu nhiên hoặc một giá trị hash vẫn có thể nối các hoạt động; đừng mặc định chúng làm dữ liệu mất khả năng nhận diện theo mọi cách.

## 6. Dùng `beforeSend` cho những trường được hỗ trợ

`beforeSend` chạy với event trước khi SDK gửi, cho phép sửa các thuộc tính được hỗ trợ hoặc bỏ một số loại events. Nó xử lý RUM events, không phải một bộ lọc tổng quát cho mọi bytes của Replay, Browser Logs hay SDK khác. [Control Browser RUM with beforeSend](https://docs.datadoghq.com/real_user_monitoring/guide/enrich-and-control-rum-data/).

Những nhóm cần có quy tắc gồm:

| Nhóm | Quy tắc thiết kế |
|---|---|
| View/resource/referrer URLs | Bỏ query/hash không cần, chuẩn hóa path có ID |
| Action labels | Chọn nhãn ổn định tại source và kiểm tra privacy behavior |
| Error text/stack | Không nhúng payload; scrub những phần có thể chứa dữ liệu |
| Custom context | Chỉ giữ các trường và giá trị được phép |
| Tính năng chuyên biệt | Kiểm tra thêm GraphQL/WebSocket hoặc plugin đang bật |

Danh sách editable properties có giới hạn; tự sửa một field không được hỗ trợ có thể bị SDK bỏ qua. View events không thể bị loại bằng `return false`; một số event chuyên biệt cũng có giới hạn riêng. Vì vậy không dùng “drop mọi event bằng beforeSend” thay cho consent hoặc quyết định không instrument. [Editable properties and discard limits](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/advanced_configuration/#modify-the-content-of-a-rum-event).

### Ví dụ scrub URLs và context cho lab

Đoạn sau cố ý giữ rất ít chi tiết. Nó chỉ dành cho trang lab có tập paths đã biết, không phải sanitizer đầy đủ cho một ứng dụng thật:

```javascript
const labPaths = new Set(['/privacy-lab', '/rum-lab/sample.json']);

function scrubLabUrl(value) {
  if (typeof value !== 'string' || value.length === 0) return value;
  try {
    const url = new URL(value, window.location.origin);
    if (url.origin !== window.location.origin) {
      return 'https://external.invalid/redacted';
    }
    const path = labPaths.has(url.pathname) ? url.pathname : '/_redacted';
    return `${url.origin}${path}`;
  } catch {
    return `${window.location.origin}/_redacted`;
  }
}

function keepLabContext(input) {
  const output = {};
  if (input?.flow === 'privacy-lab') output.flow = 'privacy-lab';
  if (typeof input?.probe === 'boolean') output.probe = input.probe;
  return output;
}

function beforeSendLab(event) {
  // Marker tổng hợp chỉ dùng để thử drop các loại event được phép.
  if (['action', 'resource', 'error'].includes(event.type) &&
      event.context?.privacy_class === 'exclude') {
    return false;
  }

  if (event.view) {
    event.view.url = scrubLabUrl(event.view.url);
    if (event.view.referrer) {
      event.view.referrer = scrubLabUrl(event.view.referrer);
    }
  }
  if (event.type === 'resource') {
    event.resource.url = scrubLabUrl(event.resource.url);
  }
  if (event.type === 'error') {
    event.error.message = 'Lab error details redacted';
    if (event.error.stack) event.error.stack = 'LabError: redacted';
    if (event.error.resource?.url) {
      event.error.resource.url = scrubLabUrl(event.error.resource.url);
    }
  }
  event.context = keepLabContext(event.context);
  return true;
}
```

Đoạn lọc không log raw event và không đưa dữ liệu gốc vào một field “backup”. URLs external bị gom về một placeholder; error details bị thay rộng, nên mất thông tin chẩn đoán. Đó là đánh đổi có chủ đích của lab để dễ kiểm chứng, không phải cấu hình production tối ưu.

Nó minh họa các đường phổ biến, chưa xử lý mọi field đặc thù như URL của LCP, long-task scripts, GraphQL hoặc WebSocket metadata. Với ứng dụng thật, lập danh sách fields theo những tính năng đang bật và kiểm thử chúng. Một regex tìm email đơn lẻ không thể được gọi là bộ lọc mọi dữ liệu nhạy cảm.

View có thể được SDK gửi cập nhật nhiều lần, kể cả view cũ sau khi route mới hoạt động. Scrub dựa trên URL của chính event, không lấy route hiện tại ghi đè mọi event. Callback cần chạy nhanh và không throw để không làm việc thu dữ liệu khó dự đoán.

## 7. Tích hợp consent như một trạng thái của ứng dụng

Browser SDK nhận `trackingConsent` lúc init và đổi bằng `setTrackingConsent`. `not-granted` không thu; chuyển từ granted sang not-granted dừng session và ngừng gửi dữ liệu. Quyết định này không tự được lưu qua navigation hoặc đồng bộ giữa tabs; ứng dụng phải cấp lại giá trị đúng. [Browser tracking consent](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/advanced_configuration/#user-tracking-consent).

Một state machine cho ứng dụng có thể là:

```mermaid
stateDiagram-v2
    [*] --> Waiting: Chưa có quyết định hiệu lực
    Waiting --> Disabled: Từ chối hoặc không được phép thu
    Waiting --> Enabled: Quyết định cho phép
    Enabled --> Disabled: Thu hồi
    Disabled --> Enabled: Quyết định cho phép mới
```

Đây là mô hình ứng dụng; SDK có hai giá trị granted/not-granted, nên trạng thái chưa biết thường được ánh xạ sang not-granted khi chính sách yêu cầu chưa được thu. Đừng coi giá trị không tồn tại hoặc lỗi đọc trạng thái là tự động đồng ý.

CMP hoặc cơ chế quản lý lựa chọn của sản phẩm sở hữu việc lưu/đọc quyết định. SDK không tự vẽ banner, không xác định ý nghĩa pháp lý của thao tác và không quản lý thay mọi hệ thống analytics khác.

### Xử lý bootstrap, SPA và nhiều tabs

Khi tải page mới, đọc quyết định hiệu lực trước khi bật thu. Nếu phải chờ một API hoặc CMP callback, khởi tạo ở trạng thái không thu hoặc hoãn cách cài đặt theo thiết kế sản phẩm. Tránh init mặc định granted rồi vài giây sau mới đổi sang not-granted.

Trong SPA, đăng nhập/đăng xuất hoặc đổi account có thể diễn ra mà không reload. Cần cập nhật context và các flags liên quan theo đúng người dùng đang có. Với nhiều tabs, ứng dụng phải truyền thay đổi consent qua cơ chế đồng bộ đã chọn rồi gọi API trên từng tab; không giả định thay đổi ở tab A đã dừng tab B.

Khi refresh hoặc điều hướng đầy đủ, trạng thái tiếp tục phải được lấy từ nguồn quyết định, không từ một biến JavaScript cũ đã mất. Khi gặp lỗi CMP/network, hành vi fallback cần được định nghĩa trước và được kiểm thử.

### Thu hồi không phải xóa dữ liệu lịch sử

Dừng thu là quyết định cho những hoạt động tiếp theo. Nó không thể được dùng làm bằng chứng mọi request đã bay trên mạng đã được thu hồi hoặc dữ liệu trước đó đã bị xóa. Việc lưu giữ, quyền xem và xử lý yêu cầu về dữ liệu có quy trình riêng.

Tương tự, `clearUser` hoặc xóa context không xóa những events đã gửi. Đừng chỉ xóa tên ở UI rồi tuyên bố session trước đó không còn dữ liệu định danh.

## 8. Cấu hình lab có điểm bật/tắt rõ ràng

Dùng Browser SDK v7 được pin và một application lab riêng. Kết hợp các hàm ở phần trước vào cùng module khởi tạo, chẳng hạn `lab-rum.js`. Thay placeholders bằng application/site và client token của lab, không dùng API key trong frontend:

```javascript
import { datadogRum } from '@datadog/browser-rum';

// beforeSendLab cùng các helpers ở phần trước phải nằm trong scope.
datadogRum.init({
  applicationId: '<RUM_APPLICATION_ID>',
  clientToken: '<RUM_CLIENT_TOKEN>',
  site: '<DATADOG_SITE>',
  service: 'rum-privacy-lab',
  env: 'lab',
  version: '1.0.0',
  trackingConsent: 'not-granted',
  defaultPrivacyLevel: 'mask',
  trackAnonymousUser: false,
  trackUserInteractions: true,
  trackResources: true,
  trackLongTasks: false,
  sessionSampleRate: 100,
  sessionReplaySampleRate: 100,
  startSessionReplayRecordingManually: true,
  beforeSend: beforeSendLab
});

export function applyLabConsent(granted) {
  if (granted === true) {
    datadogRum.setTrackingConsent('granted');
    datadogRum.startSessionReplayRecording();
  } else {
    datadogRum.setTrackingConsent('not-granted');
    datadogRum.stopSessionReplayRecording();
    datadogRum.clearUser();
    datadogRum.clearGlobalContext();
  }
}

export function sendLabProbe() {
  datadogRum.addAction('privacy_lab_probe', {
    flow: 'privacy-lab',
    probe: true,
    unexpected_value: 'FAKE_CONTEXT_VALUE_863'
  });
}

export function sendExcludedLabProbe() {
  datadogRum.addAction('privacy_lab_excluded', {
    privacy_class: 'exclude'
  });
}
```

Chỉ các hàm và cấu hình lab đã nêu được minh họa. Không bật thêm payload collection, tracing hay plugins trong lượt thử này. Nếu ứng dụng thật dùng chúng, cần bổ sung kiểm soát tương ứng cho những đường dữ liệu đó.

Việc clear user/global context ở đây không thay đổi trạng thái đăng nhập của sản phẩm. Nếu sản phẩm có account/view context hoặc persistence riêng, thiết kế cả quy tắc xóa/cấp lại cho những dữ liệu đó khi cần. Không gửi một user/account mới từ dữ liệu cũ còn trong cache sau khi đã rút consent.

## 9. Lab: chứng minh những gì được thu và không được thu

Dùng môi trường dev riêng với dữ liệu tổng hợp, route `/privacy-lab`, Browser SDK đã pin và cấu hình phần trước. Các mức sampling 100/100 trong ví dụ chỉ nhằm làm lượt thử dễ quan sát, không phải cấu hình đề xuất cho mọi traffic thực.

Thêm controls vào trang cùng các vùng DOM mask/hidden ở phần trước:

```html
<div data-dd-privacy="allow">
  <p>STATIC_LAB_LABEL_OK</p>
  <button id="grant-lab" data-dd-action-name="Grant lab tracking">
    Cho phép thu lab
  </button>
  <button id="revoke-lab" data-dd-action-name="Revoke lab tracking">
    Dừng thu lab
  </button>
  <button id="probe-lab" data-dd-action-name="Send lab probe">
    Thử phát event tổng hợp
  </button>
</div>
<p id="consent-lab-state" data-dd-privacy="allow">Chưa cho phép thu</p>
```

Gắn các controls từ entry point sau khi DOM tồn tại:

```javascript
import {
  applyLabConsent,
  sendLabProbe,
  sendExcludedLabProbe
} from './lab-rum.js';

const state = document.getElementById('consent-lab-state');

document.getElementById('grant-lab').addEventListener('click', () => {
  applyLabConsent(true);
  state.textContent = 'Đã cho phép thu dữ liệu tổng hợp';
});

document.getElementById('revoke-lab').addEventListener('click', () => {
  applyLabConsent(false);
  state.textContent = 'Đã dừng thu dữ liệu tổng hợp';
});

document.getElementById('probe-lab').addEventListener('click', () => {
  sendLabProbe();
  sendExcludedLabProbe();
});
```

Đây là giao diện điều khiển bài thực hành, không phải CMP sản phẩm hoàn chỉnh. Nó không lưu quyết định hoặc đồng bộ nhiều tabs. Lần reload trở lại not-granted là hành vi có chủ đích của cấu hình lab; trong sản phẩm thật cần nối với nguồn quyết định bền vững đã chọn.

### A. Kiểm tra trước khi cho phép

Mở trang lab mới ở trạng thái chưa cho phép. Tương tác với các nút probe và vùng nội dung tổng hợp, rồi kiểm tra đường thu RUM/replay theo cửa sổ thử.

Cần phân biệt request tải bundle SDK với request intake chứa dữ liệu RUM/replay. Có request tải thư viện không tự chứng minh đã thu hành trình. Đồng thời, một query không có events chưa đủ chứng minh consent hoạt động nếu site/token hoặc mạng đang hỏng.

Lưu thời điểm và cấu hình của lượt thử. Không dùng dữ liệu thật làm sentinel để kiểm tra “có bị lộ không”.

### B. Tạo positive control sau khi cho phép

Chọn cho phép, thực hiện một số tương tác rồi bấm probe. Chờ dữ liệu lab có thời gian gửi và được xử lý. Xác nhận:

- Có session/events của đúng application/service/env và cửa sổ lab.
- Có custom action `privacy_lab_probe` trong phần dữ liệu được thu.
- Context chỉ có các trường được `keepLabContext` giữ lại.
- Có recording phù hợp với cấu hình và đường Replay đang hoạt động.
- Vùng tĩnh đã allow vẫn giúp nhận diện bố cục và bước thao tác.

Nếu positive control không xuất hiện, sửa đường ingest/configuration trước khi coi việc không thấy sentinel là thành công privacy.

### C. Tìm các dấu thử trong Replay và metadata

Một ma trận kiểm tra:

| Dấu thử tổng hợp | Vị trí thử | Kỳ vọng |
|---|---|---|
| `STATIC_LAB_LABEL_OK` | Vùng tĩnh allow | Có thể đọc trong recording để làm control |
| `FAKE_CUSTOMER_NAME_731` | Text trong vùng mask | Không xuất hiện nguyên văn trong recording |
| `FAKE_INPUT_VALUE_924` | Input trong vùng mask | Không xuất hiện nguyên văn trong recording |
| `FAKE_PRIVATE_PANEL_512` | Vùng hidden | Nội dung bị thay bằng vùng ẩn trong recording |
| `FAKE_CONTEXT_VALUE_863` | Custom context ngoài allowlist | Không còn trong event gửi/được lưu của probe |
| `privacy_lab_excluded` | Custom event có marker exclude | Không có custom event này do callback loại bỏ |

Khi tìm event excluded, phân biệt nó với auto click action của nút probe. Một click vẫn có thể được thu hợp lệ trong khi custom event cụ thể bị drop.

Kiểm tra cả DOM xuất hiện ban đầu lẫn nội dung được cập nhật sau khi đã bắt đầu recording. Giữ privacy attribute trên component trong mọi trạng thái, đặc biệt lỗi validation hoặc trang xác nhận sau submit.

Có thể mở URL lab chứa query/hash tổng hợp, ví dụ một tham số `lab_secret=FAKE_QUERY_123`. Xác nhận URLs trong RUM đã đi qua rule dự kiến, không chỉ nhìn URL ở thanh địa chỉ. Sentinel vẫn có thể hiện trong request tải page của dev server vì đó là đường khác; không nhầm điều đó với payload của SDK đã scrub.

Việc nhìn một replay đã mask chỉ kiểm chứng đường recording. Phải xem event panel hoặc payload đã xử lý để đánh giá custom context, URLs và errors. Nếu payload được nén, đừng suy ra không có dữ liệu từ việc tìm text thô không thấy.

### D. Thu hồi và kiểm tra hoạt động mới

Chọn dừng thu, ghi thời điểm rồi tương tác/phát probe mới. Đánh giá events theo thời điểm hoạt động mới và session phù hợp. Request đã khởi tạo trước thu hồi có thể hoàn tất sau đó; đó không tự chứng minh SDK tiếp tục thu tương tác mới.

Không xóa mọi cookie/session thủ công trước mỗi probe để làm bài thử luôn sạch rồi bỏ qua tình huống thật. Kiểm tra thêm reload, SPA navigation, thay người dùng/account và nhiều tabs theo cách ứng dụng sẽ tích hợp.

Một lượt thử thu hồi cần positive control từ trước đó và bằng chứng trạng thái API đã được áp. Chỉ có chart im lặng sau khi mạng mất kết nối không đủ chứng minh hành vi consent.

## 10. Giới hạn volume không thay việc giới hạn nội dung

`sessionSampleRate` chọn tỷ lệ sessions RUM, còn `sessionReplaySampleRate` áp trên phần sessions được thu để chọn khả năng recording. Tắt Replay không tắt mọi RUM events. [Browser RUM and Replay sampling](https://docs.datadoghq.com/real_user_monitoring/guide/sampling-browser-plans/).

Một tỷ lệ thu thấp chỉ làm giảm khả năng gặp dữ liệu ngoài ý muốn, không làm dữ liệu trong session được chọn trở nên an toàn. Thiết kế masking/schema/consent trước, rồi chọn sampling theo mục tiêu điều tra và chi phí.

Tương tự, drop resources hoặc errors làm dữ liệu ít hơn nhưng có thể mất khả năng giải thích một sự cố. Chọn mục tiêu có thể kiểm tra: cần giữ tên route logic, loại thao tác, status và timing nào để điều tra mà không giữ nội dung người dùng?

Trong production, giám sát lượng sessions/recordings, event volume và overhead thực tế. Không phát debug event có cả raw payload rồi quên gỡ sau thử nghiệm. Không bật “log mọi event” trong `beforeSend` vì bản log đó có thể trở thành một đường thu thứ hai.

## 11. Quyền truy cập và vòng đời dữ liệu sau thu

Sau khi hạn chế nội dung tại SDK, xác định tiếp ai có thể xem sessions, replay, errors và exports. Dữ liệu cần thiết cho một lần hỗ trợ không có nghĩa mọi thành viên đều cần quyền truy cập như nhau.

Bản ghi vận hành nên bao gồm:

| Phần | Điều cần xác định |
|---|---|
| Application/site | Dữ liệu của môi trường nào, đi tới tổ chức nào |
| Retention | Loại dữ liệu nào được giữ theo cấu hình/khả năng sản phẩm |
| Người xem | Nhóm điều tra và quyền truy cập cần thiết |
| Chia sẻ/export | Nội dung nào có thể rời khỏi dashboard/replay |
| Xử lý sự cố dữ liệu | Owner, phạm vi, thời gian và quy trình phản ứng |
| Xử lý yêu cầu về dữ liệu | Quy trình riêng, không thay bằng clear context phía client |

Đừng hard-code một số ngày lưu rồi coi đó là đặc tính bất biến của mọi loại dữ liệu và mọi gói sử dụng. Kiểm tra điều kiện thực tế của organization và cập nhật bản ghi khi cấu hình hoặc sản phẩm thay đổi.

Nếu phát hiện dữ liệu ngoài phạm vi dự kiến đã được thu, dừng nguồn thu liên quan theo quy trình, giữ bằng chứng tối thiểu về phạm vi/thời gian và xử lý dữ liệu đã gửi bằng cơ chế vận hành phù hợp. Đổi masking hôm nay không tự sửa recording/event của hôm qua.

## 12. Những lỗi triển khai dễ tạo cảm giác an toàn giả

| Lỗi | Vì sao chưa đủ | Hướng sửa |
|---|---|---|
| Mask input nhưng để URL chứa token | RUM URLs đi qua đường metadata khác | Sửa URL design và scrub đúng fields |
| `mask-user-input` trên màn hình xác nhận | Thông tin có thể là text ngoài form | Mask/hide vùng phù hợp và kiểm chứng |
| Allow một container lớn | Nội dung động mới cũng có thể nằm trong đó | Thu hẹp allow vào vùng tĩnh cần thiết |
| `beforeSend` chỉ trả false trên route riêng tư | View không thể bị drop theo cách đó | Dùng thiết kế thu/consent phù hợp và scrub view |
| Init granted rồi mới đọc CMP | Có khoảng thời gian thu trước quyết định | Cấp trạng thái bootstrap đúng ngay từ đầu |
| Chỉ sửa consent ở một tab | Những tab khác có state riêng | Đồng bộ quyết định qua cơ chế ứng dụng |
| Clear user thay cho revoke | Xóa identity không tương đương dừng thu | Dùng consent API và quản lý contexts riêng |
| Giảm sampling để xử lý dữ liệu nhạy cảm | Session được chọn vẫn có thể chứa nguyên dữ liệu | Sửa schema/masking trước khi chỉnh volume |
| Dùng dữ liệu thật để thử lọc | Test có thể chính là lần gửi dữ liệu ngoài ý muốn | Dùng sentinel tổng hợp và positive control |
| Xem Replay mà bỏ qua events | URLs/action/context vẫn có thể còn dữ liệu | Kiểm tra cả recording và metadata |

Với errors, scrub quá rộng như lab có thể làm mất stack hữu ích; scrub quá hẹp có thể bỏ sót input động. Thiết kế messages không chứa dữ liệu và chỉ giữ loại lỗi/context cần điều tra, rồi kiểm chứng trên các kịch bản cụ thể.

Với custom context, một allowlist top-level chưa đủ nếu trường được giữ lại là object lồng có dữ liệu tự do. Kiểm tra cả kiểu dữ liệu, tập giá trị và độ sâu được chấp nhận. Khi bật thêm GraphQL, WebSocket, tracing hoặc plugin, coi đó là thay đổi phạm vi dữ liệu cần đánh giá.

## 13. Bản ghi triển khai và kiểm chứng

Một bản ghi đủ dùng:

```text
SDK version / application / env / service:
Nguồn quyết định consent và trạng thái bootstrap:
Cách cập nhật qua reload, SPA và nhiều tabs:
Default privacy level và các DOM overrides:
Vùng allow cùng lý do cần quan sát:
URLs/action names/errors/custom context được giữ:
Những field hoặc tính năng ngoài phạm vi bộ lọc hiện tại:
Positive control và danh sách sentinel tổng hợp:
Bằng chứng Replay masking và metadata scrubbing:
Kết quả trước consent / sau cho phép / sau thu hồi:
Sampling, retention và quyền truy cập thực tế:
Owner và quy trình khi phát hiện dữ liệu ngoài dự kiến:
```

Hoàn tất khi chứng minh được cả phần có ích vẫn quan sát được và phần cần hạn chế không đi qua đường thu đang kiểm tra. Cách này giữ RUM/Replay phục vụ điều tra lỗi và độ trễ, đồng thời làm rõ dữ liệu nào được thu, thời điểm nào được thu và giới hạn nào còn cần xử lý.