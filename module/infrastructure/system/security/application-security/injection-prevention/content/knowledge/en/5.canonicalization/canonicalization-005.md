# Path normalization: chuẩn hóa đường dẫn tại ranh giới tin cậy

Một ứng dụng thường nhận đường dẫn hoặc tên tệp từ URL, API, form upload, bản ghi database, tệp nén, cấu hình hoặc dịch vụ đối tác. Nếu ứng dụng dùng những chuỗi này để mở, ghi, xóa hoặc chuyển đổi tệp, **ký tự có ý nghĩa đặc biệt trong cú pháp đường dẫn** có thể đưa thao tác sang một vị trí ngoài phạm vi dự kiến. Vấn đề thường được gọi là **path traversal** (duyệt đường dẫn vượt phạm vi); nó thuộc họ lỗi diễn giải dữ liệu không tin cậy như cú pháp điều khiển.

**Path normalization** là quá trình đưa biểu diễn đường dẫn về một dạng nhất quán theo quy tắc xác định. Tuy nhiên, chuẩn hóa tự nó chưa xác nhận đường dẫn được phép truy cập. Một đường dẫn đã được chuẩn hóa vẫn có thể trỏ tới tệp nhạy cảm, đi qua symbolic link hoặc vượt ranh giới thư mục được cấp quyền.

