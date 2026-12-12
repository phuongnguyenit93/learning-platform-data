# Cập nhật danh sách theo thay đổi nghiệp vụ

## Mục tiêu

Allowlist và blocklist là các chính sách quyết định dữ liệu hoặc hành động nào được chấp nhận, bị từ chối hay cần xem xét thêm. Chúng thường xuất hiện trong kiểm tra giá trị đầu vào, loại tệp, tên miền được phép, trường API, định dạng nội dung, quyền sử dụng chức năng, địa chỉ mạng và quy tắc phát hiện hành vi đáng ngờ.

Các danh sách này hiếm khi bất biến. Nghiệp vụ có thể thêm trạng thái đơn hàng, mở rộng loại tệp hỗ trợ, tích hợp đối tác mới, thay đổi miền gửi webhook, ngừng một phương thức thanh toán hoặc điều chỉnh quy trình xử lý dữ liệu. Nếu danh sách không được cập nhật đồng bộ với yêu cầu đã phê duyệt, ứng dụng có thể từ chối hoạt động hợp lệ, cho phép một luồng không còn an toàn hoặc tạo ra hành vi khác nhau giữa các dịch vụ.

Bài học này trình bày cách quản lý thay đổi danh sách trong toàn bộ vòng đời: tiếp nhận yêu cầu, đánh giá rủi ro, xác định phạm vi, kiểm thử, phê duyệt, triển khai, quan sát và thu hồi. Nội dung tập trung vào bảo mật input/output của ứng dụng, trong đó allowlist là kiểm soát chủ động để xác định điều gì được chấp nhận; blocklist là tín hiệu bổ sung để nhận diện những giá trị hoặc tác nhân đã biết cần chặn.

Sau bài học, người học có thể:

1. Xác định khi nào một thay đổi nghiệp vụ cần cập nhật allowlist hoặc blocklist.
2. Đánh giá tác động bảo mật và tương thích trước khi thay đổi chính sách.
3. Thiết kế quy trình có chủ sở hữu, phê duyệt, phiên bản, thời hạn và khả năng kiểm toán.
4. Triển khai thay đổi an toàn trên nhiều dịch vụ, môi trường và phiên bản client.
5. Kiểm thử cả trường hợp được phép, bị từ chối, ngoại lệ và lỗi cấu hình.
6. Theo dõi hiệu quả, xử lý danh sách lỗi thời và khôi phục khi cập nhật gây sự cố.

## 1. Vai trò của allowlist và blocklist trong nghiệp vụ

### 1.1. Allowlist xác định rõ điều gì được phép

Allowlist là tập hợp giá trị, loại dữ liệu, hành động hoặc đối tượng đã được xem xét và chấp thuận. Ứng dụng chỉ chấp nhận phần nằm trong phạm vi được định nghĩa. Cách tiếp cận này phù hợp với những miền có tập lựa chọn hữu hạn hoặc có thể mô tả bằng quy tắc rõ ràng.

Ví dụ:

- Trạng thái đơn hàng chỉ nhận các giá trị đã định nghĩa trong quy trình nghiệp vụ.
- API chỉ cho phép những trường mà endpoint được phép cập nhật.
- Tệp tải lên chỉ nhận các định dạng thực sự cần thiết cho chức năng.
- Dịch vụ webhook chỉ gửi đến các host đã được xác minh.
- Trường sort chỉ cho phép một số tên cột đã định nghĩa, thay vì nhận tên cột tùy ý.
- HTML giàu định dạng chỉ giữ lại các thẻ, thuộc tính và giao thức liên kết đã được phê duyệt.

Allowlist phải phản ánh hợp đồng nghiệp vụ và ranh giới bảo mật. Ví dụ, khi thêm trạng thái đơn hàng mới, nhóm cần xác định trạng thái đó có được phép gửi từ client hay chỉ được tạo bởi backend; có được chuyển trực tiếp từ trạng thái hiện tại hay không; vai trò nào có thể thực hiện chuyển đổi; và những hệ thống nào cần hiểu giá trị mới.

Một giá trị xuất hiện trong danh sách được phép không tự động chứng minh mọi request chứa giá trị đó đều hợp lệ. Ứng dụng vẫn phải kiểm tra kiểu, định dạng, quyền truy cập, quan hệ giữa các trường và quy tắc nghiệp vụ. Cho phép một trạng thái không đồng nghĩa cho phép mọi người dùng đặt trạng thái đó.

### 1.2. Blocklist bổ sung tín hiệu về những gì đã biết là không được phép

Blocklist là tập hợp các giá trị hoặc đối tượng đã biết cần bị từ chối, cách ly hoặc đưa vào quy trình xem xét. Ví dụ:

- Một token đã bị thu hồi hoặc bị xác định là bị lộ.
- Một host đã được xác nhận là không được phép nhận dữ liệu.
- Một mẫu tệp hoặc định danh nội dung đã được xác định là độc hại.
- Một tài khoản, địa chỉ mạng hoặc nguồn gửi đã bị khóa theo quy trình ứng phó.
- Một phiên bản giao thức hoặc thuật toán đã bị loại bỏ do không còn đáp ứng chính sách.

Blocklist hữu ích khi tổ chức có thông tin cụ thể về một giá trị nguy hiểm, nhưng nó không thể liệt kê mọi đầu vào xấu có thể xuất hiện. Kẻ tấn công có thể thay đổi cách viết, mã hóa, cấu trúc hoặc nguồn gửi. Vì vậy, không dùng blocklist làm biện pháp duy nhất để xác thực cú pháp hoặc ngăn injection.

