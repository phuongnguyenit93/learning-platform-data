# Format-preserving masking

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **format-preserving masking**: che hoặc thay thế nội dung nhạy cảm trong khi giữ một phần **hình dạng biểu diễn** mà hệ thống tiếp nhận cần, chẳng hạn độ dài, vị trí dấu phân cách hoặc loại ký tự.
- Phân biệt **shape preservation**, **schema validation**, **semantic validity**, **checksum validity** và **format-preserving encryption (FPE)**; không đánh đồng chúng với bảo đảm ẩn danh.
- Lựa chọn giữa **masking tĩnh, masking động, redaction, synthetic data, tokenization, pseudonymization và FPE** dựa vào mục đích, phân loại dữ liệu, người nhận, quyền và retention.
- Đánh giá rủi ro còn lại khi bảo toàn **prefix, suffix, BIN/IIN, mã vùng, ngày, chiều dài, dấu phân cách, kiểm tra Luhn, tính duy nhất, khả năng liên kết** và các thuộc tính hiếm.
- Thiết kế **masking contract** cho từng trường, từng hành động và bên nhận; không mở đường chia sẻ raw data chỉ vì kết quả đã trông giống dữ liệu thật.
- Triển khai những phép che hình dạng đơn giản và an toàn ở **Java/Python**, phân biệt với bài toán sinh dữ liệu giả hợp lệ có kiểm soát và mật mã.
- Bảo vệ các đường truy cập **API, UI, export, database, ETL/BI, log, test/staging, OCR, AI/RAG, cache và processor**.
- Kiểm thử bằng **dữ liệu synthetic**, gồm định dạng, khóa liên kết, khả năng suy luận, sai quyền, dữ liệu lạ và các bản sao.
- Ghi bằng chứng kiểm soát và vòng đời **mà không đưa nguyên giá trị gốc vào audit hoặc log**.

Bài thuộc chương **Masking và redaction** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mô-đun nghiên cứu kiểm kê dữ liệu, gắn nhãn nhạy cảm, giới hạn mục đích/phạm vi chia sẻ, masking, giảm thu thập, retention, xóa dữ liệu, bảo vệ log, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời. **Format-preserving masking** là một kỹ thuật có ích để giảm lượng thông tin lộ ra khi bên nhận vẫn cần một định dạng nhất định, nhưng **không phải một căn cứ tự động cho phép giữ, xử lý hoặc chia sẻ dữ liệu**.

## 1. Format-preserving masking là gì?

**Format-preserving masking** là biến đổi một giá trị sao cho nội dung nhạy cảm bị che hoặc thay bằng giá trị khác, trong khi **một tập đặc điểm của biểu diễn** được duy trì theo hợp đồng. Đặc điểm có thể là:

- Tổng số ký tự.
- Số ký tự trong mỗi nhóm.
- Dấu gạch ngang, dấu cách, dấu ngoặc và phân đoạn.
- Vị trí ký tự thuộc nhóm số/chữ cái.
- Quy ước chữ hoa/chữ thường.
- Pattern mà một biểu thức chính quy cho phép.
- Có thể cả ràng buộc nghiệp vụ/checksum nếu có thiết kế chuyên biệt.

**Giữ format** không có một mức bảo đảm chung. Phải nói rõ **format nào** và **được kiểm chứng bằng cách nào**.

### Ví dụ với mã phi định danh giả

Giả sử một ứng dụng giả lập dùng mã:

```text
Mã gốc giả:       QRS-4827-ZX
Pattern mong đợi: [A-Z]{3}-[0-9]{4}-[A-Z]{2}
Bản mask dạng:    XXX-0000-XX
Bản redact:       [REDACTED]
```

- `XXX-0000-XX` giữ chiều dài và dấu phân cách; ký tự chữ/số vẫn ở đúng vị trí.
- `[REDACTED]` loại toàn bộ cấu trúc, thường phù hợp hơn khi bên nhận **không cần biết cả định dạng**.
- Kết quả mask cố định **không dùng để bảo đảm uniqueness, lookup hoặc khóa ngoại**, vì nhiều mã gốc sẽ trở thành cùng một chuỗi.
- Ví dụ này **không phải định danh công dân, tài khoản ngân hàng hoặc số điện thoại thật**.

### Phân biệt mục đích

| Mục đích | Hướng ưu tiên | Lý do |
| --- | --- | --- |
| Hiển thị trạng thái xử lý | Không xuất mã nhạy cảm | Không cần định dạng |
| UI cần gợi ý “đây là mã có 3-4-2 ký tự” | Mask hình dạng với placeholder | Phù hợp thông tin người xem cần |
| Báo cáo chỉ cần số lượng | Aggregation | Không xuất từng mã |
| Test layout và form validation | Synthetic fixtures có pattern chủ đích | Không cần dữ liệu thật |
| Test nghiệp vụ cần liên kết nhiều bảng | Dataset synthetic nhất quán hoặc token mapping được kiểm soát | Mask cố định làm mất quan hệ |
| Hệ legacy chỉ chấp nhận miền giá trị có định dạng | Đánh giá tokenization/FPE phù hợp và kiểm tra miền | Mask đơn giản có thể không đạt checksum/unique |
| Đối tác chỉ cần status | Chia sẻ status theo quyền | Không phát mã gốc hay mã giả không cần |
| Log lỗi xác thực | Event code, reason code, correlation ref | Không cần giữ suffix/format của credential |

**Không nên chọn masking chỉ vì dữ liệu có sẵn để mask.** Nếu một tác vụ không cần trường đó, **bỏ trường** thường tốt hơn.

## 2. “Giữ nguyên format” có nhiều tầng khác nhau

Một yêu cầu “output giữ format đầu vào” quá mơ hồ để triển khai và kiểm thử.

| Tầng | Ví dụ | Cần chứng minh |
| --- | --- | --- |
| **Length** | Chuỗi đầu ra có cùng số ký tự | Đếm theo ký tự/code point hay byte/UTF-16? |
| **Separator positions** | Giữ dấu `-` ở vị trí 4 và 9 | Các ký tự đặc biệt có được chấp nhận? |
| **Character classes** | Vị trí số vẫn là ASCII digit, chữ vẫn là ASCII A–Z | Phân biệt Unicode digit/chữ cái |
| **Regex-compatible shape** | Khớp pattern `[A-Z]{3}-[0-9]{4}-[A-Z]{2}` | Regex có anchor và được kiểm ở output |
| **Field-level validation** | Thỏa độ dài, prefix, enum, range | Validator nghiệp vụ cụ thể phải đồng ý |
| **Checksum/consistency** | Pass Luhn hoặc check digit có liên quan | Phải tính trên output, không giữ checksum cũ máy móc |
| **Cross-field consistency** | Mã vùng khớp thuộc tính khác | Có rule nhất quán theo toàn record |
| **Uniqueness** | Hai hồ sơ vẫn có mã khác nhau | Mask cố định không đáp ứng |
| **Referential integrity** | Khóa từ bảng con vẫn khớp | Mapping/token có quản trị hoặc dữ liệu synthetic |
| **Temporal validity** | Ngày sinh, ngày hết hạn phù hợp quan hệ | Không chỉ khớp `YYYY-MM-DD` |
| **Recipient/API semantics** | Dịch vụ nhận xử lý đúng loại mã | Shape hợp lệ không chứng minh workflow đúng |

Một mask `0000-0000` giữ dạng “bốn số – bốn số” nhưng có thể bị từ chối do prefix, check digit, uniqueness hoặc rule không cho toàn 0. **Đừng tuyên bố “hợp lệ” nếu mới kiểm tra regex.**

### “Giữ độ dài” cũng cần định nghĩa

Trong Unicode, số byte UTF-8, số ký tự code point và số grapheme hiển thị **không luôn bằng nhau**. Ký tự có dấu có thể được biểu diễn bằng một ký tự dựng sẵn hoặc tổ hợp ký tự. Một phép mask dùng chỉ số byte hoặc `substring` không phù hợp có thể cắt giữa chuỗi đa byte, làm hỏng input hoặc lộ phần không mong đợi.

Với trường định dạng **ASCII được quy định rõ**, hãy validate đầu vào và output theo đúng miền ASCII. Với tên người, địa chỉ hoặc văn bản Unicode tự do, **không áp logic ASCII “mỗi ký tự thay bằng X” một cách mù quáng**.

## 3. Phân biệt masking và format-preserving encryption

Tên gọi giống nhau nhưng đặc tính rất khác.

| Thuộc tính | Format-preserving masking thông thường | Format-preserving encryption (FPE) |
| --- | --- | --- |
| Mục tiêu | Che/thay nội dung nhưng giữ một số đặc điểm biểu diễn | Mã hóa một thông điệp trong miền định dạng đã xác định |
| Bí mật/khóa | Có thể không dùng khóa; đôi khi có mapping | Dựa vào khóa mật mã và thuật toán phù hợp |
| Khôi phục gốc | Không nhất thiết; placeholder thường không thể đảo | Có thể giải mã bằng khóa phù hợp trong thiết kế reversible |
| Tính duy nhất | Thay cố định dễ collision | Một permutation được định nghĩa đúng trên miền có thể bảo toàn phân biệt đầu vào trong cùng điều kiện |
| Định dạng | Có thể chỉ giữ length/regex | Phải định nghĩa đúng miền đầu vào/đầu ra, radix và constraints |
| Checksum/semantic | Không tự bảo đảm | Không tự bảo đảm checksum liên miền hoặc quy tắc nghiệp vụ tùy ý |
| Rủi ro liên kết | Prefix/suffix/stable mapping có thể liên kết | Deterministic/tweak reuse và miền nhỏ vẫn gây rủi ro |
| Dữ liệu cá nhân | Có thể vẫn liên quan cá nhân | Ciphertext vẫn cần đánh giá dưới threat model và quyền khóa |
| Kết luận ẩn danh | Không tự suy ra | **Không** tự suy ra |

FPE không có nghĩa “một hàm hash tự viết ra chuỗi số cùng chiều dài”. Mật mã giữ định dạng cần thuật toán/triển khai phù hợp, quản lý khóa, tweak, miền giá trị, khả năng rò rỉ cấu trúc và kiểm thử độc lập. **Không tự xây FPE bằng modulo hash hoặc phép thay thế từng chữ số để dùng bảo vệ dữ liệu thật.**

### Một trường hợp dễ nhầm

Yêu cầu “giữ độ dài số thẻ và dấu cách” có thể được thực hiện bằng `XXXX XXXX XXXX XXXX`. Kết quả đó **không phải số thẻ hợp lệ**; đây có thể là hành vi mong muốn cho giao diện. Một hệ legacy yêu cầu chỉ nhập chữ số và checksum hợp lệ lại đặt ra bài toán khác. Không giải quyết bài toán thứ hai bằng cách vô tình tạo số có vẻ là tài khoản thật mà không có kiểm soát miền test và isolation.

## 4. Threat model trước khi chọn masking

