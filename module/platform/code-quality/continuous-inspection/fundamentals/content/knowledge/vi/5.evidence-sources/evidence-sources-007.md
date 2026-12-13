# Kết quả quét dependency, bí mật và mã có rủi ro bảo mật

## 1. Vì sao cần đọc đúng kết quả quét bảo mật?

Trong quy trình kiểm tra chất lượng mã liên tục, scanner có thể chạy ở commit, pull request (PR), CI hoặc trước khi phát hành. Ngoài các rule về maintainability, pipeline thường cần kiểm tra thư viện phụ thuộc, bí mật bị lộ và những mẫu mã có nguy cơ gây mất an toàn.

Ba nhóm kiểm tra này tạo ra các loại bằng chứng khác nhau:

- **Quét dependency (SCA):** xác định thành phần phần mềm mà sản phẩm sử dụng, phiên bản và các rủi ro đã biết như lỗ hổng hoặc vấn đề license.
- **Quét bí mật (secret scanning):** tìm token, mật khẩu, khóa hoặc thông tin xác thực có thể đã bị đưa vào source, cấu hình, lịch sử Git hay artifact.
- **Phân tích mã có rủi ro bảo mật (SAST):** tìm mẫu triển khai có thể dẫn đến lỗ hổng, chẳng hạn dữ liệu không tin cậy đi vào câu truy vấn, đường dẫn file hoặc lệnh hệ thống mà không được kiểm soát phù hợp.

Kết quả quét là bằng chứng để điều tra và quyết định. Một cảnh báo không phải lúc nào cũng là lỗ hổng có thể khai thác; ngược lại, báo cáo không có cảnh báo cũng không chứng minh hệ thống an toàn tuyệt đối. Phạm vi file, khả năng nhận diện dependency, cấu hình rule, dữ liệu đầu vào và giới hạn của scanner đều ảnh hưởng đến kết quả.

Khi đọc một phát hiện, cần trả lời bốn câu hỏi:

1. Scanner đã quan sát thành phần hoặc đoạn mã nào?
2. Bằng chứng cụ thể cho thấy rủi ro gì?
3. Rủi ro có thể tác động đến sản phẩm trong điều kiện nào?
4. Ai sẽ xác minh, khắc phục và kiểm tra lại?

## 2. Ba nguồn bằng chứng chính

| Nguồn | Đối tượng được kiểm tra | Ví dụ phát hiện | Hướng xử lý thường gặp |
|---|---|---|---|
| Dependency scanning / SCA | Package, phiên bản, cây phụ thuộc, image hoặc artifact | Dependency có CVE, package hết hỗ trợ, license cần xem xét | Nâng phiên bản, thay package, áp dụng bản vá hoặc đánh giá rủi ro |
| Secret scanning | Source, cấu hình, lịch sử commit và artifact được quét | API token, private key, mật khẩu hoặc credential | Thu hồi/luân chuyển bí mật, điều tra phạm vi sử dụng, loại bỏ khỏi nguồn lưu trữ |
| SAST | Luồng dữ liệu và cấu trúc mã nguồn | SQL injection, path traversal, command injection, SSRF | Xác minh đường dữ liệu, sửa mã, bổ sung test và chạy lại scanner |

Một sản phẩm có thể tích hợp cả ba loại kiểm tra trong cùng giao diện, nhưng không nên gộp ý nghĩa của chúng. Ví dụ, một CVE thuộc về thành phần dependency; một chuỗi trông giống token thuộc về phát hiện secret; một luồng dữ liệu nguy hiểm trong hàm xử lý request thuộc về SAST. Mỗi loại cần bằng chứng, cách xác minh và quy trình khắc phục riêng.

## 3. Đọc kết quả quét dependency

### 3.1. Scanner xác định dependency từ đâu?

SCA (Software Composition Analysis) nhận diện các thành phần phần mềm mà dự án sử dụng. Nguồn dữ liệu thường gồm:

- Manifest khai báo package và phiên bản trực tiếp.
- Lockfile ghi lại phiên bản đã được phân giải, bao gồm nhiều dependency bắc cầu.
- SBOM (Software Bill of Materials) mô tả danh mục thành phần của một sản phẩm hoặc artifact.
- Metadata của package, binary, container image hoặc thư viện được vendoring.
- Kết quả phân tích mã nguồn hoặc cấu trúc thư mục để nhận diện thành phần khi thiếu manifest.

Manifest và lockfile có vai trò khác nhau. Manifest mô tả các yêu cầu dependency mà dự án khai báo; lockfile giúp tái tạo cây phiên bản cụ thể đã được phân giải. Khi chỉ xem manifest, nhóm có thể bỏ sót phiên bản bắc cầu thực tế. Khi chỉ quét lockfile, công cụ vẫn có thể không nhận diện đầy đủ binary hoặc mã bên thứ ba được chép thủ công.

