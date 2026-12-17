# Quy định sao lưu và khôi phục cho dữ liệu nhạy cảm

Một ứng dụng ghi chú Android được xây dựng bằng **Kotlin, Jetpack Compose, ViewModel, Room và WorkManager** có thể lưu nhiều loại dữ liệu: ghi chú cá nhân, tệp đính kèm, bản nháp ngoại tuyến, tùy chọn chủ đề, token đăng nhập, khóa mã hóa và hàng đợi đồng bộ. Khi người dùng đổi điện thoại hoặc cài lại ứng dụng, họ mong được khôi phục dữ liệu quan trọng, nhưng **không muốn thông tin nhạy cảm xuất hiện ở sai tài khoản, trong một bản sao lưu không được phép hoặc trên một thiết bị chưa xác thực**.

Đây là một quyết định **chính sách dữ liệu**, không phải chỉ là bật hoặc tắt một thuộc tính trong `AndroidManifest.xml`. Một bản sao có thể được tạo bởi dịch vụ sao lưu Android, quá trình chuyển thiết bị, cơ chế đồng bộ của ứng dụng hoặc thao tác xuất file thủ công. Mỗi kênh có những rủi ro, khả năng kiểm soát và điều kiện khôi phục khác nhau.

Bài thuộc chương **DataStore và tệp** trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**, tập trung xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, tổ chức màn hình qua ViewModel/luồng dữ liệu, lưu bằng Room, hỗ trợ đồng bộ khi mất mạng qua WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play. Nội dung bài này tập trung vào **đặt quy định sao lưu và khôi phục cho từng nhóm dữ liệu**, triển khai bằng các cơ chế Android phù hợp và kiểm thử để không rò rỉ hoặc mất dữ liệu ngoài ý muốn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **backup**, **restore**, **device-to-device transfer**, **đồng bộ server** và **xuất/nhập file do người dùng chủ động thực hiện**.
2. Phân loại dữ liệu theo mức độ nhạy cảm, khả năng tái tạo và yêu cầu khôi phục.
3. Viết một **ma trận chính sách** xác định dữ liệu nào được lưu trong bản backup đám mây, bản chuyển thiết bị hoặc bản xuất mã hóa.
4. Dùng `android:dataExtractionRules` cho những phiên bản Android hỗ trợ và `android:fullBackupContent` cho cơ chế full backup đời trước.
5. Hiểu vai trò, giới hạn của `Context.noBackupFilesDir` và các file DataStore.
6. Không đưa **token đăng nhập, khóa bí mật hoặc dữ liệu riêng tư chưa được phép** vào backup tự động.
7. Giải thích lý do bản mã hóa dùng khóa **Android Keystore** có thể không giải mã được khi phục hồi sang thiết bị khác.
8. Thiết kế quy trình khôi phục **kiểm tra chủ sở hữu, định dạng, phiên bản schema và tính toàn vẹn** trước khi hiển thị dữ liệu.
9. Xác định chính sách cho **Room, outbox đồng bộ, tệp đính kèm, ghi chú chưa kịp đồng bộ và WorkManager**.
10. Lập kế hoạch kiểm thử cloud backup, chuyển thiết bị, restore sau cài lại, đổi tài khoản và các trường hợp thiếu khóa mã hóa.

## 2. Năm khái niệm không được đánh đồng

| Cơ chế | Ai khởi tạo/quản lý? | Nội dung có thể di chuyển | Đặc điểm quan trọng |
| --- | --- | --- | --- |
| **Sao lưu tự động của Android** | Hệ thống/nhà cung cấp backup trên thiết bị | Những file/miền dữ liệu được chính sách cho phép | Có giới hạn về kênh, phiên bản OS, chính sách provider và điều kiện thiết bị |
| **Chuyển dữ liệu giữa thiết bị** | Hệ thống hoặc công cụ chuyển máy | Dữ liệu app theo quy tắc chuyển thiết bị áp dụng | Không đồng nhất với cloud backup; phải cấu hình/test riêng |
| **Đồng bộ qua máy chủ ứng dụng** | Repository/API/WorkManager của app | Bản ghi người dùng được server chấp nhận | Phụ thuộc đăng nhập, quyền, revision, conflict và chính sách server |
| **Xuất bản sao lưu mã hóa thủ công** | Người dùng qua UI và Storage Access Framework | Tập dữ liệu người dùng chủ động chọn | Cần định dạng, mã hóa, mật khẩu/khóa khôi phục, kiểm tra dữ liệu trước import |
| **Khôi phục** | Android hoặc ứng dụng | Dữ liệu đã được sao lưu/đồng bộ/xuất trước đó | Phải đánh giá nguồn, khóa giải mã, phiên bản schema và account scope |

### Backup không phải sync

**Backup** thường là một ảnh chụp dữ liệu tại một thời điểm, để phục hồi sau mất thiết bị hoặc cài lại app. **Sync** truyền và hợp nhất những thay đổi giữa các bản sao dữ liệu. Một ghi chú đã đồng bộ có thể được tải lại sau đăng nhập; một bản nháp chỉ còn nằm trong Room và chưa kịp đồng bộ có thể mất nếu chính sách backup không bảo vệ nó.

### Device transfer không tự đồng nghĩa cloud backup

Một chính sách “không sao lưu lên đám mây” **không nhất thiết** đã vô hiệu hóa mọi đường chuyển dữ liệu trực tiếp giữa thiết bị. Trên các phiên bản Android hỗ trợ cấu hình riêng, phải quyết định chính sách của **từng kênh** và kiểm thử thực tế trên thiết bị/OS mục tiêu.

### Đăng nhập lại không phải phục hồi khóa Android Keystore

Sau cài lại hoặc chuyển máy, ứng dụng có thể lấy lại dữ liệu từ server sau xác thực, nhưng **không nên kỳ vọng khóa bí mật cũ trong Android Keystore được sao chép sang thiết bị mới**. Nếu chỉ có ciphertext mà không có khóa giải mã, bản backup có thể không dùng được.

## 3. Mô hình rủi ro trước khi viết quy tắc

Trước khi sửa Manifest, hãy trả lời bốn câu hỏi:

1. **Dữ liệu thuộc về ai?** Một người dùng, một tài khoản, một tổ chức hay chỉ bản cài đặt?
2. **Nếu bị tiết lộ, hậu quả là gì?** Mất riêng tư, chiếm phiên đăng nhập, rò ghi chú hoặc token?
3. **Nếu không khôi phục được, hậu quả là gì?** Mất bản nháp chưa đồng bộ, mất cài đặt giao diện hay chỉ phải đăng nhập lại?
4. **Bản backup đi qua đâu?** Dịch vụ hệ điều hành, chuyển thiết bị, máy chủ ứng dụng, file do người dùng chọn hay bộ nhớ ngoài?

Ví dụ: tùy chọn “chủ đề tối” không nhạy cảm và có thể sao lưu; **refresh token** có thể cấp lại sau đăng nhập nhưng nếu bị lộ sẽ ảnh hưởng quyền truy cập; **ghi chú cá nhân** có giá trị cao và cần phương án phục hồi, song không nên tự đưa vào backup không được đánh giá về bảo mật.

### Các mục tiêu có thể xung đột

| Mục tiêu | Nếu chỉ tối ưu một phía | Vấn đề |
| --- | --- | --- |
| Riêng tư tối đa | Loại hết mọi dữ liệu khỏi backup | Người dùng có thể mất bản nháp chưa đồng bộ khi hỏng máy |
| Khôi phục đầy đủ | Sao chép mọi file ứng dụng | Có thể sao chép token, bản mã không có khóa hoặc dữ liệu tài khoản khác |
| Đơn giản | Chỉ dựa vào `allowBackup` | Bỏ sót sự khác biệt giữa cloud, device transfer và export |
| Offline-first | Lưu note/outbox cục bộ | Nếu thiết bị mất trước sync, dữ liệu chưa có trên server |
| Tiện lợi | Restore xong tự đăng nhập | Có thể tái sử dụng thông tin xác thực không còn hợp lệ/an toàn |

**Một chính sách đúng phải nêu rõ đánh đổi.** Không có quy tắc “luôn sao lưu mọi thứ” hoặc “không bao giờ sao lưu gì” phù hợp mọi ứng dụng ghi chú.

## 4. Ma trận chính sách mẫu cho ứng dụng ghi chú

Chính sách mẫu dưới đây ưu tiên **không đưa nội dung ghi chú và thông tin xác thực vào backup tự động**. Ghi chú được khôi phục qua server sau khi xác thực, hoặc bằng **bản xuất mã hóa do người dùng chủ động tạo**. Tùy chọn giao diện ít nhạy cảm có thể tham gia backup tự động.

| Nhóm dữ liệu | Lưu ở đâu | Cloud backup tự động | Chuyển thiết bị | Đường khôi phục |
| --- | --- | --- | --- | --- |
| Chủ đề, chế độ hiển thị, sắp xếp không nhạy cảm | Preferences DataStore | **Cho phép theo allowlist** | **Cho phép theo allowlist** | Restore tự động; kiểm tra giá trị |
| Nội dung ghi chú riêng tư | Room | **Không theo chính sách mẫu** | **Không theo chính sách mẫu** | Đồng bộ server sau xác thực hoặc import bản mã hóa |
| Bản nháp/chỉnh sửa chưa đồng bộ | Room (draft/outbox) | **Không mặc định** | **Không mặc định** | Cảnh báo rủi ro; có cơ chế xuất mã hóa/khôi phục theo yêu cầu |
| Hàng đợi lệnh đồng bộ/outbox | Room | **Không theo chính sách mẫu** | **Không theo chính sách mẫu** | Tái tạo từ nguồn dữ liệu có quyền sở hữu, hoặc import toàn vẹn theo quy trình riêng |
| File đính kèm riêng tư | Thư mục nội bộ/app-owned | **Không** | **Không** | Server hoặc bản xuất mã hóa có lựa chọn |
| Access/refresh token | Kho bí mật cục bộ | **Không** | **Không** | Đăng nhập/xác thực lại |
| Khóa bí mật Android Keystore | Android Keystore | **Không dựa vào việc di chuyển khóa** | **Không dựa vào việc di chuyển khóa** | Tạo khóa mới, hoặc dùng recovery design riêng |
| Installation ID, push token | Bộ nhớ cục bộ | **Không** | **Không** | Sinh/đăng ký lại |
| Cache, ảnh tạm | `cacheDir` hoặc kho cache | **Không** | **Không** | Tải/tạo lại |
| Log chẩn đoán có thể chứa PII | Kho log có retention | **Không** | **Không** | Không tự phục hồi |
| Tài liệu người dùng xuất riêng | URI qua SAF | **Ngoài chính sách backup file của app** | Theo nơi người dùng lưu | Người dùng chọn file và nhập khóa/secret để giải mã |

