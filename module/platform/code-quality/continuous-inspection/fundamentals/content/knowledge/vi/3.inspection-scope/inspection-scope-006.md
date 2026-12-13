# Phạm vi của phân tích bảo mật và các nguồn bằng chứng bổ sung

Phân tích bảo mật trong quy trình kiểm tra chất lượng mã liên tục giúp nhóm nhận diện những điểm yếu có thể bị khai thác trước khi thay đổi được phát hành. Phạm vi của công việc này rộng hơn việc tìm một mẫu mã nguy hiểm trong tệp nguồn. Một rủi ro có thể bắt đầu từ dữ liệu đầu vào, đi qua nhiều hàm, sử dụng thư viện bên ngoài, phụ thuộc cấu hình triển khai và chỉ trở thành lỗ hổng khi ứng dụng chạy trong một môi trường cụ thể.

Vì vậy, nhóm cần xác định rõ thành phần nào được kiểm tra, loại rủi ro nào được tìm kiếm, công cụ nào phù hợp và bằng chứng nào cần bổ sung để đánh giá kết quả. Phân tích tĩnh, quét dependency, quét secret, kiểm tra cấu hình, kiểm thử động và đánh giá thủ công cung cấp những góc nhìn khác nhau. Kết hợp chúng theo rủi ro và thời điểm trong commit, pull request (PR), CI và phát hành sẽ tạo ra phản hồi bảo mật có thể hành động.

## 1. Phạm vi phân tích bảo mật là gì?

Phạm vi phân tích bảo mật xác định bốn điều:

1. **Đối tượng được kiểm tra:** mã nguồn, thư viện phụ thuộc, tệp cấu hình, script build, container image, hạ tầng dưới dạng mã (IaC), API và thành phần chạy cùng ứng dụng.
2. **Rủi ro cần tìm:** lỗ hổng trong xử lý dữ liệu, xác thực và phân quyền, quản lý bí mật, cấu hình yếu, dependency dễ bị tấn công, sai sót trong chuỗi cung ứng phần mềm và những vấn đề liên quan.
3. **Phương pháp và thời điểm:** phân tích tĩnh, kiểm tra dependency, kiểm thử động, rà soát thủ công hoặc kết hợp nhiều phương pháp tại máy lập trình viên, PR, CI và trước phát hành.
4. **Bằng chứng dùng để kết luận:** vị trí mã, luồng dữ liệu, phiên bản thư viện, cấu hình triển khai, kết quả kiểm thử, thông tin lỗ hổng đã công bố và bối cảnh vận hành.

Phạm vi tốt cần đủ rộng để bao phủ đường đi của rủi ro, nhưng cũng đủ rõ để nhóm biết một kết quả có ý nghĩa gì và ai chịu trách nhiệm xử lý. Chỉ quét các tệp vừa thay đổi có thể bỏ sót một hàm cũ mà thay đổi mới đang gọi. Ngược lại, quét mọi thành phần ở mọi lần commit có thể kéo dài thời gian phản hồi và tạo ra nhiều cảnh báo không liên quan.

Một cách đặt câu hỏi hữu ích là: **thay đổi này làm dữ liệu, quyền truy cập, thành phần phụ thuộc hoặc cấu hình hệ thống thay đổi như thế nào; điều gì có thể bị lợi dụng; và chúng ta có bằng chứng gì để xác minh?**

## 2. Xác định bề mặt tấn công và ranh giới tin cậy

Trước khi chọn công cụ, nhóm cần hiểu ứng dụng nhận dữ liệu từ đâu, dữ liệu đi qua đâu, tài nguyên nào được bảo vệ và ranh giới tin cậy nằm ở đâu.

### 2.1. Nguồn dữ liệu và điểm sử dụng dữ liệu

Trong phân tích bảo mật ứng dụng, một số khái niệm thường được dùng:

- **Source (nguồn):** nơi dữ liệu đi vào hệ thống, chẳng hạn HTTP request, tham số URL, nội dung biểu mẫu, message queue, tệp tải lên, biến môi trường hoặc dữ liệu từ hệ thống bên ngoài.
- **Propagation (lan truyền):** các bước dữ liệu được truyền qua biến, hàm, lớp, dịch vụ hoặc bộ chuyển đổi.
- **Sink (điểm sử dụng nhạy cảm):** nơi dữ liệu có thể gây tác động bảo mật, chẳng hạn câu truy vấn SQL, lệnh hệ điều hành, HTML được hiển thị, đường dẫn tệp, lời gọi mạng hoặc thao tác truy cập tài nguyên.
- **Sanitization/validation (làm sạch và xác thực):** thao tác kiểm tra hoặc chuyển đổi dữ liệu nhằm bảo đảm dữ liệu phù hợp với ngữ cảnh sử dụng.
- **Trust boundary (ranh giới tin cậy):** điểm dữ liệu hoặc quyền truy cập đi từ một vùng có mức tin cậy này sang vùng khác, ví dụ từ trình duyệt vào API hoặc từ một dịch vụ bên ngoài vào hệ thống nội bộ.

