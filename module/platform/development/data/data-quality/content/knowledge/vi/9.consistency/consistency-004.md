# Nhất quán về mã định danh và cách biểu diễn đối tượng

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **mã định danh của nguồn**, **khóa nghiệp vụ**, **mã định danh chuẩn (canonical ID)** và **khóa kỹ thuật (surrogate key)**.
2. Giải thích khi nào hai bản ghi đại diện cho **cùng một đối tượng**, khi nào chỉ giống tên/thuộc tính và khi nào chưa đủ bằng chứng để kết luận.
3. Thiết kế quy tắc nhất quán về **namespace, định dạng, kiểu dữ liệu, biểu diễn ký tự, ánh xạ mã và thời gian hiệu lực** giữa các hệ thống.
4. Phân biệt **nhất quán (consistency)** với **đầy đủ, hợp lệ, chính xác, duy nhất và kịp thời**; không che lỗi bằng cách chuẩn hóa hoặc ghép mã tùy tiện.
5. Viết truy vấn **PostgreSQL** kiểm tra ánh xạ một-nhiều, trùng thời gian hiệu lực, khóa mồ côi, xung đột thuộc tính và tỷ lệ xác minh được đối tượng.
6. Hiện thực bộ kiểm tra đơn giản bằng **Java 17**; lưu kết quả có bằng chứng, phiên bản quy tắc và phương án xử lý.
7. Xây chỉ số giám sát, cảnh báo và quy trình sửa dữ liệu khi đối tượng bị đổi mã, hợp nhất, tách hoặc đồng bộ không kịp.

## 1. Vì sao cùng một đối tượng có nhiều cách biểu diễn?

Trong module **DATA_QUALITY**, chất lượng dữ liệu không chỉ là đúng kiểu hay định dạng. Sáu chiều cần được kiểm soát gồm **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**. Với **tính nhất quán (consistency)**, một vấn đề phổ biến là cùng khách hàng, sản phẩm hoặc đơn hàng được biểu diễn bằng nhiều mã và thuộc tính ở các hệ thống khác nhau.

Ví dụ doanh nghiệp có ba ứng dụng:

| Hệ thống | Mã hiển thị | Tên đối tượng | Vai trò |
|---|---|---|---|
| CRM | `C-001` | Công ty Sao Mai | Quản lý quan hệ khách hàng |
| Billing | `00042` | CTY SAO MAI | Xuất hóa đơn |
| Support | `X-7` | Sao Mai Co. | Tiếp nhận hỗ trợ |

Ba mã **có thể** chỉ cùng một khách hàng, nhưng sự giống nhau giữa các tên **không đủ chứng minh** điều đó. Cần có bằng chứng từ khóa đã xác minh, quy trình kết nối danh tính, hồ sơ pháp nhân hoặc mapping được chủ sở hữu phê duyệt.

Giả sử danh mục danh tính đã kiểm chứng xác nhận:

~~~text
(CRM,     C-001) -> U1001
(BILLING, 00042) -> U1001
(SUPPORT, X-7)   -> đang chờ xác minh
~~~

Từ đây:

- Hai mã nguồn đã xác minh đầu tiên có thể liên kết về **canonical customer `U1001`**.
- Mã Support `X-7` **chưa được phép tự ghép** với U1001 nếu còn chờ xác minh.
- Nếu cột `country_code` của CRM là `VN` nhưng Billing ghi `US`, sự khác biệt cần được kiểm tra theo **cùng định nghĩa thuộc tính** và thời gian hiệu lực.
- Không được kết luận dữ liệu bị **trùng khách hàng** chỉ vì một khách có hai mã trong **hai hệ thống**. Đây có thể là quan hệ nhiều mã nguồn → một đối tượng chuẩn hoàn toàn hợp lệ.

Câu hỏi quan trọng không phải “hai chuỗi có giống nhau không?”, mà là **“hai hệ thống có đang nói về đúng cùng một thực thể, tại đúng thời điểm, theo cùng ngữ nghĩa hay không?”**

## 2. Những khái niệm nền tảng về định danh

| Thuật ngữ | Định nghĩa | Ví dụ | Rủi ro nếu nhầm |
|---|---|---|---|
| **Source ID** | Mã do một hệ thống tự quản lý | `CRM/C-001` | Dùng `C-001` như mã toàn cầu gây đụng ID |
| **Namespace** | Phạm vi mà mã có nghĩa và được bảo đảm duy nhất | `CRM`, `BILLING` | Cùng chuỗi ở hai nguồn bị ghép nhầm |
| **Natural/business key** | Thuộc tính nghiệp vụ dùng nhận diện đối tượng trong phạm vi quy định | Số chứng từ trong từng chi nhánh và năm | Khóa không ổn định hoặc không thật sự duy nhất |
| **Canonical ID** | ID được quản lý chung, đại diện một đối tượng đã phân giải danh tính | `U1001` | Ánh xạ nhầm hai đối tượng thành một |
| **Surrogate key** | Khóa kỹ thuật tạo trong kho dữ liệu, không nhất thiết phản ánh danh tính ngoài đời | `customer_sk = 98712` | Đồng nhất surrogate của hai bảng/phiên bản sai |
| **Alias/crosswalk** | Quan hệ có bằng chứng giữa source ID và canonical ID | `(BILLING,00042) -> U1001` | Thiếu mapping, mapping mơ hồ hoặc hết hiệu lực |
| **Grain** | Đơn vị một hàng đại diện | Một hàng/khách hàng hiện hành; một hàng/sự kiện | Báo trùng giả khi bảng lưu lịch sử |
| **Identity resolution** | Quy trình xác định các mã có cùng đối tượng hay không | Xác minh CRM và Billing cùng pháp nhân | Ghép dựa duy nhất vào tên hoặc email |
| **Attribute representation** | Cách diễn đạt một thuộc tính của đối tượng | `VN` và `Vietnam`; tên viết tắt | Coi khác định dạng là khác giá trị hoặc ngược lại |

### 2.1. Source ID chỉ có ý nghĩa trong namespace của nó

Giả sử hai nguồn cùng có `customer_id = '123'`:

~~~text
(CRM, 123)      -> Công ty Sao Mai
(BILLING, 123)  -> Công ty Ánh Dương
~~~

Không có căn cứ để ghép hai khách hàng này. Một khóa ghép tối thiểu trong bảng liên nguồn thường là **`(source_system, source_customer_id)`**; tùy hợp đồng còn cần tenant, legal entity, vùng, ngày hoặc loại đối tượng.

**Không tự thêm ngày hay tenant vào khóa để che các lỗi trùng thực sự.** Khóa phải xuất phát từ hợp đồng định danh của nguồn.

### 2.2. ID chuẩn không đồng nghĩa ID mãi mãi không đổi

Một canonical ID có thể được giữ ổn định lâu dài, nhưng thực tế có các sự kiện:

- **Merge:** phát hiện hai hồ sơ thực chất cùng một pháp nhân; quy trình hợp nhất có thể chuyển alias về một canonical ID.
- **Split:** phát hiện một hồ sơ đã gộp nhầm hai đối tượng; phải tách và sửa lịch sử ảnh hưởng.
- **Rekey:** hệ thống nguồn đổi cách cấp mã, nhưng danh tính đối tượng có thể không đổi.
- **Reuse:** một nguồn tái sử dụng mã sau khi xóa đối tượng; lúc này khóa source ID **không đủ nếu thiếu thời gian/phiên bản**.
- **SCD type 2:** kho dữ liệu lưu nhiều phiên bản thuộc tính của cùng đối tượng; không thể xem mọi hàng cùng canonical ID là trùng sai.

Vì vậy nên lưu **thời gian hiệu lực**, phiên bản mapping, lý do thay đổi và hồ sơ phê duyệt thay vì chỉ giữ một bảng alias tĩnh.

## 3. Nhất quán khác gì với các chiều chất lượng khác?

| Chiều | Câu hỏi chính | Ví dụ |
|---|---|---|
| **Đầy đủ** | Có đủ mã hoặc bản ghi cần có không? | `source_customer_id` NULL; sự kiện nguồn không có ở đích |
| **Hợp lệ** | Mã có theo miền/định dạng/quy ước đã công bố không? | CRM ID phải theo mẫu `C-[0-9]{3}` |
| **Chính xác** | Danh tính hoặc thuộc tính có đúng thực tế không? | Mapping CRM → pháp nhân được chứng minh bằng hồ sơ xác minh |
| **Nhất quán** | Các hệ thống và biểu diễn có tuân quan hệ đã cam kết không? | Billing ID ánh xạ đúng canonical ID; cùng `country_code` theo định nghĩa |
| **Duy nhất** | Có xuất hiện hơn một bản ghi khi grain chỉ cho phép một không? | Hai hàng hiện hành có cùng `(source, source_id)` |
| **Kịp thời** | Mapping/cập nhật có đến và có hiệu lực đúng hạn không? | Mã mới chưa được đồng bộ trong 10 phút |

