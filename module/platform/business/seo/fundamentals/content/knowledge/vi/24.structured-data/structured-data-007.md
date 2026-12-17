# Kiểm tra Person và ProfilePage theo tác giả, trang hồ sơ và quan hệ với bài viết

Dữ liệu có cấu trúc về tác giả giúp mô tả ai chịu trách nhiệm tạo nội dung và trang nào đại diện cho hồ sơ của người đó. Trong Schema.org, Person mô tả một cá nhân; ProfilePage mô tả một trang tập trung giới thiệu cá nhân hoặc tổ chức; còn Article, BlogPosting hoặc NewsArticle mô tả nội dung được xuất bản. Ba loại này có vai trò khác nhau nhưng có thể liên kết bằng các thuộc tính như mainEntity và author.

Một trang hồ sơ tác giả nên thể hiện một người thật với tên, tiểu sử, vai trò, chuyên môn và các nội dung họ thực sự tham gia. Trang bài viết cần ghi đúng tác giả và liên kết tới hồ sơ phù hợp. Khi cùng một người xuất hiện trên nhiều bài, website nên dùng một định danh Person ổn định để các node JSON-LD cùng tham chiếu tới một thực thể, thay vì tạo những bản ghi rời rạc với tên và thông tin không nhất quán.

Structured data không thay thế nội dung hiển thị, chính sách biên tập hay xác minh danh tính. Nó cũng không bảo đảm trang được hiển thị rich result hoặc tăng thứ hạng tìm kiếm. Bài học này hướng dẫn phân biệt Person, ProfilePage và Article; thiết kế quan hệ tác giả-hồ sơ-bài viết; xây dựng JSON-LD; quản lý tác giả cá nhân và nhiều tác giả; kiểm tra dữ liệu nhận dạng; xác minh bằng công cụ; và xử lý các lỗi thường gặp.

## 1. Phân biệt Person, ProfilePage và Article

Trước khi viết JSON-LD, cần xác định mỗi node đang mô tả một đối tượng nào. Dùng đúng type giúp công cụ tìm kiếm hiểu quan hệ giữa con người, trang hồ sơ và nội dung.

### Person mô tả cá nhân

Person là kiểu Schema.org dùng để mô tả một con người. Các thuộc tính thường dùng gồm:
- name: tên người được nhận diện.
- url: URL đại diện hoặc trang hồ sơ.
- image: ảnh đại diện phù hợp.
- description: mô tả ngắn về người đó.
- jobTitle: chức danh hoặc vai trò nghề nghiệp.
- worksFor: tổ chức người đó làm việc.
- sameAs: các URL xác thực khác đại diện cho cùng người.
- knowsAbout: chủ đề người đó thực sự có kiến thức hoặc kinh nghiệm.
- identifier: định danh ổn định nếu có.
- affiliation hoặc alumniOf: mối liên hệ nghề nghiệp hoặc học thuật khi đúng sự thật.

Person là thực thể, không phải trang web. Một tác giả vẫn là Person dù họ có một trang hồ sơ, nhiều bài viết hoặc không có hồ sơ riêng trên website.

### ProfilePage mô tả trang hồ sơ

ProfilePage là kiểu trang thuộc hệ thống Schema.org, dùng cho trang tập trung vào một cá nhân hoặc tổ chức. Với hồ sơ tác giả, trang này thường có:
- Tên người được giới thiệu.
- Ảnh đại diện.
- Tiểu sử và vai trò.
- Chuyên môn hoặc lĩnh vực hoạt động.
- Nội dung hoặc tác phẩm đã tham gia.
- Các liên kết xác thực tới hồ sơ chính thức khác nếu phù hợp.

ProfilePage là mô tả trang; Person là người được trang nói tới. Quan hệ chính là mainEntity của ProfilePage trỏ tới Person.

### Article mô tả nội dung được xuất bản

Article, BlogPosting hoặc NewsArticle mô tả một bài viết. Thuộc tính author xác định cá nhân hoặc tổ chức chịu trách nhiệm tạo nội dung. Nếu tác giả là cá nhân, author có thể tham chiếu tới Person.

Một bài viết không trở thành ProfilePage chỉ vì có tên tác giả. Bài viết vẫn là Article; trang hồ sơ riêng của tác giả mới là ProfilePage.

### Bảng phân biệt

| Type hoặc thuộc tính | Mô tả | Vai trò trong mô hình |
|---|---|---|
| Person | Một cá nhân cụ thể | Thực thể tác giả |
| ProfilePage | Trang tập trung giới thiệu cá nhân | Trang hồ sơ của Person |
| Article / BlogPosting / NewsArticle | Một nội dung xuất bản | Tài liệu có tác giả |
| author | Quan hệ từ bài viết tới tác giả | Nối Article với Person hoặc Organization |
| mainEntity | Thực thể chính được trang mô tả | Nối ProfilePage với Person |
| sameAs | URL xác thực khác của cùng thực thể | Hỗ trợ nhận diện thực thể |
| @id | Định danh node trong JSON-LD graph | Cho phép nhiều trang tham chiếu cùng Person |

## 2. Xác định khi nào một trang thực sự là ProfilePage

Không phải mọi trang có thông tin về một người đều cần khai báo ProfilePage. Hãy xét mục đích và nội dung chính của trang.

### Trang hồ sơ tác giả phù hợp

Ví dụ:
- Trang giới thiệu biên tập viên Nguyễn Linh.
- Trang hồ sơ chuyên gia kỹ thuật chịu trách nhiệm nội dung.
- Trang tác giả có tiểu sử, lĩnh vực chuyên môn và danh sách bài viết.
- Trang nhân sự giới thiệu một chuyên gia đang làm việc tại tổ chức.

Các trang này tập trung vào một cá nhân cụ thể và có thể dùng ProfilePage với mainEntity là Person.

### Trang danh sách tác giả không phải hồ sơ của một người

Trang liệt kê 30 tác giả, có bộ lọc theo lĩnh vực và liên kết tới từng hồ sơ, chủ yếu là trang tập hợp nội dung. Không nên gắn ProfilePage cho toàn bộ trang chỉ vì nó nói về nhiều người.

Có thể dùng CollectionPage hoặc WebPage phù hợp với nội dung tập hợp. Mỗi trang cá nhân riêng mới có thể được mô tả là ProfilePage.

### Trang bài viết không phải ProfilePage

Trang bài viết có byline, ảnh tác giả và phần giới thiệu ngắn vẫn là Article hoặc BlogPosting. Phần thông tin tác giả có thể được biểu diễn bằng author tham chiếu Person. Chỉ dùng ProfilePage nếu trang thực sự là trang hồ sơ riêng.

