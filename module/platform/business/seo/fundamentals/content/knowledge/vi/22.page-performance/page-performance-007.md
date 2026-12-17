# Kiểm soát tài nguyên bên thứ ba và tác vụ chặn luồng chính

Website thường nhúng các tài nguyên do nhà cung cấp bên ngoài vận hành: analytics, quảng cáo, chat, video, bản đồ, A/B testing, widget đánh giá, tag marketing và thư viện tiện ích. Những tích hợp này có thể mang lại chức năng hoặc doanh thu, nhưng mỗi tài nguyên bổ sung đều có thể tạo thêm kết nối mạng, JavaScript cần tải và thực thi, iframe, DOM node, công việc layout và các phụ thuộc mới.

Vấn đề không chỉ là file bên thứ ba tải chậm. JavaScript của bên thứ ba có thể chiếm thời gian trên main thread, khiến trình duyệt chậm hiển thị nội dung quan trọng hoặc phản hồi khi người dùng tương tác. Một script tải bằng async vẫn cần CPU để parse, compile và execute; nếu đoạn thực thi dài, nó vẫn có thể làm giao diện giật hoặc chậm. Iframe quảng cáo, video hoặc chat cũng có thể phát sinh nhiều request và tác vụ nền.

Bài học này hướng dẫn cách kiểm kê, đánh giá và kiểm soát tài nguyên bên thứ ba; hiểu main thread, task và long task; chọn chiến lược tải script/iframe; chia nhỏ công việc JavaScript; đo tác động bằng công cụ lab và dữ liệu người dùng thật; và thiết lập quy trình quản trị tích hợp để duy trì hiệu năng lâu dài.

Sau bài học này, người học có thể:

- Nhận diện tài nguyên bên thứ ba và các chi phí mạng, CPU, bảo mật, quyền riêng tư mà chúng tạo ra.
- Giải thích main thread, task, long task và blocking period.
- Hiểu mối liên hệ giữa third-party JavaScript, LCP, INP, CLS và trải nghiệm trang.
- Phân biệt script đồng bộ, async, defer và tải động.
- Trì hoãn iframe/video/widget không thiết yếu và dùng facade khi phù hợp.
- Sử dụng preconnect, dns-prefetch, cache và self-hosting có cân nhắc.
- Chia nhỏ tác vụ dài, dùng Web Worker và nhường quyền xử lý cho trình duyệt.
- Đo tác động của từng nhà cung cấp bằng DevTools, Lighthouse, PageSpeed Insights, WebPageTest và RUM.
- Thiết lập checklist, ngân sách hiệu năng, chủ sở hữu và quy trình duyệt tích hợp bên thứ ba.

## 1. Tài nguyên bên thứ ba là gì?

Tài nguyên bên thứ ba là script, stylesheet, font, ảnh, iframe, API hoặc nội dung nhúng được tải từ một nhà cung cấp/nguồn gốc bên ngoài website. Tài nguyên có thể nằm trên domain khác, subdomain do nhà cung cấp quản lý hoặc dịch vụ được nhúng qua tag manager.

Ví dụ thường gặp:

| Nhóm | Ví dụ chức năng | Rủi ro hiệu năng |
|---|---|---|
| Analytics | Đo lượt xem, sự kiện, attribution | Script parse/execute, beacon và request nền |
| Quảng cáo | Ad network, ad exchange, pixel | Nhiều request, iframe, auction và layout thay đổi |
| Chat | Live chat, chatbot, hỗ trợ khách hàng | Script khởi tạo lớn, polling, iframe và listener |
| Video | Video player, YouTube/Vimeo embed | Kết nối, player script, poster và nhiều tài nguyên media |
| Bản đồ | Map embed, định vị cửa hàng | JavaScript lớn, tile, font và request API |
| A/B testing | Chọn biến thể và đo kết quả | Có thể trì hoãn hiển thị hoặc thay đổi DOM sớm |
| Social | Nút chia sẻ, feed, đăng nhập | Nhiều script và request phụ thuộc |
| Đánh giá | Review widget, badge, rating | Script, iframe và DOM bổ sung |
| Tag manager | Quản lý pixel và marketing tags | Tải nhiều tag, listener và dependency |
| Font/CDN | Font hoặc thư viện giao diện từ CDN | DNS/TLS, cache, render dependency và rủi ro sẵn sàng |

Không phải mọi tích hợp bên thứ ba đều xấu. Một player video, công cụ thanh toán hoặc hệ thống hỗ trợ khách hàng có thể mang lại giá trị rõ ràng. Mục tiêu là hiểu chi phí thực tế, chỉ tải những gì cần thiết và tránh để tích hợp không quan trọng ảnh hưởng đến nội dung chính.

## 2. Vì sao tài nguyên bên thứ ba có thể làm trang chậm?

Một script hoặc iframe bên ngoài có thể tạo ra nhiều loại chi phí cùng lúc:

1. **DNS và kết nối:** trình duyệt phải phân giải tên miền, thiết lập kết nối và thương lượng TLS.
2. **Tải dữ liệu:** script, CSS, font, ảnh hoặc media tiêu tốn băng thông.
3. **Parse và compile:** JavaScript cần được phân tích cú pháp và biên dịch.
4. **Thực thi:** code có thể chạy trên main thread và chiếm CPU.
5. **Tạo DOM:** widget thêm nhiều node, style và layout work.
6. **Request dây chuyền:** script ban đầu có thể tải thêm thư viện, tracking pixel hoặc iframe.
7. **Tác vụ nền:** analytics, chat và quảng cáo tiếp tục chạy listener, timer hoặc polling.
8. **Độ tin cậy:** máy chủ bên thứ ba lỗi hoặc timeout có thể làm tích hợp không hoạt động.

Một file nhỏ vẫn có thể gây tác động lớn nếu nó kích hoạt nhiều request hoặc thực thi công việc nặng. Ngược lại, một file lớn nhưng được tải sau khi nội dung chính đã sẵn sàng có thể ít ảnh hưởng hơn đến trải nghiệm ban đầu.

### Chuỗi phụ thuộc

~~~text
HTML của website
      |
      v
Tải script bên thứ ba
      |
      v
Script khởi tạo và gọi thư viện phụ
      |
      +------> DNS/TLS đến domain khác
      |
      +------> Tải thêm JS/CSS/font/ảnh
      |
      +------> Tạo iframe hoặc DOM widget
      |
      v
