# Kiểm tra tính lũy đẳng, khả năng mất thông tin và lỗi phát sinh

## Mục tiêu học tập

Trong chương **Chuẩn hóa dữ liệu** của module **DATA_QUALITY**, một pipeline có thể chạy thành công và tạo ra các giá trị “đồng đều” hơn, nhưng vẫn làm hỏng thông tin: xóa số 0 đầu mã định danh, làm mất dấu tiếng Việt, cắt ngắn mã, chuyển NULL thành 0 hoặc gộp nhầm hai khách hàng. Ngược lại, một quy tắc trông vô hại như chỉ bỏ một dấu cách đầu chuỗi có thể **tiếp tục thay đổi kết quả mỗi khi chạy lại**, khiến replay và backfill cho kết quả khác lần đầu.

Vì thế, sau khi thiết kế một phép chuẩn hóa, cần trả lời ba câu hỏi khác nhau:

1. **Tính lũy đẳng (idempotency):** áp dụng quy tắc thêm lần nữa có giữ nguyên kết quả không?
2. **Khả năng mất thông tin (information loss):** quy tắc có xóa đi khác biệt mang ý nghĩa nghiệp vụ, làm va chạm khóa hoặc không thể truy ngược nguồn không?
3. **Lỗi phát sinh (introduced defects):** quy tắc có tạo ra giá trị sai, bản ghi trùng, mất bản ghi, sai loại dữ liệu hoặc mâu thuẫn với nguồn chuẩn không?

Đây là một bài học tự chứa trong phạm vi **DATA_QUALITY**: đánh giá chất lượng dữ liệu theo **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, thực hành data profiling, thiết kế quy tắc/chỉ số, phát hiện bất thường, xử lý bản ghi lỗi và giám sát pipeline bằng **PostgreSQL và Java 17**.

Sau bài này, người học có thể:

- Phát biểu và kiểm tra chính xác tính chất **f(f(x)) = f(x)**, phân biệt nó với tính quyết định và khả năng replay không tạo tác dụng phụ.
- Phân biệt **mất biểu diễn nguyên gốc** với **mất khác biệt có ý nghĩa nghiệp vụ**; hiểu khi nào chuẩn hóa nhiều-đến-một được phép.
- Xây dựng các phép kiểm **idempotency, collision, bảo toàn số dòng/tập khóa, miền dữ liệu, NULL và đối chiếu nguồn chuẩn**.
- Viết SQL và Java để kiểm thử cả **quy tắc an toàn** lẫn **quy tắc cố tình lỗi** trên cùng một tập dữ liệu.
- Lưu bản gốc, phiên bản quy tắc, dấu vết trước/sau, trạng thái PASS/FAIL/UNKNOWN và kết quả theo lô để có thể kiểm toán.
- Đề xuất quarantine, rollback, replay và cảnh báo khi quy tắc chuẩn hóa làm thay đổi chất lượng dữ liệu.

> **Nguyên tắc:** **Idempotent không đồng nghĩa đúng, không mất thông tin hoặc an toàn.** Một hàm luôn trả về chuỗi rỗng cũng có tính lũy đẳng, nhưng phá hủy gần như toàn bộ nội dung.

## 1. Đặt chuẩn hóa vào đúng bối cảnh nghiệp vụ

Chuẩn hóa dữ liệu là phép biến đổi một biểu diễn đầu vào sang biểu diễn thống nhất theo **hợp đồng dữ liệu**. Ví dụ:

| Trường | Dữ liệu nguồn | Chuẩn hóa có thể phù hợp | Điều kiện |
|---|---|---|---|
| Mã khách hàng ASCII không phân biệt hoa/thường | " ab-001 " | "AB-001" | Hợp đồng cho phép bỏ khoảng trắng ngoài và đổi case |
| Tên hiển thị | "NGUYỄN THỊ LAN" | Giữ raw/display; tạo khóa so khớp riêng | Không tự làm mất dấu hay kiểu viết đã được xác minh |
| Ngày tháng dạng chuỗi | "03/04/2026" | Ngày ISO được parse theo locale đã xác nhận | Biết chuỗi là dd/MM hay MM/dd |
| Giá tiền | "1.250,50" | DECIMAL 1250.50 nếu locale quy định | Không dùng float để tính tiền |
| Trọng lượng | 1,2 kg | 1200 g | Đơn vị nguồn đáng tin, quy tắc làm tròn rõ |
| Mã định danh có số 0 đầu | "AC-001" | Giữ "AC-001" | Số 0 là thành phần của định danh |
| Token bảo mật | "AbC123" | Thường giữ chính xác | Không tự lowercase/uppercase |

**Không có quy tắc chuẩn hóa “dùng được cho mọi trường”.** Với mã khách hàng của bài này, chuẩn hóa case và khoảng trắng ngoài là một phép biến đổi **được hợp đồng cho phép**. Nhưng chuyển mã thành số nguyên, cắt bớt ký tự hoặc bỏ số 0 đầu lại có thể hợp nhất các định danh khác nhau.

### 1.1. Bốn cột cần được tách

- **raw_value:** dữ liệu gốc nhận được, không bị ghi đè.
- **normalized_candidate:** kết quả của một quy tắc cụ thể, có thể cần kiểm tra thêm.
- **canonical_value / canonical_id:** giá trị được nguồn thẩm quyền hoặc quy trình xác minh phê duyệt.
- **rule_version + provenance:** tên quy tắc, cấu hình, phiên bản code/Unicode, thời điểm chạy, nguồn, ID và trạng thái kiểm tra.

Chẳng hạn, hai dòng từ WEB và CRM cùng thuộc một khách hàng:

~~~text
entity_id = C01
WEB raw_code = "  ab-001"
CRM raw_code = "AB-001"

normalized_code = "AB-001"
canonical_id = C01  (đã được nguồn quản lý định danh xác nhận)
~~~

Đối với một khách hàng khác, **"AC-001" và "AC-1"** được hợp đồng quy định là **hai mã khác nhau**. Vì thế, phép loại bỏ số 0 ở đầu phần số sẽ gây lỗi mặc dù kết quả trông ngắn gọn hơn.

## 2. Tính lũy đẳng: chạy một lần hay nhiều lần đều cùng kết quả

Một hàm chuẩn hóa **f** có tính lũy đẳng khi:

\[
\boxed{f(f(x)) = f(x)}
\]

với **mọi đầu vào thuộc miền được hợp đồng quy định**, kể cả biên như chuỗi rỗng và NULL nếu hàm nhận những giá trị đó.

Tính chất này quan trọng vì pipeline dữ liệu thường có **retry, replay, backfill, chạy lại khi job lỗi và làm mới một bảng đích**. Nếu cùng bản ghi bị chuẩn hóa hai lần mà kết quả khác, người sử dụng có thể nhận hai cách biểu diễn khác nhau của cùng một sự kiện.

### 2.1. Ví dụ lũy đẳng

Giả định customer code là ASCII; được phép bỏ toàn bộ dấu cách thường ở hai đầu và đổi **a–z** thành **A–Z**, nhưng phải giữ nguyên chữ số và dấu gạch nối.

~~~text
f("  ab-001 ") = "AB-001"
f("AB-001")    = "AB-001"

f(f("  ab-001 ")) = "AB-001" = f("  ab-001 ")
~~~

Với tên tiếng Việt, một khóa so khớp có thể dùng **NFC + gộp khoảng trắng + lowercase theo locale**. Nếu được thiết kế và kiểm thử đúng, áp dụng lại khóa đó không được tiếp tục xóa ký tự. Tuy nhiên, tên hiển thị và bản gốc vẫn phải giữ riêng.

### 2.2. Ví dụ không lũy đẳng

Một hàm lỗi chỉ xóa **một** dấu cách ASCII ở đầu:

~~~text
g("  ab-001")    = " ab-001"
g(g("  ab-001")) = "ab-001"

=> g(g(x)) != g(x)
~~~

Lỗi thường xuất hiện khi dùng hàm thay thế **chỉ một lần** thay vì loại bỏ toàn bộ phần cần chuẩn hóa, hoặc khi pipeline dùng nhiều giai đoạn có thứ tự không ổn định.

### 2.3. Idempotency khác determinism và replay safety