**Đây là chính sách minh họa**, không phải yêu cầu của Android áp cho mọi ứng dụng. Một sản phẩm có yêu cầu backup ghi chú cục bộ cần thiết kế, đánh giá và kiểm thử phương án khác, ví dụ **backup mã hóa có khóa khôi phục độc lập với Android Keystore**.

### Ghi rõ thông điệp cho người dùng

Nếu app lựa chọn không backup dữ liệu riêng tư tự động, hãy nói rõ trong phần cài đặt:

> Ghi chú chưa đồng bộ chỉ nằm trên thiết bị. Nếu mất hoặc đặt lại điện thoại trước khi đồng bộ, dữ liệu này có thể không khôi phục được. Bạn có thể xuất một bản sao mã hóa theo chính sách của ứng dụng.

Không dùng thông báo “Dữ liệu của bạn đã an toàn” khi mới chỉ lưu vào Room và chưa có bản backup/server copy thực sự.

## 5. Android có những phạm vi backup nào?

Các dữ liệu ứng dụng thường tồn tại ở nhiều khu vực:

- `filesDir`: file nội bộ của ứng dụng.
- `cacheDir`: dữ liệu cache, không nên xem là bản sao phục hồi.
- `noBackupFilesDir`: vùng nội bộ dành cho dữ liệu không được tự động đưa vào cơ chế Auto Backup.
- `databases/`: các file SQLite/Room.
- `shared_prefs/`: SharedPreferences.
- `files/datastore/`: nơi Preferences DataStore thường đặt file với delegate mặc định.
- `getExternalFilesDir(...)`: vùng lưu trữ ngoài **riêng của ứng dụng**, có chính sách khác và không nên tự xem là nơi bí mật.
- URI qua **Storage Access Framework (SAF)**: người dùng chọn nơi lưu tài liệu; không còn đơn giản là “file riêng của app”.

Không phải mọi thư mục đều được sao lưu theo mọi Android version, transport và quota. **Đừng dựa vào khả năng backup mặc định** mà không viết rõ chính sách và test theo cấu hình sản phẩm.

### DataStore không phải kho bí mật mặc định

Preferences DataStore hoặc Proto DataStore chủ yếu cung cấp lưu trữ bất đồng bộ, nhất quán và có Flow để quan sát. **Chúng không tự mã hóa giá trị** chỉ vì dùng thư viện DataStore.

Nếu ghi một refresh token vào DataStore mặc định, token có thể nằm trong một file dữ liệu nội bộ được chọn vào backup nếu không có quy tắc loại trừ. Ngay cả khi không backup, **độ nhạy cảm của token vẫn cần chính sách lưu trữ/crypto riêng**.

## 6. Hai bộ quy tắc XML cần hiểu

Với app nhắm các phiên bản Android khác nhau, hai cấu hình thường xuất hiện:

1. **`android:fullBackupContent`**: đường dẫn tới file XML dùng cho hệ quy tắc full backup ở các phiên bản Android cũ hỗ trợ Auto Backup.
2. **`android:dataExtractionRules`**: đường dẫn tới file XML mô tả các quy tắc **cloud-backup** và **device-transfer** trên Android 12 (API 31) trở lên trong những môi trường hỗ trợ.

Khi triển khai, hãy cấu hình **cả hai** nếu ứng dụng vẫn chạy trên các dải phiên bản tương ứng. Đừng nghĩ rằng file `data_extraction_rules.xml` tự động điều khiển hành vi full-backup trên mọi thiết bị đời cũ.

### Phân biệt cấu hình với chính sách pháp lý

XML chỉ quyết định **file nào thuộc phạm vi mà nền tảng Android có thể trích xuất** theo kênh tương ứng. Nó không tự thay thế thông báo riêng tư, đồng ý của người dùng, yêu cầu lưu trữ của tổ chức hay hợp đồng với nhà cung cấp backup.

## 7. Thiết kế allowlist: chỉ cho phép một file DataStore ít nhạy cảm

Giả sử ứng dụng có Preferences DataStore tên `ui_settings`, chỉ lưu theme và cách sắp xếp. Với delegate:

```kotlin
import android.content.Context
import androidx.datastore.preferences.preferencesDataStore

val Context.uiSettingsDataStore by preferencesDataStore(
    name = "ui_settings"
)
```

Trong một cấu hình AndroidX DataStore phổ biến, file được tạo dưới thư mục nội bộ:

```text
files/datastore/ui_settings.preferences_pb
```

**Phải xác minh đường dẫn thực của phiên bản DataStore/cấu hình app**. Nếu app tự tạo DataStore bằng factory với `produceFile` khác, hoặc đã đặt file ở nơi khác, quy tắc backup phải đổi theo đường dẫn thực.

Ta chọn **chỉ file này** cho backup tự động. Các file ghi chú, bí mật và cache không được phép theo chính sách mẫu.

### `AndroidManifest.xml`

```xml
<application
    android:allowBackup="true"
    android:fullBackupContent="@xml/backup_rules"
    android:dataExtractionRules="@xml/data_extraction_rules"
    ... >
    <!-- Các thành phần ứng dụng -->
</application>
```

Dấu `...` chỉ là placeholder minh họa các thuộc tính đã có của `<application>`; **không dán nguyên dấu ba chấm vào XML production**. Giữ các khai báo Activity/Service/Provider cũ của dự án.

### Vì sao vẫn để `allowBackup="true"`?

Vì chính sách ví dụ muốn backup **một file UI settings đã cho phép**. `allowBackup` không có nghĩa “backup toàn bộ” nếu app cung cấp quy tắc include/exclude phù hợp cho nền tảng.

Nếu sản phẩm muốn **không có cloud backup tự động**, có thể chọn chính sách khác, bao gồm thay đổi `allowBackup` và điều chỉnh rule theo từng API/transport. Nhưng trên một số thiết bị/phiên bản Android, hành vi **device-to-device transfer** không nhất thiết bị điều khiển hoàn toàn bởi `allowBackup="false"`. Vì vậy, đừng lấy một flag làm bằng chứng đã loại trừ **mọi** đường chuyển dữ liệu.

## 8. Cấu hình Android 12+: `data_extraction_rules.xml`

Tạo file tài nguyên `res/xml/data_extraction_rules.xml` với hai nhóm tách biệt:

```xml
<?xml version="1.0" encoding="utf-8"?>
<data-extraction-rules>
    <cloud-backup>
        <!-- Chỉ file tùy chọn giao diện ít nhạy cảm. -->
        <include
            domain="file"
            path="datastore/ui_settings.preferences_pb" />
    </cloud-backup>

    <device-transfer>
        <!-- Cùng allowlist cho việc chuyển thiết bị. -->
        <include
            domain="file"
            path="datastore/ui_settings.preferences_pb" />
    </device-transfer>
</data-extraction-rules>
```

### Tại sao chia `cloud-backup` và `device-transfer`?

Hai kênh có thể có **chính sách khác nhau**. Một ứng dụng có thể cho phép chuyển một số dữ liệu giữa các thiết bị do người dùng kiểm soát nhưng không muốn đưa chúng lên dịch vụ cloud. Hoặc ngược lại, chỉ cho phép sao lưu dữ liệu tùy chọn đơn giản ở cả hai.

Trong ví dụ, cả hai kênh chỉ được phép lấy file `ui_settings.preferences_pb`. Không có `<include>` cho database Room hoặc file token. **Chính sách allowlist** giúp hạn chế rủi ro một bảng/tệp mới được thêm sau này vô tình nằm trong backup.

### Đừng nhầm `domain="file"` với đường dẫn tuyệt đối

`path="datastore/ui_settings.preferences_pb"` được hiểu **tương đối với vùng file nội bộ tương ứng của app**, không phải đường dẫn tuyệt đối như `/data/user/0/...`. Đừng hard-code package name, user ID hoặc đường dẫn riêng của emulator.

### Có nên dùng `<exclude>`?

Có thể, nhất là khi cần **ghi rõ ngoại lệ** trong một chính sách cho phép nhiều nguồn dữ liệu. Tuy nhiên, nếu mục tiêu là **chỉ cho một file**, allowlist hẹp thường dễ kiểm tra hơn một block tổng quát có hàng chục exclude. Dù chọn cách nào, phải test rằng khi thêm file nhạy cảm mới, file đó **không được trích xuất**.

**Lưu ý phiên bản:** cấu trúc `data-extraction-rules` và các kênh được Android hỗ trợ có thể tiếp tục phát triển. Khi nhắm các API mới, rà soát tài liệu nền tảng và chính sách chuyển dữ liệu của OS/OEM; không mặc định một ví dụ XML mãi bao phủ mọi transport.

## 9. Cấu hình cho Auto Backup trên các phiên bản cũ

Với đường cấu hình `fullBackupContent`, tài nguyên `res/xml/backup_rules.xml` có thể là:

```xml
<?xml version="1.0" encoding="utf-8"?>
<full-backup-content>
    <include
        domain="file"
        path="datastore/ui_settings.preferences_pb" />
</full-backup-content>
```

Điều này thể hiện chính sách cho phép **file UI settings đã chỉ định**, thay vì lấy mọi file nội bộ của app. Khi dự án hỗ trợ nhiều API, cần kiểm thử thực tế bản rule tương ứng với từng dải thiết bị.

### Hai điều phải nhớ

1. Cấu hình backup Android **không định nghĩa cơ chế khôi phục từ server ứng dụng**. Room có thể vẫn trống sau cài lại và app cần đăng nhập để tải dữ liệu.
2. **Manifest merge** có thể bị ảnh hưởng bởi thư viện hoặc cấu hình build. Trước phát hành, kiểm tra **Merged Manifest** để xác nhận thuộc tính cuối cùng thực sự trỏ đến đúng file XML của app.

Không để một build flavor production vô tình dùng quy tắc debug cho phép cả database hoặc log.

## 10. Chọn chính sách “không backup tự động” khi cần

Có những ứng dụng xử lý dữ liệu mà yêu cầu sản phẩm là **không đưa bất kỳ dữ liệu app nào vào backup hệ thống**. Khi đó cần:

- Xác định và cấu hình `allowBackup` phù hợp cho cloud backup.
- Cấu hình riêng **data extraction/device transfer** trên những phiên bản Android hỗ trợ.
- Kiểm tra cách OS/OEM áp dụng chính sách trong thực tế.
- Không nhầm việc loại trừ Android backup với **tắt đồng bộ server** hoặc **ngăn người dùng xuất dữ liệu theo chức năng app**.
- Đánh giá những dữ liệu được lưu ngoài sandbox của app thông qua SAF, vì chúng có vòng đời và backup policy của vị trí được chọn, không đơn thuần theo manifest của app.

**Không tuyên bố “đặt `allowBackup=false` nên tuyệt đối không có dữ liệu được chuyển dưới bất cứ hình thức nào.”** Câu đó quá rộng và có thể sai với các cơ chế chuyển thiết bị, ứng dụng quản lý máy hoặc thao tác xuất dữ liệu khác.

### Nếu thay đổi chính sách giữa các phiên bản?

Kiểm tra quá trình nâng cấp từ bản app cũ: dữ liệu trước đây có thể đã từng được sao lưu dưới chính sách cũ. Cập nhật rule mới **không tự xóa tất cả bản backup lịch sử** trong mọi dịch vụ. Quyền kiểm soát bản backup lịch sử phụ thuộc nhà cung cấp/OS và chính sách lưu giữ tương ứng.

## 11. `noBackupFilesDir`: không backup, nhưng chưa phải mã hóa

Android cung cấp `Context.noBackupFilesDir` cho các file nội bộ không nên nằm trong Auto Backup. Có thể dùng nó cho:

- Installation marker và định danh cài đặt chỉ có ý nghĩa trên thiết bị hiện tại.
- Metadata nhạy cảm không thể phục hồi an toàn trên thiết bị khác.
- Những file chứa vật liệu mã hóa gắn với khóa Keystore của bản cài đặt.
- Dữ liệu tạm có ý nghĩa cục bộ nhưng không phải cache thông thường.

Ví dụ:

```kotlin
import android.content.Context
import java.io.File

class InstallationMarkerStore(
    private val context: Context
) {
    private val marker: File
        get() = File(
            context.noBackupFilesDir,
            "installation.marker"
        )

    fun exists(): Boolean = marker.exists()

    fun createIfMissing() {
        if (!marker.exists()) {
            marker.writeText("local-installation")
        }
    }
}
```

Mẫu chỉ minh họa đường lưu file; marker **không phải bằng chứng bảo mật tuyệt đối** về thiết bị hay chủ sở hữu. Không dựa vào một marker dễ tạo lại để cho phép giải mã, tự đăng nhập hoặc truy cập dữ liệu tài khoản khác.

### Ba giới hạn quan trọng

- `noBackupFilesDir` **không mã hóa** nội dung; file vẫn cần cơ chế bảo vệ phù hợp nếu chứa secret.
- Loại trừ khỏi Auto Backup không có nghĩa file **không thể xuất** bởi code ứng dụng hoặc công cụ quản lý có đủ quyền.
- Nếu ứng dụng bị gỡ/xóa dữ liệu, file trong `noBackupFilesDir` có thể mất cùng dữ liệu app. Vì vậy **không đặt bản duy nhất của một secret cần khôi phục** ở đây nếu không có quy trình recovery rõ ràng.

## 12. DataStore nằm ở đâu trong chính sách?

DataStore có thể chứa rất nhiều loại dữ liệu. **Tên thư viện không quyết định mức độ nhạy cảm**; phải phân loại **theo trường dữ liệu**.

| Trường mẫu | Độ nhạy cảm | Backup tự động theo chính sách bài |
| --- | --- | --- |
| `themeMode` | Thấp | Có thể cho phép |
| `sortOrder` | Thấp | Có thể cho phép |
| `fontScalePreference` | Thấp | Có thể cho phép |
| `lastSelectedNoteId` | Có thể tiết lộ hành vi | Cân nhắc; mặc định không nếu liên quan tài khoản |
| `accountId` hiện tại | Liên quan danh tính | Không phục hồi vô điều kiện |
| `accessToken` | Secret xác thực | Không |
| `refreshToken` | Secret có quyền truy cập cao | Không |
| `encryptedMasterKeyMaterial` | Rất nhạy cảm | Không lưu/backup tùy tiện |
| `pendingNoteContent` | Nội dung riêng tư | Không theo allowlist mẫu |

### Tách DataStore theo trách nhiệm

Không nên đặt cả theme và refresh token vào **cùng một file `settings.preferences_pb`** rồi allowlist file đó để giữ theme sau khôi phục. Quy tắc backup làm việc trên **file/đường dẫn**, không thể tự suy luận rằng khóa `themeMode` được phép còn khóa `refreshToken` thì không.

Một cách bố trí:

```text
files/datastore/
└── ui_settings.preferences_pb
    ├── themeMode
    └── sortOrder

no_backup/
└── auth_local.preferences_pb
    └── metadata phiên cục bộ không được backup
       (nếu chứa secret phải có bảo vệ bổ sung)

databases/
└── notes.db
    └── ghi chú/outbox không backup tự động
```

Tên thư mục `no_backup` trong sơ đồ chỉ mang ý nghĩa vùng `context.noBackupFilesDir`; đường dẫn tuyệt đối có thể khác theo thiết bị/OS.

## 13. Tạo DataStore trong noBackupFilesDir khi cần

Nếu một nhóm preference không nên được sao lưu tự động, có thể tạo một DataStore với `produceFile` tùy chỉnh. Ví dụ **không lưu token thô**:

```kotlin
import android.content.Context
import androidx.datastore.preferences.core.PreferenceDataStoreFactory
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import java.io.File

fun createLocalOnlyDataStore(
    appContext: Context
): DataStore<Preferences> =
    PreferenceDataStoreFactory.create(
        produceFile = {
            File(
                appContext.noBackupFilesDir,
                "local_metadata.preferences_pb"
            )
        }
    )
```

**Điểm cần nắm:**

- `produceFile` đặt file trong vùng no-backup, phù hợp chính sách không tự chuyển file này.
- **Chỉ tạo và chia sẻ một instance DataStore hoạt động cho cùng một file trong một process** theo quy định thư viện, không gọi factory lại mỗi lần màn hình Compose recomposition hoặc mỗi request.
- Đường dẫn dùng `.preferences_pb` là định dạng phù hợp cho Preferences DataStore.
- `noBackupFilesDir` vẫn **không đồng nghĩa dữ liệu đã được mã hóa**.

Nếu cần lưu credential thực sự, xem chính sách phiên/credential storage và mã hóa phù hợp. Không sử dụng ví dụ DataStore local-only để biện minh cho việc ghi refresh token dạng plaintext khi threat model yêu cầu bí mật tại chỗ.

### Khi có nhiều process?

Một số dự án có service chạy process riêng. DataStore có yêu cầu cấu hình liên quan đến truy cập đa tiến trình; không dùng nhiều singleton DataStore độc lập cùng ghi một file bằng cấu hình không tương thích. Phần này thuộc thiết kế DataStore chuyên sâu; backup policy không giải quyết xung đột ghi đa process.

## 14. Android Keystore và bẫy restore ciphertext

Giả sử app dùng một khóa AES được tạo trong **Android Keystore** để mã hóa nội dung ghi chú hoặc token local.

```mermaid
flowchart TD
    A["Thiết bị A: Khóa K trong Android Keystore"] --> B["Mã hóa dữ liệu thành ciphertext C"]
    B --> C["Một bản backup chỉ chứa C"]
    C --> D["Restore ciphertext C trên thiết bị B"]
    D --> E{"Có khóa K tương thích?"}
    E -- "Không" --> F["Không giải mã được; cần recovery theo thiết kế"]
    E -- "Có cơ chế recovery riêng" --> G["Xác thực / giải mã / nhập lại dữ liệu"]
```

Khóa được tạo với Android Keystore thường được thiết kế **không thể xuất nguyên liệu khóa** như một file bình thường. Các khóa có thể gắn với chính sách phần cứng, xác thực người dùng hoặc bản cài đặt.

Nếu sao lưu **ciphertext** nhưng không có khóa để giải mã sau restore, ứng dụng có thể gặp lỗi giải mã. **Không bao giờ “sửa” lỗi đó bằng cách tắt mã hóa hoặc tự động cấp quyền xem plaintext không xác thực.**

### Có những chiến lược nào?

1. **Dữ liệu có thể tải lại từ server:** loại ciphertext khỏi backup tự động; sau đăng nhập lại, cấp/khôi phục khóa theo kiến trúc được thiết kế và tải dữ liệu.
2. **Dữ liệu chỉ tồn tại trên thiết bị:** nếu người dùng cần chuyển máy, triển khai **bản xuất được mã hóa với khóa khôi phục độc lập** (ví dụ secret do người dùng nắm giữ, được dẫn xuất bằng KDF đáng tin).
3. **Dữ liệu end-to-end encrypted:** xây dựng hệ quản lý khóa và recovery key có mô hình đe dọa rõ ràng, không chỉ backup file ciphertext của Keystore.
4. **Dữ liệu không cần phục hồi:** lưu trong noBackup và tái tạo khi cài lại.

### Đừng nhầm “khôi phục dữ liệu” với “khôi phục quyền truy cập”

Một bản backup có thể chứa lại ciphertext và database, nhưng **quyền giải mã** vẫn phải được chứng minh qua khóa phù hợp. Ngược lại, có quyền đăng nhập tài khoản chưa chắc có thể giải mã ghi chú end-to-end encrypted nếu server không giữ khóa giải mã.

## 15. Đừng tự tạo khóa mới khi decrypt lỗi rồi xóa dữ liệu cũ

Một anti-pattern:

```kotlin
fun decryptOrReset(file: File): ByteArray {
    return try {
        decryptWithLocalKey(file.readBytes())
    } catch (error: Exception) {
        createNewEncryptionKey()
        file.delete()
        byteArrayOf()
    }
}
```

Đoạn này **sai về chính sách dữ liệu** vì bất kỳ lỗi nào — khóa không tồn tại, mật mã bị lỗi, dữ liệu bị hỏng, người dùng vừa restore — cũng khiến ứng dụng xóa file và trả về dữ liệu rỗng, che mất cơ hội recovery hợp lệ.

### Hướng xử lý đúng

- Xác định chính xác trạng thái: **thiếu khóa**, **xác thực người dùng chưa đủ**, **payload hỏng**, **format không hỗ trợ** hay **lỗi hệ thống tạm thời**.
- Không tự báo “đã restore thành công” khi chưa thể đọc dữ liệu.
- Giữ dữ liệu/backup chưa giải mã nếu chính sách cho phép xử lý recovery sau đó.
- Nếu không có cơ chế phục hồi khóa, thông báo minh bạch về giới hạn; không ghi đè dữ liệu chưa giải mã.
- Chỉ xóa theo quyết định người dùng hoặc quy trình retention/cleanup đã được xác định.

