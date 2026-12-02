# Cấu hình sampling cho RUM và Session Replay

Sampling quyết định những phiên nào được thu thập và những bản ghi nào còn có thể dùng khi điều tra. Một cấu hình quá thấp có thể bỏ lỡ lỗi hiếm; cấu hình quá rộng có thể tạo nhiều dữ liệu không được sử dụng. Cần chọn tỷ lệ dựa trên câu hỏi vận hành, lượng truy cập và ngân sách dữ liệu, đồng thời hiểu rõ mỗi tỷ lệ áp dụng ở đâu.

Bài thuộc chương RUM và Session Replay của module Datadog. Các ví dụ cấu hình sử dụng Browser SDK để giải thích quan hệ giữa RUM, Session Replay, retention và APM. Khái niệm có thể áp dụng khi lập kế hoạch cho mobile, nhưng tên API và điều kiện của từng SDK cần được đối chiếu riêng. Mọi tỷ lệ dưới đây là ví dụ học tập, không phải cấu hình mặc định nên áp dụng cho mọi ứng dụng.

## 1. Phân biệt các điểm chọn dữ liệu

Một session đi qua nhiều điều kiện trước khi có thể xem đầy đủ trong Datadog:

```mermaid
flowchart TD
    A[Phiên sử dụng ứng dụng] --> B[SDK hoạt động và được phép thu]
    B --> C[Sampling session tại SDK]
    C --> D[Dữ liệu RUM được gửi và ingest]
    D --> E[Metrics từ dữ liệu ingest]
    D --> F[Retention filters và quota]
    F --> G[Session chi tiết có thể truy vấn]
    C --> H[Chọn Session Replay và thời điểm ghi]
    H --> I[Dữ liệu Replay đã thu]
    I --> F
    D --> J[Correlation với trace theo cấu hình]
```

Sơ đồ giúp phân biệt ba câu hỏi:

1. **Có thu và gửi session không?** Đây là phạm vi sampling tại SDK.
2. **Có ghi replay không, ghi từ lúc nào?** Đây là phạm vi chọn và điều khiển Replay.
3. **Có giữ session chi tiết để tìm lại không?** Đây là phạm vi retention khi dùng mô hình tương ứng.