| Thuộc tính | Câu hỏi | Ví dụ kiểm thử |
|---|---|---|
| **Deterministic** | Cùng input + cùng version + cấu hình có luôn trả cùng output? | Hai worker tạo cùng khóa cho một mã |
| **Idempotent** | Kết quả sau lần thứ hai có giống sau lần thứ nhất? | f(f(x)) = f(x) |
| **Replay-safe** | Chạy lại job có gây thêm bản ghi, thêm giao dịch hoặc thay trạng thái sai không? | Upsert có khóa idempotency, không nhân số dòng |
| **Semantic-preserving** | Các khác biệt cần giữ theo nghiệp vụ có được giữ? | AC-001 không bị gộp với AC-1 |
| **Auditable** | Có thể giải thích và tái hiện phép biến đổi không? | Lưu raw, rule version, output và quyết định |

**Một hàm có thể deterministic và idempotent nhưng vẫn gây mất thông tin.** Ngược lại, một hàm chuẩn hóa chuỗi lũy đẳng vẫn không bảo đảm *pipeline ghi dữ liệu* idempotent nếu mỗi lần chạy lại thực hiện INSERT thêm một hàng.

### 2.4. Kiểm tra trên toàn miền, không chỉ một vài giá trị

Một phép thử với "AB-001" chỉ cho thấy một trường hợp đạt. Bộ test phải bao gồm:

- Chuỗi đã đúng chuẩn, chuỗi có hai hay nhiều khoảng trắng đầu/cuối.
- Ký tự chữ hoa và thường, ký tự không thuộc ASCII nếu contract chỉ cho phép ASCII.
- Giá trị NULL, rỗng, chỉ có khoảng trắng, giá trị không parse được.
- Unicode dựng sẵn và Unicode dấu kết hợp (NFC/NFD).
- Mã có số 0 ở đầu; mã dài gần giới hạn cột.
- Replay cùng dữ liệu, dữ liệu bị trùng, dữ liệu thuộc nhiều nguồn.
- Dữ liệu gần deadline và ở ranh giới của những phép làm tròn số/ngày.

**Kiểm tra lũy đẳng là một tính chất của thuật toán**. Không vì một mẫu 100% PASS mà tuyên bố chứng minh tuyệt đối trên mọi đầu vào có thể có.

## 3. Mất thông tin: điều gì thực sự phải được giữ?

Một hàm **không một-một (non-injective)** có thể đưa nhiều input về cùng một output:

~~~text
x1 != x2
f(x1) = f(x2)
~~~

Điều này không tự là lỗi. Nếu hợp đồng nói **" ab-001 "** và **"AB-001"** là cùng mã, collision giữa hai *biểu diễn* là mục tiêu mong muốn. Nhưng nếu **"AC-001"** và **"AC-1"** là hai mã của hai khách hàng khác nhau, cùng output **"AC-1"** sẽ làm mất khả năng phân biệt.

### 3.1. Ba dạng mất thông tin

| Dạng mất | Ví dụ | Ý nghĩa |
|---|---|---|
| **Mất biểu diễn raw** | Bỏ khoảng trắng hoặc đổi case rồi ghi đè raw | Không tái tạo được chính xác chuỗi đầu vào |
| **Mất khác biệt nghiệp vụ** | AC-001 và AC-1 bị gộp; tên Hòa và Hoa bị đồng nhất | Dễ ghép nhầm hai thực thể hoặc thay đổi ý nghĩa |
| **Mất dấu vết/provenance** | Chỉ lưu kết quả cuối, không giữ source/version/lý do sửa | Không thể kiểm toán hoặc phục hồi đúng |

Ngay cả phép chuẩn hóa được **chấp nhận về mặt ngữ nghĩa** vẫn có thể làm mất chính xác hình thức raw. Vì vậy, để kiểm toán, thường phải **giữ raw bất biến**, không kỳ vọng phép đảo f⁻¹ từ khóa đã chuẩn hóa.

### 3.2. Những phép biến đổi dễ gây mất thông tin

- **Xóa số 0 đầu định danh:** "AC-001" → "AC-1" dù hai mã có thể khác nhau.
- **Cắt ngắn/truncate:** "ZZ-101" và "ZZ-102" → cùng "ZZ-10".
- **Xóa dấu tiếng Việt:** "Hòa" và "Hoa" → "Hoa"; "Lê" và "Le" → "Le".
- **Đổi Đ thành D:** "Đặng" và "Dang" có thể bị gộp khi đồng thời bỏ dấu.
- **Làm tròn quá sớm:** 1.004 và 1.005 có thể bị gán cùng một giá trị tại precision không phù hợp.
- **Ép kiểu và parse sai:** tiền "1.250,50" thành 125050 hoặc timestamp bị dịch timezone.
- **Thay NULL bằng 0:** thiếu số đo bị hiểu là số đo thật bằng 0.
- **Ép hết về chữ thường:** phá token hoặc định danh được quy định phân biệt case.
- **Loại ký tự bị coi là “lạ”:** vô tình bỏ ký tự hợp lệ trong tên hoặc mô tả đa ngôn ngữ.
- **JOIN/dedup theo khóa mới:** hai đối tượng bị gộp thành một và một bản ghi bị loại.

### 3.3. Không được dùng tỷ lệ “khóa trùng” một cách máy móc

Một khóa giống nhau có hai cách diễn giải:

1. **Trùng biểu diễn được phép:** nhiều hàng nguồn của **cùng canonical ID** tạo cùng khóa, có thể là mục tiêu của chuẩn hóa.
2. **Collision giữa thực thể:** một khóa được gán cho **nhiều canonical ID khác nhau**, có nguy cơ làm sai tính duy nhất và tính chính xác.

Cần kiểm tra collision theo **ID thẩm quyền** hoặc bằng chứng thực thể độc lập. Nếu không có ID/nguồn đáng tin, kết quả là **UNKNOWN_REVIEW**, không được tự kết luận hai người/two sản phẩm là một.

Tên người đặc biệt không phù hợp làm **unique identifier**: hai người khác nhau có thể cùng tên ngay cả khi không hề qua phép chuẩn hóa.

## 4. Lỗi mới phát sinh sau chuẩn hóa

Một bản ghi có thể vượt qua regex/kiểu dữ liệu nhưng sai ở mức nghiệp vụ. Kiểm soát cần so sánh **trước và sau** theo nhiều chiều DATA_QUALITY:

| Chiều DQ | Lỗi do phép chuẩn hóa có thể tạo ra | Cách kiểm tra |
|---|---|---|
| **Đầy đủ** | Chuỗi không parse được bị bỏ hàng, NULL thành chuỗi rỗng, cột bị xóa | So row count, key coverage, NULL trước/sau |
| **Hợp lệ** | Chuyển mã thành ký tự không nằm trong miền, ngày không hợp lệ | Kiểm tra pattern/domain và type sau biến đổi |
| **Chính xác** | Sai đơn vị, sai số tiền, đổi dấu/tên, tính toán lệch | Đối chiếu nguồn chuẩn và rule đã phê duyệt |
| **Nhất quán** | SQL tạo khóa khác Java, mapping khác theo môi trường | So cùng input/rule/version trên nhiều hệ thống |
| **Duy nhất** | Hai canonical ID khác nhau trùng normalized key | Collision test theo ID thẩm quyền |
| **Kịp thời** | Job chuẩn hóa chậm hoặc replay làm trễ pipeline | Đo SLA, backlog, watermark, attempt history |

**Đạt format không chứng minh tính đúng đắn.** Việc chuyển "AC-001" thành "AC-1" vẫn có thể giữ đúng một regex mã, nhưng đã làm sai **identity semantics**.

### 4.1. Cây quyết định kiểm soát một rule mới

~~~mermaid
flowchart TD
    A["Raw + data contract + rule version"] --> B["Chạy rule trên dữ liệu thử"]
    B --> C{"Kết quả có idempotent?"}
    C -->|Không| D["FAIL: sửa thuật toán"]
    C -->|Có| E{"Có giữ bất biến nghiệp vụ?"}
    E -->|Không| F["FAIL/QUARANTINE: collision hoặc sai nghĩa"]
    E -->|Chưa đủ chứng cứ| G["UNKNOWN: review với data owner"]
    E -->|Có| H{"Không mất dòng, không lỗi mới?"}
    H -->|Không| I["FAIL: kiểm tra mapping/dedup/parse"]
    H -->|Có| J["APPROVED: triển khai có version"]
    J --> K["Giám sát và replay an toàn"]
~~~

