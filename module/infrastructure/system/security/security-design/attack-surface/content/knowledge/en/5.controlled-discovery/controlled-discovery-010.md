# JavaScript asset review

## Mục tiêu bài học

Sau bài này, bạn có thể khám phá và kiểm kê các tài sản JavaScript được ứng dụng web phân phối, xác định mã first-party và third-party, rà soát bundle và source map, nhận diện endpoint, cấu hình và luồng dữ liệu nhạy cảm, đồng thời đánh giá những rủi ro phát sinh từ logic chạy phía trình duyệt. Bạn cũng sẽ biết cách thực hiện review trong phạm vi được phê duyệt, xác minh phát hiện an toàn, ghi nhận bằng chứng và chuyển kết quả cho chủ sở hữu xử lý.

## 1. JavaScript asset là gì?

**JavaScript asset** là tệp hoặc thành phần JavaScript được tải, thực thi hoặc sử dụng bởi ứng dụng. Tài sản có thể được lưu trên máy chủ của tổ chức, CDN, kho lưu trữ tĩnh hoặc nền tảng của nhà cung cấp bên thứ ba.

Một ứng dụng web có thể phân phối nhiều loại JavaScript asset:

- **Entry bundle:** bundle chính được trang tải để khởi tạo ứng dụng.
- **Lazy-loaded chunk:** các bundle chỉ được tải khi người dùng mở một trang hoặc chức năng cụ thể.
- **Vendor bundle:** mã của framework, thư viện và dependency bên thứ ba.
- **Third-party script:** script phân tích, hỗ trợ khách hàng, quảng cáo, thanh toán, quản lý consent hoặc tích hợp khác.
- **Worker script:** service worker, web worker và shared worker.
- **Module và package nội bộ:** các module được phân phối riêng hoặc dùng chung giữa nhiều ứng dụng.
- **Source map:** tệp ánh xạ mã đã bundle hoặc minify về nguồn gốc và vị trí trong mã ban đầu.
- **Runtime configuration:** tệp JavaScript hoặc JSON chứa cấu hình môi trường được tải khi ứng dụng khởi động.

Các tệp này có thể nằm ở nhiều hostname và được tải theo nhiều luồng khác nhau. Chỉ xem HTML ban đầu thường không đủ để tìm toàn bộ tài sản: ứng dụng có thể tải thêm chunk sau thao tác điều hướng, tải script theo điều kiện, hoặc đăng ký service worker để kiểm soát tài nguyên ở những lần truy cập sau.

JavaScript phía trình duyệt thường có thể được người dùng tải xuống và kiểm tra. Vì vậy, mọi dữ liệu được đóng gói vào mã client phải được xem là có thể quan sát bởi người dùng. Obfuscation, minification hoặc việc ẩn một giá trị trong bundle không biến giá trị đó thành bí mật.

## 2. Vì sao cần review JavaScript asset?

JavaScript thể hiện một phần đáng kể logic và luồng tương tác của ứng dụng. Review có thể giúp phát hiện tài sản chưa được kiểm kê, chức năng cũ vẫn được phân phối, endpoint không còn cần thiết, cấu hình không phù hợp hoặc giả định bảo mật sai ở phía client.

Các nhóm rủi ro thường gặp:

- **Lộ thông tin nhạy cảm:** API key có quyền truy cập, token, thông tin xác thực, private endpoint hoặc dữ liệu nội bộ bị đóng gói vào bundle.
- **Lộ cấu trúc hệ thống:** hostname, route, tên dịch vụ, đường dẫn quản trị, feature flag hoặc thông tin môi trường giúp hiểu kiến trúc và phạm vi chức năng.
- **Kiểm soát quyền chỉ ở client:** nút hoặc route bị ẩn theo vai trò nhưng API phía máy chủ không kiểm tra quyền tương ứng.
- **Xử lý DOM không an toàn:** dữ liệu không tin cậy được đưa vào HTML hoặc API thực thi mã, có thể tạo nguy cơ DOM-based XSS.
- **Giao tiếp giữa cửa sổ không an toàn:** thông điệp `postMessage` không kiểm tra origin hoặc cấu trúc dữ liệu đúng cách.
- **Quản lý phiên và token chưa phù hợp:** token nhạy cảm được lưu trong nơi JavaScript có thể đọc, hoặc thông tin phiên được gửi đến script bên thứ ba.
- **Dependency có rủi ro:** thư viện lỗi thời, package không rõ nguồn, phiên bản bị xâm nhập hoặc dependency không còn được duy trì.
- **Source map công khai ngoài dự kiến:** làm lộ tên file, cấu trúc module, comment, đường dẫn nội bộ và đôi khi cả mã nguồn được nhúng.
- **Tích hợp bên thứ ba quá rộng:** script ngoài có thể chạy trong ngữ cảnh trang và tiếp cận nội dung mà trang cho phép.
- **Cấu hình bảo vệ yếu:** thiếu Content Security Policy (CSP), dùng SRI không đúng hoặc cho phép nguồn script rộng hơn nhu cầu.