### Ví dụ chỉ kiểm tra sự tồn tại của key

```kotlin
import java.security.KeyStore

fun hasLocalKey(alias: String): Boolean {
    val keyStore = KeyStore.getInstance(
        "AndroidKeyStore"
    )
    keyStore.load(null)
    return keyStore.containsAlias(alias)
}
```

**Không dùng `containsAlias` làm bằng chứng khóa chắc chắn dùng được.** Một khóa có thể tồn tại nhưng bị invalidated hoặc yêu cầu xác thực; thao tác giải mã thực tế vẫn có thể thất bại theo tình huống.

## 16. Bảo vệ dữ liệu Room: cache và dữ liệu gốc khác nhau

Room thường chứa nhiều bảng có chính sách khác nhau:

- `notes`: nội dung người dùng.
- `drafts`: bản nháp chưa đồng bộ.
- `outbox_commands`: thao tác phải gửi sau khi online.
- `attachments`: metadata hoặc đường dẫn tệp.
- `sync_state`: revision, server cursor, thời điểm đồng bộ.
- `search_cache`: dữ liệu có thể xây lại.

Nếu backup **nguyên file database Room**, bạn có thể vô tình mang theo những dữ liệu không cùng chính sách, kể cả bản nháp nhạy cảm và lệnh chưa xử lý.

### Chính sách mẫu

Không đưa file `notes.db` vào backup tự động. Sau khi cài lại:

1. Người dùng đăng nhập và được xác thực lại.
2. Repository tải các ghi chú đã được server chấp nhận về Room.
3. ViewModel quan sát Room qua Flow và cập nhật Compose UI.
4. WorkManager được lên lịch đồng bộ khi có công việc hợp lệ.
5. Các bản nháp **chỉ từng tồn tại cục bộ** có thể không phục hồi được nếu người dùng không có bản xuất mã hóa.

Đây là **đánh đổi về độ bền dữ liệu**: tránh sao chép nội dung riêng tư qua kênh chưa được đánh giá, nhưng cần UX cảnh báo rõ về dữ liệu chưa đồng bộ.

### Nếu sản phẩm bắt buộc backup Room?

Hãy thiết kế riêng:

- **Dữ liệu nào** được đưa vào (không nhất thiết toàn bộ file database).
- **Mã hóa** trước khi ra khỏi vùng riêng tư và cơ chế recovery key.
- **Schema version**, account ownership, referential integrity và import conflicts.
- Sự nhất quán của **database snapshot**, đặc biệt khi SQLite đang dùng WAL.
- Xử lý outbox và trạng thái đồng bộ sau khôi phục.
- Kiểm thử nâng cấp qua nhiều phiên bản app.

**Không copy trực tiếp file `notes.db` khi database đang mở rồi xem là một snapshot nhất quán**. SQLite có thể còn thay đổi trong write-ahead log hoặc giao dịch; nếu cần database-level snapshot, dùng cơ chế backup/transaction/quiescence phù hợp với SQLite và Room, hoặc xuất dữ liệu logic nhất quán qua transaction.

## 17. Transactional outbox và sao lưu

Trong ứng dụng offline-first, một thao tác “Lưu ghi chú” có thể ghi:

```text
Room transaction:
  NoteEntity (account A, note n-42, revision 3)
  OutboxCommand (account A, UPSERT n-42 rev 3)
```

Hai row phải được commit cùng nhau. Khi phục hồi, không được tạo trạng thái:

- Có ghi chú revision mới nhưng **thiếu lệnh đồng bộ** tương ứng.
- Có lệnh chờ nhưng **thiếu ghi chú/snapshot** cần gửi.
- Lệnh của account A bị xử lý bằng token B.
- Revision cũ được ACK rồi gắn trạng thái “SYNCED” cho revision mới.

### Chính sách an toàn

Nếu **không backup Room/outbox** như trong bài, sau reinstall chỉ khôi phục ghi chú đã có trên server. Những lệnh chưa gửi không tồn tại trên server và không thể tự suy ra chắc chắn từ một bản cache vắng mặt.

Nếu có **bản xuất mã hóa** bao gồm dữ liệu offline chưa sync:

1. Xuất note và outbox **từ một snapshot nhất quán**.
2. Ghi kèm account ID và revision.
3. Sau restore, **không tự động gửi** tất cả outbox trước khi xác minh account và trạng thái server.
4. Dùng command ID/idempotency key ổn định nếu retry thao tác đã có thể được server xử lý.
5. Có bước đối chiếu để không nhân đôi ghi chú hoặc ghi đè bản mới trên server.
6. Dùng transaction Room để nhập dữ liệu và outbox đúng quan hệ.

**Backup một outbox không có nghĩa được phát lại nó một cách mù quáng.** Lệnh có thể đã được server xử lý trước thời điểm restore nhưng client chưa kịp nhận ACK.

## 18. WorkManager không phải hệ thống backup

`WorkManager` quản lý **tác vụ cần chạy trong nền**, không phải kho lưu dữ liệu gốc.

Khi khôi phục app:

- Đừng kỳ vọng mọi work request của bản cài đặt cũ được giữ nguyên như một kế hoạch có thể thực thi trên máy mới.
- Không copy riêng database nội bộ của WorkManager để “phục hồi tác vụ”.
- Tái tạo lịch đồng bộ từ **trạng thái nghiệp vụ** được phép phục hồi, ví dụ outbox trong Room hoặc server cursor.
- Áp dụng `ExistingWorkPolicy` và unique work để tránh enqueue hàng loạt trùng nhau, nhưng vẫn cần xử lý race lúc Worker gần hoàn tất.
- Một Worker chỉ được xử lý note/command trong account mà phiên xác thực hiện tại có quyền.

### Ví dụ scheduler khôi phục sau xác thực

```kotlin
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

class NotesSyncScheduler(
    private val manager: WorkManager
) {
    fun scheduleForAuthenticatedAccount() {
        val work = OneTimeWorkRequestBuilder<NotesSyncWorker>()
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(
                        NetworkType.CONNECTED
                    )
                    .build()
            )
            .build()

        manager.enqueueUniqueWork(
            "notes-sync",
            ExistingWorkPolicy.KEEP,
            work
        )
    }
}
```

`NotesSyncWorker` là một Worker **do ứng dụng triển khai**, không phải lớp có sẵn. Trong app nhiều tài khoản, phải thiết kế unique work/account scope và credential mapping thích hợp. Mã chỉ minh họa việc **lên lịch sau khi đã có phiên xác thực hợp lệ**, không gửi nội dung ghi chú trước khi kiểm tra account.

## 19. Khôi phục sau cài lại là một trạng thái nghiệp vụ

Không nên giả định rằng khi `Application.onCreate` chạy, dữ liệu nội bộ chắc chắn là “mới hoàn toàn” hoặc “đã restore chính xác”.

Có thể xảy ra:

- Cài mới không có dữ liệu.
- Cài mới và hệ thống đã restore các file đủ điều kiện.
- Nâng cấp app giữ database cũ mà không qua backup.
- Người dùng restore từ một bản xuất thủ công.
- Người dùng đổi tài khoản sau khi app đã có cache.
- Restore file UI settings từ một bản app cũ với giá trị không còn hợp lệ.
- File ciphertext được restore nhưng key Keystore không tồn tại.

### Trạng thái đề xuất

```kotlin
sealed interface RestoreGate {
    data object ReadyWithoutPrivateData : RestoreGate
    data object NeedsAuthentication : RestoreGate
    data object NeedsKeyRecovery : RestoreGate
    data object NeedsSchemaMigration : RestoreGate

    data class NeedsOwnershipReview(
        val accountHint: String?
    ) : RestoreGate

    data class Unrecoverable(
        val reasonCode: String
    ) : RestoreGate
}
```

Đây là **model minh họa** cho các quyết định trước khi hiển thị nội dung riêng tư. Không phải mọi app phải có đủ tất cả nhánh.

### Quy trình an toàn

```mermaid
flowchart TD
    A["App khởi chạy sau cài mới/restore"] --> B["Đọc metadata không nhạy cảm"]
    B --> C["Kiểm tra định dạng/schema và dữ liệu tồn tại"]
    C --> D{"Có dữ liệu riêng tư cần mở?"}
    D -- "Không" --> E["Cho phép UI cài đặt/giao diện cơ bản"]
    D -- "Có" --> F{"Phiên xác thực và account hợp lệ?"}
    F -- "Không" --> G["Yêu cầu đăng nhập/claim"]
    F -- "Có" --> H{"Khóa giải mã hợp lệ?"}
    H -- "Không" --> I["Quy trình recovery hoặc thông báo không thể giải mã"]
    H -- "Có" --> J["Xác minh ownership, integrity, version"]
    J --> K{"Đã an toàn?"}
    K -- "Có" --> L["Mở ghi chú và lập lịch sync"]
    K -- "Không" --> M["Cách ly, không render dữ liệu"]
```

**Không phục hồi token rồi tự hiển thị ngay dữ liệu cũ** mà bỏ qua tính hợp lệ của phiên và quyền sở hữu. Thông tin đăng nhập phải được cấp/kiểm tra lại theo mô hình của sản phẩm.

## 20. Account scope khi restore: chặn lộ ghi chú của người khác

Giả sử thiết bị cũ lưu ghi chú của tài khoản A. Người dùng chuyển máy, cài lại app và đăng nhập B.

Nếu một bản restore chứa Room database cũ, app không được:

- Hiển thị note A trong danh sách B.
- Tự claim tất cả note vào B.
- Gửi outbox A với token B.
- Dùng route `notes/n-42` rồi tra note theo ID đơn mà không xét tài khoản.
- Gắn metadata account trong file backup thành “bằng chứng chủ sở hữu”.

### Quy tắc truy cập

Mọi truy vấn riêng tư phải được scope theo account đã xác thực:

```kotlin
@Dao
interface NoteDao {
    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND noteId = :noteId
        LIMIT 1
        """
    )
    suspend fun findNote(
        accountId: String,
        noteId: String
    ): NoteEntity?
}
```

Đoạn giả định `NoteEntity` có hai cột `accountId` và `noteId`. Khi import/restore, accountId lấy từ archive **chỉ là dữ liệu cần xác minh**, không phải quyền truy cập; backend/ứng dụng vẫn phải kiểm tra người dùng có quyền vào tài khoản đó.

### Phân biệt restore và claim dữ liệu

