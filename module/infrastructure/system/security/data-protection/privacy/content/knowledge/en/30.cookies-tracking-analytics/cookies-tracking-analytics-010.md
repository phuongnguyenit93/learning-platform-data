# Kiểm thử consent với công cụ trình duyệt

> **Chương:** Cookie, tracking và analytics  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân, từ mục đích xử lý, giảm thu thập, thông báo minh bạch và quyền của chủ thể dữ liệu đến Privacy by Design, chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định chính xác **consent cần kiểm thử cho mục đích nào**: analytics, đo lường, cá nhân hóa, quảng cáo hay chức năng thiết yếu.
2. Dùng **Developer Tools** của trình duyệt để xem cookie, storage, request, response, thẻ script, iframe và các dấu vết có thể phản ánh hoạt động tracking.
3. Kiểm tra các trạng thái **chưa chọn, từ chối, chấp nhận có chọn lọc, chấp nhận, đổi ý và thu hồi** trên phiên trình duyệt sạch.
4. Phân biệt **không thấy cookie** với **không có hoạt động theo dõi**, nhận biết giới hạn của DevTools và các trường hợp cần kiểm tra server-side.
5. Thiết kế ma trận kiểm thử, bằng chứng có thể tái lập và kiểm thử tự động để phát hiện hồi quy.
6. Liên hệ việc kiểm thử consent với **Privacy by Design**, quản lý dữ liệu thu thập, chia sẻ bên thứ ba, lưu giữ, xóa và quyền của chủ thể dữ liệu.

## 2. Consent được kiểm thử là hành vi kỹ thuật, không chỉ là một banner

Trên một website, thông báo cookie có thể hỏi người dùng có đồng ý cho một số **mục đích xử lý** hay không. Một màn hình được thiết kế đẹp vẫn có thể không bảo vệ quyền riêng tư nếu SDK analytics, pixel quảng cáo hoặc mã theo dõi đã hoạt động trước khi người dùng lựa chọn.

Trong bài này, **consent** là quyết định hoặc lựa chọn quyền riêng tư liên quan đến các hoạt động được hệ thống phân loại; yêu cầu pháp lý cụ thể về đồng ý, từ chối, rút lại và trường hợp miễn trừ phụ thuộc **quốc gia, mục đích, công nghệ và quy định áp dụng**. Không mặc định mọi cookie đều cần sự đồng ý, cũng không mặc định mọi tracking đều được phép nếu chỉ ghi trong chính sách riêng tư.

Kiểm thử cần trả lời các câu hỏi quan sát được:

- Khi người dùng **chưa đưa ra lựa chọn**, có hoạt động tùy chọn nào được khởi tạo, ghi storage hoặc gửi request không?
- Khi người dùng **từ chối**, ứng dụng có tránh các hoạt động thuộc nhóm đã từ chối, đồng thời giữ được chức năng thiết yếu?
- Khi người dùng **chấp nhận riêng analytics nhưng từ chối marketing**, mỗi nhóm có thực sự được thực thi độc lập?
- Khi người dùng **rút lại**, hệ thống có chặn xử lý tiếp theo và thực hiện quy trình thích hợp đối với dữ liệu đã thu thập hay không?
- Lựa chọn có được ghi nhận và áp dụng nhất quán trên các trang, tab, iframe, bản tải lại và thời điểm hết hạn không?
- Có bằng chứng được kiểm tra tại **trình duyệt, mạng và nơi xử lý** thay vì chỉ nhìn nút bấm hoặc nội dung banner không?

**Lưu ý nền tảng:** Tên gọi “cookie consent” đôi khi quá hẹp. Tracking còn có thể dùng localStorage, IndexedDB, beacon, pixel, SDK, fingerprinting hoặc đo lường phía máy chủ. Vì vậy hãy kiểm thử **mục đích xử lý và luồng dữ liệu**, không chỉ sự xuất hiện của cookie.

## 3. Phân loại công nghệ và mục đích trước khi bắt đầu

Trước khi mở công cụ trình duyệt, nhóm sản phẩm, bảo mật và quyền riêng tư cần lập một bảng kiểm kê phù hợp với triển khai thực tế:

| Loại hoạt động | Ví dụ | Câu hỏi kiểm thử |
|---|---|---|
| **Thiết yếu cho chức năng đã yêu cầu** | Cookie phiên đăng nhập, chống CSRF, giữ giỏ hàng cần thiết | Có thật sự cần cho chức năng hay bị xếp nhầm? Có thu thập thêm mục đích không? |
| **Analytics / đo lường** | Sự kiện xem trang, phân tích chuyển đổi, đo hiệu năng sản phẩm | Khi chưa được phép, SDK có gửi event hoặc nhận diện người dùng không? |
| **Marketing / quảng cáo** | Pixel đo quảng cáo, tạo tệp đối tượng, remarketing | Request hoặc định danh quảng cáo có xuất hiện trước consent phù hợp không? |
| **Cá nhân hóa tùy chọn** | Gợi ý hành vi, ghi nhớ sở thích ngoài tính năng thiết yếu | Việc lưu và dùng hồ sơ có khớp lựa chọn của người dùng không? |
| **Nội dung bên thứ ba** | Video nhúng, bản đồ, widget mạng xã hội | Có tự tải tài nguyên bên thứ ba và gửi định danh trước khi người dùng kích hoạt không? |
| **Bảo mật / chống gian lận** | Đánh giá rủi ro đăng nhập, phát hiện lạm dụng | Cần xét mục đích, tính cần thiết, cơ sở xử lý và phạm vi dữ liệu thay vì gắn nhãn “thiết yếu” tùy tiện. |

Danh sách này là ví dụ để **lập inventory**, không phải kết luận pháp lý cho từng công cụ. Một nhà cung cấp có thể phục vụ nhiều mục đích và cần cấu hình khác nhau cho từng tính năng.

