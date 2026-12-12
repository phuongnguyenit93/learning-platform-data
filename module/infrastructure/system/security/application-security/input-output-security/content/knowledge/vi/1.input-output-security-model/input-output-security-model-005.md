# Mục tiêu là giữ dữ liệu ở dạng dữ liệu thay vì mã lệnh

Bài học thuộc phạm vi `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, trong chương **Mô hình Input Output Security**. Mục tiêu của phạm vi này là thiết kế kiểm soát cho dữ liệu không tin cậy khi đi vào và đi ra khỏi ứng dụng. Ta cần phân biệt rõ **input validation**, **canonicalization**, **sanitization** và **output encoding** theo đúng ngữ cảnh HTML, JavaScript, URL hoặc JSON. Các kiểm soát này giúp giảm nguy cơ injection và XSS, xử lý tệp tải lên an toàn, đồng thời hạn chế rò rỉ dữ liệu qua log, API và shell.

Nguyên tắc xuyên suốt là: **dữ liệu do người dùng hoặc hệ thống bên ngoài cung cấp phải tiếp tục được xử lý như dữ liệu, không được vô tình trở thành cú pháp hay lệnh có quyền thực thi**. Một chuỗi ký tự có thể vô hại trong văn bản thuần nhưng nguy hiểm khi được ghép vào câu SQL, lệnh shell, mã JavaScript hoặc thuộc tính HTML. Vì vậy, không có một hàm “làm sạch đầu vào” dùng được cho mọi nơi. Kiểm soát phải gắn với nơi dữ liệu được sử dụng.

## 1. Theo dõi dữ liệu qua ranh giới tin cậy

Ứng dụng thường nhận dữ liệu từ biểu mẫu, URL, cookie, webhook, tệp tải lên, hàng đợi thông điệp, cơ sở dữ liệu hoặc dịch vụ bên thứ ba. Dữ liệu đã lưu trong cơ sở dữ liệu cũng có thể trở nên không tin cậy: nó có thể được tạo từ một phiên bản ứng dụng cũ, được nhập từ nguồn ngoài hoặc bị sửa bởi tài khoản có quyền thấp hơn.

Hãy coi dữ liệu là không tin cậy khi nó vượt qua ranh giới mà ứng dụng không kiểm soát hoàn toàn. Gắn nhãn “đã lưu trong database” hoặc “đã qua frontend” không làm dữ liệu trở nên an toàn. Frontend validation chủ yếu cải thiện trải nghiệm; máy chủ vẫn phải kiểm tra mọi quy tắc bảo mật và nghiệp vụ.

Một luồng xử lý điển hình gồm các bước sau:

1. **Tiếp nhận và phân tích cú pháp:** giới hạn kích thước request, kiểm tra kiểu nội dung, dùng parser phù hợp và từ chối cấu trúc sai.
2. **Chuẩn hóa biểu diễn:** chuyển dữ liệu về dạng chuẩn mà ứng dụng thống nhất sử dụng, tránh nhiều cách biểu diễn cho cùng một giá trị.
3. **Xác thực:** kiểm tra kiểu, độ dài, miền giá trị, định dạng và quy tắc nghiệp vụ trên biểu diễn đã chuẩn hóa.
4. **Xử lý bằng API an toàn:** dùng tham số truy vấn, API filesystem và API tiến trình tách biệt dữ liệu khỏi cú pháp lệnh.
5. **Xuất dữ liệu theo ngữ cảnh:** serialize dữ liệu đúng định dạng và encode tại điểm đưa dữ liệu vào HTML, JavaScript, URL hoặc một ngữ cảnh có cú pháp khác.
6. **Giới hạn và ghi nhận:** áp dụng quyền tối thiểu, giới hạn tài nguyên, ghi log có cấu trúc và loại bỏ bí mật khỏi log.

Các bước này bổ trợ cho nhau. Validation không thay thế output encoding; output encoding không thay thế parameterized query; sanitization HTML không làm một chuỗi an toàn để chạy trong shell.

## 2. Phân biệt bốn kỹ thuật cốt lõi

| Kỹ thuật | Câu hỏi cần trả lời | Mục đích | Ví dụ |
|---|---|---|---|
| Input validation | Giá trị này có được phép theo hợp đồng dữ liệu và nghiệp vụ không? | Chấp nhận dữ liệu đúng kiểu, đúng miền, đúng giới hạn | Tuổi là số nguyên trong miền cho phép; mã quốc gia thuộc danh sách hỗ trợ |
| Canonicalization | Có nhiều cách biểu diễn cùng một giá trị không? | Đưa dữ liệu về biểu diễn chuẩn trước khi so sánh hoặc kiểm tra | Chuẩn hóa Unicode NFC; giải mã URL đúng một lần tại ranh giới parser |
| Sanitization | Nếu cần giữ một phần nội dung có cấu trúc, phần nào được phép tồn tại? | Loại bỏ hoặc biến đổi cấu trúc không được cho phép theo một chính sách cụ thể | Cho phép một tập thẻ HTML định dạng văn bản bằng HTML sanitizer |
| Output encoding | Dữ liệu sắp được đặt vào vị trí cú pháp nào? | Khiến ký tự dữ liệu không bị trình thông dịch hiểu thành cú pháp | Encode văn bản khi render vào HTML text node |

### Input validation: kiểm tra hợp đồng dữ liệu

Validation xác định dữ liệu có phù hợp với yêu cầu của trường và nghiệp vụ hay không. Nên ưu tiên **allowlist**: mô tả rõ kiểu, định dạng, độ dài, miền giá trị và tập lựa chọn hợp lệ. Denylist thường bỏ sót biến thể mới và khó bao phủ hết cách biểu diễn của dữ liệu độc hại.

Ví dụ, trường `displayName` có thể chấp nhận chuỗi Unicode dài tối đa 80 code point, không chứa ký tự điều khiển và không chỉ gồm khoảng trắng. Trường `role` nên nhận một giá trị trong tập vai trò máy chủ hỗ trợ, thay vì tin vào tên vai trò do client gửi. Với số tiền, cần kiểm tra kiểu số, độ chính xác, giới hạn và đơn vị; không nên nhận một chuỗi tùy ý rồi ép kiểu một cách âm thầm.

Validation nên kiểm tra cả cấu trúc lẫn ngữ nghĩa. Một địa chỉ email đúng hình thức chưa chứng minh người gửi sở hữu địa chỉ đó. Một mã sản phẩm hợp lệ về định dạng vẫn cần được kiểm tra quyền truy cập và trạng thái tồn tại. Quy tắc quyền hạn phải được thực thi ở máy chủ, trên tài nguyên và hành động cụ thể.

Ví dụ minh họa bằng JavaScript:

```js
function validateDisplayName(value) {
  if (typeof value !== "string") {
    throw new Error("displayName phải là chuỗi");
  }

  // Giới hạn sớm để tránh xử lý một đầu vào quá lớn.
  if (value.length > 256) {
    throw new Error("displayName vượt giới hạn đầu vào");
  }

  const normalized = value.normalize("NFC").trim();
  const hasControlCharacter = /[\u0000-\u001F\u007F]/u.test(normalized);

  const codePointLength = Array.from(normalized).length;

  if (
    codePointLength < 1 ||
    codePointLength > 80 ||
    hasControlCharacter
  ) {
    throw new Error("displayName không hợp lệ");
  }

  return normalized;
}
```

Đây chỉ là ví dụ cho một trường cụ thể. Quy tắc ký tự phải phù hợp với ngôn ngữ và nghiệp vụ thực tế; không nên áp dụng một biểu thức chính quy hạn chế chữ cái ASCII cho tên người dùng quốc tế. Cũng không nên dùng validation để loại bỏ mọi ký tự đặc biệt một cách máy móc: dấu nháy, dấu `<` hoặc dấu `&` có thể là dữ liệu hợp lệ trong một số trường. Chúng cần được xử lý an toàn ở nơi sử dụng.

### Canonicalization: thống nhất cách biểu diễn

Hai chuỗi có thể nhìn giống nhau nhưng có biểu diễn byte hoặc code point khác nhau. Một đường dẫn có thể được mã hóa URL, chứa dấu chấm hoặc dấu phân cách theo nhiều dạng. Nếu bộ lọc kiểm tra một dạng nhưng thành phần phía sau diễn giải một dạng khác, kẻ tấn công có thể vượt qua kiểm soát.

Canonicalization chuyển dữ liệu về dạng chuẩn trước khi áp dụng các phép so sánh và quy tắc liên quan. Ví dụ:

- Chuẩn hóa Unicode theo chính sách nhất quán, chẳng hạn NFC, khi nghiệp vụ cần so sánh chuỗi Unicode.
- Phân tích URL bằng thư viện URL thay vì tự tách chuỗi; giải mã đúng một lần tại ranh giới chịu trách nhiệm giải mã.
- Chuẩn hóa đường dẫn bằng API filesystem trước khi xác minh đường dẫn nằm trong thư mục được phép.
- Chuẩn hóa chữ hoa/chữ thường chỉ khi ngữ nghĩa của trường quy định việc so sánh không phân biệt hoa thường.

Thứ tự xử lý cần được thiết kế rõ. Có thể kiểm tra kích thước thô trước để giới hạn tài nguyên, sau đó canonicalize, rồi validation trên giá trị chuẩn hóa. Không giải mã lặp lại một giá trị qua nhiều tầng. Ví dụ, nếu tầng proxy đã giải mã URL, tầng ứng dụng không nên tự giải mã lần nữa theo một quy tắc khác. Việc giải mã hai lần có thể biến một chuỗi tưởng như vô hại thành dấu phân cách hoặc đoạn đường dẫn có ý nghĩa đặc biệt.

Canonicalization không đồng nghĩa với sanitization. Chuẩn hóa Unicode không xóa mã HTML; chuẩn hóa đường dẫn không chứng minh người dùng có quyền đọc tệp; chuyển chữ thường không làm một câu SQL an toàn. Sau khi chuẩn hóa, ứng dụng vẫn phải validation và dùng API an toàn.

### Sanitization: giữ nội dung có cấu trúc theo chính sách

Sanitization phù hợp khi sản phẩm chủ động cho phép người dùng cung cấp một phần nội dung có cấu trúc, ví dụ bài viết có định dạng đậm, liên kết hoặc danh sách. Thay vì tự viết regex để xóa chuỗi đáng ngờ, hãy dùng thư viện sanitizer được duy trì, có khả năng phân tích HTML thành cây cú pháp và áp dụng allowlist cho thẻ, thuộc tính và giao thức URL.

Chính sách sanitizer cần xác định rõ:

- Những thẻ được phép, chẳng hạn `p`, `strong`, `em` và `ul`.
- Những thuộc tính được phép trên từng thẻ; không cho phép thuộc tính sự kiện như `onerror` hoặc `onclick`.
- Giao thức URL được chấp nhận; loại bỏ các giao thức thực thi hoặc không phù hợp với sản phẩm.
- Cách xử lý nội dung lỗi cú pháp, phần tử lồng nhau bất thường và thuộc tính không nhận diện.
- Cách cập nhật thư viện và kiểm thử khi chính sách thay đổi.

Ví dụ dùng DOMPurify ở phía trình duyệt cho nội dung HTML giàu định dạng:

```js
const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href", "title"]
});