Nếu bản ghi cũ chưa có chủ sở hữu đáng tin, cho vào vùng **quarantine/unassigned** thay vì tự gán cho account hiện đăng nhập. Quy trình claim phải có điều kiện xác minh rõ, xử lý collision và cập nhật bảng con/outbox trong transaction.

## 21. Bản sao lưu do người dùng chủ động xuất: yêu cầu tối thiểu

Khi dữ liệu chỉ tồn tại trên thiết bị và người dùng muốn tự giữ một bản dự phòng, ứng dụng có thể cung cấp **Xuất bản sao mã hóa**.

Một quy trình đúng cần quan tâm đến:

1. **Phạm vi:** người dùng chọn account và loại dữ liệu được phép xuất.
2. **Xác thực:** xác nhận quyền xuất, có thể yêu cầu xác thực gần đây đối với dữ liệu nhạy cảm.
3. **Định dạng có version:** để app mới biết cách đọc.
4. **Mã hóa có xác thực (AEAD):** để bảo mật và phát hiện file bị sửa đổi.
5. **Nguồn khóa có thể khôi phục:** không chỉ dựa vào Keystore trên thiết bị cũ.
6. **KDF đáng tin:** nếu dùng passphrase, dùng salt ngẫu nhiên và tham số phù hợp theo thư viện đã thẩm định.
7. **Không ghi plaintext ra file chung:** mã hóa trước khi dữ liệu ra khỏi vùng riêng tư.
8. **Bộ nhớ và kích thước:** không đọc toàn bộ attachment hàng gigabyte vào RAM.
9. **Import staging:** xác minh file hoàn chỉnh trước khi merge vào Room.
10. **Xung đột:** không tự overwrite note cùng ID/revision.
11. **Thông báo người dùng:** nói rõ không thể khôi phục nếu quên passphrase/recovery key theo thiết kế.
12. **Kiểm thử:** sai mật khẩu, file bị sửa, file quá lớn, file cũ/mới và bộ nhớ không đủ.

### Định dạng khái niệm

```text
MAGIC
FORMAT_VERSION
KDF_ID + KDF_PARAMETERS
RANDOM_SALT
ENCRYPTION_ALGORITHM
NONCE / STREAM METADATA
AUTHENTICATED_CIPHERTEXT
INTEGRITY_TAG
```

Các trường định dạng quan trọng phải được xác thực bằng cấu trúc AEAD/AAD hoặc cơ chế toàn vẹn được thiết kế đầy đủ, để kẻ tấn công không thể sửa version/KDF parameters hoặc account metadata mà app vẫn tin tưởng.

**Không tự sáng tạo giao thức mật mã sản xuất từ vài dòng ví dụ.** Hãy dùng thư viện/thiết kế đã được đánh giá, quản lý nonce đúng, có cơ chế versioning và kiểm thử liên phiên bản. Nếu không có năng lực quản lý khóa recovery, giải pháp server sync sau xác thực có thể phù hợp hơn xuất dữ liệu nhạy cảm tự quản.

## 22. SAF: người dùng chọn nơi lưu file, không ghi thẳng vào thư mục chung

Trên Android hiện đại, **Storage Access Framework** cho phép người dùng chọn vị trí lưu. Với Compose, có thể dùng launcher tạo tài liệu:

```kotlin
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun ExportEncryptedNotesButton(
    onDestinationSelected: (android.net.Uri) -> Unit
) {
    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.CreateDocument(
            "application/octet-stream"
        )
    ) { uri ->
        if (uri != null) {
            onDestinationSelected(uri)
        }
    }

    Button(
        onClick = {
            launcher.launch("notes-backup.enc")
        }
    ) {
        Text("Xuất bản sao mã hóa")
    }
}
```

Launcher trả về một URI khi người dùng đã chọn nơi lưu. **URI không tự mang nội dung mã hóa**; app phải ghi ra bằng `ContentResolver` theo kiến trúc archive/export đã thiết kế.

### Contract tách phần mật mã

```kotlin
interface EncryptedNotesArchiveWriter {
    suspend fun writeEncryptedArchive(
        accountId: String,
        destination: java.io.OutputStream
    )
}
```

Giả định service đã xác thực account, tạo snapshot Room nhất quán, mã hóa theo định dạng đã được thiết kế và chỉ ghi ciphertext ra output.

### Ghi qua ContentResolver

```kotlin
import android.content.ContentResolver
import android.net.Uri
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.IOException

suspend fun exportArchive(
    resolver: ContentResolver,
    uri: Uri,
    accountId: String,
    writer: EncryptedNotesArchiveWriter
) = withContext(Dispatchers.IO) {
    val stream = resolver.openOutputStream(uri, "w")
        ?: throw IOException(
            "Không mở được vị trí xuất file"
        )

    stream.use { output ->
        writer.writeEncryptedArchive(
            accountId = accountId,
            destination = output
        )
    }
}
```

**Đoạn code chỉ minh họa I/O và tách trách nhiệm.** Một triển khai sản xuất cần xử lý hủy, tiến độ, URI provider không hỗ trợ các mode mong muốn, file xuất dở, quota, quyền truy cập, xác nhận dữ liệu mã hóa hoàn chỉnh và cách thông báo thất bại.

### Rủi ro file dở

Nếu quá trình xuất bị hủy giữa chừng, một tài liệu chưa hoàn tất có thể còn tồn tại ở nơi người dùng đã chọn. Import phải kiểm tra **format + authentication tag + đủ dữ liệu** trước khi cho phép khôi phục. Không coi “file có tên `.enc`” là bằng chứng đã mã hóa đầy đủ.

### Không bao giờ đặt plaintext backup vào khu vực công cộng

Không tạo một file JSON chứa toàn bộ ghi chú trong thư mục Downloads rồi mới “mã hóa sau”. Khoảng thời gian plaintext tồn tại có thể đủ tạo bản sao ngoài kiểm soát, và việc xóa sau đó không bảo đảm mọi bản cache/sync của provider đã biến mất.

## 23. Nhập bản sao mã hóa: validate trước khi commit

Import là luồng ngược của export nhưng **không được là phép ghi đè mù**.

### Các bước kiểm tra

1. Người dùng chọn file qua SAF `OpenDocument`.
2. App đọc header, kiểm tra magic và **format version** được hỗ trợ.
3. Kiểm tra giới hạn kích thước và cấu trúc; tránh giải nén/parse payload không giới hạn.
4. Yêu cầu passphrase/recovery key theo thiết kế, không tự lấy token đang đăng nhập làm khóa.
5. Xác minh **AEAD authentication tag** trước khi tin nội dung được giải mã.
6. Parse dữ liệu thành model được validation, không trực tiếp deserialize thành entity tùy ý.
7. Kiểm tra **account ownership** với phiên đã xác thực.
8. Kiểm tra ghi chú trùng ID, server revision và outbox đã gửi dở.
9. Đưa kết quả vào **staging** hoặc plan import có thể xem lại.
10. Ghi dữ liệu nhất quán bằng **Room transaction** theo kế hoạch import.
11. Chỉ lên lịch WorkManager sau commit và sau khi account được phép sync.
12. Thông báo số bản ghi thực sự được import, bị bỏ qua hoặc cần giải quyết xung đột.

### State machine minh họa

```kotlin
sealed interface ImportState {
    data object Idle : ImportState
    data object Validating : ImportState
    data object NeedsPassphrase : ImportState
    data object NeedsAccountVerification : ImportState

    data class Preview(
        val noteCount: Int,
        val conflictCount: Int
    ) : ImportState

    data object Importing : ImportState
    data class Completed(val importedCount: Int) : ImportState
    data class Failed(val reasonCode: String) : ImportState
}
```

`ViewModel` giữ trạng thái hiển thị và phối hợp use case, nhưng công việc parse/mã hóa/I/O nên ở tầng thích hợp, không chạy đồng bộ trong thân composable.

### Vì sao không import trực tiếp vào bảng Room ngay khi đọc từng record?

Nếu file bị cắt hoặc authentication tag sai ở cuối, bạn có thể đã nhập **một phần dữ liệu không đáng tin**. Với định dạng streaming/AEAD và bộ nhớ hạn chế, cần thiết kế staging an toàn: giữ dữ liệu chưa được xác thực ngoài bảng chính, hoặc dùng quy trình xác minh hoàn chỉnh rồi commit một cách có kiểm soát.

## 24. Khôi phục preferences DataStore cũng phải kiểm tra dữ liệu

Giả sử bản backup cho phép mang lại `themeMode` và `sortOrder`. File được restore không có nghĩa mọi giá trị vẫn hợp lệ ở bản app mới.

Ví dụ trước đây:

```text
themeMode = "system"
sortOrder = "last_opened"
```

Bản app mới có thể không còn hỗ trợ `last_opened`. Repository nên đặt giá trị dự phòng an toàn, không crash khi gặp enum lạ.

```kotlin
enum class SortOrder {
    UPDATED_DESC,
    TITLE_ASC
}

fun parseSortOrder(raw: String?): SortOrder =
    when (raw) {
        "title_asc" -> SortOrder.TITLE_ASC
        else -> SortOrder.UPDATED_DESC
    }
```

### Xử lý DataStore corruption

DataStore có cơ chế báo lỗi đọc/corruption; một số cấu hình có thể dùng `ReplaceFileCorruptionHandler` để tạo lại giá trị mặc định. Điều đó có thể phù hợp **chỉ với preferences ít quan trọng** đã được chính sách cho phép mất.

**Không áp dụng “hỏng file thì xóa” cho dữ liệu ghi chú nhạy cảm hoặc bản sao duy nhất của nội dung người dùng.** Với dữ liệu quan trọng, cần báo lỗi, giữ dữ liệu để chẩn đoán hoặc thử recovery được thiết kế.

### DataStore migrations khác Android backup restore

DataStore có thể cung cấp các `DataMigration` để chuyển dữ liệu cấu hình giữa phiên bản/nguồn lưu. Điều này là **di trú dữ liệu định dạng ứng dụng**, không phải cơ chế sao chép dữ liệu giữa thiết bị. Một file backup được restore có thể **cần chạy migration DataStore sau khi ứng dụng mở**.

## 25. Hệ thống có gọi callback restore không?

Android có những API/điểm tích hợp cho các chế độ BackupAgent khi app triển khai custom backup. Tuy nhiên, một ứng dụng chỉ dùng backup rules XML **không nên đặt toàn bộ bảo vệ dữ liệu vào giả định rằng một callback restore tùy chỉnh luôn được gọi theo cùng cách**.

Hãy thiết kế **kiểm tra lúc khởi động hoặc trước khi mở dữ liệu riêng tư**, để xử lý các trường hợp:

- File đã được restore nhưng app chưa có token.
- Database/format thuộc phiên bản cũ.
- Keystore key thiếu.
- Account trong file không khớp session.
- Đã có file partial import từ lần trước.
- User đổi account sau khi restore.

### Dấu hiệu “thiếu installation marker”

Vì `noBackupFilesDir` thường không được đưa vào backup tự động, nếu app thấy một file có vẻ là dữ liệu cũ nhưng không có marker cài đặt, đó có thể là dấu hiệu cần chạy **kiểm tra phục hồi**.

Nhưng **không dùng riêng marker để kết luận “đây chắc chắn là restore hợp lệ”**. Marker có thể mất trong nhiều trường hợp, hoặc app được cài lần đầu; đây chỉ là một tín hiệu hỗ trợ chẩn đoán.

## 26. Khóa ngoại và schema migration sau restore

Một bản backup có thể được tạo trên app version cũ, còn người dùng restore lên version mới. Khi đó:

- Room mở database và cần migration path tương ứng nếu database được mang sang.
- Composite key `(accountId,noteId)` và các bảng phụ cần được giữ nguyên quan hệ.
- Outbox/attachment phải cùng account scope với note.
- Nếu không có migration path, app có thể không mở được DB.
- **Không dùng destructive migration** để che lỗi với database chứa nội dung người dùng cần giữ.

### Test upgrade path

```text
Bản 1: notes(id PK)
Bản 2: notes(accountId, noteId PK)
Bản 3: notes + outbox + attachment metadata
Bản 4: phiên bản backup/export mới
```

Nếu người dùng lưu trữ bản sao từ v1 và khôi phục bằng app v4, cần hỗ trợ hoặc thông báo rõ **đường nâng cấp**. Với import archive, dùng version của format export và logic chuyển đổi phù hợp; **không mặc định archive version bằng Room schema version**.

### Không viết đè server revision

Một archive cũ có thể chứa note revision 4, trong khi server đã có revision 8. Không tự ghi đè bản mới bằng dữ liệu cũ chỉ vì file import được giải mã thành công. Hiển thị bản so sánh hoặc áp dụng chính sách merge/restore-as-copy.

## 27. Chính sách backup file đính kèm

File đính kèm có thể chứa ảnh cá nhân, văn bản hoặc ghi âm. Chúng thường lớn hơn note text và có yêu cầu riêng:

- **Vị trí lưu:** app-internal hoặc external app-specific tùy yêu cầu, nhưng đừng tự giả định app-specific external là bí mật được backup an toàn.
- **Phạm vi backup:** chọn explicit; theo chính sách mẫu là **không tự động**.
- **Metadata:** ghi lại ID, MIME type, độ dài, hash trong giới hạn phù hợp, account owner và quan hệ với note.
- **Tính toàn vẹn:** khi khôi phục, xác minh file có đúng nội dung mà manifest archive mô tả, không chỉ tên giống nhau.
- **Đường dẫn:** không giả định absolute path trên điện thoại cũ còn tồn tại trên điện thoại mới.
- **Quota:** backup lớn có thể không được provider tiếp nhận; không coi thành công enqueue đồng nghĩa archive đã lưu.
- **Uri permission:** quyền truy cập URI qua SAF không phải lúc nào cũng giữ được qua thiết bị mới; cần xin lại quyền khi phù hợp.

### Chỉ lưu path là chưa đủ

Ví dụ một note có:

```text
attachmentUri = content://.../photo/123
```

URI có thể thuộc một provider không có trên thiết bị mới hoặc tài nguyên đã bị xóa. Khi xuất archive, cần chọn cách **nhúng dữ liệu file đã được phép truy cập** vào archive mã hóa, hoặc lưu reference đến server có thể tải lại; đừng backup chuỗi URI rồi hứa ảnh sẽ hiện sau restore.

## 28. Bảo vệ quyền riêng tư ở mọi bước

Một hệ thống backup đúng còn cần giới hạn:

- Log của thao tác export/import.
- Tệp tạm plaintext.
- Clipboard chứa passphrase.
- Intent extras chứa token hoặc nội dung ghi chú.
- Crash report tự đính kèm dữ liệu riêng tư.
- Screenshot màn hình yêu cầu passphrase nếu threat model yêu cầu chống lộ qua preview.
- Tự động đồng bộ archive lên dịch vụ thứ ba mà người dùng chưa hiểu rõ.
- Retention và cách người dùng xóa bản backup cũ theo cơ chế nhà cung cấp.

### Giảm rò rỉ qua log

Thay vì:

```kotlin
// Không làm:
Log.d("Backup", "Exported note: ${note.body}")
Log.d("Backup", "Token: $accessToken")
```

nên log thông tin vận hành ít nhạy cảm:

```kotlin
data class BackupTelemetry(
    val formatVersion: Int,
    val outcome: String,
    val noteCount: Int,
    val durationMillis: Long
)
```

Ngay cả count, account ID hoặc metadata cũng có thể nhạy cảm theo bối cảnh; chỉ thu thập khi cần, với retention và phân quyền truy cập phù hợp.

### Backup phải dễ kiểm soát, không chỉ dễ tạo

Chính sách sản phẩm cần nói rõ:

- Dữ liệu nào nằm trong mỗi bản sao.
- Có thể tắt backup ở đâu.
- Cách xóa bản export hoặc quản lý bản backup cloud qua cơ chế provider.
- Khả năng phục hồi nếu người dùng quên passphrase.
- Dữ liệu nào không thể khôi phục vì chưa từng được sao lưu.
- Rủi ro khi chia sẻ file backup cho người khác.

Không hứa có thể xóa một bản sao trên dịch vụ cloud của bên thứ ba nếu ứng dụng không có API/quyền quản lý bản sao đó.

## 29. Kiểm thử backup/restore không thể chỉ dựa vào unit test

Unit test rất hữu ích để kiểm tra **quy tắc dữ liệu**, nhưng backup thực tế còn phụ thuộc nền tảng Android, transport, thiết bị và thứ tự khôi phục.

### Ma trận kiểm thử đề xuất

| Kịch bản | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| Cloud backup cho ui settings | File `ui_settings` có giá trị tùy chỉnh | Settings được restore nếu kênh hỗ trợ; nội dung riêng tư không đi kèm |
| Device transfer | Chuyển sang máy khác theo quy trình OS/OEM | Chỉ dữ liệu đủ điều kiện theo rule tương ứng |
| File token hiện hữu | Có local credential trước backup | Token không xuất hiện trong dữ liệu restore |
| Room notes cục bộ | Có note chưa sync trên máy cũ | Không tự restore theo chính sách mẫu; UI cảnh báo trước mất máy |
| App reinstall và đăng nhập lại | Server còn note đã sync | Dữ liệu được tải lại sau xác thực, không cần token cũ |
| Restore file Keystore ciphertext | Ciphertext có nhưng key cũ không | Không crash/xóa mù; hiển thị cơ chế recovery hoặc giới hạn |
| Đổi account A → B | A có note riêng tư | B không thấy note hoặc outbox A |
| Preferences từ bản app cũ | Có sort mode không còn hợp lệ | Dùng fallback an toàn, không crash |
| File export bị đổi byte | Một byte ciphertext/tag bị sửa | Import bị từ chối do xác thực thất bại |
| Sai passphrase | Người dùng nhập sai | Không import một phần, không log passphrase |
| File export bị cắt | Chưa ghi đủ archive | Không đánh dấu restore thành công |
| Backup quá lớn | Attachment nhiều | Thông báo rõ hạn chế/quota; không hứa đã sao lưu khi chưa hoàn tất |
| File archive chứa note trùng | Note hiện có cùng ID nhưng revision khác | Có preview xung đột, không overwrite mù |
| App bị kill trong import | Import chưa commit hoàn tất | Không có dữ liệu nửa chừng trong bảng chính |
| Worker chạy sau restore | Outbox có account A, session B | Worker không gửi bằng credential B |
| Nâng cấp DB qua nhiều phiên bản | App mới đọc DB cũ hợp lệ | Migration path đúng và ràng buộc còn nguyên |
| Mất quyền URI SAF | Provider thay đổi/permission mất | App yêu cầu chọn file/quyền lại thay vì crash |
| TalkBack và font lớn | Màn hình recovery có nhiều trạng thái | Các lựa chọn dễ đọc, nhãn rõ, không ép xác nhận nguy hiểm |

### Cloud và transfer phải test riêng

Một kết quả test “đã loại trừ token trong cloud backup” **không chứng minh** việc chuyển thiết bị cũng đã loại trừ. Tương tự, file export qua SAF là một đường hoàn toàn khác các rule trong Manifest.

## 30. Công cụ và cách quan sát trên thiết bị

Một số môi trường Android cung cấp công cụ `bmgr` để thử cơ chế backup khi có transport hỗ trợ, nhưng khả năng hoạt động phụ thuộc phiên bản Android, loại transport và cấu hình tài khoản/thiết bị. **Không coi một lệnh bmgr chạy được là bằng chứng đầy đủ cho mọi hệ thống backup**.

Một quy trình kiểm thử vận hành đáng tin cậy hơn:

1. Dùng thiết bị/emulator trong cấu hình OS/transport đã ghi rõ.
2. Tạo dữ liệu giả lập có thể kiểm tra (không dùng token/ghi chú cá nhân thật).
3. Tạo một file ui settings được phép, một file secret canary bị loại và một note cục bộ bị loại.
4. Thực hiện backup/restore theo kênh cần kiểm thử.
5. Kiểm tra **từng loại dữ liệu** sau khôi phục, không chỉ xem app khởi chạy.
6. Dùng thiết bị khác thử luồng device-to-device, không dùng kết quả cloud thay thế.
7. Kiểm tra Account A/B và trường hợp thiếu Keystore key.
8. Ghi rõ app version, API level, loại transport, điều kiện kết nối và kết quả.

### Không dùng canary có secret thật

Một test có thể tạo chuỗi giả để kiểm tra **file không được restore**; tuyệt đối không dùng access token thực hoặc nội dung ghi chú của người thật. Khi cần quan sát dữ liệu backup, thực hiện trong môi trường thử nghiệm được kiểm soát, không công khai bản sao dữ liệu ứng dụng.

### Kiểm thử qua nâng cấp

Cần thử cả hai luồng:

- **Upgrade tại chỗ:** từ app cũ sang app mới trên cùng thiết bị.
- **Backup rồi restore:** từ dữ liệu phiên bản cũ sang cài đặt app phiên bản mới.