Review JavaScript không thay thế kiểm thử API, kiểm tra cấu hình máy chủ hay threat modeling. Nó cung cấp bằng chứng về những gì trình duyệt nhận được và cách client tương tác với hệ thống, từ đó giúp xác định các điểm cần xác minh ở phía máy chủ.

## 3. Phân biệt mã first-party và third-party

**First-party JavaScript** là mã do tổ chức hoặc nhóm sản phẩm sở hữu và kiểm soát. Mã có thể được phục vụ từ domain của ứng dụng hoặc từ CDN riêng. **Third-party JavaScript** là mã do nhà cung cấp bên ngoài phát triển hoặc phân phối, chẳng hạn công cụ phân tích, chat, video, thanh toán hoặc quản lý tag.

| Loại | Ví dụ | Trách nhiệm cần xác định |
|---|---|---|
| First-party bundle | `app.js`, `main.[hash].js` | Nhóm ứng dụng sở hữu mã, build và phát hành |
| First-party chunk | `admin.[hash].js`, `checkout.[hash].js` | Nhóm chức năng sở hữu route và quyền liên quan |
| Vendor bundle | Bundle framework hoặc thư viện dùng chung | Nhóm build/platform quản lý dependency và phiên bản |
| Third-party script | Analytics, chat, payment widget | Owner tích hợp, nhà cung cấp và phạm vi dữ liệu được chia sẻ |
| Service worker | `service-worker.js` hoặc worker theo ứng dụng | Nhóm ứng dụng/platform quản lý vòng đời và cache |
| Runtime config | `config.js`, `runtime-config.json` | Nhóm vận hành xác nhận giá trị được phép công khai |

Phân biệt theo hostname là điểm bắt đầu, không phải bằng chứng đầy đủ về quyền sở hữu. Một CDN có thể phục vụ mã first-party; một domain con của tổ chức có thể do nhà cung cấp quản lý. Hãy kết hợp hostname với repository, pipeline, hợp đồng tích hợp, service catalog và nhóm chịu trách nhiệm.

Third-party script cần được xem xét riêng vì khi chạy trong trang, nó thường có quyền truy cập DOM và một phần dữ liệu mà trang đang xử lý. Việc nhà cung cấp có uy tín không loại bỏ nhu cầu giới hạn dữ liệu, kiểm soát phiên bản, theo dõi thay đổi và có phương án ngừng tải script.

## 4. Xác định phạm vi review có kiểm soát

Trước khi thu thập hoặc phân tích, cần xác định rõ hệ thống được phép kiểm tra. Phạm vi nên bao gồm:

- Domain, subdomain, hostname, ứng dụng và môi trường được phê duyệt.
- Các route hoặc chức năng cần quan sát, ví dụ trang đăng nhập, dashboard, checkout và khu vực quản trị.
- Các hostname CDN hoặc nhà cung cấp script được phép xem xét như một phần của ứng dụng.
- Loại thao tác được phép: quan sát tải tài nguyên, tải tệp công khai, phân tích tĩnh và kiểm tra cấu hình ở chế độ chỉ đọc.
- Giới hạn tốc độ, thời gian, tài khoản thử nghiệm và cách xử lý dữ liệu có thể nhạy cảm.
- Những hệ thống hoặc domain bên thứ ba không thuộc phạm vi kiểm thử chủ động.

Không mở rộng quét sang domain bên ngoài chỉ vì JavaScript tham chiếu đến domain đó. Với tài sản do nhà cung cấp sở hữu, có thể ghi nhận URL, vai trò tích hợp và dữ liệu được gửi đến; việc kiểm thử chủ động cần có phạm vi và sự cho phép riêng.

Một allowlist rõ ràng giúp tránh nhầm lẫn giữa tài sản của ứng dụng và tài sản bên ngoài. Nếu phát hiện hostname hoặc script chưa biết, ghi nhận nguồn tham chiếu và chuyển cho owner xác minh trước khi thực hiện thêm thao tác.

## 5. Khám phá JavaScript asset

### 5.1. Bắt đầu từ HTML và trình duyệt

Quan sát các trang trong phạm vi để ghi nhận thẻ `script`, module preload, preload, import map và tài nguyên được tải sau khi ứng dụng khởi chạy. Công cụ Developer Tools của trình duyệt có thể cho biết request, URL, loại tài nguyên, initiator, status, kích thước và thời gian tải.

