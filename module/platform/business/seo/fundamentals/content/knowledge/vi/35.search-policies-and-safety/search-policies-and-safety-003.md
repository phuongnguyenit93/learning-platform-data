# Phân biệt nhồi từ khóa, ẩn chữ hoặc liên kết để thao túng với nội dung hỗ trợ tiếp cận

Trong chương **Chính sách và an toàn**, bài học này giúp nhận diện ba nhóm hành vi thường bị nhầm lẫn khi tối ưu website: nhồi từ khóa, che giấu văn bản hoặc liên kết để thao túng công cụ tìm kiếm, và ẩn/hiện nội dung có mục đích hỗ trợ trải nghiệm hoặc khả năng tiếp cận. Điểm phân biệt nằm ở mục đích, ngữ cảnh, cách người dùng có thể tiếp cận nội dung và việc nội dung có phục vụ một tác vụ thực tế hay không.

SEO_FUNDAMENTALS tập trung xây dựng chiến lược dựa trên nhu cầu tìm kiếm, chất lượng nội dung và liên kết; kiểm tra khả năng thu thập dữ liệu và lập chỉ mục; tối ưu theo thị trường; đo hiệu quả và chẩn đoán nguyên nhân sụt giảm lưu lượng tìm kiếm. Tối ưu nội dung không có nghĩa là lặp từ khóa càng nhiều càng tốt hoặc thêm một lớp văn bản chỉ để crawler đọc. Website cần giúp người dùng hiểu nội dung, điều hướng và hoàn thành tác vụ; đồng thời cung cấp cấu trúc HTML có ngữ nghĩa để công cụ tìm kiếm và công nghệ hỗ trợ hiểu được trang.

Sau bài học, bạn có thể:

- Nhận diện keyword stuffing trong nội dung, title, alt text, danh sách địa điểm và số điện thoại.
- Phân biệt hidden text/link abuse với nội dung được thu gọn hoặc hiển thị theo tương tác.
- Giải thích khi nào nội dung chỉ dành cho trình đọc màn hình là phù hợp.
- Chọn đúng HTML semantics, CSS và ARIA cho accordion, tab, tooltip, skip link và nút chỉ có biểu tượng.
- Tránh dùng display:none, visibility:hidden hoặc aria-hidden sai mục đích.
- Thiết kế liên kết có thể nhìn thấy, có tên truy cập rõ và dùng được bằng bàn phím.
- Kiểm tra nội dung trên giao diện, DOM được render và bằng công nghệ hỗ trợ.
- Audit trang có dấu hiệu nhồi từ khóa, chữ ẩn, link ẩn hoặc nội dung bị chèn trái phép.
- Xử lý manual action liên quan đến hidden text và keyword stuffing khi có thông báo.

## 1. Nguyên tắc phân biệt: phục vụ người dùng hay thao túng thứ hạng?

Google mô tả spam tìm kiếm là các kỹ thuật nhằm đánh lừa người dùng hoặc thao túng hệ thống Search để nội dung được hiển thị nổi bật hơn. Chính sách spam áp dụng cho nhiều loại kết quả, không chỉ trang văn bản. Hệ thống tự động và quy trình đánh giá thủ công có thể phát hiện vi phạm; website vi phạm có thể bị xếp hạng thấp hơn hoặc không xuất hiện trong kết quả tìm kiếm.

Đối với chủ đề này, cần phân biệt:

| Nhóm | Mục đích | Ví dụ |
|---|---|---|
| Nội dung hữu ích | Giúp người đọc hiểu, tìm hoặc thực hiện một việc | Hướng dẫn có cấu trúc, câu hỏi thường gặp, thông tin sản phẩm |
| Nội dung thu gọn hợp lệ | Giảm độ dài hiển thị nhưng cho người dùng chủ động mở | Accordion, tab, chi tiết mở rộng |
| Nội dung hỗ trợ tiếp cận | Cung cấp tên hoặc ngữ cảnh cho người dùng công nghệ hỗ trợ | Nhãn cho nút chỉ có biểu tượng, skip link |
| Nhồi từ khóa | Lặp từ khóa hoặc số liệu bất thường để tác động thứ hạng | Đoạn lặp cụm từ, danh sách thành phố không có giá trị |
| Văn bản/liên kết ẩn để thao túng | Đưa nội dung đến crawler nhưng không cho người dùng dễ nhận biết | Chữ trùng màu nền, link chỉ gắn vào dấu gạch |
| Cloaking | Cố ý cung cấp nội dung khác nhau cho crawler và người dùng để thao túng | Bot thấy danh sách từ khóa, người dùng thấy trang khác |

Không thể chỉ nhìn một thuộc tính CSS rồi kết luận có vi phạm. Cần xem nội dung được ẩn để làm gì, người dùng nào cần nó, cách kích hoạt, khả năng sử dụng bằng bàn phím và trình đọc màn hình, cũng như mức độ tương ứng giữa nội dung được crawler đọc và trải nghiệm thực tế.

### 1.1. Câu hỏi kiểm tra nhanh

Với mỗi đoạn chữ hoặc liên kết không nhìn thấy ngay, hãy hỏi:

1. Người dùng có lý do thực tế để cần thông tin này không?
2. Có nhóm người dùng cụ thể nào cần thông tin này, chẳng hạn người dùng trình đọc màn hình hoặc người điều hướng bằng bàn phím?
3. Có cơ chế rõ ràng để mở hoặc truy cập nội dung không?
4. Nội dung có liên quan trực tiếp đến chức năng hoặc chủ đề trang không?
5. Nội dung có được viết tự nhiên, không lặp từ khóa vô nghĩa không?
6. Nếu bỏ mục tiêu SEO, nội dung này vẫn có ích cho người dùng không?

Nếu câu trả lời cho các câu hỏi về mục đích và giá trị người dùng đều là không, nhưng nội dung được thêm chỉ để crawler đọc, đó là dấu hiệu rủi ro.

## 2. Nhồi từ khóa là gì?

Keyword stuffing là việc lấp đầy trang bằng từ khóa hoặc con số nhằm thao túng thứ hạng. Từ khóa thường xuất hiện thành danh sách, nhóm từ hoặc đoạn văn lặp lại thiếu tự nhiên và không có ngữ cảnh.

Nhồi từ khóa có thể xuất hiện ở:

- Nội dung chính.
- Tiêu đề trang và heading.
- Alt text của hình ảnh.
- Danh sách số điện thoại.
- Danh sách thành phố, quận, tỉnh hoặc khu vực.
- Anchor text của liên kết.
- Các khối nội dung được tạo tự động.
- Nội dung ẩn bằng CSS hoặc HTML.

Không có một tỷ lệ mật độ từ khóa cố định nào bảo đảm nội dung tuân thủ chính sách hoặc đạt thứ hạng tốt. Mật độ từ khóa không thay thế được ý định tìm kiếm, độ chính xác, tính đầy đủ và khả năng đọc.

### 2.1. Lặp cụm từ quá mức

Ví dụ không tốt:

~~~text
Máy lọc không khí tốt là máy lọc không khí phù hợp.
Nếu bạn cần máy lọc không khí, hãy chọn máy lọc không khí
chất lượng. Máy lọc không khí của chúng tôi là máy lọc
không khí cho gia đình và máy lọc không khí giá tốt.
~~~

Đoạn văn lặp cụm từ nhưng không cung cấp thêm tiêu chí lựa chọn, thông số hoặc thông tin hữu ích.

