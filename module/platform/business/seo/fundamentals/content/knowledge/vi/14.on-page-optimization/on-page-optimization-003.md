# Tổ chức heading và cấu trúc nội dung theo thứ bậc hợp lý

Heading là các tiêu đề và tiêu đề phụ được dùng để chia nội dung thành những phần có quan hệ với nhau. Trên website, heading thường được đánh dấu bằng các phần tử HTML từ `<h1>` đến `<h6>`. Khi được tổ chức hợp lý, chúng giúp người đọc hiểu trang nói về điều gì, nhanh chóng tìm đến phần cần thiết và nhận biết mối quan hệ giữa ý chính với các ý bổ trợ. Chúng cũng giúp công cụ tìm kiếm và công nghệ hỗ trợ hiểu cấu trúc, chủ đề và cách nội dung được phân chia.

Tổ chức heading không đơn giản là chèn từ khóa vào nhiều tiêu đề hoặc chọn cỡ chữ lớn nhỏ. Người viết cần xác định chủ đề chính, chia nội dung thành các phần theo ý định tìm kiếm, đặt tiêu đề mô tả đúng nội dung bên dưới và duy trì thứ bậc nhất quán. Một trang có thể có nhiều đoạn văn hay nhưng vẫn khó sử dụng nếu tiêu đề mơ hồ, các mục lặp lại hoặc cấp heading bị dùng tùy tiện.

Bài học này hướng dẫn cách thiết kế cấu trúc nội dung từ H1 đến H6, chuyển nhu cầu tìm kiếm thành bố cục, viết heading dễ hiểu, sử dụng HTML đúng ngữ nghĩa và kiểm tra cấu trúc trước khi xuất bản.

## 1. Heading có vai trò gì trong SEO và trải nghiệm người dùng?

Heading là điểm mốc giúp người đọc quét nhanh nội dung. Trước khi đọc từng đoạn, người dùng thường nhìn tiêu đề trang và các tiêu đề phụ để quyết định phần nào liên quan đến câu hỏi của họ.

Một hệ thống heading tốt có thể:

- **Thể hiện chủ đề chính:** giúp người đọc hiểu trang đang giải quyết vấn đề nào.
- **Tổ chức thông tin:** chia chủ đề lớn thành các phần và phần nhỏ có quan hệ logic.
- **Hỗ trợ quét nội dung:** cho phép người dùng tìm nhanh câu trả lời, hướng dẫn, tiêu chí hoặc ví dụ.
- **Cải thiện khả năng tiếp cận:** người dùng trình đọc màn hình có thể điều hướng giữa các heading thay vì phải nghe toàn bộ trang.
- **Tạo ngữ cảnh:** giúp công cụ tìm kiếm và hệ thống xử lý nội dung hiểu chủ đề cùng cấu trúc của trang.
- **Hỗ trợ điều hướng:** làm cơ sở cho mục lục và liên kết đến từng phần khi trang dài.

Heading là một phần của chất lượng nội dung và cấu trúc HTML. Không có bảo đảm rằng việc thêm một heading chứa từ khóa sẽ tự động cải thiện thứ hạng. Giá trị chính nằm ở việc tổ chức nội dung rõ ràng, đáp ứng nhu cầu và giúp cả người dùng lẫn hệ thống hiểu trang.

### 1.1. Phân biệt heading với đoạn văn được định dạng lớn

Một dòng chữ được in đậm, tăng cỡ chữ hoặc tô màu chưa chắc là heading về mặt HTML. Nếu nó chỉ là một phần tử `<div>` hoặc `<p>` được tạo kiểu bằng CSS, công nghệ hỗ trợ và hệ thống xử lý trang có thể không nhận diện nó như một tiêu đề cấu trúc.

Ngược lại, một phần tử `<h2>` vẫn là heading ngay cả khi CSS làm cho nó nhỏ hơn một đoạn văn khác. Vai trò ngữ nghĩa được xác định bởi phần tử HTML, còn màu sắc, cỡ chữ và khoảng cách là cách trình bày.

| Thành phần | Mục đích | Cách dùng |
|---|---|---|
| H1–H6 | Tạo cấu trúc tiêu đề theo cấp | Dùng cho tên trang và các phần/phần con |
| `<p>` | Đoạn văn nội dung | Dùng để giải thích, mô tả và diễn giải |
| `<strong>` | Nhấn mạnh mức độ quan trọng | Dùng cho cụm từ quan trọng trong câu, không thay heading |
| `<em>` | Nhấn giọng hoặc nhấn nghĩa | Dùng trong câu khi cần nhấn mạnh |
| `<ul>`, `<ol>` | Danh sách | Dùng cho các mục ngang hàng hoặc các bước |
| `<div>`, `<section>` | Nhóm nội dung hoặc tạo vùng bố cục | Không tự thay thế phần tử heading bên trong |

Không dùng heading chỉ vì muốn có kiểu chữ lớn. Hãy chọn đúng phần tử ngữ nghĩa, sau đó dùng CSS để điều chỉnh giao diện phù hợp với thiết kế.

## 2. Hiểu thứ bậc từ H1 đến H6

HTML cung cấp sáu cấp heading. H1 thường biểu thị tiêu đề cấp cao nhất của nội dung chính; H2 chia các phần lớn; H3 chia các mục nhỏ bên trong H2; các cấp tiếp theo dùng khi nội dung thật sự có nhiều tầng phân cấp.

| Cấp | Vai trò thường dùng | Ví dụ trong bài hướng dẫn |
|---|---|---|
| H1 | Chủ đề hoặc tiêu đề chính của trang | Cách thay lõi lọc nước tại nhà |
| H2 | Phần lớn của nội dung | Chuẩn bị trước khi thay lõi |
| H3 | Mục con thuộc một H2 | Xác định đúng model máy |
| H4 | Mục nhỏ thuộc một H3 khi cần phân tích sâu | Đọc mã model trên nhãn thiết bị |
| H5 | Phân cấp sâu hơn trong một cấu trúc phức tạp | Vị trí nhãn theo từng dòng máy |
| H6 | Cấp sâu nhất, chỉ dùng khi cấu trúc thực sự cần | Trường hợp ngoại lệ của một phiên bản cụ thể |

