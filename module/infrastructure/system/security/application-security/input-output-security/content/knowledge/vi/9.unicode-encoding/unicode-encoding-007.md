# Kiểm thử locale và normalization form

Bài học thuộc module **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**, trong chương **Unicode và encoding**. Nội dung tập trung vào cách kiểm thử hành vi theo locale và Unicode normalization form tại các ranh giới nhận, so sánh, lưu trữ và xuất dữ liệu. Các kiểm thử này giúp phát hiện lỗi xác thực định danh, so sánh chuỗi, kiểm tra allowlist, tìm kiếm, xử lý đường dẫn và hiển thị văn bản khi cùng một nội dung có thể được biểu diễn theo nhiều cách.

Locale và normalization giải quyết hai vấn đề khác nhau. Locale điều khiển những quy tắc phụ thuộc ngôn ngữ hoặc vùng như định dạng số/ngày, sắp xếp và biến đổi chữ hoa/thường. Normalization đưa các chuỗi Unicode tương đương về một dạng biểu diễn chuẩn theo một trong các form được định nghĩa. Không kỹ thuật nào tự động làm dữ liệu an toàn: vẫn cần validation, authorization, output encoding theo ngữ cảnh và chính sách rõ ràng cho định danh.

## 1. Vì sao phải kiểm thử locale và Unicode?

Một ứng dụng có thể nhận cùng một giá trị qua web form, API, file CSV, database hoặc service khác. Các thành phần này có thể dùng locale mặc định, thư viện Unicode, collation hoặc phiên bản dữ liệu khác nhau. Kết quả là một chuỗi được chấp nhận ở lớp này nhưng bị từ chối, so sánh khác hoặc hiển thị sai ở lớp khác.

Một số lỗi điển hình:

- Tên tài khoản được đăng ký ở dạng Unicode dựng sẵn nhưng truy vấn đăng nhập lại dùng dạng ký tự cơ sở cộng dấu kết hợp, khiến so sánh không nhất quán.
- Kiểm tra allowlist được thực hiện trước khi chuẩn hóa, trong khi lớp lưu trữ hoặc thư viện downstream chuẩn hóa theo cách khác.
- Ứng dụng chạy trên máy có locale mặc định khác môi trường production nên kết quả chuyển chữ hoa/thường hoặc sắp xếp thay đổi.
- Tên hiển thị được so sánh bằng collation không phân biệt dấu, khiến hai chuỗi khác nhau theo nghiệp vụ bị coi là giống nhau.
- Một tên miền, tên tệp hoặc định danh có ký tự nhìn gần giống nhau nhưng có code point khác, khiến người vận hành khó nhận biết.
- Một trường số hoặc ngày được nhập theo định dạng địa phương, nhưng backend parse theo quy tắc khác nên hiểu sai giá trị.
- Database, cache và service dùng quy tắc chuẩn hóa khác nhau, dẫn tới trùng tài khoản, bỏ qua kiểm tra duy nhất hoặc sai quyền truy cập.

Các lỗi này có thể gây ảnh hưởng tới bảo mật khi chuỗi được dùng làm khóa định danh, tên tài nguyên, đường dẫn, chính sách allowlist, khóa cache hoặc điều kiện authorization. Chúng cũng ảnh hưởng tới tính đúng đắn và trải nghiệm người dùng khi hiển thị, tìm kiếm và sắp xếp.

## 2. Phân biệt locale, encoding, normalization và collation

Các khái niệm liên quan nhưng không thay thế nhau:

| Khái niệm | Vai trò | Ví dụ kiểm thử |
|---|---|---|
| **Character encoding** | Ánh xạ byte thành ký tự, ví dụ UTF-8. | Byte sequence hợp lệ, dữ liệu lỗi encoding, ký tự bị cắt giữa chunk. |
| **Locale** | Xác định quy tắc ngôn ngữ/vùng cho định dạng, sắp xếp và một số phép biến đổi chữ. | tr-TR và en-US xử lý chữ I hoặc sắp xếp khác nhau. |
| **Normalization** | Chuẩn hóa biểu diễn Unicode theo NFC, NFD, NFKC hoặc NFKD. | Chữ có dấu dựng sẵn và chữ cơ sở cộng dấu kết hợp. |
| **Case mapping / case folding** | Chuyển chữ hoa/thường hoặc tạo dạng so sánh không phân biệt hoa thường theo quy tắc Unicode. | Chữ I trong tiếng Thổ Nhĩ Kỳ, sigma trong tiếng Hy Lạp, phép chuyển đổi nhiều ký tự. |
| **Collation** | So sánh và sắp xếp chuỗi theo quy tắc ngôn ngữ hoặc ứng dụng. | Thứ tự tên có dấu, phân biệt hoa/thường hoặc dấu. |
| **Grapheme segmentation** | Xác định cụm ký tự mà người dùng thường cảm nhận là một ký tự hiển thị. | Emoji có modifier, ZWJ sequence hoặc chữ kèm nhiều combining mark. |

