# Đồng bộ dữ liệu có cấu trúc với nội dung người dùng nhìn thấy

Structured data có giá trị khi mô tả đúng những gì website thực sự cung cấp. Nếu trang sản phẩm hiển thị giá 6.200.000 VND nhưng JSON-LD khai báo 5.900.000 VND, nếu trang nói sản phẩm đã hết hàng nhưng schema vẫn ghi `InStock`, hoặc nếu bài viết không có tác giả như markup mô tả, website đang gửi hai phiên bản thông tin khác nhau. Sự lệch nhau này gây khó khăn cho người dùng, làm giảm độ tin cậy của dữ liệu và có thể khiến trang không đáp ứng chính sách structured data của công cụ tìm kiếm.

Đồng bộ không chỉ là sao chép nguyên văn một đoạn chữ vào JSON-LD. Website cần xác định đâu là nguồn dữ liệu chuẩn, nội dung nào người dùng có thể tiếp cận, cách xử lý trạng thái động và cách tạo markup từ cùng dữ liệu dùng để hiển thị trang. Giá, tồn kho, ngày xuất bản, tác giả, đánh giá, địa chỉ, giờ hoạt động và breadcrumb đều cần có quy tắc nhất quán.

Google yêu cầu structured data phản ánh nội dung có liên quan và có thể truy cập đối với người dùng; không được đánh dấu thông tin gây hiểu nhầm hoặc nội dung không hiện diện trên trang theo cách người dùng có thể tiếp cận. Nội dung trong tab hoặc accordion có thể vẫn là nội dung của trang nếu người dùng có thể mở và đọc. Ngược lại, nội dung chỉ được thêm vào markup cho crawler, bị ẩn hoàn toàn khỏi người dùng hoặc không đúng với trạng thái trang là dấu hiệu triển khai sai. Cần kiểm tra hướng dẫn hiện hành của từng loại rich result vì yêu cầu có thể khác nhau.

Trong SEO, việc đồng bộ structured data là một phần của quản trị nội dung, dữ liệu sản phẩm và quy trình xuất bản. Markup chính xác giúp máy hiểu trang rõ hơn và có thể hỗ trợ điều kiện tham gia một số trải nghiệm tìm kiếm. Nó không bảo đảm lập chỉ mục, rich result hoặc thứ hạng; chất lượng nội dung, khả năng crawl, chính sách và quyết định hiển thị của công cụ tìm kiếm vẫn có vai trò riêng.

Sau bài học, người học có thể:

- Giải thích nguyên tắc nhất quán giữa structured data và nội dung người dùng truy cập.
- Phân biệt nội dung hiển thị, nội dung có thể mở rộng và nội dung bị ẩn không phù hợp.
- Xác định nguồn dữ liệu chuẩn cho từng property.
- Đồng bộ tên, mô tả, giá, tồn kho, tác giả, ngày, đánh giá, địa chỉ và breadcrumb.
- Xử lý dữ liệu thay đổi theo biến thể, khu vực, tiền tệ, trạng thái đăng nhập và thời gian.
- Thiết kế luồng tạo JSON-LD từ cùng dữ liệu dùng để render trang.
- Kiểm tra structured data trên HTML ban đầu, DOM đã render và giao diện thực tế.
- Phát hiện markup stale, hardcode, trùng lặp hoặc mâu thuẫn giữa plugin và template.
- Xây ma trận kiểm thử theo template, trạng thái và thị trường.
- Thiết lập quy trình cập nhật, giám sát và khắc phục lỗi sau phát hành.

## 1. Nguyên tắc nhất quán giữa schema và nội dung

Structured data mô tả một đối tượng hoặc nội dung mà trang cung cấp. Vì vậy, thông tin trong markup phải phản ánh đúng thực tế và không tạo ra một lời mô tả khác với những gì người dùng có thể kiểm tra.

### Một trang, một sự thật dữ liệu

Giả sử trang sản phẩm hiển thị:

- Tên: Máy lọc nước A.
- Giá hiện tại: 6.200.000 VND.
- Tình trạng: Tạm hết hàng.
- Thương hiệu: Minh An.

Nếu JSON-LD lại mô tả giá 5.900.000 VND và `InStock`, dữ liệu có cấu trúc không còn đại diện cho trang. Người dùng có thể nhìn thấy một trạng thái, trong khi công cụ tìm kiếm nhận được trạng thái khác.

Nguyên tắc cần giữ:

1. **Cùng nguồn dữ liệu:** giao diện và structured data nên được sinh từ cùng bản ghi hoặc cùng lớp dữ liệu chuẩn.
2. **Cùng ngữ cảnh:** giá, tiền tệ, biến thể, khu vực và thời điểm phải được xác định rõ.
3. **Cùng trạng thái:** markup phản ánh trạng thái hiện tại mà trang đang cung cấp, không dùng dữ liệu cũ.
4. **Có thể kiểm chứng:** người dùng có đường truy cập để xem nội dung được mô tả.
5. **Không phóng đại:** không thêm đánh giá, tính năng, chứng nhận, ngày hoặc thuộc tính không có căn cứ.

### Đồng bộ không có nghĩa mọi property phải xuất hiện trong một đoạn văn

Nội dung người dùng nhìn thấy có thể nằm ở tiêu đề, thông tin sản phẩm, bảng thông số, hồ sơ tác giả, phần liên hệ, breadcrumb hoặc một khu vực có thể mở rộng. Không cần mọi property đều nằm ở đoạn đầu trang hay trong vùng nhìn ban đầu. Điều quan trọng là dữ liệu có liên quan, có thể truy cập và không mâu thuẫn với trải nghiệm thực tế.

Ví dụ, tác giả có thể được giới thiệu trong hộp thông tin cuối bài; thông số sản phẩm có thể nằm trong tab “Thông số kỹ thuật”; địa chỉ doanh nghiệp có thể nằm trong phần “Liên hệ”. Nếu markup mô tả những thông tin này, người dùng cần có cách truy cập rõ ràng trên trang hoặc trong ngữ cảnh nội dung phù hợp.

### Schema không phải nơi để thêm nội dung SEO ẩn

Không dùng JSON-LD để nhồi từ khóa, thêm mô tả không có trên trang, khai báo nhiều địa chỉ không liên quan hoặc tạo rating giả. Structured data không phải một kênh riêng để gửi thông tin mà website không muốn cung cấp cho người dùng.

### Độ chính xác quan trọng hơn số lượng property

Một node Product với tên, ảnh, thương hiệu và offer đúng có giá trị hơn một node có hàng chục property được điền bằng placeholder hoặc phỏng đoán. Nếu dữ liệu không có, hãy bỏ property tùy chọn hoặc mô hình hóa trạng thái thiếu dữ liệu đúng cách. Không tạo giá trị giả chỉ để giảm số warning.

## 2. Nội dung nào được xem là người dùng có thể truy cập?

Khi đánh giá tính nhất quán, cần xem trang trong trạng thái sử dụng thực tế, không chỉ nhìn một ảnh chụp màn hình ở lần tải đầu tiên.

### Nội dung hiển thị trực tiếp

Đây là nội dung xuất hiện trên trang mà không cần thao tác đặc biệt, chẳng hạn:

- Tên và mô tả sản phẩm.
- Giá đang bán.
- Tiêu đề và nội dung bài viết.
- Tên tác giả và ngày xuất bản.
- Địa chỉ và giờ hoạt động.
- Đường dẫn breadcrumb.

Nếu schema mô tả những trường này, hãy đối chiếu với giao diện thực tế.

### Nội dung có thể mở rộng

Nội dung trong accordion, tab, menu hoặc khu vực “Xem thêm” có thể là một phần hợp lệ của trang nếu người dùng có thể truy cập bằng thao tác thông thường và nội dung không bị che giấu nhằm thao túng công cụ tìm kiếm.

Ví dụ:

- Tab “Thông số kỹ thuật” chứa kích thước và công suất sản phẩm.
- Accordion “Chính sách bảo hành” chứa thời hạn bảo hành.
- Phần “Đánh giá khách hàng” có thể mở để xem các review.
- Mục “Thông tin tác giả” ở cuối bài viết.

