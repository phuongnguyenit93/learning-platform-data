# Ứng dụng native, đa nền tảng, hybrid và Progressive Web App

> **Chương:** Tổng quan di động  
> **Phạm vi:** Phát triển ứng dụng Android và iOS, từ SDK gốc đến giải pháp dùng chung mã nguồn và ứng dụng chạy qua công nghệ web.

Một sản phẩm chạy trên điện thoại có thể được xây dựng theo nhiều cách. Hai ứng dụng trông gần giống nhau trên màn hình có thể khác hoàn toàn về ngôn ngữ lập trình, cách vẽ giao diện, quyền truy cập hệ điều hành, khả năng hoạt động ngoại tuyến và quy trình phát hành. Hiểu đúng các cách tiếp cận này giúp nhóm chọn kiến trúc phù hợp với yêu cầu sản phẩm thay vì chọn công nghệ chỉ vì quen thuộc.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **native**, **đa nền tảng**, **hybrid** và **Progressive Web App (PWA)** theo môi trường thực thi, cách xây dựng giao diện và kênh phân phối.
2. Mô tả cách từng hướng tiếp cận tương tác với SDK của Android/iOS, vòng đời ứng dụng, quyền truy cập thiết bị và lưu trữ ngoại tuyến.
3. Giải thích những gì có thể tái sử dụng giữa Android và iOS, cùng các phần vẫn cần triển khai riêng cho từng hệ điều hành.
4. Đánh giá lựa chọn công nghệ dựa trên tính năng, hiệu năng, trải nghiệm người dùng, năng lực nhóm, chi phí bảo trì và yêu cầu phát hành.
5. Xây dựng lập luận kỹ thuật cho một bài toán di động cụ thể và xác định những rủi ro cần kiểm chứng bằng bản thử nghiệm.

## 1. Bốn cách tiếp cận có gì khác nhau?

Trước hết cần tách ba câu hỏi: **giao diện được tạo bằng gì**, **mã nguồn chạy trong môi trường nào**, và **người dùng nhận bản cập nhật qua đâu**. Các thuật ngữ trong thực tế đôi khi giao nhau. Chẳng hạn, một ứng dụng hybrid cũng chạy được trên nhiều nền tảng, nhưng khi nói "đa nền tảng" trong bài này, ta chủ yếu xét các framework chia sẻ mã ứng dụng để tạo ứng dụng Android/iOS như Flutter, React Native hoặc Kotlin Multiplatform.

| Hướng tiếp cận | Giao diện và môi trường chạy | Công nghệ tiêu biểu | Cách cung cấp đến người dùng |
| --- | --- | --- | --- |
| **Native (gốc)** | Dùng SDK và framework UI của từng hệ điều hành; mã ứng dụng tích hợp trực tiếp với API nền tảng. | Android: Kotlin, Jetpack Compose hoặc Views; iOS: Swift, SwiftUI hoặc UIKit. | Thường là gói ứng dụng Android/iOS qua cửa hàng hoặc phân phối nội bộ. |
| **Đa nền tảng (cross-platform)** | Chia sẻ một phần đáng kể mã; UI có thể do engine tự vẽ, ánh xạ thành thành phần native, hoặc được xây riêng từng nền tảng. | Flutter, React Native, Kotlin Multiplatform. | Thường tạo gói ứng dụng riêng cho Android và iOS. |
| **Hybrid** | Giao diện HTML/CSS/JavaScript chạy trong **WebView** nằm bên trong vỏ ứng dụng native; gọi tính năng thiết bị qua cầu nối/plugin. | Ionic + Capacitor; các ứng dụng dựa trên WebView. | Thường cài đặt như ứng dụng Android/iOS; cập nhật phần native vẫn theo quy trình nền tảng. |
| **PWA** | Ứng dụng web chạy bằng trình duyệt hoặc cửa sổ web đã được cài lên màn hình chính; dùng khả năng của trình duyệt và Web Platform. | HTML/CSS/JavaScript, Web App Manifest, Service Worker. | Truy cập bằng URL; có thể được cài khi trình duyệt/nền tảng hỗ trợ. |

**Điểm dễ nhầm:** "cài được lên điện thoại" không có nghĩa là "native". Ứng dụng hybrid được đóng gói như app thông thường; PWA có thể có biểu tượng trên màn hình chính; ứng dụng Flutter có thể vẽ phần lớn giao diện bằng engine riêng. Cần xem kiến trúc thực tế mới xác định được công nghệ.

```mermaid
flowchart TD
    A["Sản phẩm dành cho thiết bị di động"] --> B{"Cách xây dựng và chạy giao diện?"}
    B -->|"SDK/UI của từng OS"| C["Native Android + iOS"]
    B -->|"Framework dùng chung mã"| D["Đa nền tảng"]
    B -->|"Web UI trong WebView"| E["Hybrid"]
    B -->|"Web UI trong trình duyệt"| F["PWA"]
    C --> G["Thường phát hành gói Android/iOS"]
    D --> G
    E --> G
    F --> H["Phát hành trên web; cài đặt tùy hỗ trợ"]
```

