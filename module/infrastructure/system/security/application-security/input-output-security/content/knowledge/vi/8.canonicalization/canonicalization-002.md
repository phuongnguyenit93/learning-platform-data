# Unicode normalization và ký tự tương đương

Một chuỗi nhìn giống nhau trên màn hình có thể được biểu diễn bằng nhiều dãy mã Unicode khác nhau. Ví dụ, chữ “é” có thể là một code point U+00E9 hoặc là chữ “e” U+0065 theo sau bởi dấu sắc kết hợp U+0301. Người dùng thường xem hai cách viết này là cùng một ký tự, nhưng phép so sánh chuỗi theo byte hoặc code point có thể coi chúng khác nhau.

Sự khác biệt đó ảnh hưởng tới kiểm tra trùng lặp, đăng nhập, phân quyền, tên tệp, URL, tìm kiếm và đối chiếu dữ liệu giữa các hệ thống. Nếu một tầng kiểm tra một dạng nhưng tầng sau lại diễn giải dạng khác, dữ liệu có thể vượt qua validation hoặc trỏ tới tài nguyên không như dự kiến.

Unicode normalization đưa những chuỗi tương đương theo một quy tắc xác định về biểu diễn chuẩn. Tuy nhiên, normalization không giải quyết mọi trường hợp ký tự nhìn giống nhau. Một chữ Latin và một chữ Cyrillic có thể trông gần như giống hệt nhưng vẫn là hai ký tự khác nhau. Vì vậy, ứng dụng cần chọn đúng chính sách theo từng loại dữ liệu, giữ nhất quán giữa các tầng và không nhầm normalization với output encoding hay kiểm tra quyền.

## Kết quả cần đạt

Sau bài học, người phát triển có thể:

- Giải thích vì sao cùng một ký tự hiển thị có thể có nhiều biểu diễn Unicode.
- Phân biệt canonical equivalence, compatibility equivalence và các ký tự đồng dạng về hình thức.
- Chọn NFC, NFD, NFKC hoặc NFKD theo mục đích và tác động tới ý nghĩa dữ liệu.
- Thiết kế cách chuẩn hóa username, tên hiển thị, mã định danh, đường dẫn, tên tệp và dữ liệu tìm kiếm.
- Nhận diện rủi ro từ ký tự đồng dạng, ký tự vô hình, dấu kết hợp và điều khiển hướng văn bản.
- Áp dụng normalization nhất quán trước khi so sánh hoặc kiểm tra uniqueness, đồng thời bảo toàn dữ liệu gốc khi cần.
- Kiểm thử Unicode ở các ranh giới API, database, filesystem và hệ thống tích hợp.

## 1. Vì sao Unicode có nhiều biểu diễn

Unicode gán một mã code point cho mỗi ký tự hoặc thành phần văn bản. Một ký tự người dùng cảm nhận được có thể được tạo bởi một code point hoặc nhiều code point kết hợp.

Cần phân biệt ba khái niệm:

- **Byte:** đơn vị lưu trữ của encoding như UTF-8.
- **Code point:** giá trị mã Unicode, ví dụ U+00E9.
- **Grapheme cluster:** đơn vị mà người đọc thường cảm nhận là một ký tự hiển thị. Một grapheme cluster có thể gồm nhiều code point.

Một ký tự có dấu có thể được mã hóa sẵn thành một code point hoặc được tạo bằng chữ cái cộng dấu kết hợp. Emoji cũng có thể gồm nhiều code point, ví dụ emoji có màu da, cờ hoặc chuỗi nghề nghiệp ghép bằng zero-width joiner. Do đó, độ dài theo byte, code point và ký tự hiển thị không giống nhau.

### 1.1 Hai biểu diễn của chữ é

Ví dụ minh họa hai chuỗi có thể hiển thị giống nhau:

| Dạng | Code point | Ý nghĩa |
|---|---|---|
| Dạng dựng sẵn | U+00E9 | LATIN SMALL LETTER E WITH ACUTE |
| Dạng phân rã | U+0065 U+0301 | LATIN SMALL LETTER E + COMBINING ACUTE ACCENT |

Hai chuỗi này là *canonical equivalent*. Chúng có cách biểu diễn khác nhau nhưng Unicode xác định chúng tương đương về mặt chuẩn tắc.

Nếu hệ thống so sánh byte trực tiếp, chúng có thể khác nhau. Nếu hệ thống chuẩn hóa cả hai về cùng một dạng, phép so sánh có thể nhất quán.

### 1.2 Không phải mọi ký tự trông giống nhau đều tương đương

Các ví dụ sau có thể trông giống nhau hoặc gần giống nhau nhưng không nhất thiết được Unicode normalization chuyển thành cùng một chuỗi:

