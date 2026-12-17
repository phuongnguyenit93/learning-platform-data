# Thiết kế lựa chọn ngôn ngữ, nội dung theo vị trí và quy tắc chuyển hướng giữa thị trường

Trong SEO Fundamentals, website đa ngôn ngữ cần giúp người dùng đến đúng phiên bản theo ngôn ngữ và thị trường, đồng thời để công cụ tìm kiếm truy cập được các URL quan trọng. Bộ chọn ngôn ngữ, nội dung theo vị trí và chuyển hướng địa lý có ảnh hưởng trực tiếp đến trải nghiệm, khả năng thu thập dữ liệu và việc Google chọn trang hiển thị.

Thiết kế tốt cần phân biệt hai quyết định: người dùng muốn đọc bằng ngôn ngữ nào và họ muốn giao dịch tại thị trường nào. Hai yếu tố có liên quan nhưng không đồng nhất. Một người dùng có thể ở Singapore, đọc tiếng Việt và mua dịch vụ theo điều kiện tại Singapore. Nếu website chỉ có một nút “Tiếng Việt” hoặc tự chuyển mọi người truy cập sang thị trường gần nhất, họ có thể bị đưa đến sai phiên bản.

Nguyên tắc nền tảng là mỗi phiên bản cần có URL ổn định, nội dung phù hợp và đường dẫn để người dùng chủ động chuyển đổi. Tín hiệu vị trí, địa chỉ IP và ngôn ngữ trình duyệt chỉ nên hỗ trợ đưa ra gợi ý. Lựa chọn rõ ràng của người dùng và URL họ đang truy cập phải được tôn trọng.

## 1. Phân biệt ngôn ngữ, thị trường và vị trí hiện tại

Ba khái niệm này giải quyết ba nhu cầu khác nhau:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Ngôn ngữ | Người dùng muốn đọc nội dung bằng ngôn ngữ nào? | Tiếng Việt, English, 日本語 |
| Thị trường | Sản phẩm, giá, điều kiện và dịch vụ nào áp dụng cho người dùng? | Việt Nam, Singapore, Hoa Kỳ |
| Vị trí hiện tại | Người dùng đang truy cập từ đâu ở thời điểm này? | Đang ở Singapore khi mở website |

Không nên suy ra thị trường chỉ từ ngôn ngữ. Người nói tiếng Việt có thể sống ở Singapore, Hoa Kỳ hoặc Việt Nam. Cũng không nên suy ra ngôn ngữ từ vị trí: một người ở Việt Nam có thể muốn đọc tiếng Anh.

Với website có nhiều thị trường, nên thiết kế lựa chọn theo hai chiều khi cần thiết. Ví dụ:

- Ngôn ngữ: Tiếng Việt, English.
- Khu vực: Việt Nam, Singapore, Hoa Kỳ.
- Phiên bản cụ thể: Tiếng Việt cho Việt Nam (`vi-VN`), tiếng Việt cho Singapore (`vi-SG`), tiếng Anh cho Hoa Kỳ (`en-US`).

Không phải website nào cũng cần hiển thị hai bộ chọn riêng. Nếu mỗi thị trường chỉ có một ngôn ngữ, một bộ chọn “Quốc gia/khu vực” có thể đủ. Nếu cùng một thị trường hỗ trợ nhiều ngôn ngữ hoặc cùng một ngôn ngữ phục vụ nhiều thị trường, hãy cho người dùng thấy rõ họ đang chọn ngôn ngữ, thị trường hay cả hai.

## 2. Thiết kế bộ chọn ngôn ngữ và thị trường

### Vị trí và cách trình bày

Đặt bộ chọn ở vị trí dễ tìm, thường là phần đầu trang hoặc chân trang, và giữ vị trí nhất quán giữa các phiên bản. Nhãn cần dễ hiểu, ví dụ “Ngôn ngữ” và “Quốc gia/khu vực”. Tránh chỉ dùng cờ để biểu thị ngôn ngữ vì một ngôn ngữ có thể được dùng ở nhiều quốc gia, còn một quốc gia có thể có nhiều ngôn ngữ.

