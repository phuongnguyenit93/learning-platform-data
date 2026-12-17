# Kiểm tra thao tác bằng bàn phím và công nghệ hỗ trợ

> **Trọng tâm bài học:** Kiểm tra một tác vụ bằng đường đi bàn phím và công nghệ hỗ trợ, rồi ghi lại đầu vào, trạng thái, thao tác cùng kết quả quan sát trên môi trường cụ thể. **Nguyên tắc cốt lõi:** Chỉ kết luận trong phạm vi bằng chứng đã thu được; một lần quét, một mock DOM hoặc một dấu vết focus không thay thế việc vận hành trình duyệt và AT thật.

## Mục tiêu học tập

Sau khi học, bạn có thể:

- Tách kiểm tra mã, kiểm tra bàn phím thật và kiểm tra với công nghệ hỗ trợ.
- Chọn các luồng chính cùng trạng thái lỗi, thành công, mở/đóng cần quan sát.
- Ghi nhận thứ tự focus, tên/vai trò/trạng thái và thông báo động mà không đòi mọi trình đọc màn hình nói cùng một câu.
- Viết báo cáo tái hiện được với môi trường, thao tác, kết quả thực tế và ảnh hưởng đến tác vụ.
- Đưa phần phù hợp vào kiểm thử hồi quy mà không biến kết quả tự động thành lời tuyên bố tuân thủ WCAG.

## 1. Bối cảnh và kiến thức chuẩn bị

Một màn hình JavaScript có thể trông đúng nhưng vẫn khiến người học không hoàn thành được việc đang làm: nút không nhận bàn phím, lỗi không có đường quay lại trường nhập, hoặc kết quả mới xuất hiện mà người dùng trình đọc màn hình không biết. Bài này hướng dẫn kiểm tra theo **hành trình có đầu vào, thao tác, kết quả và bằng chứng**, thay vì chỉ xác nhận rằng trang “có ARIA”.

Phạm vi là một trang ứng dụng JavaScript trong trình duyệt. Ví dụ dùng dữ liệu hư cấu, chạy ngoại tuyến, không gọi API, không gửi biểu mẫu lên máy chủ và không lưu thông tin. Các bảng bên dưới là **kịch bản và kỳ vọng để thực hiện kiểm thử**, không phải báo cáo rằng mọi tổ hợp trình duyệt/công nghệ hỗ trợ đã được chạy.

Bạn cần biết HTML biểu mẫu, sự kiện submit/input/click, thuộc tính hidden, aria-describedby và focus(). Không cần viết một trình giả lập bàn phím hoặc tự xây focus trap để làm bài này.

## 2. Đừng gộp mọi bằng chứng thành một chữ “PASS”

Có ít nhất năm câu hỏi khác nhau:

| Lớp kiểm tra | Câu hỏi cụ thể | Bằng chứng phù hợp | Điều chưa chứng minh |
| --- | --- | --- | --- |
| Đọc mã và kiểm tra tĩnh | Label có trỏ đúng ID không? Có trùng ID không? | Mã nguồn, kết quả kiểm tra cấu trúc | Người dùng thực sự nghe hoặc thao tác được |
| Kiểm tra logic JavaScript | Submit lỗi có tạo đúng thông báo không? | Kiểm thử hàm, mô phỏng DOM có kiểm soát | Tab, native dialog hay hàng đợi lời nói hoạt động đúng |
| Trình duyệt thật, bàn phím | Có đi đến và kích hoạt đủ chức năng không? | Chuỗi phím, vị trí focus, quan sát màn hình | Nội dung được trình đọc màn hình diễn đạt đầy đủ |
| Trình duyệt thật, công nghệ hỗ trợ | Người dùng tìm, hiểu và vận hành được không? | Hành trình cùng tổ hợp OS/trình duyệt/AT và kết quả quan sát | Mọi tổ hợp khác đều giống vậy |
| Đánh giá tuân thủ | Phạm vi xác định có đáp ứng các yêu cầu áp dụng không? | Quy trình đánh giá, mẫu đại diện, các tiêu chí và báo cáo | Không thể suy từ một demo hay một lượt quét |

AT là viết tắt của assistive technology, tức công nghệ hỗ trợ. Trình đọc màn hình là một loại AT; không phải toàn bộ phạm vi. Tùy sản phẩm, còn cần xem xét phóng đại màn hình, điều khiển bằng giọng nói hoặc thiết bị nhập thay thế.