Ví dụ một `source_customer_id` có dạng `C-001` hợp lệ về cú pháp, nhưng lại được ánh xạ đến **sai pháp nhân**. Đây là lỗi **accuracy** của mapping, đồng thời có thể gây **consistency mismatch** khi ghép dữ liệu. Không nên khẳng định mapping đúng chỉ vì định dạng mã hợp lệ.

Ngược lại, hai bản ghi có cùng `canonical_customer_id` có thể là hai sự kiện độc lập hoặc hai alias hợp lệ, **không phải lỗi uniqueness** nếu grain không yêu cầu chỉ một hàng/canonical ID.

**Hai hệ thống có thể nhất quán nhưng cùng sai.** Nếu cả CRM và Billing lấy địa chỉ sai từ một nguồn chung, phép so sánh giữa hai hệ thống sẽ khớp nhưng accuracy đối với địa chỉ thực tế vẫn không đạt.

## 4. Sáu lớp kiểm soát nhất quán về định danh và biểu diễn

Một giải pháp đủ tin cậy nên kiểm tra nhiều lớp:

1. **Có mã và namespace:** phân biệt NULL, chuỗi rỗng, placeholder, mã hết hiệu lực.
2. **Hợp đồng biểu diễn:** kiểu, ký tự, độ dài, dấu phân tách, chữ hoa/thường và số 0 đầu.
3. **Ánh xạ định danh:** source ID thuộc về canonical ID nào, có được phê duyệt không?
4. **Hiệu lực và tính đơn trị:** tại một thời điểm có đúng một mapping hợp lệ hay có nhiều mapping xung đột?
5. **Tham chiếu và thuộc tính:** canonical ID có tồn tại; các thuộc tính cùng ngữ nghĩa có khớp không?
6. **Vòng đời và đồng bộ:** đổi mã, merge, split và cập nhật có được phản ánh đúng phiên bản/cutoff không?

~~~mermaid
flowchart LR
    A["Sự kiện/hồ sơ nguồn"] --> B["Kiểm tra source ID & namespace"]
    B --> C["Kiểm tra format/kiểu và placeholder"]
    C --> D["Tìm alias mapping theo thời gian hiệu lực"]
    D --> E{"0, 1 hay >1 mapping VERIFIED?"}
    E -->|"0"| F["UNKNOWN / chờ xác minh"]
    E -->|">1"| G["AMBIGUOUS: kiểm tra crosswalk"]
    E -->|"1"| H["Xác minh canonical ID & thuộc tính"]
    H --> I["PASS / FAIL / UNKNOWN"]
    F --> J["Giám sát, đối soát, sửa có version"]
    G --> J
    I --> J
~~~

### 4.1. Quy tắc áp dụng và trạng thái UNKNOWN

Một quy tắc so sánh `customer_country_code` với danh mục chuẩn chỉ có nghĩa khi:

- Đã xác định **đúng khách hàng canonical**.
- Hai trường mô tả **cùng loại quốc gia**, ví dụ *quốc gia đăng ký pháp nhân*, không phải một bên là *quốc gia giao hàng*.
- Các giá trị thuộc **cùng thời điểm hiệu lực**.
- Danh mục chuẩn đáng tin và đã sẵn sàng.

Nếu mapping chưa xác minh, kết quả so thuộc tính nên là **UNKNOWN**, không phải PASS và cũng không tự coi country khác là FAIL của **đúng khách hàng** khi chưa biết có cùng khách hàng hay không.

Có thể dùng bốn trạng thái:

| Trạng thái | Ý nghĩa | Hành động điển hình |
|---|---|---|
| **PASS** | Đã chứng minh mapping và thuộc tính đáp ứng quy tắc | Công bố theo chính sách |
| **FAIL** | Có bằng chứng vi phạm trên đối tượng đã xác định | Điều tra, sửa/quarantine theo rủi ro |
| **UNKNOWN** | Chưa có mapping đáng tin hoặc chưa có dữ liệu tham chiếu | Chờ xác minh, đo tồn đọng, hard gate nếu CDE |
| **NOT_APPLICABLE** | Đối tượng đã xác minh nằm ngoài điều kiện áp dụng | Báo riêng, không tính là PASS |

**Kết quả bằng chứng** và **quyết định vận hành** nên tách ra. Ví dụ dữ liệu có `UNKNOWN` nhưng phục vụ quyết toán có thể bị **HOLD_PUBLISH**, dù chưa thể kết luận là sai.

## 5. Chuẩn hóa biểu diễn: giống nhau đến mức nào là hợp lý?

### 5.1. Các biến thể phổ biến

| Trường | Biểu diễn A | Biểu diễn B | Có thể coi tương đương? |
|---|---|---|---|
| Mã nguồn | `C-001` | `c-001` | **Chỉ khi** contract nguồn nói mã không phân biệt hoa/thường |
| Mã có số 0 đầu | `00042` | `42` | **Không tự coi như nhau** |
| Mã có khoảng trắng | `C-001` | ` C-001 ` | Có thể chuẩn hóa nếu khoảng trắng đầu/cuối không có nghĩa |
| Unicode | Chữ có dấu dạng dựng sẵn | Ký tự + dấu kết hợp | Có thể chuẩn hóa NFC cho văn bản khi chính sách cho phép |
| Tên pháp nhân | `Công ty Sao Mai` | `CTY SAO MAI` | Có thể là cùng tên, nhưng **không chứng minh cùng pháp nhân** |
| Quốc gia | `VN` | `Viet Nam` | Có thể mapping theo danh mục quốc gia được quản lý |
| Ngày giờ | `2026-12-09T10:00:00+07:00` | `2026-12-09T03:00:00Z` | **Cùng instant** nếu parse đúng |

Đặc biệt, **ID là chuỗi định danh chứ không mặc định là số học**. Ép `'00042'` thành integer `42` có thể xóa thông tin và ghép sai. Mã khách hàng không phải đối tượng cộng, trừ hoặc làm tròn.

### 5.2. Chuẩn hóa an toàn phải theo từng trường

Có thể dùng một **hàm canonicalization** riêng cho từng namespace, với phiên bản và điều kiện đầu vào rõ ràng:

~~~text
raw_source_id       : " C-001 "
source              : CRM
normalization_rule  : CRM-ID-v2
normalized_source_id: "C-001"
normalization_notes : only ASCII outer whitespace trimmed by contract
~~~

Không áp dụng cùng hàm đó cho Billing nếu Billing cho phép khoảng trắng trong mã. Không tự loại dấu gạch nối, mọi số 0 đầu hoặc dấu tiếng Việt để khớp nhiều đối tượng hơn.

**Hai bước cần tách:**

1. **Canonicalization của cách biểu diễn:** biến đổi có quy tắc, bảo toàn ngữ nghĩa theo hợp đồng.
2. **Identity resolution:** quyết định hai source ID có cùng đối tượng hay không dựa trên bằng chứng.

Chuẩn hóa tên về chữ hoa và bỏ khoảng trắng **không đủ để xác nhận danh tính**. Phép fuzzy matching hoặc similarity chỉ nên tạo **ứng viên xác minh**, với điểm tin cậy, nguồn chứng cứ và quy trình duyệt.

### 5.3. Unicode, locale và dữ liệu đa ngôn ngữ

Tên người/tổ chức có thể chứa dấu, dấu cách Unicode, ký tự có hình dạng giống nhau, biểu diễn NFC/NFD hoặc quy tắc chữ hoa thường phụ thuộc ngôn ngữ. Cần:

- Chọn **Unicode normalization form** có chủ đích cho trường tên; không tự áp dụng cho ID nguồn nếu contract yêu cầu phân biệt byte/ký tự.
- Không suy hai tên giống nhau là một đối tượng vì có thể nhiều khách trùng tên.
- Không xóa dấu hay chuyển chữ thường bằng locale mặc định rồi dùng kết quả làm **khóa danh tính duy nhất**.
- Lưu giá trị gốc và phiên bản biến đổi để phát hiện trường hợp normalization làm nhiều mã khác nhau **va chạm**.

## 6. Thiết kế bảng ánh xạ canonical ID có thời gian hiệu lực

Giả sử hệ thống quản lý một bảng **crosswalk** từ `(source_system, source_customer_id)` sang `canonical_customer_id`.

| source_system | source_customer_id | canonical_customer_id | valid_from | valid_to | mapping_status |
|---|---|---|---|---|---|
| CRM | C-001 | U1001 | 01/01/2026 | — | VERIFIED |
| BILLING | 00042 | U1001 | 01/01/2026 | — | VERIFIED |
| CRM | C-002 | U1002 | 01/01/2026 | — | VERIFIED |
| BILLING | 00043 | U1002 | 01/01/2026 | — | VERIFIED |
| SUPPORT | X-7 | U1001 | 01/01/2026 | — | DRAFT |

