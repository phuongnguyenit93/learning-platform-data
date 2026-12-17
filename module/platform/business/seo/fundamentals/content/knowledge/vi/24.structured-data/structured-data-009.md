# Kiểm tra Dataset và ImageObject theo nguồn gốc, giấy phép và nội dung hiển thị

Structured data giúp công cụ tìm kiếm hiểu một trang đang mô tả nội dung, thực thể hoặc tài nguyên nào. Với bộ dữ liệu và hình ảnh, khai báo đúng loại dữ liệu mới chỉ là một phần của công việc. Người quản trị còn phải xác minh dữ liệu đến từ đâu, ai tạo hoặc sở hữu, phiên bản nào đang được công bố, giấy phép cho phép sử dụng ra sao và những gì được khai báo trong JSON-LD có khớp với nội dung người dùng nhìn thấy hay không.

Một trang có thể chứa bảng dữ liệu và hình ảnh nhưng không vì thế mà tự động là trang Dataset. Một tệp ảnh có thể được lấy từ nguồn bên ngoài nhưng không đồng nghĩa website có quyền tái sử dụng hoặc cấp phép lại. Nếu metadata ghi sai tác giả, nguồn, quyền sử dụng hoặc URL tài nguyên, website có thể làm người dùng hiểu nhầm, gây rủi ro bản quyền và giảm độ tin cậy của dữ liệu có cấu trúc.

Bài học này tập trung vào hai loại Schema.org là Dataset và ImageObject. Mục tiêu là kiểm tra được chuỗi nguồn gốc, giấy phép, phân phối và nội dung hiển thị; tạo metadata chính xác; sau đó xác minh JSON-LD, trang đích và tài nguyên thực tế nhất quán với nhau.

Sau bài học, bạn có thể:

- Phân biệt Dataset và ImageObject với các loại nội dung khác.
- Xây dựng hồ sơ nguồn gốc (provenance) cho bộ dữ liệu và hình ảnh.
- Phân biệt nguồn cung cấp, tác giả, nhà xuất bản, chủ sở hữu quyền và giấy phép.
- Chọn các thuộc tính Schema.org phù hợp cho Dataset và ImageObject.
- Phân biệt license với acquireLicensePage và creditText.
- Kiểm tra dữ liệu được khai báo có khớp với trang hiển thị và tệp thực tế không.
- Phát hiện giấy phép thiếu, hết hạn, sai phạm vi hoặc không cho phép mục đích sử dụng.
- Kiểm tra JSON-LD, IPTC metadata, URL tài nguyên, crawl và index.
- Thiết lập quy trình audit, phê duyệt và cập nhật metadata theo phiên bản.

## 1. Structured data không thay thế nguồn gốc và quyền sử dụng

Structured data là dữ liệu có cấu trúc được thêm vào trang để mô tả nội dung theo một vocabulary như Schema.org. Công cụ tìm kiếm có thể dùng dữ liệu này để hiểu các thuộc tính của trang và một số tính năng tìm kiếm có thể sử dụng nó.

Tuy nhiên, JSON-LD không chứng minh rằng thông tin là đúng, hình ảnh được cấp phép hoặc bộ dữ liệu có nguồn đáng tin. Một thuộc tính license được khai báo không tự tạo ra quyền sử dụng. Một trường creator không chứng minh người được nêu tên thực sự tạo ra tài nguyên.

Vì vậy, cần tách ba lớp kiểm tra:

| Lớp | Câu hỏi | Bằng chứng |
|---|---|---|
| Provenance | Tài nguyên đến từ đâu, ai tạo, ai cung cấp và đã thay đổi thế nào? | URL nguồn, hồ sơ nhận dữ liệu, phiên bản, lịch sử xử lý |
| Rights and license | Website có quyền lưu trữ, hiển thị, phân phối hoặc chỉnh sửa không? | Điều khoản giấy phép, hợp đồng, văn bản cho phép, quyền tác giả |
| Structured data and display | Metadata có mô tả đúng tài nguyên và nội dung người dùng thấy không? | JSON-LD, IPTC, trang hiển thị, tệp tải xuống và URL |

Ba lớp cần hỗ trợ lẫn nhau. Nếu nguồn gốc chưa rõ hoặc giấy phép chưa được xác minh, không nên điền một giá trị có vẻ hợp lý vào JSON-LD để hoàn tất checklist.

### Không phải mọi bảng dữ liệu đều là Dataset

Dataset phù hợp khi trang mô tả một tập dữ liệu có thể nhận diện, có nội dung hoặc phân phối cụ thể, có ngữ cảnh về nguồn gốc, phạm vi và cách sử dụng. Một bảng HTML ngắn được viết để minh họa trong bài blog không nhất thiết là một Dataset độc lập.

### Không phải mọi ảnh đều cần ImageObject riêng

ImageObject mô tả một tài nguyên hình ảnh và các thuộc tính liên quan. Có thể dùng URL ảnh trong thuộc tính image của một nội dung mà không cần tạo một nút ImageObject riêng cho mọi icon hoặc ảnh trang trí. Khi cần mô tả nguồn, tác giả, quyền và thông tin cấp phép của một hình ảnh quan trọng, ImageObject có thể giúp biểu diễn rõ hơn.

## 2. Phân biệt Dataset, ImageObject và các loại liên quan

### Dataset

Dataset mô tả một tập dữ liệu có thể được nhận diện và sử dụng như một đơn vị. Ví dụ:

- Bộ dữ liệu chất lượng không khí theo ngày và khu vực.
- Tập dữ liệu thống kê dân số theo năm.
- Bộ dữ liệu sản phẩm và thuộc tính kỹ thuật.
- Tập dữ liệu nghiên cứu được công bố kèm phương pháp thu thập.
- Dữ liệu mở được cung cấp dưới dạng CSV, JSON, Parquet hoặc định dạng khác.

Trang Dataset nên giúp người dùng hiểu dữ liệu gồm những gì, được thu thập trong khoảng thời gian nào, ở phạm vi nào, bởi ai, theo phương pháp nào và có thể truy cập hoặc tải xuống ra sao.

### ImageObject

ImageObject mô tả một tài nguyên hình ảnh. Các trường có thể giúp nhận diện:

- URL của tệp ảnh.
- Trang chứa hoặc mô tả ảnh.
- Caption và description.
- Creator và credit.
- Copyright notice.
- License và trang hướng dẫn lấy quyền sử dụng.
- Thumbnail và vai trò của ảnh trên trang.

ImageObject hữu ích khi cần mô tả ảnh có nguồn gốc, quyền và thông tin cấp phép cần được trình bày rõ.