Không coi quy tắc “đã qua bài thử idempotency” là đủ để phát hành. Phải xét **tác dụng trên dữ liệu thực và các bất biến liên bảng**.

## 5. Hợp đồng thực hành: mã khách hàng và tên

Để kiểm thử có kết quả tính tay rõ ràng, giả định:

- **Grain:** một bản ghi đến từ một nguồn; các nguồn có thể cùng đề cập một entity.
- **entity_id:** ID được hệ thống danh tính thẩm quyền xác nhận, dùng làm bằng chứng độc lập khi tìm collision.
- **Mã hợp lệ:** **hai chữ cái ASCII + dấu gạch nối + từ một tới ba chữ số**, ví dụ "AC-001", "AC-1", "EF-02". **Số 0 đầu có ý nghĩa**.
- **Tương đương được phép đối với mã:** bỏ dấu cách ASCII ở hai đầu, đổi **chữ a–z thành A–Z**. Không loại số 0, không xóa dấu gạch nối, không cắt chuỗi.
- **Tên:** giữ raw/display. Tạo khóa so khớp tùy mục đích bằng **Unicode NFC, gộp khoảng trắng, lowercase tiếng Việt**; không xóa dấu.
- **Mã NULL:** UNKNOWN vì chưa có mã để đánh giá; **mã sai pattern:** FAIL_VALIDITY. Cả hai vẫn ở trong tập 12 dòng kỳ vọng.
- **Không suy entity_id chỉ từ tên hoặc mã chưa được xác minh**; ví dụ đã cung cấp entity_id làm chứng cứ học tập.

### 5.1. Dữ liệu 12 dòng

| ID dòng | entity_id | raw_code | raw_name | Diễn giải |
|---:|---|---|---|---|
| 1 | C01 | "  ab-001" | "NGUYỄN   THỊ LAN" | Có hai dấu cách đầu, case khác |
| 2 | C01 | "AB-001" | "Nguyễn Thị Lan" | Cùng thực thể C01, nguồn thứ hai |
| 3 | C02 | " ac-001 " | "Hòa" | Mã có số 0 đầu quan trọng |
| 4 | C03 | "AC-1" | "Hoa" | **Khác C02**, không được gộp |
| 5 | C04 | "ZZ-101" | "Đặng" | Một mã đầy đủ |
| 6 | C05 | "ZZ-102" | "Dang" | **Khác C04** |
| 7 | C06 | "BD-007" | "TRẦN   AN" | Cùng C06 với dòng 8 |
| 8 | C06 | " bd-007 " | "Trần An" | Case và khoảng trắng khác |
| 9 | C07 | "EF-02" | "Lê" | Phân biệt với EF-2 |
| 10 | C08 | "EF-2" | "Le" | **Khác C07** |
| 11 | C09 | NULL | "Bình" | Thiếu mã |
| 12 | C10 | "AA/999" | "Bình" | Mã sai định dạng; tên trùng người khác |

Có **12 dòng raw** thuộc **10 entity_id**. Các cặp dòng (1,2) và (7,8) cùng entity_id nên tạo cùng khóa mã chuẩn hóa là điều được phép. Hai người **C09** và **C10** cùng tên "Bình" chứng minh rằng ngay cả **tên giống chính xác** cũng không tự cho phép hợp nhất identity.

### 5.2. Kết quả kỳ vọng của rule mã an toàn

Hàm **f_code**: bỏ khoảng trắng ASCII ở hai đầu, đổi a–z thành A–Z, **giữ nguyên chữ số và dấu gạch nối**.

| Dòng | f_code(raw_code) | Đánh giá |
|---:|---|---|
| 1, 2 | AB-001 | PASS, cùng C01 |
| 3 | AC-001 | PASS, khác AC-1 |
| 4 | AC-1 | PASS, khác AC-001 |
| 5 | ZZ-101 | PASS |
| 6 | ZZ-102 | PASS |
| 7, 8 | BD-007 | PASS, cùng C06 |
| 9 | EF-02 | PASS, khác EF-2 |
| 10 | EF-2 | PASS, khác EF-02 |
| 11 | NULL | UNKNOWN_MISSING_CODE |
| 12 | AA/999 | FAIL_FORMAT |

Kỳ vọng:

~~~text
Raw rows                              = 12
Distinct authority entity_id          = 10
PASS code rule                        = 10
FAIL code format                      = 1
UNKNOWN missing code                  = 1
Distinct valid normalized code keys   = 8
Safe-code collision between different entity_id = 0
f_code(f_code(x)) != f_code(x)         = 0 dòng
~~~

Tỷ lệ PASS trên toàn bộ 12 dòng = **10/12 ≈ 83,33%**. Nếu chỉ báo tỷ lệ trên những dòng đã phân loại PASS/FAIL, kết quả = **10/11 ≈ 90,91%**, nhưng phải công bố **1 UNKNOWN**.

### 5.3. Hai phép biến đổi sai nhưng vẫn lũy đẳng

**Quy tắc nguy hiểm A:** bỏ số 0 đầu phần số của mã.

~~~text
AC-001 -> AC-1
AC-1   -> AC-1

EF-02  -> EF-2
EF-2   -> EF-2
~~~

Hai mã nguồn thuộc **hai entity_id khác nhau** cùng trở thành một khóa. Phép này vẫn lũy đẳng: sau khi loại hết số 0 đầu, chạy lần nữa không thay đổi gì. Có **2 nhóm collision nghiệp vụ**: **AC-1** (C02/C03), **EF-2** (C07/C08).

**Quy tắc nguy hiểm B:** giữ tối đa năm ký tự đầu.

~~~text
ZZ-101 -> ZZ-10
ZZ-102 -> ZZ-10
~~~

Đây cũng là hàm **lũy đẳng**: chuỗi đã cắt ngắn không tiếp tục bị cắt. Nhưng nó làm mất số phân biệt và tạo **một collision mới** giữa C04 và C05.

### 5.4. Mất thông tin trong tên tiếng Việt

Một phép xóa dấu có thể tạo thêm các collision:

~~~text
Hòa       -> hoa     (C02)
Hoa       -> hoa     (C03)

Đặng      -> dang    (C04, nếu vừa bỏ dấu vừa đổi Đ thành D)
Dang      -> dang    (C05)

Lê        -> le      (C07)
Le        -> le      (C08)
~~~

Có **ba nhóm khác nhau trước khi bỏ dấu nhưng giống nhau sau bỏ dấu**. Đó là nguy cơ mất phân biệt trên **khóa tìm kiếm**, không phải bằng chứng rằng tên nào sai. Trong bài, người sở hữu danh tính đã xác nhận các entity ID khác nhau, vì thế **không được dùng khóa bỏ dấu để merge**.

## 6. Thực hành SQL PostgreSQL: kiểm tra lũy đẳng và collision

Ví dụ dùng **PostgreSQL** với bảng tạm. Không cần quyền sửa bảng thật. Để kết quả mã ASCII ổn định, ví dụ dùng collation **"C"** cho bước UPPER và chỉ chấp nhận mẫu mã gồm chữ ASCII.

### 6.1. Tạo tập raw và giữ entity_id độc lập

~~~sql
CREATE TEMP TABLE raw_customer_input (
    row_id       integer PRIMARY KEY,
    entity_id    text NOT NULL,
    source_name  text NOT NULL,
    raw_code     text,
    raw_name     text
);

INSERT INTO raw_customer_input
    (row_id, entity_id, source_name, raw_code, raw_name)
VALUES
( 1, 'C01', 'WEB',     '  ab-001', 'NGUYỄN   THỊ LAN'),
( 2, 'C01', 'CRM',     'AB-001',   'Nguyễn Thị Lan'),
( 3, 'C02', 'WEB',     ' ac-001 ', 'Hòa'),
( 4, 'C03', 'CRM',     'AC-1',     'Hoa'),
( 5, 'C04', 'APP',     'ZZ-101',   'Đặng'),
( 6, 'C05', 'APP',     'ZZ-102',   'Dang'),
( 7, 'C06', 'WEB',     'BD-007',   'TRẦN   AN'),
( 8, 'C06', 'CRM',     ' bd-007 ', 'Trần An'),
( 9, 'C07', 'APP',     'EF-02',    'Lê'),
(10, 'C08', 'APP',     'EF-2',     'Le'),
(11, 'C09', 'WEB',     NULL,       'Bình'),
(12, 'C10', 'WEB',     'AA/999',   'Bình');
~~~

