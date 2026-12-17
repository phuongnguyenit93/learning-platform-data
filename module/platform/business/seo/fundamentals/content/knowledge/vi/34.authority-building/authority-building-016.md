# Chọn thuộc tính sponsored, ugc hoặc nofollow cho liên kết đi theo bối cảnh xuất bản

Một website có thể đặt liên kết ra ngoài trong bài biên tập, bài tài trợ, trang đánh giá, phần bình luận, diễn đàn hoặc widget của bên thứ ba. Các liên kết này không có cùng bản chất. Có liên kết được biên tập viên lựa chọn vì hữu ích cho độc giả; có liên kết xuất hiện do quảng cáo hoặc hoa hồng; có liên kết do người dùng tự đăng; và có liên kết mà website không muốn thể hiện sự bảo chứng hay liên kết về mặt uy tín.

Thuộc tính rel trên thẻ liên kết giúp mô tả mối quan hệ đó. Ba giá trị thường gặp trong SEO là sponsored, ugc và nofollow. Chọn đúng giá trị theo bối cảnh xuất bản giúp công cụ tìm kiếm hiểu vì sao liên kết xuất hiện, hỗ trợ quản trị rủi ro link spam và tạo quy trình xuất bản nhất quán.

Không nên chọn thuộc tính chỉ dựa vào việc liên kết trỏ ra ngoài hay trỏ đến website có chất lượng thấp. Cần xác định ai tạo liên kết, ai kiểm soát nội dung, có trao đổi lợi ích hay không và website có muốn bảo chứng cho đích đến hay không.

## 1. Thuộc tính rel là gì?

### 1.1. Vai trò của rel trên liên kết HTML

Trong HTML, thuộc tính rel mô tả mối quan hệ giữa tài liệu hiện tại và tài nguyên được liên kết. Với liên kết thông thường, nó nằm trên thẻ a cùng với href.

Ví dụ một liên kết biên tập thông thường:

```html
<a href="https://www.example.org/research/">Đọc nghiên cứu gốc</a>
```

Liên kết này không cần sponsored, ugc hoặc nofollow nếu biên tập viên chủ động chọn nguồn để bổ sung thông tin và website sẵn sàng giới thiệu nguồn đó. Đây là một liên kết biên tập thông thường.

Khi có quan hệ đặc biệt, có thể thêm giá trị rel:

```html
<a href="https://www.example.org/offer/"
   rel="sponsored">Xem ưu đãi được tài trợ</a>
```

Giá trị rel là các token, có thể kết hợp nhiều token cách nhau bằng khoảng trắng. Ví dụ một liên kết do người dùng tạo trong nội dung có tài trợ có thể cần mô tả cả hai bối cảnh.

### 1.2. Ba giá trị chính

| Giá trị rel | Dùng khi | Ý nghĩa |
| --- | --- | --- |
| sponsored | Liên kết được đặt do quảng cáo, tài trợ, hoa hồng hoặc thỏa thuận bồi hoàn | Cho biết liên kết phát sinh từ quan hệ thương mại hoặc tài trợ. |
| ugc | Liên kết nằm trong nội dung do người dùng tạo như bình luận, bài đăng diễn đàn hoặc nội dung cộng đồng | Cho biết liên kết đến từ nội dung người dùng đóng góp. |
| nofollow | Trường hợp không thuộc hai nhóm trên nhưng website không muốn thể hiện sự bảo chứng hoặc liên kết với đích đến | Cho biết website không muốn xác nhận mối liên hệ biên tập thông thường với URL đích. |

Nếu liên kết là một trích dẫn biên tập thông thường và website sẵn sàng giới thiệu nguồn, thường không cần thêm ba thuộc tính này.

### 1.3. Google xem rel như tín hiệu gợi ý

Google xem các thuộc tính rel này là tín hiệu gợi ý (hint) khi xử lý liên kết, thay vì coi chúng là chỉ thị tuyệt đối trong mọi trường hợp. Việc thêm nofollow không bảo đảm URL đích sẽ không được crawl hoặc index; công cụ tìm kiếm vẫn có thể khám phá URL qua sitemap, liên kết khác hoặc nguồn khác.

Do đó:

- Dùng rel đúng bản chất liên kết.
- Không xem nofollow như một cách chặn lập chỉ mục.
- Không kỳ vọng sponsored hoặc ugc tự động xóa mọi rủi ro từ một chiến dịch liên kết vi phạm chính sách.
- Kết hợp thuộc tính rel với quy trình kiểm duyệt, minh bạch tài trợ và quản trị nội dung.

## 2. Quyết định theo bối cảnh xuất bản

### 2.1. Liên kết biên tập thông thường

Biên tập viên hoặc tác giả chủ động chọn một nguồn để hỗ trợ lập luận, trích dẫn dữ liệu, dẫn đến tài liệu gốc hoặc giúp độc giả tìm hiểu sâu hơn. Website chịu trách nhiệm biên tập và sẵn sàng giới thiệu nguồn đó.