UTF-8 chỉ giải quyết việc mã hóa byte. Hai chuỗi UTF-8 hợp lệ vẫn có thể biểu diễn cùng một nội dung Unicode bằng các code point khác nhau. Normalization xử lý một số dạng tương đương Unicode; nó không thay thế việc giải mã UTF-8 đúng.

Locale không quyết định normalization form. NFC và NFD có quy tắc Unicode chung; chúng không thay đổi theo locale vi-VN, tr-TR hay en-US. Locale ảnh hưởng đến những thao tác như collation, formatting và một số phép biến đổi chữ. Cần kiểm thử riêng hai chiều này để không quy nhầm lỗi.

## 3. Xác định locale một cách tường minh

Không nên để kết quả bảo mật phụ thuộc ngầm vào locale mặc định của máy chạy ứng dụng. Cùng một code có thể chạy ở máy phát triển, container, worker hoặc database với cấu hình locale khác nhau.

Locale thường được biểu diễn bằng language tag theo BCP 47, ví dụ:

- vi-VN: tiếng Việt tại Việt Nam.
- en-US: tiếng Anh tại Hoa Kỳ.
- tr-TR: tiếng Thổ Nhĩ Kỳ tại Thổ Nhĩ Kỳ.
- de-DE: tiếng Đức tại Đức.
- el-GR: tiếng Hy Lạp tại Hy Lạp.

Ứng dụng cần xác định locale được chọn từ đâu: thiết lập tài khoản, cấu hình tenant, tham số route hay header Accept-Language. Header do client gửi là dữ liệu không tin cậy. Hãy parse theo cú pháp phù hợp, canonicalize language tag, đối chiếu với danh sách locale sản phẩm hỗ trợ và áp dụng fallback xác định. Không truyền nguyên chuỗi tùy ý từ request vào mọi API xử lý locale.

Ví dụ JavaScript minh họa việc canonicalize một language tag rồi chỉ chọn locale được hỗ trợ:

~~~js
const supportedLocales = new Set(["vi-VN", "en-US", "tr-TR"]);

function resolveLocale(rawTag) {
  try {
    const [canonicalTag] = Intl.getCanonicalLocales(rawTag);

    if (canonicalTag && supportedLocales.has(canonicalTag)) {
      return canonicalTag;
    }
  } catch {
    // Tag không hợp lệ: dùng fallback của sản phẩm.
  }

  return "vi-VN";
}
~~~

Ví dụ này xử lý một tag đơn. Nếu nhận Accept-Language, dùng parser hiểu danh sách ngôn ngữ và trọng số q, sau đó chọn locale được hỗ trợ theo chính sách fallback. Không giả định header chỉ chứa một tag hoặc luôn hợp lệ.

Các bài kiểm thử locale cần bao gồm:

- Tag hợp lệ với cách viết hoa/thường khác nhau và kết quả canonicalization.
- Tag sai cú pháp, tag không được hỗ trợ và header chứa nhiều lựa chọn.
- Locale có language, script hoặc region subtag.
- Fallback khi locale không tồn tại hoặc dịch vụ không có dữ liệu locale tương ứng.
- Locale lấy từ tài khoản khác với locale do request đề xuất.
- Locale mặc định của hệ điều hành/container khác locale được cấu hình cho request.
- Đảm bảo cùng request có kết quả nhất quán ở web server, worker và background job.

Locale chỉ nên ảnh hưởng đến các chức năng mà sản phẩm chủ đích cho phép. Các protocol token, tên field JSON, enum API, mã trạng thái và cú pháp kỹ thuật nên tuân theo đặc tả ổn định, không được diễn giải bằng locale giao diện của người dùng.

## 4. Kiểm thử các hành vi phụ thuộc locale

### Chuyển chữ hoa/thường

