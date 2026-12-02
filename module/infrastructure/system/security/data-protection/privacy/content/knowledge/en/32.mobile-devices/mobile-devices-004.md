# Dữ liệu lưu cục bộ trên thiết bị

Một ứng dụng di động có thể không gửi một bản ghi nào lên máy chủ nhưng vẫn tạo rủi ro quyền riêng tư: ứng dụng lưu địa chỉ người dùng trong SQLite, giữ bản xem trước ảnh trong cache, để refresh token trong file cấu hình, hoặc đưa dữ liệu nhạy cảm vào bản sao lưu đám mây. Khi điện thoại bị mất, được dùng chung, bị sao lưu, bị can thiệp hoặc khi người dùng đăng xuất, các bản sao đó có thể tồn tại lâu hơn mục đích ban đầu.

Trong chương **Ứng dụng di động và thiết bị** của mô-đun **SECURITY_DATA_PROTECTION_PRIVACY**, chủ đề **dữ liệu lưu cục bộ trên thiết bị** yêu cầu áp dụng **Privacy by Design** ngay từ lúc lựa chọn nơi lưu: xác định mục đích, tối thiểu hóa dữ liệu, giới hạn truy cập, thông báo minh bạch, quản lý việc sao lưu và chia sẻ, đặt thời hạn lưu/xóa, hỗ trợ quyền chủ thể dữ liệu và đánh giá tác động quyền riêng tư khi cần.

**Câu hỏi xuyên suốt:** «Dữ liệu này có thực sự phải nằm trên thiết bị không; nếu có, nó được bảo vệ, sao lưu, truy cập, đồng bộ và xóa như thế nào?»

## 1. Mục tiêu học tập

Sau khi học, người học có thể:

1. Nhận diện các nơi dữ liệu cá nhân có thể tồn tại trên Android và iOS: preferences, database, file, cache, WebView, log, ảnh thu nhỏ, bản sao lưu, clipboard và vùng chia sẻ.
2. Chọn nơi lưu theo mức nhạy cảm, yêu cầu offline và thời hạn cần thiết; phân biệt **app sandbox** với **lưu trữ bí mật an toàn**.
3. Giải thích cách dùng Android Keystore và iOS Keychain, cơ chế bảo vệ tệp và quản trị khóa mà không coi mã hóa là bảo đảm tuyệt đối.
4. Thiết kế đăng xuất, đổi tài khoản, thu hồi phiên, đồng bộ và xóa dữ liệu, kể cả dữ liệu phụ trong cache và backup.
5. Xây dựng checklist và các phép kiểm thử thực tế cho nguy cơ lộ dữ liệu cục bộ.

## 2. Dữ liệu cục bộ là gì và thường nằm ở đâu?

**Dữ liệu lưu cục bộ** là thông tin mà ứng dụng, thư viện hoặc hệ điều hành ghi trên bộ nhớ thiết bị để có thể dùng lại sau khi thao tác hiện tại kết thúc. Nó có thể là dữ liệu được người dùng nhập, dữ liệu tải về, dữ liệu tạm hoặc thông tin suy ra từ hành vi.

| Vị trí | Ví dụ | Rủi ro quyền riêng tư |
|---|---|---|
| **Preferences / Settings** | Ngôn ngữ, tùy chọn giao diện, trạng thái onboarding. | Vô tình lưu token, email, trạng thái sức khỏe hoặc ID lâu dài dưới dạng rõ. |
| **Database cục bộ** | Room/SQLite, Core Data/SwiftData, bản nháp, danh sách offline. | Bản ghi đầy đủ, index, file WAL/journal hoặc dữ liệu cũ còn tồn tại. |
| **App-private files** | PDF tải về, ảnh, hóa đơn, tệp JSON. | Tệp rõ nội dung cá nhân, sao lưu không mong muốn hoặc đường dẫn bị chia sẻ. |
| **Cache** | Thumbnail ảnh, kết quả API, bản đồ offline, tệp tạm. | Bản sao bị bỏ quên, không được xóa khi đối tượng chính hết hạn. |
| **Secure storage** | Refresh token, khóa/secret được phép giữ trên thiết bị. | Chọn sai lớp bảo vệ, vòng đời khóa hoặc thao tác khi thiết bị đã mở khóa. |
| **WebView / browser storage** | Cookie, localStorage, IndexedDB, Cache Storage. | ID tracking, dữ liệu đăng nhập hoặc bản sao nội dung web không nằm trong database chính của app. |
| **Logs / crash reports** | URL, exception, request body, device identifier. | PII/secret được gửi sang hệ thống thu thập lỗi và nhà cung cấp bên ngoài. |
| **Shared / exported storage** | Ảnh lưu vào thư viện, tài liệu được xuất qua Share Sheet, tệp chia sẻ. | Ứng dụng khác, bản sao đám mây, người dùng khác có thể tiếp cận. |
| **Backup / sync** | Bản sao lưu thiết bị, đồng bộ tài khoản, app groups. | Dữ liệu tiếp tục tồn tại ngoài thiết bị gốc hoặc được chuyển sang thiết bị khác. |

Một tệp không nằm trong thư mục tài liệu chính **không có nghĩa là dữ liệu không còn tồn tại**. SDK quảng cáo, thư viện phân tích, bộ nhớ WebView và cơ chế tự động chụp/khôi phục của hệ điều hành có thể tạo các bản sao riêng.

### 2.1. Dữ liệu cá nhân không chỉ là họ tên

Định danh trực tiếp như email, số điện thoại, địa chỉ giao hàng và ảnh người dùng dễ nhận thấy. Nhưng mã tài khoản, chuỗi hoạt động, ID thiết bị, lịch sử vị trí, tên file, metadata ảnh hoặc tổ hợp timestamp và tọa độ cũng có thể cho phép nhận dạng một người khi kết hợp nguồn khác.

**Mã ngẫu nhiên không tự động là dữ liệu vô danh.** Một ID được giữ ổn định trên thiết bị và đồng bộ với tài khoản vẫn có thể liên kết hành vi. Đánh giá nên xem cả *khả năng liên kết*, *mục đích xử lý* và *người có quyền truy cập*.

## 3. Phân loại dữ liệu trước khi quyết định lưu

Bước đầu tiên là lập **bản đồ trường dữ liệu** theo mục đích; không quyết định nơi lưu chỉ dựa trên việc một API lưu trữ thuận tiện.