Viết tốt hơn:

~~~text
Khi chọn máy lọc không khí, hãy xem diện tích phòng,
lưu lượng khí sạch (CADR), độ ồn và chi phí thay bộ lọc.
Nếu phòng ngủ nhỏ, độ ồn ở chế độ ban đêm có thể quan trọng
hơn công suất tối đa.
~~~

Phiên bản thứ hai vẫn nhắc đến chủ đề nhưng tập trung giải quyết câu hỏi người mua cần trả lời.

### 2.2. Danh sách địa điểm không có giá trị riêng

Ví dụ không tốt:

~~~text
Dịch vụ sửa máy lạnh tại Quận 1, Quận 2, Quận 3, Quận 4,
Quận 5, Quận 6, Quận 7, Quận 8, Quận 9, Quận 10,
Quận 11, Quận 12, Bình Thạnh, Gò Vấp, Tân Bình...
~~~

Danh sách địa điểm chỉ nhằm bắt truy vấn địa phương, không cho biết doanh nghiệp có phục vụ thực tế ở từng nơi hay người dùng nhận được dịch vụ gì.

Một trang khu vực có giá trị nên cung cấp thông tin thật, chẳng hạn:

- Địa chỉ hoặc phạm vi phục vụ được xác minh.
- Thời gian hoạt động và cách đặt lịch.
- Loại dịch vụ thực sự có tại khu vực.
- Chi phí, điều kiện hoặc thời gian phục vụ nếu có dữ liệu.
- Hướng dẫn đến địa điểm hoặc thông tin giao nhận.
- Khác biệt thực tế về sản phẩm, nhân sự hoặc quy trình.

Không tạo hàng loạt trang chỉ thay tên quận/huyện nhưng phần còn lại giống nhau và dẫn người dùng về cùng một trang chung. Những trang như vậy có thể trở thành doorway pages nếu được tạo để xếp hạng cho truy vấn tương tự nhưng không cung cấp giá trị độc lập.

### 2.3. Danh sách số điện thoại không có ngữ cảnh

Việc hiển thị số điện thoại có thể cần thiết trong danh bạ, trang liên hệ hoặc trang chi nhánh. Rủi ro xuất hiện khi website chỉ liệt kê nhiều số điện thoại và từ khóa địa điểm mà không có thông tin hữu ích tương ứng.

Trang liên hệ tốt nên cho biết:

- Số điện thoại thuộc chi nhánh hoặc bộ phận nào.
- Thời gian có thể liên hệ.
- Kênh hỗ trợ phù hợp với từng nhu cầu.
- Địa chỉ và phạm vi phục vụ.
- Cách xử lý khi đường dây bận hoặc ngoài giờ.

### 2.4. Nhồi từ khóa trong title và alt text

Title và alt text cũng cần được viết tự nhiên.

Không tốt:

~~~html
<title>Máy lọc không khí, máy lọc không khí tốt,
máy lọc không khí giá rẻ, máy lọc không khí gia đình</title>

<img src="airpure.jpg"
     alt="máy lọc không khí máy lọc không khí tốt máy lọc không khí giá rẻ">
~~~

Tốt hơn:

~~~html
<title>Chọn máy lọc không khí theo diện tích phòng | Example</title>

<img src="airpure.jpg"
     alt="Máy lọc không khí AirPure A300 đặt trong phòng khách">
~~~

Title mô tả nội dung trang. Alt mô tả hình ảnh trong ngữ cảnh của trang. Nếu ảnh chỉ trang trí và không mang thông tin, có thể dùng alt rỗng để công nghệ hỗ trợ bỏ qua ảnh đó. Không dùng alt như nơi chứa từ khóa.

### 2.5. Biến thể từ khóa không làm đoạn văn hữu ích hơn

Thay một cụm từ bằng nhiều biến thể gần giống không tự động tạo ra chiều sâu:

~~~text
dịch vụ sửa máy lạnh, sửa điều hòa, sửa máy điều hòa,
sửa máy lạnh tại nhà, thợ sửa điều hòa, sửa máy lạnh nhanh...
~~~

Nếu danh sách không giải thích các dịch vụ khác nhau, điều kiện hoặc cách lựa chọn, nó không giúp người đọc ra quyết định.

Hãy dùng thuật ngữ thay thế khi chúng cần thiết để giải thích, phân biệt hoặc phản ánh cách gọi của người dùng tại từng thị trường. Không cần ép tất cả biến thể vào một đoạn.

## 3. Tối ưu từ khóa tự nhiên

Mục tiêu là giúp người đọc và công cụ tìm kiếm hiểu trang nói về điều gì, không phải đạt một con số lặp từ khóa.

### 3.1. Bắt đầu từ ý định tìm kiếm

Trước khi viết, xác định người tìm muốn:

- Tìm hiểu khái niệm.
- So sánh các lựa chọn.
- Đánh giá sản phẩm hoặc dịch vụ.
- Tìm địa điểm hoặc nhà cung cấp.
- Thực hiện giao dịch.
- Khắc phục một vấn đề.

Nội dung nên trả lời đúng nhu cầu chính và các câu hỏi liên quan hợp lý.

### 3.2. Dùng từ khóa ở vị trí có ý nghĩa

Có thể đưa chủ đề chính vào:

- Title mô tả chính xác trang.
- H1 thể hiện nội dung chính.
- Đoạn mở đầu khi phù hợp.
- Heading của các phần thực sự liên quan.
- Anchor text của liên kết nội bộ.
- Alt text khi hình ảnh cần mô tả bằng văn bản.

Không cần đặt từ khóa ở mọi heading hoặc lặp nguyên cụm trong từng đoạn.

### 3.3. Dùng thuật ngữ và từ đồng nghĩa theo ngữ cảnh

Ví dụ, một bài về máy lọc không khí có thể cần giải thích:

- CADR.
- Màng lọc HEPA.
- Diện tích phòng.
- Độ ồn.
- Tần suất thay bộ lọc.
- Chi phí vận hành.

Đây là những khái niệm liên quan đến quyết định mua hàng. Chúng làm nội dung đầy đủ hơn vì cung cấp thông tin, không phải vì tạo thêm số lần xuất hiện của từ khóa.

### 3.4. Không đặt mục tiêu mật độ từ khóa tùy ý

Tránh quy tắc kiểu:

- Từ khóa phải xuất hiện đúng 2% số từ.
- Mỗi heading phải chứa từ khóa chính.
- Mỗi ảnh phải có cùng từ khóa trong alt.
- Mỗi đoạn phải nhắc tên sản phẩm nhiều lần.

Hãy đọc nội dung thành tiếng hoặc nhờ người chưa tham gia viết đọc thử. Nếu câu văn nghe gượng, lặp hoặc không tự nhiên, sửa để thông tin rõ hơn.

## 4. Ẩn chữ hoặc liên kết để thao túng là gì?

Hidden text or link abuse là việc đặt nội dung trên trang theo cách chủ yếu nhằm thao túng công cụ tìm kiếm và khiến người dùng khó nhìn thấy.

Các ví dụ Google nêu gồm:

- Chữ trắng trên nền trắng hoặc màu chữ gần như trùng nền.
- Đặt chữ phía sau hình ảnh.
- Dùng CSS đẩy chữ ra ngoài màn hình.
- Đặt cỡ chữ hoặc độ mờ bằng 0.
- Ẩn liên kết bằng cách chỉ gắn link vào một ký tự nhỏ, chẳng hạn dấu gạch ngang giữa đoạn văn.