Công cụ phân tích tĩnh có thể lần theo một số luồng source-to-sink để xác định dữ liệu không tin cậy có đến điểm sử dụng nhạy cảm mà thiếu biện pháp bảo vệ hay không. Tuy nhiên, kết quả phụ thuộc vào khả năng hiểu ngôn ngữ, framework, cấu hình và cách tổ chức mã của công cụ.

### 2.2. Thành phần cần đưa vào phạm vi

| Thành phần | Rủi ro thường cần xem xét | Bằng chứng có ích |
|---|---|---|
| Mã ứng dụng do nhóm phát triển | Injection, kiểm soát truy cập sai, xử lý lỗi không an toàn, rò rỉ dữ liệu | Diff, call graph, data flow, test và review |
| API và hợp đồng dữ liệu | Thiếu xác thực, phân quyền không nhất quán, lộ dữ liệu hoặc nhận dữ liệu quá rộng | API schema, middleware, policy, test API |
| Thư viện và package bên ngoài | Phiên bản có lỗ hổng, dependency bị bỏ bảo trì, nguồn package không đáng tin | Manifest, lockfile, dependency graph, SBOM và advisory |
| Secret và cấu hình | Khóa truy cập bị commit, quyền quá rộng, cấu hình debug hoặc mã hóa yếu | Secret scan, tệp cấu hình, biến môi trường, secret manager policy |
| Script build và pipeline CI/CD | Thực thi mã không đáng tin, token có quyền quá rộng, artifact không được xác minh | Pipeline definition, quyền runner, log build, provenance artifact |
| Container và IaC | Image dễ bị khai thác, cấu hình mạng hoặc quyền không an toàn, tài nguyên công khai ngoài dự kiến | Dockerfile, manifest, Terraform hoặc template triển khai, kết quả image scan |
| Thành phần triển khai và runtime | Lỗ hổng chỉ xuất hiện khi chạy, cấu hình thực tế khác cấu hình trong repo | Deployment inventory, log, trace, metric, DAST và kiểm thử môi trường |

Không phải dự án nào cũng dùng tất cả các thành phần trên. Phạm vi cần phản ánh kiến trúc thực tế. Ví dụ, một dịch vụ không đóng gói bằng container có thể không cần quét image, nhưng vẫn cần kiểm tra dependency, cấu hình triển khai và quyền của pipeline.

### 2.3. Phạm vi theo thay đổi và phạm vi toàn hệ thống

Nên phân biệt hai lớp:

- **Phạm vi thay đổi (changed scope):** tệp, hàm, dependency, API hoặc cấu hình bị tác động trực tiếp bởi commit/PR. Đây là phạm vi thích hợp để phản hồi nhanh và xác định trách nhiệm sửa.
- **Phạm vi nền (system baseline):** toàn bộ mã, dependency và thành phần liên quan của sản phẩm. Đây là cơ sở phát hiện lỗ hổng tồn đọng, phụ thuộc gián tiếp hoặc đường gọi bắt đầu ở mã cũ.

Một PR chỉ sửa một hàm có thể làm thay đổi cách một API cũ sử dụng dữ liệu. Do đó, công cụ cần xem xét ngữ cảnh gọi hàm và dependency liên quan khi có thể. Nhóm cũng nên duy trì kết quả quét nền theo lịch hoặc trên nhánh chính để phát hiện lỗ hổng mới được công bố trong thư viện dù mã ứng dụng không thay đổi.

## 3. Các phương pháp phân tích bảo mật và giới hạn của chúng

Không có một công cụ đơn lẻ phát hiện được mọi loại lỗ hổng. Mỗi phương pháp quan sát hệ thống ở một góc độ và có giới hạn riêng.

