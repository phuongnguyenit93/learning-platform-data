# Nhận diện liên kết quảng cáo, tài trợ và nội dung do người dùng tạo

Không phải mọi backlink đều hình thành theo cùng một cách. Một liên kết có thể được biên tập viên tự nguyện đặt để dẫn người đọc đến nguồn hữu ích; được đặt trong bài quảng cáo có trả phí; xuất hiện vì doanh nghiệp tài trợ một sự kiện; được tạo tự động trong hồ sơ thành viên; hoặc do người dùng đăng trong bình luận và diễn đàn.

Những khác biệt này quan trọng vì liên kết vừa giúp người đọc điều hướng, vừa cung cấp tín hiệu để công cụ tìm kiếm hiểu mối quan hệ giữa các trang. Khi liên kết được tạo hoặc mua chủ yếu nhằm thao túng thứ hạng, website có thể vi phạm chính sách link spam. Khi liên kết có bản chất quảng cáo, tài trợ hoặc affiliate, Google yêu cầu chủ website mô tả đúng mối quan hệ bằng thuộc tính phù hợp. Với liên kết do người dùng tạo, website cần nhận diện nguồn nội dung và kiểm soát spam.

Bài học này hướng dẫn cách phân biệt liên kết biên tập, quảng cáo, tài trợ, affiliate và UGC; đọc các thuộc tính rel; kiểm tra backlink và liên kết đi; quản lý bình luận, diễn đàn và hồ sơ người dùng; xử lý các chương trình tài trợ; và lập quy trình khắc phục rủi ro.

Một điểm cần phân biệt ngay từ đầu: **backlink** là liên kết từ website khác trỏ về website của mình; **outbound link** là liên kết từ website mình trỏ sang website khác. Khi kiểm tra backlink, ta đánh giá quan hệ và bối cảnh trên website nguồn. Khi quản lý outbound link, ta có thể trực tiếp sửa mã HTML, chính sách biên tập và hệ thống kiểm duyệt trên website của mình.

## 1. Vì sao phải phân loại liên kết?

Một liên kết có thể phục vụ nhiều mục đích:

- Giúp độc giả mở rộng thông tin hoặc kiểm chứng nguồn.
- Giới thiệu sản phẩm, dịch vụ hoặc đối tác.
- Quảng bá một thương hiệu trong chiến dịch truyền thông.
- Ghi nhận đơn vị tài trợ cho sự kiện hoặc nghiên cứu.
- Tạo điều kiện để người dùng chia sẻ tài nguyên.
- Cho phép thành viên dẫn nguồn trong diễn đàn hoặc bình luận.
- Đưa người đọc đến trang mua hàng qua chương trình affiliate.

Mục đích thương mại không tự động làm liên kết trở thành vi phạm. Website có thể bán quảng cáo, xuất bản nội dung tài trợ và vận hành chương trình affiliate. Vấn đề SEO phát sinh khi liên kết được trao đổi để truyền tín hiệu xếp hạng mà không được đánh dấu phù hợp, hoặc khi hệ thống tạo liên kết hàng loạt nhằm thao túng kết quả tìm kiếm.

### Phân loại theo quan hệ giữa các bên

| Loại liên kết | Cách hình thành | Tín hiệu cần xem |
|---|---|---|
| Editorial link | Biên tập viên tự chọn để dẫn nguồn hữu ích | Tính độc lập, ngữ cảnh và giá trị cho người đọc |
| Advertisement | Được đặt để quảng bá theo thỏa thuận thương mại | Vị trí quảng cáo, hợp đồng, thanh toán và nhãn quảng cáo |
| Sponsored content | Nội dung được tài trợ toàn bộ hoặc một phần | Bên tài trợ, quyền kiểm soát nội dung và liên kết |
| Affiliate link | Gắn với mã theo dõi hoặc hoa hồng giao dịch | Điều khoản hoa hồng, redirect và disclosure |
| UGC link | Do thành viên hoặc khách truy cập đăng | Tác giả, khu vực nội dung và cơ chế kiểm duyệt |
| Partnership link | Hình thành từ quan hệ đối tác | Mục đích thực, tính độc lập và điều kiện trao đổi |
| Sitewide/template link | Xuất hiện lặp lại trong footer, sidebar hoặc widget | Phạm vi phân phối và lý do đặt liên kết |

Một trang có thể chứa nhiều loại liên kết. Ví dụ bài đánh giá sản phẩm có thể có liên kết biên tập đến tài liệu nhà sản xuất, liên kết affiliate đến cửa hàng và liên kết UGC trong phần bình luận. Không nên gắn một nhãn cho toàn bộ trang rồi bỏ qua từng liên kết.

## 2. Phân biệt liên kết biên tập tự nhiên và liên kết thương mại

Liên kết biên tập tự nhiên thường xuất hiện khi tác giả tự quyết định dẫn đến một nguồn có ích. Không có thỏa thuận trả tiền, tặng hàng hoặc trao đổi quyền lợi để đổi lấy việc đặt link.

Ví dụ:

- Một bài nghiên cứu dẫn đến báo cáo gốc.
- Một bài hướng dẫn trích dẫn tài liệu kỹ thuật.
- Một nhà báo liên kết đến thông báo chính thức của doanh nghiệp.
- Một chuyên gia dẫn đến công cụ hoặc tài nguyên mà họ thấy hữu ích.
- Một bài đánh giá độc lập liên kết đến trang sản phẩm để người đọc tham khảo.

Liên kết thương mại có thể xuất hiện khi có một lợi ích trao đổi:

- Trả tiền để được đặt link.
- Cung cấp sản phẩm hoặc dịch vụ miễn phí để đổi lấy bài viết có link.
- Tài trợ sự kiện và yêu cầu liên kết đến nhà tài trợ.
- Trả hoa hồng cho đơn hàng được giới thiệu.
- Mua vị trí trong bài advertorial hoặc native advertising.
- Cung cấp chiết khấu, chuyến đi hoặc quyền lợi khác với điều kiện có nội dung và liên kết.

### Bảng so sánh

| Tiêu chí | Editorial link | Paid/sponsored link |
|---|---|---|
| Ai quyết định đặt link? | Tác giả/biên tập viên độc lập | Có bên mua, tài trợ hoặc thỏa thuận |
| Có trao đổi lợi ích? | Không phải điều kiện để có link | Có tiền, hàng hóa, dịch vụ hoặc quyền lợi |
| Anchor text | Do tác giả chọn theo ngữ cảnh | Có thể bị yêu cầu theo brief quảng cáo |
| Mục đích chính | Dẫn nguồn hoặc giúp người đọc | Quảng bá, giới thiệu hoặc tạo chuyển đổi |
| Thuộc tính rel | Thường không cần rel đặc biệt | Nên dùng rel="sponsored"; rel="nofollow" vẫn được chấp nhận |
| Công khai với người đọc | Theo ngữ cảnh biên tập | Cần thể hiện rõ nội dung quảng cáo/tài trợ theo yêu cầu áp dụng |

Không thể xác định bản chất chỉ bằng anchor text hoặc thuộc tính rel. Hãy xem cả hợp đồng, trao đổi với publisher, cách bài được giới thiệu và vị trí liên kết.

## 3. Liên kết quảng cáo (advertising links)

Liên kết quảng cáo được đặt để quảng bá sản phẩm, dịch vụ hoặc thương hiệu. Hình thức có thể là banner, text ad, native ad, advertorial, bài giới thiệu hoặc vị trí tài trợ trên một trang.

### Ví dụ

Một website công nghệ bán vị trí quảng cáo trong bài “Top máy lọc nước đáng chú ý”. Nhà bán hàng trả phí để sản phẩm xuất hiện ở vị trí đầu và có liên kết đến trang bán hàng.

Đây là quan hệ thương mại. Nếu liên kết được đặt trong nội dung nhằm quảng cáo, publisher cần đánh dấu liên kết phù hợp để không truyền tín hiệu xếp hạng như một liên kết biên tập tự nhiên.

### Dấu hiệu nhận diện

- Có bảng giá hoặc media kit cho vị trí liên kết.
- Bài được gắn nhãn Quảng cáo, Sponsored hoặc Partner content.
- Publisher gửi báo giá hoặc invoice.
- Nội dung chỉ xuất bản sau khi thanh toán.
- Anchor text hoặc URL được bên mua yêu cầu.
- Bài nằm trong khu vực quảng cáo hoặc trang chiến dịch.
- Có mã chiến dịch, mã affiliate hoặc tracking parameter.

