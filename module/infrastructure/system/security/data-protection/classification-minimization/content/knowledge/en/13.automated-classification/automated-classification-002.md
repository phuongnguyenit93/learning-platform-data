# Pattern matching trong phân loại dữ liệu tự động

## 1. Pattern matching là gì và giải quyết vấn đề nào?

**Pattern matching (khớp mẫu)** là phương pháp xác định những đoạn dữ liệu phù hợp với một quy tắc về **chuỗi, cấu trúc, định dạng, từ khóa hoặc ngữ cảnh** đã được mô tả trước. Trong phân loại dữ liệu tự động, kết quả khớp mẫu được dùng làm **tín hiệu** cho biết tài sản có khả năng chứa một nhóm thông tin cần xem xét, chẳng hạn dữ liệu liên hệ, mã định danh, secret, điều khoản hợp đồng hoặc thông tin nội bộ.

Ví dụ, bộ quét nhận thấy văn bản có cụm **“access_token=”** đi kèm chuỗi ký tự có dạng giá trị cấu hình. Đây là tín hiệu cần kiểm tra: giá trị có thể là secret thật, chuỗi minh họa hoặc nội dung được trích dẫn từ tài liệu hướng dẫn. **Khớp mẫu không tự chứng minh giá trị là secret đang hoạt động**, càng không tự động xác định toàn bộ tài liệu thuộc nhãn nào.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, pattern matching giúp hỗ trợ chuỗi công việc **kiểm kê → phát hiện dấu hiệu dữ liệu nhạy cảm → đánh giá tác động và mục đích xử lý → đề xuất nhãn → gắn control → kiểm tra lại trong toàn bộ vòng đời**. Nó đặc biệt hữu ích khi tổ chức cần rà soát nhiều file, dòng log, payload API, bảng xuất CSV hoặc tài liệu phi cấu trúc mà người quản trị không thể đọc thủ công từng mục.

Một hệ thống hoạt động tốt không chỉ “tìm được chuỗi”, mà còn phải biết **khớp ở đâu, quy tắc nào đã khớp, phạm vi nào được quét, tín hiệu đáng tin đến mức nào, ai được xem bằng chứng và hành động gì được phép tiếp theo**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt pattern matching với xác thực giá trị, phân loại theo ngữ cảnh và quyết định cấp quyền.
2. Thiết kế các quy tắc từ khóa, regex, kiểm tra định dạng và điều kiện bổ sung để giảm cảnh báo sai.
3. Xây pipeline phát hiện có kiểm soát đầu vào, khả năng quét, metadata bằng chứng và cơ chế review.
4. Hiểu false positive, false negative, precision, recall và giới hạn của điểm tin cậy.
5. Áp dụng biện pháp tránh ReDoS, xử lý tài liệu quá lớn, Unicode, log và bản sao chứa thông tin nhạy cảm.
6. Biến tín hiệu thành nhãn đề xuất và control đúng mục đích, có thể kiểm tra và truy vết.

## 2. Pattern matching không đồng nghĩa classification

Hãy tách bốn lớp trách nhiệm:

| Lớp | Trả lời câu hỏi | Kết quả ví dụ |
| --- | --- | --- |
| **Detection (phát hiện)** | Có đoạn nào phù hợp với mẫu được định nghĩa không? | Một chuỗi khớp mẫu dạng token. |
| **Validation (kiểm tra giá trị)** | Chuỗi đó có cấu trúc hợp lệ hơn theo quy tắc bổ sung không? | Độ dài và tập ký tự đáp ứng bộ kiểm tra định dạng. |
| **Contextual assessment (đánh giá ngữ cảnh)** | Giá trị có ý nghĩa gì trong tài liệu, có thể gây tác động gì nếu lộ? | Chuỗi nằm trong file cấu hình sản xuất, không phải bài hướng dẫn minh họa. |
| **Classification & enforcement** | Nên gắn nhãn nào và áp dụng quyền/chia sẻ/retention gì? | Đề xuất nhãn bảo vệ cao; hạn chế chia sẻ và yêu cầu owner xem xét. |

Một mẫu số điện thoại có thể khớp với **dữ liệu test**, thông tin liên lạc đã được phép công khai hoặc số cá nhân trong hồ sơ khách hàng. Nhãn của cả tài sản phải phụ thuộc nội dung kết hợp, mục đích, người nhận và chính sách tổ chức. Không thể kết luận mọi chuỗi trông giống số điện thoại đều là thông tin cá nhân của một người đã xác minh.

Ngược lại, một tài liệu chiến lược kinh doanh hoặc ghi chú nhạy cảm có thể **không chứa bất kỳ mẫu dễ phát hiện nào**. Không khớp regex không phải bằng chứng tài liệu an toàn. Đây là lý do cần kết hợp pattern matching với metadata tài sản, phân loại dựa trên ngữ cảnh và review có thẩm quyền.

## 3. Các dạng pattern thường dùng

| Dạng | Cơ chế | Ví dụ use case | Điểm cần cẩn trọng |
| --- | --- | --- | --- |
| **Exact match** | Khớp nguyên văn một từ/cụm. | Phát hiện nhãn “CONFIDENTIAL” trong header. | Không hiểu ngữ cảnh phủ định; có thể xuất hiện trong tài liệu hướng dẫn. |
| **Keyword dictionary** | Khớp từ/cụm theo từ điển và biến thể. | “Nội bộ”, “không công bố”, “bí mật kinh doanh”. | Đa nghĩa, tiếng Việt có dấu/không dấu, ngôn ngữ khác. |
| **Regular expression (regex)** | Mẫu hình thức gồm ký tự, vị trí, tập ký tự, số lần lặp. | Trường “token=” hoặc mã có định dạng cố định. | False positive, false negative, hiệu năng và ReDoS. |
| **Format + validation** | Khớp sơ bộ rồi kiểm tra thêm độ dài, checksum hoặc quy tắc định dạng. | Một số loại mã định danh, số tài khoản hoặc mã thẻ. | Checksum hợp lệ không chứng minh danh tính hay quyền sở hữu. |
| **Context window** | Xem các từ xuất hiện gần mẫu. | “API key”, “production”, “example”, “redacted”. | Ngữ cảnh có thể trải qua nhiều dòng, bảng, attachment. |
| **Compound rule** | Kết hợp nhiều tín hiệu AND/OR, khoảng cách và trọng số. | Số liên hệ + địa chỉ + thông tin giao dịch. | Cần định nghĩa cách phối hợp, xử lý xung đột. |
| **Location/metadata rule** | Xét nguồn, đường dẫn logic, nhãn sẵn có, chủ sở hữu. | File trong kho hợp đồng nội bộ. | Vị trí lưu không đảm bảo nội dung hoặc nhãn đúng. |
| **Allowlist/exception rule** | Nhận diện trường hợp minh họa hoặc nguồn đã được duyệt. | Bộ dữ liệu giả có mã tham chiếu cố định. | Ngoại lệ quá rộng có thể che giấu giá trị thật. |

