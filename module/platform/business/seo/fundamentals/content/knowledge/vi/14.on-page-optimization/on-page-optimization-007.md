# Thiết kế bảng, danh sách và mục lục để hỗ trợ tra cứu

Bảng, danh sách và mục lục giúp người đọc tìm thông tin nhanh, so sánh dữ liệu và nắm được cấu trúc của một trang dài. Trong tối ưu trên trang (on-page SEO), các thành phần này góp phần làm nội dung dễ đọc, dễ quét và dễ sử dụng trên nhiều thiết bị. Chúng cũng giúp biên tập viên trình bày thông tin chính xác, duy trì cấu trúc nhất quán và tạo các đường dẫn nội bộ phù hợp.

Tuy nhiên, thêm nhiều bảng, danh sách hoặc mục lục không tự động làm một trang tốt hơn. Mỗi thành phần cần giải quyết một nhu cầu cụ thể. Bảng phù hợp với dữ liệu có quan hệ theo hàng và cột; danh sách phù hợp với các mục cùng loại hoặc một chuỗi bước; mục lục phù hợp với trang đủ dài và có nhiều phần mà người đọc muốn truy cập trực tiếp.

Bài học này trình bày cách chọn đúng hình thức, tổ chức thông tin, viết HTML có ngữ nghĩa, tối ưu khả năng sử dụng trên thiết bị di động, hỗ trợ khả năng tiếp cận và kiểm tra hiệu quả của bảng, danh sách và mục lục trong một trang SEO.

## 1. Vai trò của bảng, danh sách và mục lục trong nội dung SEO

Ba thành phần này phục vụ các kiểu tra cứu khác nhau:

- **Bảng (table):** tổ chức dữ liệu theo hàng và cột để người đọc đối chiếu nhiều đối tượng theo cùng tiêu chí.
- **Danh sách (list):** trình bày các mục cùng nhóm, các lựa chọn hoặc các bước theo một trật tự.
- **Mục lục (table of contents – TOC):** tóm tắt cấu trúc trang và cung cấp liên kết đến các phần quan trọng.

Ví dụ trong bài hướng dẫn chọn phần mềm quản lý kho:

- Bảng so sánh các gói phần mềm theo số lượng kho, tính năng và mức giá.
- Danh sách các bước kiểm tra nhu cầu trước khi chọn giải pháp.
- Mục lục liên kết đến phần tính năng, chi phí, tích hợp, bảo mật và câu hỏi thường gặp.

Người đọc có thể quét nhanh các tiêu chí, so sánh lựa chọn và chuyển đến đúng phần họ cần. Cách trình bày rõ ràng cũng giúp nội dung dễ được cập nhật và giảm nguy cơ bỏ sót thông tin quan trọng.

### 1.1. Hỗ trợ người đọc quét nội dung

Nhiều người không đọc trang theo thứ tự từ đầu đến cuối. Họ thường tìm tiêu đề, con số, từ khóa, bảng hoặc danh sách để xác định đoạn có câu trả lời. Bố cục tốt giúp họ nhanh chóng hiểu:

- Trang đang giải quyết vấn đề gì.
- Có những phần nào.
- Thông tin nào cần so sánh.
- Các bước thực hiện theo thứ tự nào.
- Phần nào cần đọc sâu hơn.

Bảng và danh sách nên làm rõ nội dung, không dùng để che giấu phần giải thích cần thiết. Nếu người đọc phải đoán ý nghĩa của cột, thuật ngữ hoặc ký hiệu, thành phần trình bày chưa đạt mục tiêu.

### 1.2. Hỗ trợ cấu trúc và ngữ nghĩa trang

HTML có ngữ nghĩa giúp trình duyệt, công nghệ hỗ trợ và công cụ tìm kiếm hiểu loại nội dung được trình bày. Ví dụ, phần tử bảng cho biết dữ liệu có quan hệ hàng-cột; danh sách có thứ tự cho biết các mục có trình tự; phần tử điều hướng giúp nhận diện khu vực chứa các liên kết mục lục.

Điều này giúp cấu trúc trang rõ hơn và hỗ trợ khả năng sử dụng. Tuy nhiên, không nên xem việc dùng bảng, danh sách hoặc mục lục là tín hiệu xếp hạng độc lập hay bảo đảm có rich result. Giá trị SEO chủ yếu đến từ nội dung hữu ích, cấu trúc hợp lý, khả năng truy cập và trải nghiệm người dùng.

### 1.3. Giúp nội dung dễ duy trì

Khi thông tin được trình bày có cấu trúc, nhóm biên tập có thể:
- Xác định chính xác dữ liệu nào cần cập nhật.
- So sánh phiên bản trước và sau.
- Phát hiện ô trống, đơn vị không nhất quán hoặc bước bị thiếu.
- Tái sử dụng dữ liệu có kiểm soát trên các trang liên quan.
- Giảm sai lệch giữa nội dung trong bài và thông tin sản phẩm thực tế.

Ví dụ, nếu giá và giới hạn tính năng thay đổi, một bảng so sánh có nguồn dữ liệu rõ ràng sẽ dễ rà soát hơn nhiều đoạn văn rải rác.

## 2. Chọn đúng hình thức trình bày

Trước khi thêm bảng hoặc danh sách, hãy xác định người đọc cần thực hiện thao tác nào.

| Nhu cầu của người đọc | Hình thức phù hợp | Ví dụ |
|---|---|---|
| So sánh nhiều đối tượng theo cùng tiêu chí | Bảng | So sánh gói dịch vụ |
| Xem các lựa chọn cùng nhóm | Danh sách không thứ tự | Các loại hình tích hợp |
| Thực hiện các bước theo trình tự | Danh sách có thứ tự | Quy trình kiểm tra URL |
| Xem định nghĩa và mô tả theo cặp | Danh sách mô tả | Thuật ngữ và giải thích |
| Đi nhanh đến một phần trong trang dài | Mục lục | Mục lục bài hướng dẫn chuyên sâu |
| Hiểu một kết luận hoặc ngoại lệ | Đoạn văn ngắn kèm ví dụ | Giải thích giới hạn của bảng |

Không nên biến mọi nội dung thành bảng chỉ vì bảng trông gọn. Một đoạn văn giải thích quan hệ nguyên nhân-kết quả thường dễ hiểu hơn bảng có nhiều ô chứa cả câu dài. Ngược lại, so sánh năm gói dịch vụ theo sáu tiêu chí sẽ khó theo dõi nếu viết thành nhiều đoạn văn lặp lại.

### 2.1. Dùng bảng khi các dữ liệu có cùng cấu trúc

Bảng phù hợp khi mỗi hàng là một đối tượng hoặc trường hợp và mỗi cột là một thuộc tính có thể so sánh. Các giá trị trong cùng một cột nên cùng loại và cùng đơn vị.

Ví dụ:

| Gói | Số kho hỗ trợ | Người dùng | Hỗ trợ tích hợp |
|---|---:|---:|---|
| Cơ bản | 1 | 3 | CSV |
| Tiêu chuẩn | 5 | 10 | API và CSV |
| Nâng cao | Không giới hạn theo hợp đồng | Theo hợp đồng | API và tích hợp tùy chỉnh |

Bảng này có ý nghĩa vì người đọc đang so sánh các gói theo cùng tiêu chí. Cần giải thích điều kiện “không giới hạn theo hợp đồng” nếu nó phụ thuộc thỏa thuận riêng; không để một giá trị có vẻ tuyệt đối khi thực tế có điều kiện.

### 2.2. Dùng danh sách khi các mục có quan hệ cùng nhóm

Ví dụ, một checklist trước khi xuất bản trang có thể gồm:

