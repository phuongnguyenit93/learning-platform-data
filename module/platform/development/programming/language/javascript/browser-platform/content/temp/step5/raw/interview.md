Một trang quản trị tạo hàng nghìn thẻ sản phẩm bằng cách nối chuỗi HTML; bạn sẽ so sánh createElement, DocumentFragment và innerHTML về an toàn dữ liệu và chi phí cập nhật DOM như thế nào?
Khi dữ liệu tên khách hàng lấy từ API được chèn vào giao diện, bạn sẽ phân biệt textContent với innerHTML và kiểm soát nguy cơ thực thi mã HTML không đáng tin ra sao?
Một component cập nhật nhiều thuộc tính style trong vòng lặp rồi đọc offsetWidth sau mỗi lần; bạn sẽ giải thích hiện tượng layout thrashing và thiết kế lại thao tác như thế nào?
Một danh sách có phần tử mới thêm sau khi trang tải nhưng mã chỉ gắn listener cho các nút lúc khởi tạo; bạn sẽ thiết kế event delegation để nút mới vẫn hoạt động ra sao?
Một script dùng querySelectorAll để lưu danh sách các mục và sau đó thêm mục mới; bạn sẽ phân biệt NodeList tĩnh với HTMLCollection dạng live và ảnh hưởng khi duyệt như thế nào?
Khi một giao diện có nhiều phần tử cùng class nhưng chỉ một phần tử được thay đổi, bạn sẽ thiết kế cách chọn phần tử theo phạm vi container để tránh tác động nhầm ra sao?
Một màn hình thay đổi thuộc tính disabled của button bằng setAttribute với chuỗi false; bạn sẽ phân biệt boolean attribute và DOM property để cập nhật trạng thái chính xác như thế nào?
Khi sử dụng dataset để đọc thông tin ID trong HTML, bạn sẽ giải thích vì sao giá trị nhận được là chuỗi và cách kiểm tra dữ liệu trước khi dùng ra sao?
Một bộ lọc ẩn hiện hàng bằng cách thay trực tiếp CSS style, trong khi theme cũng điều khiển cùng thuộc tính; bạn sẽ phân tách state và class để tránh xung đột như thế nào?
Một ứng dụng chỉ chạy script khi DOMContentLoaded nhưng được nhúng qua cơ chế tải script bất đồng bộ sau sự kiện đó; bạn sẽ tổ chức bước khởi tạo theo readyState ra sao?
Một widget dùng MutationObserver để nhận biết các mục mới nhưng callback lại tiếp tục sửa cùng subtree; bạn sẽ giới hạn phạm vi quan sát và phòng vòng cập nhật như thế nào?
Một bảng có hàng nghìn cell được tạo lại sau mỗi thao tác lọc; bạn sẽ lựa chọn thay đổi node hiện có hay dựng lại vùng DOM theo phép đo nào?
Khi nhiều script cùng giữ tham chiếu đến phần tử đã bị remove khỏi DOM, bạn sẽ phân tích khả năng listener và dữ liệu trong closure còn giữ node trong bộ nhớ ra sao?
Một UI cần đo kích thước một panel sau khi thay đổi nội dung; bạn sẽ sử dụng ResizeObserver thay cho polling kích thước theo những điều kiện nào?
Một trang có ảnh nằm dưới vùng nhìn nhưng vẫn tải ngay lúc khởi động; bạn sẽ dùng IntersectionObserver hoặc thuộc tính loading để tối ưu thứ tự tải ra sao?
Khi một overlay được mở, bạn sẽ kiểm soát khả năng tab vào nội dung phía sau và thứ tự focus bằng ngữ nghĩa HTML cùng thuộc tính inert như thế nào?
Một component đổi nội dung bằng replaceChildren trong khi người dùng đang nhập văn bản; bạn sẽ bảo vệ trạng thái input, selection và focus trước khi cập nhật DOM ra sao?
Khi người dùng chọn đoạn văn bản trong trình biên tập rồi một handler thêm node mới, bạn sẽ phân biệt Selection với Range và bảo toàn vùng chọn như thế nào?
Một trang cần đánh dấu lỗi một trường bằng aria-describedby và class CSS; bạn sẽ phối hợp thay đổi thuộc tính truy cập và kiểu hiển thị khi lỗi được sửa ra sao?
Một module bên thứ ba thay đổi DOM trực tiếp cùng vùng mà ứng dụng đang quản lý; bạn sẽ thiết kế ranh giới sở hữu node để tránh ghi đè không đoán trước như thế nào?
Một ứng dụng ghép URL vào thuộc tính href từ dữ liệu người dùng; bạn sẽ xác thực scheme và xử lý các giá trị không được phép trước khi gán như thế nào?
Một UI dùng CSS selector phức tạp trong mỗi lần cuộn để truy vấn lại hàng nghìn node; bạn sẽ đo chi phí DOM query và thiết kế caching phù hợp với thay đổi cây ra sao?
Khi phải thực hiện thao tác trên phần tử chỉ xuất hiện sau khi tải API, bạn sẽ so sánh cách nhận callback tạo node với MutationObserver về phạm vi và hiệu năng ra sao?
Một trang đăng ký cùng một listener ở giai đoạn capturing và bubbling rồi nhận sự kiện hai lần; bạn sẽ xác định event phase và hành vi addEventListener để xử lý như thế nào?
Một handler đặt trên danh sách cần biết nút nào được bấm nhưng event.target là icon lồng bên trong; bạn sẽ dùng currentTarget, closest và kiểm tra phạm vi như thế nào?
Một hộp thoại trong Shadow DOM phát sự kiện ra ngoài nhưng listener ở host không nhận được; bạn sẽ kiểm tra bubbles, composed và event retargeting ra sao?
Khi một handler gọi stopPropagation trong component con, bạn sẽ phân tích vì sao chức năng analytics gắn ở document không nhận click và lựa chọn giao tiếp khác ra sao?
Một menu gọi preventDefault khi nhấn liên kết nhưng listener được đăng ký passive; bạn sẽ kiểm tra tính cancelable của sự kiện và chính sách passive listener như thế nào?
Một chức năng kéo thả gắn mousemove trên toàn document nhưng sau khi người dùng rời trang listener vẫn còn; bạn sẽ quản lý cleanup bằng AbortController hoặc removeEventListener ra sao?
Khi nhiều listener cùng dùng một callback nhưng cấu hình capture khác nhau, bạn sẽ xác định tham số nào cần khớp khi gỡ listener bằng removeEventListener ra sao?
Một nút gửi biểu mẫu nằm trong form và gắn click handler, trong khi form cũng có submit handler; bạn sẽ xác định đường xử lý duy nhất để tránh gửi hai lần ra sao?
Khi nút trên giao diện vừa hỗ trợ chuột vừa hỗ trợ bàn phím, bạn sẽ giải thích vì sao nên dựa vào click của button ngữ nghĩa thay vì tự ghép mousedown và keydown ra sao?
Một ô tìm kiếm có bộ gõ tiếng Việt và dùng keydown để lọc tức thì; bạn sẽ xử lý compositionstart, compositionend và input để tránh tìm kiếm trên chuỗi đang ghép như thế nào?
Khi lắng nghe input và change của một select hay text input, bạn sẽ phân biệt thời điểm phát sự kiện trên từng loại điều khiển để cập nhật đúng như thế nào?
Một ứng dụng chạy logic khi người dùng cuộn liên tục và gây tụt FPS; bạn sẽ lựa chọn event passive, throttle và requestAnimationFrame theo đặc tính thao tác ra sao?
Một phần tử trong canvas tương tác không nhận thao tác kéo khi con trỏ ra ngoài biên; bạn sẽ thiết kế Pointer Events và setPointerCapture để giữ luồng kéo như thế nào?
Một ứng dụng xử lý touchstart, mousedown và pointerdown cho cùng thao tác dẫn tới hành động chạy hai lần trên điện thoại; bạn sẽ thống nhất mô hình pointer như thế nào?
Khi một tương tác drag có thể bị hủy bởi pointercancel hoặc mất focus cửa sổ, bạn sẽ phục hồi trạng thái kéo và giải phóng tài nguyên ra sao?
Một vùng drop nhận tệp qua drag-and-drop nhưng dữ liệu có thể là URL hoặc văn bản; bạn sẽ kiểm tra DataTransfer và xác thực loại dữ liệu trước khi xử lý như thế nào?
Một hệ thống mở popup bằng window.open từ callback sau một request mạng, nhưng trình duyệt chặn popup; bạn sẽ giải thích yêu cầu user activation và tổ chức sự kiện ra sao?
Khi một ứng dụng dispatch CustomEvent từ mã tự viết, bạn sẽ phân biệt isTrusted với sự kiện do người dùng thực sự kích hoạt khi kiểm tra thao tác nhạy cảm ra sao?
Một tiện ích đăng ký listener với option once nhưng mỗi lần hiển thị lại tạo listener mới; bạn sẽ phân tích vì sao once không tự xử lý toàn bộ vấn đề đăng ký trùng như thế nào?
Một ứng dụng thay đổi hash và history bằng pushState nhưng mong popstate phát ngay khi gọi pushState; bạn sẽ quản lý state điều hướng và tín hiệu lịch sử ra sao?
Khi người dùng bấm Back trong trình duyệt và màn hình cần khôi phục bộ lọc, bạn sẽ kết hợp URLSearchParams với popstate để giữ dữ liệu nhất quán như thế nào?
Một callback chạy Promise.then ngay sau click và một callback setTimeout cũng thay đổi UI; bạn sẽ giải thích thứ tự microtask, task và paint để tránh trạng thái nhấp nháy ra sao?
Khi một chuỗi microtask liên tiếp tạo thêm microtask mới làm giao diện không kịp vẽ, bạn sẽ xác định nguồn starvation và chuyển phần việc sang task phù hợp thế nào?
Một chức năng đo số lần click tự tăng bằng event handler nhưng test dispatchEvent tạo sự kiện không hoàn toàn giống thao tác thật; bạn sẽ phân biệt kiểm thử đơn vị với tương tác trình duyệt ra sao?
Một biểu mẫu có trường bắt buộc bị ẩn bằng CSS nhưng trình duyệt vẫn chặn submit; bạn sẽ quản lý required, disabled và trạng thái hiển thị theo từng bước như thế nào?
Khi xây validation dùng required, minLength và pattern, bạn sẽ phối hợp kiểm tra native với thông báo lỗi tùy chỉnh để tránh báo lỗi sai thời điểm ra sao?
Một form đăng ký đặt thông báo lỗi bằng setCustomValidity rồi không xóa khi người dùng sửa đúng; bạn sẽ thiết kế vòng đời kiểm tra và xóa lỗi như thế nào?
Một form gửi request từ handler submit nhưng gọi HTMLFormElement.submit trực tiếp ở bước xác nhận; bạn sẽ phân biệt submit với requestSubmit về validation và sự kiện ra sao?
Khi hai nút Save Draft và Publish nằm trong cùng form, bạn sẽ dùng SubmitEvent.submitter để phân biệt ý định mà vẫn giữ kiểm tra điều kiện phù hợp ra sao?
Một trường input được gán value bằng JavaScript nhưng sự kiện input không tự phát; bạn sẽ quản lý nguồn trạng thái và thông báo các thành phần liên quan ra sao?
Một form động tạo thêm nhiều hàng sản phẩm nhưng mọi input có cùng name; bạn sẽ thiết kế name, FormData.getAll và ánh xạ bản ghi theo ID như thế nào?
Khi một trường disabled không xuất hiện trong FormData, bạn sẽ giải thích tác động đến payload và lựa chọn cách giữ giá trị không cho sửa phù hợp ra sao?
Một màn upload nhiều tệp phải kiểm tra kích thước và loại tệp trước khi gửi, nhưng thuộc tính accept chỉ gợi ý bộ chọn; bạn sẽ phối hợp validation phía client và server ra sao?
Một form dùng input type=number để nhập tiền tệ nhưng giá trị chuỗi và cách hiển thị theo locale không trùng format API; bạn sẽ chuẩn hóa dữ liệu trước khi gửi như thế nào?
Một bộ đặt lịch dùng datetime-local nhưng backend yêu cầu thời điểm UTC; bạn sẽ xử lý múi giờ người dùng và những thời điểm không tồn tại khi chuyển giờ mùa hè ra sao?
Khi người dùng nhấn Enter trong text field và form gửi ngoài dự kiến, bạn sẽ kiểm tra ngữ nghĩa nút submit và cấu trúc form để giữ hành vi bàn phím như thế nào?
Một ứng dụng kiểm tra tên đăng nhập bằng Fetch sau mỗi lần gõ; bạn sẽ debounce, hủy request cũ và tránh dùng kết quả muộn để đánh dấu hợp lệ sai ra sao?
Một biểu mẫu hiển thị lỗi chỉ qua màu đường viền đỏ; bạn sẽ thiết kế label, aria-invalid và mô tả lỗi để công nghệ hỗ trợ nhận được thông tin như thế nào?
Khi lỗi validation xuất hiện ở nhiều trường sau khi submit, bạn sẽ quyết định vị trí focus và cách thông báo lỗi tổng hợp để người dùng sửa dễ dàng ra sao?
Một tính năng tự động lưu form vào localStorage sau từng phím gõ, nhưng giá trị chứa thông tin cá nhân; bạn sẽ xác định dữ liệu nào không nên lưu và chính sách xóa nháp ra sao?
Một form dùng autocomplete cho dữ liệu liên hệ nhưng vô tình áp vào trường mã xác thực một lần; bạn sẽ cấu hình autocomplete theo ý nghĩa trường và bảo mật như thế nào?
Khi một tùy chọn của select tải từ API thay đổi sau khi người dùng đã chọn, bạn sẽ kiểm tra giá trị hiện tại còn hợp lệ và cách báo điều kiện thiếu ra sao?
Một form chỉ hiện nhóm trường phụ khi người dùng chọn một loại tài khoản; bạn sẽ quản lý trạng thái hidden, disabled và validation các trường không còn áp dụng như thế nào?
Một thiết kế dùng customElements.define để đăng ký thẻ riêng nhưng tên tag không hợp lệ hoặc bị đăng ký lại; bạn sẽ xác thực tên và tránh lỗi trong quá trình khởi tạo ra sao?
Một Web Component cần sử dụng thuộc tính size và property size với cùng ý nghĩa; bạn sẽ thiết kế phản chiếu attribute và property mà không tạo vòng cập nhật ra sao?
Khi attributeChangedCallback được gọi từ mã tự đổi attribute, bạn sẽ kiểm tra observedAttributes và bảo đảm phản ứng chỉ chạy khi giá trị thực sự thay đổi như thế nào?
Một Custom Element đăng ký resize listener trong connectedCallback nhưng được gỡ và gắn lại nhiều lần; bạn sẽ thiết kế disconnectedCallback để không tích lũy listener ra sao?
Khi custom element được tạo trước khi định nghĩa class được tải, bạn sẽ giải thích quá trình upgrade và thời điểm có thể truy cập API của phần tử như thế nào?
Một component dùng shadowRoot mode closed nhưng thư viện kiểm thử và debugging không truy cập được nội dung; bạn sẽ cân nhắc tính đóng gói và khả năng tích hợp ra sao?
Một giao diện chứa slot mặc định và slot có tên; khi nội dung light DOM thay đổi, bạn sẽ dùng slotchange và kiểm tra assignedElements để cập nhật phụ thuộc như thế nào?
Một Custom Element có nút nội bộ phát CustomEvent nhưng listener ngoài không nhận được qua Shadow DOM; bạn sẽ chọn bubbles và composed theo hợp đồng sự kiện ra sao?
Khi CSS của trang cha không áp dụng tới phần tử nằm trong Shadow DOM, bạn sẽ thiết kế CSS custom properties và ::part để cho phép tùy biến có kiểm soát ra sao?
Một ứng dụng muốn tô màu slotted content bằng ::slotted nhưng selector không đi sâu vào các phần tử con; bạn sẽ thiết kế cấu trúc slot và giới hạn styling ra sao?
Một Web Component chia sẻ stylesheet giữa hàng trăm instance; bạn sẽ so sánh adoptedStyleSheets với thẻ style riêng theo hỗ trợ trình duyệt và chi phí như thế nào?
Một nút tùy chỉnh được triển khai bằng div trong Shadow DOM nhưng không thể kích hoạt bằng bàn phím; bạn sẽ chọn thành phần ngữ nghĩa và hành vi focus như thế nào?
Một custom input muốn tham gia form submit và constraint validation giống input native; bạn sẽ đánh giá ElementInternals và form-associated custom elements ra sao?
Khi một Web Component cần được reset cùng form của nó, bạn sẽ thiết kế formResetCallback và quản lý trạng thái nội bộ phù hợp như thế nào?
Một Custom Element nhận JSON lớn qua HTML attribute gây escaping phức tạp; bạn sẽ phân biệt dữ liệu nên đưa qua property với cấu hình đơn giản qua attribute ra sao?
Một trang render markup của custom element từ server trước khi JS tải, nhưng kích thước thay đổi lúc upgrade; bạn sẽ thiết kế trạng thái ban đầu giảm layout shift như thế nào?
Khi nhiều package cung cấp cùng tên Custom Element nhưng khác phiên bản, bạn sẽ tổ chức versioning và tránh xung đột global registry ra sao?
Một Web Component dùng Shadow DOM nhưng vẫn cần liên kết label ở ngoài với input bên trong; bạn sẽ thiết kế nhãn và tên truy cập theo khả năng của nền tảng ra sao?
Một component tạo hàng trăm instance rồi mỗi instance gắn listener toàn cục; bạn sẽ kiểm tra chi phí, dọn lifecycle và thay thế bằng cơ chế chia sẻ như thế nào?
Một ứng dụng chuyển các widget cũ sang Web Components nhưng mã nghiệp vụ trực tiếp truy vấn shadowRoot của từng widget; bạn sẽ xác định ranh giới API public để giảm phụ thuộc nội bộ ra sao?
Một màn tải dữ liệu qua Fetch xem mọi Promise resolved là thành công dù server trả HTTP 500; bạn sẽ kiểm tra response.ok và phản hồi lỗi thế nào?
Một API trả 204 No Content nhưng UI luôn gọi response.json; bạn sẽ thiết kế cách phân biệt phản hồi không có body và lỗi JSON ra sao?
Khi kết quả Fetch có Content-Type không khớp payload thực, bạn sẽ xác định chính sách kiểm tra kiểu dữ liệu và xử lý lỗi giải mã như thế nào?
Một trang tìm kiếm gửi nhiều request khi người dùng nhập nhanh và kết quả cũ ghi đè kết quả mới; bạn sẽ phối hợp AbortController với kiểm tra phiên truy vấn ra sao?
Khi người dùng rời trang đang tải file lớn, bạn sẽ truyền AbortSignal qua Fetch và stream reader để ngừng tải và giải phóng tài nguyên như thế nào?
Một ứng dụng cần giới hạn thời gian request nhưng Fetch không cung cấp timeout riêng trong cấu hình; bạn sẽ thiết kế cơ chế timeout có thể hủy và phân biệt lý do hủy ra sao?
Một API bị giới hạn tần suất và trả 429 kèm Retry-After; bạn sẽ thiết kế backoff có giới hạn để không tạo bão request khi nhiều tab đang mở như thế nào?
Một trang tự retry POST tạo đơn khi mạng rớt sau lúc server đã xử lý; bạn sẽ sử dụng idempotency key và trạng thái xác nhận để tránh tạo đơn trùng ra sao?
Khi Fetch gửi cookie tới API khác origin, bạn sẽ cấu hình credentials, SameSite và kiểm tra phản hồi CORS phù hợp với yêu cầu bảo mật như thế nào?
Một API yêu cầu header tùy chỉnh khiến trình duyệt gửi preflight OPTIONS, nhưng server chỉ xử lý POST; bạn sẽ chẩn đoán CORS preflight ra sao?
Một ứng dụng dùng mode no-cors để né lỗi CORS rồi cố đọc JSON từ opaque response; bạn sẽ giải thích giới hạn bảo mật và phương án tích hợp đúng như thế nào?
Khi phiên người dùng dùng cookie cho yêu cầu ghi dữ liệu, bạn sẽ phối hợp CSRF token, SameSite và kiểm tra origin để giảm rủi ro giả mạo yêu cầu ra sao?
Một ứng dụng nhận 401 đồng thời từ nhiều request và mỗi request tự gọi refresh token; bạn sẽ tổ chức xử lý refresh chung và dừng đúng khi phiên hết hạn như thế nào?
Một API có ETag và trả 304 khi dữ liệu chưa đổi; bạn sẽ thiết kế lưu cache và dùng điều kiện If-None-Match để giảm băng thông như thế nào?
Một trang dùng Fetch GET và cần phân biệt cache trình duyệt với Cache Storage của Service Worker; bạn sẽ xác định lớp nào đang phục vụ response khi debug ra sao?
Khi download một tệp vài gigabyte qua response.arrayBuffer, trình duyệt tăng RAM mạnh; bạn sẽ xem xét streaming và giới hạn API ghi file của từng trình duyệt ra sao?
Một trang hiển thị tiến trình tải từ response.body.getReader nhưng không có Content-Length; bạn sẽ chọn cách thông báo tiến độ không gây hiểu nhầm như thế nào?
Một form tải tệp gửi FormData nhưng developer tự gán Content-Type multipart/form-data thiếu boundary; bạn sẽ giải thích cách Fetch đặt header và dữ liệu ra sao?
Một ứng dụng cần upload lớn và hiển thị tiến trình từng byte; bạn sẽ đánh giá giới hạn theo dõi upload của Fetch và phương án API/browser phù hợp ra sao?
Một trang gửi request khi đóng tab bằng Fetch thông thường nhưng request thường bị hủy; bạn sẽ cân nhắc sendBeacon hoặc keepalive theo giới hạn payload ra sao?
Một UI parse dữ liệu API xong gán vào innerHTML để hiển thị mô tả sản phẩm; bạn sẽ đánh giá độ tin cậy dữ liệu và bảo vệ chống XSS như thế nào?
Một API trả thông tin nhạy cảm nhưng response vẫn bị cache công khai; bạn sẽ phối hợp Cache-Control và chính sách caching phía client để tránh dữ liệu lộ ra ra sao?
Một request bị ngắt giữa lúc đọc streaming response và callback vẫn cố ghi vào UI đã đóng; bạn sẽ quản lý cleanup, lỗi và kết quả đọc dở như thế nào?
Một ứng dụng gọi nhiều API song song để vẽ dashboard nhưng một endpoint lỗi; bạn sẽ chọn Promise.allSettled hay Promise.all và hiển thị lỗi từng phần như thế nào?
Một trang chỉ muốn dùng dữ liệu API đã được xác thực schema; bạn sẽ tổ chức lớp kiểm tra runtime trước khi phân phối dữ liệu tới component và cache ra sao?
Một ứng dụng lưu trạng thái giỏ hàng bằng localStorage rồi mở hai tab; bạn sẽ phân tích tính đồng bộ của API, sự kiện storage và chiến lược giải quyết cập nhật xung đột như thế nào?
Một giao diện ghi localStorage trên mỗi lần di chuột và trải nghiệm bị giật; bạn sẽ phân biệt API lưu trữ đồng bộ với IndexedDB bất đồng bộ và lựa chọn kiến trúc ra sao?
Một ứng dụng lưu dữ liệu nháp vào sessionStorage rồi người dùng đóng tab; bạn sẽ phân biệt vòng đời của sessionStorage với localStorage theo yêu cầu khôi phục ra sao?
Một ứng dụng cố lưu file ảnh lớn vào localStorage và gặp QuotaExceededError; bạn sẽ thiết kế chiến lược dung lượng và lựa chọn IndexedDB như thế nào?
Một ứng dụng lưu token phiên trong localStorage để tiện đọc từ JS, nhưng trang có nguy cơ XSS; bạn sẽ đánh giá cách lưu phiên và kiểm soát dữ liệu nhạy cảm ra sao?
Khi một tab ghi localStorage rồi đợi sự kiện storage trên chính tab đó để cập nhật UI, bạn sẽ xác định phạm vi sự kiện này và cách đồng bộ state nội bộ như thế nào?
Một ứng dụng IndexedDB đổi tên object store giữa hai phiên bản triển khai; bạn sẽ tổ chức onupgradeneeded, migration và đường nâng cấp từ dữ liệu cũ ra sao?
Một transaction IndexedDB bị commit trước khi callback bất đồng bộ không thuộc request IndexedDB chạy xong; bạn sẽ thiết kế ranh giới transaction và luồng Promise thế nào?
Một kho IndexedDB cần tìm hóa đơn theo khách hàng và thời gian; bạn sẽ thiết kế index và key range để tránh quét toàn bộ object store ra sao?
Một giao diện xóa dữ liệu từ IndexedDB nhưng luồng đọc ở tab khác vẫn đang giữ version cũ; bạn sẽ xử lý versionchange và blocked khi nâng schema như thế nào?
Một ứng dụng sửa bản ghi trong hai tab đồng thời mà không có kiểm tra phiên bản; bạn sẽ thiết kế cơ chế xung đột và đồng bộ giữa tab như thế nào?
Một bộ lưu offline cần biết dữ liệu có thể bị trình duyệt thu hồi khi thiếu dung lượng; bạn sẽ dùng StorageManager.estimate và persist theo chính sách khả dụng ra sao?
Một chương trình đọc tất cả bản ghi IndexedDB vào mảng lớn để lọc trên JS; bạn sẽ so sánh cursor và index theo chi phí bộ nhớ và thời gian truy vấn như thế nào?
Khi một tác vụ ghi nhiều object store cần thành công cùng nhau, bạn sẽ sử dụng transaction readwrite và xử lý abort để bảo toàn bất biến như thế nào?
Một ứng dụng cache dữ liệu của nhiều tài khoản chung một key IndexedDB; bạn sẽ phân vùng dữ liệu theo tài khoản và dọn sau khi đăng xuất để tránh lộ thông tin như thế nào?
Một trang dùng BroadcastChannel để báo cập nhật giỏ hàng giữa các tab, nhưng một tab ngủ lâu và bỏ lỡ thông điệp; bạn sẽ phân biệt notification với nguồn dữ liệu bền vững ra sao?
Một ứng dụng cần bảo đảm chỉ một tab thực hiện đồng bộ hàng đợi offline tại một thời điểm; bạn sẽ đánh giá Web Locks và cơ chế thuê khóa có khả năng phục hồi như thế nào?
Một màn báo trạng thái offline chỉ dựa vào navigator.onLine; bạn sẽ xác định vì sao trạng thái này không bảo đảm API truy cập được và thiết kế kiểm tra ra sao?
Một Service Worker được đăng ký nhưng trang đầu tiên chưa được điều khiển; bạn sẽ giải thích lifecycle install, activate và controlled clients để kiểm thử ra sao?
Một bản Service Worker mới đã cài nhưng chờ kích hoạt do tab cũ vẫn mở; bạn sẽ thiết kế thông báo cập nhật và đánh giá tác động của skipWaiting với thao tác đang chạy ra sao?
Một trang dùng clients.claim để Service Worker mới điều khiển client hiện hữu; bạn sẽ kiểm tra thay đổi hành vi Fetch có thể xảy ra giữa phiên như thế nào?
Một Service Worker lưu HTML giao diện bằng cache-first rồi người dùng luôn thấy bản cũ; bạn sẽ thiết kế version cache, update và chiến lược tải shell ra sao?
Một ứng dụng cần hiển thị trang ngoại tuyến khi điều hướng tới URL chưa có cache; bạn sẽ xây fallback navigation và phân biệt lỗi mạng với lỗi HTTP như thế nào?
Một trang hiển thị danh sách tin tức offline với stale-while-revalidate; bạn sẽ đánh giá độ cũ chấp nhận được, thời điểm cập nhật UI và thông tin nguồn dữ liệu ra sao?
Một API yêu cầu quyền đăng nhập nhưng response được đưa vào Cache Storage với khóa chung; bạn sẽ thiết kế caching theo phiên hoặc không cache để bảo vệ dữ liệu ra sao?
Một Service Worker chặn fetch để phục vụ từ cache nhưng bỏ qua phương thức request; bạn sẽ tránh dùng dữ liệu GET cho các yêu cầu ghi thay đổi trạng thái như thế nào?
Một ứng dụng lưu hàng đợi thao tác offline và gửi lại khi kết nối trở lại, nhưng phản hồi từ lần gửi trước bị mất; bạn sẽ thiết kế idempotency và dấu xác nhận ra sao?
Hai thiết bị chỉnh sửa cùng bản ghi khi offline rồi đồng bộ sau, bạn sẽ sử dụng version và quy tắc giải quyết conflict để tránh ghi đè im lặng như thế nào?
Một tác vụ đồng bộ dựa vào Background Sync nhưng trình duyệt không hỗ trợ hoặc không bảo đảm lịch chạy; bạn sẽ thiết kế fallback khi ứng dụng hoạt động trở lại ra sao?
Một Service Worker giữ hàng đợi trong biến toàn cục, nhưng trình duyệt có thể dừng worker giữa các sự kiện; bạn sẽ dùng IndexedDB để lưu trạng thái và khôi phục công việc ra sao?
Một ứng dụng cache file media lớn cho chế độ ngoại tuyến và vượt quota; bạn sẽ tổ chức eviction, ưu tiên và thông báo nội dung không còn sẵn ra sao?
Một trang xóa cache cũ khi activate nhưng nhiều asset đang được tab cũ sử dụng; bạn sẽ điều phối phiên bản và chính sách xóa để không làm hỏng phiên hiện tại như thế nào?
Một ứng dụng cần nhận push notification qua Service Worker và mở đúng route khi người dùng nhấn; bạn sẽ phối hợp notificationclick, clients.openWindow và kiểm tra quyền truy cập ra sao?
Một trang cần xử lý dữ liệu lớn mà không chặn thao tác gõ; bạn sẽ quyết định chuyển phép tính sang Dedicated Web Worker và thiết kế ranh giới message như thế nào?
Một Worker nhận object phức tạp qua postMessage, nhưng dữ liệu bao gồm function và DOM node; bạn sẽ phân biệt structured clone với giá trị không sao chép được ra sao?
Một ứng dụng gửi ArrayBuffer lớn sang Worker sau đó tiếp tục đọc vùng byte ở main thread; bạn sẽ giải thích transfer list và trạng thái buffer đã được chuyển quyền sở hữu như thế nào?
Một Worker cần trả nhiều bản cập nhật tiến độ và một kết quả cuối; bạn sẽ thiết kế message có request ID, trạng thái và lỗi để tránh nhầm giữa tác vụ đồng thời ra sao?
Một màn đóng khi Worker còn xử lý tệp lớn; bạn sẽ quản lý terminate, listener và việc hủy tác vụ không làm rò tài nguyên như thế nào?
Một Worker chạy vòng lặp tính toán dài và không nhận yêu cầu cancel bằng message; bạn sẽ cân nhắc chia nhỏ công việc, kiểm tra tín hiệu và terminate như thế nào?
Một ứng dụng đưa thao tác truy cập document vào Worker rồi bị lỗi vì Worker không có DOM; bạn sẽ thiết kế giao tiếp kết quả tính toán trở lại main thread ra sao?
Một thư viện muốn dùng module Worker với import nhưng bản build không tìm thấy file sau deploy; bạn sẽ kiểm tra URL, bundling, MIME type và chính sách tải ra sao?
Một trang mở nhiều Worker để song song xử lý ảnh nhưng máy di động chậm hơn; bạn sẽ giới hạn số worker dựa trên tài nguyên và benchmark thực tế như thế nào?
Một canvas vẽ biểu đồ tốn nhiều thời gian ở main thread; bạn sẽ đánh giá OffscreenCanvas và điều kiện hỗ trợ của từng trình duyệt trước khi chuyển sang Worker ra sao?
Một ứng dụng dùng SharedWorker để giữ một kết nối cho nhiều tab, nhưng một số môi trường không hỗ trợ như mong muốn; bạn sẽ thiết kế fallback và vòng đời kết nối ra sao?
Một tác vụ Worker cần chia sẻ vùng nhớ bằng SharedArrayBuffer, nhưng trang chưa đáp ứng cross-origin isolation; bạn sẽ kiểm tra COOP, COEP và mô hình đồng bộ như thế nào?
Một Worker dùng Atomics.wait trên SharedArrayBuffer nhưng tác vụ bị treo do thiếu tín hiệu đánh thức; bạn sẽ thiết kế điều kiện chờ, Atomics.notify và timeout để tránh kẹt như thế nào?
Một ứng dụng có cả Service Worker và Dedicated Worker nên nhóm gán cả hai trách nhiệm xử lý DOM; bạn sẽ phân biệt lifecycle và quyền truy cập API của hai loại Worker ra sao?
Một trang muốn chạy WebAssembly để xử lý mã hóa trong Worker, nhưng copy dữ liệu qua lại chiếm phần lớn thời gian; bạn sẽ đo chi phí chuyển vùng nhớ và tính toán ra sao?
Một công cụ chỉ hoạt động khi tab đang mở nhưng dự định cho Worker chạy vĩnh viễn trong nền; bạn sẽ giải thích giới hạn lifecycle và điều kiện hệ điều hành tạm dừng tab như thế nào?
Một ứng dụng muốn đo thời gian phản hồi click sau khi thêm hiệu ứng mới; bạn sẽ dùng PerformanceObserver và chỉ số INP để xác định phần tương tác bị chậm như thế nào?
Một trang có Long Task hơn 200 ms sau khi người dùng nhập dữ liệu; bạn sẽ dùng Performance API và DevTools để xác định hàm JavaScript chặn main thread ra sao?
Một danh sách cuộn bị giật khi handler đọc layout và ghi style liên tục; bạn sẽ phân nhóm thao tác đọc/ghi và kiểm chứng qua Performance trace như thế nào?
Một component có animation thay đổi top và width liên tục; bạn sẽ so sánh transform và opacity về chi phí layout, paint và compositing như thế nào?
Khi một ứng dụng gọi requestAnimationFrame để cập nhật hình vẽ nhưng luôn tự tạo nhiều vòng animation mỗi lần mở trang, bạn sẽ quản lý hủy và vòng đời ra sao?
Một dashboard hiển thị hàng chục nghìn dòng DOM nhưng chỉ vài chục dòng nằm trong viewport; bạn sẽ đánh giá virtualization và độ phức tạp truy cập bàn phím như thế nào?
Một trang tải ảnh lớn làm LCP tăng và bố cục nhảy khi ảnh xuất hiện; bạn sẽ dùng kích thước khai báo, responsive images và ưu tiên tải để cải thiện LCP và CLS ra sao?
Một ứng dụng thêm font web mới khiến nội dung đổi kích thước sau khi tải; bạn sẽ kiểm tra font-display và layout shift để giảm CLS như thế nào?
Khi kết quả PerformanceResourceTiming không có đủ thông tin cho tài nguyên từ origin khác, bạn sẽ phân tích giới hạn bảo mật và Timing-Allow-Origin ra sao?
Một tiện ích đo thời gian xử lý bằng Date.now nhưng bị ảnh hưởng bởi điều chỉnh đồng hồ hệ thống; bạn sẽ chọn performance.now và mark/measure theo mục đích như thế nào?
Một trang liên tục đọc performance.getEntriesByType mà không quản lý buffer đo, gây chi phí tích lũy; bạn sẽ thiết kế lấy mẫu và xóa entry phù hợp ra sao?
Một chức năng tìm kiếm xử lý mỗi phím gõ bằng phép lọc tốn kém; bạn sẽ so sánh debounce, chia nhỏ công việc và Worker theo yêu cầu tương tác tức thì như thế nào?
Một trang dùng IntersectionObserver để kích hoạt tải thêm dữ liệu nhưng tải trùng nhiều trang khi sentinel hiện liên tục; bạn sẽ quản lý trạng thái đang tải và cursor như thế nào?
Một trang xếp lịch phân tích dữ liệu ít ưu tiên bằng nhiều setTimeout liên tiếp khiến input bị trễ; bạn sẽ cân nhắc scheduler.postTask, requestIdleCallback và mức hỗ trợ trình duyệt dựa trên INP như thế nào?
Một Service Worker cache nhiều asset và bộ nhớ đĩa tăng sau mỗi phiên bản; bạn sẽ dùng công cụ Application của DevTools để kiểm tra nguồn cache và vòng đời phiên bản như thế nào?
Một ứng dụng có lỗi chỉ xuất hiện khi offline nhưng test mock Fetch luôn trả thành công; bạn sẽ tổ chức kiểm thử trình duyệt thật với network emulation và Service Worker ra sao?
Một test form dùng dispatchEvent giả lập nhưng không phát hiện lỗi tương tác bàn phím và autofill; bạn sẽ thiết kế kịch bản E2E trên trình duyệt như thế nào?
Một bộ test DOM chạy trong môi trường giả lập nhưng không hỗ trợ đầy đủ layout và canvas; bạn sẽ phân biệt unit test với kiểm thử tương thích ở trình duyệt thật ra sao?
Một Web Component chứa Shadow DOM nên test không tìm thấy nút bằng selector thông thường; bạn sẽ thiết kế thao tác theo role và kiểm tra focus qua ranh giới shadow như thế nào?
Một ứng dụng có bộ nhớ tăng sau khi chuyển route nhiều lần; bạn sẽ dùng heap snapshot để tìm listener, closure và DOM node không còn gắn vào cây như thế nào?
Một UI chỉ dùng div có onClick cho nút chính, khiến người dùng bàn phím không thể thực hiện thao tác; bạn sẽ kiểm tra ngữ nghĩa và cải thiện accessibility ra sao?
Một trang đưa HTML do người dùng gửi vào DOM và áp CSP nhưng vẫn có đường thực thi script; bạn sẽ phân tích giới hạn của CSP và dùng Trusted Types hoặc DOM API an toàn ra sao?
Một bản phát hành sửa cache offline nhưng người dùng cũ vẫn chạy Service Worker trước đó; bạn sẽ thiết kế kiểm thử nâng cấp và cơ chế khôi phục phiên bản an toàn như thế nào?
Một nhóm dùng Lighthouse trên máy phát triển rồi kết luận hiệu năng tốt cho mọi người; bạn sẽ kết hợp dữ liệu lab, thiết bị thật và Real User Monitoring để xác minh như thế nào?