Một số dấu hiệu có thể xuất hiện cả trong nội dung biên tập. Ví dụ bài viết có mã UTM không đủ để kết luận link là paid. Cần xem toàn bộ bối cảnh và thỏa thuận.

### Cách đánh dấu

Với liên kết quảng cáo, Google khuyến nghị dùng:

~~~html
<a href="https://example.com/san-pham/"
   rel="sponsored">Xem sản phẩm</a>
~~~

Nếu hệ thống cũ đang dùng nofollow cho link quảng cáo, Google vẫn chấp nhận cách này. Với triển khai mới, sponsored mô tả mối quan hệ thương mại cụ thể hơn.

## 4. Nội dung tài trợ (sponsored content)

Sponsored content là nội dung được một thương hiệu hoặc tổ chức tài trợ để xuất bản trên website của bên khác. Nội dung có thể do publisher viết, do nhà tài trợ cung cấp hoặc được hai bên phối hợp sản xuất.

Các dạng phổ biến:

- Bài advertorial.
- Bài hướng dẫn có nhà tài trợ.
- Chuyên mục được một thương hiệu tài trợ.
- Video hoặc podcast có nhà tài trợ.
- Báo cáo nghiên cứu do doanh nghiệp tài trợ.
- Bài tổng hợp sản phẩm có vị trí trả phí.
- Nội dung native advertising hòa vào giao diện xuất bản.

### Phân biệt tài trợ và biên tập độc lập

Một bài có tài trợ vẫn có thể hữu ích và được biên tập cẩn thận. Nhưng nếu nhà tài trợ cung cấp quyền lợi để đổi lấy liên kết, liên kết đó cần được đánh dấu là sponsored hoặc nofollow. Chất lượng nội dung không làm thay đổi bản chất của khoản tài trợ.

Ngược lại, một bài viết nhắc đến thương hiệu nhưng không có quan hệ thương mại và được biên tập viên tự quyết định không phải tự động là sponsored.

### Kiểm tra thỏa thuận tài trợ

Trước khi xuất bản, cần xác định:

1. Ai trả tiền hoặc cung cấp quyền lợi?
2. Quyền lợi đổi lấy nội dung, vị trí hay liên kết nào?
3. Nhà tài trợ có quyền duyệt nội dung không?
4. Anchor text và URL do ai chọn?
5. Liên kết có được phép đánh dấu rel="sponsored" không?
6. Nội dung có nhãn tài trợ rõ ràng cho người đọc không?
7. Thời hạn xuất bản và vị trí liên kết là bao lâu?

Không ký thỏa thuận bắt buộc publisher đặt liên kết truyền PageRank mà không cho họ quyền đánh dấu liên kết theo chính sách tìm kiếm.

## 5. Liên kết affiliate và tiếp thị liên kết

Affiliate link là liên kết có mã nhận diện người giới thiệu hoặc mã theo dõi để tính hoa hồng khi người dùng mua hàng, đăng ký hoặc thực hiện một hành động.

Ví dụ:

- Blog đánh giá dẫn đến cửa hàng qua URL tracking.
- Influencer giới thiệu sản phẩm bằng link có mã đối tác.
- Website so sánh giá nhận hoa hồng khi khách hàng mua qua liên kết.
- Nhà xuất bản nội dung nhận commission từ chương trình affiliate.

### Dấu hiệu nhận diện

- URL có affiliate ID hoặc tracking parameter.
- Link đi qua hệ thống redirect của mạng affiliate.
- Có cookie hoặc attribution window.
- Publisher công bố chương trình commission.
- Có mã giảm giá gắn với người giới thiệu.
- Hợp đồng quy định tỷ lệ hoa hồng.

### Thuộc tính rel

Google khuyến nghị dùng sponsored cho liên kết affiliate:

~~~html
<a href="https://shop.example.com/item/?aff_id=publisher01"
   rel="sponsored">Mua tại cửa hàng</a>
~~~

Nếu website có một hệ thống cũ dùng nofollow, thuộc tính đó vẫn được chấp nhận để đánh dấu liên kết thương mại.

### Công khai quan hệ affiliate

Ngoài thuộc tính rel cho công cụ tìm kiếm, nội dung nên giải thích rõ với người đọc rằng website có thể nhận hoa hồng nếu họ mua qua liên kết. Vị trí disclosure cần dễ nhìn, dễ hiểu và tuân thủ quy định quảng cáo/tiếp thị áp dụng tại thị trường.

Không nên dùng một dòng disclosure bị giấu ở cuối trang nếu người đọc cần biết mối quan hệ thương mại trước khi nhấp hoặc ra quyết định.

## 6. Sản phẩm tặng, trải nghiệm miễn phí và review có tài trợ

Một thương hiệu có thể gửi sản phẩm miễn phí cho reviewer, mời tham dự sự kiện, tài trợ chuyến đi hoặc cung cấp dịch vụ để người nhận đánh giá.

Nếu sản phẩm hoặc quyền lợi được cung cấp để đổi lấy nội dung có liên kết, đây là quan hệ thương mại cần được đánh dấu phù hợp.

### Phân biệt các trường hợp

| Tình huống | Cách đánh giá |
|---|---|
| Reviewer tự mua sản phẩm, tự chọn có liên kết hay không | Có thể là biên tập độc lập |
| Hãng gửi sản phẩm miễn phí và yêu cầu bài review có link | Quan hệ có trao đổi lợi ích; cần qualified link |
| Hãng gửi sản phẩm không yêu cầu bài viết, reviewer tự quyết định đề cập | Xem chính sách disclosure và bản chất quan hệ; không tự suy luận chỉ từ việc có sản phẩm |
| Influencer được trả tiền để giới thiệu và gắn link | Paid/sponsored/affiliate tùy thỏa thuận |
| Người dùng mua hàng rồi tự đăng đánh giá | UGC; link trong nội dung do người dùng đăng cần được xử lý theo chính sách UGC |

### Kiểm tra hợp đồng

Hợp đồng hoặc brief cần nêu rõ:

- Sản phẩm/dịch vụ có được cung cấp miễn phí không.
- Có yêu cầu đăng bài hay không.
- Có yêu cầu liên kết không.
- Publisher có được tự chọn anchor text không.
- Liên kết có được đánh dấu sponsored/nofollow không.
- Nội dung có disclosure về tài trợ hay không.

Không biến việc gửi mẫu sản phẩm thành một cách mua backlink không được khai báo.

## 7. Tài trợ sự kiện, học bổng và đối tác

Doanh nghiệp có thể tài trợ hội nghị, cuộc thi, học bổng, nghiên cứu hoặc hoạt động cộng đồng. Website tổ chức có thể đặt logo và liên kết đến nhà tài trợ.

Liên kết này có thể phục vụ người tham dự và giúp công khai đơn vị hỗ trợ. Tuy nhiên, nếu khoản tài trợ được trao đổi để lấy liên kết nhằm truyền tín hiệu xếp hạng, liên kết phải được qualified.

### Những điểm cần xem xét

- Link là phần ghi nhận tài trợ hay là điều kiện SEO trong hợp đồng?
- Có trang sponsor directory được tạo chủ yếu để bán backlink không?
- Có hàng trăm trang sự kiện cùng dùng anchor text tối ưu không?
- Liên kết có giúp người tham dự tìm thông tin về nhà tài trợ không?
- Publisher có quyền sử dụng rel="sponsored" không?

Một trang ghi nhận nhà tài trợ có thể hữu ích cho người đọc. Rủi ro nằm ở việc thiết kế chương trình tài trợ để mua PageRank hoặc phân phối liên kết hàng loạt.

## 8. Guest post và bài viết đóng góp

Guest post có thể là nội dung chuyên môn do khách mời đóng góp. Việc có một liên kết trong bài không tự động là vi phạm. Cần xem bài được tạo ra vì giá trị biên tập hay chủ yếu để đặt liên kết.

### Dấu hiệu rủi ro