### Hồ sơ phải có nội dung thật và hữu ích

Một trang chỉ có tên tác giả, một ảnh chung và danh sách từ khóa không tạo thành hồ sơ đáng tin cậy. Nên có thông tin có ích cho người đọc:
- Người này là ai?
- Vai trò trong tổ chức hoặc quy trình xuất bản là gì?
- Họ có kinh nghiệm hoặc chuyên môn nào liên quan?
- Họ đã viết, biên tập hoặc xem xét những nội dung nào?
- Người đọc có thể tìm hiểu thêm ở đâu?

Không tạo hồ sơ giả chỉ để gắn Person vào mọi bài viết.

## 3. Mô hình quan hệ tác giả, hồ sơ và bài viết

Một mô hình rõ ràng thường có ba node:
1. Person đại diện cho tác giả.
2. ProfilePage là trang hồ sơ có Person làm mainEntity.
3. Article là bài viết có author tham chiếu tới Person.

### Quan hệ tổng quát

~~~text
ProfilePage
   |
   | mainEntity
   v
 Person <---------------- Article
                            |
                            | author
                            |
                         Bài viết
~~~

ProfilePage trả lời câu hỏi “Trang này giới thiệu ai?”. Article trả lời “Ai là người tạo nội dung này?”. Cùng một Person có thể là mainEntity của một ProfilePage và author của nhiều Article.

### Dùng @id để nối cùng một thực thể

JSON-LD cho phép đặt định danh cho mỗi node bằng @id. Ví dụ:
- Person: https://www.example.com/tac-gia/nguyen-linh/#person
- ProfilePage: https://www.example.com/tac-gia/nguyen-linh/#profile
- Article: https://www.example.com/huong-dan/seo-ky-thuat/#article

Khi bài viết tham chiếu tới cùng Person @id, công cụ có thể hiểu đó là cùng thực thể đã được mô tả trên trang hồ sơ.

### Phân biệt @id và url

- @id là định danh của node trong graph dữ liệu.
- url là URL công khai đại diện hoặc trang truy cập của thực thể.

Có thể dùng URL hồ sơ cộng fragment ổn định cho @id, trong khi url của Person trỏ tới URL hồ sơ không có fragment. Fragment giúp phân biệt node Person với node ProfilePage dù cả hai liên quan cùng URL.

### Quy tắc định danh ổn định

- Dùng một @id nhất quán cho cùng một người trên toàn website.
- Không tạo @id mới mỗi lần người đó xuất hiện trong bài viết.
- Không gắn UTM, session hoặc tham số tracking vào định danh.
- Không dùng tên hiển thị làm định danh nếu tên có thể thay đổi hoặc trùng nhau.
- Không tái sử dụng @id của người đã rời tổ chức cho một tác giả khác.
- Khi đổi slug hồ sơ, duy trì định danh thực thể ổn định nếu có thể; cập nhật url công khai và liên kết cũ theo quy trình migration.

## 4. Xây dựng node Person chính xác

Person cần mô tả đúng một người thật và chỉ chứa dữ liệu có căn cứ. Không thêm thuộc tính chỉ để làm node dài hơn.

### Các thuộc tính cơ bản

~~~json
{
  "@type": "Person",
  "@id": "https://www.example.com/tac-gia/nguyen-linh/#person",
  "name": "Nguyễn Linh",
  "url": "https://www.example.com/tac-gia/nguyen-linh/",
  "image": "https://www.example.com/media/nguyen-linh.jpg",
  "description": "Biên tập viên nội dung về SEO kỹ thuật và trải nghiệm website.",
  "jobTitle": "Biên tập viên SEO",
  "worksFor": {
    "@id": "https://www.example.com/#organization"
  },
  "knowsAbout": [
    "SEO kỹ thuật",
    "Khả năng thu thập dữ liệu",
    "Dữ liệu có cấu trúc"
  ]
}
~~~

Đây là ví dụ minh họa. Tên, vai trò, mô tả, ảnh và lĩnh vực phải đúng với người thật và nội dung công khai trên trang.

### name và alternateName

name nên là tên người được sử dụng nhất quán trên website. alternateName chỉ dùng khi có tên khác thực sự được người đó sử dụng, ví dụ bút danh hoặc tên công khai.

Không đưa từ khóa, chức danh quảng cáo hoặc danh sách chủ đề vào name. Không tự thêm bút danh để tạo thêm truy vấn.

### image

image nên là ảnh đại diện thực sự của người đó:
- URL truy cập được.
- Ảnh có nội dung đúng với hồ sơ.
- Không dùng ảnh stock như thể là ảnh tác giả.
- Không dùng logo tổ chức thay cho ảnh cá nhân nếu mục tiêu là mô tả Person.
- Không khai báo ảnh chỉ có trong môi trường đăng nhập hoặc bị chặn crawler.

Ảnh trên trang và URL trong structured data nên nhất quán. Có thể dùng ImageObject nếu cần mô tả thêm ảnh, nhưng URL ảnh trực tiếp thường đủ cho trường hợp đơn giản.

### description

Mô tả nên ngắn, rõ và có thông tin thật. Ví dụ:
“Nguyễn Linh phụ trách biên tập các bài hướng dẫn về SEO kỹ thuật, cấu trúc website và dữ liệu có cấu trúc.”

Tránh mô tả kiểu “chuyên gia hàng đầu, số một, tốt nhất” nếu không có căn cứ và không cần thiết. Không nhồi một danh sách dài từ khóa vào description.

### jobTitle và worksFor

jobTitle mô tả vai trò hiện tại hoặc vai trò được trình bày trên hồ sơ. worksFor tham chiếu Organization nếu người đó thực sự làm việc cho tổ chức được nêu.

Nếu tác giả là cộng tác viên độc lập, không nên khai báo worksFor như nhân viên chính thức. Có thể mô tả quan hệ cộng tác trên trang và dùng thuộc tính phù hợp nếu dữ liệu có căn cứ.

### knowsAbout

knowsAbout có thể mô tả lĩnh vực kiến thức liên quan tới vai trò của tác giả. Chọn một số chủ đề cụ thể có thể xác minh qua hồ sơ và nội dung đã xuất bản. Không dùng thuộc tính này như trường keyword stuffing.

### identifier

identifier có thể chứa mã tác giả ổn định trong CMS hoặc hệ thống nội dung. Chỉ dùng mã công khai hoặc mã kỹ thuật không nhạy cảm. Không đưa số định danh cá nhân, thông tin nội bộ bí mật hoặc dữ liệu riêng tư vào structured data.