Đây là một **ảnh chụp raw của bài học**. Entity_id minh họa đã được nguồn thẩm quyền xác nhận. Trong production, không nên sinh entity_id bằng cách lấy LOWER(raw_name) rồi khẳng định đó là danh tính.

### 6.2. Profiling tính đầy đủ và tính hợp lệ

~~~sql
SELECT
    count(*) AS raw_rows,
    count(DISTINCT entity_id) AS authority_entities,
    count(*) FILTER (WHERE raw_code IS NULL)
        AS missing_codes,
    count(*) FILTER (WHERE raw_name IS NULL)
        AS missing_names
FROM raw_customer_input;
~~~

Kết quả:

~~~text
raw_rows         = 12
authority_entities = 10
missing_codes    = 1
missing_names    = 0
~~~

Tạo **candidate code** mà không ghi đè raw:

~~~sql
CREATE TEMP VIEW safe_code_audit AS
WITH normalized AS (
    SELECT
        row_id,
        entity_id,
        source_name,
        raw_code,
        raw_name,
        upper(btrim(raw_code) COLLATE "C") AS safe_code
    FROM raw_customer_input
)
SELECT
    *,
    CASE
        WHEN raw_code IS NULL
            THEN 'UNKNOWN_MISSING_CODE'
        WHEN safe_code ~ '^[A-Z]{2}-[0-9]{1,3}$'
            THEN 'PASS'
        ELSE 'FAIL_FORMAT'
    END AS code_verdict
FROM normalized;
~~~

Ở đây **btrim(text)** được dùng để bỏ dấu cách ASCII ở hai đầu. Hợp đồng chỉ cho phép ký tự ASCII của mã; với dữ liệu tiếng Việt hoặc tiếng Thổ, **không dùng cách này như một quy tắc case chung**.

~~~sql
SELECT
    row_id, entity_id, raw_code, safe_code, code_verdict
FROM safe_code_audit
ORDER BY row_id;
~~~

Kết quả phải đúng bảng mục 5.2. Việc raw_code = NULL tạo safe_code = NULL theo SQL, không tự chuyển thành "NULL" hoặc chuỗi trống.

### 6.3. Kiểm tra f(f(x)) = f(x) cho cả tập dữ liệu

~~~sql
SELECT
    row_id,
    raw_code,
    safe_code AS first_pass,
    upper(btrim(safe_code) COLLATE "C") AS second_pass
FROM safe_code_audit
WHERE safe_code IS DISTINCT FROM
      upper(btrim(safe_code) COLLATE "C")
ORDER BY row_id;
~~~

Kỳ vọng **0 dòng vi phạm**. Sử dụng **IS DISTINCT FROM** để so sánh an toàn với NULL; toán tử **<>** thông thường tạo UNKNOWN nếu một vế NULL, có thể bỏ sót bản ghi trong điều kiện WHERE.

Khi kiểm thử tính lũy đẳng, nên đối chiếu **NULL → NULL** theo quy tắc, nhưng vẫn báo **UNKNOWN_MISSING_CODE** cho một chỉ số completeness/validity riêng. **Idempotent NULL không phải dữ liệu đạt chất lượng.**

Xem ví dụ hàm không lũy đẳng:

~~~sql
SELECT
    regexp_replace('  ab-001', '^ ', '') AS first_pass,
    regexp_replace(
        regexp_replace('  ab-001', '^ ', ''),
        '^ ', ''
    ) AS second_pass;
~~~

Kết quả:

~~~text
first_pass  = " ab-001"
second_pass = "ab-001"
~~~

Chỉ xóa **một** dấu cách mỗi lần làm quy tắc phụ thuộc vào số lần job chạy. Nếu pipeline chạy lại trên bản đã biến đổi, kết quả khác lần đầu.

### 6.4. Kiểm tra collision ở quy tắc an toàn

~~~sql
SELECT
    safe_code,
    count(*) AS rows_with_key,
    count(DISTINCT entity_id) AS distinct_entities
FROM safe_code_audit
WHERE code_verdict = 'PASS'
GROUP BY safe_code
HAVING count(DISTINCT entity_id) > 1
ORDER BY safe_code;
~~~

Kỳ vọng **0 hàng** vì các khóa giống nhau chỉ thuộc cùng entity_id (C01 hoặc C06). Đó là một dấu hiệu phù hợp với hợp đồng của **mẫu thử**, chưa chứng minh không có collision ở mọi dữ liệu tương lai.

Trái lại, nhóm có nhiều dòng nhưng **cùng entity_id** là bình thường trong bài:

~~~sql
SELECT
    safe_code,
    count(*) AS source_rows,
    count(DISTINCT entity_id) AS distinct_entities
FROM safe_code_audit
WHERE code_verdict = 'PASS'
GROUP BY safe_code
HAVING count(*) > 1
ORDER BY safe_code;
~~~

Kỳ vọng **AB-001** và **BD-007**, mỗi khóa có hai dòng và **một entity_id**. Không xóa các hàng nguồn hoặc gọi đó là lỗi uniqueness khi chưa xác định grain của sản phẩm dữ liệu đích.

### 6.5. Chứng minh lỗi mất số 0 đầu

Một cách biến đổi **cố tình không an toàn** là tách phần mã, lấy phần số và bỏ mọi ký tự 0 ở đầu:

~~~sql
CREATE TEMP VIEW dangerous_zero_stripping AS
SELECT
    row_id,
    entity_id,
    safe_code,
    split_part(safe_code, '-', 1)
      || '-'
      || ltrim(split_part(safe_code, '-', 2), '0')
      AS risky_code
FROM safe_code_audit
WHERE code_verdict = 'PASS';
~~~

**Đừng dùng view này để sửa production.** Với mã toàn số 0, **ltrim(..., '0')** thậm chí có thể tạo hậu tố rỗng. Nó chỉ minh họa một phép biến đổi làm mất khác biệt nghiệp vụ.

~~~sql
SELECT
    risky_code,
    array_agg(DISTINCT safe_code ORDER BY safe_code)
        AS source_keys,
    array_agg(DISTINCT entity_id ORDER BY entity_id)
        AS authority_entities,
    count(DISTINCT entity_id) AS entity_count
FROM dangerous_zero_stripping
GROUP BY risky_code
HAVING count(DISTINCT entity_id) > 1
ORDER BY risky_code;
~~~

Kỳ vọng **2 nhóm collision gây hại**:

| risky_code | safe keys khác nhau | authority entity IDs |
|---|---|---|
| **AC-1** | AC-001, AC-1 | C02, C03 |
| **EF-2** | EF-02, EF-2 | C07, C08 |

Kiểm tra idempotency của view nguy hiểm không đủ phát hiện lỗi, vì sau lần đầu bỏ số 0, lần sau không còn gì để bỏ. Đây là minh chứng cụ thể rằng **idempotency và bảo toàn ngữ nghĩa là hai cổng kiểm tra độc lập**.

### 6.6. Phát hiện collision do cắt ngắn

~~~sql
WITH truncated AS (
    SELECT
        row_id,
        entity_id,
        safe_code,
        left(safe_code, 5) AS truncated_key
    FROM safe_code_audit
    WHERE code_verdict = 'PASS'
)
SELECT
    truncated_key,
    array_agg(DISTINCT safe_code ORDER BY safe_code)
        AS original_keys,
    array_agg(DISTINCT entity_id ORDER BY entity_id)
        AS entity_ids
FROM truncated
GROUP BY truncated_key
HAVING count(DISTINCT entity_id) > 1
ORDER BY truncated_key;
~~~

Kỳ vọng một nhóm **ZZ-10**, tạo từ **ZZ-101** của C04 và **ZZ-102** của C05. Hàm **LEFT(code,5)** là lũy đẳng nhưng không bảo toàn mã.

Không dùng VARCHAR(5), SUBSTRING hoặc phép cắt thừa độ dài để “đảm bảo cột không lỗi”; thay vì âm thầm cắt, nên **FAIL_LENGTH** và quarantine để giữ đầy đủ dữ liệu đầu vào.

### 6.7. Tổng hợp P/F/UNKNOWN, không bỏ hàng không hợp lệ