- Chữ Latin **a** U+0061 và chữ Cyrillic **а** U+0430.
- Chữ Latin **o** và chữ Hy Lạp omicron.
- Chữ số ASCII **0** và chữ O hoa.
- Ký tự có dấu gạch nối khác nhau, dấu nháy cong và dấu nháy thẳng.
- Các ký tự từ những hệ chữ khác nhau có hình dạng gần giống.

Đây là nhóm *confusable characters* hoặc ký tự đồng dạng. Normalization xử lý các dạng tương đương theo bảng ánh xạ Unicode; nó không biến mọi ký tự nhìn giống nhau thành một ký tự duy nhất.

Không nên dùng phép so sánh hình ảnh hoặc normalization đơn thuần để quyết định hai tài khoản có phải cùng một người hay không.

## 2. Các dạng Unicode normalization

Unicode định nghĩa bốn dạng normalization phổ biến:

| Dạng | Tên | Mục tiêu |
|---|---|---|
| NFC | Canonical Composition | Phân rã chuẩn tắc rồi kết hợp về dạng dựng sẵn khi có thể |
| NFD | Canonical Decomposition | Phân rã ký tự theo tương đương chuẩn tắc |
| NFKC | Compatibility Composition | Phân rã cả tương đương tương thích rồi kết hợp |
| NFKD | Compatibility Decomposition | Phân rã cả tương đương tương thích, không kết hợp lại |

### 2.1 NFC và NFD: tương đương chuẩn tắc

NFC và NFD giữ các khác biệt có ý nghĩa theo định nghĩa canonical equivalence, nhưng biểu diễn theo cách khác nhau.

- NFC thường hữu ích cho dữ liệu văn bản được lưu hoặc so sánh trong ứng dụng vì nó kết hợp các chuỗi tương đương về một dạng dựng sẵn khi có thể.
- NFD phân rã ký tự thành các thành phần chuẩn tắc. Nó hữu ích trong một số tác vụ xử lý văn bản, tìm kiếm hoặc phân tích dấu, nhưng không nên tự áp dụng cho mọi trường.

Ví dụ với chữ é:

- NFC thường đưa U+0065 U+0301 về U+00E9.
- NFD đưa U+00E9 về U+0065 U+0301.

Cả hai dạng vẫn biểu diễn cùng nội dung chuẩn tắc.

### 2.2 NFKC và NFKD: tương đương tương thích

NFKC và NFKD áp dụng thêm các phép phân rã compatibility. Chúng có thể gộp những ký tự có cách trình bày đặc biệt về dạng thông thường hơn.

Ví dụ:

- Ký tự fullwidth **Ａ** có thể được chuẩn hóa về chữ **A** ASCII.
- Chữ ghép dạng ligature như **ﬁ** có thể được phân rã thành **f** và **i**.
- Một số chữ số khoanh tròn hoặc ký tự chỉ số trên có thể được chuyển thành ký tự cơ sở tương ứng.

Điều này hữu ích trong một số loại identifier hoặc tìm kiếm, nhưng có thể làm mất khác biệt trình bày hoặc ý nghĩa mà nghiệp vụ muốn giữ. NFKC không phải lựa chọn mặc định cho mọi nội dung văn bản.

### 2.3 Chọn dạng nào

- Dùng NFC khi cần hợp nhất các biểu diễn canonical equivalent mà vẫn giữ khác biệt compatibility.
- Dùng NFD khi một quy trình cụ thể cần biểu diễn phân rã chuẩn tắc.
- Dùng NFKC khi hợp đồng của một trường cho phép gộp cả các dạng tương thích, chẳng hạn một số identifier có chính sách chuẩn hóa chặt.
- Dùng NFKD cho các tác vụ phân tích hoặc xử lý yêu cầu dạng phân rã compatibility; hiếm khi cần làm dạng lưu trữ chung.

Chính sách cần được xác định theo trường dữ liệu và được dùng thống nhất trong đăng ký, đăng nhập, tìm kiếm, uniqueness và truy cập tài nguyên.

## 3. Normalization trong code

Nhiều ngôn ngữ có thư viện Unicode normalization. Hãy dùng thư viện chuẩn được duy trì thay vì tự viết thuật toán thay thế ký tự.

Ví dụ JavaScript:

~~~ts
const composed = "\u00E9";
const decomposed = "\u0065\u0301";

console.log(composed === decomposed); // false

console.log(composed.normalize("NFC") === decomposed.normalize("NFC"));
// true

console.log(composed.normalize("NFD") === decomposed.normalize("NFD"));
// true
~~~

**String.prototype.normalize** hỗ trợ NFC, NFD, NFKC và NFKD. Không truyền dạng tùy ý hoặc tự thay thế từng dấu bằng regex.

### 3.1 Chuẩn hóa ở một ranh giới xác định

Một luồng hợp lý cho identifier có thể là:

1. Giải mã request theo encoding được công bố, ví dụ UTF-8 nghiêm ngặt.
2. Từ chối chuỗi có encoding sai hoặc dữ liệu Unicode không hợp lệ theo quy tắc parser.
3. Chuẩn hóa theo chính sách của trường, ví dụ NFC.
4. Kiểm tra độ dài, tập ký tự, script được phép và quy tắc nghiệp vụ trên dạng đã chuẩn hóa.
5. Tạo khóa so sánh hoặc lookup từ dạng canonical.
6. Lưu dạng canonical và, nếu cần hiển thị nguyên bản, lưu thêm dạng gốc đã kiểm soát.
7. Dùng cùng khóa canonical trong kiểm tra uniqueness và truy vấn.

Điểm quan trọng là mọi bước quyết định phải dùng cùng một biểu diễn. Nếu validator kiểm tra chuỗi A nhưng database tra cứu chuỗi B sau một phép chuẩn hóa khác, hai tầng có thể bất đồng.

Không nên chuẩn hóa lặp đi lặp lại ở mỗi tầng với chính sách khác nhau. Xác định ranh giới chuẩn hóa, kiểu dữ liệu đã chuẩn hóa và hợp đồng giữa các tầng.

### 3.2 Chuẩn hóa không thay thế validation

NFC có thể khiến hai chuỗi canonical equivalent trở thành cùng một biểu diễn, nhưng không xác nhận:

- Chuỗi có thuộc tập ký tự cho phép hay không.
- Chuỗi có chứa ký tự điều khiển hoặc ký tự vô hình bị cấm hay không.
- Độ dài có nằm trong giới hạn không.
- Người dùng có quyền sử dụng tên đó không.
- Giá trị có trùng với identifier đã đăng ký không.
- Nội dung có an toàn để đưa vào HTML, URL hoặc shell không.

Normalization và validation là hai bước riêng. Sau chuẩn hóa, vẫn cần kiểm tra schema, miền giá trị, chính sách ký tự và quyền.

## 4. Thiết kế chính sách cho từng loại dữ liệu

Không có một chính sách Unicode duy nhất phù hợp với mọi trường. Tên hiển thị, username, mật khẩu, tên tệp và nội dung tự do có mục đích khác nhau.

| Loại dữ liệu | Chính sách thường phù hợp | Lưu ý |
|---|---|---|
| Tên hiển thị | Giữ nội dung gốc; có thể dùng NFC cho so sánh hoặc tìm kiếm theo quy tắc | Không xóa dấu hoặc ký tự ngôn ngữ |
| Username | Chọn NFC hoặc profile identifier rõ ràng; quy định case handling và script | Kiểm tra uniqueness trên khóa canonical |
| Email/domain | Xử lý local-part theo chính sách dịch vụ; domain theo IDNA | Không tự lower-case toàn bộ địa chỉ theo suy đoán |
| Mật khẩu | Không tự ý normalize; nếu có chính sách thì áp dụng nhất quán trước khi hash | Thay đổi biểu diễn có thể thay đổi bí mật |
| Mã định danh | Giữ dạng gốc hoặc dạng canonical đã công bố | Không gộp compatibility nếu làm mất ý nghĩa |
| Tên tệp | Tạo tên lưu trữ nội bộ; chuẩn hóa tên hiển thị theo quy tắc filesystem | Chống trùng và path traversal sau canonicalization |
| Nội dung tự do | Thường giữ nguyên văn bản; normalize chỉ khi use case yêu cầu | Output encode tại nơi hiển thị |
| Search key | Có thể tạo thêm dạng chuẩn phục vụ tìm kiếm | Không dùng search key thay identifier hoặc bằng chứng quyền |

### 4.1 Username và khóa đăng nhập

Nếu username cho phép Unicode, phải xác định:

- Có phân biệt hoa/thường không?
- Có cho phép nhiều script trong cùng một username không?
- Có chấp nhận ký tự combining mark ở vị trí nào?
- Có cho phép zero-width characters hoặc ký tự default-ignorable không?
- Dùng NFC, NFKC hay một profile identifier được chuẩn hóa theo tiêu chuẩn cụ thể?
- Độ dài được tính theo byte, code point hay grapheme cluster?
- Chính sách có giữ nguyên qua các phiên bản Unicode và các node ứng dụng không?

Với username không phân biệt hoa/thường, normalization không thay thế Unicode case folding. Chuyển chữ thường theo locale có thể không tương đương full case folding. Dùng thư viện hoặc profile đã xác định rõ quy tắc, và kiểm thử các trường hợp như chữ có nhiều cách viết hoa/thường.

Không tự tạo khóa username bằng cách gọi **toLowerCase()** rồi cho rằng đã giải quyết mọi trường hợp Unicode. Nếu sản phẩm cần username quốc tế hóa, nên cân nhắc profile cho internationalized identifiers và các quy tắc phát hiện confusable.