Ví dụ, chặn một số chuỗi thường thấy trong tấn công SQL không làm cho việc nối chuỗi SQL trở nên an toàn. Cần dùng truy vấn tham số hóa. Tương tự, chặn vài tên tệp có phần mở rộng đáng ngờ không thay thế kiểm tra nội dung, giới hạn tài nguyên và cách ly tệp.

### 1.3. Phân biệt chính sách chấp nhận với phát hiện mối đe dọa

| Câu hỏi | Allowlist | Blocklist |
|---|---|---|
| Mục tiêu | Xác định tập giá trị hoặc hành động được phép | Nhận diện giá trị hoặc đối tượng đã biết cần chặn |
| Cách ra quyết định | Không nằm trong phạm vi được phép thì từ chối hoặc yêu cầu xử lý rõ ràng | Khớp mục bị chặn thì từ chối, cách ly hoặc điều tra |
| Điểm mạnh | Hành vi rõ ràng, phù hợp với hợp đồng hữu hạn | Phản ứng nhanh với chỉ báo cụ thể đã xác minh |
| Giới hạn | Cần cập nhật khi nghiệp vụ thay đổi; có thể gây gián đoạn nếu danh sách cũ | Không bao phủ biến thể chưa biết và có thể tạo false positive |
| Kiểm soát đi kèm | Validation, authorization, kiểm tra ngữ cảnh và tương thích | Phân tích hành vi, rate limit, kiểm tra nội dung và phản ứng sự cố |

Trong nhiều hệ thống, hai loại danh sách được dùng cùng nhau. Một request cần nằm trong allowlist của chức năng, đồng thời không được khớp blocklist đang có hiệu lực. Chính sách phải quy định rõ cách xử lý khi một giá trị vừa được cho phép bởi một quy tắc ngoại lệ vừa bị blocklist chặn. Với kiểm soát bảo mật, mặc định từ chối khi có xung đột thường an toàn hơn; ngoại lệ cần được phê duyệt riêng, giới hạn phạm vi và có thời hạn.

## 2. Vì sao thay đổi nghiệp vụ làm thay đổi danh sách bảo mật?

Danh sách thường được tạo từ yêu cầu nghiệp vụ tại một thời điểm. Khi sản phẩm phát triển, hợp đồng dữ liệu và luồng xử lý thay đổi theo. Nếu chính sách không được cập nhật cùng lúc, hai nhóm lỗi có thể xuất hiện:

- **Từ chối sai:** dữ liệu hợp lệ theo yêu cầu mới bị chặn vì danh sách vẫn phản ánh quy tắc cũ.
- **Cho phép quá mức:** nhóm thêm một giá trị hoặc ngoại lệ quá rộng để giải quyết sự cố vận hành, vô tình mở ra đường xử lý không được đánh giá.

Một số thay đổi thường gặp:

| Thay đổi nghiệp vụ | Danh sách hoặc quy tắc có thể cần cập nhật | Câu hỏi bảo mật |
|---|---|---|
| Thêm trạng thái hoặc loại giao dịch | Enum trạng thái, chuyển đổi hợp lệ, trường API | Ai được tạo trạng thái? Có bỏ qua bước phê duyệt không? |
| Tích hợp đối tác mới | Host, callback URL, chứng thư hoặc loại sự kiện | Danh tính đối tác được xác minh thế nào? Có cho phép host con không? |
| Mở rộng định dạng tệp | MIME, phần mở rộng, chữ ký định dạng, parser | Parser có an toàn và có giới hạn tài nguyên không? |
| Thêm trường vào API | Allowlist trường được đọc hoặc cập nhật | Trường có nhạy cảm hoặc có thể sửa quyền không? |
| Thay đổi quy trình hỗ trợ | Vai trò, hành động được phép, loại dữ liệu hiển thị | Quyền mới có vượt quá nhiệm vụ cần thiết không? |
| Mở rộng khu vực hoạt động | Mã quốc gia, tiền tệ, ngôn ngữ, định dạng địa chỉ | Quy tắc xác thực và xử lý dữ liệu có phù hợp từng khu vực không? |
| Ngừng một tính năng | Danh sách giá trị, endpoint, client và tích hợp cũ | Có dữ liệu đang tồn tại hoặc client chưa nâng cấp không? |
| Phát hiện chỉ báo độc hại | Blocklist token, host, file hash hoặc actor | Chỉ báo có đủ tin cậy, còn hiệu lực và có nguy cơ chặn nhầm không? |

Thay đổi nghiệp vụ cần được xem như thay đổi hợp đồng dữ liệu. Không nên sửa danh sách chỉ vì một request bị từ chối hoặc một khách hàng yêu cầu thêm giá trị. Trước hết phải xác minh request có đúng theo nghiệp vụ đã được phê duyệt, có tới đúng endpoint, có đúng vai trò và có sử dụng phiên bản hợp đồng được hỗ trợ hay không.

## 3. Quy trình quản lý một thay đổi danh sách

Một quy trình đáng tin cậy có thể chia thành các bước sau.

### 3.1. Tiếp nhận yêu cầu và xác định lý do

Mỗi yêu cầu thay đổi cần ghi rõ:

- Nguồn yêu cầu và người chịu trách nhiệm nghiệp vụ.
- Mục đích kinh doanh và tình huống sử dụng mới.
- Giá trị, loại dữ liệu, hành động hoặc đối tượng cần thêm, sửa hoặc loại bỏ.
- Thành phần và môi trường bị ảnh hưởng.
- Thời điểm cần có hiệu lực và thời hạn nếu đây là ngoại lệ tạm thời.
- Bằng chứng cho thấy thay đổi là cần thiết.