| Nhóm dữ liệu | Ví dụ | Gợi ý xử lý |
|---|---|---|
| **Công khai / ít nhạy cảm** | Mã ngôn ngữ `vi`, chế độ sáng/tối. | Preferences thông thường; vẫn có giới hạn thời hạn và phạm vi đồng bộ. |
| **Dữ liệu cá nhân thông thường** | Tên hiển thị, giỏ hàng, lịch sử tìm kiếm. | Chỉ lưu khi cần; app-private storage, giảm độ chi tiết và xóa theo vòng đời. |
| **Dữ liệu nhạy cảm hoặc có tác động cao** | Tài liệu y tế, tài chính, vị trí chính xác, ảnh giấy tờ, cuộc trò chuyện riêng. | Chứng minh nhu cầu offline; giới hạn người truy cập; cân nhắc mã hóa cấp ứng dụng và bảo vệ tệp theo nền tảng. |
| **Thông tin xác thực / bí mật** | Refresh token, credential, khóa dùng để mở dữ liệu. | Keychain/Keystore và cơ chế quản trị khóa chuyên dụng; không đưa vào preferences, log hoặc clipboard. |
| **Dữ liệu tái tạo được** | Thumbnail, API cache, trang sản phẩm tải về. | Cache có TTL và khả năng xóa; tránh sao lưu mặc định nếu có thể tái tạo. |
| **Dữ liệu do người dùng chủ động tạo** | Bản nháp chưa đồng bộ, ghi chú offline. | Thiết kế độ bền dữ liệu, thông báo về đồng bộ/backup, tránh xóa bất ngờ khi logout. |

**Hai chiều cần đánh giá độc lập:** *độ nhạy* và *giá trị nếu mất dữ liệu*. Một bản nháp ít nhạy cảm có thể rất quan trọng đối với người dùng; một thumbnail nhạy cảm có thể dễ tái tạo. Chính sách xóa phải giải quyết cả rủi ro lộ lọt lẫn nguy cơ mất dữ liệu ngoài ý muốn.

### 3.1. Mô hình ra quyết định khi thêm một trường

Với mỗi trường, ghi tối thiểu:

1. **Mục đích:** tính năng nào cần dữ liệu này?
2. **Nguồn:** người dùng cung cấp, API trả về, hay SDK tự tạo?
3. **Mức chi tiết:** có thể thay địa chỉ đầy đủ bằng mã vùng, vị trí chính xác bằng khu vực?
4. **Lưu cục bộ hay tính lại:** có thực sự phải tồn tại qua nhiều phiên không?
5. **Thời hạn:** đến hết request, phiên, sau một số ngày, hay cho đến khi người dùng xóa?
6. **Bên truy cập:** chỉ ứng dụng, tiện ích mở rộng, hệ thống chia sẻ, backup hay SDK bên thứ ba?
7. **Khả năng xóa:** cách xóa ở dữ liệu gốc, cache, index, file tạm, bản sao đồng bộ và bản sao lưu.

Nếu không thể giải thích rõ mục đích và thời hạn, chưa nên lưu trường đó lâu dài.

## 4. Mô hình đe dọa của lưu trữ trên thiết bị

**App-private/sandbox storage** cung cấp cách ly giữa ứng dụng trong điều kiện hệ điều hành hoạt động bình thường. Nó không giải quyết hết mọi tình huống.

| Tình huống | Điều có thể xảy ra | Kiểm soát cần xem xét |
|---|---|---|
| Điện thoại bị mất khi **khóa màn hình** | Bên giữ thiết bị cố truy cập dữ liệu lưu. | Mã hóa thiết bị, khóa màn hình, lớp bảo vệ file/secret và giới hạn phiên. |
| Điện thoại bị lấy khi **đã mở khóa** | Người cầm máy có thể dùng UI hoặc phiên còn hoạt động. | Xác thực lại hành động nhạy cảm, khóa ứng dụng theo rủi ro, thu hồi phiên từ xa khi phù hợp. |
| Thiết bị bị **root/jailbreak** hoặc có phần mềm độc hại quyền cao | Sandbox và các cơ chế bảo vệ có thể bị vượt qua. | Hạn chế lượng dữ liệu offline, khóa/phiên ngắn, tín hiệu rủi ro thiết bị, giám sát bất thường. |
| Tệp bị **xuất ra vùng chia sẻ** | Ứng dụng khác, thư viện ảnh hoặc đồng bộ đám mây có thể giữ bản sao. | Xuất có chủ đích, cảnh báo người dùng, giới hạn metadata; không giả định có thể thu hồi mọi bản sao. |
| **Backup/restore** thiết bị | Dữ liệu quay lại sau khi đã xóa ở ứng dụng hoặc chuyển sang thiết bị khác. | Quy tắc backup, dữ liệu không được backup, chính sách retention và kiểm thử khôi phục. |
| **Đổi tài khoản** trên cùng điện thoại | Người dùng sau thấy dữ liệu tài khoản trước. | Phân vùng cache theo tài khoản, dọn dữ liệu trước khi mở tài khoản mới. |
| **SDK hoặc log** giữ bản sao | Dữ liệu truyền khỏi phạm vi ứng dụng. | Kiểm kê SDK, chính sách telemetry, chặn ghi PII/secret, kiểm soát nhà cung cấp. |

Không có một biện pháp đơn lẻ phù hợp mọi đối thủ. Ví dụ, mã hóa tệp bằng khóa được giải trong lúc ứng dụng đang hoạt động giúp giảm một số rủi ro khi thiết bị khóa, nhưng không thể ngăn hoàn toàn mã độc có quyền cao hoặc việc người dùng đã mở khóa bị lừa xuất dữ liệu.

## 5. Những nơi lưu chính trên Android và iOS

### 5.1. Android

Các cơ chế thường gặp:

- **App-specific internal storage:** tệp riêng của app trong sandbox; phù hợp dữ liệu ứng dụng có kiểm soát quyền truy cập. `MODE_PRIVATE` giới hạn truy cập tệp qua API ứng dụng, nhưng **không mã hóa nội dung ở cấp ứng dụng**.
- **DataStore / SharedPreferences:** giá trị cấu hình đơn giản. DataStore có lợi cho quản lý dữ liệu bất đồng bộ và cập nhật an toàn, nhưng bản thân nó **không phải kho bí mật được bảo vệ bằng khóa phần cứng**.
- **Room / SQLite:** dữ liệu offline có cấu trúc. Cần xem xét mã hóa nếu mức nhạy cảm yêu cầu và kiểm tra tệp phụ, WAL, migration và bản sao.
- **Cache directory:** dữ liệu tạm có thể bị hệ điều hành dọn, nhưng không có bảo đảm rằng cache sẽ bị xóa đúng thời điểm mà nghiệp vụ cần.
- **Android Keystore:** quản lý khóa mật mã, có thể được bảo vệ bởi phần cứng trên một số thiết bị/cấu hình. Khóa thường được dùng để mã hóa dữ liệu lưu ở nơi khác; Keystore không phải API lưu một cơ sở dữ liệu tùy ý.
- **Shared/external storage, MediaStore, content URI:** thuận tiện khi người dùng chủ động chia sẻ/xuất, nhưng thay đổi phạm vi ứng dụng và các bản sao có thể quản lý được.