Nên kiểm tra nhiều trạng thái của ứng dụng, không chỉ trang đầu tiên:

- Trang đăng nhập và trang công khai.
- Các route chính sau khi đăng nhập bằng tài khoản thử nghiệm được cấp.
- Chức năng tải module theo thao tác, chẳng hạn mở dashboard hoặc biểu mẫu.
- Service worker được đăng ký và các worker được khởi tạo.
- Trạng thái feature flag hoặc cấu hình môi trường nếu được tải riêng.

Không cần gửi dữ liệu thật hoặc thực hiện hành động nghiệp vụ có tác động để khám phá bundle. Ưu tiên tài khoản và dữ liệu thử nghiệm; tránh thao tác thanh toán, xóa dữ liệu hoặc thay đổi cấu hình thật nếu không nằm trong kế hoạch kiểm thử.

### 5.2. Các nguồn khám phá bổ sung

| Nguồn | Thông tin có thể thu thập | Giới hạn |
|---|---|---|
| HTML và response headers | Script URL, preload, CSP, cache policy | Chỉ phản ánh response và route đã quan sát |
| Browser Network panel | Bundle, chunk, worker, initiator, request headers | Cần đi qua các luồng chức năng để tải chunk động |
| Build manifest | Tên bundle, hash, entry point và quan hệ chunk | Có thể chỉ có quyền truy cập nội bộ |
| Source map | Tên nguồn, module và ánh xạ mã | Có thể không được phát hành hoặc không khớp bản đang chạy |
| CDN/static hosting inventory | Tệp được lưu trữ và cấu hình phân phối | Có thể chứa bản cũ không còn được tham chiếu |
| Repository và pipeline | Nguồn tạo bundle, dependency và cấu hình build | Cần đối chiếu với artifact thực tế đang được phục vụ |
| Service worker cache | Tài nguyên được cache và quy tắc cập nhật | Nội dung cache có thể khác tài nguyên hiện tại trên server |
| Tag manager hoặc danh mục tích hợp | Script của nhà cung cấp được tải theo cấu hình | Cấu hình có thể thay đổi theo consent hoặc điều kiện runtime |

Kết hợp quan sát trình duyệt với manifest và repository giúp phân biệt tệp đang được phục vụ với tệp chỉ còn trong kho hoặc build cũ. Không coi một tệp tồn tại trên CDN là bằng chứng rằng nó đang được sử dụng; hãy ghi lại cách phát hiện và trạng thái xác minh.

### 5.3. Chuẩn hóa và định danh asset

Với mỗi JavaScript asset, nên ghi nhận:

| Trường | Mục đích |
|---|---|
| Asset ID | Định danh nội bộ ổn định |
| URL và hostname | Vị trí tài nguyên được tải |
| Loại | Entry bundle, chunk, worker, vendor, third-party hoặc runtime config |
| First/third-party | Quyền sở hữu và trách nhiệm quản lý |
| Ứng dụng, route và môi trường | Ngữ cảnh sử dụng |
| Initiator | HTML, module, script khác hoặc worker đã khởi tạo request |
| Content hash | Nhận diện nội dung đã thu thập tại thời điểm kiểm tra |
| Kích thước và thời điểm | Hỗ trợ so sánh và xác định thay đổi |
| Source map | Có/không, URL và trạng thái truy cập |
| Owner | Nhóm chịu trách nhiệm mã hoặc tích hợp |
| Dependency/version | Thành phần và phiên bản có thể nhận diện |
| Dữ liệu hoặc quyền liên quan | Token, dữ liệu người dùng, API hoặc chức năng được sử dụng |
| Evidence/source | Request, manifest, repository hoặc nguồn xác minh |

Hash nội dung giúp nhận ra bundle đã thay đổi dù URL có thể giữ nguyên. Với URL chứa content hash trong tên tệp, vẫn nên ghi hash nội dung thực tế nếu có thể, vì quy ước đặt tên không tự bảo đảm nội dung không bị thay thế.

## 6. Rà soát source map và mã đã bundle

Source map giúp công cụ phát triển ánh xạ mã đã minify hoặc bundle về tên tệp và vị trí trong mã nguồn. Nó hữu ích cho debug, nhưng nếu phát hành công khai ngoài chủ đích có thể làm lộ cấu trúc module, tên biến, comment, đường dẫn build và mã nguồn mà tổ chức không định công bố.

Khi review source map:

- Xác định bundle có tham chiếu source map qua comment `sourceMappingURL` hay không.
- Kiểm tra response header hoặc cấu hình hosting có công khai tệp map không.
- Xác định map có chứa `sourcesContent` hay chỉ có thông tin vị trí và tên file.
- Tìm đường dẫn tuyệt đối, tên project nội bộ, comment hoặc metadata build không cần thiết.
- Đối chiếu map với đúng bundle và phiên bản đang được phục vụ.
- Xác định owner quyết định có nên công khai map, giới hạn truy cập hoặc lưu map riêng cho hệ thống quan sát lỗi.

