# Phản ứng với memory pressure và giải phóng cache phù hợp

Trên iPhone và iPad, bộ nhớ là tài nguyên có giới hạn và được chia sẻ giữa nhiều tiến trình. Một ứng dụng có thể đang cuộn danh sách ảnh, xử lý tệp, giữ các màn hình điều hướng hoặc chạy một tác vụ bất đồng bộ thì hệ thống cần thu hồi bộ nhớ. Nếu ứng dụng giữ quá nhiều dữ liệu tạm hoặc có tham chiếu không được giải phóng, người dùng có thể thấy giao diện giật, màn hình tải lại, ứng dụng bị kết thúc hoặc mất phần dữ liệu chưa kịp lưu.

**Memory pressure** là tình trạng hệ thống phải chịu áp lực về bộ nhớ khả dụng. Phản ứng đúng không đơn giản là “xóa mọi cache”: ứng dụng cần **phân loại dữ liệu có thể tạo lại**, **giải phóng đúng tài nguyên**, **giảm công việc không cần thiết** và **giữ an toàn dữ liệu nghiệp vụ**. iOS có thể gửi cảnh báo bộ nhớ khi ứng dụng còn hoạt động, nhưng **không bảo đảm luôn gửi một callback cuối cùng trước khi kết thúc tiến trình**.

Bài thuộc chương **Vòng đời iOS** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**, hướng đến thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, quản lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời cân nhắc giải pháp đa nền tảng. Nội dung dưới đây dùng UIKit, SwiftUI, Swift và các công cụ iOS để giải thích cách quản lý bộ nhớ; các chính sách Android tương ứng cần được kiểm thử riêng, không sao chép nguyên cơ chế callback giữa hai nền tảng.

## 1. Mục tiêu học tập và tình huống xuyên suốt

Sau bài học, người học có thể:

1. Phân biệt **memory pressure**, **memory warning**, **memory footprint**, **memory leak** và việc iOS kết thúc ứng dụng do sử dụng tài nguyên quá mức.
2. Quyết định dữ liệu nào có thể loại khỏi RAM, dữ liệu nào phải tiếp tục tồn tại sau khi đóng ứng dụng hoặc bị hệ thống thu hồi tiến trình.
3. Dùng `NSCache` và cơ chế tạo thumbnail đúng kích thước thay vì lưu hàng loạt ảnh giải mã có độ phân giải gốc.
4. Đăng ký và tháo quan sát cảnh báo bộ nhớ có kiểm soát, không phụ thuộc vào việc luôn nhận được cảnh báo.
5. Kết hợp owner của SwiftUI/UIKit, Swift concurrency và ARC để hủy prefetch, giải phóng đối tượng khi màn hình không còn cần.
6. Đo, tái hiện và kiểm thử hành vi trên iOS Simulator và iPhone thật bằng công cụ phù hợp; bảo toàn dữ liệu ngoại tuyến.

### Bài toán: Nhật ký công việc có ảnh hiện trường

Ứng dụng **Nhật ký công việc** lưu danh sách công việc trên thiết bị. Mỗi công việc có thể đính kèm ảnh chụp hiện trường. Màn hình danh sách hiển thị ảnh **thumbnail**, còn màn hình chi tiết mới cần ảnh lớn hơn. Người dùng có thể đang ngoại tuyến, chuyển ứng dụng xuống nền, đổi màn hình hoặc quay lại sau khi iOS kết thúc tiến trình.

Giả sử ảnh gốc có kích thước **4.000 × 3.000 pixel**. Khi được giải mã thành một vùng đệm 4 byte/pixel, kích thước lý thuyết là:

\[
4\,000 \times 3\,000 \times 4 = 48\,000\,000\ \text{byte} \approx 45{,}8\ \text{MiB}
\]

Mười ảnh cùng kích thước có thể tương đương **khoảng 458 MiB dữ liệu pixel chưa nén**, chưa tính cấu trúc UI, bộ đệm xử lý, ảnh sao chép và các đối tượng khác. Đây là **ước lượng minh họa**, không phải số đo cố định trên mọi thiết bị hay định dạng pixel. Tệp JPEG/HEIC có thể chỉ vài MB trên đĩa nhưng ảnh sau giải mã trong RAM lớn hơn nhiều. Vì thế, chỉ tải ảnh “đã được nén” chưa đủ để kiểm soát bộ nhớ.

**Yêu cầu sản phẩm:** khi thiếu bộ nhớ, ứng dụng có thể bỏ thumbnail đang cache và tạo lại khi cần, nhưng **không được xóa ảnh gốc, bản ghi công việc, nội dung nháp đã xác nhận lưu hoặc hàng đợi đồng bộ ngoại tuyến**.

## 2. Mô hình bộ nhớ: cái gì đang chiếm RAM?

Một ứng dụng iOS có thể tiêu thụ bộ nhớ ở nhiều vị trí:

| Nguồn tiêu thụ | Ví dụ trong ứng dụng | Có thể giải phóng như thế nào? |
|---|---|---|
| **Heap Swift/Objective-C** | Model, mảng dữ liệu, đối tượng ViewModel, closure | Kết thúc owner, bỏ tham chiếu không cần và tránh retain cycle |
| **Ảnh đã giải mã** | `UIImage`, `CGImage`, bitmap dùng khi cuộn danh sách | Downsample, giới hạn cache, bỏ ảnh chưa hiển thị |
| **Bộ đệm xử lý** | Ảnh tạm khi resize, JSON lớn, dữ liệu đọc file | Xử lý theo lô, giới hạn đồng thời, giải phóng sau thao tác |
| **Đồ họa và render resources** | Texture/layer, bộ đệm liên quan Core Animation | Tránh giữ nhiều màn hình/tài nguyên đồ họa không còn dùng |
| **Cache của ứng dụng/thư viện** | `NSCache`, image pipeline, memory cache của networking | Chính sách eviction và API purge của từng thư viện |
| **Tác vụ đang chạy** | Prefetch ảnh, xử lý đồng bộ nhiều file, callback chờ kết quả | Hủy hoặc giảm mức ưu tiên nếu không còn consumer |
| **Tài nguyên hệ thống** | Camera, decoder, media session, observer | Đóng đúng owner, theo lifecycle và quyền truy cập |

Không phải mọi khoản tăng RAM đều là **memory leak**. Cache có thể cố tình giữ đối tượng để cải thiện tốc độ; thư viện hệ thống cũng quản lý bộ đệm của nó. Ngược lại, một bộ nhớ được cấp phát mà **không còn cần thiết nhưng vẫn được giữ bởi tham chiếu mạnh** có thể là leak hoặc retention không mong muốn.

### 2.1. Các khái niệm không được đánh đồng