Vì vậy, cần xác định scanner đã quét loại đầu vào nào và có bao phủ dependency trực tiếp lẫn bắc cầu hay không.

### 3.2. Dependency trực tiếp và dependency bắc cầu

- **Dependency trực tiếp (direct dependency):** package được dự án khai báo và sử dụng trực tiếp.
- **Dependency bắc cầu (transitive dependency):** package được một dependency khác kéo vào cây phụ thuộc.

Một ứng dụng có thể không khai báo trực tiếp thư viện có lỗ hổng, nhưng vẫn sử dụng nó thông qua một package khác. Ví dụ:

~~~text
Ứng dụng
└── web-framework
    └── request-parser
        └── vulnerable-library
~~~

Trong trường hợp này, phát hiện nằm ở package cuối cây. Nhóm cần xác định package cha nào đưa nó vào, phiên bản nào được khóa và liệu có thể nâng package cha hoặc override dependency theo cách được hỗ trợ hay không.

Không nên chỉ xóa package bắc cầu khỏi lockfile bằng thao tác thủ công nếu package manager sẽ tái tạo lại cây phụ thuộc. Thay đổi cần được thực hiện qua manifest, cơ chế override/resolution hoặc phiên bản dependency cha phù hợp, sau đó tạo lại lockfile và kiểm thử.

### 3.3. Những trường thông tin cần đọc trong một phát hiện SCA

Một kết quả SCA hữu ích thường cung cấp:

| Trường | Ý nghĩa |
|---|---|
| Component/package | Tên thành phần được nhận diện |
| Ecosystem | Hệ sinh thái package, ví dụ npm, Maven, NuGet hoặc PyPI |
| Installed version | Phiên bản đang có trong cây dependency hoặc artifact |
| Affected range | Khoảng phiên bản bị ảnh hưởng theo advisory |
| Fixed version | Phiên bản được cho là đã khắc phục, nếu có |
| Vulnerability ID | Mã định danh như CVE hoặc mã advisory của nhà cung cấp |
| Severity / CVSS | Mức độ nghiêm trọng theo nguồn dữ liệu |
| Dependency path | Đường dẫn từ ứng dụng đến package bị ảnh hưởng |
| Reachability | Bằng chứng hoặc ước lượng về khả năng luồng mã sử dụng phần bị ảnh hưởng |
| Evidence source | Cơ sở dữ liệu advisory, SBOM, manifest, lockfile hoặc nguồn nhận diện |

Cần kiểm tra phiên bản đang dùng có thực sự nằm trong affected range hay không. Một advisory có thể áp dụng cho một nhánh phiên bản cụ thể, một cấu hình cụ thể hoặc chỉ một tính năng nhất định.

Nếu có fixed version, hãy kiểm tra khả năng tương thích và đường nâng cấp. Nếu chưa có bản sửa, nhóm có thể cần thay package, tắt tính năng bị ảnh hưởng, cô lập thành phần hoặc áp dụng biện pháp giảm thiểu do nhà cung cấp khuyến nghị.

### 3.4. CVE, advisory và CVSS nói lên điều gì?

- **CVE** là mã định danh công khai cho một lỗ hổng đã được ghi nhận.
- **Security advisory** cung cấp thông tin về phạm vi ảnh hưởng, phiên bản, điều kiện khai thác và biện pháp khắc phục. Advisory có thể do nhà cung cấp hoặc cơ sở dữ liệu bảo mật công bố.
- **CVSS** là hệ thống chấm điểm mức độ nghiêm trọng của lỗ hổng dựa trên các đặc tính kỹ thuật. Điểm số giúp so sánh và sắp xếp ban đầu, nhưng không tự quyết định mức ưu tiên của dự án.

Một CVE có CVSS cao vẫn cần được đặt trong bối cảnh triển khai. Nhóm nên xem xét package có thực sự được đóng gói hay chỉ tồn tại trong công cụ phát triển; chức năng bị ảnh hưởng có được bật; thành phần có thể tiếp cận từ luồng bên ngoài; dữ liệu hoặc quyền nào có thể bị tác động; và có biện pháp bảo vệ bổ sung nào đang hoạt động.

Ngược lại, điểm CVSS thấp hơn không có nghĩa có thể bỏ qua. Một lỗ hổng trong thư viện xử lý xác thực, phân quyền hoặc dữ liệu nhạy cảm có thể cần ưu tiên cao do vai trò của nó trong sản phẩm.

### 3.5. Reachability và khả năng khai thác

Một số công cụ cung cấp thông tin reachability để ước lượng liệu ứng dụng có gọi đến đoạn mã bị ảnh hưởng hay không. Đây là bằng chứng hữu ích, nhưng cần hiểu giới hạn:

- Không có bằng chứng reachability có thể do công cụ thiếu thông tin build, phân tích không đầy đủ hoặc luồng gọi được tạo động.
- Có reachability cho biết một đường gọi có thể tồn tại, nhưng chưa chắc điều kiện khai thác đã được đáp ứng.
- Reachability không thay thế việc kiểm tra cấu hình, dữ liệu đầu vào, quyền và môi trường thực tế.

