# Tích hợp NFC theo khả năng nền tảng và thiết bị

## Mục tiêu, bối cảnh và giới hạn

Ứng dụng **Kiểm Kê Nhanh** có phiên bản Android và iOS. Nhân viên muốn chạm điện thoại vào một **nhãn NFC gắn ở kệ hàng** để mở đúng vị trí kiểm kê, xem danh sách mặt hàng và lưu phiếu ngay cả khi không có mạng. Một thiết bị Android quét được nhãn, nhưng một iPhone chỉ nhận một số loại thẻ, trong khi máy tính bảng khác hoàn toàn không có API NFC phù hợp. Có trường hợp thẻ đọc được mã nhưng **không chứa dữ liệu NDEF**; cũng có thẻ NFC bị giả mạo hoặc bị mất kết nối khi người dùng đưa điện thoại ra xa.

Không thể giải quyết những khác biệt này chỉ bằng câu **“điện thoại có NFC”**. Cần kiểm tra **phần cứng, hệ điều hành, định dạng thẻ, giao thức, quyền API, trạng thái hoạt động và loại tác vụ**. Nếu không, ứng dụng có thể bỏ sót dữ liệu, nhầm mã thẻ thành bằng chứng xác thực hoặc ép người dùng mua thiết bị không đáp ứng nhu cầu.

Bài thuộc chương **Thiết bị và cảm biến**, của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, sử dụng SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng. Trọng tâm là **tích hợp NFC theo khả năng nền tảng và thiết bị**, từ lựa chọn nhãn đến mã đọc và chính sách fallback.

Sau bài học, bạn có thể:

1. Phân biệt **NFC**, **RFID**, **loại công nghệ thẻ** (NFC-A/B/F/V), **NDEF**, **ISO-DEP/APDU**, **reader/writer**, **card emulation** và **peer-to-peer**.
2. Xác định khi nào Android/iOS có thể **đọc NDEF**, giao tiếp với một loại tag cụ thể, **ghi thẻ**, hoặc dùng cơ chế giả lập thẻ theo ràng buộc riêng.
3. Thiết kế **feature detection** không nhầm `NfcAdapter == null`, NFC bị tắt, thẻ không hỗ trợ, người dùng hủy quét và kết nối bị gián đoạn.
4. Triển khai luồng quét Android bằng **`NfcAdapter`, Reader Mode, `Tag`, `Ndef`**; kiểm soát vòng đời Activity, I/O và lỗi.
5. Sử dụng **Core NFC** trên iOS với `NFCNDEFReaderSession` và hiểu khi nào cần `NFCTagReaderSession`, entitlements, usage description và device checks.
6. Phân tích dữ liệu NDEF an toàn: giới hạn kích thước, kiểm tra scheme/host, xử lý bản ghi không mong đợi và không tin **UID/thẻ chỉ đọc** là bằng chứng chống giả mạo.
7. Thiết kế workflow **quét → xác minh → hiển thị → lưu ngoại tuyến → đồng bộ**, chống sự kiện quét trùng và xử lý thẻ giả khi offline.
8. Lập ma trận kiểm thử nhiều tag/thiết bị, kỹ thuật xử lý lỗi, quyền riêng tư và quyết định native/cross-platform.

## 1. NFC thực sự là gì?

**NFC (Near Field Communication)** là công nghệ giao tiếp không dây ở khoảng cách rất gần, thường dùng sóng **13,56 MHz** và hoạt động ở phạm vi vài centimet tùy anten, vật liệu, thiết bị và môi trường. NFC có thể dùng để đọc nhãn, trao đổi thông tin với thiết bị tương thích hoặc thực hiện các giao thức như card emulation.

**RFID** là họ công nghệ rộng hơn; không phải mọi thẻ RFID đều là NFC. Nhãn UHF RFID trong kho có thể được quét ở khoảng cách xa với đầu đọc chuyên dụng, **không thể mặc nhiên đọc bằng điện thoại NFC**. Nếu mục tiêu là kiểm đếm hàng nghìn kiện ở nhiều mét, cần đánh giá UHF RFID thay vì tự chọn NFC vì cả hai đều có chữ “tag”.

### 1.1. Ba câu hỏi cần trả lời trước khi viết mã

1. **Điện thoại đang đóng vai gì?** Đầu đọc, thiết bị ghi thẻ, thẻ được giả lập hay một bên của giao thức khác?
2. **Vật được chạm hỗ trợ gì?** NDEF text/URI, ISO 14443-4/ISO-DEP, ISO 15693, FeliCa, một tag công nghệ riêng hay thứ khác?
3. **API của OS có cho ứng dụng làm điều đó không?** Android `NfcAdapter`/Tag Technology APIs, iOS Core NFC, entitlements và giới hạn theo phần cứng/OS?

Một điện thoại **có anten NFC** chưa chắc ứng dụng có quyền gọi **mọi giao thức và chức năng trên tất cả thẻ**.

### 1.2. Phân biệt vật lý, giao thức và định dạng dữ liệu

| Tầng/khái niệm | Ý nghĩa | Ví dụ | Không nên suy diễn |
|---|---|---|---|
| **Tần số/đường truyền** | Giao tiếp trường gần giữa thiết bị và tag | 13,56 MHz | Không đồng nghĩa mọi thẻ cùng công nghệ |
| **Tag technology** | Họ chuẩn giao tiếp của tag | NFC-A, NFC-B, NFC-F, NFC-V | Một tag NFC-A không nhất thiết là NDEF |
| **Giao thức cao hơn** | Cách gửi/nhận lệnh | ISO-DEP, APDU | Không phải APDU nào cũng áp dụng mọi tag |
| **Định dạng bản ghi** | Cách mã hóa nội dung | NDEF text, URI, MIME, external type | Có NDEF không chứng minh dữ liệu đáng tin |
| **Ứng dụng nghiệp vụ** | Cách hiểu mã nhãn | Shelf ID, asset ID, ticket reference | UID hoặc URI không tự là quyền truy cập |
| **Tầng bảo mật** | Xác thực tag/nguồn và chống giả | Signed payload, mutual authentication | NDEF plaintext không tự chống clone/replay |

### 1.3. NFC-A, NFC-B, NFC-F, NFC-V và ISO-DEP

| Loại | Nền tảng khái quát | API Android thường gặp | iOS Core NFC tương ứng khi hỗ trợ |
|---|---|---|---|
| **NFC-A** | Tag theo công nghệ NFC-A | `NfcA` | Tag type được Core NFC hỗ trợ, có điều kiện |
| **NFC-B** | Tag theo công nghệ NFC-B | `NfcB` | Hỗ trợ tùy chip/OS/loại tag và session |
| **NFC-F** | Công nghệ liên quan FeliCa | `NfcF` | Core NFC FeliCa khi có khả năng/entitlement |
| **NFC-V** | Thường dùng ISO 15693 vicinity cards/tags | `NfcV` | `NFCISO15693Tag` khi thiết bị/API hỗ trợ |
| **ISO-DEP** | Truyền lệnh giao thức ISO 14443-4 | `IsoDep` | `NFCISO7816Tag`/loại tag tương ứng |
| **NDEF** | Định dạng thông điệp trên tag đã được hỗ trợ | `Ndef`, `NdefMessage`, `NdefRecord` | `NFCNDEFReaderSession`, `NFCNDEFPayload` |

Đây là **bảng định hướng**, không phải ma trận bảo đảm mọi Android/iPhone đọc được mọi chip. Ví dụ một số điện thoại Android có thư viện phần cứng riêng cho MIFARE Classic, số khác không; **không coi MIFARE Classic là tính năng NFC phổ quát của Android hay iOS**. Trên iOS còn phụ thuộc supported tag families, entitlement, iPhone model, OS và quy định phân phối.

### 1.4. NDEF là gì?

**NDEF (NFC Data Exchange Format)** mô tả một message chứa một hoặc nhiều record, chẳng hạn:

```text
NDEF Message
  ├─ Record 1: Well-known URI
  │     https://inventory.example.com/t/opaque-tag-id
  └─ Record 2: External type / metadata có version (nếu contract dùng)
```

Một record có **TNF (Type Name Format)**, type, optional identifier và payload. Nếu biết tag hỗ trợ NDEF, có thể đọc URI/text theo các API của OS thay vì tự phân tích raw bytes giao thức thấp. Nhưng **không phải mọi tag đều đã được format NDEF**, cũng không phải mọi NDEF record đều là URI hoặc text.

**NDEF chỉ là định dạng dữ liệu**, không phải hệ thống xác thực. Kẻ có thiết bị ghi thẻ phù hợp có thể sao chép nhiều loại nội dung NDEF không được bảo vệ. Một URL hợp lệ trên tag cũng không tự chứng minh hàng hóa, kho hoặc nhân viên có quyền.

## 2. Reader, writer, card emulation và khả năng chạy nền

### 2.1. Chọn đúng vai trò thiết bị

| Vai trò | Mục tiêu | Lưu ý |
|---|---|---|
| **Reader** | Đọc nhãn NFC gắn vào kệ | Kiểm tra chip, tech list, payload, khoảng cách |
| **Writer** | Ghi mã NDEF lên nhãn | Cần tag tương thích, writable, capacity đủ, đồng ý rõ |
| **Card emulation** | Điện thoại cư xử như một thẻ với terminal | Giao thức/permission/entitlement khác reader |
| **Secure transaction** | Trả credential/điều khiển truy cập/thanh toán | Yêu cầu mô hình tin cậy và platform policy riêng |
| **Peer-to-peer** | Giao tiếp giữa thiết bị theo cơ chế NFC | Không giả định workflow NFC P2P cũ còn khả dụng phổ quát |

**Quét nhãn** và **thanh toán chạm** không phải cùng một tính năng. Một app đọc NDEF của nhãn kệ không trở thành ví điện tử hoặc giả lập thẻ ngân hàng nhờ đổi một flag.

### 2.2. Hạn chế foreground/background

- **Android:** `Reader Mode` thường gắn với **Activity đang foreground/resumed**; đóng hoặc tạm dừng khi không còn nhu cầu. Intent dispatch là cơ chế khác và có ưu tiên/điều kiện riêng. Không dựa vào một Activity đã bị hủy để tiếp tục quét.
- **iOS:** phiên quét Core NFC thông thường là **user-initiated session**, UI/hệ điều hành điều phối và có giới hạn thời gian. Không thiết kế scanner đọc tùy ý mọi thẻ 24/7 trong background.
- **Background tag reading của iPhone**, trên những thiết bị/OS và loại nội dung được hỗ trợ, có thể mở một hành động OS riêng (ví dụ từ một NDEF URL); **không có nghĩa app được nhận callback Core NFC nền liên tục cho mọi tag**.
- **Card emulation và secure element** có những trường hợp nền tảng đặc biệt; phải xem capability, entitlement, khu vực/chính sách hiện hành, không suy từ API đọc NDEF.

### 2.3. Bảng khả năng thực tế giữa Android và iOS

| Tình huống | Android | iOS | Kết luận kiến trúc |
|---|---|---|---|
| Quét NDEF text/URI | `NfcAdapter` + `Ndef` trên thiết bị hỗ trợ | `NFCNDEFReaderSession` trên iPhone/OS hỗ trợ | Lựa chọn khả thi cho nhiều thiết bị nhưng **phải test mẫu thật** |
| Đọc tag không có NDEF | `Tag`, tech-specific API nếu hỗ trợ | `NFCTagReaderSession`/tag-specific API nếu được hỗ trợ | Cần xác định chip và command set |
| Trao đổi ISO-DEP APDU | `IsoDep` theo tag và chip | `NFCISO7816Tag`/session/entitlements theo điều kiện | Không được thử APDU tùy ý |
| Đọc ISO 15693 | `NfcV` | Core NFC ISO 15693 trên thiết bị hỗ trợ | Test loại chip, số block và command |
| Ghi NDEF | Có thể nếu tag writable, capacity đủ | Có thể theo API/tag/session hỗ trợ | Bắt buộc xác nhận người dùng và verify sau ghi |
| Giả lập thẻ HCE tổng quát | Android `HostApduService` với điều kiện OS và AID | Không suy có HCE chung từ Core NFC; khả năng NFC/SE đặc thù tùy entitlement/khu vực/chính sách | **Không** thiết kế một hợp đồng HCE chung mà chưa xác minh |
| NFC không có trên thiết bị | `NfcAdapter == null`/feature thiếu | `readingAvailable == false` hoặc capability khác | Cần đường nhập mã/QR |

Các tính năng liên quan NFC, Secure Element, payment, Wallet và quyền phân phối **có thể thay đổi theo hệ điều hành/khu vực/entitlement**. Bảng này đưa ra yêu cầu **đánh giá capability theo thiết bị thật và use case**, không khẳng định giới hạn bất biến cho mọi phiên bản iOS tương lai.

## 3. Hợp đồng dữ liệu: chọn thứ cần ghi lên nhãn

Trong hệ thống kiểm kê, NFC thường nên mang một **opaque identifier hoặc URI được định nghĩa bởi sản phẩm**, thay vì nhồi toàn bộ thông tin bí mật/hàng tồn kho lên một tag giá rẻ.

### 3.1. Đề xuất nhãn kệ với NDEF URI

```text
https://inventory.example.com/t/8f3a7b2c
```

Đây là **địa chỉ ví dụ của ứng dụng**, không phải endpoint cần người học gọi thật. Segment cuối là một opaque tag reference, không chứa token, mật khẩu, email, vị trí cụ thể hoặc bí mật API.

Sau khi quét:

```text
1. NFC reader đọc một NDEF message.
2. Parser xác định record là URI hợp lệ.
3. Validate scheme=https, host allowlist, đường dẫn/độ dài.
4. Trích opaque tag reference, không tự mở URL trong browser.
5. Repository tìm mapping local có đúng account/tenant.
6. Khi có mạng, backend xác thực account và mapping tag → shelf.
7. UI mở kệ nếu đủ điều kiện hoặc báo cần xác minh.
```

**Quan trọng:** NDEF URI có thể được chép lên một thẻ khác, vì vậy không dùng nó làm bằng chứng tag là hàng thật hoặc người dùng đang ở đúng kho. Với thao tác có hậu quả lớn, cần giao thức challenge-response/signed credentials/secure tag được thiết kế và kiểm toán phù hợp; không chỉ dựa vào UID, URL hoặc màu sticker.

### 3.2. Khi nào dùng mã thuần thay URI?

Một tag có thể chứa **text record** như `SHELF-017`. Nó dễ đọc nhưng cần xác định schema, version và tránh nhầm với dữ liệu ngoài:

```text
Format: inventory-tag/v1
Tag reference: sh_017_v6_opaque
Intended use: lookup kệ theo account scope
```

Nếu dùng NDEF external type hoặc MIME, nên định nghĩa **type name, schema version, field bounds và charset**; không tự coi mọi record text là mã kệ. Một URI HTTPS với allowlist thường dễ tương tác OS hơn, nhưng có thể làm người dùng vô tình mở browser/ứng dụng khác nếu hệ thống tự dispatch; hãy thiết kế cả **link ownership/deep link validation**.

### 3.3. Thiết kế bất biến dữ liệu

| Bất biến | Lý do |
|---|---|
| NFC payload không chứa access/refresh token | Người khác có thể đọc/copy tag |
| Payload có `version` hoặc đường dẫn định dạng xác định | Có thể thay đổi schema an toàn |
| Parser giới hạn record count và tổng byte | Tránh tiêu thụ tài nguyên bất thường |
| Chỉ nhận scheme, domain, path đúng allowlist | Tránh phishing/deep link không mong muốn |
| Lookup luôn có account/tenant authorization | Tag reference không tự là quyền |
| Không ghi tag trong lúc chỉ định quét | Tránh tác động vật lý ngoài ý muốn |
| User hủy scan không tạo phiếu | Không biến cancellation thành thành công |
| Duplicate callback không tạo thao tác đúp | Tag có thể được phát hiện nhiều lần |

## 4. Luồng tổng thể theo capability, không theo giả định