Không phải bài viết nào cũng cần dùng đủ sáu cấp. Nhiều trang chỉ cần một H1, vài H2 và một số H3. Nếu nội dung phải đi sâu đến H5 hoặc H6, hãy kiểm tra xem phần đó có nên tách thành một tài liệu riêng hoặc tổ chức lại cho dễ đọc không.

### 2.1. H1: xác định chủ đề chính của trang

H1 giúp người đọc nhận biết nội dung chính khi bắt đầu đọc. Một H1 tốt thường:

- Mô tả đúng chủ đề hoặc nhiệm vụ mà trang giải quyết.
- Phù hợp với nội dung thực tế, không hứa hẹn điều trang không cung cấp.
- Dễ hiểu khi đọc độc lập.
- Có thể chứa cụm từ mô tả chủ đề chính một cách tự nhiên.
- Không nhồi nhiều biến thể từ khóa hoặc danh sách từ khóa.

Ví dụ:

**Chưa rõ:** `Thông tin bạn cần biết`

**Rõ hơn:** `Cách chọn máy lọc nước phù hợp với gia đình`

Tiêu đề thứ hai cho biết chủ đề và nhiệm vụ của người đọc. Người dùng có thể dự đoán nội dung sẽ giúp họ chọn sản phẩm.

Một trang nội dung chính thường nên có một H1 rõ ràng để duy trì cấu trúc dễ hiểu. Tuy nhiên, không nên coi quy tắc “chỉ một H1” là yếu tố xếp hạng độc lập hoặc cho rằng mọi trường hợp có nhiều H1 đều tự động gây lỗi SEO. HTML hiện đại cho phép nhiều phần tử sectioning và trình duyệt có thể xử lý nhiều heading; thực hành dễ quản trị nhất vẫn là dùng một H1 chính cho nội dung trung tâm, sau đó phân cấp các phần bằng H2, H3 phù hợp.

### 2.2. H2: chia chủ đề thành các phần lớn

H2 nên thể hiện những phần chính cần có để giải quyết chủ đề. Mỗi H2 cần đại diện cho một nhóm thông tin có ý nghĩa, không phải chỉ là một cụm từ khóa.

Với chủ đề “Cách chọn máy lọc nước phù hợp với gia đình”, các H2 có thể là:

- Xác định nhu cầu sử dụng của gia đình.
- Tìm hiểu các công nghệ lọc phổ biến.
- So sánh công suất và chi phí vận hành.
- Kiểm tra điều kiện lắp đặt và bảo trì.
- Chọn sản phẩm theo ngân sách.

Các phần này tạo thành một hành trình lựa chọn tương đối tự nhiên. Người đọc có thể đi từ xác định nhu cầu đến đánh giá tiêu chí và đưa ra quyết định.

### 2.3. H3: giải thích các ý thuộc một phần lớn

H3 chỉ nên xuất hiện khi một H2 có nhiều khía cạnh cần tách riêng. Ví dụ, phần “So sánh công suất và chi phí vận hành” có thể chia thành:

- H3: Công suất lọc ảnh hưởng thế nào đến nhu cầu sử dụng?
- H3: Chi phí thay lõi cần được tính ra sao?
- H3: Những chi phí lắp đặt và bảo trì cần lưu ý.

Các H3 này phải thuộc về nội dung H2 ngay phía trên. Không nên dùng H3 như một kiểu chữ nổi bật cho một đoạn không có quan hệ phân cấp với phần cha.

### 2.4. H4–H6: chỉ dùng khi có nhu cầu phân cấp sâu

H4, H5 và H6 hữu ích trong tài liệu kỹ thuật, hướng dẫn nhiều bước, tài liệu tham khảo hoặc nội dung có nhiều cấp thông tin. Chúng không phải công cụ để làm tiêu đề nhỏ hơn về mặt thiết kế.

Nếu một bài blog có cấu trúc H1 → H2 → H3 → H4 → H5 → H6 chỉ để chia các đoạn ngắn, người đọc có thể khó theo dõi quan hệ giữa các phần. Hãy xem xét:

- Có thể gộp các mục quá nhỏ thành một H3 không?
- Có thể dùng danh sách thay cho nhiều heading không?
- Có thể tách một chủ đề quá rộng thành trang riêng không?
- Có mục nào chỉ là ghi chú hoặc ví dụ, không cần trở thành heading không?

## 3. Xây dựng cấu trúc heading từ ý định tìm kiếm

Heading nên bắt nguồn từ nhiệm vụ của người tìm kiếm. Trước khi viết, cần xác định người đọc muốn biết gì, đang ở giai đoạn nào và cần những thông tin nào để hoàn thành mục tiêu.

### 3.1. Xác định câu hỏi chính

Với mỗi trang, hãy viết một câu mô tả nhiệm vụ chính của người dùng. Ví dụ:

- “Tôi muốn hiểu máy lọc nước RO hoạt động như thế nào.”
- “Tôi muốn biết cách thay lõi lọc đúng model.”
- “Tôi cần so sánh máy lọc nước cho gia đình bốn người.”
- “Tôi muốn tìm đơn vị bảo trì máy lọc nước tại khu vực của mình.”

Câu mô tả này giúp kiểm tra xem các heading có cùng phục vụ một mục tiêu hay đang trộn nhiều chủ đề không liên quan.

### 3.2. Thu thập câu hỏi và khía cạnh phụ

Nguồn gợi ý cấu trúc có thể gồm:

- Truy vấn trong Search Console.
- Gợi ý tìm kiếm và câu hỏi liên quan trên SERP.
- Nội dung của các kết quả đang phục vụ cùng ý định.
- Câu hỏi từ bán hàng, tư vấn và chăm sóc khách hàng.
- Hướng dẫn sản phẩm, tài liệu kỹ thuật và phản hồi người dùng.
- Các bước hoặc quyết định thực tế mà người đọc cần hoàn thành.