Source map không mặc nhiên là lỗ hổng. Một số tổ chức chủ động công khai source map để hỗ trợ debug hoặc minh bạch mã client. Vấn đề cần đánh giá là nội dung có vượt quá mức công bố dự kiến, chứa bí mật hoặc tạo điều kiện tiếp cận chức năng không được bảo vệ đúng hay không.

Nếu không cần công khai, có thể lưu source map trong hệ thống theo dõi lỗi riêng và cấu hình build để không phát hành map ra CDN công khai. Dù source map bị ẩn, mã JavaScript đã phân phối vẫn có thể được tải và phân tích; vì vậy không dùng việc ẩn map làm biện pháp bảo vệ bí mật.

## 7. Tìm cấu hình, endpoint và dữ liệu nhạy cảm

Bundle thường chứa các URL API, hostname, route, feature flag và cấu hình client. Một phần thông tin là công khai và cần thiết để ứng dụng hoạt động; một số giá trị khác có thể làm lộ cấu hình nội bộ hoặc quyền truy cập ngoài dự kiến.

Các mục cần rà soát:

- API base URL, hostname và endpoint được tham chiếu.
- Route quản trị, route thử nghiệm và chức năng cũ.
- Feature flag, debug mode, verbose logging và cấu hình môi trường.
- Tên bucket, storage path, tenant identifier hoặc dịch vụ nội bộ.
- Token, API key, client secret, private key hoặc credential được đóng gói nhầm.
- Dữ liệu mẫu, tài khoản thử nghiệm hoặc thông tin cá nhân bị giữ trong bundle.
- Cấu hình analytics, tag manager và danh sách bên nhận dữ liệu.

**Không phải mọi chuỗi trông giống API key đều là secret.** Một public client identifier hoặc khóa chỉ dùng để nhận diện ứng dụng có thể được thiết kế để công khai. Cần kiểm tra tài liệu và quyền thực tế của giá trị đó với owner. Nếu phát hiện một giá trị có vẻ nhạy cảm, ghi nhận vị trí và bằng chứng tối thiểu; không dùng nó để gọi API, thử truy cập dữ liệu hoặc kiểm tra quyền nếu chưa có ủy quyền riêng.

Không sao chép token, private key hay dữ liệu cá nhân nguyên dạng vào báo cáo. Có thể che phần lớn giá trị, ghi loại credential, file, vị trí, hash hoặc tham chiếu evidence được kiểm soát. Nếu xác nhận secret đã bị phát hành, phối hợp owner thu hồi/rotate và xác định phạm vi sử dụng.

## 8. Review logic bảo mật phía client

JavaScript phía trình duyệt có thể cải thiện trải nghiệm và giảm thao tác không cần thiết, nhưng client nằm trong môi trường do người dùng kiểm soát. Người dùng có thể sửa state, thay đổi request hoặc gọi endpoint trực tiếp. Do đó, quyết định bảo mật quan trọng phải được thực thi ở phía server.

### 8.1. Xác thực và phân quyền

Kiểm tra cách ứng dụng xác định trạng thái đăng nhập, xử lý hết hạn phiên, đăng xuất và chuyển hướng. Xem client có ẩn chức năng theo role hay không, nhưng xác minh rằng API phía server cũng kiểm tra quyền trên từng hành động và tài nguyên.

Các dấu hiệu cần rà soát:

- Logic như `isAdmin` hoặc `canEdit` chỉ tồn tại trong bundle và được dùng như cơ chế bảo vệ duy nhất.
- Client gửi `userId`, `tenantId`, `role` hoặc `ownerId` do người dùng kiểm soát mà server không ràng buộc với danh tính đã xác thực.
- Endpoint nhạy cảm chỉ bị ẩn khỏi menu hoặc route phía client.
- Token có scope rộng hơn chức năng cần thiết hoặc tồn tại lâu hơn chính sách.
- Thông tin phiên được ghi vào log, analytics hoặc thông điệp gửi sang script ngoài.

Khi thấy một dấu hiệu, ghi nhận request và endpoint liên quan để owner kiểm tra phía server. Không tự kết luận có lỗi phân quyền chỉ từ tên biến hoặc điều kiện giao diện.

### 8.2. Lưu trữ và truyền token