## 5. Dùng sameAs để liên kết hồ sơ xác thực

sameAs có thể liên kết Person với các trang khác thực sự đại diện cho cùng người. Đây là một tín hiệu nhận diện thực thể, không phải danh sách mọi nơi có nhắc đến tác giả.

### Những liên kết có thể phù hợp

Tùy trường hợp, có thể dùng:
- Hồ sơ LinkedIn chính thức của tác giả.
- Trang hồ sơ chuyên gia tại tổ chức hoặc hiệp hội.
- Website cá nhân do chính tác giả sở hữu.
- Hồ sơ học thuật hoặc hồ sơ nghiên cứu chính thức.
- Tài khoản mạng xã hội đã xác minh là của người đó.

### Không dùng sameAs cho trang chỉ nhắc tới người đó

Một bài báo phỏng vấn, bài viết của người khác hoặc trang tìm kiếm có tên tác giả không nhất thiết là sameAs. sameAs biểu thị cùng một thực thể, không chỉ là có liên quan.

### Ví dụ sameAs

~~~json
{
  "@type": "Person",
  "@id": "https://www.example.com/tac-gia/nguyen-linh/#person",
  "name": "Nguyễn Linh",
  "sameAs": [
    "https://www.linkedin.com/in/nguyen-linh-example/",
    "https://author.example.net/nguyen-linh/"
  ]
}
~~~

Các URL trong ví dụ chỉ minh họa cấu trúc. Chỉ thêm liên kết thực sự thuộc về tác giả và còn hoạt động.

### Kiểm tra trước khi thêm sameAs

- Chủ sở hữu tài khoản có phải đúng người không?
- Tên, ảnh và thông tin có khớp không?
- URL có ổn định và công khai không?
- Có phải trang tổng hợp hoặc trang tìm kiếm không?
- Tác giả có xác nhận đây là hồ sơ chính thức không?

Không tạo tài khoản giả hoặc liên kết tới hồ sơ của người khác để làm tăng độ tin cậy giả tạo.

## 6. Khai báo ProfilePage với mainEntity là Person

Trang hồ sơ tác giả có thể được đánh dấu bằng ProfilePage. mainEntity trỏ tới Person là đối tượng chính của trang.

### Ví dụ JSON-LD cho trang hồ sơ

~~~json
{
  "@context": "https://schema.org",
  "@type": "ProfilePage",
  "@id": "https://www.example.com/tac-gia/nguyen-linh/#profile",
  "url": "https://www.example.com/tac-gia/nguyen-linh/",
  "name": "Hồ sơ tác giả Nguyễn Linh",
  "dateCreated": "2024-03-10",
  "dateModified": "2025-02-15",
  "mainEntity": {
    "@type": "Person",
    "@id": "https://www.example.com/tac-gia/nguyen-linh/#person",
    "name": "Nguyễn Linh",
    "url": "https://www.example.com/tac-gia/nguyen-linh/",
    "image": "https://www.example.com/media/nguyen-linh.jpg",
    "description": "Biên tập viên nội dung về SEO kỹ thuật và trải nghiệm website.",
    "jobTitle": "Biên tập viên SEO",
    "sameAs": [
      "https://www.linkedin.com/in/nguyen-linh-example/"
    ]
  }
}
~~~

dateCreated và dateModified là ví dụ. Chỉ khai báo nếu website có dữ liệu ngày tạo và cập nhật đáng tin cậy. Không đặt ngày giả hoặc cập nhật dateModified mỗi lần crawler truy cập.

### Dùng @graph khi có nhiều node

Một trang có thể mô tả Organization, WebSite, ProfilePage và Person trong cùng graph. Cách này giúp các quan hệ được quản lý rõ ràng.

~~~json
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Organization",
      "@id": "https://www.example.com/#organization",
      "name": "Example",
      "url": "https://www.example.com/"
    },
    {
      "@type": "WebSite",
      "@id": "https://www.example.com/#website",
      "url": "https://www.example.com/",
      "name": "Example",
      "publisher": {
        "@id": "https://www.example.com/#organization"
      }
    },
    {
      "@type": "ProfilePage",
      "@id": "https://www.example.com/tac-gia/nguyen-linh/#profile",
      "url": "https://www.example.com/tac-gia/nguyen-linh/",
      "name": "Hồ sơ tác giả Nguyễn Linh",
      "isPartOf": {
        "@id": "https://www.example.com/#website"
      },
      "mainEntity": {
        "@id": "https://www.example.com/tac-gia/nguyen-linh/#person"
      }
    },
    {
      "@type": "Person",
      "@id": "https://www.example.com/tac-gia/nguyen-linh/#person",
      "name": "Nguyễn Linh",
      "url": "https://www.example.com/tac-gia/nguyen-linh/",
      "worksFor": {
        "@id": "https://www.example.com/#organization"
      }
    }
  ]
}
~~~

Các @id trong graph phải trỏ đúng node. Nếu Organization hoặc WebSite đã được khai báo ở nguồn khác trong HTML, cần tránh tạo các node trùng lặp với định danh khác nhau và thông tin mâu thuẫn.

### ProfilePage không thay thế nội dung hồ sơ

Structured data phải phản ánh nội dung người dùng nhìn thấy. Nếu JSON-LD nói trang là hồ sơ của Nguyễn Linh nhưng trang không có thông tin về Nguyễn Linh, dữ liệu không trung thực và không giúp người dùng.

## 7. Liên kết Article với Person qua author

Trang bài viết cần khai báo tác giả đúng với byline và thông tin biên tập hiển thị. Với tác giả cá nhân, author có thể tham chiếu Person node.

### Ví dụ Article có một tác giả

~~~json
{
  "@context": "https://schema.org",
  "@type": "Article",
  "@id": "https://www.example.com/huong-dan/seo-ky-thuat/#article",
  "headline": "Hướng dẫn kiểm tra khả năng thu thập dữ liệu",
  "mainEntityOfPage": "https://www.example.com/huong-dan/seo-ky-thuat/",
  "datePublished": "2025-01-12T09:00:00+07:00",
  "dateModified": "2025-02-04T14:30:00+07:00",
  "author": {
    "@type": "Person",
    "@id": "https://www.example.com/tac-gia/nguyen-linh/#person",
    "name": "Nguyễn Linh",
    "url": "https://www.example.com/tac-gia/nguyen-linh/"
  },
  "publisher": {
    "@type": "Organization",
    "@id": "https://www.example.com/#organization",
    "name": "Example"
  }
}
~~~