Trước khi chọn phép biến đổi, xác định **bên nào đọc output, họ còn biết gì, và họ có thể làm gì với phần format còn lại**.

### Những khả năng rò rỉ

- **Length:** chiều dài có thể tiết lộ loại chứng từ, quốc gia hoặc cấu trúc nội bộ.
- **Prefix/BIN/IIN:** có thể gợi ý nhà phát hành hoặc nhóm nguồn dữ liệu.
- **Suffix:** “last four digits” có thể tăng khả năng nhận ra và liên kết khi bên nhận có dữ liệu phụ.
- **Separator/position:** vị trí dấu ngăn có thể phân biệt loại định danh.
- **Case/charset:** pattern hiếm giúp nhận ra sản phẩm hoặc hệ thống.
- **Deterministic output:** cùng input cho cùng mask giúp theo dõi người dùng qua nhiều event.
- **Small domain:** mã trạng thái, ngày tháng, giới hạn vài nghìn giá trị dễ bị thử đoán.
- **Frequency:** số lần cùng mask xuất hiện và trình tự theo thời gian có thể tiết lộ hành vi.
- **Context:** timestamp, location, tenant, event type hoặc text còn lại có thể nhận dạng dù field đã mask.
- **Access to mapping/key:** người nhận hoặc người vận hành có thể nối ngược giá trị gốc.
- **Differencing:** đối chiếu bản mask và bản xuất trước/sau hoặc từ các hệ khác.

### Mô hình người nhận

| Bên nhận | Dữ liệu phụ có thể có | Hướng quyết định |
| --- | --- | --- |
| Người dùng chính chủ | Đã biết một phần mã của mình | Có thể hiển thị suffix nếu purpose/UX cần và policy cho phép |
| Nhân viên support | Biết ticket, email, thời gian giao dịch | Chỉ masked view theo assignment; không xuất raw |
| Vendor phân tích | Có dữ liệu hành vi và ID khác | Ưu tiên aggregate; tránh stable identifier |
| Người đọc log | Có trace, IP, event time, tenant | Không log raw credential hoặc suffix không cần |
| Nhà cung cấp test | Có schema nhưng không cần hồ sơ thật | Synthetic data không bắt nguồn trực tiếp từ người thật |
| Công bố rộng | Có thể kết hợp dữ liệu công khai không giới hạn | Đánh giá rủi ro rất chặt; thường tránh record-level masking |

**Masking chỉ làm giảm một số thông tin được nhìn thấy**, không tự xác lập quyền chuyển dữ liệu ra một recipient mới.

## 5. Quyết định giữ hay bỏ từng phần định dạng

Một giải pháp “giữ nguyên 4 số cuối” có thể tiện cho xác nhận đúng tài khoản, nhưng không phải mặc định tốt cho mọi ứng dụng.

| Phần format | Có thể giữ khi | Không nên giữ khi |
| --- | --- | --- |
| Dấu phân cách | UI hoặc validator cần layout | Để phân biệt loại định danh nhạy cảm ngoài purpose |
| Tổng độ dài | Test form/layout cần | Độ dài làm lộ category hiếm |
| Ký tự đầu | Prefix không nhạy cảm và thực sự cần | Prefix tiết lộ vùng/issuer/nhóm người |
| Số cuối | Người được phép cần đối chiếu trực quan | Log, analytics, public export, người nhận không cần |
| Mã vùng | Xử lý giao nhận có purpose được duyệt | Dashboard tổng hợp không cần địa lý chi tiết |
| Ngày/tháng | Có nhu cầu theo kỳ | Phối hợp với các trường khác gây singling out |
| Mã quốc gia | Luồng nghiệp vụ cần thông tin đó | Có thể chỉ cần bucket rộng |
| Stable pseudonym | Cần liên kết đã được phê duyệt | Bên nhận không cần biết cùng một người giữa các lần |
| Check digit | Validator đích thật sự cần | Display-only view; check digit làm tăng độ chính xác không cần |

Một contract có thể yêu cầu **mask hoàn toàn**, giữ độ dài nhưng không giữ prefix, hoặc **không trả trường**. Những lựa chọn này phải theo purpose, quyền và chính sách thay vì sở thích riêng của lập trình viên.

## 6. Static masking, dynamic masking và dữ liệu synthetic

Ba trường hợp cần tách biệt:

### Static data masking

Một dataset được **biến đổi thành bản khác** để sử dụng trong môi trường đã phê duyệt, chẳng hạn test/staging hoặc một data mart. Bản này vẫn cần quyền, retention và kiểm tra nguồn/bản sao.

- Có thể cần toàn bộ dữ liệu được biến đổi **nhất quán theo quan hệ**.
- Có thể phải duy trì unique constraints, foreign keys hoặc timeline hợp lệ.
- Không dùng data masking làm phép cấp quyền tự động đưa production PII sang máy developer.
- Nếu dữ liệu sau masking còn có thể liên kết/tái nhận dạng, vẫn cần bảo vệ tương ứng.

### Dynamic data masking

Giá trị gốc còn ở nguồn; **view/API** trả một bản đã che theo **user, role, action, purpose và resource**.

- Người xem có thể chỉ thấy `XXX-0000-XX`.
- Service đặc biệt được phê duyệt có thể đọc giá trị cần thiết qua đường riêng.
- Mask chỉ ở UI **không bảo vệ raw response** nếu backend trả đủ giá trị rồi frontend che.
- Bắt buộc kiểm tra authz tại backend/query/serializer, không chỉ điều kiện trong component giao diện.

### Synthetic data

Dữ liệu được tạo cho mục đích thử nghiệm và không nhất thiết phải bắt nguồn từ hồ sơ thật. Ưu tiên khi test chỉ cần đúng **schema, format, phân phối giả và liên kết chức năng**.

- Có thể cấu hình để hợp lệ theo validation và quan hệ nghiệp vụ.
- Tránh sinh bản sao gần với hồ sơ thật hoặc sử dụng dataset có thật làm seed rò rỉ.
- Test system không được dùng endpoint gửi SMS, email, thanh toán hoặc danh tính production.
- Synthetic data vẫn cần đánh giá nếu được sinh dựa trên model/dataset nguồn thật: không mặc định hoàn toàn không liên quan cá nhân.

### Bảng chọn phương án

| Nhu cầu | Phương án ưu tiên |
| --- | --- |
| Hiển thị một mã đã nhập cho người dùng | Dynamic mask phù hợp quyền |
| Log hoạt động xác minh | Không log mã, dùng `caseRef` và outcome |
| Test regex định dạng | Synthetic pattern fixtures |
| Test JOIN và uniqueness | Synthetic relational dataset / token mapping được kiểm soát |
| BI thống kê | Aggregate thay vì các mã cá nhân đã mask |
| Tương thích legacy đòi miền giá trị | Đánh giá tokenization/FPE chuyên dụng và bản test |
| Chia sẻ ra processor | Output tối thiểu theo recipient contract, thường không cần mã raw |

## 7. Một kiến trúc masking theo nguồn, quyền và người nhận

```mermaid
flowchart TD
  R["Request: actor, action, purpose, resource, recipient"] --> PDP{"PDP: tenant, role, relationship, label, purpose?"}
  META["Data inventory + classification + field policy"] --> PDP
  AUTH["IAM + assignment + recipient approval"] --> PDP
  PDP -- "DENY / REVIEW" --> STOP["Không xuất field hoặc payload"]
  PDP -- "ALLOW" --> READ["Query projection / row filter tại nguồn"]
  READ --> SELECT{"Bên nhận thật sự cần field?"}
  SELECT -- "Không" --> DROP["Omit field / aggregate"]
  SELECT -- "Có" --> MASK["Mask theo field + format contract"]
  MASK --> VALID["Output schema + residual risk checks"]
  VALID --> PEP["PEP: API/UI/export/egress"]
  PEP --> REC["Recipient với quyền + retention riêng"]
  PEP --> AUD["Audit metadata, không giá trị gốc"]
  REC --> LIFE["Revoke, delete, reconcile copies"]
```

**Vị trí tạo mask rất quan trọng.** Nếu API trả raw và JavaScript trên trình duyệt mới che, dữ liệu gốc đã đi qua network/browser storage/devtools. Nếu một ETL chuyển full production table sang warehouse rồi tạo view masked, warehouse đã có raw. Với purpose không cần raw, tốt nhất là **không đọc/không chuyển** nó.

### Điểm cưỡng chế

- **Query/service:** chỉ lấy record/field được phép.
- **Masking component:** dùng rule version theo field và action, không tin tham số `mask=false` từ client.
- **Serializer/exporter:** không serialize entity nguồn hoặc nested object ngoài allowlist.
- **Gateway/egress:** kiểm destination và schema trước chia sẻ.
- **Sink:** log, cache, index, email/notification, BI và processor có kiểm soát độc lập.

## 8. Phương pháp đơn giản: thay ký tự theo class

Nếu bài toán là **placeholder cho giao diện** và pattern hợp lý có thể được mô tả rõ, ta có thể thay:

- ASCII chữ hoa → `X`.
- ASCII chữ thường → `x`.
- ASCII chữ số → `0`.
- Dấu phân cách được giữ theo các vị trí đã định.
- Ký tự lạ → từ chối hoặc xử lý theo policy, không tự cho qua raw.

Ví dụ:

```text
Input giả:        QRS-4827-ZX
Mask output:      XXX-0000-XX
Regex đầu vào:    ^[A-Z]{3}-[0-9]{4}-[A-Z]{2}$
Regex đầu ra:     ^[A-Z]{3}-[0-9]{4}-[A-Z]{2}$
```

Ưu điểm: không cần key/mapping, đầu ra không giữ giá trị số/chữ gốc theo pattern. Nhược điểm: **nhiều input cùng một output**, không hỗ trợ uniqueness/JOIN; pattern còn tiết lộ cấu trúc. Nếu có yêu cầu bảo mật cao hoặc trường có cấu trúc quá nhạy cảm, dùng **fixed replacement `[REDACTED]` hoặc bỏ trường** có thể phù hợp hơn.

### Không dùng cho dữ liệu tự do

Tên, địa chỉ, tin nhắn, code Unicode, tài liệu và free text không có pattern cố định an toàn; một phép thay từng ký tự có thể giữ độ dài, khoảng trắng, cấu trúc câu và dấu câu — đủ tiết lộ các đặc điểm riêng. Với dữ liệu tự do, **redaction theo nguồn và ngữ cảnh** hoặc không đưa text vào output thường đúng hơn.

## 9. Ví dụ Java: giữ pattern cho một mã giả lập

Đoạn Java dưới đây **không triển khai FPE**, không tạo dữ liệu thật để giao dịch và không bảo đảm anonymity. Nó chỉ chứng minh output có cùng pattern của một loại mã giả định, dùng cho UI/test được phê duyệt.

