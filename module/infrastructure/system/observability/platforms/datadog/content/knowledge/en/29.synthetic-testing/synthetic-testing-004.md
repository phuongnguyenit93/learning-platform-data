# Browser tests cho hành trình người dùng

Trang chủ trả HTTP 200 chưa chứng minh người dùng có thể đăng nhập, thêm sản phẩm vào giỏ hoặc hoàn tất checkout. JavaScript có thể lỗi sau khi trang tải, nút bị che ở màn hình nhỏ, hoặc API trả thành công nhưng UI không chuyển sang trạng thái xác nhận.

Browser test trong Datadog Synthetic Monitoring mô phỏng một hành trình trên trình duyệt và kiểm tra các điều kiện đã định nghĩa. Khi chạy định kỳ từ những vị trí đã chọn, nó tạo một phép đo chủ động cho luồng quan trọng, ngay cả khi chưa có người dùng thật đi qua luồng đó. [Browser Testing](https://docs.datadoghq.com/synthetics/browser_tests/).

Bài này xây dựng một hành trình checkout trong sandbox, từ thiết kế trạng thái đến ghi bước, assertion, điều kiện cảnh báo và điều tra kết quả. Mục tiêu là biết hành trình nào hỏng, hỏng ở đâu và cần nối thêm bằng chứng nào để vận hành ứng dụng.

## 1. Chọn đúng câu hỏi cho browser test

Một browser test nên trả lời một câu hỏi đủ cụ thể, chẳng hạn:

> Với tài khoản thử nghiệm hợp lệ, từ vị trí và cấu hình trình duyệt đã chọn, có thể đưa sản phẩm lab vào giỏ và nhận xác nhận checkout sandbox không?

Đây là một mẫu kiểm tra có điều kiện. Nó không chứng minh tất cả tài khoản, thiết bị, dữ liệu hay vùng mạng đều hoạt động tốt.

| Công cụ/tín hiệu | Câu hỏi phù hợp |
|---|---|
| API test | Endpoint có trả status, nội dung và thời gian phù hợp không? |
| Multistep API test | Chuỗi giao dịch ở lớp API có đi qua được các bước không? |
| Browser test | UI và các phụ thuộc có cùng tạo được kết quả người dùng mong đợi không? |
| RUM | Những người dùng thật đang trải nghiệm gì trên các thiết bị và hành trình thực tế? |
| APM, logs, metrics | Những thành phần bên trong liên quan đến thất bại hoặc độ trễ ra sao? |

Datadog cung cấp các loại Synthetic test khác nhau cho API, browser và ứng dụng mobile. Browser test có kích thước màn hình nhỏ vẫn là kiểm tra web trong trình duyệt; không tự trở thành kiểm thử binary Android/iOS native. [Synthetic test types](https://docs.datadoghq.com/getting_started/synthetics/).

Browser test cũng không phải load test. Một hành trình chạy định kỳ giúp phát hiện hỏng chức năng hoặc thay đổi hiệu năng trong điều kiện của nó; kiểm tra năng lực chịu tải cần kế hoạch và công cụ riêng.

## 2. Viết contract của hành trình trước khi ghi thao tác

Một contract nhỏ giúp tránh tạo bản ghi dài nhưng không biết điều kiện thành công là gì.

```text
Tên hành trình: Checkout sandbox cho sản phẩm lab
Môi trường: staging/lab
Điểm bắt đầu: URL đăng nhập của ứng dụng lab
Identity: tài khoản tổng hợp, quyền mua thử trong sandbox
Dữ liệu: sản phẩm cố định SYNTHETIC-DEMO, tồn kho lab có kiểm soát
Đường đi: login → catalog → details → cart → checkout sandbox
Thành công: có xác nhận mới của lần chạy, đúng sản phẩm và trạng thái
Side effects: chỉ dữ liệu sandbox, không thanh toán/giao hàng thật
Dọn dẹp: bỏ giỏ/đơn thử theo contract của hệ thống lab
Owner: nhóm chịu trách nhiệm luồng checkout
```

Các tên sản phẩm, URL và thuộc tính ở đây là quy ước cho ứng dụng thực hành, không phải trường mặc định Datadog tạo sẵn. Dùng domain lab của bạn; không ghi một giao dịch thật để thử xem recorder có hoạt động không.

### Biến hành trình thành các trạng thái có thể kiểm tra

```mermaid
flowchart LR
    A[Trang đăng nhập] -->|Gửi credentials lab| B[Catalog của tài khoản lab]
    B -->|Chọn sản phẩm demo| C[Trang details đúng sản phẩm]
    C -->|Thêm vào giỏ| D[Giỏ có đúng item và số lượng]
    D -->|Checkout sandbox| E[Xác nhận mới và trạng thái hợp lệ]
    E --> F[Dọn dữ liệu thử]
```

Mỗi mũi tên là một thao tác; mỗi nút cần có bằng chứng trạng thái. Click được nút chỉ chứng minh trình duyệt tương tác được với một phần tử. Điều kiện sau click mới chứng minh ứng dụng đã thực hiện bước nghiệp vụ mong muốn.

Một assertion chỉ tìm chữ “Success” ở bất kỳ đâu có thể vô tình khớp thông báo cũ hoặc một thành phần không liên quan. Tốt hơn là kiểm tra vùng xác nhận đúng, mã sản phẩm và trạng thái gắn với lần chạy nếu app cung cấp chúng.

### Giữ phạm vi vừa đủ để khoanh vùng

Không gộp đăng ký, xác minh email, sửa hồ sơ, mua hàng và hoàn tiền thành một test dài chỉ để bao phủ nhiều tính năng. Khi bước đầu hỏng, các khả năng phía sau chưa được kiểm tra. Chọn một luồng quan trọng và một điểm kết thúc rõ; các nhánh khác có thể thành tests riêng.

Nếu mọi test sau đăng nhập đều lặp lại cùng những bước login ổn định, có thể cân nhắc subtest tái sử dụng. Tuy nhiên, cần giữ một test thực sự đi qua login khi đó là chức năng cần giám sát; bỏ qua login bằng session chuẩn bị sẵn sẽ đổi phạm vi bằng chứng.

## 3. Chuẩn bị môi trường chạy và cấu hình test

Trong Synthetic Monitoring, tạo Browser test theo quyền tài khoản hiện có. Giao diện có thể thay đổi, nhưng những quyết định cấu hình cần ghi vẫn gồm URL bắt đầu, tên/tags, browsers/devices, locations, lịch chạy và alert conditions.

Ví dụ cấu hình lab:

| Thuộc tính | Giá trị minh họa | Lý do |
|---|---|---|
| Tên | `[lab] checkout sandbox - main flow` | Nhìn tên biết luồng và phạm vi |
| Starting URL | `https://shop.lab.example/login` | Thay bằng URL thực có quyền thử |
| Tags | `env:lab`, `service:web-checkout`, `team:storefront`, `journey:checkout` | Lọc kết quả và xác định owner |
| Browser/device đầu tiên | Một browser desktop được hỗ trợ | Tạo baseline trước khi mở rộng |
| Location đầu tiên | Một managed hoặc private location phù hợp | Giảm số biến khi debug ban đầu |
| Thông tin đăng nhập | Variables được bảo vệ, tài khoản lab | Không hard-code secret trong bản ghi |
| Lịch chạy | Chỉ bật sau khi manual run có ý nghĩa | Tránh lặp lỗi cấu hình và side effects |

Đường dẫn `.example` là placeholder minh họa, không phải website để chạy test. Các tag ở bảng là quy ước đề xuất của bài; chọn key/value phù hợp hệ thống đang quản lý.

### Managed location và private location có góc nhìn khác nhau

Managed locations phù hợp kiểm tra website truy cập được từ public internet. Private locations cho phép chạy phép thử từ mạng riêng hoặc vị trí tùy chỉnh, chẳng hạn ứng dụng staging nội bộ. Worker cần đường mạng tới ứng dụng và khả năng trao đổi cấu hình/kết quả với Datadog theo hướng dẫn triển khai. [Private locations](https://docs.datadoghq.com/synthetics/platform/private_locations/).

Một trang mở được trên laptop đang bật VPN chưa bảo đảm mở được từ location đã chọn. Khi bắt đầu, kiểm tra DNS, TLS, route, proxy và cơ chế truy cập của chính nơi chạy test. Không mở ứng dụng nội bộ ra internet chỉ để dùng managed location.

Vị trí trong mạng riêng và vị trí ngoài internet trả lời các câu hỏi khác nhau. Test nội bộ pass không chứng minh CDN/WAF/public DNS hoạt động; test public fail cũng chưa chứng minh backend bên trong đã hỏng.

### Chọn ma trận trình duyệt theo rủi ro

Ghi browser, screen size, locale/timezone và những cấu hình liên quan với hành trình. Nếu giá hoặc ngày hiển thị theo locale, assertion cần biết đang kiểm tra định dạng nào. Nếu luồng có menu responsive, kiểm thử desktop và màn hình nhỏ là hai biến thể cần được quan sát riêng.

Không nhân ngay mọi browser × device × location khi còn chưa có baseline. Chọn tổ hợp quan trọng với sản phẩm, chứng minh test đo đúng kết quả, rồi mở rộng từng chiều để hiểu khác biệt.

## 4. Ghi hành trình bằng recorder và thêm assertion

Datadog cho phép ghi các tương tác bằng recorder rồi chỉnh sửa hoặc thêm bước thủ công. Chỉ ghi những hành động cần cho luồng; các lần click nhầm, điều hướng thử và thao tác chuẩn bị trên máy cá nhân không nên trở thành phần của test.

Trước khi ghi login, bắt đầu với trạng thái chưa đăng nhập. Recorder có thể dùng session của trình duyệt cá nhân, làm màn hình sau login hiện sẵn và bỏ mất các bước cần chạy ở môi trường kiểm thử. Tài liệu hướng dẫn dùng chế độ incognito của recorder để tạo phiên ghi tách biệt. [Testing applications that require login](https://docs.datadoghq.com/synthetics/browser_tests/app-that-requires-login/).

Bản thiết kế cho ứng dụng lab:

| Bước | Thao tác | Bằng chứng cần kiểm tra |
|---|---|---|
| 1 | Mở URL bắt đầu | Form đăng nhập của đúng ứng dụng xuất hiện |
| 2 | Nhập username/password từ variables | Đúng fields nhận dữ liệu, không ghi secret thành literal |
| 3 | Click đăng nhập | Vùng catalog/tài khoản lab xuất hiện |
| 4 | Chọn sản phẩm demo | Trang details hiển thị mã `SYNTHETIC-DEMO` |
| 5 | Click thêm vào giỏ | Giỏ có đúng item, số lượng và dữ liệu lab dự kiến |
| 6 | Chọn checkout sandbox | Ứng dụng đi qua đúng luồng sandbox |
| 7 | Kiểm tra xác nhận | Vùng xác nhận chứa trạng thái và thông tin của giao dịch thử mới |
| 8 | Dọn dữ liệu nếu contract yêu cầu | Không để trạng thái lần này làm hỏng lần kế tiếp |

Tên bước nên mô tả ý nghĩa, chẳng hạn “Cart contains demo item”, thay vì chỉ “Click 5”. Điều này giúp người nhận cảnh báo hiểu thất bại đang chặn đoạn nào của hành trình.

Bản ghi cần kết thúc bằng một assertion xác nhận trạng thái mong đợi. Nếu có cleanup ở cuối, giữ assertion kết quả nghiệp vụ trước cleanup và thêm assertion cho trạng thái cuối thích hợp; đừng để việc xóa dữ liệu thành công che mất việc checkout thất bại. [Browser test steps](https://docs.datadoghq.com/synthetics/browser_tests/test_steps/).

## 5. Assertion phải kiểm tra kết quả, không chỉ sự hiện diện

Có thể dùng assertion về phần tử, nội dung, thuộc tính, URL hoặc điều kiện JavaScript tùy tình huống. Chọn loại đơn giản nhất biểu đạt được contract; không cần viết JavaScript nếu một assertion nội dung đã đủ.

Ví dụ ứng dụng lab cung cấp vùng xác nhận như sau:

```html
<section data-testid="checkout-confirmation"
         data-mode="sandbox"
         data-status="confirmed">
  <h1>Checkout complete</h1>
  <p data-testid="confirmed-product">SYNTHETIC-DEMO</p>
  <p data-testid="confirmation-id">LAB-824613</p>
</section>
```

Đây là HTML minh họa do app lab định nghĩa. `data-testid` không phải thuộc tính Datadog tự thêm. Mã xác nhận là động nên không assert literal `LAB-824613` cho mọi lần chạy.

Các mức bằng chứng:

| Assertion | Bắt được điều gì? | Khoảng trống còn lại |
|---|---|---|
| URL chứa đường dẫn confirmation | Đã điều hướng tới dạng URL dự kiến | Trang có thể chưa render đúng dữ liệu |
| Có vùng checkout confirmation | Có cấu trúc kết quả | Có thể là vùng cũ/rỗng hoặc trạng thái sai |
| Nội dung vùng có sản phẩm demo | Kết quả liên quan đúng item | Chưa chắc giao dịch mới đã được tạo |
| Thuộc tính trạng thái là confirmed | Đúng trạng thái UI đã định nghĩa | Cần biết UI lấy trạng thái từ đâu |
| Có mã xác nhận mới liên quan lần chạy | Có bằng chứng mạnh hơn về kết quả mới | Vẫn chưa chứng minh mọi xử lý hậu kỳ đã hoàn tất |

Trong lab, dùng assertion built-in cho nội dung/attribute của vùng đúng. Nếu cần kiểm tra tổ hợp điều kiện đặc thù, một JavaScript assertion đọc DOM có thể trả boolean, chẳng hạn:

```javascript
const region = document.querySelector(
  '[data-testid="checkout-confirmation"]'
);
const product = region?.querySelector(
  '[data-testid="confirmed-product"]'
)?.textContent?.trim();
const confirmationId = region?.querySelector(
  '[data-testid="confirmation-id"]'
)?.textContent?.trim();

return Boolean(
  region &&
  region.getAttribute('data-mode') === 'sandbox' &&
  region.getAttribute('data-status') === 'confirmed' &&
  product === 'SYNTHETIC-DEMO' &&
  confirmationId
);
```

Fragment này dành cho JavaScript assertion trên active page của ví dụ lab. Nó chỉ kiểm tra DOM hiện tại, không chứng minh mã xác nhận là mới hoặc đã được lưu ở backend. Muốn kiểm tra quan hệ với lần chạy, cần dữ liệu correlation/expected value do luồng thử nghiệm cung cấp và assertion riêng. [JavaScript assertions](https://docs.datadoghq.com/synthetics/browser_tests/test_steps/#test-your-ui-with-custom-javascript).

Không sửa trực tiếp DOM hoặc state ứng dụng để assertion pass. Khi test cần xác nhận hành vi người dùng, hãy thực hiện tương tác thật và đọc trạng thái sinh ra. Đổi `data-status` bằng script sẽ phá ý nghĩa phép đo.

Với nhiều tab hoặc popup, xác định trang đã được tương tác đang là mục tiêu của assertion. Một URL đúng ở tab khác không đủ nếu test đang kiểm tra nội dung của trang hiện tại.

## 6. Giữ mục tiêu tương tác ổn định khi UI thay đổi

Datadog dùng nhiều điểm tham chiếu để tìm phần tử, thay vì chỉ phụ thuộc một selector. Khi cần selector do người viết chỉ định, có thể dùng CSS hoặc XPath trong advanced options và kiểm tra mục tiêu bằng Highlight. [Element location](https://docs.datadoghq.com/synthetics/browser_tests/advanced_options/#locate-an-element).

Lựa chọn thiết kế cho app lab là giữ một contract UI hữu hạn:

```css
[data-testid="login-username"]
[data-testid="login-password"]
[data-testid="login-submit"]
[data-testid="product-SYNTHETIC-DEMO"] [data-testid="add-to-cart"]
[data-testid="checkout-confirmation"]
```

Dùng custom locator khi có lý do cụ thể, chẳng hạn hai nút có cùng nhãn nhưng thuộc hai sản phẩm. Trước tiên xem phần tử recorder đã chọn và kết quả highlight; không thay toàn bộ locators mặc định chỉ vì quen CSS.

Một selector dựa trên vị trí như `div:nth-child(4) button` có thể đổi ý nghĩa khi thêm banner. Một class do build sinh ngẫu nhiên cũng có thể thay ở mỗi release. Nếu phải tùy chỉnh, chọn thuộc tính thể hiện vai trò ổn định và thu hẹp vào vùng phù hợp.

Ví dụ, trang có ba nút “Add to cart”. Test phải chọn nút của `SYNTHETIC-DEMO`, không phải nút đầu tiên tình cờ xuất hiện. Sau click vẫn kiểm tra giỏ đúng sản phẩm để tránh locator hợp lệ nhưng chọn sai mục tiêu.

Tài liệu có lựa chọn fail khi user-specified locator không khớp hoặc fallback về thuật toán mặc định. Quyết định này cần rõ: fallback có thể hữu ích với thay đổi UI nhỏ, nhưng không được làm test âm thầm chọn đối tượng khác với contract. [User specified locator](https://docs.datadoghq.com/synthetics/browser_tests/advanced_options/#user-specified-locator).

## 7. Đợi trạng thái và phân biệt timeout với tiêu chí hiệu năng

Ứng dụng SPA thường render shell trước rồi mới lấy dữ liệu. “Trang đã tải” không luôn đồng nghĩa giỏ hàng đã có dữ liệu hoặc nút checkout đã sẵn sàng. Dùng một điều kiện có ý nghĩa ở điểm chuyển trạng thái, ví dụ vùng giỏ chứa sản phẩm demo, rồi mới tương tác tiếp.

Bước test có timeout cho việc tìm/thực hiện mục tiêu; tài liệu hiện nêu mặc định 60 giây và cho điều chỉnh trong advanced options. Đây là cơ chế chờ của kiểm thử, không phải cam kết người dùng có trải nghiệm tốt trong 60 giây. [Step timeout](https://docs.datadoghq.com/synthetics/browser_tests/advanced_options/#timeout).

Nếu UI thường cần 1 giây, thêm wait cứng 10 giây cho mỗi màn hình sẽ làm mọi lần chạy chậm, vẫn có thể fail khi cần 11 giây, và che mất một số regression. Chỉ thêm wait cố định khi có lý do mà điều kiện trạng thái không biểu diễn được; ghi rõ lý do và xem lại khi app thay đổi.

Phân biệt:

```text
Timeout tìm vùng xác nhận: giới hạn để test không chờ vô hạn
Ngưỡng hiệu năng của luồng: mục tiêu riêng do sản phẩm xác định
Test duration: có cả các bước, thời gian chờ và overhead liên quan
Backend span duration: phần xử lý được trace ở backend
```

Một test pass sau 40 giây có thể vẫn quá chậm với người dùng. Ngược lại, assertion fail vì không tìm được element có thể là selector sai, không phải latency của API.

### Không cho bước quan trọng bị bỏ qua

Popup tùy chọn có thể không xuất hiện ở mọi lần chạy. Nếu dùng chế độ tiếp tục khi một bước thất bại, kiểm tra cả tùy chọn có đánh dấu toàn test thất bại hay không; tiếp tục chạy và kết quả cuối là hai quyết định khác nhau. [Optional step behavior](https://docs.datadoghq.com/synthetics/browser_tests/advanced_options/#optional-step).

Giữ login, thêm item, checkout và assertion kết quả là các điểm bắt buộc của luồng này. Đừng biến chúng thành optional chỉ để dashboard xanh. Khi cần đóng popup, nhắm đúng popup đó; không click một vùng chung có thể vô tình đồng ý một hành động khác.

## 8. Variables, đăng nhập và dữ liệu thử nghiệm

Tách giá trị dùng chung khỏi bản ghi: URL theo môi trường, username, password và dữ liệu fixture. Global variables được quản lý trong Synthetic Settings có thể được nhập vào test; sử dụng tên rõ phạm vi, ví dụ `LAB_CHECKOUT_USERNAME`, để giảm nhầm lẫn giữa lab và production. [Synthetic global variables](https://docs.datadoghq.com/synthetics/platform/settings/#global-variables).

Với secret, bật cơ chế obfuscation, giới hạn quyền truy cập và dùng tài khoản dành riêng cho kiểm thử. Obfuscate biến không có nghĩa mọi dữ liệu mà app hiển thị đều được che trong screenshots hoặc network artifacts. Đánh giá cả dữ liệu đầu vào lẫn những gì kết quả test có thể lưu. [Synthetic Monitoring data security](https://docs.datadoghq.com/data_security/synthetics/).

Trong các bước nhập, tham chiếu variables qua cơ chế của recorder, chẳng hạn `{{ LAB_CHECKOUT_USERNAME }}`, thay cho literal. Không để bản ghi lưu password thật rồi chỉ thay tên bước thành “hidden password”.

### Quyết định có đo login hay chỉ đo chức năng sau login

Hai tests sau có phạm vi khác nhau:

| Thiết kế | Đo được | Không thể suy ra |
|---|---|---|
| Ghi UI login rồi checkout | Hành trình gồm xác thực và checkout | Tất cả phương thức login đều tốt |
| Cấu hình auth/session để vào thẳng chức năng | Checkout trong context đã được cấp | UI login/SSO của người dùng hoạt động |

Headers/cookies hoặc các cơ chế authentication trong cấu hình có thể hỗ trợ test, nhưng cần biết chúng áp dụng ở runtime thế nào. Không dựa vào cookie có sẵn trên laptop để giả định worker có cùng session. [Browser test authentication options](https://docs.datadoghq.com/synthetics/browser_tests/app-that-requires-login/#leverage-browser-test-configuration-options).

Với TOTP, Datadog có MFA variable để tạo mã từ secret theo cơ chế được hỗ trợ; cấu hình secret dành cho tài khoản lab và giới hạn quyền tương ứng. Không nhập một OTP cố định vào recording rồi mong nó dùng được ở các lần chạy sau. [TOTP in browser tests](https://docs.datadoghq.com/synthetics/guide/browser-tests-totp/).

Nếu WAF/IdP chặn automation, nhận diện Synthetic traffic và phối hợp cấu hình phạm vi thử nghiệm với bên vận hành. Không tắt bot protection hoặc MFA cho mọi người dùng chỉ để test pass. Cách cho phép traffic thử cũng phải được ghi trong contract, vì nó có thể làm khác đường đi của người dùng thật. [Identify Synthetic bots](https://docs.datadoghq.com/synthetics/guide/identify_synthetics_bots/).

### Mỗi lần chạy phải chịu được retries và chạy song song

Hai locations có thể checkout cùng lúc; fast retry có thể lặp lại giao dịch vừa được tạo nhưng chưa render xác nhận. Thiết kế fixture trước khi bật lịch:

- Dùng sản phẩm/dữ liệu sandbox đủ ổn định, không phụ thuộc tồn kho thật hoặc banner ngẫu nhiên.
- Cấp correlation riêng cho lần thử khi hệ thống lab hỗ trợ; backend cần xử lý lặp theo contract thích hợp.
- Không để nhiều runs dùng chung một giỏ khiến test này xóa item của test khác.
- Cleanup chỉ nhắm dữ liệu thuộc lần thử, và vẫn cần cơ chế dọn dữ liệu cũ nếu test dừng giữa chừng.

Một cleanup subtest có thể được cấu hình luôn chạy khi các bước trước fail. Đây là nỗ lực dọn dẹp trong luồng test, không bảo đảm tài nguyên sẽ luôn được xóa khi worker hoặc mạng gặp sự cố. [Conditional logic and cleanup](https://docs.datadoghq.com/synthetics/guide/conditional-logic-subtests/).

## 9. Lịch chạy, ma trận và điều kiện cảnh báo

Trước khi bật lịch, thực hiện positive control trong lab: luồng đúng phải pass với assertion kết quả đủ mạnh. Sau đó tạo một thay đổi có kiểm soát để assertion fail, rồi khôi phục. Một test luôn xanh kể cả khi kết quả sai chưa cung cấp tín hiệu vận hành đáng tin cậy.

Các cách chạy test phục vụ mục đích khác nhau: scheduled monitoring để phát hiện sự cố theo thời gian, manual run để kiểm chứng cấu hình hoặc điều tra, CI run để đánh giá thay đổi. Hành vi cảnh báo phụ thuộc run type và trạng thái test; không coi một run CI fail tự động tương đương monitor production đang Alert. [Understanding Synthetic monitor alerting](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/).

### Ước lượng số lần thực thi trước khi mở rộng

Với tần suất 5 phút, 2 locations và 2 tổ hợp browser/device, ước lượng cơ bản:

```text
Số lịch trong ngày = 24 × 60 / 5 = 288
Số attempts cơ bản ≈ 288 × 2 × 2 = 1.152 mỗi ngày
```

Đây là mô hình tính nhu cầu thực thi cho ma trận minh họa, chưa tính retries, manual/CI runs, subtests và cơ chế scheduling cụ thể. Nó không phải công thức xuất hóa đơn. Đối chiếu usage và gói đang dùng khi quyết định chi phí.

Một test dài còn dùng thêm tài nguyên worker/location và tạo nhiều side effects hơn test ngắn. Thay vì mở rộng đồng loạt, có thể giám sát luồng cốt lõi thường xuyên trên ma trận nhỏ và chạy ma trận tương thích rộng hơn theo nhu cầu phát hành.

### Phân biệt ba loại điều chỉnh

| Điều chỉnh | Tác dụng mong muốn | Đánh đổi |
|---|---|---|
| Tăng tần suất | Có thêm cơ hội quan sát sự cố sớm | Nhiều runs và giao dịch thử hơn |
| Fast retries | Kiểm tra lại sau thất bại trước khi chốt trạng thái location | Có thể che lỗi ngắn và tăng độ trễ/attempts |
| Điều kiện thời gian/locations | Chọn phạm vi và độ bền của lỗi cần thông báo | Có thể bỏ qua lỗi chỉ ảnh hưởng một vùng nếu yêu cầu quá rộng |

Test với `n` fast retries có thể thực thi tối đa `n + 1` attempts cho lần chạy gồm bản gốc và các lần thử lại. Đừng đặt retry cao để bù cho locator không ổn định. [Fast retry behavior](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/#fast-retries).

Ví dụ policy lab có thể yêu cầu lỗi kéo dài 3 phút với điều kiện any 2 of 3 locations, kèm một số retry nhỏ. Đây là lựa chọn minh họa; cần đánh giá ảnh hưởng của lỗi một vùng trước khi áp vào hệ thống thật. Xem chính cấu hình monitor và timeline để xác định alert/recovery, thay vì tự suy ra bằng cách đếm vài dòng run.

Thời điểm phát hiện phụ thuộc lúc sự cố xuất hiện so với lịch chạy, độ dài test, retries và thời gian đánh giá. “Chạy mỗi 5 phút” không phải cam kết cảnh báo đúng 5 phút sau khi lỗi bắt đầu.

### Viết thông báo đủ để bắt đầu điều tra

Thông báo nên có tên hành trình, môi trường, tác động nghi ngờ, owner và việc kiểm tra đầu tiên. Ví dụ nội dung đề xuất:

```text
Checkout sandbox đang không đạt contract ở ma trận được giám sát.
Kiểm tra run thất bại và bước đầu tiên không đạt assertion.
Đối chiếu lỗi frontend/network và trace checkout nếu có.
Owner: nhóm storefront.
Runbook: liên kết nội bộ do nhóm vận hành cung cấp.
```

Khi dùng các template variables của Datadog để thêm step description hoặc thông tin run, chọn biến từ tài liệu/giao diện hiện hành, preview cả alert và recovery và tránh đưa secret/extracted payload vào message. [Browser notification template variables](https://docs.datadoghq.com/synthetics/notifications/template_variables/browser/).

## 10. Điều tra từ bước thất bại tới hệ thống bên trong

Khi có failure, xác định một run cụ thể: test version, timestamp, location, browser/device và run type. Trong kết quả browser test, dùng các bước, screenshots nếu được lưu, errors và resources để xem trạng thái đã xảy ra. So sánh với một run pass cùng điều kiện gần nhất. [Browser test results](https://docs.datadoghq.com/synthetics/browser_tests/test_results/).

Một trình tự điều tra hữu ích:

1. Xem bước đầu tiên thất bại, expected/actual và thao tác ngay trước đó.
2. Xác định app đang ở đúng trang, tài khoản và state chưa.
3. Kiểm tra phần tử chưa có, có nhưng sai nội dung, hay không thể tương tác.
4. Đối chiếu requests/errors trong khoảng bước đó và release đang chạy.
5. Theo trace tới backend nếu đã có integration, rồi kiểm tra logs/metrics liên quan.
6. Phân loại nguyên nhân và lưu bằng chứng trước khi sửa test hoặc ứng dụng.

Không mặc định mọi lỗi JavaScript được ghi là nguyên nhân. Một warning không liên quan có thể có ở cả run pass lẫn run fail; thứ tự thời gian, quan hệ với request/step và thay đổi của release mới quyết định giả thuyết có vững không.

| Bằng chứng ban đầu | Khả năng cần kiểm tra | Bằng chứng tiếp theo |
|---|---|---|
| Không mở được Starting URL | DNS, TLS, routing, proxy hoặc truy cập của location | Lỗi kết nối và đối chiếu location khác |
| UI hiện login dù test nghĩ đã login | Credentials, SSO, session hoặc fixture | Bước login, redirect và trạng thái tài khoản lab |
| Không tìm được nút | Selector, UI mới, loading hoặc layout | Screenshot/state và mục tiêu locator |
| Nút click được nhưng giỏ sai | Chọn nhầm item, state cũ hoặc lỗi app | Item ID, cart response và correlation lần thử |
| Confirmation thiếu sau request lỗi | API/backend hoặc dependency | Status/resource và trace tương ứng |
| Chỉ một browser/device fail | Layout, tương thích JS hoặc cấu hình test | Run cùng location và release trên tổ hợp khác |
| Chỉ private location fail | Mạng nội bộ hoặc worker, cũng có thể app nội bộ | Worker health, đường truy cập và test khác cùng location |

### Nối APM có điều kiện

Backend endpoint cần được instrument và dùng distributed tracing tương thích. Với browser tests, Synthetic Settings có cấu hình URLs được phép nhận APM integration headers; khi endpoint phù hợp đã được trace, kết quả test có thể nối tới trace của request đó. [Synthetic APM](https://docs.datadoghq.com/synthetics/platform/apm/), [APM integration settings](https://docs.datadoghq.com/synthetics/platform/settings/#apm-integration-for-browser-tests).

Giới hạn URLs vào endpoints cần thiết thuộc phạm vi kiểm thử. Không cho mọi domain nhận tracing headers chỉ để thử tìm một trace. Khi thiếu link, kiểm tra allowlist, instrumentation và propagation qua các hop trước khi khẳng định request không tới backend.

Trong trace, tìm span chậm/lỗi liên quan tới resource của bước đang điều tra. Sau đó mở logs có correlation thích hợp hoặc metrics của service/dependency trong cùng thời gian. Tổng thời gian browser step còn có rendering, network và chờ UI; không gán toàn bộ duration đó cho một backend span.

### Uptime của monitor và tỷ lệ run pass là hai cách tính khác nhau

Không lấy số runs pass chia tổng runs rồi coi đó là global uptime mà giao diện hiển thị. Tài liệu alerting mô tả global uptime theo thời gian monitor ở trạng thái khỏe; retries và alert policy ảnh hưởng cách các thất bại thể hiện. Recovery cũng không có nghĩa mọi location đều đã pass nếu điều kiện alert hiện không còn thỏa. [Global uptime and monitor state](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/#global-uptime-and-alert-state).

Khi báo cáo, nêu rõ đang dùng run pass rate, monitor uptime, test duration hay một page performance metric. Giữ khoảng thời gian, ma trận và test version tương đương khi so sánh.

## 11. Bài thực hành: chứng minh test phân biệt đúng và sai

Thực hiện trên ứng dụng lab đã mô tả, bằng dữ liệu giả. Không cần gây lỗi trên production hoặc gửi giao dịch thật.

### A. Baseline

Tạo test với một browser/device và một location truy cập được. Ghi login, chọn sản phẩm, thêm giỏ và checkout sandbox. Thay credentials literal bằng variables, đặt tên bước, thêm assertion tại các ranh giới quan trọng và assertion xác nhận kết quả cuối.

Chạy positive control và lưu run ID, test version, timestamps cùng ảnh/bằng chứng phù hợp. Xác nhận test đã đi từ trạng thái đầu đã định nghĩa, không hưởng giỏ hoặc xác nhận còn lại của một lần thử trước.

### B. Negative control cho assertion

Trong bản cấu hình lab đang kiểm chứng, đổi expected product thành một giá trị không có, ví dụ `DELIBERATELY-WRONG-DEMO`, rồi chạy lại. Test cần fail ở assertion liên quan; UI vẫn có thể hoạt động đúng. Ghi nhận đây là lỗi kỳ vọng do thay expected value, sau đó khôi phục assertion đúng.

Phép thử này xác nhận assertion được thực thi và đủ phân biệt kết quả sai, không chứng minh toàn bộ luồng không có bug. Nếu test vẫn pass, kiểm tra có đang chạy đúng test version không, assertion có bị optional/skip không và có thật sự nhắm vùng dữ liệu cần kiểm tra không.

### C. Failure có kiểm soát của ứng dụng

Nếu lab hỗ trợ fault injection cho endpoint checkout sandbox, dùng một chế độ lỗi chỉ áp dụng request/tài khoản thử, theo quy trình của lab. Quan sát test fail ở đoạn nào, resource nào lỗi và trace có giúp chỉ ra nguyên nhân không. Không cần thêm fault injection nếu môi trường không có khả năng cô lập phù hợp.

Một lỗi API có thể làm bước assertion UI fail muộn hơn bước click. Phân biệt nơi phát hiện với nơi phát sinh: screenshot confirmation trống là triệu chứng; request lỗi và span backend mới có thể chỉ ra nguồn gốc.

### D. Khôi phục và kiểm tra lần chạy tiếp

Gỡ expected value sai hoặc chế độ lỗi lab, chạy lại baseline và kiểm tra dữ liệu thử được dọn đúng. Mở rộng thêm một browser/device hoặc location, giữ cùng contract rồi giải thích khác biệt nếu có.

Khi đã sẵn sàng bật lịch, xem lại policy cảnh báo và recipients của môi trường lab để kết quả thử không bị hiểu là incident production. Các bước trong bài là hướng dẫn thực hành; nội dung này không ngầm xác nhận đã tạo hoặc chạy test trong một tài khoản Datadog.

## 12. Duy trì test như một phép đo có owner

Mỗi lần app thay đổi navigation, xác thực hoặc contract checkout, người sở hữu test cần xác nhận test vẫn đo đúng kết quả. Việc sửa một locator hợp lệ khác với việc nới assertion đến mức không còn phát hiện lỗi nghiệp vụ.

Theo dõi những dấu hiệu test đang xuống chất lượng:

- Nhiều fast retries mới pass nhưng người dùng vẫn phản ánh lỗi ngắn.
- Waits/timeouts tăng liên tục mà chưa có giải thích từ dữ liệu.
- Bước quan trọng bị optional hoặc bị xóa để tránh cảnh báo.
- Tài khoản lab hết hạn, dữ liệu dùng chung xung đột hoặc cleanup để lại rác.
- Một subtest thay đổi làm nhiều journeys đổi hành vi cùng lúc.
- Browser/device/location mở rộng nhưng chưa hiểu tác động tới chi phí và độ bao phủ.

Screenshots, payloads và replay nếu được bật có thể chứa dữ liệu app. Chọn privacy options phù hợp để giới hạn artifacts, đồng thời chấp nhận rằng bớt artifacts làm điều tra khó hơn. Không coi một secret variable đã obfuscate là đã bảo vệ tất cả dữ liệu xuất hiện trên trang. [Privacy options for Synthetics](https://docs.datadoghq.com/data_security/synthetics/#privacy-options).

Nếu quản lý cấu hình bằng code, Datadog có API và Terraform để quản lý browser tests. Giữ một nguồn thay đổi rõ và tránh UI/code ghi đè lẫn nhau; không export secret thực vào repository. [Manage browser tests programmatically](https://docs.datadoghq.com/synthetics/guide/manage-browser-tests-through-the-api/).

Biên bản bàn giao nên đủ ngắn để dùng khi trực vận hành:

```text
Hành trình / môi trường / owner:
Điểm đầu và kết quả thành công cần chứng minh:
Tài khoản, fixture và side effects:
Browser/device và locations:
Frequency, retries và alert policy:
Variables và quyền truy cập:
Các assertion nghiệp vụ bắt buộc:
Positive control và negative control đã kiểm chứng:
Run ID/test version dùng làm bằng chứng:
Liên kết APM/logs/metrics nếu có:
Cơ chế cleanup và hạn chế còn lại:
```

Bài thực hành đạt mục tiêu khi người học tạo được một hành trình có contract rõ, chỉ ra assertion chứng minh kết quả, giải thích test fail do ứng dụng hay cấu hình bằng bằng chứng, và biết ảnh hưởng của retries, ma trận cùng lịch chạy. Đó là cơ sở để dùng browser tests làm tín hiệu chủ động cho vận hành, kết hợp với trải nghiệm thật và dữ liệu bên trong hệ thống.