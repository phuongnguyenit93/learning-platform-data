# Kiểm tra hình minh họa có hỗ trợ nội dung chính và rà soát liên kết, tác giả trước khi xuất bản

Trong chương **Biên tập và xuất bản**, bài học này hướng dẫn rà soát ba yếu tố thường bị bỏ sót ở bước cuối: hình minh họa có thực sự giúp người đọc hiểu nội dung hay không, các liên kết có dẫn đến đúng tài nguyên và hoạt động ổn định hay không, và thông tin tác giả có minh bạch, chính xác hay không. Đây là những kiểm tra biên tập và kỹ thuật cần hoàn thành trước khi phát hành một trang.

SEO_FUNDAMENTALS tập trung xây dựng chiến lược dựa trên nhu cầu tìm kiếm, chất lượng nội dung và liên kết; kiểm tra khả năng thu thập dữ liệu và lập chỉ mục; tối ưu theo thị trường; đo hiệu quả và chẩn đoán nguyên nhân sụt giảm lưu lượng tìm kiếm. Vì vậy, bước rà soát trước xuất bản cần bảo đảm hình ảnh, liên kết và thông tin tác giả cùng hỗ trợ mục tiêu của trang, trải nghiệm người dùng, khả năng truy cập và độ tin cậy của nội dung.

Sau bài học, bạn có thể:

- Đánh giá hình ảnh, sơ đồ, biểu đồ và ảnh chụp màn hình theo vai trò trong nội dung.
- Viết văn bản thay thế (alt text) phù hợp với mục đích của hình ảnh.
- Kiểm tra nguồn gốc, quyền sử dụng, tính chính xác và chất lượng kỹ thuật của hình minh họa.
- Rà soát liên kết nội bộ, liên kết ngoài, anchor text, URL đích và thuộc tính liên kết.
- Phát hiện liên kết hỏng, chuyển hướng không cần thiết và đích đến không còn phù hợp.
- Xác minh thông tin tác giả, người duyệt và trách nhiệm biên tập.
- Thực hiện checklist trước xuất bản và lưu bằng chứng kiểm tra.

## 1. Vì sao cần rà soát trước khi xuất bản?

Một bài viết có nội dung tốt vẫn có thể gây hiểu nhầm hoặc làm giảm trải nghiệm nếu hình minh họa không liên quan, biểu đồ sai nhãn, liên kết dẫn đến trang lỗi hoặc thông tin tác giả không chính xác. Những lỗi này thường xuất hiện khi nội dung được chuyển qua nhiều khâu: người viết chọn hình, biên tập viên thay ảnh, thiết kế cập nhật bố cục, chuyên gia sửa số liệu và đội kỹ thuật phát hành.

Rà soát trước xuất bản giúp xác nhận rằng phiên bản cuối cùng vẫn đáp ứng mục tiêu ban đầu. Cần kiểm tra cả nội dung hiển thị lẫn cách trang hoạt động trên website.

| Hạng mục | Câu hỏi kiểm tra | Rủi ro nếu bỏ qua |
|---|---|---|
| Hình minh họa | Hình có giúp giải thích, chứng minh hoặc định hướng người đọc không? | Trang gây nhiễu, minh họa sai hoặc không bổ sung giá trị |
| Quyền sử dụng | Website có quyền dùng hình và dữ liệu trong hình không? | Khiếu nại bản quyền, quyền riêng tư hoặc vi phạm thỏa thuận |
| Khả năng truy cập | Người dùng không nhìn thấy hình có hiểu nội dung quan trọng không? | Người dùng công nghệ hỗ trợ bị thiếu thông tin |
| Liên kết | URL đích có đúng, còn hoạt động và liên quan không? | Người dùng gặp lỗi, đi sai trang hoặc nhận thông tin lỗi thời |
| Anchor text | Văn bản liên kết có mô tả đúng điểm đến không? | Người dùng khó dự đoán nội dung và cấu trúc website kém rõ |
| Tác giả | Ai viết, ai kiểm duyệt và chuyên môn có được mô tả đúng không? | Thiếu minh bạch, khó đánh giá trách nhiệm và độ tin cậy |
| Phiên bản phát hành | Nội dung đã kiểm tra có trùng với bản sắp xuất bản không? | QA đạt ở bản nháp nhưng lỗi xuất hiện trên production |

Rà soát không phải thủ tục hình thức. Mỗi kiểm tra cần có tiêu chí, người chịu trách nhiệm và cách ghi nhận kết quả để có thể xử lý khi phát hiện lỗi.

## 2. Đánh giá hình minh họa có hỗ trợ nội dung chính

Hình minh họa nên có một vai trò rõ ràng trong việc giúp người đọc hiểu, so sánh, thực hiện hoặc xác minh điều được trình bày. Một hình đẹp nhưng không liên quan không làm nội dung tốt hơn.

### 2.1. Các vai trò hợp lý của hình minh họa

Hình có thể được dùng để:

- **Giải thích cấu trúc:** sơ đồ kiến trúc website, sơ đồ luồng hoặc hình mô tả bộ phận của sản phẩm.
- **Minh họa thao tác:** ảnh chụp màn hình từng bước trong giao diện hoặc ảnh thực tế của một quy trình.
- **So sánh:** bảng/biểu đồ trực quan thể hiện khác biệt giữa các phương án theo cùng tiêu chí.
- **Cung cấp bằng chứng:** ảnh chụp kết quả đo, hình ảnh thử nghiệm hoặc dữ liệu gốc có nguồn và bối cảnh.
- **Định hướng:** ảnh bản đồ, ảnh địa điểm hoặc hình giúp người dùng nhận diện vị trí.
- **Tạo ngữ cảnh:** ảnh sản phẩm hoặc tình huống sử dụng giúp người đọc hiểu đối tượng đang được nói đến.

Trước khi giữ một hình, hãy hoàn thành câu: “Người đọc cần xem hình này để…”. Nếu không thể nêu được lợi ích cụ thể, hãy cân nhắc bỏ hình hoặc thay bằng nội dung có ích hơn.

### 2.2. Kiểm tra hình theo đoạn nội dung liên quan

Không đánh giá hình tách rời khỏi vị trí xuất hiện. Hãy đọc đoạn trước và sau hình, rồi kiểm tra:

1. Hình có minh họa đúng khái niệm hoặc bước đang được giải thích không?
2. Hình có chứa chi tiết quan trọng mà văn bản chưa giải thích không?
3. Người đọc có hiểu mối quan hệ giữa hình và đoạn văn không?
4. Chú thích có nói rõ điều cần quan sát, nguồn và điều kiện không?
5. Hình có mâu thuẫn với thông tin hoặc phiên bản sản phẩm được mô tả không?

Ví dụ, một bài hướng dẫn kiểm tra canonical nên dùng sơ đồ hoặc ảnh chụp giao diện có liên quan đến thao tác kiểm tra canonical. Ảnh văn phòng hoặc hình minh họa chung về máy tính không giúp người đọc thực hiện công việc.

### 2.3. Phân biệt hình trang trí và hình mang thông tin

**Hình trang trí** chỉ tạo bố cục hoặc cảm xúc, không bổ sung thông tin cần thiết. Có thể dùng alt rỗng (`alt=""`) để công nghệ hỗ trợ bỏ qua hình đó.

**Hình mang thông tin** truyền tải dữ kiện, đối tượng hoặc mối quan hệ quan trọng. Cần cung cấp văn bản thay thế hoặc mô tả tương đương để người không nhìn thấy hình vẫn tiếp cận được thông tin.

**Hình chức năng** là hình được dùng làm nút hoặc liên kết, ví dụ logo dẫn về trang chủ. Văn bản thay thế cần mô tả chức năng/đích đến, không chỉ mô tả hình trông như thế nào.

