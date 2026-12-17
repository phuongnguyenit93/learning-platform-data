# Objective-C interoperability khi tích hợp thành phần iOS có sẵn

## Mục tiêu và phạm vi

Một ứng dụng iOS mới có thể viết giao diện bằng SwiftUI và nghiệp vụ bằng Swift, nhưng vẫn phải sử dụng thư viện nhận diện mã vạch, bộ xử lý tài liệu, thành phần UIKit hoặc SDK đối tác được viết từ nhiều năm trước bằng Objective-C. Viết lại toàn bộ thành phần đó thường tốn kém, tăng rủi ro và chưa chắc đem lại giá trị. **Objective-C interoperability** là khả năng cho mã Swift và Objective-C gọi nhau thông qua các giao diện được hệ thống biên dịch và runtime của Apple hỗ trợ.

Bài thuộc chương **Ngôn ngữ nền tảng** trong module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử, phát hành ứng dụng di động trên Android và iOS; sử dụng SDK gốc, xử lý vòng đời, quyền, lưu trữ ngoại tuyến và tác vụ nền; đồng thời đánh giá phương án đa nền tảng. Nội dung tập trung vào **phía iOS**, nơi Swift và Objective-C có thể cùng tồn tại trong một ứng dụng hoặc SDK. Trên Android, Kotlin/Java có cơ chế tương tác riêng; không áp dụng trực tiếp bridging header của iOS sang Android.

Sau khi học, bạn có thể:

- Phân biệt chiều **Swift gọi Objective-C** và **Objective-C gọi Swift**, cùng các điều kiện để mã được nhìn thấy.
- Tích hợp mã Objective-C vào ứng dụng Swift bằng bridging header; tích hợp framework qua module và `import`; cho mã Objective-C gọi API Swift bằng header được sinh.
- Đọc đúng chữ ký API liên quan đến `nullable`/`nonnull`, `NSError`, `NSString`, collection, delegate và block.
- Bọc một thành phần cũ bằng adapter để giao diện và nghiệp vụ ứng dụng không phụ thuộc trực tiếp vào SDK.
- Xử lý vòng đời UIKit/SwiftUI, ARC, callback bất đồng bộ, quyền camera và build trên simulator lẫn thiết bị thật.
- Chẩn đoán lỗi import/link/selector, thiết kế kiểm thử tích hợp và đánh giá có nên tiếp tục dùng thành phần cũ.

## 1. Khi nào cần Objective-C interoperability?

Các tình huống phổ biến:

1. **Tái sử dụng mã nguồn nội bộ:** dự án Swift mới thêm các tệp `.h`/`.m` của thư viện Objective-C đã kiểm thử và sử dụng ổn định.
2. **Dùng SDK bên thứ ba:** đối tác chỉ phân phối framework/XCFramework có API Objective-C, trong khi ứng dụng dùng Swift.
3. **Hiện đại hóa dần sản phẩm:** màn hình cũ là `UIViewController` Objective-C; màn hình mới dùng SwiftUI, cùng giao tiếp qua delegate/protocol.
4. **Duy trì hai chiều gọi:** phần Objective-C cũ muốn sử dụng một service mới viết bằng Swift.
5. **Tích hợp đa nền tảng:** phần iOS của plugin Flutter hoặc native module React Native đang dùng Objective-C, nhưng cần gọi code Swift hoặc một SDK Objective-C cũ.

Ví dụ xuyên suốt: ứng dụng **Kiểm Kê Nhanh** cần quét mã hàng bằng camera trên iOS, lưu phiếu kiểm kê ngoại tuyến và đồng bộ khi có mạng. Nhóm có sẵn `INVLegacyScannerViewController` viết bằng Objective-C cùng bộ chuẩn hóa mã `INVCodeNormalizer`; ứng dụng hiện tại dùng SwiftUI và các use case Swift. Mục tiêu là **tái sử dụng thư viện, kiểm soát lỗi và quyền thiết bị, đồng thời giữ giao diện và domain độc lập với mã cũ**.

Interoperability có nghĩa hai ngôn ngữ có thể gọi nhau qua một tập kiểu/API tương thích; **không** có nghĩa mọi cấu trúc Swift tự động khả dụng trong Objective-C, hoặc framework viết bằng bất cứ ngôn ngữ nào cũng có thể dùng chỉ bằng `#import`.

## 2. Bản đồ hai chiều và công cụ tương ứng

| Chiều gọi | Cơ chế chính | Điều kiện điển hình | Điểm cần nhớ |
|---|---|---|---|
| **Swift → Objective-C cùng app target** | Objective-C bridging header | Các tệp Objective-C đã thuộc target; header có mặt và có thể biên dịch | Swift thấy các khai báo được import từ `.h`; không gọi trực tiếp mã chỉ nằm trong `.m` |
| **Swift → Objective-C framework/module** | `import ModuleName` | Framework cung cấp module và public headers phù hợp | Thường không cần bridging header cho framework có module |
| **Objective-C → Swift cùng target** | Header sinh `ProductModuleName-Swift.h` | Swift API có biểu diễn Objective-C, khai báo được expose | Import header sinh trong file triển khai `.m`, tránh vòng lặp header |
| **Objective-C → Swift framework** | Import header Swift được framework xuất và expose API public | Swift framework được build thành module và export API Objective-C phù hợp | Tên module, access level và thiết lập phân phối phải đúng |

```mermaid
flowchart LR
    S["Swift: UI, use case, adapter"] -->|"bridging header hoặc import module"| O["Objective-C: header API / .m"]
    O -->|"module-Swift.h, @objc API"| S
    O --> U["UIKit / Foundation / SDK iOS"]
    S --> F["Domain Swift độc lập SDK legacy"]
```

**Bridging header** là một tệp khai báo đầu vào cho Swift compiler: nó chỉ ra các Objective-C headers mà Swift của app target cần biết. **Header `-Swift.h`** là sản phẩm *được compiler sinh ra* để Objective-C nhận biết các API Swift đủ điều kiện. Hai thứ phục vụ **hai chiều ngược nhau**; không đưa header sinh vào bridging header.

## 3. Swift gọi một lớp Objective-C cùng ứng dụng

### 3.1. Tạo lớp Objective-C có giao diện công khai rõ ràng

Ví dụ bộ chuẩn hóa mã hàng từ thư viện cũ. Tạo các tệp trong **cùng app target**:

**`INVCodeNormalizer.h`**

```objective-c
#import <Foundation/Foundation.h>

NS_ASSUME_NONNULL_BEGIN

@interface INVCodeNormalizer : NSObject

// Trả về chuỗi đã chuẩn hóa; trả nil và gán NSError khi mã trống.
- (nullable NSString *)normalizeCode:(NSString *)rawCode
                               error:(NSError * _Nullable * _Nullable)error;

@end

NS_ASSUME_NONNULL_END
```