Trong hệ thống triển khai thật, node Person có thể được mô tả đầy đủ trên trang hồ sơ hoặc trong graph chung. Trên Article, chỉ cần tham chiếu cùng @id và các thuộc tính author cần thiết theo hướng dẫn của công cụ tìm kiếm.

### Byline phải khớp structured data

Nếu bài viết hiển thị “Nguyễn Linh” là tác giả, JSON-LD không nên khai báo một người khác. Nếu tác giả thực tế là nhóm biên tập, không nên tự gán tên một cá nhân chỉ vì muốn có ProfilePage.

Byline nên liên kết tới trang hồ sơ:

~~~html
<p class="byline">
  Tác giả:
  <a href="/tac-gia/nguyen-linh/">Nguyễn Linh</a>
</p>
~~~

Liên kết giúp người đọc tìm thông tin tác giả và tạo quan hệ điều hướng rõ ràng giữa bài viết với hồ sơ. Structured data và liên kết HTML cần cùng trỏ tới URL hồ sơ chính.

### Nhiều tác giả

Nếu một bài có nhiều đồng tác giả thực sự, author có thể là danh sách Person:

~~~json
{
  "@type": "Article",
  "headline": "Hướng dẫn xây dựng chiến lược SEO",
  "author": [
    {
      "@type": "Person",
      "@id": "https://www.example.com/tac-gia/nguyen-linh/#person",
      "name": "Nguyễn Linh",
      "url": "https://www.example.com/tac-gia/nguyen-linh/"
    },
    {
      "@type": "Person",
      "@id": "https://www.example.com/tac-gia/tran-minh/#person",
      "name": "Trần Minh",
      "url": "https://www.example.com/tac-gia/tran-minh/"
    }
  ]
}
~~~

Chỉ liệt kê những người thực sự tham gia với vai trò tác giả. Không thêm người quản lý, người đăng bài hoặc người chỉ chia sẻ nội dung vào author nếu họ không phải tác giả.

### Tác giả, biên tập viên và người đánh giá chuyên môn

Các vai trò này cần được phân biệt:
- author: người tạo nội dung.
- editor: người biên tập nội dung khi phù hợp.
- reviewedBy: cá nhân hoặc tổ chức thực sự đánh giá nội dung.

Nếu một chuyên gia chỉ kiểm tra độ chính xác, không nên đổi họ thành author. Có thể dùng reviewedBy khi trang hiển thị rõ người đánh giá và vai trò đó đúng với dữ liệu. Người đọc cần thấy ai viết, ai biên tập và ai đánh giá.

## 8. Quan hệ giữa hồ sơ tác giả và danh sách bài viết

Trang hồ sơ nên giúp người đọc tìm các bài mà tác giả đã thực sự viết hoặc đóng góp. Đây là quan hệ nội dung và điều hướng, không chỉ là danh sách URL để thêm schema.

### Liệt kê bài viết trên trang hồ sơ

Có thể trình bày:
- Bài do tác giả viết.
- Bài đồng tác giả.
- Bài tác giả biên tập hoặc đánh giá, nếu được phân loại rõ.
- Ngày xuất bản hoặc cập nhật.
- Chủ đề hoặc chuyên mục.

Không gộp tất cả bài trên website vào danh sách “bài của tác giả” nếu người đó không tham gia.

### Dùng liên kết hai chiều có ý nghĩa

Trên ProfilePage:
- Giới thiệu Person.
- Liệt kê các bài viết có liên quan.
- Mỗi bài có link và tiêu đề rõ.

Trên Article:
- Byline liên kết về hồ sơ tác giả.
- Structured data author trỏ tới cùng Person.
- Có thể hiển thị người đánh giá hoặc biên tập riêng.

Không bắt buộc phải nhúng toàn bộ danh sách bài vào node Person. Quan hệ author trên từng Article và liên kết HTML rõ ràng thường đủ để thể hiện tác giả của nội dung.

### Không tạo trang hồ sơ mỏng chỉ để chứa link

Nếu trang hồ sơ chỉ có một danh sách link tự động và không có thông tin hữu ích về người đó, hãy cải thiện nội dung hoặc cân nhắc không tạo ProfilePage markup. Không tạo hàng trăm trang tác giả gần như giống hệt nhau chỉ khác tên.

## 9. Xử lý tác giả cộng tác, bút danh và tổ chức

Không phải nội dung nào cũng có một tác giả cá nhân công khai. Dữ liệu phải phản ánh chính sách biên tập và quyền riêng tư.

### Tác giả cộng tác viên

Nếu người viết là cộng tác viên:
- Ghi đúng vai trò cộng tác.
- Chỉ khai báo worksFor khi có quan hệ làm việc phù hợp.
- Có thể dùng Person và ProfilePage nếu người đó có hồ sơ thực.
- Không mô tả người đó là nhân viên chính thức nếu không đúng.

### Bút danh

Nếu tác giả dùng bút danh công khai:
- name có thể là tên công khai được dùng nhất quán.
- alternateName có thể chứa tên khác nếu việc liên kết là phù hợp và được phép công khai.
- Không tự công bố danh tính pháp lý hoặc thông tin cá nhân phía sau bút danh.
- sameAs chỉ liên kết tới hồ sơ thực sự đại diện cho bút danh/người đó.

Quyền riêng tư và sự an toàn của tác giả cần được tôn trọng. Không dùng structured data để tiết lộ danh tính ẩn danh.

### Nhóm biên tập hoặc tổ chức là tác giả

Nếu nội dung được tạo bởi một nhóm và không có tác giả cá nhân cụ thể, Organization có thể là author. Không tạo một Person giả tên “Ban biên tập” nếu thực tế đó là tổ chức hoặc nhóm.

Ví dụ:

~~~json
{
  "@type": "Article",
  "headline": "Thông báo chính sách nội dung",
  "author": {
    "@type": "Organization",
    "@id": "https://www.example.com/#editorial-team",
    "name": "Ban biên tập Example",
    "url": "https://www.example.com/gioi-thieu/"
  }
}
~~~

Đối với bài có tác giả cá nhân và nhóm biên tập, hãy xác định rõ ai là author, ai là editor hoặc publisher. Không trộn vai trò.

### Tác giả ẩn danh hoặc không xác định

Nếu không có thông tin tác giả đáng tin cậy, không bịa tên hoặc hồ sơ. Hãy làm theo chính sách xuất bản của website; có thể không khai báo author cá nhân nếu không xác định được người chịu trách nhiệm.