Không cần biến mọi truy vấn phụ thành một heading riêng. Hãy nhóm các câu hỏi có cùng mục đích vào một phần, rồi quyết định dùng H2, H3, danh sách, bảng hay đoạn giải thích tùy mức độ quan trọng.

### 3.3. Lập bản đồ câu hỏi với các phần nội dung

Ví dụ cho truy vấn “cách thay lõi lọc nước tại nhà”:

| Câu hỏi/người dùng cần biết | Phần nội dung phù hợp | Cấp heading gợi ý |
|---|---|---|
| Có thể tự thay lõi không? | Điều kiện và trường hợp cần kỹ thuật viên | H2 |
| Cần chuẩn bị gì? | Dụng cụ, model và lõi tương thích | H2 |
| Làm sao xác định đúng model? | Đọc nhãn và mã thiết bị | H3 dưới H2 chuẩn bị |
| Cần ngắt những nguồn nào? | Cảnh báo và chuẩn bị an toàn | H3 dưới H2 chuẩn bị |
| Thực hiện thay lõi ra sao? | Các bước theo tài liệu model | H2 |
| Sau khi thay cần kiểm tra gì? | Kiểm tra rò rỉ, xả nước và vận hành | H2 |
| Khi nào nên gọi hỗ trợ? | Dấu hiệu bất thường và giới hạn tự thao tác | H2 |

Bảng này là bản đồ thiết kế. Khi viết thực tế, cần dựa trên hướng dẫn của đúng nhà sản xuất và model; không áp dụng một quy trình chung cho mọi thiết bị.

### 3.4. Kiểm tra SERP trước khi chốt outline

Quan sát kết quả tìm kiếm giúp hiểu định dạng và phần thông tin đang được ưu tiên. Hãy xem:

- Các kết quả nổi bật là hướng dẫn, danh mục, trang sản phẩm hay video?
- Những phần nào xuất hiện lặp lại ở nhiều kết quả?
- Người tìm kiếm cần câu trả lời nhanh hay giải thích sâu?
- Có PAA, featured snippet, local pack, hình ảnh hoặc video không?
- Các trang đang trả lời câu hỏi nào chưa đầy đủ?
- Nội dung của doanh nghiệp có kinh nghiệm, dữ liệu hoặc góc nhìn riêng nào để bổ sung?

Không sao chép nguyên cấu trúc của một đối thủ. SERP là nguồn bằng chứng để hiểu nhu cầu và định dạng, còn outline cần được thiết kế dựa trên kiến thức, nguồn lực và giá trị mà trang có thể cung cấp.

## 4. Viết heading rõ ràng, cụ thể và hữu ích

Heading cần giúp người đọc dự đoán nội dung ngay bên dưới. Tiêu đề càng mơ hồ, người đọc càng phải đọc đoạn văn mới biết phần đó có liên quan hay không.

### 4.1. Dùng từ ngữ mô tả đúng nội dung

So sánh:

| Heading mơ hồ | Heading cụ thể hơn |
|---|---|
| Tổng quan | Máy lọc nước RO hoạt động như thế nào? |
| Những điều cần biết | Các tiêu chí cần kiểm tra trước khi mua |
| Ưu điểm | Lợi ích và giới hạn của công nghệ RO |
| Quy trình | Các bước thay lõi theo hướng dẫn của model |
| Một số lưu ý | Những trường hợp cần dừng thao tác và gọi kỹ thuật viên |
| Kết quả | Những gì cần kiểm tra sau khi lắp lõi mới |

Không phải heading nào cũng cần là câu hỏi. Có thể dùng cụm danh từ hoặc câu mệnh lệnh ngắn nếu chúng diễn đạt rõ nội dung.

### 4.2. Giữ một ý chính cho mỗi heading

Heading như “Giá, công suất, bảo hành, lắp đặt và các yếu tố quan trọng khác” chứa quá nhiều ý, khiến người đọc khó dự đoán phần bên dưới. Có thể chia thành các phần nhỏ nếu mỗi tiêu chí cần giải thích riêng.

Ngược lại, không nên tạo heading cho mọi câu hoặc mọi gạch đầu dòng. Một mục chỉ có một câu ngắn có thể được trình bày như đoạn văn hoặc danh sách bên trong phần lớn hơn.

### 4.3. Dùng từ khóa tự nhiên

Có thể dùng cụm từ chính hoặc biến thể ngôn ngữ người dùng trong heading khi nó giúp mô tả chủ đề. Tuy nhiên:

- Không lặp chính xác cùng một từ khóa trong tất cả H2 và H3.
- Không nhồi nhiều biến thể chỉ để tăng mật độ từ khóa.
- Không đặt heading sai sự thật chỉ vì cụm từ đó có lượng tìm kiếm.
- Không dùng cùng một heading trên nhiều phần không có nội dung khác biệt.
- Ưu tiên cách diễn đạt tự nhiên, dễ hiểu và đúng ngữ cảnh.

Ví dụ, với chủ đề thay lõi lọc nước, các heading “Xác định lõi lọc tương thích”, “Chuẩn bị trước khi thay lõi” và “Kiểm tra sau khi lắp” có thể bao phủ các khía cạnh khác nhau mà không phải lặp nguyên cụm “cách thay lõi lọc nước” ở mọi tiêu đề.

### 4.4. Tránh hứa hẹn quá mức

Heading phải phản ánh đúng phần nội dung. Nếu tiêu đề nói “Cách sửa máy lọc nước tại nhà”, phần hướng dẫn cần nêu rõ thao tác nào người dùng có thể thực hiện và trường hợp nào phải gọi kỹ thuật viên. Không dùng tiêu đề khẳng định sửa được mọi lỗi nếu nội dung chỉ mô tả vài bước kiểm tra cơ bản.

## 5. Duy trì thứ bậc heading nhất quán

Thứ bậc thể hiện quan hệ bao hàm giữa các phần. Một H3 là phần con của H2 gần nhất có liên quan; H4 là phần con của H3, và cứ tiếp tục như vậy.

### 5.1. Ví dụ cấu trúc đúng

