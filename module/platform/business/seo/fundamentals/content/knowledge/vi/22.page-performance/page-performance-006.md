## Ưu tiên xử lý tài nguyên chặn hiển thị và code splitting từ đường render quan trọng

Một trang có thể tải đủ HTML nhưng người dùng vẫn phải chờ lâu mới nhìn thấy nội dung chính. Nguyên nhân thường nằm trong đường render quan trọng (critical rendering path): trình duyệt phải tải, phân tích và xử lý một số tài nguyên trước khi có thể tạo khung hình đầu tiên hoặc hiển thị nội dung lớn nhất. CSS chặn hiển thị, JavaScript đồng bộ, font tải muộn và chuỗi request phụ thuộc có thể kéo dài thời gian này.

Code splitting giúp chia JavaScript thành các phần nhỏ hơn để chỉ tải phần cần thiết cho màn hình hoặc chức năng hiện tại. Tuy nhiên, chia quá nhỏ có thể tạo thêm request, phụ thuộc động và độ trễ. Mục tiêu không phải giảm kích thước từng tệp bằng mọi giá, mà là giảm công việc và dữ liệu nằm trên đường render quan trọng, đồng thời giữ phần nội dung chính sẵn sàng nhanh.

Bài học này hướng dẫn cách nhận diện tài nguyên chặn hiển thị, đọc waterfall và dependency graph, ưu tiên xử lý CSS/JavaScript/font/ảnh, tổ chức code splitting theo route và chức năng, dùng preload hoặc prefetch đúng lúc, tránh lazy-load nhầm nội dung LCP, và xác minh kết quả bằng lab data lẫn field data. Trọng tâm là lựa chọn thay đổi có tác động rõ đến trải nghiệm và hiệu năng tìm kiếm.

## 1. Đường render quan trọng là gì?

Khi trình duyệt nhận HTML, nó phân tích markup để tạo DOM. CSS được tải và phân tích để tạo CSSOM. DOM và CSSOM kết hợp thành render tree; trình duyệt tính layout, paint và composite để hiển thị khung hình.

JavaScript có thể tham gia vào quá trình này bằng cách thay đổi DOM, CSSOM hoặc trạng thái ứng dụng. Một script đồng bộ trong lúc parser đang đọc HTML có thể khiến việc phân tích tài liệu tạm dừng để tải và thực thi script. Stylesheet có thể chặn việc render vì trình duyệt cần biết kiểu dáng trước khi hiển thị nội dung đúng cách. Một số script còn chờ CSSOM trước khi thực thi nếu chúng có thể truy cập style đã tính toán.

Đường render quan trọng là tập hợp các bước và tài nguyên mà trình duyệt cần hoàn tất trước khi có thể hiển thị nội dung hữu ích. Nó không phải một danh sách cố định cho mọi website; đường này thay đổi theo HTML, CSS, JavaScript, font, ảnh, thiết bị, cache và cách ứng dụng render.

Ví dụ đơn giản:

    HTML
      |
      +--> CSS --> CSSOM --+
      |                    |
      +--> DOM ------------+--> Render tree --> Layout --> Paint
      |
      +--> JavaScript --> DOM/CSS changes

Nếu một stylesheet quan trọng tải chậm, hoặc một script đồng bộ chặn parser, thời điểm hiển thị nội dung có thể bị lùi. Tối ưu cần xác định đúng dependency đang nằm trên đường tới khung hình đầu tiên hoặc phần nội dung lớn nhất.

## 2. Phân biệt tài nguyên chặn hiển thị và tài nguyên chỉ làm tăng tải

Không phải mọi request chậm đều chặn render. Một ảnh nằm dưới màn hình có thể tải chậm nhưng không ảnh hưởng khung hình đầu tiên. Một file JavaScript lớn có thể không chặn parser nếu được defer, nhưng vẫn làm main thread bận khi thực thi. Một font chưa tải có thể khiến văn bản hiển thị bằng font fallback rồi đổi sau đó, ảnh hưởng CLS hoặc trải nghiệm đọc.

| Loại tài nguyên | Cách có thể ảnh hưởng render | Điều cần kiểm tra |
|---|---|---|
| CSS được tham chiếu trong head | Thường chặn render cho đến khi stylesheet được tải và xử lý. | Kích thước, thời gian tải, thứ tự, CSS không dùng và dependency. |
| JavaScript đồng bộ | Có thể chặn HTML parser và trì hoãn DOM. | Script nằm trong head, kích thước và thời gian thực thi. |
| JavaScript defer/async | Thường không chặn parser theo cách script đồng bộ, nhưng vẫn dùng mạng và main thread. | Thời điểm tải, thực thi, dependency và long task. |
| Font web | Có thể trì hoãn hoặc thay đổi cách hiển thị chữ. | Font được dùng above-the-fold, format, subset, preload và font-display. |
| Ảnh LCP | Có thể quyết định thời điểm nội dung lớn nhất xuất hiện. | URL có được phát hiện sớm, priority, kích thước và lazy loading. |
| Ảnh dưới màn hình | Thường không cần cho khung hình đầu tiên. | Lazy loading và tải khi gần viewport. |
| Third-party script | Có thể tranh băng thông, chiếm main thread hoặc chèn nội dung. | Mức cần thiết, số lượng, thời điểm tải và tác động thực tế. |
| API dữ liệu | Có thể chặn render nếu giao diện chờ dữ liệu mới tạo nội dung. | Có thể render shell trước, cache hoặc stream dữ liệu không. |

Cần phân biệt ba loại chi phí:

- **Network blocking:** trình duyệt phải chờ request hoặc dependency tải xong.
- **Parser/render blocking:** trình duyệt không thể tiếp tục một phần công việc phân tích hoặc hiển thị.
- **Main-thread blocking:** JavaScript, style calculation, layout hoặc các tác vụ khác chiếm main thread, làm chậm tương tác và render.