Với mỗi mục, ghi ít nhất: **tên SDK hoặc script**, loại dữ liệu, mục đích, điều kiện được kích hoạt, đối tác nhận dữ liệu, host/endpoint dự kiến, nơi lưu, thời hạn lưu và người chịu trách nhiệm. Nếu không biết website đang tích hợp những gì, việc chỉ mở tab Cookies rồi tìm một tên cookie quen thuộc sẽ không đủ.

## 4. Chuẩn bị môi trường kiểm thử có thể tái lập

Kiểm thử trên một trình duyệt đã dùng hằng ngày dễ bị sai lệch: cookie và localStorage từ lần trước, cache, session vẫn hoạt động, tiện ích chặn quảng cáo, trạng thái đăng nhập hoặc cơ chế bảo vệ tracking của trình duyệt có thể làm kết quả khác nhau.

### 4.1. Thiết lập phiên sạch

1. Chọn **môi trường kiểm thử và tài khoản giả**, không dùng dữ liệu cá nhân thật nếu không cần.
2. Mở **hồ sơ trình duyệt thử nghiệm riêng** hoặc một browser context mới. Incognito/private mode giúp giảm dữ liệu tồn tại, nhưng không thay thế việc kiểm tra trạng thái sạch và cấu hình trình duyệt.
3. Tắt hoặc ghi nhận các extension có khả năng chặn request; ghi rõ chế độ chống tracking mặc định của trình duyệt.
4. Mở Developer Tools trước khi điều hướng tới trang cần kiểm thử.
5. Trong **Network**, bật ghi request; cân nhắc `Preserve log` để giữ dấu vết qua điều hướng và `Disable cache` khi DevTools mở để quan sát request. Lưu ý việc tắt cache thay đổi điều kiện sử dụng thực.
6. Vào **Application → Storage** trên Chromium hoặc khu vực Storage tương ứng của trình duyệt khác để kiểm tra cookie và các kho dữ liệu.
7. Tải mới trang từ phiên thật sự sạch; ghi lại thời điểm bắt đầu, URL, trạng thái đăng nhập và consent.

Tên panel và vị trí nút có thể khác nhau tùy trình duyệt, phiên bản, thiết bị hoặc giao diện bản địa hóa. Đối chiếu chức năng tương ứng thay vì phụ thuộc tuyệt đối vào một nhãn menu.

### 4.2. Đừng chỉ xóa cookie

Kiểm tra hoặc làm sạch đúng phạm vi thử nghiệm các nơi sau:

- **Cookies:** cookie của origin hiện tại và cookie liên quan đến domain/iframe bên thứ ba khi trình duyệt cho phép.
- **Local Storage, Session Storage, IndexedDB:** nơi CMP (nền tảng quản lý consent) và SDK có thể lưu trạng thái, ID hoặc hàng đợi sự kiện.
- **Cache Storage và Service Workers:** có thể giữ tài nguyên, yêu cầu và cơ chế chạy trong nền.
- **Bộ nhớ trạng thái ứng dụng / server-side profile:** lựa chọn có thể được lưu ở backend theo tài khoản; làm sạch phía trình duyệt chưa chắc đặt hệ thống về trạng thái “chưa chọn”.
- **Bản ghi analytics ở server hoặc ở vendor:** cần kiểm tra riêng, vì không xóa được chỉ bằng thao tác trên trình duyệt.

**Không dùng nút “Clear site data” làm bằng chứng rằng dữ liệu phía nhà cung cấp đã bị xóa.** Thao tác này chỉ giúp đặt lại phần dữ liệu trong phạm vi mà trình duyệt quản lý, với các giới hạn riêng.

## 5. Công cụ cần dùng trong DevTools

| Công cụ | Quan sát được | Giới hạn cần nhớ |
|---|---|---|
| **Network** | Request, URL, phương thức, status, initiator, timing, request/response header và đôi khi payload. | Không chứng minh chắc rằng không có xử lý ở phía máy chủ hoặc chưa có request bị chặn ngoài tầm quan sát. |
| **Application / Storage** | Cookies, Local/Session Storage, IndexedDB, service worker, cache. | Không thấy cookie không đồng nghĩa không có theo dõi; storage bên thứ ba có thể bị phân vùng/giới hạn. |
| **Sources / Debugger** | Script đã tải, call stack, điểm khởi tạo SDK, breakpoint, mã thực thi. | Script được tải không nhất thiết đã thực hiện hoạt động tracking; cần xét hành vi. |
| **Console** | Log lỗi, cảnh báo, trạng thái kiểm thử khi được ứng dụng cung cấp có kiểm soát. | Không coi mọi thông điệp console là dữ liệu đáng tin cậy; tránh in token hoặc PII khi debug. |
| **Elements / DOM** | Banner, nút, thuộc tính, script hoặc iframe được chèn vào trang. | Một banner hiện đúng không chứng minh consent được thực thi đúng. |
| **Performance / Timing** | Thời điểm hoạt động mạng hoặc JS tương quan với hành động consent. | Số liệu timing có thể chịu ảnh hưởng cache, batching hoặc tải nền. |

**Mẹo thực hành:** Trong Network, quan sát cả `Fetch/XHR`, `Doc`, `JS`, `Img`, `Other` và các request do `sendBeacon` tạo ra. Không chỉ lọc “XHR”: một pixel `<img>` vẫn có thể truyền thông tin qua URL; một SDK có thể gửi `fetch` hoặc beacon; một iframe có thể phát sinh nhiều request riêng.

## 6. Kịch bản 1: trước khi người dùng lựa chọn

Đây thường là kiểm thử quan trọng nhất khi hệ thống yêu cầu consent trước một hoạt động tùy chọn.

**Điều kiện:** Phiên sạch, không có lựa chọn còn hiệu lực; đã nắm danh sách công cụ analytics/marketing cần chặn trước khi được phép.

**Các bước:**