Android hiện đại cung cấp các cơ chế mã hóa ở cấp hệ thống, nhưng ứng dụng vẫn cần xem xét dữ liệu có thể lộ khi thiết bị mở khóa, qua backup hoặc trong quá trình ứng dụng xử lý.

### 5.2. iOS / iPadOS

Các cơ chế thường gặp:

- **UserDefaults:** cấu hình nhỏ, không phù hợp với mật khẩu, token và bí mật.
- **Application container:** Documents, Library/Application Support và Library/Caches; lựa chọn nơi lưu theo việc dữ liệu cần bền vững, tái tạo được hoặc có cần sao lưu không.
- **Core Data / SwiftData / SQLite:** lưu cấu trúc offline; phải đánh giá bảo vệ tệp cơ sở dữ liệu, file phụ và vòng đời các bản ghi.
- **File Data Protection:** gán lớp bảo vệ tệp theo khả năng truy cập khi thiết bị khóa/mở; mức bảo vệ phù hợp phụ thuộc nhu cầu chạy nền và trải nghiệm.
- **Keychain:** lưu credential, secret và một số dữ liệu nhỏ có độ nhạy cao với chính sách truy cập thích hợp. Một số lớp bảo vệ hỗ trợ ràng buộc với trạng thái thiết bị và hạn chế di chuyển giữa thiết bị.
- **App Groups, Share Extensions, Files, Photos và iCloud:** có thể mở rộng phạm vi nơi dữ liệu xuất hiện; phải kiểm soát mục đích và quyền liên quan.

Không mặc định rằng dữ liệu trong Keychain bị xóa khi ứng dụng gỡ cài đặt, hoặc mọi dữ liệu trong Documents đều không được sao lưu. Hành vi thực tế phụ thuộc API, cấu hình, nền tảng và loại dữ liệu; thiết kế phải kiểm thử trên phiên bản mục tiêu.

### 5.3. So sánh quyết định lưu trữ

| Nhu cầu | Android | iOS/iPadOS | Ghi nhớ |
|---|---|---|---|
| Lưu ngôn ngữ/giao diện | DataStore/preferences. | UserDefaults. | Không đưa bí mật vào kho cấu hình. |
| Lưu refresh token | Cơ chế bảo vệ token/khóa dựa trên Android Keystore, theo thiết kế bảo mật phù hợp. | Keychain với accessibility phù hợp. | Token phải có cơ chế thu hồi từ máy chủ. |
| Lưu hồ sơ offline nhạy cảm | App-private DB/file, mã hóa và khóa quản lý phù hợp khi cần. | App container + Data Protection; cân nhắc mã hóa cấp ứng dụng khi cần. | Kiểm tra backup, bản sao và lúc thiết bị mở khóa. |
| Lưu cache có thể tải lại | Cache directory, TTL và cleanup. | Library/Caches, TTL và cleanup. | Không dựa hoàn toàn vào OS để xóa đúng thời hạn. |
| Người dùng chủ động xuất tệp | API chia sẻ có cấp quyền phù hợp. | Share Sheet/Files theo hành động người dùng. | Sau xuất, app không kiểm soát hết bản sao bên ngoài. |

## 6. Mã hóa và quản trị khóa: tách «dữ liệu» khỏi «bí mật»

**Mã hóa dữ liệu lưu (at rest)** có thể bảo vệ bản sao file/database khi không có khóa giải mã. Nhưng chính sách tốt còn cần:

1. Chọn dữ liệu đáng lưu; dữ liệu không thu thập/lưu sẽ không có bản sao bị lộ.
2. Lưu khóa hoặc secret bằng cơ chế chuyên dụng của nền tảng; không hardcode khóa trong ứng dụng, không lưu khóa bên cạnh ciphertext.
3. Dùng thuật toán và thư viện được kiểm định/phù hợp với nền tảng; nếu tự mã hóa nội dung, ưu tiên **authenticated encryption** (ví dụ AES-GCM) với nonce/IV hợp lệ, không tái sử dụng nonce cùng khóa.
4. Kiểm soát lúc nào được giải mã và ai trong ứng dụng có thể yêu cầu giải mã.
5. Tính đến việc khóa có thể bị mất/không di chuyển sau backup hoặc cài lại ứng dụng; thiết kế khôi phục theo mục đích và giới hạn quyền.
6. Có chiến lược xoay/thu hồi khóa, logout, migration và xóa dữ liệu.

**Phân biệt:** Android Keystore/iOS Keychain hỗ trợ bảo vệ khóa và bí mật, nhưng **không làm mọi file trong app tự được mã hóa theo chính sách riêng**. Mã hóa cũng không thay thế xác thực, phân quyền, chống log rò rỉ hoặc chính sách xóa.

### 6.1. Ví dụ iOS: giữ token trong Keychain

Mẫu Swift minh họa cách lưu một refresh token giả lập bằng Keychain với lớp truy cập `kSecAttrAccessibleWhenUnlockedThisDeviceOnly`, nhấn mạnh dữ liệu chỉ cần khả dụng khi thiết bị đang mở khóa và không được thiết kế để chuyển sang thiết bị khác. Cần cân nhắc loại tác vụ nền, chính sách đăng nhập và yêu cầu khôi phục thực tế trước khi chọn lớp này.

```swift
import Foundation
import Security

enum TokenStoreError: Error {
    case invalidEncoding
    case keychainStatus(OSStatus)
}

struct TokenStore {
    static let service = "example.app.authentication"
    static let account = "refresh_token"

    private static var identity: [String: Any] {
        [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account
        ]
    }

    static func save(_ token: String) throws {
        guard let bytes = token.data(using: .utf8) else {
            throw TokenStoreError.invalidEncoding
        }

        var item = identity
        item[kSecValueData as String] = bytes
        item[kSecAttrAccessible as String] =
            kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        item[kSecAttrSynchronizable as String] = false

        let status = SecItemAdd(item as CFDictionary, nil)
        if status == errSecDuplicateItem {
            let updated = SecItemUpdate(
                identity as CFDictionary,
                [kSecValueData as String: bytes] as CFDictionary
            )
            guard updated == errSecSuccess else {
                throw TokenStoreError.keychainStatus(updated)
            }
        } else if status != errSecSuccess {
            throw TokenStoreError.keychainStatus(status)
        }
    }

    static func delete() throws {
        let status = SecItemDelete(identity as CFDictionary)
        guard status == errSecSuccess || status == errSecItemNotFound else {
            throw TokenStoreError.keychainStatus(status)
        }
    }
}
```