| Phương pháp | Đối tượng và cách kiểm tra | Ví dụ kết quả | Giới hạn thường gặp |
|---|---|---|---|
| SAST (Static Application Security Testing) | Phân tích mã nguồn hoặc mã trung gian mà không cần chạy ứng dụng | Dữ liệu request đi vào truy vấn SQL không tham số | Có thể thiếu ngữ cảnh runtime, framework hoặc luồng dữ liệu liên dịch vụ |
| SCA (Software Composition Analysis) | Phân tích package trực tiếp và gián tiếp cùng phiên bản | Dependency đang dùng có advisory bảo mật | Có advisory không đồng nghĩa ứng dụng chắc chắn bị khai thác; cần xem khả năng tiếp cận và cách sử dụng |
| Secret scanning | Tìm token, khóa, mật khẩu hoặc bí mật có khả năng bị đưa vào repository | Phát hiện chuỗi giống credential trong commit | Có thể nhận nhầm dữ liệu mẫu; secret đã xóa khỏi phiên bản mới vẫn có thể tồn tại trong lịch sử Git |
| DAST (Dynamic Application Security Testing) | Gửi request đến ứng dụng đang chạy để quan sát hành vi | Endpoint phản hồi khác thường với dữ liệu kiểm thử | Phụ thuộc môi trường, độ bao phủ đường đi và quyền truy cập; không chứng minh mọi nhánh đều an toàn |
| IAST (Interactive Application Security Testing) | Thu thập tín hiệu từ bên trong ứng dụng khi test hoặc request chạy | Theo dõi request đi qua các thành phần và điểm sử dụng nhạy cảm | Chỉ quan sát được đường đi đã thực thi và cần tích hợp phù hợp |
| Quét IaC và cấu hình | Đánh giá template hạ tầng, quyền, mạng và cấu hình dịch vụ | Storage có thể được công khai ngoài dự kiến | Cấu hình thực tế có thể khác tệp trong repository |
| Quét container và artifact | Kiểm tra package hệ điều hành, thư viện và cấu hình trong image | Image chứa package có lỗ hổng đã biết | Image được quét có thể khác artifact thực tế được triển khai |
| Fuzzing và kiểm thử chuyên biệt | Tạo nhiều đầu vào hoặc chuỗi thao tác để tìm hành vi bất thường | Parser gặp crash hoặc xử lý sai dữ liệu biên | Cần oracle, thời gian và môi trường phù hợp để xác định ý nghĩa bảo mật |
| Threat modeling và review thủ công | Phân tích mục tiêu, tài sản, ranh giới tin cậy, luồng nghiệp vụ và giả định | Phát hiện thiếu kiểm tra quyền ở một thao tác nghiệp vụ | Phụ thuộc hiểu biết của người đánh giá và cần cập nhật khi kiến trúc đổi |

### 3.1. Phân tích tĩnh SAST

SAST hữu ích khi nhóm muốn nhận cảnh báo sớm trong lúc viết mã hoặc khi mở PR. Công cụ có thể áp dụng rule để tìm mẫu nguy hiểm, theo dõi luồng dữ liệu và chỉ ra điểm thiếu xác thực hoặc mã hóa phù hợp.

SAST thường phát hiện được các lớp vấn đề như:

- Injection vào SQL, câu lệnh hệ điều hành hoặc template.
- Cross-site scripting (XSS) do dữ liệu không tin cậy được đưa vào ngữ cảnh HTML không an toàn.
- Sử dụng thuật toán mật mã hoặc hàm tạo số ngẫu nhiên không phù hợp.
- Xử lý đường dẫn tệp, deserialize hoặc redirect thiếu kiểm soát.
- Thiếu kiểm tra lỗi hoặc dùng API có cảnh báo bảo mật.

Rule cần được cấu hình theo ngôn ngữ, framework và cách viết mã của dự án. Một rule không hiểu wrapper nội bộ hoặc lớp truy cập dữ liệu có thể tạo cảnh báo sai hoặc bỏ sót luồng dữ liệu. Khi đó, nhóm cần bổ sung cấu hình, model luồng dữ liệu hoặc test xác minh.

### 3.2. Phân tích thành phần SCA

Ứng dụng thường sử dụng nhiều package trực tiếp và gián tiếp. SCA đối chiếu dependency với cơ sở dữ liệu advisory để tìm phiên bản có lỗ hổng đã biết, license theo chính sách và những rủi ro liên quan đến chuỗi cung ứng.

Kết quả SCA cần cho biết ít nhất package, phiên bản, đường phụ thuộc, phiên bản bị ảnh hưởng, phiên bản khắc phục nếu có và mã định danh advisory. Nhóm cần kiểm tra dependency có thực sự được đóng gói hoặc chạy trong môi trường liên quan hay không. Một package xuất hiện trong lockfile nhưng không được triển khai có thể có mức ưu tiên khác với package đang xử lý request từ Internet.

Quét dependency nên chạy lại định kỳ vì advisory có thể được công bố sau khi PR đã merge. Đây là lý do kiểm tra bảo mật không thể chỉ gắn với sự kiện thay đổi mã.

### 3.3. Quét secret

Secret scanning tìm dấu hiệu credential trong diff và lịch sử repository. Khi phát hiện secret có khả năng đang hoạt động, nhóm cần xử lý theo quy trình quản lý credential: thu hồi hoặc xoay vòng, xác minh phạm vi sử dụng, kiểm tra log truy cập và chuyển bí mật sang cơ chế quản lý phù hợp.

Xóa chuỗi khỏi commit mới không làm credential cũ tự mất hiệu lực. Nếu secret đã đi vào lịch sử Git hoặc được chia sẻ trong log, cần đánh giá phạm vi phơi lộ theo nơi dữ liệu đã được sao chép. Các chuỗi mẫu hoặc credential giả trong test cần được nhận diện rõ để tránh cảnh báo nhiễu, nhưng ngoại lệ không nên che phủ đường dẫn chứa bí mật thật.

### 3.4. Kiểm thử động và bằng chứng runtime

DAST kiểm tra ứng dụng từ góc nhìn bên ngoài khi ứng dụng đang chạy. Phương pháp này hữu ích để quan sát hành vi của endpoint, cấu hình HTTP, xác thực, phiên làm việc và một số luồng tấn công có thể tái hiện.

