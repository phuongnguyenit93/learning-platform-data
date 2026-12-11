# Chạy ma trận trình duyệt có chủ đích và lưu thông tin tái hiện

Một giao diện web có thể hoạt động đúng trên trình duyệt này nhưng sai trên trình duyệt khác. Khác biệt có thể đến từ engine kết xuất, phiên bản trình duyệt, hệ điều hành, kích thước màn hình, cách nhập liệu, ngôn ngữ, dữ liệu lưu trong phiên hoặc điều kiện mạng. Vì vậy, kiểm thử giao diện cần một ma trận trình duyệt được lựa chọn có chủ đích và một cách ghi nhận đủ chi tiết để người khác tái hiện được kết quả.

Trong quy trình kiểm thử và bảo trì, ma trận giúp nhóm biết tổ hợp nào cần chạy ở mỗi lần phát hành, tổ hợp nào cần kiểm tra định kỳ và bằng chứng nào phải lưu khi có lỗi. Mục tiêu không phải chạy mọi tổ hợp có thể tưởng tượng ra. Mục tiêu là bao phủ rủi ro quan trọng, phát hiện sớm sai khác và giữ cho mỗi kết quả kiểm thử có thể truy vết.

## 1. Xác định phạm vi hỗ trợ trước khi lập ma trận

Trước hết, xác định sản phẩm cam kết hỗ trợ những trình duyệt và nền tảng nào. Nguồn thông tin nên gồm chính sách hỗ trợ của sản phẩm, dữ liệu sử dụng thực tế, yêu cầu của khách hàng, các tích hợp đặc thù và lịch sử lỗi. Nếu chưa có chính sách rõ ràng, nhóm cần thống nhất phạm vi với người phụ trách sản phẩm và ghi lại quyết định đó. Không nên suy ra phạm vi hỗ trợ chỉ từ những trình duyệt đang có sẵn trên máy kiểm thử.

Khi chọn phạm vi, hãy xem xét các yếu tố sau:

- **Mức độ sử dụng:** trình duyệt, hệ điều hành và loại thiết bị nào đang chiếm phần lớn lưu lượng thực tế.
- **Mức độ quan trọng của luồng:** đăng nhập, điều hướng, gửi biểu mẫu, tải tệp hoặc thao tác cốt lõi có hậu quả lớn nếu thất bại.
- **Rủi ro tương thích:** engine khác nhau, phiên bản tối thiểu còn được hỗ trợ, API web mới, CSS mới hoặc hành vi điều khiển biểu mẫu có khác biệt đáng kể.
- **Đặc điểm thiết bị:** màn hình nhỏ, mật độ điểm ảnh cao, bàn phím cảm ứng, thao tác chạm, xoay màn hình hoặc giới hạn bộ nhớ.
- **Điều kiện triển khai:** cấu hình tính năng, dịch vụ bên thứ ba, xác thực, chính sách cookie và môi trường mạng có thể làm thay đổi hành vi.

Phân biệt tên trình duyệt với engine. Chrome và Edge thường dùng Chromium, Firefox dùng Gecko, còn Safari dùng WebKit. Kiểm thử trên nhiều sản phẩm cùng dùng Chromium vẫn có giá trị khi sản phẩm có tích hợp riêng hoặc chính sách triển khai khác nhau, nhưng không tạo ra mức đa dạng engine tương đương với việc kiểm tra Firefox hay Safari. Tương tự, chạy WebKit trong một công cụ tự động không chứng minh rằng mọi phiên bản Safari thực tế đều hoạt động giống hệt; các luồng quan trọng trên Safari nên được xác minh trên thiết bị và hệ điều hành Apple được hỗ trợ.

## 2. Thiết kế ma trận theo rủi ro

Một tổ hợp kiểm thử là tập hợp các giá trị của những chiều có ảnh hưởng đến giao diện. Những chiều thường gặp gồm:

