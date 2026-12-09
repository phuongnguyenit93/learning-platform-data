# HTML, CSS và template dưới góc nhìn đặc tả kết quả hiển thị

Một giao diện web có thể được xây dựng bằng cách ra lệnh cho trình duyệt tạo từng phần tử, gắn từng thuộc tính và cập nhật từng kiểu hiển thị. Nhưng phần lớn giao diện hiện đại được mô tả theo cách khai báo: HTML nêu cấu trúc và ý nghĩa nội dung, CSS nêu quy tắc trình bày, còn template kết hợp cấu trúc với dữ liệu để tạo nội dung theo từng yêu cầu.

Ba lớp này cho phép người phát triển mô tả giao diện cần có thay vì tự viết toàn bộ chuỗi thao tác vẽ lên màn hình. Trình duyệt hoặc template engine diễn giải mô tả đó, xây dựng cấu trúc nội bộ và quyết định cách hiển thị. Đây là một ví dụ gần gũi của lập trình khai báo: mã nguồn nêu kết quả hoặc quy tắc mong muốn, engine chịu trách nhiệm tìm cách thực hiện.

## 1. Giao diện khai báo là gì?

Trong giao diện khai báo (declarative UI), người phát triển mô tả:

- Nội dung nào xuất hiện.
- Các phần tử có quan hệ cha con ra sao.
- Thành phần mang ý nghĩa gì.
- Trạng thái nào làm nội dung hoặc thuộc tính thay đổi.
- Quy tắc nào quyết định màu sắc, khoảng cách, bố cục và cách thích ứng với kích thước màn hình.

Ví dụ HTML:

~~~html
<main>
  <h1>Danh sách khóa học</h1>
  <p>Chọn một khóa học để xem nội dung.</p>
  <ul>
    <li>SQL cơ bản</li>
    <li>Lập trình khai báo</li>
  </ul>
</main>
~~~

Đoạn mã mô tả một vùng nội dung chính có tiêu đề, đoạn giới thiệu và danh sách. Người viết không cần gọi API tạo từng node, nối node vào cha rồi tính vị trí từng dòng chữ. Trình duyệt phân tích markup và xây dựng DOM.

Ví dụ CSS:

~~~css
main {
  max-width: 60rem;
  margin-inline: auto;
  padding: 1.5rem;
}

h1 {
  font-size: 2rem;
  line-height: 1.2;
}
~~~

CSS mô tả quy tắc áp dụng cho các phần tử phù hợp selector. Trình duyệt xác định phần tử nào khớp, tính style cuối cùng và thực hiện layout, paint.

Ví dụ template:

~~~html
<ul>
  {{#each courses}}
    <li>{{name}}</li>
  {{/each}}
</ul>
~~~

Template mô tả cấu trúc lặp theo dữ liệu courses. Template engine tạo ra nội dung tương ứng với danh sách tại thời điểm render. Cú pháp trên minh họa kiểu Handlebars; các engine khác có cú pháp và quy tắc escaping riêng.

## 2. Ba lớp có trách nhiệm khác nhau

| Lớp | Câu hỏi chính | Vai trò |
|---|---|---|
| HTML | Nội dung và cấu trúc là gì? | Tạo phần tử, quan hệ cha con và ngữ nghĩa |
| CSS | Nội dung được trình bày như thế nào? | Chọn phần tử và áp dụng quy tắc hiển thị |
| Template | Cấu trúc thay đổi theo dữ liệu ra sao? | Kết hợp dữ liệu, điều kiện và vòng lặp để sinh markup |

Ví dụ một thẻ khóa học:

- HTML mô tả tiêu đề, mô tả và liên kết.
- CSS mô tả thẻ có viền, khoảng cách và bố cục.
- Template lấy tên, mô tả và URL từ một đối tượng khóa học.

Việc tách lớp giúp thay đổi cách trình bày mà không phải sửa dữ liệu, hoặc đổi dữ liệu mà không phải viết lại cấu trúc chung.

Tách lớp không có nghĩa mỗi lớp không bao giờ phụ thuộc lớp khác. Template sinh HTML; CSS selector dựa trên cấu trúc HTML; trạng thái ứng dụng có thể quyết định template nào được render. Điều cần giữ rõ là mỗi lớp nên chịu trách nhiệm cho một loại quyết định.

## 3. HTML mô tả cấu trúc và ngữ nghĩa

HTML (HyperText Markup Language) là ngôn ngữ đánh dấu dùng để mô tả tài liệu web. Nó định nghĩa các phần tử, thuộc tính và quan hệ cấu trúc. Trình duyệt phân tích HTML để tạo Document Object Model (DOM).

Một số phần tử thường gặp:

| Phần tử | Ý nghĩa |
|---|---|
| main | Nội dung chính của trang |
| header | Phần đầu của trang hoặc một khu vực |
| nav | Nhóm liên kết điều hướng |
| section | Một nhóm nội dung có chủ đề |
| article | Nội dung độc lập có thể được phân phối riêng |
| aside | Nội dung phụ liên quan |
| footer | Phần cuối của trang hoặc một khu vực |
| form | Biểu mẫu nhận dữ liệu người dùng |
| button | Điều khiển thực hiện một hành động |

Phần tử ngữ nghĩa (semantic element) mô tả mục đích của nội dung thay vì chỉ tạo một hộp chung. Ví dụ, dùng button cho hành động và a cho điều hướng giúp trình duyệt, công nghệ hỗ trợ và người đọc hiểu đúng vai trò.

### 3.1. Cấu trúc HTML

Ví dụ:

~~~html
<article class="course-card">
  <header>
    <h2>SQL cơ bản</h2>
    <p>Truy vấn và tổ chức dữ liệu quan hệ.</p>
  </header>
  <a href="/courses/sql-basics">Xem khóa học</a>
</article>
~~~

DOM tương ứng có thể hình dung:

~~~text
article.course-card
├── header
│   ├── h2
│   │   └── "SQL cơ bản"
│   └── p
│       └── "Truy vấn và tổ chức dữ liệu quan hệ."
└── a[href="/courses/sql-basics"]
    └── "Xem khóa học"
~~~

DOM là cây đối tượng mà trình duyệt tạo từ tài liệu HTML. JavaScript có thể đọc hoặc thay đổi cây này, nhưng HTML ban đầu vẫn là bản mô tả cấu trúc đầu vào.

### 3.2. Ngữ nghĩa quan trọng hơn tên class

Class như course-card chủ yếu phục vụ chọn style hoặc định danh trong ứng dụng. Nó không tự tạo ngữ nghĩa tương đương với article, button hay nav.

Ví dụ:

~~~html
<div class="button" onclick="save()">Lưu</div>
~~~

phải tự bổ sung vai trò bàn phím, focus, trạng thái disabled và semantics nếu muốn hoạt động như nút. Dùng phần tử phù hợp:

~~~html
<button type="button">Lưu</button>
~~~

giúp trình duyệt cung cấp hành vi và semantics nền tảng. Nếu cần xử lý hành động, JavaScript có thể đăng ký event listener cho button.

## 4. CSS mô tả quy tắc trình bày

CSS (Cascading Style Sheets) mô tả cách các phần tử được trình bày. Một rule thường gồm selector và một hoặc nhiều declaration:

~~~css
.course-card {
  border: 1px solid #d7dce2;
  border-radius: 0.75rem;
  padding: 1rem;
  background: white;
}

.course-card h2 {
  margin-block: 0 0.5rem;
  font-size: 1.25rem;
}
~~~

Selector xác định phần tử được chọn; declaration mô tả thuộc tính và giá trị mong muốn. Trình duyệt tìm phần tử khớp selector rồi tính style áp dụng.

CSS không yêu cầu người viết tính tọa độ tuyệt đối cho mọi phần tử. Ta có thể mô tả quan hệ bố cục:

~~~css
.course-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 1rem;
}
~~~

Quy tắc này yêu cầu một lưới ba cột có khoảng cách đều. Trình duyệt tính kích thước thực tế dựa trên vùng chứa, nội dung, font, viewport và các quy tắc liên quan.

## 5. Cascade: nhiều quy tắc cùng tác động

Tên CSS nhấn mạnh cơ chế cascade (xếp tầng). Một phần tử có thể khớp nhiều selector, và nhiều nguồn style có thể cùng khai báo một thuộc tính. Trình duyệt phải xác định declaration nào thắng.

Ví dụ:

~~~css
p {
  color: black;
}

.notice {
  color: navy;
}

#main-notice {
  color: darkgreen;
}
~~~