Sơ đồ thể hiện con đường triển khai thông dụng, không phải ranh giới tuyệt đối: một sản phẩm có thể kết hợp nhiều kỹ thuật, chẳng hạn ứng dụng native hiển thị một trang web cho phần trợ giúp, hoặc PWA được đưa vào một vỏ native để phân phối trên cửa hàng ứng dụng.

## 2. Phát triển native: làm việc trực tiếp với Android và iOS

### 2.1. Cấu trúc và công cụ

Với Android, nhóm thường dùng **Kotlin** (hoặc Java), Android SDK, Android Studio và các thư viện của hệ sinh thái Android. UI có thể được tạo bằng **Jetpack Compose** hoặc hệ thống **View/XML**. Với iOS, nhóm thường dùng **Swift** (hoặc Objective-C), iOS SDK và Xcode; UI có thể dùng **SwiftUI** hoặc **UIKit**.

Ví dụ, cùng một nhãn trạng thái đồng bộ nhưng phần giao diện cần hai cách cài đặt khác nhau:

```kotlin
// Android: Jetpack Compose
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun SyncStatus(pendingCount: Int) {
    Text("Bản ghi chưa đồng bộ: $pendingCount")
}
```

```swift
// iOS: SwiftUI
import SwiftUI

struct SyncStatus: View {
    let pendingCount: Int

    var body: some View {
        Text("Bản ghi chưa đồng bộ: \(pendingCount)")
    }
}
```

Đây là hai ví dụ UI tối giản: số bản ghi thực tế cần được lấy từ tầng dữ liệu và cập nhật theo trạng thái ứng dụng. Khi làm native, ta có thể dùng trực tiếp các API dành cho quyền truy cập, vị trí, máy ảnh, thông báo, lưu trữ an toàn, tác vụ nền và tích hợp sâu với hệ điều hành.

### 2.2. Điểm mạnh

- **Chủ động sử dụng tính năng nền tảng:** tiếp cận API mới khi SDK cung cấp, kiểm soát tốt các thành phần hệ điều hành và cơ chế truy cập tài nguyên.
- **Tùy biến sâu trải nghiệm Android/iOS:** điều hướng, cử chỉ, trợ năng, widget, thông báo hoặc tích hợp hệ thống có thể được thiết kế sát kỳ vọng của người dùng mỗi nền tảng.
- **Kiểm soát và đo đạc hiệu năng:** thuận tiện khi tối ưu khởi động, tác vụ thời gian thực, xử lý đa phương tiện, bộ nhớ, pin và các đường đi phụ thuộc nhiều vào phần cứng.
- **Ít phụ thuộc vào lớp trừu tượng đa nền tảng:** khi API nền tảng thay đổi, nhóm có thể xử lý trực tiếp tại mã Android/iOS.

### 2.3. Chi phí và giới hạn

Một chức năng thường cần được triển khai, kiểm thử và duy trì ở **hai codebase**, dù backend, thiết kế, quy tắc nghiệp vụ hay đặc tả API có thể dùng chung. Nhóm cần kỹ năng chuyên sâu cho Android lẫn iOS; lỗi nền tảng, điều kiện thiết bị và quy trình ký/phát hành cũng khác nhau. Native vì thế không tự động đồng nghĩa với "nhanh hơn" hoặc "đắt hơn" trong mọi dự án: chi phí thực tế còn phụ thuộc phạm vi sản phẩm, thư viện, mức độ tái sử dụng và tổ chức đội ngũ.

**Phù hợp khi:** sản phẩm đòi hỏi tích hợp hệ điều hành sâu, cần áp dụng sớm API mới, tương tác phần cứng phức tạp hoặc yêu cầu trải nghiệm riêng biệt cao trên từng nền tảng. Ví dụ: ứng dụng xử lý âm thanh thời gian thực, thiết bị y tế có SDK chuyên dụng, sản phẩm có nhiều tính năng đặc thù Android/iOS.

## 3. Đa nền tảng: chia sẻ mã nhưng vẫn cần hiểu từng hệ điều hành

Mục tiêu của hướng đa nền tảng là giảm công sức lặp lại khi phát triển Android và iOS. Tuy nhiên, **chia sẻ mã nguồn không đồng nghĩa với chia sẻ 100% chức năng**. Quyền truy cập, vòng đời, xử lý nền, SDK thiết bị, thông báo đẩy, mua hàng trong ứng dụng và quy trình phát hành vẫn có thể cần mã hoặc cấu hình riêng.

### 3.1. Ba kiểu chia sẻ đáng chú ý