Ở đây **DRAFT không có quyền giải quyết danh tính**. Một hệ thống có thể lưu bản nháp mapping để phân tích, nhưng chỉ dùng trạng thái **VERIFIED/APPROVED** làm chứng cứ trong quy tắc bắt buộc.

### 6.1. Quy tắc khoảng hiệu lực

Ví dụ dùng khoảng **[valid_from, valid_to)**:

- `valid_from <= event_at`.
- `event_at < valid_to` nếu có `valid_to`.
- `valid_to IS NULL` nghĩa là **chưa có thời điểm kết thúc**.
- `valid_to > valid_from` với mọi mapping có giới hạn cuối.

Một alias có thể có nhiều hàng **không chồng lấn** qua thời gian nếu đối tượng được tái định danh theo quy trình. Nhưng không được có **hai mapping VERIFIED cùng có hiệu lực** cho một alias tại một thời điểm nếu hợp đồng yêu cầu ánh xạ đơn trị.

### 6.2. Vì sao không join bằng mapping hiện hành cho mọi sự kiện lịch sử?

Nếu `C-001` từng gắn U1001, sau quá trình sửa danh tính được đổi sang U1003 vào ngày 01/10, một sự kiện ngày 01/09 không nhất thiết được diễn giải bằng mapping hiện tại. Tùy chính sách:

- **Quan điểm theo hiệu lực nghiệp vụ:** đối chiếu mapping tại `event_at`.
- **Quan điểm tại lúc hệ thống biết thông tin:** đối chiếu mapping tại `recorded_at` hoặc một phiên bản snapshot.
- **Quan điểm tái diễn giải lịch sử:** quyết định hợp nhất/tách danh tính có thể hồi tố, cần lưu bản kết quả cũ và version mới.

Đối với kiểm toán sâu, có thể cần **bitemporal modeling** gồm **valid time** và **system/recorded time**. Chỉ có `valid_from`/`valid_to` chưa đủ khôi phục “hệ thống biết điều gì tại thời điểm T” nếu mapping bị cập nhật không lưu lịch sử thao tác.

### 6.3. Merge và split cần đánh giá tác động

Khi U1001 và U1003 được gộp, tổng số khách hàng phân biệt có thể giảm dù không mất sự kiện. Khi tách một canonical ID gộp nhầm, số khách có thể tăng. Các chỉ số:

- `COUNT(DISTINCT canonical_customer_id)` theo kỳ.
- Số đơn/giao dịch theo canonical customer.
- Doanh thu hoặc rủi ro theo khách.

đều có thể thay đổi chỉ vì **mapping được sửa**, không phải vì đơn hàng mới. Do đó phải ghi **mapping version, affected IDs và những phân vùng báo cáo cần tính lại**, đặc biệt với dữ liệu tài chính và thông tin nhạy cảm.

## 7. Ví dụ xuyên suốt: hai nguồn, một danh mục chuẩn

Danh mục chuẩn có hai khách hàng:

| canonical_customer_id | legal_name | country_code (quốc gia đăng ký) |
|---|---|---|
| U1001 | Công ty Sao Mai | VN |
| U1002 | Công ty Trúc | VN |

Với bảng alias ở mục 6 và bảy sự kiện:

| event_id | Nguồn / source_customer_id | country_code nguồn | Kết quả mong đợi |
|---|---|---|---|
| E1 | CRM / C-001 | VN | PASS, xác minh U1001 |
| E2 | BILLING / 00042 | VN | PASS, xác minh U1001 |
| E3 | CRM / C-002 | VN | PASS, xác minh U1002 |
| E4 | BILLING / 00043 | US | **FAIL_COUNTRY_MISMATCH** với U1002 |
| E5 | BILLING / 999 | VN | **UNKNOWN_MAPPING_MISSING** |
| E6 | SUPPORT / X-7 | VN | **UNKNOWN_MAPPING_NOT_VERIFIED** |
| E7 | CRM / c-001 | VN | **UNKNOWN_MAPPING_MISSING** nếu CRM phân biệt hoa/thường |

Giả định hai bên đều đo **quốc gia đăng ký pháp nhân** tại cùng thời điểm. Nếu một bên đo quốc gia gửi hàng và bên kia đo quốc gia pháp nhân, `VN` so với `US` **chưa phải lỗi nhất quán**; đó là hai thuộc tính khác nghĩa cần được đặt tên/định nghĩa lại.

### 7.1. Các kết luận không được suy ra

- E1 và E2 cùng U1001 **không có nghĩa là trùng sự kiện**: `event_id` khác, `source_system` khác.
- E5 chưa có mapping **không chứng minh** khách hàng đó không tồn tại trong thực tế.
- E6 có tên giống U1001 **không cho phép** sử dụng mapping DRAFT làm VERIFIED.
- E7 có `c-001` không được tự ghép `C-001` nếu namespace CRM phân biệt hoa/thường.
- E4 là bất nhất thuộc tính với danh mục **theo giả định cùng ngữ nghĩa**; để biết nguồn nào phản ánh đúng thực tế, cần **kiểm tra accuracy** với hồ sơ pháp nhân có thẩm quyền.

### 7.2. Các tỷ lệ trên tập ví dụ

Tổng **7 sự kiện**, trong đó:

- **4** sự kiện có đúng một mapping VERIFIED (`E1..E4`).
- **3** sự kiện chưa thể phân giải danh tính ở trạng thái được chấp nhận (`E5,E6,E7`).
- Trong 4 sự kiện phân giải được, **3 PASS** so thuộc tính và **1 FAIL**.

Tỷ lệ theo các mẫu số khác nhau:

\[
\text{Identity resolution coverage}
=\frac{4}{7}\approx57{,}14\%.
\]

\[
\text{Attribute pass among evaluated}
=\frac{3}{4}=75\%.
\]

\[
\text{Conservative verified-and-consistent}
=\frac{3}{7}\approx42{,}86\%.
\]

Ba tỷ lệ trả lời **ba câu hỏi khác nhau**. Công bố riêng **PASS, FAIL, UNKNOWN** và số mapping chưa kiểm chứng để không khiến 75% bị hiểu nhầm là “75% tất cả sự kiện đã đáng tin”.

## 8. PostgreSQL: tạo bộ dữ liệu thử nghiệm

Ví dụ dưới đây dùng **PostgreSQL** và các bảng tạm để người học thực hành độc lập. Trong môi trường thật, cần quyền truy cập phù hợp, ràng buộc dữ liệu chuẩn và lịch sử mapping được quản trị.

~~~sql
CREATE TEMP TABLE canonical_customer_registry (
    canonical_customer_id TEXT PRIMARY KEY,
    legal_name TEXT NOT NULL,
    country_code TEXT NOT NULL
);

CREATE TEMP TABLE customer_alias_map (
    alias_id BIGINT PRIMARY KEY,
    source_system TEXT NOT NULL,
    source_customer_id TEXT NOT NULL,
    canonical_customer_id TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    mapping_status TEXT NOT NULL,
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);

CREATE TEMP TABLE source_customer_events (
    event_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    source_customer_id TEXT,
    event_at TIMESTAMPTZ NOT NULL,
    customer_country_code TEXT,
    display_name TEXT
);

INSERT INTO canonical_customer_registry VALUES
    ('U1001', 'Công ty Sao Mai', 'VN'),
    ('U1002', 'Công ty Trúc', 'VN');

INSERT INTO customer_alias_map VALUES
    (1, 'CRM',     'C-001', 'U1001',
        '2026-01-01 00:00:00+07', NULL, 'VERIFIED'),
    (2, 'BILLING', '00042', 'U1001',
        '2026-01-01 00:00:00+07', NULL, 'VERIFIED'),
    (3, 'CRM',     'C-002', 'U1002',
        '2026-01-01 00:00:00+07', NULL, 'VERIFIED'),
    (4, 'BILLING', '00043', 'U1002',
        '2026-01-01 00:00:00+07', NULL, 'VERIFIED'),
    (5, 'SUPPORT', 'X-7',   'U1001',
        '2026-01-01 00:00:00+07', NULL, 'DRAFT');

INSERT INTO source_customer_events VALUES
    ('E1', 'CRM',     'C-001',
        '2026-12-09 09:00:00+07', 'VN', 'Công ty Sao Mai'),
    ('E2', 'BILLING', '00042',
        '2026-12-09 09:01:00+07', 'VN', 'CTY SAO MAI'),
    ('E3', 'CRM',     'C-002',
        '2026-12-09 09:02:00+07', 'VN', 'Công ty Trúc'),
    ('E4', 'BILLING', '00043',
        '2026-12-09 09:03:00+07', 'US', 'Công ty Trúc'),
    ('E5', 'BILLING', '999',
        '2026-12-09 09:04:00+07', 'VN', 'Khách chưa xác minh'),
    ('E6', 'SUPPORT', 'X-7',
        '2026-12-09 09:05:00+07', 'VN', 'Sao Mai Co.'),
    ('E7', 'CRM',     'c-001',
        '2026-12-09 09:06:00+07', 'VN', 'Công ty Sao Mai');