Một tài nguyên có thể không chặn parser nhưng vẫn làm LCP hoặc INP xấu đi vì nó chiếm CPU hoặc băng thông.

## 3. Các chỉ số giúp xác định ưu tiên

Không tối ưu chỉ dựa trên tổng dung lượng trang. Hãy xem chỉ số nào bị ảnh hưởng và thành phần nào đang tạo độ trễ.

| Chỉ số | Điều phản ánh | Liên hệ với tài nguyên |
|---|---|---|
| FCP (First Contentful Paint) | Thời điểm nội dung đầu tiên xuất hiện. | CSS, JavaScript đồng bộ, font và thời gian phản hồi HTML có thể trì hoãn. |
| LCP (Largest Contentful Paint) | Thời điểm phần tử nội dung lớn nhất trong viewport xuất hiện. | Ảnh hero, heading lớn, font, CSS, thời điểm phát hiện URL và ưu tiên tải. |
| INP (Interaction to Next Paint) | Khả năng phản hồi sau tương tác. | JavaScript nặng, long task, event handler và công việc hydration. |
| CLS (Cumulative Layout Shift) | Mức độ dịch chuyển bố cục ngoài dự kiến. | Font thay thế, ảnh thiếu kích thước, quảng cáo và nội dung chèn muộn. |
| TTFB (Time to First Byte) | Thời gian nhận byte đầu tiên từ server. | Backend, cache, CDN và mạng; ảnh hưởng thời điểm bắt đầu tải tài nguyên. |

Core Web Vitals hiện tập trung vào LCP, INP và CLS. FCP và TTFB vẫn hữu ích để chẩn đoán các bước trước đó. Một trang có TTFB cao có thể làm mọi tài nguyên bắt đầu muộn; trong trường hợp đó, tối ưu CSS hoặc code splitting sẽ không giải quyết được toàn bộ vấn đề.

Mục tiêu phổ biến ở phân vị 75 của dữ liệu người dùng thực là LCP không quá 2,5 giây, INP không quá 200 mili giây và CLS không quá 0,1. Dùng các ngưỡng này để đánh giá trải nghiệm, nhưng vẫn phải xem phân đoạn thiết bị, mạng và loại trang.

## 4. Đọc waterfall để tìm đường găng

Waterfall cho biết request bắt đầu lúc nào, kéo dài bao lâu và phụ thuộc request nào. Đây là điểm bắt đầu quan trọng khi tìm tài nguyên chặn render.

Khi xem waterfall, hãy tìm:

- HTML document bắt đầu và hoàn tất lúc nào.
- CSS nào được phát hiện từ HTML và request nào bắt đầu sau khi CSS được tải.
- Script nào bắt đầu sớm, script nào chặn parser hoặc thực thi lâu.
- Font nào được yêu cầu sau khi CSS được tải.
- Ảnh LCP có được phát hiện ngay trong HTML hay chỉ sau khi JavaScript chạy.
- Có request nào phải đợi một file JavaScript khác mới được tạo URL không.
- Third-party nào tranh băng thông hoặc chiếm main thread.
- Request nào tải xong nhưng phần tử vẫn chưa được render vì còn dependency khác.

### 4.1. Phân biệt thời gian tải và thời gian chờ

Một file có thể có thời gian tải ngắn nhưng bắt đầu rất muộn vì URL chỉ được phát hiện sau khi JavaScript thực thi. Ngược lại, một file tải lâu nhưng không nằm trên đường render có thể ít ưu tiên hơn.

Ví dụ:

    HTML
      |
      +--> app.js (được phát hiện sau khi HTML parser gặp script)
                 |
                 +--> tạo request hero-image.webp
                                |
                                +--> LCP mới xuất hiện

Trong trường hợp này, ảnh LCP bị phát hiện muộn. Tối ưu kích thước ảnh vẫn có ích, nhưng cần sửa cả cách phát hiện ảnh, chẳng hạn đưa URL ảnh vào HTML hoặc preload đúng tài nguyên.

### 4.2. Xác định dependency chứ không chỉ file lớn

Hãy vẽ chuỗi request phụ thuộc:

    HTML -> CSS -> font
    HTML -> JavaScript entry -> route chunk -> API -> render

Một dependency sâu có thể kéo dài thời gian hoàn tất. Ưu tiên rút ngắn chuỗi hoặc loại bỏ dependency không cần thiết khỏi đường render, thay vì chỉ nén từng file.

## 5. Phân loại tài nguyên theo mức độ ưu tiên

Có thể chia tài nguyên thành ba nhóm:

| Nhóm | Ví dụ | Chiến lược |
|---|---|---|
| Cần ngay cho nội dung đầu tiên | HTML, CSS tối thiểu, font quan trọng, ảnh LCP, JavaScript thật sự cần để render. | Phát hiện sớm, giảm kích thước, ưu tiên hợp lý và loại dependency không cần. |
| Cần sớm sau lần render đầu | CSS/JS cho phần nội dung tiếp theo, chức năng điều hướng, dữ liệu dưới màn hình. | Tải theo route, defer hoặc lazy-load khi phù hợp. |
| Chưa cần cho phiên hiện tại | Chat widget, bản đồ dưới màn hình, video embed, công cụ phân tích phụ. | Tải sau tương tác, sau idle hoặc khi gần viewport; cân nhắc loại bỏ. |

Không gán mức ưu tiên cao cho mọi tài nguyên. Nếu mọi request đều được preload hoặc fetchpriority high, trình duyệt mất khả năng phân biệt tài nguyên thật sự quan trọng và băng thông có thể bị phân tán.

## 6. Tối ưu CSS chặn hiển thị