Nếu schema đánh dấu thông tin trong các khu vực này, kiểm tra rằng điều khiển mở/đóng hoạt động, nội dung có thể đọc bằng bàn phím và không bị loại bỏ khỏi DOM theo cách làm người dùng không thể tiếp cận.

### Nội dung cần cuộn mới thấy

Nội dung nằm dưới màn hình đầu tiên vẫn là nội dung hiển thị của trang nếu người dùng có thể cuộn đến. Không cần mọi property phải xuất hiện ngay trong viewport ban đầu. Cần bảo đảm nội dung không bị cắt vĩnh viễn hoặc chỉ được chèn vào khi crawler truy cập.

### Nội dung được tải sau tương tác

Một số trang tải review, câu hỏi hoặc thông tin biến thể sau khi người dùng chọn tab hoặc bấm nút. Khi đó cần kiểm tra:

- Nội dung có thực sự xuất hiện cho người dùng không?
- Thao tác có dễ khám phá và hoạt động ổn định không?
- Structured data có mô tả đúng phần nội dung đã được cung cấp không?
- Nội dung có được tạo từ dữ liệu đáng tin cậy hay từ một request có thể lỗi?
- Công cụ tìm kiếm có thể render và nhận diện phần dữ liệu cần thiết không?

Nếu thông tin là phần cốt lõi của trang, nên cân nhắc cung cấp nội dung và markup ổn định trong HTML ban đầu hoặc trong quá trình render đáng tin cậy, thay vì phụ thuộc vào một thao tác khó tái tạo.

### Nội dung bị ẩn không phù hợp

Các trường hợp sau có rủi ro cao:

- JSON-LD chứa review nhưng trang không có phần đánh giá cho người dùng.
- Markup ghi giá ưu đãi nhưng giao diện không cung cấp mức giá đó.
- Nội dung chỉ được đưa vào schema khi phát hiện user-agent của crawler.
- CSS ẩn toàn bộ nội dung nhằm để bot đọc nhưng người dùng không thể truy cập.
- Schema mô tả địa chỉ hoặc giờ hoạt động của cơ sở khác với trang.
- FAQ markup liệt kê câu hỏi và câu trả lời không xuất hiện trong nội dung trang.

Hãy sửa nguồn dữ liệu hoặc giao diện để thông tin thực sự được cung cấp; không dùng markup để che lấp thiếu sót của nội dung.

## 3. Xác định phạm vi của nội dung được mô tả

Một URL có thể mô tả trang, một đối tượng chính và các thực thể liên quan. Trước khi đồng bộ, cần xác định schema đang mô tả phần nào.

### Nội dung chính của URL

Ví dụ:

| Loại URL | Nội dung chính | Structured data có thể phù hợp |
|---|---|---|
| Trang sản phẩm | Một sản phẩm hoặc một cấu hình sản phẩm | Product và Offer. |
| Bài hướng dẫn | Một bài viết biên tập | Article hoặc BlogPosting. |
| Trang doanh nghiệp | Một tổ chức hoặc cơ sở kinh doanh | Organization hoặc LocalBusiness phù hợp. |
| Trang sự kiện | Một sự kiện cụ thể | Event. |
| Trang danh mục | Danh sách và phân cấp nội dung | CollectionPage/WebPage, BreadcrumbList khi phù hợp. |
| Trang chủ | Website và tổ chức vận hành | WebSite, Organization. |

Không gắn schema của đối tượng con cho toàn bộ trang nếu trang chỉ hiển thị một danh sách và không có một đối tượng chính tương ứng.

### Thực thể cấp website và thực thể cấp trang

Organization hoặc WebSite có thể là thực thể dùng chung trên nhiều URL. Thông tin của tổ chức có thể được mô tả trên trang chủ hoặc trang giới thiệu, và các trang khác có thể tham chiếu cùng định danh `@id`. Điều đó không có nghĩa mọi thuộc tính của tổ chức phải được lặp lại trong nội dung chính của từng URL.

Tuy nhiên, thông tin được khai báo vẫn phải đúng với website và có ngữ cảnh hợp lý. Không dùng một Organization markup để mô tả tổ chức không liên quan đến nội dung trang hoặc một thương hiệu không thuộc website.

### WebPage và mainEntity

Một trang có thể là WebPage, còn đối tượng chính là Article hoặc Product. Cần phân biệt:

- WebPage: trang mà người dùng đang truy cập.
- Article/Product: nội dung hoặc đối tượng chính được trang mô tả.
- Organization/Person: các thực thể liên quan như publisher, author hoặc brand.

Quan hệ `mainEntity` hoặc `mainEntityOfPage` nên thể hiện đúng mối liên hệ giữa trang và nội dung, không dùng để gắn mọi đối tượng xuất hiện thoáng qua trên trang.

### Một trang có nhiều sản phẩm

Trang danh mục có thể hiển thị nhiều Product card. Không tự động đánh dấu toàn bộ từng card thành Product rich-result entity của trang nếu trang không phải trang chi tiết sản phẩm. Cần xem hướng dẫn của tính năng Google liên quan và phân biệt dữ liệu danh sách với dữ liệu một sản phẩm cụ thể.

## 4. Xây dựng nguồn dữ liệu chuẩn

Muốn đồng bộ bền vững, website cần xác định nguồn dữ liệu chuẩn (source of truth) cho từng loại thông tin. Nếu giao diện và schema lấy dữ liệu từ hai bảng hoặc hai plugin khác nhau, sai lệch sẽ xuất hiện khi dữ liệu thay đổi.

### Mapping property với nguồn dữ liệu

| Thông tin | Nguồn dữ liệu nên quản lý | Nơi hiển thị | Property có thể liên quan |
|---|---|---|---|
| Tên sản phẩm | Product Information Management (PIM) hoặc catalog chuẩn | Tiêu đề sản phẩm | `name` |
| Mô tả | Nội dung sản phẩm đã duyệt | Mô tả chi tiết | `description` |
| SKU/GTIN | Catalog hoặc hệ thống mã hàng | Thông tin mã hàng nếu được công bố | `sku`, `gtin` |
| Giá | Pricing/commerce service | Giá và giá khuyến mãi | `price`, `priceCurrency` |
| Tồn kho | Inventory service | Trạng thái còn/hết hàng | `availability` |
| Tác giả | CMS và hồ sơ tác giả | Byline/hồ sơ tác giả | `author` |
| Ngày xuất bản/cập nhật | Lịch sử biên tập CMS | Ngày bài viết | `datePublished`, `dateModified` |
| Đánh giá | Review platform có kiểm soát | Điểm và nội dung review | `review`, `aggregateRating` khi đủ điều kiện |
| Địa chỉ/giờ mở cửa | Hồ sơ cơ sở hoặc hệ thống vận hành | Trang liên hệ/địa điểm | `address`, `openingHoursSpecification` |
| Breadcrumb | Taxonomy và cấu trúc điều hướng | Breadcrumb UI | `BreadcrumbList` |

Mapping là hợp đồng dữ liệu giữa nhóm nội dung, sản phẩm, kỹ thuật và SEO. Mỗi trường nên có owner, kiểu dữ liệu, quy tắc cập nhật và cách xử lý khi thiếu.

### Một nguồn cho cả giao diện và JSON-LD

Luồng phù hợp:

1. Hệ thống lấy dữ liệu từ nguồn chuẩn.
2. Lớp nghiệp vụ chuẩn hóa và xác định trạng thái.
3. Giao diện dùng dữ liệu đã chuẩn hóa để hiển thị.
4. Bộ tạo structured data dùng cùng dữ liệu đó để tạo JSON-LD.
5. Kiểm thử xác nhận nội dung và markup không lệch nhau.

Không nên tạo giao diện từ dữ liệu PIM nhưng JSON-LD từ một bản sao hardcode trong template.

### Xác định owner cho từng trường

Ví dụ:

| Trường | Owner chính | Nhóm phối hợp |
|---|---|---|
| Giá | Pricing/Commerce | SEO, frontend, QA |
| Tồn kho | Inventory/Operations | Commerce, frontend, QA |
| Tên và mô tả | Content/Product | SEO, merchandising |
| Tác giả và ngày | Editorial/CMS | SEO, legal/editorial policy |
| Rating/review | Review platform | Product, moderation, SEO |
| Địa chỉ/giờ hoạt động | Business operations | Local SEO, web team |

Khi có xung đột, phải biết nguồn nào có thẩm quyền quyết định. Không tự chọn giá trị thuận lợi hơn cho rich result.

### Xử lý dữ liệu thiếu

Nếu không có dữ liệu:

- Bỏ property tùy chọn nếu phù hợp.
- Hiển thị trạng thái “Liên hệ để biết giá” nếu đó là cách website thực sự cung cấp giá, thay vì gán giá 0.
- Không tạo tác giả giả khi bài viết không có tác giả được xác định.
- Không tạo rating mặc định 5 sao khi chưa có đánh giá.
- Không suy ra địa chỉ hoặc giờ hoạt động từ dữ liệu không được xác minh.

Nếu property là yêu cầu của một rich result cụ thể nhưng website không có dữ liệu chính xác, trang có thể không đủ điều kiện cho rich result đó. Chấp nhận giới hạn này tốt hơn khai báo sai.

## 5. Đồng bộ tên, mô tả và hình ảnh

Tên, mô tả và hình ảnh thường là những thông tin đầu tiên người dùng nhìn thấy. Chúng cũng là các property phổ biến trong structured data.

### Tên

Tên trong schema cần nhận diện cùng đối tượng với tên hiển thị. Có thể khác biệt nhỏ về dấu câu hoặc định dạng nếu không làm thay đổi ý nghĩa, nhưng không nên dùng một tên nhồi từ khóa trong markup trong khi giao diện dùng tên thương hiệu/sản phẩm khác.

Ví dụ không nhất quán:

- Giao diện: “Máy lọc nước A”.
- JSON-LD: “Máy lọc nước A giá rẻ số 1 chính hãng bảo hành tốt nhất”.

Tên schema nên mô tả đối tượng thực, không phải danh sách keyword.

### Mô tả

`description` cần tóm tắt đúng nội dung mà trang cung cấp. Không sao chép một đoạn quảng cáo không xuất hiện ở bất kỳ đâu trên trang hoặc hứa hẹn tính năng không có căn cứ.

Mô tả trong schema có thể được biên tập ngắn gọn hơn phần nội dung dài, nhưng phải trung thực, không thay đổi bản chất và không đưa thông tin mâu thuẫn.

### Hình ảnh

Hình ảnh trong schema cần:

- Truy cập được với crawler.
- Đại diện đúng đối tượng hoặc nội dung.
- Không phải ảnh placeholder hoặc ảnh của sản phẩm khác.
- Có URL ổn định và định dạng được hỗ trợ.
- Phù hợp với yêu cầu kích thước/định dạng của tính năng liên quan.

Nếu giao diện chọn ảnh theo biến thể, markup cần phản ánh đúng sản phẩm hoặc biến thể được mô tả. Không lấy ảnh mặc định của một mẫu khác để lấp property `image`.

### Đồng bộ sau khi đổi nội dung

Khi biên tập viên đổi tiêu đề, mô tả hoặc ảnh đại diện, quy trình xuất bản cần cập nhật JSON-LD cùng lúc. Không để cache hoặc plugin giữ phiên bản schema cũ trong khi giao diện đã cập nhật.

## 6. Đồng bộ giá, tiền tệ và tồn kho

Đây là nhóm dữ liệu dễ thay đổi và có ảnh hưởng trực tiếp đến quyết định mua hàng. Sai lệch có thể làm người dùng mất niềm tin và khiến structured data không phản ánh offer thực tế.

### Giá hiện tại và giá khuyến mãi

Trang có thể hiển thị giá gốc bị gạch và giá khuyến mãi. Schema cần mô tả offer theo quy tắc và hướng dẫn của Google cho loại trang đó. Không chọn giá gốc làm giá hiện hành nếu người dùng đang được chào bán ở mức giá khuyến mãi.

Ví dụ giao diện:

```text
Giá niêm yết: 7.000.000 VND
Giá hiện tại: 6.200.000 VND
```

Nếu Offer mô tả mức giá người dùng có thể mua hiện tại, giá phải là 6.200.000 VND trong ngữ cảnh ví dụ này. Cần xử lý đúng thời hạn khuyến mãi và trạng thái sau khi hết chương trình.

### Tiền tệ

`priceCurrency` cần khớp tiền tệ của giá được hiển thị, thường dùng mã ISO 4217 như `VND`, `USD` hoặc `EUR`. Không ghi số tiền theo một tiền tệ nhưng khai báo mã tiền tệ khác.

### Giá theo biến thể

Nếu sản phẩm có nhiều kích cỡ hoặc cấu hình với giá khác nhau:

- Xác định trang mô tả một sản phẩm hay một biến thể cụ thể.
- Nếu người dùng phải chọn biến thể trước khi có giá, thể hiện rõ trạng thái chọn và cách schema mô tả sản phẩm/offer theo hướng dẫn hiện hành.
- Không gán giá thấp nhất cho mọi biến thể nếu mức giá đó không áp dụng cho lựa chọn mặc định hoặc không được trình bày rõ.
- Kiểm tra khi đổi lựa chọn để giao diện và JSON-LD không mô tả hai biến thể khác nhau.

### Giá theo khu vực hoặc người dùng

Một website có thể thay đổi giá theo quốc gia, khu vực, loại khách hàng hoặc trạng thái đăng nhập. Khi đó, cần xác định ngữ cảnh mà trang đang phục vụ và bảo đảm markup không tạo ra một offer không thể tiếp cận với người dùng thông thường.

Không trả markup khác cho crawler nhằm thể hiện một giá thấp hơn giao diện. Nếu có giá cá nhân hóa, cần đánh giá kỹ khả năng mô tả đúng offer và điều kiện áp dụng.

### Tồn kho

Trạng thái `availability` cần phản ánh dữ liệu inventory hiện tại và cách website thông báo cho người dùng. Ví dụ:

- `InStock`: có thể mua/đặt theo trạng thái đang hiển thị.
- `OutOfStock`: hiện không có hàng.
- `PreOrder`: nhận đặt trước khi sản phẩm chưa được phát hành hoặc cung cấp theo điều kiện preorder.
- `BackOrder`: nhận đơn khi hàng chưa sẵn có nhưng có thể cung cấp sau theo quy định.
- `Discontinued`: sản phẩm đã ngừng kinh doanh nếu tình trạng thực tế phù hợp.

Chọn giá trị theo định nghĩa schema và trạng thái thương mại thực tế. Không dùng `InStock` để duy trì rich result khi kho đã hết hàng.

### Đồng bộ theo thời gian thực và cache

Giá và tồn kho có thể thay đổi nhanh. Cần thiết kế:

- Cache TTL phù hợp với mức độ biến động.
- Invalidation khi giá hoặc tồn kho thay đổi.
- Một nguồn dữ liệu cho giao diện và JSON-LD.
- Kiểm tra dữ liệu tại thời điểm render.
- Giám sát các URL có markup không khớp với catalog.

Không nhất thiết phải gọi inventory service riêng hai lần cho giao diện và schema. Có thể lấy một snapshot nhất quán trong request và dùng chung cho cả hai.

## 7. Đồng bộ tác giả, ngày xuất bản và ngày cập nhật

Thông tin biên tập giúp người đọc hiểu ai chịu trách nhiệm nội dung và nội dung được xuất bản/cập nhật khi nào.

### Tác giả

Nếu bài viết hiển thị tên tác giả, schema `author` cần mô tả đúng người hoặc tổ chức đó. Hồ sơ Person có thể liên kết đến trang tác giả, nhưng không tự thêm chức danh, chuyên môn hoặc chứng chỉ nếu không có bằng chứng.

