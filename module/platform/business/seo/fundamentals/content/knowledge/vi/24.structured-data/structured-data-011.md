# Chọn SoftwareApplication cho trang ứng dụng từ tính năng, giá và nền tảng hỗ trợ

Dữ liệu có cấu trúc giúp công cụ tìm kiếm hiểu rõ một thực thể và các thuộc tính của thực thể đó. Với trang giới thiệu phần mềm hoặc ứng dụng, kiểu SoftwareApplication có thể mô tả tên ứng dụng, loại ứng dụng, hệ điều hành hỗ trợ, tính năng, phiên bản, cách cài đặt và thông tin giá. Tuy nhiên, không phải trang nào nhắc đến một ứng dụng cũng nên được đánh dấu là SoftwareApplication. Cần xác định trang đang giới thiệu chính ứng dụng, một bài đánh giá, một dịch vụ triển khai hay một danh mục gồm nhiều ứng dụng.

Việc chọn kiểu dữ liệu phải bắt đầu từ bản chất sản phẩm và nội dung thực tế trên trang. Một ứng dụng di động có thể phù hợp với MobileApplication; phần mềm chạy trong trình duyệt có thể phù hợp với WebApplication; phần mềm desktop có thể dùng SoftwareApplication. Giá phải phản ánh mô hình kinh doanh thật, còn operatingSystem phải thể hiện đúng nền tảng được hỗ trợ. Không được tự tạo giá, đánh giá, tính năng hoặc khả năng tương thích chỉ để làm dữ liệu có vẻ đầy đủ.

Bài học này hướng dẫn cách quyết định dùng SoftwareApplication, phân loại theo tính năng và nền tảng, mô tả giá miễn phí/trả phí/đăng ký, xây dựng JSON-LD, kiểm tra tính nhất quán với nội dung hiển thị và xác minh bằng công cụ. Bài cũng phân biệt cú pháp Schema.org hợp lệ với điều kiện riêng để đủ khả năng hiển thị kết quả nhiều định dạng của Google.

## 1. SoftwareApplication mô tả điều gì?

SoftwareApplication là kiểu dữ liệu Schema.org dùng để mô tả một ứng dụng phần mềm. Ứng dụng có thể chạy trên thiết bị di động, máy tính cá nhân, máy chủ hoặc thông qua trình duyệt. Kiểu này giúp mô tả thực thể phần mềm và những thuộc tính liên quan đến việc sử dụng, phân phối và thương mại hóa ứng dụng.

Các thuộc tính có thể hữu ích gồm:
- name: tên ứng dụng.
- description: mô tả ngắn về ứng dụng.
- applicationCategory: nhóm chức năng hoặc loại ứng dụng.
- operatingSystem: hệ điều hành được hỗ trợ.
- offers: thông tin chào bán hoặc giá.
- aggregateRating: điểm đánh giá tổng hợp.
- review: bài đánh giá cụ thể.
- softwareVersion: phiên bản phần mềm.
- downloadUrl: URL tải phần mềm.
- installUrl: URL cài đặt hoặc trang cài đặt.
- screenshot: ảnh chụp màn hình ứng dụng.
- featureList: danh sách tính năng.
- softwareRequirements: yêu cầu phần mềm.
- memoryRequirements, storageRequirements hoặc processorRequirements: yêu cầu phần cứng khi có thông tin phù hợp.

Không phải thuộc tính nào cũng cần xuất hiện trên mọi trang. Chỉ chọn trường có ý nghĩa, có dữ liệu đáng tin cậy và phù hợp với nội dung người dùng nhìn thấy.

### 1.1. SoftwareApplication khác Product như thế nào?

SoftwareApplication tập trung mô tả ứng dụng phần mềm và thuộc tính của ứng dụng. Product mô tả một sản phẩm được cung cấp, có thể là hàng hóa vật lý hoặc sản phẩm số.

Ví dụ:
- Trang giới thiệu ứng dụng quản lý công việc, tính năng, hệ điều hành và giá thuê bao: SoftwareApplication phù hợp.
- Trang bán điện thoại có phần mềm cài sẵn: Product phù hợp với thiết bị.
- Trang bán gói hỗ trợ triển khai, đào tạo và vận hành phần mềm: Service có thể phù hợp với dịch vụ được bán.
- Trang so sánh nhiều ứng dụng: nội dung chính là Article, ItemList hoặc CollectionPage tùy cấu trúc; không đánh dấu toàn bộ trang như một SoftwareApplication duy nhất.

Một ứng dụng có thể được bán dưới dạng license hoặc subscription. Việc có giá bán không tự động biến nó thành Product; cần xem thực thể trung tâm mà trang mô tả là phần mềm hay một sản phẩm khác.

### 1.2. SoftwareApplication khác Service

Một công ty có thể cung cấp:
- Ứng dụng để khách hàng tự sử dụng.
- Dịch vụ tư vấn triển khai ứng dụng.
- Dịch vụ vận hành hoặc hỗ trợ kỹ thuật.
- Dịch vụ nhập liệu hoặc quản trị thuê ngoài.

Nếu trang chủ yếu giới thiệu phần mềm có giao diện, tính năng và nền tảng sử dụng, SoftwareApplication có thể phù hợp. Nếu trang bán hoạt động tư vấn hoặc nhân sự thực hiện thay khách hàng, Service mô tả đúng thực thể hơn.

Không dùng SoftwareApplication chỉ vì dịch vụ có sử dụng một công cụ phần mềm nội bộ.

### 1.3. SoftwareApplication khác bài viết đánh giá ứng dụng

Một bài viết có nội dung:
- Phân tích ưu và nhược điểm của ứng dụng.
- So sánh với đối thủ.
- Đánh giá trải nghiệm sau khi thử.
- Đưa ra khuyến nghị biên tập.

Trang đó là nội dung biên tập. Có thể dùng Article hoặc Review tùy bản chất và cấu trúc, đồng thời liên kết đến thực thể ứng dụng nếu cần. Không biến một bài đánh giá thành trang SoftwareApplication chính thức nếu nhà xuất bản không phải đơn vị đại diện cho ứng dụng và trang không phải trang giới thiệu ứng dụng.

## 2. Quyết định có nên dùng SoftwareApplication

Trước khi viết JSON-LD, hãy xác định thực thể chính của URL và mục tiêu trang.

### 2.1. Các câu hỏi quyết định

1. Trang có giới thiệu một ứng dụng phần mềm cụ thể không?
2. Ứng dụng có tên, chức năng và đối tượng sử dụng rõ ràng không?
3. Trang có mô tả cách người dùng sử dụng hoặc cài đặt phần mềm không?
4. Có thông tin về nền tảng hoặc hệ điều hành hỗ trợ không?
5. Có giá, license hoặc mô hình cung cấp nào được công bố không?
6. Nội dung trang có khớp với thực thể được đánh dấu không?
7. Đơn vị xuất bản có đủ căn cứ để cung cấp thông tin đó không?

Nếu trang chỉ đề cập một ứng dụng trong bài viết hoặc danh sách, không nhất thiết phải dùng SoftwareApplication làm kiểu chính của trang.

### 2.2. Ma trận lựa chọn kiểu

| Loại trang | Kiểu thường phù hợp | Lý do |
|---|---|---|
| Trang giới thiệu ứng dụng Android/iOS | MobileApplication hoặc SoftwareApplication | Ứng dụng cài trên thiết bị di động |
| Trang giới thiệu phần mềm Windows/macOS | SoftwareApplication | Phần mềm desktop |
| Trang giới thiệu công cụ chạy trong trình duyệt | WebApplication hoặc SoftwareApplication | Ứng dụng được sử dụng qua web |
| Trang sản phẩm SaaS có workspace và tính năng | SoftwareApplication hoặc WebApplication | Người dùng sử dụng một ứng dụng phần mềm |
| Trang dịch vụ tư vấn triển khai SaaS | Service | Dịch vụ con người cung cấp |
| Bài đánh giá ứng dụng | Article hoặc Review phù hợp | Nội dung chính là bài biên tập |
| Danh mục nhiều ứng dụng | CollectionPage/ItemList | Nội dung chính là danh sách |
| Trang cửa hàng ứng dụng chứa một listing | SoftwareApplication có thể phù hợp nếu trang mô tả ứng dụng | Thực thể chính là ứng dụng |
| Trang bán thiết bị có phần mềm đi kèm | Product | Thực thể chính là thiết bị |
| Trang tài liệu hướng dẫn dùng ứng dụng | Article hoặc TechArticle phù hợp | Nội dung chính là tài liệu |