- Tiêu đề phản ánh đúng nội dung.
- URL chuẩn có thể truy cập.
- Trang không bị chặn lập chỉ mục ngoài ý muốn.
- Liên kết nội bộ hoạt động.
- Ảnh có văn bản thay thế phù hợp.
- CTA dẫn đến đúng điểm đến.

Các mục không cần đối chiếu theo cột, nên danh sách dễ đọc hơn bảng.

### 2.3. Dùng danh sách có thứ tự khi thứ tự quan trọng

Ví dụ:

1. Xác định URL cần kiểm tra.
2. Kiểm tra mã trạng thái HTTP.
3. Xem chỉ thị robots và canonical.
4. Kiểm tra nội dung chính có thể truy cập không.
5. Đối chiếu trạng thái trong Search Console.
6. Ghi nhận kết quả và hành động tiếp theo.

Nếu đảo thứ tự sẽ làm thay đổi quy trình, danh sách có thứ tự phù hợp hơn dấu đầu dòng.

### 2.4. Dùng mục lục khi trang đủ dài hoặc có nhiều nhiệm vụ tra cứu

Mục lục có ích khi trang có nhiều phần độc lập, người đọc có thể muốn truy cập một phần cụ thể hoặc nội dung được dùng như tài liệu tham khảo. Một bài ngắn với ba heading không nhất thiết cần mục lục riêng.

Mục lục không phải yêu cầu bắt buộc của SEO. Hãy cân nhắc độ dài, số phần, thiết bị và hành vi người đọc trước khi thêm.

## 3. Thiết kế bảng dễ hiểu và có giá trị

Một bảng tốt giúp người đọc trả lời câu hỏi nhanh hơn. Để làm được điều đó, cần xác định mục tiêu, chọn cột, viết tiêu đề rõ, cung cấp ngữ cảnh và giữ dữ liệu nhất quán.

### 3.1. Xác định câu hỏi mà bảng cần trả lời

Trước khi tạo bảng, hãy viết câu hỏi cụ thể:

- Gói nào phù hợp với doanh nghiệp có nhiều kho?
- Trang nào cần được cập nhật trước?
- Các phương pháp nào có chi phí và giới hạn khác nhau?
- Chỉ số nào dùng để đo từng mục tiêu?
- Phiên bản nội dung nào thay đổi và vì sao?

Nếu chưa xác định được câu hỏi, bảng có thể chỉ là tập hợp dữ liệu không giúp người đọc ra quyết định.

### 3.2. Chọn cột theo tiêu chí thực sự cần so sánh

Mỗi cột nên có một mục đích. Tránh thêm quá nhiều cột chỉ vì dữ liệu có sẵn.

Ví dụ bảng so sánh công cụ SEO có thể gồm:

| Công cụ | Nghiên cứu từ khóa | Theo dõi thứ hạng | Kiểm tra kỹ thuật | Mô hình chi phí |
|---|---|---|---|---|
| Công cụ A | Có | Có | Có | Thuê bao |
| Công cụ B | Có giới hạn | Có | Không | Miễn phí và gói trả phí |
| Công cụ C | Có | Không | Có | Theo dự án |

Đây chỉ là ví dụ cấu trúc, không phải đánh giá sản phẩm cụ thể. Nếu so sánh công cụ thật, cần xác minh tính năng, giới hạn gói, thị trường và ngày kiểm tra.

### 3.3. Đặt tiêu đề bảng và tiêu đề cột cụ thể

Tiêu đề nên nói rõ đối tượng và phạm vi. “Bảng so sánh” quá chung chung; “So sánh giới hạn người dùng và số kho theo từng gói” cụ thể hơn.

Tiêu đề cột nên ngắn nhưng không mơ hồ:
- “Chi phí” nên ghi đơn vị và chu kỳ, ví dụ “Giá/tháng”.
- “Tốc độ” cần nêu đơn vị hoặc phương pháp đo nếu có.
- “Có” và “Không” cần được định nghĩa nếu điều kiện sử dụng phức tạp.
- “Cập nhật” nên cho biết cập nhật vào ngày nào hoặc theo nguồn nào.

Nếu bảng có thể bị tách khỏi đoạn văn khi người đọc chia sẻ hoặc dùng công nghệ hỗ trợ, tiêu đề và caption càng quan trọng.

### 3.4. Cung cấp đơn vị và phạm vi dữ liệu

Không ghi số liệu mà thiếu đơn vị hoặc kỳ đo. Ví dụ:
- 120 có thể là lượt truy cập, phút, phần trăm hay sản phẩm.
- 2.5 có thể là giây, điểm đánh giá hoặc triệu đồng.
- Giá có thể là theo tháng, theo năm, chưa gồm thuế hoặc theo một số lượng người dùng.

Hãy nêu:
- Đơn vị đo.
- Khoảng thời gian.
- Thị trường hoặc khu vực.
- Phiên bản sản phẩm.
- Điều kiện áp dụng.
- Nguồn và ngày kiểm tra khi dữ liệu có thể thay đổi.

Ví dụ:

| Chỉ số | Giá trị | Phạm vi |
|---|---:|---|
| Lượt nhấp tự nhiên | 12.400 | Google Search, tháng 10 |
| CTR | 3,2% | Cùng bộ lọc trang và truy vấn |
| Thời gian tải đo được | 2,1 giây | Mẫu kiểm tra di động trong phòng lab |

Đây là số liệu giả định để minh họa. Khi dùng dữ liệu thật, phải nêu công cụ, cách lọc và điều kiện đo để người đọc hiểu đúng.

### 3.5. Không để ô trống gây hiểu nhầm

Ô trống có thể mang nhiều nghĩa: không có dữ liệu, không áp dụng, chưa xác minh hoặc bị bỏ sót. Hãy dùng cách ghi rõ:

- “Không áp dụng” khi tiêu chí không liên quan.
- “Chưa có dữ liệu” khi chưa thu thập được.
- “Chưa xác minh” khi thông tin cần kiểm tra.
- “Không hỗ trợ” khi đã xác nhận tính năng không có.
- Dấu gạch ngang chỉ khi có chú giải giải thích rõ.

Không tự điền “0” nếu số liệu chưa biết. Giá trị bằng không và không có dữ liệu là hai trạng thái khác nhau.

### 3.6. Sắp xếp hàng theo logic người đọc

Có thể sắp xếp:
- Theo mức độ quan trọng.
- Theo thứ tự quy trình.
- Theo nhóm sản phẩm.
- Theo mức giá tăng dần.
- Theo thời gian.
- Theo thứ tự từ tổng quan đến chuyên sâu.

Nêu tiêu chí sắp xếp nếu nó ảnh hưởng đến cách hiểu. Không nên sắp xếp ngẫu nhiên hoặc thay đổi thứ tự giữa các phiên bản nếu người đọc cần đối chiếu.

### 3.7. Giữ nội dung trong ô ngắn gọn

Một ô bảng chứa nhiều đoạn văn dài làm bảng khó quét và khó sử dụng trên màn hình nhỏ. Nếu cần giải thích dài:
- Rút gọn thành kết luận hoặc cụm từ.
- Đưa chi tiết vào đoạn văn bên dưới.
- Liên kết đến trang giải thích chuyên sâu.
- Tách thành hai bảng theo mục tiêu.
- Chuyển phần mô tả thành danh sách.

Bảng nên là bản tóm tắt có cấu trúc, không phải nơi nhồi toàn bộ bài viết.

## 4. HTML ngữ nghĩa cho bảng

Dùng phần tử HTML đúng mục đích giúp trình duyệt và công nghệ hỗ trợ hiểu quan hệ dữ liệu. Không tạo bảng bằng cách dùng các phần tử trình bày chung hoặc ảnh chụp bảng.