### DataDownload

DataDownload mô tả một bản phân phối có thể tải xuống của Dataset. Nó thường được dùng trong thuộc tính distribution để khai báo URL tệp, định dạng và thông tin phân phối.

Ví dụ: một Dataset có thể có bản CSV, JSON và Parquet. Mỗi tệp là một distribution khác nhau, có URL và encoding format riêng.

### DataCatalog

DataCatalog mô tả danh mục chứa các bộ dữ liệu. Một Dataset có thể thuộc về một catalog thông qua thuộc tính phù hợp nếu website thực sự có danh mục dữ liệu.

### Phân biệt bằng ví dụ

| Tình huống | Loại phù hợp có thể dùng | Lưu ý |
|---|---|---|
| Trang giới thiệu bộ dữ liệu và các tệp tải xuống | Dataset | Cần mô tả tập dữ liệu và các distribution |
| Tệp CSV tải xuống của một Dataset | DataDownload trong distribution | contentUrl phải tới đúng tệp |
| Ảnh chụp trạm đo trên trang Dataset | ImageObject hoặc thuộc tính image | Ghi đúng nguồn và quyền ảnh |
| Ảnh minh họa trang trí không có metadata quyền riêng | image URL đơn giản có thể đủ | Không cần tạo markup thừa |
| Bảng số liệu ngắn trong bài viết | Có thể chỉ là nội dung bài | Không gắn Dataset nếu không có một tập dữ liệu độc lập |

## 3. Xây dựng hồ sơ provenance cho Dataset

Provenance là thông tin mô tả nguồn gốc và lịch sử hình thành của dữ liệu. Đây là cơ sở để người dùng đánh giá độ tin cậy, khả năng tái sử dụng và bối cảnh của Dataset.

### Những câu hỏi cần trả lời

- Dữ liệu được thu thập từ nguồn nào?
- Ai trực tiếp tạo hoặc thu thập dữ liệu?
- Tổ chức nào chịu trách nhiệm công bố?
- Dữ liệu gốc được xuất bản khi nào?
- Bộ dữ liệu đã được làm sạch, chuẩn hóa hoặc kết hợp với nguồn khác chưa?
- Phiên bản hiện tại khác phiên bản trước ở điểm nào?
- Phạm vi thời gian và địa lý là gì?
- Phương pháp đo lường hoặc thu thập là gì?
- Các biến, đơn vị và định nghĩa được sử dụng ra sao?
- Có dữ liệu bị thiếu, giới hạn hoặc sai số nào cần công bố?
- Ai chịu trách nhiệm sửa lỗi và cập nhật?

### Hồ sơ provenance nội bộ

Schema.org giúp công bố một phần metadata, nhưng không thay thế hồ sơ quản trị dữ liệu đầy đủ. Có thể duy trì hồ sơ nội bộ gồm:

| Trường | Mục đích |
|---|---|
| Dataset ID | Mã nhận diện ổn định |
| Source title | Tên nguồn dữ liệu |
| Source URL | URL nguồn gốc hoặc trang tải ban đầu |
| Source organization | Đơn vị cung cấp |
| Creator | Cá nhân/tổ chức tạo hoặc thu thập dữ liệu |
| Publisher | Đơn vị chịu trách nhiệm công bố |
| Acquisition date | Ngày nhận hoặc trích xuất dữ liệu |
| Original version | Phiên bản nguồn |
| Published version | Phiên bản website công bố |
| Transformation log | Các bước lọc, làm sạch, chuyển đổi hoặc tổng hợp |
| Methodology | Phương pháp thu thập và xử lý |
| Coverage | Phạm vi thời gian, địa lý và biến số |
| License evidence | URL điều khoản, hợp đồng hoặc giấy phép |
| Attribution | Nội dung ghi công bắt buộc |
| Restrictions | Giới hạn mục đích, phân phối hoặc chỉnh sửa |
| Data owner | Người chịu trách nhiệm nội bộ |
| Last verified | Ngày xác minh gần nhất |

Nếu dữ liệu được tổng hợp từ nhiều nguồn, ghi rõ từng nguồn và phần đóng góp. Không gộp mọi nguồn vào một trường creator nếu điều đó làm sai vai trò của các bên.

### Phân biệt creator, publisher và source

- **Creator:** người hoặc tổ chức tạo ra nội dung/dữ liệu.
- **Publisher:** người hoặc tổ chức chịu trách nhiệm công bố.
- **Source:** nguồn mà dữ liệu được lấy hoặc tham chiếu.
- **Rights holder:** bên nắm giữ quyền đối với dữ liệu hoặc tài sản.

Các vai trò có thể thuộc cùng một tổ chức nhưng không mặc định là một. Ví dụ, một cơ quan có thể thu thập dữ liệu gốc, một trường đại học phân tích và một cổng dữ liệu công bố lại.

### Ghi lại quá trình biến đổi

Nếu website làm sạch, lọc, chuẩn hóa hoặc kết hợp dữ liệu, hãy lưu:

- Các trường bị loại hoặc thêm.
- Quy tắc xử lý giá trị thiếu.
- Cách chuẩn hóa đơn vị và định dạng ngày.
- Cách loại bỏ bản ghi trùng.
- Công thức tổng hợp.
- Phiên bản mã hoặc pipeline xử lý.
- Ngày thực hiện và người phê duyệt.

Điều này giúp người dùng hiểu Dataset đã thay đổi ra sao so với nguồn gốc và giúp nhóm có thể tái tạo phiên bản đã công bố.

## 4. Các thuộc tính Schema.org thường dùng cho Dataset

Không phải mọi thuộc tính đều bắt buộc cho mọi Dataset. Hãy chọn thuộc tính có dữ liệu thật và phù hợp với tài liệu hướng dẫn của nơi tiêu thụ structured data.