- Bài được bán theo gói có backlink.
- Publisher cam kết dofollow.
- Anchor text giàu từ khóa được chỉ định.
- Nội dung có thể đăng trên bất kỳ website nào, không liên quan độc giả.
- Bài được nhân bản trên nhiều domain.
- Link nằm trong author bio hoặc nội dung nhưng không có giá trị tham khảo.
- Nhà xuất bản không kiểm tra nội dung.

Google nêu các bài guest post, advertorial hoặc press release có anchor text tối ưu được phân phối trên quy mô lớn như những ví dụ có thể thuộc link spam nếu nhằm thao túng thứ hạng.

### Quy trình biên tập

Nếu mời chuyên gia đóng góp:

1. Chọn chủ đề phù hợp với độc giả.
2. Kiểm tra năng lực và danh tính tác giả.
3. Biên tập để bảo đảm nội dung có giá trị.
4. Chỉ giữ liên kết thực sự cần cho người đọc.
5. Nếu có trả phí hoặc quyền lợi đổi lấy liên kết, đánh dấu sponsored.
6. Không yêu cầu anchor text tối ưu từ khóa để truyền tín hiệu xếp hạng.
7. Công khai quan hệ tài trợ khi phù hợp.

## 9. Press release và thông cáo báo chí

Thông cáo báo chí được dùng để truyền tải thông tin về sản phẩm, sự kiện, kết quả kinh doanh hoặc thông báo chính thức. Một số dịch vụ phân phối thông cáo có thể thêm liên kết đến website của doanh nghiệp.

Cần phân biệt:

- Liên kết trong thông cáo được phân phối hàng loạt để thao túng thứ hạng.
- Liên kết trong bài báo do phóng viên tự chọn để dẫn đến nguồn thông tin.
- Liên kết đến tài liệu chính thức nhằm giúp độc giả xác minh thông tin.

Nếu doanh nghiệp mua gói phân phối có liên kết quảng cáo hoặc yêu cầu anchor text giàu từ khóa, cần yêu cầu publisher qualified link phù hợp. Nếu một nhà báo độc lập viết bài và tự dẫn nguồn, đó có thể là editorial link.

Không dùng press release như hệ thống phát backlink hàng loạt.

## 10. Link exchange và quan hệ đối tác

Một số website trao đổi liên kết để giới thiệu đối tác. Trao đổi có chọn lọc, có lý do cho người dùng có thể khác với chương trình trao đổi liên kết quy mô lớn nhằm thao túng thứ hạng.

### Dấu hiệu excessive link exchange

- Hai bên bắt buộc đặt link qua lại.
- Nhiều website cùng tham gia mạng trao đổi.
- Trang đối tác chỉ tồn tại để chứa backlink.
- Anchor text được tối ưu từ khóa.
- Nội dung không liên quan.
- Liên kết được phân phối trên footer hoặc sidebar toàn website.
- Số lượng link tăng nhanh theo chiến dịch mà không có lý do biên tập.

Nếu một đối tác thực sự cung cấp dịch vụ liên quan, liên kết có thể hữu ích cho khách hàng. Nhưng không nên thiết kế thỏa thuận chỉ nhằm trao đổi PageRank.

## 11. Nhận diện link spam theo chính sách Google

Google định nghĩa link spam là hành vi tạo liên kết đến hoặc từ website chủ yếu để thao túng thứ hạng tìm kiếm.

Các ví dụ Google nêu gồm:

- Mua hoặc bán liên kết để thao túng thứ hạng.
- Đổi tiền, hàng hóa hoặc dịch vụ lấy link.
- Gửi sản phẩm để đổi lấy bài viết và link.
- Trao đổi liên kết quá mức.
- Dùng công cụ hoặc dịch vụ tự động tạo link.
- Bắt buộc đặt link trong hợp đồng mà không cho bên xuất bản quyền qualified link.
- Quảng cáo text link không chặn tín hiệu xếp hạng.
- Advertorial/native advertising có link truyền ranking credit.
- Guest post hoặc press release phân phối rộng với anchor text tối ưu.
- Link trong widget chất lượng thấp phân phối trên nhiều site.
- Link sitewide ở footer/template trên nhiều website.
- Link bình luận diễn đàn có anchor text tối ưu.
- Nội dung giá trị thấp được tạo chủ yếu để thao túng liên kết.

Không phải mọi link từ một domain yếu hoặc mọi anchor text có từ khóa đều là vi phạm. Cần xem cách link được tạo, mục đích và mối quan hệ thương mại.

## 12. Thuộc tính rel trong HTML

Thuộc tính rel mô tả mối quan hệ giữa trang hiện tại và trang được liên kết. Với các liên kết thương mại hoặc do người dùng tạo, ba giá trị quan trọng là sponsored, ugc và nofollow.

| Giá trị | Dùng cho | Ý nghĩa |
|---|---|---|
| sponsored | Quảng cáo, tài trợ, affiliate và paid placement | Cho Google biết liên kết có quan hệ thương mại |
| ugc | Liên kết trong nội dung do người dùng tạo | Cho Google biết liên kết do người dùng đăng |
| nofollow | Khi không muốn liên kết được xem như một liên kết thông thường và không có giá trị sponsored/ugc cụ thể phù hợp | Cho biết website không muốn liên kết được liên kết/ghi nhận theo cách thông thường |

Với liên kết biên tập thông thường mà website tin cậy, không cần thêm rel đặc biệt.

### rel="sponsored"

Dùng cho quảng cáo, paid placement và liên kết có quan hệ tài trợ.

~~~html
<a href="https://partner.example.com/"
   rel="sponsored">Tìm hiểu về đối tác</a>
~~~

### rel="ugc"

Dùng cho link do người dùng tạo, chẳng hạn trong bình luận và bài đăng diễn đàn.

~~~html
<a href="https://resource.example.com/"
   rel="ugc">Nguồn do thành viên chia sẻ</a>
~~~

### rel="nofollow"

Dùng khi các giá trị khác không phù hợp và website không muốn liên kết trang đích với website mình theo cách thông thường.

~~~html
<a href="https://unknown.example.com/"
   rel="nofollow">Trang tham khảo bên ngoài</a>
~~~

Không dùng nofollow thay thế mọi biện pháp kiểm duyệt. Thuộc tính này không ngăn người dùng đăng nội dung xấu, không bảo vệ website khỏi malware và không thay thế chính sách moderation.

## 13. Có thể kết hợp nhiều giá trị rel

Google cho phép chỉ định nhiều giá trị rel, phân tách bằng dấu cách hoặc dấu phẩy.

Ví dụ, link do người dùng đăng nhưng website không tin cậy nguồn có thể dùng:

~~~html
<a href="https://unknown.example.com/"
   rel="ugc nofollow">Liên kết do thành viên chia sẻ</a>
~~~

Nếu một link vừa nằm trong nội dung UGC vừa được tài trợ, cần mô tả đúng cả hai quan hệ nếu phù hợp:

~~~html
<a href="https://brand.example.com/"
   rel="sponsored ugc">Nội dung do thành viên đăng theo chương trình tài trợ</a>
~~~

Không cần thêm mọi thuộc tính vào mọi link. Hãy chọn những giá trị phản ánh đúng mối quan hệ thực tế.

### rel không phải chỉ thị tuyệt đối về crawl/index

Các giá trị rel này là tín hiệu về mối quan hệ của liên kết. Google nói các link được đánh dấu như vậy thường không được theo dõi theo cách liên kết thông thường, nhưng trang đích vẫn có thể được phát hiện từ sitemap hoặc nguồn liên kết khác.

Không dùng rel="nofollow" để ngăn index một URL trên website của mình. Nếu muốn ngăn lập chỉ mục một trang, cần dùng cơ chế robots phù hợp và cho phép crawler đọc chỉ thị đó.

## 14. Phân biệt nhãn tài trợ với thuộc tính rel

Nhãn hiển thị và thuộc tính HTML giải quyết hai nhu cầu khác nhau.

- Nhãn “Quảng cáo”, “Tài trợ” hoặc “Liên kết tiếp thị” giúp người đọc hiểu quan hệ thương mại.
- rel="sponsored" giúp công cụ tìm kiếm hiểu quan hệ của liên kết.
- rel="ugc" giúp nhận diện liên kết do người dùng tạo.
- Chính sách quảng cáo và pháp luật áp dụng có thể yêu cầu disclosure cụ thể.

