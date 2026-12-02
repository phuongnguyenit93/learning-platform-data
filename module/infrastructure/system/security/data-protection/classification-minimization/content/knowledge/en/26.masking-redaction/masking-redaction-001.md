# UI masking

Trong chương **Masking và redaction** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **UI masking** là cách **giảm độ chi tiết của dữ liệu nhạy cảm được hiển thị trong giao diện người dùng** theo **mục đích, vai trò, bản ghi, hành động và ngữ cảnh truy cập**. Thay vì luôn hiện số điện thoại, địa chỉ, số giấy tờ hoặc thông tin thanh toán đầy đủ, giao diện có thể chỉ hiển thị phần cần thiết: ví dụ ******4567, “Quận A”, “đã xác minh”, hoặc hoàn toàn không hiện trường đó.

Một hệ thống hỗ trợ giao hàng có thể yêu cầu nhân viên xác minh bốn số cuối điện thoại mà không cần đọc cả số; nhân viên giao vận được phân công một vận đơn đang hoạt động có thể cần số đầy đủ để liên hệ; đội phân tích chỉ cần số lượng đơn theo vùng. **UI masking không có một quy tắc chung phù hợp mọi tác vụ**: mức chi tiết phải tương ứng với nhu cầu thực tế và quyền đã được phê duyệt.

Điều quan trọng nhất là phân biệt hai mục tiêu:

1. **Presentation masking (che hiển thị):** giảm việc người khác nhìn thấy thông tin khi quan sát màn hình, screen sharing hoặc ảnh chụp. Nó là một biện pháp hỗ trợ trải nghiệm và giảm phơi nhiễm.
2. **Data access minimization (giảm dữ liệu thực sự tới client):** backend chỉ cung cấp trường và dạng thể hiện được phép. Đây mới là điểm cốt yếu để **ngăn người không có quyền nhận bản rõ** qua Network tab, JavaScript state, browser cache hoặc API.

Nếu API đã trả số điện thoại thật cho trình duyệt và CSS chỉ đặt dấu sao lên màn hình, người dùng có thể vẫn tìm thấy số thật trong response, DOM, dữ liệu của component hoặc công cụ debug. **Che trên UI không biến dữ liệu đã gửi thành bí mật**.

Bài học kết hợp UI masking với **data classification, ABAC/field-level access, collection/processing/sharing minimization, retention, xóa dữ liệu và kiểm soát log, bản sao, dữ liệu test** trong suốt vòng đời. Những giá trị, nhãn và vai trò dưới đây là giả lập phục vụ học tập; tổ chức phải phê duyệt chính sách và kiểm tra nghĩa vụ thực tế.

> **Nguyên tắc:** **Không gửi dữ liệu bản rõ đến nơi không được quyền nhận; chỉ hiển thị mức chi tiết tối thiểu để hoàn thành tác vụ; thao tác xem bản rõ phải có quyền riêng, có phạm vi, thời hạn và bằng chứng phù hợp.** Blur, dấu sao, aria-hidden hay nút “ẩn/hiện” không thay thế authorization.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích UI masking và phân biệt nó với **redaction, omission, encryption, tokenization, pseudonymization và anonymization**.
2. Phân biệt **che phần tử trên màn hình** với **che/giảm dữ liệu trước khi response rời server**.
3. Xác định các trường nên mask, omit, aggregate hoặc reveal theo purpose, label, action và recipient.
4. Thiết kế field-level policy và output profile khác nhau cho support, delivery, finance, analytics và security investigation.
5. Chọn chiến lược masking theo kiểu dữ liệu: phone, email, địa chỉ, identifier, tài khoản, thanh toán, free text.
6. Thiết kế thao tác **temporary reveal/unmask** an toàn, có quyền riêng, TTL, audit, revoke và trạng thái UI rõ ràng.
7. Chặn leak qua DOM, DevTools, client state, clipboard, autocomplete, URL, browser cache, localStorage, sessionStorage, analytics và logs.
8. Thiết kế React/TypeScript UI sử dụng **masked DTO** thay vì raw entity, cùng ví dụ backend Java/Spring Boot.
9. Xử lý accessibility: screen reader, keyboard, focus, trạng thái, thông báo, locale, Unicode và mobile.
10. Kiểm soát export, print, PDF, screenshot, search/filter, GraphQL và nội dung hiển thị gián tiếp.
11. Gắn masking với data classification, lineage, retention, deletion và nghĩa vụ liên quan.
12. Thiết kế bộ kiểm thử tự động và kiểm thử bảo mật trên **payload, UI, cache, log và bản sao downstream**.

## 2. UI masking là gì và mục đích thực tế?

UI masking là **giảm lượng thông tin có thể đọc được trong một giao diện**. Ví dụ:

| Dữ liệu nguồn giả lập | Giao diện hỗ trợ có thể hiển thị | Ghi chú |
|---|---|---|
| 0901234567 | ******4567 | Còn tiết lộ bốn số cuối |
| an.nguyen@example.test | a***@example.test | Domain vẫn có thể nhận diện đơn vị |
| Số 12, Đường Mẫu, Quận A | Quận A | Đủ cho thống kê vùng, không đủ để giao hàng |
| Mã nhận diện dài | ID••••••2048 | Không mặc nhiên vô danh |
| Số tài khoản ngân hàng | •••• 1234 | Chỉ khi policy cho thấy bốn số cuối |
| “Tình trạng hồ sơ: đã xác minh” | Đã xác minh | Có thể dùng trạng thái thay giá trị gốc |
| Payment credential | Không hiển thị | Nhiều trường cần **omit/deny**, không phải mask |

### 2.1. UI masking có thể giảm rủi ro nào?

- Nhân viên không cần đọc hết giá trị trong tác vụ hằng ngày.
- Người đứng gần hoặc người xem screen sharing ít thấy bản rõ.
- Screenshot nghiệp vụ và tài liệu đào tạo có ít dữ liệu trực tiếp hơn.
- Giao diện tránh vô tình đọc to thông tin nhạy cảm khi hỗ trợ qua điện thoại.
- Một số thao tác xác minh chỉ cần dấu hiệu nhận biết thay vì giá trị đầy đủ.
- Giảm việc lộ dữ liệu khi người dùng chia sẻ màn hình không chủ ý.

### 2.2. UI masking không tự bảo vệ điều gì?

- API đã gửi raw value vào Network response.
- Dữ liệu bản rõ được lưu trong state/DOM và chỉ che bằng CSS.
- Payload bị ghi vào logs/APM/analytics/session replay.
- Raw value ở browser cache, IndexedDB hoặc localStorage.
- Người dùng có quyền unmask chụp màn hình hoặc ghi lại thông tin.
- File download, PDF, email, clipboard hoặc báo cáo chứa bản rõ.
- Tài khoản bị chiếm quyền và đã được phép nhận raw data.
- Search/filter/count làm suy ra thông tin không hiển thị.

**Một lớp che thị giác chỉ là một lớp hỗ trợ; quyền truy cập phải được thực thi trước khi bản rõ rời hệ thống tin cậy.**

## 3. Sơ đồ ranh giới: UI-only masking và server-side masking

### 3.1. Anti-pattern: mask quá muộn

~~~mermaid
flowchart TD
    A["Protected database: raw phone"] --> B["Backend: SELECT raw object"]
    B --> C["HTTP response contains raw phone"]
    C --> D["Browser JS state contains raw phone"]
    D --> E["CSS / React replaces visible text with ******4567"]
    D --> F["DevTools / cache / analytics may see raw value"]
    E --> G["UI looks masked, but exposure already occurred"]
~~~

Ví dụ response đã chứa:

~~~json
{
  "orderRef": "ORD-DEMO-2048",
  "recipientPhone": "0901234567"
}
~~~

Sau đó frontend:

~~~typescript
const displayPhone = rawPhone.slice(0, -4).replace(/./g, "*")
  + rawPhone.slice(-4);
~~~

Dù giao diện trông đúng, **rawPhone vẫn có mặt ở client**. Với người không có quyền xem bản rõ, đây là thiết kế sai.

### 3.2. Mô hình bảo vệ tốt hơn

~~~mermaid
flowchart TD
    A["Protected DB: raw phone"] --> B["Server: verify actor, tenant, record and purpose"]
    B --> C["Field authorization from label and need-to-know"]
    C --> D{"Allowed representation?"}
    D -->|No access| E["Deny / omit entire field or record"]
    D -->|Masked only| F["Trusted server masking"]
    D -->|Raw necessary| G["Separate raw-access workflow"]
    F --> H["Minimal masked response"]
    G --> I["Scoped, time-limited raw response"]
    H --> J["Browser renders masked text only"]
    I --> K["Authorized transient reveal UI"]
    K --> L["Clear transient client state on hide/expiry"]
~~~

Một request read cho support có thể chỉ trả:

~~~json
{
  "orderRef": "ORD-DEMO-2048",
  "status": "IN_DELIVERY",
  "contactDisplay": "******4567",
  "contactRepresentation": "MASKED"
}
~~~

Frontend không nhận rawPhone, không có gì cần “giấu” trong JavaScript.

### 3.3. Ranh giới được tin cậy

Backend có thể cần đọc phone bản rõ từ database để mask. Điều đó không tự là vi phạm nếu backend có quyền, dữ liệu được xử lý trong phạm vi được phép và không ghi raw vào log/cache không được quản lý. Mục tiêu là **giảm điểm có thể truy cập bản rõ**, không phải giả vờ dữ liệu gốc không tồn tại.

## 4. Phân biệt masking, redaction, omission, encryption, tokenization

| Khái niệm | Mục đích | Ví dụ | Điều không được suy ra |
|---|---|---|---|
| **UI masking** | Giảm giá trị nhìn thấy ở giao diện | ******4567 | Không chứng minh raw chưa tới browser |
| **Server-side masking** | Trả biểu diễn đã giảm dữ liệu | API trả maskedPhone | Không tự cấp quyền xem record |
| **Redaction** | Loại/che nội dung nhạy cảm khỏi bản phát hành | Xóa đoạn nhạy cảm trong tài liệu | Hình chữ nhật đen trên PDF chưa chắc xóa text layer |
| **Omission** | Không phát một field/record | Không có payment_secret trong JSON | Không xóa field khỏi source |
| **Truncation** | Rút ngắn chuỗi | Chỉ hiện 4 ký tự cuối | Phần còn lại có thể vẫn nhận diện |
| **Tokenization** | Thay giá trị bằng token có mapping/khả năng truy hồi | token_recipient_123 | Không mặc nhiên vô danh |
| **Pseudonymization** | Giảm liên kết trực tiếp tới cá nhân | Mã hóa ID bằng khóa tham chiếu | Vẫn có thể tái liên kết |
| **Anonymization** | Xử lý để không còn nhận diện theo tiêu chí/bối cảnh áp dụng | Dataset đã đánh giá tái nhận diện | Không tự đạt chỉ bằng hash/mask |
| **Encryption** | Bảo vệ nội dung trước người không có khóa | TLS, encrypted DB field | Người/ứng dụng được giải mã vẫn thấy raw |
| **Access denial** | Không cho đọc/thao tác | 403 hoặc response không chứa record | Không có nghĩa xóa dữ liệu gốc |
| **Aggregation** | Trả thống kê thay bản ghi | Số đơn theo ngày/vùng | Nhóm nhỏ vẫn có thể tiết lộ |

### 4.1. UI masking khác redaction không thể đảo ngược

Một overlay CSS màu đen trên chữ là **biện pháp hiển thị**, có thể bị vô hiệu hóa. Một file PDF dùng hình chữ nhật che text nhưng còn text trong layer/copy-paste không phải bản redaction an toàn. Nếu tài liệu được phát hành, cần công cụ redaction thật, kiểm tra output, metadata, version history và attachments.

### 4.2. Mask không bảo đảm ẩn danh

Ngay cả ******4567, mã đơn hoặc địa chỉ mức quận có thể được liên kết với dữ liệu khác. Đừng tự hạ classification chỉ vì UI hiển thị ít ký tự.

### 4.3. Omit có thể tốt hơn mask

Nếu analyst hoàn toàn không cần số điện thoại, trả maskedPhone vẫn tạo thêm một tín hiệu cá nhân. **Không có field** thường phù hợp minimization hơn khi nhiệm vụ không yêu cầu bất kỳ phần nào của giá trị.

## 5. Chọn mức hiển thị theo công việc và nhãn

UI masking nên dựa trên **nhiệm vụ**, không chỉ dựa vào loại field hoặc chức danh.

Một bảng quyết định minh họa:

| Trường | Support đang xử lý ticket | Giao vận được phân công | Finance đối soát | Operations analyst |
|---|---|---|---|---|
| Order reference | Hiện đúng ticket | Hiện đúng đơn | Hiện trong scope | Mã tổng hợp nếu cần |
| Recipient name | Mask hoặc hiện khi cần | Hiện nếu cần giao | Thường bỏ | Bỏ |
| Recipient phone | Mặc định ẩn phần lớn | Hiện khi cần liên lạc | Bỏ | Bỏ |
| Shipping address | Chỉ thông tin cần để hỗ trợ | Hiện đúng vận đơn active | Bỏ | Chỉ vùng đã tổng hợp |
| Payment credential | Omit/deny | Omit/deny | Không cung cấp raw qua UI thường | Omit/deny |
| Order total | Theo nhiệm vụ cụ thể | Thường bỏ | Hiện trong scope | Tổng hợp |
| Free-text customer note | Omit/review | Chỉ ghi chú cần giao đã kiểm tra | Omit | Omit |

### 5.1. Classification là tín hiệu, không phải quyền

Một field Confidential có thể được hỗ trợ xem masked, giao vận xem raw đúng nhiệm vụ, còn analyst không được xem. **Label mô tả mức bảo vệ; ABAC/RBAC/ReBAC và purpose quyết định hành động.**

### 5.2. C/I/A và UI

- **C (Confidentiality):** cần giảm chi tiết hiển thị hoặc chặn raw access.
- **I (Integrity):** người được xem masked không tự được sửa bản rõ; form edit cần quyền riêng.
- **A (Availability):** hệ thống có thể cần hiển thị trạng thái đủ chính xác để vận hành, không phải luôn che mọi dữ liệu gây gián đoạn nghiệp vụ.

### 5.3. Obligation tags và nguồn dữ liệu

Các tag như personal_contact, financial_reference, credential, regulated_candidate cần được kiểm tra theo chính sách và nghĩa vụ thực. UI masking không thay đánh giá căn cứ/mục đích xử lý, thông báo hoặc nghĩa vụ chia sẻ/xóa.

## 6. Mô hình mức hiển thị (representation policy)

Một mô hình đơn giản:

~~~text
DENY_RECORD
    Không được biết bản ghi tồn tại.

OMIT_FIELD
    Được xem record nhưng không nhận field này.

MASKED
    Chỉ nhận biểu diễn đã giảm dữ liệu.

DERIVED
    Chỉ nhận giá trị tính toán đủ cho mục đích.

RAW
    Nhận giá trị bản rõ, có thể cần JIT approval.

REDACTED_DOCUMENT
    Nhận bản tài liệu đã xóa nội dung đúng cách.
~~~

### 6.1. Mỗi action cần quyền riêng

| Action | Ví dụ | Quy tắc |
|---|---|---|
| VIEW_MASKED | Xem bốn số cuối phone | Không tự cho phép raw |
| REVEAL_RAW | Bấm hiện số đầy đủ | Quyền/purpose/case/TTL riêng |
| COPY_MASKED | Copy giá trị đã che | Không lấy raw từ state |
| COPY_RAW | Copy bản rõ khi cần | Quyền riêng hoặc bị cấm theo policy |
| EXPORT | Tải CSV/Excel | Quyền bulk, người nhận và retention riêng |
| PRINT | In trang/tài liệu | Không dùng quyền VIEW để ngầm cho raw |
| SEARCH/FILTER | Tìm theo số điện thoại | Xem nguy cơ suy ngược, không tự cho phép |
| UPDATE | Sửa contact | Xác minh và audit nghiệp vụ riêng |
| SCREEN_SHARE | Trình chiếu giao diện | Không được coi là hình thức chia sẻ không cần review |

### 6.2. Sai record scope thì không trả masked

Một agent tenant A không được nhận masked phone của đơn tenant B. Thông tin “đơn tồn tại, bốn số cuối là 4567” vẫn là thông tin. **Record authorization phải diễn ra trước field masking.**

### 6.3. Cùng field, nhiều representations

Không cần lưu nhiều bản raw và masked tùy role. Có thể giữ nguồn trong kho được bảo vệ và tạo projection tại server cho từng use case; với performance cần xem cache, purpose và policy version.

## 7. Phone masking: quy tắc và rủi ro

Phone là ví dụ dễ học nhưng không đơn giản nếu có đầu số quốc gia, extension, Unicode, khoảng trắng hoặc chuỗi ngắn.

### 7.1. Ví dụ biểu diễn

~~~text
Input (giả lập): +84 90 123 4567
Output A:        ********4567
Output B:        +84 *** *** 4567
Output C:        Số liên hệ đã được xác minh
Output D:        [Không hiển thị]
~~~

Các chiến lược có mục đích khác nhau: A/B cho xác nhận phần cuối, C khi chỉ cần trạng thái, D khi người dùng không có nhiệm vụ liên quan.

### 7.2. Quyết định độ dài hiển thị

Không có quy tắc phổ quát “bốn số cuối luôn an toàn”. Nếu một nhóm chỉ có vài người và người xem biết bốn số cuối, dữ liệu vẫn có thể liên kết với cá nhân. Cần đánh giá mục đích, rủi ro và người nhận.

### 7.3. Chuẩn hóa trước khi che

Nếu policy yêu cầu che dựa trên chữ số, phải xác định canonical phone representation, dấu +, khoảng trắng, dấu ngoặc, extension và Unicode digits. Không dùng một phép cắt chuỗi mù quáng cho mọi quốc gia.

### 7.4. Masking output không nên trở thành source of truth

Đừng lưu ******4567 đè lên rawPhone trong database gốc. Giữ raw trong vùng được bảo vệ theo purpose/retention; masked value là **representation**, không phải bản thay thế để đối soát hoặc giao vận khi cần full contact.

### 7.5. Short/invalid phone

Nếu giá trị chỉ có ba ký tự hoặc không parse được, **không fallback về raw** để “giúp debug”. Có thể trả trạng thái unavailable/invalid và workflow kiểm tra riêng theo quyền.

## 8. Email, địa chỉ và identifier masking

### 8.1. Email

Ví dụ an.nguyen@example.test có thể hiển thị a***@example.test, a***@e***.test hoặc “đã đăng ký email” tùy use case. Domain có thể tiết lộ tổ chức; local part ngắn có thể bị lộ hết nếu giữ đầu/cuối; IDN/Unicode và cộng alias cần quy tắc rõ.

### 8.2. Địa chỉ

Địa chỉ là dữ liệu có cấu trúc nhưng thường được nhập dạng free text. Nếu người xem chỉ cần khu vực, nên **chọn các field khu vực đã được duyệt** ở server, không cắt vài ký tự của chuỗi địa chỉ.

Ví dụ:

~~~text
Full address:
  Số 12, Đường Mẫu, Quận A, Thành phố B

Support view:
  Quận A, Thành phố B

Analytics view:
  Vùng đã gộp theo chính sách

Unassigned user:
  Không có quyền xem record
~~~

### 8.3. Identifier và reference

Một mã khách dạng ngắn có thể là định danh trực tiếp trong doanh nghiệp. Che thành ****2048 không tự làm vô danh. Nếu UI chỉ cần khả năng điều hướng, cân nhắc opaque reference có quyền server-side; reference có thể vẫn liên kết với cá nhân.

### 8.4. Thông tin tài chính

Một số tài khoản có thể hiển thị đuôi bốn số khi cần xác minh. **Payment credential, mã CVV/CVC, khóa riêng, mật khẩu, access token** thường không nên được trả tới UI chỉ để masking. Đánh giá luật/ngành liên quan theo hoạt động thực tế; “che phần lớn” không phải giấy phép lưu hoặc phát các secret bị cấm.

### 8.5. Free text

Một đoạn ghi chú có thể chứa địa chỉ, số điện thoại, tên người và bí mật. Che bằng regex ở browser có false negatives/positives; khi cần phát bản redacted, dùng pipeline đáng tin và review độ bao phủ. Với dữ liệu quá rủi ro hoặc không phân loại được, **omit/review** thường an toàn hơn đoán.

## 9. Thiết kế nút Reveal/Unmask có kiểm soát

Một nhu cầu hợp lệ: operator được giao đơn đang hoạt động phải gọi khách. Giao diện có thể hiển thị masked trước, cho phép **reveal** sau khi backend xác minh quyền cụ thể.

Luồng minh họa:

~~~mermaid
flowchart TD
    A["UI receives masked DTO only"] --> B["User requests Reveal"]
    B --> C["Backend authenticate user and session"]
    C --> D["Verify tenant, active assignment, purpose, label"]
    D --> E{"Raw access permitted now?"}
    E -->|No / Unknown| F["Deny, keep masked"]
    E -->|Needs approval| G["JIT approval / verification"]
    G --> D
    E -->|Yes| H["Return scoped raw value over protected channel"]
    H --> I["UI transiently displays raw"]
    I --> J["Hide on action, expiry, role or view change"]
    J --> K["Discard transient reference and invalidate relevant cache"]
    D --> L["Metadata-only decision audit"]
    H --> L
~~~

### 9.1. Quyền hiển thị ban đầu khác quyền reveal

Một endpoint cho VIEW_MASKED không tự cho REVEAL_RAW. Khi reveal, cần kiểm tra:

- Actor, session, tenant, role và trạng thái.
- Bản ghi đúng assignment/case active.
- Field-level label và purpose cụ thể.
- Có quyền raw cho hành động này không?
- Có approval/JIT hoặc giới hạn thời gian bắt buộc không?
- Có thiết bị/kênh hoặc rủi ro ngữ cảnh cần xem không?
- Người nhận thực là client nào; có provider/iframe/integration không?
- Audit nào cần và TTL hiển thị ra sao?

### 9.2. Không dựa vào “mật khẩu UI” do client xác nhận

Một checkbox “Tôi được phép xem” hoặc một state localStorage isSupervisor=true không tạo authorization. Server phải xác minh danh tính và thẩm quyền từ nguồn đáng tin.

### 9.3. Request riêng cho raw

Có thể thiết kế API riêng như POST /orders/{ref}/contact:reveal (tên minh họa) với hành động REVEAL_RAW, không trả raw trong response danh sách. Dùng phương thức và controls phù hợp để hạn chế cache và lộ request trong link/history.

### 9.4. Bản rõ trên client vẫn có thể bị sao chép

Sau khi reveal, raw value đã vào browser của người có quyền. Dù UI tự hide sau 30 giây, dữ liệu có thể còn trong memory, screenshot, extension, clipboard hoặc DevTools đã mở. **TTL UI không bảo đảm thu hồi tuyệt đối bản rõ đã được cấp**. Vì vậy, việc cấp raw phải có căn cứ và cần hạn chế nơi nhận.

## 10. UI states cho masked, revealed, denied và lỗi

Một thành phần UI nên có trạng thái rõ ràng:

~~~text
HIDDEN / OMITTED
  Không có quyền hoặc không cần field.

MASKED
  Có quyền xem biểu diễn đã giảm dữ liệu.

REVEAL_AVAILABLE
  Có thể yêu cầu xem bản rõ theo policy, chưa cấp raw.

REVEAL_PENDING
  Đang xác minh quyền / JIT / loading.

REVEALED
  Đã nhận raw hợp lệ trong phạm vi, đang hiển thị.

REVEAL_EXPIRED
  Hết hạn hoặc quyền bị thu hồi, trả về masked.

REVEAL_DENIED
  Quyền không đủ hoặc policy không cho phép.

REVEAL_ERROR
  Có lỗi kỹ thuật; không fallback raw.
~~~

### 10.1. Loading không làm lộ thông tin

Không render raw value trước rồi đè skeleton/mask sau. Chỉ render dữ liệu đã được cấp; khi đang loading, giữ masked text.

### 10.2. Bị từ chối không nên tiết lộ thông tin thêm

Thông báo như “Bạn không có quyền xem số 0901234567” tự làm lộ raw. Nên dùng “Bạn không có quyền xem thông tin này” hoặc code phù hợp, không đưa giá trị nhạy cảm vào lỗi.

### 10.3. Không tự lưu raw sau khi đổi màn hình

Khi chuyển record, tenant, role, tab hoặc logout, component cần clear raw state và không reuse kết quả cũ. Cần kiểm tra unmount/remount và back/forward navigation.

### 10.4. Không ghi trạng thái revealed vào URL

URL query, fragment và navigation history có thể được log, lưu ở analytics và dùng trong screenshot. Không đưa raw phone/email/token hoặc reveal grant vào URL.

## 11. Accessibility: masking phải dùng được với screen reader và bàn phím

Một UI có thể che đúng nhưng không dùng được với người sử dụng assistive technology nếu:

- Nút reveal không có accessible name.
- Màu sắc là tín hiệu duy nhất cho masked/revealed.
- Dấu sao bị screen reader đọc gây khó hiểu.
- Nút tự hide làm mất focus đột ngột.
- Tooltip chỉ xuất hiện khi hover, không dùng bằng keyboard.
- Text dài bị cắt nhưng không có thông báo trạng thái.

### 11.1. Nhãn và trạng thái dễ hiểu

Ví dụ nhãn:

~~~text
Số điện thoại: đã ẩn một phần, kết thúc bằng 4567.
Nút: Yêu cầu hiển thị số điện thoại đầy đủ.
Khi bật: Đang hiển thị số điện thoại đầy đủ.
Khi hết hạn: Đã ẩn lại số điện thoại.
~~~