| Thuộc tính | Ý nghĩa | Cách kiểm tra |
|---|---|---|
| name | Tên bộ dữ liệu | Khớp tiêu đề trang và tên Dataset |
| description | Mô tả nội dung và mục đích | Nêu dữ liệu gì, phạm vi nào |
| identifier | Mã nhận diện | Ổn định và không nhầm với URL |
| creator | Cá nhân/tổ chức tạo dữ liệu | Có bằng chứng nguồn gốc |
| publisher | Đơn vị công bố | Khớp trang và tổ chức chịu trách nhiệm |
| datePublished | Ngày công bố | Phản ánh lần phát hành |
| dateModified | Ngày sửa đổi | Cập nhật khi dữ liệu thay đổi đáng kể |
| version | Phiên bản Dataset | Phù hợp với file và lịch sử phát hành |
| license | URL giấy phép | Trỏ tới điều khoản áp dụng cho dữ liệu |
| citation | Cách trích dẫn Dataset hoặc nguồn | Có thông tin đủ để ghi nguồn |
| keywords | Từ khóa mô tả | Liên quan thực sự tới nội dung |
| temporalCoverage | Phạm vi thời gian | Ghi khoảng dữ liệu bao phủ |
| spatialCoverage | Phạm vi địa lý | Nêu vùng hoặc địa điểm được đo |
| variableMeasured | Biến hoặc đại lượng được đo | Dùng tên và đơn vị rõ ràng |
| measurementTechnique | Phương pháp đo/thu thập | Mô tả phương pháp thật |
| distribution | Các bản phân phối dữ liệu | Mỗi tệp có URL và định dạng đúng |
| isAccessibleForFree | Có thể truy cập miễn phí không | Khớp điều kiện thực tế |
| conditionsOfAccess | Điều kiện truy cập | Ghi rõ đăng ký, tài khoản hoặc giới hạn |
| includedInDataCatalog | Catalog chứa Dataset | Chỉ khai báo khi có catalog thực |
| image | Ảnh đại diện Dataset | Ảnh có liên quan và quyền sử dụng rõ |

### name và description

Tên nên ngắn gọn nhưng đủ phân biệt Dataset. Description nên mô tả:

- Nội dung và đối tượng dữ liệu.
- Phạm vi thời gian/địa lý.
- Cách thu thập hoặc mục đích sử dụng.
- Các giới hạn quan trọng.

Tránh mô tả chung chung như “Dữ liệu mới nhất” nếu không có thời điểm và phạm vi cụ thể.

### datePublished, dateModified và version

Ba thông tin này có vai trò khác nhau:

- datePublished là ngày phiên bản Dataset được công bố.
- dateModified là ngày nội dung Dataset hoặc metadata được cập nhật đáng kể.
- version nhận diện phiên bản cụ thể.

Không cập nhật dateModified chỉ vì trang được render lại hoặc có thay đổi CSS. Ngày cần phản ánh trạng thái dữ liệu được mô tả.

### temporalCoverage và spatialCoverage

TemporalCoverage cho biết dữ liệu bao phủ thời gian nào. SpatialCoverage cho biết dữ liệu thuộc phạm vi địa lý nào.

Ví dụ:

~~~text
temporalCoverage: 2025-01/2025-12
spatialCoverage: Thành phố Example
~~~

Định dạng thực tế cần phù hợp với dữ liệu và cú pháp được hỗ trợ. Nếu Dataset có nhiều giai đoạn hoặc vùng, mô tả rõ thay vì gộp thành một khoảng dễ gây hiểu nhầm.

### variableMeasured và measurementTechnique

VariableMeasured mô tả các biến hoặc đại lượng trong Dataset. MeasurementTechnique mô tả cách đo hoặc thu thập. Ví dụ, nồng độ PM2.5 đo bằng cảm biến tại các trạm quan trắc có thể cần nêu đơn vị, phương pháp hiệu chuẩn và tần suất lấy mẫu trong trang hiển thị.

### distribution và DataDownload

Mỗi distribution nên mô tả một bản phân phối thực tế:

- URL tệp trực tiếp.
- Định dạng thực tế của tệp.
- Tệp có thể tải được không.
- Tệp có đúng phiên bản và phạm vi như trang mô tả không.

Không khai báo contentUrl trỏ tới trang HTML giới thiệu nếu thuộc tính được dùng để mô tả tệp dữ liệu tải xuống.

## 5. Kiểm tra license của Dataset

License xác định người khác được phép sử dụng dữ liệu trong điều kiện nào. Cần đọc đúng giấy phép áp dụng cho chính Dataset, không suy luận từ việc tệp có thể tải xuống hoặc trang ghi “dữ liệu mở”.

### Những nội dung phải xác minh

- Ai có quyền cấp phép?
- Giấy phép áp dụng cho toàn bộ Dataset hay chỉ một phần?
- Có được sao chép và phân phối lại không?
- Có được sử dụng thương mại không?
- Có được chỉnh sửa, kết hợp hoặc tạo sản phẩm phái sinh không?
- Có yêu cầu ghi công hoặc dẫn nguồn không?
- Có điều khoản chia sẻ tương tự (share-alike) không?
- Có giới hạn khu vực, thời hạn hoặc mục đích sử dụng không?
- Có dữ liệu bên thứ ba nằm trong Dataset không?

### Không đồng nhất public access với public domain

Một Dataset có thể được tải miễn phí nhưng vẫn có điều kiện sử dụng. Dữ liệu công khai không tự động là public domain. Tương tự, ghi tên nguồn không có nghĩa đã có quyền tái phân phối.

### Một số kiểu giấy phép thường gặp

| Loại giấy phép | Điểm cần kiểm tra |
|---|---|
| Creative Commons Attribution (CC BY) | Ghi công theo điều kiện và dẫn tới phiên bản giấy phép cụ thể |
| Creative Commons Attribution-ShareAlike (CC BY-SA) | Ghi công và điều kiện chia sẻ tương tự cho nội dung phái sinh theo phạm vi áp dụng |
| Creative Commons Attribution-NonCommercial (CC BY-NC) | Giới hạn sử dụng phi thương mại |
| Creative Commons Attribution-NoDerivatives (CC BY-ND) | Giới hạn phân phối phiên bản đã chỉnh sửa |
| Open Data Commons | Kiểm tra điều kiện riêng về database rights và attribution |
| Giấy phép riêng của tổ chức | Đọc điều khoản, phạm vi và quyền phân phối cụ thể |
| Không có thông tin giấy phép | Chưa thể kết luận được phép tái sử dụng |

Tên giấy phép chỉ là cách nhận diện nhanh. Luôn đọc đúng văn bản giấy phép và kiểm tra quyền của người cấp phép đối với dữ liệu.

### Dataset tổng hợp từ nhiều nguồn

Nếu Dataset kết hợp dữ liệu từ nhiều tổ chức, từng phần có thể chịu điều kiện khác nhau. Ví dụ:

- Nguồn A cho phép sử dụng thương mại với điều kiện ghi công.
- Nguồn B chỉ cho phép dùng phi thương mại.
- Nguồn C yêu cầu không phân phối lại bản ghi gốc.

Không gắn một giấy phép duy nhất cho toàn bộ Dataset nếu các quyền thành phần không tương thích. Cần phân tách phần dữ liệu, xin quyền bổ sung hoặc công bố rõ giới hạn.