Do đó, không nên tự động đóng một lỗ hổng chỉ vì scanner không tìm thấy đường gọi. Nếu kết quả reachability không rõ, hãy đánh dấu cần điều tra và bổ sung bằng chứng từ build, test hoặc phân tích thủ công.

### 3.6. Ví dụ xử lý một dependency có lỗ hổng

Giả sử scanner báo package request-parser trong cây phụ thuộc có phiên bản thuộc affected range. Kết quả chỉ ra package được kéo vào bởi web-framework.

Nhóm có thể:

1. Kiểm tra lockfile để xác nhận phiên bản thực tế và dependency path.
2. Đọc advisory để xác định phiên bản bị ảnh hưởng, điều kiện khai thác và bản sửa.
3. Xác định package có nằm trong artifact phát hành hay chỉ dùng ở môi trường phát triển.
4. Kiểm tra ứng dụng có dùng chức năng bị ảnh hưởng và dữ liệu đầu vào có thể đến từ nguồn không tin cậy không.
5. Nâng web-framework lên phiên bản đã cập nhật, hoặc áp dụng resolution được hỗ trợ nếu cần.
6. Tạo lại lockfile, chạy build/test và quét SCA lần nữa.
7. Lưu bằng chứng phiên bản mới và đóng phát hiện khi scanner xác nhận không còn bị ảnh hưởng.

Nếu chưa thể nâng cấp do tương thích, cần ghi người chịu trách nhiệm, lý do, mức độ rủi ro, biện pháp giảm thiểu và thời điểm đánh giá lại.

## 4. Đọc kết quả quét bí mật

### 4.1. Secret là gì?

Secret là dữ liệu xác thực hoặc dữ liệu mật cho phép truy cập một hệ thống, dịch vụ hay tài nguyên. Ví dụ:

- API key và access token.
- Mật khẩu tài khoản hoặc chuỗi kết nối cơ sở dữ liệu có thông tin xác thực.
- Private key, certificate key hoặc signing key.
- Cloud credential, service account key và webhook secret.
- Token dùng trong CI/CD hoặc tài khoản dịch vụ.

Một secret bị commit vào repository có thể bị sao chép qua clone, fork, log, cache, artifact hoặc bản backup. Xóa dòng chứa secret khỏi commit mới nhất không bảo đảm bí mật đã được thu hồi khỏi những bản sao trước đó.

### 4.2. Scanner nhận diện secret bằng cách nào?

Secret scanner có thể kết hợp nhiều phương pháp:

- **Pattern matching:** tìm chuỗi theo định dạng hoặc tiền tố thường gặp của một nhà cung cấp.
- **Entropy analysis:** phát hiện chuỗi có độ ngẫu nhiên cao, có thể là token hoặc key.
- **Context analysis:** xem tên biến, tên file, vị trí và văn cảnh xung quanh chuỗi.
- **Provider validation:** trong một số tích hợp, kiểm tra token với dịch vụ phát hành để xác định còn hiệu lực hay không.

Các phương pháp này có thể tạo false positive. Một chuỗi mẫu trong tài liệu, test fixture hoặc ví dụ có thể trông giống credential thật. Một secret có định dạng lạ hoặc bị chia nhỏ có thể không được phát hiện.

Kết quả cần được xác minh theo quy trình an toàn. Không sao chép giá trị secret vào ticket, chat hoặc log để thảo luận. Chỉ lưu vị trí, loại credential, trạng thái xác minh và mã tham chiếu cần thiết.

### 4.3. Những thông tin cần đọc

| Trường | Ý nghĩa |
|---|---|
| Secret type | Loại token, key hoặc credential mà scanner nghi ngờ |
| File/path | File có chứa chuỗi đáng ngờ |
| Line/commit | Vị trí và commit liên quan |
| Detection method | Pattern, entropy, context hoặc provider validation |
| Confidence | Mức độ tin cậy của nhận diện nếu công cụ cung cấp |
| Validation status | Chưa xác minh, hợp lệ, không hợp lệ hoặc không hỗ trợ xác minh |
| Exposure scope | Source hiện tại, lịch sử Git, artifact, log hoặc môi trường khác nếu đã xác định |
| Owner | Nhóm sở hữu credential hoặc hệ thống liên quan |

Cần xác định scanner đã quét file hiện tại hay cả lịch sử Git. Một số cấu hình chỉ kiểm tra diff của PR; một số cấu hình quét toàn bộ repository hoặc lịch sử. Không được mặc định rằng một lần quét PR đã kiểm tra mọi commit cũ.

### 4.4. Xử lý khi phát hiện secret có khả năng bị lộ

Nếu credential có khả năng là thật, ưu tiên xử lý việc credential còn hiệu lực:

1. Xác định loại credential và hệ thống phát hành, thông qua quy trình nội bộ an toàn.
2. Thu hồi hoặc vô hiệu hóa credential bị lộ.
3. Tạo credential mới và cập nhật nơi sử dụng theo quy trình quản lý secret.
4. Kiểm tra log truy cập và hoạt động đáng ngờ trong khoảng thời gian liên quan.
5. Xác định các nơi secret đã xuất hiện: commit, lịch sử Git, PR, log, artifact, cache hoặc bản sao khác.
6. Loại secret khỏi source và lịch sử theo quy trình được phê duyệt, sau khi đã thu hồi credential.
7. Chạy lại secret scanning và xác minh không còn phát hiện tương ứng.
8. Ghi nhận sự cố, phạm vi ảnh hưởng và biện pháp ngăn tái diễn.

**Thu hồi hoặc luân chuyển credential là bước ưu tiên.** Việc viết lại lịch sử Git có thể giảm khả năng tiếp tục nhìn thấy chuỗi trong repository, nhưng không làm credential cũ mất hiệu lực. Mọi bản clone hoặc artifact đã tạo trước đó cũng có thể vẫn chứa giá trị cũ.

### 4.5. False positive và trường hợp được miễn trừ

Một cảnh báo có thể là false positive khi chuỗi chỉ là placeholder, dữ liệu giả hoặc ví dụ không thể dùng để xác thực. Trước khi miễn trừ, cần xác minh rằng:

- Giá trị không phải credential thật và không thể dùng để truy cập hệ thống.
- Không có bản sao thật trong lịch sử, artifact hoặc log liên quan.
- Ngoại lệ chỉ áp dụng cho chuỗi hoặc vị trí cần thiết.
- Lý do và người xác nhận được ghi lại theo quy trình.

Không nên tạo ngoại lệ rộng cho cả file hoặc thư mục chỉ vì một chuỗi mẫu. File cấu hình hoặc test vẫn có thể chứa secret thật ở lần thay đổi sau.

## 5. Đọc kết quả phân tích mã có rủi ro bảo mật

### 5.1. SAST tìm vấn đề gì?

SAST (Static Application Security Testing) phân tích source hoặc biểu diễn trung gian của chương trình để tìm mẫu có thể dẫn đến lỗ hổng. Một số nhóm vấn đề thường gặp:

- Injection: dữ liệu không tin cậy được đưa vào câu truy vấn, lệnh hoặc interpreter.
- Path traversal: đầu vào có thể điều khiển đường dẫn file ngoài phạm vi cho phép.
- SSRF: ứng dụng gửi request đến đích do người dùng kiểm soát mà thiếu kiểm tra phù hợp.
- Insecure deserialization: dữ liệu được giải tuần tự theo cách có thể kích hoạt hành vi nguy hiểm.
- Broken access control: kiểm tra quyền không đầy đủ hoặc đặt sai vị trí.
- Cryptographic misuse: dùng thuật toán, chế độ hoặc cách quản lý khóa không phù hợp.
- Unsafe file handling: xử lý upload, tên file, loại nội dung hoặc quyền truy cập thiếu kiểm soát.
- Sensitive data exposure: dữ liệu nhạy cảm bị ghi log, trả về hoặc lưu trữ không phù hợp.

Tên rule, cách phân loại và khả năng phát hiện phụ thuộc vào công cụ, ngôn ngữ và framework. Một cảnh báo thường chỉ ra một mẫu mã hoặc đường dữ liệu đáng ngờ; người review cần kiểm tra điều kiện thực thi và bối cảnh ứng dụng.

### 5.2. Source, sink và sanitizer

Một cách đọc nhiều phát hiện SAST là xác định ba thành phần:

- **Source:** nơi dữ liệu không tin cậy đi vào ứng dụng, ví dụ query parameter, request body, header, file upload hoặc dữ liệu từ hệ thống bên ngoài.
- **Sink:** nơi dữ liệu được sử dụng theo cách nhạy cảm, ví dụ câu SQL, lệnh hệ điều hành, đường dẫn file, URL request hoặc HTML được render.
- **Sanitizer/validation:** bước kiểm tra, chuẩn hóa, encode hoặc dùng API an toàn để ngăn dữ liệu gây ra hành vi ngoài ý muốn.

Ví dụ minh họa về SQL injection:

~~~text
Source:
  request.query["name"]

Sink:
  SQL query được nối chuỗi trực tiếp từ giá trị name

Biện pháp:
  Dùng parameterized query và kiểm tra nghiệp vụ phù hợp
~~~

Khi xem cảnh báo, hãy theo dõi dữ liệu từ source đến sink. Xác định có validation hoặc API an toàn ở giữa hay không; kiểm tra liệu validation có phù hợp với ngữ cảnh sử dụng hay chỉ kiểm tra hình thức. Việc xóa ký tự đặc biệt bằng một bộ lọc chung thường không thay thế được parameterized query hoặc API chuyên dụng.