| Khái niệm | Ý nghĩa thực hành | Dấu hiệu cần tìm |
|---|---|---|
| **Memory footprint** | Phần tài nguyên bộ nhớ mà công cụ/hệ thống ghi nhận cho tiến trình theo định nghĩa đo tương ứng | Đường biểu diễn tăng khi thao tác, không tự giảm hợp lý |
| **Memory pressure** | Hệ thống đang cần thu hồi bộ nhớ; không phải “sử dụng vượt một số MB cố định” | Cảnh báo hệ thống, suy giảm hiệu năng, ứng dụng bị kết thúc |
| **Memory warning** | Tín hiệu để ứng dụng có cơ hội bỏ tài nguyên không thiết yếu | `UIApplication.didReceiveMemoryWarningNotification`, các hook UIKit liên quan |
| **Memory leak** | Tài nguyên hoặc đối tượng bị giữ ngoài ý muốn, không thể giải phóng theo owner | Tham chiếu vòng, observer/task còn sống sau khi rời màn hình |
| **Jetsam / memory-related termination** | Hệ thống kết thúc tiến trình để bảo vệ tài nguyên | App biến mất rồi mở lại như khởi động mới; cần tra logs/diagnostics phù hợp |
| **Disk cache** | Tệp cache trên ổ lưu trữ, không đồng nghĩa RAM | Chiếm dung lượng đĩa; xóa nó có thể tốn mạng hoặc làm mất khả năng offline nếu phân loại sai |

Không dùng một phép đo “RAM còn trống” làm ngưỡng cố định cho mọi iPhone. Dung lượng có thể cấp cho app, cách hệ thống thu hồi và giới hạn thực tế thay đổi theo model, iOS, trạng thái máy và công việc đang chạy.

### 2.2. Sự kiện vòng đời không đồng nghĩa memory pressure

`scenePhase` của SwiftUI (`active`, `inactive`, `background`) thể hiện trạng thái scene, **không phải mức áp lực bộ nhớ**. Scene chuyển nền có thể là thời điểm hợp lý để ngừng prefetch hoặc đóng một tài nguyên chỉ phục vụ UI, nhưng không chứng minh máy đang thiếu RAM. Ngược lại, cảnh báo bộ nhớ có thể xuất hiện trong khi app vẫn ở foreground.

```text
Người dùng rời màn hình ảnh       -> hủy tải trước không còn cần
Scene chuyển background         -> giảm công việc phục vụ UI
Nhận memory warning             -> bỏ cache tái tạo được, giảm bộ đệm
Hệ thống kết thúc process       -> không bảo đảm callback dọn cuối
Mở ứng dụng lần sau             -> khôi phục từ dữ liệu đã lưu bền vững
```

Thiết kế tốt phải an toàn **ngay cả khi dòng “Nhận memory warning” không hề xảy ra**.

## 3. Chính sách phân loại dữ liệu trước khi xóa cache

Trước khi viết `removeAllObjects()`, nhóm cần xác định ý nghĩa của “cache”. Một nhầm lẫn nguy hiểm là đặt cả ảnh gốc, bản nháp chưa đồng bộ và thumbnail vào cùng một thư mục rồi xóa sạch khi bộ nhớ cao.

| Loại dữ liệu | Ví dụ | Xử lý khi memory pressure |
|---|---|---|
| **Dữ liệu nghiệp vụ bền vững** | Công việc, nội dung ghi chú, trạng thái hoàn thành đã lưu | **Không xóa**; lưu/khôi phục qua repository, database |
| **Bản nháp chưa commit** | Form đang sửa, ảnh người dùng vừa chọn | Bảo toàn theo hợp đồng; lưu sớm hoặc báo rõ nếu chưa lưu |
| **Tệp nguồn cần dùng offline** | Ảnh gốc được lưu để đồng bộ sau | **Không coi là memory cache**; giữ trong vùng lưu trữ có chính sách phù hợp |
| **Hàng đợi đồng bộ** | ID tác vụ chờ gửi, metadata retry | Giữ bền vững; không hủy dữ liệu chỉ vì giảm RAM |
| **Thumbnail đã giải mã** | Ảnh nhỏ của dòng danh sách | Bỏ khỏi `NSCache`; tạo lại từ nguồn khi cần |
| **Kết quả tạm có thể tính lại** | Dữ liệu layout, chuỗi đã xử lý, kết quả truy vấn không quan trọng | Loại khỏi RAM nếu chi phí tái tạo chấp nhận được |
| **Prefetch chưa cần thiết** | Đang tải trước 40 ảnh ngoài vùng nhìn thấy | Hủy/giảm đồng thời, không tự động khởi chạy lại ngay |
| **Cache HTTP trong RAM** | Một phần response được thư viện mạng giữ | Dùng API đúng bộ nhớ cache; tránh xóa disk cache bừa bãi |
| **Tệp tạm không còn owner** | Tệp chuyển đổi ảnh đã hoàn tất sử dụng | Xóa theo vòng đời tác vụ và chính sách cleanup tệp, không chỉ theo warning |

**Quy tắc:** chỉ có thể xóa dữ liệu khi trả lời được “nếu xóa bây giờ, ứng dụng tái tạo nó từ đâu, với chi phí và điều kiện nào?”. Nếu câu trả lời là “phải tải lại từ mạng” trong một app có cam kết offline, cần xem lại liệu dữ liệu đó có thực sự chỉ là cache hay không.

### 3.1. Ba lớp dữ liệu nên tách

```mermaid
flowchart TD
    UI["Màn hình danh sách/chi tiết"] --> MEM["Memory cache: thumbnail đã giải mã"]
    MEM --> SOURCE["Nguồn tái tạo ảnh: tệp trong app hoặc dữ liệu đã xác thực"]
    DB["Database: công việc & trạng thái sync"] --> UI
    SOURCE --> UI
    WARN["Memory pressure / không còn owner"] --> EVICT["Evict memory cache + dừng prefetch"]
    EVICT --> MEM
    SYNC["Hàng đợi đồng bộ bền vững"] --> DB
```

Sơ đồ biểu diễn vai trò logic. Mũi tên `Evict → Memory cache` nghĩa là yêu cầu giải phóng bộ nhớ cache, **không phải xóa nguồn ảnh hoặc database**. Trong ứng dụng thật, các thành phần có thể thuộc cùng một module build nhưng phải phân biệt rõ quyền sở hữu và vòng đời.

### 3.2. Lưu trữ trên đĩa cũng cần chính sách riêng

iOS cung cấp các vùng lưu trữ với đặc điểm khác nhau, ví dụ Documents, Application Support, Caches và temporary. Thư mục Caches/temporary có thể được hệ thống hoặc ứng dụng dọn theo chính sách; không được coi là nơi bảo đảm giữ **ảnh duy nhất chưa đồng bộ**. Với tệp có thể tải lại, cache trên đĩa có thể hợp lý; với dữ liệu người dùng cần giữ offline, chọn vùng lưu bền vững và thiết kế backup/protection phù hợp.

Không dùng hành động xóa **toàn bộ** `Library/Caches` như phản xạ với memory warning: phần lớn tệp đó chiếm **đĩa**, còn vấn đề lúc này là **RAM**; xóa tệp có thể khiến app phải tải mạng hoặc xử lý lại nặng hơn.