contentElement.innerHTML = cleanHtml;
```

Ví dụ này giả định ứng dụng đã cấu hình và cập nhật DOMPurify phù hợp với môi trường triển khai. Cần kiểm tra chính sách URL và cấu hình thư viện theo tài liệu của phiên bản đang dùng. Chỉ đưa kết quả sanitizer vào đúng ngữ cảnh HTML mà thư viện hỗ trợ. Không dùng `cleanHtml` làm câu SQL, JavaScript, lệnh shell hoặc nội dung URL tùy ý.

Nếu sản phẩm chỉ cần hiển thị văn bản, hãy giữ văn bản ở dạng văn bản và dùng `textContent` hoặc cơ chế auto-escape của template engine. Sanitization làm tăng độ phức tạp vì ứng dụng phải duy trì một ngôn ngữ con được phép; chỉ nên dùng khi thật sự cần hỗ trợ nội dung có định dạng.

### Output encoding: bảo vệ theo ngữ cảnh đích

Output encoding chuyển các ký tự có ý nghĩa cú pháp thành dạng mà trình thông dịch đích hiểu là dữ liệu. Việc encode phải diễn ra sát điểm xuất dữ liệu, sau khi ứng dụng đã xác định chính xác ngữ cảnh. Cùng một chuỗi có thể cần cách encode khác nhau ở HTML text, thuộc tính HTML, JavaScript, URL hoặc JSON.

Không tự viết một hàm escape chung rồi dùng cho mọi ngữ cảnh. Hãy dùng template engine và thư viện có khả năng encode theo ngữ cảnh, hoặc API trình duyệt tránh ghép chuỗi mã nguồn.

## 3. Chọn cách xử lý theo ngữ cảnh đầu ra

### HTML text và thuộc tính HTML

Khi hiển thị dữ liệu như tên, bình luận hoặc tiêu đề trong nội dung HTML, hãy để template engine tự động escape và không tắt chế độ escape cho dữ liệu không tin cậy. Trong DOM, `textContent` đưa chuỗi vào text node mà không phân tích nó như HTML:

```js
nameElement.textContent = userSuppliedName;
```

Nếu cần gán giá trị vào một thuộc tính HTML, hãy dùng thuộc tính cố định và API DOM phù hợp. Không tạo tên thuộc tính từ dữ liệu không tin cậy, không gán dữ liệu vào các thuộc tính xử lý sự kiện như `onclick`, và không ghép chuỗi để tạo thẻ HTML. Khi dùng template, phải bảo đảm dữ liệu nằm trong một thuộc tính được quote và được encode đúng ngữ cảnh thuộc tính.

Ví dụ nguy hiểm là nối trực tiếp tên người dùng vào chuỗi markup rồi gán vào `innerHTML`. Ký tự vốn là dữ liệu có thể đóng thuộc tính hoặc tạo phần tử mới, khiến trình duyệt phân tích nó thành cấu trúc thực thi. Với văn bản thông thường, `textContent` là lựa chọn đơn giản và an toàn hơn.

### JavaScript

Không nối dữ liệu người dùng vào mã JavaScript, biểu thức, tên biến hoặc đoạn script nội tuyến. Cách ưu tiên là tải dữ liệu qua API JSON rồi xử lý như giá trị JavaScript:

```js
const response = await fetch("/api/profile");
if (!response.ok) {
  throw new Error("Không tải được hồ sơ");
}

