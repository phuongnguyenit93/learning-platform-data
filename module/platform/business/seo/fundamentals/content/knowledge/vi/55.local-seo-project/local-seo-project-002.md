# Nghiệm thu dự án SEO địa phương bằng bảng kiểm hồ sơ, trang địa điểm và thông tin doanh nghiệp

Một dự án SEO địa phương có thể hoàn thành nhiều đầu việc nhưng vẫn chưa sẵn sàng bàn giao: hồ sơ doanh nghiệp chưa xác minh, giờ hoạt động sai, số điện thoại không thống nhất, trang địa điểm dùng nội dung chung cho nhiều chi nhánh hoặc dữ liệu schema không khớp thông tin hiển thị. Nếu chỉ nghiệm thu bằng danh sách task đã đóng hoặc thứ hạng vài từ khóa, đội ngũ có thể bỏ sót những lỗi ảnh hưởng trực tiếp đến khả năng tìm thấy doanh nghiệp và liên hệ với địa điểm.

Nghiệm thu SEO địa phương cần kiểm tra đồng thời ba lớp: hồ sơ doanh nghiệp trên nền tảng tìm kiếm và bản đồ; trang địa điểm trên website; dữ liệu doanh nghiệp được công bố trên website và các nguồn bên ngoài. Ba lớp này phải phản ánh cùng một thực thể, cùng thông tin vận hành và cùng thị trường. Kết quả cần được chứng minh bằng URL, ảnh chụp, trạng thái xác minh, dữ liệu crawl và hồ sơ kiểm thử.

Bài học này hướng dẫn nghiệm thu dự án SEO địa phương bằng bảng kiểm có thể áp dụng cho một địa điểm hoặc hệ thống nhiều chi nhánh. Nội dung gồm xác định phạm vi, kiểm tra tính đủ điều kiện của hồ sơ, chuẩn hóa NAP, nghiệm thu trang địa điểm, structured data, citations, reviews, local links, tracking, phân loại lỗi, lấy bằng chứng và ký duyệt. Mục tiêu là bảo đảm các hạng mục đã triển khai đúng, thông tin đáng tin cậy và đội ngũ vận hành có thể duy trì sau khi dự án kết thúc.

## 1. Xác định phạm vi và tiêu chí nghiệm thu

Trước khi kiểm tra, cần thống nhất dự án bao gồm địa điểm nào, thị trường nào, nền tảng nào và kết quả bàn giao cần đạt. Một doanh nghiệp có một cửa hàng, một doanh nghiệp có nhiều chi nhánh và một doanh nghiệp cung cấp dịch vụ tại nhà có điều kiện SEO địa phương khác nhau.

### Xác định phạm vi địa điểm

Lập danh sách chuẩn cho từng địa điểm:

| Trường | Mục đích |
|---|---|
| Location ID | Định danh ổn định của địa điểm |
| Tên doanh nghiệp/chi nhánh | Tên được sử dụng thực tế |
| Địa chỉ | Địa chỉ phục vụ khách hàng hoặc địa chỉ được phép công bố |
| Phone | Số điện thoại chính của địa điểm |
| Primary category | Loại hình kinh doanh chính |
| Website URL | Trang đích tương ứng |
| Business profile URL/ID | Hồ sơ doanh nghiệp trên nền tảng bản đồ/tìm kiếm |
| Market/locale | Thị trường và ngôn ngữ |
| Business model | Có địa điểm tiếp khách, service-area hoặc hybrid |
| Owner | Người chịu trách nhiệm dữ liệu |
| Status | Active, temporarily closed, permanently closed, pending |

Không dùng tên chi nhánh hoặc địa chỉ lấy từ một bảng cũ làm nguồn chuẩn nếu chưa xác nhận với chủ sở hữu vận hành. Cần chỉ định nguồn dữ liệu có thẩm quyền và người phê duyệt thay đổi.

### Chốt tiêu chí đầu ra

Có thể chia yêu cầu nghiệm thu thành:

- Hồ sơ doanh nghiệp: tạo đúng, xác minh đúng, thông tin chính xác và tuân thủ chính sách nền tảng.
- Website: có trang địa điểm phù hợp, truy cập được, có nội dung hữu ích và tín hiệu SEO nhất quán.
- Dữ liệu doanh nghiệp: NAP, giờ hoạt động, danh mục, URL, schema và thông tin liên hệ khớp nhau.
- Khả năng khám phá: sitemap, internal links, indexability và khả năng crawl đúng.
- Uy tín địa phương: citations, reviews và liên kết địa phương có chất lượng.
- Đo lường: có baseline, tracking và báo cáo theo địa điểm.
- Vận hành: có owner, quy trình cập nhật và xử lý thay đổi.

Mỗi tiêu chí cần có trạng thái, bằng chứng và người xác nhận. Không đánh dấu PASS chỉ vì task được ghi là hoàn thành trong công cụ quản lý dự án.

### Xác định tiêu chí bắt buộc và tiêu chí cải tiến

Tách các điều kiện chặn bàn giao khỏi các cải tiến có thể tiếp tục sau launch.

Ví dụ điều kiện bắt buộc:
- Địa điểm tồn tại và đang hoạt động đúng trạng thái.
- Thông tin địa chỉ, số điện thoại và giờ hoạt động quan trọng đã được xác minh.
- Hồ sơ không vi phạm chính sách nền tảng.
- Trang đích chính trả trạng thái HTTP mong đợi và có thông tin chính xác.
- Không có lỗi nghiêm trọng về quyền truy cập, dữ liệu cá nhân hoặc nội dung gây hiểu nhầm.
- Owner vận hành đã nhận quyền và hướng dẫn cần thiết.

Cải tiến như bổ sung ảnh, mở rộng FAQ hoặc xây dựng thêm liên kết địa phương có thể được đưa vào backlog nếu không phải yêu cầu bắt buộc của hợp đồng. Ngưỡng phải được thống nhất trước khi đánh giá để tránh thay đổi tiêu chuẩn vào cuối dự án.

## 2. Thiết lập nguồn dữ liệu chuẩn cho doanh nghiệp

NAP là Name, Address, Phone: tên, địa chỉ và số điện thoại. Đây là nhóm dữ liệu nhận diện quan trọng nhưng không phải toàn bộ hồ sơ địa phương. Cần quản lý thêm giờ hoạt động, URL, danh mục, phạm vi phục vụ, tọa độ và trạng thái địa điểm.

### Tạo location master

Một bảng location master có thể gồm:

| Nhóm | Trường dữ liệu |
|---|---|
| Identity | Location ID, tên pháp lý, tên thương mại, tên hiển thị |
| Contact | Địa chỉ, số điện thoại, email nếu công khai |
| Operations | Giờ hoạt động, giờ đặc biệt, trạng thái tạm đóng |
| Classification | Primary category, secondary categories, dịch vụ |
| Geography | Tọa độ, khu vực phục vụ, vùng hành chính |
| Digital | Website URL, appointment URL, profile ID |
| Governance | Data owner, verified_at, source, approval status |
| Change history | Giá trị cũ/mới, thời điểm, người phê duyệt |