## 6. ImageObject: mô tả hình ảnh và nguồn gốc

ImageObject là loại Schema.org dành cho hình ảnh. Khi dùng để mô tả ảnh có giá trị nội dung hoặc thông tin cấp phép, cần bảo đảm metadata gắn đúng với tệp thực tế.

### Các thuộc tính thường dùng

| Thuộc tính | Ý nghĩa | Kiểm tra |
|---|---|---|
| contentUrl | URL trực tiếp tới tệp ảnh | Trả đúng file ảnh, không phải trang HTML |
| url | URL trang mô tả hoặc ngữ cảnh ảnh | Trỏ tới trang liên quan |
| name | Tên ảnh | Không nhồi từ khóa |
| caption | Chú thích ảnh | Khớp ảnh và ngữ cảnh hiển thị |
| description | Mô tả ảnh | Nêu nội dung thực |
| creator | Người/tổ chức tạo ảnh | Có bằng chứng nguồn |
| creditText | Nội dung ghi công cần hiển thị | Khớp yêu cầu attribution |
| copyrightNotice | Thông báo bản quyền | Chính xác về chủ thể và năm nếu có |
| license | URL điều khoản giấy phép | Trỏ tới trang giấy phép cụ thể |
| acquireLicensePage | Trang hướng dẫn cách xin/mua quyền sử dụng | Không nhầm với trang license terms |
| thumbnailUrl | URL ảnh thu nhỏ | Trả đúng thumbnail |
| representativeOfPage | Ảnh có đại diện cho trang không | Chỉ true khi đúng vai trò |
| uploadDate | Ngày tải lên hoặc công bố theo ngữ cảnh | Không dùng thay ngày chụp nếu khác ý nghĩa |

### contentUrl và url khác nhau

contentUrl nên trỏ trực tiếp tới tài nguyên ảnh, ví dụ tệp JPEG, PNG hoặc WebP. URL có thể trỏ tới trang chứa hoặc mô tả ảnh. Không dùng URL trang HTML làm contentUrl nếu mục tiêu là khai báo tệp ảnh.

### creator, creditText và copyrightNotice

- Creator cho biết ai tạo ảnh.
- CreditText cho biết cách ghi công nên hiển thị.
- CopyrightNotice thể hiện thông báo bản quyền.

Ba trường này không nhất thiết có cùng nội dung. Một nhiếp ảnh gia có thể là creator, một hãng ảnh là rights holder, còn creditText phải ghi cả nhiếp ảnh gia và nguồn theo điều khoản.

### representativeOfPage

Thuộc tính này cho biết hình ảnh có đại diện cho nội dung của trang hay không. Không đánh dấu true cho mọi ảnh chỉ vì ảnh xuất hiện trong HTML. Ảnh đại diện cần thực sự liên quan và phản ánh nội dung chính.

## 7. Phân biệt license và acquireLicensePage

Hai thuộc tính này thường bị nhầm lẫn khi khai báo thông tin cấp phép cho hình ảnh.

### license

License là URL tới trang mô tả điều khoản giấy phép hoặc quyền áp dụng cho ảnh. Ví dụ, một trang giấy phép Creative Commons cụ thể hoặc trang điều khoản của nhà cung cấp ảnh.

### acquireLicensePage

AcquireLicensePage là URL tới trang nơi người dùng có thể tìm hiểu cách xin hoặc mua quyền sử dụng ảnh. Trang này có thể là trang đặt mua, gửi yêu cầu cấp phép hoặc hướng dẫn liên hệ rights holder.

### creditText

CreditText là nội dung ghi công cần hiển thị khi sử dụng ảnh. Nó không thay thế license và cũng không chứng minh đã có quyền sử dụng.

### Ví dụ phân biệt

| Thuộc tính | Ví dụ nội dung | Vai trò |
|---|---|---|
| license | URL giấy phép CC BY 4.0 | Điều khoản sử dụng |
| acquireLicensePage | Trang yêu cầu cấp phép của nhà cung cấp | Cách xin quyền |
| creator | Nguyễn An | Người tạo ảnh |
| creditText | Ảnh: Nguyễn An / Example Data | Cách ghi công |
| copyrightNotice | © 2025 Nguyễn An | Thông báo bản quyền |

Không điền cùng một URL vào mọi trường nếu trang đó không đáp ứng đúng ý nghĩa từng thuộc tính.

### Không tự suy ra giấy phép

Nếu ảnh xuất hiện trên một website, điều đó không có nghĩa ảnh được phép sao chép. Nếu nguồn không nêu license, cần tìm điều khoản, liên hệ chủ sở hữu hoặc thay ảnh bằng tài nguyên có quyền sử dụng rõ ràng.

Nếu không xác minh được quyền, không khai báo license giả định như CC BY hoặc public domain.

## 8. Hồ sơ nguồn gốc và quyền sử dụng cho hình ảnh

Hình ảnh có thể đến từ nhiếp ảnh nội bộ, nhà cung cấp ảnh stock, đối tác, người dùng, cơ quan dữ liệu hoặc nguồn mở. Mỗi nguồn có yêu cầu quyền khác nhau.

### Hồ sơ cần lưu

| Trường | Mục đích |
|---|---|
| Asset ID | Mã ảnh ổn định |
| Original filename | Tên tệp nguồn |
| Source URL | Trang hoặc kho lấy ảnh |
| Creator | Người tạo ảnh |
| Rights holder | Chủ thể nắm quyền |
| Acquisition date | Ngày nhận hoặc tải ảnh |
| License URL | Trang điều khoản |
| Acquisition page | Trang xin/mua quyền nếu có |
| Attribution text | Nội dung ghi công |
| Allowed use | Web, quảng cáo, in ấn, thương mại... |
| Derivative rights | Có được crop, chỉnh màu hoặc tạo biến thể không |
| Territory/duration | Phạm vi và thời hạn quyền |
| Model/property release | Bằng chứng đồng ý của người hoặc chủ thể được chụp khi cần |
| Modification log | Lịch sử chỉnh sửa |
| Published URLs | Các trang sử dụng ảnh |
| Evidence location | Nơi lưu hợp đồng hoặc bằng chứng quyền |
| Last verified | Ngày kiểm tra gần nhất |

### Các câu hỏi về quyền

- Giấy phép có cho phép dùng trên website thương mại không?
- Có cho phép dùng trong quảng cáo trả phí không?
- Có giới hạn số lượt xem, domain hoặc lãnh thổ không?
- Có yêu cầu ghi tên tác giả hoặc nhà cung cấp không?
- Có cho phép crop, chỉnh màu hoặc ghép ảnh không?
- Ảnh có chứa người, logo, tác phẩm hoặc tài sản riêng cần quyền bổ sung không?
- Giấy phép có thời hạn hoặc có thể bị thu hồi không?