**`INVCodeNormalizer.m`**

```objective-c
#import "INVCodeNormalizer.h"

static NSString * const INVNormalizerErrorDomain =
    @"com.example.inventory.normalizer";

@implementation INVCodeNormalizer

- (nullable NSString *)normalizeCode:(NSString *)rawCode
                               error:(NSError * _Nullable * _Nullable)error {
    NSString *trimmed = [rawCode stringByTrimmingCharactersInSet:
        [NSCharacterSet whitespaceAndNewlineCharacterSet]];

    if (trimmed.length == 0) {
        if (error != NULL) {
            *error = [NSError errorWithDomain:INVNormalizerErrorDomain
                                        code:1001
                                    userInfo:@{
                NSLocalizedDescriptionKey: @"Mã hàng không được để trống"
            }];
        }
        return nil;
    }
    return [trimmed uppercaseString];
}

@end
```

Phần này minh họa cách tạo **API Objective-C thật**, có `NSString`, annotation nullability và quy ước `NSError **`. Quy tắc “mã rỗng” chỉ là ví dụ; trong sản phẩm, domain Swift vẫn cần kiểm tra nghiệp vụ thích hợp và không xem việc SDK đã kiểm tra là đủ cho mọi nguồn dữ liệu.

### 3.2. Cấu hình bridging header

Tạo **`InventoryApp-Bridging-Header.h`**:

```objective-c
#import "INVCodeNormalizer.h"
```

Trong build settings của app target, cấu hình **Objective-C Bridging Header** (`SWIFT_OBJC_BRIDGING_HEADER`) trỏ tới đường dẫn thực của tệp trên, ví dụ `InventoryApp/InventoryApp-Bridging-Header.h`. Nếu thêm tệp Objective-C đầu tiên vào một dự án Swift bằng Xcode, IDE có thể đề nghị tạo header; nếu không, có thể tự tạo và cấu hình.

Xác minh `INVCodeNormalizer.m` đã được đưa vào **Compile Sources** của đúng target. Bridging header cho phép Swift thấy khai báo, nhưng **không** tự động biên dịch hoặc liên kết implementation. Header chỉ nên import những API cần thiết; hạn chế include hàng loạt headers cũ không liên quan vì có thể tăng thời gian build và gây xung đột.

Từ Swift:

```swift
func normalizeInventoryCode(_ raw: String) {
    let normalizer = INVCodeNormalizer()
    do {
        let code = try normalizer.normalizeCode(raw)
        print("Mã đã chuẩn hóa: \(code)")
    } catch {
        // Trong ứng dụng thật, ánh xạ NSError thành lỗi domain/UX thích hợp.
        print("Không chuẩn hóa được mã:", error)
    }
}
```

Với mẫu phương thức Objective-C trả trạng thái lỗi theo quy ước `NSError **`, Swift importer có thể chuyển lời gọi sang dạng **`throws`** và loại bỏ tham số `error` khỏi chữ ký Swift. Chữ ký chính xác (tên tham số, kiểu trả về) phụ thuộc vào khai báo Objective-C và annotation; dùng completion của Xcode hoặc mở giao diện được Swift import để xác minh, nhất là với SDK từ bên thứ ba.

**Không nhúng `#import` vào tệp `.swift`**: Swift đọc khai báo Objective-C qua bridging header hoặc `import ModuleName`, rồi sử dụng lớp như một API Swift.

### 3.3. Trường hợp cần kiểm tra trước khi gọi

- Header có được import trong bridging header không, hay đã nằm trong framework có module?
- Implementation `.m` có thuộc đúng target không?
- Lớp/phương thức có khai báo trong `.h` không, hay chỉ định nghĩa riêng trong `.m`?
- Nullability đã rõ chưa, tránh Swift hiểu kiểu không rõ null thành **implicitly unwrapped optional**.
- API có bắt buộc gọi trên main thread, hoặc yêu cầu một vòng đời `UIViewController` cụ thể không?
- Library có cần `Info.plist` usage description, resource bundle hoặc framework hệ thống liên kết kèm không?

## 4. Swift sử dụng Objective-C framework/XCFramework có sẵn

Không phải mã Objective-C nào cũng nằm trong app target. Một SDK đối tác có thể phân phối:

- **Source**: các tệp `.h`, `.m` (hoặc `.mm` nếu có Objective-C++).
- **Framework**: module với headers và binary cho một cấu hình nền tảng.
- **XCFramework**: đóng gói nhiều biến thể, chẳng hạn iOS device và iOS Simulator, trong cùng một sản phẩm.
- **Static library** cùng headers: cần cấu hình header search path, linker, module nếu muốn import theo module.

Với framework cung cấp module `LegacyInventoryKit`, Swift thường dùng:

```swift
import LegacyInventoryKit

let scanner = INVLegacyScannerViewController()
```

Điều kiện là API cần dùng phải xuất hiện trong **public umbrella header hoặc public module headers** của framework, module được biên dịch đúng và app đã liên kết sản phẩm. Đối với API công khai đã đóng gói trong framework module, không nên thêm `#import <LegacyInventoryKit/...>` vào bridging header chỉ vì ứng dụng dùng Swift.

**Kiểm tra trước khi nhận SDK cũ vào dự án:**

| Vấn đề | Cách xác minh | Hệ quả nếu thiếu |
|---|---|---|
| Platform/architecture | Có biến thể cho iOS device và iOS Simulator phù hợp cấu hình build | Link trên simulator được nhưng thất bại trên thiết bị, hoặc ngược lại |
| Minimum deployment target | SDK có hỗ trợ phiên bản iOS thấp nhất ứng dụng cam kết không | Không thể build hoặc có lỗi API khi chạy |
| Module và public API | Có định nghĩa module, headers xuất đúng visibility | Swift báo không tìm thấy module hoặc type |
| Dependencies | SDK cần framework hệ thống, thư viện khác hoặc resource bundle nào | Link thất bại hoặc chạy thiếu tài nguyên |
| Cách liên kết | Static hay dynamic; dynamic framework cần được nhúng/ký theo cấu hình phù hợp | Lỗi symbol hoặc thiếu framework khi chạy |
| Quyền và privacy | SDK cần camera, microphone, ảnh, vị trí, entitlement hoặc khai báo dữ liệu nào | Tính năng không hoạt động hoặc ứng dụng không đáp ứng yêu cầu phân phối |
| Khả năng bảo trì | Bản SDK có được cập nhật theo Xcode/iOS hiện hành, có cách xử lý lỗi và support không | Chi phí duy trì lâu dài và rủi ro khi nâng OS |