Ví dụ minh họa các mẫu rủi ro:

~~~html
<!-- Chữ có màu trùng với nền -->
<p style="color: white; background: white">
  từ khóa địa phương lặp lại để thao túng
</p>

<!-- Văn bản không nhìn thấy do cỡ chữ bằng 0 -->
<span style="font-size: 0">
  từ khóa không có giá trị cho người đọc
</span>

<!-- Liên kết chỉ gắn vào một ký tự nhỏ -->
<p>Thông tin sản phẩm -<a href="/target/">-</a></p>
~~~

~~~css
/* Ví dụ kỹ thuật rủi ro khi dùng để giấu nội dung SEO */
.hidden-for-ranking {
  position: absolute;
  left: -10000px;
  opacity: 0;
}
~~~

Các ví dụ trên không phải mẫu triển khai. Không dùng kỹ thuật này để đưa danh sách từ khóa hoặc liên kết không phục vụ người dùng vào trang.

### 4.1. Liên kết ẩn cũng là vấn đề

Một liên kết cần có mục đích và tên truy cập rõ ràng. Các mẫu đáng ngờ gồm:

- Link có màu trùng nền.
- Link có kích thước gần bằng 0.
- Link nằm dưới ảnh hoặc lớp phủ khiến người dùng không thể tương tác.
- Link được đặt ngoài vùng hiển thị chỉ để crawler tìm thấy.
- Link chỉ gắn vào dấu chấm, dấu gạch hoặc ký tự không mô tả đích.
- Một nhóm link từ khóa được nhúng trong widget và phân phối hàng loạt.

Không dùng liên kết vô hình để tăng số lượng anchor hoặc truyền tín hiệu xếp hạng.

### 4.2. Phân biệt với cloaking

Hidden text abuse và cloaking có thể liên quan nhưng không hoàn toàn giống nhau:

- Hidden text abuse: nội dung hoặc link được đặt trên trang nhưng khó nhìn thấy đối với người dùng.
- Cloaking: cố ý cung cấp nội dung khác nhau cho crawler và người dùng nhằm thao túng thứ hạng hoặc đánh lừa người tìm.

Ví dụ cloaking: crawler nhận một trang hướng dẫn sửa thiết bị, còn người truy cập từ kết quả tìm kiếm lại bị chuyển đến trang bán sản phẩm không liên quan.

Việc dùng JavaScript, hình ảnh hoặc giao diện động không tự động là cloaking. Vấn đề là sự khác biệt có chủ đích giữa nội dung được cung cấp cho công cụ tìm kiếm và trải nghiệm người dùng.

## 5. Nội dung ẩn hợp lệ để hỗ trợ trải nghiệm

Không phải mọi nội dung đang thu gọn hoặc không nhìn thấy ngay đều là spam. Google nêu rõ các thành phần giao diện có chức năng hiển thị/ẩn để cải thiện trải nghiệm có thể được dùng hợp lệ, gồm:

- Accordion hoặc nội dung dạng tab cho phép mở phần bổ sung.
- Slideshow chuyển đổi hình ảnh hoặc đoạn văn.
- Tooltip hiển thị thêm thông tin khi người dùng tương tác.
- Văn bản chỉ dành cho trình đọc màn hình nhằm cải thiện trải nghiệm của người dùng trình đọc màn hình.

Điều quan trọng là thành phần đó có chức năng thực, có thể sử dụng và nội dung ẩn phục vụ người dùng.

### 5.1. Accordion

Accordion giúp chia nội dung dài thành các phần có thể mở/đóng. Ví dụ:

- Câu hỏi thường gặp.
- Chi tiết bảo hành.
- Hướng dẫn khắc phục theo từng lỗi.
- Thông số kỹ thuật mở rộng.
- Điều khoản giao hàng và đổi trả.

Ví dụ dùng HTML native:

~~~html
<details>
  <summary>Máy lọc không khí cần thay bộ lọc khi nào?</summary>
  <p>
    Thời điểm thay phụ thuộc loại bộ lọc, mức sử dụng và môi trường.
    Hãy kiểm tra chỉ báo của thiết bị và hướng dẫn của nhà sản xuất.
  </p>
</details>
~~~

Người dùng có thể mở phần nội dung bằng điều khiển native của trình duyệt. Nội dung thu gọn có chủ đề rõ và có thể đọc sau khi mở.

Nếu tự xây accordion bằng button:

~~~html
<h3>
  <button type="button"
          aria-expanded="false"
          aria-controls="filter-panel">
    Khi nào cần thay bộ lọc?
  </button>
</h3>
<div id="filter-panel" hidden>
  <p>
    Kiểm tra chỉ báo thay bộ lọc và hướng dẫn của nhà sản xuất.
  </p>
</div>
~~~

JavaScript phải cập nhật aria-expanded và trạng thái hidden đồng bộ khi người dùng kích hoạt nút. Nút cần hoạt động bằng Enter hoặc Space và có trạng thái focus dễ nhận biết.

Không tạo accordion giả chỉ để chứa hàng trăm từ khóa không liên quan. Nội dung trong mỗi panel cần trả lời đúng câu hỏi mà tiêu đề panel nêu ra.

### 5.2. Tab

Tab giúp chuyển giữa các nhóm nội dung ngang hàng, ví dụ thông số của ba phiên bản sản phẩm. Một giao diện tab đúng cần:

- Có nút tab hoặc phần tử điều khiển có ngữ nghĩa phù hợp.
- Cho biết tab nào đang được chọn.
- Liên kết tab với panel tương ứng.
- Hỗ trợ điều hướng bằng bàn phím theo mẫu tương tác.
- Không để nội dung của tab không được chọn vẫn chứa phần tử focus có thể nhận focus khi panel đang ẩn.

Nếu triển khai tab theo WAI-ARIA Authoring Practices, cần tuân theo vai trò tablist, tab và tabpanel, trạng thái aria-selected, quan hệ aria-controls/aria-labelledby và hành vi phím mũi tên/Tab phù hợp.

Không cần dùng tab chỉ để giấu từ khóa. Nếu các phần nội dung không phải các lựa chọn ngang hàng, heading và accordion có thể phù hợp hơn.

### 5.3. Tooltip

Tooltip có thể giải thích thuật ngữ hoặc biểu tượng. Ví dụ, biểu tượng CADR có tooltip giải thích đây là chỉ số lưu lượng khí sạch.

Tooltip cần:

- Có thể kích hoạt bằng bàn phím hoặc focus, không chỉ hover chuột.
- Không biến mất trước khi người dùng có thể đọc.
- Có nội dung ngắn, liên quan trực tiếp đến thành phần.
- Không chứa danh sách từ khóa không liên quan.

Nếu thông tin quan trọng để hiểu nội dung hoặc hoàn thành tác vụ, nên hiển thị trực tiếp thay vì chỉ đặt trong tooltip.

### 5.4. Slideshow

Slideshow có thể hiển thị từng ảnh hoặc đoạn mô tả theo lượt. Cần có điều khiển rõ ràng, tên nút phù hợp, trạng thái focus và cơ chế tạm dừng nếu nội dung tự động chuyển có thể gây khó khăn.

Không nhồi từ khóa vào caption ẩn của từng slide. Caption nên mô tả hình ảnh hoặc nội dung thực tế của slide.