~~~sql
SELECT
    count(*) AS expected_rows,
    count(*) FILTER (
        WHERE code_verdict = 'PASS'
    ) AS pass_count,
    count(*) FILTER (
        WHERE code_verdict = 'FAIL_FORMAT'
    ) AS fail_count,
    count(*) FILTER (
        WHERE code_verdict = 'UNKNOWN_MISSING_CODE'
    ) AS unknown_count,
    round(
        100.0 * count(*) FILTER (
            WHERE code_verdict = 'PASS'
        ) / nullif(count(*), 0), 2
    ) AS strict_pass_pct
FROM safe_code_audit;
~~~

Kết quả **D=12, P=10, F=1, Q=1, strict=83,33%**. Bất biến **12 = 10 + 1 + 1** phải luôn đúng.

Đây là **tỷ lệ mã hợp lệ sau chuẩn hóa**; **không phải** tỷ lệ “không mất thông tin” hoặc “không có lỗi nghiệp vụ”. Collision phải báo thành một metric riêng có tập đủ điều kiện và nguồn xác minh tương ứng.

### 6.8. Ví dụ NFC và khác biệt byte của tên

PostgreSQL UTF-8 có hàm **normalize(text, NFC)**. Để kiểm tra hai biểu diễn Unicode tương đương bằng bytes:

~~~sql
SELECT
    convert_to(U&'e\0301', 'UTF8') =
      convert_to(U&'\00E9', 'UTF8')
      AS raw_same_bytes,
    convert_to(normalize(U&'e\0301', NFC), 'UTF8') =
      convert_to(normalize(U&'\00E9', NFC), 'UTF8')
      AS same_bytes_after_nfc;
~~~

Kỳ vọng **raw_same_bytes = false**, **same_bytes_after_nfc = true**. NFC **không tự bỏ dấu**, cũng không biến **Đ thành D**.

Đừng mặc định **LOWER** trong PostgreSQL có cùng quy tắc locale/Unicode version với Java. Nếu tên quốc tế được chuyển case ở nhiều nơi, phải dùng cùng **conformance fixtures**, version và chính sách collation. Với tên người, giữ raw/display, và không dùng khóa không dấu để tự quyết định identity.

## 7. Thực hành Java 17: kiểm thử ba thuộc tính độc lập

Java 17 cho phép viết bộ kiểm thử tính chất và đối chiếu entity_id. Ví dụ dùng **ASCII uppercasing có chủ đích** cho mã để không phụ thuộc vào locale mặc định của máy. Tên tiếng Việt chỉ được tạo khóa **phục vụ tìm kiếm**, không dùng làm định danh.

### 7.1. Bộ kiểm thử chính

~~~java
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.regex.Pattern;

public final class NormalizationSafetyInspector {
    enum Verdict { PASS, FAIL_FORMAT, UNKNOWN_MISSING_CODE }

    record Row(
        int id, String entityId, String rawCode, String rawName
    ) {}

    private static final Pattern CODE_PATTERN =
        Pattern.compile("^[A-Z]{2}-[0-9]{1,3}$");

    // Chỉ bỏ ký tự SPACE U+0020 ở hai đầu như hợp đồng mã.
    static String trimAsciiSpaces(String s) {
        int first = 0;
        int last = s.length();
        while (first < last && s.charAt(first) == ' ') first++;
        while (last > first && s.charAt(last - 1) == ' ') last--;
        return s.substring(first, last);
    }

    // Đổi chính xác a-z thành A-Z; không tự can thiệp Unicode khác.
    static String upperAscii(String s) {
        StringBuilder b = new StringBuilder(s.length());
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            b.append(c >= 'a' && c <= 'z'
                ? (char) (c - ('a' - 'A')) : c);
        }
        return b.toString();
    }

    static String safeCode(String raw) {
        if (raw == null) return null;
        return upperAscii(trimAsciiSpaces(raw));
    }

    static Verdict checkCode(String candidate) {
        if (candidate == null) return Verdict.UNKNOWN_MISSING_CODE;
        return CODE_PATTERN.matcher(candidate).matches()
            ? Verdict.PASS : Verdict.FAIL_FORMAT;
    }

    // Hàm lỗi: chỉ xóa đúng một dấu cách ASCII đầu chuỗi.
    static String badOneSpaceTrim(String raw) {
        return raw == null ? null : raw.replaceFirst("^ ", "");
    }

    // Hàm lỗi: bỏ số 0 đầu ở hậu tố định danh.
    static String badDropLeadingZeros(String code) {
        int hyphen = code.indexOf('-');
        String prefix = code.substring(0, hyphen + 1);
        String digits = code.substring(hyphen + 1);
        int k = 0;
        while (k < digits.length() && digits.charAt(k) == '0') k++;
        return prefix + digits.substring(k);
    }

    static String compactNfc(String raw) {
        if (raw == null) return null;
        String nfc = Normalizer.normalize(
            raw, Normalizer.Form.NFC);
        String spaced = nfc.replaceAll(
            "(?U)[\\p{Z}\\s]+", " ").trim();
        return Normalizer.normalize(
            spaced, Normalizer.Form.NFC);
    }

    static String safeNameKey(String raw) {
        String cleaned = compactNfc(raw);
        return cleaned == null ? null
            : Normalizer.normalize(
                cleaned.toLowerCase(Locale.forLanguageTag("vi-VN")),
                Normalizer.Form.NFC);
    }

    // Cố tình không an toàn: bỏ mọi dấu kết hợp và đổi đ thành d.
    static String badAccentlessName(String safeName) {
        String decomposed = Normalizer.normalize(
            safeName, Normalizer.Form.NFD);
        String withoutMarks = decomposed.replaceAll(
            "\\p{M}+", "");
        return Normalizer.normalize(
            withoutMarks.replace('đ', 'd').replace('Đ', 'D'),
            Normalizer.Form.NFC);
    }

    static void group(
            Map<String, Set<String>> result,
            String key, String authorityEntity) {
        result.computeIfAbsent(key, k -> new HashSet<>())
              .add(authorityEntity);
    }

    static long crossEntityGroups(Map<String, Set<String>> groups) {
        return groups.values().stream()
            .filter(ids -> ids.size() > 1).count();
    }

    public static void main(String[] args) {
        List<Row> rows = List.of(
            new Row( 1, "C01", "  ab-001", "NGUYỄN   THỊ LAN"),
            new Row( 2, "C01", "AB-001",   "Nguyễn Thị Lan"),
            new Row( 3, "C02", " ac-001 ", "Hòa"),
            new Row( 4, "C03", "AC-1",     "Hoa"),
            new Row( 5, "C04", "ZZ-101",   "Đặng"),
            new Row( 6, "C05", "ZZ-102",   "Dang"),
            new Row( 7, "C06", "BD-007",   "TRẦN   AN"),
            new Row( 8, "C06", " bd-007 ", "Trần An"),
            new Row( 9, "C07", "EF-02",    "Lê"),
            new Row(10, "C08", "EF-2",     "Le"),
            new Row(11, "C09", null,       "Bình"),
            new Row(12, "C10", "AA/999",   "Bình")
        );

        int pass = 0, fail = 0, unknown = 0;
        int idempotencyViolations = 0;
        Map<String, Set<String>> safeCodeEntities = new HashMap<>();
        Map<String, Set<String>> riskyZeroEntities = new HashMap<>();
        Map<String, Set<String>> truncatedEntities = new HashMap<>();
        Map<String, Set<String>> dangerousToSafeNames = new HashMap<>();

        for (Row row : rows) {
            String first = safeCode(row.rawCode());
            String second = safeCode(first);
            if (!Objects.equals(first, second)) idempotencyViolations++;

            Verdict verdict = checkCode(first);
            switch (verdict) {
                case PASS -> {
                    pass++;
                    group(safeCodeEntities, first, row.entityId());
                    group(riskyZeroEntities,
                        badDropLeadingZeros(first), row.entityId());
                    group(truncatedEntities,
                        first.substring(0, Math.min(5, first.length())),
                        row.entityId());
                }
                case FAIL_FORMAT -> fail++;
                case UNKNOWN_MISSING_CODE -> unknown++;
            }

            String safeName = safeNameKey(row.rawName());
            String riskyName = badAccentlessName(safeName);
            // Nhóm các tên SAFE khác nhau theo cùng khóa xóa dấu.
            group(dangerousToSafeNames, riskyName, safeName);
        }

        long safeCodeConflicts = crossEntityGroups(safeCodeEntities);
        long harmfulZeroGroups = crossEntityGroups(riskyZeroEntities);
        long harmfulTruncGroups = crossEntityGroups(truncatedEntities);
        long newNameMerges = crossEntityGroups(dangerousToSafeNames);

        if (pass != 10 || fail != 1 || unknown != 1
                || idempotencyViolations != 0
                || safeCodeConflicts != 0
                || harmfulZeroGroups != 2
                || harmfulTruncGroups != 1
                || newNameMerges != 3) {
            throw new AssertionError("Không khớp bộ test chuẩn hóa");
        }

        String sample = "  ab-001";
        String firstBad = badOneSpaceTrim(sample);
        String secondBad = badOneSpaceTrim(firstBad);
        if (firstBad.equals(secondBad)) {
            throw new AssertionError("Hàm lỗi phải không lũy đẳng");
        }

        if (!"hòa".equals(safeNameKey("Hòa"))
                || !"hoa".equals(safeNameKey("Hoa"))
                || safeNameKey("Hòa").equals(safeNameKey("Hoa"))) {
            throw new AssertionError("Đã làm mất dấu tiếng Việt");
        }

        System.out.println("P/F/Q=" + pass + "/" + fail + "/" + unknown);
        System.out.println("Idempotency violations=" + idempotencyViolations);
        System.out.println("Safe code cross-ID collisions=" + safeCodeConflicts);
        System.out.println("Risky zero-stripping collisions=" + harmfulZeroGroups);
        System.out.println("Risky truncation collisions=" + harmfulTruncGroups);
        System.out.println("New accent-removal name merges=" + newNameMerges);
        System.out.println("One-space trim non-idempotent=true");
    }
}
~~~