Trong thực tế, các quy tắc tốt thường gồm **phát hiện + kiểm tra bổ sung + ngữ cảnh + giới hạn phạm vi + quyết định cần review**, thay vì một regex duy nhất.

### Quy tắc tốt cần chỉ rõ đơn vị áp dụng

Một pattern có thể khớp ở **một trường database, một đoạn văn, một trang PDF, một ô Excel, một file đính kèm hoặc toàn bộ gói tài liệu**. Nhãn hiệu lực có thể được áp ở cấp khác. Ví dụ: chỉ một dòng chứa secret trong file cấu hình có thể đủ để yêu cầu bảo vệ cả file, trong khi một báo cáo tổng hợp đã được đánh giá lại có thể không cần kế thừa toàn bộ nhãn của dữ liệu nguồn.

## 4. Thiết kế regex: từ biểu thức đến bằng chứng

Regex hữu ích khi có **dấu hiệu hình thức đủ rõ**, chẳng hạn một mã nội bộ theo định dạng “DOC-” theo sau là sáu chữ số, hoặc câu gán cấu hình có khóa “access_token”. Nhưng phải xác định regex dùng để tìm **ứng viên cần kiểm tra**, không phải quyết định dữ liệu thật hay giả.

### 4.1. Một số mẫu minh họa

| Mục tiêu | Regex minh họa | Ý nghĩa và giới hạn |
| --- | --- | --- |
| Mã tài liệu giả định | \bDOC-[0-9]{6}\b | Phát hiện chuỗi DOC- và sáu chữ số; không chứng minh tài liệu tồn tại. |
| Trường gán dạng token | (?i)\baccess[_ -]?token\s*[:=]\s*[A-Za-z0-9_-]{12,64}\b | Dò chuỗi có khóa gợi ý secret; có thể trùng mã mẫu trong hướng dẫn. |
| Nhãn nội bộ | (?i)\bCONFIDENTIAL\b | Phát hiện từ chỉ mức bảo vệ trong văn bản Latin; không tự khẳng định nhãn file. |
| Mã đơn ví dụ | \bORD-[A-Z0-9]{8}\b | Khớp quy ước mã đơn **giả định**, cần kiểm tra theo schema thực tế. |

**Chú ý:** các biểu thức trong bảng là **regex để dạy cách thiết kế mẫu**, không phải bộ nhận diện chuẩn cho toàn bộ thông tin cá nhân, secret hoặc chứng từ. Cú pháp boundary **\b** và cách viết cờ **(?i)** khác nhau về hỗ trợ/Unicode tùy regex engine; cần kiểm thử bằng chính runtime triển khai. Khi đặt regex trong chuỗi Java/JSON/YAML, quy tắc escape còn phụ thuộc lớp chứa.

### 4.2. Những cấu phần cần hiểu

- **Character class:** [A-Z], [0-9] cho nhóm ký tự.
- **Quantifier:** {6} chính xác sáu ký tự; {12,64} từ 12 đến 64 ký tự.
- **Anchor:** ^, $ cho đầu/cuối chuỗi hoặc dòng theo chế độ runtime.
- **Boundary:** \b giúp giảm một số lần khớp bên trong từ, nhưng không giải quyết mọi trường hợp Unicode.
- **Grouping:** (?:...) dùng để nhóm lựa chọn không cần capture; (...) khi cần capture có chủ đích.
- **Alternation:** foo|bar cho hai khả năng.
- **Flag:** case-insensitive, multiline, Unicode-aware theo engine.

Không nên mở rộng một regex ngắn thành biểu thức chứa hàng chục nhóm lồng nhau chỉ để tránh mọi trường hợp sai. Khi logic gồm nhiều điều kiện, **tách bước khớp sơ bộ và bước validator bằng code thường dễ kiểm chứng hơn**.

### 4.3. Validation sau matching

Với một trường có thuật toán kiểm tra chữ số, có thể:

1. Khớp ứng viên có chiều dài và ký tự hợp lý.
2. Chuẩn hóa những dấu phân tách được phép.
3. Kiểm tra cấu trúc và checksum nếu chuẩn định dạng thật sự áp dụng.
4. Xem thêm ngữ cảnh: trường trong hồ sơ thật hay tài liệu test?
5. Trả về **tín hiệu có lý do** cho classifier.

Checksum hợp lệ **không xác minh người sở hữu, tài khoản đang hoạt động hay dữ liệu được phép xử lý**. Mẫu không đạt checksum cũng có thể là dữ liệu nhạy cảm sai định dạng do lỗi nhập liệu; không được tự kết luận có thể công khai.

## 5. Ngữ cảnh quyết định giá trị của một match

Một quy tắc không chỉ cần biết “có chuỗi giống token”, mà cần xem **các dấu hiệu xung quanh và nguồn dữ liệu**.

### 5.1. Tín hiệu hỗ trợ

Ví dụ, một match dạng gán khóa sẽ đáng xem xét hơn nếu nó xuất hiện trong file cấu hình, nằm gần từ “production”, hoặc được sử dụng bởi thành phần kết nối dịch vụ. Nhưng các điều kiện này **không chứng minh secret còn hiệu lực**. Nếu nghi có secret thật, cần xác minh qua quy trình an toàn; không dùng thử token trên dịch vụ ngoài thẩm quyền để “kiểm tra”.

### 5.2. Tín hiệu làm giảm độ chắc chắn

Các từ “sample”, “example”, “dummy”, “redacted”, “placeholder” có thể báo đây là dữ liệu minh họa. Tuy nhiên, một file tên “test” vẫn có thể chứa token sản xuất bị dán nhầm. **Không nên dùng một từ khóa ngoại lệ để vô hiệu hóa mọi cảnh báo**.

### 5.3. Cửa sổ ngữ cảnh và cấu trúc tài liệu

Tín hiệu có thể ở đầu dòng, ngữ cảnh ở dòng kế tiếp, còn dữ liệu liên quan nằm trong bảng hoặc attachment. Cửa sổ cố định 30 ký tự có thể quá hẹp; cửa sổ quá rộng lại tạo match sai quan hệ. Cần chọn theo định dạng, trích xuất và thử nghiệm thực tế.

| Match | Ngữ cảnh giả định | Đánh giá sơ bộ |
| --- | --- | --- |
| DOC-123456 | Ví dụ minh họa định dạng trong hướng dẫn đào tạo. | Có mẫu, chưa phải tín hiệu nhạy cảm đáng kể nếu không có dữ liệu khác. |
| access_token=EXAMPLETOKENONLY1234 | Trang hướng dẫn có chú thích “giá trị giả”. | Có tín hiệu theo mẫu; có thể chuyển review hoặc giảm ưu tiên theo quy tắc đủ chặt. |
| access_token=... | File cấu hình triển khai vào môi trường thật. | Cần bảo vệ và kiểm tra secret theo quy trình có thẩm quyền. |
| Tên + số liên hệ + địa chỉ | Bảng giao nhận khách hàng trong tệp export. | Cần xét tổ hợp định danh, mục đích và phạm vi lộ lọt. |