Location ID nên ổn định ngay cả khi tên hiển thị, địa chỉ hoặc URL thay đổi. Không dùng địa chỉ làm khóa duy nhất vì doanh nghiệp có thể chuyển địa điểm hoặc có nhiều đơn vị trong cùng tòa nhà.

### Chỉ định nguồn có thẩm quyền

Mỗi trường cần có nguồn chuẩn:
- Tên và trạng thái hoạt động: hồ sơ pháp lý hoặc hệ thống vận hành được doanh nghiệp phê duyệt.
- Địa chỉ và tọa độ: xác nhận từ người quản lý địa điểm và dữ liệu địa chỉ đáng tin cậy.
- Số điện thoại: số khách hàng thực sự có thể gọi.
- Giờ hoạt động: lịch vận hành hiện tại, bao gồm giờ đặc biệt.
- Dịch vụ và danh mục: dịch vụ thực tế được cung cấp tại địa điểm.
- Website URL: trang đích đã được kiểm tra và phê duyệt.

Nếu website, CRM và hồ sơ bản đồ có giá trị khác nhau, không chọn một giá trị theo cảm tính. Ghi nhận xung đột, yêu cầu owner xác nhận rồi cập nhật các kênh liên quan.

### Kiểm soát định dạng mà không làm sai dữ liệu

Có thể chuẩn hóa khoảng trắng, dấu câu, cách viết số điện thoại và quy tắc viết địa chỉ. Tuy nhiên, chuẩn hóa không có nghĩa là làm mọi nơi giống hệt từng ký tự nếu nền tảng hiển thị hoặc quy ước địa phương khác nhau.

Ví dụ, số điện thoại có thể được lưu ở dạng quốc tế trong hệ thống chuẩn nhưng hiển thị theo định dạng quen thuộc của thị trường. Địa chỉ có thể được viết tắt hợp lệ trên một nền tảng nhưng vẫn phải nhận diện đúng cùng địa điểm.

Điều quan trọng là các biến thể vẫn mô tả cùng một thực thể và không tạo nhầm lẫn cho khách hàng.

## 3. Kiểm tra tính đủ điều kiện và chất lượng hồ sơ doanh nghiệp

Hồ sơ doanh nghiệp trên nền tảng bản đồ/tìm kiếm phải đại diện cho một doanh nghiệp có thật và đáp ứng quy định của nền tảng. Không phải mọi địa chỉ văn phòng, mailbox hoặc khu vực phục vụ đều có thể được hiển thị như một storefront.

### Xác định mô hình hoạt động

Trước khi tạo hoặc nghiệm thu hồ sơ, xác định:

- Storefront: khách hàng có thể đến địa điểm trong giờ hoạt động đã công bố.
- Service-area business: doanh nghiệp đến phục vụ khách tại địa điểm của khách hàng và không tiếp khách tại địa chỉ đăng ký.
- Hybrid: vừa tiếp khách tại địa điểm vừa cung cấp dịch vụ bên ngoài.

Với doanh nghiệp hoạt động tại nhà hoặc không tiếp khách tại địa chỉ, phải áp dụng đúng cách khai báo và hiển thị địa chỉ theo chính sách nền tảng. Không công khai địa chỉ riêng tư chỉ để tăng tín hiệu địa phương.

### Kiểm tra hồ sơ hiện có trước khi tạo mới

- Tìm hồ sơ theo tên, địa chỉ và số điện thoại.
- Xác định có hồ sơ trùng hay hồ sơ cũ không.
- Kiểm tra ai đang sở hữu và quản lý quyền truy cập.
- Kiểm tra trạng thái xác minh.
- Xác định địa điểm có đang tạm đóng hoặc đã đóng vĩnh viễn không.
- Xác nhận hồ sơ thuộc đúng doanh nghiệp và đúng chi nhánh.

Không tạo hồ sơ mới để thay thế hồ sơ cũ chỉ vì mất quyền truy cập. Cần dùng quy trình yêu cầu quyền sở hữu hoặc xử lý trùng lặp của nền tảng.

### Kiểm tra tên doanh nghiệp

Tên trên hồ sơ nên phản ánh tên doanh nghiệp được sử dụng thực tế ngoài đời. Không thêm chuỗi từ khóa, khu vực, dịch vụ hoặc thông điệp quảng cáo vào tên nếu đó không phải tên thật được sử dụng nhất quán.

Ví dụ, nếu tên thực tế là “An Bình Dental”, không tự đổi thành “An Bình Dental – Nha khoa tốt nhất Quận 1” chỉ để nhắm từ khóa. Cách làm này có thể vi phạm chính sách và khiến hồ sơ bị chỉnh sửa hoặc hạn chế.

### Kiểm tra danh mục

- Primary category mô tả đúng hoạt động chính của địa điểm.
- Secondary categories chỉ được thêm khi địa điểm thực sự cung cấp dịch vụ tương ứng.
- Danh mục phù hợp giữa các chi nhánh nhưng không bắt buộc giống nhau nếu dịch vụ khác.
- Không thêm category chỉ vì có lượng tìm kiếm cao.
- Kiểm tra lại khi doanh nghiệp thay đổi dịch vụ hoặc mô hình.

Danh mục là một tín hiệu quan trọng giúp nền tảng hiểu doanh nghiệp. Chọn đúng hoạt động thực tế quan trọng hơn việc cố gắng đưa mọi từ khóa vào hồ sơ.

### Kiểm tra giờ hoạt động và trạng thái

- Giờ hoạt động thường lệ đúng với vận hành.
- Giờ đặc biệt cho ngày lễ hoặc thay đổi tạm thời được cập nhật.
- Trạng thái tạm đóng và đóng vĩnh viễn được dùng đúng.
- Giờ của từng chi nhánh không bị sao chép máy móc.
- Có owner nhận thông báo khi lịch vận hành thay đổi.

Thông tin sai về giờ mở cửa có thể khiến khách hàng đến nơi nhưng không được phục vụ. Đây là lỗi trải nghiệm cần ưu tiên xử lý.

## 4. Nghiệm thu quyền sở hữu, xác minh và bảo mật hồ sơ

Hồ sơ chỉ có thể vận hành bền vững khi doanh nghiệp kiểm soát được quyền sở hữu và quy trình truy cập.

### Kiểm tra trạng thái xác minh

- Hồ sơ đã hoàn thành phương thức xác minh được nền tảng chấp nhận.
- Trạng thái xác minh được kiểm tra trực tiếp trong tài khoản quản lý.
- Không dùng ảnh chụp màn hình cũ làm bằng chứng duy nhất.
- Các yêu cầu bổ sung từ nền tảng đã được xử lý hoặc ghi rõ đang chờ.
- Không tuyên bố hồ sơ đã hoạt động đầy đủ khi còn bị hạn chế.

Phương thức xác minh có thể thay đổi theo nền tảng, ngành nghề và địa điểm. Làm theo hướng dẫn hiện hành trong tài khoản, không hứa trước một phương thức hoặc thời gian xác minh cố định.

### Kiểm tra quyền truy cập

- Doanh nghiệp hoặc chủ sở hữu thực tế giữ quyền sở hữu chính.
- Đơn vị SEO được cấp quyền phù hợp với phạm vi công việc.
- Không chia sẻ mật khẩu chung.
- Người đã rời dự án được thu hồi quyền.
- Có ít nhất một người dự phòng được doanh nghiệp chỉ định.
- Có quy trình khôi phục quyền truy cập.