Kết quả mong đợi khi chạy bộ ví dụ trên **Java 17**:

~~~text
P/F/Q=10/1/1
Idempotency violations=0
Safe code cross-ID collisions=0
Risky zero-stripping collisions=2
Risky truncation collisions=1
New accent-removal name merges=3
One-space trim non-idempotent=true
~~~

### 7.2. Ý nghĩa của từng phép thử

- **Idempotency violations = 0:** quy tắc **safeCode** không tiếp tục thay đổi giá trị khi áp lại. Đây là kiểm tra của tập 12 dòng, không chứng minh mọi Unicode và ký tự có thể có.
- **Safe cross-ID collisions = 0:** với mã đã hợp lệ, không có khóa nào trùng giữa hai entity_id khác nhau trong tập mẫu.
- **Risky zero collisions = 2:** hai cặp mã bị gộp sai nếu bỏ số 0 đầu.
- **Risky truncation collisions = 1:** cặp ZZ-101/ZZ-102 bị gộp nếu lấy năm ký tự đầu.
- **New accent-removal name merges = 3:** ba nhóm tên **khác trước khi bỏ dấu** nhưng **giống nhau sau khi bỏ dấu**.
- **P/F/Q = 10/1/1:** kiểm tra hợp lệ của mã là một chỉ số riêng; NULL hoặc mã sai không được tính PASS chỉ vì f(f(x)) ổn định.

**Chú ý một ca khó:** C09 và C10 cùng tên "Bình" dù có entity_id khác nhau. Chúng có khóa tên giống nhau **ngay trước khi bỏ dấu**; vì vậy phép đếm **newNameMerges** so **tập các khóa tên an toàn** trước/sau, không đếm toàn bộ tên trùng như thể đều do bỏ dấu gây ra. Đây là bằng chứng rằng **tên không đủ làm unique ID**, ngay cả khi phép chuẩn hóa tên không lỗi.

### 7.3. Những hạn chế của code minh họa

- Dùng **Locale vi-VN** chỉ cho tên trong tập mẫu; dữ liệu đa ngôn ngữ cần locale theo trường, không lấy locale máy chủ.
- Ví dụ **badAccentlessName** là phép phá nghĩa cố tình để thấy collision; **không dùng làm hàm chuẩn hóa tên production**.
- Java xử lý trường hợp raw_code NULL mà không ném lỗi, nhưng trả **UNKNOWN_MISSING_CODE** theo contract; nếu trường bắt buộc, kiểm tra completeness tương ứng có thể coi là FAIL.
- **badDropLeadingZeros** có thể tạo hậu tố rỗng với mã toàn số 0; đó là thêm một ví dụ mất dữ liệu. Không sử dụng hàm nguy hiểm ngoài phạm vi test.
- **Không gọi** một phép kiểm trên 12 mẫu là chứng minh tuyệt đối. Cần property-based tests, fuzzing hợp lệ và bộ ca regression đại diện.
- Nếu Java và SQL tạo khóa khác nhau do collation, Unicode, xử lý whitespace, phải có **bộ fixtures** và version chung trước khi phát hành.
- Đếm **cross-ID collisions** yêu cầu entity_id đến từ nguồn thẩm quyền đáng tin. Nếu entity_id chỉ là mã được tạo từ chính normalized_key, phép kiểm sẽ trở nên vòng tròn và không phát hiện được sai khác.

## 8. Các loại kiểm thử nên đặt ở pipeline

Một bộ kiểm tra sản phẩm dữ liệu nên tách thành nhiều cổng độc lập.

### 8.1. Cổng A — Tính ổn định và lũy đẳng

**Bất biến:**

~~~text
normalized_1 = f(raw, rule_version)
normalized_2 = f(normalized_1, rule_version)

normalized_1 == normalized_2
~~~

Nếu dùng nhiều stage (trim → parse → map → serialize), cần kiểm tra **toàn bộ hàm hợp thành**, không chỉ từng stage riêng. Hai hàm idempotent **không bảo đảm** phép hợp thành luôn idempotent nếu chúng tương tác hoặc chạy theo thứ tự không ổn định.

Cần ghi rõ số đối tượng thử, phần chưa thử được và các giá trị đầu vào gây lỗi.

### 8.2. Cổng B — Bảo toàn phân biệt nghiệp vụ

Một policy equivalence cho biết những khác biệt nào **có thể gộp**. Ví dụ:

~~~text
Theo contract mã ASCII:
" ab-001 " ~ "AB-001"   (cùng nghĩa)
"AC-001"   !~ "AC-1"    (khác nghĩa)
"EF-02"    !~ "EF-2"    (khác nghĩa)
~~~

Nếu hai giá trị **không tương đương** theo contract nhưng f tạo cùng output, báo **HARMFUL_COLLISION**. Nếu không có bằng chứng đủ về quan hệ tương đương, báo **UNKNOWN_IDENTITY**, không tự merge.

Cổng này quan trọng hơn việc chỉ đếm **COUNT(DISTINCT normalized_key)** vì một chuỗi có thể vừa tăng số nhóm do parser khác nhau, vừa làm mất vài nhóm có ý nghĩa.

### 8.3. Cổng C — Không làm mất dòng, không nhân dòng

So sánh:

- **Số dòng raw kỳ vọng** với số dòng đã đi qua mọi stage.
- **Tập khóa nghiệp vụ kỳ vọng** với tập khóa sau chuẩn hóa.
- **Số dòng duplicate**, số lần replay, số event quarantined.
- **Tập đối tượng có thể ánh xạ một–một** và các nhóm collision có nhiều ID.

Nếu pipeline JOIN theo normalized_key và sinh **2 hàng đích từ 1 hàng nguồn**, lỗi uniqueness/count đã phát sinh. Nếu dedup theo khóa mới và loại một trong hai ID, lỗi completeness/accuracy đã phát sinh.

Không chỉ kiểm tra tỷ lệ trên những dòng **đã qua parser**: những dòng bị loại phải còn trong mẫu số hoặc được thống kê ở một trạng thái riêng.

### 8.4. Cổng D — Bất biến về định dạng và độ chính xác

Sau chuẩn hóa, kiểm tra:

| Bất biến | Ví dụ |
|---|---|
| **Miền giá trị** | Mã vẫn đúng pattern, trạng thái phải thuộc danh mục |
| **Đơn vị và precision** | 1,25 kg thành 1250 g, không thành 1250000 g |
| **NULL semantics** | NULL vẫn là thiếu bằng chứng, không bị gán 0 |
| **Thời điểm tuyệt đối** | Chuyển timezone không làm đổi instant |
| **Tổng và đếm** | Tổng tiền trước/sau bằng nhau khi quy tắc không đổi tiền |
| **ID mapping** | Một canonical ID không bị đổi sang thực thể khác |
| **Row lineage** | Mỗi output truy được nguồn và rule version |
| **Sự kiện lỗi** | Dữ liệu không parse được phải có mã lý do và quarantine |

