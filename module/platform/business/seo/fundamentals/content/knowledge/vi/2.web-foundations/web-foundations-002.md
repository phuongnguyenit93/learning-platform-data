# Đọc các thành phần của URL và phân biệt đường dẫn, tham số và phân mảnh

URL là địa chỉ giúp trình duyệt và các hệ thống web xác định tài nguyên cần truy cập. Trong SEO, URL xuất hiện ở hầu hết công việc hằng ngày: kiểm tra trang đích, xây dựng liên kết nội bộ, gửi sitemap, xử lý chuyển hướng, phát hiện trang trùng lặp và phân tích dữ liệu tìm kiếm. Đọc đúng cấu trúc URL giúp người làm SEO biết phần nào xác định máy chủ, phần nào xác định tài nguyên, phần nào truyền dữ liệu bổ sung và phần nào chỉ định một vị trí trong tài liệu.

Một URL có thể chứa giao thức, tên máy chủ, cổng, đường dẫn, chuỗi truy vấn và phân mảnh. Ba thành phần dễ bị nhầm lẫn nhất là **đường dẫn (path)**, **tham số truy vấn (query parameters)** và **phân mảnh (fragment)**. Chúng có cú pháp và vai trò khác nhau; việc thay đổi từng thành phần có thể tạo ra hành vi khác nhau đối với máy chủ, trình duyệt, công cụ phân tích và công cụ tìm kiếm.

## 1. URL là gì?

URL (Uniform Resource Locator) là một dạng định danh tài nguyên, thường được dùng làm địa chỉ để truy cập tài nguyên trên web. Ví dụ:

```text
https://shop.example.vn:8443/danh-muc/giay-chay?mau=den&size=42#bang-size
```

Địa chỉ trên có thể được đọc theo cấu trúc tổng quát:

```text
scheme://[userinfo@]host[:port]/path?query#fragment
```

Trong đó:

- `scheme`: giao thức hoặc cơ chế truy cập, ví dụ `https` hay `http`.
- `userinfo`: thông tin người dùng nếu cú pháp và hệ thống có sử dụng; thành phần này hiếm gặp trong URL website thông thường và không nên nhúng mật khẩu vào URL.
- `host`: máy chủ được truy cập, thường là tên miền hoặc địa chỉ IP.
- `port`: cổng kết nối được chỉ định rõ nếu khác hoặc cần xác định cụ thể.
- `path`: đường dẫn đến tài nguyên trên máy chủ.
- `query`: chuỗi truy vấn chứa dữ liệu bổ sung, thường bắt đầu bằng dấu `?`.
- `fragment`: phân mảnh xác định một vị trí hoặc phần trong tài nguyên, thường bắt đầu bằng dấu `#`.

Không phải URL nào cũng có đầy đủ mọi thành phần. Chẳng hạn, URL có thể không ghi cổng vì trình duyệt dùng cổng mặc định của giao thức; URL cũng có thể không có query hoặc fragment.

### Phân tích một URL hoàn chỉnh

Với URL ví dụ:

```text
https://shop.example.vn:8443/danh-muc/giay-chay?mau=den&size=42#bang-size
```

| Thành phần | Giá trị | Ý nghĩa |
|---|---|---|
| Scheme | `https` | Kết nối sử dụng HTTPS |
| Host | `shop.example.vn` | Máy chủ có tên miền này |
| Port | `8443` | Cổng được chỉ định rõ |
| Path | `/danh-muc/giay-chay` | Đường dẫn đến tài nguyên hoặc tuyến xử lý trên máy chủ |
| Query | `mau=den&size=42` | Hai cặp tham số: `mau=den` và `size=42` |
| Fragment | `bang-size` | Định vị phần có mã định danh tương ứng trong tài liệu hoặc ứng dụng |

Phần `https://shop.example.vn:8443` được gọi là authority trong cú pháp URL. Origin (nguồn gốc) của URL web thường được xác định bởi bộ ba scheme, host và port. Vì vậy, hai URL có cùng đường dẫn nhưng khác giao thức, tên miền hoặc cổng có thể thuộc hai origin khác nhau.

## 2. Phân biệt đường dẫn (Path)

Path là phần nằm sau host và port, bắt đầu từ dấu `/` đầu tiên nếu có, kết thúc trước dấu `?` mở đầu query hoặc dấu `#` mở đầu fragment. Path thường biểu diễn vị trí tài nguyên hoặc tuyến xử lý trên website.

