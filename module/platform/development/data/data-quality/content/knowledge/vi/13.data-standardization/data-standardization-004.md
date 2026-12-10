# Chuẩn hóa chữ hoa, chữ thường và quy tắc theo ngôn ngữ

## Mục tiêu học tập

Trong chương **Chuẩn hóa dữ liệu** của module **DATA_QUALITY**, việc chuyển chữ hoa thành chữ thường thường được xem là một thao tác đơn giản. Nhưng áp dụng cùng một phép chuyển cho mọi trường dữ liệu có thể **làm sai tên riêng, tạo khóa trùng giả, bỏ mất dấu tiếng Việt hoặc ghép nhầm hai định danh vốn khác nhau**. Đặc biệt, chữ hoa/chữ thường còn phụ thuộc **Unicode, ngôn ngữ, quy tắc so khớp và mục đích sử dụng dữ liệu**.

Một khách hàng xuất hiện trong hai nguồn dưới dạng **NGUYỄN   THỊ LAN** và **Nguyễn Thị Lan** có thể cần được đối chiếu bằng một **khóa so sánh** thống nhất. Nhưng nếu hệ thống tự động biến tên hiển thị thành **Nguyen Thi Lan**, nó đã làm mất dấu, thay đổi cách biểu diễn tên và có thể nhập nhầm với một người khác. Với tiếng Thổ Nhĩ Kỳ, chữ **I** và **İ** còn có quy tắc chuyển thành chữ thường khác tiếng Anh.

Bài này gắn với nhiệm vụ **DATA_QUALITY**: đánh giá dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, sử dụng **data profiling**, quy tắc và chỉ số, kiểm soát lỗi nhập liệu và chuyển đổi, xử lý bản ghi lỗi, giám sát pipeline và thực hành **SQL/Java**.

Sau bài học, người học có thể:

1. Phân biệt **giá trị thô**, **cách hiển thị được chấp nhận**, **khóa chuẩn hóa để so khớp** và **mã định danh chuẩn tắc**.
2. Chọn chính sách chữ hoa/chữ thường thích hợp theo **loại trường**, **ngôn ngữ**, **locale** và **hợp đồng nghiệp vụ**.
3. Phân biệt **Unicode NFC/NFD**, **chuyển chữ hoa/thường**, **case folding**, **so sánh theo collation** và **xóa dấu**.
4. Xử lý đúng các ca tiếng Việt và một số ca quốc tế, đặc biệt tiếng Thổ Nhĩ Kỳ có **I/İ/ı/i**.
5. Thiết kế quy trình chuẩn hóa **không làm mất bản gốc, có thể thử lại không đổi kết quả và có thể kiểm toán**.
6. Viết **PostgreSQL** để profiling, chuẩn hóa mã ASCII theo hợp đồng và phát hiện nguy cơ trùng/không khớp.
7. Viết **Java 17** để tạo khóa so khớp theo ngôn ngữ, giữ Unicode NFC và phân loại bản ghi cần kiểm tra thủ công.
8. Đo hiệu quả chuẩn hóa bằng P/F/UNKNOWN, theo dõi drift, collision và kiểm soát phiên bản quy tắc.

> **Nguyên tắc trung tâm:** Không có một quy tắc “lowercase tất cả” đúng cho mọi hệ thống. Phải biết **trường này là tên hiển thị, văn bản tự do, danh mục, mã nghiệp vụ hay định danh phân biệt hoa/thường** trước khi quyết định phép biến đổi.

## 1. Chuẩn hóa chữ hoa/chữ thường thực sự giải quyết bài toán gì?

Dữ liệu từ web, ứng dụng, CRM và đối tác thường khác nhau về cách viết:

| Biểu diễn A | Biểu diễn B | Có thể coi tương đương chỉ vì khác hoa/thường? |
|---|---|---|
| NGUYỄN THỊ LAN | Nguyễn Thị Lan | Có thể tạo cùng **khóa so sánh theo tiếng Việt**; vẫn giữ tên hiển thị đã xác minh |
| TRẦN VĂN MINH | Trần Văn Minh | Có thể tạo cùng khóa so sánh, nếu cùng hồ sơ và ngữ nghĩa |
| Đinh Thị Kim | Dinh Thi Kim | **Không tự động**: còn khác chữ Đ/D và dấu, không chỉ khác hoa/thường |
| IŞIK | ışık | Có thể trùng khi dùng quy tắc **tr-TR** |
| IŞIK | işik | Không nên coi như trùng theo cùng quy tắc tiếng Thổ Nhĩ Kỳ |
| VIP | vip | Tùy trường: nhãn phân loại có thể chuẩn hóa, nhưng tên thương hiệu/định danh có thể cần nguyên dạng |
| vn-001 | VN-001 | Có thể tương đương nếu hợp đồng mã quy định **không phân biệt hoa/thường** |
| TokenAbC | tokenabc | **Không** nếu token xác thực phân biệt hoa/thường |

Mục tiêu không phải khiến mọi chuỗi trông giống nhau, mà là khiến **những chuỗi được phép xem là tương đương** có cách so sánh nhất quán **không tạo thêm sự tương đương sai**.

### 1.1. Bốn lớp dữ liệu cần tách riêng

1. **raw_value — giá trị gốc:** lưu đúng những gì nguồn gửi, kèm encoding, nguồn, thời gian và khóa.
2. **display_value — giá trị hiển thị:** tên/nhãn đúng theo chuẩn giao tiếp và có thể đã được người dùng hoặc nguồn thẩm quyền duyệt.
3. **comparison_key — khóa tìm kiếm/so khớp:** biểu diễn tạo ra theo quy tắc chuẩn hóa đã version hóa; có thể chuyển case mà không sửa display_value.
4. **canonical_id — mã hoặc định danh chuẩn tắc:** thường phải lấy từ hệ thống quản lý định danh, không được suy chắc chắn chỉ từ việc hai tên giống nhau sau khi lower.

Ví dụ:

~~~text
raw_value      = "  NGUYỄN   THỊ LAN  "
display_value  = "Nguyễn Thị Lan"       (đã được xác minh)
comparison_key = "nguyễn thị lan"       (quy tắc vi-VN, NFC, gộp khoảng trắng)
canonical_id   = "VN-001"               (do hệ thống định danh cấp)
~~~

Không nên thay raw_value bằng comparison_key. Nếu normalization rule thay đổi hoặc có tranh chấp khách hàng, bản gốc và nguồn quyết định sẽ giúp điều tra được sự cố.

### 1.2. Tên riêng không phải một mã máy

- **Mã trạng thái** có tập giá trị hữu hạn, có thể dùng quy tắc UPPER ASCII nếu hợp đồng quy định.
- **Tên người** là dữ liệu có ngữ nghĩa cá nhân, cần giữ dấu và cách viết mong muốn; thuật toán “viết hoa chữ cái đầu mỗi từ” không luôn chính xác.
- **Tên doanh nghiệp, sản phẩm, thương hiệu** có thể có kiểu chữ đặc biệt như iPhone, eBay, McDonald hoặc tên viết tắt; không tự biến thành Iphone, Ebay hay Mcdonald.
- **Nội dung tự do** có thể chứa viết tắt, tên riêng, URL và mã nhúng trong câu; biến toàn bộ sang lower dễ làm mất thông tin.
- **Định danh kỹ thuật** như mật khẩu, mã thông báo, chữ ký số, hash và một số đường dẫn/tên file thường phải so khớp chính xác từng ký tự; chuẩn hóa case có thể gây lỗi hoặc rủi ro bảo mật.

**Không tự suy tính không phân biệt hoa/thường từ hình dạng chữ.** Quy tắc phải được người sở hữu dữ liệu xác nhận theo trường và mục đích.

## 2. Phân biệt những phép biến đổi dễ bị đánh đồng

### 2.1. Chuyển chữ hoa, chữ thường

**Uppercase** và **lowercase** chuyển chữ theo bảng ký tự và quy tắc ngôn ngữ. Trong tiếng Việt, đa số ký tự có cặp hoa/thường tương ứng:

| Chữ hoa | Chữ thường |
|---|---|
| Đ | đ |
| Á | á |
| Ắ | ắ |
| Ệ | ệ |
| Ư | ư |

Điều đó **không đồng nghĩa** hệ thống được phép tự xóa dấu. **Đ/đ** và **D/d** là các chữ khác nhau; **á** và **a** cũng là hai biểu diễn có thể phân biệt nghĩa/tên. Quy tắc **lowercase** không được biến **Đặng** thành **dang**.