| Chiều | Giá trị cần cân nhắc | Vì sao cần ghi nhận |
|---|---|---|
| Trình duyệt và engine | Tên sản phẩm, engine, phiên bản chính xác | Khác biệt về API, CSS, JavaScript và cách kết xuất |
| Hệ điều hành | Tên, phiên bản, bản cập nhật | Font, quyền hệ thống, bàn phím và hành vi cửa sổ có thể khác |
| Thiết bị và màn hình | Máy tính/điện thoại/máy tính bảng, kích thước viewport, DPR, hướng màn hình | Bố cục đáp ứng, vùng chạm, tràn nội dung và độ nét |
| Cách nhập liệu | Chuột, bàn phím, cảm ứng, bàn phím ảo | Focus, hover, thứ tự tab và thao tác điều khiển |
| Ngôn ngữ và vùng | Locale, múi giờ, định dạng ngày, số và tiền tệ | Độ dài chuỗi, sắp xếp, định dạng và nội dung theo vùng |
| Trạng thái ứng dụng | Vai trò người dùng, quyền, cookie, local storage, dữ liệu ban đầu | Điều kiện đầu vào và khả năng tái hiện |
| Điều kiện chạy | Mạng, độ trễ, chế độ ngoại tuyến, feature flag | Tải tài nguyên, timeout và nhánh giao diện được bật |
| Trợ năng và hiển thị | Zoom, chế độ tương phản, reduced motion, điều hướng bàn phím | Khả năng sử dụng và tính ổn định của giao diện |

Không phải chiều nào cũng cần nhân với mọi chiều khác. Nếu kết hợp sáu trình duyệt, bốn hệ điều hành, ba kích thước màn hình, hai locale và ba điều kiện mạng, số tổ hợp đã là 432 trước khi tính vai trò người dùng và dữ liệu. Hãy giảm số tổ hợp bằng cách phân tầng theo rủi ro:

1. **Nhóm bắt buộc (P0):** các tổ hợp phổ biến nhất, luồng kinh doanh trọng yếu, engine khác nhau và nền tảng có rủi ro cao. Chạy trong kiểm tra phát hành hoặc pipeline chính.
2. **Nhóm mở rộng (P1):** phiên bản tối thiểu còn hỗ trợ, trình duyệt hoặc thiết bị có lượng sử dụng đáng kể, locale quan trọng và các điều kiện mạng đại diện. Chạy theo lịch hoặc trước mốc phát hành phù hợp.
3. **Nhóm theo yêu cầu (P2):** tổ hợp ít phổ biến, cấu hình đặc biệt hoặc tổ hợp chỉ liên quan đến một tính năng. Chạy khi thay đổi chạm đến khu vực đó, khi có báo cáo lỗi hoặc trong đợt kiểm thử chuyên sâu.

Ví dụ minh họa dưới đây chỉ là điểm khởi đầu. Nhóm cần thay tên nền tảng và mức ưu tiên theo chính sách hỗ trợ cũng như dữ liệu của sản phẩm.

| ID | Trình duyệt / engine | Nền tảng và cấu hình | Ưu tiên | Mục đích |
|---|---|---|---|---|
| B01 | Chrome phiên bản hiện hành / Chromium | Windows, desktop, viewport phổ biến, chuột và bàn phím | P0 | Luồng chính trên nền tảng sử dụng rộng |
| B02 | Firefox phiên bản hiện hành / Gecko | Windows hoặc Linux được hỗ trợ, desktop | P0 | Bao phủ engine khác Chromium |
| B03 | Safari phiên bản hiện hành / WebKit | macOS, desktop | P0 | Kiểm tra Safari trên nền tảng Apple |
| B04 | Safari / WebKit | iPhone, viewport di động, thao tác chạm | P0 | Điều hướng, biểu mẫu và bố cục di động |
| B05 | Chrome / Chromium | Android, điện thoại, thao tác chạm | P0 hoặc P1 | Kiểm tra thiết bị Android thực tế |
| B06 | Edge / Chromium | Windows, desktop | P1 | Xác minh sản phẩm trình duyệt được hỗ trợ và tích hợp liên quan |
| B07 | Trình duyệt ở phiên bản tối thiểu được hỗ trợ | Nền tảng tương ứng | P1 | Phát hiện việc vô tình dùng API hoặc CSS quá mới |