Một quy tắc có thể idempotent và không gây collision trên khóa nhưng vẫn **làm tròn sai tiền** hoặc **đổi thời gian lệch múi giờ**. Các cổng kiểm tra phải độc lập.

### 8.5. Cổng E — Tương thích phiên bản và tái lập

**f_v1** và **f_v2** không nhất thiết cho cùng kết quả:

~~~text
f_v1(x) != f_v2(x) có thể là thay đổi có chủ đích.

Nhưng trong cùng một run:
  f_v1(f_v1(x)) phải = f_v1(x)
  và kết quả của f_v1 trên cùng input/version
  phải có thể tái hiện ở môi trường được hỗ trợ.
~~~

Khi đổi ICU/Unicode, locale, cách parse số, schema hay logic mapping, cần **rule version** và kiểm thử ngược. Không lấy f_v2 áp lên kết quả của f_v1 rồi coi đó là bằng chứng f_v1 không lũy đẳng.

## 9. Kế hoạch rollout an toàn cho một rule chuẩn hóa mới

### 9.1. Trước khi triển khai

1. **Ghi data contract**: trường nào, miền nào, những khác biệt có thể gộp, những khác biệt phải giữ.
2. **Thu dữ liệu profiling**: phân bố độ dài, NULL, ký tự Unicode, case, số 0 đầu, bản ghi trùng và source coverage.
3. **Xây bản thử shadow** trên dữ liệu đại diện, không ghi đè bảng đang phục vụ.
4. **Chạy test properties**: idempotency, determinism, coverage, collision, round-trip nếu phép chuyển được thiết kế khả nghịch.
5. **Đối chiếu với chủ dữ liệu** những nhóm va chạm và giá trị có nguy cơ mất ý nghĩa.
6. **Duyệt ngưỡng** của metric, mức ảnh hưởng, rollback và cách xử lý UNKNOWN.

### 9.2. Khi triển khai

- **Giữ raw bất biến** và tạo cột/table normalized mới với rule version.
- Nếu có thể, thực hiện **dual-write/shadow comparison** để so số lượng, giá trị, hiệu quả tìm kiếm và collision trước khi chuyển traffic.
- Thực hiện **upsert có khóa idempotency**, không INSERT thêm bản sao mỗi lần replay.
- Không đồng thời đổi mapping ID, Unicode library và chuẩn hóa tên nếu khó phân biệt nguồn lỗi.
- Đặt **data quality gate** cho các lỗi nghiêm trọng: mất bản ghi hoặc collision giữa canonical ID khác nhau phải có chính sách chặn/quarantine.
- Cung cấp nguồn/nhóm bị ảnh hưởng và thời điểm bật rule để theo dõi biến động.

### 9.3. Sau khi triển khai

- Giám sát **idempotency failures, semantic collisions, null changes, source coverage, invalid values, runtime và error rate**.
- So sánh theo **batch, source_system, locale, field_name, rule_version và consumer**.
- Khi cảnh báo, lấy sample raw và lineage để xác định lỗi của thuật toán hay lỗi của dữ liệu nguồn.
- Nếu phải rollback, không chỉ chuyển code về bản cũ: dữ liệu đã biến đổi/merge cần **phục hồi từ raw/snapshot** và kiểm toán ảnh hưởng.
- Nếu cần backfill, tạo **lịch sử đánh giá mới** và giữ kết quả trước đó thay vì sửa âm thầm báo cáo.

## 10. Thiết kế metric và lịch sử đánh giá

Một dashboard chuẩn hóa nên lưu những metric độc lập thay vì một số “normalization quality”.

| Metric | Tử số/mẫu số hoặc đơn vị | Ý nghĩa |
|---|---|---|
| **IDEMPOTENCY_PASS_RATE** | Số input có f(f(x)) = f(x) / số input đủ điều kiện kiểm thử | Độ ổn định của rule |
| **IDEMPOTENCY_VIOLATIONS** | Số input khác nhau giữa pass 1 và pass 2 | Các ca cần sửa thuật toán |
| **CODE_VALIDITY_RATE** | Số raw record có mã sau chuẩn hóa đúng contract / tất cả raw record yêu cầu mã | Chất lượng miền mã, P/F/UNKNOWN |
| **HARMFUL_COLLISION_GROUPS** | Số normalized key chứa nhiều authority ID không tương đương | Nguy cơ hợp nhất nhầm |
| **NEW_COLLISION_RATE** | Nhóm collision mới do rule tạo / số nhóm đủ điều kiện theo chính sách | Đo thay đổi về phân biệt |
| **ROW_PRESERVATION_RATE** | Số source event được ánh xạ/giữ vết tới output / số source event kỳ vọng | Phát hiện mất bản ghi |
| **UNKNOWN_IDENTITY_RATE** | Nhóm không đủ bằng chứng xác nhận equivalence / nhóm phải đối soát | Phần chưa thể quyết định |
| **NORMALIZATION_CHANGE_RATE** | Số dòng có candidate khác raw / dòng đủ điều kiện | Mức tác động; **không tự là tỷ lệ lỗi** |
| **REPLAY_DUPLICATE_COUNT** | Bản ghi trùng do replay ở grain đích | Kiểm soát idempotency của pipeline |
| **TRANSFORMATION_ERROR_RATE** | Parse/mapping error có bằng chứng / số bản ghi thuộc scope | Lỗi kỹ thuật phát sinh |

**Ví dụ trong 12 dòng:**

- **IDEMPOTENCY_PASS_RATE của safeCode:** 12/12 trên test sample nếu quy ước NULL→NULL; nhưng **không coi NULL là mã hợp lệ**.
- **CODE_VALIDITY:** P/F/Q = 10/1/1, strict PASS **83,33%**.
- **HARMFUL_COLLISION_GROUPS** với mã an toàn: **0**.
- Nếu thay bằng rule bỏ số 0: **2** nhóm collision gây hại.
- Nếu thay bằng rule truncate 5 ký tự: **1** nhóm collision gây hại.
- Với tên xóa dấu, **3** nhóm khóa **khác trước** bị đồng nhất sau phép biến đổi; và nhóm tên "Bình" minh họa tên không phải định danh duy nhất.

### 10.1. Không đánh đồng “khác biệt” với “lỗi”

Nếu chuyển " ab-001 " thành "AB-001", kết quả khác raw là **đúng mục tiêu chuẩn hóa**, không phải lỗi. Một dashboard chỉ báo “10% dữ liệu thay đổi” mà thiếu ngữ nghĩa dễ gây hiểu lầm.

Các nhãn vận hành có thể dùng:

- **PASS_CANONICAL:** đã chuẩn hoặc được chuyển về chuẩn hợp lệ theo hợp đồng.
- **FAIL_IDEMPOTENCY:** lần áp lại làm thay kết quả.
- **FAIL_INVALID_OUTPUT:** output vi phạm format/domain.
- **FAIL_HARMFUL_COLLISION:** gộp hai định danh khác nhau đã được chứng minh.
- **UNKNOWN_EQUIVALENCE:** chưa đủ bằng chứng hai raw value là cùng đối tượng.
- **UNKNOWN_MISSING_INPUT:** không có giá trị cần chuẩn hóa.
- **QUARANTINED:** bản ghi đang được giữ để xác minh, không đồng nghĩa đã xác minh sai.

Một bản ghi có thể vi phạm **nhiều rule** cùng lúc. Nếu muốn một nhãn duy nhất cho dashboard, định nghĩa **thứ tự ưu tiên** nhưng vẫn lưu **toàn bộ mã lỗi thành phần**.

### 10.2. Mẫu số và lịch sử

Với một rule có scope đã chốt:

~~~text
D = PASS + FAIL + UNKNOWN

Strict pass rate = PASS / D  (nếu D > 0)
Verified-only rate = PASS / (PASS + FAIL)
D = 0 -> N/A, không tự coi 100%
~~~

Lưu **batch_id, source snapshot, evaluated_at, rule_version, population count, P/F/Q, các nhóm collision và trạng thái PROVISIONAL/FINAL**. Nếu rule đổi từ v1 sang v2, cần **hai chuỗi metric khác version**, không nối các điểm như thể cùng định nghĩa.

Một phép chuẩn hóa có thể chạy lại trên **cùng batch** để điều tra, nên lưu **run_id/supersedes** và số liệu trước/sau. Không cộng hai run của cùng một cohort như hai tập raw độc lập.

