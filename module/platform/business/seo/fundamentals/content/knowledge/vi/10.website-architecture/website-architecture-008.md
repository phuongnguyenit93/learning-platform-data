# Quản lý phân trang, bộ lọc, tìm kiếm nội bộ, tham số URL và session ID

Website có danh mục sản phẩm, bài viết, hồ sơ hoặc kết quả tìm kiếm thường tạo ra nhiều URL từ cùng một tập dữ liệu. Người dùng có thể chuyển sang trang tiếp theo, lọc theo giá, sắp xếp theo mức phổ biến, tìm kiếm trong website hoặc duy trì trạng thái phiên làm việc. Mỗi thao tác có thể thêm đường dẫn, tham số hoặc mã phiên vào URL.

Những URL này giúp website phục vụ nhu cầu sử dụng, nhưng nếu không được thiết kế và quản lý hợp lý, chúng có thể tạo ra nhiều địa chỉ gần như trùng nội dung, làm cấu trúc điều hướng khó hiểu, khiến crawler khám phá quá nhiều tổ hợp và làm dữ liệu phân tích bị phân mảnh. Một số URL còn có thể chứa thông tin phiên hoặc dữ liệu người dùng không nên xuất hiện trong liên kết.

Quản lý kiến trúc URL cần cân bằng ba mục tiêu: người dùng có thể tìm và duyệt nội dung thuận tiện; công cụ tìm kiếm có thể khám phá những trang quan trọng; website kiểm soát được những biến thể không cần lập chỉ mục. Không có một quy tắc duy nhất áp dụng cho mọi website. Cần xác định vai trò của từng loại URL, giá trị riêng của nội dung và cách hệ thống tạo liên kết.

Sau bài học, người học có thể:

- Giải thích cách phân trang, bộ lọc, tìm kiếm nội bộ, tham số URL và session ID tạo ra các biến thể địa chỉ.
- Phân biệt URL phục vụ điều hướng người dùng với URL có giá trị như một trang đích tìm kiếm.
- Thiết kế cấu trúc phân trang để người dùng và crawler tiếp cận được các phần nội dung.
- Xây chính sách cho bộ lọc và điều hướng theo khía cạnh (faceted navigation) nhằm kiểm soát tổ hợp URL.
- Quản lý trang kết quả tìm kiếm nội bộ để tránh tạo chỉ mục không cần thiết.
- Chuẩn hóa tham số, canonical, liên kết nội bộ và quy tắc thu thập dữ liệu.
- Nhận diện rủi ro khi đưa session ID vào URL và đề xuất cách quản lý phiên an toàn hơn.
- Kiểm tra ảnh hưởng của thay đổi kiến trúc URL đến crawling, indexing, trải nghiệm và đo lường.

## 1. Vì sao một website tạo ra nhiều URL?

Một URL thường đại diện cho một tài nguyên hoặc một trạng thái hiển thị của tài nguyên. Trên website động, cùng một danh mục có thể được truy cập qua nhiều URL tùy theo trang hiện tại, bộ lọc, thứ tự sắp xếp, truy vấn tìm kiếm hoặc trạng thái phiên.

Ví dụ, một danh mục máy lọc nước có thể tạo ra:

```text
/may-loc-nuoc/
/may-loc-nuoc/?page=2
/may-loc-nuoc/?brand=brand-a
/may-loc-nuoc/?price_min=2000000&price_max=5000000
/may-loc-nuoc/?brand=brand-a&sort=price-asc
/search?q=may+loc+nuoc
/may-loc-nuoc/?sessionid=abc123
```

Các URL trên có thể phục vụ các mục đích khác nhau:

| Loại URL | Mục đích chính | Câu hỏi SEO cần đặt ra |
|---|---|---|
| URL phân trang | Hiển thị phần tiếp theo của danh sách. | Crawler có thể tìm thấy các trang sau và nội dung có bị coi nhầm là bản sao không? |
| URL bộ lọc | Thu hẹp danh sách theo thuộc tính. | Tổ hợp lọc nào có nhu cầu tìm kiếm và nội dung đủ khác biệt để lập chỉ mục? |
| URL sắp xếp | Thay đổi thứ tự hiển thị. | Thứ tự khác có tạo trang đích hữu ích hay chỉ là bản sao cùng tập sản phẩm? |
| URL tìm kiếm nội bộ | Hiển thị kết quả theo từ khóa người dùng nhập trên website. | Kết quả có nên xuất hiện trên công cụ tìm kiếm hay chỉ phục vụ người đang ở website? |
| URL tham số theo dõi | Ghi nguồn chiến dịch hoặc thông tin đo lường. | Có cần giữ tham số trong URL chuẩn hay có thể quy về trang đích gốc? |
| URL chứa session ID | Duy trì trạng thái phiên. | Mã phiên có tạo URL trùng lặp, rò rỉ dữ liệu hoặc cản trở crawler không? |

### URL khác nhau không đồng nghĩa nội dung khác nhau

Hai URL có thể trả về cùng nội dung hoặc chỉ khác thứ tự sản phẩm. Ví dụ, `?sort=price-asc` và `?sort=price-desc` có thể hiển thị cùng tập sản phẩm theo thứ tự khác nhau. Nếu mỗi trạng thái được tạo thành một URL có thể thu thập, crawler có thể gặp nhiều biến thể gần giống nhau.

Ngược lại, hai URL có thể cùng thuộc một danh mục nhưng đáp ứng nhu cầu khác nhau. Ví dụ, trang “máy lọc nước RO” và trang “máy lọc nước RO dưới 5 triệu” có thể có tập sản phẩm và mục đích lựa chọn khác nhau. Nếu trang thứ hai có nhu cầu thật, danh sách ổn định và nội dung hữu ích, nó có thể đáng được xem xét như một trang đích riêng.

Vì vậy, trước khi quyết định canonical, noindex hoặc chặn thu thập, hãy phân loại URL theo chức năng và giá trị thực tế.

## 2. Phân trang cho danh sách dài

Phân trang (pagination) chia một tập nội dung hoặc sản phẩm thành nhiều trang để người dùng duyệt từng phần. Ví dụ, danh mục có 300 sản phẩm có thể hiển thị 24 sản phẩm mỗi trang. Trang đầu chứa nhóm đầu tiên, trang hai chứa nhóm tiếp theo và tiếp tục như vậy.

### Cấu trúc URL phân trang

Có thể biểu diễn trang phân trang bằng đường dẫn hoặc tham số:

```text
/dien-thoai/page/2/
/dien-thoai/?page=2
```

Hai cách đều có thể hoạt động nếu website xử lý nhất quán. Quan trọng là mỗi trang có URL ổn định, trả về nội dung tương ứng và có thể được khám phá qua liên kết HTML.

### Những nguyên tắc cần bảo đảm