## 4. `NSCache`: cache các đối tượng có thể bỏ

`NSCache` là bộ chứa đối tượng tham chiếu hỗ trợ loại bỏ mục khi cần theo chính sách của hệ thống. Nó thích hợp cho thumbnail giải mã, kết quả trung gian có thể tính lại, nhưng **không phải kho dữ liệu bền vững**.

```swift
import UIKit

final class ThumbnailCache {
    private let images = NSCache<NSString, UIImage>()

    init() {
        // Đây là gợi ý để hệ thống có cơ sở điều chỉnh, không phải trần tuyệt đối.
        images.countLimit = 80
        images.totalCostLimit = 32 * 1024 * 1024
    }

    func image(for key: String) -> UIImage? {
        images.object(forKey: key as NSString)
    }

    func insert(_ image: UIImage, for key: String) {
        // Với ảnh từ CGImage, dùng kích thước buffer để ước lượng cost.
        let cost = image.cgImage.map { $0.bytesPerRow * $0.height } ?? 0
        images.setObject(image, forKey: key as NSString, cost: cost)
    }

    func purgeRecreatableImages() {
        images.removeAllObjects()
    }
}
```

**Những điều quan trọng:**

- `countLimit` và `totalCostLimit` là **mức định hướng**, không phải quota cứng, cũng không bảo đảm hệ thống chỉ giữ đúng từng ấy byte.
- `NSCache` có thể loại một mục bất kỳ khi cần; **không giả định đọc lại chắc chắn trả ảnh vừa thêm**.
- Tham số `cost` chỉ là ước lượng do ứng dụng cung cấp. Với ảnh từ nhiều nguồn, cách tính và vùng đệm thực có thể khác nhau.
- Khóa cache nên bao gồm **định danh ảnh, phiên bản/độ mới và kích thước thumbnail**. Dùng chỉ `taskId` có thể khiến ảnh cũ bị dùng cho một ảnh đã thay thế.
- Các màn hình vẫn đang giữ `UIImage` trong state hoặc image view thì `removeAllObjects()` **không bảo đảm thu hồi ngay bộ nhớ ảnh đó**; còn các strong reference khác.
- Khi ảnh cần xuất hiện lại, UI phải chấp nhận cache miss và tải/tạo lại từ **nguồn an toàn**.

Một image cache nên có owner rõ, ví dụ đối tượng cấu hình hạ tầng dùng chung được tạo ở **composition root** của app. Không tạo một `NSCache` lớn mới cho mỗi dòng danh sách; cũng không biến cache thành singleton không có cách kiểm thử hoặc reset.

## 5. Tạo thumbnail đúng kích thước trước khi đưa vào RAM

Giải pháp hiệu quả nhất thường là **tránh giải mã ảnh quá lớn ngay từ đầu**, thay vì đợi memory warning rồi xóa. Danh sách chỉ hiển thị ảnh 100–200 điểm không cần ảnh gốc 4.000 × 3.000 pixel được giải mã cho từng hàng.

### 5.1. Downsampling bằng ImageIO

Ví dụ Swift dưới đây tạo thumbnail từ **một URL tệp ảnh hợp lệ trên thiết bị**. `maxPixelSize` là số **pixel** cạnh dài tối đa của thumbnail, không phải số point trong layout.

```swift
import Foundation
import ImageIO
import UIKit

func makeThumbnail(at url: URL, maxPixelSize: Int) -> UIImage? {
    guard maxPixelSize > 0 else { return nil }

    let sourceOptions: [CFString: Any] = [
        kCGImageSourceShouldCache: false
    ]
    guard let source = CGImageSourceCreateWithURL(
        url as CFURL,
        sourceOptions as CFDictionary
    ) else {
        return nil
    }

    let thumbnailOptions: [CFString: Any] = [
        kCGImageSourceCreateThumbnailFromImageAlways: true,
        kCGImageSourceCreateThumbnailWithTransform: true,
        kCGImageSourceShouldCacheImmediately: true,
        kCGImageSourceThumbnailMaxPixelSize: maxPixelSize
    ]

    guard let thumbnail = CGImageSourceCreateThumbnailAtIndex(
        source,
        0,
        thumbnailOptions as CFDictionary
    ) else {
        return nil
    }

    return UIImage(cgImage: thumbnail)
}
```

Điểm mấu chốt là `CGImageSourceCreateThumbnailAtIndex` cho phép tạo ảnh thu nhỏ **trong quá trình giải mã**, thay vì luôn khởi tạo một ảnh gốc khổng lồ rồi mới resize bằng `UIGraphicsImageRenderer`. Cũng cần xác nhận thư viện/định dạng ảnh thật của app có hỗ trợ đường xử lý này.

**Cách chọn `maxPixelSize`:** nếu UI hiển thị cạnh dài 120 point và màn hình có scale 3x, mục tiêu khoảng **360 pixel** có thể phù hợp; có thể cộng biên cho nhu cầu zoom nhẹ. Đừng tự đặt 4.000 pixel cho tất cả thumbnail. Tỷ lệ này chỉ là ví dụ; cần cân bằng độ nét, bộ nhớ và chi phí decode theo thiết bị.

Hàm trên là **đồng bộ** và có thao tác đọc/giải mã ảnh. Trong sản phẩm thật, gọi nó **ngoài main actor/main thread**, giới hạn số công việc song song, xử lý ảnh lỗi/không tồn tại và ngừng công việc khi ảnh không còn cần. Đừng gọi nó trực tiếp trong `body` của SwiftUI hoặc mỗi lần cell render/recompute.

### 5.2. Quản lý nhiều ảnh cùng lúc

Ngay cả thumbnail kích thước hợp lý cũng có thể chiếm nhiều RAM nếu danh sách rất dài và cache không kiểm soát:

1. Chỉ giữ ảnh cho hàng đang hiển thị và một vùng prefetch ngắn theo nhu cầu thực.
2. Giới hạn số tác vụ decode đồng thời thay vì mở 50 tác vụ cho 50 ảnh.
3. Hủy prefetch của hàng đã biến mất khỏi vùng nhìn thấy; kiểm tra cancellation trước khi đưa kết quả lên UI.
4. Dùng cache key gắn với phiên bản ảnh để tránh kết quả của lần load cũ ghi đè hình mới.
5. Bỏ tham chiếu đến ảnh lớn khi rời màn hình chi tiết; giữ metadata/URL nguồn có thể tái tạo.
6. Đo trên iPhone thật, đặc biệt thiết bị có RAM hạn chế; không dựa chỉ vào Simulator.

Với video, PDF, bản đồ hoặc nội dung đồ họa phức tạp, áp dụng cùng tư duy **tài nguyên đúng kích thước, số lượng có giới hạn, owner rõ và unload khi không cần**, nhưng cơ chế giải phóng cụ thể tùy API.

## 6. Quan sát cảnh báo bộ nhớ bằng UIKit

