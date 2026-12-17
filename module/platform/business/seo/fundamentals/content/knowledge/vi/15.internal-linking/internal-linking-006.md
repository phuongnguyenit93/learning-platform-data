# Đánh giá nofollow trên liên kết nội bộ và giới hạn dùng thuộc tính này để điều hướng crawl

`rel="nofollow"` là thuộc tính mô tả mối quan hệ của một liên kết và truyền tín hiệu rằng website không muốn xác nhận hoặc gắn sự bảo chứng biên tập cho đích liên kết đó. Trong hệ thống tìm kiếm của Google, `nofollow` hiện được xem là một **tín hiệu gợi ý (hint)** cho việc xử lý liên kết, không phải lệnh chắc chắn buộc crawler bỏ qua URL.

Vì vậy, gắn `nofollow` lên liên kết nội bộ không phải cách đáng tin cậy để điều khiển crawler đi đâu, không phải cách bảo vệ trang khỏi lập chỉ mục và cũng không phải công cụ tối ưu crawl budget có thể áp dụng hàng loạt. Dùng sai thuộc tính này có thể làm yếu cấu trúc liên kết nội bộ, khiến người dùng khó điều hướng và làm công cụ tìm kiếm nhận ít tín hiệu hơn về mối quan hệ giữa các trang.

Trong SEO Fundamentals, cần phân biệt mục tiêu của liên kết với mục tiêu thu thập dữ liệu và lập chỉ mục. Hãy dùng liên kết nội bộ thông thường cho điều hướng biên tập có ích; dùng các chỉ thị kỹ thuật đúng chức năng khi cần quản lý crawling, indexing, URL trùng lặp hoặc quyền truy cập.

## 1. Hiểu đúng `rel="nofollow"`

Một liên kết HTML có thể mang thuộc tính `rel` để mô tả quan hệ giữa trang hiện tại và URL đích. Ví dụ:

```html
<a href="https://example.com/nguon-tham-khao/" rel="nofollow">
  Xem nguồn tham khảo
</a>
```

`nofollow` xuất phát từ nhu cầu chỉ ra rằng chủ website không muốn truyền sự bảo chứng biên tập thông qua liên kết. Theo cách xử lý hiện nay của Google, thuộc tính này là một tín hiệu để hệ thống xem xét, thay vì một chỉ thị tuyệt đối về việc có crawl URL đích hay không.

### 1.1. `nofollow` không có nghĩa là gì?

- Không có nghĩa URL đích chắc chắn sẽ không được crawl.
- Không có nghĩa URL đích chắc chắn sẽ không được lập chỉ mục.
- Không có nghĩa trang hiện tại bị loại khỏi chỉ mục.
- Không có nghĩa liên kết đã bị xóa khỏi HTML hoặc không còn dùng được với người đọc.
- Không phải cách thay thế `robots.txt`, `noindex`, xác thực đăng nhập hoặc canonical.
- Không phải cách bảo đảm giữ hoặc phân phối PageRank theo ý muốn.

Crawler có thể phát hiện URL qua sitemap, liên kết từ trang khác, liên kết bên ngoài, redirect hoặc nguồn dữ liệu khác. Một URL được gắn `nofollow` ở một vị trí vẫn có thể được biết đến qua một đường dẫn khác.

### 1.2. Phân biệt thuộc tính liên kết và chỉ thị cấp trang

| Cơ chế | Phạm vi tác động | Mục đích chính |
| --- | --- | --- |
| `rel="nofollow"` trên thẻ liên kết | Một liên kết cụ thể | Báo hiệu rằng liên kết không nên được xem như một sự bảo chứng biên tập thông thường. |
| `rel="sponsored"` | Một liên kết cụ thể | Nhận diện liên kết được tạo trong bối cảnh quảng cáo, tài trợ hoặc thỏa thuận thương mại. |
| `rel="ugc"` | Một liên kết cụ thể | Nhận diện liên kết do người dùng tạo, như trong bình luận hoặc bài đăng cộng đồng. |
| Meta robots `nofollow` | Các liên kết trên một trang | Đưa ra tín hiệu rằng crawler không nên theo các liên kết trên trang đó. |
| `robots.txt` | Một đường dẫn hoặc nhóm URL | Quản lý những URL crawler được phép yêu cầu truy cập. |
| Meta robots `noindex` hoặc `X-Robots-Tag: noindex` | Một tài liệu hoặc tài nguyên | Yêu cầu công cụ tìm kiếm không đưa tài liệu vào chỉ mục khi crawler đọc được chỉ thị. |
| `rel="canonical"` | Một trang có nội dung trùng lặp/tương tự | Chỉ ra URL ưu tiên để hợp nhất tín hiệu và chọn URL đại diện. |
| Xác thực/kiểm soát truy cập | Nội dung được bảo vệ | Ngăn người không có quyền truy cập nội dung. |