1. Mở Network và Storage, ghi request từ thời điểm truy cập đầu tiên.
2. Tải trang lần đầu, **chưa bấm** nút nào trên banner.
3. Chờ ứng dụng đạt trạng thái khởi tạo theo tiêu chí xác định trước (ví dụ giao diện đã tải xong, các SDK có cơ hội khởi chạy); không chỉ dựa vào mốc `DOMContentLoaded` nếu có script tải trễ.
4. Tương tác nhẹ với chức năng không đòi hỏi tracking tùy chọn: cuộn trang, mở menu, điều hướng nội bộ nếu phù hợp.
5. Trong Network, lọc theo host của các vendor và đối chiếu **toàn bộ request quan sát được**, gồm request tài nguyên, beacon và chuyển hướng.
6. Kiểm tra Cookies, Local Storage, IndexedDB và mọi cơ chế lưu ID tracking liên quan.
7. Ghi kết luận theo từng mục đích: analytics, marketing, cá nhân hóa, nội dung bên thứ ba.

**Kết quả mong đợi:** Các hoạt động mà hệ thống xác định phải chờ lựa chọn sẽ không tạo việc thu thập/gửi/lưu dữ liệu trái với trạng thái hiện tại. Tài nguyên thiết yếu có thể vẫn tải nếu đáp ứng điều kiện áp dụng; đừng đánh đồng mọi request bên thứ ba với vi phạm.

Ví dụ log kiểm thử:

~~~text
Case: C-01, Fresh visit, no choice
Consent state: undecided
Network capture start: before page navigation
Analytics event request: none observed during test window
Ad pixel request: none observed during test window
Optional tracking storage: none observed
Essential session cookie: present, documented as necessary
Result: PASS within observed scope
~~~

**Cần phân biệt:** “Không quan sát thấy request” là **kết quả trong điều kiện và cửa sổ kiểm thử**, không phải chứng nhận hệ thống tuyệt đối không theo dõi. Nếu SDK có cơ chế batch 30 giây hoặc chỉ gửi ở trang khác, cần mở rộng phạm vi thử.

## 7. Kịch bản 2: từ chối các mục đích tùy chọn

Kiểm thử nút **“Từ chối”** phải xác nhận **hành vi sau lựa chọn**, không dừng ở việc thấy banner biến mất.

1. Mở phiên sạch, để banner xuất hiện.
2. Bấm “Từ chối” hoặc lựa chọn tương đương trong giao diện.
3. Kiểm tra trạng thái consent được lưu theo thiết kế; tránh mở rộng nội dung token/trạng thái vào log thử nghiệm.
4. Điều hướng qua các trang liên quan, thực hiện hành động có thể phát analytics như xem sản phẩm hoặc bắt đầu quy trình thanh toán bằng dữ liệu giả.
5. Quan sát request gửi tới những vendor thuộc mục đích bị từ chối; kiểm tra việc ghi nhận định danh tùy chọn trong storage.
6. Tải lại trang và mở tab mới trong cùng phiên thử; xác minh lựa chọn từ chối vẫn được áp dụng theo chính sách.
7. Nếu người dùng đăng nhập, kiểm tra tác động khi chuyển trạng thái đăng nhập hoặc dùng nhiều thiết bị, theo đặc tả đồng bộ consent.

**Kỳ vọng:** Người dùng vẫn sử dụng được chức năng thiết yếu; việc từ chối không vô tình bị diễn giải như chấp nhận. Nếu vẫn có request tới endpoint của vendor, cần điều tra **nội dung và mục đích xử lý**: có thể là tải tài nguyên cần thiết, gửi trạng thái đồng ý/từ chối theo cấu hình, hoặc hành vi tracking thực sự. Tên miền xuất hiện một mình chưa đủ để kết luận.

### 7.1. Một lỗi triển khai phổ biến

~~~js
// Cách sai: luôn khởi tạo analytics, dù consent chưa được phép.
loadAnalyticsSdk();
const consent = readConsent();
if (consent.analytics) {
  trackPageView();
}
~~~

SDK có thể đã ghi ID hoặc phát request ngay trong quá trình khởi tạo, trước khi điều kiện `consent.analytics` được kiểm tra.

Hướng thiết kế thường dễ kiểm soát hơn:

~~~js
const consent = readConsent(); // "undecided", "granted", "denied"...

if (consent.analytics === "granted") {
  initializeOptionalAnalytics();
  trackAllowedPageView();
}
~~~

Đây là **mẫu khái niệm**, không bao quát mọi giải pháp Consent Mode hoặc SDK có chế độ mặc định bị hạn chế. Nếu dựa vào chế độ hạn chế của vendor, phải đánh giá thực tế **payload, endpoint, lưu trữ, điều kiện pháp lý và tính năng được kích hoạt**, không mặc nhiên coi tên cấu hình là bảo đảm tuân thủ.

## 8. Kịch bản 3: chấp nhận từng mục đích

Một website có thể cho phép người dùng chấp nhận analytics nhưng từ chối quảng cáo. Phân nhóm sẽ vô nghĩa nếu backend hoặc tag manager kích hoạt mọi SDK khi nhận được bất kỳ trạng thái “cho phép” nào.

| Lựa chọn thử | Analytics | Marketing | Kỳ vọng kiểm thử |
|---|---|---|---|
| Chưa chọn | Chưa được phép | Chưa được phép | Hoạt động tùy chọn bị hạn chế theo chính sách đã xác định. |
| Từ chối tất cả | Từ chối | Từ chối | Không khởi tạo hoặc sử dụng hoạt động tracking thuộc hai mục đích bị từ chối. |
| Chỉ analytics | Đồng ý | Từ chối | Có thể gửi sự kiện analytics được phép; không gửi hoạt động marketing bị từ chối. |
| Chỉ marketing | Từ chối | Đồng ý | Tùy thiết kế, chỉ hoạt động đúng mục đích đã được phép. |
| Đồng ý tất cả | Đồng ý | Đồng ý | Có thể chạy các hoạt động đã công bố, trong phạm vi dữ liệu và thời gian được phép. |

**Các bước:** Với mỗi tổ hợp, dùng một trạng thái xuất phát xác định; ghi request từ đầu, chọn đúng mục, tiếp tục thực hiện cùng tập thao tác. Đối chiếu kết quả với bản đồ mục đích–SDK–endpoint, không dựa vào một cookie duy nhất.