**Hình phức tạp** như biểu đồ, sơ đồ hoặc infographic có thể chứa nhiều quan hệ và dữ liệu. Một câu alt ngắn thường không đủ; cần phần giải thích trong văn bản, bảng dữ liệu hoặc mô tả dài gần hình.

### 2.4. Tránh dùng hình chỉ để lấp chỗ trống

Không cần thêm ảnh sau mỗi vài đoạn nếu ảnh không đóng góp gì cho mục tiêu đọc. Quá nhiều ảnh stock hoặc ảnh trang trí có thể làm trang nặng, phân tán sự chú ý và khiến người đọc khó nhận ra nội dung chính.

Nếu nội dung được giải thích tốt hơn bằng một bảng, danh sách, công thức hoặc đoạn mã, hãy dùng định dạng đó. Không biến mọi thông tin thành hình ảnh, đặc biệt khi người dùng cần sao chép, tìm kiếm, phóng to hoặc đọc bằng công nghệ hỗ trợ.

## 3. Kiểm tra độ chính xác và tính nhất quán của hình

Hình minh họa có thể truyền tải thông tin sai ngay cả khi đoạn văn chính xác. Cần xác minh nội dung bên trong hình trước khi phát hành.

### 3.1. Ảnh chụp màn hình

Với ảnh giao diện phần mềm hoặc công cụ:

- Kiểm tra đúng tên sản phẩm, phiên bản và giao diện hiện tại.
- Che hoặc loại bỏ email, tên tài khoản, mã khách hàng, token, dữ liệu cá nhân và thông tin nội bộ không cần thiết.
- Không để lộ thông tin đăng nhập, URL riêng tư hoặc dữ liệu thử nghiệm nhạy cảm.
- Đảm bảo vùng được khoanh, mũi tên và chú thích trỏ đúng thành phần.
- Nếu giao diện thay đổi thường xuyên, ghi ngày kiểm tra hoặc phiên bản được minh họa.
- Không chỉnh sửa ảnh theo cách làm sai lệch kết quả hoặc khiến người đọc hiểu nhầm.

Ví dụ, ảnh chụp báo cáo Search Console cần thể hiện đúng bộ lọc, khoảng thời gian, loại tìm kiếm và đơn vị dữ liệu nếu bài đang đưa ra nhận định từ báo cáo đó. Ảnh không có ngữ cảnh có thể khiến người đọc hiểu sai số liệu.

### 3.2. Biểu đồ và bảng dữ liệu

Trước khi phát hành biểu đồ, kiểm tra:

- Tên chỉ số và đơn vị có chính xác không?
- Trục, thang đo, chú giải và khoảng thời gian có rõ không?
- Nguồn dữ liệu và ngày cập nhật có được ghi không?
- Có chọn mẫu hoặc cắt trục khiến mức chênh lệch bị phóng đại không?
- Màu sắc có đủ tương phản và không phải cách duy nhất để phân biệt nhóm không?
- Con số trên hình có khớp bảng dữ liệu và phần diễn giải không?
- Hình có ghi rõ dữ liệu thực tế, ước tính hay giả định không?

Nếu biểu đồ dựa trên dữ liệu ước tính, hãy ghi rõ “ước tính” và phương pháp hoặc nguồn. Không trình bày số liệu mô phỏng như kết quả đo thực tế.

### 3.3. Sơ đồ quy trình và kiến trúc

Với sơ đồ, kiểm tra hướng mũi tên, nhãn bước, điểm bắt đầu/kết thúc và mối quan hệ giữa các thành phần. Một mũi tên đảo chiều hoặc một nhãn thiếu có thể thay đổi ý nghĩa toàn bộ sơ đồ.

Sơ đồ nên có phần giải thích bằng văn bản khi chứa logic quan trọng. Người đọc cần hiểu được quy trình ngay cả khi không thể xem hình hoặc sơ đồ không hiển thị.

### 3.4. Ảnh sản phẩm và ảnh so sánh

Kiểm tra đúng mẫu, màu sắc, phụ kiện và phiên bản. Nếu ảnh do nhà sản xuất cung cấp, không chỉnh sửa khiến sản phẩm trông khác thực tế. Với ảnh so sánh, dùng điều kiện chụp và tiêu chí tương đương nếu muốn người đọc so sánh trực tiếp.

Không dùng ảnh một phiên bản cũ để minh họa sản phẩm mới nếu khác biệt ảnh hưởng đến thông tin người đọc cần. Khi không thể tránh, ghi chú rõ phiên bản.

## 4. Quyền sử dụng hình ảnh, dữ liệu và quyền riêng tư

Một hình ảnh phù hợp về nội dung vẫn chưa đủ điều kiện xuất bản nếu website không có quyền sử dụng hoặc hình chứa thông tin cần bảo vệ.

### 4.1. Xác minh nguồn và giấy phép

Với mỗi hình, lưu lại:

- Nguồn gốc hoặc người tạo.
- Chủ sở hữu quyền hoặc đơn vị cấp phép.
- Loại giấy phép và điều kiện sử dụng.
- Yêu cầu ghi công, liên kết nguồn hoặc hạn chế chỉnh sửa.
- Phạm vi sử dụng được phép: website, quảng cáo, mạng xã hội, thị trường hoặc thời hạn.
- Bằng chứng mua bản quyền hoặc sự chấp thuận nếu cần.

Không giả định một hình tìm thấy qua công cụ tìm kiếm hình ảnh là hình miễn phí. Không phải mọi hình trên mạng xã hội, website nhà cung cấp hoặc trang đối thủ đều có thể sao chép.

### 4.2. Ảnh do nhân viên hoặc khách hàng cung cấp

Nếu ảnh có người nhận diện được, cần xác minh sự đồng ý hoặc căn cứ sử dụng phù hợp với mục đích và quy định áp dụng. Đặc biệt chú ý ảnh trẻ em, khách hàng, nhân viên và bối cảnh có thể tiết lộ vị trí hoặc thông tin cá nhân.

Nếu ảnh chứa biển số xe, giấy tờ, màn hình máy tính, địa chỉ hoặc dữ liệu nhận diện, hãy che hoặc loại bỏ phần không cần thiết trước khi xuất bản. Việc làm mờ không phải lúc nào cũng đủ nếu dữ liệu vẫn có thể khôi phục hoặc nhận diện từ ngữ cảnh.

### 4.3. Ghi công và chú thích nguồn

Nếu giấy phép yêu cầu ghi công, hãy đặt thông tin ở vị trí người đọc có thể tìm thấy, thường là chú thích hoặc danh sách nguồn hình. Ghi đúng tác giả, giấy phép và liên kết theo điều kiện cấp phép.

Không tự gán tác giả cho ảnh, không ghi “nguồn Internet” như một cách thay thế cho việc xác minh quyền và nguồn gốc. Ghi công không tự động tạo ra quyền sử dụng nếu giấy phép không cho phép.

### 4.4. Ảnh được tạo hoặc chỉnh sửa bằng công cụ

Với hình được tạo hoặc chỉnh sửa bằng công cụ thiết kế hoặc AI:

- Kiểm tra điều khoản sử dụng của công cụ và quyền đối với tài sản đầu vào.
- Kiểm tra hình không mô tả sai sản phẩm, sự kiện, con người hoặc kết quả thử nghiệm.
- Không dùng hình tổng hợp như bằng chứng ảnh chụp thực tế.
- Ghi chú tính minh họa khi người đọc có thể nhầm hình là ảnh thật.
- Kiểm tra chữ, số, nhãn và chi tiết trong hình; hình tạo tự động có thể chứa lỗi.

## 5. Viết văn bản thay thế (alt text) đúng mục đích