### 4.1. Cấu trúc bảng cơ bản

Một bảng dữ liệu đơn giản có thể dùng:

- Phần tử table để bao bảng.
- Caption để đặt tên hoặc mô tả bảng.
- Thead để nhóm hàng tiêu đề.
- Tbody để nhóm dữ liệu.
- Th để đánh dấu ô tiêu đề.
- Td để đánh dấu ô dữ liệu.

Ví dụ:

~~~html
<table>
  <caption>So sánh ba gói phần mềm quản lý kho</caption>
  <thead>
    <tr>
      <th scope="col">Gói</th>
      <th scope="col">Số kho</th>
      <th scope="col">Người dùng</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Cơ bản</th>
      <td>1</td>
      <td>3</td>
    </tr>
    <tr>
      <th scope="row">Tiêu chuẩn</th>
      <td>5</td>
      <td>10</td>
    </tr>
  </tbody>
</table>
~~~

Ở đây, tên gói là tiêu đề của hàng nên dùng th với scope row. Các thuộc tính số kho và người dùng là tiêu đề cột nên dùng th với scope col. Điều này giúp công nghệ hỗ trợ xác định dữ liệu đang được đọc thuộc hàng và cột nào.

### 4.2. Dùng caption để cung cấp ngữ cảnh

Caption nên mô tả bảng ngắn gọn. Nếu có phạm vi hoặc thời điểm quan trọng, có thể đưa vào caption hoặc câu giới thiệu ngay trước bảng.

Ví dụ:
- “Bảng 1. Các bước kiểm tra trang trước khi xuất bản.”
- “So sánh giá niêm yết của ba gói, kiểm tra ngày 15/10/2026.”
- “Các chỉ số SEO và nguồn dữ liệu tương ứng.”

Không dùng caption để nhồi từ khóa. Tên bảng cần mô tả nội dung thật.

### 4.3. Dùng tiêu đề hàng và cột đúng cách

Không dùng td cho tất cả ô nếu một số ô thực chất là tiêu đề. Các tiêu đề giúp người dùng hiểu quan hệ giữa dữ liệu.

Với bảng đơn giản:
- scope col dùng cho tiêu đề cột.
- scope row dùng cho tiêu đề hàng.

Với bảng phức tạp có nhiều tầng tiêu đề, có thể cần id cho từng ô tiêu đề và headers trên ô dữ liệu để xác định rõ các tiêu đề liên quan. Tuy nhiên, nếu bảng quá phức tạp để mô tả mối quan hệ, nên cân nhắc chia thành nhiều bảng nhỏ.

### 4.4. Ví dụ bảng có nhiều nhóm cột

~~~html
<table>
  <caption>Chỉ số hiệu suất tìm kiếm theo thiết bị</caption>
  <colgroup>
    <col>
    <col span="2">
  </colgroup>
  <thead>
    <tr>
      <th rowspan="2" scope="col">Thiết bị</th>
      <th colspan="2" scope="colgroup">Hiệu suất tìm kiếm</th>
    </tr>
    <tr>
      <th scope="col">Lượt nhấp</th>
      <th scope="col">CTR</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Di động</th>
      <td>8.200</td>
      <td>3,4%</td>
    </tr>
    <tr>
      <th scope="row">Máy tính</th>
      <td>4.100</td>
      <td>4,1%</td>
    </tr>
  </tbody>
</table>
~~~

Ví dụ này dùng tiêu đề nhóm cho hai cột cùng thuộc nhóm hiệu suất tìm kiếm. Với bảng nhiều tầng phức tạp hơn, hãy kiểm tra khả năng tiếp cận bằng trình đọc màn hình; không mặc định chỉ cần thêm rowspan và colspan là đủ.

### 4.5. Không dùng bảng để dàn trang

Bảng dữ liệu có hàng và cột liên hệ với nhau về mặt thông tin. Không dùng table để đặt logo bên trái, nội dung bên phải hoặc chia cột bố cục trang. Dùng CSS Grid hoặc Flexbox cho bố cục giao diện.

Dùng bảng sai mục đích khiến công nghệ hỗ trợ đọc cấu trúc không đúng, làm trang khó thích ứng và tăng công sức bảo trì.

## 5. Thiết kế bảng thân thiện với thiết bị di động

Bảng nhiều cột thường khó đọc trên điện thoại. Nếu chỉ thu nhỏ chữ để ép toàn bộ dữ liệu vào màn hình, người dùng có thể phải phóng to hoặc bỏ qua thông tin.

### 5.1. Giảm số cột trước khi dùng cuộn ngang

Trước tiên hãy hỏi:
- Cột nào thực sự cần để ra quyết định?
- Có thể gộp thông tin cùng mục tiêu không?
- Có thể tách thành hai bảng nhỏ không?
- Có thể chuyển một số tiêu chí thành danh sách dưới mỗi đối tượng không?
- Có thể đưa chi tiết ít quan trọng sang phần giải thích không?

Không phải mọi bảng đều cần hiển thị mọi thuộc tính trên điện thoại. Hãy ưu tiên các trường quan trọng nhất cho nhiệm vụ của người dùng.

### 5.2. Dùng vùng cuộn ngang khi cần thiết

Nếu bảng thực sự cần nhiều cột, có thể đặt nó trong một vùng cuộn ngang và báo rõ cho người dùng rằng còn nội dung ở bên phải.

~~~html
<div class="table-scroll" role="region"
     aria-label="Bảng so sánh tính năng có thể cuộn ngang"
     tabindex="0">
  <table>
    <caption>So sánh tính năng của các gói</caption>
    <thead>
      <tr>
        <th scope="col">Gói</th>
        <th scope="col">Số kho</th>
        <th scope="col">API</th>
        <th scope="col">Báo cáo</th>
        <th scope="col">Hỗ trợ</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <th scope="row">Cơ bản</th>
        <td>1</td>
        <td>Không</td>
        <td>Cơ bản</td>
        <td>Email</td>
      </tr>
    </tbody>
  </table>
</div>
~~~

CSS minh họa:

~~~css
.table-scroll {
  max-width: 100%;
  overflow-x: auto;
}

.table-scroll:focus {
  outline: 2px solid currentColor;
  outline-offset: 2px;
}

.table-scroll table {
  min-width: 40rem;
  border-collapse: collapse;
}
~~~

Vùng cuộn cần có chỉ dẫn phù hợp và có thể nhận focus bằng bàn phím. Hãy kiểm tra trên thiết bị thật, vì cách cuộn và dấu hiệu hiển thị phụ thuộc trình duyệt và thiết kế.

### 5.3. Chuyển bảng thành các khối trên màn hình nhỏ

Một số bảng có thể chuyển thành các khối nội dung theo từng đối tượng. Khi làm vậy, cần bảo đảm tên thuộc tính vẫn hiển thị rõ và quan hệ dữ liệu không bị mất.

Ví dụ, thay vì ép bảng 6 cột, có thể trình bày mỗi gói thành một thẻ với tên gói, giá, số kho, số người dùng và giới hạn. Tuy nhiên, không nên biến mọi bảng thành thẻ nếu người dùng cần đối chiếu nhiều giá trị trên cùng một hàng.

### 5.4. Kiểm tra tính dễ đọc và thao tác

- Chữ đủ lớn và có độ tương phản tốt.
- Tiêu đề cột không bị cắt mất nghĩa.
- Số liệu có đơn vị.
- Người dùng biết bảng có thể cuộn ngang.
- Vùng cuộn không làm toàn bộ trang cuộn ngang.
- Nội dung không bị che bởi sticky header hoặc thanh công cụ.
- Trình đọc màn hình vẫn xác định được tiêu đề và ô dữ liệu.