Trong module phòng chống injection, cần xem path normalization là một phần của **canonicalization và validation theo ngữ cảnh**. Nó hỗ trợ phát hiện dữ liệu nhập bị mã hóa/biểu diễn theo nhiều cách, nhưng phải đi cùng kiểm soát quyền, API tệp an toàn, cách ly thư mục, và biện pháp chống injection khác tại các điểm sử dụng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt URL decoding, lexical normalization, canonical/real path và filesystem authorization.
- Nhận diện các dạng traversal qua **..**, đường dẫn tuyệt đối, percent encoding, dấu phân cách Windows, symlink và archive entry.
- Xác định ranh giới tin cậy giữa client, router, bộ giải mã, thư viện đường dẫn, filesystem và job xử lý tệp.
- Thiết kế cách truy cập tệp trong thư mục giới hạn bằng ID hoặc đường dẫn tương đối đã kiểm tra.
- Giải thích tại sao so sánh tiền tố chuỗi, thay thế **../** hoặc chỉ gọi **normalize()** chưa đủ.
- Kiểm thử đường dẫn trên POSIX/Windows, sự không nhất quán giữa nhiều lớp giải mã và rủi ro race condition.

## 2. Phân biệt các khái niệm liên quan

| Khái niệm | Tác dụng chính | Điều chưa được bảo đảm |
| --- | --- | --- |
| **Decoding** | Chuyển biểu diễn đã mã hóa sang ký tự, ví dụ percent decoding ở URL | Kết quả nằm trong thư mục được phép |
| **Lexical normalization** | Xử lý cấu trúc chữ của path: **.**, **..**, dấu phân cách, thành phần rỗng theo quy tắc nền tảng | Không đi qua symlink, mount point hay quyền tệp |
| **Absolute path resolution** | Đặt path tương đối vào một thư mục gốc để thành path tuyệt đối | Tệp tồn tại hoặc truy cập được |
| **Filesystem canonicalization / realpath** | Tra cứu hệ thống tệp, có thể giải quyết symlink và trả đường dẫn vật lý theo API | Kiểm tra rồi mở tệp sau đó không bị thay đổi (TOCTOU) |
| **Containment check** | Xem đích có nằm trong miền thư mục cho phép hay không | Người gọi có quyền thao tác với tệp đó |
| **Authorization** | Xác minh tài khoản/tenant có quyền đọc, ghi hoặc xóa tài nguyên | Dữ liệu từ tệp an toàn để chèn vào SQL/HTML/shell |
| **Safe file operation** | Mở tệp bằng API và giới hạn quyền phù hợp; ở POSIX có thể neo theo directory descriptor | Nội dung tệp không độc hại hoặc không chứa injection |

**Điểm cốt lõi:** không tồn tại một dạng chuỗi “canonical” dùng chung cho mọi hệ điều hành, proxy, router, thư viện URL, cơ chế lưu trữ và filesystem. Dạng đúng phụ thuộc vào **nơi chuỗi sẽ được diễn giải**.

Ví dụ trên một hệ POSIX thông thường:

~~~text
Đường dẫn đầu vào:
  /srv/app/files/reports/../secrets/keys.txt

Chuẩn hóa phần . và ..:
  /srv/app/files/secrets/keys.txt

Thư mục được phép:
  /srv/app/files/reports

Kết luận:
  Đường dẫn đã chuẩn hóa, nhưng nằm ngoài thư mục reports.
~~~

Một phép normalize hợp lệ về mặt cú pháp **có thể chứng minh rõ hơn rằng đích không được phép**; nó không tự động biến đích ấy thành an toàn.

## 3. Path trở thành cú pháp điều khiển ở đâu?

Nguồn dữ liệu có thể là query parameter **file**, phần path của URL, tên file trong multipart, entry name trong ZIP/TAR, trường **outputPath** của API nội bộ hoặc filename nằm trong database từ những lần upload trước.

~~~mermaid
flowchart TD
    U["Nguồn không tin cậy: URL, multipart,<br/>ZIP, đối tác, database"] --> D["HTTP router / decoder<br/>định nghĩa cách giải mã"]
    D --> V["Kiểm tra cú pháp và schema path<br/>từ chối biểu diễn không hỗ trợ"]
    V --> B["Chọn thư mục gốc và quyền<br/>theo server-side identity"]
    B --> R["Giải quyết đích theo semantics<br/>của nơi lưu trữ"]
    R --> O["Mở/ghi/xóa qua API an toàn<br/>neo thư mục hoặc storage ID"]
    O --> C["Xử lý file và nội dung<br/>giới hạn quyền, tài nguyên"]
    C --> S["SQL/HTML/shell/LLM<br/>phòng vệ tại từng sink"]
~~~

Mỗi lớp có thể diễn giải đường dẫn khác nhau. Một gateway có thể xử lý percent encoding trước khi forward; framework có thể giải mã tham số; ứng dụng lại gọi **decodeURIComponent**; filesystem sau cùng hiểu **..** hoặc ký tự phân cách. Rủi ro xuất hiện khi **validation nhìn thấy một dạng biểu diễn nhưng thao tác tệp dùng dạng khác**.

Câu hỏi phải đặt khi review là:

> “Chuỗi nào đã được kiểm tra, chuỗi nào thực sự đến filesystem, và có phép chuyển đổi nào xảy ra giữa hai thời điểm đó?”

## 4. Những cách biểu diễn đường dẫn cần lưu ý

### 4.1. Dot segment và đường dẫn tương đối

Trong nhiều hệ thống đường dẫn, **.** chỉ thư mục hiện tại và **..** chỉ thư mục cha. Ví dụ:

~~~text
docs/2026/../private/report.pdf
../../config/settings.yml
../uploads/receipt.pdf
~~~

Việc loại bỏ dấu **..** bằng tìm và thay thế đơn giản là cách làm yếu. Dữ liệu có thể dùng nhiều chuỗi phân cách, lồng các thành phần, hoặc đi qua bước giải mã khác ở downstream. Chính sách an toàn cho API nhận **tên tài liệu** có thể là: chỉ cho một identifier hoặc tên file đơn; tuyệt đối không cần nhận path nhiều cấp từ client.

Nếu nghiệp vụ thật sự hỗ trợ thư mục con, hãy kiểm tra **từng path component** sau khi xác định quy tắc parsing, thay vì ghép chuỗi rồi tìm substring.

### 4.2. Percent encoding trong URL

Trong URL, ký tự có thể được mã hóa theo dạng percent encoding:

~~~text
%2e      -> .
%2f      -> /
%5c      -> \
%2e%2e   -> ..
%252e    -> %2e sau một lần giải mã
~~~

Các dạng mã hóa một lần hoặc nhiều lần có thể tạo ra đường dẫn chứa dot segment **sau khi** một lớp validation đã chạy. Nếu tầng đầu kiểm tra chuỗi thô **%2e%2e** nhưng tầng sau giải mã thành **..**, hai tầng không còn đánh giá cùng một đối tượng.

Cách tiếp cận an toàn:

1. Xác định rõ **lớp nào sở hữu URL decoding** theo hợp đồng giữa proxy, router và ứng dụng.
2. Không tự gọi bộ giải mã lần thứ hai nếu framework đã trả tham số ở dạng decoded.
3. Từ chối chuỗi còn chứa biểu diễn mã hóa không được hỗ trợ hoặc có thể bị downstream giải mã tiếp.
4. Kiểm tra quy tắc path **sau phép biến đổi mà filesystem sẽ nhận**, đồng thời dùng cơ chế mở tệp không phụ thuộc hoàn toàn vào check chuỗi.

Không giải mã phần path và phần query theo cùng cách một cách tùy tiện: quy tắc dấu cộng, dấu phần trăm và dấu phân cách có thể khác nhau giữa các thành phần.

### 4.3. Dấu phân cách POSIX và Windows

Trên POSIX, dấu **/** là dấu phân cách path, trong khi backslash thường chỉ là một ký tự tên. Trên Windows, nhiều API nhận cả **/** lẫn **\\** làm dấu phân cách. Bởi vậy, chỉ tìm chuỗi **../** có thể bỏ sót dạng dùng backslash trên Windows hoặc một hệ thống xử lý path theo chuẩn Windows.

Một số dạng cần xét trong threat model:

| Đầu vào đại diện | Ý nghĩa hoặc nguy cơ |
| --- | --- |
| **../secret.txt** | Đi lên thư mục cha |
| **..\secret.txt** | Backslash có thể là phân cách trên Windows |
| **/etc/passwd** | Absolute path trên POSIX |
| **C:\Windows\...** | Absolute path với drive trên Windows |
| **C:relative.txt** | Drive-relative path có quy tắc riêng trên Windows |
| **\\server\share\file.txt** | UNC path tới mạng chia sẻ |
| **\\?\C:\...** | Device/extended-length path trong ngữ cảnh Windows |
| **report.txt:stream** | Alternate Data Stream trên một số filesystem Windows |
| **file.** hoặc **file ** | Có thể bị xử lý tên khác nhau trên Windows và các lớp API |
| **%2e%2e%2f** | Có thể tạo **../** sau URL decoding |

Danh sách chỉ minh họa semantics cần kiểm soát, không phải toàn bộ cú pháp nguy hiểm. Trên Windows, còn phải tính đến reserved device names như **CON**, **NUL**, **COM1**; quy tắc chữ hoa/thường, dấu chấm/khoảng trắng ở cuối và các khác biệt giữa thư viện, Win32 API và filesystem.

Nếu dịch vụ chỉ cần tên file đơn, chính sách allowlist chặt và **không nhận bất kỳ separator, drive prefix hay ký tự phân cách đặc biệt nào** là cách thiết kế dễ kiểm chứng hơn hỗ trợ mọi dạng đường dẫn.

### 4.4. Null byte, ký tự điều khiển và Unicode

Các hệ thống cũ hoặc kết nối ngôn ngữ cấp thấp từng có lỗi khi chuỗi chứa byte NUL **%00** bị cắt tại điểm truyền sang API C, khiến validation và thao tác thực tế nhìn thấy độ dài khác nhau. Runtime hiện đại thường từ chối NUL trong filesystem path, nhưng API vẫn nên quy định và từ chối dữ liệu điều khiển không cần thiết.

Unicode cũng cần chú ý. Có ký tự trông giống dấu chấm hoặc dấu phân cách nhưng là code point khác; một bước Unicode normalization, case folding, hoặc biến đổi của hệ thống khác có thể khiến hai chuỗi ban đầu khác nhau được xử lý như nhau.

Với **file ID** và tên lưu trữ kỹ thuật, dùng tập ký tự hẹp, ổn định (chẳng hạn chữ/số ASCII cùng một vài ký tự cho phép) thường đơn giản. Với **tên hiển thị người dùng**, có thể hỗ trợ Unicode rộng hơn, nhưng chỉ lưu làm metadata và escape đúng khi hiển thị.

**Không thực hiện Unicode normalization hoặc URL decoding nhiều lần một cách tự phát** để “làm sạch” path. Mỗi biến đổi phải có mục đích, thứ tự rõ ràng và được kiểm tra lại theo semantics đích.

## 5. Vì sao các biện pháp tưởng hợp lý vẫn sai?

### 5.1. Chỉ gọi normalize() rồi tin kết quả

~~~javascript
import path from "node:path";

const normalized = path.normalize(userInput);
// normalized vẫn có thể là "../../secret.txt" hoặc một path tuyệt đối.
// Hàm normalize không quyết định quyền truy cập.
~~~

Normalize là thao tác cú pháp, không phải authorization. Nó cũng không đảm bảo rằng symlink trong filesystem không dẫn ra ngoài thư mục được phép.

### 5.2. So sánh tiền tố chuỗi

Giả sử thư mục hợp lệ là:

~~~text
/srv/app/documents
~~~

Một đích khác:

~~~text
/srv/app/documents-private/secret.pdf
~~~

Vẫn bắt đầu bằng chuỗi **/srv/app/documents**, nhưng đó là **thư mục anh em**, không nằm trong cây documents. Vì thế, các điều kiện như **target.startsWith(root)** không kiểm tra ranh giới path component.