Kiểu cụ thể còn phụ thuộc cấu trúc thực tế của trang và mục tiêu đánh dấu. Bảng là hướng dẫn quyết định, không phải quy tắc thay thế việc đọc nội dung.

### 2.3. Khi nào dùng WebApplication?

WebApplication là kiểu con của SoftwareApplication, phù hợp với phần mềm được cung cấp như ứng dụng web. Ví dụ:
- Công cụ quản lý dự án chạy trong trình duyệt.
- Ứng dụng chỉnh sửa tài liệu trực tuyến.
- Dashboard phân tích dữ liệu.
- Nền tảng CRM có workspace trên web.

Nếu ứng dụng có cả web app và mobile app, có thể mô tả các phiên bản hoặc nền tảng trong cấu trúc dữ liệu phù hợp. Không nên tạo nhiều thực thể trùng lặp không cần thiết nếu chúng là cùng một sản phẩm với các client khác nhau.

### 2.4. Khi nào dùng MobileApplication?

MobileApplication là kiểu con của SoftwareApplication, phù hợp với ứng dụng được thiết kế cho thiết bị di động. Trang cần thể hiện:
- Ứng dụng có phiên bản mobile.
- Hệ điều hành hỗ trợ.
- Cách cài đặt hoặc truy cập listing.
- Tính năng trên mobile.
- Giá và điều kiện sử dụng nếu có.

Nếu ứng dụng chỉ có một giao diện web responsive, không nên gọi nó là MobileApplication chỉ vì người dùng có thể mở trên điện thoại. Có thể dùng WebApplication và mô tả khả năng tương thích thiết bị trong nội dung.

### 2.5. Khi nào dùng SoftwareApplication tổng quát?

Dùng SoftwareApplication khi trang mô tả một ứng dụng nhưng không cần hoặc không có căn cứ để chọn subtype cụ thể, hoặc phần mềm hỗ trợ nhiều hình thức triển khai.

Ví dụ:
- Phần mềm desktop đa hệ điều hành.
- Bộ công cụ có cả desktop và web.
- Ứng dụng doanh nghiệp có nhiều client.
- Phần mềm được cài trên máy chủ hoặc hạ tầng riêng.

Chọn kiểu chính xác nhất mà nội dung và dữ liệu hỗ trợ. Không cần dùng subtype chỉ để làm schema trông chi tiết hơn.

## 3. Phân loại ứng dụng từ tính năng và mục đích

applicationCategory giúp mô tả nhóm ứng dụng. Việc chọn category cần dựa trên chức năng cốt lõi mà người dùng thực sự nhận được, không dựa riêng vào từ khóa SEO.

### 3.1. Xác định chức năng chính

Hãy trả lời:
- Ứng dụng giải quyết công việc nào?
- Người dùng chính là ai?
- Tác vụ cốt lõi diễn ra trong ứng dụng là gì?
- Tính năng nào tạo giá trị khác biệt?
- Ứng dụng thuộc nhóm cá nhân, doanh nghiệp, giáo dục, tài chính, giải trí hay nhóm khác?

Ví dụ:
- Quản lý công việc và dự án: BusinessApplication nếu đây là mục đích chính và phù hợp vocabulary được áp dụng.
- Học ngoại ngữ: EducationalApplication hoặc ứng dụng giáo dục tương ứng.
- Chỉnh sửa ảnh: MultimediaApplication hoặc DesignApplication tùy chức năng chính.
- Theo dõi ngân sách: FinanceApplication.
- Nhắn tin: CommunicationApplication.
- Trò chơi: GameApplication.

Các tên category phải được kiểm tra theo vocabulary và tài liệu đang áp dụng. Không tự tạo một giá trị enum tưởng tượng rồi coi đó là chuẩn Schema.org.

### 3.2. Chọn một category chính hay nhiều category?

Nếu ứng dụng có nhiều chức năng, hãy chọn category phản ánh mục đích chính. Có thể mô tả chức năng phụ trong featureList hoặc description.

Ví dụ ứng dụng quản lý bán hàng có:
- Quản lý đơn hàng.
- Quản lý tồn kho.
- Báo cáo doanh thu.
- Chăm sóc khách hàng.

Không nhất thiết khai báo bốn category chỉ vì có bốn nhóm tính năng. Hãy chọn nhóm phần mềm kinh doanh phù hợp, rồi mô tả tính năng chi tiết.

### 3.3. Category không thay thế mô tả tính năng

applicationCategory là phân loại khái quát. Người dùng và công cụ tìm kiếm vẫn cần nội dung giải thích:
- Tính năng làm gì.
- Ai sử dụng.
- Giới hạn.
- Tích hợp.
- Yêu cầu.
- Kết quả đầu ra.

Không nhồi toàn bộ từ khóa vào applicationCategory hoặc dùng category như danh sách keyword.

### 3.4. Phân biệt tính năng hiện có và roadmap

Chỉ đánh dấu hoặc mô tả tính năng đã phát hành và người dùng có thể sử dụng theo điều kiện công bố. Tách riêng:
- Tính năng đang hoạt động.
- Tính năng beta.
- Tính năng giới hạn theo gói.
- Tính năng sắp ra mắt.
- Tính năng đã ngừng hỗ trợ.

Không đưa roadmap hoặc tính năng dự kiến vào featureList như thể đã sẵn sàng.

## 4. Mô tả nền tảng và hệ điều hành hỗ trợ

operatingSystem cho biết hệ điều hành mà ứng dụng hỗ trợ. Đây là thuộc tính quan trọng để người dùng hiểu khả năng tương thích và để dữ liệu mô tả ứng dụng chính xác hơn.

### 4.1. Ghi đúng nền tảng được hỗ trợ

Ví dụ:
- Windows 11.
- macOS 14 trở lên.
- Android 12 trở lên.
- iOS 17 trở lên.
- Linux distributions được hỗ trợ.
- Với ứng dụng web, mô tả yêu cầu trình duyệt trong softwareRequirements; browser không phải hệ điều hành.

Đây là ví dụ định dạng. Phải lấy phiên bản từ tài liệu sản phẩm và kiểm tra tình trạng hỗ trợ thực tế.

### 4.2. Phân biệt hệ điều hành với thiết bị

iPhone và iPad là thiết bị; iOS/iPadOS là nền tảng hệ điều hành. Một số ứng dụng hỗ trợ iPadOS riêng, một số dùng chung binary hoặc có giao diện khác nhau.

Không ghi tên thiết bị vào operatingSystem nếu trường đang mô tả hệ điều hành. Có thể nêu khả năng tương thích thiết bị trong description hoặc phần nội dung khác.

### 4.3. Phân biệt trình duyệt với hệ điều hành

Ứng dụng web có thể chạy trên Chrome, Safari, Edge hoặc Firefox. Browser không phải hệ điều hành.

Với WebApplication:
- Dùng operatingSystem để mô tả hệ điều hành nếu có yêu cầu cụ thể.
- Dùng softwareRequirements để mô tả trình duyệt hoặc phiên bản cần thiết khi phù hợp.
- Trình bày yêu cầu tương thích rõ trong nội dung trang.

Không ghi Chrome vào operatingSystem chỉ vì ứng dụng chạy trên Chrome.