```java
package example.masking;

import java.util.regex.Pattern;

public final class FormatMasker {
    // Miền test giả: AAA-1234-ZZ, chỉ ASCII.
    private static final Pattern DEMO_CODE = Pattern.compile(
        "^[A-Z]{3}-[0-9]{4}-[A-Z]{2}$"
    );

    private FormatMasker() {}

    public static String maskDemoCode(String value) {
        // Không đưa value vào exception hoặc log.
        if (value == null || !DEMO_CODE.matcher(value).matches()) {
            throw new IllegalArgumentException("INVALID_DEMO_CODE_FORMAT");
        }

        StringBuilder masked = new StringBuilder(value.length());
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);

            if (c >= 'A' && c <= 'Z') {
                masked.append('X');
            } else if (c >= '0' && c <= '9') {
                masked.append('0');
            } else if (c == '-') {
                masked.append('-');
            } else {
                throw new IllegalArgumentException(
                    "UNSUPPORTED_DEMO_CODE_CHARACTER"
                );
            }
        }

        String result = masked.toString();
        if (!DEMO_CODE.matcher(result).matches()) {
            throw new IllegalStateException("MASK_CONTRACT_FAILED");
        }
        return result;
    }
}
```

Kiểm tra bằng dữ liệu giả:

```java
// Pseudocode assertion cho unit test.
assert FormatMasker.maskDemoCode("QRS-4827-ZX")
    .equals("XXX-0000-XX");
assert FormatMasker.maskDemoCode("ABC-9130-DE")
    .equals("XXX-0000-XX");

// Hai input khác nhau cho cùng output => KHÔNG dùng làm unique key.
```

### Những giới hạn quan trọng

1. Regex mô tả một miền **demo** hẹp, không phải định dạng quốc gia hay hệ thống thật.
2. `value.length()` đo đơn vị UTF-16 trong Java; miền này chỉ nhận ASCII nên không gặp vấn đề grapheme.
3. Kết quả giữ shape nhưng **không có tính duy nhất**.
4. Không tạo reversible mapping hoặc mã hóa.
5. Không bảo đảm field nên được trả cho người nhận; cần policy trước khi gọi hàm.
6. Không giải quyết multi-field consistency và check digit.
7. Thông báo lỗi không echo input, nhưng hệ thống gọi hàm cũng không được in raw request trong exception handler.

Nếu output được dùng để kiểm tra xác thực hoặc phân biệt người dùng, mask cố định không đáp ứng chức năng. Cần phân tích lại requirement, không “sửa nhanh” bằng cách giữ một phần secret không được phép.

## 10. Python: thao tác theo schema và kiểm tra đầu ra

Một phiên bản Python hỗ trợ viết test đơn giản:

```python
import re

DEMO_PATTERN = re.compile(r"[A-Z]{3}-[0-9]{4}-[A-Z]{2}", re.ASCII)

def mask_demo_code(value: str) -> str:
    # Chỉ dùng cho mã synthetic demo, không phải FPE.
    if not isinstance(value, str) or DEMO_PATTERN.fullmatch(value) is None:
        raise ValueError("INVALID_DEMO_CODE_FORMAT")

    output = "".join(
        "X" if "A" <= char <= "Z" else
        "0" if "0" <= char <= "9" else
        "-" for char in value
    )

    if DEMO_PATTERN.fullmatch(output) is None:
        raise RuntimeError("MASK_CONTRACT_FAILED")

    return output

assert mask_demo_code("QRS-4827-ZX") == "XXX-0000-XX"
assert mask_demo_code("ABC-9130-DE") == "XXX-0000-XX"
assert len(mask_demo_code("QRS-4827-ZX")) == len("QRS-4827-ZX")
```

Lưu ý điều kiện `else "-"` chỉ an toàn vì **regex đã từ chối mọi ký tự khác `-`** ở vị trí dấu phân cách. Nếu sửa regex để cho phép thêm ký tự, phải sửa mapping và test theo; không được im lặng biến một ký tự lạ thành dấu gạch ngang rồi che lỗi. Với input Unicode hoặc chứa control characters, policy phải xác định từ chối hoặc chuẩn hóa trước khi tạo bản mask, không cho raw dữ liệu chui vào log lỗi.

### Không xây thư viện “mask mọi thứ” bằng regex ký tự

Các domain như ngày tháng, mã quốc gia, số tài khoản hay địa chỉ có tính hợp lệ cao hơn char class. **Một hàm tổng quát không biết domain** có thể làm hỏng semantics hoặc làm lộ các thuộc tính cần che. Thiết kế rule theo **field/schema/version** là đáng tin cậy hơn.

## 11. Giữ shape không bảo đảm checksum hợp lệ

Nhiều mã sử dụng **check digit/checksum** để bắt lỗi nhập. Ví dụ trường có thể yêu cầu:

- Độ dài nhất định.
- Prefix được chấp nhận.
- Tập chữ số ASCII.
- Check digit tính từ phần còn lại.
- Giá trị không nằm trong dải reserved hoặc blocked.
- Quan hệ với loại, vùng, ngày hoặc trạng thái nghiệp vụ.

Một mask bằng toàn 0 có thể **khớp regex** nhưng thất bại ở checksum hoặc kiểm tra prefix. Ngược lại, một mã đi qua checksum **không có nghĩa** đó là tài khoản thật, có quyền sử dụng hoặc là dữ liệu test an toàn.

### Các mức kiểm thử

```text
Shape check    -> Chữ/số/dấu phân cách/độ dài đúng?
Syntax check   -> Regex/schema validator chấp nhận?
Domain check   -> Prefix/range/checksum/country/issuer có đúng?
Business check -> Có nhất quán record, state, tenant, timeline?
Safety check   -> Không trùng dữ liệu thật/không kích hoạt sản phẩm thật?
Privacy check  -> Có linkability/inference/recipient risk?
```

**Không viết thuật toán tạo mã nhận dạng thật có checksum hợp lệ chỉ để “test cho tiện” trên hệ thống production.** Nếu một tích hợp yêu cầu dữ liệu hợp lệ, ưu tiên **test credentials, sandbox prefixes, reserved namespaces và fixtures do nhà cung cấp công bố**, với isolation và quyền rõ.

### Trường hợp bắt buộc dùng dữ liệu có format nghiệp vụ

Cần làm rõ “đúng format” bao gồm:
1. Parser/serializer chấp nhận.
2. Validator ứng dụng chấp nhận.
3. Referential integrity không vỡ.
4. Không giao dịch thật hoặc gửi thông báo thật.
5. Không thể nhận dạng hoặc liên kết không được phép với người thật.
6. Retention/cleanup và vùng truy cập test được xác định.

Nếu không chứng minh được những điều đó, không nên gọi dataset “an toàn cho test” chỉ vì đã mask.

## 12. Tính nhất quán, uniqueness và khóa liên kết

Một hệ thống có nhiều bảng:

```text
customers(customer_ref, contact_code)
orders(order_ref, customer_ref)
tickets(ticket_ref, customer_ref)
```

Nếu dùng `XXX-0000-XX` cho **mọi mã liên hệ**, phép JOIN theo mã liên hệ có thể mất ý nghĩa. Mặt khác, nếu giữ nguyên `customer_ref` hoặc sinh stable token từ dữ liệu thật, test dataset vẫn có khả năng link với người thật.

### Các yêu cầu khác nhau

| Yêu cầu | Có thể đáp ứng bằng mask placeholder? | Gợi ý |
| --- | --- | --- |
| UI chỉ hiển thị vị trí ký tự | Có | Static placeholder |
| Kiểm tra kiểu ký tự/độ dài | Có, nếu pattern tương ứng | Test synthetic |
| Uniqueness của cột | Thường không | Synthetic generator/mapping |
| JOIN qua bảng | Không với mask cố định | Dữ liệu synthetic nhất quán hoặc token vault |
| Search theo last4 | Cần đánh giá | Thường không nên đưa last4 tới người không cần |
| Deterministic repeatability | Chỉ với quy tắc mapping đã định | Đánh giá liên kết/tái định danh |
| Reversibility có kiểm soát | Không với placeholder | Token vault/FPE theo thiết kế riêng |
| Ẩn danh tuyệt đối | Không tự kết luận | Threat model/risk review riêng |

### Quy tắc cho dữ liệu test quan hệ

- Tạo **synthetic primary keys** trong miền test riêng.
- Cập nhật mọi foreign key tương ứng bằng cùng mapping đã kiểm soát.
- Không giữ production email/phone trong hidden column để sửa lỗi JOIN.
- Không đưa raw ID/mapping sang môi trường test rộng quyền.
- Nếu phải dựa vào snapshot production, cần approval, quy trình biến đổi, residual-risk review và retention riêng.
- Đừng dùng **stable HMAC/email hash** như bằng chứng dữ liệu đã anonymous.

Đặc biệt với multi-tenant, mapping và khóa liên kết cần không gây **cross-tenant collision hoặc lộ mối quan hệ** ngoài scope được phép.

## 13. Deterministic masking và giới hạn miền giá trị nhỏ

Một phép biến đổi **deterministic** tạo cùng output cho cùng input trong cùng context. Điều đó giúp đồng bộ nhưng cũng làm tăng **linkability**.

Ví dụ, nếu cùng token xuất hiện ở support, order, BI và log, người có quyền xem nhiều hệ có thể nối hoạt động của một khách hàng dù không thấy tên. Nếu miền input chỉ gồm vài trăm giá trị, việc đoán hoặc liệt kê có thể rẻ.

### Những sai lầm phổ biến

- **Hash rồi lấy modulo** để sinh chuỗi chữ số cùng độ dài và gọi FPE. Cách này có thể collision, bias và không có bảo đảm mật mã tương đương.
- **Giữ nguyên prefix rõ** làm lộ nhóm/issuer/tenant.
- **Dùng seed cố định toàn công ty** nên mọi dataset test chia sẻ cùng pseudonym.
- **Cho phép mọi service lookup token → raw** khiến tokenization không giảm khả năng truy cập.
- **Quên domain separation/tweak** và chính sách khóa khi cần bảo vệ ngữ cảnh.
- **Bỏ qua miền giá trị nhỏ**: FPE không làm tăng entropy của thông tin gốc.
- **Không version mapping/algorithm** dẫn tới bản cũ và mới không thể đối soát an toàn.

### Khi nào cần reversible format-preserving transformation?

Chỉ khi có nhu cầu được duyệt để **khôi phục bản gốc** trong một quy trình cụ thể. Khi đó cần:

- Ước lượng miền dữ liệu và bề mặt tấn công.
- Thiết kế kiểm soát ai có quyền mã hóa, giải mã, tra mapping.
- Dùng thư viện/giao thức đã được đánh giá thay vì mật mã tự chế.
- Quản lý khóa, rotation, tweak/context, separation theo tenant/purpose.
- Audit các lần giải mã/lookup, rate limit và đánh giá brute-force.
- Retention cho ciphertext, khóa, token vault, cache và backup.
- Kiểm tra ciphertext có đúng miền và semantics bên nhận yêu cầu.
- Hạn chế export để bên nhận không có khóa hoặc bản raw trừ khi được phép.