```mermaid
flowchart TD
    TAP["Người dùng chọn Quét NFC"] --> CAP{"Thiết bị + OS hỗ trợ chức năng?"}
    CAP -->|"Không"| FALL["Nhập mã/QR hoặc thiết bị đọc ngoài"]
    CAP -->|"Có"| AVAILABLE{"NFC đang sẵn sàng?"}
    AVAILABLE -->|"Tắt/chưa sẵn sàng"| GUIDE["Giải thích + mở Settings nếu phù hợp"]
    AVAILABLE -->|"Có"| SESSION["Bắt đầu reader session phù hợp OS"]
    SESSION --> EVENT{"Phát hiện thẻ?"}
    EVENT -->|"Hủy/timeout"| CANCEL["Không tạo phiếu; cho thử lại"]
    EVENT -->|"Có"| TECH{"Tag/format được hỗ trợ?"}
    TECH -->|"Không"| UNSUP["Báo thẻ không hỗ trợ + fallback"]
    TECH -->|"Có"| PARSE["Đọc payload với timeout và giới hạn"]
    PARSE --> VALID{"Payload hợp lệ theo schema?"}
    VALID -->|"Không"| REJECT["Không mở URL/chạy lệnh từ tag"]
    VALID -->|"Có"| AUTH["Tra mapping + kiểm tra account/authorization"]
    AUTH -->|"Thiếu dữ liệu khi offline"| PENDING["Hiển thị cần xác minh, không giả đã xác thực"]
    AUTH -->|"Đủ điều kiện"| OPEN["Mở đúng kệ/phiếu"]
```

Sơ đồ chủ động đưa **khả năng thiết bị, tình trạng dịch vụ, tag technology, dữ liệu và quyền nghiệp vụ** thành các bước khác nhau. Đây là điều kiện để UI diễn đạt lỗi đúng: **không có chip NFC**, **NFC đang tắt**, **thẻ không chứa NDEF**, **tag mất kết nối**, **payload bị từ chối** và **không có quyền xem kệ** không thể cùng gọi là “Quét thất bại” rồi bắt người dùng thử đi thử lại.

## 5. Android: khai báo và kiểm tra khả năng NFC

Android có các API NFC qua `android.nfc` và `android.nfc.tech`. Khả năng thực tế phụ thuộc NFC controller, firmware, Android release, manifest và công nghệ thẻ; ứng dụng **không được giả định mọi Android có NFC**.

### 5.1. AndroidManifest.xml: quyền và feature

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <!-- Quyền NFC ở mức manifest; không phải runtime dialog
         kiểu CAMERA hoặc ACCESS_FINE_LOCATION. -->
    <uses-permission android:name="android.permission.NFC" />

    <!-- required=false nếu app có fallback nhập mã/QR. -->
    <uses-feature
        android:name="android.hardware.nfc"
        android:required="false" />

    <application>
        <!-- Khai báo Activity theo cấu trúc project thực. -->
    </application>
</manifest>
```

Nếu **NFC là chức năng bắt buộc** của sản phẩm, nhóm có thể đánh giá `required="true"` để lọc thiết bị tương thích qua phân phối ứng dụng, nhưng như vậy có thể loại nhiều máy đọc QR/nhập thủ công vẫn hữu ích. Nếu `required="false"`, code **bắt buộc** có nhánh không NFC.

`android.permission.NFC` là quyền thuộc mô hình manifest thông thường, **không dùng Activity Result runtime permission prompt cho quyền này**. Điều đó không có nghĩa app được phép đọc tất cả loại thẻ, hoạt động nền tùy ý hoặc sử dụng những APIs có entitlement/chính sách riêng.

### 5.2. Ba trạng thái capability khác nhau

```kotlin
import android.content.Context
import android.nfc.NfcAdapter

sealed interface NfcAvailability {
    data object NoHardware : NfcAvailability
    data object Disabled : NfcAvailability
    data object Ready : NfcAvailability
}

fun checkNfcAvailability(context: Context): NfcAvailability {
    val adapter = NfcAdapter.getDefaultAdapter(context)
        ?: return NfcAvailability.NoHardware
    return if (adapter.isEnabled) {
        NfcAvailability.Ready
    } else {
        NfcAvailability.Disabled
    }
}
```

| Kết quả | UX | Hành động phù hợp |
|---|---|---|
| `NoHardware` | “Thiết bị này không hỗ trợ NFC bằng API hiện có.” | Nhập mã/QR/thiết bị đọc bên ngoài |
| `Disabled` | “NFC đang tắt trên thiết bị.” | Nút người dùng tự mở Settings NFC nếu hỗ trợ |
| `Ready` | “Có thể bắt đầu quét.” | Đợi user chủ động vào màn quét và đưa tag gần anten |

`Ready` **không bảo đảm** một nhãn cụ thể đọc được. Thiết bị có thể không hỗ trợ tech của tag; anten/ốp lưng/kim loại có thể làm đọc không ổn định; nhiều thẻ chạm cùng lúc có thể gây collision; một số chế độ OS hoặc thiết bị có hạn chế khác.

### 5.3. Mở NFC Settings không đồng nghĩa bật được NFC

```kotlin
import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Intent
import android.provider.Settings

fun openNfcSettings(activity: Activity): Boolean {
    return try {
        activity.startActivity(
            Intent(Settings.ACTION_NFC_SETTINGS)
        )
        true
    } catch (error: ActivityNotFoundException) {
        false
    } catch (error: SecurityException) {
        false
    }
}
```

Chỉ gọi sau khi **user chọn “Mở cài đặt NFC”**. Không dùng API không công khai để tự bật radio thay người dùng. Một thiết bị có thể không cung cấp màn Settings theo intent này hoặc OEM tùy biến vị trí; khi quay lại Activity, **kiểm tra lại `adapter.isEnabled`**, không kết luận user đã bật NFC chỉ vì `startActivity` thành công.

### 5.4. Kiểm tra feature không thay kiểm thử tag technology

```kotlin
import android.nfc.Tag
import android.nfc.tech.IsoDep
import android.nfc.tech.Ndef
import android.nfc.tech.NfcA
import android.nfc.tech.NfcV

data class DetectedTech(
    val hasNdef: Boolean,
    val hasNfcA: Boolean,
    val hasNfcV: Boolean,
    val hasIsoDep: Boolean
)

fun detectTech(tag: Tag): DetectedTech = DetectedTech(
    hasNdef = Ndef.get(tag) != null,
    hasNfcA = NfcA.get(tag) != null,
    hasNfcV = NfcV.get(tag) != null,
    hasIsoDep = IsoDep.get(tag) != null
)
```

`Tag.techList` và các adapter `get(tag)` cho biết **công nghệ mà Android NFC service phát hiện đối với lần discovery này**. Không có NDEF có thể là thẻ chưa format, một loại tag không hỗ trợ hoặc reader đã chọn chế độ bỏ NDEF check. **Không thể kết luận chỉ từ `NfcA` rằng NDEF chắc chắn tồn tại**.

## 6. Android: Reader Mode, vòng đời Activity và I/O

Với tính năng quét nhãn ở một màn foreground, **Reader Mode** là lựa chọn thường thích hợp. So với intent dispatch, Reader Mode cho app điều khiển thời điểm quét và loại công nghệ được lắng nghe trong **Activity đang hoạt động**.

### 6.1. Reader Mode khác NFC intent dispatch

| Cơ chế | Khi phù hợp | Giới hạn cần nhớ |
|---|---|---|
| `enableReaderMode()` | Màn quét chủ động, Activity foreground | Phải disable khi pause/rời tính năng, tag callback không được block main |
| NFC intent dispatch | App mở/nhận tag qua ACTION_NDEF_DISCOVERED, TECH_DISCOVERED, TAG_DISCOVERED tùy filter | Dispatch/priority/phân giải app phụ thuộc Android và tag data |
| Foreground dispatch (legacy pattern) | App đã có luồng NFC cũ cần duy trì/tương thích | Quản lý lifecycle và pending intents, đánh giá Reader Mode cho code mới |
| HCE `HostApduService` | Thiết bị đóng vai ISO-DEP card đối với reader ngoài | **Không phải** API để đọc một NDEF tag |

`FLAG_READER_SKIP_NDEF_CHECK` có thể giảm một số thao tác discovery trong trường hợp ứng dụng **chỉ** dùng giao thức thấp, nhưng **không dùng flag này khi workflow cần `Ndef.get(tag)`/NDEF**: hệ thống có thể bỏ nhận diện NDEF và gây false “không có NDEF”.

### 6.2. Lỗi thiết kế thường gặp

```text
Activity.onCreate:
    enableReaderMode(...) một lần

User rời màn:
    không disable

Reader callback:
    network GET đồng bộ
    decode 5 MB payload trên UI
    startActivity từ callback không kiểm tra lifecycle
```

Hậu quả: callback đến cho màn không còn hoạt động, UI bị treo, tag mất kết nối và scanner kích hoạt ở thời điểm người dùng không mong muốn. Thay vào đó tách:

```text
User intent -> Foreground scanner owner
Tag callback -> background I/O (short and bounded)
Decoded result -> validate
Main thread/StateFlow -> render nếu screen/generation còn hợp lệ
Activity pause -> disable reader mode và invalidate callback cũ
```

### 6.3. Kotlin: Reader Mode gắn với một Activity

Ví dụ sau minh họa **quản lý session và generation**. Hàm `readShelfTag` và `presentResult` sẽ được định nghĩa ở mục sau hoặc ở UI layer của ứng dụng.

```kotlin
import android.nfc.NfcAdapter
import android.nfc.Tag
import androidx.activity.ComponentActivity
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

class ShelfScanActivity : ComponentActivity() {
    private val nfcAdapter: NfcAdapter? by lazy {
        NfcAdapter.getDefaultAdapter(this)
    }

    private var scanRequested = false
    private var readerEnabled = false
    private var generation = 0L

    // Gọi khi user nhấn "Quét NFC", không phải mỗi lần render.
    fun onUserTapScan() {
        scanRequested = true
        if (lifecycle.currentState.isAtLeast(
                Lifecycle.State.RESUMED
            )
        ) {
            startReaderIfPossible()
        }
    }

    override fun onResume() {
        super.onResume()
        if (scanRequested) startReaderIfPossible()
    }

    override fun onPause() {
        stopReaderTemporarily()
        super.onPause()
    }

    fun onUserLeaveScan() {
        scanRequested = false
        stopReaderTemporarily()
    }

    private fun startReaderIfPossible() {
        if (readerEnabled) return
        val adapter = nfcAdapter ?: run {
            showUnavailable("Thiết bị không hỗ trợ NFC")
            return
        }
        if (!adapter.isEnabled) {
            showUnavailable("NFC đang tắt")
            return
        }

        val thisGeneration = ++generation
        val flags =
            NfcAdapter.FLAG_READER_NFC_A or
            NfcAdapter.FLAG_READER_NFC_B or
            NfcAdapter.FLAG_READER_NFC_F or
            NfcAdapter.FLAG_READER_NFC_V

        try {
            adapter.enableReaderMode(
                this,
                NfcAdapter.ReaderCallback { tag: Tag ->
                    lifecycleScope.launch(Dispatchers.IO) {
                        val result = readShelfTag(tag)
                        withContext(Dispatchers.Main) {
                            if (scanRequested &&
                                thisGeneration == generation &&
                                lifecycle.currentState.isAtLeast(
                                    Lifecycle.State.RESUMED
                                )
                            ) {
                                presentResult(result)
                            }
                        }
                    }
                },
                flags,
                null
            )
            readerEnabled = true
        } catch (error: RuntimeException) {
            showUnavailable("Chưa bật được chế độ quét NFC")
        }
    }

    private fun stopReaderTemporarily() {
        ++generation // Bỏ qua kết quả của phiên cũ.
        if (readerEnabled) {
            try {
                nfcAdapter?.disableReaderMode(this)
            } finally {
                readerEnabled = false
            }
        }
    }

    private fun showUnavailable(message: String) {
        // Cập nhật UI state trên main; không tự mở Settings.
    }

    private fun presentResult(result: ShelfReadResult) {
        // Map kết quả sang UI / repository theo app state.
    }
}
```

**Giới hạn cố ý:**

- `ShelfReadResult` và `readShelfTag` là hàm/kiểu của bài (mục 7), không phải Android SDK.
- Ví dụ không cung cấp `setContent`/navigation/manifest Activity; bổ sung theo dự án.
- `ReaderCallback` có thể đến từ thread không phải UI; **I/O NFC là thao tác blocking** nên đưa sang dispatcher phù hợp. Không block callback bằng network hoặc DB transaction dài.
- `generation` được so sánh trên main thread; khi user rời màn, kết quả phiên cũ không được tự điều hướng lại. **Hủy coroutine không bảo đảm một lệnh NFC I/O blocking đang chạy dừng ngay**; luôn close tag connection khi thoát và giới hạn timeout hợp lý.
- `stopReaderTemporarily` nên xử lý ngoại lệ của `disableReaderMode` ở owner thực, bảo đảm không làm Activity crash khi phần cứng/OS thay đổi. Đoạn code minh họa chức năng trọng tâm, chưa là một scanner production hoàn chỉnh.
- Activity đang ở màn feature khác nhưng cùng instance cần gọi `onUserLeaveScan()`; `onPause` không phải tín hiệu duy nhất rằng user không còn muốn quét.
- Một số thiết bị hoạt động khác giữa reader flags. **Chỉ bật loại tech mà sản phẩm cần và đã kiểm thử**, thay vì mặc định mọi thẻ đều tương thích.

### 6.4. NFC intent dispatch: biết để không nhầm deep link

Trong luồng dispatch, Android có các intent như `ACTION_NDEF_DISCOVERED`, `ACTION_TECH_DISCOVERED` và `ACTION_TAG_DISCOVERED`. Ứng dụng có thể đăng ký intent filters nếu cần mở màn theo việc chạm tag. Tuy nhiên:

- Không có bảo đảm app luôn được chọn khi nhiều app cũng hỗ trợ tag/URI.
- Intent payload `Tag` là **đầu vào không tin cậy**, vẫn phải parse và xác minh.
- Không tự động xem một `ACTION_NDEF_DISCOVERED` là authentication.
- Một URL trên tag có thể kích hoạt hành vi browser/deep link; app phải kiểm tra scheme/host/path, session và quyền nghiệp vụ.
- Chế độ nền, ưu tiên intent, Android version và trạng thái khóa màn hình có thể ảnh hưởng discovery.

Với yêu cầu “nhân viên vào màn Quét rồi chạm nhãn”, Reader Mode foreground thường dễ kiểm soát trải nghiệm hơn. Với yêu cầu “chạm nhãn để mở app”, cần **thiết kế intent/deep link routing riêng**, kiểm thử trên máy thật.

## 7. Android: đọc NDEF an toàn và giải mã mã kệ

Sau khi nhận `Tag`, app phải kiểm tra **có NDEF tech không**, mở kết nối bằng `Ndef.connect()`, đọc message và **đóng kết nối trong mọi nhánh**. Đây là I/O đối với một vật ở khoảng cách gần; tag có thể được rút ra bất kỳ lúc nào.

### 7.1. Model kết quả có kiểu

```kotlin
sealed interface ShelfReadResult {
    data class Valid(
        val tagReference: String,
        val recordCount: Int
    ) : ShelfReadResult

    data object NotNdef : ShelfReadResult
    data object Empty : ShelfReadResult
    data object InvalidPayload : ShelfReadResult
    data object TagMovedAway : ShelfReadResult
    data object ReadFailure : ShelfReadResult
}
```

Không dùng `null` duy nhất cho tất cả lỗi. Khi người dùng đưa nhãn ra xa, thông điệp nên là **“Đưa điện thoại gần nhãn hơn rồi thử lại”**, còn `NotNdef` cần hướng dẫn dùng loại thẻ được hỗ trợ hoặc thiết bị đọc chuyên dụng. Cũng không dùng `Valid` như bằng chứng tag đã được backend xác thực.

### 7.2. Parser URI với allowlist

```kotlin
import android.net.Uri

private val TAG_REF_PATTERN =
    Regex("[A-Za-z0-9_-]{8,64}")

fun parseShelfTagUri(uri: Uri): String? {
    if (uri.scheme != "https") return null
    if (uri.host != "inventory.example.com") return null
    if (uri.userInfo != null) return null
    if (uri.port != -1) return null
    if (uri.query != null || uri.fragment != null) return null

    val segments = uri.pathSegments
    if (segments.size != 2 || segments[0] != "t") return null

    val reference = segments[1]
    return reference.takeIf { TAG_REF_PATTERN.matches(it) }
}
```

URI trong ví dụ có **scheme HTTPS, host chính xác, đường dẫn đúng hai segment và opaque reference giới hạn độ dài**. Điều này ngăn app tự mở các scheme như `javascript:`, `file:` hoặc `intent:` và tránh xử lý URI không thuộc sản phẩm. Tuy nhiên, validate cú pháp **chưa xác thực tag** và **chưa phân quyền truy cập kệ**. Backend phải kiểm tra mapping và tài khoản; app offline phải có policy rõ khi chưa xác minh được.

### 7.3. Hàm đọc thẻ với đóng kết nối

```kotlin
import android.nfc.FormatException
import android.nfc.Tag
import android.nfc.TagLostException
import android.nfc.tech.Ndef
import java.io.IOException