Một số phép chuyển chữ phụ thuộc ngôn ngữ. Ví dụ nổi tiếng là chữ I trong tiếng Thổ Nhĩ Kỳ: chữ I không chấm và chữ İ có chấm là hai ký tự khác nhau, và phép chuyển chữ thường tương ứng khác với quy tắc tiếng Anh. Tiếng Hy Lạp có quy tắc sigma cuối từ; một số phép chuyển chữ có thể tạo kết quả khác tùy vị trí trong từ. Một số phép chuyển chữ Unicode có thể tạo ra nhiều code point thay vì một ký tự đơn.

Vì vậy, không dùng phép chuyển chữ theo locale mặc định của máy để chuẩn hóa tên đăng nhập, khóa phân quyền hoặc identifier. Cần định nghĩa rõ chính sách so sánh định danh: có phân biệt hoa/thường không, dùng Unicode case folding hay chỉ cho phép một tập ASCII, và phiên bản thư viện Unicode nào được sử dụng.

JavaScript có các phương thức toLocaleLowerCase và toLocaleUpperCase, nhưng đây là phép case mapping theo locale, không phải triển khai đầy đủ Unicode case folding. Không dùng toLowerCase hoặc toLocaleLowerCase như một giải pháp chung cho mọi định danh. Nếu nghiệp vụ cần so sánh không phân biệt hoa/thường trên Unicode, dùng thư viện có triển khai Unicode case folding theo chính sách được xác định.

Ví dụ kiểm thử hành vi hiển thị theo locale:

~~~js
const englishLower = "I".toLocaleLowerCase("en-US");
const turkishLower = "I".toLocaleLowerCase("tr-TR");

console.log(englishLower);
console.log(turkishLower);
~~~

Test cần xác minh kết quả theo runtime và dữ liệu Unicode/ICU được triển khai. Không biến ví dụ này thành quy tắc tạo khóa tài khoản cho mọi ngôn ngữ. Hãy lưu các test case cụ thể cho từng locale được sản phẩm hỗ trợ và chạy chúng trong môi trường production-like.

### Sắp xếp và so sánh chuỗi

Intl.Collator cung cấp phép so sánh và sắp xếp theo locale. Các tùy chọn như sensitivity, numeric và caseFirst có thể làm thay đổi thứ tự hoặc việc hai chuỗi được coi là tương đương trong phép sắp xếp.

~~~js
const collator = new Intl.Collator("vi-VN", {
  usage: "sort",
  sensitivity: "base",
  numeric: true
});

const sortedNames = names.toSorted((a, b) => collator.compare(a, b));
~~~

Collation phục vụ hiển thị và tìm kiếm theo ngôn ngữ. Khi sensitivity bỏ qua khác biệt về dấu hoặc hoa/thường, hai chuỗi có thể được so sánh như tương đương trong thao tác sắp xếp dù code point khác nhau. Không dùng kết quả collator.compare trả về 0 làm bằng chứng hai tài khoản, đường dẫn hoặc quyền sở hữu là cùng một định danh.

Kiểm thử nên bao gồm:

- Chuỗi có và không có dấu.
- Chữ hoa/thường.
- Chuỗi có chữ số nằm trong tên, ví dụ file2 và file10, với numeric bật/tắt.
- Các cặp chuỗi có thứ tự khác nhau giữa locale.
- Các mức sensitivity khác nhau.
- Tính ổn định của kết quả khi chạy trên các worker có cùng cấu hình.

### Định dạng số, ngày và tiền tệ

Locale ảnh hưởng tới dấu thập phân, dấu phân nhóm, thứ tự ngày/tháng/năm, tên tháng và cách hiển thị tiền tệ. Ví dụ, chuỗi 1,234 có thể được hiểu hoặc hiển thị khác nhau theo locale và quy ước sản phẩm. Một ngày dạng 03/04/2026 có thể không rõ là ngày 3 tháng 4 hay ngày 4 tháng 3.

Không dùng chuỗi số/ngày đã định dạng cho giao diện làm định dạng trao đổi dữ liệu hoặc input bảo mật. API nên dùng kiểu dữ liệu và định dạng wire ổn định, chẳng hạn JSON number khi miền giá trị phù hợp hoặc timestamp/ISO date theo hợp đồng. Khi nhận dữ liệu từ người dùng, parse theo locale đã chọn và xác thực miền giá trị; không đoán locale từ dấu phân cách.

