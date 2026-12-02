# Kiểm soát volume RUM, Session Replay và Synthetic test

RUM, Session Replay và Synthetic tests tạo ra ba góc nhìn về trải nghiệm người dùng. RUM cho biết người dùng thực gặp lỗi và độ trễ ở đâu; replay cung cấp bối cảnh của một hành trình; Synthetic tests chủ động thực hiện các kịch bản để phát hiện sự cố ngay cả khi chưa có người dùng truy cập. Khi mở rộng ứng dụng, cả ba cũng có thể tạo lượng sử dụng lớn nếu sampling, lịch chạy và phạm vi kiểm thử được tăng mà không có chủ đích.

Kiểm soát volume cần bắt đầu bằng câu hỏi quan sát: **cần thấy điều gì, với độ phủ và tốc độ phát hiện nào?** Sau đó mới chọn số sessions, tỷ lệ replay, tần suất test và ma trận vị trí hoặc thiết bị. Mục tiêu là giữ được bằng chứng cần cho vận hành trong một mức sử dụng có thể giải thích và dự kiến được.

Bài học sử dụng Browser RUM để minh họa mã cấu hình. Với mobile, cần dùng tham số và API của SDK tương ứng. Các tỷ lệ, số lượng và lịch chạy trong tình huống đều là giả định; chúng minh họa cách tính, không phải cấu hình mặc định cho mọi hệ thống.

## 1. Đo đúng thứ đang được kiểm soát

| Thành phần | Đại lượng cần theo dõi | Cấu hình thường tác động tới volume | Bằng chứng cần bảo vệ |
| --- | --- | --- | --- |
| RUM phía SDK | Sessions được gửi từ ứng dụng | Session sampling, phạm vi ứng dụng và môi trường | Lỗi, hiệu năng và phân bố trải nghiệm người dùng |
| RUM without Limits | Sessions ingest và sessions được retain/index | SDK sampling, retention filters, retention quota | Tổng quan hiệu năng và sessions chi tiết có giá trị |
| Session Replay | Sessions có bản ghi theo mô hình tài khoản | Replay sampling, điều kiện bắt đầu ghi | Ngữ cảnh tương tác khi điều tra |
| Synthetic API | Các lần chạy API test | Lịch chạy, locations, retries và trigger ngoài lịch | Khả năng truy cập, đáp ứng và các assertion cần thiết |
| Synthetic Browser | Các lần chạy kịch bản, cùng chiều sử dụng liên quan | Lịch chạy, tổ hợp browser/device/location, độ dài kịch bản, retries, CI | Hành trình nghiệp vụ hoạt động từ đầu tới cuối |