Ví dụ:

```text
https://www.example.vn/blog/seo/cau-truc-url
```

Path của URL này là:

```text
/blog/seo/cau-truc-url
```

Có thể chia path thành các đoạn (path segments) ngăn cách bởi dấu `/`:

| Đoạn | Vai trò minh họa |
|---|---|
| `blog` | Nhóm nội dung |
| `seo` | Chủ đề hoặc chuyên mục |
| `cau-truc-url` | Tài nguyên cụ thể |

Đây là cách tổ chức thường gặp, không phải quy tắc bắt buộc. Máy chủ có thể ánh xạ một path đến tệp tĩnh, một bản ghi trong cơ sở dữ liệu, một trang được tạo động hoặc một tuyến của ứng dụng. Không thể chỉ nhìn path để biết chính xác hệ thống lưu trữ tài nguyên như thế nào.

### Path tuyệt đối và path tương đối

Trong liên kết HTML, giá trị `href` có thể là URL tuyệt đối hoặc URL tương đối.

- **URL tuyệt đối:** chứa scheme và host, ví dụ `https://www.example.vn/blog/seo`.
- **Path tuyệt đối theo gốc website (root-relative):** bắt đầu bằng `/`, ví dụ `/blog/seo`. Trình duyệt lấy scheme và host của trang hiện tại để tạo URL đích.
- **Path tương đối:** không bắt đầu bằng `/`, ví dụ `blog/seo`. Trình duyệt phân giải đường dẫn dựa trên URL cơ sở của tài liệu hiện tại.
- **Path đi lên thư mục:** dùng `..`, ví dụ `../seo`. Trình duyệt giải quyết nó dựa trên vị trí hiện tại.

Giả sử trang hiện tại là `https://www.example.vn/tin-tuc/seo/`:

| Giá trị liên kết | URL đích sau khi phân giải |
|---|---|
| `https://www.example.vn/san-pham` | `https://www.example.vn/san-pham` |
| `/san-pham` | `https://www.example.vn/san-pham` |
| `huong-dan` | `https://www.example.vn/tin-tuc/seo/huong-dan` |
| `../marketing` | `https://www.example.vn/tin-tuc/marketing` |

Khi kiểm tra liên kết nội bộ, cần phân giải URL tương đối theo URL cơ sở thực tế. Một chuỗi trông giống đường dẫn không nhất thiết là URL đích cuối cùng nếu tài liệu có thẻ `base` hoặc nếu ứng dụng thay đổi cách điều hướng.

### Đặc điểm quan trọng của path

- **Dấu gạch chéo phân tách đoạn:** `/danh-muc/giay-chay` có các đoạn `danh-muc` và `giay-chay`.
- **Chữ hoa và chữ thường:** theo quy tắc URI, path có thể phân biệt chữ hoa và chữ thường. Một số máy chủ xử lý chúng giống nhau, nhưng không nên giả định mọi nền tảng đều như vậy. `/San-Pham` và `/san-pham` có thể là hai URL khác nhau.
- **Dấu gạch chéo cuối:** `/blog/seo` và `/blog/seo/` có thể được máy chủ xử lý như cùng một tài nguyên hoặc hai tài nguyên khác nhau. Website cần chọn quy ước nhất quán và chuyển hướng các biến thể không mong muốn nếu phù hợp.
- **Mã hóa ký tự:** dấu cách, ký tự ngoài ASCII và các ký tự dành riêng có thể được biểu diễn bằng percent-encoding, ví dụ dấu cách thành `%20` trong nhiều ngữ cảnh. Không nên tự thay thế hoặc giải mã chuỗi URL một cách tùy tiện.
- **Tên path không quyết định nội dung:** slug như `/giay-chay-bo` giúp con người hiểu chủ đề, nhưng nội dung thực tế do ứng dụng và máy chủ trả về quyết định.

### Path có ý nghĩa gì với SEO?

Path dễ đọc và mô tả đúng nội dung giúp người dùng hiểu trang trước khi nhấp, hỗ trợ quản trị website và tạo cấu trúc liên kết rõ ràng. Một số thực hành hữu ích:

1. Dùng từ ngữ ngắn gọn, mô tả đúng chủ đề và nhất quán với ngôn ngữ của thị trường.
2. Dùng dấu gạch nối `-` để phân tách từ trong slug; tránh chuỗi ký tự khó hiểu hoặc nhồi từ khóa.
3. Xây dựng quy ước thống nhất về chữ thường, dấu gạch chéo cuối và cấu trúc thư mục.
4. Tránh thay đổi path chỉ vì muốn thêm từ khóa nếu URL hiện tại đang hoạt động tốt và có liên kết, lượt truy cập hoặc lịch sử lập chỉ mục.
5. Khi thay đổi URL, lập bản đồ URL cũ sang URL mới và cấu hình chuyển hướng vĩnh viễn phù hợp để người dùng và công cụ tìm kiếm được đưa đến tài nguyên thay thế.

Không có độ dài path hay số cấp thư mục tối ưu áp dụng cho mọi website. Cấu trúc cần phù hợp với cách tổ chức nội dung, khả năng điều hướng và cách vận hành website.

## 3. Phân biệt tham số truy vấn (Query Parameters)

Query là phần nằm sau dấu `?` và trước dấu `#` nếu URL có fragment. Query thường truyền dữ liệu để máy chủ hoặc ứng dụng lựa chọn, lọc, sắp xếp hay hiển thị nội dung.

Ví dụ:

```text
https://shop.example.vn/giay-chay?mau=den&size=42&sort=price_asc
```

Query của URL trên là:

```text
mau=den&size=42&sort=price_asc
```

Các tham số gồm:

| Tên tham số (key) | Giá trị (value) | Cách ứng dụng có thể sử dụng |
|---|---|---|
| `mau` | `den` | Lọc sản phẩm màu đen |
| `size` | `42` | Lọc kích cỡ 42 |
| `sort` | `price_asc` | Sắp xếp giá tăng dần |

### Cú pháp query thường gặp

- Dấu `?` đầu tiên phân tách path với query; dấu `?` xuất hiện tiếp theo có thể là dữ liệu trong query tùy cách mã hóa và xử lý của ứng dụng.
- Dấu `&` thường phân tách các cặp tham số.
- Dấu `=` thường phân tách tên tham số và giá trị.
- Tham số có thể không có giá trị, có giá trị rỗng hoặc xuất hiện nhiều lần tùy cách ứng dụng thiết kế.
- Giá trị có thể được mã hóa bằng percent-encoding. Trong cách mã hóa form URL phổ biến, dấu `+` thường biểu diễn dấu cách; khi phân tích URL tổng quát, cần chú ý ngữ cảnh và không tự coi mọi dấu `+` đều là dấu cách.

Ví dụ một số biến thể:

```text
/tim-kiem?q=giay+chay
/san-pham?mau=den
/san-pham?tag=chay&tag=outdoor
/san-pham?utm_source=email&utm_campaign=ra-mat
```

Ở ví dụ có hai tham số `tag`, ứng dụng có thể xử lý chúng như một danh sách nhiều giá trị. Nếu chỉ đọc giá trị đầu tiên, công cụ hoặc đoạn mã phân tích có thể bỏ sót thông tin. Khi xử lý tham số lặp, cần hiểu quy ước của ứng dụng.

### Những nhóm tham số phổ biến

| Nhóm | Ví dụ | Mục đích |
|---|---|---|
| Tìm kiếm | `?q=giay+chay` | Truyền từ khóa người dùng tìm |
| Lọc (filter) | `?mau=den&size=42` | Lọc danh sách theo thuộc tính |
| Sắp xếp (sort) | `?sort=price_asc` | Thay đổi thứ tự hiển thị |
| Phân trang (pagination) | `?page=2` | Chọn trang trong danh sách kết quả |
| Ngôn ngữ hoặc thị trường | `?lang=vi` hoặc `?currency=VND` | Chọn biến thể nội dung hoặc cách trình bày |
| Theo dõi chiến dịch | `?utm_source=newsletter&utm_medium=email` | Ghi nhận nguồn và chiến dịch tiếp thị |
| Trạng thái ứng dụng | `?view=grid` | Lưu tùy chọn giao diện hoặc trạng thái hiển thị |

Tên tham số không tự xác định chức năng. Chẳng hạn, `page=2` có thể là phân trang trên website này nhưng là một biến khác trong ứng dụng khác. Cần kiểm tra hành vi thực tế của trang và tài liệu triển khai.

### Query có làm thay đổi nội dung không?

Có tham số làm thay đổi nội dung chính, ví dụ chọn kích cỡ, màu sắc, ngôn ngữ hoặc trang thứ hai của danh sách. Có tham số chỉ phục vụ đo lường, ví dụ `utm_source`. Cũng có tham số chỉ thay đổi cách trình bày hoặc không tạo ra khác biệt đáng kể về nội dung.