### 4.4. Ghi phiên bản tối thiểu

Nếu app yêu cầu Android 12 trở lên, hãy công bố chính xác điều kiện đó. Không liệt kê mọi phiên bản hệ điều hành từ lịch sử nếu chúng không còn được hỗ trợ.

Phiên bản tối thiểu cần:
- Khớp metadata trong store.
- Khớp tài liệu hỗ trợ.
- Khớp ứng dụng đang phát hành.
- Có ngày hoặc phiên bản xác nhận khi chính sách thay đổi.

### 4.5. Nhiều nền tảng

Nếu app có desktop, mobile và web:
- Liệt kê từng nền tảng thực sự hỗ trợ.
- Mô tả khác biệt tính năng theo nền tảng.
- Dùng URL cài đặt tương ứng khi có.
- Tránh dùng một downloadUrl chung nếu file tải khác nhau.
- Kiểm tra trang localized hoặc store listing riêng nếu mỗi nền tảng có URL riêng.

### 4.6. Không suy diễn tương thích từ thiết bị thử nghiệm

Một ứng dụng mở được trên một thiết bị không chứng minh hỗ trợ toàn bộ phiên bản hệ điều hành. Hãy dựa trên:
- Release support matrix.
- App store listing.
- Tài liệu nhà phát triển.
- Kiểm thử tương thích.
- Chính sách hỗ trợ chính thức.

Không khai báo mọi hệ điều hành nếu chỉ hỗ trợ một số nền tảng.

## 5. Mô tả tính năng bằng featureList và description

Trang ứng dụng nên trình bày rõ chức năng, lợi ích và điều kiện sử dụng. Dữ liệu có cấu trúc phải phản ánh nội dung đó.

### 5.1. Description nên nói điều gì?

Một description tốt nên nêu:
- Tên và loại ứng dụng.
- Vấn đề ứng dụng giải quyết.
- Đối tượng sử dụng.
- Tính năng chính.
- Nền tảng.
- Mô hình cung cấp hoặc giá ở mức khái quát.

Tránh:
- Keyword stuffing.
- Lời quảng cáo không kiểm chứng.
- Tuyên bố tốt nhất hoặc số một không có bằng chứng.
- Nội dung khác với phần hiển thị.
- Liệt kê tính năng không tồn tại.

### 5.2. FeatureList

featureList có thể mô tả các tính năng quan trọng. Ví dụ:
- Quản lý nhiệm vụ theo dự án.
- Phân quyền thành viên.
- Báo cáo tiến độ.
- Đồng bộ dữ liệu giữa thiết bị.
- Xuất dữ liệu CSV.

Danh sách phải cụ thể và có thể xác minh. Không lặp từ khóa hoặc đưa lợi ích mơ hồ như tăng hiệu quả 500% nếu không có bằng chứng.

### 5.3. Tính năng theo gói

Nếu một tính năng chỉ có ở gói Enterprise, cần thể hiện rõ:
- Gói nào có tính năng.
- Điều kiện người dùng.
- Có cần add-on hay không.
- Giới hạn số lượng hoặc dung lượng.
- Khu vực hoặc nền tảng hỗ trợ.

Không mô tả tính năng trả phí như có sẵn cho mọi người dùng miễn phí.

### 5.4. Screenshot và hình ảnh

screenshot có thể cung cấp hình ảnh đại diện cho giao diện phần mềm. Hình ảnh nên:
- Là screenshot thật của ứng dụng.
- Thể hiện đúng phiên bản hoặc nền tảng.
- Không chỉnh sửa gây hiểu lầm.
- Có URL truy cập được.
- Phù hợp với nội dung trang.

Không dùng hình quảng cáo không phải giao diện app để giả làm screenshot.

## 6. Chọn mô hình giá và biểu diễn offers

Giá là phần cần độ chính xác cao vì ứng dụng có thể miễn phí, freemium, mua một lần, đăng ký định kỳ hoặc tính theo người dùng.

### 6.1. Ứng dụng miễn phí

Nếu ứng dụng thực sự miễn phí và không cần thanh toán để sử dụng, có thể biểu diễn giá là 0 trong Offer.

~~~json
{
  "@type": "Offer",
  "price": "0",
  "priceCurrency": "USD"
}
~~~

Đơn vị tiền tệ trong ví dụ chỉ minh họa. Nếu trang cung cấp theo thị trường khác, phải dùng mã tiền tệ và điều kiện giá phù hợp với trang đó.

Không dùng price 0 nếu người dùng phải trả tiền để dùng tính năng cốt lõi hoặc bắt buộc mua license.

### 6.2. Freemium

Freemium thường có:
- Gói miễn phí.
- Gói trả phí.
- Tính năng giới hạn theo gói.
- Có thể có mua trong ứng dụng.

Cần phân biệt giá tải/cài đặt với giá sử dụng đầy đủ. Nếu tải app miễn phí nhưng tính năng nâng cao cần thuê bao, không mô tả toàn bộ ứng dụng là miễn phí hoàn toàn.

Trang cần giải thích:
- Nội dung nào miễn phí.
- Giới hạn của gói miễn phí.
- Tính năng nào cần trả phí.
- Cách nâng cấp.
- Có tự động gia hạn hay không.

Nếu đánh dấu nhiều Offer, mỗi offer phải tương ứng một gói thật và có thông tin giá công khai. Không tạo nhiều Offer chỉ để lấp dữ liệu.

### 6.3. Mua một lần

Với license mua một lần:
- price là số tiền phải trả.
- priceCurrency là mã tiền tệ ISO 4217.
- Nội dung cần nói rõ license áp dụng cho phiên bản nào.
- Nêu rõ thời hạn sử dụng nếu license có giới hạn.
- Nêu điều kiện cập nhật và hỗ trợ nếu quan trọng.

Không dùng giá khuyến mại tạm thời làm giá thường xuyên nếu trang không hiển thị điều kiện khuyến mại rõ ràng.

### 6.4. Thuê bao theo tháng hoặc năm

Với subscription:
- Nêu giá và chu kỳ thanh toán.
- Phân biệt giá theo tháng với giá thanh toán theo năm.
- Nêu giá theo người dùng, workspace hoặc dung lượng nếu áp dụng.
- Nêu thời gian dùng thử và thời điểm bắt đầu thu phí.
- Nêu điều kiện tự động gia hạn.
- Nêu thuế hoặc phí phát sinh nếu trang có công bố.

Offer.price chỉ nên thể hiện một mức giá có ý nghĩa và được công bố rõ. Có thể bổ sung mô tả về chu kỳ thanh toán trong nội dung và trường mô tả phù hợp. Không biến giá tháng thành giá năm hoặc bỏ điều kiện mỗi người dùng.

### 6.5. Giá theo bậc hoặc theo số lượng

Nếu có nhiều gói:
- Basic.
- Pro.
- Business.
- Enterprise.

Có thể mô tả các Offer riêng nếu trang thực sự công bố các mức giá. Cần phân biệt:
- Giá theo tài khoản.
- Giá theo người dùng.
- Giá theo workspace.
- Giá theo dung lượng.
- Giá tùy chỉnh theo báo giá.

Nếu Enterprise chỉ có giá liên hệ, không tự gán một mức giá giả. Có thể mô tả rõ liên hệ để nhận báo giá trên trang và không tạo Offer với giá bịa.

### 6.6. Dùng thử miễn phí

Nếu có free trial:
- Nêu số ngày dùng thử.
- Nêu tính năng được mở.
- Nêu có yêu cầu thẻ thanh toán hay không.
- Nêu ngày bắt đầu thu phí.
- Nêu cách hủy.

Không khai báo price 0 như giá lâu dài nếu đó chỉ là giai đoạn dùng thử trước khi tự động thu phí. Nếu có Offer dùng thử riêng, mô tả điều kiện rõ và bảo đảm giá không gây hiểu lầm.

### 6.7. Giá theo thị trường và tiền tệ