Alt text là văn bản thay thế được gắn vào phần tử hình ảnh để cung cấp thông tin hoặc chức năng của hình cho người không thể xem hình. Nó hỗ trợ khả năng truy cập và giúp công cụ tìm kiếm hiểu ngữ cảnh hình ảnh, nhưng không phải nơi để nhồi từ khóa.

### 5.1. Nguyên tắc viết alt

- Mô tả thông tin quan trọng mà hình truyền tải trong ngữ cảnh hiện tại.
- Ngắn gọn, tự nhiên và tránh lặp lại toàn bộ chú thích nếu không cần.
- Không bắt đầu bằng “hình ảnh của” hoặc “ảnh chụp của” nếu không giúp ích.
- Không liệt kê từ khóa không liên quan.
- Không đưa suy đoán hoặc dữ kiện không thể xác minh từ hình.
- Dùng alt rỗng cho hình trang trí.
- Với hình chức năng, mô tả hành động hoặc đích đến.

### 5.2. Ví dụ alt theo loại hình

| Loại hình | Alt phù hợp | Alt chưa phù hợp |
|---|---|---|
| Ảnh sản phẩm | `Máy lọc không khí mẫu X nhìn từ mặt trước` | `máy lọc không khí giá rẻ tốt nhất mua ngay` |
| Ảnh thao tác | `Màn hình kiểm tra URL hiển thị trạng thái lập chỉ mục` | `screenshot 1` |
| Biểu đồ | `Lượt nhấp tự nhiên theo tháng, tăng từ tháng 1 đến tháng 3` | `biểu đồ SEO` nếu xu hướng là thông tin chính |
| Logo liên kết trang chủ | `Trang chủ RunPro` | `logo` nếu chức năng điều hướng là mục đích chính |
| Hình trang trí | `alt=""` | Mô tả dài không cần thiết làm gián đoạn trình đọc màn hình |

Alt trong bảng là ví dụ minh họa; cần điều chỉnh theo hình thật và đoạn văn đi kèm.

### 5.3. Alt cho biểu đồ và infographic

Nếu hình có nhiều dữ liệu, alt nên tóm tắt thông điệp chính, còn bảng hoặc đoạn mô tả gần hình cung cấp số liệu chi tiết. Không cố nhét toàn bộ dữ liệu vào một thuộc tính alt dài.

Ví dụ:

```html
<figure>
  <img
    src="organic-clicks-by-month.png"
    alt="Lượt nhấp tự nhiên tăng trong ba tháng được so sánh."
  >
  <figcaption>
    Lượt nhấp tự nhiên theo tháng. Nguồn: báo cáo Search Console,
    bộ lọc Web, thị trường Việt Nam; dữ liệu được tổng hợp ngày 10/06.
  </figcaption>
</figure>
```

Nếu các con số chính quan trọng cho kết luận, hãy trình bày chúng trong bảng hoặc văn bản có thể đọc và sao chép, thay vì chỉ có trong hình.

### 5.4. Alt không thay thế nội dung trang

Không đặt cả một đoạn bài viết hoặc danh sách từ khóa vào alt. Alt chỉ hỗ trợ hiểu hình; nội dung chính cần được trình bày bằng văn bản phù hợp. Nếu một hình chứa hướng dẫn quan trọng, hãy cung cấp hướng dẫn đó trong phần văn bản đi kèm.

## 6. Kiểm tra chất lượng kỹ thuật của hình ảnh

Hình ảnh ảnh hưởng đến trải nghiệm, tốc độ tải và khả năng hiển thị trên các thiết bị. Kiểm tra kỹ thuật cần được thực hiện sau khi hình đã được chọn và tối ưu.

### 6.1. Định dạng và dung lượng

Chọn định dạng phù hợp với loại hình:

- JPEG thường phù hợp ảnh chụp có nhiều màu và chuyển sắc.
- PNG phù hợp hình cần độ nét hoặc nền trong suốt, nhưng có thể nặng.
- SVG phù hợp logo, icon và sơ đồ vector đơn giản khi được tạo an toàn.
- WebP hoặc AVIF có thể giảm dung lượng với chất lượng phù hợp nếu hệ thống hỗ trợ.

Không chọn định dạng chỉ vì mới hoặc phổ biến. Hãy so sánh chất lượng hiển thị, khả năng tương thích và kích thước tệp trong bối cảnh website.

### 6.2. Kích thước và responsive images

Ảnh nên có kích thước phù hợp với vùng hiển thị. Tránh tải ảnh rất lớn cho một khung nhỏ hoặc phóng to ảnh độ phân giải thấp làm hình mờ.

Với nhiều kích thước màn hình, có thể dùng `srcset` và `sizes` để trình duyệt chọn tài nguyên phù hợp. Khai báo `width` và `height` giúp trình duyệt dành trước không gian và giảm dịch chuyển bố cục.

Ví dụ:

```html
<img
  src="guide-800.webp"
  srcset="guide-400.webp 400w, guide-800.webp 800w, guide-1200.webp 1200w"
  sizes="(max-width: 600px) 100vw, 800px"
  width="800"
  height="500"
  alt="Sơ đồ các bước kiểm tra liên kết nội bộ"
>
```

Đây là ví dụ cấu trúc; đường dẫn, kích thước và tỷ lệ phải khớp các tệp thực tế.

### 6.3. Lazy loading và hình ảnh quan trọng

`loading="lazy"` có thể phù hợp với hình nằm ngoài vùng nhìn ban đầu để tránh tải sớm tài nguyên chưa cần. Không nên áp dụng lazy loading một cách máy móc cho hình ảnh chính nằm ngay đầu trang hoặc hình có khả năng là nội dung hiển thị lớn nhất trong vùng nhìn đầu tiên.

Hãy kiểm tra ảnh trên thiết bị thực tế, đặc biệt trang dài và kết nối chậm. Hình quan trọng cần được tải đúng thời điểm để người dùng không nhìn thấy khoảng trống quá lâu.

### 6.4. Tên tệp và URL hình ảnh

Tên tệp mô tả ngắn gọn chủ đề, ví dụ `so-do-lien-ket-noi-bo.webp`, giúp đội ngũ quản lý tài nguyên dễ hơn và cung cấp thêm ngữ cảnh. Tránh tên chung chung như `IMG_001.jpg` nếu có thể đặt tên rõ ràng.

Không cần nhồi nhiều từ khóa vào tên tệp. Duy trì URL hình ổn định, tránh thay đổi đường dẫn liên tục sau khi xuất bản và kiểm tra hình có trả về phản hồi phù hợp.

### 6.5. Kiểm tra hiển thị và bố cục

- Hình không bị cắt mất nhãn hoặc chi tiết quan trọng.
- Chú thích không bị tách khỏi hình trên màn hình nhỏ.
- Hình không tràn khỏi vùng nội dung.
- Văn bản trong ảnh đủ lớn và có độ tương phản.
- Trang không bị dịch chuyển đáng kể khi hình tải xong.
- Hình quan trọng không bị che bởi popup hoặc thành phần cố định.

## 7. Rà soát liên kết nội bộ

Liên kết nội bộ nối các trang trong cùng website. Chúng giúp người dùng tìm nội dung liên quan và giúp trình thu thập dữ liệu khám phá các URL thông qua liên kết.

### 7.1. Mục đích của liên kết nội bộ

Một liên kết nội bộ có thể:

- Dẫn người đọc đến khái niệm hoặc hướng dẫn nền tảng.
- Nối bài viết thông tin với trang danh mục hoặc sản phẩm.
- Giúp người dùng đi đến bước tiếp theo trong hành trình.
- Thể hiện quan hệ giữa trang chủ đề, bài hỗ trợ và tài nguyên chuyên sâu.
- Giúp phát hiện trang quan trọng qua cấu trúc liên kết.

Không thêm liên kết chỉ để tăng số lượng. Mỗi liên kết cần có lý do và điểm đến phù hợp.

### 7.2. Kiểm tra anchor text