Tên ngôn ngữ nên hiển thị bằng cách gọi quen thuộc với người dùng, chẳng hạn “Tiếng Việt” và “English”. Có thể kèm tên khu vực theo cách dễ nhận diện, như “Việt Nam — VND” hoặc “Singapore — SGD”, nhưng chỉ hiển thị thông tin thực sự liên quan đến quyết định của người dùng.

Một bộ chọn hữu ích nên cho biết:

- Phiên bản hiện tại đang dùng ngôn ngữ và thị trường nào.
- Những ngôn ngữ hoặc thị trường nào đang có sẵn.
- Việc đổi lựa chọn có thể ảnh hưởng đến giá, tiền tệ, vận chuyển, thuế hoặc khả năng cung cấp dịch vụ ra sao.
- Người dùng có thể quay lại lựa chọn trước đó hoặc đổi lựa chọn bất cứ lúc nào.

### Giữ người dùng ở trang tương đương khi chuyển phiên bản

Khi người dùng đang xem một trang sản phẩm hoặc bài hướng dẫn, bộ chọn nên đưa họ đến nội dung tương đương ở phiên bản mới nếu nội dung đó tồn tại. Không nên luôn đưa họ về trang chủ, vì điều đó làm gián đoạn hành trình và khiến họ phải tìm lại nội dung.

Ví dụ:

| URL đang xem | Lựa chọn mới | URL đích mong muốn |
|---|---|---|
| `/vi-vn/san-pham/may-pha-ca-phe/` | Singapore, tiếng Việt | `/vi-sg/san-pham/may-pha-ca-phe/` |
| `/vi-vn/huong-dan/bao-tri/` | Hoa Kỳ, tiếng Anh | `/en-us/guides/maintenance/` |
| `/vi-vn/san-pham/may-cu/` | Singapore, tiếng Việt; không có sản phẩm tương đương | Trang danh mục hoặc trang thông báo phù hợp tại Singapore |

Việc ánh xạ URL cần dựa trên dữ liệu nội dung hoặc mã định danh chung, không chỉ thay chuỗi tiền tố `/vi-vn/` thành `/vi-sg/`. Slug giữa các ngôn ngữ có thể khác nhau; một trang có thể chưa được dịch hoặc không có phiên bản tại một thị trường. Khi không có trang tương đương, giải thích rõ và đưa người dùng đến lựa chọn gần nhất có ích.

### Đảm bảo bộ chọn có thể truy cập và được thu thập

Các lựa chọn nên là liên kết HTML thực có `href` đến URL phiên bản tương ứng. Không chỉ dựa vào sự kiện JavaScript trên một phần tử không có đích liên kết. Ví dụ:

```html
<nav aria-label="Chọn ngôn ngữ và khu vực">
  <ul>
    <li><a href="/vi-vn/" lang="vi">Tiếng Việt — Việt Nam</a></li>
    <li><a href="/vi-sg/" lang="vi">Tiếng Việt — Singapore</a></li>
    <li><a href="/en-us/" lang="en">English — United States</a></li>
  </ul>
</nav>
```

Liên kết cần có văn bản dễ hiểu, có thể dùng bằng bàn phím và trình đọc màn hình. Nếu dùng danh sách thả xuống, hãy bảo đảm người dùng có thể mở, chọn và xác nhận lựa chọn bằng bàn phím. Nút gửi hoặc thao tác chọn phải đưa đến URL cụ thể, không tạo ra trạng thái chỉ tồn tại trong giao diện.

## 3. Thiết kế nội dung theo thị trường và vị trí

Nội dung theo vị trí nên phản ánh khác biệt thực tế có ích cho người dùng. Những yếu tố thường cần bản địa hóa gồm:

- Giá, đơn vị tiền tệ, thuế và cách hiển thị chi phí.
- Tình trạng hàng hóa, phạm vi cung cấp và thời gian giao hàng.
- Phương thức thanh toán, điều kiện hoàn tiền và hỗ trợ sau bán.
- Quy định, điều khoản, bảo hành hoặc yêu cầu pháp lý tại địa phương.
- Địa chỉ, số điện thoại, giờ hoạt động và ngôn ngữ hỗ trợ.
- Ví dụ, đơn vị đo lường, ngày tháng và nội dung hướng dẫn phù hợp với thị trường.

Ví dụ, trang dịch vụ cho Việt Nam có thể hiển thị giá bằng VND, lịch hỗ trợ theo giờ Việt Nam và phương thức thanh toán trong nước. Phiên bản Singapore có thể hiển thị SGD, điều kiện cung cấp và đầu mối hỗ trợ tại Singapore. Phần giới thiệu dịch vụ có thể giống nhau, nhưng thông tin giúp khách hàng ra quyết định phải chính xác với từng thị trường.

Không nên tạo các trang địa phương chỉ bằng cách thay tên quốc gia hoặc ký hiệu tiền tệ nếu các điều kiện cung cấp không thực sự khác nhau. Mỗi URL thị trường cần có giá trị rõ ràng. Nội dung phải đúng với khả năng phục vụ thực tế; không hứa hẹn giao hàng, hỗ trợ hoặc ưu đãi mà doanh nghiệp không cung cấp tại khu vực đó.

### URL ổn định cho nội dung có mục tiêu SEO

Nếu một phiên bản cần xuất hiện độc lập trong kết quả tìm kiếm, hãy đặt nội dung thị trường trên URL ổn định, có thể truy cập trực tiếp. Ví dụ:

```text
https://example.com/vi-vn/dich-vu/tu-van-seo/
https://example.com/vi-sg/dich-vu/tu-van-seo/
https://example.com/en-us/services/seo-consulting/
```

Trang nên tự canonical nếu là phiên bản độc lập cần lập chỉ mục. Các trang tương đương về nội dung trong các ngôn ngữ hoặc khu vực có thể được kết nối bằng `hreflang`. Mỗi URL cần trả về nội dung phù hợp ngay cả khi người truy cập không đến từ quốc gia trong đường dẫn.

Tránh chỉ thay nội dung trên cùng một URL theo địa chỉ IP mà không có URL riêng cho từng phiên bản SEO. Nếu cùng một URL hiển thị nội dung khác nhau tùy vị trí, người dùng có thể chia sẻ một URL nhưng người nhận lại thấy phiên bản khác; trình thu thập cũng có thể chỉ phát hiện được một biến thể. Với nội dung cần lập chỉ mục theo thị trường, URL riêng và liên kết nội bộ rõ ràng giúp tín hiệu dễ hiểu hơn.

Nội dung động như giá hoặc tồn kho có thể cập nhật theo thời gian, nhưng cần xác định rõ thị trường áp dụng và tránh làm sai lệch nội dung chính giữa người dùng và trình thu thập. Nếu giá thay đổi theo thị trường, hãy thể hiện đơn vị tiền tệ và điều kiện áp dụng trên trang. Nếu dữ liệu vị trí chưa đủ chắc chắn, cho người dùng xác nhận trước khi dùng nó để thay đổi thông tin giao dịch.

## 4. Dùng tín hiệu vị trí để gợi ý đúng phiên bản

Website có thể sử dụng một số tín hiệu để gợi ý phiên bản phù hợp:

| Tín hiệu | Có thể giúp gì? | Giới hạn cần hiểu |
|---|---|---|
| Địa chỉ IP hoặc dịch vụ định vị | Ước lượng quốc gia/khu vực truy cập | Có thể sai do VPN, mạng doanh nghiệp, nhà mạng hoặc định tuyến |
| Ngôn ngữ trình duyệt (`Accept-Language`) | Gợi ý ngôn ngữ người dùng thường sử dụng | Không xác định chắc chắn quốc gia hoặc thị trường mua hàng |
| Lựa chọn đã lưu trong cookie hoặc tài khoản | Ghi nhớ lựa chọn trước đó | Có thể lỗi thời khi người dùng đi du lịch, chuyển nơi ở hoặc dùng thiết bị chung |
| URL hiện tại | Cho biết phiên bản người dùng chủ động mở hoặc được liên kết đến | Không nhất thiết phản ánh vị trí hiện tại, nhưng phải được tôn trọng khi người dùng truy cập trực tiếp |
| Lựa chọn vừa được người dùng xác nhận | Xác định ngôn ngữ và thị trường họ muốn dùng | Cần lưu và áp dụng nhất quán trong hành trình tiếp theo |

Nên áp dụng thứ tự ưu tiên sau:

1. **Lựa chọn hiện tại trên URL:** Nếu người dùng mở trực tiếp `/vi-sg/`, hãy phục vụ phiên bản Singapore, kể cả khi IP cho thấy họ đang ở Việt Nam.
2. **Lựa chọn chủ động đã xác nhận:** Nếu người dùng chọn thị trường trong bộ chọn, lưu lựa chọn đó và áp dụng nhất quán cho các lần truy cập phù hợp.
3. **Tín hiệu gợi ý:** Dùng vị trí ước lượng và ngôn ngữ trình duyệt để đề xuất một phiên bản, kèm lý do dễ hiểu.
4. **Phiên bản mặc định hoặc trang chọn khu vực:** Khi chưa đủ dữ liệu, hiển thị lựa chọn chung để người dùng tự quyết định.

Tín hiệu vị trí không nên ghi đè URL phiên bản cụ thể. Người dùng ở nước ngoài vẫn có thể cần xem giá, chính sách hoặc nội dung của thị trường quê nhà. Tương tự, lựa chọn đã lưu nên có thể thay đổi và không được khiến người dùng bị khóa trong một phiên bản.

### Mẫu gợi ý theo vị trí

Một thông báo nhẹ có thể nói rõ website nhận thấy người dùng có thể đang ở Singapore và hỏi họ có muốn xem phiên bản Singapore hay không. Cung cấp hành động “Xem phiên bản Singapore” và “Tiếp tục ở phiên bản hiện tại”. Không che nội dung chính bằng một hộp thoại bắt buộc nếu người dùng chưa cần thay đổi.

Nếu người dùng bỏ qua, tiếp tục phục vụ trang hiện tại. Nếu họ xác nhận, chuyển đến URL tương ứng và ghi nhớ lựa chọn theo chính sách cookie của website. Luôn giữ bộ chọn để người dùng đổi lại.

## 5. Quy tắc chuyển hướng giữa các thị trường

Chuyển hướng ảnh hưởng đến cả trải nghiệm và tín hiệu SEO. Cần quyết định dựa trên lý do chuyển, phạm vi URL và việc người dùng đã lựa chọn hay chưa.

| Tình huống | Hành vi khuyến nghị | Mã/trạng thái phù hợp |
|---|---|---|
| Người dùng mở URL thị trường cụ thể | Phục vụ đúng URL đó; không tự đổi thị trường chỉ vì IP | Không chuyển hướng |
| Người dùng chủ động chọn thị trường khác | Chuyển đến trang tương đương của thị trường mới nếu có | Điều hướng đến URL đã chọn; không dùng redirect vĩnh viễn để ghi nhớ lựa chọn cá nhân |
| Người dùng mở trang gốc và website có tín hiệu vị trí | Hiển thị gợi ý hoặc trang chọn khu vực | Thường không cần redirect tự động |
| Website cần chuyển tạm thời do bảo trì hoặc gián đoạn dịch vụ tại một khu vực | Thông báo lý do và đường quay lại; giữ lựa chọn thay thế nếu có | `302` hoặc `307` khi thực sự là tạm thời |
| Một URL cũ được thay thế vĩnh viễn bằng URL mới trong cùng thị trường | Chuyển thẳng đến URL thay thế tương đương | `301` hoặc `308` |
| Nội dung không được cung cấp tại thị trường đó | Hiển thị trạng thái và lựa chọn phù hợp; chỉ chuyển nếu có đích thay thế thực sự tương đương | Thường không redirect sang trang chủ chung |