1. **Mỗi trang phân trang hiển thị phần nội dung tương ứng.** Trang 2 phải chứa nhóm sản phẩm hoặc bài viết tiếp theo, không chỉ thay URL nhưng vẫn trả lại trang 1.
2. **URL có thể truy cập trực tiếp.** Khi người dùng hoặc crawler mở URL trang 3, website phải hiển thị đúng trang 3 mà không phụ thuộc việc đã nhấp qua trang 1 và trang 2 trước đó.
3. **Có liên kết điều hướng rõ ràng.** Dùng liên kết HTML có `href` tới trang trước, trang tiếp theo hoặc các trang số khi phù hợp.
4. **Không chỉ dựa vào thao tác cuộn hoặc nút JavaScript.** Nếu dùng tải thêm hoặc infinite scroll, cần có cách truy cập các phần nội dung qua URL phân trang có thể thu thập.
5. **Nội dung và metadata cần phản ánh đúng trang.** Tiêu đề, mô tả, heading và sản phẩm hiển thị phải phù hợp với phần danh sách hiện tại.
6. **Trang cuối cần xử lý đúng.** Không tạo liên kết tiếp theo đến trang rỗng hoặc trả nội dung lặp không cần thiết.

### Liên kết phân trang có thể thu thập

Ví dụ cấu trúc HTML đơn giản:

```html
<nav aria-label="Phân trang">
  <a href="/dien-thoai/">1</a>
  <a href="/dien-thoai/page/2/" aria-current="page">2</a>
  <a href="/dien-thoai/page/3/">3</a>
  <a href="/dien-thoai/page/3/">Tiếp theo</a>
</nav>
```

Đây là ví dụ minh họa. Trên trang 2, `aria-current="page"` nên gắn với liên kết số 2; liên kết “Trước” nếu có phải trỏ về trang 1. Liên kết cần có URL đích thực, không chỉ là phần tử có sự kiện JavaScript mà crawler không thể theo dõi.

### Canonical cho các trang phân trang

Các trang phân trang thường đại diện cho những phần nội dung khác nhau. Không nên mặc định đặt canonical của mọi trang 2, 3, 4 về trang 1 nếu mỗi trang chứa nhóm sản phẩm hoặc bài viết riêng. Cách làm đó có thể khiến công cụ tìm kiếm hiểu rằng các trang sau là bản sao của trang đầu, trong khi chúng chứa liên kết đến những tài nguyên khác.

Trong nhiều trường hợp, mỗi trang phân trang nên có canonical tự tham chiếu tới URL chuẩn của chính trang đó. Nếu trang phân trang thực sự trùng hoàn toàn với một URL khác, cần phân tích nguyên nhân và chọn canonical theo nội dung tương đương thực tế.

Không dựa vào `rel="next"` và `rel="prev"` như tín hiệu lập chỉ mục của Google. Có thể dùng các liên kết này hoặc cấu trúc điều hướng tương đương cho mục đích hỗ trợ người dùng và hệ thống khác, nhưng Google đã thông báo không còn dùng các quan hệ đó như tín hiệu phân trang. Liên kết HTML giữa các trang vẫn rất quan trọng để khám phá nội dung.

### Infinite scroll và nút “Tải thêm”

Infinite scroll giúp người dùng tiếp tục xem nội dung khi cuộn. Nút “Tải thêm” cho phép tải nhóm nội dung kế tiếp mà không chuyển trang hoàn toàn. Các trải nghiệm này có thể thuận tiện, nhưng crawler không nhất thiết thực hiện thao tác cuộn hoặc nhấp nút như người dùng.

Nếu dùng các giao diện này:

- Cung cấp URL riêng cho từng phần phân trang.
- Bảo đảm URL đó trả về nội dung tương ứng khi mở trực tiếp.
- Tạo liên kết HTML có thể truy cập đến các phần tiếp theo.
- Dùng JavaScript để nâng cao trải nghiệm, nhưng giữ đường dẫn có thể khám phá.
- Đồng bộ trạng thái URL với nội dung đang hiển thị nếu người dùng cần chia sẻ hoặc quay lại vị trí đó.
- Kiểm tra bằng cách tải URL trực tiếp và xem HTML/rendered content.

### Những lỗi phân trang thường gặp

- Mọi trang số đều trả về cùng danh sách trang 1.
- Nút “Tiếp theo” chỉ có `onclick`, không có URL đích.
- Trang 2 trở đi bị chặn hoặc gắn `noindex` mà không có chủ đích rõ.
- Canonical của tất cả trang đều trỏ về trang đầu.
- Trang cuối có liên kết đến trang rỗng hoặc URL không tồn tại.
- Tham số phân trang bị thay đổi hoặc bị bỏ khi tải trực tiếp.
- Infinite scroll không có URL phân trang tương ứng.

## 3. Bộ lọc và điều hướng theo khía cạnh

Bộ lọc giúp người dùng thu hẹp danh sách theo thuộc tính như thương hiệu, giá, màu sắc, kích thước, công suất, địa điểm hoặc tình trạng. Điều hướng theo khía cạnh (faceted navigation) kết hợp nhiều bộ lọc để người dùng tìm đúng mặt hàng.

Ví dụ:

```text
/may-loc-nuoc/?brand=brand-a
/may-loc-nuoc/?technology=ro
/may-loc-nuoc/?price=2-5m
/may-loc-nuoc/?brand=brand-a&technology=ro&price=2-5m
```

Nếu mỗi thuộc tính có nhiều giá trị và người dùng có thể kết hợp tùy ý, số lượng tổ hợp URL tăng rất nhanh. Một danh mục có 8 thương hiệu, 5 mức giá, 4 công nghệ và 6 thuộc tính khác có thể tạo ra số lượng trạng thái lớn hơn nhiều so với số trang danh mục cốt lõi.

### Không phải mọi tổ hợp lọc đều nên lập chỉ mục

Hãy chia URL lọc thành các nhóm:

| Nhóm URL | Ví dụ | Hướng xử lý thường cân nhắc |
|---|---|---|
| Trang danh mục cốt lõi | `/may-loc-nuoc/` | Cho phép thu thập và lập chỉ mục nếu trang hữu ích. |
| Trang lọc có nhu cầu tìm kiếm riêng | `/may-loc-nuoc/ro/` hoặc URL lọc ổn định | Cân nhắc trang đích riêng nếu nội dung, danh sách và nhu cầu đủ khác biệt. |
| Tổ hợp lọc quá hẹp hoặc tùy ý | `?brand=a&color=white&price=...&capacity=...` | Thường không cần tạo trang chỉ mục cho mọi tổ hợp. |
| Trạng thái sắp xếp | `?sort=price-asc` | Thường là trạng thái hiển thị, không phải trang nội dung riêng. |
| Bộ lọc không có kết quả | `?brand=unknown` | Hiển thị trạng thái rỗng hữu ích; tránh tạo URL vô hạn hoặc nội dung lỗi. |

### Chọn một tập landing page được kiểm soát

Nếu một bộ lọc đại diện cho nhu cầu tìm kiếm ổn định, có thể tạo landing page riêng với URL dễ hiểu, nội dung giới thiệu hữu ích và danh sách sản phẩm phù hợp. Ví dụ, “máy lọc nước RO” có thể là một danh mục có nhu cầu riêng; “máy lọc nước RO màu trắng dưới 4.250.000 đồng còn 2 sản phẩm” thường là trạng thái lọc tùy thời điểm, chưa chắc cần trang tìm kiếm riêng.