Với mỗi dòng, hãy xác định bộ kiểm thử áp dụng. Một ma trận có ích phải trả lời được: tổ hợp này chạy bộ test nào, ở bước nào của pipeline, ai chịu trách nhiệm và điều kiện nào khiến tổ hợp được thêm hoặc bỏ.

### Chọn tổ hợp mà không bỏ sót rủi ro

Khi số chiều lớn, có thể dùng kiểm thử cặp (pairwise) để chọn tập tổ hợp sao cho các cặp giá trị quan trọng xuất hiện ít nhất một lần. Cách này giảm số lần chạy so với tích Descartes đầy đủ, nhưng không thay thế phân tích rủi ro. Những cặp có hậu quả cao vẫn cần được chỉ định trực tiếp, chẳng hạn Safari trên iPhone với luồng tải tệp, hoặc phiên bản tối thiểu của trình duyệt với trang sử dụng API mới.

Đừng chỉ kiểm tra trang chủ. Chọn các luồng đại diện cho hành vi người dùng: đăng nhập và đăng xuất, điều hướng giữa các trang, gửi biểu mẫu có xác thực, tìm kiếm và lọc, tải lên hoặc tải xuống tệp, phân trang, thông báo lỗi, trạng thái rỗng, và phục hồi sau mất mạng nếu sản phẩm hỗ trợ. Với mỗi luồng, kiểm tra cả trạng thái thành công và lỗi có thể xảy ra.

## 3. Chuẩn hóa cấu hình trước khi chạy

Một kết quả chỉ có thể so sánh khi các điều kiện đầu vào được kiểm soát. Trước mỗi lần chạy, xác định và ghi nhận:

- Mã commit hoặc phiên bản build, URL môi trường và cấu hình triển khai.
- Tên trình duyệt, phiên bản đầy đủ, engine nếu biết, hệ điều hành và phiên bản hệ điều hành.
- Thiết bị, viewport theo CSS pixel, device pixel ratio, hướng màn hình và mức zoom.
- Locale, múi giờ, ngôn ngữ giao diện và định dạng vùng.
- Vai trò tài khoản, quyền truy cập, trạng thái xác thực và dữ liệu kiểm thử.
- Feature flag, cấu hình dịch vụ, trạng thái cookie và storage có liên quan.
- Điều kiện mạng, proxy hoặc VPN nếu có, độ trễ và giới hạn băng thông khi được mô phỏng.
- Thời điểm chạy và múi giờ của máy chạy test.

Nên tạo dữ liệu kiểm thử bằng fixture hoặc bước chuẩn bị có thể lặp lại. Tránh phụ thuộc vào tài khoản dùng chung có trạng thái thay đổi do người khác thao tác. Mỗi test nên tự chuẩn bị dữ liệu cần thiết, dùng định danh riêng khi chạy song song và dọn dữ liệu sau khi hoàn tất. Nếu lỗi chỉ xuất hiện với dữ liệu đã tồn tại lâu ngày, hãy lưu cách tạo trạng thái đó thay vì chỉ ghi “dùng dữ liệu cũ”.

Đối với kiểm thử tự động, khóa phiên bản runtime và trình duyệt trong môi trường CI, đồng thời lưu phiên bản của công cụ kiểm thử. Ví dụ cấu hình Playwright có thể chia dự án theo engine và thiết bị như sau:

```ts
import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  use: {
    baseURL: process.env.BASE_URL,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
  },
  projects: [
    {
      name: 'chromium-desktop',
      use: { ...devices['Desktop Chrome'], browserName: 'chromium' },
    },
    {
      name: 'firefox-desktop',
      use: { ...devices['Desktop Firefox'], browserName: 'firefox' },
    },
    {
      name: 'webkit-desktop',
      use: { ...devices['Desktop Safari'], browserName: 'webkit' },
    },
    {
      name: 'webkit-mobile',
      use: { ...devices['iPhone 13'], browserName: 'webkit' },
    },
  ],
});
```

