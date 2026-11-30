# Thiết kế tương tác cho bàn phím và các phương thức hỗ trợ

## 1. Vì sao phải thiết kế cho nhiều cách nhập liệu?

Trong tương tác người và máy (Human–Computer Interaction, HCI), giao diện tốt phải cho phép người dùng hoàn thành mục tiêu bằng các cách tương tác phù hợp với khả năng, thiết bị và hoàn cảnh của họ. Chuột và màn hình cảm ứng chỉ là hai phương thức. Nhiều người thao tác bằng bàn phím, trình đọc màn hình (screen reader), điều khiển bằng giọng nói, công tắc (switch), bàn phím ảo hoặc thiết bị theo dõi ánh mắt.

Ví dụ, trên nền tảng học tập, người dùng cần mở bài học, chuyển giữa các phần nội dung, làm câu hỏi trắc nghiệm, xem phản hồi và quay lại danh sách bài. Nếu thao tác “Nộp bài” chỉ chạy khi nhấp chuột, hoặc khi mở hộp thoại không thể thoát bằng bàn phím, luồng học bị gián đoạn. Vấn đề này cũng ảnh hưởng đến người bị chấn thương tạm thời, người dùng laptop không có chuột và người muốn thao tác nhanh bằng phím.

Thiết kế tương tác tiếp cận được còn là một bài toán khoa học máy tính: hệ thống nhận **sự kiện đầu vào**, duy trì **trạng thái**, chuyển **focus** giữa các phần tử và phát ra **phản hồi** nhất quán. HTML ngữ nghĩa, trình duyệt, hệ điều hành và API trợ năng cùng tham gia xử lý bài toán đó.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích sự khác nhau giữa thao tác bằng bàn phím, focus của trình duyệt và tương tác qua công nghệ hỗ trợ.
2. Chọn phần tử HTML và quy ước phím phù hợp cho các thao tác phổ biến.
3. Quản lý thứ tự focus, trạng thái thành phần và thông báo thay đổi khi giao diện cập nhật.
4. Thiết kế phương án thay thế khả dụng cho thao tác kéo thả, hover và cử chỉ phức tạp.
5. Kiểm thử một luồng chức năng thực tế mà không cần chuột.

## 2. Mô hình nền tảng: sự kiện, focus và ngữ nghĩa

### 2.1. Bàn phím gửi sự kiện; focus xác định nơi nhận

Khi người dùng bấm phím, hệ điều hành và trình duyệt diễn giải sự kiện rồi phân phối đến thành phần đang hoạt động. Trong trang web, **focus** là phần tử đang nhận tương tác từ bàn phím. Chẳng hạn, nếu focus đang ở ô nhập, phím chữ thường được nhập vào ô đó; nếu focus ở nút, **Enter** hoặc **Space** kích hoạt nút theo hành vi mặc định.

Ba khái niệm cần phân biệt:

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Focus bàn phím** | Phần tử nào đang nhận thao tác? | Nút “Kiểm tra đáp án” có viền focus |
| **Thứ tự focus** | Khi bấm **Tab**, người dùng đi đến đâu? | Liên kết bài học → ô chọn đáp án → nút nộp |
| **Tên, vai trò và trạng thái trợ năng** | Công nghệ hỗ trợ hiểu phần tử là gì và đang ở trạng thái nào? | “Lưu bài, nút”; “Đã chọn, tab, 2 trên 3” |

Khi giao diện cập nhật bằng JavaScript, nội dung nhìn thấy có thể thay đổi nhưng focus vẫn ở phần tử cũ. Người thiết kế phải quyết định: giữ focus tại chỗ, chuyển sang nội dung mới hay trả về phần tử đã mở giao diện. Quyết định này cần xuất phát từ tác vụ của người dùng.

### 2.2. Lớp ngữ nghĩa là giao diện giữa chương trình và công nghệ hỗ trợ

Một phần tử HTML ngữ nghĩa như <code>&lt;button&gt;</code>, <code>&lt;a href&gt;</code>, <code>&lt;input&gt;</code> hay <code>&lt;select&gt;</code> mang sẵn hành vi phím và thông tin về vai trò. Trình duyệt chuyển thông tin phù hợp sang **cây trợ năng** (accessibility tree) để trình đọc màn hình và công nghệ hỗ trợ có thể hiểu.

~~~mermaid
flowchart LR
    A["Người dùng và thiết bị nhập"] --> B["Hệ điều hành"]
    B --> C["Trình duyệt / ứng dụng"]
    C --> D["DOM, sự kiện và focus"]
    C --> E["Cây trợ năng"]
    E --> F["Trình đọc màn hình và công nghệ hỗ trợ"]