### 2.2. Unicode canonical normalization: NFC và NFD

Một ký tự có dấu có thể được lưu theo những chuỗi code point khác nhau:

~~~text
Chữ "é" có thể biểu diễn bằng:
1. U+00E9                      (ký tự dựng sẵn)
2. U+0065 + U+0301            (e + dấu sắc kết hợp)

Hai chuỗi có thể nhìn giống hệt nhau nhưng khác byte.
NFC  = dạng tổ hợp chuẩn (canonical composition).
NFD  = dạng phân rã chuẩn (canonical decomposition).
~~~

**NFC/NFD không phải phép đổi hoa/thường.** NFC giúp chuẩn hóa các chuỗi Unicode tương đương về mặt canonical để so sánh ổn định. Trong tiếng Việt, nơi ký tự có thể chứa nhiều dấu kết hợp, bước này đặc biệt hữu ích.

Các dạng **NFKC/NFKD** còn thực hiện **compatibility normalization**: có thể biến đổi một số ký tự kiểu chữ, dạng tương thích hoặc độ rộng ký tự. Chúng hữu ích cho một số khóa tìm kiếm nhưng **không mặc nhiên bảo toàn biểu diễn hay ý nghĩa nghiệp vụ**. Vì vậy, bài chọn **NFC** làm bước chuẩn hóa cơ sở và không tự động áp NFKC lên mọi tên người hoặc định danh.

### 2.3. Case folding khác lowercasing

**Case folding** là kỹ thuật tạo dạng so sánh không phân biệt chữ hoa/thường theo Unicode. Nó có thể có biến đổi khác việc gọi lowercase thông thường.

Ví dụ tiếng Đức:

- **Straße** có chữ **ß**.
- **STRASSE** có cụm **SS**.
- Một phép **full Unicode case fold** có thể cho cùng khóa **strasse**.
- Nhưng phép lowercase thông thường có thể tạo **straße** và **strasse**, vẫn khác nhau.

Không có cơ sở để mặc định hai chuỗi tương đương trong **mọi** bài toán. Nếu yêu cầu là so tên do người dùng nhập, có thể cần đánh dấu **ứng viên tương đương** và nhờ nguồn đáng tin xác minh. Nếu yêu cầu là so định danh phân biệt case, không được fold.

**Java 17 String.toLowerCase(Locale)** dùng chuyển chữ thường có chọn locale; nó **không thay thế hoàn toàn một triển khai full Unicode case folding**. Nếu ứng dụng cần full case fold, cần một thư viện Unicode phù hợp (ví dụ ICU4J) cùng phiên bản dữ liệu Unicode được quản lý và kiểm thử.

### 2.4. Collation không giống biến đổi dữ liệu

**Collation** là quy tắc **so sánh, sắp xếp** chuỗi theo ngôn ngữ và cấu hình. Một cơ sở dữ liệu có thể chọn collation khiến hai chuỗi được so gần nhau hoặc bằng nhau trong phép so sánh, **mà không thay nội dung gốc**.

Cần tách ba câu hỏi:

1. **Chuỗi đang lưu là gì?** Raw/display value.
2. **Khóa chuẩn hóa được tạo thế nào?** Unicode NFC, khoảng trắng, locale/case conversion, rule version.
3. **Database dùng quy tắc nào để so sánh khóa?** Collation, tính quyết định, version ICU/libc.

Một phép **LOWER** trong SQL phụ thuộc cấu hình locale/collation và **không tự trở thành so sánh ngôn ngữ đầy đủ**. Chọn cùng một quy tắc ở Java và PostgreSQL rồi kiểm thử các ca khó là điều cần thiết nếu cả hai môi trường cùng tạo khóa.

## 3. Quy tắc theo ngôn ngữ: các trường hợp bắt buộc biết

### 3.1. Tiếng Việt: giữ dấu và chữ Đ

Trong tiếng Việt, chuyển chữ hoa/thường phải bảo toàn **dấu thanh và dấu chữ**, trừ khi có một quy tắc tìm kiếm bổ sung được phê duyệt.

| Raw | Khóa lowercase tiếng Việt gợi ý | Điều không được làm mặc định |
|---|---|---|
| NGUYỄN THỊ LAN | nguyễn thị lan | Không đổi thành nguyen thi lan |
| ĐẶNG PHƯƠNG THẢO | đặng phương thảo | Không đổi Đ thành D |
| TRẦN VĂN MINH | trần văn minh | Không tự sửa thành tên không dấu |
| ĐINH THỊ KIM | đinh thị kim | Không coi Dinh Thi Kim đương nhiên cùng người |
| THÀNH PHỐ HỒ CHÍ MINH | thành phố hồ chí minh | Không mặc định dạng lowercase là tên hiển thị chính thức |

**Viết hoa chữ cái đầu mỗi từ (title casing)** có thể phù hợp để tạo gợi ý trình bày, nhưng chưa chắc đúng với tên riêng đa thành phần, tên doanh nghiệp, chữ viết tắt hoặc cách viết được người dùng xác nhận. Nếu một hồ sơ đã có **preferred_display_name**, nên giữ giá trị đó thay vì tái sinh tên hiển thị từ comparison_key.

Tên **Đà Nẵng** và **Da Nang** có thể cùng chỉ một địa danh nhưng đó là bài toán **chuẩn hóa địa danh/alias**, không chỉ là phép chuyển hoa/thường. Cần danh mục địa danh và mã định danh đáng tin, không chỉ xóa dấu.

### 3.2. Tiếng Thổ Nhĩ Kỳ: I, İ, ı, i

Đây là ví dụ kinh điển cho việc **lowercase không phụ thuộc locale có thể sai**.

| Chữ hoa | Chữ thường theo tiếng Thổ Nhĩ Kỳ |
|---|---|
| **I** (Latin capital I) | **ı** (dotless i, U+0131) |
| **İ** (capital I with dot, U+0130) | **i** (dotted i) |

Do đó:

~~~text
Theo tr-TR:
"IŞIK" -> "ışık"

Theo cách chuyển không gắn tr-TR (ví dụ ROOT):
"IŞIK" -> "işik"  (khác ở chữ i có/không dấu chấm)

"IPEK" và "İPEK" không nhất thiết có cùng khóa theo tr-TR.
~~~

Trong tiếng Thổ Nhĩ Kỳ, chữ hoa/thường của **I/İ** không giống cách suy luận từ tiếng Anh. Nếu dữ liệu một người hoặc doanh nghiệp Thổ Nhĩ Kỳ được xử lý bằng một locale ngầm của máy chủ, có thể tạo khóa sai và làm mất khả năng đối soát.

**Không phải cứ country_code = TR thì mọi trường đều dùng tr-TR.** Một trường mã ASCII do tổ chức định nghĩa vẫn có thể dùng quy tắc **Locale.ROOT**; chỉ dùng locale ngôn ngữ cho những trường có ngữ nghĩa ngôn ngữ tương ứng.

### 3.3. Tiếng Hy Lạp và tiếng Đức

- **Tiếng Hy Lạp:** ký tự sigma có các dạng **Σ/σ/ς**; chữ thường có thể phụ thuộc vị trí từ, và case folding có thể xử lý các dạng khác nhau trong so sánh. Đừng tự viết thay thế một ký tự đơn giản rồi nghĩ đã giải quyết Unicode.
- **Tiếng Đức:** **ß**, **ẞ** và **SS** có các quy tắc chuyển/so sánh cần cân nhắc. Không khẳng định mọi từ có ß đều được phép đồng nhất với cách viết SS trong mọi ứng dụng.
- **Tên viết tắt, danh từ riêng, thương hiệu:** cách hiển thị có thể tuân quy ước đặc thù hơn quy tắc locale phổ thông.

Đối với dữ liệu quốc tế, định nghĩa **BCP 47 language tag** (ví dụ **vi-VN**, **tr-TR**, **de-DE**) và **quy tắc cho từng loại trường**. Nếu ngôn ngữ không biết, trả **UNKNOWN_LOCALE** hoặc áp chính sách dự phòng đã được phê duyệt; không mặc nhiên dùng locale mặc định của hệ điều hành.

## 4. Chọn phép chuẩn hóa theo loại trường