Không yêu cầu khách hàng gửi mật khẩu hoặc mã xác minh một lần qua tài liệu dự án. Bàn giao quyền bằng cơ chế mời người dùng của nền tảng.

### Bằng chứng nghiệm thu

Lưu:
- Profile ID hoặc URL hồ sơ.
- Tên tài khoản sở hữu theo quyền được phép ghi nhận.
- Trạng thái xác minh.
- Ngày kiểm tra.
- Ảnh chụp các trường quan trọng.
- Link đến ticket xử lý nếu còn yêu cầu.
- Người xác nhận từ phía doanh nghiệp.

Không lưu dữ liệu xác thực, mã OTP hoặc thông tin nhạy cảm trong checklist.

## 5. Nghiệm thu NAP và tính nhất quán trên các kênh

NAP phải phản ánh cùng doanh nghiệp và cùng địa điểm. Tuy nhiên, kiểm tra consistency không chỉ là tìm chuỗi ký tự giống nhau; cần xác định các listing có thực sự trỏ đến đúng thực thể hay không.

### Các trường cần đối chiếu

- Tên doanh nghiệp.
- Địa chỉ đầy đủ.
- Số điện thoại.
- Website URL.
- Giờ hoạt động.
- Danh mục hoặc ngành nghề.
- Trạng thái hoạt động.
- Tọa độ hoặc vị trí bản đồ khi có.

### Nguồn cần kiểm tra

Tùy thị trường và ngành, có thể kiểm tra:
- Hồ sơ doanh nghiệp trên nền tảng bản đồ/tìm kiếm.
- Website chính thức.
- Trang liên hệ và trang địa điểm.
- Danh bạ doanh nghiệp có uy tín.
- Hiệp hội ngành nghề hoặc tổ chức địa phương.
- Trang mạng xã hội chính thức.
- Nền tảng đặt lịch hoặc directory chuyên ngành.

Không phải listing nào cũng có giá trị như nhau. Ưu tiên nguồn đáng tin, có khả năng kiểm soát và được khách hàng sử dụng.

### Phân loại sai lệch

| Loại sai lệch | Ví dụ | Cách xử lý |
|---|---|---|
| Critical identity mismatch | Listing trỏ sang doanh nghiệp khác | Yêu cầu sửa hoặc gỡ theo quy trình nguồn |
| Address mismatch | Sai số nhà hoặc sai chi nhánh | Xác minh với location owner rồi cập nhật |
| Phone mismatch | Số không hoạt động hoặc thuộc địa điểm khác | Kiểm tra số chính và routing |
| Name variation | Khác dấu câu hoặc cách viết tắt hợp lệ | Đánh giá có gây nhầm lẫn không |
| Stale hours | Giờ cũ hoặc thiếu giờ lễ | Cập nhật từ lịch vận hành |
| Wrong URL | Link về homepage hoặc trang chi nhánh khác | Thay bằng URL đúng |
| Duplicate listing | Một địa điểm có nhiều hồ sơ | Xác minh và xử lý duplicate theo chính sách |

### Kiểm tra listing theo địa điểm

Mỗi listing cần được gắn với Location ID. Với doanh nghiệp nhiều chi nhánh, không được chỉ kiểm tra một mẫu đại diện rồi mặc định tất cả đúng. Có thể dùng kiểm tra tự động để phát hiện khác biệt, sau đó xác minh thủ công các sai lệch quan trọng.

### Không tạo citation giả

Không tạo listing ở hàng loạt directory chất lượng thấp chỉ để tăng số lượng citations. Không dùng địa chỉ không có thật, số điện thoại chuyển tiếp gây nhầm lẫn hoặc tên nhồi từ khóa. Ưu tiên các nguồn có liên quan đến ngành và khu vực, đồng thời đảm bảo doanh nghiệp có quyền cập nhật.

## 6. Nghiệm thu trang địa điểm trên website

Trang địa điểm là điểm đến quan trọng để khách hàng tìm thông tin chi tiết, gọi điện, chỉ đường hoặc đặt lịch. Trang cần có nội dung và thông tin riêng cho từng địa điểm.

### Cấu trúc trang địa điểm

Một trang có thể bao gồm:
- Tên địa điểm và mô tả dịch vụ.
- Địa chỉ và hướng dẫn đến nơi.
- Số điện thoại có thể nhấn để gọi.
- Giờ hoạt động và giờ đặc biệt.
- Dịch vụ thực sự được cung cấp tại địa điểm.
- Hình ảnh thật của cơ sở hoặc đội ngũ.
- Bản đồ hoặc liên kết chỉ đường.
- Thông tin đặt lịch hoặc hành động tiếp theo.
- Khu vực phục vụ nếu phù hợp.
- FAQ theo nhu cầu địa phương.
- Liên kết đến trang chính và các nội dung liên quan.

Không bắt buộc mọi trang phải có mọi thành phần. Chỉ đưa thông tin có ích và có thể xác minh.

### Nội dung phải riêng và hữu ích

Trang địa điểm không nên chỉ thay tên thành phố trong cùng một đoạn mô tả. Nội dung có thể khác nhau theo:
- Dịch vụ thực tế tại chi nhánh.
- Nhân sự hoặc chuyên môn được cung cấp.
- Hướng dẫn di chuyển và bãi đỗ xe.
- Khu vực phục vụ.
- Tiện ích và khả năng tiếp cận.
- Cách đặt lịch hoặc quy trình phục vụ.
- Câu hỏi thường gặp tại địa điểm.

Không bịa nhận định như “tốt nhất khu vực” hoặc tạo review giả. Nếu một địa điểm không có đủ nội dung riêng để tạo trang hữu ích, cân nhắc trình bày trong trang danh sách địa điểm thay vì tạo landing page mỏng.

### Title, H1 và metadata

- Title mô tả doanh nghiệp/dịch vụ và địa điểm một cách tự nhiên.
- H1 xác định rõ chi nhánh hoặc khu vực.
- Meta description phản ánh thông tin thật và lợi ích cụ thể.
- URL ngắn, ổn định và dễ hiểu.
- Không nhồi nhiều biến thể từ khóa địa danh.
- Không dùng cùng một title/H1 cho tất cả chi nhánh nếu làm người dùng khó phân biệt.

### Kiểm tra khả năng truy cập và indexability

- URL trả HTTP 200 khi địa điểm đang hoạt động và trang cần phục vụ.
- Không bị robots.txt chặn ngoài ý muốn.
- Không có noindex không chủ đích.
- Canonical trỏ đến URL chuẩn của trang.
- Trang có thể được tìm thấy qua internal links.
- Có trong sitemap nếu đủ điều kiện theo chính sách website.
- Không có redirect chain hoặc link nội bộ trỏ đến URL cũ.
- Nội dung chính hiển thị ổn định trên thiết bị di động.

Không mặc định mọi trang khu vực hoặc trang địa điểm đều phải index. Quyết định cần dựa trên giá trị độc lập, tính chính xác và nhu cầu tìm kiếm.

## 7. Kiểm tra dữ liệu cấu trúc LocalBusiness