fun readShelfTag(tag: Tag): ShelfReadResult {
    val ndef = Ndef.get(tag)
        ?: return ShelfReadResult.NotNdef

    return try {
        ndef.connect()
        val message = ndef.ndefMessage
            ?: return ShelfReadResult.Empty

        // Giới hạn ứng dụng ví dụ: tối đa 8 records,
        // tối đa 2 KiB NDEF bytes và chỉ một URI hợp lệ.
        val records = message.records
        if (records.size !in 1..8) {
            return ShelfReadResult.InvalidPayload
        }
        if (message.toByteArray().size > 2 * 1024) {
            return ShelfReadResult.InvalidPayload
        }

        val validReferences = records.mapNotNull { record ->
            val uri = record.toUri() ?: return@mapNotNull null
            parseShelfTagUri(uri)
        }
        if (validReferences.size != 1) {
            return ShelfReadResult.InvalidPayload
        }

        ShelfReadResult.Valid(
            tagReference = validReferences.single(),
            recordCount = records.size
        )
    } catch (error: TagLostException) {
        ShelfReadResult.TagMovedAway
    } catch (error: FormatException) {
        ShelfReadResult.InvalidPayload
    } catch (error: IOException) {
        ShelfReadResult.ReadFailure
    } catch (error: SecurityException) {
        ShelfReadResult.ReadFailure
    } finally {
        runCatching { ndef.close() }
    }
}
```

**Ý nghĩa giới hạn:** Đây là snippet cho loại **nhãn NDEF nhỏ, đã xác định**. `Ndef.get(tag)` có thể là `null` dù tag vẫn có các giao thức thấp khác; đó không nhất thiết là thẻ giả. `message.toByteArray()` tạo bytes sau khi hệ thống đã đọc message: **đây không phải giới hạn chống cấp phát bộ nhớ trước khi parse ở tầng OS**. Với tag lớn hoặc giao thức chuyên biệt, phải có chiến lược giới hạn dữ liệu/độ dài từ command-level và kiểm tra memory; không đưa payload ngoài dự kiến vào một JSON/XML parser không giới hạn.

Hàm trên chủ động **không tự mở URL và không ghi dữ liệu nghiệp vụ**. Nó chỉ trả opaque reference cho repository thực hiện quyền/lookup. Đoạn code không yêu cầu tất cả records đều hiểu được: nhưng nếu sản phẩm chỉ cho một URI duy nhất, có thể yêu cầu `records.size == 1` hoặc kiểm tra từng record theo schema chặt hơn để tránh chấp nhận các record phụ không mong muốn.

### 7.4. Xử lý trùng quét trong một phiên

Điện thoại có thể phát hiện cùng nhãn nhiều lần khi người dùng giữ máy gần anten hoặc chạm lại. **Debounce UI không phải idempotency server**, nhưng giúp không mở 10 màn hình và không tạo 10 intent giống nhau.

```kotlin
class SessionScanDebouncer(
    private val duplicateWindowMillis: Long = 1_500L
) {
    init {
        require(duplicateWindowMillis >= 0)
    }

    private var lastReference: String? = null
    private var lastAcceptedAt = Long.MIN_VALUE

    fun shouldAccept(
        reference: String,
        nowElapsedRealtimeMillis: Long
    ): Boolean {
        val isDuplicate = reference == lastReference &&
            lastAcceptedAt != Long.MIN_VALUE &&
            nowElapsedRealtimeMillis >= lastAcceptedAt &&
            nowElapsedRealtimeMillis - lastAcceptedAt <
                duplicateWindowMillis

        if (isDuplicate) return false
        lastReference = reference
        lastAcceptedAt = nowElapsedRealtimeMillis
        return true
    }
}
```

Dùng thời gian **monotonic** như `SystemClock.elapsedRealtime()` thay vì wall clock khi debounce trong một phiên, và gọi trên **một owner đã đồng bộ** (thường main thread) vì lớp này chưa thread-safe. `duplicateWindowMillis = 1500` chỉ là giả định UX; có thể gây mất một lần chạm hợp lệ nếu người dùng muốn quét cùng nhãn hai lần liên tiếp. Với nghiệp vụ cần hai lượt quét, nên có **button “Quét lại” hoặc scan attempt ID mới**, không triệt event chỉ vì trùng mã kệ.

Một phiếu offline được tạo sau quét cần có **localID và outbox operationID ổn định**; **không** sinh operation mới mỗi lần cùng callback hoặc mỗi lần retry HTTP. Nếu người dùng thực sự tạo một lượt kiểm kê mới, đó là **intent nghiệp vụ mới** và phải phân biệt bằng ID khác.

### 7.5. Đừng coi UID của tag là khóa xác thực

`Tag.id` có thể trả ID/UID của tag tùy công nghệ; giá trị này:

- Có thể không ổn định hoặc không có trên mọi công nghệ/thẻ.
- Có thể bị sao chép/giả lập đối với một số tag/hệ thống.
- Không cho biết tài khoản được phép thao tác với kệ.
- Có thể là dữ liệu định danh thiết bị/asset cần được bảo vệ theo privacy policy.

**Không cấp quyền mở kho, thanh toán hay duyệt hàng chỉ vì đọc được UID trùng database.** Dùng cơ chế xác thực phù hợp mục đích và backend authorization. Với kệ hàng chỉ cần tăng tốc tìm kiếm, UID/opaque NDEF reference có thể là **gợi ý lookup**, không phải bằng chứng chống giả.

## 8. Android: ghi NDEF và giới hạn an toàn

Ghi NFC thay đổi **một vật lý tag** mà người khác có thể dùng. Chỉ làm khi có tính năng cấp phát nhãn, thiết bị/tag tương thích, user có quyền và đã **xác nhận ghi nội dung cụ thể**.

### 8.1. Trước khi ghi

1. Người dùng chọn **“Ghi mã kệ lên nhãn”** ở màn quản trị, không phải màn quét thông thường.
2. Backend/tầng nghiệp vụ kiểm tra **quyền cấp phát nhãn** và mã kệ hợp lệ.
3. App dựng NDEF message với schema/version và giới hạn byte.
4. Phát hiện tag có `Ndef` và writable; nếu chưa format cần cân nhắc `NdefFormatable` riêng nếu thiết bị/tag hỗ trợ.
5. Kiểm tra `getMaxSize()`/capacity và ràng buộc payload.
6. Gọi `writeNdefMessage()` từ I/O worker trong lúc tag còn gần anten.
7. **Đọc lại để xác minh** hoặc yêu cầu quy trình kiểm tra tag, rồi commit mapping quản lý nhãn theo trạng thái rõ ràng.

### 8.2. Kotlin: thao tác ghi sau khi đã xác nhận

```kotlin
import android.nfc.FormatException
import android.nfc.NdefMessage
import android.nfc.Tag
import android.nfc.TagLostException
import android.nfc.tech.Ndef
import java.io.IOException

sealed interface NdefWriteResult {
    data object Written : NdefWriteResult
    data object Unsupported : NdefWriteResult
    data object ReadOnly : NdefWriteResult
    data object TooLarge : NdefWriteResult
    data object TagMovedAway : NdefWriteResult
    data object Failed : NdefWriteResult
}

// GỌI CHỈ SAU USER CONFIRM VÀ AUTHORIZATION.
// Chạy trên I/O worker, không trên main thread.
fun writeNdefAfterConfirmation(
    tag: Tag,
    message: NdefMessage
): NdefWriteResult {
    val ndef = Ndef.get(tag)
        ?: return NdefWriteResult.Unsupported

    return try {
        ndef.connect()
        when {
            !ndef.isWritable -> NdefWriteResult.ReadOnly
            message.toByteArray().size > ndef.maxSize ->
                NdefWriteResult.TooLarge
            else -> {
                ndef.writeNdefMessage(message)
                NdefWriteResult.Written
            }
        }
    } catch (error: TagLostException) {
        NdefWriteResult.TagMovedAway
    } catch (error: FormatException) {
        NdefWriteResult.Failed
    } catch (error: IOException) {
        NdefWriteResult.Failed
    } finally {
        runCatching { ndef.close() }
    }
}
```

`Written` ở ví dụ chỉ là **lệnh ghi trả về không lỗi**. Nó **chưa xác minh** nội dung đọc lại, mapping server đã commit, tag chưa bị làm giả hoặc user đang chạm đúng nhãn dự định. Workflow thực cần **read-after-write**, xử lý tag bị rút giữa chừng, retry theo user action và trạng thái `NEEDS_VERIFICATION` nếu outcome không chắc chắn. **Không tự ghi lại liên tục** khi tag cũ/cùng mã được phát hiện.

**Khóa vĩnh viễn tag thành read-only** có thể không đảo ngược được trên một số chip/loại thẻ; không gọi `makeReadOnly()` trong thao tác quét/ghi thông thường, trừ khi sản phẩm có quy trình được duyệt và user hiểu hậu quả.

### 8.3. Giới hạn capacity, format và tình trạng tag

| Trạng thái | Hướng xử lý |
|---|---|
| Tag có NDEF và writable, đủ capacity | Ghi sau xác nhận, kiểm tra lại |
| Tag có NDEF nhưng read-only | Không ghi; đề nghị nhãn mới/quy trình quản trị |
| Tag chưa có NDEF | Chỉ thử format bằng `NdefFormatable` nếu có hỗ trợ và tính năng yêu cầu |
| Payload lớn hơn `maxSize` | Không cắt bytes tùy tiện; tạo opaque reference ngắn hơn |
| Tag mất kết nối lúc ghi | Không biết nội dung đã ghi toàn bộ chưa; đọc lại, không báo thành công |
| Nhiều thẻ gần anten | Hướng dẫn chỉ đặt một thẻ, kiểm tra target trước và sau ghi |
| Tag bị khóa/đặt mật khẩu theo chip riêng | Cần giải pháp/SDK/protocol hỗ trợ, không đoán lệnh |

**Không dùng NFC để lưu toàn bộ phiếu kiểm kê** nếu chỉ một opaque ID + database là đủ. Tag có dung lượng nhỏ, thời gian ghi hữu hạn và dễ bị chia sẻ ngoài phạm vi app.

## 9. Android: giao thức thấp, APDU và HCE không phải NDEF

### 9.1. Khi cần giao tiếp ISO-DEP

Một số tag/secure cards dùng **ISO-DEP** và trao đổi **APDU** với ứng dụng. `Ndef.get(tag)` có thể trả `null` dù tag ISO-DEP hợp lệ. Khi đó:

```text
NfcAdapter.ReaderCallback(Tag)
    -> IsoDep.get(tag)
    -> connect()
    -> transceive(command APDU của giao thức được công bố)
    -> kiểm tra response/status bytes
    -> close()
```

Không gửi `SELECT` AID hoặc APDU ngẫu nhiên tới thẻ thanh toán, thẻ ra vào hoặc thẻ của bên khác. Cần biết **giao thức, AID, khóa/quyền truy cập, version, timeout và xử lý status word**; không phải cứ nhận được bytes là đã hoàn tất giao dịch.

### 9.2. Kotlin: bộ khung giới hạn APDU

```kotlin
import android.nfc.Tag
import android.nfc.TagLostException
import android.nfc.tech.IsoDep
import java.io.IOException

sealed interface ApduResult {
    data class Response(val bytes: ByteArray) : ApduResult
    data object Unsupported : ApduResult
    data object Oversized : ApduResult
    data object Lost : ApduResult
    data object Failed : ApduResult
}

// command APDU phải thuộc giao thức được ứng dụng quản lý.
fun transceiveOwnedCard(
    tag: Tag,
    command: ByteArray
): ApduResult {
    val isoDep = IsoDep.get(tag)
        ?: return ApduResult.Unsupported

    return try {
        isoDep.connect()
        if (command.isEmpty() ||
            command.size > isoDep.maxTransceiveLength
        ) {
            ApduResult.Oversized
        } else {
            isoDep.timeout = 1_000
            ApduResult.Response(isoDep.transceive(command))
        }
    } catch (error: TagLostException) {
        ApduResult.Lost
    } catch (error: IOException) {
        ApduResult.Failed
    } finally {
        runCatching { isoDep.close() }
    }
}
```

Đây là **khung transport cho thẻ của hệ thống do ứng dụng sở hữu**, chưa phải giao thức hoàn chỉnh. Cần xác minh response length, status words, protocol version, authentication và giới hạn response; timeout phải được đo/thử trên chip thật. Nếu bảo mật đòi session key/challenge-response, không tự viết thuật toán mật mã hoặc hard-code secret trong binary mobile.

### 9.3. Android Host Card Emulation (HCE)

Android có thể hỗ trợ **Host Card Emulation** cho một số giao thức qua `HostApduService` và AID registration, tùy OS, phần cứng và giới hạn chính sách. HCE:

- Là **điện thoại trả lời APDU cho reader ngoài**, không phải điện thoại đọc NDEF tag.
- Cần thiết kế AID, service, routing và state machine cụ thể.
- Không bảo đảm **giả được UID vật lý bất kỳ** hoặc thẻ độc quyền/secure element bên thứ ba.
- Không mặc định mọi Android với reader NFC đều hỗ trợ mọi chế độ emulation.
- Nếu liên quan thanh toán, thẻ ra vào hoặc khóa bảo mật, có yêu cầu điều kiện pháp lý, bảo mật và tích hợp riêng.

Đừng chọn HCE nếu chức năng thực chỉ là **quét mã kệ**; Reader Mode + NDEF reference đơn giản và dễ kiểm thử hơn nhiều.

## 10. iOS: Core NFC, phần cứng, entitlement và session

Trên iOS, ứng dụng dùng **Core NFC** cho các dạng quét thẻ được framework hỗ trợ. Không nên lấy trải nghiệm Android làm giả định về iPhone/iPad: danh sách chip NFC có thể có, phương thức gọi API, entitlement, UI phiên quét và giới hạn background **khác nhau**.

### 10.1. Checklist trước khi bật nút “Quét NFC” trên iOS

1. Thiết bị thuộc loại iPhone/OS hỗ trợ khả năng cần dùng; **không mặc định mọi iPad có NFC reader cho app**.
2. Dự án bật capability phù hợp, ví dụ **Near Field Communication Tag Reading**, với entitlement có giá trị đúng cho use case.
3. `Info.plist` có **`NFCReaderUsageDescription`** giải thích mục đích đọc thẻ.
4. App kiểm tra **`NFCNDEFReaderSession.readingAvailable`** đối với NDEF reader.
5. Nếu dùng tech khác NDEF, xác minh `NFCTagReaderSession`, polling options, các định danh/tag hỗ trợ và entitlements tương ứng.
6. Quét được mở bằng **hành động của người dùng** trong foreground, chấp nhận UI/quy tắc do iOS quản lý.
7. Parser biết dữ liệu NDEF thuộc schema nào; **không tự mở mọi URI trong tag**.
8. Trải nghiệm có đường **nhập mã/QR** nếu model hoặc tag không tương thích.

Nếu `readingAvailable == false`, **không kết luận luôn rằng radio đang tắt như Android**; có thể do thiết bị, OS hoặc khả năng Core NFC hiện không sẵn sàng. Không thể hứa một nút “Bật NFC trong Settings” sẽ sửa được mọi trường hợp trên iOS.

### 10.2. Info.plist và entitlement

Một mục đích rõ ràng cho nhân viên kho:

```xml
<key>NFCReaderUsageDescription</key>
<string>Quét nhãn NFC tại kệ để mở đúng vị trí kiểm kê.</string>
```

Dự án cần **code signing entitlement tương ứng** được Xcode/capability hỗ trợ. Đối với Core NFC tag reading, các giá trị như quyền **NDEF/TAG reading session**, và trong những tình huống ISO 7816/FeliCa, có thể cần khai báo **select identifiers/AIDs hoặc system codes** theo tài liệu Apple và use case. **Đừng tự viết một entitlement bất kỳ rồi cho rằng iOS sẽ cấp**: cần kiểm tra Team, signing profile, deployment target và quyền mà Apple thực sự cho phép.

Để duy trì tính di động, thiết kế app-level feature flag `supportsNdefScan`/ `supportsTargetProtocol` sau khi kiểm tra capability thật, không dùng riêng một biến `isIOS`.

### 10.3. `NFCNDEFReaderSession`: đọc NDEF

`NFCNDEFReaderSession` thích hợp khi nhãn kệ đã được ghi **NDEF text/URI**. App mở session, OS quản lý giao diện quét và callback nhận các `NFCNDEFMessage`. Session có lifecycle và timeout; không phải một listener chạy mãi khi app không hoạt động.

```swift
import Foundation
import Combine
import CoreNFC