| Loại trường | Chính sách thường hợp lý | Điều cần xác minh |
|---|---|---|
| **Customer code ASCII, không phân biệt case** | Bỏ khoảng trắng bao quanh, kiểm tra mẫu, chuyển **UPPER(Locale.ROOT)** | Hợp đồng mã thực sự không phân biệt case và chỉ nhận ASCII |
| **Tên người** | Lưu raw + display được xác minh; tạo khóa NFC, gộp khoảng trắng, lowercase theo locale | Không mất dấu, không tự hợp nhất danh tính từ tên |
| **Tên công ty/sản phẩm** | Giữ cách viết chính thức; so khớp qua danh mục alias/mã chuẩn | Kiểu chữ có thể chứa chữ hoa/thường đặc biệt |
| **Thành phố/địa danh** | Chuẩn hóa qua danh mục code và alias theo ngôn ngữ | Đà Nẵng và Da Nang là vấn đề alias, không chỉ case |
| **Enum/state code** | Mapping tới danh mục mã canonical | Tập giá trị, phiên bản mapping và UNKNOWN |
| **Email** | Domain có quy tắc DNS không phân biệt case; local-part phụ thuộc hợp đồng/nhà cung cấp | Không lowercase toàn bộ địa chỉ mặc định hoặc tự xóa dấu chấm/dấu cộng |
| **Mật khẩu, token, chữ ký** | So sánh chính xác theo hợp đồng, thường không chuẩn hóa case | Biến đổi sẽ thay giá trị bảo mật |
| **Văn bản mô tả** | Giữ nguyên nội dung; tạo chỉ mục tìm kiếm riêng nếu cần | Từ viết tắt, tên riêng, mã nhúng trong câu |
| **Tên file/đường dẫn** | Theo filesystem và nền tảng cụ thể | Một số hệ thống phân biệt case; có hệ thống không |
| **Mã ISO/chuẩn công khai** | Theo biểu diễn canonical của chuẩn tương ứng | Không suy quy tắc từ ví dụ mà chưa kiểm tra chuẩn |

**Quy tắc dữ liệu phải được ghi ở mức trường**, không chỉ ở mức “toàn bảng” hoặc “cả pipeline”.

### 4.1. Hai sản phẩm đầu ra khác nhau

**Trường hiển thị:** giữ tên được xác thực, ví dụ **Nguyễn Thị Lan**. Không dùng kết quả lowercase làm tên chính thức trừ khi người sở hữu sản phẩm xác nhận.

**Trường so khớp:** lưu khóa như **nguyễn thị lan**, có metadata **case_rule_version**, **locale_tag**, **Unicode normalization form** và **source snapshot**. Khóa phục vụ tìm kiếm hoặc phát hiện ứng viên trùng; **không đủ để quyết định hai bản ghi thuộc cùng người**.

## 5. Quy trình chuẩn hóa an toàn và có khả năng truy vết

Một pipeline chuẩn hóa nên tách **kiểm tra**, **biến đổi** và **quyết định chấp nhận**.

~~~mermaid
flowchart TD
    A["Raw + nguồn + locale + field type"] --> B["Kiểm tra encoding/Unicode và dữ liệu thiếu"]
    B --> C["NFC và xử lý khoảng trắng theo contract"]
    C --> D{"Loại trường?"}
    D -->|Mã ASCII| E["Validate pattern + UPPER ROOT"]
    D -->|Tên/ngôn ngữ| F["Case key theo locale"]
    D -->|Case-sensitive| G["Giữ nguyên để so sánh"]
    E --> H["Đối soát mã/danh mục chuẩn"]
    F --> H
    G --> H
    H --> I{"Có tương đương được xác minh?"}
    I -->|Có| J["Ghi canonical key + provenance"]
    I -->|Chưa rõ| K["REVIEW / UNKNOWN, không tự merge"]
    J --> L["Chỉ số + lịch sử rule version"]
    K --> L
~~~

### 5.1. Các bước đề xuất

1. **Xác định loại trường và người sở hữu quy tắc.** Định nghĩa raw, display, comparison key, canonical ID.
2. **Giữ nguyên raw input** trong vùng có quyền truy cập phù hợp. Không tự ghi đè.
3. **Xác minh encoding**, đặc biệt UTF-8, và nhận diện ký tự điều khiển hoặc chuỗi Unicode lỗi. Không bỏ ký tự lạ âm thầm.
4. **Chuẩn hóa Unicode NFC** trên trường được phép; ghi version quy tắc.
5. **Xử lý khoảng trắng có kiểm soát.** Có thể gộp khoảng trắng giữa các từ của tên để so khớp, nhưng không áp dụng cho token, mật khẩu hoặc văn bản có ý nghĩa khoảng trắng.
6. **Chọn locale/ngôn ngữ theo trường**, không dùng mặc định của máy chủ.
7. **Tạo comparison key** theo chính sách đã phê duyệt. Không tự xóa dấu hoặc dùng NFKC nếu chưa được kiểm chứng.
8. **So với nguồn tham chiếu** hoặc mapping/alias đáng tin, phân loại PASS/REVIEW/UNKNOWN/FAIL theo hợp đồng.
9. **Phát hiện collision**: hai raw value khác nhau biến thành cùng khóa; xác minh đó là tương đương mong muốn hay va chạm sai.
10. **Lưu lineage và version**: biết từ raw nào, rule nào, locale nào tạo ra khóa nào.
11. **Theo dõi chất lượng** theo nguồn, ngôn ngữ, phiên bản, số bản ghi được sửa và số phải review.

### 5.2. Bốn tính chất cần kiểm tra

| Tính chất | Ý nghĩa | Phép thử |
|---|---|---|
| **Deterministic** | Cùng input + rule version + locale cho cùng output | Chạy cùng test fixtures ở nhiều môi trường |
| **Idempotent** | Áp dụng chuẩn hóa lại không tiếp tục thay giá trị | f(f(x)) = f(x) |
| **Semantic-preserving** | Không làm mất những khác biệt phải được bảo vệ | Đ và D không bị gộp; token giữ case |
| **Auditable** | Có thể tái hiện và giải thích kết quả | Lưu raw, canonical, rule version, locale, thời gian |

Khi đổi thư viện Unicode hoặc collation/ICU version, một vài khóa có thể thay đổi dù code ứng dụng không đổi. Cần **regression tests** và kế hoạch reindex/rebuild key khi chính sách hoặc phiên bản Unicode thay đổi.

## 6. Bộ dữ liệu thực hành: hai nguồn và hai ngôn ngữ

Giả định các hệ thống **WEB, CRM, APP và PARTNER** gửi thông tin khách hàng. Hợp đồng quy định:

- **Customer code** có mẫu **hai chữ ASCII + dấu gạch nối + ba chữ số**; không phân biệt hoa/thường. Ví dụ **VN-001**.
- **Tên khách hàng** phải giữ **Unicode NFC** và **dấu**.
- Khóa so khớp của tên được tạo bằng **gộp khoảng trắng** và **lowercase theo locale của tên**; không phải khóa xác minh danh tính duy nhất.
- **Danh mục tham chiếu** do chủ dữ liệu phê duyệt, không suy tự động từ raw.
- **Locale ngôn ngữ** của tên trong ví dụ là **vi-VN** hoặc **tr-TR**.
- **Không tự động sửa tên hiển thị** chỉ vì một tên gần giống danh mục.

### 6.1. Mười dòng dữ liệu giả lập

| ID | Nguồn | Ngôn ngữ | Mã thô | Tên thô | Nhận xét |
|---|---|---|---|---|---|
| 1 | WEB | vi-VN | " vn-001 " | "  NGUYỄN   THỊ LAN  " | Khác case và khoảng trắng |
| 2 | CRM | vi-VN | "VN-001" | "Nguyễn Thị Lan" | Khớp cách viết danh mục |
| 3 | APP | vi-VN | "vn-002" | "TRẦN VĂN MINH" | Khác case |
| 4 | CRM | vi-VN | "VN-002" | "Trần Văn Minh" | Khớp danh mục |
| 5 | WEB | vi-VN | "vn-003" | "ĐINH THỊ KIM" | Khác case |
| 6 | APP | vi-VN | "VN-003" | "Dinh Thi Kim" | **Khác dấu/Đ**, không chỉ khác case |
| 7 | PARTNER | tr-TR | "tr-001" | "IŞIK" | Cần luật chữ I theo tiếng Thổ |
| 8 | PARTNER | tr-TR | "TR-001" | "ışık" | Khớp tham chiếu ở tr-TR |
| 9 | APP | vi-VN | "vn-004" | **NULL** | Thiếu tên, không tự điền |
| 10 | WEB | vi-VN | "***" | "ĐẶNG PHƯƠNG THẢO" | **Mã sai quy cách** |