Kết quả DAST phụ thuộc vào endpoint được khám phá, tài khoản test, dữ liệu test và trạng thái môi trường. Một lần quét không thấy lỗ hổng không có nghĩa mọi endpoint đều an toàn. Cần ghi nhận phạm vi request đã chạy, môi trường, thời điểm, tài khoản và các khu vực chưa thể kiểm tra.

Log, trace và metric từ runtime bổ sung thông tin về cách ứng dụng thực sự hoạt động. Chúng có thể giúp xác định endpoint có được gọi, dependency nào được nạp, lỗi nào xuất hiện và một hành vi bất thường có lặp lại hay không. Tuy nhiên, dữ liệu vận hành cần được xử lý theo chính sách bảo vệ dữ liệu; không đưa token, mật khẩu hoặc dữ liệu cá nhân nhạy cảm vào báo cáo phân tích.

## 4. Những nguồn bằng chứng bổ sung cần kết hợp

Một cảnh báo chỉ trở nên đáng tin cậy khi có đủ ngữ cảnh để giải thích tại sao vấn đề có thể xảy ra và mức ảnh hưởng của nó. Các nguồn dưới đây giúp xác minh hoặc bổ sung kết quả phân tích mã.

### 4.1. Diff, lịch sử và cấu trúc mã

Diff cho biết thay đổi cụ thể; lịch sử commit và pull request cho biết lý do, người review và quyết định trước đó. Call graph và data flow cho biết hàm nào gọi hàm nào, dữ liệu đi qua những lớp nào và điểm sử dụng nhạy cảm nằm ở đâu.

Các bằng chứng này giúp trả lời:

- Dữ liệu không tin cậy có thể đi đến sink hay không?
- Thay đổi có bỏ qua middleware hoặc lớp kiểm soát quyền hiện có không?
- Một hàm cũ có được gọi từ endpoint mới không?
- Rule đang báo trên mã thực thi hay chỉ trên đoạn mã test, ví dụ hoặc mã sinh tự động?

### 4.2. Manifest, lockfile, dependency graph và SBOM

Manifest mô tả dependency được khai báo; lockfile ghi lại phiên bản được phân giải; dependency graph thể hiện đường phụ thuộc trực tiếp và gián tiếp. SBOM (Software Bill of Materials) là danh mục thành phần phần mềm của một artifact hoặc sản phẩm tại một thời điểm.

Các nguồn này hỗ trợ xác định package nào thực sự có trong bản build, đường phụ thuộc nào đưa package vào sản phẩm và artifact nào cần được đánh giá khi một advisory mới xuất hiện. SBOM phải gắn với phiên bản artifact cụ thể; danh sách package ở một nhánh mã không tự động đại diện cho mọi bản đã triển khai.

### 4.3. Cấu hình, IaC và thông tin môi trường

Tệp cấu hình trong repository cho biết cấu hình dự kiến. IaC mô tả một phần tài nguyên hạ tầng được tạo ra. Thông tin môi trường triển khai cho biết cấu hình thực tế, chẳng hạn quyền service account, network exposure, secret reference và phiên bản image.

Kết hợp các nguồn này giúp phân biệt lỗi trong mã với lỗi do môi trường. Một endpoint có kiểm tra xác thực trong mã nhưng được triển khai với middleware sai thứ tự vẫn có thể tạo ra rủi ro. Ngược lại, một cấu hình mặc định có vẻ yếu trong repository có thể đã được môi trường triển khai ghi đè; điều đó cần được xác minh bằng bằng chứng có nguồn gốc rõ ràng.

### 4.4. API schema, kiểm thử và tài liệu nghiệp vụ

API schema và hợp đồng dữ liệu giúp hiểu kiểu dữ liệu, quyền truy cập dự kiến và các trạng thái được hỗ trợ. Test cung cấp bằng chứng về hành vi đã được thực thi; test bảo mật có thể xác minh quyền truy cập, kiểm tra dữ liệu đầu vào, xử lý lỗi và hành vi với người dùng khác nhau.

Tài liệu nghiệp vụ giúp nhận diện những yêu cầu không thể suy ra chỉ từ cú pháp mã. Ví dụ, hai người dùng cùng vai trò vẫn có thể chỉ được phép xem bản ghi thuộc tổ chức của mình. Nếu chỉ kiểm tra role mà không kiểm tra quan hệ sở hữu tài nguyên, mã có thể vượt qua nhiều rule tĩnh nhưng vẫn có lỗi phân quyền ở cấp đối tượng.

### 4.5. Threat model, advisory và thông tin lỗ hổng

Threat model ghi lại tài sản, tác nhân, ranh giới tin cậy, luồng dữ liệu, giả định và biện pháp kiểm soát. Advisory từ nhà cung cấp, cơ sở dữ liệu lỗ hổng và thông báo bảo mật cung cấp thông tin về package hoặc phiên bản bị ảnh hưởng, điều kiện khai thác và hướng khắc phục.

Thông tin này giúp đánh giá liệu cảnh báo có áp dụng cho cách sử dụng thực tế hay không. Cần lưu nguồn, mã định danh, phiên bản dữ liệu và thời điểm tra cứu vì advisory và đánh giá mức độ nghiêm trọng có thể thay đổi.