**Không đưa nguyên match nhạy cảm vào kết quả hiển thị rộng** chỉ để giải thích tại sao detector khớp; lưu loại tín hiệu, vị trí hoặc tham chiếu bằng chứng là đủ trong nhiều trường hợp.

## 6. Chuẩn hóa dữ liệu trước matching: lợi ích và rủi ro

Nội dung thực tế có thể chứa **Unicode, tiếng Việt có dấu, chữ hoa/thường, khoảng trắng không chuẩn, dấu phân tách, chữ từ OCR và ký tự tương đồng hình thức**.

### 6.1. Những bước có thể cần

- **Xác định encoding:** giải mã đúng, ghi lỗi khi không thể đọc. Không coi file không đọc được là không nhạy cảm.
- **Phân đoạn nội dung:** văn bản, bảng, trang PDF, ảnh được OCR, header và attachment.
- **Chuẩn hóa xuống dòng và khoảng trắng** nếu không làm mất ý nghĩa và vị trí tham chiếu.
- **Case folding/Unicode normalization** cho những quy tắc phù hợp, có kiểm thử về thay đổi ký tự.
- **Xử lý định dạng phân tách** (dấu cách, dấu gạch) khi chuẩn loại dữ liệu cho phép.
- **Giữ thông tin nguồn/vị trí:** để kết quả có thể truy lại đúng trang, ô hoặc đoạn.

### 6.2. Không chuẩn hóa mù quáng

Chuẩn hóa có thể khiến hai chuỗi khác nhau trở thành cùng dạng; với token, secret hoặc mã có phân biệt chữ hoa/thường, việc chuyển thành chữ thường có thể phá hủy giá trị. Việc xóa mọi dấu câu cũng có thể khiến những chuỗi không hợp lệ trở thành mẫu có vẻ hợp lệ.

**Thiết kế tốt:** áp dụng normalizer riêng theo từng loại tín hiệu. Giữ nội dung nguồn ở kho được bảo vệ; lớp phát hiện có thể dùng bản biến đổi tạm thời, nhưng phải quản lý quyền, thời hạn và lỗi. Đừng ghi cả dữ liệu trước và sau chuẩn hóa vào log.

### 6.3. Phân biệt match không thấy và không quét được

| Trạng thái | Ý nghĩa |
| --- | --- |
| **SCAN_COMPLETE_NO_MATCH** | Nội dung thuộc phạm vi hỗ trợ đã quét xong và không có match theo bộ quy tắc hiện tại. |
| **MATCH_FOUND** | Có một hoặc nhiều tín hiệu theo mẫu. |
| **PARTIAL_SCAN** | Chỉ quét được một phần, ví dụ một số trang/attachment. |
| **UNSUPPORTED_FORMAT** | Công cụ không trích xuất được loại file. |
| **SCAN_FAILED** | Có lỗi đọc, timeout, quá hạn mức hoặc lỗi parser. |

Ngay cả **SCAN_COMPLETE_NO_MATCH** cũng không đồng nghĩa dữ liệu đã được chứng minh an toàn: bộ quy tắc có giới hạn và không bao quát mọi thông tin nhạy cảm. Với PARTIAL_SCAN, UNSUPPORTED_FORMAT hoặc SCAN_FAILED, cần bảo vệ tạm và quy trình xử lý thiếu bao phủ theo chính sách.

## 7. Pipeline pattern matching trong phân loại tự động

~~~mermaid
flowchart TD
    A["Asset mới hoặc phiên bản thay đổi"] --> B["Inventory, owner, mục đích, nguồn"]
    B --> C["Đọc định dạng / text / OCR có kiểm soát"]
    C --> D{"Đã đọc đủ phạm vi?"}
    D -- "Không" --> E["Ghi scan status và bảo vệ tạm"]
    D -- "Có" --> F["Chuẩn hóa theo từng loại tín hiệu"]
    F --> G["Match regex / dictionary / metadata"]
    G --> H["Validator + context + exceptions"]
    H --> I["Tín hiệu, reason code, coverage, rule version"]
    E --> J["Review queue theo mức tác động"]
    I --> K{"Đủ điều kiện auto-decision?"}
    K -- "Không / xung đột" --> J
    K -- "Có theo policy" --> L["Nhãn đề xuất/đã xác nhận theo thẩm quyền"]
    J --> M["Reviewer có quyền đánh giá"]
    M --> L
    L --> N["Thực thi phân quyền, DLP, chia sẻ, retention"]
    N --> O["Kiểm tra enforcement + audit"]
    O --> P{"Nội dung, rule, mục đích đổi?"}
    P -- "Có" --> B
    P -- "Không" --> Q["Rà soát định kỳ"]
~~~

### Input và output cần có hợp đồng

**Đầu vào:** asset ID, phiên bản, nguồn, loại định dạng, mục đích scan, chính sách truy cập và tập nội dung được phép phân tích.

**Đầu ra:** scan status, rule ID/version, signal type, vị trí match an toàn, số match được giới hạn, validation status, mức độ tin cậy đã hiểu đúng định nghĩa và danh sách lý do review. Không bắt buộc trả lại nguyên văn tất cả chuỗi khớp.

**Enforcement:** hệ thống đích vẫn phải thực hiện quyền truy cập, giới hạn trường/bản ghi, điều kiện chia sẻ, retention và chính sách bảo vệ bản sao. Một nhãn được lưu trong catalog nhưng quyền export không đổi **chưa phải control có hiệu lực**.

## 8. Ví dụ Java: detector sơ bộ không ghi giá trị nhạy cảm

Ví dụ sau dùng Java để phát hiện **cụm gán khóa có dạng token** trong văn bản ngắn. Đây chỉ là một detector dùng cho mục đích giảng dạy: không kiểm tra secret có thật, không quét tài liệu nhị phân hoặc thay thế công cụ quản lý secret.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class ExamplePatternDetector {
    private static final int MAX_SCAN_CHARS = 100_000;
    private static final int MAX_SIGNALS = 100;

    private static final Pattern TOKEN_ASSIGNMENT = Pattern.compile(
        "(?i)\\b(?:api[_ -]?key|access[_ -]?token)\\s*[:=]\\s*" +
        "([A-Za-z0-9_-]{12,64})\\b"
    );

    public record Signal(String type, int start, int end, String reasonCode) {}

    public static List<Signal> detect(String text) {
        if (text == null) {
            throw new IllegalArgumentException("text is required");
        }
        if (text.length() > MAX_SCAN_CHARS) {
            // Không cắt âm thầm rồi báo SCAN_COMPLETE.
            throw new IllegalArgumentException("scan exceeds approved limit");
        }

        List<Signal> signals = new ArrayList<>();
        Matcher matcher = TOKEN_ASSIGNMENT.matcher(text);
        while (matcher.find() && signals.size() < MAX_SIGNALS) {
            // Chỉ lưu vị trí và loại tín hiệu; KHÔNG lưu matcher.group(1).
            signals.add(new Signal(
                "POSSIBLE_SECRET_ASSIGNMENT",
                matcher.start(),
                matcher.end(),
                "token_like_assignment"
            ));
        }
        return List.copyOf(signals);
    }
}
~~~