**Reversible masking không phải bảo đảm ẩn danh:** còn quyền hoặc khóa để khôi phục thì dữ liệu tiếp tục có khả năng liên kết đến cá nhân.

## 14. Tokenization vault và kiểm soát khả năng tra ngược

Tokenization có thể thay giá trị bằng một token có pattern phù hợp với field đích, trong khi hệ thống riêng giữ mapping.

```mermaid
flowchart TD
  SRC["Nguồn có dữ liệu nhạy cảm"] --> POL{"Purpose + field + action được phép?"}
  POL -- "Không" --> DROP["Không tạo token/không xuất field"]
  POL -- "Có" --> VAULT["Token service theo domain + namespace"]
  VAULT --> TOKEN["Token đúng contract cho hệ được duyệt"]
  TOKEN --> APP["Recipient / application không có raw"]
  APP --> LOOKUP{"Cần tra ngược và có quyền?"}
  LOOKUP -- "Không" --> DENY["Từ chối"]
  LOOKUP -- "Có" --> VAULT
  VAULT --> AUD["Audit lookup metadata"]
  VAULT --> RET["Mapping/keys/backup retention"]
```

### Những kiểm soát cần có

- **Tách quyền tạo token và tra raw**.
- Dùng namespace/tenant/purpose phù hợp.
- Không trả mapping sang BI/test/log hoặc client.
- Token format không chứa direct ID, secret hoặc metadata ngoài nhu cầu.
- Kiểm soát collision, uniqueness, reserved values, lifecycle và key rotation.
- Không để token lookup endpoint trở thành **oracle** xác nhận có một người/mã tồn tại.
- Có rate limiting và quyền theo record, không chỉ role chung.
- Ghi audit metadata khi detokenize nhưng không log raw value.
- Xử lý mapping/backup khi hết purpose hoặc theo yêu cầu hợp lệ.

Token vault có thể giúp **hạn chế nơi cần raw**, nhưng tạo thêm một tài sản phải quản trị. Việc lưu token theo một pattern có thể khiến người đọc nghĩ đó là mã thật; cần metadata và boundary rõ để tránh dùng token trong luồng production không được phép.

## 15. Chọn biện pháp theo loại trường

### Số điện thoại

Giữ prefix hoặc suffix có thể tiết lộ khu vực/nhà mạng hoặc giúp nhận diện cùng người. Nếu giao diện chỉ cần cho biết “đã có số điện thoại”, hiển thị **`Có số liên hệ đã xác minh`** có thể tốt hơn hiển thị chuỗi gồm nhiều dấu `*`. Nếu màn xác nhận của chính chủ cần vài chữ số cuối, xem xét quyền và mức cần thiết.

**Đừng dùng số giả có thể gọi được** trong test/staging; nên dùng môi trường sandbox, reserved numbers được nhà cung cấp chấp nhận hoặc chặn kênh gửi thật.

### Email

Thay chữ trong email nhưng giữ `@domain` có thể lộ tổ chức/cơ quan hiếm. Giữ nguyên toàn domain là một quyết định chia sẻ có rủi ro; một mask `x***@example.test` cũng có thể gợi ý cùng người nếu kết hợp ngữ cảnh.

Nếu chỉ cần kiểm tra email có tồn tại, trả boolean/status. Nếu test email validation, dùng địa chỉ synthetic thuộc miền test thích hợp, không tự gửi email ra Internet.

### Tài khoản/thẻ/thông tin thanh toán

Giữ định dạng có checksum có thể khiến hệ thống khác xem giá trị là thật. Không xây generator “đúng Luhn” rồi dùng vào cổng thanh toán production; sử dụng test credentials/fixtures của provider và test isolation. Đối với log, **không ghi số thẻ hoặc credential chỉ vì có masking**. Quy tắc hiển thị suffix cần theo nhu cầu, chính sách và các yêu cầu chuyên ngành áp dụng.

### Số định danh/giấy tờ

Cấu trúc, chiều dài, prefix hoặc ngày có thể chứa thông tin nhạy cảm. Cần đánh giá pháp lý/nghiệp vụ trong phạm vi áp dụng; không giả định giữ prefix được phép. Nếu processor chỉ cần `verificationStatus`, bỏ toàn bộ field định danh khỏi payload.

### Ngày sinh, ngày giờ, vị trí

`YYYY-MM-DD` là một pattern, nhưng ngày tháng phải hợp lệ và kết hợp với vùng/giới tính/nghề nghiệp có thể tái nhận dạng. Có thể dùng nhóm tuổi/tháng/quý nếu mục đích không cần ngày chính xác. **Generalization/aggregation** thường phù hợp hơn format-preserving substitution từng chữ số.

### Mã tài sản, mã đơn và các ID nội bộ

Không phải mọi ID đều vô hại. Một mã có thể encode tenant, thời gian, sequence, region hoặc khách hàng; gửi một masked ID có thể vẫn cho biết dữ liệu thuộc hệ nào. Dùng **opaque reference** và quyền tra ngược theo need-to-know khi cần định danh nghiệp vụ.

## 16. Field-level policy và quyền nhìn dữ liệu

Định dạng đầu ra phải gắn với quyết định quyền, không gắn cứng theo mỗi field.

| Vai trò/đích (giả lập) | Action | Output mong đợi |
| --- | --- | --- |
| Người không có quan hệ với hồ sơ | Read | Không trả field/record |
| Nhân viên hỗ trợ được gán case | Read status | `verificationStatus`, có thể không cần mã |
| Chính chủ xác nhận một mã | Read masked | Bản mask theo purpose, cần step-up nếu policy yêu cầu |
| Reviewer có thẩm quyền | Review restricted evidence | Đường truy cập riêng, ghi audit, không log raw |
| BI team | Aggregate | Chỉ số thống kê được duyệt |
| Vendor chỉ xử lý status | Receive webhook | Trường status, opaque request reference khi cần |
| Test engineer | Validate pattern | Synthetic fixtures |
| Observability collector | Ingest technical logs | Event code, timing, không ID nhạy cảm |

Cấp `read_masked` không tự cấp `read_raw`, `export_original`, `share_link` hoặc `detokenize`. Việc dùng masked output tại UI không tự cho phép **bulk export** toàn bộ tenant.

### Không tin client yêu cầu `masked=false`

```json
{
  "caseRef": "CASE-EXAMPLE-104",
  "includeRawIdentifier": true,
  "purpose": "debug"
}
```

Các trường như `includeRawIdentifier` hoặc `purpose` từ client là **yêu cầu**, không phải bằng chứng quyền. Backend cần resolve subject, tenant, relationship, purpose và policy từ nguồn đáng tin. Khi policy/classification thiếu, không fallback sang trả raw.

## 17. Dynamic masking ở UI, API và database

### Sai: chỉ che ở frontend

```mermaid
flowchart LR
  DB["DB giữ raw"] --> API["API trả raw JSON"]
  API --> DEV["Browser network/devtools thấy raw"]
  DEV --> UI["UI thay bằng XXX-0000-XX"]
  DEV --> CACHE["Browser cache/extension/analytics"]
```

Nếu dữ liệu nhạy cảm đã tới browser, mask tại giao diện không bảo vệ dữ liệu khỏi người dùng có quyền inspect response. Dùng **server-side authorization và projection**, trả masked value trong API response nếu recipient chỉ được xem masked.

### Query tại nguồn

- Đúng **row/tenant/record** trước khi trả kết quả.
- Không `SELECT *` và serialize entity rộng cho recipient chỉ cần vài field.
- Mask tại DB/view có thể hữu ích với một số kiến trúc; cần kiểm tra **quyền chạy query khác, backup, replication và audit/query logs**.
- Database masking feature có thể chỉ ảnh hưởng kết quả truy vấn theo role, không thay giá trị đã lưu.
- Tránh dùng ORM `toString()` hoặc debug logs để in raw entity.
- Nếu một service phải đọc raw để biến đổi, service đó cần **need-to-know, memory/logging hygiene và secret handling** tương ứng.

### Vị trí mask trong pipeline

| Vị trí | Lợi thế | Rủi ro |
| --- | --- | --- |
| Backend query/view | Ngăn raw vào response | Quyền query khác hoặc admin bypass |
| Service mapper/DTO | Policy theo recipient và workflow | Raw entity đã vào process; logging/caching cần kiểm soát |
| Serializer | Chặn field ngoài contract nếu cấu hình đúng | Serializer khác, fallback, nested object có thể bỏ lọt |
| API gateway | Lớp kiểm soát egress | Thường thiếu ngữ cảnh source/field/purpose đầy đủ |
| Frontend | Hỗ trợ UX | Quá muộn nếu API đã trả raw |
| BI/dashboard | Hiển thị theo role | Warehouse có thể vẫn chứa full source |
| Collector/log viewer | Che khi xem | Raw có thể đã nằm ở log backend |

Tốt nhất là **phối hợp nhiều lớp**, bắt đầu từ việc không đọc/không xuất field không cần.

## 18. Format-preserving masking trong ETL/BI

Một ETL thường có yêu cầu schema tương thích giữa hệ nguồn và đích. Đây là lý do dễ khiến nhóm triển khai muốn **chuyển toàn bộ bảng production sau khi mask**.

### Rủi ro

- ETL có thể lưu raw vào staging trước khi biến đổi.
- Data warehouse nhận cả masked ID và direct identifiers khác trong hidden columns.
- Stable mask qua nhiều bảng cho phép liên kết người dùng.
- Mask cố định phá uniqueness, tính đúng JOIN và phân phối thống kê.
- Prefix, region, event time vẫn tiết lộ người hiếm.
- Snapshot/source backup vẫn chứa raw.
- BI query ad-hoc, nhóm nhỏ và differencing cho suy luận.
- Analytics team có thể mở export ra recipient mới mà không qua review.

### Hướng thiết kế

1. Xác định report cần **cấp cá nhân hay chỉ aggregate**.
2. Chỉ lấy field/record cần, ở nguồn nếu có thể.
3. Nếu cần test schema, ưu tiên synthetic dataset.
4. Nếu cần join, dùng mapping có scope và quyền phù hợp hoặc synthetic relational IDs.
5. Cấm mang raw keys/mapping vào data mart ngoài purpose.
6. Kiểm tra shape **và semantic/business constraints** của dữ liệu đích.
7. Đặt retention cho staging, masked output, log, backup và exported files.
8. Có contract cho recipient mới, không mặc định dữ liệu đã mask là public.
9. Giám sát schema drift và thay đổi source classification.
10. Nếu BI chỉ cần thống kê, giữ aggregate thay record-level pseudonyms.

### Ví dụ SQL định hướng minimization

```sql
-- Query giả lập: báo cáo chỉ cần số lượng, không cần raw identifier.
SELECT
    report_month,
    broad_case_category,
    COUNT(*) AS case_count
FROM approved_case_activity
WHERE tenant_scope = :authorized_scope
  AND report_month BETWEEN :start_month AND :end_month
GROUP BY report_month, broad_case_category;
```