Structured data giúp mô tả doanh nghiệp và địa điểm bằng định dạng có cấu trúc. Nó phải phản ánh dữ liệu người dùng nhìn thấy và không được dùng để khai báo thông tin không có thật.

### Chọn loại schema phù hợp

Tùy thực tế, có thể dùng:
- LocalBusiness hoặc subtype phù hợp với loại hình kinh doanh.
- Organization cho thực thể tổ chức.
- PostalAddress cho địa chỉ.
- GeoCoordinates cho tọa độ.
- OpeningHoursSpecification cho giờ hoạt động.
- Offer hoặc Service nếu nội dung và dữ liệu đáp ứng yêu cầu phù hợp.

Không cần gắn tất cả loại schema vào mọi trang. Chọn type và thuộc tính theo nội dung thực tế và hướng dẫn hiện hành.

### Các thuộc tính thường cần kiểm tra

| Thuộc tính | Nguồn dữ liệu | Điều kiện |
|---|---|---|
| name | Location master | Tên thật của địa điểm |
| address | Location master | Địa chỉ đúng và được phép công bố |
| telephone | Location master | Số khách hàng có thể liên hệ |
| url | Trang địa điểm | URL chuẩn, hoạt động |
| image | Media library | Ảnh thật, truy cập được |
| openingHoursSpecification | Lịch vận hành | Khớp giờ hiển thị |
| geo | Tọa độ đã xác minh | Đúng địa điểm |
| priceRange | Thông tin công khai | Chỉ khai báo khi có căn cứ |
| sameAs | Hồ sơ chính thức | Chỉ liên kết đến profile đúng thực thể |

### Ví dụ JSON-LD minh họa

~~~html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Dentist",
  "@id": "https://www.example.com/locations/district-1/#business",
  "name": "An Binh Dental",
  "url": "https://www.example.com/locations/district-1/",
  "telephone": "+842812345678",
  "address": {
    "@type": "PostalAddress",
    "streetAddress": "123 Example Street",
    "addressLocality": "Ho Chi Minh City",
    "addressRegion": "Ho Chi Minh City",
    "postalCode": "700000",
    "addressCountry": "VN"
  },
  "geo": {
    "@type": "GeoCoordinates",
    "latitude": 10.775,
    "longitude": 106.701
  },
  "openingHoursSpecification": [
    {
      "@type": "OpeningHoursSpecification",
      "dayOfWeek": [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday"
      ],
      "opens": "08:00",
      "closes": "18:00"
    }
  ]
}
</script>
~~~

Ví dụ chỉ minh họa cấu trúc. Dữ liệu thực tế phải được thay bằng thông tin đã xác minh; không sao chép địa chỉ, tọa độ, giờ hoặc số điện thoại minh họa vào production.

### Kiểm tra chất lượng schema

- JSON-LD parse được.
- Type phù hợp loại hình kinh doanh.
- Tên, địa chỉ, số điện thoại và giờ khớp nội dung hiển thị.
- URL và @id nhất quán.
- Tọa độ không bị đảo latitude/longitude.
- Không xuất trường rỗng hoặc dữ liệu giả.
- Không khai báo nhiều địa điểm trong một trang đơn lẻ nếu không mô tả đúng nội dung.
- Không dùng review/rating tổng hợp không hợp lệ.
- Không đưa địa chỉ riêng tư vào schema khi mô hình doanh nghiệp yêu cầu ẩn địa chỉ.

Kiểm tra cú pháp bằng validator phù hợp và crawl lại trang production. Markup hợp lệ không bảo đảm hiển thị rich result hoặc tăng thứ hạng địa phương.

## 8. Nghiệm thu reviews và quy trình phản hồi

Đánh giá của khách hàng có thể ảnh hưởng đến niềm tin và quyết định lựa chọn. Quy trình review cần tạo điều kiện cho phản hồi chân thực và xử lý khiếu nại có trách nhiệm.

### Kiểm tra hồ sơ review

- Review thuộc đúng địa điểm.
- Không có review giả do nhân viên hoặc nhà cung cấp tạo.
- Không mua review hoặc dùng phần thưởng để đổi lấy đánh giá tích cực.
- Không yêu cầu chỉ khách hàng hài lòng mới để lại review.
- Không gộp review của các chi nhánh gây nhầm lẫn.
- Có người chịu trách nhiệm theo dõi và phản hồi.

### Quy trình xin đánh giá

Có thể mời khách hàng thật chia sẻ trải nghiệm sau khi sử dụng dịch vụ, với lời mời trung lập và không gây áp lực. Không:
- Chỉ gửi lời mời cho khách hàng có phản hồi tốt.
- Tặng quà, giảm giá hoặc lợi ích để đổi lấy review nếu nền tảng cấm.
- Yêu cầu khách viết nội dung theo kịch bản.
- Tạo đánh giá từ tài khoản giả.
- Dùng review của một địa điểm để đại diện cho địa điểm khác.

### Quy trình phản hồi

- Xác nhận đã nhận phản hồi.
- Không công khai thông tin cá nhân hoặc chi tiết giao dịch.
- Không tranh cãi hoặc tiết lộ dữ liệu khách hàng.
- Chuyển vấn đề cần xác minh sang kênh hỗ trợ phù hợp.
- Ghi nhận loại vấn đề và thời gian xử lý.
- Theo dõi phản hồi đến khi có kết quả.

Không hứa rằng mọi review tiêu cực sẽ được xóa. Chỉ báo cáo vi phạm đến nền tảng khi có căn cứ theo chính sách.

## 9. Nghiệm thu citations và sự hiện diện địa phương

Citations là các lần nhắc đến thông tin doanh nghiệp trên website hoặc directory khác. Chất lượng, tính liên quan và độ chính xác quan trọng hơn số lượng listing.

### Chọn nguồn phù hợp

Ưu tiên:
- Directory doanh nghiệp có uy tín tại thị trường.
- Hiệp hội hoặc tổ chức nghề nghiệp phù hợp.
- Phòng thương mại và tổ chức địa phương.
- Directory chuyên ngành có người dùng thật.
- Trang đối tác hoặc nhà cung cấp có quan hệ thực tế.
- Nguồn báo chí hoặc cộng đồng địa phương có biên tập.

Không gửi doanh nghiệp vào mọi directory tìm được. Một listing không liên quan hoặc không có khả năng kiểm soát có thể tạo thêm sai lệch.

### Bảng kiểm citation

| Hạng mục | Kiểm tra |
|---|---|
| Entity match | Listing có đúng doanh nghiệp và đúng chi nhánh không? |
| Name | Tên có chính xác không? |
| Address | Địa chỉ có đúng và đang hoạt động không? |
| Phone | Số điện thoại có gọi được không? |
| Website | Có trỏ đến trang phù hợp không? |
| Category | Ngành nghề có liên quan không? |
| Duplicate | Có listing trùng không? |
| Ownership | Có thể cập nhật hoặc yêu cầu sửa không? |
| Evidence | Có URL và ngày xác minh không? |

### Theo dõi trạng thái

Dùng các trạng thái:
- Planned.
- Submitted.
- Pending verification.
- Published.
- Needs correction.
- Duplicate.
- Rejected.
- Removed.

Không đánh dấu Published khi listing chỉ mới được gửi. Lưu ngày xác minh và người phụ trách để theo dõi.