### 4.2 Tên hiển thị và nội dung tự do

Tên người, địa chỉ và nội dung đa ngôn ngữ cần bảo toàn chữ viết. Không dùng NFKC hoặc bộ lọc ASCII để làm sạch toàn bộ tên hiển thị. Điều đó có thể làm mất ký tự hợp lệ trong nhiều ngôn ngữ.

Có thể lưu văn bản gốc để hiển thị và tạo một cột phụ đã chuẩn hóa phục vụ tìm kiếm hoặc so sánh. Cần ghi rõ mục đích của từng dạng và không dùng dạng tìm kiếm để thay thế dữ liệu gốc trong tài liệu, hóa đơn hoặc nội dung do người dùng tạo.

## 5. Ký tự đồng dạng và giả mạo định danh

Kẻ tấn công có thể dùng ký tự từ hệ chữ khác để tạo username, tên miền hoặc tên hiển thị trông giống một tài khoản hoặc thương hiệu thật.

Ví dụ, chữ Latin **a** và chữ Cyrillic **а** có hình dáng gần giống nhưng code point khác nhau. NFC, NFD, NFKC hoặc NFKD không tự biến chúng thành cùng một ký tự.

### 5.1 Nhận diện confusable

Unicode Technical Standard #39 mô tả cách nhận diện các ký tự đồng dạng và một số rủi ro từ mixed-script. Các cơ chế dựa trên confusable skeleton có thể giúp phát hiện identifier đáng ngờ hoặc tên gần giống đã tồn tại.

Cần hiểu giới hạn:

- Skeleton dùng cho phát hiện và so sánh rủi ro, không phải chuỗi thay thế để hiển thị hoặc làm identifier chính.
- Không nên tự viết bảng ánh xạ confusable vì bảng không đầy đủ và có thể lỗi thời.
- Một số tên hợp lệ trong ngôn ngữ tự nhiên cần nhiều script; cấm mọi trường hợp mixed-script có thể gây ảnh hưởng người dùng.
- Chính sách cần cân nhắc script được phép, ngữ cảnh sản phẩm, nhóm người dùng và khả năng giả mạo.

Có thể dùng cảnh báo khi đăng ký tên gần giống tài khoản đã xác minh, yêu cầu xác minh bổ sung hoặc hạn chế tên gây nhầm lẫn trong một số ngữ cảnh. Không tự động gộp hai tài khoản chỉ vì skeleton giống nhau.

### 5.2 Ký tự vô hình và điều khiển hướng

Một số code point không hiển thị như ký tự thông thường nhưng có thể thay đổi cách hiển thị hoặc so sánh:

- Zero-width space và các ký tự zero-width khác.
- Zero-width joiner và non-joiner, cần thiết trong một số hệ chữ hoặc emoji.
- Bi-directional controls làm thay đổi thứ tự hiển thị văn bản.
- Combining marks có thể tạo dấu hoặc làm chuỗi trông khác.
- Các ký tự default-ignorable theo thuộc tính Unicode.

Không xóa tất cả ký tự vô hình một cách máy móc. Một số ký tự là cần thiết cho ngôn ngữ hoặc cách tạo emoji. Thay vào đó, xác định profile cho từng trường:

- Username hoặc mã định danh có thể cấm một số ký tự điều khiển và ký tự vô hình.
- Nội dung văn bản tự do có thể cần giữ các ký tự hợp lệ nhưng phải hiển thị an toàn.
- Tên tệp có thể cấm các ký tự điều khiển và dấu phân cách đặc biệt theo nền tảng.
- Nội dung hiển thị nhạy cảm có thể cần biểu diễn hoặc cảnh báo ký tự bidi để người kiểm duyệt nhận biết.

Nếu cần hiển thị chuỗi phục vụ điều tra, cung cấp chế độ xem code point hoặc escaped representation để người vận hành nhận ra ký tự không nhìn thấy. Không thay thế nội dung gốc mà không giữ dấu vết.

## 6. Độ dài và vị trí của combining marks

Không dùng một phép đo độ dài cho mọi mục đích.

- Số byte UTF-8 phản ánh dung lượng truyền hoặc lưu trữ.
- Số code point phản ánh số giá trị Unicode trong chuỗi.
- Số grapheme cluster gần với số ký tự người dùng cảm nhận.
- Số đơn vị code unit của một số runtime có thể khác số code point.

Ví dụ, chữ e cộng dấu sắc kết hợp có hai code point nhưng thường hiển thị như một grapheme cluster. Emoji có thể gồm nhiều code point nhưng hiển thị thành một biểu tượng.

Khi đặt giới hạn:

- Giới hạn byte ở tầng HTTP hoặc lưu trữ để bảo vệ tài nguyên.
- Giới hạn grapheme cluster nếu sản phẩm nói với người dùng về số ký tự hiển thị.
- Giới hạn code point hoặc quy tắc script nếu cần kiểm soát cấu trúc identifier.
- Giới hạn số lượng combining marks và độ sâu cấu trúc nếu parser hoặc renderer có thể bị tiêu tốn tài nguyên.
- Không cắt chuỗi tùy ý giữa một grapheme cluster hoặc giữa surrogate pair.

Cần dùng thư viện Unicode phù hợp nếu giao diện hiển thị giới hạn theo grapheme. Các phép đếm đơn giản như **string.length** trong JavaScript đếm UTF-16 code unit, không phải ký tự người dùng nhìn thấy.

## 7. Unicode trong URL và tên miền

Tên miền quốc tế hóa có thể được hiển thị bằng Unicode hoặc biểu diễn ASCII dạng Punycode. Quy trình xử lý cần tuân theo IDNA và chính sách của thư viện/stack mạng.

- Dùng thư viện IDNA được duy trì, không tự viết phép chuyển đổi Punycode.
- Xác định chuẩn IDNA và chế độ xử lý được sử dụng ở client, server, DNS và thư viện TLS.
- Kiểm tra hostname sau khi chuyển đổi theo chính sách; xác minh đúng hostname khi kết nối TLS.
- Hiển thị domain Unicode theo cách giảm nhầm lẫn, có thể dùng dạng ASCII trong một số giao diện nhạy cảm.
- Không chỉ dựa vào hình thức hiển thị để xác định domain có cùng nguồn gốc.
- Với URL, parse theo thư viện chuẩn, xử lý percent-encoding theo đúng quy tắc và không decode nhiều lần.

Normalization Unicode không thay thế kiểm tra scheme, hostname, địa chỉ đích hoặc quyền truy cập. URL đã chuẩn hóa vẫn có thể trỏ tới host độc hại hoặc địa chỉ nội bộ. Nếu URL được dùng để tải tài nguyên, vẫn phải áp dụng kiểm soát SSRF.

## 8. Unicode trong đường dẫn và tên tệp

Filesystem có thể có quy tắc riêng về normalization, phân biệt hoa/thường và ký tự được phép. Một số hệ thống lưu tên tệp theo dạng chuẩn khác nhau hoặc so sánh không phân biệt hoa/thường; một số hệ thống khác thì không.

Rủi ro gồm:

- Hai tên tệp nhìn giống nhau nhưng được lưu thành hai đường dẫn khác nhau.
- Hai chuỗi khác nhau trong ứng dụng nhưng filesystem coi là cùng một tên.
- Tên tệp chứa ký tự bidi hoặc ký tự vô hình làm người vận hành đọc nhầm.
- Kết hợp normalization sai với dấu chấm, dấu phân cách hoặc symbolic link dẫn tới path traversal.
- Tải lên một tên tệp khác với tên mà người dùng hoặc hệ thống hiển thị.

Quy tắc an toàn:

1. Giới hạn byte và loại ký tự theo yêu cầu sản phẩm.
2. Chuẩn hóa tên hiển thị theo chính sách được công bố nếu cần.
3. Không dùng tên do người gửi cung cấp làm đường dẫn lưu trữ trực tiếp.
4. Tạo tên lưu trữ ngẫu nhiên hoặc identifier nội bộ.
5. Lưu tên gốc như metadata đã giới hạn và encode khi hiển thị.
6. Khi kiểm tra trùng, dùng cùng quy tắc so sánh với filesystem hoặc storage backend.
7. Resolve đường dẫn cuối cùng và xác nhận nó nằm trong thư mục gốc được phép; xử lý symbolic link và race condition.
8. Không cho phép nội dung tệp quyết định quyền truy cập hoặc loại executable.

Normalization không thay thế kiểm tra path traversal. Một đường dẫn Unicode chuẩn vẫn có thể chứa dấu phân cách hoặc thành phần đường dẫn nguy hiểm.

## 9. Database và uniqueness

Nếu username hoặc mã định danh cần duy nhất, chỉ kiểm tra bằng code trước khi insert là chưa đủ. Hai request đồng thời có thể cùng vượt qua kiểm tra rồi cùng ghi một giá trị.

Một thiết kế thường dùng:

- Cột lưu giá trị gốc để hiển thị hoặc kiểm toán khi cần.
- Cột lưu canonical form theo chính sách cụ thể.
- Unique constraint/index trên canonical key.
- Một transaction xử lý đăng ký hoặc cập nhật.
- Phiên bản chính sách normalization được quản lý để nâng cấp có kiểm soát.

Ví dụ khái niệm:

~~~sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    username_display TEXT NOT NULL,
    username_key TEXT NOT NULL,
    CONSTRAINT uq_accounts_username_key UNIQUE (username_key)
);
~~~

