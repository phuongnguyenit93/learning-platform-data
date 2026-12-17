## Chọn DiscussionForumPosting hoặc QAPage theo cấu trúc thảo luận và quy tắc câu trả lời

Khi một website có nội dung do cộng đồng tạo ra, dữ liệu có cấu trúc giúp công cụ tìm kiếm hiểu trang đang mô tả một bài đăng thảo luận, một phản hồi hay một câu hỏi cùng các câu trả lời. Hai kiểu thường được cân nhắc là DiscussionForumPosting và QAPage. Chúng có liên quan nhưng không thể thay thế tùy ý cho nhau.

DiscussionForumPosting mô tả một bài đăng gốc mở đầu cuộc thảo luận, thường có nhiều bình luận hoặc phản hồi nối tiếp. QAPage mô tả một trang tập trung vào đúng một câu hỏi cùng các câu trả lời cho câu hỏi đó. Việc chọn kiểu dữ liệu phải dựa trên cấu trúc nội dung và cách người dùng tương tác thật trên trang, không dựa đơn thuần vào việc trang có dấu hỏi, có bình luận hoặc có chữ “hỏi đáp” trong tiêu đề.

Bài học này giúp phân biệt hai mô hình, xác định điều kiện đủ và trường hợp không được dùng, chọn kiểu dữ liệu theo cấu trúc diễn đàn, thiết kế JSON-LD hoặc Microdata, biểu diễn bài đăng, bình luận, câu hỏi, câu trả lời và phân trang, đồng thời kiểm tra tính nhất quán giữa markup với nội dung hiển thị. Mục tiêu là mô tả trung thực nội dung cộng đồng để công cụ tìm kiếm hiểu đúng trang, không tạo dữ liệu giả hoặc kỳ vọng chắc chắn về kết quả hiển thị.

## 1. Vì sao cần chọn đúng kiểu dữ liệu?

Structured data là cách mô tả nội dung bằng một từ vựng có cấu trúc để máy có thể hiểu các thực thể và quan hệ trên trang. Schema.org cung cấp các kiểu như DiscussionForumPosting, QAPage, Question, Answer và Comment. Google hỗ trợ một số thuộc tính và quy tắc riêng khi sử dụng các kiểu này trong Search.

Nếu website chọn sai loại:

- Một blog do biên tập viên viết có phần bình luận có thể bị mô tả nhầm thành bài đăng diễn đàn do người dùng tạo.
- Một trang FAQ có nhiều câu hỏi có thể bị gắn QAPage dù QAPage chỉ dành cho một câu hỏi chính trên mỗi trang.
- Một câu hỏi cộng đồng có nhiều câu trả lời có thể bị đánh dấu như một thảo luận tổng quát, khiến cấu trúc hỏi đáp không được mô tả rõ.
- Bình luận làm rõ câu hỏi có thể bị đánh dấu nhầm thành câu trả lời.
- Câu trả lời mới nhất có thể bị gắn acceptedAnswer dù chưa từng được người hỏi, quản trị viên hoặc cơ chế bình chọn chấp nhận.

Google khuyến nghị dùng Q&A markup khi cấu trúc diễn đàn chủ yếu là câu hỏi và câu trả lời. Nếu website có thảo luận tổng quát, không chủ yếu theo mô hình hỏi đáp, DiscussionForumPosting thường phù hợp hơn. Việc chọn đúng kiểu giúp mô tả nội dung sát với thực tế và giảm lỗi dữ liệu có cấu trúc.

## 2. Hai mô hình nội dung khác nhau

### 2.1. DiscussionForumPosting: một bài đăng mở đầu cuộc thảo luận

DiscussionForumPosting đại diện cho một bài đăng gốc do người dùng tạo trên diễn đàn hoặc nền tảng cộng đồng. Bài đăng có thể chia sẻ trải nghiệm, quan điểm, câu chuyện, hình ảnh, video, liên kết hoặc một chủ đề cần trao đổi. Người khác phản hồi bằng bình luận; các phản hồi có thể tiếp tục tạo thành nhánh hội thoại.

Ví dụ:

- Một thành viên chia sẻ kinh nghiệm nâng cấp máy tính và các thành viên khác thảo luận về linh kiện.
- Người chơi đăng bài kể về chiến thuật trong một trò chơi, sau đó cộng đồng góp ý.
- Một người dùng đăng ảnh chuyến đi và nhận các bình luận hỏi địa điểm, thời gian hoặc kinh nghiệm.
- Một thành viên chia sẻ liên kết đến một bài nghiên cứu để mở cuộc trao đổi.

Trọng tâm của trang là bài đăng và cuộc thảo luận xoay quanh bài đăng đó. Nội dung phản hồi thường được biểu diễn bằng Comment, có thể lồng nhau nếu diễn đàn hỗ trợ trả lời theo nhánh.

### 2.2. QAPage: một câu hỏi và các câu trả lời

QAPage mô tả một trang tập trung vào một câu hỏi cụ thể cùng các câu trả lời cho câu hỏi đó. Mỗi trang chỉ nên có một thực thể QAPage và đúng một Question chính nằm trong thuộc tính mainEntity.

Ví dụ:

- Một người hỏi cách khắc phục lỗi kết nối trên một thiết bị; thành viên khác gửi các câu trả lời.
- Khách hàng đặt một câu hỏi kỹ thuật cụ thể và những người dùng khác đề xuất cách giải quyết.
- Một người gửi câu hỏi bài tập; chuyên gia hoặc giáo viên chọn câu trả lời đúng theo quy trình của nền tảng giáo dục.

Trong QAPage, nội dung được phân loại rõ:

- Question: câu hỏi chính.
- Answer: câu trả lời cho câu hỏi.
- acceptedAnswer: câu trả lời được chấp nhận hoặc xác định là câu trả lời hàng đầu theo cơ chế thật của website.
- suggestedAnswer: câu trả lời có thể hữu ích nhưng chưa được chấp nhận là câu trả lời hàng đầu.
- Comment: lời làm rõ hoặc thảo luận về câu hỏi hay câu trả lời, không phải câu trả lời cho câu hỏi.

## 3. Bảng so sánh nhanh

| Tiêu chí | DiscussionForumPosting | QAPage |
|---|---|---|
| Nội dung chính | Một bài đăng mở đầu thảo luận | Một câu hỏi cụ thể |
| Mô hình tương tác | Bình luận và phản hồi, có thể nhiều nhánh | Các câu trả lời cho cùng một câu hỏi, có thể có bình luận làm rõ |
| Nội dung thường gặp | Chia sẻ trải nghiệm, quan điểm, chủ đề cộng đồng | Hỏi một vấn đề và nhận các phương án trả lời |
| Tác giả chính | Người tạo bài đăng | Người đặt câu hỏi |
| Kiểu phản hồi | Comment | Answer hoặc Comment tùy chức năng |
| Điều kiện đặc biệt | Bài đăng do người dùng tạo | Người dùng có thể gửi câu trả lời; có ngoại lệ cho Q&A bài tập giáo dục |
| Trường hợp điển hình | Diễn đàn tổng quát, cộng đồng sở thích, mạng xã hội | Trang hỏi đáp, hỗ trợ kỹ thuật theo từng câu hỏi |
| Cấu trúc chính | DiscussionForumPosting với comment | QAPage với mainEntity là Question |