Review nơi client lưu access token, refresh token và thông tin phiên. `localStorage` và `sessionStorage` có thể được JavaScript trên cùng origin đọc; do đó, nếu có XSS, dữ liệu lưu ở đó có thể bị truy cập. Cookie có cờ `HttpOnly` không thể được JavaScript đọc trực tiếp, nhưng vẫn cần `Secure`, `SameSite`, thiết kế CSRF phù hợp và kiểm soát phiên ở server.

Không có một lựa chọn lưu trữ phù hợp cho mọi kiến trúc. Cần đánh giá threat model, cách refresh, thời hạn token, scope, cơ chế thu hồi, XSS/CSRF và yêu cầu của ứng dụng. Tránh ghi token vào console, analytics, URL, query string hoặc dữ liệu lỗi gửi ra ngoài.

### 8.3. DOM và xử lý nội dung không tin cậy

Các API như `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write` hoặc các hàm tạo mã động cần được review khi dữ liệu có thể chịu ảnh hưởng từ người dùng, URL, API hoặc nguồn bên ngoài. Nếu dữ liệu chỉ cần hiển thị dạng văn bản, ưu tiên `textContent` hoặc cơ chế render có escaping phù hợp.

Ví dụ hiển thị dữ liệu không tin cậy dưới dạng văn bản:

```javascript
const message = response.message;
document.querySelector("#status").textContent = message;
```

Nếu ứng dụng cần render HTML có định dạng, hãy dùng thư viện sanitization được duy trì, cấu hình allowlist rõ ràng và kiểm thử theo ngữ cảnh. Sanitization cần phù hợp với vị trí sử dụng; một chuỗi an toàn trong nội dung HTML chưa chắc an toàn khi đưa vào thuộc tính, URL, CSS hoặc JavaScript.

### 8.4. `postMessage` và giao tiếp giữa cửa sổ

Khi dùng `window.postMessage`, bên nhận cần kiểm tra `event.origin` theo danh sách origin được phép, kiểm tra cấu trúc và loại dữ liệu, rồi mới thực hiện hành động. Không nên chấp nhận mọi origin hoặc dùng dữ liệu thông điệp trực tiếp để thay đổi trạng thái nhạy cảm.

Ví dụ kiểm tra origin và kiểu dữ liệu trước khi xử lý:

```javascript
const allowedOrigin = "https://portal.example.com";

window.addEventListener("message", (event) => {
  if (event.origin !== allowedOrigin) return;
  if (!event.data || event.data.type !== "resize") return;
  if (typeof event.data.height !== "number") return;

  updateEmbeddedFrameHeight(event.data.height);
});
```

Đây là ví dụ minh họa. Ứng dụng cần xác định đúng origin dự kiến, giới hạn schema và kiểm tra quyền của hành động; không dùng wildcard nếu thông điệp có thể kích hoạt thao tác nhạy cảm.

### 8.5. Điều hướng, URL và chuyển hướng

Rà soát cách client xử lý `location`, query parameter, redirect URL và liên kết được nhận từ API. Chuyển hướng đến URL do người dùng kiểm soát có thể tạo rủi ro open redirect hoặc đưa người dùng đến trang giả mạo. Nếu cần redirect, hãy xác minh destination theo allowlist hoặc dùng định danh route nội bộ thay vì tin URL tùy ý.

## 9. Review dependency và script bên thứ ba

Dependency JavaScript có thể được đưa vào qua package manager, bundle build hoặc script tải trực tiếp từ nhà cung cấp. Cần đối chiếu bundle với lockfile, manifest và SBOM nếu có để xác định package, phiên bản và nguồn phân phối.

Các câu hỏi cần đặt ra:

- Dependency có được duy trì và còn nhận bản vá không?
- Phiên bản có được pin hoặc khóa bằng lockfile không?
- Package có đến từ registry và namespace đúng không?
- Có dependency trùng lặp, không còn sử dụng hoặc chỉ phục vụ thử nghiệm không?
- Script bên thứ ba có được tải từ nguồn và phiên bản dự kiến không?
- Có dùng Subresource Integrity (SRI) khi phù hợp cho script hoặc stylesheet bên ngoài không?
- CSP có giới hạn nguồn script theo nhu cầu thực tế không?
- Nhà cung cấp có được phép tiếp cận loại dữ liệu nào và mục đích đó đã được phê duyệt chưa?

SRI giúp trình duyệt kiểm tra nội dung tài nguyên ngoài có khớp hash được khai báo hay không. Nó phù hợp với tài nguyên có nội dung ổn định; với script thay đổi thường xuyên, cần quy trình cập nhật hash và phát hành có kiểm soát. SRI không thay thế đánh giá nhà cung cấp hoặc kiểm soát dữ liệu mà script có thể truy cập.