**Giới hạn:** Ví dụ là minh họa Keychain API, không phải giải pháp xác thực đầy đủ. Khi lưu token mới, cần đồng bộ cách cập nhật thuộc tính Keychain nếu chính sách accessibility thay đổi; phải bổ sung hàm đọc, xử lý lỗi và test theo cấu hình thiết bị. Đặc biệt, xóa token tại client **không thay thế thu hồi/đặt hết hạn token phía máy chủ**. Không ghi giá trị token vào log, crash report hoặc analytics.

### 6.2. Android: quản lý khóa và ciphertext theo lớp

Luồng thiết kế thường là:

```mermaid
flowchart LR
    A["Dữ liệu cần bảo vệ"] --> B["Mã hóa xác thực bằng khóa ứng dụng"]
    C["Android Keystore: quản lý khóa"] --> B
    B --> D["Ciphertext + IV/metadata vào app-private storage"]
    D --> E["Giải mã qua khóa khi được phép"]
    C --> E
```

**Nguyên tắc triển khai:** Sử dụng API mật mã được hỗ trợ của Android/Android Keystore hoặc thư viện đã được đánh giá. Với AES-GCM, IV/nonce phải được tạo theo quy tắc an toàn và không được tái sử dụng cùng khóa; lưu IV cạnh ciphertext thường chấp nhận được, nhưng **không lưu khóa bí mật ở đó**. Kiểm tra hành vi khi khóa bị xóa, thiết bị thay đổi xác thực, ứng dụng bị gỡ/cài lại hoặc restore một ciphertext mà khóa giải mã không còn.

Không tự xây thuật toán mã hóa bằng cách XOR, Base64, băm một chiều hay «giấu» giá trị trong source. Base64 chỉ là mã hóa biểu diễn, không bảo vệ bí mật.

## 7. Quy tắc backup và đồng bộ là một phần của bảo vệ cục bộ

Bản sao lưu là đường đi quan trọng nhất khiến dữ liệu tưởng chỉ nằm trên thiết bị lại xuất hiện ở nơi khác.

### 7.1. Android

Xem xét các cấu hình sao lưu theo phiên bản Android/target SDK, bao gồm `android:allowBackup`, quy tắc `dataExtractionRules` cho thiết bị hỗ trợ và cơ chế cấu hình backup cũ khi cần. Đánh giá **cả cloud backup và chuyển dữ liệu trực tiếp giữa thiết bị**, vì hành vi cụ thể phụ thuộc phiên bản hệ điều hành và nhà sản xuất.

Chẳng hạn, cache có thể tải lại và tệp chứa ciphertext không thể giải mã sau khi khóa thiết bị bị mất có thể **không phù hợp để sao lưu**. Dữ liệu người dùng tạo nhưng chưa đồng bộ có thể cần chính sách khác để tránh mất dữ liệu; không bỏ backup một cách máy móc nếu ứng dụng hứa khả năng khôi phục.

### 7.2. iOS/iPadOS

Lựa chọn thư mục lưu và thuộc tính loại trừ backup cho dữ liệu có thể tái tạo. Với tài liệu cần bảo vệ, áp dụng lớp file protection phù hợp; xem xét iCloud hoặc App Group nếu tính năng thực sự cần đồng bộ/chia sẻ.

Ví dụ Swift minh họa lưu tệp offline có thể tải lại và yêu cầu loại trừ backup:

```swift
import Foundation

func saveRebuildableOfflineCache(_ data: Data, to url: URL) throws {
    // Đường dẫn url phải thuộc vị trí app được phép ghi.
    try data.write(
        to: url,
        options: [.atomic, .completeFileProtection]
    )

    var values = URLResourceValues()
    values.isExcludedFromBackup = true
    var fileURL = url
    try fileURL.setResourceValues(values)
}
```

**Chú ý:** `.completeFileProtection` có thể khiến tệp không dùng được khi thiết bị khóa. Nếu ứng dụng phải xử lý nền khi khóa, cần chọn lớp bảo vệ khác sau khi đánh giá rủi ro. Thuộc tính loại trừ backup nên được áp dụng và kiểm chứng trên đường dẫn/vị trí thích hợp; nó không tự xóa các bản sao đã được xuất khỏi vùng app.

### 7.3. Đừng đồng nhất backup với lưu trữ chính

Sơ đồ vòng đời minh họa:

```mermaid
flowchart TD
    A["Người dùng tạo dữ liệu"] --> B["App-private DB/file"]
    B --> C["Cache / index / thumbnail"]
    B --> D["Backup hoặc sync nếu cấu hình cho phép"]
    B --> E["Chia sẻ / export theo lựa chọn"]
    B --> F["Đăng xuất / hết hạn / yêu cầu xóa"]
    F --> G["Xóa dữ liệu chính và bản phụ trong quyền kiểm soát"]
    D --> H["Quy trình retention/xóa ở nền tảng liên quan"]
    E --> I["Bản sao ngoài phạm vi app cần thông báo rõ"]
    G --> J["Kiểm tra không còn dữ liệu truy cập được"]
```

Các mũi tên tới backup và bản xuất không phải lúc nào cũng xảy ra. Điều quan trọng là xác định chúng **có thể** xảy ra hay không với đúng cấu hình của sản phẩm và thiết bị.

## 8. Cache, SQLite, WebView và các bản sao dễ bỏ sót

### 8.1. Cơ sở dữ liệu và file phụ

SQLite có thể tạo file `-wal`, `-shm` hoặc journal tùy chế độ. Sau khi xóa một dòng, nội dung cũ có thể còn trong trang lưu trữ, file phụ hoặc backup trong một thời gian. Tính nhất quán dữ liệu khi xóa không đồng nghĩa bảo đảm toàn bộ bit vật lý đã bị ghi đè.

- Giới hạn dữ liệu đầu vào và tuổi thọ của bản ghi.
- Khi cần, sử dụng giải pháp mã hóa database đã được đánh giá và quản lý khóa thích hợp.
- Thiết kế xóa theo tài khoản và quyền chủ thể, xử lý dữ liệu dẫn xuất và file phụ.
- Kiểm tra cơ chế bảo trì database, dọn file tạm và retention của bản sao.
- Không đưa dữ liệu cá nhân vào tên database, tên file hoặc key index có thể rò vào log.

### 8.2. Cache ảnh và nội dung

Ảnh hồ sơ, tài liệu, bản xem trước PDF và ảnh tải từ CDN có thể được cache bởi thư viện ảnh của ứng dụng. Khi một người dùng đăng xuất, ảnh đã xem của họ không nên tự động xuất hiện với tài khoản khác trên cùng điện thoại.