Phân biệt yêu cầu chính thức với đề xuất hoặc phản ánh vận hành. Ví dụ, log cho thấy nhiều request gửi một trạng thái mới chưa được hỗ trợ. Điều đó là tín hiệu cần điều tra, nhưng chưa đủ để tự động thêm trạng thái vào allowlist. Nhóm nghiệp vụ phải xác nhận trạng thái mới có thật sự thuộc quy trình hay request đến từ client cũ, lỗi tích hợp hoặc hành vi bất thường.

### 3.2. Xác định phạm vi ảnh hưởng

Tìm tất cả nơi dùng danh sách hoặc hợp đồng liên quan:

- Frontend, ứng dụng di động và SDK.
- API gateway, backend, worker và tác vụ định kỳ.
- Schema database, event schema, message queue và cache.
- Hệ thống đối tác, webhook, export, import và báo cáo.
- Bộ kiểm tra đầu vào, template đầu ra, sanitizer và parser.
- Log, metric, alert, dashboard và công cụ hỗ trợ.

Cùng một danh sách có thể được sao chép ở nhiều nơi. Nếu backend cho phép một trạng thái mới nhưng frontend không hiển thị được, người dùng có thể gặp lỗi. Nếu frontend hiển thị giá trị mới nhưng backend chưa chấp nhận, request sẽ thất bại. Nếu một worker hoặc consumer chưa hiểu giá trị mới, thông điệp có thể bị loại bỏ hoặc xử lý sai.

Lập bản đồ các producer và consumer của dữ liệu giúp tránh cập nhật thiếu một thành phần. Cần ghi phiên bản hợp đồng đang dùng, khả năng tương thích ngược và thứ tự triển khai.

### 3.3. Đánh giá tác động bảo mật

Với mỗi giá trị mới hoặc ngoại lệ, hãy hỏi:

1. Giá trị có thể được kiểm soát bởi người dùng hoặc hệ thống bên ngoài không?
2. Nó có đi vào một parser, interpreter hoặc điểm xuất dữ liệu không?
3. Có thể làm thay đổi quyền, trạng thái giao dịch, tenant hoặc tài nguyên được truy cập không?
4. Có tạo thêm loại tệp, giao thức, host hoặc hành động có rủi ro không?
5. Giá trị có cần chuẩn hóa trước khi so sánh không?
6. Có thể bị giả mạo, viết khác dạng hoặc mã hóa theo nhiều cách không?
7. Nếu bị lạm dụng, impact, exploitability và khả năng phát hiện thay đổi ra sao?
8. Có thể giới hạn phạm vi, thời hạn hoặc quyền của thay đổi không?

Ví dụ, thêm một hostname cho webhook không chỉ là thêm một chuỗi vào danh sách. Cần xác minh quyền sở hữu hoặc mối quan hệ với đối tác, dùng URL parser chuẩn, quy định scheme và cổng được phép, xác thực đích sau khi phân giải DNS theo mô hình chống SSRF của hệ thống, kiểm tra chuyển hướng và giới hạn mạng đích. Nếu chỉ cho phép hostname bằng phép so khớp chuỗi đơn giản, một biến thể hoặc tên miền có cấu trúc đánh lừa có thể vượt qua ý định chính sách.

### 3.4. Thiết kế thay đổi nhỏ nhất đáp ứng yêu cầu

Ưu tiên thêm đúng giá trị hoặc phạm vi cần thiết. Tránh mở rộng wildcard, dải mạng, loại MIME tổng quát, quyền toàn cục hoặc mẫu regex quá rộng chỉ để một trường hợp hoạt động.

Ví dụ:

- Nếu cần thêm một host đối tác, thêm đúng hostname đã xác minh thay vì cho phép mọi subdomain.
- Nếu cần thêm một định dạng tài liệu, thêm đúng định dạng, parser, MIME và chữ ký nội dung được hỗ trợ thay vì cho phép mọi tệp nén.
- Nếu cần thêm trường API, chỉ thêm trường cụ thể vào endpoint cần thiết thay vì cho phép bind toàn bộ object.
- Nếu cần một vai trò mới, xác định các hành động cụ thể của vai trò thay vì kế thừa toàn bộ quyền quản trị.

Mỗi phần tử trong danh sách nên có ý nghĩa rõ ràng. Nếu cần regex hoặc wildcard, tài liệu hóa cú pháp, phạm vi khớp, ví dụ khớp và không khớp, cùng kiểm thử biên. Không dùng regex như một parser cho HTML, URL hoặc cấu trúc dữ liệu phức tạp.

## 4. Quy tắc thiết kế để danh sách không làm suy yếu kiểm soát

### 4.1. Chuẩn hóa trước khi so sánh khi miền dữ liệu yêu cầu

Một giá trị có thể có nhiều biểu diễn: chữ hoa và chữ thường, Unicode, percent-encoding, dấu phân cách, tên miền quốc tế hóa hoặc đường dẫn tương đối. Nếu một thành phần kiểm tra dạng này nhưng thành phần khác sử dụng dạng khác, chính sách có thể bị vượt qua hoặc từ chối sai.

Quy trình nên:

1. Parse bằng parser đúng với định dạng.
2. Canonicalize theo quy tắc của miền dữ liệu.
3. Validate cấu trúc và miền giá trị.
4. So sánh với allowlist hoặc blocklist trên dạng chuẩn.
5. Truyền dạng đã phân tích hoặc giá trị kiểu mạnh tới thành phần tiếp theo.

Không giải mã lặp lại tùy tiện. Không chuẩn hóa dữ liệu nhạy cảm như mật khẩu, token hoặc chữ ký mật mã nếu hợp đồng không quy định. Với tên miền, URL và đường dẫn, dùng thư viện chuẩn và kiểm tra đúng thành phần cần so sánh; không dựa vào tiền tố chuỗi đơn giản.