| Công nghệ | Phần thường dùng chung | Giao diện được tạo như thế nào? | Tình huống cần chú ý |
| --- | --- | --- | --- |
| **Flutter** | UI, xử lý trạng thái, logic nghiệp vụ và phần lớn tầng dữ liệu viết bằng Dart. | Flutter chủ yếu vẽ UI qua hệ thống rendering của riêng mình; kết nối API native qua plugin/platform channel. | Kiểm tra plugin, kích thước gói, độ mượt đồ họa và mức độ phù hợp với giao diện nền tảng. |
| **React Native** | Thành phần giao diện và logic ứng dụng viết bằng JavaScript/TypeScript. | Framework kết nối thành phần React với thành phần/khả năng nền tảng, dùng cơ chế tích hợp native phù hợp kiến trúc hiện hành. | Kiểm tra native module, hiệu năng luồng xử lý, tương thích thư viện và khác biệt Android/iOS. |
| **Kotlin Multiplatform (KMP)** | Thường chia sẻ logic nghiệp vụ, mạng, mô hình dữ liệu và các tầng có thể tái sử dụng bằng Kotlin. | Có thể giữ UI riêng bằng Compose trên Android, SwiftUI trên iOS; cũng có lựa chọn chia sẻ UI bằng công nghệ tương ứng. | Xác định rõ ranh giới chia sẻ mã, khả năng tích hợp iOS và mức độ phù hợp với kỹ năng nhóm. |

Điểm cần nhớ là **"đa nền tảng" nói về chiến lược chia sẻ mã**, không nhất thiết nói về một cơ chế vẽ giao diện duy nhất. Các framework trên có kiến trúc và đặc điểm vận hành khác nhau; không thể lấy kết quả hiệu năng của framework này để kết luận cho framework khác.

### 3.2. Ví dụ chia sẻ nghiệp vụ và giữ phần tích hợp riêng

Giả sử một ứng dụng kỹ thuật viên có quy tắc: "Mỗi biên bản phải có mã thiết bị, thời điểm ghi nhận và trạng thái xử lý". Nhóm có thể chia sẻ quy tắc kiểm tra dữ liệu, đối tượng `Report`, logic tạo hàng đợi đồng bộ và mã gọi API. Tuy nhiên, chọn ảnh từ thư viện, xin quyền truy cập vị trí hoặc đăng ký thông báo có thể đi qua các adapter riêng:

```text
                    Mã dùng chung
     +---------------------------------------+
     | Report, Validation, Repository, Sync |
     +-------------------+-------------------+
                         |
                Interface/Adapter
                  /           \
       Android SDK             iOS SDK
   (quyền, camera, nền)    (quyền, camera, nền)
```

Một ranh giới đơn giản có thể biểu diễn bằng giả mã:

```text
interface LocationReader:
    getCurrentLocation() -> LocationResult

class CreateReport:
    execute(input):
        validate(input)
        localDatabase.save(input, syncStatus = PENDING)
        syncQueue.enqueue(input.id)
```

`LocationReader` được hiện thực theo API của từng hệ điều hành; `CreateReport` là nghiệp vụ có thể chia sẻ. Mã này minh họa cách phân lớp, không phải mã nguồn có thể biên dịch trực tiếp.

### 3.3. Khi nào đa nền tảng mang lại lợi ích?

Đa nền tảng thường hiệu quả khi Android và iOS có **chức năng, luồng nghiệp vụ và thiết kế gần nhau**, đặc biệt với sản phẩm cần ra mắt đồng thời. Một nhóm có thể dùng chung quy tắc nghiệp vụ, giao diện và bộ kiểm thử ở những phần được framework hỗ trợ. Nhưng nếu ứng dụng phụ thuộc plugin thiếu bảo trì, có nhiều SDK phần cứng chỉ hỗ trợ native hoặc phải tạo UI khác biệt sâu, lợi ích dùng chung có thể giảm đáng kể.

Trước khi quyết định, cần tạo bản thử nghiệm tích hợp những phần **khó nhất**, chẳng hạn quét mã, ghi âm lâu, vị trí nền, Bluetooth, lưu trữ an toàn hoặc đồng bộ dữ liệu; màn hình danh sách đơn giản không đủ chứng minh tính phù hợp của framework.

## 4. Hybrid: công nghệ web bên trong vỏ ứng dụng native

Ứng dụng hybrid sử dụng HTML, CSS và JavaScript/TypeScript để xây dựng UI, sau đó chạy UI trong **Android WebView** hoặc **WKWebView trên iOS**. Vỏ ứng dụng native tạo điểm khởi chạy và có thể kết nối từ JavaScript đến tính năng thiết bị qua **plugin/cầu nối (bridge)**. Một lựa chọn phổ biến cho mô hình này là kết hợp Ionic với Capacitor.

```mermaid
flowchart LR
    W["HTML/CSS/JavaScript"] --> V["WebView trong ứng dụng"]
    V <--> B["Plugin / cầu nối"]
    B <--> O["API Android hoặc iOS"]
```

Ví dụ, với plugin camera đã được cài đặt và cấu hình cho dự án Capacitor, mã web có thể yêu cầu chọn hoặc chụp ảnh:

```typescript
import { Camera, CameraResultType } from '@capacitor/camera';

async function pickInspectionPhoto() {
  const photo = await Camera.getPhoto({
    quality: 75,
    resultType: CameraResultType.Uri,
  });

  return photo.webPath; // URI để hiển thị ảnh trong giao diện web
}
```