CSP là một lớp giảm thiểu, giúp giới hạn nguồn script và một số hành vi thực thi. CSP cần được thiết kế, kiểm thử và theo dõi report; chính sách quá rộng hoặc dùng `unsafe-inline`/`unsafe-eval` không cần thiết có thể làm giảm hiệu quả. CSP cũng không sửa lỗi logic phân quyền ở server.

## 10. Service worker và cache

Service worker có thể can thiệp vào request, cache tài nguyên và xử lý sự kiện khi trang không mở. Nó có thể giữ phiên bản JavaScript cũ hoặc tiếp tục phân phối tài nguyên đã cache sau khi server phát hành bản mới.

Khi review, xác định:

- Service worker được đăng ký từ path và scope nào.
- Tài nguyên nào được cache và theo chiến lược nào.
- Cách phát hiện phiên bản mới, kích hoạt worker mới và loại bỏ cache cũ.
- Có cache dữ liệu nhạy cảm hoặc response dành riêng cho người dùng không.
- Cách ứng dụng xử lý đăng xuất, thu hồi phiên và thay đổi quyền khi nội dung còn trong cache.
- Có đường cập nhật khẩn cấp nếu worker hoặc bundle bị phát hành sai không.

Cache không nên làm lộ dữ liệu cá nhân hoặc response được phân quyền cho người dùng khác. Cần xem header cache, logic cache trong worker và cách server phân loại response. Khi thay đổi service worker, cần kiểm thử quá trình chuyển phiên bản để tránh một nhóm người dùng tiếp tục chạy mã cũ ngoài dự kiến.

## 11. Quy trình review có kiểm soát

Một quy trình thực tế có thể thực hiện theo các bước sau:

### Bước 1: Xác nhận scope và quy tắc thao tác

Ghi rõ domain, route, môi trường, tài khoản thử nghiệm, hostname bên thứ ba được phép quan sát, giới hạn request và loại dữ liệu được xử lý. Xác định đầu mối liên hệ khi phát hiện tài sản hoặc nội dung nhạy cảm.

### Bước 2: Khám phá và lập inventory

Quan sát HTML, Network panel, manifest, service worker và tài nguyên tải theo route. Ghi URL, loại asset, hostname, initiator, hash, owner dự kiến và thời điểm quan sát. Đánh dấu tài sản chưa rõ nguồn để xác minh.

### Bước 3: Thu thập bản sao trong phạm vi

Tải các bundle và source map công khai cần thiết theo giới hạn đã phê duyệt. Lưu hash, URL và thời điểm thu thập. Không đăng lại bundle có dữ liệu nhạy cảm vào kho công khai hoặc công cụ phân tích bên ngoài chưa được phê duyệt.

### Bước 4: Phân tích tĩnh

Đọc mã đã minify hoặc định dạng lại để tìm cấu hình, endpoint, dependency, xử lý token, DOM sink, `postMessage`, redirect, debug code và source map. Dùng kết quả tìm kiếm như gợi ý để xem ngữ cảnh; tên hàm hoặc chuỗi khớp không tự chứng minh lỗ hổng.

### Bước 5: Đối chiếu với cấu hình và nguồn gốc

So sánh bundle với repository, lockfile, manifest, build output và cấu hình CSP/SRI. Xác định khác biệt giữa bản đang phục vụ và bản dự kiến phát hành. Gắn từng phát hiện với asset, owner, môi trường và chức năng.

### Bước 6: Xác minh an toàn

Ưu tiên xác minh bằng cấu hình, mã nguồn, tài khoản thử nghiệm và dữ liệu giả. Với vấn đề cần kiểm tra runtime, dùng thao tác chỉ đọc và trường hợp kiểm thử đã thống nhất. Không khai thác endpoint, sử dụng secret tìm thấy, truy cập dữ liệu của người khác hoặc làm thay đổi trạng thái thật nếu chưa có phê duyệt cụ thể.

### Bước 7: Báo cáo và theo dõi

Ghi rõ bằng chứng, tác động, mức độ chắc chắn, phạm vi, owner, khuyến nghị và cách kiểm tra lại. Chuyển phát hiện cho nhóm chịu trách nhiệm, theo dõi đến khi sửa và xác minh bundle mới đã được phát hành đến các điểm phân phối.

```mermaid
flowchart TD
    A[Phê duyệt scope] --> B[Khám phá JS assets]
    B --> C[Inventory và hash]
    C --> D[Review bundle / source map / dependency]
    D --> E[Đối chiếu server và cấu hình]
    E --> F[Xác minh an toàn]
    F --> G[Evidence và owner]
    G --> H[Khắc phục và phát hành]
    H --> I[Kiểm tra lại asset đã phân phối]
```

## 12. Đánh giá và ghi nhận phát hiện

Một phát hiện tốt cần đủ thông tin để nhóm phát triển tái hiện và sửa mà không phải suy đoán. Có thể dùng cấu trúc:

