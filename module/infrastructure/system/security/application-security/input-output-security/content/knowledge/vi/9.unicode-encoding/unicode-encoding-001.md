# UTF-8 và cách xử lý byte sequence không hợp lệ

## Mục tiêu và phạm vi

UTF-8 là cách mã hóa các giá trị Unicode thành chuỗi byte. Dữ liệu đi qua HTTP, file, message queue, database hoặc log thường được truyền dưới dạng byte; ứng dụng phải giải mã chúng theo đúng encoding trước khi xử lý văn bản. Một chuỗi byte không hợp lệ theo UTF-8 không đại diện cho văn bản UTF-8 hợp lệ. Nếu các thành phần trong hệ thống diễn giải hoặc sửa chuỗi byte đó theo những cách khác nhau, kiểm tra đầu vào, phân quyền, định tuyến và ghi log có thể không còn nhất quán.

Bài học thuộc chương **Unicode và encoding** của miền **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**. Miền này tập trung thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng; phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hoặc JSON. Xử lý UTF-8 đúng là bước nền để tránh sai khác khi kiểm tra chuỗi, giảm rủi ro injection/XSS và ngăn rò rỉ hoặc giả mạo dữ liệu qua API, tệp và log.

Trong bài này, cần nắm ba ý chính:

- UTF-8 mã hóa một Unicode scalar value thành từ một đến bốn byte theo những mẫu được quy định.
- Byte sequence sai cấu trúc, bị cắt cụt hoặc biểu diễn code point bị cấm phải được nhận diện; không được âm thầm coi chúng là văn bản hợp lệ.
- Ứng dụng phải chọn chính sách rõ ràng: từ chối dữ liệu sai ở ranh giới tin cậy, hoặc dùng ký tự thay thế chỉ trong tình huống hiển thị/khôi phục có kiểm soát. Việc thay thế không được làm thay đổi danh tính, quyền, đường dẫn hoặc dữ liệu dùng trong quyết định bảo mật.

## 1. Byte, ký tự và Unicode

Máy tính lưu và truyền dữ liệu dưới dạng byte. Văn bản là một chuỗi ký tự theo một bảng mã; để biến văn bản thành byte và ngược lại, hai phía phải thống nhất encoding. Unicode gán code point cho các ký tự trong nhiều hệ chữ. UTF-8 là một encoding của Unicode, trong đó mỗi Unicode scalar value được mã hóa thành một đến bốn byte.

Ba khái niệm cần phân biệt:

- **Byte**: đơn vị dữ liệu 8 bit, giá trị từ `0x00` đến `0xFF`.
- **Unicode code point**: giá trị mã từ `U+0000` đến `U+10FFFF`. Trong miền này có vùng surrogate `U+D800` đến `U+DFFF`, không phải Unicode scalar value và không được mã hóa trực tiếp thành UTF-8 hợp lệ.
- **Unicode scalar value**: code point nằm ngoài vùng surrogate. Đây là các giá trị UTF-8 mã hóa.

Một ký tự người dùng nhìn thấy có thể gồm nhiều code point, chẳng hạn chữ cái và dấu kết hợp. Một code point cũng có thể chiếm nhiều byte UTF-8. Do đó số byte, số code point và số grapheme cluster (đơn vị gần với ký tự nhìn thấy) không nhất thiết bằng nhau.

Ví dụ:

| Ký tự/giá trị | Code point | Byte UTF-8 (hex) | Số byte |
| --- | --- | --- | --- |
| `A` | `U+0041` | `41` | 1 |
| `é` dạng dựng sẵn | `U+00E9` | `C3 A9` | 2 |
| `€` | `U+20AC` | `E2 82 AC` | 3 |
| `😀` | `U+1F600` | `F0 9F 98 80` | 4 |

Chữ `é` cũng có thể được biểu diễn bằng `U+0065` (`e`) theo sau bởi `U+0301` (dấu sắc kết hợp). Hai chuỗi này nhìn tương tự nhưng có code point và byte khác nhau. Đây là vấn đề normalization của Unicode, khác với việc byte sequence có hợp lệ theo UTF-8 hay không.