Đặc biệt chú ý **tag manager** và các vendor dùng chung SDK: một SDK hoặc tag có thể phục vụ nhiều mục đích, nhưng phần dữ liệu và cơ chế truyền phải được cấu hình theo lựa chọn thực tế.

### 8.1. Kiểm tra payload, không chỉ host

Request tới một host có thể gồm:

~~~text
POST /collect
Content-Type: application/json
{
  "event": "page_view",
  "page": "/products",
  "client_id": "demo-client-123",
  "consent_analytics": true
}
~~~

Đây là ví dụ hư cấu để đọc cấu trúc, không đại diện cho một vendor cụ thể. Khi phân tích, kiểm tra `client_id`, `user_id`, URL, referrer, IP (thường do máy chủ nhận được), thời điểm, thông tin thiết bị và dữ liệu tùy chọn. Không chia sẻ HAR hoặc bản chụp nguyên payload chứa dữ liệu thật ra ngoài môi trường thử nghiệm.

## 9. Kịch bản 4: rút lại consent và thay đổi lựa chọn

Người dùng có thể đã đồng ý rồi đổi ý. Kiểm thử phải bao gồm **từ thời điểm rút lại trở đi** và cách xử lý dữ liệu đã thu thập.

### 9.1. Quy trình thực hành

1. Khởi tạo phiên sạch; đồng ý analytics và xác nhận có hoạt động được phép.
2. Mở phần **Cài đặt quyền riêng tư / Cookie settings** mà người dùng có thể tiếp cận theo thiết kế.
3. Tắt analytics hoặc bấm “Rút lại đồng ý”; xác minh quyết định được ghi nhận.
4. Phát sinh những thao tác mà trước đó tạo event: xem trang, tìm kiếm, thêm vào giỏ.
5. Kiểm tra không còn phát sinh hoạt động analytics thuộc phạm vi bị rút lại sau thời điểm lựa chọn có hiệu lực.
6. Xem xét cookie và storage liên quan: có được xóa, vô hiệu hóa hoặc xử lý theo cơ chế tương ứng không?
7. Tải lại trang, mở tab mới và thử luồng điều hướng; xác minh lựa chọn tiếp tục được tôn trọng.
8. Đối chiếu với backend và vendor: có quy trình xử lý dữ liệu đã thu thập trước khi rút lại theo nghĩa vụ áp dụng không?

**Phân biệt hai vấn đề:** Chặn tracking trong tương lai **không đồng nghĩa** dữ liệu đã thu thập trước đó được xóa. Việc xóa, giữ lại, hạn chế xử lý hoặc ngoại lệ tùy vào quyền và nghĩa vụ áp dụng; cần có quy trình riêng thay vì chỉ gọi `document.cookie`.

### 9.2. Lỗi thường gặp khi rút lại

- Chỉ đổi giao diện toggle, nhưng SDK vẫn chạy trong bộ nhớ.
- Tắt tag manager sau khi tag đã gửi dữ liệu; SDK còn hàng đợi sự kiện.
- Xóa một cookie trong khi ID còn nằm ở Local Storage, IndexedDB hoặc storage phía vendor.
- Khi tải lại trang, trạng thái mặc định tự chuyển từ “từ chối” sang “đồng ý”.
- Luồng consent trên web và ứng dụng di động không nhất quán.
- Sau rút lại, các sự kiện được lưu tạm từ trước lại bị gửi khi mạng hoạt động.

Để kiểm tra lỗi cuối, thử điều kiện mạng offline/online, tab chạy nền và điều hướng lại nếu sản phẩm có cơ chế hàng đợi hoặc retry.

## 10. Đọc Network: một request có ý nghĩa gì?

Một cách điều tra có hệ thống là xem **thời điểm, bên nhận, nguồn tạo, mục đích và nội dung truyền**.

### 10.1. Quy trình với một request đáng ngờ

1. Trong Network, chọn request và ghi **timestamp** so với thao tác consent.
2. Xem **Request URL, method, status, initiator, redirect chain**. Chuỗi chuyển hướng có thể dẫn qua nhiều domain.
3. Xem **Request Headers** (đặc biệt `Cookie`, `Referer`, các header do app thêm), **Query String Parameters** và **Request Payload**.
4. Xem **Response Headers** (`Set-Cookie`, chính sách cache, redirect), khi trình duyệt cung cấp.
5. Xem tab **Initiator** hoặc call stack nếu có, truy ngược tới script/tag khởi phát.
6. Đối chiếu request với danh mục vendor và mục đích đã lập trước.
7. Xác minh có request xảy ra trước banner, trước click, sau click, sau rút lại hay do timer chạy trễ.
8. Nếu thiếu căn cứ, xem mã cấu hình tag manager hoặc log phía máy chủ được phân quyền để xác định hoạt động thực tế.

Một request `200 OK` không chứng minh “consent hợp lệ”; một request bị `blocked` bởi trình duyệt cũng không chứng minh ứng dụng đã thực thi đúng lựa chọn của người dùng. Phải xét **vì sao** request có hoặc không xảy ra.

### 10.2. Các trường hợp quan sát dễ nhầm

| Điều quan sát | Không thể kết luận ngay | Cần kiểm tra thêm |
|---|---|---|
| Không xuất hiện analytics cookie | Không có tracking. | Fetch/beacon, định danh trong storage khác, server-side forwarding. |
| Có tải JavaScript của vendor | Dữ liệu cá nhân chắc chắn đã được gửi. | SDK khởi tạo hay chỉ tải code; request khác, cookie, payload. |
| Có request tới host vendor | Hệ thống chắc chắn vi phạm consent. | Mục đích, payload, trạng thái, cơ sở xử lý và cấu hình vendor. |
| Có cookie `HttpOnly` | Cookie luôn thiết yếu hoặc an toàn về consent. | Tác dụng thực tế, mục đích, thời điểm ghi, bên nhận. |
| Không thấy request trên DevTools | Không có xử lý ở backend. | Proxy, tag server-side, collector và bản ghi nhận của nhà cung cấp. |
| Không thấy banner trên phiên đang dùng | Trang không có cơ chế consent. | Consent đã lưu, vùng pháp lý, thử nghiệm A/B, thiết bị và cài đặt trình duyệt. |