Đối với mỗi trang lọc dự kiến cho phép lập chỉ mục, hãy đánh giá:

- Có nhu cầu tìm kiếm và mục đích rõ ràng không?
- Danh sách có đủ ổn định và có số lượng lựa chọn hữu ích không?
- Trang có tiêu đề, nội dung và cấu trúc riêng phù hợp không?
- Người dùng có thể hiểu vì sao các sản phẩm này được nhóm lại không?
- Trang có thể được duy trì khi giá, tồn kho hoặc danh mục thay đổi không?
- Có URL khác đang phục vụ cùng nhu cầu không?

Chỉ số lượt tìm kiếm ước tính không nên là tiêu chí duy nhất. Trang cần có giá trị với người dùng và phù hợp với khả năng vận hành của website.

### Kiểm soát tổ hợp và thứ tự tham số

Các URL sau có thể biểu diễn cùng một tập lọc:

```text
?brand=a&technology=ro
?technology=ro&brand=a
```

Nếu máy chủ coi hai URL này khác nhau, crawler có thể khám phá các bản sao. Nên chuẩn hóa thứ tự tham số và cách biểu diễn giá trị ở tầng ứng dụng khi có thể.

Ngoài ra, hãy tránh:

- Tham số trùng lặp như `?brand=a&brand=a` nếu không có ý nghĩa.
- Giá trị mặc định được thêm vào URL dù không thay đổi nội dung.
- Nhiều cách viết cho cùng một giá trị như `sort=asc`, `sort=price_asc`, `sort=price-asc`.
- Bộ lọc có thể tạo vòng lặp hoặc tổ hợp không giới hạn.
- Liên kết nội bộ dẫn đến mọi tổ hợp có thể tạo ra.

### Canonical, noindex và robots.txt cho URL bộ lọc

Không có một thiết lập chung cho mọi bộ lọc. Hãy chọn theo mục tiêu:

- Với trang lọc có giá trị riêng và muốn lập chỉ mục, dùng URL ổn định, nội dung hữu ích, liên kết nội bộ phù hợp và canonical tự tham chiếu khi đó là URL chuẩn.
- Với biến thể chỉ thay đổi cách sắp xếp hoặc trạng thái hiển thị, có thể canonical về URL danh mục/lọc tương ứng nếu nội dung thực sự tương đương và chính sách canonical phù hợp.
- Với trang không muốn xuất hiện trong kết quả tìm kiếm nhưng vẫn cần crawler đọc chỉ thị, có thể dùng `noindex` và bảo đảm URL không bị robots.txt chặn trước khi crawler nhìn thấy chỉ thị.
- Với những không gian URL vô hạn hoặc tổ hợp không cần thu thập, kiểm soát liên kết được tạo ra và cân nhắc quy tắc crawling sau khi đã đánh giá tác động. Chặn robots có thể giảm việc thu thập, nhưng crawler sẽ không đọc được `noindex` trên URL bị chặn.

Canonical là tín hiệu hợp nhất URL tương đương, không phải lệnh tuyệt đối. `noindex` là chỉ thị yêu cầu không lập chỉ mục khi crawler truy cập và đọc được. Robots.txt kiểm soát việc crawler truy cập đường dẫn; nó không phải cơ chế bảo mật và không bảo đảm URL bị chặn sẽ biến mất khỏi mọi dạng hiển thị.

## 4. Tìm kiếm nội bộ trên website

Tìm kiếm nội bộ giúp người dùng tìm sản phẩm, bài viết hoặc tài liệu trong website. Khi người dùng nhập từ khóa, website có thể tạo URL như:

```text
/search?q=may+loc+nuoc
/tim-kiem/?keyword=bao+hanh
/search?q=may+loc+nuoc&page=2
```

Các trang kết quả này thường được tạo động từ truy vấn của từng người dùng. Chúng hữu ích trong trải nghiệm website, nhưng thường không phải landing page phù hợp cho công cụ tìm kiếm vì nội dung có thể mỏng, trùng lặp, thay đổi liên tục hoặc không có giá trị biên tập độc lập.

### Phân biệt tìm kiếm nội bộ và trang chủ đề được biên tập

Trang tìm kiếm nội bộ phản ánh kết quả cho một truy vấn do người dùng nhập. Trang chủ đề được biên tập là trang được xây dựng có chủ đích để giải quyết một nhu cầu tìm kiếm cụ thể, có tiêu đề, nội dung, cấu trúc và giá trị duy trì.

Ví dụ, `/search?q=may+loc+nuoc+ro` là kết quả tìm kiếm động. Trang `/may-loc-nuoc-ro/` có thể là landing page danh mục được biên tập với nội dung giới thiệu, lựa chọn sản phẩm và liên kết hữu ích. Hai trang không nên được xem là tương đương chỉ vì cùng chứa cụm từ “máy lọc nước RO”.

### Chính sách SEO thường dùng cho trang kết quả tìm kiếm nội bộ

- Thông thường không cần cho phép các URL kết quả tìm kiếm nội bộ được lập chỉ mục hàng loạt.
- Có thể đặt `noindex` trên các trang kết quả nếu muốn crawler truy cập để đọc chỉ thị nhưng không lập chỉ mục.
- Tránh tạo liên kết crawlable hàng loạt từ trang công khai đến hàng triệu truy vấn nội bộ.
- Kiểm soát phân trang kết quả tìm kiếm nội bộ và các tham số bổ sung.
- Xử lý truy vấn rỗng, ký tự đặc biệt và truy vấn không có kết quả một cách ổn định.
- Không đưa dữ liệu cá nhân, email, số điện thoại hoặc thông tin nhạy cảm vào URL tìm kiếm.
- Dùng dữ liệu tìm kiếm nội bộ để nghiên cứu nhu cầu, nhưng không biến mọi truy vấn thành một URL SEO.

Nếu URL tìm kiếm bị chặn trong robots.txt, crawler có thể không đọc được `noindex` trên trang. Vì vậy, cần quyết định trình tự và mục tiêu rõ ràng. Với hệ thống có không gian truy vấn rất lớn, có thể cần kiểm soát cả liên kết được sinh ra, quy tắc thu thập và chính sách hiển thị. Không dùng robots.txt để bảo vệ thông tin riêng tư.

### Dùng dữ liệu tìm kiếm nội bộ cho nghiên cứu nội dung

Truy vấn người dùng nhập có thể cho biết:

- Sản phẩm hoặc nội dung họ không tìm thấy qua điều hướng.
- Tên gọi và cách diễn đạt thực tế.
- Những câu hỏi phổ biến hoặc chủ đề mới.
- Từ đồng nghĩa, lỗi chính tả và tên model.
- Khoảng trống trong danh mục hoặc chức năng tìm kiếm.

Trước khi phân tích, cần loại bỏ truy vấn rác, dữ liệu thử nghiệm và thông tin có thể nhận diện cá nhân. Nên tổng hợp theo nhóm truy vấn và áp dụng chính sách lưu trữ dữ liệu phù hợp.