CSS cần thiết để tạo bố cục và kiểu dáng của nội dung đầu tiên phải sẵn sàng sớm. Tuy nhiên, một stylesheet lớn chứa hàng nghìn rule cho toàn bộ website có thể làm chậm render dù trang hiện tại chỉ dùng một phần nhỏ.

### 6.1. Tìm CSS nằm trên đường render

Kiểm tra:

- Stylesheet được liên kết trong head.
- CSS import lồng nhau bằng @import.
- CSS framework hoặc thư viện component lớn.
- Style cho widget chưa xuất hiện ở viewport đầu.
- CSS trùng lặp giữa các bundle.
- CSS được tải qua JavaScript sau khi ứng dụng khởi tạo.

@import có thể tạo chuỗi phụ thuộc vì trình duyệt phải tải stylesheet cha rồi mới phát hiện stylesheet được import. Hạn chế chuỗi import sâu và ưu tiên link stylesheet rõ ràng khi phù hợp.

### 6.2. Trích xuất critical CSS

Critical CSS là phần CSS tối thiểu cần để hiển thị nội dung đầu tiên của một template hoặc route. Có thể đưa phần nhỏ này vào head, sau đó tải stylesheet đầy đủ theo cách phù hợp.

Ví dụ minh họa:

    <style>
      .page-header { display: block; }
      .hero { max-width: 72rem; margin-inline: auto; }
      .hero-title { font-size: clamp(2rem, 4vw, 3.5rem); }
    </style>
    <link rel="stylesheet" href="/assets/site.css">

Critical CSS phải được tạo và kiểm tra theo template. Nếu chỉ inline một phần nhỏ nhưng quên style cho trạng thái responsive, người dùng có thể thấy bố cục nhảy hoặc flash nội dung chưa được định dạng.

Không inline toàn bộ CSS của website vào HTML. Điều đó làm tăng HTML, giảm khả năng cache riêng stylesheet và có thể lặp lại cùng dữ liệu trên mọi trang.

### 6.3. Chia CSS theo route hoặc component

Chỉ tải CSS cần cho route hiện tại khi kiến trúc build hỗ trợ. Các style cho biểu đồ, trình soạn thảo, bản đồ hoặc modal ít dùng có thể tải khi component được gọi.

Tuy nhiên, không nên chia CSS quá nhỏ đến mức mỗi component tạo một request riêng và gây flash không định dạng. Gộp các style có liên quan và giữ CSS cần cho viewport đầu ở đường tải sớm.

### 6.4. Dùng media phù hợp

Stylesheet có media phù hợp có thể không chặn render của media khác. Ví dụ:

    <link rel="stylesheet" href="/assets/print.css" media="print">

Không dùng media="print" như một mẹo để trì hoãn CSS màn hình rồi đổi media bằng JavaScript mà chưa kiểm tra trạng thái không có JavaScript, thứ tự tải và flash layout. Hãy dùng kỹ thuật này chỉ khi hiểu rõ hành vi và có fallback.

### 6.5. Loại CSS không dùng

Các bước thực tế:

1. Dùng coverage hoặc phân tích build để tìm rule không được dùng trên các template.
2. Phân biệt CSS thật sự không dùng với style chỉ xuất hiện sau tương tác.
3. Loại rule lỗi thời hoặc thư viện không còn cần.
4. Chia bundle theo route/component khi phù hợp.
5. Kiểm tra responsive, trạng thái hover/focus, modal và nội dung được render động.

Không xóa CSS chỉ vì một lần kiểm tra không thấy rule được dùng. Các trạng thái mở menu, đăng nhập, giỏ hàng hoặc lỗi form có thể không xuất hiện trong lần tải thử.

## 7. Tối ưu JavaScript chặn parser và main thread

JavaScript có thể làm chậm trang ở hai thời điểm: khi parser phải dừng để tải/thực thi script, và khi script chiếm main thread sau khi trang đã bắt đầu render.

### 7.1. Script đồng bộ

Script thông thường:

    <script src="/assets/app.js"></script>

Khi parser gặp script này, nó có thể dừng phân tích HTML để tải và thực thi JavaScript. Nếu file lớn hoặc phụ thuộc mạng chậm, DOM được tạo chậm hơn.

Không đặt các script không cần cho nội dung đầu tiên theo cách đồng bộ trong head.

### 7.2. defer

    <script src="/assets/app.js" defer></script>

Script defer được tải song song với việc phân tích HTML và thực thi sau khi tài liệu được phân tích xong, theo thứ tự xuất hiện của các script defer. Đây thường là lựa chọn phù hợp cho script ứng dụng cần DOM và cần giữ thứ tự dependency.

### 7.3. async

    <script src="/assets/analytics.js" async></script>

Script async được tải song song và thực thi ngay khi tải xong. Thứ tự giữa nhiều script async không được bảo đảm. Nếu script thực thi trong lúc parser còn hoạt động, nó có thể tạm dừng parser.

Dùng async cho script độc lập không phụ thuộc thứ tự hoặc DOM hoàn chỉnh, chẳng hạn một số script analytics. Không dùng async cho các script có dependency thứ tự rõ ràng nếu chưa thiết kế cơ chế điều phối.

### 7.4. type module

    <script type="module" src="/assets/main.js"></script>

Module script mặc định có hành vi defer. Các module có thể import dependency và trình duyệt tải đồ thị module. Hãy kiểm tra số lượng module, dependency graph và thời điểm thực thi.

### 7.5. Giảm thời gian thực thi

Ngay cả khi script không chặn parser, JavaScript nặng vẫn có thể chiếm main thread. Tối ưu bằng cách:

- Loại code không dùng và thư viện nặng không cần thiết.
- Giảm công việc khởi tạo toàn cục.
- Chia tác vụ dài thành các phần nhỏ.
- Hoãn widget chưa cần cho lần render đầu.
- Tránh tính toán đồng bộ lặp lại trong render.
- Dùng Web Worker cho công việc tính toán phù hợp, không thao tác trực tiếp DOM.
- Tránh chạy nhiều handler và analytics cùng lúc khi trang vừa tải.