Quy tắc quyết định không phải “có nhiều bình luận thì dùng DiscussionForumPosting” hay “có một câu hỏi trong tiêu đề thì dùng QAPage”. Cần xem mục đích của trang, kiểu nội dung gốc và cách nền tảng cho phép người dùng phản hồi.

## 4. Cây quyết định chọn loại markup

Hãy lần lượt trả lời các câu hỏi:

1. Trang có phải nội dung do người dùng tạo ra trên website không?
   - Nếu không, không dùng DiscussionForumPosting chỉ vì bài có phần bình luận. Xem xét kiểu phù hợp với nội dung biên tập, chẳng hạn Article hoặc BlogPosting nếu đủ điều kiện.
2. Trang có tập trung vào đúng một câu hỏi cùng các câu trả lời cho câu hỏi đó không?
   - Nếu có, tiếp tục kiểm tra điều kiện QAPage.
3. Người dùng có thể gửi câu trả lời cho câu hỏi không?
   - Nếu có, QAPage có thể phù hợp.
   - Nếu không, thông thường không dùng QAPage. Ngoại lệ là một số trang Q&A giáo dục tập trung vào câu hỏi bài tập do người dùng gửi, có một câu trả lời do chuyên gia nội bộ cung cấp hoặc lựa chọn.
4. Nếu trang là bài đăng cộng đồng mở để chia sẻ, trao đổi hoặc phản hồi theo chủ đề chung, không có cấu trúc hỏi đáp chủ đạo, chọn DiscussionForumPosting.
5. Nếu trang là danh sách nhiều bài đăng hoặc nhiều câu hỏi, không đánh dấu toàn bộ trang danh mục thành một DiscussionForumPosting hoặc QAPage cho một mục bất kỳ. Có thể mô tả danh sách bằng Collection hoặc ItemList khi phù hợp.

Sơ đồ:

    Trang có nội dung do người dùng tạo?
             |
        +----+----+
        |         |
       Không      Có
        |         |
  Chọn kiểu nội   Trang tập trung vào một câu hỏi
  dung biên tập?  và các câu trả lời?
                  |
             +----+----+
             |         |
            Không      Có
             |         |
     DiscussionForum   Người dùng có thể
        Posting         gửi câu trả lời?
                        |
                   +----+----+
                   |         |
                  Có        Không
                   |         |
                 QAPage   Không dùng QAPage
                          (trừ ngoại lệ giáo dục)

Nếu một diễn đàn có nhiều khu vực, có thể dùng các loại markup khác nhau cho từng mẫu trang. Không áp dụng một kiểu dữ liệu cho toàn bộ website nếu nội dung của các trang không giống nhau.

## 5. Điều kiện dùng DiscussionForumPosting

Google thiết kế DiscussionForumPosting cho bài đăng do người dùng tạo trên website. Bài đăng phải là nội dung mở đầu chủ đề hoặc một bài đăng được chia sẻ trong môi trường cộng đồng.

### 5.1. Trường hợp phù hợp

- Diễn đàn cộng đồng có bài đăng và phản hồi.
- Nền tảng thảo luận chuyên môn nơi thành viên chia sẻ kinh nghiệm.
- Cộng đồng trò chơi có chủ đề, hình ảnh và bình luận.
- Nền tảng xã hội có bài đăng và trả lời.
- Một chủ đề thảo luận mà nội dung chính là trải nghiệm hoặc quan điểm của thành viên.

### 5.2. Trường hợp không phù hợp

- Bài viết blog do nhân viên hoặc biên tập viên của website viết, kể cả khi cho phép bình luận.
- Bài quảng bá hoặc bài biên tập được trình bày như nội dung người dùng.
- Đánh giá sản phẩm của khách hàng; loại nội dung này cần xem kiểu Review hoặc AggregateRating phù hợp, không dùng DiscussionForumPosting.
- Trang danh mục liệt kê nhiều bài đăng nhưng không tập trung vào một bài cụ thể.
- Nội dung do website viết thay người dùng hoặc do đại diện nhà xuất bản tạo ra.

Một website cộng đồng có thể chứa cả bài do người dùng viết và bài thông báo do quản trị viên biên tập. Chỉ dùng DiscussionForumPosting cho nội dung thực sự là bài đăng của người dùng; không gắn markup này lên bài thông báo chính thức chỉ vì nó nằm trong giao diện diễn đàn.

### 5.3. SocialMediaPosting có thể phù hợp với nền tảng xã hội tổng quát

SocialMediaPosting là kiểu cha của DiscussionForumPosting. Google hỗ trợ SocialMediaPosting với cùng yêu cầu. Với website diễn đàn, DiscussionForumPosting thường diễn đạt chính xác hơn. Với nền tảng mạng xã hội tổng quát, SocialMediaPosting có thể phù hợp tùy cấu trúc bài đăng.

## 6. Điều kiện dùng QAPage

QAPage có điều kiện nội dung chặt chẽ hơn vì trang phải tập trung vào một câu hỏi và các câu trả lời của nó.

### 6.1. Một trang chỉ tập trung vào một câu hỏi

Mỗi trang QAPage chỉ có một Question chính nằm trong mainEntity. Không tạo một QAPage chứa danh sách nhiều câu hỏi khác nhau.

Ví dụ phù hợp:

    /questions/how-to-reset-router/

Trang tập trung vào câu hỏi “Làm thế nào để đặt lại bộ định tuyến?” cùng các câu trả lời.

Ví dụ không phù hợp:

    /faq/

Trang FAQ có hàng chục câu hỏi và câu trả lời khác nhau. Không đánh dấu trang này thành QAPage.

### 6.2. Người dùng phải có thể gửi câu trả lời

Theo hướng dẫn Google, người dùng phải có khả năng gửi câu trả lời cho câu hỏi. Một trang chỉ có một câu trả lời do chủ website viết sẵn và không có chức năng để người dùng gửi câu trả lời thay thế không đủ điều kiện thông thường cho QAPage.

Các ví dụ không phù hợp:

- FAQ do doanh nghiệp tự biên soạn, không cho người dùng gửi câu trả lời.
- Trang sản phẩm có nhiều câu hỏi và câu trả lời trên cùng một trang.
- Bài hướng dẫn hoặc blog tự trả lời một câu hỏi.
- Bài luận giải thích một chủ đề.

### 6.3. Ngoại lệ trong giáo dục

Google có đề cập trường hợp Q&A giáo dục mà trọng tâm là đưa ra câu trả lời đúng cho câu hỏi bài tập do người dùng gửi. Những trang này có thể chỉ có một câu trả lời do chuyên gia nội bộ cung cấp hoặc lựa chọn, thay vì cho cộng đồng gửi nhiều câu trả lời.

Không mở rộng ngoại lệ này cho mọi trang FAQ hoặc trang hỗ trợ doanh nghiệp. Chỉ áp dụng khi trang thực sự thuộc mô hình Q&A giáo dục theo mô tả của Google.