Các cơ chế trên giải quyết những vấn đề khác nhau. Chọn cơ chế theo mục tiêu thật sự, không dùng một thuộc tính để thay thế mọi loại kiểm soát.

## 2. Vai trò của liên kết nội bộ trong kiến trúc website

Liên kết nội bộ là đường đi giữa các URL trong cùng website. Nó phục vụ người dùng và tạo mối quan hệ có thể khám phá giữa các trang.

### 2.1. Những vai trò chính

1. **Điều hướng:** giúp người đọc chuyển đến trang liên quan hoặc bước tiếp theo.
2. **Khám phá URL:** tạo đường dẫn để crawler phát hiện trang mới hoặc trang sâu.
3. **Ngữ cảnh chủ đề:** anchor text và nội dung xung quanh giúp mô tả trang đích.
4. **Quan hệ phân cấp:** kết nối trang hub, danh mục, trang cha và trang con.
5. **Ưu tiên nội dung:** đường dẫn từ các trang quan trọng giúp thể hiện vai trò của URL trong cấu trúc website.

Một liên kết nội bộ biên tập thông thường nên được tạo dưới dạng liên kết HTML có đích rõ ràng:

```html
<a href="/huong-dan/kiem-ke-hang-hoa/">
  Xem quy trình kiểm kê hàng hóa
</a>
```

Nếu trang đích có ích cho người đọc và thuộc cấu trúc nội dung, không nên tự động thêm `nofollow` chỉ vì muốn crawler ưu tiên URL khác.

### 2.2. Sơ đồ khám phá nội dung

```mermaid
flowchart TD
    H[Trang chủ] --> C[Trang chuyên mục]
    C --> A[Bài hướng dẫn]
    C --> P[Trang sản phẩm]
    A --> R[Tài liệu bổ trợ]
    A --> P
    P --> S[Trang hỗ trợ]
    S --> A
```

Các đường nối thể hiện quan hệ có ích giữa trang cha, trang con và nội dung bổ trợ. Khi gắn `nofollow` không có lý do lên nhiều liên kết trong sơ đồ, website có thể làm suy giảm khả năng truyền tải ngữ cảnh và khiến cấu trúc khó hiểu hơn. Việc crawler có theo một liên kết cụ thể hay không vẫn do hệ thống tìm kiếm quyết định.

## 3. Vì sao không nên dùng `nofollow` để điều hướng crawl?

Một cách làm cũ thường gặp là gắn `nofollow` lên các liên kết nội bộ đến trang đăng nhập, giỏ hàng, trang lọc hoặc URL ít quan trọng để cố hướng crawler sang trang khác. Cách này không giải quyết đúng nguyên nhân và không bảo đảm kết quả mong muốn.

### 3.1. Không phải lệnh chặn crawl

Google có thể xem `nofollow` là tín hiệu gợi ý và lựa chọn cách xử lý khác tùy bối cảnh. URL đích vẫn có thể được phát hiện từ sitemap, một liên kết khác hoặc nguồn bên ngoài. Do đó, không thể dựa vào `nofollow` để bảo đảm crawler không truy cập một URL.

### 3.2. Không phải lệnh chặn index

Một URL có thể được biết đến mà không cần crawler đọc được toàn bộ nội dung. Trong một số trường hợp, công cụ tìm kiếm có thể lập chỉ mục URL dựa trên tín hiệu bên ngoài dù không thể truy cập nội dung.

Nếu mục tiêu là không cho một trang xuất hiện trong kết quả tìm kiếm, cần xem xét `noindex` và bảo đảm crawler có thể truy cập trang để đọc chỉ thị. Chặn URL bằng `robots.txt` có thể khiến crawler không nhìn thấy `noindex` trong tài liệu.