Mục tiêu là giảm long task và để trình duyệt có thời gian xử lý input, style, layout và paint.

## 8. Code splitting là gì?

Code splitting là kỹ thuật chia JavaScript thành nhiều chunk thay vì gửi toàn bộ mã ứng dụng trong một bundle duy nhất. Trình duyệt có thể tải chunk cần cho route hoặc chức năng hiện tại và chỉ tải phần khác khi cần.

Ví dụ, một ứng dụng có:

- Trang chủ.
- Trang danh mục.
- Trang chi tiết sản phẩm.
- Trang quản trị.
- Trình chỉnh sửa nội dung.
- Dashboard biểu đồ.

Nếu tất cả mã được gộp vào một bundle, người chỉ xem trang chủ vẫn có thể phải tải mã của dashboard hoặc editor. Code splitting giúp tách phần ít dùng khỏi đường render ban đầu.

### 8.1. Lợi ích

- Giảm JavaScript cần tải cho route đầu tiên.
- Giảm thời gian parse và compile code không cần thiết.
- Giảm công việc khởi tạo component chưa xuất hiện.
- Có thể cache chunk ổn định độc lập với phần thay đổi thường xuyên.
- Tải chức năng nặng khi người dùng thực sự cần.

### 8.2. Giới hạn

Code splitting không tự động làm ứng dụng nhanh hơn. Nó có thể tạo:

- Nhiều request nhỏ và overhead.
- Chuỗi import động nối tiếp.
- Chunk dùng chung bị tải muộn.
- Tải trùng thư viện hoặc code giữa nhiều route.
- Flash nội dung hoặc trạng thái loading kéo dài.
- Lỗi runtime khi chunk cũ bị xóa sau deployment.

Đo hiệu quả trên route thực tế, không chỉ nhìn số lượng chunk sau build.

## 9. Chia code theo route

Route-level splitting thường là điểm bắt đầu dễ hiểu vì người dùng không cần mã của mọi trang trong lần truy cập đầu.

Ví dụ với JavaScript module:

    const routeLoaders = {
      home: () => import("./routes/home.js"),
      products: () => import("./routes/products.js"),
      account: () => import("./routes/account.js")
    };

    async function renderRoute(name, root) {
      const load = routeLoaders[name];
      if (!load) return;
      const route = await load();
      route.render(root);
    }

Khi người dùng mở trang products, ứng dụng tải module của route đó thay vì tải mã của account hoặc các route khác. Cú pháp thực tế phụ thuộc bundler và framework; nhiều framework cung cấp cơ chế lazy route tích hợp.

### 9.1. Giữ shell ban đầu nhỏ

Entry chunk nên chứa những phần thực sự cần để khởi động ứng dụng và render nội dung đầu tiên:

- Router hoặc logic chọn route tối thiểu.
- Layout chung cần cho viewport đầu.
- Component đầu trang cần hiển thị.
- State hoặc runtime thiết yếu.

Đưa dashboard, editor, charting library, bản đồ và các tính năng ít dùng ra khỏi entry chunk nếu chúng không cần cho trang đầu.

### 9.2. Không để route chunk chặn phần nội dung quan trọng khi có thể render trước

Nếu server có thể gửi HTML đầy đủ cho nội dung chính, hãy tận dụng SSR hoặc static rendering để người dùng nhìn thấy nội dung trước khi JavaScript route được tải và hydrate. Không nên để một chunk ứng dụng lớn là điều kiện duy nhất để nội dung chính xuất hiện nếu kiến trúc có thể render HTML trước.

## 10. Chia code theo chức năng và component

Một chức năng nặng có thể được tách khỏi route nếu nó chỉ xuất hiện sau hành động của người dùng.

Ví dụ:

    async function openReportEditor() {
      const editorModule = await import("./features/editor.js");
      editorModule.mountEditor();
    }

Chỉ tải editor khi người dùng mở chế độ chỉnh sửa. Các trường hợp phù hợp:

- Rich text editor.
- Biểu đồ tương tác.
- Bản đồ.
- Bộ lọc nâng cao.
- Modal cấu hình.
- Công cụ xuất báo cáo.
- Widget chat hoặc hỗ trợ.

### 10.1. Điều kiện để lazy-load có lợi

- Chức năng không cần cho nội dung đầu tiên.
- Người dùng chỉ sử dụng một tỷ lệ nhỏ phiên truy cập.
- Chunk đủ lớn để lợi ích tải muộn lớn hơn overhead.
- Giao diện có trạng thái loading và lỗi rõ ràng.
- Việc tải module không tạo chuỗi request dài.

### 10.2. Không lazy-load thành phần thiết yếu

Không trì hoãn logo, heading, điều hướng chính, nội dung sản phẩm chủ đạo hoặc ảnh LCP chỉ vì muốn giảm entry bundle. Nếu thành phần đó cần để hiển thị nội dung đầu tiên, hãy giữ nó trên đường tải sớm hoặc render sẵn từ server.

## 11. Tránh dependency waterfall khi dùng import động

Một lỗi phổ biến là tải chunk thứ hai chỉ sau khi chunk thứ nhất thực thi:

    main.js
      |
      v
    route.js
      |
      v
    chart.js
      |
      v
    chart-data.js

Nếu các dependency này đều cần để hiển thị cùng một nội dung, chuỗi tải tuần tự có thể làm chậm render.

Có thể cải thiện bằng cách:

- Tách dependency có thể tải song song.
- Khai báo import tĩnh cho module thực sự cần ngay.
- Dùng preload/modulepreload khi biết chắc module quan trọng.
- Gộp các module nhỏ có dependency chặt chẽ nếu overhead request lớn.
- Đưa dữ liệu cần thiết vào HTML hoặc tải song song với chunk.
- Tránh chờ một request API xong mới bắt đầu tải mã của component nếu hai việc độc lập.

Ví dụ tải song song:

    const [chartModule, chartData] = await Promise.all([
      import("./chart.js"),
      fetch("/api/chart-data").then(response => response.json())
    ]);

    chartModule.render(chartData);

Chỉ áp dụng khi hai request độc lập. Nếu dữ liệu phụ thuộc vào module hoặc quyền truy cập, cần giữ đúng thứ tự logic.

## 12. Quản lý chunk dùng chung và vendor code

Các route có thể dùng chung thư viện như router, date utility hoặc component UI. Bundler có thể tạo shared chunk để tránh tải trùng.

Hãy kiểm tra:

- Shared chunk có chứa thư viện rất lớn không?
- Một route nhẹ có phải tải toàn bộ vendor chunk chỉ để dùng một hàm nhỏ không?
- Nhiều route có tải lại cùng thư viện do cấu hình split không tốt không?
- Chunk có thay đổi hash quá thường xuyên khiến cache mất hiệu quả không?
- Có thư viện thay thế nhỏ hơn hoặc API native đáp ứng đủ không?

Không tách từng package thành một chunk chỉ vì có thể. Cấu trúc chunk nên cân bằng giữa cache, số request, dependency và khả năng tái sử dụng.

## 13. Dùng preload, prefetch và modulepreload có chủ đích

Các resource hint giúp trình duyệt biết tài nguyên nào nên được tải sớm hoặc có thể tải cho lần điều hướng tiếp theo. Dùng sai có thể làm tranh băng thông với tài nguyên quan trọng hơn.

### 13.1. preload

Preload dùng để phát hiện sớm một tài nguyên quan trọng mà trình duyệt có thể phát hiện muộn từ CSS hoặc JavaScript.

Ví dụ preload font:

    <link
      rel="preload"
      href="/assets/site-regular.woff2"
      as="font"
      type="font/woff2"
      crossorigin
    >

Ví dụ preload ảnh hero khi ảnh thực sự là LCP:

    <link
      rel="preload"
      as="image"
      href="/assets/hero.webp"
      fetchpriority="high"
    >

Chỉ preload tài nguyên chắc chắn được dùng trong trang hiện tại. Preload sai URL, sai định dạng hoặc thiếu crossorigin có thể khiến trình duyệt tải hai lần hoặc không dùng được response đã preload.

### 13.2. prefetch

Prefetch gợi ý tải tài nguyên có thể cần cho điều hướng tương lai. Nó phù hợp khi có khả năng cao người dùng sẽ mở route kế tiếp và còn tài nguyên mạng.

Không dùng prefetch để tải tất cả route hoặc chunk. Trên mạng chậm hoặc thiết bị yếu, việc tải trước quá nhiều có thể tranh băng thông với nội dung hiện tại.

### 13.3. modulepreload

modulepreload giúp trình duyệt tải sớm module JavaScript và các dependency liên quan theo cơ chế module. Dùng khi biết module sẽ cần ngay cho route hiện tại và việc phát hiện tự động đến quá muộn.

Ví dụ:

    <link rel="modulepreload" href="/assets/product-route.js">

Đừng modulepreload mọi chunk trong ứng dụng. Nếu tải cả module của route không được mở, lợi ích code splitting sẽ giảm.

### 13.4. fetchpriority

fetchpriority là gợi ý ưu tiên tương đối cho một số tài nguyên. Ví dụ, ảnh LCP có thể được đánh dấu high nếu trình duyệt không tự nhận ra mức ưu tiên. Không đặt high cho nhiều ảnh và script cùng lúc; hãy giữ tín hiệu này cho tài nguyên quan trọng nhất.

## 14. Tối ưu font trong đường render

Font web thường được phát hiện sau khi CSS được tải và trình duyệt xác định font cần dùng. Nếu font quan trọng đến muộn, văn bản có thể xuất hiện chậm hoặc đổi hình dạng khi font được thay thế.

### 14.1. Chỉ tải font cần dùng

- Chọn WOFF2 khi trình duyệt mục tiêu hỗ trợ.
- Giảm số family và weight.
- Dùng subset theo bảng ký tự khi có thể.
- Không tải mọi weight nếu trang chỉ dùng regular và bold.
- Tránh nhiều font icon khi SVG hoặc icon font nhỏ hơn đáp ứng được.

Với tiếng Việt, cần bảo đảm subset chứa đầy đủ ký tự có dấu và dạng kết hợp cần thiết. Subset thiếu glyph có thể khiến trình duyệt fallback giữa các font và làm giao diện không nhất quán.

### 14.2. font-display

Ví dụ:

    @font-face {
      font-family: "Site Sans";
      src: url("/assets/site-sans.woff2") format("woff2");
      font-display: swap;
    }

swap cho phép hiển thị font thay thế trước rồi đổi sang font web khi tải xong. Điều này giúp chữ xuất hiện sớm, nhưng cần chọn fallback có metric gần với font chính để giảm layout shift.

### 14.3. Preload font quan trọng

Chỉ preload font được dùng trong viewport đầu và có khả năng ảnh hưởng LCP hoặc bố cục. Dùng đúng URL, type và crossorigin. Không preload nhiều biến thể font nếu chúng không cần ngay.

## 15. Ảnh LCP và lazy loading

Ảnh hero hoặc ảnh sản phẩm lớn thường là phần tử LCP. Nếu ảnh này bị lazy-load hoặc chỉ được phát hiện sau khi JavaScript chạy, LCP có thể tăng đáng kể.

### 15.1. Không lazy-load ảnh LCP