### 4.2. Phân biệt dữ liệu với cú pháp

Danh sách chỉ quyết định một giá trị có được chấp nhận theo chính sách hay không. Nó không thay thế API an toàn tại điểm sử dụng:

- SQL phải dùng truy vấn tham số hóa; tên bảng hoặc cột động phải được ánh xạ từ allowlist định danh.
- Shell phải dùng executable cố định và mảng đối số; tránh ghép chuỗi lệnh.
- HTML phải encode theo ngữ cảnh hoặc sanitization khi cho phép rich text.
- JavaScript không nên nội suy dữ liệu vào mã thực thi.
- URL cần encode từng thành phần và kiểm tra scheme, host, cổng, địa chỉ đích theo yêu cầu.
- JSON phải được serialize bằng thư viện chuẩn.
- Log cần cấu trúc, giới hạn độ dài và loại bỏ bí mật.

Ví dụ, một allowlist tên cột sort có thể bảo đảm chỉ các cột được định nghĩa mới được chọn. Tuy nhiên, giá trị tìm kiếm vẫn phải được truyền bằng tham số truy vấn. Việc tên cột hợp lệ không làm cho mọi giá trị tìm kiếm an toàn.

### 4.3. Xác định chính sách mặc định và xung đột

Mỗi danh sách cần có hành vi rõ khi:

- Giá trị không nằm trong allowlist.
- Giá trị khớp blocklist.
- Dịch vụ không tải được cấu hình.
- Danh sách hết hạn hoặc không xác minh được phiên bản.
- Hai nguồn chính sách đưa ra kết quả khác nhau.
- Client cũ gửi giá trị đã ngừng hỗ trợ.

Với hành động nhạy cảm, mặc định nên từ chối khi không thể xác minh chính sách. Tuy nhiên, lỗi tải cấu hình có thể cần cơ chế vận hành an toàn: dùng phiên bản cuối cùng đã được xác minh, chuyển chức năng sang chế độ chỉ đọc hoặc tạm ngừng riêng chức năng bị ảnh hưởng. Không tự động cho phép mọi giá trị để khôi phục khả năng hoạt động.

Quy tắc ưu tiên phải được tài liệu hóa. Một quy ước thường dùng là blocklist có hiệu lực từ chối ngay cả khi giá trị có vẻ phù hợp với allowlist; ngoại lệ được quản lý bằng một quy trình riêng, không xóa dấu vết blocklist. Điều này giúp tránh việc một mục allowlist rộng vô tình vô hiệu hóa quyết định chặn bảo mật.

### 4.4. Không để danh sách trở thành nguồn quyền lực không kiểm soát

Thay đổi danh sách có thể làm tăng quyền hoặc mở rộng bề mặt tấn công. Do đó:

- Chỉ nhóm hoặc vai trò được ủy quyền mới được sửa danh sách.
- Quyền sửa danh sách phải tách khỏi quyền sử dụng chức năng khi phù hợp.
- Cần review độc lập với thay đổi ảnh hưởng tới quyền, dữ liệu nhạy cảm hoặc truy cập mạng.
- Lưu lịch sử người thay đổi, người phê duyệt, thời điểm, lý do và nội dung thay đổi.
- Bảo vệ cấu hình khỏi sửa đổi trái phép và xác minh tính toàn vẹn khi phân phối.
- Không cho phép client gửi danh sách chính sách của chính nó hoặc tự khai báo một giá trị là đã được tin cậy.

## 5. Quản lý vòng đời phần tử trong danh sách

Mỗi mục nên có metadata đủ để biết nó tồn tại vì lý do gì và khi nào cần xem xét lại.

| Thuộc tính | Ý nghĩa |
|---|---|
| Giá trị chuẩn | Giá trị hoặc mẫu được so sánh sau khi parse/canonicalize |
| Loại danh sách | Allowlist, blocklist hoặc ngoại lệ có kiểm soát |
| Phạm vi | Endpoint, tenant, môi trường, chức năng hoặc loại dữ liệu áp dụng |
| Lý do | Nhu cầu nghiệp vụ hoặc căn cứ bảo mật |
| Nguồn | Yêu cầu, hợp đồng đối tác, kết quả điều tra hoặc nguồn threat intelligence |
| Chủ sở hữu | Nhóm chịu trách nhiệm về tính đúng đắn |
| Người phê duyệt | Người có thẩm quyền chấp thuận thay đổi |
| Ngày hiệu lực | Thời điểm bắt đầu áp dụng |
| Ngày hết hạn/xem xét | Thời điểm cần gia hạn hoặc xác nhận lại |
| Phiên bản | Phiên bản chính sách hoặc mã thay đổi |
| Trạng thái | Đề xuất, thử nghiệm, đang hiệu lực, tạm dừng, hết hạn hoặc thu hồi |

Không phải mọi allowlist đều cần từng mục có ngày hết hạn. Nhưng các ngoại lệ, host đối tác tạm thời, tài khoản dịch vụ thử nghiệm và blocklist dựa trên chỉ báo có thể thay đổi theo thời gian cần có thời hạn hoặc lịch rà soát. Một mục không có chủ sở hữu và lý do rõ ràng sẽ khó được đánh giá khi nghiệp vụ hoặc mối đe dọa thay đổi.

Blocklist có thể chứa chỉ báo đã hết hiệu lực. Ví dụ, một token bị lộ có thể đã được thu hồi; một host có thể đã được khắc phục; một địa chỉ mạng có thể được dùng chung bởi nhiều khách hàng hợp lệ. Việc xóa hoặc giảm mức chặn phải dựa trên bằng chứng, được ghi nhận và có kiểm soát. Không xóa mục chỉ vì nó tạo ra false positive mà chưa xác minh nguyên nhân.