Một bài được gắn nhãn “Sponsored” nhưng link không có rel phù hợp vẫn cần được sửa về mặt kỹ thuật. Ngược lại, link có rel="sponsored" nhưng không công khai tài trợ cho người đọc có thể vẫn thiếu minh bạch theo yêu cầu quảng cáo áp dụng.

Không xem một thuộc tính HTML là sự thay thế cho disclosure đối với con người.

## 15. Phân biệt paid link từ góc độ bên nhận backlink và bên xuất bản

Hai bên có trách nhiệm khác nhau.

### Website nhận backlink

Doanh nghiệp nhận link từ một publisher có thể:

- Yêu cầu link được đánh dấu sponsored hoặc nofollow nếu có trả phí.
- Kiểm tra điều khoản quảng cáo và nội dung tài trợ.
- Lưu bằng chứng hợp đồng, hóa đơn và trao đổi.
- Không yêu cầu publisher cam kết dofollow hoặc truyền PageRank.
- Theo dõi các link đã mua trong hồ sơ chiến dịch.

### Website xuất bản link

Publisher có thể:

- Đánh dấu link quảng cáo/tài trợ bằng sponsored.
- Đánh dấu link affiliate bằng sponsored.
- Đánh dấu link do người dùng đăng bằng ugc.
- Cho phép kết hợp nhiều rel values khi cần.
- Công khai quan hệ thương mại cho độc giả.
- Không bán cam kết dofollow như một sản phẩm quảng cáo.
- Kiểm tra link trước khi xuất bản và trong các lần cập nhật sau.

Nếu một hợp đồng quảng cáo quy định bắt buộc đặt link nhưng không cho publisher quyền đánh dấu link theo chính sách, cần sửa điều khoản trước khi thực hiện.

## 16. Nhận diện sponsored link trong backlink profile

Khi kiểm tra backlink trỏ về website, thường không thể biết chắc một link là trả phí chỉ bằng dữ liệu crawl. Nhiều công cụ không có quyền truy cập hợp đồng hoặc thông tin trao đổi giữa hai bên.

### Các dấu hiệu cần điều tra

- Bài viết có nhãn Sponsored, Advertisement hoặc Partner.
- Publisher công khai bảng giá guest post hoặc link placement.
- Bài viết có anchor text thương mại bất thường.
- Nhiều bài trên cùng domain trỏ đến cùng một landing page.
- Các bài có cấu trúc, tác giả và thời điểm xuất bản tương tự.
- Nội dung được đăng trong chuyên mục quảng cáo.
- Có tracking code hoặc landing page chiến dịch.
- Doanh nghiệp đã thanh toán hoặc cung cấp lợi ích.
- Bài được tạo theo hợp đồng hoặc brief.

### Những dấu hiệu không đủ để kết luận

- Domain có chỉ số authority thấp.
- Website dùng tên miền lạ.
- Link là dofollow.
- Anchor text chứa từ khóa.
- Website có nhiều quảng cáo.
- Link đến từ một quốc gia khác.
- Một domain có nhiều link đến website.

Các tín hiệu này chỉ giúp chọn mẫu để kiểm tra. Không gắn nhãn paid link nếu không có bằng chứng phù hợp.

## 17. Nhận diện UGC (user-generated content)

UGC là nội dung do người dùng, thành viên hoặc khách truy cập tạo trên nền tảng của website. Các dạng phổ biến:

- Bình luận blog.
- Bài viết diễn đàn.
- Hồ sơ thành viên.
- Câu hỏi và câu trả lời.
- Đánh giá sản phẩm.
- Nội dung cộng đồng.
- Bài đăng chia sẻ tài nguyên.
- Nội dung người dùng tải lên.

UGC có thể chứa liên kết đến nguồn hữu ích, website cá nhân hoặc trang thương mại. Chủ website không phải lúc nào cũng biết trước nội dung người dùng đăng.

### Ví dụ

Một diễn đàn sửa chữa thiết bị có thành viên đăng hướng dẫn thay linh kiện và dẫn đến tài liệu của nhà sản xuất. Đây có thể là liên kết hữu ích do người dùng tạo.

Một tài khoản mới đăng bình luận “mua thuốc giá rẻ” cùng link không liên quan dưới mọi bài viết là dấu hiệu spam UGC.

### Phân biệt UGC hợp lệ và UGC spam

| Tiêu chí | UGC hữu ích | UGC spam |
|---|---|---|
| Nội dung | Liên quan chủ đề và có thông tin cụ thể | Quảng cáo lạc đề, nội dung rỗng hoặc tự động |
| Tác giả | Có lịch sử hoạt động hợp lý | Tài khoản mới, tên thương mại bất thường |
| Liên kết | Dẫn nguồn hỗ trợ nội dung | Link lặp lại, anchor tối ưu hoặc redirect đáng ngờ |
| Tần suất | Phù hợp hoạt động cộng đồng | Đăng hàng loạt, trùng lặp |
| Mục tiêu | Chia sẻ kiến thức hoặc nguồn | Quảng bá website khác |
| Cách xử lý | Giữ và gắn ugc | Xóa, chặn, kiểm duyệt hoặc nofollow bổ sung |

Không phải mọi UGC có liên kết đều là spam. Cần đánh giá giá trị nội dung và tính liên quan.

## 18. Quản lý link trong bình luận blog

Bình luận là bề mặt dễ bị spam vì có thể mở cho mọi người gửi nội dung.

### Rủi ro thường gặp

- Bình luận chứa link quảng cáo.
- Tài khoản giả mạo người dùng thật.
- Tên hiển thị chứa từ khóa thương mại.
- Bình luận được tạo tự động trên hàng nghìn bài.
- Link dẫn đến website độc hại hoặc nội dung không liên quan.
- Bình luận trùng lặp chỉ thay URL.

### Biện pháp kiểm soát

- Yêu cầu xác thực hoặc cơ chế chống bot phù hợp.
- Dùng moderation trước khi xuất bản với tài khoản mới.
- Giới hạn số link trong bình luận.
- Tự động gắn rel="ugc" cho link người dùng gửi.
- Có thể thêm nofollow cho nguồn chưa tin cậy.
- Chặn các mẫu spam phổ biến.
- Cho phép người dùng báo cáo nội dung.
- Kiểm tra link sau khi được xuất bản.
- Gỡ tài khoản và nội dung vi phạm.

Không tự động xóa tất cả bình luận có link. Một liên kết đến tài liệu chính thức hoặc nguồn tham khảo có thể giúp người đọc.

## 19. Quản lý link trong diễn đàn và hồ sơ thành viên

Diễn đàn có thể chứa liên kết trong:

- Nội dung bài viết.
- Chữ ký thành viên.
- Hồ sơ cá nhân.
- Trang giới thiệu.
- Tin nhắn công khai.
- Trang hỏi đáp.

### Thiết lập mặc định

Với tài khoản mới hoặc chưa có lịch sử tin cậy, nên tự động gắn ugc cho link do thành viên đăng. Nếu hệ thống chưa đủ khả năng đánh giá độ tin cậy, có thể kết hợp nofollow.

### Phân quyền

- Thành viên mới: link chờ duyệt hoặc gắn ugc nofollow.
- Thành viên hoạt động ổn định: cho đăng link theo giới hạn.
- Moderator: kiểm tra nội dung và xử lý báo cáo.
- Quản trị viên: quản lý quy tắc, danh sách chặn và nhật ký.

Google cho biết website có thể cân nhắc bỏ thuộc tính ugc với thành viên đã đóng góp nội dung chất lượng cao trong thời gian dài. Đây là lựa chọn quản trị, không phải cách tăng số lượng followed links. Chỉ thay đổi khi có quy trình kiểm duyệt và lý do rõ ràng.

## 20. Quản lý link trong review và đánh giá sản phẩm

Review do người dùng tạo có thể chứa link đến:

- Website nhà sản xuất.
- Hướng dẫn sử dụng.
- Phụ kiện tương thích.
- Bài viết cá nhân.
- Trang bán hàng của bên thứ ba.

Không nên mặc định review có link là spam. Nhưng cần ngăn đánh giá được tạo để quảng cáo, dẫn traffic hoặc thao túng thứ hạng.

### Quy trình