### 3.3. Không phải công cụ PageRank sculpting đáng tin cậy

PageRank sculpting là ý tưởng dùng `nofollow` trên một số liên kết nội bộ để điều khiển cách tín hiệu liên kết được phân phối đến các trang còn lại. Không nên xem đây là kỹ thuật tối ưu hiện đại có kết quả chắc chắn.

Gắn `nofollow` hàng loạt có thể làm giảm các đường dẫn biên tập hữu ích, trong khi không tạo ra cơ chế kiểm soát chính xác lượng tín hiệu mà mỗi trang nhận được. Tập trung xây dựng cấu trúc hợp lý, liên kết đến nội dung quan trọng và cải thiện chất lượng trang đích.

### 3.4. Có thể làm giảm khả năng khám phá và trải nghiệm

Nếu trang chuyên mục gắn `nofollow` lên liên kết đến các bài chi tiết, người dùng vẫn có thể nhấp, nhưng crawler có thể xem tín hiệu đó khác với liên kết biên tập thông thường. Nếu không có đường dẫn thay thế phù hợp, trang con có thể khó được khám phá hơn.

Việc gắn `nofollow` không nhất thiết làm hỏng liên kết với người dùng, nhưng nó làm thay đổi tín hiệu quan hệ mà website gửi đến công cụ tìm kiếm. Đừng gắn thuộc tính này vào các liên kết điều hướng chính chỉ vì muốn tiết kiệm crawl.

## 4. Khi nào `nofollow` có thể phù hợp?

`nofollow` vẫn có vai trò trong việc mô tả liên kết mà website không muốn xác nhận theo cách biên tập thông thường. Tuy nhiên, cần chọn đúng thuộc tính theo nguồn gốc và mục đích liên kết.

### 4.1. Liên kết quảng cáo hoặc tài trợ

Với liên kết được tạo do quảng cáo, tài trợ hoặc thỏa thuận thương mại, Google khuyến nghị dùng `rel="sponsored"`. Có thể dùng `nofollow` nếu cần tương thích với hệ thống khác hoặc chính sách nội bộ, nhưng không nên bỏ qua việc nhận diện quan hệ tài trợ.

```html
<a href="https://example.com/uu-dai/" rel="sponsored">
  Xem ưu đãi được tài trợ
</a>
```

### 4.2. Liên kết do người dùng tạo

Với liên kết do người dùng đăng trong bình luận, diễn đàn hoặc khu vực cộng đồng, `rel="ugc"` mô tả nguồn gốc nội dung. Website có thể kết hợp `ugc` và `nofollow` nếu phù hợp với cách quản lý rủi ro.

```html
<a href="https://example.net/thao-luan/" rel="ugc nofollow">
  Xem liên kết do thành viên chia sẻ
</a>
```

Đối với liên kết do người dùng tạo trỏ đến URL nội bộ, hãy đánh giá cả mục đích và độ tin cậy. Không mặc định tất cả liên kết nội bộ do người dùng tạo đều cần cùng một quy tắc nếu hệ thống đã kiểm duyệt và xác định rõ vai trò.

### 4.3. Liên kết mà website không muốn xác nhận

Nếu website cần tham chiếu một trang nhưng không muốn thể hiện sự bảo chứng biên tập, `nofollow` có thể là một lựa chọn. Tuy nhiên, hãy xem xét liệu có nên dẫn liên kết hay không, nguồn có đáng tin không và người đọc có cần cảnh báo về bối cảnh đó không.

### 4.4. Trường hợp hiếm trên liên kết nội bộ

Với liên kết nội bộ biên tập do chính website tạo, thông thường không cần `nofollow`. Nếu có trường hợp đặc biệt như một liên kết do người dùng chèn, một khu vực nhúng nội dung bên ngoài hoặc một quan hệ không mang tính biên tập, hãy ghi rõ lý do và kiểm tra xem có giải pháp quản lý nội dung phù hợp hơn không.

Không dùng `nofollow` chỉ vì URL đích là trang đăng nhập, giỏ hàng, kết quả tìm kiếm nội bộ, bộ lọc hoặc trang có giá trị SEO thấp. Các trường hợp này cần được xử lý bằng kiến trúc URL, kiểm soát truy cập, `noindex`, canonical hoặc quy tắc crawl phù hợp với mục tiêu.