~~~

Sơ đồ là mô hình khái niệm: công nghệ hỗ trợ cũng có thể gửi lệnh điều khiển qua hệ điều hành hoặc API trợ năng. Vì vậy, **bắt được sự kiện phím chưa đồng nghĩa với tiếp cận được**. Một nút tự vẽ có thể phản hồi khi bấm Enter nhưng vẫn không có tên hoặc vai trò để công nghệ hỗ trợ nhận biết.

Một số trình đọc màn hình còn có chế độ duyệt nội dung bằng con trỏ ảo. Con trỏ đọc nội dung này không luôn trùng với focus bàn phím; không nên coi việc nhấn **Tab** là cách duy nhất để người dùng trình đọc màn hình khám phá trang.

## 3. Những nguyên tắc thiết kế cốt lõi

### 3.1. Mọi chức năng quan trọng phải vận hành được bằng bàn phím

Từng tác vụ cần có một chuỗi thao tác bàn phím khả thi: truy cập, kích hoạt, chỉnh sửa, xác nhận và hủy nếu thích hợp. Tránh đặt chức năng độc quyền trong thao tác hover, kéo thả hoặc vuốt. Những thao tác phụ thuộc quỹ đạo nhập liên tục, như vẽ tự do, có thể cần phương án thay thế đáp ứng cùng mục tiêu.

**Ví dụ:** Thay vì bắt người học kéo đáp án để sắp xếp thứ tự, cung cấp nút “Chuyển lên” và “Chuyển xuống” cho từng mục. Bàn phím, thiết bị công tắc và điều khiển giọng nói đều có thể kích hoạt các nút đó.

### 3.2. Không tạo bẫy bàn phím

Người dùng phải vào và rời thành phần bằng một thao tác có thể dự đoán. Nếu hộp thoại mở ra, focus nên vào nội dung thích hợp của hộp thoại; **Tab** và **Shift+Tab** hoạt động trong phạm vi hộp thoại đang mở; có cách đóng rõ ràng, thường bao gồm **Escape**, rồi focus quay về nơi hợp lý. Đừng bắt một chuỗi phím không được hướng dẫn để thoát.

### 3.3. Focus có thứ tự hợp lý và luôn được nhận biết

Thứ tự focus thường nên đi theo cấu trúc nội dung và luồng tác vụ. Nếu CSS thay đổi vị trí trực quan nhưng thứ tự DOM không thay đổi, người dùng có thể thấy focus “nhảy” qua lại khó hiểu. Cần kiểm tra thứ tự trên cả màn hình rộng và hẹp.

Không xóa viền focus mà không tạo phương án thay thế. Vùng focus phải nhìn rõ trên nền thực tế, kể cả khi giao diện có thanh tiêu đề cố định, menu nổi hoặc vùng cuộn. Đối với mục tiêu tiêu chuẩn, các yêu cầu liên quan trong WCAG 2.2 gồm **2.1.1 Keyboard**, **2.1.2 No Keyboard Trap**, **2.4.3 Focus Order**, **2.4.7 Focus Visible** và **2.4.11 Focus Not Obscured (Minimum)**.

### 3.4. Dùng đúng ngữ nghĩa trước khi viết mã xử lý phím

Ưu tiên:

- Liên kết <code>&lt;a href="..."&gt;</code> khi **đi đến một địa chỉ/tài nguyên**.
- Nút <code>&lt;button&gt;</code> khi **thực hiện hành động**.
- Ô nhập và <code>&lt;label&gt;</code> khi **thu thập dữ liệu**.
- <code>&lt;fieldset&gt;</code> và <code>&lt;legend&gt;</code> khi **nhóm các lựa chọn chung một câu hỏi**.
- Phần tử <code>&lt;dialog&gt;</code> khi cần **hộp thoại thực sự**, kết hợp điều khiển mở/đóng phù hợp.

Không dùng <code>&lt;div onclick="..."&gt;</code> để mô phỏng một nút nếu có thể dùng <code>&lt;button&gt;</code>. Nút HTML chuẩn đã có focus, kích hoạt bằng phím và vai trò trợ năng. Thêm <code>role="button"</code> vào <code>&lt;div&gt;</code> chỉ bổ sung một phần thông tin; lập trình viên vẫn phải tự xử lý focus, Enter, Space, trạng thái vô hiệu hóa và nhiều chi tiết khác.

### 3.5. Mọi thay đổi phải có phản hồi dễ nhận biết