## 6. Dùng danh sách đúng ngữ nghĩa và đúng mục đích

Danh sách giúp nhóm các mục có quan hệ. HTML có ba loại chính thường dùng: danh sách không thứ tự, danh sách có thứ tự và danh sách mô tả.

### 6.1. Danh sách không thứ tự

Dùng danh sách không thứ tự khi các mục ngang hàng và không có trình tự bắt buộc.

~~~html
<ul>
  <li>Nghiên cứu từ khóa</li>
  <li>Phân tích ý định tìm kiếm</li>
  <li>Tối ưu cấu trúc nội dung</li>
  <li>Đo lường hiệu suất</li>
</ul>
~~~

Có thể sắp xếp các mục theo mức độ quan trọng hoặc nhóm logic, nhưng thứ tự không làm thay đổi quy trình. Nếu người đọc có thể bắt đầu từ bất kỳ mục nào, danh sách không thứ tự thường phù hợp.

### 6.2. Danh sách có thứ tự

Dùng danh sách có thứ tự khi thứ tự các bước có ý nghĩa.

~~~html
<ol>
  <li>Thu thập URL và dữ liệu hiện có.</li>
  <li>Kiểm tra trạng thái HTTP và khả năng truy cập.</li>
  <li>Đối chiếu canonical và chỉ thị robots.</li>
  <li>Kiểm tra nội dung và liên kết nội bộ.</li>
  <li>Ghi nhận kết quả và ưu tiên hành động.</li>
</ol>
~~~

Nếu quy trình có thể được thực hiện theo nhiều thứ tự khác nhau, không nên đánh số chỉ để làm danh sách trông có vẻ hệ thống. Có thể dùng danh sách không thứ tự hoặc chia thành các nhóm công việc.

### 6.3. Danh sách mô tả

Danh sách mô tả phù hợp với các thuật ngữ hoặc tên mục đi kèm phần giải thích.

~~~html
<dl>
  <dt>CTR</dt>
  <dd>Tỷ lệ lượt nhấp trên số lượt hiển thị.</dd>
  <dt>Canonical</dt>
  <dd>Tín hiệu khai báo URL chuẩn cho một nội dung.</dd>
  <dt>Breadcrumb</dt>
  <dd>Đường dẫn phân cấp giúp người đọc biết vị trí trang.</dd>
</dl>
~~~

Không nên dùng danh sách mô tả cho mọi đoạn có tiêu đề và nội dung. Nếu cấu trúc thực chất là heading rồi đến đoạn văn, dùng heading và paragraph sẽ rõ ràng hơn.

### 6.4. Danh sách lồng nhau

Có thể lồng danh sách khi một mục có các mục con thuộc cùng nhóm.

~~~html
<ul>
  <li>
    Tối ưu nội dung
    <ul>
      <li>Tiêu đề và heading</li>
      <li>Hình ảnh và văn bản thay thế</li>
      <li>Bảng và danh sách</li>
    </ul>
  </li>
  <li>Kiểm tra kỹ thuật</li>
  <li>Đo lường hiệu quả</li>
</ul>
~~~

Chỉ lồng khi có quan hệ cha-con rõ ràng. Tránh lồng quá nhiều cấp vì người đọc khó theo dõi và giao diện di động trở nên dài, rối.

## 7. Viết các mục trong danh sách rõ và nhất quán

Danh sách tốt cần có cấu trúc ngôn ngữ nhất quán. Nếu các mục cùng cấp, nên dùng cách diễn đạt tương tự.

### 7.1. Giữ cấu trúc song song

Ví dụ chưa nhất quán:

- Kiểm tra tiêu đề.
- Liên kết nội bộ cần được rà soát.
- Tối ưu hóa hình ảnh và có thể cải thiện tốc độ.
- Đo lường.

Có thể chỉnh thành:

- Kiểm tra tiêu đề.
- Rà soát liên kết nội bộ.
- Tối ưu hình ảnh.
- Đo lường hiệu suất.

Các mục đều bắt đầu bằng động từ, giúp người đọc quét nhanh.

### 7.2. Mỗi mục tập trung vào một ý

Nếu một mục chứa nhiều nhiệm vụ không liên quan, hãy tách thành các mục riêng. Nếu một mục cần giải thích, thêm một câu mô tả bên dưới thay vì ghép nhiều mệnh đề vào cùng một dòng.

Ví dụ:

- Kiểm tra URL.
  - Xác minh mã trạng thái.
  - Kiểm tra canonical.
  - Kiểm tra chỉ thị robots.

Cấu trúc này chỉ nên dùng khi ba thao tác thực sự là các phần của cùng một nhiệm vụ.

### 7.3. Dùng câu mở đầu để giải thích tiêu chí

Một danh sách nên có câu dẫn nêu rõ người đọc đang xem gì và vì sao các mục được liệt kê.

Ví dụ:

“Trước khi xuất bản trang, hãy kiểm tra sáu yếu tố sau để giảm lỗi về nội dung và khả năng truy cập:”

Câu dẫn giúp danh sách không xuất hiện đột ngột và làm rõ phạm vi của các mục.

### 7.4. Không dùng danh sách thay cho lập luận

Danh sách phù hợp với các mục độc lập, nhưng không thay thế phần giải thích quan hệ nhân quả, điều kiện hoặc ngoại lệ.

Ví dụ, nếu giải thích vì sao một trang có CTR thấp, cần phân tích truy vấn, vị trí, bố cục SERP, tiêu đề và thiết bị. Một danh sách các nguyên nhân không có mối liên hệ sẽ không đủ để người đọc chẩn đoán.

### 7.5. Kiểm soát độ dài

- Dùng mục ngắn cho checklist hoặc các lựa chọn.
- Thêm mô tả khi người đọc cần biết lý do hoặc điều kiện.
- Tách danh sách dài thành nhóm có heading.
- Tránh biến mỗi câu trong bài thành một bullet.
- Nếu danh sách vượt quá khả năng quét nhanh, cân nhắc bảng hoặc chia thành các phần.

Không có giới hạn số mục cố định. Hãy dựa vào độ phức tạp và nhiệm vụ người đọc.

## 8. Thiết kế mục lục hữu ích

Mục lục là một nhóm liên kết đến các phần trong cùng trang. Nó giúp người đọc hiểu cấu trúc và chuyển đến phần cần tra cứu.

### 8.1. Khi nào nên có mục lục?

Mục lục thường hữu ích khi:
- Trang dài và có nhiều phần lớn.
- Người đọc thường chỉ cần một phần cụ thể.
- Nội dung được dùng như tài liệu tham khảo hoặc hướng dẫn.
- Có nhiều chủ đề con và quan hệ phân cấp rõ.
- Người đọc cần quay lại các phần trong cùng trang.

Mục lục có thể không cần thiết khi:
- Trang ngắn và chỉ có vài heading.
- Các phần rất ngắn, người đọc dễ quét toàn trang.
- Một danh sách liên kết sẽ lặp lại điều hướng chính.
- Mục lục chiếm nhiều không gian hơn giá trị nó mang lại.

### 8.2. Chọn heading đưa vào mục lục

Thông thường, mục lục nên bao gồm các heading cấp cao và có thể thêm một số heading cấp dưới nếu chúng giúp tra cứu. Không cần liệt kê mọi heading nhỏ, chú thích hoặc câu hỏi phụ.

Ví dụ cấu trúc:

- Tổng quan
- Cách chọn bảng phù hợp
- HTML ngữ nghĩa cho bảng
- Danh sách và thứ tự
- Thiết kế mục lục
- Kiểm tra trên thiết bị di động
- Đo lường và cập nhật