Với nội dung nhạy cảm, cân nhắc **không ghi cache xuống đĩa** nếu tính năng vẫn sử dụng được. Nếu cần cache offline, đặt TTL, giới hạn dung lượng, tách theo user/tenant, kiểm soát sao lưu và thực hiện dọn khi tài khoản không còn được phép truy cập.

### 8.3. WebView

Màn hình web nhúng có thể dùng cookie, localStorage, IndexedDB, Service Worker Cache Storage và bộ nhớ đệm khác. Dù app xóa Room/Core Data, WebView vẫn có thể giữ ID phiên hoặc nội dung đã tải.

Cần thiết kế một bước xóa phù hợp với **các kho của WebView có liên quan đến tài khoản**, cân nhắc cookie store, website data store, cache và dữ liệu đã gửi cho server. Việc xóa toàn bộ web storage cũng có thể làm mất trạng thái của tính năng khác; hãy thiết kế phạm vi theo mục đích, giải thích trong trải nghiệm người dùng và kiểm thử thực tế.

### 8.4. Log, crash report và analytic SDK

Những kênh này thường được xem là «không phải lưu trữ ứng dụng», nhưng có thể giữ bản sao request, token, URL, vị trí hoặc nội dung người dùng:

- Không ghi password, access/refresh token, cookie, OTP hoặc toàn bộ request body.
- Dùng event code, route template và mã request ngẫu nhiên thay cho dữ liệu thật khi đủ dùng.
- Đánh giá dữ liệu tự thu thập của SDK; kiểm soát người nhận, mục đích, thời hạn và cấu hình chặn dữ liệu nhạy cảm.
- Kiểm tra báo lỗi/crash ở môi trường debug lẫn production; tránh xuất screenshot nhạy cảm vào ticket.

## 9. Clipboard, ảnh chụp màn hình và khu vực hiển thị gần đây

Không phải rủi ro nào cũng xuất phát từ database.

**Clipboard:** nếu app tự sao chép số tài khoản, token hoặc dữ liệu nhạy cảm vào clipboard, ứng dụng khác hoặc dịch vụ hệ thống có thể truy cập tùy hệ điều hành và quyền. Chỉ sao chép khi người dùng chủ động yêu cầu, giải thích nội dung được đưa vào clipboard, hạn chế lưu lâu và tránh sao chép bí mật xác thực.

**App switcher / recent apps:** snapshot màn hình có thể hiện số dư, tài liệu hoặc thông tin y tế ngay cả khi người dùng rời ứng dụng. Có thể hiển thị giao diện thay thế cho màn hình nhạy cảm khi app vào nền, dùng cơ chế bảo vệ screenshot/recording theo nền tảng và mức rủi ro. Không cho rằng mọi giải pháp ẩn snapshot đều chặn được camera ngoài hoặc thiết bị đã bị kiểm soát.

**Thông báo:** nội dung notification xuất hiện trên màn hình khóa hoặc trong lịch sử thông báo có thể lộ dữ liệu dù database được mã hóa. Ưu tiên thông điệp ít nhạy cảm như «Bạn có thông báo mới» khi phù hợp; cho người dùng chọn mức hiển thị và tôn trọng thiết lập bảo mật của hệ điều hành.

**Bàn phím/autofill:** dữ liệu được nhập có thể đi qua thành phần hệ thống hoặc bên thứ ba theo lựa chọn người dùng. Đánh giá các trường mật khẩu, số thẻ, mã OTP và nội dung nhạy cảm theo API nhập liệu của nền tảng; không giả định một UI riêng đã kiểm soát được toàn bộ luồng dữ liệu.

## 10. Đăng xuất, đổi tài khoản và xóa dữ liệu

**Đăng xuất an toàn là thay đổi trạng thái cả trên máy chủ lẫn trên thiết bị.** Xóa một token hoặc đưa người dùng về màn hình đăng nhập chưa đủ nếu database, ảnh và WebView còn dữ liệu của tài khoản trước.

### 10.1. Quy trình logout mẫu

1. Dừng request/worker có thể ghi thêm dữ liệu thuộc tài khoản đang đăng xuất.
2. Thu hồi hoặc làm hết hiệu lực token/phiên phía server theo cơ chế ứng dụng hỗ trợ; xử lý trường hợp offline theo chính sách.
3. Xóa credential, token và reference secret cục bộ bằng API lưu trữ tương ứng.
4. Xóa hoặc cô lập database, file, cache, ảnh, offline queue, WebView storage và metadata gắn với tài khoản theo phạm vi đã xác định.
5. Hủy hoặc làm mất hiệu lực các tác vụ nền, notification, shortcut và deep link có thể hiển thị dữ liệu cũ.
6. Xóa trạng thái trong bộ nhớ và không để màn hình trước đó hiển thị qua app switcher.
7. Kiểm tra đăng nhập tài khoản B không truy cập được tài nguyên của A.

**Dữ liệu chưa đồng bộ:** Nếu người dùng có bản nháp quan trọng chỉ tồn tại cục bộ, giao diện nên báo rõ hậu quả của đăng xuất/xóa hoặc cung cấp cách lưu an toàn theo mục đích. Không xóa dữ liệu do người dùng tạo mà không giải thích tác động khi sản phẩm có cam kết giữ lại bản nháp.

### 10.2. Xóa theo yêu cầu chủ thể dữ liệu

Khi nhận yêu cầu xóa dữ liệu cá nhân, cần xác định phần **nằm trong thiết bị** và phần **đã đồng bộ hoặc sao lưu**:

| Phạm vi | Câu hỏi cần giải quyết |
|---|---|
| Dữ liệu chính trong app | Có thể xác định đúng tài khoản/bản ghi cần xóa và không xóa nhầm dữ liệu người khác? |
| Cache/ảnh/thumbnails | Có file hoặc index nào vẫn có thể xem nội dung cũ? |
| Token/Keychain/Keystore | Có cần xóa reference/secret hoặc thu hồi server-side không? |
| Dữ liệu WebView | Cookie, storage và cache của tài khoản cũ đã được xử lý chưa? |
| Cloud/backup | Dữ liệu từng được upload/backup ở đâu và có thể xử lý theo chính sách gì? |
| Nhà cung cấp SDK | Có bên nhận nào đang giữ dữ liệu liên quan không? |
| Nghĩa vụ lưu giữ | Có căn cứ hợp lệ để giữ một phần dữ liệu trong thời hạn nhất định không? |

Hạn chế kỹ thuật quan trọng: trên thiết bị dùng **flash storage**, việc ghi đè file không bảo đảm xóa vật lý mọi bản sao do wear leveling, snapshot và backup. Thiết kế nên ưu tiên **mã hóa có quản lý khóa, hạn lưu và xóa khóa khi phù hợp** cùng quy trình xóa ở các kho thực tế. Cần giải thích trung thực phạm vi và ngoại lệ có thể áp dụng, không hứa «xóa tuyệt đối khỏi mọi bản sao» nếu không kiểm chứng được.