Các thông báo như “Đã lưu”, “Đáp án đúng” hoặc “Có 2 lỗi cần sửa” phải có cách tiếp cận cho người không nhìn thấy màn hình. Với phản hồi không khẩn cấp, có thể cập nhật một vùng <code>role="status"</code>. Với lỗi form, cần liên kết lỗi với trường tương ứng; khi gửi form có nhiều lỗi, có thể chuyển focus đến phần tóm tắt lỗi và cung cấp liên kết đến từng trường.

Không tự động chuyển focus sau mọi cập nhật nhỏ. Việc chuyển đột ngột khiến người đang đọc hoặc nhập dữ liệu mất vị trí.

## 4. Quy ước bàn phím thường gặp

Không phải thành phần nào cũng cần người dùng bấm **Tab** qua tất cả mục con. Những thành phần tổng hợp (composite widgets) như nhóm tab, menu và lưới thường có **một điểm vào trong thứ tự Tab**, sau đó dùng các phím mũi tên để điều hướng bên trong.

| Thành phần | Cách nhập và điều khiển phổ biến | Điều cần lưu ý |
| --- | --- | --- |
| Liên kết | **Tab** đến liên kết, **Enter** để mở | Dùng <code>href</code> hợp lệ; không ép Space thành phím mở liên kết |
| Nút | **Tab** đến nút, **Enter/Space** kích hoạt | Nút HTML chuẩn đã thực hiện hành vi này |
| Checkbox | **Tab** đến ô, **Space** bật/tắt | Có nhãn mô tả rõ ràng |
| Nhóm radio | **Tab** vào nhóm; phím mũi tên thường di chuyển lựa chọn, **Space** chọn tùy ngữ cảnh | Dùng radio gốc và kiểm tra trình duyệt thực tế |
| Danh sách tab | **Tab** đến tab đang được chọn; **←/→** đổi tab; **Home/End** thường đến đầu/cuối | Cần đồng bộ focus, <code>aria-selected</code> và panel |
| Accordion | **Tab** đến tiêu đề dạng nút; **Enter/Space** mở/đóng | Nút phản ánh trạng thái qua <code>aria-expanded</code> |
| Hộp thoại modal | Focus đi vào khi mở; **Tab/Shift+Tab** di chuyển trong hộp thoại; thường dùng **Escape** để đóng | Có nút đóng dễ thấy và khôi phục focus |
| Trình đơn tùy chỉnh | Phím mũi tên di chuyển mục; **Enter/Space** chọn; **Escape** đóng | Chỉ dùng quy ước menu khi thực sự là menu tương tác |

Các phím có thể khác theo nền tảng hoặc mẫu giao diện. Hãy làm theo quy ước của phần tử chuẩn và mẫu thiết kế tương ứng trong **WAI-ARIA Authoring Practices**, thay vì tự đặt quy tắc bất ngờ.

### Focus và thuộc tính tabindex

| Giá trị | Ý nghĩa | Khi nào dùng |
| --- | --- | --- |
| Không khai báo | Trình duyệt quyết định theo phần tử | Lựa chọn mặc định cho link, button, input |
| <code>tabindex="0"</code> | Đưa phần tử vào thứ tự Tab tự nhiên | Một điểm vào cho thành phần tùy chỉnh nếu thật sự cần |
| <code>tabindex="-1"</code> | Cho phép focus bằng chương trình, nhưng không thêm điểm Tab | Tiêu đề sau chuyển trang, panel cần nhận focus hoặc các mục không đang hoạt động trong tablist |
| Số dương | Ưu tiên thứ tự Tab thủ công | Nên tránh vì dễ phá vỡ thứ tự đọc và khó bảo trì |

**Không chặn phím Tab bằng JavaScript** để mô phỏng điều hướng trang. Xử lý các phím mũi tên chỉ trong thành phần có quy ước bàn phím tương ứng, và chỉ dùng <code>preventDefault()</code> khi cần tránh hành vi mặc định gây xung đột.

## 5. Ví dụ 1: một câu hỏi trắc nghiệm có thể dùng không cần chuột

Giả sử bài học hỏi “Cấu trúc dữ liệu nào hoạt động theo nguyên tắc FIFO?”. Thiết kế phù hợp gồm một nhóm radio, nút kiểm tra và vùng phản hồi. HTML ngữ nghĩa cho phép trình duyệt lo phần lớn công việc bàn phím.

~~~html
<a class="skip-link" href="#main">Bỏ qua điều hướng</a>