Giá có thể khác nhau theo quốc gia. Khi đó:
- Dùng trang localized phù hợp.
- Khai báo priceCurrency đúng.
- Giá khớp với nội dung hiển thị cho thị trường.
- Không lấy giá USD rồi gắn nhãn VND.
- Không đưa mức giá nội bộ hoặc chưa công bố.
- Kiểm tra thuế và phí theo cách trang thể hiện.

### 6.8. Khi không có giá công khai

Nếu giá chỉ được báo theo yêu cầu hoặc phụ thuộc cấu hình, không nên tự tạo một con số. Hãy mô tả mô hình liên hệ/báo giá trong nội dung và chỉ dùng Offer khi có dữ liệu phù hợp với ngữ nghĩa và yêu cầu công cụ.

## 7. Review và aggregateRating: chỉ dùng dữ liệu thật

Google có thể yêu cầu review hoặc aggregateRating cho điều kiện hiển thị Software App rich result theo tài liệu hiện hành. Đây là điểm cần phân biệt rõ: Schema.org cho phép mô tả ứng dụng, nhưng khả năng đủ điều kiện rich result còn phụ thuộc các thuộc tính và chính sách riêng của Google.

### 7.1. Review

review mô tả một bài đánh giá cụ thể. Cần có:
- Nội dung đánh giá thực.
- Tác giả hoặc thông tin tác giả phù hợp.
- Điểm đánh giá nếu có.
- Ngày xuất bản khi có.
- Ứng dụng được đánh giá.
- Nội dung đánh giá hiển thị trên trang.

Không tự tạo đánh giá giả, không viết một đoạn marketing rồi gắn nó thành review của người dùng.

### 7.2. AggregateRating

aggregateRating mô tả điểm tổng hợp từ nhiều đánh giá. Các trường thường dùng:
- ratingValue.
- ratingCount hoặc reviewCount.
- bestRating.
- worstRating.

Ví dụ minh họa:

~~~json
{
  "@type": "AggregateRating",
  "ratingValue": "4.6",
  "ratingCount": "1250",
  "bestRating": "5",
  "worstRating": "1"
}
~~~

Các con số chỉ là ví dụ cấu trúc, không phải dữ liệu để sao chép. Chỉ dùng số liệu thật, có thể kiểm chứng và hiển thị trên trang. Nếu không có đánh giá thật, bỏ thuộc tính này.

### 7.3. Phân biệt ratingCount và reviewCount

- ratingCount: tổng số lượt chấm điểm.
- reviewCount: số bài review có nội dung.

Hai con số có thể khác nhau. Không dùng một con số cho cả hai nếu hệ thống không đo như vậy.

### 7.4. Không tổng hợp rating không có căn cứ

Không tự cộng điểm từ:
- Nhiều nền tảng khác nhau mà không có phương pháp rõ.
- Review trên website của bên thứ ba.
- Số lượt tải.
- Lượt thích mạng xã hội.
- Đánh giá của nhân viên nội bộ.
- Điểm do đội marketing tự đặt.

Nếu lấy dữ liệu từ nền tảng khác, cần có quyền sử dụng, phương pháp tổng hợp minh bạch và nội dung hiển thị phù hợp. Tuân thủ chính sách review snippet và các quy định liên quan.

### 7.5. Không ẩn rating trong JSON-LD

Nếu người dùng không nhìn thấy điểm đánh giá trên trang, không nên chỉ đưa rating vào JSON-LD. Dữ liệu đánh dấu phải phản ánh nội dung mà trang cung cấp. Nếu điểm chỉ có trong app store nhưng không hiển thị trên trang, cần cân nhắc liệu có thể đánh dấu hay không theo hướng dẫn Google và chính sách nguồn dữ liệu.

## 8. Các thuộc tính nên cân nhắc cho SoftwareApplication

Không cần khai báo tất cả trường. Hãy ưu tiên thuộc tính mô tả rõ thực thể và có dữ liệu thực.

| Thuộc tính | Mục đích | Khi nên dùng |
|---|---|---|
| name | Tên ứng dụng | Luôn cần tên chính xác |
| description | Mô tả ứng dụng | Có mô tả ngắn, đúng nội dung |
| applicationCategory | Nhóm ứng dụng | Có thể xác định nhóm chức năng |
| operatingSystem | Hệ điều hành hỗ trợ | Có danh sách hỗ trợ rõ |
| offers | Giá/chào bán | Có giá hoặc offer thực |
| aggregateRating | Điểm tổng hợp | Có dữ liệu rating thật |
| review | Review cụ thể | Có bài đánh giá hiển thị |
| softwareVersion | Phiên bản | Có phiên bản hiện hành |
| downloadUrl | URL tải | Có file tải công khai |
| installUrl | URL cài đặt | Có trang cài đặt phù hợp |
| screenshot | Ảnh chụp app | Có screenshot thật |
| featureList | Danh sách tính năng | Có danh sách rõ và xác minh được |
| softwareRequirements | Yêu cầu phần mềm | Có yêu cầu tương thích cụ thể |
| url | URL chính của ứng dụng | Có URL đại diện ổn định |
| image | Ảnh đại diện | Có hình phù hợp thực thể |

### 8.1. name

Dùng tên sản phẩm/app được công bố chính thức. Không nhồi tên thương hiệu, category, slogan và từ khóa vào một chuỗi dài.

### 8.2. url

Dùng URL trang đại diện cho ứng dụng. Không dùng URL tracking, URL session hoặc URL preview.

### 8.3. operatingSystem

Dùng giá trị thực tế, có thể nêu phiên bản tối thiểu. Nếu có nhiều hệ điều hành, liệt kê các nền tảng được hỗ trợ.

### 8.4. applicationCategory

Dùng nhóm chức năng phù hợp với vocabulary. Không tạo category không tồn tại hoặc quá cụ thể đến mức không phản ánh nhóm ứng dụng.

### 8.5. offers

Offer mô tả một điều kiện cung cấp hoặc giá. Cần đồng bộ với bảng giá trên trang và điều kiện mua.

### 8.6. downloadUrl và installUrl

Chỉ dùng nếu thực sự có URL tải hoặc cài đặt:
- downloadUrl có thể trỏ đến file hoặc tài nguyên tải hợp lệ.
- installUrl có thể trỏ đến trang cài đặt hoặc nguồn phân phối.

Nếu ứng dụng chỉ chạy trên web và không có file tải, không tạo downloadUrl giả. Có thể dùng URL trang đăng ký hoặc mở ứng dụng trong nội dung phù hợp, nhưng không gán nhầm thuộc tính.

### 8.7. softwareVersion

Dùng phiên bản hiện tại có thể xác minh. Nếu phần mềm là SaaS được cập nhật liên tục và không công bố số phiên bản, có thể bỏ trường này.

### 8.8. screenshot

Dùng ảnh chụp giao diện thật. Nếu mỗi nền tảng có giao diện khác nhau, có thể cung cấp nhiều screenshot tương ứng. Không dùng ảnh mockup không phản ánh ứng dụng đang hoạt động.

## 9. Cấu trúc JSON-LD cho trang SoftwareApplication

JSON-LD là định dạng thuận tiện để nhúng dữ liệu có cấu trúc trong trang. Có thể đặt trong thẻ script type application/ld+json.

### 9.1. Ví dụ ứng dụng miễn phí

Ví dụ dưới đây minh họa một ứng dụng quản lý nhiệm vụ miễn phí. Tên, domain, mô tả và dữ liệu là giả định để học cấu trúc:

~~~html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "SoftwareApplication",
  "name": "TaskFlow",
  "description": "Ứng dụng quản lý nhiệm vụ và tiến độ dự án cho nhóm nhỏ.",
  "url": "https://www.example.com/taskflow/",
  "applicationCategory": "BusinessApplication",
  "operatingSystem": "Windows 11, macOS 14+, Android 12+, iOS 17+",
  "offers": {
    "@type": "Offer",
    "price": "0",
    "priceCurrency": "USD"
  },
  "featureList": [
    "Quản lý nhiệm vụ theo dự án",
    "Phân công người phụ trách",
    "Theo dõi tiến độ"
  ]
}
</script>
~~~