Danh mục xác minh:

| Mã chuẩn | Ngôn ngữ | Tên tham chiếu |
|---|---|---|
| VN-001 | vi-VN | Nguyễn Thị Lan |
| VN-002 | vi-VN | Trần Văn Minh |
| VN-003 | vi-VN | Đinh Thị Kim |
| VN-004 | vi-VN | Huỳnh Minh An |
| TR-001 | tr-TR | ışık |

**Quan trọng:** nhiều dòng cùng mã VN-001 trong các nguồn khác nhau **không mặc nhiên là lỗi trùng**. Grain của bảng raw trong bài là **một bản ghi từ một hệ thống nguồn**. Nếu tạo bảng master một dòng trên mỗi customer code, mới cần quy tắc merge và tính duy nhất riêng.

### 6.2. Kết quả phân loại mong đợi

Bài thực hành dùng năm nhãn ưu tiên:

| Nhãn | Điều kiện |
|---|---|
| **EXACT_REFERENCE** | Chuỗi đã gộp khoảng trắng/NFC giống hệt tên tham chiếu |
| **CASE_VARIANT** | Khác cách viết hoa nhưng **cùng comparison key** theo đúng locale |
| **REVIEW_DIFFERENCE** | Có tên, có tham chiếu, nhưng **khác ngoài phạm vi case normalization** |
| **MISSING_NAME** | Mã hợp lệ nhưng tên NULL hoặc trống |
| **INVALID_CODE** | Mã không tuân thủ quy tắc ASCII đã phê duyệt |

Dự kiến:

~~~text
EXACT_REFERENCE    = 3 dòng: ID 2, 4, 8
CASE_VARIANT       = 4 dòng: ID 1, 3, 5, 7
REVIEW_DIFFERENCE  = 1 dòng: ID 6
MISSING_NAME       = 1 dòng: ID 9
INVALID_CODE       = 1 dòng: ID 10
--------------------------------
Tổng               = 10 dòng
~~~

ID 6 **không được tự động sửa** thành “Đinh Thị Kim” chỉ vì mã giống nhau, trừ khi quy trình đã xác minh mã và tên tham chiếu, và có quyền sửa display value từ nguồn. ID 10 cũng không thể dùng tên để suy đoán mã thuộc khách hàng nào.

## 7. Thực hành PostgreSQL: profiling và chuẩn hóa mã

Các truy vấn sau dành cho **PostgreSQL 15+ với database UTF-8**. Chúng sử dụng bảng tạm và không thay đổi dữ liệu production. Quy tắc **mã ASCII** được thiết kế có kết quả ổn định; phần so khớp **tên Unicode** phải được kiểm thử theo locale/collation thực tế của database.

### 7.1. Tạo bảng raw và bảng tham chiếu

~~~sql
SHOW server_encoding;

CREATE TEMP TABLE raw_customer_names (
    row_id            integer PRIMARY KEY,
    source_system     text NOT NULL,
    locale_tag        text NOT NULL,
    raw_customer_code text,
    raw_full_name     text,
    raw_city          text
);

INSERT INTO raw_customer_names VALUES
(1, 'WEB',     'vi-VN', ' vn-001 ',
 '  NGUYỄN   THỊ LAN  ', 'HỒ CHÍ MINH'),
(2, 'CRM',     'vi-VN', 'VN-001',
 'Nguyễn Thị Lan', 'Hồ Chí Minh'),
(3, 'APP',     'vi-VN', 'vn-002',
 'TRẦN VĂN MINH', 'HÀ NỘI'),
(4, 'CRM',     'vi-VN', 'VN-002',
 'Trần Văn Minh', 'Hà Nội'),
(5, 'WEB',     'vi-VN', 'vn-003',
 'ĐINH THỊ KIM', 'ĐÀ NẴNG'),
(6, 'APP',     'vi-VN', 'VN-003',
 'Dinh Thi Kim', 'Da Nang'),
(7, 'PARTNER', 'tr-TR', 'tr-001',
 'IŞIK', 'ISTANBUL'),
(8, 'PARTNER', 'tr-TR', 'TR-001',
 'ışık', 'İstanbul'),
(9, 'APP',     'vi-VN', 'vn-004',
 NULL, 'Huế'),
(10, 'WEB',    'vi-VN', '***',
 'ĐẶNG PHƯƠNG THẢO', 'ĐÀ NẴNG');

CREATE TEMP TABLE canonical_people (
    customer_code text PRIMARY KEY,
    locale_tag    text NOT NULL,
    display_name  text NOT NULL
);

INSERT INTO canonical_people VALUES
('VN-001', 'vi-VN', 'Nguyễn Thị Lan'),
('VN-002', 'vi-VN', 'Trần Văn Minh'),
('VN-003', 'vi-VN', 'Đinh Thị Kim'),
('VN-004', 'vi-VN', 'Huỳnh Minh An'),
('TR-001', 'tr-TR', 'ışık');
~~~

**Không biến danh mục tên thành hệ thống xác thực danh tính chỉ bằng JOIN.** Bài giả định mã chuẩn đã được nguồn thẩm quyền xác nhận để minh họa phép đối chiếu.

### 7.2. Profiling dữ liệu thô

~~~sql
SELECT
    count(*) AS raw_rows,
    count(raw_customer_code) AS rows_with_code,
    count(raw_full_name) AS rows_with_name,
    count(*) FILTER (
        WHERE raw_full_name IS NULL OR btrim(raw_full_name) = ''
    ) AS missing_name_rows,
    count(*) FILTER (
        WHERE raw_customer_code IS NOT NULL
          AND raw_customer_code <> btrim(raw_customer_code)
    ) AS codes_with_outer_spaces
FROM raw_customer_names;
~~~

Kết quả mong đợi:

~~~text
raw_rows                 = 10
rows_with_code           = 10
rows_with_name           = 9
missing_name_rows        = 1
codes_with_outer_spaces  = 1
~~~

Đây là **profiling completeness/representation**. Nó chưa đo độ chính xác của tên hoặc xác nhận các dòng cùng mã là cùng người.

### 7.3. Chứng minh NFC không phải xóa dấu

Trong PostgreSQL UTF-8, dùng hàm **normalize(text, NFC)** để đưa Unicode về dạng dựng sẵn chuẩn. Hai chuỗi sau có biểu diễn code point khác nhau nhưng cùng dạng NFC:

~~~sql
SELECT
    U&'e\0301' = U&'\00E9' AS raw_equal,
    normalize(U&'e\0301', NFC)
      = normalize(U&'\00E9', NFC) AS nfc_equal;
~~~

Với so sánh byte/code point mang tính quyết định, **raw_equal** có thể là false, còn **nfc_equal** là true. Kết quả so sánh raw bằng toán tử SQL cũng phụ thuộc collation, đặc biệt nếu database dùng collation không quyết định; muốn kiểm tra **khác byte thực sự**, dùng hàm **convert_to**:

~~~sql
SELECT
    convert_to(U&'e\0301', 'UTF8')
       = convert_to(U&'\00E9', 'UTF8') AS same_bytes_before,
    convert_to(normalize(U&'e\0301', NFC), 'UTF8')
       = convert_to(normalize(U&'\00E9', NFC), 'UTF8')
       AS same_bytes_after;
~~~

Kết quả kỳ vọng: **false** trước NFC và **true** sau NFC. NFC không biến **Đ** thành **D**, cũng không biến **ắ** thành **a**.

### 7.4. Chuẩn hóa mã ASCII theo hợp đồng

Với mã dạng **hai chữ ASCII + ba số**, có thể chuẩn hóa cách viết hoa/thường **không phụ thuộc ngôn ngữ tên**. Quy tắc dùng:

1. Kiểm tra raw code có giá trị.
2. Chuẩn hóa NFC và loại khoảng trắng bao quanh theo contract.
3. Chuyển chữ thành uppercase bằng cách so theo collation **C** với dữ liệu ASCII.
4. Kiểm tra mẫu **[A-Z]{2}-[0-9]{3}**.
5. Không tự đoán mã nếu sai mẫu.