Anchor text là phần văn bản có thể nhấp để mở liên kết. Anchor nên mô tả tự nhiên nội dung hoặc hành động ở trang đích.

Ví dụ:

- Tốt: “xem hướng dẫn kiểm tra URL trong Search Console”.
- Chung chung: “nhấp vào đây”.
- Gây hiểu nhầm: “bảng giá dịch vụ” nhưng liên kết đến trang giới thiệu chung.
- Nhồi từ khóa: lặp cùng một cụm từ khóa chính xác ở mọi liên kết bất kể ngữ cảnh.

Không cần mọi anchor đến một trang phải giống nhau. Sự đa dạng tự nhiên theo câu và mục tiêu người đọc là phù hợp. Quan trọng là anchor không gây hiểu nhầm và trang đích thực sự trả lời nội dung được hứa.

### 7.3. Kiểm tra vị trí và ngữ cảnh

Liên kết nên xuất hiện ở nơi người đọc cần thêm thông tin hoặc có thể thực hiện bước tiếp theo. Kiểm tra:

- Liên kết có nằm gần đoạn nội dung liên quan không?
- Có đủ ngữ cảnh để hiểu vì sao nên mở không?
- Liên kết có cạnh tranh với CTA chính hoặc gây phân tâm không?
- Có quá nhiều liên kết dày đặc khiến đoạn văn khó đọc không?
- Liên kết có dẫn đến trang cùng ngôn ngữ và thị trường khi cần không?

### 7.4. Kiểm tra đích đến và trạng thái URL

Với mỗi liên kết nội bộ, xác minh:

- URL đích đúng với nội dung được nhắc đến.
- URL hoạt động và trả về trạng thái mong muốn.
- Không có chuỗi chuyển hướng không cần thiết.
- Không dẫn đến trang lỗi, trang đã xóa hoặc trang không liên quan.
- Không trỏ đến biến thể URL không chuẩn khi đã có URL chuẩn.
- Trang đích có thể truy cập và không bị chặn ngoài chủ đích.

Nếu URL đã thay đổi, hãy cập nhật liên kết đến URL mới thay vì để người dùng đi qua redirect. Chuyển hướng vẫn có thể cần để xử lý URL cũ, nhưng liên kết nội bộ nên trỏ thẳng đến đích cuối cùng.

### 7.5. Cân bằng giữa liên kết đến và liên kết đi

Một trang quan trọng nên có đường dẫn từ những trang liên quan. Đồng thời, trang cần liên kết đi đến tài nguyên hỗ trợ nếu người đọc cần thêm thông tin.

Không có số lượng liên kết nội bộ lý tưởng áp dụng cho mọi trang. Hãy đánh giá theo độ dài, cấu trúc và nhu cầu người đọc. Một bài hướng dẫn dài có thể cần nhiều liên kết hơn một trang liên hệ ngắn, miễn là chúng hữu ích.

## 8. Rà soát liên kết ngoài

Liên kết ngoài dẫn đến website hoặc tài nguyên bên ngoài. Chúng có thể giúp người đọc kiểm chứng thông tin, tìm tài liệu gốc hoặc tiếp cận dịch vụ được nhắc đến.

### 8.1. Khi nào nên liên kết ra ngoài?

Nên cân nhắc liên kết đến:

- Tài liệu chính thức hoặc nguồn dữ liệu gốc.
- Tiêu chuẩn, quy định hoặc hướng dẫn của cơ quan có thẩm quyền.
- Nghiên cứu hoặc báo cáo được dùng để hỗ trợ một tuyên bố.
- Tài nguyên chuyên sâu mà trang hiện tại không cần lặp lại.
- Trang của đối tác hoặc nhà cung cấp khi người đọc cần thực hiện bước tiếp theo và quan hệ được mô tả rõ.

Không cần liên kết mọi từ chuyên môn đến một trang bên ngoài. Chọn nguồn thực sự hỗ trợ tuyên bố và giúp người đọc kiểm tra thêm.

### 8.2. Kiểm tra độ tin cậy và tính phù hợp của nguồn

Trước khi giữ liên kết ngoài, kiểm tra:

- Tổ chức hoặc tác giả chịu trách nhiệm là ai?
- Trang có nội dung đúng với tuyên bố được dẫn không?
- Nguồn có còn cập nhật và truy cập được không?
- Có dẫn đến tài liệu gốc hay chỉ lặp lại một nguồn khác?
- Nội dung có thiên lệch thương mại hoặc xung đột lợi ích cần công khai không?
- Có trang thay thế chính thức hoặc ổn định hơn không?

Không liên kết đến nguồn chỉ vì nó có thứ hạng cao hoặc tên miền quen thuộc. Nguồn phải phù hợp với câu hỏi cụ thể.

### 8.3. Kiểm tra liên kết thương mại và tài trợ

Nếu liên kết được đặt vì quan hệ tài trợ, quảng cáo, hoa hồng hoặc nội dung do người dùng tạo, cần công khai mối quan hệ theo quy định và chính sách áp dụng. Với liên kết HTML, các thuộc tính thường dùng gồm:

- `rel="sponsored"` cho liên kết quảng cáo hoặc tài trợ.
- `rel="ugc"` cho liên kết trong nội dung do người dùng tạo.
- `rel="nofollow"` khi website không muốn thể hiện sự xác nhận theo cách thông thường.

Các thuộc tính này giúp mô tả quan hệ của website với liên kết; chúng không thay thế việc công khai nội dung tài trợ hoặc bảo đảm một kết quả xếp hạng cụ thể.

### 8.4. Liên kết mở tab mới

Không bắt buộc mọi liên kết ngoài phải mở tab mới. Hãy cân nhắc hành vi người dùng và tính nhất quán của website. Nếu mở tab mới, cần thông báo phù hợp để người dùng không bất ngờ.

Ví dụ:

```html
<a href="https://example.com/documentation/" target="_blank" rel="noopener">
  Tài liệu hướng dẫn chính thức (mở tab mới)
</a>
```

`noopener` giúp ngăn trang mới truy cập đối tượng `window.opener` trong các bối cảnh phù hợp. Không thêm `nofollow` chỉ vì liên kết mở tab mới; đây là các thuộc tính có mục đích khác nhau.

## 9. Kiểm tra liên kết bằng quy trình có hệ thống

Rà soát thủ công từng liên kết có thể bỏ sót lỗi, đặc biệt với bài dài hoặc website có nhiều mẫu trang. Nên kết hợp kiểm tra bằng công cụ và kiểm tra ngữ nghĩa bằng con người.

### 9.1. Kiểm tra thủ công

Mở từng liên kết quan trọng trong bản xem trước hoặc môi trường staging và xác nhận:

- Liên kết có thể nhấp hoặc kích hoạt bằng bàn phím.
- URL đích đúng.
- Trang tải được và không yêu cầu quyền truy cập ngoài dự kiến.
- Nội dung đích phù hợp với anchor.
- Không có thông báo lỗi, cảnh báo bảo mật hoặc chuyển hướng bất thường.
- Nếu là liên kết ngoài, nguồn vẫn có giá trị và đáng tin cậy.

### 9.2. Dùng công cụ crawl hoặc kiểm tra liên kết

Một công cụ crawl website có thể thu thập các liên kết trong trang và báo cáo:

- Mã phản hồi HTTP của URL đích.
- Liên kết hỏng hoặc chuyển hướng.
- URL đích không chuẩn.
- Trang mồ côi trong phạm vi crawl.
- Anchor text trống hoặc lặp lại bất thường.
- Liên kết đến tài nguyên không thể truy cập.

Với liên kết ngoài, công cụ có thể gặp giới hạn do tường lửa, chặn bot, xác thực hoặc rate limit. Một phản hồi lỗi từ công cụ không phải lúc nào cũng chứng minh URL không hoạt động với người dùng. Hãy xác minh thủ công những trường hợp quan trọng.

