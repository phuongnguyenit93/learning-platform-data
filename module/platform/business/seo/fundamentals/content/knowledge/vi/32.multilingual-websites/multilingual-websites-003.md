# Thiết kế hreflang và quan hệ giữa các phiên bản tương ứng

Trong chương **Website đa ngôn ngữ**, bài học này hướng dẫn xác định những URL nào là phiên bản ngôn ngữ hoặc khu vực tương ứng của cùng một nội dung, sau đó khai báo quan hệ đó bằng hreflang. Cấu hình đúng giúp Google hiểu website có những phiên bản nào để có thể chọn URL phù hợp hơn với ngôn ngữ và khu vực của người tìm kiếm.

SEO_FUNDAMENTALS tập trung xây dựng chiến lược dựa trên nhu cầu tìm kiếm, chất lượng nội dung và liên kết; kiểm tra khả năng thu thập dữ liệu và lập chỉ mục; tối ưu theo thị trường; đo hiệu quả và chẩn đoán nguyên nhân sụt giảm lưu lượng tìm kiếm. Với website đa ngôn ngữ, hreflang là một phần của kiến trúc URL, canonical, nội dung bản địa hóa và điều hướng giữa các phiên bản. Nó không thay thế việc dịch nội dung, không bảo đảm Google sẽ hiển thị đúng phiên bản trong mọi lần tìm kiếm và không sửa được các lỗi crawl/index của URL.

Sau bài học, bạn có thể:

- Xác định khi nào hai trang là phiên bản ngôn ngữ/khu vực tương ứng.
- Phân biệt mã ngôn ngữ, mã vùng và locale trong hreflang.
- Chọn đúng mã hreflang, gồm cả x-default.
- Thiết kế tập alternate URLs có self-reference và return links đầy đủ.
- Kết hợp hreflang với canonical mà không vô tình hợp nhất các phiên bản khác ngôn ngữ.
- Triển khai hreflang bằng HTML, HTTP Link header hoặc XML sitemap.
- Chọn một phương thức triển khai phù hợp với kiến trúc website.
- Kiểm tra URL alternate, status code, canonical, robots và khả năng index.
- Phát hiện lỗi thiếu return link, sai mã locale, URL redirect, alternate không tương đương và cluster không nhất quán.
- Xây dựng quy trình audit hreflang cho website có nhiều quốc gia, ngôn ngữ và domain.

## 1. Hreflang giải quyết vấn đề gì?

Một doanh nghiệp có thể phục vụ cùng một nhu cầu ở nhiều thị trường:

- Người dùng Việt Nam đọc trang tiếng Việt.
- Người dùng Hoa Kỳ đọc trang tiếng Anh với giá USD và chính sách giao hàng nội địa.
- Người dùng Vương quốc Anh đọc trang tiếng Anh với giá GBP và chính sách giao hàng riêng.
- Người dùng Nhật Bản đọc trang tiếng Nhật.

Các URL có thể cùng mô tả một sản phẩm, dịch vụ hoặc chủ đề, nhưng được viết hoặc điều chỉnh cho nhóm người dùng khác nhau. Nếu không khai báo quan hệ, công cụ tìm kiếm phải tự suy luận các phiên bản có liên quan. Hreflang cung cấp tín hiệu rõ ràng về mối quan hệ giữa các URL.

Ví dụ:

~~~text
https://shop.example.com/vi-vn/products/airpure-a300/
https://shop.example.com/en-us/products/airpure-a300/
https://shop.example.com/en-gb/products/airpure-a300/
https://shop.example.com/ja-jp/products/airpure-a300/
~~~

Các URL trên cùng mô tả sản phẩm AirPure A300, nhưng phục vụ các nhóm người dùng khác nhau. Hreflang giúp Google hiểu chúng là các phiên bản tương ứng và có thể chọn URL phù hợp hơn cho người tìm kiếm.

### 1.1. Hreflang không phải là gì?

Hreflang:

- Không phải lệnh buộc Google phải index một URL.
- Không bảo đảm URL sẽ xếp hạng hoặc được hiển thị theo đúng ngôn ngữ trong mọi truy vấn.
- Không tự dịch nội dung.
- Không thay thế URL riêng cho từng phiên bản ngôn ngữ.
- Không thay thế canonical.
- Không thay thế nội dung bản địa hóa, điều hướng hoặc trải nghiệm theo thị trường.
- Không phải công cụ chặn người dùng ở quốc gia khác truy cập trang.

Hreflang là annotation mô tả các phiên bản thay thế của nội dung. Google dùng tín hiệu này để hiểu quan hệ locale và chọn kết quả phù hợp hơn khi có thể. Nếu URL alternate không tồn tại, bị chặn crawl, canonical sang một trang không phù hợp hoặc không liên kết đối ứng, annotation có thể bị bỏ qua.

### 1.2. Hreflang và việc xác định ngôn ngữ trang

Google không dùng riêng hreflang hoặc thuộc tính HTML lang để xác định ngôn ngữ nội dung. Google sử dụng thuật toán để nhận diện ngôn ngữ dựa trên nội dung trang.

Vì vậy:

- Trang khai báo locale ja-JP cần thực sự có nội dung tiếng Nhật phù hợp.
- Trang khai báo locale en-US cần có nội dung tiếng Anh hướng đến người dùng Hoa Kỳ nếu đó là mục tiêu.
- Thuộc tính HTML lang vẫn hữu ích cho trình đọc màn hình, trình duyệt và khả năng truy cập, nhưng không thay thế hreflang.
- Không gắn mã ngôn ngữ chỉ vì URL có thư mục ja nếu nội dung chính vẫn là tiếng Anh.

## 2. Phân biệt ngôn ngữ, khu vực và locale

Giá trị hreflang thường gồm mã ngôn ngữ và có thể kèm mã khu vực.

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Language code | Ngôn ngữ của phiên bản | vi, en, ja, de |
| Region code | Khu vực mà phiên bản hướng đến | VN, US, GB, JP, DE |
| Hreflang value | Ngôn ngữ và tùy chọn khu vực | vi-VN, en-US, en-GB, ja-JP |
| x-default | Phiên bản fallback khi không có locale nào khớp | Trang chọn ngôn ngữ/quốc gia |

### 2.1. Ngôn ngữ đứng trước, khu vực đứng sau

Ví dụ:

- vi-VN: tiếng Việt hướng đến Việt Nam.
- en-US: tiếng Anh hướng đến Hoa Kỳ.
- en-GB: tiếng Anh hướng đến Vương quốc Anh.
- en-CA: tiếng Anh hướng đến Canada.
- fr-CA: tiếng Pháp hướng đến Canada.
- ja-JP: tiếng Nhật hướng đến Nhật Bản.
- de-DE: tiếng Đức hướng đến Đức.

Không đảo thứ tự thành US-en hoặc JP-ja.

### 2.2. Mã ngôn ngữ, script và mã vùng theo quy tắc Google

Theo tài liệu Google Search Central:

- Phần ngôn ngữ dùng mã ISO 639-1.
- Phần script tùy chọn dùng mã ISO 15924 khi cần phân biệt hệ chữ viết.
- Phần khu vực tùy chọn dùng mã ISO 3166-1 Alpha 2.
- Có thể chỉ khai báo ngôn ngữ, ví dụ en.
- Không thể chỉ khai báo mã quốc gia, ví dụ US.
- Mã vùng cần là mã chính thức; ví dụ Vương quốc Anh dùng GB, không dùng UK.
- Google chấp nhận chữ hoa hoặc chữ thường, nhưng cách viết phổ biến là ngôn ngữ chữ thường và vùng chữ hoa, ví dụ en-GB.

Với ngôn ngữ có nhiều hệ chữ viết, có thể khai báo script:

- zh-Hans: tiếng Trung giản thể.
- zh-Hant: tiếng Trung phồn thể.
- zh-Hans-US: tiếng Trung giản thể hướng đến người dùng tại Hoa Kỳ.
- zh-TW: tiếng Trung hướng đến Đài Loan; Google có thể suy ra hệ chữ phồn thể từ khu vực.

Khi có script, thứ tự là ngôn ngữ, script, rồi đến khu vực nếu cần. Không thêm script nếu không có nhu cầu phân biệt hệ chữ viết.

Một số giá trị thường bị viết sai:

| Không nên dùng | Nên dùng | Lý do |
|---|---|---|
| US | en-US | Hreflang cần mã ngôn ngữ đứng đầu |
| UK | en-GB | Mã ISO 3166-1 Alpha 2 là GB |
| VN | vi-VN | Country code đơn lẻ không chỉ ra ngôn ngữ |
| en_UK | en-GB | Dùng dấu gạch ngang và mã vùng hợp lệ |
| GB-en | en-GB | Sai thứ tự |
| es-419 | Chọn mã được Google hỗ trợ phù hợp | Google yêu cầu mã vùng ISO 3166-1 Alpha 2 |

Không tự tạo mã theo tên thị trường hoặc cách viết nội bộ. Nếu hệ thống có market code riêng như APAC, LATAM hoặc SEA, hãy ánh xạ nó sang locale hợp lệ khi xuất hreflang; không đưa market code nội bộ vào thuộc tính.

### 2.3. Khi nào dùng mã ngôn ngữ đơn?

Dùng mã ngôn ngữ đơn khi phiên bản phục vụ người nói ngôn ngữ đó nói chung, không nhắm đến một khu vực cụ thể.

Ví dụ:

- en: nội dung tiếng Anh dùng chung cho người đọc ở nhiều quốc gia.
- de: nội dung tiếng Đức không phân biệt quốc gia.
- fr: nội dung tiếng Pháp dùng chung.

Nếu có các phiên bản riêng cho Hoa Kỳ và Vương quốc Anh, có thể khai báo en-US và en-GB. Nếu vẫn có một trang tiếng Anh chung cho các khu vực không có phiên bản riêng, có thể thêm en làm phiên bản catch-all.

### 2.4. Phân biệt ngôn ngữ với bản địa hóa

Hai trang cùng tiếng Anh vẫn có thể cần hreflang riêng nếu phục vụ các khu vực khác nhau và có khác biệt thực chất:

- Tiền tệ: USD và GBP.
- Đơn vị đo: inch/pound và centimet/kilogram.
- Giá và thuế.
- Chính sách giao hàng, đổi trả và bảo hành.
- Sản phẩm có bán tại thị trường đó.
- Điều khoản, địa chỉ, số điện thoại và thông tin pháp lý.
- Cách dùng từ và ý định tìm kiếm địa phương.

Không cần tạo URL locale chỉ để thay một ký hiệu tiền tệ nếu trải nghiệm và nội dung không có ý nghĩa riêng. Hãy quyết định theo nhu cầu người dùng và khả năng duy trì nội dung.

## 3. Xác định các trang thực sự tương ứng

Hreflang nên liên kết các trang thay thế của cùng một nội dung hoặc cùng một mục đích. Không phải mọi URL cùng template đều là alternate của nhau.

### 3.1. Các cặp tương ứng phù hợp

| Phiên bản A | Phiên bản B | Có thể là alternate? |
|---|---|---|
| Trang sản phẩm AirPure A300 tiếng Việt | Cùng sản phẩm tiếng Anh | Có |
| Trang sản phẩm AirPure A300 cho Hoa Kỳ | Cùng sản phẩm cho Vương quốc Anh, có giá và giao hàng riêng | Có |
| Bài hướng dẫn cài đặt bằng tiếng Anh | Bản dịch tiếng Nhật của cùng bài | Có |
| Trang dịch vụ sửa máy lạnh tại Hà Nội | Trang dịch vụ sửa máy lạnh tại Tokyo | Không mặc định; có thể khác dịch vụ, địa điểm và intent |
| Trang danh mục laptop | Trang chủ tiếng Anh | Không |
| Trang sản phẩm AirPure A300 | Trang tìm kiếm nội bộ trả kết quả AirPure | Không |
| Bài viết về thuế Hoa Kỳ | Bài viết về thuế Nhật Bản | Không mặc định; nội dung và ý định có thể khác |

### 3.2. Không tạo alternate chỉ vì cùng một chủ đề

Ví dụ, trang về thuế hoàn tiền ở Hoa Kỳ và trang về thuế nhập khẩu ở Nhật Bản có thể cùng nói về thuế nhưng giải quyết những quy định và câu hỏi khác nhau. Chúng không nhất thiết là bản địa hóa của cùng một trang.

Nếu nội dung khác mục tiêu, hãy quản lý như hai trang độc lập. Hreflang không phải công cụ nhóm các trang có chủ đề gần nhau.

### 3.3. Không tạo URL thay thế giả

Nếu sản phẩm không được bán tại Nhật Bản và không có trang tương đương:

- Không trỏ hreflang ja-JP đến trang chủ tiếng Nhật.
- Không trỏ đến sản phẩm khác chỉ để đủ số phiên bản.
- Không tạo URL trả HTTP 200 nhưng nội dung rỗng để làm alternate.
- Có thể bỏ phiên bản đó khỏi cluster của sản phẩm.

Mỗi alternate cần là trang thực sự tồn tại, có nội dung tương ứng và có thể được truy cập/crawl.

### 3.4. Một trang có thể thuộc một cluster riêng

Không cần mọi trang trên website đều có đủ tất cả locale. Nếu một bài viết chỉ có tiếng Việt và tiếng Anh, cluster của bài đó chỉ gồm hai URL. Nếu một sản phẩm chỉ bán ở Việt Nam và Hoa Kỳ, không thêm Nhật Bản khi chưa có trang tương ứng.

Khi thêm locale mới, cập nhật các thành viên trong cluster liên quan và bảo đảm quan hệ đối ứng.

## 4. Ba quy tắc cốt lõi của một hreflang cluster

Một cluster là tập hợp các URL được khai báo là phiên bản tương ứng của cùng nội dung.

### 4.1. Mỗi URL phải tự tham chiếu

Mỗi trang cần khai báo chính nó trong tập alternate:

- Trang vi-VN khai báo vi-VN trỏ về URL vi-VN.
- Trang en-US khai báo en-US trỏ về URL en-US.
- Trang ja-JP khai báo ja-JP trỏ về URL ja-JP.

Self-reference giúp tập annotation đầy đủ và nhất quán.

### 4.2. Các phiên bản phải liên kết đối ứng

Nếu trang A khai báo trang B là alternate, trang B cũng cần khai báo trang A trong tập alternate của mình.

Ví dụ:

~~~text
Trang vi-VN -> vi-VN, en-US, ja-JP
Trang en-US -> vi-VN, en-US, ja-JP
Trang ja-JP -> vi-VN, en-US, ja-JP
~~~

Tốt nhất là các trang trong cluster khai báo cùng một tập alternate đầy đủ. Nếu việc duy trì toàn bộ tập trên mọi URL quá khó, Google vẫn có thể xử lý những cặp liên kết đối ứng; quan hệ không có return link có thể bị bỏ qua. Khi mở rộng thêm ngôn ngữ, ưu tiên liên kết hai chiều với phiên bản gốc hoặc phiên bản chủ đạo.

### 4.3. Dùng URL đầy đủ và có thể truy cập

Hreflang href phải là URL tuyệt đối, bao gồm giao thức:

~~~html
<link rel="alternate" hreflang="vi-VN"
      href="https://shop.example.com/vi-vn/products/airpure-a300/" />
~~~

Không dùng URL tương đối:

~~~html
<link rel="alternate" hreflang="vi-VN"
      href="/vi-vn/products/airpure-a300/" />
~~~

Alternate URL có thể nằm trên domain khác nhau. Ví dụ website dùng example.vn, example.com và example.jp vẫn có thể liên kết hreflang xuyên domain nếu các trang thực sự tương ứng.

## 5. Ví dụ một cluster hoàn chỉnh

Giả sử một trang sản phẩm có bốn phiên bản:

| Locale | URL |
|---|---|
| vi-VN | https://shop.example.com/vi-vn/products/airpure-a300/ |
| en-US | https://shop.example.com/en-us/products/airpure-a300/ |
| en-GB | https://shop.example.com/en-gb/products/airpure-a300/ |
| ja-JP | https://shop.example.com/ja-jp/products/airpure-a300/ |

Website có thêm trang chọn thị trường/ngôn ngữ:

~~~text
https://shop.example.com/choose-region/
~~~

Trang chọn vùng này có thể là fallback x-default.

### 5.1. Tập hreflang trên trang vi-VN

~~~html
<link rel="alternate" hreflang="vi-VN"
      href="https://shop.example.com/vi-vn/products/airpure-a300/" />
<link rel="alternate" hreflang="en-US"
      href="https://shop.example.com/en-us/products/airpure-a300/" />
<link rel="alternate" hreflang="en-GB"
      href="https://shop.example.com/en-gb/products/airpure-a300/" />
<link rel="alternate" hreflang="ja-JP"
      href="https://shop.example.com/ja-jp/products/airpure-a300/" />
<link rel="alternate" hreflang="x-default"
      href="https://shop.example.com/choose-region/" />
~~~

### 5.2. Tập hreflang trên trang en-US

Trang en-US cần khai báo cùng tập URL:

~~~html
<link rel="alternate" hreflang="vi-VN"
      href="https://shop.example.com/vi-vn/products/airpure-a300/" />
<link rel="alternate" hreflang="en-US"
      href="https://shop.example.com/en-us/products/airpure-a300/" />
<link rel="alternate" hreflang="en-GB"
      href="https://shop.example.com/en-gb/products/airpure-a300/" />
<link rel="alternate" hreflang="ja-JP"
      href="https://shop.example.com/ja-jp/products/airpure-a300/" />
<link rel="alternate" hreflang="x-default"
      href="https://shop.example.com/choose-region/" />
~~~

Trang en-GB và ja-JP cũng khai báo cùng tập đó. Nếu trang chọn vùng được đưa vào cùng nhóm alternate, trang selector cũng cần khai báo tập phiên bản tương ứng theo phương thức triển khai. Như vậy, các URL trong nhóm đều có quan hệ đối ứng.

### 5.3. Sơ đồ quan hệ

~~~mermaid
flowchart TD
    V[vi-VN product URL]
    US[en-US product URL]
    GB[en-GB product URL]
    JP[ja-JP product URL]
    XD[x-default region selector]
    V --> V
    US --> US
    GB --> GB
    JP --> JP
    XD --> XD
    V <--> US
    V <--> GB
    V <--> JP
    US <--> GB
    US <--> JP
    GB <--> JP
    V <--> XD
    US <--> XD
    GB <--> XD
    JP <--> XD
~~~

Sơ đồ chỉ minh họa quan hệ logic. Trong triển khai, mỗi URL cần chứa toàn bộ tập annotation giống nhau, bao gồm self-reference.

## 6. x-default dùng khi nào?

x-default là giá trị đặc biệt dùng cho URL fallback khi ngôn ngữ hoặc khu vực của người tìm không khớp với các phiên bản đã khai báo.

Các trường hợp phù hợp:

- Trang chọn quốc gia/ngôn ngữ.
- Trang điều hướng đến phiên bản phù hợp.
- Một trang mặc định dành cho người dùng chưa được phục vụ bởi locale cụ thể.

Ví dụ:

~~~html
<link rel="alternate" hreflang="x-default"
      href="https://www.example.com/choose-region/" />
~~~

### 6.1. x-default không phải mã ngôn ngữ

Không gắn x-default với một quốc gia hoặc ngôn ngữ cụ thể. Nó là fallback dành cho người dùng không khớp các phiên bản được khai báo.

### 6.2. Không dùng x-default để thay thế bản dịch còn thiếu

Nếu sản phẩm không có bản tiếng Nhật, không cần tạo một alternate ja-JP trỏ sang trang tiếng Anh. Hãy để người dùng sử dụng fallback phù hợp nếu cần, nhưng không giả định fallback là bản dịch tương đương.

### 6.3. x-default có bắt buộc không?

Không. Đây là tùy chọn. Nếu website chỉ có hai phiên bản và không có trang fallback riêng, vẫn có thể triển khai hreflang cho các phiên bản đó mà không thêm x-default.

### 6.4. Trang selector cần có trải nghiệm thực

Nếu x-default trỏ đến trang chọn thị trường:

- Trang cần hiển thị lựa chọn rõ ràng.
- Người dùng có thể chọn thủ công.
- Các lựa chọn dẫn đến URL locale hợp lệ.
- Không tạo trang selector rỗng chỉ để có URL x-default.
- Tránh tự động chuyển hướng bắt buộc khiến người dùng không thể chọn phiên bản khác.

## 7. Hreflang và canonical phải nhất quán

Hreflang mô tả các phiên bản thay thế; canonical chỉ ra URL đại diện cho nội dung trùng lặp hoặc rất giống nhau. Hai cơ chế giải quyết hai vấn đề khác nhau.

### 7.1. Trường hợp các phiên bản đã được bản địa hóa riêng