### Đọc ví dụ đúng cách

- Chuỗi regex trong Java cần **hai dấu gạch chéo ngược trong string literal** để regex engine nhận \b, \s. Ví dụ dùng nhóm không capture cho tên khóa và một nhóm capture cho ứng viên, nhưng **không trả giá trị capture**.
- **MAX_SCAN_CHARS** tránh việc đầu vào không giới hạn được đưa trực tiếp vào một bước scan. Trong hệ thống thật cần xử lý file lớn theo chính sách, ví dụ phân đoạn/stream hoặc chuyển queue; khi chỉ quét một phần phải báo trạng thái PARTIAL_SCAN.
- **MAX_SIGNALS** là giới hạn kết quả; nếu có thêm match sau khi chạm trần, cần báo trạng thái **truncated result** ở lớp điều phối. Đoạn mã trên chỉ minh họa detector nên **chưa tạo trạng thái bao phủ**.
- Vị trí **start/end** là chỉ số UTF-16 trong chuỗi Java, không phải offset byte của file gốc. Khi scan qua OCR/normalize, cần mapping vị trí phù hợp cho reviewer.
- Độ dài, tên khóa và tập ký tự chỉ là ví dụ; secret thật có thể có cấu trúc khác hoặc chứa ký tự ngoài mẫu.
- Không được dùng method này để xác thực sự tồn tại/hiệu lực của token. Trường hợp nghi lộ secret cần được xử lý qua quy trình bảo mật có thẩm quyền.

### Ví dụ kiểm tra bằng dữ liệu giả

~~~text
Input 1: "access_token=EXAMPLETOKENONLY1234"
  => 1 POSSIBLE_SECRET_ASSIGNMENT (tín hiệu, chưa xác định secret thật)

Input 2: "Tài liệu hướng dẫn không chứa cấu hình truy cập."
  => 0 match theo quy tắc này

Input 3: PDF scan không thể trích xuất
  => UNSUPPORTED_FORMAT hoặc SCAN_FAILED, không phải "không nhạy cảm"
~~~

Không đưa giá trị giả trong ví dụ vào một hệ thống thật rồi coi đó là secret cần thu hồi; mục đích là minh họa **dạng tín hiệu và cách xử lý bằng chứng**.

## 9. Quy tắc kết hợp nhiều pattern và ưu tiên nhãn

Một document có nhiều match không có nghĩa phải cộng điểm tùy ý. Nên tổ chức **rule registry** để quản lý điều kiện, phạm vi và hệ quả.

### 9.1. Ba kiểu phối hợp

**OR:** chỉ cần một trong các tín hiệu có tác động cao xuất hiện là đủ để cần review. Ví dụ có khả năng lộ secret đặc quyền hoặc tệp chứa dấu hiệu thông tin riêng tư đặc biệt.

**AND:** phải có các tín hiệu liên quan mới đề xuất loại tài sản. Ví dụ “mã tham chiếu khách hàng” + “thông tin liên hệ” trong cùng bảng/đoạn giúp nhận diện tập hồ sơ, nhưng cần kiểm tra ngữ cảnh và phạm vi kết hợp.

**Proximity/context:** các tín hiệu phải nằm gần nhau trong một cửa sổ đã được hiệu chuẩn, hoặc ở cùng ô/bản ghi/attachment. Cách này tránh gán quan hệ giữa một từ khóa trong phần giới thiệu và giá trị khác ở phụ lục xa hàng chục trang.

### 9.2. Mẫu policy-as-data

~~~yaml
# Quy tắc minh họa: cần hiệu chuẩn và phê duyệt trước khi triển khai.
rule_id: possible_token_assignment_v1
description: "Detect assignment-like strings that might contain a secret"
rule_version: 1
detector_type: regex_plus_context
applies_to:
  content_types:
    - text/plain
    - application/x-yaml
    - text/markdown
  source_scope: approved_repositories_only
preprocessing:
  preserve_case_of_candidate: true
  normalize_whitespace_only_where_appropriate: true
pattern_ref: approved_token_assignment_pattern
validators:
  - bounded_candidate_length
  - context_and_placeholder_review
signals:
  on_match: possible_secret_assignment
  on_scan_failure: incomplete_coverage
label_handling:
  on_match: request_security_review
  do_not_auto_downgrade: true
  interim_protection_ref: pending_secret_review_policy
evidence:
  allowed_fields:
    - asset_ref
    - asset_version
    - detector_version
    - rule_id
    - match_location_ref
    - reason_code
  excluded_fields:
    - raw_candidate_value
    - full_request_body
review_triggers:
  - new_asset_version
  - rule_update
  - new_external_recipient
~~~

File YAML này là **mô tả chính sách**, không phải một định dạng được một nền tảng cụ thể tự động thực thi. Trong triển khai thật, cần cơ chế dịch rule thành detector, kiểm tra tính hợp lệ của cấu hình, duyệt thay đổi và kiểm chứng enforcement.

### Quy tắc kế thừa và ngoại lệ

Việc file được gắn nhãn Confidential từ trước là thông tin quan trọng. Nếu detector mới không thấy match, **không tự hạ nhãn**: có thể nội dung nhạy cảm không theo mẫu, phần quét thiếu hoặc mục đích/chính sách yêu cầu bảo vệ cao hơn. Hạ nhãn hoặc công bố phải qua quy trình có thẩm quyền.

Ngoại lệ cho file mẫu nên có **phạm vi rõ** (ID, phiên bản, nguồn, thời hạn) thay vì ngoại lệ theo từ khóa “test” ở mọi nơi. Khi file thay đổi hoặc được chuyển sang môi trường khác, ngoại lệ có thể không còn phù hợp.

## 10. Độ chính xác: false positive, false negative và cách đo

Khi pattern matching tạo tín hiệu về một nhóm dữ liệu nhạy cảm, cần đánh giá kết quả trên **tập tham chiếu được gắn nhãn theo tiêu chí rõ ràng**, gồm cả trường hợp khó và dữ liệu không khớp.

| Kết quả | Tài liệu thực sự có tín hiệu cần bảo vệ | Tài liệu không có tín hiệu theo tiêu chí |
| --- | --- | --- |
| **Detector báo match** | True positive (TP) | False positive (FP) |
| **Detector không báo match** | False negative (FN) | True negative (TN) |