Kết quả là thống kê đã giảm dữ liệu đầu ra, nhưng **không tự vô danh** nếu nhóm rất nhỏ hoặc có khả năng truy vấn lặp/kết hợp nhiều báo cáo. Cần review mức công bố phù hợp.

## 19. Format-preserving masking cho test/staging

Nhu cầu test thường gồm **trông giống cấu trúc thật**, nhưng không có lý do tự động để dùng dữ liệu cá nhân thật.

### Hệ test cần gì?

| Bài test | Cần format? | Cần raw production? |
| --- | --- | --- |
| Hiển thị form nhập mã | Có | Không |
| Kiểm tra regex/chiều dài | Có | Không |
| Kiểm tra thông báo lỗi | Có, với case hợp lệ/không hợp lệ | Không |
| Test uniqueness và FK | Có quan hệ nhất quán | Không; synthetic đủ khi thiết kế tốt |
| Test parser legacy | Cần pattern miền được hỗ trợ | Không nếu có sandbox/test fixtures |
| Load/performance | Cần phân phối kích thước/độ phức tạp | Không nhất thiết |
| Test duplicate detection | Cần tập tình huống tổng hợp có chủ đích | Không cần hồ sơ thật |
| Test privacy incident flow | Cần canary giả | Không cần credential thật |
| Test API external vendor | Cần test endpoints và test identities | Không dùng recipient/credential production |
| Test báo cáo nhóm hiếm | Cần dữ liệu synthetic với nhóm đặc biệt | Không cần record thật |

### Dataset synthetic không nên tạo kênh ngoài ý muốn

- Không dùng email/điện thoại có thể nhận liên lạc thật nếu không có sandbox.
- Không dùng giấy tờ/số thẻ tài chính có thể bị hệ thống production xử lý như thật.
- Không cấp API key production cho job test.
- Cấu hình email/SMS/payment/provider destinations ở môi trường thử nghiệm.
- Không lấy “ẩn danh hóa xong” để bỏ review một bản production snapshot.
- Không ghi full before/after values của production vào log transform hoặc kiểm thử.

### Data utility và privacy trade-off

Nếu biến đổi quá đơn giản, cột unique thành cùng giá trị và test mất ý nghĩa. Nếu giữ quá nhiều prefix/suffix/mối quan hệ gốc, khả năng liên kết tăng. Giải pháp không phải “bớt mask tùy tiện” mà là **tạo test fixtures riêng theo invariants cần kiểm**; chỉ xử lý một bản thật khi thật sự có mục đích và quyền.

## 20. Bản mask vẫn cần classification và retention

Một output format-preserving có thể chứa:

- Quasi-identifiers (độ dài, prefix, thời gian, vùng).
- Stable pseudonyms.
- Thông tin nhạy cảm trong field khác.
- Mapping/keys cho phép tra raw.
- Source lineage liên kết tới cá nhân.
- Derived attributes, hành vi hoặc membership.
- Dữ liệu người thứ ba trong free text.

Vì vậy không nên tự hạ nhãn `RESTRICTED` xuống `PUBLIC`. Quyết định classification phải xem xét **residual risk, purpose, recipient, khả năng tái định danh và bảo vệ mapping/khóa**.

### Bốn vòng đời riêng

1. **Raw source:** retention theo mục đích tác nghiệp/nghĩa vụ.
2. **Masked/tokenized output:** có mục đích/recipient/retention và giới hạn sử dụng riêng.
3. **Mapping/key/vault:** tài sản nhạy cảm có quyền tra, key rotation, backup và thời hạn riêng.
4. **Operational copies:** log, queue, cache, export, index, backup, processor copies.

Xóa bản masked không tự xóa source; xóa source không tự xóa output đã tải; xóa mapping không tự chứng minh output đã anonymous khi còn quasi-identifiers hoặc các bản mapping/khóa khác.

## 21. API response và share contract theo recipient

Một recipient cần biết một kết quả xác minh có thể không cần bất kỳ mã định danh đã mask nào.

### Payload dư

```json
{
  "requestRef": "REQ-EXAMPLE-104",
  "verificationStatus": "VERIFIED",
  "maskedIdentityCode": "XXX-0000-XX",
  "maskedPhone": "000-000-0000",
  "documentType": "RARE_DOCUMENT_CLASS",
  "rawDocumentRef": "RESTRICTED-DOC-EXAMPLE"
}
```

Ngay cả khi mask, các field `documentType`, `rawDocumentRef` hoặc việc có một mã định danh có thể ngoài nhu cầu của recipient.

### Payload tối thiểu hơn

```json
{
  "requestRef": "REQ-EXAMPLE-104",
  "verificationStatus": "VERIFIED"
}
```

`requestRef` vẫn là reference có thể liên kết. Bên nhận cần contract: purpose, quyền, retention, bản sao, field set và cách xử lý khi sửa/xóa nguồn. **Masking là một kỹ thuật xử lý field, không thay thế transfer minimization hoặc external sharing control.**

### Khuyến nghị theo mức chia sẻ

- **Internal support view:** masked representation khi thực sự cần và đúng case assignment.
- **Partner webhook:** status và opaque reference; tránh gửi masked code nếu không cần.
- **Email/SMS:** thông tin đủ cho người nhận đã xác minh, tránh prefix/suffix ngoài purpose.
- **Export CSV/PDF:** field allowlist, hidden sheet/text layer/metadata validation; recipient approval.
- **Dashboard public:** aggregate và disclosure risk review, không chỉ mask từng record.

## 22. Log redaction: giữ format trong log có thể không cần thiết

Một logger có thể muốn ghi `XXXX-XXXX-1234` để “dễ debug”. Nhưng **một dòng log có đủ khả năng liên kết** khi kết hợp với trace ID, IP, timestamp và actor. Nếu chỉ cần biết thao tác thành công/thất bại, đừng ghi cả mã đã mask.

### Event phù hợp hơn

```json
{
  "event": "identity_format_validation",
  "outcome": "FAILED",
  "reasonCode": "INVALID_PATTERN",
  "fieldCode": "DEMO_IDENTIFIER",
  "correlationId": "CORR-EXAMPLE-107"
}
```

Không nên:

```text
log.warn("Invalid identifier: {}", rawIdentifier)
log.info("Masked identifier for debugging: {}", maskedLastFour)
log.error("Request={} response={}", request, response)
```

Hệ thống log còn có **MDC, SQL bind parameter capture, HTTP access logs, tracing attributes, APM agent, DLQ, crash reports**. Mask chỉ ở application DTO không tự làm sạch các đường đó.

### Nguyên tắc

- **Không log raw credential/secret**, không lưu suffix chỉ vì có thể.
- Dùng mã sự kiện, field code, lỗi validation, source ref an toàn và thời gian.
- Nếu cần điều tra, truy cập nguồn qua quy trình restricted, không mở raw logging đại trà.
- Audit người quyết định/chính sách mask, không lưu old/new raw field.
- Bảo vệ log storage/retention/processor như một tài sản khác.

## 23. OCR, ảnh, free text và format-preserving masking

Mọi ví dụ ở trên giả định một trường định dạng có cấu trúc rõ. Với **OCR, tài liệu, ảnh, audio, free text**, giữ format quá mức có thể tiết lộ nhiều thông tin.

### Các trường hợp

- **OCR text:** thay số bằng 0 nhưng giữ vị trí, độ dài, nhãn trường và bố cục; có thể lộ cấu trúc giấy tờ.
- **PDF:** vẽ hình che hoặc thay bằng ký tự giả nhưng text layer/revision/attachment còn raw.
- **Ảnh:** che một vùng nhưng EXIF, nền ảnh, mã QR hoặc phần khác vẫn nhận dạng.
- **Free text:** thay chữ bằng X nhưng giữ từ dài/ngắn, dấu câu và chuỗi sự kiện hiếm.
- **Audio/video:** thay tên trong transcript không xóa giọng nói, khuôn mặt hoặc nguồn audio.
- **JSON blob:** field lồng nhau có thể chứa raw value ngoài quy tắc nhận dạng field.

### Khi nào nên redaction hoàn toàn?

Nếu không có yêu cầu nghiệp vụ để giữ cấu trúc, **loại bỏ toàn phần** nội dung hoặc chỉ xuất mã trạng thái là lựa chọn an toàn hơn. Với tài liệu cần làm bản chia sẻ, phải xác minh bản xuất đã loại **text layer, metadata, embedded objects, thumbnails, cache** phù hợp; không chỉ kiểm tra hình ảnh hiển thị.

**“Format preserving” trên một trang PDF không có nghĩa bản PDF đã được redact an toàn.** Đây là hai tầng xử lý độc lập.

## 24. AI/RAG/embeddings: không dùng mask làm lá chắn cuối

Một ứng dụng AI có thể dùng masking để tạo prompt hoặc tài liệu tìm kiếm, nhưng vẫn cần kiểm tra **quyền và mục đích trước retrieval**.

### Các điểm rủi ro

- Retrieval lấy chunk của tenant khác rồi mới mask → dữ liệu đã vượt boundary vào process/model.
- Mask trực tiếp mã định danh nhưng giữ mô tả sự kiện hiếm trong text.
- Prompt template lồng raw entity bên cạnh masked field.
- Provider logging/tracing giữ bản prompt nguyên trước khi được mask.
- Embedding có thể mang khả năng liên kết với nguồn; không tự anonymous.
- Cache dùng một masked ID làm key chung cho nhiều tenant.
- Model tool call nhận `includeRaw=true` và bypass rule.
- Output có citation/title chứa tên hoặc metadata gốc.
- File export từ AI workflow chứa một hidden field không được mask.

### Thiết kế tốt hơn

1. Resolve **caller, purpose, tenant, resource ACL và action**.
2. Chỉ retrieval tài liệu/chunk được phép.
3. Query projection trước tạo prompt; bỏ field không cần.
4. Áp masking/redaction theo contract nếu một phần format thực sự cần.
5. Kiểm tra output/citation và destination/provider.
6. Không ghi prompt/chunk/raw tool response mặc định.
7. Gắn source lineage, version, retention và deletion/invalidation cho cache/index.
8. Review provider, subprocessors và quyền sử dụng input cho training/eval như purpose riêng.
9. Khi nguồn thay đổi/xóa, đánh giá các bản dẫn xuất, không hứa mask đã ẩn danh toàn bộ.

Ví dụ chatbot chỉ cần trả `verificationStatus` thì tốt nhất gọi API trạng thái đúng quyền, **không gửi mã giấy tờ đã mask vào model**.

## 25. Chính sách masking theo field và purpose

Một policy cần nói rõ:

- Tài sản nguồn, field ID, loại và classification.
- Purpose và action được phép.
- Người nhận/role, tenant/compartment.
- Đặc điểm format được giữ và phần bắt buộc che.
- Trường hợp **omit/redact** thay vì mask.
- Có yêu cầu validity/checksum/uniqueness hay không.
- Dữ liệu kết quả có cần reversible hoặc cross-row consistency không.
- Output format/schema và source version.
- Biện pháp giảm nguy cơ liên kết/tái nhận dạng.
- Logging/egress/retention và bản sao.
- Owner, approver, policy version, tests và điều kiện review.