~~~

Trong các ví dụ, thời gian chuẩn là `timestamptz` và sự kiện thuộc cùng ngày nghiệp vụ theo `Asia/Ho_Chi_Minh`. Không dùng `event_at::date` theo timezone mặc định của server nếu cần chính xác ngày nghiệp vụ.

**Bảng tạm không có foreign key trong minh họa** để có thể kiểm tra trường hợp mồ côi. Trong sản xuất, nên kết hợp ràng buộc khóa và cơ chế kiểm tra consistency; lưu ý FK không tự ngăn các khoảng thời gian hiệu lực chồng nhau.

## 9. PostgreSQL: kiểm tra tính toàn vẹn của bảng crosswalk

Trước khi join dữ liệu nguồn, phải kiểm tra chính bảng ánh xạ. Nếu crosswalk sai, toàn bộ chỉ số so thuộc tính sẽ sai.

### 9.1. Thiếu khóa, sai trạng thái và thời gian

~~~sql
SELECT
    COUNT(*) AS total_alias_rows,
    COUNT(*) FILTER (
        WHERE BTRIM(source_system) = ''
           OR BTRIM(source_customer_id) = ''
           OR BTRIM(canonical_customer_id) = ''
    ) AS blank_key_rows,
    COUNT(*) FILTER (
        WHERE mapping_status NOT IN ('VERIFIED','DRAFT','REJECTED')
    ) AS invalid_status_rows,
    COUNT(*) FILTER (
        WHERE valid_to IS NOT NULL AND valid_to <= valid_from
    ) AS invalid_period_rows
FROM customer_alias_map;
~~~

Trong bộ dữ liệu đã tạo, các cột lỗi dự kiến là **0**. Bảng có `NOT NULL` và `CHECK` để ngăn một phần lỗi, nhưng các hệ thống tích hợp vẫn cần đo tỷ lệ lỗi dữ liệu nguồn thô trước khi nhập vào bảng chuẩn.

### 9.2. Một alias có hai mapping VERIFIED chồng hiệu lực

~~~sql
SELECT
    a.source_system,
    a.source_customer_id,
    a.alias_id AS first_mapping_id,
    b.alias_id AS second_mapping_id,
    a.canonical_customer_id AS first_canonical,
    b.canonical_customer_id AS second_canonical
FROM customer_alias_map AS a
JOIN customer_alias_map AS b
  ON b.source_system = a.source_system
 AND b.source_customer_id = a.source_customer_id
 AND b.alias_id > a.alias_id
 AND a.mapping_status = 'VERIFIED'
 AND b.mapping_status = 'VERIFIED'
 AND a.valid_from < COALESCE(
       b.valid_to, 'infinity'::timestamptz)
 AND b.valid_from < COALESCE(
       a.valid_to, 'infinity'::timestamptz)
ORDER BY a.source_system, a.source_customer_id;
~~~

Đây là phép phát hiện **mọi cặp khoảng thời gian giao nhau** theo quy ước **[from,to)**, kể cả khi hai mapping trỏ về cùng một canonical ID. Kết quả dự kiến với ví dụ là **không có dòng**.

Vì sao kiểm tra cả khi hai mapping trỏ cùng một ID? Vì nhiều mapping VERIFIED đang cùng hiệu lực cho một alias vẫn có thể khiến join **nhân bản ghi** và làm các chỉ số sai. Cần quản lý phiên bản không chồng lấn hoặc định nghĩa rõ cách ưu tiên nếu hợp đồng khác.

Trong hệ thống có lượng ghi lớn, nên dùng ràng buộc chống overlap phù hợp, giao dịch cập nhật nguyên tử và bảo vệ cạnh tranh ghi; chỉ kiểm tra truy vấn định kỳ **không tự ngăn race condition**.

### 9.3. Canonical ID mồ côi

~~~sql
SELECT
    m.alias_id,
    m.source_system,
    m.source_customer_id,
    m.canonical_customer_id
FROM customer_alias_map AS m
LEFT JOIN canonical_customer_registry AS c
    ON c.canonical_customer_id = m.canonical_customer_id
WHERE m.mapping_status = 'VERIFIED'
  AND c.canonical_customer_id IS NULL
ORDER BY m.alias_id;
~~~

Kết quả dự kiến: **không có dòng**. Một mapping VERIFIED trỏ tới canonical ID không có trong registry là lỗi **referential consistency**, không được coi là PASS vì vẫn có string ID.

Nếu danh mục chuẩn đang nạp chậm và chưa final, kết quả kiểm tra có thể **tạm thời UNKNOWN** trong khoảng đồng bộ được công nhận; sau hạn, không còn đầy đủ bằng chứng để công bố dữ liệu phục vụ nghiệp vụ trọng yếu.

### 9.4. Không coi nhiều alias về cùng canonical là trùng sai

~~~sql
SELECT
    canonical_customer_id,
    COUNT(*) AS verified_alias_rows,
    COUNT(DISTINCT source_system) AS source_count
FROM customer_alias_map
WHERE mapping_status = 'VERIFIED'
GROUP BY canonical_customer_id
ORDER BY canonical_customer_id;
~~~

Với U1001 và U1002, mỗi canonical có **hai alias VERIFIED ở hai nguồn**. Đây là **quan hệ mong đợi**, không phải lỗi uniqueness. Nếu quy tắc là một khách hàng chỉ có **một hàng hiện hành** trong `canonical_customer_registry`, phải kiểm tra ở chính bảng registry theo grain đó.

## 10. PostgreSQL: đối chiếu sự kiện nguồn với danh tính chuẩn

Truy vấn phải giữ cả sự kiện **không có mapping**, và không làm một sự kiện có nhiều mapping hợp lệ thành nhiều hàng rồi vô tình tăng tỷ lệ PASS.

### 10.1. Gán mapping theo event time, tránh join fan-out

~~~sql
WITH scoped AS (
    SELECT *
    FROM source_customer_events
    WHERE event_at >= TIMESTAMPTZ '2026-12-09 00:00:00+07'
      AND event_at <  TIMESTAMPTZ '2026-12-10 00:00:00+07'
),
mapping_checks AS (
    SELECT
        e.event_id,
        e.source_system,
        e.source_customer_id,
        e.event_at,
        e.customer_country_code,
        COUNT(m.alias_id) FILTER (
            WHERE m.mapping_status = 'VERIFIED'
        ) AS verified_mapping_count,
        COUNT(m.alias_id) FILTER (
            WHERE m.mapping_status <> 'VERIFIED'
        ) AS unverified_mapping_count,
        MIN(m.canonical_customer_id) FILTER (
            WHERE m.mapping_status = 'VERIFIED'
        ) AS resolved_canonical_id
    FROM scoped AS e
    LEFT JOIN customer_alias_map AS m
      ON m.source_system = e.source_system
     AND m.source_customer_id = e.source_customer_id
     AND e.event_at >= m.valid_from
     AND (m.valid_to IS NULL OR e.event_at < m.valid_to)
    GROUP BY e.event_id, e.source_system,
             e.source_customer_id, e.event_at,
             e.customer_country_code
),
evaluated AS (
    SELECT
        x.*,
        c.country_code AS canonical_country_code,
        CASE
          WHEN x.source_customer_id IS NULL
            OR BTRIM(x.source_customer_id) = ''
            THEN 'UNKNOWN_SOURCE_ID_MISSING'
          WHEN x.verified_mapping_count > 1
            THEN 'UNKNOWN_MAPPING_AMBIGUOUS'
          WHEN x.verified_mapping_count = 0
           AND x.unverified_mapping_count > 0
            THEN 'UNKNOWN_MAPPING_NOT_VERIFIED'
          WHEN x.verified_mapping_count = 0
            THEN 'UNKNOWN_MAPPING_MISSING'
          WHEN c.canonical_customer_id IS NULL
            THEN 'FAIL_CANONICAL_REFERENCE_MISSING'
          WHEN x.customer_country_code IS NULL
            OR BTRIM(x.customer_country_code) = ''
            THEN 'UNKNOWN_COUNTRY_MISSING'
          WHEN x.customer_country_code
                 IS DISTINCT FROM c.country_code
            THEN 'FAIL_COUNTRY_MISMATCH'
          ELSE 'PASS'
        END AS result_code
    FROM mapping_checks AS x
    LEFT JOIN canonical_customer_registry AS c
      ON c.canonical_customer_id = x.resolved_canonical_id
)
SELECT
    event_id, source_system, source_customer_id,
    resolved_canonical_id, customer_country_code,
    canonical_country_code, verified_mapping_count,
    result_code
FROM evaluated
ORDER BY event_id;
~~~

**Kết quả mong đợi:**