### 5.3. Ghép path trước khi xác thực

~~~javascript
// Không an toàn: client có thể quyết định cả các thành phần path.
const target = uploadRoot + "/" + req.query.filename;
await fs.promises.readFile(target);
~~~

Đặc biệt nguy hiểm nếu yêu cầu đến từ nhiều hệ điều hành hoặc đường dẫn được ghi vào queue rồi xử lý ở worker có semantics khác API server.

### 5.4. Blacklist một vài chuỗi

Từ chối đúng substring **../** hoặc thay nó bằng chuỗi rỗng có thể không kiểm soát được các dạng mã hóa, phân cách, absolute path, Windows drive hoặc symlink. Blacklist còn có thể làm hỏng filename hợp lệ theo nghiệp vụ.

Một chính sách **cho phép chính xác những gì chức năng cần** đáng tin cậy hơn: ví dụ tham số **documentId** phải là UUID; ứng dụng dùng ID để tra bản ghi và tự xây dựng storage key.

### 5.5. Chỉ kiểm tra lexical containment

Ngay cả khi đường dẫn trông nằm dưới **/srv/app/documents**, một thành phần có thể là symlink đến **/etc** hoặc một vùng ngoài root. Kiểm tra realpath cải thiện việc nhận biết đích tại một thời điểm, nhưng nếu kiểm tra xong rồi mới mở lại bằng pathname, kẻ có quyền thay đổi thư mục có thể tạo **time-of-check to time-of-use (TOCTOU)**.

Với dữ liệu nhạy cảm, thiết kế filesystem permission và API mở tệp an toàn quan trọng hơn việc chỉ so chuỗi.

## 6. Quy trình đề xuất: từ request đến thao tác tệp

### Bước 1. Xác định hợp đồng của tham số

Trước khi viết hàm normalize, xác định ứng dụng thực sự cần nhận:

| Nhu cầu | Đầu vào nên nhận | Quyền quyết định đường dẫn |
| --- | --- | --- |
| Tải một tài liệu đã lưu | **documentId** kiểu UUID/opaque ID | Server tra metadata và storage key |
| Upload ảnh đại diện | Byte file + tên hiển thị tùy chọn | Server tạo tên lưu trữ ngẫu nhiên |
| Chọn mẫu báo cáo | Enum **monthly**, **quarterly** | Server map enum sang path cố định |
| Duyệt tài liệu theo thư mục | ID thư mục + ID file hoặc path tương đối có schema rõ | Server kiểm tra quyền và containment |
| Giải nén ZIP | Entry name theo archive format | Extractor kiểm tra từng entry và target riêng |

Nếu có thể nhận ID hoặc enum thay vì đường dẫn tùy ý, phần lớn cú pháp traversal không còn là input của chức năng.

### Bước 2. Quy định một lần decoding

Tầng giao tiếp phải biết request body/query/path được giải mã ra sao. Nếu framework đã decode, sử dụng đúng kết quả ấy; không decode thêm trong business service.