### 4.6. Log, trace, metric và báo cáo sự cố

Dữ liệu vận hành có thể xác nhận một đường đi có thực sự được sử dụng, lỗi có xuất hiện trong môi trường thật và phạm vi ảnh hưởng có thể rộng đến đâu. Báo cáo sự cố trước đây giúp nhóm nhận ra mẫu lỗi lặp lại hoặc khu vực có rủi ro cao.

Bằng chứng runtime thường có giới hạn về thời gian lưu giữ và độ bao phủ. Việc không thấy request trong log không chứng minh request không thể xảy ra. Nhóm cần ghi rõ khoảng thời gian, hệ thống đã thu thập, tỷ lệ dữ liệu bị lấy mẫu và giới hạn quyền truy cập khi sử dụng các nguồn này.

### 4.7. Đánh giá nguồn bằng chứng

| Nguồn | Có thể xác minh điều gì | Cần kiểm tra thêm |
|---|---|---|
| Diff và call graph | Đường thực thi và tác động của thay đổi | Có bao phủ các nhánh gọi động hoặc dịch vụ bên ngoài không |
| Lockfile và SBOM | Thành phần và phiên bản có trong dependency hoặc artifact | SBOM thuộc build nào, có khớp artifact triển khai không |
| API schema và test | Hợp đồng và hành vi đã được kiểm tra | Có test quyền truy cập theo đối tượng và vai trò khác nhau không |
| IaC và cấu hình runtime | Cấu hình dự kiến và trạng thái triển khai | Dữ liệu có mới, đúng môi trường và đủ quyền quan sát không |
| Advisory bảo mật | Phiên bản và điều kiện bị ảnh hưởng đã biết | Phiên bản có thực sự được dùng và đường khai thác có khả thi không |
| Log, trace và metric | Hành vi quan sát được trong một khoảng thời gian | Có sampling, thiếu dữ liệu hoặc giới hạn lưu trữ không |
| Threat model và review | Rủi ro nghiệp vụ, giả định và thiết kế | Tài liệu có được cập nhật sau thay đổi kiến trúc không |

## 5. Đánh giá cảnh báo dựa trên bằng chứng và bối cảnh

Không nên quyết định xử lý chỉ dựa trên tên rule hoặc điểm severity. Một cảnh báo cần được xem xét qua nhiều chiều:

- **Mức độ nghiêm trọng (severity):** hậu quả tiềm tàng nếu vấn đề bị khai thác.
- **Khả năng khai thác (exploitability):** điều kiện và mức nỗ lực cần thiết để khai thác.
- **Khả năng tiếp cận (reachability):** mã hoặc dependency bị ảnh hưởng có nằm trên đường thực thi có thể được gọi hay không.
- **Mức phơi lộ (exposure):** thành phần có thể truy cập từ Internet, mạng nội bộ, người dùng đã xác thực hay chỉ trong môi trường build.
- **Tài sản và dữ liệu liên quan:** chức năng, hệ thống hoặc dữ liệu bị tác động có giá trị và độ nhạy cảm ra sao.
- **Độ tin cậy của phát hiện (confidence):** công cụ có bằng chứng cụ thể hay chỉ nhận diện một mẫu mã có vẻ đáng ngờ.
- **Biện pháp kiểm soát hiện có:** xác thực, phân quyền, network policy, sandbox hoặc lớp bảo vệ khác có giảm rủi ro hay không.

CVSS hoặc thang severity của công cụ có thể hỗ trợ phân loại mức độ, nhưng không thay thế đánh giá bối cảnh. Điểm cao cần được xem xét nhanh; mức ưu tiên cuối cùng còn phụ thuộc khả năng tiếp cận, tác động và phạm vi triển khai.

### 5.1. Phân biệt phát hiện, bằng chứng và kết luận

- **Phát hiện (finding):** kết quả mà rule hoặc công cụ đưa ra, ví dụ một tham số được nối trực tiếp vào truy vấn SQL.
- **Bằng chứng (evidence):** dữ liệu hỗ trợ hoặc bác bỏ phát hiện, ví dụ trace từ request đến câu truy vấn, vị trí tham số hóa, test hoặc cấu hình middleware.
- **Kết luận (assessment):** đánh giá của nhóm về tính hợp lệ, mức rủi ro, cách xử lý và người chịu trách nhiệm.

Tách ba phần này giúp tránh coi mọi cảnh báo là lỗ hổng đã được xác nhận. Nó cũng giúp nhóm giải thích tại sao một cảnh báo được sửa, chấp nhận có điều kiện hoặc đóng là false positive.

### 5.2. Ví dụ ưu tiên theo khả năng tiếp cận