Nếu bài viết do nhóm biên tập hoặc tổ chức thực hiện, dùng cách mô tả phù hợp với thực tế và chính sách của tính năng liên quan. Không gán một cá nhân nổi tiếng làm tác giả chỉ để tăng độ tin cậy.

### Ngày xuất bản

`datePublished` là thời điểm nội dung được xuất bản lần đầu theo lịch sử thực tế. Không đặt ngày mới khi di chuyển CMS hoặc đổi URL nếu nội dung không phải bài mới.

### Ngày cập nhật

`dateModified` phản ánh lần chỉnh sửa có ý nghĩa của nội dung. Không cập nhật ngày mỗi lần trang render, crawl, cache refresh hoặc thay đổi một trường kỹ thuật không ảnh hưởng nội dung.

### Múi giờ và định dạng

Ngày có thời gian nên dùng định dạng ISO 8601 với múi giờ rõ ràng khi cần. Ví dụ:

```json
"datePublished": "2026-05-10T09:00:00+07:00",
"dateModified": "2026-05-12T14:30:00+07:00"
```

Đây là dữ liệu minh họa. Website cần dùng ngày và múi giờ thực tế, không sao chép các giá trị ví dụ.

### Ngày hiển thị và lịch sử biên tập

Nếu trang chỉ hiển thị ngày xuất bản nhưng schema có `dateModified`, điều đó không tự động sai trong mọi trường hợp. Tuy nhiên, ngày cập nhật cần có căn cứ và phù hợp với thông tin người dùng có thể tiếp cận. Với nội dung thường xuyên cập nhật, cân nhắc hiển thị “Cập nhật lần cuối” khi điều đó hữu ích cho người đọc.

## 8. Đồng bộ đánh giá và review

Rating và review có ảnh hưởng đến kỳ vọng của người mua. Đây cũng là nhóm dữ liệu có yêu cầu chính sách chặt chẽ.

### Đánh giá phải có thật

`aggregateRating` phải được tính từ đánh giá thật mà website có quyền sử dụng và có thể giải thích. Không đặt mặc định 5 sao, không lấy số review từ một nguồn khác rồi trình bày như đánh giá do website thu thập, và không tạo review giả bằng tài khoản nội bộ.

### Điểm tổng và số lượng đánh giá

Nếu giao diện hiển thị “4,6/5 từ 128 đánh giá”, schema cần mô tả cùng điểm và số lượng theo đúng dữ liệu đã tổng hợp. Không làm tròn theo hướng gây hiểu nhầm hoặc dùng số lượng review không còn tồn tại.

### Phạm vi đánh giá

Điểm đánh giá phải thuộc đúng sản phẩm, dịch vụ hoặc đối tượng. Không dùng rating của toàn cửa hàng để mô tả từng Product riêng lẻ nếu đó không phải đánh giá cho sản phẩm đó.

### Review ẩn hoặc không thể truy cập

Nếu markup liệt kê các review, người dùng cần có khả năng truy cập nội dung tương ứng. Có thể dùng phân trang hoặc tải thêm nếu hoạt động rõ ràng; nhưng không được tạo hàng loạt review chỉ trong JSON-LD.

### Chính sách self-serving review

Google có giới hạn đối với review snippet cho một số loại Organization/LocalBusiness khi tổ chức tự kiểm soát đánh giá về chính mình. Không mặc định mọi rating đều đủ điều kiện rich result. Kiểm tra chính sách hiện hành và phân biệt rating của sản phẩm với rating của chính doanh nghiệp.

## 9. Đồng bộ địa chỉ, giờ hoạt động và thông tin địa phương

Với doanh nghiệp địa phương, thông tin địa điểm cần nhất quán giữa trang, schema và nguồn dữ liệu vận hành.

### Địa chỉ

Địa chỉ trong `PostalAddress` cần khớp với cơ sở được mô tả, gồm các thành phần phù hợp như tên đường, địa phương, khu vực, mã bưu chính và quốc gia. Không gộp địa chỉ trụ sở với chi nhánh nếu chúng khác nhau.

### Giờ hoạt động

`openingHoursSpecification` cần phản ánh giờ mở cửa thực tế. Nếu có giờ đặc biệt vào ngày lễ, cần cập nhật thông tin tương ứng khi website cung cấp. Không khai báo mở cửa 24/7 nếu cửa hàng có giờ đóng cửa.

### Số điện thoại và liên hệ

Số điện thoại cần thuộc cơ sở hoặc tổ chức được mô tả, có thể liên hệ và được phép công khai. Không đưa số cá nhân không liên quan vào markup.

### Nhiều chi nhánh

Nếu website có nhiều cơ sở, mỗi trang địa điểm nên mô tả đúng chi nhánh tương ứng. Dùng định danh riêng và dữ liệu riêng cho từng cơ sở. Không dùng một schema LocalBusiness duy nhất với nhiều địa chỉ không rõ quan hệ.

### Trạng thái tạm đóng cửa

Khi cơ sở tạm đóng hoặc đổi giờ, cập nhật trang và schema theo trạng thái thực tế. Nếu trạng thái thay đổi trong thời gian ngắn, cần xác định cách biểu diễn và thời điểm cập nhật phù hợp; không để markup cũ tiếp tục nói cửa hàng đang mở.

## 10. Đồng bộ breadcrumb và cấu trúc điều hướng

BreadcrumbList cần phản ánh vị trí trang trong cấu trúc website và phù hợp với breadcrumb mà người dùng nhìn thấy.

### Cùng cấp bậc và tên

Nếu giao diện hiển thị:

`Trang chủ > Thiết bị gia dụng > Máy lọc nước > Máy lọc nước A`

thì markup không nên khai báo một đường dẫn khác như:

`Trang chủ > Khuyến mãi > Sản phẩm nổi bật > Máy lọc nước A`

trừ khi đó thực sự là một đường dẫn breadcrumb hợp lệ mà website đang cung cấp trong ngữ cảnh đó.

### Trang có nhiều đường dẫn

Một sản phẩm có thể thuộc nhiều danh mục. Chọn breadcrumb chính mà trang hiển thị và duy trì logic nhất quán. Không tạo một breadcrumb giả chỉ để chèn thêm keyword.

### URL và tên mục

`name`, `position` và `item` cần phản ánh thứ tự, tên và URL phù hợp. Không dùng URL canonical khác với cấu trúc điều hướng mà không có lý do. Trang cuối cùng có thể được biểu diễn theo yêu cầu định dạng hiện hành; kiểm tra tài liệu Google khi triển khai.

## 11. Đồng bộ nội dung đa ngôn ngữ và đa thị trường

Khi website phục vụ nhiều ngôn ngữ hoặc quốc gia, cùng một thực thể có thể có cách gọi, URL, giá và thông tin địa phương khác nhau.

### Ngôn ngữ

`inLanguage` nên mô tả ngôn ngữ thực tế của trang hoặc nội dung. Nếu URL tiếng Việt có nội dung tiếng Việt, không khai báo `en-US` chỉ vì template mặc định dùng tiếng Anh.

### Tên và mô tả đã dịch

Tên thương hiệu hoặc model có thể giữ nguyên, trong khi mô tả được dịch. Đảm bảo nội dung và JSON-LD cùng ngôn ngữ/ngữ cảnh, tránh trộn mô tả của phiên bản khác.

### Hreflang và canonical

Hreflang mô tả quan hệ giữa các phiên bản ngôn ngữ/khu vực; canonical chỉ định URL đại diện cho nội dung trùng hoặc tương tự. Structured data không thay thế hai cơ chế này. URL và `@id` trong graph cần trỏ đến phiên bản trang đúng.

### Giá và tiền tệ

Trang Việt Nam hiển thị VND thì markup phải mô tả offer phù hợp với VND. Trang thị trường khác cần dùng tiền tệ và giá của thị trường đó. Không giả định giá quy đổi tự động là giá mà người dùng thực sự có thể mua.

### Thông tin địa phương

Địa chỉ, số điện thoại và giờ hoạt động phải thuộc đúng chi nhánh/địa phương. Dịch tên địa điểm không được làm thay đổi danh tính hoặc địa chỉ thực tế.