## 10. Đồng bộ thông tin tác giả trên toàn website

Một Person có thể xuất hiện trong nhiều template và hệ thống. Nếu mỗi nơi dùng tên, ảnh, vai trò hoặc URL khác nhau, website tạo ra các tín hiệu không nhất quán.

### Xây dựng nguồn dữ liệu tác giả duy nhất

CMS nên có bản ghi tác giả với các trường có kiểm soát:
- author_id ổn định.
- Tên hiển thị.
- Slug hồ sơ.
- Ảnh đại diện.
- Tiểu sử.
- Chức danh.
- Đơn vị hoặc tổ chức.
- Chủ đề chuyên môn.
- URL hồ sơ xác thực.
- Trạng thái hoạt động và quyền công khai.

Template hồ sơ và bài viết nên đọc cùng bản ghi này. Tránh nhập thủ công tên và URL riêng trên từng bài.

### Quy tắc nhất quán

- Một tác giả có một URL hồ sơ chính.
- Một Person có một @id ổn định.
- Byline và author.name dùng cùng tên công khai.
- author.url và Person.url trỏ tới hồ sơ đúng.
- ProfilePage.mainEntity dùng đúng Person @id.
- Ảnh đại diện thống nhất giữa hồ sơ và structured data.
- Bài đồng tác giả liệt kê đúng từng người.
- Vai trò reviewer/editor không bị nhập nhằng với author.

### Khi tác giả đổi tên hoặc vai trò

Nếu tên công khai đổi:
- Cập nhật bản ghi nguồn.
- Giữ author_id ổn định.
- Cập nhật nội dung hồ sơ và byline theo chính sách.
- Duy trì URL hoặc redirect nếu slug thay đổi.
- Giữ @id của Person nếu đó vẫn là cùng một người.
- Kiểm tra dữ liệu cũ và template đã được cập nhật.

Nếu hai tác giả trùng tên, dùng author_id khác nhau và @id riêng. Không gộp họ chỉ vì tên hiển thị giống nhau.

## 11. Các thuộc tính bổ sung và dữ liệu không nên khai báo

Schema.org có nhiều thuộc tính cho Person. Không phải thuộc tính nào cũng cần dùng trên mọi hồ sơ.

### Thuộc tính có thể hữu ích

| Thuộc tính | Mục đích | Điều kiện sử dụng |
|---|---|---|
| alternateName | Tên khác hoặc bút danh | Có tên công khai thực tế |
| identifier | Mã nhận diện ổn định | Không chứa dữ liệu nhạy cảm |
| jobTitle | Vai trò nghề nghiệp | Chức danh đúng và có thể xác minh |
| worksFor | Tổ chức làm việc | Quan hệ thực tế |
| affiliation | Mối liên hệ tổ chức | Có căn cứ |
| alumniOf | Cơ sở đào tạo đã theo học | Thông tin chính xác và được phép công khai |
| knowsAbout | Chủ đề kiến thức | Phù hợp chuyên môn thực tế |
| sameAs | Hồ sơ khác của cùng người | URL xác thực |
| image | Ảnh người | Ảnh đúng người, truy cập được |
| description | Tiểu sử ngắn | Khớp nội dung hiển thị |
| interactionStatistic | Thống kê tương tác | Số liệu thực, có ý nghĩa và được hỗ trợ |

### interactionStatistic và agentInteractionStatistic

Google có hướng dẫn ProfilePage cho một số dữ liệu tương tác như số người theo dõi hoặc hoạt động tạo nội dung. Nếu dùng InteractionCounter, dữ liệu phải phản ánh số liệu thực và đúng loại tương tác.

Ví dụ minh họa:

~~~json
{
  "@type": "Person",
  "name": "Nguyễn Linh",
  "interactionStatistic": {
    "@type": "InteractionCounter",
    "interactionType": "https://schema.org/FollowAction",
    "userInteractionCount": 1250
  }
}
~~~

Chỉ dùng nếu website có thống kê theo dõi thật và số liệu có thể giải thích. Không tự tạo số người theo dõi, lượt viết hoặc tương tác để làm hồ sơ có vẻ nổi bật.

### Không công khai dữ liệu cá nhân không cần thiết

Tránh đưa vào JSON-LD:
- Địa chỉ nhà riêng.
- Số điện thoại cá nhân không công khai.
- Ngày sinh đầy đủ nếu không cần.
- Số định danh cá nhân.
- Thông tin liên hệ nội bộ.
- Dữ liệu tài khoản hoặc thông tin riêng tư.

Structured data là dữ liệu có thể được crawler thu thập. Chỉ công khai thông tin có mục đích rõ và được phép sử dụng.

### Không thêm thuộc tính không có căn cứ

Không khai báo giải thưởng, bằng cấp, chức danh, quan hệ tổ chức hoặc số liệu thành tích nếu không có nguồn xác minh. Thông tin sai có thể làm giảm độ tin cậy và vi phạm chính sách dữ liệu có cấu trúc.

## 12. Ví dụ hoàn chỉnh: ProfilePage và Person

Giả sử website Example có trang hồ sơ của Nguyễn Linh, một biên tập viên phụ trách nội dung SEO kỹ thuật. Trang hiển thị tên, ảnh, tiểu sử, vai trò và liên kết tới một số hồ sơ chuyên môn công khai.

### Nội dung hiển thị trên trang

- Tiêu đề: Nguyễn Linh – Tác giả và biên tập viên SEO.
- Ảnh đại diện của Nguyễn Linh.
- Tiểu sử ngắn.
- Vai trò trong nhóm nội dung.
- Lĩnh vực phụ trách.
- Danh sách bài viết do Linh viết hoặc đồng tác giả.
- Liên kết tới hồ sơ chuyên môn chính thức.

### JSON-LD minh họa

~~~json
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "ProfilePage",
      "@id": "https://www.example.com/tac-gia/nguyen-linh/#profile",
      "url": "https://www.example.com/tac-gia/nguyen-linh/",
      "name": "Nguyễn Linh - Tác giả và biên tập viên SEO",
      "mainEntity": {
        "@id": "https://www.example.com/tac-gia/nguyen-linh/#person"
      }
    },
    {
      "@type": "Person",
      "@id": "https://www.example.com/tac-gia/nguyen-linh/#person",
      "name": "Nguyễn Linh",
      "url": "https://www.example.com/tac-gia/nguyen-linh/",
      "image": "https://www.example.com/media/nguyen-linh.jpg",
      "description": "Biên tập viên phụ trách nội dung về SEO kỹ thuật và cấu trúc website.",
      "jobTitle": "Biên tập viên SEO",
      "worksFor": {
        "@id": "https://www.example.com/#organization"
      },
      "knowsAbout": [
        "SEO kỹ thuật",
        "Cấu trúc website",
        "Dữ liệu có cấu trúc"
      ],
      "sameAs": [
        "https://www.linkedin.com/in/nguyen-linh-example/"
      ]
    }
  ]
}
~~~