### Không tự động ép chuyển thị trường chỉ dựa trên IP

Không nên chuyển hướng mọi URL của website sang thị trường được suy đoán từ IP. Cách làm này có thể:

- Đưa người dùng đến sai thị trường khi họ đi công tác, dùng VPN hoặc truy cập qua mạng trung gian.
- Ngăn người dùng mở trực tiếp phiên bản họ cần.
- Làm công cụ tìm kiếm khó khám phá các phiên bản khác nếu việc chuyển hướng xảy ra trước khi nội dung và liên kết thay thế được truy cập.
- Tạo trải nghiệm khó chịu khi người dùng quay lại URL đã chia sẻ nhưng liên tục bị đưa sang khu vực khác.

Nếu có lý do nghiệp vụ để chuyển hướng tại trang gốc, chỉ cân nhắc phạm vi hẹp này sau khi đã đánh giá tác động. Giữ đường dẫn đến các phiên bản khác, cho phép người dùng quay lại và bảo đảm các URL thị trường vẫn có thể được mở trực tiếp. Không chuyển hướng trình thu thập đến một nội dung khác với nội dung người dùng có thể truy cập; tránh tạo hành vi khác nhau nhằm thao túng công cụ tìm kiếm.

### Chọn redirect tạm thời hay vĩnh viễn

`301` và `308` thể hiện việc chuyển địa chỉ vĩnh viễn. Chúng phù hợp khi URL cũ thực sự được thay thế, chẳng hạn website chuẩn hóa `/vn/` thành `/vi-vn/` và không còn duy trì URL cũ. Đích đến cần tương đương về nội dung và cùng mục tiêu người dùng. Cập nhật liên kết nội bộ, sitemap và canonical để trỏ thẳng đến URL mới.

`302` và `307` thể hiện chuyển hướng tạm thời. Chúng có thể dùng khi trang tạm ngừng, thử nghiệm có kiểm soát hoặc có yêu cầu ngắn hạn. Không dùng redirect vĩnh viễn để ghi nhớ lựa chọn vị trí cá nhân, bởi lựa chọn có thể thay đổi và không phải là việc thay địa chỉ nội dung.

Khi người dùng chủ động đổi thị trường, việc điều hướng đến URL mới là kết quả của hành động chọn phiên bản. Hãy dùng URL đích tương ứng, giữ khả năng quay lại và không tạo redirect chain. Nếu URL đích không có nội dung tương đương, thông báo điều đó và đưa người dùng đến trang thay thế phù hợp.

### Tránh vòng lặp và chuỗi chuyển hướng

Ví dụ lỗi: người dùng ở Singapore mở `/vi-vn/`, máy chủ chuyển đến `/vi-sg/`; một quy tắc khác lại chuyển về `/vi-vn/` do cookie cũ. Trình duyệt có thể lặp vô hạn hoặc báo lỗi. Một lỗi khác là URL cũ chuyển qua nhiều URL trung gian trước khi đến URL chuẩn.

Để tránh lỗi:

1. Xác định một nguồn quyết định rõ ràng cho từng loại chuyển hướng.
2. Cho URL thị trường cụ thể ưu tiên cao hơn suy đoán vị trí.
3. Chỉ lưu lựa chọn sau khi người dùng xác nhận.
4. Kiểm tra cookie cũ, quy tắc ở CDN, máy chủ và ứng dụng để phát hiện xung đột.
5. Chuyển thẳng đến URL cuối cùng, tránh nhiều bước trung gian.
6. Kiểm thử cả trường hợp người dùng đổi thị trường nhiều lần, truy cập URL trực tiếp và mở liên kết đã chia sẻ.