enum NdefScanState {
    case idle
    case unavailable
    case scanning
    case validReference(String)
    case invalidPayload
    case ended
}

final class NdefShelfScanner:
    NSObject, ObservableObject, NFCNDEFReaderSessionDelegate {

    @Published private(set) var state: NdefScanState = .idle
    private var session: NFCNDEFReaderSession?

    // Gọi từ UI action trên main thread.
    func start() {
        guard NFCNDEFReaderSession.readingAvailable else {
            state = .unavailable
            return
        }
        guard session == nil else { return }

        let current = NFCNDEFReaderSession(
            delegate: self,
            queue: nil,
            invalidateAfterFirstRead: true
        )
        current.alertMessage = "Đưa iPhone gần nhãn NFC của kệ."
        session = current
        state = .scanning
        current.begin()
    }

    func cancel() {
        session?.invalidate()
        session = nil
        state = .idle
    }

    func readerSession(
        _ session: NFCNDEFReaderSession,
        didDetectNDEFs messages: [NFCNDEFMessage]
    ) {
        // Chỉ parse dữ liệu, không tự mở URL/cấp quyền.
        let references = messages
            .flatMap { $0.records }
            .compactMap { record -> String? in
                guard let url = record.wellKnownTypeURIPayload()
                else { return nil }
                return parseShelfURL(url)
            }

        DispatchQueue.main.async { [weak self] in
            guard let self, self.session === session else {
                return
            }
            if references.count == 1 {
                self.state = .validReference(references[0])
            } else {
                self.state = .invalidPayload
            }
        }
    }

    func readerSession(
        _ session: NFCNDEFReaderSession,
        didInvalidateWithError error: Error
    ) {
        DispatchQueue.main.async { [weak self] in
            guard let self, self.session === session else {
                return
            }
            self.session = nil
            switch self.state {
            case .validReference, .invalidPayload:
                break // Giữ kết quả đã đọc.
            default:
                self.state = .ended
            }
        }
    }
}
```

**Ví dụ gọi `parseShelfURL`** là hàm validation thuộc ứng dụng, được định nghĩa ở mục 10.4. Trong project thật, trạng thái `ended` nên phân biệt **user cancelled, timeout, system busy, session invalidated** theo `NFCReaderError.Code` khi OS cung cấp; không hiển thị “quét lỗi” cho thao tác hủy bình thường.

**Lưu ý Swift concurrency:** delegate callback có thể không đến main thread; chỉ cập nhật `@Published` trên main. Với Swift 6 strict concurrency, cần điều chỉnh actor isolation/delegate protocol theo phiên bản Xcode/SDK sử dụng, hoặc bọc callback trong một `@MainActor` service phù hợp. Snippet tập trung vào **session ownership và revalidation**, không phải project iOS đã build được trên mọi deployment target.

Nếu `invalidateAfterFirstRead: true`, phiên sẽ tự kết thúc sau lượt đọc theo OS. Không khởi tạo session mới liên tục trong `onAppear` hoặc SwiftUI `body`, và không tự điều hướng sang một phiếu khác khi callback thuộc request/screen đã đóng.

### 10.4. Swift: xác thực cú pháp URL trước khi tra cứu

```swift
import Foundation

func parseShelfURL(_ url: URL) -> String? {
    guard let parts = URLComponents(
        url: url,
        resolvingAgainstBaseURL: false
    ) else { return nil }

    guard parts.scheme?.lowercased() == "https",
          parts.host?.lowercased() == "inventory.example.com",
          parts.user == nil,
          parts.password == nil,
          parts.port == nil,
          parts.query == nil,
          parts.fragment == nil else {
        return nil
    }

    let segments = parts.path.split(separator: "/")
    guard segments.count == 2,
          segments[0] == "t" else { return nil }

    let reference = String(segments[1])
    let allowed = CharacterSet(
        charactersIn:
            "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"
    )
    guard (8...64).contains(reference.count),
          reference.unicodeScalars.allSatisfy({
              allowed.contains($0)
          }) else {
        return nil
    }
    return reference
}
```

Kết quả `String?` chỉ là **opaque reference đã qua validate cú pháp**. Ứng dụng còn phải:

- Kiểm tra mã này thuộc account/tenant nào và user có quyền không.
- Không tự mở URL ngoài app hoặc dùng tag làm authentication.
- Khi offline, không nói “đã xác thực nhãn chính hãng” nếu chỉ có dữ liệu cache không có bảo đảm cryptographic.
- Giới hạn record count/payload bytes theo sản phẩm để tránh dữ liệu NDEF quá lớn hoặc nhiều records gây tiêu thụ tài nguyên.

### 10.5. SwiftUI: dùng view model/session owner, không chạy NFC trong `body`

```swift
import SwiftUI

struct ShelfNfcScanView: View {
    @StateObject private var scanner = NdefShelfScanner()

    var body: some View {
        VStack(spacing: 12) {
            switch scanner.state {
            case .idle:
                Text("Chọn Quét để đọc nhãn NFC.")
            case .unavailable:
                Text("Thiết bị không hỗ trợ quét NFC theo yêu cầu.")
            case .scanning:
                Text("Đang chờ nhãn NFC…")
            case .validReference:
                Text("Đã đọc mã nhãn. Cần xác minh kệ.")
            case .invalidPayload:
                Text("Nhãn không đúng định dạng ứng dụng.")
            case .ended:
                Text("Phiên quét đã kết thúc.")
            }
            Button("Quét NFC") {
                scanner.start()
            }
            Button("Hủy quét") {
                scanner.cancel()
            }
            Button("Nhập mã thủ công") {
                // Điều hướng tới form nhập mã.
            }
        }
        .onDisappear {
            scanner.cancel()
        }
    }
}
```

Đây là ví dụ **hiển thị và sở hữu phiên quét**, chưa kết nối repository. Màn thực phải tránh gọi `cancel()` làm mất kết quả đã người dùng xác nhận; sau `validReference`, repository mới xử lý lookup/authorization, và status có thể chuyển sang `NeedsNetwork` hoặc `NeedsUserConfirmation`.

**Quan trọng:** với iPad hoặc iPhone không có reader capability, **đừng chỉ ẩn cả tính năng kiểm kê**. Cung cấp nhập mã/QR hoặc thiết bị đọc tương thích mà sản phẩm đã kiểm chứng.

## 11. iOS: `NFCTagReaderSession` và các tag không thuần NDEF

`NFCNDEFReaderSession` không phải đáp án cho tất cả thẻ. Một hệ thống dùng ISO 15693, FeliCa hoặc ISO 7816 có thể cần **`NFCTagReaderSession`**, lựa chọn polling và giao thức/entitlement cụ thể.

### 11.1. Khi nào dùng Tag Reader Session?

| Tình huống | API hướng tới | Điều phải xác minh |
|---|---|---|
| Đọc NDEF text/URI | `NFCNDEFReaderSession` | readingAvailable, usage description, entitlement |
| Đọc ISO 15693 block/command | `NFCTagReaderSession` + `NFCISO15693Tag` | Tag type, command, OS/device |
| Giao tiếp ISO 7816 smart card | `NFCTagReaderSession` + `NFCISO7816Tag` | Supported AIDs/entitlements, APDU contract |
| Giao tiếp FeliCa | `NFCTagReaderSession` + `NFCFeliCaTag` | Supported system codes, chip/entitlement |
| Một số MIFARE-related tags | Core NFC supported MIFARE APIs khi được phép | Không giả định mọi biến thể như MIFARE Classic |

Ví dụ lược đồ logic cho `NFCTagReaderSession`:

```text
User taps Scan specific tag
    -> check supported session capability
    -> create NFCTagReaderSession with polling options
    -> begin, OS sheet appears
    -> didDetect tags[]
    -> if multiple tags, ask user present one tag
    -> connect(to: selectedTag)
    -> switch supported NFC tag family
    -> issue ONLY documented commands for owned protocol
    -> validate response, close/invalidate session
```

**Không gửi APDU bất kỳ tới thẻ ngân hàng/hộ chiếu/thẻ ra vào của bên thứ ba.** Với ISO 7816, mục đích có thể yêu cầu entitlement `select-identifiers`; với FeliCa, `systemcodes`. Kiểm tra tài liệu Apple và cấu hình thực tế trước khi chốt phương án; cấp entitlement không đồng nghĩa đủ quyền kinh doanh/sở hữu đối với nội dung bên trong một thẻ.

### 11.2. Ghi NDEF trên iOS

Core NFC hỗ trợ thao tác **đọc/ghi NDEF** trong những trường hợp tag và session/API được hỗ trợ. Luồng ghi phải:

1. User chủ động chọn cấp phát nhãn và xác nhận payload.
2. Kiểm tra session/tag capability, writable status và capacity.
3. Kết nối tới tag phù hợp với API session.
4. Gửi write request, xử lý lỗi khi tag rời anten.
5. Đọc lại xác minh, đối chiếu payload và cập nhật trạng thái provisioning.

Các API như `NFCNDEFTag.queryNDEFStatus` và `writeNDEF` nằm trong workflow đó. Đừng giả định có thể ghi lên mọi NDEF tag ở mọi iPhone, hoặc biến một tag chỉ đọc thành writable. Các trường hợp format, lock và tag technology riêng có giới hạn khác nhau.

### 11.3. Card emulation và NFC & Secure Element trên iOS

**Core NFC tag reading không phải một API giả lập thẻ tùy ý.** Các chức năng payment, access keys, secure element và card emulation trên iOS có thể yêu cầu **chương trình tích hợp, entitlement, vùng triển khai, phần cứng, chính sách App Store và API khác**. Những khả năng này có thể phát triển theo các bản OS/chính sách mới; không đưa ra khẳng định bất biến kiểu **“iOS luôn cấm mọi hình thức card emulation”**, cũng không hứa **“mọi app iOS đều có thể thay thế thẻ ra vào”**.

Nếu use case cần điện thoại đóng vai thẻ trước một terminal ngoài, đội kỹ thuật phải **xác minh phương án theo đúng platform/region/program/API** trước khi đưa vào backlog, làm POC trên thiết bị thật và có security/legal review. Với **quét nhãn kệ**, NDEF reader là bài toán khác và đơn giản hơn.

### 11.4. NFC scan session và nền ứng dụng

Một Core NFC session thông thường có thể kết thúc khi user cancel, timeout, app không còn đủ foreground state hoặc OS invalidate. **Không kỳ vọng scanner vẫn chạy liên tục** sau khi khóa màn hình, rời app hoặc scene bị hủy.

Quy tắc thiết kế:

- `start()` thuộc **hành động user**, không thuộc SwiftUI `body`.
- Giữ session owner sống trong khoảng quét; không tạo mới ở mỗi render.
- `onDisappear`/scene lifecycle chủ động invalidate khi phù hợp.
- Phân biệt **cancelled** với **read failed**.
- Nếu app trở lại active, cho user bấm **Quét lại**, không tự mở session mới ngoài ý muốn.
- Callback cũ không được cập nhật một screen/account mới nếu generation đã đổi.

## 12. Kiến trúc đa nền tảng: tách capability, phiên quét và nghiệp vụ

Một ứng dụng dùng Kotlin/Swift gốc, Flutter, React Native hoặc Kotlin Multiplatform đều nên tách **cách gọi NFC của OS** khỏi **cách hiểu mã nhãn của nghiệp vụ**.

### 12.1. Các ranh giới có trách nhiệm riêng

```mermaid
flowchart TD
    VIEW["UI: Quét NFC / Nhập mã"] --> USE["ScanShelf use case"]
    USE --> PORT["NfcScanPort: capability + scan result"]
    PORT --> ANDROID["Android NfcAdapter / Reader Mode"]
    PORT --> IOS["iOS Core NFC / reader session"]
    USE --> PARSER["Trusted schema parser"]
    PARSER --> LOOKUP["Shelf repository + account-scoped mapping"]
    LOOKUP --> LOCAL["Local DB + outbox"]
    LOOKUP --> REMOTE["Backend authorization + revision"]
    LOCAL --> UISTATE["UI state: local/verified/needs-network"]
    REMOTE --> UISTATE
```

Trên một platform không có NFC capability, `NfcScanPort` có thể trả **`UnsupportedDevice`**. UI chuyển sang **nhập mã hoặc QR**, không phải ném `NotImplementedError` rồi chặn cả chức năng kiểm kê.

### 12.2. Contract cấp ứng dụng

```kotlin
// Interface mô tả use case, không phải SDK Android/iOS.
sealed interface NfcScanCapability {
    data object Supported : NfcScanCapability
    data object Disabled : NfcScanCapability
    data object Unsupported : NfcScanCapability
    data object Unknown : NfcScanCapability
}

sealed interface ShelfScanOutcome {
    data class ReadReference(
        val opaqueReference: String
    ) : ShelfScanOutcome

    data object Cancelled : ShelfScanOutcome
    data object UnsupportedTag : ShelfScanOutcome
    data object InvalidTagData : ShelfScanOutcome
    data object TagLost : ShelfScanOutcome
    data object TemporarilyUnavailable : ShelfScanOutcome
}

interface ShelfTagScanner {
    suspend fun queryCapability(): NfcScanCapability
    suspend fun scanOnce(): ShelfScanOutcome
}
```

**Đây là domain port, không phải một API có sẵn**. Đối với Android Reader Mode, `scanOnce()` có thể được hiện thực bằng `suspendCancellableCoroutine` gắn callback và lifecycle. Trên iOS, Core NFC delegate/session có thể được bọc thành async interface nhưng vẫn phải chạy **user-initiated foreground session**. Cancellation phải invalidate đúng session, không hủy tùy tiện việc lưu phiếu đã commit.

Không ép các platform khác nhau trả một boolean `nfcEnabled` chung:

- Android có thể phân biệt **không có phần cứng** và **adapter bị tắt**.
- iOS Core NFC có thể chỉ cho biết **reader availability** theo API/thiết bị; không nhất thiết có UI bật NFC tương đương.
- Giao thức đặc biệt có thể yêu cầu entitlement riêng dù quét NDEF được.
- NFC scanning trong foreground có thể được hỗ trợ nhưng generic card emulation thì không.

Nếu một port làm mất những khác biệt này, UX có thể hướng dẫn sai người dùng.

### 12.3. Native hay cross-platform?

| Tiêu chí | Native Android/iOS | Flutter/React Native/Shared Kotlin |
|---|---|---|
| Truy cập Reader Mode/Core NFC mới | Gọi SDK trực tiếp | Phụ thuộc native bridge/plugin cập nhật |
| Vòng đời/scene/Activity | Chủ động kiểm soát | Vẫn phải bridge vòng đời đúng |
| NDEF reader phổ biến | Dễ triển khai theo OS riêng | Có thể chia sẻ UX/parser qua plugin |
| ISO-DEP/tag chuyên biệt | Có SDK và API native cụ thể | Dễ gặp thiếu API hoặc khác biệt mapping |
| Entitlement/manifest | Cấu hình trực tiếp | Plugin không thay thế signing/entitlement |
| Test thiết bị và thẻ thật | Bắt buộc | **Vẫn bắt buộc** |
| UI fallback và offline repository | Theo từng app | Có thể chia sẻ phần lớn domain contract |

**Khuyến nghị theo bản chất chức năng:** nếu chỉ quét NDEF URI đơn giản, một bridge được bảo trì tốt có thể đủ; nếu dự án cần ISO-DEP, chip độc quyền, APDU, provisioning/ghi và chạy trên tập thiết bị cụ thể, nên làm **native proof of concept sớm**. Đừng quyết định công nghệ chỉ từ một demo quét một tag trên một máy.

### 12.4. Proof of concept nên kiểm chứng điều gì?

Định nghĩa kết quả POC có thể quan sát:

- Từng mẫu điện thoại đọc **đúng loại tag sản phẩm dự định phát hành**.
- Đọc được thông tin đầy đủ (NDEF/tech/APDU) theo contract, không chỉ nhận thấy “NFC detected”.
- Tag có/không có NDEF được phân biệt đúng.
- iPhone reader session hoạt động với entitlement và Info.plist của bản build có signing thật.
- Android reader mode kết thúc khi Activity pause và không tạo callback sai màn.
- Tỷ lệ tag lost, thời gian đọc, lỗi do kim loại/ốp lưng được ghi nhận.
- Không có kỹ thuật vượt security/entitlement hoặc yêu cầu quyền OS trái mục đích.
- Có fallback nếu thiết bị/tag không hỗ trợ.

## 13. Offline-first: quét tag không đồng nghĩa máy chủ đã xác nhận

Ứng dụng kiểm kê có thể không có mạng tại kệ. NFC giúp lấy một **mã tham chiếu nhanh**, nhưng quyền nghiệp vụ và trạng thái dữ liệu có thể vẫn cần server.

### 13.1. Ba mức hiểu biết về tag

| Trạng thái | App biết điều gì? | Có thể nói gì với người dùng? |
|---|---|---|
| `ReadLocally` | Đọc được payload có format đúng | “Đã đọc mã nhãn” |
| `MappedFromLocalCache` | Có mapping kệ trong DB của đúng account | “Đã tìm thấy kệ trong dữ liệu trên thiết bị” |
| `VerifiedByServer` | Backend xác nhận mapping, quyền và revision theo contract | “Đã xác minh với máy chủ” |

Nếu offline và chỉ có mapping cũ, **không** hiển thị “Nhãn chính hãng/đã xác thực” chỉ vì mã tham chiếu khớp cache. Có thể cho **tạo nháp kiểm kê offline** theo chính sách, nhưng đánh dấu **chờ xác minh/đồng bộ**, không được thực hiện tác vụ an ninh hoặc thanh toán chỉ từ dữ liệu không bảo đảm.

### 13.2. Dòng dữ liệu quét → tạo phiếu

```text
NFC read:
    raw NDEF URI
        -> syntax-validated tag reference
        -> account-scoped local shelf mapping
        -> user confirms item count
        -> DB transaction:
              inventory draft/form
              outbox operation with stable operationID
        -> UI: "Đã lưu trên thiết bị — Chờ đồng bộ"