Dùng Intl.NumberFormat và Intl.DateTimeFormat để hiển thị, nhưng không parse ngược output của chúng bằng cách loại bỏ dấu phẩy hoặc dấu chấm một cách đơn giản. Việc parse phải dùng parser có quy tắc locale được xác định và kiểm tra rõ ràng.

## 5. Bốn normalization form cần phân biệt

Unicode định nghĩa bốn normalization form phổ biến:

| Form | Ý nghĩa | Tác động chính |
|---|---|---|
| **NFC** | Canonical Composition | Phân rã canonical rồi kết hợp về dạng chuẩn khi có thể. |
| **NFD** | Canonical Decomposition | Phân rã các ký tự thành chuỗi tương đương canonical. |
| **NFKC** | Compatibility Composition | Áp dụng compatibility decomposition rồi kết hợp. |
| **NFKD** | Compatibility Decomposition | Phân rã cả tương đương canonical và compatibility. |

### Canonical equivalence: NFC và NFD

Một chữ có dấu có thể được biểu diễn bằng một code point dựng sẵn hoặc bằng chữ cơ sở cộng dấu kết hợp. Ví dụ, chữ é có thể là ký tự U+00E9 hoặc chuỗi U+0065 U+0301. Hai dạng có thể hiển thị giống nhau và tương đương canonical, nhưng byte UTF-8 và chuỗi code point khác nhau.

NFC đưa các dạng canonical tương đương về dạng kết hợp khi có thể. NFD đưa chúng về dạng phân rã. Chọn NFC thường thuận tiện cho lưu trữ và so sánh văn bản, nhưng điều quan trọng là toàn hệ thống phải thống nhất chính sách.

Ví dụ:

~~~js
const composed = "\u00E9";
const decomposed = "e\u0301";

console.log(composed === decomposed); // false
console.log(composed.normalize("NFC") === decomposed.normalize("NFC")); // true
console.log(composed.normalize("NFD") === decomposed.normalize("NFD")); // true
~~~

Kiểm thử cần so sánh cả chuỗi gốc, code point, byte UTF-8 và kết quả sau normalization. Chỉ nhìn hai chuỗi trên màn hình không đủ để xác nhận chúng có cùng biểu diễn.

### Compatibility equivalence: NFKC và NFKD

NFKC và NFKD còn xử lý các dạng tương đương compatibility. Ví dụ, ký tự full-width hoặc một số dạng ligature có thể được đưa về chuỗi ký tự tương thích thông thường. Điều này có thể hữu ích cho một số loại định danh hoặc tìm kiếm, nhưng cũng có thể làm mất phân biệt có ý nghĩa trong văn bản.

Ví dụ, chữ A full-width và chữ A ASCII có thể được đưa về cùng dạng bởi compatibility normalization:

~~~js
const fullWidthA = "\uFF21";
const asciiA = "A";

console.log(fullWidthA.normalize("NFKC") === asciiA.normalize("NFKC"));
~~~

Không mặc định dùng NFKC cho mọi nội dung. Với văn bản tự do, tên hiển thị, nội dung pháp lý hoặc dữ liệu mà kiểu chữ có ý nghĩa, compatibility normalization có thể làm thay đổi cách biểu diễn mà người dùng mong muốn. Chính sách phải được chọn theo trường dữ liệu và yêu cầu nghiệp vụ.

Normalization cũng không loại bỏ mọi ký tự gây nhầm lẫn. Các ký tự thuộc nhiều script có thể nhìn giống nhau nhưng không tương đương Unicode. Bidi control, ký tự zero-width và default-ignorable characters cũng cần chính sách riêng; NFC/NFKC không phải bộ lọc tổng quát cho các nhóm này.

## 6. Chọn normalization policy theo loại dữ liệu

Không nên áp dụng một phép biến đổi duy nhất cho tất cả trường dữ liệu. Hãy phân loại dữ liệu trước khi chọn form:

| Loại dữ liệu | Cách tiếp cận thường phù hợp | Lưu ý |
|---|---|---|
| Văn bản hiển thị thông thường | Có thể giữ nguyên nội dung gốc; chuẩn hóa NFC nếu sản phẩm cần biểu diễn thống nhất. | Không làm mất cách viết người dùng mong muốn. |
| Username/identifier | Định nghĩa normalization, case policy và uniqueness key rõ ràng; thường cân nhắc NFC kết hợp quy tắc so sánh được đặc tả. | Tính uniqueness sau khi canonicalize; giữ display value riêng nếu cần. |
| Password | Không tự ý normalize. | Thay đổi đầu vào có thể khiến mật khẩu cũ không đăng nhập được; mọi chính sách phải được công bố và áp dụng nhất quán từ đầu. |
| Token, API key, chữ ký, hash input và dữ liệu nhị phân | Giữ nguyên byte theo đặc tả. | Không normalize hoặc đổi encoding ngoài quy trình xác minh đã định nghĩa. |
| Tên tệp và đường dẫn | Xác định hành vi của filesystem, nền tảng và storage; canonicalize path theo API chuyên dụng. | Unicode normalization không thay thế chống path traversal hoặc kiểm soát symlink. |
| URL/domain | Parse theo URL/IDNA rules của thư viện phù hợp. | Không tự normalize từng phần bằng một phép Unicode chung; hostname cần quy tắc IDNA riêng. |
| Nội dung CSV/import | Chọn normalization cho từng cột theo schema. | Không thay đổi toàn bộ file trước khi parser hiểu cấu trúc và quote. |

Đối với username, cần phân biệt giá trị hiển thị với khóa định danh. Có thể lưu tên gốc để hiển thị và một khóa canonical để tra cứu/kiểm tra trùng. Khóa canonical phải được tạo theo một chính sách cố định, sau đó được dùng nhất quán ở đăng ký, đăng nhập, đổi tên, tìm kiếm và kiểm tra uniqueness.

Ví dụ pseudocode:

~~~js
function makeUsernameKey(input) {
  const normalized = input.normalize("NFC");

  // Pseudocode: dùng thư viện Unicode case folding đã chọn.
  const folded = unicodeCaseFold(normalized);

  return folded;
}
~~~

unicodeCaseFold ở đây là hàm giả định từ thư viện được chọn, không phải API built-in của JavaScript. Sản phẩm cần định nghĩa rõ có cho phép Unicode trong username không, có phân biệt hoa/thường không, và xử lý ký tự không được hỗ trợ ra sao. Database cần unique constraint trên khóa canonical để hai request đăng ký đồng thời không tạo được hai tài khoản có cùng khóa.

Không áp dụng case folding cho password hoặc token. Nếu password policy coi các chuỗi khác nhau là khác nhau, mọi byte/ký tự đầu vào cần được xử lý nhất quán trong quá trình xác minh hash. Không thay đổi normalization policy sau khi đã có tài khoản mà không có kế hoạch migration và xử lý tương thích.

## 7. Thứ tự xử lý: decode, normalize, validate và sử dụng

Thứ tự biến đổi cần được xác định theo giao thức và kiểu dữ liệu. Một quy trình tổng quát cho trường văn bản có thể là:

1. Nhận byte và giải mã bằng encoding được quy định, thường là UTF-8 cho giao thức web.
2. Từ chối chuỗi byte không hợp lệ nếu hợp đồng yêu cầu văn bản UTF-8 hợp lệ; không âm thầm thay byte lỗi bằng ký tự thay thế trong định danh.
3. Parse cấu trúc của giao thức trước khi xử lý giá trị bên trong, ví dụ parse JSON hoặc CSV bằng parser đúng định dạng.
4. Áp dụng normalization được chính sách trường dữ liệu yêu cầu.
5. Validate kiểu, độ dài, ký tự và allowlist trên dạng đã chuẩn hóa nếu chính sách quy định so sánh theo dạng canonical.
6. Kiểm tra uniqueness và authorization bằng khóa định danh nhất quán.
7. Lưu dữ liệu gốc hoặc dạng chuẩn theo thiết kế; ghi rõ dạng nào là nguồn sự thật.
8. Khi xuất, encode theo đúng ngữ cảnh HTML, JavaScript, URL, JSON hoặc định dạng đích.

Không normalize toàn bộ raw request trước khi parse. Làm vậy có thể thay đổi dấu phân cách hoặc nội dung mà parser cần hiểu theo đặc tả. Không decode lặp một giá trị chỉ vì nó vẫn còn ký tự phần trăm hoặc escape. Mỗi giao thức cần có đúng số lần decode theo đặc tả, rồi mới canonicalize giá trị đã parse.