Ảnh ở đầu trang và có khả năng là LCP thường nên được phát hiện trực tiếp trong HTML và tải sớm. Ví dụ:

    <img
      src="/assets/hero.webp"
      width="1440"
      height="800"
      fetchpriority="high"
      alt="Sản phẩm chính"
    >

Không đặt loading="lazy" cho ảnh LCP chỉ vì muốn lazy-load tất cả ảnh. Lazy loading phù hợp với ảnh dưới màn hình và các tài nguyên chưa cần ngay.

### 15.2. Đặt kích thước và dùng responsive image

Khai báo width/height hoặc aspect ratio để trình duyệt giữ chỗ trước khi ảnh tải. Dùng srcset và sizes để chọn ảnh phù hợp với viewport và mật độ điểm ảnh.

### 15.3. Dùng định dạng và kích thước phù hợp

WebP hoặc AVIF có thể giảm dung lượng so với định dạng cũ trong nhiều trường hợp. Hãy cân bằng chất lượng, khả năng hỗ trợ và chi phí giải mã. Nén ảnh LCP nhưng không làm giảm chất lượng đến mức ảnh hưởng trải nghiệm hoặc khả năng đọc chi tiết sản phẩm.

### 15.4. Kiểm tra cách phát hiện ảnh

Nếu ảnh được đặt làm background-image trong CSS hoặc URL được tạo bằng JavaScript, trình duyệt có thể phát hiện muộn hơn so với thẻ img trong HTML. Với ảnh nội dung quan trọng, cân nhắc dùng img hoặc preload phù hợp để cải thiện discovery.

## 16. Không để API hoặc hydration trì hoãn nội dung chính

Một ứng dụng client-rendered có thể chỉ gửi một HTML shell rỗng rồi chờ JavaScript tải, gọi API và dựng nội dung. Khi đó, người dùng phải đợi nhiều dependency trước khi nhìn thấy phần chính.

Có thể cải thiện bằng:

- Server-side rendering (SSR) hoặc static generation cho nội dung quan trọng.
- Streaming HTML khi framework hỗ trợ và có lợi ích thực tế.
- Render shell và nội dung có sẵn trước khi dữ liệu phụ trợ hoàn tất.
- Cache dữ liệu ổn định.
- Tải song song JavaScript và API khi độc lập.
- Chỉ hydrate phần tương tác cần thiết nếu kiến trúc hỗ trợ partial hoặc selective hydration.

Không phải mọi trang đều cần SSR. Nếu nội dung phụ thuộc dữ liệu cá nhân hoặc cập nhật theo thời gian thực, cần đánh giá cache, bảo mật và độ mới dữ liệu. Mục tiêu là không bắt người dùng chờ các widget phụ trước khi nhìn thấy nội dung cốt lõi.

## 17. Third-party script và widget

Script bên thứ ba có thể gồm analytics, quảng cáo, chat, video embed, bản đồ, A/B testing và công cụ hỗ trợ. Mỗi script có thể tạo thêm request, cookie, CPU work và thay đổi DOM.

Phân loại:

| Thành phần | Cách xử lý gợi ý |
|---|---|
| Analytics cơ bản | Tải theo chính sách đo lường, thường không cần chặn render. |
| Chat widget | Tải sau tương tác hoặc sau khi nội dung chính ổn định. |
| Video embed | Dùng poster hoặc facade; tải player khi người dùng nhấn phát. |
| Bản đồ tương tác | Hiển thị ảnh hoặc placeholder tĩnh trước, tải SDK khi cần. |
| A/B testing | Giảm nguy cơ layout shift và script chặn hiển thị; đánh giá kỹ tác động. |
| Quảng cáo | Đặt kích thước vùng quảng cáo trước và quản lý tải theo chính sách. |

Không trì hoãn script bắt buộc theo pháp lý hoặc vận hành nếu việc đó làm sai yêu cầu. Hãy phân biệt yêu cầu bắt buộc với widget tiện ích có thể tải sau.

## 18. Ưu tiên công việc theo tác động

Khi có nhiều cơ hội tối ưu, xếp hạng theo mức độ tài nguyên ảnh hưởng đến nội dung đầu tiên, tần suất xuất hiện và chi phí sửa.

| Ưu tiên | Dấu hiệu | Hành động đầu tiên |
|---|---|---|
| Rất cao | Ảnh LCP được phát hiện muộn hoặc bị lazy-load; CSS chính rất lớn; script đồng bộ chặn parser. | Sửa discovery/priority, giảm critical CSS và defer script không cần. |
| Cao | Entry JavaScript lớn, route đầu tải code của nhiều chức năng không dùng. | Route-level code splitting và loại dependency thừa. |
| Cao | Font chính tải muộn hoặc gây đổi layout đáng kể. | Giảm font, preload đúng font và điều chỉnh fallback metrics. |
| Trung bình | Third-party chiếm CPU hoặc mạng nhưng không cần cho nội dung đầu tiên. | Hoãn tải, facade hoặc chỉ tải khi tương tác. |
| Trung bình | CSS/JS của widget dưới màn hình tải ngay. | Tách component và tải theo viewport/tương tác. |
| Thấp hơn | Chunk nhỏ đã cache tốt hoặc tài nguyên hiếm khi được dùng. | Đo thêm trước khi thay đổi. |

Có thể dùng một điểm ưu tiên nội bộ:

    Priority = Impact × Reach × Confidence / Effort

Đây là công cụ sắp xếp công việc, không phải chỉ số chuẩn của Google. Impact là mức cải thiện dự kiến, Reach là số template hoặc phiên bị ảnh hưởng, Confidence là độ chắc chắn của nguyên nhân, Effort là chi phí triển khai.

## 19. Quy trình audit critical render path