Điều này quan trọng vì mỗi tổ hợp tham số có thể tạo một URL riêng. Ví dụ, danh mục có 5 màu, 8 kích cỡ, 4 mức giá và 3 cách sắp xếp có thể sinh ra rất nhiều tổ hợp URL. Nếu mọi tổ hợp đều được thu thập và xem như trang độc lập, website có thể tạo ra lượng URL lớn, trùng lặp hoặc ít giá trị tìm kiếm.

## 4. Phân biệt phân mảnh (Fragment)

Fragment là phần nằm sau dấu `#` trong URL. Nó thường dùng để chỉ một vị trí trong tài liệu, chẳng hạn tiêu đề có `id`, một phần nội dung hoặc một trạng thái điều hướng của ứng dụng phía trình duyệt.

Ví dụ:

```text
https://www.example.vn/huong-dan-seo#nghien-cuu-tu-khoa
```

Trong URL này:

- Path là `/huong-dan-seo`.
- Query không tồn tại.
- Fragment là `nghien-cuu-tu-khoa`.

Trang HTML có thể chứa phần tử:

```html
<h2 id="nghien-cuu-tu-khoa">Nghiên cứu từ khóa</h2>
```

Khi người dùng mở liên kết có fragment tương ứng, trình duyệt có thể cuộn đến phần tử đó. Fragment cũng có thể được ứng dụng JavaScript sử dụng để điều khiển trạng thái giao diện.

### Fragment có được gửi đến máy chủ không?

Trong điều hướng HTTP thông thường, fragment được xử lý ở phía trình duyệt và không được gửi trong HTTP request đến máy chủ. Khi truy cập URL:

```text
https://www.example.vn/huong-dan-seo?lang=vi#nghien-cuu-tu-khoa
```

Máy chủ nhận yêu cầu cho path và query; phần fragment `nghien-cuu-tu-khoa` không nằm trong request target thông thường. Trình duyệt sử dụng fragment sau khi nhận tài liệu để định vị nội dung hoặc xử lý trạng thái phía client.

Do đó, chỉ thêm một fragment như `#phan-2` thường không tạo một tài nguyên HTML độc lập trên máy chủ. Hai URL có cùng scheme, host, path và query nhưng khác fragment thường vẫn yêu cầu cùng một tài liệu.

### Ngoại lệ cần hiểu: ứng dụng dùng hash routing

Một số ứng dụng một trang (Single-Page Application – SPA) từng dùng fragment để biểu diễn tuyến giao diện, ví dụ:

```text
https://app.example.vn/#/don-hang/123
```

Trong trường hợp này, JavaScript đọc fragment `#/don-hang/123` và hiển thị màn hình đơn hàng mà không yêu cầu máy chủ trả về một tài liệu HTML khác cho từng tuyến. Máy chủ vẫn nhận yêu cầu tài liệu gốc ở path `/`.

Hash routing khác với fragment dùng để cuộn đến một tiêu đề trong tài liệu. Cả hai đều nằm sau dấu `#`, nhưng ứng dụng xử lý chúng với mục đích khác nhau. Với website cần khả năng khám phá và lập chỉ mục ổn định, các tuyến có URL thực, hỗ trợ tải trực tiếp và điều hướng bằng History API thường dễ quản lý hơn. Dù dùng cách nào, cần bảo đảm nội dung quan trọng có thể được công cụ tìm kiếm truy cập và hiểu được.

## 5. Đặt ba thành phần cạnh nhau để tránh nhầm lẫn

Hãy xét URL:

```text
https://shop.example.vn/giay-chay?mau=den&size=42#huong-dan-chon-size
```

| Thành phần | Bắt đầu tại | Kết thúc tại | Chức năng điển hình |
|---|---|---|---|
| Path | Dấu `/` sau host hoặc port | Trước `?` hoặc `#` | Xác định tài nguyên hoặc tuyến xử lý |
| Query | Dấu `?` | Trước `#` hoặc hết URL | Truyền tham số cho máy chủ hoặc ứng dụng |
| Fragment | Dấu `#` | Hết URL | Định vị phần nội dung hoặc trạng thái phía client |

Có thể ghi nhớ qua ba câu hỏi:

- **Path:** Tôi đang truy cập trang hoặc tuyến nào?
- **Query:** Tôi đang truyền thêm điều kiện hoặc dữ liệu nào?
- **Fragment:** Tôi muốn đến phần nào trong tài liệu hoặc trạng thái nào của ứng dụng?