## 6. Kết nối bộ chọn với hreflang, canonical và sitemap

Bộ chọn giúp người dùng di chuyển giữa các phiên bản. `hreflang` giúp công cụ tìm kiếm hiểu mối quan hệ giữa các trang tương đương theo ngôn ngữ hoặc khu vực. Hai cơ chế bổ trợ nhau nhưng không thay thế nhau.

Ví dụ, một nội dung có ba phiên bản:

```html
<link rel="alternate" hreflang="vi-VN"
      href="https://example.com/vi-vn/huong-dan/bao-tri/" />
<link rel="alternate" hreflang="vi-SG"
      href="https://example.com/vi-sg/huong-dan/bao-tri/" />
<link rel="alternate" hreflang="en-US"
      href="https://example.com/en-us/guides/maintenance/" />
<link rel="alternate" hreflang="x-default"
      href="https://example.com/choose-region/" />
```

Mỗi trang trong cụm cần khai báo các phiên bản tương ứng một cách nhất quán, bao gồm chính nó; các URL cần tham chiếu qua lại. Chỉ đưa vào cụm những trang thực sự tương đương về nội dung hoặc mục đích. Không gắn mọi trang chủ của các quốc gia vào cùng cụm nếu chúng không phải phiên bản thay thế của nhau.

`x-default` có thể trỏ đến trang chọn ngôn ngữ/khu vực hoặc phiên bản mặc định phù hợp với người dùng chưa có lựa chọn cụ thể. Trang này nên có liên kết rõ ràng đến các phiên bản, để người dùng và trình thu thập khám phá được cấu trúc website.

Với các phiên bản thị trường độc lập cần lập chỉ mục, mỗi trang thường nên có canonical tự tham chiếu. Không canonical tất cả phiên bản về một URL mặc định chỉ vì nội dung có nhiều phần giống nhau. Nếu một URL chỉ là bản sao trong cùng thị trường, xử lý bằng canonical hoặc redirect theo quan hệ URL đó, rồi cập nhật `hreflang` để trỏ đến URL chuẩn thích hợp.

Sitemap nên liệt kê các URL chuẩn mà website muốn được lập chỉ mục. Các liên kết trong bộ chọn, liên kết nội bộ và khai báo `hreflang` phải hướng đến URL hợp lệ, có thể thu thập, không phải URL redirect hoặc URL lỗi. Khi thay đổi cấu trúc, cập nhật đồng bộ các nguồn này để tránh tín hiệu mâu thuẫn.

## 7. Ví dụ luồng quyết định cho website đa thị trường

Giả sử website cung cấp dịch vụ tại Việt Nam và Singapore, hỗ trợ tiếng Việt ở cả hai thị trường và tiếng Anh tại Singapore. Các URL chính là:

```text
/vi-vn/
/vi-sg/
/en-sg/
/choose-region/
```

Một người dùng mở trực tiếp `/vi-vn/dich-vu/seo/` khi đang ở Singapore. Website cần giữ họ ở trang Việt Nam vì URL thể hiện lựa chọn cụ thể. Bộ chọn cho phép họ đổi sang `/vi-sg/dich-vu/seo/` hoặc `/en-sg/services/seo/` nếu muốn.

Một người dùng mới mở trang gốc `/` từ Singapore, trình duyệt ưu tiên tiếng Việt. Website có thể hiển thị gợi ý “Bạn muốn xem Tiếng Việt — Singapore hay Tiếng Việt — Việt Nam?”. Không nên mặc định chọn thị trường chỉ vì người dùng ở Singapore; họ có thể cần thông tin của Việt Nam. Nếu họ xác nhận Singapore, điều hướng đến phiên bản tương ứng và lưu lựa chọn.