## 6. Phê duyệt và kiểm soát thay đổi

Một thay đổi nên đi qua quy trình phù hợp với mức rủi ro. Thay đổi thêm một giá trị enum ít nhạy cảm có thể cần review thông thường; thay đổi host được phép nhận dữ liệu, loại tệp hoặc quyền quản trị cần đánh giá bảo mật kỹ hơn.

### 6.1. Phân loại thay đổi

Có thể chia thành ba nhóm:

| Nhóm | Ví dụ | Kiểm soát phù hợp |
|---|---|---|
| Thay đổi nghiệp vụ thông thường | Thêm trạng thái hiển thị, mã khu vực hoặc trường không nhạy cảm | Chủ sở hữu nghiệp vụ xác nhận, review kỹ thuật, kiểm thử tương thích |
| Thay đổi có ảnh hưởng bảo mật | Thêm loại tệp, host, trường nhạy cảm hoặc quyền mới | Review bảo mật, kiểm thử chuyên biệt, phê duyệt có thẩm quyền |
| Thay đổi khẩn cấp | Chặn token bị lộ, host độc hại hoặc mẫu tấn công đang diễn ra | Quy trình ứng phó nhanh, người phê duyệt trực, ghi lại lý do và review hậu kiểm |

Quy trình khẩn cấp cần rút ngắn thời gian ra quyết định nhưng vẫn giữ được dấu vết. Ghi rõ ai yêu cầu, ai thực hiện, phạm vi chặn, bằng chứng, thời điểm và điều kiện gỡ bỏ. Sau khi sự cố được kiểm soát, thực hiện review hậu kiểm để xác nhận danh sách không còn chặn nhầm hoặc giữ ngoại lệ không cần thiết.

### 6.2. Tách vai trò và trách nhiệm

Các trách nhiệm nên được xác định:

- **Chủ sở hữu nghiệp vụ:** xác nhận nhu cầu, phạm vi và hành vi mong muốn.
- **Chủ sở hữu kỹ thuật:** xác định nơi áp dụng, khả năng tương thích và cách triển khai.
- **Người review bảo mật:** đánh giá đường tấn công, quyền, dữ liệu và rủi ro mới.
- **Người phê duyệt:** chấp nhận thay đổi theo ngưỡng rủi ro và chính sách tổ chức.
- **Vận hành/SRE:** xác nhận triển khai, giám sát, rollback và xử lý cảnh báo.

Trong nhóm nhỏ, một người có thể đảm nhiệm nhiều vai trò, nhưng thay đổi có rủi ro cao nên có review độc lập. Người sửa danh sách không nên tự phê duyệt ngoại lệ có thể mở rộng quyền của chính mình.

## 7. Kiểm thử trước khi triển khai

Mỗi thay đổi cần có bộ kiểm thử phản ánh hợp đồng mới và các ranh giới bảo mật.

### 7.1. Kiểm thử hành vi đúng

- Giá trị mới hợp lệ được chấp nhận tại đúng endpoint và vai trò.
- Giá trị cũ vẫn hoạt động nếu còn trong thời gian tương thích.
- Giá trị không được yêu cầu vẫn bị từ chối.
- Trường không được phép, kiểu sai và cấu trúc quá lớn vẫn bị từ chối.
- Chuyển đổi trạng thái tuân thủ quy tắc nghiệp vụ.
- Các dịch vụ producer và consumer xử lý cùng phiên bản hợp đồng.

### 7.2. Kiểm thử biên và biến thể

Tùy loại dữ liệu, thử:

- Chữ hoa/thường, khoảng trắng đầu cuối và Unicode.
- Giá trị percent-encoded hoặc nhiều dạng biểu diễn của URL.
- Tên miền gần giống, subdomain, dấu chấm cuối, cổng và chuyển hướng.
- Phần mở rộng, MIME và chữ ký tệp không khớp.
- Mẫu regex sát biên, chuỗi quá dài và đầu vào có cấu trúc lồng sâu.
- Giá trị trùng lặp, giá trị rỗng, null và trường không khai báo.
- Một giá trị vừa khớp blocklist vừa có quy tắc allowlist hoặc ngoại lệ.

Không dùng dữ liệu thử nghiệm gây hại trong môi trường không được phép. Mục tiêu là xác nhận quyết định chính sách và đường xử lý, không thực hiện hành vi phá hoại.

### 7.3. Kiểm thử tương thích và hồi quy

Khi thay đổi danh sách, cần kiểm tra:

- Client phiên bản cũ có còn gửi giá trị đang được hỗ trợ không?
- Backend cũ có nhận được thông điệp mới không?
- Worker có xử lý được giá trị mới sau khi queue đã chứa thông điệp cũ không?
- Cache có giữ bản chính sách cũ sau khi phát hành không?
- Import/export có làm mất hoặc biến đổi giá trị không?
- Dashboard, báo cáo và log có hiểu được giá trị mới không?
- Quy tắc validation có khác nhau giữa frontend, gateway và backend không?

Nếu có nhiều phiên bản chạy song song, triển khai theo thứ tự tương thích. Thường nên làm cho consumer hiểu giá trị mới trước, sau đó mới cho producer phát ra giá trị đó. Với việc loại bỏ giá trị cũ, ngừng phát sinh trước, quan sát lượng sử dụng, rồi mới ngừng chấp nhận sau khi các consumer và client đã được chuyển đổi.

## 8. Triển khai an toàn trên nhiều thành phần

### 8.1. Dùng nguồn chính sách có phiên bản