Thứ tự trong URL là path, rồi đến query, rồi đến fragment. Một URL có thể chỉ có path, có path và query, có path và fragment, hoặc có cả ba. Fragment luôn đứng cuối; nếu cần cả query và fragment, query phải xuất hiện trước dấu `#`.

## 6. URL và khả năng thu thập dữ liệu, lập chỉ mục

Đối với SEO, một URL là địa chỉ mà công cụ tìm kiếm có thể khám phá thông qua liên kết, sitemap hoặc các nguồn khác. Công cụ tìm kiếm có thể thu thập URL, xử lý nội dung, đánh giá các phiên bản trùng lặp và lựa chọn URL phù hợp để lập chỉ mục. Hiểu path, query và fragment giúp người làm SEO kiểm soát số lượng URL, tránh tạo biến thể không cần thiết và bảo đảm trang quan trọng có thể được tìm thấy.

### Path và cấu trúc website

Path thường thể hiện cấu trúc thông tin của website. Ví dụ:

```text
/blog/seo/nghien-cuu-tu-khoa
/blog/seo/cau-truc-url
/san-pham/giay-chay-bo
```

Cấu trúc nhất quán giúp đội ngũ quản trị nhận diện loại trang và xây dựng liên kết nội bộ. Tuy nhiên, công cụ tìm kiếm không suy ra toàn bộ cấu trúc website chỉ từ tên thư mục; liên kết nội bộ, sitemap, breadcrumb, điều hướng và nội dung trang cũng cung cấp tín hiệu quan trọng.

### Query và nguy cơ tạo URL trùng lặp hoặc quá nhiều biến thể

Một trang danh mục có thể được truy cập bằng nhiều URL:

```text
/giay-chay
/giay-chay?sort=price_asc
/giay-chay?utm_source=email
/giay-chay?mau=den
/giay-chay?mau=den&size=42
```

Các URL này có thể có vai trò khác nhau:

- URL có UTM thường chỉ thêm thông tin đo lường; nội dung trang có thể tương đương với URL không có UTM.
- URL có `sort` có thể chỉ thay đổi thứ tự sản phẩm, không tạo giá trị tìm kiếm riêng.
- URL có `mau` hoặc `size` có thể tạo trang lọc hữu ích nếu có nhu cầu tìm kiếm và nội dung phù hợp; cũng có thể chỉ là tổ hợp bộ lọc ít giá trị.

Không nên áp dụng một quy tắc duy nhất cho mọi query. Cần phân loại theo tác động đến nội dung, nhu cầu tìm kiếm, khả năng chuyển đổi và cách hệ thống xử lý.

Các hướng xử lý thường gặp gồm:

1. **Giữ một URL chuẩn cho nội dung tương đương:** nếu URL chỉ khác tham số theo dõi hoặc cách sắp xếp nhưng nội dung chính tương đương, có thể dùng canonical trỏ về URL ưu tiên.
2. **Chỉ cho phép khám phá những trang lọc có giá trị:** thiết kế liên kết nội bộ và quy tắc điều hướng để công cụ tìm kiếm không phải đi qua vô số tổ hợp lọc không hữu ích.
3. **Dùng URL riêng cho landing page có mục tiêu tìm kiếm rõ ràng:** nếu một bộ lọc đại diện cho nhu cầu thực, có nội dung và trải nghiệm đủ tốt, có thể cân nhắc tạo trang đích ổn định với path riêng.
4. **Giữ tham số theo dõi phục vụ phân tích:** dùng UTM nhất quán ở các liên kết chiến dịch bên ngoài và bảo đảm hệ thống đo lường nhận diện đúng nguồn. Không cần tạo nội dung khác nhau chỉ vì UTM thay đổi.
5. **Kiểm tra sitemap và liên kết nội bộ:** ưu tiên đưa URL chuẩn, có thể lập chỉ mục vào sitemap và dùng trong liên kết nội bộ.

Canonical là tín hiệu gợi ý phiên bản URL ưu tiên cho các trang trùng lặp hoặc rất tương tự; công cụ tìm kiếm có thể chọn URL khác nếu các tín hiệu không nhất quán. Canonical không phải công cụ chặn thu thập dữ liệu và không bảo đảm URL khai báo sẽ được chọn.

### Fragment và khả năng lập chỉ mục