~~~sql
CREATE TEMP VIEW code_audit AS
WITH prep AS (
    SELECT
        row_id,
        source_system,
        locale_tag,
        raw_customer_code,
        raw_full_name,
        raw_city,
        upper(
            btrim(normalize(raw_customer_code, NFC)) COLLATE "C"
        ) AS customer_code_key
    FROM raw_customer_names
)
SELECT
    *,
    CASE
        WHEN raw_customer_code IS NULL
          OR btrim(raw_customer_code) = ''
            THEN 'MISSING_CODE'
        WHEN customer_code_key ~ '^[A-Z]{2}-[0-9]{3}$'
            THEN 'VALID_CODE'
        ELSE 'INVALID_CODE'
    END AS code_verdict
FROM prep;
~~~

**Quy tắc này chỉ dành cho customer code ASCII đã được duyệt.** Với mã Unicode có thể mang chữ I theo tiếng Thổ hoặc ký tự khác, không được suy dùng cùng chuyển đổi.

~~~sql
SELECT
    row_id, raw_customer_code,
    customer_code_key, code_verdict
FROM code_audit
ORDER BY row_id;
~~~

Kỳ vọng: ID 1 tạo khóa **VN-001**, ID 7 tạo **TR-001**, và ID 10 nhận **INVALID_CODE**. **Có 9/10 dòng có mã hợp lệ** theo quy ước này.

### 7.5. Phát hiện mã chuẩn xuất hiện trong nhiều nguồn

~~~sql
SELECT
    customer_code_key,
    count(*) AS source_row_count,
    count(DISTINCT source_system) AS source_count
FROM code_audit
WHERE code_verdict = 'VALID_CODE'
GROUP BY customer_code_key
HAVING count(*) > 1
ORDER BY customer_code_key;
~~~

Kết quả có **VN-001, VN-002, VN-003 và TR-001**, mỗi mã có hai dòng nguồn. Những nhóm này là **ứng viên cần đối soát**, không mặc nhiên là dữ liệu trùng bất hợp lệ; một khách hàng có thể tồn tại ở nhiều hệ thống đúng quy trình.

Không dùng **DISTINCT customer_code_key** để xóa các bản ghi còn cần kiểm tra. Muốn hợp nhất, phải xác định **source priority, thời điểm hiệu lực, version, quy tắc ưu tiên và danh tính đối tượng**.

### 7.6. Xem xét ứng viên chuẩn hóa tên tiếng Việt

Trước hết có thể tạo một **candidate_name_key** với NFC, gộp khoảng trắng và lowercase:

~~~sql
SELECT
    row_id,
    locale_tag,
    raw_full_name,
    normalize(
        lower(
            regexp_replace(
                btrim(normalize(raw_full_name, NFC)),
                '[[:space:]]+', ' ', 'g'
            )
        ),
        NFC
    ) AS candidate_name_key
FROM raw_customer_names
WHERE locale_tag = 'vi-VN'
ORDER BY row_id;
~~~

**Điểm quan trọng:** trong SQL này, hành vi **lower** phụ thuộc **collation/locale của database**. Nếu database dùng collation C hoặc cấu hình Unicode không phù hợp, chữ hoa tiếng Việt có thể không được hạ như mong đợi. Hàm **regexp_replace** với **[[:space:]]** cũng có phạm vi whitespace phụ thuộc môi trường; bài thực hành Java ở mục 8 dùng chính sách whitespace Unicode rõ hơn.

Đừng tự coi kết quả SQL trên là chuẩn xuyên nền tảng nếu chưa chạy bộ **conformance tests** cho các ký tự tiếng Việt. Không dùng chung công thức này cho **tr-TR** mà không chọn collation tiếng Thổ phù hợp.

### 7.7. Kiểm tra collation có sẵn, không tự đoán tên

~~~sql
SELECT
    collname,
    collprovider
FROM pg_collation
WHERE collprovider = 'i'
ORDER BY collname
LIMIT 30;
~~~

Truy vấn liệt kê một số **ICU collations** có sẵn nếu PostgreSQL được xây dựng/cấu hình với ICU. Tên collation, locale, version và quy tắc strength có thể khác giữa môi trường.

**Không mặc định có một collation tên vi-x-icu hoặc tr-x-icu trên mọi database.** Với production, cần DBA/owner chọn đúng collation, document behavior, kiểm thử Unicode và xử lý thay đổi version ICU khi cần reindex/rebuild.

### 7.8. Tránh kết luận sai từ ILIKE, LOWER và CITEXT

- **LOWER(column)** là phép biến đổi ký tự theo cấu hình; không tương đương đầy đủ với case folding theo mọi locale.
- **ILIKE** là so khớp pattern không phân biệt case theo đặc tính PostgreSQL/collation, không chứng minh hai thực thể có cùng định danh.
- **CITEXT** (nếu được cài extension) hỗ trợ so sánh không phân biệt case bằng cơ chế riêng, nhưng vẫn phụ thuộc locale và **không giải quyết toàn bộ ca Unicode/casefold/ngôn ngữ**.
- Collation không quyết định có thể coi nhiều chuỗi bằng nhau trong phép so sánh, nhưng cần cân nhắc **uniqueness/index/version** và các quy tắc semantics.

Tránh dùng lower hoặc unaccent một cách rộng rãi trong **JOIN khóa nghiệp vụ**, vì làm vậy có thể ghép hai đối tượng không thuộc cùng danh tính. Những kỹ thuật đó thích hợp tạo **ứng viên tìm kiếm**, sau đó phải xác minh theo mã nguồn tin cậy.

## 8. Thực hành Java 17: khóa so khớp theo locale

Java 17 có **java.text.Normalizer**, **Locale** và Unicode-aware regular expressions để tạo khóa so khớp theo ngôn ngữ. Ví dụ này **không tự thay đổi tên hiển thị**; nó phân loại các bản ghi so với danh mục tham chiếu.

### 8.1. Tập quy tắc

- Mã customer code là ASCII nên chuyển bằng **Locale.ROOT**.
- Tên tiếng Việt dùng **Locale.forLanguageTag("vi-VN")**.
- Tên tiếng Thổ dùng **Locale.forLanguageTag("tr-TR")**.
- Unicode normalize: **NFC** cả trước và sau chuyển chữ thường.
- Khoảng trắng Unicode thuộc category Z hoặc whitespace được gom thành **một dấu cách thường** trong comparison key; không sửa bản gốc.
- Khi chỉ có khác biệt chữ hoa/thường, trả **CASE_VARIANT**; khi khác dấu hoặc chữ cái, trả **REVIEW_DIFFERENCE**.

~~~java
import java.text.Normalizer;
import java.util.EnumMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Pattern;

public final class LanguageAwareCaseInspector {
    enum Verdict {
        EXACT_REFERENCE,
        CASE_VARIANT,
        REVIEW_DIFFERENCE,
        MISSING_NAME,
        INVALID_CODE,
        UNKNOWN_REFERENCE
    }

    record Row(
        int rowId,
        String source,
        String localeTag,
        String rawCode,
        String rawName
    ) {}

    record Reference(
        String localeTag,
        String displayName
    ) {}

    record Result(
        int rowId,
        String customerCode,
        String comparisonKey,
        Verdict verdict
    ) {}

    private static final Pattern UNICODE_WHITESPACE =
        Pattern.compile("(?U)[\\p{Z}\\s]+");

    private static final Pattern ASCII_CUSTOMER_CODE =
        Pattern.compile("^[A-Z]{2}-[0-9]{3}$");

    static String compactNfc(String raw) {
        if (raw == null) return null;
        String nfc = Normalizer.normalize(
            raw, Normalizer.Form.NFC);
        String spaces = UNICODE_WHITESPACE.matcher(nfc)
            .replaceAll(" ").trim();
        return Normalizer.normalize(
            spaces, Normalizer.Form.NFC);
    }

    static String codeKey(String raw) {
        String cleaned = compactNfc(raw);
        if (cleaned == null || cleaned.isEmpty()) return null;

        String code = cleaned.toUpperCase(Locale.ROOT);
        return ASCII_CUSTOMER_CODE.matcher(code).matches()
            ? code : null;
    }

    static Locale nameLocale(String tag) {
        return switch (tag) {
            case "vi-VN" -> Locale.forLanguageTag("vi-VN");
            case "tr-TR" -> Locale.forLanguageTag("tr-TR");
            default -> throw new IllegalArgumentException(
                "Locale chưa được cấu hình: " + tag);
        };
    }

    static String comparisonKey(String raw, Locale locale) {
        String cleaned = compactNfc(raw);
        if (cleaned == null) return null;
        return Normalizer.normalize(
            cleaned.toLowerCase(locale),
            Normalizer.Form.NFC);
    }