| ID | canonical ID tìm được | result_code |
|---|---|---|
| E1 | U1001 | PASS |
| E2 | U1001 | PASS |
| E3 | U1002 | PASS |
| E4 | U1002 | FAIL_COUNTRY_MISMATCH |
| E5 | NULL | UNKNOWN_MAPPING_MISSING |
| E6 | NULL | UNKNOWN_MAPPING_NOT_VERIFIED |
| E7 | NULL | UNKNOWN_MAPPING_MISSING |

Cách thiết kế có chủ đích:

- `LEFT JOIN` từ sự kiện giúp E5–E7 **không bị biến mất** khỏi mẫu số.
- `COUNT(...)` tính số mapping **VERIFIED** còn hiệu lực; nếu có hai mapping, trạng thái là **AMBIGUOUS**, không tự chọn một ID. `MIN(canonical_customer_id)` chỉ được sử dụng như một giá trị đại diện để tra registry **khi số mapping VERIFIED bằng đúng 1**; trường hợp nhiều mapping được phân loại trước khi so country, không được coi kết quả MIN là identity đã giải quyết.
- Mapping DRAFT chỉ cho biết có ứng viên, **không chứng minh** hai ID cùng khách hàng.
- E7 dùng chữ thường `c-001`; so khớp chuỗi chính xác theo contract CRM nên không tự ghép `C-001`.
- `country_code` được so chỉ sau khi canonical ID đã được xác minh; nếu thiếu một phía, cần trạng thái UNKNOWN tương ứng chứ không mặc định country sai.
- Một danh mục canonical có giá trị country sai vẫn có thể khiến phép so PASS giả. **Accuracy** của country cần bằng chứng nghiệp vụ độc lập.

### 10.2. Tỷ lệ consistency và khả năng phân giải danh tính

Dùng nguyên các CTE `scoped`, `mapping_checks`, `evaluated` ở mục 10.1, rồi thay `SELECT` cuối bằng:

~~~sql
SELECT
    COUNT(*) AS event_rows,
    COUNT(*) FILTER (
        WHERE verified_mapping_count = 1
    ) AS identity_resolved_events,
    COUNT(*) FILTER (
        WHERE result_code = 'PASS'
    ) AS passed_events,
    COUNT(*) FILTER (
        WHERE result_code LIKE 'FAIL%'
    ) AS failed_events,
    COUNT(*) FILTER (
        WHERE result_code LIKE 'UNKNOWN%'
    ) AS unknown_events,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE verified_mapping_count = 1
        ) / NULLIF(COUNT(*), 0), 2
    ) AS identity_resolution_coverage_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE result_code = 'PASS'
        ) / NULLIF(COUNT(*) FILTER (
            WHERE result_code = 'PASS'
               OR result_code LIKE 'FAIL%'
        ), 0), 2
    ) AS pass_among_evaluated_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE result_code = 'PASS'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS conservative_verified_and_consistent_pct
FROM evaluated;
~~~

Kết quả mẫu:

~~~text
event_rows                               = 7
identity_resolved_events                 = 4
passed_events                            = 3
failed_events                            = 1
unknown_events                           = 3
identity_resolution_coverage_pct         = 57.14
pass_among_evaluated_pct                 = 75.00
conservative_verified_and_consistent_pct = 42.86
~~~

Lưu ý: `identity_resolved_events` đếm sự kiện có đúng một mapping VERIFIED, **kể cả khi canonical reference bị mồ côi**. Với một SLI mạnh hơn là **identity usable/resolved**, hãy yêu cầu cả canonical ID tồn tại; có thể thêm cờ `canonical_reference_present` vào CTE để tính. Trong bộ dữ liệu ví dụ không có tham chiếu mồ côi, nên hai khái niệm cho cùng kết quả.

**Không gọi 75% là tỷ lệ chất lượng của toàn bộ dữ liệu.** 75% dùng mẫu số **chỉ bốn sự kiện đã phân xử được**. Ba sự kiện UNKNOWN cần hiện diện trong dashboard và có thời hạn xử lý.

### 10.3. Giám sát theo nguồn và nhóm

Dùng cùng CTE `evaluated`, thay phần `SELECT`:

~~~sql
SELECT
    source_system,
    COUNT(*) AS total_events,
    COUNT(*) FILTER (
        WHERE result_code = 'PASS'
    ) AS passed,
    COUNT(*) FILTER (
        WHERE result_code LIKE 'FAIL%'
    ) AS failed,
    COUNT(*) FILTER (
        WHERE result_code LIKE 'UNKNOWN%'
    ) AS unknown,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE result_code = 'PASS'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS conservative_pass_pct
FROM evaluated
GROUP BY source_system
ORDER BY source_system;
~~~

Từ dữ liệu ví dụ: CRM có E1, E3 PASS, E7 UNKNOWN; Billing có E2 PASS, E4 FAIL, E5 UNKNOWN; Support chỉ có E6 UNKNOWN. Chỉ nên so tỷ lệ giữa các nguồn khi biết **thể tích, tuổi mapping, trạng thái onboard và mức rủi ro**. Một nguồn mới có tất cả mapping chờ duyệt cần được quản lý riêng, không tự động bị loại khỏi mẫu số của SLO đã cam kết.

### 10.4. Trích danh sách ngoại lệ để sửa có kiểm soát

Dùng `evaluated`:

~~~sql
SELECT
    event_id, source_system, source_customer_id, event_at,
    resolved_canonical_id, customer_country_code,
    canonical_country_code, result_code
FROM evaluated
WHERE result_code <> 'PASS'
ORDER BY source_system, event_id;
~~~

Trong pipeline sản xuất, xuất **khóa truy vết** và reason code theo quyền truy cập; tránh đẩy tên, địa chỉ, giấy tờ tùy thân hoặc số điện thoại của khách hàng vào log cảnh báo công khai.

## 11. Kiểm tra nhất quán tên, địa chỉ và thuộc tính liên quan

Identity resolution và consistency của thuộc tính là hai bước có quan hệ nhưng không đồng nhất.

### 11.1. So tên sau khi đã xác định đúng đối tượng

Với cùng canonical ID:

~~~text
CRM    : "Công ty Sao Mai"
Billing: "CTY SAO MAI"
Registry: "Công ty Sao Mai"
~~~

Có thể thấy tên khác cách biểu diễn, nhưng chưa thể kết luận **trái thực tế**. Cần làm rõ:

- Một trường là **tên pháp lý**, trường khác là **tên hiển thị** hay tên viết tắt?
- Có danh mục viết tắt được duyệt không?
- Có cần bảo toàn dấu, viết hoa hoặc hậu tố pháp lý không?
- Hai bản ghi có cùng **ngày hiệu lực** không?

Nếu quy tắc là “hai hệ thống phải có cùng **mã quốc gia ISO**” thì `VN` và `Viet Nam` cần qua mapping danh mục. Nếu quy tắc là “hai hệ thống phải có cùng **tên pháp lý đã xác minh**”, chỉ so chuỗi sau khi bỏ dấu có thể tạo **false positive** hoặc **false negative**.

### 11.2. Danh mục tham chiếu phải có phiên bản

Ví dụ `country_code`:

~~~text
reference_type: REGISTERED_COUNTRY
reference_version: 2026-v1
code: VN
display_name_vi: Việt Nam
display_name_en: Viet Nam
effective_from: ...
effective_to: ...
~~~

Không so trực tiếp `display_name_vi` với `display_name_en` để kết luận consistency. Hai chuỗi là **hai cách hiển thị** của cùng mã trong danh mục. Khi công bố chỉ số, lưu version để tái lập cách ánh xạ.

### 11.3. Những đặc điểm không nên dùng làm khóa danh tính duy nhất

- Tên, số điện thoại, email hoặc địa chỉ **có thể thay đổi**, chia sẻ hoặc được nhập sai.
- Một khách hàng có thể có nhiều số điện thoại/email; nhiều người có thể dùng chung số tổng đài.
- Số định danh pháp lý có thể nhạy cảm, chỉ khả dụng với quyền phù hợp; cũng có thể bị trùng hoặc giả trong dữ liệu kém chất lượng.
- Các thuật toán similarity cho ra **điểm tin cậy**, không tự động biến ứng viên thành canonical ID đã xác minh.

**Thiết kế bảo vệ dữ liệu cá nhân:** dùng ID được cấp và quy trình đối chiếu được ủy quyền; giới hạn quyền đọc, mã hóa hoặc token hóa khi phù hợp; không xuất thông tin nhận dạng nhạy cảm vào ví dụ log lỗi hay bảng điều khiển mở.

## 12. Java 17: đánh giá mapping và thuộc tính có hiệu lực