Nếu hợp đồng yêu cầu tên file trong một field JSON, field đó là **chuỗi JSON**, không tự coi ký tự **%2f** là URL encoding. Nếu field là URL, dùng parser URL chuẩn và xác định rõ host, path, query, scheme trước khi chọn thành phần được phép.

Một tham số sẽ được xử lý qua hai service cần được vận chuyển dưới **một dạng đã thỏa thuận**; không để service A xác thực bản nguyên còn service B lại tự decode.

### Bước 3. Xác thực cấu trúc và thành phần

Đối với path tương đối, cần quyết định:

- Có cho phép thư mục con không, và tối đa bao nhiêu cấp?
- Dấu phân cách hợp lệ duy nhất là gì?
- Có cho phép thành phần rỗng, **.**, **..**, dấu **/** đầu/cuối không?
- Có chấp nhận drive/UNC path, ký tự điều khiển hoặc colon không?
- Có cần kiểm tra ký tự và độ dài từng component cũng như tổng độ dài?
- Có chấp nhận filename Unicode và biến đổi Unicode nào không?

**Từ chối dữ liệu không hợp lệ**, thay vì cắt/loại bỏ các đoạn đáng ngờ để cố tạo ra một path mới. Việc tự sửa có thể khiến hai input khác nhau cùng chỉ vào một tệp và làm sai quyền truy cập.

### Bước 4. Chọn root đáng tin cậy và kiểm tra quyền

Root phải đến từ cấu hình server hoặc metadata đã được kiểm soát. Không lấy **tenantId**, **rootDir** hay **basePath** do client gửi làm bằng chứng phân quyền.

Xác thực người dùng trước, tra bản ghi sở hữu và quyền thao tác trên document/tenant rồi mới chọn storage key. Đối với upload, ghi vào vùng private và cấp quyền thông qua ID; đối với download, kiểm tra quyền lần nữa ở endpoint tải.

### Bước 5. Giải quyết và mở theo semantics thực tế

Chỉ sử dụng thư viện path đúng hệ điều hành và hệ lưu trữ đang dùng. Khi cần giới hạn trong một cây thư mục POSIX mà thư mục có thể bị thay đổi, ưu tiên API neo theo **directory file descriptor**, kiểm tra symlink và thao tác mở an toàn; ví dụ minh họa ở mục 8.

Nếu dùng object storage, namespace theo tenant/object ID và kiểm tra ACL/ownership bằng dữ liệu server. **Object key không phải lúc nào cũng có semantics thư mục giống filesystem**: dấu slash có thể chỉ là ký tự trong key. Không tự áp dụng quy tắc filesystem cho S3/GCS hay ngược lại mà không hiểu API đích.

### Bước 6. Bảo vệ điểm sử dụng tiếp theo

Tên file, nội dung tệp và metadata vẫn có thể đi vào database, HTML, template, shell, LDAP/XPath hoặc LLM. Cần phòng vệ tương ứng:

- SQL: tham số hóa truy vấn, allowlist các identifier động.
- Shell: dùng API thư viện hoặc executable với danh sách argument và không qua shell.
- HTML: output encoding đúng ngữ cảnh; không dùng filename làm HTML thô.
- Template: template do ứng dụng kiểm soát, dữ liệu chỉ được bind như giá trị.
- Prompt: nội dung tài liệu tải lên là dữ liệu không tin cậy, không phải chỉ thị có quyền.

## 7. Ví dụ Node.js: kiểm tra containment về mặt cú pháp

Đoạn sau giúp phát hiện việc một đường dẫn **sau lexical resolution** nằm ngoài root. Nó dùng **path.relative** thay vì so chuỗi tiền tố.

~~~javascript
import path from "node:path";

function isLexicallyInside(root, userRelative) {
  if (typeof userRelative !== "string" || userRelative.length === 0) {
    return false;
  }

  if (path.isAbsolute(userRelative)) {
    return false;
  }

  const rootAbsolute = path.resolve(root);
  const candidate = path.resolve(rootAbsolute, userRelative);
  const relative = path.relative(rootAbsolute, candidate);

  return relative !== ""
    && relative !== ".."
    && !relative.startsWith(".." + path.sep)
    && !path.isAbsolute(relative);
}

// Ví dụ trên máy POSIX:
console.log(isLexicallyInside("/srv/app/docs", "2026/report.pdf")); // true
console.log(isLexicallyInside("/srv/app/docs", "../secret.txt"));   // false
~~~

**Giới hạn quan trọng của ví dụ:**

1. Đây là **lexical containment**, không phải lệnh cho phép truy cập file. Nếu thư mục con là symlink, kết quả có thể là **true** nhưng file thực tế nằm ngoài root.
2. Semantics phụ thuộc **path** của runtime hiện tại. Đừng dùng **path.posix** để bảo vệ filesystem Windows, hoặc ngược lại.
3. Ví dụ không kiểm tra quyền, loại file, parser, Unicode, malformed URL encoding hay race condition.
4. Nếu nghiệp vụ cho phép chọn chính root như một tài nguyên, có thể điều chỉnh điều kiện **relative !== ""**; ở đây cố ý yêu cầu một entry bên dưới root.
5. Trong ứng dụng production, còn cần giới hạn tổng độ dài, tập ký tự/từng component và đường truy cập filesystem không theo symlink không mong muốn.

Đoạn code hữu ích để **giải thích lỗi kiểm tra tiền tố** và làm lớp lọc sơ bộ. Nó chưa phải giải pháp hoàn chỉnh để mở file do client chỉ định.

## 8. Ví dụ POSIX: mở file neo theo thư mục gốc

Khi nghiệp vụ thật sự cần path tương đối nhiều cấp trong một vùng private, một kỹ thuật mạnh hơn so với **resolve rồi open** là mở từng component qua **directory file descriptor**. Trên hệ POSIX có hỗ trợ các cờ tương ứng, **O_NOFOLLOW** giúp từ chối symlink ở thành phần đang mở; **O_DIRECTORY** yêu cầu thành phần trung gian là thư mục.

Ví dụ Python dưới đây áp dụng chính sách đơn giản: path dùng dấu **/**, có ít nhất một component, chỉ cho ký tự ASCII trong allowlist và không cho **.** hay **..**. Mọi phép mở đều neo từ root đã được server cấu hình.