Đừng coi `XCFramework` là bằng chứng SDK an toàn hoặc tương thích mọi thiết bị: nó chỉ là **hình thức đóng gói các bản build**. Vẫn phải kiểm thử ABI/API được sử dụng, kiến trúc, quyền, lifecycle và hành vi trên thiết bị thật.

**Phân biệt:** bridging header thường dành cho Objective-C được biên dịch chung với Swift trong một app target. Framework nên cung cấp module và public headers để caller dùng `import`. Khi chuyển thư viện sang Swift Package hoặc framework riêng, cần xem lại phạm vi module, header exposure và cơ chế phân phối; không giả định cấu hình bridging header của app áp dụng nguyên vẹn cho mọi target.

## 5. Chiều ngược lại: Objective-C gọi thành phần Swift

Một phần Objective-C cũ có thể cần gọi bộ định dạng mới viết bằng Swift. Swift compiler tạo header trung gian có tên dạng **`ProductModuleName-Swift.h`** để Objective-C nhìn thấy các khai báo Swift tương thích.

**Swift: `InventoryFormatter.swift`**

```swift
import Foundation

@objc(InventoryFormatter)
final class InventoryFormatter: NSObject {
    @objc(displayNameForCode:)
    func displayName(forCode code: String) -> String {
        "Mã hàng: \(code)"
    }
}
```

**Objective-C: trong tệp implementation `.m` thuộc cùng app target**

```objective-c
#import "InventoryApp-Swift.h"

- (void)showExample {
    InventoryFormatter *formatter = [[InventoryFormatter alloc] init];
    NSString *title = [formatter displayNameForCode:@"SP-001"];
    NSLog(@"%@", title);
}
```

Đoạn Objective-C ở trên minh họa **phần thân của một method**, cần đặt trong một lớp có `@implementation` hợp lệ; không phải tệp `.m` độc lập có thể biên dịch như đang trình bày. `InventoryApp` chỉ là tên module minh họa: tên header thực phụ thuộc **Product Module Name** và cấu hình generated interface, không nhất thiết trùng tên hiển thị của dự án. Với framework, có thể cần cách import module/header công khai theo cấu hình phân phối.

Các điều kiện quan trọng:

- Kiểu Swift cần **biểu diễn được trong Objective-C runtime**. Thường dùng `NSObject` subclass, `@objc` trên những class/member cần expose, và kiểu tham số/trả về tương thích.
- Trong framework, API mà phía ngoài target cần dùng phải có **access level public/open** thích hợp và thực sự được expose vào Objective-C interface.
- `@objc` gắn cho thành phần cần thiết; `@objcMembers` có thể expose nhiều thành viên nhưng không cần dùng tràn lan.
- `@objc dynamic` chỉ sử dụng khi cần hành vi dynamic dispatch/KVO hợp lệ. Không phải cứ muốn gọi từ Objective-C là bắt buộc `dynamic`.
- Không kỳ vọng Objective-C gọi trực tiếp mọi Swift `struct`, generic Swift tùy ý, tuple, protocol với associated type hoặc API actor/concurrency thuần Swift. Cần lớp wrapper và kiểu Objective-C biểu diễn được.
- **Import header `-Swift.h` trong `.m`**, tránh đưa vào public `.h` hoặc bridging header gây vòng phụ thuộc. Khi cần khai báo kiểu trong `.h`, cân nhắc `@class InventoryFormatter;` rồi import generated header ở `.m`.

Trong dự án kế thừa, không nên đưa các quy tắc nghiệp vụ mới vào lớp `NSObject` chỉ để tiện gọi từ mã cũ. Có thể tạo **facade Objective-C-compatible** chuyển lời gọi qua interface domain Swift, còn phần lõi tiếp tục sử dụng mô hình dữ liệu riêng.

## 6. Ánh xạ kiểu dữ liệu giữa hai ngôn ngữ

Swift và Objective-C có runtime và hệ kiểu khác nhau. Foundation cung cấp nhiều bridge tự động, nhưng kiểu dữ liệu, khả năng `nil` và cách sở hữu tài nguyên vẫn cần được thiết kế rõ.

| Objective-C | Dùng ở Swift (minh họa thông thường) | Lưu ý |
|---|---|---|
| `NSString *` | `String` | Có bridge Foundation, nhưng cần xét nullability và chi phí chuyển đổi |
| `NSNumber *` | `NSNumber` hoặc chuyển sang `Int`, `Bool`, `Double` | Phải kiểm tra ý nghĩa số, precision, overflow và kiểu cần dùng |
| `NSArray<NSString *> *` | `[String]` hoặc bridge collection phù hợp | Lightweight generics của Objective-C không tương đương Swift generics |
| `NSDictionary<NSString *, id> *` | `[String: Any]` trong ngữ cảnh tương thích | Thiếu type safety; nên map sang model domain |
| `NSData *` | `Data` | Tránh sao chép dữ liệu lớn không cần thiết |
| `NSDate *` | `Date` | Lưu thời điểm/định dạng và múi giờ đúng với yêu cầu |
| `NSError *` | `NSError`/`Error` và phương thức `throws` khi đúng convention | Không hiển thị raw error message cho người dùng |
| `NS_ENUM` | Thường được import thành enum Swift thích hợp | Giá trị lạ và tính tương thích phiên bản cần được xử lý |
| `NS_OPTIONS` | Thường được import theo mô hình `OptionSet` | Có thể kết hợp nhiều cờ; kiểm tra giá trị |
| Objective-C block | Swift closure với chữ ký tương ứng | Xem xét vòng đời closure và thread callback |
| `id<SomeProtocol>` | Protocol được import | Đối tượng implement cần tương thích yêu cầu Objective-C |

Những kiểu này là **mối tương ứng điển hình**; API thực tế sau import có thể giữ `NSString`/`NSArray` hoặc biểu diễn khác tùy annotation, context và phiên bản công cụ. Luôn kiểm tra chữ ký cụ thể trong Xcode.

### 6.1. Nullability: lỗi nhỏ nhưng hậu quả lớn

```objective-c
NS_ASSUME_NONNULL_BEGIN
@interface INVInventoryItem : NSObject
@property (nonatomic, copy) NSString *code;             // nonnull
@property (nonatomic, copy, nullable) NSString *note;   // nullable
@end
NS_ASSUME_NONNULL_END
```

Trong Swift, `code` thường được xem là `String` không optional và `note` là `String?`. Nếu legacy header **không khai báo nullability**, Swift có thể import thành *implicitly unwrapped optional* (`String!`) và crash khi code mặc nhiên cho rằng kết quả không bao giờ `nil`.