## 2. Cấu trúc UTF-8 hợp lệ

UTF-8 dùng bit đầu để cho biết độ dài sequence. Các byte tiếp theo trong sequence nhiều byte phải là continuation byte, có dạng nhị phân `10xxxxxx` (hex từ `80` đến `BF`). Các mẫu hợp lệ được giới hạn như sau:

| Độ dài | Byte đầu | Byte thứ hai | Byte còn lại |
| --- | --- | --- | --- |
| 1 byte | `00`–`7F` | — | — |
| 2 byte | `C2`–`DF` | `80`–`BF` | — |
| 3 byte | `E0` | `A0`–`BF` | byte thứ ba `80`–`BF` |
| 3 byte | `E1`–`EC`, `EE`–`EF` | `80`–`BF` | byte thứ ba `80`–`BF` |
| 3 byte | `ED` | `80`–`9F` | byte thứ ba `80`–`BF` |
| 4 byte | `F0` | `90`–`BF` | byte thứ ba và thứ tư `80`–`BF` |
| 4 byte | `F1`–`F3` | `80`–`BF` | byte thứ ba và thứ tư `80`–`BF` |
| 4 byte | `F4` | `80`–`8F` | byte thứ ba và thứ tư `80`–`BF` |

Các giới hạn đặc biệt ngăn một số biểu diễn không hợp lệ:

- Byte đầu `C0` và `C1` không được dùng. Chúng có thể tạo biểu diễn overlong cho ký tự ASCII nếu decoder chấp nhận.
- Với sequence bắt đầu bằng `E0`, byte thứ hai phải từ `A0` trở lên để loại biểu diễn overlong của code point có thể mã hóa bằng ít byte hơn.
- Với sequence bắt đầu bằng `ED`, byte thứ hai không được vượt `9F`, nhằm loại vùng surrogate `U+D800`–`U+DFFF`.
- Với sequence bắt đầu bằng `F0`, byte thứ hai phải từ `90` trở lên để loại biểu diễn overlong.
- Với sequence bắt đầu bằng `F4`, byte thứ hai không được vượt `8F`, để code point không vượt `U+10FFFF`.
- Byte đầu từ `F5` đến `FF` không hợp lệ trong UTF-8.

Những ràng buộc này làm cho mỗi Unicode scalar value có một encoding UTF-8 hợp lệ duy nhất. Decoder nghiêm ngặt không được chấp nhận sequence có dạng gần đúng nhưng vi phạm các giới hạn trên.

## 3. Những dạng byte sequence không hợp lệ

Một decoder cần phát hiện ít nhất các nhóm lỗi sau:

| Nhóm lỗi | Ví dụ byte (hex) | Vì sao không hợp lệ |
| --- | --- | --- |
| Continuation byte đứng riêng | `80` hoặc `BF` | Không có byte mở đầu sequence nhiều byte. |
| Byte mở đầu bị cấm | `C0`, `C1`, `F5`, `FF` | Không thể mở đầu một sequence UTF-8 hợp lệ. |
| Thiếu continuation byte | `E2 82` ở cuối input | Sequence ba byte chưa đủ byte thứ ba. |
| Byte tiếp theo sai dạng | `E2 28 A1` | `28` không thuộc `80`–`BF`. |
| Overlong encoding | `C0 AF` hoặc `E0 80 AF` | Một giá trị được biểu diễn bằng nhiều byte hơn mức tối thiểu hoặc vượt giới hạn đặc biệt. |
| Mã hóa surrogate | `ED A0 80` | Sequence cố biểu diễn code point trong vùng surrogate. |
| Vượt giới hạn Unicode | `F4 90 80 80` | Giá trị giải mã sẽ lớn hơn `U+10FFFF`. |
| Byte đầu không được định nghĩa | `F8 88 80 80 80` | Mẫu byte đầu không thuộc UTF-8 hiện đại. |