## 5. Tham số URL và cách quản lý

Tham số URL (URL parameters hoặc query parameters) thường nằm sau dấu `?`, có dạng khóa–giá trị và được nối bằng dấu `&`.

```text
/products/?brand=a&sort=price-asc&page=2
```

Trong ví dụ này:

- `brand=a` là bộ lọc thương hiệu.
- `sort=price-asc` là thứ tự sắp xếp.
- `page=2` là trang phân trang.

### Phân loại tham số

| Nhóm tham số | Ví dụ | Tác động thường gặp | Cách xử lý cần cân nhắc |
|---|---|---|---|
| Phân trang | `page=2` | Chuyển sang phần nội dung khác. | URL ổn định, nội dung riêng và liên kết điều hướng. |
| Bộ lọc | `brand=a`, `color=black` | Thu hẹp danh sách. | Chọn landing page có giá trị; kiểm soát tổ hợp còn lại. |
| Sắp xếp | `sort=price-asc` | Thay đổi thứ tự cùng tập dữ liệu. | Thường không cần một URL chỉ mục riêng. |
| Theo dõi chiến dịch | `utm_source=email` | Ghi nguồn truy cập. | Dùng canonical phù hợp về URL nội dung chuẩn; giữ dữ liệu tracking trong hệ thống phân tích. |
| Ngôn ngữ/địa điểm | `lang=vi`, `region=vn` | Thay đổi phiên bản nội dung hoặc phạm vi. | Đánh giá URL chuẩn và tín hiệu ngôn ngữ/địa lý; tránh coi hai nội dung khác ngôn ngữ là bản sao tùy tiện. |
| Tìm kiếm nội bộ | `q=...` | Tạo trang kết quả theo truy vấn. | Thường không lập chỉ mục hàng loạt; bảo vệ dữ liệu và kiểm soát crawling. |
| Trạng thái giao diện | `view=grid`, `layout=list` | Thay đổi cách trình bày. | Thường không cần URL riêng trong chỉ mục. |
| Phiên | `sid=...` | Gắn trạng thái người dùng/phiên. | Tránh đưa session ID vào URL. |

### Chuẩn hóa URL

Chuẩn hóa giúp một tài nguyên có một địa chỉ ưu tiên rõ ràng. Các vấn đề cần xem xét:

- Thứ tự tham số có thể thay đổi nhưng nội dung không đổi.
- Tham số mặc định không cần thiết xuất hiện trong URL.
- Tham số trùng lặp hoặc giá trị rỗng.
- Mã hóa ký tự và khoảng trắng không nhất quán.
- Khác biệt chữ hoa/chữ thường trong khóa hoặc giá trị.
- Dấu gạch chéo cuối URL hoặc biến thể đường dẫn.
- Nhiều tham số theo dõi được thêm nối tiếp.

Việc chuẩn hóa nên thực hiện ở tầng ứng dụng hoặc máy chủ khi phù hợp, thay vì chỉ dựa vào canonical để xử lý mọi biến thể. Nếu hai URL thực sự tương đương, có thể dùng chuyển hướng 301 để hợp nhất địa chỉ khi không cần giữ trạng thái riêng. Nếu URL cần tồn tại cho chức năng người dùng, có thể giữ URL chức năng và dùng canonical hoặc chính sách index phù hợp.

### Tham số theo dõi chiến dịch

UTM và các tham số tracking thường làm URL đích có nhiều phiên bản:

```text
/huong-dan-kiem-ke/?utm_source=newsletter&utm_medium=email&utm_campaign=inventory_guide
```

Các tham số này thường không làm thay đổi nội dung trang. Website có thể giữ chúng để hệ thống phân tích ghi nhận nguồn chiến dịch, đồng thời đặt canonical về URL nội dung chuẩn nếu các phiên bản chỉ khác tham số theo dõi.

Không xóa tham số trước khi hệ thống phân tích có cơ hội ghi nhận chúng. Nếu máy chủ chuyển hướng, hãy kiểm tra việc giữ lại thông tin chiến dịch trong quá trình xử lý. Quy tắc canonical và chuyển hướng cần được thử nghiệm để tránh mất attribution.

### Tham số có thứ tự và tham số không có thứ tự

Một số tham số mang ý nghĩa theo thứ tự hoặc có thể lặp lại. Ví dụ, lựa chọn nhiều kích thước có thể được biểu diễn thành một danh sách. Trước khi sắp xếp tham số hoặc gộp giá trị, cần biết cách ứng dụng diễn giải chúng.

Không thay đổi URL theo quy tắc chung nếu có nguy cơ thay đổi kết quả. Chuẩn hóa chỉ an toàn khi hai cách biểu diễn thực sự tạo cùng một trạng thái nội dung.

## 6. Session ID và rủi ro khi đưa mã phiên vào URL

Session ID là mã định danh phiên được dùng để liên kết các yêu cầu của một người dùng trong một khoảng thời gian hoặc một phiên làm việc. Một số hệ thống cũ hoặc cấu hình đặc biệt có thể đưa mã phiên trực tiếp vào URL:

```text
/catalog/?sid=7f3a9c...
```

Điều này có thể tạo ra nhiều URL khác nhau cho cùng một tài nguyên. Crawler có thể nhìn thấy mỗi URL như một địa chỉ riêng, dẫn đến lặp nội dung, tăng không gian URL và tạo khó khăn khi chuẩn hóa.

### Rủi ro SEO và vận hành

- **URL trùng lặp:** cùng một trang có nhiều session ID khác nhau.
- **Crawl không hiệu quả:** crawler có thể đi theo các liên kết chứa session ID và tiếp tục khám phá nhiều URL biến thể.
- **Phân tán tín hiệu:** liên kết bên ngoài hoặc nội bộ có thể trỏ đến các URL phiên khác nhau.
- **Khó chia sẻ và lưu dấu trang:** URL được chia sẻ có thể hết hạn hoặc mở sai phiên.
- **Rò rỉ mã phiên:** URL có thể xuất hiện trong lịch sử trình duyệt, log máy chủ, analytics, ảnh chụp, liên kết được chia sẻ hoặc header referrer tùy cách triển khai.
- **Rủi ro bảo mật:** nếu mã phiên có thể bị đoán, đánh cắp hoặc tái sử dụng, người khác có thể truy cập trạng thái phiên của người dùng.
- **Ảnh hưởng đo lường:** URL có nhiều mã phiên có thể chia nhỏ dữ liệu trang và gây khó khăn khi phân tích.

Session ID không nên được xem như một tham số SEO thông thường. Nó có thể là dữ liệu xác thực hoặc thông tin nhạy cảm, do đó cần được quản lý theo nguyên tắc bảo mật phiên.

### Cách quản lý phiên phù hợp hơn

Trong nhiều hệ thống web hiện đại, cookie được dùng để lưu mã phiên hoặc một token phiên phù hợp, còn máy chủ quản lý trạng thái tương ứng. Cách triển khai cụ thể phụ thuộc kiến trúc ứng dụng, yêu cầu bảo mật và chính sách quyền riêng tư.