Parse / compile / execute JavaScript
      |
      v
Main-thread work, style, layout, paint
      |
      v
Ảnh hưởng LCP, INP, CLS và độ ổn định
~~~

Đây là lý do cần xem cả waterfall request và Performance trace, không chỉ đo kích thước file đầu tiên.

## 3. Main thread, task và long task

### Main thread là gì?

Main thread là luồng xử lý chính của trang trong trình duyệt. Nó đảm nhiệm phần lớn JavaScript của trang, xử lý sự kiện, phân tích HTML/CSS và nhiều công việc liên quan đến style, layout và rendering. Main thread chỉ xử lý một task tại một thời điểm.

Khi main thread bận, trình duyệt phải chờ trước khi chạy task tiếp theo. Người dùng có thể thấy:

- Nút bấm phản hồi muộn.
- Menu hoặc bộ lọc mở chậm.
- Cuộn trang giật.
- Nội dung xuất hiện trễ.
- Giao diện đứng trong lúc script xử lý dữ liệu.

### Task là gì?

Task là một đơn vị công việc mà trình duyệt đưa vào event loop, chẳng hạn:

- Parse/compile/execute JavaScript.
- Chạy event handler sau click hoặc input.
- Xử lý timer.
- Cập nhật DOM và thực hiện công việc rendering liên quan.
- Chạy analytics hoặc callback do thư viện bên thứ ba đăng ký.

Một hàm lớn gọi nhiều hàm nhỏ vẫn có thể chạy trong cùng một task. Chia code thành nhiều function không tự động chia task; trình duyệt chỉ có cơ hội xử lý input giữa các task khi công việc thực sự nhường lại event loop.

### Long task và blocking period

Một task kéo dài hơn 50 milliseconds được gọi là long task. Phần thời gian vượt quá 50 ms được gọi là blocking period của task.

Ví dụ:

| Thời lượng task | Phần blocking period |
|---:|---:|
| 35 ms | 0 ms |
| 50 ms | 0 ms |
| 80 ms | 30 ms |
| 140 ms | 90 ms |
| 300 ms | 250 ms |

Ngưỡng 50 ms là cách phân loại long task trong công cụ web performance, không phải mục tiêu để mọi task được phép kéo dài đến 49 ms. Task ngắn hơn vẫn có thể làm người dùng cảm thấy chậm nếu nhiều task nối tiếp nhau hoặc được ưu tiên không hợp lý.

### Vì sao bên thứ ba có thể chặn main thread?

Script bên thứ ba chạy trực tiếp trong trang thường dùng chung main thread với code của website. Khi script parse hoặc thực thi công việc nặng, trình duyệt không thể xử lý tương tác khác cho đến khi task kết thúc. Script có thể đến từ analytics, quảng cáo, tag manager, A/B testing hoặc chat.

Script trong iframe chạy trong browsing context riêng, nhưng công việc nặng của iframe vẫn có thể cạnh tranh tài nguyên trình duyệt và gây chậm phản hồi hoặc rớt frame. Có thể dùng Long Tasks attribution để xác định frame nào gây ra tác vụ.

## 4. Tác động đến Core Web Vitals và trải nghiệm trang

Tài nguyên bên thứ ba có thể ảnh hưởng nhiều chỉ số khác nhau:

| Chỉ số | Ý nghĩa | Cách bên thứ ba gây ảnh hưởng |
|---|---|---|
| LCP | Thời gian hiển thị phần tử nội dung lớn nhất | Script chặn render, tranh băng thông, trì hoãn ảnh/heading chính |
| INP | Độ phản hồi của trang trước tương tác | Long task, event listener nặng, xử lý đồng bộ hoặc DOM lớn |
| CLS | Mức dịch chuyển bố cục ngoài dự kiến | Quảng cáo, widget hoặc iframe chèn vào mà không giữ chỗ |
| TBT | Tổng blocking time trong lab | Nhiều long task trong khoảng tải được đo |

Core Web Vitals hiện gồm LCP, INP và CLS. Mốc “tốt” Google khuyến nghị ở phân vị 75 của lượt truy cập là LCP không quá 2,5 giây, INP dưới 200 ms và CLS dưới 0,1. TBT thường được dùng trong kiểm thử lab như chỉ số chẩn đoán; nó không phải Core Web Vital thay thế INP.

### Ảnh hưởng đến LCP

Ví dụ trang sản phẩm cần hiển thị ảnh sản phẩm lớn. Nếu tag quảng cáo hoặc script A/B testing chạy đồng bộ trước khi trình duyệt render nội dung, ảnh LCP có thể xuất hiện muộn. Nếu quảng cáo tải nhiều ảnh và script, chúng cũng có thể tranh băng thông với ảnh chính.

### Ảnh hưởng đến INP

Người dùng nhấn “Thêm vào giỏ hàng”, nhưng main thread đang chạy một tác vụ analytics hoặc quảng cáo kéo dài. Event handler của thao tác phải chờ. Sau đó, code của website còn có thể xử lý DOM và cập nhật giao diện. Tổng thời gian từ tương tác đến lần paint tiếp theo tăng lên.

### Ảnh hưởng đến CLS

Widget chat hoặc quảng cáo được chèn vào đầu trang sau khi nội dung đã hiển thị. Nếu không dành sẵn không gian, nội dung phía dưới bị đẩy xuống. Iframe không có width/height hoặc aspect ratio cũng có thể làm bố cục thay đổi khi tải xong.

### Hiệu năng là một phần của trải nghiệm tổng thể

Google khuyến nghị cải thiện Core Web Vitals cho trải nghiệm người dùng và khả năng thành công trong Search, nhưng điểm tốt không bảo đảm thứ hạng cao. Nội dung hữu ích và mức độ phù hợp với truy vấn vẫn rất quan trọng. Vì vậy, hãy cải thiện hiệu năng theo tác động thực tế đến người dùng và mục tiêu trang.

## 5. Kiểm kê tài nguyên bên thứ ba

Trước khi tối ưu, cần biết website đang tải gì và vì sao. Kiểm kê theo từng template, không chỉ trang chủ.

### Các trường cần ghi nhận

