# Khởi tạo Browser RUM SDK và chọn client token đúng phạm vi

Browser Real User Monitoring (RUM) thu dữ liệu trải nghiệm từ trình duyệt: lượt xem, tài nguyên, lỗi và các hoạt động được cấu hình. Để dữ liệu tới đúng nơi và có ý nghĩa vận hành, cần chọn đúng RUM application, client token, Datadog site và định danh môi trường trước khi gọi SDK.

Bài học thuộc chương **RUM và Session Replay**, hướng dẫn khởi tạo Browser RUM SDK trong ứng dụng web, phân biệt các loại credential và nghiệm thu trên staging. Session Replay được xem là một phần cấu hình riêng cần mở có chủ đích. Các ID, token, URL, tỷ lệ và tên ứng dụng trong bài là placeholder hoặc ví dụ lab; không phải credential thật và không có thao tác triển khai nào được thực hiện ở đây.

## 1. Vẽ đúng đường đi của dữ liệu

```mermaid
flowchart LR
    A[Ứng dụng web trong browser] --> B[Browser RUM SDK]
    B -->|Client token và application ID| C[Intake tại Datadog site đã chọn]
    C --> D[RUM application trong đúng organization]
    A --> E[Backend ứng dụng]
    E --> F[APM nếu được instrument]
```

SDK chạy ở phía người dùng cuối, nên cấu hình đã đóng gói hoặc tải về trình duyệt có thể được xem bằng công cụ browser. Client token được dùng cho luồng gửi dữ liệu từ loại client ấy; nó có vai trò khác API key hoặc application key dùng ở môi trường tin cậy.

Backend không tự có trace chỉ vì frontend bật RUM. Replay cũng không tự là bản sao đầy đủ mọi hoạt động browser. Khởi tạo RUM là nền để thu dữ liệu đúng phạm vi; các liên kết và tính năng bổ sung cần được cấu hình, kiểm tra riêng.

## 2. Phân biệt các giá trị dễ bị nhầm

| Giá trị | Vai trò | Điều cần tránh |
| --- | --- | --- |
| `clientToken` | Cho client gửi telemetry tới Datadog theo cơ chế hỗ trợ | Thay bằng API/application key |
| `applicationId` | Chọn RUM application nhận dữ liệu | Dùng ID từ ứng dụng hoặc organization khác |
| `site` | Chọn Datadog site/intake phù hợp | Suy site từ nơi người dùng truy cập web |
| `service` | Định danh frontend service | Tên đổi ngẫu nhiên theo mỗi browser |
| `env` | Phân biệt staging/production và môi trường khác | Coi tag là ranh giới bảo mật |
| `version` | Nhận diện bản phát hành frontend | Dùng cùng giá trị cho mọi release |