Không nhất thiết đọc to toàn bộ raw phone qua screen reader. Nếu người dùng có quyền và cần sử dụng bằng assistive technology, phải cân đối tính truy cập với nguy cơ **người khác nghe được**; có thể cung cấp chế độ có kiểm soát theo thiết kế trải nghiệm.

### 11.2. Không dùng aria-hidden làm hàng rào bảo mật

Ẩn node khỏi accessibility tree không xóa text khỏi DOM. Screen reader có thể không đọc nhưng DevTools/JS vẫn thấy. **ARIA điều khiển khả năng tiếp cận, không phải quyền truy cập dữ liệu**.

### 11.3. Keyboard interactions

- Nút reveal phải thao tác được bằng bàn phím.
- Focus không nhảy bất ngờ sau reveal/hide.
- Có trạng thái disabled/loading rõ.
- Có thể hide lại bằng nút riêng.
- Trạng thái bị thu hồi/expired được thông báo theo mức phù hợp.

### 11.4. Copy dành cho người dùng assistive technology

Nếu UI có nút Copy masked, nội dung clipboard phải đúng giá trị masked; accessible label nên nói rõ “Sao chép số đã che”, không gây hiểu lầm rằng đã copy bản rõ.

## 12. HTML/CSS blur, font, overlay và các cách che sai ranh giới

Các kỹ thuật sau có thể hữu ích về **hiệu ứng trình bày** nhưng không phải cơ chế chặn truy cập:

| Kỹ thuật | Vì sao không bảo vệ raw data |
|---|---|
| CSS filter: blur() | Text vẫn có thể nằm trong DOM/state/response |
| Dấu chấm che bằng pseudo-element | Raw text có thể ở phần tử bên dưới |
| text-security / password font | Không loại nội dung khỏi network/state |
| display:none / visibility:hidden | Chỉ ẩn render, dữ liệu vẫn có thể tồn tại |
| aria-hidden=true | Chỉ ảnh hưởng accessibility tree |
| React conditional rendering với raw state | Raw value đã ở JS memory |
| Input type=password | Che UI, value vẫn có thể bị script/extension hoặc thao tác nhập liên quan truy cập |
| Thay màu chữ trùng nền | Giá trị vẫn chọn/copy hoặc trong DOM |
| Truncate bằng CSS ellipsis | String nguyên có thể ở DOM và title attribute |
| Tooltip chứa raw | Hover/focus hoặc DOM inspection có thể lộ |
| Client regex redaction | Raw đã được gửi, regex có thể bỏ sót |

### 12.1. Ví dụ sai

~~~jsx
function PhoneCell({ phone }) {
  return (
    <span className="blurred">
      {phone}
    </span>
  );
}
~~~

Nếu phone đến từ API, người không có quyền bản rõ vẫn có thể thấy nội dung qua DevTools. CSS chỉ giảm khả năng nhìn từ xa.

### 12.2. Sửa theo data contract

~~~jsx
function PhoneCell({ maskedPhone }) {
  return <span>{maskedPhone}</span>;
}
~~~

Dù tốt hơn ở client, **server còn phải xác minh record/field permission và chỉ trả maskedPhone**, không song song trả rawPhone trong hidden property.

### 12.3. Placeholder không phải dữ liệu giả hợp lệ

Một giao diện có thể hiển thị “••••” để nói dữ liệu được ẩn. Không nên gửi các dấu sao này vào thao tác UPDATE, vì có thể overwrite giá trị gốc. Cần tách **display representation** khỏi **edit command**, và tránh đưa masked text trở lại backend như giá trị raw.

## 13. Kiến trúc API: masked DTO, field policy và audit

Một kiến trúc có thể gồm:

~~~mermaid
flowchart LR
    A["Verified user / session"] --> B["API PEP: record + action check"]
    C["Data labels, purpose, assignment"] --> D["PDP / policy evaluation"]
    B --> D
    D --> E["Approved field actions"]
    E --> F["Trusted query with row scope"]
    F --> G["Mask, omit or derive on server"]
    G --> H["Strict response DTO + schema validation"]
    H --> I["Browser receives only allowed values"]
    B --> J["Minimal decision audit"]
    D --> J
~~~

### 13.1. Trả type phản ánh representation

Ví dụ:

~~~json
{
  "orderRef": "ORD-DEMO-2048",
  "contact": {
    "representation": "MASKED",
    "display": "******4567",
    "revealAvailable": true
  }
}
~~~

Không cho response ở chế độ MASKED chứa một trường phụ raw, token reversible, fullValue hoặc debugValue. revealAvailable là tín hiệu UI được server xác định, **không phải lời hứa quyền reveal sẽ luôn còn hiệu lực**.

### 13.2. Không serialize domain entity trực tiếp

Domain entity thường chứa nhiều trường cho nghiệp vụ khác. Trả entity qua JSON có thể làm rò trường mới khi schema thay đổi. Dùng DTO allowlist theo use case và field policy để kiểm tra.

### 13.3. Cache phải theo view profile

Một response raw của operator không nên phục vụ support masked chỉ vì cùng orderRef. Cache response phải gắn với tenant, scope, purpose, field profile, policy version và TTL phù hợp; hoặc tách không cache raw.

### 13.4. Error handling cũng thuộc data contract

Không trả stack trace, raw SQL bind values hoặc full customer entity khi serializer/policy lỗi. Một lỗi masking nên trả trạng thái an toàn, không dùng raw value làm fallback.

## 14. Nhãn, mục đích, role và mối quan hệ bản ghi

Một công thức khái niệm:

~~~text
Allowed display representation =
    verified subject
  AND approved task purpose
  AND authorized record relationship / tenant
  AND field label and obligations
  AND allowed action and recipient
  AND current session / workflow conditions

If no authorized record:
    DENY_RECORD

If record allowed but field not needed:
    OMIT_FIELD

If partial recognition is enough:
    MASKED or DERIVED

If full value is needed and separately authorized:
    RAW with controls
~~~

### 14.1. Label không tự nói bốn số cuối cần hiển thị

CONFIDENTIAL cho biết mức bảo vệ; policy theo use case quyết định MASK_LAST_4, OMIT hay RAW. Một nhãn Internal có thể vẫn không được phát cho tenant khác.

### 14.2. Role không tự xác định bản ghi

Role SUPPORT có thể đọc dữ liệu đúng ticket được giao, không phải mọi đơn trên hệ thống. Role ADMIN cũng không tự được phép xem bản rõ vì có quyền vận hành cluster.

### 14.3. Purpose cần từ workflow đáng tin

Client thêm purpose=SECURITY_INVESTIGATION vào query string không tạo quyền. Backend phải xác định mục đích từ nhiệm vụ/case/assignment và kiểm tra thẩm quyền.

### 14.4. Thời hạn và thu hồi

Ticket đóng, giao vận kết thúc, account bị vô hiệu hóa hoặc label tăng mức có thể thay đổi quyền; response và reveal endpoint phải revalidate, không dựa vào state cached từ trước.

## 15. Policy-as-code minh họa cho UI masking

Mẫu YAML sau thể hiện chính sách **đã định nghĩa nhưng chưa được phê duyệt**; đây không phải schema bắt buộc của Spring Security hoặc bất kỳ công cụ nào.

~~~yaml
policy_id: UI-MASKING-EXAMPLE
version: 1
state: illustrative_not_approved
owner_role: contact_data_owner

defaults:
  unknown_field: omit_and_review
  unknown_label: deny_or_hold
  unauthenticated: deny
  unverified_record_scope: deny
  raw_on_mask_failure: prohibit
  log_raw_values: prohibit
  ui_hidden_property_as_security: prohibit
  browser_persistent_raw_storage: prohibit
  bulk_export_requires_separate_permission: true

trusted_context:
  - verified_principal
  - active_tenant_membership
  - current_record_assignment
  - approved_workflow_purpose
  - data_asset_and_field_labels
  - policy_version
  - action_and_recipient

profiles:
  support_assigned_ticket:
    purpose: RESOLVE_ASSIGNED_TICKET
    actor_role: CUSTOMER_SUPPORT
    record_relation: assigned_active_ticket_order
    channel: MANAGED_SUPPORT_PORTAL
    fields:
      order_ref: emit
      status: emit
      recipient_name: mask_when_needed
      recipient_phone: mask_last_four
      shipping_address: omit_by_default
      payment_secret: deny
      free_text_notes: omit_or_review
    reveal:
      recipient_phone:
        requires_separate_permission: true
        allowed_only_when: active_ticket_business_need
        max_display_duration: approved_short_duration
        audit_metadata: required
    export_raw: deny

  assigned_delivery:
    purpose: FULFILL_ASSIGNED_DELIVERY
    actor_role: DELIVERY_OPERATOR
    record_relation: assigned_active_delivery
    channel: APPROVED_DELIVERY_APP
    fields:
      order_ref: emit
      status: emit
      recipient_phone: raw_when_necessary
      shipping_address: raw_when_necessary
      payment_secret: deny
    raw_display:
      expires_with_assignment: true
      audit: required
    bulk_export: deny

  operations_reporting:
    purpose: DELIVERY_PERFORMANCE_REPORTING
    actor_role: APPROVED_ANALYST
    fields:
      report_day: emit
      aggregated_region: emit_after_inference_review
      delivery_count: emit_after_inference_review
      recipient_phone: omit
      shipping_address: omit
    raw_reveal: deny
    raw_export: deny

ui_obligations:
  - no_raw_value_in_initial_masked_response
  - no_raw_value_in_dom_or_tooltip_before_reveal
  - no_raw_value_in_analytics_or_apm
  - do_not_place_raw_in_url
  - typed_display_representation
  - accessible_state_labels
  - clear_transient_raw_on_hide_or_expiry
  - check_clipboard_and_print_paths
  - enforce_server_side_reveal_and_record_scope

lifecycle:
  retention_policy_reference: approved_by_purpose
  track_raw_downloads_and_copies: true
  deletion_state_check_on_restore: true

review_triggers:
  - new_sensitive_field
  - new_frontend_or_mobile_client
  - new_output_channel
  - assignment_or_role_changes
  - field_classification_changed
  - policy_or_privacy_requirement_changed
  - new_analytics_or_session_replay_sdk
  - new_vendor_or_ai_provider
~~~

### 15.1. Policy không tự mask dữ liệu

Một file YAML không bảo vệ nếu API vẫn trả full JSON. PEP phải gọi policy, truy vấn đúng scope, transform trên server, kiểm tra output keys và ngăn bypass qua export/GraphQL/BI.

### 15.2. Không sử dụng label downgrade để tránh masking

Nếu một field Confidential thực sự cần dùng bản rõ cho nhiệm vụ, giải quyết bằng **controlled raw access** chứ không đổi nhãn toàn bộ source xuống Internal.

## 16. React/TypeScript: mô hình dữ liệu chỉ chứa masked value

Một frontend an toàn hơn về kiến trúc sử dụng discriminated union type theo representation.

~~~typescript
type MaskedContact = {
  representation: "MASKED";
  display: string;
  revealAvailable: boolean;
};

type OmittedContact = {
  representation: "OMITTED";
};

type ContactView = MaskedContact | OmittedContact;

type SupportOrderDto = {
  orderRef: string;
  status: string;
  contact: ContactView;
};

function ContactDisplay(props: { contact: ContactView }) {
  if (props.contact.representation === "OMITTED") {
    return <span>Không hiển thị thông tin liên hệ</span>;
  }

  return (
    <span aria-label="Số liên hệ đã ẩn một phần">
      {props.contact.display}
    </span>
  );
}
~~~

Đây là ví dụ TSX trong code fence. React cần pipeline compile tương thích. Điểm quan trọng là **type ở client không có rawPhone trong masked DTO**, nhưng vẫn phải kiểm tra payload thực từ server, không tin type system sẽ loại field dư trong JSON runtime.

### 16.1. Chặn lỗi khi API thêm raw property

TypeScript structural typing không xóa property thừa trong object nhận từ JSON. Nếu response là:

~~~json
{
  "contact": {
    "representation": "MASKED",
    "display": "******4567",
    "rawPhone": "0901234567"
  }
}
~~~

thì rawPhone vẫn đã tới client dù TS interface không khai báo. Cần **server response allowlist**, runtime contract checks/test và giám sát schema drift.

### 16.2. Phân biệt display với edit

Không dùng masked string làm initial value rồi gửi nguyên lại qua PUT/PATCH:

~~~text
GET response: "******4567"
User chỉnh một trường khác.
PUT body: recipient_phone = "******4567"  <-- có nguy cơ ghi hỏng
~~~

Form nên có field update command riêng: **không gửi recipient_phone nếu không đổi**; khi đổi, cần quyền UPDATE và validation/correction thích hợp.

### 16.3. Không dùng regex ở frontend làm chính sách chính