Một người dùng đang xem bài hướng dẫn ở `/vi-vn/huong-dan/bao-tri/` chọn English — Singapore. Nếu có bản tương đương, đưa họ đến `/en-sg/guides/maintenance/`. Nếu không có, thông báo rằng nội dung chưa có bản dịch và đề xuất trang hướng dẫn gần nhất hoặc trang chủ phiên bản Singapore. Không tự đưa họ đến một trang không liên quan.

### Sơ đồ quyết định

```mermaid
flowchart TD
    A[Người dùng yêu cầu một URL] --> B{URL có chỉ rõ thị trường?}
    B -- Có --> C[Phục vụ đúng phiên bản URL]
    B -- Không --> D{Có lựa chọn đã xác nhận?}
    D -- Có --> E[Hiển thị gợi ý hoặc áp dụng lựa chọn tại trang gốc]
    D -- Không --> F[Hiển thị trang mặc định hoặc bộ chọn khu vực]
    E --> G{Người dùng xác nhận đổi?}
    G -- Có --> H[Điều hướng đến URL tương ứng]
    G -- Không --> I[Tiếp tục phiên bản hiện tại]
    F --> J[Người dùng chọn ngôn ngữ và thị trường]
    J --> H
    C --> K[Giữ bộ chọn để đổi bất cứ lúc nào]
    H --> K
    I --> K
```

Sơ đồ mô tả luồng trải nghiệm thông thường. Nếu doanh nghiệp có ràng buộc pháp lý hoặc điều kiện cung cấp bắt buộc theo lãnh thổ, cần xác định riêng quy tắc truy cập và thông báo cho người dùng. Không dùng sơ đồ này để bỏ qua nghĩa vụ pháp lý của từng thị trường.

## 8. Kiểm thử và đo lường sau triển khai

Trước khi phát hành, kiểm tra bộ chọn và chuyển hướng trên nhiều trạng thái người dùng:

- Truy cập trực tiếp từng URL thị trường từ IP cùng thị trường và khác thị trường.
- Truy cập bằng nhiều giá trị `Accept-Language`.
- Người dùng chưa có cookie, có lựa chọn đã lưu và có lựa chọn cũ không còn hợp lệ.
- Người dùng đổi ngôn ngữ nhưng giữ thị trường, hoặc đổi thị trường nhưng giữ ngôn ngữ.
- Trang tương đương có tồn tại và không tồn tại ở phiên bản đích.
- Trình duyệt không chạy JavaScript hoặc có thiết lập hạn chế cookie.
- Trình thu thập truy cập trực tiếp URL, tải sitemap và theo liên kết HTML.

Các chỉ số và công cụ nên theo dõi:

| Mục tiêu | Dữ liệu cần xem | Dấu hiệu cần xử lý |
|---|---|---|
| Người dùng chọn đúng phiên bản | Tỷ lệ sử dụng bộ chọn, tỷ lệ đổi lại, thoát trang sau gợi ý | Nhiều người đổi lại ngay sau khi bị chuyển sang thị trường khác |
| Các URL thị trường được lập chỉ mục | Search Console Page indexing và URL Inspection | URL địa phương bị loại do canonical khác hoặc bị chuyển hướng ngoài dự kiến |
| Trang xuất hiện ở đúng thị trường | Search Console Performance theo quốc gia, truy vấn và trang | Phiên bản sai thị trường nhận hiển thị cho truy vấn có ý định địa phương rõ ràng |
| Chuyển hướng hoạt động đúng | Log máy chủ, mã HTTP, số bước redirect và lỗi trình duyệt | Vòng lặp, redirect chain, đích 404 hoặc chuyển sang trang không tương đương |
| Nội dung phục vụ được người dùng | Chuyển đổi, tìm kiếm nội bộ, yêu cầu hỗ trợ và tỷ lệ không có hàng/dịch vụ | Người dùng đến đúng URL nhưng không thể mua hoặc sử dụng dịch vụ tại khu vực đó |

Trong Search Console, so sánh hiệu suất theo quốc gia, truy vấn và trang để xác định phiên bản nào đang nhận hiển thị. Dùng URL Inspection để xem trạng thái lập chỉ mục và canonical Google chọn. Log máy chủ giúp nhận biết trình thu thập đã yêu cầu URL nào, phản hồi redirect ra sao và có lỗi theo khu vực hay không.

