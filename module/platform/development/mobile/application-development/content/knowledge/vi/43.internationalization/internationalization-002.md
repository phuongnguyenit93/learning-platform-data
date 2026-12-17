# Quản lý bản dịch theo ngôn ngữ, vùng và biến thể

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **quốc tế hóa (i18n)**, **bản địa hóa (l10n)**, **biên dịch nội dung**, **thích nghi theo vùng** và **cấu hình sản phẩm theo thị trường** trong ứng dụng Android/iOS.
2. Đọc và thiết kế mã ngôn ngữ BCP 47 gồm **language, script, region, variant** khi thích hợp; không coi mã quốc gia là tên ngôn ngữ.
3. Giải thích khác biệt giữa `vi`/`vi-VN`, `en-US`/`en-GB`, `pt-BR`/`pt-PT`, `zh-Hans`/`zh-Hant` và giao diện phải hỗ trợ **RTL** như tiếng Ả Rập.
4. Thiết kế **danh sách locale được hỗ trợ**, nguồn ưu tiên lựa chọn ngôn ngữ, chính sách fallback có thể kiểm toán và cách hiển thị phiên bản khi thiếu bản dịch.
5. Phân biệt **ngôn ngữ hiển thị UI**, **vùng/locale dùng định dạng ngày, giờ, số**, **quốc gia phục vụ pháp lý/thương mại** và **ngôn ngữ nội dung người dùng tạo**.
6. Quản lý Android `res/values`, `values-xx`, `values-b+...`, resource IDs, `plurals`, placeholders và per-app languages mà không hardcode text.
7. Sử dụng iOS **String Catalogs (`.xcstrings`)** và hiểu đường tương thích `.strings`/`.stringsdict`, `InfoPlist.strings`, localized resources và Xcode extraction.
8. Thiết kế **placeholder có kiểu, thứ tự đối số, plural, ngữ cảnh và giới tính/biến cách khi ngôn ngữ yêu cầu**; tránh ghép các mảnh từ làm một câu không thể dịch.
9. Dùng API theo locale cho **số, ngày, giờ, tiền tệ, đơn vị đo, thứ tự sắp xếp, lịch**; không lưu hoặc gửi giá trị máy đọc dưới dạng chuỗi đã định dạng.
10. Xử lý **chuyển ngôn ngữ khi app đang chạy**, vòng đời Activity/Scene, state chưa lưu, dialog, thông báo đẩy, widget, background work và dữ liệu offline.
11. Xây **translation key registry**, glossary, style guide, nội dung có context/screenshot, ownership, trạng thái draft/review/approved và release freeze.
12. Quản **biến thể theo vùng** và **biến thể theo sản phẩm/tenant/feature flag** bằng hai trục riêng, không lạm dụng tag locale để encode A/B test.
13. Thiết kế fallback an toàn cho copy **quyền riêng tư, điều khoản, cảnh báo mất dữ liệu, mua hàng và yêu cầu quyền OS**; biết lúc nào phải chặn phát hành thay vì hiển thị bản dịch sai.
14. Chọn cách quản lý **nội dung từ backend/CDN**, header `Accept-Language` khi cần, cache theo locale/version và các ngôn ngữ user-generated content không tự dịch.
15. Kiểm UI bằng **pseudolocalization**, text expansion, RTL/bidirectional text, Dynamic Type/font scale, TalkBack/VoiceOver và các kích thước màn hình Android/iOS.
16. Thiết kế pipeline **extraction → translation → review → asset packaging → CI checks → rollout**, với báo cáo coverage và không in chuỗi nhạy cảm vào logs.
17. Xác minh bản dịch trên **đúng build/signing/config**, phân biệt **metadata App Store/Google Play** với chuỗi UI trong binary và nội dung động từ server.
18. Hoàn thành ma trận **64 ca kiểm thử**, **16 tiêu chí nghiệm thu**, một tình huống đa locale có số liệu và một bài tập độc lập để ra quyết định GO/NO GO.

Bài thuộc chương **Quốc tế hóa** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, dùng SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ offline và tác vụ nền, đồng thời đánh giá giải pháp đa nền tảng. Quản lý bản dịch không chỉ là giao diện có nhiều ngôn ngữ: thông báo khi chưa đồng bộ, màn xin quyền, điều kiện mua hàng và hành vi khi đổi locale đều có thể ảnh hưởng **an toàn dữ liệu**.

> **Nguyên tắc:** *Một tag locale mô tả sở thích/ngôn ngữ và quy ước bản địa hóa, không phải danh tính, quyền truy cập hay thị trường pháp lý. Fallback phải được định nghĩa rõ, còn cảnh báo quan trọng không được âm thầm thay bằng bản dịch sai nghĩa.*

**Phạm vi:** Những ví dụ API Android/iOS, Android Gradle Plugin, Xcode/String Catalogs và behavior của hệ điều hành là ví dụ kỹ thuật; kiểm lại với phiên bản SDK/toolchain đang phát hành. Mọi sản phẩm, quốc gia triển khai, key, người dùng, thống kê và bản ghi thực hành trong bài đều **dữ liệu giả lập**, không phải dữ liệu production hoặc chứng nhận đã thử trên store.

## 1. Tình huống xuyên suốt: FieldAtlas Mobile phát hành nhiều ngôn ngữ

### 1.1. Sản phẩm cần giải quyết vấn đề nào?

**FieldAtlas Mobile** cho phép kỹ thuật viên tạo biên bản, đính kèm ảnh gốc, lưu ngoại tuyến và đồng bộ sau khi có mạng. Ứng dụng phát hành qua Google Play và App Store theo quyết định sản phẩm; dịch màn hình, xử lý các lời nhắc hệ thống, lỗi sync và copy pháp lý của từng thị trường. Ở các thiết bị khác nhau, kỹ thuật viên có thể chọn ngôn ngữ app riêng, còn vùng của hệ thống dùng quy tắc định dạng ngày/số khác.

Một đội chỉ dịch file `strings.xml` hoặc `Localizable.xcstrings` có thể vẫn mắc lỗi:

- Màn hình tiếng Bồ Đào Nha Brazil `pt-BR` hiển thị từ ngữ không phù hợp Bồ Đào Nha `pt-PT`.
- Khách chọn tiếng Hoa phồn thể nhưng nhận chữ giản thể do fallback sai script.
- Đếm số ảnh pending bằng cách ghép `"You have " + n + " photos"`, khiến plural tiếng Ả Rập sai.
- Dùng `Locale.current` của hệ điều hành để ghi số `1.234,56` vào API, rồi backend parse thành `1.23456`.
- Đổi app language làm tái tạo màn hình khiến biên bản chưa lưu biến mất.
- Push notification đến bằng ngôn ngữ cũ vì server lưu `preferred_language` sai.
- Cảnh báo **xóa ảnh gốc trước server ACK** bị fallback sang một chuỗi chung không còn nêu nguy cơ mất dữ liệu.

### 1.2. Các locale trong tình huống

| Locale mục tiêu | Nhóm nhu cầu | Ví dụ biến thể | Lưu ý kiểm |
| --- | --- | --- | --- |
| `vi-VN` | Tiếng Việt tại Việt Nam | Copy mặc định địa phương | Dấu tiếng Việt, dấu phân cách số |
| `en-US` | Tiếng Anh Mỹ | "Color", định dạng Mỹ | Copy và locale formatting |
| `en-GB` | Tiếng Anh Anh | "Colour", định dạng Anh | Copy không được mặc định US |
| `pt-BR` | Tiếng Bồ Đào Nha Brazil | "Salvar rascunho" | Thuật ngữ sản phẩm vùng BR |
| `pt-PT` | Tiếng Bồ Đào Nha Bồ Đào Nha | "Guardar rascunho" | Không tự xem pt-BR đồng nghĩa |
| `zh-Hans-CN` | Tiếng Hoa giản thể | "保存草稿" | Script Hans, font/chữ |
| `zh-Hant-TW` | Tiếng Hoa phồn thể | "儲存草稿" | Script Hant, copy theo vùng TW |
| `ar-EG` | Tiếng Ả Rập cho thị trường Ai Cập | Bố cục RTL | Bidi isolation, số/plural |

Các câu mẫu chỉ minh họa vài mục; nội dung thật cần người dịch/reviewer có năng lực ngôn ngữ và ngữ cảnh. **Locale được hỗ trợ** không chứng minh quốc gia đó được phép mua hoặc sử dụng mọi dịch vụ; availability, pháp lý, entitlement và tenant vẫn phải được kiểm ở lớp riêng.

### 1.3. Bộ dữ liệu quản lý tài nguyên minh họa

| Trường | Giá trị synthetic | Ý nghĩa |
| --- | --- | --- |
| Case ID | `fieldatlas-i18n-2026r1` | Phiên xét release |
| Android applicationId | `com.example.fieldatlas` | App ID giả |
| iOS Bundle ID | `com.example.fieldatlas` | Bundle ID giả |
| Candidate Android | `2.6.0 (260000)` | `versionName/versionCode` |
| Candidate iOS | `2.6.0 (160)` | Marketing/build version |
| Locale targets | **8** | Như bảng mục 1.2 |
| Translation keys | **180** | Keys UI và trạng thái app |
| Critical keys | **24** trong 180 | Được phép phát hành chỉ khi đủ/đã duyệt |
| Total locale-key cells | **1.440** | 180 × 8 |
| Observed missing cells | **8** | 5 pt-PT, 3 zh-Hant-TW |
| Trong 5 pt-PT thiếu | **1 critical** | `photo_pending_warning` |
| Trong 3 zh-Hant-TW thiếu | **0 critical** | Các nhãn phụ trợ |
| Backend copy bundles | **12** thông điệp động | Có version/locale riêng |
| Offline QA record | `INS-LOC-260`, rev **4** | Biên bản thuộc user A |
| Pending originals | **7 ảnh gốc** | Không được xóa trước ACK |
| Operation ID | `OP-LOC-260-1` | Upload idempotent |
| Chủ dữ liệu | `USER-A / TENANT-EAST` | Owner của biên bản |
| User khác | `USER-B / TENANT-WEST` | Không được xem dữ liệu A |

Với số liệu này, overall coverage thô là `(1440 - 8) / 1440`, nhưng **một critical key pt-PT bị thiếu** nên không thể ký phát hành theo gate của bài. Coverage cao **không bù** một cảnh báo nguy cơ mất ảnh chưa đồng bộ bị sai hoặc thiếu.

### 1.4. Câu hỏi phải được trả lời trước release

1. Khi device ở vùng Việt Nam nhưng app language là `en-GB`, copy màn hình nên chọn tiếng gì, format số/ngày theo chính sách nào?
2. Nếu user yêu cầu `pt-PT` nhưng chỉ có `pt-BR`, khi nào được fallback và khi nào buộc báo thiếu/chặn phát hành?
3. Nếu người dùng có `zh-Hant-HK` còn app hỗ trợ `zh-Hant-TW`, có thể dùng cùng script không? Có need content review theo vùng không?
4. Chuỗi tiếng Ả Rập chứa ID `INS-LOC-260` phải hiển thị thế nào để thứ tự ký tự không bị đảo?
5. Người dùng đổi ngôn ngữ khi còn **7 ảnh pending** có bị mất dữ liệu?
6. Push notification gửi khi app đang background phải lấy locale từ đâu? Nếu device mất mạng thì sao?
7. App Store screenshots/Google Play listing được dịch đã đủ để khẳng định **binary UI** đã có locale đó chưa?
8. Các text như privacy consent, subscription price và OS permission descriptions có đường phát hành riêng không?

### 1.5. Các quyết định kiến trúc giả định trong bài

- **Source locale fallback UI:** `en-US` được phê duyệt làm source copy mặc định, nhưng app không xem nó thay thế hợp lệ cho **mọi critical/legal copy vùng**.
- **Locale người dùng chọn:** lưu là **BCP 47 tag hợp lệ được hỗ trợ**, tôn trọng hệ điều hành trước khi có explicit per-app override.
- **Backend:** mã locale đi riêng với quyền tài khoản, bảo đảm `Accept-Language` không là authorization.
- **Offline:** bản dịch resource có thể ở trong binary/cache, nhưng dữ liệu nghiệp vụ không bao giờ bị xóa khi đổi locale.
- **QA release:** 24 critical × 8 locales = **192 critical cells** phải approved; 1 missing ⇒ **NO GO**, kể cả tổng coverage cao.

## 2. Ngôn ngữ, vùng, script và variant: mô hình dữ liệu

### 2.1. Một locale tag gồm những phần nào?

BCP 47 là hệ thống tag nhận diện ngôn ngữ. Tag thường có:

~~~text
language[-Script][-REGION][-variant...][-extensions...]

vi                  language: Vietnamese
vi-VN               language: vi, region: VN
en-US               language: en, region: US
en-GB               language: en, region: GB
pt-BR               language: pt, region: BR
pt-PT               language: pt, region: PT
zh-Hans-CN          language: zh, script: Hans, region: CN
zh-Hant-TW          language: zh, script: Hant, region: TW
sr-Latn-RS          language: sr, script: Latn, region: RS
es-419              language: es, region: 419 (Latin America)
ar-EG               language: ar, region: EG
~~~

Đây là ví dụ phổ biến, không phải mọi tag BCP 47 hợp lệ đều có cùng cấu trúc. Trong BCP 47, **variant** là subtag có ý nghĩa chuẩn hóa cho một biến thể ngôn ngữ cụ thể; `BR` trong `pt-BR` là **region**, không phải BCP 47 variant subtag, dù trong giao tiếp sản phẩm hay gọi "biến thể Brazil".

### 2.2. Hai nghĩa của từ “biến thể”

**Biến thể ngôn ngữ/vùng:** `en-US/en-GB`, `pt-BR/pt-PT`, `zh-Hans/zh-Hant`. Chúng thuộc lựa chọn bản địa hóa và có thể tác động **thuật ngữ, chữ viết, placeholder, văn phong**.

**Biến thể nội dung theo sản phẩm:** copy A/B, tenant riêng, chính sách gói dịch vụ, voice tone, mức thân mật, role kỹ thuật viên/quản lý. Chúng là **content dimensions**, không nên encode kiểu `en-US-beta-tenantA` rồi giả là locale BCP 47 chuẩn.

Nếu có biến thể sản phẩm, dùng model ví dụ `message_key + locale + audience_variant + catalog_version`, mỗi thành phần được xác thực riêng. Không đưa quyền thuê bao hoặc quyết định A/B vào language tag rồi dùng để cấp quyền.

### 2.3. Language không phải nationality

`pt` là tiếng Bồ Đào Nha, không có nghĩa người dùng ở Portugal. `ar` là ngôn ngữ Ả Rập, không chứng minh người dùng đang ở Ai Cập. Người có Apple Account vùng US có thể chọn tiếng Việt; một Android device đặt region GB vẫn có thể đọc tiếng Hoa. **Không dùng locale tag để suy passport, residence, store country hoặc tenant membership**.

### 2.4. Script khác chữ hoa/thường

`zh-Hans` và `zh-Hant` phân biệt chữ giản thể/phồn thể; chỉ `zh-CN`/`zh-TW` có thể dẫn đến suy ra script trong một số môi trường, nhưng khi script quan trọng hãy khai báo và test rõ. Với tiếng Serbia, `sr-Latn` và `sr-Cyrl` là Latin và Cyrillic; không thể tự fallback bằng cách thay ký tự Latin/Cyrillic không review. **Khác script có thể nghiêm trọng hơn khác vùng**.

### 2.5. Region ảnh hưởng cả ngôn từ lẫn format

Một số biến thể vùng khác từ vựng (ví dụ `pt-BR` và `pt-PT`), trong khi ngày, số và đơn vị có thể đi theo một **formatting locale** khác. App nên xác định **language preference** của UI và **formatting locale** riêng có tài liệu; không dùng tên quốc gia trong onboarding làm nguồn duy nhất cho cả hai.

### 2.6. Cách chuẩn hóa tag

Quy tắc đề xuất:

1. Dùng **BCP 47** ở contract backend và analytics config, ví dụ `zh-Hant-TW`.
2. Parse bằng API locale của platform khi có; **không tách bằng `split("-")[1]`** để suy region, vì có script hoặc extensions.
3. Chuẩn hóa casing/canonical form theo locale library tương ứng, kiểm language/script/region.
4. Chỉ chọn trong allowlist app hỗ trợ, không chỉ nhận mọi chuỗi từ input/network.
5. Lưu **requested_locale** và **resolved_locale** riêng để chẩn đoán fallback.
6. Ghi rõ nguồn lựa chọn: explicit app setting, OS app language hoặc system preferences.

Không tự dùng lowercasing ASCII rồi coi `zh-hant-tw` là định dạng hiển thị chuẩn, dù một số parser có thể hiểu case-insensitive.

### 2.7. Locale key không phải translation key

`pt-PT` chỉ là chiều ngôn ngữ. `photo_pending_warning` là **message ID**. Một dòng bản dịch có thể được nhận diện bằng:

~~~text
(product, message_key, locale_tag, content_variant, catalog_version)
~~~

Đặt `message_key` mang nghĩa nghiệp vụ thay vì `text_1`, và không tái sử dụng một key cho hai câu khác ngữ cảnh chỉ vì tiếng Anh giống nhau.

### 2.8. Locale tag không phải authorization

Một user gửi `Accept-Language: pt-PT` không được nhận tài liệu tenant khác hoặc subscription plan khác. Backend validate auth/session/tenant/resource owner độc lập với language resolution. Nếu app muốn thay đổi quyền tính năng theo thị trường, dùng policy pháp lý/sản phẩm được kiểm riêng; **không tin client-provided locale để cấp quyền**.

## 3. Chọn ngôn ngữ và quy tắc fallback có thể giải thích

### 3.1. Ai quyết định ngôn ngữ hiển thị?

Ứng dụng cần policy có thứ tự, ví dụ:

1. **Explicit per-app language** người dùng đã chọn, nếu là locale hỗ trợ.
2. **System per-app language** do OS cho app lựa chọn (nếu nền tảng/phiên bản hỗ trợ).
3. **Preferred languages** của OS, theo thứ tự ưu tiên.
4. **Fallback source language** đã xác minh.

Đây là một policy tham khảo, không là thứ tự bắt buộc của Android/iOS; nhiều OS đã có resolver và API riêng. **Không tạo hai nguồn trạng thái cạnh tranh** giữa app setting và OS app language nếu không có quy trình đồng bộ rõ.

### 3.2. Requested, resolved, formatting và content locale

~~~yaml
requested_ui_locale: "pt-PT"
resolved_ui_locale: "pt-PT"
formatting_locale: "pt-PT"
content_locale: "pt-PT"
country_of_service: "PT"
selection_source: "user_explicit"
translation_catalog_version: "fieldatlas-2.6.0"
~~~

Các trường này **không tự động bằng nhau**. Nếu explicit UI language là `en-GB` nhưng định dạng do vùng hệ thống là `vi-VN`, app phải giải thích cách tổ hợp này theo UX policy. `country_of_service` cần nguồn đáng tin từ business setup, không suy từ locale hay IP.

### 3.3. Fallback chuỗi UI thông thường

Một policy cho **dynamic copy** có thể xét theo thứ tự:

~~~text
request zh-Hant-HK
   -> exact zh-Hant-HK if supported and reviewed
   -> reviewed same-script zh-Hant (or approved region variant)
   -> approved product default en-US for noncritical copy

request pt-PT
   -> exact pt-PT
   -> reviewed generic pt if product has it
   -> approved default en-US for noncritical copy
~~~

**Không** mặc định `pt-PT → pt-BR` hoặc `zh-Hant → zh-Hans` an toàn về nội dung. Có trường hợp dùng fallback này sau review, nhưng phải có **explicit policy và người duyệt**, nhất là thuật ngữ kỹ thuật, pháp lý hoặc thông báo nguy cơ dữ liệu.

### 3.4. OS resource resolver và backend fallback là hai lớp

Android/iOS có cơ chế chọn tài nguyên được đóng gói dựa trên locale preferences và resource configuration. **Không tự viết lại một chuỗi fallback giả định rồi tuyên bố OS luôn chọn đúng thứ tự đó**. Với backend/CMS, team có thể định nghĩa fallback graph riêng vì server không có đầy đủ Android/iOS resolver. Kiểm thực tế requested/resolved tại cả hai nơi, tránh trường hợp app UI một ngôn ngữ còn remote copy một ngôn ngữ khác mà không chủ ý.