## 5. Chọn đúng công cụ để quản lý crawl và index

Trước khi thay đổi liên kết, hãy diễn đạt mục tiêu thật rõ:

- Muốn crawler tìm thấy một trang quan trọng?
- Muốn URL không được yêu cầu crawl?
- Muốn tài liệu không xuất hiện trong kết quả tìm kiếm?
- Muốn hợp nhất nhiều URL tương tự về một URL chuẩn?
- Muốn bảo vệ nội dung khỏi người không có quyền?
- Muốn giảm số lượng URL vô hạn do bộ lọc hoặc tham số tạo ra?

Mỗi mục tiêu có cách xử lý khác nhau.

### 5.1. So sánh các cơ chế

| Mục tiêu | Cơ chế thường phù hợp | Giới hạn cần nhớ |
| --- | --- | --- |
| Giúp crawler khám phá trang quan trọng | Liên kết HTML nội bộ rõ ràng, sitemap và cấu trúc hub phù hợp | Không có bảo đảm crawl hoặc index chỉ vì đã thêm liên kết. |
| Không cho nội dung xuất hiện trong chỉ mục | `noindex` trong meta robots hoặc HTTP header `X-Robots-Tag` | Crawler phải truy cập được tài liệu để đọc chỉ thị; không chặn cùng URL bằng robots.txt nếu cần đọc `noindex`. |
| Hạn chế crawler truy cập một vùng URL | `robots.txt` | Không bảo đảm URL không xuất hiện trong chỉ mục nếu URL được biết từ nơi khác. |
| Hợp nhất URL trùng lặp | `rel="canonical"` và liên kết nội bộ/sitemap nhất quán đến URL chuẩn | Canonical là tín hiệu ưu tiên, không phải lệnh xóa URL hoặc chặn crawl tuyệt đối. |
| Bảo vệ trang riêng tư | Xác thực, phân quyền hoặc kiểm soát truy cập ở máy chủ | `noindex` không bảo vệ nội dung; người không có quyền không được tải được tài liệu. |
| Giảm URL lọc không có giá trị | Thiết kế bộ lọc, quy tắc tham số, canonical/noindex/robots theo từng nhóm | Cần kiểm tra tác động đến các trang lọc có nhu cầu tìm kiếm thực. |

### 5.2. `robots.txt`: quản lý quyền crawl

`robots.txt` cho crawler biết những đường dẫn nào được phép hoặc không được phép yêu cầu. Ví dụ minh họa:

```text
User-agent: *
Disallow: /tim-kiem-noi-bo/
Disallow: /tai-khoan/
```

Đây chỉ là ví dụ cấu trúc. Trước khi chặn, cần xác định chính xác nhóm URL, kiểm tra các trang có giá trị tìm kiếm và xác nhận cú pháp với crawler mục tiêu.

Điểm quan trọng:

- `robots.txt` không phải cơ chế bảo mật.
- URL bị chặn crawl vẫn có thể được biết đến và có khả năng xuất hiện trong chỉ mục dưới dạng hạn chế thông tin nếu có tín hiệu bên ngoài.
- Crawler bị chặn không thể đọc `noindex` trong nội dung của URL đó.
- Chặn một thư mục có thể vô tình chặn tài nguyên hoặc trang quan trọng nếu quy tắc quá rộng.

### 5.3. `noindex`: quản lý khả năng xuất hiện trong chỉ mục

Với trang HTML, có thể dùng:

```html
<meta name="robots" content="noindex">
```

Với tài nguyên không phải HTML, có thể dùng HTTP response header phù hợp, chẳng hạn:

```text
X-Robots-Tag: noindex
```

Crawler cần truy cập URL để đọc chỉ thị. Nếu trang đã bị chặn bởi `robots.txt`, công cụ tìm kiếm có thể không nhìn thấy `noindex`. Vì vậy, không nên đồng thời chặn crawl và kỳ vọng crawler đọc được chỉ thị loại khỏi chỉ mục.

`noindex` không phải công cụ tối ưu crawl budget. Nếu dùng trên trang có giá trị tìm kiếm hoặc trang cần làm nguồn khám phá nội dung, hãy đánh giá kỹ hệ quả trước khi triển khai.

### 5.4. Canonical: quản lý URL đại diện