~~~text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
FPR       = FP / (FP + TN)
FNR       = FN / (FN + TP)
~~~

Với bài toán nhiều nhãn, phải định nghĩa rõ **positive** ở đây là gì (ví dụ “có khả năng chứa secret” hay “cần nhãn từ Confidential trở lên”). Không được áp công thức nhị phân một cách không giải thích cho thang Public/Internal/Confidential/Restricted.

### Ví dụ trên tập thử

Giả sử 200 tài liệu giả đã được reviewer đánh giá; trong đó 40 tài liệu thật sự chứa tín hiệu nhạy cảm theo tiêu chí thử. Detector trả:

| | Có tín hiệu thật | Không có tín hiệu thật |
| --- | ---: | ---: |
| **Có match** | TP = 36 | FP = 9 |
| **Không match** | FN = 4 | TN = 151 |

Ta có **precision = 36/45 = 80%**, **recall = 36/40 = 90%**, **FPR = 9/160 ≈ 5,6%**. Dù recall 90%, **bốn tài liệu nhạy cảm vẫn bị bỏ sót**. Nếu đó là secret sản xuất hoặc dữ liệu tác động cao, hậu quả có thể lớn. Vì vậy cần đánh giá **mức độ nghiêm trọng của FN và FP**, không chỉ tỷ lệ trung bình.

### Độ bao phủ phải được đo riêng

Nếu hệ thống chỉ quét được 70% trang của một tài liệu, precision/recall tính trên phần đã quét không phản ánh toàn file. Cần đo **scan coverage** theo file, trang, attachment và nguồn. Cũng phải thử các dạng dữ liệu “khó”: ảnh scan, tiếng Việt không dấu, ký tự gần giống nhau, file nén/nhúng hoặc nội dung bị cắt khi quá giới hạn.

Không thể đo recall bằng cách chỉ review những file đã bị cảnh báo. Phải **lấy mẫu cả nhóm không có match**, có gắn nhãn tham chiếu độc lập, để tìm false negative.

## 11. Hiệu năng và an toàn của regex trên dữ liệu không tin cậy

Detector thường xử lý văn bản do người dùng gửi lên hoặc do hệ thống bên ngoài cung cấp. Regex viết kém có thể gây **ReDoS (Regular Expression Denial of Service)**: thời gian khớp tăng quá mạnh trên chuỗi đặc biệt, làm cạn tài nguyên.

### 11.1. Nguồn rủi ro

- Quantifier lồng nhau có nhánh tìm kiếm mơ hồ, như ví dụ kinh điển **(a+)+** khi khớp sai ở cuối chuỗi.
- Alternation chồng lấn nhiều nhánh; biểu thức dùng nhiều dấu “.*” trên văn bản dài.
- File lớn hoặc input liên tục mà không giới hạn số ký tự, số match, thời gian và số file cùng quét.
- Nhiều regex chạy tuần tự trên bản text OCR hàng chục MB mà không có cơ chế kiểm soát.
- Mẫu được chỉnh trực tiếp qua giao diện hoặc người dùng không tin cậy mà không có bước review.

### 11.2. Biện pháp thiết kế

1. **Ưu tiên regex tuyến tính, đơn giản và có giới hạn độ dài**, giảm cấu trúc mơ hồ.
2. **Giới hạn input và số kết quả**, báo rõ trạng thái PARTIAL_SCAN/TRUNCATED khi dừng.
3. **Đặt ngân sách xử lý và cơ chế hủy**, cô lập tác vụ scan nặng khỏi đường phục vụ API quan trọng; đừng nhầm timeout tầng ngoài với khả năng regex engine tự hủy tức thời.
4. **Kiểm tra mẫu trên input dài và trường hợp đối kháng** trong môi trường thử được kiểm soát.
5. **Không cho cấu hình pattern tùy ý từ người dùng không có thẩm quyền**; duyệt phiên bản rule trước khi triển khai.
6. **Theo dõi thời gian scan, lỗi, số tác vụ chờ và tài liệu chưa xử lý**.
7. **Sử dụng regex engine hoặc thuật toán phù hợp** nếu cần bảo đảm giới hạn độ phức tạp cho tập pattern đã định.

Không nên giảm nguy cơ bằng cách **cắt âm thầm nội dung** rồi ghi nhận “đã quét đầy đủ”. Việc gián đoạn cần ảnh hưởng trạng thái kết quả, điều kiện chia sẻ và hàng đợi xử lý theo chính sách.

## 12. Từ match sang nhãn: chính sách dựa trên tác động và mục đích

Giả sử tổ chức dùng hệ nhãn minh họa **Public → Internal → Confidential → Restricted**. Pattern matching có thể đề xuất tín hiệu về thông tin định danh, dữ liệu nội bộ hoặc secret; **không có ánh xạ pháp lý/phổ quát một–một** từ tín hiệu sang nhãn.

| Tình huống | Detector báo gì? | Bước đánh giá và hành động |
| --- | --- | --- |
| Tài liệu có tiêu đề “Internal”, hướng dẫn làm việc thông thường. | Từ khóa mức Internal. | Xác nhận nội dung và trạng thái công bố; có thể gợi ý Internal. |
| CSV gồm tên, liên hệ, địa chỉ và giao dịch của nhiều người. | Nhiều tín hiệu định danh + ngữ cảnh dữ liệu khách. | Đánh giá aggregate impact, mục đích, quyền và nhãn bảo vệ cao phù hợp. |
| File cấu hình có khả năng chứa secret còn hiệu lực. | Token-like assignment + source context. | Bảo vệ tạm, chuyển kiểm tra secret, không công khai/hạ nhãn. |
| Báo cáo đã tổng hợp, nhóm lớn và phê duyệt phát hành. | Không có định danh trực tiếp. | Đánh giá lại khả năng suy luận và chính sách công bố; không tự coi Public. |
| PDF scan không đọc được trang cuối. | Không match ở phần quét thành công. | PARTIAL_SCAN, cần xử lý thiếu bao phủ; không suy ra nhãn thấp. |

**Classification là một bước quản trị; authorization là bước thực thi.** Sau khi nhãn được chấp thuận, hệ thống vẫn cần kiểm soát ai được xem, dùng cho mục đích nào, chia sẻ tới bên nhận nào, dữ liệu cần giữ bao lâu. Nhãn không thay thế đánh giá điều kiện xử lý dữ liệu cá nhân hoặc nghĩa vụ hợp đồng.

## 13. Data map và bảo vệ dữ liệu trong chính pipeline matching

~~~mermaid
flowchart LR
    S["Nguồn: DB, file, email, API"] --> I["Inventory + kiểm tra quyền"]
    I --> P["Parser / extractor / OCR"]
    P --> N["Normalizer có giới hạn"]
    N --> M["Matcher + validator"]
    M --> D["Tín hiệu, version, coverage"]
    D --> R["Review / label policy"]
    R --> E["Enforcement tại nguồn/đích"]
    P -. "Chỉ metadata cần thiết" .-> L[("Log pipeline")]
    D -. "Bằng chứng tối thiểu" .-> A[("Audit store")]
    P -. "Text tạm theo lịch" .-> T[("Cache kiểm soát")]
    E --> X["Export / sharing / retention"]