## 10. Nghiệm thu local links và quan hệ cộng đồng

Liên kết địa phương có thể đến từ đối tác, hiệp hội, tổ chức cộng đồng, nhà tài trợ, sự kiện hoặc báo chí địa phương. Mục tiêu là tạo quan hệ và tài nguyên có ích, không phải mua số lượng link.

### Kiểm tra nguồn liên kết

- Nguồn có thật và có liên quan đến địa phương/ngành không?
- Nội dung liên kết có tự nhiên và hữu ích không?
- Trang nguồn có hoạt động và có người dùng thực không?
- Link có trỏ đến trang phù hợp không?
- Anchor text có tự nhiên không?
- Có quan hệ tài trợ hoặc thương mại cần công bố không?
- Link có thuộc mạng lưới spam hoặc trao đổi hàng loạt không?

Không coi mọi link địa phương là có giá trị chỉ vì domain có tên thành phố. Đánh giá bối cảnh, mức liên quan và chất lượng nguồn.

### Bằng chứng bàn giao

Lưu URL nguồn, URL đích, ngày phát hiện, anchor, loại quan hệ, trạng thái link và owner. Nếu liên kết được tài trợ hoặc có quan hệ thương mại, dùng thuộc tính và disclosure phù hợp theo quy định nền tảng.

## 11. Kiểm tra cấu trúc website nhiều địa điểm

Với doanh nghiệp nhiều chi nhánh, cấu trúc URL và quan hệ giữa các trang cần giúp người dùng chọn đúng địa điểm.

### Cấu trúc gợi ý

~~~text
/locations/
/locations/district-1/
/locations/district-2/
/locations/thu-duc/
~~~

Có thể dùng cấu trúc khác tùy kiến trúc website. Điều quan trọng:
- Có trang danh sách địa điểm hữu ích.
- Mỗi trang chi nhánh có URL ổn định.
- Nội dung từng trang phản ánh địa điểm cụ thể.
- Có internal links giữa danh sách và trang chi nhánh.
- Không tạo URL cho khu vực không được phục vụ chỉ để nhắm từ khóa.
- Redirect và canonical được quản lý khi địa điểm chuyển hoặc đóng cửa.

### Trang khu vực và trang địa điểm

Phân biệt:
- Location page: đại diện một cơ sở cụ thể.
- Service-area page: mô tả khu vực doanh nghiệp thực sự phục vụ.
- City/region page: nội dung tổng hợp về dịch vụ trong một khu vực.

Không tạo hàng loạt trang “dịch vụ + quận/huyện” chỉ thay tên địa danh nếu không có thông tin riêng và giá trị cho người đọc. Với service-area business, khu vực phục vụ không đồng nghĩa có một văn phòng hoặc storefront ở từng khu vực.

### Điều hướng và internal links

- Trang danh sách liên kết đến các chi nhánh đang hoạt động.
- Trang chi nhánh liên kết đến dịch vụ thực sự có tại đó.
- Breadcrumb phản ánh cấu trúc.
- CTA gọi điện/đặt lịch gắn với đúng địa điểm.
- Không dẫn người dùng đến chi nhánh đã đóng.
- Không dùng anchor gây nhầm lẫn giữa các địa chỉ.

## 12. Kiểm tra hình ảnh và thông tin thực tế của địa điểm

Ảnh và nội dung địa phương giúp người dùng xác nhận họ đang xem đúng cơ sở. Dữ liệu hình ảnh cần trung thực và được quản lý quyền sử dụng.

### Danh mục ảnh

Có thể kiểm tra:
- Mặt tiền hoặc lối vào.
- Không gian tiếp khách.
- Khu vực dịch vụ.
- Biển hiệu.
- Nhân viên hoặc đội ngũ khi có sự đồng ý phù hợp.
- Hình ảnh sản phẩm/dịch vụ thực tế.
- Ảnh hỗ trợ tìm đường hoặc nhận diện cơ sở.

Không dùng ảnh stock để giả làm hình ảnh của chi nhánh. Không đăng ảnh có thông tin khách hàng hoặc dữ liệu nhạy cảm khi chưa được phép.

### Chất lượng ảnh

- Ảnh rõ, đúng địa điểm và còn hiện trạng.
- Không bị méo hoặc chỉnh sửa gây hiểu sai.
- Kích thước và định dạng phù hợp.
- Tên file và alt text mô tả đúng nội dung khi ảnh nằm trên website.
- Có quyền sử dụng và người chịu trách nhiệm cập nhật.

### Kiểm tra tính đồng nhất

Ảnh trên hồ sơ, website và mạng xã hội nên nhận diện cùng một địa điểm. Không cần mọi nền tảng dùng cùng một ảnh, nhưng không được tạo ấn tượng sai về quy mô, dịch vụ hoặc cơ sở vật chất.

## 13. Nghiệm thu đo lường và báo cáo theo địa điểm

Không thể đánh giá hiệu quả dự án nếu không biết mỗi địa điểm có được đo lường riêng hay không. Tracking cần hỗ trợ phân biệt traffic đến trang chi nhánh, hành động liên hệ và kết quả thực tế.

### Chỉ số tìm kiếm và website

Có thể theo dõi:
- Impressions và clicks của trang địa điểm.
- Query theo tên thương hiệu, dịch vụ và khu vực.
- Organic sessions theo landing page.
- Engagement hoặc hành động tương tác.
- Click-to-call.
- Click-for-directions.
- Appointment/booking submissions.
- Form leads.
- Store visits nếu doanh nghiệp có nguồn đo lường đáng tin và đủ điều kiện.

Không coi click vào nút gọi là một cuộc gọi thành công. Nếu cần đo cuộc gọi thực tế, phải dùng hệ thống call tracking phù hợp, thông báo theo quy định và giữ số chính xác cho khách hàng.

### Gắn định danh địa điểm

Mỗi trang và event có thể gắn Location ID để tổng hợp:
- Landing page.
- Profile URL hoặc profile ID.
- Event name.
- Location ID.
- Market/locale.
- Campaign nếu có.
- Date/time.
- Outcome status khi hệ thống hỗ trợ.

Không đưa số điện thoại, email hoặc thông tin cá nhân vào event parameter nếu không cần thiết.

### Kiểm thử event

- Nút gọi mở đúng số của địa điểm.
- Nút chỉ đường mở đúng vị trí.
- Form gửi được và lưu lead.
- CTA đặt lịch trỏ đến lịch của đúng chi nhánh.
- Event được ghi nhận một lần, không duplicate.
- Consent và privacy controls hoạt động.
- Báo cáo lọc được theo Location ID.
- Có cách đối chiếu với CRM hoặc hệ thống tiếp nhận.

### Baseline và kỳ đánh giá

Ghi baseline trước khi triển khai hoặc trước khi thay đổi quan trọng. So sánh cùng kỳ nếu có mùa vụ và tách theo từng địa điểm. Không gộp tất cả chi nhánh nếu một địa điểm lớn chi phối số tổng.

Các chỉ số như calls, direction requests và local search impressions có thể có định nghĩa hoặc khả năng truy cập khác nhau theo nền tảng. Ghi rõ nguồn và giới hạn.