Với phần tử:

~~~html
<p id="main-notice" class="notice">Thông báo</p>
~~~

Màu cuối cùng thường là darkgreen vì selector ID có specificity cao hơn selector class và selector phần tử, giả sử các declaration cùng origin, importance và cascade layer.

### 5.1. Cascade không chỉ là specificity

Việc chọn declaration cuối cùng còn xét nhiều yếu tố như:

- Nguồn khai báo (origin), chẳng hạn style của trình duyệt, người dùng hoặc tác giả.
- Mức độ importance, gồm declaration thông thường và !important.
- Cascade layer nếu có.
- Specificity của selector.
- Phạm vi áp dụng và độ gần của scope trong các trường hợp tương ứng.
- Thứ tự xuất hiện khi các yếu tố trước đó tương đương.

Vì vậy, không nên giải thích cascade chỉ bằng câu “selector cụ thể hơn luôn thắng”. Một declaration !important hoặc một layer có thứ tự ưu tiên khác có thể thay đổi kết quả.

### 5.2. Tránh specificity quá cao

Selector lồng quá sâu hoặc phụ thuộc nhiều ID có thể làm việc ghi đè khó khăn:

~~~css
body main .page .content article.course-card h2 {
  color: navy;
}
~~~

Một class rõ ràng thường dễ tái sử dụng hơn:

~~~css
.course-card__title {
  color: navy;
}
~~~

CSS architecture nên giữ selector đủ rõ để quản lý nhưng không làm mọi thay đổi trở thành cuộc đua specificity.

## 6. Inheritance, box model và layout

### 6.1. Inheritance

Một số thuộc tính như color và font-family thường được kế thừa từ phần tử cha xuống phần tử con. Một số thuộc tính khác như margin, border và padding không tự kế thừa theo cách đó.

Ví dụ:

~~~css
body {
  color: #20242a;
  font-family: system-ui, sans-serif;
}
~~~

Nội dung con thường nhận màu chữ và font từ body nếu không có rule khác ghi đè. Kế thừa giúp giảm lặp lại các thiết lập chung.

### 6.2. Box model

Mỗi phần tử hộp có thể được mô tả bằng:

- Content: vùng nội dung.
- Padding: khoảng đệm bên trong.
- Border: đường viền.
- Margin: khoảng cách bên ngoài.

Có thể chọn box sizing thống nhất:

~~~css
*,
*::before,
*::after {
  box-sizing: border-box;
}
~~~

Với border-box, chiều rộng và chiều cao khai báo bao gồm content, padding và border. Điều này thường giúp dự đoán kích thước dễ hơn.

### 6.3. Flexbox và Grid

Flexbox phù hợp với bố cục một chiều, chẳng hạn các phần tử xếp theo hàng hoặc cột:

~~~css
.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}
~~~

Grid phù hợp với bố cục hai chiều gồm hàng và cột:

~~~css
.dashboard {
  display: grid;
  grid-template-columns: 16rem minmax(0, 1fr);
  gap: 1.5rem;
}
~~~

Trong cả hai trường hợp, người viết nêu quy tắc phân bố; trình duyệt tính vị trí và kích thước cụ thể.

## 7. Responsive design là quy tắc theo điều kiện

Một giao diện cần thích ứng với nhiều kích thước màn hình. CSS media query mô tả quy tắc áp dụng khi điều kiện môi trường phù hợp:

~~~css
.course-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 1rem;
}

@media (max-width: 48rem) {
  .course-grid {
    grid-template-columns: 1fr;
  }
}
~~~

Khi viewport hẹp hơn ngưỡng đã nêu, lưới chuyển sang một cột. Người viết không cần tự phát hiện từng lần resize rồi tính lại tọa độ bằng JavaScript.

Container query cho phép style dựa trên kích thước vùng chứa thay vì toàn viewport:

~~~css
.course-list {
  container-type: inline-size;
}

@container (max-width: 32rem) {
  .course-card {
    padding: 0.75rem;
  }
}
~~~

Responsive CSS mô tả các quy tắc theo điều kiện. Nó không bảo đảm giao diện đẹp ở mọi kích thước; cần kiểm tra nội dung dài, font phóng to, zoom, thiết bị cảm ứng và các trạng thái thực tế.