### 9.3. Hiểu các mã phản hồi thường gặp

| Mã hoặc trạng thái | Ý nghĩa khái quát | Cách xử lý khi rà soát |
|---|---|---|
| `200` | Yêu cầu được xử lý thành công | Kiểm tra nội dung thực tế có đúng không |
| `301` / `308` | Chuyển hướng vĩnh viễn | Cập nhật liên kết trực tiếp đến URL đích cuối cùng nếu phù hợp |
| `302` / `307` | Chuyển hướng tạm thời | Xác minh đây có đúng là trạng thái dự kiến không |
| `404` | Không tìm thấy tài nguyên | Sửa URL, tìm trang thay thế phù hợp hoặc bỏ liên kết |
| `410` | Tài nguyên đã bị loại bỏ | Xác nhận có trang thay thế hợp lý không; không chuyển hướng bừa bãi |
| `403` | Máy chủ từ chối truy cập | Kiểm tra quyền, chặn bot hoặc chính sách truy cập |
| `5xx` | Lỗi phía máy chủ | Kiểm tra lại, báo chủ sở hữu hệ thống và theo dõi tính ổn định |
| Timeout | Không nhận được phản hồi trong thời gian kiểm tra | Thử lại và xác minh bằng công cụ hoặc mạng khác |

Mã phản hồi chỉ là một phần của kiểm tra. Trang trả `200` vẫn có thể hiển thị thông báo “không tìm thấy”, nội dung rỗng hoặc trang không liên quan. Luôn xác minh nội dung sau khi tải.

### 9.4. Kiểm tra chuỗi chuyển hướng

Một liên kết có thể đi qua nhiều URL trước khi đến trang cuối. Chuỗi dài làm chậm trải nghiệm và tăng điểm lỗi. Hãy cập nhật liên kết nội bộ đến URL đích cuối cùng và giữ redirect cũ khi cần xử lý URL đã được sử dụng hoặc tham chiếu.

Kiểm tra vòng lặp chuyển hướng, chuyển hướng sang HTTPS, biến thể www/non-www và URL có dấu gạch chéo cuối để bảo đảm cấu hình nhất quán.

### 9.5. Kiểm tra liên kết trong nội dung đã kết xuất

Nếu website dùng JavaScript, kiểm tra cả HTML nguồn và DOM sau khi trang được kết xuất. Các liên kết điều hướng quan trọng nên được triển khai bằng phần tử liên kết có `href` hợp lệ, không chỉ là sự kiện nhấp trên một phần tử tùy ý.

Google mô tả liên kết có thể thu thập dữ liệu chủ yếu là phần tử `<a>` với thuộc tính `href`. Vì vậy, cần kiểm tra liên kết trong phiên bản mà trình duyệt và trình thu thập dữ liệu có thể truy cập.

## 10. Rà soát thông tin tác giả và trách nhiệm biên tập

Thông tin tác giả giúp người đọc biết ai chịu trách nhiệm về nội dung, người đó có kinh nghiệm hoặc chuyên môn gì và ai đã kiểm duyệt khi chủ đề cần chuyên môn bổ sung.

### 10.1. Xác minh tên và vai trò tác giả

Kiểm tra:

- Tên tác giả hiển thị có đúng với người viết hoặc người chịu trách nhiệm nội dung không?
- Tên có nhất quán giữa byline, trang hồ sơ và dữ liệu có cấu trúc không?
- Vai trò có chính xác không: tác giả, biên tập viên, người đánh giá chuyên môn hay người dịch?
- Tác giả có thực sự tham gia công việc được mô tả không?
- Có sử dụng tên giả, danh tính không được phép hoặc chức danh phóng đại không?

Không gán tên một chuyên gia vào bài chỉ để tăng vẻ uy tín nếu người đó không viết, kiểm tra hoặc chịu trách nhiệm như phần giới thiệu nói.

### 10.2. Cung cấp hồ sơ tác giả có ích

Trang hồ sơ tác giả có thể cung cấp:

- Tên và vai trò hiện tại.
- Lĩnh vực chuyên môn hoặc chủ đề thường phụ trách.
- Kinh nghiệm liên quan có thể xác minh.
- Chứng chỉ hoặc bằng cấp khi phù hợp và được phép công bố.
- Các bài viết hoặc công trình liên quan.
- Cách liên hệ hoặc kênh chuyên môn chính thức nếu phù hợp.
- Thông tin về quy trình biên tập hoặc kiểm duyệt.

Tiểu sử nên cụ thể và trung thực. “Chuyên gia hàng đầu” hoặc “nhiều năm kinh nghiệm” không có nhiều ý nghĩa nếu không nêu được lĩnh vực và căn cứ.

### 10.3. Phân biệt tác giả, người đánh giá và biên tập viên

Các vai trò có thể khác nhau:

- **Tác giả:** chịu trách nhiệm soạn nội dung hoặc phần nội dung được ghi nhận.
- **Người đánh giá chuyên môn:** kiểm tra tính chính xác trong phạm vi chuyên môn.
- **Biên tập viên:** kiểm tra cấu trúc, ngôn ngữ, nguồn, chính sách và tính nhất quán.
- **Người dịch:** chuyển nội dung sang ngôn ngữ khác; không mặc nhiên là tác giả gốc.
- **Đơn vị xuất bản:** tổ chức chịu trách nhiệm phát hành nội dung.

Nếu nhiều người tham gia, hãy mô tả đúng vai trò. Không dùng cụm “được chuyên gia duyệt” nếu không có người duyệt cụ thể hoặc không có quy trình kiểm tra thực tế.

### 10.4. Chủ đề cần chuyên môn hoặc có tác động lớn

Với nội dung về sức khỏe, tài chính, pháp lý, an toàn hoặc quyết định quan trọng, cần kiểm tra kỹ chuyên môn của tác giả và người đánh giá. Hãy chọn người có năng lực phù hợp với đúng loại tuyên bố, ghi rõ phạm vi đánh giá và ngày kiểm tra.

Ví dụ, một chuyên gia kỹ thuật có thể xác minh thông số và cách vận hành thiết bị, nhưng không nhất thiết có chuyên môn để đưa ra kết luận y tế về tác động sức khỏe. Vai trò đánh giá phải tương xứng với nội dung.

### 10.5. Ngày xuất bản và ngày cập nhật

Ngày xuất bản cho biết thời điểm nội dung được phát hành. Ngày cập nhật nên phản ánh một thay đổi có ý nghĩa như số liệu mới, chính sách mới, thông tin sản phẩm thay đổi hoặc nội dung được rà soát lại.

Không đổi ngày cập nhật chỉ để tạo cảm giác mới nếu nội dung không được kiểm tra. Nếu có lịch sử cập nhật, ghi lại nội dung thay đổi và người chịu trách nhiệm khi phù hợp.

## 11. Tác giả, độ tin cậy và SEO

Thông tin tác giả có thể giúp người đọc đánh giá nguồn và hiểu trách nhiệm biên tập. Google khuyến khích nội dung hữu ích, đáng tin cậy và có thông tin rõ ràng về người tạo nội dung khi điều đó phù hợp.

Tuy nhiên, không nên diễn giải điều này thành một công thức xếp hạng đơn giản như “thêm tên tác giả sẽ tăng thứ hạng”. Không có bảo đảm rằng một trang hồ sơ, một trường dữ liệu có cấu trúc hoặc một dòng byline tự động cải thiện vị trí tìm kiếm.

### 11.1. Thể hiện trải nghiệm và chuyên môn bằng nội dung thực

Độ tin cậy không chỉ nằm trong tiểu sử. Nội dung có thể thể hiện chất lượng qua:

- Mô tả phương pháp thử nghiệm hoặc quy trình thực tế.
- Nguồn dữ liệu có thể kiểm tra.
- Hình ảnh và ví dụ do nhóm tự tạo khi phù hợp.
- Phân tích giới hạn và trường hợp ngoại lệ.
- Sự nhất quán giữa tuyên bố, bằng chứng và kết luận.
- Quy trình sửa lỗi và cập nhật thông tin.

Không tạo hồ sơ tác giả giả, đánh giá giả hoặc trải nghiệm không có thật. Những dấu hiệu bề ngoài không thể thay thế nội dung có trách nhiệm.

### 11.2. Dữ liệu có cấu trúc về tác giả

Với bài viết phù hợp, có thể dùng structured data như `Article` hoặc `BlogPosting` để mô tả tác giả, tiêu đề, ngày xuất bản và ngày cập nhật. Trang hồ sơ có thể dùng loại dữ liệu phù hợp như `ProfilePage` khi đáp ứng yêu cầu.

Ví dụ JSON-LD rút gọn:

```json
{
  "@context": "https://schema.org",
  "@type": "Article",
  "headline": "Hướng dẫn kiểm tra liên kết trước khi xuất bản",
  "author": {
    "@type": "Person",
    "name": "Nguyễn Minh An",
    "url": "https://example.com/tac-gia/nguyen-minh-an/"
  },
  "datePublished": "2026-06-10",
  "dateModified": "2026-06-12"
}
```

Đây là dữ liệu minh họa, không phải thông tin của một tác giả thật. Khi triển khai, chỉ dùng tên, URL và ngày có thật; dữ liệu phải khớp nội dung hiển thị trên trang. Structured data giúp máy hiểu thông tin, nhưng không bảo đảm kết quả nâng cao hoặc thứ hạng.

### 11.3. Đồng bộ thông tin giữa trang và dữ liệu có cấu trúc

Kiểm tra:

- Byline hiển thị và `author.name` có cùng người hoặc tổ chức không?
- URL hồ sơ tác giả có hoạt động và mô tả đúng người không?
- `datePublished` và `dateModified` có phản ánh lịch sử thật không?
- Ảnh tác giả có đúng người và có quyền sử dụng không?
- Vai trò người đánh giá có được thể hiện rõ nếu có?

Không khai báo tác giả hoặc ngày tháng không xuất hiện hay không có căn cứ trong nội dung thực tế.

## 12. Quy trình QA trước khi xuất bản

Nên thực hiện theo thứ tự để tránh kiểm tra lặp lại hoặc bỏ sót lỗi sau khi nội dung đã thay đổi.

```mermaid
flowchart TD
    A[Nhận bản nội dung đã biên tập] --> B[Đối chiếu hình với đoạn nội dung]
    B --> C[Kiểm tra nguồn, quyền và tính chính xác hình]
    C --> D[Kiểm tra alt, chú thích và hiển thị]
    D --> E[Rà soát liên kết nội bộ và liên kết ngoài]
    E --> F[Xác minh tác giả, người duyệt và ngày]
    F --> G[Kiểm tra phiên bản staging]
    G --> H{Còn lỗi chặn phát hành?}
    H -->|Có| I[Sửa và kiểm tra lại]
    I --> G
    H -->|Không| J[Phê duyệt và xuất bản]
    J --> K[Kiểm tra nhanh sau phát hành]
```

### Bước 1: Đóng băng phiên bản cần kiểm tra

Ghi lại URL hoặc mã bản nháp, người phụ trách và thời điểm QA. Nếu hình, liên kết hoặc nội dung thay đổi sau khi kiểm tra, những phần bị ảnh hưởng cần được rà soát lại.

### Bước 2: Kiểm tra hình theo ngữ cảnh

Đọc đoạn trước và sau từng hình; xác nhận hình có vai trò rõ ràng, đúng đối tượng, đúng phiên bản và không mâu thuẫn với nội dung.

### Bước 3: Kiểm tra quyền và dữ liệu nhạy cảm

Xác minh giấy phép, nguồn, yêu cầu ghi công và sự đồng ý nếu có người hoặc dữ liệu cá nhân. Loại bỏ thông tin không cần thiết khỏi ảnh chụp màn hình.

### Bước 4: Kiểm tra alt, caption và kỹ thuật

Kiểm tra alt theo vai trò hình, chú thích và nguồn; xác nhận kích thước, định dạng, responsive, tải ảnh và hiển thị trên thiết bị di động.

### Bước 5: Rà soát toàn bộ liên kết

Kiểm tra anchor text, URL, trạng thái HTTP, chuyển hướng, nội dung đích và thuộc tính `rel`. Ưu tiên sửa liên kết đến trang quan trọng hoặc liên kết hỗ trợ tuyên bố chính.

### Bước 6: Xác minh tác giả và trách nhiệm

Đối chiếu byline, hồ sơ, chuyên môn, người duyệt, ngày xuất bản và ngày cập nhật. Xác nhận mọi mô tả vai trò đều có thật.

### Bước 7: Kiểm tra trên staging

Mở trang trên máy tính và điện thoại; kiểm tra ảnh, chú thích, liên kết, bố cục, heading và thông tin tác giả. Nếu có thay đổi từ CMS hoặc mẫu trang, cần kiểm tra bản đã kết xuất.

### Bước 8: Phê duyệt và kiểm tra sau phát hành

Sau khi phát hành, mở URL production và kiểm tra nhanh các hình, liên kết và byline quan trọng. Nếu CMS thay đổi URL ảnh hoặc liên kết khi xuất bản, cần xác nhận bản thực tế chứ không chỉ dựa vào staging.

## 13. Phân loại lỗi và điều kiện chặn xuất bản

Không phải lỗi nào cũng có cùng mức độ. Có thể phân loại:

| Mức độ | Ví dụ | Hành động |
|---|---|---|
| Chặn phát hành | Hình sai dữ kiện; vi phạm quyền sử dụng; lộ dữ liệu cá nhân; liên kết giao dịch sai; tác giả bị gán sai | Dừng xuất bản đến khi sửa và kiểm tra lại |
| Nghiêm trọng | Liên kết nguồn chính bị hỏng; biểu đồ thiếu đơn vị; trang đích chính không truy cập được; thông tin chuyên môn chưa được duyệt | Sửa trước khi phát hành hoặc có quyết định ngoại lệ được ghi nhận |
| Trung bình | Alt chưa rõ; liên kết nội bộ đi qua redirect; caption thiếu nguồn; hồ sơ tác giả thiếu thông tin liên quan | Sửa trong vòng QA trước phát hành nếu ảnh hưởng khả năng hiểu hoặc truy cập |
| Thấp | Căn lề, khoảng cách hoặc chi tiết trình bày nhỏ không ảnh hưởng nội dung | Ghi backlog hoặc sửa theo tiêu chuẩn thiết kế |

Mức độ cụ thể phụ thuộc loại trang và rủi ro. Với nội dung có ảnh hưởng đến sức khỏe, tài chính, pháp lý hoặc an toàn, một tuyên bố chưa được xác minh có thể là lỗi chặn phát hành dù bố cục và liên kết đều tốt.

## 14. Ví dụ rà soát một bài SEO trước xuất bản

Giả sử đội nội dung chuẩn bị bài “Cách kiểm tra URL đã được lập chỉ mục trong Google Search Console”. Bản nháp có ba ảnh chụp màn hình, hai liên kết nội bộ, ba liên kết ngoài và byline của một tác giả.

### 14.1. Kiểm tra hình minh họa

| Hình | Nội dung | Kiểm tra cần làm |
|---|---|---|
| Hình 1 | Màn hình nhập URL trong công cụ | Xác nhận giao diện và vùng nhập đúng phiên bản; che tài khoản nếu có |
| Hình 2 | Kết quả kiểm tra trạng thái URL | Kiểm tra trạng thái, bộ lọc và dữ liệu minh họa không gây hiểu nhầm |
| Hình 3 | Sơ đồ các bước xử lý khi URL chưa index | Kiểm tra thứ tự bước, nhánh điều kiện và phần giải thích văn bản |