```html
<article>
  <h1>Cách chọn máy lọc nước phù hợp với gia đình</h1>

  <h2>1. Xác định nhu cầu sử dụng</h2>
  <p>Trước tiên, hãy ước lượng số người và mục đích sử dụng.</p>
  <h3>1.1. Số người trong gia đình</h3>
  <p>Nhu cầu của gia đình ít người có thể khác gia đình đông người.</p>
  <h3>1.2. Nguồn nước đầu vào</h3>
  <p>Chất lượng nguồn nước ảnh hưởng đến lựa chọn giải pháp.</p>

  <h2>2. So sánh công nghệ lọc</h2>
  <p>Mỗi công nghệ có nguyên lý và điều kiện ứng dụng riêng.</p>
  <h3>2.1. Công nghệ RO</h3>
  <p>Đánh giá theo tài liệu và nhu cầu thực tế.</p>
  <h3>2.2. Các công nghệ khác</h3>
  <p>So sánh ưu điểm và giới hạn theo cùng tiêu chí.</p>

  <h2>3. Tính chi phí sử dụng</h2>
  <p>Xem xét chi phí ban đầu và chi phí duy trì.</p>
</article>
```

Trong ví dụ, H1 xác định chủ đề trang; H2 chia các phần lớn; H3 giải thích từng khía cạnh thuộc phần cha. Đoạn văn được đặt dưới heading mà nó giải thích.

### 5.2. Ví dụ cấu trúc không hợp lý

```html
<h1>Cách chọn máy lọc nước</h1>
<h3>Xác định nhu cầu</h3>
<h2>So sánh công nghệ</h2>
<h4>Chi phí vận hành</h4>
<h2>Những điều cần lưu ý</h2>
```

Ở đây, H3 xuất hiện trước H2 tương ứng, rồi H4 không có H3 cha. Người đọc và công nghệ hỗ trợ có thể khó hiểu thứ bậc dự định. Nên sửa thành H1 → H2 → H3, chỉ chuyển cấp khi có quan hệ cha-con thực sự.

### 5.3. Không nhảy cấp tùy tiện

Thực hành dễ hiểu là tăng từng cấp khi bắt đầu một tầng nội dung mới: H1 → H2 → H3. Khi kết thúc một nhánh H3 và bắt đầu phần H2 tiếp theo, có thể quay lại H2.

Không nên dùng H1 → H3 chỉ vì giao diện H3 có cỡ chữ mong muốn. Hãy dùng CSS để thay đổi kích thước. Việc nhảy cấp có thể làm cấu trúc khó hiểu, đặc biệt với người điều hướng bằng trình đọc màn hình.

Không nhất thiết mọi trang phải có các cấp liên tục đến H6. Cấp heading được chọn theo cấu trúc thực tế; nếu không có phần con thì không cần tạo cấp sâu hơn.

### 5.4. Đánh số heading khi nào?

Đánh số có thể hữu ích trong tài liệu hướng dẫn, quy trình, tài liệu học tập hoặc nội dung tham chiếu. Tuy nhiên, số thứ tự cần nhất quán và cập nhật khi thêm/bớt phần.

Với bài web thông thường, không bắt buộc đánh số H2/H3. Có thể dùng tiêu đề tự nhiên để người đọc dễ quét và tránh phải sửa số khi thay đổi bố cục.

## 6. Xây dựng outline trước khi viết

Outline là bản phác thảo các phần và phần con của trang. Lập outline trước giúp phát hiện nội dung thiếu, trùng lặp hoặc không đúng trọng tâm trước khi đầu tư viết chi tiết.

### 6.1. Quy trình lập outline

1. Viết một câu mô tả mục tiêu của người tìm kiếm.
2. Chọn một chủ đề chính và loại trang phù hợp.
3. Liệt kê các câu hỏi lớn cần giải đáp.
4. Nhóm các câu hỏi có quan hệ thành phần H2.
5. Chia H2 thành H3 khi có nhiều khía cạnh độc lập.
6. Chỉ dùng H4 trở xuống khi cần phân cấp sâu.
7. Sắp xếp các phần theo trình tự người đọc cần hiểu hoặc thực hiện.
8. Xác định ví dụ, bảng, hình ảnh, video hoặc dữ liệu cần thiết.
9. Kiểm tra phần nào trùng với trang khác hoặc không hỗ trợ mục tiêu.
10. Đọc riêng danh sách heading để xem trang có logic và dễ hiểu không.

### 6.2. Ví dụ outline cho bài hướng dẫn

Chủ đề: “Cách thay lõi lọc nước tại nhà”.

```text
H1: Cách thay lõi lọc nước tại nhà theo đúng model
  H2: Khi nào có thể tự thay lõi lọc?
    H3: Kiểm tra hướng dẫn của nhà sản xuất
    H3: Trường hợp cần kỹ thuật viên
  H2: Chuẩn bị trước khi thay lõi
    H3: Xác định model và mã lõi tương thích
    H3: Chuẩn bị dụng cụ và điều kiện an toàn
  H2: Các bước thay lõi lọc
    H3: Ngắt nguồn theo hướng dẫn model
    H3: Tháo lõi cũ và lắp lõi mới
    H3: Kiểm tra rò rỉ và vận hành
  H2: Những lỗi thường gặp sau khi thay
  H2: Khi nào nên liên hệ dịch vụ bảo trì?
  H2: Câu hỏi thường gặp
```

Outline này thể hiện hành trình từ xác định khả năng tự thao tác, chuẩn bị, thực hiện đến xử lý sự cố. Khi triển khai, các bước cụ thể phải dựa trên tài liệu chính xác của từng model và yêu cầu an toàn.

### 6.3. Kiểm tra outline bằng câu hỏi

Trước khi viết, hãy tự hỏi:

- Nếu chỉ đọc H1 và H2, người đọc có hiểu trang giải quyết vấn đề gì không?
- Mỗi H2 có đóng góp một phần riêng vào mục tiêu chung không?
- Các H3 có thực sự thuộc H2 ngay phía trên không?
- Có câu hỏi quan trọng nào chưa được trả lời không?
- Có hai phần đang giải thích cùng một nội dung không?
- Có phần nào chỉ được thêm vào để chèn từ khóa không?
- Thứ tự có phù hợp với trình tự suy nghĩ hoặc hành động của người đọc không?
- Có nội dung nào nên là trang riêng thay vì một heading nhỏ trong bài này không?

## 7. Cấu trúc heading theo từng loại trang

Không có một mẫu heading duy nhất cho mọi loại nội dung. Cấu trúc cần phản ánh nhiệm vụ của trang.

### 7.1. Bài hướng dẫn hoặc bài thông tin

Một bài hướng dẫn thường có:

- H1 nêu nhiệm vụ hoặc vấn đề.
- H2 giải thích điều kiện, cách thực hiện, các bước, lỗi và câu hỏi liên quan.
- H3 chia các bước hoặc trường hợp cần phân biệt.

Không nên bắt đầu bằng một phần lịch sử dài nếu người đọc đang cần giải quyết một việc cụ thể. Có thể đưa bối cảnh vào sau câu trả lời hoặc trong một phần riêng nếu nó thực sự cần thiết.

### 7.2. Trang danh mục thương mại điện tử

Trang danh mục cần giúp người dùng hiểu nhóm sản phẩm, chọn tiêu chí và khám phá sản phẩm.

Ví dụ:

```text
H1: Máy lọc nước cho gia đình
  H2: Chọn máy lọc nước theo nhu cầu
  H2: Các công nghệ lọc phổ biến
    H3: Máy lọc nước RO
    H3: Các dòng máy công nghệ khác
  H2: Tiêu chí so sánh sản phẩm
    H3: Công suất và số người sử dụng
    H3: Kích thước và điều kiện lắp đặt
    H3: Chi phí lõi lọc và bảo trì
  H2: Câu hỏi thường gặp
```

Phần danh sách sản phẩm và bộ lọc vẫn cần được trình bày rõ ràng. Không nên tạo hàng loạt heading cho từng sản phẩm trong lưới nếu chúng đã có tên sản phẩm và cấu trúc card phù hợp.

### 7.3. Trang sản phẩm

Trang sản phẩm cần ưu tiên thông tin giúp người dùng xác định sản phẩm có phù hợp hay không:

- H1: tên sản phẩm và model chính xác.
- H2: mô tả và lợi ích chính.
- H2: thông số kỹ thuật.
- H2: tính năng và điều kiện sử dụng.
- H2: lắp đặt, bảo hành và hỗ trợ.
- H2: câu hỏi thường gặp hoặc thông tin tương thích khi có ích.

Heading phải phù hợp với dữ liệu thật. Không dùng một template tạo các phần rỗng hoặc tiêu đề như “Tính năng nổi bật” nhưng không có nội dung cụ thể.

### 7.4. Trang dịch vụ địa phương

Trang dịch vụ có thể được tổ chức theo:

- H1: dịch vụ và khu vực phục vụ thực tế.
- H2: dịch vụ bao gồm những gì.
- H2: quy trình tiếp nhận và thực hiện.
- H2: khu vực phục vụ và điều kiện di chuyển.
- H2: chi phí hoặc cách nhận báo giá.
- H2: câu hỏi thường gặp.
- H2: cách liên hệ hoặc đặt lịch.

Không tạo heading khu vực cho các địa điểm doanh nghiệp không thực sự phục vụ. Nội dung địa phương cần cung cấp thông tin cụ thể, không chỉ thay tên quận/huyện trong cùng một mẫu.

### 7.5. Tài liệu kỹ thuật hoặc hướng dẫn nhiều cấp

Tài liệu phức tạp có thể cần H4 hoặc sâu hơn. Ví dụ, một tài liệu API có thể chia theo tài nguyên, phương thức, tham số và trường hợp lỗi. Trong trường hợp này, outline cần nhất quán và có mục lục để người dùng điều hướng.

Nếu người đọc thường chỉ cần một phần độc lập, hãy cân nhắc chia thành nhiều trang liên kết với nhau thay vì tạo một tài liệu quá sâu và dài.

## 8. Kết hợp heading với các thành phần cấu trúc khác

Heading là một phần của bố cục nội dung. Để trang dễ đọc và dễ điều hướng, cần kết hợp với đoạn văn, danh sách, bảng, hình ảnh và mục lục.

### 8.1. Heading và đoạn văn

Sau mỗi heading, nên có nội dung trực tiếp giải thích phần đó. Tránh đặt liên tiếp nhiều heading mà không có văn bản hoặc nội dung liên quan ở giữa, trừ khi cấu trúc thành phần giao diện có lý do rõ ràng.

Đoạn đầu tiên dưới heading nên giúp người đọc hiểu phần đó sẽ trả lời điều gì. Nếu cần định nghĩa hoặc kết luận quan trọng, hãy nêu sớm rồi giải thích chi tiết ở các đoạn sau.

### 8.2. Heading và danh sách

Dùng danh sách khi có nhiều mục ngang hàng hoặc một chuỗi bước. Ví dụ, phần “Chuẩn bị trước khi thay lõi” có thể có H2, sau đó là danh sách dụng cụ và điều kiện. Không cần biến mỗi món đồ thành H3 nếu chúng không cần giải thích riêng.

### 8.3. Heading và bảng

Bảng phù hợp khi cần so sánh nhiều đối tượng theo cùng tiêu chí. Heading ngay trước bảng nên mô tả điều người đọc sẽ so sánh, chẳng hạn “So sánh chi phí thay lõi theo model”. Không đặt bảng dưới một heading chung chung như “Thông tin khác” nếu có thể mô tả rõ hơn.

### 8.4. Heading và hình ảnh/video

Hình ảnh hoặc video cần đặt gần phần giải thích liên quan. Heading có thể giới thiệu quy trình hoặc nội dung trực quan, nhưng không nên chỉ dùng heading để chứa một hình ảnh không có chú thích hoặc ngữ cảnh.