UIKit có thông báo `UIApplication.didReceiveMemoryWarningNotification` để ứng dụng có cơ hội giải phóng các đối tượng có thể tạo lại. Đối với app SwiftUI chạy trên iOS, có thể quan sát thông báo UIKit này trong một đối tượng quản lý tại cấp ứng dụng.

### 6.1. Một observer có vòng đời rõ ràng

```swift
import UIKit

final class MemoryPressureController {
    private let cache: ThumbnailCache
    private var observerToken: NSObjectProtocol?

    init(cache: ThumbnailCache) {
        self.cache = cache
        observerToken = NotificationCenter.default.addObserver(
            forName: UIApplication.didReceiveMemoryWarningNotification,
            object: nil,
            queue: .main
        ) { [weak cache] _ in
            cache?.purgeRecreatableImages()
        }
    }

    deinit {
        if let observerToken {
            NotificationCenter.default.removeObserver(observerToken)
        }
    }
}
```

Tạo **một instance được giữ mạnh** ở app-level composition root hoặc một owner được chọn; không khởi tạo `MemoryPressureController` như biến tạm trong hàm rồi để nó bị giải phóng ngay. Closure chỉ giữ `cache` yếu nhằm tránh giữ tài nguyên sống ngoài owner. Nếu controller có thêm các callback hoặc task, phải rà soát retain cycle tương ứng.

**Giới hạn của ví dụ:**

- Chỉ xóa `ThumbnailCache`, không xóa dữ liệu người dùng, ảnh gốc hay hàng đợi đồng bộ.
- `NSCache` có thể tự evict trước khi warning xuất hiện, nên app phải xử lý cache miss mọi lúc.
- Hệ thống **không bảo đảm phát memory warning trước mỗi lần jetsam**. Không dùng callback để lưu thay cho transaction khi người dùng bấm Lưu.
- Cần đo lại footprint; cache purge có thể không làm RAM giảm ngay nếu ảnh đang được giữ trong view/state hoặc pipeline khác.
- Observer này không tự hủy những job prefetch đang tiếp tục sinh thêm bitmap. Hệ thống ảnh phải có API dừng/giảm prefetch độc lập.

Trong ứng dụng dùng UIKit `UIViewController`, có thể xử lý những hook cảnh báo bộ nhớ do framework cung cấp khi phù hợp. **Không đặt cùng một cleanup nặng vào mỗi view controller** nếu cache dùng chung: làm vậy dễ gọi purge nhiều lần, gây tải lại và nhấp nháy UI. Ưu tiên một owner quản lý tài nguyên chung.

### 6.2. Chính sách phản ứng theo mức độ, không phải “xóa tất cả”

| Mức phản ứng | Việc nên làm | Điều không nên làm |
|---|---|---|
| **Bình thường** | Dùng thumbnail nhỏ, giới hạn prefetch/cache ngay từ đầu | Giữ ảnh full-size “cho chắc” |
| **Scene chuyển nền** | Ngừng animation và prefetch chỉ phục vụ màn hình, giải phóng tài nguyên UI phù hợp | Xóa dữ liệu offline hoặc hủy lưu quan trọng |
| **Có memory warning** | Evict ảnh/đối tượng có thể tạo lại, giảm hàng đợi decode, bỏ tài nguyên không còn owner | Xóa database, file gốc, token đang cần, hàng đợi sync |
| **App được mở lại sau khi bị kết thúc** | Phục hồi từ lưu trữ bền vững, tái tạo cache theo nhu cầu | Giả định các singleton, actor hoặc ViewModel cũ còn sống |

Không có mức báo trước nào bảo đảm rằng ứng dụng luôn “kịp dọn”. **Phòng ngừa chủ động** quan trọng hơn chiến lược chỉ dọn sau warning.

## 7. Owner của SwiftUI, UIKit và Swift concurrency

Một image loader hoặc tác vụ prefetch cần được gắn với owner đúng. `View` trong SwiftUI là giá trị mô tả giao diện có thể được tạo lại, nên không nên nhét việc giải mã hoặc đăng ký notification trực tiếp vào `body`.

### 7.1. Hủy prefetch khi người dùng rời màn hình

Ví dụ dưới đây mô tả **công việc có thể bỏ**, không phải lưu dữ liệu quan trọng. Protocol giả định implementation loader có cơ chế hủy phù hợp và không ghi dữ liệu nghiệp vụ.

```swift
import Foundation

protocol ImagePrefetching: Sendable {
    func prefetchThumbnail(for imageID: String) async
}

@MainActor
final class ThumbnailPrefetchCoordinator {
    private var task: Task<Void, Never>?

    func begin(ids: [String], using loader: any ImagePrefetching) {
        task?.cancel()
        task = Task {
            for id in ids {
                guard !Task.isCancelled else { return }
                await loader.prefetchThumbnail(for: id)
            }
        }
    }

    func stop() {
        task?.cancel()
        task = nil
    }
}
```

Gọi `stop()` khi không còn cần vùng prefetch và khi owner của coordinator kết thúc. Cần giữ coordinator trong một owner sống đủ lâu theo thiết kế (ví dụ ViewModel màn hình), **không tạo một coordinator mới ở mỗi lần `body` tính lại**. Trong SwiftUI, có thể điều khiển theo `onAppear`/`onDisappear`, `task(id:)` hoặc lifecycle của ViewModel tùy yêu cầu.

**Lưu ý về cancellation:** `Task.cancel()` chỉ đưa ra yêu cầu hủy. Nếu loader đang thực hiện decode/file I/O đồng bộ không hợp tác, nó có thể không dừng ngay. Nếu loader tạo `Task.detached` hoặc callback nằm ngoài task tree, cần tự truyền tín hiệu hủy và kiểm tra kết quả còn hợp lệ trước khi cập nhật UI. `Task.detached` **không tự kế thừa cancellation từ task gọi nó**.

### 7.2. `scenePhase` dùng cho chính sách UI, không phải bộ đo RAM

```swift
import SwiftUI

struct TaskListScreen: View {
    @Environment(\.scenePhase) private var scenePhase
    let stopPrefetch: () -> Void

    var body: some View {
        Text("Danh sách công việc")
            .onChange(of: scenePhase) { _, phase in
                if phase == .background {
                    stopPrefetch()
                }
            }
    }
}
```

Ví dụ dùng overload `onChange` hai tham số của SDK SwiftUI hiện đại; khi hỗ trợ iOS cũ, cần dùng overload phù hợp deployment target. `scenePhase` có thể phản ánh **scene** thay vì toàn bộ app trong môi trường đa cửa sổ. Nếu cache là tài nguyên dùng chung trên nhiều scene, đừng xóa tất cả dữ liệu chỉ vì **một** scene chuyển nền trong khi scene khác vẫn cần.

Không dựa vào `onDisappear`, `onChange(scenePhase)` hoặc `applicationDidEnterBackground` làm **lần lưu duy nhất** cho công việc người dùng vừa chỉnh. Hệ thống có thể kết thúc tiến trình mà không cho app chạy một đoạn cleanup cuối cùng theo mong muốn.