Một công cụ tìm thấy label thiếu là bằng chứng hữu ích. Một công cụ không tìm thấy lỗi không có nghĩa trang không có rào cản. WAI nêu rõ giới hạn của công cụ đánh giá và nhu cầu kiểm tra thủ công. [Selecting Web Accessibility Evaluation Tools](https://www.w3.org/WAI/test-evaluate/tools/selecting/).

**Quy ước cho bài này:** viết “PASS — K03 trên môi trường E1” thay vì “Accessibility PASS”. Nếu chưa có AT hoặc không vận hành được môi trường, ghi NOT_RUN/BLOCKED và lý do; không điền PASS theo suy đoán từ DOM.

```mermaid
flowchart TD
  A["Chọn tác vụ và trạng thái biên"] --> B["Ghi môi trường, bản nội dung và kỳ vọng"]
  B --> C["Kiểm tra cấu trúc và logic ứng dụng"]
  C --> D{"Có trình duyệt và đường thao tác bàn phím?"}
  D -->|"Chưa"| E["Ghi NOT_RUN hoặc BLOCKED cho lượt bàn phím"]
  D -->|"Có"| F["Chạy bàn phím thuần và ghi quan sát"]
  F --> G{"Có tổ hợp AT cần kiểm tra?"}
  G -->|"Chưa"| H["Ghi riêng phần AT còn thiếu"]
  G -->|"Có"| I["Chạy hành trình đọc và vận hành với AT"]
  I --> J["Đối chiếu kỳ vọng và tác động thực tế"]
  J --> K{"Có rào cản cần sửa?"}
  K -->|"Có"| L["Báo lỗi tái hiện được, sửa rồi hồi quy"]
  L --> F
  K -->|"Không trong lượt đã chạy"| M["Báo phạm vi xác nhận và phần chưa chạy"]
  E --> M
  H --> M
```

Sơ đồ là quy trình chọn và ghi bằng chứng, không phải thang điểm mà cứ đi hết là sản phẩm tự đạt WCAG. Khi không có AT, vẫn giữ kết quả của lớp đã chạy và đánh dấu rõ lớp còn thiếu.

## 3. Xác định việc người dùng cần hoàn thành

Đừng bắt đầu bằng danh sách thuộc tính. Bắt đầu bằng các việc:

1. Đi đến nội dung chính, hiểu mục đích màn hình.
2. Mở hướng dẫn mà không mất vị trí đang làm.
3. Gửi dữ liệu chưa đủ, biết sai ở đâu và sửa được.
4. Tạo kết quả hợp lệ, biết kết quả đã có mà không bị đưa đi bất ngờ.
5. Mở hộp thoại giải thích, đóng nó và quay lại tác vụ.

Đây là phạm vi thực hành, không phải danh mục đầy đủ của một nền tảng học tập. Khi áp dụng vào sản phẩm có Fetch, lưu cục bộ hay định tuyến, bổ sung luồng chờ, lỗi kết nối, quay lại màn hình và dữ liệu đã lưu. Không đánh dấu những luồng đó đã được kiểm thử chỉ vì bản demo ngoại tuyến chạy tốt.

### 3.1. Lập ma trận môi trường có chủ đích

Mỗi môi trường là một bản ghi riêng:

| Trường | Cần ghi |
| --- | --- |
| Mã môi trường | E1, E2 hoặc mã của nhóm |
| Hệ điều hành | Tên và phiên bản thực tế |
| Trình duyệt | Tên, phiên bản và chế độ chạy |
| Công nghệ hỗ trợ | Tên, phiên bản; “không dùng” cho lượt bàn phím thuần |
| Thiết lập liên quan | Ngôn ngữ/giọng, mức đọc chi tiết, chế độ đọc/nhập, điều hướng bàn phím |
| Nội dung | Bản build hoặc mã thay đổi, trang, trạng thái ban đầu |
| Người kiểm tra và thời điểm | Thông tin đủ để hỏi lại và tái hiện |

Ví dụ lựa chọn **để lập kế hoạch**, không phải chứng nhận tương thích: Windows với NVDA và một trình duyệt thuộc phạm vi hỗ trợ; macOS với VoiceOver/Safari nếu đó là nhóm người dùng cần phục vụ. Không mặc định hai ví dụ này bao phủ mọi đối tượng.

Chọn tổ hợp dựa trên phạm vi hỗ trợ, người dùng và rủi ro. APG khuyến nghị kiểm tra các kết hợp trình duyệt/AT liên quan đến đối tượng mục tiêu; code mẫu không thay thế bước đó. [APG — Read Me First](https://www.w3.org/WAI/ARIA/apg/practices/read-me-first/).

### 3.2. Chọn trạng thái, không chỉ chọn trang

Cùng một URL có thể có các đường đi rất khác:

- Chưa nhập gì và chưa có lỗi.
- Đã gửi thiếu hai trường.
- Đã sửa một trường, trường còn lại vẫn lỗi.
- Đã tạo bản xem trước.
- Sửa dữ liệu sau khi có bản xem trước.
- Hộp thoại đang mở và sau khi đóng.

Mỗi trạng thái có thể thay đổi phần tử nào xuất hiện, thứ tự Tab và thông tin AT nhận được. Chỉ chụp trạng thái ban đầu sẽ bỏ sót phần lớn logic tương tác.

## 4. Chạy một lượt bàn phím thuần trước

Lượt này không dùng chuột để cứu đường đi trong trang. Có thể dùng màn hình để quan sát viền focus. Ghi rõ thiết lập hệ điều hành/trình duyệt có ảnh hưởng đến những loại phần tử nhận Tab.

### 4.1. Đi tới, kích hoạt, quay lại

Với từng tác vụ:

- Dùng Tab để đi tiếp và Shift+Tab để đi ngược giữa các điểm dừng.
- Kích hoạt liên kết bằng phím tương ứng của nền tảng; thường là Enter.
- Kiểm tra nút HTML bằng Enter và Space trong ngữ cảnh thích hợp.
- Với select, radio hoặc widget phức hợp, dùng quy ước của chính loại điều khiển thay vì bắt mọi lựa chọn thành một điểm Tab.
- Kiểm tra cả đường thoát, không chỉ đường mở.
- Dừng ở mỗi lần focus đổi do JavaScript: điều gì yêu cầu đổi, đích là gì, người dùng đi tiếp được không?

Bàn phím phải làm được chức năng chứ không chỉ “đến được một vùng”. Việc yêu cầu di con trỏ chuột bằng phím không tự trở thành tương đương bàn phím của chức năng. Đọc phạm vi và ngoại lệ đúng trong [Understanding 2.1.1 — Keyboard](https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html).

### 4.2. Thứ tự có nghĩa quan trọng hơn một dãy chỉ số đẹp

Khi focus đi từ tên sang thời lượng rồi đến tạo bản xem trước, người dùng hiểu được luồng nhập. Nếu CSS đặt nút ở một chỗ còn DOM đưa focus sang một vùng không liên quan, hãy ghi lại tác động cụ thể.

Không yêu cầu một thứ tự duy nhất cho mọi bố cục. Câu hỏi là thứ tự đó có giữ nghĩa và khả năng vận hành hay không. Đừng dùng tabindex dương để “vá” một bố cục chưa được thiết kế lại. [Understanding 2.4.3 — Focus Order](https://www.w3.org/WAI/WCAG22/Understanding/focus-order.html).

### 4.3. Nhìn thấy điểm đang thao tác

Quan sát viền focus ở cả nút, liên kết, trường nhập và đích focus lập trình. Thử khi trang cuộn và ở kích thước cửa sổ thực tế cần hỗ trợ.

Hai kiểm tra liên quan nhưng không giống nhau:

- **Focus Visible:** có nhận ra phần tử đang có focus không?
- **Focus Not Obscured (Minimum):** phần tử nhận focus có bị nội dung do trang tạo che hoàn toàn không?

Đừng ghi rằng tiêu chí AA thứ hai yêu cầu tuyệt đối không che một pixel nào. Mục tiêu thiết kế nên thoáng và rõ hơn mức tối thiểu, nhưng báo cáo cần phân biệt yêu cầu chuẩn với mong muốn của nhóm. [Focus Visible](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html), [Focus Not Obscured (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html).

### 4.4. Modal không đồng nghĩa với bẫy không có lối ra

Trong modal, nội dung nền không phải nơi tiếp tục tương tác khi modal còn mở. Hãy thử đường đóng bằng bàn phím và vị trí quay lại. Nếu chỉ dùng chuột mới thoát được thì đó là rào cản, không phải tính chất bắt buộc của modal.

Tiêu chí No Keyboard Trap cho phép giới hạn focus có đường thoát bằng giao diện bàn phím phù hợp. Nếu cách thoát không theo quy ước thông thường thì cần chỉ dẫn. [Understanding 2.1.2 — No Keyboard Trap](https://www.w3.org/WAI/WCAG22/Understanding/no-keyboard-trap.html).

Không tự bắt Tab toàn trang chỉ để làm bài kiểm tra “đạt”. Chỉnh cách xây thành phần, sau đó chạy lại hành trình.

## 5. Dùng trình đọc màn hình: kiểm tra cả đọc và thao tác

### 5.1. Phân biệt nơi đang đọc và DOM focus

Tab chủ yếu đi qua phần tử tương tác. Một người dùng trình đọc màn hình còn cần đọc tiêu đề, hướng dẫn, đoạn văn và kết quả không nằm trong thứ tự Tab.

NVDA có browse mode và focus mode. VoiceOver có các cách điều hướng bằng con trỏ VoiceOver, rotor và Quick Nav. Vì vậy một phím mũi tên có thể đang điều khiển việc đọc chứ chưa chắc được chuyển đến JavaScript của trang. Ghi chế độ trước khi kết luận widget “không nhận phím”. Xem [NVDA User Guide](https://api.nvaccess.org/documentation/userGuide.html) và [VoiceOver Quick Nav](https://support.apple.com/guide/voiceover/quick-nav-vo27943/mac).

Không thêm role application cho cả trang để ép công cụ vào chế độ thuận tiện với người viết. Bài tập là kiểm tra trải nghiệm người dùng, không buộc người dùng vận hành theo một đường duy nhất.

### 5.2. Kiểm tra thông tin có nghĩa, không học thuộc câu đọc

Với một trường nhập, cần biết người dùng có nhận ra:

- Đây là điều khiển gì.
- Nó có tên nào và tên đó có khớp tác vụ nhìn thấy không.
- Giá trị hiện tại là gì.
- Có bắt buộc hay đang lỗi không.
- Hướng dẫn/lỗi liên quan có tìm và hiểu được không.

Thứ tự từ, cách dịch vai trò và mức đọc mô tả có thể khác theo AT, ngôn ngữ và thiết lập. Kỳ vọng nên là “người dùng xác định được trường Tên hiển thị đang lỗi và cần nhập gì”, không phải một chuỗi lời nói duy nhất. Cơ sở về ngữ nghĩa của điều khiển nằm ở [Understanding 4.1.2 — Name, Role, Value](https://www.w3.org/WAI/WCAG22/Understanding/name-role-value.html).

### 5.3. Thông báo động cần một phép thử riêng

Khi một bản xem trước được tạo mà focus vẫn ở nút, người dùng cần biết hành động đã có kết quả. Một phần tử role=status có sẵn rồi được cập nhật là cơ chế minh họa trong bài này.

Quan sát xem thông báo có được tiếp nhận trong ngữ cảnh thực tế, có đủ ý và có gây lặp/gián đoạn không. Không suy rằng textContent đã đổi thì AT chắc chắn đã nói. Cũng không đưa focus vào mọi thông báo chỉ để nghe thấy nó.

Status Messages nhắm đến thông tin trạng thái có thể được AT trình bày mà không nhận focus; không phải mọi mẩu nội dung mới đều là status message. [Understanding 4.1.3 — Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html).

## 6. Ví dụ hoàn chỉnh: một trang, năm hành trình

### 6.1. Hợp đồng kiểm thử của ví dụ

**Bối cảnh:** người học tạo bản xem trước kế hoạch học, chỉ dùng tên giả và một thời lượng. Không có tài khoản, máy chủ hay thao tác lưu.

**Đầu vào:** tên có nội dung sau khi trim; thời lượng thuộc hai lựa chọn 15 hoặc 25 phút.

**Đầu ra:** lỗi cụ thể hoặc bản xem trước kèm số lần tạo. Số lần tạo giúp phân biệt những hành động tạo thực sự khác nhau; không phải mẹo bắt AT đọc lặp một thông báo vô nghĩa.

**Các quyết định:**

1. Dùng input/select/button/details/dialog gốc để phần lớn hành vi không phụ thuộc handler bàn phím tự viết.
2. Khi submit lỗi, focus tiêu đề tóm tắt đã hiện; người dùng có liên kết đến từng trường. Không đồng thời phát toàn bộ tóm tắt bằng alert.
3. Khi thành công, giữ focus và cập nhật vùng status ổn định. Kết quả chi tiết nằm trong vùng riêng để đọc lại.
4. Khi sửa dữ liệu sau thành công, bỏ bản xem trước cũ và báo cần tạo lại. Không để kết quả cũ mang vẻ còn hợp lệ.
5. Dialog chỉ giải thích ngắn, có nút đóng; không thay thế thông báo lỗi biểu mẫu.

Các quyết định này tạo ra những điểm quan sát được. Đây là lý do demo nhỏ vẫn có giá trị kiểm thử: mỗi hành vi có một chủ đích, không phải tập hợp thuộc tính rời rạc.

**Phân tích thiết kế để đối chiếu kết quả:**

- **Tách hành vi gốc khỏi logic ứng dụng:** dùng điều khiển HTML gốc giảm lượng xử lý phím cần tự viết. Vì vậy kiểm thử logic tập trung vào lỗi/kết quả, còn lượt trình duyệt kiểm tra hành vi thực của input, select, details và dialog; không gộp hai lớp thành một bằng chứng.
- **Chọn một điểm định hướng khi có lỗi:** tiêu đề tóm tắt nhận focus sau khi nội dung đã hiện, còn link lỗi đưa người dùng đến trường. Không đồng thời đọc toàn bộ tóm tắt qua alert giúp tránh tạo thêm một kênh thông báo trùng; hiệu quả thực vẫn cần quan sát với AT.
- **Giữ liên tục tác vụ khi thành công:** status báo ngắn, còn bản xem trước có heading để đọc lại. Cách tách này cho phép người dùng biết đã có kết quả mà không bị chuyển focus khỏi nút hoặc buộc nghe toàn bộ dữ liệu đầu ra.

**Nhánh biên của chính sản phẩm mẫu:**

| Điều kiện | Phản ứng cần đối chiếu | Giới hạn bằng chứng |
| --- | --- | --- |
| Tên chỉ có khoảng trắng và chưa chọn thời lượng | Hai lỗi; tóm tắt hiện trước lúc gọi focus | Mock kiểm tra thứ tự lời gọi, không chứng minh viền nhìn thấy |
| Sửa tên khi thời lượng còn trống | Chỉ còn lỗi thời lượng; không gọi focus từ onEdit | Cần thử đường đọc lại mô tả lỗi bằng AT |
| Sửa dữ liệu sau một lần tạo thành công | Ẩn bản xem trước cũ, báo cần tạo lại | Phải quan sát thông báo thực, không coi đổi text là đã nghe |
| Trình duyệt không có showModal | Nút mở vẫn disabled; giới hạn được giải thích bằng chữ | Ghi nhánh không hỗ trợ, không ghi K10/A10 đã chạy thành công |
| JavaScript không khởi tạo | Nội dung tĩnh còn đọc được, hai nút phụ thuộc script không hoạt động | Đây là nhánh dự phòng của demo, không phải tương đương toàn bộ chức năng động |

### 6.2. Mã chạy ngoại tuyến

Lưu toàn bộ đoạn sau vào một tệp HTML rồi mở bằng trình duyệt trong phạm vi thử. Dùng tên hư cấu. Các nút cần JavaScript khởi đầu ở trạng thái disabled; nếu script không chạy thì không có thao tác gửi dữ liệu thay thế ngoài ý muốn.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thực hành bàn phím và công nghệ hỗ trợ</title>
  <style>
    body {
      max-width: 48rem;
      margin: 0 auto;
      padding: 1.25rem;
      font: 1.1rem/1.6 system-ui, sans-serif;
      color: #18212b;
      background: #fff;
    }
    [hidden] { display: none !important; }
    :focus { outline: 3px solid #754100; outline-offset: 4px; }
    a { color: #004c91; }
    input, select, button { font: inherit; }
    input, select { display: block; max-width: 100%; margin-block: .4rem; }
    button { margin-block: .6rem; padding: .4rem .7rem; }
    section, details, form { margin-block: 1.4rem; }
    label { font-weight: 700; }
    .error { color: #9b1c1c; font-weight: 700; }
    .summary { border: 2px solid #9b1c1c; padding: .8rem; }
    dialog {
      max-width: min(30rem, 85vw);
      max-height: 80vh;
      overflow: auto;
      color: #18212b;
      background: #fff;
    }
    dialog::backdrop { background: rgb(0 0 0 / .45); }
  </style>
</head>
<body>
  <a href="#main">Bỏ qua đến nội dung chính</a>
  <header id="top">
    <h1>Phòng thực hành tiếp cận</h1>
    <nav aria-label="Trong trang">
      <a href="#practice">Đến biểu mẫu thực hành</a>
    </nav>
  </header>

  <main id="main" tabindex="-1">
    <h2 id="practice" tabindex="-1">Tạo bản xem trước kế hoạch học</h2>
    <p>Chỉ dùng tên giả. Bản minh họa không gửi hoặc lưu dữ liệu.</p>

    <details>
      <summary>Gợi ý kiểm thử</summary>
      <p>Thử để trống cả hai trường, sửa từng trường, rồi tạo hai lần.</p>
      <p>Mở và đóng phần gợi ý mà không dùng chuột.</p>
    </details>

    <form id="planner" novalidate>
      <div id="error-summary" class="summary" hidden>
        <h3 id="error-title" tabindex="-1"></h3>
        <ul id="error-list"></ul>
      </div>

      <div>
        <label for="display-name">Tên hiển thị (bắt buộc)</label>
        <p id="name-help">Nhập một tên giả, không chỉ có khoảng trắng.</p>
        <input id="display-name" type="text" required
          autocomplete="off" aria-describedby="name-help">
        <p id="name-error" class="error" hidden></p>
      </div>

      <div>
        <label for="duration">Thời lượng (bắt buộc)</label>
        <p id="duration-help">Chọn 15 hoặc 25 phút.</p>
        <select id="duration" required aria-describedby="duration-help">
          <option value="">Chưa chọn</option>
          <option value="15">15 phút</option>
          <option value="25">25 phút</option>
        </select>
        <p id="duration-error" class="error" hidden></p>
      </div>

      <button id="create-preview" type="submit" disabled>
        Tạo bản xem trước
      </button>
    </form>

    <p id="status" role="status" aria-atomic="true"></p>

    <section id="preview" aria-labelledby="preview-title" hidden>
      <h3 id="preview-title">Bản xem trước</h3>
      <p id="preview-text"></p>
    </section>

    <button id="show-help" type="button" disabled>Giới hạn bản minh họa</button>
    <p id="dialog-support">Nút hộp thoại cần JavaScript và hỗ trợ dialog.</p>

    <dialog id="help-dialog"
      aria-labelledby="dialog-title" aria-describedby="dialog-description">
      <h2 id="dialog-title">Giới hạn bản minh họa</h2>
      <p id="dialog-description">
        Bản xem trước chỉ tồn tại trên trang hiện tại.
        Đóng hộp thoại để quay lại tác vụ.
      </p>
      <form method="dialog">
        <button value="close" autofocus>Đóng giải thích</button>
      </form>
    </dialog>

    <noscript>
      <p>JavaScript chưa chạy. Nội dung tĩnh và phần gợi ý vẫn đọc được;
        nút tạo bản xem trước và mở hộp thoại đang bị khóa.</p>
    </noscript>
  </main>

  <footer>
    <p><a href="#top">Về đầu trang</a></p>
  </footer>

  <script>
    const byId = id => document.getElementById(id);
    const form = byId("planner");
    const summary = byId("error-summary");
    const summaryTitle = byId("error-title");
    const errorList = byId("error-list");
    const status = byId("status");
    const preview = byId("preview");
    const previewText = byId("preview-text");
    const fields = [
      {
        node: byId("display-name"),
        help: "name-help",
        error: byId("name-error"),
        label: "Tên hiển thị"
      },
      {
        node: byId("duration"),
        help: "duration-help",
        error: byId("duration-error"),
        label: "Thời lượng"
      }
    ];
    let attempted = false;
    let hasPreview = false;
    let revision = 0;

    function collectErrors() {
      const errors = new Map();
      if (!fields[0].node.value.trim()) {
        errors.set("display-name", "Nhập một tên giả, không chỉ có khoảng trắng.");
      }
      if (!["15", "25"].includes(fields[1].node.value)) {
        errors.set("duration", "Chọn thời lượng 15 hoặc 25 phút.");
      }
      return errors;
    }

    function renderErrors(errors) {
      errorList.replaceChildren();
      for (const field of fields) {
        const message = errors.get(field.node.id);
        field.error.hidden = !message;
        field.error.textContent = message || "";
        if (message) {
          field.node.setAttribute("aria-invalid", "true");
          field.node.setAttribute(
            "aria-describedby", field.help + " " + field.error.id
          );
          const item = document.createElement("li");
          const link = document.createElement("a");
          link.href = "#" + field.node.id;
          link.dataset.field = field.node.id;
          link.textContent = field.label + ": " + message;
          item.append(link);
          errorList.append(item);
        } else {
          field.node.removeAttribute("aria-invalid");
          field.node.setAttribute("aria-describedby", field.help);
        }
      }
      summary.hidden = errors.size === 0;
      summaryTitle.textContent = errors.size
        ? "Có " + errors.size + " lỗi cần sửa"
        : "";
    }

    errorList.addEventListener("click", event => {
      const link = event.target.closest("a[data-field]");
      if (!link || !errorList.contains(link)) return;
      const target = byId(link.dataset.field);
      if (!target) return;
      event.preventDefault();
      target.focus();
    });

    form.addEventListener("submit", event => {
      event.preventDefault();
      attempted = true;
      hasPreview = false;
      preview.hidden = true;
      previewText.textContent = "";
      status.textContent = "";
      const errors = collectErrors();
      renderErrors(errors);

      if (errors.size) {
        summaryTitle.focus();
        return;
      }

      revision += 1;
      hasPreview = true;
      previewText.textContent =
        fields[0].node.value.trim() + " sẽ học " +
        fields[1].node.value + " phút.";
      preview.hidden = false;
      status.textContent =
        "Đã tạo bản xem trước số " + revision +
        ". Kết quả nằm sau biểu mẫu.";
    });

    function onEdit() {
      if (hasPreview) {
        hasPreview = false;
        preview.hidden = true;
        previewText.textContent = "";
        status.textContent = "Dữ liệu đã đổi. Hãy tạo lại bản xem trước.";
      }
      if (attempted) renderErrors(collectErrors());
    }
    fields[0].node.addEventListener("input", onEdit);
    fields[1].node.addEventListener("change", onEdit);
    byId("create-preview").disabled = false;

    const dialog = byId("help-dialog");
    const opener = byId("show-help");
    if (typeof dialog.showModal === "function") {
      opener.addEventListener("click", () => {
        if (!dialog.open) dialog.showModal();
      });
      opener.disabled = false;
      byId("dialog-support").textContent =
        "Có thể mở hộp thoại giải thích ngắn bằng nút ở trên.";
    } else {
      byId("dialog-support").textContent =
        "Trình duyệt chưa hỗ trợ hộp thoại của ví dụ. " +
        "Bản xem trước chỉ tồn tại trên trang hiện tại.";
    }
  </script>
</body>
</html>
```

### 6.3. Điều gì cần quan sát trong mã, điều gì cần chạy thật?

Có thể đọc mã để xác nhận collectErrors có hai quy tắc; các link lỗi được dựng bằng DOM; renderErrors không gọi focus; submit lỗi hiện tóm tắt trước khi focus. Những điều này **chưa** chứng minh vị trí focus nhìn thấy đúng, select dùng được với bàn phím hay status được AT tiếp nhận.

novalidate chủ đích tắt bước chặn submit bằng giao diện validation mặc định để luyện kiểm tra phản hồi do ứng dụng tạo. required vẫn mô tả yêu cầu trường. Đừng suy rộng demo thành giải pháp xác thực máy chủ.

Phần lỗi theo cách kết hợp tóm tắt và mô tả trường; nó phải được kiểm tra cả khi mới lỗi lẫn sau khi sửa. Tham khảo [WAI Forms — User Notifications](https://www.w3.org/WAI/tutorials/forms/notifications/) cho các cách phản hồi.

Dialog dùng showModal và form method=dialog; không có handler tự giữ Tab hay gọi focus lại trong close. Nút mở vẫn tồn tại và không bị vô hiệu hóa trong lúc dialog mở. Hành vi native cần được thử trên môi trường thực tế theo [HTML Standard — dialog](https://html.spec.whatwg.org/multipage/interactive-elements.html#the-dialog-element).

## 7. Kịch bản bàn phím của phòng thực hành

Những hàng sau là **kỳ vọng của thiết kế**, chưa phải kết quả thực thi.

| Mã | Chuẩn bị và thao tác | Điều cần quan sát |
| --- | --- | --- |
| K01 | Tải lại, đưa focus vào tài liệu bằng bàn phím; dùng liên kết bỏ qua | Đến nội dung chính; không phải Tab hết điều hướng mới vào được biểu mẫu |
| K02 | Đi tiếp và đi ngược khi gợi ý đang đóng | Điểm dừng có nghĩa; tiêu đề tĩnh không trở thành điểm Tab thường trực |
| K03 | Đến Gợi ý kiểm thử, mở rồi đóng bằng bàn phím | Nội dung thay đổi; vẫn định hướng được và đi tiếp được |
| K04 | Để trống cả hai trường rồi kích hoạt Tạo bản xem trước | Có hai lỗi; focus ở tiêu đề tóm tắt đã hiện; viền focus nhận ra được |
| K05 | Từ tóm tắt, Tab đến liên kết lỗi đầu rồi kích hoạt | Focus đến ô Tên hiển thị; nhập được ngay, không cần chuột |
| K06 | Nhập tên giả; giữ thời lượng trống | Lỗi tên được gỡ; lỗi thời lượng còn; không bị kéo về tóm tắt khi đang gõ |
| K07 | Chọn 15 phút, đến nút tạo và kích hoạt | Bản xem trước xuất hiện; focus vẫn ở nút, không nhảy vào kết quả |
| K08 | Kích hoạt tạo thêm một lần với dữ liệu không đổi | Bản xem trước có lần tạo mới; hành động chỉ chạy một lần cho mỗi lần kích hoạt |
| K09 | Quay lại sửa tên | Kết quả cũ bị bỏ; không bị chuyển focus ra khỏi trường |
| K10 | Mở Giới hạn bản minh họa | Focus ở nút Đóng giải thích; nội dung nền không được thao tác như đang không có modal |
| K11 | Đóng bằng nút, mở lại rồi thử yêu cầu đóng chuẩn của nền tảng | Có lối ra bằng bàn phím; với cấu trúc này trở về nút mở còn tồn tại |
| K12 | Thu hẹp cửa sổ, cuộn và lặp đường quan trọng | Điểm đang focus nhận ra được; không bị lớp nội dung của trang che mất |

Đối với K02, khi không có lỗi và gợi ý đóng, các điểm tương tác trong trang theo DOM là: liên kết bỏ qua, liên kết điều hướng, summary, ô tên, select, nút tạo, nút mở dialog nếu được hỗ trợ, liên kết cuối trang. Việc đi qua thanh địa chỉ/thanh công cụ là hành vi của trình duyệt; không đưa các điểm đó thành phần tử của ứng dụng.

Khi có lỗi, các link lỗi được thêm trước trường nhập. Đó là thay đổi có chủ đích. Sau khi link đưa focus vào trường và người dùng sửa, đừng yêu cầu trang giữ nguyên “chỉ số Tab thứ sáu” như khi trước lỗi.

Trong dialog chỉ có một nút. Mục tiêu là không tương tác với điều khiển của trang nền khi modal đang hoạt động và có đường đóng rõ ràng. Không viết kết luận về browser chrome dựa trên một giả định vòng Tab JavaScript. So sánh kỳ vọng thành phần với [APG — Dialog Modal Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/), rồi ghi hành vi native thực tế.

## 8. Kịch bản với trình đọc màn hình

Trước lượt thử, mở công cụ cần dùng và ghi đúng chế độ. Dùng tài liệu của công cụ cho lệnh đọc theo heading, landmark, trường biểu mẫu và nội dung. Không thay các thao tác đó bằng lặp Tab toàn trang.

| Mã | Hành trình | Câu hỏi quan sát |
| --- | --- | --- |
| A01 | Đọc tiêu đề trang, heading và các vùng | Có hiểu đây là trang thực hành, tìm được phần chính và biểu mẫu không? |
| A02 | Đọc trước khi nhập | Hướng dẫn tên giả và giới hạn không gửi/lưu có tiếp cận được không? |
| A03 | Đến từng trường bằng cách điều hướng biểu mẫu | Xác định được tên, loại điều khiển, bắt buộc, giá trị và hướng dẫn phù hợp không? |
| A04 | Mở/đóng Gợi ý kiểm thử | Biết phần gợi ý đang mở hay đóng; đọc được nội dung khi mở không? |
| A05 | Gửi thiếu hai trường | Nhận ra tóm tắt lỗi ở vị trí mới, hiểu có hai lỗi và tìm được link sửa không? |
| A06 | Kích hoạt link lỗi rồi sửa tên | Biết đang ở trường nào; lỗi tên/hướng dẫn có ý nghĩa; không phải nghe lại toàn bộ tóm tắt sau mỗi ký tự không? |
| A07 | Tạo hợp lệ từ nút | Có biết đã tạo bản xem trước mà không phải tự tìm một thay đổi không được báo không? Focus có giữ theo thiết kế không? |
| A08 | Đọc lại vùng Bản xem trước | Tìm được kết quả chi tiết sau thông báo ngắn, với đúng tên giả và thời lượng không? |
| A09 | Sửa sau thành công, rồi tạo lại | Hiểu kết quả cũ không còn dùng; không bị thông báo sai rằng dữ liệu đã lưu không? |
| A10 | Mở và đóng dialog | Nhận ra ngữ cảnh hộp thoại, tên/mô tả ngắn, nút đóng và chỗ quay lại không? |

Không yêu cầu A07 phát lời nói ở một mili giây cố định. Quan sát khi công cụ hết thông tin đang đọc, kiểm tra thiết lập thông báo và lặp lại điều kiện. Nếu vẫn mất thông báo, ghi thất bại hoặc cần điều tra với đúng tổ hợp; không sửa báo cáo thành PASS chỉ vì role=status có trong DOM.

Cũng không coi mọi từ lặp là lỗi ứng dụng. Ghi cụ thể chuỗi quan sát, thao tác gây ra, thiết lập đọc và ảnh hưởng: người dùng có phải nghe nhiều lần cùng một nội dung không cần thiết, hay đó là nhãn được đọc lại khi chủ động quay về trường?

Trong A10, lời thông báo tên và mô tả có thể khác giữa các công cụ. Điều cần đối chiếu là người dùng hiểu đã vào hộp thoại nào, tìm được nội dung và thoát được, không phải sự trùng khớp từng dấu câu.

## 9. Quan sát bằng DevTools và kiểm thử logic một cách trung thực

### 9.1. Theo dấu focus mà không thu thập dữ liệu nhập

Trong lúc chẩn đoán bản demo, có thể tạm quan sát sự kiện focusin:

```javascript
const controller = new AbortController();

document.addEventListener("focusin", event => {
  const node = event.target;
  console.log({
    tag: node.tagName,
    id: node.id || "(không có id)"
  });
}, { signal: controller.signal });

// Dừng quan sát sau khi đã lấy đủ dấu vết:
controller.abort();
```

Đoạn này không ghi value hoặc toàn bộ nội dung trang. Nó chỉ giúp biết phần tử nhận sự kiện trong demo. Mở DevTools có thể tự đổi focus, nên đánh dấu lúc mở/đóng công cụ trong lần tái hiện.

Không lấy thuộc tính role rỗng làm bằng chứng “không có vai trò”: button/select gốc có ngữ nghĩa không cần role viết tay. Xem cây accessibility và thông tin tính toán của trình duyệt khi cần phân tích tên/vai trò; rồi vẫn kiểm tra với AT thực tế.

Trong ví dụ không có Shadow DOM. Với ứng dụng có shadow root hoặc iframe, một dấu vết activeElement ở document ngoài chưa đủ mô tả đích focus sâu bên trong.

### 9.2. Những kiểm tra tự động đáng đưa vào hồi quy

Với logic của ví dụ, có thể kiểm tra:

- Tên trống hoặc chỉ khoảng trắng sinh đúng lỗi.
- Thời lượng ngoài tập cho phép không tạo bản xem trước.
- Submit lỗi làm hiện tóm tắt trước khi gọi focus lên tiêu đề.
- Sửa tên không gọi focus, không xóa lỗi của trường còn sai.
- Submit hợp lệ bỏ aria-invalid và liên kết error cũ.
- Sửa dữ liệu sau thành công làm mất kết quả cũ.
- Hai lần tạo hợp lệ tăng revision đúng hai lần.
- ID tham chiếu tồn tại và không trùng.

Đây là các khẳng định về chương trình. Một DOM giả có hàm focus luôn thành công sẽ không phát hiện viền focus bị CSS cắt; một mock status không có hàng đợi lời nói của AT.

Tương tự, gọi click() hay phát một KeyboardEvent tổng hợp không phải bằng chứng người dùng đã Tab và kích hoạt được điều khiển gốc. Nếu dùng công cụ tự động điều khiển trình duyệt, hãy ghi đó là kiểm thử trình duyệt tự động, gồm phiên bản và hành động thật của công cụ. Nó vẫn không tự trở thành một lượt thử NVDA/VoiceOver.

Quy ước của APG về đi giữa thành phần và bên trong widget giúp thiết kế kỳ vọng; không phải mọi phần tử con đều phải vào thứ tự Tab. [Developing a Keyboard Interface](https://www.w3.org/WAI/ARIA/apg/practices/keyboard-interface/).

## 10. Viết lỗi để người khác tái hiện và sửa được

Một báo cáo tốt không dừng ở “screen reader không đọc”. Dùng cấu trúc:

```text
Mã: A11Y-EXAMPLE-01
Trạng thái: mẫu báo cáo giả định, chưa phải kết quả chạy
Trang/bản build: điền bản thực tế
Môi trường: OS + browser + AT + phiên bản + thiết lập liên quan
Tiền điều kiện: trang mới, hai trường trống, AT ở chế độ đã ghi
Thao tác:
1. Đi đến nút Tạo bản xem trước bằng bàn phím.
2. Kích hoạt.
3. Đi theo link lỗi Tên hiển thị.
Kỳ vọng: tìm được lỗi rồi nhập tên mà không cần chuột.
Thực tế: điền quan sát thực tế, không chép kỳ vọng vào đây.
Ảnh hưởng: mô tả tác vụ bị chặn hoặc bị chậm như thế nào.
Bằng chứng: chuỗi phím, focus trace, đoạn lời nói/ảnh cần thiết.
Phạm vi xác nhận: môi trường nào đã thử lại; môi trường nào chưa chạy.
```

Nếu thu âm hoặc chụp màn hình của sản phẩm thật, chỉ dùng dữ liệu được phép và che thông tin không cần thiết trước khi chia sẻ. Với bài này, tên hư cấu đủ để tái hiện.

### 10.1. Phân loại trước khi sửa

- Nếu handler không cập nhật aria-invalid hoặc liên kết ID sai, có bằng chứng lỗi ở ứng dụng.
- Nếu DOM và cây accessibility có vẻ đúng nhưng AT không truyền đạt theo kỳ vọng, giữ bằng chứng và thử tổ hợp có liên quan khác; chưa vội đổ cho trình duyệt hoặc AT.
- Nếu phím đang được công cụ dùng để điều hướng đọc, xác nhận chế độ rồi chạy lại; không thêm preventDefault toàn cục.
- Nếu không khởi động được công cụ, đó là giới hạn môi trường, không phải kết quả trải nghiệm.

Cách xử lý này không nhằm trì hoãn sửa lỗi. Nó giúp tránh bản vá làm một tổ hợp nghe tốt hơn nhưng phá ngữ nghĩa hoặc thao tác của những tổ hợp còn lại.

### 10.2. Hồi quy sau sửa phải đi cả hai chiều

Sau khi sửa lỗi A05, chạy lại A05; sau đó kiểm tra A06 và A07. Thêm một lần focus cho lỗi có thể vô tình kéo focus cả khi thành công.

Sau khi sửa mở dialog, kiểm tra đóng và mở lại. Sau khi sửa label, kiểm tra tên trong cây accessibility và thao tác nhập. Một dòng mã có thể thuộc nhiều hành trình.

Chọn mức ưu tiên theo ảnh hưởng thực: bị chặn hoàn thành tác vụ, khó tìm đường sửa, hoặc chỉ có thông tin dư. Đừng để số lượng cảnh báo của công cụ quyết định toàn bộ mức nghiêm trọng.

## Lỗi thường gặp và cách sửa

| Ngộ nhận | Vì sao thiếu bằng chứng | Hướng điều chỉnh |
| --- | --- | --- |
| Không có lỗi tự động là xong | Công cụ không quan sát đầy đủ hành trình | Thêm lượt bàn phím và AT theo tác vụ |
| Tab đến được mọi thứ là trang đọc được | Nội dung tĩnh thường không là điểm Tab | Đọc theo cấu trúc và điều hướng của AT |
| Cứ có role là có hành vi bàn phím | Thuộc tính không tự thực thi tương tác tùy biến | Chọn HTML gốc hoặc kiểm tra đúng quy ước widget |
| Có focus trong DOM là người dùng thấy | Viền có thể mất hoặc đích bị che | Quan sát trực tiếp khi cuộn và thay đổi cửa sổ |
| Lời nói phải khớp một chuỗi cố định | AT/ngôn ngữ/thiết lập có thể diễn đạt khác | Đối chiếu thông tin có nghĩa và khả năng làm việc |
| Dùng chuột một lần để qua chỗ kẹt vẫn tính đạt | Đã bỏ qua đúng rào cản cần tìm | Ghi lỗi và điểm phải nhờ chuột |
| Modal giữ focus là luôn vi phạm | Cần kiểm tra cả mục đích và lối thoát | Thử đóng bằng bàn phím, rồi đường quay lại |
| Cập nhật textContent là đã kiểm tra live region | DOM không phải đầu ra AT | Chạy A07 và ghi quan sát trên tổ hợp cụ thể |
| Tắt AT thì hết lỗi nên không phải lỗi | Người dùng mục tiêu vẫn gặp rào cản | Giữ ca tái hiện và phân tích tương tác |
| Một trình đọc màn hình đại diện cho mọi người | Phạm vi AT và nhu cầu rộng hơn | Chọn thêm tổ hợp/phương thức theo đối tượng |
| Chưa có thiết bị thì ghi N/A | N/A khác chưa thử hoặc bị chặn | Ghi NOT_RUN/BLOCKED cùng phần còn thiếu |
| Demo này đạt nghĩa là sản phẩm đạt WCAG | Phạm vi, trạng thái và tiêu chí còn thiếu | Giới hạn kết luận theo bằng chứng |

## Bài thực hành

Mỗi bài là một nhiệm vụ độc lập trên dữ liệu hư cấu; có thể bắt đầu lại bằng cách tải lại demo. Không cần có AT để hoàn thành phần lập kế hoạch hay phân tích bằng chứng. Nếu đề yêu cầu quan sát mà môi trường chưa có, nộp kế hoạch cùng NOT_RUN/BLOCKED và lý do thay cho kết quả bịa.

### Bài 1 — Lập kế hoạch nhưng không giả kết quả

**Đầu vào:** ba hành trình của demo: gửi thiếu hai trường, tạo hợp lệ với tên “An”/15 phút, mở rồi đóng dialog. Chọn một môi trường dự kiến cho bàn phím thuần và một tổ hợp AT thuộc đối tượng cần phục vụ; chưa thực hiện lượt nào.

**Đầu ra:** bảng đúng ba hàng có mã ca, môi trường dự kiến, tiền điều kiện, thao tác, kỳ vọng và trạng thái thực thi. Ghi các thông tin phiên bản cần điền khi chạy, không tự tạo số phiên bản hay ghi “mọi trình duyệt”. Mỗi hàng cần có điểm kết thúc quan sát được.

### Bài 2 — Kiểm tra lỗi còn lại sau khi sửa một trường

**Đầu vào:** trang mới, cả hai trường trống. Submit, theo link lỗi tên, nhập tên giả “An”, giữ thời lượng trống. Thực hiện bằng bàn phím nếu có trình duyệt; lượt AT là một bản ghi riêng.

**Đầu ra:** bản ghi trước/sau về số lỗi, trạng thái của hai trường, vị trí focus và lớp bằng chứng. Nếu chỉ kiểm tra mã hoặc mock, nêu rõ điều gì chưa thể kết luận về lời nói hay thao tác native.

### Bài 3 — Phân tích một kết quả giả định

**Đầu vào:** kiểm thử logic báo status đã cập nhật; người kiểm tra chưa chạy AT. Đồng nghiệp ghi “Thông báo thành công: PASS trên screen reader”.

**Đầu ra:** thay bằng hai dòng kết luận: điều đã kiểm chứng và phần AT còn thiếu; thêm bước thử tiếp theo cùng thông tin môi trường phải ghi. Không biến thiếu bằng chứng thành khẳng định chắc chắn trang bị lỗi.

### Bài 4 — Viết báo cáo thất bại có thể tái hiện

**Đầu vào giả định:** trong một bản sao thực hành, khi Tab đến nút Tạo bản xem trước, người thử không nhận ra viền focus. Không cần tạo ra trang lỗi; đây là tình huống giả định, không phải phát hiện đã xác nhận trên demo gốc.

**Đầu ra:** báo cáo có mã, nhãn “giả định”, trang/bản nội dung, môi trường cần xác nhận, tiền điều kiện, chuỗi phím, kỳ vọng, quan sát giả định, tác động và kế hoạch thử lại. Phân biệt dữ kiện đã cho với dữ kiện còn cần quan sát.

### Bài 5 — Chọn kiểm thử hồi quy

**Đầu vào:** nhóm vừa sửa cách dựng link lỗi, không thay quy tắc nhập. Cần kiểm tra việc link trỏ đúng, chuyển đến trường được và không phá đường thành công.

**Đầu ra:** chọn hai kiểm tra logic và hai hành trình thủ công; mỗi lựa chọn nêu đầu vào, kỳ vọng, lý do và có cần AT hay không. Phải có cả đường sửa lỗi lẫn đường thành công, không chỉ lặp ca vừa sửa.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bảng kế hoạch ba hàng:** môi trường dự kiến phải dẫn đến một bản ghi cấu hình cụ thể khi chạy, thay vì lời hứa tương thích chung. Ví dụ:
   
   | Ca | Môi trường dự kiến | Tiền điều kiện và thao tác | Kỳ vọng thiết kế | Thực thi |
   | --- | --- | --- | --- | --- |
   | P1 | E1: OS/trình duyệt/phiên bản sẽ ghi khi chạy; không AT | Trang mới, trường trống; dùng bàn phím đến nút tạo và kích hoạt | Hai lỗi, tiêu đề tóm tắt nhận focus; theo link được đến trường | NOT_RUN — mới lập kế hoạch |
   | P2 | E2: OS/trình duyệt/AT/phiên bản và chế độ sẽ ghi khi chạy | Nhập An, chọn 15 phút; kích hoạt nút tạo bằng đường thao tác của AT | Nhận biết đã có kết quả, tìm đọc được “An sẽ học 15 phút.”; không bị chuyển focus ngoài ý định | NOT_RUN — chưa vận hành tổ hợp AT |
   | P3 | E1: cấu hình như bản ghi E1 | Đến nút mở giải thích, mở rồi dùng nút đóng; mở lại và thử yêu cầu đóng của nền tảng | Vào dialog có nút đóng, thoát được, quay lại nút mở còn tồn tại | NOT_RUN — cần trình duyệt hỗ trợ dialog |
   
   E1/E2 là mã kế hoạch chứ chưa phải môi trường đã xác nhận. Trước khi chạy phải điền cấu hình thực, bản nội dung và thiết lập; nếu thiếu showModal thì ghi BLOCKED/không hỗ trợ cho nhánh modal, không nâng thành PASS.

2. **Lỗi còn lại sau khi sửa tên:** ngay sau submit, có hai lỗi; cả tên và thời lượng có aria-invalid=true, mỗi trường được nối với help và error tương ứng; tóm tắt hiện và tiêu đề là đích focus của handler. Sau khi nhập “An”, còn một link/lỗi thời lượng; tên bỏ aria-invalid và chỉ giữ name-help trong mô tả; thời lượng vẫn lỗi. onEdit không gọi focus nên không có yêu cầu chuyển người dùng khỏi ô đang sửa. Kiểm tra mã/mock có thể xác nhận trạng thái và lời gọi này, nhưng phải ghi kết quả bàn phím và lời AT thực tế ở lượt riêng vì mock không mô phỏng giao diện nền tảng hay âm thanh.

3. **Viết lại đúng phạm vi:** “Kiểm thử logic trong DOM mô phỏng đã xác nhận chuỗi status được cập nhật sau submit hợp lệ.” Dòng thứ hai: “A07 với AT: NOT_RUN; chưa có bằng chứng thông báo được người dùng tiếp nhận.” Bước tiếp theo là chạy lại hành trình tạo với OS/trình duyệt/AT, phiên bản, chế độ và thiết lập đã ghi; quan sát thông tin được truyền đạt sau khi công cụ xử lý hàng đợi. Đó là điều tra phần còn thiếu, không phải xác nhận một lỗi hay một lần đạt.

4. **Báo cáo mẫu rút gọn:** mã FOCUS-PRACTICE-01, nhãn “tình huống giả định”; trang là bản sao demo và bản nội dung sẽ được xác nhận. Môi trường OS/trình duyệt/kích thước cửa sổ/thiết lập cần được ghi khi thực hiện. Tiền điều kiện: tải mới, không dùng AT cho lượt bàn phím thuần, gợi ý đóng. Chuỗi phím: đưa focus vào trang rồi Tab theo các điểm dừng đến nút tạo. Kỳ vọng: nhận ra nút đang có focus; quan sát được đề bài cho: không nhận ra viền. Tác động giả định: mất định hướng và khó biết nút nào sẽ kích hoạt. Bước tiếp: tái hiện, xác định phần tử thực nhận focus, quan sát CSS/cắt viền/che khuất rồi chạy lại cả chiều Tab và Shift+Tab sau sửa. Không khẳng định nguyên nhân CSS hay gán mức tuân thủ từ mô tả chưa điều tra.

5. **Một bộ hồi quy hợp lý gồm bốn phép thử:**
   - Logic L1: submit hai trường trống; kiểm tra hai link có fragment trỏ đúng display-name/duration và ID đích tồn tại. Cách này bắt lỗi ghép nhầm ID mà không cần AT.
   - Logic L2: tên An, thời lượng 15; submit rồi sửa tên; kiểm tra không còn link lỗi khi hợp lệ, bản xem trước cũ bị ẩn sau sửa và không có lời gọi focus từ onEdit. Cách này phát hiện bản vá làm ảnh hưởng trạng thái liền kề.
   - Thủ công M1: đường K05/A06, gửi lỗi, dùng link đến tên rồi nhập An, giữ thời lượng trống. Thử bàn phím để biết link thực đưa đến nơi nhập; chạy bản ghi AT riêng để biết nhãn/hướng dẫn/lỗi còn lại có hiểu được. Không gộp hai bằng chứng.
   - Thủ công M2: đường K07/A07/A08, dữ liệu An/15 sau sửa, tạo thành công rồi đọc kết quả. Kiểm tra focus giữ theo thiết kế bằng bàn phím; lượt AT kiểm tra thông báo và khả năng tìm kết quả chi tiết. Ca này bảo vệ đường thành công khỏi một bản vá chỉ nhắm vào lỗi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một KeyboardEvent tổng hợp hoặc click() thành công chưa chứng minh điều khiển dùng được bằng bàn phím?
2. Vì sao cần thử cả điều hướng theo heading/landmark lẫn Tab khi dùng trình đọc màn hình?
3. Khi nào ghi NOT_RUN, khi nào ghi BLOCKED, và vì sao hai trạng thái này không nên thay bằng N/A?
4. Vì sao phép kiểm tra lời nói không nên đòi một chuỗi từ và mốc mili giây giống nhau trên mọi AT?
5. Một modal không cho Tab đến nền có phải luôn là keyboard trap không? Điều gì quyết định?
6. Vì sao kết quả K01–K12 và A01–A10 của demo chưa đủ để tuyên bố toàn sản phẩm tuân thủ WCAG?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Sự kiện tổng hợp chỉ kiểm tra một phần luồng JavaScript; click() có thể gọi hành động mà bỏ qua việc tìm điểm Tab, viền focus, ngữ cảnh và hành vi native. Cần đường thao tác trong trình duyệt phù hợp, rồi ghi lớp bằng chứng riêng.
2. Tab thường đi qua điều khiển, còn heading, đoạn giải thích và kết quả tĩnh có thể không là điểm Tab. Điều hướng đọc kiểm tra người dùng tìm/hiểu nội dung, còn Tab cùng thao tác kiểm tra vận hành; thiếu một phía sẽ bỏ sót rào cản.
3. NOT_RUN nghĩa là chưa thực hiện; BLOCKED nghĩa là có điều kiện ngăn thực hiện, chẳng hạn thiếu AT cần thử. N/A chỉ phù hợp khi phép kiểm tra thật sự không áp dụng và có lý do theo phạm vi; dùng nó cho “chưa có thiết bị” sẽ che mất việc còn phải làm.
4. Ngôn ngữ, mức đọc chi tiết, hàng đợi và chế độ có thể thay đổi cách diễn đạt/thời điểm. Cần đối chiếu thông tin có nghĩa, đúng tác vụ và mức gián đoạn; vẫn ghi cụ thể lời nói quan sát được để điều tra, không biến sai khác mọi từ thành lỗi.
5. Không. Modal giới hạn tương tác nền có chủ đích; phải kiểm tra người dùng có lối thoát bằng bàn phím phù hợp và tiếp tục được ở nơi có nghĩa sau đóng hay không. Không thoát được nếu chỉ có bàn phím là vấn đề cần báo, còn sự giới hạn nền đơn thuần chưa đủ để kết luận.
6. Demo chỉ bao phủ vài hành trình/trạng thái và các tổ hợp đã chạy. Đánh giá tuân thủ còn cần phạm vi, tiêu chí áp dụng, mức tuân thủ, chọn mẫu, đánh giá và báo cáo; một tập ca nhỏ không đại diện cho toàn sản phẩm hay mọi nhu cầu.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi ca có tác vụ, đầu vào, trạng thái ban đầu và điểm kết thúc cụ thể.
- [ ] Bản ghi môi trường có OS, trình duyệt, phiên bản, bản nội dung và thiết lập liên quan; lượt AT có tên/phiên bản/chế độ.
- [ ] Kế hoạch và kết quả thực tế nằm ở các cột riêng, không chép kỳ vọng thành quan sát.
- [ ] Lượt bàn phím thuần không dùng chuột để bỏ qua chỗ kẹt; đã ghi cả đường đi tiếp và quay lại.
- [ ] Viền focus và khả năng nhìn thấy phần tử được quan sát khi cuộn/thay đổi kích thước, không suy từ lời gọi focus.
- [ ] Tóm tắt lỗi, link đến trường và lỗi còn lại sau sửa được kiểm tra theo K04–K06 cùng các ca AT liên quan.
- [ ] Đường thành công giữ focus theo thiết kế và kết quả chi tiết đọc lại được; thông báo động có bản ghi AT riêng.
- [ ] Modal có đường mở/đóng/quay lại, gồm nhánh không hỗ trợ API; không ghi nhánh chưa chạy là đạt.
- [ ] Kiểm tra tĩnh, mock, tự động hóa trình duyệt, bàn phím thật và AT được gắn đúng nhãn bằng chứng.
- [ ] NOT_RUN/BLOCKED có lý do và phần việc tiếp theo; N/A chỉ dùng khi có căn cứ không áp dụng.
- [ ] Báo cáo lỗi có bước tái hiện, ảnh hưởng tác vụ và bằng chứng đã loại thông tin nhạy cảm không cần thiết.
- [ ] Sau sửa đã chọn ca hồi quy liền kề; kết luận không vượt quá phạm vi và không tự biến demo thành chứng nhận WCAG.

## 11. Điều có thể kết luận sau buổi thực hành

Một kết luận hợp lệ có dạng: “Đã chạy K01–K12 trên E1 và A01–A10 trên E2 với bản nội dung X; các lỗi còn lại được ghi theo mã; chưa chạy các môi trường còn lại.” Chỉ viết câu này sau khi thật sự có kết quả.

Không có AT trong môi trường không làm mọi công việc trở nên vô ích: vẫn kiểm tra mã, logic và bàn phím thật được nếu có trình duyệt. Nhưng cần giữ đúng ranh giới bằng chứng.

Một đánh giá tuân thủ cần phạm vi, chọn mẫu, đánh giá và báo cáo phù hợp, không thể suy ra từ trang thực hành này. [WAI — WCAG-EM Overview](https://www.w3.org/WAI/test-evaluate/conformance/wcag-em/). Các kiểm tra nhanh của WAI cũng tự giới hạn là điểm khởi đầu, không phải đánh giá toàn diện. [Easy Checks](https://www.w3.org/WAI/test-evaluate/preliminary/).

Điều cần giữ lại là thói quen: **viết tác vụ trước, quan sát trên môi trường thật, ghi điều đã thấy và chỉ kết luận trong phạm vi đã kiểm tra**.

## Tài liệu tham khảo

- [WAI — Selecting Web Accessibility Evaluation Tools](https://www.w3.org/WAI/test-evaluate/tools/selecting/) và [Easy Checks — A First Review](https://www.w3.org/WAI/test-evaluate/preliminary/): Tra giới hạn của kiểm tra tự động và vai trò của lượt kiểm tra ban đầu; không dùng kết quả quét làm kết luận toàn diện.
- [APG — Developing a Keyboard Interface](https://www.w3.org/WAI/ARIA/apg/practices/keyboard-interface/) và [Read Me First](https://www.w3.org/WAI/ARIA/apg/practices/read-me-first/): Tra quy ước đi giữa/bên trong thành phần và yêu cầu thử tổ hợp trình duyệt/AT phù hợp trước khi dùng mẫu.
- [WHATWG HTML Standard — The dialog element](https://html.spec.whatwg.org/multipage/interactive-elements.html#the-dialog-element): Tra hành vi modal, bước focus và đóng dialog để xây kỳ vọng cho K10/K11, không suy hành vi native từ mock.
- [NV Access — NVDA User Guide](https://api.nvaccess.org/documentation/userGuide.html): Tra chế độ đọc/nhập, điều hướng cấu trúc và thiết lập tương ứng với phiên bản NVDA thực sự dùng khi thử.
- [Apple — VoiceOver Quick Nav on Mac](https://support.apple.com/guide/voiceover/quick-nav-vo27943/mac): Tra cơ chế điều hướng bằng Quick Nav để ghi đúng chế độ và tránh nhầm phím AT với phím gửi đến trang.
- [WAI — WCAG-EM Overview](https://www.w3.org/WAI/test-evaluate/conformance/wcag-em/): Tra quy trình xác định phạm vi, chọn mẫu, đánh giá và báo cáo; phân biệt kiểm tra demo với đánh giá tuân thủ.