### 6.4. Không dùng QAPage cho mục đích quảng cáo

QAPage mô tả câu hỏi và câu trả lời thực tế. Không dùng kiểu dữ liệu này để quảng bá sản phẩm, dịch vụ hoặc tạo cảm giác có câu trả lời cộng đồng khi thực tế không có.

## 7. Phân biệt Question, Answer và Comment

Một sai lầm phổ biến là đánh dấu mọi phản hồi dưới câu hỏi thành Answer. Cần phân loại theo chức năng thực tế.

| Nội dung hiển thị | Kiểu phù hợp | Lý do |
|---|---|---|
| Câu hỏi ban đầu của thành viên | Question | Đây là vấn đề chính mà trang tập trung giải quyết. |
| Một phương án giải quyết vấn đề | Answer | Nội dung trả lời trực tiếp câu hỏi. |
| Câu trả lời được người hỏi chấp nhận | acceptedAnswer | Website có trạng thái chấp nhận thật. |
| Một câu trả lời chưa được chấp nhận | suggestedAnswer | Là một câu trả lời có thể hữu ích nhưng chưa phải câu trả lời hàng đầu. |
| “Bạn đang dùng phiên bản nào?” | Comment | Đây là câu hỏi làm rõ, không phải câu trả lời cho câu hỏi chính. |
| “Tôi gặp lỗi tương tự” | Comment hoặc bài đăng riêng tùy cấu trúc | Chia sẻ trải nghiệm, không đưa ra câu trả lời. |
| Trả lời một bình luận khác | Comment lồng nhau | Là phản hồi trong cuộc hội thoại. |

Trong QAPage, Comment có thể nằm dưới Question hoặc Answer. Comment không được tính như Answer chỉ vì nó xuất hiện trong khu vực phản hồi.

Trong DiscussionForumPosting, các phản hồi của bài đăng được mô tả bằng Comment. Không tự chuyển các bình luận thành Answer trừ khi trang thực sự là một Q&A page và đáp ứng điều kiện QAPage.

## 8. Cấu trúc thuộc tính của DiscussionForumPosting

Google yêu cầu các thuộc tính chính sau để markup DiscussionForumPosting đủ điều kiện sử dụng trong Search:

| Thuộc tính | Yêu cầu | Ý nghĩa |
|---|---|---|
| author | Bắt buộc | Người hoặc tổ chức tạo bài đăng, kiểu Person hoặc Organization. |
| author.name | Bắt buộc | Tên tác giả của bài đăng. |
| datePublished | Bắt buộc | Ngày giờ bài đăng được tạo, theo ISO 8601. |
| text hoặc image hoặc video | Bắt buộc ít nhất một | Nội dung bài đăng bằng văn bản hoặc media. |

Các thuộc tính khuyến nghị có thể gồm:

- author.url: trang hồ sơ xác định tác giả.
- comment: các bình luận hoặc phản hồi liên quan.
- commentCount: tổng số bình luận khi không phải tất cả đều được đánh dấu.
- creativeWorkStatus: dùng giá trị Deleted khi bài đã bị xóa nhưng vẫn giữ lại để bảo toàn ngữ cảnh hoặc cấu trúc thread.
- dateModified: thời điểm chỉnh sửa gần nhất nếu có.
- headline: tiêu đề bài đăng nếu có tiêu đề riêng.
- image: hình ảnh xuất hiện trong bài.
- interactionStatistic: lượt thích, lượt xem, bình luận, chia sẻ hoặc tương tác được hỗ trợ.
- isPartOf: khu vực hoặc diễn đàn chứa bài đăng.
- sharedContent: nội dung được chia sẻ hoặc trích dẫn trong bài.
- url: URL chuẩn của cuộc thảo luận.
- video: video xuất hiện trong bài.

Không thêm trường chỉ vì nó có trong ví dụ. Chỉ khai báo dữ liệu thực tế và có thể xác minh.

## 9. Ví dụ JSON-LD cho DiscussionForumPosting

Giả sử một thành viên đăng bài chia sẻ kinh nghiệm chọn bàn phím cơ. Hai thành viên phản hồi, một người đặt câu hỏi làm rõ và người đăng trả lời lại.

    <script type="application/ld+json">
    {
      "@context": "https://schema.org",
      "@type": "DiscussionForumPosting",
      "mainEntityOfPage": "https://community.example.com/topic/chon-ban-phim-co/",
      "url": "https://community.example.com/topic/chon-ban-phim-co/",
      "headline": "Kinh nghiệm chọn bàn phím cơ cho người mới",
      "text": "Mình đang tìm bàn phím cơ để gõ văn bản hằng ngày. Mọi người có thể chia sẻ kinh nghiệm chọn switch và layout phù hợp không?",
      "author": {
        "@type": "Person",
        "name": "Minh Anh",
        "url": "https://community.example.com/members/minh-anh/"
      },
      "datePublished": "2026-11-12T09:30:00+07:00",
      "commentCount": 2,
      "comment": [
        {
          "@type": "Comment",
          "text": "Bạn thường gõ trong văn phòng yên tĩnh hay ở nhà?",
          "author": {
            "@type": "Person",
            "name": "Lan"
          },
          "datePublished": "2026-11-12T10:05:00+07:00"
        },
        {
          "@type": "Comment",
          "text": "Mình thường gõ ở văn phòng nên muốn loại ít ồn.",
          "author": {
            "@type": "Person",
            "name": "Minh Anh"
          },
          "datePublished": "2026-11-12T10:18:00+07:00"
        }
      ]
    }
    </script>

Ví dụ trên minh họa một bài đăng do thành viên tạo và các phản hồi dạng Comment. Nội dung, tên người đăng, ngày giờ và URL chỉ là dữ liệu ví dụ; website thực tế phải thay bằng nội dung đang hiển thị.

### 9.1. Vì sao dùng mainEntityOfPage?

Khi URL tập trung vào một bài đăng, mainEntity hoặc mainEntityOfPage có thể xác định DiscussionForumPosting là nội dung chính của trang. Điều này giúp làm rõ quan hệ giữa WebPage và bài đăng.

Không đánh dấu một bài đăng làm mainEntity trên trang danh mục hoặc hồ sơ thành viên nếu trang đó chỉ liệt kê nhiều bài. Với trang tập hợp bài đăng có liên quan, có thể dùng Collection hoặc ItemList phù hợp.

### 9.2. Khi nào dùng headline?

headline là tiêu đề bài đăng nếu có tiêu đề riêng. Nếu bài không có tiêu đề riêng, không sao chép hoặc cắt ngắn nội dung text để tạo headline giả.

### 9.3. Khi nào dùng commentCount?

commentCount biểu thị tổng số bình luận nếu có ích, đặc biệt khi không đánh dấu tất cả bình luận trên trang. Số lượng phải khớp dữ liệu thật và cần thống nhất cách đếm giữa bình luận gốc, phản hồi lồng nhau và các trang phân trang.

## 10. Cấu trúc bình luận lồng nhau trong DiscussionForumPosting

Diễn đàn có thể hỗ trợ hai kiểu:

- Dạng tuyến tính: bài đăng gốc rồi đến danh sách phản hồi.
- Dạng phân nhánh: mỗi phản hồi có thể có phản hồi con.

Google khuyến nghị lồng Comment dưới bài đăng mà chúng phản hồi. Nếu diễn đàn có cấu trúc thread, hãy biểu diễn cây bình luận tương ứng.

Ví dụ dạng lồng:

    DiscussionForumPosting
      |
      +-- Comment A
      |     |
      |     +-- Comment A1
      |     |
      |     +-- Comment A2
      |
      +-- Comment B

Không gom tất cả phản hồi thành một mảng phẳng nếu cấu trúc hiển thị có quan hệ cha-con rõ ràng và cần được phản ánh. Ngược lại, nếu diễn đàn có luồng tuyến tính, có thể đặt các phản hồi dưới bài đăng gốc theo thứ tự xuất hiện.

### 10.1. Nội dung đầy đủ

Mỗi DiscussionForumPosting cần chứa toàn bộ nội dung bài đăng. Mỗi Comment cần chứa toàn bộ nội dung phản hồi nếu phản hồi đó xuất hiện trên trang. Không chỉ đánh dấu vài câu trích dẫn hoặc đoạn mở đầu trong khi nội dung thật dài hơn.

### 10.2. Phản hồi đã xóa

Nếu bài hoặc bình luận bị xóa nhưng vẫn được giữ lại để bảo toàn ngữ cảnh của thread, có thể dùng creativeWorkStatus với giá trị Deleted khi phù hợp. Không đánh dấu nội dung đã xóa như thể nó vẫn là nội dung hoạt động bình thường.

## 11. Cấu trúc thuộc tính của QAPage

Google yêu cầu một số thuộc tính cốt lõi:

| Thành phần | Thuộc tính | Yêu cầu hoặc ý nghĩa |
|---|---|---|
| QAPage | mainEntity | Bắt buộc; chứa Question chính. |
| Question | name | Bắt buộc; câu hỏi dạng ngắn, đầy đủ. |
| Question | answerCount | Bắt buộc; tổng số câu trả lời. Có thể là 0 nếu chưa có câu trả lời. |
| Question | acceptedAnswer hoặc suggestedAnswer | Cần ít nhất một câu trả lời để đủ điều kiện rich result. |
| Answer | text | Bắt buộc; toàn bộ nội dung câu trả lời. |

Các thuộc tính khuyến nghị cho Question:

- author và author.url: người đặt câu hỏi và hồ sơ của họ.
- comment và commentCount: bình luận làm rõ hoặc thảo luận về câu hỏi.
- datePublished: thời điểm câu hỏi được đăng.
- dateModified: thời điểm câu hỏi hoặc nội dung liên quan được sửa.
- text: nội dung đầy đủ của câu hỏi nếu dài hơn tên ngắn.
- upvoteCount: số phiếu đánh giá nếu website hỗ trợ.
- image hoặc video: media thực sự xuất hiện trong câu hỏi.

Các thuộc tính khuyến nghị cho Answer:

- author và author.url: tác giả câu trả lời.
- datePublished và dateModified: thời điểm tạo và sửa.
- url: liên kết trực tiếp đến câu trả lời; Google khuyến nghị mạnh thuộc tính này.
- upvoteCount: số phiếu của câu trả lời nếu website có hệ thống bình chọn.
- comment và commentCount: phần thảo luận hoặc làm rõ câu trả lời.
- image hoặc video: media xuất hiện trong câu trả lời.

Nếu website không hỗ trợ thuộc tính khuyến nghị, hãy bỏ qua thay vì tự tạo dữ liệu. Một thuộc tính không bắt buộc không cần xuất hiện trong mọi trang.

## 12. Phân biệt acceptedAnswer và suggestedAnswer

acceptedAnswer là câu trả lời được website công nhận là câu trả lời hàng đầu theo một cơ chế thực tế, chẳng hạn:

- Người đặt câu hỏi chọn câu trả lời.
- Quản trị viên hoặc chuyên gia xác nhận câu trả lời.
- Hệ thống bình chọn xác định câu trả lời hàng đầu.

Không dùng acceptedAnswer chỉ vì câu trả lời được đăng sớm nhất, mới nhất hoặc đang nằm ở đầu danh sách theo thứ tự thời gian. Việc sắp xếp mới nhất không đồng nghĩa với chấp nhận.

suggestedAnswer là câu trả lời có thể hữu ích nhưng chưa được chấp nhận là câu trả lời hàng đầu. Có thể có nhiều suggestedAnswer trên cùng một câu hỏi.

Nếu câu hỏi chưa có câu trả lời:

- Đặt answerCount bằng 0.
- Không tạo acceptedAnswer hoặc suggestedAnswer giả.
- Trang chưa đủ điều kiện rich result Q&A vì chưa có câu trả lời.

Khi có câu trả lời thật, cập nhật markup theo dữ liệu hiện tại. Nếu câu trả lời được chấp nhận hoặc bị thu hồi trạng thái, cần đồng bộ nội dung và dữ liệu có cấu trúc.

## 13. Ví dụ JSON-LD cho QAPage

Giả sử một thành viên hỏi cách khắc phục lỗi máy in không nhận giấy. Có một câu trả lời được người hỏi chấp nhận và một câu trả lời khác đang chờ đánh giá.

    <script type="application/ld+json">
    {
      "@context": "https://schema.org",
      "@type": "QAPage",
      "mainEntity": {
        "@type": "Question",
        "name": "Máy in không nhận giấy thì nên kiểm tra gì trước?",
        "text": "Máy in của tôi vẫn bật nguồn nhưng khi gửi lệnh in thì máy báo không có giấy dù khay còn giấy. Tôi nên kiểm tra những bước nào trước?",
        "answerCount": 2,
        "datePublished": "2026-11-12T08:15:00+07:00",
        "author": {
          "@type": "Person",
          "name": "Hải",
          "url": "https://community.example.com/members/hai/"
        },
        "acceptedAnswer": {
          "@type": "Answer",
          "text": "Tắt máy in, lấy giấy ra và xếp lại để các mép thẳng hàng. Kiểm tra thanh dẫn giấy có ôm vừa khổ giấy không, sau đó xem con lăn kéo giấy có bụi hoặc vật cản không. Bật máy và thử in một trang kiểm tra.",
          "datePublished": "2026-11-12T08:42:00+07:00",
          "author": {
            "@type": "Person",
            "name": "Kỹ thuật viên Nam",
            "url": "https://community.example.com/members/nam/"
          },
          "url": "https://community.example.com/questions/may-in-khong-nhan-giay/#answer-1"
        },
        "suggestedAnswer": [
          {
            "@type": "Answer",
            "text": "Bạn cũng nên kiểm tra loại giấy có đúng thông số mà máy in hỗ trợ không và thử một khay giấy khác nếu máy có nhiều khay.",
            "datePublished": "2026-11-12T09:10:00+07:00",
            "author": {
              "@type": "Person",
              "name": "Linh"
            },
            "url": "https://community.example.com/questions/may-in-khong-nhan-giay/#answer-2"
          }
        ]
      }
    }
    </script>