When network available:
    worker reads correct account's outbox
        -> backend validates tag mapping + authorization
        -> server ACK / conflict / invalid reference
        -> DB updates precise operation state
```

Mã tag **không phải operation ID**. Một nhãn kệ có thể được quét ở nhiều ca kiểm kê. Nếu dùng tag reference làm idempotency key cho mọi phiếu, các lượt làm việc hợp lệ sau có thể bị nuốt mất. Sinh **scan attempt ID** và **operation ID** riêng theo user intent; backend cần idempotency cho cùng operation được retry.

### 13.3. Tránh ghi đè công việc khi quét sai kệ

Nếu người dùng quét tag thuộc kệ khác trong khi đang nhập phiếu:

1. Không tự thay toàn bộ `currentShelfID` nếu form đã có dữ liệu chưa lưu.
2. Hiển thị rõ kệ hiện tại và mã kệ vừa phát hiện; yêu cầu xác nhận đổi kệ.
3. Nếu form đang pending, giữ local DB/outbox chứ không tự xóa.
4. Nếu account không có quyền với kệ mới, từ chối mở theo policy, **không trộn dữ liệu của hai kệ**.
5. Một callback trùng từ cùng tag không được mở lại modal liên tục.

**NFC là một nguồn input như QR hoặc ô nhập mã**, không phải cơ chế bypass validation của form.

### 13.4. Backend không thể tin tag reference do client gửi

```text
POST /inventory-forms
Authorization: Bearer <account-token>
Idempotency-Key: operation-opaque-id
Body:
    shelfReference = "8f3a7b2c"
    quantity = 12
    localFormID = "local-129"
```

Server phải kiểm tra account/tenant, shelf mapping, quyền sửa, trạng thái kệ, dữ liệu đầu vào, revision và operation idempotency. **Không coi “đến từ NFC” là bằng chứng đáng tin**: payload của tag có thể được nhập lại bằng tay hoặc tạo giả trong một ứng dụng khác.

### 13.5. Kết quả quét đến muộn và đổi tài khoản

```text
T0: Account A chọn Quét NFC.
T1: Scanner nhận tag, bắt đầu local lookup A.
T2: User logout A và login B.
T3: Lookup A trả kết quả.
```

**Không được** mở phiếu A trong màn B hoặc lưu reference của A vào outbox B. Gắn **account scope + request/session generation** cho luồng quét, hủy/không publish khi owner đã thay đổi. Adapter NFC có thể không biết account, nhưng use case/repository bắt buộc biết **phiên nghiệp vụ hiện tại**.

### 13.6. Gắn NFC vào form khi iOS/Android có tính năng khác nhau

Giữ một input chung:

```text
ShelfReferenceInput:
    source = NFC | QR | MANUAL
    value = opaque reference
    verified = NONE | LOCAL_MAPPING | SERVER_CONFIRMED
    accountScope = current account
```

Sau bước chuẩn hóa và xác minh, domain use case **không cần biết** reference đến từ NFC hay QR để quyết định quyền nghiệp vụ. Tuy nhiên, nếu giao dịch cần **bằng chứng chạm vật lý** với mức bảo mật cao, phải dùng giao thức cryptographic phù hợp; **không tự coi `source=NFC` là bằng chứng chống giả**.

## 14. Mô hình đe dọa: NFC tag là đầu vào không tin cậy

NFC thường có khoảng cách truyền ngắn, nhưng **khoảng cách ngắn không đồng nghĩa an toàn**. Một nhãn có thể bị dán chồng, thay thế, sao chép, hoặc đọc bởi thiết bị khác. Tác vụ quét còn có thể mở deeplink ngoài ý muốn nếu app tin payload.

### 14.1. Các rủi ro chính

| Rủi ro | Ví dụ | Biện pháp |
|---|---|---|
| **Tag clone** | Sao chép cùng NDEF URI sang nhãn khác | Không dùng UID/URI làm authentication; cần giao thức chống giả nếu nghiệp vụ đòi |
| **Replay** | Gửi lại credential/thao tác từ lần trước | Challenge/nonce/session binding và server verification |
| **Malicious URL** | Tag dẫn tới domain gần giống thật hoặc scheme lạ | Strict scheme/host/path allowlist, không auto-open |
| **Oversized/malformed payload** | Bản ghi bất thường, quá nhiều records | Bounded parser, timeout, kiểm tra schema |
| **Cross-account leak** | Tag kệ A mở dữ liệu A trong phiên B | Auth gate, account-scoped DB/cache |
| **Unauthorized writing** | Nhân viên thường ghi đè nhãn kệ | Chức năng cấp phát có role/confirmation, audit |
| **Lost tag during write** | Dữ liệu ghi dở, mapping sai | Read-after-write, trạng thái NeedsVerification |
| **Relay/physical proximity assumption** | Giao thức có thể bị kéo dài hoặc giả lập | Không dùng khoảng cách làm bằng chứng vị trí tuyệt đối |
| **Hard-coded key** | Secret xác thực tag nằm trong binary | Key management, backend secure design |
| **Unbounded scans** | Callback hàng trăm lần làm tạo phiếu trùng | Debounce UI + operation idempotency |

### 14.2. NDEF URI không được tự động thực thi hành động

Khi quét nội dung không đáng tin, không:

- Tự mở trang đăng nhập ngoài allowlist.
- Dùng URI để tự gọi POST/xóa dữ liệu/đổi tài khoản.
- Thực thi lệnh, JavaScript, intent URI hoặc file path từ thẻ.
- Gửi raw tag content đầy đủ lên analytics, crash logs hoặc endpoint không thuộc sản phẩm.
- Bỏ qua HTTPS/TLS verification chỉ vì mục tiêu là “mã kệ nội bộ”.

App phải parse data **trước** khi điều hướng, kiểm tra quyền và yêu cầu user confirmation đối với hành động tạo/sửa quan trọng.

### 14.3. Khi cần tag chống giả thực sự

Với kho giá trị cao hoặc kiểm soát cửa:

1. Xác định attacker có thể sở hữu điện thoại NFC, ghi lại giao tiếp, mua tag giống thật hoặc sao chép NDEF không.
2. Chọn tag/secure element có **khả năng mật mã phù hợp**, không chỉ UID “không thể đổi” theo lời quảng cáo.
3. Dùng **challenge-response/nonce hoặc dữ liệu xác thực động** được thiết kế bởi đội bảo mật.
4. Kiểm tra server-side identity, quyền người dùng, thời gian và chống replay.
5. Định nghĩa hành vi offline: nhiều giao thức xác minh an toàn **không thể hoạt động hoàn toàn offline** nếu cần server xác nhận freshness/revocation.
6. Kiểm thử chống clone/replay/relay và làm security review trước phát hành.

Không tự tạo thuật toán mã hóa dựa trên XOR/CRC của UID hay một HMAC key hard-coded trong app và gọi đó là **anti-cloning**. Nếu không có hạ tầng cryptographic phù hợp, hãy **hạ mức cam kết nghiệp vụ**: “mã giúp tìm kệ”, không phải “mã chứng minh nhãn chính hãng”.

### 14.4. Quyền riêng tư và dữ liệu NFC

Một tag reference có thể liên kết tới vị trí kho, nhân viên, thời gian quét hoặc tài sản nhạy cảm. Vì vậy:

- Chỉ lưu những trường cần thiết cho mục đích kiểm kê.
- Không ghi UID/giá trị tag thô vào log analytics công khai.
- Gắn local scan history đúng account/tenant và retention policy.
- Nếu cần chứng minh thao tác kiểm kê, backend nên ghi audit theo operation/authorization thay vì chỉ tin ID tag.
- Không gửi vị trí GPS trong request NFC nếu không cần và chưa có quyền/chấp thuận phù hợp.
- Khi user yêu cầu xóa dữ liệu, xem cả DB, cache, outbox, logs, backups và server theo policy, không chỉ xóa `lastTagId` trong ViewModel.

## 15. Chọn nhãn và thiết bị: compatibility matrix trước khi phát hành

Một nhãn ghi **“NFC compatible”** trên bao bì không đủ để kết luận ứng dụng của bạn sẽ đọc được trên mọi điện thoại. Phải quyết định **tag family, NDEF capacity, tốc độ, môi trường vật lý, khả năng ghi, chống giả và ngân sách** theo nhu cầu.

### 15.1. Chọn theo use case, không theo tên thương mại

| Nhu cầu | Cân nhắc | Ví dụ hướng triển khai |
|---|---|---|
| Chạm để mở thông tin kệ | URI hoặc opaque ID ngắn, dễ đọc trên nhiều máy | NDEF tag tương thích với Android/iOS đã kiểm thử |
| Ghi nhãn mới tại kho | Writable, capacity, read-after-write, provisioning | App quản trị riêng với role |
| Giao tiếp thẻ công nghiệp | ISO 15693/tech-specific commands | POC `NfcV`/Core NFC ISO15693 |
| Đọc thẻ smart card độc quyền | ISO-DEP/APDU, entitlement, secret/key management | Chỉ tích hợp theo contract được cấp |
| Kiểm đếm nhiều kiện ở khoảng cách mét | NFC thường không đáp ứng | Đánh giá UHF RFID reader chuyên dụng |
| Chống làm giả nhãn có giá trị | Cần protocol xác thực động | Secure tag/crypto/backend, security review |
| Người dùng có máy không NFC | Không có reader API | QR hoặc nhập mã, handheld scanner ngoài |

**Tính khả dụng của một loại chip có thể khác giữa Android và iPhone**. Chọn chip vì “điện thoại đồng nghiệp đọc được” không đủ cho hợp đồng mua hàng hoặc kế hoạch phát hành hàng loạt.

### 15.2. Ma trận thử nghiệm cần ghi theo SKU thiết bị

| Trục | Giá trị mẫu cần thử | Kết quả thu thập |
|---|---|---|
| Platform | Android, iOS | SDK API nào thực thi |
| Model + OS | Các model thực tế của nhân viên, OS versions | Feature availability |
| Tag type | NDEF Type 2/4/5 hoặc tech được chọn | Detect, read/write, tag lost |
| NDEF record | URI, text, multi-record, không NDEF | Parser và thông báo lỗi |
| Mounting | Trên carton, trên thép, gần dây điện | Khoảng cách/vị trí quét |
| Ốp điện thoại | Không ốp, ốp dày, ốp kim loại | Detection latency |
| Tag placement | Mặt trước, mặt sau, nhiều tag kề nhau | Phát hiện sai/multiple tags |
| Operating state | Màn quét foreground, app background, screen lock | Session/lifecycle |
| Connectivity | Wi-Fi, mạng di động, offline | Mapping/authorization outcome |
| Power conditions | Pin thấp, background restrictions | Timeout/retry/session stability |

Ma trận chỉ mang tính **khung phương pháp**, không khẳng định một kiểu nhãn sẽ tương thích với bất kỳ model nào khi chưa có kết quả đo.

### 15.3. Kim loại và vị trí anten có thể quyết định thành công

Nhãn đặt trực tiếp trên bề mặt kim loại có thể hoạt động kém nếu không được thiết kế **on-metal**. Ốp lưng kim loại, pin/nam châm phụ kiện, tag quá nhỏ hoặc vị trí anten ở mép khác nhau cũng ảnh hưởng. UX nên:

- Hiển thị **“Chạm phần có anten NFC của điện thoại gần nhãn”** và hình hướng dẫn theo sản phẩm nếu có.
- Cho phép quét lại sau tag lost, không báo nhãn hỏng ngay.
- Với nhiều nhãn kề nhau, yêu cầu đưa **một nhãn** vào vùng đọc.
- Đo kết quả trên **thiết bị đích** với nhãn đã dán lên vật liệu thật, không chỉ cầm tag rời trên bàn.
- Nếu tỷ lệ lỗi cao, đổi loại nhãn/anten/placement thay vì tăng timeout vô hạn.

### 15.4. Chọn NDEF capacity và nội dung

Kích thước tag tính theo **NDEF bytes lưu được**, không phải số ký tự Unicode đơn giản. Một URI được nén theo quy tắc NDEF vẫn có overhead record; payload chứa tiếng Việt UTF-8 có kích thước bytes khác số ký tự. Dùng **`NdefMessage.toByteArray().size`** hoặc API đo thực của platform và kiểm tra tag capacity trước khi ghi.

```text
Giả sử tag A báo max NDEF size = 128 bytes.
Message đã encode thực tế = 64 bytes.

64 <= 128 => Đủ theo kiểm tra capacity cơ bản.

Nhưng vẫn cần:
    tag writable? format phù hợp? chip/OS support?
    user có quyền ghi? kết nối ổn định?
    read-after-write xác minh?