Normalization không thay thế validation. Một chuỗi sau NFC vẫn có thể chứa ký tự điều khiển, ký tự ngoài allowlist hoặc nội dung không phù hợp nghiệp vụ. Normalization cũng không thay thế output encoding: văn bản đã chuẩn hóa vẫn phải được encode khi đưa vào HTML hoặc ngữ cảnh khác.

## 8. Bộ kiểm thử normalization form

Một bộ kiểm thử tốt cần có dữ liệu đại diện cho các dạng canonical và compatibility, đồng thời kiểm tra các thuộc tính của thuật toán.

### Các cặp và nhóm dữ liệu cần có

- Ký tự dựng sẵn so với chữ cơ sở cộng combining mark.
- Một chuỗi có nhiều combining mark theo thứ tự canonical khác nhau.
- Chữ có dấu trong các ngôn ngữ được sản phẩm hỗ trợ.
- Hangul dạng syllable dựng sẵn và dạng Jamo tương đương.
- Full-width Latin/digit so với dạng ASCII.
- Ligature và ký tự compatibility khi nghiệp vụ có xử lý NFKC/NFKD.
- Chuỗi chứa emoji, variation selector, skin-tone modifier và ZWJ sequence để xác nhận normalization không bị nhầm với grapheme segmentation.
- Ký tự từ nhiều script nhìn gần giống nhau để kiểm tra chính sách phát hiện confusable.
- Bidi controls, zero-width và default-ignorable characters để kiểm tra chính sách cho nhóm ký tự riêng.

### Các thuộc tính cần xác minh

**Idempotence:** chuẩn hóa một chuỗi hai lần theo cùng form phải cho kết quả giống chuẩn hóa một lần.

~~~js
function assertIdempotent(value, form) {
  const once = value.normalize(form);
  const twice = once.normalize(form);

  if (once !== twice) {
    throw new Error("NORMALIZATION_NOT_IDEMPOTENT");
  }
}
~~~

**Canonical equivalence:** các chuỗi được xác định là tương đương canonical phải có cùng kết quả sau NFC hoặc NFD.

**Compatibility behavior:** chỉ những trường được chính sách cho phép mới dùng NFKC/NFKD; test cần xác minh các khác biệt có ý nghĩa không bị gộp ngoài dự kiến.

**Round-trip lưu trữ:** giá trị sau khi lưu database, truyền qua API, cache và message queue phải giữ đúng dạng đã chọn hoặc có thể tái tạo khóa canonical nhất quán.

**Giới hạn độ dài:** kiểm tra byte, code point và grapheme cluster theo đúng loại giới hạn. Normalization có thể thay đổi số code point hoặc byte; validation cần chạy ở vị trí được chính sách quy định và giới hạn cả trước lẫn sau biến đổi khi cần bảo vệ tài nguyên.

**Không thay đổi dữ liệu opaque:** token, password và chữ ký phải giữ nguyên theo hợp đồng; test xác minh pipeline không vô tình normalize hoặc chuyển đổi chúng.

## 9. Bộ kiểm thử locale

Locale test nên có ma trận giữa ngôn ngữ, loại thao tác, cấu hình runtime và dữ liệu đầu vào.

| Nhóm test | Dữ liệu hoặc tình huống | Điều cần xác minh |
|---|---|---|
| Locale selection | vi-VN, en-US, tr-TR, tag không hợp lệ, locale không hỗ trợ. | Canonicalization, allowlist locale và fallback nhất quán. |
| Case mapping | Chữ I/dotted I, chữ sigma, chuỗi có phép chuyển nhiều code point. | Kết quả theo locale rõ ràng; không dùng phép biến đổi mặc định làm khóa định danh. |
| Collation | Tên có dấu, không dấu, chữ hoa/thường, chuỗi số. | Thứ tự theo locale và tùy chọn collator đã cấu hình. |
| Number/date formatting | Dấu thập phân, phân nhóm, ngày tháng mơ hồ, múi giờ. | Hiển thị đúng locale; parse input theo hợp đồng đã chọn. |
| Fallback | User locale khác tenant locale hoặc locale mặc định hệ thống. | Thứ tự ưu tiên và fallback không phụ thuộc máy chạy. |
| Runtime consistency | Web server, worker, container và database dùng môi trường khác nhau. | Cùng chính sách và dữ liệu locale/Unicode được triển khai. |
| Locale spoofing/input | Header chứa tag lạ, nhiều tag hoặc malformed value. | Parser an toàn, giới hạn kích thước header và chỉ chọn locale được hỗ trợ. |