Đoạn mã sau minh họa một **bộ đánh giá quy tắc theo sự kiện**. Nó không tự đoán danh tính từ tên. Mỗi alias phải có đúng một mapping VERIFIED tại thời điểm event; chỉ sau đó mới so country với registry.

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class IdentityConsistency {
    enum Status { PASS, FAIL, UNKNOWN }

    record AliasKey(String source, String sourceId) {
        AliasKey {
            if (source == null || source.isBlank()
                    || sourceId == null || sourceId.isBlank()) {
                throw new IllegalArgumentException("Missing alias key");
            }
        }
    }

    record Mapping(
            AliasKey key,
            String canonicalId,
            Instant validFrom,
            Instant validTo,
            boolean verified
    ) {
        Mapping {
            Objects.requireNonNull(key, "key");
            Objects.requireNonNull(canonicalId, "canonicalId");
            Objects.requireNonNull(validFrom, "validFrom");
            if (validTo != null && !validTo.isAfter(validFrom)) {
                throw new IllegalArgumentException(
                        "validTo must be after validFrom");
            }
        }

        boolean activeAt(Instant when) {
            return !when.isBefore(validFrom)
                && (validTo == null || when.isBefore(validTo));
        }
    }

    record Event(
            String eventId,
            String source,
            String sourceId,
            Instant eventAt,
            String registeredCountry
    ) {}

    record Check(
            Status status,
            String reasonCode,
            String canonicalId
    ) {}

    static Check evaluate(
            Event event,
            List<Mapping> mappings,
            Map<String, String> canonicalCountries
    ) {
        Objects.requireNonNull(event, "event");
        Objects.requireNonNull(event.eventAt(), "eventAt");

        if (event.source() == null || event.source().isBlank()
                || event.sourceId() == null
                || event.sourceId().isBlank()) {
            return new Check(
                    Status.UNKNOWN, "MISSING_SOURCE_ID", null);
        }

        AliasKey key = new AliasKey(
                event.source(), event.sourceId());

        List<Mapping> active = mappings.stream()
                .filter(m -> m.key().equals(key))
                .filter(m -> m.activeAt(event.eventAt()))
                .toList();

        List<Mapping> verified = active.stream()
                .filter(Mapping::verified)
                .toList();

        if (verified.size() > 1) {
            return new Check(
                    Status.UNKNOWN, "AMBIGUOUS_MAPPING", null);
        }
        if (verified.isEmpty()) {
            String reason = active.isEmpty()
                    ? "MISSING_MAPPING" : "MAPPING_NOT_VERIFIED";
            return new Check(Status.UNKNOWN, reason, null);
        }

        String canonicalId = verified.get(0).canonicalId();
        if (!canonicalCountries.containsKey(canonicalId)) {
            return new Check(Status.FAIL,
                    "CANONICAL_REFERENCE_MISSING", canonicalId);
        }
        if (event.registeredCountry() == null
                || event.registeredCountry().isBlank()) {
            return new Check(Status.UNKNOWN,
                    "COUNTRY_MISSING", canonicalId);
        }
        if (!event.registeredCountry().equals(
                canonicalCountries.get(canonicalId))) {
            return new Check(Status.FAIL,
                    "COUNTRY_MISMATCH", canonicalId);
        }
        return new Check(Status.PASS, "CONSISTENT", canonicalId);
    }

    public static void main(String[] args) {
        Instant start = Instant.parse("2025-12-31T17:00:00Z");
        Instant eventTime = Instant.parse("2026-12-09T02:00:00Z");

        List<Mapping> mappings = List.of(
            new Mapping(new AliasKey("CRM", "C-001"),
                    "U1001", start, null, true),
            new Mapping(new AliasKey("BILLING", "00042"),
                    "U1001", start, null, true),
            new Mapping(new AliasKey("BILLING", "00043"),
                    "U1002", start, null, true),
            new Mapping(new AliasKey("SUPPORT", "X-7"),
                    "U1001", start, null, false)
        );
        Map<String, String> countries = Map.of(
                "U1001", "VN", "U1002", "VN");

        List<Event> events = List.of(
            new Event("E1", "CRM", "C-001",
                    eventTime, "VN"),
            new Event("E4", "BILLING", "00043",
                    eventTime, "US"),
            new Event("E5", "BILLING", "999",
                    eventTime, "VN"),
            new Event("E6", "SUPPORT", "X-7",
                    eventTime, "VN"),
            new Event("E7", "CRM", "c-001",
                    eventTime, "VN")
        );
        for (Event event : events) {
            System.out.println(event.eventId() + " => "
                    + evaluate(event, mappings, countries));
        }
    }
}
~~~

**Kết quả mong đợi theo sự kiện:**

~~~text
E1 => PASS, CONSISTENT, U1001
E4 => FAIL, COUNTRY_MISMATCH, U1002
E5 => UNKNOWN, MISSING_MAPPING
E6 => UNKNOWN, MAPPING_NOT_VERIFIED
E7 => UNKNOWN, MISSING_MAPPING
~~~

Đây là kết quả **diễn giải các trường của record `Check`**; cách in thực tế của Java record sẽ có dạng `Check[status=..., reasonCode=..., canonicalId=...]`.

**Những giới hạn cần nêu rõ:**

- Code quét tuyến tính danh sách mapping, phù hợp bài học nhỏ; hệ thống lớn nên tạo index theo `AliasKey`, version và khoảng hiệu lực.
- Phép so ID **phân biệt hoa/thường và giữ số 0 đầu**; nếu contract quy định một quy tắc chuẩn hóa khác, hãy xây bước chuẩn hóa riêng có phiên bản và kiểm thử.
- Nếu nhiều mapping VERIFIED có hiệu lực, kết quả so country là UNKNOWN; đồng thời đây là **FAIL ở quy tắc chất lượng crosswalk** cần ghi nhận riêng.
- Code giả định `canonicalCountries` đáng tin tại event time; ứng dụng thực phải dùng danh mục **có thời gian hiệu lực**, không dùng thuộc tính hiện tại cho sự kiện lịch sử.
- Không thể chứng minh cùng thực thể bằng việc hai tên giống nhau; cần bằng chứng identity resolution.
- Mỗi kết quả sản xuất cần `rule_id`, `mapping_version`, `event_id`, `observed_at`, `severity`, `evidence_ref` và disposition để truy vết.

## 13. Những bẫy khi đo và chuẩn hóa nhất quán

### 13.1. Ghép ID bằng tên và email thay vì mapping đã duyệt

Hai người có cùng tên hoặc dùng chung email hỗ trợ có thể bị gộp thành một customer. Nếu tự merge, số khách phân biệt, doanh thu và quyền truy cập dữ liệu có thể sai. Dùng similarity **để gợi ý xác minh**, không tự coi đó là bằng chứng đủ tin cậy.

### 13.2. Ép mã nguồn về số

Mã `00042` thành `42` làm mất số 0 đầu. Nếu nguồn coi hai chuỗi là khác nhau, bạn vừa tạo **collision**. Phải giữ ID ở dạng chuỗi và áp dụng chuẩn hóa đúng contract.

### 13.3. Chỉ kiểm tra `COUNT(DISTINCT canonical_id)`

Hai nguồn có cùng canonical ID là bình thường; việc cùng ID không chỉ ra **bản ghi trùng sai**. Để kiểm tra uniqueness phải xác định grain: mỗi source ID hiện hành có một mapping, mỗi canonical có một hàng trạng thái hiện hành, hay mỗi event ID xuất hiện một lần?

### 13.4. Dùng `INNER JOIN` và kết luận dữ liệu nhất quán 100%

Nếu chỉ join các sự kiện có mapping VERIFIED, ba sự kiện E5/E6/E7 sẽ **biến mất**, và tỷ lệ PASS trên phần còn lại không phản ánh khả năng xác minh của toàn pipeline. Luôn báo **mapping coverage, UNKNOWN, FAIL** song song.

### 13.5. Join crosswalk có khoảng hiệu lực chồng nhau

Một sự kiện khớp hai mapping VERIFIED sẽ tạo **hai dòng** khi join trực tiếp. Nếu sau đó `COUNT(*)` hoặc `SUM(amount)`, bạn có thể làm phình số sự kiện và tổng tiền. Kiểm tra overlap trước, hoặc tổng hợp số mapping theo event để báo `AMBIGUOUS_MAPPING`.

### 13.6. Dùng thuộc tính chuẩn hiện tại để kết luận dữ liệu quá khứ sai

Một khách hàng từng đăng ký ở quốc gia A rồi chuyển sang B. Nếu danh mục hiện tại chỉ có B, so sự kiện lịch sử với B có thể tạo **mismatch giả**. Cần nguồn thuộc tính **theo thời điểm hiệu lực** và quy tắc xử lý thay đổi.

### 13.7. Coi khác chữ hoa/thường là lỗi mọi nguồn

Một nguồn có thể định nghĩa ID case-sensitive, nguồn khác không. Áp dụng `UPPER()` cho mọi khóa mà không có contract có thể **gộp hai đối tượng khác nhau**.

### 13.8. Nhầm độ mới của mapping với tính nhất quán