Nếu vi-VN, en-US và ja-JP là những trang có nội dung phù hợp với từng locale, cách triển khai thông thường là:

- Mỗi URL có canonical tự tham chiếu.
- Mỗi URL khai báo tập hreflang đầy đủ.
- Các URL đều có thể crawl và index.
- Nội dung hiển thị khớp với locale.

Ví dụ trên trang en-US:

~~~html
<link rel="canonical"
      href="https://shop.example.com/en-us/products/airpure-a300/" />

<link rel="alternate" hreflang="vi-VN"
      href="https://shop.example.com/vi-vn/products/airpure-a300/" />
<link rel="alternate" hreflang="en-US"
      href="https://shop.example.com/en-us/products/airpure-a300/" />
<link rel="alternate" hreflang="ja-JP"
      href="https://shop.example.com/ja-jp/products/airpure-a300/" />
~~~

Trang vi-VN và ja-JP có canonical riêng về chính URL của chúng.

### 7.2. Không canonical tất cả locale về trang mặc định

Ví dụ sai thường gặp:

~~~html
<!-- Đang ở trang tiếng Nhật nhưng canonical về trang tiếng Anh -->
<link rel="canonical"
      href="https://shop.example.com/en-us/products/airpure-a300/" />
~~~

Nếu trang tiếng Nhật là phiên bản thực sự có giá trị và cần xuất hiện trong kết quả tiếng Nhật, canonical về en-US có thể khiến Google chọn URL tiếng Anh làm đại diện và không dùng URL tiếng Nhật như mong muốn.

### 7.3. Trường hợp các URL cùng ngôn ngữ gần như trùng lặp

Ví dụ:

- en-US và en-GB có nội dung gần như giống nhau.
- Khác biệt chỉ ở một vài từ, giá hoặc chính sách giao hàng.

Google có thể xem các trang cùng ngôn ngữ có nội dung chính gần như trùng là duplicate. Trong trường hợp này:

- Đánh giá liệu hai URL có thực sự phục vụ nhu cầu khu vực khác nhau.
- Nếu cần giữ các phiên bản khu vực riêng, bảo đảm nội dung, offer và thông tin phục vụ thị trường rõ ràng và khai báo hreflang.
- Nếu chọn hợp nhất các URL duplicate, canonical cần trỏ đến trang đại diện cùng ngôn ngữ hoặc phương án thay thế phù hợp nhất theo hướng dẫn Google.
- Không tạo tín hiệu canonical mâu thuẫn giữa HTML, HTTP header, sitemap và redirect.

Google xem canonical là tín hiệu chứ không phải lệnh tuyệt đối. Hreflang cũng không ép Google chọn một URL nếu các tín hiệu khác cho thấy trang không phù hợp hoặc không đủ điều kiện.

### 7.4. Canonical và hreflang không phải cùng một thẻ

Không viết:

~~~html
<link rel="canonical" hreflang="en-US"
      href="https://example.com/en-us/page/" />
~~~

Hãy dùng hai annotation riêng:

~~~html
<link rel="canonical" href="https://example.com/en-us/page/" />
<link rel="alternate" hreflang="en-US"
      href="https://example.com/en-us/page/" />
~~~

## 8. Chọn cách triển khai hreflang

Google hỗ trợ ba phương thức:

1. HTML link trong head.
2. HTTP Link response header.
3. XML sitemap với namespace XHTML.

Ba phương thức tương đương đối với Google. Thông thường nên chọn một cách phù hợp với hệ thống để dễ quản lý; triển khai cả ba không mang lại lợi ích tìm kiếm bổ sung và làm tăng rủi ro sai lệch.

### 8.1. Phương thức HTML

Phù hợp với trang HTML khi ứng dụng có thể sinh metadata trong head.

Ví dụ:

~~~html
<head>
  <title>AirPure A300 | Example Shop</title>
  <link rel="canonical"
        href="https://shop.example.com/en-us/products/airpure-a300/" />

  <link rel="alternate" hreflang="vi-VN"
        href="https://shop.example.com/vi-vn/products/airpure-a300/" />
  <link rel="alternate" hreflang="en-US"
        href="https://shop.example.com/en-us/products/airpure-a300/" />
  <link rel="alternate" hreflang="en-GB"
        href="https://shop.example.com/en-gb/products/airpure-a300/" />
  <link rel="alternate" hreflang="ja-JP"
        href="https://shop.example.com/ja-jp/products/airpure-a300/" />
  <link rel="alternate" hreflang="x-default"
        href="https://shop.example.com/choose-region/" />
</head>
~~~

Yêu cầu:

- Các thẻ nằm trong head hợp lệ.
- Mỗi phiên bản có tập link giống nhau.
- URL trong href là URL tuyệt đối.
- Mỗi URL có self-reference.
- Không thêm media hoặc thuộc tính không phù hợp vào cùng thẻ alternate.
- HTML cuối cùng mà crawler đọc được phải chứa annotation.

### 8.2. Phương thức HTTP Link header

Phù hợp với tài liệu không phải HTML như PDF hoặc file có response header.

Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Link: <https://docs.example.com/vi/manual.pdf>; rel="alternate"; hreflang="vi",
      <https://docs.example.com/en/manual.pdf>; rel="alternate"; hreflang="en",
      <https://docs.example.com/ja/manual.pdf>; rel="alternate"; hreflang="ja"
~~~

Mỗi phiên bản tài liệu phải trả cùng tập Link header, bao gồm chính URL đang được request. Nếu có nhiều alternate, cần kiểm tra cú pháp header, dấu ngoặc nhọn và dấu phẩy để tránh parser đọc sai.

Không dùng HTTP header như một bản khai báo riêng chỉ có ở trang gốc. Return links vẫn cần đầy đủ.

### 8.3. Phương thức XML sitemap

Phù hợp khi website có số lượng lớn URL locale và đã có quy trình tạo sitemap tự động.

Khai báo namespace:

~~~xml
xmlns:xhtml="http://www.w3.org/1999/xhtml"
~~~

Ví dụ sitemap cho hai phiên bản:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<urlset
  xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
  xmlns:xhtml="http://www.w3.org/1999/xhtml">
  <url>
    <loc>https://shop.example.com/vi-vn/products/airpure-a300/</loc>
    <xhtml:link rel="alternate" hreflang="vi-VN"
      href="https://shop.example.com/vi-vn/products/airpure-a300/" />
    <xhtml:link rel="alternate" hreflang="en-US"
      href="https://shop.example.com/en-us/products/airpure-a300/" />
  </url>
  <url>
    <loc>https://shop.example.com/en-us/products/airpure-a300/</loc>
    <xhtml:link rel="alternate" hreflang="vi-VN"
      href="https://shop.example.com/vi-vn/products/airpure-a300/" />
    <xhtml:link rel="alternate" hreflang="en-US"
      href="https://shop.example.com/en-us/products/airpure-a300/" />
  </url>
</urlset>
~~~

Mỗi URL có một url entry riêng và trong mỗi entry cần liệt kê tất cả alternate, kể cả chính nó. Vì vậy, hai URL trong ví dụ đều chứa cùng hai thẻ xhtml:link.