## 14. Kiểm tra tín hiệu địa phương và khả năng cạnh tranh

SEO địa phương thường chịu ảnh hưởng của mức độ liên quan, khoảng cách và độ nổi bật theo cách nền tảng đánh giá. Khoảng cách là yếu tố mà đội SEO không thể tùy ý thay đổi; không thể hứa hẹn một vị trí cố định cho mọi người tìm kiếm.

### Kiểm tra relevance

- Primary category và dịch vụ có đúng không?
- Trang địa điểm có giải thích rõ dịch vụ không?
- Nội dung có phù hợp query và khu vực không?
- Hồ sơ và website có cùng mô tả hoạt động không?
- Thông tin liên hệ và giờ hoạt động có chính xác không?

### Kiểm tra prominence

Có thể đánh giá các yếu tố như:
- Mức độ được nhắc đến trong nguồn đáng tin.
- Reviews chân thực và phản hồi.
- Liên kết từ tổ chức/nguồn địa phương liên quan.
- Nội dung và danh tiếng của doanh nghiệp.
- Sự nhất quán của thực thể trên các kênh.

Không tìm cách tạo tín hiệu giả hoặc thao túng review/link. Chất lượng dịch vụ và sự hiện diện thực tế là nền tảng của uy tín.

### Đánh giá theo vị trí địa lý

Kết quả tìm kiếm địa phương có thể khác theo vị trí người dùng. Nếu theo dõi rank grid hoặc nhiều điểm địa lý:
- Ghi rõ tọa độ hoặc khu vực kiểm tra.
- Ghi thiết bị và thời điểm.
- Dùng cùng phương pháp giữa các kỳ.
- Không coi một điểm đo là đại diện cho cả thành phố.
- Phân biệt brand query và non-brand query.
- Không hứa top 3 hoặc vị trí cố định.

Bản đồ vị trí là công cụ chẩn đoán phân bố hiển thị, không phải cam kết thứ hạng cho từng người dùng.

## 15. Bảng kiểm nghiệm thu theo từng lớp

Một checklist chuẩn nên có trường trạng thái, bằng chứng, owner và ghi chú. Có thể dùng PASS, FAIL, BLOCKED và N/A; N/A phải có lý do.

### A. Hồ sơ doanh nghiệp

| Mã | Tiêu chí | Trạng thái cần xác nhận |
|---|---|---|
| GBP-01 | Đúng thực thể và đúng địa điểm | Không nhầm doanh nghiệp/chi nhánh |
| GBP-02 | Tính đủ điều kiện | Mô hình storefront/service-area được khai báo đúng |
| GBP-03 | Tên doanh nghiệp | Tên thật, không nhồi từ khóa |
| GBP-04 | Primary category | Phù hợp hoạt động chính |
| GBP-05 | Secondary categories | Chỉ gồm dịch vụ thực tế |
| GBP-06 | Địa chỉ/service area | Đúng và tuân thủ chính sách hiển thị |
| GBP-07 | Phone | Gọi được và đúng địa điểm |
| GBP-08 | Hours | Đúng lịch vận hành và giờ đặc biệt |
| GBP-09 | Website/appointment URL | Trỏ đến đích phù hợp |
| GBP-10 | Verification | Trạng thái được xác minh |
| GBP-11 | Ownership/access | Doanh nghiệp kiểm soát quyền |
| GBP-12 | Duplicates | Không còn hồ sơ trùng chưa xử lý |
| GBP-13 | Photos | Ảnh đúng địa điểm và có quyền sử dụng |
| GBP-14 | Reviews | Có quy trình phản hồi tuân thủ chính sách |

### B. Trang địa điểm

| Mã | Tiêu chí | Trạng thái cần xác nhận |
|---|---|---|
| LP-01 | URL | Ổn định, trả HTTP mong đợi |
| LP-02 | Title/H1 | Nhận diện đúng dịch vụ và địa điểm |
| LP-03 | Nội dung riêng | Có thông tin hữu ích cho địa điểm |
| LP-04 | NAP | Khớp nguồn chuẩn |
| LP-05 | Hours | Hiển thị đúng |
| LP-06 | Services | Chỉ liệt kê dịch vụ có thực |
| LP-07 | Directions/map | Dẫn đến đúng vị trí |
| LP-08 | CTA | Gọi/đặt lịch đúng chi nhánh |
| LP-09 | Mobile | Dễ đọc và thao tác |
| LP-10 | Internal links | Có liên kết từ danh sách và trang liên quan |
| LP-11 | Canonical/robots | Đúng chính sách index |
| LP-12 | Sitemap | Được đưa vào nếu đủ điều kiện |
| LP-13 | Images | Ảnh đúng, rõ và có quyền sử dụng |
| LP-14 | Accessibility | Nội dung và điều khiển cơ bản có thể sử dụng |

### C. Dữ liệu doanh nghiệp và kỹ thuật

| Mã | Tiêu chí | Trạng thái cần xác nhận |
|---|---|---|
| DATA-01 | Location ID | Ổn định và duy nhất |
| DATA-02 | NAP master | Có nguồn và owner |
| DATA-03 | Cross-channel consistency | Sai lệch quan trọng đã xử lý |
| DATA-04 | LocalBusiness schema | Đúng type và dữ liệu |
| DATA-05 | Schema parity | Khớp thông tin hiển thị |
| DATA-06 | Citations | Nguồn liên quan, không spam |
| DATA-07 | Duplicates | Có trạng thái xử lý |
| DATA-08 | Redirect | URL cũ dẫn đến đích hợp lý |
| DATA-09 | Crawlability | Bot có thể truy cập trang cần crawl |
| DATA-10 | Indexability | Không có noindex/block ngoài ý muốn |

### D. Đo lường và vận hành

| Mã | Tiêu chí | Trạng thái cần xác nhận |
|---|---|---|
| MEASURE-01 | Baseline | Có trước khi đánh giá |
| MEASURE-02 | Location ID mapping | Trang và event gắn đúng địa điểm |
| MEASURE-03 | Click-to-call | Event và số điện thoại đúng |
| MEASURE-04 | Directions | Mở đúng vị trí |
| MEASURE-05 | Form/booking | Gửi và ghi nhận được |
| MEASURE-06 | CRM/backend | Có đối chiếu khi phạm vi yêu cầu |
| OPS-01 | Owner | Có người chịu trách nhiệm dữ liệu |
| OPS-02 | Update process | Có quy trình thay đổi NAP/hours |
| OPS-03 | Access handover | Quyền quản lý được bàn giao |
| OPS-04 | Reporting | Có dashboard hoặc báo cáo theo địa điểm |
| OPS-05 | Maintenance | Có lịch rà soát và xử lý lỗi |

## 16. Phân loại lỗi và quyết định nghiệm thu

Không phải mọi sai lệch đều có cùng mức độ. Phân loại severity giúp xác định lỗi nào phải sửa trước khi bàn giao và lỗi nào có thể đưa vào backlog.