Fragment thông thường không được gửi đến máy chủ và không tạo một tài nguyên HTML độc lập. Vì vậy, việc thêm các fragment khác nhau vào cùng một URL không phải cách tạo nhiều trang SEO riêng biệt. Nếu một ứng dụng sử dụng fragment để điều khiển nội dung quan trọng, cần kiểm tra cách công cụ tìm kiếm xử lý ứng dụng và bảo đảm nội dung có thể được truy cập, kết xuất và khám phá qua các liên kết phù hợp.

### Phân biệt các biện pháp kỹ thuật

Một số lỗi vận hành xuất phát từ việc dùng nhầm công cụ:

| Biện pháp | Tác dụng chính | Lưu ý |
|---|---|---|
| Chuyển hướng 301 hoặc chuyển hướng vĩnh viễn phù hợp | Đưa người dùng và bot từ URL cũ sang URL mới | Dùng khi tài nguyên đã chuyển địa chỉ; ánh xạ đến trang thay thế tương đương |
| `rel="canonical"` | Gợi ý URL chuẩn trong nhóm trang trùng lặp hoặc tương tự | Là tín hiệu, không phải lệnh bảo đảm lựa chọn của công cụ tìm kiếm |
| `robots.txt` | Quản lý quyền thu thập dữ liệu theo đường dẫn | Chặn crawl không đồng nghĩa URL chắc chắn bị loại khỏi chỉ mục |
| `noindex` | Yêu cầu công cụ tìm kiếm không lập chỉ mục trang khi bot có thể truy cập và đọc chỉ thị | Nếu chặn crawl bằng robots.txt, bot có thể không đọc được `noindex` |
| Sitemap XML | Khai báo các URL quan trọng mà website muốn công cụ tìm kiếm khám phá | Nên chứa URL chuẩn, có thể truy cập và phù hợp để lập chỉ mục |

Không nên chặn một nhóm URL bằng `robots.txt` chỉ vì muốn công cụ tìm kiếm nhìn thấy canonical hoặc `noindex` trên những trang đó. Bot cần có khả năng truy cập để đọc các chỉ thị trong HTML hoặc header HTTP. Chọn biện pháp theo mục tiêu: chuyển địa chỉ, hợp nhất tín hiệu, quản lý crawl hay yêu cầu loại khỏi chỉ mục.

## 7. Thực hành đọc URL bằng ví dụ

### Ví dụ 1: Trang sản phẩm có bộ lọc

```text
https://shop.example.vn/ao-thun?mau=xanh&size=M
```

- Scheme: `https`.
- Host: `shop.example.vn`.
- Path: `/ao-thun`.
- Query: `mau=xanh&size=M`.
- Fragment: không có.
- Ý nghĩa có thể có: trang danh mục áo thun được lọc theo màu xanh và kích cỡ M.

Khi phân tích SEO, cần kiểm tra trang lọc có nội dung khác biệt hữu ích hay chỉ là biến thể của danh mục. Nếu có rất nhiều tổ hợp, cần xác định tổ hợp nào đáng để công cụ tìm kiếm khám phá.

### Ví dụ 2: Bài viết được truy cập từ email

```text
https://www.example.vn/huong-dan-seo?utm_source=newsletter&utm_medium=email&utm_campaign=seo-co-ban#kiem-tra-url
```

- Path: `/huong-dan-seo`.
- Query: ba tham số UTM dùng để ghi nhận nguồn, phương tiện và chiến dịch.
- Fragment: `kiem-tra-url`, định vị phần nội dung tương ứng.

Các tham số UTM phục vụ đo lường chiến dịch; fragment phục vụ điều hướng trong tài liệu. Cả hai đều không phải đoạn path. Nếu URL được chia sẻ lại hoặc lập chỉ mục, cần bảo đảm phiên bản chuẩn của bài viết được xác định nhất quán.

### Ví dụ 3: Trang thứ hai của danh sách

```text
https://www.example.vn/tin-tuc?page=2
```

- Path: `/tin-tuc`.
- Query: `page=2`.
- Fragment: không có.

Tham số phân trang có thể đại diện cho một tập bài viết khác. Cần bảo đảm người dùng và bot có thể khám phá các trang cần thiết bằng liên kết HTML thông thường, mỗi trang có nội dung và điều hướng rõ ràng. Không nên mặc định mọi trang phân trang đều trùng lặp với trang đầu.

### Ví dụ 4: Ứng dụng điều hướng bằng fragment