Mục lục cần phản ánh đúng thứ tự nội dung trên trang. Không đưa liên kết đến phần không tồn tại hoặc dùng nhãn khác với tiêu đề khiến người đọc khó nhận diện.

### 8.3. Giữ cấu trúc phân cấp rõ

Nếu mục lục có heading cấp hai và cấp ba, hãy thể hiện quan hệ lồng nhau. Không đưa mọi heading vào cùng một cấp khiến người đọc không hiểu phần nào thuộc phần nào.

Ví dụ:

~~~html
<nav aria-label="Mục lục">
  <ol>
    <li><a href="#chon-hinh-thuc">Chọn hình thức trình bày</a></li>
    <li>
      <a href="#thiet-ke-bang">Thiết kế bảng</a>
      <ol>
        <li><a href="#tieu-de-bang">Tiêu đề bảng</a></li>
        <li><a href="#html-ngu-nghia">HTML ngữ nghĩa</a></li>
      </ol>
    </li>
    <li><a href="#thiet-ke-danh-sach">Thiết kế danh sách</a></li>
  </ol>
</nav>
~~~

Các liên kết cần trỏ đến ID duy nhất của heading tương ứng. Ví dụ trên chỉ minh họa cấu trúc; các ID phải khớp với ID thực tế trên trang.

### 8.4. Không làm mục lục quá dài

Nếu mục lục có hàng chục liên kết cấp sâu, nó có thể trở thành một bản sao của toàn bộ trang. Hãy ưu tiên các phần người đọc có khả năng cần truy cập trực tiếp.

Có thể:
- Chỉ hiển thị heading cấp hai.
- Hiển thị một số heading cấp ba quan trọng.
- Dùng nhóm mục có thể thu gọn nếu trải nghiệm vẫn dễ hiểu và truy cập.
- Giữ mục lục ngắn trên điện thoại hoặc cung cấp cách mở rộng rõ ràng.

Không ẩn toàn bộ liên kết mục lục sau JavaScript theo cách khiến người dùng hoặc bot không thể truy cập khi cần.

## 9. Tạo liên kết mục lục và ID ổn định

Mục lục chỉ hữu ích khi các liên kết hoạt động. Mỗi mục cần trỏ đến một phần có ID duy nhất.

### 9.1. Dùng ID duy nhất cho heading

Ví dụ:

~~~html
<h2 id="thiet-ke-bang">Thiết kế bảng dễ hiểu</h2>
<p>Nội dung phần bảng...</p>
~~~

Liên kết mục lục tương ứng:

~~~html
<a href="#thiet-ke-bang">Thiết kế bảng dễ hiểu</a>
~~~

ID cần:
- Duy nhất trong trang.
- Ngắn và mô tả đúng phần.
- Ổn định khi chỉnh sửa câu chữ nếu có thể.
- Không chứa khoảng trắng.
- Không bị trùng do công cụ tự sinh hoặc biên tập viên đặt thủ công.

### 9.2. Cẩn trọng khi đổi tiêu đề hoặc ID

Nếu đổi heading nhưng giữ ID, liên kết cũ vẫn hoạt động miễn là ID không thay đổi. Nếu đổi ID, cần cập nhật mục lục và các liên kết nội bộ trỏ đến fragment cũ.

Với nội dung có thể được chia sẻ bằng liên kết trực tiếp đến một phần, ID ổn định giúp tránh làm hỏng các URL fragment đã được người dùng lưu hoặc chia sẻ.

### 9.3. Bù khoảng trống cho sticky header

Nếu website có thanh điều hướng cố định ở đầu màn hình, khi nhấp mục lục, heading đích có thể bị che khuất. Có thể dùng CSS:

~~~css
h2[id],
h3[id] {
  scroll-margin-top: 6rem;
}
~~~

Giá trị khoảng cách cần điều chỉnh theo chiều cao header và thiết bị. Nếu mục lục liên kết đến nhiều cấp heading, bổ sung các selector tương ứng.

### 9.4. Kiểm tra liên kết fragment

Sau khi xuất bản:
- Nhấp từng mục trong mục lục.
- Kiểm tra heading đích có xuất hiện đúng vị trí không.
- Kiểm tra không có ID trùng.
- Thử bàn phím và thiết bị di động.
- Kiểm tra liên kết khi tiêu đề có dấu tiếng Việt hoặc ký tự đặc biệt.
- Kiểm tra các liên kết fragment được chia sẻ từ bên ngoài.

## 10. HTML ngữ nghĩa cho mục lục và danh sách

Dùng đúng phần tử giúp xác định vai trò nội dung và hỗ trợ công nghệ hỗ trợ.

### 10.1. Dùng nav cho khu vực điều hướng mục lục

Mục lục là một vùng điều hướng đến các phần của trang, nên có thể dùng phần tử nav với nhãn dễ hiểu. Nếu trang có nhiều vùng nav, mỗi vùng nên có tên phân biệt.

~~~html
<nav aria-label="Mục lục bài viết">
  <ul>
    <li><a href="#tong-quan">Tổng quan</a></li>
    <li><a href="#bang-du-lieu">Bảng dữ liệu</a></li>
    <li><a href="#danh-sach">Danh sách</a></li>
    <li><a href="#muc-luc">Mục lục</a></li>
  </ul>
</nav>
~~~

Không cần thêm role navigation nếu phần tử nav đã được dùng đúng ngữ nghĩa. Nhãn aria giúp phân biệt mục lục với menu chính hoặc điều hướng chân trang.

### 10.2. Dùng ul hoặc ol tùy quan hệ

Mục lục thường dùng danh sách không thứ tự hoặc có thứ tự. Chọn loại phù hợp với ý nghĩa:
- Dùng ol nếu thứ tự các phần là một phần của trình tự nội dung.
- Dùng ul nếu các liên kết chỉ là các lựa chọn ngang hàng.

Không dùng dấu đầu dòng giả bằng ký tự hoặc CSS nếu nội dung thực chất là một danh sách HTML.

### 10.3. Không lạm dụng ARIA

ARIA bổ sung thông tin cho công nghệ hỗ trợ khi HTML gốc chưa thể hiện đủ. Không nên thêm nhiều thuộc tính role hoặc aria không cần thiết vì có thể làm cấu trúc phức tạp và gây nhầm lẫn.

Ưu tiên HTML ngữ nghĩa trước:
- nav cho khu vực điều hướng.
- ul/ol/li cho danh sách.
- table/th/td cho bảng.
- heading theo cấp độ.
- button cho hành động.
- a cho liên kết đến tài nguyên hoặc fragment.

Nếu mục lục có thể thu gọn, nút điều khiển cần có tên dễ hiểu và trạng thái mở/đóng được thông báo phù hợp.

## 11. Kết hợp heading, bảng, danh sách và mục lục

Các thành phần này cần phối hợp để tạo luồng nội dung dễ theo dõi.

### 11.1. Heading xác định cấu trúc, mục lục cung cấp đường đi

Heading mô tả các phần thực sự của trang. Mục lục phản ánh cấu trúc đó và liên kết đến các heading. Không tạo mục lục độc lập với heading hoặc dùng mục lục thay cho heading trong nội dung.

Cấu trúc heading cần phân cấp logic:
- Một H1 mô tả chủ đề chính của trang.
- H2 chia các phần lớn.
- H3 chia các phần con thuộc H2.
- H4 chỉ dùng khi thực sự có cấp nội dung thấp hơn.

Không chọn cấp heading chỉ vì kích thước chữ mong muốn; dùng CSS để điều chỉnh giao diện.