### 3.5. Fallback phải tránh trộn ngôn ngữ mất kiểm soát

Nếu `pt-PT` có 95% text nhưng 5% rơi về `en-US`, app có thể hiện hai ngôn ngữ trong một form. Điều này không luôn nghiêm trọng với nhãn phụ, nhưng cần:

- Báo **missing key IDs** ở pipeline/QA, không ở log khách hàng.
- Có threshold theo cấp độ key.
- Không đưa fallback tự do vào màn privacy/legal/payment.
- Quy định text nào có thể hiển thị bản fallback tạm.
- Gắn resolved locale ở diagnostics được phép.

### 3.6. Critical copy phải có chính sách chặt hơn

Nhóm cần dịch và duyệt 100% trước phát hành vùng tương ứng:

- `photo_pending_warning`: “Ảnh chưa gửi, không xóa ứng dụng hoặc dữ liệu”.
- `discard_unsynced_confirmation`: xác nhận mất bản nháp.
- Privacy consent/data deletion statement.
- Payment/subscription terms nếu tính năng có.
- Permissions rationale, cảnh báo không cấp quyền.
- Accessibility labels cho hành động nguy hiểm.

Nếu critical key `pt-PT` thiếu, policy của case là **NO GO**, không thay bằng `pt-BR` hoặc `en-US` rồi đánh "complete". Điều kiện pháp lý có thể cần copy riêng từng quốc gia, thậm chí cùng một language.

### 3.7. Điều gì xảy ra với unknown locale?

Nếu client báo `zz-QQ` (không thuộc supported list), backend không được vỡ trang hay trả raw key. Với message **noncritical**, có thể dùng default approved catalog; với **critical**, kiểm khả năng chọn một locale được phê duyệt hoặc **chặn thao tác cần cảnh báo** cho tới khi có wording hợp lệ theo policy. Ghi `requested_locale=unsupported` dưới dạng an toàn, không lưu tùy tiện raw headers gây PII/log noise.

### 3.8. Người dùng đổi locale trong lúc đang nhập liệu

Việc đổi label/câu thông báo không được thay **domain state**: form values, ảnh chụp, transaction IDs, pending uploads, authenticated owner và outbox states phải giữ nguyên. Nếu Android Activity recreation hoặc SwiftUI view refresh xảy ra, model persisted vẫn còn. Điều kiện “dịch thành công” phải kèm **không mất biên bản**.

## 4. Kiến trúc tài nguyên bản dịch và trách nhiệm từng nguồn

### 4.1. Bốn nhóm văn bản không nên lưu cùng một kiểu

| Nhóm | Ví dụ | Nguồn đúng | Quy tắc phát hành |
| --- | --- | --- | --- |
| UI static | Nhãn nút, tiêu đề, Empty state | Android resources / iOS catalogs | Qua build/release |
| Copy động do sản phẩm quản | Banner, thông điệp trạng thái | Backend/CMS có phiên bản | Catalog/version/locale/cache policy |
| Nội dung người dùng tạo | Ghi chú, địa chỉ, ảnh, file | Business DB/file store | **Không tự dịch/ghi đè bản gốc** |
| Nội dung pháp lý/OS/Store | Privacy, terms, permission descriptions, listing | Nguồn chuyên biệt theo quy định | Review và release gates riêng |

Không dùng remote config để đổi tùy tiện `camera_permission_reason` trong iOS Info.plist mà mong OS cập nhật: nhiều nội dung hệ thống lấy từ **bundle đã đóng gói**. Không hardcode remote legal text chỉ vì dễ cập nhật; cần policy version và thị trường.

### 4.2. Sơ đồ luồng bản dịch

~~~mermaid
flowchart TB
  A["Product copy + stable message keys"] --> B["Glossary + screenshots + placeholders"]
  B --> C["Translation management + locale variants"]
  C --> D["Linguistic and legal review"]
  D --> E{"Approved / safe to ship?"}
  E -->|No| F["Block critical key or correct translation"]
  E -->|Yes| G["Export Android resources / iOS catalogs"]
  E -->|Yes| H["Publish versioned backend copy"]
  G --> I["Build + i18n CI + device QA"]
  H --> J["Cache/ETag/locale policy + integration QA"]
  I --> K["Release gate by app/build/locale"]
  J --> K
~~~

Một TMS (Translation Management System) có thể hỗ trợ workflow, nhưng **không mặc định nó sinh resource files đúng**. Pipeline phải xác minh syntax, escaping, placeholders, revision, approvals và output của toolchain thực.

### 4.3. Định nghĩa translation key

~~~yaml
key: "photo_pending_warning"
owner: "mobile-data-integrity"
source_locale: "en-US"
source_text: "Some photos are not uploaded. Keep the app and your drafts until sync is confirmed."
meaning: "Warning before destructive data action"
screen: "offline/outbox"
criticality: "P0_DATA_SAFETY"
parameter_schema: []
max_visual_lines: "context-dependent"
required_locales:
  - "vi-VN"
  - "en-US"
  - "en-GB"
  - "pt-BR"
  - "pt-PT"
  - "zh-Hans-CN"
  - "zh-Hant-TW"
  - "ar-EG"
approval_required: ["linguistic", "data-safety", "product"]
~~~

Thông tin này **minh họa schema quản trị** (không phải cú pháp Android/iOS resource). Người dịch phải biết **khi nào, ở màn nào, với nút nào** chuỗi được dùng để không dịch “Discard” thành một hành động vô hại trong khi thực tế xóa ảnh chưa đồng bộ.

### 4.4. Quy tắc tên key

Khuyến nghị `feature.context.intent` hoặc `feature_context_intent`, nhất quán với toolchain:

- `offline.photo_pending_warning`.
- `inspection.save_draft_action`.
- `auth.session_expired_message`.
- `subscription.restore_purchase_action`.

Android resource names thường có ràng buộc ký tự so với TMS key; có thể map `offline.photo_pending_warning` → `offline_photo_pending_warning`. **Không giả runtime Android hỗ trợ `R.string.offline.photo_pending_warning`**; giữ mapping một–một và kiểm tự động.

### 4.5. Không dùng bản dịch nguồn làm identity

Hai nút đều hiển thị "OK" không có nghĩa cùng một purpose. Một câu "Continue" trong onboarding, mua hàng hoặc xóa dữ liệu có ngữ cảnh khác. Tách keys để reviewer điều chỉnh phrasing mà không làm thay hành vi khác. Không dùng chuỗi tiếng Anh làm database primary key cho message.

### 4.6. Fallback không được ẩn trong TMS

TMS có thể cho “inherit translation” giữa ngôn ngữ/vùng. Pipeline phải phân biệt:

~~~text
translation_state:
  translated_approved
  translated_draft
  inherited_reviewed
  fallback_unreviewed
  missing
  obsolete
~~~

Với critical keys, chỉ `translated_approved` hoặc `inherited_reviewed` **nếu policy cho phép cụ thể** mới được tính complete. Không đếm `fallback_unreviewed` là đã dịch.

### 4.7. Chốt phiên bản giữa app và backend

App 2.6.0 có thể chứa `catalog_version=fieldatlas-2.6.0`. Backend dynamic copy có revision riêng và nên khai báo min/max app capabilities. Khi có message mới mà app cũ chưa có placeholder schema phù hợp, backend cần trả safe version hoặc error/feature guard, **không** gửi một template app cũ không hiểu.

### 4.8. Translation asset không phải nơi đặt secrets

Android resources, iOS catalogs và remote copy bundles có thể được đọc từ binary/cache. Không đặt API keys, access tokens, private tenant data hoặc chưa công bố nội dung bí mật vào bản dịch chỉ để “giấu bằng ngôn ngữ”. Quyền truy cập dữ liệu nghiệp vụ phải được server kiểm độc lập locale.

## 5. Android resources: language, region và script qualifiers

### 5.1. Cây tài nguyên nguồn

Android dùng resource qualifiers để chọn nội dung phù hợp cấu hình/ngôn ngữ. Một sơ đồ có thể là:

~~~text
app/src/main/res/
  values/strings.xml                  # default, full required fallback
  values-vi/strings.xml               # generic Vietnamese
  values-en-rGB/strings.xml           # British English
  values-pt-rBR/strings.xml           # Brazilian Portuguese
  values-pt-rPT/strings.xml           # European Portuguese
  values-b+zh+Hans+CN/strings.xml     # BCP 47 script+region resource
  values-b+zh+Hant+TW/strings.xml
  values-ar/strings.xml               # Arabic for RTL exercise
~~~

**Chú ý cú pháp:** Android resource folder **không** viết `values-pt-PT` để biểu diễn country qualifier kiểu cũ; dạng điển hình là `values-pt-rPT`. Khi cần script tag, dùng `b+...` locale qualifier theo tài liệu Android và kiểm version/toolchain. Không nên copy tên file trong ví dụ mà bỏ qua `aapt2` validation hoặc Android resource matching rules.

### 5.2. Bản default phải có đủ keys để tránh crash

`res/values/strings.xml` nên chứa **bộ resource bắt buộc đầy đủ**, kể cả khi locale mặc định business là `en-US`. Android có resolver riêng khi thiết bị không có bản dịch tương ứng; source default giúp UI có nội dung và không fail vì thiếu resource. Tuy vậy, một fallback default **không chứng minh content review đã đạt** cho locale mục tiêu hoặc các text pháp lý.

Các strings Android/XML:

~~~xml
<resources>
    <string name="app_name">FieldAtlas</string>
    <string name="inspection_save_draft">Save draft</string>
    <string name="offline_photo_pending_warning">
        Some photos are not uploaded. Keep your drafts until sync is confirmed.
    </string>
    <string name="sync_failed_message">
        Sync failed for %1$s. Please retry.
    </string>
    <string name="inspection_local_reference" translatable="false">
        FA-LOCAL
    </string>
</resources>
~~~

`translatable="false"` chỉ dùng cho giá trị thực sự không nên dịch (ví dụ mã kỹ thuật), **không** để che cảnh báo chưa được dịch. Android string XML có escaping rules cho apostrophes, quotes và format arguments; build phải validate cả resource biến thể.

### 5.3. Override theo ngôn ngữ/vùng

~~~xml
<!-- res/values-pt-rBR/strings.xml -->
<resources>
    <string name="inspection_save_draft">Salvar rascunho</string>
</resources>
~~~

~~~xml
<!-- res/values-pt-rPT/strings.xml -->
<resources>
    <string name="inspection_save_draft">Guardar rascunho</string>
</resources>
~~~

Không ghép hai khối này thành cùng một translation `pt` nếu sản phẩm đã quyết định copy khác vùng. Ngược lại, không nhân bản hàng nghìn key giống hệt ở hai vùng chỉ để tăng % coverage: có thể tổ chức generic `values-pt` và overrides theo vùng **khi review/traceability cho phép**.

### 5.4. Quy tắc fallback của Android là resolution theo qualifier

Android chọn resource dựa trên locale list, language/script/region và các cấu hình khác. **Không mô tả thuật toán như một quy tắc tuyệt đối “exact → same region → English” tự viết**; giải pháp đúng là:

1. Khai báo qualifiers hợp lệ.
2. Giữ default resources.
3. Ghi testcase requested locale/expected resource khi có review.
4. Chạy trên emulator/device target APIs.
5. So result với resource resolution thực tế.

Nếu team cần backend fallback riêng, hãy định nghĩa theo business copy policy; không giả backend có được thuật toán Android mặc định.

### 5.5. Plural XML không phải string nối

~~~xml
<resources>
    <plurals name="pending_photos_count">
        <item quantity="one">%1$d photo is waiting</item>
        <item quantity="other">%1$d photos are waiting</item>
    </plurals>
</resources>
~~~

Kotlin:

~~~kotlin
fun pendingPhotoLabel(context: android.content.Context, pending: Int): String {
    require(pending >= 0)
    return context.resources.getQuantityString(
        R.plurals.pending_photos_count,
        pending,
        pending
    )
}
~~~

Phần **lựa chọn plural category** do Android/locale data quyết định, còn đối số `pending` thứ hai dùng để render `%1$d`. Khi có locale tiếng Ả Rập hoặc ngôn ngữ khác, phải cung cấp các category được yêu cầu và kiểm trên target runtime; **không mặc định quy tắc one/other tiếng Anh áp cho toàn thế giới**.

### 5.6. Formatted strings cần placeholder bảo toàn

~~~xml
<resources>
    <string name="synced_record_message">
        %1$s was synced at %2$s
    </string>
</resources>
~~~

~~~kotlin
fun syncMessage(context: android.content.Context, recordCode: String, time: String): String {
    return context.getString(R.string.synced_record_message, recordCode, time)
}
~~~

Translator có thể đổi **thứ tự** tham số bằng `%2$s`, `%1$s` theo ngôn ngữ. Không cho phép tự đổi kiểu `%1$d` thành `%1$s` khi code truyền integer mà chưa update contract. Với user-generated content, cân nhắc direction isolation và tránh injection kiểu HTML/markup.

### 5.7. Jetpack Compose dùng resource, không hardcode

~~~kotlin
@Composable
fun PendingSyncBanner(pending: Int) {
    val message = androidx.compose.ui.res.pluralStringResource(
        R.plurals.pending_photos_count,
        pending,
        pending
    )
    androidx.compose.material3.Text(text = message)
}
~~~

Compose không thay đổi nguyên tắc: resource/pseudolocale/RTL, formatter và language state vẫn phải được QA. Một composable được recompose nhiều lần **không** được xóa/ghi lại dữ liệu nghiệp vụ hoặc phát analytics “đã chuyển ngôn ngữ” vô hạn.

### 5.8. String arrays, gender và rich text

`string-array` có ích cho danh sách cố định nhưng không dùng **index** của chuỗi dịch làm domain enum ID; thứ tự và nội dung có thể được thay đổi. Với giới tính/ngữ pháp, tạo message patterns/keys có ngữ cảnh hoặc ICU MessageFormat ở lớp thực sự hỗ trợ; **Android `getString()` thông thường không phải runtime ICU MessageFormat tổng quát**. Nếu dùng HTML/Spanned text, escape và sanitize nội dung động; không chèn nội dung từ người dùng thẳng vào markup.

## 6. Android per-app language, vòng đời và trạng thái màn hình

### 6.1. Khi user tự chọn language

Android có cơ chế hỗ trợ **per-app language preferences** từ Android 13 và có các API tương thích qua AndroidX AppCompat tùy version/cấu hình. Với dự án dùng AppCompat phù hợp, ví dụ:

~~~kotlin
import androidx.appcompat.app.AppCompatDelegate
import androidx.core.os.LocaleListCompat

fun selectPortuguesePortugal() {
    AppCompatDelegate.setApplicationLocales(
        LocaleListCompat.forLanguageTags("pt-PT")
    )
}

fun followSystemLanguages() {
    AppCompatDelegate.setApplicationLocales(
        LocaleListCompat.getEmptyLocaleList()
    )
}
~~~

Đây là ví dụ API cho app có dependency/cấu hình AppCompat phù hợp, không là cách duy nhất trong Compose/native Activity. Cần kiểm **Android 13+ system language settings**, AndroidX AppCompat version, activity recreation, locale config generation/declared supported locales và backup/persistence theo tài liệu hiện hành. **Không** gán trực tiếp `Locale.setDefault()` toàn process như chiến lược UI chuẩn, vì dễ ảnh hưởng định dạng và những context khác.

### 6.2. Language config và danh sách locale được công bố

Các lựa chọn per-app language hiển thị cho user cần tương ứng các resource đã thực sự có; dự án có thể dùng **auto-generated LocaleConfig** khi toolchain hỗ trợ hoặc cấu hình thủ công theo app. Đừng bật cả hai cấu hình trái nhau, không công bố `pt-PT` là “được hỗ trợ hoàn chỉnh” nếu critical `photo_pending_warning` còn missing.

### 6.3. Activity recreation có thể làm mất draft nếu state sai

Một lần đổi locale có thể dẫn tới **configuration change/Activity recreation**. Vì vậy:

- Dùng `ViewModel` / saved state phù hợp cho UI đang nhập.
- Dùng Room/SQL hoặc storage bền cho biên bản và staged photo originals.
- Không khởi tạo lại outbox operation ID khi Activity mới được tạo.
- Không gọi backend upload hoặc submit biểu mẫu chỉ vì UI được tái tạo.
- Không phát “create draft” lần thứ hai khi strings cập nhật.

**Chuyển ngôn ngữ thành công nhưng mất 7 ảnh chưa sync** là **FAIL**, dù UI copy đúng.

### 6.4. Không giữ reference đến Activity Context đã bị hủy

Nếu repository hoặc singleton cache `context.getString()` sau khi locale đổi, có thể giữ text cũ hoặc leak Activity. Thiết kế resource lookup theo **context/configuration mới**, tránh cache chuỗi đã localized không có locale key/revision. Nếu cần cache, dùng key `(resolvedLocale, catalogVersion, messageKey)`.

### 6.5. Biến thể miền Android và i18n test

| Trường hợp | Hành vi mong đợi |
| --- | --- |
| Thiết bị `en-US`, app explicit `pt-PT` | UI resources `pt-PT` theo policy |
| System languages `[zh-Hant-TW, en-US]` | Resolver chọn tài nguyên phù hợp ưu tiên |
| App set `follow system` | App override được xóa theo API hỗ trợ |
| App locale đổi khi Form có 7 photos pending | Business state/files không mất |
| User đổi OS language khi app đang background | App refresh resources đúng khi tiếp tục |
| Device `ar-EG` | UI RTL/bidi tested, không chỉ copy translated |
| App build thiếu một critical locale | Release gate FAIL, không coi default fallback là pass |

### 6.6. Resource XML và pseudo locale

Android hỗ trợ các cơ chế **pseudolocalization** trên môi trường test (thường thấy `en-XA` để mở rộng text và `ar-XB` cho mô phỏng RTL), cần bật và chạy đúng emulator/build configuration. Pseudo không thay review của native Arabic/Portuguese speakers; nó phát hiện layout hardcode/clip/truncation và Bidi issues. Không đưa pseudo locale vào danh sách ngôn ngữ marketing production.

### 6.7. Android notifications và background resources

Foreground app có locale UI có thể khác locale của **notification payload** do server dựng. Với WorkManager/job chạy background khi app language thay đổi, tránh dùng Context/cached strings cũ; quyết định:

- Notification text tạo trên device dùng locale nào theo app policy?
- Notification text server-rendered dùng locale preference/version đã sync nào?
- Khi offline chưa sync lựa chọn mới, payload theo language cũ có được chấp nhận không?
- Có privacy/permissions constraints khi notification hiển thị trên lock screen không?

System-generated notification/permission copy do OS điều khiển không nhất thiết đổi theo app preference. Không hứa app dịch toàn bộ prompt của Android OS.

### 6.8. Android formatting không dùng resource string để parse

~~~kotlin
import java.text.NumberFormat
import java.util.Locale

fun localizedDecimal(value: Double, localeTag: String): String {
    val locale = Locale.forLanguageTag(localeTag)
    return NumberFormat.getNumberInstance(locale).format(value)
}
~~~

Chỉ dùng cho **display**. Đừng gửi `localizedDecimal(1234.56, "pt-PT")` như một numeric API payload hoặc dùng `String.toDouble()` trên chuỗi trình bày. Chuyển đổi từ form text cần locale-aware parsing và validation theo nghiệp vụ; dùng kiểu số/decimal typed trên wire/storage.

## 7. iOS String Catalogs, .strings, .stringsdict và Info.plist

### 7.1. Source of truth cho bản dịch iOS

Trong quy trình Xcode hiện đại, **String Catalogs (`.xcstrings`)** quản lý các localizations và những variation như plural trong editor. Một project có thể vẫn dùng **`.strings`** hoặc **`.stringsdict`** vì tương thích/legacy; không phải mọi dự án dùng một format giống nhau.

~~~text
FieldAtlas iOS project (illustrative)
  Localizable.xcstrings
  InfoPlist.strings / supported catalog workflow
  en.lproj/... (legacy resources, if used)
  pt-PT.lproj/... (legacy, when configured)
  localized storyboards / asset variants if applicable
~~~

Không tự tạo JSON `.xcstrings` bằng cách đoán schema khi Xcode có editor/extraction/build validation; nếu tự động export/import, dùng công cụ đã kiểm với Xcode version và test output.

### 7.2. SwiftUI Text và nội dung source

Ví dụ dễ extract:

~~~swift
import SwiftUI

struct DraftActions: View {
    let pendingPhotos: Int