Một RUM session là hành trình có thể chứa nhiều page views và telemetry. Tài liệu Datadog mô tả session kết thúc sau 15 phút không hoạt động và có giới hạn thời lượng 4 giờ. Vì vậy, session count khác số người dùng phân biệt, page views hoặc request. [Định nghĩa RUM session](https://docs.datadoghq.com/account_management/billing/rum/).

Không dùng “dữ liệu frontend” làm đơn vị tổng chung. Một session có replay vẫn có dữ liệu RUM; một test definition có thể tạo nhiều lần thực thi. Cần giữ các chiều riêng trên dashboard và đối chiếu SKU hoặc hợp đồng của tài khoản trước khi quy ra tiền.

### 1.1. Phân biệt ba tầng kiểm soát

```mermaid
flowchart TD
    A[Người dùng mở ứng dụng] --> B[SDK quyết định có thu thập session]
    B -->|Được chọn| C[Dữ liệu được gửi tới Datadog]
    C --> D{Mô hình RUM của tài khoản}
    D --> E[Sampling phía client là tầng chính]
    D --> F[RUM without Limits: retention phía server]
    F --> G[Giữ sessions chi tiết theo chính sách]
    C --> H[Replay nếu session và cấu hình ghi cho phép]
    I[Synthetic test] --> J[Lịch chạy hoặc trigger]
    J --> K[Thực thi theo cấu hình test]
```

Sampling phía client quyết định trước khi thu thập session; retention phía server quyết định trên dữ liệu đã gửi. Khả năng retention phía server thuộc RUM without Limits. [Hướng dẫn các cách RUM sampling](https://docs.datadoghq.com/real_user_monitoring/guide/best-practices-for-rum-sampling/).

Hệ quả là giảm retention không có cùng tác dụng với giảm lượng session gửi từ trình duyệt. Đồng thời, retention phía server không thể khôi phục session đã bị sampling loại bỏ trước khi gửi. Cần xác định tầng mình đang thay đổi để dự đoán đúng kết quả.

## 2. Lập inventory trước khi đổi cấu hình

Với mỗi RUM application, ghi lại:

- Application ID, service, môi trường, owner và phiên bản ứng dụng.
- Browser hoặc mobile SDK, phiên bản SDK đang được triển khai.
- Mô hình RUM của tài khoản và các tính năng thực sự đã bật.
- Session sampling, replay sampling và cấu hình bắt đầu ghi thủ công nếu có.
- Retention filters, thứ tự filter và quota đang áp dụng nếu dùng RUM without Limits.
- Cấu hình liên quan đến kết nối RUM với backend traces.
- Volume nền theo ngày, giờ cao điểm và các lần thay đổi gần đây.

Với Synthetic tests, bổ sung test ID, mục đích, lịch chạy, locations, browser/device configurations, retries, số bước và nguồn trigger CI. Có thể xem các cột Frequency, Devices, Locations, Steps, CI Execution trong trang quản lý tests. [Tài liệu Search and Manage Synthetic Tests](https://docs.datadoghq.com/synthetics/explore/).

Inventory giúp nhận ra những thay đổi nhỏ nhưng có tác động nhân: thêm một browser vào hàng chục test, đưa toàn bộ staging vào lịch chạy production hoặc nhân đôi batch CI sau khi thêm một job mới.

### 2.1. Kiểm tra cấu hình có hiệu lực

Giá trị trong mã nguồn chưa chắc là giá trị mọi người dùng đang chạy. Một trang có thể được phân phối qua cache, nhiều phiên bản mobile cùng tồn tại hoặc có cấu hình điều khiển từ xa.

Datadog có RUM Remote Configuration để cập nhật các thiết lập SDK được hỗ trợ mà không triển khai lại ứng dụng; phạm vi tham số khác nhau theo nền tảng. Các thay đổi xuất hiện trong Audit Trail. [Tài liệu RUM Remote Configuration](https://docs.datadoghq.com/real_user_monitoring/remote_configuration/).

Khi điều tra volume, đối chiếu cả cấu hình triển khai, cấu hình từ xa nếu dùng và dữ liệu thực nhận. Không coi một lần sửa biến trong repository là bằng chứng tất cả sessions mới đã dùng tỷ lệ đó.

## 3. Kiểm soát Browser RUM bằng session sampling

Với Browser SDK, `sessionSampleRate` chọn tỷ lệ sessions được theo dõi. `sessionReplaySampleRate` được áp dụng trên phần sessions đã được chọn cho RUM. Ví dụ tài liệu cấu hình Browser RUM sampling giải thích hai tỷ lệ này được áp dụng nối tiếp. [Tài liệu Browser RUM & Session Replay Sampling](https://docs.datadoghq.com/real_user_monitoring/guide/sampling-browser-plans/).

Đặt:

```text
N = số sessions đầu vào đủ điều kiện
p = sessionSampleRate / 100
q = sessionReplaySampleRate / 100

Sessions RUM được chọn kỳ vọng ≈ N × p
Sessions được chọn cho replay kỳ vọng ≈ N × p × q
```

Đây là mô hình ước lượng cho sampling cơ bản. Volume thực tế còn phụ thuộc sessions có thể thu thập, điều kiện ghi, consent, phân phối cấu hình và retention của tài khoản. Sampling ngẫu nhiên cũng không bảo đảm đạt đúng số lượng kỳ vọng trong mỗi khoảng ngắn.

### 3.1. Ví dụ hai tầng sampling

Giả sử một ứng dụng có 1 000 000 sessions đủ điều kiện mỗi ngày:

| Cấu hình | RUM sessions kỳ vọng | Sessions được chọn cho replay kỳ vọng |
| --- | ---: | ---: |
| `sessionSampleRate: 20`, `sessionReplaySampleRate: 10` | 200 000 | 20 000 |
| `sessionSampleRate: 50`, `sessionReplaySampleRate: 10` | 500 000 | 50 000 |
| `sessionSampleRate: 50`, `sessionReplaySampleRate: 4` | 500 000 | 20 000 |

Giữ replay sample rate ở 10% nhưng tăng RUM sampling từ 20% lên 50% làm lượng sessions được chọn cho replay tăng 2,5 lần trong giả định này. Muốn giữ kỳ vọng 20 000 replay sessions khi tăng RUM lên 50%, tỷ lệ replay tương ứng là 4%.

Không cộng 20% và 10% thành 30%. Tỷ lệ replay ở ví dụ đầu là 2% của sessions đầu vào, không phải 10% của toàn bộ lưu lượng.

### 3.2. Ví dụ mã cấu hình có chủ đích

Ví dụ dành cho một ứng dụng Browser dùng client-side sampling; chưa phải cấu hình migration sang RUM without Limits:

```javascript
import { datadogRum } from '@datadog/browser-rum';

datadogRum.init({
  applicationId: '<APPLICATION_ID>',
  clientToken: '<CLIENT_TOKEN>',
  site: '<DATADOG_SITE>',
  service: 'shop-web',
  env: 'prod',
  version: '<RELEASE_VERSION>',
  sessionSampleRate: 20,
  sessionReplaySampleRate: 10,
  defaultPrivacyLevel: 'mask',
});
```

Các tham số sampling được mô tả trong [hướng dẫn thiết lập Browser RUM](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/setup/client/). Điền định danh và cấu hình SDK phù hợp với ứng dụng; tỷ lệ 20 và 10 chỉ phục vụ ví dụ tính toán.

Theo dõi riêng production và các môi trường thử nghiệm bằng định danh nhất quán. Nếu dùng chung tài khoản nhưng không phân biệt được môi trường trên dữ liệu, đội vận hành khó giải thích volume tăng sau mỗi lần chạy thử.

### 3.3. Hiểu đánh đổi của sampling ở đầu session

Head-based sampling được quyết định trước khi biết session sẽ có lỗi hay không. Nếu một lỗi hiếm chỉ xảy ra trong một session bị loại từ đầu, không có retention filter phía server nào lấy lại được session đó.

Vì thế, đặt sampling theo câu hỏi điều tra thay vì chỉ theo phần trăm muốn cắt. Với một luồng hiếm nhưng quan trọng, kiểm tra số session quan sát được thực tế và khả năng tái hiện vấn đề. Nếu giảm sampling đến mức đội không còn thấy nhóm người dùng cần theo dõi, mức volume thấp hơn chưa phải kết quả vận hành đạt yêu cầu.

Khi thay đổi sampling, lưu mốc thời gian trên dashboard. Số lỗi tuyệt đối giảm sau mốc đó có thể phản ánh ít sessions được thu thập hơn; cần đọc cùng mẫu số và phương pháp tính chỉ số.

## 4. Kiểm soát Session Replay theo nhu cầu điều tra

Replay hữu ích nhất khi giúp giải thích một vấn đề mà metrics hoặc error stack chưa đủ bối cảnh. Trước khi tăng tỷ lệ, xác định ai sẽ dùng bản ghi, dùng cho luồng nào và cần bao nhiêu mẫu để có thể điều tra.

Từ Browser SDK v5, sessions được chọn cho replay có thể ghi tự động; session chỉ được tính là có replay khi có bản ghi. Cấu hình và hành vi khác các phiên bản cũ, nên khai báo tỷ lệ rõ ràng khi nâng cấp. [Hướng dẫn nâng cấp Browser SDK](https://docs.datadoghq.com/real_user_monitoring/guide/browser-sdk-upgrade/).

### 4.1. Ghi từ đầu hay bắt đầu ở một trạng thái cụ thể

Ghi từ đầu cho bối cảnh đầy đủ hơn. Bắt đầu khi người dùng vào checkout hoặc chạm trạng thái hỗ trợ có thể tập trung bản ghi vào luồng cần thiết, nhưng không tạo lại các thao tác trước lúc ghi.

Browser SDK hỗ trợ `startSessionReplayRecordingManually: true`, sau đó gọi `startSessionReplayRecording()` và `stopSessionReplayRecording()`. [Tài liệu Session Replay Setup and Configuration](https://docs.datadoghq.com/session_replay/setup_and_configuration/#start-or-stop-the-recording-manually).

Ví dụ bổ sung vào cấu hình khởi tạo đang có:

```javascript
// Trong datadogRum.init({...}):
// startSessionReplayRecordingManually: true

export function onEnterCheckout() {
  datadogRum.startSessionReplayRecording();
}

export function onLeaveCheckout() {
  datadogRum.stopSessionReplayRecording();
}
```

Đoạn ví dụ minh họa điểm gọi API trong một ứng dụng đã khởi tạo SDK. Hàm bắt đầu thông thường vẫn cần được đọc cùng sampling hiện có; không coi nó là yêu cầu ghi 100% mọi session checkout.

Tài liệu cũng có cơ chế `startSessionReplayRecording({ force: true })` để ghi phần còn lại của session dù ban đầu bị loại khỏi replay. [Tài liệu force recording](https://docs.datadoghq.com/session_replay/setup_and_configuration/#start-or-stop-the-recording-manually). Nếu chọn cơ chế này, cần đưa điều kiện kích hoạt vào inventory và theo dõi riêng; không dùng force như một mặc định ngầm có thể vượt kế hoạch sampling.

### 4.2. Đừng nhầm độ dài bản ghi với số sessions

Dừng ghi sớm có thể giảm phần nội dung được ghi và gửi, nhưng không tự có nghĩa session đó không còn thuộc chiều sử dụng replay. Khi đánh giá kết quả, tách số sessions có replay, thời lượng bản ghi và dữ liệu truyền khỏi cách tính phí thực tế của tài khoản.

Chỉ điều chỉnh masking để đáp ứng nhu cầu bảo vệ dữ liệu và khả năng đọc bản ghi. Không dùng mức masking như một cách thay thế replay sampling hoặc retention. Sau thay đổi, mở một session thử phù hợp để chắc chắn bản ghi vẫn giải thích được hành trình dự kiến.

## 5. Dùng retention có mục tiêu với RUM without Limits

RUM without Limits tách session ingestion khỏi indexing. Datadog khuyến nghị gửi 100% sessions ở SDK khi áp dụng mô hình này, rồi chọn sessions cần giữ bằng retention filters. Trước khi đổi, xác nhận tính năng đã có trên tài khoản và ứng dụng. [Tài liệu RUM without Limits](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/).

Khuyến nghị đó không có nghĩa mọi session đều phải được giữ chi tiết hoặc mọi ứng dụng đều nên tăng sampling ngay lập tức. Đây là thay đổi mô hình thu thập, cần có chính sách retention và kế hoạch theo dõi tác động đi kèm.

### 5.1. Giữ tổng quan và dữ liệu chi tiết bằng hai cách đọc

Các performance metrics của RUM without Limits được tính trên sessions đã ingest trước khi quyết định giữ hoặc loại session. Chúng không đại diện cho những sessions đã bị SDK loại trước khi gửi. Ngoài ra, một số metrics được tạo khi bắt đầu session/view, số khác khi kết thúc; tỷ lệ trên cửa sổ rất ngắn có thể lệch. [Tài liệu Analyze Performance with Metrics](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/metrics/).

Do đó, cần tách hai câu hỏi:

- Tổng quan hiệu năng trên dữ liệu đã ingest đang như thế nào?
- Có đủ sessions chi tiết thuộc nhóm cần điều tra trong Explorer hay không?

Nếu chỉ giữ ưu tiên sessions lỗi, tỷ lệ lỗi tính trực tiếp trên sessions được giữ có thể cao hơn tập ingest. Không dùng tỷ lệ đó làm đại diện toàn bộ người dùng nếu không xem lại cách chọn mẫu.

### 5.2. Xây chính sách giữ sessions theo giá trị điều tra

Một bảng thiết kế chính sách có thể bắt đầu như sau:

| Nhóm cần quan sát | Lý do giữ | Cách cân nhắc retention |
| --- | --- | --- |
| Lỗi chặn thanh toán | Tác động trực tiếp tới giao dịch | Ưu tiên mức giữ đủ để điều tra nguyên nhân |
| Trải nghiệm rất chậm | Cần thấy hành trình và tài nguyên liên quan | Chọn ngưỡng hiệu năng có ý nghĩa với ứng dụng |
| Phiên bản mới phát hành | Theo dõi rollout | Có thời hạn và người giảm mức giữ sau rollout |
| Sessions bình thường | Cần mẫu đối chiếu | Duy trì mẫu nền thay vì giữ mọi session chi tiết |
| Traffic nội bộ hoặc bot đã xác định | Có mục đích quan sát khác người dùng thật | Tách hoặc xử lý theo chính sách rõ ràng |

Datadog đánh giá các event theo filter; khi một event được chọn giữ, toàn bộ session được giữ. Hướng dẫn khuyến nghị đặt filter cụ thể với tỷ lệ giữ cao trước filter rộng có tỷ lệ thấp. Session/view có thể cập nhật theo thời gian, khác event bất biến. [Hướng dẫn thứ tự Retention Filters](https://docs.datadoghq.com/real_user_monitoring/guide/retention_filter_best_practices/).

Bảng trên là đề xuất thiết kế, không phải danh sách filter mặc định. Khi triển khai, chọn event type và query đúng schema của ứng dụng, thử trên dữ liệu đại diện rồi xem số sessions thật được giữ.

Không cộng phần trăm của các filter để suy ra tỷ lệ giữ chung. Một session có thể chứa nhiều event và đi vào nhiều nhóm theo thời gian. Phải xem số sessions đã được chọn sau khi khử trùng theo session và toàn bộ cấu hình thực tế.

### 5.3. Đọc đúng exclusion và permanent filters

Exclusion filter tác động tới event và làm event đó bỏ qua custom retention filters. Nó không tự xóa cả session: event khác của cùng session vẫn có thể khiến session được giữ. Permanent retention filters được xét trước và không thể tùy ý sửa hoặc tắt. [Tài liệu Retention Filters](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/retention_filters/).

Điều này quan trọng khi một nguồn nhiễu vẫn xuất hiện sau thay đổi. Trước khi tăng mức loại bỏ, kiểm tra session được giữ bởi cơ chế nào thay vì chỉ nhìn một filter vừa sửa.

Với sessions có replay, khi retention giữ session thuộc chiều sử dụng replay, dữ liệu session và bản ghi được giữ cùng nhau. Cross-product retention cho APM cũng có thể làm tăng indexed volumes ở APM. [Tài liệu Replay và Cross-product Retention](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/retention_filters/#how-retention-filters-work-with-replays).

Vì vậy, một chính sách “giữ toàn bộ session có replay” cần được đánh giá cùng tỷ lệ thu thập replay. Nếu replay đã được bật rất rộng, filter này có thể làm retention chung tăng nhiều hơn dự kiến.

### 5.4. Quota kiểm soát retention, cần hiểu ngoại lệ

Retention quota đặt giới hạn sessions được giữ mỗi ngày. Khi đạt ngưỡng, có thể chọn dừng retention hoặc tiếp tục ở mức 10% số sessions lẽ ra được giữ. Quota không áp dụng cho sessions được giữ bởi permanent filters. Cấu hình có ngưỡng, giờ reset và hành vi sau ngưỡng ở cấp ứng dụng. [Tài liệu RUM Retention Quotas](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/retention_quotas/).

Không coi đây là trần chi tiêu toàn tài khoản. Nó kiểm soát một tầng retention với ngoại lệ, không thay thế kiểm tra các chiều usage khác.

Đội vận hành cần quyết định điều gì xảy ra nếu quota bị chạm giữa giờ cao điểm. Dừng giữ sessions có thể làm thiếu dữ liệu chi tiết của những lỗi xuất hiện cuối ngày. Nếu chọn giảm tốc retention, cần theo dõi vẫn có đủ mẫu cho nhóm quan trọng hay không.

Có thể theo dõi sessions bị quota chặn bằng metric `rum.measure.usage.quota_blocked_sessions`. [Tài liệu giám sát quota usage](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/retention_quotas/#monitor-quota-usage). Đưa số này lên dashboard cùng giờ reset và số sessions đã giữ để người trực hiểu nguyên nhân thay đổi.

### 5.5. Tránh tăng Replay và APM ngoài ý muốn khi migration

Giả sử trước migration:

```text
sessionSampleRate = 20%
sessionReplaySampleRate = 10%
Replay được chọn kỳ vọng = 2% sessions đầu vào
```

Nếu tăng session sampling lên 100% nhưng vẫn giữ replay 10%, lượng sessions được chọn cho replay có thể tăng từ 2% lên 10% đầu vào khi các điều kiện khác giữ nguyên. Để giữ mức kỳ vọng 2%, replay rate tương ứng là 2% trên phần RUM 100%.

Tài liệu migration cũng yêu cầu xem lại tracing, vì tăng RUM sampling có thể làm tăng APM ingestion; cần kiểm tra `traceSampleRate` và `traceContextInjection` phù hợp. [Hướng dẫn chuyển sang RUM without Limits](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/#for-existing-applications).

Trước thay đổi, ghi baseline RUM ingest, indexed sessions, replay và APM bytes. Sau rollout, kiểm tra từng đường; không chỉ xem một biểu đồ RUM đã đúng kế hoạch rồi bỏ qua các sản phẩm được kết nối.

## 6. Mô hình hóa volume Synthetic trước khi thêm test

Một Synthetic test definition là cấu hình, không phải một lần chạy. Browser tests có thể chạy định kỳ từ nhiều locations, browsers/devices, hoặc được trigger thủ công và qua CI/CD. [Hướng dẫn Browser Tests](https://docs.datadoghq.com/getting_started/synthetics/browser_test/).

Với một nhóm tests có cùng cấu hình, có thể ước lượng số lần thực thi cơ sở:

```text
Runs cơ sở ≈ T × (H × 60 / f) × L × C

T = số test definitions
H = số giờ thực sự được lên lịch trong ngày
f = khoảng cách giữa các lần chạy, tính bằng phút
L = số locations áp dụng
C = số cấu hình browser/device hợp lệ thực sự được chạy
```

Với một API test không có ma trận browser/device, dùng `C = 1`. Với cấu hình không đồng nhất, tính riêng từng test hoặc từng nhóm rồi cộng. Không mặc định mọi browser kết hợp với mọi device nếu ma trận thực tế không như vậy.

Mô hình trên bỏ qua retry, trigger ngoài lịch, các lần bị skip hoặc trễ, và các quy tắc tính usage của sản phẩm. Nó phục vụ dự toán số lần thực thi, chưa phải công thức tính hóa đơn.

### 6.1. Ví dụ tác động nhân của một lần sửa cấu hình

Giả sử có 8 browser tests chạy cả ngày. Ban đầu mỗi test chạy 15 phút/lần, từ 2 locations, với 1 cấu hình browser/device:

```text
8 × (24 × 60 / 15) × 2 × 1 = 1 536 executions/ngày
```

Đội đổi tất cả sang 5 phút/lần, 3 locations và 2 cấu hình browser/device:

```text
8 × (24 × 60 / 5) × 3 × 2 = 13 824 executions/ngày
```

Volume cơ sở tăng 9 lần dù số test definitions vẫn là 8. Các yếu tố tạo mức tăng là tần suất gấp 3, số locations gấp 1,5 và ma trận cấu hình gấp 2.

Bảng dự toán theo từng thay đổi giúp người phê duyệt thấy tác động trước khi lưu. Không nên đánh giá một đề xuất bằng câu “chỉ thêm một browser”.

### 6.2. Tách số lần thực thi khỏi đơn vị tính phí

Datadog lưu ý browser test usage liên quan đến số bước của kịch bản. Vì vậy, một kịch bản dài hơn cần được kiểm tra theo chiều usage và quy tắc tính của tài khoản, thay vì chỉ đếm số definitions hoặc executions. [Hướng dẫn Synthetic Estimated Usage Metrics](https://docs.datadoghq.com/synthetics/guide/monitor-usage/).

Dùng mô hình số lần thực thi để giải thích scheduling, sau đó đối chiếu estimated usage và billable usage theo đúng sản phẩm. Không gán một hệ số tính tiền tự suy ra cho mọi loại API, multistep API và browser test.

## 7. Chọn độ phủ Synthetic theo rủi ro vận hành

Giữ mỗi test có mục đích và owner rõ ràng. Một test tốt cần trả lời được: nếu nó ngừng chạy, mất khả năng phát hiện loại sự cố nào?

| Nhóm | Độ phủ cần cân nhắc | Hướng kiểm soát volume |
| --- | --- | --- |
| Endpoint nền tảng quan trọng | Phát hiện nhanh lỗi truy cập hoặc đáp ứng | API test tập trung, giữ tần suất phù hợp mục tiêu phát hiện |
| Hành trình thanh toán | Bảo đảm luồng người dùng hoạt động đầy đủ | Browser test vào các mốc nghiệp vụ cốt lõi |
| Tương thích nhiều trình duyệt | Phát hiện lỗi chỉ có ở một môi trường | Ma trận rộng theo lịch hoặc giai đoạn phát hành có chủ đích |
| Kiểm tra trước deploy | Ngăn regression | Bộ CI phù hợp thay đổi và mức rủi ro |
| Môi trường tạm | Xác nhận bản thử còn hoạt động | Có thời hạn và điều kiện dừng khi môi trường được gỡ |

Đây là cách phân loại nội bộ để thiết kế, không phải policy sẵn có của Datadog. Tần suất và độ phủ cần được thỏa thuận với owner sản phẩm và yêu cầu vận hành.

### 7.1. Chọn API test hay browser test theo điều cần chứng minh

Một API test có thể xác nhận endpoint trả kết quả đúng nhưng không chứng minh giao diện cho phép người dùng hoàn tất thanh toán. Một browser journey kiểm tra hành trình thực tế nhưng không nhất thiết cần được nhân rộng cho mọi endpoint kỹ thuật.

Giữ lớp kiểm tra phù hợp giúp tránh hàng loạt browser tests dài cùng xác nhận một điều kiện mà API test đã kiểm tra. Đồng thời, đừng bỏ browser journey quan trọng chỉ vì còn API health check xanh; hai loại bằng chứng trả lời các câu hỏi khác nhau.

### 7.2. Đổi tần suất phải xem lại mục tiêu phát hiện

Từ 5 phút/lần sang 15 phút/lần làm giảm runs cơ sở còn một phần ba trong cùng phạm vi. Đổi lại, cơ hội kiểm tra thưa hơn. Tốc độ cảnh báo còn phụ thuộc retries và điều kiện monitor, nên không khẳng định độ trễ phát hiện luôn đúng bằng khoảng lịch chạy.

Tài liệu phân biệt test frequency với minimum failure duration. Fast retries có thể thực thi tối đa `n + 1` lần cho một lần lên lịch khi cấu hình `n` retries; bộ đếm thời gian alert xét sau retry cuối thất bại. [Tài liệu Synthetic Monitor Alerting](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/).

Khi giảm tần suất, ghi lại mức thời gian phát hiện mà đội vẫn chấp nhận. Nếu không đạt, cân nhắc thu gọn ma trận hoặc kịch bản ít quan trọng trước khi làm thưa lớp kiểm tra bảo vệ production.

### 7.3. Retry là số lần chạy bổ sung, không chỉ là giảm thông báo

Đặt `n` retries không có nghĩa mọi lần lên lịch đều chạy `n + 1` lần. Chúng phát sinh khi cần retry. Trong một đợt lỗi kéo dài, retries có thể tăng đúng lúc hệ thống đích đang yếu.

Theo dõi số lần retry và tỷ lệ thất bại ban đầu. Nếu tăng retries làm monitor xanh hơn nhưng lỗi ban đầu ngày càng nhiều, cần sửa tính ổn định của test, dữ liệu thử hoặc ứng dụng. Không dùng retries để che một kịch bản flaky mà không tìm nguyên nhân.

### 7.4. Phân biệt mute, pause và downtime cho Synthetic

Mute monitor chỉ làm im thông báo; test vẫn chạy theo lịch. Pause test dừng thực thi và tạo khoảng không có kết quả. [Giải thích mute và pause trong Synthetic Monitoring](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/).

Browser test còn có thể gắn Scheduled downtime của Synthetic để tự pause trong các khoảng đã cấu hình. [Tài liệu Synthetic Downtimes trong Browser Testing](https://docs.datadoghq.com/synthetics/browser_tests/#downtimes).

Khi mục đích là dừng executions trong thời gian bảo trì, kiểm tra trạng thái và lịch chạy thật thay vì chỉ thấy thông báo đã tắt. Khi cần tiếp tục đo uptime nhưng không báo cho người trực, đó là một yêu cầu khác. Ghi rõ lựa chọn để không vô tình tạo điểm mù giám sát.

## 8. Kiểm soát executions đến từ CI và trigger ngoài lịch

Một test có lịch chạy nhẹ vẫn có thể tạo nhiều executions nếu mỗi push, pull request, deploy hoặc job CI đều gọi cùng bộ tests. Inventory cần thống kê cả nguồn trigger, không chỉ Frequency trên test definition.

Ví dụ giả định có 20 tests được chọn vào mỗi batch, mỗi ngày 60 batch, một cấu hình thực thi cho mỗi test:

```text
Executions cơ sở từ CI = 20 × 60 = 1 200/ngày
```

Nếu pipeline vô tình gọi hai batch cho cùng thay đổi, volume cơ sở thành 2 400/ngày dù không sửa lịch Synthetic. Nếu batch có retry, cần cộng các test runs thực tế đã phát sinh. Tài liệu Continuous Testing xác định retry là một test run riêng; một test có hai retries có thể có tối đa ba runs liên quan. [Tài liệu Continuous Testing Terminology](https://docs.datadoghq.com/continuous_testing/troubleshooting/#terminology).

Một quy trình quản trị CI có thể gồm:

- Bộ smoke tests ngắn cho thay đổi thường gặp, có tiêu chí chọn rõ ràng.
- Bộ regression rộng chạy ở mốc phát hành hoặc lịch đã thỏa thuận.
- Cơ chế tránh trigger trùng cùng một thay đổi do nhiều jobs.
- Owner và ngày hết hạn cho tests của môi trường tạm.
- Theo dõi retry để tìm flaky tests thay vì cứ tăng số lần thử.

Không mặc định một bộ test nhỏ hơn luôn đủ. Owner cần xác nhận phạm vi bị loại có lớp kiểm tra khác hoặc vẫn được chạy ở thời điểm thích hợp.

### 8.1. Parallelization khác với giảm số test runs

Parallelization giúp nhiều tests chạy cùng lúc và ảnh hưởng thời gian hoàn thành hoặc nhu cầu năng lực thực thi. Nó không tự giảm số bài được chọn cho batch. Giảm concurrency cũng không nên được coi là một phương pháp giảm volume nếu cuối cùng mọi test vẫn chạy.

Khi thấy CI chạy chậm, xác định vấn đề là quá nhiều tests, retries cao, thời gian từng test dài hay hàng đợi. Tối ưu một yếu tố mà không đọc các yếu tố còn lại có thể chỉ chuyển áp lực sang chỗ khác.

### 8.2. Dùng kết quả thực thi để kiểm tra dự toán

Results Explorer cho phép xem test runs, kể cả fast retries, và các CI batches. Mỗi batch gắn với một lần gọi trigger, có thể kéo theo nhiều executions. [Tài liệu Synthetic Monitoring & Testing Results Explorer](https://docs.datadoghq.com/synthetics/explore/results_explorer/).

Từ đó, đối chiếu số batch theo ngày, số tests mỗi batch và tỷ lệ retry. Nếu số chạy thực tế vượt dự toán, tìm xem tăng ở lịch production, CI, trigger thủ công hay retries trước khi sửa cấu hình ngẫu nhiên.

## 9. Dựng dashboard kiểm soát volume

Dashboard nên có phạm vi organization, application hoặc team rõ ràng; cửa sổ thời gian và đơn vị trên mỗi widget. Tách ba nhóm quan sát:

| Nhóm | Nội dung nên có | Câu hỏi trả lời |
| --- | --- | --- |
| RUM | Sessions theo application, mô hình ingest/index khi áp dụng, phiên bản và môi trường | Traffic tăng hay tỷ lệ thu thập thay đổi? |
| Replay | Sessions có replay, tỷ lệ so với RUM cùng phạm vi, mốc đổi cấu hình | Replay tăng do lưu lượng, sampling hay force/manual recording? |
| Synthetic | API/browser usage riêng, team/application, runs và retries trong Results Explorer | Test nào hoặc nguồn trigger nào tạo mức tăng? |
| Khả năng điều tra | Sessions lỗi có đủ chi tiết, luồng có replay, mức phủ locations/browsers | Sau giảm volume còn trả lời được câu hỏi vận hành không? |
| Kiểm soát retention | Sessions đã giữ, quota bị chạm, phần bị quota chặn | Mất session chi tiết do chính sách hay do thu thập lỗi? |

### 9.1. Theo dõi RUM usage theo application và SKU phù hợp

Tài liệu Datadog dùng `datadog.estimated_usage.rum.sessions` để theo dõi sessions và các chiều Application ID, service, source, SKU. Chọn application trong trình truy vấn, hoặc group theo SKU thực sự có trên metric. [Tài liệu Monitor Your RUM Usage](https://docs.datadoghq.com/real_user_monitoring/guide/monitor-your-rum-usage/).

Ví dụ truy vấn bắt đầu khi các tag tương ứng tồn tại:

```text
sum:datadog.estimated_usage.rum.sessions{*} by {service,sku}
```

Với RUM without Limits, kiểm tra thêm các estimated metrics `datadog.estimated_usage.rum.ingested_sessions` và `datadog.estimated_usage.rum.indexed_sessions` nếu có trong tài khoản. [Danh mục Estimated Usage Metrics](https://docs.datadoghq.com/account_management/billing/usage_metrics/estimated_usage_metrics/).

Không coi số sessions trả về trong Explorer là bản thay thế mặc định cho số ingest. Retention có thể khiến hai tập dữ liệu khác nhau. Nếu một tag chỉ có trên event mà không có trên usage metric, cần chọn chiều hỗ trợ thay vì lọc để được một biểu đồ trống.

### 9.2. Theo dõi Synthetic estimated usage

Datadog cung cấp các truy vấn sau cho API và browser tests:

```text
sum:datadog.estimated_usage.synthetics.api_test_runs{*}.as_count()
sum:datadog.estimated_usage.synthetics.browser_test_runs{*}.as_count()
```

Có thể scope hoặc group theo tags trên tests như `team` hoặc `application`. [Tài liệu Synthetic Estimated Usage Metrics](https://docs.datadoghq.com/synthetics/guide/monitor-usage/).

Chọn cách hiển thị theo tổng trong cửa sổ hoặc xu hướng theo thời gian có chủ đích. Không cộng API test runs và browser test runs thành một đại lượng tiền tệ rồi dùng một đơn giá chung.

### 9.3. Phân biệt giảm có chủ đích với mất dữ liệu

Một biểu đồ giảm cần được giải thích bằng thay đổi tương ứng:

| Biểu đồ thay đổi | Bằng chứng nên kiểm tra |
| --- | --- |
| RUM ingest giảm | Tỷ lệ SDK, phiên bản rollout, consent và trạng thái gửi dữ liệu |
| Indexed sessions giảm, ingest ổn định | Retention filters, quota và phần bị chặn |
| Replay giảm, RUM ổn định | Replay sample rate, trigger ghi và tình trạng upload |
| Synthetic runs giảm | Lịch mới, pause, scope CI, skipped runs hoặc lỗi thực thi |
| RUM ổn định nhưng APM tăng | Cấu hình tracing và kết nối giữa frontend với backend |

Không tự bù dữ liệu thiếu thành 0. Việc dashboard xanh sau khi không còn dữ liệu cần điều tra khác với dashboard xanh vì hệ thống khỏe.

### 9.4. Cảnh báo cần có owner và cách xử lý

Các điều kiện có thể cân nhắc gồm usage tăng so với baseline, tổng trong kỳ vượt kế hoạch hoặc quota bị chạm sớm. Kết hợp phần trăm với mức tăng tuyệt đối để tránh dành toàn bộ sự chú ý cho một nguồn rất nhỏ tăng từ nền gần 0.

Thông báo nên ghi application/test scope, đơn vị, cửa sổ, mức tăng, thay đổi gần nhất và link tới cấu hình hoặc Results Explorer. Đưa owner vào ngay từ đầu. Một cảnh báo chỉ ghi “usage cao” mà không dẫn tới nguồn và hành động sẽ khó được xử lý kịp thời.

Estimated usage giúp phản ứng sớm, còn đối soát cần dữ liệu đã đủ độ trễ và chiều billable phù hợp. Finalized usage hiện có độ trễ theo sản phẩm; RUM/Session Replay thuộc nhóm Next Day, Synthetic API/Browser runs thuộc nhóm Same Day. [Tài liệu Finalized Usage Metrics](https://docs.datadoghq.com/account_management/billing/usage_metrics/finalized_usage_metrics/).

## 10. Quy trình thay đổi có thể đánh giá được

### Bước 1: ghi baseline và mục tiêu quan sát

Chọn các ngày đại diện, ghi traffic, usage, cấu hình và số mẫu phục vụ điều tra. Định nghĩa kết quả cần giữ: chẳng hạn vẫn điều tra được lỗi checkout trên phiên bản mới, vẫn có browser journey từ khu vực người dùng chính và thời gian phát hiện còn phù hợp.

### Bước 2: dự toán tác động của một thay đổi

Dùng mô hình hai tầng sampling cho RUM/Replay; dùng mô hình lịch, locations và cấu hình cho Synthetic. Với retention, xem dữ liệu khớp filter và mức chồng lấn thay vì cộng tỷ lệ một cách cơ học.

Ghi rõ phần nào là giả định, ví dụ traffic ổn định hoặc chưa tính retry. Dự toán volume cần tách khỏi dự toán tiền khi chưa xác nhận hợp đồng.

### Bước 3: áp dụng theo phạm vi có thể kiểm tra

Thay đổi trên application, nhóm tests hoặc môi trường đã chọn theo quy trình của đội. Lưu cấu hình trước và sau, owner, lý do và mốc hiệu lực. Với mobile, theo dõi adoption của phiên bản; không kỳ vọng mọi người dùng đổi cấu hình cùng lúc.

Nếu phải thay nhiều yếu tố cùng nhau, ghi từng tác động dự kiến. Ví dụ tăng RUM sampling khi migration nhưng giảm replay rate để giữ số replay kỳ vọng; đây là hai thay đổi có quan hệ cần được giải thích trong cùng hồ sơ.

### Bước 4: kiểm tra cả volume lẫn bằng chứng vận hành

Sau thay đổi, đối chiếu:

- Usage thực tế với mức dự kiến, trên cửa sổ đủ dữ liệu và traffic tương đương.
- Tỷ lệ sessions lỗi hoặc chậm có chi tiết hữu ích để mở điều tra.
- Replay có ghi đúng luồng và thời điểm cần thiết hay không.
- Synthetic executions có đúng lịch, locations và scope CI dự kiến hay không.
- Retries, cảnh báo và khả năng phát hiện có còn đáp ứng mục tiêu hay không.
- Các sản phẩm được kết nối như APM có thay đổi ngoài kế hoạch hay không.

Một thao tác giảm volume chỉ đạt khi giảm đúng chiều đã chọn và vẫn bảo vệ câu hỏi quan sát. Nếu không, điều chỉnh lại phạm vi hoặc khôi phục cấu hình trước theo kế hoạch đã chuẩn bị.

### Bước 5: duy trì inventory và thời hạn

Tests hoặc retention tăng tạm cho rollout cần có ngày xem lại. Môi trường bị gỡ cần được kiểm tra các lịch và trigger còn sót. Các test không rõ owner cần được đưa về đội quản trị để xác nhận mục đích trước khi tiếp tục mở rộng.

Synthetic Default Settings cho phép đặt mặc định về locations, browsers/devices, frequency và retries. Có thể yêu cầu nhập các usage attribution tags khi tạo hoặc sửa test. [Tài liệu Synthetic Testing and Monitoring Settings](https://docs.datadoghq.com/synthetics/platform/settings/).

Dùng mặc định để tạo điểm bắt đầu có chủ đích, đồng thời cho phép ngoại lệ có lý do. Khi rà soát định kỳ, ưu tiên tests hoặc applications tạo phần tăng lớn thay vì áp một mức giảm giống nhau cho mọi nguồn.

## 11. Bài thực hành

### 11.1. Tính trước volume

Dùng các giả định sau, chưa xét điều kiện ghi và retention:

- 2 000 000 sessions đủ điều kiện mỗi ngày.
- `sessionSampleRate = 25%`, `sessionReplaySampleRate = 8%`.
- 6 browser tests chạy 24 giờ, 10 phút/lần, 2 locations, 1 cấu hình browser/device.
- CI có 30 batches/ngày, mỗi batch chọn 12 tests với một cấu hình cho mỗi test.

Kết quả kỳ vọng:

```text
RUM sessions được chọn = 2 000 000 × 0,25 = 500 000/ngày
Replay sessions được chọn = 500 000 × 0,08 = 40 000/ngày

Synthetic executions theo lịch:
6 × (24 × 60 / 10) × 2 × 1 = 1 728/ngày

CI executions cơ sở:
30 × 12 = 360/ngày
```

Nếu tăng RUM sampling lên 50% mà muốn giữ kỳ vọng 40 000 replay sessions, replay rate tương ứng là 4%. Nếu đổi tất cả browser tests sang 5 phút/lần với 2 cấu hình và giữ 2 locations, executions theo lịch thành 6 912/ngày, gấp 4 lần trước đó.

Các phép tính này chưa bao gồm retries và chưa xác định billable units hoặc chi phí. Khi thực hành với tài khoản thật, đối chiếu lại bằng usage và Results Explorer.

### 11.2. Thiết kế một thay đổi có bằng chứng

Chọn một application hoặc một nhóm Synthetic tests, chỉ lập đề xuất nếu chưa có quyền thay đổi môi trường. Ghi kết quả theo mẫu:

```text
Phạm vi và owner:
Câu hỏi quan sát phải được giữ:
Mô hình RUM / loại Synthetic tests:
Cấu hình hiện tại và cấu hình đề xuất:
Volume nền và giả định traffic:
Volume dự kiến sau thay đổi:
Ảnh hưởng tới replay, retention, tracing hoặc ma trận test:
Đơn vị usage và nguồn đo:
Bằng chứng kiểm tra sau thay đổi:
Điều kiện cần điều chỉnh lại:
Thời điểm xem lại ngoại lệ hoặc cấu hình tạm:
```

Một đề xuất tốt có thể giải thích riêng từng phép nhân, phân biệt ingestion với retention và nêu được bằng chứng nào sẽ còn đủ để điều tra. Người tiếp nhận phải biết vì sao mức volume mới phù hợp với ứng dụng, không chỉ thấy một con số thấp hơn trên dashboard.