Hai luồng này có thể khác nhau do dữ liệu có/không có trong backup và thời điểm schema migration được chạy.

## 31. Kiểm thử policy bằng code đơn vị

Có thể đưa quyết định dữ liệu nào được phục hồi thành hàm thuần để test.

```kotlin
enum class DataKind {
    UI_PREFERENCE,
    NOTE_CONTENT,
    PENDING_OUTBOX,
    ATTACHMENT,
    AUTH_TOKEN,
    INSTALLATION_ID
}

enum class RestoreChannel {
    CLOUD,
    DEVICE_TRANSFER,
    USER_ENCRYPTED_EXPORT
}

fun isAllowedByExamplePolicy(
    kind: DataKind,
    channel: RestoreChannel
): Boolean =
    when (channel) {
        RestoreChannel.CLOUD,
        RestoreChannel.DEVICE_TRANSFER ->
            kind == DataKind.UI_PREFERENCE

        RestoreChannel.USER_ENCRYPTED_EXPORT ->
            kind in setOf(
                DataKind.NOTE_CONTENT,
                DataKind.PENDING_OUTBOX,
                DataKind.ATTACHMENT
            )
    }
```

**Quan trọng:** đây là **quy tắc logic minh họa**, không phải API cho phép Android trích xuất file. Rule XML mới thực sự điều chỉnh hệ thống backup được hỗ trợ; hàm này giúp team thể hiện/kiểm tra quyết định sản phẩm và những thành phần mà chức năng xuất thủ công có thể chọn.

### Test ví dụ

```kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class BackupPolicyTest {

    @Test
    fun cloudBackupOnlyAllowsUiPreferences() {
        assertTrue(
            isAllowedByExamplePolicy(
                DataKind.UI_PREFERENCE,
                RestoreChannel.CLOUD
            )
        )

        assertFalse(
            isAllowedByExamplePolicy(
                DataKind.AUTH_TOKEN,
                RestoreChannel.CLOUD
            )
        )

        assertFalse(
            isAllowedByExamplePolicy(
                DataKind.NOTE_CONTENT,
                RestoreChannel.CLOUD
            )
        )
    }

    @Test
    fun encryptedUserExportNeverIncludesAuthToken() {
        assertTrue(
            isAllowedByExamplePolicy(
                DataKind.NOTE_CONTENT,
                RestoreChannel.USER_ENCRYPTED_EXPORT
            )
        )

        assertFalse(
            isAllowedByExamplePolicy(
                DataKind.AUTH_TOKEN,
                RestoreChannel.USER_ENCRYPTED_EXPORT
            )
        )
    }
}
```

**Không dùng unit test này thay cho kiểm tra file backup thực tế**; nó không chứng minh Manifest và XML đang khớp policy, cũng không xác minh dữ liệu trên một transport OS cụ thể.

## 32. Kiểm thử logic import/restore bằng fake

Để dễ test, đừng trộn việc đọc URI, giải mã và ghi Room thành một hàm lớn.

```kotlin
interface ArchiveReader {
    suspend fun readAndVerify(
        source: java.io.InputStream
    ): VerifiedArchive
}

data class VerifiedArchive(
    val formatVersion: Int,
    val accountId: String,
    val notes: List<ImportedNote>
)

data class ImportedNote(
    val noteId: String,
    val title: String,
    val body: String
)

interface RestoreRepository {
    suspend fun preview(
        archive: VerifiedArchive,
        authenticatedAccountId: String
    ): RestorePreview

    suspend fun importVerified(
        archive: VerifiedArchive,
        authenticatedAccountId: String
    ): Int
}

data class RestorePreview(
    val incoming: Int,
    val conflicts: Int
)
```

Với interface trên, test có thể tạo archive hợp lệ/không hợp lệ ở tầng fake, sau đó kiểm tra:

- Không gọi `importVerified` nếu xác thực dữ liệu chưa thành công.
- Không nhập dữ liệu archive A vào account B.
- Không ghi note/outbox lẻ tẻ nếu transaction import thất bại.
- Không làm sai ID/revision khi import lại cùng archive.
- Không báo completed khi có record bị conflict chưa được xử lý.
- Không tự enqueue Worker trước khi tài khoản được xác minh.

**Đừng biến `VerifiedArchive` thành kiểu mà bất kỳ code UI nào cũng có thể tự tạo rồi bỏ qua bước xác minh** trong hệ thống sản xuất. Ranh giới API/module nên bảo đảm rằng chỉ thành phần giải mã/kiểm tra tin cậy tạo được dữ liệu đã xác thực.

## 33. Khi phát hiện backup thiếu dữ liệu nhạy cảm, app nên nói gì?

Giả sử người dùng cài lại app:

- Tùy chọn chủ đề tối đã trở lại.
- Ghi chú đã đồng bộ được tải về sau đăng nhập.
- Một bản nháp ngoại tuyến chưa sync đã mất vì app không cho phép backup tự động nội dung này.

Cách truyền đạt cần phân biệt chính xác:

| Điều kiện | Thông báo nên dùng |
| --- | --- |
| UI settings restore thành công | “Đã khôi phục một số tùy chọn giao diện.” |
| Chưa đăng nhập | “Đăng nhập để tải ghi chú đã đồng bộ.” |
| Đang tải từ server | “Đang đồng bộ ghi chú…” |
| Có dữ liệu server đã lấy về | “Đã tải ghi chú đã đồng bộ.” |
| Không có bản nháp trong backup/server | “Bản nháp chưa đồng bộ trước đây có thể không khôi phục được.” |
| File mã hóa không giải mã được | “Không thể mở bản sao này bằng khóa hiện có. Hãy sử dụng phương thức khôi phục được hỗ trợ.” |
| Archive account khác | “Bản sao thuộc tài khoản khác và chưa được phép nhập.” |
| Archive có conflict | “Có ghi chú trùng hoặc phiên bản mới hơn. Hãy xem trước khi nhập.” |

Không hiện “Đã khôi phục toàn bộ” chỉ vì một màn hình Compose render thành công hoặc DataStore đã trả giá trị chủ đề.

## 34. Checklist trước phát hành lên Google Play

Đây là checklist vận hành cho app đã chọn chính sách bài học.

| Hạng mục | Câu hỏi kiểm tra | Mức ưu tiên |
| --- | --- | --- |
| Phân loại dữ liệu | Có inventory file Room/DataStore/attachment/token? | Cao |
| Chính sách cloud | Chỉ include những file được phép? | Cao |
| Chính sách chuyển thiết bị | Có rule/test riêng? | Cao |
| Manifest merged | Đúng `allowBackup`, `fullBackupContent`, `dataExtractionRules`? | Cao |
| Android Keystore | Có đường recovery khi ciphertext được restore mà key không còn? | Cao |
| Token | Không nằm trong bất kỳ bản backup tự động hoặc export nào? | Cao |
| Account scope | Restore/DAO/Worker đều kiểm tra account? | Cao |
| Room/outbox | Có phương án cho unsynced note khi mất máy? | Cao |
| Export encryption | Có AEAD, key recovery, versioning và kiểm tra toàn vẹn? | Cao nếu hỗ trợ export |
| Import transaction | Không ghi nửa chừng, không overwrite mù? | Cao nếu hỗ trợ import |
| File tạm | Không còn plaintext archive hoặc log chứa nội dung? | Cao |
| Backup quota | Có thông báo nếu backup không hoàn tất? | Trung bình |
| Schema migration | Test từ các version đã phát hành? | Cao |
| Recovery UX | Thông báo rõ giới hạn/khóa/tài khoản? | Cao |
| Accessibility | Dialog nhập mật khẩu và màn hình conflict dùng được với TalkBack/font lớn? | Cao |
| Tài liệu quyền riêng tư | Mô tả chính xác cách dữ liệu được sao lưu và lưu giữ? | Cao |
| Thiết bị thật | Đã thử cloud, transfer và user export riêng biệt? | Cao |
| Theo dõi lỗi | Telemetry an toàn, không chứa secrets? | Cao |

## 35. Các lỗi thiết kế thường gặp

| Triệu chứng | Nguyên nhân | Hướng sửa |
| --- | --- | --- |
| Token đăng nhập xuất hiện trên máy mới | DataStore/SharedPreferences chứa token được backup | Tách secret và loại khỏi mọi kênh sao lưu tự động |
| App báo “giải mã thất bại” sau restore | Ciphertext được copy nhưng khóa Keystore không còn | Không backup ciphertext không phục hồi được; thiết kế recovery riêng |
| Chỉ đặt `allowBackup=false` nhưng chuyển thiết bị vẫn mang dữ liệu | Nhầm cloud backup với device transfer | Cấu hình/test data extraction theo kênh và API |
| Một file DataStore theme được backup kéo theo refresh token | Trộn dữ liệu nhạy cảm và ít nhạy cảm trong cùng file | Tách file DataStore theo phân loại |
| App mất bản nháp sau đổi máy dù có Room | Room bị loại backup, bản nháp chưa sync | Giải thích đánh đổi; hỗ trợ sync hoặc encrypted export |
| Restore token cũ rồi tự đăng nhập | Coi backup là bằng chứng xác thực | Re-auth và kiểm tra quyền |
| Ghi chú của A xuất hiện khi B đăng nhập | Restore Room không kiểm tra account scope | Quarantine/validate và account-scoped DAO |
| Worker gửi lệnh A bằng token B | Outbox không gắn account hoặc Worker dùng current session | Dừng xử lý, xác thực đúng command owner |
| Restore backup cũ khiến Room không mở | Thiếu migration path | Export schema/test nâng cấp; không destructive fallback |
| Import file mã hóa lỗi nhưng vẫn có note mới | Ghi từng record trước khi verify toàn archive | Verify rồi transaction/staging |
| Chép trực tiếp `notes.db` khi đang mở | Snapshot không nhất quán, có WAL | Dùng snapshot/backup API hoặc logical export nhất quán |
| Ghi backup JSON plaintext rồi mã hóa sau | Plaintext có thể bị sao chép ra ngoài sandbox | Mã hóa trước khi ghi vào vị trí người dùng chọn |
| Export dùng cùng key Keystore để giải mã trên máy khác | Khóa không được di chuyển | Recovery key/passphrase độc lập theo thiết kế |
| Dùng tên account từ file backup làm quyền truy cập | Account metadata không phải chứng thực | Xác minh account/server authorization |
| Bản backup chứa URI ảnh nhưng ảnh không hiện | URI không còn hợp lệ trên máy mới | Export nội dung được phép hoặc dùng server reference |
| UI tuyên bố “Đã khôi phục toàn bộ” quá sớm | Chỉ kiểm tra preferences, không xác minh note/attachment | Báo cáo tiến độ và kết quả theo từng nhóm |
| `noBackupFilesDir` chứa token plaintext và team cho là đã mã hóa | Hiểu nhầm loại trừ backup với encryption | Đánh giá threat model, áp dụng credential protection |
| Một bản cũ được restore sau khi rule mới loại trừ | Không xem xét retention/cơ chế provider | Điều chỉnh thông báo và quy trình quản lý backup lịch sử |
| Cấu hình debug tràn sang production | Manifest/resource merge sai | Kiểm tra merged manifest cho từng build variant |