```text
https://app.example.vn/#/bao-cao/doanh-thu?thang=12
```

Trong URL này, phần sau `#` là fragment theo cú pháp URL. Ứng dụng có thể tự diễn giải chuỗi `#/bao-cao/doanh-thu?thang=12` như một tuyến và tham số nội bộ. Máy chủ HTTP thông thường không nhận path `/bao-cao/doanh-thu` từ fragment; nó nhận tài liệu gốc tại `/`. Đây là lý do cần phân biệt cú pháp URL bên ngoài với quy ước định tuyến bên trong ứng dụng.

## 8. Dùng công cụ để phân tích URL chính xác

Không nên tách URL bằng cách đếm vị trí ký tự hoặc dùng một biểu thức đơn giản cho mọi trường hợp. URL có thể chứa ký tự đã mã hóa, IPv6, cổng, tham số lặp hoặc giá trị có dấu phân cách được mã hóa. Nên dùng bộ phân tích URL có sẵn trong ngôn ngữ hoặc nền tảng.

### JavaScript: URL và URLSearchParams

Trong trình duyệt hoặc môi trường JavaScript có hỗ trợ API `URL`, có thể phân tích như sau:

```javascript
const address = new URL(
  "https://shop.example.vn/giay-chay?mau=den&size=42#thong-so"
);

console.log(address.protocol);  // "https:"
console.log(address.hostname);  // "shop.example.vn"
console.log(address.port);      // "" (không ghi cổng riêng)
console.log(address.pathname);  // "/giay-chay"
console.log(address.search);    // "?mau=den&size=42"
console.log(address.searchParams.get("mau")); // "den"
console.log(address.searchParams.get("size")); // "42"
console.log(address.hash);      // "#thong-so"
console.log(address.origin);    // "https://shop.example.vn"
```

Một số thao tác với tham số:

```javascript
const params = new URLSearchParams("tag=seo&tag=content&page=2");

console.log(params.get("tag"));    // "seo" - giá trị đầu tiên
console.log(params.getAll("tag")); // ["seo", "content"]
console.log(params.get("page"));   // "2"

params.set("page", "3");
params.delete("tag");
```

Khi xây dựng URL mới, nên dùng `URL` và `URLSearchParams` để xử lý mã hóa và phân tách tham số, thay vì nối chuỗi tùy tiện. Cần kiểm tra kết quả sau khi cập nhật vì thao tác trên query có thể thay đổi cách mã hóa hoặc thứ tự tham số.

### Kiểm tra bằng trình duyệt và công cụ SEO

Khi kiểm tra một URL thực tế, có thể thực hiện:

1. Dán URL vào thanh địa chỉ và quan sát URL cuối cùng sau khi chuyển hướng.
2. Mở Developer Tools, xem Network để kiểm tra request URL, mã trạng thái HTTP và chuỗi chuyển hướng.
3. Kiểm tra nội dung HTML trả về, thẻ canonical, robots meta và các liên kết đến phiên bản URL khác.
4. Dùng công cụ kiểm tra URL của công cụ tìm kiếm để xem trạng thái thu thập và lập chỉ mục của URL cụ thể.
5. Đối chiếu URL được dùng trong sitemap, liên kết nội bộ và dữ liệu phân tích.

Khi ghi nhận lỗi, hãy lưu cả URL đầu vào, URL sau chuyển hướng, mã trạng thái và thời điểm kiểm tra. Chỉ ghi một URL cuối cùng đôi khi không đủ để xác định vấn đề phát sinh ở bước nào.

## 9. Quy ước quản lý URL cho website

Một website lớn nên có quy ước rõ ràng để hạn chế URL không nhất quán. Có thể xây dựng quy trình như sau:

1. **Quy định cấu trúc path:** thống nhất slug, chữ thường, dấu phân tách từ, thư mục và dấu gạch chéo cuối.
2. **Lập danh mục tham số:** ghi lại tên tham số, mục đích, giá trị hợp lệ, tác động đến nội dung và cách xử lý SEO.
3. **Phân loại query:** tách tham số nội dung (lọc, phân trang, ngôn ngữ) khỏi tham số theo dõi (UTM, click ID) và tham số giao diện.
4. **Xác định URL chuẩn:** chọn phiên bản URL ưu tiên cho trang chính, biến thể lọc và các trang tương đương; giữ canonical nhất quán với liên kết nội bộ và sitemap.
5. **Kiểm soát điều hướng:** dùng liên kết có thể thu thập dữ liệu cho các trang quan trọng; tránh để bot đi qua vô số tổ hợp bộ lọc không cần thiết.
6. **Quản lý thay đổi:** trước khi đổi path hoặc quy tắc query, kiểm tra tác động đến liên kết ngoài, traffic, chuyển đổi và lập chỉ mục; chuẩn bị chuyển hướng tương ứng.
7. **Theo dõi sau triển khai:** kiểm tra lỗi 404, chuỗi chuyển hướng, URL trùng lặp, canonical được chọn, khả năng crawl và hiệu suất tìm kiếm.