Các nguyên tắc quan trọng:

- Tránh đặt session ID hoặc token xác thực trong URL.
- Dùng cơ chế cookie an toàn với các thuộc tính phù hợp như `Secure`, `HttpOnly` và `SameSite` theo yêu cầu ứng dụng.
- Không để crawler cần một phiên cá nhân để truy cập nội dung công khai.
- Bảo đảm URL công khai ổn định, không phụ thuộc mã phiên.
- Nếu cần loại bỏ session ID cũ khỏi URL, kiểm tra chuyển hướng và trạng thái trước khi triển khai.
- Vô hiệu hóa phiên khi đăng xuất hoặc khi có sự kiện bảo mật cần thiết.
- Không ghi token phiên vào log hoặc dữ liệu phân tích không cần thiết.

### Xử lý URL cũ có session ID

Nếu website đang có URL chứa session ID, cần kiểm tra trước:

1. Mã đó có thực sự là session ID hay chỉ là mã nội dung công khai?
2. Có thể xác định URL nội dung chuẩn mà không cần mã phiên không?
3. Máy chủ có thể phục vụ cùng nội dung qua URL chuẩn không?
4. Có cần chuyển hướng URL cũ sang URL sạch không?
5. Việc loại bỏ mã có làm mất trạng thái giỏ hàng hoặc giao dịch đang diễn ra không?
6. Có cần hết hạn hoặc thu hồi các phiên đã bị lộ không?

Với URL công khai có nội dung tương đương, chuyển hướng sang URL không có session ID có thể giúp hợp nhất địa chỉ. Nhưng không được xóa hoặc chuyển hướng một cách mù quáng nếu mã đó đang được dùng cho giao dịch, xác thực hoặc trạng thái riêng. Nhóm phát triển và bảo mật cần xác định phương án an toàn trước khi thay đổi.

## 7. Chọn canonical, noindex, robots.txt và chuyển hướng

Các công cụ này giải quyết những vấn đề khác nhau. Dùng sai có thể khiến crawler không đọc được chỉ thị, URL quan trọng bị loại khỏi chỉ mục hoặc các biến thể tiếp tục tồn tại.

| Cơ chế | Mục đích chính | Giới hạn cần hiểu |
|---|---|---|
| Canonical | Gợi ý URL ưu tiên trong nhóm URL có nội dung trùng hoặc rất tương đương. | Là tín hiệu, không phải lệnh tuyệt đối; cần nhất quán với liên kết, sitemap và chuyển hướng. |
| `noindex` | Yêu cầu không đưa trang vào chỉ mục khi crawler truy cập và đọc được chỉ thị. | Không ngăn crawler truy cập; nếu bị robots.txt chặn, crawler có thể không thấy chỉ thị. |
| Robots.txt | Kiểm soát crawler có được phép truy cập đường dẫn hay không. | Không phải cơ chế bảo mật và không bảo đảm URL biến mất khỏi mọi kết quả. |
| Chuyển hướng 301 | Chuyển người dùng và crawler sang URL thay thế lâu dài. | Cần bảo đảm URL đích đúng, không tạo chuỗi/vòng lặp và không làm mất chức năng. |
| Liên kết nội bộ | Hướng dẫn người dùng và crawler đến các URL quan trọng. | Không nên tạo hàng loạt liên kết đến tổ hợp URL không cần thiết. |

### Quy trình lựa chọn

1. Xác định URL có nội dung riêng hay chỉ là trạng thái của một trang khác.
2. Xác định URL đó có cần xuất hiện trong kết quả tìm kiếm không.
3. Nếu cần lập chỉ mục, bảo đảm nội dung hữu ích, URL ổn định, canonical đúng và có liên kết khám phá.
4. Nếu không cần lập chỉ mục nhưng cần crawler đọc chỉ thị, cân nhắc `noindex` và không chặn URL bằng robots.txt trong giai đoạn crawler cần đọc chỉ thị.
5. Nếu URL chỉ là bản sao không cần tồn tại, cân nhắc chuyển hướng hoặc canonical tùy chức năng và mức tương đương.
6. Nếu không gian URL quá lớn, kiểm soát các liên kết sinh ra và đánh giá quy tắc crawling với dữ liệu thực tế.
7. Kiểm tra kết quả bằng công cụ quản trị tìm kiếm, log máy chủ và kiểm tra URL mẫu.

### Ví dụ chính sách cho danh mục thương mại điện tử

| URL | Có giá trị trang riêng? | Mục tiêu lập chỉ mục | Hướng xử lý minh họa |
|---|---|---|---|
| `/may-loc-nuoc/` | Có | Có | Trang danh mục chính, canonical tự tham chiếu. |
| `/may-loc-nuoc/ro/` | Có thể có | Cân nhắc có | Landing page công nghệ RO có nội dung và danh sách phù hợp. |
| `/may-loc-nuoc/?sort=price-asc` | Thường không | Thường không | Giữ chức năng sắp xếp; canonical về URL danh mục/lọc tương ứng nếu nội dung tương đương. |
| `/may-loc-nuoc/?page=2` | Có phần danh sách riêng | Tùy chiến lược, cần truy cập được | URL phân trang ổn định, liên kết crawlable, canonical phản ánh trang đó. |
| `/search?q=may+loc+nuoc` | Thường không | Thường không | Trang tìm kiếm nội bộ có chính sách noindex phù hợp; kiểm soát crawling. |
| `/may-loc-nuoc/?sid=abc123` | Không nên | Không | Loại session ID khỏi URL công khai sau khi xử lý an toàn. |

Đây là ví dụ định hướng. Chính sách cuối cùng cần dựa trên cấu trúc thực tế, loại trang, mức tương đương nội dung và mục tiêu website.

## 8. Thiết kế kiến trúc URL có thể mở rộng

Quản lý URL hiệu quả bắt đầu từ thiết kế ứng dụng, không chỉ từ cấu hình SEO sau khi website đã tạo ra hàng triệu biến thể.

### Đặt quy tắc URL trước khi phát triển

Với mỗi tính năng, hãy xác định:

- Tính năng có cần thay đổi URL hay chỉ thay đổi trạng thái giao diện?
- URL có cần chia sẻ, lưu dấu trang hoặc mở trực tiếp không?
- Trạng thái đó có nội dung đủ khác biệt để xem như trang riêng không?
- Có cần lập chỉ mục không?
- Tham số nào là bắt buộc và tham số nào là tùy chọn?
- Thứ tự tham số có ảnh hưởng nội dung không?
- Có thể tạo vô hạn tổ hợp hoặc vòng lặp không?
- Cách xử lý URL không hợp lệ, không có kết quả và giá trị mặc định là gì?

### Tạo danh sách tham số được cho phép

Có thể lập một bảng kiểm soát:

| Tham số | Loại | Giá trị hợp lệ | Thay đổi nội dung? | Có thể lập chỉ mục? |
|---|---|---|---|---|
| `page` | Phân trang | Số nguyên trong phạm vi | Có, đổi nhóm kết quả | Theo chính sách phân trang. |
| `brand` | Bộ lọc | Mã thương hiệu tồn tại | Có, thu hẹp sản phẩm | Chỉ với nhóm được chọn. |
| `sort` | Sắp xếp | `price-asc`, `price-desc`, `popular` | Chủ yếu đổi thứ tự | Thường không. |
| `q` | Tìm kiếm nội bộ | Chuỗi truy vấn | Có, đổi kết quả | Thường không. |
| `utm_source` | Theo dõi | Chuỗi nguồn chiến dịch | Không đổi nội dung | Không tạo URL chuẩn riêng. |
| `sid` | Phiên | Mã phiên | Có thể đổi trạng thái phiên | Không đưa vào URL công khai. |

Bảng này cần được nhóm SEO, phát triển và phân tích cùng quản lý. Khi thêm tham số mới, cần cập nhật quy tắc chuẩn hóa, canonical, robots và tracking nếu có liên quan.

### Giới hạn số tổ hợp

Một số biện pháp có thể giảm không gian URL:

- Chỉ tạo liên kết đến các bộ lọc có giá trị và được chọn.
- Không cho phép mọi thứ tự kết hợp nếu thứ tự không có ý nghĩa.
- Chuẩn hóa tham số và loại bỏ giá trị mặc định.
- Không tạo liên kết crawlable cho trạng thái giao diện không cần URL.
- Giới hạn độ sâu và cách phân trang của kết quả tìm kiếm nội bộ.
- Trả trạng thái phù hợp cho tổ hợp không hợp lệ hoặc không có kết quả.
- Đưa các trang lọc quan trọng thành landing page ổn định thay vì dựa vào tổ hợp tham số tùy ý.

Không chặn toàn bộ tham số chỉ vì chúng là tham số. Một số tham số như phân trang hoặc bộ lọc quan trọng có thể giúp crawler khám phá nội dung cần thiết.

## 9. Quy trình kiểm tra và chẩn đoán URL

Khi website có nhiều URL biến thể hoặc phát hiện vấn đề crawling, hãy kiểm tra từ cấu trúc đến hành vi thực tế.

### Bước 1: Thu thập mẫu URL

Lấy URL từ sitemap, crawl nội bộ, log máy chủ, báo cáo lập chỉ mục, dữ liệu phân tích và hệ thống tạo URL. Chọn mẫu cho từng nhóm: phân trang, lọc, sắp xếp, tìm kiếm, tracking và session.

### Bước 2: Phân loại theo chức năng

Ghi URL gốc, tham số, nội dung trả về, trạng thái HTTP, canonical, robots, `noindex` và khả năng truy cập. Xác định URL có cần thiết cho người dùng không.

### Bước 3: Kiểm tra nội dung và tính tương đương

So sánh title, heading, danh sách sản phẩm/bài viết, nội dung chính và URL chuẩn. Xác định biến thể có tạo nội dung mới hay chỉ đổi thứ tự/hiển thị.

### Bước 4: Kiểm tra đường dẫn crawler có thể khám phá

Kiểm tra liên kết nội bộ, phân trang, bộ lọc và sitemap. Xem crawler có thể đi đến trang quan trọng mà không phải tạo vô hạn tổ hợp không.

### Bước 5: Kiểm tra chỉ thị và phản hồi máy chủ

Kiểm tra mã HTTP, chuyển hướng, robots.txt, canonical, meta robots hoặc header `X-Robots-Tag`. Bảo đảm các chỉ thị không mâu thuẫn và crawler có thể truy cập khi cần đọc chúng.

### Bước 6: Kiểm tra log và báo cáo

Quan sát crawler có truy cập quá nhiều URL tham số, URL session hoặc trang tìm kiếm nội bộ không. Đối chiếu với báo cáo lập chỉ mục để xem nhóm URL nào được thu thập, được lập chỉ mục hoặc bị loại.

### Bước 7: Sửa theo nhóm và xác minh

Thay đổi quy tắc ở tầng ứng dụng hoặc template nếu có thể, sau đó kiểm tra URL mẫu trước khi triển khai rộng. Theo dõi số URL biến thể được tạo, số lần crawler truy cập, trạng thái lập chỉ mục và hiệu quả của các trang đích quan trọng.

## 10. Ví dụ thực hành: website thương mại điện tử

### Bối cảnh giả định

Một cửa hàng bán đồ gia dụng có danh mục 500 sản phẩm. Người dùng có thể phân trang, lọc theo thương hiệu, giá, màu sắc và công suất; sắp xếp theo giá hoặc mức phổ biến; tìm kiếm nội bộ theo tên sản phẩm. Hệ thống cũ còn thêm `sid` vào một số URL khi người dùng mở danh mục.

Các URL ví dụ:

```text
/may-loc-nuoc/
/may-loc-nuoc/?page=2
/may-loc-nuoc/?brand=a
/may-loc-nuoc/?brand=a&price=2-5m
/may-loc-nuoc/?brand=a&price=2-5m&sort=price-asc
/search?q=may+loc+nuoc
/may-loc-nuoc/?sid=9d82f1
```

### Phân loại và đề xuất

| URL | Vai trò | Vấn đề tiềm ẩn | Đề xuất kiểm tra/thiết kế |
|---|---|---|---|
| `/may-loc-nuoc/` | Danh mục chính | Có thể thiếu nội dung giới thiệu hoặc liên kết tới nhóm quan trọng. | Giữ URL ổn định, kiểm tra nội dung và canonical. |
| `?page=2` | Phần tiếp theo của danh sách | Có thể không truy cập trực tiếp hoặc bị canonical về trang 1. | Bảo đảm nội dung trang 2 khác, có liên kết và canonical phù hợp. |
| `?brand=a` | Bộ lọc thương hiệu | Có thể có giá trị tìm kiếm hoặc chỉ là trạng thái tạm. | Kiểm tra nhu cầu, số sản phẩm và khả năng tạo landing page ổn định. |
| `?brand=a&price=2-5m` | Tổ hợp bộ lọc | Có thể tạo nhiều biến thể theo mức giá và thương hiệu. | Kiểm soát tổ hợp; chỉ cho phép index nếu có lý do riêng. |
| Thêm `sort=price-asc` | Trạng thái sắp xếp | Nội dung gần như cùng tập sản phẩm, khác thứ tự. | Thường không tạo URL chỉ mục riêng; chuẩn hóa/canonical theo chính sách. |
| `/search?q=...` | Tìm kiếm nội bộ | Truy vấn tùy ý có thể tạo số lượng URL lớn. | Thường noindex, kiểm soát crawling và không đưa dữ liệu nhạy cảm vào truy vấn. |
| `?sid=...` | Trạng thái phiên | Tạo URL trùng lặp và có thể lộ mã phiên. | Chuyển quản lý phiên sang cơ chế phù hợp; loại mã khỏi URL công khai an toàn. |

### Các bước thực hiện