Datadog phân biệt sampling phía client ở đầu session với sampling/retention phía server sau ingestion. Server-side retention filters thuộc RUM without Limits. [Best Practices for RUM Sampling](https://docs.datadoghq.com/real_user_monitoring/guide/best-practices-for-rum-sampling/).

Không thể coi mọi khoảng trống dữ liệu là sampling. SDK tải thất bại, consent, bộ chặn, mạng, cấu hình site hoặc time range sai cũng có thể làm người điều tra không thấy dữ liệu.

## 2. Hai tỷ lệ Browser RUM cần nhớ

| Tham số | Ý nghĩa trong cấu hình Browser |
| --- | --- |
| `sessionSampleRate` | Tỷ lệ session được chọn để thu RUM tại SDK |
| `sessionReplaySampleRate` | Tỷ lệ chọn Replay trong tập session RUM đã được lấy mẫu |

Hai giá trị dùng đơn vị phần trăm, từ 0 đến 100. `sessionReplaySampleRate` được áp dụng sau tỷ lệ session RUM, không phải một tỷ lệ độc lập trên toàn bộ khách truy cập. [Browser RUM & Session Replay sampling](https://docs.datadoghq.com/real_user_monitoring/guide/sampling-browser-plans/).

Ví dụ:

```javascript
datadogRum.init({
  // Cac tham so application, site va service khac
  sessionSampleRate: 40,
  sessionReplaySampleRate: 25,
});
```

Trong mô hình đơn giản:

```text
RUM:    40% số session đủ điều kiện
Replay: 25% trong số session RUM đó

Replay so với tập ban đầu:
40% × 25% = 10%
```

Không phải `40% + 25% = 65%`. Replay là một khả năng bổ sung của một phần session RUM, không phải một tập session khác để cộng thẳng vào lượng RUM.

### 2.1. Một bảng tính kỳ vọng

Giả sử có 100.000 session đủ điều kiện và chưa xét mất dữ liệu, điều khiển ghi thủ công hay retention:

| RUM rate | Replay rate | RUM kỳ vọng | Replay kỳ vọng | Replay trên tập ban đầu |
| ---: | ---: | ---: | ---: | ---: |
| 100% | 0% | 100.000 | 0 | 0% |
| 100% | 10% | 100.000 | 10.000 | 10% |
| 50% | 10% | 50.000 | 5.000 | 5% |
| 40% | 25% | 40.000 | 10.000 | 10% |
| 20% | 50% | 20.000 | 10.000 | 10% |
| 10% | 100% | 10.000 | 10.000 | 10% |

Ba dòng cuối có cùng số replay kỳ vọng nhưng lượng RUM khác nhau. Chúng không tương đương về khả năng phân tích metrics, lỗi hoặc những session không có Replay.

Ví dụ nếu giữ RUM 10% và Replay 100%, bạn quan sát trực quan một phần nhỏ phiên. Nếu giữ RUM 100% và Replay 10%, bạn có phạm vi RUM rộng hơn nhưng vẫn chỉ ghi Replay cho một phần. Nên chọn theo mục tiêu thay vì chỉ nhìn số replay cuối cùng.

### 2.2. Công thức để lập kế hoạch

Đặt:

```text
N = số session trong tập đủ điều kiện
r = sessionSampleRate / 100
q = sessionReplaySampleRate / 100

RUM kỳ vọng     = N × r
Replay kỳ vọng  = N × r × q
RUM không Replay kỳ vọng = N × r × (1 - q)
```

Đây là công thức cho đường sampling thông thường. Phiên không tới điểm ghi thủ công, ghi cưỡng bức, sự cố SDK, retention và quota cần được xét riêng.

“Đủ điều kiện” nghĩa là điều kiện thu thập đã được đáp ứng theo cấu hình ứng dụng. Không lấy toàn bộ lượt HTTP trên CDN làm N rồi kỳ vọng bằng số session RUM; một session có nhiều request và không phải request nào cũng thuộc một trình duyệt được thu.

## 3. Sampling theo session không phải bốc thăm mỗi event

### 3.1. Giữ bối cảnh của một hành trình

Trong client-side sampling, Browser SDK quyết định chọn session ở đầu phiên. Các view và telemetry liên quan của session bị loại sẽ không được thu theo đường thông thường. [Browser advanced configuration](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/advanced_configuration/).

Điều này khác với:

```text
Mỗi lần click → lấy ngẫu nhiên 10%
Mỗi lỗi → lấy ngẫu nhiên 10%
Mỗi resource → lấy ngẫu nhiên 10%
```

Nếu tự thêm một phép `Math.random()` vào mọi handler lỗi, bạn đang tạo thêm một lớp chọn event với hành vi khác. Một session được giữ có thể vẫn mất chính lỗi cần điều tra do lớp chọn tự tạo đó.

Ưu tiên cơ chế sampling được hỗ trợ để giữ hiểu biết rõ ràng về tập dữ liệu. Chỉ thêm cơ chế riêng khi có nhu cầu đã xác định và có cách đánh giá tác động.

### 3.2. Reload không nhất thiết tạo một lần chọn mới

Một session có thể kéo dài qua nhiều trang hoặc lần điều hướng. Reload cùng tab không phải bằng chứng đã tạo một session độc lập và thực hiện bốc thăm mới.

Khi xác minh tỷ lệ trong lab, cần tạo các session độc lập theo cơ chế được hỗ trợ. Đừng reload mười lần rồi kết luận “10% phải có đúng một lần gửi”.

Datadog cung cấp API dừng session; một session mới bắt đầu ở tương tác tiếp theo. Đây có thể là công cụ kiểm chứng trong lab với phiên bản SDK hỗ trợ, không phải thao tác nên gọi liên tục trong production để ép lấy mẫu lại. [Browser SDK public API](https://datadoghq.dev/browser-sdk/interfaces/_datadog_browser-rum.DatadogRum.html).

### 3.3. Session, view, người dùng và số request có mẫu số khác nhau

Một session có thể có 2 view hoặc 100 view. Vì vậy, lấy 20% session không bảo đảm đúng 20% resource events, byte gửi hoặc người dùng được định danh trong từng khoảng.

Ví dụ:

| Session giả định | Số resource events |
| --- | ---: |
| A | 10 |
| B | 20 |
| C | 1.000 |

Nếu C được chọn còn A và B không được chọn, tỷ lệ session giữ là một phần ba nhưng phần lớn resource events lại thuộc session đã giữ. Khi lập kế hoạch băng thông, cần thêm đặc điểm độ dài và mức hoạt động của phiên.

Không dùng tỷ lệ session làm công thức chính xác cho mọi loại dữ liệu hoặc hóa đơn.

## 4. Giá trị kỳ vọng không phải quota cứng

### 4.1. Mẫu nhỏ có thể khác tỷ lệ cấu hình

Với 100 session và tỷ lệ 10%, số được chọn không bắt buộc đúng 10. Kết quả có thể thấp hơn hoặc cao hơn do việc chọn ngẫu nhiên.

Trong mô hình độc lập, xác suất không chọn được phiên nào trong n phiên là:

```text
P(không có mẫu) = (1 - r)^n
```

Ví dụ một lỗi chỉ ảnh hưởng 10 session, RUM rate là 10%:

```text
P(không thu session lỗi nào)
  = 0,9^10
  ≈ 34,9%
```

Đây là phép tính xác suất minh họa với giả thiết các quyết định độc lập và cùng tỷ lệ. Nó cho thấy một tỷ lệ trông hợp lý với tổng lưu lượng lớn vẫn có thể bỏ lỡ nhóm nhỏ.

### 4.2. Lỗi hiếm cần được tính theo nhóm thực sự quan tâm

Giả sử ứng dụng có một triệu session mỗi ngày, nhưng chỉ 20 session dùng một tính năng mới. RUM 1% cho toàn ứng dụng tạo nhiều dữ liệu ở mức tổng, nhưng số session của tính năng mới kỳ vọng chỉ là 0,2.

Các câu hỏi nên đặt trước khi hạ tỷ lệ:

- Nhóm ít lưu lượng quan trọng nhất có bao nhiêu session?
- Mục tiêu là theo dõi xu hướng hay tìm ví dụ của một lỗi hiếm?
- Cần bao nhiêu session đủ bối cảnh cho mỗi incident?
- Có rollout/canary nào cần mức quan sát cao hơn?
- Có thể dùng retention để giữ phiên quan trọng sau khi đã ingest không?

Đừng dùng số session toàn ứng dụng để suy rằng mọi browser, phiên bản hoặc vùng đều có đủ mẫu.

### 4.3. Sampling không tự phát hiện lỗi trong tương lai

Head-based sampling không biết trước một session sẽ lỗi hay chậm. Nếu nó loại phiên ngay từ đầu, retention filter phía server không thể lấy lại telemetry chưa gửi.

Muốn ưu tiên giữ phiên lỗi sau khi biết có lỗi, cần một đường ingest đủ rộng và cơ chế retention tương ứng. Muốn có Replay trước thời điểm lỗi, còn phải bảo đảm đoạn đó đã được ghi; giữ lại RUM error không tự sinh hình ảnh của quá khứ.

## 5. Một cấu hình Browser SDK có chủ đích

Ví dụ cho ứng dụng lab:

```javascript
import { datadogRum } from '@datadog/browser-rum';

const samplingPolicy = {
  id: 'lab-baseline-01',
  rumRate: 40,
  replayRate: 25,
};

datadogRum.init({
  applicationId: '<APPLICATION_ID>',
  clientToken: '<CLIENT_TOKEN>',
  site: '<DATADOG_SITE>',

  service: 'storefront-web',
  env: 'lab',
  version: 'lab-01',

  sessionSampleRate: samplingPolicy.rumRate,
  sessionReplaySampleRate: samplingPolicy.replayRate,

  trackResources: true,
  trackLongTasks: true,
  trackUserInteractions: true,

  trackingConsent: 'not-granted',
  defaultPrivacyLevel: 'mask',
});

datadogRum.setGlobalContextProperty(
  'sampling_policy',
  samplingPolicy.id
);

export function applyObservabilityPreference(allowed) {
  datadogRum.setTrackingConsent(
    allowed ? 'granted' : 'not-granted'
  );
}
```

Đây là mẫu JavaScript cho lab đã có SDK, không phải toàn bộ tích hợp ứng dụng. Cần thay application/site/client token, khởi tạo đúng thời điểm và nối preference với lựa chọn thực tế của người dùng. [Browser client-side setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/setup/client/).

`sampling_policy` là context tự quy ước để nhận biết chính sách của ví dụ; nó không tự thay đổi sampling hoặc retention phía Datadog.

### 5.1. Ghi rõ tỷ lệ thay vì phụ thuộc mặc định

Tài liệu Browser SDK ghi nhận từ v5, `sessionReplaySampleRate` mặc định là 0 và session được chọn Replay tự bắt đầu ghi, trừ khi cấu hình điều khiển thủ công. Khi nâng cấp từ cấu hình cũ, cần đối chiếu hành vi theo phiên bản. [Browser SDK upgrade](https://docs.datadoghq.com/real_user_monitoring/guide/browser-sdk-upgrade/).

Một hệ thống nên quản lý rõ:

```text
SDK version
Application và site
RUM rate
Replay rate
Tự động hay ghi thủ công
Privacy/consent
Retention/quota nếu có
Ngày áp dụng và owner
```

Nếu chỉ ghi “RUM sampling 10%”, người trực chưa biết đó là 10% ở SDK hay giữ 10% sau ingestion.

### 5.2. Consent và privacy không phải nút sampling

`trackingConsent: 'not-granted'` và trạng thái lấy mẫu trả lời hai câu hỏi khác nhau. Browser SDK cho phép cập nhật consent qua `setTrackingConsent()`; ứng dụng cần cung cấp trạng thái đúng theo luồng của mình. [Browser advanced configuration](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/advanced_configuration/).

Sampling 1% không phải một cơ chế tự động làm an toàn nội dung của 1% đó. Replay privacy cần được cấu hình và kiểm chứng riêng; dữ liệu bị mask ở SDK không được thu nguyên dạng để mở lại sau. [Session Replay privacy options](https://docs.datadoghq.com/session_replay/privacy_options/).

## 6. Điều khiển thời điểm ghi Replay

### 6.1. Ghi toàn phiên được chọn hay chỉ từ một trạng thái?

Nếu mục tiêu là xem hành trình trước lỗi, ghi từ đầu những session được chọn có thể hữu ích. Nếu chỉ cần một luồng cụ thể như giỏ hàng, có thể bắt đầu ghi khi vào luồng đó để giảm phần không cần thiết.

Mẫu cấu hình bổ sung cho ứng dụng lab:

```javascript
datadogRum.init({
  // Application/site/service va cac tham so can thiet khac
  sessionSampleRate: 100,
  sessionReplaySampleRate: 20,
  startSessionReplayRecordingManually: true,
  defaultPrivacyLevel: 'mask',
});
```

Các tham số cần được ghép vào đúng một lần `init()` của ứng dụng; không gọi khởi tạo hai lần vì ví dụ được tách thành nhiều đoạn.

Khi ứng dụng vào trạng thái đã xác định:

```javascript
export function onCheckoutEntered() {
  datadogRum.startSessionReplayRecording();
}

export function onCheckoutLeft() {
  datadogRum.stopSessionReplayRecording();
}
```

`startSessionReplayRecordingManually`, start và stop là cơ chế Browser Replay được hỗ trợ. Lời gọi start thông thường không có nghĩa mọi session đều được chọn ngoài tỷ lệ đã cấu hình. [Session Replay setup](https://docs.datadoghq.com/session_replay/browser/setup_and_configuration/).

Nếu một session không bao giờ vào checkout, nó có thể có RUM mà không có Replay. Với cùng replay rate, cách ghi theo trạng thái sẽ cho số bản ghi thực tế khác ví dụ giả định ghi tự động cho mọi session được chọn.

### 6.2. Bắt đầu sau lỗi không khôi phục được trước lỗi

Giả sử lỗi xảy ra lúc 10:05 và ứng dụng mới bắt đầu ghi Replay lúc đó. Đoạn 10:00–10:05 chưa ghi không tự xuất hiện.

Có thể vẫn điều tra các RUM events đã thu trước lỗi, nhưng dữ liệu hình ảnh có ranh giới riêng. Hãy đặt tên chính sách đúng mục đích:

```text
Replay từ đầu một phần session
≠ Replay từ lúc vào checkout
≠ Replay từ lúc phát hiện vấn đề
```

Chọn phương án dựa trên nhu cầu tái hiện, không chỉ phần trăm muốn thấy trên dashboard.

### 6.3. Force recording là một đường thu đặc biệt

Browser SDK có tùy chọn `startSessionReplayRecording({ force: true })` để bắt đầu ghi cho phần còn lại của session kể cả khi ban đầu không được chọn Replay. Cần kiểm tra phiên bản, điều kiện và tác động của đường này trước khi sử dụng. [Browser Replay manual recording](https://docs.datadoghq.com/session_replay/setup_and_configuration/#start-or-stop-the-recording-manually).

Khi dùng RUM without Limits, forced replays thuộc cơ chế giữ riêng. Vì vậy, không tính toàn bộ lượng Replay chỉ bằng `N × r × q` nếu ứng dụng còn gọi force theo các điều kiện khác.

Không gắn force vào mọi click hoặc mọi lỗi mà chưa có phạm vi. Một lỗi vòng lặp hay một điều kiện quá rộng có thể làm lượng bản ghi tăng mạnh so với kế hoạch sampling nền.

## 7. RUM without Limits: chọn dữ liệu giữ sau ingestion

### 7.1. Phạm vi metrics và phạm vi session chi tiết

RUM without Limits tách ingestion với retention của session chi tiết. Metrics trên dữ liệu đã ingest được tính trước khi giữ hoặc loại session theo retention; điều này không bao gồm session bị SDK loại ngay từ đầu. [RUM without Limits](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/), [Analyze Performance with Metrics](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/metrics/).

Ví dụ:

```text
100.000 session đủ điều kiện
SDK giữ 50%
→ khoảng 50.000 session đi vào đường ingest

Retention giữ một phần của tập đó
→ session chi tiết có thể ít hơn 50.000

Metrics trước retention phản ánh tập ingest,
không tự khôi phục 50.000 session SDK đã bỏ.
```

Không dùng cụm “metrics 100%” mà bỏ mẫu số. Cần nói “100% dữ liệu đã ingest” khi đó là phạm vi thực tế.

### 7.2. Retention filter dựa vào event, quyết định giữ cả session

Retention filters xét các event theo điều kiện và tỷ lệ. Khi có quyết định giữ hợp lệ, session cùng các sự kiện được giữ; việc một event không được chọn chưa có nghĩa mọi event sau của session đều không còn cơ hội. [Retain Data with Retention Filters](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/retention_filters/).

Một thiết kế ví dụ:

| Ưu tiên | Phạm vi cần giữ | Tỷ lệ minh họa |
| --- | --- | ---: |
| Cao | Session có Replay cần dùng | 100% trong phạm vi được chọn |
| Cao | Lỗi quan trọng hoặc release canary | 100% theo điều kiện đã định |
| Trung bình | Luồng nghiệp vụ có giá trị điều tra | 50% hoặc mức đã đánh giá |
| Nền | Session hoàn tất còn lại | 5% |

Tỷ lệ ở bảng không phải khuyến nghị áp dụng nguyên vẹn. Phải ước lượng số lượng cho từng nhóm, phần giao nhau và quota trước khi bật.

### 7.3. Đặt filter cụ thể trước filter rộng

Một event dừng ở filter khớp đầu tiên cho lần đánh giá đó. Vì vậy, filter rộng ở trên có thể làm filter cụ thể phía dưới không nhận được chính event cần giữ.

Datadog khuyến nghị filter cụ thể/tỷ lệ cao phía trên và fallback tổng quát phía dưới. Với fallback, `@session.is_active:false` giúp chờ session kết thúc để các filter quan trọng có cơ hội trước. [Retention Filter Best Practices](https://docs.datadoghq.com/real_user_monitoring/guide/retention_filter_best_practices/).

Ví dụ kế hoạch lab:

```text
1. Giữ session có replay được cần đến
2. Giữ session có lỗi của chức năng quan trọng
3. Giữ session của release canary đang điều tra
4. Giữ tỷ lệ nhỏ session đã kết thúc còn lại
```

Các query minh họa cần được chọn đúng loại event trong UI, chẳng hạn:

```text
@session.has_replay:true

@type:error

@type:session @session.is_active:false
```

Không dùng `@session.error.count:<2` để đại diện chắc chắn “session không lỗi” ngay lúc bắt đầu. Bộ đếm có thể còn thay đổi trong khi phiên đang diễn ra.

### 7.4. Không cộng tỷ lệ các filter

Nếu một session vừa có replay vừa có lỗi, nó có thể nằm trong nhiều điều kiện. Không tính `100% + 50%` thành 150% hoặc nhân tất cả filter để dự báo dữ liệu.

Lập kế hoạch theo tập hợp:

```text
Session có Replay
hợp với session lỗi
hợp với session canary
hợp với mẫu nền
```

Cần tránh đếm lặp phần giao nhau. Thứ tự event, cập nhật session và quyết định giữ làm số lượng thực tế phức tạp hơn phép cộng tỷ lệ từng dòng.

Đối chiếu ước lượng với dữ liệu sử dụng thực sau khi cấu hình để điều chỉnh chính sách.

## 8. Replay đã ghi chưa chắc là Replay sẽ được giữ

### 8.1. Hai quyết định khác nhau

Ở phía browser, bạn chọn có ghi Replay không. Ở phía Datadog trong mô hình retention, bạn còn chọn giữ session nào.

Nếu SDK ghi Replay cho nhiều session nhưng retention không giữ các session đó, trải nghiệm tìm lại không giống kế hoạch “mọi replay đã thu đều xem được”. Cần thiết kế rõ filter liên quan Replay.

Tài liệu retention mô tả việc giữ session có Replay đi kèm giữ bản ghi và tác động sử dụng tương ứng. Forced Replay có đường giữ mặc định riêng. [Retention filters và Replay](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/retention_filters/#how-retention-filters-work-with-replays).

Ví dụ:

```text
Mục tiêu:
Có khoảng 2.000 session Replay để điều tra/ngày

Không đủ nếu chỉ đặt:
SDK dự kiến ghi 2.000 Replay/ngày

Còn cần:
Kiểm tra session Replay được giữ,
quota, điều kiện ghi và dữ liệu thực nhận.
```

### 8.2. Giữ lỗi không đồng nghĩa có Replay của lỗi

Nếu chỉ 5% session có Replay nhưng retention giữ mọi session lỗi đã ingest, phần lớn session lỗi có thể vẫn không có dữ liệu hình ảnh.

Kết quả đó hợp lý nếu chiến lược ưu tiên metrics/error stack rộng và chỉ cần một số ví dụ Replay. Nếu mục tiêu là nhìn thao tác của mọi lỗi quan trọng, phải thiết kế đường ghi và lượng dữ liệu riêng; không kỳ vọng retention tự bổ sung đoạn chưa thu.

Một bảng chính sách nên có cả hai cột:

| Nhóm | Chính sách thu Replay | Chính sách giữ chi tiết |
| --- | --- | --- |
| Lưu lượng nền | Một tỷ lệ nhỏ | Một mẫu nền |
| Canary mới | Tỷ lệ đã dự trù | Ưu tiên giữ theo release |
| Luồng checkout | Ghi từ đầu hoặc từ trạng thái đã chọn | Giữ tập cần điều tra |
| Phiên lỗi | Tùy dữ liệu đã ghi hoặc đường thu có chủ đích | Giữ theo điều kiện lỗi |

## 9. Quota là công cụ giữ dữ liệu, không phải giới hạn mọi chi phí

Retention quota cấu hình số session giữ mỗi ngày cho application. Khi đạt ngưỡng, Datadog có lựa chọn dừng giữ hoặc giảm còn 10% những session lẽ ra được giữ; permanent retention filters là ngoại lệ không bị quota này áp dụng. [Retention Quotas](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/retention_quotas/).

### 9.1. Hiểu tác động đến khả năng điều tra

Giả sử quota đạt lúc 15:00. Nếu chọn dừng retention, một sự cố lúc 18:00 có thể có ít session chi tiết hơn cần thiết, dù SDK vẫn hoạt động theo cấu hình thu.

Quota vì vậy cần gắn với:

- Giờ reset và phạm vi application.
- Lưu lượng theo thời gian trong ngày.
- Nhóm dữ liệu ưu tiên.
- Cách xử lý khi tiến gần hoặc đạt quota.
- Owner theo dõi sử dụng.
- Khoảng trống điều tra chấp nhận được.

Không đặt một quota chỉ để khớp ngân sách rồi coi mọi incident còn đủ bằng chứng.

### 9.2. Dừng giữ và giảm tỷ lệ có đánh đổi khác nhau

| Chính sách khi đạt ngưỡng | Lợi ích lập kế hoạch | Hạn chế |
| --- | --- | --- |
| Dừng giữ | Hạn chế phần giữ thuộc phạm vi quota | Có thể tạo khoảng trống chi tiết đến khi reset |
| Giảm retention | Tiếp tục có một phần dữ liệu | Không phải một trần cứng cho mọi dữ liệu/sản phẩm |
| Điều chỉnh chính sách trước ngưỡng | Giữ chủ động tập quan trọng | Cần theo dõi và quy trình cập nhật |

Theo dõi số session bị quota chặn; Datadog có metric `rum.measure.usage.quota_blocked_sessions` cho nhu cầu này. [Theo dõi quota usage](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/retention_quotas/#monitor-quota-usage).

Quota retention không tự giới hạn băng thông browser, mọi lượng APM hoặc toàn bộ chi phí quan sát. Cần xem các đường dữ liệu riêng.

## 10. Tăng RUM rate mà không vô tình tăng Replay quá mạnh

Giả sử cấu hình cũ:

```text
N = 100.000 session/ngày
RUM rate = 20%
Replay rate = 10%

Replay kỳ vọng = 100.000 × 0,2 × 0,1 = 2.000
```

Bạn muốn tăng RUM lên 100% để có phạm vi metrics ingest rộng hơn. Nếu giữ Replay 10%:

```text
Replay mới = 100.000 × 1 × 0,1 = 10.000
```

Lượng Replay kỳ vọng tăng năm lần, dù mục tiêu ban đầu chỉ là tăng RUM.

Để giữ khoảng 2.000 Replay trong các giả thiết không đổi:

```text
q mới = r cũ × q cũ / r mới
       = 0,2 × 0,1 / 1
       = 0,02

Replay rate mới = 2%
```

Datadog cũng hướng dẫn điều chỉnh tỷ lệ Replay khi tăng RUM trong quá trình dùng RUM without Limits. [Điều chỉnh sampling cho ứng dụng hiện có](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/).

### 10.1. Công thức giữ lượng thu ổn định cần giả thiết

Công thức trên giả định:

- Lưu lượng N không đổi.
- Tập đủ điều kiện không thay đổi.
- Cơ chế ghi tự động/thủ công không đổi.
- Không thêm force recording.
- Độ dài session và điều kiện thu không đổi đáng kể.

Nếu traffic tăng gấp đôi trong cùng lúc rollout, Replay kỳ vọng vẫn có thể tăng gấp đôi dù tích hai tỷ lệ được giữ nguyên.

### 10.2. Theo dõi cả lượng tuyệt đối và tỷ lệ

Một dashboard chỉ có “Replay rate = 2%” không cho biết đang tạo 200 hay 200.000 bản ghi. Đặt lượng session ingest/retained/replay và policy version cạnh tỷ lệ.

Khi thay đổi chính sách, ghi trước/sau:

```text
RUM rate
Replay rate
Cơ chế ghi
Retention/quota
Traffic kỳ vọng
APM sampling liên quan
Mức dữ liệu mong muốn
Mốc đánh giá lại
```

## 11. APM trace sampling là một đường khác

### 11.1. traceSampleRate không phải Replay rate

Browser `traceSampleRate` điều khiển lựa chọn tracing liên quan backend; nó không thay `sessionSampleRate` của RUM. Cấu hình truyền quyết định sampling còn phụ thuộc `traceContextInjection` và phía backend. [Connect RUM and Traces](https://docs.datadoghq.com/real_user_monitoring/correlate_with_other_telemetry/apm/).

Cần phân biệt:

```text
Có RUM session
≠ có Replay
≠ có backend trace được ingest
≠ có backend trace được index để tìm
```

Tăng RUM rate có thể làm tăng lưu lượng tracing liên quan nếu không đánh giá cấu hình còn lại. Khi chuyển từ 20% lên 100%, xem lại cả traceSampleRate và khối lượng span, không chỉ tính Replay.

### 11.2. Giữ trace không tạo trace chưa được thu

Cross-product retention có thể hỗ trợ giữ/index các trace sẵn có theo session được giữ, nhưng không tạo lại một backend trace chưa có do instrumentation hoặc sampling.

Ví dụ một session có error stack frontend nhưng request không thuộc URL được tracing hoặc backend chưa instrument. Tăng retention trace lên 100% không tự nối request đó với mã backend.

Nếu mục tiêu là điều tra xuyên frontend–backend, đặt tiêu chí đo độ phủ correlation riêng thay vì chỉ đếm số Replay.

### 11.3. Không nhân mọi tỷ lệ thành một độ phủ duy nhất

`r × q` phù hợp cho mô hình Replay trong tập RUM thông thường. Đừng tiếp tục nhân thêm mọi tỷ lệ tracing/indexing và gọi kết quả đó là tỷ lệ khách hàng được quan sát đầy đủ nếu các quyết định có mẫu số và đơn vị khác nhau.

Trace có thể gắn với request; session có nhiều request; chính sách backend còn giữ thêm dữ liệu theo quy tắc riêng. Hãy mô tả từng đường và kiểm chứng bằng dữ liệu thay vì suy từ một phép nhân tổng quát.

## 12. Retention có chủ đích làm thiên lệch tập session chi tiết

Giả sử 10.000 session đã ingest:

```text
100 session lỗi
9.900 session bình thường
```

Chính sách giữ toàn bộ lỗi và 1% session bình thường:

```text
Session lỗi giữ:           100
Session bình thường giữ:   khoảng 99
Tổng giữ:                 khoảng 199
```

Tỷ lệ lỗi trên tập giữ là khoảng 50,25%, trong khi tỷ lệ trên tập ingest là 1%.

Đây là kết quả hợp lý của một tập được chọn để điều tra. Nó trở thành sai khi báo cáo thành “một nửa người dùng gặp lỗi”.

### 12.1. Chọn nguồn số liệu theo câu hỏi

| Câu hỏi | Nguồn nên kiểm tra |
| --- | --- |
| Có bao nhiêu ví dụ lỗi để điều tra? | Session/event chi tiết được giữ |
| Xu hướng hiệu năng của dữ liệu đã ingest? | Metrics trước retention phù hợp |
| Replay còn có thể xem là bao nhiêu? | Session có Replay và khả năng truy cập thực |
| SDK đang gửi bao nhiêu? | Dữ liệu ingestion và cấu hình nguồn |
| Nhóm lỗi hiếm có đủ mẫu không? | Lượng mẫu theo nhóm và chính sách thu/giữ |
| Vì sao không tìm được session? | Sampling, consent, đường gửi, retention, quota và scope |

Datadog phân biệt metrics từ dữ liệu ingest với dữ liệu chi tiết sau retention; các chỉ số cũng có thể được tính ở thời điểm khác nhau trong vòng đời session/view. Tránh so tỷ lệ giữa bộ đếm bắt đầu và kết thúc phiên trong cửa sổ quá ngắn. [RUM performance metrics](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/metrics/).

### 12.2. Không suy ngược mọi chỉ số bằng phép chia sampling rate

Nếu rate là 10%, nhân số lỗi quan sát được với 10 chỉ cho một ước lượng trong giả thiết phù hợp. Nó không phục hồi session đã mất, không loại được sai lệch do consent/SDK và không khôi phục chính xác percentile.

Không nhân p95 latency với 10. Percentile là vị trí trong phân phối, không phải một count cần quy mô lại.

Khi cần báo cáo tác động, luôn nói rõ đang mô tả dữ liệu được quan sát, dữ liệu ingest hay một ước lượng trên toàn hệ thống.

## 13. Thay đổi cấu hình cần hiểu thời điểm có hiệu lực

### 13.1. Code đã deploy và SDK đang chạy có thể khác nhau

Một release mới chỉ thay cấu hình cho những client thực sự tải và khởi tạo nó. Người dùng giữ tab cũ hoặc bundle trong cache có thể vẫn chạy chính sách trước.

Không gọi `init()` lại liên tục trong cùng ứng dụng để ép đổi tỷ lệ. Quản lý cấu hình tại điểm khởi tạo theo cơ chế hỗ trợ và ghi nhận version/policy đang hoạt động.

Một quy trình thay đổi nên theo dõi:

```text
Đã sửa cấu hình
→ đã deploy
→ client mới tải được
→ SDK khởi tạo với cấu hình mong muốn
→ session mới phản ánh chính sách
→ usage thay đổi trong phạm vi kỳ vọng
```

### 13.2. Remote configuration có phạm vi hỗ trợ riêng

RUM Remote Configuration hiện hỗ trợ các cài đặt cụ thể như Replay sample rate và trace sample rate, với điều kiện SDK/tổ chức tương ứng. Tài liệu ghi Browser SDK 7.13.0+ cho khả năng này; không giả định mọi tham số init đều có thể chỉnh từ UI. [RUM Remote Configuration](https://docs.datadoghq.com/real_user_monitoring/remote_configuration/).

SDK dùng cấu hình remote đã cache lúc khởi tạo, tải cập nhật nền cho lần khởi tạo tiếp theo và dùng cấu hình local/cache khi không lấy được remote. Cấu hình remote đã publish có thể ghi đè field được bật override.

Do đó, “đã đổi trong UI” chưa chứng minh mọi tab đang mở lập tức có tỷ lệ mới. Kiểm tra phiên bản SDK, remote configuration ID, trạng thái publish, mạng/CSP và những field thực sự được quản lý.

### 13.3. Có kế hoạch tăng tạm thời và khôi phục

Khi điều tra incident, có thể cần tăng lượng dữ liệu cho release/nhánh cụ thể theo cơ chế đã được phép và hỗ trợ. Ghi:

- Phạm vi application/env/version.
- Mục tiêu tăng dữ liệu.
- Tỷ lệ trước và sau.
- Thời điểm kết thúc hoặc điều kiện khôi phục.
- Tác động Replay, trace và retention.
- Người theo dõi usage.

Không để cấu hình tạm thời trở thành mặc định lâu dài chỉ vì incident đã hết. Cũng không hứa tăng sampling sẽ lấy lại dữ liệu của incident đã qua.

## 14. Một chiến lược mẫu cho ứng dụng web

Đây là ví dụ lập kế hoạch, không phải cấu hình tiêu chuẩn:

| Môi trường/tình huống | RUM tại SDK | Replay | Retention và điều kiện bổ sung |
| --- | --- | --- | --- |
| Lab ít lưu lượng | 100% | 100% trong bài thử có kiểm soát | Giữ đủ để xác minh, dừng sau thử |
| Production nền | Theo mục tiêu độ phủ ingest | Một tỷ lệ đã dự trù | Giữ lỗi/nhóm quan trọng và mẫu nền |
| Canary release | Đủ rộng để có mẫu nhóm mới | Tăng có phạm vi nếu cần | Ưu tiên giữ theo version |
| Luồng quan trọng ít traffic | Tránh rate quá thấp | Ghi theo mục tiêu tái hiện | Xác minh đủ ví dụ thực |
| Sự cố đang điều tra | Tăng có kế hoạch | Xem lại cùng RUM và trace | Theo dõi usage và hạn khôi phục |

### 14.1. Bắt đầu bằng câu hỏi điều tra

Ví dụ:

```text
Cần xem vì sao người dùng mobile mắc ở checkout
```

Từ đó xác định dữ liệu tối thiểu: session/view, lỗi và resource liên quan, một số Replay đủ bối cảnh, version và dữ liệu trace nếu vấn đề đi tới backend.

Nếu chỉ cần xu hướng LCP trên phạm vi rộng, tăng RUM ingest và giữ ít session chi tiết có thể phù hợp hơn việc ghi Replay cho mọi phiên. Nếu cần tái hiện một lỗi tương tác hiếm, chỉ có metrics tổng hợp sẽ chưa đủ.

### 14.2. Xem lại sau khi có dữ liệu

Các dấu hiệu cần điều chỉnh:

- Có nhiều lỗi nhưng thiếu session có bối cảnh.
- Nhóm người dùng quan trọng gần như không có mẫu.
- Có nhiều Replay nhưng ít người sử dụng để điều tra.
- Quota thường đạt quá sớm.
- Một policy tăng lượng trace ngoài kế hoạch.
- Usage đổi mạnh mà không tương ứng traffic.
- Tập session giữ lại không có mẫu nền để đối chiếu.

Điều chỉnh một lớp tại một thời điểm nếu có thể để hiểu nguyên nhân thay đổi.

## 15. Bài thực hành: kiểm chứng ba lớp sampling

### 15.1. Chuẩn bị

Dùng ứng dụng lab với Browser SDK đã quản lý phiên bản, application đúng site và dữ liệu thử. Ghi chính sách ban đầu, privacy/consent và retention hiện có.

Để tránh lẫn kết quả, mỗi lượt thử có policy ID/version riêng và khoảng thời gian được ghi lại. Đảm bảo không có remote override hoặc force recording ngoài kế hoạch làm thay đổi ví dụ.

### 15.2. Lượt A: xác minh đường thu đầy đủ trong lab

Đặt RUM 100%, Replay 100% cho một phạm vi lab nhỏ đã cho phép ghi dữ liệu thử. Tạo vài session độc lập, thực hiện một hành trình và xem session/Replay.

Mục tiêu là kiểm tra đường SDK, gửi dữ liệu và xem lại có hoạt động không. Nếu 100/100 vẫn không có dữ liệu, chưa nên kết luận các tỷ lệ nhỏ hơn sai; cần sửa đường thu hoặc scope trước.

Sau đó dùng Replay 0 để xác nhận session RUM vẫn có thể tồn tại mà không có bản ghi trực quan.

### 15.3. Lượt B: thử tỷ lệ lồng nhau

Đặt:

```text
RUM = 50%
Replay = 20%
```

Dự báo Replay khoảng 10% tập ban đầu trong mô hình đã nêu. Tạo nhiều session độc lập đủ cho mục đích học tập và ghi số liệu.

Không kỳ vọng một mẫu mười session phải có đúng năm RUM và một Replay. Nhận xét kết quả theo lượng mẫu và giá trị kỳ vọng.

Tránh tạo hàng loạt session hoặc tải nhân tạo trên production để “chứng minh phần trăm”. Lab có thể chỉ cần đủ để hiểu cơ chế, còn đánh giá dài hạn dùng lượng dữ liệu tự nhiên và usage phù hợp.

### 15.4. Lượt C: bắt đầu Replay khi vào checkout

Bật chế độ manual, giữ tỷ lệ nền rõ ràng. Tạo hai nhóm session lab:

- Nhóm chỉ xem danh mục.
- Nhóm đi vào checkout và gọi start.

Đối chiếu có RUM nhưng không có Replay ở nhóm chưa đi tới điểm ghi. Với Replay bắt đầu giữa hành trình, ghi rõ đoạn trước đó không được bảo đảm có hình ảnh.

Không gọi force trong lượt này để tránh thay đổi cơ chế chọn Replay đang học.

### 15.5. Lượt D: retention có chủ đích nếu ứng dụng hỗ trợ

Nếu lab dùng RUM without Limits:

1. Xác nhận dữ liệu đã ingest.
2. Tạo một nhóm session thử có lỗi kiểm soát và một nhóm bình thường.
3. Thiết kế filter cụ thể trước và fallback sau.
4. Quan sát session được giữ và metrics trước retention.
5. Giải thích vì sao tỷ lệ lỗi trong tập giữ có thể cao hơn tập ingest.
6. Kiểm tra policy Replay được giữ theo mục tiêu.
7. Xem quota và ngoại lệ permanent filters.

Nếu ứng dụng lab chưa hỗ trợ mô hình này, dừng phần thử tại ranh giới đó và ghi rõ phạm vi. Không gắn một tính năng không có vào kết luận.

### 15.6. Kết thúc và ghi kết quả

| Lượt | Policy | RUM quan sát | Replay xem được | Retention/quota | Giải thích |
| --- | --- | --- | --- | --- | --- |
| A | 100/100 | Ghi số | Ghi số | Ghi trạng thái | Xác minh đường thu |
| B | 50/20 | Ghi số | Ghi số | Ghi trạng thái | So với kỳ vọng 10% Replay |
| C | Manual | Ghi số | Ghi số | Ghi trạng thái | Liên quan điểm bắt đầu ghi |
| D | Retention theo nhóm | Ghi số | Ghi số | Ghi filter | Phân biệt ingest và giữ |

Khôi phục policy lab, dừng tải thử và lịch thay đổi tạm thời. Kết quả học tập cần cho biết dữ liệu bị loại ở lớp nào, không chỉ ghi “ít session hơn”.

## 16. Chẩn đoán khi số lượng không giống dự kiến

| Hiện tượng | Điều cần kiểm tra |
| --- | --- |
| RUM có nhưng Replay không có | Replay rate, SDK, manual start, điều kiện ghi, retention và quyền xem |
| Đặt 20% nhưng mẫu nhỏ khác 20% | Ngẫu nhiên, số session thực và tính độc lập của mẫu |
| Reload nhiều lần không đổi kết quả | Có thể vẫn là cùng session |
| Replay tăng mạnh sau tăng RUM | Tích RUM rate × Replay rate thay đổi |
| Có rất nhiều Replay ngoài dự báo | Force, manual policy, traffic hoặc remote override |
| Retained sessions ít hơn dữ liệu ingest | Retention filters, quota hoặc session chưa hoàn tất |
| Tỷ lệ lỗi trong Explorer cao bất thường | Tập giữ ưu tiên lỗi, scope hoặc mẫu số |
| Metrics và session count khác trong cửa sổ ngắn | Nguồn dữ liệu và thời điểm tính lifecycle |
| Đổi UI nhưng client vẫn dùng rate cũ | SDK hỗ trợ, cache, publish, init, mạng/CSP |
| 100% vẫn thiếu một nhóm người dùng | Consent, SDK không tải, blocker, platform hoặc ingest |
| Có RUM/Replay nhưng không có trace | Instrumentation và tracing sampling/correlation riêng |
| Quota không chặn mọi session mới | Kiểm tra permanent filters và hành vi quota đã chọn |

Datadog có hướng dẫn kiểm tra thiếu dữ liệu từ Browser SDK, gồm cấu hình, network và yếu tố chặn phía client. Đối chiếu các yếu tố đó trước khi quy mọi chênh lệch cho sampling. [Troubleshooting Browser SDK](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/troubleshooting/).

## 17. Dashboard và cảnh báo cho chính sách lấy mẫu

Một bộ theo dõi chính sách nên có:

- Lượng session ingest theo application/env/version.
- Lượng session chi tiết được giữ.
- Session có Replay khả dụng.
- Lượng bị quota chặn.
- Tỷ lệ tương quan trace theo nhu cầu.
- Policy/release áp dụng và mốc thay đổi.
- Số ví dụ điều tra đủ bối cảnh cho các nhóm quan trọng.

Với RUM without Limits, metric-based monitors có thể dựa trên dữ liệu trước retention, còn event-based phân tích có phạm vi dữ liệu chi tiết tương ứng. Chọn nguồn theo điều cần cảnh báo. [Alerting with RUM](https://docs.datadoghq.com/real_user_monitoring/guide/alerting-with-rum/).

Một cảnh báo “số session lỗi giữ lại tăng” có thể phản ánh việc sửa filter chứ không phải ứng dụng lỗi hơn. Vì vậy, đặt mốc thay đổi policy cạnh mốc deploy ứng dụng.

Không dùng session giảm về 0 làm dấu hiệu hồi phục nếu đường thu vừa bị tắt. Theo dõi sức khỏe dữ liệu cùng sức khỏe sản phẩm.

## 18. Tự kiểm tra cách hiểu

1. **RUM 40%, Replay 25% tương ứng bao nhiêu Replay trên tập ban đầu?**  
   Khoảng 10% theo mô hình thông thường, trước các điều kiện thu/giữ khác.

2. **Replay 100% có làm tăng RUM từ 10% lên 100% không?**  
   Không theo đường sampling nền. Nó chọn Replay trong tập RUM được thu.

3. **Giữ 100% session lỗi ở server có cứu phiên SDK đã bỏ không?**  
   Không. Dữ liệu chưa gửi không được khôi phục bằng retention.

4. **Tăng RUM từ 20% lên 100% và muốn giữ Replay khoảng cũ thì làm gì?**  
   Tính lại Replay rate theo tích tỷ lệ, rồi kiểm tra traffic và các điều kiện khác.

5. **Tại sao mười lượt reload chưa đủ xác minh sampling 10%?**  
   Có thể vẫn cùng session, và mẫu nhỏ không bảo đảm đúng tỷ lệ kỳ vọng.

6. **Giữ nhiều phiên lỗi có làm tỷ lệ lỗi trong tập giữ bị thiên lệch không?**  
   Có. Cần dùng đúng tập dữ liệu và mẫu số khi báo cáo tác động.

7. **Quota retention có giới hạn mọi dữ liệu và mọi chi phí không?**  
   Không. Nó có phạm vi và ngoại lệ; các đường ingest, Replay và APM cần xem riêng.

8. **Có thể gọi start sau lỗi rồi xem lại toàn bộ trước lỗi không?**  
   Không nếu phần trước chưa được ghi.

9. **Sửa Replay rate trong UI có chắc mọi tab lập tức dùng rate mới không?**  
   Không. Cần hiểu SDK, override, cache và thời điểm khởi tạo.

10. **Một policy tốt được đánh giá bằng gì?**  
    Bằng lượng dữ liệu đủ phục vụ điều tra cho nhóm quan trọng, phạm vi hiểu rõ và usage phù hợp, không chỉ một phần trăm đẹp.

Sampling RUM và Session Replay là thiết kế nhiều lớp: chọn session ở nguồn, chọn thời điểm và phạm vi Replay, rồi chọn dữ liệu giữ lại khi mô hình hỗ trợ. Ghi rõ mẫu số của từng tỷ lệ, kiểm chứng bằng dữ liệu và theo dõi tác động khi thay đổi sẽ giúp cân bằng khả năng điều tra với lượng dữ liệu vận hành.