Đây là ví dụ minh họa cho cách tổ chức project. Tên thiết bị trong bộ mô tả chỉ cung cấp cấu hình giả lập viewport và đặc tính thiết bị; nó không thay thế kiểm thử trên điện thoại thật. Playwright WebKit cũng không phải phép đo trực tiếp cho mọi bản Safari. Với yêu cầu tương thích Safari quan trọng, hãy bổ sung bước chạy trên Safari thật ở phiên bản macOS hoặc iOS được hỗ trợ. Trong CI, ghi lại phiên bản Playwright, image hệ điều hành và phiên bản browser binary để lần chạy sau có thể tái lập.

## 4. Thực thi ma trận trong quy trình kiểm thử

Hãy chạy theo tầng để nhận phản hồi sớm và kiểm soát chi phí:

1. Khi tạo pull request, chạy smoke test trên một tập P0 nhỏ: trang tải được, đăng nhập, điều hướng và một luồng quan trọng.
2. Sau khi hợp nhất hoặc triển khai lên môi trường kiểm thử, chạy bộ hồi quy P0 trên các engine chính.
3. Theo lịch hoặc trước phát hành, chạy P1, kiểm thử responsive, locale, điều kiện mạng và thiết bị đại diện.
4. Khi có thay đổi ảnh hưởng riêng đến một khu vực, bổ sung tổ hợp P2 liên quan và kiểm thử khám phá có mục tiêu.

Có thể chạy song song để giảm thời gian, nhưng mỗi worker cần có dữ liệu và phiên riêng. Không để hai worker cùng sửa một bản ghi, dùng chung một hộp thư thử nghiệm hoặc ghi đè cùng một tệp tải xuống. Nếu hệ thống kiểm thử dùng chung tài nguyên, giới hạn mức song song hoặc cấp namespace riêng cho từng lần chạy.

Đặt timeout theo hành vi thực tế và môi trường, không tăng timeout vô hạn để che lỗi. Retry có thể giúp nhận diện lỗi không ổn định, nhưng không được biến một lần thất bại thành kết quả xanh mà không lưu dấu vết. Khi test thất bại rồi thành công ở lần retry, đánh dấu đó là tín hiệu flaky cần điều tra; ghi số lần thử, lỗi ban đầu và kết quả cuối. Không tự động bỏ qua test lỗi kéo dài mà không có người phụ trách và thời hạn xử lý.

Pipeline nên lưu kết quả theo từng project, từng trình duyệt và từng test. Khi một tổ hợp thất bại, người đọc cần biết chính xác dòng ma trận nào bị ảnh hưởng. Báo cáo tổng hợp “browser suite failed” là chưa đủ để truy tìm nguyên nhân.

## 5. Ghi thông tin để người khác tái hiện lỗi

Khi phát hiện sai khác, hãy ghi lại ngay khi lỗi còn xuất hiện. Một báo cáo tốt cho phép người khác dựng lại cùng điều kiện, thực hiện đúng các bước và quan sát cùng kết quả. Tối thiểu cần có:

| Nhóm thông tin | Nội dung cần ghi |
|---|---|
| Định danh | Mã defect, thời điểm phát hiện, người báo cáo, mức độ ảnh hưởng |
| Bản chạy | Môi trường, URL, build/commit, nhánh hoặc mã phát hành |
| Trình duyệt | Tên, phiên bản đầy đủ, engine; hệ điều hành và phiên bản |
| Thiết bị | Loại thiết bị, viewport, DPR, hướng màn hình, zoom, phương thức nhập liệu |
| Trạng thái | Locale, múi giờ, vai trò tài khoản, quyền, feature flag, dữ liệu và trạng thái phiên |
| Điều kiện | Mạng, bước chuẩn bị, điều kiện tiên quyết và tần suất lỗi |
| Tái hiện | Các bước đánh số, kết quả mong đợi, kết quả thực tế |
| Bằng chứng | Ảnh chụp, video, trace, log console, lỗi mạng và mã tương quan nếu có |

Các bước tái hiện nên cụ thể và có thể thực hiện độc lập. Ví dụ, “mở trang rồi gửi biểu mẫu” còn thiếu dữ kiện. Có thể viết: “Đăng nhập bằng tài khoản có vai trò biên tập; mở mục Hồ sơ; đặt locale `vi-VN`; nhập một địa chỉ email hợp lệ vào trường Email; nhấn Lưu; quan sát thông báo và giá trị sau khi tải lại trang.” Nếu dữ liệu nhạy cảm, hãy dùng tài khoản và dữ liệu thử nghiệm đã được phê duyệt.