Alt cần mô tả thông tin quan trọng trong từng hình. Nếu hình chỉ là trang trí, dùng alt rỗng. Sơ đồ cần có phần văn bản mô tả các nhánh chính để người không xem được hình vẫn hiểu quy trình.

### 14.2. Kiểm tra liên kết

- Liên kết nội bộ đến bài giải thích sitemap XML phải mở đúng bài liên quan.
- Liên kết nội bộ đến trang hướng dẫn robots.txt phải trỏ đến URL chuẩn.
- Liên kết ngoài đến tài liệu chính thức cần được mở và kiểm tra phần được trích dẫn.
- Liên kết đến tài liệu hướng dẫn phải phù hợp với giao diện hoặc nội dung đang mô tả.
- Nếu có liên kết tài trợ hoặc affiliate, cần công khai và dùng thuộc tính phù hợp.

### 14.3. Kiểm tra tác giả

- Tên byline khớp với người thực sự viết hoặc chịu trách nhiệm nội dung.
- Hồ sơ tác giả mô tả kinh nghiệm SEO phù hợp và không phóng đại.
- Nếu có người đánh giá kỹ thuật, ghi rõ họ đã kiểm tra phần nào.
- Ngày xuất bản và ngày cập nhật phản ánh lịch sử thật.
- Dữ liệu có cấu trúc, nếu có, khớp thông tin hiển thị.

### 14.4. Quyết định phát hành

Nếu một ảnh chụp màn hình chứa email hoặc dữ liệu tài khoản, cần thay ảnh hoặc che dữ liệu trước khi xuất bản. Nếu tài liệu chính thức được liên kết đã đổi URL, cập nhật đích đến. Nếu tác giả chưa xác minh thông tin trong một phần kỹ thuật, cần giao đúng người kiểm tra trước khi phê duyệt.

Sau khi sửa, chạy lại kiểm tra những phần bị ảnh hưởng và xác nhận phiên bản production khớp bản đã duyệt.

## 15. Mẫu bảng QA hình ảnh, liên kết và tác giả

Có thể dùng bảng sau trong quy trình biên tập:

| Trường | Nội dung cần ghi |
|---|---|
| URL/bản nháp | Trang hoặc phiên bản đang kiểm tra |
| Người QA | Người thực hiện rà soát |
| Hình ID/vị trí | Tên tệp hoặc vị trí hình trong bài |
| Vai trò hình | Thông tin, chức năng, trang trí hoặc bằng chứng |
| Mức liên quan | Hình có hỗ trợ đoạn nội dung không |
| Nguồn và giấy phép | Người tạo, giấy phép, quyền sử dụng, ghi công |
| Quyền riêng tư | Có dữ liệu hoặc người cần che/đồng ý không |
| Alt/caption | Nội dung thay thế và chú thích đã phù hợp chưa |
| Kỹ thuật hình | Định dạng, dung lượng, kích thước, responsive |
| URL liên kết | URL nguồn và URL đích |
| Loại liên kết | Nội bộ, ngoài, tài trợ, UGC hoặc liên kết thông thường |
| Trạng thái đích | Mã HTTP, redirect và nội dung thực tế |
| Anchor text | Văn bản có mô tả đúng đích không |
| Tác giả | Tên và hồ sơ đã xác minh chưa |
| Người đánh giá | Vai trò và phạm vi kiểm tra |
| Ngày | Ngày xuất bản/cập nhật có đúng không |
| Lỗi và mức độ | Mô tả lỗi, mức độ và cách xử lý |
| Kết quả | Pass, cần sửa hoặc chặn phát hành |

Mẫu có thể được điều chỉnh theo quy mô đội ngũ. Điều quan trọng là lưu được bằng chứng kiểm tra và biết ai chịu trách nhiệm xử lý từng lỗi.

## 16. Những sai lầm thường gặp

**Chọn hình đẹp nhưng không liên quan.** Hình không hỗ trợ câu trả lời làm người đọc mất tập trung. Hãy xác định vai trò cụ thể trước khi giữ hình.

**Dùng alt như nơi nhồi từ khóa.** Alt cần mô tả thông tin hoặc chức năng của hình, không phải danh sách từ khóa SEO.

**Để thông tin quan trọng chỉ xuất hiện trong hình.** Người không xem được hình sẽ mất dữ liệu. Hãy cung cấp nội dung tương đương trong văn bản hoặc bảng.

**Dùng ảnh tìm thấy trên Internet mà không xác minh quyền.** Việc ảnh có thể tải xuống không đồng nghĩa website được phép sử dụng.

**Không cập nhật ảnh chụp giao diện.** Giao diện cũ có thể khiến người đọc làm sai thao tác. Hãy kiểm tra phiên bản và ngày chụp.

**Chỉ kiểm tra liên kết bằng mã HTTP.** URL trả `200` vẫn có thể hiển thị nội dung sai. Hãy kiểm tra cả nội dung và ngữ cảnh đích đến.

**Dùng anchor text không mô tả.** “Xem thêm” không cho người dùng biết trang đích. Hãy dùng nhãn tự nhiên và cụ thể.

**Đặt `nofollow` cho mọi liên kết ngoài.** Thuộc tính liên kết cần phản ánh quan hệ thực tế và mục đích, không phải quy tắc áp dụng đồng loạt.

**Gán tác giả hoặc chuyên gia duyệt không đúng thực tế.** Thông tin tác giả cần trung thực và có trách nhiệm rõ ràng.

**Cập nhật ngày nhưng không cập nhật nội dung.** Ngày sửa phải phản ánh một lần rà soát hoặc thay đổi có ý nghĩa.

**Chỉ QA trên bản nháp.** Nội dung có thể bị thay đổi trong CMS hoặc lúc phát hành. Cần kiểm tra bản production sau khi xuất bản.

## 17. Checklist trước khi xuất bản

### Hình minh họa

- [ ] Mỗi hình có vai trò rõ ràng và hỗ trợ nội dung chính.
- [ ] Hình đúng sản phẩm, phiên bản, giao diện hoặc dữ liệu được mô tả.
- [ ] Biểu đồ có nhãn, đơn vị, nguồn và thời điểm phù hợp.
- [ ] Sơ đồ có luồng và nhãn chính xác.
- [ ] Nguồn, giấy phép và yêu cầu ghi công đã được xác minh.
- [ ] Không lộ dữ liệu cá nhân hoặc thông tin nội bộ không cần thiết.
- [ ] Alt phù hợp với vai trò hình; hình trang trí có alt rỗng.
- [ ] Caption và phần giải thích văn bản cung cấp đủ ngữ cảnh.
- [ ] Định dạng, dung lượng, kích thước và responsive đã được kiểm tra.
- [ ] Hình hiển thị đúng trên máy tính và thiết bị di động.

### Liên kết

- [ ] Anchor text mô tả đúng nội dung hoặc hành động ở trang đích.
- [ ] Liên kết nội bộ dẫn đến URL chuẩn và có ngữ cảnh.
- [ ] Liên kết ngoài dẫn đến nguồn phù hợp, đáng tin và còn giá trị.
- [ ] URL đích hoạt động và nội dung thực tế khớp với lời hứa của anchor.
- [ ] Không có liên kết hỏng, vòng lặp hoặc chuỗi redirect không cần thiết.
- [ ] Thuộc tính `rel` phản ánh đúng liên kết tài trợ, UGC hoặc quan hệ khác.
- [ ] Liên kết mở tab mới có thông báo phù hợp khi cần.
- [ ] Liên kết điều hướng hoạt động bằng bàn phím và có `href` hợp lệ.