Mẫu này chỉ mô tả thao tác gọi plugin. Trong ứng dụng thực tế phải xử lý người dùng hủy thao tác, quyền truy cập, lỗi thiết bị, kích thước ảnh và nơi lưu dữ liệu; `webPath` không có nghĩa ảnh đã được lưu bền vững hoặc đã tải lên máy chủ.

**Ưu điểm:** tái sử dụng kiến thức và thành phần web; tốc độ triển khai giao diện và biểu mẫu thường tốt nếu đội ngũ đã có ứng dụng web; có thể phát hành dưới dạng app để dùng các cơ chế phân phối thông thường. **Giới hạn:** thao tác UI nặng, đồ họa phức tạp hoặc tương tác cảm ứng tần suất cao phải được kiểm tra trên WebView thực; API thiết bị phụ thuộc plugin; thay đổi mã native/plugin có thể đòi hỏi bản build và phát hành mới.

Một ứng dụng hybrid có thể đóng gói tài nguyên web để **mở giao diện khi mất mạng**. Nhưng để làm việc ngoại tuyến thực sự, nó vẫn cần cơ chế lưu dữ liệu cục bộ, hàng đợi và đồng bộ. Không thể suy ra "hybrid luôn cần mạng" chỉ từ việc dùng công nghệ web.

**Phù hợp khi:** sản phẩm chủ yếu là biểu mẫu, tra cứu, quy trình nghiệp vụ, màn hình nội dung; có đội ngũ web mạnh; yêu cầu thiết bị nằm trong các API đã có plugin đáng tin cậy. Cần thận trọng nếu sản phẩm có nhiều hoạt động nền, xử lý ảnh/video nặng hoặc cần tương tác sâu với hệ điều hành.

## 5. Progressive Web App: trải nghiệm ứng dụng từ nền tảng web

**PWA** là một cách xây ứng dụng web để có trải nghiệm phù hợp trên thiết bị, trong đó các khả năng thường gặp gồm cài đặt từ trình duyệt, chạy trong cửa sổ độc lập, lưu tài nguyên để sử dụng ngoại tuyến và dùng một số API thiết bị. PWA vẫn thuộc **Web Platform**; phạm vi tính năng phụ thuộc trình duyệt, hệ điều hành và điều kiện bảo mật.

Ba thành phần thường gặp:

1. **Ứng dụng web đáp ứng màn hình:** giao diện phù hợp điện thoại, điều hướng bằng URL, có khả năng truy cập bằng trình duyệt.
2. **Web App Manifest:** cung cấp tên, biểu tượng, màu sắc và chế độ hiển thị để trình duyệt có cơ sở đề xuất cài đặt khi đáp ứng điều kiện.
3. **Service Worker:** mã chạy theo vòng đời do trình duyệt quản lý, có thể chặn/xử lý một số yêu cầu mạng và hỗ trợ chiến lược cache. Service Worker không phải tiến trình nền luôn hoạt động.

### 5.1. Manifest và đăng ký Service Worker

Ví dụ `manifest.webmanifest` cho ứng dụng kiểm tra thiết bị:

```json
{
  "name": "Nhật ký kiểm tra thiết bị",
  "short_name": "Nhật ký",
  "start_url": "/",
  "scope": "/",
  "display": "standalone",
  "icons": [
    { "src": "/icons/icon-192.png", "sizes": "192x192", "type": "image/png" },
    { "src": "/icons/icon-512.png", "sizes": "512x512", "type": "image/png" }
  ]
}
```

Trang HTML cần liên kết đến manifest, chẳng hạn bằng thẻ `<link rel="manifest" href="/manifest.webmanifest">`. Trong mã chạy ở trang web:

```javascript
if ('serviceWorker' in navigator) {
  navigator.serviceWorker.register('/sw.js').catch(error => {
    console.error('Không thể đăng ký Service Worker:', error);
  });
}
```

Ví dụ Service Worker dưới đây cache **tài nguyên giao diện tĩnh**, không cache API chứa dữ liệu nhạy cảm:

```javascript
const CACHE_NAME = 'inspection-shell-v1';
const APP_SHELL = ['/', '/styles.css', '/app.js'];

self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(CACHE_NAME).then(cache => cache.addAll(APP_SHELL))
  );
});

self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys().then(names => Promise.all(
      names
        .filter(name => name.startsWith('inspection-shell-') && name !== CACHE_NAME)
        .map(name => caches.delete(name))
    ))
  );
});

self.addEventListener('fetch', event => {
  const request = event.request;
  const url = new URL(request.url);

  if (request.method !== 'GET' || url.origin !== self.location.origin ||
      url.pathname.startsWith('/api/')) return;

  event.respondWith(
    caches.match(request).then(cached => cached || fetch(request))
  );
});
```

Đây là bản minh họa **cache-first** cho tài nguyên cùng nguồn gốc. Các tệp trong `APP_SHELL` phải thực sự tồn tại thì bước cài cache mới thành công; đường dẫn khác chưa được cache có thể không mở được khi offline. Sản phẩm thực tế cần chiến lược riêng cho điều hướng, cập nhật giao diện, lỗi mạng và dung lượng cache. Đổi tên phiên bản cache hoặc áp dụng cơ chế cập nhật phù hợp để không giữ tài nguyên cũ mãi mãi. Các thao tác Service Worker thông thường yêu cầu **HTTPS** (localhost được phép trong môi trường phát triển).