Với cluster có bốn phiên bản, mỗi entry sẽ chứa bốn alternate và x-default nếu có. Nếu URL selector x-default được liệt kê như một URL riêng trong sitemap, entry của selector cũng cần chứa tập alternate tương ứng.

### 8.4. Không cần triển khai cả ba phương thức

Chọn phương thức theo khả năng vận hành:

| Phương thức | Phù hợp | Điểm cần chú ý |
|---|---|---|
| HTML | CMS/SSR/website có thể sinh head theo locale | Kiểm tra HTML rendered và template |
| HTTP header | PDF hoặc tài liệu không có head HTML | Header giống nhau trên mọi alternate |
| XML sitemap | Website lớn, dữ liệu locale tập trung | Tạo đầy đủ alternate trong từng URL entry |

Không nên triển khai HTML, header và sitemap với ba tập URL khác nhau. Nếu hệ thống bắt buộc dùng nhiều phương thức, phải có một nguồn dữ liệu chuẩn và kiểm tra tính nhất quán.

## 9. Thiết kế nguồn dữ liệu hreflang cho CMS

Không nên viết tay một tập link khác nhau trên từng trang. Website đa ngôn ngữ cần một mô hình dữ liệu thể hiện quan hệ giữa các phiên bản.

### 9.1. Mô hình translation group

Ví dụ:

~~~json
{
  "translation_group_id": "product-airpure-a300",
  "variants": [
    {
      "locale": "vi-VN",
      "url": "https://shop.example.com/vi-vn/products/airpure-a300/",
      "status": "published",
      "indexable": true
    },
    {
      "locale": "en-US",
      "url": "https://shop.example.com/en-us/products/airpure-a300/",
      "status": "published",
      "indexable": true
    },
    {
      "locale": "ja-JP",
      "url": "https://shop.example.com/ja-jp/products/airpure-a300/",
      "status": "published",
      "indexable": true
    }
  ],
  "x_default_url": "https://shop.example.com/choose-region/"
}
~~~

Đây là mô hình minh họa. Trong triển khai thực tế, cần có khóa locale duy nhất trong group, URL canonical, trạng thái xuất bản và điều kiện indexability.

### 9.2. Các trường cần quản lý

| Trường | Ý nghĩa |
|---|---|
| translation_group_id | Nhóm nội dung tương ứng |
| locale | Mã hreflang |
| canonical_url | URL canonical của phiên bản |
| alternate_url | URL sẽ được khai báo trong hreflang |
| publication_status | Draft, published, archived |
| indexability | Có được phép index không |
| http_status | Trạng thái URL đã kiểm tra |
| content_equivalence | Xác nhận trang có cùng nội dung/mục đích |
| x_default_url | URL fallback nếu có |
| updated_at | Thời điểm cập nhật mapping |

Không đưa draft, private, noindex hoặc URL đã xóa vào cluster công khai.

### 9.3. Sinh annotation từ một nguồn chuẩn

Pseudo-code:

~~~javascript
function buildHreflangLinks(group) {
  const published = group.variants.filter(
    (item) => item.status === "published" && item.indexable
  );

  return [
    ...published.map((item) => ({
      rel: "alternate",
      hreflang: item.locale,
      href: item.url
    })),
    ...(group.x_default_url
      ? [{
          rel: "alternate",
          hreflang: "x-default",
          href: group.x_default_url
        }]
      : [])
  ];
}
~~~

Đoạn mã chỉ minh họa cách sinh tập link. Trước khi publish, hệ thống cần xác minh locale hợp lệ, URL không trùng, URL alternate có thể truy cập và các trang trong group thực sự tương ứng.

### 9.4. Khi một phiên bản bị gỡ

Nếu trang ja-JP bị xóa hoặc chuyển thành noindex:

1. Cập nhật trạng thái phiên bản trong CMS.
2. Loại URL khỏi tập alternate được xuất.
3. Cập nhật cùng một tập trên mọi phiên bản còn lại.
4. Cập nhật sitemap nếu dùng sitemap method.
5. Kiểm tra URL đã xóa trả redirect hoặc 404/410 phù hợp.
6. Kiểm tra các trang còn lại không còn trỏ đến URL cũ.

Không để trang vi-VN tiếp tục khai báo ja-JP trong khi ja-JP không còn tồn tại hoặc không thể index.

## 10. Điều kiện để URL alternate có giá trị

Hreflang không biến một URL lỗi thành URL hợp lệ. Trước khi đưa URL vào cluster, kiểm tra:

- URL trả HTTP 200 ổn định.
- Trang có nội dung chính phù hợp với locale.
- Không bị robots.txt chặn crawl.
- Không có meta robots noindex hoặc X-Robots-Tag noindex nếu muốn index.
- Canonical trỏ đến URL hợp lý.
- URL không redirect sang một phiên bản khác.
- Nội dung được render và Google có thể truy cập.
- Trang có internal links phù hợp.
- URL được phép truy cập từ thị trường mục tiêu và không phụ thuộc cookie/session để hiển thị nội dung.

### 10.1. Alternate URL trả redirect

Không nên khai báo một URL rồi để nó redirect sang URL khác. Hãy dùng URL đích cuối cùng trong hreflang.

Ví dụ không tốt:

~~~html
<link rel="alternate" hreflang="en-US"
      href="https://example.com/us/product/" />
~~~

Nếu /us/product/ redirect 301 sang /en-us/product/, hãy cập nhật hreflang dùng URL đích:

~~~html
<link rel="alternate" hreflang="en-US"
      href="https://example.com/en-us/product/" />
~~~

### 10.2. Alternate URL canonical sang URL khác

Nếu trang alternate có canonical sang một URL khác, Google có thể không xem nó là phiên bản indexable độc lập như mong muốn. Hãy kiểm tra canonical của từng locale và bảo đảm nó nhất quán với mục tiêu giữ phiên bản đó trong Search.

### 10.3. Alternate URL bị noindex

Không đưa trang noindex vào hreflang cluster như một phiên bản có thể xuất hiện trong Search. Nếu nội dung không còn được phép index, hãy loại khỏi tập alternate và cập nhật các return links.

### 10.4. Trang chỉ thay template nhưng nội dung chính chưa dịch

Nếu chỉ dịch menu, footer và nút điều hướng nhưng nội dung chính vẫn giữ nguyên ngôn ngữ cũ, Google có thể xác định ngôn ngữ theo phần nội dung chính và xem các trang là duplicate. Hãy dịch hoặc bản địa hóa nội dung chính thực sự, không chỉ thay giao diện.

## 11. Hreflang trong website nhiều domain

Hreflang có thể liên kết URL ở các domain khác nhau:

~~~text
example.vn
example.com
example.co.uk
example.jp
~~~

Điều này hữu ích khi doanh nghiệp dùng ccTLD hoặc domain riêng cho từng thị trường.

### 11.1. Domain không thay thế hreflang