Nếu frontend thấy raw và tự slice/mask, việc hạn chế hiển thị không bảo vệ khỏi DevTools. Frontend helper chỉ nên dùng để format **giá trị đã được phép đến client**, không thay field-level authorization.

## 17. Pseudocode của server: chọn representation an toàn

~~~text
function readSupportOrder(actor, requestedOrderRef):
    principal = verifyAuthenticatedPrincipal(actor)
    purpose = resolveApprovedWorkflow(principal, "SUPPORT_TICKET")

    if purpose is unavailable:
        return DENY

    recordScope = resolveActiveTicketAndTenantScope(
        principal,
        requestedOrderRef
    )

    if recordScope is not verified:
        return DENY_RECORD

    labels = loadCurrentLabelsAndFieldTags(requestedOrderRef)
    decision = evaluateFieldPolicy(
        principal,
        recordScope,
        labels,
        action=VIEW_MASKED,
        purpose=purpose
    )

    if decision is Indeterminate or Deny:
        return DENY_OR_HOLD

    sourceFields = decision.minimumFieldsNeededForOutput()
    row = repository.findWithinVerifiedScope(
        recordScope,
        sourceFields
    )

    masked = trustedTransformToApprovedDto(row, decision)
    assert masked.hasOnlyAllowedOutputKeys()
    assert masked.containsNoRawRestrictedField()

    auditDecisionMetadataOnly(
        principal.role,
        requestedOrderRef,
        decision.policyVersion,
        action=VIEW_MASKED
    )

    return masked
~~~

### 17.1. “Has no raw field” cần kiểm tra theo schema, không chỉ regex

Một chuỗi ngẫu nhiên có thể trông như số điện thoại. Cơ chế chính cần dựa vào **field allowlist và path-level transformations**, cộng kiểm tra DLP/content như lớp bổ sung. Không phụ thuộc hoàn toàn vào một hàm scan text.

### 17.2. Không query toàn bộ hàng khi chỉ cần ít trường

Projection ở repository giúp giảm raw data trong memory, trace và serializer. Nếu muốn display MASK_LAST_4, một số nền tảng cho phép transform trong DB/view được bảo vệ, nhưng cần kiểm tra ngữ nghĩa và quyền tại source.

### 17.3. Policy phải xét nguồn bản ghi

Bộ chọn recordScope cần truy từ nguồn assignment có thẩm quyền. Không lấy nguyên tenantId/orderOwner do client truyền rồi coi là đúng.

## 18. Java/Spring Boot: masked DTO cho nhân viên hỗ trợ

Các kiểu và service dưới đây minh họa cách tách **record authorization** với **masking/output contract**. Chúng chưa cấu thành ứng dụng chạy độc lập; cần cấu hình Spring Security, repository, validation và test đầy đủ.

### 18.1. Response DTO

~~~java
public record SupportOrderView(
    String orderRef,
    String deliveryStatus,
    String maskedRecipientPhone
) {}
~~~

Không có paymentSecret hoặc rawPhone. Việc đặt tên maskedRecipientPhone giúp tránh hiểu nhầm đây là số đầy đủ.

### 18.2. Contract của record authorization và repository

~~~java
public record VerifiedActor(
    String principalId,
    String tenantId,
    String role
) {}

public interface SupportTicketAuthorizer {
    boolean mayViewMaskedContact(
        VerifiedActor actor,
        String ticketRef,
        String orderRef
    );
}

public record MinimalContactRow(
    String orderRef,
    String deliveryStatus,
    String recipientPhone
) {}

public interface SupportOrderRepository {
    MinimalContactRow findTicketOrderWithinTenant(
        String tenantId,
        String ticketRef,
        String orderRef
    );
}

public interface PhoneMaskingPolicy {
    String maskForSupport(String rawPhone);
}
~~~

Repository phải kiểm tra **tenant, ticket/order relationship và trạng thái assignment** trong scope tin cậy; việc gọi hàm mayViewMaskedContact trước khi query không thay điều kiện WHERE an toàn nếu assignment thay đổi đồng thời.

### 18.3. Service và cách từ chối khi masking lỗi

~~~java
import org.springframework.stereotype.Service;

@Service
public final class SupportMaskedContactService {
    private final SupportTicketAuthorizer authorizer;
    private final SupportOrderRepository repository;
    private final PhoneMaskingPolicy masking;

    public SupportMaskedContactService(
        SupportTicketAuthorizer authorizer,
        SupportOrderRepository repository,
        PhoneMaskingPolicy masking
    ) {
        this.authorizer = authorizer;
        this.repository = repository;
        this.masking = masking;
    }

    public SupportOrderView readForTicket(
        VerifiedActor actor,
        String ticketRef,
        String orderRef
    ) {
        if (!authorizer.mayViewMaskedContact(
            actor, ticketRef, orderRef
        )) {
            throw new SecurityException("ACCESS_DENIED");
        }

        MinimalContactRow row =
            repository.findTicketOrderWithinTenant(
                actor.tenantId(), ticketRef, orderRef
            );

        if (row == null) {
            throw new SecurityException("NOT_FOUND_OR_DENIED");
        }

        String masked = masking.maskForSupport(
            row.recipientPhone()
        );

        if (masked == null || masked.isBlank()) {
            throw new SecurityException("MASKING_UNAVAILABLE");
        }

        return new SupportOrderView(
            row.orderRef(),
            row.deliveryStatus(),
            masked
        );
    }
}
~~~

**Không log row, phone hoặc nguyên exception kèm raw value**. PhoneMaskingPolicy phải được triển khai theo định dạng, type và mục đích đã phê duyệt, có test cho null/short/Unicode; đoạn code này chỉ thể hiện nơi áp kiểm soát.

### 18.4. Những vấn đề cần bổ sung cho production

- Xác thực actor từ security context thay vì request body.
- Tenant isolation/record relationship ở query/transaction.
- Field label, purpose và người nhận từ nguồn policy tin cậy.
- Tách VIEW_MASKED và REVEAL_RAW.
- Trạng thái ticket thay đổi, concurrency/TOCTOU.
- DTO serializer strict và exception mapping không rò dữ liệu.
- Rate limiting, pagination, multi-record/bulk API riêng.
- Caching theo profile/policy hoặc không cache raw.
- Logging/APM ở cả success, failure, retry.
- Data retention, xóa và downstream lineage.

## 19. SQL: chỉ truy vấn trường cần để tạo masked view

Nếu service xử lý contact đúng scope, không nhất thiết truy vấn toàn bộ bảng.

~~~sql
SELECT
    o.order_ref,
    o.delivery_status,
    o.recipient_phone
FROM orders o
WHERE o.tenant_id = :verified_tenant_id
  AND o.order_ref = :requested_order_ref
  AND EXISTS (
      SELECT 1
      FROM support_ticket_assignments t
      WHERE t.order_id = o.id
        AND t.ticket_ref = :verified_ticket_ref
        AND t.assignee_id = :verified_actor_id
        AND t.state = 'ACTIVE'
  );
~~~

Bộ lọc tenant và assignment phải được gắn từ verified identity/workflow, không tin client tự chọn. Nếu database có chức năng mask trong view/function phù hợp, có thể giảm raw value phải di chuyển đến ứng dụng, nhưng cần xem quyền của function, collations, Unicode, query plan và consistency.

### 19.1. LIMIT không thay bảo mật

SELECT ... LIMIT 1 trên toàn tenant vẫn có thể trả record không được phép. Phải có WHERE đúng scope và projection.

### 19.2. Data masking trong database không tự cấp quyền

Một DB view chỉ trả masked phone nhưng chứa mọi tenant vẫn không phù hợp. Cần row authorization và action policy ngay ở boundary.

### 19.3. Tránh SQL logs chứa bind values

Không ghi raw phone, token hoặc toàn bộ row trong debug/tracing. Thống kê rows/latency và query template thường đủ cho observability thông thường.

## 20. Reveal API: server phải cấp raw theo action mới

Một thao tác reveal không nên chỉ chuyển biến CSS isMasked=false nếu raw value vốn đã có trong client.

### 20.1. Mẫu request minh họa

~~~http
POST /api/orders/ORD-DEMO-2048/contact:reveal HTTP/1.1
Content-Type: application/json

{
  "ticketRef": "TICKET-DEMO-12",
  "reasonCode": "CUSTOMER_CALLBACK"
}
~~~

Trong thực tế, ticketRef và reasonCode từ client cần được xác minh với active workflow; không coi reasonCode tự khai là căn cứ cấp quyền.

### 20.2. Response có scope và TTL

~~~json
{
  "representation": "RAW",
  "value": "0901234567",
  "expiresAt": "2026-11-30T08:30:30Z",
  "decisionRef": "REVEAL-DEMO-2048"
}
~~~

Hệ thống phải áp authentication, CSRF controls phù hợp cơ chế session, record/field authorization, approval/JIT khi yêu cầu, rate/abuse detection và audit metadata.

### 20.3. TTL là một phần điều khiển UI, không là cryptographic revocation

Client có thể ẩn giá trị vào expiresAt, nhưng không thể bảo đảm mọi bản sao raw đã bị xóa khỏi trí nhớ người xem, screenshot, DevTools hoặc extension. Đó là lý do **cấp quyền raw phải rất hẹp**.

### 20.4. HTTP caching

Với raw reveal, nên đánh giá Cache-Control: no-store và các biện pháp tương ứng theo stack; nhưng **no-store không tự vô hiệu hóa mọi proxy hoặc phần mềm giám sát**. Cần kiểm tra thực tế cache, service worker, CDN, error reporter và lịch sử điều hướng.

## 21. Browser storage, DOM, DevTools và service worker

Một UI có thể che hiển thị nhưng để lại raw ở nhiều nơi:

| Nơi | Cơ chế rủi ro | Biện pháp |
|---|---|---|
| **HTTP response** | Raw tới mọi client gọi endpoint | Server-side DTO/masking |
| **React state/context** | Raw tồn tại sau khi UI che lại | Chỉ nhận raw khi reveal được duyệt, clear sớm |
| **DOM/hidden input** | Text tồn tại dù display:none | Không render raw trước khi được phép |
| **data-* attributes** | Raw trong HTML attributes | Chỉ dùng safe reference |
| **Tooltip/title/aria-label** | Raw lộ khi hover/assistive tech | Không chứa raw ngoài quyền |
| **localStorage** | Persist qua tab/reload, script đọc được | Không lưu raw contact |
| **sessionStorage** | Persist trong phiên/tab theo đặc tính | Không mặc định lưu raw |
| **IndexedDB** | Offline cache có thể chứa raw lâu | Offline policy và encrypted design nếu được phép |
| **Service worker/cache API** | Cache response hoặc assets | Bypass/no-store rules và testing |
| **Browser history/URL** | URL bị log và chia sẻ | Không đặt raw trong URL |
| **Error boundary/reporting** | Tự serialize component state | Sanitize telemetry ở nguồn |
| **React DevTools** | Có thể thấy props/state | Không giữ raw cho người chỉ được masked |
| **Browser extension** | Có thể đọc trang theo quyền cấp | Không coi client là boundary bảo mật tuyệt đối |

### 21.1. DOM masking khác data minimization

Đổi innerText sang ******4567 sau render không xóa raw khỏi runtime. Nếu raw không cần cho tính năng, **không gửi raw**.

### 21.2. Không đặt giá trị trong custom HTML attribute

~~~jsx
// Sai: raw vẫn nằm trong HTML/DOM, dù text đã che.
<span data-raw-phone={phone}>******4567</span>
~~~

Thay bằng metadata được phép, ví dụ recordRef được cấp theo scope. Ngay cả recordRef có thể liên kết tới người nên không đưa tùy tiện vào mọi tracker.

### 21.3. Client-side state không thể coi là xóa an toàn tuyệt đối

Khi hide, clear state giúp giảm thời gian tồn tại trong app, nhưng JavaScript runtime/heap snapshot vẫn có thể giữ copy. Đừng quảng bá một nút “ẩn” thành giải pháp chống đọc dữ liệu đã được cấp.

## 22. Clipboard, context menu, copy/paste và autofill

UI thường có nút Copy hoặc cho chọn text. Nếu label hiển thị masked nhưng hành động Copy lấy raw từ data store, người dùng có thể rò dữ liệu ngoài dự kiến.

### 22.1. Hai kiểu copy phải tách

~~~text
Copy displayed value:
  Copies "******4567"

Copy full value:
  Requires separate permitted action and context,
  may be disabled entirely.
~~~

Nút có nhãn “Copy” mơ hồ có thể dẫn đến kỳ vọng sai. Dùng “Sao chép phần đã che” và “Sao chép số đầy đủ” nếu có quyền/nhu cầu.

### 22.2. Clipboard là bản sao ngoài vùng UI

Sau khi copy raw, clipboard có thể được app khác đọc hoặc lưu trong clipboard history của thiết bị. Không thể bảo đảm xóa mọi bản sao clipboard bằng một timeout JavaScript; cân nhắc không cấp copy raw nếu không cần.

### 22.3. Autofill và password manager