~~~python
import os
import re
import stat
from typing import BinaryIO

# Ví dụ dành cho POSIX có O_DIRECTORY và O_NOFOLLOW.
COMPONENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")

def open_document_in_root(root_dir: str, relative_name: str) -> BinaryIO:
    if not isinstance(relative_name, str) or not relative_name:
        raise ValueError("Empty path")

    # Bộ gọi phải đưa vào chuỗi đã được giải mã đúng một lần
    # theo hợp đồng API. Hàm này không tự percent-decode.
    if len(relative_name) > 512:
        raise ValueError("Path too long")

    if "\\" in relative_name or relative_name.startswith("/"):
        raise ValueError("Unsupported path syntax")

    components = relative_name.split("/")
    if not 1 <= len(components) <= 8:
        raise ValueError("Unsupported path depth")

    if any(
        part in (".", "..") or COMPONENT.fullmatch(part) is None
        for part in components
    ):
        raise ValueError("Invalid path component")

    directory_flags = (
        os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    )

    root_fd = os.open(root_dir, directory_flags)
    current_fd = root_fd

    try:
        for component in components[:-1]:
            next_fd = os.open(
                component,
                directory_flags,
                dir_fd=current_fd
            )
            if current_fd != root_fd:
                os.close(current_fd)
            current_fd = next_fd

        # O_NONBLOCK giúp tránh bị kẹt ở một số file đặc biệt,
        # rồi fstat sẽ bắt buộc loại regular file.
        file_flags = (
            os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC
            | getattr(os, "O_NONBLOCK", 0)
        )
        file_fd = os.open(
            components[-1],
            file_flags,
            dir_fd=current_fd
        )
        try:
            metadata = os.fstat(file_fd)
            if not stat.S_ISREG(metadata.st_mode):
                raise ValueError("Not a regular file")
            stream = os.fdopen(file_fd, "rb")
            return stream
        except:
            os.close(file_fd)
            raise
    finally:
        os.close(current_fd)
        if current_fd != root_fd:
            os.close(root_fd)
~~~

**Ý nghĩa và phạm vi của ví dụ:**

- **root_dir** phải là đường dẫn do server cấu hình, thuộc vùng filesystem được kiểm soát và có quyền truy cập hạn chế; không cho client cung cấp root.
- Hàm không cho dot segments, absolute path, backslash, chuỗi phần trăm còn nguyên hoặc ký tự ngoài ASCII allowlist. Đây là **chính sách của ví dụ**, không phải quy tắc bắt buộc cho mọi hệ thống.
- Mỗi bước mở thư mục tiếp theo được neo theo descriptor của thư mục trước, và yêu cầu không đi qua symbolic link ở chính thành phần đó. Điều này giảm rủi ro đổi symlink giữa bước kiểm tra và bước mở so với thao tác **realpath rồi open pathname**.
- Kiểm tra **fstat** trên descriptor vừa mở, nên xác nhận loại của chính file đang được đọc, không kiểm tra một tên tệp rồi mới mở lại.
- Với môi trường nhiều người ghi vào cùng cây thư mục, cần tiếp tục xem xét **hard link, mount/bind mount, quyền thay đổi thư mục, chính sách owner và race nghiệp vụ**. Ví dụ không tự động chống mọi cách dẫn tới dữ liệu nhạy cảm nếu attacker kiểm soát nội dung cả cây thư mục.
- API/flag có thể không sẵn có hoặc khác semantics trên Windows và một số filesystem. Không dùng nguyên ví dụ này như giải pháp đa nền tảng.
- Đọc file cũng cần giới hạn dung lượng và kiểm tra authorization. Trong hệ thống thực, cách đơn giản hơn thường là **lưu file dưới key server tạo** và mở trực tiếp từ metadata đã xác thực.

Không nên mô phỏng **O_NOFOLLOW** bằng cách gọi **is_symlink()** rồi mở path trong hai bước: giữa hai bước, filesystem có thể thay đổi.

## 9. Symlink, junction và race condition

### 9.1. Vì sao canonical path vẫn cần xem xét?

Giả sử:

~~~text
Root hợp lệ:
  /srv/app/documents

Một thành phần:
  /srv/app/documents/shared -> /srv/secrets

Input:
  shared/config.txt
~~~

Về chữ, input là relative path dưới **documents**. Nhưng nếu **shared** là symlink, thao tác mở file có thể trỏ đến **/srv/secrets/config.txt**. Phép **path.normalize** không đọc symlink và không phát hiện điều này.

Một cách kiểm tra dựa trên **realpath** có thể nhận ra đường dẫn vật lý ở thời điểm kiểm tra. Tuy nhiên:

~~~text
T1: Kiểm tra realpath của shared/config.txt => ở trong root
T2: Kẻ khác thay đổi shared thành symlink tới thư mục ngoài
T3: Ứng dụng mở lại shared/config.txt bằng pathname => trỏ ra ngoài
~~~

Đây là một ví dụ **TOCTOU**. Khả năng khai thác phụ thuộc việc attacker có được thay đổi thành phần path hay không; giảm quyền ghi trên cây lưu trữ và tránh re-open bằng pathname là những kiểm soát quan trọng.

### 9.2. Windows junction và reparse point

Trên Windows, **junction, symbolic link và các reparse point** có thể thay đổi đích truy cập. Phân tích chỉ dựa trên dấu phân cách hay kiểm tra một lần các chuỗi path chưa đủ. Nếu phải hỗ trợ Windows, chọn API và cờ mở handle phù hợp, xác minh loại đối tượng/đích và quy định rõ việc có cho phép theo reparse point hay không.

Không giả định rằng một hàm path chuẩn hóa trên Node.js/Python tự phát hiện và giải quyết đầy đủ tất cả dạng link trên mọi môi trường.

### 9.3. Hard link, mount và thư mục có thể ghi

Ngay cả khi cấm symlink, một thư mục cho phép attacker tạo hard link hoặc thao tác mount vẫn cần cơ chế riêng. Thư mục upload/quarantine nên do dịch vụ kiểm soát, có permission phù hợp và không cho chủ thể không tin cậy sửa tùy tiện. Quyền filesystem cùng container/sandbox là một phần của trust boundary.

## 10. Các trường hợp cần chính sách riêng

### 10.1. File upload và tên file gốc

Khi nhận multipart/form-data, trường **filename** của **Content-Disposition** do client cung cấp. Đừng dùng nó trực tiếp làm path lưu file.

Thiết kế phù hợp:

1. Xác thực quyền upload vào tài nguyên hoặc tenant.
2. Kiểm tra giới hạn request, số part, kích thước và loại file.
3. Tạo **UUID/opaque ID** ở server, map sang storage key không chứa chuỗi path do user quyết định.
4. Lưu file trong vùng private/quarantine, không để client tự chọn thư mục đích.
5. Lưu original filename như **metadata hiển thị**, có giới hạn và escape khi render.
6. Chỉ phát/tải file sau khi kiểm tra quyền và trạng thái an toàn.

Tương tự, thư mục output của các công cụ chuyển đổi tệp phải do server chọn. Nếu truyền filename cho chương trình ngoài, không ghép nó thành chuỗi lệnh shell.

### 10.2. Giải nén archive và Zip Slip