Nên kiểm thử các locale mà sản phẩm thực sự hỗ trợ, đồng thời thêm một số locale có quy tắc đặc biệt để phát hiện phụ thuộc ngầm. Nếu hệ thống chỉ hỗ trợ tiếng Việt và tiếng Anh, vẫn nên kiểm tra runtime với một locale như tr-TR để bảo đảm mã bảo mật không vô tình dùng locale mặc định. Các test đặc thù chỉ là kiểm tra tính độc lập của logic; không có nghĩa sản phẩm phải bật locale đó cho người dùng.

## 10. Database, cache và phân tán: giữ một chính sách duy nhất

Lỗi normalization thường xuất hiện khi các thành phần dùng quy tắc khác nhau. Ví dụ, API tạo khóa bằng NFC, database dùng collation riêng, cache dùng byte gốc và service đăng nhập lại chuyển chữ thường theo locale mặc định. Cùng một username có thể được coi là một tài khoản ở nơi này nhưng là hai giá trị khác nhau ở nơi khác.

Hãy xác định một thành phần hoặc thư viện chuẩn chịu trách nhiệm tạo canonical key. Tất cả thao tác tạo, tra cứu, đổi tên và kiểm tra trùng phải dùng cùng chính sách. Không dựa vào collation ngầm của database nếu chưa hiểu chính xác quy tắc Unicode và phiên bản được dùng.

Các kiểm soát nên có:

- Lưu riêng giá trị hiển thị và khóa canonical nếu sản phẩm cần giữ nguyên cách người dùng nhập.
- Tạo unique constraint trên khóa canonical, không chỉ kiểm tra trùng ở tầng ứng dụng.
- Dùng cùng hàm tạo key trong đăng ký, đăng nhập, đổi tên và các service liên quan.
- Đảm bảo cache key và message key dùng dạng định danh đã được quy định.
- Khi đổi thư viện hoặc phiên bản Unicode/ICU, kiểm tra xem kết quả case folding/collation có thay đổi không.
- Lập kế hoạch migration nếu chính sách mới làm hai khóa trước đây khác nhau trở thành một, hoặc ngược lại.
- Tránh để service A normalize NFC trong khi service B áp dụng NFKC mà không có hợp đồng chung.

Một migration có thể phát hiện xung đột khóa trước khi áp dụng unique constraint mới. Không tự động gộp tài khoản hoặc tài nguyên chỉ vì khóa canonical mới trùng nhau; cần quy trình xác minh quyền sở hữu và xử lý nghiệp vụ.

## 11. Kiểm thử bảo mật với Unicode confusables và ký tự đặc biệt

Normalization không giải quyết mọi vấn đề về ký tự nhìn giống nhau. Ví dụ, chữ Latin và chữ Cyrillic có thể có hình dạng gần giống nhưng là code point khác nhau. Một attacker có thể tạo tên hiển thị hoặc hostname khiến người xem nhầm với một định danh hợp lệ.

Các kiểm thử bổ sung có thể bao gồm:

- **Mixed-script:** định danh trộn nhiều script không cần thiết theo chính sách sản phẩm.
- **Confusables:** ký tự nhìn giống nhau nhưng không tương đương canonical.
- **Bidi controls:** ký tự điều khiển hướng hiển thị làm thay đổi thứ tự nhìn thấy trong log hoặc giao diện.
- **Default-ignorable/zero-width:** ký tự không dễ nhận thấy nhưng có thể ảnh hưởng so sánh hoặc hiển thị.
- **Combining marks:** dấu kết hợp bất thường hoặc chuỗi có quá nhiều dấu làm tăng độ phức tạp hiển thị.
- **Length expansion:** chuỗi có số code point, byte hoặc grapheme khác nhau trước và sau normalization/case folding.

Nếu sản phẩm cần phát hiện confusable, dùng thư viện hoặc dữ liệu Unicode chuyên dụng và xác định hành động phù hợp như cảnh báo, hạn chế script, yêu cầu xác minh hoặc hiển thị tên miền ở dạng an toàn. Không tự xóa mọi ký tự ngoài ASCII: điều đó có thể loại bỏ tên hợp lệ và không thay thế được chính sách định danh.