1. Lập danh sách tham số và xác định tham số nào thay đổi nội dung.
2. Kiểm tra 20–50 URL mẫu từ từng nhóm, gồm URL hợp lệ, rỗng và tổ hợp không hợp lệ.
3. Xác định các landing page lọc có nhu cầu tìm kiếm ổn định, ví dụ danh mục theo công nghệ hoặc thương hiệu nếu đủ sản phẩm và thông tin.
4. Giữ phân trang có thể truy cập trực tiếp và có liên kết HTML.
5. Chuẩn hóa tham số sắp xếp và tham số tracking.
6. Áp dụng chính sách cho trang tìm kiếm nội bộ và kiểm tra dữ liệu truy vấn có chứa thông tin riêng tư không.
7. Phối hợp phát triển và bảo mật để loại bỏ session ID khỏi URL mà không làm hỏng trạng thái giao dịch.
8. Theo dõi log crawler, báo cáo lập chỉ mục và dữ liệu trang đích sau triển khai.

### Kết quả cần hướng tới

- Người dùng có thể duyệt, lọc, sắp xếp và tìm sản phẩm ổn định.
- URL phân trang quan trọng có thể truy cập và khám phá.
- Chỉ những trang lọc có giá trị rõ mới được xem xét cho lập chỉ mục.
- URL sắp xếp và tracking không tạo ra nhiều bản sao không cần thiết.
- Trang tìm kiếm nội bộ không phát sinh hàng loạt landing page mỏng.
- Session ID không xuất hiện trong URL công khai.
- Nhóm có thể theo dõi tác động bằng dữ liệu crawler, trạng thái URL và hiệu quả tìm kiếm.

## 11. Đo lường sau khi thay đổi kiến trúc URL

Không nên chỉ đếm số URL giảm đi. Mục tiêu là giảm biến thể không cần thiết trong khi giữ khả năng khám phá và lập chỉ mục của trang quan trọng.

### Chỉ số và dữ liệu nên theo dõi

| Nhóm | Dữ liệu | Câu hỏi |
|---|---|---|
| Cấu trúc URL | Số URL theo loại tham số, số tổ hợp, tỷ lệ URL chuẩn hóa | Không gian URL có được kiểm soát không? |
| Crawling | Log crawler, số yêu cầu theo nhóm URL, mã phản hồi | Crawler dành thời gian cho trang nào? Có truy cập quá nhiều biến thể không? |
| Indexing | Trạng thái lập chỉ mục, canonical được chọn, URL bị loại | Trang quan trọng có được xử lý đúng không? |
| SEO | Hiển thị, nhấp, truy vấn và vị trí theo URL/danh mục | Các landing page có giá trị có giữ được khả năng tiếp cận không? |
| Trải nghiệm | Tỷ lệ dùng bộ lọc, sắp xếp, phân trang, tìm kiếm nội bộ | Người dùng có hoàn thành việc tìm sản phẩm không? |
| Chuyển đổi | Thêm giỏ hàng, đăng ký, mua hàng hoặc yêu cầu tư vấn | Thay đổi có ảnh hưởng hành động kinh doanh không? |
| Bảo mật/vận hành | URL có session ID, lỗi phiên, chuyển hướng, lỗi trạng thái | Phiên có được quản lý an toàn và ổn định không? |

### So sánh trước và sau

Ghi ngày triển khai, phạm vi URL, quy tắc thay đổi và nhóm URL đối chứng nếu có thể. So sánh theo cùng khoảng thời gian và xem xét mùa vụ, thay đổi tồn kho, chiến dịch hoặc cập nhật khác diễn ra cùng lúc.

Nếu số URL được thu thập giảm nhưng các trang quan trọng vẫn được khám phá và lập chỉ mục ổn định, đó có thể là dấu hiệu không gian URL được kiểm soát tốt hơn. Nếu các trang danh mục hoặc trang phân trang quan trọng biến mất khỏi báo cáo, cần kiểm tra lại canonical, robots, liên kết và phản hồi máy chủ.

## 12. Những sai lầm thường gặp

- **Canonical mọi trang phân trang về trang đầu:** có thể làm mất tín hiệu về các phần nội dung riêng. Kiểm tra nội dung từng trang và dùng canonical phù hợp.
- **Chỉ dùng nút JavaScript để chuyển trang:** crawler hoặc người dùng không có JavaScript phù hợp có thể không truy cập được phần tiếp theo. Cung cấp URL và liên kết HTML.
- **Cho phép mọi tổ hợp bộ lọc được lập chỉ mục:** tạo không gian URL rất lớn và nhiều trang ít giá trị. Chọn landing page theo nhu cầu thực.
- **Chặn robots trước khi crawler đọc được noindex:** crawler không thể nhìn thấy chỉ thị trên trang bị chặn. Xác định rõ mục tiêu crawling và indexing.
- **Dùng noindex thay cho kiểm soát URL:** vẫn có thể tạo ra rất nhiều URL cần crawler truy cập. Kiểm soát liên kết sinh ra và quy tắc ứng dụng.
- **Coi robots.txt là công cụ bảo mật:** URL bị chặn vẫn có thể được biết đến qua liên kết bên ngoài. Bảo vệ dữ liệu bằng xác thực và kiểm soát truy cập.
- **Cho rằng URL tham số nào cũng xấu:** tham số phân trang hoặc landing page lọc có thể cần thiết. Đánh giá theo chức năng và giá trị.
- **Xóa mọi tham số tracking ngay khi tải trang:** có thể làm mất dữ liệu chiến dịch trước khi hệ thống phân tích ghi nhận. Kiểm tra luồng tracking và chuyển hướng.
- **Để session ID trong URL:** tạo bản sao và có nguy cơ lộ mã phiên. Dùng cơ chế quản lý phiên phù hợp.
- **Dùng canonical để sửa nội dung khác biệt lớn:** canonical không phải cách hợp nhất các trang có nhiệm vụ khác nhau. Tạo cấu trúc và URL đúng từ đầu.
- **Không kiểm tra URL trực tiếp:** trang hoạt động khi đi từ trang chủ nhưng lỗi khi mở trực tiếp. Kiểm tra URL phân trang/lọc ở trạng thái độc lập.
- **Không giám sát sau triển khai:** lỗi quy tắc có thể ảnh hưởng hàng nghìn URL. Theo dõi log, báo cáo lập chỉ mục và mẫu URL quan trọng.

## 13. Checklist triển khai

### Phân trang

- [ ] Mỗi trang có URL ổn định và nội dung đúng phần danh sách.
- [ ] URL trang 2 trở đi có thể mở trực tiếp.
- [ ] Liên kết trước/sau hoặc số trang là liên kết HTML có `href`.
- [ ] Trang cuối và trạng thái trang không hợp lệ được xử lý đúng.
- [ ] Canonical không mặc định dồn mọi trang về trang 1.
- [ ] Infinite scroll hoặc tải thêm có URL phân trang tương ứng.

### Bộ lọc và sắp xếp