### YAML minh họa cho mã giả

```yaml
format_preserving_masking_policy:
  policy_id: MASK-DEMO-CODE-EXAMPLE-V1
  state: DRAFT_FOR_REVIEW
  owner_role: support-data-owner
  processing_activity_ref: ACT-SUPPORT-CASE-STATUS
  purpose_ref: show_authorized_code_shape

  source:
    asset_ref: DEMO-CASE-RECORDS
    field_ref: demo_code
    classification_ref: RESTRICTED-CASE-METADATA
    source_of_truth_ref: APPROVED-CASE-SERVICE

  subject_and_scope:
    required_action: read_masked_code_shape
    require_tenant_scope: true
    require_case_relationship: true
    allowed_audience:
      - authorized_case_support_view
    cross_tenant_transfer: forbidden

  output:
    transformation: non_reversible_fixed_placeholder
    input_pattern: "^[A-Z]{3}-[0-9]{4}-[A-Z]{2}$"
    output_pattern: "^[A-Z]{3}-[0-9]{4}-[A-Z]{2}$"
    mask_letters_as: X
    mask_digits_as: "0"
    preserve_separators: true
    preserve_prefix: false
    preserve_suffix: false
    preserve_source_uniqueness: false
    do_not_use_as_lookup_key: true
    unknown_fields: reject
    invalid_source_format: omit_and_flag_metadata_only

  alternatives:
    recipient_does_not_need_field: omit
    logging_context: omit
    high_risk_external_release: deny_or_review
    test_dataset: use_synthetic_fixtures

  privacy:
    raw_values_in_logs: false
    source_retention_ref: CASE-SOURCE-RETENTION
    masked_output_retention_ref: MASKED-VIEW-CACHE-RETENTION
    mapping_required: false
    recipient_sharing_review_required: true

  governance:
    policy_version: 1
    reviewer_role: privacy-and-data-governance
    approval_ref: null
    unit_test_ref: null
    egress_test_ref: null
```

**Đây là policy mẫu để học, không phải cú pháp tự hoạt động của Spring Boot hoặc một engine masking.** `DRAFT_FOR_REVIEW` và `approval_ref: null` nghĩa là **chưa được duyệt**, không được suy ra triển khai production đã được phép. Những chuỗi mẫu không phải chuẩn định danh thực tế.

### Không dùng giá trị cấu hình làm bằng chứng

Khai báo `preserve_suffix: false` không đủ nếu một serializer hoặc log khác vẫn xuất last4. Phải kiểm thử **payload cuối ở mọi đường egress**. Tương tự, `raw_values_in_logs: false` chỉ có ý nghĩa khi producer/SDK/collector được cấu hình và xác minh.

## 26. Contract đầu ra và validation cho API

Một JSON Schema có thể xác minh shape của field masked, nhưng không tự xác minh field đó nên được chia sẻ cho ai.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "MaskedCaseDemoView",
  "type": "object",
  "additionalProperties": false,
  "required": ["caseRef", "demoCodeMasked"],
  "properties": {
    "caseRef": {
      "type": "string",
      "maxLength": 64
    },
    "demoCodeMasked": {
      "type": "string",
      "pattern": "^[A-Z]{3}-[0-9]{4}-[A-Z]{2}$",
      "maxLength": 11
    }
  }
}
```

Output:

```json
{
  "caseRef": "CASE-EXAMPLE-104",
  "demoCodeMasked": "XXX-0000-XX"
}
```

**Kiểm thử phải xác nhận:**

1. Format đầu ra được giữ ở mức đã chọn.
2. Không còn giá trị raw hay suffix/prefix bị cấm.
3. Không có field thừa trong nested response/error path.
4. Caller đúng tenant/case/action/purpose.
5. Nếu caller không cần field, API **omit** field thay vì trả masked không cần.
6. Response cache không dùng chung cho user/tenant khác.
7. File export, log, APM, webhook không dùng serializer raw khác.
8. Retention/recipient và source lineage không bị mất.

`additionalProperties: false` chỉ có tác dụng nếu JSON Schema được **áp dụng thực tế**; nó không thay source-level authorization, chống IDOR hay ngăn lỗi ở một API khác.

## 27. Khi policy hoặc định dạng thay đổi

Một schema có thể thay đổi từ `AAA-1234-ZZ` thành `AAA-123456-ZZ`, hoặc business owner thêm một trường mới chứa thông tin nhạy cảm.

### Quy trình thay đổi

1. Xác định owner, mục đích, field classification và format specification mới.
2. Xem liệu recipient **vẫn cần field** hay có thể bỏ.
3. Version policy/masking contract và output schema.
4. Cập nhật đầu vào/đầu ra, separator handling, validator và test fixtures.
5. Kiểm tra độ dài ký tự, Unicode, invalid values, null/empty và edge cases.
6. Kiểm tra impact tới uniqueness, FK, BI, UI layout và consumer.
7. Kiểm tra masking trên error path, export, log và test data.
8. Review residual disclosure risk: phần format mới có lộ prefix hoặc ngày không?
9. Rollout có kiểm soát; chặn unknown format nếu không có rule.
10. Xử lý cache/output cũ và alert khi policy drift.
11. Ghi audit policy version/approver, không lưu raw values.
12. Đối soát bên nhận, backup và processor khi có dữ liệu cũ.

### Không tự fallback sang raw

```text
BAD:
  if format_known:
      return mask(value)
  else:
      return value  # rò dữ liệu khi schema mới xuất hiện
```

Thay bằng:

```text
SAFER:
  if format_known AND authorization_allowed:
      return mask(value)
  if policy_requires_field_but_format_unknown:
      return omit_field_and_raise_metadata_alert
  return omit_field
```

Chính sách thực có thể trả `DENY/REVIEW` toàn request nếu không thể đáp ứng contract an toàn. Không được in raw value vào thông báo “unsupported format”.

## 28. Đánh giá rủi ro còn lại sau masking

Một masked view chỉ giữ format có thể vẫn hỗ trợ:

- **Singling out:** giá trị/sự kiện hiếm làm tách một người.
- **Linkability:** stable mask lặp ở nhiều hệ hoặc export.
- **Inference:** prefix, length, địa lý/ngày giờ và các field không mask suy ra thông tin.
- **Membership:** mã hoặc pattern cho thấy một người thuộc nhóm dữ liệu nhạy cảm.
- **Enumeration:** thử tất cả giá trị của miền nhỏ.
- **Reidentification:** ghép dữ liệu masked với nguồn công khai, logs hoặc vendor copy.
- **Unauthorized access:** một tài khoản không được phép vẫn có thể thu thập hàng nghìn masked rows.
- **Secondary use:** output được dùng cho training/marketing khi không có purpose riêng.

### Ma trận rủi ro

| Nguy cơ | Ví dụ | Kiểm soát bổ sung |
| --- | --- | --- |
| Prefix lộ nguồn phát hành | Giữ ba ký tự đầu mang ý nghĩa tổ chức | Không giữ prefix nếu không cần |
| Suffix cho liên kết | Nhiều sự kiện cùng last4 | Mask toàn bộ hoặc không log |
| Dữ liệu tổng hợp nhóm nhỏ | Bucket chỉ có một người | Suppression/aggregation review |
| Stable token trên nhiều tenant | Token nối được hoạt động | Scope/tokenization design và access limits |
| Lookup oracle | API cho biết token tồn tại | Authorization, rate limit, response disclosure policy |
| Mapping/key lộ | Detokenization không kiểm soát | Key/vault IAM, audit, rotation |
| Schema drift | Field mới không mask | Default deny/omit, contract tests |
| Raw bên nhận | ETL chuyển source trước khi mask | Projection/mask ở trước trust boundary |
| Backup/restore | Bản raw được hồi sinh | Current policy và deletion reconciliation |
| File metadata | Hidden sheet/text layer còn raw | Inspect output thực, không chỉ UI |
| Người nhận mới | Output được share công khai | Recipient/purpose review trước egress |

Không gọi output “anonymous” hoặc `PUBLIC` nếu chưa có **đánh giá độc lập đúng bối cảnh**; format-preserving masking không tạo bảo đảm pháp lý mặc định.

## 29. Audit masking: chứng minh quy tắc mà không lưu nguyên giá trị

Một sự kiện audit cho lần xuất dữ liệu đã mask thường chỉ cần:

```yaml
masking_audit_event:
  event_id: MASK-EVENT-EXAMPLE-001
  occurred_at: "2026-11-30T09:30:00+07:00"

  source:
    asset_ref: CASE-EXAMPLE-104
    field_ref: demo_code
    source_version: 8
    classification_ref: RESTRICTED-CASE-METADATA

  request:
    actor_ref: SUPPORT-AGENT-EXAMPLE-02
    action: read_masked_code_shape
    tenant_ref: TENANT-EXAMPLE-A
    purpose_ref: ACT-SUPPORT-CASE-STATUS

  decision:
    policy_ref: MASK-DEMO-CODE-EXAMPLE-V1
    policy_version: 1
    result: ALLOW_MASKED
    output_contract_ref: MASKED-CASE-VIEW-V1

  delivery:
    recipient_ref: AUTHORIZED-CASE-UI
    event_outcome: RESPONSE_PREPARED
    downstream_copies_state: NOT_APPLICABLE_TO_THIS_EVENT

  privacy:
    raw_input_logged: false
    masked_value_logged: false
    audit_retention_policy_ref: MASKING-AUDIT-RETENTION
