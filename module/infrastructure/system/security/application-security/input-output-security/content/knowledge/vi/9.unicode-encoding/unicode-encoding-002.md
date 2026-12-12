# Confusable characters và mixed-script input

## Mục tiêu

Unicode cho phép biểu diễn văn bản của nhiều ngôn ngữ và hệ chữ viết. Tuy nhiên, một số ký tự từ các hệ chữ khác nhau có hình dạng gần giống hoặc gần như không thể phân biệt bằng mắt thường. Kẻ tấn công có thể dùng các ký tự này để tạo tên tài khoản, tên miền, tên tệp hoặc nội dung trông giống một định danh đáng tin cậy. Đầu vào có nhiều hệ chữ viết trộn lẫn (mixed-script input) cũng có thể là dấu hiệu giả mạo, nhưng đôi khi hoàn toàn hợp lệ trong tên riêng hoặc văn bản đa ngôn ngữ.

Sau bài học này, bạn có thể:

- Giải thích confusable characters, mixed-script input và nguy cơ giả mạo định danh.
- Phân biệt Unicode normalization với việc phát hiện ký tự đồng dạng.
- Xây dựng chính sách hệ chữ viết phù hợp với từng loại trường dữ liệu.
- Phát hiện va chạm giữa các định danh có hình thức tương tự mà không thay thế dữ liệu gốc.
- Xử lý tên miền quốc tế hóa, giao diện hiển thị và log theo cách giúp người dùng nhận diện nội dung đáng ngờ.

## 1. Confusable characters là gì?

Confusable characters là các ký tự có hình dạng giống hoặc gần giống nhau, dù chúng có thể thuộc các hệ chữ viết khác nhau hoặc có mã Unicode khác nhau. Một số trường hợp phổ biến:

| Ký tự nhìn thấy | Code point | Ký tự dễ nhầm | Code point | Khác biệt |
| --- | --- | --- | --- | --- |
| `a` | U+0061 | `а` | U+0430 | Latin small letter a và Cyrillic small letter a |
| `o` | U+006F | `ο` | U+03BF | Latin small letter o và Greek small letter omicron |
| `p` | U+0070 | `р` | U+0440 | Latin small letter p và Cyrillic small letter er |
| `c` | U+0063 | `с` | U+0441 | Latin small letter c và Cyrillic small letter es |

Hai ký tự có thể trông giống nhau trong một font nhưng khác rõ hơn trong font khác. Một số ký tự chỉ giống nhau ở kích thước nhỏ hoặc khi được ghép vào một từ. Vì vậy, so sánh chuỗi bằng mắt thường không đủ để xác định hai định danh có giống nhau hay không.

Ví dụ, tên hiển thị `paypal` dùng toàn bộ chữ Latin. Một chuỗi có ký tự Cyrillic `а` ở vị trí thứ hai có thể trông gần như giống hệt, nhưng thực tế là một chuỗi khác. Nếu hệ thống dùng tên hiển thị để người dùng nhận diện tài khoản hoặc liên kết, sự khác biệt này có thể bị lợi dụng để giả mạo thương hiệu hoặc người quen.

Unicode Technical Standard #39 (Unicode Security Mechanisms) mô tả cách nhận diện các ký tự confusable và các rủi ro liên quan. Các khái niệm thường gặp gồm:

- **Single-script confusable:** hai ký tự hoặc chuỗi trong cùng một hệ chữ có thể bị nhầm lẫn về hình dạng.
- **Mixed-script confusable:** chuỗi dùng ký tự từ nhiều hệ chữ khác nhau và có thể tạo hình thức giống một chuỗi thuộc hệ chữ khác.
- **Whole-script confusable:** một chuỗi thuộc một hệ chữ viết có thể trông giống chuỗi tương ứng thuộc hệ chữ khác.

Các nhóm này giúp phân tích rủi ro. Không nên kết luận rằng mọi chuỗi có nhiều hệ chữ đều độc hại.