Trường có giá trị nhạy cảm nên được thiết kế để không tự điền/nhớ trái mục đích, nhưng thuộc tính autocomplete không là cơ chế chặn việc người dùng hoặc extension đọc dữ liệu. Khi nhập lại số liên hệ, sử dụng edit workflow riêng với quyền và validation.

### 22.4. Paste masked value về backend

Một bug thường gặp: người dùng mở form từ response masked, sửa status, submit lại toàn object chứa ******4567. Backend ghi dấu sao đè lên phone thật. Cần **PATCH theo field được chỉnh sửa**, không dùng masked string như nguồn dữ liệu hợp lệ.

## 23. Responsive web, mobile app và desktop UI

Masking policy phải nhất quán ở các loại client nhưng **biện pháp hiển thị cụ thể có thể khác**.

### 23.1. Mobile app

Trên thiết bị di động, các bề mặt dễ bỏ sót gồm:

- Notification preview trên màn hình khóa.
- Recent-app snapshot/app switcher.
- Widget, wearable notification hoặc push payload.
- Accessibility service và screen reader.
- Debug/crash reporting SDK và performance monitoring.
- Offline/local database, secure storage và cache.
- Screen recording, screen casting và screenshot.
- Deep links, share sheet, clipboard và download folder.

Nếu push notification chỉ cần báo “Có cập nhật trạng thái đơn”, không nên đưa full phone/address/secret vào push payload để rồi che ở notification renderer. **Payload đã được gửi qua dịch vụ push** nên phải được tối thiểu hóa từ backend.

### 23.2. Snapshot trong app switcher

Một số hệ điều hành hỗ trợ cờ hoặc API che preview nội dung ứng dụng ở các trạng thái nhất định. Cần xem tài liệu từng nền tảng và test bản thực. Chặn preview có thể giảm quan sát ngoài ý muốn, nhưng **không thay quyền truy cập hoặc ngăn mọi cách chụp màn hình**.

### 23.3. Responsive layout

Khi màn hình nhỏ, CSS có thể ẩn cột phone nhưng API vẫn fetch. Nếu mobile view không cần phone, dùng **output profile tối thiểu** ngay ở request/response, không coi display:none là data minimization.

### 23.4. Desktop app và native integrations

Clipboard manager, notification center, file dialog, debug console và crash dumps có thể giữ bản sao. Quyền raw của một desktop app cần phạm vi, kênh, logging và endpoint riêng như các client khác.

## 24. SSR, hydration, HTML source và prefetch

Trong ứng dụng server-side rendering (SSR), dữ liệu có thể xuất hiện trong:

- HTML được render ban đầu.
- Script bootstrap hoặc serialized initial state.
- Data fetching payload để hydration.
- Streaming HTML chunks.
- Prefetch cache, router data và preview metadata.
- Edge cache hoặc CDN.
- Error/diagnostic page.

### 24.1. HTML ban đầu đã chứa raw là rò

Một UI có thể thay số thật bằng ****** sau hydration, nhưng raw đã nằm trong HTML đầu tiên và có thể được “View Source” hoặc edge cache giữ lại. Server render **masked representation từ đầu**, không render raw rồi thay ở client.

### 24.2. Dữ liệu trong script hydration

Ví dụ cần tránh:

~~~html
<script>
  window.__INITIAL_ORDER__ = {
    recipientPhone: "0901234567"
  };
</script>
~~~

Dù component chỉ hiển thị ******4567, rawPhone vẫn nằm trong source. Chỉ serialize DTO phù hợp với quyền người nhận, hoặc bỏ hoàn toàn field không cần.

### 24.3. Prefetch và router cache

Một trang danh sách có thể prefetch trang chi tiết chứa raw trước khi user bấm reveal. Nếu raw chỉ được phép trong workflow có điều kiện, prefetch đó vượt scope. Không tự prefetch raw endpoints hoặc cache quyền theo phiên khác.

### 24.4. Caching tại CDN

Một response đã mask cho support không nên bị phục vụ nhầm cho operator và ngược lại. Với dữ liệu cá nhân nhạy cảm, cần kiểm tra headers, cache key/Vary, authentication boundary và không public-cache responses theo user. No-store có thể thích hợp nhưng phải test hiệu quả thực trong topology.

### 24.5. Bot/link preview

Một URL nội bộ được dán vào chat có thể tạo preview title, snippet hoặc OG image. Preview có thể do bot/third-party service fetch với quyền khác. Không đưa phone/address/raw note vào metadata render, dù text chính đã mask.

## 25. Search, filter, sort và autocomplete có thể làm lộ giá trị ẩn

Một field bị mask trong UI nhưng được dùng trong SEARCH/FILTER có thể tiết lộ thông tin.

### 25.1. Suy ngược qua filter

Nếu không được đọc risk_score nhưng được thử:

~~~text
GET /customers?risk_score_gt=50
GET /customers?risk_score_gt=70
GET /customers?risk_score_gt=80
GET /customers?risk_score_gt=90
~~~

Người gọi có thể suy một record thuộc khoảng nào từ COUNT hoặc danh sách ID. Masking trên cell risk_score không giải quyết kênh suy luận này.

### 25.2. Autocomplete

Một ô tìm kiếm số điện thoại có thể trả gợi ý “0901...4567” hoặc full contact mặc dù bảng kết quả chỉ hiện masked. Suggestion endpoint cần cùng authorization, purpose, field allowlist và giới hạn query.

### 25.3. Sort và order

Sắp xếp theo giá trị chưa được phép đọc có thể tiết lộ thứ tự hoặc phân nhóm. Nếu một field bị ẩn, quyền SORT/FILTER/AGGREGATE không được cấp ngầm qua quyền VIEW record.

### 25.4. Search result snippets và highlights

Search engine có thể đưa đoạn trích free text vào highlight. Cần áp ACL/label ở index/query/output, không chỉ che một cột trong bảng HTML.

### 25.5. Copy/export search results

Một nút “Export all search results” phải tái áp scope và output profile ở server, không sử dụng dữ liệu raw nội bộ của search job. Bulk export là action riêng.

## 26. Tables, pagination, virtualization và cell renderers

Các bảng dữ liệu lớn thường dùng virtualization và grid libraries; các thành phần này có thể giữ toàn bộ records trong client state rồi render một tập cột.

### 26.1. Virtualization không phải minimization

Một grid chỉ render 30 dòng nhưng JS data source chứa 10.000 records raw vẫn là dữ liệu đã được chuyển đến client. Server pagination/filter/projection theo quyền mới giảm tập dữ liệu nhận.

### 26.2. Hidden columns và column chooser

Một bảng có “Hide column” hoặc “Columns settings” thường vẫn giữ raw data của cột ẩn. Nếu một field không được phép, **không đưa field vào dataset của client**; cấm hiển thị bằng UI không đủ.

### 26.3. Sorting và CSV từ grid

Nhiều thư viện có tính năng export tự động lấy **internal row model** chứ không lấy rendered text. Một ô hiển thị ******4567 nhưng CSV chứa 0901234567 là đường rò phổ biến. Export phải gọi server-side endpoint thực thi quyền và schema riêng.

### 26.4. Empty-state và counts

“Có 1 khách trùng số điện thoại” có thể tiết lộ tồn tại của record không thuộc quyền. Record-level authorization phải áp cả count, empty-state, pagination total và tooltip.

### 26.5. Component reuse

Một PhoneCell tái sử dụng ở support, delivery và BI không nên tự chọn quyền dựa trên tên trang. Nó chỉ render representation đã được API phê duyệt; policy thuộc nguồn quyết định đáng tin.

## 27. In ấn, PDF, CSV, XLSX, báo cáo và screenshot

UI masking thường bị bỏ qua khi người dùng xuất hoặc in dữ liệu.

### 27.1. Print CSS không đủ

Nếu trang đã giữ raw trong DOM rồi CSS @media print che nội dung, raw vẫn có thể nằm trong HTML, các export khác hoặc PDF generator. Để phát bản in chính thức, server nên tạo **bản đã giảm dữ liệu theo quyền**.

### 27.2. PDF cần redaction thật khi phát hành

Một PDF có hình chữ nhật đen trên text vẫn có thể chứa text layer, annotation, metadata, attachments hoặc các bản trước trong version history. Phải kiểm tra output sau redaction qua text extraction và visual review bằng công cụ phù hợp. **UI overlay không làm sạch file**.

### 27.3. CSV và Excel

Một nút export có thể tạo:

~~~csv
order_ref,status,masked_phone
ORD-DEMO-2048,IN_DELIVERY,******4567
~~~

Nếu người nhận chỉ được xem masked, export cũng không được chứa cột raw_phone ẩn hoặc worksheet nội bộ. Cần kiểm tra file bytes, hidden sheets, formulas, metadata và export libraries.

### 27.4. Quyền VIEW và EXPORT không đồng nghĩa

Ngay cả khi một delivery operator được quyền xem raw phone trong app để gọi khách, chưa chắc họ được phép tải toàn bộ phone list. Export tạo bản sao có retention và người nhận khác; ABAC cần quyết định action riêng.

### 27.5. Screenshot và screen recording

Khi raw đã được reveal cho người có quyền, app không thể bảo đảm tuyệt đối ngăn chụp/ghi lại. Một số môi trường quản lý thiết bị có controls bổ sung, nhưng chúng không thay authorization và minimization. Tránh lời hứa “không thể chụp màn hình” nếu chưa kiểm chứng trên mọi nền tảng.

## 28. Screen sharing, call center, kiosk và không gian dùng chung

UI masking đặc biệt hữu ích khi nhiều người có thể nhìn màn hình: hỗ trợ trực tiếp, call center, quầy giao dịch, trình chiếu nội bộ hoặc thiết bị dùng chung.

### 28.1. Shoulder surfing

Một người đứng gần có thể đọc dữ liệu nhạy cảm trên màn hình. Mask mặc định và reveal có thời hạn có thể giảm thời gian phơi nhiễm, nhưng cũng cần các biện pháp vật lý/phòng làm việc phù hợp.

### 28.2. Screen-share mode

Một số ứng dụng cung cấp “chế độ chia sẻ màn hình”: mặc định ẩn fields nhạy cảm hoặc ngăn reveal trong phiên share. Tuy nhiên, ứng dụng không phải lúc nào phát hiện mọi loại screen sharing; không xem phát hiện trạng thái share là boundary an toàn.

### 28.3. Kiosk/shared terminal

Cần xem inactivity timeout, logout, auto-hide, xóa state, browser cache, clipboard, local downloads, session lock và quyền quản trị. UI masking không giải quyết session của người dùng trước còn hiệu lực khi người sau sử dụng máy.

### 28.4. Call center và đọc to giá trị

Agent đôi khi cần đọc một phần identifier để xác minh. Nên quy định **phần được phép đọc qua lời nói** và phương thức xác minh an toàn hơn khi có thể. Không phải vì UI cho reveal raw thì agent được đọc to mọi trường cho bất kỳ ai gọi.

## 29. Thiết kế masking phải bảo toàn ngữ nghĩa và chất lượng dữ liệu

Che giá trị không đúng cách có thể khiến người dùng đưa ra quyết định sai.

### 29.1. Phần cuối trùng nhau

Hai người có cùng bốn số cuối có thể cùng hiện ******4567. Không dùng masked phone làm khóa duy nhất cho thao tác merge, chọn người nhận hoặc xác minh danh tính.

### 29.2. Nhầm masked với giá trị thật

Form hiển thị a***@example.test nhưng không ghi “đã che” có thể khiến người dùng nghĩ email bị lỗi và sửa sai. Cần nhãn, trạng thái và hướng dẫn phù hợp.

### 29.3. Không tự mask số liệu nghiệp vụ quan trọng

Một cảnh báo tài chính cần hiển thị số tiền chính xác cho người được phép; che thành ****** có thể làm hỏng thao tác đối soát. Quyền/chi tiết phải gắn với task. Có thể tách view tài chính được phân quyền cao thay vì mask vô điều kiện.

### 29.4. Unicode và ký tự đa byte

Email/name có thể chứa ký tự kết hợp hoặc emoji; việc cắt JavaScript string theo code unit có thể làm hỏng grapheme. Nếu cần mask theo ký tự hiển thị, dùng Unicode-aware segmentation phù hợp thư viện/stack. Test tiếng Việt có dấu, tên ghép, ký tự RTL và các dạng normalization.

### 29.5. Locale và dấu phân cách

Số tài khoản, địa chỉ và phone có thể được format khác nhau theo quốc gia. Một mask chuẩn phải xác định canonical source và display locale, không lấy dấu cách hoặc dấu gạch làm bằng chứng cấu trúc cố định.

### 29.6. Không dùng masked text để đối soát nguồn

Để xác minh độ chính xác hoặc xử lý correction, người có thẩm quyền có thể cần bản gốc trong workflow tin cậy. Không dùng “******4567” làm giá trị chuẩn để so với nguồn.

## 30. Security/privacy review cho nút Reveal