<main id="main" tabindex="-1">
  <h1>Kiểm tra kiến thức</h1>
  <form id="quiz">
    <fieldset>
      <legend>Cấu trúc dữ liệu nào hoạt động theo nguyên tắc FIFO?</legend>
      <label>
        <input type="radio" name="answer" value="stack">
        Stack
      </label>
      <label>
        <input type="radio" name="answer" value="queue">
        Queue
      </label>
      <label>
        <input type="radio" name="answer" value="tree">
        Tree
      </label>
    </fieldset>

    <button type="submit">Kiểm tra đáp án</button>
    <p id="feedback" role="status"></p>
  </form>
</main>

<script>
  const form = document.querySelector("#quiz");
  const feedback = document.querySelector("#feedback");

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const selected = form.querySelector('input[name="answer"]:checked');

    if (!selected) {
      feedback.textContent = "Hãy chọn một đáp án trước khi kiểm tra.";
      return;
    }

    feedback.textContent = selected.value === "queue"
      ? "Chính xác. Queue lấy phần tử vào trước ra trước."
      : "Chưa đúng. Hãy nhớ nguyên tắc vào trước, ra trước.";
  });
</script>
~~~

Để hiện focus rõ ràng, có thể dùng CSS như sau:

~~~css
.skip-link {
  position: absolute;
  top: -5rem;
  left: 1rem;
  padding: 0.75rem;
  background: white;
  color: black;
  z-index: 100;
}

.skip-link:focus {
  top: 1rem;
}

:where(a, button, input, select, textarea):focus-visible {
  outline: 3px solid #1259c3;
  outline-offset: 3px;
}

html {
  scroll-padding-top: 5rem; /* Tránh header cố định che nội dung focus */
}
~~~

Trong ví dụ, **Tab** giúp tìm nhóm lựa chọn và nút, phím mũi tên hỗ trợ đổi lựa chọn trong nhóm radio theo hành vi trình duyệt, và nút nộp hoạt động bằng Enter/Space. Vùng <code>role="status"</code> cung cấp phản hồi cho nhiều trình đọc màn hình khi nội dung đổi. Màu viền và kích thước hiển thị cần được kiểm tra với giao diện thực tế; đoạn CSS chỉ là mẫu khởi đầu.

**Điểm quan trọng:** Thao tác đúng vẫn cần tên có nghĩa. Nếu viết “Nhấn vào đây” thay cho “Kiểm tra đáp án”, người dùng duyệt danh sách nút bằng trình đọc màn hình sẽ khó hiểu tác dụng.

## 6. Ví dụ 2: thiết kế nhóm tab bằng mô hình trạng thái

Nhóm tab là ví dụ rõ về mối liên hệ giữa **cấu trúc dữ liệu**, **máy trạng thái** và HCI. Tại một thời điểm, có đúng một tab được chọn; tab đó thường là điểm nhận **Tab** từ bên ngoài nhóm. Khi người dùng bấm mũi tên, ứng dụng cập nhật ba giá trị gắn liền với nhau:

1. Tab nào đang được chọn (<code>aria-selected</code>).
2. Tab nào nằm trong thứ tự Tab (<code>tabIndex</code>).
3. Panel nội dung nào hiển thị (<code>hidden</code>).

Đây là một mẫu **roving tabindex**. Ví dụ dưới đây dùng **kích hoạt tự động**: chuyển focus bằng mũi tên đồng thời chuyển panel. Chỉ nên dùng khi nội dung panel đã sẵn có và xuất hiện ngay; nếu mỗi lần đổi tab phải tải dữ liệu lâu, hãy cân nhắc chế độ kích hoạt thủ công bằng Enter/Space.

~~~html
<div id="lesson-tabs" role="tablist" aria-label="Nội dung bài học">
  <button id="tab-theory" type="button" role="tab"
          aria-selected="true" aria-controls="panel-theory" tabindex="0">
    Lý thuyết
  </button>
  <button id="tab-example" type="button" role="tab"
          aria-selected="false" aria-controls="panel-example" tabindex="-1">
    Ví dụ
  </button>
  <button id="tab-practice" type="button" role="tab"
          aria-selected="false" aria-controls="panel-practice" tabindex="-1">
    Luyện tập
  </button>
</div>

<section id="panel-theory" role="tabpanel"
         aria-labelledby="tab-theory" tabindex="0">
  <h2>Lý thuyết</h2>
  <p>Focus xác định vị trí nhận thao tác bàn phím.</p>
</section>
<section id="panel-example" role="tabpanel"
         aria-labelledby="tab-example" tabindex="0" hidden>
  <h2>Ví dụ</h2>
  <p>Tab di chuyển giữa các điểm vào trên trang.</p>