| Trường | Nội dung |
|---|---|
| Finding ID | Mã định danh phát hiện |
| Asset | URL, hash, loại bundle và môi trường |
| Location | File, module, function hoặc vị trí trong source map |
| Observation | Điều đã quan sát được, mô tả trung lập |
| Security impact | Dữ liệu, quyền hoặc chức năng có thể bị ảnh hưởng |
| Validation | Cách xác minh, tài khoản thử nghiệm và giới hạn đã dùng |
| Confidence | Đã xác nhận, có dấu hiệu hoặc cần owner xác minh |
| Owner | Nhóm chịu trách nhiệm mã hoặc tích hợp |
| Recommendation | Thay đổi cần thực hiện và vị trí kiểm soát phù hợp |
| Retest | Bundle/hash mới và bước xác minh sau khắc phục |

Phân biệt rõ quan sát và kết luận. Ví dụ, “bundle chứa URL `/admin/reports`” là quan sát; “người dùng thường có thể truy cập báo cáo quản trị” chỉ là kết luận khi đã xác minh quyền phía server. Tương tự, một chuỗi giống API key cần được owner xác minh trước khi phân loại là credential bị lộ.

Mức độ ưu tiên nên xét khả năng tiếp cận, dữ liệu, quyền, tác động, khả năng khai thác và phạm vi phân phối bundle. Một lỗi trong bundle dùng chung cho mọi trang có thể có phạm vi ảnh hưởng rộng hơn lỗi chỉ xuất hiện trong một route giới hạn.

## 13. Ví dụ tổng hợp: review JavaScript của cổng khách hàng

Giả sử cổng khách hàng có bundle chính, chunk quản trị, script analytics, widget hỗ trợ, service worker và API backend.

Trong quá trình review có kiểm soát, nhóm ghi nhận:

| Quan sát | Câu hỏi cần xác minh | Hướng xử lý |
|---|---|---|
| Source map của bundle công khai truy cập được | Có chứa `sourcesContent`, comment hoặc đường dẫn nội bộ ngoài chủ đích không? | Xác nhận chính sách công bố; chuyển map sang kho debug riêng nếu cần |
| Bundle có route `/admin/reports` | Server có kiểm tra role và quyền trên từng báo cáo không? | Kiểm tra authorization phía server và kiểm thử bằng tài khoản thử nghiệm |
| Runtime config có API base URL | Hostname có đúng môi trường và có lộ endpoint nội bộ không? | Chuẩn hóa cấu hình và loại bỏ giá trị không cần công khai |
| Script analytics bên thứ ba | Dữ liệu nào được gửi và có chứa thông tin phiên hoặc dữ liệu cá nhân không? | Giới hạn trường dữ liệu, consent và nguồn script |
| Dữ liệu API được đưa vào `innerHTML` | Dữ liệu có được sanitize theo ngữ cảnh trước khi render không? | Dùng text rendering hoặc sanitizer được duy trì |
| Service worker cache response | Có cache response cá nhân hoặc dữ liệu sau đăng xuất không? | Rà soát cache policy, xóa cache và xử lý phiên |

Nhóm không kết luận lỗ hổng chỉ từ sự hiện diện của route, source map hoặc thư viện. Mỗi mục được gắn với asset, bằng chứng và owner; các kiểm tra runtime dùng tài khoản thử nghiệm, dữ liệu giả và thao tác chỉ đọc. Sau khắc phục, nhóm xác minh lại hash bundle, cấu hình phân phối và hành vi trên môi trường đã được phê duyệt.

## 14. Theo dõi thay đổi JavaScript asset

JavaScript asset thay đổi thường xuyên theo mỗi lần phát hành, cập nhật dependency, cấu hình tag manager hoặc thay đổi nhà cung cấp. Inventory cần được cập nhật để phát hiện thay đổi ngoài dự kiến.

Các sự kiện nên theo dõi:

- Bundle hoặc chunk mới được thêm, xóa hoặc đổi hash.
- Script mới được tải từ hostname chưa có trong danh mục.
- Source map được công khai hoặc thay đổi trạng thái truy cập.
- Dependency hoặc phiên bản thư viện thay đổi.
- CSP, SRI, import map hoặc runtime config thay đổi.
- Third-party script được thêm hoặc đổi nhà cung cấp.
- Service worker, cache scope hoặc quy tắc cập nhật thay đổi.
- Endpoint, hostname hoặc dữ liệu gửi đến bên thứ ba thay đổi.
- Debug mode hoặc feature flag nhạy cảm xuất hiện trong production.