```

**Không cắt chuỗi URI còn 128 ký tự rồi coi chắc chắn vừa tag 128 bytes.** NDEF header, encoding, URI prefix và kỹ thuật tag quyết định dung lượng thực tế.

### 15.5. Có nên ghi toàn bộ thông tin hàng hóa lên NFC?

Thường **không cần**. Nếu lưu SKU, giá, vị trí, thời gian kiểm kê, email nhân viên và tồn kho lên một nhãn có thể đọc công khai, dữ liệu sẽ:

- Trở nên cũ khi backend cập nhật.
- Có thể lộ thông tin doanh nghiệp.
- Khó kiểm soát quyền, xóa/thu hồi và đồng bộ.
- Bị giới hạn bởi tag capacity.

Một **opaque reference + backend mapping/local offline cache có policy** thường dễ quản trị hơn. Với trường hợp offline độc lập hoàn toàn, phải định nghĩa dữ liệu nào được chấp nhận **không cần server** và security implications của nhãn có thể bị sao chép.

## 16. Trạng thái UI khi quét NFC

Để người dùng hiểu chuyện gì xảy ra, UI nên có các trạng thái đủ phân biệt, **không chỉ một spinner “Scanning…”**.

### 16.1. Bảng trạng thái và hành động

| Trạng thái | Thông điệp ví dụ | Hành động |
|---|---|---|
| `UnsupportedDevice` | “Thiết bị này không hỗ trợ quét NFC phù hợp.” | Nhập mã/QR |
| `NfcDisabled` (Android) | “NFC đang tắt.” | Mở NFC Settings theo user action |
| `ReaderUnavailable` | “Hiện chưa mở được phiên quét.” | Thử lại hoặc fallback |
| `ReadyToScan` | “Đưa điện thoại gần nhãn NFC của kệ.” | Hủy/nhập tay |
| `Reading` | “Đang đọc nhãn…” | Giữ gần anten, có timeout |
| `TagLost` | “Đã mất kết nối với nhãn.” | Chạm lại |
| `UnsupportedTag` | “Nhãn này chưa dùng được với ứng dụng.” | Chọn nhãn đúng chuẩn |
| `InvalidPayload` | “Nhãn không có dữ liệu đúng định dạng.” | Dùng mã thủ công/báo quản trị |
| `ReadReference` | “Đã đọc mã nhãn.” | Xác minh kệ |
| `NeedsNetwork` | “Đã đọc nhãn; cần mạng để xác minh.” | Xem nháp offline theo policy |
| `Verified` | “Kệ đã được xác minh.” | Mở danh sách kệ |
| `Forbidden` | “Tài khoản không có quyền truy cập kệ này.” | Quay lại/liên hệ quản trị |
| `Cancelled` | “Đã hủy quét.” | Không hiển thị lỗi đỏ |

Trên iOS, **`ReaderUnavailable` không phải đồng nghĩa NFC disabled**. Nếu OS không đưa ra cài đặt bật NFC tương ứng, không đặt nút “Bật NFC” giả.

### 16.2. Trạng thái ở ba cấp độ

| Cấp độ | Ví dụ | Vì sao |
|---|---|---|
| **Capability banner** | “Thiết bị không hỗ trợ NFC” | Người dùng chọn giải pháp thay |
| **Scan session view** | “Đang chờ nhãn / Đã hủy / Thẻ mất kết nối” | Chỉ mô tả quá trình đọc |
| **Business result** | “Kệ chưa xác minh / Không có quyền / Đã lưu phiếu local” | Phân biệt NFC với nghiệp vụ |

Đừng gộp **NFC đọc thành công** với **phiếu đã lưu lên server**. Một tag có thể đọc hoàn toàn offline, nhưng mapping stale hoặc outbox còn pending.

### 16.3. Màn quét gợi ý

```text
┌────────────────────────────────────────────────────┐
│ Quét NFC để chọn kệ                               │
│                                                    │
│ Đưa điện thoại gần nhãn NFC.                       │
│ Một số thiết bị có anten ở vị trí khác nhau.        │
│                                                    │
│                  [Đang chờ nhãn]                    │
│                                                    │
│ [Hủy quét]         [Nhập mã kệ thủ công]            │
│                                                    │
│ Sau khi quét, ứng dụng sẽ kiểm tra kệ và quyền      │
│ truy cập của tài khoản hiện tại.                   │
└────────────────────────────────────────────────────┘
```

Sau khi phát hiện URI đúng schema:

```text
┌────────────────────────────────────────────────────┐
│ Đã đọc nhãn kệ                                    │
│                                                    │
│ Mã tham chiếu: 8f3a7b2c                           │
│ Kệ từ dữ liệu trên máy: Kho A / Kệ 17              │
│ Trạng thái: Chưa xác minh với máy chủ (offline)    │
│                                                    │
│ [Mở nháp kiểm kê]    [Quét lại]                    │
│                                                    │
│ Không dùng thông tin này để xác nhận bảo mật       │
│ khi chưa được máy chủ kiểm tra.                    │
└────────────────────────────────────────────────────┘
```

Đây là bố cục **minh họa**, không áp đặt một kích thước cố định. Trong sản phẩm thật, mã tham chiếu có thể không cần hiển thị đầy đủ nếu gây rối/nhạy cảm; cho user xem **tên kệ** thân thiện sau lookup được phép.

### 16.4. Accessibility và bản địa hóa

- Có nhãn **bằng chữ**, không chỉ biểu tượng NFC chuyển màu xanh.
- TalkBack/VoiceOver cần đọc “Đang chờ nhãn” và thông báo khi phát hiện thành công **một cách có kiểm soát**, không đọc mỗi lần callback trùng.
- Nút **Hủy** và **Nhập mã thủ công** phải luôn có thể tiếp cận khi scanner không hoạt động.
- Hỗ trợ tăng cỡ chữ, Dynamic Type/font scaling, màn nhỏ và landscape.
- Không dùng rung/âm thanh làm thông tin duy nhất; user có thể tắt âm/rung hoặc có nhu cầu tiếp cận riêng.
- Phân biệt **thẻ bị mất kết nối**, **thẻ không hỗ trợ** và **tài khoản không có quyền** bằng ngôn ngữ dễ hiểu.
- Không tự mở URL hoặc thay màn hình bất ngờ khi user đang tương tác với nội dung khác.
- Khi đa ngôn ngữ, dịch label bằng Android string resources hoặc iOS String Catalog, không hiển thị exception raw.

### 16.5. Hướng dẫn người dùng khi quét thất bại

Nên bắt đầu từ thao tác đơn giản:

1. Đưa điện thoại gần nhãn hơn và giữ ổn định một chút.
2. Thử vị trí anten NFC phù hợp với mẫu thiết bị.
3. Bỏ bớt ốp kim loại hoặc đưa nhãn ra khỏi bề mặt kim loại nếu quy trình cho phép.
4. Xác nhận NFC đã bật trên Android; iOS kiểm tra phiên quét khả dụng.
5. Nếu tag không NDEF hoặc sai chip, dùng nhãn/thiết bị được hỗ trợ.
6. Có thể nhập mã hoặc quét QR thay thế khi chính sách nghiệp vụ cho phép.

Không hướng dẫn nhân viên **tắt các biện pháp bảo mật OS, root/jailbreak hoặc cài ứng dụng không rõ nguồn** để “mở khóa NFC”.

## 17. Hiệu năng, độ tin cậy và điện năng

NFC không tốn giống stream GPS/camera liên tục, nhưng session, I/O blocking, retry và tương tác anten vẫn cần kiểm soát để tránh pin hao, lag UI và báo lỗi giả.

### 17.1. Giữ phiên quét ngắn và có chủ đích

- Chỉ enable reader khi người dùng vào màn/nhấn nút quét.
- Disable/invalidate khi rời màn hoặc activity/scene không còn thích hợp.
- Không chạy NFC I/O trên UI/main thread.
- Giới hạn timeouts và retries; tag lost không phải lý do mở 100 phiên quét nền.
- Không tải thêm dữ liệu mạng **trong lúc giữ kết nối tag** nếu có thể đóng tag sau khi lấy opaque ID.
- Đọc một lần đủ, đóng `Ndef`/`IsoDep` bằng `finally`; giảm lỗi tag resource leak.

### 17.2. Kiểm soát sự kiện đồng thời

```text
Tag discovered K
  -> read once
  -> parse + validate
  -> debounce duplicate callbacks within scan session
  -> close tag connection
  -> repository lookup (may be network)
  -> render only if same screen/account generation
```

Nếu user hủy quét khi I/O blocking vẫn chưa trả, UI có thể **ngừng chờ/không nhận kết quả**, nhưng không được giả định hardware I/O đã hủy ngay. Thiết kế timeout, resource closure và late callback handling rõ.

### 17.3. Lỗi thường gặp cần đo

| Metric | Mục đích | Không nên log |
|---|---|---|
| `scanAttempts` | Bao nhiêu lượt user cố đọc tag | Raw tag UID/URI không cần thiết |
| `capabilityUnavailable` | Phân bố máy không có/tắt NFC | Dữ liệu định danh riêng tư |
| `ndefReadSuccess` | Tỷ lệ đọc được NDEF hợp lệ | Toàn bộ payload |
| `unsupportedTech` | Lựa chọn tag có phù hợp không | APDU chứa secret |
| `tagLostCount` | Cần đổi hướng dẫn/quy trình? | Location GPS chính xác ngoài mục đích |
| `averageReadLatencyMs` | UX thời gian quét | Token hoặc thông tin account |
| `duplicateCallbacksSuppressed` | Chất lượng debounce | Tần suất quét gắn định danh cá nhân lâu dài |
| `lookupRequiresNetwork` | Khả năng dùng offline | Raw shelf mapping nhạy cảm |

Tránh chỉ báo tỷ lệ quét thành công cao bằng cách **bỏ qua mọi lỗi**. Phải phân biệt lỗi do thiết bị, thẻ, bản ghi, vị trí anten, entitlement và backend. Không thay đổi protocol/security chỉ để metrics đẹp.

### 17.4. Test với vật lý thật, không chỉ mock API

Unit test parser có thể kiểm tra URI và record count, nhưng không kiểm tra **tần số anten, độ dày ốp, thẻ dán trên thép, chống nhiễu hoặc iPhone NFC session UI**. Sản phẩm cần có POC với **tag đã mua và cách gắn tag cuối cùng**, trên các mẫu điện thoại thật của nhân viên.

## 18. Những sai lầm thiết kế NFC thường gặp

| Anti-pattern | Hậu quả | Phương án đúng |
|---|---|---|
| Thấy chữ NFC trên điện thoại là tin đọc được mọi thẻ | Thất bại với chip/protocol khác | Kiểm tra tech/API/model cụ thể |
| Coi UHF RFID và NFC là một | Sai phạm vi quét và thiết bị | Chọn theo khoảng cách và use case |
| Chỉ kiểm tra `NfcAdapter != null` | Adapter có thể đang tắt | Phân biệt NoHardware/Disabled/Ready |
| Đặt manifest NFC `required=true` dù có fallback | Loại thiết bị có thể dùng nhập mã | Cân nhắc `required=false` |
| Xin runtime permission NFC kiểu camera | Trải nghiệm/thiết kế không đúng Android | Manifest permission + NFC Settings khi phù hợp |
| App tự bật NFC radio bằng API không công khai | Vi phạm quyền user, không ổn định | User-initiated Settings |
| Bật Reader Mode trong `onCreate` rồi không tắt | Session chạy sai màn, rò resource | Foreground Activity ownership |
| Dùng `FLAG_READER_SKIP_NDEF_CHECK` khi cần NDEF | `Ndef.get(tag)` có thể không hoạt động như mong đợi | Không skip NDEF check |
| Parse tag ở main thread | Lag/ANR, tag timeout | I/O worker + bounded work |
| Tin `Ndef.get(tag) == null` nghĩa tag giả | Có thể chỉ là tech khác/unformatted | Báo UnsupportedFormat, kiểm tra tech |
| Không `close()` NFC tech | Resource leak, lần sau lỗi | `finally`/close |
| Auto-open mọi URI trên tag | Phishing/deep link ngoài ý muốn | Allowlist, validate, user intent |
| Dùng `Tag.id` làm khóa đăng nhập | Tag ID có thể spoof/clone/không ổn định | Challenge-response/backend auth nếu cần |
| Ghi API secret/token lên NDEF tag | Người khác dễ đọc/sao chép | Opaque reference, secure server-side |
| Tự ghi tag khi user chỉ định quét | Có thể hỏng nhãn/dữ liệu | Tách reader vs provisioning writer |
| Gọi `makeReadOnly` như một bước ghi thông thường | Một số tag bị khóa không đảo ngược | Chỉ trong quy trình duyệt rõ |
| Tin `writeNdefMessage()` return là mọi thứ đã hoàn tất | Tag có thể ghi sai/không mapping | Read-after-write và reconcile |
| Gửi APDU ngẫu nhiên cho thẻ bên thứ ba | Không có contract, rủi ro pháp lý/bảo mật | Giao thức của hệ thống sở hữu |
| Dùng HCE để đọc nhãn | Sai vai trò điện thoại | Reader Mode/Core NFC |
| Tin Core NFC đồng nghĩa iOS giả được thẻ bất kỳ | Sai entitlement/platform capabilities | POC theo API/region/program |
| Giả định mọi iPad có Core NFC scanning | UI tính năng hỏng | Feature detection + fallback |
| Mở NFC session trong SwiftUI `body` | Re-render tạo nhiều phiên | Gọi theo user action, owner ổn định |
| Không thêm `NFCReaderUsageDescription` | iOS request không được cấu hình đúng | Usage description + signing entitlement |
| Coi iOS không đọc được tag là “NFC đang tắt” | Chẩn đoán sai | Kiểm tra readingAvailable/tag support |
| Không xử lý user cancel | Báo lỗi đỏ không cần thiết | `Cancelled` là nhánh UX hợp lệ |
| Chỉ debounce callback, không có outbox ID | Retry HTTP có thể tạo phiếu trùng | Stable operation ID + idempotency backend |
| Dùng cùng tag reference làm operation ID cho mọi ca | Mất lượt kiểm kê hợp lệ sau | Tách tag ID, scan attempt và operation |
| Lưu form trước rồi outbox sau bằng hai commits | Có form chưa được sync | Một transaction local |
| Đánh dấu “Đã xác minh” ngay khi quét được URI | Tag có thể clone, mapping stale | Phân biệt read/local map/server verified |
| Sync outbox A bằng token B | Rò dữ liệu/phân quyền sai | Account-scoped worker/session |
| Xóa ảnh gốc vì NFC session bị hủy | Mất dữ liệu user đã lưu | Scanner lifecycle tách persistence |
| Dán tag trên kim loại rồi chỉ test trên bàn | Tỷ lệ đọc thực tế kém | POC on-metal/anten placement |
| Giữ API session chạy nền vô hạn | OS kill, hao pin, sai trải nghiệm | Foreground session có timeout |
| Chỉ dùng simulator và parser mock | Không biết khả năng NFC hardware thật | Device/tag matrix và thử nghiệm thực |
| Log raw tag URI/UID/APDU/keys | Có thể lộ dữ liệu và thông tin nhạy cảm | Redacted telemetry |

## 19. Ma trận kiểm thử NFC theo nền tảng và thiết bị

Test NFC nên gồm **unit tests** cho parser/state, **integration tests** cho repository/outbox và **device tests** với nhãn thật. Một bài test “tap đọc thành công” là quá ít để phát hành một tính năng liên quan dữ liệu kho.

### 19.1. Feature detection và nền tảng

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| NFC-01 | Android không có chip NFC | `NoHardware`, có nhập mã/QR |
| NFC-02 | Android có NFC nhưng radio tắt | `Disabled`, hướng dẫn Settings theo user action |
| NFC-03 | Android mở Settings rồi quay lại mà không bật | Re-query vẫn Disabled, không tự báo Ready |
| NFC-04 | Android bật NFC và quay lại | Re-query Ready, không tự tạo phiếu |
| NFC-05 | Android manifest `required=false` với máy không NFC | App vẫn mở tính năng kiểm kê thủ công |
| NFC-06 | Android có NFC nhưng không hỗ trợ một tag tech | `UnsupportedTag`, không crash |
| NFC-07 | iPhone/Core NFC reader khả dụng | Nút Quét mở được user-initiated session |
| NFC-08 | iPhone không có reader capability cho use case | Fallback, không hướng dẫn bật radio giả |
| NFC-09 | Thiết bị iPad không hỗ trợ NFC reader của app | Feature detection và fallback |
| NFC-10 | iOS thiếu capability/signing hoặc usage config trong test build | Build/release gate phát hiện cấu hình sai |
| NFC-11 | Card emulation yêu cầu nhưng project chỉ có NDEF reader | POC fail có giải thích, không quảng cáo tương đương |
| NFC-12 | SDK/OS nâng phiên bản hoặc thay plugin NFC | Regression theo ma trận thiết bị/tag |

### 19.2. NDEF và parser

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| NFC-13 | NDEF URI hợp lệ, host đúng | Parse opaque reference |
| NFC-14 | Scheme `http:` thay cho `https:` | Reject |
| NFC-15 | Host `inventory.example.com.evil.invalid` | Reject, không open URL |
| NFC-16 | URI có userinfo/query/token | Reject theo contract mẫu |
| NFC-17 | URI path khác `/t/<reference>` | Reject |
| NFC-18 | Tag có text record nhưng app chỉ cho URI | InvalidPayload/unsupported schema |
| NFC-19 | NDEF message không có record | Empty/InvalidPayload, không crash |
| NFC-20 | NDEF message nhiều URI hợp lệ | Reject ambiguous tag nếu chỉ cho một reference |
| NFC-21 | NDEF message quá 2 KiB theo policy | Reject, không tạo phiếu |
| NFC-22 | Record count vượt giới hạn | Reject |
| NFC-23 | Tag có NFC-A nhưng không format NDEF | `NotNdef`, không coi tag giả |
| NFC-24 | NDEF bị cắt/dữ liệu format lỗi | `InvalidPayload`, cho quét lại hợp lý |

### 19.3. Lifecycle, timeout và concurrency

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| NFC-25 | User bấm Quét trong Activity RESUMED | Reader Mode bật đúng scope |
| NFC-26 | Activity chuyển `onPause` | Disable Reader Mode, generation đổi |
| NFC-27 | User đổi sang màn khác trong cùng Activity | Hủy scan intent, callback cũ không điều hướng |
| NFC-28 | Tag rời anten khi `connect/read` | `TagMovedAway`, resource được close |
| NFC-29 | NFC I/O blocking quá lâu | Timeout/bounded error, không treo UI |
| NFC-30 | Một tag phát nhiều callback trong 1,5 giây | Debounce theo policy, không mở nhiều màn |
| NFC-31 | User thật sự muốn quét cùng tag lần thứ hai | Intent/attempt mới được xử lý hợp lệ |
| NFC-32 | Callback cũ đến sau account switch | Không tạo local row dưới account mới |
| NFC-33 | Activity recreation khi scanner đang quét | Không double-enable/double-create form |
| NFC-34 | App kill trong lúc scan | Không có form nếu chưa commit; session không phụ thuộc RAM |
| NFC-35 | iOS user cancel NFC sheet | `Cancelled`/ended UX, không tạo form |
| NFC-36 | iOS session timeout/invalidation | Dọn session, cho user quét lại |

### 19.4. Ghi tag và giao thức khác

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| NFC-37 | User không có role cấp phát nhãn | Chức năng write bị chặn |
| NFC-38 | Tag NDEF read-only | `ReadOnly`, không cố ghi |
| NFC-39 | Payload lớn hơn tag `maxSize` | `TooLarge`, không cắt payload bừa |
| NFC-40 | Tag chưa format NDEF | Không gọi `writeNdefMessage` như tag NDEF sẵn |
| NFC-41 | Tag rời anten giữa lệnh ghi | NeedsVerification; đọc lại sau |
| NFC-42 | Ghi thành công nhưng đọc lại không khớp | Không xác nhận cấp phát xong |
| NFC-43 | Tag cần khóa permanent | Không auto-lock; xác nhận và policy riêng |
| NFC-44 | ISO-DEP tag không có NDEF | Route sang adapter ISO-DEP đúng contract |
| NFC-45 | APDU response lỗi/status không hợp lệ | Không coi là thành công |
| NFC-46 | Gửi APDU quá kích thước cho phép | Reject trước I/O |
| NFC-47 | Android HCE vs Reader Mode | Không gọi HCE để đọc nhãn |
| NFC-48 | iOS tag-specific command thiếu entitlement | Không quảng cáo tính năng khi signing/device không hỗ trợ |

### 19.5. Bảo mật, offline và tài khoản

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| NFC-49 | NDEF URL trỏ sang website giả | Reject strict allowlist, không tự mở |
| NFC-50 | Copy NDEF reference sang tag khác | Không bypass server authorization |
| NFC-51 | Tag UID bằng ID được tin cậy trước đó | Không tự coi anti-cloning |
| NFC-52 | Mạng offline, local mapping kệ còn | Hiển thị `MappedFromLocalCache`, không giả server verified |
| NFC-53 | Mạng offline, mapping kệ chưa có | NeedsNetwork/fallback, không tạo kệ giả |
| NFC-54 | Quét thành công, local DB commit thất bại | Không báo SavedLocally |
| NFC-55 | Form + outbox cùng transaction thành công | Giữ phiếu pending qua process death |
| NFC-56 | Backend ACK bị mất | Retry cùng operation ID/payload, không duplicate |
| NFC-57 | Backend trả 403 cho kệ thuộc tenant khác | Không hiển thị dữ liệu protected dù tag đọc được |
| NFC-58 | Account A quét, B đăng nhập trước lookup result | A không publish vào UI/outbox B |
| NFC-59 | Tag/URI chứa token trong query | Reject và không log secret |
| NFC-60 | Android/iOS telemetry khi tag lost | Không log raw UID/tag/APDU |

### 19.6. UX, môi trường vật lý và khả năng tiếp cận

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| NFC-61 | Tag gắn trên kệ thép không có lớp on-metal | POC phát hiện hiệu năng kém |
| NFC-62 | Ốp điện thoại kim loại/cồng kềnh | Hướng dẫn thử vị trí anten, không gọi payload lỗi |
| NFC-63 | Hai tag đặt quá gần | Không tự chọn kệ khi không xác định đúng tag |
| NFC-64 | Phone hỗ trợ NDEF Type 2 nhưng không tag được chọn khác | Chỉ quảng cáo capability đã test |
| NFC-65 | Người dùng bật TalkBack/VoiceOver | Trạng thái và nút fallback đọc được |
| NFC-66 | Font lớn/màn nhỏ | Nút Quét lại/Nhập mã/Hủy không bị che |
| NFC-67 | User hủy scan rồi quay về form | Không xóa draft/phiếu đã commit |
| NFC-68 | User quét xong nhưng không có mạng | Chỉ báo chưa xác minh server rõ ràng |
| NFC-69 | App nhận nhiều scans nhưng form đang dirty | Hỏi xác nhận đổi kệ, không ghi đè unsaved draft |
| NFC-70 | NFC Reader Mode tắt khi màn bị background | Không hứa quét nền liên tục |
| NFC-71 | Android Reader Mode không hỗ trợ `NfcV` của một model | Fallback/đổi tag hoặc thiết bị, không vòng lặp |
| NFC-72 | iOS app gọi session nhiều lần do render lại | Test phát hiện duplicate sessions và sửa owner |

### 19.7. Unit test parser Android: không tin domain gần giống

```kotlin
import android.net.Uri
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class ShelfTagUriParserTests {
    @Test
    fun acceptsKnownHttpsShelfReference() {
        val ref = parseShelfTagUri(
            Uri.parse("https://inventory.example.com/t/abcDEF1234")
        )
        assertEquals("abcDEF1234", ref)
    }

    @Test
    fun rejectsLookalikeHostAndUnknownSchemes() {
        assertNull(
            parseShelfTagUri(
                Uri.parse(
                    "https://inventory.example.com.evil.invalid/t/abcDEF1234"
                )
            )
        )
        assertNull(
            parseShelfTagUri(
                Uri.parse("file:///t/abcDEF1234")
            )
        )
    }
}
```

Đây là Android instrumentation test cho `android.net.Uri`. Có thể tách URI validation thành **pure Kotlin parser** để test trên JVM, nhưng điều đó không thay integration test với `NdefRecord.toUri()` và thiết bị NFC thật.

### 19.8. Unit test Swift parser và trạng thái unsupported

```swift
import XCTest
import Foundation