| Mức | Ví dụ | Quyết định |
|---|---|---|
| Critical | Hồ sơ thuộc sai doanh nghiệp; địa chỉ/phone dẫn khách đến nơi khác; địa chỉ riêng tư bị công khai; hồ sơ vi phạm nghiêm trọng; trang chính chứa thông tin sai có thể gây hại | Không nghiệm thu; dừng bàn giao phần bị ảnh hưởng và sửa ngay |
| High | Hồ sơ chưa xác minh khi dự án yêu cầu; NAP sai trên hồ sơ chính; trang địa điểm noindex ngoài ý muốn; CTA gọi/đặt lịch sai; schema khai báo dữ liệu khác thực tế | Chưa nghiệm thu hạng mục liên quan; yêu cầu sửa và kiểm tra lại |
| Medium | Thiếu một số citations quan trọng; nội dung địa phương chưa đủ; ảnh chưa cập nhật; internal links còn thiếu | Có thể nghiệm thu có điều kiện nếu tiêu chí hợp đồng cho phép và có owner/deadline |
| Low | Lỗi trình bày nhỏ, alt text chưa tối ưu hoặc mô tả phụ chưa hoàn chỉnh | Đưa vào backlog với hạn xử lý |

### Quy tắc quyết định

- **PASS:** tất cả tiêu chí bắt buộc đạt và có bằng chứng.
- **PASS WITH CONDITIONS:** không còn lỗi critical/high; các lỗi còn lại có owner, hạn và được bên liên quan chấp thuận.
- **FAIL:** còn lỗi critical/high hoặc thiếu bằng chứng cho điều kiện bắt buộc.
- **BLOCKED:** không thể xác minh do thiếu quyền, dữ liệu hoặc phản hồi từ chủ doanh nghiệp/nền tảng.

Không dùng điểm trung bình để che một lỗi critical. Một địa điểm có 95% checklist đạt nhưng hồ sơ trỏ sai địa chỉ vẫn không nên được nghiệm thu.

## 17. Thu thập bằng chứng và lập hồ sơ bàn giao

Mỗi dòng checklist cần bằng chứng đủ để người khác có thể kiểm tra lại. Trạng thái PASS không có bằng chứng sẽ khó duy trì khi có thay đổi hoặc tranh chấp.

### Các loại bằng chứng

- URL production và URL hồ sơ doanh nghiệp.
- Ảnh chụp hồ sơ với ngày kiểm tra.
- Trạng thái xác minh và quyền quản lý.
- Kết quả crawl, HTTP status, robots, canonical và sitemap.
- Nội dung NAP từ location master và các kênh đã kiểm tra.
- Kết quả kiểm tra schema.
- Link citation và trạng thái listing.
- Event test hoặc bản ghi thử nghiệm.
- Báo cáo Search Console/Analytics với kỳ và filter rõ.
- Xác nhận từ người quản lý địa điểm.

### Mẫu bảng nghiệm thu

| ID | Địa điểm | Hạng mục | Kết quả | Bằng chứng | Owner | Ghi chú |
|---|---|---|---|---|---|---|
| LOC-01 | Chi nhánh A | Hồ sơ doanh nghiệp | PASS | Profile URL + screenshot | Local SEO | Đã xác minh |
| LOC-01 | Chi nhánh A | NAP trên website | PASS | Location URL + master data | Web team | Khớp nguồn |
| LOC-01 | Chi nhánh A | Click-to-call | FAIL | Event test + phone | Analytics | Sai số đích |
| LOC-02 | Chi nhánh B | Trang địa điểm | BLOCKED | URL + access issue | Web team | Chờ CMS permission |

Ví dụ chỉ minh họa cấu trúc. Bằng chứng thực tế cần lưu trong hệ thống được phép truy cập và theo chính sách lưu trữ.

### Quy tắc đặt tên bằng chứng

Có thể dùng cấu trúc:
**[ProjectID]_[LocationID]_[ChecklistID]_[YYYYMMDD]**

Ví dụ: SEOLOC01_LOC02_LP-04_20261215.

Không đưa dữ liệu cá nhân hoặc thông tin nhạy cảm vào tên file.

## 18. Quy trình nghiệm thu theo từng giai đoạn

Nghiệm thu nên được thực hiện theo trình tự để tránh kiểm tra một lớp khi dữ liệu nguồn chưa được xác nhận.

1. **Freeze scope:** chốt danh sách địa điểm, URL, profile và thị trường.
2. **Validate source data:** xác nhận location master và người phê duyệt.
3. **Audit existing profiles:** tìm hồ sơ cũ, duplicate và quyền sở hữu.
4. **Verify profiles:** kiểm tra trạng thái và thông tin hồ sơ.
5. **QA location pages:** kiểm tra nội dung, NAP, CTA, mobile và indexability.
6. **QA technical data:** kiểm tra schema, canonical, sitemap và crawl.
7. **QA citations/reviews/links:** xác minh nguồn, trạng thái và chính sách.
8. **Test measurement:** kiểm thử call, directions, form và booking.
9. **Classify findings:** phân severity và xác định phạm vi ảnh hưởng.
10. **Fix and retest:** sửa lỗi tại nguồn, kiểm tra lại toàn bộ địa điểm liên quan.
11. **Sign-off:** người phụ trách SEO, kỹ thuật và doanh nghiệp xác nhận.
12. **Handover:** bàn giao quyền, location master, checklist và lịch bảo trì.

### Kiểm tra toàn bộ hay lấy mẫu?

Các trường nhận diện quan trọng như tên, địa chỉ, số điện thoại, trạng thái và URL chính nên được kiểm tra cho từng địa điểm. Với các yếu tố có thể tự động hóa như HTTP status, canonical, schema parsing hoặc sitemap, nên kiểm tra toàn bộ URL khi quy mô cho phép.

Có thể lấy mẫu cho đánh giá sâu về nội dung, trải nghiệm hoặc citations khi số lượng địa điểm lớn, nhưng phải:
- Chia tầng theo loại địa điểm và thị trường.
- Kiểm tra 100% địa điểm mới hoặc có thay đổi quan trọng.
- Bổ sung các địa điểm có rủi ro cao.
- Ghi rõ phương pháp và giới hạn mẫu.
- Không dùng kết quả mẫu để khẳng định mọi địa điểm đều chính xác.

## 19. Bàn giao vận hành sau nghiệm thu

SEO địa phương không kết thúc khi dự án được đánh dấu hoàn thành. Giờ hoạt động, nhân sự, dịch vụ, địa chỉ và quyền quản lý có thể thay đổi.

### Các tài liệu cần bàn giao

- Location master và data owner.
- Danh sách profile URL/ID.
- Danh sách trang địa điểm.
- Quyền truy cập và owner.
- Quy tắc cập nhật NAP và giờ hoạt động.
- Quy trình phản hồi reviews.
- Danh sách citations và trạng thái.
- Quy tắc quản lý ảnh.
- Tracking specification và dashboard.
- Danh sách lỗi còn mở và hạn xử lý.
- Lịch kiểm tra định kỳ.

### Quy trình thay đổi dữ liệu

Khi một địa điểm đổi giờ, số điện thoại hoặc địa chỉ:
1. Người quản lý địa điểm gửi thay đổi đến data owner.
2. Owner xác minh nguồn và ngày hiệu lực.
3. Location master được cập nhật.
4. Các kênh liên quan được cập nhật theo danh sách.
5. Trang địa điểm, schema và profile được kiểm tra lại.
6. Lưu lịch sử và bằng chứng.
7. Xác nhận hoàn tất với người yêu cầu.