Trong ví dụ:
- SoftwareApplication mô tả ứng dụng.
- applicationCategory cho biết nhóm phần mềm.
- operatingSystem liệt kê nền tảng hỗ trợ.
- Offer cho biết giá miễn phí.
- featureList mô tả chức năng.

Nếu ứng dụng có gói trả phí, nội dung phải nói rõ gói miễn phí giới hạn gì. Không để người dùng hiểu rằng toàn bộ tính năng đều miễn phí nếu thực tế không phải vậy.

### 9.2. Ví dụ ứng dụng trả phí một lần

~~~json
{
  "@context": "https://schema.org",
  "@type": "SoftwareApplication",
  "name": "DesignDesk",
  "description": "Phần mềm thiết kế sơ đồ và tài liệu kỹ thuật.",
  "applicationCategory": "DesignApplication",
  "operatingSystem": "Windows 11, macOS 14+",
  "softwareVersion": "3.2",
  "offers": {
    "@type": "Offer",
    "price": "49.00",
    "priceCurrency": "USD",
    "url": "https://www.example.com/designdesk/pricing/"
  }
}
~~~

Giá 49 USD và phiên bản 3.2 chỉ là dữ liệu minh họa. Trong production, phải thay bằng giá, tiền tệ, phiên bản và URL đúng với sản phẩm và thị trường.

### 9.3. Ví dụ ứng dụng có nhiều gói

Nếu trang công khai nhiều gói, có thể mô tả các Offer riêng:

~~~json
{
  "@context": "https://schema.org",
  "@type": "SoftwareApplication",
  "name": "WorkBoard",
  "applicationCategory": "BusinessApplication",
  "operatingSystem": "Any",
  "offers": [
    {
      "@type": "Offer",
      "name": "Starter",
      "price": "0",
      "priceCurrency": "USD",
      "description": "Gói miễn phí với giới hạn tính năng cơ bản."
    },
    {
      "@type": "Offer",
      "name": "Pro",
      "price": "12.00",
      "priceCurrency": "USD",
      "description": "Giá mỗi người dùng mỗi tháng, thanh toán theo năm."
    }
  ]
}
~~~

Đây là ví dụ minh họa. Khi dùng nhiều Offer:
- Mỗi gói phải được công bố trên trang.
- Giá phải khớp điều kiện tính phí.
- Không nhầm giá theo người dùng với giá toàn workspace.
- Nêu rõ chu kỳ thanh toán.
- Không đưa gói Enterprise không có giá thành một mức giá giả.

Nếu công cụ rich result chỉ xử lý một số dạng Offer nhất định, cần tuân thủ tài liệu Google thay vì giả định mọi cấu trúc Schema.org đều được hỗ trợ như nhau.

### 9.4. Ví dụ WebApplication

~~~json
{
  "@context": "https://schema.org",
  "@type": "WebApplication",
  "name": "ReportStudio",
  "description": "Ứng dụng web tạo báo cáo và dashboard dữ liệu.",
  "applicationCategory": "BusinessApplication",
  "operatingSystem": "Any",
  "softwareRequirements": "Trình duyệt hiện đại có hỗ trợ JavaScript và cookie cần thiết.",
  "url": "https://www.example.com/reportstudio/"
}
~~~

WebApplication là subtype của SoftwareApplication. Nếu trang đáp ứng đúng bản chất web app, dùng subtype này có thể diễn đạt rõ hơn. Ví dụ dùng Any chỉ khi ứng dụng thực sự hỗ trợ mọi hệ điều hành có trình duyệt tương thích; nếu không, hãy liệt kê hệ điều hành được hỗ trợ hoặc bỏ trường này. Các yêu cầu trình duyệt cụ thể nằm trong softwareRequirements và nội dung trang.

### 9.5. Ví dụ MobileApplication

~~~json
{
  "@context": "https://schema.org",
  "@type": "MobileApplication",
  "name": "FitTrack",
  "description": "Ứng dụng theo dõi hoạt động thể chất và mục tiêu luyện tập.",
  "applicationCategory": "HealthApplication",
  "operatingSystem": "Android 12+, iOS 17+",
  "installUrl": "https://www.example.com/fittrack/install/",
  "softwareVersion": "2.8"
}
~~~

Các phiên bản hệ điều hành và URL cài đặt chỉ là ví dụ. Không ghi iOS hoặc Android nếu ứng dụng chưa phát hành trên nền tảng đó.

## 10. Đáp ứng điều kiện Software App rich result của Google

Schema.org định nghĩa vocabulary chung. Google chỉ hỗ trợ một tập thuộc tính và quy tắc riêng cho từng loại rich result.

Vì vậy cần phân biệt:
1. JSON-LD có cú pháp hợp lệ.
2. Dữ liệu có ý nghĩa đúng theo Schema.org.
3. Trang đáp ứng yêu cầu và chính sách của Google.
4. Google có thể chọn hiển thị rich result hay không.

Không thể suy ra bước 4 chỉ từ việc validator không báo lỗi.

### 10.1. Các trường Google yêu cầu

Theo tài liệu Software App structured data của Google, cần kiểm tra các trường bắt buộc hiện hành, trong đó có:
- name của ứng dụng.
- offers và offers.price.
- aggregateRating hoặc review theo yêu cầu của loại kết quả.

Tài liệu Google có thể cập nhật. Trước khi phát hành, kiểm tra trực tiếp trang hướng dẫn chính thức để xác nhận required và recommended properties đang áp dụng.

Nếu ứng dụng miễn phí, giá 0 có thể được dùng khi đúng với mô hình cung cấp. Nếu không có review hoặc rating hợp lệ, không tạo dữ liệu giả để vượt qua validator. Trang vẫn có thể có structured data Schema.org hợp lệ nhưng không đủ điều kiện cho rich result tương ứng.

### 10.2. Giá phải rõ và đúng

Google cần giá mà người dùng có thể hiểu từ nội dung trang. Cần:
- Giá khớp trang.
- Đúng tiền tệ.
- Điều kiện giá hiển thị rõ.
- Không đánh dấu giá đã hết hạn.
- Không dùng giá cho nhóm khách hàng khác mà không nêu điều kiện.
- Không dùng giá 0 cho một phần mềm thực tế bắt buộc trả phí.

### 10.3. Rating và review phải đáp ứng chính sách

- Rating phải dựa trên đánh giá thật.
- Review phải hiển thị và có nội dung thực.
- Không tạo rating từ dữ liệu không liên quan.
- Không đánh dấu điểm đánh giá không thể nhìn thấy.
- Không làm sai lệch số lượng đánh giá.
- Không dùng review giả hoặc do doanh nghiệp tự viết như đánh giá người dùng.

Nếu thiếu dữ liệu hợp lệ, bỏ thuộc tính và chấp nhận rằng trang có thể không đủ điều kiện rich result.

### 10.4. Nội dung phải đại diện cho ứng dụng

Trang cần mô tả chính ứng dụng được đánh dấu. Không dùng schema cho:
- Ứng dụng không còn tồn tại.
- Ứng dụng chưa phát hành nhưng được trình bày như đang có sẵn.
- Sản phẩm khác có tên tương tự.
- Danh sách nhiều app nhưng đánh dấu một app như toàn bộ trang.
- Một trang dịch vụ không có ứng dụng phần mềm cụ thể.

### 10.5. Không có bảo đảm hiển thị

Ngay cả khi trang hợp lệ:
- Google có thể không hiển thị rich result.
- Giao diện kết quả có thể thay đổi.
- Hiển thị phụ thuộc truy vấn, thiết bị, quốc gia và hệ thống Google.
- Rich result không bảo đảm tăng thứ hạng.
- Dữ liệu có thể cần thời gian để được crawl lại.