1. Xác minh đánh giá có liên quan đến sản phẩm/dịch vụ.
2. Kiểm tra tài khoản và lịch sử gửi.
3. Kiểm tra URL và redirect.
4. Gắn ugc cho link do người dùng tạo.
5. Chặn hoặc kiểm duyệt link độc hại, lừa đảo hoặc quảng cáo lạc đề.
6. Không chuyển review sang sản phẩm khác chỉ vì có liên kết.
7. Lưu lại lý do gỡ hoặc sửa khi cần.

Nếu website cung cấp tính năng review có link, hãy đặt quy tắc rõ trong hướng dẫn cộng đồng.

## 21. Nhận diện UGC spam trên website của mình

UGC spam không chỉ làm giảm chất lượng trải nghiệm mà còn có thể tạo nội dung vi phạm chính sách spam của Google trên chính website.

Các dấu hiệu:

- Tài khoản có tên như “Discount Insurance” hoặc từ khóa thương mại.
- Bài viết chứa link lạc đề.
- Nội dung vô nghĩa hoặc tự động tạo.
- Trang hồ sơ có mô tả quảng cáo.
- Bình luận trùng lặp trên nhiều URL.
- Nội dung liên quan cờ bạc, dược phẩm hoặc chủ đề không phù hợp với website.
- URL nội bộ tìm kiếm bị lạm dụng để hiển thị quảng cáo.
- Lượng trang mới tăng đột biến mà không có hoạt động người dùng tương ứng.

### Kiểm tra bằng Search Console và site search

- Xem Manual Actions report để phát hiện thông báo liên quan user-generated spam.
- Kiểm tra ví dụ URL được Google nêu trong thông báo.
- Tìm nội dung bất thường trên website bằng truy vấn site: kết hợp từ khóa lạc đề.
- Theo dõi log máy chủ để tìm tăng đột biến trang hoặc URL mới.
- Kiểm tra khu vực diễn đàn, bình luận, hồ sơ và file upload.

Không chờ đến khi có manual action mới kiểm tra. Nên giám sát các khu vực UGC thường xuyên.

## 22. Thiết kế hệ thống rel cho CMS

Nếu website có nhiều tác giả và người dùng, không nên dựa vào từng người biên tập để tự nhớ thuộc tính rel.

### Quy tắc mặc định theo nguồn link

| Nguồn link | Quy tắc đề xuất |
|---|---|
| Nội dung biên tập nội bộ | Không cần rel đặc biệt nếu là liên kết bình thường |
| Link quảng cáo do sales tạo | sponsored |
| Link tài trợ do đối tác gửi | sponsored |
| Link affiliate | sponsored |
| Link trong bình luận | ugc; có thể kết hợp nofollow |
| Link trong diễn đàn | ugc; có thể kết hợp nofollow |
| Link trong hồ sơ thành viên | ugc; kiểm duyệt theo độ tin cậy |
| Link không tin cậy do biên tập viên thêm | nofollow nếu phù hợp |
| Link tài liệu nguồn độc lập | Thường là liên kết biên tập thông thường |

### Thiết kế trường dữ liệu

CMS có thể lưu:

- destination_url.
- link_source_type.
- commercial_relationship.
- author_type.
- disclosure_label.
- rel_values.
- approval_status.
- reviewer.
- created_at.
- last_reviewed_at.

Từ các trường này, CMS sinh HTML đúng. Không cho phép nội dung quảng cáo tự động xuất bản mà bỏ qua bước kiểm tra rel.

## 23. Ví dụ triển khai trong HTML

### Liên kết biên tập

~~~html
<p>
  Theo <a href="https://docs.example.com/specification">
  tài liệu kỹ thuật của nhà sản xuất</a>, thiết bị hỗ trợ hai chế độ lọc.
</p>
~~~

Đây là liên kết biên tập thông thường nếu không có quan hệ thương mại.

### Liên kết quảng cáo

~~~html
<p class="ad-label">Quảng cáo</p>
<a href="https://shop.example.com/product-a/"
   rel="sponsored">Xem sản phẩm A</a>
~~~

### Liên kết affiliate

~~~html
<p>Website có thể nhận hoa hồng nếu bạn mua qua liên kết.</p>
<a href="https://shop.example.com/?ref=publisher"
   rel="sponsored">Kiểm tra giá tại cửa hàng</a>
~~~

### Liên kết UGC

~~~html
<div class="comment">
  <p>Đây là tài liệu hướng dẫn mà tôi đã dùng.</p>
  <a href="https://manual.example.com/"
     rel="ugc nofollow">Tài liệu hướng dẫn</a>
</div>
~~~

### Liên kết tài trợ trong bài viết

~~~html
<p class="sponsored-label">Nội dung được tài trợ bởi Example Brand.</p>
<a href="https://brand.example.com/"
   rel="sponsored">Tìm hiểu thương hiệu</a>
~~~

Ví dụ chỉ minh họa cách đánh dấu. Website vẫn cần disclosure dễ nhìn và nội dung trung thực.

## 24. Kiểm tra backlink bằng Search Console Links report

Search Console Links report giúp xem một mẫu liên kết Google đã phát hiện đến website.

### Các phần cần xem

- Top linked pages: trang trên website nhận nhiều liên kết nhất.
- Top linking sites: website/root domain liên kết đến mình.
- Top linking text: anchor text thường xuất hiện.
- Top linking pages: trang nguồn có link đến trang đích.
- Latest links: các link mới được phát hiện trong dữ liệu xuất.

### Quy trình kiểm tra

1. Chọn đúng Search Console property.
2. Mở Links.
3. Xem External links.
4. Xuất Top linking sites và Latest links khi cần.
5. Chọn trang đích quan trọng.
6. Xem website nguồn và trang cụ thể đặt link.
7. Mở trang nguồn để kiểm tra nội dung, vị trí, anchor và disclosure.
8. Ghi lại loại quan hệ và bằng chứng.

### Giới hạn của báo cáo

Search Console Links report không phải danh sách đầy đủ tất cả backlink:

- Bảng hiển thị có giới hạn dòng.
- Các URL trên website được nhóm theo canonical.
- Nhiều link trùng có thể được gộp.
- Website nguồn được nhóm theo root domain.
- Dữ liệu có thể chứa link đã bị xóa hoặc trang nguồn không còn tồn tại.
- Báo cáo không cho biết link có rel="nofollow", sponsored hay ugc.

Vì vậy, cần mở trang nguồn để kiểm tra thuộc tính HTML và ngữ cảnh. Không kết luận link là dofollow chỉ vì Search Console hiển thị nó.

## 25. Kết hợp công cụ backlink bên thứ ba

Các nền tảng phân tích backlink có thể cung cấp:

- Referring domains.
- Backlink history.
- Anchor text.
- First seen/last seen.
- Link placement.
- Follow/nofollow classification.
- Redirect status.
- Ước lượng authority hoặc traffic của domain.

Những dữ liệu này hữu ích để mở rộng mẫu kiểm tra, nhưng là dữ liệu do công cụ bên thứ ba thu thập và ước lượng. Chúng không phải dữ liệu xếp hạng chính thức của Google.

### Cách dùng

- Dùng nhiều nguồn để phát hiện link chưa xuất hiện trong Search Console.
- Kiểm tra URL nguồn thực tế.
- Xác minh link còn tồn tại không.
- Xem thuộc tính rel trong HTML.
- Đối chiếu với hợp đồng, chiến dịch và lịch sử agency.
- Lưu bằng chứng trước khi yêu cầu gỡ hoặc disavow.

Không dùng một chỉ số Domain Rating, Domain Authority hoặc Toxic Score làm bằng chứng duy nhất rằng một link vi phạm.

## 26. Phân tích anchor text và vị trí liên kết

Anchor text giúp người đọc hiểu trang đích. Nhưng nếu một lượng lớn liên kết được tạo bằng anchor text thương mại chính xác để thao túng thứ hạng, đó là dấu hiệu cần điều tra.

### Các nhóm anchor text

| Nhóm | Ví dụ |
|---|---|
| Brand | An Phúc |
| URL | example.com |
| Generic | Xem thêm, tại đây |
| Topic descriptive | Hướng dẫn chọn máy lọc nước |
| Exact-match commercial | mua máy lọc nước giá rẻ |
| Partial-match | máy lọc nước gia đình An Phúc |
| Image link | Liên kết qua ảnh hoặc logo |

### Vị trí link