final class ShelfTagParserTests: XCTestCase {
    func testKnownHostAndReference() {
        let url = URL(
            string: "https://inventory.example.com/t/abcDEF1234"
        )!
        XCTAssertEqual(parseShelfURL(url), "abcDEF1234")
    }

    func testRejectsLookalikeHost() {
        let url = URL(
            string:
                "https://inventory.example.com.evil.invalid/t/abcDEF1234"
        )!
        XCTAssertNil(parseShelfURL(url))
    }

    func testRejectsQueryAndUserInfo() {
        let withQuery = URL(
            string: "https://inventory.example.com/t/abcDEF1234?token=x"
        )!
        XCTAssertNil(parseShelfURL(withQuery))

        let withUserInfo = URL(
            string: "https://name@inventory.example.com/t/abcDEF1234"
        )!
        XCTAssertNil(parseShelfURL(withUserInfo))
    }
}
```

Unit test này xác minh **syntax allowlist**, không xác minh entitlement Core NFC, khả năng đọc từ anten, chống giả/replay hoặc quyền tài khoản. Với UI tests, tạo fake `ShelfTagScanner` trả `UnsupportedDevice` để xác nhận **nhập mã thủ công vẫn dùng được**.

### 19.9. Integration test: quét offline không tạo nhiều phiếu

Một fake scanner có thể phát ba callback cùng reference trong một cửa sổ debounce, rồi người dùng chỉ xác nhận **một lần** lưu phiếu:

```text
Arrange:
    account A có mapping local kệ K
    không có kết nối mạng
    scanner phát:
        K lúc elapsed=1000 ms
        K lúc elapsed=1350 ms
        K lúc elapsed=1800 ms

Act:
    session debouncer xử lý cùng window=1500 ms
    user xác nhận tạo một phiếu, quantity=12

Assert:
    một logical scan intent cho K được hiển thị
    một form row đã commit
    một outbox operation với operationID ổn định
    UI: "Đã lưu trên thiết bị — Chờ đồng bộ"
    không có network ACK nào, không hiển thị "Đã đồng bộ"
```

**Ba callbacks không đồng nghĩa ba phiếu.** Tuy nhiên một user có thể chủ động bấm **“Quét lại”** và tạo lượt nghiệp vụ mới; test đó phải cho phép thao tác có ID mới, không triệt cùng tag vĩnh viễn. Dùng fake elapsed time/test scheduler để test chính xác, không dùng `Thread.sleep` suy đoán thời điểm callback.

### 19.10. Hardware test: không thể thay bằng unit test

```text
Device:
    Android model A, NFC-A NDEF tag gắn trên thép
    Android model B, NFC-V tag không NDEF
    iPhone model C, supported NDEF tag

Check:
    anten placement
    read detection + latency
    tag moved away while reading
    app pause/resume / screen lock
    supported/unsupported tag families
    Core NFC sheet + entitlement build
    no automatic write or side effects
    fallback if no NFC
```

Nên đo với số lượt thử đủ dùng cho product acceptance criteria, ghi model/OS/tag type/môi trường vật lý. Kết quả một mẫu máy **không suy rộng** thành “mọi Android” hoặc “mọi iPhone”.

## 20. Bài thực hành: thiết kế quy trình kiểm kê chạm nhãn NFC

### 20.1. Tình huống tổng thể

Ứng dụng **Kiểm Kê Nhanh** sử dụng nhãn NFC để mở danh sách mặt hàng theo kệ. Đội phát triển phải phục vụ:

- Android có/không có NFC, và thiết bị Android có NFC nhưng bị user tắt.
- iPhone có Core NFC NDEF reader trên OS/model phù hợp.
- Một số nhãn hỗ trợ NDEF URI, một số nhãn khác chỉ có ISO 15693 command set.
- Nhãn có thể được dán trực tiếp lên giá kệ bằng thép.
- Nhân viên làm việc trong kho **không có kết nối mạng ổn định**.
- Tài khoản chỉ được phép xem/sửa các kệ thuộc phạm vi công ty.
- Quét tag hợp lệ không tự tạo phiếu; user còn phải xác nhận số lượng và bấm **Lưu**.
- Một lệnh ghi nhãn chỉ được thực hiện trong **chế độ cấp phát** với quyền quản trị.
- NFC URI dùng scheme `https`, host `inventory.example.com`, path `/t/<opaque-reference>`; không có query/userinfo/fragment.

Không giả định thẻ có chữ “NFC” thì đọc được tất cả protocol. **Với các nhánh dưới đây, mỗi nhánh độc lập**, chỉ dùng giả định chung nêu ở trên; không cộng trạng thái thẻ, kết quả mạng hoặc tài khoản của nhánh trước sang nhánh khác.

### 20.2. Nhánh A — Thiết bị và loại tag không đồng nhất

Thiết bị 1 là Android không có NFC controller. Thiết bị 2 là Android có NFC nhưng radio đang tắt. Thiết bị 3 là Android có `NfcV` reader nhưng nhãn được chọn **chưa có NDEF**. Thiết bị 4 là iPhone có `NFCNDEFReaderSession.readingAvailable == true` và nhãn có NDEF URI hợp lệ. Có thêm một máy tính bảng không được xác nhận có Core NFC reader tương thích.

Yêu cầu:

1. Phân loại `UnsupportedDevice`, `NfcDisabled`, `UnsupportedTag/NotNdef`, `Ready` cho từng trường hợp.
2. Nêu nút fallback nên xuất hiện.
3. Với thiết bị 3, có được gọi `Ndef.get(tag)` rồi coi `null` là thẻ bị giả mạo không?
4. Với iPhone, cần gì ngoài `readingAvailable == true` để sản phẩm có thể phát hành?
5. Có nên yêu cầu nhân viên dùng máy tính bảng **tắt hạn chế bảo mật** để quét được NFC không?

### 20.3. Nhánh B — Mã NDEF và bảo mật

Một tag chứa đúng một NDEF URI:

```text
https://inventory.example.com/t/abcDEF1234
```

Một tag khác chứa:

```text
https://inventory.example.com.evil.invalid/t/abcDEF1234
```

Tag thứ ba chứa:

```text
https://name@inventory.example.com/t/abcDEF1234?token=secret
```

Yêu cầu:

1. URI nào được **parser allowlist** chấp nhận về cú pháp?
2. URI được chấp nhận có tự chứng minh nhãn chính hãng hoặc quyền xem kệ không?
3. App có nên tự mở URL trong browser hoặc đăng nhập theo URL trên tag không?
4. Nếu offline, local DB biết opaque reference nhưng chưa xác minh lại server, UI phải ghi gì?
5. Nếu người khác clone payload lên nhãn giả, backend cần kiểm tra điều gì?

### 20.4. Nhánh C — Dữ kiện định lượng khi mất mạng

Trong một phiên quét ngoại tuyến **độc lập**:

- Scanner nhận **60 callback events** với các NDEF references đều đúng cú pháp.
- **Đúng 12 callbacks** là bản lặp của sự kiện hợp lệ ngay trước đó trong cửa sổ debounce **1.500 ms**; không có callbacks nào khác bị loại.
- Sau debounce, trong những sự kiện được giữ lại, **8 lần quét** không có mapping kệ trong local DB.
- Trong số những sự kiện đã có mapping, **6 lần quét** thuộc kệ ngoài account scope hiện tại.
- Với phần còn lại, user chọn **Lưu phiếu** ở đúng **20 lượt** (mỗi lượt là một intent nghiệp vụ riêng), database transaction form + outbox đều commit thành công.
- Mạng vẫn offline tại thời điểm save; không có server ACK.
- Khi mạng trở lại, backend xác nhận thành công **17 operations**; **2 operations** gặp conflict cần giải quyết; **1 operation** gặp lỗi `503` tạm thời và đang chờ retry. Ba nhóm kết quả **không chồng lấn**.

Yêu cầu:

1. Sau debounce còn bao nhiêu **scan events**?
2. Bao nhiêu events có mapping local thuộc đúng account?
3. Bao nhiêu form và outbox operations phải có ngay sau 20 lần user bấm Lưu?
4. Trước khi có mạng, UI có được báo `Synced` cho 20 phiếu không?
5. Sau lượt đồng bộ đầu tiên, có bao nhiêu `Synced`, `Conflict` và `PendingRetry`?
6. Vì sao không được dùng `tagReference` làm operation ID cho 20 lượt?
7. Có thể coi 34 events được phép dùng local mapping là **34 tag vật lý duy nhất** không?

### 20.5. Nhánh D — Ghi thẻ và read-after-write

Ứng dụng quản trị dùng một tag NDEF với **dung lượng NDEF tối đa 128 bytes**. NDEF message sau khi encode thật có **64 bytes**. User đã xác nhận cấp phát nhãn cho kệ K và có quyền quản trị; tại thời điểm kiểm tra tag được báo writable.

Yêu cầu:

1. Dữ liệu có vượt capacity không? Còn bao nhiêu bytes so với capacity?
2. Capacity đủ có tự bảo đảm ghi xong không?
3. Nếu mất kết nối ngay sau `writeNdefMessage()` nhưng trước khi kiểm tra lại, trạng thái UI nào đúng?
4. Nếu người dùng chọn **quét kệ**, app có được gọi write tự động không?
5. Có được mặc định `makeReadOnly()` ngay sau khi ghi không?

### 20.6. Nhánh E — NFC, quyền tài khoản và thẻ clone

Tài khoản A quét nhãn kệ K, trước khi local lookup trả kết quả thì A logout và B login. Cùng lúc, một người khác sao chép NDEF URI của kệ K sang một tag vật lý khác.

Yêu cầu:

1. Callback/lookup A có được đưa dữ liệu K vào UI của B không?
2. Nếu B quét bản clone, có được báo “đúng nhãn chính hãng” chỉ vì URI giống không?
3. Nếu backend trả 403 đối với tài khoản B, UI phải xử lý gì?
4. Khi offline, chỉ có local mapping A nhưng B đang active, có được dùng cache A cho B không?
5. Với nghiệp vụ yêu cầu bằng chứng chạm nhãn vật lý chống giả, cần mở rộng thiết kế theo hướng nào?

### 20.7. Yêu cầu sản phẩm và kiểm thử

Hãy xây một bản thiết kế tối thiểu gồm:

1. **Capability matrix** cho Android và iOS, có nhánh không NFC.
2. **NDEF URI schema** cùng các ràng buộc host/path/size/version.
3. **State machine** phân biệt Unavailable, Scanning, TagLost, InvalidPayload, ReadReference, NeedsVerification và Forbidden.
4. Sơ đồ **Android reader session** theo `onResume`/`onPause`, giới hạn callback đến muộn.
5. Sơ đồ **iOS Core NFC user-initiated session**, không giả định background listener.
6. **Offline contract** gồm local mapping, account-scoped DB, form + outbox, server ACK/revision.
7. **Writer provisioning** có authorization, user confirmation, size checks, read-after-write.
8. **Threat model** cho clone/replay, URL độc hại, mất kết nối và account switch.
9. **3 unit tests, 3 integration tests, 8 device/UI tests**, gồm một lần mất mạng, một tag không NDEF, một iPhone session cancel và một trường hợp tag dán lên thép.

## 21. Hướng dẫn tự đối chiếu bài thực hành

### 21.1. Đáp án nhánh A

| Thiết bị/tình huống | Trạng thái đúng | Phương án |
|---|---|---|
| Android không NFC controller | UnsupportedDevice | QR/nhập mã |
| Android NFC controller nhưng tắt | NfcDisabled | User-initiated NFC Settings hoặc fallback |
| Android nhận NfcV tag không NDEF | NotNdef cho workflow NDEF | Protocol adapter phù hợp hoặc nhãn NDEF |
| iPhone có NDEF reader + tag đúng | Có thể thử user-initiated scan | Core NFC capability, entitlement, Info.plist, real-device test |
| Máy tính bảng chưa biết NFC support | Unknown/không quảng cáo tính năng trước kiểm tra | Feature detection, QR/nhập mã |

**`Ndef.get(tag) == null` không đủ chứng minh thẻ giả.** Chưa hỗ trợ công nghệ, chưa format NDEF và workflow đọc sai giao thức là những khả năng khác nhau.

### 21.2. Đáp án nhánh B

```text
https://inventory.example.com/t/abcDEF1234
    -> Cú pháp chấp nhận.