## 2. Mixed-script input và vì sao cần phân tích theo ngữ cảnh

Mixed-script input là văn bản chứa ký tự thuộc nhiều hệ chữ viết. Ví dụ, một tên có thể kết hợp Latin và Cyrillic; một số ngôn ngữ như tiếng Nhật thường sử dụng phối hợp Han, Hiragana và Katakana trong cùng một từ hoặc câu. Tên riêng, tên tổ chức và nội dung trích dẫn cũng có thể chứa nhiều hệ chữ hợp lệ.

Do đó, chính sách phải phụ thuộc vào loại dữ liệu:

| Loại trường | Chính sách có thể phù hợp |
| --- | --- |
| Username dùng làm định danh đăng nhập | Giới hạn hệ chữ được phép hoặc áp dụng profile identifier chặt chẽ; kiểm tra confusable collision |
| Tên hiển thị cá nhân | Cho phép ngôn ngữ cần thiết; cảnh báo khi có dấu hiệu giả mạo thay vì từ chối mọi chuỗi mixed-script |
| Nội dung bài viết/chat | Hỗ trợ văn bản đa ngôn ngữ; xử lý hiển thị và moderation theo ngữ cảnh |
| Tên miền hoặc hostname | Dùng thư viện IDNA và chính sách hiển thị tên miền quốc tế hóa |
| Mã định danh kỹ thuật, slug, mã sản phẩm | Ưu tiên alphabet giới hạn và quy tắc chuẩn hóa được công bố |
| Tên tệp | Kiểm tra hệ chữ và ký tự theo chính sách; vẫn dùng tên lưu trữ do máy chủ tạo |

Một username dùng để đăng nhập có yêu cầu ổn định và duy nhất khác với tên hiển thị tự do. Nếu áp dụng quy tắc “chỉ một hệ chữ” cho mọi nội dung, hệ thống có thể từ chối tên hợp lệ của người dùng đa ngôn ngữ. Ngược lại, nếu cho phép mọi ký tự trong một định danh có quyền cao mà không có kiểm soát, người dùng có thể bị đánh lừa bởi tên giả mạo.

## 3. Unicode normalization không giải quyết confusables

Normalization đưa các chuỗi Unicode tương đương theo một quy tắc chuẩn về dạng biểu diễn thống nhất. Ví dụ, chữ `é` có thể được biểu diễn bằng một code point dựng sẵn hoặc bằng chữ `e` cộng dấu sắc kết hợp. NFC có thể đưa hai biểu diễn tương đương về một dạng chuẩn.

Normalization hữu ích cho so sánh và lưu trữ định danh, nhưng không biến các ký tự khác nhau về mặt Unicode thành cùng một ký tự chỉ vì chúng trông giống nhau. Chữ Latin `a` và chữ Cyrillic `а` vẫn khác nhau sau NFC. NFKC còn thực hiện một số phép tương đương tương thích, nhưng cũng không phải giải pháp tổng quát cho mọi confusable.

Hãy phân biệt ba phép xử lý:

| Cơ chế | Mục đích | Điều không nên giả định |
| --- | --- | --- |
| NFC/NFD | Chuẩn hóa các biểu diễn tương đương theo canonical equivalence | Không phát hiện mọi ký tự đồng dạng |
| NFKC/NFKD | Chuẩn hóa thêm các dạng tương đương tương thích | Có thể làm mất khác biệt có ý nghĩa; không áp dụng mù quáng cho mọi văn bản |
| Confusable skeleton theo UTS #39 | Tạo dạng phục vụ so sánh để phát hiện chuỗi có hình thức dễ nhầm | Không phải dạng chuẩn để hiển thị hoặc thay thế định danh gốc |