</section>
<section id="panel-practice" role="tabpanel"
         aria-labelledby="tab-practice" tabindex="0" hidden>
  <h2>Luyện tập</h2>
  <p>Hãy thử thao tác mà không dùng chuột.</p>
</section>

<script>
  const tabList = document.querySelector("#lesson-tabs");
  const tabs = [...tabList.querySelectorAll('[role="tab"]')];

  function activateTab(index) {
    tabs.forEach((tab, i) => {
      const selected = i === index;
      tab.setAttribute("aria-selected", String(selected));
      tab.tabIndex = selected ? 0 : -1;

      const panel = document.getElementById(
        tab.getAttribute("aria-controls")
      );
      panel.hidden = !selected;
    });
    tabs[index].focus();
  }

  tabList.addEventListener("keydown", (event) => {
    const current = tabs.indexOf(document.activeElement);
    if (current < 0) return;

    let next;
    if (event.key === "ArrowRight") {
      next = (current + 1) % tabs.length;
    } else if (event.key === "ArrowLeft") {
      next = (current - 1 + tabs.length) % tabs.length;
    } else if (event.key === "Home") {
      next = 0;
    } else if (event.key === "End") {
      next = tabs.length - 1;
    } else {
      return;
    }

    event.preventDefault();
    activateTab(next);
  });

  tabs.forEach((tab, i) => {
    tab.addEventListener("click", () => activateTab(i));
  });
</script>
~~~

Mẫu này giả định một nhóm tab nằm ngang. Với tab dọc, cần khai báo hướng thích hợp và điều khiển bằng **ArrowUp/ArrowDown**. Trong ứng dụng thực, nên đóng gói thành component, quản lý thay đổi danh sách tab và kiểm tra với trình đọc màn hình. Không nên áp dụng <code>role="tab"</code> cho mọi nhóm liên kết điều hướng; khi mục đích là chuyển sang trang khác, liên kết bình thường thường phù hợp hơn.

### 6.1. Nhìn dưới góc độ thuật toán

Giả sử có <code>n</code> tab với chỉ số chọn <code>i</code>. Khi bấm phải, chỉ số mới được tính bằng <code>(i + 1) mod n</code>; khi bấm trái, bằng <code>(i - 1 + n) mod n</code>. Ta thu được chuyển trạng thái tuần hoàn, không vượt giới hạn mảng.

Ví dụ minh họa đang cập nhật toàn bộ <code>n</code> tab/panel mỗi lần chuyển, nên chi phí là **O(n)**. Với nhóm tab nhỏ, giải pháp đơn giản và dễ kiểm tra. Khi xây dựng bảng dữ liệu hoặc lưới rất lớn, cần cân nhắc quản lý focus và cập nhật cục bộ để tránh xử lý thừa. Dù tối ưu thế nào, các bất biến vẫn phải được giữ:

- Đúng một tab có <code>aria-selected="true"</code>.
- Đúng một tab của nhóm có <code>tabIndex=0</code>.
- Nội dung đang mở khớp với tab được chọn.
- Focus vẫn đi theo quy ước bàn phím.

## 7. Phương thức hỗ trợ và những điều mỗi phương thức cần

| Phương thức | Cách người dùng tương tác | Yêu cầu quan trọng khi thiết kế |
| --- | --- | --- |
| **Trình đọc màn hình** | Nghe tên, vai trò, trạng thái; dùng lệnh duyệt và kích hoạt | Heading, nhãn, quan hệ form, thứ tự đọc và thông báo trạng thái phải có ngữ nghĩa |
| **Bàn phím hoặc bàn phím ảo** | Tab, phím mũi tên, Enter, Space và phím tắt | Focus rõ; không cần chuột; không chặn nhập liệu |
| **Điều khiển bằng công tắc** | Quét tuần tự rồi kích hoạt phần tử đang chọn | Số điểm dừng hợp lý, nhãn rõ, thao tác không đòi nhiều phím đồng thời |
| **Điều khiển bằng giọng nói** | Phát âm tên lệnh hoặc tên điều khiển | Tên truy cập (accessible name) nên chứa văn bản hiển thị trên nút |
| **Theo dõi ánh mắt / thiết bị trỏ thay thế** | Chọn mục tiêu bằng trỏ hoặc thời gian giữ | Vùng bấm đủ lớn, khoảng cách hợp lý, tránh phụ thuộc thao tác chính xác |
| **Phóng đại màn hình** | Xem một phần nhỏ của trang ở tỷ lệ lớn | Focus không bị che, nội dung không mất, tránh cần cuộn đồng thời theo hai chiều |