```

`RESPONSE_PREPARED` **không chứng minh recipient đã nhận**; và một log `raw_input_logged: false` không thể thay kiểm thử thực. Audit nên ghi **field ref, policy, decision, owner, action, source version, output contract, outcome** chứ không nhân bản old/new raw và masked values khi không cần.

### Nếu audit cần truy nguyên một quyết định

Lưu reference tới nguồn hoặc evidence store có quyền, retention và tính toàn vẹn phù hợp. Không đưa bản gốc vào event bus hoặc SIEM chỉ để sau này giải thích. ID dùng truy nguyên cũng có thể là dữ liệu liên kết, cần phân quyền.

## 30. Retention, xóa và restore đối với bản mask

Masking có thể tạo thêm **output assets**:

- Snapshot test/staging.
- Cache của UI masked view.
- Export CSV/PDF hoặc report.
- Event/webhook và DLQ.
- BI materialized view.
- Search index hoặc RAG chunk.
- Token mapping, key vault và backup.
- Log, trace, incident ticket và observability vendor.
- Bản sao ở processor hoặc subprocessor.

### Không tự coi một bản masked là vô hại

Một dataset có stable token hoặc quasi-identifiers cần retention/ACL riêng. Một bản mask placeholder có thể ít rủi ro hơn nhưng vẫn chứa thông tin nghiệp vụ hoặc các field khác nhạy cảm.

### Khi nguồn hết retention

1. Xác định source asset và các output version theo lineage.
2. Kiểm tra nghĩa vụ giữ, hold và purpose còn lại.
3. Xóa/hạn chế nguồn theo chính sách; không mặc định giữ raw chỉ vì có masked output.
4. Xử lý token vault/mapping/keys theo purpose/retention riêng.
5. Invalidate cache, index, RAG và các report phụ thuộc.
6. Đối soát file, log, export, processor và backup theo khả năng thực.
7. Ghi scope đã xác nhận; không tuyên bố mọi bản đã xóa khi còn pending.
8. Nếu restore snapshot cũ, áp lại classification/access/deletion decisions **trước phục vụ**.

**Revocation và deletion khác nhau:** thu hồi quyền xem masked value không xóa các bản đã tải. Cần biết bên nhận có thể đã lưu bản sao và quy trình nào áp dụng.

## 31. Kiểm thử format-preserving masking

Một bộ test mạnh cần kiểm tra **format, không lộ nội dung, hành vi nghiệp vụ và quyền**; dùng dữ liệu synthetic.

### Ma trận test

| Ca kiểm thử | Kết quả kỳ vọng |
| --- | --- |
| Input `QRS-4827-ZX`, schema demo | Output `XXX-0000-XX` |
| Hai input khác nhau | Có thể cho cùng mask; không dùng mask làm unique key |
| Format không khớp | Omit/deny/review theo policy, không echo input |
| Null/empty | Quy tắc xử lý rõ, không fallback raw |
| Chữ thường trong field chỉ cho uppercase | Validator từ chối hoặc chuẩn hóa đúng rule đã duyệt |
| Unicode digit/chữ có dấu | Không âm thầm áp regex ASCII và chép raw |
| Chuỗi rất dài | Giới hạn length, không gây CPU/memory quá mức |
| Dấu separator sai vị trí | Từ chối/không xuất |
| Prefix chứa thông tin nhạy cảm | Không giữ prefix khi không có purpose |
| Last4 của secret trong log | Không ghi raw/suffix nếu log không cần |
| Mask trông đúng regex nhưng checksum fail | Test phân biệt syntax và domain validity |
| Mask cố định dùng cho cột UNIQUE | Test phát hiện collision |
| JOIN qua masked foreign key | Test phát hiện mất consistency, dùng synthetic mapping |
| Stable token qua tenant A/B | Test đánh giá linkability và scope |
| Người không có role/assignment | Không trả masked field/record |
| Tenant A yêu cầu record tenant B | `DENY`, không lộ existence/metadata |
| Role `read_masked` yêu cầu raw export | `DENY` tại API/worker |
| Client gửi `includeRawIdentifier=true` | Không mở quyền |
| Schema mới thêm field `identityText` | Output contract chặn field thừa |
| DTO masked nhưng mapper log raw entity | Logging test thất bại |
| Frontend che nhưng API trả raw | Integration test thất bại |
| Database masking view còn đường SELECT raw | Quyền và test bypass phải xử lý |
| BI chỉ cần COUNT nhưng giữ stable tokens | Review; ưu tiên aggregate |
| ETL staging lưu raw trước masking | Test lineage/copy policy phát hiện |
| JSON nested chứa raw ID khác | Schema/content validation phát hiện |
| PDF che hình nhưng text layer còn | Không phát hành, redaction validation fail |
| CSV export có hidden sheet/raw metadata | Không phát hành |
| Processor nhận masked mã ngoài purpose | Egress contract chặn field |
| RAG retrieval có chunk ngoài quyền | Chặn trước prompt, không dựa mask sau retrieval |
| Provider AI logs còn raw prompt | Test connector/provider config, reconcile |
| Mapping lookup không đúng action | `DENY`; audit metadata |
| Key rotation thay format ngoài contract | Version/change tests và backward compatibility |
| Source được nâng nhãn | Re-evaluate output grants và cache |
| Backup restore chứa raw trước khi mask | Reapply current policy trước serving |
| Data retention nguồn hết nhưng test snapshot còn | Cleanup/reconciliation với owner/policy |
| Debug exception in raw value | Không log input; metadata-only error |

### Test theo bốn tầng

1. **Transformation unit test:** input/output pattern, length, char classes, exceptions và collision.
2. **Authorization/API test:** subject, role, tenant, purpose, resource/action và response schema.
3. **Pipeline/recipient test:** ETL, file, log, webhook, cache, processor, RAG và mọi sink.
4. **Lifecycle test:** source changes, retention, revoke, backup restore và copy reconciliation.

Một unit test `masked.matches(regex)` không thể chứng minh dữ liệu không còn liên quan cá nhân hoặc không thể khôi phục.

## 32. Property-based test với dữ liệu synthetic

Với một miền format đơn giản, có thể sinh nhiều input giả để kiểm:

- Độ dài output đúng.
- Các ký tự ở vị trí chữ/số/dấu phân cách.
- Kết quả không chứa input raw.
- Không có exception message ghi input.
- Không có output không hợp lệ khi input hợp lệ.
- Input sai format không biến thành raw fallback.
- Không có thay đổi behavior theo locale ngoài dự kiến.

### Pseudocode assertions

```text
GIVEN generated synthetic inputs matching AAA-9999-AA
WHEN mask_demo_code is called
THEN every output matches ^[A-Z]{3}-[0-9]{4}-[A-Z]{2}$
 AND output character count equals input character count
 AND output punctuation positions equal the required schema
 AND raw input is absent from output, logs and error messages

GIVEN caller lacks permission to view a case
WHEN masked code API is requested
THEN no masked or raw field is returned
 AND backend does not disclose cross-tenant metadata

GIVEN output shape passes regex
 BUT downstream requires a checksum, uniqueness or FK
WHEN compatibility tests run
THEN shape-only mask is rejected for that use case

GIVEN new source schema includes a sensitive nested field
WHEN API/export is produced
THEN unknown fields are omitted/blocked
 AND the new field does not appear in any recipient payload