Ví dụ minh họa một Question duy nhất, một acceptedAnswer và một suggestedAnswer. Website thực tế phải phản ánh chính xác số lượng câu trả lời, trạng thái chấp nhận, tên người trả lời, thời gian và nội dung đang hiển thị.

### 13.1. answerCount khi phân trang

answerCount là tổng số câu trả lời cho câu hỏi, không chỉ số câu trả lời được đánh dấu trên trang hiện tại. Ví dụ, câu hỏi có 15 câu trả lời nhưng trang đầu chỉ hiển thị 10, answerCount vẫn là 15.

Nếu có bình luận riêng, answerCount cộng commentCount phải bằng tổng số phản hồi thuộc hai loại. Không tính một bình luận làm rõ thành câu trả lời chỉ để tăng answerCount.

### 13.2. Một Question trên mỗi QAPage

Mỗi trang chỉ có một định nghĩa QAPage và một Question trong mainEntity. Nếu hệ thống có nhiều câu hỏi, hãy tạo URL riêng cho từng câu hỏi hoặc dùng cấu trúc danh sách phù hợp trên trang tổng hợp.

## 14. Phân trang trong diễn đàn và trang hỏi đáp

Phân trang thường tạo nhiều URL cho cùng một cuộc thảo luận hoặc cùng một câu hỏi. Cần duy trì quan hệ giữa trang đầu và các trang tiếp theo.

### 14.1. DiscussionForumPosting nhiều trang

Với thread nhiều trang:

- URL của cuộc thảo luận nên là URL trang đầu.
- Trên các trang tiếp theo, lý tưởng là vẫn bao gồm bài đăng gốc với URL trang đầu.
- Các bình luận được đánh dấu phải là nội dung xuất hiện trên trang đó.
- Không khai báo bình luận ở trang khác như thể chúng đang hiển thị trên trang hiện tại.

Nếu trang danh mục hoặc trang hồ sơ chỉ liệt kê các chủ đề, hãy mô tả danh sách bằng ItemList hoặc Collection khi phù hợp. Không đánh dấu một chủ đề bất kỳ làm mainEntity nếu trang hiện tại không phải trang thảo luận của chủ đề đó.

### 14.2. QAPage nhiều trang câu trả lời

Nếu câu hỏi có nhiều trang câu trả lời:

- answerCount phản ánh tổng số câu trả lời của câu hỏi.
- Chỉ đánh dấu các câu trả lời thực sự hiện diện trên trang hiện tại.
- Giữ đúng URL câu hỏi và liên kết trực tiếp đến từng câu trả lời khi có.
- Không nhân bản cùng một câu trả lời trên nhiều trang markup nếu nội dung không xuất hiện ở đó.
- Nếu câu trả lời được sắp xếp hoặc phân trang, giữ đúng trạng thái accepted/suggested.

### 14.3. Không để URL trang phân trang làm sai URL chính

Đối với DiscussionForumPosting, thuộc tính url của cuộc thảo luận trong thread nhiều trang nên trỏ đến URL trang đầu. Với từng Comment, thuộc tính url có thể trỏ đến vị trí cụ thể của bình luận nếu có.

Đối với QAPage, URL câu hỏi cần là URL ổn định của trang câu hỏi. Các liên kết fragment đến câu trả lời giúp người dùng mở đúng vị trí.

## 15. Trang danh mục, hồ sơ và danh sách thảo luận

Một trang danh mục có thể hiển thị nhiều chủ đề:

    /forums/seo/
      - Chủ đề A
      - Chủ đề B
      - Chủ đề C

Đây không phải một DiscussionForumPosting duy nhất. Từng liên kết dẫn đến trang chủ đề riêng. Nếu cần mô tả danh sách, dùng ItemList hoặc Collection với các mục liên quan, nhưng không gắn toàn bộ danh mục thành QAPage.

Tương tự, trang hồ sơ thành viên có thể liệt kê nhiều bài đăng. Không khai báo một bài là mainEntity của trang hồ sơ nếu trang đó không tập trung vào bài đăng ấy.

Một trang tổng hợp FAQ chứa nhiều câu hỏi cũng không phải QAPage. Cần tạo URL riêng cho từng câu hỏi nếu hệ thống hỗ trợ trang hỏi đáp riêng và đáp ứng điều kiện.

## 16. Chọn JSON-LD, Microdata hay RDFa

Google hỗ trợ JSON-LD, Microdata và RDFa cho dữ liệu có cấu trúc. JSON-LD thường dễ quản lý vì markup có thể được tạo thành một khối riêng. Tuy nhiên, với DiscussionForumPosting, Google khuyến nghị cân nhắc Microdata hoặc RDFa nếu có thể vì cách này tránh phải sao chép những đoạn văn bản dài vào một khối JSON-LD riêng. Đây là khuyến nghị kỹ thuật, không phải yêu cầu bắt buộc; JSON-LD vẫn được hỗ trợ đầy đủ.

| Định dạng | Cách triển khai | Điểm cần lưu ý |
|---|---|---|
| JSON-LD | Một khối script application/ld+json trong HTML | Dễ sinh từ dữ liệu backend, nhưng phải đồng bộ với nội dung hiển thị. |
| Microdata | Gắn thuộc tính itemtype, itemscope, itemprop vào HTML hiện có | Có thể tái sử dụng nội dung hiển thị, nhưng markup gắn chặt với template. |
| RDFa | Gắn thuộc tính vocab, typeof, property vào HTML | Linh hoạt, cần quy ước rõ và kiểm tra template. |

Không trộn nhiều cách đánh dấu cùng một thực thể nếu chúng tạo dữ liệu mâu thuẫn. Chọn một cách triển khai nhất quán theo hệ thống và khả năng bảo trì.

## 17. Ví dụ Microdata cho một DiscussionForumPosting

Một phần HTML hiện có có thể được đánh dấu trực tiếp:

    <article itemscope itemtype="https://schema.org/DiscussionForumPosting">
      <h1 itemprop="headline">Kinh nghiệm chọn bàn phím cơ cho người mới</h1>
      <div itemprop="author" itemscope itemtype="https://schema.org/Person">
        <a itemprop="url" href="/members/minh-anh/">
          <span itemprop="name">Minh Anh</span>
        </a>
      </div>
      <time itemprop="datePublished" datetime="2026-11-12T09:30:00+07:00">
        12/11/2026
      </time>
      <div itemprop="text">
        Mình đang tìm bàn phím cơ để gõ văn bản hằng ngày.
      </div>
      <div itemprop="comment" itemscope itemtype="https://schema.org/Comment">
        <span itemprop="text">Bạn thường gõ ở môi trường nào?</span>
        <div itemprop="author" itemscope itemtype="https://schema.org/Person">
          <span itemprop="name">Lan</span>
        </div>
        <time itemprop="datePublished" datetime="2026-11-12T10:05:00+07:00">
          12/11/2026
        </time>
      </div>
    </article>