Nên rà soát/annotate các API công khai nếu có quyền sửa source. Với SDK binary không sửa được, adapter Swift phải kiểm tra các kết quả thực tế, nhất là API có lịch sử trả `nil` bất ngờ. `NS_ASSUME_NONNULL_BEGIN` giúp giảm số annotation, nhưng không biến một API có thể trả `nil` thành an toàn: phải ghi `nullable` đúng chỗ.

### 6.2. Kiểu số, cấu trúc Swift và mô hình domain

Objective-C không biểu diễn trực tiếp mọi Swift value type. Nếu cần expose một domain struct cho mã cũ, có thể chuyển sang một `NSObject` DTO nhỏ, dùng `NSString`, `NSNumber`, `NSArray` và kiểu Objective-C-compatible, rồi map lại ở biên.

Không dùng `[String: Any]` như mô hình nghiệp vụ trung tâm chỉ vì SDK Objective-C trả dictionary. Nên kiểm tra key, kiểu, giá trị bắt buộc và chuyển thành Swift struct có tính hợp lệ:

```swift
struct StockItem {
    let code: String
    let quantity: Int
}

enum StockMappingError: Error {
    case missingCode
    case invalidQuantity
}

func mapLegacyStock(_ raw: [String: Any]) throws -> StockItem {
    guard let code = raw["code"] as? String, !code.isEmpty else {
        throw StockMappingError.missingCode
    }
    guard let quantity = raw["quantity"] as? Int, quantity >= 0 else {
        throw StockMappingError.invalidQuantity
    }
    return StockItem(code: code, quantity: quantity)
}
```

Nhờ bước chuyển đổi này, phần còn lại của ứng dụng không phụ thuộc vào magic string key của SDK. Ví dụ giả định SDK trả dictionary đã bridge thành `[String: Any]`; nếu SDK thực tế dùng `NSNumber` hay kiểu khác, adapter cần kiểm tra và chuyển đổi tương ứng.

## 7. Đưa callback, delegate và NSError qua biên một cách an toàn

### 7.1. NSError và hợp đồng lỗi

Objective-C thường báo lỗi theo một trong các cách: trả `nil`/giá trị thất bại kèm tham số `NSError **`; trả đối tượng `NSError` qua completion block; dùng delegate callback; hoặc cung cấp error code riêng của SDK.

Tại biên Swift, ánh xạ lỗi kỹ thuật sang kiểu có ý nghĩa:

```swift
enum LegacyCodeFailure: Error {
    case emptyCode
    case temporarilyUnavailable
    case unsupported
    case unknown
}

func mapNormalizerError(_ error: Error) -> LegacyCodeFailure {
    let nsError = error as NSError
    if nsError.domain == "com.example.inventory.normalizer",
       nsError.code == 1001 {
        return .emptyCode
    }
    return .unknown
}
```

`NSError.localizedDescription` có thể chứa chi tiết kỹ thuật, thông tin nội bộ hoặc nội dung không phù hợp người dùng. UI nên hiển thị câu đã biên soạn theo `LegacyCodeFailure`, ví dụ “Nhập mã hàng” hoặc “Chưa thể quét mã. Bạn có thể nhập thủ công”. Log chẩn đoán chỉ ghi mã lỗi và thông tin cần thiết, tránh dữ liệu khách hàng, ảnh, token.

**Không biến mọi lỗi thành mất mạng.** Lỗi quyền camera, phiên đăng nhập, dữ liệu nhập trống, SDK không hỗ trợ phiên bản OS hay hỏng database cần những cách phục hồi khác nhau.

### 7.2. Delegate và block phải có hợp đồng callback rõ

Một SDK quét camera cũ có thể công bố Objective-C protocol:

```objective-c
#import <UIKit/UIKit.h>

NS_ASSUME_NONNULL_BEGIN
@class INVLegacyScannerViewController;

@protocol INVLegacyScannerDelegate <NSObject>
- (void)scanner:(INVLegacyScannerViewController *)scanner
    didScanCode:(NSString *)code;
- (void)scannerDidCancel:(INVLegacyScannerViewController *)scanner;
@end

@interface INVLegacyScannerViewController : UIViewController
@property (nonatomic, weak, nullable) id<INVLegacyScannerDelegate> delegate;
@end
NS_ASSUME_NONNULL_END
```

Ở phía Swift, một đối tượng implement delegate phải khai báo conformance đúng và bảo đảm callback cập nhật UI ở **main actor/main thread**. `weak delegate` trong Objective-C thường giúp tránh chu trình giữ mạnh: view controller có thể giữ delegate qua callback, nhưng không nên sở hữu lâu dài đối tượng điều phối nếu delegate lại giữ view controller.

Với API dùng completion block, phải đọc tài liệu SDK để biết:

- Callback có thể được gọi **bao nhiêu lần**? Một lần khi hoàn thành hay nhiều lần theo luồng quét?
- Callback chạy trên **main queue** hay background queue?
- SDK có callback khi hủy/timeout/lỗi, hay có đường đi không bao giờ gọi completion?
- Có thể hủy bằng token không, và hủy có bảo đảm không callback sau đó không?
- Block có được SDK **giữ lại** sau khi method return không; điều đó tạo vòng retain nào?

Không tự chuyển callback nhiều lần thành `async` một kết quả bằng cách resume continuation nhiều lần. Nếu bọc Objective-C callback bằng `withCheckedThrowingContinuation`, phải đảm bảo **chỉ resume đúng một lần** trên mọi nhánh thành công, lỗi và hủy; API phát nhiều sự kiện nên dùng cơ chế stream thay vì continuation đơn.

### 7.3. Phân biệt lỗi, hủy và không có kết quả

Người dùng đóng màn hình quét là hành vi **cancel**, không nhất thiết là error. Camera không cấp quyền là tình huống **permission denied**. Một mã không hợp lệ là **validation failure**. SDK không khởi tạo được do thiếu framework có thể là **integration failure**. Adapter nên trả kết quả riêng:

```text
ScanResult
  .scanned(code)
  .cancelled
  .permissionDenied
  .unsupported
  .failed(reason)
```

Với ứng dụng kiểm kê, khi quyền camera bị từ chối, presentation vẫn nên hiển thị ô **Nhập mã thủ công**. Không để `NSError` từ một plugin cũ quyết định trực tiếp giao diện.

## 8. Nhúng UIViewController Objective-C vào SwiftUI

Khi UI của ứng dụng viết bằng SwiftUI nhưng thành phần cũ là UIKit controller, sử dụng `UIViewControllerRepresentable` để quản lý việc tạo, cập nhật và hủy controller; dùng `Coordinator` làm bridge cho delegate.