Canonical cho biết URL nào là phiên bản ưu tiên khi nhiều URL có nội dung trùng lặp hoặc rất tương tự. Ví dụ:

```html
<link rel="canonical" href="https://example.com/danh-muc/" />
```

Liên kết nội bộ, sitemap và canonical nên nhất quán với URL chuẩn đã chọn. Canonical không phải lệnh chặn crawl, không phải chuyển hướng và không thay thế việc xử lý các URL không cần tồn tại.

### 5.5. Xác thực để bảo vệ nội dung

Nếu trang chỉ dành cho thành viên, khách hàng hoặc nhân viên, dùng đăng nhập và phân quyền ở máy chủ. Không dựa vào `nofollow`, `noindex` hoặc `robots.txt` để giữ nội dung bí mật.

Các chỉ thị SEO quản lý cách công cụ tìm kiếm xử lý nội dung công khai; chúng không thay thế cơ chế kiểm soát quyền truy cập.

## 6. Xử lý các trường hợp thường bị gắn `nofollow` nhầm

### 6.1. Trang đăng nhập và tài khoản

Trang đăng nhập, tài khoản và cài đặt thường không cần thu hút tìm kiếm. Tuy nhiên, gắn `nofollow` vào liên kết menu không phải giải pháp quản lý crawl đáng tin cậy.

Hãy xem xét:

- Nội dung có thực sự công khai không?
- Trang có cần xác thực không?
- Có nên dùng `noindex` nếu trang công khai nhưng không muốn xuất hiện trong kết quả tìm kiếm?
- URL có được tạo hàng loạt theo session hoặc tham số không?
- Có cần chặn một số endpoint kỹ thuật khỏi crawl không?

Nếu nội dung riêng tư, ưu tiên xác thực. Nếu trang công khai nhưng không cần index, dùng chỉ thị phù hợp và bảo đảm crawler đọc được.

### 6.2. Giỏ hàng và quy trình thanh toán

Giỏ hàng, checkout và trạng thái giao dịch thường là URL theo phiên hoặc phụ thuộc người dùng. Nên kiểm soát việc tạo URL, tránh đưa các URL riêng tư hoặc biến thể phiên vào sitemap và quản lý chỉ mục phù hợp.

Không gắn `nofollow` lên mọi liên kết đến checkout rồi cho rằng crawler không thể biết URL. Nếu URL có thể chứa dữ liệu cá nhân, cần thiết kế bảo mật và token an toàn; SEO directive không bảo vệ thông tin.

### 6.3. Tìm kiếm nội bộ

Trang kết quả tìm kiếm nội bộ thường tạo vô số truy vấn và tổ hợp URL. Hãy quyết định liệu có nhóm trang tìm kiếm nào thực sự có giá trị độc lập hay không. Với phần lớn kết quả tìm kiếm nội bộ không có giá trị landing page, có thể dùng `noindex` và quản lý crawl theo kiến trúc phù hợp.

Không dùng `nofollow` trên tất cả liên kết kết quả để thay thế việc kiểm soát URL truy vấn. Hãy xử lý tham số, phân trang, canonical và robots theo mục tiêu cụ thể.

### 6.4. Bộ lọc và URL tham số

Bộ lọc có thể tạo ra rất nhiều tổ hợp URL: màu sắc, kích thước, giá, thương hiệu, sắp xếp và phân trang. Không phải tổ hợp nào cũng đáng crawl hoặc lập chỉ mục.

Quy trình xử lý:

1. Xác định bộ lọc nào có nhu cầu tìm kiếm và tạo ra trang đích hữu ích.
2. Chọn các tổ hợp được phép tạo URL có thể crawl.
3. Chuẩn hóa thứ tự tham số và tránh tạo nhiều URL cho cùng một trạng thái.
4. Dùng canonical cho biến thể trùng lặp khi phù hợp.
5. Dùng `noindex` cho trang công khai không cần index nếu cần crawler đọc chỉ thị.
6. Dùng robots.txt cho nhóm URL cần hạn chế crawl sau khi đánh giá rủi ro.
7. Giữ liên kết crawlable đến các landing page bộ lọc có giá trị.

Không chặn toàn bộ thư mục lọc nếu một số trang lọc là landing page quan trọng. Cũng không dùng `nofollow` cho mọi nút lọc như một cách thay thế thiết kế URL.