- Trong phần nội dung chính.
- Trong author bio.
- Trong banner quảng cáo.
- Trong sidebar.
- Trong footer.
- Trong widget.
- Trong bình luận.
- Trong chữ ký diễn đàn.

Một link sitewide trong footer có thể xuất hiện hàng nghìn lần nhưng chỉ đại diện một thỏa thuận hoặc một template. Không xem số lượng link thô là số lượng xác nhận độc lập.

## 27. Xây dựng ma trận đánh giá link

Mỗi link hoặc nhóm link nên có hồ sơ kiểm tra.

| Trường | Nội dung |
|---|---|
| Source domain | Domain nguồn |
| Source URL | Trang đặt link |
| Target URL | Trang trên website nhận link |
| Anchor text | Nội dung anchor |
| Placement | Vị trí trên trang |
| Link type | Editorial, sponsored, affiliate, UGC, unknown |
| Rel attribute | sponsored, ugc, nofollow hoặc none |
| Commercial evidence | Hợp đồng, thanh toán, quà tặng hoặc không có |
| Content relevance | Mức liên quan đến chủ đề |
| User value | Link có giúp người đọc không |
| Confidence | Mức chắc chắn của phân loại |
| Risk | Low, medium hoặc high theo tiêu chí nội bộ |
| Action | Keep, qualify, request removal, monitor |

### Ví dụ phân loại

| Trường hợp | Loại | Bằng chứng | Hành động |
|---|---|---|---|
| Báo chuyên ngành dẫn nguồn trong bài tự viết | Editorial | Không có thỏa thuận, nội dung phù hợp | Giữ và theo dõi |
| Bài giới thiệu được mua theo gói | Sponsored | Invoice và nhãn tài trợ | Yêu cầu rel sponsored |
| Link trong bình luận thành viên | UGC | Nội dung do user gửi | rel ugc, moderation |
| Bài review có hoa hồng | Affiliate | Affiliate agreement | rel sponsored và disclosure |
| Footer trên 500 website đối tác | Unknown/high risk | Cùng anchor và template | Điều tra thỏa thuận, đánh giá gỡ/qualified |

Mức rủi ro là công cụ quản trị nội bộ, không phải điểm phạt do Google công bố.

## 28. Quy trình audit backlink quảng cáo và tài trợ

Một quy trình audit có thể chia thành bảy bước.

### Bước 1 – Thu thập dữ liệu

- Xuất dữ liệu Links report.
- Lấy dữ liệu từ công cụ backlink khác nếu có.
- Thu thập danh sách chiến dịch PR, guest post, affiliate và sponsorship.
- Lấy hợp đồng, hóa đơn và brief từ marketing/agency.

### Bước 2 – Nhóm theo nguồn và thời gian

- Domain.
- Trang nguồn.
- Trang đích.
- Anchor.
- Ngày phát hiện.
- Campaign.
- Agency hoặc publisher.

### Bước 3 – Kiểm tra trang nguồn

- Link còn tồn tại không?
- Có nhãn quảng cáo/tài trợ không?
- Nội dung có liên quan không?
- Link ở vị trí nào?
- Có redirect hoặc tracking không?
- rel có đúng không?

### Bước 4 – Xác định quan hệ thương mại

Đối chiếu email, hợp đồng, hóa đơn, sản phẩm tặng, hoa hồng và điều khoản đối tác. Nếu không có đủ bằng chứng, đánh dấu unknown thay vì tự kết luận.

### Bước 5 – Chấm rủi ro

Đánh giá mục đích, quy mô, anchor, vị trí, quan hệ thương mại, chất lượng nội dung và khả năng kiểm soát.

### Bước 6 – Xử lý

- Giữ link editorial hợp lệ.
- Yêu cầu publisher thêm sponsored/nofollow cho paid link.
- Gỡ link nếu không còn cần thiết hoặc không thể qualify.
- Sửa hợp đồng và quy trình cho chiến dịch tương lai.
- Kiểm duyệt UGC trên website của mình.

### Bước 7 – Lưu bằng chứng và theo dõi

Lưu ngày yêu cầu, người liên hệ, phản hồi, trạng thái link và lần kiểm tra tiếp theo. Nếu có manual action, dùng hồ sơ này để chuẩn bị yêu cầu xem xét lại.

## 29. Kiểm tra outbound link trên website của mình

Website có thể tự tạo rủi ro nếu bán link hoặc xuất bản nội dung UGC không được kiểm soát.

### Các khu vực cần kiểm tra

- Bài viết có tài trợ.
- Trang đối tác.
- Trang tài nguyên.
- Banner và widget.
- Footer.
- Sidebar.
- Affiliate content.
- Bình luận.
- Diễn đàn.
- Hồ sơ thành viên.
- Trang review.
- Nội dung do bên thứ ba đăng.

### Quy trình

1. Lập danh sách các template có thể sinh link.
2. Xác định loại link theo nguồn nội dung.
3. Kiểm tra rel được sinh trong HTML cuối cùng.
4. Kiểm tra cả desktop và mobile.
5. Kiểm tra link sau khi CMS cập nhật template.
6. Dùng crawler để phát hiện link thiếu thuộc tính.
7. Lấy mẫu thủ công để xác nhận kết quả.
8. Ghi nhận ngoại lệ được phê duyệt.

Không chỉ kiểm tra mã nguồn CMS. Cần kiểm tra HTML sau khi render vì JavaScript hoặc plugin có thể thay đổi thuộc tính.

## 30. Phát hiện link trả phí không được qualified

Đây là một tình huống thường gặp trong chiến dịch backlink.

### Dấu hiệu

- Marketing mua bài trên publisher.
- Publisher cam kết link dofollow.
- Bài có anchor text exact-match.
- Link nằm trong nội dung quảng cáo.
- HTML không có sponsored hoặc nofollow.

### Cách xử lý

1. Xác nhận thỏa thuận và link thực tế.
2. Liên hệ publisher.
3. Yêu cầu gỡ link hoặc thêm rel sponsored/nofollow.
4. Cập nhật hợp đồng và brief.
5. Kiểm tra các bài khác trong cùng chiến dịch.
6. Lưu bằng chứng thay đổi.
7. Theo dõi manual actions nếu website từng nhận thông báo.

Không yêu cầu publisher chỉ đổi nhãn hiển thị thành Sponsored mà bỏ qua thuộc tính rel. Hai phần cần được xử lý riêng.

## 31. Xử lý liên kết affiliate chưa được đánh dấu

Nếu website có chương trình affiliate nhưng các link không có rel sponsored, cần rà soát toàn bộ template và nội dung.

### Quy trình

- Xác định URL tracking và redirect affiliate.
- Tìm link được tạo từ plugin hoặc shortcode.
- Kiểm tra các link trong bài cũ.
- Cập nhật template để tự động thêm sponsored.
- Kiểm tra HTML sau render.
- Công khai quan hệ affiliate cho độc giả.
- Lưu danh sách URL đã cập nhật.

Nếu affiliate link xuất hiện trong nội dung do người dùng tạo, cần xem cả quan hệ affiliate và nguồn UGC; có thể dùng nhiều rel values phù hợp.

## 32. Xử lý UGC spam và liên kết lạc đề

Khi phát hiện spam trong bình luận hoặc diễn đàn:

1. Xác định URL và tài khoản gửi nội dung.
2. Kiểm tra các bài khác của tài khoản.
3. Xóa nội dung spam hoặc chặn tài khoản.
4. Gỡ link độc hại và nội dung lạc đề.
5. Kiểm tra link có được tự động xuất bản trước khi duyệt không.
6. Bổ sung rel ugc/nofollow cho link phù hợp.
7. Điều chỉnh CAPTCHA, rate limit hoặc moderation.
8. Kiểm tra các trang tương tự.
9. Lưu nhật ký xử lý.

Nếu Google có manual action liên quan UGC spam, cần xử lý cả các ví dụ trong thông báo và các khu vực có nguy cơ tương tự trước khi gửi yêu cầu xem xét.

## 33. Manual action liên quan đến liên kết

Google Search Console có Manual Actions report. Các trường hợp liên quan có thể gồm:

- Unnatural links to your site.
- Unnatural links from your site.
- User-generated spam.

### Unnatural links to your site