Mẫu ghi nhận sau đây có thể dùng trong ticket hoặc hệ thống quản lý defect:

```text
Tiêu đề:
Mã build / commit:
Môi trường và URL:
Ngày giờ phát hiện (kèm múi giờ):
Trình duyệt / phiên bản / engine:
Hệ điều hành / phiên bản:
Thiết bị / viewport / DPR / zoom:
Locale / múi giờ:
Tài khoản thử nghiệm / vai trò:
Feature flag / trạng thái dữ liệu:
Điều kiện mạng:

Điều kiện tiên quyết:
1.
2.

Các bước tái hiện:
1.
2.
3.

Kết quả mong đợi:
Kết quả thực tế:
Tần suất: luôn xảy ra / thỉnh thoảng / chỉ một lần
Tổ hợp khác đã thử và kết quả:
Bằng chứng đính kèm:
Console / network / trace:
Mức độ ảnh hưởng và luồng bị tác động:
Ghi chú về dữ liệu đã ẩn hoặc làm sạch:
```

Ảnh chụp nên thể hiện vùng giao diện liên quan và trạng thái trước hoặc sau thao tác. Video hữu ích khi lỗi phụ thuộc chuỗi tương tác, animation hoặc thời điểm tải. Trace và log giúp xác định request, selector, thời gian chờ và lỗi JavaScript. Khi đính kèm HAR, cookie, token, header xác thực hoặc dữ liệu cá nhân, phải loại bỏ thông tin bí mật trước khi chia sẻ. Không đưa mật khẩu hay token thật vào ticket, log hoặc ảnh chụp.

Nếu lỗi không tái hiện lại được, vẫn giữ thông tin lần chạy ban đầu. Ghi rõ số lần đã thử, môi trường đã thay đổi và bằng chứng còn lại. Đừng sửa báo cáo thành “không lỗi” chỉ vì lần chạy sau thành công; kết quả không ổn định cũng là dữ liệu cần điều tra.

## 6. Phân loại và điều tra sai khác giữa các trình duyệt

Khi nhận được báo cáo, trước tiên xác nhận build và tổ hợp có nằm trong phạm vi hỗ trợ hay không. Sau đó thử tái hiện với cùng dữ liệu, tài khoản, viewport và điều kiện mạng. Nếu có thể, chạy cùng test trên một tổ hợp đã biết là tốt để xác định lỗi chỉ xuất hiện ở một engine hay ở mọi môi trường.

Một trình tự điều tra hữu ích:

1. **Xác nhận điều kiện:** kiểm tra đúng build, phiên bản browser, hệ điều hành, locale, feature flag và trạng thái dữ liệu.
2. **Thu hẹp phạm vi:** xác định trang, component, thao tác và trạng thái nhỏ nhất làm lỗi xuất hiện.
3. **So sánh bằng chứng:** xem console, request thất bại, response, computed style, kích thước phần tử, focus và thứ tự sự kiện.
4. **Kiểm tra khác biệt nền tảng:** API chưa được hỗ trợ, cú pháp CSS, font, định dạng ngày, cookie, storage, quyền, CORS hoặc hành vi mặc định của control.
5. **Phân loại nguyên nhân:** lỗi sản phẩm, cấu hình môi trường, dữ liệu không hợp lệ, lỗi test hoặc lỗi không ổn định.
6. **Xác minh sửa lỗi:** chạy lại tổ hợp gây lỗi, các tổ hợp P0 liên quan và hồi quy cho khu vực bị ảnh hưởng.

Ví dụ, một nút có thể không bấm được trên màn hình cảm ứng vì giao diện chỉ hiển thị hành động khi hover. Một biểu mẫu có thể trông khác do font hệ thống hoặc control mặc định. Một ngày tháng có thể bị hiểu sai do locale hoặc múi giờ. Một request có thể chỉ thất bại khi cookie bị chặn hoặc khi trình duyệt áp dụng chính sách bảo vệ theo dõi. Cần dựa vào bằng chứng để xác định nguyên nhân; không nên kết luận chung chung rằng “trình duyệt không tương thích”.