Đây là ví dụ cấu trúc, không phải dữ liệu thật của một cá nhân. Khi triển khai, thay bằng thông tin được xác nhận và bảo đảm các trường khớp với trang.

### Kiểm tra ví dụ

- ProfilePage có URL hồ sơ chính xác.
- mainEntity trỏ tới Person.
- Person có @id ổn định.
- name và image khớp nội dung hiển thị.
- sameAs là hồ sơ chính thức của đúng người.
- worksFor chỉ có khi quan hệ làm việc là thật.
- Không có thuộc tính hoặc số liệu được thêm chỉ để tăng độ dài markup.

## 13. Ví dụ hoàn chỉnh: Article tham chiếu cùng Person

Khi Nguyễn Linh viết một bài hướng dẫn, Article cần dùng cùng Person @id đã xuất hiện trên ProfilePage.

### JSON-LD của bài viết

~~~json
{
  "@context": "https://schema.org",
  "@type": "BlogPosting",
  "@id": "https://www.example.com/huong-dan/crawl-budget/#article",
  "url": "https://www.example.com/huong-dan/crawl-budget/",
  "headline": "Cách kiểm tra và quản lý crawl budget",
  "datePublished": "2025-01-12T09:00:00+07:00",
  "dateModified": "2025-02-04T14:30:00+07:00",
  "author": {
    "@type": "Person",
    "@id": "https://www.example.com/tac-gia/nguyen-linh/#person",
    "name": "Nguyễn Linh",
    "url": "https://www.example.com/tac-gia/nguyen-linh/"
  },
  "publisher": {
    "@type": "Organization",
    "@id": "https://www.example.com/#organization",
    "name": "Example"
  }
}
~~~

### Vì sao cùng @id quan trọng?

Nếu hồ sơ dùng một Person @id nhưng Article tạo một Person khác với @id khác, graph có thể thể hiện hai node riêng dù cùng tên. Dùng cùng định danh giúp biểu diễn quan hệ nhất quán.

Tên tác giả trong Article vẫn nên có mặt theo yêu cầu của dữ liệu và hướng dẫn triển khai. Không chỉ dùng @id mà bỏ toàn bộ thông tin nhận diện cần thiết nếu công cụ tìm kiếm yêu cầu hoặc nếu node tham chiếu không được cung cấp đầy đủ ở ngữ cảnh xử lý.

### Nhiều bài viết của cùng tác giả

Mỗi Article có @id riêng, nhưng author có thể cùng trỏ về Person @id. Không tạo một Person node mới cho mỗi bài nếu đó là cùng một người.

~~~text
Person: /tac-gia/nguyen-linh/#person
   | author
   +---- Article A
   +---- Article B
   +---- Article C
   |
   +---- mainEntity của ProfilePage
~~~

## 14. Triển khai trong CMS và template

Một website có nhiều tác giả nên tạo structured data từ dữ liệu tác giả trung tâm. Cách này giúp cập nhật tên, ảnh, hồ sơ và định danh nhất quán.

### Trường dữ liệu nên có trong CMS

| Trường CMS | Dùng cho |
|---|---|
| author_id | Tạo định danh ổn định |
| display_name | Person.name và byline |
| profile_slug | Person.url và ProfilePage.url |
| biography | Person.description và nội dung hồ sơ |
| portrait | Person.image |
| job_title | Person.jobTitle |
| organization_id | Person.worksFor |
| expertise_topics | Person.knowsAbout |
| official_profiles | Person.sameAs |
| profile_status | Kiểm soát hồ sơ đã xuất bản |
| public_visibility | Kiểm soát dữ liệu được phép công khai |

Không cần mọi trường đều xuất hiện trên mọi trang. Chỉ xuất những thuộc tính có dữ liệu hợp lệ và có mục đích.

### Tạo @id từ author_id ổn định

Có thể dùng một quy ước:
- Person: URL hồ sơ chuẩn cộng fragment #person.
- ProfilePage: URL hồ sơ chuẩn cộng fragment #profile.
- Organization: URL gốc cộng fragment #organization.

Nếu hệ thống dùng ID riêng như /entities/person/author-123, vẫn cần bảo đảm URI ổn định, tuyệt đối và được dùng nhất quán.

### Không tạo structured data từ chuỗi do người dùng tùy ý nhập

Tránh để biên tập viên nhập trực tiếp JSON-LD không kiểm soát. Nên tạo JSON-LD từ field có cấu trúc, validate kiểu dữ liệu, escape chuỗi đúng cách và kiểm tra URL. Điều này giảm lỗi cú pháp, markup sai và rủi ro chèn nội dung ngoài ý muốn.

### Xử lý trang hồ sơ chưa xuất bản

Nếu hồ sơ chưa công khai:
- Không phát liên kết author tới URL staging hoặc URL yêu cầu đăng nhập.
- Không tạo ProfilePage markup trỏ tới trang lỗi hoặc noindex ngoài ý muốn.
- Có thể dùng dữ liệu Person phù hợp trong Article nếu thông tin tác giả được phép hiển thị và có URL hồ sơ công khai khác.
- Nếu không có hồ sơ công khai, không tự tạo một URL giả.

### Xử lý hồ sơ bị gỡ

Nếu tác giả rời tổ chức hoặc hồ sơ cần gỡ:
- Xem xét trách nhiệm lưu trữ nội dung đã xuất bản.
- Cập nhật trạng thái và thông tin công khai theo chính sách.
- Không gán bài cũ cho người khác.
- Nếu URL hồ sơ chuyển đi, dùng redirect tới trang thay thế thực sự phù hợp hoặc xử lý URL theo chính sách.
- Không để Article.author trỏ tới URL hồ sơ 404 mà không có quyết định rõ.

## 15. Kiểm tra JSON-LD và dữ liệu hiển thị

Một markup hợp lệ về cú pháp vẫn có thể sai về ngữ nghĩa hoặc không phù hợp với chính sách hiển thị của công cụ tìm kiếm. Cần kiểm tra cả graph lẫn trang công khai.

### Kiểm tra cú pháp JSON-LD