### 5.3. Vì sao SAST có thể báo sai hoặc bỏ sót?

SAST thường dựa trên mô hình ngôn ngữ, framework, luồng dữ liệu và cấu hình phân tích. Các giới hạn phổ biến gồm:

- Luồng dữ liệu đi qua reflection, dynamic dispatch hoặc framework tùy biến không được mô hình hóa đầy đủ.
- Sanitizer nội bộ không được scanner nhận diện.
- Dữ liệu đến từ cấu hình hoặc dịch vụ bên ngoài chưa nằm trong phạm vi phân tích.
- Mã sinh tự động hoặc dependency không có source tương ứng.
- Một đường gọi chỉ xuất hiện trong điều kiện runtime đặc biệt.
- Rule không bao phủ một loại lỗi hoặc pattern mới.

Vì vậy, cần phân biệt:
- **False positive:** cảnh báo không phản ánh lỗ hổng trong ngữ cảnh thực tế.
- **False negative:** lỗ hổng tồn tại nhưng scanner không phát hiện.
- **Needs review:** chưa đủ bằng chứng để xác nhận hoặc bác bỏ.

Không nên đóng cảnh báo chỉ vì test hiện tại không tái hiện được. Cần kiểm tra liệu test có bao phủ đúng đường dữ liệu, cấu hình và điều kiện khai thác hay không.

### 5.4. Đọc một finding SAST

Một finding nên được xem xét qua các trường:

| Trường | Câu hỏi |
|---|---|
| Rule ID / CWE | Scanner đang mô tả loại điểm yếu nào? |
| File và vị trí | Vấn đề nằm ở đoạn mã nào? |
| Source và sink | Dữ liệu đến từ đâu và được sử dụng ở đâu? |
| Data flow | Đường đi của dữ liệu được scanner suy luận như thế nào? |
| Severity | Công cụ phân loại mức nghiêm trọng ra sao? |
| Confidence | Bằng chứng có chắc chắn hay chỉ là heuristic? |
| Exploitability/context | Điều kiện nào khiến vấn đề có thể bị kích hoạt? |
| Remediation guidance | API hoặc cách triển khai an toàn được khuyến nghị là gì? |

CWE (Common Weakness Enumeration) là hệ thống phân loại các dạng điểm yếu phần mềm. CWE giúp nhóm hiểu bản chất vấn đề và liên kết các phát hiện tương tự, nhưng một mã CWE không tự mô tả đầy đủ tác động trong ứng dụng cụ thể.

### 5.5. Ví dụ xác minh một cảnh báo path traversal

Giả sử SAST phát hiện tên file từ request được nối vào thư mục lưu trữ. Nhóm cần:

1. Xác định người dùng có thể kiểm soát giá trị tên file hay không.
2. Theo dõi giá trị đó đến thao tác đọc/ghi file.
3. Kiểm tra ứng dụng có chuẩn hóa đường dẫn và xác minh đường dẫn cuối cùng vẫn nằm trong thư mục được phép không.
4. Xem xét symlink, encoding và khác biệt hệ điều hành nếu có liên quan.
5. Ưu tiên API nhận diện file ID hoặc tên đã ánh xạ thay vì dùng trực tiếp đường dẫn tùy ý.
6. Bổ sung test cho đường dẫn hợp lệ, đường dẫn ngoài phạm vi và các biến thể đầu vào.
7. Chạy lại SAST và test để xác minh sửa đổi.

Không nên kết luận an toàn chỉ vì chuỗi đầu vào không chứa một mẫu như ../. Cần kiểm tra cách hệ điều hành và API xử lý đường dẫn sau chuẩn hóa.

## 6. Phân biệt severity, confidence và priority

Ba thuộc tính này trả lời các câu hỏi khác nhau:

- **Severity:** nếu vấn đề xảy ra, mức độ tác động kỹ thuật có thể nghiêm trọng đến đâu?
- **Confidence:** bằng chứng của scanner có đáng tin đến mức nào?
- **Priority:** nhóm nên xử lý vấn đề này trước những công việc nào, dựa trên rủi ro và bối cảnh sản phẩm?

Ví dụ:

- Một cảnh báo SAST severity cao nhưng confidence thấp có thể cần xác minh nhanh trước khi quyết định chặn PR.
- Một dependency CVE severity trung bình nhưng nằm trong dịch vụ công khai, xử lý dữ liệu quan trọng và có đường khai thác rõ có thể được ưu tiên cao.
- Một secret scanner phát hiện token đã được xác nhận là credential thật cần được xử lý khẩn cấp vì credential có thể đang còn hiệu lực, dù scanner không cung cấp CVSS.

Không nên dùng một điểm severity duy nhất để sắp xếp mọi loại phát hiện. Nhóm cần xét thêm khả năng khai thác, mức phơi nhiễm, dữ liệu và quyền bị ảnh hưởng, phạm vi triển khai, biện pháp giảm thiểu, trạng thái bản vá và thời gian tồn tại của phát hiện.