Quyền sử dụng hình ảnh có thể bao gồm nhiều lớp. Có license ảnh không nhất thiết đã có model release hoặc quyền dùng thương hiệu xuất hiện trong ảnh.

### Ảnh do người dùng cung cấp

Nếu ảnh được tải lên bởi khách hàng hoặc cộng đồng, cần có cơ chế xác nhận quyền và phạm vi cho phép sử dụng. Điều khoản sử dụng chung không nên được diễn giải quá rộng nếu không có căn cứ rõ. Lưu lại thời điểm, người gửi và nội dung đồng ý theo quy trình của tổ chức.

## 9. Nội dung hiển thị phải khớp với structured data

Structured data mô tả nội dung mà người dùng có thể hiểu và kiểm tra trên trang. Metadata không nên chứa thông tin mâu thuẫn, bị giấu hoặc không có bằng chứng.

### Với Dataset

Trang hiển thị nên có:

- Tên và mô tả Dataset.
- Đơn vị tạo và đơn vị công bố.
- Phạm vi thời gian và địa lý.
- Phương pháp thu thập/đo lường.
- Biến số và đơn vị.
- Ngày công bố, ngày cập nhật và phiên bản.
- Giấy phép và điều kiện truy cập.
- Cách trích dẫn và ghi nguồn.
- Các định dạng tải xuống và mô tả từng file.
- Hạn chế, sai số hoặc lưu ý sử dụng.

Nếu JSON-LD khai báo Dataset miễn phí nhưng trang yêu cầu trả phí mới tải được, metadata không chính xác. Nếu distribution khai báo CSV nhưng URL trả về PDF hoặc trang lỗi, cần sửa.

### Với ImageObject

Trang hiển thị nên có:

- Ảnh đúng với contentUrl.
- Caption hoặc ngữ cảnh mô tả phù hợp.
- Credit theo điều kiện giấy phép.
- Thông tin quyền hoặc liên kết license dễ tìm.
- Không gán creator hoặc copyright holder sai.
- Không đánh dấu ảnh đại diện khi ảnh chỉ mang tính trang trí.

### Không chỉ dựa vào alt text

Alt text hỗ trợ khả năng tiếp cận và mô tả ảnh trong HTML. Nó không thay thế provenance, license hoặc ImageObject. Ngược lại, ImageObject cũng không thay thế alt text phù hợp trên thẻ ảnh khi ảnh truyền tải thông tin.

### Nội dung hiển thị và nội dung tải xuống

Nếu Dataset có file tải xuống, trang cần mô tả rõ file nào chứa dữ liệu nào, phiên bản và định dạng ra sao. Không nên để người dùng tải một file không khớp với tên hoặc phạm vi trong metadata.

## 10. Ví dụ JSON-LD kết hợp Dataset và ImageObject

Ví dụ dưới đây mô tả một Dataset giả định về chất lượng không khí, có file CSV và ảnh đại diện. Tên tổ chức, URL, dữ liệu và giấy phép chỉ nhằm minh họa cấu trúc; dự án thật phải thay bằng thông tin đã xác minh.

~~~json
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Dataset",
      "@id": "https://data.example.org/datasets/air-quality-city-2025/#dataset",
      "url": "https://data.example.org/datasets/air-quality-city-2025/",
      "name": "Bộ dữ liệu chất lượng không khí Thành phố Example năm 2025",
      "description": "Dữ liệu quan trắc PM2.5 và PM10 theo ngày tại các trạm trong Thành phố Example năm 2025.",
      "identifier": "AQ-CITY-2025",
      "creator": {
        "@type": "Organization",
        "name": "Sở Môi trường Thành phố Example"
      },
      "publisher": {
        "@type": "Organization",
        "name": "Cổng dữ liệu Example"
      },
      "datePublished": "2025-02-10",
      "dateModified": "2025-03-01",
      "version": "1.2",
      "license": "https://creativecommons.org/licenses/by/4.0/",
      "citation": "Sở Môi trường Thành phố Example. Bộ dữ liệu chất lượng không khí Thành phố Example năm 2025, phiên bản 1.2.",
      "keywords": [
        "chất lượng không khí",
        "PM2.5",
        "PM10",
        "quan trắc môi trường"
      ],
      "temporalCoverage": "2025-01/2025-12",
      "spatialCoverage": {
        "@type": "Place",
        "name": "Thành phố Example"
      },
      "variableMeasured": [
        "PM2.5 (µg/m³)",
        "PM10 (µg/m³)"
      ],
      "measurementTechnique": "Quan trắc bằng cảm biến tại các trạm đo; phương pháp hiệu chuẩn và xử lý được mô tả trên trang Dataset.",
      "isAccessibleForFree": true,
      "distribution": {
        "@type": "DataDownload",
        "contentUrl": "https://data.example.org/files/air-quality-city-2025.csv",
        "encodingFormat": "text/csv"
      },
      "image": {
        "@id": "https://data.example.org/datasets/air-quality-city-2025/#cover"
      }
    },
    {
      "@type": "ImageObject",
      "@id": "https://data.example.org/datasets/air-quality-city-2025/#cover",
      "contentUrl": "https://cdn.example.org/images/air-quality-monitoring-station.jpg",
      "url": "https://data.example.org/datasets/air-quality-city-2025/",
      "caption": "Trạm quan trắc chất lượng không khí tại Thành phố Example",
      "creator": {
        "@type": "Person",
        "name": "Nguyễn An"
      },
      "creditText": "Ảnh: Nguyễn An / Example Data",
      "copyrightNotice": "© 2025 Nguyễn An",
      "license": "https://creativecommons.org/licenses/by/4.0/",
      "acquireLicensePage": "https://example.org/licensing/air-quality-monitoring-station",
      "representativeOfPage": true
    }
  ]
}
~~~

### Cách đọc ví dụ

- Dataset có URL trang mô tả riêng và mã identifier.
- Creator và publisher được tách biệt.
- Ngày công bố, ngày sửa đổi và version mô tả phiên bản dữ liệu.
- License mô tả điều khoản áp dụng cho Dataset.
- TemporalCoverage, SpatialCoverage và VariableMeasured mô tả phạm vi.
- Distribution trỏ tới file CSV trực tiếp và khai báo định dạng.
- ImageObject có contentUrl trỏ tới tệp ảnh, còn url trỏ tới trang ngữ cảnh.
- License, acquireLicensePage, creator và creditText có ý nghĩa riêng.