Ví dụ:

```html
<p>Theo <a href="https://www.example.org/report/">báo cáo nghiên cứu</a>,
nhu cầu tìm kiếm đã thay đổi trong năm qua.</p>
```

Thông thường không cần gắn sponsored, ugc hoặc nofollow. Không nên nofollow mọi liên kết ngoài một cách máy móc, vì liên kết biên tập hữu ích là một phần bình thường của nội dung web.

### 2.2. Liên kết quảng cáo hoặc tài trợ

Dùng sponsored khi liên kết được tạo ra từ quan hệ quảng cáo, tài trợ hoặc thỏa thuận có bồi hoàn. Quan hệ này có thể bao gồm:

- Bên thứ ba trả tiền để được đặt liên kết.
- Nhà tài trợ cung cấp sản phẩm, dịch vụ hoặc lợi ích để đổi lấy nội dung có liên kết.
- Website nhận hoa hồng khi người dùng mua qua liên kết.
- Bài viết hoặc vị trí hiển thị được bán như một phần của gói quảng cáo.
- Đối tác có thỏa thuận thương mại yêu cầu đặt liên kết.

Ví dụ liên kết affiliate:

```html
<a href="https://shop.example/track?ref=publisher"
   rel="sponsored">Mua sản phẩm tại cửa hàng đối tác</a>
```

Ví dụ bài viết được tài trợ:

```html
<p>Nội dung được tài trợ bởi đối tác.
<a href="https://partner.example/product/"
   rel="sponsored">Tìm hiểu sản phẩm</a>.</p>
```

Sponsored mô tả bản chất thương mại của liên kết. Nó không thay thế việc công khai rõ ràng nội dung quảng cáo hoặc quan hệ tài trợ cho độc giả khi pháp luật hay quy định nền tảng yêu cầu.

### 2.3. Liên kết do người dùng tạo

Dùng ugc cho liên kết xuất hiện trong nội dung do người dùng đóng góp, ví dụ:

- Bình luận trên bài viết.
- Bài đăng trong diễn đàn.
- Hồ sơ cộng đồng do thành viên tự điền.
- Đánh giá hoặc câu trả lời do người dùng gửi.
- Nội dung hỏi đáp và thảo luận.

Ví dụ:

```html
<article class="comment">
  <p>Tôi tham khảo thêm hướng dẫn tại
    <a href="https://community.example/guide/"
       rel="ugc">trang hướng dẫn cộng đồng</a>.
  </p>
</article>
```

UGC cho biết liên kết xuất phát từ nội dung do người dùng tạo. Website vẫn nên có cơ chế kiểm duyệt spam, xử lý lạm dụng và bảo vệ người dùng. Gắn ugc không làm cho nội dung độc hại hoặc quảng cáo trá hình trở nên chấp nhận được.

### 2.4. Liên kết không muốn bảo chứng

Dùng nofollow khi website không muốn thể hiện sự bảo chứng hoặc mối liên hệ biên tập thông thường với URL đích, và liên kết không được mô tả phù hợp hơn bằng sponsored hoặc ugc.

Ví dụ:

```html
<a href="https://unverified.example/"
   rel="nofollow">Trang bên ngoài chưa được xác minh</a>
```

Không nên dùng nofollow như nhãn chung cho mọi website bên ngoài. Nếu liên kết là quảng cáo hoặc affiliate, sponsored mô tả bối cảnh rõ hơn. Nếu liên kết do người dùng tạo, ugc mô tả nguồn gốc nội dung rõ hơn.

### 2.5. Bảng quyết định nhanh

| Câu hỏi về liên kết | Cách chọn |
| --- | --- |
| Có trả tiền, hoa hồng, tài trợ hoặc lợi ích để đặt liên kết không? | sponsored |
| Người dùng tự tạo nội dung chứa liên kết? | ugc |
| Website không muốn bảo chứng URL, nhưng không phải quan hệ trả phí hay UGC? | nofollow |
| Biên tập viên chọn nguồn để trích dẫn hoặc bổ sung thông tin và sẵn sàng giới thiệu? | Liên kết thường, không cần ba giá trị trên |
| Có nhiều bối cảnh cùng áp dụng? | Kết hợp các token mô tả đúng từng bối cảnh |

Thứ tự ưu tiên thực tế là nhận diện bản chất liên kết trước, rồi mới quyết định thuộc tính. Không dùng nofollow để che giấu một liên kết trả phí khi sponsored mới là mô tả phù hợp.

## 3. Hiểu rõ rel="sponsored"

### 3.1. Khi nào cần sponsored?

Sponsored phù hợp với liên kết đặt do quan hệ thương mại hoặc bồi hoàn. Điều quan trọng là bản chất của thỏa thuận, không chỉ việc tiền có được chuyển trực tiếp hay không.