Giả sử scanner phát hiện một dependency có advisory mức nghiêm trọng cao. Nhóm cần xác minh package có nằm trong artifact phát hành, phiên bản có thuộc dải bị ảnh hưởng, chức năng dễ bị tấn công có được ứng dụng gọi và endpoint tương ứng có được phơi lộ hay không. Nếu package nằm trên đường xử lý request từ Internet, ưu tiên xử lý thường cao. Nếu package chỉ có trong công cụ test không được triển khai, mức rủi ro sản phẩm có thể thấp hơn, nhưng vẫn cần ghi nhận vì nó có thể ảnh hưởng môi trường build.

Tương tự, một cảnh báo injection trên mã nguồn cần được lần theo từ source đến sink. Nếu dữ liệu đã được ràng buộc bằng truy vấn tham số hóa hoặc được xử lý bằng API an toàn đúng ngữ cảnh, kết quả có thể là false positive. Nếu dữ liệu đến trực tiếp từ request và được ghép vào câu truy vấn, cần ưu tiên sửa và bổ sung test.

## 6. Đặt phạm vi kiểm tra theo từng giai đoạn commit, PR và CI

Mỗi giai đoạn nên chạy nhóm kiểm tra phù hợp với tốc độ phản hồi, phạm vi và môi trường sẵn có.

| Giai đoạn | Phạm vi ưu tiên | Bằng chứng cần trả về |
|---|---|---|
| Khi viết mã | Rule SAST nhanh, kiểm tra secret trong tệp đang sửa, lint bảo mật | Vị trí mã, rule, hướng sửa |
| Trước commit | Quét secret và kiểm tra nhanh trên diff | Tệp/đoạn mã liên quan, loại secret nghi ngờ, cách xác minh |
| Khi mở hoặc cập nhật PR | SAST theo thay đổi và ngữ cảnh gọi; SCA; kiểm tra IaC/config; test bảo mật liên quan | Data flow, dependency path, advisory, cấu hình và trạng thái gate |
| CI trên nhánh chính | Quét nền toàn repository, dependency graph và artifact; test tích hợp bảo mật | Báo cáo theo commit/build, baseline và vấn đề mới |
| Trước phát hành | Quét container/artifact, DAST trên môi trường phù hợp, xác minh SBOM và cấu hình | Artifact ID, môi trường, endpoint đã kiểm tra và kết quả |
| Sau triển khai | Theo dõi log, trace, cảnh báo, advisory mới và sự cố | Thời điểm, phạm vi quan sát, bằng chứng runtime và hành động khắc phục |

Không nhất thiết chạy toàn bộ DAST hoặc fuzzing trong mỗi PR. Nhóm có thể chạy bộ kiểm tra nhỏ, ổn định trên PR và lên lịch kiểm tra sâu hơn trên môi trường thử nghiệm. Tuy nhiên, các lỗ hổng nghiêm trọng hoặc secret có nguy cơ đang hoạt động cần có cơ chế xử lý nhanh, không chờ đến đợt quét định kỳ tiếp theo.

### 6.1. Kiểm tra mã mới và baseline

Với repository có nhiều cảnh báo tồn đọng, cần lưu baseline để phân biệt vấn đề cũ và vấn đề mới. PR nên được đánh giá chặt với những rủi ro mới do thay đổi tạo ra hoặc làm lộ rõ. Quét toàn hệ thống vẫn cần tiếp tục để phát hiện advisory mới, cấu hình thay đổi hoặc vấn đề cũ được xác định lại.

Baseline không phải danh sách miễn trừ vĩnh viễn. Khi một dependency cũ có advisory mới hoặc một đường dữ liệu trước đây chưa được xem là nguy hiểm nay có thể bị khai thác, kết quả cần được đánh giá lại theo bằng chứng hiện tại.

## 7. Rule, quality profile và security quality gate

Rule mô tả điều kiện hoặc mẫu rủi ro cần phát hiện. Quality profile gom nhóm rule phù hợp với ngôn ngữ, framework, loại ứng dụng và mức rủi ro. Security quality gate đưa ra điều kiện để quyết định một thay đổi có thể tiếp tục qua quy trình hay cần được xử lý trước.

Một profile bảo mật có thể chia rule theo nhóm:

- Injection và xử lý dữ liệu không tin cậy.
- Xác thực, phân quyền và quản lý phiên.
- Mật mã và bảo vệ dữ liệu.
- Secret và cấu hình.
- Dependency và chuỗi cung ứng phần mềm.
- Container, IaC và quyền triển khai.
- Ghi log, xử lý lỗi và lộ thông tin.

Một gate cho PR có thể yêu cầu không có secret mới có khả năng đang hoạt động, không có lỗ hổng nghiêm trọng mới đã được xác nhận, các kiểm tra bảo mật bắt buộc phải thành công và mọi ngoại lệ phải có người sở hữu. Điều kiện cụ thể cần dựa trên mức độ rủi ro của hệ thống, khả năng của công cụ và cam kết vận hành.

Gate cần cung cấp lý do thất bại, vị trí hoặc thành phần liên quan, bằng chứng, mức độ tin cậy và hướng xử lý. Nếu chỉ hiển thị trạng thái thất bại mà không giải thích điều kiện nào bị vi phạm, nhóm khó sửa nhanh và có xu hướng bỏ qua kết quả.