**Bước 1 — Chọn template đại diện.** Chọn trang chủ, danh mục, chi tiết sản phẩm, bài viết hoặc landing page có lượng truy cập đáng kể.

**Bước 2 — Thu thập baseline.** Ghi LCP, FCP, INP, CLS, TTFB, kích thước transfer, số request và long task trên lab test lẫn field data.

**Bước 3 — Ghi nhận điều kiện test.** Ghi thiết bị, CPU throttling, mạng, viewport, cache lạnh/nóng, vị trí địa lý và phiên bản build.

**Bước 4 — Đọc waterfall.** Tìm CSS chặn render, script đồng bộ, font phát hiện muộn, ảnh LCP và chuỗi request phụ thuộc.

**Bước 5 — Xác định phần code không cần cho route đầu.** Phân tích bundle và import graph để tìm thư viện hoặc component không được dùng trong màn hình đầu.

**Bước 6 — Chọn thay đổi nhỏ có giả thuyết rõ.** Ví dụ: defer analytics, tách chart editor, preload font chính hoặc bỏ lazy loading ảnh LCP.

**Bước 7 — Kiểm tra chức năng và hình ảnh.** Đảm bảo không flash không định dạng, không mất nội dung, không lỗi hydration và không hỏng điều hướng.

**Bước 8 — Đo lại cùng điều kiện.** So sánh cùng thiết bị, mạng, route và cache mode.

**Bước 9 — Triển khai theo nhóm template.** Không giả định kết quả trên một trang đại diện cho mọi template.

**Bước 10 — Theo dõi field data.** Quan sát dữ liệu người dùng thực qua thời gian đủ dài để tránh kết luận từ dao động ngắn.

## 20. Công cụ kiểm tra

### 20.1. Chrome DevTools Performance

Dùng Performance panel để xem:

- Main-thread activity.
- Long tasks và scripting.
- Style recalculation, layout và paint.
- LCP marker và phần tử LCP.
- Network request và thứ tự phát hiện.

### 20.2. Network panel

Lọc CSS, JS, font và image. Bật cột priority, initiator, size và timing để xác định tài nguyên nào bắt đầu muộn hoặc có dependency sâu.

### 20.3. Lighthouse và PageSpeed Insights

Lighthouse cung cấp lab diagnostics như render-blocking resources, unused CSS/JS, image sizing và main-thread work. PageSpeed Insights kết hợp dữ liệu lab với field data khi có dữ liệu CrUX cho URL hoặc origin.

Không coi một điểm Lighthouse duy nhất là kết quả cuối. Cần đọc từng cơ hội và xác định nó có liên quan đến template và người dùng thực tế không.

### 20.4. Coverage và bundle analyzer

Coverage giúp tìm CSS/JS không được dùng trong phiên test. Bundle analyzer cho thấy module nào chiếm dung lượng, thư viện nào bị đưa vào entry chunk và chunk nào bị lặp.

Coverage có thể đánh dấu code chưa được dùng trong một kịch bản nhưng vẫn cần cho trạng thái khác. Bundle analyzer đo kích thước build, còn hiệu năng thực tế phụ thuộc cache, parse, execute và mạng.

### 20.5. Real User Monitoring và CrUX

Field data cho biết trải nghiệm trên thiết bị, mạng và vị trí thực. Dùng dữ liệu này để xác định nhóm người dùng nào còn gặp vấn đề sau khi lab test đã tốt lên.

## 21. Ví dụ thực hành: trang sản phẩm có entry bundle lớn

Một trang sản phẩm có HTML nhỏ, CSS toàn site và JavaScript entry chứa cả thư viện biểu đồ, editor, bộ lọc nâng cao và chat widget. Người dùng chỉ cần xem tên sản phẩm, ảnh, giá và mô tả, nhưng trình duyệt vẫn tải và parse toàn bộ mã.

### 21.1. Chẩn đoán

- Entry bundle lớn và có nhiều module chỉ dùng ở trang quản trị.
- Chat widget khởi tạo ngay khi trang tải.
- Chart library chỉ cần ở tab phân tích nhưng được import tĩnh.
- Ảnh hero được phát hiện từ JavaScript sau khi app khởi tạo.

### 21.2. Thứ tự xử lý

1. Đưa URL ảnh hero vào HTML và kiểm tra fetch priority.
2. Tách chart library ra khỏi entry chunk và chỉ tải khi mở tab phân tích.
3. Tách editor và bộ lọc nâng cao theo chức năng.
4. Hoãn chat widget cho đến khi người dùng mở hoặc khi trang ổn định.
5. Kiểm tra CSS của tab và widget có thể tải theo component không.
6. Giữ nội dung sản phẩm chính có thể render trước khi các chunk phụ hoàn tất.

### 21.3. Kết quả cần đo

- LCP và thời điểm ảnh hero được phát hiện.
- Kích thước JavaScript transfer cho route sản phẩm.
- Thời gian parse/execute và long task.
- INP sau khi mở tab hoặc tương tác với bộ lọc.
- Số request và thời gian tải sau khi mở chức năng phụ.

Không chỉ đo bundle ban đầu. Cần xác nhận chart hoặc editor vẫn tải đúng khi người dùng yêu cầu.

## 22. Ví dụ thực hành: bài viết bị CSS và font làm chậm

Một template bài viết tải CSS toàn bộ website, nhiều font weight và một thư viện icon lớn. Nội dung văn bản xuất hiện muộn và heading đổi kích thước sau khi font tải.

Hướng xử lý:

1. Tạo critical CSS cho header, tiêu đề, metadata và phần đầu bài.
2. Loại CSS không dùng trên template bài viết.
3. Giảm số font family và weight.
4. Tạo subset font tiếng Việt chính xác.
5. Preload font quan trọng với đúng URL và crossorigin.
6. Chọn fallback font có metric gần để giảm CLS.
7. Chuyển icon cần thiết sang SVG hoặc subset nhỏ nếu phù hợp.
8. Giữ CSS phần nội dung chính sẵn sàng trước khi render.