Datadog yêu cầu client token cho các ứng dụng hướng người dùng cuối; API key không được dùng để gửi từ browser vì sẽ bị lộ ở client. Client token thuộc organization và được quản lý ở phần Client Tokens. [Datadog: API, application keys và client tokens](https://docs.datadoghq.com/account_management/api-app-keys/#client-tokens).

`applicationId` là định danh, không phải mật khẩu. Việc đổi tên biến môi trường thành “secret” không làm một giá trị đã có trong bundle trở nên bí mật với người tải ứng dụng.

## 3. Chọn phạm vi quản lý client token

Chọn token theo đúng organization và quy trình quản lý của ứng dụng. Có thể tách token theo ứng dụng hoặc môi trường để dễ biết chủ sở hữu, theo dõi việc dùng và thu hồi có kiểm soát. Đây là lựa chọn quản trị, không tự chứng minh token chỉ gửi được từ đúng một domain hoặc chỉ dùng được cho một `env`.

Ví dụ danh mục tự thiết kế:

```text
Tên quản lý: checkout-web-staging-rum
Owner: frontend-platform
Datadog organization/site: đã xác nhận
RUM application: checkout-web-staging
Nơi cấu hình được phân phối: staging frontend
Ứng dụng khác có dùng token này không: đã kiểm tra
Cách thay token và quan sát sau thay đổi: đã ghi
```

Tên token hữu ích cho người vận hành nhưng không phải policy engine. Không suy một token có chữ “production” sẽ bị SDK từ chối nếu ai đó đặt `env:staging`.

Nếu cần ranh giới dữ liệu hoặc quyền xem chặt hơn, thiết kế theo khả năng tổ chức, sản phẩm và quyền được hỗ trợ, rồi kiểm chứng thực tế. Không dùng tag do client gửi làm bằng chứng authorization hoặc thay thế chính sách truy cập dữ liệu.

## 4. Xác nhận RUM application và site trước khi copy snippet

Mở đúng organization/site, chọn RUM application web tương ứng rồi lấy cấu hình từ nơi quản lý setup. Nếu staging dùng application riêng, xác nhận cả ID và token; nếu dùng chung application với env khác, ghi rõ chủ ý và cách lọc.

Datadog sites độc lập với nhau. Ví dụ US1 dùng tham số `datadoghq.com`, EU1 dùng `datadoghq.eu`; site cần theo organization chứa RUM application, không theo vị trí địa lý của người dùng hay hostname website. [Datadog: Getting Started with Datadog Sites](https://docs.datadoghq.com/getting_started/site/).

Không thêm `https://app.` vào `site` chỉ vì đó là URL UI. Dùng đúng site parameter trong hướng dẫn; application ID và client token phải được kiểm tra cùng site/organization.

Một website phục vụ người dùng nhiều quốc gia không tự cần thay site theo từng request. Việc lưu/thu dữ liệu ở site nào là quyết định cấu hình của tổ chức, không phải một lựa chọn suy từ IP client trong đoạn init mẫu.

## 5. Chọn cách đưa SDK vào browser

Browser SDK có thể được đưa vào ứng dụng qua package manager hoặc snippet CDN theo hướng dẫn Datadog. Chọn một đường chính và kiểm soát phiên bản. Không cài package rồi đồng thời gắn tag CDN cho cùng ứng dụng mà không có thiết kế rõ.

Với ứng dụng có bundler, package `@datadog/browser-rum` thường giúp quản lý dependency và bootstrap cùng code. Ví dụ lệnh chuẩn bị trong repository ứng dụng:

```bash
npm install @datadog/browser-rum
```

Lệnh chỉ là ví dụ, không được thực thi trong bài. Chọn phiên bản tương thích, giữ lockfile và kiểm tra upgrade thay vì coi một lệnh không chỉ định version là hợp đồng triển khai lâu dài.

Với CDN async, cần khởi tạo qua cơ chế ready mà snippet cung cấp; CDN sync có đặc tính tải khác. Khởi tạo muộn có thể bỏ lỡ một phần hoạt động đầu trang, nên cân nhắc yêu cầu đo cùng consent và hiệu năng. [Datadog: Browser Monitoring Client-Side Setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/setup/client/).

Không tự sao chép snippet dành cho mobile, Electron hoặc server-side injection rồi coi là cấu hình Browser SDK thông thường. Các môi trường có vòng đời và option khác nhau.

## 6. Một cấu hình staging dễ nghiệm thu

Ví dụ dưới đây dành cho bootstrap chạy ở browser của một ứng dụng lab với SDK hiện hành có các option tương ứng. Thay placeholder bằng bộ giá trị được xác nhận, không dùng nguyên chúng để deploy.

```javascript
import { datadogRum } from '@datadog/browser-rum';

datadogRum.init({
  applicationId: '<RUM_APPLICATION_ID_CUA_STAGING>',
  clientToken: '<CLIENT_TOKEN_CUA_ORGANIZATION>',
  site: 'datadoghq.com', // Ví dụ US1; thay theo site thực.

  service: 'checkout-web',
  env: 'staging',
  version: '2026.11.29.1',

  trackingConsent: 'not-granted',
  sessionSampleRate: 100,
  sessionReplaySampleRate: 0,
  defaultPrivacyLevel: 'mask',

  trackResources: true,
  trackLongTasks: true,
  trackUserInteractions: false,
  trackAnonymousUser: false,
});
```

Ví dụ ưu tiên nghiệm thu RUM cơ bản trên dữ liệu giả: thu resource/long task phù hợp, chưa tự thu click actions, chưa ghi Replay và chưa bật theo dõi anonymous user dài hạn. Không coi những lựa chọn này là cấu hình chuẩn bắt buộc cho mọi website.

Danh sách option, kiểu và giá trị mặc định phụ thuộc SDK. Đối chiếu API reference của phiên bản cài trong ứng dụng trước khi áp dụng; một option có trong tài liệu phiên bản mới chưa chắc đã được bản cũ hỗ trợ. [Datadog: RumInitConfiguration](https://datadoghq.dev/browser-sdk/interfaces/_datadog_browser-rum.RumInitConfiguration.html).

`sessionSampleRate:100` chỉ phục vụ lab nhỏ để dễ xác minh sau khi có consent phù hợp. Production cần tỷ lệ, ngân sách và độ bao phủ riêng.

## 7. Consent phải đến từ quyết định thực của ứng dụng

Trong ví dụ, trạng thái ban đầu là `not-granted`. Sau khi cơ chế quản lý consent của ứng dụng cung cấp quyết định cho phép, có thể cập nhật:

```javascript
// Chỉ gọi từ quyết định consent thực đã được ứng dụng xác nhận.
datadogRum.setTrackingConsent('granted');

// Khi quyết định thay đổi sang không cho phép theo dõi:
datadogRum.setTrackingConsent('not-granted');
```

Hai lệnh là ví dụ cho hai trạng thái ở hai thời điểm, không phải đoạn phải chạy liên tiếp. Không tự đặt timer chuyển sang granted chỉ vì đã đợi đủ lâu hoặc người dùng chưa chọn.

Datadog SDK nhận consent ở init hoặc qua `setTrackingConsent()`. Trạng thái này không tự được lưu/đồng bộ qua mọi lần tải trang và tab theo quyết định của ứng dụng; cần cung cấp lại đúng trạng thái trong vòng đời tương ứng. [Datadog: User tracking consent](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/advanced_configuration/#user-tracking-consent).

RUM không phải công cụ tự quyết định chính sách consent của website. Nối nó vào cơ chế đã có, thử cả cấp và rút quyết định, và ghi rõ ảnh hưởng tới dữ liệu nhận được. Không thấy event trước khi granted có thể là hành vi dự kiến, không phải lỗi token.

## 8. Khởi tạo một lần tại client bootstrap

Đặt init ở một điểm có ownership rõ: entry browser hoặc module observability được gọi một lần. Tránh đặt trực tiếp trong render của component có thể chạy nhiều lần, router hook cho mỗi route hoặc nhiều tag manager rule trùng nhau.

Với server-side rendering, giữ init ở client boundary phù hợp framework. Không chạy SDK bootstrap như một tác vụ backend cho mỗi HTTP request, không dựa vào `window` ở server và không đưa API/application key từ server vào cấu hình public.

Một guard của ứng dụng có thể giúp tránh gọi lặp trong cùng module, nhưng không tự xử lý mọi trường hợp hot reload, micro frontend hoặc hai bản SDK cùng được tải. Kiểm tra thực tế source của package/CDN/tag manager và thông báo console.

Không dùng option im lặng khi multiple init để che ownership chưa rõ. Nếu dữ liệu trùng hoặc cấu hình đầu tiên thắng, cần biết ai gọi init trước. Kết quả nghiệm thu phải xác nhận cấu hình có hiệu lực, không chỉ code mới nhất trong repository.

## 9. Runtime config và build config cần nhất quán

Có thể cấp `applicationId`, `clientToken`, `site`, env/service/version từ build hoặc runtime config mà browser đọc được. Cả hai cách đều cần validation và mapping môi trường rõ.

Một bảng quản lý ví dụ:

| Bản web | RUM application | `env` | Version |
| --- | --- | --- | --- |
| Staging | ID staging đã xác nhận | staging | Release đang thử |
| Production | ID production theo thiết kế | production | Release thực phục vụ |
| Preview/lab | Không thu hoặc application thử riêng | preview/lab | Build tương ứng |

Nếu build production được dùng lại cho staging, các giá trị nhúng lúc build có thể không đổi theo hostname. Nếu runtime config được cache, bản cũ có thể tiếp tục gửi theo token/application cũ.

Không đọc env theo chuỗi URL mơ hồ rồi tự chọn ID tùy ý. Có thể dùng hostname gate để kiểm soát nơi bootstrap của ứng dụng chạy trong phạm vi quản lý, nhưng gate ở client không phải cơ chế bảo mật token hoặc chặn mọi bên gửi dữ liệu.

Ghi kiểm tra khi thiếu/sai config: bỏ khởi tạo và báo diagnostic phù hợp có thể tốt hơn việc tự fallback sang production. Không in credential thật vào error message.

## 10. RUM sampling và Replay sampling không cùng mẫu số

`sessionSampleRate` kiểm soát phần session RUM được chọn. `sessionReplaySampleRate` áp dụng trong các session đã được lấy mẫu RUM theo cơ chế SDK. Đặt hai tỷ lệ rõ ràng giúp kiểm soát dữ liệu và chi phí. [Datadog: Browser sampling](https://docs.datadoghq.com/real_user_monitoring/guide/sampling-browser-plans/).

Ví dụ lý tưởng hóa: 10.000 session đủ điều kiện, RUM sample 20% và Replay sample 10% trong phần đó, kỳ vọng khoảng 2.000 session RUM và khoảng 200 session có khả năng được chọn Replay. Đây là kỳ vọng thống kê, không cam kết đúng từng cửa sổ; recording thực tế còn phụ thuộc consent, SDK và điều kiện hoạt động.

Không gọi hai lần init để đổi một session từ staging sang production hoặc để ép browser được sample. Quy tắc session và cấu hình phải theo API hỗ trợ. Khi kiểm tra tỷ lệ, đọc đủ số mẫu và không suy từ một vài lượt reload.

Sample rate của RUM khác trace sampling phía backend. Bật RUM 100% không bảo đảm có đủ mọi APM trace, và đặt Replay 0 không đồng nghĩa tất cả dữ liệu RUM đều bị tắt.

## 11. Bật Replay là một quyết định riêng

Trong cấu hình lab, `sessionReplaySampleRate:0` giữ Replay ngoài phạm vi nghiệm thu đầu. Khi cần mở, chọn tỷ lệ rõ và xem lại privacy, trang được phép, nội dung DOM và hành vi của phiên bản SDK.

Các SDK hiện hành có thể tự bắt đầu ghi với session đủ điều kiện theo cấu hình; không mặc định mọi phiên bản vẫn cần gọi `startSessionReplayRecording()` thủ công. Nếu cần bắt đầu thủ công, dùng option/API được hướng dẫn cho phiên bản đang cài. [Datadog: Browser SDK upgrade guide](https://docs.datadoghq.com/real_user_monitoring/guide/browser-sdk-upgrade/).

Một cấu hình RUM gửi view/error thành công chưa chứng minh Replay đã chạy hoặc mask đúng. Cần một phép nghiệm thu riêng trên dữ liệu giả trước khi mở phạm vi lớn hơn.

Không bật sample Replay 100% production chỉ để kiểm tra vì một session chưa xuất hiện. Trước tiên kiểm tra đúng application, consent, tỷ lệ, điều kiện recording, CSP/network và khả năng tương thích.

## 12. Privacy masking không thay việc kiểm soát mọi field

`defaultPrivacyLevel:'mask'` điều khiển mức riêng tư của Replay theo cơ chế hỗ trợ; Datadog cung cấp các mức và override cho phần tử phù hợp. Dữ liệu đã mask ở SDK không được gửi dưới dạng gốc cho phần được mask đó. [Datadog: Session Replay Privacy Options](https://docs.datadoghq.com/session_replay/browser/privacy_options/).

Không suy tùy chọn này che mọi URL, action name, error message, user context hoặc custom field của RUM. Nếu app đưa token vào query string hoặc log lỗi có nội dung form, phải xử lý đúng nguồn dữ liệu ấy.

Dùng dữ liệu giả để kiểm tra URL, view name, resources, error, action và Replay nếu bật. Giữ tên action ổn định, không lấy nguyên văn dữ liệu cá nhân làm tên. Không thêm `allow` toàn trang chỉ để replay dễ xem hơn mà chưa đánh giá nội dung.

Việc trình duyệt nhìn thấy client token là thiết kế của loại token; dữ liệu khách hàng trong telemetry lại là vấn đề khác cần giới hạn. Đừng dùng hai việc này thay cho nhau khi đánh giá cấu hình.

## 13. Chọn phạm vi thu theo nhu cầu vận hành

Bắt đầu với một vài hành trình và câu hỏi: trang chậm ở đâu, lỗi JavaScript nào ảnh hưởng checkout, resource backend nào chậm? Sau đó chọn tính năng và lượng dữ liệu đủ để trả lời.

`trackResources`, long tasks, user interactions, custom actions và global/user context có nguồn dữ liệu khác nhau. Khi mở thêm, ghi lý do, field dự kiến và cách xác minh. Không thu toàn bộ header, body hoặc user profile chỉ vì SDK có option tương ứng.

Nếu dùng `beforeSend` hoặc công cụ lọc/redact, xem danh sách field có thể chỉnh và loại event được phép loại bỏ của đúng SDK. Không xem một callback chung như bảo đảm mọi dữ liệu hoặc Replay đều đi qua cùng một đường lọc.

Giữ cấu hình rõ hơn mặc định ngầm ở những lựa chọn quan trọng như sample và Replay. Sau nâng major version, kiểm tra migration notes để biết dữ liệu có thể tăng, giảm hoặc đổi hành vi.

## 14. `allowedTracingUrls` không giới hạn client token

Khi muốn nối resource Fetch/XHR tới APM backend, `allowedTracingUrls` chọn các URL first-party được chèn context tracing theo cấu hình. Nó không phải danh sách website được phép dùng client token và không đổi nơi RUM gửi intake.

Chỉ đưa các backend mà tổ chức kiểm soát/phối hợp, cùng CORS và tracing hỗ trợ. Không dùng biểu thức khớp mọi URL để gửi tracing headers tới mọi bên thứ ba. Backend vẫn phải có APM và nhận propagation tương thích. [Datadog: Connect RUM and Traces](https://docs.datadoghq.com/real_user_monitoring/connect_rum_and_traces/).

Một resource RUM có thể được thu dù không nối APM. Ngược lại, bật propagation nhưng backend không có trace được giữ thì link có thể thiếu. Nghiệm thu từng request mẫu thay vì coi một cờ init đã hoàn thành liên kết.

Bài khởi tạo này có thể giữ APM correlation ở bước sau. Đừng thêm nhiều thay đổi CORS/headers cùng lúc với sửa token nếu chưa tách được lỗi intake và lỗi tracing.

## 15. CSP, network và browser policy là một lớp khác

Browser phải tải được SDK/chunk cần thiết và gửi được dữ liệu tới intake phù hợp site. CSP, proxy doanh nghiệp, extension chặn thu thập hoặc network policy có thể làm SDK không tải/gửi dù ID/token đúng.

Kiểm tra console và network request của browser thử. Phân biệt lỗi tải JavaScript, lỗi CSP, request bị chặn, lỗi response từ intake và không có request vì consent/sample. Không dùng “không thấy dữ liệu” để kết luận ngay token sai.

Với CSP, dùng danh sách endpoint/script/worker tương ứng phiên bản SDK, site và cách cài. Không thêm wildcard rộng cho mọi domain hoặc tắt CSP để nghiệm thu nhanh. SDK upgrade có thể đổi endpoint/chunk cần được phép; kiểm tra hướng dẫn hiện hành.

CORS khi gọi backend và egress tới Datadog là hai đường khác. Mở CORS API không sửa mọi lỗi intake, và đổi client token không sửa response backend thiếu header cho tracing.

## 16. Session, cookie và nhiều tab cần nghiệm thu riêng

Một session không nhất thiết bằng một page load hoặc một người duy nhất. Browser policy, tab, consent, cookie/storage và các option SDK ảnh hưởng vòng đời. Không dùng RUM session ID làm danh tính xác thực của người dùng.

Nếu website đi qua nhiều subdomain hoặc trang nhúng, xác định yêu cầu session continuity rồi chọn cấu hình hỗ trợ. Một lựa chọn chia sẻ session rộng có thể vượt phạm vi mong muốn của từng ứng dụng; một cookie bị browser chặn cũng có thể làm số session khác kỳ vọng.

Nghiệm thu trên browser đại diện và chế độ mà người dùng thật sử dụng. Một extension chặn telemetry trong máy phát triển không chứng minh production sẽ thiếu dữ liệu tương tự; ngược lại một browser sạch không phủ hết các điều kiện thực tế.

Nếu set user context, dùng ID được phép và chỉ field cần thiết. Xóa/cập nhật theo logout hoặc đổi người dùng theo API phù hợp; không để người dùng sau thừa hưởng context người trước trên máy dùng chung.

## 17. Nghiệm thu từ browser tới RUM application

Một phép kiểm tra có thứ tự:

1. Xác nhận bản web/hostname, build version và cấu hình runtime đang phục vụ.
2. Kiểm tra chỉ một đường SDK init có hiệu lực.
3. Xác nhận consent/sample của session thử theo mục tiêu lab.
4. Dùng console/network để xem SDK có tải/gửi hay gặp lỗi cụ thể.
5. Mở đúng Datadog organization/site/application và khoảng thời gian.
6. Tìm view/resource/error thử, kiểm tra env/service/version và URL đã giảm dữ liệu.
7. Nếu Replay được bật trong bài thử riêng, xác nhận recording và mask bằng dữ liệu giả.

HTTP thành công từ intake là bằng chứng về đường gửi, chưa đủ chứng minh metadata và dữ liệu đúng hợp đồng. Một event xuất hiện trong application khác cũng không phải nghiệm thu thành công.

Ghi link và timestamp thay vì đưa token thật vào ảnh chụp/ticket. Dùng một dấu hiệu lab không nhạy cảm để nhận diện release, không thêm thông tin riêng tư vào URL chỉ để dễ tìm.

## 18. Bảng chẩn đoán những lỗi thường gặp

| Triệu chứng | Kiểm tra trước | Tránh làm |
| --- | --- | --- |
| Không có request intake | Consent, sample, SDK tải/khởi tạo và browser blocking | Đổi token ngẫu nhiên |
| Intake trả lỗi | Site, token/application, response và config hiệu lực | Dùng API key thay token |
| Dữ liệu tới nhầm app/env | Build/runtime mapping, cache, ID và tags | Chỉ sửa filter UI rồi bỏ qua nguồn |
| Event bị trùng hoặc cấu hình không như mới | NPM/CDN/tag manager và multiple init | Che toàn bộ diagnostic |
| RUM có nhưng Replay không có | Replay sample/recording/CSP/consent | Bật toàn production để thử |
| RUM resource không có APM link | allowedTracingUrls, backend tracing/CORS và sampling | Coi token là quyền tracing backend |
| Consent rút nhưng tab mới còn thu | Cách app lưu/cấp lại quyết định giữa page/tab | Giả định SDK tự đồng bộ mọi nơi |

Mỗi lần thay một yếu tố có giả thuyết rõ rồi nghiệm thu lại. Nếu đồng thời đổi site, token, SDK, CSP và sampling, có thể thấy dữ liệu nhưng không biết cấu hình nào đã sai trước đó.

Không đọc được dữ liệu trên UI cũng có thể do quyền hoặc khoảng thời gian, không chỉ do browser. Kiểm tra nguồn gửi và nơi tìm độc lập trước khi mở rộng credential.

## 19. Thay token có kế hoạch

Client token thuộc mã/config chạy trên browser nên phiên bản cũ có thể còn tồn tại trong cache hoặc tab đang mở. Khi thay token, xác định ứng dụng nào đang dùng, cách phân phối bản mới và thời điểm dự kiến nguồn cũ dừng.

Một quy trình quản lý hợp lý là cấp giá trị thay thế đúng organization, cập nhật cấu hình ứng dụng, phát hành thử có hạn mức, xác minh dữ liệu đúng app/site và theo dõi các bản còn dùng token cũ. Sau đó mới thu hồi theo kế hoạch của nhóm khi đủ bằng chứng và thẩm quyền.

Nếu token bị dùng chung, thu hồi có thể làm nhiều ứng dụng ngừng gửi. Đây là lý do danh mục owner/phạm vi dùng quan trọng hơn tên token đẹp. Đừng xóa token cũ chỉ vì một tab thử đã gửi bằng token mới.

Việc thu hồi token không sửa telemetry đã gửi sai application/env trong quá khứ. Đánh giá dữ liệu bị ảnh hưởng và cách lọc/xử lý riêng theo khả năng sản phẩm cùng quyền được giao.

## 20. Phát hành production theo cấu hình được review

Chuyển từ lab sang production cần một bảng cấu hình cuối có thể kiểm tra: application/site/token reference, service/env/version, consent wiring, loại event, sampling, Replay/privacy, CSP và owner. Không mang nguyên sample 100 của lab sang production theo quán tính.

Triển khai theo phạm vi phù hợp và quan sát cả trải nghiệm website lẫn dữ liệu thu. SDK là dependency của frontend: lỗi bootstrap, CSP hoặc bundle cũng cần được kiểm tra như thay đổi phần mềm khác.

Giữ khả năng tắt thu hoặc quay về cấu hình trước bằng cơ chế phát hành mà tổ chức quản lý. Không dùng sự vắng mặt event làm bằng chứng rollout tốt nếu collector/browser config chưa được nghiệm thu.

Sau nâng SDK, đổi framework bootstrap, chuyển CDN/package hoặc đổi consent manager, chạy lại phép kiểm tra quan trọng. Scope đúng hôm nay không tự bảo đảm một bản bundle cũ/new build ngày sau giữ đúng mapping.

## 21. Thực hành với ứng dụng web lab

Chuẩn bị RUM application thử, client token đúng organization/site và website chỉ có dữ liệu giả. Không cần API/application key ở browser. Mọi thao tác cài, cấu hình hoặc gửi dữ liệu thật chỉ làm trong repository/môi trường được phép.

### Bước 1: Lập bảng mapping

Ghi website, RUM app ID, site parameter, token owner/reference, env/service/version và cách cấp config. Xác nhận không có backend key trong biến public hoặc bundle.

### Bước 2: Cài một đường SDK

Chọn package hoặc CDN theo app. Đặt init ở client bootstrap, Replay 0 và consent theo cơ chế thử. Giữ phiên bản dependency có thể tái hiện.

### Bước 3: Thử consent và đường gửi

Trong trạng thái không cho phép, xác minh hành vi thu theo SDK. Cấp quyết định thực trong lab rồi mở một view, tải resource và tạo một lỗi thử không nhạy cảm nếu đã chuẩn bị. Ghi thời gian và version.

### Bước 4: Kiểm tra dữ liệu trong Datadog

Tìm đúng application/site/env. So URL, resource, error và metadata với hợp đồng. Ghi các nguồn chưa thấy và nguyên nhân chưa xác nhận; không đổi token trước khi đọc diagnostic.

### Bước 5: Thử một thay đổi phạm vi

Dùng mapping staging khác hoặc bản version mới theo thiết kế lab. Xác nhận dữ liệu đi đúng đích và không cần gọi init nhiều lần trong cùng page. Không gửi thử production chỉ để kiểm token.

### Bước 6: Kết thúc

Dừng nguồn thử, thu hồi debug/custom context không cần và giữ cấu hình cuối để review. Nếu có thử Replay riêng, kiểm mask trên dữ liệu giả và quay tỷ lệ về mức được thống nhất. Không xóa token dùng chung để dọn lab khi chưa kiểm tra dependency.

## 22. Mẫu bàn giao khởi tạo Browser RUM

```text
Ứng dụng:
  Website/hostname, frontend service, framework và client bootstrap:
  SDK version, NPM/CDN và nơi quản lý dependency:

Đích dữ liệu:
  Datadog organization/site và site parameter:
  RUM application ID/name:
  Client token owner/reference và ứng dụng khác đang dùng:

Phạm vi:
  Env/version mapping ở build hoặc runtime:
  Consent nguồn, cấp/rút và page/tab reload:
  Session sample, Replay sample và privacy:
  Event types, context/URL/action dữ liệu được phép:

Đường gửi và liên kết:
  CSP/network, browser policy và diagnostic:
  APM allowedTracingUrls nếu thuộc phạm vi riêng:

Nghiệm thu:
  Một lần init, event thử, timestamp và application đúng:
  Metadata, dữ liệu nhạy cảm, phần chưa xác minh:

Vận hành:
  Owner, ngân sách, rotation và cách tắt/thu hồi cấu hình:
```

Khởi tạo đúng nghĩa là browser dùng đúng loại token, gửi tới đúng application/site và có phạm vi dữ liệu được lựa chọn rõ. Env/service/version giúp đọc dữ liệu; consent, sampling và privacy quyết định phần nào được thu. Khi những phần đó được nghiệm thu độc lập, RUM có nền tảng đủ tin cậy để tiếp tục nối với backend và mở Session Replay theo nhu cầu.