Có thể tự động so sánh manifest, hash bundle, danh sách script và CSP giữa các bản phát hành. Cảnh báo nên phân biệt thay đổi đã được phê duyệt với thay đổi không có ticket hoặc không có owner. Hash thay đổi không tự chứng minh bị xâm nhập; nó là tín hiệu để đối chiếu với release và nguồn build.

Một số chỉ số có thể theo dõi:

- Số JavaScript asset đang hoạt động chưa có owner.
- Số hostname script mới chưa được phê duyệt.
- Tỷ lệ bundle production có hash và nguồn build truy vết được.
- Số source map công khai ngoài chính sách.
- Số dependency lỗi thời hoặc có cảnh báo bảo mật chưa xử lý.
- Số phát hiện secret hoặc dữ liệu nhạy cảm đã được xác nhận trong bundle.
- Tỷ lệ third-party script có mục đích, owner và phạm vi dữ liệu được ghi nhận.
- Thời gian từ khi bundle thay đổi bất thường đến khi được xác minh.

## 15. Những hiểu lầm thường gặp

- **“JavaScript đã minify nên không thể đọc.”** Minification làm mã khó đọc hơn nhưng không bảo vệ bí mật; bundle vẫn có thể được tải và phân tích.
- **“Không có source map nghĩa là không thể review.”** Mã đã bundle vẫn có thể được kiểm tra, dù việc truy vết về nguồn khó hơn.
- **“Route bị ẩn thì người dùng không thể gọi.”** Client không phải ranh giới phân quyền. Server cần kiểm tra quyền trên từng request.
- **“Mọi API key trong bundle đều là secret.”** Cần phân biệt public identifier với credential có quyền; owner phải xác minh quyền thực tế.
- **“Script của nhà cung cấp uy tín thì không cần review.”** Script bên thứ ba chạy trong trang có thể tiếp cận DOM và dữ liệu mà trang xử lý.
- **“CSP giải quyết mọi rủi ro JavaScript.”** CSP là lớp giảm thiểu; nó không thay thế xử lý DOM an toàn, kiểm soát quyền server hoặc quản lý dependency.
- **“Hash URL chứng minh nội dung an toàn.”** Hash giúp nhận diện nội dung, không chứng minh nội dung không có lỗi hoặc mã độc.
- **“Một lần crawl là đủ.”** Chunk động, route khác nhau, consent và service worker có thể làm thay đổi tập asset được tải.
- **“Tìm thấy endpoint là đã chứng minh có lỗ hổng.”** Cần xác minh quyền, dữ liệu và hành vi phía server trước khi kết luận.

## 16. Checklist JavaScript asset review

- [ ] Phạm vi domain, route, môi trường và giới hạn thao tác đã được phê duyệt chưa?
- [ ] Đã khám phá entry bundle, chunk động, vendor bundle, worker và runtime config chưa?
- [ ] Mỗi asset có URL, hostname, loại, hash, initiator, môi trường và owner chưa?
- [ ] Đã phân biệt first-party và third-party bằng nguồn sở hữu có thể xác minh chưa?
- [ ] Source map có được đánh giá theo chính sách công bố và nội dung thực tế không?
- [ ] Đã rà soát endpoint, hostname, debug config, feature flag và dữ liệu nhạy cảm chưa?
- [ ] Đã xác minh mọi quyết định phân quyền quan trọng được thực thi ở server chưa?
- [ ] Đã review token storage, logging, analytics và dữ liệu gửi đến script bên ngoài chưa?
- [ ] Đã kiểm tra DOM sink, `postMessage`, redirect và xử lý URL chưa?
- [ ] Dependency, phiên bản, lockfile, SRI và CSP đã được đối chiếu chưa?
- [ ] Service worker và cache có thể giữ dữ liệu cá nhân hoặc mã cũ ngoài dự kiến không?
- [ ] Phát hiện có bằng chứng, mức độ chắc chắn, owner và khuyến nghị rõ ràng chưa?
- [ ] Việc xác minh đã dùng tài khoản/dữ liệu thử nghiệm và tuân thủ giới hạn scope chưa?
- [ ] Sau khắc phục đã kiểm tra lại bundle, hash và các điểm phân phối liên quan chưa?

## Kết luận

JavaScript asset review giúp làm rõ những gì ứng dụng gửi đến trình duyệt, những dịch vụ mà mã client kết nối và cách dữ liệu, phiên và quyền được xử lý trong giao diện. Khi khám phá có kiểm soát, lập inventory theo URL và hash, rà soát bundle, source map, dependency, script bên thứ ba và logic DOM, rồi xác minh các quyết định bảo mật ở phía server, đội ngũ có thể phát hiện tài sản bị bỏ sót, giảm nguy cơ lộ dữ liệu và theo dõi thay đổi trong bề mặt tấn công của ứng dụng web.