Trong triển khai thực tế, cần xác minh URL file có tải được, file thực sự là CSV, giấy phép áp dụng cho cả Dataset và ảnh, và nội dung hiển thị trên trang khớp với các giá trị trong JSON-LD. Nếu giấy phép ảnh khác giấy phép Dataset, phải khai báo riêng cho từng tài nguyên.

## 11. Cấu trúc JSON-LD và cách gắn tài nguyên

JSON-LD thường được đặt trong script type application/ld+json trong HTML. Có thể dùng một node hoặc một graph nhiều node để mô tả quan hệ giữa Dataset và ImageObject.

### @id ổn định

@id giúp nhận diện một node trong graph. Nên dùng URI ổn định, gắn với thực thể hoặc tài nguyên, không tạo ID ngẫu nhiên mỗi lần render.

### URL trang và URL tệp

Phân biệt:

- URL landing page mô tả Dataset.
- URL file dữ liệu tải xuống.
- URL trang mô tả ảnh hoặc ngữ cảnh ảnh.
- URL tệp ảnh thực tế.

Đặt nhầm URL có thể khiến công cụ tìm kiếm hoặc người dùng không truy cập được tài nguyên được mô tả.

### Nhiều distribution

~~~json
{
  "@type": "Dataset",
  "distribution": [
    {
      "@type": "DataDownload",
      "contentUrl": "https://data.example.org/files/dataset.csv",
      "encodingFormat": "text/csv"
    },
    {
      "@type": "DataDownload",
      "contentUrl": "https://data.example.org/files/dataset.json",
      "encodingFormat": "application/json"
    }
  ]
}
~~~

Mỗi URL cần trả đúng file, đúng định dạng và phiên bản. Không khai báo file chưa tồn tại hoặc link tải yêu cầu quyền khác với điều kiện mô tả.

### Tránh nhồi metadata

Chỉ thêm thuộc tính có dữ liệu chính xác và có ích. Các trường trống, giá trị suy đoán hoặc lặp từ khóa không làm structured data tốt hơn.

## 12. IPTC metadata và thông tin quyền của hình ảnh

Ngoài Schema.org, ảnh có thể chứa metadata theo IPTC trong tệp. Các trường này có thể mang thông tin creator, credit, copyright, rights usage terms hoặc web statement of rights tùy định dạng và phần mềm.

### Những thông tin nên đồng bộ

- Creator.
- Credit line.
- Copyright notice.
- Rights usage terms hoặc URL giấy phép.
- URL trang cấp phép khi có.
- Caption và mô tả phù hợp.

### Structured data và IPTC

Nếu website dùng cả JSON-LD và IPTC, hãy bảo đảm các giá trị không mâu thuẫn. Ví dụ:

- JSON-LD ghi creator là tổ chức A nhưng IPTC ghi nhiếp ảnh gia B.
- JSON-LD trỏ tới giấy phép CC BY nhưng IPTC ghi “All rights reserved”.
- Trang hiển thị credit khác với credit bắt buộc.
- Tệp ảnh mới được thay nhưng metadata vẫn giữ quyền của ảnh cũ.

Google Images có thể sử dụng metadata quyền để hiển thị thông tin cấp phép khi đủ điều kiện. Việc khai báo không bảo đảm nhãn cấp phép sẽ xuất hiện; hệ thống cần đọc được metadata và quyết định hiển thị theo quy trình riêng.

### Cập nhật metadata trong quy trình ảnh

Khi xuất bản hoặc thay ảnh:

1. Xác định tệp gốc và nguồn.
2. Kiểm tra quyền và điều khoản.
3. Ghi creator, credit và copyright.
4. Thêm URL license/acquire license page nếu phù hợp.
5. Xuất các biến thể ảnh nhưng giữ metadata quyền cần thiết.
6. Kiểm tra CDN có phục vụ tệp mới và metadata đúng không.
7. Cập nhật ImageObject nếu URL hoặc quyền thay đổi.

## 13. Kiểm tra tính chính xác của giấy phép

Giấy phép cần được kiểm tra theo tài nguyên và mục đích sử dụng. Không dùng một license URL chung cho toàn bộ website nếu ảnh và Dataset có nguồn khác nhau.

### Checklist cho Dataset

- Đã xác định chủ thể có quyền cấp phép chưa?
- License có áp dụng cho toàn bộ bản ghi không?
- Có nguồn thành phần với điều khoản riêng không?
- Có quyền phân phối lại file không?
- Có được dùng thương mại hoặc tạo sản phẩm phái sinh không?
- Attribution có bắt buộc không?
- Điều kiện truy cập có được công bố rõ không?
- License URL có trỏ tới đúng phiên bản không?

### Checklist cho ImageObject

- Creator và rights holder có được xác định không?
- Có bằng chứng mua hoặc nhận quyền sử dụng không?
- Có cho phép sử dụng trên website thương mại không?
- Có cho phép chỉnh sửa, crop hoặc resize không?
- Có yêu cầu credit hoặc copyright notice không?
- Có yêu cầu link về trang license/acquisition không?
- Có thời hạn hoặc giới hạn domain không?
- Có quyền bổ sung cho người, logo hoặc tài sản xuất hiện trong ảnh không?

### Khi license thay đổi

Nếu nhà cung cấp thay điều khoản hoặc quyền sử dụng hết hạn:

- Xác định các trang đang dùng tài nguyên.
- Kiểm tra phiên bản license áp dụng tại thời điểm nhận tài nguyên.
- Xác minh quyền tiếp tục sử dụng theo hợp đồng.
- Thay hoặc gỡ tài nguyên nếu không còn quyền.
- Cập nhật credit, license URL và JSON-LD.
- Xóa cache hoặc bản phân phối cũ khi cần.
- Ghi lại ngày và người phê duyệt.

Không chỉ sửa metadata để che đi việc quyền sử dụng đã hết hạn. Cần xử lý tài nguyên và quyền thực tế.

## 14. Kiểm tra nội dung Dataset và chất lượng dữ liệu

Một Dataset có structured data đúng cú pháp vẫn có thể gây hiểu nhầm nếu dữ liệu thiếu bối cảnh, không cập nhật hoặc không thể tái sử dụng.

### Tính đầy đủ

- Mô tả trường dữ liệu và đơn vị.
- Giải thích giá trị null, missing hoặc mã trạng thái.
- Ghi phạm vi và giới hạn thu thập.
- Công bố tần suất cập nhật.
- Nêu các bước xử lý dữ liệu quan trọng.
- Ghi rõ phần dữ liệu đã ẩn danh hoặc tổng hợp.