- [ ] Đã lập danh sách tham số và giá trị hợp lệ.
- [ ] Đã xác định landing page lọc nào có nhu cầu và nội dung riêng.
- [ ] Đã kiểm soát tổ hợp lọc và thứ tự tham số.
- [ ] Trạng thái sắp xếp không tạo bản sao chỉ mục không cần thiết.
- [ ] URL không có kết quả hoặc giá trị sai trả trạng thái phù hợp.
- [ ] Canonical, noindex và robots được dùng theo mục tiêu rõ ràng.

### Tìm kiếm nội bộ

- [ ] Trang kết quả phục vụ người dùng và có xử lý truy vấn rỗng.
- [ ] Có chính sách lập chỉ mục rõ ràng, thường không index hàng loạt.
- [ ] Liên kết crawlable đến truy vấn tùy ý được kiểm soát.
- [ ] Truy vấn không chứa thông tin cá nhân hoặc dữ liệu nhạy cảm.
- [ ] Dữ liệu tìm kiếm nội bộ được dùng để nghiên cứu nhu cầu theo cách phù hợp quyền riêng tư.

### Tham số và session ID

- [ ] Tham số chức năng, tracking và trạng thái được phân loại.
- [ ] URL tương đương được chuẩn hóa.
- [ ] Tracking được ghi nhận trước khi loại bỏ hoặc chuyển hướng tham số.
- [ ] Session ID không nằm trong URL công khai.
- [ ] Cơ chế phiên không làm crawler cần đăng nhập để đọc nội dung công khai.
- [ ] Chuyển hướng cũ được kiểm tra để không phá vỡ giao dịch hoặc trạng thái người dùng.

### Xác minh và đo lường

- [ ] Đã kiểm tra URL mẫu trực tiếp và sau khi render.
- [ ] Đã kiểm tra mã HTTP, robots, noindex và canonical.
- [ ] Đã xem liên kết nội bộ và sitemap.
- [ ] Đã kiểm tra log crawler hoặc dữ liệu crawl phù hợp.
- [ ] Đã ghi mốc triển khai và chỉ số nền.
- [ ] Đã đặt lịch kiểm tra lại sau thay đổi.

## 14. Bài tập thực hành

### Bối cảnh

Một website bán thiết bị điện tử có danh mục laptop. Người dùng có thể lọc theo thương hiệu, RAM, kích thước màn hình và mức giá; sắp xếp theo giá hoặc đánh giá; tìm kiếm nội bộ theo model; phân trang 20 sản phẩm mỗi trang. Một số URL còn chứa tham số chiến dịch và session ID.

### Nhiệm vụ

1. Liệt kê các loại URL mà website có thể tạo ra và phân loại theo chức năng.
2. Chọn hai bộ lọc có khả năng tạo landing page tìm kiếm và nêu bằng chứng cần thu thập.
3. Đề xuất chính sách cho URL sắp xếp và tổ hợp bộ lọc nhiều thuộc tính.
4. Mô tả cách bảo đảm trang 2, trang 3 có thể được mở trực tiếp và crawler khám phá.
5. Đề xuất chính sách cho URL tìm kiếm nội bộ, gồm `noindex`, robots và bảo vệ dữ liệu truy vấn.
6. Nêu cách xử lý tham số UTM để vừa đo chiến dịch vừa tránh tạo URL chuẩn trùng lặp.
7. Đề xuất cách loại session ID khỏi URL mà không làm mất trạng thái đăng nhập hoặc giỏ hàng.
8. Lập danh sách URL mẫu và phép kiểm tra trước/sau triển khai.
9. Chọn các chỉ số để đánh giá hiệu quả và phát hiện tác động phụ.

### Sản phẩm cần nộp

- Bảng phân loại URL và tham số.
- Ma trận quyết định index/noindex/canonical/robots/redirect.
- Sơ đồ liên kết phân trang và landing page lọc.
- Chính sách tìm kiếm nội bộ và session ID.
- Kế hoạch kiểm tra URL, log crawler và báo cáo lập chỉ mục.
- Bộ chỉ số trước/sau và lịch giám sát.

### Gợi ý tự đối chiếu

Một lời giải tốt cần phân biệt URL có nội dung khác biệt với URL chỉ thay đổi trạng thái giao diện. Trang phân trang phải truy cập được; bộ lọc cần chọn lọc theo giá trị; tìm kiếm nội bộ cần kiểm soát chỉ mục; tham số tracking cần giữ khả năng đo; session ID cần được loại khỏi URL công khai bằng phương án an toàn. Mỗi đề xuất phải nêu điều kiện và cách xác minh.

## 15. Tự kiểm tra kiến thức

1. Vì sao phân trang tạo nhiều URL và crawler cần khám phá các trang sau như thế nào?
2. Vì sao canonical của mọi trang phân trang về trang đầu có thể gây vấn đề?
3. Infinite scroll cần cơ chế nào để các phần nội dung có thể được truy cập?
4. Faceted navigation có thể tạo ra vấn đề gì khi số tổ hợp bộ lọc tăng nhanh?
5. Tiêu chí nào giúp quyết định một trang lọc có nên được lập chỉ mục?
6. Trang tìm kiếm nội bộ khác landing page chủ đề được biên tập như thế nào?
7. Vì sao robots.txt không thay thế được `noindex` và không phải cơ chế bảo mật?
8. Tham số tracking cần được xử lý thế nào để không làm mất dữ liệu chiến dịch?
9. Session ID trong URL gây ra những rủi ro SEO, vận hành và bảo mật nào?
10. Làm thế nào kiểm tra thay đổi URL mà vẫn bảo đảm người dùng duyệt và mua hàng bình thường?

Người học đạt yêu cầu khi có thể xây chính sách URL theo từng loại, giải thích lý do chọn cơ chế xử lý và thiết kế phép kiểm tra có thể lặp lại.

## 16. Nguyên tắc áp dụng vào kiến trúc website

Hãy bắt đầu từ chức năng người dùng cần, sau đó xác định URL có cần đại diện cho một trang riêng hay chỉ là trạng thái giao diện. Phân trang cần đường dẫn ổn định đến từng phần nội dung; bộ lọc cần một tập landing page được chọn lọc; tìm kiếm nội bộ cần phục vụ người dùng mà không tạo chỉ mục không kiểm soát; tham số tracking cần giữ dữ liệu đo lường nhưng không làm phân tán URL chuẩn; session ID cần được quản lý ngoài URL công khai.

Trước khi áp dụng canonical, noindex, robots hoặc chuyển hướng, hãy xác định nội dung tương đương đến mức nào và crawler cần truy cập URL để làm gì. Kiểm tra URL trực tiếp, phản hồi máy chủ, chỉ thị, liên kết và log sau khi thay đổi. Theo dõi cả khả năng lập chỉ mục của trang quan trọng lẫn trải nghiệm lọc, tìm kiếm, phân trang và chuyển đổi.

Kiến trúc URL tốt giúp người dùng tìm đúng nội dung, giúp crawler khám phá những trang cần thiết và giúp website kiểm soát được các biến thể phát sinh từ ứng dụng. Đây là nền tảng để SEO duy trì cấu trúc rõ ràng khi website mở rộng danh mục, nội dung và tính năng.