Tên miền quốc gia có thể là tín hiệu địa lý, nhưng vẫn cần khai báo quan hệ giữa các phiên bản tương ứng. Không giả định Google sẽ tự ghép các domain chỉ vì chúng có cùng tên thương hiệu hoặc cấu trúc URL.

### 11.2. Mỗi domain cần return links

Nếu example.vn khai báo example.com là alternate, trang tương ứng trên example.com cũng cần khai báo lại example.vn.

Không chỉ đặt hreflang trên domain chính rồi bỏ qua các domain thị trường.

### 11.3. Kiểm soát redirect và domain migration

Khi đổi domain thị trường:

- Chuyển redirect URL cũ đến URL mới tương ứng.
- Cập nhật canonical.
- Cập nhật hreflang trên toàn cluster.
- Cập nhật sitemap và internal links.
- Kiểm tra các URL cũ không còn xuất hiện trong alternate set.
- Theo dõi crawl/index sau migration.

Không để cluster trộn lẫn URL cũ redirect và URL mới canonical trong thời gian dài.

## 12. Hreflang và trải nghiệm chọn ngôn ngữ

Hreflang giúp công cụ tìm kiếm hiểu phiên bản phù hợp, nhưng người dùng vẫn cần tự chọn được ngôn ngữ/khu vực.

### 12.1. Cung cấp selector rõ ràng

- Có menu chọn ngôn ngữ/quốc gia dễ tìm.
- Hiển thị tên ngôn ngữ theo cách người dùng nhận biết, ví dụ “Tiếng Việt”, “English”, “日本語”.
- Cho phép người dùng quay lại phiên bản họ đã chọn.
- Không ép chuyển hướng theo IP mà không có lựa chọn.
- Giữ URL locale riêng để có thể chia sẻ và truy cập trực tiếp.

### 12.2. Không tự động redirect mọi người theo IP

Googlebot thường crawl từ Hoa Kỳ và không gửi Accept-Language trong request. Nếu website tự động thay nội dung hoặc redirect theo IP/browser setting, Google có thể không phát hiện được tất cả phiên bản.

Nên:

- Dùng URL riêng cho từng locale.
- Cho phép truy cập trực tiếp URL đó.
- Hiển thị gợi ý chuyển phiên bản thay vì bắt buộc redirect.
- Dùng x-default cho trang selector nếu phù hợp.
- Không phụ thuộc cookie để Google mới nhìn thấy bản dịch.

### 12.3. Hreflang không phải geo-blocking

Hreflang không ngăn người dùng ở Hoa Kỳ truy cập trang tiếng Việt hoặc người dùng ở Nhật Bản mở trang tiếng Anh. Nó chỉ cung cấp thông tin về phiên bản được nhắm đến. Nếu có yêu cầu pháp lý hoặc vận hành giới hạn thị trường, xử lý bằng logic quyền truy cập và thông báo rõ ràng, không dùng hreflang làm cơ chế chặn.

## 13. Những lỗi hreflang thường gặp

| Lỗi | Hậu quả có thể xảy ra | Cách xử lý |
|---|---|---|
| Thiếu self-reference | Tập alternate không đầy đủ | Thêm URL hiện tại vào tập |
| Thiếu return link | Google có thể bỏ qua quan hệ không đối ứng | Cập nhật cùng cluster trên cả hai phía |
| Sai mã ngôn ngữ | Google không hiểu locale | Dùng mã ISO 639-1 hợp lệ |
| Chỉ dùng country code | Thiếu thông tin ngôn ngữ | Dùng language-region |
| Dùng UK thay GB | Region code không hợp lệ theo Google | Dùng en-GB |
| URL tương đối | Không đáp ứng yêu cầu URL đầy đủ | Dùng absolute URL |
| URL alternate redirect | Google phải theo redirect và cluster không nhất quán | Khai báo URL cuối cùng |
| Alternate trả 404 | Trang thay thế không tồn tại | Gỡ khỏi cluster hoặc tạo trang thật |
| Alternate noindex | Trang không đủ điều kiện index | Gỡ khỏi cluster hoặc sửa indexability nếu có chủ đích |
| Canonical sang locale khác | Google có thể chọn URL khác với dự định | Kiểm tra canonical và quan hệ locale |
| Dùng hreflang cho trang không tương đương | Google nhận tín hiệu sai | Chỉ ghép trang cùng nội dung/mục đích |
| Chỉ khai báo ở trang gốc | Return links thiếu | Sinh tập trên mọi phiên bản |
| Sitemap chỉ liệt kê một chiều | Cluster không đối ứng | Lặp đủ alternate cho từng URL entry |
| Hreflang trong body thay vì head | Annotation HTML có thể không được xử lý như mong muốn | Đặt trong head hợp lệ |
| Tập link khác nhau giữa locale | Quan hệ không nhất quán | Dùng một nguồn dữ liệu chuẩn |
| Trang bị geo-redirect | Google khó crawl mọi locale | Dùng URL riêng và selector |
| Chỉ dịch menu/footer | Ngôn ngữ nội dung chính không đúng | Bản địa hóa phần nội dung chính |

## 14. Kiểm thử hreflang theo từng lớp

### 14.1. Kiểm tra cú pháp

- Mã ngôn ngữ hợp lệ.
- Mã vùng hợp lệ nếu có.
- x-default viết chính xác.
- URL absolute.
- Không trùng locale trong cùng một cluster.
- HTML tags nằm trong head hoặc sitemap/header đúng cú pháp.

### 14.2. Kiểm tra HTTP

Với từng alternate URL:

- Request trả HTTP 200.
- Không có redirect chain.
- Không yêu cầu đăng nhập.
- Không bị robots.txt chặn.
- Không trả noindex nếu cần index.
- Không lỗi server hoặc timeout.

### 14.3. Kiểm tra quan hệ

- Mỗi URL có self-reference.
- A trỏ B thì B trỏ A.
- Mọi trang trong cluster có cùng tập alternate.
- Không có alternate trỏ đến URL không tương đương.
- x-default trỏ đến fallback có ý nghĩa.

### 14.4. Kiểm tra canonical

- Canonical là URL đầy đủ.
- Canonical không trỏ sang phiên bản ngôn ngữ khác ngoài chủ đích.
- URL locale indexable có canonical hợp lý.
- Không có canonical conflict giữa HTML và HTTP header.
- Sitemap và internal links ưu tiên URL canonical.

### 14.5. Kiểm tra nội dung và trải nghiệm

- Ngôn ngữ chính đúng với locale.
- Tiền tệ, đơn vị, giá và shipping đúng thị trường.
- Sản phẩm/dịch vụ có sẵn tại thị trường đó.
- Trang không chỉ thay menu/footer.
- Selector cho phép chuyển locale.
- Không ép redirect người dùng theo IP.

## 15. Audit hreflang cho website lớn

### Bước 1: Xác định URL inventory

Thu thập danh sách URL canonical và locale từ sitemap, CMS hoặc crawler. Không chỉ lấy URL từ một menu ngôn ngữ vì nhiều trang sâu có thể không xuất hiện trong menu.

### Bước 2: Tạo mapping theo translation group

Mỗi nội dung cần có group ID và danh sách URL tương ứng. Ví dụ:

| Group ID | Locale | URL |
|---|---|---|
| product-001 | vi-VN | /vi-vn/products/airpure-a300/ |
| product-001 | en-US | /en-us/products/airpure-a300/ |
| product-001 | ja-JP | /ja-jp/products/airpure-a300/ |
| article-025 | vi-VN | /vi-vn/guides/air-quality/ |
| article-025 | en-US | /en-us/guides/air-quality/ |

Không ghép product-001 với article-025 chỉ vì cả hai nói về AirPure.

### Bước 3: Crawl tất cả URL

Thu thập:

- Status code.
- Final URL sau redirect.
- Canonical.
- Hreflang list.
- Meta robots.
- Robots.txt accessibility.
- Title, H1 và ngôn ngữ nội dung.
- Internal links.

### Bước 4: Kiểm tra đối ứng

Tạo đồ thị có hướng:

- Node là URL.
- Edge là quan hệ hreflang từ URL nguồn đến URL alternate.

Mỗi cạnh A → B cần có cạnh B → A. Mỗi node cần có self-loop. Các node trong cùng cluster cần được nhóm đúng và không trộn nội dung khác nhau.

### Bước 5: Kiểm tra canonical và indexability

Đối chiếu từng alternate với:

- Canonical URL.
- Indexability.
- Status code.
- Redirect target.
- Nội dung thực tế.

Nếu một alternate không indexable, quyết định sửa URL hoặc loại nó khỏi cluster.

### Bước 6: Kiểm tra sitemap

Nếu dùng sitemap method:

- Mỗi URL có một url entry.
- Mỗi entry liệt kê toàn bộ alternate.
- loc khớp URL thực tế.
- Namespace XHTML được khai báo.
- Không có URL redirect, noindex hoặc 404.
- Các tập alternate giống nhau.

### Bước 7: Xác minh với công cụ tìm kiếm

- Dùng URL Inspection để kiểm tra URL có thể được Google crawl/index và canonical Google chọn.
- Dùng Page Indexing report để xem trạng thái index tổng thể.
- Kiểm tra sitemap submission và lỗi đọc sitemap.
- Dùng crawler chuyên dụng hoặc script nội bộ để kiểm tra return links, code và canonical.
- Theo dõi server logs để xác định Googlebot có truy cập các locale URL hay không.

Lưu ý: Search Console đã ngừng International Targeting report. Google vẫn hỗ trợ và sử dụng hreflang, nhưng không còn báo cáo hreflang errors trong report cũ. Không tìm hoặc dựa vào menu International Targeting như một bước audit hiện hành.

## 16. Ví dụ chẩn đoán

### 16.1. Trang tiếng Nhật không xuất hiện cho người tìm ở Nhật

Kiểm tra:

1. URL ja-JP có trả 200 không?
2. Nội dung chính có thực sự là tiếng Nhật không?
3. Có canonical tự tham chiếu hay bị canonical sang en-US?
4. Có noindex hoặc robots block không?
5. Các trang alternate có return links không?
6. Hreflang dùng ja-JP đúng không?
7. URL có được Google index không?
8. Trang có nội dung hữu ích và phù hợp truy vấn không?

Không kết luận hreflang là nguyên nhân duy nhất. Nếu URL chưa được index hoặc nội dung không phù hợp, chỉ thêm tag không giải quyết được vấn đề.

### 16.2. Trang en-GB luôn bị Google chọn en-US

Kiểm tra:

- Hai trang có thực sự khác nhau về giá, giao hàng, chính sách và nội dung?
- Canonical của en-GB có trỏ về en-US?
- Hreflang cluster có đầy đủ và đối ứng?
- Nội dung hiển thị có thể hiện rõ thị trường Anh?
- Có internal links nhất quán đến URL en-GB?
- URL có được index và trả 200?

Nếu hai trang gần như trùng nhau và không có giá trị riêng, cân nhắc hợp nhất. Nếu thực sự phục vụ hai thị trường, giữ nội dung và canonical phù hợp cho từng phiên bản.

### 16.3. Một số URL có hreflang, số khác không có

Có thể CMS chỉ sinh alternate khi bản dịch đã hoàn thành hoặc khi trang có trong menu. Hãy kiểm tra mapping translation group và quy tắc publish. Không cần tạo alternate giả cho trang chưa dịch; nhưng các trang có phiên bản tương ứng phải được khai báo nhất quán.

### 16.4. Hreflang cluster bị thiếu return link sau migration

Ví dụ URL tiếng Anh mới đã trỏ đến URL tiếng Việt, nhưng URL tiếng Việt vẫn trỏ đến URL tiếng Anh cũ. Cần:

1. Xác định URL canonical mới.
2. Cập nhật mapping trong nguồn dữ liệu chuẩn.
3. Sinh lại tập hreflang trên cả hai URL.
4. Cập nhật sitemap.
5. Crawl lại để xác nhận return links.

## 17. Checklist triển khai hreflang

### Quan hệ nội dung

- [ ] Mỗi nhóm chỉ gồm các phiên bản thực sự tương ứng.
- [ ] Không ghép trang chủ, danh mục, sản phẩm hoặc bài viết khác mục đích.
- [ ] Không tạo URL alternate giả cho locale chưa có nội dung.
- [ ] Trang có nội dung chính được bản địa hóa.

### Mã locale

- [ ] Language code dùng ISO 639-1.
- [ ] Script subtag dùng ISO 15924 khi cần phân biệt hệ chữ viết.
- [ ] Region code dùng ISO 3166-1 Alpha 2 nếu cần.
- [ ] Thứ tự là ngôn ngữ, script (nếu có), khu vực (nếu có).
- [ ] Không dùng country code đơn lẻ.
- [ ] Dùng GB thay cho UK.
- [ ] x-default dùng đúng mục đích fallback.

### Hreflang cluster

- [ ] Mỗi URL có self-reference.
- [ ] Mỗi alternate có return link.
- [ ] Tập alternate giống nhau trên mọi phiên bản.
- [ ] URL dùng absolute URL.
- [ ] URL có thể truy cập và trả 200.
- [ ] Không trỏ đến URL redirect, noindex hoặc lỗi.

### Canonical và indexability

- [ ] Canonical nhất quán với mục tiêu locale.
- [ ] Không canonical mọi phiên bản về trang mặc định.
- [ ] URL cần index không bị noindex hoặc robots block.
- [ ] Canonical và hreflang không mâu thuẫn.
- [ ] Sitemap/internal links dùng URL canonical.

### Phương thức triển khai

- [ ] Đã chọn HTML, HTTP header hoặc XML sitemap.
- [ ] Không có nhiều nguồn annotation mâu thuẫn.
- [ ] HTML links nằm trong head hợp lệ.
- [ ] HTTP header có đầy đủ tập alternate cho từng tài liệu.
- [ ] Sitemap có namespace XHTML và lặp đủ alternate trong từng URL entry.

### Audit và vận hành