Ví dụ, phần “Kiểm tra rò rỉ sau khi lắp lõi” có thể chứa ảnh minh họa vị trí cần quan sát và chú thích cho biết model nào được chụp. Nếu ảnh chỉ mang tính trang trí, không cần tạo một heading riêng.

### 8.5. Mục lục cho trang dài

Mục lục (table of contents) giúp người đọc nhảy đến các phần. Mục lục nên lấy từ cấu trúc heading thực tế và liên kết đến ID ổn định của từng phần.

```html
<nav aria-label="Mục lục">
  <ol>
    <li><a href="#chuan-bi">Chuẩn bị trước khi thay lõi</a></li>
    <li><a href="#cac-buoc">Các bước thay lõi lọc</a></li>
    <li><a href="#kiem-tra">Kiểm tra sau khi lắp</a></li>
  </ol>
</nav>

<h2 id="chuan-bi">Chuẩn bị trước khi thay lõi</h2>
<h2 id="cac-buoc">Các bước thay lõi lọc</h2>
<h2 id="kiem-tra">Kiểm tra sau khi lắp</h2>
```

ID cần duy nhất trong trang và không nên thay đổi tùy tiện nếu có liên kết đến phần đó từ nơi khác. Với heading có dấu tiếng Việt hoặc ký tự đặc biệt, CMS có thể tạo slug neo; hãy kiểm tra liên kết sau khi xuất bản.

## 9. HTML ngữ nghĩa và khả năng tiếp cận

Heading không chỉ là cách trang trí. Nó tạo cấu trúc giúp công nghệ hỗ trợ điều hướng và hiểu mối quan hệ giữa các phần.

### 9.1. Dùng phần tử heading đúng mục đích

Ví dụ HTML:

```html
<main>
  <article>
    <header>
      <h1>Hướng dẫn chọn lõi lọc tương thích</h1>
      <p>Thông tin áp dụng cho các model được nêu trong bài.</p>
    </header>

    <section aria-labelledby="xac-dinh-model">
      <h2 id="xac-dinh-model">Xác định model máy</h2>
      <p>Đọc mã model trên nhãn thiết bị hoặc tài liệu đi kèm.</p>

      <section aria-labelledby="kiem-tra-ma">
        <h3 id="kiem-tra-ma">Kiểm tra mã sản phẩm</h3>
        <p>Đối chiếu mã với danh sách lõi tương thích.</p>
      </section>
    </section>
  </article>
</main>
```

Các phần tử `<section>` có thể nhóm một phần nội dung, nhưng vẫn cần heading để đặt tên cho phần đó. Không cần bọc mọi đoạn văn trong `<section>` nếu nó không tạo ra một vùng nội dung có ý nghĩa.

### 9.2. Không chọn heading theo cỡ chữ

Nếu H2 có cỡ chữ quá lớn hoặc H3 quá nhỏ theo thiết kế, hãy chỉnh CSS thay vì thay cấp heading. Thay đổi cấp heading để đạt giao diện mong muốn có thể làm sai cấu trúc nội dung.

### 9.3. Duy trì thứ bậc dễ điều hướng

Người dùng trình đọc màn hình có thể mở danh sách heading và di chuyển giữa các cấp. Nếu các heading chỉ là câu quảng cáo, lặp lại hoặc nhảy cấp bất thường, việc điều hướng trở nên khó khăn.

Hãy đảm bảo:

- Tiêu đề có ý nghĩa khi được đọc riêng.
- Cấp heading phản ánh quan hệ nội dung.
- Không bỏ cấp chỉ để đạt kiểu chữ.
- Không dùng heading để tạo hiệu ứng thị giác cho nội dung không phải tiêu đề.
- Các phần có nhãn rõ ràng và không phụ thuộc hoàn toàn vào màu sắc.

### 9.4. Không dùng ARIA để thay thế HTML đúng

Các thuộc tính ARIA có thể bổ sung tên hoặc vai trò cho vùng giao diện khi cần, nhưng không nên dùng `role="heading"` thay cho phần tử `<h1>`–`<h6>` nếu HTML heading chuẩn có thể sử dụng. Ưu tiên phần tử HTML gốc vì chúng có ngữ nghĩa và hành vi hỗ trợ sẵn.

## 10. Heading và SEO on-page

Heading là một phần của tín hiệu nội dung và trải nghiệm trang, nhưng cần được đặt trong tổng thể SEO on-page.

### 10.1. Phân biệt H1 với title tag

Title tag (`<title>`) và H1 có vai trò khác nhau:

| Thành phần | Vị trí | Vai trò |
|---|---|---|
| Title tag | Trong `<head>` của tài liệu HTML | Tên trang dùng trong tab trình duyệt và có thể được dùng làm tiêu đề kết quả tìm kiếm |
| H1 | Trong phần nội dung trang | Tiêu đề chính mà người dùng nhìn thấy khi đọc nội dung |

Hai nội dung có thể gần giống nhau nhưng không bắt buộc phải giống từng chữ. Title tag có thể ngắn gọn hơn để phù hợp ngữ cảnh kết quả tìm kiếm; H1 có thể diễn đạt tự nhiên hơn cho người đọc trên trang. Cả hai phải mô tả cùng một nội dung, không gây hiểu nhầm.

### 10.2. Heading không thay thế nội dung chất lượng

Một bài có nhiều H2/H3 nhưng mỗi phần chỉ có vài câu chung chung vẫn có thể không giải quyết được nhu cầu. Heading cần dẫn vào nội dung có thông tin, ví dụ, bằng chứng hoặc hướng dẫn tương xứng.

Không kéo dài bài bằng cách tạo nhiều heading nhỏ chỉ để có vẻ đầy đủ. Hãy xem xét mỗi phần có trả lời câu hỏi riêng hoặc giúp người đọc thực hiện một bước cụ thể không.

### 10.3. Tránh nhồi từ khóa trong heading

Việc lặp từ khóa chính xác ở mọi heading có thể làm văn bản thiếu tự nhiên và gây khó đọc. Hãy dùng từ khóa khi nó giúp mô tả chính xác chủ đề; dùng đại từ, từ đồng nghĩa và cách diễn đạt tự nhiên ở các phần khác.

