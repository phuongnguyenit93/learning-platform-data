# Theo dõi Core Web Vitals và hiệu năng điều hướng

Một trang có thể tải HTML nhanh nhưng nội dung chính xuất hiện muộn. Một màn hình đã hiển thị vẫn có thể phản hồi chậm khi người dùng bấm nút, hoặc bị xê dịch bố cục làm thao tác sai. Theo dõi hiệu năng frontend cần tách tải nội dung, phản hồi tương tác, ổn định hiển thị và thời điểm màn hình thực sự sẵn sàng.

Bài học thuộc chương **RUM và Session Replay**, sử dụng Datadog Browser RUM để đọc Core Web Vitals và hiệu năng điều hướng trên website, gồm tải trang đầu và chuyển route của SPA. Các tên view, phiên bản và số liệu trong bài là ví dụ tự dựng. Những đoạn code minh họa chỉ dùng trong ứng dụng lab có dữ liệu giả và SDK tương thích; không có thay đổi website thật được thực hiện ở đây.

## 1. Ba Core Web Vitals đo ba khía cạnh

Bộ Core Web Vitals hiện hành gồm LCP, INP và CLS. Mục tiêu thường được đánh giá ở p75 của page loads, tách mobile và desktop, thay vì chỉ nhìn trung bình toàn bộ. [web.dev: Web Vitals](https://web.dev/articles/vitals).

| Chỉ số | Khía cạnh | Mức tốt | Cần cải thiện | Kém |
| --- | --- | --- | --- | --- |
| LCP | Nội dung chính xuất hiện | ≤2,5 giây | >2,5 đến 4 giây | >4 giây |
| INP | Phản hồi tương tác | ≤200ms | >200 đến 500ms | >500ms |
| CLS | Ổn định bố cục | ≤0,1 | >0,1 đến 0,25 | >0,25 |

Các ngưỡng là hướng dẫn trải nghiệm phổ biến, không thay mục tiêu nghiệp vụ riêng. Để đánh giá đạt Core Web Vitals, cần xem các chỉ số liên quan cùng định nghĩa và dữ liệu đủ điều kiện; không lấy một chỉ số tốt bù cho chỉ số còn lại kém. [web.dev: Core Web Vitals thresholds](https://web.dev/articles/defining-core-web-vitals-thresholds).

Một trang tốt về ba chỉ số ấy vẫn có thể có lỗi thanh toán hoặc dữ liệu sai. Giữ tỷ lệ hoàn tất, errors và những hành trình quan trọng trong cùng hệ quan sát.

## 2. LCP không phải mọi nội dung đã tải xong

Largest Contentful Paint đo thời điểm phần nội dung đủ điều kiện lớn nhất trong viewport được render theo định nghĩa browser. Nó hướng tới cảm nhận nội dung chính đã xuất hiện, khác thời điểm tài nguyên cuối cùng tải xong hoặc backend trả byte đầu. [web.dev: Largest Contentful Paint](https://web.dev/articles/lcp).

Ví dụ trang sản phẩm có hero image lớn. HTML và tiêu đề xuất hiện sớm nhưng ảnh được phát hiện/tải muộn, nên LCP vẫn cao. Nếu phần tử lớn nhất là đoạn text, hướng điều tra có thể khác trang mà phần tử ấy là ảnh.

Khi LCP xấu, xác nhận phần tử được ghi nhận và nhóm page view. Không bắt đầu bằng “nén mọi ảnh” khi chưa biết ảnh nào liên quan. Một banner hoặc overlay có thể là nội dung lớn nhất theo phép đo, trong khi nhóm sản phẩm cần xem lại cả cấu trúc UI.

LCP là một mốc trải nghiệm, không chứng minh màn hình đã có dữ liệu cần thiết để thao tác. Một skeleton lớn hoặc một trang thiếu nút nghiệp vụ vẫn cần chỉ số sẵn sàng và kiểm tra tính đúng riêng.

## 3. INP không phải thời gian hoàn tất mọi tác vụ sau click

Interaction to Next Paint đánh giá độ phản hồi của các tương tác đủ điều kiện theo Event Timing, nhằm phản ánh mức browser trì hoãn phản hồi hình ảnh tiếp theo. Nó quan sát các tương tác trong vòng đời liên quan và chọn giá trị đại diện theo thuật toán, không đơn giản là trung bình mọi click. [web.dev: Interaction to Next Paint](https://web.dev/articles/inp).

Người dùng bấm “Tìm kiếm”, UI có thể phản hồi nhanh bằng trạng thái loading nhưng kết quả mạng về sau hai giây. INP có thể tốt trong khi thời gian có kết quả vẫn dài. Ngược lại, API trả nhanh nhưng main thread bị khóa khiến nút trông không đáp ứng.

Phân biệt ba câu hỏi: browser có phản hồi ngay không, tác vụ bất đồng bộ hoàn tất bao lâu và kết quả nghiệp vụ có thành công không. Cần ba loại bằng chứng tương ứng, không dùng INP thay tất cả.

Một view không có tương tác đủ điều kiện có thể không có INP. Thiếu giá trị không được đổi thành 0ms để làm cohort có vẻ nhanh hơn.

## 4. CLS là điểm số, không phải thời gian

Cumulative Layout Shift phản ánh các dịch chuyển bố cục bất ngờ theo cách tổng hợp session window của metric, không phải tổng mọi lần DOM thay đổi từ đầu tới cuối. Nó không có đơn vị giây hay mili giây. [web.dev: Cumulative Layout Shift](https://web.dev/articles/cls).

Một ảnh chưa dành sẵn chỗ, font đổi kích thước hoặc widget chèn nội dung phía trên có thể làm phần đang đọc dịch chuyển. Người dùng có thể bấm nhầm dù tài nguyên tải nhanh.

Khi CLS cao, tìm phần tử bị dịch chuyển và sự kiện ngay trước đó. Phần tử bị dịch chuyển không luôn là nguồn gây thay đổi; một khối mới phía trên có thể đẩy cả phần dưới xuống.

Không coi mọi chuyển động là CLS lỗi. Animation hoặc thay đổi do tương tác cần được hiểu theo định nghĩa metric và thiết kế UI. Mục tiêu là giữ trải nghiệm ổn định, không chỉ loại một event khỏi telemetry.

## 5. Đặt Web Vitals cạnh dòng thời gian điều hướng

```mermaid
flowchart LR
    A[Bắt đầu điều hướng] --> B[Nhận HTML và tải tài nguyên]
    B --> C[Nội dung đủ điều kiện được paint]
    C --> D[Màn hình có thể dùng theo contract]
    D --> E[Người dùng tương tác]
    E --> F[Phản hồi hình ảnh và công việc tiếp theo]
```

LCP gần với phần tải/paint; INP liên quan tương tác; CLS có thể xuất hiện khi bố cục biến động trong giai đoạn được theo dõi. Các giai đoạn không phải lúc nào cũng tách rời: người dùng có thể tương tác trước khi mọi dữ liệu đã về.

Giữ thêm các mốc kỹ thuật như TTFB, DOMContentLoaded và load event khi cần phân tích. Chúng giải thích pipeline tải nhưng không tự xác nhận người dùng đã thấy hoặc thao tác được nội dung quan trọng.

Đừng cộng LCP với INP hoặc CLS để ra một “tổng thời gian trải nghiệm”. Chúng có ranh giới, đơn vị và mục tiêu khác nhau.

## 6. Tải đầu trang khác chuyển route SPA

Tải đầu tạo một document navigation; chuyển route trong SPA có thể đổi URL và nội dung mà không tải document mới. Navigation Timing của document không tự là đồng hồ riêng cho mọi route. [MDN: PerformanceNavigationTiming](https://developer.mozilla.org/en-US/docs/Web/API/PerformanceNavigationTiming).

Trong Datadog, tách view có `loading_type:initial_load` và `loading_type:route_change`. Theo tài liệu hiện hành, LCP/FCP được báo ở initial view; INP và CLS có thể được báo trên các view gồm route change khi đủ điều kiện hỗ trợ. `loading_time` dùng được cho cả hai kiểu theo cơ chế hoạt động trang. [Datadog: Monitoring Page Performance](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/monitoring_page_performance/).

Không điền LCP route change bằng LCP ban đầu của document rồi gọi đó là trải nghiệm route mới. Nếu màn hình SPA cần mốc nội dung sẵn sàng, dùng loading time hoặc timing tùy chỉnh có định nghĩa riêng.

Giữ cơ chế đo theo version SDK/browser. Không giả định mọi SPA metric của công cụ khác có cùng semantics với view metric Datadog đang dùng.

## 7. Chọn đúng event và đơn vị trong RUM

Các field thường dùng ở view event gồm:

| Field | Đại lượng | Đơn vị raw cần kiểm tra |
| --- | --- | --- |
| `view.largest_contentful_paint` | LCP | ns |
| `view.interaction_to_next_paint` | INP | ns |
| `view.cumulative_layout_shift` | CLS | điểm số không đơn vị |
| `view.loading_time` | Loading time của view | ns |
| `view.first_byte` | Mốc nhận byte đầu theo định nghĩa nguồn | ns |

RUM event types có attribute riêng và các event như resource/error/long task được liên hệ với view. Đừng query resource event rồi mặc định nó chứa mọi view vital. [Datadog: RUM Browser Data Collected](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/data_collected/).

UI có thể hiển thị đơn vị đã đổi cho dễ đọc. Khi tạo measure/query, kiểm tra metadata thay vì áp ngưỡng raw theo con số đang thấy trên chart. Một mili giây bằng 1.000.000ns, một giây bằng 1.000.000.000ns; CLS không áp phép đổi ấy.

Không dùng default zero để bù giá trị chưa thu. Giữ count view đủ điều kiện bên cạnh số đo để biết kết quả dựa trên bao nhiêu dữ liệu.

## 8. Tạo cohort có ý nghĩa trước khi tính p75

Khóa application, environment, service, view name/route, loading type và thời gian. Sau đó tách nhóm phù hợp: device, browser, version, vị trí hoặc điều kiện mạng nếu nguồn cung cấp và đủ mẫu.

Ví dụ hai cohort:

```text
checkout / initial_load / mobile / version B
checkout / route_change / mobile / version B
```

Chúng trả lời hai câu hỏi khác nhau, không nên trộn rồi dùng cùng một ngưỡng LCP. Desktop và mobile cũng có trải nghiệm/tài nguyên khác; average toàn hệ thống có thể che nhóm bị ảnh hưởng.

Đừng chia đồng thời quá nhiều chiều làm mỗi nhóm chỉ còn một vài view. Bắt đầu rộng, tìm nhóm đóng góp ảnh hưởng rồi đi sâu. Bảo vệ dữ liệu riêng tư và cardinality: không dùng user ID hoặc URL chứa định danh cá nhân làm tên nhóm metric tùy tiện.

Khi so version, xác nhận tỷ lệ traffic và route mix. Canary chỉ nhận người dùng nội bộ trên máy nhanh không phải đối chứng cho production mobile.

## 9. p75 không được tạo bằng trung bình các p75

p75 là một điểm của phân phối trên tập quan sát đã chọn. Nếu lấy p75 từng phút rồi trung bình, kết quả không tự là p75 của toàn giờ. Tương tự, trung bình p75 mobile/desktop không tạo p75 toàn site.

Ví dụ giả định: nhóm A có 9.000 view nhanh, nhóm B có 1.000 view chậm. Hai p75 nhóm cho thấy vấn đề khác nhau, nhưng mỗi nhóm không nên có trọng số bằng nhau trong phép tính toàn tập. Cần aggregation đúng từ nguồn hỗ trợ phân phối/event.

Với INP, mỗi view đủ điều kiện đã có một giá trị đại diện theo cơ chế metric. p75 của các giá trị ấy khác p75 của mọi event handler hoặc mọi resource duration.

Báo thêm lượng mẫu, tỷ lệ thiếu và phần nhóm quan trọng chưa phủ. Một p75 tốt với ít dữ liệu hoặc chỉ từ browser hỗ trợ không đủ để suy mọi người dùng đều có cùng trải nghiệm.

## 10. Chỉ số có thể được hoàn thiện theo vòng đời view

Không phải mọi vital có ngay khi view bắt đầu. INP cần tương tác; CLS có thể đổi khi có nội dung đến muộn. Việc browser hỗ trợ API, trang mở ở background hoặc SDK khởi tạo muộn cũng có thể ảnh hưởng giá trị thu được.

Khi kiểm tra một view đang mở, đừng kết luận số đầu tiên là kết quả cuối ổn định. Điều hướng, tương tác và thay đổi visibility có thể làm SDK gửi cập nhật theo cơ chế của nó. Xem view event đã được sản phẩm xử lý, không tự cộng các lần cập nhật raw như các page view độc lập.

Một bảng tỷ lệ missing có ích: initial views có LCP bao nhiêu, view có tương tác có INP bao nhiêu và browser nào thiếu CLS. Không đổi mọi missing thành lỗi cũng không đổi thành tốt.

Khi metric thiếu sau upgrade, kiểm tra SDK thực đang tải, supported browser, scope event và điều kiện phát sinh trước khi sửa threshold. Một release đổi instrumentation có thể làm độ bao phủ thay đổi, cần ghi cùng timeline.

## 11. Loading time là heuristic cần kiểm tra với UI thật

Datadog loading time dựa vào quá trình tải và mức hoạt động trang, gồm các tín hiệu như request và DOM mutation theo cấu hình. Nó không tự hiểu điều kiện nghiệp vụ “checkout đã dùng được”.

Một view có polling/streaming hoặc thành phần cập nhật liên tục có thể làm heuristic khác kỳ vọng. Ngược lại, UI có thể tạm yên trước khi dữ liệu quan trọng được xử lý muộn. Kiểm tra chính màn hình và contract thay vì chỉ làm metric giảm.

Nếu dùng loại trừ activity hoặc mốc loading thủ công được SDK hỗ trợ, phạm vi phải hẹp và có lý do. Không loại toàn bộ API chính để chart loading time đẹp hơn. Thay đổi cách đo là thay đổi definition; ghi cùng release để không so trước/sau như cùng phép đo.

Một kế hoạch nghiệm thu nên có cả automatic loading metric và mốc sẵn sàng có chủ ý, nếu màn hình phức tạp. Khi hai mốc khác nhau, đó là điều cần giải thích, không tự coi một nguồn sai.

## 12. Tên route và ranh giới view phải ổn định

Tên như `/orders/:orderId` hoặc `checkout` giúp gom cùng màn hình qua nhiều lần truy cập mà không tạo nhóm theo từng ID. Tránh dùng query string chứa token, email hoặc mã đơn thật làm view name.

Nếu auto view tracking không khớp router, chọn một cơ chế manual được hỗ trợ và đặt hook ở router. Không vừa auto tạo view vừa `startView` lặp ở nhiều component mà chưa kiểm tra, vì có thể làm ranh giới timing và số view sai.

Ví dụ khái niệm khi ứng dụng đã chọn manual tracking theo hướng dẫn:

```javascript
// Chỉ gọi tại ranh giới router đã được thiết kế để bắt đầu view.
datadogRum.startView({ name: 'checkout' });
```

Đoạn code không bao gồm init hay cấu hình router hoàn chỉnh. Nếu chỉ muốn xem view tự động, không cần thêm nó. Hook phải phù hợp framework/SDK, có owner và được thử với back/forward cùng route đổi nhanh. [Datadog: Advanced Configuration](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/advanced_configuration/).

## 13. Thêm mốc sẵn sàng có định nghĩa nghiệp vụ

Một trang có thể cần mốc “bảng kết quả đã có dữ liệu và người dùng có thể chọn hàng”. Chọn thời điểm này trong lifecycle render/logic thật, không dùng một `setTimeout` tùy ý rồi gọi là ready.

Ví dụ sau khi app đã xác nhận điều kiện và đang ở đúng view:

```javascript
// Được gọi từ logic readiness thật của view hiện tại.
datadogRum.addTiming('checkout_ready');
```

Đây là timing tùy chỉnh, không đổi tên nó thành LCP/INP. Ghi rõ điểm bắt đầu, điều kiện kết thúc, trường hợp lỗi và trách nhiệm khi route cũ hoàn tất sau khi đã chuyển màn hình. API timing và measure hiển thị cần được kiểm tra theo SDK.

Một callback cũ gọi sau navigation có thể gắn mốc vào view mới nếu ứng dụng không quản lý vòng đời đúng. Dùng identity/cancellation của router hoặc cơ chế tương ứng để chỉ ghi mốc cho màn hình còn hiệu lực.

Đo readiness cũng cần kết quả: request lỗi không nên ghi ready như thành công chỉ vì loading spinner đã biến mất. Theo dõi trạng thái hoàn tất và lỗi cùng timing.

## 14. Điều tra LCP bằng bốn vùng thời gian

Một cách phân tích phổ biến là chia đường tới LCP thành TTFB, chậm phát hiện/tạo request tài nguyên LCP, thời gian tải tài nguyên và chậm render sau khi đủ dữ liệu. Các phần chỉ áp dụng theo loại phần tử và dữ liệu đo được. [web.dev: Optimize LCP](https://web.dev/articles/optimize-lcp).

Giả sử hero image là phần tử LCP trong một cohort mobile. Có thể HTML về nhanh nhưng script mới tạo URL ảnh sau đó, hoặc ảnh đã tải nhưng main thread/render vẫn bận. Hai tình huống cần thay đổi khác nhau.

Dùng target element, resource waterfall và long tasks để kiểm tra giả thuyết. Một file ảnh lớn không tự là nguyên nhân nếu phần chờ chính nằm trước lúc request bắt đầu. Một backend nhanh không loại trừ redirect/CDN hoặc resource discovery chậm.

Thử một thay đổi có lý do: ưu tiên tài nguyên đúng, giảm kích thước phù hợp, bớt chuỗi phụ thuộc hoặc giảm render blocking theo bằng chứng. Giữ tính đúng hiển thị và kiểm tra cả cohort khác, không preload mọi tài nguyên một cách đồng loạt.

## 15. Điều tra INP từ main thread tới render

Chia một tương tác chậm thành input delay, xử lý event và thời gian chờ frame/paint tiếp theo. Các phần này giúp xem công việc khác đang chặn handler, handler làm quá nhiều hay render/layout sau đó tốn công. [web.dev: Optimize INP](https://web.dev/articles/optimize-inp).

Dùng interaction target, long task và profiler/devtools trong lab để tái hiện. Một long task gần tương tác là đầu mối; vẫn cần xem nó có nằm trên đường gây chậm hay chỉ cùng cửa sổ rộng.

API/network có thể làm kết quả tác vụ chậm, nhưng INP không đo toàn bộ thời gian mọi fetch sau click. Nếu UI vẽ trạng thái phản hồi nhanh rồi chờ server, cần timing kết quả riêng để không bỏ sót trải nghiệm xấu.

Hướng thay đổi có thể là chia công việc dài, giảm đồng bộ trong handler hoặc giảm render nặng. Không trì hoãn mọi thao tác bằng timer chỉ để metric thấp nếu chức năng hoặc khả năng phản hồi thực không cải thiện.

## 16. Điều tra CLS theo nguồn tạo dịch chuyển

Bắt đầu từ view và thời điểm có layout shift, xem phần tử bị ảnh hưởng và thay đổi ngay trước đó. Ảnh/font/widget/content injection là những hướng kiểm tra, không phải kết luận chỉ từ loại trang.

Thử dữ liệu và trạng thái đại diện: banner chỉ xuất hiện với một cohort, font chưa cache, ảnh tải muộn hoặc lỗi API đổi chiều cao khối. Môi trường developer có cache nóng có thể không tái hiện vấn đề.

Một phần tử bị đẩy xuống không nhất thiết là phần tử cần sửa. Kiểm tra chỗ chưa dành kích thước hoặc DOM insertion ở phía trên. Giữ layout responsive và yêu cầu nội dung, không chỉ che phần tử để làm CLS biến mất.

Replay có thể bổ sung ngữ cảnh nếu được thu và mask đúng; nó không thay số đo CLS và không có cho mọi session. Không bật recording rộng trên dữ liệu thật chỉ vì thiếu một mẫu; ưu tiên lab/data giả và scope đã được phép.

## 17. Dùng waterfall để nối frontend với backend

Trong view cần điều tra, đọc thứ tự tài nguyên, long tasks và lỗi. Phân biệt request bắt đầu muộn vì frontend chưa phát với request đã phát nhưng server trả chậm.

Resource Timing có các mốc riêng, một số chi tiết cross-origin cần điều kiện header/quyền dữ liệu browser mới hiển thị. Cache, connection reuse, service worker và protocol cũng ảnh hưởng cách đọc. Không đổi field thiếu thành DNS/connect bằng zero để khẳng định đường mạng nhanh. [MDN: PerformanceResourceTiming](https://developer.mozilla.org/en-US/docs/Web/API/PerformanceResourceTiming).

Nếu resource có APM correlation, mở trace để xem backend/dependency. Backend span nhanh nhưng browser nhận/render muộn gợi ý hướng khác với backend chính nó chậm. Hai nguồn có ranh giới đo khác, không lấy chênh lệch rồi gọi toàn bộ là latency mạng.

Giữ URL/path/response hợp lệ trong phạm vi dữ liệu được thu. Không cần body hoặc token thật để biết một request quan trọng nằm trên đường tới readiness.

## 18. Tình huống: tải đầu tốt, chuyển route checkout chậm

Giả sử dashboard toàn ứng dụng có LCP p75 tốt, nhưng người dùng phàn nàn chuyển từ giỏ hàng sang checkout lâu. Sau khi tách `route_change`, loading time và `checkout_ready` xấu ở một version.

Quy trình kiểm tra:

1. Xác nhận view checkout được bắt đầu ở đúng ranh giới route.
2. Xem waterfall: chunk JS, API giỏ hàng và dữ liệu thanh toán bắt đầu khi nào.
3. Kiểm tra long tasks/render sau khi API trả về.
4. Mở trace liên quan nếu backend nằm trên đường chờ.
5. Tái hiện cùng cache, device và loại account bằng dữ liệu giả.

LCP tải đầu không trả lời thời gian route mới sẵn sàng. Thêm LCP của document vào route-change chart chỉ tạo dữ liệu sai phạm vi.

Kết quả có thể là chunk tải nối tiếp, API phụ thuộc nhau hoặc UI xử lý nhiều dữ liệu. Chọn một thay đổi theo bằng chứng, đo lại loading/readiness cùng errors và tỷ lệ hoàn tất, không chỉ chart Core Web Vitals chung.

## 19. Tình huống: trung bình tốt nhưng mobile hồi quy

Sau release B, average toàn site gần như không đổi. Cohort desktop tăng tỷ trọng, còn mobile checkout có INP/CLS xấu hơn. Việc trộn nhóm đã che hồi quy.

So p75 theo device, route, loading type và version với số mẫu. Kiểm tra A/B có cùng traffic/feature flag và nội dung khác nhau không. Nếu version B chỉ phục vụ một region hoặc nhóm device, không dùng chênh lệch thô làm ước lượng nguyên nhân duy nhất.

Một mẫu view/replay có thể giúp giải thích nhưng không đại diện mọi view trong cohort. Lấy vài trường hợp đủ ngữ cảnh, sau đó kiểm chứng cơ chế bằng lab và theo dõi trên dữ liệu thật sau thay đổi.

Đặt tiêu chí dừng rollout theo tác động đã thống nhất. “Lighthouse máy developer vẫn xanh” không loại trừ dữ liệu field xấu của nhóm người dùng quan trọng.

## 20. RUM, lab và CrUX không phải một tập dữ liệu

RUM phản ánh session/view được ứng dụng và browser thực thu trong phạm vi sampling/consent. Lab dùng điều kiện có kiểm soát, phù hợp tái hiện và so thay đổi. Chúng có thể khác vì thiết bị, network, cache, tương tác, vòng đời và đối tượng quan sát. [web.dev: Lab and field data differences](https://web.dev/articles/lab-and-field-data-differences).

Một bài lab chỉ tải trang rồi kết thúc có thể chưa thấy layout shift muộn hoặc tương tác làm INP cao. Một RUM cohort cũng có thể thiếu nhóm browser/API không hỗ trợ hoặc người không cấp consent.

Nếu so với CrUX/PageSpeed field data, kiểm tra origin/URL, thiết bị, cửa sổ dữ liệu và người dùng được bao phủ. Không yêu cầu hai nguồn trùng tuyệt đối hoặc dùng một nguồn để tự động phủ nhận nguồn kia.

Giữ lab cho phép thử giả thuyết, RUM cho ảnh hưởng trên phạm vi người dùng được quan sát và tín hiệu nghiệp vụ cho tính đúng. Một thay đổi tốt cần bằng chứng phù hợp ở từng lớp.

## 21. Dashboard và monitor theo nhóm có hành động

Dashboard cơ bản có p75 LCP/INP/CLS theo route quan trọng và device, số view đủ điều kiện, loading time tách initial/route change, errors, readiness và version triển khai.

Không làm một score tổng bằng cách cộng chỉ số khác đơn vị. Giữ từng chỉ số với ngưỡng, số mẫu và mục tiêu rõ. Nếu muốn một trạng thái chung, định nghĩa quy tắc đánh giá minh bạch thay vì lấy trung bình các màu.

Monitor nên theo cohort có owner, điều kiện đủ dữ liệu và thời gian phát hiện phù hợp. Với route ít traffic, một vài view có thể làm percentile biến động; cần logic phù hợp thay vì cùng threshold/evaluation như homepage lượng lớn.

Kiểm tra missing data riêng. Một release làm mất SDK hoặc view tracking có thể làm số sự cố nhìn giảm. Theo dõi lượng view và độ bao phủ metric để không coi telemetry vắng là trải nghiệm đã tốt lên.

## 22. Thực hành trên website lab

Chuẩn bị Browser RUM hoạt động ở application thử, dữ liệu giả, consent đúng và SDK/browser tương thích. Không cố gây main-thread block dài hoặc lỗi tải trên website đang phục vụ người dùng chỉ để có mẫu.

### Bước 1: Xác định hành trình và cohort

Chọn một initial page và một route SPA nếu có. Ghi device/browser, network/cache conditions, view naming, version và mục tiêu readiness. Website nhiều trang thuần có thể ghi route-change không áp dụng.

### Bước 2: Lấy đường cơ sở

Thực hiện tải foreground, tương tác đại diện và điều hướng. Tìm view trong RUM, ghi metric có/không cùng điều kiện đủ. Không dùng một lượt này để tính p75 đáng tin cho toàn sản phẩm.

### Bước 3: Đọc một vấn đề có kiểm soát

Dùng trang/fixture lab có ảnh lớn, nội dung chèn muộn hoặc handler thử đã giới hạn. Chọn một vấn đề chính, dự đoán LCP/INP/CLS nào có thể đổi rồi kiểm tra dữ liệu thực.

### Bước 4: Phân tích bằng chứng

Mở target/waterfall/long tasks và dữ liệu backend nếu có. Phân biệt estimated readiness, vital và mốc tự đặt. Giữ đơn vị raw/UI rõ trong bảng kết quả.

### Bước 5: Thử một thay đổi

Thay kích thước/ưu tiên tài nguyên, logic handler hoặc layout theo giả thuyết. Lặp điều kiện tương đương, kiểm tra tính đúng và cohort khác. Không chỉ chọn lượt chạy nhanh nhất làm kết quả.

### Bước 6: Kết thúc

Dừng fixture gây chậm/debug, giữ timing thật cần thiết và thu hồi code thử. Lưu scope, metrics, giới hạn cùng kết luận. Nếu metric thiếu vì không có tương tác hoặc browser không hỗ trợ, ghi đúng nguyên nhân thay vì điền 0.

## 23. Mẫu bàn giao phân tích hiệu năng điều hướng

```text
Phạm vi:
  RUM application/service/env/version:
  View/route, initial_load hay route_change:
  Device/browser/network cohort, thời gian và số mẫu:

Định nghĩa:
  LCP/INP/CLS và field/đơn vị thực:
  Loading time và readiness/custom timing:
  SDK/browser support, consent/sampling và missing values:

Bằng chứng:
  p75/phân phối, count và nhóm ảnh hưởng:
  Target element, waterfall, long tasks, errors:
  APM/resource correlation hoặc lab trace nếu có:

Giả thuyết và thử nghiệm:
  Cơ chế nghi ngờ, phản chứng và điều kiện tái hiện:
  Một thay đổi chính, tính đúng và kết quả trước/sau:

Vận hành:
  Ngưỡng, owner, phạm vi rollout và cách thu hồi:
```

Theo dõi Core Web Vitals và điều hướng có ý nghĩa khi giữ đúng metric, vòng đời view và cohort. LCP, INP và CLS mô tả các mặt trải nghiệm khác nhau; loading/readiness giúp bổ sung màn hình SPA hoặc quy tắc nghiệp vụ. Kết hợp phân phối RUM với bằng chứng waterfall, tương tác và backend để chọn thay đổi có thể kiểm chứng, thay vì chỉ tối ưu một con số trung bình.