## 6. Văn bản chỉ dành cho trình đọc màn hình

Người dùng trình đọc màn hình cần tên và ngữ cảnh cho các thành phần mà người nhìn thấy có thể hiểu thông qua biểu tượng, bố cục hoặc trạng thái trực quan.

Ví dụ:

- Nút chỉ có biểu tượng kính lúp cần tên “Tìm kiếm”.
- Nút chỉ có biểu tượng giỏ hàng cần tên “Giỏ hàng”.
- Link chỉ có biểu tượng mũi tên cần mô tả đích hoặc hành động.
- Một liên kết bỏ qua phần điều hướng cần có tên rõ ràng.
- Biểu tượng trang trí không cần được đọc thành tiếng.

Google nêu rõ văn bản chỉ dành cho trình đọc màn hình và nhằm cải thiện trải nghiệm cho người dùng trình đọc màn hình không vi phạm chính sách hidden text. Đây là ngoại lệ phục vụ khả năng tiếp cận, không phải cách thêm từ khóa ẩn.

### 6.1. Ưu tiên tên truy cập trực tiếp khi phù hợp

Với nút chỉ có biểu tượng, có thể dùng aria-label:

~~~html
<button type="button" aria-label="Mở giỏ hàng">
  <svg aria-hidden="true" focusable="false"
       viewBox="0 0 24 24">
    <!-- Biểu tượng giỏ hàng -->
  </svg>
</button>
~~~

Trong ví dụ:

- Nút có tên truy cập là “Mở giỏ hàng”.
- SVG chỉ mang tính trang trí nên được ẩn khỏi cây trợ năng.
- Nút vẫn nhìn thấy và có thể nhận focus.

Không đặt aria-hidden=true lên chính nút hoặc phần tử chứa nội dung cần được đọc.

Nếu nút hoặc liên kết đã có chữ hiển thị, ưu tiên dùng chính nội dung đó làm tên truy cập. Tránh đặt aria-label khác nghĩa với chữ người nhìn thấy; người dùng điều khiển bằng giọng nói có thể tìm thành phần theo nhãn hiển thị và không kích hoạt được nếu tên truy cập bị thay bằng cụm từ khác.

### 6.2. Dùng văn bản visually-hidden cho nhãn cần thiết

Một số trường hợp cần văn bản thật trong DOM, chẳng hạn tên link bên cạnh biểu tượng:

~~~html
<a href="/cart/" class="icon-link">
  <svg aria-hidden="true" focusable="false"
       viewBox="0 0 24 24">
    <!-- Biểu tượng giỏ hàng -->
  </svg>
  <span class="visually-hidden">Giỏ hàng</span>
</a>
~~~

CSS có thể làm nhãn không chiếm chỗ hiển thị nhưng vẫn có thể được công nghệ hỗ trợ đọc:

~~~css
.visually-hidden {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}
~~~

Chỉ dùng kỹ thuật này cho nội dung ngắn, có chức năng truy cập rõ ràng như tên nút, tên liên kết hoặc hướng dẫn cần thiết. Không dùng class này để chứa đoạn văn dài, danh sách địa điểm, từ khóa lặp hoặc liên kết SEO không có chức năng với người dùng.

### 6.3. Skip link có thể ẩn cho đến khi được focus

Skip link giúp người dùng bàn phím bỏ qua menu lặp lại để đi thẳng đến nội dung chính. Nó có thể nằm ngoài vùng nhìn thấy khi chưa focus và xuất hiện khi người dùng nhấn Tab:

~~~html
<a class="skip-link" href="#main-content">
  Bỏ qua điều hướng, đến nội dung chính
</a>

<nav aria-label="Điều hướng chính">
  <!-- Các liên kết điều hướng -->
</nav>

<main id="main-content">
  <h1>Hướng dẫn sử dụng thiết bị</h1>
</main>
~~~

~~~css
.skip-link {
  position: absolute;
  left: 1rem;
  top: 1rem;
  transform: translateY(-200%);
  z-index: 1000;
}

.skip-link:focus {
  transform: translateY(0);
}
~~~

Đây là nội dung hỗ trợ thao tác bàn phím. Khi focus, người dùng nhìn thấy và có thể kích hoạt nó. Không dùng kỹ thuật tương tự để đẩy nội dung SEO ra ngoài màn hình vĩnh viễn.

### 6.4. Nội dung visually-hidden không phải kho từ khóa

Một nhãn ngắn như “Tìm kiếm” cung cấp tên cho nút kính lúp. Một đoạn 200 từ lặp tên sản phẩm, địa điểm và từ khóa không tạo thêm tên truy cập hoặc ngữ cảnh cần thiết.

Nếu người dùng trình đọc màn hình không cần đọc nội dung đó để hiểu giao diện hoặc hoàn thành tác vụ, không nên đặt nó trong vùng visually-hidden.

## 7. Hiểu đúng display:none, visibility:hidden và aria-hidden

Các cơ chế ẩn khác nhau có ảnh hưởng khác nhau đến giao diện và cây trợ năng.

| Cơ chế | Hiển thị trực quan | Thường có trong accessibility tree? | Dùng khi nào |
|---|---|---|---|
| display:none | Không | Không | Panel thực sự đang đóng và không cần được đọc/focus |
| visibility:hidden | Không | Không | Thành phần tạm ẩn khỏi cả người nhìn và công nghệ hỗ trợ |
| hidden | Không | Không | Nội dung chưa được hiển thị theo trạng thái giao diện |
| aria-hidden=true | Có thể vẫn nhìn thấy | Không | Ẩn nội dung trang trí hoặc trùng lặp khỏi công nghệ hỗ trợ khi có nội dung tương đương |
| visually-hidden CSS | Không nhìn thấy trực quan | Có | Nhãn hoặc hướng dẫn ngắn dành cho công nghệ hỗ trợ |
| opacity:0 | Trong suốt | Có thể vẫn có | Không dùng để giấu nội dung SEO; có thể tạo thành phần vô hình nhưng vẫn tương tác được |

### 7.1. display:none và visibility:hidden

Hai thuộc tính này thường làm nội dung không được đọc bởi trình đọc màn hình. Với panel accordion đang đóng, đó có thể là hành vi đúng nếu người dùng có thể mở panel bằng điều khiển truy cập được.

Không dùng display:none cho nhãn mà bạn muốn trình đọc màn hình đọc. Nếu mục đích là cung cấp tên cho nút biểu tượng, dùng aria-label hoặc một nhãn visually-hidden phù hợp.

### 7.2. aria-hidden=true

aria-hidden=true loại phần tử và toàn bộ phần tử con khỏi accessibility tree. Thuộc tính này không làm phần tử biến mất về mặt thị giác.

Trường hợp phù hợp:

- SVG trang trí bên trong nút đã có tên truy cập.
- Biểu tượng lặp lại thông tin đã có trong văn bản.
- Nội dung thị giác dư thừa mà ý nghĩa tương đương đã được cung cấp cho công nghệ hỗ trợ.

Trường hợp không phù hợp:

- Đặt aria-hidden=true lên nút hoặc link đang cần được đọc.
- Đặt lên phần tử cha chứa nội dung và điều khiển quan trọng.
- Dùng để giấu từ khóa khỏi trình đọc màn hình nhưng vẫn muốn crawler đọc.
- Ẩn một liên kết đang nhận focus mà người dùng không thể biết nó ở đâu.