Markup phải gắn vào đúng phần tử chứa nội dung. Không đặt itemprop="text" lên một vùng bao gồm cả quảng cáo, điều hướng hoặc nội dung không thuộc bài đăng.

## 18. Đối chiếu markup với nội dung hiển thị

Structured data không phải nơi để thêm nội dung chỉ nhằm làm giàu kết quả tìm kiếm. Các giá trị phải phản ánh nội dung mà người dùng có thể xem trên trang.

Kiểm tra:

- Tiêu đề trong headline có khớp tiêu đề bài đăng không?
- author có phải người thực sự tạo nội dung không?
- datePublished có phải thời điểm đăng thực tế không?
- text có chứa đầy đủ bài đăng không?
- Comment có chứa đầy đủ phản hồi tương ứng không?
- answerCount có khớp tổng số câu trả lời không?
- acceptedAnswer có đúng trạng thái được chấp nhận không?
- suggestedAnswer có phải câu trả lời chưa được chấp nhận không?
- upvoteCount có khớp số phiếu theo cách đếm của website không?
- URL có trỏ đến đúng bài đăng, câu hỏi hoặc câu trả lời không?

Không dùng tên tác giả giả, ngày đăng giả, số lượt thích ước lượng, câu trả lời tự tạo hoặc nội dung ẩn trong markup. Không đánh dấu nội dung không xuất hiện trên trang hiện tại, ngoại trừ cách biểu diễn phân trang được tài liệu hướng dẫn cho phép.

## 19. Tác giả và hồ sơ thành viên

Author nên là Person hoặc Organization phù hợp với người hoặc tổ chức thực sự tạo bài. Tối thiểu cần có tên tác giả theo yêu cầu tương ứng.

Nếu website có trang hồ sơ thành viên:

- Dùng author.url để liên kết đến hồ sơ có thể truy cập.
- Đảm bảo tên trong markup khớp tên hiển thị.
- Không dùng URL hồ sơ của quản trị viên cho bài đăng của thành viên khác.
- Không gán một tài khoản chung cho nhiều tác giả nếu website có dữ liệu người đăng riêng.

Không buộc phải công khai danh tính thật nếu nền tảng dùng biệt danh. Tên hiển thị của tài khoản có thể được dùng khi đó là danh tính công khai mà website cung cấp.

Với nội dung do hệ thống hoặc mô hình tự động tạo, cần kiểm tra các hướng dẫn về digitalSourceType nếu thuộc tính này có liên quan. Google hỗ trợ các giá trị như TrainedAlgorithmicMediaDigitalSource cho nội dung do mô hình được huấn luyện tạo ra và AlgorithmicMediaDigitalSource cho nội dung do thuật toán đơn giản tạo ra. Không khai báo giá trị này theo suy đoán; chỉ dùng khi nguồn tạo nội dung được biết rõ.

## 20. Ngày đăng, ngày sửa và múi giờ

datePublished biểu thị thời điểm nội dung được đăng lần đầu. dateModified biểu thị thời điểm chỉnh sửa đáng kể hoặc lần sửa gần nhất khi có dữ liệu.

Nên dùng định dạng ngày giờ ISO 8601, có múi giờ rõ ràng nếu hệ thống lưu theo giờ địa phương:

    2026-11-12T09:30:00+07:00

Không thay datePublished mỗi khi có bình luận mới. Bình luận có datePublished riêng. Không dùng thời điểm crawl, thời điểm render hoặc thời điểm trang được mở làm ngày xuất bản.

Nếu bài được sửa nhưng không có thay đổi đáng kể, không cần lặp dateModified chỉ để tạo cảm giác mới. Dữ liệu phải phản ánh lịch sử nội dung thực tế.

## 21. Số liệu tương tác và bình chọn

DiscussionForumPosting và Comment có thể dùng interactionStatistic để mô tả số liệu tương tác như:

- LikeAction: lượt thích hoặc upvote.
- DislikeAction: lượt không thích hoặc downvote.
- ViewAction: lượt xem.
- CommentAction hoặc ReplyAction: lượt bình luận hoặc phản hồi.
- ShareAction: lượt chia sẻ lại.

InteractionCounter cần có userInteractionCount là số lượng tương tác và interactionType là loại hành động tương ứng.

Với QAPage, Question và Answer có thể dùng upvoteCount nếu website thực sự có cơ chế bình chọn. Nếu hệ thống hỗ trợ cả upvote và downvote, cần áp dụng cách tổng hợp mà Google hướng dẫn, không chỉ lấy số upvote thô nếu dữ liệu yêu cầu giá trị tổng hợp.

Không đưa số liệu giả, số đã cache quá cũ hoặc số lấy từ toàn website vào một bài đăng cụ thể. Nếu dữ liệu thay đổi liên tục, cần có cơ chế đồng bộ và kiểm tra sai lệch.

## 22. Xử lý nội dung do người dùng tạo và kiểm duyệt

Nội dung cộng đồng có thể chứa spam, thông tin sai, nội dung vi phạm hoặc dữ liệu cá nhân. Quy trình kiểm duyệt ảnh hưởng trực tiếp đến dữ liệu có cấu trúc.

Nên có trạng thái rõ:

- Đang chờ duyệt.
- Đã xuất bản.
- Đã chỉnh sửa.
- Bị ẩn hoặc xóa.
- Bị khóa thảo luận.
- Đã đánh dấu vi phạm.

Chỉ tạo markup cho nội dung phù hợp với chính sách và đang được hiển thị theo trạng thái trang. Nếu bài hoặc bình luận đã xóa nhưng còn giữ lại để bảo toàn ngữ cảnh, dùng trạng thái Deleted khi phù hợp thay vì mô tả như nội dung đang hoạt động.

Không tạo markup cho nội dung bị ẩn khỏi người dùng nhưng vẫn đưa toàn bộ vào dữ liệu có cấu trúc để tăng độ dài hoặc số lượng câu trả lời.

## 23. Các trường hợp dễ nhầm

| Trường hợp | Lựa chọn phù hợp | Giải thích |
|---|---|---|
| Diễn đàn chia sẻ kinh nghiệm, không theo mẫu hỏi đáp | DiscussionForumPosting | Bài đăng mở đầu thảo luận và các phản hồi. |
| Trang hỏi một câu hỏi, người dùng gửi nhiều câu trả lời | QAPage | Một Question chính và các Answer. |
| Blog do nhân viên viết, có bình luận | Không dùng DiscussionForumPosting | Bài do nhà xuất bản tạo, không phải user-generated post. |
| FAQ do doanh nghiệp tự viết, không nhận câu trả lời cộng đồng | Không dùng QAPage | Không có cơ chế người dùng gửi câu trả lời thay thế. |
| Một trang sản phẩm có nhiều câu hỏi của khách | Không dùng QAPage cho cả trang | Có nhiều câu hỏi trên cùng trang, không phải một Question chính. |
| Đánh giá sản phẩm do khách hàng viết | Không dùng DiscussionForumPosting | Review là loại nội dung khác. |
| Trang danh mục chứa nhiều thread | ItemList hoặc Collection khi phù hợp | Đây là danh sách, không phải một bài thảo luận. |
| Câu hỏi cộng đồng chưa có câu trả lời | QAPage có answerCount bằng 0 nếu đủ điều kiện nội dung | Chưa đủ điều kiện rich result cho đến khi có Answer. |
| Câu hỏi có một câu trả lời chuyên gia cho bài tập do người dùng gửi | Có thể thuộc ngoại lệ Q&A giáo dục | Chỉ áp dụng đúng trường hợp được Google mô tả. |
| Thành viên đăng ảnh và mọi người bình luận | DiscussionForumPosting | Bài đăng media mở đầu thảo luận. |