Ví dụ `E2 82` là chưa hoàn chỉnh nếu luồng dữ liệu vẫn còn tiếp tục. Nếu đây là cuối body hoặc cuối file, nó là sequence bị cắt cụt và phải được xử lý như lỗi theo chính sách. Phân biệt này rất quan trọng khi đọc stream: ranh giới chunk mạng không nhất thiết là ranh giới ký tự.

### 3.1. Overlong encoding

Overlong encoding là cách mã hóa một code point bằng số byte nhiều hơn mức tối thiểu. UTF-8 không cho phép điều này. Ví dụ dấu `/` có code point `U+002F` và encoding đúng là byte `2F`; một biểu diễn nhiều byte như `C0 AF` phải bị từ chối.

Nếu một lớp chấp nhận overlong nhưng lớp khác chỉ chấp nhận UTF-8 chuẩn, hai lớp có thể nhìn cùng byte sequence thành dữ liệu khác nhau. Điều này đặc biệt nguy hiểm khi một lớp kiểm tra đường dẫn, ký tự phân cách hoặc tên tài nguyên còn lớp sau giải mã theo quy tắc khác.

### 3.2. Surrogate và code point ngoài phạm vi

UTF-16 dùng cặp surrogate để biểu diễn một số code point ngoài Basic Multilingual Plane. Các code unit surrogate riêng lẻ không phải Unicode scalar value. UTF-8 mã hóa trực tiếp scalar value, không mã hóa các surrogate riêng lẻ. Vì vậy byte sequence tương ứng với `U+D800` hoặc `U+DFFF` không phải UTF-8 hợp lệ.

Giới hạn trên của Unicode là `U+10FFFF`. Sequence bốn byte có thể có cấu trúc nhìn giống UTF-8 nhưng nếu giải mã ra giá trị lớn hơn giới hạn này thì phải bị từ chối. Không được chấp nhận một giá trị ngoài miền rồi cắt bớt hoặc wrap về code point khác.

### 3.3. Byte NUL và ký tự điều khiển

Byte `00` là UTF-8 hợp lệ cho `U+0000` (NUL). Nhiều ký tự điều khiển khác cũng có encoding UTF-8 hợp lệ. Vì vậy **UTF-8 hợp lệ không đồng nghĩa dữ liệu ứng dụng chấp nhận được**.

Nếu một trường tên tệp, username, header hoặc log không cho phép NUL/newline/control characters, hãy từ chối chúng bằng validation theo ngữ nghĩa trường sau khi decode. Không gọi chúng là byte sequence UTF-8 sai. Việc tách rõ lỗi encoding với lỗi validation giúp chính sách chính xác và tránh bỏ sót ký tự nguy hiểm nhưng hợp lệ về encoding.

## 4. Decoder phải xử lý lỗi như thế nào

Decoder có thể hoạt động theo hai chính sách phổ biến:

- **Strict/fatal decoding**: nếu gặp byte sequence không hợp lệ hoặc bị cắt cụt ở cuối input, báo lỗi và không trả về văn bản đã giải mã như thể toàn bộ input hợp lệ.
- **Replacement decoding**: thay một phần dữ liệu lỗi bằng ký tự Unicode Replacement Character `U+FFFD` (`�`) rồi tiếp tục giải mã phần còn lại.

Replacement hữu ích cho công cụ xem log, trang chẩn đoán hoặc giao diện cần hiển thị dữ liệu lỗi mà không sập. Tuy nhiên, nó làm mất thông tin byte ban đầu và có thể khiến nhiều byte sequence khác nhau trở thành cùng một chuỗi có `�`. Không dùng replacement decoding trước khi kiểm tra danh tính, phân quyền, chữ ký, đường dẫn, khóa tra cứu hoặc quyết định nghiệp vụ.

Với input ảnh hưởng tới bảo mật hoặc dữ liệu được lưu chính thức, mặc định nên dùng strict decoding và từ chối request/file/message không hợp lệ. Nếu sản phẩm có yêu cầu khôi phục dữ liệu, hãy xác định rõ nơi được phép thay thế, lưu lại trạng thái lỗi và giữ byte gốc trong vùng cách ly khi cần điều tra. Không âm thầm thay thế rồi tiếp tục xử lý như dữ liệu sạch.