### 5.2. Offline không chỉ là cache HTML

Cache giúp nạp giao diện và tài nguyên đã lưu, nhưng dữ liệu người dùng như biên bản mới, ảnh đính kèm, danh sách công việc và trạng thái đồng bộ phải được quản lý riêng. Với PWA, **IndexedDB** thường thích hợp cho dữ liệu có cấu trúc và hàng đợi thao tác. Khi kết nối trở lại, ứng dụng chủ động gửi các thay đổi lên máy chủ và giải quyết xung đột. Dung lượng lưu trữ có giới hạn, và hệ điều hành/trình duyệt có thể thu hồi dữ liệu theo chính sách; vì thế không được coi cache hay dữ liệu web cục bộ là bản sao lưu duy nhất.

**Giới hạn quan trọng:** khả năng cài đặt, thông báo đẩy, quyền thiết bị, đồng bộ nền và hoạt động khi ứng dụng đóng có thể khác nhau giữa các trình duyệt và phiên bản Android/iOS. Không nên thiết kế tính năng sống còn dựa vào giả định Service Worker sẽ tự chạy đúng một thời điểm hoặc chạy liên tục khi ứng dụng bị đóng.

**Phù hợp khi:** nội dung cập nhật thường xuyên, phân phối bằng đường dẫn quan trọng, cần dùng ngay mà không buộc tải ứng dụng, thao tác phần cứng hạn chế, hoặc cần phục vụ đồng thời cả máy tính lẫn điện thoại. PWA đặc biệt đáng cân nhắc cho cổng dịch vụ, catalog, biểu mẫu đơn giản và ứng dụng tra cứu.

## 6. Những vấn đề di động mà cả bốn hướng đều phải giải quyết

Khác biệt công nghệ không xóa bỏ các ràng buộc nền tảng. Một thiết kế chạy tốt trên máy phát triển vẫn có thể thất bại trên thiết bị thật nếu bỏ qua vòng đời, quyền, lưu trữ và trạng thái mạng.

### 6.1. Vòng đời và tác vụ nền

- Ứng dụng có thể chuyển từ màn hình đang mở sang trạng thái nền, bị hệ điều hành giới hạn hoặc bị kết thúc để giải phóng tài nguyên. Người dùng cũng có thể chủ động đóng ứng dụng.
- Android và iOS có **cơ chế vòng đời, lịch thực thi nền và chính sách pin khác nhau**. Tác vụ nền cần dùng API phù hợp từng nền tảng; chỉ lập một timer chạy liên tục trong JavaScript hoặc trong UI không bảo đảm công việc sẽ hoàn thành.
- Với framework đa nền tảng và hybrid, một số hoạt động nền cần **mã tích hợp native**. Với PWA, thời điểm và thời lượng chạy của Service Worker do trình duyệt quản lý; một số API nền có hỗ trợ hạn chế tùy môi trường.

Ví dụ: "đồng bộ khi người dùng mở lại app hoặc mạng trở lại" thường dễ đảm bảo hơn "chắc chắn tải ảnh lên đúng 02:00 dù người dùng đã tắt ứng dụng". Nếu sản phẩm đòi hỏi thời điểm chính xác, cần xác minh các giới hạn thực tế và có cơ chế xử lý lại ở phía máy chủ.

### 6.2. Quyền truy cập và tính riêng tư

Quyền camera, vị trí, micro, thư viện ảnh và thông báo phải được yêu cầu theo **nhu cầu thực tế**. Thao tác xin quyền nên diễn ra gần thời điểm người dùng sử dụng tính năng, có giải thích rõ mục đích và cách xử lý khi bị từ chối hoặc quyền bị thu hồi. Với native hoặc ứng dụng đóng gói, ngoài mã xin quyền còn có metadata/cấu hình hệ điều hành; với PWA, API cần được trình duyệt hỗ trợ và thường yêu cầu **ngữ cảnh bảo mật, quyền người dùng và tương tác phù hợp**.

Không dùng việc chọn Flutter, React Native, Capacitor hay PWA như bảo đảm rằng một quyền đã được hỗ trợ giống hệt trên mọi thiết bị. Phải kiểm chứng các quyền đặc biệt như vị trí nền, truy cập Bluetooth, thư viện ảnh hoặc thông báo theo **nền tảng và phiên bản mục tiêu**.

### 6.3. Lưu trữ ngoại tuyến và đồng bộ

Một ứng dụng "offline-first" coi dữ liệu cục bộ là nguồn để người dùng tiếp tục làm việc khi mất mạng, đồng thời coi máy chủ là nơi phối hợp dữ liệu giữa các thiết bị. Quy trình điển hình:

```mermaid
flowchart LR
    A["Người dùng tạo biên bản"] --> B["Kiểm tra dữ liệu"]
    B --> C["Lưu cục bộ"]
    C --> D["Ghi hàng đợi đồng bộ"]
    D --> E{"Có thể kết nối?"}
    E -->|"Chưa"| F["Giữ trạng thái đang chờ"]
    F --> E
    E -->|"Có"| G["Gửi tới API"]
    G --> H{"Máy chủ xác nhận?"}
    H -->|"Có"| I["Đánh dấu đã đồng bộ"]
    H -->|"Lỗi/xung đột"| J["Thử lại hoặc xử lý xung đột"]
    J --> D
```

Thiết kế cần làm rõ:

| Vấn đề | Cách xử lý đáng cân nhắc |
| --- | --- |
| Người dùng lưu khi mất mạng | Lưu giao dịch vào SQLite/Room/Core Data hoặc giải pháp cục bộ phù hợp; với web/PWA thường dùng IndexedDB. |
| Yêu cầu gửi lại nhiều lần | Gắn **mã yêu cầu/idempotency key** để máy chủ tránh tạo bản ghi trùng. |
| Hai thiết bị cùng sửa | Dùng phiên bản bản ghi, dấu thời gian thích hợp và quy tắc giải quyết xung đột được xác định ở nghiệp vụ. |
| Ảnh lớn chưa tải xong | Lưu đường dẫn/tệp bền vững, theo dõi tiến độ và retry; không chỉ dựa vào URI tạm. |
| Mất mạng giữa chừng | Thiết kế thao tác có thể thử lại an toàn, hiển thị trạng thái `Đang chờ`, `Đang đồng bộ`, `Đã đồng bộ`, `Lỗi`. |
| Dữ liệu nhạy cảm | Giảm dữ liệu lưu, dùng cơ chế bảo vệ phù hợp của hệ điều hành/nền tảng, kiểm soát phiên đăng nhập và xóa dữ liệu khi cần. |

**Lưu ý:** lưu trữ trong WebView/PWA có chính sách và giới hạn khác với dữ liệu trong hệ thống tệp hoặc cơ sở dữ liệu native. Không nên mặc định dữ liệu tồn tại vĩnh viễn sau khi người dùng xóa dữ liệu trình duyệt, gỡ ứng dụng hoặc hệ điều hành thu hồi bộ nhớ.

### 6.4. Hiệu năng, trải nghiệm và trợ năng

Thay vì kết luận chung rằng một loại ứng dụng "luôn nhanh hơn", hãy đo các hành vi thực: thời gian mở màn hình đầu tiên, thời gian chạm tới phản hồi, độ mượt cuộn danh sách dài, mức sử dụng bộ nhớ, pin, thời gian xử lý ảnh và tốc độ khôi phục sau khi mất mạng. Các kết quả còn phụ thuộc thiết bị, kích thước dữ liệu và chất lượng triển khai.

Ứng dụng tốt còn cần hỗ trợ kích thước chữ lớn, trình đọc màn hình, tương phản phù hợp, vùng chạm đủ lớn, bàn phím/điều hướng thuận tiện và trạng thái lỗi dễ hiểu. Native, framework đa nền tảng, hybrid và PWA đều có cách hỗ trợ trợ năng, nhưng mức độ thành công phụ thuộc cách xây dựng và kiểm thử.

### 6.5. Bảo mật và phát hành

- Giao tiếp với máy chủ qua HTTPS; kiểm soát token/phiên, quyền truy cập API và dữ liệu có thể xuất hiện trong log.
- Với ứng dụng native hoặc đóng gói: cấu hình định danh ứng dụng, ký mã, chính sách cửa hàng, phiên bản Android/iOS hỗ trợ và chuỗi build phát hành.
- Với framework đa nền tảng/hybrid: theo dõi bảo mật và tính tương thích của **framework, plugin và SDK native**. Việc có thể thay đổi mã web/JavaScript từ xa không cho phép bỏ qua chính sách của cửa hàng hoặc cập nhật mã native khi cần.
- Với PWA: triển khai website an toàn, manifest, Service Worker và cơ chế cập nhật tài nguyên; kiểm soát cache để tránh giữ dữ liệu riêng tư trên thiết bị dùng chung.

## 7. So sánh để chọn hướng triển khai

Bảng dưới dùng các mô tả **mang tính định hướng**, không phải điểm số tuyệt đối. Năng lực của từng ứng dụng phải được xác minh trên thiết bị mục tiêu, đặc biệt khi yêu cầu tính năng phần cứng hoặc tác vụ nền.