Xác nhận:
- JSON hợp lệ.
- Dấu ngoặc, dấu phẩy và dấu nháy đúng.
- @context là Schema.org.
- @type đúng.
- @id và URL là URI hợp lệ.
- Mọi tham chiếu @id cần thiết đều trỏ tới node đúng.
- Mảng author có cấu trúc hợp lệ.
- Không có trường bị lặp với giá trị mâu thuẫn.

### Kiểm tra nội dung thực tế

Đối chiếu:
- Person.name với tên byline.
- Person.image với ảnh hồ sơ.
- Person.description với tiểu sử hiển thị.
- Person.jobTitle với vai trò công khai.
- Person.sameAs với tài khoản chính thức.
- ProfilePage.mainEntity với người được giới thiệu.
- Article.author với tác giả hiển thị.
- Article.author.url với liên kết hồ sơ.
- reviewer/editor với vai trò được ghi trên trang.

Không khai báo thông tin ẩn khỏi người dùng nếu nó làm thay đổi ý nghĩa hoặc gây hiểu sai.

### Kiểm tra URL canonical và khả năng truy cập

Trang hồ sơ cần:
- Trả về mã thành công.
- Có canonical trỏ đúng URL hồ sơ.
- Không bị chặn crawl ngoài ý muốn.
- Không có noindex nếu website muốn trang được lập chỉ mục.
- Có nội dung hồ sơ hiển thị.
- Không redirect tới trang khác không liên quan.

Bài viết cần có URL ổn định và canonical phù hợp. Structured data author không thay thế canonical của Article.

## 16. Dùng công cụ xác thực phù hợp

Nên dùng nhiều công cụ vì mỗi công cụ trả lời một câu hỏi khác nhau.

### Rich Results Test

Rich Results Test của Google giúp kiểm tra dữ liệu có cấu trúc cho các loại kết quả nhiều định dạng mà Google hỗ trợ. Công cụ có thể cho biết markup được nhận diện và những lỗi liên quan tới tính đủ điều kiện hiển thị cho loại kết quả tương ứng.

Không phải mọi type Schema.org đều tạo rich result. Một graph hợp lệ về mặt Schema.org không đồng nghĩa Google sẽ hiển thị một kết quả đặc biệt.

### Schema Markup Validator

Schema Markup Validator kiểm tra markup theo từ vựng Schema.org. Nó hữu ích để phát hiện type hoặc property không phù hợp và xem graph có được phân tích đúng hay không.

Công cụ này không thay thế việc kiểm tra điều kiện hiển thị của Google.

### Google Search Console

Sau khi triển khai:
- Dùng URL Inspection để kiểm tra trạng thái crawl và index của trang hồ sơ, bài viết.
- Theo dõi báo cáo enhancement hoặc rich result nếu Search Console cung cấp loại báo cáo tương ứng.
- Xem lỗi và cảnh báo dữ liệu có cấu trúc.
- Kiểm tra URL canonical được Google chọn khi cần.
- Theo dõi thay đổi sau khi crawler truy cập lại.

Không phải mọi loại structured data đều có báo cáo riêng trong Search Console. Nếu không có báo cáo ProfilePage cụ thể, vẫn cần kiểm tra URL, HTML được render và công cụ xác thực.

### Kiểm tra HTML được render

Xem source hoặc HTML sau render tùy cách website tạo JSON-LD. Xác nhận:
- Script application/ld+json thực sự xuất hiện.
- Dữ liệu không chỉ tồn tại trong CMS mà bị bỏ khỏi HTML công khai.
- Không có bản markup trùng từ theme và plugin.
- Dữ liệu server và client không phát ra hai graph khác nhau.
- Crawler có thể truy cập tài nguyên cần thiết.

## 17. Những lỗi thường gặp khi triển khai Person và ProfilePage

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng ProfilePage cho trang bài viết | Sai loại trang | Dùng Article/BlogPosting cho bài viết |
| Dùng ProfilePage cho trang danh sách nhiều tác giả | Trang không tập trung vào một người | Dùng CollectionPage hoặc WebPage phù hợp |
| ProfilePage thiếu mainEntity | Không xác định rõ đối tượng chính | Trỏ mainEntity tới Person |
| mainEntity trỏ tới người không xuất hiện trên trang | Dữ liệu không khớp nội dung | Đồng bộ hồ sơ và markup |
| Article.author dùng tên khác byline | Tín hiệu tác giả mâu thuẫn | Đồng bộ nguồn dữ liệu |
| Mỗi bài tạo một @id Person mới | Một người bị tách thành nhiều node | Dùng @id ổn định |
| Nhiều người trùng tên dùng chung @id | Gộp nhầm danh tính | Dùng author_id và @id riêng |
| sameAs trỏ tới trang chỉ nhắc tên người | Quan hệ thực thể sai | Chỉ dùng hồ sơ xác thực |
| worksFor khai báo sai quan hệ | Thông tin nghề nghiệp gây hiểu nhầm | Chỉ khai báo quan hệ có căn cứ |
| knowsAbout nhồi nhiều từ khóa | Mô tả không trung thực | Chỉ liệt kê chuyên môn thật |
| Dùng ảnh stock làm ảnh tác giả | Người dùng bị đánh lừa | Dùng ảnh đúng người hoặc bỏ image |
| ProfilePage chỉ có tên và link | Hồ sơ mỏng, ít giá trị | Bổ sung tiểu sử và thông tin hữu ích |
| Gắn mọi bài cho một người đại diện | Sai tác giả thực tế | Quản lý byline theo từng bài |
| Dùng Person thay Organization cho nhóm biên tập | Sai loại thực thể | Dùng Organization nếu tổ chức là tác giả |
| Gộp reviewer vào author | Vai trò không rõ | Phân biệt author, editor và reviewedBy |
| Đưa thông tin cá nhân riêng tư vào JSON-LD | Rủi ro quyền riêng tư | Chỉ công khai dữ liệu cần thiết |
| JSON-LD có trên CMS nhưng không có trong HTML | Crawler không nhận được markup | Kiểm tra HTML công khai |
| Plugin và template phát graph trùng | Dữ liệu mâu thuẫn | Chọn một nguồn phát có thẩm quyền |
| Nghĩ markup bảo đảm rich result | Kỳ vọng sai | Xem structured data là tín hiệu, không phải cam kết |

## 18. Quy trình audit Person, ProfilePage và Article

**Bước 1: Lập danh sách tác giả**

Thu thập author ID, tên hiển thị, URL hồ sơ, vai trò và các bài đã xuất bản. Phân biệt cá nhân, nhóm biên tập và tổ chức.