    static Result inspect(Row row, Map<String, Reference> catalog) {
        String code = codeKey(row.rawCode());
        if (code == null) {
            return new Result(
                row.rowId(), null, null, Verdict.INVALID_CODE);
        }

        Reference reference = catalog.get(code);
        if (reference == null
                || !reference.localeTag().equals(row.localeTag())) {
            return new Result(
                row.rowId(), code, null, Verdict.UNKNOWN_REFERENCE);
        }

        String candidate = compactNfc(row.rawName());
        if (candidate == null || candidate.isEmpty()) {
            return new Result(
                row.rowId(), code, null, Verdict.MISSING_NAME);
        }

        String expected = compactNfc(reference.displayName());
        Locale locale = nameLocale(row.localeTag());
        String key = comparisonKey(candidate, locale);

        Verdict verdict;
        if (candidate.equals(expected)) {
            verdict = Verdict.EXACT_REFERENCE;
        } else if (key.equals(comparisonKey(expected, locale))) {
            verdict = Verdict.CASE_VARIANT;
        } else {
            verdict = Verdict.REVIEW_DIFFERENCE;
        }
        return new Result(row.rowId(), code, key, verdict);
    }

    public static void main(String[] args) {
        Map<String, Reference> catalog = Map.of(
            "VN-001", new Reference("vi-VN", "Nguyễn Thị Lan"),
            "VN-002", new Reference("vi-VN", "Trần Văn Minh"),
            "VN-003", new Reference("vi-VN", "Đinh Thị Kim"),
            "VN-004", new Reference("vi-VN", "Huỳnh Minh An"),
            "TR-001", new Reference("tr-TR", "ışık")
        );

        List<Row> rows = List.of(
            new Row(1, "WEB", "vi-VN",
                " vn-001 ", "  NGUYỄN   THỊ LAN  "),
            new Row(2, "CRM", "vi-VN",
                "VN-001", "Nguyễn Thị Lan"),
            new Row(3, "APP", "vi-VN",
                "vn-002", "TRẦN VĂN MINH"),
            new Row(4, "CRM", "vi-VN",
                "VN-002", "Trần Văn Minh"),
            new Row(5, "WEB", "vi-VN",
                "vn-003", "ĐINH THỊ KIM"),
            new Row(6, "APP", "vi-VN",
                "VN-003", "Dinh Thi Kim"),
            new Row(7, "PARTNER", "tr-TR",
                "tr-001", "IŞIK"),
            new Row(8, "PARTNER", "tr-TR",
                "TR-001", "ışık"),
            new Row(9, "APP", "vi-VN",
                "vn-004", null),
            new Row(10, "WEB", "vi-VN",
                "***", "ĐẶNG PHƯƠNG THẢO")
        );

        Map<Verdict, Integer> counts =
            new EnumMap<>(Verdict.class);

        for (Verdict value : Verdict.values()) {
            counts.put(value, 0);
        }

        for (Row row : rows) {
            Result result = inspect(row, catalog);
            counts.merge(result.verdict(), 1, Integer::sum);
            System.out.println(
                result.rowId() + ": " + result.verdict()
                + " / " + result.comparisonKey());
        }

        if (counts.get(Verdict.EXACT_REFERENCE) != 3
                || counts.get(Verdict.CASE_VARIANT) != 4
                || counts.get(Verdict.REVIEW_DIFFERENCE) != 1
                || counts.get(Verdict.MISSING_NAME) != 1
                || counts.get(Verdict.INVALID_CODE) != 1
                || counts.get(Verdict.UNKNOWN_REFERENCE) != 0) {
            throw new AssertionError("Sai thống kê");
        }

        Locale tr = Locale.forLanguageTag("tr-TR");
        String correct = comparisonKey("IŞIK", tr);
        String wrongForTr = comparisonKey("IŞIK", Locale.ROOT);

        System.out.println("Turkish key: " + correct);
        System.out.println("ROOT key: " + wrongForTr);

        if (!"ışık".equals(correct)
                || correct.equals(wrongForTr)) {
            throw new AssertionError(
                "Chưa xác minh quy tắc tr-TR");
        }
    }
}
~~~

Kết quả trọng tâm:

~~~text
EXACT_REFERENCE    = 3
CASE_VARIANT       = 4
REVIEW_DIFFERENCE  = 1
MISSING_NAME       = 1
INVALID_CODE       = 1
UNKNOWN_REFERENCE  = 0

Turkish key: ışık
ROOT key: işik
~~~

**Giới hạn của ví dụ:**

- Phép đổi case là **lowercase theo Locale của Java**, không phải full Unicode case fold. Nếu bài toán cần so khớp ngôn ngữ phức tạp hơn, phải chọn thư viện/chính sách tương ứng và kiểm thử.
- Chuỗi được dùng làm **comparison key**; nó **không phải bằng chứng hai người là một**. ID 6 giữ **REVIEW_DIFFERENCE** thay vì tự biến D thành Đ hay thêm dấu.
- Mẫu mã customer code được xây cho **ASCII**. Những mã có chữ Unicode hoặc case-sensitive phải có chính sách riêng.
- **UNKNOWN_REFERENCE** có nghĩa mã chưa tìm được hoặc locale của nguồn không khớp tham chiếu. Không tự xem nó là tên sai.
- **INVALID_CODE** được ưu tiên trước kiểm tra tên, vì khi mã định danh không hợp lệ ta không biết nên so tên với bản tham chiếu nào.
- Quy tắc gộp khoảng trắng được áp lên **tên** và **mã** trong phạm vi ví dụ; không áp tương tự lên mật khẩu/token/văn bản có ý nghĩa khoảng trắng.
- Khi truyền dữ liệu giữa PostgreSQL và Java, phải kiểm tra **byte UTF-8, locale, rule version và Unicode version** để hai phía không tạo khóa khác nhau.

## 9. Không xóa dấu và không “sửa tên” tự động khi chưa đủ bằng chứng

### 9.1. Xóa dấu có thể làm giảm độ phân biệt

Ví dụ:

~~~text
Đinh Thị Kim   -> (nếu bỏ dấu) Dinh Thi Kim
Dinh Thi Kim   -> vẫn là Dinh Thi Kim

Hai raw value nay có thể cho cùng khóa,
nhưng chưa chứng minh thuộc cùng một người.
~~~

Nếu yêu cầu là **tìm kiếm không dấu**, có thể tạo **accent-insensitive search key** riêng, gắn nhãn chỉ dùng cho tìm kiếm. Không dùng khóa này làm **primary key**, không tự merge tài khoản, không tự thay preferred name.

Đối với tiếng Việt, dấu và chữ Đ là thông tin ngôn ngữ cần tôn trọng. **Bỏ dấu** là một phép biến đổi **mất thông tin** và có thể gây collision.

### 9.2. Title case không giải quyết được chuẩn danh xưng

Một quy tắc như “lowercase toàn bộ, sau đó uppercase ký tự đầu mỗi từ” có thể:

- Làm sai kiểu chữ của **iPhone** hoặc tên công ty dùng quy ước riêng.
- Mất chữ viết tắt như **TP. HCM**, **ĐHQG**.
- Không xử lý đúng tên nhiều ngôn ngữ, chữ nối, hậu tố và chữ cái đầu theo văn cảnh.
- Không biết người dùng đã xác nhận kiểu viết nào.

Cách an toàn là **giữ display name đã xác minh** và dùng normalization cho so khớp. Nếu cần gợi ý title case, hãy trả về **candidate** để kiểm tra thay vì tự coi là tên chính thức.

### 9.3. Chống collision sau khi tạo khóa

Giả sử nguồn có hai khách hàng thực sự khác nhau nhưng cùng comparison_key sau khi bỏ dấu hoặc fold. Nếu pipeline dùng khóa đó làm định danh duy nhất, chúng có thể bị hợp nhất nhầm.

Các nguyên tắc:

1. **Định danh** lấy từ ID nghiệp vụ/source-of-truth, không từ name key.
2. **Khóa so khớp** chỉ tạo ứng viên trùng để xác minh.
3. **Collision rate** phải được đo và phân tích theo locale/source.
4. **Khi thay quy tắc**, chạy kiểm thử trên các khóa đã có để phát hiện những collision mới.
5. **Không tự giải quyết** bằng “giữ bản ghi mới nhất”: timestamp mới không chứng minh danh tính.