ZIP/TAR lưu tên từng entry. Một entry có thể có **../**, path tuyệt đối hoặc một symlink. Nếu extractor ghép entry name vào thư mục đích và ghi luôn, dữ liệu trong archive có thể điều khiển nơi ghi file: đây là nhóm lỗi **Zip Slip / archive traversal**.

Các nguyên tắc cần có:

- Kiểm tra tên entry theo semantics extractor và nền tảng đích; từ chối absolute path, traversal, drive/UNC syntax, entry đặc biệt và tên không hỗ trợ.
- Với archive có nested paths, kiểm tra containment theo path components và thao tác giải nén an toàn, tính đến symlink/hardlink có thể có trong archive hoặc tồn tại sẵn ở đích.
- Không để archive ghi đè file ứng dụng, script khởi động hay dữ liệu tenant khác.
- Đặt giới hạn số entry, tổng byte giải nén, độ sâu, thời gian và tỷ lệ nén; path an toàn không ngăn **decompression bomb**.
- Giải nén ở vùng cách ly với quyền tối thiểu, rồi mới chuyển những file đã qua kiểm tra sang vùng sử dụng.

Một entry đầu tiên tạo symlink, entry tiếp theo ghi xuyên qua symlink cũng có thể nguy hiểm. Vì thế, không chỉ validate từng tên tệp độc lập rồi tin trạng thái thư mục sẽ không thay đổi.

### 10.3. Static file server và download API

Một API dạng **GET /download?file=...** cho client chọn path tương đối dễ mắc lỗi. Thay bằng **GET /documents/{documentId}**:

~~~text
GET /documents/df083e49-5bb6-43aa-8b8d-14e620a6c1b4
  -> xác thực người gọi
  -> truy vấn document metadata + owner/tenant
  -> kiểm tra quyền và trạng thái
  -> lấy storage key do server tạo
  -> trả nội dung với Content-Type/Disposition phù hợp
~~~

Cách này biến path thành chi tiết triển khai nội bộ. Tuy nhiên, ID không phải cơ chế authorization: đoán được ID vẫn phải bị từ chối nếu không có quyền.

Với static server, kiểm tra cấu hình document root, cơ chế phục vụ dotfiles, xử lý percent encoding, symlink, fallback route và sự khác biệt chuẩn hóa giữa reverse proxy/web server/app.

### 10.4. URL path và reverse proxy

Các thành phần xử lý URL có thể áp dụng quy tắc khác nhau cho **%2F**, **%5C**, dấu **..**, dấu slash lặp hoặc dấu chấm trong URL. Router có thể xử lý RFC 3986 dot-segment cho đường dẫn URL, nhưng điều đó **không đồng nghĩa** với path semantics của filesystem.

Nếu gateway cho phép một path nhưng upstream chuẩn hóa thành tài nguyên khác, có thể xuất hiện lỗi routing, cache, authorization hoặc đọc file sai phạm vi. Các lớp phải thống nhất về dạng canonical được dùng để **so khớp route, ký request, kiểm tra quyền và thực thi**.

Với signed URL hoặc request signature, cần tuân theo đúng **canonical request algorithm** của giao thức. Tự thay đổi thứ tự decode, normalize hoặc encode sau bước ký có thể làm signature validation và route xử lý khác nhau.

### 10.5. Đường dẫn từ database và queue

Một path đã lưu trong DB chưa chắc là đáng tin. Nó có thể được người dùng đưa vào từ trước, do một job khác ghi hoặc có nguồn gốc từ đối tác. Đây là nguy cơ **second-order traversal**: lần ghi trước đó vô hại, nhưng lần đọc sau lại mở file theo chuỗi ấy.

Consumer của queue, cron job và tác vụ chuyển đổi vẫn cần dùng quy tắc path của chính sink. Không suy rằng “dữ liệu đã ở database” nghĩa là đã được canonicalize và authorized cho mọi thao tác về sau.

## 11. Bảo vệ theo ngữ cảnh khi đường dẫn đi xa hơn filesystem

| Điểm sử dụng | Lỗi có thể xảy ra | Phòng vệ |
| --- | --- | --- |
| Filesystem read/write/delete | Traversal, symlink, ghi đè ngoài root | ID server tạo, root riêng, kiểm tra component, API mở an toàn, quyền tối thiểu |
| Object storage | Key vượt prefix theo lỗi ứng dụng, truy cập sai tenant | Map key từ metadata server, ACL, authorization theo object/tenant |
| OS command | Nối filename thành shell command, tên bắt đầu bằng dấu **-** bị hiểu là option | Gọi API không qua shell, argument array, **--** khi CLI hỗ trợ, allowlist tool/option |
| SQL/NoSQL | Ghép path hoặc filename vào query string/filter object | Parameterized query, schema cụ thể và allowlist identifier |
| HTML/template | Filename được render thành markup hoặc template expression | Output encoding đúng ngữ cảnh, template do server kiểm soát |
| Logs | Filename có control characters làm giả dòng log | Structured logging, encode control characters, giới hạn độ dài |
| File parser/LLM | Nội dung tệp chứa script, entity, template hoặc prompt độc hại | Parser cô lập, tắt cơ chế nguy hiểm không cần thiết, coi văn bản là dữ liệu |
| Archive extraction | Entry name có traversal hoặc symlink | Secure extraction, giới hạn byte/entry/depth, sandbox |

**Path normalization là bảo vệ một loại diễn giải: cú pháp đường dẫn.** Nó không làm một filename an toàn khi đi vào shell, SQL, HTML hoặc prompt. Khi dữ liệu đổi ngữ cảnh, cần biện pháp tương ứng tại ngữ cảnh mới.

## 12. Kiểm thử: từ biểu diễn đến thao tác thực tế

Bộ kiểm thử cần dựa trên **threat model và nền tảng cụ thể**, gồm cả API parser/router, hệ điều hành, filesystem và service downstream. Không chỉ nhìn kết quả một hàm normalize; kiểm tra file thực sự được đọc/ghi và có vượt vùng cho phép hay không.

| Nhóm | Đầu vào hoặc tình huống | Kỳ vọng |
| --- | --- | --- |
| Tên hợp lệ | **2026/report.pdf** nếu hợp đồng cho path 2 cấp | Chỉ mở file thuộc root và có quyền |
| Dot segment | **../secret.txt**, **a/../../b** | Từ chối hoặc không bao giờ truy cập ngoài root |
| Đường dẫn tuyệt đối | **/etc/passwd** | Từ chối |
| Windows syntax | Backslash traversal, drive path, UNC path | Xử lý theo policy nền tảng, không vượt root |
| URL encoding | Encoded dot/slash/backslash và percent encoding lồng | Không có khác biệt giữa giá trị đã validate và giá trị được dùng |
| Thành phần rỗng | **a//b**, slash đầu/cuối, chuỗi rỗng | Chấp nhận hoặc từ chối nhất quán theo hợp đồng |
| Tên đặc biệt | Dot, dot-dot, colon, tên thiết bị Windows, trailing dot/space | Không dẫn tới đối tượng khác với đối tượng được cấp phép |
| Unicode | Ký tự kết hợp, ký tự giống dấu chấm, case folding | Không có khác biệt normalize giữa các tầng; policy rõ ràng |
| Null/control chars | NUL, newline, tab | Từ chối hoặc xử lý đúng dạng dữ liệu, không cắt chuỗi |
| Symlink | Thư mục con là symlink tới nơi khác | Không mở tệp ngoài root nếu policy cấm |
| Race condition | Thành phần path được đổi giữa kiểm tra và mở | Cơ chế mở neo descriptor/ACL chặn vượt ranh giới |
| Archive | Entry có traversal, absolute path, symlink trước file tiếp theo | Không ghi file ra ngoài sandbox |
| Cross-tenant | Path hợp lệ nhưng trỏ tới file tenant khác | Authorization từ chối |
| Stored path | DB/queue chứa chuỗi traversal từ trước | Consumer không sử dụng path như quyền truy cập |
| Kiểm tra lỗi | File không tồn tại, path dài, permission denied | Lỗi được xử lý an toàn; không lộ path nhạy cảm |
| Nội dung tệp | Filename hợp lệ nhưng nội dung độc hại | Bảo vệ parser/sink riêng; filename check không thay thế scan |

### Tiêu chí kiểm chứng end-to-end