Confusable skeleton được tạo bằng quy tắc ánh xạ dành cho phát hiện nhầm lẫn. Hai chuỗi có skeleton giống nhau có thể cần được xem xét như một va chạm tiềm năng, nhưng điều đó không chứng minh chúng là cùng một danh tính hoặc cùng chủ sở hữu. Không dùng skeleton làm khóa đăng nhập, không ghi đè nội dung gốc bằng skeleton và không hiển thị skeleton như tên người dùng.

## 4. Phát hiện hệ chữ viết và ký tự đáng ngờ

### 4.1. Dùng thuộc tính Unicode thay vì tự đoán từ mã ký tự

Mỗi code point có thuộc tính Unicode, bao gồm `Script` và trong một số trường hợp `Script_Extensions`. Các thuộc tính này giúp xác định hệ chữ mà ký tự thường thuộc về hoặc có thể được sử dụng trong đó.

Không nên tự viết một danh sách khoảng code point đơn giản rồi coi đó là bộ phân loại hoàn chỉnh. Unicode có nhiều hệ chữ, ký tự kết hợp, dấu câu và ký tự dùng chung. Hãy dùng thư viện Unicode được duy trì và cập nhật phiên bản dữ liệu phù hợp.

Một số ký tự có script `Common` hoặc `Inherited`, chẳng hạn dấu câu, chữ số ASCII hoặc dấu kết hợp. Chúng không nên tự động được coi là bằng chứng mixed-script. Hãy xử lý theo `Script_Extensions` và quy tắc của profile đang dùng.

### 4.2. Xác định tập script được phép theo trường

Với định danh có yêu cầu chặt chẽ, có thể quy định:

- Chỉ chấp nhận một script chính, cộng các ký tự `Common`/`Inherited` hợp lệ.
- Cho phép một nhóm script được xác định trước, ví dụ profile dành cho ngôn ngữ cần phối hợp nhiều hệ chữ.
- Từ chối các tổ hợp script dễ tạo confusable đã được xác định trong chính sách.
- Yêu cầu rà soát bổ sung nếu tên trùng skeleton với tài khoản, thương hiệu hoặc tên hệ thống được bảo vệ.

Một số ngôn ngữ cần kết hợp nhiều script. Ví dụ tiếng Nhật thường dùng Han, Hiragana và Katakana; tiếng Hàn có thể kết hợp Hangul và Han. Một allowlist chỉ cho một script có thể loại bỏ các tên hợp lệ. Hãy dùng profile theo ngôn ngữ hoặc use case, và kiểm thử với dữ liệu thực tế của nhóm người dùng mục tiêu.

### 4.3. Không dùng mixed-script như tín hiệu duy nhất

Một chuỗi mixed-script có thể là hợp lệ, trong khi một chuỗi chỉ dùng một script vẫn có thể chứa ký tự khó phân biệt hoặc ký tự đặc biệt gây hiểu nhầm. Hãy kết hợp nhiều tín hiệu:

- Script và Script_Extensions của các ký tự.
- Confusable skeleton và va chạm với định danh đã đăng ký.
- Các ký tự vô hình, ký tự điều khiển hướng văn bản hoặc ký tự không được phép theo profile.
- Ngữ cảnh của trường, quyền của tài khoản và hành vi đăng ký/thay đổi tên.
- Cách tên được hiển thị trong font và giao diện thực tế.

Phát hiện nên trả về mức rủi ro hoặc lý do cụ thể để chính sách quyết định chấp nhận, cảnh báo, yêu cầu xác minh hay từ chối.

## 5. Chính sách cho username và các định danh duy nhất

Username, slug, mã tổ chức hoặc tên nhóm có thể được dùng để tìm kiếm, đăng nhập, chia sẻ URL và xác định quyền sở hữu. Với các trường này, cần thiết kế quy trình nhất quán:

1. **Định nghĩa grammar:** quy định độ dài, ký tự được phép, dấu phân cách, script và quy tắc chữ hoa/chữ thường.
2. **Chuẩn hóa:** áp dụng normalization đã chọn, thường là NFC nếu cần canonical equivalence; quy định rõ cách xử lý khoảng trắng và case.
3. **Kiểm tra script:** phân tích Script/Script_Extensions theo profile của trường.
4. **Kiểm tra confusable:** tạo skeleton theo thư viện tương thích UTS #39 và tìm các va chạm cần rà soát.
5. **Kiểm tra uniqueness:** kiểm tra khóa định danh chuẩn hóa trong database và áp dụng unique constraint để chống đăng ký đồng thời.
6. **Lưu và hiển thị:** giữ chuỗi gốc hoặc dạng chuẩn được quy định cho hiển thị, lưu khóa so sánh riêng và encode theo ngữ cảnh khi xuất ra giao diện.

Ví dụ pseudocode:

```text
candidate = parseUsername(request.username)
if candidate is invalid:
    reject("invalid_username")

normalized = normalizeAccordingToUsernamePolicy(candidate)
if not allowedByScriptProfile(normalized):
    reject("unsupported_script_combination")

skeleton = unicodeConfusableSkeleton(normalized)
if collidesWithProtectedOrExistingName(skeleton):
    requireReviewOrRejectAccordingToPolicy()

if normalizedIdentifierAlreadyExists(normalized):
    reject("username_unavailable")

save(originalOrPolicyNormalizedName, normalized, skeleton)
```

Đây là pseudocode mô tả các bước, không phải API thư viện cụ thể. Cần dùng implementation Unicode được duy trì, cố định phiên bản dữ liệu Unicode/UTS #39 trong chính sách và có kế hoạch rà soát khi nâng phiên bản. Unique constraint trong database vẫn cần thiết vì hai request có thể cùng vượt qua bước kiểm tra trước khi ghi.

Không dựa vào tên hiển thị để cấp quyền hoặc xác định tài khoản. Dùng ID nội bộ bất biến. Khi người dùng đổi username, phải kiểm tra lại toàn bộ chính sách và giữ lịch sử/alias theo yêu cầu sản phẩm để tránh chiếm dụng tên vừa được giải phóng.

## 6. Tên miền quốc tế hóa và URL

Tên miền quốc tế hóa (Internationalized Domain Names — IDN) cho phép sử dụng ký tự Unicode trong tên miền. Một tên miền hiển thị bằng Unicode có thể chứa ký tự gần giống chữ Latin từ hệ chữ khác. Điều này tạo ra nguy cơ homograph: người dùng nhìn thấy một hostname trông giống tên miền quen thuộc nhưng thực tế dẫn tới một tên miền khác.

Khi xử lý hostname:

- Dùng thư viện IDNA phù hợp với profile và phiên bản tiêu chuẩn mà hệ thống hỗ trợ; không tự viết thuật toán chuyển đổi.
- Phân tích URL bằng parser chuẩn để tách scheme, hostname, port, path và các thành phần khác.
- So sánh hostname theo dạng ASCII A-label/Punycode đã được xử lý bằng thư viện IDNA, đồng thời áp dụng chính sách allowlist/denylist ở đúng ranh giới tên miền.
- Không kiểm tra host bằng cách tìm chuỗi con đơn giản; ví dụ `trusted.example.attacker.invalid` không phải hostname `trusted.example`.
- Khi hiển thị tên miền Unicode đáng ngờ, cân nhắc hiển thị dạng ASCII/Punycode hoặc cảnh báo rõ hostname thực tế.

Punycode là cách biểu diễn ASCII cho nhãn tên miền quốc tế hóa; nó không tự chứng minh tên miền đáng tin cậy. Việc chuyển đổi IDNA, kiểm tra hostname và xác minh TLS là các bước khác nhau. Một hostname có chứng chỉ TLS hợp lệ vẫn có thể là tên miền giả mạo nhìn giống thương hiệu.