### 7.3. ARC và retain cycle không thể sửa bằng purge cache

Swift sử dụng ARC để quản lý vòng đời đối tượng tham chiếu. Một vòng tham chiếu mạnh có thể giữ một view model, closure, timer hoặc observer sau khi owner đã rời màn hình:

```swift
// PHẢN VÍ DỤ: một object giữ closure, closure lại giữ mạnh self.
final class BadController {
    var callback: (() -> Void)?

    func start() {
        callback = {
            self.doWork()
        }
    }

    private func doWork() {}
}
```

Ở ví dụ này, `self` giữ `callback` và closure giữ `self`, tạo chu trình giữ mạnh. Một cách xử lý:

```swift
final class BetterController {
    var callback: (() -> Void)?

    func start() {
        callback = { [weak self] in
            self?.doWork()
        }
    }

    func stop() {
        callback = nil
    }

    private func doWork() {}
}
```

`weak` không phải thuốc chữa chung: cần xác định rõ **ai thực sự sở hữu tác vụ**, nơi nào phải `cancel`, `invalidate`, `removeObserver`, `close` hoặc giải phóng. `NSCache.removeAllObjects()` không giải quyết được một `Task` vô hạn hoặc `ViewController` bị singleton giữ qua callback.

### 7.4. Quyền truy cập và phần cứng

Với `AVCaptureSession`, audio/video, location hoặc tài nguyên cảm biến, cần dừng session và giải phóng theo **chính sách vòng đời và quyền**. Một phiên camera có thể tiêu thụ bộ nhớ/điện năng lớn hơn thumbnail, nên không cố giữ nó hoạt động khi người dùng rời màn hình. Tuy vậy, khi nhận memory warning, không được tùy tiện đóng một session đang thực hiện công việc người dùng mong đợi nếu chưa có chiến lược khôi phục và thông báo.

## 8. Dữ liệu ngoại tuyến và tác vụ nền không được mất

Phản ứng với memory pressure có liên quan trực tiếp đến thiết kế **offline-first**. Giả sử người dùng đã nhập báo cáo và chọn ảnh nhưng chưa có mạng:

1. Sau hành động **Lưu**, ghi công việc và tham chiếu ảnh vào repository bền vững, xử lý lỗi ghi.
2. Giữ file gốc trong vùng lưu thích hợp cho đến khi nghiệp vụ xác định có thể xóa; ảnh duy nhất chưa đồng bộ **không phải** dữ liệu cache.
3. Ghi yêu cầu đồng bộ và trạng thái `pending` theo cách có thể khôi phục sau process death.
4. Hiển thị **“Đã lưu trên thiết bị”** sau khi transaction local thành công. Chỉ hiển thị **“Đã đồng bộ”** khi máy chủ xác nhận.
5. Khi cảnh báo bộ nhớ đến, chỉ hủy prefetch và bỏ thumbnail/đối tượng có thể tải lại; không xóa các mục 1–3.

### 8.1. Một quyết định cleanup cần kiểm tra được

| Hạng mục | Tình trạng | Có xóa khỏi RAM? | Có xóa khỏi đĩa? |
|---|---|---|---|
| Thumbnail danh sách đã đọc từ file gốc | Có nguồn tạo lại local | **Có** khi không còn cần | Chỉ theo chính sách disk cache riêng, không cần khi warning |
| Ảnh gốc chưa đồng bộ | Nguồn duy nhất còn trên máy | Có thể giải phóng bản **giải mã** trong RAM | **Không** |
| Công việc đã commit vào database | Dữ liệu nghiệp vụ | Có thể bỏ object tạm, truy vấn lại khi cần | **Không** |
| Form chưa lưu | Chưa có bản bền vững | **Không được làm mất nội dung**; cần cơ chế lưu nháp an toàn | Không xóa dữ liệu nháp cần khôi phục |
| Queue sync pending | Cần chạy lại khi đủ điều kiện | Có thể bỏ bản sao trong RAM | **Không** |
| Response HTTP đã được cache | Tùy cache và quyền offline | Có thể bỏ memory cache | Không mặc định xóa disk cache |
| Video preview không còn hiển thị | Có thể mở lại từ nguồn phù hợp | Đóng decoder/session và bỏ buffer | Không xóa nguồn nếu nghiệp vụ còn cần |

Với dữ liệu nhạy cảm, cần cân nhắc chính sách mã hóa, data protection, backup và quyền truy cập; **không vì sợ thiếu RAM mà vô hiệu hóa bảo vệ dữ liệu**.

### 8.2. BackgroundTasks không bảo đảm giải cứu việc lưu

Tác vụ nền iOS chịu chính sách lịch chạy, giới hạn thời gian, mức pin và điều kiện hệ thống. `BGTaskScheduler` hoặc cơ chế nền phù hợp có thể giúp thực hiện công việc trì hoãn khi hệ thống cho phép, nhưng **không được dùng như cam kết cứu một bản nháp còn ở RAM ngay trước khi app bị jetsam**. Trạng thái nghiệp vụ phải được ghi bền vững **trước đó**.

Đồng thời, khi ứng dụng nhận memory warning, việc hủy một tác vụ đồng bộ đang tiến hành có thể gây kết quả nửa chừng nếu hệ thống không có hợp đồng idempotency/retry. **Chỉ dừng tác vụ thuộc diện có thể bỏ**, ví dụ prefetch thumbnails; công việc bắt buộc hoàn thành phải có cơ chế giao dịch/khôi phục và chính sách hủy riêng.

### 8.3. Những lỗi cleanup cần tránh

- Gọi `UserDefaults.standard.removePersistentDomain` hoặc xóa database để “giảm RAM”.
- Xóa toàn bộ tệp trong Caches mà không biết chúng có phải nguồn offline duy nhất.
- Gọi `URLCache.shared.removeAllCachedResponses()` với suy nghĩ chỉ xóa bộ nhớ RAM, trong khi hành động này có thể xóa response cache rộng hơn, kể cả dữ liệu cache trên đĩa.
- Tạo lại tất cả thumbnail ngay lập tức sau khi vừa purge, khiến RAM tăng trở lại và gây giật UI.
- Hủy công việc upload đã gửi lên server rồi giả định server chắc chắn chưa xử lý.
- Gọi các thao tác xóa/truy vấn file nặng đồng bộ trên main actor trong callback cảnh báo bộ nhớ.

## 9. Quy trình đo và phân biệt cache lớn với rò rỉ

Trước khi tối ưu, đo **trên một kịch bản có thể tái hiện**. Memory footprint cao nhưng ổn định khác với footprint tăng không giới hạn mỗi lần mở/đóng màn hình.

### 9.1. Công cụ

