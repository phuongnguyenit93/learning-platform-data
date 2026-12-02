# Đo user action và hành trình quan trọng trong ứng dụng

Một nút được bấm nhiều lần chưa chứng minh tính năng được sử dụng thành công. Một API trả lời nhanh cũng chưa chứng minh người dùng đã nhìn thấy kết quả. Để đo một hành trình quan trọng bằng Datadog RUM, cần định nghĩa rõ lúc bắt đầu, từng bước, kết quả và đơn vị đếm.

Bài này dùng Browser RUM và hành trình checkout làm ví dụ. Cùng cách thiết kế có thể áp dụng cho đăng nhập, tìm kiếm, tải báo cáo hoặc gửi biểu mẫu. Mục tiêu là nối dữ liệu tương tác với hiệu năng, lỗi và kết quả thực tế, đồng thời giữ tên events và context đủ ổn định để so sánh qua các releases.

## 1. Chọn hành trình theo giá trị và điểm kết thúc cụ thể

Hành trình quan trọng là chuỗi hoạt động tạo ra một kết quả có ý nghĩa cho người dùng. Nó thường đi qua nhiều views, requests và trạng thái UI.

```mermaid
flowchart LR
    A[Mở checkout] --> B[Nhập và kiểm tra dữ liệu]
    B --> C[Bắt đầu một lần submit hợp lệ]
    C --> D[Ứng dụng gửi và chờ kết quả]
    D --> E[UI cập nhật xác nhận]
    D --> F[UI cập nhật từ chối]
    D --> G[Lỗi kỹ thuật hoặc kết quả chưa rõ]
```

Trước khi thêm events, viết một contract đo:

| Câu hỏi | Ví dụ định nghĩa |
|---|---|
| Đơn vị thử là gì? | Một lần submit hợp lệ được ứng dụng chấp nhận để xử lý |
| Bắt đầu lúc nào? | Sau validation và trước khi gửi thao tác |
| Thành công là gì? | Backend xác nhận accepted và UI cập nhật vùng kết quả |
| Từ chối là gì? | Kết quả nghiệp vụ hợp lệ nhưng không chấp nhận yêu cầu |
| Lỗi kỹ thuật là gì? | Lỗi thuộc lớp xử lý đã được xác định |
| Chưa rõ kết quả là gì? | Mất phản hồi hoặc kết thúc quan sát trước khi biết outcome |
| Kết thúc phép đo ở đâu? | Tại mốc UI được quy định, không tự kéo dài tới công việc chưa đo |
| Cửa sổ hoàn tất là bao lâu? | Khoảng thời gian phù hợp với loại tác vụ và mục tiêu |

Nếu checkout thực tế chỉ gửi đơn vào queue rồi chấp nhận xử lý bất đồng bộ, “accepted” không thể được đổi tên thành “đã giao hàng”. RUM đo được mốc phía frontend đã instrument; kết quả downstream cần trạng thái và tín hiệu riêng.

Với tìm kiếm, thành công có thể là “kết quả đã được gắn vào DOM” hoặc “người dùng chọn một kết quả”. Hai định nghĩa cần events khác nhau. Một response có danh sách rỗng cũng có thể là kết quả đúng, không phải lỗi kỹ thuật.

## 2. Phân biệt click, lần thử và kết quả

Browser SDK có auto click actions khi bật `trackUserInteractions`. `data-dd-action-name` cho phép đặt nhãn ổn định, còn `action.loading_time` được tính theo hoạt động trang sau click. Các dữ liệu đó hữu ích để hiểu tương tác và độ trễ mà SDK quan sát. [Tracking user actions](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/tracking_user_actions/).

Ví dụ nhãn click:

```html
<button type="submit" data-dd-action-name="Submit checkout">
  Xác nhận
</button>
```

Sau click, có thể xảy ra:

| Diễn biến | Có click? | Có lần thử hợp lệ? | Có thành công? |
|---|---|---|---|
| Form chưa hợp lệ | Có | Chưa, theo contract ví dụ | Chưa |
| Double click trong khi đang submit | Có thể có nhiều tương tác | Một lần được chấp nhận | Tùy outcome |
| Request bị từ chối nghiệp vụ | Có | Có | Không |
| Backend accepted, UI cập nhật đúng | Có | Có | Có |
| Trình duyệt mất kết nối sau gửi | Có | Có | Chưa chắc xác định được |