Đo lại FCP, LCP, CLS, thời gian tải CSS/font và ảnh hưởng trên các trình duyệt mục tiêu.

## 23. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ giảm tổng dung lượng trang | Không xác định tài nguyên nằm trên đường găng. | Phân tích waterfall và dependency. |
| Inline toàn bộ CSS | HTML lớn, mất cache riêng và lặp dữ liệu. | Chỉ inline critical CSS nhỏ. |
| Lazy-load ảnh LCP | Ảnh chính được phát hiện và tải muộn. | Đưa ảnh vào HTML và ưu tiên phù hợp. |
| Dùng async cho mọi script | Thứ tự thực thi không được bảo đảm. | Chọn defer/async theo dependency. |
| Chia JavaScript thành quá nhiều chunk nhỏ | Tăng request và dependency waterfall. | Chia theo route/chức năng có ý nghĩa. |
| Tải mọi chunk bằng preload | Tranh băng thông và làm mất lợi ích split. | Preload chỉ tài nguyên chắc chắn cần sớm. |
| Lazy-load component thiết yếu | Nội dung đầu tiên phải chờ import động. | Giữ phần above-the-fold trong đường tải sớm. |
| Chỉ đo Lighthouse desktop | Bỏ sót trải nghiệm mobile và field data. | Phân tích dữ liệu thực theo thiết bị và mạng. |
| Xóa CSS theo một lần Coverage | Có thể làm hỏng trạng thái chưa được test. | Kiểm tra nhiều route và trạng thái tương tác. |
| Chỉ tối ưu JavaScript, bỏ qua TTFB | Tài nguyên vẫn bắt đầu tải muộn. | Xem cả backend, CDN và cache. |
| Preload font sai URL hoặc thiếu crossorigin | Font có thể bị tải hai lần. | Khớp URL, type và CORS mode. |
| Trì hoãn third-party mà không xét chức năng | Có thể làm hỏng analytics hoặc trải nghiệm bắt buộc. | Phân loại mức cần thiết và kiểm tra consent. |

## 24. Mẫu ghi nhận audit tài nguyên

| Trường | Nội dung cần ghi |
|---|---|
| Template/route | Trang hoặc nhóm trang được kiểm tra. |
| Thiết bị/mạng | Mobile, desktop, CPU và network profile. |
| LCP element | Phần tử tạo LCP và URL tài nguyên nếu có. |
| FCP/LCP/INP/CLS | Baseline và kết quả sau thay đổi. |
| TTFB | Thời gian phản hồi ban đầu. |
| CSS blocking | URL, kích thước, thời gian và initiator. |
| JavaScript | Entry chunk, route chunk, parse/execute và long task. |
| Font | Family, weight, subset, preload và fallback. |
| Image | Kích thước, format, discovery và priority. |
| Third-party | Vendor, chức năng, thời điểm tải và tác động. |
| Dependency | Chuỗi request cần hoàn tất trước render. |
| Thay đổi | Giả thuyết và hành động đã triển khai. |
| Kết quả | Lab, field data và kiểm tra chức năng. |
| Người phụ trách | Chủ sở hữu kỹ thuật và ngày kiểm tra. |

## 25. Danh sách kiểm tra trước và sau tối ưu

- [ ] Đã chọn template và route có tác động thực tế.
- [ ] Đã ghi baseline lab và field data.
- [ ] Đã xác định phần tử LCP và cách trình duyệt phát hiện tài nguyên đó.
- [ ] Đã tìm CSS chặn hiển thị và CSS không dùng.
- [ ] Đã kiểm tra script đồng bộ, defer, async và module.
- [ ] Đã phân biệt network blocking với main-thread blocking.
- [ ] Đã xác định entry bundle và code không cần cho route đầu.
- [ ] Code splitting được chia theo route hoặc chức năng có ý nghĩa.
- [ ] Không tạo dependency waterfall hoặc quá nhiều chunk nhỏ.
- [ ] Preload, prefetch và modulepreload chỉ áp dụng cho tài nguyên phù hợp.
- [ ] Ảnh LCP không bị lazy-load ngoài ý muốn.
- [ ] Font quan trọng được tối ưu, preload đúng và có fallback phù hợp.
- [ ] Third-party không cần thiết được trì hoãn hợp lý.
- [ ] Nội dung chính có thể render trước khi widget phụ hoàn tất.
- [ ] Không phát sinh flash không định dạng, CLS hoặc lỗi hydration.
- [ ] Đã kiểm tra mobile, desktop, cache lạnh và cache nóng.
- [ ] Đã đo lại cùng điều kiện và theo dõi field data sau phát hành.

## 26. Kết luận

Ưu tiên tối ưu critical render path bằng cách tìm đúng tài nguyên và dependency đang trì hoãn nội dung đầu tiên. Hãy đọc waterfall để phân biệt CSS chặn render, JavaScript chặn parser, main-thread work, font tải muộn và ảnh LCP được phát hiện trễ. Giảm CSS và JavaScript cần thiết cho route đầu, dùng defer/async đúng ngữ nghĩa, chia code theo route hoặc chức năng thực sự ít dùng, tránh dependency waterfall và chỉ preload tài nguyên quan trọng. Không lazy-load ảnh LCP hoặc trì hoãn nội dung cốt lõi để đổi lấy bundle ban đầu nhỏ hơn. Sau mỗi thay đổi, kiểm tra chức năng, đo lại trong cùng điều kiện và xác nhận bằng field data. Hiệu quả đến từ việc rút ngắn đường render mà người dùng thực sự phải chờ, không phải từ việc tối đa hóa số chunk hay tối thiểu hóa mọi request.