Giả sử SDK đã công bố `INVLegacyScannerViewController` và `INVLegacyScannerDelegate` từ mục trước:

```swift
import SwiftUI

struct LegacyScannerView: UIViewControllerRepresentable {
    var onCode: (String) -> Void
    var onCancel: () -> Void

    func makeCoordinator() -> Coordinator {
        Coordinator(onCode: onCode, onCancel: onCancel)
    }

    func makeUIViewController(context: Context)
        -> INVLegacyScannerViewController {
        let controller = INVLegacyScannerViewController()
        controller.delegate = context.coordinator
        return controller
    }

    func updateUIViewController(
        _ controller: INVLegacyScannerViewController,
        context: Context
    ) {
        // Chỉ cập nhật cấu hình thực sự thay đổi.
    }

    final class Coordinator: NSObject, INVLegacyScannerDelegate {
        let onCode: (String) -> Void
        let onCancel: () -> Void

        init(onCode: @escaping (String) -> Void,
             onCancel: @escaping () -> Void) {
            self.onCode = onCode
            self.onCancel = onCancel
        }

        func scanner(
            _ scanner: INVLegacyScannerViewController,
            didScanCode code: String
        ) {
            // Chỉ cập nhật SwiftUI state từ main actor/main thread.
            onCode(code)
        }

        func scannerDidCancel(
            _ scanner: INVLegacyScannerViewController
        ) {
            onCancel()
        }
    }
}
```

Đây là ví dụ **khung tích hợp**: giả định SDK thực sự có tên lớp/protocol như đã công bố, và callback delegate được gọi trên main thread. Nếu SDK trả callback từ background thread, adapter phải **chuyển sang main actor/queue trước khi thay đổi trạng thái SwiftUI**. Với chế độ Swift strict concurrency, annotation actor và cách chuyển ngữ cảnh cũng cần phù hợp với chữ ký thực tế của protocol, SDK và phiên bản Swift.

Trong màn hình SwiftUI, có thể trình bày controller qua `.sheet` và cập nhật state khi `onCode` được gọi. Nếu SDK tự present thêm controller, cần kiểm thử trường hợp đóng sheet giữa lúc camera đang xử lý. `UIViewControllerRepresentable` chỉ bọc lifecycle giao diện; nó **không tự xin quyền**, không tự bảo đảm camera được giải phóng đúng lúc và không tự xử lý mọi callback sau khi màn hình đóng.

### 8.1. Những điểm dễ bỏ sót khi tích hợp UI kế thừa

- **Quyền camera:** khai báo `NSCameraUsageDescription` trong `Info.plist` khi truy cập camera theo yêu cầu nền tảng; xin quyền ở thời điểm phù hợp và có nhánh bị từ chối.
- **Lifecycle:** khi app chuyển nền hoặc sheet bị dismiss, scanner dừng session/giải phóng tài nguyên theo hợp đồng SDK.
- **Main thread:** UI cập nhật trên main; tránh thực hiện xử lý ảnh nặng trên main.
- **Bộ nhớ:** delegate yếu, closure không giữ mạnh vòng quanh controller; không tạo nhiều camera session khi SwiftUI render lại.
- **Điều hướng:** tránh vừa SDK tự dismiss vừa SwiftUI dismiss lần thứ hai; thống nhất ai sở hữu luồng đóng.
- **Khả năng truy cập:** có nút Hủy/Quay lại, trạng thái từ chối quyền và đường nhập mã thủ công; không phụ thuộc duy nhất vào camera.

## 9. Quản lý bộ nhớ và quyền sở hữu ở biên Swift–Objective-C

Cả hai ngôn ngữ hỗ trợ **Automatic Reference Counting (ARC)** cho các đối tượng Objective-C tương thích, nhưng ARC không loại bỏ mọi chu trình giữ mạnh và không quản lý tự động mọi tài nguyên ngoài heap đối tượng.

### 9.1. Strong, weak, copy và delegate

| Khái niệm | Tác dụng | Lưu ý khi tích hợp |
|---|---|---|
| `strong` / tham chiếu sở hữu | Giữ đối tượng tồn tại | Hai đối tượng giữ nhau có thể tạo retain cycle |
| `weak` | Tham chiếu không sở hữu; có thể trở thành `nil` | Thường dùng với delegate để tránh vòng giữ mạnh |
| `copy` | Sao chép giá trị/đối tượng theo semantics của Objective-C | Phổ biến với `NSString`, block; quan trọng nếu caller có đối tượng mutable |
| `@escaping` closure | Có thể được giữ sau khi hàm trả về | Capture `self` phù hợp; hiểu lifecycle của callback |
| `deinit` / `dealloc` | Điểm quan sát giải phóng | Dùng để phát hiện retained controller/SDK resource |

Ví dụ trong Objective-C, block lưu lại dài hạn có thể tạo vòng giữ:

```objective-c
// Minh họa cách tránh giữ mạnh self trong một block SDK lưu lại.
__weak typeof(self) weakSelf = self;
[self.legacyScanner setCompletion:^(NSString *code) {
    __strong typeof(weakSelf) strongSelf = weakSelf;
    if (strongSelf == nil) { return; }
    [strongSelf handleScannedCode:code];
}];
```

Đoạn trên giả định SDK có phương thức `setCompletion:` và lớp sở hữu có `handleScannedCode:`; tên method là **ví dụ**, không phải API tiêu chuẩn của iOS. Phía Swift dùng `[weak self]` khi closure được giữ và self giữ lại SDK/closure. Không sử dụng `unowned` khi không thể chứng minh đối tượng luôn sống lâu hơn callback.

### 9.2. Core Foundation và con trỏ

Một số thư viện Objective-C cũ trả về `CFTypeRef`, buffer C hoặc con trỏ cấp phát thủ công. Khi chuyển giữa Core Foundation và Objective-C có thể phải xét **quy tắc ownership** và các phép bridge như `__bridge`, `__bridge_retained`, `__bridge_transfer` ở mã Objective-C, hoặc `Unmanaged` trong Swift theo hợp đồng API. Sử dụng sai có thể gây memory leak hoặc giải phóng hai lần.

**Không suy ra ownership chỉ từ tên biến.** Xem quy tắc `Create`/`Copy` và tài liệu SDK thực tế. Bao bọc con trỏ bằng một adapter nhỏ, giữ thời gian sống rõ ràng, dùng công cụ phân tích bộ nhớ nếu tích hợp API đặc biệt; đừng để con trỏ sống xuyên nhiều ViewModel.

Nếu thư viện cũ dùng Objective-C++ (`.mm`) để gọi C++, giao diện Swift thường phải đi qua lớp wrapper Objective-C/C-compatible hoặc cơ chế interop được toolchain hỗ trợ. Không thể chỉ import một C++ class bất kỳ vào bridging header rồi mặc định nó trở thành Objective-C API.