Structured data giúp Google hiểu nội dung và có thể hỗ trợ hiển thị nâng cao khi đủ điều kiện; nó không phải công cụ bảo đảm ranking.

## 11. Kết hợp SoftwareApplication với các thực thể khác

Một trang ứng dụng có thể chứa nhiều thực thể liên quan. Nên mô tả đúng vai trò từng thực thể, tránh gộp mọi thứ vào một object.

### 11.1. Organization

Organization mô tả đơn vị phát triển hoặc phát hành ứng dụng. Có thể dùng publisher hoặc các liên kết phù hợp để thể hiện quan hệ nếu dữ liệu trang hỗ trợ.

Không gán tổ chức phát hành là nhà phát triển nếu hai bên khác nhau. Cần phân biệt:
- Developer.
- Publisher.
- Reseller.
- Service provider.
- Owner.

### 11.2. Offer

Offer mô tả điều kiện cung cấp hoặc giá của ứng dụng. Nếu trang có nhiều gói, mỗi gói có thể là một Offer riêng. Cần xác định rõ gói nào đang được mô tả và điều kiện áp dụng.

### 11.3. Review và AggregateRating

Review là một đánh giá cụ thể. AggregateRating là tổng hợp nhiều đánh giá. Không gộp hai kiểu dữ liệu hoặc số liệu nếu nguồn và phương pháp khác nhau.

### 11.4. VideoObject

Nếu trang có video demo ứng dụng, VideoObject có thể mô tả video riêng khi nội dung đáp ứng yêu cầu. Không đưa URL video vào trường screenshot hoặc downloadUrl.

### 11.5. BreadcrumbList

BreadcrumbList mô tả đường dẫn phân cấp của trang. Nó giúp biểu diễn cấu trúc website, độc lập với SoftwareApplication.

### 11.6. WebPage và mainEntity

Có thể dùng WebPage để mô tả trang và liên kết thực thể SoftwareApplication là nội dung chính. Cách tổ chức bằng @graph có thể giúp tách thực thể trang, tổ chức, breadcrumb và ứng dụng.

Ví dụ khái quát:

~~~json
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "WebPage",
      "@id": "https://www.example.com/taskflow/#webpage",
      "url": "https://www.example.com/taskflow/",
      "mainEntity": {
        "@id": "https://www.example.com/taskflow/#software"
      }
    },
    {
      "@type": "SoftwareApplication",
      "@id": "https://www.example.com/taskflow/#software",
      "name": "TaskFlow",
      "applicationCategory": "BusinessApplication",
      "operatingSystem": "Windows 11, macOS 14+, Android 12+, iOS 17+"
    }
  ]
}
~~~

@id giúp liên kết các node trong cùng đồ thị. URL và tên trong ví dụ là dữ liệu giả định. Không tạo nhiều node có cùng tên nhưng ID khác nhau nếu chúng mô tả cùng một ứng dụng mà không có lý do.

## 12. Tổ chức dữ liệu theo từng nền tảng và phiên bản

Ứng dụng đa nền tảng có thể có khác biệt về tính năng, giá và phiên bản. Cần quyết định mức thực thể phù hợp.

### 12.1. Một ứng dụng, nhiều client

Ví dụ một sản phẩm có:
- Web app.
- Android app.
- iOS app.
- Desktop client.

Nếu các client là những cách truy cập cùng một dịch vụ và cùng sản phẩm, có thể mô tả như một SoftwareApplication với operatingSystem liệt kê nền tảng hỗ trợ. Các URL tải/cài đặt riêng có thể được thể hiện ở vị trí phù hợp.

### 12.2. Các ứng dụng khác nhau trong cùng bộ sản phẩm

Nếu công ty có:
- CRM.
- Inventory.
- Accounting.
- Analytics.

Đây có thể là các ứng dụng riêng với tên, tính năng, giá và URL khác nhau. Không nên gom thành một SoftwareApplication duy nhất chỉ vì cùng thuộc một suite.

Có thể liên kết các thực thể qua Organization hoặc cấu trúc nội dung của trang, nhưng từng ứng dụng cần thông tin đúng với chính nó.

### 12.3. Phiên bản khác nhau

Một phiên bản cũ có thể:
- Không còn hỗ trợ.
- Có tính năng khác.
- Chỉ tương thích OS cũ.
- Không còn nhận bản cập nhật.

Không để softwareVersion trên trang giới thiệu phiên bản hiện tại lấy từ dữ liệu cũ. Nếu trang lưu trữ release notes, hãy mô tả phiên bản cụ thể trong nội dung phù hợp.

### 12.4. Ứng dụng có giới hạn theo khu vực

Nếu app chỉ phát hành tại một số quốc gia:
- Nêu thị trường hỗ trợ.
- Dùng trang locale tương ứng.
- Đảm bảo installUrl mở đúng listing.
- Không tuyên bố hỗ trợ toàn cầu nếu chưa có.
- Đồng bộ giá và currency theo vùng.

### 12.5. Ứng dụng đổi tên hoặc được hợp nhất

Khi đổi tên:
- Cập nhật name.
- Giữ URL ổn định nếu có thể.
- Cập nhật store listing.
- Cập nhật logo và screenshot.
- Kiểm tra các bài viết cũ.
- Tránh tạo hai thực thể cho cùng ứng dụng nếu chỉ là đổi tên.

Nếu hai ứng dụng thực sự được hợp nhất, cần xác định URL và thực thể đại diện, đồng thời xử lý redirect và dữ liệu lịch sử phù hợp.

## 13. Đồng bộ nội dung trang với JSON-LD

Structured data không phải một nguồn sự thật độc lập. Nó cần được tạo từ cùng nguồn dữ liệu mà trang hiển thị.

### 13.1. Tạo từ nguồn dữ liệu sản phẩm

Một hệ thống quản lý ứng dụng có thể lưu:
- App ID.
- Tên chính thức.
- Mô tả.
- Category.
- Nền tảng.
- Phiên bản.
- Tính năng.
- Giá.
- Currency.
- URL tải.
- Rating.
- Số đánh giá.
- Trạng thái phát hành.

Template có thể dùng dữ liệu đó để tạo HTML và JSON-LD. Cách này giảm sai lệch giữa nội dung hiển thị và markup.

### 13.2. Không nhập dữ liệu hai lần

Nếu biên tập viên phải nhập giá trong CMS và một lần nữa trong JSON-LD, hai giá trị có thể lệch nhau sau khi cập nhật. Nên dùng cùng nguồn dữ liệu hoặc kiểm tra tự động.

### 13.3. Cập nhật khi giá thay đổi

Khi thay đổi giá:
- Cập nhật bảng giá.
- Cập nhật Offer.
- Cập nhật currency.
- Cập nhật điều kiện billing.
- Xóa giá hết hạn.
- Kiểm tra cache/CDN.
- Kiểm tra structured data sau render.

### 13.4. Cập nhật khi nền tảng thay đổi

Nếu ngừng hỗ trợ Android 10:
- Gỡ Android 10 khỏi operatingSystem nếu không còn tương thích.
- Cập nhật nội dung yêu cầu hệ thống.
- Cập nhật store listing.
- Kiểm tra tài liệu hỗ trợ.
- Kiểm tra phiên bản cũ và mới.

### 13.5. Trạng thái phát hành

Không đánh dấu app đã có sẵn nếu chỉ đang ở waitlist hoặc beta giới hạn. Trang cần thể hiện rõ:
- Available.
- Beta.
- Early access.
- Coming soon.
- Discontinued.

Nếu dùng availability trong Offer, phải chọn giá trị Schema.org phù hợp và phản ánh đúng trạng thái. Không tạo trạng thái giả để làm kết quả trông hấp dẫn.

## 14. Kiểm tra JSON-LD và structured data

Cần kiểm tra cú pháp, vocabulary, yêu cầu Google và nội dung thực tế.