const profile = await response.json();
nameElement.textContent = profile.displayName;
```

`JSON.stringify()` tạo JSON hợp lệ, nhưng việc chèn kết quả trực tiếp vào thẻ `<script>` vẫn cần xử lý đặc thù của parser HTML. Chuỗi `</script>` có thể kết thúc phần tử script ở tầng HTML ngay cả khi nó xuất hiện bên trong một chuỗi JavaScript. Vì vậy, tránh nhúng dữ liệu không tin cậy vào script nội tuyến. Nếu kiến trúc bắt buộc phải nhúng, dùng serializer được thiết kế riêng cho ngữ cảnh HTML-script và đã được kiểm chứng; không tự ghép `JSON.stringify()` rồi coi đó là đủ.

### URL và thuộc tính điều hướng

URL có nhiều thành phần với quy tắc mã hóa khác nhau. Hãy dùng API URL để tạo URL và encode từng query parameter, thay vì encode hoặc nối cả chuỗi URL bằng một hàm tùy tiện:

```js
const target = new URL("/search", window.location.origin);
target.searchParams.set("q", userSearchTerm);
searchLink.href = target.toString();
```

Nếu người dùng được phép cung cấp URL đích, cần kiểm tra `protocol` và có thể cả `origin` hoặc hostname theo allowlist của sản phẩm. Chỉ encode ký tự không đủ để ngăn open redirect hoặc URL dùng giao thức nguy hiểm. Ví dụ, một URL có thể hợp lệ về cú pháp nhưng không được phép điều hướng ra ngoài miền tin cậy. Nếu URL được chèn vào HTML dạng chuỗi, vẫn phải encode nó theo ngữ cảnh thuộc tính HTML sau khi đã kiểm tra chính sách URL.

### JSON

Khi trả dữ liệu API, dùng serializer JSON của framework và đặt đúng `Content-Type: application/json; charset=utf-8`. Không tự tạo JSON bằng cách nối chuỗi:

```js
res.status(200).type("application/json").json({
  displayName: profile.displayName,
  accountId: profile.publicAccountId
});
```

JSON serialization bảo đảm cấu trúc JSON hợp lệ và giữ giá trị ở dạng dữ liệu. Tuy nhiên, JSON không phải output encoding phổ quát cho mọi nơi. Client có thể nhận JSON hợp lệ rồi đưa một trường vào `innerHTML`; khi đó XSS vẫn có thể xảy ra ở phía client. Client phải tiếp tục chọn API đầu ra phù hợp với ngữ cảnh sử dụng.

Không trả toàn bộ đối tượng ORM hoặc bản ghi nội bộ một cách tự động. Hãy tạo DTO/response schema với danh sách trường được phép, kiểm tra quyền xem từng trường và loại bỏ token, mật khẩu, khóa nội bộ, thông tin cá nhân hoặc dữ liệu vận hành không cần thiết.

## 4. Giữ dữ liệu tách khỏi câu lệnh và trình thông dịch

Output encoding bảo vệ một số ngữ cảnh hiển thị. Với các trình thông dịch khác, biện pháp ưu tiên là API tách dữ liệu khỏi cú pháp.

### SQL và truy vấn cơ sở dữ liệu

Không ghép giá trị đầu vào vào câu SQL. Dùng prepared statement hoặc parameterized query để driver gửi câu lệnh và giá trị theo hai phần riêng biệt:

```js
const result = await db.query(
  "SELECT id, display_name FROM users WHERE email = ?",
  [email]
);
```

Placeholder và cú pháp tham số tùy thuộc driver hoặc thư viện. Với tên bảng, tên cột hoặc hướng sắp xếp không thể truyền như giá trị tham số, hãy chọn từ allowlist do ứng dụng định nghĩa; không chèn trực tiếp chuỗi do client gửi. Validation vẫn hữu ích để kiểm tra định dạng email và quy tắc nghiệp vụ, nhưng parameterization mới là cơ chế giữ giá trị tách khỏi cú pháp SQL.

### Shell và tiến trình hệ điều hành

Tránh tạo một chuỗi lệnh shell bằng cách nối tham số từ người dùng. Nếu cần gọi chương trình ngoài, ưu tiên API chạy executable với danh sách argument tách biệt và tắt shell:

```js
import { execFile } from "node:child_process";