https://inventory.example.com.evil.invalid/t/abcDEF1234
    -> Host không đúng, từ chối.

https://name@inventory.example.com/t/abcDEF1234?token=secret
    -> Có userinfo và query, từ chối.
```

Cú pháp được chấp nhận chỉ tạo ra **opaque reference**, không tạo authentication. Backend phải kiểm tra quyền account, tag-to-shelf mapping, revision và có thể cần giao thức chống clone nếu nghiệp vụ yêu cầu. Offline local mapping chỉ có thể hiển thị **đã tìm thấy trong dữ liệu trên máy/chưa xác minh server**, không gắn nhãn “chính hãng” một cách vô căn cứ.

### 21.3. Đáp án nhánh C — phép tính

```text
Raw scan callbacks             = 60
Callbacks bị debounce          = 12
Accepted scan events           = 60 - 12 = 48

Không tìm thấy local mapping   = 8
Mapping thuộc account khác     = 6
Events còn phù hợp local scope = 48 - 8 - 6 = 34

User chọn lưu                   = 20
Local committed form rows      = 20
Durable outbox operations      = 20

Sau server attempt đầu tiên:
    Synced                     = 17
    Conflict (needs attention) = 2
    PendingRetry (503)         = 1
    Total                      = 17 + 2 + 1 = 20
```

**48 là scan events được nhận sau debounce, không nhất thiết 48 tag vật lý khác nhau.** Một tag có thể được quét hợp lệ nhiều lần cách nhau quá debounce window, và một payload có thể được clone. Tương tự, **20 operations phải có 20 operation IDs riêng theo 20 intent**; dùng cùng tag ID làm operation key sẽ làm mất những lượt kiểm kê hợp lệ.

Khi mạng chưa có, UI chỉ được báo **“Đã lưu trên thiết bị — Chờ đồng bộ”** cho các phiếu đã commit, không báo Synced. Sau lượt đầu, 17 đã ACK đúng operation, 2 cần xử lý conflict, 1 sẽ retry theo backoff. Không tự xóa 3 operations chưa có ACK thành công.

### 21.4. Đáp án nhánh D

```text
max NDEF capacity = 128 bytes
encoded message size = 64 bytes
remaining capacity = 128 - 64 = 64 bytes
```

Đủ capacity **chỉ là một điều kiện**; còn kiểm tra writable, tech support, OS API, user confirmation, tag trong vùng quét và kết quả ghi. Nếu mất kết nối trước read-after-write, nên để **NeedsVerification** và yêu cầu đọc lại; không ghi đè/makeReadOnly tự động. Nếu người dùng chỉ chọn **Quét**, không có quyền write ngầm.

### 21.5. Đáp án nhánh E

Callback hoặc lookup của A phải được ràng buộc **account A + request generation**. Khi B active, kết quả A không được ghi vào UI/outbox B. NDEF clone không vượt quyền backend hoặc chứng minh tính thật. Nếu B không được phép truy cập kệ, hiển thị **Forbidden** đúng nghiệp vụ; không cho B đọc mapping protected của A khi offline.

Để chống clone/replay thật sự, cần **secure tag/protocol mật mã được kiểm tra**, challenge-response hoặc xác thực động theo threat model, backend verification và key management. Một UID, URI HTTPS hay QR scan source không đủ.

### 21.6. Gợi ý các loại kiểm thử

**Unit:** URI allowlist và userinfo rejection; debounce với monotonic fake time; reducer phân biệt `NotNdef`, `TagLost`, `Forbidden`.

**Integration:** transaction form + outbox rollback khi insert thất bại; backend ACK lost và retry cùng operation ID; đổi account lúc local lookup chưa hoàn tất.

**Device/UI:** Android không NFC; Android radio tắt/bật Settings; NDEF vs NfcV non-NDEF; tag loss trong khi đọc; iPhone Core NFC sheet cancel; tag on-metal và anten placement; TalkBack/VoiceOver/font lớn; process death/foreground lifecycle không tạo scanner/write ngoài ý muốn.

Không dùng mock parser để tuyên bố **“Đã thử đủ mọi thiết bị NFC”**. POC hardware phải ghi rõ model, OS, chip tag, số lần thử, môi trường gắn và kết quả thực.

## 22. Xử lý lỗi theo lớp để không chẩn đoán sai

Khi người dùng nói **“Không quét được NFC”**, đội hỗ trợ cần biết lỗi thuộc lớp nào trước khi đề nghị họ đổi máy hoặc cấp quyền ngoài nhu cầu.

### 22.1. Thứ tự chẩn đoán

```text
1. Feature:
   user đang chọn NFC scan hay chỉ vào màn kiểm kê?

2. Platform:
   Android/iOS version + model + NFC capability?

3. Availability:
   Android radio enabled? iOS Core NFC session available?

4. Session:
   Activity foreground / iOS user-initiated session?
   có lỗi OS invalidate/cancel/timeout không?

5. Tag:
   tag technology tương thích?
   anten gần tag chưa? tag dán kim loại?
   có nhiều tag cạnh nhau không?

6. Format:
   NDEF có tồn tại? record type hợp lệ?
   payload bytes/URI theo contract?

7. Security:
   allowlist validation, account mapping,
   backend authorization và anti-clone policy?

8. Business:
   user đã xác nhận lưu chưa?
   local DB+outbox commit chưa?
   server đã ACK đúng operation chưa?
```

Ví dụ: nếu `Ndef.get(tag) == null` nhưng `NfcV.get(tag) != null`, hướng giải thích là **thẻ có tech nhưng không có NDEF được Reader Mode phát hiện**; không bảo người dùng phải đăng nhập lại. Nếu NFC reader thành công nhưng server trả `403`, không yêu cầu họ đưa điện thoại sát tag hơn—đó là **lỗi phân quyền**, không phải sóng radio.

### 22.2. Mẫu thông báo phù hợp

| Lỗi thực | Thông điệp nên dùng | Không nên dùng |
|---|---|---|
| Android không có adapter | “Thiết bị không hỗ trợ NFC; bạn có thể nhập mã.” | “NFC đang tắt” |
| Android radio tắt | “Hãy bật NFC trong cài đặt thiết bị nếu muốn quét.” | “Không có chip NFC” |
| iPhone reading unavailable | “Thiết bị chưa hỗ trợ quét NFC cho tính năng này.” | “Vào Settings bật NFC” khi không có đường tương ứng |
| Tag không NDEF | “Loại nhãn này không đúng định dạng của ứng dụng.” | “Nhãn bị giả mạo” |
| Tag rời anten | “Đã mất kết nối; giữ điện thoại gần nhãn và thử lại.” | “Tài khoản không hợp lệ” |
| NDEF host lạ | “Dữ liệu trên nhãn không thuộc định dạng được chấp nhận.” | Tự mở URI trên tag |
| Reference không có local mapping offline | “Cần kết nối mạng để kiểm tra nhãn.” | “Kệ không tồn tại” nếu chưa xác minh |
| Backend 403 | “Tài khoản không được phép truy cập kệ này.” | “Chạm lại tag để cấp quyền” |
| Local DB commit lỗi | “Thay đổi chưa được lưu trên thiết bị.” | “Đã lưu và đang đồng bộ” |
| User hủy Core NFC sheet | “Đã hủy quét.” hoặc trở lại màn cũ | “Lỗi nghiêm trọng” |

### 22.3. Debug logs không được để lộ dữ liệu tag

Diagnostic được phép ở mức tổng hợp như:

```text
platform = Android
reader_mode = active
detected_technology = NfcV
ndef_available = false
read_status = unsupported_format
latency_ms = 180
```

Tránh log raw UID, raw NDEF URI có query secret, APDU chứa dữ liệu thẻ, session token, dữ liệu phiếu hoặc thông tin cá nhân nếu không cần. Khi cần điều tra một tag trong môi trường test, sử dụng **opaque test reference**, công cụ nội bộ có access control và retention theo chính sách.

## 23. Checklist trước khi chốt kiến trúc và phát hành

1. **Nhu cầu đã đúng NFC chưa?** Nếu cần quét xa nhiều kiện, đã đánh giá UHF RFID/đầu đọc ngoài?
2. **Vai trò rõ:** reader, writer, card emulation hay secure transaction?
3. **Tag technology xác định:** NFC-A/B/F/V, NDEF, ISO-DEP, ISO15693 theo chip thực?
4. **NDEF contract ổn định:** URI/schema/version/size và danh sách records hợp lệ?
5. **Nhãn không chứa secret:** không ghi token, password, tài liệu nhạy cảm lên tag đọc công khai?
6. **Android manifest đúng:** `android.permission.NFC`, `uses-feature` required theo fallback?
7. **Capability checks rõ:** NoHardware, Disabled, Ready không bị gộp?
8. **Settings theo user action:** không tự bật radio, không suy đã bật từ một intent thành công?
9. **Reader Mode đúng vòng đời:** chỉ foreground/đúng screen, disable khi pause/rời?
10. **Không skip NDEF check nhầm:** reader flags phù hợp với format thực?
11. **I/O off main thread:** mọi `connect/read/write/transceive` không làm treo UI?
12. **Đóng tag tech:** `finally`/close và xử lý `TagLostException`?
13. **Reader callback race:** generation/owner/account tránh kết quả cũ điều hướng sai?
14. **iOS entitlements đúng:** Core NFC capability, `NFCReaderUsageDescription`, AIDs/system codes khi cần?
15. **iOS session do user bắt đầu:** không tạo trong SwiftUI `body` hoặc chạy nền tùy ý?
16. **Tag-specific APIs đúng:** không dùng NDEF reader cho card không NDEF?
17. **HCE không bị nhầm reader:** đã xác minh API/entitlement/khu vực nếu cần card emulation?
18. **Parser giới hạn:** URI HTTPS strict host/path, rejects query/userinfo ngoài policy, bounds size/count?
19. **Không auto-open tag URL:** payload chỉ là input vào use case đã validate?
20. **UID không là auth:** chống clone/replay theo threat model nếu giao dịch nhạy cảm?
21. **Backend vẫn phân quyền:** tag reference không thay authentication/authorization?
22. **Account isolation:** request A không rò sang UI/cache/outbox B?
23. **Offline status trung thực:** read/local mapped khác server verified?
24. **Một intent một operation:** debounce chỉ phục vụ UX, server idempotency xử lý retry?
25. **Form + outbox atomic:** chỉ báo SavedLocally sau transaction commit?
26. **Writer tách reader:** yêu cầu role, xác nhận, capacity, writable và read-after-write?
27. **Không auto lock tag:** chỉ thực hiện read-only permanent theo quy trình duyệt?
28. **Fallback có thật:** nhập mã, QR hoặc thiết bị được chứng nhận khi không có NFC?
29. **Gắn tag đã test thực tế:** kim loại, anten, ốp lưng, nhiều tag cạnh nhau?
30. **Tập thiết bị được xác định:** không suy từ một máy Android/iPhone rằng mọi model tương thích?
31. **Accessibility:** nhãn bằng chữ, screen reader, font lớn, hủy quét và fallback dễ thao tác?
32. **Telemetry riêng tư:** chỉ ghi số liệu cần thiết, không raw UID/URI/APDU?
33. **Chạy integration tests:** conflict, 403, ACK lost, offline mapping, local DB rollback?
34. **Chạy hardware regression:** ít nhất các mẫu tag/thiết bị được sản phẩm hỗ trợ chính thức?
35. **Kế hoạch nâng cấp:** kiểm tra lại plugins, OS versions, iOS entitlements và store policies trước mỗi release?

### 23.1. Tham chiếu nền tảng cần đối chiếu khi triển khai

| Nội dung | Bộ tài liệu/API chính thức |
|---|---|
| Android adapter & Reader Mode | Android Developers — `NfcAdapter`, `enableReaderMode`, `ReaderCallback` |
| Android tag tech | Android Developers — `android.nfc.tech.Ndef`, `NfcA`, `NfcV`, `IsoDep` |
| Android NFC dispatch | Android Developers — NFC tag dispatch system, NFC foreground dispatch |
| Android HCE | Android Developers — Host-based Card Emulation, `HostApduService` |
| iOS NDEF | Apple Developer — Core NFC, `NFCNDEFReaderSession`, `NFCNDEFMessage` |
| iOS tag-specific protocols | Apple Developer — `NFCTagReaderSession`, `NFCISO15693Tag`, `NFCISO7816Tag` |
| iOS app capabilities | Xcode Signing & Capabilities, `NFCReaderUsageDescription`, Core NFC entitlements |
| NFC data and tag formats | NFC Forum specifications: NDEF, tag types, URI/text records |
| Bảo mật giao thức thẻ | Tài liệu chip/protocol từ nhà sản xuất và hướng dẫn security review phù hợp |

Danh sách là **chỉ dẫn kỹ thuật để tự đối chiếu**, không khẳng định mọi phiên bản Android/iOS đều hỗ trợ cùng API/chip hoặc chính sách entitlements sẽ không đổi. Trước khi triển khai một khả năng đặc thù, kiểm chứng chính xác **model, OS, tag part number, deployment target, signing profile và thỏa thuận chương trình (nếu có)**.

## 24. Kết luận

Tích hợp NFC trong mobile cần bắt đầu bằng **khả năng thực sự của nền tảng và thiết bị**, không bắt đầu từ giả định “có NFC nghĩa là quét được mọi loại thẻ”. **NDEF** là định dạng trao đổi dữ liệu, **tag technology** là cách giao tiếp, **Reader Mode/Core NFC** là API quét, còn **HCE/Secure Element** là các bài toán khác với quyền và ràng buộc riêng.

Với ứng dụng Android/iOS quét nhãn kệ, một kiến trúc bền vững có **feature detection, reader session đúng vòng đời, parser theo schema, giới hạn dữ liệu, đóng kết nối, account authorization, fallback thủ công và offline outbox**. Khi nhãn bị mất kết nối, không được hỗ trợ, bị sao chép hoặc thiết bị không có NFC, UI vẫn phải đưa ra hướng xử lý rõ ràng và không làm mất phiếu đã commit.

**Điểm cần nhớ:** **Đọc được một tag không đồng nghĩa hiểu đúng nội dung; hiểu đúng nội dung không đồng nghĩa thẻ đáng tin; và thẻ đáng tin cũng không tự trao quyền nghiệp vụ cho người dùng.** Hãy xác minh từng lớp bằng API, chính sách bảo mật và thiết bị thật trước khi phát hành.