Trước khi thêm nút hiển thị raw value, một privacy review nên trả lời:

1. Vì sao người dùng phải thấy bản rõ thay vì chỉ masked/status?
2. Actor và record scope có thể xác minh ở server không?
3. Có cần ticket, case, JIT approval hoặc bước xác minh bổ sung không?
4. Field có nghĩa vụ xử lý/hiển thị đặc biệt không?
5. Có thể dùng tác vụ thay thế không cần tiết lộ raw, như **click-to-call** qua dịch vụ được kiểm soát, trong phạm vi được phép?
6. Ai là recipient của dữ liệu raw, có SDK/analytics/extension nào nhận bản sao không?
7. Raw được phép hiển thị bao lâu và trong trạng thái UI nào?
8. Có được COPY/PRINT/EXPORT raw không?
9. Nếu quyền bị thu hồi trong lúc reveal, UI/backend hành xử ra sao?
10. Audit cần ghi gì mà không nhân bản bí mật?
11. Rủi ro lộ trong screenshot, screen share, history và clipboard đã được cân nhắc chưa?
12. Có cơ chế kiểm thử ở mobile, web, SSR, offline và error paths không?

### 30.1. Click-to-call là một phương án cần đánh giá

Nếu nhiệm vụ chỉ là gọi khách, ứng dụng có thể điều khiển một dịch vụ gọi trong vùng tin cậy thay vì gửi phone bản rõ vào UI. Nhưng dịch vụ gọi vẫn xử lý dữ liệu cá nhân, cần quyền, purpose, logging, provider review và retention; không tự coi đó là “không xử lý dữ liệu”.

### 30.2. Một bước “confirm” không tạo quyền

Hiện modal “Bạn chắc chắn muốn xem?” có thể giảm thao tác nhầm, nhưng nếu backend không kiểm tra quyền thì đó chỉ là UX friction. Phải có quyết định server-side.

### 30.3. Break-glass khác Reveal thông thường

Truy cập khẩn trong điều tra không nên được cấp bằng một nút show password chung. Cần scope, case ID, thẩm quyền, hạn sử dụng, enhanced audit và hậu kiểm; không hạ classification toàn nguồn.

## 31. React: mô hình reveal tạm thời và xử lý thất bại

Mẫu TSX sau sử dụng server-returned masked value; chỉ gọi endpoint raw sau khi người dùng bấm Reveal. Đây là **mẫu UI minh họa**, cần điều chỉnh security controls, error mapping, HTTP headers và business policies trước production.

~~~tsx
import { useEffect, useRef, useState } from "react";

type MaskedPhone = {
  representation: "MASKED";
  display: string;
  revealAvailable: boolean;
};

type RawRevealResponse = {
  representation: "RAW";
  value: string;
  expiresAt: string;
};

type Props = {
  orderRef: string;
  ticketRef: string;
  contact: MaskedPhone;
};

export function SensitivePhoneDisplay(props: Props) {
  const [raw, setRaw] = useState<string | null>(null);
  const [expiresAt, setExpiresAt] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorCode, setErrorCode] = useState<string | null>(null);
  const timeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const hide = () => {
    if (timeoutRef.current !== null) {
      clearTimeout(timeoutRef.current);
      timeoutRef.current = null;
    }
    setRaw(null);
    setExpiresAt(null);
  };

  useEffect(() => {
    hide();
    return () => {
      if (timeoutRef.current !== null) {
        clearTimeout(timeoutRef.current);
      }
    };
  }, [props.orderRef, props.ticketRef]);

  const reveal = async () => {
    if (!props.contact.revealAvailable || loading) return;

    hide();
    setLoading(true);
    setErrorCode(null);

    try {
      const response = await fetch(
        "/api/orders/" + encodeURIComponent(props.orderRef)
          + "/contact:reveal",
        {
          method: "POST",
          credentials: "same-origin",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            ticketRef: props.ticketRef,
            reasonCode: "CUSTOMER_CALLBACK"
          })
        }
      );

      if (!response.ok) {
        throw new Error("REVEAL_NOT_AVAILABLE");
      }

      const data: RawRevealResponse = await response.json();

      if (data.representation !== "RAW"
          || typeof data.value !== "string") {
        throw new Error("INVALID_RESPONSE");
      }

      const expiryMs = Date.parse(data.expiresAt);
      const remaining = expiryMs - Date.now();

      if (!Number.isFinite(remaining) || remaining <= 0
          || remaining > 30000) {
        throw new Error("INVALID_EXPIRY");
      }

      setRaw(data.value);
      setExpiresAt(expiryMs);
      timeoutRef.current = setTimeout(hide, remaining);
    } catch (_error) {
      hide();
      setErrorCode("REVEAL_UNAVAILABLE");
    } finally {
      setLoading(false);
    }
  };

  const visibleValue = raw === null
    ? props.contact.display
    : raw;

  return (
    <section aria-label="Số liên hệ">
      <span aria-label={raw === null
        ? "Số điện thoại đã che một phần"
        : "Số điện thoại đầy đủ đang hiển thị"}>
        {visibleValue}
      </span>

      {raw === null && props.contact.revealAvailable && (
        <button type="button" onClick={reveal} disabled={loading}>
          {loading ? "Đang xác minh…" : "Hiển thị số đầy đủ"}
        </button>
      )}

      {raw !== null && (
        <button type="button" onClick={hide}>
          Ẩn số điện thoại
        </button>
      )}

      {expiresAt !== null && (
        <small>Thông tin đầy đủ chỉ hiển thị tạm thời.</small>
      )}

      {errorCode !== null && (
        <p role="status">Không thể hiển thị lúc này.</p>
      )}
    </section>
  );
}
~~~

### 31.1. Giới hạn của ví dụ

- Phải bổ sung CSRF protection phù hợp session và request authentication thực.
- Props orderRef/ticketRef cần được kiểm tra trên server; reasonCode không cấp quyền.
- Cần tránh response raw bị APM/logging/caching capture.
- Client code không thể bảo đảm xóa byte raw khỏi heap.
- Nếu component unmount khi request đang pending, cần AbortController hoặc cơ chế hủy/ignore stale response.
- Nếu user đổi tenant, role, tab, session hoặc page, phải hủy/hide và backend revalidate.
- Đoạn code không áp **visibilitychange**, nên với sản phẩm nhạy cảm cần thêm chính sách hide khi background.
- Thời hạn 30.000 ms là ví dụ UX, không phải ngưỡng bắt buộc của tổ chức.
- Server vẫn phải bảo đảm expiry, quyền và scope; không dựa vào Date.now của client để cấp hoặc thu hồi quyền.

### 31.2. Cần cải tiến chống race

Giả sử user bấm Reveal đơn A rồi chuyển sang đơn B trước khi response đến. Nếu response A được gán vào state B, UI có thể lộ phone sai record. Giải pháp: hủy request, dùng request token/generation và xác minh orderRef hiện hành trước setRaw. Đây là bug UI có hệ quả privacy, cần test.

### 31.3. Tránh raw trong error object

Không log response.json(), request URL có secret, hoặc raw value vào console.error. Một telemetry SDK có thể tự thu error context; test cấu hình và error boundaries.

### 31.4. Xử lý accessibility khi hết hạn

Tự hide không nên làm focus đột ngột hoặc đọc to raw. Cần thông báo trạng thái vừa đủ và cho người dùng biết vì sao số bị ẩn lại, nhưng không vô tình nói số đầy đủ qua aria-live.

## 32. API contract tests và giới hạn của TypeScript type

TypeScript cho static contract ở client; nó không tự biến JSON mạng thành dữ liệu không có trường bị cấm.

### 32.1. Kiểm tra response shape thực

Với endpoint masked, kỳ vọng:

~~~json
{
  "orderRef": "ORD-DEMO-2048",
  "status": "IN_DELIVERY",
  "maskedPhone": "******4567"
}
~~~

Không chỉ assert maskedPhone exists, mà còn assert những đường sau **không có**: recipientPhone, rawPhone, paymentSecret, shippingAddress, hidden nested fields, debug fields và raw data trong headers.

### 32.2. Không để debug serializer leak

Một backend có thể thêm fields: _internal, data, debugPayload, rawEntity vào response khi lỗi. Những path này phải nằm ngoài schema allowlist. API test nên xem cả 4xx/5xx và trace.

### 32.3. Kiểm tra GraphQL theo field resolver

Một API GraphQL chỉ mask recipientPhone ở order query chính có thể để lộ qua customer, nested delivery, exports hoặc fragments. Cần field authorization và response tests mọi đường phổ biến.

### 32.4. Không dùng CSS test làm security test duy nhất

Snapshot test chỉ thấy text ******4567 trong UI là chưa đủ. Phải kiểm tra **network payload và mọi sink**. Nếu response chứa raw nhưng component che đúng, security test phải thất bại.

## 33. Test matrix: từ field đến luồng xử lý

| Kịch bản | Kết quả mong đợi |
|---|---|
| Support đúng ticket xem đơn | Masked phone, chỉ field được duyệt |
| Support sai ticket hoặc tenant | Deny record, không lộ số cuối |
| Operator đúng vận đơn active | Raw đúng trường khi policy cần |
| Operator hết assignment | Reveal bị từ chối hoặc hết hiệu lực |
| Analyst mở bảng BI | Không có phone, kể cả masked nếu không cần |
| User role thấp bấm nút Reveal qua API | Server từ chối |
| Client sửa revealAvailable=true | Không tạo quyền raw |
| Client sửa reasonCode thành SECURITY_AUDIT | Không tạo quyền |
| Masking function lỗi/phone ngắn | Không fallback raw |
| Server thêm rawPhone vào JSON | Schema/test phát hiện |
| UI dùng CSS blur trên raw phone | Test network/state phát hiện raw |
| React state chứa raw trước khi reveal | Thất bại mục tiêu masked-only |
| Response SSR có raw trong HTML | Test source/hydration fail |
| Service worker cache raw reveal | Test cache handling và expiry |
| User đổi record khi request đang chạy | Không hiển thị raw của record cũ |
| User logout khi đang reveal | Raw hidden, API quyền bị thu hồi |
| Client background/mở app switcher | Theo platform policy không show trái mục đích |
| Button Copy masked | Clipboard chứa masked, không raw |
| Button Copy raw không có quyền | Bị chặn |
| Export CSV/XLSX từ masked table | Không chứa raw ở column/hidden sheet |
| Print/PDF có overlay che | Kiểm tra text layer, metadata và bản xuất |
| Filter theo phone đầy đủ không có quyền | Không suy giá trị trái policy |
| Autocomplete có raw values | Test phát hiện và chặn |
| Log/API error chứa raw phone | Sentinel test fail |
| APM/session replay ghi DOM raw | Phát hiện và disable/biến đổi phù hợp |
| Guest mở specific-recipient link | Không đọc được nếu không thuộc scope |
| Cached raw response phục vụ support | Không được |
| Thay field label Internal→Confidential | Output profiles và cache được review |
| User đổi role/tenant lúc reveal | Quyền được revalidate |
| Dữ liệu bị xóa ở nguồn | Không còn ở cache/index/export ngoài phạm vi hợp lệ |
| Restore backup cũ | Reapply label, retention và deletion state |
| Screen reader đọc field masked | Phản ánh trạng thái mà không lộ raw trước reveal |
| Mobile notification có phone raw | Phát hiện payload vượt purpose |
| Client gửi masked placeholder về update | Không overwrite raw field |
| User không thể xem raw nhưng UI có title attribute | Test DOM phát hiện |

### 33.1. Cần cả test dương và test âm

Chỉ DENY mọi request có thể làm hệ thống không dùng được. Cần chứng minh người có nhiệm vụ nhận **đúng mức dữ liệu cần thiết**, trong khi người khác không thấy. Đối với UI masking, test về usability và accessibility cũng quan trọng như bảo mật.

### 33.2. Synthetic sentinel

Tạo record giả với số điện thoại 0900004567, mã secret giả FAKE_ONLY_MASKING_SENTINEL_K2X4, địa chỉ giả và tenant A/B. Tìm các giá trị trong HTTP response, HTML source, log, cache, CSV, PDF, notification và telemetry. Không dùng thông tin thật làm sentinel.

### 33.3. Test query/copy network không phải OCR

Để kiểm tra raw leak, nên inspect API payload, DOM text/attributes, file bytes, browser storage và log structured data thay vì chỉ chụp hình kiểm tra bằng mắt. Visual review có ích cho UI, nhưng **không đủ chứng minh data minimization**.

## 34. Kiểm thử UI states và khả năng truy cập

Một state machine test nên gồm:

~~~text
MASKED
   | click Reveal (authorized)
   v
PENDING
   | success and TTL valid
   v
REVEALED
   | click Hide / expire / revoke / navigation
   v
MASKED

PENDING
   | deny/error/timeout
   v
MASKED + safe error

MASKED
   | no reveal permission
   v
MASKED, Reveal disabled or absent
~~~