### 7.1. Quản lý ngoại lệ

Một số cảnh báo có thể được xác định là false positive hoặc không áp dụng trong bối cảnh cụ thể. Ngoại lệ cần ghi rõ:

- Mã cảnh báo hoặc rule được miễn.
- Tệp, package, môi trường hoặc phạm vi được miễn.
- Bằng chứng và lý do kỹ thuật.
- Người phê duyệt hoặc người chịu trách nhiệm.
- Thời hạn xem xét lại và điều kiện thu hồi ngoại lệ.

Tránh tắt toàn bộ rule chỉ để làm pipeline xanh. Khi mã, dependency hoặc môi trường thay đổi, ngoại lệ cũ có thể không còn đúng. Các vấn đề nghiêm trọng cần quy trình chấp nhận rủi ro có kiểm soát, có người chịu trách nhiệm và có thời hạn.

## 8. Ví dụ: lần theo rủi ro injection từ request đến truy vấn

Giả sử API tìm đơn hàng nhận mã khách hàng từ request. Nếu mã nguồn ghép trực tiếp dữ liệu đầu vào vào câu truy vấn, scanner có thể báo rủi ro injection.

~~~javascript
// Ví dụ không an toàn: dữ liệu đầu vào được ghép vào câu truy vấn.
async function findOrders(db, request) {
  const customerId = request.query.customerId;
  const sql = "SELECT * FROM orders WHERE customer_id = '" + customerId + "'";
  return db.query(sql);
}
~~~

Để đánh giá cảnh báo, nhóm cần thu thập bằng chứng:

1. Xác định request là source và kiểm tra endpoint có thể được gọi bởi ai.
2. Lần theo customerId qua các hàm hoặc lớp trung gian.
3. Xác định câu truy vấn là sink và xem dữ liệu có được ràng buộc đúng cách hay không.
4. Kiểm tra middleware xác thực và phân quyền. Xác thực người dùng không tự động chứng minh người dùng được quyền xem mọi đơn hàng.
5. Viết test với dữ liệu đầu vào bất thường và test quyền truy cập theo customer/tenant.
6. Kiểm tra log hoặc trace trên môi trường test để xác nhận đường thực thi, nếu cần.

Một cách viết an toàn hơn là dùng truy vấn tham số hóa và kiểm tra quyền sở hữu dữ liệu:

~~~javascript
async function findOrders(db, request, currentUser) {
  const customerId = request.query.customerId;

  if (!customerId || customerId !== currentUser.customerId) {
    throw new Error("Forbidden");
  }

  return db.query(
    "SELECT * FROM orders WHERE customer_id = ?",
    [customerId]
  );
}
~~~

Cú pháp placeholder phụ thuộc driver cơ sở dữ liệu; ví dụ trên minh họa nguyên tắc tham số hóa. Trong hệ thống thực tế, kiểm tra quyền cần dựa trên chính sách nghiệp vụ và dữ liệu đáng tin cậy từ ngữ cảnh xác thực, không dựa vào giá trị do client tự khai báo.

Sau khi sửa, test cần xác minh cả hai điều: đầu vào không thể thay đổi cấu trúc truy vấn và người dùng không thể truy cập đơn hàng ngoài phạm vi được phép. SAST có thể xác minh một phần luồng dữ liệu; test API xác minh hành vi; review nghiệp vụ xác nhận chính sách truy cập. Ba nguồn bằng chứng bổ sung cho nhau.

## 9. Quản lý kết quả, độ tin cậy và cảnh báo nhiễu

Một kết quả bảo mật nên có đủ thông tin để người nhận hiểu và xử lý. Tùy loại công cụ, bản ghi finding nên có:

| Trường thông tin | Mục đích |
|---|---|
| Finding ID và rule/advisory ID | Định danh ổn định để theo dõi qua nhiều lần quét |
| Thành phần và phiên bản | Chỉ rõ tệp, package, image, endpoint hoặc cấu hình bị ảnh hưởng |
| Vị trí và đường dẫn bằng chứng | Cho phép người xử lý xác minh nhanh |
| Loại rủi ro và mô tả | Giải thích hành vi có thể gây vấn đề |
| Severity và confidence | Thể hiện mức hậu quả và độ tin cậy của kết quả |
| Reachability và exposure | Cho biết khả năng đi đến đường thực thi và mức phơi lộ |
| Nguồn, phiên bản dữ liệu và thời điểm quét | Hỗ trợ truy xuất nguồn gốc và đánh giá độ mới |
| Hướng khắc phục | Đưa ra bản vá, phiên bản nâng cấp hoặc bước xác minh |
| Trạng thái, người sở hữu và thời hạn | Giúp quản lý công việc và ngoại lệ |

Khi xử lý một cảnh báo:

1. Đọc mô tả rule và bằng chứng gốc.
2. Xác định thành phần có thuộc artifact hoặc môi trường liên quan không.
3. Tái hiện hoặc lần theo đường dữ liệu nếu kết quả chưa rõ.
4. Đánh giá severity, reachability, exposure và tác động nghiệp vụ.
5. Sửa nguyên nhân hoặc ghi nhận ngoại lệ có thời hạn.
6. Chạy lại đúng phép kiểm tra và lưu bằng chứng xác minh.