Ví dụ:

- Một thương hiệu trả phí để bài viết giới thiệu sản phẩm và đặt liên kết.
- Một nhà cung cấp tặng sản phẩm để đổi lấy bài đánh giá có liên kết.
- Website nhận hoa hồng khi người đọc đặt dịch vụ qua liên kết.
- Một nhà tài trợ cung cấp lợi ích để có vị trí liên kết trên trang sự kiện.
- Một đối tác thanh toán chi phí cho bài đăng có chứa liên kết đến trang của họ.

Nếu có lợi ích đổi lấy việc đặt liên kết, cần đánh giá và thường gắn sponsored theo hướng dẫn của Google.

### 3.2. Affiliate link

Liên kết affiliate thường tạo doanh thu khi người dùng mua hàng hoặc thực hiện hành động qua mã giới thiệu. Đây là quan hệ thương mại dù người viết vẫn có thể đánh giá sản phẩm độc lập.

Ví dụ:

```html
<a href="https://merchant.example/product/?affiliate_id=abc"
   rel="sponsored">Xem giá tại nhà bán lẻ</a>
```

Website nên:

- Đánh dấu các liên kết affiliate bằng sponsored.
- Công khai quan hệ affiliate cho người đọc theo yêu cầu áp dụng.
- Chỉ giới thiệu sản phẩm phù hợp và có nội dung đánh giá hữu ích.
- Không tạo hàng loạt trang mỏng chỉ để đặt liên kết kiếm hoa hồng.
- Kiểm tra redirect và đích đến để bảo đảm người dùng không bị chuyển hướng bất ngờ.

### 3.3. Bài viết tài trợ nhưng có nội dung biên tập

Một bài tài trợ có thể chứa cả liên kết đến nhà tài trợ và liên kết biên tập đến nguồn độc lập. Không cần gắn sponsored cho mọi liên kết trong bài chỉ vì toàn bài có tài trợ. Hãy phân loại từng liên kết theo mối quan hệ thực tế:

- Liên kết đến nhà tài trợ theo thỏa thuận: sponsored.
- Liên kết đến nguồn nghiên cứu độc lập do tác giả tự chọn: có thể là liên kết thường.
- Liên kết người đọc gửi trong phần bình luận: ugc.
- Liên kết không muốn bảo chứng trong một ngữ cảnh riêng: nofollow nếu phù hợp.

Nhãn sponsored trên một liên kết không tự động áp dụng cho mọi liên kết khác trên trang.

### 3.4. Quà tặng, sản phẩm mẫu và lợi ích phi tiền mặt

Quan hệ thương mại không chỉ giới hạn ở thanh toán bằng tiền. Sản phẩm miễn phí, chuyến đi, dịch vụ hoặc lợi ích khác có thể là một phần thỏa thuận nội dung. Cần ghi nhận bối cảnh và áp dụng thuộc tính phù hợp, đồng thời công khai cho độc giả theo quy định.

### 3.5. Không dùng sponsored để hợp thức hóa link scheme

Gắn sponsored là cách khai báo đúng bản chất của liên kết quảng cáo, nhưng không có nghĩa mọi chiến thuật mua bán liên kết đều trở thành chiến lược SEO an toàn. Cần tránh:

- Mua liên kết nhằm thao túng thứ hạng.
- Trao đổi sản phẩm/dịch vụ chỉ để nhận liên kết không được đánh dấu.
- Mạng lưới bài viết tài trợ có anchor text tối ưu quá mức.
- Quảng cáo được trình bày như trích dẫn biên tập độc lập.
- Tự động tạo liên kết trả phí hàng loạt trên nhiều website.

Hãy phân biệt hoạt động quảng cáo minh bạch với việc mua liên kết nhằm thao túng tín hiệu xếp hạng.

## 4. Hiểu rõ rel="ugc"

### 4.1. Nội dung nào được xem là UGC?

UGC là nội dung do người dùng tạo hoặc đóng góp, không phải nội dung do chủ website trực tiếp biên tập như một bài viết của đội ngũ. Ví dụ:

- Bình luận dưới bài blog.
- Chủ đề và câu trả lời trên diễn đàn.
- Bài đăng cộng đồng.
- Nội dung mô tả trong hồ sơ thành viên.
- Đánh giá sản phẩm do khách hàng gửi.

Nếu liên kết được đặt trong nội dung đó, ugc thường là thuộc tính phù hợp.

### 4.2. Ví dụ bình luận

```html
<div class="user-comment">
  <p>Đây là tài liệu tôi thấy hữu ích:
    <a href="https://docs.example/topic/"
       rel="ugc">Tài liệu tham khảo</a>.
  </p>
</div>
```

Nếu website không muốn bảo chứng liên kết do người dùng gửi, có thể kết hợp ugc và nofollow:

```html
<a href="https://unknown.example/"
   rel="ugc nofollow">Liên kết do thành viên gửi</a>
```

Việc kết hợp phụ thuộc chính sách kiểm duyệt và mức độ tin cậy của nền tảng. UGC mô tả nguồn gốc nội dung; nofollow bổ sung tín hiệu không bảo chứng.

### 4.3. Khi cộng đồng có kiểm duyệt

Kiểm duyệt tốt không làm thay đổi nguồn gốc của nội dung. Một bình luận được duyệt vẫn là nội dung do người dùng tạo. Vì vậy, ugc vẫn phù hợp với liên kết trong bình luận đã được kiểm duyệt.

Ngược lại, nếu biên tập viên lấy nội dung người dùng gửi, kiểm chứng và viết lại thành một bài biên tập độc lập, các liên kết trong bài có thể được đánh giá theo quyết định biên tập mới. Không nên tự động giữ hoặc xóa ugc mà không xét cách nội dung được xuất bản.

### 4.4. Kiểm soát spam trong UGC

Thuộc tính rel chỉ là một phần của quản trị cộng đồng. Website nên:

- Yêu cầu xác thực phù hợp trước khi đăng.
- Giới hạn tần suất gửi liên kết.
- Phát hiện nội dung lặp, anchor text nhồi từ khóa và redirect đáng ngờ.
- Có hàng chờ kiểm duyệt cho tài khoản mới hoặc liên kết rủi ro.
- Cho phép báo cáo nội dung spam.
- Gỡ hoặc vô hiệu hóa liên kết độc hại.
- Ghi lại lịch sử kiểm duyệt và người xử lý.

Không dùng ugc làm lý do để bỏ mặc spam trong bình luận hoặc diễn đàn.

## 5. Hiểu rõ rel="nofollow"

### 5.1. Khi nào dùng nofollow?

Nofollow phù hợp khi website không muốn thể hiện sự bảo chứng hoặc liên kết biên tập thông thường với đích đến, và không có quan hệ trả phí hay UGC cần được mô tả cụ thể hơn.

Một số trường hợp:

- Liên kết người dùng gửi nhưng không có cơ chế phân loại nguồn UGC riêng.
- Liên kết đến một trang chưa thể xác minh trong một ngữ cảnh cần thận trọng.
- Liên kết được giữ lại để cung cấp thông tin nhưng website không muốn xác nhận nội dung đích.

Nếu bản chất liên kết là quảng cáo, tài trợ hoặc affiliate, sponsored thường mô tả rõ hơn. Nếu liên kết nằm trong bình luận hoặc diễn đàn, ugc thường mô tả rõ hơn.

### 5.2. Nofollow không phải lệnh chặn crawl

Không nên dùng nofollow để:

- Chặn một URL khỏi Google.
- Bảo đảm trang đích không được index.
- Thay robots.txt.
- Thay meta robots noindex.
- Thay cơ chế xác thực hoặc kiểm soát truy cập.

Google có thể tìm thấy URL qua các đường dẫn khác và có thể xử lý nofollow như một tín hiệu gợi ý. Nếu cần ngăn nội dung riêng tư truy cập công khai, phải dùng xác thực và kiểm soát truy cập ở máy chủ. Nếu muốn trang không được lập chỉ mục, cần dùng phương án kiểm soát index phù hợp và cho phép crawler truy cập để đọc chỉ thị khi cần.

### 5.3. Không nofollow mọi liên kết ngoài

Liên kết biên tập đến nghiên cứu, tiêu chuẩn, tài liệu chính thức và nguồn tham khảo đáng tin cậy có thể giúp người đọc xác minh thông tin. Gắn nofollow hàng loạt có thể làm mất sự phân biệt giữa liên kết biên tập và liên kết không muốn bảo chứng.

Hãy chọn theo bối cảnh, không theo vị trí ngoài website.

### 5.4. Không dùng nofollow để PageRank sculpting

Nofollow không phải công cụ điều hướng PageRank nội bộ. Không nên gắn nofollow cho liên kết menu, breadcrumb, danh mục hoặc liên kết nội bộ chỉ nhằm giữ lại tín hiệu xếp hạng cho một số trang. Hãy xây dựng kiến trúc liên kết nội bộ rõ ràng và kiểm soát crawl bằng các cơ chế phù hợp với mục tiêu thực tế.

## 6. Kết hợp nhiều giá trị rel

### 6.1. Vì sao có thể cần nhiều token?

Một liên kết có thể đồng thời có nhiều đặc điểm. Ví dụ, người dùng đăng một liên kết trong bài viết được tài trợ; liên kết đó vừa là UGC vừa thuộc nội dung có tài trợ. Có thể mô tả cả hai bối cảnh bằng các token tương ứng.

Ví dụ:

```html
<a href="https://partner.example/offer/"
   rel="sponsored ugc">Ưu đãi được đăng trong nội dung cộng đồng tài trợ</a>
```

Nếu website cũng không muốn bảo chứng đích đến, có thể bổ sung nofollow:

```html
<a href="https://unknown.example/"
   rel="ugc nofollow">Liên kết cộng đồng chưa được xác minh</a>
```

### 6.2. Sponsored kết hợp nofollow

Trong một số hệ thống, có thể gặp:

```html
<a href="https://advertiser.example/"
   rel="sponsored nofollow">Nội dung quảng cáo</a>
```

Sponsored mô tả quan hệ trả phí; nofollow bổ sung tín hiệu không bảo chứng. Với quảng cáo hoặc affiliate, sponsored là nhãn quan trọng cần có. Không chỉ dùng nofollow để tránh khai báo bản chất thương mại.

### 6.3. Không cần thêm mọi token cho an toàn

Không gắn đồng thời sponsored ugc nofollow vào mọi liên kết. Chỉ chọn token có ý nghĩa với mối quan hệ thực tế. Việc thêm tất cả làm mất khả năng phân loại và gây khó khăn khi audit.

### 6.4. Token rel khác

Các giá trị như noopener và noreferrer có mục đích khác, thường liên quan đến hành vi mở cửa sổ hoặc quyền riêng tư khi dùng target="_blank". Chúng không thay thế sponsored, ugc hoặc nofollow.

Ví dụ:

```html
<a href="https://partner.example/"
   target="_blank"
   rel="sponsored noopener noreferrer">Mở trang đối tác</a>
```

Trong ví dụ này, sponsored mô tả quan hệ thương mại; noopener và noreferrer phục vụ mục đích kỹ thuật khác. Không nên nhầm lẫn các token này với nhau.

## 7. Cây quyết định chọn thuộc tính

Có thể áp dụng quy trình sau cho từng liên kết:

1. Liên kết có được đặt do thanh toán, hoa hồng, quà tặng, tài trợ hoặc thỏa thuận lợi ích không? Nếu có, dùng sponsored.
2. Nếu không, liên kết có nằm trong nội dung do người dùng tạo không? Nếu có, dùng ugc.
3. Nếu không, website có muốn bảo chứng hoặc giới thiệu URL đích không? Nếu có, dùng liên kết thông thường.
4. Nếu website không muốn bảo chứng và không có nhãn sponsored/ugc phù hợp, dùng nofollow.
5. Nếu có nhiều bối cảnh đồng thời, kết hợp các token cần thiết.

Đây là quy trình phân loại để hỗ trợ biên tập. Trường hợp phức tạp cần xem hợp đồng, cách nội dung được tạo và chính sách hiện hành.

## 8. Quy định triển khai trong CMS và nền tảng xuất bản

### 8.1. Gắn thuộc tính tại nơi tạo liên kết

Tốt nhất là hệ thống xác định loại liên kết ngay khi người dùng hoặc biên tập viên tạo nó:

- Module quảng cáo tạo liên kết sponsored.
- Hệ thống affiliate đánh dấu liên kết sponsored.
- Bình luận và diễn đàn tạo liên kết ugc.
- Biên tập viên có thể chọn liên kết thường hoặc nofollow dựa trên đánh giá.

Không đợi đến khi crawler phát hiện liên kết rồi mới sửa thủ công hàng nghìn URL.

### 8.2. Thiết kế trường dữ liệu rõ ràng

Trong CMS, có thể lưu:

- URL đích.
- Anchor text.
- Vị trí liên kết.
- Người tạo nội dung.
- Nguồn nội dung: editorial, paid, affiliate, user-generated.
- Có trao đổi lợi ích hay không.
- Các token rel được áp dụng.
- Trạng thái kiểm duyệt.
- Ngày tạo và ngày rà soát.

Không nên để một checkbox duy nhất tên “nofollow” đại diện cho mọi tình huống. Người biên tập cần chọn bối cảnh hoặc loại liên kết, hệ thống sẽ sinh token phù hợp.

### 8.3. Mẫu chính sách cho các nhóm nội dung

| Thành phần website | Chính sách mặc định |
| --- | --- |
| Bài biên tập do đội ngũ viết | Liên kết thường; đánh giá từng trường hợp cần nofollow. |
| Bài quảng cáo hoặc tài trợ | sponsored cho liên kết theo thỏa thuận thương mại. |
| Liên kết affiliate | sponsored. |
| Bình luận | ugc; có thể kết hợp nofollow theo chính sách kiểm duyệt. |
| Diễn đàn | ugc; có thể kết hợp nofollow cho liên kết chưa tin cậy. |
| Hồ sơ thành viên tự nhập URL | ugc. |
| Link widget có trả phí | sponsored. |
| Liên kết ngoài được giữ lại nhưng không bảo chứng | nofollow nếu không thuộc nhóm sponsored/ugc. |

