# Dùng Session Replay để tái hiện vấn đề

Một báo cáo “bấm nút nhưng không có gì xảy ra” thường thiếu điều kiện tái hiện: người dùng ở trang nào, đã làm gì trước đó, phiên bản nào đang chạy và request nào xuất hiện cùng lúc. Session Replay bổ sung bối cảnh trực quan để chuyển báo cáo mơ hồ thành một chuỗi thao tác có thể kiểm chứng.

Mục tiêu của bài không phải chỉ xem lại một bản ghi. Trong chương RUM và Session Replay của module Datadog, người học sẽ tìm đúng session, xác định đoạn bất thường, đối chiếu RUM events, lỗi và APM traces, rồi xây dựng cách tái hiện trong lab. Các tình huống, thời gian, dịch vụ và domain trong bài đều là ví dụ học tập.

## 1. Phân biệt xem lại và tái hiện

### 1.1. Replay cho biết điều đã được ghi nhận

Browser Session Replay lấy snapshot và thay đổi DOM/CSS cùng các sự kiện được ghi, sau đó dựng lại trang theo dòng thời gian. Nó không phải video toàn bộ màn hình máy tính. [Datadog Session Replay](https://docs.datadoghq.com/session_replay/).

Vì vậy, cần tách ba hoạt động:

| Hoạt động | Mục tiêu | Kết quả |
| --- | --- | --- |
| Xem lại | Quan sát dữ liệu của một session đã ghi | Chuỗi hiện tượng và mốc thời gian |
| Tái hiện | Thực hiện lại điều kiện trên một ứng dụng chạy thực | Kiểm chứng vấn đề có xảy ra với điều kiện đó |
| Xác định nguyên nhân | Liên kết hiện tượng với cơ chế gây lỗi | Bằng chứng từ mã, request, trạng thái hoặc hệ thống liên quan |

Một replay có thể giúp tìm nguyên nhân mà chưa cần người điều tra thao tác lại toàn bộ. Tuy nhiên, khi cần kiểm chứng sửa lỗi hoặc thêm test hồi quy, thường vẫn phải tạo điều kiện tái hiện có kiểm soát.

Xem một nút bị bấm trong player không đồng nghĩa chạy lại giao dịch ở backend để xác nhận kết quả. Player phục dựng dữ liệu đã ghi; kết quả nghiệp vụ phải được đối chiếu bằng các nguồn phù hợp.

### 1.2. Một quy trình từ bằng chứng đến kiểm chứng

```mermaid
flowchart LR
    A[Báo cáo hoặc cảnh báo] --> B[Tìm session phù hợp]
    B --> C[Xác định đoạn bất thường]
    C --> D[Đối chiếu events, lỗi, resource, trace]
    D --> E[Giả thuyết và điều kiện]
    E --> F[Tái hiện trong lab]
    F --> G[Sửa và test hồi quy]
    G --> H[Xác nhận trên dữ liệu sau triển khai]
```

Ở mỗi bước, ghi rõ điều đã quan sát và điều đang suy luận. Điều này tránh biến một hình ảnh bất thường trong replay thành kết luận chắc chắn về code hoặc hạ tầng.

## 2. Chuẩn bị dữ liệu có thể dùng khi cần

### 2.1. Replay phải được thu trước khi xem

Điều kiện thực tế gồm:

- SDK đúng nền tảng được cài và khởi tạo.
- Ứng dụng được phép thu theo cấu hình preference/consent.
- Session nằm trong phạm vi RUM và Replay được chọn.
- Recorder đã hoạt động ở đoạn cần điều tra.
- Dữ liệu được gửi và còn khả dụng.
- Người điều tra có quyền xem phạm vi liên quan.

Browser Replay sample rate được áp dụng trong tập session RUM đã chọn. Nếu chỉ thu một phần session, không có cam kết mọi phản ánh của khách hàng đều có replay tương ứng. [Session Replay setup](https://docs.datadoghq.com/session_replay/setup_and_configuration/).

Không thể bật recording sau incident rồi xem lại phần chưa được ghi. Nếu chỉ bắt đầu ghi khi người dùng vào checkout, đoạn trước đó có thể chỉ có RUM events hoặc không có dữ liệu phù hợp.

### 2.2. Mẫu cấu hình cho lab

Giả sử ứng dụng lab đã có Browser SDK được quản lý phiên bản:

```javascript
import { datadogRum } from '@datadog/browser-rum';

datadogRum.init({
  applicationId: '<APPLICATION_ID>',
  clientToken: '<CLIENT_TOKEN>',
  site: '<DATADOG_SITE>',

  service: 'storefront-web',
  env: 'lab',
  version: 'lab-replay-01',

  sessionSampleRate: 100,
  sessionReplaySampleRate: 100,
  trackResources: true,
  trackLongTasks: true,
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

Đây là ví dụ phục vụ một bài thử nhỏ, không phải tỷ lệ cần dùng cho mọi production. Thay application/site/client token và nối preference với luồng thực tế của ứng dụng. SDK có thể bỏ lỡ các sự kiện xảy ra trước khi nó khởi tạo. [Browser client-side setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/setup/client/).

Từ Browser SDK v5, session được chọn Replay ghi tự động trừ khi dùng cấu hình manual; với phiên bản cũ cần kiểm tra hành vi riêng. Không thêm nhiều lần `init()` hoặc start recording chỉ để “chắc chắn có dữ liệu”.

### 2.3. Retention và Replay là hai lớp cần đối chiếu

Nếu dùng RUM without Limits, session chi tiết và Replay cần được giữ theo cơ chế tương ứng. Một session đã ingest chưa chắc xuất hiện lâu dài trong Explorer; ghi Replay không tự thay thế chính sách giữ dữ liệu. [Retention filters và Replay](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/retention_filters/#how-retention-filters-work-with-replays).

Khi không tìm được bản ghi, kiểm tra đường thu, tỷ lệ lấy mẫu và retention trước khi kết luận người dùng không thực hiện thao tác.

## 3. Bắt đầu tìm session bằng bối cảnh tối thiểu

### 3.1. Thu hẹp vấn đề trước khi xem hàng loạt bản ghi

Một thông tin đầu vào hữu ích:

```text
Ứng dụng: storefront-web
Môi trường: production
Khoảng thời gian: 09:10–09:20, múi giờ đã xác định
Phiên bản: web-2026.11.29-build1042 nếu biết
Trang/luồng: checkout
Triệu chứng: đổi phương thức giao hàng nhưng báo phí sai
Thiết bị/trình duyệt: nhóm được người dùng cung cấp
Mã hỗ trợ: định danh mờ đã được tổ chức cho phép dùng
```

Không cần yêu cầu người báo cung cấp mật khẩu, token hoặc toàn bộ nội dung đơn hàng để bắt đầu tìm một session. Thời gian, luồng và định danh hỗ trợ phù hợp thường hữu ích hơn một ảnh chụp không có bối cảnh.

Nếu chỉ biết giờ theo địa phương, ghi rõ múi giờ trước khi chuyển sang time range của Datadog. Sai một giờ có thể dẫn tới một session khác rất giống.

### 3.2. Tìm từ session có Replay

Trong RUM Explorer, chọn application và khoảng thời gian, rồi chọn loại Session. Ví dụ query:

```text
service:storefront-web env:production
@session.type:user
@session.has_replay:true
```

Tài liệu RUM Explorer hướng dẫn lọc theo attribute và phân biệt session người dùng với nguồn khác. Hãy kiểm tra các field thực tế của application thay vì sao chép query mà không kiểm tra kết quả. [Search RUM Events](https://docs.datadoghq.com/real_user_monitoring/explorer/search/).

Nếu tìm từ một view, chọn View, lọc view liên quan rồi mở session tương ứng. Đừng giả định mọi thuộc tính của một view đều có thể tìm nguyên trạng trên một event session.

Ví dụ với view đã được đặt tên `Checkout`:

```text
service:storefront-web env:production
@view.name:Checkout
```

Giữ cùng time range khi chuyển sang session/replay. Nếu lọc theo version, xác nhận version của ứng dụng thật, không nhầm version SDK hoặc test.

### 3.3. Có thể bắt đầu từ lỗi hoặc hành động bất thường

Một số điểm vào:

| Điểm bắt đầu | Đường điều tra |
| --- | --- |
| Error Tracking issue | Mở occurrence/session liên quan, xem replay khả dụng |
| RUM error event | Xem view và action gần lỗi |
| View có thời gian bất thường | Xem resource và hành vi trước/sau |
| Tín hiệu click bất thường | Mở action/session để xem bối cảnh |
| Báo cáo support | Tìm theo thời gian, luồng và định danh được phép |

Datadog có rage click, dead click và error click làm các tín hiệu tìm điểm ma sát. Chúng giúp ưu tiên session, nhưng không phải bằng chứng chắc chắn về cảm xúc hoặc nguyên nhân kỹ thuật của từng người. [Frustration Signals](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/frustration_signals/).

Nhiều click có thể do nút không phản hồi, phần tử chỉ có vẻ bấm được, mạng chậm hoặc chính hành vi hợp lệ. Cần xem đoạn trước và sau thay vì kết luận chỉ từ nhãn tín hiệu.

## 4. Xem replay theo câu hỏi điều tra

### 4.1. Xác định phạm vi bản ghi

Trước khi phát, kiểm tra:

- Đúng session, application, env và version.
- Đúng trình duyệt, hệ điều hành và kiểu thiết bị được ghi.
- Những view nào có trong session.
- Bản ghi bắt đầu trước hay sau triệu chứng.
- Session còn đang hoạt động hay đã hoàn tất.
- Có khoảng trống, masking hoặc thành phần không hiển thị không.

Đây là bước xác định độ đầy đủ của bằng chứng. Một replay bắt đầu khi spinner đã quay không cho biết chắc chắn thao tác nào trước đó tạo spinner.

### 4.2. Xem một lần để hiểu hành trình, rồi tập trung đoạn ngắn

Một cách làm:

1. Xem nhanh toàn bộ phần có liên quan để hiểu đường đi.
2. Xác định mốc đầu tiên trạng thái khác kỳ vọng.
3. Quay lại vài giây hoặc vài thao tác trước mốc đó.
4. Tạm dừng ở những thay đổi quan trọng.
5. Ghi thứ tự hành động và trạng thái UI.
6. Đối chiếu cùng đoạn với telemetry kỹ thuật.

Không chỉ tua thẳng tới error marker. Điều kiện gây lỗi có thể là đổi lựa chọn, mở tab, quay lại trang hoặc một hành động diễn ra trước error khá lâu.

### 4.3. Ghi quan sát dưới dạng có thể kiểm chứng

Ví dụ tốt:

```text
Ở mốc tương đối 00:18:
Người dùng chọn Express.

Ở 00:19:
UI hiển thị báo phí mới.

Ở 00:20:
Phần báo phí thay đổi lần nữa, nhưng lựa chọn vẫn là Express.
```

Ví dụ chưa đủ:

```text
Người dùng thao tác sai và hệ thống bị lag.
```

Phát biểu thứ hai trộn phán đoán với hiện tượng. Chưa có bằng chứng rằng người dùng sai hoặc lag nằm ở đâu.

### 4.4. Tách điều nhìn thấy, suy luận và phần chưa biết

| Nhóm | Ví dụ |
| --- | --- |
| Quan sát | Hai lựa chọn được bấm liên tiếp; báo phí đổi sau đó |
| Giả thuyết | Response của lựa chọn cũ về muộn và ghi đè |
| Chưa biết | Dữ liệu response thực, logic gán state, có cache hay không |
| Kiểm chứng cần làm | Xem waterfall, context và tái hiện với độ trễ khác nhau |

Bảng nhỏ này giúp người khác hiểu mức chắc chắn của báo cáo mà không cần xem lại toàn bộ điều tra.

## 5. Mở Dev Tools để nối hình ảnh và dữ liệu

Dev Tools trong Session Replay có các phần Performance, Console, Errors và Attributes. Nó có sẵn cho RUM sessions đã được giữ; dữ liệu hiển thị phụ thuộc những gì được thu và liên kết với session. [Session Replay Dev Tools](https://docs.datadoghq.com/session_replay/dev_tools/).

### 5.1. Performance: kiểm tra sự kiện theo cùng dòng thời gian

Waterfall có thể giúp đối chiếu actions, resources, errors và long tasks. Dùng đoạn thời gian chứa triệu chứng để tìm hoạt động liên quan.

Các câu hỏi:

- Click có tạo request không?
- Request bắt đầu và kết thúc trước/sau thay đổi UI?
- Có nhiều request cho cùng một thao tác hoặc nhiều lựa chọn?
- Main thread có công việc dài gần thời điểm đó?
- Có lỗi được thu trong cùng view?

Một click không có request chưa chứng minh handler không chạy; ứng dụng có thể xử lý local hoặc dùng cache. Cần biết hành vi kỳ vọng.

Một request chậm gần lỗi chưa chứng minh nó là nguyên nhân. Cần liên hệ đúng URL/operation và trạng thái mà nó có thể ảnh hưởng.

### 5.2. Errors: kiểm tra lỗi thực sự trong session

Nếu có exception:

1. Xem message, type, source và stack.
2. Đối chiếu thời điểm lỗi với thao tác.
3. Kiểm tra version của occurrence.
4. Mở issue nếu cần so với các session khác.
5. Đối chiếu source map khi stack minified.

Source maps đúng artifact giúp giải mã vị trí stack về mã nguồn. Chúng không tự chứa giá trị mọi biến hoặc dữ liệu session chưa được thu. [Upload JavaScript Source Maps](https://docs.datadoghq.com/real_user_monitoring/guide/upload-javascript-source-maps/).

Không có exception không có nghĩa UI đúng. Lỗi tính trạng thái, cập nhật sai dữ liệu hoặc race condition có thể diễn ra với mọi HTTP request trả thành công.

### 5.3. Console: chỉ dùng dữ liệu đã được thu

Phần Console có thể giúp xem logs và lỗi gắn với view. Không mặc định đây là toàn bộ console mà lập trình viên sẽ thấy khi mở DevTools trực tiếp trên máy người dùng.

Browser Logs SDK có đường cấu hình thu riêng và có thể hoạt động độc lập với RUM. Nếu muốn bối cảnh log cụ thể xuất hiện, cần instrument và kiểm tra theo cấu hình hỗ trợ. [Browser Log Collection](https://docs.datadoghq.com/logs/log_collection/javascript/).

Một log hữu ích cho ví dụ có thể là:

```text
Operation: shipping_quote_displayed
Selected method: express
Response method: standard
Release: lab-replay-01
```

Đây là dữ liệu nghiệp vụ đã chuẩn hóa, không cần toàn bộ địa chỉ hoặc thông tin đơn hàng.

### 5.4. Attributes: xác nhận điều kiện môi trường

Kiểm tra các thuộc tính sẵn có như application, service, env, version, browser, device và bối cảnh được ứng dụng gắn.

Một thuộc tính không tồn tại không nên được thay bằng suy đoán. Nếu chưa biết feature flag hoặc trạng thái tài khoản, ghi nó vào phần chưa biết và tìm nguồn phù hợp.

## 6. Tình huống mẫu: response cũ ghi đè lựa chọn mới

### 6.1. Báo cáo ban đầu

Người dùng báo:

```text
Tôi đổi sang giao nhanh nhưng phần phí/thời gian giao có vẻ quay về loại cũ.
```

Ứng dụng lab có hai phương thức: `standard` và `express`. Dữ liệu báo phí là dữ liệu thử. Mục tiêu là tìm điều kiện tái hiện mà không cần dùng đơn hàng thật.

### 6.2. Quan sát từ replay

Bảng thời gian giả định:

| Mốc tương đối | Quan sát |
| --- | --- |
| 00:10,000 | Người dùng chọn Standard |
| 00:10,200 | Người dùng chuyển sang Express |
| 00:10,500 | Báo phí Express được hiển thị |
| 00:12,000 | Báo phí đổi lần nữa dù lựa chọn vẫn Express |
| 00:13,000 | Người dùng bấm lại hoặc rời luồng |

Ở bước này, kết luận có cơ sở là trạng thái hiển thị thay đổi sau lựa chọn cuối. Chưa thể khẳng định dữ liệu backend sai hay frontend ghi đè.

Nếu nội dung báo phí bị mask, bạn có thể chỉ thấy cấu trúc UI đổi mà không đọc được giá trị. Khi đó phải dùng dữ liệu thử và context không nhạy cảm để kiểm chứng, thay vì nới privacy trên toàn bộ production.

### 6.3. Đối chiếu resource timeline

Giả sử waterfall cho thấy:

| Request | Bắt đầu | Kết thúc | Status |
| --- | ---: | ---: | ---: |
| Báo phí Standard | 00:10,000 | 00:12,000 | 200 |
| Báo phí Express | 00:10,200 | 00:10,500 | 200 |

Thứ tự hoàn tất ngược với thứ tự lựa chọn. Nó phù hợp với giả thuyết response cũ về muộn, nhưng cần xác minh code sử dụng response nào và có cơ chế loại bỏ kết quả cũ không.

Đừng tự gán nội dung body nếu công cụ chỉ có URL, timing và status. Chỉ dùng các field thực sự được thu. Trong lab, có thể chuẩn bị endpoint hoặc context cho biết phương thức bằng một giá trị hữu hạn không nhạy cảm.

### 6.4. Giả thuyết có thể kiểm tra

```text
Nếu người dùng đổi phương thức trước khi request đầu hoàn tất,
và request đầu trả về sau request mới,
thì kết quả cũ có thể cập nhật UI khi không còn là lựa chọn hiện tại.
```

Giả thuyết này có:

- Một thứ tự thao tác.
- Một điều kiện timing.
- Một cơ chế nghi ngờ.
- Một kết quả có thể quan sát.

Nó tốt hơn “checkout thỉnh thoảng sai” vì có thể dựng fixture và test.

### 6.5. Đối chiếu control case

Thử hai kiểu trong lab:

| Lượt | Thao tác | Kỳ vọng theo giả thuyết |
| --- | --- | --- |
| Control | Chọn Standard, đợi xong rồi chọn Express | Không tạo race do hai request chồng nhau |
| Reproduction | Chọn Standard chậm, chuyển Express trước khi Standard xong | Có thể lộ response cũ ghi đè |

Nếu lỗi chỉ xuất hiện ở lượt thứ hai, bằng chứng mạnh hơn. Nếu cả hai đều sai, cần xem thêm logic tính phí, cache hoặc dữ liệu thay vì giữ nguyên giả thuyết bằng mọi giá.

## 7. Chuyển bằng chứng thành các bước tái hiện

### 7.1. Ghi điều kiện đầu vào tối thiểu

Một bản mô tả tái hiện cần có:

| Thuộc tính | Ví dụ lab |
| --- | --- |
| Build | `lab-replay-01` |
| Luồng | Checkout, phần phương thức giao hàng |
| Tài khoản | Tài khoản thử có trạng thái được chuẩn bị |
| Dữ liệu | Giỏ mẫu hợp lệ |
| Viewport | Kích thước đã chọn để so sánh |
| Timing | Standard trả sau 2 giây; Express trả sau 0,3 giây |
| Thao tác | Đổi từ Standard sang Express trong lúc request đầu chờ |
| Kỳ vọng | UI phản ánh lựa chọn mới nhất |
| Thực tế | Một phần UI quay về kết quả Standard |
| Bằng chứng | Replay, action/resource và context liên quan |

Không nhất thiết sao chép mọi chi tiết của session gốc. Mục tiêu là tìm tập điều kiện đủ để vấn đề xảy ra, rồi loại dần các yếu tố không liên quan.

### 7.2. Mô tả thao tác bằng hành vi, không chỉ tọa độ

Nên viết:

```text
Mở phần giao hàng.
Chọn Standard.
Trong khi kết quả đang tải, chọn Express.
Đợi cả hai request hoàn tất.
Kiểm tra phương thức đang chọn và báo phí hiển thị.
```

Không chỉ ghi “bấm tại x=430, y=620”. Tọa độ phụ thuộc viewport và bố cục; hành vi và trạng thái cần kiểm tra dễ lặp lại hơn.

Với lỗi responsive, giữ cả kích thước viewport như một điều kiện bổ sung. Với lỗi chỉ xảy ra ở browser cụ thể, xác minh trên môi trường đó thay vì chỉ thay user-agent.

### 7.3. Tách dữ liệu thật khỏi dữ liệu tái hiện

Một input bị mask trong replay không thể được khôi phục nguyên bản chỉ để đưa vào test. Hãy tạo dữ liệu thử cùng đặc điểm cần thiết: giỏ nhiều dòng, lựa chọn phương thức hoặc trạng thái hết hạn phù hợp.

Nếu không biết input nào là điều kiện quan trọng, đặt các giả thuyết có giới hạn và thử bằng dữ liệu lab. Không suy luận hoặc đoán nội dung nhạy cảm từ độ dài phần bị che.

## 8. Dùng instrumentation nhỏ để kiểm chứng giả thuyết

Replay có thể cho thấy UI đổi; bối cảnh ứng dụng bổ sung giúp biết state nào bị dùng. Chỉ thêm dữ liệu cần thiết và thử trước ở lab.

Ví dụ custom action cho dữ liệu thử:

```javascript
import { datadogRum } from '@datadog/browser-rum';

export function noteQuoteDisplayed(selectedMethod, quotedMethod) {
  datadogRum.addAction('shipping_quote_displayed', {
    selected_method: selectedMethod,
    quoted_method: quotedMethod,
  });
}
```

`selectedMethod` và `quotedMethod` trong lab chỉ có các giá trị chuẩn hóa như `standard`, `express`. Custom actions là khả năng Browser RUM hỗ trợ; tên action/context là quy ước của ví dụ. [Tracking User Actions](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/tracking_user_actions/).

Không tạo action cho mọi lần render chỉ vì có thể. Một luồng render dày có thể sinh nhiều dữ liệu mà ít giá trị. Đặt điểm ghi tại chuyển trạng thái có ý nghĩa.

### 8.1. Ví dụ cơ chế ngăn response cũ

Sau khi đã kiểm chứng nguyên nhân, một giải pháp minh họa là đánh số request và chỉ cho request hiện hành cập nhật UI:

```javascript
let latestQuoteRequest = 0;

export async function chooseShippingMethod(method) {
  const requestId = ++latestQuoteRequest;

  setSelectedMethod(method);
  setQuoteLoading(true);

  try {
    const response = await fetch(
      '/api/shipping/quote?method=' + encodeURIComponent(method)
    );

    if (!response.ok) {
      throw new Error('Shipping quote request failed');
    }

    const quote = await response.json();

    if (requestId !== latestQuoteRequest) {
      return;
    }

    renderQuote(quote);
    noteQuoteDisplayed(method, quote.method);
  } catch (error) {
    if (requestId === latestQuoteRequest) {
      showQuoteError();
    }
  } finally {
    if (requestId === latestQuoteRequest) {
      setQuoteLoading(false);
    }
  }
}
```

Đây là mã minh họa phần bảo vệ kết quả bất đồng bộ; các hàm UI và lifecycle do ứng dụng thực cung cấp. Cần xử lý thêm unmount, cache, cancellation và reporting theo framework khi áp dụng.

Trong ví dụ, việc nhận status 200 không đủ để kết luận dữ liệu được áp vào đúng trạng thái. Replay giúp phát hiện mâu thuẫn UI; fixture timing và kiểm tra code giúp xác nhận cơ chế.

Không triển khai đoạn code chỉ vì nó hợp với một replay. Phải kiểm tra giả thuyết và hành vi ứng dụng trước, rồi chọn cách sửa phù hợp.

### 8.2. Một regression test cần kiểm tra thứ tự completion

Test có ý nghĩa cho race này:

```text
1. Cho request Standard ở trạng thái chờ.
2. Người dùng đổi sang Express.
3. Cho Express hoàn tất trước.
4. Cho Standard hoàn tất sau.
5. Xác nhận UI vẫn là kết quả Express.
```

Một test chỉ chọn Express một lần và đợi thành công không kiểm tra điều kiện đã gây lỗi. Test hồi quy nên giữ được đặc điểm quan trọng tìm ra từ quá trình tái hiện.

## 9. Phân biệt UI chậm, mạng chậm và lỗi logic

| Dấu hiệu quan sát | Giả thuyết cần kiểm chứng | Dữ liệu tiếp theo |
| --- | --- | --- |
| Click rồi request chờ lâu | Mạng hoặc server chậm | Resource timing, trace, metrics backend |
| Click rồi có long task dài | Main thread bận | Long task và code frontend liên quan |
| Không request, không đổi UI | Handler, overlay, local state hoặc hành vi dự kiến | DOM/trạng thái, action và code |
| Response 200 nhưng UI sai | Nội dung hoặc logic áp dữ liệu | Context, dữ liệu thử và code |
| Có JS error ngay sau click | Exception chặn luồng | Error stack và source map |
| UI chỉ xấu trong replay | Giới hạn phục dựng/asset/privacy | Kiểm tra recorder/player và đối chiếu lab |

Một spinner kéo dài không chứng minh backend chậm. Có thể request đã xong nhưng UI quên hạ loading state. Ngược lại, một request chậm có thể tồn tại nhưng không nằm trên luồng mà người dùng đang chờ.

Sử dụng thời gian và quan hệ hoạt động để khoanh vùng, rồi kiểm chứng bằng nguồn kỹ thuật phù hợp. Tương quan thời gian là điểm bắt đầu, không tự là quan hệ nhân quả.

## 10. Đi từ request trong phiên tới APM và logs

Datadog hỗ trợ liên kết resource request từ RUM tới backend trace khi frontend/backend được cấu hình tracing phù hợp và trace tương ứng còn khả dụng. Browser cần chọn đúng các URL first-party để truyền context. [Connect RUM and Traces](https://docs.datadoghq.com/real_user_monitoring/correlate_with_other_telemetry/apm/).

### 10.1. Khi nào mở trace?

Với request nghi ngờ:

1. Kiểm tra URL/operation và thời điểm.
2. Xem trace liên quan nếu có.
3. Xác định thời gian nằm ở service, database, API ngoài hay phần khác.
4. Đối chiếu version và logs của các service liên quan.
5. Quay lại UI để kiểm tra thời gian đó có giải thích triệu chứng không.

Nếu backend xử lý 50 ms nhưng người dùng chờ 4 giây, cần xem phần mạng, queue phía client hoặc công việc UI còn lại. Không quy mọi thời gian frontend cho span backend.

### 10.2. Thiếu trace không phủ định request

Các lý do có thể gồm:

- Endpoint chưa được chọn tracing.
- Backend chưa instrument.
- Context không được truyền đúng.
- Trace bị sampling hoặc không còn trong phạm vi giữ/tìm.
- Scope hoặc time range khác.
- Quyền truy cập không phù hợp.

Khi chưa có trace, tiếp tục dùng resource event và logs/metrics khả dụng. Ghi rõ giới hạn thay vì khẳng định request không tới server.

### 10.3. Liên kết tag cần giữ đúng ý nghĩa

`service:storefront-web` là danh tính frontend; backend có thể là `checkout-api` hoặc `shipping-api`. Không đổi mọi service thành cùng một tên chỉ để tìm dễ hơn.

Giữ môi trường và release đúng từng lớp. Frontend build mới có thể gọi backend chưa đổi phiên bản; sự khác nhau đó là bối cảnh cần biết khi tái hiện.

## 11. Tránh kết luận từ lỗi hiển thị của chính replay

### 11.1. Asset ở thời điểm xem có thể khác lúc ghi

Replay phụ thuộc một số tài nguyên trang như font và ảnh. Asset bị xóa sau deploy, cần xác thực, chỉ truy cập được trong mạng riêng hoặc bị CORS chặn có thể làm phần xem lại thiếu nội dung. [Session Replay troubleshooting](https://docs.datadoghq.com/session_replay/troubleshooting/).

Nếu thấy ảnh trống trong player:

```text
Có thể ảnh không tải ở phiên gốc.
Cũng có thể ảnh chỉ không tải được ở thời điểm xem replay.
```

Đối chiếu resource events của phiên gốc và khả năng truy cập asset. Không báo “khách hàng thấy mất ảnh” chỉ từ player chưa được kiểm tra.

### 11.2. Masking có thể làm bố cục khác cách bạn mong đợi

Text hoặc input bị thay bằng ký tự mask là hành vi bảo vệ dữ liệu, không phải bằng chứng ứng dụng hiển thị ký tự đó cho người dùng.

Dữ liệu đã được mask ở SDK không thể mở lại nguyên bản về sau. Nếu cần tên nhãn tĩnh để hiểu thao tác, có thể thiết kế privacy hẹp cho phần không nhạy cảm trong lab, chẳng hạn:

```html
<button type="button">
  <span data-dd-privacy="allow">Express delivery</span>
</button>

<div data-dd-privacy="mask">
  <!-- Noi dung nguoi dung hoac gia tri can che -->
</div>
```

Chỉ cho phép phần nhãn tĩnh đã xác nhận phù hợp; không đặt `allow` cho toàn vùng checkout chứa dữ liệu khách hàng. [Session Replay privacy options](https://docs.datadoghq.com/session_replay/privacy_options/).

Mask Replay không tự xử lý mọi URL, log hoặc custom attribute. Dữ liệu bổ sung dùng tái hiện cũng phải được thiết kế theo cùng phạm vi nội dung.

### 11.3. Một số thành phần có giới hạn ghi/phục dựng

Tài liệu Browser Replay hiện mô tả giới hạn với các nội dung như video/audio/canvas và iframe; iframe cần cách instrument riêng và không được hiểu như một phần luôn tái dựng đầy đủ trong trang cha. [Giới hạn Browser Replay](https://docs.datadoghq.com/session_replay/troubleshooting/#some-html-elements-are-not-visible-at-replay).

Vì vậy, một vùng trống tại widget ngoài không tự chứng minh widget gốc đã hỏng. Kiểm tra khả năng hỗ trợ và nguồn dữ liệu khác.

Nguyên tắc thực dụng: trước khi kết luận một lỗi chỉ thấy trong player, hãy tìm một bằng chứng độc lập từ session gốc hoặc tái hiện trong ứng dụng lab.

## 12. Chọn session đối chứng và đánh giá phạm vi ảnh hưởng

### 12.1. Một replay cho thấy một ví dụ, không cho toàn bộ tác động

Sau khi tìm một session lỗi, tìm thêm các session cùng điều kiện và một nhóm không lỗi để so sánh.

Ví dụ:

| Nhóm | Điều kiện cần so |
| --- | --- |
| Cùng version, cùng browser | Lỗi có lặp lại với các người dùng khác không? |
| Version cũ | Hiện tượng có bắt đầu sau release không? |
| Cùng version, browser khác | Có giới hạn theo browser không? |
| Thao tác đổi chậm | Timing có phải điều kiện quan trọng không? |
| Thao tác đổi nhanh | Có tăng khả năng xuất hiện race không? |

Không thay đổi mọi yếu tố cùng lúc. Một control case giữ phần lớn điều kiện sẽ giúp phân biệt tác động của yếu tố đang thử.

### 12.2. Dùng metrics để định lượng, Replay để hiểu mẫu

Một tập replay được ưu tiên giữ lỗi không đại diện ngẫu nhiên cho mọi session. Không đếm 8 replay lỗi trong 10 replay đã chọn rồi báo 80% khách hàng bị ảnh hưởng.

Hãy dùng chỉ số có phạm vi và mẫu số phù hợp để ước lượng tác động; dùng Replay để hiểu chuỗi hành vi và chọn điều kiện tái hiện. Nếu có sampling/retention, ghi rõ giới hạn của dữ liệu chi tiết.

Ngay cả khi một issue xuất hiện ít lần, nó vẫn có thể quan trọng nếu ảnh hưởng luồng giá trị cao. Quyết định ưu tiên cần cả mức độ nghiêm trọng và số lượng, không chỉ số replay.

## 13. Ghi một báo cáo lỗi có thể sử dụng ngay

Mẫu báo cáo cho tình huống lab:

```markdown
Tiêu đề:
Báo phí Standard ghi đè Express khi hai request hoàn tất ngược thứ tự

Phạm vi:
- Ứng dụng: storefront-web
- Môi trường: lab
- Build: lab-replay-01
- Browser/viewport: giá trị dùng để tái hiện

Điều kiện:
- Giỏ mẫu hợp lệ
- Standard trả sau khoảng 2 giây
- Express trả sau khoảng 0,3 giây

Các bước:
1. Mở checkout.
2. Chọn Standard.
3. Trong khi đang tải, chuyển Express.
4. Đợi cả hai request hoàn tất.

Kỳ vọng:
Báo phí phản ánh lựa chọn hiện tại là Express.

Thực tế:
Báo phí đổi lại sau khi request Standard hoàn tất,
trong khi lựa chọn vẫn là Express.

Bằng chứng:
- Session/replay link trong hệ thống được cấp quyền
- Đoạn thời gian tương đối chứa triệu chứng
- Resource timeline cho hai request
- Context cho selected_method và quoted_method nếu có

Giả thuyết:
Response cũ chưa bị loại khi lựa chọn đã đổi.

Kết quả tái hiện:
Ghi số lượt thành công, điều kiện và control case.

Phần chưa xác nhận:
Ghi rõ dữ liệu hoặc nhánh chưa có bằng chứng.
```

Không gửi toàn bộ payload hoặc thông tin tài khoản thật kèm báo cáo khi chỉ cần điều kiện cấu trúc. Người nhận cần đủ dữ liệu tái hiện, không cần mọi dữ liệu của session gốc.

### 13.1. Giữ đường dẫn và mốc thời gian có ý nghĩa

Một link không có phạm vi có thể buộc người khác xem lại phiên dài. Ghi đoạn tương đối, view và triệu chứng cần chú ý.

Nếu chia sẻ, xác nhận người nhận có quyền xem application/replay liên quan. Ghi chú bằng lời vẫn nên đủ mô tả vấn đề nếu bản ghi hết hạn hoặc không còn asset cần thiết.

### 13.2. Tổ chức nhiều ví dụ theo mẫu hành vi

Datadog Playlists hỗ trợ gom các Replay có mẫu liên quan. Session đủ điều kiện thêm vào playlist phải đã hoàn tất; tài liệu có query:

```text
@session.is_active:false
@session.type:user
@session.has_replay:true
```

Playlist có thể giúp nhóm các ví dụ race condition hoặc vấn đề luồng mới, nhưng cần kiểm tra quyền và hành vi retention khi lưu. [Session Replay Playlists](https://docs.datadoghq.com/session_replay/playlists/).

Không coi việc lưu link hoặc playlist là giữ toàn bộ logs, traces và event liên quan vô thời hạn. Các loại dữ liệu có chính sách giữ riêng; lưu cả tóm tắt kỹ thuật cần thiết cho incident.

## 14. Xác minh sửa lỗi ở cả lab và vận hành

### 14.1. Chạy lại đúng điều kiện đã gây lỗi

Với ví dụ response cũ:

- Bản lỗi phải lộ vấn đề khi thứ tự hoàn tất bị đảo.
- Bản sửa phải giữ kết quả của lựa chọn mới nhất.
- Control case vẫn hoạt động.
- Loading/error state không bị request cũ cập nhật sai.
- Đường lỗi mạng được kiểm tra theo phạm vi ứng dụng.

Nếu chỉ thao tác chậm ở bản sửa, bạn chưa kiểm chứng điều kiện race.

### 14.2. Replay sau sửa là bằng chứng bổ sung

Tạo một session lab mới với đúng build sửa. Xem lại đoạn tương tự và đối chiếu custom action/resource để biết UI và trạng thái đã nhất quán.

Phân biệt:

```text
Build sửa chạy test đúng
+ Replay mới không còn mâu thuẫn trong điều kiện thử
→ bằng chứng hồi quy trong lab

Production có ít lỗi hơn ở đúng nhóm/version
+ collection vẫn hoạt động
→ bằng chứng vận hành bổ sung
```

Không lấy một session mới bình thường để kết luận mọi người dùng đã hết vấn đề. Cần đủ dữ liệu theo phạm vi bị ảnh hưởng.

### 14.3. Biến phát hiện thành test tổng hợp phù hợp

Nếu hành trình quan trọng, có thể thêm browser test hoặc test ở tầng ứng dụng để kiểm tra trạng thái cuối và điều kiện timing đã xác định.

Synthetic browser test chủ động chạy một kịch bản có assertions; nó bổ sung kiểm tra lặp lại sau khi đã hiểu lỗi từ dữ liệu người dùng. [Browser Testing](https://docs.datadoghq.com/synthetics/browser_tests/).

Chọn tầng test phù hợp: race ở state có thể kiểm tra chính xác bằng fixture ở tầng ứng dụng; browser test xác nhận luồng người dùng và kết quả. Không cần dựa vào việc mạng tình cờ chậm để regression test thỉnh thoảng mới phát hiện.

## 15. Bài thực hành từng bước

### 15.1. Mục tiêu và phạm vi

Dùng ứng dụng checkout lab có hai lựa chọn vận chuyển và cơ chế trì hoãn response theo fixture. Không dùng đơn hàng hoặc thanh toán thật.

Sản phẩm cuối của bài:

```text
Một session Replay có hiện tượng
Một timeline dữ liệu liên quan
Một giả thuyết có thể kiểm chứng
Một bộ bước tái hiện
Một control case
Một cách xác minh sửa lỗi
```

### 15.2. Chuẩn bị quan sát

1. Xác nhận application, site và SDK của lab.
2. Dùng service/env/version rõ.
3. Bật RUM và Replay đủ cho số phiên thử nhỏ.
4. Thiết lập privacy và preference phù hợp với dữ liệu thử.
5. Bật resource/actions cần thiết.
6. Kiểm tra session thử bình thường có dữ liệu.
7. Nếu cần stack/traces, xác minh các đường đó trước.

Không tăng mọi telemetry production để phục vụ một lab. Mẫu cấu hình của bài chỉ dùng trong phạm vi thực hành đã chọn.

### 15.3. Tạo phiên có triệu chứng

Với fixture:

```text
Standard response: 2.000 ms
Express response:    300 ms
```

Thực hiện:

1. Mở checkout với giỏ mẫu.
2. Chọn Standard.
3. Chuyển Express trước khi Standard hoàn tất.
4. Chờ cả hai kết quả.
5. Ghi nhận trạng thái chọn và báo phí.
6. Kết thúc phiên thử theo cơ chế lab.

Nếu không thấy lỗi, đừng đổi nhiều thứ ngay. Xác nhận code lab có cơ chế gây race như dự kiến và hai request thực sự chồng thời gian.

### 15.4. Điều tra từ dữ liệu

Tìm phiên theo application/env/version/time range. Mở replay, ghi chuỗi hành động và đoạn mâu thuẫn.

Mở Dev Tools:

- Xem thứ tự request hoàn tất.
- Xem custom action/context nếu đã thêm.
- Xem có JS error hay không.
- Kiểm tra browser và version.
- Xác định phần nào bị mask hoặc không hiển thị.

Viết riêng quan sát, giả thuyết và phần chưa biết. Không dùng lời giải của fixture để thay cho việc đọc dữ liệu.

### 15.5. Kiểm chứng trong lab

Chạy control case đổi chậm, rồi chạy case đổi nhanh với cùng fixture. Nếu kết quả phù hợp, kiểm tra code xử lý response và điều kiện cập nhật state.

Nếu thêm cơ chế request generation hoặc cancellation, kiểm tra cả response cũ thành công lẫn thất bại, tránh để lỗi cũ làm UI hiện lỗi cho lựa chọn mới.

### 15.6. Hoàn tất và bàn giao

Tạo báo cáo theo mẫu, lưu liên kết có quyền phù hợp và ghi đoạn thời gian cần xem. Khôi phục fixture, dừng các cấu hình thử không còn cần và ghi build đã dùng.

Bài thực hành hoàn tất khi một người khác có thể dùng mô tả để tái hiện và kiểm chứng, không cần người đầu tiên nhớ mọi thao tác.

## 16. Chẩn đoán khi không dùng được Replay

| Hiện tượng | Kiểm tra trước |
| --- | --- |
| Có session nhưng không có Replay | Replay sampling, thời điểm bắt đầu ghi, SDK và retention |
| Không có dữ liệu cả RUM | Consent, khởi tạo, site, mạng/blocker và scope |
| Replay bắt đầu quá muộn | Manual start hoặc recorder chưa hoạt động |
| Chữ/input bị che | Privacy config; không xem như lỗi UI gốc |
| Ảnh/font/CSS khác session gốc | Asset hết hạn, quyền, mạng và CORS |
| Widget/iframe trống | Khả năng hỗ trợ và cách instrument |
| Không thấy Console log | Dữ liệu log đã được cấu hình thu hay chưa |
| Có request nhưng thiếu trace | Tracing/correlation, sampling và retention riêng |
| Stack chỉ có tên minified | Source maps và artifact matching |
| Không thêm được playlist | Session còn active hoặc thiếu quyền |
| Không tái hiện theo các bước | Thiếu trạng thái đầu, timing, dữ liệu hoặc khác build |
| Session sau deploy vẫn lỗi | Kiểm tra version thực, cache và điều kiện chưa sửa |

Không tìm thấy replay không chứng minh sự cố không xảy ra. Ghi rõ bằng chứng thay thế: RUM error/resource, trace, logs, thông tin hỗ trợ hoặc một phép kiểm tra lab.

## 17. Những cách đọc dễ dẫn tới kết luận sai

| Cách đọc | Điều cần sửa |
| --- | --- |
| “Người dùng bấm sai” | Mô tả hành động thực rồi kiểm tra thiết kế và phản hồi |
| “Có rage click nên backend hỏng” | Tín hiệu click chỉ là điểm vào điều tra |
| “Không có JS error nên ứng dụng đúng” | Lỗi logic/state có thể không throw |
| “HTTP 200 nghĩa là trạng thái đúng” | Cần kiểm tra dữ liệu và cách áp vào UI |
| “Ảnh mất trong Replay nghĩa là ảnh mất với khách” | Xem resource gốc và điều kiện player |
| “Replay tự chạy lại nghiệp vụ” | Replay phục dựng dữ liệu; tái hiện là hoạt động kiểm chứng riêng |
| “Một replay đủ tính tỷ lệ ảnh hưởng” | Cần metrics/tập dữ liệu có mẫu số phù hợp |
| “Tăng recording sẽ lấy lại quá khứ” | Phần chưa ghi không được phục hồi |
| “Có link là người khác luôn xem được” | Quyền, retention và dữ liệu liên quan vẫn cần kiểm tra |
| “Một test bình thường đạt là đã sửa race” | Kiểm chứng đúng thứ tự completion gây lỗi |

## 18. Tự kiểm tra cách hiểu

1. **Replay và tái hiện khác nhau ở đâu?**  
   Replay cho xem dữ liệu đã ghi; tái hiện thực hiện lại điều kiện trên ứng dụng chạy thực để kiểm chứng.

2. **Nên xem gì trước error marker?**  
   Chuỗi thao tác và thay đổi trạng thái trước lỗi, vì điều kiện gây lỗi có thể xuất hiện sớm hơn.

3. **Vì sao hai request status 200 vẫn có thể gây UI sai?**  
   Response có thể được áp vào trạng thái không còn phù hợp, chẳng hạn kết quả cũ về muộn.

4. **Nếu số tiền bị mask, có nên bật allow toàn checkout không?**  
   Không cần làm rộng như vậy. Dùng dữ liệu lab và context hữu hạn phù hợp để kiểm chứng.

5. **Replay thiếu ảnh có đủ kết luận khách hàng không thấy ảnh không?**  
   Chưa. Cần phân biệt lỗi asset phiên gốc với lỗi phục dựng ở thời điểm xem.

6. **Không có trace thì có thể kết luận request chưa tới server không?**  
   Không. Cần xem điều kiện correlation và dữ liệu backend khác.

7. **Một báo cáo tái hiện tốt cần gì?**  
   Build, điều kiện đầu, bước hành vi, timing quan trọng, kỳ vọng, thực tế và bằng chứng.

8. **Khi nào có thể nói cách sửa đã được kiểm chứng?**  
   Khi đúng điều kiện gây lỗi không còn tái hiện, control case vẫn đúng và dữ liệu sau thay đổi phù hợp với phạm vi kết luận.

Session Replay có giá trị khi giúp thu hẹp điều chưa biết. Đọc bản ghi cùng dòng thời gian kỹ thuật, giữ rõ ranh giới bằng chứng và chuyển phát hiện thành điều kiện kiểm chứng sẽ giúp đội ứng dụng tái hiện vấn đề nhanh hơn và xác nhận cách sửa có cơ sở.