| Trường | Câu hỏi cần trả lời |
|---|---|
| Tên nhà cung cấp | Tài nguyên đến từ vendor hoặc domain nào? |
| Chức năng | Analytics, ads, chat, video, maps hay chức năng khác? |
| Chủ sở hữu nội bộ | Nhóm nào chịu trách nhiệm? |
| Trang sử dụng | Tất cả trang hay chỉ một số template? |
| Thời điểm tải | Ngay khi mở trang, sau consent hay sau tương tác? |
| Số request và bytes | Tạo bao nhiêu request, tải bao nhiêu dữ liệu? |
| CPU time | Parse, compile và execute mất bao lâu? |
| Main-thread impact | Có long task hoặc blocking period không? |
| Ảnh hưởng CWV | Có thay đổi LCP, INP, CLS hoặc TBT không? |
| Fallback | Nếu vendor không phản hồi, trang còn dùng được không? |
| Quyền riêng tư/bảo mật | Dữ liệu nào được chia sẻ và script có quyền gì? |
| Giá trị kinh doanh | Tích hợp có tạo giá trị đủ lớn để duy trì không? |

### Lập danh sách theo domain

Trong DevTools Network, nhóm request theo domain hoặc origin. Tách:

- Domain của website.
- CDN của chính website.
- Vendor analytics và quảng cáo.
- Nền tảng video, bản đồ, chat.
- API và dịch vụ đo lường.

Một tag manager có thể tải nhiều domain phụ; cần kiểm tra request thực tế thay vì chỉ nhìn một script gốc.

### Xác định mức ưu tiên

Có thể phân loại:

- **Thiết yếu:** chức năng cốt lõi của trang, ví dụ thanh toán hoặc xác thực.
- **Quan trọng:** hỗ trợ nội dung hoặc chuyển đổi nhưng có thể tải sau phần chính.
- **Hữu ích:** có giá trị nhưng chỉ cần trên một số trang hoặc sau tương tác.
- **Không cần thiết:** không có người sở hữu, ít dùng, trùng chức năng hoặc không chứng minh được giá trị.

Không để script quảng cáo, pixel cũ hoặc widget thử nghiệm tồn tại vô thời hạn chỉ vì trước đây đã được thêm vào website.

## 6. Chiến lược tải script: đồng bộ, async và defer

### Script đồng bộ mặc định

Khi trình duyệt gặp thẻ script classic không có async hoặc defer, quá trình phân tích HTML bị tạm dừng để tải và thực thi script. Đây là parser-blocking script:

~~~html
<script src="https://vendor.example.com/widget.js"></script>
~~~

Nếu server bên thứ ba phản hồi chậm, HTML parser phải chờ. Nếu script còn thực thi công việc nặng, main thread tiếp tục bận.

Chỉ dùng script đồng bộ khi nó thực sự cần thiết cho quá trình dựng trang và đã được đánh giá kỹ. Không để các tag marketing thông thường chạy đồng bộ trong phần head.

### Async

Thuộc tính async cho phép trình duyệt tải script song song với việc phân tích HTML. Khi file tải xong, quá trình parse có thể bị tạm dừng để script thực thi. Thứ tự thực thi giữa nhiều script async không được bảo đảm.

~~~html
<script async src="https://analytics.example.com/analytics.js"></script>
~~~

Phù hợp với script độc lập, không phụ thuộc thứ tự với script khác, ví dụ một số analytics hoặc tag không cần DOM sẵn sàng.

Lưu ý: async tránh chặn parser trong lúc tải, nhưng không loại bỏ chi phí parse, compile và execute. Nếu script chạy một long task, nó vẫn chặn main thread.

### Defer

Thuộc tính defer cho phép tải script song song với HTML parsing, sau đó thực thi script sau khi tài liệu đã parse xong và trước DOMContentLoaded. Các script classic có defer được thực thi theo thứ tự xuất hiện trong tài liệu.

~~~html
<script defer src="/assets/app.js"></script>
<script defer src="https://vendor.example.com/widget.js"></script>
~~~

Phù hợp với script cần DOM đã được parse và có phụ thuộc thứ tự. Defer không làm cho đoạn code nhẹ hơn; nó chuyển thời điểm thực thi ra sau parse.

### So sánh

| Cách tải | Tải file | Thời điểm thực thi | Thứ tự giữa nhiều script | Rủi ro |
|---|---|---|---|---|
| Đồng bộ | Có thể chặn parse trong lúc tải | Ngay khi parser gặp script | Theo thứ tự tài liệu | Dễ chặn parser |
| async | Song song với parse | Ngay khi tải xong; có thể ngắt parse | Không bảo đảm | Execution vẫn chiếm main thread |
| defer | Song song với parse | Sau khi parse hoàn tất | Giữ thứ tự giữa script defer classic | Có thể trì hoãn code nếu script quá nặng |
| Tải động | Theo thời điểm code yêu cầu | Khi tải xong và được gọi | Do ứng dụng quản lý | Cần xử lý dependency và lỗi tải |

### Module script

Script có type="module" mặc định được defer đối với document parsing. Module có dependency graph và quy tắc tải riêng. Nếu dùng async cho module, thời điểm thực thi có thể thay đổi; cần kiểm tra thứ tự phụ thuộc và tương thích.

### Chọn async hay defer?

- Dùng async cho script độc lập, không phụ thuộc DOM hoặc thứ tự với script khác.
- Dùng defer cho script cần DOM parse xong hoặc cần giữ thứ tự.
- Tải động sau tương tác cho widget không cần trong lần hiển thị đầu.
- Tránh async cho thư viện thiết yếu nếu code khác phụ thuộc vào nó.
- Kiểm tra tài liệu vendor; một số script có thể không hoạt động đúng khi thay đổi cách tải.

## 7. Tải động và trì hoãn script không thiết yếu

Một số tích hợp chỉ cần khi người dùng thực sự dùng chức năng. Ví dụ, chat có thể tải khi người dùng nhấn biểu tượng hỗ trợ; video player có thể tải khi người dùng nhấn Play.

### Tải khi tương tác

Ví dụ:

~~~html
<button id="load-chat" type="button">Mở hỗ trợ trực tuyến</button>
<div id="chat-container"></div>