### 10.3. Uninstall không giải quyết toàn bộ vòng đời

Gỡ ứng dụng thường xóa nhiều dữ liệu thuộc app container, nhưng **backup/cloud sync, bản xuất, dữ liệu phía máy chủ và một số cơ chế lưu bí mật có hành vi khác**. Tái cài đặt có thể khôi phục dữ liệu tùy nền tảng và cấu hình; nên kiểm tra theo phiên bản hệ điều hành, cài đặt backup và tài khoản. Không lấy uninstall làm chiến lược xóa dữ liệu duy nhất.

## 11. Thiết kế cho trạng thái offline và đồng bộ

Để hỗ trợ offline, ứng dụng thường phải chấp nhận lưu một phần dữ liệu trên thiết bị. Mức tối thiểu cần được xác định dựa trên chức năng ngoại tuyến cụ thể.

**Ví dụ:** Ứng dụng giao hàng hỗ trợ nhân viên xem danh sách đơn phải giao trong ca làm việc. Những gì cần khi offline có thể là mã đơn, khung giờ, khu vực, tên/điểm liên hệ theo phạm vi nhiệm vụ và chỉ dẫn cần thiết. **Không tự tải** toàn bộ lịch sử đơn của mọi khách hàng, số giấy tờ, các đơn ngoài ca làm hoặc dữ liệu không phục vụ công việc.

Các quyết định chính:

- Chỉ tải dữ liệu theo **tài khoản, vai trò, ca làm, địa bàn và phạm vi quyền** đã xác minh.
- Dữ liệu nhạy cảm chỉ giải mã khi cần; yêu cầu xác thực lại cho thao tác có tác động cao nếu phù hợp.
- Đồng bộ theo quyền hiện tại và thu hồi quyền sau khi thiết bị kết nối lại; quy định rõ cách xử lý khi quyền bị thu hồi nhưng máy vẫn offline.
- Đặt thời hạn khả dụng offline; xử lý xung đột khi dữ liệu sửa ở cả thiết bị và máy chủ.
- Dùng queue offline có TTL, không giữ payload nhạy cảm vô thời hạn; mã hóa khi cần và dọn bản ghi đã gửi thành công.
- Kiểm tra payload lỗi/retry/dead-letter, log đồng bộ và cache; không phát tán dữ liệu dư sang telemetry.
- Nêu minh bạch rằng một số dữ liệu được lưu trên thiết bị để dùng ngoại tuyến và mô tả điều kiện xóa/đồng bộ phù hợp.

### 11.1. Luồng dữ liệu đề xuất

```mermaid
flowchart LR
    A["API: dữ liệu trong phạm vi quyền"] --> B["Client chọn trường cần offline"]
    B --> C["App-private store / bảo vệ tệp"]
    C --> D["Hiển thị khi cần"]
    C --> E["Đồng bộ thay đổi có kiểm soát"]
    E --> A
    F["TTL / quyền hết hạn / logout"] --> G["Dọn store, cache, queue, secret"]
    G --> C
```

Ở đây «chọn trường» mang nghĩa **thiết kế contract và kiểm soát dữ liệu**; tốt nhất API đã trả về payload tối thiểu cho nghiệp vụ, thay vì gửi toàn bộ hồ sơ xuống máy rồi để client tự loại bỏ.

## 12. Privacy by Design trong vòng đời dữ liệu cục bộ

| Giai đoạn | Việc phải xác minh | Bằng chứng có thể lưu |
|---|---|---|
| **Xác định mục đích** | Vì sao phải lưu ở thiết bị; có cách không lưu hoặc dùng dữ liệu ít chi tiết hơn không? | Ma trận trường – mục đích – người dùng – thời hạn. |
| **Thu thập/tải xuống** | Client/API có chuyển nhiều dữ liệu hơn cần thiết không? | Contract, kiểm tra request/response trên thiết bị thử. |
| **Lưu trữ** | Đúng kho, quyền truy cập và lớp bảo vệ chưa? | Sơ đồ storage, cấu hình Keychain/Keystore, file protection. |
| **Sử dụng** | Ai có thể xem khi app chạy, thiết bị khóa hoặc đổi tài khoản? | Test khóa màn hình, đổi tài khoản, phân quyền. |
| **Chia sẻ/backup** | File nào được export, sync hoặc backup? Bên nào nhận? | Quy tắc backup, danh mục SDK, dataflow và đánh giá đối tác. |
| **Lưu giữ** | Có TTL, dọn cache/queue/index và quản lý dữ liệu nhạy cảm? | Job cleanup, test hết hạn, hồ sơ retention. |
| **Xóa** | Logout/uninstall/quyền chủ thể có xử lý bản sao trong phạm vi kiểm soát? | Kịch bản kiểm thử xóa và kết quả kiểm tra. |
| **Minh bạch** | Người dùng được giải thích dữ liệu offline, backup, quyền và lựa chọn? | Nội dung thông báo, màn hình cài đặt, quy trình hỗ trợ. |

Đối với dữ liệu nhạy cảm, vị trí địa lý, hành vi chi tiết hoặc lượng lớn dữ liệu cá nhân, cần đánh giá rủi ro kỹ hơn và thực hiện đánh giá tác động quyền riêng tư nếu trường hợp xử lý thuộc diện cần thiết theo pháp luật/chính sách áp dụng. Mức bảo vệ nên gắn với **khả năng nhận dạng, mức độ thiệt hại và bối cảnh truy cập**, không chỉ quy mô file.

## 13. Kiểm thử dữ liệu cục bộ trên thiết bị thật

Không nên chỉ xem code và kết luận «đã dùng sandbox nên an toàn». Cần kiểm thử thiết bị và cấu hình thực, bằng **tài khoản và dữ liệu giả lập**.

### 13.1. Ma trận kiểm thử