### Tính nhất quán

- Tên Dataset trên trang, JSON-LD và file tải xuống khớp nhau.
- Version trong metadata khớp file.
- DateModified phản ánh lần cập nhật dữ liệu.
- License áp dụng cho file phân phối.
- Phạm vi thời gian/địa lý trong mô tả khớp nội dung thực.
- Các biến và đơn vị trong file khớp phần giải thích.

### Tính an toàn và quyền riêng tư

Trước khi công bố Dataset:

- Kiểm tra dữ liệu cá nhân hoặc dữ liệu nhạy cảm.
- Đánh giá khả năng tái nhận diện khi kết hợp nhiều trường.
- Xác minh quyền công bố dữ liệu nguồn.
- Loại bỏ thông tin bí mật hoặc thông tin không được phép phát hành.
- Đảm bảo tệp tải xuống không chứa sheet, metadata hoặc cột ẩn ngoài dự kiến.

Structured data có thể làm Dataset dễ khám phá hơn. Vì vậy, chỉ công bố khi nội dung đã được phép công khai và có quy trình quản lý phù hợp.

## 15. Crawl, index và khả năng truy cập tài nguyên

Structured data chỉ có giá trị khi crawler có thể truy cập trang và đọc nội dung. Tệp tải xuống và hình ảnh cũng cần được phân phối ổn định.

### Trang Dataset

- Trả HTTP 200 khi nội dung tồn tại.
- Không bị noindex ngoài ý muốn.
- Canonical trỏ tới URL trang Dataset chuẩn.
- Có thể crawl và render.
- Nội dung mô tả Dataset hiển thị cho người dùng.
- URL distribution có thể truy cập theo điều kiện đã công bố.
- Sitemap có thể liệt kê URL landing page nếu phù hợp.

### File DataDownload

- URL trả đúng tệp.
- Content-Type phù hợp với định dạng.
- File không bị lỗi hoặc bị thay bằng trang login không được mô tả.
- Kích thước và phiên bản khớp thông tin công bố.
- Nếu cần xác thực hoặc đăng ký, điều kiện truy cập được nói rõ.
- Không đưa dữ liệu riêng tư vào file công khai.

### Hình ảnh

- contentUrl trả đúng file ảnh.
- URL không bị chặn ngoài ý muốn.
- MIME type phù hợp.
- Ảnh có thể tải từ CDN và không trả lỗi.
- Thumbnail và ảnh gốc không bị nhầm.
- License metadata còn đúng sau khi tối ưu hoặc chuyển định dạng.

### Robots và canonical

Không chặn tệp ảnh hoặc tài nguyên cần thiết cho crawler nếu website muốn chúng được khám phá. Canonical của trang Dataset không thay thế việc xác minh URL file. Tệp tải xuống có thể có cách xử lý index riêng; không giả định mọi file phải được index để Dataset page có giá trị.

## 16. Kiểm thử structured data

Kiểm thử cần đi qua nhiều lớp. Một JSON hợp lệ về cú pháp vẫn có thể sai loại, sai URL, sai quyền hoặc không khớp nội dung hiển thị.

### Lớp 1: Cú pháp JSON-LD

- JSON hợp lệ, dấu phẩy và ngoặc đúng.
- @context đúng.
- @type đúng.
- Không có giá trị sai kiểu dữ liệu.
- @id và URL ổn định.

### Lớp 2: Schema.org vocabulary

Dùng Schema.org Validator để kiểm tra type, property và quan hệ. Validator giúp phát hiện thuộc tính không hợp lệ hoặc sai cấu trúc, nhưng không xác minh nguồn gốc hay giấy phép.

### Lớp 3: Hướng dẫn của công cụ tìm kiếm

Google Rich Results Test kiểm tra những loại rich result mà Google hỗ trợ. Không phải mọi loại Schema.org đều có rich result tương ứng. Dataset markup không bảo đảm tạo rich result thông thường; dữ liệu Dataset có thể phục vụ khả năng hiểu và khám phá Dataset theo hệ thống phù hợp. Image license metadata cũng không bảo đảm Google Images sẽ hiển thị nhãn cấp phép.

### Lớp 4: Nội dung và quyền

Đối chiếu:

- JSON-LD với nội dung hiển thị.
- Creator và publisher với hồ sơ nguồn.
- License với điều khoản thật.
- CreditText với attribution bắt buộc.
- contentUrl với tệp thực tế.
- Distribution với định dạng và phiên bản.

### Lớp 5: Crawl và index

Dùng URL Inspection để kiểm tra khả năng truy cập và trạng thái index của trang. Kiểm tra server logs hoặc crawler để xác nhận file và ảnh được tải khi cần.

### Kết quả kiểm thử cần ghi

| Kiểm tra | Kết quả | Bằng chứng |
|---|---|---|
| JSON syntax | PASS/FAIL | Validator output |
| Schema vocabulary | PASS/WARN/FAIL | Schema validator |
| Search feature eligibility | Có/không áp dụng | Tài liệu loại tính năng và test |
| Provenance | PASS/FAIL | Source register |
| License | PASS/FAIL/BLOCKED | License URL, hợp đồng, permission |
| Display consistency | PASS/FAIL | Trang và tệp thực tế |
| Crawl/index | PASS/WARN/FAIL | URL Inspection, crawl/log |

## 17. Các lỗi thường gặp

- **Gắn Dataset cho mọi bảng HTML:** làm sai bản chất và ngữ cảnh dữ liệu.
- **Không có nguồn gốc:** creator hoặc publisher được điền theo suy đoán.
- **Nhầm source với license:** biết nơi lấy dữ liệu không chứng minh quyền tái sử dụng.
- **Nhầm public access với public domain:** tải miễn phí không có nghĩa dùng tự do.
- **Gắn một license cho nhiều nguồn khác điều khoản:** bỏ qua quyền thành phần.
- **Dùng license homepage thay vì phiên bản cụ thể:** khó xác định điều khoản áp dụng.
- **Dùng acquireLicensePage như license:** không phân biệt trang điều khoản và trang xin quyền.
- **Dùng creditText thay giấy phép:** ghi tên tác giả không tự tạo quyền sử dụng.
- **contentUrl trỏ tới trang HTML:** crawler không nhận được tệp ảnh hoặc file dữ liệu.
- **DataDownload khai báo định dạng sai:** metadata nói CSV nhưng URL trả file khác.
- **Dataset version cũ:** file được cập nhật nhưng dateModified/version không đổi.
- **Schema không khớp nội dung hiển thị:** metadata chứa dữ liệu không có trên trang.
- **Ảnh đã thay nhưng metadata cũ:** creator hoặc license không còn đúng.
- **Không kiểm tra IPTC:** metadata quyền trong tệp mâu thuẫn với JSON-LD.
- **Đánh dấu ảnh đại diện sai:** representativeOfPage true cho ảnh trang trí.
- **Nhồi keyword vào name/description:** làm giảm độ rõ và độ tin cậy.
- **Cho rằng có structured data là chắc chắn có rich result:** kỳ vọng sai về khả năng hiển thị.
- **Không kiểm tra quyền riêng tư:** Dataset dễ khám phá nhưng chứa dữ liệu không được phép công bố.