Danh sách nên có một nguồn chuẩn được kiểm soát phiên bản, chẳng hạn cấu hình trong repository, policy service hoặc kho cấu hình có audit. Tránh duy trì nhiều bản sao thủ công mà không biết bản nào là chính thức.

Mỗi bản phát hành chính sách cần:

- Mã phiên bản hoặc định danh thay đổi.
- Người tạo, người review và người phê duyệt.
- Thời điểm áp dụng và phạm vi môi trường.
- Nội dung thay đổi hoặc tham chiếu tới bản diff.
- Kết quả kiểm thử và kế hoạch rollback.

Nếu danh sách được lưu trong database hoặc policy service, cần bảo vệ quyền ghi, xác minh nguồn cập nhật và ghi audit event. Nếu cấu hình được đóng gói cùng ứng dụng, cần đảm bảo quy trình phát hành có thể truy nguyên commit và artifact.

### 8.2. Triển khai theo giai đoạn

Một trình tự có thể áp dụng:

1. Triển khai parser và consumer có khả năng hiểu cả giá trị cũ và mới.
2. Phát hành chính sách mới ở môi trường kiểm thử.
3. Chạy kiểm thử tự động và kiểm tra thủ công các luồng trọng yếu.
4. Triển khai tới một nhóm nhỏ hoặc một phần lưu lượng nếu kiến trúc hỗ trợ.
5. Quan sát tỷ lệ chấp nhận, từ chối, lỗi và cảnh báo.
6. Mở rộng phạm vi khi không có dấu hiệu bất thường.
7. Cập nhật tài liệu và thông báo cho các nhóm tích hợp liên quan.

Với thay đổi chặn khẩn cấp, có thể cần áp dụng nhanh hơn trên toàn bộ hệ thống. Khi đó, cần xác nhận cấu hình đã tới các node, cache và worker quan trọng; theo dõi tác động ngay sau khi áp dụng; và chuẩn bị phương án xử lý nếu một thành phần chưa nhận chính sách mới.

### 8.3. Đồng bộ cache và dịch vụ phân tán

Một danh sách mới có thể chưa có hiệu lực ở mọi nơi cùng thời điểm. Các vấn đề thường gặp:

- API gateway dùng bản mới nhưng worker dùng bản cũ.
- Một node đã tải policy mới trong khi node khác vẫn giữ cache cũ.
- Cache key không chứa phiên bản policy nên dữ liệu quyết định cũ tiếp tục được dùng.
- Dịch vụ khởi động lại nhưng không tải được cấu hình mới.
- Event được phát ra theo hợp đồng mới nhưng consumer chưa nâng cấp.

Giải pháp cần dựa vào kiến trúc: gắn version vào policy, truyền version trong log hoặc metadata, dùng cơ chế invalidation, xác nhận trạng thái phân phối và đặt giới hạn tuổi cho cache. Với hành động nhạy cảm, cần biết rõ phiên bản chính sách đang được áp dụng tại điểm quyết định.

Không coi việc triển khai artifact thành công là bằng chứng toàn bộ hệ thống đã áp dụng chính sách. Hãy xác minh trạng thái thực tế của các thành phần quan trọng.

## 9. Quan sát sau thay đổi và phát hiện tác động ngoài dự kiến

Sau khi phát hành, theo dõi các chỉ số theo endpoint, chức năng, phiên bản client, tenant và phiên bản policy khi phù hợp:

- Số lượng request bị từ chối vì giá trị không nằm trong allowlist.
- Số lượng sự kiện khớp blocklist và tỷ lệ được xác nhận là đúng.
- Tỷ lệ lỗi nghiệp vụ, lỗi validation và lỗi xử lý phía sau.
- Số lần dùng ngoại lệ và các ngoại lệ sắp hết hạn.
- Chênh lệch quyết định giữa các dịch vụ hoặc phiên bản.
- Số tệp bị cách ly, parser timeout hoặc loại nội dung không khớp.
- Tỷ lệ webhook thất bại, redirect bị chặn hoặc host không được phép.
- Thời gian từ khi policy được phát hành đến khi mọi thành phần xác nhận đã áp dụng.

Log cần có đủ thông tin để điều tra nhưng không nên chứa toàn bộ dữ liệu đầu vào, token, cookie hoặc nội dung tệp. Dùng mã lý do từ chối, ID tương quan, actor/resource ID đã được kiểm soát và policy version. Che hoặc loại bỏ dữ liệu nhạy cảm trước khi ghi.

Phân biệt các loại từ chối:

- **Từ chối đúng:** request không hợp lệ hoặc không được phép theo chính sách.
- **Từ chối do chính sách lỗi thời:** nghiệp vụ đã thay đổi nhưng danh sách chưa được cập nhật.
- **Từ chối do triển khai không đồng bộ:** một thành phần chưa nhận phiên bản mới.
- **Từ chối do dữ liệu sai:** producer gửi giá trị ngoài hợp đồng.
- **Từ chối do tấn công hoặc lạm dụng:** có dấu hiệu cố tình thử giá trị bất thường.

Việc phân loại giúp nhóm tránh phản ứng bằng cách nới lỏng allowlist mỗi khi tỷ lệ từ chối tăng. Trước khi thêm giá trị, cần xác minh nguyên nhân và chủ sở hữu nghiệp vụ.

## 10. Thu hồi, hết hạn và rollback

Danh sách cũng cần quy trình loại bỏ phần tử. Mục cũ có thể tạo ra quyền hoặc đường xử lý không còn cần thiết.

### 10.1. Loại bỏ giá trị hợp lệ đã ngừng hỗ trợ

Không nên xóa một giá trị ngay khi quyết định nghiệp vụ được đưa ra nếu client hoặc dữ liệu tồn tại vẫn còn dùng nó. Một quy trình an toàn gồm:

1. Đánh dấu giá trị là deprecated và công bố thời điểm ngừng hỗ trợ.
2. Ngừng tạo mới giá trị ở producer.
3. Đo lượng sử dụng và xác định client, tenant hoặc consumer còn phụ thuộc.
4. Chuyển đổi dữ liệu và cập nhật tích hợp.
5. Từ chối giá trị cũ ở môi trường thử nghiệm hoặc nhóm nhỏ.
6. Loại bỏ khỏi allowlist khi đã đáp ứng điều kiện ngừng hỗ trợ.
7. Theo dõi lỗi sau khi loại bỏ và lưu quyết định để kiểm toán.

Nếu giá trị cũ có nguy cơ bảo mật đang hoạt động, có thể phải chặn ngay. Cần cân nhắc biện pháp giảm tác động, thông báo và quy trình khắc phục cho client bị ảnh hưởng.

### 10.2. Hết hạn ngoại lệ và mục blocklist

Ngoại lệ nên tự hết hạn hoặc chuyển sang trạng thái cần review. Không để một mục tạm thời trở thành vĩnh viễn chỉ vì không ai nhớ nó tồn tại.

Với blocklist, khi một chỉ báo không còn đáng tin cậy hoặc đã hết hiệu lực, hãy xác minh nguồn và ngữ cảnh trước khi gỡ. Nếu mục bị gỡ do false positive, ghi rõ bằng chứng và phạm vi điều chỉnh. Có thể giữ lịch sử bất biến để biết vì sao quyết định trước đây được đưa ra.

### 10.3. Kế hoạch rollback

Trước triển khai, xác định:

- Phiên bản chính sách trước đó và cách khôi phục.
- Ai có quyền kích hoạt rollback.
- Chỉ số hoặc sự kiện nào kích hoạt rollback.
- Thành phần nào cần reload hoặc invalidate cache.
- Cách xử lý dữ liệu đã được tạo theo giá trị mới.
- Cách ngăn producer tiếp tục phát ra giá trị không còn được consumer hỗ trợ.

Rollback chính sách không phải lúc nào cũng an toàn. Nếu bản mới chặn một token đã bị lộ, quay lại bản cũ có thể mở lại truy cập nguy hiểm. Với thay đổi khẩn cấp, rollback cần có đánh giá rủi ro và có thể phải dùng một bản sửa tiếp theo thay vì khôi phục nguyên trạng.

## 11. Ví dụ thực tế: thêm định dạng tệp cho quy trình nghiệp vụ

Giả sử nhóm sản phẩm muốn cho phép người dùng tải lên một định dạng tài liệu mới để phục vụ quy trình xét duyệt.

### 11.1. Yêu cầu và đánh giá

Nhóm nghiệp vụ xác nhận định dạng mới cần thiết, đối tượng người dùng được phép tải lên và mục đích sử dụng. Nhóm kỹ thuật xác định endpoint, storage, worker phân tích, công cụ xem trước và các hệ thống export có liên quan.

Đánh giá bảo mật cần trả lời:

- Parser có được duy trì và có bản vá bảo mật không?
- Định dạng có thể chứa macro, script, liên kết hoặc nội dung nhúng không?
- Có giới hạn kích thước, số trang, thời gian và bộ nhớ không?
- Tệp có được phân tích trong sandbox hoặc vùng cách ly không?
- Nội dung có được phục vụ trực tiếp trong trình duyệt không?
- Tên tệp và metadata có được encode khi hiển thị không?
- Người dùng có quyền tải lên và tải xuống tài liệu của đúng đối tượng không?

### 11.2. Thay đổi danh sách

Không chỉ thêm phần mở rộng vào một mảng. Cần cập nhật hợp đồng upload ở backend, parser, MIME dự kiến, chữ ký định dạng nếu có thể xác minh, cấu hình quét, quy tắc phục vụ và giao diện hiển thị. Chỉ cho phép các định dạng thực sự cần; không cho phép một nhóm MIME tổng quát nếu parser không hỗ trợ tất cả thành viên.

### 11.3. Kiểm thử và phát hành

Kiểm thử tệp đúng định dạng, tệp sai chữ ký, MIME giả, tệp quá lớn, tệp lỗi cấu trúc, nội dung nhúng không được phép và tình huống parser timeout. Kiểm tra quyền truy cập theo người dùng và tenant. Triển khai parser và worker có khả năng nhận định dạng mới trước khi mở chức năng tải lên cho người dùng. Sau phát hành, theo dõi số tệp được chấp nhận, bị cách ly, lỗi phân tích và tài nguyên tiêu thụ.

Nếu parser gặp lỗi nghiêm trọng, có thể tạm ngừng riêng định dạng mới và giữ các định dạng cũ hoạt động. Không mở rộng allowlist để bỏ qua lỗi parser.

## 12. Ví dụ thực tế: thêm host đối tác vào allowlist webhook

Một đối tác mới cần nhận thông báo trạng thái đơn hàng. Nhóm tích hợp đề nghị thêm host của đối tác vào danh sách đích gửi webhook.

Quy trình cần:

1. Xác minh yêu cầu và danh tính đối tác qua kênh được tổ chức chấp thuận.
2. Ghi đúng hostname và phạm vi môi trường; không cho phép toàn bộ miền hoặc wildcard nếu không cần.
3. Parse URL bằng thư viện chuẩn và quy định scheme, cổng, đường dẫn hoặc phương thức được phép.
4. Kiểm tra đích mạng theo chính sách chống SSRF, bao gồm địa chỉ private, loopback, link-local, DNS resolution và chuyển hướng.
5. Xác thực webhook, ký payload hoặc dùng cơ chế xác thực phù hợp; không dựa vào việc host nằm trong allowlist để chứng minh người nhận là đối tác hợp lệ.
6. Kiểm thử host hợp lệ, host gần giống, subdomain ngoài phạm vi, redirect và thay đổi DNS.
7. Triển khai ở môi trường thử nghiệm, xác nhận log và metric, rồi mới mở production.
8. Gắn chủ sở hữu, lý do, ngày review và quy trình gỡ khi hợp đồng đối tác kết thúc.