~~~

Một pipeline phân loại có thể làm phát sinh **bản OCR text, thumbnail, snippet, cache, message queue, dead-letter queue, embedding và log**. Nếu chúng chứa dữ liệu gốc hoặc khả năng tái tạo nội dung, phải được đưa vào inventory/data map, quản lý quyền, nhãn và retention. **Không chỉ bảo vệ file ban đầu rồi để pipeline quét tạo một kho dữ liệu nhạy cảm mới.**

### 13.1. Phạm vi và căn cứ xử lý

Trước khi quét, xác định mục đích và quyền của hệ thống phân loại. Scanner có thể cần đọc dữ liệu nhạy cảm để thực hiện nhiệm vụ được phê duyệt, nhưng **không vì thế mà được quyền sao chép toàn bộ dữ liệu sang nhà cung cấp ngoài hoặc dùng cho mục đích khác**.

### 13.2. Evidence minimization

Kết quả nên ghi **asset_ref, version, rule_id/version, signal type, location_ref, count, reason_code, scan status, thời điểm và tham chiếu quyết định review**. Chỉ khi có căn cứ kỹ thuật/nghiệp vụ rõ mới giữ trích đoạn; trích đoạn phải có quyền và lịch riêng. Tránh logging matcher.group() hoặc nguyên request body.

### 13.3. Log, test và backup

Dữ liệu match có thể lọt vào thông báo lỗi, trace, queue xử lý lại hoặc bản sao lưu. Kiểm thử bằng dữ liệu giả; log nên dùng mã lỗi và mã tham chiếu. Với backup, xác định lịch giữ, quyền phục hồi và cách xử lý dữ liệu đã hết hạn sau restore.

## 14. Vận hành rule registry và quản lý thay đổi

Pattern matching có xu hướng tăng dần về số rule. Nếu không quản lý, tổ chức khó biết **rule nào gây cảnh báo**, khi nào detector đổi, ai chấp thuận và liệu có rule vô hiệu hóa lẫn nhau.

### Metadata rule tối thiểu

| Thuộc tính | Ý nghĩa |
| --- | --- |
| **rule_id, version** | Định danh và phiên bản, giúp tái hiện quyết định. |
| **owner** | Đơn vị chịu trách nhiệm mục đích và chất lượng quy tắc. |
| **data_category** | Loại dữ liệu/tín hiệu mà rule nhắm tới. |
| **source/content_type** | Định dạng và phạm vi nguồn được hỗ trợ. |
| **pattern_ref** | Tham chiếu tới biểu thức đã được duyệt. |
| **preprocessing** | Quy tắc normalize và giới hạn trích xuất. |
| **validators/exception_scope** | Kiểm tra và ngoại lệ có phạm vi rõ. |
| **signal & proposed_action** | Loại tín hiệu và chính sách review/enforcement. |
| **evaluation_result** | Precision/recall/FN theo tập thử và ngày đánh giá. |
| **review_triggers** | Thời điểm cần đánh giá lại rule. |

### Chu trình thay đổi

1. Owner đề xuất rule mới và mô tả tình huống cần phát hiện.
2. Security/privacy hoặc nhóm có thẩm quyền xem xét tác động và dữ liệu được phép xử lý.
3. Tạo tập test có nhãn tham chiếu với dữ liệu nhân tạo hoặc dữ liệu được phép sử dụng.
4. Kiểm thử độ chính xác, nhóm lỗi và hiệu năng trên input dài/định dạng khác nhau.
5. Đặt chính sách ngưỡng, trạng thái chưa chắc chắn và điều kiện review.
6. Triển khai có version, ghi nhận thay đổi và khả năng quay lui khi cần.
7. Theo dõi false positive/negative, hiệu năng, mức bao phủ và hiệu lực thực thi.
8. Đánh giá lại khi định dạng, luật, data category, ngôn ngữ, môi trường hoặc nhu cầu thay đổi.

**Không tự áp rule mới để công khai hàng loạt file đang bảo vệ cao.** Khi engine hoặc policy thay đổi, kết quả có thể khác nhưng quyền chỉ được thay đổi theo quy trình được phê duyệt.

## 15. Ví dụ xuyên suốt: phát hiện dữ liệu nhạy cảm trong kho tài liệu giao hàng

### Bối cảnh

Một đơn vị vận hành có các tài sản sau:

| Tài sản | Nội dung | Nhận định sơ bộ |
| --- | --- | --- |
| **A – Hướng dẫn giao hàng** | Quy trình, ví dụ mã đơn giả và câu “CONFIDENTIAL” trong phần giải thích. | Keyword có thể gây false positive về nhãn cao. |
| **B – CSV giao nhận** | Mã đơn, tên, điện thoại, địa chỉ, thời gian giao. | Tổ hợp thông tin có thể nhận diện nhiều người; cần đánh giá impact. |
| **C – File cấu hình** | Chuỗi dạng access_token chưa xác minh còn hiệu lực. | Tín hiệu có khả năng liên quan secret, cần chuyển xử lý có thẩm quyền. |
| **D – PDF scan** | 10 trang, extractor đọc được 7, có ảnh chụp biên nhận. | Không có match trong 7 trang không nói gì về 3 trang còn lại. |
| **E – Báo cáo theo tỉnh** | Chỉ số giao đúng hạn theo khu vực, có một nhóm nhỏ. | Không có định danh trực tiếp nhưng có thể suy luận qua nhóm nhỏ. |

### Quy trình quyết định

**A:** không nên dùng “CONFIDENTIAL” trong nội dung như bằng chứng duy nhất rằng chính file thuộc nhãn Confidential; cần xét tài liệu là hướng dẫn, phạm vi người nhận và quyết định công bố.

**B:** detector có thể báo số liên hệ/địa chỉ; classifier cần xét **mục đích sử dụng, số bản ghi, khả năng liên kết và bên được phép nhận**. Nếu chỉ cần thống kê, nên giảm dữ liệu trước khi chuyển sang kho phân tích.

**C:** hạn chế chia sẻ theo chính sách và báo người phụ trách security xác minh. Không ghi nguyên giá trị nghi là token vào ticket hoặc log. Nếu xác nhận lộ secret thật, xử lý thu hồi/luân chuyển theo quy trình, kiểm tra bản sao liên quan.

**D:** đánh dấu PARTIAL_SCAN, xử lý OCR/quét bổ sung hoặc review có quyền; không cho phép hạ nhãn do không thấy kết quả.

**E:** đưa vào review về **granularity, nhóm nhỏ, kết hợp dữ liệu bên ngoài và quyền export**. Không có match kiểu số điện thoại không đủ kết luận báo cáo có thể công bố.