Không chỉ kiểm tra chuỗi URL trước khi parse. Hãy phân tích URL bằng thư viện, xác định chính xác hostname rồi áp dụng chính sách. Nếu URL được hiển thị trong HTML, vẫn cần output encoding cho thuộc tính phù hợp và kiểm tra scheme/đích đến. URL encoding không phát hiện homograph và không thay thế xác minh hostname.

## 7. Hiển thị an toàn và hỗ trợ người dùng

Người dùng thường nhận diện tài khoản hoặc liên kết bằng hình thức hiển thị. Giao diện cần giúp họ hiểu định danh nào đang được sử dụng:

- Với tên tài khoản, hiển thị thêm thông tin phân biệt ổn định như ảnh đại diện đã xác minh, tổ chức, ID ngắn hoặc trạng thái xác minh.
- Với tên miền rủi ro, hiển thị hostname ASCII hoặc cảnh báo rõ ràng thay vì chỉ hiển thị Unicode có thể gây nhầm lẫn.
- Trong màn hình quản trị, cung cấp chế độ xem code point/escaped form cho tên đáng ngờ để người vận hành phân biệt các ký tự giống nhau.
- Khi phát hiện skeleton collision, nêu lý do và tên đang bị trùng hình thức để hỗ trợ quy trình rà soát.
- Không thay đổi âm thầm tên người dùng khi hiển thị; mọi biến đổi phải được quy định và nhất quán.

Ví dụ một màn hình quản trị có thể hiển thị:

| Trường | Giá trị |
| --- | --- |
| Tên hiển thị | `pаypal-support` |
| Code point đáng chú ý | Ký tự thứ hai là U+0430 CYRILLIC SMALL LETTER A |
| Script phát hiện | Latin + Cyrillic |
| Confusable check | Skeleton trùng với một định danh được bảo vệ |
| Hành động | Yêu cầu rà soát trước khi cho phép dùng làm tên đại diện |

Đây là ví dụ minh họa cách trình bày kết quả phát hiện. Việc có mixed script hoặc skeleton collision cần được đánh giá theo chính sách; không nên tự động kết luận người dùng có ý đồ xấu.

Khi hiển thị mọi nội dung người dùng gửi, vẫn phải dùng output encoding theo ngữ cảnh HTML, thuộc tính, JavaScript hoặc URL. Việc phát hiện confusable không thay thế XSS protection. Không dùng font hoặc ký hiệu trang trí để “sửa” chuỗi trước khi lưu, vì điều đó có thể che giấu dữ liệu thực.

## 8. Log, tìm kiếm và xử lý dữ liệu hiện có

Log và công cụ tìm kiếm nội bộ cũng có thể làm mất dấu khác biệt giữa các ký tự. Khi điều tra một tài khoản giả mạo, người vận hành cần xem được cả chuỗi hiển thị và biểu diễn code point. Có thể ghi nhận script được phát hiện, kết quả confusable check, phiên bản dữ liệu Unicode và quyết định chính sách, nhưng không ghi thêm dữ liệu nhạy cảm không cần thiết.

Với tìm kiếm, phân biệt:

- Tìm kiếm văn bản hiển thị, có thể dùng normalization phù hợp để người dùng tìm tên với cách nhập tương đương.
- Tìm kiếm định danh chính xác, phải dùng khóa định danh đã chuẩn hóa theo hợp đồng.
- Phát hiện tên dễ nhầm, dùng confusable skeleton như tín hiệu rà soát riêng.

Không gộp tất cả ba mục đích vào một phép biến đổi duy nhất. Nếu dùng skeleton làm khóa tìm kiếm hoặc uniqueness key mà không đánh giá tác động, hệ thống có thể tạo false positive và ngăn người dùng hợp lệ đăng ký tên.

Khi thêm chính sách mới cho hệ thống đã có dữ liệu, hãy quét và lập báo cáo các trường hợp mixed-script, skeleton collision và ký tự không phù hợp. Phân loại theo mức rủi ro, ưu tiên tài khoản có quyền cao, tên thương hiệu, hostname và định danh dùng trong liên kết. Có thể cần quy trình thông báo, đổi tên hoặc xác minh; không tự động đổi tên hàng loạt mà không đánh giá tác động và khả năng khôi phục.