## 11. Thực hành tình huống và bài tập

### Bài 1 — Phát biểu tính lũy đẳng

Hàm A bỏ toàn bộ dấu cách ASCII ở hai đầu chuỗi. Hàm B chỉ bỏ một dấu cách ở đầu. Với chuỗi "  AB-001", hãy tính giá trị sau lần thứ nhất và lần thứ hai của từng hàm. Hàm nào lũy đẳng?

### Bài 2 — Lũy đẳng nhưng sai

Một quy tắc đưa mọi chuỗi customer_code về chuỗi rỗng. Nó có lũy đẳng không? Vì sao vẫn tuyệt đối không thể chấp nhận?

### Bài 3 — Phân biệt collision lành và gây hại

Cho entity_id C01 từ WEB có mã " ab-001 " và từ CRM có mã "AB-001". Entity C02 có "AC-001", entity C03 có "AC-1". Nếu bỏ case/khoảng trắng, những nhóm nào là gộp hợp lệ? Nếu tiếp tục loại bỏ số 0 đầu, nhóm nào bị gộp sai?

### Bài 4 — Kiểm tra 12 dòng

Từ mục 5, tính P/F/UNKNOWN của code validity, số key mã hợp lệ phân biệt, số nhóm collision cross-entity của safeCode và số nhóm collision sau khi bỏ số 0 hoặc cắt 5 ký tự.

### Bài 5 — Tên tiếng Việt

Một engineer muốn bỏ dấu tiếng Việt và dùng normalized_name làm khóa duy nhất. Hãy phân tích ít nhất ba rủi ro; dùng Hòa/Hoa, Đặng/Dang, Lê/Le và hai người cùng tên "Bình" làm ví dụ.

### Bài 6 — NULL và thông tin mất

Có 100 raw records. Sau bước chuẩn hóa, 5 bản ghi sai định dạng bị parser âm thầm bỏ qua, 95 bản còn lại đều idempotent. Có được công bố “100% dữ liệu chuẩn hóa an toàn” không? Cần thêm những metric nào?

### Bài 7 — SQL và Java tạo khóa khác nhau

Một batch có mã và tên đa ngôn ngữ; Java và PostgreSQL tạo comparison_key khác nhau. Hãy nêu những metadata/configuration cần kiểm tra và cách tránh ghi đè sản phẩm dữ liệu trước khi sửa rule.

### Bài 8 — Kế hoạch triển khai

Một rule mới thay **customer_code = AC-001** thành **AC-1**, trong khi database có cả hai mã thuộc hai entity_id khác nhau. Hãy đề xuất kiểm soát preflight, phát hành, quarantine và rollback.

### Bài 9 — Idempotency của tác vụ ghi

Hàm chuẩn hóa chuỗi hoàn toàn idempotent. Nhưng job nhận event vẫn thực hiện **INSERT** một dòng vào bảng đích mỗi lần retry. Hãy giải thích tại sao pipeline **không replay-safe** và đề xuất cách sửa.

### Bài 10 — Thiết kế bộ test tự động

Soạn ma trận ít nhất năm loại input biên cho rule chuẩn hóa mã và ba loại **bất biến** bắt buộc. Xác định khi nào cần manual review thay vì tự sửa.

### Đáp án và gợi ý

1. Hàm A: "AB-001" ở cả hai lần ⇒ **idempotent**. Hàm B: lần một " AB-001", lần hai "AB-001" ⇒ **không idempotent**.
2. Có, vì f(f(x)) = "" = f(x). Nhưng nó **mất toàn bộ ý nghĩa mã**, khiến mọi định danh trùng nhau và phá uniqueness/accuracy.
3. C01 WEB/CRM tạo cùng **AB-001** là tương đương được cho phép. C02/C03 bị gộp từ AC-001/AC-1 khi bỏ số 0 đầu, là **collision gây hại**.
4. P/F/Q = **10/1/1**, có **8** safe code keys trên 10 dòng hợp lệ; **0** collision cross-ID với safeCode; **2** nhóm sau khi bỏ số 0 (AC-1, EF-2); **1** nhóm sau khi truncate 5 ký tự (ZZ-10).
5. Bỏ dấu mất chữ/âm vị, có thể gộp những người khác nhau, phá khả năng hiển thị và không thể phục hồi raw nếu bị ghi đè. Ngay hai người đều tên **Bình** đã minh họa tên không phải ID. Giữ **canonical ID độc lập + raw/display + search key**.
6. **Không.** Mẫu số kỳ vọng là 100, 5 bản ghi đã bị mất. Cần báo **row preservation, reject/quarantine count, parse errors, output validity, collision và source coverage**. Tỷ lệ idempotent trên 95 bản đã tới chỉ nói về nhóm được thử.
7. So **locale, Unicode NFC/NFKC, casefold/LOWER, ICU/collation version, xử lý khoảng trắng, encoding, rule version, field contract và raw bytes**. Dùng conformance fixtures và shadow comparison; không ghi đè raw/canonical ID.
8. Chặn release vì collision giữa C02/C03, giữ raw, đánh dấu HARMFUL_COLLISION, yêu cầu owner xác minh rule và chỉ triển khai phiên bản giữ số 0. Nếu đã phát hành, phục hồi từ raw/snapshot, replay idempotent và ghi audit/revision.
9. Tính lũy đẳng của **hàm chuẩn hóa** không kéo theo idempotency của **side effect**. Phải có event_id/khóa idempotency, constraint duy nhất, transaction/upsert có điều kiện và audit retry.
10. Gồm mã có 0 đầu, dấu cách nhiều lần, invalid pattern, NULL, dài quá giới hạn, case-sensitive ngoài scope, Unicode lạ. Bất biến: **f(f(x))=f(x)**, không gộp các ID khác nhau, không mất bản ghi/không chuyển NULL thành giá trị thật; thêm kiểm tra domain và mã lỗi. Khi không đủ bằng chứng tương đương, dùng **UNKNOWN/REVIEW**.

## 12. Checklist trước khi phê duyệt một quy tắc chuẩn hóa

- [ ] Đã xác định **field, grain, source, data owner và equivalence contract**.
- [ ] Có **raw bất biến**, normalized candidate, canonical ID và lineage.
- [ ] Có test **f(f(x)) = f(x)** trên trường hợp thông thường, biên, NULL, Unicode và replay.
- [ ] Đã tách **determinism**, **idempotency của hàm** và **idempotency của ghi dữ liệu**.
- [ ] Không xem **idempotent** là bằng chứng **không mất thông tin**.
- [ ] Đã phân biệt **mất hình thức raw** với **mất khác biệt ngữ nghĩa nghiệp vụ**.
- [ ] Không tự xóa số 0 đầu mã, cắt chuỗi, bỏ dấu, làm tròn hoặc điền mặc định khi chưa có contract.
- [ ] Đã kiểm tra **collision theo nguồn danh tính độc lập**, không theo normalized key tự tạo.
- [ ] Có **đối soát row count, tập khóa, NULL, domain và nguồn chuẩn** trước/sau.
- [ ] Có **P/F/UNKNOWN, mẫu số và nhóm không đủ bằng chứng** được công bố.
- [ ] Đã thử **SQL/Java với cùng fixtures, version, locale, timezone và Unicode/collation**.
- [ ] Có **quarantine, reason code, owner, audit, rollback và replay idempotent**.
- [ ] Có **rule_version, run_id, source snapshot và lịch sử metric/revision**.
- [ ] Có giám sát **collision mới, missing records, parse errors, replay duplicates và performance**.
- [ ] Đã kiểm tra quy tắc không làm suy giảm **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**.

**Kết luận:** Kiểm tra chuẩn hóa an toàn đòi hỏi ít nhất ba lớp bằng chứng độc lập: **hàm lũy đẳng**, **không làm mất những khác biệt nghiệp vụ cần bảo vệ**, và **không tạo lỗi mới cho dữ liệu/pipeline**. Kết quả của f(f(x)) = f(x) chỉ là điểm khởi đầu. Khi lưu raw, kiểm tra collision với nguồn thẩm quyền, đối soát số dòng và chỉ số P/F/UNKNOWN, cùng giám sát SQL/Java có version, nhóm **DATA_QUALITY** có thể chuẩn hóa biểu diễn mà vẫn giữ được danh tính, ý nghĩa và khả năng kiểm toán dữ liệu.