| Công cụ | Mục tiêu | Lưu ý |
|---|---|---|
| **Xcode Memory Debugger / Memory Graph** | Tìm chuỗi tham chiếu giữ controller, model, cache hoặc closure | Dùng để xác định vì sao object chưa được giải phóng |
| **Instruments – Allocations** | Theo dõi phân bổ và đối tượng đang còn | Đo lặp lại, so sánh trước/sau thay đổi |
| **Instruments – Leaks** | Phát hiện một số dạng rò bộ nhớ | Không phải mọi retention sai đều hiện ra như leak tự động |
| **Instruments – VM Tracker** | Xem các nhóm vùng nhớ trong phạm vi công cụ hỗ trợ | Hữu ích khi ảnh/buffer lớn không thể hiện rõ từ object Swift |
| **Xcode Debug navigator** | Quan sát đồ thị memory khi chạy | Là dấu hiệu, không tự giải thích được owner |
| **Logs/diagnostics trên thiết bị thật** | Tìm thông tin app bị kết thúc, áp lực hệ thống, cảnh báo | Không phải lần kết thúc nào cũng có crash stack thông thường |
| **Báo cáo vận hành (nếu tích hợp)** | So sánh tỷ lệ lỗi/kết thúc và môi trường phát hành | Cần tuân thủ chính sách quyền riêng tư, tránh log dữ liệu người dùng |

Trên Simulator, bộ nhớ và CPU phụ thuộc máy Mac, hệ điều hành và runtime mô phỏng. **Không dùng con số RAM trên Simulator như ngưỡng jetsam của iPhone thật**. Kết luận về áp lực bộ nhớ thực phải dựa vào thiết bị mục tiêu và phiên bản iOS thực tế.

### 9.2. Phương pháp đo vòng lặp

1. Chạy một bản build xác định, ghi model/iOS, kích thước dữ liệu mẫu, số ảnh và trạng thái cache ban đầu.
2. Mở danh sách 100 công việc có ảnh; cuộn xuống và lên vài lần. Ghi footprint sau mỗi lượt.
3. Mở ảnh chi tiết lớn, quay về danh sách, lặp lại 10 lần.
4. Đợi một khoảng hợp lý cho các tác vụ giải phóng và ARC hoàn thành; đừng suy leak chỉ từ một snapshot cao.
5. Dùng Memory Graph xác định có `ViewController`, ViewModel, `UIImage` hoặc callback cũ đang bị giữ không.
6. Thử purge cache có kiểm soát, quan sát việc tạo lại thumbnail và mức sử dụng RAM; không tự giả định `removeAllObjects` làm mọi ảnh biến mất.
7. Lặp lại trên iPhone thật, nhất là thiết bị có bộ nhớ ít hơn, với cùng khối lượng dữ liệu mẫu và cùng hành vi.

### 9.3. Một số dấu hiệu diễn giải

| Quan sát | Khả năng | Hành động tiếp theo |
|---|---|---|
| Tăng khi mở ảnh, giảm khi quay lại hoặc purged | Cache/buffer có thể được giải phóng | Đánh giá chính sách giới hạn và chi phí reload |
| Tăng dần sau mỗi lần mở/đóng màn hình | Giữ đối tượng cũ, listener/task không dừng, retention cycle | Kiểm tra memory graph, owner và closures |
| Tăng đột biến khi mở ảnh 4K, app bị kết thúc | Decode ảnh quá lớn hoặc chạy đồng thời quá nhiều | Downsample, giảm concurrency/prefetch, kiểm thử lại |
| Không thấy cảnh báo nhưng app vẫn bị kết thúc | Jetsam hoặc lý do hệ thống khác có thể xảy ra không báo trước | Kiểm tra device diagnostics; đừng dựa on-warning cleanup |
| Xóa cache nhưng RAM giảm ít | Ảnh còn được view/model giữ, đối tượng khác chiếm RAM | Tìm strong references, đồ họa, buffer và task còn sống |
| Tối ưu RAM nhưng UX liên tục tải lại ảnh | Purge quá mạnh hoặc cache quá nhỏ | Chọn lại giới hạn, prefetch ngắn và tải tăng dần |

**Cần phân biệt crash và jetsam:** một kết thúc do hệ thống thu hồi bộ nhớ không nhất thiết có cùng dấu vết với exception của Swift. Không tự tuyên bố “memory leak” chỉ vì app biến mất; cần đối chiếu diagnostics và kịch bản có thể lặp.

## 10. Kiểm thử cảnh báo bộ nhớ và khôi phục

### 10.1. Hai cấp độ test

**Unit test cho chính sách:** gọi trực tiếp API `purgeRecreatableImages()` hoặc truyền một memory-pressure event giả qua interface trong test. Kiểm tra các entry memory cache bị bỏ và repository/dữ liệu bền vững **không bị đụng đến**. Không nên giả định `NSCache` giữ nguyên một object cho đến khi test gọi purge, vì bản thân nó được quyền tự evict.

**Integration/device test:** dùng công cụ Xcode/Simulator để tạo điều kiện bộ nhớ hoặc kích hoạt sự kiện cảnh báo nếu phiên bản công cụ có hỗ trợ, sau đó quan sát thực tế. Một lần mô phỏng callback **không chứng minh** iOS sẽ gửi callback trước khi bị jetsam trên iPhone thật. Khi kiểm thử thực tế, có thể phải dùng workload ảnh có giới hạn và Instruments; không cố gây cạn kiệt bộ nhớ đến mức làm máy mất ổn định.

### 10.2. Thiết kế test riêng cho tính bền vững

Để chứng minh dữ liệu offline không bị mất:

1. Tạo công việc `CV-101`, ghi nháp “Kiểm tra thiết bị” và đính kèm một ảnh giả hợp lệ.
2. Xác nhận repository đã **commit dữ liệu local** và lưu tệp gốc đúng nơi.
3. Tạo nhiều thumbnail để cache có dữ liệu; gọi cơ chế purge bằng test hook.
4. Quan sát các thumbnail có thể được tạo lại từ tệp ảnh gốc khi mở danh sách.
5. Đóng app, khởi chạy lại trong trạng thái offline; công việc, ghi chú, ảnh và queue chờ sync vẫn còn.
6. Nếu app có đồng bộ, bật mạng lại và kiểm tra trạng thái `pending` → `synced` theo backend, không tạo bản ghi trùng.

**Điểm quan trọng:** test hook trực tiếp `purge` chứng minh **logic chính sách**; nó chưa chứng minh đã xảy ra system memory warning thật. Bài kiểm tra phải ghi rõ nguồn kích hoạt.

## 11. Ma trận kiểm thử memory pressure và cache

Trạng thái kết quả: `PASS` (đã chạy đúng kỳ vọng), `FAIL` (đã chạy và sai), `BLOCKED` (thiếu điều kiện), `N/A` (ngoài phạm vi có giải thích). Không coi ví dụ ở đây là kết quả đã đo.