**Bước 2: Kiểm tra trang hồ sơ**

Xác nhận trang tập trung vào một người, có nội dung hữu ích, ảnh và thông tin chính xác, URL ổn định và có thể crawl.

**Bước 3: Xác định định danh Person**

Tạo quy ước @id ổn định cho từng người. Kiểm tra trùng tên nhưng khác người và người đổi tên nhưng vẫn là cùng người.

**Bước 4: Kiểm tra ProfilePage**

Đảm bảo type ProfilePage, url đúng và mainEntity tham chiếu Person chính xác.

**Bước 5: Kiểm tra Article.author**

Mỗi bài cần author đúng với byline. Dùng Person @id tương ứng; nếu có nhiều tác giả, biểu diễn đầy đủ danh sách.

**Bước 6: Kiểm tra vai trò biên tập**

Phân biệt tác giả, editor, reviewer và publisher. Chỉ khai báo quan hệ có căn cứ và hiển thị phù hợp.

**Bước 7: Kiểm tra thuộc tính Person**

Rà soát name, image, description, jobTitle, worksFor, knowsAbout, sameAs và identifier. Loại bỏ dữ liệu sai, thừa hoặc nhạy cảm.

**Bước 8: Kiểm tra graph và template**

Đảm bảo @id được tái sử dụng, không có node trùng lặp mâu thuẫn, không phát JSON-LD nhiều lần và mọi URL đều chính xác.

**Bước 9: Xác thực công cụ**

Dùng Schema Markup Validator để kiểm tra Schema.org, Rich Results Test để xem khả năng hỗ trợ của Google và Search Console để theo dõi crawl/index cùng báo cáo có sẵn.

**Bước 10: Theo dõi sau triển khai**

Kiểm tra lại khi thêm tác giả, đổi slug, cập nhật CMS, đổi plugin SEO hoặc thay template Article/ProfilePage.

~~~mermaid
flowchart TD
    A["Lập danh sách tác giả và bài viết"] --> B["Xác minh người thật và vai trò"]
    B --> C["Tạo Person ID ổn định"]
    C --> D["Kiểm tra trang hồ sơ"]
    D --> E["ProfilePage mainEntity trỏ tới Person"]
    C --> F["Article.author trỏ tới Person"]
    E --> G["Đối chiếu nội dung và JSON-LD"]
    F --> G
    G --> H["Schema Validator và Rich Results Test"]
    H --> I["Theo dõi Search Console và URL"]
~~~

## 19. Mẫu checklist kiểm tra

### Person

- [ ] Mỗi Person đại diện cho một cá nhân thực.
- [ ] name khớp tên công khai trên website.
- [ ] @id ổn định và không bị tái sử dụng cho người khác.
- [ ] url trỏ tới trang hồ sơ đúng nếu có.
- [ ] image là ảnh đúng người và truy cập được.
- [ ] description phản ánh tiểu sử hiển thị.
- [ ] jobTitle và worksFor đúng quan hệ thực tế.
- [ ] knowsAbout chỉ chứa lĩnh vực có căn cứ.
- [ ] sameAs chỉ chứa hồ sơ xác thực.
- [ ] identifier không chứa dữ liệu nhạy cảm.
- [ ] Không khai báo thông tin cá nhân không cần thiết.

### ProfilePage

- [ ] Trang thực sự tập trung vào một người hoặc tổ chức.
- [ ] Không dùng ProfilePage cho trang danh sách nhiều tác giả.
- [ ] @type là ProfilePage.
- [ ] url và @id đúng URL hồ sơ.
- [ ] mainEntity trỏ tới Person @id chính xác.
- [ ] Nội dung trang có tiểu sử, vai trò hoặc thông tin hữu ích.
- [ ] Danh sách bài viết phản ánh đóng góp thật.
- [ ] Canonical và trạng thái crawl/index phù hợp.
- [ ] JSON-LD khớp nội dung hiển thị.

### Article và quan hệ author

- [ ] Mỗi bài có tác giả đúng với byline.
- [ ] author có type phù hợp, thường là Person hoặc Organization.
- [ ] author.name rõ ràng.
- [ ] author.url trỏ tới hồ sơ đúng khi có.
- [ ] author.@id dùng cùng Person ID với ProfilePage.
- [ ] Nhiều tác giả được biểu diễn đầy đủ.
- [ ] Reviewer và editor không bị nhầm thành author.
- [ ] Liên kết byline trên HTML trỏ tới hồ sơ tương ứng.
- [ ] Publisher được mô tả riêng với author.

### Xác thực và vận hành

- [ ] JSON-LD hợp lệ về cú pháp.
- [ ] Schema Markup Validator không có lỗi cấu trúc chưa xử lý.
- [ ] Rich Results Test được dùng để kiểm tra loại kết quả Google hỗ trợ.
- [ ] HTML công khai có JSON-LD sau render.
- [ ] Không có graph trùng lặp hoặc mâu thuẫn từ nhiều plugin.
- [ ] URL hồ sơ và bài viết trả về phản hồi phù hợp.
- [ ] Search Console được kiểm tra sau khi crawler truy cập lại.
- [ ] Có quy trình cập nhật khi tác giả đổi tên, vai trò hoặc URL.
- [ ] Có quy trình gỡ hoặc ẩn thông tin khi hồ sơ không còn công khai.

## Kết luận

Person mô tả cá nhân; ProfilePage mô tả trang tập trung giới thiệu cá nhân; Article mô tả nội dung được xuất bản. Trang hồ sơ nên liên kết tới Person qua mainEntity, còn bài viết liên kết tới cùng Person qua author. Dùng @id ổn định giúp graph nhận diện một tác giả xuyên suốt nhiều bài và trang hồ sơ, đồng thời tránh tách cùng một người thành nhiều node khác nhau.

Hãy bảo đảm thông tin Person chính xác, sameAs chỉ trỏ tới hồ sơ xác thực, byline khớp với author markup và trang ProfilePage có nội dung thực sự hữu ích. Phân biệt tác giả với biên tập viên, người đánh giá và tổ chức xuất bản; không bịa danh tính, chuyên môn hoặc số liệu. Cuối cùng, kiểm tra JSON-LD trong HTML công khai, dùng công cụ Schema.org và Google phù hợp, rồi theo dõi crawl/index sau triển khai. Dữ liệu có cấu trúc giúp mô tả quan hệ rõ ràng, nhưng không bảo đảm rich result hoặc thứ hạng tìm kiếm.