Không đánh giá thành công chỉ bằng số lần người dùng được chuyển đến một thị trường. Hãy xem họ có tìm được thông tin phù hợp, tiếp tục hành trình và hoàn thành mục tiêu hay không. Một gợi ý được người dùng chấp nhận và một URL có thể truy cập trực tiếp thường tạo trải nghiệm rõ ràng hơn một cơ chế ép chuyển hướng khó đoán.

## 9. Checklist triển khai

**Thiết kế lựa chọn**

- [ ] Đã phân biệt ngôn ngữ, thị trường và vị trí hiện tại.
- [ ] Nhãn bộ chọn rõ ràng, dễ hiểu, không chỉ dùng cờ để biểu thị ngôn ngữ.
- [ ] Người dùng biết phiên bản hiện tại và có thể đổi lựa chọn bất cứ lúc nào.
- [ ] Bộ chọn dùng liên kết HTML đến URL cụ thể, hỗ trợ bàn phím và trình đọc màn hình.
- [ ] Khi đổi phiên bản, website đưa đến nội dung tương đương nếu có; nếu không, giải thích và đề xuất đích thay thế phù hợp.

**Nội dung và URL**

- [ ] Mỗi thị trường có giá trị nội dung thực tế như giá, điều kiện, hỗ trợ hoặc thông tin địa phương phù hợp.
- [ ] URL thị trường ổn định và có thể truy cập trực tiếp.
- [ ] Trang cần lập chỉ mục có canonical phù hợp; các phiên bản thay thế có `hreflang` nhất quán.
- [ ] Sitemap và liên kết nội bộ trỏ đến URL chuẩn.
- [ ] Không chỉ thay nội dung theo IP trên một URL duy nhất cho các phiên bản SEO.

**Vị trí và chuyển hướng**

- [ ] IP và `Accept-Language` chỉ là tín hiệu gợi ý, không ghi đè URL cụ thể.
- [ ] Lựa chọn đã xác nhận có thể được lưu và thay đổi.
- [ ] Không ép chuyển hướng toàn website chỉ dựa trên vị trí ước lượng.
- [ ] Chỉ dùng redirect vĩnh viễn khi URL thực sự được thay thế; chuyển tạm thời dùng mã phù hợp.
- [ ] Không có vòng lặp, chuỗi redirect dài hoặc đích chuyển hướng không liên quan.
- [ ] Các phiên bản vẫn có thể được người dùng và trình thu thập truy cập trực tiếp.

**Kiểm thử và đo lường**

- [ ] Đã kiểm tra với nhiều IP, ngôn ngữ trình duyệt, trạng thái cookie và lựa chọn người dùng.
- [ ] Đã kiểm tra URL Inspection, Page indexing, sitemap và log máy chủ.
- [ ] Đã theo dõi hiệu suất theo quốc gia, truy vấn, URL và chuyển đổi.
- [ ] Đã có cách xử lý khi một thị trường hoặc nội dung tương đương không còn khả dụng.

## Kết luận

Một website đa ngôn ngữ hiệu quả cần cho người dùng biết rõ họ đang chọn ngôn ngữ hay thị trường, cung cấp nội dung đúng với điều kiện địa phương và giữ URL phiên bản có thể truy cập độc lập. Vị trí và ngôn ngữ trình duyệt có thể giúp gợi ý, nhưng lựa chọn rõ ràng và URL cụ thể cần được ưu tiên. Dùng redirect có chủ đích, đúng phạm vi và đúng tính chất tạm thời hoặc vĩnh viễn; kết hợp bộ chọn có liên kết thật, canonical, `hreflang`, sitemap và đo lường theo thị trường để vừa hỗ trợ người dùng vừa duy trì khả năng thu thập dữ liệu và lập chỉ mục.