Đây là chính sách khởi đầu; cần điều chỉnh theo cách nội dung được tạo và kiểm duyệt trên nền tảng thực tế.

### 8.4. Kiểm soát liên kết do bên thứ ba chèn

Các plugin, widget, mã affiliate và hệ thống quảng cáo có thể tự thêm liên kết. Cần kiểm tra HTML cuối cùng mà trình duyệt và crawler nhận được:

- Thuộc tính rel có được giữ lại sau render không?
- JavaScript có thay đổi URL hoặc rel không?
- Link có đi qua redirect trung gian không?
- Hệ thống có vô tình xóa sponsored/ugc khi làm sạch HTML không?
- Một thành phần có tạo liên kết hàng loạt trên toàn site không?

Không chỉ kiểm tra giao diện trong CMS; cần xem mã HTML/rendered DOM ở trang đã xuất bản.

## 9. Minh bạch với độc giả và tuân thủ chính sách

### 9.1. rel không thay thế disclosure

Thuộc tính rel là thông tin kỹ thuật dành cho công cụ tìm kiếm và hệ thống xử lý liên kết. Nó không tự giải thích cho người đọc rằng nội dung được trả phí, có hoa hồng hoặc do nhà tài trợ cung cấp.

Với nội dung tài trợ hoặc affiliate, hãy công khai quan hệ thương mại bằng ngôn ngữ dễ hiểu ở vị trí người đọc có thể nhận biết. Tuân thủ quy định quảng cáo, bảo vệ người tiêu dùng và chính sách nền tảng áp dụng tại thị trường.

### 9.2. Giữ độc lập biên tập

Nội dung tài trợ vẫn cần có giá trị cho độc giả:

- Nêu rõ sản phẩm hoặc dịch vụ được giới thiệu.
- Kiểm tra tuyên bố và dữ liệu.
- Không giả làm đánh giá độc lập nếu có quan hệ lợi ích.
- Không hứa hẹn kết quả không có căn cứ.
- Tách ý kiến biên tập khỏi thông điệp quảng cáo.

Sponsored không biến một bài nội dung mỏng thành nội dung hữu ích. Chất lượng và tính trung thực của nội dung vẫn quan trọng.

### 9.3. Quản lý hợp đồng và bằng chứng

Với nội dung trả phí, lưu thông tin:

- Bên đặt quảng cáo hoặc tài trợ.
- Phạm vi và thời hạn thỏa thuận.
- URL và vị trí liên kết.
- Anchor text đã duyệt.
- Loại lợi ích được trao đổi.
- Người phê duyệt.
- Ngày kiểm tra lại.

Thông tin này giúp nhóm SEO, biên tập và pháp chế xác định liên kết nào cần sponsored và xử lý khi hợp đồng thay đổi.

## 10. Audit liên kết và phát hiện sai thuộc tính

### 10.1. Lập danh sách liên kết

Thu thập các trường:

- URL trang nguồn.
- URL đích.
- Anchor text.
- Rel tokens.
- Vị trí liên kết.
- Loại nội dung.
- Nguồn tạo liên kết.
- Trạng thái HTTP và redirect của đích.

Có thể dùng crawler website, kiểm tra DOM hoặc xuất dữ liệu từ CMS. Với website lớn, nên phân đoạn theo template, thư mục, loại nội dung và thời gian xuất bản.

### 10.2. Tìm liên kết thiếu sponsored

Đối chiếu danh sách liên kết với dữ liệu hợp đồng, quảng cáo và affiliate:

- Link affiliate không có sponsored.
- Bài tài trợ có liên kết đến nhà tài trợ nhưng thiếu sponsored.
- Widget trả phí tự chèn link không được đánh dấu.
- Bài cũ được cập nhật thành tài trợ nhưng rel chưa thay đổi.

Không thể xác định mọi liên kết trả phí chỉ từ HTML; cần đối chiếu với hợp đồng và dữ liệu thương mại.

### 10.3. Tìm liên kết UGC thiếu ugc

Kiểm tra:

- Bình luận có link nhưng không có ugc.
- Bài đăng diễn đàn có link được xuất bản như liên kết biên tập.
- URL trong hồ sơ thành viên thiếu ugc.
- Plugin cộng đồng hoặc form gửi nội dung làm mất rel.

Nếu nền tảng dùng nofollow cho UGC, cần đánh giá chính sách có mô tả rõ nguồn gốc UGC hay không. Khi muốn phân loại đúng nội dung người dùng tạo, ugc là token phù hợp.

### 10.4. Phát hiện nofollow không cần thiết

Rà soát liên kết biên tập đến nguồn đáng tin cậy bị nofollow hàng loạt. Hỏi:

- Có quan hệ thương mại không?
- Có phải nội dung người dùng tạo không?
- Website thực sự không muốn bảo chứng nguồn này vì lý do gì?
- Có đang dùng nofollow để điều khiển PageRank nội bộ không?

Nếu không có lý do rõ ràng, hãy khôi phục liên kết biên tập thông thường.

### 10.5. Phân loại mức độ ưu tiên

| Mức | Ví dụ | Hành động |
| --- | --- | --- |
| Cao | Nhiều liên kết trả phí không có sponsored | Xác minh hợp đồng, sửa template và các trang bị ảnh hưởng. |
| Cao | Widget hoặc plugin tạo link thương mại hàng loạt | Tắt hoặc sửa thành phần, kiểm tra toàn bộ trang dùng thành phần đó. |
| Trung bình | UGC có nhiều link spam | Siết kiểm duyệt, thêm ugc/nofollow theo chính sách, xử lý nội dung vi phạm. |
| Trung bình | Editorial links bị nofollow hàng loạt | Xác minh chính sách và khôi phục liên kết thường khi phù hợp. |
| Thấp | Một vài liên kết thiếu token trong nội dung cũ | Sửa theo ngữ cảnh và cập nhật hướng dẫn biên tập. |

### 10.6. Theo dõi sau khi sửa

Sau khi cập nhật:

- Crawl lại các template liên quan.
- Kiểm tra HTML thực tế.
- Đối chiếu số lượng link theo từng loại.
- Kiểm tra link mới do CMS tạo.
- Theo dõi cảnh báo hoặc vấn đề chính sách trong Search Console.
- Lưu báo cáo và lịch sử thay đổi.

Không đánh giá hiệu quả chỉ bằng số lượng liên kết có sponsored/ugc/nofollow. Mục tiêu là phân loại đúng, giảm liên kết không minh bạch và duy trì chất lượng xuất bản.

## 11. Ví dụ tình huống

### Tình huống A: Bài đánh giá có hoa hồng

Một website công nghệ viết bài đánh giá máy tính. Nhà bán lẻ cung cấp link affiliate; website nhận hoa hồng khi người đọc mua hàng. Tác giả tự viết đánh giá và không nhận tiền để thay đổi kết luận.

Quyết định:

- Liên kết affiliate: sponsored.
- Liên kết đến tài liệu kỹ thuật của nhà sản xuất được tác giả tự chọn để trích dẫn: liên kết thường.
- Disclosure affiliate: công khai rõ ràng cho người đọc.

### Tình huống B: Bình luận có liên kết

Người đọc đăng bình luận và thêm URL đến bài hướng dẫn cá nhân. Website duyệt bình luận trước khi xuất bản.

Quyết định:

- Liên kết trong bình luận: ugc.
- Nếu chính sách không muốn bảo chứng liên kết chưa xác minh: có thể kết hợp nofollow.
- Việc duyệt bình luận không biến nội dung thành bài biên tập của website.

### Tình huống C: Bài viết được tài trợ

Một thương hiệu tài trợ bài viết giới thiệu giải pháp của họ. Trong bài có liên kết đến thương hiệu và một nghiên cứu độc lập mà tác giả dùng làm nguồn.

Quyết định:

- Link đến thương hiệu theo thỏa thuận: sponsored.
- Link nghiên cứu độc lập do tác giả tự chọn: liên kết thường nếu website sẵn sàng giới thiệu nguồn.
- Hiển thị thông báo tài trợ rõ ràng.

### Tình huống D: Liên kết không muốn bảo chứng

Một bài cũ dẫn đến trang bên ngoài đã thay đổi nội dung. Website vẫn giữ link để người đọc hiểu lịch sử nhưng không còn muốn xác nhận nội dung hiện tại.

Quyết định:

- Kiểm tra xem URL có còn hữu ích và an toàn không.
- Nếu giữ lại nhưng không bảo chứng, có thể dùng nofollow.
- Nếu đích đến độc hại hoặc gây hiểu lầm, gỡ liên kết hoặc thay bằng nguồn phù hợp; nofollow không làm cho URL nguy hiểm trở nên an toàn.

### Tình huống E: Nội dung cộng đồng được tài trợ

Một đối tác tài trợ cuộc thi cộng đồng và người tham gia đăng bài có liên kết đến trang chương trình.

Quyết định:

- Xác định liên kết được đặt theo thỏa thuận tài trợ và trong nội dung người dùng tạo.
- Có thể kết hợp sponsored và ugc để mô tả cả hai bối cảnh.
- Công khai tài trợ và kiểm duyệt nội dung theo quy định cuộc thi.

## 12. Những lỗi thường gặp