Không lấy số click làm mẫu số của mọi conversion. Một số tương tác có thể bị SDK gom, auto tracking còn phụ thuộc browser/configuration và clicks không tương đương các yêu cầu nghiệp vụ duy nhất.

Custom actions dùng để ghi các mốc có ý nghĩa hơn, chẳng hạn `checkout_started` và `checkout_finished`. `addAction(name, context)` cho phép gửi tên cùng context chọn lọc, để các events mang ngữ cảnh RUM liên quan. [Send RUM custom actions](https://docs.datadoghq.com/real_user_monitoring/guide/send-rum-custom-actions/).

Không thay toàn bộ auto actions bằng custom events giống nhau. Giữ vai trò rõ: click mô tả tương tác; custom milestone mô tả trạng thái của hành trình. Khi phân tích, lọc đúng loại/mốc thay vì cộng tất cả.

## 3. Thiết kế bộ events nhỏ và ổn định

Một schema đo đề xuất cho checkout:

| Event name | Thời điểm phát | Context cần thiết |
|---|---|---|
| `checkout_opened` | Bước checkout được ứng dụng mở theo contract | `flow`, phiên bản measurement |
| `checkout_started` | Một lần submit hợp lệ bắt đầu | `flow`, loại luồng, measurement version |
| `checkout_finished` | Biết một terminal outcome theo contract | `outcome`, `duration_ms`, phân loại lỗi nếu cần |

Đây là schema ứng dụng tự thiết kế, không phải danh sách events Datadog tự hiểu như giao dịch checkout. Đặt cùng một ý nghĩa qua các views và code paths; khi thay mốc đo, tăng phiên bản measurement hoặc ghi rõ thay đổi.

Ví dụ payload context tổng hợp:

```javascript
datadogRum.addAction('checkout_finished', {
  flow: 'checkout',
  measurement_version: 1,
  outcome: 'succeeded',
  duration_ms: 1240,
  checkout_variant: 'standard'
});
```

Các giá trị outcome nên là tập hữu hạn, chẳng hạn `succeeded`, `rejected`, `failed`. Không gửi thông báo lỗi tự do vào outcome vì mỗi thông điệp có thể tạo một nhóm mới.

| Context | Cách sử dụng |
|---|---|
| `flow` | Chọn hành trình logic |
| `measurement_version` | Phân biệt contract khi instrumentation đổi |
| `outcome` | Tổng hợp kết quả |
| `duration_ms` | Đo thời gian theo đơn vị công bố |
| Variant hữu hạn | So sánh các nhánh sản phẩm có ý nghĩa |
| Error category hữu hạn | Điều tra loại thất bại khi thực sự biết |

Không đưa email, auth token, nội dung form hoặc cart đầy đủ vào custom action để tiện lọc. Nếu cần correlation ID cho điều tra, xác định phạm vi gửi/giữ và quyền truy cập; không dùng nó làm tên event hoặc dimension tổng hợp không giới hạn.

### Đặt chủ sở hữu cho từng mốc

Một handler dùng chung có thể là nơi sở hữu `checkout_started`/`checkout_finished`. Tránh để cả click handler, component effect, router callback và HTTP wrapper đều phát cùng một mốc.

Trong SPA, re-render hoặc mount/unmount có thể diễn ra nhiều lần mà không tương ứng một lần thử mới. Mốc sử dụng tính năng nên gắn với chuyển trạng thái có ý nghĩa. Disabled button hoặc một guard đang xử lý giúp hạn chế nhận submit trùng; bảo đảm idempotency phía server vẫn là yêu cầu riêng.

Retry transport bên trong cùng một lần thử không tự tạo một `checkout_started` mới nếu contract vẫn xem đó là một lần thử. Khi người dùng chủ động thử lại sau outcome đã xác định, đó có thể là lần thử khác. Quy tắc phải nhất quán với denominator bạn muốn đo.

## 4. Tách các loại thời gian để đặt tên chart đúng

| Phép đo | Mốc đầu/cuối | Điều không nên suy ra |
|---|---|---|
| Auto action loading time | Hoạt động sau tương tác theo SDK | Toàn bộ giao dịch nghiệp vụ đã hoàn tất |
| Resource duration | Khoảng tải request/tài nguyên từ browser | Chỉ có thời gian backend thực thi |
| Custom duration theo contract | Hai mốc do ứng dụng quy định | Bao phủ cả bước chưa instrument |
| Time to convert của hành trình | Các bước được định nghĩa trong phép phân tích | Chỉ thời gian ứng dụng xử lý, không gồm suy nghĩ người dùng |

Một hành trình có thể gồm thời gian con người nhập liệu, chờ network và cập nhật UI. Nếu mục tiêu là chất lượng phản hồi sau submit, bắt đầu sau validation và dừng tại trạng thái UI tương ứng. Nếu mục tiêu là thời gian từ mở form tới hoàn tất, phải dùng contract khác và diễn giải cả thời gian nhập liệu.

Để tính khoảng thời gian trong cùng một page runtime, có thể lấy chênh lệch `performance.now()` và lưu bằng đơn vị `duration_ms`. Đừng trộn milliseconds của custom field với nanoseconds của một measure chuẩn mà không đổi đơn vị.

Browser SDK còn hỗ trợ custom duration vitals để đo một đoạn có điểm start/stop. Với SDK v7, API dùng `vitalKey` khi phân biệt các phép đo trùng tên; không dùng lại mẫu `DurationVitalReference` của phiên bản cũ. [Browser SDK duration-vital migration](https://docs.datadoghq.com/real_user_monitoring/guide/browser-sdk-upgrade/#startdurationvital-and-stopdurationvital-api-change).

```javascript
const measurementKey = 'attempt-local-17';
datadogRum.startDurationVital('checkout_response', {
  vitalKey: measurementKey
});
// Thực thi đoạn xử lý được định nghĩa trong contract.
datadogRum.stopDurationVital('checkout_response', {
  vitalKey: measurementKey
});
```

Key ở ví dụ chỉ là định danh phép đo đang hoạt động. Trong code thực, mỗi phép đo đồng thời cần key riêng; name vẫn ổn định để tổng hợp. Start/stop trong một runtime không tự đo được một redirect toàn trang hoặc tác vụ hoàn tất trên thiết bị khác.

Custom vital và terminal action có hai vai trò: vital biểu diễn khoảng đo, terminal action biểu diễn outcome cùng context. Không dùng tên `checkout_succeeded_latency` cho cả các lần thất bại nếu chart thực sự gom mọi terminal outcomes.

## 5. Chọn denominator và cửa sổ quan sát

Giả sử một cohort gồm 100 lần submit hợp lệ đã bắt đầu trong kỳ, sau khi chờ đủ cửa sổ hoàn tất:

| Outcome minh họa | Số lần thử |
|---|---:|
| Succeeded | 80 |
| Rejected có kết quả nghiệp vụ rõ | 10 |
| Failed kỹ thuật đã xác định | 5 |
| Chưa có terminal outcome quan sát được | 5 |

Theo contract này:

```text
Tỷ lệ thành công trên lần thử bắt đầu = 80 / 100 = 80%
Tỷ lệ từ chối = 10 / 100 = 10%
Tỷ lệ lỗi kỹ thuật đã xác định = 5 / 100 = 5%
Tỷ lệ chưa rõ kết quả = 5 / 100 = 5%
```

Nếu chỉ nhìn 95 terminal events, `80 / 95` khoảng 84,2% là tỷ lệ thành công trong số các lần đã có outcome, không phải trên toàn 100 lần bắt đầu. Giữ nhãn này rõ ràng nếu sử dụng.

### Số events không luôn bằng số lần thử

Một lần thử có thể tạo nhiều resources, logs, errors và auto clicks. Một terminal event bị phát trùng làm tỷ lệ sai. Khi đếm theo attempts, cần một contract phát đúng mốc, kiểm soát duplicate và có cơ chế đối soát phù hợp.

Một session có thể hoàn tất checkout hai lần. Nếu metric là “sessions đã mua”, đó có thể là một đơn vị; nếu metric là “lần thử checkout thành công”, đó có thể là hai. Số users duy nhất lại là một phép đo khác.

### Đừng lấy cùng query window thay cho cohort logic

Một attempt bắt đầu cuối giờ có thể kết thúc đầu giờ sau. Đếm started và finished trong cùng một giờ rồi chia không bảo đảm hai tập tương ứng nhau.

Có hai hướng thiết kế thường dùng:

- Phân tích cohort theo thời điểm bắt đầu và chờ đủ conversion window.
- Phân tích throughput của các terminal outcomes trong từng kỳ, đặt tên là tốc độ/kết quả kết thúc trong kỳ.

Nếu chỉ có dữ liệu Explorer theo events mà chưa có phép ghép cohort tin cậy, ghi giới hạn đó. Hai tổng số độc lập không tự trở thành một funnel có thứ tự.

### Thiếu terminal event chưa phải bằng chứng bỏ cuộc

User có thể đóng tab, mất mạng, chuyển trang toàn bộ, tắt thu dữ liệu hoặc operation còn chạy. SDK/emitter cũng có thể mất khả năng gửi. Một attempt chưa có terminal cần được xem là unknown/pending theo cửa sổ quy định; không tự gắn nhãn abandoned chỉ từ việc thiếu event.

Nếu sản phẩm cần đo abandonment, định nghĩa quy tắc timeout/navigation và coverage trước. Timeout ở browser cũng không chứng minh backend chưa commit; trạng thái giao dịch có thể cần được đối soát từ server.

## 6. Phân tích funnel và hành trình có thứ tự

Một funnel checkout có thể là:

```text
checkout_opened
  -> checkout_started
  -> checkout_finished với outcome=succeeded
```

Datadog có Funnel trong Product Analytics để định nghĩa các bước, điều kiện và phân tích conversion; có các cách đếm unique sessions/users/accounts hoặc total conversions. Kiểm tra khả năng sản phẩm và data population đang có trong organization, rồi chọn đơn vị phù hợp. [Datadog Funnel analysis](https://docs.datadoghq.com/product_analytics/charts/funnel_analysis/).

Ví dụ cùng một session có chuỗi:

```text
opened -> started -> succeeded -> started -> succeeded
```

Số custom success events có thể là hai; unique converted session là một. Total conversions còn phụ thuộc định nghĩa các bước và chuỗi event; không lấy số terminal events thay cho kết quả của phép tính funnel.

Khi tạo phép phân tích, lưu lại:

| Quyết định | Vì sao quan trọng |
|---|---|
| Các bước có thứ tự | Chỉ có A và C trong session chưa chứng minh đã qua B |
| Điều kiện mỗi bước | Phân biệt outcome thành công với thất bại |
| Đơn vị session/user/account/attempt | Quyết định cách gộp việc lặp lại |
| Conversion window | Hành trình nhiều ngày khác hành trình trong một phiên |
| Global filters và step filters | Filter sai có thể làm denominator lệch |
| Tập dữ liệu được giữ | Chọn lọc sessions có lỗi làm conversion không đại diện toàn traffic |

Đừng đổi định nghĩa giữa hai release đang so sánh. Nếu phiên bản cũ phát success lúc nhận HTTP 200, còn phiên bản mới phát sau khi UI cập nhật, duration và conversion có thể đổi chỉ vì instrumentation.

Đối với hành trình qua login redirect, nhiều domains hoặc nhiều sessions, cần thiết kế identity và nguồn dữ liệu tương ứng. Một `session.id` không phải khóa vĩnh viễn cho hành trình nghiệp vụ. Chỉ nối user/account theo cơ chế định danh đã được ứng dụng và sản phẩm cấu hình, không tự dùng email làm khóa gửi đi.

## 7. Đọc performance cùng outcome và phân khúc

Một bộ đo tối thiểu có thể gồm:

| Câu hỏi | Dữ liệu cần có |
|---|---|
| Người dùng có bắt đầu tính năng không? | Opened/started theo đơn vị định nghĩa |
| Có hoàn tất không? | Terminal outcomes cùng unknown/pending |
| Bao lâu tới kết quả? | Duration đúng mốc, tách theo outcome |
| Lỗi ở đâu? | Errors, resources và view/session timeline |
| Ai bị ảnh hưởng nhiều hơn? | Phân khúc browser/device/region/variant phù hợp |
| Chậm có đi cùng giảm hoàn tất không? | Cùng cohort/population và thời gian |

Xem phân bố và percentile thay vì chỉ trung bình. p95 của successful attempts không thể được giới thiệu là thời gian của mọi người dùng nếu những attempts chậm nhất không có terminal hoặc bị timeout.

Ví dụ một release làm phần thành công nhanh hơn nhưng tăng unknown outcomes. Chart latency của success có thể đẹp lên trong khi trải nghiệm tổng thể kém đi. Đặt latency cạnh outcomes, volume và mức thiếu dữ liệu.

So sánh theo browser/device, route, application version và biến thể có nghĩa. Nếu tỷ trọng mobile tăng mạnh, trung bình toàn ứng dụng có thể đổi dù từng phân khúc không đổi. Kiểm tra cả quy mô mẫu trước khi gán chênh lệch của một vài sessions thành regression.

### Tín hiệu frustration giúp chọn mẫu điều tra

RUM có rage clicks, dead clicks và error clicks để tìm các tương tác đáng xem lại. Chúng là tín hiệu hành vi để điều tra cùng timeline và replay, không phải định nghĩa thay thế cho thất bại giao dịch. [Browser frustration signals](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/frustration_signals/).

Bấm lại liên tục có thể do UI thiếu feedback, request chậm, nội dung tĩnh gây hiểu nhầm hoặc thao tác thực sự thất bại. Tìm đoạn UI và network liên quan rồi kiểm chứng bằng code, thay vì kết luận tâm trạng hoặc ý định của người dùng từ một signal.

## 8. Lab: instrument ba kết quả tổng hợp của checkout

Lab dùng frontend có bundler và `@datadog/browser-rum` v7 được pin ở một phiên bản tương thích. RUM đã được khởi tạo đúng application/site/service/env/version, consent được cấp theo cơ chế lab và có view đang hoạt động. Dùng tập session sampling phù hợp để đối soát; không nạp SDK lần hai.

Những cấu hình cần xác nhận gồm `trackUserInteractions: true`, view tracking hoạt động, cùng phạm vi thu cho application lab. Chỉ dùng payload tổng hợp; bài thử không gọi thanh toán hoặc tạo đơn hàng thật.

Các controls HTML:

```html
<button type="button" id="lab-success" data-dd-action-name="Checkout lab success">
  Thử thành công
</button>
<button type="button" id="lab-slow" data-dd-action-name="Checkout lab slow">
  Thử chậm
</button>
<button type="button" id="lab-reject" data-dd-action-name="Checkout lab rejected">
  Thử bị từ chối
</button>
<button type="button" id="lab-error" data-dd-action-name="Checkout lab technical error">
  Thử lỗi kỹ thuật
</button>
<p id="checkout-lab-status"></p>
```

Đoạn JavaScript dưới đây dùng mock xử lý trong cùng page. Nó tạo actions, một duration vital cho mỗi lần thử và custom error cho kịch bản kỹ thuật. Vì không có HTTP request nghiệp vụ, lab không chứng minh resource/APM correlation đã được thiết lập.

```javascript
import { datadogRum } from '@datadog/browser-rum';

const status = document.getElementById('checkout-lab-status');
const modes = {
  'lab-success': 'success',
  'lab-slow': 'slow',
  'lab-reject': 'rejected',
  'lab-error': 'error'
};
const buttons = Object.keys(modes).map(id => document.getElementById(id));
let busy = false;
let sequence = 0;

function mockCheckout(mode) {
  return new Promise((resolve, reject) => {
    const delay = mode === 'slow' ? 1600 : 250;
    setTimeout(() => {
      if (mode === 'error') {
        reject(new Error('lab_checkout_processing_failure'));
      } else {
        resolve({ accepted: mode !== 'rejected' });
      }
    }, delay);
  });
}

async function runAttempt(mode) {
  if (busy) return;
  busy = true;
  buttons.forEach(button => { button.disabled = true; });
  sequence += 1;
  const vitalKey = `lab-attempt-${sequence}`;
  const started = performance.now();
  let reported = false;
  const common = {
    flow: 'checkout',
    measurement_version: 1,
    scenario: mode
  };

  function finish(outcome) {
    if (reported) return;
    reported = true;
    datadogRum.addAction('checkout_finished', {
      ...common,
      outcome,
      duration_ms: performance.now() - started
    });
  }

  datadogRum.addAction('checkout_started', common);
  datadogRum.startDurationVital('checkout_response', { vitalKey });
  status.textContent = 'Đang xử lý dữ liệu tổng hợp...';

  try {
    const result = await mockCheckout(mode);
    if (result.accepted) {
      status.textContent = 'Đã cập nhật xác nhận tổng hợp';
      finish('succeeded');
    } else {
      status.textContent = 'Đã cập nhật kết quả từ chối tổng hợp';
      finish('rejected');
    }
  } catch (error) {
    status.textContent = 'Đã cập nhật lỗi kỹ thuật tổng hợp';
    datadogRum.addError(error, {
      ...common,
      component: 'checkout-lab'
    });
    finish('failed');
  } finally {
    datadogRum.stopDurationVital('checkout_response', { vitalKey });
    busy = false;
    buttons.forEach(button => { button.disabled = false; });
  }
}

for (const [id, mode] of Object.entries(modes)) {
  document.getElementById(id).addEventListener('click', () => {
    void runAttempt(mode);
  });
}
```

Code phải chạy sau khi DOM controls đã tồn tại. Mốc kết thúc ở đây là code đã cập nhật vùng DOM kết quả; nó không khẳng định pixel đã được vẽ lên màn hình hay giao dịch thật đã commit. `duration_ms` đo tới mốc trong `finish`, còn vital dừng ngay sau phần xử lý trong `finally`, nên hai số có thể chênh nhỏ.

Với kịch bản rejected, không phát error chỉ vì kết quả nghiệp vụ không được chấp nhận. Kịch bản error phát custom error để điều tra và một terminal outcome failed. Trong ứng dụng thật, phân loại dựa trên contract API và xử lý nghiệp vụ, không suy từ tên button.

## 9. Kiểm chứng lab trong RUM Explorer

Thực hiện bốn lượt bằng clicks thật, đợi mỗi lượt kết thúc rồi mới chọn lượt tiếp theo. Ghi application/env/version, thời điểm bắt đầu và browser của bài thử.

Kỳ vọng theo contract lab:

| Kịch bản | Started | Finished outcome | Error chủ động | Duration tương đối |
|---|---:|---|---|---|
| Success | 1 | `succeeded` | Không | Khoảng 250 ms cộng overhead |
| Slow | 1 | `succeeded` | Không | Khoảng 1.600 ms cộng overhead |
| Rejected | 1 | `rejected` | Không | Khoảng 250 ms cộng overhead |
| Technical error | 1 | `failed` | Có | Khoảng 250 ms cộng overhead |

Đây là kỳ vọng của code tổng hợp, không phải số đã đo trong môi trường của bạn. Timers, browser scheduling, hoạt động nền và overhead có thể làm số thực tế lớn hơn thời gian mock.

Trong Explorer:

1. Chọn đúng application và cửa sổ lab.
2. Chọn Actions, tìm custom event names đã phát; đối chiếu `action.name`, loại action và Custom Attributes trên event panel.
3. Xem `flow`, `measurement_version`, `scenario`, `outcome` và `duration_ms` có đúng giá trị không.
4. Ghi `session.id`/`view.id` của một lượt để quay lại timeline.
5. Tìm lỗi tổng hợp của kịch bản error ở event type Errors.
6. Tìm vital `checkout_response` theo thuộc tính `vital.name` trong khả năng hiển thị vitals của phiên bản sản phẩm đang dùng.

RUM Explorer cho phép chọn event type, tìm bằng attributes và tạo facets/measures từ event panel. Custom attributes cần được cấu hình theo khả năng indexing/facet/measure đang dùng để phục vụ filter hoặc biểu đồ. [Search RUM events and configure attributes](https://docs.datadoghq.com/real_user_monitoring/explorer/search/).

Khi dùng custom duration vital, duration được phát khi stop measurement. Dùng đúng tên/field và đơn vị measure của vital trong UI để so với `duration_ms` do lab tự định nghĩa. [Custom performance telemetry](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/monitoring_page_performance/#create-custom-performance-telemetry).

Không mặc định mọi attributes của action đều có trên error/vital hay mọi custom field đều có thể group ngay. Bắt đầu từ một event thực rồi chọn attribute path trong panel để tạo query đúng schema.

Ví dụ filter theo modern action attributes, sau khi xác nhận giá trị thực:

```text
@action.type:custom @action.name:checkout_started
@action.type:custom @action.name:checkout_finished
```

Các attributes action chuẩn được mô tả trong dữ liệu Browser RUM; custom action names và auto click target names cần được đọc đúng trường. [Browser RUM action attributes](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/data_collected/#action-attributes).

### Kiểm tra duplicate và sự kiện còn thiếu

Trong phạm vi bốn lượt thử đã hoàn tất, mong đợi bốn started và bốn finished theo code lab, không phải tổng tám auto/custom click actions. Đọc event IDs và timestamps nếu số đếm khác dự kiến; một session có thể chứa nhiều lượt lab.

Để thử phần mở đầu funnel, thêm `checkout_opened` tại nơi ứng dụng thực sự chuyển vào bước checkout một lần theo contract, không phát trong mỗi re-render. Lab ở đây chủ yếu kiểm chứng started, terminal outcome và duration; nó chưa tự thiết lập một phép tính funnel end-to-end trong Product Analytics.

Một test âm có ích là đóng hoặc điều hướng khỏi page khi đang chạy slow. Có thể không còn terminal/vital stop được quan sát. Ghi đây là giới hạn vòng đời/telemetry, không gán backend failure từ thao tác đó; mock cũng không đại diện hệ thống backend thật.

## 10. Từ một hành trình chậm tới lớp gây vấn đề

Với ứng dụng thực, mở session/view chứa lượt chậm và xem actions, errors, resources, long tasks và replay nếu có recording. Timeline giúp chọn request hoặc đoạn UI cần điều tra; các IDs và thời điểm cụ thể quan trọng hơn việc chỉ có cùng URL.

| Dạng quan sát | Hướng điều tra tiếp |
|---|---|
| Click có, started không có | Validation, disabled/guard, event handler và contract phát mốc |
| Started có, terminal không có | Pending work, navigation, lỗi code hoặc mất đường thu |
| Resource chậm, terminal duration tăng tương ứng | Network/backend và payload, sau khi xác minh đúng request |
| Resources ổn nhưng UI cập nhật chậm | Main thread, rendering, data transformation và component lifecycle |
| HTTP thành công nhưng outcome rejected | Contract dữ liệu và quy tắc nghiệp vụ |
| Success event có nhưng UI vẫn lỗi | Mốc success quá sớm hoặc code path render chưa được đo |
| Tỷ lệ finished cao hơn started | Duplicate mốc, cửa sổ không cùng cohort hoặc bước instrument sai |
| Chỉ một variant có chậm/lỗi | Release/configuration của nhánh và phân bố mẫu |

Correlation không đủ để khẳng định nguyên nhân. Một request ảnh chạy song song có thể không nằm trên đường quyết định kết quả checkout. Đối chiếu code flow hoặc trace/logs phía backend khi có liên kết phù hợp.

Replay giúp thấy UI và thao tác người dùng, còn telemetry giúp đo thời gian và outcome. Recording được mask, bị thiếu đoạn hoặc không có ở mọi session cần được ghi nhận như giới hạn bằng chứng. Đừng dùng một replay làm tỷ lệ lỗi của toàn population.

### Giữ trạng thái chưa rõ khi timeout

Nếu browser timeout sau submit, server có thể đã chấp nhận giao dịch. Cần một cơ chế kiểm tra trạng thái bằng định danh đã được thiết kế trước khi cho phép người dùng tạo yêu cầu mới. User-action telemetry không thay idempotency hoặc cơ sở dữ liệu giao dịch.

Với luồng redirect qua nhà cung cấp bên ngoài, phép đo cùng-runtime có thể dừng trước khi người dùng quay lại. Phân tích nhiều bước cần các milestone và identity phù hợp; không coi một timer bị mất khi unload là kết quả bằng 0.

## 11. Dashboard và cảnh báo theo hành trình

Một dashboard vận hành có thể gồm bốn phần song song:

| Nhóm | Nội dung |
|---|---|
| Volume | Started, terminal outcomes và cỡ mẫu theo thời gian |
| Kết quả | Success/rejected/failed/unknown theo định nghĩa population |
| Thời gian | Phân bố duration của từng outcome và từng phân khúc |
| Điều tra | Errors/resources/frustration cùng liên kết session/view |

Ghi rõ đơn vị: “lần thử”, “unique sessions” hoặc “unique users”. Đặt tên như “p95 thời gian cập nhật kết quả checkout của successful attempts” nếu đó là tập đang đo, thay vì “checkout latency” không có mốc.

Với cảnh báo, bắt đầu từ mục tiêu người dùng và lượng traffic đủ để đánh giá. Một threshold dựa trên vài events dễ dao động; một conversion alert còn cần cửa sổ hoàn tất phù hợp để không báo giảm giả khi nhiều attempts mới bắt đầu.

Có thể tách các điều kiện cần hành động:

- Error outcomes tăng trong một release/phân khúc quan trọng.
- Duration của một bước vượt mục tiêu khi volume đủ dùng.
- Started tiếp tục có nhưng terminal observations giảm bất thường.
- Frustration tăng quanh bước quan trọng và cần xem session mẫu.

Các điều kiện này là thiết kế vận hành; khả năng tạo monitor cụ thể phụ thuộc nguồn metric/query và sản phẩm đã cấu hình. Kiểm tra preview và dữ liệu thực trước khi dùng kết quả cho quyết định release.

Một kết luận trước/sau release nên so cùng contract, cùng segment và cùng chính sách thu. Nếu đổi sampling, event schema hoặc nơi phát success, ghi annotation và tách phân tích instrumentation khỏi thay đổi trải nghiệm.

## 12. Giữ chi phí và dữ liệu thu ở mức có ích

Chọn một số hành trình quan trọng và những mốc thật sự phục vụ câu hỏi vận hành. Không phát custom action cho mỗi lần gõ phím, mỗi item render hoặc mọi polling tick nếu không có mục tiêu phân tích tương ứng.

Tên event, outcome, component và variant nên có tập giá trị hữu hạn. IDs của attempts có thể hữu ích cho đối soát chọn lọc, nhưng không làm tên action/vital hoặc dimension dashboard mặc định. Không gửi nguyên form, query tìm kiếm nhạy cảm hoặc payment details làm context.

Đánh giá cả thu tại SDK, retention của dữ liệu và Replay khi lập kế hoạch sử dụng. Dataset được giữ vì có lỗi là tập điều tra có chọn lọc; không dùng nó như mẫu ngẫu nhiên để ước lượng mọi conversion của traffic.

Khi nâng SDK, đối chiếu migration guide và chạy lại workload nhỏ đã biết. Action naming/privacy hoặc timing behavior thay đổi có thể làm chart đổi ngay cả khi code nghiệp vụ giữ nguyên. Khóa phiên bản measurement giúp giữ lịch sử có thể diễn giải.

## 13. Tiêu chí hoàn tất một hành trình được đo

Một bản ghi triển khai đủ dùng có thể theo mẫu:

```text
Hành trình và owner:
Đơn vị: click / attempt / session / user:
Mốc start, terminal và conversion window:
Định nghĩa succeeded / rejected / failed / unknown:
Event names và measurement version:
SDK/runtime/application/env/service/version:
Nguồn duration và đơn vị:
Guard chống duplicate cùng retry semantics:
Population, sampling và retention đang phân tích:
Bốn kịch bản lab và bằng chứng event thực:
Phạm vi resources/errors/replay/backend đã nối:
Giới hạn navigation, redirect và mất telemetry:
```

Bạn đạt mục tiêu khi chứng minh được một lần thử bắt đầu ở đâu, kết thúc theo outcome nào, được đo tới mốc nào và được đếm ra sao trong hành trình. Nhờ vậy, dữ liệu RUM có thể chỉ ra bước làm người dùng chờ hoặc không hoàn tất, đồng thời giữ kết luận phù hợp với những gì ứng dụng thực sự quan sát được.