<script>
  const button = document.querySelector("#load-chat");
  let chatLoaded = false;

  button.addEventListener("click", async () => {
    if (chatLoaded) return;
    chatLoaded = true;

    const script = document.createElement("script");
    script.src = "https://chat.example.com/widget.js";
    script.async = true;
    script.onload = () => window.ChatWidget?.open?.();
    script.onerror = () => {
      chatLoaded = false;
      button.textContent = "Thử mở hỗ trợ lại";
    };
    document.head.appendChild(script);
  });
</script>
~~~

Đây là ví dụ minh họa. API khởi tạo thực tế phụ thuộc vendor. Cần bảo đảm nút vẫn có hành vi fallback nếu script không tải được.

### Tải sau nội dung quan trọng

Có thể chờ nội dung chính hiển thị hoặc chờ một mốc hợp lý trước khi tải analytics, chat hoặc widget phụ. Không trì hoãn quá lâu đến mức mất sự kiện đo lường quan trọng hoặc khiến chức năng mà người dùng kỳ vọng không hoạt động.

### requestIdleCallback

requestIdleCallback có thể dùng cho công việc ưu tiên thấp khi trình duyệt có thời gian rảnh. Nó không phù hợp cho nội dung hoặc tương tác quan trọng cần xuất hiện đúng thời điểm. Cần có timeout hoặc fallback vì callback có thể bị trì hoãn.

## 8. Kiểm soát iframe, video và widget nhúng

Iframe có thể tải một trang con hoàn chỉnh với script, CSS, ảnh, font và nhiều request riêng. Một số embed video hoặc quảng cáo nặng hơn nhiều so với placeholder ban đầu.

### Lazy load iframe dưới màn hình đầu tiên

Với iframe không nằm trong vùng nhìn thấy ban đầu, có thể dùng:

~~~html
<iframe
  src="https://video.example.com/embed/abc123"
  title="Video hướng dẫn thay lõi lọc"
  width="560"
  height="315"
  loading="lazy"
  allowfullscreen>
</iframe>
~~~

Không lazy load iframe thiết yếu nằm trong vùng nhìn thấy đầu tiên nếu nó là nội dung chính hoặc ảnh hưởng trực tiếp đến LCP. Luôn cung cấp title mô tả và kích thước hoặc aspect ratio để giữ chỗ.

### Dùng facade cho video hoặc bản đồ

Facade là một placeholder nhẹ trông giống phần nhúng thật, ví dụ ảnh thumbnail với nút Play. Chỉ khi người dùng nhấn mới tải player hoặc map SDK.

Quy trình:

1. Hiển thị thumbnail hoặc ảnh tĩnh do website kiểm soát.
2. Dành sẵn kích thước/aspect ratio của embed.
3. Có nút Play hoặc “Tải bản đồ”.
4. Khi người dùng kích hoạt, thay placeholder bằng iframe/player thật.
5. Nếu vendor lỗi, vẫn hiển thị liên kết mở nội dung ở tab mới.

Facade đặc biệt hữu ích khi trang có nhiều video hoặc bản đồ nhưng chỉ một nội dung được người dùng mở.

### Giữ bố cục ổn định

Đặt width/height hoặc CSS aspect-ratio cho iframe:

~~~css
.video-frame {
  width: 100%;
  aspect-ratio: 16 / 9;
  border: 0;
}
~~~

Không chờ iframe tải xong mới quyết định kích thước. Nếu không dành chỗ, widget có thể đẩy nội dung và gây CLS.

### Sandbox và quyền iframe

Khi phù hợp, dùng thuộc tính sandbox và chỉ cấp quyền cần thiết. Ví dụ:

~~~html
<iframe
  src="https://widget.example.com/"
  title="Widget hỗ trợ"
  sandbox="allow-scripts allow-forms"
  loading="lazy">
</iframe>
~~~

Không thêm quyền rộng hơn nhu cầu. Một số widget cần allow-same-origin, popup hoặc quyền media; hãy kiểm tra tài liệu vendor và đánh giá rủi ro trước khi cấp.

## 9. Resource hints, kết nối và cache

### DNS-prefetch

dns-prefetch gợi ý trình duyệt phân giải DNS sớm cho domain có thể cần dùng:

~~~html
<link rel="dns-prefetch" href="//analytics.example.com">
~~~

Nó chỉ giải quyết bước DNS; không thiết lập đầy đủ kết nối TCP/TLS.

### Preconnect

preconnect gợi ý trình duyệt chuẩn bị kết nối đến origin, gồm DNS và các bước kết nối cần thiết:

~~~html
<link rel="preconnect" href="https://cdn.vendor.example" crossorigin>
~~~

Dùng cho một số ít origin thật sự quan trọng và sẽ được sử dụng sớm. Không preconnect đến hàng chục domain bên thứ ba; kết nối sớm cũng tiêu tốn tài nguyên và có thể cạnh tranh với origin quan trọng của website.

### Preload

Preload dành cho tài nguyên mà trang chắc chắn cần sớm, chẳng hạn font hoặc ảnh LCP. Không preload mọi script bên thứ ba. Nếu tải script marketing quá sớm, nó có thể tranh băng thông với CSS, font hoặc ảnh chính.

### Cache và compression

Kiểm tra cache headers, Brotli/Gzip và chính sách cache của vendor. Tuy nhiên, cache script bên thứ ba không phải lúc nào cũng do website kiểm soát. Nếu tự host script, đội ngũ phải chịu trách nhiệm cập nhật bản mới, vá lỗi và đảm bảo tương thích.

### Self-hosting có đánh đổi

Tự host script có thể giảm DNS/TLS đến vendor và cho phép kiểm soát cache tốt hơn. Nhưng nếu script cần cập nhật thường xuyên, self-host có thể khiến website chạy phiên bản cũ và bỏ lỡ bản vá bảo mật hoặc thay đổi API. Chỉ self-host khi có quy trình cập nhật và trách nhiệm rõ ràng.

## 10. Quản trị tag manager và script marketing

Tag manager giúp nhóm marketing quản lý tag mà không phải sửa code mỗi lần. Tuy nhiên, nó có thể trở thành nơi tích tụ script không cần thiết.

### Quy tắc quản trị

- Mỗi tag cần có mục đích, owner và người phê duyệt.
- Ghi rõ trang nào và sự kiện nào kích hoạt tag.
- Xóa tag trùng lặp hoặc không còn sử dụng.
- Không cho phép mọi thành viên có quyền publish.
- Đánh giá script mới bằng lab test trước khi triển khai rộng.
- Theo dõi thay đổi sau mỗi lần publish container.
- Có quy trình rollback khi tag gây lỗi.