Mapping chưa cập nhật trong 10 phút có thể chưa đủ điều kiện để kiểm tra thuộc tính. Vấn đề là **kịp thời của đồng bộ**, cần SLA về thời gian cập nhật và đánh giá tiếp khi quá hạn, không tự gán một mapping ứng viên chưa duyệt là PASS để xóa cảnh báo.

### 13.9. Thay NULL bằng mã đối tượng “UNKNOWN” dùng chung

Nếu mọi bản ghi thiếu khách hàng đều được gắn `canonical_customer_id = 'UNKNOWN'`, hệ thống có thể gom **hàng nghìn đối tượng khác nhau** thành một thực thể giả. Có thể dùng một nhãn **chưa phân giải** để hiển thị nhóm, nhưng không được dùng nó làm canonical ID chứng minh cùng người/khách.

### 13.10. Tự sửa mapping mà không theo dõi báo cáo đã công bố

Sửa crosswalk có thể ảnh hưởng **các phép join và số liệu lịch sử**, đặc biệt việc chia doanh thu cho khách hàng hoặc thực hiện kiểm tra quyền truy cập. Cần tính lại các partition liên quan, giữ snapshot và báo phiên bản sửa.

## 14. Thiết kế metric, SLO và cảnh báo

Một danh mục metric tối thiểu nên có:

| Metric | Cách hiểu | Gợi ý phân nhóm |
|---|---|---|
| `expected_source_ids` | Số ID nguồn kỳ vọng từ manifest/registry | Ngày, hệ thống, tenant |
| `resolved_source_ids` | Số ID có đúng một mapping VERIFIED hợp lệ tại thời điểm đo | Nguồn, tuổi mapping, phiên bản |
| `identity_resolution_coverage` | `resolved / expected` theo khóa logic | Source × ngày × nhóm |
| `unverified_mapping_count` | Số mapping còn DRAFT/chờ duyệt | Owner, tuổi tồn đọng |
| `ambiguous_mapping_count` | Số source ID có nhiều mapping VERIFIED chồng nhau | Source, khoảng hiệu lực |
| `missing_canonical_reference_count` | Mapping VERIFIED trỏ tới ID chuẩn không tồn tại | Mapping version |
| `attribute_consistency_pass_rate` | PASS/(PASS+FAIL) trong các đối tượng đã phân xử được | Thuộc tính, nguồn, ngày hiệu lực |
| `unknown_attribute_count` | Thiếu nguồn chuẩn, thuộc tính hoặc chưa phân giải ID | Mã lý do |
| `source_id_format_failures` | Số ID vi phạm định dạng/namespace | Source, phiên bản parser |
| `merge_split_reconciliation_changes` | Số đối tượng/chỉ số bị sửa khi merge/split | Kỳ, owner, version |
| `mapping_update_latency` | Thời gian cập nhật mapping từ khi nguồn đổi mã | Hệ thống nguồn, batch |
| `unmapped_event_age_p95` | Tuổi của sự kiện chưa có mapping được duyệt | Source, severity |

### 14.1. Ví dụ SLO và hard gate

Có thể đặt SLO minh họa:

> Trong cửa sổ 30 ngày, **ít nhất 99,9% ID nguồn đủ điều kiện** phải có đúng **một mapping VERIFIED** tới canonical customer tồn tại, trước cutoff 15 phút sau khi nhận sự kiện.

SLO này cần làm rõ:

- Thời điểm tính là `event_at`, `ingested_at` hay `mapping_approved_at`.
- Mẫu số đến từ **danh sách ID nguồn kỳ vọng**, không chỉ ID mapping thành công.
- Cách xử lý ID bị hủy, test data, mapping mới tạo và nguồn chưa gửi manifest.
- Trạng thái `PROVISIONAL / FINAL / CORRECTED`, thời hạn đồng bộ và owner.
- Phép đo là **identity coverage**, không tự đại diện cho **accuracy của hồ sơ**.

Với nghiệp vụ tài chính hoặc dữ liệu cá nhân nhạy cảm, có thể thêm **hard gate**: không công bố hoặc không thực hiện một hành động theo canonical ID nếu identity chưa được xác minh, bất kể SLO tổng thể còn đang đạt.

### 14.2. Cảnh báo theo nguyên nhân thay vì một tỷ lệ tổng

- **Mapping bị mất:** ID mới không có alias sau khi nguồn đổi schema.
- **Mapping mơ hồ:** cùng alias có hai canonical ID còn hiệu lực.
- **Chỉ số giảm theo một source:** connector bị đổi namespace, có thể làm phần lớn ID trở thành UNKNOWN.
- **Tỷ lệ khác biệt country tăng:** thay đổi định nghĩa hoặc ETL mapping mã quốc gia.
- **Đột biến merge/split:** thay đổi identity resolution có thể tác động lịch sử báo cáo.
- **SLO trượt chỉ ở nguồn nhỏ:** toàn cục vẫn đạt vì nguồn lớn áp đảo; cần guardrail theo nhóm trọng yếu.

Một nguồn có **0 bản ghi** trong kỳ chưa chắc đạt 100% consistency. Nếu nguồn được kỳ vọng hoạt động mà không có manifest/heartbeat, hãy đánh dấu trạng thái **UNKNOWN_SOURCE_NOT_READY**; nếu thực sự không có đối tượng đủ điều kiện, tỷ lệ có mẫu số 0 là **NO_DATA**.

## 15. Vận hành: xử lý sự cố nhất quán theo đúng trách nhiệm

### 15.1. Quy trình điều tra

1. **Xác minh phạm vi:** nguồn nào, namespace nào, khách hàng thuộc loại đối tượng gì, cửa sổ thời gian nào và snapshot nào.
2. **Kiểm tra đầu vào:** source ID NULL/rỗng, format sai, bản ghi bị loại, số 0 đầu, case và khả năng đổi schema.
3. **Kiểm tra mapping:** tồn tại, trạng thái VERIFIED, hiệu lực ở event time, overlap và canonical reference.
4. **Kiểm tra thuộc tính cùng ngữ nghĩa:** country đăng ký với country đăng ký, địa chỉ pháp lý với địa chỉ pháp lý, cùng kỳ hiệu lực.
5. **Đánh giá nguồn bằng chứng:** hồ sơ master, quy trình phê duyệt mapping, sự kiện merge/split và lịch sử cập nhật.
6. **Khoanh vùng downstream:** báo cáo khách hàng, số lượng đối tượng, giao dịch, quyền truy cập và partition có thể bị ảnh hưởng.
7. **Xử lý theo rủi ro:** cách ly hoặc giữ công bố, yêu cầu chủ sở hữu phê duyệt mapping, sửa đúng nguồn; không tự gộp khách từ tên.
8. **Nạp lại và xác minh:** tính lại các khóa bị ảnh hưởng, kiểm tra uniqueness/coverage/timeliness, lưu version trước/sau và đóng sự cố có bằng chứng.

### 15.2. Mẫu kết quả quy tắc có truy vết

~~~text
rule_id: DQ-CONSISTENCY-ID-01
rule_version: 2
source_system: BILLING
source_customer_id: 00043
event_id: E4
event_at: 2026-12-09T09:03:00+07:00
mapping_version: 2026-12-09-v1
canonical_customer_id: U1002
attribute_name: REGISTERED_COUNTRY
source_value: US
canonical_value: VN
evaluation_result: FAIL
reason_code: COUNTRY_MISMATCH
observed_at: 2026-12-10T02:00:00+07:00
severity: HIGH
disposition: HOLD_PUBLISH
owner: Customer Master Data Owner
~~~

Các giá trị và mức độ nghiêm trọng ở trên là **minh họa**. Trong hệ thống thực, lưu tham chiếu tới hồ sơ thay vì đưa dữ liệu nhạy cảm vào log không được bảo vệ.

### 15.3. Không để sửa consistency làm giảm chất lượng chiều khác

- **Đổi mã:** không được làm mất khóa nguồn và khiến sự kiện không ghép được (completeness).
- **Ghép alias:** không được gộp nhầm nhiều khách khác nhau (accuracy, uniqueness).
- **Cách ly:** bản ghi chưa xác minh không được biến mất khỏi mẫu số coverage.
- **Nạp bù:** tránh phát lại tạo bản ghi sự kiện trùng.
- **Chờ mapping:** theo dõi tuổi tồn đọng và SLA đồng bộ (timeliness).
- **Điều chỉnh thuộc tính:** phải dùng nguồn có thẩm quyền, không sửa chỉ vì hai bản ghi phải “trông giống nhau”.

## 16. Bài tập thực hành

### Tình huống A — Phân giải danh tính và so thuộc tính

Sử dụng 7 sự kiện và crosswalk ở mục 7.

**Câu hỏi:**