Các phương thức này không hoạt động giống hệt nhau. Ví dụ, phần mềm điều khiển giọng nói có thể nhận diện nút theo chữ “Nộp bài” đang hiển thị; nếu nhãn truy cập lại là “Xác nhận 7”, người dùng có thể khó gọi đúng nút. Mẫu giao diện tốt bắt đầu từ cấu trúc và tên rõ ràng thay vì tạo phím tắt riêng cho từng công nghệ hỗ trợ.

### 7.1. Phím tắt: hữu ích nhưng dễ xung đột

Phím tắt có thể giúp người học chuyển nhanh sang tìm kiếm hoặc phần câu hỏi. Tuy nhiên, phím tắt một ký tự như “S” có thể xung đột với lệnh của trình đọc màn hình, việc gõ vào ô nhập hoặc chức năng trình duyệt. Nếu cung cấp phím tắt ký tự đơn, phải có cơ chế phù hợp để tắt, đổi tổ hợp hoặc chỉ kích hoạt khi một thành phần liên quan đang có focus theo yêu cầu WCAG 2.1.4.

Không bắt sự kiện toàn trang rồi gọi <code>preventDefault()</code> cho tất cả phím. Khi có trình soạn thảo hoặc bộ gõ tiếng Việt, cần tránh kích hoạt lệnh trong quá trình nhập và xử lý tổ hợp ký tự (IME). Thuộc tính <code>aria-keyshortcuts</code> có thể mô tả phím tắt cho công nghệ hỗ trợ nhưng **không tự cài đặt hành vi phím**.

### 7.2. Thao tác thay thế cho kéo thả và cử chỉ

Giả sử một bài tập yêu cầu sắp xếp các bước của thuật toán tìm kiếm. Ngoài kéo thả, hãy cung cấp các hành động:

1. Chọn một bước bằng **Tab** hoặc bằng lệnh chọn của công nghệ hỗ trợ.
2. Kích hoạt “Chuyển bước này lên” hoặc “Chuyển bước này xuống”.
3. Sau thao tác, giữ focus ở điều khiển hợp lý và thông báo “Đã chuyển bước 3 lên vị trí 2”.
4. Cập nhật thứ tự nhìn thấy lẫn thứ tự DOM hoặc cấu trúc trợ năng một cách nhất quán.

Để tránh người dùng nghe quá nhiều thông báo, chỉ phát thông báo ngắn cho thay đổi có ý nghĩa. Phản hồi có thể đặt trong vùng <code>role="status"</code>; không cần chuyển focus đến thông báo sau mỗi lần đổi vị trí.

## 8. Quản lý focus trong luồng tác vụ thực tế

### 8.1. Mở và đóng hộp thoại

Khi học viên bấm “Xem hướng dẫn”, hộp thoại hiện ra với các lựa chọn. Khi mở, focus phải đến nội dung hoặc điều khiển phù hợp; khi đóng, focus nên quay lại nút đã mở nếu nút còn tồn tại. Với ứng dụng web hiện đại, có thể dùng phần tử <code>&lt;dialog&gt;</code> và phương thức <code>showModal()</code> để dùng cơ chế modal của trình duyệt.

~~~html
<button id="open-guide" type="button">Xem hướng dẫn</button>
<dialog id="guide" aria-labelledby="guide-title">
  <h2 id="guide-title">Hướng dẫn làm bài</h2>
  <p>Dùng Tab để đến lựa chọn, sau đó chọn đáp án phù hợp.</p>
  <form method="dialog">
    <button type="submit">Đóng hướng dẫn</button>
  </form>
</dialog>

<script>
  const opener = document.querySelector("#open-guide");
  const guide = document.querySelector("#guide");

  opener.addEventListener("click", () => guide.showModal());
  guide.addEventListener("close", () => {
    if (opener.isConnected) opener.focus();
  });
</script>
~~~

Khi triển khai thật, kiểm tra focus ban đầu, hành vi **Escape**, các thành phần phía sau modal và trường hợp nút mở bị xóa do thay đổi giao diện. Hộp thoại yêu cầu hành động nghiêm trọng không nên đóng bất ngờ nếu làm mất dữ liệu; lựa chọn đóng/hủy vẫn phải rõ ràng.

### 8.2. Sau chuyển trang hoặc cập nhật động

Trong ứng dụng một trang (SPA), nút “Bài tiếp theo” có thể thay nội dung chính mà không tải lại trang. Nếu focus cứ ở nút cũ hoặc rơi vào phần tử đã bị xóa, người dùng bàn phím sẽ không biết họ đang ở đâu. Một chiến lược hợp lý là cập nhật tiêu đề trang và chuyển focus có chủ đích đến tiêu đề chính (có <code>tabindex="-1"</code>), sau khi nội dung mới đã hiện.