## 24. Lỗi thường gặp khi triển khai

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Dùng DiscussionForumPosting cho blog có bình luận | Sai loại nội dung do người dùng tạo. | Dùng kiểu phù hợp với bài biên tập và mô tả bình luận riêng khi cần. |
| Dùng QAPage cho trang FAQ nhiều câu hỏi | Vi phạm quy tắc một câu hỏi chính mỗi trang. | Tạo trang riêng cho từng câu hỏi hoặc không dùng QAPage. |
| Dùng QAPage khi không cho gửi câu trả lời | Không đáp ứng điều kiện nội dung của Google. | Dùng kiểu phù hợp với FAQ hoặc bài viết. |
| Đánh dấu mọi phản hồi là Answer | Nhầm lẫn câu trả lời với bình luận. | Phân loại Question, Answer và Comment theo chức năng. |
| Đánh dấu câu trả lời mới nhất là acceptedAnswer | Trạng thái chấp nhận không đúng thực tế. | Chỉ dùng acceptedAnswer khi có cơ chế chấp nhận thật. |
| answerCount chỉ đếm câu trả lời đang hiển thị | Tổng số phản hồi bị sai khi phân trang. | Ghi tổng số câu trả lời của câu hỏi. |
| commentCount cộng lẫn với answerCount | Số lượng phản hồi không nhất quán. | Tách Answer và Comment; kiểm tra tổng phản hồi. |
| Bỏ sót nội dung đầy đủ của bài hoặc phản hồi | Markup không phản ánh nội dung trang. | Đánh dấu toàn bộ văn bản tương ứng. |
| Dùng author hoặc datePublished giả | Thông tin không chính xác. | Lấy dữ liệu từ hệ thống nội dung thực. |
| Gắn mainEntity cho một thread trên trang danh mục | Mô tả sai trọng tâm trang. | Dùng ItemList/Collection hoặc chỉ đánh dấu trang thread riêng. |
| Dùng JSON-LD khác với nội dung HTML | Dữ liệu có cấu trúc không khớp nội dung hiển thị. | Sinh markup từ cùng nguồn dữ liệu với giao diện. |
| Kỳ vọng markup bảo đảm rich result | Rich result không được bảo đảm chỉ vì markup hợp lệ. | Theo dõi báo cáo và kết quả thực tế sau crawl. |

## 25. Quy trình triển khai theo từng mẫu trang

**Bước 1 — Phân loại mẫu trang.** Xác định trang bài đăng diễn đàn, trang hỏi đáp, trang danh mục, hồ sơ thành viên hay trang biên tập.

**Bước 2 — Kiểm tra tương tác thật.** Xác định người dùng có thể gửi bình luận, gửi câu trả lời, chấp nhận câu trả lời hoặc bình chọn hay không.

**Bước 3 — Chọn kiểu dữ liệu.** Dùng DiscussionForumPosting cho bài đăng cộng đồng tổng quát; dùng QAPage cho một câu hỏi cùng các câu trả lời đủ điều kiện.

**Bước 4 — Xác định thực thể chính.** Chọn bài đăng gốc hoặc Question chính; không tạo nhiều thực thể chính trái với cấu trúc trang.

**Bước 5 — Ánh xạ trường.** Lấy tác giả, nội dung, ngày đăng, phản hồi, trạng thái chấp nhận và số lượng từ nguồn dữ liệu thật.

**Bước 6 — Xử lý phân trang.** Xác định URL trang đầu, nội dung hiện diện trên từng trang, tổng answerCount/commentCount và liên kết fragment.

**Bước 7 — Sinh markup.** Dùng JSON-LD, Microdata hoặc RDFa nhất quán; cân nhắc Microdata/RDFa cho DiscussionForumPosting nếu muốn tránh lặp văn bản dài.

**Bước 8 — Đối chiếu giao diện.** So sánh từng giá trị markup với nội dung người dùng nhìn thấy.

**Bước 9 — Kiểm tra công cụ.** Chạy Rich Results Test, kiểm tra lỗi cú pháp và trường bắt buộc, sau đó dùng URL Inspection để xem Google truy cập và render trang.

**Bước 10 — Phát hành có kiểm soát.** Thử trên một số trang đại diện trước, sau đó mới mở rộng template.

**Bước 11 — Theo dõi.** Xem báo cáo rich result hoặc structured data phù hợp trong Search Console, kiểm tra lỗi sau mỗi lần thay template.

**Bước 12 — Duy trì.** Cập nhật markup khi bài, câu trả lời, trạng thái accepted, số lượng phản hồi hoặc phân trang thay đổi.

## 26. Kiểm tra và xác minh

### 26.1. Rich Results Test

Dùng Rich Results Test để kiểm tra các lỗi quan trọng và xem Google có nhận diện được loại dữ liệu hỗ trợ hay không. Công cụ giúp phát hiện lỗi cấu trúc và thuộc tính bắt buộc, nhưng không thể xác minh đầy đủ mọi điều kiện nội dung hoặc chính sách.

Một markup hợp lệ về cú pháp vẫn có thể không phù hợp nếu:

- Nội dung không phải user-generated post.
- QAPage không cho người dùng gửi câu trả lời.
- Trang có nhiều câu hỏi nhưng chỉ khai báo một QAPage.
- Nội dung markup không xuất hiện trên trang.
- Câu trả lời bị gắn nhãn accepted không đúng thực tế.

### 26.2. URL Inspection

Sau khi triển khai trên một số trang:

- Kiểm tra URL có thể crawl và index không.
- Xác nhận robots.txt không chặn.
- Xác nhận trang không có noindex ngoài ý muốn.
- Kiểm tra trang không yêu cầu đăng nhập nếu cần Google truy cập.
- Xem HTML được render và dữ liệu có cấu trúc mà Google phát hiện.
- Yêu cầu crawl lại khi đã sửa lỗi và trang sẵn sàng.

### 26.3. Search Console

Theo dõi báo cáo trạng thái dữ liệu có cấu trúc hoặc rich result tương ứng nếu Google cung cấp cho loại markup đang triển khai. Sau khi phát hành template mới, kiểm tra số mục hợp lệ, mục không hợp lệ và các lỗi tăng bất thường.

Không phải mọi loại Schema.org đều có báo cáo riêng hoặc rich result riêng. Việc Search Console không có một báo cáo cụ thể không có nghĩa markup không hợp lệ ở cấp Schema.org; cần phân biệt hỗ trợ Schema.org với tính năng cụ thể của Google Search.

### 26.4. Theo dõi sau cập nhật

Khi cập nhật template hoặc hệ thống bình luận:

- Kiểm tra bài đăng mới.
- Kiểm tra bài có nhiều nhánh phản hồi.
- Kiểm tra câu hỏi chưa có câu trả lời.
- Kiểm tra câu hỏi có acceptedAnswer và suggestedAnswer.
- Kiểm tra trang phân trang.
- Kiểm tra nội dung đã xóa hoặc ẩn.
- Kiểm tra bài đăng của quản trị viên và bài do thành viên tạo.

## 27. Ví dụ thực hành: diễn đàn tổng quát hay trang hỏi đáp?

Một cộng đồng về thiết bị gia dụng có hai khu vực:

1. Khu vực “Chia sẻ kinh nghiệm”: thành viên đăng câu chuyện, hình ảnh và nhận xét; người khác bình luận hoặc chia sẻ kinh nghiệm tương tự.
2. Khu vực “Hỏi kỹ thuật”: mỗi trang bắt đầu bằng một câu hỏi cụ thể; người dùng gửi các phương án giải quyết, người hỏi có thể đánh dấu một câu trả lời hữu ích nhất.

### 27.1. Khu vực chia sẻ kinh nghiệm

Ví dụ bài đăng: “Kinh nghiệm vệ sinh máy lọc không khí sau sáu tháng sử dụng”.

Trang có một bài đăng gốc do thành viên tạo, nhiều bình luận và phản hồi. Mục đích chính là chia sẻ trải nghiệm và trao đổi. Chọn DiscussionForumPosting; dùng Comment cho các phản hồi.

### 27.2. Khu vực hỏi kỹ thuật

Ví dụ câu hỏi: “Máy lọc không khí báo đỏ dù vừa thay bộ lọc, cần kiểm tra gì?”

Trang tập trung vào một câu hỏi và các câu trả lời. Người dùng có thể gửi câu trả lời; người hỏi có thể chấp nhận một phương án. Chọn QAPage; dùng Question trong mainEntity, Answer cho các phương án và acceptedAnswer cho câu trả lời được chấp nhận thật.

### 27.3. Trang danh mục

Trang “Hỏi kỹ thuật” liệt kê 20 câu hỏi mới nhất. Đây là trang danh sách, không phải một QAPage. Không gắn toàn bộ danh mục thành một QAPage chứa câu hỏi đầu tiên.

## 28. Mẫu checklist quản lý markup

| Trường | Câu hỏi kiểm tra |
|---|---|
| Page type | Đây là trang thảo luận, hỏi đáp, danh mục hay bài biên tập? |
| User-generated | Nội dung chính do người dùng tạo hay do nhà xuất bản viết? |
| Main entity | Bài đăng hoặc câu hỏi nào là thực thể chính? |
| Discussion model | Thảo luận tổng quát hay hỏi đáp một câu hỏi? |
| Answer submission | Người dùng có thể gửi câu trả lời không? |
| Author | Tên tác giả có đúng người đăng không? |
| Date | Ngày đăng và sửa có đúng không? |
| Content | Toàn bộ bài, câu hỏi và phản hồi có được mô tả đúng không? |
| Answer state | acceptedAnswer có được chấp nhận thật không? |
| Counts | answerCount, commentCount và interaction count có khớp không? |
| Pagination | URL trang đầu và nội dung từng trang có nhất quán không? |
| Visibility | Nội dung markup có hiển thị với người dùng không? |
| Validation | Rich Results Test và URL Inspection có kết quả gì? |
| Monitoring | Search Console có lỗi mới sau triển khai không? |

## 29. Danh sách kiểm tra trước khi phát hành

- [ ] Đã xác định trang có phải nội dung do người dùng tạo hay không.
- [ ] Đã phân biệt thảo luận tổng quát với một câu hỏi cùng các câu trả lời.
- [ ] Chỉ dùng DiscussionForumPosting cho bài đăng do người dùng tạo.
- [ ] Không dùng DiscussionForumPosting cho blog biên tập hoặc review sản phẩm.
- [ ] QAPage chỉ có một Question chính trong mainEntity.
- [ ] Người dùng có thể gửi câu trả lời hoặc trang thuộc ngoại lệ giáo dục phù hợp.
- [ ] Không dùng QAPage cho FAQ nhiều câu hỏi hoặc bài viết tự trả lời.
- [ ] Question, Answer và Comment được phân loại đúng chức năng.
- [ ] acceptedAnswer chỉ dùng cho câu trả lời được chấp nhận thực tế.
- [ ] answerCount phản ánh tổng số câu trả lời, kể cả khi phân trang.
- [ ] Nội dung text đầy đủ và khớp nội dung hiển thị.
- [ ] author, datePublished, URL và số liệu tương tác có nguồn dữ liệu thật.
- [ ] Bài đăng và bình luận lồng nhau phản ánh đúng cấu trúc thread.
- [ ] Trang danh mục dùng cấu trúc danh sách phù hợp, không gán mainEntity sai.
- [ ] Markup không chứa nội dung ẩn, giả hoặc lỗi thời.
- [ ] Đã kiểm tra Rich Results Test và URL Inspection.
- [ ] Trang có thể crawl, không bị noindex hoặc yêu cầu đăng nhập ngoài ý muốn.
- [ ] Đã theo dõi báo cáo sau khi phát hành và cập nhật template.

## 30. Kết luận

Chọn DiscussionForumPosting khi trang mô tả một bài đăng do người dùng tạo trong cuộc thảo luận tổng quát, với phản hồi được biểu diễn bằng Comment. Chọn QAPage khi trang tập trung vào đúng một câu hỏi cùng các câu trả lời và đáp ứng điều kiện người dùng có thể gửi câu trả lời, ngoại trừ trường hợp Q&A giáo dục đặc thù được Google cho phép. Không dùng QAPage cho FAQ nhiều câu hỏi, bài blog hoặc nội dung chỉ có câu trả lời do website tự viết; không dùng DiscussionForumPosting cho bài biên tập hoặc review sản phẩm. Hãy phân biệt Question, Answer, acceptedAnswer, suggestedAnswer và Comment; đồng bộ tác giả, ngày, số lượng, URL và phân trang với nội dung thực tế. Cuối cùng, kiểm tra bằng Rich Results Test, URL Inspection và Search Console, rồi duy trì markup khi thảo luận thay đổi. Dữ liệu có cấu trúc đúng giúp công cụ tìm kiếm hiểu nội dung tốt hơn, nhưng không bảo đảm rich result sẽ xuất hiện.

## 31. Tài liệu tham khảo chính thức

- Google Search Central — Discussion forum (DiscussionForumPosting, SocialMediaPosting) structured data: https://developers.google.com/search/docs/appearance/structured-data/discussion-forum
- Google Search Central — Q&A (QAPage) structured data: https://developers.google.com/search/docs/appearance/structured-data/qapage
- Schema.org — DiscussionForumPosting: https://schema.org/DiscussionForumPosting
- Schema.org — QAPage: https://schema.org/QAPage
- Schema.org — Question: https://schema.org/Question
- Schema.org — Answer: https://schema.org/Answer
- Schema.org — Comment: https://schema.org/Comment