**username_key** phải được tạo bằng đúng chính sách ở tầng ứng dụng hoặc một thành phần chuẩn hóa được kiểm soát. Không để collation của database âm thầm áp dụng một quy tắc khác với validator.

Trước khi đổi chính sách normalization, cần kiểm tra dữ liệu hiện có có thể va chạm sau chuẩn hóa hay không. Một lần nâng cấp Unicode hoặc thay đổi case folding có thể khiến hai khóa trước đây khác nhau trở thành trùng. Hãy lập kế hoạch phát hiện, giải quyết xung đột và chuyển đổi dữ liệu trước khi bật unique constraint mới.

## 10. Chữ ký, hash và dữ liệu gốc

Một payload có thể được ký trên byte gốc. Nếu ứng dụng normalize hoặc serialize lại trước khi xác minh chữ ký, byte sẽ thay đổi và chữ ký có thể không còn hợp lệ. Ngược lại, nếu hệ thống ký dữ liệu sau khi canonicalize, tất cả bên tham gia phải dùng cùng một canonicalization algorithm, phiên bản và cách serialize.

- Với webhook hoặc message ký trên raw body, xác minh chữ ký trên đúng byte nhận được trước khi parse hoặc normalize.
- Không tự ý chuẩn hóa JSON, Unicode, newline hoặc encoding trước bước xác minh.
- Sau khi xác minh, parse và áp dụng chính sách Unicode cho từng trường.
- Nếu chữ ký được thiết kế trên một canonical representation, phải dùng đúng đặc tả giao thức; không thay bằng một dạng chuẩn hóa tự chọn.
- Lưu raw payload chỉ khi có nhu cầu kiểm toán hoặc điều tra, với quyền truy cập, mã hóa và retention phù hợp.
- Không dùng raw payload chưa xác thực làm dữ liệu nghiệp vụ.

Hash của hai chuỗi Unicode tương đương nhưng có byte khác nhau cũng sẽ khác nếu hash trực tiếp byte. Nếu nghiệp vụ muốn cùng một identifier có cùng khóa, hãy hash canonical representation đã được xác định rõ. Cần tách mục đích hash mật khẩu khỏi mục đích tạo khóa định danh; không thay đổi quy trình mật khẩu bằng một bước normalization tùy tiện.

## 11. Mật khẩu và bí mật người dùng

Không tự động áp dụng NFC hoặc NFKC lên mật khẩu nếu chính sách xác thực chưa quy định. Người dùng có thể tạo mật khẩu bằng nhiều cách nhập khác nhau; thay đổi chuỗi trước khi hash sẽ thay đổi bí mật mà họ đã chọn.

Nếu hệ thống quyết định hỗ trợ normalization mật khẩu:

- Quy định rõ dạng normalization, phiên bản thư viện và thời điểm áp dụng.
- Áp dụng cùng chính sách khi đăng ký, đăng nhập, đổi mật khẩu và khôi phục.
- Đánh giá tác động với mật khẩu đã tồn tại trước khi thay đổi.
- Không cắt hoặc trim mật khẩu âm thầm.
- Giới hạn kích thước đầu vào để tránh tấn công tiêu tốn tài nguyên, nhưng không tạo giới hạn ký tự gây bất ngờ.
- Không log mật khẩu hoặc chuỗi đã normalize.

Normalization không thay thế password hashing chậm, salt riêng, MFA hoặc kiểm soát chống brute force.

## 12. Thứ tự xử lý trong pipeline

Một pipeline cho identifier có thể gồm:

~~~mermaid
flowchart TD
    A["Raw bytes"] --> B["Giải mã nghiêm ngặt"]
    B --> C["Từ chối encoding không hợp lệ"]
    C --> D["Unicode normalization theo profile"]
    D --> E["Kiểm tra ký tự, script và độ dài"]
    E --> F["Tạo canonical key"]
    F --> G["Kiểm tra uniqueness và quyền"]
    G --> H["Lưu hoặc truy vấn"]
    H --> I["Output encoding theo sink"]
~~~

Thứ tự này là khung tham khảo. Với webhook ký raw body, xác minh chữ ký phải diễn ra trên raw bytes trước bước parse và normalization. Với các luồng khác, có thể cần xác minh transport hoặc authentication trước khi xử lý dữ liệu. Hãy xác định thứ tự theo giao thức nhưng luôn dùng cùng biểu diễn canonical cho các quyết định liên quan tới identifier.

### 12.1 Chuẩn hóa trước khi kiểm tra trùng và phân quyền

Nếu username được chuẩn hóa thành NFC trước khi so sánh, hãy dùng cùng dạng đó khi:

- Kiểm tra tên đã tồn tại.
- Tìm tài khoản khi đăng nhập.
- Áp dụng rate limit theo identifier.
- Kiểm tra denylist hoặc allowlist.
- Ghi audit event liên quan tới tài khoản.
- Tạo cache key hoặc khóa phân phối có liên quan tới identifier.