    var body: some View {
        VStack(alignment: .leading) {
            Text("Save draft")
            Text("Pending photos: \(pendingPhotos)")
        }
    }
}
~~~

String Catalog trong Xcode cần có bản dịch tương ứng. **Interpolated localization** không phải bảo đảm tự chuyển thành plural đúng cho mọi ngôn ngữ: phải cấu hình plural variation khi ngữ pháp yêu cầu, review các category và kiểm thiết bị. Không nối `"Pending photos: " + String(count)` rồi xem đó là câu đã được dịch chuẩn.

### 7.3. Stable key và translator context

App có thể dùng key riêng được quản trong registry, ví dụ `inspection.save_draft`; cần mapping/extraction nhất quán trong Xcode/toolchain. Một ví dụ dùng localized resource có default/source:

~~~swift
import Foundation

let saveDraftResource = LocalizedStringResource(
    "inspection.save_draft",
    defaultValue: "Save draft",
    comment: "Action button: persist the current inspection locally"
)
let saveDraftTitle = String(localized: saveDraftResource)
~~~

API/availability có thể phụ thuộc iOS/Swift toolchain; xác nhận project target và Xcode extraction. Đừng tạo localized key **động từ server** rồi giả Xcode có thể tự extract tất cả; remote content phải qua catalog/version resolver khác. Nếu source-string key được dùng mặc định, đừng thay text nguồn tùy tiện mà không theo dõi key migration.

### 7.4. Legacy Localizable.strings

~~~text
/* en.lproj/Localizable.strings */
"inspection.save_draft" = "Save draft";
"offline.photo_pending_warning" = "Some photos are not uploaded.";

/* pt-PT.lproj/Localizable.strings */
"inspection.save_draft" = "Guardar rascunho";
"offline.photo_pending_warning" = "Algumas fotografias ainda não foram enviadas.";
~~~

Đây là minh họa **hai file tách biệt**, không ghép comments và keys của cả hai locale vào một file thật. Build/test cần bảo đảm đúng project localization settings và bundle, không chỉ có file nằm trong source tree.

### 7.5. Plural trên iOS phải dùng variation phù hợp

String Catalogs hỗ trợ cấu hình **plural substitutions/variations** theo locale và tooling; trong dự án legacy, `.stringsdict` có thể dùng các plural rule keys. Không copy plurals Android XML vào iOS. Với SwiftUI `Text` và Foundation localized resources, cần test:

- 0, 1, 2 và nhiều số theo locale.
- Category tiếng Ả Rập, ngôn ngữ có few/many/zero khi relevant.
- Placeholder kiểu integer/float/string.
- Dynamic Type và VoiceOver announcement.

Đừng tự viết `if count == 1 { singular } else { plural }` thành quy tắc chung cho mọi language.

### 7.6. InfoPlist localization cho permission usage

Các khóa permission usage descriptions trong Info.plist có thể cần bản dịch được **đóng gói** đúng cách, thường qua `InfoPlist.strings` hoặc workflow Xcode hỗ trợ. Ví dụ:

~~~text
/* en.lproj/InfoPlist.strings */
"NSCameraUsageDescription" = "Camera access lets you attach photos to inspections.";

/* pt-PT.lproj/InfoPlist.strings */
"NSCameraUsageDescription" = "O acesso à câmara permite anexar fotografias às inspeções.";
~~~

**Hai locale phải nằm trong hai file riêng** trên disk. Danh sách permission usage keys thực tế phụ thuộc capabilities và OS SDK; thiếu description bắt buộc có thể gây reject/crash/không mở được quyền. Một remote translation JSON tải sau launch **không thay đổi trực tiếp** system permission prompt description đã ở binary. Cần test simulator/device ở từng language.

### 7.7. App Store listing language khác binary localization

App Store Connect metadata/screenshots/release notes được quản theo **store localizations và availability**; chúng không tự dịch `Localizable.xcstrings`. Ngược lại, app binary hỗ trợ `pt-PT` không có nghĩa listing pt-PT đã được team marketing/reviewer duyệt. Ghi hai release gates riêng: **in-app strings** và **store listing/permissions/privacy**.

### 7.8. iOS extensions, widgets và asset localization

Widget, Notification Content/Service extensions, App Intents, watchOS companion nếu có có **bundle/localization/resource configuration** riêng cần kiểm. Không giả widget tự tìm được strings của main app nếu không có shared resources/API. Images có text, voice prompts, in-app tutorials và PDFs cần chính sách translation/locale versions riêng; ưu tiên tránh text baked vào ảnh khi có thể để hỗ trợ accessibility/expansion.

## 8. iOS language preferences, SwiftUI locale và scene lifecycle

### 8.1. Hệ điều hành cung cấp app language preferences

iOS hỗ trợ lựa chọn ngôn ngữ app theo cấu hình hệ thống/ứng dụng và bản dịch đã khai báo. Đội cần đảm bảo iOS project **công bố các localization thực**, và nên ưu tiên cơ chế được OS hỗ trợ. **Không giả** một call `Locale.current = ...` sẽ đổi ngôn ngữ toàn app: Foundation `Locale` là value/configuration, không phải biến toàn cục để set như vậy.

### 8.2. SwiftUI environment locale có phạm vi cụ thể

Ví dụ khi muốn xem trước format/UI được viết đúng với locale trong preview hoặc một subtree:

~~~swift
import SwiftUI

struct InspectionPreview: View {
    var body: some View {
        VStack {
            Text("Save draft")
            Text(Date.now, style: .date)
        }
        .environment(\.locale, Locale(identifier: "pt_PT"))
    }
}
~~~

Đây là minh họa **SwiftUI environment**: nó tác động các view/formatters nhận environment nhưng **không đảm bảo mọi API Foundation, `NSLocalizedString`, InfoPlist usage text hoặc hệ thống OS prompts** cùng đổi. Nếu sản phẩm cần in-app language override riêng, thiết kế và kiểm resource resolver cùng toàn bộ UIKit/SwiftUI/code paths, không chỉ set environment ở một màn.

### 8.3. Một trạng thái cho nhiều scenes

App iPadOS có thể có nhiều scenes/windows. Khi người dùng đổi app language:

- Trạng thái language selection được lưu ở scope đã định.
- Mọi scene được cập nhật hoặc có lifecycle refresh hợp lý.
- Form values/validation errors/local records giữ nguyên.
- Không lưu text đã localized như business enum; lưu stable code.
- Không phát duplicate upload/analytics vì views được render lại.
- Các alerts đã mở/permission prompts đang hiển thị có policy refresh.

### 8.4. SwiftUI Text và backend messages phải độc lập

`Text("Save draft")` có thể được Xcode catalog localize, nhưng nội dung backend trả về `"Server busy"` là dữ liệu runtime, **không tự vào catalog chỉ vì được đặt trong `Text(dynamicString)`**. Backend nên gửi **stable error code** để client localize khi phù hợp hoặc một **localized server message** với catalog version và locale. Không gán raw server prose làm `LocalizedStringKey` rồi mong resource extraction tự biết mọi câu.

### 8.5. Foundation formatting theo locale đã chọn

~~~swift
import Foundation

func displayDecimal(_ value: Decimal, localeId: String) -> String {
    let formatter = NumberFormatter()
    formatter.locale = Locale(identifier: localeId)
    formatter.numberStyle = .decimal
    return formatter.string(from: value as NSDecimalNumber) ?? "—"
}

func displayDate(_ date: Date, localeId: String) -> String {
    let formatter = DateFormatter()
    formatter.locale = Locale(identifier: localeId)
    formatter.dateStyle = .medium
    formatter.timeStyle = .none
    return formatter.string(from: date)
}
~~~

Trên app thực, formatter allocation/caching cần xử lý performance/thread-safety và locale changes thích hợp. **Date/Decimal vẫn lưu ở typed canonical value**, không ghi chuỗi đã format vào DB/network.

### 8.6. Language selection không thay quyền backend

Giả sử `USER-A / TENANT-EAST` đổi từ `vi-VN` sang `ar-EG`; việc đổi language không được cấp quyền đọc ảnh `USER-B / TENANT-WEST`. Bảo mật phải dựa authn/authz server, không dựa `Locale.preferredLanguages` hoặc screen translations.

### 8.7. iOS pseudo/localization preview và QA

Xcode có các công cụ/pseudolanguage testing ở những phiên bản hỗ trợ, ví dụ **Double-Length Pseudolanguage** và chế độ RTL khi có. Cần kiểm chính xác tên/chức năng trong toolchain thực. Test trên thiết bị với `pt-PT`, `zh-Hant-TW`, `ar-EG` thật để bảo đảm font, line breaking, VoiceOver và permission rationale; pseudo chỉ bắt lỗi layout sơ bộ.

### 8.8. Background notifications trên iOS

Local notifications được tạo trên device, remote push payload được server/notification service điều khiển; system alerts/prompt do iOS điều khiển có ngôn ngữ/metadata riêng. Cần xác định **notification preference snapshot** khi payload được tạo, cách đồng bộ khi user đổi language offline và cache invalidation. Không chứa nội dung biên bản nhạy cảm trong lock-screen notification chỉ để dịch đầy đủ.

## 9. Biến số, plural, giống ngữ pháp và ngữ cảnh văn bản

### 9.1. Không xây câu bằng cách nối các mảnh bản dịch

Phản mẫu:

~~~text
translate("You have") + " " + count + " " + translate("pending photos")
~~~

Cách này ép mọi ngôn ngữ theo trật tự câu tiếng Anh, làm sai plural và các dạng biến cách. Thay bằng **một message template trọn câu** có typed placeholders và translator context. Trong một số ngôn ngữ, cả danh từ, tính từ, đại từ hoặc giới từ thay đổi theo số/giới/địa vị.

### 9.2. Placeholder là một hợp đồng dữ liệu

Ví dụ:

~~~yaml
key: "inspection.sync_status"
source_text: "{recordCode} was synced at {syncTime}"
parameters:
  recordCode:
    type: "opaque_display_identifier"
    required: true
  syncTime:
    type: "localized_time_display"
    required: true
notes: "Record code should retain Latin LTR order in RTL UI."
~~~

Thứ tự hiển thị có thể đảo theo locale, nhưng **tên/thứ tự đối số và kiểu phải được kiểm**. Nếu từ `String` chuyển sang `Int`, cập nhật code và bản dịch/CI cùng release, không để runtime format exception trên một ngôn ngữ hiếm.

### 9.3. Plural categories không giống mọi ngôn ngữ

CLDR xác định các nhóm cardinal/ordinal cho từng locale, có thể gồm `zero, one, two, few, many, other`. Ví dụ **tham khảo theo các quy tắc thông dụng**:

| Ngôn ngữ | Những giá trị cần test | Tại sao |
| --- | --- | --- |
| English | 0, 1, 2 | `one/other` |
| Vietnamese | 0, 1, 2, 10 | Cấu trúc số nhiều thường không như tiếng Anh |
| Arabic | 0, 1, 2, 3, 11, 100 | Có nhiều category, RTL |
| Portuguese BR/PT | 0, 1, 2, 21 | Quy tắc CLDR/grammar có thể khác vùng |
| Chinese Hans/Hant | 0, 1, 2, 100 | Không áp tiếng Anh mặc định |

**Không coi bảng là định nghĩa đầy đủ của CLDR**: các tập/cơ chế cũng phân biệt cardinal/ordinal, số nguyên/phân số và có thể thay đổi theo CLDR version. Dùng plural resolution của platform/ICU/formatter đã được kiểm, rồi QA các trường hợp biên.

### 9.4. ICU MessageFormat và khả năng tương thích

Một template tổng quát trong hệ hỗ trợ ICU MessageFormat có thể có dạng:

~~~text
{count, plural,
  =0 {No photos are pending}
  one {# photo is pending}
  other {# photos are pending}
}
~~~

**Đây là cú pháp minh họa ICU MessageFormat**, không phải nội dung có thể đặt nguyên xi vào Android `<string>` rồi gọi `getString()`, cũng không phải cú pháp tự động của iOS String Catalog. Nếu dùng shared TMS/exporter, cần **renderers đã kiểm** cho Android plurals, iOS String Catalog variations hoặc runtime MessageFormat cụ thể. Kiểm an toàn khi dịch fragment có dấu ngoặc/quote và placeholders.

### 9.5. Context quyết định bản dịch

Từ tiếng Anh “Save” có thể nghĩa là lưu biên bản, tiết kiệm tiền hoặc cứu giúp. Vì vậy:

- `inspection.save_draft_action`: lưu local chưa sync.
- `subscription.savings_label`: số tiền tiết kiệm.
- `contact.save_button`: lưu liên hệ.

Không chia sẻ cùng key `save` nếu khác tác vụ. Cung cấp screenshot, vị trí, nguy cơ và nút kế bên cho translator, đặc biệt destructive actions.

### 9.6. Placeholder không tự đảm bảo an toàn XSS hoặc Bidi

Nếu template HTML/Markdown do backend trả, việc thay `{recordName}` bằng nội dung user có thể tạo HTML injection, link giả hoặc bẻ thứ tự text trong RTL. Cần escape/sanitize theo **rendering context**, dùng text components/attributed strings an toàn và isolate direction cho ID/số/URL. Không dùng `String.format` để tránh injection ở mọi định dạng một cách tuyệt đối.

### 9.7. Gender, politeness và audience variants

Nếu cần câu theo gender của subject, tiếng Pháp/Tây Ban Nha/Ả Rập có thể cần chọn các dạng ngữ pháp. Đừng suy gender từ account name, quốc gia hoặc ảnh; nếu không cần thu thông tin cá nhân, có thể viết copy trung tính. Các biến thể theo người dùng như **formal/informal** có thể là `content_variant=formal`, **không là mã BCP 47 giả**.

### 9.8. Dịch một trạng thái nghiệp vụ bằng stable enum

Backend lưu `PENDING_UPLOAD`, `ACKED`, `FAILED_RETRYABLE`; UI map thành:

~~~text
PENDING_UPLOAD -> sync.status.pending
ACKED          -> sync.status.confirmed
FAILED_RETRYABLE -> sync.status.retryable_failure
~~~

Đừng lưu `"Đang tải lên"` vào database rồi so string để xác định trạng thái, vì locale đổi sẽ phá logic. Đừng hiển thị “Đã đồng bộ” cho `PENDING_UPLOAD` chỉ vì translation key đặt nhầm.

## 10. Định dạng số, ngày giờ, tiền tệ, đo lường và lịch

### 10.1. “Locale” ở đây là format locale, không nhất thiết UI language

Chính sách có thể chọn:

- **Language UI:** explicit app language, ví dụ `en-GB`.
- **Formatting locale:** theo app setting hoặc OS regional preferences, ví dụ `vi-VN`, đã giải thích trong UX.
- **Business timezone:** theo địa điểm công việc, ví dụ `Asia/Ho_Chi_Minh`, khác timezone hiện tại của điện thoại.
- **Currency code:** lấy từ giao dịch/sản phẩm, ví dụ `EUR`, không suy chỉ vì ngôn ngữ `pt-PT`.

Không ép `Locale.current` cho mọi thứ nếu app có explicit UI language override, và không tự đổi giá trị nghiệp vụ khi đổi cách hiển thị.

### 10.2. Số thập phân không phải chuỗi trung tính

Số thực `1234.56` có thể hiển thị dạng `1,234.56` hoặc `1.234,56` tùy locale và library/numbering system. Nhưng khi gửi backend:

~~~json
{
  "inspection_distance_meters": "1234.56",
  "numeric_schema": "decimal-string",
  "display_locale_at_capture": "pt-PT"
}
~~~

Schema trên chỉ là cách encode **decimal canonical** minh họa; API thật có thể dùng số JSON hoặc decimal protocol khác. Không truyền chuỗi đã format "`1.234,56`" làm `distance` rồi để server parse theo dấu chấm mặc định.

### 10.3. Dùng decimal chính xác cho tiền

Với giao dịch tiền tệ, `Double` dễ có binary floating-point rounding không phù hợp. Dùng `BigDecimal` trên JVM hoặc `Decimal/NSDecimalNumber` trên Swift và currency ISO code đã xác thực. Việc đổi ngôn ngữ/region chỉ đổi representation theo policy, **không thay số tiền, tỷ giá hoặc quyền mua hàng**.

### 10.4. Currency presentation và business pricing là hai lớp

Một giá 10,00 EUR có thể hiện ký hiệu, vị trí, spacing khác giữa locale. Nhưng:

- Giá sản phẩm/in-app purchase phải đến từ nguồn StoreKit/Google Play Billing hoặc backend có thẩm quyền theo luồng tương ứng.
- Không tự đổi `EUR → USD` vì user chọn `en-US`.
- Không tự tính VAT/tax theo `Accept-Language`.
- Không render giá mua hàng từ catalog cũ thay vì pricing data thực.
- Có test VoiceOver/TalkBack đọc currency đúng.

### 10.5. Date, time, calendar và timezone

Lưu thời gian sự kiện theo instant UTC với timezone/canonical timestamp khi cần; hiển thị theo policy locale/timezone. Không hardcode `dd/MM/yyyy` rồi dùng toàn cầu: thứ tự ngày/tháng, tên tháng, 12/24 giờ, cách dùng lịch có thể khác. Với lịch hẹn địa phương, cần **timezone IANA và quy tắc DST** nếu applicable.

Ví dụ nghiệp vụ:

~~~text
canonical instant: 2026-12-18T02:00:00Z
timezone: Asia/Ho_Chi_Minh
local wall time: 2026-12-18 09:00 (+07:00)
UI language: en-GB
display format locale: vi-VN
~~~

Số liệu và ngày ở đây là minh họa. Khi đổi UI language, instant không thay. Khi thay timezone hiển thị, wall time có thể thay **nhưng cùng một instant**.

### 10.6. Android java.time và formatters

~~~kotlin
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
import java.util.Locale

fun formatInspectionTime(epochSeconds: Long, localeTag: String): String {
    val locale = Locale.forLanguageTag(localeTag)
    val businessZone = ZoneId.of("Asia/Ho_Chi_Minh")
    return DateTimeFormatter.ofLocalizedDateTime(FormatStyle.MEDIUM)
        .withLocale(locale)
        .withZone(businessZone)
        .format(Instant.ofEpochSecond(epochSeconds))
}
~~~

Đây là ví dụ cho môi trường Java time API có sẵn; Android minSdk/desugaring cần được kiểm theo project. Không dùng `Locale` để xác thực timezone hoặc region của user. Lưu `Instant` và zone business riêng khi business cần local time.

### 10.7. iOS Foundation DateFormatter

~~~swift
import Foundation

func formatInspectionDate(
    instant: Date,
    localeIdentifier: String,
    businessTimeZone: TimeZone
) -> String {
    let formatter = DateFormatter()
    formatter.locale = Locale(identifier: localeIdentifier)
    formatter.timeZone = businessTimeZone
    formatter.dateStyle = .medium
    formatter.timeStyle = .short
    return formatter.string(from: instant)
}
~~~

Nếu team cần Gregorian business date hay một lịch khác, chọn `Calendar` rõ theo product policy; các locale không cùng lịch mặc định. Đừng giả tất cả ngày trong định dạng quốc tế dùng cùng Gregorian khi code dựa `Calendar.current`.

### 10.8. Units và quy tắc đo

Đo khoảng cách, nhiệt độ, dung lượng có API `Measurement/MeasurementFormatter` (Foundation) hoặc các formatter/locale-unit APIs thích hợp trên JVM/ICU. Chọn units theo business và user preference:

- Lưu giá trị canonical, ví dụ **mét**.
- Hiển thị `1.2 km`, `0.75 mi` nếu policy cho phép và dữ liệu conversion chính xác.
- Không tự biến đổi kiểu số tùy title ngôn ngữ.
- Giữ precision/tolerances khi save/roundtrip.
- Screen reader phải đọc đơn vị hiểu được.

Một kỹ thuật viên đổi từ tiếng Việt sang tiếng Anh không được vô ý thay 5 mét thành 5 feet trong record.

## 11. Text expansion, line breaking, RTL và hỗn hợp hai chiều

### 11.1. Bản dịch có thể dài hơn đáng kể

Một nút tiếng Anh `"Save"` ngắn nhưng bản dịch vùng khác có thể dài hơn nhiều. Quy tắc:

- Không đặt width chỉ theo text tiếng Anh.
- Hỗ trợ dynamic wrapping, minimum touch targets và scroll khi cần.
- Kiểm fontScale lớn, Dynamic Type, landscape, split-screen, tablet.
- Không tự cắt lời cảnh báo mất dữ liệu bằng `maxLines=1`.
- Hạn chế viết tắt không có bản dịch/a11y label.

**Pseudolocalization** cố ý kéo dài text để bắt layout assumptions trước khi có bản dịch thật.

### 11.2. RTL không chỉ là đảo căn lề

Tiếng Ả Rập (và các RTL languages) ảnh hưởng:

- Leading/trailing alignment và reading order.
- Navigation back arrow, progress direction khi UX phù hợp.
- Gesture/navigational placement.
- Start/end paddings khác left/right cố định.
- Icon có hướng nên mirror hoặc không tùy ngữ nghĩa.
- Text trong ảnh, chart và map labels.
- Bidi mixing giữa Arabic text và ASCII codes/URLs.

Không tự mirror logo, ảnh hiện trường, mã QR/barcode, số biên bản hoặc các biểu tượng có quy tắc hướng cố định. Test với người đọc thực và accessibility focus order.

### 11.3. Bidirectional isolation của IDs

Ví dụ:

~~~text
Arabic sentence + INS-LOC-260 + punctuation + 7 pending photos
~~~

Nếu render inline mà không có direction-aware spans/isolation, dấu gạch ngang, số hoặc ngoặc có thể xuất hiện sai thứ tự. Dùng **BidiFormatter/Unicode isolates** hoặc API text direction phù hợp với Android/iOS khi chèn LTR code vào RTL sentence. Không tự chèn các ký tự bidi điều khiển ẩn vào backend text tùy tiện vì có security/audit risks; library/tooling phải được kiểm.

### 11.4. Android layoutDirection và resource

Để hỗ trợ RTL trên Android:

- Dùng layout `start/end` thay `left/right` khi mang nghĩa tương đối hướng đọc.
- Kiểm support RTL ở manifest/platform config theo yêu cầu app.
- Dùng `TextDirectionHeuristics`, `BidiFormatter`, Compose `LocalLayoutDirection` khi cần.
- Không giả mọi Compose component tự mirror business-specific icon.
- Test `ar-EG`, `ar-XB` và strings thực trên device.

### 11.5. SwiftUI/UIKit alignment và accessibility

SwiftUI `leading/trailing` thường thích ứng layout direction, nhưng custom drawing, Charts, NSAttributedString/UIKit embeddings có thể cần xử lý riêng. Với UIKit, ưu tiên leading/trailing anchors và semanticContentAttribute đúng ngữ cảnh. Đừng đảo logic thời gian hoặc thứ tự business steps chỉ vì RTL; kiểm trải nghiệm thực.

### 11.6. Text mixed script không được dùng làm key

Record code `INS-LOC-260` có thể được render theo LTR trong Arabic UI; domain storage vẫn giữ bytes gốc và backend verify ID chính xác. Không normalize tên biên bản/user input theo quy tắc Latin lowercasing rồi dùng làm object key hoặc authorization; i18n UI không được thay đổi business identifiers.

### 11.7. Font fallback và shaping

Cần kiểm chữ Việt có dấu kết hợp, Arabic shaping/diacritics, Chinese glyph variants và fallback fonts trên thiết bị thật. Font tùy biến chỉ hỗ trợ Latin có thể khiến Arabic/Chinese hiển thị ô vuông hoặc giãn dòng. Không dùng một số ảnh screenshot đẹp làm bằng chứng đã hỗ trợ mọi Unicode.

### 11.8. Keyboard, input và focus order

Input keyboards có thể dùng nhiều ngôn ngữ khác UI language. Email/record IDs có input rules riêng, còn tên người/địa chỉ phải chấp nhận Unicode hợp lệ. Keyboard suggestion, decimal separators, caret/focus trong RTL/mixed strings cần QA. **Đừng cấm Unicode** vì form được thiết kế với regex ASCII; không thay authentication rule chỉ để hỗ trợ i18n mà không đánh giá security.

## 12. Accessibility đa ngôn ngữ và nội dung mang ý nghĩa hành động

### 12.1. Accessibility labels không phải phần trang trí

Một giao diện `pt-PT` có các nút đã dịch nhưng TalkBack/VoiceOver vẫn đọc tiếng Anh sẽ gây khó hiểu. Cần localize:

- Accessible label/action/hint/value.
- Form validation error, character count, plural readout.
- Notification title/body khi nguồn là app.
- Content description của icon không có text.
- Hướng dẫn thao tác camera/ảnh/voice.
- Cảnh báo confirm delete, sync pending và tài liệu consent.

Không dùng resource key `button_ok` chung cho mọi icon action nếu screen reader cần phân biệt `Save draft` với `Discard unsynced draft`.

### 12.2. Đọc số, ngày và đơn vị

Text hiển thị `"1,2 km"` có thể được screen reader đọc khác theo locale và accessibility language. Cần kiểm:

- Ngày/giờ theo locale có thể đọc đúng tháng/năm.
- Currency, phần trăm, số thập phân và đơn vị.
- Mã biên bản Latin LTR giữa Arabic text.
- Các plural combinations (0,1,2,11).
- Error messages được announce sau validation.

Một text rút gọn như `"7 imgs"` có thể không phù hợp accessible label; dùng câu đầy đủ có ý nghĩa.

### 12.3. Android TalkBack semantics

Compose/Views có `contentDescription`, `stateDescription` hoặc semantics APIs phù hợp; các string phải lấy từ resources. Đừng hardcode mô tả TalkBack khác UI locale. Test traversal order khi RTL và khi text dài ở fontScale; tránh phần tử bị focus ẩn bởi overlay.

### 12.4. iOS VoiceOver và localization

SwiftUI `.accessibilityLabel`, `.accessibilityHint`, `.accessibilityValue`, UIKit `accessibilityLabel` cần dùng resource/localized text hoặc property được cấu hình phù hợp. Không giả setting `.environment(\.locale, ...)` tự đổi mọi speech language khi embedded UIKit giữ string cũ; test VoiceOver thật theo ngôn ngữ được chọn.

### 12.5. Không dịch ID hay mã máy thành lời khuyên gây hiểu nhầm

Nếu màn hiển thị lỗi `HTTP 503`, accessible help có thể giải thích “Máy chủ tạm thời không sẵn sàng, thử lại”, nhưng không thay mã kỹ thuật bằng câu được dùng để parse. UI và analytics nên dùng **error code ổn định**, còn message có thể localized.

### 12.6. Pseudolocalization không thay native review

Pseudo text expansion/RTL bắt layout bugs, nhưng không đánh giá thuật ngữ địa phương, sắc thái pháp lý, cách đọc TTS, ngữ pháp Arabic hoặc khác biệt giữa pt-BR/pt-PT. Phải có **linguistic QA**, screenshot review và sample device sessions theo locale quan trọng.

### 12.7. Privacy/language preference là personal context

Ngôn ngữ chọn có thể phản ánh sở thích cá nhân. Nếu gửi language tag tới server để render notification, có mục đích rõ, tối thiểu hóa, retention và quyền đổi/xóa theo policy. **Không tự suy** ethnicity, citizenship, tôn giáo hoặc vị trí từ `ar-EG`/`zh-Hant-TW` để quyết định nội dung/authorization.

### 12.8. Offline a11y và lỗi mạng

Khi offline không tải được remote translations, các accessibility labels cho nút **Lưu**, **Thử lại**, **Hủy**, **Giữ ảnh gốc** vẫn phải có bản đóng gói/đã cache an toàn. Không trả empty string cho critical button chỉ vì CMS unavailable; có thể cần block feature nếu thiếu thông tin bắt buộc theo region.

## 13. Workflow dịch, review, glossary và quản lý thay đổi

### 13.1. Từ yêu cầu sản phẩm đến bản phát hành

Một pipeline translation đáng tin:

1. Product/UX viết **source copy** và định nghĩa mục đích.
2. Mobile team tạo **stable key + placeholder schema + screenshots**.
3. TMS hoặc repository đưa key vào danh sách cần dịch theo locale.
4. Translator biên dịch theo language/script/region và glossary.
5. Reviewer ngôn ngữ kiểm câu, văn phong, thuật ngữ và ngữ cảnh.
6. Owner kỹ thuật kiểm placeholders, escaping, resource syntax.
7. Owner pháp lý/privacy/data kiểm critical copy khi cần.
8. CI xuất catalog Android/iOS/backend, báo missing/outdated.
9. QA kiểm pseudo + device + a11y + locale switch + offline flows.
10. Release manager kiểm version, status, source approval và publish.

**Không** đồng nhất “đã dịch” với “đã được duyệt”: text machine-translated có thể làm nhanh bản nháp nhưng không thay linguistic/legal review cho thông điệp quan trọng.

### 13.2. Translation state machine

~~~mermaid
flowchart LR
  S["Source approved"] --> E["Extracted"]
  E --> D["Translated draft"]
  D --> LR["Linguistic review"]
  LR --> CR["Context / legal / product review"]
  CR --> A["Approved"]
  A --> X["Export and package"]
  X --> QA["Device QA + release gate"]
  QA --> P["Published"]
  S --> CH["Source copy changed"]
  P --> CH
  CH --> D
~~~

Khi source text/placeholder/criticality thay đổi, bản dịch cũ có thể cần chuyển sang `stale_review_required`. Đừng giữ trạng thái approved vô hạn trong khi câu tiếng Anh nguồn đã được sửa thành ý nghĩa khác.

### 13.3. Glossary và style guide

Mỗi target locale nên có glossary gồm:

- Thuật ngữ không dịch: product name, code, API label.
- Thuật ngữ cần bản địa hóa: "draft", "pending upload", "sync confirmed".
- Văn phong chính thức/thân mật, xưng hô, dấu câu.
- Quy tắc số, đơn vị, danh xưng và đại từ (theo policy).
- Cấm những từ dễ hiểu sai trong privacy/payment/destructive actions.
- Ví dụ màn hình và độ rộng/khả năng xuống dòng.
- Người chịu trách nhiệm phê duyệt biến thể `pt-BR` khác `pt-PT`.

Ví dụ không dịch "Pending" thành "Đã hoàn tất" trong trường hợp `PENDING_UPLOAD`; người dùng có thể xóa ảnh gốc vì hiểu nhầm đã sync.

### 13.4. Screenshots và vị trí string

Một key `inspection.save_draft_action` không đủ nếu translator không biết nút nằm gần “Discard”. Cung cấp screenshot có dummy data, hành vi khi nhấn nút, kích thước context, UX flow và accessibility labels liên quan. **Không** chụp ảnh hiện trường hay email khách thật đưa lên TMS bên thứ ba; sử dụng fixture synthetic và phân quyền truy cập.

### 13.5. Ownership giữa Product, Engineering, Legal

| Công việc | Responsible | Required reviewer |
| --- | --- | --- |
| Tên key/semantics | Mobile & Product | i18n owner |
| Bản dịch thường | Translator | Locale reviewer |
| Copy quyền OS | Mobile/Privacy | Security/UX |
| Cảnh báo mất offline data | Data/mobile | Safety/Product |
| Subscription/purchase text | Product/Commerce | Legal/local policy |
| Metadata store | Marketing | App release owner |
| Dynamic banners | Backend/content owner | Locale reviewer |
| Glossary thay đổi | Localization lead | Domain owner |

Không cho một thay đổi nhỏ trong TMS **tự động phát hành cảnh báo critical** lên production nếu chưa qua review và QA trên đúng môi trường.

### 13.6. Release freeze và thay đổi sau freeze

Ghi:

~~~text
source_key_revision
approved_locale_translation_revision
Android/iOS exported asset hash
mobile build number and signing reference
backend_catalog_version and ETag
QA screenshots and a11y test evidence
release gate approval
~~~

Nếu source copy đổi sau QA, cần đánh giá localization delta: có thể ảnh hưởng plural placeholders, line breaking, iOS permissions, backend contract hoặc thông điệp đã được dịch trước đó. Không coi một file đã "merge" là approved cho build khác.

### 13.7. Shared key không đồng nghĩa một binary resource

Android và iOS có thể dùng cùng **business message ID**, nhưng resource syntax khác. Đừng sync file Android XML trực tiếp vào Xcode String Catalog bằng copy-paste chưa test. Xuất từ registry/TMS sang định dạng có validation cho từng nền tảng. Nếu một platform không hỗ trợ variation tương đương, cần điều chỉnh thiết kế để **giữ cùng ý nghĩa**, không chỉ cùng key name.

### 13.8. Translation debt có lịch sửa rõ

Noncritical fallback được policy chấp nhận có thể bị kéo dài qua nhiều release. Hãy tạo ticket **key/locale/severity/owner/review deadline**, theo dõi số màn hỗn hợp ngôn ngữ và tỉ lệ stale. Không dùng “98% translated” làm lý do bỏ qua 2% có thể nằm ở màn người dùng dùng nhiều nhất hoặc vùng pháp lý.

## 14. Quản lý biến thể ở TMS và các nguồn dynamic copy

### 14.1. Những chiều nội dung nên tách riêng

Một câu hiển thị có thể phụ thuộc:

~~~text
message_key
locale_tag              # en-GB, pt-PT, zh-Hant-TW
audience_variant        # default, expert, beginner
product_tier            # free, paid (only with verified entitlement)
experiment_variant      # A/B assignment from trusted service
catalog_version
~~~

Không nhồi tất cả vào locale `en-GB-paid-experimentB`. Quy tắc hiển thị/entitlement phải do domain/backend policy quyết định, còn locale chọn bản dịch thích hợp **sau khi** có quyền xem nội dung.

### 14.2. Dùng stable semantic IDs cho variant

~~~yaml
message_key: "inspection.sync_help"
locale: "pt-PT"
audience_variant: "beginner"
catalog_version: "server-copy-23"
status: "approved"
content: "..."
fallback_policy: "noncritical_reviewed_only"
~~~

`audience_variant` và `catalog_version` là business/content dimensions, không phải BCP 47 subtags. Nếu segment được gán qua user data, tránh lộ sensitive traits hoặc chia nội dung trái policy.

### 14.3. Backend gửi key hay đã localized text?

Hai chiến lược:

**A. Backend gửi code/params, client localize**:

~~~json
{
  "error_code": "UPLOAD_RETRYABLE",
  "message_key": "sync.retry_message",
  "params": { "retryAfterSeconds": 30 }
}
~~~

Ưu điểm: client có resource offline, ngôn ngữ nhất quán với app; hạn chế: app cũ không biết keys/params mới nếu backend không có compatibility.

**B. Backend gửi bản đã localize**:

~~~json
{
  "message_key": "sync.retry_message",
  "resolved_locale": "pt-PT",
  "catalog_version": "server-copy-23",
  "text": "Tente novamente mais tarde.",
  "expires_at_utc": "2026-12-30T00:00:00Z"
}
~~~

Ưu điểm: đổi text sau phát hành không cần binary mới. Hạn chế: network/offline/caching/privacy/version và rủi ro xen lẫn UI locale; cần API authz và fallback plan. Đây là chuỗi minh họa, phải được review native.

### 14.4. HTTP Accept-Language chỉ là preference

Backend có thể dùng header `Accept-Language` hoặc trường `requested_ui_locale` có xác thực/chuẩn hóa để chọn nội dung. Ví dụ:

~~~text
Accept-Language: pt-PT, pt;q=0.9, en;q=0.5
~~~

Parser cần giới hạn chiều dài/giá trị, tôn trọng thứ tự/q khi được sử dụng và map vào **supported locales**. Không xem header là bằng chứng user ở Portugal, không dùng nó để quyết định quyền/giá/thuế. Response nên ghi `Content-Language` khi áp dụng và **resolved locale** cho caching/audit, không gây trộn giữa các tenant.

### 14.5. CDN cache phải phân biệt key

Nếu dùng CDN cho dynamic copy:

~~~text
cache key (illustrative):
  content_catalog_id
  catalog_version
  resolved_locale
  audience_variant (when authorized/public)
  app_compatibility_version
~~~

Không cache nội dung có quyền riêng theo locale chung nếu response chứa tenant-specific data. Tôn trọng HTTP cache headers, token/auth boundaries, ETag và invalidation. Một URL chung `/copy/messages.json` không tự cho CDN biết client ở locale nào; nếu Vary không đúng có thể phát pt-BR text cho pt-PT.

### 14.6. Thiết bị offline và catalog version

Khi không có mạng:

- Static UI strings trong binary luôn có thể được resolve.
- Dynamic copy cache theo locale/version nếu được phép.
- Nếu bản cache hết hạn, dùng **approved packaged fallback** cho noncritical, hoặc chặn hành động cần critical copy theo policy.
- Không xóa pending business data chỉ vì download translation thất bại.
- Khi reconnect, fetch revision có integrity check, không overwrite nội dung đã được user viết.
- Giữ bản nguồn/target tương thích cho app version cũ nếu backend contract yêu cầu.

### 14.7. Content safety và remote translation injection

Một message do CMS quản có thể chứa HTML, Markdown, links hoặc placeholders. Cần:

- Render escaping/sanitization và allowlisted markup.
- Không tải/kích hoạt executable code thông qua bản dịch.
- Không dùng bản dịch làm SQL query/authorization predicate.
- Không cho translator tự thay trusted host/URL login/payment.
- Kiểm link đích bằng allowlist/security review cho nội dung nhạy cảm.
- Giữ source attribution/copy revision để điều tra.

Một bản dịch “đẹp” nhưng trỏ người dùng sang trang nhận mật khẩu giả là **security failure**.

### 14.8. User-generated content không phải resource để localize

Biên bản, ảnh, tên người, tên công trình là **dữ liệu do user tạo**. Không tự dịch và ghi đè bản gốc theo locale app. Nếu có feature machine translation được user cho phép, lưu **translated view** riêng có nguồn/model/provenance, confidence và quyền phù hợp; luôn giữ original, đặc biệt khi dữ liệu được dùng làm chứng cứ.

## 15. Kiểm tra tự động coverage, placeholder và tính nhất quán

### 15.1. CI phải kiểm cả asset lẫn ý nghĩa cấu trúc

Checklist CI cho mỗi pull request có bản dịch:

1. Diff new/removed/renamed keys ở source registry.
2. Parse Android XML/Xcode catalogs/server bundles bằng toolchain.
3. So keys bắt buộc cho từng locale mục tiêu.
4. So **placeholder names/types/count/order/escapes**.
5. Phát hiện stale source revisions.
6. Kiểm required plurals/variants theo CLDR và target locale.
7. Kiểm bản dịch rỗng/nguồn vô nghĩa và key collisions.
8. Kiểm formatting/render QA trong pseudo và device smoke.
9. Kiểm critical legal/privacy/data warnings **100% approved**.
10. Chỉ publish catalog khi content/engineering reviewers đồng ý.

CI không thể kiểm sắc thái câu có đúng native idiom bằng regex; automation và native review bổ sung nhau.

### 15.2. Khái niệm “coverage” cần định nghĩa chính xác

Với một set `K` gồm 180 keys và set `L` gồm 8 locales, expected cells là:

\[
|K\times L|=180\times8=1440.
\]

Coverage thô giả định 8 cells missing:

\[
\mathrm{Coverage}=\frac{1440-8}{1440}\times100\%
=\frac{1432}{1440}\times100\%
\approx99.44\%.
\]

Trong 180 keys có 24 critical:

\[
\mathrm{CriticalExpected}=24\times8=192,\qquad
\mathrm{CriticalApproved} =191,\qquad
\mathrm{CriticalCoverage}=\frac{191}{192}\times100\%\approx99.48\%.
\]

Mặc dù số **99,48%** nhìn gần 100%, gate là **192/192 critical approved**, nên **FAIL/NO GO**. 7 missing còn lại đều noncritical theo fixture, nhưng vẫn phải theo dõi chủ sở hữu/kế hoạch sửa.

### 15.3. Đừng làm đẹp coverage bằng inherited fallback

Nếu một key pt-PT tự rơi về en-US và UI vẫn có text, đó là **runtime fallback presence**, không phải translation approval. Báo ba cột:

| Chỉ số | Ý nghĩa |
| --- | --- |
| `approved_coverage` | Đủ bản dịch đã duyệt |
| `fallback_renderable_coverage` | Có chuỗi để hiển thị, không nhất thiết đã duyệt |
| `critical_approved_coverage` | Cảnh báo/quyền/legal bắt buộc đã duyệt |

Không chọn KPI thứ hai thay KPI thứ ba khi xét release.

### 15.4. Kiểm placeholder map

Một kiểm tra CI đơn giản cần khái niệm:

~~~text
source: "Synced {recordCode} at {syncTime}"
expected parameter names = [recordCode, syncTime]
target pt-PT: "Sincronizado {recordCode} às {syncTime}"
target valid: same parameter names/types

invalid target: "Sincronizado {recordId}"
reason: recordId not declared; syncTime missing
~~~

Chỉ regex placeholders đơn giản là chưa đủ cho ICU nested patterns hoặc Xcode variations; phải parse bằng parser **đúng định dạng resource**, không dùng một regex để khẳng định hỗ trợ mọi thông điệp.

### 15.5. Sample manifest tĩnh để đối soát

~~~yaml
catalog_id: "fieldatlas-mobile-ui"
catalog_version: "2.6.0"
source_locale: "en-US"
supported_locales:
  - vi-VN
  - en-US
  - en-GB
  - pt-BR
  - pt-PT
  - zh-Hans-CN
  - zh-Hant-TW
  - ar-EG
key_count: 180
critical_key_count: 24
requires_approval:
  - all_critical_locales
generated_targets:
  - android_resources
  - ios_string_catalog
governance: "example; not a real build manifest"
~~~

CI so với **source key registry được duyệt**, không chỉ grep một folder để xem đủ 180 keys; thậm chí hai key có tên giống nhưng mang nghĩa khác cũng là lỗi semantic cần review.

### 15.6. Lint kỹ thuật không thay linguistic QA

Lint bắt empty string, missing key, placeholder type, XML parse và resource collision; nó **không thể** chắc chắn biết:

- "Guardar" đã đúng context `pt-PT` cho hành động nào.
- Thông báo pt-BR có phù hợp chính sách ở Portugal không.
- Câu Arabic có sai chia giống/ngữ pháp hay không.
- “Ảnh đã gửi” có trái thực tế outbox `PENDING` không.

Vì vậy **linguistic screenshot review + domain owner test** là gate riêng, nhất là copy data-safety.

### 15.7. CI phải kiểm output của đúng SDK target

Android build với resource qualifiers/AGP có thể báo XML merge/format errors, iOS String Catalogs có thể đổi output theo Xcode version. Tạo test trên **release-like configuration**, không chỉ chạy static lint trên một export JSON của TMS. Với iOS permission descriptions, kiểm **actual archived app bundle** vì nhầm localizations có thể lộ câu sai khi OS hiển thị system prompt.

### 15.8. Quản thay đổi resource keys để không phá analytics/tests

Một UI test nên chọn accessibility/test identifiers ổn định **khác translated visible label**; nếu test chỉ tìm `"Save draft"`, qua pt-PT sẽ fail dù chức năng đúng. Khi xóa/rename key, cập nhật:

- Android `R.string` references.
- iOS catalog entries và SwiftUI/Foundation references.
- Screenshots/a11y labels.
- Backend `message_key` contracts.
- Translation memory/context/TMS approvals.
- QA matrix và release checklist.

Không dùng message ID làm user-visible string khi localization thiếu; đó là dấu hiệu lỗi fallback.

## 16. Kiểm thử ngôn ngữ ở nhiều môi trường và dữ liệu offline

### 16.1. Trục ma trận thực sự cần

Các chiều:

- Locale: vi-VN, en-US, en-GB, pt-BR, pt-PT, zh-Hans-CN, zh-Hant-TW, ar-EG.
- Nền tảng/build: Android `2.6.0 (260000)`, iOS `2.6.0 (160)`.
- Thiết bị: phone/tablet, màn nhỏ/lớn, Android/iOS versions target.
- State: first launch, authenticated, offline draft, pending upload, error, success.
- Font/accessibility: default, large, screen reader, RTL.
- Nguồn copy: static, remote, notification, permission, legal/store listing.
- Chuyển ngôn ngữ: foreground, background, offline, lúc đang nhập form.

Không cần thực hiện Cartesian 8×mọi device×mọi flow nếu chi phí quá lớn, nhưng critical/RTL/locale-switch/data safety phải có **coverage có lý do**.

### 16.2. Cặp test nhanh cho copy variant

| Input | Expected |
| --- | --- |
| UI `pt-BR` | Save draft = "Salvar rascunho" trong fixture |
| UI `pt-PT` | Save draft = "Guardar rascunho" |
| UI `zh-Hans-CN` | Copy giản thể cho key tương ứng |
| UI `zh-Hant-TW` | Copy phồn thể đúng, không bị thay Hans lén |
| UI `en-GB` | Copy Anh Anh + format theo policy |
| UI `ar-EG` | Native Arabic content + RTL/bidi focus order |
| UI `unsupported` | Fallback noncritical có kiểm; critical theo policy |

Sự khác biệt tiếng Anh "color/colour" chỉ là ví dụ; cả hai biến thể có thể cùng nhiều strings, không bắt buộc mỗi key khác nhau.

### 16.3. Chuyển locale khi ảnh đang pending

Fixture:

~~~text
record: INS-LOC-260 rev4
owner: USER-A / TENANT-EAST
operation: OP-LOC-260-1
upload_state: PENDING
original_photos: 7
server_ACK: NONE
app_UI_locale: vi-VN
switch_to: ar-EG
~~~

Sau đổi:

- Chỉ labels/copy/layout hợp lệ thay.
- 7/7 original photos còn trên disk.
- Operation ID/state vẫn nguyên.
- Record owner giữ nguyên, B không xem được A data.
- Không gửi upload trùng hoặc xóa file.
- Cảnh báo pending được dịch/approved đúng ar-EG.
- Tập ảnh/record được mở lại sau process death.

Thành công về i18n **không đủ** nếu app tái tạo Activity làm mất state/ảnh; đây là quality gate bắt buộc.

### 16.4. Test đổi locale khi không có mạng

- Static strings trong binary hiện ngay theo resource resolver.
- Cached remote catalog theo locale/version được dùng khi còn hiệu lực.
- Nếu chưa cache bản target, noncritical có fallback đã duyệt; critical phải theo safe policy.
- Không ép user online chỉ để xem biên bản đã lưu ngoại tuyến.
- Không xóa pending data/outbox vì fetch translation timeout.
- Khi reconnect, remote catalog được cập nhật theo ETag/revision/locale.

### 16.5. Test user switch và auth

A đăng nhập, tạo biên bản trong `vi-VN`; sau đó đổi `pt-PT` và logout; B đăng nhập ở `ar-EG`. A callback đến muộn không được render nội dung biên bản A ở màn B hoặc upload A operation bằng B token. **Ngôn ngữ chọn không phải namespace bảo mật**.

### 16.6. Test locale metadata lúc app update

Một binary mới có thêm `pt-PT` hoặc `zh-Hant-TW` nhưng thiết bị vẫn lưu lựa chọn cũ. Phải:

- Migrate preference tag nếu nguồn/tên locale thay.
- Fallback nếu locale cũ bị bỏ hỗ trợ, có UX thông báo khi cần.
- Không reset business state/outbox.
- Không trộn app version với catalog version.
- Kiểm cache invalidation cho dynamic strings.

### 16.7. Release smoke cho permission, IAP và notifications

Chạy smoke:

1. iOS Camera/Photos/Location usage descriptions tương ứng configured permissions.
2. Android permission rationale và denied/limited paths.
3. Thông báo push/local đúng language preference policy.
4. Payment/subscription display không suy currency từ locale.
5. Text pháp lý, delete account/data confirmation theo thị trường.
6. Accessibility labels/RTL focus order.
7. Store listing localizations độc lập binary.

Không cần xin permission thật mọi lần mở app chỉ để test translation; dùng test plans/simulator/thiết bị được cấp quyền, không gây phiền toái cho người dùng production.

### 16.8. Tài liệu QA và snapshots

Mỗi test có:

~~~text
test_id, app/build, platform/device/OS
requested_locale, resolved_locale, formatting_locale
catalog_version, message_key, content_variant
screen + accessibility context
expected visible/announced value
actual screenshot/test log (synthetic data)
data integrity before/after, consent/security checks
PASS / FAIL / BLOCKED / NOT_RUN
reviewer, timestamp, evidence
~~~

Screenshot comparison có thể bắt truncation nhưng không chứng minh câu đúng ngữ pháp, pháp lý hoặc an toàn. Với critical copy cần native/domain review.

## 17. Phát hành, version compatibility và đo chất lượng bản dịch

### 17.1. Ba chu kỳ release khác nhau

Một ứng dụng đa ngôn ngữ thường có:

- **Mobile binary cycle:** Android/iOS release, packaged resources/InfoPlist strings, signing, review.
- **Dynamic content cycle:** backend/CMS copy bundle, CDN cache và approval.
- **Store metadata cycle:** Google Play/App Store listing, screenshots, release notes và territory availability.

Không mặc định ba chu kỳ **phát đồng thời**. Nếu banner backend đã đổi ngôn ngữ nhưng iOS binary chưa cập nhật privacy usage description, người dùng vẫn có thể thấy câu cũ trong OS prompt. Nếu listing quảng cáo hỗ trợ locale mà binary chưa có, đó là lỗi release claim.

### 17.2. Version key, version text và app version không trộn

Ví dụ:

~~~text
mobile_release: fieldatlas-2.6.0
Android versionCode: 260000
iOS CFBundleVersion: 160
mobile_resource_catalog_revision: mobile-i18n-47
backend_copy_revision: server-copy-23
translation_key_schema_version: 3
~~~

Các số là ví dụ, không là release thực. Nếu app 2.5.x còn online trong thời gian app 2.6.0 triển khai, backend phải biết **message key/placeholder versions** mà app cũ hiểu. Không đòi mọi thiết bị update ngay và không trả template new-version có named parameter app cũ chưa có.

### 17.3. Expand–observe–contract cho message schema

Khi đổi key `sync.retry_message`:

1. **Expand:** thêm key/version mới, giữ key cũ cho clients trong support window.
2. **Observe:** đo số app versions/catalogn revisions còn dùng, tách telemetry hợp lệ theo privacy.
3. **Contract:** loại key cũ khi policy/support evidence đủ và không làm hỏng offline users.

Phased App Store/Google Play rollout không đảm bảo mọi client đã update; có người offline nhiều ngày, nên dynamic copy phải backward-compatible.

### 17.4. Translation rollout không phải feature entitlement rollout

Một remote catalog được phát cho locale `pt-PT` không đồng nghĩa mọi user ở Portugal được quyền dùng feature. Backend authorization kiểm tenant/plan/resource và policy độc lập. Nếu copy dành cho paid feature chỉ nên đi kèm response được phân quyền, CDN không được cache lộ nội dung theo key ngôn ngữ chung.

### 17.5. Rollback bản dịch cần tương thích

Nếu `server-copy-23` có câu sai, đội có thể thay bằng **approved previous copy revision** hoặc publish `server-copy-24` sửa lỗi theo workflow. Nhưng:

- Content version phải phù hợp message schema của apps đang chạy.
- Cache invalidation/ETag phải được test.
- Dữ liệu đã hiển thị/được gửi cho user không tự biến mất.
- Nếu chứa thông tin pháp lý sai, cần legal/compliance incident response.
- Không giả UI cached offline sẽ được sửa ngay.

Một server-side correction **không sửa được permission text đóng trong IPA đã phân phối**; trường hợp đó có thể cần binary update/review.

### 17.6. Translation readiness dashboard

Một bảng dashboard nên có:

| Chỉ số | Đơn vị đúng | Công dụng |
| --- | --- | --- |
| Approved coverage | Approved locale-key pairs / required pairs | Kiểm thiếu |
| Critical approved coverage | Approved critical pairs / required critical pairs | Release gate |
| Stale translation count | Key-locale pairs source changed | Review |
| Placeholder mismatch count | Invalid compiled/extracted messages | Chặn CI |
| Visual overflow count | Screens/views tested | Layout bugs |
| Bidi/a11y failures | Test cases trên RTL/VoiceOver/TalkBack | Safety/access |
| Remote catalog mismatch | Key/version incompatibility rate | Backend compat |
| Requested→resolved fallbacks | Aggregate by locale/key when allowed | Localization debt |
| Support tickets by locale | Aggregate, đủ mẫu | UX issues |

Không đo từng user locale để suy nationality/ethnicity và không log nội dung biên bản vào localization telemetry. Một fallback metric thấp có thể do thiếu sample ở locale hiếm, không chứng minh full coverage.

### 17.7. A/B copy variants cần kiểm ngữ nghĩa metric

Nếu test hai câu onboarding khác nhau, giữ `locale + experiment_id/variant` và cùng **business activation predicate** cho metric. Đừng đổi definition của “kích hoạt” trong phiên bản B chỉ để số đẹp hơn. Với biến thể sản phẩm, ngôn ngữ A/B phải được review, bảo vệ user privacy và tránh double exposure do chuyển locale.

### 17.8. Khi nào nên dừng rollout?

Ví dụ gate:

- Translation critical còn missing/unapproved → **NO GO** cho locale thị trường đó.
- Câu cảnh báo mất dữ liệu bị sai → **HOLD/INCIDENT** nếu đã public.
- Bản dịch gây crash format/plural trên target locale → **NO GO/hotfix**.
- Layout nút Save bị che/không thể dùng → **NO GO** cho core flow.
- Locale switch làm mất pending original → **P0 data integrity**, chặn rollout.
- Noncritical typo có approved fallback và owner/date sửa → có thể **CONDITIONAL GO** theo policy.

Độ phủ % là công cụ ưu tiên công việc, không là quyền miễn kiểm thử cho critical paths.

## 18. Privacy, pháp lý, metadata và các ranh giới khó kiểm

### 18.1. Ngôn ngữ hiển thị không quyết định luật áp dụng

Nội dung pháp lý có thể phụ thuộc **country of service, legal entity, product tier, consent jurisdiction**, không phải thuần `Locale.current`. Một người ở Việt Nam chọn `en-US` không tự chuyển sang điều khoản Mỹ. Thiết kế key theo `(legal_policy_id, jurisdiction, language, revision)` khi cần và dùng **trusted source** cho jurisdiction.

### 18.2. In-app purchase và pricing

Một app có subscription/purchase:

- Giá/tiền tệ/cycle period được lấy theo transaction/store APIs có thẩm quyền.
- Product title/description cần bản địa hóa theo workflow store.
- Legal/cancellation wording và disclosure có thể cần duyệt vùng.
- Không tự giả app language == Store country hoặc tax residency.
- Không tính tiền từ translated price string.
- Test restore/refund/entitlement với thông báo đúng, không nhầm `PENDING` và `PAID`.

### 18.3. Permission rationale và quyền OS

Camera, Photos, Location, Notifications hoặc Bluetooth có system prompt text/permission status riêng:

- iOS Info.plist usage descriptions phải có bản phù hợp và đóng gói trong binary.
- Android permission rationale trong app phải được dịch; hệ thống OS prompt có ngôn ngữ do OS quyết định.
- Khi user từ chối, app không vòng lặp xin lại chỉ vì đổi locale.
- Không hứa “nhấn Continue cấp mọi quyền” khi OS vẫn cần user action.
- Permission copy phải rõ mục đích và data collection, tránh misleading terms.

### 18.4. Độ chính xác của bản dịch bảo mật

Một button `"Delete account"` phải không bị dịch thành chỉ “Sign out”. Một banner `"Sync queued"` không thể thành “Sync complete”. Với các nguồn server errors:

- Backend trả error code ổn định.
- Client render localized message đúng severity.
- Crash/log sử dụng code, không trộn translated prose làm routing logic.
- Test destructive confirm trong mọi locale đã công bố.

**Sai nghĩa bảo mật và dữ liệu** là lỗi chức năng, không chỉ lỗi câu chữ.

### 18.5. Security của link, domain và nội dung động

Translator không nên có quyền thay domain của login/payment/data deletion links tùy ý. Nếu cần URL theo vùng:

1. Trusted config map jurisdiction/service ↔ approved destination.
2. Cấu trúc link được quản bởi product/security.
3. Dịch **label** riêng, không trao quyền sửa link host cho content.
4. Sanitize/escape rich content.
5. Audit ai thay URL/content và catalog version.

Chỉ thay ngôn ngữ không được chuyển user tới một endpoint auth kém bảo mật.

### 18.6. Xử lý user input xuyên locale

Nội dung user nhập có thể chứa Unicode, emoji, dấu tổ hợp, chữ Ả Rập và ID Latin. Backend phải lưu/validate đúng UTF-8/Unicode và business schema; không áp phép lowercasing theo locale để so mật khẩu, token hoặc khóa bảo mật. Không dùng translated status labels làm giá trị request body.

### 18.7. Privacy khi gửi dữ liệu vào TMS/review

Screenshots/video cần dùng **tài khoản và biên bản synthetic**, không để lộ:

- Tên/email/điện thoại của khách thật.
- Ảnh công trình và GPS.
- Access tokens/OTP/URL signed.
- Nội dung biên bản chưa public.
- App Store/Google Play credentials.

Review copy có thể cần người bên ngoài; áp RBAC/retention/contract phù hợp và dữ liệu tối thiểu. Không gửi raw log chỉ vì translator cần xem câu lỗi.

### 18.8. Store listing và thông tin hiển thị thực tế

Một app có `pt-PT` UI nhưng App Store/Google Play chỉ có listing `pt-BR` có thể tạo kỳ vọng không đúng. Chia checklist:

- **Store metadata:** title/description/screenshots/privacy labels theo nguồn store.
- **Binary UI:** strings/plurals/assets/permission descriptions theo build.
- **Remote content:** backend catalog theo locale/version.
- **Legal/commerce:** jurisdiction và pricing source.

Chỉ đánh “localized market ready” khi các lớp cần thiết tương thích và được QA; không suy từ một bảng TMS 100%.

## 19. Hai mươi bốn phản mẫu khi quản lý ngôn ngữ, vùng và biến thể

### 19.1. Coi mã quốc gia là mã ngôn ngữ

**Sai:** `US` là “tiếng Mỹ”, `BR` là “tiếng Brazil”. **Đúng:** language codes như `en`/`pt` và region tags `en-US`/`pt-BR` có ý nghĩa riêng.

### 19.2. Dùng một bản pt-BR cho pt-PT mà không review

**Sai:** thuật ngữ/legal copy có thể khác. **Đúng:** bản vùng được review hoặc fallback có chính sách; critical text thiếu là blocker.

### 19.3. Bỏ qua script trong tiếng Hoa

**Sai:** `zh-Hans`/`zh-Hant` chỉ là lựa chọn vùng không quan trọng. **Đúng:** kiểm script/glyph/content và fallback cùng script khi đã duyệt.

### 19.4. Gọi tenant A là một locale variant

**Sai:** `en-US-tenantA-beta` không phải cách encode quyền/experiment chuẩn. **Đúng:** tách locale với audience/feature/content variant, authorization server độc lập.

### 19.5. Suy địa chỉ/citizenship từ locale

**Sai:** người dùng chọn tiếng Việt nghĩa là đang ở Việt Nam. **Đúng:** country/jurisdiction/entitlements có trusted source riêng.

### 19.6. Tự viết fallback Android như một luật toàn cầu

**Sai:** giả resolver luôn exact→language→English ở mọi phiên bản/qualifier. **Đúng:** dùng resource resolution của OS, test device và define backend fallback riêng.

### 19.7. Đánh dấu bản dịch kế thừa chưa duyệt là “approved”

**Sai:** missing bị che bởi default text. **Đúng:** giữ `translated_approved/inherited_reviewed/fallback_unreviewed` và release gates.

### 19.8. Dùng 99% coverage để bỏ qua critical warning

**Sai:** 1 câu cảnh báo mất ảnh chưa sync bị thiếu vẫn nguy hiểm. **Đúng:** critical coverage **100%** trước khi phát hành locale đó.

### 19.9. Dịch từng mảnh rồi nối vào một câu

**Sai:** `"You have" + count + "photos"` phá word order/plural. **Đúng:** template trọn câu với typed placeholders.

### 19.10. Chỉ test plural 1 và 2 ở mọi ngôn ngữ

**Sai:** Arabic/Portuguese/other languages có rule khác. **Đúng:** dùng CLDR/runtime và test 0,1,2,3,11,100 khi relevant.

### 19.11. Dịch placeholder hoặc đổi kiểu không cập nhật code

**Sai:** `%1$d` bị thay thành `%1$s` hoặc xóa `{recordCode}`. **Đúng:** schema/CI placeholder validation.

### 19.12. Lưu translated status label làm domain state

**Sai:** DB lưu “Đang chờ” và logic so câu tiếng Anh. **Đúng:** stable enum `PENDING_UPLOAD`, UI localize riêng.

### 19.13. Đổi ngôn ngữ làm reset Form hoặc outbox

**Sai:** Activity recreation/Scene refresh xóa draft/ảnh. **Đúng:** durable domain state và locale-only re-render.

### 19.14. Cache localized text không có locale/version key

**Sai:** user pt-PT thấy chuỗi pt-BR cũ. **Đúng:** cache keyed by resolved locale/catalog version/context, invalidation rõ.

### 19.15. Dùng remote JSON để thay iOS permission usage text

**Sai:** OS prompt lấy từ binary/Info.plist localizations. **Đúng:** package/review trên đúng signed archive.

### 19.16. Cho rằng App Store listing đã dịch là app UI đã dịch

**Sai:** metadata store và bundle resources có vòng phát hành khác. **Đúng:** QA độc lập store listing, binary UI và remote content.

### 19.17. Tự đổi currency khi user đổi ngôn ngữ

**Sai:** chọn en-US không nghĩa thanh toán phải USD. **Đúng:** currency/pricing từ transaction/store source, locale chỉ format theo policy.

### 19.18. Gửi số đã format theo locale vào API

**Sai:** `1.234,56` bị parse sai hoặc là chuỗi không được hiểu thống nhất. **Đúng:** typed decimal/canonical representation.

### 19.19. Mirror mọi icon khi RTL

**Sai:** logo, QR code, photo và một số ký hiệu không nên mirror. **Đúng:** review semantic direction cho từng icon/layout.

### 19.20. Đặt mã biên bản Latin thẳng vào Arabic text

**Sai:** punctuation/order bị đổi, user đọc sai ID. **Đúng:** Bidi isolation/formatter được kiểm.

### 19.21. Chỉ dịch UI text, bỏ accessibility labels

**Sai:** TalkBack/VoiceOver đọc English trong màn Arabic/pt-PT. **Đúng:** localize labels/hints/values và test focus order.

### 19.22. Dùng screenshot khách thật trong TMS

**Sai:** rò ảnh, vị trí, email/credential. **Đúng:** synthetic fixtures, RBAC, data minimization và vendor review.

### 19.23. Cho phép dynamic catalog sửa URLs quyền cao

**Sai:** copy sai có thể đưa user tới endpoint giả. **Đúng:** trusted URL mapping, safe rendering, domain allowlist, review.

### 19.24. Thay source copy nhưng giữ approval stale

**Sai:** source text đổi nghĩa, catalog vẫn approved và CI pass số lượng keys. **Đúng:** source revision invalidates translations cần review, release gate lại.

## 20. Ma trận 64 ca kiểm thử i18n/l10n xuyên Android và iOS

### 20.1. Schema một case để QA có thể chạy

~~~text
case_id:
platform / signed app build / OS:
requested_locale / resolved_locale / formatting_locale:
message_key / catalog_version / criticality:
source of copy: packaged / backend / store / system:
precondition: account, network, business pending state:
action:
expected: visible text, plural, direction, accessibility,
          business/data/privacy outcome:
observed:
status: PASS | FAIL | BLOCKED | NOT_RUN | N/A
owner / evidence screenshot or trace / reviewed_at:
~~~

**Expected** trong các bảng dưới đây là **oracle**, không phải test result đã chạy trên thiết bị. Không tô PASS khi chỉ nhìn danh sách keys mà chưa test resource resolution, format, UI và data preservation thực tế.

### 20.2. Nhóm A — locale parsing, variants và fallback

| ID | Input/Thao tác | Kết quả mong đợi | Phạm vi |
| --- | --- | --- | --- |
| I18N-01 | Parse `vi-VN` | language vi, region VN | BCP 47 |
| I18N-02 | Parse `en-US` vs `en-GB` | Giữ vùng/copy policy riêng | Region |
| I18N-03 | Parse `pt-BR` vs `pt-PT` | Không tự thay hai biến thể | Region |
| I18N-04 | Parse `zh-Hans-CN` | Language/script/region đúng | Script |
| I18N-05 | Parse `zh-Hant-TW` | Không nhận copy Hans | Script |
| I18N-06 | Parse `sr-Latn-RS` | Script Latn không bị mất | BCP 47 |
| I18N-07 | Unsupported `zz-QQ` | Safe noncritical fallback hoặc block critical | Unsupported |
| I18N-08 | User set `pt-PT` khi OS `en-US` | UI locale theo explicit selection | Preference |
| I18N-09 | User chọn follow system | App override được xóa theo API | Preference |
| I18N-10 | `pt-PT` key thiếu nhưng `pt-BR` có | Không auto coi critical pt-BR approved | Fallback |
| I18N-11 | Request `zh-Hant-HK` (chưa có exact) | Reviewed same-script fallback nếu policy | Fallback |
| I18N-12 | Requested/resolved khác nhau | Trace biết lý do/chủ sở hữu, không leak PII | Observability |
| I18N-13 | TMS key có content_variant=expert | Locale và variant tách biệt | Variants |
| I18N-14 | A/B content variant theo tenant | Backend authz không dựa locale | Security |
| I18N-15 | Mixed region OS/app preferences | UI language và formatting locale đúng policy | Preferences |
| I18N-16 | Copy default key missing | CI FAIL hoặc safe fallback theo scope, không raw key | Resource |

### 20.3. Nhóm B — Android/iOS resource, plural và định dạng

| ID | Input/Thao tác | Kết quả mong đợi | Phạm vi |
| --- | --- | --- | --- |
| I18N-17 | Android `values-pt-rBR` | `Salvar rascunho` fixture | Android |
| I18N-18 | Android `values-pt-rPT` | `Guardar rascunho` fixture | Android |
| I18N-19 | Android `values-b+zh+Hant+TW` | Resource phồn thể được chọn | Android |
| I18N-20 | Android app language đổi khi Form mở | UI refresh, draft & 7 originals bền | Lifecycle |
| I18N-21 | Android `plurals`: 0,1,2,11 | Locale categories/format đúng | Plural |
| I18N-22 | Android placeholder positional | Cho phép đổi order, không đổi type/name | Placeholder |
| I18N-23 | Android en-XA/ar-XB pseudo | Text expansion/RTL issues được phát hiện | Pseudolocale |
| I18N-24 | Android screen reader pt-PT | Content descriptions/announcements đúng | Accessibility |
| I18N-25 | iOS `Localizable.xcstrings` | Keys/approved translations được build | iOS |
| I18N-26 | iOS legacy `.strings/.stringsdict` | Resource & plural behavior đúng | iOS |
| I18N-27 | iOS camera permission pt-PT | Description trong signed bundle đúng locale | InfoPlist |
| I18N-28 | iOS SwiftUI `.environment locale` | UI subtree đúng, không giả OS prompt đổi | SwiftUI |
| I18N-29 | iOS 2 scenes cùng app language | Không stale copy, không mất form | Scene |
| I18N-30 | iOS VoiceOver đọc pending photos Arabic | Câu/plural/bidi/focus đúng | Accessibility |
| I18N-31 | Decimal 1234.56 theo pt-PT | Display local; wire/storage typed nguyên giá trị | Formatting |
| I18N-32 | UTC instant với Asia/Ho_Chi_Minh | Cùng instant, đúng local wall time | Date/time |

### 20.4. Nhóm C — critical copy, offline, backend và bảo mật

| ID | Input/Thao tác | Kết quả mong đợi | Phạm vi |
| --- | --- | --- | --- |
| I18N-33 | `photo_pending_warning` thiếu pt-PT | Critical gate FAIL/NO GO | Safety |
| I18N-34 | 24 critical × 8 locales | Cần 192/192 approved | Coverage |
| I18N-35 | 8 missing trên 1.440 cells | Coverage thô 1432/1440≈99,44% | Math |
| I18N-36 | 191/192 critical approved | ≈99,48% nhưng NO GO | Math/Safety |
| I18N-37 | UI “Sync pending” bị dịch thành “Sync done” | QA FAIL vì sai business semantics | Safety |
| I18N-38 | User đổi `vi-VN → ar-EG` với 7 originals pending | 7/7 files còn, op ID giữ nguyên | Offline |
| I18N-39 | Locale switch + process death/relaunch | Business draft/outbox bền | Lifecycle |
| I18N-40 | A logout/B login, A callback đến muộn | B không thấy A data, owner không đổi | Security |
| I18N-41 | Request `Accept-Language=pt-PT` để đọc A data bằng B token | Backend DENY, locale không cấp quyền | Authz |
| I18N-42 | Backend returns error code `UPLOAD_RETRYABLE` | Client localizes, không parse raw localized string | API |
| I18N-43 | Backend catalog offline/cache hit | Chọn đúng locale/version, không xóa business data | Offline |
| I18N-44 | Backend catalog critical missing offline | Safe policy, không present sai/destructive action | Safety |
| I18N-45 | CDN cache pt-BR/pt-PT same URL | Key/Vary đúng, không cross-locale leak | Cache |
| I18N-46 | Dynamic copy chứa untrusted URL/markup | Escape/allowlist/security validation | Injection |
| I18N-47 | App 2.5.x nhận message key mới của 2.6 | Compatibility/fallback, không crash | Backend |
| I18N-48 | Privacy/consent/legal text sai vùng | Block/incident, trusted jurisdiction source | Compliance |

### 20.5. Nhóm D — rollout, a11y, quality và governance

| ID | Input/Thao tác | Kết quả mong đợi | Phạm vi |
| --- | --- | --- | --- |
| I18N-49 | Arabic screen RTL với Latin `INS-LOC-260` | Identifier LTR đúng thứ tự, không mirror mã | Bidi |
| I18N-50 | RTL có directional icon | Chỉ mirror icon thích hợp, QR/image giữ nguyên | Layout |
| I18N-51 | Dynamic Type/fontScale 200% | Không che Save/Discard safety text | UI |
| I18N-52 | Vietnamese combining marks/Chinese glyphs | Font/shaping không thiếu ký tự | Typography |
| I18N-53 | 0,1,2,3,11 pending photos Arabic | Plural + TTS đúng locale | Plural/a11y |
| I18N-54 | Form nhập số địa phương | Locale-aware parsing, wire decimal typed | Input |
| I18N-55 | User chọn English nhưng giao dịch EUR | Currency code/value không tự đổi | Commerce |
| I18N-56 | TMS source copy đổi sau approved | Target state stale/review required | Translation QA |
| I18N-57 | Translator xóa placeholder | CI/schema validation FAIL | CI |
| I18N-58 | Android resource XML invalid | Build/CI FAIL, không ship | CI |
| I18N-59 | iOS String Catalog không nằm target bundle | Archive QA FAIL | CI |
| I18N-60 | Translation screenshot có data khách | Privacy FAIL, dùng synthetic fixture | Privacy |
| I18N-61 | Store listing pt-PT có, app binary pt-PT thiếu | Market readiness FAIL | Store |
| I18N-62 | Notifications sau đổi locale offline | Policy rõ, version/cache eventually sync | Notifications |
| I18N-63 | Noncritical fallback được duyệt, owner/date sửa | Conditional exception nếu policy cho phép | Governance |
| I18N-64 | Release review cuối cho 8 locales | All mandatory evidence & approval PASS | Acceptance |

### 20.6. PASS, FAIL, BLOCKED không được nhập nhằng

| Status | Điều kiện | Được tính approved release gate? |
| --- | --- | --- |
| **PASS** | Kiểm trên đúng build/resource/locale và expected=actual | Có, trong scope test |
| **FAIL** | Bản dịch sai ngữ nghĩa, format, UI hoặc data/security | Không |
| **BLOCKED** | Không có device, bản dịch, reviewer hoặc portal evidence bắt buộc | Không |
| **NOT_RUN** | Chưa chạy | Không |
| **N/A** | Kiến trúc không có bề mặt liên quan, được duyệt lý do | Không quy đổi thành PASS |
| **ACCEPTED_RISK** | Exception noncritical được owner chấp nhận có hạn | Không cho qua P0/critical/legal |

**63/64 PASS nhưng I18N-33 FAIL vẫn NO GO** theo critical-copy policy của case. Một QA checklist không thể dùng trung bình số ca để bù mất dữ liệu/offline hoặc sai cảnh báo xóa.

### 20.7. Test khái niệm parser tag bằng Kotlin

~~~kotlin
import java.util.Locale
import kotlin.test.Test
import kotlin.test.assertEquals

class LocaleTagContractTest {
    @Test
    fun preservesLanguageScriptRegion() {
        val locale = Locale.forLanguageTag("zh-Hant-TW")
        assertEquals("zh", locale.language)
        assertEquals("Hant", locale.script)
        assertEquals("TW", locale.country)
    }

    @Test
    fun distinguishesPortugueseRegions() {
        val brazil = Locale.forLanguageTag("pt-BR")
        val portugal = Locale.forLanguageTag("pt-PT")
        assertEquals("BR", brazil.country)
        assertEquals("PT", portugal.country)
    }
}
~~~

Đây là bài test thuật toán trên API Java/Android, không chứng minh Android resource resolver chọn đúng text trong mọi device. Cần Android instrumentation test `getString()` với qualifiers và locale selection.

### 20.8. Swift locale test và cách phân biệt format vs language

~~~swift
import Foundation
import XCTest

final class LocaleContractTests: XCTestCase {
    func testIndependentLocaleChoices() {
        let uiLanguage = "en-GB"
        let formatLocale = Locale(identifier: "vi_VN")
        XCTAssertEqual(uiLanguage, "en-GB")
        XCTAssertEqual(formatLocale.language.languageCode?.identifier, "vi")
    }
}
~~~

Phần dùng `Locale.Language` API có availability theo Foundation/OS; kiểm project target khi áp dụng. Test chỉ minh họa **hai lựa chọn được lưu riêng**, không chứng minh cả app đã localize đầy đủ.

### 20.9. Kiểm manual khi thay text, không thay logic

Chạy tập test:

~~~text
1. Seed INS-LOC-260 rev4 and seven durable staged photos.
2. Set UI vi-VN; open offline record and pending banner.
3. Switch to pt-PT, then ar-EG, then en-GB.
4. Verify text/resource keys, plural categories and bidi IDs.
5. Recreate Activity/Scene, kill/relaunch process where safe.
6. Verify same record owner, same OP-LOC-260-1, seven originals.
7. Retry upload only through business operation, not locale switching.
8. Check USER-B cannot read USER-A record after account change.
~~~

Không coi `getString()` trả một câu không rỗng là đủ nếu text cảnh báo vẫn nói sai “đã đồng bộ”. Test semantic outcome, không chỉ key coverage.

## 21. Tình huống nghiệm thu FieldAtlas 2.6.0: 8 locale và 1 cảnh báo bắt buộc

### 21.1. Mục tiêu nghiệm thu

FieldAtlas muốn công bố Android 2.6.0 (`versionCode 260000`) và iOS 2.6.0 (`CFBundleVersion 160`) cùng bộ bản dịch đã duyệt. Product yêu cầu 8 locale gồm vi-VN, en-US, en-GB, pt-BR, pt-PT, zh-Hans-CN, zh-Hant-TW, ar-EG. Tất cả screens chính, thông báo đồng bộ, permission rationale và nút lưu biên bản phải có bản dịch đúng; **24 critical keys** được xem là release gate.

**Mọi trạng thái và con số trong phần này là mô phỏng** để kiểm logic ra quyết định; không có app signing, App Store Connect/Google Play Console, thiết bị hoặc bản dịch production được truy vấn.

### 21.2. Release manifest giả

~~~yaml
case_id: "fieldatlas-i18n-2026r1"
product: "FieldAtlas Mobile"
platforms: ["android", "ios"]
android:
  application_id: "com.example.fieldatlas"
  version_name: "2.6.0"
  version_code: 260000
ios:
  bundle_id: "com.example.fieldatlas"
  marketing_version: "2.6.0"
  build_number: "160"
supported_locales:
  - vi-VN
  - en-US
  - en-GB
  - pt-BR
  - pt-PT
  - zh-Hans-CN
  - zh-Hant-TW
  - ar-EG
resource_catalog_version: "mobile-i18n-47"
static_message_keys: 180
critical_message_keys: 24
backend_copy_bundle: "server-copy-23"
source_locale: "en-US"
release_state: "SYNTHETIC_NOT_APPROVED"
~~~

Một release thật cần hashes, signed artifacts, device QA, linguistic approvals, store listing evidence và operator. Không thay các trường chưa đo bằng giá trị tự giả rồi đánh PASS.

### 21.3. Thiếu bản dịch nằm ở đâu?

| Locale | Expected keys | Missing | Present | Critical missing |
| --- | ---: | ---: | ---: | ---: |
| vi-VN | 180 | 0 | 180 | 0 |
| en-US | 180 | 0 | 180 | 0 |
| en-GB | 180 | 0 | 180 | 0 |
| pt-BR | 180 | 0 | 180 | 0 |
| pt-PT | 180 | **5** | 175 | **1** |
| zh-Hans-CN | 180 | 0 | 180 | 0 |
| zh-Hant-TW | 180 | **3** | 177 | 0 |
| ar-EG | 180 | 0 | 180 | 0 |
| **Tổng** | **1.440** | **8** | **1.432** | **1** |

Một missing pt-PT là `photo_pending_warning`: lời nhắc **không xóa ảnh/dữ liệu trước server ACK**. Bốn missing pt-PT còn lại và ba missing zh-Hant-TW đều noncritical trong fixture (nhưng vẫn phải được ticket/được duyệt cách fallback).

### 21.4. Phép tính nhất quán

\[
\mathrm{ApprovedCoverage}=\frac{1432}{1440}\times100\%\approx99.44\%.
\]

\[
\mathrm{CriticalApprovedCoverage}=\frac{191}{192}\times100\%\approx99.48\%.
\]

**Quy tắc release không phải “overall coverage ≥99%”**; nó yêu cầu `critical 192/192`. Trạng thái hiện tại **NO GO**. Sự khác nhau giữa `pt-PT` và `pt-BR` không tự giải quyết bằng cách kế thừa bản Brazil; phải có bản được duyệt/approved fallback policy rõ cho message này, và trong policy case **cần bản pt-PT đã duyệt**.

### 21.5. Rủi ro khi dùng copy vùng khác

Giả sử người dùng chọn `pt-PT` trên một máy ở Portugal, đang offline với 7 ảnh pending. Nếu màn hình lấy bản `pt-BR` cho một cảnh báo nguy hiểm mà chưa review, đội **không biết người dùng có hiểu đúng mức độ nguy cơ**. Nếu fallback en-US được render tự động, UI có thể trộn ngôn ngữ và người dùng không thấy hết cảnh báo. Vì vậy:

- QA đánh missing critical là FAIL.
- TMS tạo bản dịch pt-PT được review bằng screenshot.
- Data owner xác nhận nội dung đúng nghĩa: originals chưa ACK thì không được xóa.
- CI export/validate placeholders, Android/iOS packaging.
- QA thử app offline bằng bản đã fix; chỉ sau đó mới xem xét GO.

### 21.6. Ngôn ngữ app, format locale và vùng phục vụ khác nhau

Ví dụ user A có:

~~~text
display language chosen: en-GB
device formatting preference: vi-VN
business timezone: Asia/Ho_Chi_Minh
country of service: VN (from business config)
currency of a hypothetical bill: VND (from transaction)
record owner: USER-A / TENANT-EAST
~~~

Copy có thể là tiếng Anh Anh nhưng ngày/giờ theo chính sách vùng đã nêu; **không** đổi tax/legal owner hoặc chuyển giao dịch sang GBP chỉ vì language en-GB. Backend tenant authorization độc lập mọi giá trị language/region.

### 21.7. Bài test chuyển language khi còn ảnh gốc chưa sync

Điều kiện:

~~~text
record_id=INS-LOC-260
revision=4
owner=USER-A/TENANT-EAST
operation_id=OP-LOC-260-1
state=PENDING_UPLOAD
photo_originals=7
server_ACK=NONE
initial_UI_locale=vi-VN
~~~

Luồng thử:

1. Mở biên bản trong offline mode.
2. Chọn `pt-PT`, xác nhận Save draft và cảnh báo pending.
3. Chọn `ar-EG`; kiểm RTL, plural và mã `INS-LOC-260` vẫn LTR.
4. Tăng font size/VoiceOver/TalkBack, kiểm nút Xóa/Hủy/Thử lại không mất.
5. Tái tạo Activity/Scene, process kill/relaunch.
6. Kiểm biên bản, operation ID, 7/7 originals, owner.
7. Đổi sang user B và kiểm B không xem A data.
8. Khi online, retry cùng operation ID; chỉ sau server ACK mới cho cleanup.

Đây là **test plan**, không phải bản ghi đã chạy trên thiết bị. Nếu bước 6 thấy 6/7 ảnh thì **NO GO độc lập translation coverage**.

### 21.8. Khi nào lỗi nhẹ có thể được chấp nhận?

Một nút phụ noncritical có bản fallback đã review, không làm sai action, có issue owner/target release, và không gây accessibility failure có thể **CONDITIONAL GO** theo release policy. Nhưng:

- Không cho phép lỗi privacy/legal/payment/data loss.
- Không cho phép format exception/crash trên một locale được công bố.
- Không cho phép mất action Save/Discard vì text clipping.
- Không gọi fallback text là translation complete trong dashboard.

### 21.9. Mười sáu tiêu chí nghiệm thu

| ID | Điều kiện bắt buộc | Evidence/owner |
| --- | --- | --- |
| L10N-01 | Locale allowlist/BCP47 canonicalization và app language policy có tài liệu | Mobile/i18n review |
| L10N-02 | Region/script variants và fallback graph được duyệt | Native locale reviewers |
| L10N-03 | UI language, formatting locale, jurisdiction/entitlement không trộn | Product/backend tests |
| L10N-04 | Android resources/qualifiers/plurals compile đúng release build | Android build/QA |
| L10N-05 | Android per-app language đổi an toàn qua lifecycle | Device tests |
| L10N-06 | iOS String Catalog/legacy resources/InfoPlist localizations đúng archive | Xcode archive/device |
| L10N-07 | iOS per-app settings/SwiftUI/UIKit scenes phản ánh locale hợp lệ | iOS QA |
| L10N-08 | Typed placeholders, CLDR plurals, grammar/context đã review | TMS/CI + native reviewers |
| L10N-09 | Số/ngày/tiền tệ/units format đúng; domain values không đổi | Formatter/regression tests |
| L10N-10 | Arabic RTL, Bidi IDs, fonts, pseudo/expanded strings đạt | Accessibility & UI QA |
| L10N-11 | TalkBack/VoiceOver labels và destructive actions được dịch/đọc đúng | A11y test evidence |
| L10N-12 | **192/192 critical locale-key cells approved** | Translation registry/owner |
| L10N-13 | Backend copy catalogs/version/cache/API old client tương thích | Backend integration |
| L10N-14 | Store metadata, permission/privacy/legal/payment copy đúng nguồn/market | Store/legal/privacy review |
| L10N-15 | Locale switch giữ **7/7 originals**, owner/tenant và operation ID | Offline/security QA |
| L10N-16 | GO/NO GO được ký theo đúng artifact và bản catalog, có runbook | Release owner/audit |

### 21.10. Phân loại quyết định

| Điều kiện thực tế trong case | Decision |
| --- | --- |
| 1432/1440 total, 191/192 critical | **NO GO**, critical key pt-PT missing |
| Translation pt-PT đã approved, 192/192, nhưng 6/7 originals sau locale switch | **NO GO**, P0 data regression |
| 192/192 critical approved, business/security/tests PASS, noncritical fallback reviewed | **Có thể CONDITIONAL GO** theo policy |
| Không có iOS archive/Android signed build evidence | **BLOCKED**, không tuyên bố đã shipped |
| Đã public nhưng phát hiện cảnh báo sai làm xóa ảnh | **HOLD/INCIDENT**, mitigation/hotfix phù hợp |

### 21.11. Tài liệu nghiệm thu phải gắn đúng version

~~~yaml
case_id: "fieldatlas-i18n-2026r1"
app_version: "2.6.0"
android_build: 260000
ios_build: "160"
mobile_catalog_version: "mobile-i18n-47"
backend_catalog_version: "server-copy-23"
expected_locale_key_cells: 1440
approved_or_present_cells_fixture: 1432
critical_expected: 192
critical_approved_fixture: 191
blocking_locale: "pt-PT"
blocking_key: "photo_pending_warning"
business_qa_expected_originals_before_ack: 7
source_artifact_hash: "NOT_MEASURED"
device_test_evidence: "NOT_RUN"
store_state: "NOT_QUERIED"
decision: "SIMULATED_NO_GO"
~~~

Các trạng thái trên mô tả **bài toán giả lập**, không đại diện build đã bị Apple/Google từ chối. Một tệp YAML thể hiện 99,44% coverage không thể thay screenshot/native review cho key critical.

### 21.12. Kết luận case FieldAtlas

Lựa chọn một ngôn ngữ đúng nghĩa là **chọn copy, grammar và format có kiểm soát**, còn bản dịch dynamic/permission/Store phải theo nguồn riêng. Trong case, một key cảnh báo missing ở `pt-PT` làm hỏng release gate dù 1.432/1.440 cells có mặt. Sau khi sửa bản dịch, vẫn phải chứng minh **đổi locale không mất 7 ảnh pending** và tenant permissions không đổi.

## 22. Bài tập độc lập: DepotScan Mobile quản biến thể tiếng Tây Ban Nha

### 22.1. Mục tiêu và dữ liệu tách biệt

**DepotScan Mobile** dùng Android/iOS để kiểm hàng, quét mã lô, chụp ảnh chứng cứ và lưu offline. Đội mở rộng sang các vùng nói tiếng Tây Ban Nha, có hỗ trợ RTL để QA. Đây là **case độc lập** với FieldAtlas: app IDs, số keys, locales, critical warnings, records và số liệu khác; **không cộng hai bộ dữ liệu hoặc tái sử dụng IDs**.

### 22.2. Manifest bài tập

| Trường | Giá trị synthetic | Giải thích |
| --- | --- | --- |
| Case ID | `depotscan-i18n-2026r2` | Không phải bản release thật |
| Android applicationId | `org.example.depotscan` | ID giả |
| iOS Bundle ID | `org.example.depotscan` | ID giả |
| Candidate Android | `3.1.0 (310000)` | Build giả |
| Candidate iOS | `3.1.0 (210)` | Build giả |
| Locale targets | `vi-VN, en-US, en-GB, es-ES, es-MX, ar-EG` | **6 locales** |
| Source locale | `en-US` | Fallback noncritical theo policy |
| Tổng keys | **96** | Required UI keys |
| Critical keys | **16** | Privacy/data/payment/destructive |
| Expected locale-key pairs | **576** | 96 × 6 |
| Missing cells | **3** | 2 es-MX, 1 ar-EG |
| Critical missing | **1** ar-EG | `pending_evidence_warning` |
| Noncritical missing | **2** es-MX | Tooltip/help labels |
| Catalog version | `depot-mobile-i18n-19` | Synthetic |
| Offline fixture | **20 phiếu**, **5 ảnh gốc pending** | Data gate |
| Record | `DEP-LOC-031`, revision 2 | User-owned |
| Operation ID | `OP-DEP-031-1` | Stable upload |
| Owner | `AUDITOR-C / WAREHOUSE-NORTH` | Authz |
| Other user | `AUDITOR-D / WAREHOUSE-SOUTH` | Negative authz |

### 22.3. Nhiệm vụ A — xác định locale và fallback

1. Giải thích `es-ES` và `es-MX`: cùng ngôn ngữ, khác region; không giả mọi copy đồng nghĩa.
2. Cho biết `ar-EG` cần kiểm RTL/Bidi và Arabic plural categories nào.
3. Phân biệt user language `en-GB` với country of service `MX`; thứ nào điều khiển terms/tax/authorization?
4. Xây policy `requested → resolved` cho `es-MX`, generic `es` nếu có, en-US noncritical fallback.
5. Vì sao missing critical ar-EG **không** thể được lấp ngầm bằng en-US?
6. Nêu thông tin TMS cần để translator hiểu từ “Scan” là quét barcode hay scan tài liệu.
7. Thiết kế variant dimension cho `auditor/admin` không trộn vào tag BCP 47.
8. Viết ít nhất 4 negative cases cho locale unsupported/script không phù hợp.

### 22.4. Nhiệm vụ B — tính coverage

Tính:

- Total expected = 96 × 6.
- Available/approved giả = total − 3.
- Overall coverage %.
- Critical expected = 16 × 6.
- Critical approved = expected − 1.
- Critical coverage %.
- Tại sao một con số **trên 99%** vẫn **NO GO**?
- Nếu sửa key ar-EG nhưng chưa sửa 2 tooltip es-MX, decision có thể là gì và điều kiện nào?

Tách **present string**, **approved translation**, **inherited fallback**; trong bài giả mọi cell hiện có đã approved, nhưng **không có nghĩa** các cell missing được tính approved.

### 22.5. Nhiệm vụ C — mã resource Android/iOS

1. Vẽ resource dirs Android cho `values-es-rES`, `values-es-rMX`, `values-ar-rEG`.
2. Thiết kế `string name="pending_evidence_warning"` và Android plurals cho số ảnh pending.
3. Mô tả iOS `Localizable.xcstrings` với es-ES/es-MX và Arabic plural variations.
4. Viết localized `NSCameraUsageDescription` phù hợp trên iOS (dùng sample copy đã review).
5. Chỉ ra cách giữ typed placeholder `{itemCode}` trong message, đặc biệt khi mã Latin được chèn vào Arabic sentence.
6. Kiểm iOS `Locale`/SwiftUI environment không thay toàn bộ OS prompts tự động.
7. Dùng `NumberFormat/DateFormatter` cho số, ngày theo vùng thay vì string concatenation.
8. Giải thích tại sao `AR Arabic copy` và `es-MX` không thể dùng một ảnh UI tiếng Anh làm evidence duy nhất.

### 22.6. Nhiệm vụ D — offline và quyền truy cập

Trước khi đổi `es-MX → ar-EG`:

~~~text
record: DEP-LOC-031 rev2
owner: AUDITOR-C / WAREHOUSE-NORTH
records_local: 20
pending_original_photos: 5
operation_id: OP-DEP-031-1
network: OFFLINE
server_ACK: NONE
~~~

Sau đổi locale:

1. UI và screen reader thông báo pending có nghĩa đúng.
2. **20/20 records** và **5/5 originals** còn bền.
3. Operation ID và owner giữ nguyên.
4. Có thể kill/relaunch mà không mất draft.
5. User D không đọc được record C.
6. Khi sync, retry cùng operation ID, không tạo duplicate.
7. Notification khi offline/locale preference cập nhật có policy riêng.
8. Không xóa ảnh chỉ vì remote catalog mới chưa tải.

### 22.7. Nhiệm vụ E — thiết kế CI và release gate

- Kiểm nguồn key registry 96, critical 16, 6 target locales.
- Placeholder format/plural, XML/catalog parse, stale source revisions.
- Pseudo RTL/text expansion và native language reviews.
- Accessibility labels/destructive actions; large-font QA.
- Copy legal/permission/payment khi app có các tính năng này.
- CI không đếm inherited fallback chưa review là approved.
- Store listing/asset localization có evidence riêng.
- Quyết định GO/NO GO và issue owner/date cho noncritical missing.

### 22.8. Đáp án số học để tự kiểm

\[
\mathrm{TotalRequired}=96\times6=576.
\]

\[
\mathrm{Available}=576-3=573,\qquad
\mathrm{Coverage}=\frac{573}{576}\times100\%\approx99.48\%.
\]

\[
\mathrm{CriticalRequired}=16\times6=96,\qquad
\mathrm{CriticalApproved}=95,\qquad
\mathrm{CriticalCoverage}=\frac{95}{96}\times100\%\approx98.96\%.
\]

**Đáp án quyết định:** **NO GO** vì `pending_evidence_warning` thiếu ar-EG và 95/96 critical approved không đạt gate 100%. Nếu fix Arabic critical và native/accessibility/data tests PASS, **2 tooltip es-MX noncritical** có thể được đánh giá **CONDITIONAL GO** theo fallback đã duyệt/issue owner, không tự động PASS hoặc xóa issue.

### 22.9. Khi một original biến mất sau locale change

Giả sử dù fix missing ar-EG, QA phát hiện **4/5 pending photos** còn sau đổi ngôn ngữ khi server ACK chưa có:

\[
\mathrm{OriginalRetention}=\frac45\times100\%=80.00\%.
\]

**NO GO độc lập translation coverage.** Cần sửa state migration/cleanup/activity/scene ownership và retest 5/5 trước ACK. Bản dịch tốt không cho phép bỏ qua mất dữ liệu chứng cứ.

### 22.10. Mười sáu câu hỏi tự kiểm

1. Trong `es-MX`, phần nào là language, phần nào region?
2. Vì sao locale không quyết định user country of service?
3. Script Latin của Spanish khác RTL Arabic như thế nào?
4. `values-es-rMX` trên Android có ý nghĩa gì?
5. iOS String Catalog có tự dịch OS system prompt tùy ý không?
6. Các category plural Arabic cần test vì sao?
7. Nếu translation placeholder tên thay, CI phải làm gì?
8. Tại sao currency code không nên suy từ UI language?
9. Tại sao 573/576 coverage chưa đủ?
10. Tại sao 95/96 critical approved lại block release?
11. Một inherited text chưa reviewed có phải translated approved không?
12. Khi user offline đổi language, data nào phải giữ nguyên?
13. Bidi isolation cần ở mã `DEP-LOC-031` làm gì?
14. Tại sao user D không được đọc data C dù đổi locale?
15. Vì sao 4/5 ảnh pending trước ACK là P0?
16. Cần evidence nào để công bố “Arabic localization ready”?

### 22.11. Sản phẩm cần nộp

Một bộ bài làm hoàn chỉnh gồm **manifest 6 locales**, glossary/context/critical-key policy, Android+iOS resource examples, fallback graph, coverage sheet có 96×6 và 16×6, **tối thiểu 20 test cases** có status/evidence, offline data migration assertions, GO/NO GO memo và plan xử lý noncritical gaps. Không dùng screenshot hoặc chữ ký QA giả như bằng chứng đã chạy ứng dụng thật.

## 23. Runbook sự cố bản dịch, fallback và phiên bản

### 23.1. Trước khi điều tra, cố định phạm vi

Luôn thu:

~~~text
incident_id, app/build, OS/platform and device type
requested_ui_locale, resolved_ui_locale, formatting_locale
country_of_service (from trusted source, if applicable)
catalog_version and message_key/criticality
content variant and source (binary/backend/OS/store)
network state and cached catalog revision
screen/screenshot with synthetic data, a11y state
business state and any pending originals/operation IDs
time/owner/status/approved rollback or mitigation
~~~

Không ghi raw user records, access tokens, ảnh gốc, GPS hoặc tài liệu khách vào issue localization. Câu đầu tiên phải là **“Chuỗi đến từ nguồn nào, thuộc build/catalog nào?”**, không giả mọi text đều từ file resources của main app.

### 23.2. Runbook A — pt-PT hiển thị từ pt-BR

1. Kiểm `requested_ui_locale=pt-PT` và resolved UI locale thực.
2. Android: kiểm `values-pt-rPT`, `values-pt-rBR`, `values-pt`, default.
3. iOS: kiểm approved String Catalog/legacy localized resource được đóng gói.
4. Backend: kiểm fallback chain, locale mapping, CDN cache key và ETag.
5. Kiểm text là **packaged** hay **server-rendered**, không sửa sai nguồn.
6. Nếu critical data/legal warning chưa reviewed theo pt-PT, **HOLD/NO GO**.
7. Sửa asset/approval và test lại trên app build/copy version phù hợp.

Không dùng một setting `Locale.current=pt-PT` không tồn tại như cách khắc phục duy nhất trên iOS.

### 23.3. Runbook B — zh-Hant-TW hiển thị chữ giản thể

- Xác nhận requested tag gồm `script=Hant`.
- Kiểm resource `values-b+zh+Hant+TW` hoặc iOS localization đã build.
- Kiểm TMS inheritance rule có tự lấy `zh-Hans` không.
- Kiểm font glyph variants và dynamic catalog source.
- Kiểm screenshot text bằng người review phù hợp.
- Không chuyển giản thể/phồn thể bằng một regular expression tự viết rồi tuyên bố đúng.
- Gắn missing/stale key issue, approve fallback theo script/region nếu có.

### 23.4. Runbook C — user đổi app language nhưng UI một nửa vẫn tiếng cũ

1. Xác định text cũ đến từ cached resource string, singleton, server payload, widget hay scene khác.
2. Kiểm Android Activity recreation/new Context và AndroidX per-app locales.
3. Kiểm SwiftUI environment vs Foundation/UIkit `Bundle` resolution.
4. Kiểm state store của user preference có tranh chấp OS app language không.
5. Invalidate cache bằng resolved locale/catalog version, không clear business DB.
6. Kiểm dynamic text load/re-render và stale requests.
7. Test offline và process restart, đảm bảo form/7 photos bền.

Không yêu cầu user gỡ app khi đang có biên bản chưa đồng bộ để “xóa cache bản dịch”; uninstall có thể xóa sandbox.

### 23.5. Runbook D — thiếu cảnh báo critical ở một vùng

Ví dụ `photo_pending_warning` thiếu `pt-PT`:

1. Gắn **critical data safety** theo registry.
2. Dừng release/rollout locale impacted theo policy.
3. Lấy source copy + screenshot synthetic + business meaning.
4. Dịch/review pt-PT; xác minh câu cảnh báo rõ **không xóa ảnh trước ACK**.
5. Kiểm placeholder/line wrapping/a11y/notification khi relevant.
6. Build/export đúng artifact; không đánh bản fallback chưa review thành approved.
7. Test offline data invariant và signed release candidate.
8. Owner ký gate trước khi mở lại.

Nếu app đã public và câu sai gây xóa dữ liệu, xử lý như **product/data incident**, không chỉ một ticket typo.

### 23.6. Runbook E — Android resource/XML build fail sau export

- Kiểm tên folder qualifier: ví dụ `values-pt-rPT`, `values-b+zh+Hant+TW`.
- Kiểm duplicate keys/invalid XML/escaped characters.
- Kiểm `%1$s/%2$d` types và Android formatting flags.
- Kiểm `plurals` syntax và resource merging theo flavor.
- Kiểm generated locale config/AGP nếu có.
- Re-run **authorized build** trên release-like variant.
- Nếu sửa bản dịch, cần review stale/changed copy và test affected screens.

Không “giải quyết” bằng cách xóa cả resource file hoặc đặt `translatable=false` cho toàn bộ key thiếu.

### 23.7. Runbook F — iOS String Catalog không xuất hiện trong archive

1. Kiểm target membership, bundle/localization settings và Xcode catalog build output.
2. Kiểm `.xcstrings` và legacy `.strings/.stringsdict` không tranh chấp cùng key ngoài ý muốn.
3. Kiểm test bằng **đúng signed/archive build**, không chỉ Xcode preview.
4. Với permission usage, inspect packaged InfoPlist resources.
5. Test app language preferences, SwiftUI/UIKit resolution.
6. Rebuild, retest VoiceOver/plural/critical warnings.
7. Không dùng TestFlight screenshot của build khác làm approval cho final app.

### 23.8. Runbook G — plural hoặc placeholder làm crash

1. Tìm message key, target locale, SDK/build và input count.
2. Kiểm parameter names/types, positional specifiers/format escape.
3. Kiểm plural category theo CLDR/runtime locale.
4. Test 0,1,2,3,11,100 và fractional inputs nếu domain cho phép.
5. Kiểm translator có xóa hoặc dịch placeholder syntax không.
6. Chặn export/rollback content version nếu server dynamic.
7. Nếu packaged resource, sửa và phát signed binary/hotfix theo quy trình.

Không nuốt format exception rồi hiển thị mã key hoặc lỗi trống trên nút nguy hiểm.

### 23.9. Runbook H — Arabic RTL làm đảo mã/ẩn nút

1. Kiểm language `ar-EG`, OS layout direction và app settings.
2. Dùng Arabic copy thật và Android `ar-XB`/iOS pseudo RTL khi hỗ trợ.
3. Kiểm leading/trailing anchors, custom icons và scroll/navigation.
4. Cô lập `INS-LOC-260` với BidiFormatter/text spans thích hợp.
5. Kiểm 200% font scale/Dynamic Type, screen reader focus/announcements.
6. Giữ QR/barcode/ảnh gốc không mirror.
7. Có native/UX reviewer xác nhận; screenshot diff không đủ.

Nếu nút Save/Discard bị che hoặc người dùng hiểu sai hành động, **HOLD/NO GO** cho locale impacted.

### 23.10. Runbook I — ngày hoặc số bị đọc sai sau locale switch

- Xác minh UI language và **formatting locale** không bị trộn.
- Kiểm timestamp UTC canonical, timezone IANA và DST nếu liên quan.
- Kiểm Android `NumberFormat/DateTimeFormatter`, iOS `NumberFormatter/DateFormatter`.
- Kiểm input parsing theo locale và canonical storage.
- Không dùng chuỗi display để gửi số về backend.
- Với tiền tệ, lấy currency/price từ transaction/trusted business source.
- Test roundtrip input→store→display trước/sau locale change.

Mất tính chính xác số đo hoặc số tiền là lỗi nghiệp vụ, không chỉ visual translation.

### 23.11. Runbook J — notification gửi sai ngôn ngữ sau đổi app locale

1. Xác định notification là local, server push hay OS-generated.
2. Kiểm language preference đã sync chưa (thiết bị offline có thể giữ old preference).
3. Kiểm server template locale/catalog version, fallback và cache.
4. Kiểm app instance/account mapping, không gửi nội dung tenant A cho B.
5. Kiểm lock-screen privacy, sensitive content suppression.
6. Không hứa push đã queued sẽ tự đổi ngôn ngữ sau khi gửi.
7. Ghi behavior/policy, sửa trong copy/notification service ở đúng nguồn.

### 23.12. Runbook K — CDN phát copy vùng khác hoặc lộ dữ liệu

- Kiểm `requested_locale`/`resolved_locale`/`Content-Language`.
- Kiểm CDN cache key, `Vary`, ETag, catalog revision.
- Kiểm response có tenant-specific data mà lại public-cached không.
- Kiểm authorization trước khi fetch message có quyền.
- Kiểm dynamic variants không bị trộn do key thiếu audience/tier.
- Incident containment, purge cache và audit scope nếu có data exposure.
- Revalidate với hai tài khoản/locale và negative tenant tests.

Locale cache bug có thể trở thành **security incident**, không chỉ một câu sai từ.

### 23.13. Runbook L — bản dịch legal/store metadata chưa phù hợp

1. Tách copy ở **binary UI**, **Store listing** và **legal content**.
2. Xác định country of service/jurisdiction từ trusted source, không dựa locale.
3. Kiểm metadata App Store/Google Play theo storefront thật.
4. Kiểm pricing/subscription/consent disclosures theo nguồn chính xác.
5. Nếu quyền riêng tư/cảnh báo pháp lý sai, block/incident và owner duyệt.
6. Nếu cần binary update cho InfoPlist usage text, không giả remote config sửa được.
7. Ghi release version/approval/owner và thông tin sửa đổi phù hợp.

### 23.14. Runbook M — TMS báo 100% nhưng UI còn câu tiếng Anh

Các khả năng:

- Keys không có trong registry TMS, dù tất cả known keys được dịch.
- Catalog exported không đi vào đúng release build.
- A/B content variant chưa dịch.
- Backend copy bundle chưa có locale.
- Android default resource fallback che missing.
- iOS String Catalog/key mismatch.
- Source changed nhưng approval stale.
- User requested locale chưa được app công bố hỗ trợ.

So **source key inventory, platform package, backend catalog và runtime requested/resolved locale**, không chỉ nhìn TMS percentage.

### 23.15. Runbook N — đổi locale gây mất pending records/photos

1. Đánh **P0 data integrity** và ngừng mở rộng release theo policy.
2. Kiểm record/owner/operation IDs trước và sau Activity/Scene recreation.
3. So DB transactions, file paths, retained original checksums.
4. Kiểm cleanup trigger có nhầm locale change thành logout/reset không.
5. Kiểm backend canonical ACK trước khi cho xóa files.
6. Kiểm lost ACK/retry same operation; không tạo duplicate uploads.
7. Test 7/7 originals trước ACK và account A/B negative.
8. Chuẩn bị hotfix/release strategy, hỗ trợ người dùng; không yêu cầu uninstall khi có pending data.

Không gọi i18n PASS chỉ vì text hiển thị đúng sau khi business state đã bị xóa.

### 23.16. Runbook O — translator đổi ý nghĩa message đã approved

1. Kiểm message key/source revision và target locale revision.
2. So screenshots/context/action semantics ban đầu.
3. Đánh stale/unapproved nếu source hoặc domain meaning thay.
4. Yêu cầu native linguist/domain/legal review theo criticality.
5. Chạy placeholder/CI/device/a11y regression.
6. Nếu content đã public, xác định ảnh hưởng từng app/backend catalog version.
7. Roll forward corrected copy (hoặc chọn previous approved khi tương thích), có audit.
8. Ghi change log và chống tái diễn bằng workflow approval rules.

Không sửa câu trong một locale rồi âm thầm coi mọi locale khác vẫn approved khi semantic source đã đổi.

## 24. Checklist phát hành đa ngôn ngữ, tài liệu tham khảo và tổng kết

### 24.1. Checklist thiết kế locale và lựa chọn ngôn ngữ

- [ ] Mỗi locale target có **BCP 47 tag** và language/script/region được giải thích.
- [ ] `en-US/en-GB`, `pt-BR/pt-PT`, `zh-Hans/zh-Hant` không bị tự gộp sai.
- [ ] Có danh sách **supported UI locales** đã kiểm với packaged resources.
- [ ] Có nguồn ưu tiên explicit/system per-app/preferred languages theo đúng OS/toolchain.
- [ ] Có `requested_locale` và `resolved_locale` khi cần diagnostics được phép.
- [ ] Có fallback graph được duyệt cho noncritical copy.
- [ ] Critical/legal/data-safety copy có gate riêng; không dùng fallback chưa duyệt.
- [ ] UI language và formatting locale được tách khi product policy yêu cầu.
- [ ] Country of service/jurisdiction, store availability, pricing và tenant authz có nguồn riêng.
- [ ] Product A/B/tenant/role variant không được encode thành BCP 47 tag giả.
- [ ] Đổi locale không thay business IDs, owner, permissions hoặc data format canonical.

### 24.2. Checklist Android

- [ ] `res/values/strings.xml` có default resources cần thiết.
- [ ] `values-en-rGB`, `values-pt-rBR`, `values-pt-rPT` khai báo đúng qualifier khi dùng.
- [ ] `values-b+zh+Hans+CN`/`values-b+zh+Hant+TW` được toolchain validate.
- [ ] Chỉ dùng `translatable=false` cho content thực không cần dịch.
- [ ] Android XML escaping/format string types và placeholders đã lint.
- [ ] `plurals` theo từng locale được test với 0,1,2 và các category khác khi cần.
- [ ] `AppCompatDelegate`/Android 13+ per-app language policy hợp lệ với project.
- [ ] Không dùng `Locale.setDefault()` thay toàn bộ resource configuration một cách mù quáng.
- [ ] Activity recreation/Compose recomposition không xóa form/ảnh/outbox.
- [ ] Cached localized strings invalidation theo locale/catalog version.
- [ ] Android `en-XA/ar-XB` pseudo và device Arabic/Chinese được test.
- [ ] RTL start/end anchors, directional icons và Bidi IDs được kiểm.
- [ ] WorkManager/notification behavior sau đổi locale được xác minh.
- [ ] App release variant/resources/signing đúng môi trường có QA evidence.

### 24.3. Checklist iOS

- [ ] `Localizable.xcstrings` hoặc `.strings/.stringsdict` được dự án quản có chủ đích.
- [ ] Xcode extraction/catalog approval phản ánh đúng source key revisions.
- [ ] Plural substitutions/variations và typed placeholders được test theo locale.
- [ ] Localization target membership và archive bundle có đủ resources.
- [ ] `InfoPlist.strings`/supported catalog workflow đóng gói permission usage descriptions.
- [ ] App language preferences có hành vi đúng với OS/iOS target.
- [ ] SwiftUI `.environment(\.locale, ...)` không được giả tự sửa UIKit/Foundation/OS prompt.
- [ ] UIKit/SwiftUI scenes cùng policy và không giữ cached strings cũ.
- [ ] Dynamic Type, VoiceOver, form validation và destructive actions đạt.
- [ ] Widgets/extensions/App Intents có bundle/resource ownership riêng khi có.
- [ ] Không hardcode text vào images/icons cần dịch nếu có phương án phù hợp.
- [ ] iOS TestFlight và App Store production build/localization được phân biệt.
- [ ] Asset/InfoPlist/bundle ID/build trong **signed archive** đã được QA.

### 24.4. Checklist ngữ pháp, placeholder và định dạng

- [ ] Không nối từng mảnh `"You have" + count + "items"`.
- [ ] Câu dynamic có typed placeholders và translator context.
- [ ] CI kiểm placeholder names/types/order/escapes cho Android/iOS/backend.
- [ ] Plural CLDR được dùng đúng, không mặc định English one/other.
- [ ] Arabic có test zero/one/two/few/many/other khi relevant.
- [ ] Gender/formality variants chỉ có khi cần, không suy gender từ tên người.
- [ ] Number/date/time/currency format dùng locale-aware APIs.
- [ ] Giá trị số/ngày lưu bằng typed canonical representation; không parse string UI làm API.
- [ ] Currency/pricing đến từ transaction/store/backend có thẩm quyền.
- [ ] Timezone IANA/UTC/business calendar được phân biệt với UI language.
- [ ] Units được chuyển có logic, precision/tolerance và user preference hợp lệ.
- [ ] Bidi isolation cho Latin record IDs/URLs/code trong RTL strings.
- [ ] App không tự mirror ảnh, barcode/QR/logo hoặc directional icons sai nghĩa.
- [ ] Unicode/shaping/font fallback đủ với tiếng Việt, Arabic và Chinese.

### 24.5. Checklist TMS, bản dịch động và cache

- [ ] Mỗi key có owner, source text/revision, context/screenshot synthetic.
- [ ] Glossary/style guide có variant rules cho từng thị trường.
- [ ] Translation states phân biệt draft/approved/inherited_reviewed/missing/stale.
- [ ] Source copy changed làm stale những bản dịch liên quan cần review.
- [ ] TMS export không làm mất keys/placeholder schema.
- [ ] Android XML và iOS catalog outputs được validate bằng build.
- [ ] Backend message key/parameter schema tương thích old/new clients.
- [ ] Dynamic copy response có `resolved_locale`, revision khi cần và được phép.
- [ ] CDN/cache keyed theo locale/catalog version và audience có quyền.
- [ ] Không public cache tenant-specific content.
- [ ] Backend locale header không được dùng cấp quyền, định giá hoặc suy jurisdiction.
- [ ] Offline fallback/cached copy có safe expiry policy.
- [ ] Dynamic HTML/URLs được sanitize/allowlist, không cho content thay security endpoints.
- [ ] User-generated business text và ảnh gốc không bị ghi đè bằng machine translation.

### 24.6. Checklist a11y, UI và offline data

- [ ] Pseudolocalization text expansion/RTL đã chạy trên target flows.
- [ ] Font scale/Dynamic Type lớn không che Save/Discard/warnings.
- [ ] TalkBack/VoiceOver đọc labels, values, hints, dates, numbers đúng locale.
- [ ] Arabic RTL focus order và Latin ID hiển thị đúng.
- [ ] Long translations không bị clip ở màn nhỏ/multi-window.
- [ ] Permissions denied/limited states và help texts được dịch.
- [ ] Notification/widget/extension locales có policy rõ.
- [ ] Đổi locale không làm logout/clear database/reset business outbox.
- [ ] Fixture FieldAtlas `INS-LOC-260 rev4` còn sau locale switch.
- [ ] `OP-LOC-260-1` giữ stable ID, không double upload.
- [ ] **7/7 original photos** tồn tại đến canonical ACK.
- [ ] USER-B/TENANT-WEST không xem được dữ liệu USER-A/TENANT-EAST.
- [ ] Không khuyên uninstall để chữa lỗi ngôn ngữ khi có dữ liệu pending.

### 24.7. Checklist release GO/NO GO

- [ ] Có đúng 8 locale targets và 180 keys trong manifest FieldAtlas.
- [ ] Tổng expected locale-key cells là **1.440**.
- [ ] Critical expected là **192**, tất cả phải approved mới PASS.
- [ ] Missing `pt-PT photo_pending_warning` được xử lý trước public release.
- [ ] Noncritical missing có owner, reviewed fallback và deadline nếu được chấp nhận.
- [ ] `I18N-01..I18N-64` có expected/actual/status/evidence.
- [ ] `L10N-01..L10N-16` được owner duyệt.
- [ ] Android/iOS final signed artifacts đúng source/build/catalog revision.
- [ ] Store listing/permissions/legal/payment copy theo đúng market/release.
- [ ] Backend cache/old app compatibility được test.
- [ ] Không có P0 data loss, cross-tenant leak, critical/legal/format crash.
- [ ] Release owner và locale reviewers ký quyết định có mốc thời gian/evidence.
- [ ] Sau public có runbook patch/hotfix/correct content và incident owner.

### 24.8. Mẫu một trang để bàn giao

~~~text
PRODUCT / APPS
  product, Android applicationId/versionName/versionCode:
  iOS Bundle ID/marketing/CFBundleVersion:
  signed archive/IPA hashes and build refs:

LOCALES / COPY
  source_locale, target_locales and fallback graph:
  requested/resolved/formats/jurisdiction policy:
  translation_key_registry and catalog_version:
  critical_key list / approval status / translator reviewers:
  placeholder/plural/RTL/a11y test evidence:
  backend dynamic catalog revision/cache compatibility:
  privacy/permission/legal/store copy status:

QUALITY / DECISION
  total approved coverage, critical approved coverage:
  Android/iOS resource build + device test evidence:
  offline record count / original photos / operation id:
  tenant negative tests / backend API compatibility:
  I18N-01..I18N-64 case results:
  L10N-01..L10N-16 acceptance:
  GO / CONDITIONAL GO / HOLD / NO GO / BLOCKED:
  decision owner, timestamp, audit reference:
~~~

**Không ghi số hoặc trạng thái giả thành evidence thật.** Một bản tổng hợp đẹp với `99,44%` coverage vẫn không thể che việc thiếu một critical safety warning.

### 24.9. Nguồn tham khảo kỹ thuật để kiểm trước khi phát hành

Các tài liệu chuẩn/official docs sau là **điểm bắt đầu tra cứu**, không có nghĩa API/toolchain/đường dẫn con đã được kiểm trực tuyến hoặc hành vi phiên bản mới nhất được chứng nhận trong bài:

- [IETF — RFC 5646, Tags for Identifying Languages (BCP 47)](https://www.rfc-editor.org/rfc/rfc5646) — định dạng language/script/region/variant.
- [IANA — Language Subtag Registry](https://www.iana.org/assignments/language-subtag-registry/language-subtag-registry) — registry subtags được chuẩn hóa.
- [Unicode CLDR](https://cldr.unicode.org/) — plural categories, locale data và formatting.
- [Unicode — UAX #9 Bidirectional Algorithm](https://www.unicode.org/reports/tr9/) — Bidi text.
- [Android Developers — Localize your app](https://developer.android.com/guide/topics/resources/localization) — Android i18n resources.
- [Android Developers — App languages](https://developer.android.com/guide/topics/resources/app-languages) — per-app language preferences.
- [Android Developers — Providing resources](https://developer.android.com/guide/topics/resources/providing-resources) — qualifiers và resolution.
- [Android Developers — String resources](https://developer.android.com/guide/topics/resources/string-resource) — strings, plurals và formatting.
- [Android Developers — Pseudolocales](https://developer.android.com/guide/topics/resources/pseudolocales) — thử text expansion/RTL.
- [AndroidX — AppCompatDelegate](https://developer.android.com/reference/androidx/appcompat/app/AppCompatDelegate) — tương thích per-app language APIs theo version.
- [Android Developers — Supporting different languages](https://developer.android.com/training/basics/supporting-devices/languages) — RTL/localization guidance.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — background/offline work lifecycle.
- [Apple Developer — Localization](https://developer.apple.com/localization/) — tổng quan localization.
- [Apple Developer — Localizing your app](https://developer.apple.com/documentation/xcode/localizing-your-app) — ngôn ngữ/resources trong Xcode.
- [Apple Developer — String Catalogs](https://developer.apple.com/documentation/xcode/localizing-and-varying-text-with-a-string-catalog) — catalogs, plural substitutions/variations.
- [Apple Developer — Foundation Locale](https://developer.apple.com/documentation/foundation/locale) — locale và formatting.
- [Apple Developer — LocalizedStringResource](https://developer.apple.com/documentation/foundation/localizedstringresource) — Foundation localized strings theo toolchain.
- [Apple Developer — DateFormatter](https://developer.apple.com/documentation/foundation/dateformatter) — format date/time.
- [Apple Developer — NumberFormatter](https://developer.apple.com/documentation/foundation/numberformatter) — format numbers/currency.
- [Apple Developer — User Privacy and Data Use](https://developer.apple.com/app-store/user-privacy-and-data-use/) — privacy policy.
- [Apple Developer — App Store Connect Help](https://developer.apple.com/help/app-store-connect/) — localized metadata/store descriptions.

**Điều cần xác minh khi áp dụng:** project Android minSdk/Gradle/AndroidX versions, iOS deployment target/Xcode versions, OS language list/API availability, locale/CLDR data versions, store policies, legal/commercial scope, translator approvals và actual final binary/resources. Không dùng một ví dụ đường dẫn hay API trong bài thay quy trình kiểm thực.

### 24.10. Tổng hợp theo ba nguồn dữ liệu

~~~text
LANGUAGE / REGION / VARIANT CHOICE:
  user explicit language or OS preferences
  BCP 47 parse/canonicalize and supported locale resolution
  independent formatting locale and jurisdiction

TRANSLATION DELIVERY:
  Android resource qualifiers and plurals
  iOS String Catalog/InfoPlist localized resources
  backend content catalog/caching/compatibility
  separate store listing and legal/commerce copies

QUALITY & SAFETY:
  placeholder/grammar and CLDR checks
  critical approved coverage and native reviewers
  RTL, Bidi, font, Dynamic Type, TalkBack/VoiceOver
  preserve offline drafts, original photos and authz
  runbook/owner/evidence per final release build
~~~

### 24.11. Quy tắc ra quyết định nhanh

| Câu hỏi | Nếu chưa đạt |
| --- | --- |
| BCP 47 locale allowlist và vùng/script đúng? | Sửa mapping, không đoán quốc gia |
| Fallback đúng policy, có trace? | Block critical content, rà TMS |
| Android/iOS resource trong build cuối? | Rebuild/export/QA |
| InfoPlist permissions và store metadata đúng? | Hoàn thiện ở đúng nguồn |
| Plural/placeholders/format không crash? | FAIL, sửa resource |
| RTL/accessible/destructive actions dùng được? | HOLD cho locale affected |
| Giá tiền, số, ngày là typed/domain-correct? | Không cho qua financial/data flow |
| 192/192 critical FieldAtlas approved? | **NO GO** |
| 7/7 original pending còn sau đổi locale? | **P0 NO GO** |
| Backend cache và app version tương thích? | HOLD/mitigation |
| Tenant/user authz không thay khi đổi locale? | **Security incident/NO GO** |
| Release owners có evidence thật? | **BLOCKED**, chưa tuyên bố publish |

### 24.12. Kết luận

**Ghi nhớ:** Quản lý bản dịch di động là quản lý **ý nghĩa, phạm vi và phiên bản**, không chỉ thêm `strings.xml` hay `Localizable.xcstrings`. Mã BCP 47 cần phân biệt ngôn ngữ, chữ viết, vùng và variant; bản dịch `pt-BR`/`pt-PT` hoặc `zh-Hans`/`zh-Hant` không tự thay được nhau. Android và iOS có **resource resolvers, per-app language mechanisms và permission/system texts khác nhau**; backend/cửa hàng/pháp lý là các nguồn nội dung độc lập. Plural/placeholder, format tiền–ngày–số, RTL/Bidi và accessibility đều phải được review trên target locale và build. Đừng lấy **99% độ phủ** để che **1 cảnh báo mất dữ liệu chưa được duyệt**; cũng đừng để việc đổi ngôn ngữ xóa drafts, 7 ảnh pending hoặc thay quyền tenant. **Một bản địa hóa đạt yêu cầu là bản dịch đúng nghĩa, được chọn đúng ngữ cảnh và biến thể, vận hành an toàn khi offline, và có bằng chứng nghiệm thu cho đúng bản phát hành.**