### 10.4. Heading và featured snippet

Heading dạng câu hỏi có thể giúp tổ chức nội dung trả lời câu hỏi cụ thể, nhưng không bảo đảm trang được chọn làm featured snippet. Nếu phần nội dung phù hợp, hãy đặt câu hỏi rõ và trả lời trực tiếp ngay sau heading, sau đó bổ sung điều kiện, ví dụ và giới hạn.

Ví dụ:

```html
<h2>Máy lọc nước RO có cần điện không?</h2>
<p>
  Một số máy lọc nước RO cần điện để vận hành bơm hoặc bộ điều khiển,
  nhưng cấu hình cụ thể phụ thuộc model. Hãy kiểm tra tài liệu của nhà sản xuất.
</p>
```

Không nên biến mọi heading thành câu hỏi chỉ vì mong muốn xuất hiện trong đoạn trích nổi bật. Chọn hình thức phù hợp với cách người đọc tìm hiểu chủ đề.

## 11. Quản lý heading trên website có nhiều trang

Với website lớn, heading thường được tạo từ template hoặc CMS. Nếu template không có quy tắc, hàng trăm trang có thể gặp cùng một lỗi.

### 11.1. Thiết kế quy tắc cho từng template

| Loại trang | H1 gợi ý | H2 thường gặp |
|---|---|---|
| Trang danh mục | Tên danh mục và phạm vi chính | Giới thiệu danh mục, tiêu chí chọn, nhóm sản phẩm, câu hỏi thường gặp |
| Trang sản phẩm | Tên sản phẩm/model | Mô tả, thông số, tính năng, lắp đặt, bảo hành và hỗ trợ |
| Bài hướng dẫn | Nhiệm vụ hoặc vấn đề chính | Chuẩn bị, các bước, lỗi thường gặp, kiểm tra và câu hỏi |
| Trang dịch vụ | Tên dịch vụ | Phạm vi, quy trình, khu vực, chi phí, câu hỏi và liên hệ |
| Trang địa phương | Dịch vụ/sản phẩm và địa điểm thực tế | Dịch vụ tại khu vực, quy trình, thông tin địa điểm và liên hệ |
| Trang nghiên cứu | Tên nghiên cứu hoặc câu hỏi chính | Phương pháp, phát hiện, phân tích, giới hạn và nguồn |

Đây là mẫu tham khảo, không phải bộ heading bắt buộc. Người biên tập cần điều chỉnh theo nội dung thật và tránh xuất bản các phần rỗng chỉ vì template có sẵn.

### 11.2. Tránh heading tự động trùng lặp

CMS có thể tự tạo H1 từ tên bài, trong khi người biên tập lại thêm một H1 khác trong nội dung. Một số template còn dùng H2 cho tiêu đề sidebar hoặc widget, làm thứ bậc trang bị lẫn lộn.

Kiểm tra:

- H1 được tạo từ đâu: template, CMS hay nội dung nhập tay?
- Các thành phần giao diện như sidebar, footer, widget có dùng heading phù hợp không?
- Heading ẩn hoặc nội dung accordion có phản ánh nội dung thực không?
- Các module lặp lại có tạo hàng loạt heading giống nhau không?
- Nội dung được render trên mobile có giữ cấu trúc giống desktop không?

Không phải mọi heading của thành phần giao diện đều cần cùng cấp với phần nội dung chính. Hãy tổ chức theo vùng nội dung và mối quan hệ thực tế, tránh dùng H2 cho mọi nhãn widget chỉ vì muốn chữ lớn.

### 11.3. Quản trị nội dung nhiều ngôn ngữ

Khi dịch hoặc bản địa hóa, không nên dịch máy từng heading mà không kiểm tra cách người dùng tại thị trường đó diễn đạt. Hãy bảo đảm:

- Heading phản ánh câu hỏi và ý định tìm kiếm địa phương.
- Thuật ngữ nhất quán với sản phẩm và tài liệu chính thức.
- Cấp heading giữ quan hệ nội dung giữa các phiên bản tương ứng.
- Có thể thay đổi bố cục khi hành trình người dùng ở thị trường khác nhau.
- Không giữ heading chỉ vì nó có trong bản gốc nếu phần nội dung không phù hợp địa phương.

Các phiên bản ngôn ngữ có thể có cấu trúc hơi khác nếu nhu cầu và thông tin thực tế khác nhau. Điều quan trọng là mỗi phiên bản rõ ràng và phục vụ người dùng của nó.

## 12. Kiểm tra cấu trúc heading trước khi xuất bản

Kiểm tra thủ công kết hợp công cụ giúp phát hiện lỗi trong outline và HTML đã render.

### 12.1. Kiểm tra bằng mắt

- Đọc H1 để xác định trang có đúng chủ đề không.
- Chỉ đọc H2 để xem trình tự có logic và bao phủ nhu cầu chính không.
- Đọc H3 dưới từng H2 để kiểm tra quan hệ cha-con.
- Kiểm tra heading có mô tả đúng nội dung theo sau không.
- Xem có phần nào lặp, quá nhỏ hoặc không cần thiết không.
- Kiểm tra tiêu đề dài có dễ hiểu trên mobile không.

### 12.2. Kiểm tra HTML đã render

Kiểm tra DOM sau khi trang được render, không chỉ xem nội dung trong trình soạn thảo. Một số CMS hoặc JavaScript có thể thêm heading động, tạo trùng H1 hoặc thay đổi thứ bậc sau khi tải trang.

Có thể dùng:

- Công cụ kiểm tra accessibility trong trình duyệt.
- Trình đọc màn hình hoặc danh sách heading của công cụ hỗ trợ.
- Công cụ crawl để xuất H1, H2 và các heading khác.
- DevTools để xem phần tử HTML thực tế.
- Kiểm tra mẫu trên desktop và mobile.

### 12.3. Checklist kiểm tra heading