Nếu đối tác đổi host, cập nhật theo quy trình chuyển tiếp: xác minh host mới, triển khai trước khi chuyển lưu lượng, xác nhận hoạt động rồi mới gỡ host cũ. Trong giai đoạn chuyển đổi, giới hạn thời gian và phạm vi để tránh duy trì hai đích không cần thiết.

## 13. Sai lầm thường gặp

- **Thêm giá trị ngay khi thấy request bị từ chối:** có thể biến request lỗi hoặc độc hại thành hành vi được phép. Xác minh yêu cầu và nguồn gửi trước.
- **Mở wildcard cho nhanh:** một ngoại lệ rộng có thể cho phép nhiều host, loại tệp hoặc hành động ngoài nhu cầu.
- **Dùng blocklist thay validation:** không thể liệt kê mọi biến thể đầu vào xấu; hãy xác định hợp đồng hợp lệ.
- **Chỉ sửa danh sách ở frontend:** client có thể bị sửa hoặc bỏ qua; quyết định bảo mật phải được thực thi phía máy chủ.
- **Cập nhật một dịch vụ duy nhất:** gateway, backend, worker và consumer có thể áp dụng chính sách khác nhau.
- **Không có version và audit:** khó xác định ai thay đổi, bản nào đang có hiệu lực và vì sao request bị chặn.
- **Giữ ngoại lệ vô thời hạn:** ngoại lệ cũ có thể mở rộng quyền mà không còn lý do.
- **Xóa blocklist theo cảm tính:** có thể gỡ chặn một chỉ báo vẫn còn nguy hiểm.
- **Dùng chuỗi thô để so sánh:** canonicalization khác nhau giữa các thành phần có thể tạo bypass hoặc false positive.
- **Coi triển khai thành công là đã áp dụng toàn hệ thống:** cache và node có thể còn dùng bản cũ.
- **Không kiểm thử tương thích ngược:** client cũ hoặc dữ liệu đang tồn tại có thể bị từ chối đột ngột.
- **Rollback mà không đánh giá bảo mật:** khôi phục bản cũ có thể làm mất một biện pháp chặn khẩn cấp.
- **Ghi toàn bộ request để điều tra:** có thể làm lộ token, cookie, dữ liệu cá nhân hoặc nội dung tệp.

## 14. Checklist trước và sau khi cập nhật

### Trước thay đổi

- [ ] Yêu cầu nghiệp vụ có chủ sở hữu và lý do rõ ràng.
- [ ] Giá trị cần thêm, sửa hoặc xóa đã được xác định chính xác.
- [ ] Phạm vi endpoint, client, service, worker, queue và đối tác đã được lập bản đồ.
- [ ] Tác động đến quyền, dữ liệu, parser và điểm xuất đã được đánh giá.
- [ ] Canonicalization và quy tắc so sánh đã được xác định.
- [ ] Mức thay đổi đã được phân loại và phê duyệt đúng thẩm quyền.
- [ ] Có kiểm thử dương, âm, biên, bảo mật và tương thích.
- [ ] Có version, audit trail, kế hoạch rollout và rollback.

### Sau thay đổi

- [ ] Các thành phần quan trọng xác nhận đã tải đúng policy version.
- [ ] Giá trị hợp lệ mới hoạt động đúng phạm vi.
- [ ] Giá trị ngoài phạm vi vẫn bị từ chối.
- [ ] Không có khác biệt bất thường giữa frontend, gateway, backend và worker.
- [ ] Tỷ lệ từ chối, lỗi nghiệp vụ và cảnh báo được theo dõi.
- [ ] Log không chứa bí mật hoặc payload nhạy cảm không cần thiết.
- [ ] Ngoại lệ có chủ sở hữu và ngày hết hạn hoặc lịch review.
- [ ] Tài liệu tích hợp và hướng dẫn hỗ trợ đã được cập nhật.
- [ ] Có quyết định xử lý nếu phát sinh false positive hoặc tác động ngoài dự kiến.

## 15. Nguyên tắc vận hành lâu dài

Allowlist và blocklist là một phần của hợp đồng bảo mật đang vận hành, không phải cấu hình được tạo một lần rồi bỏ quên. Mỗi thay đổi nghiệp vụ cần được dịch thành thay đổi chính sách có phạm vi, bằng chứng, người chịu trách nhiệm và kiểm thử. Danh sách phải nhất quán giữa các producer, consumer và điểm sử dụng; được chuẩn hóa đúng miền dữ liệu; có phiên bản và lịch sử; đồng thời có cơ chế triển khai, quan sát, hết hạn và khôi phục.

Allowlist xác định tập hành vi được chấp nhận. Blocklist bổ sung khả năng chặn những giá trị hoặc đối tượng đã biết là nguy hiểm. Cả hai chỉ phát huy tác dụng khi đi cùng validation, authorization, API an toàn, output encoding theo ngữ cảnh, kiểm soát tài nguyên và giám sát. Khi nghiệp vụ thay đổi, hãy cập nhật chính sách một cách có kiểm soát để ứng dụng vừa hỗ trợ đúng quy trình mới vừa giữ nguyên ranh giới bảo mật cần thiết.