### Kiểm thử bản dịch dài

Bản dịch có thể làm tiêu đề, tên biến thể, mô tả và label dài hơn. Kiểm tra cả giao diện và markup sau khi chuyển ngôn ngữ để bảo đảm không có chuỗi cắt cụt, placeholder hoặc dữ liệu rơi về locale mặc định.

## 12. Đồng bộ dữ liệu động và trạng thái giao diện

Nhiều trang hiện đại thay đổi nội dung sau khi tải. Structured data cần phản ánh trạng thái mà website thực sự cung cấp, không phải một snapshot lỗi thời hoặc một trạng thái không tồn tại trên giao diện.

### Giá và tồn kho thay đổi sau khi tải

Nếu giá hoặc tồn kho được cập nhật từ API, cần quyết định cách lấy snapshot dùng cho cả giao diện và JSON-LD. Không để UI nhận dữ liệu mới còn JSON-LD giữ dữ liệu cũ từ cache.

### Lựa chọn biến thể

Khi người dùng chọn màu hoặc kích thước:

- Tên/ảnh/giá trên UI cần phản ánh biến thể được chọn.
- Markup phải mô tả đúng sản phẩm hoặc offer theo cách mô hình hóa đã chọn.
- Không để JSON-LD mô tả biến thể mặc định khác với sản phẩm chính đang được trang giới thiệu.
- Kiểm tra trạng thái trước và sau khi chọn biến thể.

Nếu website dùng URL riêng cho từng biến thể, kiểm tra canonical, URL và schema của từng URL. Nếu biến thể thay đổi trong cùng URL, xác định rõ markup ở trạng thái ban đầu mô tả sản phẩm nào.

### Nội dung tải bằng JavaScript

Google có thể render JavaScript trong một số trường hợp, nhưng không nên dựa vào một luồng bất ổn để đưa dữ liệu quan trọng vào markup. API lỗi, hydration không hoàn tất hoặc script bị chặn có thể khiến nội dung và schema không xuất hiện cùng nhau.

Với dữ liệu quan trọng:

- Ưu tiên render từ nguồn chuẩn.
- Tránh phụ thuộc vào click để tạo markup cốt lõi.
- Bảo đảm dữ liệu có thể được tải ổn định.
- Kiểm tra cả HTML ban đầu và rendered DOM.
- Có cơ chế xử lý khi API không phản hồi.

### Cá nhân hóa và đăng nhập

Nếu giá hoặc nội dung thay đổi theo tài khoản, hãy tránh khai báo một offer chung không áp dụng cho phần lớn người dùng. Xác định rõ điều kiện của giá, khả năng tiếp cận và nội dung hiển thị. Không trả dữ liệu khác nhau có chủ đích cho crawler và người dùng.

### Trạng thái chưa tải hoặc lỗi

Nếu API chưa trả dữ liệu, không xuất property với giá trị mặc định sai. Có thể trì hoãn tạo phần schema phụ thuộc dữ liệu cho đến khi có snapshot hợp lệ, nhưng cần bảo đảm cách triển khai không làm markup chập chờn hoặc chỉ xuất hiện sau tương tác không cần thiết.

## 13. Kiến trúc tạo schema từ cùng dữ liệu với giao diện

Một kiến trúc tốt có thể dùng chung một đối tượng dữ liệu đã chuẩn hóa cho cả phần render HTML và JSON-LD.

### Mô hình luồng dữ liệu

```mermaid
flowchart TD
    A[CMS / PIM / Pricing / Inventory] --> B[Service lấy dữ liệu chuẩn]
    B --> C[Chuẩn hóa và xác định trạng thái]
    C --> D[Page View Model]
    D --> E[Render nội dung HTML]
    D --> F[Generate structured data]
    E --> G[Người dùng nhìn thấy trang]
    F --> H[JSON-LD trong HTML]
    G --> I[Kiểm tra parity]
    H --> I
    I --> J[Publish và monitoring]
```

### View model dùng chung

Ví dụ TypeScript đơn giản:

```ts
type ProductPageData = {
  id: string;
  canonicalUrl: string;
  name: string;
  description: string;
  imageUrl: string;
  sku?: string;
  brandName: string;
  price?: number;
  currency: string;
  availability: "InStock" | "OutOfStock" | "PreOrder" | "BackOrder";
};

function renderProductPage(product: ProductPageData) {
  return {
    html: renderProductHtml(product),
    jsonLd: buildProductJsonLd(product)
  };
}
```

Ví dụ chỉ minh họa nguyên tắc. Trong ứng dụng thật, cần validate dữ liệu, xử lý giá trị thiếu và xác định availability theo quy tắc nghiệp vụ.

### Bộ tạo JSON-LD