| Tình huống | Kỳ vọng |
|---|---|
| Tạo bản nháp nhạy cảm rồi khóa thiết bị | Dữ liệu không lộ qua snapshot, notification; lớp bảo vệ file phù hợp với chính sách truy cập khi khóa. |
| Lưu token và kiểm tra preferences/database | Không có refresh/access token rõ ở kho cấu hình hoặc DB không được bảo vệ. |
| Ứng dụng ở nền và phát sinh crash | Không ghi token, nội dung nhạy cảm hoặc thông tin xác thực vào crash/log. |
| Đăng xuất tài khoản A rồi đăng nhập B | Không nhìn thấy offline data, ảnh, tìm kiếm, WebView và queue của A trong bối cảnh B. |
| Xóa một bản ghi nhạy cảm | Dữ liệu không còn truy cập được qua UI, DB, cache, thumbnail, tìm kiếm và cơ chế sync thuộc phạm vi kiểm soát. |
| Backup/restore trên thiết bị thử nghiệm | Chỉ dữ liệu đã cho phép xuất hiện lại; khóa/secret không rò rỉ hoặc làm dữ liệu không thể dùng mà không có xử lý lỗi. |
| Mất kết nối khi đang đồng bộ | Queue không lưu payload nhạy cảm vô thời hạn, retry không đưa nội dung vào log. |
| Chia sẻ một tệp | Chỉ tệp đã chọn được xuất; metadata cá nhân dư được giảm khi có thể; giải thích rõ phạm vi ngoài app. |
| Gỡ và cài lại ứng dụng | Ứng xử với token, cache, backup và dữ liệu cũ đúng như thiết kế; không mặc định khôi phục phiên ngoài ý muốn. |
| Thay đổi quyền tài khoản lúc thiết bị offline | Sau reconnect, quyền bị thu hồi được áp dụng, bản sao offline không còn được truy cập trái phép. |

### 13.2. Quy trình kiểm tra thực nghiệm

1. Tạo tài khoản thử và bộ dữ liệu giả chứa các marker dễ nhận thấy như `SYNTHETIC_SECRET_001`, email mẫu ở domain `.test`, ảnh mẫu và tệp offline.
2. Thực hiện đầy đủ luồng tạo dữ liệu, background, nhận notification, đổi tài khoản, logout và xóa.
3. Theo quyền kiểm thử được phép, kiểm tra dữ liệu app-private, prefs, database, file, cache, WebView, log và backup; **không trích xuất dữ liệu của người dùng thật**.
4. Thử restore trong môi trường được phép và kiểm tra bản ghi/ciphertext đã được sao lưu, khả năng khôi phục khóa và hành vi sau cài lại.
5. Chụp bằng chứng đã che secret và không đưa dữ liệu nhạy cảm thật vào bug tracker.
6. Ghi kết quả theo **phiên bản OS, loại thiết bị, trạng thái khóa, cấu hình backup và phiên bản ứng dụng**; một lần thử không chứng minh mọi thiết bị đều giống nhau.

### 13.3. Mẫu chính sách lưu cục bộ dạng contract

Đây là ví dụ **schema quản trị**, không phải định dạng native của Android/iOS:

```yaml
local_storage_policy:
  version: 1
  data_classes:
    language_preference:
      purpose: remember_display_language
      store: ordinary_preferences
      personal_data: false
      backup: allowed_if_disclosed
      delete_on_logout: false
    refresh_token:
      purpose: authenticated_session
      store: platform_secret_storage
      personal_data: true
      backup: disallowed_by_design
      delete_on_logout: true
      server_revocation_required: true
    offline_delivery_assignment:
      purpose: work_offline_during_assigned_shift
      store: protected_private_database
      personal_data: true
      backup: disallowed
      expire_when: assignment_or_shift_ends
      delete_on_logout: true
    profile_thumbnail_cache:
      purpose: display_authorized_profile
      store: protected_private_cache
      personal_data: true
      backup: disallowed
      expire_when: account_scope_or_cache_ttl_ends
      delete_on_logout: true
```

Các từ `disallowed`, `expire_when` hoặc `server_revocation_required` cần được chuyển thành **cơ chế thực thi** và test riêng; việc khai báo trong YAML không tự bảo vệ dữ liệu.

## 14. Các lỗi thiết kế thường gặp

| Nhận định vội | Vì sao chưa đúng | Cách sửa |
|---|---|---|
| «File nằm trong sandbox nên đủ an toàn.» | Thiết bị bị chiếm quyền, backup, export hoặc tài khoản tiếp theo vẫn có thể tạo rủi ro. | Kết hợp tối thiểu hóa, chính sách file/secret, backup, quyền và vòng đời. |
| «Dùng Base64 để mã hóa token.» | Base64 dễ giải mã ngược, không bảo vệ bí mật. | Dùng Keychain/Keystore và cơ chế mật mã đúng mục đích. |
| «Mã hóa database là không cần xóa dữ liệu.» | Dữ liệu có thể lộ khi giải mã, từ log/cache, hoặc sau khi sao lưu khóa. | TTL, xóa dữ liệu/khóa khi phù hợp và kiểm soát bản sao. |
| «Xóa dòng trong SQLite là không còn bit cũ.» | WAL/journal/backup và lưu trữ flash có thể giữ dấu vết. | Quản lý bảo vệ và vòng đời cả file phụ, backup, khóa. |
| «Đăng xuất chỉ cần xóa cookie/token.» | DB, ảnh, WebView, notification và queue còn nội dung cũ. | Thiết kế logout theo từng kho và từng tài khoản. |
| «Đóng ứng dụng là dữ liệu biến mất.» | Cache, preferences, file và DB vẫn tồn tại qua nhiều phiên. | Chọn lưu ngắn hạn hoặc chỉ giữ trong bộ nhớ khi đủ dùng. |
| «Xóa app sẽ xóa mọi dữ liệu ở mọi nơi.» | Backup, bản xuất, server và một số secret có vòng đời riêng. | Phân tích xóa theo từng hệ thống và kiểm thử restore. |
| «Không có mạng thì không có rủi ro riêng tư.» | Dữ liệu offline có thể bị xem, trích xuất hoặc sao chép sau đó. | Đánh giá device loss và việc mở khóa/đổi chủ thiết bị. |
| «Cứ backup tất cả để khỏi mất dữ liệu.» | Dữ liệu nhạy cảm có thể di chuyển hoặc tồn tại ngoài thời hạn. | Phân loại dữ liệu, chỉ backup phần cần và có căn cứ. |
| «Dữ liệu trong app chỉ app mới nhìn thấy.» | Share Sheet, WebView, SDK, log, keyboard và UI có thể mở rộng phạm vi. | Kiểm kê các kênh và test đường đi thực tế. |

## 15. Tình huống thực tế và cách xử lý

### Tình huống A — Đăng xuất nhưng còn dữ liệu khách hàng

Một ứng dụng bán hàng dùng SQLite cache thông tin người mua để làm việc offline. Nhân viên A đăng xuất, nhân viên B đăng nhập trên cùng điện thoại và nhìn thấy danh sách khách hàng của A.

**Phân tích:** Thiếu tách dữ liệu theo tài khoản và cơ chế cleanup khi chuyển danh tính. Nếu dữ liệu offline cần tồn tại để hoàn thành tác vụ, việc giữ lại phải có scope, mã hóa, quyền và chính sách rõ ràng.