## 7. Quy trình phân loại và xử lý phát hiện

Một quy trình nhất quán giúp tránh tình trạng cảnh báo bị đóng mà không có bằng chứng hoặc bị bỏ qua vì quá nhiều nhiễu.

### 7.1. Các trạng thái xử lý đề xuất

| Trạng thái | Ý nghĩa | Bước tiếp theo |
|---|---|---|
| New | Phát hiện mới, chưa được xem xét | Gán người phụ trách và xác minh |
| Confirmed | Có bằng chứng rủi ro tồn tại | Ưu tiên và tạo công việc khắc phục |
| Needs investigation | Chưa đủ dữ liệu để kết luận | Bổ sung log, test, dependency path hoặc review |
| False positive | Đã xác minh cảnh báo không đúng trong ngữ cảnh này | Ghi lý do và phạm vi ngoại lệ |
| Accepted risk | Rủi ro được hiểu và chấp nhận có chủ đích | Ghi người phê duyệt, biện pháp giảm thiểu và hạn xem xét |
| Fixed | Đã sửa hoặc nâng cấp | Chạy lại scanner và test để xác minh |
| Verified closed | Scanner không còn phát hiện và bằng chứng kiểm tra đạt | Đóng phát hiện theo quy trình |

Tên trạng thái có thể khác giữa các công cụ. Nhóm nên thống nhất ý nghĩa và điều kiện chuyển trạng thái để báo cáo giữa các team có thể so sánh.

### 7.2. Luồng xử lý

~~~mermaid
flowchart TD
    A[Scanner tạo finding] --> B[Kiểm tra nguồn và phạm vi]
    B --> C{Đủ bằng chứng?}
    C -->|Chưa| D[Needs investigation]
    D --> E[Bổ sung dữ liệu, test hoặc review]
    E --> B
    C -->|Đủ| F{Rủi ro có được xác nhận?}
    F -->|Không| G[False positive có lý do]
    F -->|Có| H[Đánh giá tác động và priority]
    H --> I{Có thể khắc phục?}
    I -->|Có| J[Sửa mã, nâng dependency hoặc thu hồi secret]
    I -->|Chưa| K[Accepted risk có người duyệt và thời hạn]
    J --> L[Chạy lại scanner và kiểm thử]
    L --> M{Đã xác minh?}
    M -->|Chưa| D
    M -->|Rồi| N[Verified closed]
~~~

Đối với secret có khả năng bị lộ, bước thu hồi credential cần được thực hiện ngay khi xác nhận hoặc có cơ sở hợp lý rằng credential là thật. Không nên chờ đến khi hoàn tất toàn bộ quy trình phân loại thông thường mới vô hiệu hóa credential.

### 7.3. Bằng chứng cần lưu

Một ticket xử lý tốt nên lưu:

- Finding ID, loại scanner và phiên bản công cụ.
- Project, branch, commit SHA và thời điểm quét.
- Package/version, file/line, CVE/CWE hoặc loại secret phù hợp.
- Mô tả ngắn về đường dữ liệu hoặc dependency path.
- Severity, confidence và lý do ưu tiên.
- Người phụ trách, trạng thái và thời hạn.
- Cách khắc phục hoặc lý do chấp nhận rủi ro.
- Kết quả quét lại và test liên quan.

Với secret, không lưu giá trị credential trong ticket hoặc log. Chỉ lưu loại secret, vị trí, mã phát hiện và thông tin tham chiếu an toàn.

## 8. Tích hợp kết quả vào commit, PR và CI

### 8.1. Quét sớm và quét lại ở nhiều mốc

Một chiến lược thường gặp:

- **Commit/pre-commit:** kiểm tra nhanh secret và các rule bảo mật có chi phí thấp để ngăn dữ liệu nhạy cảm bị đưa vào repository.
- **Pull request:** quét dependency thay đổi, secret trong diff và SAST trên mã mới hoặc phạm vi bị ảnh hưởng.
- **Main branch:** chạy phân tích đầy đủ hơn để cập nhật baseline, cây dependency và trạng thái bảo mật của nhánh chính.
- **Build/release:** quét artifact, container hoặc SBOM thực tế sẽ được phát hành.
- **Định kỳ:** quét lại dependency và artifact để phát hiện advisory mới được công bố sau thời điểm commit.

Quét ở PR giúp phản hồi sớm, nhưng không thay thế việc quét lại dependency sau này. Một package hôm nay chưa có advisory có thể được công bố lỗ hổng vào ngày mai.

### 8.2. Quality gate cho bảo mật

Quality gate có thể đặt điều kiện theo loại phát hiện, ví dụ:

- Không cho phép secret đã xác nhận xuất hiện trong thay đổi mới.
- Không cho phép dependency mới có lỗ hổng vượt ngưỡng rủi ro đã chọn.
- Không cho phép SAST finding mới thuộc nhóm nghiêm trọng đã được xác định.
- Yêu cầu các phát hiện có rủi ro cao phải có owner và quyết định trước khi merge.
- Không chấp nhận ngoại lệ đã hết hạn.