Google phát hiện mô hình liên kết nhân tạo hoặc thao túng trỏ đến website. Cần:

1. Xem thông báo và ví dụ URL.
2. Tải dữ liệu liên kết từ Search Console.
3. Kiểm tra các chiến dịch mua link hoặc link scheme.
4. Yêu cầu gỡ hoặc qualified các link vi phạm.
5. Dùng disavow khi đáp ứng điều kiện và không thể gỡ.
6. Chuẩn bị tài liệu khắc phục.
7. Gửi Request Review.

### Unnatural links from your site

Google phát hiện website bán hoặc tạo outbound link không phù hợp chính sách. Cần:

1. Kiểm tra link quảng cáo và tài trợ.
2. Kiểm tra excessive link exchange.
3. Gỡ link hoặc thêm rel sponsored/nofollow phù hợp.
4. Kiểm tra template và bài cũ.
5. Sửa quy trình xuất bản và hợp đồng.
6. Gửi Request Review sau khi chắc chắn vi phạm đã được khắc phục.

Không gửi yêu cầu xem xét khi chỉ mới sửa một URL mẫu nhưng các trang khác vẫn còn cùng lỗi.

## 34. Disavow links: chỉ dùng trong trường hợp cần thiết

Disavow là công cụ nâng cao để yêu cầu Google bỏ qua các URL hoặc domain liên kết đến website trong quá trình đánh giá liên kết. Đây không phải công cụ xóa backlink khỏi website nguồn.

Google cho biết phần lớn website không cần dùng disavow vì hệ thống có thể tự đánh giá và bỏ qua nhiều link spam. Chỉ cân nhắc khi đồng thời có:

1. Một lượng đáng kể backlink spam, nhân tạo hoặc chất lượng thấp; và
2. Các link đó đã gây manual action hoặc có khả năng cao gây manual action.

### Quy trình ưu tiên

- Xác minh link và bằng chứng.
- Cố gắng yêu cầu publisher gỡ hoặc sửa link.
- Lưu lại những lần liên hệ và kết quả.
- Chỉ lập disavow file cho link không thể gỡ và đáp ứng điều kiện.
- Kiểm tra kỹ domain trước khi disavow.
- Không đưa các editorial links hợp lệ vào danh sách.
- Gửi Request Review nếu có manual action.

### Ví dụ định dạng file

~~~text
# Một URL cụ thể
https://spam.example.com/paid-post.html

# Một domain
domain:spam-network.example
~~~

Mỗi URL hoặc domain được ghi trên một dòng. Không disavow hàng loạt chỉ vì một công cụ bên thứ ba đánh dấu domain là toxic. Disavow sai có thể làm hại hiệu suất tìm kiếm.

## 35. Đo lường chất lượng quản lý liên kết

Mục tiêu không phải tối đa hóa số backlink. Cần đo chất lượng nguồn, tính minh bạch và mức độ tuân thủ.

### Chỉ số audit

- Số referring domains được kiểm tra.
- Số paid/sponsored links được xác định.
- Tỷ lệ paid links có rel sponsored/nofollow.
- Số affiliate templates đã được kiểm tra.
- Tỷ lệ UGC links được gắn rel ugc.
- Số UGC spam posts bị chặn.
- Thời gian xử lý báo cáo spam.
- Số link đã được gỡ hoặc qualified.
- Số hợp đồng/brief đã cập nhật.
- Trạng thái manual action.

### Chỉ số hiệu quả backlink

Có thể theo dõi thêm:

- Referring domains mới và mất.
- Link đến trang quan trọng.
- Referral sessions.
- Referral conversions.
- Brand mentions.
- Nội dung được trích dẫn.
- Quan hệ publisher và mức độ liên quan.

Không dùng số lượng paid links hoặc số link dofollow làm KPI thành công. Một liên kết tài trợ được qualified có thể tạo traffic, nhận diện thương hiệu và chuyển đổi mà không cần được xem như một editorial backlink.

## 36. Ví dụ thực hành: bài advertorial được mua trên website ngành

Tình huống giả định:

Một công ty thiết bị gia dụng trả phí cho website chuyên ngành để xuất bản bài “Cách chọn máy lọc nước cho gia đình”. Hợp đồng bao gồm một liên kết đến trang danh mục và một anchor text do doanh nghiệp đề xuất. Publisher đã xuất bản bài nhưng link không có thuộc tính rel.

### Cách phân tích

- Có thanh toán để đổi lấy bài và link.
- Nội dung được xuất bản theo thỏa thuận thương mại.
- Anchor text được doanh nghiệp đề xuất.
- Link nằm trong bài advertorial.
- HTML không có sponsored hoặc nofollow.

Đây là liên kết có quan hệ thương mại và cần được qualified.

### Cách xử lý

1. Kiểm tra hợp đồng, invoice và URL bài viết.
2. Liên hệ publisher để yêu cầu rel sponsored hoặc nofollow.
3. Giữ nhãn tài trợ rõ ràng cho độc giả.
4. Kiểm tra các bài advertorial khác trong cùng chiến dịch.
5. Cập nhật mẫu hợp đồng và brief để không yêu cầu dofollow.
6. Lưu bằng chứng sau khi publisher sửa.

### Tiêu chí hoàn tất

- Link phản ánh đúng quan hệ tài trợ.
- Disclosure hiển thị rõ.
- Không còn cam kết truyền PageRank.
- Các bài khác trong chiến dịch đã được kiểm tra.

## 37. Ví dụ thực hành: bình luận diễn đàn có link quảng cáo

Tình huống giả định:

Website có diễn đàn hỗ trợ khách hàng. Một tài khoản mới đăng 30 bình luận giống nhau dưới các chủ đề khác nhau. Mỗi bình luận chứa cụm “mua linh kiện giá rẻ” và link đến website không liên quan.

### Cách phân tích

- Nội dung không trả lời câu hỏi của chủ đề.
- Tài khoản mới và đăng với tần suất bất thường.
- Anchor text mang tính thương mại.
- Link lặp lại trên nhiều trang.
- Nội dung có thể được tạo tự động.

Đây là dấu hiệu UGC spam.

### Cách xử lý

1. Ẩn hoặc xóa các bình luận spam.
2. Chặn tài khoản hoặc hạn chế gửi nội dung.
3. Tìm các bình luận khác có cùng mẫu.
4. Kiểm tra link được xuất bản tự động hay qua moderation.
5. Mặc định gắn ugc cho link trong diễn đàn.
6. Thêm nofollow cho link không tin cậy khi phù hợp.
7. Tăng rate limit và kiểm tra spam.
8. Theo dõi Search Console Manual Actions.

### Tiêu chí hoàn tất

- Bình luận lạc đề được gỡ.
- Tài khoản spam bị xử lý.
- Link UGC được gắn thuộc tính phù hợp.
- Không còn nội dung cùng mẫu bị bỏ sót.

## 38. Ví dụ thực hành: đánh giá sản phẩm có affiliate link

Tình huống giả định:

Một blog đánh giá máy lọc nước có chương trình affiliate với cửa hàng. Khi người đọc mua qua liên kết, blog nhận hoa hồng. Bài viết có ghi “Xem giá tại cửa hàng” nhưng link chưa có rel.

### Cách xử lý

1. Xác định tất cả affiliate URL trong bài.
2. Cập nhật rel sponsored.
3. Thêm disclosure dễ nhìn về hoa hồng.
4. Kiểm tra link redirect và tracking vẫn hoạt động.
5. Kiểm tra các bài review khác dùng cùng template.
6. Đo referral sessions và conversion theo chiến dịch.

### Tiêu chí hoàn tất

- Affiliate links được qualified.
- Người đọc hiểu quan hệ thương mại.
- Tracking vẫn ghi nhận giao dịch.
- Không có link affiliate cũ bị bỏ sót.

## 39. Quy trình vận hành cho nhóm SEO, marketing và biên tập

Liên kết quảng cáo, tài trợ và UGC thường liên quan nhiều nhóm. Cần xác định trách nhiệm trước khi nội dung được xuất bản.