### 11.2. Đặt bảng gần phần giải thích

Bảng nên xuất hiện sau đoạn giới thiệu giải thích người đọc đang so sánh gì. Nếu có ngoại lệ hoặc điều kiện quan trọng, đặt ngay sau bảng hoặc trong ghi chú rõ ràng.

Tránh đặt bảng ở cuối trang rồi yêu cầu người đọc tự tìm phần giải thích ở phía trên. Nếu bảng dài, có thể thêm liên kết từ mục lục đến phần bảng.

### 11.3. Dùng danh sách để tóm tắt hoặc triển khai hành động

Một đoạn văn có thể giới thiệu vấn đề, danh sách tóm tắt các điểm chính, sau đó là phần giải thích chi tiết từng điểm. Cách này phù hợp với hướng dẫn hoặc checklist.

Không lặp lại cùng danh sách ở nhiều phần nếu không có lý do. Nếu cần nhắc lại, có thể liên kết đến phần gốc.

### 11.4. Tránh tạo trang quá nhiều thành phần

Bảng, danh sách và mục lục đều có thể làm trang dài hơn. Hãy xem xét tổng thể:
- Có bảng nào lặp lại thông tin trong đoạn văn?
- Có danh sách nào chỉ có một mục?
- Mục lục có quá dài?
- Có quá nhiều liên kết trong một khu vực?
- Nội dung quan trọng có bị đẩy quá sâu?
- Trên điện thoại, người dùng có phải cuộn quá nhiều để đến câu trả lời không?

Mục tiêu là giảm công sức tra cứu, không phải tối đa hóa số thành phần cấu trúc.

## 12. Tối ưu nội dung bảng, danh sách và mục lục cho tìm kiếm

Các thành phần này cần hỗ trợ ý định tìm kiếm và giữ nội dung rõ ràng.

### 12.1. Đưa thông tin quan trọng vào văn bản có thể đọc

Không biến bảng thành ảnh chụp hoặc chỉ cung cấp dữ liệu qua canvas đồ họa không có bản văn thay thế. Dữ liệu quan trọng nên có trong HTML hoặc tài liệu có thể truy cập và được mô tả rõ.

Nếu dùng biểu đồ hoặc hình ảnh để trình bày kết quả, cung cấp tiêu đề, chú thích và phần giải thích văn bản cho những kết luận quan trọng.

### 12.2. Dùng ngôn ngữ mô tả tự nhiên

Tiêu đề bảng, heading và nhãn danh sách nên phản ánh nội dung. Không lặp từ khóa chính xác trong mọi ô, mọi mục hoặc mọi liên kết.

Ví dụ, trong bài về kiểm tra on-page SEO, có thể dùng:
- “Các yếu tố cần kiểm tra trước khi xuất bản”.
- “So sánh heading và tiêu đề trang”.
- “Quy trình rà soát liên kết nội bộ”.

Những nhãn này mô tả đúng nội dung và tự nhiên hơn việc lặp cùng một cụm từ khóa trong mọi heading.

### 12.3. Đáp ứng câu hỏi trước, sau đó mới tóm tắt

Nếu người đọc tìm bảng so sánh, cần cung cấp tiêu chí và dữ liệu đủ để họ ra quyết định. Nếu họ tìm quy trình, cần giải thích bước và điều kiện. Không nên chỉ tạo bảng hoặc danh sách ngắn nhằm nhắm một đoạn trích tìm kiếm nhưng bỏ qua thông tin cần thiết.

### 12.4. Không hứa hẹn featured snippet hoặc thứ hạng

Bảng, danh sách và mục lục có thể giúp nội dung dễ hiểu và dễ trích xuất hơn trong một số bối cảnh, nhưng không bảo đảm công cụ tìm kiếm sẽ hiển thị đoạn trích nổi bật, sitelink hoặc kết quả đặc biệt. Cách hiển thị do hệ thống tìm kiếm quyết định và có thể thay đổi theo truy vấn, thiết bị và người dùng.

## 13. Khả năng tiếp cận (accessibility)

Bố cục dễ nhìn chưa chắc đã dễ sử dụng với người dùng bàn phím hoặc trình đọc màn hình. Cần thiết kế cấu trúc và thao tác sao cho nội dung có thể tiếp cận bằng nhiều cách.

### 13.1. Bảng có tiêu đề và quan hệ rõ

- Dùng caption khi cần tên bảng.
- Dùng th cho tiêu đề hàng và cột.
- Dùng scope phù hợp cho bảng đơn giản.
- Với bảng phức tạp, kiểm tra quan hệ tiêu đề và ô dữ liệu.
- Không dựa riêng vào màu sắc để biểu thị trạng thái.
- Đảm bảo độ tương phản và khả năng phóng to.

### 13.2. Danh sách có cấu trúc thật

- Dùng ul, ol và li thay vì ký tự đầu dòng tự gõ.
- Giữ cấu trúc lồng nhau hợp lý.
- Không tạo danh sách giả bằng nhiều dấu gạch nối trong đoạn văn.
- Không dùng danh sách cho nội dung không có quan hệ nhóm.

### 13.3. Mục lục có tên và liên kết rõ

- Đặt nhãn điều hướng có ý nghĩa.
- Văn bản liên kết mô tả phần đích.
- Có focus rõ khi dùng bàn phím.
- Liên kết không chỉ khác nhau bằng màu sắc.
- Heading đích có thể nhận diện và không bị thanh cố định che khuất.
- Trạng thái mở/đóng của mục lục có thể được nhận biết nếu dùng thành phần thu gọn.

### 13.4. Kiểm tra bằng công cụ và người dùng

Có thể kết hợp:
- Kiểm tra bằng bàn phím.
- Trình đọc màn hình.
- Công cụ tự động đánh giá accessibility.
- Kiểm tra tương phản màu.
- Thử nghiệm trên thiết bị di động.
- Phản hồi từ người dùng có nhu cầu tiếp cận khác nhau.

Công cụ tự động chỉ phát hiện được một phần vấn đề. Bảng phức tạp hoặc menu mục lục thu gọn cần được kiểm tra thực tế.

## 14. Tối ưu hiệu suất và trải nghiệm trên thiết bị di động

Bảng và mục lục có thể ảnh hưởng đến bố cục và thao tác, nhất là trên màn hình nhỏ.

### 14.1. Tránh làm trang tràn ngang

Kiểm tra:
- Bảng có chiều rộng cố định quá lớn không?
- URL hoặc chuỗi dài có làm vỡ bố cục không?
- Danh sách lồng nhau có thụt lề quá nhiều không?
- Mục lục có liên kết dài và xuống dòng khó đọc không?
- Hình ảnh hoặc biểu đồ đi kèm có vượt khung nội dung không?

### 14.2. Giữ mục lục dễ sử dụng

Trên điện thoại, mục lục có thể được trình bày trong một khu vực thu gọn để tiết kiệm không gian. Nếu dùng cách này:
- Nút mở/đóng phải dễ nhận biết.
- Người dùng biết trạng thái hiện tại.
- Các liên kết vẫn thao tác được.
- Không tự động mở hoặc đóng gây gián đoạn.
- Sau khi chọn một mục, người dùng đến đúng heading.

### 14.3. Cân nhắc sticky table header

Bảng dài có thể cần tiêu đề cột cố định khi cuộn. Nhưng sticky header có thể che nội dung hoặc gây xung đột với thanh điều hướng. Hãy kiểm tra:
- Tiêu đề vẫn khớp đúng cột.
- Không che hàng đầu hoặc nội dung được focus.
- Hành vi hoạt động trên trình duyệt di động.
- Không làm bảng khó cuộn hoặc đọc.