Ngưỡng cụ thể phải phù hợp với sản phẩm, khả năng scanner và chính sách tổ chức. Không nên chặn pipeline chỉ dựa vào tổng số finding nếu số liệu gồm nhiều cảnh báo cũ hoặc false positive chưa được phân loại. Ngược lại, không nên hạ gate chỉ để giảm số lần pipeline thất bại.

### 8.3. Baseline và mã mới

Với repository có nhiều cảnh báo lịch sử, nhóm có thể lưu baseline và áp dụng gate nghiêm hơn cho finding mới. Cần bảo đảm:

- Baseline gắn với commit hoặc mốc tham chiếu rõ ràng.
- Finding cũ vẫn được theo dõi theo tuổi, severity và owner.
- Khi PR sửa vùng mã cũ, finding liên quan được xem xét lại.
- Thay đổi dependency không bị bỏ qua chỉ vì package đã tồn tại từ trước.
- Secret cũ trong lịch sử vẫn được xử lý nếu credential có thể còn hiệu lực.

Baseline là cách quản lý nợ hiện hữu, không phải cơ chế xóa trách nhiệm xử lý.

## 9. Ưu tiên khắc phục theo bối cảnh

Một cách sắp xếp thực tế là kết hợp mức độ nghiêm trọng với bốn yếu tố:

1. **Exposure:** thành phần có thể truy cập từ Internet, mạng nội bộ, người dùng đăng nhập hay chỉ từ môi trường build?
2. **Exploitability:** có điều kiện khai thác thực tế, đường dữ liệu và quyền cần thiết hay không?
3. **Impact:** dữ liệu, tài khoản, dịch vụ hoặc hoạt động nghiệp vụ nào có thể bị ảnh hưởng?
4. **Remediation:** có bản vá an toàn, phiên bản thay thế hoặc biện pháp giảm thiểu khả thi không?

Ví dụ về cách ưu tiên:

| Tình huống | Hướng ưu tiên |
|---|---|
| Credential thật bị commit và còn hiệu lực | Thu hồi/luân chuyển ngay, sau đó điều tra phạm vi lộ |
| Dependency có lỗ hổng nghiêm trọng trong thành phần công khai và có đường khai thác | Ưu tiên nâng cấp hoặc giảm thiểu khẩn cấp |
| SAST phát hiện injection trong endpoint nhận dữ liệu không tin cậy | Xác minh nhanh và ưu tiên sửa theo tác động |
| CVE ở package chỉ dùng trong test, không được đóng gói | Xác minh phạm vi và đánh giá theo chính sách dependency |
| Cảnh báo SAST confidence thấp, thiếu đường dữ liệu | Điều tra, bổ sung bằng chứng trước khi quyết định |
| Dependency không còn được hỗ trợ nhưng chưa có CVE | Lập kế hoạch nâng cấp dựa trên mức độ quan trọng và khả năng thay thế |

Đây là ví dụ về cách suy luận, không phải bảng xếp hạng cố định. Mỗi tổ chức cần quy định thời hạn xử lý theo mức rủi ro và yêu cầu vận hành.

## 10. Ví dụ tổng hợp: một PR có ba loại phát hiện

Giả sử PR bổ sung endpoint nhập dữ liệu khách hàng. CI báo ba finding:

**Finding A — Dependency**

SCA phát hiện package parser trong cây dependency có phiên bản nằm trong affected range. Package được kéo vào bởi framework đang dùng.

Cách xử lý: kiểm tra lockfile, advisory, dependency path và phiên bản đã sửa; nâng framework hoặc điều chỉnh dependency theo cách được hỗ trợ; chạy test tương thích và SCA lại.

**Finding B — Secret**

Secret scanner phát hiện chuỗi có định dạng API token trong file cấu hình test.

Cách xử lý: xác minh qua quy trình an toàn xem đó là placeholder hay credential thật. Nếu là credential thật hoặc có khả năng đã bị lộ, thu hồi/luân chuyển trước, điều tra các bản sao và loại bỏ chuỗi khỏi source. Nếu là dữ liệu giả, ghi bằng chứng và tạo ngoại lệ hẹp nếu cần.

**Finding C — SAST**

SAST phát hiện dữ liệu từ request được nối vào câu truy vấn.

Cách xử lý: lần theo source và sink, kiểm tra API truy vấn có tham số hay không, sửa sang parameterized query, bổ sung test với đầu vào đặc biệt và chạy lại SAST.

Ba finding không nên được xử lý bằng một thao tác chung. Dependency cần nâng cấp thành phần; secret cần bảo vệ credential và điều tra việc lộ; SAST cần sửa luồng xử lý dữ liệu. CI chỉ nên cho PR qua khi các điều kiện gate được đáp ứng hoặc có ngoại lệ được phê duyệt theo chính sách.