1. E1 và E2 có phải hai sự kiện trùng chỉ vì cùng U1001 không?
2. E4 có kết quả gì khi so quốc gia đăng ký với U1002?
3. E5 và E7 có cùng lý do UNKNOWN không? Có được chuẩn hóa `c-001` thành `C-001` để tự PASS không?
4. Tại sao E6 không được dùng mapping DRAFT dù tên hiển thị giống Sao Mai?
5. Tính tỷ lệ có một mapping VERIFIED, tỷ lệ PASS trên đã đánh giá được và PASS bảo thủ trên toàn bộ sự kiện.
6. Nếu tên Billing là `CTY SAO MAI` và CRM là `Công ty Sao Mai`, có đủ để chứng minh accuracy của mapping không?

**Đáp án:**

1. **Không.** Hai event ID khác nhau, cùng đại diện một canonical customer; đây là điều được phép bởi grain sự kiện.
2. **FAIL_COUNTRY_MISMATCH** theo quy tắc cùng nghĩa `registered_country`, vì Billing `US` khác canonical `VN`.
3. Cả hai đều **UNKNOWN_MAPPING_MISSING** trong chính dữ liệu mẫu, nhưng cần điều tra khác nhau: E5 chưa có alias; E7 khác case với alias đã có. **Không tự đổi case** khi contract CRM chưa cho phép.
4. Mapping DRAFT là ứng viên, chưa có phê duyệt và bằng chứng đủ tin cậy.
5. Verified mapping coverage **4/7 ≈ 57,14%**; PASS trong đánh giá được **3/4 = 75%**; PASS bảo thủ **3/7 ≈ 42,86%**.
6. **Không.** Tên gần giống chỉ là dấu hiệu ứng viên; mapping cần bằng chứng định danh có thẩm quyền.

### Tình huống B — Trùng thời gian hiệu lực

Cho mapping của cùng alias `(CRM,C-009)`:

~~~text
A: -> U2001, valid_from = 2026-01-01, valid_to = 2026-10-01
B: -> U2002, valid_from = 2026-09-15, valid_to = NULL
~~~

Cả hai mapping đều VERIFIED.

**Câu hỏi:**

1. Sự kiện ngày 01/09/2026 có bao nhiêu mapping hợp lệ?
2. Sự kiện ngày 20/09/2026 có bao nhiêu mapping hợp lệ?
3. Sự kiện ngày 01/10/2026 thuộc mapping nào theo khoảng nửa mở?
4. Nếu join trực tiếp bảng giao dịch với crosswalk vào ngày 20/09, điều gì có thể xảy ra khi tổng hợp `SUM(amount)`?
5. Cách xử lý nào phù hợp trước khi công bố?

**Đáp án:**

1. Ngày 01/09 chỉ mapping **A** có hiệu lực.
2. Ngày 20/09 có **hai** mapping VERIFIED cùng hiệu lực → **AMBIGUOUS**.
3. Ngày 01/10 mapping A đã hết hiệu lực (biên cuối loại trừ), chỉ mapping **B** còn hiệu lực.
4. Sự kiện có thể bị nhân thành hai hàng, khiến tổng tiền/số lượng tăng giả.
5. Chặn việc dùng mapping mơ hồ, điều tra lý do rekey/merge/split, yêu cầu owner sửa khoảng hiệu lực có version, đối soát lại downstream.

### Tình huống C — Tính chỉ số trong pipeline

Trong một kỳ, manifest có 10.000 source ID đủ điều kiện. Tại cutoff:

~~~text
Đúng một mapping VERIFIED tới canonical tồn tại : 9.850
Mapping VERIFIED chồng lấn                    :    20
Chưa có mapping                              :   100
Mapping DRAFT chưa xác minh                  :    30
Tổng                                        : 10.000
~~~

Trong 9.850 ID phân giải được, kiểm tra quốc gia đăng ký có 9.800 PASS, 30 FAIL, 20 UNKNOWN vì thiếu thuộc tính.

**Yêu cầu:**

1. Identity resolution coverage là bao nhiêu?
2. Attribute pass among evaluated là bao nhiêu?
3. Tỷ lệ PASS đã xác minh cả ID và thuộc tính trên **toàn bộ ID nguồn** là bao nhiêu?
4. Có được báo SLO đạt chỉ vì attribute pass among evaluated cao không?
5. Nếu canonical registry chưa final, có thể kết luận chính thức 9.850 ID đã phân giải đúng không?

**Đáp án:**

- Identity resolution coverage = **9.850/10.000 = 98,5%**.
- Attribute pass among evaluated = **9.800/(9.800+30) ≈ 99,69%**.
- PASS đã xác minh toàn bộ = **9.800/10.000 = 98%**.
- **Không.** Có 150 ID chưa phân giải và 20 ID đã phân giải nhưng thiếu thuộc tính; phải báo các nhóm UNKNOWN/AMBIGUOUS và điều kiện SLO.
- Nếu nguồn chuẩn chưa final, trạng thái nên là **PROVISIONAL / UNKNOWN**, cần xác minh snapshot/danh mục và mapping version trước khi công bố.

### Tình huống D — Chuẩn hóa và nghiệp vụ

Một hệ thống nguồn có hai ID **`00042`** và **`42`**, hai khách khác nhau. Một ETL tự ép hai ID về integer.

**Câu hỏi:** vấn đề thuộc chiều nào và hành động khắc phục là gì?

**Đáp án:** đây là **biến đổi làm mất tính phân biệt của khóa**, có thể tạo lỗi identity/consistency, uniqueness và accuracy ở downstream. Phải giữ source ID dạng chuỗi, khôi phục dữ liệu gốc, kiểm tra số bản ghi bị nhập nhằng, sửa phép chuyển đổi có hợp đồng, đối soát lại mapping và báo cáo có phiên bản. Không có quyền suy hai source ID giống nhau chỉ vì cùng giá trị số học.

## 17. Checklist triển khai

- [ ] Đã xác định **grain, namespace, khóa nguồn và canonical ID** rõ ràng cho từng loại đối tượng.
- [ ] Không so mã khác namespace bằng string equality nếu chưa có bằng chứng mapping.
- [ ] Có **crosswalk VERIFIED**, owner, bằng chứng phê duyệt và chính sách xử lý mapping DRAFT.
- [ ] Có **valid_from/valid_to**, version và kế hoạch xử lý merge, split, rekey, reuse.
- [ ] Kiểm tra **một alias không có nhiều mapping VERIFIED chồng hiệu lực** nếu contract yêu cầu đơn trị.
- [ ] Kiểm tra **canonical reference tồn tại**, không chỉ chuỗi canonical ID khác NULL.
- [ ] Chuẩn hóa mã **theo nguồn**, không tự xóa số 0 đầu, dấu gạch nối hoặc đổi case.
- [ ] Nếu xử lý Unicode/locale, có quy ước và giữ dữ liệu gốc để truy vết.
- [ ] Không dùng fuzzy name/email matching làm bằng chứng định danh duy nhất.
- [ ] Các thuộc tính được so theo **cùng ý nghĩa, cùng thời điểm hiệu lực và danh mục tham chiếu cùng version**.
- [ ] Đếm đủ **PASS, FAIL, UNKNOWN, NOT_APPLICABLE**, mapping coverage và mẫu số nguồn.
- [ ] Không để `INNER JOIN` loại ID chưa có mapping rồi báo PASS giả.
- [ ] Các phép join đã kiểm tra **cardinality và fan-out** trước khi tính số lượng/tổng tiền.
- [ ] Có SLO/cảnh báo theo **nguồn, ngày, nhóm trọng yếu, tuổi mapping và mức ảnh hưởng**.
- [ ] Có quy trình **sửa nguồn, cập nhật mapping có phê duyệt, nạp bù idempotent và tính lại chỉ số lịch sử**.
- [ ] Không nhầm **consistency với accuracy/uniqueness/completeness/timeliness**.
- [ ] Lưu kết quả kiểm tra có **rule version, mapping version, cutoff và evidence reference**, tuân thủ quyền riêng tư.

## Ghi nhớ

- **Mã định danh có ngữ nghĩa theo namespace và grain**; hai mã khác nhau có thể chỉ cùng đối tượng, hai mã giống nhau ở hai nguồn có thể chỉ hai đối tượng khác nhau.
- **Canonical ID và crosswalk đã xác minh** giúp nhất quán giữa các hệ thống, nhưng phải quản lý thời gian hiệu lực, version và những thay đổi merge/split/rekey.
- **Chuẩn hóa cách biểu diễn không đồng nghĩa xác minh danh tính**: không tự bỏ số 0 đầu, đổi case hoặc ghép dựa vào tên để làm đẹp tỷ lệ.
- Khi kiểm tra thuộc tính, phải bảo đảm **cùng đối tượng, cùng ngữ nghĩa và cùng thời điểm**; mapping thiếu/mơ hồ dẫn tới UNKNOWN, còn vi phạm có bằng chứng mới là FAIL.
- SQL và Java hỗ trợ kiểm tra, đối soát, giám sát; một hệ thống DATA_QUALITY đáng tin còn cần **nguồn chuẩn, ownership, trạng thái kết quả rõ ràng, khả năng tái lập và quy trình sửa có truy vết**.