## 11. Kiểm tra Cookies và các kho dữ liệu trình duyệt

### 11.1. Cookie

Trong **Application/Storage → Cookies**, chú ý:

- **Name và Value:** Chỉ ghi giá trị giả hoặc đã giảm chi tiết trong bằng chứng kiểm thử.
- **Domain và Path:** Cookie được gửi theo phạm vi nào, có bao phủ nhiều subdomain không?
- **Expires / Max-Age:** Cookie phiên hay thời hạn dài; thời hạn có phù hợp mục đích đã công bố không?
- **SameSite:** Cách browser hạn chế cookie trong một số bối cảnh cross-site.
- **Secure:** Cookie chỉ được gửi qua kết nối HTTPS khi áp dụng thuộc tính này.
- **HttpOnly:** Ngăn JavaScript trên trang đọc cookie bằng `document.cookie`; vẫn có thể gửi qua HTTP request phù hợp.
- **Partitioned hoặc cơ chế phân vùng storage:** Có thể thay đổi cách cookie bên thứ ba hoạt động; phụ thuộc trình duyệt và hỗ trợ.
- **Thời điểm tạo và cập nhật:** So với các thao tác đồng ý/từ chối/rút lại.

Các thuộc tính như `Secure`, `HttpOnly`, `SameSite` hỗ trợ bảo mật và kiểm soát trình duyệt, **không tự thay thế quyết định consent và mục đích sử dụng**.

### 11.2. Local Storage, Session Storage và IndexedDB

Một số CMP và SDK lưu lựa chọn, ID hoặc dữ liệu chờ gửi tại đây. Tìm những key được mô tả trong tài liệu tích hợp, đồng thời xem các entry mới xuất hiện sau từng hành động. Không mặc định một key có tên “consent” cho thấy chính sách được thực thi đúng: giá trị có thể cũ, bị parser hiểu sai, hoặc không được tất cả SDK tôn trọng.

### 11.3. Service Worker và cache

Service Worker có thể can thiệp request và lưu dữ liệu ngoài luồng trang đơn giản. Khi quan sát không khớp với Network, kiểm tra worker đang kiểm soát trang hay không, cache và hàng đợi background sync nếu có. Cẩn thận: **bỏ qua hoặc tắt service worker** giúp cô lập nguyên nhân nhưng có thể làm khác hành vi thực tế; cần một lượt kiểm thử giữ nguyên cấu hình người dùng bình thường.

## 12. Kiểm thử nội dung nhúng và phía bên thứ ba

Video, bản đồ, mạng xã hội và widget chat có thể tạo request ngay khi iframe được tải, dù người dùng chưa tương tác với nội dung. Nếu thuộc tính dữ liệu hoặc hành vi yêu cầu lựa chọn trước, thiết kế có thể dùng **placeholder** và chỉ tạo iframe sau khi đủ điều kiện.

Ví dụ cấu trúc ý tưởng:

~~~text
Trước lựa chọn:
[Video chưa được tải] [Xem thông tin riêng tư] [Cho phép tải video]

Sau khi người dùng chấp nhận phù hợp:
[iframe video được tạo và tải]
~~~

**Cần kiểm tra:** `iframe.src`, request khi render, cookie của domain bên thứ ba, chuyển hướng, chế độ nhúng “tăng cường quyền riêng tư” của nhà cung cấp, script tự động tạo iframe và hành vi khi người dùng thu hồi.

Nếu một iframe cần thiết cho dịch vụ được người dùng chủ động yêu cầu, quyết định thiết kế có thể khác. Hãy phân tích **mục đích và điều kiện xử lý** thay vì áp dụng máy móc “không có bất kỳ request bên thứ ba nào”.

## 13. Giới hạn của thử nghiệm chỉ ở phía trình duyệt

Một ứng dụng có thể gửi event tới **server của chính mình**, sau đó server mới chuyển dữ liệu tới nền tảng analytics hoặc quảng cáo. Khi đó, Network của người dùng chỉ thấy request first-party như:

~~~text
POST https://app.example.test/events
{
  "event": "page_view",
  "session": "demo-session"
}
~~~

Đây là ví dụ giả định. Việc host là first-party **không chứng minh** dữ liệu không được chuyển đi. Để kiểm tra đầy đủ:

1. Xác định endpoint nhận sự kiện và mã xử lý phía máy chủ.
2. Kiểm tra điều kiện consent được truyền, xác nhận và áp dụng tại server trước khi chuyển tiếp.
3. Quan sát log hoặc bộ thu test có quyền, sử dụng event giả và không kèm dữ liệu người thật.
4. Xác minh vendor nào nhận event trước/sau lựa chọn, dữ liệu nào được gửi, cơ chế retry/hàng đợi và thời điểm ngừng gửi sau thu hồi.
5. Kiểm tra luồng gửi theo batch, job bất đồng bộ hoặc message queue, không chỉ request trực tiếp từ browser.

**DevTools cung cấp chứng cứ mạnh về hành vi phía client, nhưng không đủ để kết luận toàn bộ hành vi tracking server-side.** Cần phối hợp chủ sở hữu backend, tag manager và bên quản lý vendor khi hệ thống dùng đo lường phía máy chủ.

## 14. Tự động hóa bằng Playwright

Tự động hóa có ích cho **kiểm thử hồi quy**: khi sửa banner, thay SDK, thêm thẻ marketing hoặc đổi tag manager, có thể phát hiện việc gửi sự kiện trái trạng thái consent.

### 14.1. Nguyên tắc của một kiểm thử đáng tin cậy