## 10. Thiết kế adapter để bảo vệ kiến trúc ứng dụng

Khi đã import được SDK, bước tiếp theo **không** nên là cho mọi ViewModel gọi `INVLegacyScannerViewController` hoặc kiểm tra NSError domain cụ thể. Hãy đặt SDK ở **biên platform/data adapter** và expose hợp đồng nhỏ:

```mermaid
flowchart TD
    UI["SwiftUI: ScannerScreen"] --> VM["ViewModel: trạng thái màn hình"]
    VM --> UC["Use case: ScanStockCode"]
    UC --> PORT["BarcodeScanner: hợp đồng nghiệp vụ"]
    ADAPTER["LegacyBarcodeScannerAdapter (Swift)"] -. "triển khai" .-> PORT
    ADAPTER --> LEGACY["Objective-C scanner SDK"]
    ADAPTER --> PERMISSION["Camera authorization adapter"]
    UC --> REPO["InventoryRepository: lưu cục bộ / outbox"]
    REPO --> DB["Database"]
```

Interface Swift có thể định nghĩa:

```swift
enum BarcodeScanOutcome {
    case scanned(String)
    case cancelled
    case permissionDenied
    case unavailable
}

protocol BarcodeScanner {
    // Hợp đồng ví dụ; implementation có thể dùng delegate/callback hoặc async.
    func scan(completion: @escaping (BarcodeScanOutcome) -> Void)
}
```

Adapter thực hiện những công việc biên:

1. Kiểm tra quyền camera bằng API iOS và chuyển trạng thái quyền về kết quả có nghĩa.
2. Khởi tạo/phân phối controller theo lifecycle UIKit/SwiftUI đã thống nhất.
3. Nhận delegate hoặc block Objective-C, chuẩn hóa mã nếu cần.
4. Ánh xạ `NSError` và callback hủy thành `BarcodeScanOutcome`, bảo đảm kết quả tuân theo hợp đồng.
5. Chuyển callback cập nhật UI sang main thread/actor thích hợp.
6. Dừng session, tháo delegate và giải phóng tài nguyên khi kết thúc.

**Quy tắc nghiệp vụ** (mã hợp lệ, sản phẩm có tồn tại, số lượng không âm) nên nằm ở use case/domain Swift, có thể dùng lại cho **nhập mã thủ công**. **Lưu phiếu ngoại tuyến** thuộc repository và database, tách khỏi màn hình quét. Nhờ vậy nếu thay scanner Objective-C bằng SDK Swift hiện đại hoặc plugin đa nền tảng, phần domain và quy trình lưu cục bộ không cần viết lại.

### 10.1. Swift-only, native và đa nền tảng

Trong app native iOS, adapter có thể gọi Objective-C trực tiếp. Với Flutter/React Native, ứng dụng chia sẻ phần UI/logic khác, nhưng SDK Objective-C vẫn phải được nối ở **native iOS layer** qua plugin/platform channel/native module phù hợp. Cần truyền dữ liệu lỗi, kết quả quét và trạng thái hủy qua boundary đã định nghĩa; không expose object `NSError`/controller trực tiếp sang Dart hoặc JavaScript.

Việc dùng framework đa nền tảng **không loại bỏ** kiểm thử quyền camera, app lifecycle, ký build và behavior nền trên iOS; đôi khi còn tăng một ranh giới lỗi giữa plugin và framework. Chọn giải pháp theo khả năng duy trì adapter và hiệu quả dùng lại thực tế, không chỉ theo số dòng mã UI được chia sẻ.

## 11. Xử lý callback, vòng đời và tác vụ nền đúng thực tế iOS

### 11.1. Giao diện không sở hữu tác vụ dữ liệu lâu dài

Quét camera là một hoạt động tương tác khi người dùng đang ở foreground; nếu họ đóng màn hình, SDK phải dừng hoạt động phù hợp. Nhưng **lưu phiếu kiểm kê ngoại tuyến** là thao tác cần ghi bền vững và phải sống sót qua việc app chuyển nền hoặc tiến trình bị thu hồi.

Một luồng hợp lý:

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant View as SwiftUI Screen
    participant Adapter as Scanner Adapter
    participant SDK as Objective-C SDK
    participant Domain as Use case
    participant DB as DB + Outbox
    User->>View: Bật quét mã
    View->>Adapter: Yêu cầu scan
    Adapter->>SDK: Khởi tạo/start
    SDK-->>Adapter: Delegate didScanCode
    Adapter-->>View: Scanned(code)
    View->>Domain: Lưu phiếu(code)
    Domain->>DB: Transaction: phiếu + outbox
    DB-->>Domain: Commit thành công
    Domain-->>View: Đã lưu trên thiết bị
    Note over DB: Đồng bộ sau khi mạng và lịch chạy cho phép