### 6.5. Phân trang

Các liên kết phân trang giúp người dùng và crawler tiếp cận các phần tiếp theo của danh sách. Không gắn `nofollow` một cách máy móc lên liên kết trang 2, 3 hoặc “Tiếp theo”.

Hãy bảo đảm:

- Mỗi trang phân trang có URL và liên kết điều hướng rõ.
- Các sản phẩm hoặc nội dung quan trọng không chỉ có thể tìm thấy qua một đường dẫn bị chặn.
- Trang phân trang không bị canonical sai về trang đầu nếu nội dung danh sách khác nhau và cần được khám phá.
- Các trang không có giá trị tìm kiếm được xử lý theo mục tiêu thực tế, không chỉ theo số trang.

### 6.6. Liên kết trong bình luận và cộng đồng

Liên kết do người dùng tạo có thể dẫn đến spam, quảng cáo hoặc nguồn không đáng tin. Dùng kiểm duyệt, lọc spam và thuộc tính `ugc`/`nofollow` theo chính sách liên kết phù hợp. Không để người dùng tự tạo liên kết điều hướng đến khu vực nhạy cảm hoặc URL nội bộ không được phép.

## 7. Quy trình quyết định có dùng `nofollow` trên liên kết nội bộ không

Trước khi thêm hoặc xóa thuộc tính, hãy đi qua các câu hỏi:

```mermaid
flowchart TD
    A[Kiểm tra liên kết và mục đích] --> B{Liên kết có phải điều hướng biên tập nội bộ?}
    B -->|Có| C[Giữ liên kết HTML thông thường]
    B -->|Không| D{Liên kết có trả phí/tài trợ?}
    D -->|Có| E[Dùng rel sponsored và công bố phù hợp]
    D -->|Không| F{Liên kết do người dùng tạo?}
    F -->|Có| G[Xem xét rel ugc và nofollow]
    F -->|Không| H{Website có chủ đích không bảo chứng liên kết?}
    H -->|Có| I[Xem xét rel nofollow và ghi lý do]
    H -->|Không| C
    C --> J{Mục tiêu thực tế là quản lý crawl/index?}
    E --> J
    G --> J
    I --> J
    J -->|Có| K[Chọn robots, noindex, canonical, auth hoặc URL design phù hợp]
    J -->|Không| L[Kiểm tra trải nghiệm và ngữ cảnh liên kết]
    K --> L
```

### 7.1. Các bước thực hiện

1. Xác định trang nguồn, URL đích và loại liên kết.
2. Xác định liên kết có phải biên tập, tài trợ, UGC hay không bảo chứng.
3. Xác định mục tiêu là mô tả quan hệ liên kết hay quản lý crawl/index.
4. Nếu là điều hướng nội bộ bình thường, giữ liên kết HTML thông thường.
5. Nếu mục tiêu là quản lý crawl/index, chọn đúng cơ chế theo bảng ở phần 5.
6. Kiểm tra sitemap, canonical, robots, meta robots và các đường dẫn khác đến URL.
7. Kiểm thử trên staging hoặc phạm vi nhỏ nếu thay đổi có ảnh hưởng rộng.
8. Ghi lại lý do, URL chịu ảnh hưởng và cách xác minh kết quả.

## 8. Ví dụ thực hành

### 8.1. Trang chuyên mục liên kết đến bài hướng dẫn

**Tình huống:** trang `/kien-thuc/` liên kết đến `/kien-thuc/kiem-ke-hang-hoa/`. Bài hướng dẫn là nội dung công khai, có giá trị và cần được khám phá.

**Quyết định:** dùng liên kết nội bộ thông thường, không thêm `nofollow`.

```html
<a href="/kien-thuc/kiem-ke-hang-hoa/">
  Hướng dẫn kiểm kê hàng hóa
</a>
```

### 8.2. Trang công khai không cần xuất hiện trong tìm kiếm

**Tình huống:** trang xác nhận hoàn tất một quy trình công khai theo URL nhưng không có giá trị như landing page tìm kiếm.

**Mục tiêu:** không đưa trang vào chỉ mục.

**Hướng xử lý:** xem xét `noindex`, đồng thời bảo đảm crawler có thể truy cập trang để đọc chỉ thị. Không dùng `nofollow` ở liên kết dẫn đến trang như giải pháp thay thế.