### 14.1. Kiểm tra cú pháp JSON

Các lỗi thường gặp:
- Thiếu dấu phẩy.
- Dư dấu phẩy cuối.
- Dùng dấu nháy đơn.
- Sai kiểu dữ liệu.
- Dùng comment trong JSON.
- Thiếu dấu ngoặc.
- Escape ký tự không đúng.

JSON-LD phải là JSON hợp lệ. Không viết comment trong block production.

### 14.2. Schema Markup Validator

Schema Markup Validator kiểm tra vocabulary Schema.org và cấu trúc dữ liệu. Công cụ có thể phát hiện:
- Thuộc tính không được nhận diện.
- Kiểu dữ liệu không phù hợp.
- Cấu trúc lồng nhau không đúng.
- Các lỗi semantic phổ biến.

Validator Schema.org không chứng minh trang đủ điều kiện rich result của Google.

### 14.3. Google Rich Results Test

Rich Results Test kiểm tra dữ liệu mà Google hỗ trợ cho kết quả nhiều định dạng. Dùng URL live hoặc đoạn code để:
- Xác định loại kết quả được nhận diện.
- Kiểm tra lỗi required property.
- Kiểm tra warning.
- Xem cách công cụ đọc structured data.

Một trang có thể có Schema.org hợp lệ nhưng không được Rich Results Test nhận diện là loại rich result được hỗ trợ. Điều này không đồng nghĩa toàn bộ structured data vô nghĩa.

### 14.4. URL Inspection

Sau khi phát hành:
- Kiểm tra URL live.
- Xem HTML đã render nếu công cụ cung cấp.
- Xác minh JSON-LD xuất hiện trong nội dung Google có thể truy cập.
- Kiểm tra canonical và indexability.
- Yêu cầu crawl lại cho URL quan trọng khi phù hợp.

Live Test thành công không đảm bảo rich result sẽ hiển thị hoặc URL sẽ được index ngay.

### 14.5. Kiểm tra rendered HTML

Nếu JSON-LD được tạo bằng JavaScript:
- Kiểm tra HTML response.
- Kiểm tra DOM sau render.
- Kiểm tra script JSON-LD có xuất hiện không.
- Kiểm tra lỗi JS.
- Kiểm tra nội dung có sẵn khi bot render.
- Ưu tiên xuất JSON-LD từ server khi có thể.

Không tạo JSON-LD chỉ trong thao tác click hoặc sau khi người dùng đăng nhập nếu nội dung cần được công cụ tìm kiếm hiểu như thông tin công khai.

### 14.6. Kiểm tra nhiều URL và template

Không chỉ test một URL mẫu. Cần kiểm tra:
- Trang app miễn phí.
- Trang app trả phí.
- Trang app nhiều gói.
- Trang app đa nền tảng.
- Trang app localized.
- Trang beta hoặc ngừng hỗ trợ.
- Trang không đủ dữ liệu rating.

Các template có thể tạo lỗi lặp lại nếu logic chung sai.

## 15. Những lỗi SoftwareApplication thường gặp

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Dùng SoftwareApplication cho bài viết review | Sai thực thể chính | Dùng Article/Review phù hợp |
| Dùng SoftwareApplication cho dịch vụ tư vấn | Sai bản chất | Dùng Service |
| Dùng MobileApplication cho web responsive | Phân loại sai nền tảng | Dùng WebApplication hoặc SoftwareApplication |
| operatingSystem chứa tên trình duyệt như OS | Metadata thiếu chính xác | Phân biệt OS và browser requirement |
| applicationCategory không đúng chức năng | Phân loại sai | Chọn category theo mục đích chính |
| Price 0 cho app cần trả phí | Thông tin giá gây hiểu lầm | Dùng giá và điều kiện thật |
| Chỉ ghi giá tháng nhưng thu theo năm | Giá không minh bạch | Nêu đơn giá và chu kỳ billing |
| Gộp nhiều gói thành một giá | Người dùng hiểu sai offer | Tạo offer riêng hoặc mô tả rõ |
| Rating tự tạo | Dữ liệu giả | Bỏ rating nếu không có dữ liệu thật |
| Rating không hiển thị trên trang | Không nhất quán | Chỉ đánh dấu dữ liệu người dùng thấy |
| downloadUrl không tồn tại | Link không hợp lệ | Bỏ hoặc cập nhật URL tải thật |
| operatingSystem liệt kê OS cũ không hỗ trợ | Thông tin sai | Đồng bộ support matrix |
| featureList chứa roadmap | Tuyên bố sai trạng thái | Tách tính năng hiện tại và dự kiến |
| JSON-LD khác nội dung HTML | Mất tính nhất quán | Dùng cùng nguồn dữ liệu |
| Chỉ test JSON mà không test rich result | Không biết điều kiện Google | Dùng cả validator và Rich Results Test |
| Coi rich result là bảo đảm ranking | Kỳ vọng sai | Đánh giá markup và ranking riêng |

## 16. Quy trình triển khai SoftwareApplication theo trang

### Bước 1: Xác định thực thể

Đọc trang và xác định nó giới thiệu:
- Một ứng dụng.
- Một dịch vụ.
- Một sản phẩm khác.
- Một bài đánh giá.
- Một danh mục ứng dụng.

Chọn kiểu dữ liệu theo thực thể trung tâm.

### Bước 2: Xác định subtype

Nếu là ứng dụng:
- MobileApplication cho app mobile.
- WebApplication cho app web.
- SoftwareApplication cho phần mềm tổng quát.

Không cần subtype nếu dữ liệu không hỗ trợ.

### Bước 3: Thu thập thông tin xác thực

Tạo bảng dữ liệu:
- Tên.
- Mô tả.
- Category.
- OS/platform.
- Version.
- Feature list.
- Price.
- Currency.
- Billing cycle.
- Trial.
- Download/install URL.
- Rating/review.
- Screenshot.
- Availability.

Nguồn có thể là product owner, tài liệu phát hành, bảng giá và hệ thống store listing. Không tự suy đoán.

### Bước 4: Kiểm tra nội dung hiển thị

Đối chiếu mỗi thuộc tính với nội dung trên trang. Nếu dữ liệu chưa hiển thị hoặc không có căn cứ, quyết định bổ sung nội dung hay bỏ thuộc tính.

### Bước 5: Xây dựng JSON-LD

Dùng một nguồn dữ liệu chuẩn và tạo markup nhất quán. Giữ @id ổn định khi cần liên kết các node.

### Bước 6: Kiểm tra cú pháp và vocabulary

Chạy JSON parser, Schema Markup Validator và kiểm tra trường dữ liệu theo Schema.org.

### Bước 7: Kiểm tra điều kiện Google

Dùng Google Rich Results Test và tài liệu Software App hiện hành. Kiểm tra required/recommended properties và nội dung theo chính sách.

### Bước 8: Kiểm tra URL production

Dùng URL Inspection hoặc phương pháp kiểm tra live để xác minh Google có thể truy cập trang và markup.

### Bước 9: Theo dõi sau phát hành

Theo dõi:
- Structured data errors.
- Trang có đủ điều kiện rich result nếu được báo cáo.
- Search appearance khi có dữ liệu.
- Impressions và clicks.
- Nội dung và giá có thay đổi.
- Các URL có cùng template.

Không coi việc validator pass là kết thúc quá trình. Cần theo dõi thay đổi nội dung và chính sách.

## 17. Ví dụ thực hành: chọn kiểu cho ứng dụng quản lý dự án

Một doanh nghiệp cung cấp ứng dụng WorkBoard. Trang giới thiệu có:
- Workspace quản lý dự án trên web.
- Ứng dụng Android và iOS.
- Gói Starter miễn phí.
- Gói Pro tính phí theo người dùng mỗi tháng, thanh toán năm.
- Gói Enterprise liên hệ báo giá.
- Tính năng phân công nhiệm vụ, timeline, báo cáo và phân quyền.
- Không có dữ liệu rating công khai trên trang.