## 18. Quy trình audit Dataset và ImageObject

~~~mermaid
flowchart TD
    A[Chọn Dataset hoặc hình ảnh cần công bố] --> B[Thu thập nguồn gốc và hồ sơ quyền]
    B --> C{Nguồn và giấy phép đã xác minh?}
    C -- Không --> D[Giữ trạng thái chờ, xin quyền hoặc thay tài nguyên]
    C -- Có --> E[Kiểm tra nội dung, phiên bản và phạm vi]
    E --> F[Tạo Dataset/ImageObject metadata]
    F --> G[Đối chiếu JSON-LD với nội dung hiển thị và tệp]
    G --> H[Validate Schema.org và công cụ tìm kiếm phù hợp]
    H --> I[Kiểm tra crawl, index, URL và cache]
    I --> J{Tất cả điều kiện đạt?}
    J -- Không --> K[Sửa metadata, quyền hoặc tài nguyên]
    K --> B
    J -- Có --> L[Phê duyệt và xuất bản]
    L --> M[Theo dõi phiên bản, license và URL]
~~~

### Trước khi xuất bản

1. Xác định Dataset/ImageObject và mục đích công bố.
2. Thu thập URL nguồn, creator, publisher và lịch sử xử lý.
3. Xác minh giấy phép, quyền phân phối và attribution.
4. Kiểm tra dữ liệu, file, ảnh và phiên bản.
5. Viết nội dung hiển thị và metadata.
6. Đối chiếu license của Dataset với license của từng ảnh/tài nguyên.
7. Validate JSON-LD và kiểm tra URL.
8. Phê duyệt bởi người phụ trách dữ liệu hoặc quyền sử dụng.

### Sau khi xuất bản

- Crawl lại trang và tài nguyên.
- Kiểm tra JSON-LD trên HTML thực tế.
- Kiểm tra file tải xuống và ảnh qua CDN.
- Theo dõi thay đổi nguồn hoặc giấy phép.
- Cập nhật dateModified/version khi Dataset thực sự thay đổi.
- Cập nhật creator, credit, license và ImageObject khi ảnh thay đổi.
- Lưu lịch sử và bằng chứng phê duyệt.

## 19. Mẫu audit record

~~~text
ASSET TYPE: Dataset / ImageObject
ASSET ID:
PUBLIC URL:
CONTENT URL:

PROVENANCE
- Source title:
- Source URL:
- Creator:
- Publisher:
- Rights holder:
- Acquisition date:
- Original version:
- Transformation/modification:
- Evidence:

LICENSE & RIGHTS
- License name:
- License URL:
- Acquire license page:
- Attribution/credit:
- Commercial use:
- Derivative/modification rights:
- Redistribution rights:
- Territory/duration:
- Restrictions:
- Verified by/date:

DISPLAY & STRUCTURED DATA
- Name:
- Description/caption:
- Creator:
- Publisher:
- Date/version:
- Distribution/contentUrl:
- Encoding format:
- License:
- CreditText:
- CopyrightNotice:
- Representative image:
- Visible content matches:

TECHNICAL
- HTTP status:
- Content-Type:
- Canonical:
- Robots:
- JSON-LD validation:
- Schema.org validation:
- Search tool test:
- CDN/cache:

DECISION
- PASS / FAIL / BLOCKED:
- Missing evidence:
- Action:
- Owner:
- Review date:
~~~

## 20. Checklist kiểm tra Dataset và ImageObject

- [ ] Đã xác định đúng nội dung là Dataset hay ImageObject.
- [ ] Dataset có trang mô tả với name và description rõ ràng.
- [ ] Creator, publisher và source được phân biệt chính xác.
- [ ] Có hồ sơ provenance và lịch sử biến đổi dữ liệu.
- [ ] Version, datePublished và dateModified khớp trạng thái thực.
- [ ] TemporalCoverage, SpatialCoverage và VariableMeasured có căn cứ.
- [ ] Distribution trỏ tới đúng file và encoding format.
- [ ] License của Dataset đã được xác minh và áp dụng cho dữ liệu được phân phối.
- [ ] Điều kiện truy cập và quyền phân phối được công bố rõ.
- [ ] ImageObject contentUrl trỏ tới tệp ảnh thực tế.
- [ ] Creator, creditText và copyrightNotice chính xác.
- [ ] License và acquireLicensePage được dùng đúng ý nghĩa.
- [ ] Quyền chỉnh sửa, thương mại, lãnh thổ và thời hạn đã được kiểm tra.
- [ ] IPTC metadata và JSON-LD không mâu thuẫn.
- [ ] Nội dung hiển thị khớp với structured data.
- [ ] Không khai báo nguồn, tác giả, license hoặc dữ liệu chưa xác minh.
- [ ] URL, file, ảnh và CDN truy cập được.
- [ ] JSON-LD hợp lệ và được kiểm tra bằng công cụ phù hợp.
- [ ] Không giả định structured data bảo đảm rich result.
- [ ] Có người phê duyệt, hồ sơ bằng chứng và lịch rà soát.

## Ghi nhớ

Dataset mô tả một tập dữ liệu; ImageObject mô tả một tài nguyên hình ảnh. Muốn metadata đáng tin, cần xác minh provenance, creator, publisher, quyền sở hữu và license trước khi khai báo. Với Dataset, chú ý phạm vi, biến đo, phương pháp, phiên bản và các bản phân phối. Với ImageObject, phân biệt contentUrl, license, acquireLicensePage, creator, creditText và copyrightNotice. JSON-LD phải khớp nội dung hiển thị, file tải xuống và metadata IPTC; nguồn gốc không đồng nghĩa với quyền sử dụng, ghi công không thay thế giấy phép, và structured data không bảo đảm rich result. Hãy lưu bằng chứng, kiểm tra crawl và tài nguyên thực tế, phê duyệt trước khi xuất bản và rà soát lại mỗi khi nguồn, phiên bản hoặc quyền sử dụng thay đổi.