Không để nhiều nhóm tự cập nhật cùng dữ liệu ở các kênh khác nhau mà không có nguồn chuẩn.

### Lịch bảo trì tham khảo

| Chu kỳ | Công việc |
|---|---|
| Hàng tuần | Kiểm tra cảnh báo hồ sơ, review mới và lỗi liên hệ quan trọng |
| Hàng tháng | Đối chiếu NAP, giờ hoạt động, citations và tracking |
| Hàng quý | Audit trang địa điểm, nội dung, ảnh, internal links và hiệu suất |
| Khi có thay đổi | Cập nhật ngay địa chỉ, giờ đặc biệt, trạng thái hoặc dịch vụ |
| Sau migration/rebrand | Kiểm tra profile ownership, URL, redirects và citations |

Tần suất phải điều chỉnh theo số lượng địa điểm và tốc độ thay đổi vận hành.

## 20. Ví dụ nghiệm thu hệ thống ba chi nhánh

Một doanh nghiệp có ba địa điểm: chi nhánh A tiếp khách tại cửa hàng, chi nhánh B là phòng khám có lịch làm việc riêng và chi nhánh C chỉ phục vụ khách tại địa chỉ của khách hàng. Dự án đã tạo hồ sơ doanh nghiệp, trang địa điểm và tracking.

### Phạm vi dữ liệu

| Location ID | Mô hình | Trang website | Trường cần chú ý |
|---|---|---|---|
| LOC-A | Storefront | /locations/a/ | Địa chỉ, giờ mở cửa, chỉ đường |
| LOC-B | Storefront | /locations/b/ | Lịch làm việc, đặt lịch, dịch vụ |
| LOC-C | Service-area | /locations/c/ | Khu vực phục vụ, cách liên hệ, chính sách hiển thị địa chỉ |

Không giả định chi nhánh C có storefront nếu khách hàng không thể đến địa chỉ đó. Hồ sơ phải phản ánh mô hình thực tế và quy định nền tảng.

### Kết quả kiểm tra giả định

| Hạng mục | LOC-A | LOC-B | LOC-C |
|---|---|---|---|
| Profile identity | PASS | PASS | PASS |
| Verification | PASS | PASS | PASS |
| NAP/contact | PASS | PASS | PASS |
| Hours/service area | PASS | FAIL | PASS |
| Location page | PASS | PASS | PASS |
| Schema | PASS | PASS | PASS |
| CTA test | PASS | PASS | FAIL |
| Measurement | PASS | PASS | PASS |

Phát hiện:
- LOC-B có giờ hoạt động trong hồ sơ khác với lịch đã được quản lý địa điểm xác nhận.
- LOC-C có nút gọi trỏ đến số tổng đài không có định tuyến đến đội phục vụ khu vực đó.

### Quyết định

Chưa nghiệm thu toàn bộ dự án vì còn lỗi High ảnh hưởng thông tin khách hàng và khả năng liên hệ. Cập nhật giờ của LOC-B từ nguồn chuẩn, sửa routing CTA của LOC-C, sau đó kiểm tra lại profile, website và event. Chỉ ký nghiệm thu khi hai lỗi được xác minh đã hết hoặc được xử lý theo quyết định được phê duyệt.

Đây là ví dụ minh họa. Dự án thực tế cần dùng dữ liệu và mức severity đã được doanh nghiệp thống nhất.

## 21. Mẫu biên bản nghiệm thu SEO địa phương

Có thể dùng mẫu sau cho mỗi dự án hoặc mỗi đợt bàn giao:

~~~text
PROJECT:
CLIENT / BUSINESS:
MARKET:
AUDIT DATE:
REVIEW PERIOD:
SCOPE VERSION:
TOTAL LOCATIONS:
TOTAL PROFILES:
TOTAL LOCATION PAGES:

SOURCE DATA
- Location master owner:
- Data verified at:
- Approved by:

PROFILE QA
- Eligibility:
- Identity/name:
- Categories:
- Address/service area:
- Phone:
- Hours:
- Verification:
- Ownership/access:
- Duplicate status:

LOCATION PAGE QA
- URL/status:
- Title/H1/content:
- NAP:
- Services/hours:
- CTA/directions:
- Mobile:
- Canonical/robots:
- Sitemap:
- Structured data:

LOCAL PRESENCE
- Citations:
- Reviews process:
- Local links:
- Photos:

MEASUREMENT
- Baseline:
- Call events:
- Direction events:
- Forms/bookings:
- Location ID mapping:
- Dashboard:

FINDINGS
- Critical:
- High:
- Medium:
- Low:
- Blocked:

DECISION
- PASS / PASS WITH CONDITIONS / FAIL / BLOCKED
- Conditions:
- Owner:
- Due date:

SIGN-OFF
- SEO owner:
- Technical owner:
- Business owner:
- Date:
- Handover completed:
~~~

Biên bản phải liên kết đến bằng chứng và ghi rõ phạm vi. Chữ ký xác nhận nghiệm thu các tiêu chí đã thống nhất, không phải cam kết về thứ hạng hoặc doanh thu trong tương lai.

## 22. Nguyên tắc nghiệm thu SEO địa phương bền vững

Nghiệm thu dự án SEO địa phương cần xác nhận đúng thực thể, đúng địa điểm và thông tin vận hành chính xác. Bắt đầu từ location master có nguồn và owner; kiểm tra tính đủ điều kiện, quyền sở hữu và trạng thái hồ sơ; đối chiếu NAP, giờ hoạt động, danh mục, URL và citations; sau đó kiểm tra trang địa điểm, structured data, internal links và khả năng crawl/index.

Mỗi địa điểm cần được đánh giá theo mô hình hoạt động thực tế. Storefront, service-area và hybrid có cách khai báo khác nhau. Không tạo hồ sơ hoặc trang cho địa điểm không tồn tại, không nhồi từ khóa vào tên doanh nghiệp, không tạo review giả và không công khai địa chỉ riêng tư trái chính sách. Nội dung địa điểm cần giúp khách hàng xác định đúng cơ sở, hiểu dịch vụ và thực hiện hành động phù hợp.

Bảng kiểm phải lưu trạng thái, bằng chứng, owner và mức độ lỗi. Các trường nhận diện quan trọng nên được xác minh trên từng địa điểm; các kiểm tra kỹ thuật có thể tự động hóa nên chạy trên toàn bộ phạm vi. Sau khi sửa, kiểm tra lại ở nguồn và các kênh liên quan. Chỉ nghiệm thu khi điều kiện bắt buộc đạt, lỗi nghiêm trọng đã xử lý và doanh nghiệp kiểm soát được quyền vận hành.

Cuối cùng, bàn giao location master, profile access, quy trình cập nhật, tracking và lịch bảo trì. SEO địa phương là hoạt động liên tục: địa chỉ, giờ, dịch vụ, reviews và trang địa điểm luôn có thể thay đổi. Một quy trình nghiệm thu có bằng chứng và có người chịu trách nhiệm sẽ giúp dữ liệu doanh nghiệp nhất quán, khách hàng tìm đúng địa điểm và đội ngũ duy trì chất lượng sau khi dự án kết thúc.