## 11. Những giới hạn cần ghi nhận

Mỗi loại scanner đều có điểm mù:

- SCA có thể không nhận diện package được chép thủ công, binary không có metadata hoặc thành phần do build sinh ra.
- Cơ sở dữ liệu advisory có thể cập nhật trễ, thiếu thông tin hoặc có đánh giá khác nhau giữa các nguồn.
- Secret scanning có thể bỏ sót credential bị mã hóa, chia nhỏ hoặc được tạo động; cũng có thể báo chuỗi mẫu.
- SAST phụ thuộc mô hình ngôn ngữ, framework, cấu hình build và khả năng suy luận data flow.
- Báo cáo có thể sai lệch nếu scanner quét nhầm commit, thiếu file hoặc dùng dữ liệu build/test cũ.
- Kết quả quét source không nhất thiết phản ánh chính xác artifact được đóng gói và triển khai.

Do đó, nên kết hợp scanner với review, kiểm thử bảo mật, quản lý dependency, giám sát runtime và quy trình phản ứng sự cố. Khi một phạm vi không được quét, hãy ghi rõ khoảng trống và biện pháp kiểm soát thay thế.

## 12. Theo dõi hiệu quả của hoạt động quét

Ngoài tổng số finding, nhóm có thể theo dõi:

| Chỉ số | Ý nghĩa quản lý |
|---|---|
| Finding mới theo loại và severity | Rủi ro mới đang xuất hiện ở đâu |
| Mean time to triage | Thời gian từ lúc phát hiện đến lúc có quyết định |
| Mean time to remediate | Thời gian từ lúc xác nhận đến khi khắc phục |
| Finding quá hạn | Vấn đề vượt thời hạn xử lý theo chính sách |
| Tỷ lệ false positive | Chất lượng và độ phù hợp của rule |
| Dependency quá hạn cập nhật | Nợ nâng cấp thành phần |
| Secret đã thu hồi đúng hạn | Khả năng phản ứng khi credential bị lộ |
| Finding tái xuất hiện | Chất lượng của biện pháp khắc phục hoặc quy trình phòng ngừa |
| Phạm vi quét thành công | Mức độ đầy đủ của source, dependency và artifact được kiểm tra |

Cần định nghĩa mẫu số và phạm vi đo. Ví dụ, số finding giảm có thể do mã đã tốt hơn, nhưng cũng có thể do scanner ngừng quét một thư mục hoặc thay đổi rule. Khi so sánh theo thời gian, hãy ghi nhận phiên bản công cụ, cấu hình, baseline và phạm vi quét.

## 13. Checklist đọc và xử lý báo cáo

- [ ] Xác nhận report thuộc đúng project, branch, commit và artifact.
- [ ] Xác minh scanner đã quét đầy đủ source, manifest, lockfile và phạm vi cần thiết.
- [ ] Với SCA, kiểm tra package, ecosystem, phiên bản, affected range, fixed version và dependency path.
- [ ] Với CVE, đọc advisory và đánh giá exposure, exploitability, impact cùng khả năng nâng cấp.
- [ ] Với secret, xác minh loại credential theo quy trình an toàn và không sao chép giá trị vào log/ticket.
- [ ] Nếu secret có khả năng bị lộ, thu hồi hoặc luân chuyển credential và kiểm tra phạm vi ảnh hưởng.
- [ ] Với SAST, lần theo source, sink, data flow và validation/sanitizer.
- [ ] Phân biệt severity, confidence và priority.
- [ ] Gán owner, trạng thái, thời hạn và cách khắc phục cho finding đã xác nhận.
- [ ] Ghi lý do và phạm vi cho false positive hoặc accepted risk.
- [ ] Chạy lại scanner và test sau khi sửa.
- [ ] Theo dõi finding cũ, ngoại lệ và advisory mới sau merge/release.

## 14. Kết luận

Kết quả quét dependency, bí mật và mã có rủi ro bảo mật là ba nguồn bằng chứng bổ sung cho nhau trong continuous inspection. SCA giúp nhóm hiểu thành phần phần mềm và lỗ hổng đã biết; secret scanning phát hiện credential có thể bị lộ; SAST chỉ ra các mẫu mã có thể tạo ra lỗ hổng trong quá trình xử lý dữ liệu.

Giá trị của scanner phụ thuộc vào việc nhóm đọc đúng bằng chứng, xác minh bối cảnh và chọn biện pháp phù hợp. Một phát hiện cần có người phụ trách, trạng thái và kết quả kiểm tra lại. Một báo cáo không có finding cũng cần được hiểu trong giới hạn phạm vi và khả năng của công cụ. Khi các kết quả được tích hợp có kiểm soát vào commit, PR và CI, nhóm có thể phát hiện rủi ro sớm, ưu tiên sửa chữa theo tác động và theo dõi cải thiện bằng dữ liệu có thể kiểm chứng.