- Tạo **browser context mới** cho từng kịch bản; trạng thái tài khoản trên server cũng phải được đặt lại trong môi trường thử khi cần.
- Gắn listener **trước khi điều hướng** để quan sát request từ giây đầu tiên.
- Kiểm tra **host, loại request và payload** theo danh sách đã duyệt; không chỉ tìm chuỗi `analytics` trong URL.
- Đồng bộ hóa bằng tín hiệu **ứng dụng và SDK đã hoàn tất khởi tạo**; nếu chỉ kiểm tra ngay sau nút click, các request gửi trễ có thể bị bỏ sót.
- Thử tiếp qua điều hướng, tương tác và tải lại; kết hợp kiểm tra cookie/storage và trạng thái phía server.
- Không coi một kiểm thử front-end duy nhất là chứng nhận quyền riêng tư toàn hệ thống.

### 14.2. Ví dụ: từ chối analytics/marketing không gửi request

Đoạn mã sau là **mẫu Playwright TypeScript**, dùng domain và selector hư cấu. Để chạy, hệ thống thử nghiệm cần cung cấp nút và `data-testid` tương ứng. Danh sách host cần được thay bằng inventory vendor thực tế; chính sách sản phẩm xác định yêu cầu nào thực sự phải bị ngăn.

~~~ts
import { test, expect } from "@playwright/test";

const optionalHosts = new Set([
  "analytics.vendor.example",
  "ads.vendor.example",
]);

test("không gửi tracking tùy chọn khi chưa consent và sau từ chối", async ({
  browser,
}) => {
  const context = await browser.newContext({
    storageState: { cookies: [], origins: [] },
  });

  const observedOptionalRequests: string[] = [];

  // Bắt sự kiện trước khi page.goto để không bỏ lỡ request đầu tiên.
  context.on("request", (request) => {
    const url = new URL(request.url());
    if (optionalHosts.has(url.hostname)) {
      observedOptionalRequests.push(request.url());
    }
  });

  const page = await context.newPage();
  await page.goto("http://localhost:3000");

  // Marker do ứng dụng kiểm thử cung cấp: tất cả nhánh khởi tạo
  // cần kiểm tra đã hoàn thành, kể cả lazy-load chính.
  await expect(page.getByTestId("telemetry-boot-complete")).toBeVisible();
  await expect(page.getByRole("dialog", { name: /cookie|quyền riêng tư/i }))
    .toBeVisible();

  expect(observedOptionalRequests).toEqual([]);

  await page.getByRole("button", { name: /từ chối tùy chọn/i }).click();
  await expect(page.getByTestId("consent-saved")).toBeVisible();

  // Tạo hành động có khả năng phát sự kiện; chờ các tác vụ thử nghiệm
  // kết thúc theo tín hiệu của ứng dụng, không chỉ chờ một khoảng tùy ý.
  await page.getByRole("link", { name: /sản phẩm/i }).click();
  await expect(page.getByTestId("telemetry-boot-complete")).toBeVisible();
  expect(observedOptionalRequests).toEqual([]);

  await context.close();
});
~~~

**Giới hạn của mẫu:** Đây là khung minh họa, chưa bao phủ việc ghi localStorage/IndexedDB, request cùng domain first-party, beacon trễ, nội dung request, chuyển hướng qua vendor, sự kiện gửi từ backend hay mọi hành vi của service worker. `telemetry-boot-complete` phải là marker đáng tin cậy do ứng dụng cung cấp trong môi trường thử nghiệm; một marker hiện quá sớm làm test qua sai. Không dùng host ví dụ này làm dữ liệu sản xuất.

### 14.3. Mở rộng ma trận tự động

Một bộ test thực tế nên có:

| Test ID | Trạng thái | Thao tác | Điều cần khẳng định |
|---|---|---|---|
| C-01 | Fresh / chưa chọn | Mở trang và tương tác cơ bản | Không có hoạt động tracking tùy chọn trái chính sách. |
| C-02 | Từ chối tất cả | Điều hướng, tải lại | Không gửi event thuộc mục đích từ chối; chức năng thiết yếu vẫn hoạt động. |
| C-03 | Chỉ analytics | Tạo sự kiện trang | Analytics được phép; marketing không được phép. |
| C-04 | Chỉ marketing | Tạo sự kiện trang | Hoạt động đúng với mục đích đã được chấp nhận. |
| C-05 | Chấp nhận tất cả | Tạo hành động hợp lệ | Sự kiện theo thiết kế; không gửi trường ngoài mục đích. |
| C-06 | Đã chấp nhận rồi rút lại | Phát sinh sự kiện mới, tải lại | Không tiếp tục gửi hoạt động đã bị thu hồi. |
| C-07 | Trạng thái đã lưu | Mở tab mới / đăng nhập / chuyển trang | Áp dụng lựa chọn theo đặc tả. |
| C-08 | Cookie hoặc storage hỏng/hết hạn | Tải trang | Không tự mặc định đồng ý do lỗi parse. |
| C-09 | Mạng lỗi / offline / retry | Kết nối lại sau từ chối | Không “xả hàng đợi” sự kiện đã không còn được phép. |
| C-10 | Nội dung nhúng / iframe | Chưa cho phép và sau cho phép | Chỉ tải, truyền, lưu dữ liệu theo điều kiện áp dụng. |

### 14.4. Kết hợp kiểm thử thủ công và tự động

Test tự động tốt để phát hiện **thay đổi bất ngờ**; kiểm thử thủ công bằng DevTools giúp hiểu nguyên nhân, request ngoài inventory và tác động của cấu hình trình duyệt. Nên chạy trên ít nhất một cấu hình Chromium và, khi sản phẩm yêu cầu, trên các trình duyệt/thiết bị chính của người dùng. Nhớ kiểm thử **cả trường hợp bị chặn bởi trình duyệt và trường hợp không bị chặn** để phân biệt quyền riêng tư do ứng dụng thực thi với hành vi mặc định của browser.

## 15. Trường hợp đặc biệt và bẫy kiểm thử

### 15.1. Banner phụ thuộc khu vực địa lý

Có hệ thống hiển thị khác nhau theo khu vực hoặc cơ sở xử lý. Hãy ghi rõ khu vực giả lập, IP thử nghiệm, cấu hình server, ngôn ngữ và phiên bản banner. Không suy luận từ việc banner không hiện ở một IP rằng hệ thống không thu thập dữ liệu.