## 8. Template kết hợp dữ liệu và cấu trúc

Template (mẫu) định nghĩa một cấu trúc có thể tái sử dụng, trong đó một số vị trí được thay bằng dữ liệu. Template engine nhận template và context, sau đó tạo HTML hoặc một cây giao diện.

Ví dụ template Handlebars:

~~~handlebars
<section class="course-list">
  <h1>{{pageTitle}}</h1>
  <ul>
    {{#each courses}}
      <li>
        <h2>{{name}}</h2>
        <p>{{summary}}</p>
        <a href="{{url}}">Xem khóa học</a>
      </li>
    {{/each}}
  </ul>
</section>
~~~

Context dữ liệu:

~~~json
{
  "pageTitle": "Khóa học nổi bật",
  "courses": [
    {
      "name": "SQL cơ bản",
      "summary": "Học truy vấn dữ liệu quan hệ.",
      "url": "/courses/sql"
    },
    {
      "name": "Lập trình khai báo",
      "summary": "Mô tả kết quả và quy tắc.",
      "url": "/courses/declarative"
    }
  ]
}
~~~

Template engine lặp qua courses và tạo một phần tử li cho mỗi mục. Khi thêm khóa học vào dữ liệu, cùng một template có thể hiển thị mục mới mà không cần viết thêm markup riêng.

### 8.1. Template không phải lúc nào cũng hoàn toàn khai báo

Template có thể hỗ trợ:

- Thay thế biến.
- Điều kiện.
- Vòng lặp.
- Include hoặc kế thừa template.
- Helper hoặc function tùy biến.

Khi template chứa nhiều nhánh điều kiện, tính toán và truy cập dữ liệu phức tạp, nó bắt đầu gánh trách nhiệm của logic ứng dụng. Khi đó, nên chuyển quyết định nghiệp vụ vào lớp xử lý dữ liệu hoặc view model, để template chủ yếu mô tả cách trình bày.

Ví dụ, thay vì tính giá sau giảm và quyền mua ngay trong template, backend có thể chuẩn bị:

~~~json
{
  "displayPrice": "450.000 đ",
  "canPurchase": true,
  "purchaseLabel": "Mua khóa học"
}
~~~

Template chỉ hiển thị các giá trị đã được chuẩn bị. Điều này giúp kiểm thử logic nghiệp vụ độc lập với HTML.

## 9. Server-side rendering và client-side rendering

Template engine có thể chạy ở server hoặc trong trình duyệt.

### 9.1. Server-side rendering (SSR)

Server nhận request, lấy dữ liệu, render template thành HTML rồi gửi HTML cho trình duyệt:

~~~text
Request
   |
   v
Server lấy dữ liệu
   |
   v
Template engine
   |
   v
HTML response
   |
   v
Browser parse HTML và render
~~~

SSR thường giúp trình duyệt nhận được nội dung HTML ban đầu ngay trong response. Server chịu trách nhiệm render theo request và dữ liệu tương ứng.

### 9.2. Client-side rendering (CSR)

Server có thể gửi một HTML shell cùng JavaScript; ứng dụng phía trình duyệt lấy dữ liệu rồi tạo giao diện:

~~~text
HTML shell + JavaScript
          |
          v
Browser tải ứng dụng
          |
          v
Fetch dữ liệu
          |
          v
Render UI tree
          |
          v
DOM cập nhật
~~~

CSR có thể phù hợp với ứng dụng tương tác nhiều, nhưng nội dung ban đầu có thể phụ thuộc thời gian tải JavaScript và dữ liệu.

### 9.3. Hydration

Một số framework render HTML trước trên server rồi chạy JavaScript ở client để gắn hành vi tương tác lên DOM đã có. Quá trình này thường gọi là hydration.

Server và client cần thống nhất cấu trúc và dữ liệu ban đầu. Nếu hai phía render khác nhau, có thể xuất hiện hydration mismatch, giao diện nhấp nháy hoặc phải render lại một phần.

SSR, CSR và hydration là chiến lược triển khai giao diện. Chúng không thay đổi nguyên tắc cốt lõi rằng cấu trúc giao diện có thể được mô tả bằng một cây hoặc template.

## 10. Trình duyệt diễn giải HTML và CSS như thế nào?

Quá trình đơn giản hóa:

~~~text
HTML source ---------> HTML parser ---------> DOM
                                              |
CSS source ----------> CSS parser ----------> CSSOM
                                              |
                                              v
                                      Style calculation
                                              |
                                              v
                                           Layout
                                              |
                                              v
                                            Paint
                                              |
                                              v
                                         Composite
                                              |
                                              v
                                           Screen
~~~

- HTML parser chuyển markup thành DOM.
- CSS parser tạo cấu trúc quy tắc style, thường được gọi là CSSOM.
- Trình duyệt kết hợp DOM và CSS để tính style áp dụng.
- Layout xác định hình học và vị trí các hộp.
- Paint tạo các lệnh vẽ chữ, màu, viền và hình ảnh.
- Compositing kết hợp các layer thành hình ảnh cuối.

Đây là mô hình khái quát; trình duyệt có thể tối ưu hoặc xen kẽ các bước tùy thay đổi và kiến trúc nội bộ. Ví dụ, một thay đổi chỉ ảnh hưởng transform có thể được xử lý khác với thay đổi làm thay đổi kích thước layout.

## 11. Giao diện khai báo và thao tác DOM mệnh lệnh

Có thể tạo cùng một danh sách bằng thao tác DOM:

~~~javascript
const list = document.createElement("ul");

for (const course of courses) {
  const item = document.createElement("li");
  const title = document.createElement("h2");
  title.textContent = course.name;
  item.append(title);
  list.append(item);
}

document.querySelector("#content").append(list);
~~~

Đây là cách mệnh lệnh: mã chỉ rõ từng bước tạo node, gắn node con và chèn vào document.
Ví dụ giả định biến courses là một mảng đã có dữ liệu và phần tử có id content tồn tại trong tài liệu.

Ở cách khai báo, cấu trúc được mô tả trong HTML hoặc template:

~~~html
<ul>
  {{#each courses}}
    <li><h2>{{name}}</h2></li>
  {{/each}}
</ul>
~~~

Template engine quyết định cách tạo node hoặc HTML từ mô tả. Khi dữ liệu thay đổi, ứng dụng có thể render lại template hoặc dùng framework để cập nhật phần giao diện cần thiết.

| Tiêu chí | Thao tác DOM mệnh lệnh | Mô tả giao diện khai báo |
|---|---|---|
| Trọng tâm | Chuỗi thao tác tạo và cập nhật node | Cấu trúc giao diện ứng với dữ liệu/trạng thái |
| Cập nhật | Người viết quản lý từng thay đổi | Renderer hoặc framework tính phần cần cập nhật |
| Tổ chức | Có thể phân tán thao tác DOM | Có thể gom cấu trúc vào template/component |
| Kiểm thử | Theo dõi hành động và trạng thái DOM | Kiểm tra đầu ra từ dữ liệu và trạng thái |
| Phù hợp | Tương tác DOM nhỏ hoặc API cấp thấp | Giao diện có cấu trúc và trạng thái rõ |

Không có nghĩa code khai báo không thể gọi JavaScript mệnh lệnh. Sự kiện click, gọi API, focus phần tử hoặc tích hợp thư viện vẫn cần hành động. Khai báo chủ yếu giúp quản lý cách giao diện phản ánh dữ liệu và trạng thái.

## 12. Component và UI tree

Framework giao diện thường đóng gói cấu trúc thành component. Một component nhận props hoặc dữ liệu đầu vào, có thể quản lý state, rồi mô tả cây giao diện cần hiển thị.

Ví dụ JSX:

~~~jsx
function CourseCard({ course }) {
  return (
    <article className="course-card">
      <h2>{course.name}</h2>
      <p>{course.summary}</p>
      <a href={course.url}>Xem khóa học</a>
    </article>
  );
}

function CourseList({ courses }) {
  return (
    <div className="course-list">
      {courses.map(course => (
        <CourseCard key={course.id} course={course} />
      ))}
    </div>
  );
}
~~~

Component mô tả cấu trúc dựa trên props. Framework tạo hoặc cập nhật DOM tương ứng khi dữ liệu đầu vào hoặc state thay đổi.

JSX là cú pháp mở rộng được biên dịch thành lời gọi JavaScript; nó không phải HTML thuần. Dù vậy, cách viết component thường mang phong cách khai báo vì hàm trả về mô tả cây giao diện thay vì tự thực hiện mọi thao tác DOM.

### 12.1. State và UI

Một cách tư duy phổ biến:

\[
\text{UI} = f(\text{props}, \text{state})
\]

Giao diện là kết quả của hàm mô tả dựa trên đầu vào và trạng thái. Khi state thay đổi, framework yêu cầu render lại và xác định cập nhật cần thiết.

Ví dụ:

~~~jsx
import { useState } from "react";

function Counter() {
  const [count, setCount] = useState(0);

  return (
    <section>
      <p>Số lần: {count}</p>
      <button onClick={() => setCount(count + 1)}>
        Tăng
      </button>
    </section>
  );
}
~~~

Phần JSX mô tả giao diện theo count. Event handler vẫn là đoạn mã mệnh lệnh được gọi khi người dùng tương tác; nó cập nhật state. Framework xử lý việc đồng bộ state mới với DOM.

Không nên xem UI khai báo là không có logic. Logic sự kiện và chuyển trạng thái vẫn tồn tại; cách khai báo giúp tách phần mô tả kết quả giao diện khỏi chi tiết cập nhật DOM.

## 13. HTML semantics và khả năng truy cập

Giao diện đúng về mặt hình ảnh chưa chắc dễ sử dụng với bàn phím hoặc công nghệ hỗ trợ. HTML ngữ nghĩa là một phần của hợp đồng giao diện.

Ví dụ biểu mẫu:

~~~html
<form>
  <label for="email">Địa chỉ email</label>
  <input
    id="email"
    name="email"
    type="email"
    autocomplete="email"
    required
  >
  <button type="submit">Đăng ký</button>
</form>
~~~

Label được liên kết với input qua for và id. Kiểu email và thuộc tính required giúp trình duyệt cung cấp semantics và một phần kiểm tra cơ bản.

Một số nguyên tắc:

- Dùng heading theo cấu trúc nội dung, không chỉ để tạo chữ lớn.
- Dùng button cho hành động và link cho điều hướng.
- Gắn label cho input.
- Đảm bảo focus bàn phím nhìn thấy được.
- Không chỉ dùng màu sắc để truyền tải trạng thái.
- Cung cấp văn bản thay thế phù hợp cho hình ảnh có ý nghĩa.
- Kiểm tra tương phản và khả năng phóng to nội dung.

Thuộc tính HTML như required hoặc type=email không thay thế validation phía server. Dữ liệu gửi lên vẫn phải được kiểm tra ở nơi có thẩm quyền.

## 14. Template và an toàn đầu ra

Template engine có thể đưa dữ liệu do người dùng cung cấp vào HTML. Nếu không escaping đúng ngữ cảnh, dữ liệu có thể bị diễn giải như markup hoặc JavaScript, gây Cross-Site Scripting (XSS).

Ví dụ dữ liệu nguy hiểm:

~~~text
<img src=x onerror=alert(1)>
~~~

Nếu chèn chuỗi này như HTML thô, trình duyệt có thể tạo phần tử và xử lý event handler. Nếu hiển thị như văn bản đã escape, dấu ngoặc nhọn được biểu diễn an toàn thay vì tạo node HTML.

Nguyên tắc:

- Dùng cơ chế auto-escape mặc định của template engine.
- Không tắt escaping cho dữ liệu không đáng tin cậy.
- Nếu cần hiển thị rich HTML, sanitize bằng thư viện phù hợp và chính sách allowlist.
- Escape theo ngữ cảnh HTML text, attribute, URL hoặc JavaScript; một kiểu escape không dùng an toàn cho mọi ngữ cảnh.
- Không ghép chuỗi đầu vào vào inline script hoặc event handler.
- Kiểm tra URL trước khi đưa vào href hoặc src, đặc biệt với scheme không mong muốn.

Tên helper và cú pháp escape phụ thuộc template engine. Cần hiểu rõ hành vi mặc định thay vì giả định mọi dấu ngoặc đều tự được xử lý.

## 15. Form và validation khai báo

HTML hỗ trợ một số ràng buộc đầu vào qua thuộc tính:

~~~html
<form>
  <label for="age">Tuổi</label>
  <input
    id="age"
    name="age"
    type="number"
    min="18"
    max="120"
    required
  >
  <button type="submit">Gửi</button>
</form>
~~~

Markup mô tả kiểu dữ liệu và giới hạn cơ bản. Trình duyệt có thể kiểm tra trước khi gửi form.

Nhưng validation phía client có thể bị bỏ qua hoặc giả mạo. Server phải xác thực lại mọi dữ liệu quan trọng, kiểm tra quyền và quy tắc nghiệp vụ. HTML constraints chủ yếu cải thiện trải nghiệm nhập liệu.

CSS có thể trình bày trạng thái:

~~~css
input:invalid {
  border-color: #b42318;
}

input:focus-visible {
  outline: 3px solid #2563eb;
  outline-offset: 2px;
}
~~~

Pseudo-class như invalid và focus-visible cho phép mô tả style dựa trên trạng thái phần tử mà không cần JavaScript tự gắn class trong từng lần chuyển trạng thái.

## 16. Tổ chức CSS bằng design tokens

Khi nhiều component dùng chung màu, khoảng cách và kiểu chữ, có thể định nghĩa CSS custom properties:

~~~css
:root {
  --color-text: #20242a;
  --color-primary: #2457c5;
  --space-1: 0.25rem;
  --space-2: 0.5rem;
  --space-3: 1rem;
  --radius-card: 0.75rem;
}

.course-card {
  color: var(--color-text);
  border-radius: var(--radius-card);
  padding: var(--space-3);
}

.course-card a {
  color: var(--color-primary);
}
~~~

Design tokens gom các giá trị thiết kế thành một nguồn dùng chung. Khi đổi màu chủ đạo hoặc thang khoảng cách, nhiều component có thể nhận thay đổi qua cùng một biến.

Custom properties cũng có thể được đặt ở phạm vi component hoặc thay đổi theo theme:

~~~css
[data-theme="dark"] {
  --color-text: #f4f5f7;
  --color-primary: #9bb8ff;
}
~~~

Theme là một trạng thái trình bày. Có thể chọn theme bằng thuộc tính trên phần tử gốc; CSS áp dụng các giá trị tương ứng.

## 17. Hiệu năng: thay đổi giao diện có chi phí khác nhau

Trình duyệt cần tính toán lại một phần giao diện khi DOM, CSS hoặc kích thước viewport thay đổi. Một số thao tác có thể kích hoạt:

- Style recalculation: tính lại style áp dụng.
- Layout/reflow: tính lại kích thước và vị trí.
- Paint: vẽ lại phần bị ảnh hưởng.
- Composite: kết hợp các layer.

Thay đổi chiều rộng hoặc font có thể ảnh hưởng layout của nhiều phần tử. Thay đổi transform hoặc opacity thường có thể được xử lý ở giai đoạn compositing nếu điều kiện phù hợp, nhưng không có bảo đảm mọi trường hợp đều chỉ dùng GPU.

Một số thực hành:

- Ưu tiên CSS layout như Grid và Flexbox thay cho tính tọa độ bằng JavaScript.
- Tránh selector quá phức tạp khi không cần thiết.
- Không đọc layout xen kẽ với nhiều lần ghi style gây layout thrashing.
- Dùng ảnh có kích thước phù hợp và khai báo width/height để giảm layout shift.
- Chỉ dùng animation cho thuộc tính phù hợp với hiệu năng và khả năng truy cập.
- Đo bằng công cụ hiệu năng của trình duyệt trước khi tối ưu.

Khai báo không đồng nghĩa tự động nhanh. Engine có thể tối ưu nhiều việc, nhưng DOM quá lớn, CSS phức tạp hoặc render lại không cần thiết vẫn gây chi phí.

## 18. Kiểm thử giao diện khai báo

Kiểm thử nên bao phủ cấu trúc, style, dữ liệu và hành vi.

### 18.1. Kiểm thử HTML và template

- Dữ liệu rỗng có tạo giao diện empty state phù hợp không?
- Danh sách dài có hiển thị đầy đủ không?
- Giá trị có ký tự đặc biệt được escape đúng không?
- URL thiếu hoặc không hợp lệ được xử lý ra sao?
- Các nhánh điều kiện có tạo markup hợp lệ không?

### 18.2. Kiểm thử CSS và responsive

- Kiểm tra ở viewport hẹp, vừa và rộng.
- Kiểm tra nội dung dài, từ không có khoảng trắng và font phóng to.
- Kiểm tra theme sáng/tối nếu có.
- Kiểm tra trạng thái hover, focus, disabled và invalid.
- Kiểm tra trình duyệt mục tiêu và thiết bị cảm ứng.

### 18.3. Kiểm thử accessibility

- Điều hướng toàn bộ bằng bàn phím.
- Kiểm tra thứ tự heading và landmark.
- Kiểm tra label, tên accessible và trạng thái điều khiển.
- Dùng công cụ tự động kết hợp kiểm tra thủ công bằng screen reader.
- Kiểm tra tương phản và trạng thái focus.

### 18.4. Visual regression

Ảnh chụp giao diện có thể được so sánh giữa phiên bản để phát hiện thay đổi ngoài ý muốn. Cần kiểm soát viewport, font, dữ liệu mẫu, thời điểm chụp và môi trường trình duyệt để giảm sai khác giả.

Visual test không thay thế kiểm tra semantics hoặc hành vi. Hai trang có thể trông giống nhau nhưng một trang có cấu trúc heading, label hoặc keyboard interaction sai.

## 19. Khi nào HTML/CSS/template không đủ?

Khai báo rất phù hợp với cấu trúc và trình bày, nhưng không phải mọi tương tác đều có thể giải quyết chỉ bằng markup và CSS.

JavaScript hoặc logic ứng dụng vẫn cần cho:

- Gọi API và xử lý phản hồi.
- Quản lý state phức tạp.
- Điều phối nhiều bước tương tác.
- Xử lý sự kiện tùy biến.
- Đồng bộ dữ liệu với server.
- Tích hợp thiết bị hoặc API trình duyệt.

Một thiết kế tốt giữ phần mô tả giao diện trong HTML/CSS/template hoặc component, còn hành vi và quy tắc nghiệp vụ nằm trong các lớp phù hợp. JavaScript cập nhật state; renderer đồng bộ giao diện theo state đó.

CSS cũng có giới hạn. Nó có thể phản ánh trạng thái phần tử và điều kiện viewport, nhưng không nên dùng selector hoặc animation để thay thế logic nghiệp vụ cần xác thực và kiểm soát.

## 20. Quy trình xây dựng một trang theo hướng khai báo

Một quy trình thực tế:

1. Xác định nội dung và mục đích của từng khu vực.
2. Chọn phần tử HTML có semantics phù hợp.
3. Thiết kế cấu trúc dữ liệu mà template cần nhận.
4. Viết template cho trạng thái có dữ liệu, rỗng, lỗi và đang tải.
5. Định nghĩa CSS tokens và quy tắc layout.
6. Bổ sung responsive rules theo viewport hoặc container.
7. Xác định hành vi tương tác và state cần quản lý.
8. Bảo đảm dữ liệu được escape và URL được kiểm tra.
9. Kiểm thử semantics, keyboard, responsive và visual output.
10. Đo hiệu năng và kiểm tra trên các trình duyệt mục tiêu.

## 21. Kết luận

HTML mô tả cấu trúc và ngữ nghĩa nội dung; CSS mô tả quy tắc trình bày; template kết hợp dữ liệu với cấu trúc để tạo giao diện theo từng trường hợp. Trình duyệt phân tích HTML và CSS, xây dựng DOM/CSSOM, tính style, layout và paint. Template engine hoặc UI framework chịu trách nhiệm tạo markup hay cây giao diện từ dữ liệu và trạng thái.

Nhìn theo lập trình khai báo, người phát triển nêu cấu trúc, quy tắc và kết quả giao diện mong muốn; engine quyết định cách chuyển mô tả đó thành hình ảnh và tương tác. Để cách tiếp cận này đáng tin cậy, cần dùng HTML ngữ nghĩa, quản lý cascade rõ ràng, tách logic nghiệp vụ khỏi template, bảo vệ dữ liệu đầu ra, kiểm thử khả năng truy cập và đo hiệu năng. JavaScript vẫn cần cho hành vi và chuyển trạng thái, nhưng không phải tự quản lý từng thao tác DOM khi renderer có thể suy ra cập nhật từ mô tả giao diện.