## 9. Kiểm thử chính sách Unicode

Một bộ kiểm thử tốt cần bao gồm các trường hợp hợp lệ và đáng ngờ:

| Nhóm | Trường hợp thử | Kết quả mong đợi |
| --- | --- | --- |
| Canonical equivalence | Ký tự dựng sẵn và ký tự kết hợp tương đương | Chuẩn hóa và so sánh nhất quán theo policy |
| Cross-script confusable | Latin `a` và Cyrillic `а` | Phát hiện khác code point và khả năng confusable |
| Mixed script | Tên có Latin và Cyrillic trong cùng token | Áp dụng profile của trường, cảnh báo hoặc từ chối theo policy |
| Script hợp lệ nhiều hệ | Tên tiếng Nhật kết hợp Han, Hiragana và Katakana | Chấp nhận nếu profile ngôn ngữ cho phép |
| Common/Inherited | Dấu câu, chữ số và combining mark hợp lệ | Không gắn nhãn mixed-script chỉ vì ký tự dùng chung |
| Whole-script confusable | Hai chuỗi thuộc các script khác nhau có hình thức gần giống | Phát hiện bằng cơ chế confusable phù hợp |
| IDN | Hostname Unicode và dạng ASCII/Punycode tương ứng | Parse/so sánh bằng thư viện IDNA và hiển thị theo policy |
| Collision | Đăng ký hai tên có skeleton trùng | Thực thi quy trình cảnh báo/rà soát đã định nghĩa |
| Concurrency | Hai request đồng thời đăng ký cùng normalized identifier | Unique constraint bảo đảm chỉ một bản ghi thành công |
| Display/log | Chuỗi có ký tự dễ nhầm trong UI và log | Có cách xem code point/hostname thực tế khi cần |

Kiểm thử trên font và giao diện thực tế, vì khả năng gây nhầm lẫn phụ thuộc cách hiển thị. Cũng cần kiểm thử các phiên bản thư viện Unicode được hỗ trợ để tránh kết quả khác nhau giữa dịch vụ đăng ký, đăng nhập, quản trị và tìm kiếm.

## 10. Danh sách rà soát khi triển khai

- Trường dữ liệu đã được phân loại là nội dung tự do, định danh, hostname hay mã kỹ thuật chưa?
- Chính sách normalization có được định nghĩa và áp dụng nhất quán không?
- Có dùng thuộc tính Unicode Script/Script_Extensions từ thư viện được duy trì không?
- Các script kết hợp hợp lệ theo ngôn ngữ có được cho phép không?
- Confusable skeleton có được dùng như tín hiệu phát hiện thay vì thay thế định danh gốc không?
- Va chạm với tài khoản, thương hiệu và tên hệ thống được bảo vệ có được kiểm tra không?
- Username có khóa chuẩn hóa, unique constraint và ID nội bộ bất biến không?
- Hostname có được parse và kiểm tra bằng thư viện IDNA thay vì so sánh chuỗi thủ công không?
- Giao diện và log có thể làm rõ code point hoặc hostname thực tế khi có cảnh báo không?
- Dữ liệu hiện có và thay đổi phiên bản Unicode có quy trình rà soát phù hợp không?
- Output encoding và authorization vẫn được áp dụng độc lập ở mọi nơi sử dụng dữ liệu không?

Confusable characters và mixed-script input cần được xử lý theo ngữ cảnh và chính sách định danh rõ ràng. Kết hợp normalization đúng mục đích, phân tích script, phát hiện confusable, kiểm soát uniqueness và hiển thị minh bạch giúp giảm nguy cơ giả mạo mà vẫn hỗ trợ người dùng viết bằng nhiều ngôn ngữ.