Với trường hợp bị từ chối, xác minh **không có side effect ngoài dự kiến**: không đọc tệp nhạy cảm, không ghi đè cấu hình, không tạo file ngoài vùng cho phép, không gọi shell theo chuỗi không tin cậy, không trả nội dung cross-tenant.

Với trường hợp hợp lệ, xác minh vẫn hỗ trợ chức năng: người dùng được tải đúng file có quyền truy cập, Unicode hiển thị chính xác nếu nghiệp vụ cho phép, filename trùng không ghi đè nhau, và ký tự đặc biệt trong tên hiển thị vẫn được escape an toàn.

Khi có nhiều service hoặc một gateway phía trước, kiểm thử cùng một request ở **đường đi production tương đương**. Unit test trực tiếp hàm normalize có thể bỏ sót bước decode của gateway và router.

## 13. Checklist review thiết kế

- [ ] Đã xác định rõ đường dẫn là URL path, local filesystem path, archive entry hay object storage key.
- [ ] Đã liệt kê các lớp decode/normalize và bảo đảm chúng xử lý nhất quán trước validation và truy cập.
- [ ] Đã ưu tiên opaque ID/enum và storage key do server tạo thay cho filename/path do client chọn.
- [ ] Đã quy định tuyệt đối/tương đối, separator, dot segment, độ sâu, độ dài và tập ký tự cho phép.
- [ ] Đã xét POSIX/Windows semantics, drive/UNC, case sensitivity, reserved names và Unicode khi phù hợp nền tảng.
- [ ] Đã tránh blacklist substring, so sánh prefix chuỗi và giả định **normalize()** đủ bảo mật.
- [ ] Đã kiểm tra root, tenant, owner và quyền trên đúng tài nguyên đích.
- [ ] Đã xử lý symlink/junction/TOCTOU bằng API và permission thích hợp với filesystem.
- [ ] Đã cô lập archive extraction và giới hạn số entry, byte, độ sâu, thời gian.
- [ ] Đã bảo vệ SQL, shell, HTML, template và LLM nếu filename/nội dung tệp đi tới các sink đó.
- [ ] Đã có test tích hợp cho encoding nhiều lớp, link/race, cross-tenant và hành vi ghi/đọc thực tế.

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Endpoint nhận **filename**, gọi **path.normalize(filename)** rồi ghép dưới thư mục root. Như vậy đã chống path traversal chưa?

**Trả lời:** Chưa. Normalize có thể tạo một path ra ngoài root nếu input chứa dot segment; nó cũng không kiểm tra symlink, quyền và race. Ưu tiên dùng ID server tạo; nếu cần relative path, kiểm tra cấu trúc, containment và mở bằng API bảo đảm ranh giới theo filesystem đích.

**Câu 2.** Vì sao **startsWith(root)** là kiểm tra containment không đủ?

**Trả lời:** Chuỗi **/srv/app/documents-private** bắt đầu bằng **/srv/app/documents** nhưng không nằm trong thư mục documents. Containment phải xét ranh giới path component và semantics của hệ lưu trữ.

**Câu 3.** Một reverse proxy xác thực URL ở dạng **%2e%2e%2f**, sau đó backend decode rồi mở filesystem path. Vấn đề nằm ở đâu?

**Trả lời:** Proxy và backend kiểm tra/sử dụng **hai biểu diễn khác nhau**. Phải quy định decoding rõ ràng, kiểm tra dạng được filesystem dùng, không decode lặp tùy tiện và kiểm soát mở tệp tại sink.

**Câu 4.** Ứng dụng đã dùng **realpath()**, kiểm tra rằng đích nằm trong root, rồi gọi **open()** bằng pathname. Có chắc an toàn khi thư mục con do attacker có quyền sửa không?

**Trả lời:** Không. Symlink hoặc một thành phần path có thể bị đổi giữa lần check và lần mở (**TOCTOU**). Cần hạn chế quyền sửa cây thư mục và dùng API mở tệp neo descriptor/handle phù hợp.

**Câu 5.** Tệp ZIP chứa các entry có tên trông hợp lệ; một entry đầu tiên tạo symlink đến vùng ngoài, entry sau ghi vào đường dẫn nằm dưới symlink đó. Chỉ kiểm tra entry name đã đủ chưa?

**Trả lời:** Chưa. Bên cạnh kiểm tra tên, extractor phải kiểm soát loại entry, symlink/hardlink, trạng thái filesystem trong quá trình giải nén và thao tác ghi an toàn vào sandbox.

**Câu 6.** Ứng dụng đổi API từ filename sang documentId UUID. Có thể bỏ kiểm tra authorization không?

**Trả lời:** Không. UUID chỉ giảm bề mặt cú pháp path do client điều khiển; mọi lần đọc/ghi/tải vẫn phải kiểm tra quyền trên tài nguyên theo user/tenant hiện tại.

## Kết luận

**Path normalization làm rõ cách một chuỗi được diễn giải thành đường dẫn; nó không tự cấp quyền hoặc bảo đảm đường dẫn ở trong vùng an toàn.** Để ngăn traversal và các lỗi liên quan, cần thống nhất decoding, giới hạn cú pháp đầu vào, tránh cho client quyết định storage path, chọn root từ cấu hình đáng tin cậy, kiểm tra authorization và mở tệp bằng API phù hợp với filesystem. Khi tên hoặc nội dung tệp được chuyển sang SQL, shell, HTML, template hay AI, tiếp tục dùng phòng vệ theo đúng ngữ cảnh của sink đó.