### 34.1. Focus và keyboard

Test Tab, Enter, Space, Escape nếu thiết kế dùng Escape để hide; test focus sau nút biến mất, screen reader accessible name, keyboard-only workflow và reduced-motion preference nếu có animation.

### 34.2. Text truncation và locale

Test số điện thoại có đầu số quốc gia, tên tiếng Việt có dấu, email IDN, giá trị null, chuỗi ngắn, ký tự combining, RTL và tên nhiều từ. Không để thuật toán mask cắt sai Unicode hoặc vô tình trả nguyên local part.

### 34.3. Reveal/loading state không nhấp nháy raw

Khi request đang pending, UI phải giữ masked. Khi API timeout, không reveal giá trị cũ. Khi chuyển page/record, không giữ raw từ một component instance trong shared state.

### 34.4. Visual regression và security regression khác nhau

Snapshot test có thể xác nhận layout/label ổn, nhưng phải kèm API/schema/policy tests mới xác nhận không truyền dữ liệu ngoài quyền.

## 35. DLP, telemetry, session replay và lỗi ngoài UI

Một đội có thể triển khai server-side masking đúng nhưng vẫn phát dữ liệu raw qua công cụ quan sát.

### 35.1. Instrumentation tự động

APM SDK, logger, browser error tracker và session replay có thể tự thu:

- Network request/response bodies.
- Console logs.
- DOM/text/value input.
- URL, navigation context và query parameters.
- Screen snapshots hoặc replay events.
- Global application state khi exception.
- Exception breadcrumbs và debug tags.

### 35.2. Mask mặc định ở replay tool chưa chắc đủ

Cần kiểm chứng SDK trên **phiên bản và cấu hình thực**. Một selector chọn input nhạy cảm có thể bỏ sót contenteditable, custom component, tooltip, canvas hoặc DOM được tạo động. Chính sách tốt hơn là **không đưa raw tới client không cần**, đồng thời cấu hình telemetry giảm dữ liệu theo purpose.

### 35.3. Không ghi dữ liệu vào lỗi validation

Thay vì:

~~~text
ERROR: Cannot parse recipientPhone=0901234567
~~~

Ghi:

~~~json
{
  "operation": "support_contact_lookup",
  "error_code": "INVALID_CONTACT_FORMAT",
  "field_ref": "recipient_phone",
  "policy_version": "ui-mask-v1",
  "result": "DENIED_OR_UNAVAILABLE"
}
~~~

Không ghi nguyên giá trị raw vào log/alert. Ngay cả field reference, actor/record ID vẫn cần quyền và retention.

### 35.4. DLP chỉ là lớp bổ sung

Regex hoặc classifier quét payload có thể có false negatives, nhất là ảnh, file nén, obfuscation, Unicode và dữ liệu tùy biến. Không dùng “DLP không cảnh báo” làm bằng chứng server đã giới hạn field đúng.

## 36. Masking và data lifecycle: retention, xóa, lineage

Masking hạn chế **hiển thị**, còn retention/deletion quản lý **sự tồn tại và xử lý dữ liệu**. Chúng không thay nhau.

### 36.1. Bảng các tài sản có thể chứa raw và masked

| Tài sản | Raw/masked có thể tồn tại | Điều cần quản trị |
|---|---|---|
| Production DB | Raw theo purpose | Quyền, classification, retention và correction |
| Masked API response | Masked/omitted | Scope, serializer, cache |
| Reveal response | Raw được cấp tạm | JIT authorization, no-store, audit, TTL |
| Browser memory | Raw sau reveal | Hide, lifecycle, limitations |
| Download/export | Bản sao raw hoặc masked | Action/recipient/retention |
| Log/APM | Raw nếu instrumentation sai | Safe telemetry, cleanup |
| Search index | Có thể chứa raw field | Index allowlist, ACL và xóa |
| BI data mart | Raw/aggregate tùy design | Output label, small-group review |
| Email/chat | Preview/attachment có thể chứa raw | Người nhận, quyền, bản sao |
| Dev/test | Synthetic hoặc bản raw ngoại lệ | Transform, access, TTL |
| Backup/archive | Snapshot nguồn và dữ liệu lịch sử | Rotation, restore revalidation |
| Đối tác/AI provider | Có thể là bản sao/biểu diễn | Purpose, contract, deletion/retention |

### 36.2. UI đã mask không làm source tự xóa

Một yêu cầu deletion hợp lệ hoặc retention expiry phải áp vào dữ liệu thật và những bản sao có thể quản lý, không chỉ đổi giao diện từ raw sang ******.

### 36.3. Restore và replay

Sau restore, phải tái áp classification, quyền và deletion state trước khi mở dataset; một backup cũ có thể chứa raw từng được xóa khỏi source. Replay event cũ cũng cần kiểm tra purpose/retention hiện hành.

### 36.4. Masked copies vẫn có lifecycle

Masked phone có thể còn phần nhận diện; dữ liệu dẫn xuất không mặc nhiên Public. Các bản CSV hoặc screenshots được tạo từ masked UI cũng có thể mang nhãn/retention riêng tùy rủi ro và người nhận.

### 36.5. Legal hold khác quyền hiển thị

Một bản ghi cần giữ theo nghĩa vụ có thể được bảo quản trong kho hạn chế nhưng không được hiển thị raw cho mọi nhân viên. Hold không phải điều kiện để bỏ qua ABAC hoặc miễn review.

## 37. Label inheritance và review khi output thay đổi

Một luồng data:

~~~mermaid
flowchart LR
    A["Raw contact DB / Confidential"] --> B["Support masked view"]
    A --> C["Assigned delivery raw view"]
    A --> D["Approved aggregate report"]
    B --> E["UI screenshot / support evidence"]
    C --> F["Device transient cache"]
    D --> G["BI / published report"]
    A --> H["Backup"]
    I["Catalog and classification"] --> A
    I --> B
    I --> C
    I --> D
~~~

### 37.1. Không hạ label nguồn vì UI che số

Asset raw vẫn chứa phone bản rõ; UI masked là một dạng trình bày. Label nguồn không được thay đổi bằng className hoặc setting giao diện.

### 37.2. Output có thể được đánh giá riêng

Một report tổng hợp không chứa direct identifiers có thể được đánh giá mức nhãn khác, nhưng phải xem khả năng suy ngược qua nhóm nhỏ, thời gian, khu vực và dữ liệu phụ.

### 37.3. Khi field label thay đổi

Nếu trường trước đây Internal được nâng Confidential, các API masked/raw, cache, report, search, export và group sharing có thể cần cập nhật. **Policy ở UI không thể tự sửa mọi bản sao cũ**.

### 37.4. New fields phải mặc định không xuất

Khi entity thêm emergency_contact hoặc identity_document, response DTO/profile cần có allowlist; không tự trả những field mới chỉ vì chúng được serialize mặc định.

## 38. Monitoring và chỉ số hiệu quả UI masking

| Chỉ số | Điều muốn biết |
|---|---|
| % masked endpoints chỉ trả approved fields | Server-side minimization coverage |
| Số raw values bị phát qua masked API | Leak defects |
| Số raw reveal theo role/purpose | Tần suất truy cập bản rõ |
| Số reveal bị denied vì sai assignment | Quyền theo record hoạt động |
| Số reveal không có purpose/case được duyệt | Lỗi policy |
| Tỷ lệ mask failures không fallback raw | Fail-safe correctness |
| % sensitive fields có output profile | Field governance coverage |
| Số schema changes chưa review masking | Nguy cơ field drift |
| Số telemetry/session replay incidents | Bản sao ngoài UI |
| Số lỗi export chứa raw ngoài quyền | Operation-level enforcement |
| Số stale raw cache/role-change incidents | Revocation quality |
| Tỷ lệ các test DOM/network/storage đạt | Technical verification |
| Mức độ thành công của tác vụ hợp lệ | UI vẫn đủ dữ liệu sử dụng |
| Tỷ lệ thao tác reveal trong khi screen sharing/kiosk | Cơ hội cải thiện UX/workflow |
| Số data copies và TTL không có owner | Lifecycle coverage |

### 38.1. Không khuyến khích reveal chỉ để tăng KPI

Một số hệ thống đo “số lần reveal càng thấp càng tốt”. Chỉ số này có thể hữu ích nhưng không đủ; giảm reveal bằng cách làm hỏng nghiệp vụ hoặc cho raw hiển thị mặc định là sai. Nên đo **data minimization và task success** đồng thời.

### 38.2. Theo dõi mà không thu thêm raw

Chỉ cần đếm decision/action/field profile và error categories theo scope an toàn; không cần ghi raw phone, screenshot hoặc toàn JSON để biết masking đang hoạt động.

## 39. Sự cố: UI hiển thị masked nhưng API trả raw

Giả sử một bản phát hành thay DTO bằng entity. Support vẫn thấy ******4567 vì component che bằng CSS, nhưng DevTools/API response nhận cả phone và shipping_address, thậm chí một số trường nhạy cảm mới.

Quy trình xử lý:

1. **Contain:** tắt endpoint/feature, chặn export hoặc triển khai projection fix an toàn.
2. **Xác minh phạm vi:** API version, roles, tenants, field names, thời điểm và number of requests.
3. **Tìm các bản sao:** browser/CDN cache, logs/APM, analytics/session replay, exports, email/ticket, screenshots nếu có.
4. **Đánh giá data classification/C/I/A và nghĩa vụ:** loại nội dung, người nhận, khả năng liên kết, quy mô.
5. **Phối hợp đầu mối có thẩm quyền:** Data owner, Security, Privacy/Legal và custodian.
6. **Khắc phục:** DTO allowlist, row/field authorization, purge có căn cứ, thay cache keys, vô hiệu hóa raw telemetry.
7. **Nếu có secrets thực bị lộ:** xem xét revoke/rotate theo incident response.
8. **Kiểm thử hồi quy:** API response thực, error paths, grid export, GraphQL, APM và cache.
9. **Đánh giá bản sao đã phát:** thu hồi/hạn chế/xóa khi có thể, không khẳng định chúng tự biến mất.
10. **Đóng sự cố có bằng chứng:** ghi điều đã xác minh, hạn chế còn lại và kế hoạch cải tiến.

**Chỉ thay CSS sang dấu sao không xử lý leak trong API**. Phải sửa data flow tại nguồn phát hành.

## 40. Case study xuyên suốt: giao diện hỗ trợ giao hàng

### 40.1. Bối cảnh

Một doanh nghiệp có hệ thống đơn hàng, support portal, delivery app và operations BI. Nguồn chứa:

~~~text
order_ref         INTERNAL
delivery_status   INTERNAL
recipient_name    CONFIDENTIAL
recipient_phone   CONFIDENTIAL
shipping_address  CONFIDENTIAL
payment_secret    RESTRICTED
customer_note     UNKNOWN_PENDING_REVIEW
~~~

Nhãn là minh họa theo rubric được giả định.

### 40.2. Thiết kế ban đầu

Backend GET /orders/{ref} trả full entity. React grid nhận mọi trường rồi ẩn phone bằng CSS blur, các field khác bằng conditional rendering. Nút CSV export tải raw entity, APM tự log JSON response.

Vấn đề:

- Support nhận bản rõ ngoài nhu cầu.
- Bản ghi tenant khác có thể bị xem nếu query thiếu predicate.
- UI masking chỉ diễn ra sau khi dữ liệu đã vào browser.
- Export/telemetry tạo bản sao không cần.
- Schema thêm field có thể bị rò tự động.
- Không rõ retention của client cache và file export.

### 40.3. Thiết kế theo purpose

| Nhóm | Backend output | Quyền bổ sung | Kênh |
|---|---|---|---|
| Support có ticket | ref, status, phone masked | Reveal khi thật sự cần và được duyệt | Managed support portal |
| Operator được phân công | ref, status, contact/address cần giao | Không bulk export | Assigned delivery app |
| Finance | Trường giao dịch được duyệt | Unmask contact thường không cần | Finance portal |
| Analyst | Tổng hợp ngày/vùng | Không raw drill-down | Approved BI |
| Người không có quyền | Không trả record | Không reveal | Deny |

### 40.4. API contract

Support endpoint trả contactDisplay, không trả rawPhone. Reveal endpoint là action riêng, revalidate ticket và actor; audit chỉ metadata. Query hạn tenant/assignment, serializer allowlist. Analytics không nhận phone dù masked nếu không cần.

### 40.5. Các bước kiểm chứng

- Network response của support không có rawPhone/secret.
- DOM và hydration payload không chứa raw trước reveal.
- Clipboard của nút Copy masked chỉ chứa giá trị masked.
- CSV/print/PDF không chứa hidden raw columns hoặc text layer.
- APM không thu raw, kể cả error/retry.
- Operator sau hết assignment không reveal lại.
- Data ở backup/warehouse/AI provider có mục đích, nhãn và lifecycle riêng.
- Cross-tenant request bị deny toàn record.
- UI accessibility vẫn cho agent hoàn thành tác vụ hợp lệ.