| Tiêu chí | Native | Đa nền tảng | Hybrid | PWA |
| --- | --- | --- | --- | --- |
| Dùng chung mã Android/iOS | Thường thấp ở phần UI và mã nền tảng | Thường cao ở các lớp được framework hỗ trợ; phụ thuộc lựa chọn Flutter/RN/KMP | Cao ở UI và nghiệp vụ web | Một codebase web cho trình duyệt hỗ trợ |
| Dùng API thiết bị | Trực tiếp qua SDK | Qua plugin/adapter hoặc mã native | Qua bridge/plugin, phụ thuộc hỗ trợ | Qua Web APIs được trình duyệt cho phép |
| UI đặc thù hệ điều hành | Chủ động nhất | Cần đánh giá từng framework và phần tùy biến | Bị chi phối bởi WebView và UI web | Bị chi phối bởi trình duyệt và Web Platform |
| Ngoại tuyến | Có thể xây đầy đủ | Có thể xây đầy đủ với thư viện và tích hợp phù hợp | Có thể xây nếu đóng gói tài nguyên và lưu dữ liệu | Có thể xây với Service Worker/IndexedDB, tùy hạn mức trình duyệt |
| Phát hành | Chủ yếu app store/nội bộ | Chủ yếu app store/nội bộ | Chủ yếu app store/nội bộ | Qua URL, có thể cho phép cài đặt từ trình duyệt |
| Cập nhật UI/logic | Thường qua bản phát hành ứng dụng | Tùy kiến trúc và quy định nền tảng | Có thể cập nhật phần web theo thiết kế/quy định; native cần phát hành lại | Triển khai web, chú ý vòng đời cache và Service Worker |
| Phụ thuộc bổ sung | SDK và công cụ từng hệ điều hành | Framework + plugin/native module | WebView + plugin/bridge | Browser + khả năng Web APIs |

### 7.1. Quy trình lựa chọn theo yêu cầu

**Bước 1 — Liệt kê tính năng không thể thỏa hiệp.** Ví dụ: đọc NFC, kết nối thiết bị Bluetooth cụ thể, ghi vị trí khi chạy nền, gọi camera liên tục, nhận sự kiện khi ứng dụng bị đóng, mở bằng URL công khai hoặc hỗ trợ ngoại tuyến nhiều ngày. Gắn từng yêu cầu với phiên bản Android/iOS và thiết bị cần hỗ trợ.

**Bước 2 — Xác định kênh tiếp cận người dùng.** Sản phẩm cần có mặt trên cửa hàng ứng dụng? Có cần link chia sẻ dùng ngay? Người dùng thường xuyên mất mạng? Có quy định của doanh nghiệp về cài ứng dụng không? Khả năng phát hành có thể làm thay đổi lựa chọn ngay cả khi UI giống nhau.

**Bước 3 — Đánh giá đội ngũ và mã nguồn hiện có.** Nhóm giàu kinh nghiệm Swift/Kotlin, Dart, TypeScript hay web? Đã có bộ thư viện nghiệp vụ, thiết kế và hệ thống kiểm thử nào? Chi phí học và bảo trì trong nhiều năm quan trọng không kém tốc độ tạo bản đầu tiên.

**Bước 4 — Làm bản thử nghiệm cho rủi ro cao nhất.** Chọn một luồng khó, chẳng hạn: chụp ảnh ở nơi không có mạng, lưu 100 biên bản, đóng/mở ứng dụng, kết nối lại và đồng bộ an toàn. Đo thời gian, bộ nhớ, lỗi và khả năng khôi phục trên **thiết bị thật của cả Android và iOS**.

**Bước 5 — Chọn giải pháp với chi phí vòng đời chấp nhận được.** Tính đến cập nhật SDK, plugin, bảo mật, kiểm thử nền tảng, quy trình phát hành và khả năng thêm tính năng mới. Ghi rõ những trường hợp phải dùng mã native dù ứng dụng chọn framework đa nền tảng.

### 7.2. Ba bài toán minh họa

**Tình huống A — Ứng dụng kỹ thuật viên hiện trường.** Nhân viên cần chụp nhiều ảnh, gắn vị trí, ghi biên bản không có mạng và tải dữ liệu lên khi kết nối lại. **Native hoặc framework đa nền tảng có tầng tích hợp native tốt** là các ứng viên mạnh. Lựa chọn cuối cùng phụ thuộc yêu cầu nền, SDK camera/vị trí, lưu trữ ảnh và độ ổn định đồng bộ. Nếu chỉ cần định vị khi màn hình mở và biểu mẫu đơn giản, hybrid hoặc PWA vẫn có thể khả thi sau khi kiểm chứng API và chính sách lưu trữ trên các thiết bị mục tiêu.

**Tình huống B — Cổng sự kiện công cộng.** Người dùng xem lịch, sơ đồ, tìm kiếm nội dung, nhận đường dẫn chia sẻ; dữ liệu được cập nhật thường xuyên, không đòi hỏi API hệ thống phức tạp. **PWA** là ứng viên đáng xem xét vì truy cập ngay qua URL và tái sử dụng ứng dụng web cho nhiều loại thiết bị. Nếu cửa hàng ứng dụng là kênh bắt buộc, nhóm cần cân nhắc thêm cách đóng gói hoặc phát triển ứng dụng riêng.

**Tình huống C — Công cụ nghiệp vụ có sẵn đội ngũ web.** Phần lớn chức năng là danh sách, biểu mẫu và tra cứu, nhưng cần máy ảnh và một số thông báo. **Hybrid** có thể tận dụng công nghệ web và plugin; **React Native/Flutter** cũng đáng so sánh nếu UX cảm ứng, hiệu năng hoặc định hướng mở rộng đòi hỏi. Hãy thử sớm plugin camera, lưu trữ và thông báo trên Android/iOS, thay vì quyết định chỉ dựa vào tốc độ dựng màn hình đầu tiên.