### Consent và quyền riêng tư

Một số script chỉ được tải sau khi người dùng đưa ra lựa chọn consent theo chính sách áp dụng. Consent manager cũng là script bên thứ ba và có thể ảnh hưởng render. Cần:

- Hiển thị nội dung chính và thông tin cần thiết mà không chờ các tag marketing không thiết yếu.
- Không tải pixel hoặc cookie trước thời điểm được phép theo chính sách.
- Tránh để consent banner chặn nội dung hoặc gây layout shift.
- Dành sẵn không gian cho banner nếu nó xuất hiện.
- Kiểm tra trang trong trạng thái chưa consent và đã consent.

Hiệu năng không phải lý do để bỏ qua yêu cầu bảo mật hoặc quyền riêng tư.

## 11. Chia nhỏ long task và nhường quyền cho main thread

### Vì sao chia nhỏ task?

JavaScript dùng mô hình run-to-completion: một task chạy đến khi kết thúc. Nếu một hàm xử lý 10.000 phần tử trong một vòng lặp kéo dài 300 ms, browser không thể xử lý tương tác ở giữa task đó.

Chia công việc thành nhiều task nhỏ cho phép browser xử lý click, paint hoặc công việc ưu tiên cao giữa các phần.

### Ví dụ: chia lô và yield

~~~javascript
async function processItems(items) {
  let lastYield = performance.now();

  for (const item of items) {
    processOneItem(item);

    if (performance.now() - lastYield > 50) {
      if ("scheduler" in window && "yield" in scheduler) {
        await scheduler.yield();
      } else {
        await new Promise((resolve) => setTimeout(resolve, 0));
      }
      lastYield = performance.now();
    }
  }
}
~~~

Ví dụ dùng scheduler.yield khi trình duyệt hỗ trợ và fallback sang setTimeout. Mốc 50 ms chỉ là ngưỡng minh họa để tránh task quá dài; cần đo và điều chỉnh theo thiết bị, công việc và mục tiêu phản hồi.

Lưu ý:

- Chỉ chia nhỏ khi công việc có thể tách mà vẫn giữ đúng thứ tự và tính nhất quán.
- Không dùng setTimeout lồng nhau vô hạn vì timer có thể bị áp dụng độ trễ tối thiểu.
- Không yield quá thường xuyên nếu overhead của việc chuyển task lớn hơn công việc.
- Ưu tiên cập nhật giao diện thiết yếu trước công việc nền.

### requestAnimationFrame

requestAnimationFrame phù hợp để lên lịch cập nhật hình ảnh trước lần paint tiếp theo. Không đưa một phép tính nặng vào callback rồi kỳ vọng nó không chặn main thread. Callback vẫn chạy trên main thread và có thể tạo long task.

### requestIdleCallback

Dùng cho công việc nền ít ưu tiên, chẳng hạn chuẩn bị dữ liệu phụ hoặc ghi nhận không quan trọng. Cần fallback và timeout để công việc không bị bỏ đói. Không đặt nội dung chính, phản hồi thao tác hoặc logic thiết yếu vào idle callback.

## 12. Dùng Web Worker cho tính toán nặng

Web Worker chạy JavaScript trong luồng riêng, phù hợp với phép tính CPU-intensive không cần thao tác trực tiếp DOM. Ví dụ:

- Tính toán dữ liệu lớn.
- Phân tích file hoặc dữ liệu.
- Chuẩn hóa dữ liệu trước khi render.
- Mã hóa/giải mã hoặc xử lý dữ liệu theo lô.

### Ví dụ tạo worker

File main.js:

~~~javascript
const worker = new Worker("/workers/search-index.js");

worker.postMessage({
  type: "BUILD_INDEX",
  records: productRecords
});

worker.addEventListener("message", (event) => {
  if (event.data.type === "INDEX_READY") {
    renderSearchResults(event.data.index);
  }
});
~~~

File search-index.js:

~~~javascript
self.addEventListener("message", (event) => {
  if (event.data.type !== "BUILD_INDEX") return;

  const index = buildSearchIndex(event.data.records);

  self.postMessage({
    type: "INDEX_READY",
    index
  });
});
~~~

Worker không thể truy cập DOM của document. Việc gửi dữ liệu lớn qua postMessage có thể tạo chi phí clone/serialization; cân nhắc Transferable Objects hoặc SharedArrayBuffer khi phù hợp và được phép.

Không chuyển mọi công việc sang worker một cách máy móc. Worker phù hợp với tính toán độc lập; DOM updates và phần lớn UI rendering vẫn thuộc main thread.

## 13. Giảm công việc JavaScript trên main thread

Ngoài việc chia nhỏ task, hãy giảm tổng lượng công việc cần thực hiện.

### Loại bỏ JavaScript không dùng

- Xóa thư viện trùng lặp.
- Tree-shake và loại dead code.
- Chỉ import phần chức năng cần thiết.
- Tránh tải toàn bộ SDK nếu chỉ dùng một tính năng nhỏ.
- Không tải script marketing trên mọi template nếu chỉ một số trang cần.

### Code splitting

Chia bundle theo route hoặc chức năng. Chỉ tải code của bộ lọc nâng cao, chat, bản đồ hoặc modal khi người dùng cần. Tránh tạo quá nhiều chunk nhỏ khiến request overhead tăng mạnh.

### Giảm DOM và cập nhật DOM theo lô

Widget bên thứ ba có thể thêm hàng trăm node. DOM quá lớn làm tăng style recalculation, layout và paint. Hãy:

- Chỉ render những phần tử cần thiết.
- Dùng list virtualization cho danh sách dài.
- Gộp thay đổi DOM.
- Tránh đọc layout xen kẽ với ghi style.
- Hạn chế selector CSS quá phức tạp.

### Tránh layout thrashing

Ví dụ không tốt:

~~~javascript
for (const item of items) {
  item.style.width = container.offsetWidth + "px";
}
~~~

Đọc offsetWidth trong vòng lặp sau các thao tác ghi có thể khiến trình duyệt phải tính layout lặp lại. Tốt hơn là đọc giá trị một lần, sau đó áp dụng:

~~~javascript
const width = container.offsetWidth;

for (const item of items) {
  item.style.width = width + "px";
}
~~~