### 40.6. Kết quả mong muốn

Nhóm support giải quyết ticket với ít thông tin hơn, operator vẫn có đúng liên hệ cần giao, và việc raw được cấp trở thành **hành động có quyền và audit** thay vì một hiệu ứng CSS. Đây là cách UI masking đóng góp vào privacy-by-design mà không đánh đổi tính đúng nghiệp vụ.

## 41. Anti-pattern và cách khắc phục

| Anti-pattern | Rủi ro | Cách đúng hơn |
|---|---|---|
| API trả raw rồi CSS blur | Raw đã tới client | Server-side masked DTO |
| Đặt raw trong hidden span | DOM vẫn chứa | Không render/không gửi raw trước quyền |
| Dùng aria-hidden để bảo vệ dữ liệu | ARIA không là access control | Field policy tại server |
| Tooltip/title chứa raw | Hover/DOM leak | Dùng masked text |
| String raw trong React props | DevTools/state có raw | Mask ở backend trước response |
| Mask bằng regex client | Raw đã đến client, regex bỏ sót | Trusted transform/allowlist |
| Coi ******4567 là vô danh | Linkability | Đánh giá output và recipient |
| Mask payment_secret rồi gửi | Secret vẫn bị xử lý ở nơi không cần | Deny/omit |
| Masked phone dùng làm ID duy nhất | Nhiều bản ghi trùng suffix | Opaque record key + authorization |
| Dùng masked string để UPDATE | Ghi đè dữ liệu gốc | Patch riêng field thật sự đổi |
| Nút reveal chỉ set show=true | Không có permission gate | Server-side reveal endpoint |
| Chỉ hiển thị modal confirm | UX thay vì authorization | Verify actor/purpose/record |
| Reveal raw dùng GET cacheable | Raw có thể bị cache | Endpoint/headers/scope phù hợp |
| Lưu raw trong localStorage | Persist không kiểm soát | Tránh lưu raw ở client |
| Raw trong SSR initial state | View Source/edge leak | Render masked từ server |
| Virtualized grid với full rows | Client vẫn nhận mọi dữ liệu | Server filter/projection |
| Ẩn column nhưng export raw | CSV/Excel leak | Export profile theo quyền |
| Print CSS overlay | PDF có text gốc | Redaction/export tại server |
| Screen reader đọc raw qua aria-label | Truyền thông tin trái purpose | Accessible masked state |
| Auto-hide được xem là xóa tuyệt đối | Clipboard/heap/screenshot còn | Thu hẹp quyền raw từ đầu |
| Log raw vào APM | Phát sinh bản sao ở provider | Safe telemetry từ nguồn |
| Masking failure fallback raw | Fail-open nghiêm trọng | Deny/hold |
| Role SUPPORT được xem mọi tenant | BOLA/IDOR | Record/tenant authorization |
| Thêm field vào entity tự được serialize | Schema drift leak | Output allowlist và contract tests |
| Search/filter field bị ẩn | Inference | Field operation permissions |
| RAG/AI chỉ che câu trả lời | Raw đã vào model context | ACL và minimization trước model |
| Đổi label nguồn vì UI đã mask | Down-classification sai | Giữ label nguồn, review output |
| Thu hồi quyền xem coi là xóa | Bản sao vẫn còn | Lineage + deletion workflow |
| Restore backup không rà soát | Raw/quyền cũ quay lại | Reapply policy/deletion state |

## 42. Bài tập tình huống

### Tình huống A — CSS blur trên hồ sơ khách

Support portal lấy raw phone từ API rồi đặt filter: blur(6px). Người ngoài nhìn màn hình khó đọc.

**Câu hỏi:** Hệ thống đã bảo vệ người chỉ được phép xem masked chưa?

**Gợi ý:** Chưa; browser đã nhận raw. Sửa API response/DTO và field authorization; dùng CSS blur chỉ như UX bổ sung cho người đã có quyền.

### Tình huống B — Nút Copy lấy giá trị khác màn hình

Giao diện hiện ******4567 nhưng nút Copy lưu 0901234567 vào clipboard.

**Câu hỏi:** Vấn đề ở đâu?

**Gợi ý:** Copy là một action ngoài VIEW_MASKED; người dùng tưởng đã copy bản che. Cần copy đúng displayed representation hoặc cấp quyền COPY_RAW riêng theo purpose.

### Tình huống C — Operator vừa hết ca

Nhân viên giao vận đã bấm Reveal, sau đó assignment bị thu hồi. Browser còn giữ raw trong state và người dùng vẫn bấm “Copy full number”.

**Câu hỏi:** Cần những kiểm soát nào?

**Gợi ý:** Raw action cần revalidate trên server, hide/clear state theo lifecycle, hạn cache, revoke; nhận thức rằng thông tin đã thấy không thể thu hồi tuyệt đối.

### Tình huống D — Form ghi dấu sao vào DB

Một trang quản lý tài khoản trả phone masked cho nhân viên; người đó sửa địa chỉ, bấm Save và backend overwrite phone bằng ******4567.

**Câu hỏi:** Tại sao xảy ra?

**Gợi ý:** Trộn display DTO với edit command. Chỉ gửi field được chỉnh sửa, dùng PATCH/command riêng, xác minh WRITE authorization.

### Tình huống E — SSR hiển thị che sau hydration

HTML source chứa số thật trong biến __INITIAL_STATE__, sau hydration mới thành maskedPhone.

**Câu hỏi:** Vì sao vẫn lộ?

**Gợi ý:** Raw đã nằm trong source/script và có thể bị CDN/cache/DevTools thấy. Server phải render masked response và hydration payload tối thiểu ngay từ đầu.

### Tình huống F — PDF có hình chữ nhật đen

Một tài liệu chứa số giấy tờ được dán hình chữ nhật đen khi export, nhưng có thể copy text bên dưới.

**Câu hỏi:** Đây có phải redaction thật?

**Gợi ý:** Không. Phải xóa nội dung khỏi document representation, metadata và text layer, sau đó kiểm tra file phát hành.

### Tình huống G — Analyst muốn giữ phone masked

Báo cáo thống kê chỉ cần tổng số đơn theo ngày/vùng. API BI vẫn trả ******4567 mỗi dòng vì nghĩ như vậy đã an toàn.

**Câu hỏi:** Có tối thiểu chưa?

**Gợi ý:** Chưa cần trường phone, nên omit ngay ở nguồn. Mask vẫn có thể liên kết dữ liệu cá nhân; cân nhắc aggregate và inference review.

### Tình huống H — Search theo phone đầy đủ

UI che phone nhưng bộ lọc “Phone equals” cho phép nhập giá trị và xem order có tồn tại hay không.

**Câu hỏi:** Có bypass không?

**Gợi ý:** Có thể suy thông tin qua FILTER/COUNT. Quyền search/filter, tenant scope, rate và purpose phải được đánh giá riêng.

### Tình huống I — Session replay auto-capture

API masking đúng, nhưng một nhóm operator hợp lệ reveal số đầy đủ. SDK session replay ghi lại nội dung màn hình và gửi tới provider.

**Câu hỏi:** Rủi ro còn ở đâu?

**Gợi ý:** Provider là recipient mới của dữ liệu raw. Cần review session replay controls, không capture raw, giới hạn purpose/retention và kiểm chứng trên UI động.

### Tình huống J — Masking algorithm sai Unicode

Một tên tiếng Việt có dấu kết hợp bị cắt giữa ký tự, làm UI hiển thị ký tự lỗi và khó phân biệt hồ sơ.

**Câu hỏi:** Nên test gì?

**Gợi ý:** Unicode grapheme/normalization, locale, độ dài, data quality, accessibility và sự tương thích với use case; tránh slice thô cho mọi ngôn ngữ.

### Tình huống K — Mở phone cho mọi nhân viên hỗ trợ

Product cho rằng toàn bộ support team có clearance Confidential nên thêm nút Reveal cho tất cả đơn hàng.

**Câu hỏi:** Điều kiện nào thiếu?

**Gợi ý:** Ticket/record assignment, tenant, purpose, raw action, thời hạn, approval và audit; clearance chỉ là một thuộc tính.

### Tình huống L — Xóa dữ liệu ở UI

Một yêu cầu xóa được xử lý bằng cách chuyển giao diện sang “Thông tin đã bị ẩn”. Raw vẫn ở database, warehouse, index và logs.

**Câu hỏi:** Đã hoàn tất deletion chưa?

**Gợi ý:** Chưa. UI masking không thay retention/deletion end-to-end; cần inventory/lineage, xử lý bản sao và ngoại lệ có căn cứ.

## 43. Checklist triển khai UI masking

### 43.1. Xác định yêu cầu và quyền

- [ ] Có asset/field inventory, owner, label, C/I/A và obligation tags.
- [ ] Biết purpose, actor, tenant, record relationship và recipient.
- [ ] Phân biệt DENY_RECORD, OMIT, MASK, DERIVE và RAW.
- [ ] Chỉ dùng masked khi người nhận thật sự cần phần thông tin còn hiển thị.
- [ ] Không coi masked value là dữ liệu vô danh mặc định.
- [ ] Không dùng UI che để thay server authorization.
- [ ] VIEW_MASKED, REVEAL_RAW, COPY_RAW, EXPORT và UPDATE có policy riêng.
- [ ] Raw reveal có scope, TTL, case/approval và audit khi yêu cầu.
- [ ] Người không thuộc scope không nhận cả giá trị masked của bản ghi.

### 43.2. Backend và data contract

- [ ] API masked chỉ trả approved fields dưới strict DTO.
- [ ] Query có tenant/assignment/record predicate đáng tin.
- [ ] Label/role/purpose không lấy nguyên giá trị do client tự khai.
- [ ] Masking fail-safe, không fallback raw nếu transform lỗi.
- [ ] Không serialize entity raw hoặc debug fields.
- [ ] Raw endpoint là action riêng với revalidation.
- [ ] Caching/CDN/proxy/service worker được kiểm tra theo profile/quyền.
- [ ] Có tests cho hidden fields, GraphQL, nested objects và error paths.
- [ ] Không dùng LIMIT hoặc CSS thay authorization.
- [ ] Có review khi schema, label, purpose hoặc SDK thay đổi.

### 43.3. UI/UX và accessibility

- [ ] Masked representation được render trực tiếp, không che raw qua CSS.
- [ ] Không để raw trong DOM, props, hidden inputs, data attributes hoặc initial state trước reveal.
- [ ] Nút Reveal có state, loading, denied, expiry, hide và UX rõ.
- [ ] Khi chuyển record/tab/logout, không hiển thị raw cũ.
- [ ] Có kiểm soát stale async responses và race conditions.
- [ ] Nút Copy masked không tự copy raw.
- [ ] Không lưu raw ở localStorage/sessionStorage/IndexedDB ngoài policy.
- [ ] Raw không xuất trong URL, autocomplete, tooltip, title hoặc aria-label ngoài quyền.
- [ ] Screen reader/keyboard/locale/Unicode được kiểm thử.
- [ ] Print/export/PDF được xử lý theo data contract, không chỉ print CSS.
- [ ] Mobile notifications, app preview và screen-share được review.
- [ ] Khi permission thay đổi, UI/backend revalidate thích hợp.

### 43.4. Monitoring và vòng đời

- [ ] Logs, APM, session replay và analytics không thu raw không cần.
- [ ] Telemetry ghi metadata, không raw payload hoặc secret.
- [ ] Search/filter/sort/count không tiết lộ field bị ẩn ngoài quyền.
- [ ] CSV/XLSX/PDF không chứa hidden raw data hoặc text layer chưa redacted.
- [ ] Test bằng synthetic sentinel trên API, DOM, cache, log và exports.
- [ ] Có kiểm thử positive/negative, UX, accessibility và e2e.
- [ ] Raw copy ở đối tác, AI provider, email, chat, test được quản trị.
- [ ] Masking không thay retention/xóa và legal hold review.
- [ ] Restore/replay tái áp label, quyền và deletion state.
- [ ] Có incident workflow khi API trả raw dù UI trông masked.
- [ ] Có evidence và owner xác minh biện pháp đã được thực thi.

---

**Điểm cần ghi nhớ:** **UI masking** giúp người dùng chỉ nhìn thấy **mức thông tin cần thiết**, nhưng **mặt nạ thị giác không phải ranh giới bảo mật**. Nếu bản rõ đã vào HTTP response, DOM, React state, SSR payload, analytics, clipboard hoặc cache, CSS blur và dấu sao không thu hồi nó. Hãy **xác thực record/action/purpose/label tại server, trả masked DTO hoặc omit field trước khi dữ liệu rời nguồn**, dùng thao tác reveal bản rõ có quyền riêng và thời hạn, đồng thời kiểm thử mọi đường hiển thị, copy, export, in, search và logging. Mọi dữ liệu gốc hoặc bản sao đã tạo vẫn cần được quản lý bằng **classification, minimization, retention, deletion, kiểm soát chia sẻ và lineage**.