Ngược lại, khi người dùng chỉ chọn đáp án hoặc mở rộng một đoạn giải thích, thường nên **giữ focus** ở điều khiển đã kích hoạt. Quy tắc tổng quát là: chuyển focus khi **ngữ cảnh tác vụ thay đổi**, và giữ focus khi chỉ có **phản hồi cục bộ**.

### 8.3. Lỗi form và thông báo

Nếu nhiều trường không hợp lệ, hãy trình bày tóm tắt lỗi ở đầu form, cho phép đến từng trường sai và liên kết thông báo với trường bằng <code>aria-describedby</code> hoặc cơ chế nhãn thích hợp. Không dựa duy nhất vào màu đỏ; người dùng cần biết lỗi nằm ở đâu, lỗi gì và cách sửa. Khi bắt buộc nhập liệu, thông báo phải giúp người học hoàn tất việc nhập chứ không chỉ ghi “Dữ liệu sai”.

## 9. Các lỗi triển khai thường gặp và cách sửa

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ xử lý <code>click</code> trên một thẻ <code>&lt;div&gt;</code> | Không thể truy cập hoặc kích hoạt nhất quán bằng bàn phím | Thay bằng <code>&lt;button&gt;</code> |
| Dùng <code>outline: none</code> mà không có dấu focus khác | Người dùng không biết focus ở đâu | Dùng <code>:focus-visible</code> với viền đủ rõ |
| Gán <code>tabindex</code> dương cho nhiều phần tử | Tab đi sai thứ tự nội dung | Sắp DOM theo luồng hợp lý; dùng thứ tự Tab tự nhiên |
| Dùng <code>role="button"</code> như giải pháp duy nhất | Có vai trò nhưng thiếu hành vi kích hoạt mặc định | Dùng phần tử gốc hoặc triển khai đầy đủ hành vi phím |
| Khi đóng modal, focus rơi về đầu trang | Người dùng mất chỗ đang làm | Khôi phục focus đến nút mở hoặc vị trí thay thế hợp lý |
| Nội dung chỉ xuất hiện khi hover | Người dùng bàn phím và cảm ứng khó tiếp cận | Hỗ trợ focus/nhấp, hiển thị được thông tin cốt lõi mà không cần hover |
| Chỉ hiển thị thông báo trực quan sau khi nộp | Trình đọc màn hình có thể không biết kết quả | Dùng thông báo ngữ nghĩa, phù hợp mức độ ưu tiên |
| Dùng phím tắt toàn cục một ký tự | Cản nhập liệu hoặc xung đột với công nghệ hỗ trợ | Cho tắt/đổi tổ hợp hoặc giới hạn vào vùng focus thích hợp |

## 10. Quy trình kiểm thử có thể lặp lại

Kiểm thử bằng chuột không chứng minh được khả năng dùng bàn phím. Hãy kiểm tra theo **luồng người dùng hoàn chỉnh**, không chỉ từng nút riêng lẻ.

### 10.1. Kịch bản kiểm thử: học một bài và nộp câu hỏi

1. Tải trang, cất chuột và chỉ dùng bàn phím. Bấm **Tab** để tìm “Bỏ qua điều hướng”, liên kết bài học và phần nội dung chính; quan sát dấu focus.
2. Bấm **Shift+Tab** để xác nhận có thể quay lui; kiểm tra không có điểm focus bị ẩn dưới header hoặc modal khác.
3. Mở từng tab nội dung bằng **Enter/Space** hoặc phím mũi tên theo thiết kế; xác nhận panel đang hiển thị khớp với tab được công bố là đã chọn.
4. Chọn đáp án bằng nhóm radio; nộp bằng **Enter/Space**. Xác nhận phản hồi có nội dung rõ ràng và focus không tự chuyển bất ngờ.
5. Mở hộp thoại hướng dẫn, duyệt các phần tử trong hộp thoại, đóng bằng nút hoặc **Escape** nếu được hỗ trợ; xác nhận focus quay lại vị trí hợp lý.
6. Thử thu phóng trang, độ rộng màn hình nhỏ và các phần tử nằm gần cuối vùng cuộn; focus vẫn nhìn thấy và nội dung không bị cắt khó sử dụng.