### Tối ưu event handler

- Debounce tìm kiếm khi người dùng nhập liên tục.
- Throttle các sự kiện cần cập nhật định kỳ.
- Dùng passive listener cho scroll/touch khi handler không gọi preventDefault.
- Không thực hiện phép tính nặng trong click handler.
- Cập nhật phản hồi giao diện nhanh rồi xử lý phần phụ sau đó.

## 14. Bảo vệ website khi tải code bên thứ ba

Tài nguyên bên thứ ba không chỉ là vấn đề tốc độ. Script được nhúng có thể chạy trong ngữ cảnh trang, đọc hoặc sửa DOM, gửi dữ liệu và làm thay đổi hành vi.

### Content Security Policy (CSP)

CSP giúp giới hạn nguồn script, frame, style và các loại tài nguyên được phép tải. Ví dụ:

~~~http
Content-Security-Policy: script-src 'self' https://analytics.example.com
~~~

Cấu hình thực tế cần tính đến nonce/hash, inline script, report-only và các domain phụ thuộc. Không sao chép một CSP đơn giản vào production khi chưa kiểm thử vì có thể chặn script thiết yếu.

### Subresource Integrity (SRI)

SRI cho phép trình duyệt kiểm tra nội dung file script/style bên ngoài có khớp hash đã khai báo hay không:

~~~html
<script
  src="https://cdn.example.com/library-1.2.0.min.js"
  integrity="sha384-BASE64_HASH"
  crossorigin="anonymous">
</script>
~~~

SRI phù hợp hơn với file versioned, nội dung không thay đổi tùy request. Với script vendor thay đổi thường xuyên hoặc được cá nhân hóa theo request, cần kiểm tra khả năng áp dụng.

### Iframe sandbox và Permissions Policy

Giới hạn quyền của iframe theo chức năng thực sự cần. Không cấp camera, microphone, geolocation, popup hoặc top navigation nếu widget không cần các quyền đó.

### Kiểm tra cập nhật vendor

Vendor có thể thay đổi script mà không cần website triển khai lại. Hãy theo dõi phiên bản, thay đổi hành vi và cảnh báo bảo mật. Một script chạy tốt hôm nay có thể phát sinh request hoặc tác vụ mới sau lần cập nhật của nhà cung cấp.

## 15. Đo lường tác động của bên thứ ba

Đo lường cần trả lời hai câu hỏi:

1. Tài nguyên nào đang tốn nhiều thời gian hoặc tài nguyên?
2. Nếu bỏ, trì hoãn hoặc thay thế tài nguyên đó, trải nghiệm thay đổi ra sao?

### Chrome DevTools Network

Trong tab Network:

- Bật Disable cache khi cần kiểm tra tải mới.
- Dùng throttling để mô phỏng mạng chậm.
- Nhóm theo Domain để thấy nguồn request.
- Sắp xếp theo Size, Time và Waterfall.
- Lọc JS, CSS, Fetch/XHR, Img và Other.
- Xác định script gốc nào tạo ra request phụ.

### Chrome DevTools Performance

Ghi lại quá trình tải và tương tác:

1. Mở Performance.
2. Record rồi tải lại trang hoặc thực hiện tương tác.
3. Xem Main track và các task dài.
4. Chọn task để xem call stack và Bottom-up.
5. Xác định script hoặc frame đóng góp nhiều CPU time.
6. Nhóm theo product/domain khi công cụ hỗ trợ.

### Lighthouse và PageSpeed Insights

Lighthouse giúp phát hiện JavaScript parse/compile/evaluation tốn kém, payload lớn và các vấn đề hiệu năng trong môi trường lab. PageSpeed Insights kết hợp dữ liệu lab và field khi có dữ liệu CrUX phù hợp.

### WebPageTest

Waterfall và domain breakdown giúp xác định tỷ lệ request/bytes từ từng domain. Có thể chạy thử với một số domain bị block, sau đó so sánh filmstrip và kết quả. Tính năng mô phỏng timeout hoặc failure giúp kiểm tra website khi vendor chậm hoặc ngừng hoạt động.

### A/B test có kiểm soát

Để xác định giá trị của một tích hợp:

1. Ghi baseline với tích hợp đang bật.
2. Chặn riêng domain hoặc script trong môi trường thử nghiệm.
3. Chạy lại cùng URL, cùng thiết bị và cùng điều kiện mạng/CPU.
4. So sánh LCP, INP, CLS, TBT, bytes và request count.
5. Kiểm tra chức năng hoặc conversion bị mất khi block.
6. Chạy thử nghiệm có phân nhóm người dùng nếu cần xác nhận tác động kinh doanh.

Chạy ít nhất vài lần trong điều kiện tương đương vì bên thứ ba có thể tải thêm tài nguyên khác nhau giữa các lần đo.

## 16. RUM và theo dõi long task trong thực tế

Lab test hữu ích để tái hiện lỗi, nhưng dữ liệu người dùng thật (Real User Monitoring - RUM) cho biết trang hoạt động ra sao trên nhiều thiết bị, mạng và khu vực.

### PerformanceObserver cho long task

Có thể quan sát longtask entry trên trình duyệt hỗ trợ:

~~~javascript
if (
  "PerformanceObserver" in window &&
  PerformanceObserver.supportedEntryTypes?.includes("longtask")
) {
  const observer = new PerformanceObserver((list) => {
    for (const entry of list.getEntries()) {
      reportLongTask({
        duration: entry.duration,
        startTime: entry.startTime,
        attribution: entry.attribution
      });
    }
  });

  observer.observe({ type: "longtask", buffered: true });
}
~~~

Attribution có thể giúp nhận diện frame hoặc container liên quan đến long task, ví dụ iframe bên thứ ba. Khả năng hỗ trợ và mức chi tiết phụ thuộc trình duyệt; cần có fallback và không coi đây là dữ liệu đầy đủ trên mọi thiết bị.

### Gắn attribution với vendor

Khi gửi RUM, có thể ghi:

- Page template và route.
- Device class và connection type nếu có.
- Long task duration.
- Attribution containerSrc hoặc frame context khi có.
- INP và tương tác liên quan.
- Phiên bản release và trạng thái consent.

Không gửi dữ liệu cá nhân hoặc nội dung nhạy cảm trong telemetry. Giảm sample rate hoặc gom nhóm khi volume lớn.