## 10. Thiết kế quy tắc và chỉ số DATA_QUALITY cho chuẩn hóa case

Không dùng một metric chung “normalized = 100%” khi những trường có yêu cầu khác nhau. Nên định nghĩa **quy tắc riêng cho mã, tên và tham chiếu**.

### 10.1. Một số metric cần thiết

| Metric | Tử số / mẫu số | Ý nghĩa |
|---|---|---|
| **CODE_DOMAIN_VALIDITY** | Số dòng có mã hợp lệ theo pattern / số dòng phải có mã | Kiểm tra định dạng và quy ước mã |
| **NAME_COMPLETENESS** | Dòng có tên không rỗng / dòng phải có tên | Phát hiện missing name |
| **CASE_REFERENCE_MATCH** | Tên so với danh mục đạt EXACT hoặc CASE_VARIANT / dòng có mã hợp lệ, tên đủ và reference xác minh | Đo khả năng so khớp case theo đúng locale |
| **REVIEW_DIFFERENCE_RATE** | Dòng cần review do khác ngoài case / dòng được so với reference | Phát hiện lỗi không thể tự sửa |
| **UNKNOWN_REFERENCE_RATE** | Dòng thiếu mã tham chiếu/locale phù hợp / dòng thuộc scope | Nêu độ không chắc chắn |
| **CANONICAL_COLLISION_RATE** | Khóa so khớp gắn với nhiều canonical ID khác nhau / số khóa đủ điều kiện | Phát hiện merge nhầm tiềm tàng |
| **NORMALIZATION_CHANGE_RATE** | Dòng có comparison_key khác raw/candidate / dòng hợp lệ | Mô tả mức biến đổi, **không tự là tỷ lệ lỗi** |
| **LOCALE_COVERAGE** | Dòng có locale đã xác nhận / dòng cần xử lý theo locale | Phát hiện việc dùng locale mặc định tùy tiện |

Trong bộ dữ liệu 10 dòng:

- **Code validity:** 9/10 = **90%**.
- **Name completeness:** 9/10 = **90%**.
- **Kết quả phân loại theo toàn bộ raw rows:** EXACT = 3, CASE_VARIANT = 4, REVIEW = 1, MISSING = 1, INVALID_CODE = 1.
- **Tập so tên có đủ mã, raw name và reference:** 8 dòng (ID 1–8); trong đó **7/8 = 87,5%** có thể so khớp tên tham chiếu bằng exact hoặc case-only, **1/8 = 12,5%** cần review. Tỷ lệ này **không thay thế** code validity hoặc name completeness trên toàn bộ 10 dòng.

**Đừng gọi REVIEW là tên sai đã chứng minh.** Nó có thể là dữ liệu nhập khác, alias hoặc hai danh tính riêng; cần điều tra. Cũng không nên coi dòng MISSING là PASS chỉ vì không xuất hiện trong phép so sánh case.

### 10.2. Thiết kế P/F/UNKNOWN rõ ràng

Một quy tắc có thể xác định:

~~~text
Scope: các dòng tên người trong source batch
Grain: source_system + source_row_id + batch_id
Rule: NAME_CASE_COMPARISON_V1

PASS:
  - có mã đã xác minh, tên có giá trị, locale được cấu hình
  - EXACT_REFERENCE hoặc CASE_VARIANT với cùng comparison key

REVIEW/UNKNOWN:
  - không rõ locale, reference chưa có, tên khác ngoài case
  - không tự kết luận tên là sai

FAIL của rule khác:
  - mã bắt buộc sai pattern (CODE_DOMAIN_VALIDITY)
  - tên bắt buộc bị thiếu (NAME_COMPLETENESS)

D của phép so tên:
  - tập có code/reference/name/locale đáng tin
  - lưu cả số loại trừ và nguyên nhân ngoài D
~~~

Nếu cần một tỷ lệ **strict safe-to-auto-normalize trên toàn bộ source**, có thể dùng 7/10 và ghi rõ 3/10 còn lại không đủ điều kiện/không an toàn tự xử lý. Không nên đổi tên chỉ số này thành “accuracy = 70%”: chuẩn hóa case không chứng minh tính chính xác thực tế của tên.

### 10.3. Lưu rule version và lineage

Mỗi kết quả nên ghi:

| Thuộc tính | Ví dụ | Vì sao? |
|---|---|---|
| **rule_id, rule_version** | NAME_CASE_COMPARISON / v1 | Biết phép biến đổi nào tạo khóa |
| **locale_tag** | vi-VN, tr-TR | Tránh xử lý theo locale máy |
| **unicode_form** | NFC | Biết chính sách Unicode |
| **case_algorithm/version** | Java 17 lowercase / Unicode data version được kiểm soát | Tái hiện kết quả qua lần nâng cấp |
| **raw_value / raw_ref** | Tham chiếu bản gốc | Không mất dữ liệu trước khi chuẩn hóa |
| **comparison_key** | nguyễn thị lan | Hỗ trợ đối soát |
| **reference_id/version** | VN-001 / catalog-v3 | Chỉ ra nguồn xác minh |
| **verdict + reason_code** | CASE_VARIANT, REVIEW_DIFFERENCE | Giám sát nguyên nhân |
| **batch_id, evaluated_at** | batch/ngày | Phân tích theo kỳ |
| **action / owner** | AUTO_KEY, MANUAL_REVIEW | Kiểm soát bước xử lý |

Khi đổi rule Unicode, locale hay collation, phải giữ phiên bản cũ đủ để tái hiện kết quả lịch sử. Đừng ghi đè khóa mà không biết bản ghi trước đã được so khớp theo quy tắc nào.

## 11. Phát hiện và xử lý lỗi trong pipeline

### 11.1. Những lỗi vận hành thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Tên Việt bị mất dấu sau chuẩn hóa | Pipeline dùng unaccent/NFKD rồi bỏ dấu | Kiểm tra mapping, giữ raw và phục hồi display từ nguồn |
| IŞIK không khớp ışık | Dùng Locale.ROOT hoặc locale mặc định thay tr-TR | Bổ sung locale policy và regression test |
| Nhiều tên khác nhau cùng một comparison key | Quy tắc quá mạnh, bỏ dấu hoặc compatibility fold | Đo collision, tách search key với ID |
| SQL và Java tạo khóa khác | Khác collation, Unicode version, khoảng trắng | Test fixtures xuyên hệ thống, chuẩn hóa tại điểm thống nhất |
| Một mã không đủ pattern nhưng vẫn được UPPER rồi chấp nhận | Thiếu validation trước ghi canonical | Bổ sung regex/contract và quarantine mã lỗi |
| Một kênh có số REVIEW tăng vọt | Parser/locale mapping hoặc thay nguồn dữ liệu | Phân tích theo source, batch và deploy |
| Kết quả normalize thay đổi sau nâng cấp DB | ICU/collation version đổi | Kiểm thử, lập kế hoạch rebuild index/key |
| Tên hiển thị bị ghi đè bằng lowercase key | Trộn display với comparison | Khôi phục raw, sửa data contract và tách cột |
| Sự kiện trùng làm tỷ lệ tăng/giảm giả | Replay hoặc grain sai | Xác định khóa nguồn, dedup có lineage |
| Giá trị NULL bị biến thành chuỗi "null" | Parser không phân biệt missing với text | Phân loại completeness riêng |

### 11.2. Quarantine và review có kiểm soát

Khi gặp REVIEW_DIFFERENCE, UNKNOWN_REFERENCE hoặc INVALID_CODE, không nên xóa bản ghi khỏi source rồi tính tỷ lệ trên phần sạch.

Luồng phù hợp:

1. Giữ **raw UTF-8**, mã nguồn, ID, locale, batch và timestamp.
2. Gắn mã nguyên nhân: **CASE_ONLY**, **DIACRITIC_DIFFERENCE**, **UNKNOWN_LOCALE**, **INVALID_CODE**, **MISSING_NAME**, **COLLISION**.
3. Tách **trường có thể chuẩn hóa tự động** khỏi **trường cần xác minh ngữ nghĩa**.
4. Tra nguồn tham chiếu có version, yêu cầu owner xác nhận những ca nghi ngờ.
5. Sửa **mapping/rule** hoặc dữ liệu tại nguồn khi đã có bằng chứng, không tự đoán dấu hay mã.
6. Replay theo rule version, idempotent; giữ phiên bản trước/sau và số bản ghi bị ảnh hưởng.
7. Đánh giá lại metric theo cùng kỳ, lưu **revision** và lý do, không làm đẹp số bằng cách loại hồ sơ lỗi.