```

Không để delegate scanner trực tiếp gọi HTTP API rồi cho rằng mã đã lưu. Khi mạng mất hoặc app bị kết thúc, giao diện vẫn cần khôi phục phiếu từ database. Đồng bộ dùng hàng đợi bền vững và quy tắc idempotency ở server, không phụ thuộc một `UIViewController` còn tồn tại.

### 11.2. Quyền và lịch chạy iOS

Đọc tài liệu SDK để xác định những quyền như camera, ảnh hoặc micro cần thiết, thêm usage description tương ứng và kiểm thử trạng thái chưa cấp/từ chối/thu hồi. Một số SDK cũ tự xin quyền ngay khi init; adapter cần biết hành vi này để UX giải thích đúng lúc và tránh yêu cầu quyền vô cớ.

iOS hạn chế công việc nền. Các cơ chế như `BGTaskScheduler` áp dụng theo loại tác vụ và lịch hệ thống quyết định; **không bảo đảm callback hay đồng bộ sẽ chạy chính xác sau một số phút tùy ý**, nhất là khi người dùng chủ động buộc dừng app. Việc đồng bộ dữ liệu ngoại tuyến phải dựa trên lưu trữ bền vững, thử lại khi app có cơ hội chạy và tuân theo giới hạn hệ điều hành. Không sử dụng vòng timer trong controller Objective-C như cơ chế bảo đảm đồng bộ nền.

## 12. Build, liên kết và phát hành khi có thành phần Objective-C cũ

Một tích hợp chỉ chạy ở máy phát triển chưa đủ để coi là hoàn tất. Cần kiểm chứng ứng dụng với cấu hình release, device/simulator, phiên bản iOS mục tiêu và pipeline ký/phát hành.

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| `Cannot find type 'INVCodeNormalizer' in scope` | Header chưa import, sai bridging header path hoặc không thuộc module đã import | Xem build setting, header visibility, module và target |
| `'LegacyInventoryKit' module not found` | Framework chưa gắn với target, không có module hoặc search path sai | Xem target dependency, module, binary variant |
| `Undefined symbols for architecture ...` | Có khai báo nhưng implementation chưa link, thiếu library/architecture | Kiểm tra Compile Sources, Link Binary, symbol và slice |
| `InventoryApp-Swift.h file not found` | Sai module name, sai target, header chưa được sinh hoặc import ở nơi không phù hợp | Kiểm tra Product Module Name, build settings và `.m` import |
| `Unrecognized selector sent to instance` | Expose Swift selector sai hoặc gọi API không khớp runtime | Kiểm tra `@objc`, tên selector, method availability và phiên bản SDK |
| Crash do `nil` bất ngờ | Legacy header thiếu `nullable` hoặc tài liệu không đúng | Rà nullability, guard giá trị ở adapter |
| Crash khi gọi callback | Delegate đã giải phóng, thread sai, block giữ self hoặc callback sau cancel | Xem weak ownership, thread, vòng đời và teardown |
| Chỉ hỏng khi chạy trên iPhone thật | Thiếu device slice/arm64, entitlement/permission, tài nguyên hoặc ký | Thử release/device, kiểm tra bundle, quyền, architectures |
| Lỗi liên quan category trong static library | Object file chứa Objective-C category có thể không được linker kéo vào | Kiểm tra cấu hình linker, `-ObjC` khi thật sự cần và hướng dẫn SDK |
| Xcode nâng cấp làm SDK không build | Header cũ, warning/error mới, binary/toolchain không tương thích | Xác định compiler/SDK được hỗ trợ; liên hệ nhà cung cấp hoặc cập nhật wrapper |

### 12.1. Những điểm kiểm tra cụ thể trước phát hành

1. **Phiên bản:** ghi Xcode/Swift version, iOS deployment target và version SDK đã kiểm thử; lưu thông tin trong quyết định kỹ thuật.
2. **Kiến trúc:** build iOS Simulator và thiết bị thật; xác nhận framework/XCFramework chứa biến thể cần dùng.
3. **Tài nguyên:** bundle ảnh/model, file bản địa hóa, usage description và entitlement được đóng gói chính xác.
4. **Liên kết:** phân biệt static/dynamic; cấu hình embed/sign framework động đúng quy trình.
5. **Bảo mật/riêng tư:** kiểm tra quyền, dữ liệu SDK thu thập, dữ liệu ghi log, các khai báo cửa hàng theo yêu cầu tại thời điểm phát hành.
6. **Release behavior:** test trên bản release hoặc cấu hình gần release, không chỉ Debug trên simulator.
7. **Khả năng thay thế:** ghi lại adapter, API tiêu thụ, lỗi đã mapping và điều kiện khiến nhóm phải cập nhật hoặc thay SDK.

Những quy định về SDK, privacy manifest, chữ ký và kiểm duyệt App Store có thể thay đổi theo thời điểm. Người phụ trách phát hành cần đối chiếu yêu cầu hiện hành của Apple và nhà cung cấp SDK trước mỗi phiên bản, không kết luận chỉ từ việc `Archive` thành công.

## 13. Kiểm thử interoperability từ unit đến thiết bị thật

### 13.1. Kiểm thử các hợp đồng, không chỉ kiểm tra có import được

| Mức kiểm thử | Ví dụ | Điều phải xác minh |
|---|---|---|
| **Unit – Objective-C** | `INVCodeNormalizer` với mã trống, mã có khoảng trắng, ký tự Unicode | Giá trị trả về, domain/code của `NSError`, không crash |
| **Unit – Swift adapter** | Giả lập delegate thành công/hủy/lỗi | Mapping `ScanResult` đúng, callback được tiêu thụ theo hợp đồng |
| **Unit – domain** | Mã hợp lệ từ scanner hoặc nhập tay | Quy tắc nghiệp vụ nhất quán, không phụ thuộc SDK |
| **Integration – build** | Compile target có ObjC + Swift, framework module và header sinh | Import/link hoạt động theo cả hai chiều đã sử dụng |
| **Integration – UIKit/SwiftUI** | Mở sheet, nhận mã, hủy, mở lại | Controller lifecycle, không gọi callback trùng, không leak |
| **Permission** | Chưa cấp → từ chối → cấp → thu hồi | UI có nhánh nhập thủ công, không crash, không xin quyền vô hạn |
| **Device test** | Camera thật, đổi foreground/background, thiết bị thiếu tài nguyên | Session dừng/khôi phục đúng, không khóa UI |
| **Data/end-to-end** | Quét → lưu cục bộ → khởi động lại → bật mạng → đồng bộ | Không mất phiếu; outbox không nhân bản, UI báo đúng trạng thái |
| **Release regression** | Device và simulator, cấu hình ký phát hành | SDK có slice/resource/quyền cần dùng, không chỉ hoạt động trong Debug |

Để test adapter mà không mở camera mỗi lần, tạo một **fake scanner** thực thi cùng interface `BarcodeScanner`, phát lần lượt các kết quả `.scanned`, `.cancelled`, `.permissionDenied`. Sau đó dùng test tích hợp trên thiết bị thật để kiểm tra Objective-C delegate, camera permission và lifecycle.

### 13.2. Bộ ca thực hành có thể tái hiện

| Mã | Kịch bản | Kết quả mong đợi |
|---|---|---|
| OBJ-01 | Gọi `normalizeCode` với `"  ab-12  "` | Swift nhận mã đã chuẩn hóa `"AB-12"` |
| OBJ-02 | Gọi `normalizeCode` với chuỗi toàn khoảng trắng | Lỗi được chuyển sang `LegacyCodeFailure.emptyCode` hoặc kết quả tương đương, UI không hiện raw NSError |
| OBJ-03 | Delegate scanner trả mã thành công | Adapter phát đúng một kết quả, UI cập nhật ở main |
| OBJ-04 | Người dùng đóng màn hình trước callback | Không crash, không điều hướng lại màn hình đã hủy |
| OBJ-05 | Quyền camera bị từ chối hoặc thu hồi | Không yêu cầu lặp vô hạn; nhập mã thủ công vẫn dùng được |
| OBJ-06 | Scanner được mở/đóng nhiều lần | Không giữ controller, session hoặc closure gây leak |
| OBJ-07 | Tạo phiếu khi mất mạng, đóng/mở app | Dữ liệu đã commit còn; trạng thái chờ đồng bộ chính xác |
| OBJ-08 | Server ghi dữ liệu nhưng phản hồi mất, client gửi lại | Dùng cùng operation ID; server không tạo phiếu trùng |
| OBJ-09 | Build trên simulator và thiết bị thật với cấu hình release | Không thiếu symbol, architecture, framework, resource hoặc quyền |
| OBJ-10 | Nâng phiên bản SDK Objective-C trong nhánh thử nghiệm | Các contract test vẫn chạy, mọi thay đổi selector/nullability được phát hiện |

Đặc biệt, **OBJ-03 và OBJ-04** phải kiểm thử trên đường callback thực nếu SDK có thể gọi bất đồng bộ; một fake gọi callback đồng bộ trên main sẽ không phát hiện mọi lỗi đua tranh hoặc cập nhật UI sau khi màn hình đã biến mất.

## 14. Bài thực hành: đưa scanner Objective-C vào ứng dụng SwiftUI

### Đề bài

Bạn đang phát triển ứng dụng kiểm kê trên iOS. Ứng dụng mới có UI SwiftUI và logic nghiệp vụ Swift. Công ty có `LegacyScanKit`, một XCFramework viết bằng Objective-C, public API gồm:

```objective-c
@protocol LegacyScanDelegate <NSObject>
- (void)scannerDidFindCode:(NSString *)code;
- (void)scannerDidCancel;
- (void)scannerDidFailWithError:(NSError *)error;
@end