### 14.4. Không tải thư viện lớn chỉ để tạo TOC đơn giản

Mục lục nội bộ thường có thể được tạo bằng HTML và một ít CSS. Không cần thêm thư viện JavaScript lớn nếu chức năng chỉ là các liên kết fragment. Nếu dùng mục lục tự động, hãy kiểm tra mã HTML cuối cùng, ID heading, trạng thái khi JavaScript lỗi và tác động đến hiệu năng.

## 15. Quy trình tạo và kiểm tra bảng, danh sách, mục lục

Một quy trình biên tập thống nhất giúp tránh lỗi cấu trúc và giảm thời gian sửa sau xuất bản.

### Bước 1: Xác định nhiệm vụ tra cứu

Viết rõ người đọc cần so sánh, thực hiện, hiểu định nghĩa hay chuyển đến phần nào. Chọn bảng, danh sách, mục lục hoặc đoạn văn theo nhiệm vụ.

### Bước 2: Xác minh dữ liệu và nội dung

Với bảng, kiểm tra nguồn, đơn vị, thời điểm và điều kiện. Với danh sách, kiểm tra tính đầy đủ và thứ tự. Với mục lục, xác định heading thực tế và cấp độ.

### Bước 3: Soạn cấu trúc trước khi định dạng

Tạo tiêu đề bảng, cột, hàng; hoặc xác định các mục và quan hệ thứ tự; hoặc lập danh sách heading cho mục lục. Không bắt đầu bằng trang trí giao diện.

### Bước 4: Dùng HTML ngữ nghĩa

Chọn table, caption, th, td, ul, ol, li, dl, dt, dd, nav và heading đúng mục đích. Tránh dùng phần tử sai chỉ để đạt hình thức.

### Bước 5: Viết nhãn và mô tả

Đảm bảo tiêu đề, caption, heading và anchor text nói đúng nội dung. Giải thích đơn vị, ký hiệu và ngoại lệ.

### Bước 6: Kiểm tra liên kết và ID

Xác minh mục lục trỏ đúng heading, ID duy nhất và liên kết không bị hỏng sau khi chỉnh sửa tiêu đề.

### Bước 7: Kiểm tra thiết bị và khả năng tiếp cận

Thử trên màn hình nhỏ, bàn phím, trình đọc màn hình và trình duyệt chính. Kiểm tra vùng cuộn ngang, focus, độ tương phản và thứ tự đọc.

### Bước 8: Kiểm tra nội dung sau xuất bản

Xem trang được render thực tế, không chỉ xem trong trình soạn thảo. Kiểm tra bảng, danh sách, mục lục, CSS, liên kết và mã HTML sau khi CMS xử lý.

### Bước 9: Theo dõi và cập nhật

Nếu dữ liệu thay đổi, cập nhật bảng và nguồn. Nếu cấu trúc bài thay đổi, cập nhật mục lục. Nếu quy trình thay đổi, rà soát thứ tự danh sách.

## 16. Đo lường hiệu quả và chẩn đoán vấn đề

Không có một chỉ số đơn lẻ chứng minh bảng, danh sách hoặc mục lục làm SEO tốt hơn. Hãy đo theo nhiệm vụ người dùng và kết quả trang.

### 16.1. Chỉ số hành vi

Có thể theo dõi:
- Lượt nhấp vào liên kết mục lục.
- Tỷ lệ người dùng đi đến các phần quan trọng.
- Lượt sử dụng bộ lọc hoặc liên kết trong bảng.
- Tỷ lệ hoàn thành quy trình nếu danh sách mô tả các bước.
- Cuộn đến các phần quan trọng.
- Hành động tiếp theo như xem sản phẩm, tải tài liệu hoặc gửi biểu mẫu.

Các chỉ số cuộn và nhấp cần được cấu hình cẩn thận. Một lượt nhấp mục lục không nhất thiết là chuyển đổi; người dùng có thể chỉ muốn tìm câu trả lời rồi rời trang.

### 16.2. Chỉ số tìm kiếm

Có thể xem:
- Lượt hiển thị và nhấp của trang.
- Truy vấn mà trang đang nhận hiển thị.
- CTR và vị trí trung bình theo truy vấn và thiết bị.
- Trang có được thu thập dữ liệu và lập chỉ mục phù hợp không.
- Những thay đổi hiệu suất sau khi cải thiện cấu trúc nội dung.

Nếu một trang có CTR thấp, không nên mặc định nguyên nhân là thiếu bảng hoặc mục lục. Cần kiểm tra ý định, tiêu đề, snippet, vị trí, tính năng SERP, thương hiệu và thiết bị.

### 16.3. Kiểm thử trước và sau

Nếu muốn đánh giá một thay đổi:
1. Ghi baseline về hành vi và hiệu suất.
2. Xác định giả thuyết cụ thể, ví dụ mục lục giúp người đọc đến phần giá nhanh hơn.
3. Chỉ thay đổi thành phần cần kiểm tra nếu có thể.
4. Đo trong khoảng thời gian đủ phù hợp.
5. So sánh theo thiết bị và nhóm truy vấn.
6. Kiểm tra yếu tố khác có thể ảnh hưởng.
7. Ghi kết luận và giới hạn dữ liệu.

Không khẳng định thay đổi bảng hoặc TOC làm thứ hạng tăng chỉ vì traffic tăng sau đó. Có thể có thay đổi mùa vụ, SERP, đối thủ, nội dung hoặc nguồn truy cập khác.

## 17. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng bảng để dàn trang | Cấu trúc ngữ nghĩa sai và khó thích ứng | Dùng CSS Grid hoặc Flexbox |
| Tạo bảng không có tiêu đề rõ | Người đọc không biết dữ liệu đang so sánh gì | Thêm caption và tiêu đề cột |
| Dùng td cho mọi ô | Mất quan hệ tiêu đề-dữ liệu | Dùng th và scope phù hợp |
| Thiếu đơn vị hoặc phạm vi số liệu | Người đọc diễn giải sai | Ghi đơn vị, thời gian, nguồn và điều kiện |
| Ô trống không có giải thích | Nhầm giữa 0, không áp dụng và thiếu dữ liệu | Dùng nhãn rõ ràng |
| Bảng quá nhiều cột | Khó đọc trên điện thoại | Giảm cột, tách bảng hoặc cuộn ngang có kiểm soát |
| Dùng ảnh chụp thay bảng HTML | Dữ liệu khó đọc, tìm kiếm và tiếp cận | Dùng HTML và mô tả văn bản |
| Dùng danh sách có thứ tự cho các lựa chọn ngang hàng | Tạo cảm giác có trình tự bắt buộc | Dùng ul nếu thứ tự không quan trọng |
| Danh sách thiếu cấu trúc song song | Khó quét và so sánh | Viết các mục cùng dạng ngữ pháp |
| Danh sách quá dài và lồng nhiều cấp | Người đọc mất định hướng | Chia nhóm và dùng heading |
| Mục lục liệt kê mọi heading nhỏ | Chiếm không gian và khó tra cứu | Chỉ chọn các phần có giá trị điều hướng |
| ID trùng hoặc không khớp | Liên kết mục lục sai | Kiểm tra ID duy nhất và fragment |
| Sticky header che heading đích | Người đọc không thấy vị trí vừa chọn | Dùng scroll-margin-top phù hợp |
| Nhồi từ khóa vào tiêu đề và liên kết | Văn bản thiếu tự nhiên | Viết nhãn mô tả đúng nội dung |
| Cho rằng TOC bảo đảm sitelink hoặc snippet | Kỳ vọng sai về kết quả tìm kiếm | Xem TOC là công cụ điều hướng và cấu trúc nội dung |