### 7.3. Không dùng aria-label để nhồi từ khóa

aria-label cần đặt tên ngắn gọn, đúng chức năng. Không dùng chuỗi kiểu:

~~~html
<button aria-label="máy lọc không khí giá rẻ máy lọc tốt
máy lọc không khí chính hãng mua máy lọc ngay">
  <svg aria-hidden="true"></svg>
</button>
~~~

Tên truy cập cần cho người dùng biết nút làm gì, ví dụ “Tìm kiếm sản phẩm”. Đưa từ khóa vào aria-label mà không mô tả chức năng sẽ làm trải nghiệm đọc màn hình tệ hơn và không phải cách tối ưu SEO.

## 8. Thiết kế liên kết vừa dễ hiểu vừa truy cập được

Một link tốt cần có đích rõ ràng, tên có ý nghĩa và trạng thái tương tác dễ nhận biết.

### 8.1. Dùng thẻ anchor với href thật

Ví dụ:

~~~html
<a href="/guides/choose-air-purifier/">
  Hướng dẫn chọn máy lọc không khí
</a>
~~~

Link này:

- Có đích điều hướng cụ thể.
- Có tên mô tả.
- Có thể được crawler khám phá.
- Có thể được người dùng bàn phím kích hoạt.
- Có thể được trình đọc màn hình nhận diện là liên kết.

Không thay link bằng một phần tử div hoặc span chỉ có sự kiện click nếu mục tiêu thực tế là điều hướng.

### 8.2. Link chỉ có biểu tượng

Nếu thiết kế cần icon-only link, cung cấp accessible name:

~~~html
<a href="/contact/" aria-label="Liên hệ với chúng tôi">
  <svg aria-hidden="true" focusable="false">
    <!-- Biểu tượng liên hệ -->
  </svg>
</a>
~~~

Nếu có thể, hiển thị nhãn bằng chữ bên cạnh biểu tượng để tất cả người dùng đều dễ hiểu hơn.

### 8.3. Duy trì focus indicator

Người dùng bàn phím cần biết phần tử nào đang được focus. Không xóa outline hoặc trạng thái focus mà không cung cấp chỉ báo thay thế đủ rõ.

~~~css
a:focus-visible,
button:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}
~~~

Kiểm tra màu và độ tương phản trong giao diện thực tế. Link không nên chỉ khác biệt bằng một màu khó phân biệt; có thể dùng gạch chân hoặc dấu hiệu trực quan bổ sung.

### 8.4. Không dùng anchor vô hình hoặc anchor text lặp

Không:

- Đặt link vào ký tự không mang ý nghĩa.
- Tạo link cùng màu nền.
- Dùng anchor text chứa chuỗi từ khóa lặp.
- Đặt link trong nội dung không liên quan chỉ để truyền tín hiệu.

Hãy viết anchor mô tả đúng trang đích và đặt trong câu có ngữ cảnh.

## 9. Bảng phân biệt các tình huống thường gặp

| Tình huống | Đánh giá | Vì sao |
|---|---|---|
| FAQ accordion có nút mở và nội dung trả lời liên quan | Phù hợp | Người dùng chủ động mở để xem nội dung |
| Tab thông số có điều khiển bàn phím | Phù hợp | Nội dung được tổ chức theo giao diện tương tác |
| Tooltip giải thích thuật ngữ khi focus/hover | Phù hợp | Cung cấp ngữ cảnh bổ sung |
| Nhãn “Giỏ hàng” visually-hidden cho icon-only link | Phù hợp | Cung cấp tên truy cập |
| Skip link xuất hiện khi nhấn Tab | Phù hợp | Giúp bỏ qua khối điều hướng lặp |
| Danh sách 50 thành phố ẩn ngoài màn hình để xếp hạng | Vi phạm/rủi ro cao | Không phục vụ người dùng và nhằm thao túng |
| Chữ trắng trên nền trắng lặp từ khóa | Vi phạm/rủi ro cao | Người dùng khó thấy nhưng crawler có thể đọc |
| Link chỉ gắn vào dấu gạch ngang | Vi phạm/rủi ro cao | Liên kết bị che giấu và không có tên rõ |
| aria-label dài chứa nhiều biến thể từ khóa | Sai mục đích | Tên truy cập không còn mô tả chức năng |
| Panel tab không chọn dùng display:none, có thể mở bằng bàn phím | Phù hợp | Trạng thái ẩn là một phần của giao diện |
| Đoạn văn chỉ dành cho crawler và không có tác vụ người dùng | Vi phạm/rủi ro cao | Nội dung được thêm để thao túng |
| Nội dung hiển thị cho bot khác với người dùng | Cloaking/rủi ro cao | Cung cấp trải nghiệm khác nhau có chủ đích |

## 10. Kiểm tra nội dung trên trang và trong DOM

Một trang có thể nhìn bình thường nhưng vẫn chứa nội dung bị chèn bằng CSS, JavaScript, plugin hoặc mã độc. Cần kiểm tra nhiều lớp.

### 10.1. Kiểm tra trực quan

- Mở trang ở kích thước desktop và mobile.
- Chọn toàn bộ văn bản bằng Ctrl+A hoặc Command+A để phát hiện chữ trùng màu nền.
- Kiểm tra vùng có ảnh hoặc lớp phủ để phát hiện chữ nằm phía sau.
- Xem các phần tử có font-size rất nhỏ, opacity bằng 0 hoặc vị trí ngoài màn hình.
- Kiểm tra footer, sidebar, widget, menu và mẫu trang dùng chung.
- Kiểm tra các trang địa phương có danh sách địa điểm lặp bất thường.

### 10.2. Kiểm tra CSS và DOM

Trong DevTools:

- Tìm phần tử có position absolute/fixed và tọa độ nằm ngoài viewport.
- Tìm font-size bằng 0 hoặc giá trị bất thường.
- Tìm opacity bằng 0.
- Kiểm tra màu chữ và màu nền.
- Kiểm tra width/height gần bằng 0, overflow hidden hoặc clip.
- Kiểm tra phần tử bị che bởi ảnh hoặc lớp phủ.
- Tìm link không có tên truy cập.
- Kiểm tra aria-hidden trên phần tử tương tác hoặc phần tử cha.

Không kết luận vi phạm chỉ từ một thuộc tính. Ví dụ, phần tử position absolute có thể là menu, dialog hoặc nhãn hỗ trợ tiếp cận. Hãy kiểm tra vai trò và hành vi thực tế.

### 10.3. So sánh nội dung crawler và người dùng

Trong Search Console, dùng URL Inspection để xem Google đã crawl/render URL ra sao. So sánh nội dung đó với trang mà người dùng nhìn thấy.

Kiểm tra:

- Nội dung chính có giống nhau không?
- Có đoạn từ khóa chỉ xuất hiện trong bản render cho crawler không?
- Có link chỉ xuất hiện trong DOM nhưng người dùng không thể nhìn hoặc kích hoạt không?
- JavaScript có thêm nội dung theo user-agent hoặc điều kiện truy cập không?
- Có redirect khác nhau theo referrer, user-agent hoặc IP không?

Sự khác biệt do trạng thái tương tác hợp lệ, consent, đăng nhập hoặc nội dung cá nhân hóa không tự động là cloaking. Cần xem mục đích và việc người dùng có thể tiếp cận nội dung theo điều kiện thực tế hay không.