### 17.1. Xác định kiểu

Thực thể chính là một ứng dụng phần mềm. Có thể chọn SoftwareApplication hoặc WebApplication nếu trang tập trung vào phiên bản chạy trong trình duyệt. Nếu mô tả cùng một sản phẩm đa client, SoftwareApplication tổng quát có thể phù hợp và operatingSystem liệt kê các nền tảng thực tế.

Không dùng Service vì trang đang giới thiệu sản phẩm phần mềm mà khách hàng tự sử dụng.

### 17.2. Phân loại tính năng

Chức năng chính là quản lý công việc và dự án. applicationCategory có thể dùng BusinessApplication nếu phù hợp vocabulary. Các tính năng cụ thể được mô tả trong featureList và nội dung.

### 17.3. Mô tả giá

- Starter: giá 0 nếu đúng là gói miễn phí.
- Pro: cần nêu đơn giá theo người dùng và chu kỳ thanh toán năm.
- Enterprise: không tạo giá giả; nêu liên hệ báo giá trong nội dung.

### 17.4. Rating

Trang không có rating/review công khai, nên không tạo aggregateRating hoặc review. Dù JSON-LD có thể mô tả thực thể ứng dụng, trang có thể không đáp ứng đầy đủ điều kiện rich result nếu Google yêu cầu trường rating/review.

### 17.5. Kiểm tra

- Tên app khớp heading và title.
- Nền tảng khớp tài liệu hỗ trợ.
- Giá và điều kiện khớp bảng giá.
- Không có giá giả cho Enterprise.
- Không tạo rating.
- Rich Results Test và Schema Markup Validator được chạy riêng.
- URL Inspection xác minh trang có thể crawl.

## 18. Ví dụ thực hành: ứng dụng mobile có mua trong ứng dụng

Một ứng dụng học ngoại ngữ được tải miễn phí từ store nhưng có:
- Bài học cơ bản miễn phí.
- Gói Premium thuê bao theo tháng/năm.
- Mua thêm bài học chuyên sâu.
- Hỗ trợ Android và iOS.
- Có đánh giá người dùng hiển thị trên trang.

### 18.1. Xác định bản chất

Đây là MobileApplication nếu trang mô tả ứng dụng mobile. Không dùng SoftwareApplication chỉ vì nó có thể mở trang web giới thiệu.

### 18.2. Xác định giá

Giá tải app bằng 0 không có nghĩa mọi tính năng đều miễn phí. Trang cần giải thích:
- Tải và cài đặt miễn phí.
- Nội dung cơ bản.
- Gói Premium.
- Giá theo chu kỳ.
- Điều kiện gia hạn.
- Mua trong ứng dụng.

Nếu dùng Offer, cần chọn cách mô tả đúng giá và điều kiện công khai. Không đặt giá 0 như giá đầy đủ cho toàn bộ trải nghiệm nếu các tính năng cốt lõi bị khóa sau thanh toán.

### 18.3. Rating

Nếu trang hiển thị đánh giá thật và có dữ liệu tổng hợp chính xác, có thể xem xét aggregateRating theo hướng dẫn Google. Cần giữ số rating, ratingValue và nguồn dữ liệu đồng bộ.

### 18.4. Nền tảng

operatingSystem nên nêu Android và iOS với phiên bản tối thiểu đúng. Không ghi iPadOS nếu app chưa hỗ trợ hoặc chưa được xác minh.

### 18.5. Kiểm tra sau triển khai

- Test URL app.
- Test trang locale nếu có.
- Kiểm tra store links.
- Kiểm tra giá ở từng thị trường.
- Kiểm tra rating và review.
- Kiểm tra rich result eligibility.
- Theo dõi Search Console.

## 19. Checklist chọn SoftwareApplication

### Bản chất trang
- [ ] Trang giới thiệu một ứng dụng cụ thể.
- [ ] Không nhầm với bài viết review hoặc dịch vụ.
- [ ] Chọn SoftwareApplication, WebApplication hoặc MobileApplication đúng bản chất.
- [ ] Không đánh dấu một danh mục nhiều app như một app duy nhất.

### Tính năng và category
- [ ] Tên ứng dụng chính xác.
- [ ] Mô tả đúng chức năng cốt lõi.
- [ ] applicationCategory phản ánh nhóm chính.
- [ ] featureList chỉ chứa tính năng hiện có.
- [ ] Tính năng theo gói được phân biệt rõ.
- [ ] Không nhồi từ khóa hoặc tuyên bố không kiểm chứng.

### Nền tảng
- [ ] operatingSystem liệt kê hệ điều hành được hỗ trợ.
- [ ] Phiên bản tối thiểu chính xác.
- [ ] Phân biệt OS, thiết bị và browser.
- [ ] URL cài đặt/tải đúng nền tảng.
- [ ] Không khai báo khả năng tương thích chưa được xác minh.

### Giá và offer
- [ ] Giá khớp trang.
- [ ] Currency đúng.
- [ ] Gói miễn phí và trả phí được phân biệt.
- [ ] Giá theo người dùng/workspace được nêu rõ.
- [ ] Chu kỳ thanh toán rõ.
- [ ] Free trial và điều kiện tự động gia hạn rõ.
- [ ] Không tạo giá cho gói báo giá riêng.

### Review và rating
- [ ] Rating có dữ liệu thật.
- [ ] ratingValue và ratingCount/reviewCount chính xác.
- [ ] Review hiển thị trên trang.
- [ ] Không dùng rating giả hoặc dữ liệu không có quyền.
- [ ] Nếu thiếu rating/review, không bịa để đủ rich result.

### Kiểm tra kỹ thuật
- [ ] JSON-LD hợp lệ.
- [ ] Schema.org vocabulary đúng.
- [ ] Rich Results Test đã chạy.
- [ ] Nội dung JSON-LD khớp HTML.
- [ ] URL và canonical đúng.
- [ ] Không có duplicate hoặc node xung đột.
- [ ] Đã kiểm tra URL live và theo dõi sau phát hành.

## 20. Tài liệu tham khảo chính thức

- [Google Search Central – Software app structured data](https://developers.google.com/search/docs/appearance/structured-data/software-app): thuộc tính và yêu cầu dành cho Software App rich result.
- [Schema.org – SoftwareApplication](https://schema.org/SoftwareApplication): định nghĩa kiểu SoftwareApplication và các thuộc tính.
- [Schema.org – MobileApplication](https://schema.org/MobileApplication): subtype dành cho ứng dụng di động.
- [Schema.org – WebApplication](https://schema.org/WebApplication): subtype dành cho ứng dụng web.
- [Schema.org – Offer](https://schema.org/Offer): mô tả điều kiện cung cấp và giá.
- [Schema.org – AggregateRating](https://schema.org/AggregateRating): mô tả điểm đánh giá tổng hợp.
- [Google Search Central – General structured data guidelines](https://developers.google.com/search/docs/appearance/structured-data/sd-policies): chính sách chung về dữ liệu có cấu trúc.
- [Google Rich Results Test](https://search.google.com/test/rich-results): kiểm tra khả năng nhận diện kết quả nhiều định dạng.
- [Schema Markup Validator](https://validator.schema.org/): kiểm tra vocabulary và cấu trúc Schema.org.

Chọn SoftwareApplication đúng bắt đầu từ việc xác định trang thực sự giới thiệu ứng dụng nào, ai sử dụng, tính năng gì, chạy trên nền tảng nào và được cung cấp theo mô hình giá nào. JSON-LD cần phản ánh chính xác các dữ liệu đó và đồng bộ với nội dung người dùng nhìn thấy. Kiểm tra Schema.org, yêu cầu rich result của Google và chính sách dữ liệu là các bước riêng; không được tạo rating, giá hoặc khả năng tương thích giả chỉ để đạt trạng thái hợp lệ.