### 8.3. Khu vực tài khoản chứa dữ liệu riêng tư

**Tình huống:** trang `/tai-khoan/lich-su-don-hang/` hiển thị thông tin đơn hàng của người dùng.

**Mục tiêu:** bảo vệ dữ liệu.

**Hướng xử lý:** yêu cầu xác thực và phân quyền ở máy chủ. `nofollow`, `noindex` hoặc robots.txt không thay thế bảo mật.

### 8.4. Trang lọc tạo hàng nghìn URL

**Tình huống:** bộ lọc tạo nhiều tổ hợp màu sắc, kích thước và thứ tự sắp xếp; phần lớn không có nhu cầu tìm kiếm riêng.

**Mục tiêu:** giữ landing page hữu ích có thể crawl, hạn chế URL biến thể không cần thiết.

**Hướng xử lý:** phân nhóm tổ hợp có giá trị, chuẩn hóa tham số, dùng canonical/noindex/robots theo mục tiêu và không gắn `nofollow` hàng loạt lên liên kết bộ lọc để hy vọng crawler tự bỏ qua.

### 8.5. Liên kết nội bộ trong nội dung do thành viên đăng

**Tình huống:** thành viên diễn đàn chèn URL trong bài viết và liên kết chưa được kiểm duyệt.

**Mục tiêu:** thể hiện đây là liên kết do người dùng tạo và giảm rủi ro spam.

**Hướng xử lý:** áp dụng kiểm duyệt và chính sách UGC; có thể dùng `rel="ugc nofollow"` tùy loại liên kết và cách kiểm soát. Không áp dụng quy tắc này cho toàn bộ liên kết điều hướng do biên tập viên tạo.

## 9. Đo lường và kiểm tra sau khi thay đổi

Không đánh giá hiệu quả bằng số lượng thuộc tính `nofollow` đã thêm. Hãy đo khả năng khám phá, tình trạng crawl/index, trải nghiệm và số URL không cần thiết được tạo ra.

### 9.1. Những dữ liệu cần xem

| Nguồn/dữ liệu | Điều cần kiểm tra |
| --- | --- |
| Crawl website | Liên kết nội bộ, thuộc tính rel, URL đích, mã trạng thái, canonical và độ sâu nhấp chuột. |
| Search Console | Trạng thái lập chỉ mục, URL được chọn làm canonical, lỗi hoặc lý do không lập chỉ mục. |
| Log máy chủ | Crawler thực sự yêu cầu những URL nào, tần suất và nhóm tham số nào được crawl. |
| Sitemap | URL chuẩn, có thể index và cần được khám phá có được khai báo nhất quán không? |
| Phân tích nội bộ | Người dùng có nhấp vào liên kết và hoàn thành hành trình không? |
| Kiểm tra thủ công | HTML thực tế, meta robots, robots.txt, header và xác thực có khớp mục tiêu không? |

### 9.2. Chỉ số và tín hiệu cần theo dõi

- Số URL quan trọng có ít hoặc không có liên kết nội bộ.
- Số liên kết nội bộ bị gắn `nofollow` ngoài chủ đích.
- Số URL trả 4xx/5xx hoặc đi qua chuỗi redirect.
- Tần suất crawler truy cập nhóm URL quan trọng và URL biến thể.
- Trạng thái index và canonical được công cụ tìm kiếm chọn.
- Số lượng URL tham số được crawl theo thời gian.
- Lượt nhấp liên kết và khả năng người dùng đến được nội dung liên quan.

Không có một chỉ số crawl budget đơn giản có thể chứng minh rằng thêm `nofollow` đã cải thiện hiệu quả. Cần phân tích log, quy mô website, chất lượng URL và hành vi crawler trong bối cảnh.

### 9.3. Quy trình kiểm tra thay đổi

1. Lưu trạng thái trước thay đổi: danh sách URL, liên kết, rel, canonical, robots và index.
2. Xác định chính xác nhóm URL và lý do thay đổi.
3. Thực hiện thay đổi trên phạm vi kiểm soát.
4. Crawl lại website để xác nhận HTML và liên kết thực tế.
5. Kiểm tra robots.txt, meta robots, HTTP header và canonical.
6. Theo dõi log crawler và báo cáo lập chỉ mục sau thời gian phù hợp.
7. Kiểm tra người dùng vẫn điều hướng được đến nội dung quan trọng.
8. Hoàn tác nếu phát hiện trang quan trọng bị mất đường dẫn hoặc chỉ thị sai.