### 15.2. Global Privacy Control (GPC) và tín hiệu trình duyệt khác

Một số trình duyệt hoặc extension phát tín hiệu thể hiện lựa chọn quyền riêng tư như **Global Privacy Control**. Việc phải phản hồi ra sao phụ thuộc luật áp dụng và cấu hình sản phẩm. Nếu hệ thống tuyên bố hỗ trợ, kiểm tra request header/tín hiệu theo tài liệu, trạng thái lựa chọn trên giao diện và thực thi ở client/server. Không mặc nhiên coi GPC là thay thế phổ quát cho mọi hình thức đồng ý.

### 15.3. Consent có thời hạn và phiên bản

Khi mục đích xử lý, danh sách vendor hoặc chính sách thay đổi, có thể cần cập nhật trạng thái hoặc yêu cầu lựa chọn mới theo quy định áp dụng. Kiểm thử các bản ghi consent đã hết hạn, schema thay đổi và giá trị không parse được. **Lỗi định dạng** không được khiến hệ thống tự nới quyền xử lý tùy chọn.

### 15.4. CMP và tag manager tải theo thứ tự bất đồng bộ

Nếu SDK chạy trước khi CMP trả trạng thái, có thể có request ngoài mong đợi trong vài mili giây đầu. Capture phải bắt đầu trước `goto`, đồng thời thử mạng nhanh/chậm, cache nóng/lạnh và độ trễ tải script khác nhau để phát hiện race condition.

### 15.5. Trình duyệt chủ động chặn third-party cookie

Nếu Chrome/Firefox/Safari hoặc extension đã chặn một loại cookie, việc cookie không được ghi **không chứng minh** hệ thống đã chặn SDK khi không có consent. Có thể request vẫn gửi metadata, hoặc browser bảo vệ người dùng thay ứng dụng. Ghi rõ trạng thái bảo vệ tracking, phân vùng cookie và các hạn chế hiện hành trong môi trường thử nghiệm.

### 15.6. Event được gửi từ backend hoặc qua server-side tag manager

Trong trường hợp đó, không thể kết luận chỉ bằng `Application → Cookies`. Cần kiểm thử luồng truyền consent state, điều kiện forward ở backend và dữ liệu nhận tại điểm đích bằng môi trường được kiểm soát.

## 16. Ghi nhận bằng chứng mà không tạo thêm rủi ro quyền riêng tư

Một bài kiểm thử consent thường tạo HAR, screenshot, video hoặc trace DevTools. Chính **bằng chứng kiểm thử** có thể chứa cookie phiên, email, ID thiết bị, URL chứa token và payload tracking.

Mẫu hồ sơ tối thiểu:

~~~text
Test ID: C-03
Build: staging-2026.11.x (minh họa)
Browser/version: ghi cụ thể
Mode: profile thử nghiệm sạch, extension: không
Region/config: cấu hình kiểm thử đã chọn
Account: tài khoản giả, không ghi token
Initial consent: undecided
Action: consent analytics=true, marketing=false
Observed analytics endpoint: [host đã duyệt]
Observed marketing endpoint: none within covered window
Storage: chỉ các key đã xác nhận được phép
Backend forwarding: verified / not verified / not applicable
Result: PASS / FAIL / NEEDS INVESTIGATION
Evidence: HAR đã loại dữ liệu nhạy cảm, ảnh chụp đã giảm chi tiết
Owner / timestamp / ticket: ...
~~~

**Bảo vệ bằng chứng:** Tránh tải HAR gốc hoặc video chứa PII lên nơi chia sẻ rộng. Chỉ lưu thông tin đủ để tái lập, áp dụng quyền truy cập, thời hạn lưu và quy trình xóa thích hợp. Khi kiểm thử bên thứ ba, dùng tài khoản/văn bản/địa chỉ giả và endpoint sandbox nếu có; không gửi dữ liệu khách hàng thật để “xem pixel có chạy không”.

## 17. Quy trình điều tra khi phát hiện một request đáng ngờ

Ví dụ, trong trạng thái “Từ chối marketing”, Network vẫn ghi nhận một request sau khi tải trang.

1. **Xác nhận thời điểm:** Request xảy ra trước lựa chọn, sau từ chối hay từ cache/bản ghi của lần thử cũ?
2. **Xác định bên nhận:** Kiểm tra host, chuỗi redirect và quan hệ với vendor nào.
3. **Phân tích nội dung:** Có mang ID, URL trang, event, dữ liệu tài khoản, referrer, thông tin thiết bị hoặc cookie không?
4. **Truy nguồn:** Initiator là script/tag nào, được kích hoạt bởi mục đích nào, chạy trước hay sau khi CMP trả trạng thái?
5. **Phân biệt cấu hình:** Vendor có chế độ hạn chế nào? Có bằng chứng từ tài liệu cấu hình và payload thực tế hay chỉ dựa vào tên mode?
6. **Kiểm tra backend:** Có forwarding hoặc hàng đợi tiếp tục gửi sự kiện không? Đối chiếu theo dữ liệu thử nghiệm giả.
7. **Sửa tận nguồn:** Điều chỉnh điều kiện khởi tạo tag, consent propagation, trigger hoặc cơ chế xóa/hủy hàng đợi; cập nhật inventory và test hồi quy.
8. **Đánh giá tác động:** Nếu đã xảy ra thu thập trái chính sách, báo cho người phụ trách quyền riêng tư/an ninh theo quy trình của tổ chức để xác định phạm vi và xử lý cần thiết.

**Không nên “sửa” bằng cách chỉ ẩn request khỏi màn hình kiểm thử.** Lỗi cần được xử lý tại luồng phát sinh hoặc tại điểm chuyển tiếp dữ liệu.

## 18. Tình huống thực hành: kiểm thử trang thương mại điện tử

Một cửa hàng trực tuyến giả định có CMP với ba nhóm:

- **Thiết yếu:** đăng nhập, giỏ hàng và phiên giao dịch.
- **Analytics:** đo lượt xem và tương tác với danh sách sản phẩm.
- **Marketing:** đo quảng cáo và hành vi remarketing.

**Yêu cầu:** Người dùng vào trang sản phẩm lần đầu, không chọn consent; sau đó chỉ chấp nhận analytics. Cuối cùng, người dùng đổi ý và từ chối tất cả nhóm tùy chọn.

### Bước 1: Trước lựa chọn

Kiểm tra request danh mục, tài nguyên giao diện và cookie phiên cần thiết. Các tag marketing/analytics thuộc loại cần chờ đồng ý không được thu thập/gửi/lưu trái với chính sách. Lưu capture Network bắt đầu từ điều hướng đầu tiên.

### Bước 2: Chỉ bật analytics

Bật analytics trong cài đặt. Mở sản phẩm và chuyển sang sản phẩm khác. Đối chiếu request với inventory: sự kiện analytics được phép xuất hiện, nhưng quảng cáo/remarketing không được tự bật. Kiểm tra `client_id`, `user_id`, URL và các field được gửi có cần thiết không.

### Bước 3: Rút lại

Tắt analytics. Tiếp tục điều hướng sản phẩm; kiểm tra không còn phát sinh hoạt động đã bị thu hồi, kể cả request gửi muộn sau khi offline/online hoặc sau khi reload. Kiểm tra dữ liệu đã lưu và quy trình backend/vendor theo thiết kế.

### Bước 4: Báo cáo

Ghi PASS/FAIL theo từng mục đích và từng trạng thái. Nếu phát hiện lỗi, đính kèm request mẫu đã loại dữ liệu nhạy cảm, timestamp, initiator, trạng thái consent, phiên bản build, mức độ ảnh hưởng và bước tái lập. Tạo test tự động để tránh lỗi quay lại khi thêm chiến dịch mới.

## 19. Checklist kiểm thử trước khi phát hành

- [ ] Có inventory cookie, SDK, pixel, iframe, storage, endpoint và mục đích của từng hoạt động.
- [ ] Đã xác định trạng thái consent dự kiến cho từng khu vực và ngữ cảnh sản phẩm cần kiểm tra.
- [ ] Capture bắt đầu trước khi tải trang trên một phiên trình duyệt sạch.
- [ ] Đã kiểm tra trạng thái **chưa chọn** và **từ chối**, bao gồm tương tác/tải lại.
- [ ] Đã kiểm tra đồng ý theo từng mục đích, không chỉ nút “Chấp nhận tất cả”.
- [ ] Đã kiểm tra **thay đổi và rút lại** lựa chọn, bao gồm event trễ và retry khi liên quan.
- [ ] Đã kiểm tra Network `Fetch/XHR`, image/pixel, beacon, script, iframe và redirect.
- [ ] Đã kiểm tra Cookies, Local/Session Storage, IndexedDB và service worker nếu liên quan.
- [ ] Đã xem **payload/initiator**, không kết luận chỉ từ tên cookie hoặc host.
- [ ] Đã kiểm tra sự khác biệt do extension, cấu hình chặn tracking và cache.
- [ ] Đã kiểm tra luồng server-side forwarding bằng dữ liệu thử nghiệm khi có.
- [ ] Đã kiểm tra chế độ hết hạn, cookie consent lỗi, đổi tài khoản, đổi tab/trình duyệt theo phạm vi sản phẩm.
- [ ] Đã kiểm thử chức năng thiết yếu vẫn chạy khi người dùng từ chối tùy chọn.
- [ ] Đã có bằng chứng và báo cáo giảm thiểu dữ liệu, phân quyền và giới hạn lưu giữ.
- [ ] Đã chuyển lỗi thành test hồi quy và cập nhật inventory khi thêm vendor/SDK mới.

## 20. Ghi nhớ

**Kiểm thử consent không phải kiểm tra xem banner có xuất hiện hay cookie có biến mất.** Cần đối chiếu lựa chọn của người dùng với những gì trình duyệt và hệ thống thực sự **lưu, đọc, gửi và tiếp tục xử lý**. DevTools giúp quan sát Network và Storage theo từng thời điểm; Playwright giúp kiểm tra hồi quy ở nhiều trạng thái; kiểm tra backend/vendor bổ sung phần mà trình duyệt không nhìn thấy.

Nguyên tắc xuyên suốt là Privacy by Design: xác định mục đích trước, chỉ thu thập dữ liệu cần thiết, kiểm soát theo lựa chọn phù hợp, minh bạch với người dùng, tôn trọng thay đổi và rút lại, bảo vệ dữ liệu được chia sẻ và có quy trình lưu giữ/xóa theo nghĩa vụ áp dụng.

### Tài liệu tham khảo và thực hành thêm

- **Chrome DevTools — Network panel:** quan sát request, initiator, response, payload, timing và xuất HAR. https://developer.chrome.com/docs/devtools/network/
- **Chrome DevTools — Application panel:** xem và quản lý cookie, storage, cache, service worker. https://developer.chrome.com/docs/devtools/application/
- **MDN — HTTP cookies:** khái niệm cookie và các thuộc tính `SameSite`, `Secure`, `HttpOnly`. https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies
- **MDN — Web Storage API:** cách hoạt động của localStorage và sessionStorage. https://developer.mozilla.org/en-US/docs/Web/API/Web_Storage_API
- **Playwright — Network:** quan sát request và response trong bài kiểm thử. https://playwright.dev/docs/network
- **Playwright — Browser contexts:** tạo môi trường trình duyệt độc lập cho từng kịch bản. https://playwright.dev/docs/browser-contexts
- **Global Privacy Control — trang dự án:** thông tin về tín hiệu lựa chọn quyền riêng tư. https://globalprivacycontrol.org/

Các tài liệu trên hướng dẫn kỹ thuật hoặc mô tả cơ chế liên quan. Kết luận tuân thủ cần dựa vào mục đích xử lý, chính sách triển khai, quy định hiện hành của khu vực áp dụng và kết quả đánh giá thực tế.