Đối với test tự động, kiểm tra selector có phụ thuộc cấu trúc DOM mong manh hay không, thao tác có chờ đúng trạng thái hay không và dữ liệu có bị chia sẻ giữa test hay không. Phân biệt test flaky với defect sản phẩm bằng cách chạy lại có kiểm soát và so sánh trace. Nếu lỗi xuất hiện ổn định trên một tổ hợp được hỗ trợ, hãy mở hoặc cập nhật defect. Nếu chỉ test không ổn định, tạo công việc sửa test và theo dõi riêng; không dùng retry để che khuất vấn đề.

## 7. Bảo trì ma trận và bộ kiểm thử

Ma trận cần được xem xét định kỳ vì trình duyệt, hệ điều hành và hành vi người dùng thay đổi. Khi cập nhật ma trận, ghi lại lý do và ngày hiệu lực. Những tín hiệu cần xem xét gồm:

- Thay đổi trong chính sách hỗ trợ hoặc yêu cầu hợp đồng.
- Dữ liệu phân tích cho thấy trình duyệt hoặc thiết bị mới tăng mức sử dụng.
- Phiên bản trình duyệt sắp hết thời gian hỗ trợ hoặc đã bị ngừng hỗ trợ.
- Thay đổi lớn về engine, API web, CSS, xác thực hoặc chính sách quyền riêng tư.
- Defect lặp lại trên một tổ hợp hoặc một khu vực giao diện.
- Chi phí chạy tăng cao trong khi mức độ bao phủ không cải thiện tương ứng.

Khi bỏ một tổ hợp, lưu quyết định, người phê duyệt, ngày dừng và lý do. Khi thêm tổ hợp, nêu rủi ro hoặc yêu cầu mới mà tổ hợp đó bao phủ. Tránh giữ vô thời hạn các cấu hình không còn được hỗ trợ; đồng thời không loại bỏ một tổ hợp chỉ vì nó thường xuyên làm pipeline chậm nếu vẫn có người dùng hoặc cam kết hỗ trợ liên quan.

Bảo trì test suite cùng với ma trận: loại bỏ bước chờ cố định khi có thể chờ theo trạng thái; dùng locator ổn định gắn với vai trò hoặc nhãn; tạo dữ liệu độc lập; giữ assertion tập trung vào hành vi người dùng; và lưu bằng chứng khi thất bại. Theo dõi tỷ lệ flaky, thời gian chạy, tỷ lệ lỗi theo browser project và số defect được phát hiện. Các số liệu này giúp điều chỉnh ma trận dựa trên kết quả vận hành thay vì cảm tính.

## 8. Checklist trước khi kết thúc một đợt chạy

- [ ] Các tổ hợp được chạy khớp với phiên bản ma trận đã công bố.
- [ ] Build, trình duyệt, hệ điều hành, thiết bị và cấu hình đã được ghi nhận.
- [ ] Dữ liệu và tài khoản thử nghiệm được chuẩn bị theo cách có thể lặp lại.
- [ ] Kết quả được lưu theo từng trình duyệt, project và test.
- [ ] Test thất bại sau retry vẫn được ghi nhận để điều tra flaky.
- [ ] Defect có bước tái hiện, kết quả mong đợi, kết quả thực tế và bằng chứng phù hợp.
- [ ] Log và tệp đính kèm đã được làm sạch thông tin bí mật.
- [ ] Sửa lỗi đã được kiểm tra trên tổ hợp gây lỗi và các tổ hợp hồi quy liên quan.
- [ ] Thay đổi phạm vi ma trận có lý do, người chịu trách nhiệm và ngày hiệu lực.

Một ma trận trình duyệt tốt là tài liệu vận hành sống: nó liên kết phạm vi hỗ trợ, rủi ro, bộ test, pipeline và defect. Khi từng lần chạy đều lưu được cấu hình cùng bằng chứng tái hiện, nhóm có thể so sánh kết quả giữa các lần phát hành, điều tra lỗi nhanh hơn và bảo trì bộ kiểm thử dựa trên dữ liệu thực tế.