@interface LegacyScanViewController : UIViewController
@property (nonatomic, weak, nullable) id<LegacyScanDelegate> delegate;
@end
```

Giả định SDK có module `LegacyScanKit`, cung cấp biến thể iOS device và simulator tương ứng; callback có thể tới từ background queue; thư viện cần quyền camera. Ứng dụng phải hỗ trợ **nhập mã thủ công khi không có quyền camera**, lưu phiếu vào database trước khi đồng bộ, và không báo “đã đồng bộ” cho tới khi server xác nhận.

Hãy thực hiện trên giấy hoặc trong nhánh thử nghiệm:

1. Chỉ ra phương thức import phù hợp: bridging header hay `import LegacyScanKit`? Nêu điều kiện để quyết định đúng.
2. Thiết kế `BarcodeScanner` interface và adapter từ ba callback của `LegacyScanDelegate` sang `ScanResult`.
3. Vẽ luồng SwiftUI → `UIViewControllerRepresentable` → delegate → adapter → domain → repository.
4. Xử lý callback từ background queue và trường hợp sheet bị đóng trước khi scanner gọi `scannerDidFindCode:`.
5. Phân biệt trách nhiệm **xin quyền**, **chuẩn hóa và kiểm tra mã hàng**, **lưu cục bộ**, **đồng bộ nền**.
6. Đề xuất hai unit test, hai integration test và hai kịch bản chạy trên iPhone thật.
7. Nếu sau nâng Xcode SDK chỉ còn chạy trên simulator nhưng lỗi link trên thiết bị, nêu ba thông tin cần thu để chẩn đoán.

### Gợi ý tự đối chiếu

- Vì `LegacyScanKit` là **framework có module**, Swift thường gọi `import LegacyScanKit` và không cần thêm SDK vào bridging header của app; phải kiểm tra public headers/architecture và link settings.
- `BarcodeScanner` trả các kết quả có nghĩa: mã quét thành công, hủy, từ chối quyền, lỗi khả dụng. Adapter nhận delegate, ánh xạ `NSError` và điều tiết vòng đời; không đẩy `NSError` trực tiếp vào ViewModel.
- Callback UI cần chuyển về main actor/queue theo hợp đồng. Controller/adapter phải có trạng thái hoàn tất/hủy để callback đến muộn không cập nhật màn hình đã đóng hoặc phát kết quả hai lần.
- Xin quyền camera tại biên iOS khi người dùng chọn quét; kiểm tra mã và quy tắc phiếu trong domain; transaction lưu phiếu + outbox ở Data; đồng bộ dùng cơ chế riêng có thể chạy lại, không nằm trong `UIViewController`.
- Unit test: map `scannerDidCancel` sang `.cancelled`; map lỗi `NSError` sang lỗi có ý nghĩa. Integration: wrapper nhận callback và giải phóng controller; database vẫn có phiếu/outbox khi app khởi động lại.
- iPhone thật: từ chối quyền và nhập mã thủ công; quét nhiều lần, chuyển nền/mở lại và xác nhận camera được quản lý đúng.
- Khi lỗi link, thu **full linker error và architecture**, phiên bản `LegacyScanKit`/slices XCFramework, cấu hình target iOS/Xcode/build mode; sau đó so sánh với bản đã chạy được.

## 15. Checklist ứng dụng thực tế

Trước khi coi một tích hợp Objective-C vào Swift là hoàn tất, hãy tự kiểm tra:

1. **Chiều gọi đúng:** Swift đọc Objective-C qua bridging header hoặc framework module; Objective-C đọc Swift qua generated header phù hợp.
2. **API rõ ràng:** public header đầy đủ, tên selector khớp, annotation `nullable`/`nonnull` chính xác và kiểu tương thích.
3. **Tách lớp hợp lý:** mã SDK chỉ ở adapter; domain không dùng `NSError`, `UIViewController` hay plugin object.
4. **Đúng luồng bất đồng bộ:** callback có số lần gọi, thread, cancellation và lifecycle được ghi rõ, có kiểm thử.
5. **Bộ nhớ an toàn:** không có retain cycle giữa SDK, delegate, closure và màn hình; tài nguyên camera được giải phóng.
6. **Quyền và riêng tư:** yêu cầu quyền theo ngữ cảnh, có fallback, không lộ dữ liệu nhạy cảm qua log hoặc thông báo.
7. **Build và phát hành:** framework tương thích device/simulator, cấu hình ký, bundle tài nguyên và deployment target mục tiêu.
8. **Hoạt động ngoại tuyến:** dữ liệu nghiệp vụ ghi bền vững; đồng bộ có retry/idempotency và không phụ thuộc vòng đời màn hình.
9. **Có phương án bảo trì:** biết ai quản lý SDK, giới hạn phiên bản, cách thay thế và các ca hồi quy cần chạy khi nâng cấp.

**Kết luận:** interoperability cho phép tận dụng các thành phần Objective-C đã có trong ứng dụng iOS hiện đại, nhưng việc import thành công mới chỉ giải quyết ranh giới ngôn ngữ. Chất lượng tích hợp phụ thuộc vào hợp đồng API, lỗi, sở hữu bộ nhớ, vòng đời, quyền truy cập và cách bao bọc SDK để phần ứng dụng còn lại tiếp tục dễ kiểm thử, dễ thay thế và vận hành an toàn trên thiết bị thực.