Nếu một bước dùng chuỗi gốc còn bước khác dùng canonical key, hệ thống có thể tạo hai cách nhìn về cùng một tài khoản.

Tuy nhiên, không dùng canonical key thay cho danh tính đã xác thực. Sau khi tìm được tài khoản, vẫn cần xác thực credential và kiểm tra quyền trên từng tài nguyên.

### 12.2 Output encoding vẫn cần thiết

Normalization không làm chuỗi an toàn để hiển thị hoặc đưa vào câu lệnh. Một chuỗi NFC vẫn có thể chứa HTML, JavaScript, URL nguy hiểm, ký tự điều khiển hoặc nội dung độc hại.

Khi xuất dữ liệu:

- HTML text và attribute cần output encoding theo ngữ cảnh.
- JavaScript cần data binding hoặc serialization an toàn.
- URL cần parse, kiểm tra scheme/host và encode component.
- JSON cần serializer chuẩn.
- SQL cần parameterized query.
- Shell cần executable cố định và argument tách biệt, không nối chuỗi lệnh.
- Log cần structured logging, giới hạn độ dài, xử lý control character và redact dữ liệu nhạy cảm.

Canonicalization giúp so sánh nhất quán; output encoding giúp ngăn dữ liệu bị diễn giải thành cú pháp tại sink. Hai bước giải quyết hai vấn đề khác nhau.

## 13. Ví dụ thiết kế username Unicode

Ví dụ dưới đây minh họa NFC và một allowlist ký tự đơn giản cho username. Đây không phải profile đầy đủ cho identifier quốc tế hóa. Nếu sản phẩm hỗ trợ nhiều hệ chữ, cần dùng thư viện và profile phù hợp thay vì tự mở rộng regex.

~~~ts
type Username = {
  display: string;
  key: string;
};

function parseUsername(raw: unknown): Username {
  if (typeof raw !== "string") {
    throw new Error("Username must be text");
  }

  // Giới hạn đầu vào trước normalization để kiểm soát tài nguyên.
  if (new TextEncoder().encode(raw).length > 256) {
    throw new Error("Username is too large");
  }

  const normalized = raw.normalize("NFC");

  // Ví dụ chính sách đơn giản: chữ cái, số và dấu gạch dưới.
  // Unicode property escapes cho phép nhiều hệ chữ.
  if (!/^[\p{L}\p{M}\p{N}_]{3,32}$/u.test(normalized)) {
    throw new Error("Username contains unsupported characters");
  }

  return {
    display: normalized,
    key: normalized
  };
}
~~~

Trong ví dụ này:

- **display** là dạng NFC được dùng để hiển thị.
- **key** là khóa so sánh trong một chính sách phân biệt hoa/thường.
- Regex chỉ minh họa việc kiểm tra nhóm chữ, dấu kết hợp, số và dấu gạch dưới; nó không phát hiện mọi confusable, bidi control hoặc chính sách mixed-script.
- Nếu username không phân biệt hoa/thường, cần thêm full Unicode case folding theo một profile xác định, không thay bằng **toLowerCase()** một cách tùy tiện.
- Cần unique constraint trên **key** để chống đăng ký đồng thời.

Đối với hệ thống production, phải kiểm tra cả chính sách script, ký tự vô hình, độ dài theo grapheme hoặc code point, version Unicode và dữ liệu cũ trước khi triển khai.

## 14. Kiểm thử Unicode normalization

Bộ kiểm thử cần bao gồm nhiều nhóm dữ liệu:

| Nhóm | Ví dụ | Điều cần xác nhận |
|---|---|---|
| Canonical equivalent | U+00E9 và U+0065 U+0301 | Cùng canonical key sau NFC |
| Compatibility equivalent | Fullwidth A và ASCII A | Chỉ gộp nếu profile cho phép NFKC |
| Confusable | Latin a và Cyrillic а | Không giả định normalization gộp chúng |
| Combining marks | Nhiều dấu kết hợp và thứ tự dấu | Parser và validator xử lý nhất quán |
| Zero-width | ZWSP, ZWJ, ZWNJ | Cho phép hoặc từ chối theo loại trường |
| Bidi control | RLO, LRI, RLI và isolate controls | Không gây nhầm lẫn trong tên định danh hoặc log |
| Emoji sequence | Emoji có skin tone hoặc ZWJ | Đếm độ dài và hiển thị đúng |
| Invalid encoding | UTF-8 byte sequence không hợp lệ | Từ chối ở bước decode |
| Filesystem | Hai tên tương đương trên filesystem mục tiêu | Không ghi đè hoặc tạo đường dẫn ngoài dự kiến |
| Database | Hai username chuẩn hóa thành cùng key | Unique constraint chặn trùng đồng thời |