```ts
function buildProductJsonLd(product: ProductPageData) {
  return {
    "@context": "https://schema.org",
    "@type": "Product",
    "@id": `${product.canonicalUrl}#product`,
    url: product.canonicalUrl,
    name: product.name,
    description: product.description,
    image: product.imageUrl,
    sku: product.sku,
    brand: {
      "@type": "Brand",
      name: product.brandName
    },
    ...(product.price !== undefined
      ? {
          offers: {
            "@type": "Offer",
            url: product.canonicalUrl,
            price: product.price,
            priceCurrency: product.currency,
            availability: `https://schema.org/${product.availability}`
          }
        }
      : {})
  };
}
```

Trong ví dụ, cùng `product` được truyền cho hàm render và hàm build schema. Khi giá hoặc tồn kho thay đổi, cả hai đầu ra dùng cùng một snapshot. Cần kiểm tra kiểu dữ liệu tiền tệ, định dạng giá và trạng thái được schema hỗ trợ theo tài liệu hiện hành.

### Không để `undefined`, null và placeholder lọt vào markup

Một số serializer bỏ qua `undefined` nhưng giữ `null` hoặc chuỗi rỗng. Hãy chuẩn hóa trước khi serialize:

```ts
function cleanObject<T extends Record<string, unknown>>(value: T) {
  return Object.fromEntries(
    Object.entries(value).filter(([, item]) =>
      item !== undefined && item !== null && item !== ""
    )
  );
}
```

Hàm minh họa này chỉ xử lý một cấp. Với dữ liệu lồng nhau, cần làm sạch đệ quy và tránh loại bỏ các giá trị hợp lệ như `0` hoặc `false` chỉ vì chúng falsy.

### Xử lý an toàn khi đưa JSON-LD vào HTML

Khi serialize JSON thành nội dung thẻ script, cần escape ký tự có thể kết thúc thẻ hoặc tạo ngữ cảnh HTML không an toàn, đặc biệt khi dữ liệu đến từ người dùng. Dùng serializer đã được kiểm tra của framework hoặc thư viện phù hợp; không nối chuỗi JSON thủ công vào HTML.

### Server-side rendering và client-side rendering

SSR có thể cung cấp JSON-LD ngay trong HTML ban đầu, giúp kiểm tra và giảm phụ thuộc vào quá trình JavaScript. CSR vẫn có thể hoạt động nếu markup được render ổn định và crawler có thể xử lý, nhưng cần kiểm thử rendered DOM và các tình huống API lỗi. Lựa chọn phụ thuộc kiến trúc; tiêu chí cuối cùng là dữ liệu chính xác, nhất quán và có thể truy cập.

## 14. Cache và đồng bộ sau cập nhật

Ngay cả khi UI và JSON-LD được sinh từ cùng nguồn, cache ở CDN, server, CMS hoặc trình duyệt vẫn có thể làm hai phần không cập nhật cùng lúc.

### Cache HTML và dữ liệu động

Nếu HTML được cache 30 phút nhưng tồn kho cập nhật mỗi phút, schema trong HTML có thể cũ. Cần cân nhắc:

- Cache key theo locale hoặc thị trường nếu nội dung khác nhau.
- TTL phù hợp cho trang sản phẩm và dữ liệu tồn kho.
- Purge/invalidation khi thay đổi quan trọng.
- Không cache một phiên bản markup cá nhân hóa cho người dùng khác.
- Dùng cùng snapshot dữ liệu cho nội dung và schema trong một response.

### Invalidation theo sự kiện

Các sự kiện có thể kích hoạt cập nhật:

- Giá thay đổi.
- Tồn kho thay đổi.
- Sản phẩm ngừng kinh doanh.
- Ảnh hoặc mô tả thay đổi.
- Bài viết được cập nhật.
- Tác giả hoặc publisher thay đổi.
- Giờ hoạt động/địa chỉ thay đổi.

Hệ thống nên xác định URL bị ảnh hưởng và làm mới cache phù hợp.

### Kiểm tra stale markup

Có thể chọn một tập URL đại diện và so sánh định kỳ:

- Giá trong HTML và JSON-LD.
- Availability trong UI và JSON-LD.
- Ngày hiển thị và ngày schema.
- Tên tác giả và author node.
- Breadcrumb UI và BreadcrumbList.

Nếu phát hiện sai lệch, ghi URL, trường, nguồn dữ liệu, thời điểm và phiên bản cache để tìm nguyên nhân.

## 15. Kiểm thử tính nhất quán giữa UI và structured data

Kiểm tra phải bao gồm cả dữ liệu, giao diện và cách crawler nhận trang. Chỉ chạy một validator không đủ để xác nhận nội dung khớp thực tế.

### Bước 1: Chọn URL đại diện

Chọn trang theo template và trạng thái: sản phẩm còn hàng, hết hàng, nhiều biến thể; bài viết mới và đã cập nhật; trang địa điểm có giờ đặc biệt; trang đa ngôn ngữ.

### Bước 2: Ghi nhận nội dung người dùng thấy

Ghi lại các trường quan trọng từ giao diện:

- Tiêu đề/tên.
- Mô tả.
- Giá và tiền tệ.
- Tồn kho.
- Tác giả/ngày.
- Rating/review.
- Địa chỉ/giờ.
- Breadcrumb.

Ghi cả trạng thái tương tác như lựa chọn biến thể, tab mở, locale và trạng thái đăng nhập nếu ảnh hưởng nội dung.

### Bước 3: Đọc JSON-LD

Kiểm tra HTML source và rendered DOM. Xác định có bao nhiêu script JSON-LD, node nào mô tả nội dung chính và các property có khớp với giao diện không.

### Bước 4: Kiểm tra cú pháp và vocabulary

Dùng JSON parser và Schema Markup Validator để phát hiện lỗi cú pháp hoặc schema. Dùng Rich Results Test cho loại tính năng Google hỗ trợ.

### Bước 5: Kiểm tra chính sách và khả năng truy cập

Xác nhận thông tin được đánh dấu có thể truy cập với người dùng và không vi phạm hướng dẫn nội dung. Kiểm tra accordion, tab, menu và nội dung tải sau tương tác.

### Bước 6: Kiểm tra trạng thái khác

Thay đổi biến thể, khu vực, ngôn ngữ, tồn kho hoặc ngày. Đảm bảo giao diện và markup cùng thay đổi theo một quy tắc.

### Bước 7: Kiểm tra sau deploy

Kiểm tra URL production, cache, Search Console và các báo cáo rich result khi có. Lưu lại release và thời điểm kiểm tra.

## 16. Ma trận kiểm thử theo template và trạng thái

Một ma trận tốt giúp phát hiện sai lệch mà một URL bình thường không thể hiện.

### Ma trận ví dụ

| Template | Trạng thái | Trường cần đối chiếu |
|---|---|---|
| Sản phẩm | Còn hàng | Tên, ảnh, giá, tiền tệ, InStock. |
| Sản phẩm | Hết hàng | Giá nếu còn hiển thị, OutOfStock, thông báo hết hàng. |
| Sản phẩm | Nhiều biến thể | Tên/ảnh/giá của lựa chọn, URL và offer tương ứng. |
| Sản phẩm | Khuyến mãi hết hạn | Giá sau khuyến mãi và trạng thái offer. |
| Bài viết | Mới xuất bản | Headline, author, publisher, datePublished. |
| Bài viết | Cập nhật | Nội dung thay đổi và dateModified. |
| Bài viết | Không có tác giả cá nhân | Cách mô tả publisher/author theo thực tế. |
| Địa điểm | Ngày thường | Địa chỉ, giờ hoạt động và số liên hệ. |
| Địa điểm | Ngày lễ/tạm đóng | Giờ đặc biệt hoặc trạng thái hiện hành. |
| Đa ngôn ngữ | Locale khác | Ngôn ngữ, URL, giá và nội dung bản địa hóa. |
| Danh mục | Nhiều breadcrumb khả dĩ | Breadcrumb hiển thị và BreadcrumbList. |

### Ma trận theo thiết bị và render

Kiểm tra mobile và desktop, HTML ban đầu và DOM đã render. Nếu dữ liệu được cá nhân hóa, kiểm tra các trạng thái được phép và bảo đảm crawler không nhận một nội dung giả khác với người dùng.

### Mẫu ghi nhận lỗi

| Trường | Giá trị cần ghi |
|---|---|
| URL/template | Trang và loại template. |
| Trạng thái | Locale, biến thể, tồn kho, login, thời điểm. |
| UI value | Giá trị người dùng thấy. |
| Schema value | Giá trị JSON-LD. |
| Nguồn chuẩn | Hệ thống/bản ghi có thẩm quyền. |
| Sai lệch | Khác nhau ở đâu và mức ảnh hưởng. |
| Nguyên nhân | Cache, hardcode, plugin, mapping hoặc API. |
| Hành động | Owner, cách sửa và thời hạn. |

## 17. Những lỗi đồng bộ thường gặp và cách xử lý

### Giá trong schema cũ hơn giao diện

Nguyên nhân có thể là hardcode, cache riêng, feed cập nhật chậm hoặc hai service trả snapshot khác nhau. Dùng một nguồn chuẩn và cùng snapshot cho HTML/JSON-LD; thêm invalidation theo sự kiện giá.

### Tồn kho không khớp

Kiểm tra mapping trạng thái inventory, cache và cách hiển thị “đặt trước”, “hết hàng” hoặc “liên hệ”. Không ép mọi trạng thái về InStock.

### Schema có mô tả dài hơn và khác nghĩa

Một đoạn mô tả được viết riêng cho markup có thể đưa ra tính năng hoặc lời hứa không thấy trên trang. Đối chiếu ý nghĩa, không chỉ so sánh chuỗi ký tự. Có thể rút gọn nhưng không được thêm thông tin sai.

### Ngày cập nhật tự thay đổi

Kiểm tra CMS hook, build timestamp và logic render. `dateModified` phải dựa trên lịch sử chỉnh sửa nội dung có ý nghĩa, không phải thời điểm request.

### Author khác byline

Kiểm tra ID tác giả, quan hệ bài viết và fallback của CMS. Không dùng tên tài khoản quản trị mặc định nếu đó không phải người chịu trách nhiệm nội dung.

### Rating cao hơn dữ liệu thật

Kiểm tra phép tính trung bình, số lượng review bị xóa, review bị kiểm duyệt và phạm vi đánh giá. Đồng bộ cả con số hiển thị và schema từ cùng kết quả tổng hợp.

### Breadcrumb markup khác giao diện

Kiểm tra taxonomy, đường dẫn canonical và quy tắc chọn breadcrumb chính. Dùng cùng một service tạo breadcrumb cho UI và JSON-LD.

### Plugin và theme sinh markup trùng

Liệt kê tất cả script JSON-LD trong source và DOM. Xác định owner của từng type, tắt hoặc cấu hình một nguồn sinh duy nhất và kiểm tra ID tham chiếu sau thay đổi.

### Nội dung chỉ xuất hiện trong markup

Kiểm tra UI ở các trạng thái người dùng thực sự có thể truy cập. Nếu nội dung không được cung cấp, xóa markup hoặc bổ sung nội dung có giá trị cho người dùng theo đúng sản phẩm.

### Nội dung mobile và desktop khác nhau

Kiểm tra mobile-first indexing, CSS ẩn nội dung, DOM khác biệt, API theo user-agent và script không chạy trên mobile. Bảo đảm nội dung quan trọng và markup cần thiết có trên phiên bản mobile.

## 18. Quy trình quản trị khi nội dung thay đổi

Đồng bộ không phải tác vụ chỉ làm một lần khi triển khai schema. Cần gắn nó với quy trình biên tập, vận hành catalog và phát hành phần mềm.

### Khi tạo trang mới

1. Xác định loại nội dung và schema phù hợp.
2. Khai báo nguồn dữ liệu chuẩn.
3. Thiết kế mapping UI/property.
4. Tạo markup từ view model.
5. Kiểm tra tính hiển thị và chính sách.
6. Test trước khi publish.

### Khi cập nhật trang

1. Ghi nhận trường nào thay đổi.
2. Cập nhật nguồn dữ liệu.
3. Render nội dung và JSON-LD từ cùng dữ liệu.
4. Làm mới cache liên quan.
5. Kiểm tra URL mẫu và các trạng thái biên.

### Khi xóa hoặc ngừng cung cấp nội dung

Không giữ markup của Product, Offer, Event hoặc Article như thể nội dung vẫn còn nguyên trạng. Xử lý schema cùng vòng đời URL: cập nhật trạng thái, redirect, 404/410 hoặc trang thay thế theo chiến lược website. Không để structured data tiếp tục mô tả offer đã bị xóa.

### Khi thay đổi template hoặc plugin

Trước deploy, xác định template nào tạo schema và plugin nào có thể bổ sung markup. Sau deploy, kiểm tra số lượng node, ID, giá trị property và các trường hợp URL mẫu.

### Ownership và phê duyệt

Mỗi nhóm dữ liệu nên có người chịu trách nhiệm. SEO định nghĩa mục tiêu và yêu cầu tìm kiếm; nhóm nội dung xác nhận nội dung biên tập; nhóm sản phẩm/commerce xác nhận giá và tồn kho; kỹ thuật quản lý generator và cache; QA kiểm tra tính nhất quán.

## 19. KPI và giám sát chất lượng đồng bộ

KPI nên đo độ chính xác và khả năng duy trì dữ liệu, không chỉ đếm số schema được tạo.

### KPI chất lượng dữ liệu

- Tỷ lệ URL có property quan trọng khớp UI.
- Tỷ lệ sản phẩm có giá/tồn kho đúng giữa UI và JSON-LD.
- Tỷ lệ bài viết có author/date chính xác.
- Tỷ lệ breadcrumb khớp điều hướng.
- Số markup stale sau thay đổi dữ liệu.
- Số URL có nội dung trong schema nhưng người dùng không thể truy cập.

### KPI kỹ thuật

- Tỷ lệ JSON-LD parse thành công.
- Số lỗi theo type/template/release.
- Số graph trùng hoặc ID xung đột.
- Thời gian từ lúc nguồn dữ liệu thay đổi đến khi markup được cập nhật.
- Tỷ lệ cache invalidation thành công cho trang có dữ liệu động.

### KPI tìm kiếm và kinh doanh

- Số URL đủ điều kiện cho rich result tương ứng khi có hỗ trợ.
- Lỗi/cảnh báo trong Search Console enhancement reports.
- Impressions, clicks và CTR của loại rich result nếu có dữ liệu.
- Conversion, doanh thu hoặc lead của nhóm trang liên quan.

Không quy kết biến động traffic hoặc doanh thu cho việc sửa schema nếu chưa xem các yếu tố khác như mùa vụ, giá, tồn kho, nội dung, SERP và chiến dịch marketing.

### Công thức KPI nội bộ

```text
Tỷ lệ khớp UI-schema =
  Số URL mẫu có tất cả trường kiểm tra khớp
  / Tổng URL mẫu được kiểm tra
  × 100%