execFile(
  "image-converter",
  [inputFilePath, outputFilePath],
  { shell: false, timeout: 10_000 },
  (error) => {
    if (error) {
      // Ghi nhận mã lỗi đã được kiểm soát; không trả chi tiết nội bộ cho client.
    }
  }
);
```

Tên executable nên cố định hoặc được chọn từ allowlist. Argument vẫn cần được kiểm tra theo hợp đồng của chương trình được gọi; việc tách argument ngăn shell diễn giải dấu chấm phẩy, dấu pipe hoặc ký tự thay thế lệnh thành cú pháp shell, nhưng không tự bảo đảm chương trình đích xử lý mọi đối số an toàn. Không cho người dùng kiểm soát tùy ý cờ dòng lệnh, đường dẫn thực thi hoặc biến môi trường. Áp dụng timeout, giới hạn tài nguyên và quyền hệ điều hành tối thiểu cho tiến trình.

### Log và dữ liệu quan sát hệ thống

Log cũng là một đầu ra có rủi ro. Nếu ghi nguyên văn dữ liệu có ký tự xuống dòng hoặc ký tự điều khiển, kẻ tấn công có thể làm giả thêm bản ghi hoặc gây khó khăn cho việc phân tích. Nếu log token, mật khẩu, cookie, khóa API hoặc dữ liệu cá nhân quá mức cần thiết, log trở thành nơi rò rỉ dữ liệu.

Ưu tiên log có cấu trúc với tên trường cố định; dùng logger có serializer xử lý ký tự điều khiển, giới hạn độ dài và tránh ghi nội dung bí mật:

```js
logger.warn({
  event: "login_failed",
  accountId: publicAccountId,
  reasonCode: "INVALID_CREDENTIALS"
});
```

Không ghi mật khẩu, access token, refresh token, session cookie, khóa bí mật hoặc toàn bộ request body theo mặc định. Nếu cần điều tra, ghi mã định danh tương quan và mã lỗi đã phân loại. Quyền đọc log, thời hạn lưu, mã hóa khi lưu/truyền và quy trình xóa cũng là một phần của kiểm soát dữ liệu.

## 5. Xử lý tệp tải lên như dữ liệu không tin cậy

Tên tệp, phần mở rộng, MIME type và nội dung tệp đều do phía gửi kiểm soát ở những mức độ khác nhau. Không tin riêng phần mở rộng hoặc `Content-Type` trong request để quyết định tệp an toàn. Một quy trình upload cần kết hợp nhiều lớp:

1. Giới hạn kích thước request, kích thước tệp, số lượng tệp và thời gian xử lý.
2. Kiểm tra phần mở rộng theo allowlist của tính năng; kiểm tra MIME và chữ ký tệp bằng thư viện phù hợp. Các kiểm tra này là tín hiệu bổ trợ, không phải bằng chứng tuyệt đối.
3. Phân tích nội dung bằng parser cập nhật, chạy trong môi trường hạn chế quyền và giới hạn CPU, bộ nhớ, thời gian cũng như kích thước sau giải nén.
4. Đặt tên lưu trữ ngẫu nhiên do máy chủ tạo; không dùng nguyên tên tệp người dùng làm đường dẫn trên filesystem.
5. Lưu ngoài web root hoặc trong vùng lưu trữ riêng; không cho phép thực thi tệp tải lên. Chỉ cung cấp tải xuống qua endpoint kiểm tra quyền.
6. Cân nhắc quét mã độc hoặc content disarm and reconstruction khi loại tệp và mức rủi ro yêu cầu.

Với đường dẫn, canonicalize bằng API filesystem rồi xác minh kết quả vẫn nằm trong thư mục gốc được phép. Không dựa vào phép kiểm tra chuỗi đơn giản như `includes("..")`, vì dấu phân cách, mã hóa và quy tắc hệ điều hành có thể khác nhau. Thư mục lưu trữ cần được bảo vệ khỏi việc tạo symlink tùy ý; kiểm tra đường dẫn một lần không loại bỏ mọi race condition nếu một tiến trình khác có thể thay đổi cấu trúc thư mục giữa lúc kiểm tra và mở tệp.

Khi trả tệp cho trình duyệt, đặt `Content-Type` phù hợp, cân nhắc `Content-Disposition: attachment` và `X-Content-Type-Options: nosniff`. Tệp HTML, SVG hoặc loại có thể chứa nội dung chủ động cần chính sách phân phối riêng, chẳng hạn phục vụ từ origin tách biệt. Không render trực tiếp nội dung tải lên như HTML tin cậy.

## 6. Lỗi thường gặp và cách khắc phục

| Lỗi | Vì sao không an toàn | Cách xử lý phù hợp |
|---|---|---|
| Chỉ validation ở frontend | Request có thể được gửi trực tiếp tới API | Lặp lại kiểm tra cần thiết ở máy chủ và kiểm tra quyền tại tài nguyên |
| Dùng một hàm escape cho mọi nơi | Mỗi parser có quy tắc cú pháp khác nhau | Encode tại sink theo đúng ngữ cảnh; dùng API an toàn |
| Xóa ký tự đặc biệt khỏi mọi đầu vào | Làm hỏng dữ liệu hợp lệ và vẫn bỏ sót biến thể tấn công | Validation theo allowlist nghiệp vụ, parameterization và encoding theo ngữ cảnh |
| Giải mã URL nhiều lần | Dữ liệu có thể đổi ý nghĩa sau khi vượt qua bộ lọc | Quy định một tầng chịu trách nhiệm giải mã; canonicalize nhất quán |
| Dùng regex để làm sạch HTML | HTML có cú pháp lồng nhau và quy tắc parser phức tạp | Dùng sanitizer HTML dựa trên parser với allowlist |
| Nghĩ JSON.stringify luôn an toàn trong thẻ script | Parser HTML có quy tắc kết thúc script riêng | Tránh script nội tuyến; dùng API JSON hoặc serializer an toàn cho ngữ cảnh nhúng |
| Nối chuỗi vào SQL hoặc shell | Dữ liệu có thể bị diễn giải thành cú pháp lệnh | Prepared statement; API tiến trình với argument tách biệt |
| Tin tên tệp và MIME do client gửi | Metadata có thể giả mạo và nội dung có thể độc hại | Kiểm tra nhiều lớp, đổi tên phía máy chủ, lưu riêng và xử lý có giới hạn |
| Ghi toàn bộ request vào log | Có thể làm giả log hoặc làm lộ bí mật | Log có cấu trúc, chọn trường cần thiết, che hoặc loại bỏ dữ liệu nhạy cảm |

## 7. Kiểm thử và tiêu chí hoàn thành

Kiểm thử cần theo dõi cả đường đi của dữ liệu và ngữ cảnh đích. Với mỗi trường đầu vào, xác định nguồn, parser, bước canonicalization, quy tắc validation, nơi lưu trữ và tất cả sink có thể nhận giá trị đó. Kiểm tra ít nhất các trường hợp sau:

- Giá trị sai kiểu, rỗng, quá dài, ngoài miền, chứa ký tự điều khiển hoặc cấu trúc lồng quá sâu.
- Các biểu diễn Unicode tương đương và các dạng URL/path được mã hóa; xác nhận ứng dụng chỉ chuẩn hóa và giải mã theo một quy tắc thống nhất.
- Chuỗi có ký tự đặc biệt được hiển thị nguyên nghĩa trong HTML text và thuộc tính hợp lệ, không tạo phần tử hoặc thuộc tính thực thi.
- Nội dung HTML giàu định dạng chỉ giữ lại thẻ, thuộc tính và giao thức nằm trong allowlist.
- Query có dữ liệu chứa dấu nháy vẫn được xử lý như giá trị tham số; input không thể thay đổi cấu trúc câu SQL.
- Đối số tiến trình có ký tự shell vẫn được chuyển như một argument dữ liệu; người dùng không thể chọn executable hoặc cờ không được phép.
- Tệp có phần mở rộng, MIME hoặc chữ ký không khớp; tệp quá lớn, tệp nén có kích thước giải nén bất thường và tệp không được phép.
- Log không tạo bản ghi giả bằng ký tự xuống dòng và không chứa token, mật khẩu hoặc dữ liệu nhạy cảm ngoài chính sách.
- Response API chỉ chứa trường được phép theo vai trò; client hiển thị các trường chuỗi bằng API an toàn.

Có thể tự rà soát một luồng dữ liệu bằng các câu hỏi:

1. Dữ liệu đến từ đâu và ranh giới tin cậy nằm ở đâu?
2. Tầng nào parse và decode dữ liệu? Có nguy cơ decode lặp lại không?
3. Giá trị chuẩn hóa nào được dùng cho validation, so sánh và phân quyền?
4. Dữ liệu có được truyền bằng tham số hoặc API tách biệt khỏi cú pháp không?
5. Sink cuối cùng là HTML text, thuộc tính HTML, JavaScript, URL, JSON, SQL, shell, filesystem hay log?
6. Có serializer, encoder, sanitizer hoặc API chuyên dụng cho đúng sink không?
7. Có giới hạn kích thước, thời gian, quyền truy cập và chính sách lưu giữ phù hợp không?

## Kết luận

Giữ dữ liệu ở dạng dữ liệu đòi hỏi kiểm soát đúng ở từng chặng. Canonicalization thống nhất biểu diễn; validation quyết định giá trị có phù hợp hợp đồng và nghiệp vụ; sanitization chỉ giữ cấu trúc được cho phép khi sản phẩm cần nội dung có định dạng; output encoding bảo vệ dữ liệu tại ngữ cảnh hiển thị cụ thể. Với SQL, shell, filesystem, log và API, hãy dùng API có cấu trúc, tách dữ liệu khỏi cú pháp, giới hạn quyền và chỉ xuất những trường cần thiết. Không có một bước làm sạch duy nhất giải quyết mọi loại injection; thiết kế an toàn đến từ việc hiểu đúng parser và sink mà dữ liệu sẽ đi qua.