Với website đa ngôn ngữ hoặc đa thị trường, cần xác định rõ cách biểu diễn ngôn ngữ và quốc gia, ví dụ bằng thư mục path (`/vi/`, `/en/`), subdomain hoặc domain riêng. Tham số `?lang=vi` cũng có thể được dùng, nhưng phải bảo đảm công cụ tìm kiếm và người dùng có thể truy cập ổn định từng phiên bản. Cách chọn cấu trúc phụ thuộc kiến trúc website và chiến lược thị trường; không có một mô hình duy nhất phù hợp cho mọi doanh nghiệp.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Path là toàn bộ phần sau tên miền | Path kết thúc trước query hoặc fragment; query và fragment là thành phần riêng. |
| `?page=2` là một đoạn path | Đây là query parameter vì bắt đầu sau dấu `?`. |
| `#phan-2` được gửi lên máy chủ | Fragment thông thường được trình duyệt xử lý và không nằm trong HTTP request thông thường. |
| Mọi tham số query đều tạo trang mới có giá trị SEO | Tham số có thể chỉ dùng cho theo dõi, sắp xếp hoặc giao diện; phải đánh giá tác động nội dung và nhu cầu tìm kiếm. |
| Chỉ cần chặn query trong robots.txt là URL biến mất khỏi chỉ mục | Chặn crawl không bảo đảm loại URL khỏi chỉ mục và có thể ngăn bot đọc canonical hoặc `noindex`. |
| Canonical là lệnh chuyển hướng | Canonical là tín hiệu về URL ưu tiên; người dùng vẫn có thể truy cập URL nguồn. |
| URL có fragment khác nhau luôn là những trang độc lập | Với tài liệu web thông thường, fragment thường chỉ vị trí trong cùng tài liệu; hash routing là trường hợp ứng dụng đặc biệt. |
| URL tương đối luôn tính từ thư mục gốc website | URL tương đối thường được phân giải theo URL cơ sở của tài liệu, trừ trường hợp có cấu hình base hoặc quy tắc ứng dụng khác. |

## 11. Bài tập tự kiểm tra

Với URL sau:

```text
https://www.example.vn/vi/danh-muc/giay?mau=trang&size=39&utm_source=email#huong-dan-bao-quan
```

Hãy xác định:

1. Scheme, host và origin là gì?
2. Path gồm những đoạn nào?
3. Có bao nhiêu tham số query và mỗi tham số có giá trị gì?
4. Fragment là gì và có được gửi trong HTTP request thông thường không?
5. Tham số nào có thể phục vụ lọc sản phẩm, tham số nào phục vụ đo lường chiến dịch?
6. Nếu bỏ `utm_source=email`, nội dung trang có nhất thiết thay đổi không? Cần kiểm tra điều gì để chọn URL chuẩn?

**Gợi ý đối chiếu:** scheme là `https`; host là `www.example.vn`; origin là `https://www.example.vn`; path là `/vi/danh-muc/giay`; query gồm `mau=trang`, `size=39` và `utm_source=email`; fragment là `huong-dan-bao-quan`. Hai tham số đầu có thể dùng để lọc sản phẩm; UTM thường dùng để đo lường nguồn chiến dịch. Fragment được xử lý phía trình duyệt trong điều hướng HTTP thông thường. Việc chọn canonical cần dựa trên nội dung thực tế của trang lọc và quy ước URL của website.

Đọc đúng cấu trúc URL giúp người làm SEO phân biệt địa chỉ tài nguyên với dữ liệu bổ sung và vị trí trong tài liệu. Từ đó có thể tổ chức path rõ ràng, kiểm soát tham số, tránh tạo biến thể URL không cần thiết, triển khai canonical và chuyển hướng đúng mục đích, đồng thời bảo đảm các trang quan trọng có thể được thu thập dữ liệu và lập chỉ mục.
