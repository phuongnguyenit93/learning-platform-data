# Views, actions, resources, errors và sessions

Một người dùng mở trang sản phẩm, bấm mua hàng, chờ API rồi gặp thông báo lỗi. Trong Datadog RUM, hành trình đó được thể hiện bằng nhiều loại dữ liệu có quan hệ với nhau. Nếu chỉ đếm errors hoặc xem một request chậm, bạn có thể bỏ qua trang, thao tác và nhóm người dùng thực sự bị ảnh hưởng.

Bài này tập trung vào Browser RUM của ứng dụng web. Sessions gom hành trình, views xác định ngữ cảnh trang, actions mô tả tương tác, resources mô tả tài nguyên/request và errors mô tả lỗi frontend được thu. SDK mobile có cùng cách nhìn tổng quát nhưng lifecycle và APIs cần đối chiếu theo nền tảng.

## 1. Năm loại dữ liệu trả lời năm câu hỏi

| Loại | Câu hỏi vận hành | Ví dụ |
|---|---|---|
| Session | Điều gì diễn ra trong một hành trình được SDK theo dõi? | Xem catalog, tới checkout rồi rời ứng dụng |
| View | Trải nghiệm ở trang hoặc route nào? | View `checkout` tải chậm trên trình duyệt di động |
| Action | Người dùng vừa làm gì? | Bấm nút xác nhận hoặc custom action cho một bước xử lý |
| Resource | Tài nguyên/request nào được tải và mất bao lâu? | Fetch tới API, ảnh sản phẩm hoặc JavaScript bundle |
| Error | Lỗi frontend nào đã được ghi nhận? | Unhandled exception hoặc handled error được báo thủ công |

Mô hình phân cấp cơ bản:

```mermaid
flowchart TD
    S[Session S1] --> V1[View catalog V1]
    S --> V2[View checkout V2]
    V1 --> A1[Action mở sản phẩm]
    V1 --> R1[Resource ảnh sản phẩm]
    V2 --> A2[Action xác nhận]
    V2 --> R2[Resource API checkout]
    V2 --> E1[Error xử lý giao diện]
```