## 11. Kiểm tra khả năng tiếp cận

SEO và accessibility có nhiều điểm giao nhau: HTML có ngữ nghĩa, liên kết rõ ràng, nội dung dễ hiểu và giao diện có thể sử dụng bằng nhiều cách điều khiển.

### 11.1. Kiểm tra bằng bàn phím

Chỉ dùng bàn phím:

1. Nhấn Tab để đi qua các link và nút.
2. Quan sát focus indicator.
3. Dùng Enter để kích hoạt link.
4. Dùng Enter hoặc Space cho button.
5. Mở và đóng accordion.
6. Điều hướng các tab theo mẫu bàn phím đã chọn.
7. Kiểm tra skip link.
8. Bảo đảm focus không rơi vào phần tử đang ẩn.

### 11.2. Kiểm tra bằng trình đọc màn hình

Có thể kiểm tra với NVDA, VoiceOver hoặc TalkBack tùy hệ điều hành và thiết bị.

Nghe thử:

- Tên trang và heading.
- Tên link và nút.
- Trạng thái expanded/collapsed của accordion.
- Tab được chọn và panel tương ứng.
- Tên trường form và thông báo lỗi.
- Văn bản thay thế của hình ảnh.
- Nội dung visually-hidden có đúng chức năng và không lặp dư thừa.

### 11.3. Kiểm tra hiển thị và zoom

- Tăng zoom trình duyệt.
- Dùng chế độ tương phản cao nếu có.
- Kiểm tra nội dung khi CSS bị ghi đè.
- Kiểm tra bố cục ở màn hình hẹp.
- Đảm bảo text không bị cắt hoặc che.
- Đảm bảo focus không bị lớp sticky header che khuất.

### 11.4. Dùng công cụ tự động như một lớp hỗ trợ

Có thể dùng Lighthouse, axe hoặc các công cụ audit accessibility để phát hiện một số lỗi:

- Thiếu accessible name.
- Sai cấu trúc heading.
- Thiếu label cho form.
- Tương phản màu không đạt.
- ARIA không hợp lệ.
- Một số vấn đề về cấu trúc và trạng thái tương tác.

Không công cụ tự động nào thay thế được kiểm tra bàn phím và trình đọc màn hình. Một trang có điểm tự động cao vẫn có thể có trải nghiệm khó sử dụng.

## 12. Audit nhồi từ khóa

### Bước 1: Chọn phạm vi

Ưu tiên:

- Trang có lượng impression lớn nhưng nội dung bất thường.
- Trang địa phương tạo hàng loạt.
- Trang danh mục có nhiều đoạn lặp.
- Trang sản phẩm có title/alt text dài bất thường.
- Trang mới xuất hiện sau khi cài plugin hoặc thay template.

### Bước 2: Tìm mẫu lặp

Kiểm tra:

- Một cụm từ lặp nhiều lần trong cùng đoạn.
- Danh sách thành phố hoặc số điện thoại thiếu thông tin hữu ích.
- Title lặp nhiều biến thể từ khóa.
- Alt text không mô tả ảnh.
- Anchor text giống nhau bất thường.
- Nội dung chỉ có tên địa điểm và lời kêu gọi chung chung.

### Bước 3: Đánh giá theo ý định người tìm

Với mỗi đoạn, hỏi:

- Người dùng đang tìm câu trả lời nào?
- Đoạn này có giúp họ ra quyết định không?
- Có dữ kiện hoặc hướng dẫn cụ thể không?
- Có thể bỏ đoạn mà trang vẫn rõ hơn không?

### Bước 4: Viết lại

- Giữ lại thuật ngữ cần thiết.
- Xóa câu lặp và danh sách không có giá trị.
- Bổ sung dữ liệu hoặc hướng dẫn thực tế khi có nguồn.
- Chia trang theo nhu cầu khác nhau nếu mỗi trang có giá trị riêng.
- Hợp nhất trang mỏng hoặc trùng lặp khi phù hợp.

### Bước 5: Kiểm tra template

Nếu cùng một đoạn lặp trên hàng trăm URL, sửa nguồn template hoặc dữ liệu CMS. Không chỉ chỉnh từng trang thủ công rồi để lỗi tiếp tục sinh ra.

## 13. Audit hidden text và hidden links

### Bước 1: Tìm vùng nghi ngờ

- Header/footer.
- Widget.
- Thành phần được tải bằng JavaScript.
- Nội dung do plugin chèn.
- Các trang địa phương.
- Thành phần có style inline.
- Các trang vừa bị thay đổi template.

### Bước 2: Kiểm tra mục đích

- Nội dung có nhãn hoặc điều khiển cho người dùng không?
- Có người dùng cụ thể cần nội dung đó không?
- Nội dung có tương ứng với chức năng của thành phần không?
- Người dùng bàn phím có thể truy cập không?
- Trình đọc màn hình có nhận đúng nội dung không?

### Bước 3: Phân loại

- Giữ lại nội dung hỗ trợ tiếp cận đúng mục đích.
- Sửa giao diện nếu nội dung hữu ích nhưng khó nhìn.
- Sửa semantics/ARIA nếu nội dung có ích nhưng không thể truy cập.
- Xóa nội dung chỉ nhằm thao túng.
- Xóa hoặc sửa link ẩn không có chức năng cho người dùng.

### Bước 4: Kiểm tra link

- Link có href hợp lệ không?
- Có tên truy cập không?
- Có thể nhận focus và kích hoạt không?
- Có chỉ báo focus không?
- Đích link có đúng với văn bản không?
- Có bị lớp phủ chặn tương tác không?

### Bước 5: Kiểm tra bảo mật

Nếu nội dung ẩn xuất hiện bất ngờ:

- Kiểm tra tài khoản CMS và quyền truy cập.
- Kiểm tra plugin/theme mới cài hoặc vừa cập nhật.
- Kiểm tra file template và script bên thứ ba.
- Tìm mã lạ trong header/footer hoặc widget.
- Kiểm tra tài khoản quản trị và log thay đổi.
- Cập nhật phần mềm, đổi thông tin xác thực bị lộ và vá lỗ hổng.

Hidden text/link có thể là dấu hiệu website bị chèn nội dung trái phép. Không mặc định mọi trường hợp đều do đội SEO cố ý thêm.

## 14. Xử lý manual action liên quan đến hidden text và keyword stuffing

Google Search Console có Manual Actions report để xem các hành động thủ công. Một manual action có thể ảnh hưởng một phần hoặc toàn bộ website.

Nếu nhận thông báo “Hidden text and/or keyword stuffing”, hãy làm theo quy trình:

1. Mở Manual Actions report và đọc mô tả, phạm vi URL bị ảnh hưởng.
2. Dùng URL Inspection để xem nội dung crawler nhận được.
3. So sánh với trang người dùng nhìn thấy.
4. Chọn toàn bộ văn bản để tìm chữ trùng hoặc gần trùng màu nền.
5. Kiểm tra CSS positioning, font-size, opacity và các vùng bị che.
6. Kiểm tra title và alt text có lặp từ khóa bất thường không.
7. Kiểm tra các danh sách địa điểm, số điện thoại và đoạn văn lặp không có ngữ cảnh.
8. Sửa tất cả trang bị ảnh hưởng và nguồn template tạo ra lỗi.
9. Kiểm tra lại bằng crawler, trình duyệt và công nghệ hỗ trợ.
10. Khi mọi lỗi đã được xử lý, gửi Request Review trong báo cáo và mô tả cụ thể việc đã sửa.