### Kết quả mong đợi từ scanner

~~~yaml
asset_ref: delivery-document-sample-01
asset_version: 3
scanner_version: "1.0"
scan_status: partial_scan
coverage:
  pages_total: 10
  pages_scanned: 7
signals:
  - rule_id: possible_contact_pattern_v2
    signal_type: possible_contact_information
    location_ref: page-3
    count_limited: 2
  - rule_id: token_assignment_pattern_v1
    signal_type: possible_secret_assignment
    location_ref: page-6
    count_limited: 1
classification_proposal: requires_review
effective_protection: pending_review_policy
reason_codes:
  - incomplete_scan
  - possible_sensitive_signals
evidence:
  raw_matched_values_stored: false
  full_document_copied_to_audit: false
~~~

**Đây là dữ liệu giả minh họa schema**; không ngụ ý tài sản A–E là cùng một file hoặc số liệu trên là kết quả quét thực tế. Trong thực thi, audit record phải tham chiếu đúng tài sản/phiên bản và phản ánh dữ liệu đã xử lý thật.

## 16. Kiểm thử pattern matching trước khi triển khai

| Ca kiểm thử | Dữ liệu giả hoặc tình huống | Kỳ vọng |
| --- | --- | --- |
| **Positive cơ bản** | Chuỗi cấu hình giả khớp pattern. | Phát tín hiệu đúng rule, không ghi raw value. |
| **False positive** | Tài liệu hướng dẫn chứa keyword hoặc token giả. | Có tín hiệu nhưng review/ngữ cảnh không tự kết luận secret thật. |
| **False negative** | Dữ liệu nhạy cảm được viết ở định dạng mà regex hiện tại không nhận ra. | Tập thử phát hiện lỗ hổng; backlog điều chỉnh rule. |
| **Unicode/tiếng Việt** | Văn bản có dấu, không dấu, ký tự kết hợp. | Normalizer và boundary có hành vi đúng theo đặc tả từng rule. |
| **OCR không đầy đủ** | PDF scan có các trang mờ hoặc trang không đọc được. | Báo PARTIAL_SCAN, không ghi SCAN_COMPLETE_NO_MATCH. |
| **File quá lớn** | Đầu vào vượt hạn mức. | Không scan vô hạn; có trạng thái/định tuyến xử lý lại. |
| **Regex hiệu năng xấu** | Chuỗi dài, gần khớp nhưng thất bại ở cuối. | Giới hạn thời gian/tài nguyên được kiểm chứng, không treo đường API. |
| **Match nhiều lần** | Nhiều chuỗi giả khớp trên một file. | Count cap và trạng thái kết quả bị cắt rõ ràng. |
| **Ngoại lệ quá rộng** | File tên “test” nhưng chứa tín hiệu nghiêm trọng giả. | Không tự bỏ qua chỉ vì tên hoặc từ khóa “test”. |
| **Thay đổi phiên bản** | File đã duyệt được thêm nội dung mới. | Trigger quét/review lại; không dựa vào quyết định cũ. |
| **Bảo vệ dữ liệu** | Chuỗi đánh dấu giả có vẻ nhạy cảm trong nguồn. | Không lọt vào log/trace/ticket hoặc bản xuất trái chính sách. |
| **Enforcement** | Đề xuất nhãn cao nhưng lưu trữ vẫn có link công khai. | Có cảnh báo mismatch và xử lý quyền trước khi coi hoàn tất. |
| **Quyền reviewer** | Tài khoản không thuộc nhóm đánh giá xem evidence. | Bị từ chối, không lộ trích đoạn hoặc nội dung gốc. |
| **Backup/test/retention** | Bản OCR text giả quá hạn hoặc được phục hồi. | Có vòng đời/giới hạn quyền phù hợp, đối soát sau restore. |

### Các tiêu chí nghiệm thu nên tách riêng

**Detection correctness:** đúng rule, đúng phạm vi, xử lý chuỗi đặc biệt và đếm match có giới hạn.

**Coverage correctness:** phân biệt đã quét hết, thiếu trang, không hỗ trợ định dạng, lỗi hoặc bị cắt.

**Security of pipeline:** không có secret/raw data trong log; quyền scanner/reviewer/tác vụ export được giới hạn; có kiểm soát tài liệu không đáng tin.

**Policy correctness:** tín hiệu phù hợp được chuyển review/đề xuất nhãn, không tự hạ bảo vệ; có bằng chứng owner và phiên bản.

**Operational correctness:** latency, retry, dedup, timeout, khả năng xử lý backlog và cập nhật khi tài liệu/rule thay đổi.

## 17. Các sai lầm phổ biến và cách sửa

| Sai lầm | Vì sao sai | Cách cải thiện |
| --- | --- | --- |
| Regex khớp là dữ liệu cá nhân/secret thật. | Regex chỉ xác định hình dạng. | Validator, ngữ cảnh, review và thẩm định tác động. |
| Không match nghĩa là file Public. | Pattern không bao quát mọi nội dung nhạy cảm. | Phân biệt no-match với kết luận phân loại; xét chính sách/owner. |
| OCR không đọc được nhưng báo sạch. | Không có bằng chứng về phần chưa quét. | Báo coverage và trạng thái incomplete. |
| Viết một regex cho mọi định dạng. | Hệ engine, cấu trúc file, Unicode và cách encode khác nhau. | Tách rule theo loại dữ liệu và kiểm thử theo định dạng. |
| Tự động hạ nhãn dựa trên detector mới. | Có thể công khai dữ liệu do false negative hoặc thay rule. | Phê duyệt downgrade, giữ mức bảo vệ tạm. |
| Dùng một từ “example” làm allowlist toàn cục. | Secret thật có thể nằm trong file test/example. | Ngoại lệ theo asset/version/scope, có review và hết hạn. |
| Ghi toàn bộ match để debug. | Tạo kho dữ liệu nhạy cảm thứ cấp. | Chỉ ghi loại tín hiệu, vị trí, lý do và tham chiếu có quyền. |
| Không kiểm soát regex đầu vào. | Dễ gây xử lý kéo dài và ReDoS. | Giới hạn nguồn rule, tài nguyên, mẫu an toàn và kiểm thử. |
| Chỉ tối ưu precision. | Có thể bỏ sót nhiều tài sản nhạy cảm. | Đo recall, FN, coverage và mức tác động của sai sót. |
| Chỉ tối ưu recall. | Cảnh báo tràn ngập, reviewer quá tải. | Đo FP, precision, ngữ cảnh và phân luồng rủi ro. |
| Đồng nhất nhãn với quyền truy cập. | Gắn nhãn không tự chặn link hoặc export. | Test enforcement ở hệ thống lưu, API, DLP và chia sẻ. |
| Không quản lý log/cache/backup của scanner. | Dữ liệu nhạy cảm bị nhân bản trong pipeline. | Inventory, quyền, retention, xóa và kiểm tra bản sao. |
| Không kiểm tra tài liệu đã đổi phiên bản. | Nhãn cũ không phản ánh nội dung mới. | Trigger rescan/review theo content version và rule version. |