- [ ] Trang có một tiêu đề chính H1 rõ ràng cho nội dung trung tâm.
- [ ] H1 mô tả đúng nội dung và phù hợp với title tag.
- [ ] H2 chia các phần lớn theo hành trình và ý định người đọc.
- [ ] H3 chỉ được dùng cho các phần con của H2 phù hợp.
- [ ] H4–H6 chỉ xuất hiện khi cấu trúc thực sự cần nhiều cấp sâu hơn.
- [ ] Không nhảy cấp heading chỉ để đạt cỡ chữ mong muốn.
- [ ] Heading mô tả đúng phần nội dung theo sau.
- [ ] Từ khóa được dùng tự nhiên, không lặp máy móc.
- [ ] Không có heading rỗng, trùng lặp hoặc chỉ chứa từ khóa.
- [ ] Đoạn văn, danh sách, bảng và media được đặt dưới phần phù hợp.
- [ ] Mục lục và liên kết neo hoạt động nếu trang có mục lục.
- [ ] HTML sau render giữ cấu trúc đúng trên desktop và mobile.
- [ ] Heading hỗ trợ điều hướng bằng bàn phím và công nghệ hỗ trợ.

## 13. Ví dụ hoàn chỉnh: tổ chức nội dung cho trang hướng dẫn SEO

Giả sử trang cần giải thích cách kiểm tra khả năng lập chỉ mục cho một URL. Người đọc muốn biết URL có thể được index hay không, cách kiểm tra và cách xử lý các trạng thái thường gặp.

### 13.1. Outline đề xuất

```text
H1: Cách kiểm tra một URL có được lập chỉ mục hay không
  H2: Phân biệt crawl, index và hiển thị trên tìm kiếm
  H2: Chuẩn bị URL và quyền truy cập công cụ
  H2: Kiểm tra URL trong Search Console
    H3: Xem trạng thái lập chỉ mục
    H3: Kiểm tra URL canonical
    H3: Xem lần crawl gần nhất
  H2: Kiểm tra các chỉ thị kỹ thuật
    H3: Robots.txt và robots meta
    H3: Canonical và redirect
    H3: Mã phản hồi HTTP
  H2: Xử lý các trạng thái thường gặp
  H2: Khi nào cần kiểm tra lại?
  H2: Câu hỏi thường gặp
```

Outline này đưa người đọc từ hiểu khái niệm đến chuẩn bị, kiểm tra, chẩn đoán và hành động. H3 được dùng để chia nhỏ phần kiểm tra kỹ thuật; các bước xử lý lớn vẫn nằm ở H2.

### 13.2. Kiểm tra tính đầy đủ

Trước khi viết chi tiết, nhóm nội dung cần xác nhận bài sẽ giải thích rõ các trường hợp như URL chưa được phát hiện, đã crawl nhưng chưa index, bị chặn bởi robots, có `noindex`, canonical được chọn khác hoặc lỗi máy chủ. Nếu không có đủ chuyên môn để giải thích một trạng thái, cần tham khảo tài liệu chính thức hoặc người phụ trách kỹ thuật.

### 13.3. Kiểm tra heading sau khi xuất bản

Sau khi CMS render trang, kiểm tra:

- H1 có xuất hiện một lần ở vùng nội dung chính không?
- Tiêu đề của widget, sidebar hoặc menu có làm rối danh sách heading không?
- Các H3 có thuộc đúng H2 không?
- Mục lục có trỏ đến ID thực tế không?
- Nội dung accordion có heading và trạng thái truy cập phù hợp không?
- Heading có bị lặp do template và nội dung biên tập cùng tạo không?

## 14. Những sai lầm thường gặp khi tổ chức heading

- **Dùng heading để tạo kiểu chữ:** chọn H2 hoặc H3 chỉ vì giao diện đẹp hơn.
- **Không có tiêu đề chính rõ ràng:** H1 quá chung chung hoặc không mô tả nhiệm vụ trang.
- **Dùng nhiều H1 không có chủ đích:** template và nội dung cùng sinh H1 khiến cấu trúc khó hiểu.
- **Nhảy cấp tùy tiện:** H1 chuyển thẳng sang H3 hoặc H4 không có quan hệ phân cấp.
- **Heading không phản ánh nội dung:** tiêu đề nói về chi phí nhưng phần bên dưới lại mô tả tính năng.
- **Nhồi từ khóa:** lặp cụm từ chính xác ở mọi heading làm câu chữ thiếu tự nhiên.
- **Chia quá vụn:** mỗi đoạn ngắn đều có heading, khiến bài bị ngắt liên tục.
- **Gộp quá nhiều ý:** một heading chứa nhiều chủ đề độc lập và khó quét.
- **Sao chép outline đối thủ:** không xét nhu cầu riêng và bằng chứng doanh nghiệp có thể cung cấp.
- **Tạo heading rỗng từ template:** trang hiển thị phần như “Thông tin bổ sung” dù không có nội dung.
- **Bỏ qua HTML render:** outline trong CMS đúng nhưng template hoặc JavaScript làm thay đổi DOM.
- **Không kiểm tra accessibility:** người dùng trình đọc màn hình khó điều hướng qua các phần.
- **Dùng heading như yếu tố xếp hạng độc lập:** tập trung vào số lượng heading thay vì chất lượng nội dung.

## Kết luận

Tổ chức heading theo thứ bậc hợp lý giúp người đọc hiểu chủ đề, quét nhanh thông tin và điều hướng giữa các phần; đồng thời tạo cấu trúc ngữ nghĩa rõ ràng cho công cụ tìm kiếm và công nghệ hỗ trợ. Hãy bắt đầu từ ý định tìm kiếm, xác định H1 cho chủ đề chính, chia H2 theo các phần lớn và dùng H3 trở xuống cho các ý con thực sự cần thiết. Viết tiêu đề cụ thể, phản ánh đúng nội dung, sử dụng từ khóa tự nhiên và kiểm tra HTML sau khi render. Một outline mạch lạc, nội dung hữu ích và cấu trúc dễ tiếp cận quan trọng hơn việc tạo thật nhiều heading hoặc cố nhồi từ khóa vào từng cấp.