Không có đáp án đúng cho mọi sản phẩm. Các ví dụ chỉ chỉ ra nhóm phương án cần kiểm chứng và lý do đánh đổi.

## 8. Những hiểu lầm thường gặp

| Nhận định | Cách hiểu chính xác hơn |
| --- | --- |
| "Ứng dụng trên App Store/Google Play thì phải native." | Ứng dụng đa nền tảng và hybrid cũng có thể được đóng gói, ký và phân phối qua cửa hàng. |
| "React Native, Flutter và Kotlin Multiplatform giống nhau." | Chúng có mức độ chia sẻ mã và cơ chế tạo UI khác nhau; cần so sánh theo kiến trúc thực tế. |
| "Đa nền tảng viết một lần là chạy hoàn hảo mọi nơi." | Nền tảng vẫn có khác biệt về quyền, UI, plugin, vòng đời, thiết bị và quy trình phát hành. |
| "Hybrid và PWA là một." | Hybrid thường chạy web UI trong WebView của gói ứng dụng; PWA vận hành theo vòng đời và khả năng của trình duyệt/web. |
| "PWA luôn cần mạng." | PWA có thể cache giao diện và lưu dữ liệu offline, nhưng độ bền lưu trữ và giới hạn API phụ thuộc môi trường. |
| "Service Worker chạy liên tục như dịch vụ nền native." | Trình duyệt quản lý và có thể dừng Service Worker; không bảo đảm thực thi liên tục hoặc đúng thời điểm. |
| "Native luôn nhanh hơn mọi lựa chọn khác." | Native thường cho khả năng kiểm soát nền tảng sâu, nhưng hiệu năng phải đo trên tác vụ và thiết bị cụ thể. |

## 9. Bài tập vận dụng

Một công ty vận hành đội kỹ thuật trên Android và iOS. Yêu cầu dự kiến: nhân viên đăng nhập, xem danh sách thiết bị, ghi biên bản với tối đa 10 ảnh, hoạt động ngoại tuyến trong 48 giờ, gửi dữ liệu lên khi có kết nối và theo dõi trạng thái đồng bộ. Trong giai đoạn đầu, **không có yêu cầu thu thập vị trí liên tục khi ứng dụng đóng**.

Hãy xây dựng một đề xuất kỹ thuật ngắn (khoảng một trang) trả lời các câu hỏi sau:

1. Chọn hai hướng triển khai đáng thử nhất và giải thích dựa trên đặc điểm nghiệp vụ, đội ngũ và khả năng phân phối. Bạn cần hỏi thêm những thông tin nào trước khi quyết định?
2. Thiết kế luồng lưu biên bản ngoại tuyến, tải ảnh và đồng bộ lại sao cho không tạo bản ghi trùng khi mạng chập chờn.
3. Chỉ ra các API/quyền cần xác minh riêng trên Android và iOS; phân biệt các thao tác cần hoạt động khi app mở với các tác vụ có thể chạy nền.
4. Đề xuất ba phép đo hoặc kiểm thử trên thiết bị thật nhằm phát hiện rủi ro lớn nhất trước khi chốt công nghệ.

**Gợi ý tự đối chiếu:** Một đề xuất chặt chẽ phải nêu được nơi lưu dữ liệu/ảnh, trạng thái hàng đợi, định danh chống gửi trùng, phương án xử lý mất mạng và cách xác nhận plugin/API nền tảng. Việc chọn một framework phổ biến nhưng không kiểm tra đường đi của ảnh khi mất mạng chưa đủ để chứng minh giải pháp phù hợp.

## 10. Ghi nhớ và tài liệu tham khảo

Ba nguyên tắc quan trọng khi chọn công nghệ di động là: **(1)** tách cách xây UI khỏi cách phát hành, **(2)** đánh giá khả năng dùng API và giới hạn vòng đời trên từng hệ điều hành, **(3)** kiểm chứng luồng khó nhất bằng bản thử nghiệm có lưu trữ, lỗi mạng và thiết bị thật. Tên framework chỉ là điểm bắt đầu cho quyết định kiến trúc; yêu cầu sản phẩm và chi phí duy trì mới quyết định lựa chọn lâu dài.

Có thể tra cứu tài liệu chính thức để cập nhật những thay đổi theo phiên bản:

- [Android Developers](https://developer.android.com/) và [Apple Developer Documentation](https://developer.apple.com/documentation/) — SDK, quyền, vòng đời và phát hành native.
- [Flutter Documentation](https://docs.flutter.dev/), [React Native](https://reactnative.dev/) và [Kotlin Multiplatform](https://kotlinlang.org/docs/multiplatform.html) — kiến trúc, tích hợp native và công cụ đa nền tảng.
- [Capacitor Documentation](https://capacitorjs.com/docs) — WebView, plugin và gói ứng dụng hybrid.
- [MDN: Progressive Web Apps](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps) — manifest, Service Worker, khả năng cài đặt và offline trên web.