```

### Không kiểm property “raw input absent” như bảo đảm duy nhất

Một mask có thể lộ đủ prefix/suffix để link, dù không chứa toàn bộ chuỗi gốc. Một output trùng input có thể xảy ra trong những miền có toàn placeholder hoặc khi thuật toán được thiết kế sai. Kiểm thử cần **threat model, field semantics và người nhận**, không chỉ so sánh hai chuỗi.

## 33. Metrics và kiểm soát drift

| Chỉ số | Ý nghĩa |
| --- | --- |
| `masking_rule_coverage` | Bao nhiêu field/output có owner/purpose/policy/version |
| `unknown_format_rejections` | Source format mới chưa có rule |
| `mask_output_schema_violations` | Output không đúng pattern/contract |
| `raw_field_egress_attempts` | Lượt xuất raw khi chỉ được masked |
| `masking_bypass_findings` | Direct API/DB/log/export tránh được mask |
| `stable_linkage_risk_findings` | Token/suffix liên kết các dataset ngoài purpose |
| `format_checksum_failures` | Legacy validator nhận dữ liệu không hợp lệ |
| `uniqueness_collision_failures` | Mask làm vỡ unique constraints |
| `referential_integrity_breaks` | Quan hệ synthetic/transform bị hỏng |
| `tenant_scope_denials` | Đường cross-tenant bị chặn |
| `policy_version_drift` | Nơi dùng version rule không khớp |
| `masked_output_retention_overdue` | Output đã mask vẫn giữ quá hạn |
| `mapping_lookup_policy_denials` | Cố tra raw ngoài thẩm quyền |
| `raw_log_or_backup_copy_findings` | Raw xuất hiện ở đường phụ |
| `processor_deletion_pending` | Bên nhận chưa xác minh xử lý bản sao |
| `restore_reintroduced_raw_assets` | Restore tái phát dữ liệu trước masking |

Không ghi raw value vào metric label để đo rule. Dùng **field type, policy version, event code, category, outcome và count**, bảo đảm metadata vẫn có quyền và retention.

### Theo dõi khi format thay đổi

Một producer thêm dấu mới, length mới, trường Unicode hoặc prefix mang ý nghĩa mới phải tạo **change review**. Không tự áp rule cũ rồi chấp nhận output có ý nghĩa khác. Nếu format không được nhận biết, **đừng trả raw để “giữ ứng dụng chạy”**.

## 34. Lộ trình triển khai trên hệ thống hiện có

Một sản phẩm legacy có thể dùng mã nhận dạng trong UI, log, API và test data. Cần migration có kiểm soát:

1. **Inventory:** field, nguồn, labels, purpose, owners, endpoints, downstream copies.
2. **Xác định nhu cầu format:** chỉ shape, regex, checksum, uniqueness, FK hay reversible?
3. **Đánh giá người nhận:** UI, support, BI, vendor, test; họ có thật cần field không?
4. **Loại trường không cần:** ưu tiên omission/aggregate trước khi thiết kế mask.
5. **Threat model:** prefix/suffix, stable linkage, small domain, mapping access và auxiliary data.
6. **Chọn phương pháp:** placeholder mask, synthetic data, redaction, token vault hoặc FPE được đánh giá.
7. **Định nghĩa policy/schema:** field ID, output pattern, errors, authz, version, retention.
8. **Đưa enforcement tới nguồn:** backend/query/mapper, không chỉ frontend.
9. **Kiểm thử:** unit, property, business validators, cross-tenant, egress, logs, backup.
10. **Migration consumers:** công bố version, thay contract nếu format đổi, đánh giá compatibility.
11. **Tắt raw output cũ:** legacy API/export/log paths, quyền service account, debug flags.
12. **Xử lý bản sao lịch sử:** BI, test, log, vendor, archive và backup theo policy.
13. **Giám sát:** metrics/alerts, schema drift và linkability risk.
14. **Review lại khi thay đổi:** nhãn, purpose, recipient, schema, key/mapping hoặc model/provider.

### Tránh migration làm mất nghiệp vụ

Nếu hệ thống cần uniqueness/FK, không đổi trực tiếp tất cả mã thành `XXX-0000-XX`. Nếu hệ thống chỉ hiển thị chuỗi, không cần triển khai một token vault phức tạp. **Đặt yêu cầu kỹ thuật đúng mức tối thiểu cần thiết** vừa tiết kiệm chi phí vừa giảm rủi ro.

## 35. Những lỗi thiết kế thường gặp

1. **Nghĩ format-preserving masking luôn là FPE.**
2. **Dùng hash modulo để “tự chế FPE”** mà không chứng minh tính mật mã, tính duy nhất hoặc rủi ro miền nhỏ.
3. **Chỉ giữ chiều dài rồi báo checksum hợp lệ.**
4. **Giữ nguyên checksum cũ sau khi đổi chữ số**, dẫn tới mã sai.
5. **Dùng masked placeholder làm unique key**, mọi record trùng.
6. **Dùng mã đã mask làm foreign key** mà không quản lý mapping.
7. **Giữ prefix/suffix theo thói quen**, lộ vùng, issuer hoặc khả năng liên kết.
8. **Hash email rồi gọi anonymous**, bỏ qua dictionary và stable linkage.
9. **FPE ciphertext được coi là public**, dù người nhận có khóa/mapping hoặc nguồn phụ.
10. **Mask trên frontend sau khi API trả raw.**
11. **Chỉ mask dashboard**, data warehouse và export vẫn giữ source.
12. **Cho client yêu cầu `mask=false`**, không check role/tenant/purpose.
13. **Không phân biệt quyền view và export**, một agent tải hàng nghìn masked records.
14. **Không kiểm tra cross-tenant**, dữ liệu bị lộ dù field masked.
15. **Mask toàn bộ số thẻ/định danh rồi đưa vào cổng production**, không có sandbox.
16. **Dùng email/phone giả có thể liên lạc thật** trong test.
17. **Sao chép production snapshot để mask ở môi trường test**, raw đã vượt trust boundary.
18. **Coi regex pass là dữ liệu synthetic an toàn**, thiếu domain/business checks.
19. **Bỏ qua Unicode/normalization**, xử lý sai length và char class.
20. **Giữ cấu trúc free text/ảnh/PDF quá chi tiết**, vẫn lộ thông tin.
21. **Che hình chữ nhật trên PDF nhưng text layer còn raw.**
22. **Cho phép serializer nested object ngoài contract**, field mới không được mask.
23. **Log raw khi format invalid**, lỗi lại tạo bản nhạy cảm.
24. **Dùng stable token toàn công ty**, liên kết hoạt động nhiều hệ/tenant.
25. **Không kiểm soát detokenization API**, token trở thành đường tra raw.
26. **Không version key, mapping, format contract**, không thể giải thích output cũ.
27. **Quên backup/restore**, raw dữ liệu xuất hiện lại.
28. **Không xử lý retention của masked output**, giữ mã giả và các bản liên kết vô hạn.
29. **Nâng nhãn nguồn nhưng không đánh giá lại masked view**, quyền cũ vẫn mở.
30. **Gửi masked mã cho vendor không có nhu cầu**, sai purpose dù đã che.
31. **Cho rằng output không chứa raw substring là vô danh**, bỏ qua inference.
32. **Không review tính đúng của số liệu sau mask**, làm sai BI và testing.
33. **Không ghi outcome thật**, báo all copies deleted sau khi xóa một cache.
34. **Gắn field `masked=true` trong JSON là bằng chứng bảo vệ**, không kiểm payload.
35. **Đặt rule “nếu không khớp format thì trả nguyên văn”**, fail-open nghiêm trọng.
36. **Sử dụng mã có vẻ hợp lệ cho giao dịch test ngoài ý muốn**, gây side effect thực.
37. **Không tách quyền storage và mapping**, ai đọc output cũng có thể tra raw.
38. **Dùng retention dài hơn vì “đã mask”**, không có purpose cụ thể.
39. **Bỏ qua processor/AI provider logs**, data source vẫn bị giữ ở nơi khác.
40. **Không kiểm thử schema drift và lỗi ngoại lệ**, chỉ kiểm happy path.

## 36. Bài thực hành tổng hợp: masking theo format cho nền tảng hỗ trợ

Một nền tảng hỗ trợ và xác minh có các tài sản:

- **A — `customer_profile`:** email, điện thoại, địa chỉ, account ID.
- **B — `support_case`:** case ID, tenant, status, agent được phân công.
- **C — `identity_document`:** ảnh giấy tờ cho activity xác minh đặc biệt.
- **D — `identity_ocr_text`:** nội dung OCR từ C.
- **E — `verification_status`:** kết quả nghiệp vụ đã được duyệt.
- **F — `demo_reference_code`:** trường mã giả lập định dạng `AAA-1234-ZZ`, một số UI cũ dùng pattern đó.
- **G — `analytics_report`:** chỉ số ticket theo tuần, hiện giữ stable customer hash.
- **H — `test_dataset`:** snapshot production được biến đổi bằng cách thay mọi số 0.
- **I — `logs_and_backups`:** log, trace, archive và snapshot.
- **J — `processors`:** vendor OCR, SaaS hỗ trợ và model provider có thể giữ bản sao.

Có những yêu cầu:

1. Nhân viên support được xem F theo đúng case nhưng không có quyền đọc C/D.
2. UI cũ yêu cầu trường hiển thị đúng pattern `AAA-1234-ZZ`.
3. Job test muốn giữ uniqueness và FK khi sinh dữ liệu giả từ H.
4. BI chỉ cần biết số ticket được giải quyết theo tuần.
5. Đối tác xử lý tiếp chỉ cần E nhưng API đang gửi A, C, D và F đã mask.
6. Log lỗi format hiện in cả giá trị raw F để debug.
7. Một dev đề xuất `SHA256(email) % 10^N` rồi gọi đó là FPE và anonymous.
8. Một guest tải được CSV masked của tenant khác.
9. RAG được cho truy xuất C/D rồi mask output sau khi model đã nhận prompt.
10. Một snapshot backup trước khi đổi policy vẫn chứa source raw.
11. Trường F sắp đổi pattern, thêm prefix mới có ý nghĩa nguồn nghiệp vụ.
12. Bên nhận mới muốn dùng F masked để nối với tập dữ liệu bên ngoài.

### Nhiệm vụ

1. Lập **inventory và field classification** cho A–J: owner, purpose, label, source, recipient, retention và bản sao.
2. Với từng yêu cầu, chọn **omit, redaction, shape-only masking, synthetic data, aggregation, tokenization hoặc FPE cần review**.
3. Viết Java/Python function cho F: `AAA-1234-ZZ` → `XXX-0000-XX`, xử lý input sai format theo fail-safe.
4. Giải thích vì sao mask cố định **không đáp ứng uniqueness/FK** và cách tạo synthetic relational fixtures.
5. Lập policy YAML cho masked UI field và phân biệt `read_masked` với `read_raw`/`export`.
6. Đề xuất output phù hợp cho vendor chỉ cần status E và cho BI chỉ cần số lượng.
7. Đánh giá đề xuất hash-modulo: collision, dictionary, predictability, lack of FPE guarantees, linkability.
8. Thiết kế kiểm thử **shape, regex, checksum/domain, business validity, privacy, egress, tenant và retention**.
9. Đề xuất remediation cho log raw cũ, test snapshot và backup restore.
10. Lập quy trình change review khi format F và người nhận thay đổi.

### Hướng giải

| Điểm | Hướng xử lý | Vì sao |
| --- | --- | --- |
| **UI hỗ trợ F** | Dynamic mask `XXX-0000-XX` nếu đúng quyền | Giữ pattern UI, không trao raw |
| **C/D** | Không đọc/trả cho support không cần | Mask không thay need-to-know |
| **Test H** | Synthetic IDs/relationships/fixtures | Thay mọi số bằng 0 phá uniqueness/FK |
| **BI G** | Aggregate theo kỳ sau disclosure review | Stable hash không cần và vẫn liên kết |
| **Vendor E** | Chỉ `requestRef` và `verificationStatus` nếu đủ | Masked A/C/D/F vẫn là dữ liệu ngoài purpose |
| **Raw log F** | Bỏ field raw, reason code và source ref an toàn | Redaction ở viewer quá muộn |
| **Hash modulo** | Không gọi là FPE/anonymization | Không có bảo đảm mật mã, có collision/linkability |
| **Guest cross-tenant** | `DENY` tại resource/query/export | Masked output không cấp quyền tenant |
| **RAG C/D** | Chặn retrieval ngoài quyền trước prompt | Mask sau model call là quá muộn |
| **Backup raw** | Retention/reconciliation/restore controls | Source deletion/mask mới không tự sửa snapshot |
| **Format F mới** | Version và review rule/schema | Prefix mới có thể lộ thông tin |
| **Recipient mới** | Purpose, threat model và contract riêng | Stable format có thể link với dataset khác |

### Test gợi ý

**Ba test dương:** support đúng case nhận masked F; parser UI chấp nhận format `XXX-0000-XX`; test synthetic tạo khóa độc lập nhất quán và không gọi tích hợp production.

**Sáu test âm:** support đọc raw C/D; guest lấy CSV tenant khác; F input sai pattern trả raw; hash-modulo bị coi FPE/anonymized; API vendor có field F ngoài contract; ORM/log dump raw F; RAG gửi C trước mask; backup restore phát lại raw payload.

**Test quan hệ:** thay mọi mã thành `XXX-0000-XX` gây collision; cần test phát hiện và chuyển sang synthetic mapping.

**Test lifecycle:** source F đã xóa theo retention, nhưng test snapshot và log/archive vẫn còn raw phải ghi pending, đối soát trước tuyên bố hoàn tất.

### Câu hỏi tự kiểm tra

1. Mask giữ chiều dài có tự thỏa checksum không?
2. Một masked ID khớp regex có tự là unique key không?
3. FPE và format-preserving masking có cùng bảo đảm mật mã không?
4. Hash email rồi lấy modulo có tự trở thành FPE hoặc anonymous không?
5. Mask ở UI sau khi API đã trả raw có bảo vệ raw khỏi browser không?
6. Giữ prefix/suffix có thể tiết lộ dữ liệu hoặc tạo linkability không?
7. Người được xem masked field có đương nhiên được export toàn tenant không?
8. Xóa source raw có tự xóa masked export và backup đã tạo không?
9. BI chỉ cần COUNT có luôn cần stable pseudonym ở cấp record không?
10. Một output masked có thể được công bố cho mọi recipient không cần purpose review không?

**Đáp án:** Câu 1, 2, 3, 4, 5, 7, 8, 9 và 10 là **không**; câu 6 là **có**. Một bản giữ đúng hình dạng chưa đủ chứng minh tính hợp lệ nghiệp vụ, tính duy nhất, khả năng ẩn danh hoặc quyền chia sẻ.

## Ghi nhớ

**Format-preserving masking là kỹ thuật che/thay nội dung nhạy cảm trong khi duy trì những đặc điểm biểu diễn đã được xác định**, như độ dài, dấu phân cách và loại ký tự. **Giữ hình dạng, giữ checksum/validity, giữ tính duy nhất/quan hệ, khả năng đảo ngược bằng FPE và bảo đảm ẩn danh là các vấn đề khác nhau**. Hãy bắt đầu bằng **mục đích, classification, người nhận, quyền, field và record scope**, chọn **bỏ trường hoặc aggregate** khi không cần giá trị; chỉ dùng masking nếu format thực sự hữu ích. Với UI/test, placeholder hoặc synthetic data thường đủ; với hệ cần reversibility hoặc referential integrity, tokenization/FPE và mapping phải được đánh giá chuyên biệt, không tự xây bằng hash-modulo. Cuối cùng, hãy kiểm thử **output thực tế và mọi đường đi qua API, UI, DB, ETL, log, export, AI/RAG, processor, cache, backup**; quản lý retention, thu hồi và các bản sao. **Dữ liệu trông giống thật không đồng nghĩa hợp lệ, dữ liệu đã mask không đồng nghĩa vô danh, và quyền xem dữ liệu đã mask không đồng nghĩa quyền chia sẻ dữ liệu**.