## 18. Ví dụ thực hành: tối ưu một bài hướng dẫn SEO

Giả sử website có bài “Quy trình kiểm tra on-page SEO trước khi xuất bản”. Người đọc gồm biên tập viên, SEO specialist và quản trị website. Họ cần tra cứu nhanh các bước, so sánh mức độ ưu tiên và chuyển đến phần kiểm tra cụ thể.

### 18.1. Cấu trúc trang

Mục lục có thể gồm:
- Mục tiêu kiểm tra on-page.
- Tiêu đề và heading.
- URL và canonical.
- Nội dung và ý định tìm kiếm.
- Hình ảnh và media.
- Liên kết nội bộ.
- Bảng và danh sách.
- Kiểm tra trên di động.
- Checklist trước xuất bản.

### 18.2. Danh sách quy trình

~~~html
<ol>
  <li>Kiểm tra truy vấn và ý định tìm kiếm.</li>
  <li>Đối chiếu tiêu đề, H1 và cấu trúc heading.</li>
  <li>Kiểm tra URL, canonical và chỉ thị robots.</li>
  <li>Rà soát nội dung, dữ liệu và nguồn.</li>
  <li>Kiểm tra hình ảnh, liên kết và thành phần tương tác.</li>
  <li>Thử nghiệm trên thiết bị di động và kiểm tra khả năng tiếp cận.</li>
  <li>Ghi nhận lỗi, người phụ trách và trạng thái xử lý.</li>
</ol>
~~~

Đây là quy trình minh họa. Đội ngũ có thể điều chỉnh theo loại trang và quy trình xuất bản của mình.

### 18.3. Bảng ưu tiên lỗi

| Mức ưu tiên | Ví dụ lỗi | Hành động |
|---|---|---|
| Cao | Trang trả về lỗi, canonical sai, nội dung chính bị noindex ngoài ý muốn | Xác minh và xử lý trước khi xuất bản |
| Trung bình | Heading không phản ánh cấu trúc, liên kết nội bộ sai đích | Sửa trong vòng biên tập |
| Thấp | Khoảng cách, căn lề hoặc lỗi trình bày nhỏ | Điều chỉnh theo chuẩn giao diện |

Mức ưu tiên trong bảng là ví dụ quản trị nội bộ; cần định nghĩa theo tác động thực tế của website. Không phải mọi lỗi canonical đều có cùng mức độ nghiêm trọng.

### 18.4. Mục lục có liên kết

~~~html
<nav aria-label="Mục lục bài hướng dẫn">
  <ul>
    <li><a href="#tieu-de-heading">Tiêu đề và heading</a></li>
    <li><a href="#url-canonical">URL và canonical</a></li>
    <li><a href="#noi-dung">Nội dung và ý định tìm kiếm</a></li>
    <li><a href="#hinh-anh">Hình ảnh và media</a></li>
    <li><a href="#lien-ket">Liên kết nội bộ</a></li>
    <li><a href="#di-dong">Kiểm tra trên di động</a></li>
  </ul>
</nav>

<h2 id="tieu-de-heading">Tiêu đề và heading</h2>
<p>Kiểm tra tiêu đề trang, H1 và cấu trúc heading...</p>

<h2 id="url-canonical">URL và canonical</h2>
<p>Kiểm tra URL chuẩn và các tín hiệu liên quan...</p>

<h2 id="noi-dung">Nội dung và ý định tìm kiếm</h2>
<p>Đối chiếu nội dung với nhu cầu người tìm kiếm...</p>

<h2 id="hinh-anh">Hình ảnh và media</h2>
<p>Kiểm tra ảnh, video và văn bản thay thế...</p>

<h2 id="lien-ket">Liên kết nội bộ</h2>
<p>Kiểm tra anchor text và đường dẫn đến trang liên quan...</p>

<h2 id="di-dong">Kiểm tra trên di động</h2>
<p>Kiểm tra bố cục, thao tác và khả năng đọc...</p>
~~~

Các ID phải duy nhất trong tài liệu. Ví dụ trên cho thấy cách liên kết fragment; khi triển khai, cần bảo đảm toàn bộ heading được đưa vào mục lục đều có phần nội dung tương ứng.

### 18.5. Kiểm tra kết quả

Sau khi xuất bản, người phụ trách có thể:
- Mở mục lục và kiểm tra tất cả liên kết.
- Dùng bàn phím để đi qua các liên kết.
- Xem bảng trên điện thoại.
- Xác minh tiêu đề hàng và cột bằng công cụ hỗ trợ.
- Kiểm tra dữ liệu và nguồn.
- Theo dõi lượt nhấp mục lục nếu có mục tiêu tra cứu cụ thể.
- Thu thập phản hồi từ người dùng nội bộ và cập nhật.

## 19. Mẫu checklist biên tập

Trước khi xuất bản một trang có bảng, danh sách hoặc mục lục, hãy dùng checklist sau:

### Bảng

- [ ] Bảng giải quyết một nhu cầu so sánh hoặc tra cứu cụ thể.
- [ ] Có caption hoặc ngữ cảnh giải thích.
- [ ] Tiêu đề hàng và cột rõ ràng.
- [ ] Dữ liệu có đơn vị, thời điểm và phạm vi phù hợp.
- [ ] Ô trống và ký hiệu có giải thích.
- [ ] Dùng HTML table đúng ngữ nghĩa.
- [ ] Bảng không được dùng để dàn trang.
- [ ] Bảng đọc được trên điện thoại và công nghệ hỗ trợ.

### Danh sách

- [ ] Dùng ul khi thứ tự không quan trọng.
- [ ] Dùng ol khi thứ tự có ý nghĩa.
- [ ] Dùng danh sách mô tả cho cặp thuật ngữ và định nghĩa phù hợp.
- [ ] Các mục cùng cấp có cấu trúc nhất quán.
- [ ] Mỗi mục tập trung vào một ý.
- [ ] Danh sách có câu dẫn và không quá dài hoặc lồng quá sâu.

### Mục lục

- [ ] Trang đủ dài hoặc có nhu cầu tra cứu để cần mục lục.
- [ ] Nhãn mục lục khớp với heading.
- [ ] Cấp độ mục lục phản ánh cấu trúc nội dung.
- [ ] Mỗi liên kết trỏ đến ID duy nhất.
- [ ] Heading đích không bị sticky header che.
- [ ] Mục lục hoạt động bằng bàn phím và trên điện thoại.
- [ ] Mục lục không liệt kê quá nhiều phần nhỏ.

### Kiểm tra tổng thể

- [ ] Nội dung quan trọng vẫn có thể đọc dưới dạng văn bản.
- [ ] Không nhồi từ khóa vào bảng, danh sách hoặc anchor text.
- [ ] Các thành phần hỗ trợ ý định tìm kiếm và nhiệm vụ người dùng.
- [ ] Không có liên kết hỏng hoặc dữ liệu lỗi thời.
- [ ] Đã xem trang sau khi CMS render.
- [ ] Có người phụ trách cập nhật dữ liệu khi thông tin thay đổi.

Thiết kế bảng, danh sách và mục lục hiệu quả bắt đầu từ nhu cầu tra cứu của người đọc. Bảng giúp so sánh dữ liệu có cấu trúc; danh sách làm rõ các lựa chọn và quy trình; mục lục tạo đường đi đến những phần quan trọng. Khi dùng đúng ngữ nghĩa HTML, cung cấp ngữ cảnh và đơn vị rõ ràng, bảo đảm khả năng sử dụng trên di động và kiểm tra khả năng tiếp cận, các thành phần này giúp nội dung SEO dễ hiểu, dễ duy trì và phục vụ người dùng tốt hơn.