Không gửi yêu cầu xem xét khi mới sửa một vài URL nếu cùng lỗi còn tồn tại trên các trang khác trong phạm vi bị ảnh hưởng. Google yêu cầu khắc phục các trang vi phạm được liệt kê trước khi yêu cầu review.

### 14.1. Manual action và thuật toán là hai trường hợp khác nhau

- Manual action được thông báo trong Search Console khi có người đánh giá xác định vi phạm.
- Hệ thống tự động có thể xử lý spam mà không có thông báo manual action.
- Không có manual action không chứng minh website hoàn toàn không có vấn đề.
- Sụt giảm traffic không tự động chứng minh có manual action.

Nếu không có thông báo, vẫn cần kiểm tra nội dung, kỹ thuật, nhu cầu tìm kiếm và thay đổi SERP trước khi kết luận.

## 15. Ví dụ thực hành: trang dịch vụ sửa máy lạnh

Một doanh nghiệp có trang dịch vụ sửa máy lạnh tại Thành phố Hồ Chí Minh. Đội nội dung phát hiện trang có:

- Đoạn văn lặp cụm “sửa máy lạnh tại nhà” nhiều lần.
- Danh sách hơn 20 quận/huyện nhưng không có thông tin về phạm vi phục vụ.
- Một đoạn chữ trắng trên nền trắng liệt kê các từ khóa.
- Link chỉ gắn vào dấu gạch ngang trong một đoạn.
- Nút gọi điện chỉ có biểu tượng điện thoại, không có tên truy cập.
- Accordion FAQ về chi phí, thời gian và bảo hành.
- Skip link xuất hiện khi người dùng nhấn Tab.

### 15.1. Phân loại

| Thành phần | Phân loại | Hành động |
|---|---|---|
| Đoạn lặp cụm từ | Nhồi từ khóa | Viết lại theo câu hỏi và thông tin dịch vụ |
| Danh sách quận/huyện không có giá trị | Nhồi từ khóa hoặc doorway risk | Xác minh vùng phục vụ và bổ sung thông tin thật |
| Chữ trắng trên nền trắng | Hidden text abuse | Xóa nội dung thao túng |
| Link gắn vào dấu gạch | Hidden link abuse | Xóa link hoặc thay bằng link rõ ràng |
| Nút gọi điện chỉ có icon | Vấn đề accessible name | Thêm aria-label hoặc nhãn visually-hidden |
| FAQ accordion | Giao diện thu gọn hợp lệ nếu truy cập được | Giữ lại và kiểm tra bàn phím/trình đọc màn hình |
| Skip link hiện khi focus | Hỗ trợ tiếp cận | Giữ lại và kiểm tra đích liên kết |

### 15.2. Viết lại nội dung địa phương

Thay vì liệt kê mọi quận, trang có thể viết:

~~~text
Đội kỹ thuật hiện nhận lịch sửa máy lạnh tại các khu vực
Quận 1, Quận 3, Bình Thạnh và Tân Bình. Lịch phục vụ phụ
thuộc tuyến di chuyển và tình trạng linh kiện. Khi đặt lịch,
khách hàng có thể cung cấp loại máy, dấu hiệu lỗi và địa chỉ
để nhân viên xác nhận thời gian dự kiến.
~~~

Chỉ công bố khu vực mà doanh nghiệp thực sự phục vụ. Nếu có thông tin riêng cho từng khu vực như thời gian dự kiến hoặc điểm tiếp nhận, trình bày dựa trên dữ liệu đã xác minh.

### 15.3. Sửa nút gọi điện

~~~html
<a href="tel:+842812345678" aria-label="Gọi cho bộ phận đặt lịch">
  <svg aria-hidden="true" focusable="false">
    <!-- Biểu tượng điện thoại -->
  </svg>
</a>
~~~

Nếu thiết kế cho phép, hiển thị số điện thoại và nhãn “Gọi đặt lịch” bên cạnh icon để người dùng dễ nhận biết hơn.

### 15.4. Kiểm tra sau sửa

- Đọc trang trên desktop và mobile.
- Dùng Ctrl+A để kiểm tra chữ ẩn.
- Dùng DevTools tìm CSS bất thường.
- Tab qua nút gọi điện, link và skip link.
- Mở/đóng FAQ bằng bàn phím.
- Dùng trình đọc màn hình nghe tên nút và trạng thái accordion.
- Dùng URL Inspection so sánh bản crawler render.
- Kiểm tra title và alt text.

## 16. Checklist kiểm tra nội dung và khả năng tiếp cận

### Nội dung và từ khóa

- [ ] Nội dung trả lời ý định tìm kiếm chính.
- [ ] Không lặp cụm từ một cách gượng ép.
- [ ] Không có danh sách địa điểm hoặc số điện thoại thiếu giá trị.
- [ ] Title mô tả chính xác nội dung.
- [ ] Heading có cấu trúc hợp lý.
- [ ] Alt text mô tả ảnh thay vì nhồi từ khóa.
- [ ] Trang địa phương có thông tin thật và khác biệt có ích.

### Nội dung ẩn

- [ ] Không có chữ trùng màu nền.
- [ ] Không có nội dung đặt ngoài màn hình chỉ để crawler đọc.
- [ ] Không có chữ cỡ 0 hoặc opacity 0 nhằm thao túng.
- [ ] Không có link chỉ gắn vào ký tự nhỏ hoặc vô nghĩa.
- [ ] Nội dung thu gọn có điều khiển mở rõ ràng.
- [ ] Nội dung ẩn có mục đích UX/accessibility cụ thể.

### Khả năng tiếp cận

- [ ] Nút và link có accessible name.
- [ ] Có thể điều hướng bằng bàn phím.
- [ ] Focus indicator dễ nhận biết.
- [ ] Accordion có trạng thái mở/đóng rõ.
- [ ] Tab có trạng thái và bàn phím phù hợp.
- [ ] Tooltip có thể truy cập bằng focus.
- [ ] Skip link hoạt động.
- [ ] aria-hidden chỉ dùng cho nội dung trang trí hoặc dư thừa phù hợp.
- [ ] Nội dung visually-hidden chỉ dùng cho nhãn/hướng dẫn cần thiết.
- [ ] Trình đọc màn hình không nghe nội dung lặp hoặc vô nghĩa.

### Kiểm tra kỹ thuật và vận hành

- [ ] Đã kiểm tra DOM và CSS.
- [ ] Đã so sánh giao diện với URL Inspection khi cần.
- [ ] Đã kiểm tra template và plugin.
- [ ] Đã rà soát nội dung do người dùng hoặc bên thứ ba chèn.
- [ ] Đã kiểm tra Manual Actions report.
- [ ] Có quy trình sửa toàn bộ URL cùng mẫu lỗi.
- [ ] Có kiểm tra bảo mật khi nội dung ẩn xuất hiện bất thường.

## 17. Bài tập tự kiểm tra

Một website bán thiết bị gia dụng có trang sản phẩm và hướng dẫn sử dụng. Khi audit, bạn phát hiện:

1. Trang sản phẩm lặp tên sản phẩm trong nhiều câu nhưng không bổ sung thông tin.
2. Ảnh sản phẩm có alt mô tả đúng góc chụp và model.
3. Một nút chỉ có biểu tượng kính lúp, không có accessible name.
4. Một phần FAQ dùng accordion có thể mở bằng Enter và Space.
5. Một đoạn chữ cùng màu với nền liệt kê 40 từ khóa địa phương.
6. Một link chỉ gắn vào ký tự dấu chấm.
7. Một skip link được ẩn khi không focus và hiện ra khi người dùng nhấn Tab.
8. Một panel tab chưa chọn dùng display:none và không thể nhận focus khi đang ẩn.
9. Một phần tử trang trí SVG trong nút có aria-hidden=true.
10. Một nhóm nội dung chỉ được thêm khi crawler truy cập, không xuất hiện với người dùng.

**Yêu cầu:**

1. Phân loại từng trường hợp thành nội dung hữu ích, hỗ trợ tiếp cận, giao diện tương tác hợp lệ hoặc dấu hiệu thao túng.
2. Nêu hành động cần thực hiện với từng lỗi.
3. Giải thích vì sao display:none có thể phù hợp với panel tab chưa chọn.
4. Giải thích vì sao aria-hidden=true phù hợp với SVG trang trí nhưng không phù hợp với nút cần được đọc.
5. Lập kế hoạch kiểm tra bằng bàn phím và trình đọc màn hình.
6. Nêu các bước xử lý nếu Search Console có manual action hidden text/keyword stuffing.

**Gợi ý tự đối chiếu:**

- Trường hợp 1: cần viết lại để tự nhiên và có thông tin thực chất.
- Trường hợp 2: giữ nếu alt mô tả chính xác hình ảnh và phù hợp ngữ cảnh.
- Trường hợp 3: thêm accessible name như “Tìm kiếm sản phẩm”.
- Trường hợp 4: có thể giữ nếu trạng thái và bàn phím được triển khai đúng.
- Trường hợp 5: xóa nội dung thao túng.
- Trường hợp 6: xóa hoặc thay bằng link có tên mô tả rõ.
- Trường hợp 7: giữ nếu skip link xuất hiện khi focus và dẫn đến main content.
- Trường hợp 8: phù hợp với panel không được chọn nếu tab có thể điều khiển bằng bàn phím và panel không nhận focus khi ẩn.
- Trường hợp 9: giữ nếu SVG chỉ trang trí và nút đã có tên truy cập riêng.
- Trường hợp 10: kiểm tra cloaking hoặc content injection; nội dung không được thay đổi theo user-agent nhằm thao túng.
- Nếu có manual action, sửa toàn bộ URL bị ảnh hưởng, xác minh lại rồi mới gửi Request Review.

### Câu hỏi củng cố

**Câu 1.** Nhồi từ khóa được xác định bằng mật độ từ khóa vượt một tỷ lệ cố định phải không?

**Gợi ý trả lời:** Không. Vấn đề là lặp từ hoặc số liệu bất thường, thiếu ngữ cảnh và nhằm thao túng thứ hạng. Không có một tỷ lệ mật độ cố định bảo đảm tuân thủ.

**Câu 2.** Mọi nội dung accordion đều là hidden text abuse phải không?

**Gợi ý trả lời:** Không. Accordion là mẫu giao diện hợp lệ khi người dùng có thể mở nội dung và nội dung phục vụ nhu cầu thực.

**Câu 3.** Vì sao văn bản chỉ dành cho trình đọc màn hình có thể hợp lệ?

**Gợi ý trả lời:** Nó cung cấp tên hoặc ngữ cảnh cần thiết cho người dùng công nghệ hỗ trợ, ví dụ nhãn nút chỉ có biểu tượng.

**Câu 4.** Có nên dùng aria-hidden=true để giấu một đoạn từ khóa khỏi người dùng trình đọc màn hình?

**Gợi ý trả lời:** Không. Thuộc tính này loại nội dung khỏi accessibility tree và không phải cách che nội dung SEO. Nội dung cần có giá trị thực hoặc cần được xóa.

**Câu 5.** display:none có làm nội dung không được đọc bởi trình đọc màn hình không?

**Gợi ý trả lời:** Thông thường có. Nó phù hợp với panel thực sự đang đóng nếu người dùng có thể mở panel bằng điều khiển truy cập được.

**Câu 6.** Khi nào cần kiểm tra Manual Actions report?

**Gợi ý trả lời:** Khi nghi ngờ có hành động thủ công hoặc nhận thông báo trong Search Console. Không có manual action không chứng minh mọi nội dung đều tuân thủ.

## 18. Nguồn tham khảo

- **Google Search Central – Spam policies for Google Web Search:** https://developers.google.com/search/docs/essentials/spam-policies — định nghĩa hidden text/link abuse, keyword stuffing, cloaking và các ngoại lệ cho nội dung giao diện phục vụ người dùng.
- **Google Search Console Help – Manual actions report:** https://support.google.com/webmasters/answer/9044175 — cách kiểm tra, sửa và gửi yêu cầu xem xét cho manual action hidden text and/or keyword stuffing.
- **W3C WAI – Accordion Pattern:** https://www.w3.org/WAI/ARIA/apg/patterns/accordion/ — cấu trúc, trạng thái và thao tác bàn phím cho accordion.
- **W3C WAI – Tabs Pattern:** https://www.w3.org/WAI/ARIA/apg/patterns/tabs/ — cấu trúc tablist, tab, tabpanel và keyboard interaction.
- **W3C – Web Content Accessibility Guidelines (WCAG) 2.2:** https://www.w3.org/TR/WCAG22/ — tiêu chí về keyboard accessibility, focus, name/role/value và nội dung có thể nhận biết.
- **W3C – WAI-ARIA:** https://www.w3.org/TR/wai-aria/ — vai trò, trạng thái và thuộc tính dùng để truyền đạt ngữ nghĩa cho công nghệ hỗ trợ.
- **MDN – CSS and JavaScript accessibility best practices:** https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Accessibility/CSS_and_JavaScript — cách ẩn/hiện nội dung và tác động của display:none, visibility:hidden đối với trình đọc màn hình.

Google Search policy giải thích ranh giới giữa nội dung ẩn để thao túng và nội dung ẩn/hiện phục vụ trải nghiệm. W3C và MDN giải thích cách triển khai giao diện có thể tiếp cận. Hai nhóm hướng dẫn bổ sung cho nhau: một kỹ thuật CSS có thể hợp lệ về mặt giao diện nhưng vẫn bị dùng sai mục đích nếu nội dung được thêm chỉ để thao túng Search.

## Kết luận

Nhồi từ khóa và ẩn chữ/liên kết để thao túng đều đặt mục tiêu xếp hạng lên trên nhu cầu của người đọc. Hãy viết nội dung tự nhiên theo ý định tìm kiếm, tránh danh sách địa điểm hoặc số điện thoại không có giá trị, không giấu từ khóa và không tạo liên kết vô hình. Nội dung thu gọn như accordion, tab, slideshow, tooltip và nhãn dành cho trình đọc màn hình có thể được sử dụng khi chúng giải quyết nhu cầu thực, có điều khiển rõ và hoạt động với công nghệ hỗ trợ. Dùng HTML có ngữ nghĩa, tên truy cập chính xác, trạng thái ARIA phù hợp và focus indicator. Khi audit, kiểm tra cả giao diện, DOM, CSS, URL Inspection, bàn phím và trình đọc màn hình; nếu có manual action, sửa toàn bộ phạm vi bị ảnh hưởng trước khi gửi yêu cầu xem xét.