### 4.1. Ví dụ strict decoding trong JavaScript

`TextDecoder` mặc định có thể thay thế byte sai bằng `U+FFFD`. Đặt `fatal: true` để decoder báo lỗi thay vì âm thầm thay thế:

```ts
function decodeUtf8Strict(bytes: Uint8Array): string {
  const decoder = new TextDecoder("utf-8", { fatal: true });
  try {
    return decoder.decode(bytes);
  } catch {
    throw validationError("invalid_utf8");
  }
}
```

Đoạn code minh họa cần được gọi trước khi parse nội dung thành dữ liệu nghiệp vụ. Với JSON, hãy để parser JSON nhận chuỗi đã giải mã strict; không tự giải mã byte bằng một encoding khác nếu request khai báo UTF-8.

### 4.2. Đọc UTF-8 theo stream

UTF-8 sequence có thể bị chia qua hai chunk. Ví dụ ba byte `E2 82 AC` biểu diễn ký tự `€`, nhưng chunk đầu có thể kết thúc sau `E2 82`, chunk tiếp theo mới chứa `AC`. Không được kết luận chunk đầu là sai chỉ vì nó kết thúc bằng một sequence chưa hoàn chỉnh.

Streaming decoder giữ lại phần byte chưa hoàn chỉnh cho chunk tiếp theo. Khi stream kết thúc, phải flush decoder; nếu còn byte chưa đủ sequence, strict decoder cần báo lỗi.

```ts
async function consumeUtf8(chunks: AsyncIterable<Uint8Array>) {
  const decoder = new TextDecoder("utf-8", { fatal: true });
  try {
    for await (const chunk of chunks) {
      const textPart = decoder.decode(chunk, { stream: true });
      await consumeTextPart(textPart);
    }

    // Kết thúc stream: phát hiện sequence bị cắt cụt ở cuối.
    const finalPart = decoder.decode();
    if (finalPart.length > 0) await consumeTextPart(finalPart);
  } catch {
    throw validationError("invalid_or_truncated_utf8");
  }
}
```

`consumeTextPart` là hàm xử lý dữ liệu theo chunk. Nếu nghiệp vụ cần toàn bộ văn bản để parse một cấu trúc, cần thêm giới hạn kích thước và bộ đệm có giới hạn. Streaming giúp tránh ghép toàn bộ dữ liệu vào RAM, nhưng không loại bỏ yêu cầu kiểm tra sequence khi kết thúc stream.

### 4.3. Tránh decoder khác nhau giữa các tầng

Không để gateway, framework, thư viện nghiệp vụ và database tự giải mã cùng một byte sequence theo các chính sách khác nhau. Một tầng có thể từ chối, tầng khác thay bằng `U+FFFD`, tầng khác lại dùng encoding mặc định của hệ điều hành. Kết quả là validation có thể kiểm tra một giá trị trong khi thao tác cuối sử dụng giá trị khác.

Hãy xác định một điểm decode rõ ràng ở ranh giới tiếp nhận, dùng encoding đã công bố, strict decode và truyền chuỗi đã giải mã qua các lớp sau. Không decode lại chuỗi đã decode, không thử nhiều encoding cho đến khi thấy “đọc được”, và không chuyển qua lại giữa UTF-8/Latin-1/Windows-1252 tùy môi trường.

## 5. Chọn encoding đúng tại ranh giới dữ liệu

Trước khi decode, xác định encoding mà giao thức hoặc định dạng yêu cầu:

- Với JSON trao đổi giữa các hệ thống, sử dụng UTF-8 theo quy định của JSON. Không tự đoán encoding từ nội dung khi request được khai báo là JSON.
- Với HTTP text hoặc HTML, tuân thủ charset được định nghĩa bởi media type và cấu hình ứng dụng; cấu hình producer và consumer phải thống nhất.
- Với file import, quy định encoding được hỗ trợ trong hợp đồng upload hoặc định dạng file. Nếu chỉ hỗ trợ UTF-8, từ chối file có byte không hợp lệ thay vì tự fallback sang encoding hệ thống.
- Với message queue, schema/contract cần xác định payload là UTF-8 text, JSON UTF-8 hay dữ liệu nhị phân; không giả định mọi message đều là string.
- Với dữ liệu nhị phân như ảnh hoặc PDF, không decode toàn bộ payload thành UTF-8. Dùng parser đúng định dạng và chỉ decode các trường text theo encoding mà định dạng quy định.

Không tin một header `charset` do client gửi nếu endpoint chỉ hỗ trợ một encoding cố định. So khớp charset với allowlist của endpoint, từ chối charset không hỗ trợ và áp dụng đúng parser. Nếu hệ thống hỗ trợ nhiều charset cho file import, mỗi lựa chọn cần được khai báo rõ và kiểm tra; không dùng heuristic tùy tiện để đoán.

Byte Order Mark (BOM) UTF-8 là sequence `EF BB BF` có thể xuất hiện ở đầu một số file. Định dạng và giao thức cần quy định có chấp nhận BOM hay không và decoder xử lý nó như chữ ký encoding hay ký tự nội dung. Không loại bỏ mọi byte giống BOM ở giữa dữ liệu hoặc tự thay đổi nội dung mà không có quy tắc.

## 6. UTF-8, canonicalization và validation

Giải mã UTF-8 và chuẩn hóa Unicode là hai bước khác nhau:

1. **Decode**: biến byte sequence UTF-8 hợp lệ thành chuỗi Unicode.
2. **Canonicalization/normalization**: khi nghiệp vụ cần, đưa các biểu diễn tương đương về dạng thống nhất, ví dụ Unicode NFC.
3. **Validation**: kiểm tra độ dài, tập ký tự, grammar, miền giá trị và quy tắc nghiệp vụ trên biểu diễn đã được xác định.
4. **Authorization**: kiểm tra actor có quyền dùng giá trị trên tài nguyên cụ thể hay không.
5. **Output encoding**: khi xuất dữ liệu, mã hóa theo ngữ cảnh đích như HTML, URL hoặc JSON.

Không chuẩn hóa byte thô trước khi decode. Cũng không dùng normalization thay cho UTF-8 validation: một chuỗi không thể được chuẩn hóa đúng nếu byte sequence đầu vào không được giải mã theo một quy tắc xác định.

### 6.1. Unicode normalization

Unicode cho phép một số ký tự được biểu diễn bằng một code point dựng sẵn hoặc bằng ký tự cơ sở cộng dấu kết hợp. NFC thường đưa các chuỗi có thể kết hợp về dạng dựng sẵn; NFD phân rã thành ký tự cơ sở và dấu. Hai chuỗi có thể tương đương theo canonical equivalence nhưng byte UTF-8 khác nhau.

Nếu username, khóa tra cứu hoặc tên tài nguyên cần so sánh nhất quán, hãy quy định normalization form và áp dụng trước khi kiểm tra tính duy nhất, tra cứu và lưu. Phải áp dụng cùng quy tắc ở mọi dịch vụ. Không chuẩn hóa mật khẩu hoặc dữ liệu mà byte chính xác là một phần của ý nghĩa nếu giao thức không yêu cầu.

Normalization không giải quyết mọi trường hợp ký tự nhìn giống nhau. Các ký tự đồng hình (confusable) từ những hệ chữ khác nhau có thể vẫn khác code point sau NFC. Với định danh nhạy cảm, có thể cần chính sách script/confusable riêng; không tự thay ký tự trong nội dung tự do.

### 6.2. Kiểm tra sau decode

Sau khi decode strict, áp dụng validation theo trường:

- Tên file: giới hạn độ dài, từ chối NUL và ký tự điều khiển không được phép, chuẩn hóa đường dẫn bằng API hệ điều hành rồi xác minh nằm trong thư mục gốc cho phép.
- Username: chuẩn hóa theo chính sách định danh, kiểm tra grammar, tính duy nhất và quyền; không dùng chuỗi thay thế từ decoder làm khóa.
- Header: từ chối ký tự điều khiển không được phép và dùng API response header thay vì ghép chuỗi.
- Nội dung HTML: nếu cho phép rich text, dùng HTML sanitizer theo allowlist; khi hiển thị, vẫn encode đúng ngữ cảnh.
- Log: escape newline/control characters, dùng field có cấu trúc và redact dữ liệu nhạy cảm.

UTF-8 hợp lệ không làm chuỗi an toàn với HTML, JavaScript, URL, SQL hoặc shell. Output encoding và API an toàn vẫn phải được thực hiện ở nơi sử dụng.

## 7. Rủi ro bảo mật khi xử lý UTF-8 không nhất quán

### 7.1. Khác biệt diễn giải giữa proxy và ứng dụng

Nếu proxy, web server và ứng dụng có chính sách decode khác nhau, một chuỗi có thể vượt qua kiểm tra ở tầng trước rồi được diễn giải khác ở tầng sau. Với path, query hoặc tên tài nguyên, sự khác biệt này có thể ảnh hưởng tới routing, access control hoặc cache key.

Biện pháp:

- Chỉ hỗ trợ encoding được giao thức cho phép và cấu hình rõ charset.
- Từ chối byte sequence sai tại ranh giới trước khi routing hoặc authorization dựa trên giá trị.
- Decode đúng một lần; không để tầng sau tự decode lại percent-encoding hoặc byte sequence.
- Dùng cùng biểu diễn canonical cho validation, authorization, cache key và truy vấn dữ liệu.
- Kiểm thử chuỗi lỗi qua toàn bộ đường đi từ gateway tới ứng dụng và storage.

### 7.2. Overlong encoding và ký tự phân cách

Overlong encoding từng là nguồn gây khác biệt giữa decoder dễ dãi và decoder nghiêm ngặt. Một thành phần có thể không nhận ra ký tự phân cách trong byte sequence, trong khi thành phần khác giải mã thành ký tự đó. UTF-8 hiện đại phải từ chối overlong sequence; không tự triển khai decoder cho phép chúng.

Không dùng thao tác thay thế byte hoặc lọc chuỗi đơn giản để xử lý trường hợp này. Hãy dùng decoder chuẩn, strict mode và kiểm thử bằng các byte sequence lỗi đã biết.

### 7.3. Replacement character làm thay đổi khóa

Nếu decoder thay byte lỗi bằng `U+FFFD`, hai input byte khác nhau có thể tạo cùng một chuỗi sau thay thế. Điều này có thể gây va chạm khi dùng chuỗi đó làm username, cache key, tên file hoặc khóa tra cứu. Vì thế replacement decoding chỉ phù hợp cho hiển thị/khôi phục có kiểm soát; dữ liệu định danh và dữ liệu quyết định quyền phải bị từ chối khi encoding lỗi.

### 7.4. Log forging và rò rỉ dữ liệu

Byte sequence sai hoặc ký tự điều khiển có thể bị các công cụ log hiển thị khác nhau. Một giá trị chứa newline có thể giả làm bản ghi mới; một chuỗi Unicode có thể hiển thị giống nội dung khác với byte thực. Log cần giữ ranh giới trường bằng logger có cấu trúc, escape ký tự điều khiển và không ghi token, cookie, mật khẩu hoặc payload nhạy cảm.

Nếu cần lưu byte gốc để điều tra encoding lỗi, lưu trong vùng cách ly với quyền truy cập, thời hạn lưu và giới hạn kích thước rõ ràng. Không đưa byte thô trực tiếp vào terminal/log vì chúng có thể chứa control sequence hoặc dữ liệu nhạy cảm.

## 8. Ví dụ xử lý request UTF-8 an toàn

Một endpoint nhận JSON UTF-8 có thể theo quy trình:

```text
1. Gateway giới hạn kích thước body và chỉ nhận media type/charset được hỗ trợ.
2. Ứng dụng đọc byte với giới hạn tổng, không phụ thuộc riêng vào Content-Length.
3. Decoder UTF-8 strict kiểm tra toàn bộ byte sequence.
4. JSON parser phân tích chuỗi đã decode; schema validator kiểm tra kiểu và trường được phép.
5. Canonicalization được áp dụng theo chính sách của từng trường.
6. Authorization kiểm tra actor và tài nguyên đích.
7. Dữ liệu được lưu qua API/parameterized query phù hợp.
8. Response được serialize thành JSON UTF-8; log dùng field có cấu trúc và redaction.
```

Ví dụ Node.js/TypeScript với body đã được giới hạn kích thước ở tầng đọc:

```ts
async function parseJsonUtf8(bytes: Uint8Array) {
  let text: string;
  try {
    text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    throw httpError(400, "invalid_utf8");
  }

  let value: unknown;
  try {
    value = JSON.parse(text);
  } catch {
    throw httpError(400, "invalid_json");
  }

  return validateRequestSchema(value);
}
```

`httpError` và `validateRequestSchema` là hàm minh họa. Body phải được giới hạn trước khi chuyển thành `Uint8Array`; nếu framework đã giải mã request, hãy xác minh chính sách decoder của framework và cấu hình strict tương ứng. Không đọc body không giới hạn chỉ để sau đó mới kiểm tra UTF-8.

## 9. Kiểm thử byte sequence và decoder

Kiểm thử nên chạy trên byte array thực, không chỉ trên string đã tạo trong source code, vì runtime có thể tự mã hóa string hợp lệ thành UTF-8 trước khi test. Bộ test tối thiểu gồm:

- UTF-8 hợp lệ một, hai, ba và bốn byte; kiểm tra biên nhỏ nhất/lớn nhất của từng dạng.
- Continuation byte đứng riêng và byte mở đầu bị cấm.
- Sequence bị thiếu byte thứ hai, thứ ba hoặc thứ tư.
- Continuation byte sai vị trí hoặc byte ASCII xuất hiện ở giữa sequence nhiều byte.
- Overlong encoding, surrogate sequence và code point lớn hơn `U+10FFFF`.
- Sequence hợp lệ bị chia giữa hai chunk; xác nhận streaming decoder giữ trạng thái và decode đúng.
- Sequence bị cắt ở cuối stream; xác nhận bước flush strict decoder báo lỗi.
- Byte NUL, newline và control characters hợp lệ theo UTF-8; xác nhận validation trường xử lý theo chính sách riêng.
- BOM ở đầu file và BOM xuất hiện ở vị trí khác; xác nhận hành vi đúng với hợp đồng.
- Dữ liệu đa ngôn ngữ, emoji, NFC/NFD và ký tự kết hợp; xác nhận giới hạn độ dài và normalization.

Ví dụ nhóm test byte (hex):

| Input | Kỳ vọng strict decoder |
| --- | --- |
| `41` | Chấp nhận, kết quả `A`. |
| `C3 A9` | Chấp nhận, kết quả `é`. |
| `E2 82 AC` | Chấp nhận, kết quả `€`. |
| `F0 9F 98 80` | Chấp nhận, kết quả `😀`. |
| `80` | Từ chối continuation byte đứng riêng. |
| `C0 AF` | Từ chối byte mở đầu/overlong. |
| `E2 82` ở cuối stream | Từ chối sequence bị cắt cụt. |
| `E2 28 A1` | Từ chối continuation byte sai. |
| `ED A0 80` | Từ chối encoding surrogate. |
| `F4 90 80 80` | Từ chối code point vượt giới hạn. |

Kiểm thử tích hợp cần xác minh cùng payload có một cách diễn giải tại gateway, framework và ứng dụng. Đặc biệt kiểm tra route, cache key, tên file, authorization và log; không chỉ xác nhận decoder ném exception đúng.