| Mã | Điều kiện / thao tác | Kỳ vọng | Nơi phù hợp |
|---|---|---|---|
| **MEM-01** | Mở danh sách 100 công việc, mỗi mục có ảnh mẫu | Ảnh hiển thị theo thumbnail, không decode toàn bộ ảnh gốc cùng lúc | Simulator + iPhone |
| **MEM-02** | Cuộn danh sách nhiều vòng | Footprint ổn định theo chính sách, không tăng vô hạn | iPhone + Instruments |
| **MEM-03** | Mở/đóng màn hình ảnh lớn 10 lần | Không giữ thêm 10 controller/bitmap gốc sau khi rời màn hình | Memory Graph + iPhone |
| **MEM-04** | Tạo thumbnail từ ảnh 4.000 × 3.000 | Kích thước thumbnail tương ứng UI và scale, hiển thị đủ nét | Unit/integration |
| **MEM-05** | Gọi purge cache bằng test hook | Đối tượng có thể tạo lại được evict; repository không bị xóa | Unit |
| **MEM-06** | Cache miss sau khi purge | App tải/tạo lại ảnh từ nguồn hợp lệ, không crash | Simulator + iPhone |
| **MEM-07** | Kích hoạt cảnh báo bộ nhớ bằng công cụ thử nếu hỗ trợ | Observer nhận sự kiện; cleanup nhẹ và có giới hạn | Simulator; ghi rõ nguồn |
| **MEM-08** | Không có warning, hệ thống kết thúc app ở nền | Dữ liệu đã commit vẫn khôi phục khi mở lại | iPhone; test theo khả năng |
| **MEM-09** | Người dùng rời danh sách đang prefetch | Công việc prefetch không cần thiết được yêu cầu hủy, không tiếp tục sinh ảnh mới vô hạn | Unit/integration |
| **MEM-10** | Decode nhiều ảnh song song | Có giới hạn concurrency; app không bị tăng RAM đột biến ngoài ngưỡng chọn | iPhone + Instruments |
| **MEM-11** | Thay ảnh gốc của một task | Cache key/version tránh hiển thị thumbnail cũ | Unit/UI |
| **MEM-12** | Tạo công việc và ảnh offline rồi purge | Công việc/ảnh gốc/pending sync vẫn còn | Integration + iPhone |
| **MEM-13** | Đang nhập form chưa lưu, app chuyển nền | Không mất dữ liệu trái hợp đồng; có lưu nháp/khôi phục theo thiết kế | iPhone |
| **MEM-14** | Tải ảnh từ tệp thiếu hoặc bị lỗi | Fallback và trạng thái lỗi rõ, không tạo vòng retry vô hạn | Unit/UI |
| **MEM-15** | Một scene nền, scene khác vẫn hiển thị (nếu hỗ trợ đa cửa sổ) | Chính sách cache chung không làm hỏng scene đang hoạt động | iPad/môi trường hỗ trợ |
| **MEM-16** | Đóng màn hình có observer, timer, closure | Không giữ owner cũ/retain cycle ngoài ý muốn | Memory Graph |
| **MEM-17** | Kiểm tra ảnh thật, camera, pin/nhiệt hoặc áp lực tài nguyên | Không lấy kết quả Simulator thay cho thiết bị thật | iPhone phù hợp |
| **MEM-18** | Sau cập nhật phiên bản app có dữ liệu cũ | Cache có thể tái tạo, dữ liệu bền vững/migration không mất | Device upgrade test |

Mọi ca đo số liệu hiệu năng nên ghi **điều kiện và ngưỡng sản phẩm** trước khi đánh giá PASS. Không tự áp đặt ngưỡng MB hay thời gian chung cho toàn bộ thiết bị iOS. Cần kiểm tra trên thiết bị mục tiêu, bản debug/release phù hợp và dữ liệu mẫu đủ đại diện.

### Mẫu biên bản

```text
Case: MEM-02
App/build: [bundle ID, version, build number thực tế]
Scheme/configuration: [Debug/Release và môi trường]
Device: [iPhone model + iOS version; hoặc Simulator runtime]
Data: [số task, số ảnh, kích thước ảnh mẫu]
Baseline footprint: [số đo/công cụ]
Steps: cuộn danh sách 10 lần, mở chi tiết 5 lần
Expected: không tăng không giới hạn; không xuất hiện image retention không mong muốn
Actual: [đồ thị, memory graph, logs thực tế]
Cache configuration: [countLimit/totalCostLimit, cách tính cost]
Warning source: hệ thống / mô phỏng / không có
Result: PASS / FAIL / BLOCKED / N/A
Evidence: [đường dẫn ảnh/log/trace đã loại dữ liệu nhạy cảm]
```

Biên bản này là **mẫu để điền**, không khẳng định một lần đo đã xảy ra. Không đưa ảnh cá nhân, báo cáo công việc thật, token, tệp bí mật hoặc UDID thiết bị đầy đủ vào tài liệu chia sẻ.

## 12. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng giải quyết |
|---|---|---|
| RAM tăng mạnh khi cuộn danh sách ảnh | Giải mã ảnh gốc trong mỗi dòng UI | Downsample qua ImageIO, giới hạn prefetch/cache |
| Nhận warning rồi app tiếp tục tăng RAM | Purge cache nhưng tác vụ decode tiếp tục tạo thêm ảnh | Hủy/giảm prefetch, giới hạn concurrency và kiểm tra owner |
| Bấm Back rồi ViewModel/controller không được giải phóng | Closure, Task, observer hoặc singleton giữ mạnh owner | Dùng Memory Graph, sửa ownership và cleanup, không chỉ purge `NSCache` |
| `NSCache` không trả đối tượng đã insert | Cache được phép tự loại mục | Xử lý cache miss, giữ nguồn dữ liệu tái tạo |
| Xóa cache nhưng ảnh vẫn chiếm RAM | `UIImage` còn nằm trong state, view hoặc pipeline khác | Bỏ tham chiếu ở owner khi không còn sử dụng |
| Người dùng mất ảnh chưa đồng bộ | Nhầm file offline là file cache và xóa khỏi đĩa | Tách nguồn gốc/pending sync khỏi cache, kiểm thử offline |
| App bị kết thúc dù không nhận warning | Không có bảo đảm callback được gửi trước jetsam | Thiết kế ghi dữ liệu sớm, giảm đỉnh RAM và test relaunch |
| Ứng dụng tải ảnh nhấp nháy sau warning | Evict quá rộng rồi reload tất cả ngay lập tức | Giữ ảnh đang hiển thị khi cần; tải theo nhu cầu và ưu tiên |
| `Task.cancel()` nhưng loader vẫn giải mã | I/O hoặc detached task không hợp tác hủy | Truyền cancellation, kiểm tra kết quả muộn, giới hạn tác vụ |
| Xóa HTTP cache làm app phải tải lại tốn mạng | Cleanup dùng API xóa cả disk responses | Tách memory/disk cache và giữ chính sách offline |
| Chỉ chạy Simulator nên không phát hiện jetsam trên iPhone cũ | Khác phần cứng, memory budget và runtime | Đo lại thiết bị thật bằng Instruments/diagnostics |
| Dùng `scenePhase` để suy ra RAM thấp | Trạng thái scene không phải signal memory pressure | Tách lifecycle policy và memory warning policy |
| Dữ liệu mất sau process death | Chỉ giữ trạng thái trong view model hoặc lưu vào callback cuối | Persist sớm bằng repository/transaction và thử relaunch |