## 36. Bài thực hành

### Bài 1 — Phân loại sáu nhóm dữ liệu

Một app có:

1. DataStore `ui_settings` gồm theme và sort order.
2. DataStore `session` gồm refresh token.
3. Room `notes` có ghi chú riêng tư.
4. Room `outbox` có lệnh đồng bộ chưa gửi.
5. `cacheDir` chứa thumbnail tải lại được.
6. `noBackupFilesDir` chứa installation marker.

Hãy lập bảng **cloud backup / device transfer / user-encrypted-export** theo chính sách ví dụ. Chỉ ra dữ liệu nào có thể khôi phục từ server và dữ liệu nào có thể mất nếu mất máy trước khi đồng bộ.

### Bài 2 — Tìm lỗ hổng trong backup XML

Nhóm phát triển muốn giữ chủ đề sau cài lại nên cho phép backup nguyên thư mục `files/datastore`. Nhưng cùng thư mục còn có token đăng nhập.

Vì sao cách làm này nguy hiểm? Viết lại chính sách theo **file allowlist**, và nêu nên bố trí secret DataStore ở đâu.

### Bài 3 — Cloud backup khác device transfer

Trong `data_extraction_rules.xml`, bạn đã giới hạn `cloud-backup` chỉ có theme, nhưng chưa xem xét chính sách `device-transfer`.

Vì sao không thể kết luận mọi dữ liệu nhạy cảm đều đã bị loại khỏi quá trình chuyển máy? Những kiểm tra nào cần thực hiện với manifest và thiết bị thực tế?

### Bài 4 — File mã hóa không có khóa

Một file ghi chú đã được mã hóa bằng khóa AES trong Android Keystore ở thiết bị A. File ciphertext được restore sang thiết bị B; app không tìm thấy key alias cũ.

Vì sao tạo khóa AES mới có cùng alias **không** giải mã được dữ liệu cũ? Đề xuất hai phương án backup/restore đúng hơn và một thông báo UI trung thực.

### Bài 5 — Room và WorkManager sau cài lại

Ứng dụng lưu note revision 5 và outbox UPSERT revision 5 khi offline. Máy bị hỏng trước khi server ACK. Chính sách bài chọn không backup Room.

Sau khi cài lại trên máy khác, những dữ liệu nào còn có thể lấy về từ server? Revision 5 có chắc phục hồi được không? Nếu muốn bảo vệ revision 5, cần thêm chức năng nào?

### Bài 6 — Xuất file mã hóa qua SAF

Người dùng chọn nơi lưu qua `CreateDocument`, nhưng code lại ghi toàn bộ note thành JSON plaintext ra URI rồi mới đọc file đó để mã hóa.

Chỉ ra rủi ro. Thiết kế quy trình khác có thể **mã hóa trước khi ghi**, đồng thời nêu cách phát hiện file dở, sai passphrase và dữ liệu bị sửa.

### Bài 7 — Restore tài khoản khác

Một archive khai báo `accountId=acct_A`. Người đang đăng nhập là `acct_B`. Có nên import các note A rồi đổi `accountId` thành B để “tiện chuyển dữ liệu” không?

Giải thích cách xác minh quyền sở hữu, khi nào cần quarantine và cách thiết kế quy trình chuyển dữ liệu được người dùng cho phép nếu sản phẩm hỗ trợ.

### Bài 8 — Dữ liệu Preferences được restore nhưng enum cũ

Bản app trước lưu `sortOrder="last_opened"`, còn app mới chỉ hỗ trợ `updated_desc` và `title_asc`.

Hãy viết hàm parse có fallback an toàn, không crash. Có nên xóa toàn bộ Room hoặc đăng xuất người dùng vì một preference không còn hỗ trợ không?

### Bài 9 — Ma trận thử nghiệm

Lập ít nhất tám ca test, bắt buộc có cloud backup, device transfer, reinstall, token bị loại, ciphertext thiếu Keystore key, account mismatch, archive bị sửa và import bị hủy giữa chừng.

Với mỗi ca, nêu **đầu vào**, **kết quả quan sát** và **bất biến bảo mật** cần giữ.

### Bài 10 — Viết thông báo chính sách dễ hiểu

Viết nội dung ngắn cho màn hình “Sao lưu & Khôi phục” để người dùng hiểu:

- Ghi chú đã đồng bộ có thể tải lại sau đăng nhập.
- Bản nháp chưa đồng bộ có thể mất nếu thiết bị hỏng.
- Token đăng nhập không được sao lưu.
- Export mã hóa cần giữ recovery secret.
- File backup không thể khôi phục nếu thiếu secret theo thiết kế.

Đừng dùng câu hứa “mọi dữ liệu luôn được khôi phục”.

### Bài 11 — Đánh giá chính sách khi thêm dữ liệu mới

Nhóm phát triển thêm một DataStore file `biometric_state.preferences_pb` chứa trạng thái xác thực cục bộ, và một file thumbnail mới. Backup XML hiện tại chỉ include `ui_settings.preferences_pb`.

Theo chính sách allowlist, chúng có tự được sao lưu không? Nếu sản phẩm thật sự cần chuyển dữ liệu mới, những bước review nào cần thực hiện trước khi thêm include?

### Tự đối chiếu

**Bài 1:** Theme/sort được phép ở cloud/transfer; note/outbox/attachment không thuộc backup tự động mẫu, có thể xuất mã hóa theo quyền người dùng; token và marker không backup; cache tái tạo. Ghi chú đã sync lấy lại từ server; bản offline chưa có server có thể mất nếu không có export/backup chuyên biệt.

**Bài 2:** Allowlist cả thư mục DataStore có thể sao chép file chứa token. Chỉ include đúng `datastore/ui_settings.preferences_pb` trong các kênh cho phép; tách secret ra vùng local-only/secure storage được bảo vệ phù hợp. `noBackupFilesDir` không tự mã hóa token.

**Bài 3:** Cloud và device transfer có rule riêng ở các Android version hỗ trợ; một rule cloud không kiểm soát đầy đủ transfer. Kiểm tra Manifest merge, data extraction XML, dải OS và test chuyển máy thật.

**Bài 4:** Alias giống nhau không tạo ra cùng giá trị khóa mật mã. Có thể loại ciphertext khỏi backup và tải lại từ server sau xác thực, hoặc dùng encrypted export với recovery key có thể mang sang thiết bị khác. Không xóa bản ciphertext vì chỉ thiếu key, không thông báo “đã khôi phục”.

**Bài 5:** Chỉ những revision đã được server xác nhận trước khi máy hỏng mới có thể chắc chắn tải lại từ server theo hợp đồng. Revision 5 đang chờ chưa chắc tồn tại trên server. Nếu muốn bảo vệ nó, cần đồng bộ trước khi mất thiết bị hoặc có cơ chế sao lưu ngoại tuyến mã hóa được thiết kế riêng.

**Bài 6:** Plaintext ghi vào vị trí chung có thể bị lưu/sync/copy ngoài kiểm soát; mã hóa bằng thiết kế AEAD đã đánh giá và ghi ciphertext ra URI. Import phải kiểm tra version, authentication tag, độ dài và ownership, không commit một phần.

**Bài 7:** Account metadata trong file không tạo quyền truy cập. Không tự đổi scope từ A sang B. Cần xác minh quyền, có thể quarantine, và nếu sản phẩm cho chuyển dữ liệu liên tài khoản phải có quy trình được ủy quyền và xử lý collision rõ ràng.

**Bài 8:** Parse enum bằng nhánh `else` trả fallback an toàn. Preference là trạng thái giao diện có thể xây lại, không phải lý do xóa DB riêng tư hoặc vô hiệu hóa phiên.

**Bài 9:** Mỗi ca cần kiểm tra dữ liệu được phép có mặt, dữ liệu bị cấm không có mặt, và thao tác thiếu key/sai account/invalid archive không dẫn đến đọc hoặc ghi trái phép. Có test cloud và transfer **riêng**.

**Bài 10:** Nói rõ mức khôi phục theo từng nhóm dữ liệu, rủi ro offline, quy tắc không backup credential, vai trò recovery secret và giới hạn khi mất secret. Không hứa chắc chắn dữ liệu chưa sync vẫn khôi phục được.

**Bài 11:** Allowlist chỉ cho file đã chỉ định; file mới không tự được backup theo chính sách mẫu. Trước khi mở rộng, phân loại độ nhạy cảm, xác minh đường dẫn, review cloud/transfer, test và cập nhật tài liệu quyền riêng tư.

## 37. Ghi nhớ

**Quy định sao lưu và khôi phục dữ liệu nhạy cảm phải được xây dựng từ loại dữ liệu và kênh di chuyển, không chỉ từ một cờ trong Manifest.** Với ứng dụng ghi chú Android, hãy phân biệt **tùy chọn DataStore ít nhạy cảm**, **nội dung Room riêng tư**, **outbox chưa đồng bộ**, **file đính kèm**, **token đăng nhập** và **khóa Android Keystore**. Chỉ cho phép các file được đánh giá qua `dataExtractionRules` và `fullBackupContent` theo dải Android hỗ trợ; dùng `noBackupFilesDir` khi cần loại khỏi Auto Backup, nhưng **đừng nhầm loại trừ với mã hóa**.

Trong lộ trình **Kotlin + Jetpack Compose + ViewModel/StateFlow + Room + WorkManager**, lưu cục bộ, đồng bộ server và backup là **ba cam kết khác nhau**. Nếu hỗ trợ xuất dữ liệu nhạy cảm, cần bản xuất **được mã hóa, có cơ chế recovery key, format version, kiểm tra toàn vẹn và import transaction**. Khi restore, phải **xác minh tài khoản, khóa, schema và revision trước khi hiển thị hay gửi outbox**. Cuối cùng, kiểm thử **cloud backup, device transfer và user export** riêng trên thiết bị; thông báo trung thực những dữ liệu có thể và không thể khôi phục để bảo vệ quyền riêng tư lẫn công sức người dùng.