## 10. Những sai lầm thường gặp

- **Gắn `nofollow` cho mọi liên kết nội bộ đến trang ít quan trọng:** không tạo ra cơ chế ưu tiên crawl đáng tin cậy.
- **Dùng `nofollow` để ngăn index:** URL vẫn có thể được biết đến qua nguồn khác.
- **Dùng `nofollow` để bảo vệ nội dung riêng tư:** không có tác dụng thay thế xác thực.
- **Chặn robots.txt và kỳ vọng crawler đọc `noindex`:** crawler bị chặn không thể đọc chỉ thị trong trang.
- **Dùng canonical như lệnh chặn crawl:** canonical là tín hiệu chọn URL đại diện, không phải cơ chế chặn.
- **Chặn toàn bộ bộ lọc:** có thể làm mất khả năng khám phá landing page có giá trị.
- **Gắn `nofollow` lên phân trang:** có thể làm suy yếu đường dẫn đến nội dung sâu.
- **Gắn `nofollow` lên breadcrumb và menu:** làm sai lệch các liên kết điều hướng quan trọng.
- **Xem `nofollow` là công cụ PageRank sculpting:** kỳ vọng kiểm soát phân phối tín hiệu chính xác.
- **Không kiểm tra các đường dẫn khác đến URL:** sitemap hoặc backlink vẫn có thể khiến crawler biết URL.
- **Không crawl lại sau thay đổi:** bỏ sót lỗi template áp dụng hàng loạt.
- **Đánh giá chỉ bằng báo cáo index:** bỏ qua trải nghiệm người dùng và log crawl thực tế.

## 11. Checklist quyết định và nghiệm thu

### Trước khi thêm `nofollow`

- [ ] Đã xác định rõ URL nguồn và URL đích.
- [ ] Đã xác định nguồn gốc liên kết: biên tập, tài trợ, UGC hoặc loại khác.
- [ ] Có lý do cụ thể để không bảo chứng liên kết.
- [ ] Đã xác nhận đây không phải nhu cầu chặn crawl, chặn index hoặc bảo mật.
- [ ] Đã cân nhắc `sponsored` hoặc `ugc` nếu phù hợp.
- [ ] Đã kiểm tra các đường dẫn khác đến URL đích.

### Nếu mục tiêu là quản lý crawl/index

- [ ] Đã xác định nhóm URL và kết quả mong muốn.
- [ ] Đã phân biệt robots.txt, noindex, canonical và xác thực.
- [ ] Không chặn crawl khiến crawler không đọc được noindex.
- [ ] Không chặn landing page có giá trị tìm kiếm.
- [ ] Sitemap và liên kết nội bộ nhất quán với URL chuẩn.
- [ ] Đã kiểm tra tác động đến trang quan trọng và nội dung sâu.

### Sau khi triển khai

- [ ] Đã crawl lại và xác nhận thuộc tính rel thực tế.
- [ ] URL quan trọng vẫn có liên kết HTML crawlable.
- [ ] Không có lỗi robots, noindex, canonical hoặc redirect ngoài ý muốn.
- [ ] Đã kiểm tra log crawler và báo cáo index khi phù hợp.
- [ ] Người dùng vẫn điều hướng được đến nội dung cần thiết.
- [ ] Có ghi nhận thay đổi, lý do và người chịu trách nhiệm.

## Kết luận

`rel="nofollow"` mô tả một quan hệ liên kết và là tín hiệu gợi ý cho công cụ tìm kiếm, không phải lệnh điều hướng crawl hoặc ngăn lập chỉ mục đáng tin cậy. Với liên kết nội bộ biên tập thông thường, hãy giữ liên kết HTML rõ ràng và có ích. Nếu mục tiêu là quản lý URL, crawl, index hoặc quyền truy cập, hãy chọn đúng công cụ: robots.txt, noindex, canonical, thiết kế URL hoặc xác thực. Quyết định cần dựa trên vai trò của trang, đường dẫn khám phá thực tế, dữ liệu crawl và trải nghiệm người dùng, thay vì gắn `nofollow` hàng loạt.