Các events thuộc một session có `session.id`; trong ngữ cảnh view, các events liên quan được nối bằng `view.id`. Actions, resources và errors là các loại ở cùng tầng bên trong view, không phải mọi resource/error đều là con bắt buộc của một action. [Understanding the RUM event hierarchy](https://docs.datadoghq.com/real_user_monitoring/guide/understanding-the-rum-event-hierarchy/).

Mối liên hệ thời gian/ngữ cảnh giúp khoanh vùng điều tra, nhưng không tự chứng minh quan hệ nhân quả. Một ảnh tải cùng lúc người dùng bấm nút có thể không liên quan tới lỗi của API được nút đó gọi.

## 2. Session là hành trình kỹ thuật, không phải tài khoản

Session là đơn vị gom hoạt động mà SDK theo dõi trong ứng dụng. Theo định nghĩa RUM, session tối đa bốn giờ và hết hạn sau 15 phút không hoạt động; tương tác tiếp sau giới hạn đó tạo session mới. [RUM session definition](https://docs.datadoghq.com/real_user_monitoring/#session-definition).

Phân biệt các khái niệm:

| Khái niệm | Vai trò |
|---|---|
| `session.id` | Định danh một session RUM |
| User identity do ứng dụng cung cấp | Nối những hoạt động được phép với người dùng logic |
| Login/authentication session | Trạng thái xác thực của hệ thống ứng dụng |
| Browser tab/window | Bề mặt người dùng đang tương tác |
| Session Replay recording | Dữ liệu ghi lại phần trải nghiệm được chọn để replay |

Một người có thể có nhiều RUM sessions. Hai sessions không đồng nghĩa hai khách hàng. Đăng nhập hoặc đăng xuất cũng không phải một định nghĩa thay thế cho lifecycle session của SDK.

Không suy ra số tabs từ số sessions. Hành vi giữa tabs/domains còn phụ thuộc cách lưu session, cấu hình SDK và browser. Khi cần phân biệt ngữ cảnh, dùng attributes thật đã thu và kiểm chứng thiết lập thay vì coi một session luôn tương đương một tab.

Ví dụ minh họa:

```text
10:00  bắt đầu xem catalog trong session S1
10:04  tới checkout, vẫn trong hành trình S1
10:05  dừng tương tác
10:25  tương tác lại sau thời gian không hoạt động vượt giới hạn
       -> có thể quan sát session mới theo lifecycle SDK
```

Dùng các trường tổng hợp như số views/actions/errors trong session để đánh giá hành trình. Một session dài không tự chứng minh ứng dụng giữ chân người dùng tốt: họ có thể đang chờ, bỏ quên tab hoặc thử lại một thao tác bị lỗi.

### Session và Replay không có quan hệ một-một bắt buộc

Có session RUM không đồng nghĩa có recording. Browser Session Replay ghi snapshot DOM/CSS và những thay đổi/tương tác để tái dựng trải nghiệm; nó bổ sung phần nhìn cho telemetry RUM. [How Browser Session Replay works](https://docs.datadoghq.com/session_replay/#how-the-session-replay-recorder-works).

Vì vậy có thể điều tra session bằng views, resources và errors dù không có replay. Một recording bị mask cũng không có nghĩa các trường RUM như URL, tên action hoặc custom context đã được loại dữ liệu nhạy cảm.

## 3. View xác định bối cảnh trang hoặc route

View là đơn vị để hỏi: trang nào, ở lần truy cập nào, có hiệu năng và lỗi ra sao? Hai lần vào cùng trang có thể cùng `view.name` nhưng có `view.id` khác nhau. Giữ cả tên logic để tổng hợp và ID để điều tra một lần cụ thể.

| Thuộc tính | Cách dùng |
|---|---|
| `view.id` | Tìm đúng một lần view |
| `view.name` | Nhóm theo trang/route logic |
| `view.url` | Xác định vị trí web thực tế đã thu |
| `view.loading_time` | Một phép đo tải theo định nghĩa SDK |
| `view.error.count` | Số errors gắn với view được ghi nhận |

Browser SDK có cơ chế tạo views cho page/route changes; có thể chọn manual tracking khi cần kiểm soát tên và ranh giới view. Khi bật `trackViewsManually`, ứng dụng phải gọi `startView` đúng các lần chuyển trang/route cần theo dõi. [Manual Browser RUM views](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/advanced_configuration/#override-default-rum-view-names).

Một modal mở trong cùng trang chưa chắc cần trở thành view mới. Quyết định theo ý nghĩa điều tra và mô hình navigation, rồi áp dụng nhất quán. Nếu mỗi lần re-render đều gọi `startView`, bạn sẽ tạo các view ngắn giả và làm khó so sánh route.

Không bật manual tracking rồi quên view đầu tiên. Ngược lại, tránh vừa để router tự động được theo dõi vừa tự tạo view trùng cho mỗi route mà không hiểu hành vi integration.

### URL và tên route cần được kiểm soát

Nên dùng tên như `catalog`, `checkout`, `order-details`. Không dùng `checkout-for-email-customer@example.invalid` hoặc tên chứa order ID làm danh mục trang.

Query strings và path có thể mang token, email hoặc định danh nhạy cảm. Việc nhóm đường dẫn để giảm cardinality không tự bảo đảm mọi URL gốc đã được scrub. Thiết kế URL và quy tắc xử lý telemetry trước khi phát dữ liệu thật.

### Không đồng nhất các timing của view

Page loading time, thời điểm render nội dung và thời gian người dùng ở trang trả lời các câu hỏi khác nhau. View waterfall giúp xem resources, long tasks và errors trong cùng bối cảnh hiệu năng. [Monitoring page performance](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/monitoring_page_performance/).

Một trang ở lại 90 giây không có nghĩa trang mất 90 giây để tải. Cũng không cộng mọi resource durations thành page loading time vì requests có thể chạy song song và có công việc rendering nằm ngoài network.

## 4. Action mô tả tương tác, cần tách ý định với kết quả

Browser SDK có thể tự thu click actions khi bật `trackUserInteractions`. Có thể đặt tên rõ bằng `data-dd-action-name`; action loading time dựa trên hoạt động trang sau click, không phải đồng hồ nghiệp vụ tùy ý. [Tracking user actions](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/tracking_user_actions/).

Ví dụ đặt nhãn ổn định:

```html
<button type="button" data-dd-action-name="Confirm checkout">
  Xác nhận
</button>
```

Một action “Confirm checkout” chứng minh đã quan sát tương tác hoặc event được instrument theo cách đó. Nó chưa chứng minh đơn hàng đã được tạo thành công.

Phân biệt ba mốc:

```text
Ý định: người dùng bấm xác nhận
Phản hồi kỹ thuật: API trả response
Kết quả nghiệp vụ: đơn hàng được chấp nhận theo contract
```

Custom actions có thể biểu diễn các kết quả mà click tự động không nói được, ví dụ `checkout_succeeded` hoặc `checkout_rejected`. Đặt tên theo tập hữu hạn, dùng context được chọn lọc để phân biệt kịch bản.

Không đếm tổng auto click actions cộng custom outcome actions rồi gọi là số đơn hàng. Một lần thử có thể sinh cả hai loại; người dùng cũng có thể bấm nhiều lần. Metric nghiệp vụ cần định nghĩa sự kiện thành công và cơ chế đếm phù hợp.

## 5. Resource là tài nguyên/request nhìn từ trình duyệt

Resources bao gồm Fetch/XHR và các assets như images, CSS, JavaScript, fonts. Chúng mang URL, loại tài nguyên và các timing mà browser/SDK có thể thu; ngữ cảnh view giúp biết resource xuất hiện khi người dùng ở đâu. [Monitoring resource performance](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/monitoring_resource_performance/).

| Thuộc tính thường xem | Câu hỏi |
|---|---|
| `resource.type` | Đây là API request hay asset nào? |
| `resource.url` | Request tới đâu, có đúng host/path không? |
| `resource.method` | Thao tác HTTP nào, khi thông tin có sẵn? |
| `resource.status_code` | Kết quả HTTP được ghi nhận là gì? |
| `resource.duration` | Tổng thời gian tải được quan sát là bao nhiêu? |

Status code trong bộ thuộc tính này có cho Fetch/XHR; không mặc định mọi asset đều có đầy đủ status và timing chi tiết. Kiểm tra field thực tế và đơn vị của measure trước khi query hoặc tính toán. [Browser RUM resource attributes](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/data_collected/#resource-attributes).

### Resource chậm không chỉ có thời gian server xử lý

Tùy dữ liệu browser cung cấp, thời gian tải còn liên quan tới kết nối, TLS, chờ byte đầu và download. Caching, connection reuse, cross-origin restrictions hoặc request bị hủy có thể làm các trường khác nhau giữa các mẫu.

Không xem một timing thiếu là 0. Cũng không gọi toàn bộ resource duration là backend execution time: browser có thể chờ network hoặc tải payload sau khi server đã xử lý xong.

Khi cần tìm nguyên nhân backend, dùng liên kết tới APM nếu đã cấu hình và có trace tương ứng. Một resource không có trace link vẫn là bằng chứng từ phía browser; không phải mọi request tới third-party đều có thể mở thành trace của hệ thống bạn.

### HTTP lỗi khác với JavaScript error

Fetch không tự reject Promise chỉ vì response là 404 hoặc 500; code cần kiểm tra `response.ok` hoặc status nếu muốn phân loại đó là lỗi ứng dụng. [Fetch response handling](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch).

Vì vậy có thể quan sát:

```text
Resource: POST /api/checkout -> HTTP 500
Ứng dụng: nhận response và hiển thị thông báo có kiểm soát
Error event: có hay không tùy code và cơ chế thu lỗi
```

Một HTTP 500 resource không tự tương đương một uncaught exception. Ngược lại, JavaScript có thể lỗi khi parse/render response HTTP 200. Để đánh giá ảnh hưởng, xem cả resource outcome, error event và kết quả UI/nghiệp vụ.

## 6. Error là lỗi frontend được thu, không phải mọi thất bại

Browser SDK có các nguồn lỗi như unhandled exceptions/rejections, `console.error` và custom errors. Handled errors có thể được gửi bằng `addError` nếu cơ chế tự động không ghi nhận trường hợp đó. [Collecting browser errors](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/collecting_browser_errors/).

Các trường thường có ích:

| Thuộc tính | Cách dùng |
|---|---|
| `error.source` | Phân biệt nguồn thu |
| `error.type` | Nhóm theo loại lỗi |
| `error.message` | Thông điệp lỗi đã được kiểm soát |
| `error.stack` | Tìm đường code khi stack có sẵn |
| `view.id`, `session.id` | Quay lại ngữ cảnh trải nghiệm |
| `service`, `env`, `version` | So sánh release và phạm vi ảnh hưởng |

Ví dụ gửi một lỗi đã xử lý trong code ứng dụng:

```javascript
try {
  renderOrderSummary();
} catch (error) {
  datadogRum.addError(error, {
    component: 'order-summary',
    flow: 'checkout'
  });
  showFallbackSummary();
}
```

Đây là cách instrument một tình huống có chủ đích. Đảm bảo hai hàm của ứng dụng thực sự tồn tại và chỉ gửi context đã chọn. Không tự thêm response body, auth token hoặc nội dung khách hàng để làm lỗi “đầy đủ hơn”.

Tránh báo cùng lỗi bằng nhiều đường không kiểm soát: `addError`, `console.error` rồi rethrow thành unhandled exception có thể tạo nhiều bằng chứng cho một lần lỗi. Chọn nơi sở hữu việc báo lỗi và giữ semantics rõ ràng.

Một error event cũng khác một issue trong Error Tracking. Event là lần quan sát cụ thể, còn issue dùng để nhóm/triage theo cơ chế của sản phẩm. Không lấy số issues thay cho số lần người dùng gặp lỗi.

Không có error event chưa chứng minh tính năng thành công. Lỗi nghiệp vụ có thể được trả dưới dạng dữ liệu hợp lệ; SDK còn chịu ảnh hưởng bởi thời điểm khởi tạo, sampling và các quy tắc xử lý dữ liệu.

## 7. Nối timeline bằng IDs, không chỉ bằng URL

Một hành trình minh họa:

| Thời điểm | Loại | Nội dung | Quan hệ quan trọng |
|---|---|---|---|
| 12:00:00 | Session | Bắt đầu S1 | `session.id=S1` |
| 12:00:00 | View | Catalog V1 | S1, `view.id=V1` |
| 12:00:03 | Action | Bấm tới checkout | Ngữ cảnh nơi tương tác được thu |
| 12:00:03 | View | Checkout V2 | S1, `view.id=V2` |
| 12:00:05 | Action | Xác nhận | S1, V2 |
| 12:00:05 | Resource | API checkout | S1, V2 theo ngữ cảnh được thu |
| 12:00:06 | Error | Render kết quả lỗi | S1, view liên quan |

IDs trong bảng là ký hiệu minh họa. Khi điều tra, xem values thực tế của events; navigation nhanh và request kéo dài qua route change cần được đọc theo thời điểm/association SDK ghi nhận.

Quy trình điều tra:

1. Chọn application, environment và cửa sổ sự cố.
2. Tìm view hoặc error điển hình, giữ `session.id` và `view.id`.
3. Mở hành trình session để xem người dùng đã đi tới đó thế nào.
4. Xem actions trước lỗi và resources trong cửa sổ liên quan.
5. Đọc waterfall/timing, stack và release để hình thành giả thuyết.
6. Dùng Replay nếu có recording phù hợp, hoặc tái hiện bằng workload lab.
7. Mở backend trace/logs khi đã có liên kết hoặc định danh đối soát phù hợp.

Không lấy cùng URL làm khóa duy nhất: hàng nghìn người có thể ở `/checkout` cùng lúc. Cũng không khẳng định click gây request chỉ vì chúng ở gần nhau; kiểm tra association, code flow và dữ liệu backend khi cần.

### View/session có thể được cập nhật trong vòng đời

View events có thể được SDK gửi nhiều lần để cập nhật trạng thái và counters, kể cả khi một view mới đã hoạt động. Không đếm số payload gửi trên network thành số pageviews duy nhất. [Browser RUM view updates](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/advanced_configuration/#modify-the-content-of-a-rum-event).

Khi dùng `beforeSend`, tránh gán tên view của route hiện tại cho mọi event cập nhật của view cũ. Định danh và URL riêng của event phải là căn cứ để giữ ngữ cảnh đúng.

## 8. Chọn đúng loại sự kiện khi truy vấn

Trong RUM Explorer, chọn event type trước rồi áp filter. Những query dưới đây là mẫu; thay IDs/tên bằng dữ liệu thật và xác nhận fields đã có trong application. RUM Explorer hỗ trợ tìm theo cặp `key:value`. [Search RUM events](https://docs.datadoghq.com/real_user_monitoring/explorer/search/).

| Mục tiêu | Loại đang chọn | Filter minh họa |
|---|---|---|
| Tìm một hành trình | Sessions | `@session.id:"SESSION_ID"` |
| Xem các lần checkout | Views | `@view.name:checkout` |
| Xem events của một view cụ thể | Errors hoặc Resources | `@view.id:"VIEW_ID"` |
| Tìm một thao tác đặt tên ổn định | Actions | `@action.name:"Confirm checkout"` |
| Tìm HTTP responses lỗi trong requests | Resources | `@resource.status_code:>=400` |
| Xem errors của phiên bản phát hành | Errors | `version:1.0.0` |

Nếu đang chọn Errors, một filter theo resource status không biến kết quả thành danh sách Resources. Tương tự, chọn Sessions rồi tìm action name không mặc định là phép join tới mọi action trong session; dùng event type, session counters hoặc tính năng phân tích hành trình phù hợp.

Tách các chiều ổn định như browser/device, view name và version để tìm phân khúc. Đừng bắt đầu bằng tổ hợp filter quá chặt khi chưa biết dữ liệu có thuộc tính đó hay không. Filter không match và dữ liệu không được thu là hai tình huống cần phân biệt.

## 9. Đếm ảnh hưởng với denominator rõ ràng

Giả sử trong một tập được quan sát có 100 sessions. Một session gặp cùng lỗi tám lần, còn 99 sessions không có error được ghi nhận.

```text
Error events = 8
Sessions có ít nhất một error = 1
Tỷ lệ sessions bị ảnh hưởng = 1 / 100 = 1%
```

`8 / 100 = 8%` không phải tỷ lệ sessions bị ảnh hưởng; nó trộn error events với sessions. Nếu tính user impact, cần định nghĩa user identity và unique users trong cùng population. Nếu tính view impact, dùng views phù hợp thay vì sessions.

| Chỉ số tự định nghĩa | Numerator/denominator cần khớp |
|---|---|
| Tỷ lệ sessions có lỗi | Sessions có lỗi / sessions được xét |
| Tỷ lệ views có lỗi | Views có lỗi / views cùng phạm vi |
| Tỷ lệ request HTTP lỗi | Requests lỗi / requests có trạng thái phù hợp |
| Tỷ lệ hoàn tất checkout | Kết quả thành công theo contract / lần thử được định nghĩa |

Giữ cùng application, env, cửa sổ và bộ lọc cho hai vế. Một session đi qua cả catalog và checkout không nên bị tính như hai sessions duy nhất nếu đang đo hành trình.

Retention và sampling còn ảnh hưởng tập được tìm thấy. Khi phân tích chỉ các sessions được giữ vì có lỗi, không dùng tỷ lệ trong tập đó như tỷ lệ lỗi của toàn traffic. Khi cần số tổng hợp, kiểm tra nguồn metric và population mà sản phẩm thực sự cung cấp.

## 10. Lab: tạo một hành trình với đủ năm loại dữ liệu

Dùng một frontend lab có bundler, Browser RUM application riêng và dữ liệu tổng hợp. Pin phiên bản `@datadog/browser-rum` đã chọn trong dự án và ghi phiên bản thực chạy. Đối chiếu migration guide nếu đổi SDK major; defaults về tracking/privacy có thể thay đổi giữa các phiên bản. [Browser SDK upgrade guide](https://docs.datadoghq.com/real_user_monitoring/guide/browser-sdk-upgrade/).

Ứng dụng cần `applicationId`, `clientToken` và site đúng từ cấu hình RUM. Client token dành cho browser; không đưa Datadog API key hoặc application key vào frontend. Chọn environment `lab` và tên service riêng. [Client-side Browser RUM setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/setup/client/).

### Chuẩn bị phần giao diện và tài nguyên cùng origin

Trang lab có các phần tử sau:

```html
<button id="begin-lab" type="button">Cho phép thu dữ liệu lab và bắt đầu</button>
<button id="catalog" type="button" data-dd-action-name="Open catalog" disabled>
  Catalog
</button>
<button id="checkout" type="button" data-dd-action-name="Open checkout" disabled>
  Checkout
</button>
<button id="load-data" type="button" data-dd-action-name="Load lab data" disabled>
  Tải dữ liệu mẫu
</button>
<button id="report-error" type="button" data-dd-action-name="Report lab error" disabled>
  Tạo lỗi đã xử lý
</button>
<p id="lab-result"></p>
```

Cấu hình dev server để URL cùng origin `/rum-lab/sample.json` trả HTTP 200 và JSON tổng hợp:

```json
{"items":[{"category":"demo"},{"category":"demo"}]}
```

Đường dẫn không gọi một API nghiệp vụ thật. Nếu dev server không có tài nguyên này, lab sẽ ghi nhận trường hợp fetch/parse thất bại thay cho đường thành công dự kiến; kiểm tra trực tiếp HTTP response trước khi đối soát.

### Khởi tạo SDK và gắn các thao tác

Chạy code trong entry point phía browser, sau khi các phần tử HTML đã tồn tại. Không nạp thêm một bản SDK thứ hai từ script tag. Thay placeholders bằng giá trị của application/site lab trước khi build:

```javascript
import { datadogRum } from '@datadog/browser-rum';

datadogRum.init({
  applicationId: '<RUM_APPLICATION_ID>',
  clientToken: '<RUM_CLIENT_TOKEN>',
  site: '<DATADOG_SITE>',
  service: 'rum-event-model-lab',
  env: 'lab',
  version: '1.0.0',
  sessionSampleRate: 100,
  sessionReplaySampleRate: 0,
  trackUserInteractions: true,
  trackResources: true,
  trackLongTasks: true,
  trackViewsManually: true,
  defaultPrivacyLevel: 'mask',
  trackingConsent: 'not-granted'
});

const result = document.getElementById('lab-result');
const controls = ['catalog', 'checkout', 'load-data', 'report-error'];
let active = false;

function showView(name) {
  datadogRum.startView({ name });
  result.textContent = `View lab: ${name}`;
}

document.getElementById('begin-lab').addEventListener('click', event => {
  datadogRum.setTrackingConsent('granted');
  active = true;
  showView('catalog');
  controls.forEach(id => { document.getElementById(id).disabled = false; });
  event.currentTarget.disabled = true;
});

document.getElementById('catalog').addEventListener('click', () => {
  if (active) showView('catalog');
});

document.getElementById('checkout').addEventListener('click', () => {
  if (active) showView('checkout');
});

document.getElementById('load-data').addEventListener('click', async event => {
  if (!active) return;
  const button = event.currentTarget;
  button.disabled = true;
  try {
    const response = await fetch('/rum-lab/sample.json', { cache: 'no-store' });
    if (!response.ok) throw new Error(`lab_http_status_${response.status}`);
    const data = await response.json();
    if (!Array.isArray(data.items)) throw new Error('lab_unexpected_schema');
    result.textContent = `Đã đọc ${data.items.length} mục tổng hợp`;
    datadogRum.addAction('lab_data_loaded', {
      scenario: 'synthetic-success',
      item_count: data.items.length
    });
  } catch (error) {
    datadogRum.addError(error, { component: 'lab-data-loader' });
    result.textContent = 'Đã ghi nhận lỗi tải dữ liệu lab';
  } finally {
    button.disabled = false;
  }
});

document.getElementById('report-error').addEventListener('click', () => {
  if (!active) return;
  datadogRum.addError(new Error('lab_handled_ui_error'), {
    component: 'lab-summary',
    scenario: 'synthetic-handled-error'
  });
  result.textContent = 'Lỗi tổng hợp đã được xử lý và gửi để quan sát';
});
```

Lab dùng consent ban đầu chưa được cấp và chỉ bắt đầu thu khi người thực hành chọn nút. Trong sản phẩm thật, giá trị consent phải lấy từ cơ chế quyết định của ứng dụng; không dùng nút lab thay cho thiết kế đó. SDK hỗ trợ thay consent bằng `setTrackingConsent`. [Browser RUM tracking consent](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/advanced_configuration/#user-tracking-consent).

`sessionSampleRate: 100` giúp thử nghiệm dễ kiểm chứng, còn Replay đặt 0 để tập trung vào mô hình events. Đây là cấu hình lab; retention, privacy và phạm vi thu thực tế vẫn cần được kiểm tra. Không suy ra có recording từ việc thấy session.

### Thao tác và đối soát

Thực hiện bằng clicks thật trong browser:

1. Mở trang lab, chọn bắt đầu để cấp trạng thái thu cho bài thử.
2. Ở Catalog, bấm tải dữ liệu mẫu và chờ kết quả.
3. Chuyển sang Checkout.
4. Bấm tạo lỗi đã xử lý một lần.
5. Mở RUM Explorer trong application/environment/time window đúng.
6. Tìm Views `catalog` và `checkout`, rồi ghi session/view IDs thực tế.
7. Trong cùng hành trình, tìm click/custom actions, resource tới `sample.json` và error `lab_handled_ui_error`.

Kỳ vọng cần kiểm chứng:

| Tín hiệu | Bằng chứng lab |
|---|---|
| Session | Hành trình gom các events trong phạm vi lifecycle thử |
| Views | Có các lần view đã gọi bằng manual tracking |
| Actions | Có click actions được thu và custom `lab_data_loaded` nếu đọc thành công |
| Resources | Có request tới tài nguyên JSON khi resource tracking hoạt động |
| Errors | Có lỗi tổng hợp được báo thủ công |
| Replay | Không kỳ vọng recording với cấu hình lab này |

Không ép mọi event có đúng một action ID. Custom outcome action và auto click action có mục đích khác nhau. Navigation click còn có thể được thu ở bối cảnh trước khi view mới bắt đầu; hãy đọc IDs/timestamps thực tế.

Dữ liệu có thể cần thời gian được gửi/tổng hợp. Giữ application, browser và phiên bản SDK của lần thử; tránh làm mới nhiều lần rồi đếm mọi thứ như một lượt thao tác duy nhất.

## 11. Chẩn đoán khi loại dữ liệu bị thiếu hoặc sai ngữ cảnh

| Hiện tượng | Kiểm tra trước | Điều không nên kết luận ngay |
|---|---|---|
| Không có events | SDK init, site/token/application, consent, intake và browser storage | Không có người dùng |
| Có views nhưng không có click actions | Tracking config, clicks thật, privacy/action naming | Tính năng không được sử dụng |
| Có view nhưng thiếu resource mong đợi | Resource tracking, request có xảy ra, SDK/runtime và filters | Backend không được gọi |
| Có resource 500 nhưng không có JS error | Cách code xử lý HTTP status | Cơ chế thu errors hỏng |
| Có lỗi trên màn hình nhưng không có error event | Business outcome hay exception, handled reporting | Không có lỗi ảnh hưởng người dùng |
| View tăng quá nhanh | Manual tracking và router/re-render | Traffic tăng thực |
| Session có nhưng không replay | Replay config, recording eligibility và đường gửi | RUM data bị mất toàn bộ |
| Cùng lỗi xuất hiện nhiều lần | Các đường báo lỗi và retry của UI | Có đúng từng ấy người bị ảnh hưởng |

Kiểm tra SDK version và cấu hình hiệu lực trước khi áp một snippet cũ. Một số defaults, cách privacy đặt tên action và khả năng thu sớm thay đổi giữa các major versions. Pin phiên bản và ghi lại thay đổi để việc so sánh release không trộn thay đổi instrumentation với thay đổi sản phẩm.

Khi điều tra thiếu dữ liệu, phân biệt các lớp:

```text
Sự kiện thực sự xảy ra trong ứng dụng
  -> SDK quan sát được
  -> cấu hình/consent/sampling cho phép thu
  -> event được xử lý và gửi
  -> intake nhận
  -> dữ liệu được lưu/giữ theo khả năng đang dùng
  -> query đúng application, thời gian và type
```

Một query rỗng chỉ cho biết không tìm thấy theo query đó. Chọn một hành trình lab đã biết làm positive control, rồi kiểm tra lần lượt các lớp thay vì bật thêm mọi chức năng.

## 12. Dùng mô hình events để chọn phép đo và điều tra tiếp

Đặt tên charts theo đơn vị thật: “sessions có error”, “requests HTTP 5xx” hoặc “p95 loading time của checkout”. Ghi application/env, population, sampling/retention và cửa sổ bên cạnh kết luận.

Một vài tình huống dẫn tới cách đọc khác nhau:

| Quan sát | Hướng điều tra |
|---|---|
| View loading time tăng, API resources ổn | Rendering, long tasks, assets và browser segments |
| Một API resource chậm ở nhiều views | Host/path, network và backend trace nếu có |
| Error tăng sau release trong một view | Stack, version, browser/device và actions trước lỗi |
| Click nhiều nhưng custom success giảm | Outcome contract, request failures và UI feedback |
| Replay cho thấy bấm lại liên tục | Xác minh activity, errors và chậm trễ bằng telemetry |

Giữ tên views/actions và custom context ở tập giá trị được quản lý. Không dùng user/order/session ID làm tên route hoặc metric tag để nhóm vô hạn. Replay masking, URL scrubbing và xử lý custom context là những lớp khác nhau; kiểm tra dữ liệu gửi thay vì giả định một lựa chọn privacy che mọi thứ.

Kết thúc bài thực hành bằng một bản ghi:

```text
Application / env / service / version / SDK:
Cấu hình tracking, consent, sampling và replay:
Session ID của lượt thử:
View IDs và tên logic:
Actions quan sát được:
Resource URL/status/timing có sẵn:
Error source/message/stack có sẵn:
Các liên hệ IDs/timestamps đã xác minh:
Population và denominator của phép đếm:
Khoảng trống dữ liệu hoặc giới hạn còn lại:
```

Bạn hiểu đúng mô hình khi nối được một trải nghiệm từ session tới view, thao tác, request và lỗi, đồng thời giải thích giới hạn của từng bằng chứng. Từ đó, câu hỏi “có bao nhiêu lỗi” trở thành câu hỏi có thể hành động: trải nghiệm nào bị hỏng, ở đâu, với bao nhiêu hành trình bị ảnh hưởng và nên điều tra lớp nào tiếp theo.