### Tác giả và biên tập

- [ ] Tên tác giả và vai trò phản ánh đúng người tham gia.
- [ ] Hồ sơ tác giả có thông tin liên quan, chính xác và có thể xác minh.
- [ ] Người đánh giá chuyên môn có năng lực phù hợp với nội dung được duyệt.
- [ ] Ngày xuất bản và cập nhật phản ánh lịch sử thật.
- [ ] Dữ liệu có cấu trúc, nếu dùng, khớp thông tin hiển thị.
- [ ] Nguồn và tuyên bố quan trọng đã được kiểm tra.

### Phát hành

- [ ] Phiên bản staging đã được kiểm tra trên các thiết bị chính.
- [ ] Các lỗi chặn phát hành đã được xử lý.
- [ ] Người phê duyệt và người chịu trách nhiệm được ghi nhận.
- [ ] URL production được kiểm tra nhanh sau khi xuất bản.
- [ ] Có kế hoạch cập nhật hình, liên kết và hồ sơ khi thông tin thay đổi.

## 18. Bài tập tự kiểm tra

Một bài hướng dẫn SEO có ba hình, bốn liên kết và thông tin tác giả như sau:

- Hình 1 là ảnh chụp Search Console nhưng còn hiển thị email của nhân viên.
- Hình 2 là biểu đồ lượt nhấp, không có đơn vị thời gian hoặc nguồn dữ liệu.
- Hình 3 là ảnh trang trí không bổ sung thông tin.
- Một liên kết nội bộ đi qua hai lần chuyển hướng.
- Một liên kết ngoài dẫn đến bài viết cũ, trong khi tài liệu chính thức mới hơn đã có.
- Một liên kết affiliate chưa có công khai quan hệ thương mại.
- Byline ghi “chuyên gia Google” nhưng tác giả không có vai trò hoặc quan hệ đó.

**Yêu cầu:**

1. Phân loại từng vấn đề theo mức độ và nêu cách xử lý.
2. Đề xuất alt hoặc cách xử lý cho ba hình.
3. Mô tả cách sửa các liên kết nội bộ và ngoài.
4. Nêu thông tin cần xác minh lại ở byline và hồ sơ tác giả.
5. Xác định điều kiện tối thiểu để phê duyệt xuất bản.

**Gợi ý tự đối chiếu:**

- Hình 1 cần che email hoặc thay bằng ảnh dữ liệu đã ẩn danh; alt mô tả trạng thái hoặc thao tác liên quan.
- Hình 2 cần bổ sung đơn vị thời gian, nguồn và phạm vi; nếu không có dữ liệu gốc, không dùng như bằng chứng.
- Hình 3 là trang trí nên có thể dùng alt rỗng hoặc bỏ nếu không cần.
- Liên kết nội bộ nên được cập nhật trỏ thẳng đến URL cuối cùng.
- Liên kết ngoài nên ưu tiên tài liệu chính thức mới và phù hợp với tuyên bố.
- Liên kết affiliate cần công khai quan hệ thương mại và dùng thuộc tính phù hợp như `sponsored` khi áp dụng.
- Byline phải sửa thành vai trò thật; hồ sơ chỉ nêu kinh nghiệm có thể xác minh.
- Không xuất bản khi còn dữ liệu cá nhân chưa xử lý, dữ liệu biểu đồ thiếu căn cứ, liên kết thương mại không minh bạch hoặc danh tính tác giả sai.

### Câu hỏi củng cố

**Câu 1.** Khi nào hình ảnh nên có `alt=""`?

**Gợi ý trả lời:** Khi hình chỉ mang tính trang trí và không cung cấp thông tin hoặc chức năng cần truyền đạt. Nếu hình chứa thông tin quan trọng, cần alt hoặc mô tả tương đương.

**Câu 2.** Một liên kết trả mã `200` có chắc chắn là liên kết tốt không?

**Gợi ý trả lời:** Không. Cần kiểm tra nội dung thực tế, mức liên quan với anchor, tính cập nhật và độ tin cậy của trang đích.

**Câu 3.** Có nên thêm `nofollow` cho mọi liên kết ngoài không?

**Gợi ý trả lời:** Không. Thuộc tính cần phản ánh quan hệ cụ thể. Liên kết tài trợ có thể dùng `sponsored`, nội dung do người dùng tạo có thể dùng `ugc`, còn liên kết biên tập thông thường không cần tự động gắn `nofollow`.

**Câu 4.** Vì sao cần phân biệt tác giả và người đánh giá chuyên môn?

**Gợi ý trả lời:** Hai người có thể đảm nhiệm trách nhiệm khác nhau. Mô tả đúng vai trò giúp người đọc hiểu ai viết và ai xác minh nội dung trong phạm vi chuyên môn.

**Câu 5.** Vì sao phải kiểm tra lại trang production sau khi xuất bản?

**Gợi ý trả lời:** CMS, mẫu trang hoặc quá trình phát hành có thể thay đổi hình, URL, liên kết và byline. QA staging không bảo đảm bản production giống hệt phiên bản đã duyệt.

## 19. Nguồn tham khảo

- **Google Search Central – Google Images SEO best practices:** https://developers.google.com/search/docs/appearance/google-images — hướng dẫn về hình ảnh, ngữ cảnh, văn bản thay thế và khả năng khám phá hình.
- **Google Search Central – Links crawlable:** https://developers.google.com/search/docs/crawling-indexing/links-crawlable — cách tạo liên kết HTML có thể được thu thập dữ liệu.
- **Google Search Central – Spam policies for Google web search, link spam:** https://developers.google.com/search/docs/essentials/spam-policies#link-spam — chính sách về liên kết thao túng và thuộc tính liên kết.
- **Google Search Central – Creating helpful, reliable, people-first content:** https://developers.google.com/search/docs/fundamentals/creating-helpful-content — nguyên tắc về nội dung hữu ích, nguồn gốc và người tạo nội dung.
- **Google Search Central – Article structured data:** https://developers.google.com/search/docs/appearance/structured-data/article — cách mô tả bài viết và thông tin tác giả bằng dữ liệu có cấu trúc.
- **Google Search Central – Profile page structured data:** https://developers.google.com/search/docs/appearance/structured-data/profile-page — hướng dẫn về dữ liệu có cấu trúc cho trang hồ sơ khi phù hợp.
- **W3C WAI – Images Tutorial:** https://www.w3.org/WAI/tutorials/images/ — cách lựa chọn văn bản thay thế theo mục đích hình ảnh.
- **W3C WAI – Link Purpose:** https://www.w3.org/WAI/WCAG22/Understanding/link-purpose-in-context.html — nguyên tắc giúp người dùng hiểu mục đích của liên kết.

Tài liệu của Google mô tả cách hỗ trợ hình ảnh, liên kết và dữ liệu có cấu trúc trong tìm kiếm; tài liệu W3C tập trung vào khả năng truy cập. Quyền sử dụng hình, quyền riêng tư và yêu cầu công khai quan hệ thương mại cần được kiểm tra theo giấy phép, thỏa thuận và quy định áp dụng tại thị trường của website.

## Kết luận

Trước khi xuất bản, hãy xác nhận mỗi hình có vai trò rõ ràng, chính xác, được phép sử dụng và có văn bản thay thế phù hợp; mọi liên kết cần dẫn đến đúng tài nguyên, có anchor mô tả và hoạt động ổn định; thông tin tác giả và người đánh giá phải trung thực, có trách nhiệm rõ ràng. Kết hợp kiểm tra thủ công với công cụ crawl, kiểm tra khả năng truy cập và rà soát bản production. Lưu lại người QA, lỗi, cách xử lý và quyết định phê duyệt để nội dung được phát hành nhất quán và có thể duy trì về sau.