| Nhóm | Trách nhiệm |
|---|---|
| SEO | Xây quy tắc rel, audit backlink/outbound, theo dõi manual actions |
| Marketing/Partnership | Lưu hợp đồng, xác định quyền lợi và disclosure |
| Sales | Không bán hoặc cam kết dofollow links |
| Editorial | Kiểm soát nội dung, anchor và ngữ cảnh liên kết |
| Developer | Triển khai rel trong CMS/template và kiểm thử HTML |
| Community/Support | Moderation UGC và xử lý báo cáo spam |
| Legal/Compliance | Rà soát disclosure và yêu cầu pháp lý theo thị trường |

### Quy trình phê duyệt nội dung có liên kết

1. Người yêu cầu khai báo nguồn nội dung và quan hệ thương mại.
2. CMS hoặc biểu mẫu xác định loại link.
3. SEO kiểm tra rel và landing page.
4. Editorial duyệt ngữ cảnh và giá trị cho người đọc.
5. Marketing/Legal xác nhận disclosure khi cần.
6. Developer bảo đảm HTML được sinh đúng.
7. Người xuất bản kiểm tra link sau khi live.
8. Audit định kỳ các link và template cũ.

## 40. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Mua bài có cam kết dofollow | Link có thể thuộc link spam | Yêu cầu sponsored/nofollow |
| Nghĩ mọi link trả phí đều bị cấm | Nhầm lẫn quảng cáo hợp lệ với thao túng | Cho phép quảng cáo nhưng qualified link |
| Chỉ gắn nhãn Sponsored trên giao diện | Thiếu thuộc tính rel phù hợp | Kiểm tra HTML cuối cùng |
| Dùng nofollow cho mọi link UGC mà không moderation | Spam vẫn xuất hiện trên website | Kết hợp moderation, ugc và nofollow khi cần |
| Coi mọi UGC có link là spam | Xóa nguồn hữu ích cho người đọc | Đánh giá ngữ cảnh và chất lượng |
| Coi mọi dofollow link là nguy hiểm | Loại bỏ editorial links hợp lệ | Xem nguồn và quan hệ thực tế |
| Dùng chỉ số toxic của bên thứ ba làm kết luận | Disavow nhầm link tốt | Kiểm tra thủ công và bằng chứng |
| Disavow mọi backlink lạ | Có thể loại bỏ tín hiệu liên kết hợp lệ | Chỉ dùng khi đáp ứng điều kiện Google |
| Dùng rel sponsored thay disclosure cho người đọc | Thiếu minh bạch quảng cáo | Thêm nhãn tài trợ rõ ràng |
| Dùng anchor text exact-match trong chiến dịch hàng loạt | Tạo mô hình link thao túng | Dùng liên kết có ích và anchor tự nhiên |
| Bỏ qua affiliate link cũ | Link thương mại không được qualified | Rà soát template và bài lưu trữ |
| Để footer link phân phối trên nhiều site | Tạo link sitewide bất thường | Đánh giá mục đích và sửa thỏa thuận |
| Không kiểm tra HTML sau render | CMS có thể bỏ thuộc tính rel | Crawl HTML cuối cùng |
| Chỉ audit backlink, bỏ qua outbound link | Website có thể phát link vi phạm | Kiểm tra cả hai chiều |
| Không lưu hợp đồng và lịch sử | Khó xác định nguồn paid link | Lưu hồ sơ chiến dịch và publisher |

## 41. Checklist nhận diện và quản lý liên kết

### Quảng cáo và tài trợ

- [ ] Đã xác định có tiền, hàng hóa, dịch vụ hoặc quyền lợi trao đổi.
- [ ] Đã phân biệt advertorial, native ad và editorial content.
- [ ] Paid link dùng rel sponsored hoặc nofollow.
- [ ] Disclosure hiển thị rõ với độc giả.
- [ ] Hợp đồng không yêu cầu truyền PageRank.
- [ ] Đã kiểm tra anchor text và vị trí link.
- [ ] Đã kiểm tra các bài khác trong cùng chiến dịch.

### Affiliate và review

- [ ] Đã nhận diện URL affiliate và redirect tracking.
- [ ] Affiliate link có rel sponsored.
- [ ] Có disclosure về hoa hồng.
- [ ] Review được ghi nhận đúng quan hệ tài trợ.
- [ ] Link vẫn hoạt động sau khi cập nhật thuộc tính.
- [ ] Template cũ đã được rà soát.

### UGC

- [ ] Bình luận và forum links có rel ugc.
- [ ] Link không tin cậy được moderation hoặc bổ sung nofollow.
- [ ] Tài khoản mới có kiểm soát phù hợp.
- [ ] Có rate limit và cơ chế báo cáo.
- [ ] Nội dung lạc đề và link độc hại được xử lý.
- [ ] Hồ sơ thành viên và chữ ký được kiểm tra.
- [ ] Có giám sát UGC spam định kỳ.

### Backlink audit và khắc phục

- [ ] Đã xuất Search Console Links report.
- [ ] Đã hiểu báo cáo chỉ là mẫu và không hiển thị rel.
- [ ] Đã kiểm tra trang nguồn thực tế.
- [ ] Đã đối chiếu hợp đồng, campaign và agency.
- [ ] Đã phân loại link theo bằng chứng và độ tin cậy.
- [ ] Đã yêu cầu gỡ/qualified link vi phạm.
- [ ] Chỉ cân nhắc disavow khi đáp ứng điều kiện.
- [ ] Manual Actions report được kiểm tra.
- [ ] Bằng chứng khắc phục được lưu.

## 42. Kết luận

Nhận diện liên kết quảng cáo, tài trợ và UGC cần xem xét mục đích, quan hệ thương mại, nguồn nội dung và bối cảnh đặt link. Editorial link do biên tập viên tự chọn để dẫn nguồn khác với paid placement, affiliate link hoặc link do người dùng đăng. Với quảng cáo, tài trợ và affiliate, Google khuyến nghị rel="sponsored"; nofollow vẫn được chấp nhận. Với UGC, dùng rel="ugc" và có thể kết hợp nofollow khi nguồn chưa đáng tin cậy. Thuộc tính rel cần đi cùng disclosure minh bạch cho người đọc và quy trình moderation. Khi audit backlink, Search Console Links report chỉ cung cấp mẫu, không cho biết rel và không thể chứng minh một link được mua. Hãy kiểm tra trang nguồn, hợp đồng, anchor, vị trí và lịch sử chiến dịch trước khi phân loại. Khi phát hiện link vi phạm, ưu tiên yêu cầu gỡ hoặc qualified; chỉ dùng disavow trong trường hợp có số lượng đáng kể link nhân tạo và manual action hoặc nguy cơ cao. Với UGC, kiểm soát bình luận, diễn đàn và hồ sơ thành viên để ngăn spam ngay từ lúc xuất bản. Quy trình rõ ràng giữa SEO, marketing, editorial, developer và community giúp website giữ được liên kết hữu ích, minh bạch và phù hợp chính sách.

## Tài liệu tham khảo chính thức

- [Google Search Central – Spam policies for Google web search: Link spam](https://developers.google.com/search/docs/essentials/spam-policies#link-spam): các ví dụ mua bán link, trao đổi lợi ích, advertorial, guest post, widget, footer và forum spam.
- [Google Search Central – Qualify your outbound links](https://developers.google.com/search/docs/crawling-indexing/qualify-outbound-links): cách dùng rel="sponsored", rel="ugc", rel="nofollow" và kết hợp nhiều giá trị.
- [Google Search Central – Spam policies: User-generated spam](https://developers.google.com/search/docs/essentials/spam-policies#user-generated-spam): nội dung spam trong bình luận, diễn đàn, hồ sơ và nền tảng UGC.
- [Google Search Console Help – Links report](https://support.google.com/webmasters/answer/9049606): dữ liệu backlink, giới hạn mẫu, root domain, canonical và cách xuất dữ liệu.
- [Google Search Console Help – Manual Actions report](https://support.google.com/webmasters/answer/9044175): xử lý unnatural links to/from your site và user-generated spam.
- [Google Search Console Help – Disavow links to your site](https://support.google.com/webmasters/answer/2648487): điều kiện sử dụng công cụ disavow và quy trình gỡ link trước.

*Các hướng dẫn về link spam, rel attributes, UGC và disavow được đối chiếu với tài liệu Google hiện hành ngày 15/12/2026. Yêu cầu disclosure quảng cáo có thể khác nhau theo quốc gia và loại quan hệ thương mại; cần kiểm tra quy định áp dụng tại thị trường hoạt động.*