## 10. Lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng decoder mặc định thay thế byte lỗi | Dữ liệu định danh hoặc khóa có thể bị thay đổi âm thầm. | Strict decoding cho input nghiệp vụ và bảo mật. |
| Dựa vào encoding mặc định của hệ điều hành | Kết quả khác nhau giữa môi trường triển khai. | Chỉ rõ UTF-8 hoặc encoding được giao thức cho phép. |
| Tự viết decoder hoặc chấp nhận overlong | Có thể diễn giải khác với proxy, framework và thư viện chuẩn. | Dùng decoder chuẩn, cập nhật và strict. |
| Kiểm tra từng chunk độc lập | Sequence hợp lệ bị chia qua chunk bị từ chối nhầm hoặc xử lý sai. | Dùng streaming decoder giữ trạng thái và flush ở cuối. |
| Không flush decoder cuối stream | Sequence bị cắt cụt ở cuối không bị phát hiện. | Gọi bước kết thúc/flush và xử lý lỗi. |
| Decode hoặc normalize nhiều lần | Giá trị kiểm tra khác giá trị sử dụng. | Xác định một điểm decode và biểu diễn canonical thống nhất. |
| Nhầm UTF-8 hợp lệ với input hợp lệ | NUL/control characters vẫn có thể gây lỗi ở trường hoặc sink. | Validation theo ngữ nghĩa sau decode. |
| Dùng replacement cho username/path/authorization | Nhiều byte sequence có thể trở thành cùng một giá trị. | Từ chối encoding lỗi cho dữ liệu định danh và quyết định bảo mật. |
| Log byte thô hoặc nội dung lỗi | Có thể gây log/terminal injection và rò rỉ dữ liệu. | Escape, cấu trúc hóa log, redaction và cách ly byte gốc. |

## 11. Checklist review

- [ ] Giao thức hoặc định dạng file xác định rõ UTF-8/charset được hỗ trợ.
- [ ] Request body và file được giới hạn kích thước trước khi đọc/giải mã.
- [ ] Decoder chuẩn được dùng ở một điểm rõ ràng; input nghiệp vụ dùng strict/fatal mode.
- [ ] Decoder từ chối continuation byte đứng riêng, byte mở đầu bị cấm, sequence sai, overlong, surrogate và code point ngoài phạm vi.
- [ ] Streaming decoder giữ sequence qua ranh giới chunk và flush để phát hiện dữ liệu bị cắt ở cuối.
- [ ] Không fallback tự động sang encoding hệ thống hoặc thử nhiều encoding cho đến khi đọc được.
- [ ] Decode đúng một lần; normalization được áp dụng riêng theo chính sách trường.
- [ ] Validation phân biệt lỗi UTF-8 với ký tự điều khiển hoặc giá trị không hợp lệ về nghiệp vụ.
- [ ] Dữ liệu định danh, đường dẫn, khóa và authorization bị từ chối nếu encoding không hợp lệ; không thay bằng `U+FFFD`.
- [ ] Output được encode theo ngữ cảnh; log escape control characters và redact bí mật.
- [ ] Có test byte thực cho trường hợp hợp lệ, không hợp lệ, bị cắt, chunk boundary, BOM, NUL và Unicode normalization.
- [ ] Các tầng gateway, framework và ứng dụng diễn giải cùng payload theo một chính sách.

## Kết luận

UTF-8 chỉ hợp lệ khi byte sequence tuân theo cấu trúc và giới hạn của Unicode scalar value. Decoder phải phát hiện continuation byte sai, sequence thiếu, overlong, surrogate và giá trị vượt `U+10FFFF`. Với dữ liệu nghiệp vụ, định danh hoặc quyết định bảo mật, strict decoding và từ chối input lỗi là lựa chọn an toàn; replacement character chỉ nên dùng cho hiển thị hoặc khôi phục có kiểm soát. Sau decode vẫn cần canonicalization, validation, authorization và output encoding riêng theo ngữ cảnh. Một chính sách UTF-8 nhất quán từ gateway đến ứng dụng, storage và log giúp tránh sai khác diễn giải và giảm nguy cơ injection, giả mạo hoặc rò rỉ dữ liệu.