- [ ] Có translation group ID trong CMS.
- [ ] Có quy trình thêm/gỡ locale.
- [ ] Có kiểm tra tự động return links.
- [ ] Có kiểm tra status, canonical, noindex và robots.
- [ ] Có crawler hoặc script audit định kỳ.
- [ ] Không dựa vào International Targeting report đã deprecated.
- [ ] Có người chịu trách nhiệm khi migration hoặc URL locale thay đổi.

## 18. Bài tập tự kiểm tra

Một website bán thiết bị gia dụng có ba phiên bản của trang sản phẩm:

| Locale | URL | Nội dung |
|---|---|---|
| vi-VN | https://shop.example.com/vi-vn/may-loc/airpure-a300/ | Tiếng Việt, giá VND, giao hàng tại Việt Nam |
| en-US | https://shop.example.com/en-us/products/airpure-a300/ | Tiếng Anh, giá USD, giao hàng tại Hoa Kỳ |
| ja-JP | https://shop.example.com/ja-jp/products/airpure-a300/ | Tiếng Nhật, giá JPY, giao hàng tại Nhật Bản |

Website có thêm trang chọn khu vực:

https://shop.example.com/choose-region/

Trạng thái kiểm tra:

- Cả ba trang sản phẩm trả HTTP 200.
- Cả ba trang được phép crawl và index.
- Mỗi trang có canonical tự tham chiếu.
- vi-VN khai báo vi-VN, en-US và ja-JP.
- en-US khai báo en-US và vi-VN nhưng thiếu ja-JP.
- ja-JP khai báo ja-JP và en-US nhưng thiếu vi-VN.
- Không trang nào khai báo x-default.

**Yêu cầu:**

1. Xác định những lỗi trong cluster.
2. Viết tập hreflang hoàn chỉnh cho cả ba URL.
3. Quyết định có nên thêm x-default hay không và giải thích.
4. Nêu điều kiện canonical và indexability cần giữ.
5. Chọn phương thức triển khai phù hợp nếu CMS có thể sinh head theo locale.
6. Nêu cách audit để bảo đảm return links sau khi sửa.

**Gợi ý tự đối chiếu:**

- Quan hệ vi-VN → ja-JP thiếu return link vì ja-JP chưa khai báo lại vi-VN. Quan hệ vi-VN ↔ en-US và en-US ↔ ja-JP hiện có tính đối ứng.
- Các tập alternate không giống nhau; nên đồng bộ để cả ba URL cùng khai báo đầy đủ vi-VN, en-US và ja-JP.
- Mỗi trang phải khai báo đủ vi-VN, en-US và ja-JP, bao gồm chính URL hiện tại.
- Có thể thêm x-default trỏ đến /choose-region/ vì đây là trang chọn vùng/ngôn ngữ. Đây là tùy chọn, không bắt buộc.
- Mỗi URL sản phẩm có thể giữ canonical tự tham chiếu nếu là phiên bản locale có nội dung và giá trị riêng.
- CMS có thể sinh head theo locale, nên HTML method là lựa chọn trực tiếp; cần bảo đảm tập link giống nhau trên cả ba trang.
- Crawl cả ba URL, parse hreflang, xác minh self-reference, return links, HTTP 200, canonical, robots và nội dung.

### Câu hỏi củng cố

**Câu 1.** en-GB có nghĩa gì?

**Gợi ý trả lời:** Phiên bản tiếng Anh hướng đến người dùng tại Vương quốc Anh.

**Câu 2.** Vì sao mỗi URL phải tự tham chiếu?

**Gợi ý trả lời:** Để tập alternate đầy đủ trên từng phiên bản và giúp Google hiểu URL hiện tại là một thành viên của cluster.

**Câu 3.** Vì sao cần return links?

**Gợi ý trả lời:** Nếu A khai báo B nhưng B không khai báo lại A, Google có thể bỏ qua hoặc không diễn giải đúng quan hệ đó.

**Câu 4.** x-default dùng cho trường hợp nào?

**Gợi ý trả lời:** URL fallback khi người tìm không khớp các ngôn ngữ/khu vực đã khai báo; thường là trang chọn ngôn ngữ/quốc gia.

**Câu 5.** Có nên canonical trang tiếng Nhật về trang tiếng Anh không?

**Gợi ý trả lời:** Không nếu trang tiếng Nhật là phiên bản riêng có nội dung và giá trị cần index. Thông thường mỗi phiên bản locale có canonical tự tham chiếu.

**Câu 6.** Search Console còn International Targeting report để kiểm tra hreflang không?

**Gợi ý trả lời:** Không. Báo cáo đã deprecated; Google vẫn hỗ trợ hreflang. Hãy audit bằng crawler, script kiểm tra và URL Inspection.

## 19. Nguồn tham khảo

- **Google Search Central – Tell Google about localized versions of your page:** https://developers.google.com/search/docs/specialty/international/localized-versions — cách triển khai HTML, HTTP header, sitemap, mã ngôn ngữ/khu vực, self-reference, return links và x-default.
- **Google Search Central – Managing multi-regional and multilingual sites:** https://developers.google.com/search/docs/specialty/international/managing-multi-regional-sites — URL riêng cho locale, nội dung hiển thị, geotargeting, redirect và canonical.
- **Google Search Central – How to specify a canonical with rel=canonical:** https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls — canonical signals, self-canonical và quan hệ canonical với hreflang.
- **Google Search Central – Fix canonicalization issues:** https://developers.google.com/search/docs/crawling-indexing/canonicalization-troubleshooting — lỗi canonical và alternate locale.
- **Google Search Console Help – International Targeting report deprecated:** https://support.google.com/webmasters/answer/12474899 — xác nhận report đã ngừng nhưng hreflang vẫn được hỗ trợ.
- **Google Search Central – URL Inspection tool:** https://support.google.com/webmasters/answer/9012289 — kiểm tra trạng thái crawl/index của từng URL.

Tài liệu Google là căn cứ cho cú pháp và cách Search xử lý hreflang. Mỗi search engine có thể có cách diễn giải và công cụ riêng; nếu doanh nghiệp tối ưu nhiều engine, hãy kiểm tra tài liệu của từng nhà cung cấp. Hreflang chỉ mô tả quan hệ giữa các phiên bản; chất lượng nội dung, khả năng crawl/index và trải nghiệm người dùng vẫn phải được xử lý riêng.

## Kết luận

Thiết kế hreflang bắt đầu từ việc xác định đúng những trang thực sự tương ứng. Mỗi phiên bản cần mã ngôn ngữ/khu vực hợp lệ, URL đầy đủ, self-reference và return links đến các alternate trong cùng cluster. Canonical phải nhất quán với mục tiêu giữ từng phiên bản locale; không canonical mọi bản dịch về một URL mặc định. Chọn HTML, HTTP header hoặc XML sitemap theo khả năng vận hành và duy trì một nguồn mapping chuẩn trong CMS. Khi audit, kiểm tra mã locale, nội dung, status, canonical, robots, self-reference và tính đối ứng. Google vẫn hỗ trợ hreflang, nhưng International Targeting report đã bị ngừng; hãy dùng crawler, script kiểm tra và URL Inspection để theo dõi chất lượng triển khai.