### Theo dõi ở phân vị 75

Core Web Vitals được đánh giá theo phân vị 75 của lượt truy cập thực tế. Đừng chỉ nhìn trung bình vì một nhóm người dùng thiết bị yếu hoặc mạng chậm có thể có trải nghiệm kém dù average tốt.

Theo dõi riêng mobile và desktop, page template và nhóm URL có cùng kiểu tích hợp. Dữ liệu field giúp ưu tiên vấn đề phổ biến; lab giúp tìm nguyên nhân cụ thể.

## 17. Quy trình tối ưu một tích hợp bên thứ ba

Có thể áp dụng quy trình sau cho từng vendor:

1. **Kiểm kê:** xác định script, iframe, domain, template và owner.
2. **Xác định giá trị:** tích hợp giải quyết vấn đề gì và có số liệu sử dụng không?
3. **Đo baseline:** request count, bytes, CPU time, long tasks, LCP/INP/CLS.
4. **Phân tích phụ thuộc:** script có cần DOM, thứ tự, cookie hoặc consent không?
5. **Thử phương án:** remove, async/defer, dynamic load, lazy iframe, facade, worker hoặc thay thế.
6. **Kiểm tra chức năng:** analytics, conversion, thanh toán, chat và trải nghiệm vẫn hoạt động.
7. **So sánh kết quả:** lab test nhiều lần và field data khi có đủ mẫu.
8. **Triển khai theo đợt:** canary hoặc một nhóm template trước.
9. **Giám sát:** CWV, lỗi JS, vendor availability, conversion và bảo mật.
10. **Duyệt lại định kỳ:** xóa tích hợp không còn owner hoặc không còn giá trị.

### Bảng quyết định

| Tình trạng | Hướng xử lý ưu tiên |
|---|---|
| Script không còn được sử dụng | Gỡ bỏ |
| Script độc lập nhưng chạy quá sớm | Dùng async hoặc tải sau |
| Script cần DOM đã sẵn sàng | Dùng defer hoặc tải sau DOM parse |
| Widget chỉ dùng sau click | Tải khi người dùng kích hoạt |
| Video/map ở dưới màn hình đầu tiên | Lazy load hoặc facade |
| Script CPU nặng nhưng cần thiết | Giảm code, chia task hoặc chuyển tính toán sang worker |
| Vendor lỗi làm hỏng trang | Cách ly bằng iframe/fallback và không chờ vendor để hiển thị nội dung chính |
| Tag manager có nhiều tag thừa | Audit, xóa tag và giới hạn quyền publish |

## 18. Ví dụ thực hành: trang sản phẩm có chat, analytics và video

Một trang sản phẩm có:

- Analytics được tải ngay trong head.
- Hai tag quảng cáo qua tag manager.
- Widget chat tự động tải iframe ngay khi trang mở.
- Video sản phẩm tải player dù người dùng chưa nhấn Play.
- Script lọc biến thể và cập nhật giá.

Trong Performance trace, nhóm phát triển thấy:

- Script quảng cáo tạo nhiều request và một số long task.
- Chat widget thêm iframe và listener dù người dùng chưa mở chat.
- Video player tải JavaScript và ảnh thumbnail lớn.
- Tác vụ cập nhật biến thể chạy cùng một task với nhiều phép tính không cần thiết.

### Bước 1: Phân loại

| Thành phần | Giá trị | Mức cần thiết khi tải trang |
|---|---|---|
| Analytics | Đo hành vi | Cần đo sớm nhưng có thể tải bất đồng bộ |
| Tag quảng cáo | Attribution/marketing | Chỉ tải theo consent và chính sách |
| Chat | Hỗ trợ khách hàng | Không cần trước khi người dùng mở |
| Video | Giải thích sản phẩm | Thumbnail có thể hiển thị trước; player tải khi Play |
| Bộ chọn biến thể | Chức năng mua hàng | Cần hoạt động nhanh và không bị script khác chặn |

### Bước 2: Điều chỉnh

- Chuyển analytics sang async theo hướng dẫn vendor và xác minh không mất dữ liệu cần thiết.
- Xóa tag trùng, chỉ kích hoạt quảng cáo theo điều kiện consent.
- Chỉ tải chat khi người dùng nhấn nút hỗ trợ.
- Thay iframe video bằng facade thumbnail có aspect ratio cố định.
- Chia nhỏ công việc xử lý biến thể nếu tạo long task; ưu tiên phản hồi UI trước phần tính toán phụ.

### Bước 3: Kiểm thử

- So sánh waterfall và CPU time trước/sau.
- Block từng domain để xác nhận tác động riêng.
- Kiểm tra chức năng mua hàng và analytics.
- Đo INP khi người dùng đổi biến thể và nhấn thêm giỏ.
- Đo LCP trên mobile và CLS khi chat/video xuất hiện.
- Theo dõi RUM sau khi triển khai.

Không nên gỡ bỏ một tích hợp có giá trị chỉ dựa trên một lần đo lab. Cần cân bằng lợi ích kinh doanh, trải nghiệm và chi phí kỹ thuật bằng dữ liệu.

## 19. Checklist kiểm soát và các sai lầm thường gặp

### Checklist trước khi thêm vendor

- [ ] Có mục đích và owner rõ ràng.
- [ ] Đã xác định trang/template cần tích hợp.
- [ ] Đã đánh giá privacy, security và consent.
- [ ] Đã đo chi phí request, bytes và CPU.
- [ ] Đã chọn async, defer, dynamic load hoặc iframe phù hợp.
- [ ] Đã có fallback nếu vendor lỗi.
- [ ] Đã giữ chỗ layout cho iframe/widget.
- [ ] Đã kiểm tra trên mobile và CPU/network chậm.
- [ ] Đã có cách rollback và giám sát sau triển khai.

### Checklist tối ưu main thread

- [ ] Xác định long task và call stack.
- [ ] Giảm hoặc loại bỏ code không cần.
- [ ] Chia nhỏ task dài và yield hợp lý.
- [ ] Chuyển tính toán độc lập sang Web Worker khi phù hợp.
- [ ] Giảm DOM và tránh layout thrashing.
- [ ] Tối ưu event handlers và listener.
- [ ] Kiểm tra INP và tương tác quan trọng bằng RUM.

### Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm phù hợp |
|---|---|---|
| Cho rằng async loại bỏ mọi tác động | Script vẫn parse/execute trên main thread | Đo CPU time và long task; trì hoãn hoặc giảm code |
| Tải mọi vendor ngay khi mở trang | Tranh mạng và CPU với nội dung chính | Chỉ tải khi cần, theo consent hoặc tương tác |
| Dùng defer cho mọi script mà không kiểm tra dependency | Code có thể chạy sai thứ tự hoặc thiếu dependency | Chọn async/defer theo quan hệ giữa các script |
| Lazy load video ở vùng LCP | Nội dung chính xuất hiện muộn | Không lazy load tài nguyên thiết yếu above-the-fold |
| Iframe không có kích thước | Layout shift khi tải xong | Đặt width/height hoặc aspect ratio |
| Chia code thành nhiều function nhưng không yield | Vẫn là một task dài | Tách thành task riêng bằng yield |
| Dùng Web Worker cho thao tác DOM | Worker không truy cập DOM document | Chỉ chuyển tính toán độc lập |
| Preconnect đến quá nhiều domain | Lãng phí kết nối và tài nguyên | Chỉ preconnect origin quan trọng, dùng sớm |
| Self-host script nhưng không cập nhật | Bỏ lỡ bản vá và thay đổi vendor | Có quy trình version, cập nhật và bảo mật |
| Tag manager không có owner | Tag tích tụ và tăng rủi ro | Giới hạn quyền, audit và rollback |
| Chỉ đo trên máy desktop mạnh | Bỏ qua thiết bị yếu và mạng chậm | CPU/network throttling và field data |
| Chỉ nhìn Lighthouse score | Không hiểu vendor nào gây ra vấn đề | Kết hợp waterfall, Performance trace, RUM và test block |

## 20. Bài tập tự kiểm tra

Một website thương mại điện tử có các kết quả đo trên mobile:

- Trang tải 14 script bên thứ ba từ 8 domain.
- Analytics và hai tag quảng cáo cùng tải trong head.
- Chat widget tự khởi tạo iframe ngay khi trang mở.
- Video sản phẩm tải player dù người dùng chưa nhấn Play.
- Performance trace có task 180 ms do một script marketing.
- Người dùng nhấn nút chọn màu nhưng phản hồi bị trễ.
- Chat widget xuất hiện sau nội dung và đẩy phần đánh giá xuống.

Hãy tự trả lời:

1. Những tích hợp nào cần được kiểm tra đầu tiên và vì sao?
2. Vì sao đổi script marketing sang async chưa chắc giải quyết long task 180 ms?
3. Nên tải chat và video theo chiến lược nào?
4. Cần làm gì để tránh CLS khi chat hoặc video xuất hiện?
5. Khi nào nên dùng Web Worker và khi nào nên chia nhỏ task trên main thread?
6. Những công cụ và dữ liệu nào cần dùng để xác nhận cải thiện?

**Gợi ý đối chiếu:** Ưu tiên script marketing gây long task và các widget tải trước khi người dùng cần. Async giúp tải song song với HTML parse nhưng không loại bỏ chi phí thực thi; cần giảm code, trì hoãn hoặc chia nhỏ công việc. Chat nên tải khi người dùng mở; video có thể dùng facade và tải player khi nhấn Play. Dành sẵn không gian cho widget và iframe bằng width/height hoặc aspect ratio. Web Worker phù hợp với tính toán độc lập không cần DOM; công việc cần cập nhật giao diện nên chia thành các task nhỏ và yield. Đo bằng Network waterfall, Performance trace, Lighthouse/PageSpeed Insights, request blocking, WebPageTest và RUM/INP/CLS sau triển khai.

## 21. Ghi nhớ

- Tài nguyên bên thứ ba có thể tạo thêm request, bytes, JavaScript, iframe, DOM và rủi ro bảo mật/quyền riêng tư.
- Main thread chỉ xử lý một task tại một thời điểm; task trên 50 ms được phân loại là long task.
- Async và defer tránh chặn HTML parser trong lúc tải, nhưng không loại bỏ chi phí thực thi JavaScript.
- Dùng tải động, consent-aware loading, lazy iframe và facade cho chức năng chưa cần ngay.
- Dành sẵn không gian cho quảng cáo, video và widget để hạn chế CLS.
- Chia nhỏ long task, yield cho trình duyệt và dùng Web Worker cho tính toán độc lập.
- Theo dõi LCP, INP và CLS; TBT là chỉ số lab hữu ích nhưng không phải Core Web Vital.
- Đo từng vendor bằng Network, Performance, Lighthouse, WebPageTest và RUM.
- Mỗi tích hợp cần owner, mục đích, chính sách bảo mật và fallback.
- Chỉ giữ tài nguyên bên thứ ba khi giá trị của nó tương xứng với chi phí và rủi ro.

## Tài liệu tham khảo

Các tài liệu dưới đây là hướng dẫn chính thức từ Google/web.dev và Chrome. Hỗ trợ API trình duyệt có thể thay đổi; kiểm tra Baseline và tài liệu hiện hành trước khi triển khai:

1. [web.dev: Load Third-Party JavaScript](https://web.dev/articles/optimizing-content-efficiency-loading-third-party-javascript) — rủi ro, đo lường, async/defer, resource hints, iframe, lazy loading, tag manager và bảo mật.
2. [web.dev: Optimize Long Tasks](https://web.dev/articles/optimize-long-tasks) — main thread, long task trên 50 ms, blocking period, yielding và scheduler.yield().
3. [web.dev: Third-Party JavaScript Performance](https://web.dev/articles/third-party-javascript) — tác động của script bên thứ ba và cách đánh giá.
4. [Google Search Central: Understanding Core Web Vitals and Google Search Results](https://developers.google.com/search/docs/appearance/core-web-vitals) — định nghĩa và ngưỡng LCP, INP, CLS.
5. [web.dev: Optimize INP](https://web.dev/articles/optimize-inp) — cách cải thiện độ phản hồi và xử lý công việc trên main thread.
6. [Chrome for Developers: Performance Panel](https://developer.chrome.com/docs/devtools/performance) — ghi trace và phân tích tác vụ.
7. [web.dev: Use Web Workers to Run JavaScript Off the Browser's Main Thread](https://web.dev/articles/off-main-thread) — chuyển công việc phù hợp ra khỏi main thread.