Tỷ lệ stale markup =
  Số URL có schema không phản ánh trạng thái hiện tại
  / Tổng URL mẫu được kiểm tra
  × 100%

Độ trễ đồng bộ =
  Thời điểm markup được cập nhật
  - Thời điểm nguồn dữ liệu thay đổi
```

Đây là chỉ số quản trị nội bộ. Cần định nghĩa rõ trường nào được kiểm tra, độ trễ chấp nhận được và cách chọn mẫu.

## 20. Ví dụ thực hành: đồng bộ trang sản phẩm

### Bối cảnh giả định

Một website bán thiết bị gia dụng có trang sản phẩm “Máy lọc nước A”. Giao diện hiện tại cho người dùng Việt Nam hiển thị:

| Trường | Nội dung trên giao diện |
|---|---|
| Tên | Máy lọc nước A |
| Mô tả | Máy lọc nước dùng cho gia đình, hệ thống lọc nhiều cấp. |
| Giá niêm yết | 7.000.000 VND |
| Giá hiện tại | 6.200.000 VND |
| Tình trạng | Tạm hết hàng, có thể đăng ký nhận thông báo. |
| Thương hiệu | Minh An |
| SKU | MLA-001 |
| Đánh giá | 4,6/5 từ 128 đánh giá sản phẩm đã xác minh. |

JSON-LD hiện tại lại ghi giá 5.900.000 VND, `InStock`, rating 4,9 từ 200 đánh giá và ảnh của một mẫu máy khác. Giá được hardcode trong template, tồn kho lấy từ cache cũ, rating lấy từ trang thương hiệu và ảnh không được cập nhật sau khi đổi catalog.

Đây là tình huống giả định phục vụ bài tập. Các số liệu không đại diện cho một sản phẩm hoặc website có thật.

### Nhiệm vụ

1. Liệt kê các trường không nhất quán giữa UI và JSON-LD.
2. Xác định nguồn dữ liệu chuẩn cho giá, tồn kho, rating, ảnh và SKU.
3. Chọn trạng thái availability phản ánh tình trạng “tạm hết hàng” theo dữ liệu vận hành.
4. Xác định rating nào thuộc sản phẩm và có thể được sử dụng.
5. Thiết kế một view model dùng chung cho UI và schema.
6. Đề xuất cách xử lý cache khi giá hoặc tồn kho thay đổi.
7. Xác định trường hợp cần kiểm tra sau khi người dùng chọn biến thể.
8. Lập kế hoạch kiểm tra bằng rendered DOM, Schema Markup Validator và Rich Results Test.
9. Đề xuất KPI sau phát hành.

### Sản phẩm cần nộp

- Bảng so sánh UI và JSON-LD.
- Bảng mapping property với nguồn dữ liệu chuẩn.
- Quy tắc tạo Product/Offer và rating.
- Sơ đồ luồng dữ liệu dùng chung.
- Ma trận kiểm thử trạng thái còn hàng/hết hàng/biến thể.
- KPI và kế hoạch giám sát.

### Gợi ý tự đối chiếu

Một lời giải tốt phải nhận ra cả năm sai lệch: giá, tồn kho, rating, số lượng đánh giá và ảnh. Giá/availability cần lấy từ pricing và inventory service; rating phải thuộc đúng sản phẩm và phản ánh dữ liệu thật; ảnh phải lấy từ catalog của sản phẩm A. UI và JSON-LD nên dùng cùng snapshot. Khi hết hàng, không khai báo InStock. Sau sửa, cần kiểm tra cả trang mặc định, biến thể, cache và trạng thái sau khi dữ liệu thay đổi.

## 21. Những sai lầm thường gặp

- **Chỉ kiểm tra JSON hợp lệ:** cú pháp đúng không chứng minh dữ liệu đúng. Đối chiếu với giao diện và nguồn chuẩn.
- **Hardcode giá hoặc tồn kho:** nhanh lỗi thời. Sinh từ pricing/inventory service.
- **Cho rằng mọi property phải nằm ở đầu trang:** nội dung có thể nằm ở phần cuộn hoặc accordion có thể truy cập. Kiểm tra khả năng tiếp cận thực tế.
- **Đưa nội dung chỉ dành cho crawler vào schema:** có thể vi phạm chính sách. Markup phải phản ánh nội dung người dùng có thể truy cập.
- **Dùng một rating cho nhiều sản phẩm:** phạm vi đánh giá sai. Liên kết rating với đúng đối tượng.
- **Cập nhật dateModified mỗi lần render:** ngày không còn ý nghĩa biên tập. Dùng lịch sử chỉnh sửa thật.
- **Lấy giá thấp nhất làm giá chung:** có thể không áp dụng cho biến thể mặc định. Mô tả offer theo đúng ngữ cảnh.
- **Không xử lý locale:** giá và URL sai thị trường. Sinh schema theo locale thực tế.
- **UI và schema dùng hai nguồn:** dễ lệch khi cập nhật. Dùng chung view model hoặc service chuẩn hóa.
- **Bỏ qua cache:** markup cũ tiếp tục được phục vụ. Thiết kế invalidation và TTL.
- **Không kiểm tra sau khi đổi biến thể:** giao diện và markup mô tả hai sản phẩm khác nhau. Kiểm tra trạng thái tương tác.
- **Để plugin sinh markup trùng:** graph có node và giá trị xung đột. Chọn một nguồn quản lý rõ ràng.
- **Không kiểm tra mobile:** phiên bản dùng cho mobile-first indexing có thể thiếu nội dung. Đối chiếu mobile và desktop.
- **Cố lấp warning bằng dữ liệu giả:** làm chất lượng dữ liệu giảm. Chỉ thêm property có căn cứ.
- **Cho rằng markup hợp lệ sẽ luôn hiển thị rich result:** Google quyết định hiển thị theo ngữ cảnh. Theo dõi thực tế và không cam kết.

## 22. Checklist đồng bộ structured data

### Nguồn dữ liệu

- [ ] Đã xác định source of truth cho từng property.
- [ ] Có owner chịu trách nhiệm cho dữ liệu.
- [ ] UI và JSON-LD dùng cùng nguồn hoặc cùng view model.
- [ ] Có quy tắc xử lý dữ liệu thiếu và dữ liệu lỗi.
- [ ] Không có placeholder hoặc giá trị mặc định sai.

### Nội dung và trạng thái

- [ ] Tên và mô tả đúng nội dung người dùng truy cập.
- [ ] Hình ảnh đại diện đúng đối tượng.
- [ ] Giá và tiền tệ khớp offer hiện tại.
- [ ] Availability phản ánh tồn kho thật.
- [ ] Tác giả và publisher đúng người/tổ chức.
- [ ] Ngày xuất bản/cập nhật có căn cứ.
- [ ] Rating/review thuộc đúng đối tượng và là dữ liệu thật.
- [ ] Địa chỉ/giờ hoạt động và breadcrumb khớp giao diện.

### Khả năng truy cập và kỹ thuật

- [ ] Nội dung được đánh dấu có thể truy cập bằng giao diện.
- [ ] Accordion/tab hoạt động và nội dung có thể đọc.
- [ ] Không có nội dung chỉ dành cho crawler.
- [ ] HTML ban đầu và rendered DOM đã được kiểm tra.
- [ ] Không có markup trùng hoặc xung đột từ plugin.
- [ ] Cache và invalidation phù hợp với dữ liệu động.
- [ ] Mobile/desktop và locale được kiểm tra.

### Kiểm định và giám sát

- [ ] JSON-LD parse thành công.
- [ ] Schema Markup Validator không có lỗi cần xử lý.
- [ ] Rich Results Test được dùng cho loại rich result phù hợp.
- [ ] Đã kiểm tra URL đại diện và trạng thái biên.
- [ ] Đã ghi nhận release và thời điểm cập nhật.
- [ ] Có KPI về parity, stale markup và lỗi theo template.
- [ ] Có quy trình sửa và kiểm tra lại sau thay đổi dữ liệu.

## 23. Tự kiểm tra kiến thức

1. Vì sao structured data cần phản ánh nội dung người dùng có thể truy cập?
2. Nội dung trong tab hoặc accordion có thể được mô tả bằng schema trong điều kiện nào?
3. Vì sao không phải mọi property đều cần nằm trong viewport ban đầu?
4. Source of truth là gì và tại sao UI/JSON-LD nên dùng chung nguồn?
5. Làm thế nào đồng bộ giá, tiền tệ và tồn kho?
6. Khi nào `dateModified` nên thay đổi?
7. Vì sao rating cần đúng phạm vi sản phẩm hoặc tổ chức?
8. Làm thế nào mô tả đúng một trang có nhiều biến thể?
9. Cache có thể làm schema và UI lệch nhau như thế nào?
10. Vì sao cần kiểm tra cả HTML ban đầu và rendered DOM?
11. Làm thế nào xử lý dữ liệu theo locale và thị trường?
12. Cần kiểm tra những trạng thái nào trong ma trận UI-schema?
13. KPI nào phản ánh chất lượng đồng bộ?
14. Vì sao markup hợp lệ không bảo đảm rich result xuất hiện?

Người học đạt yêu cầu khi có thể xác định nguồn dữ liệu chuẩn, lập mapping property, kiểm tra nội dung thực tế và thiết kế quy trình tạo/giám sát markup không bị lệch khi trang thay đổi.

## 24. Nguyên tắc áp dụng vào đồng bộ dữ liệu có cấu trúc

Bắt đầu bằng việc xác định đối tượng mà URL mô tả và nội dung người dùng có thể truy cập. Xác định source of truth cho từng trường, sau đó tạo giao diện và JSON-LD từ cùng dữ liệu đã chuẩn hóa. Đối chiếu tên, mô tả, ảnh, giá, tồn kho, tác giả, ngày, review, địa chỉ và breadcrumb trong đúng ngữ cảnh.

Kiểm tra các trạng thái động như biến thể, hết hàng, khuyến mãi kết thúc, locale, giờ đặc biệt và nội dung tải bằng JavaScript. Nội dung trong tab hoặc accordion có thể được đánh dấu nếu người dùng có thể mở và đọc; không đưa thông tin chỉ dành cho crawler hoặc dữ liệu không xuất hiện trong trải nghiệm thực tế. Quản lý cache để markup không cũ hơn giao diện.

Trước và sau khi phát hành, kiểm tra HTML, rendered DOM, giao diện, validator và báo cáo Search Console phù hợp. Theo dõi tỷ lệ khớp UI-schema, stale markup và lỗi theo template. Structured data đáng tin cậy là kết quả của dữ liệu đúng, quy trình đồng bộ và giám sát liên tục; nó hỗ trợ công cụ hiểu nội dung nhưng không bảo đảm index, rich result hay thứ hạng.

## 25. Tài liệu tham khảo

- Google Search Central, [General structured data guidelines](https://developers.google.com/search/docs/appearance/structured-data/sd-policies): yêu cầu về nội dung, mức độ liên quan và chính sách structured data.
- Google Search Central, [Introduction to structured data markup in Google Search](https://developers.google.com/search/docs/appearance/structured-data/intro-structured-data): định dạng, cách triển khai và giới hạn của structured data.
- Google Search Central, [Product structured data](https://developers.google.com/search/docs/appearance/structured-data/product): hướng dẫn Product snippets và merchant listings.
- Google Search Central, [Article structured data](https://developers.google.com/search/docs/appearance/structured-data/article): dữ liệu bài viết và các property liên quan.
- Google Search Central, [Organization structured data](https://developers.google.com/search/docs/appearance/structured-data/organization): mô tả thông tin tổ chức.
- Google Search Central, [Local business structured data](https://developers.google.com/search/docs/appearance/structured-data/local-business): dữ liệu doanh nghiệp địa phương.
- Google Search Central, [Review snippet structured data](https://developers.google.com/search/docs/appearance/structured-data/review-snippet): yêu cầu và chính sách về review/rating.
- Schema.org, [Product](https://schema.org/Product), [Offer](https://schema.org/Offer) và [AggregateRating](https://schema.org/AggregateRating): định nghĩa vocabulary cho sản phẩm, offer và rating.
- Google Search Central, [JavaScript SEO basics](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics): cách Google xử lý JavaScript và nội dung được render.