Khi hiển thị nội dung không tin cậy trong log hoặc giao diện quản trị, cần thể hiện ký tự điều khiển và hướng văn bản một cách an toàn. Dữ liệu đã qua normalization vẫn có thể chứa bidi controls hoặc ký tự gây nhầm lẫn; output encoding và kiểm soát hiển thị vẫn cần thiết.

## 12. Ví dụ kiểm thử tích hợp

Giả sử ứng dụng có username Unicode, lưu trong database và dùng để đăng nhập. Chính sách sản phẩm quy định username được chuẩn hóa NFC và so sánh không phân biệt hoa/thường bằng Unicode case folding đã chọn. Tên hiển thị được giữ nguyên như người dùng nhập. Password không bị normalize.

Một bộ test tích hợp có thể thực hiện:

1. Đăng ký username ở dạng dựng sẵn.
2. Thử đăng ký cùng username ở dạng decomposed tương đương canonical.
3. Xác minh khóa canonical giống nhau và unique constraint từ chối bản ghi trùng.
4. Đăng nhập bằng hai dạng input; xác minh cả hai đi qua cùng hàm tạo khóa.
5. Đổi locale trình duyệt và locale mặc định của worker; xác minh khóa không thay đổi.
6. Đổi tên hiển thị với dấu và ký tự Unicode; xác minh dữ liệu hiển thị được giữ theo chính sách.
7. Xác minh password không bị normalize hoặc case-fold.
8. Chạy cùng bộ test trên database, cache và service xác thực để phát hiện khác biệt.

Pseudocode cho kiểm thử hai dạng canonical tương đương:

~~~js
const formA = "\u00E9";
const formB = "e\u0301";

const keyA = makeUsernameKey(formA);
const keyB = makeUsernameKey(formB);

if (keyA !== keyB) {
  throw new Error("CANONICAL_USERNAME_KEY_MISMATCH");
}
~~~

Bộ test cũng cần trường hợp mà sản phẩm chủ ý coi hai chuỗi là khác nhau, đặc biệt khi cân nhắc NFKC hoặc case folding. Mục tiêu là xác minh chính sách đã chọn, không ép mọi chuỗi nhìn giống nhau thành cùng một định danh.

## 13. Checklist kiểm thử và triển khai

- [ ] Đã phân biệt encoding, locale, normalization, case mapping, collation và grapheme segmentation.
- [ ] Locale được chọn từ nguồn có kiểm soát, parse theo BCP 47 và đối chiếu với danh sách hỗ trợ.
- [ ] Fallback locale xác định rõ và không phụ thuộc locale mặc định của máy.
- [ ] Các phép chuyển chữ/sắp xếp được kiểm thử với locale đặc biệt và cấu hình tường minh.
- [ ] Định dạng số/ngày hiển thị theo locale nhưng API dùng wire format ổn định.
- [ ] Đã chọn normalization form theo từng loại trường; không áp dụng NFKC/NFKD đại trà.
- [ ] Có test NFC/NFD cho canonical equivalence và NFKC/NFKD cho compatibility behavior.
- [ ] Kiểm tra idempotence, độ dài byte/code point/grapheme và dữ liệu lỗi encoding.
- [ ] Password, token, chữ ký và dữ liệu opaque không bị biến đổi ngoài đặc tả.
- [ ] Username/identifier có chính sách canonical key, case policy và unique constraint nhất quán.
- [ ] Database, cache, API, queue và worker dùng cùng chính sách normalization.
- [ ] Có test mixed-script, confusables, bidi controls, zero-width và default-ignorable characters khi phù hợp.
- [ ] Có kế hoạch rà soát xung đột và migration khi thay đổi Unicode/ICU hoặc normalization policy.
- [ ] Output encoding và hiển thị log vẫn được áp dụng sau normalization.

## 14. Kết luận

Kiểm thử locale và normalization form giúp bảo đảm cùng một dữ liệu được diễn giải, so sánh và lưu trữ nhất quán giữa các thành phần. Hãy xác định locale tường minh, giới hạn locale được hỗ trợ, tách hành vi hiển thị khỏi logic bảo mật, chọn NFC/NFD/NFKC/NFKD theo ý nghĩa từng trường và kiểm tra các cặp chuỗi tương đương. Với định danh, cần có canonical key và quy tắc uniqueness thống nhất qua database, cache và service; với password, token và dữ liệu opaque, giữ nguyên theo hợp đồng. Cuối cùng, kiểm thử cả confusables và ký tự điều khiển vì normalization không loại bỏ mọi rủi ro Unicode.