Sau đó chạy lại luồng bằng **trình đọc màn hình** kết hợp bàn phím. Kiểm tra trình đọc có thông báo đúng tên nút, nhãn câu hỏi, trạng thái radio/tab, tiêu đề và phản hồi hay không. Có thể thử với NVDA/JAWS trên Windows hoặc VoiceOver trên macOS/iOS tùy thiết bị; kết quả giữa trình duyệt và công nghệ hỗ trợ cần được ghi rõ.

### 10.2. Ma trận kiểm thử tối thiểu

| Nhóm kiểm thử | Điều kiện đạt |
| --- | --- |
| Truy cập chức năng | Mọi thao tác thiết yếu đạt được và kích hoạt bằng bàn phím |
| Thứ tự điều hướng | Focus theo luồng có nghĩa, thuận chiều và ngược chiều |
| Hiển thị focus | Dấu focus dễ nhận thấy, không bị che khuất |
| Thành phần phức hợp | Phím mũi tên, Enter, Space, Home/End, Escape phù hợp với kiểu thành phần |
| Tên/vai trò/trạng thái | Công nghệ hỗ trợ công bố đúng thông tin cần thiết |
| Thay đổi động | Thông báo được nhận biết, focus được giữ hoặc chuyển có chủ đích |
| Phương án thay thế | Có cách hoàn thành thao tác kéo thả, hover hoặc cử chỉ mà không cần phương thức đó |
| Tính nhất quán | Hành vi vẫn hiểu được khi thay đổi kích thước màn hình và phương thức nhập |

Các công cụ tự động có thể phát hiện thiếu nhãn, lỗi cấu trúc hoặc một số lỗi thuộc tính ARIA, nhưng không thể tự xác nhận toàn bộ thứ tự focus, quy ước phím, cảm giác điều hướng hay chất lượng phản hồi. Vì vậy, kiểm thử thủ công là bắt buộc để đánh giá trải nghiệm.

## 11. Bài tập vận dụng

**Tình huống:** Một trang học tập có ba khu vực “Lý thuyết”, “Ví dụ”, “Luyện tập”; một câu hỏi trắc nghiệm; hộp thoại gợi ý; và bài tập sắp xếp các bước thuật toán bằng kéo thả.

Hãy thiết kế:

1. **Sơ đồ focus:** Liệt kê các điểm dừng bằng Tab theo thứ tự từ đầu đến cuối, và quy tắc phím mũi tên bên trong nhóm tab.
2. **Bảng trạng thái:** Với mỗi thành phần, ghi trạng thái có thể có (ví dụ: tab đã chọn/chưa chọn, modal mở/đóng), sự kiện làm chuyển trạng thái và phản hồi cho người dùng.
3. **Phương án thay thế kéo thả:** Cung cấp nút điều chỉnh thứ tự và thông báo kết quả khi chuyển một bước.
4. **Kịch bản kiểm thử:** Nêu cách hoàn thành bài mà không dùng chuột; chỉ rõ sau mỗi lần mở/đóng modal hoặc thay trang, focus nên đặt ở đâu.

**Tiêu chí tự đánh giá:** Luồng nhiệm vụ hoàn thành được bằng bàn phím; không có bẫy; người dùng luôn biết focus ở đâu; tên, vai trò và trạng thái có ngữ nghĩa; công nghệ hỗ trợ nhận được thông tin cần thiết mà không bị gián đoạn.

## 12. Ghi nhớ và tài liệu tham khảo

Thiết kế tương tác cho bàn phím và công nghệ hỗ trợ bắt đầu từ **mục tiêu của người dùng**, sau đó chọn **phần tử ngữ nghĩa**, xác định **quy tắc focus và trạng thái**, rồi kiểm thử trên **luồng tác vụ**. Các khái niệm sự kiện, máy trạng thái, cấu trúc DOM và độ phức tạp thuật toán giúp giải thích vì sao một thành phần vận hành đúng; còn quan sát thực tế với người dùng và công nghệ hỗ trợ giúp xác nhận nó dễ sử dụng.

Tham khảo chuẩn và các mẫu thiết kế:

- [W3C – Web Content Accessibility Guidelines (WCAG) 2.2](https://www.w3.org/TR/WCAG22/): các tiêu chí về bàn phím, thứ tự focus, hiển thị focus, tên/vai trò/trạng thái.
- [W3C – WAI-ARIA Authoring Practices Guide](https://www.w3.org/WAI/ARIA/apg/): mẫu tương tác bàn phím và ARIA cho tab, accordion, dialog, menu, grid và các thành phần khác.
- [W3C – WAI Tutorials](https://www.w3.org/WAI/tutorials/): hướng dẫn áp dụng ngữ nghĩa, nhãn form, cấu trúc trang và những mẫu giao diện phổ biến.