Nên kiểm thử ở nhiều lớp:

- Unit test cho normalization và validator.
- Integration test cho đăng ký, đăng nhập, tìm kiếm và cập nhật identifier.
- Test database uniqueness khi có hai request đồng thời.
- Test trên filesystem và hệ điều hành được hỗ trợ.
- Test round-trip qua API, JSON, message queue và database.
- Test sau khi nâng phiên bản Unicode hoặc thư viện normalization.

Có thể dùng corpus Unicode chính thức và thư viện test phù hợp để xác minh tính đúng đắn của implementation. Không tự tạo thuật toán normalization bằng cách thay thế một vài ký tự trong test.

## 15. Các lỗi triển khai thường gặp

- **So sánh chuỗi gốc bằng byte:** hai biểu diễn canonical equivalent bị xem là khác nhau.
- **Dùng NFKC cho mọi nội dung:** có thể làm mất khác biệt compatibility mà sản phẩm cần giữ.
- **Cho rằng normalization xử lý mọi ký tự nhìn giống nhau:** Latin và Cyrillic confusables vẫn có thể khác nhau.
- **Chỉ dùng toLowerCase() cho username:** không thay thế full Unicode case folding hoặc profile identifier.
- **Xóa mọi ký tự vô hình:** có thể làm hỏng ngôn ngữ hoặc emoji hợp lệ.
- **Đếm string.length như số ký tự:** sai với surrogate pair và grapheme cluster.
- **Chuẩn hóa khác nhau giữa API và database:** dẫn tới trùng định danh hoặc bypass uniqueness.
- **Dùng tên tệp gốc làm đường dẫn:** có thể gặp khác biệt normalization của filesystem và path traversal.
- **Normalize trước khi xác minh chữ ký raw body:** làm thay đổi byte được ký.
- **Dùng canonical key làm bằng chứng quyền:** identifier chuẩn không chứng minh người gọi có quyền.
- **Coi chuỗi đã normalize là an toàn để render:** vẫn cần output encoding theo sink.
- **Thay đổi Unicode version không kiểm tra dữ liệu cũ:** có thể tạo va chạm mới hoặc thay đổi kết quả lookup.

## 16. Checklist trước khi phát hành

- [ ] Mỗi loại trường có chính sách Unicode rõ ràng.
- [ ] Đã phân biệt canonical equivalence, compatibility equivalence và confusable characters.
- [ ] Chọn NFC/NFD/NFKC/NFKD theo mục đích, không áp dụng đại trà.
- [ ] Dùng thư viện normalization chuẩn và phiên bản Unicode được quản lý.
- [ ] Giải mã encoding nghiêm ngặt trước khi chuẩn hóa.
- [ ] Validation chạy trên dạng canonical được dùng trong lookup và uniqueness.
- [ ] Lưu dạng gốc khi cần hiển thị, kiểm toán hoặc bảo toàn nội dung.
- [ ] Username có chính sách case folding, script, mixed-script và ký tự vô hình.
- [ ] Không nhầm normalization với phát hiện confusable hoặc kiểm tra quyền.
- [ ] Độ dài được giới hạn theo byte, code point hoặc grapheme cluster đúng mục đích.
- [ ] URL/domain dùng IDNA và parser chuẩn; vẫn kiểm tra scheme, host và SSRF.
- [ ] Tên tệp dùng storage identifier nội bộ và kiểm tra đường dẫn sau resolve.
- [ ] Database có unique constraint trên canonical key.
- [ ] Chữ ký được xác minh trên raw bytes theo đúng giao thức trước khi normalize.
- [ ] Mật khẩu không bị trim hoặc normalize ngoài chính sách xác thực đã công bố.
- [ ] Output encoding vẫn được áp dụng tại HTML, JavaScript, URL, JSON, SQL, shell và log.
- [ ] Có test cho canonical equivalents, compatibility characters, confusables, bidi, zero-width, invalid encoding và nâng cấp Unicode.

## Kết luận

Unicode normalization giúp ứng dụng thống nhất những biểu diễn tương đương theo một quy tắc xác định, nhưng không làm mọi ký tự nhìn giống nhau trở thành cùng một ký tự và cũng không tự bảo đảm dữ liệu an toàn. Hãy chọn normalization form theo từng trường, chuẩn hóa tại một ranh giới rõ ràng, dùng cùng canonical key cho so sánh và uniqueness, đồng thời giữ dữ liệu gốc khi cần. Với username, tên miền và tên tệp, cần thêm chính sách về confusable, script, filesystem và quyền truy cập. Xác minh chữ ký trên đúng byte theo giao thức và tiếp tục output-encode tại từng sink. Nhất quán giữa các tầng mới giúp tránh sai lệch định danh, bypass kiểm tra và giả mạo hiển thị.