False positive cần được ghi nhận cùng lý do cụ thể. Nếu công cụ thường xuyên báo sai một framework nội bộ, nhóm có thể bổ sung model, cấu hình hoặc điều chỉnh rule. Nếu cảnh báo bị bỏ qua do thông tin thiếu, cần cải thiện cách xuất kết quả và phân công xử lý thay vì chỉ giảm độ nghiêm trọng.

Không nên coi việc đóng cảnh báo là bằng chứng hệ thống đã an toàn. Một finding có thể được đóng vì đã sửa, không áp dụng, trùng lặp hoặc chấp nhận rủi ro; mỗi trạng thái có ý nghĩa khác nhau và cần lưu lại.

## 10. Những giới hạn cần công khai khi diễn giải kết quả

- **Không có cảnh báo không đồng nghĩa không có lỗ hổng.** Công cụ chỉ tìm được những mẫu và đường đi mà nó hiểu.
- **Quét mã không chứng minh cấu hình production an toàn.** Cần đối chiếu cấu hình và môi trường thực tế.
- **Có dependency dễ bị ảnh hưởng không tự động chứng minh có thể khai thác.** Cần xem phiên bản, cách sử dụng, reachability và điều kiện khai thác.
- **Một test bảo mật thành công chỉ chứng minh kịch bản đã kiểm tra.** Những đường đi chưa chạy vẫn cần được đánh giá.
- **Severity không thể thay thế bối cảnh.** Khả năng tiếp cận, tài sản và tác động nghiệp vụ có thể làm thay đổi thứ tự ưu tiên.
- **Bằng chứng runtime có thể không đầy đủ.** Sampling, thời gian lưu giữ và giới hạn quyền quan sát có thể che khuất sự kiện.
- **Ngoại lệ có thể lỗi thời.** Cần xem xét lại khi mã, dependency, kiến trúc hoặc môi trường thay đổi.

Báo cáo nên nêu rõ phạm vi quét, commit hoặc artifact được kiểm tra, công cụ và phiên bản dữ liệu, môi trường, các khu vực chưa được bao phủ và những giới hạn đã biết. Điều này giúp người đọc hiểu đúng ý nghĩa của trạng thái đạt hoặc không đạt.

## 11. Checklist xác định và vận hành phạm vi phân tích bảo mật

- [ ] Đã xác định tài sản, luồng dữ liệu, ranh giới tin cậy và bề mặt tấn công chính.
- [ ] Phạm vi bao gồm mã ứng dụng và các thành phần có liên quan như dependency, secret, cấu hình, pipeline, container hoặc IaC theo kiến trúc thực tế.
- [ ] Có phân biệt phạm vi thay đổi với quét nền toàn hệ thống.
- [ ] SAST được cấu hình theo ngôn ngữ, framework và các API nội bộ quan trọng.
- [ ] SCA kiểm tra dependency trực tiếp, gián tiếp và artifact phát hành.
- [ ] Secret scanning kiểm tra diff và có quy trình xử lý credential đã lộ.
- [ ] Cấu hình, IaC, container và pipeline được kiểm tra khi nằm trong phạm vi triển khai.
- [ ] DAST, fuzzing hoặc kiểm thử chuyên biệt được dùng cho những rủi ro cần quan sát hành vi chạy.
- [ ] Có nguồn bằng chứng bổ sung từ test, API schema, threat model, advisory và dữ liệu runtime phù hợp.
- [ ] Mỗi finding có vị trí, nguồn, bằng chứng, severity, confidence và hướng khắc phục.
- [ ] Ưu tiên xử lý dựa trên tác động, khả năng khai thác, reachability và exposure.
- [ ] False positive và ngoại lệ có lý do, người chịu trách nhiệm và thời hạn xem xét.
- [ ] Quality gate kiểm soát vấn đề mới theo chính sách đã thống nhất.
- [ ] Báo cáo nêu commit/artifact, thời điểm quét, phạm vi và giới hạn bao phủ.
- [ ] Lỗ hổng mới được công bố và tín hiệu từ production được đưa trở lại vòng kiểm tra.

Phân tích bảo mật có giá trị khi nhóm hiểu rõ nó đang kiểm tra thành phần nào, tìm loại rủi ro gì và dựa trên bằng chứng nào để đưa ra kết luận. SAST, SCA, secret scanning, DAST, kiểm tra cấu hình và review thủ công bổ sung cho nhau; diff, dependency graph, SBOM, test, threat model, advisory và dữ liệu runtime giúp xác minh cảnh báo trong bối cảnh thực tế. Khi phạm vi được xác định rõ và kết quả được tích hợp vào commit, PR, CI cùng quy trình phát hành, nhóm có thể ưu tiên rủi ro mới, giảm cảnh báo nhiễu và cải thiện bảo mật dựa trên bằng chứng.