## 13. Bài thực hành: bảo vệ dữ liệu, giảm RAM và chứng minh kết quả

### Đề bài

Ứng dụng “Nhật ký công việc” hỗ trợ iOS có danh sách **100 công việc**, mỗi công việc có thể có một ảnh **4.000 × 3.000 pixel** để lưu ngoại tuyến và gửi lên server khi có mạng. Màn hình danh sách chỉ cần ảnh rộng khoảng **120 point**; thiết bị ví dụ có display scale **3x**. Nhóm nhận phản ánh app tăng RAM khi cuộn danh sách và có người mất ảnh chưa đồng bộ sau một lần “dọn cache”.

Bạn cần đề xuất chính sách và chứng minh trên môi trường kiểm thử được phép. Các số ảnh và kích thước trên là **dữ liệu của bài tập**, không phải kết quả đo hoặc giới hạn bộ nhớ của iPhone nào.

**Yêu cầu thực hiện:**

1. Tính lượng dữ liệu pixel lý thuyết của **một** ảnh gốc theo 4 byte/pixel và so sánh với thumbnail cạnh dài khoảng **360 pixel** (ước lượng, tỷ lệ khung hình giữ nguyên).
2. Vẽ đường đi từ **ảnh gốc lưu trên đĩa → downsample → thumbnail trong `NSCache` → cell UI**. Xác định khi nào có thể evict và từ đâu tái tạo.
3. Viết `ThumbnailCache` có API `image/insert/purge`, giải thích vì sao `countLimit`/`totalCostLimit` không phải giới hạn cứng.
4. Viết hàm tạo thumbnail bằng ImageIO; bảo đảm việc đọc/giải mã không chạy đồng bộ trong `SwiftUI.body` hoặc main thread.
5. Xây một observer cảnh báo bộ nhớ ở owner phù hợp. Mô tả cách tháo observer và vì sao app vẫn cần hoạt động đúng **khi không nhận warning**.
6. Đề xuất xử lý `Task` prefetch khi người dùng rời màn hình; nêu giới hạn cancellation với API blocking và detached task.
7. Viết test bảo đảm khi gọi purge **ảnh gốc, bản ghi công việc, nháp cần giữ và hàng đợi đồng bộ** không bị xóa.
8. Thực hiện hoặc thiết kế `MEM-01`, `MEM-02`, `MEM-03`, `MEM-05`, `MEM-06`, `MEM-08`, `MEM-12` và `MEM-16`. Phân biệt test logic, Simulator và iPhone thật; không đánh dấu PASS cho thiết bị chưa thử.
9. Lập bảng trước/sau gồm dữ liệu đo footprint, số thumbnail giữ, kết quả memory graph và khả năng khôi phục offline. Nếu chưa có Instruments/iPhone, ghi `BLOCKED` thay vì tự ước lượng Actual.

### Gợi ý tự đối chiếu phép tính

Ảnh gốc 4.000 × 3.000 có khoảng **12 triệu pixel**. Với 4 byte/pixel: **48.000.000 byte ≈ 45,8 MiB**. Nếu tạo thumbnail có cạnh dài 360 pixel và giữ tỷ lệ 4:3, kích thước xấp xỉ **360 × 270 = 97.200 pixel**, tương đương **388.800 byte ≈ 0,37 MiB** theo cùng giả định. Đây chỉ là phần ước lượng vùng đệm pixel, chưa gồm metadata/buffer/texture hay các bản sao trung gian. Một giải pháp tạo thumbnail đúng lúc có thể giảm đáng kể RAM mà không xóa ảnh nguồn.

### Checklist nộp bài

- [ ] Phân biệt memory warning, memory footprint, leak và jetsam; không coi callback dọn bộ nhớ là bảo đảm chạy.
- [ ] Có chính sách rõ cho RAM cache, disk cache, ảnh gốc và dữ liệu cần offline.
- [ ] Không xóa database, ảnh chưa đồng bộ hoặc nháp cần giữ khi thiếu RAM.
- [ ] Có giới hạn kích thước ảnh decode và số lượng prefetch đồng thời.
- [ ] Có owner và cơ chế hủy/cleanup cho Task, observer, callback, UIKit/SwiftUI resources.
- [ ] Có test cache miss, purge và tạo lại thumbnail từ nguồn bền vững.
- [ ] Có test mở lại sau process death, ngoại tuyến và nâng cấp dữ liệu nếu phạm vi sản phẩm yêu cầu.
- [ ] Có đo đạc/biên bản trên iPhone thật khi tuyên bố về hiệu năng thiết bị; không suy từ Simulator.
- [ ] Mỗi PASS kèm expected, actual, thiết bị, iOS, build và nguồn kích hoạt cảnh báo khi có.
- [ ] Bằng chứng không làm lộ ảnh cá nhân, ghi chú riêng tư hoặc thông tin định danh thiết bị.

### Câu hỏi tự kiểm tra

1. Vì sao một JPEG chỉ 3 MB trên đĩa vẫn có thể làm bộ nhớ tăng hàng chục MiB khi mở danh sách ảnh?
2. Vì sao không nên dùng `NSCache` để giữ duy nhất ảnh chụp chưa đồng bộ? `NSCache` có bảo đảm giữ mục đến khi ta gọi remove không?
3. Vì sao xử lý memory warning không được đặt vào logic lưu cuối cùng của dữ liệu người dùng?
4. `scenePhase == .background` có đồng nghĩa app đang memory pressure không? Trong app đa cửa sổ, một scene chuyển nền có ý nghĩa gì với cache dùng chung?
5. `removeAllObjects()` đã được gọi nhưng footprint vẫn cao: có những loại tham chiếu và bộ đệm nào cần kiểm tra?
6. Tại sao cần kiểm tra owner của `Task`, observer và closure bên cạnh việc giảm kích thước bitmap?
7. Vì sao giả lập memory warning trên Simulator không đủ để kết luận ứng dụng sẽ không bị jetsam trên iPhone thật?
8. Nếu người dùng offline ba ngày và app bị hệ thống kết thúc, cần giữ loại dữ liệu nào để mở lại vẫn tiếp tục công việc và đồng bộ sau?

**Kết luận:** phản ứng tốt với memory pressure bắt đầu **trước khi có cảnh báo**: chỉ tạo tài nguyên với kích thước cần thiết, giới hạn số tác vụ đồng thời, quản lý owner, và coi cache trong RAM là dữ liệu có thể tạo lại. Khi cảnh báo xuất hiện, ứng dụng nên giảm bộ nhớ tạm một cách có chọn lọc và nhanh chóng; khi không có cảnh báo hoặc tiến trình bị kết thúc, dữ liệu người dùng vẫn phải được khôi phục từ lưu trữ bền vững. Kết quả chỉ đáng tin khi được kiểm chứng trên bản build và thiết bị iOS thực tế trong phạm vi sản phẩm hỗ trợ.