## 18. Bài tập thực hành: thiết kế bộ phát hiện cho một kho tài liệu

**Bối cảnh.** Một đội vận hành có kho tài liệu gồm file Markdown hướng dẫn, CSV giao nhận, PDF scan, file cấu hình và báo cáo tổng hợp. Nhóm muốn đưa vào một pattern scanner để **gợi ý nhãn, phát hiện secret và giảm nguy cơ chia sẻ dữ liệu vượt mục đích**.

Quy tắc sơ bộ của nhóm là: “Nếu file chứa chuỗi trông giống số điện thoại hoặc chữ CONFIDENTIAL thì gắn Confidential; nếu không khớp gì thì Public. Chạy regex trên tối đa 10.000 ký tự đầu tiên và ghi toàn bộ match vào log để kiểm chứng”.

### Yêu cầu

1. Chỉ ra **ít nhất sáu điểm không an toàn hoặc thiếu chính xác** trong thiết kế ban đầu, bao gồm trường hợp scan thiếu, dữ liệu giả và log.
2. Đề xuất **hai quy tắc khớp mẫu**: một rule cho mã tham chiếu nội bộ theo format giả định, một rule cho chuỗi dạng secret. Mô tả phạm vi, validator, nguồn hỗ trợ và điều kiện review; không cần nhận diện mọi định dạng trên đời.
3. Thiết kế schema tín hiệu tối thiểu có rule ID/version, loại tín hiệu, vị trí, coverage và trạng thái, **không chứa raw secret**.
4. Vẽ data map từ file gốc tới parser/OCR, matcher, review queue, nhãn, DLP, log, backup và tác vụ retention.
5. Tạo tập test **có cả trường hợp match đúng, match sai, bỏ sót, Unicode, PDF scan thiếu và đầu vào dài gây chậm**.
6. Đề xuất tiêu chí để một tài liệu được tự gắn nhãn theo policy, khi nào bắt buộc review và khi nào chặn hạ nhãn.
7. Tính precision/recall từ bảng 200 tài liệu ở mục 10, rồi giải thích vì sao precision 80% hoặc recall 90% chưa đủ để quyết định tự công bố các file.
8. Đưa ra quy trình khi phát hiện khả năng có secret thật trong file đã chia sẻ cho bên thứ ba; phân biệt hành động điều tra, thu hồi, cập nhật nhãn và xử lý bản sao.

### Hướng phân tích tham khảo

Quy tắc **“no match = Public”** bỏ qua mọi thông tin nhạy cảm không theo mẫu và dữ liệu chưa quét. Cắt 10.000 ký tự đầu nhưng vẫn báo “đã quét đủ” là sai. Ghi toàn bộ match vào log có thể làm lộ dữ liệu. Chữ “CONFIDENTIAL” trong hướng dẫn có thể chỉ là ví dụ, còn một tài liệu thực sự nhạy cảm có thể không chứa từ đó. Các trường dữ liệu như địa chỉ và lịch sử giao dịch có thể tạo tác động lớn khi kết hợp dù regex riêng không phát hiện đầy đủ.

Một quy trình tốt tách **match, validation, context và owner review**, có trạng thái PARTIAL_SCAN và bảo vệ tạm. Không dùng matcher để tự xác minh secret đang hoạt động; chuyển người có thẩm quyền đánh giá và xử lý thu hồi/luân chuyển nếu cần. Review và enforcement phải xét **toàn bộ file, bản sao, người nhận và khả năng tiếp tục chia sẻ**.

Với bảng mục 10, precision bằng **36/(36+9) = 80%**, recall bằng **36/(36+4) = 90%**. Dù nhiều cảnh báo đúng, bốn tài liệu nhạy cảm bị bỏ sót vẫn có thể gây hậu quả lớn; cần xét loại tài liệu và mức tác động, không chỉ một tỷ lệ.

## 19. Checklist thiết kế pattern matching

1. **Mục đích detector rõ chưa?** Đang tìm nhóm dữ liệu nào, để phục vụ use case và quyết định gì?
2. **Đơn vị scan và phạm vi nguồn rõ chưa?** Cột, bản ghi, file, trang, attachment, ảnh/OCR, log hay dữ liệu dẫn xuất?
3. **Quy tắc có phiên bản và owner không?** Có biết regex, validator, normalizer và ngữ cảnh áp dụng?
4. **Có giới hạn hiệu năng không?** Kiểm tra ReDoS, đầu vào lớn, thời gian, số match và trạng thái khi cắt?
5. **Coverage được ghi thật không?** Không nhầm không khớp với chưa quét, scan lỗi hoặc định dạng không hỗ trợ?
6. **Có kiểm tra false positive/false negative không?** Có tập tham chiếu đại diện, bao gồm cả tài liệu không bị cảnh báo?
7. **Tín hiệu có tách khỏi nhãn không?** Không tự nâng/hạ nhãn chỉ từ match nếu thiếu ngữ cảnh và chính sách?
8. **Có ngưỡng review dựa trên tác động không?** Secret nghi ngờ, kết quả xung đột, hạ nhãn hoặc chia sẻ ngoài có được xét riêng?
9. **Bằng chứng có tối thiểu không?** Có tránh lưu raw match, token, request body và trích đoạn nhạy cảm trong log/ticket?
10. **Quyền scanner và reviewer đúng nhiệm vụ không?** Có kiểm soát truy cập tài sản gốc, bằng chứng và export?
11. **Nhãn có được thực thi không?** DLP, API, link chia sẻ, search, backup và file xuất có tuân theo quyết định?
12. **Bản sao của pipeline được quản lý chưa?** OCR text, cache, queue, index, staging/test và backup có retention và xóa?
13. **Đã đặt trigger quét lại chưa?** Khi nội dung, rule, parser, ngôn ngữ, bên nhận hoặc mục đích thay đổi?
14. **Có thể giải thích quyết định không?** Asset/version, rule/version, reason code, trạng thái review và bằng chứng kiểm tra có truy vết được?

**Pattern matching là một công cụ phát hiện có cấu trúc, không phải lời chứng nhận rằng dữ liệu đã được phân loại đúng hoặc an toàn để công khai.** Giá trị thực của nó nằm ở **mẫu được định nghĩa và kiểm thử tốt, ngữ cảnh được đánh giá, độ bao phủ minh bạch, quyền truy cập giới hạn và sự liên kết với nhãn, mục đích, minimization và control ở mọi điểm xử lý**. Khi quản lý được cả sai sót lẫn dữ liệu do scanner tạo ra, tổ chức có thể mở rộng phân loại tự động mà không biến chính pipeline thành nơi tập trung và rò rỉ thông tin nhạy cảm.