- **Gắn nofollow cho mọi liên kết ngoài:** không phân biệt nguồn biên tập hữu ích và liên kết cần hạn chế bảo chứng.
- **Dùng nofollow cho affiliate thay vì sponsored:** không mô tả rõ bản chất thương mại.
- **Dùng sponsored cho mọi liên kết do người dùng gửi:** không phản ánh nguồn UGC nếu không có quan hệ thương mại.
- **Bỏ rel trên bài tài trợ:** khiến liên kết thương mại không được phân loại đúng.
- **Nghĩ rằng rel thay thế disclosure:** người đọc vẫn cần biết quan hệ tài trợ hoặc affiliate.
- **Nghĩ rằng nofollow chặn crawl/index:** hiểu sai vai trò của thuộc tính.
- **Dùng nofollow để sculpt PageRank:** lạm dụng thuộc tính thay cho kiến trúc liên kết hợp lý.
- **Gắn cả ba token cho mọi link:** làm mất ý nghĩa phân loại.
- **Chỉ sửa một link trong khi template vẫn sai:** lỗi tiếp tục xuất hiện ở trang mới.
- **Không kiểm tra HTML sau render:** plugin hoặc JavaScript có thể thay đổi thuộc tính.
- **Coi UGC đã duyệt là editorial:** bỏ qua nguồn gốc nội dung do người dùng tạo.
- **Cho rằng sponsored hợp thức hóa mọi hình thức mua link:** vẫn phải tuân thủ chính sách link spam.
- **Không audit liên kết affiliate cũ:** các URL cũ có thể vẫn tạo doanh thu và cần được đánh dấu.
- **Không ghi lại thỏa thuận:** khó xác định bản chất link khi nhân sự hoặc hợp đồng thay đổi.

## 13. Checklist nghiệm thu

### Phân loại bối cảnh

- [ ] Xác định ai tạo và kiểm soát nội dung chứa liên kết.
- [ ] Xác định có tiền, hoa hồng, quà tặng hoặc lợi ích trao đổi hay không.
- [ ] Phân biệt liên kết biên tập, tài trợ, affiliate và UGC.
- [ ] Xác định website có muốn bảo chứng URL đích không.

### Thuộc tính rel

- [ ] Liên kết trả phí/tài trợ/affiliate dùng sponsored.
- [ ] Liên kết trong nội dung người dùng tạo dùng ugc.
- [ ] Nofollow dùng khi không muốn bảo chứng và không có nhãn cụ thể phù hợp hơn.
- [ ] Token được kết hợp khi nhiều bối cảnh cùng áp dụng.
- [ ] Liên kết biên tập thông thường không bị nofollow hàng loạt.
- [ ] Không dùng rel như lệnh chặn crawl hoặc index.

### Quản trị và minh bạch

- [ ] Nội dung tài trợ và affiliate được công khai cho độc giả.
- [ ] CMS lưu nguồn gốc và quan hệ thương mại của liên kết.
- [ ] Bình luận/diễn đàn có cơ chế chống spam.
- [ ] Plugin, widget và affiliate system sinh đúng rel.
- [ ] Có người sở hữu và quy trình rà soát liên kết.

### Audit

- [ ] Crawl được URL nguồn, URL đích, anchor và rel tokens.
- [ ] Đối chiếu liên kết trả phí với hợp đồng/affiliate data.
- [ ] Kiểm tra UGC theo template.
- [ ] Rà soát nofollow không cần thiết.
- [ ] Kiểm tra HTML sau render.
- [ ] Lưu báo cáo và xác minh sau sửa.

## 14. Nguồn tham khảo chính thức

- [Google Search Central: Qualify your outbound links](https://developers.google.com/search/docs/crawling-indexing/qualify-outbound-links): hướng dẫn dùng sponsored, ugc và nofollow.
- [Google Search Central: Spam policies for Google web search — Link spam](https://developers.google.com/search/docs/essentials/spam-policies#link-spam): các hành vi liên kết có thể bị xem là spam.
- [WHATWG HTML Living Standard: Links](https://html.spec.whatwg.org/multipage/links.html): định nghĩa và xử lý liên kết trong HTML.

## Kết luận

Chọn sponsored, ugc hoặc nofollow dựa trên nguồn gốc và quan hệ thực tế của liên kết. Sponsored dành cho quảng cáo, tài trợ, affiliate và thỏa thuận lợi ích; ugc dành cho liên kết trong nội dung người dùng tạo; nofollow dùng khi website không muốn bảo chứng và không có nhãn cụ thể phù hợp hơn. Liên kết biên tập thông thường không cần bị gắn nofollow chỉ vì trỏ ra ngoài. Có thể kết hợp token khi nhiều bối cảnh cùng tồn tại, nhưng không gắn tất cả một cách máy móc. Hãy đưa quy tắc vào CMS, công khai quan hệ thương mại với độc giả, kiểm duyệt UGC và audit HTML sau render. rel là tín hiệu mô tả mối quan hệ của liên kết, không phải công cụ chặn crawl/index hay cách hợp thức hóa chiến thuật mua bán liên kết nhằm thao túng thứ hạng.