### 11.3. Giám sát để ngăn lỗi tái diễn

Theo dõi số lượng và tỷ lệ theo **source_system, locale_tag, field_name, case_rule_version, thời gian, pipeline_version**. Có thể cảnh báo nếu:

- **UNKNOWN_LOCALE** đột ngột tăng.
- **CASE_VARIANT** giảm mạnh nhưng **REVIEW_DIFFERENCE** tăng sau một lần deploy.
- **Collision** xuất hiện mới giữa các canonical ID khác nhau.
- Số tên được tự động sửa display tăng bất thường.
- Số NULL/trống tăng dù cùng batch trước đó có đủ.
- Hệ thống tham chiếu không cập nhật, khiến UNKNOWN_REFERENCE tăng.

Một thay đổi tỷ lệ case variant không tự là xấu: nguồn có thể cải thiện chất lượng nhập liệu. Nên quan sát **expected volume, coverage, validation errors và số quyết định sai/đã sửa** để hiểu nguyên nhân.

## 12. Bài tập thực hành

### Bài 1 — Chọn quy tắc theo trường

Xác định nên giữ nguyên, chuyển uppercase ASCII, tạo comparison key theo locale hay đưa review cho các trường:

1. Customer code theo hợp đồng mẫu VN-001, không phân biệt case.
2. Tên hiển thị Nguyễn Thị Lan.
3. Token xác thực có chữ hoa/chữ thường.
4. Tên thành phố Da Nang trong một dữ liệu nguồn nước ngoài.
5. Tên doanh nghiệp viết kiểu iPhone hoặc eBay.
6. Email có domain Example.COM.

### Bài 2 — Phân biệt case với dấu

Hai chuỗi **ĐINH THỊ KIM** và **Dinh Thi Kim** có trở thành bằng nhau chỉ qua lowercase đúng tiếng Việt và NFC không? Muốn gợi ý cùng người cần bằng chứng bổ sung nào?

### Bài 3 — Unicode NFC

Cho hai chuỗi gồm U+00E9 và U+0065 U+0301. Chúng có thể có cùng hình thức hiển thị không? NFC giải quyết vấn đề nào? NFC có xóa dấu sắc không?

### Bài 4 — Trường hợp tiếng Thổ

Theo tr-TR, chuyển **IŞIK** thành lowercase được chuỗi gì? Nếu dùng Locale.ROOT, khác biệt là gì? Vì sao không thể dùng locale mặc định máy chủ cho hệ thống đa quốc gia?

### Bài 5 — Phân loại 10 dòng

Dựa trên bảng mục 6, xác định số dòng EXACT_REFERENCE, CASE_VARIANT, REVIEW_DIFFERENCE, MISSING_NAME và INVALID_CODE. Hãy tính code validity, name completeness và tỷ lệ so khớp case trong tập có đủ tên/mã/reference.

### Bài 6 — Tìm collision

Một nhóm đề xuất xóa hết dấu tiếng Việt rồi lowercase để làm khóa khách hàng duy nhất. Hãy nêu ít nhất ba rủi ro và một thiết kế an toàn hơn.

### Bài 7 — SQL và Java không khớp

Bảng SQL báo comparison_key của một tên khác với Java sau khi deploy. Bạn sẽ kiểm tra những metadata và bộ test nào trước khi sửa dữ liệu production?

### Bài 8 — Quy tắc chuẩn hóa có thể kiểm toán

Hãy phác thảo một data contract cho trường **person_name** với: raw/display/comparison key, Unicode form, locale, chính sách dấu và khoảng trắng, rule version, verdict, nguồn tham chiếu, cách xử lý unknown và quyền sửa.

### Đáp án gợi ý

1. (1) **Uppercase ASCII + validate pattern**, giữ raw; (2) giữ **display đã được xác minh**, tạo key riêng; (3) **giữ case chính xác**, không normalize; (4) tra **danh mục địa danh/alias**, không tự kết luận bằng xóa dấu; (5) giữ kiểu chữ chính thức; (6) domain có thể chuẩn hóa không phân biệt case theo chính sách, **local-part không được tự lowercase toàn bộ** khi chưa biết hợp đồng/nhà cung cấp.
2. **Không.** Lowercase/NFC vẫn phân biệt **đ** với **d**, và dấu trong tên. Cần mã định danh thẩm quyền, chứng từ, nguồn master hoặc quy trình xác minh có kiểm toán.
3. Có thể trông giống nhau nhưng khác code point/byte; **NFC chuẩn hóa dạng Unicode tương đương**, không xóa dấu.
4. Theo **tr-TR: ışık**; ví dụ dùng **ROOT: işik**. Môi trường máy chủ có thể đổi locale, dẫn đến khóa khác và không nhất quán.
5. **3 EXACT, 4 CASE_VARIANT, 1 REVIEW, 1 MISSING, 1 INVALID_CODE**. Code validity **9/10 = 90%**; name completeness **9/10 = 90%**; so khớp exact hoặc case-only **7/8 = 87,5%** trong tập đủ điều kiện.
6. Xóa dấu có thể **ghép nhầm người**, mất tên chính thức, tạo collision và không truy ngược bản gốc nếu bị ghi đè. Giữ raw/display, tạo **search key riêng**, dùng canonical ID từ nguồn và review các ứng viên trùng.
7. So **Unicode NFC, locale_tag, Java/ICU version, PostgreSQL collation, whitespace policy, input bytes, field type, rule version**. Dùng bộ test chứa **Đ/đ, Ắ/ắ, I/İ/ı/i, ß/SS, sigma, composed/decomposed Unicode** trước khi đổi khóa.
8. Lưu raw immutable, display do nguồn đáng tin xác nhận, comparison key NFC + whitespace + lowercase theo locale, **không xóa dấu mặc định**; có rule version, reference version, P/F/UNKNOWN, review queue, owner và audit sửa.

## 13. Checklist trước khi đưa quy tắc chuẩn hóa vào production

- [ ] Đã xác định **loại trường, người sở hữu, mục đích sử dụng và khả năng phân biệt case**.
- [ ] Đã tách **raw_value, display_value, comparison_key và canonical ID**.
- [ ] Có chính sách **Unicode NFC/NFD/NFKC** được phê duyệt, không tự bỏ dấu.
- [ ] Có **locale_tag theo ngôn ngữ** cho trường cần xử lý theo ngôn ngữ.
- [ ] Không dùng **Locale mặc định của máy chủ** để chuẩn hóa tên quốc tế.
- [ ] Đã thử các ca **tiếng Việt có dấu và Đ**, **Thổ Nhĩ Kỳ I/İ/ı/i**, ß/SS và các ca Unicode phân rã/tổ hợp.
- [ ] Đã xác định **việc gộp khoảng trắng** hợp lệ cho trường nào.
- [ ] Với mã ASCII, đã kiểm tra **mẫu hợp lệ** trước khi dùng khóa chuẩn.
- [ ] Không biến **tên so khớp** thành định danh duy nhất mà không có nguồn xác minh.
- [ ] Có **regression test, idempotency test và collision test** cho mỗi rule version.
- [ ] Có nguồn tham chiếu, dữ liệu để **manual review và quarantine**.
- [ ] Có chỉ số **P/F/UNKNOWN, name completeness, code validity, collision và review rate**.
- [ ] Đã ghi **source, locale, Unicode/collation version, batch và audit** để tái hiện kết quả.
- [ ] Có chính sách **sửa nguồn, backfill và lưu revision**, không ghi đè raw hoặc lịch sử.
- [ ] Đã nhớ rằng **chuẩn hóa case không chứng minh tính chính xác danh tính** và không thay các chiều DQ khác.

**Kết luận:** Chuẩn hóa chữ hoa, chữ thường hiệu quả là một **quy tắc có ngữ cảnh**, không phải thao tác chuyển mọi chuỗi sang lowercase. Bằng cách tách bản gốc, tên hiển thị và khóa so khớp; áp Unicode NFC và quy tắc locale đúng; không tự bỏ dấu hoặc gộp danh tính; đồng thời kiểm soát bằng PostgreSQL/Java và lịch sử chỉ số, nhóm DATA_QUALITY có thể tăng khả năng liên kết dữ liệu mà vẫn bảo toàn ngữ nghĩa, tính chính xác và khả năng truy vết.