**Cách xử lý:** Định danh vùng lưu theo tài khoản/tenant hoặc dùng khóa riêng theo scope, dọn cache và truy cập cũ trước khi cho B sử dụng. Kiểm thử cả ảnh, tìm kiếm, file, queue đồng bộ và WebView. Nếu A còn bản nháp chưa gửi, cần cho người dùng biết cách bảo toàn theo chính sách trước khi xóa.

### Tình huống B — Refresh token trong SharedPreferences/UserDefaults

Một ứng dụng đặt refresh token vào cấu hình thông thường vì «đường dẫn lưu đã là private».

**Phân tích:** Cơ chế cấu hình không được thiết kế chuyên cho bí mật; dữ liệu có thể đi vào backup hoặc bị đọc khi môi trường bị xâm phạm, và khó quản lý vòng đời khóa.

**Cách xử lý:** Chuyển lưu trữ bí mật sang Keychain/thiết kế dựa trên Keystore, hạn chế phạm vi truy cập, xoay và thu hồi token từ server, ngăn log và xóa tại logout. Đánh giá việc migrate và xử lý bản sao cũ; không chỉ đổi nơi lưu cho token mới.

### Tình huống C — Hồ sơ sức khỏe được sao lưu tự động

Ứng dụng hỗ trợ người dùng lưu ghi chú sức khỏe offline. Thư mục dữ liệu này được sao lưu cùng app mà nhóm chưa ghi nhận trong tài liệu quyền riêng tư.

**Phân tích:** Dữ liệu đã di chuyển ra ngoài thiết bị gốc; lời mô tả «chỉ lưu trên máy» có thể không chính xác. Không phải dữ liệu nhạy cảm nào cũng nên sao lưu tự động, nhưng cấm backup mọi thứ có thể làm mất ghi chú quan trọng của người dùng.

**Cách xử lý:** Đánh giá mục đích khôi phục, cơ chế mã hóa, quyền và sự lựa chọn của người dùng; quyết định phạm vi backup/sync, minh bạch với chủ thể và kiểm thử restore. Nếu thay đổi chính sách, xử lý các bản sao đã có trong phạm vi kiểm soát và yêu cầu áp dụng.

### Tình huống D — Ảnh giấy tờ vẫn nằm trong thumbnail cache

Người dùng đã xóa ảnh giấy tờ trong danh sách chính nhưng ảnh thu nhỏ còn hiển thị ở màn hình gần đây.

**Phân tích:** Xóa dữ liệu gốc chưa dọn bản sao dẫn xuất; nguy cơ có thể xuất hiện ở cache ứng dụng và bản xem trước hệ thống.

**Cách xử lý:** Có registry nơi sinh ảnh thu nhỏ, bảo vệ hoặc tránh cache nhạy cảm, xóa thumbnail/index khi bản chính không còn hợp lệ, cập nhật màn hình gần đây và kiểm tra log/crash report liên quan.

## 16. Checklist trước khi phát hành

- [ ] Mỗi nhóm dữ liệu lưu trên thiết bị có **mục đích, chủ sở hữu, mức nhạy cảm và thời hạn** xác định.
- [ ] Chỉ tải/trữ trường cần cho tính năng, ưu tiên dữ liệu đã làm thô hoặc tính lại an toàn khi phù hợp.
- [ ] Bí mật xác thực không nằm trong preferences, database không bảo vệ, source code, clipboard hoặc log.
- [ ] Keychain/Keystore và lớp bảo vệ tệp phù hợp với tình huống khóa/mở khóa, tác vụ nền và backup.
- [ ] Đã kiểm soát database phụ, cache, thumbnail, WebView, file tạm, crash log và SDK.
- [ ] Quy tắc cloud backup/chuyển thiết bị và hành vi restore được ghi nhận, kiểm thử theo nền tảng mục tiêu.
- [ ] Quyền chia sẻ/export/extension và các bản sao bên ngoài được người dùng hiểu rõ.
- [ ] Logout và đổi tài khoản xóa/cô lập dữ liệu cũ, không để tài khoản sau truy cập.
- [ ] Token hết hạn hoặc bị thu hồi ở server ngay cả khi client còn giữ bản cũ.
- [ ] Offline queue và dữ liệu chưa đồng bộ có chính sách giữ/xóa rõ, không làm mất dữ liệu người dùng ngoài ý muốn.
- [ ] Việc xóa có tính đến backup, index, cache, file phụ và những giới hạn vật lý của lưu trữ flash.
- [ ] Có quy trình thực hiện quyền chủ thể và thông báo minh bạch về lưu/đồng bộ dữ liệu cục bộ.
- [ ] Đánh giá tác động quyền riêng tư được thực hiện khi yêu cầu pháp lý/chính sách và mức rủi ro đòi hỏi.
- [ ] Có kiểm thử thực tế trên thiết bị với trạng thái khóa, offline, restore, logout và thay đổi tài khoản.

## 17. Ghi nhớ cốt lõi

**Dữ liệu lưu cục bộ là một phần của vòng đời dữ liệu cá nhân.** App sandbox, cơ chế mã hóa thiết bị và secure storage chỉ giải quyết từng lớp rủi ro. Muốn bảo vệ quyền riêng tư hiệu quả, cần kết hợp **thu thập tối thiểu, lựa chọn nơi lưu phù hợp, quản trị khóa, giới hạn người nhận, chính sách backup, thời hạn sử dụng, xóa dữ liệu và kiểm tra được bằng chứng thực tế**.

Trước khi thêm một trường vào bộ nhớ thiết bị, hãy hỏi: **«Không lưu nó thì tính năng có còn hoạt động không; nếu phải lưu, cần giữ tới khi nào, ai có thể đọc, bản sao ở đâu và cách xóa thế nào?»**

### Tài liệu tham khảo định hướng

- **Android Developers — Data and file storage / Android Keystore / Backup and restore:** chọn nơi lưu, bảo vệ khóa và quản lý backup theo phiên bản thiết bị.
- **Apple Developer Documentation — Keychain Services / Protecting Data Using On-Disk Encryption / File System Programming:** quản lý bí mật, bảo vệ file và chính sách dữ liệu.
- **OWASP MASVS và MASTG (Mobile Application Security Verification Standard / Testing Guide):** yêu cầu và cách kiểm tra bảo vệ dữ liệu di động, lưu trữ cục bộ và rò rỉ thông tin.
- **NIST Privacy Framework:** hướng dẫn quản trị rủi ro quyền riêng tư trong toàn bộ vòng đời xử lý dữ liệu.

Các tài liệu kỹ thuật hỗ trợ thiết kế; việc thông báo, căn cứ xử lý, lưu giữ, chia sẻ và thực hiện quyền của chủ thể dữ liệu phải được đối chiếu với **quy định pháp luật áp dụng và chính sách cụ thể của tổ chức**.
