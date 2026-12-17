1. Một trang có nhiều thẻ cùng class card, nhưng đội cần lấy phần tử khớp đầu tiên hoặc biết không có kết quả; API nào phù hợp?
A. document.querySelectorAll trả duy nhất Element đầu tiên
B. document.getElementsByClassName trả Element hoặc null
C. document.getElementById dùng trực tiếp bộ chọn CSS class
D. document.querySelector trả Element đầu tiên hoặc null
Đáp án đúng: D

2. Một trang tải các hàng bằng AJAX sau khi đã lấy kết quả querySelectorAll; biến chứa kết quả ban đầu có tự thêm hàng mới không?
A. Có, nếu các phần tử mới có chung className
B. Không, vì querySelectorAll trả một HTMLCollection live
C. Không, NodeList do querySelectorAll trả về là tĩnh
D. Có, NodeList tự theo dõi mọi phần tử được thêm
Đáp án đúng: C

3. Một trang dùng getElementsByClassName rồi xóa phần tử trong lúc duyệt bằng chỉ số, khiến một số hàng bị bỏ qua; đặc tính nào đáng chú ý?
A. Kết quả đó tự sao chép node trước khi bị xóa
B. HTMLCollection chụp danh sách cố định ở thời điểm gọi
C. Kết quả đó là Promise cập nhật sau mỗi microtask
D. HTMLCollection đó cập nhật trực tiếp khi DOM đổi
Đáp án đúng: D

4. Trang hiển thị nội dung bình luận do khách gửi, nếu không cần xử lý HTML thì cách gán nào giảm nguy cơ diễn giải thẻ hoặc script?
A. Dùng innerHTML để chèn nguyên nội dung khách nhập
B. Dùng textContent để hiển thị văn bản thuần
C. Dùng outerHTML trên phần tử chứa bình luận
D. Dùng insertAdjacentHTML ở vị trí beforeend
Đáp án đúng: B

5. Một tính năng cần xây nhiều nút có listener trước khi gắn vào DOM; cấu trúc nào hỗ trợ gom node rồi chèn bằng một thao tác?
A. MutationObserver giữ node ngoài cây DOM thật
B. CSSStyleDeclaration làm container cho node
C. DocumentFragment gom node trước khi append
D. HTMLCollection tạo vùng DOM độc lập cho nút
Đáp án đúng: C

6. Trong cây DOM, một nút click nằm bên trong nút của menu; cách tìm phần tử tổ tiên gần nhất khớp selector là gì?
A. Dùng Element.closest để tìm ancestor phù hợp
B. Dùng parentElement để tìm theo selector trực tiếp
C. Dùng Element.matches để trả về ancestor đầu tiên
D. Dùng document.querySelector trên node cha tự động
Đáp án đúng: A

7. Một component đổi trạng thái active theo biến boolean nhận từ API, phương thức nào của classList có đối số ép trạng thái theo boolean?
A. classList.toggle với tham số force tương ứng
B. classList.contains với tham số force tương ứng
C. classList.replace với tham số force tương ứng
D. classList.item với tham số force tương ứng
Đáp án đúng: A

8. Một thẻ hiển thị mã đơn có thuộc tính data-order-id và ứng dụng muốn truy cập bằng JavaScript; biểu thức nào dùng đúng API dữ liệu tùy chỉnh?
A. element.style.orderId đọc data-order-id
B. element.classList.orderId đọc data-order-id
C. element.dataset.orderId đọc data-order-id
D. element.attributes.orderId đọc data-order-id
Đáp án đúng: C

9. Khi script cần truy cập DOM được parser tạo xong nhưng không cần đợi ảnh và tài nguyên khác hoàn tất, sự kiện nào hữu ích?
A. DOMContentLoaded khi DOM đã được phân tích cú pháp
B. visibilitychange báo parser vừa tạo node cuối cùng
C. load báo DOM đã phân tích trước khi tải mọi tài nguyên
D. beforeunload báo cây DOM đã sẵn sàng lần đầu
Đáp án đúng: A

10. Một trang quan sát khi danh sách sản phẩm được thêm hoặc xóa các node con, API nào phù hợp để nhận bản ghi thay đổi DOM?
A. ResizeObserver theo dõi các node được tạo ra
B. IntersectionObserver phát sự kiện khi node được thêm
C. MutationObserver theo dõi các đột biến của cây DOM
D. PerformanceObserver tự liệt kê các node vừa xóa
Đáp án đúng: C

11. Trang muốn tải ảnh khi ảnh sắp xuất hiện trong vùng nhìn và tránh theo dõi scroll bằng từng pixel; API nào thích hợp?
A. ResizeObserver tự phát hiện phần tử gần viewport
B. PerformanceObserver trả vùng nhìn của từng ảnh
C. MutationObserver theo dõi độ dài trang cuộn
D. IntersectionObserver đo giao cắt với viewport
Đáp án đúng: D

12. Một biểu đồ cần vẽ lại khi kích thước container thay đổi dù cửa sổ trình duyệt giữ nguyên; API nào quan sát kích thước phần tử?
A. ResizeObserver theo dõi thay đổi kích thước box
B. requestIdleCallback đo chiều rộng container định kỳ
C. IntersectionObserver theo dõi độ rộng của box
D. MutationObserver chỉ cần quan sát style của body
Đáp án đúng: A

13. Một template HTML có nội dung mẫu không hiển thị trước khi dùng; thao tác nào tạo bản node có thể đưa vào giao diện?
A. Đổi thuộc tính hidden của template sang false
B. Clone template.content rồi gắn vào DOM
C. Gắn listener trên template để DOM tự nhân bản
D. Đọc template.innerText làm phần tử mới hiển thị
Đáp án đúng: B

14. Khi gắn nhiều nút trong danh sách động và muốn giảm số listener, phương án nào tận dụng cơ chế nổi bọt của sự kiện?
A. Lắng nghe sự kiện chỉ trên document khi capture
B. Tạo một MutationObserver để nhận click từ nút
C. Đăng ký một listener riêng cho từng nút mới
D. Listener tại cha, tìm nút từ event.target
Đáp án đúng: D

15. Một click bắt đầu từ icon bên trong button và được lắng nghe ở container cha; event.target và event.currentTarget có vai trò nào?
A. target là nguồn phát, currentTarget là nơi nghe
B. Cả target và currentTarget luôn là button
C. target là nơi nghe, currentTarget là node khởi phát
D. Cả target và currentTarget đều là container
Đáp án đúng: A

16. Trong form có nút submit, ứng dụng muốn xử lý qua Fetch mà không điều hướng trang theo mặc định; thao tác nào ngăn hành vi submit mặc định?
A. Gọi preventDefault trong handler submit
B. Gọi stopPropagation thay cho kiểm soát submit
C. Gọi stopImmediatePropagation rồi form tự hủy
D. Gọi event.composedPath để form không điều hướng
Đáp án đúng: A

17. Một nút trong modal phát click lan tới handler của trang cha dù đã xử lý tại modal; thao tác nào ngừng lan truyền sự kiện tới ancestor?
A. Gọi reportValidity để ngắt handler của trang
B. Gọi stopPropagation trong handler của modal
C. Gọi event.target để khóa listener của cha
D. Gọi preventDefault để chặn nổi bọt sự kiện
Đáp án đúng: B

18. Một handler muốn không cho các listener khác trên cùng phần tử tiếp tục nhận cùng sự kiện; cơ chế nào phù hợp?
A. removeEventListener tự bỏ listener hiện hành
B. stopImmediatePropagation chặn listener kế tiếp
C. stopPropagation ngừng listener ở cùng phần tử
D. preventDefault bỏ mọi listener của cùng phần tử
Đáp án đúng: B

19. Một scroll listener đã khai báo passive nhưng lại gọi preventDefault để ngăn cuộn, trình duyệt sẽ xử lý như thế nào?
A. Listener passive không hủy được hành vi mặc định
B. Ngừng phát mọi sự kiện scroll tới phần tử
C. Chuyển listener sang chế độ capture tự động
D. Tự hủy listener sau lần phát sự kiện đầu
Đáp án đúng: A

20. Một nút chỉ cần chạy handler một lần trước khi đăng ký lại; tùy chọn nào của addEventListener hỗ trợ việc này?
A. Tùy chọn passive tự gỡ khi default hoàn tất
B. Tùy chọn once tự gỡ listener sau lần chạy
C. Tùy chọn bubbles tự gỡ listener lần đầu
D. Tùy chọn capture tự gỡ sau khi nổi bọt
Đáp án đúng: B

21. Một trang tạo listener theo vòng đời popup, khi đóng cần tháo cả nhóm listener đã đăng ký cùng tín hiệu; cách nào phù hợp?
A. Đổi event.currentTarget thành null khi đóng
B. Dùng preventDefault cho từng listener khi đóng
C. Gọi dispatchEvent với tên close trên window
D. Truyền signal từ AbortController và gọi abort
Đáp án đúng: D

22. Trong đường truyền sự kiện DOM, pha capture thường diễn ra theo hướng nào trước khi đến target?
A. Từ ancestor phía ngoài tiến dần tới target
B. Từ target lên ancestor sau khi bubbling kết thúc
C. Bắt đầu từ target rồi chuyển tới DOM root
D. Từ node anh em ngay trước target tới target
Đáp án đúng: A

23. Một listener trong Shadow DOM phát CustomEvent và trang cha cần nhận được qua shadow boundary; điều kiện nào cần cho sự kiện?
A. CustomEvent có passive và capture phù hợp
B. CustomEvent có detail và cancelable phù hợp
C. CustomEvent có bubbles và composed phù hợp
D. CustomEvent có cancelable và once phù hợp
Đáp án đúng: C

24. Một sự kiện focus trên input cần được nghe qua cơ chế delegation ở container cha; loại sự kiện nào thường nổi bọt phù hợp?
A. load trên document nổi bọt từ input
B. focusin nổi bọt qua các phần tử tổ tiên
C. focus mặc định nổi bọt qua container cha
D. blur luôn nổi bọt giống focusin
Đáp án đúng: B

25. Một thao tác kéo cần phần tử tiếp tục nhận pointermove khi ngón tay rời khỏi vùng của nó; API nào hỗ trợ giữ quyền nhận pointer?
A. stopPropagation giữ con trỏ ở trong phần tử
B. setPointerCapture giữ pointer theo pointerId
C. releasePointerCapture bắt đầu giữ pointerId
D. requestPointerLock thay cho mọi pointer event
Đáp án đúng: B

26. Một đoạn cập nhật vị trí phần tử cho animation cần đồng bộ với lượt vẽ của trình duyệt; API nào thường dùng để đặt callback?
A. queueMicrotask bảo đảm chạy ngay trước mỗi paint
B. requestIdleCallback ưu tiên callback theo frame
C. setInterval bảo đảm callback trùng mỗi lần paint
D. requestAnimationFrame gắn callback với frame kế
Đáp án đúng: D

27. Khi FormData tạo từ form HTML nhưng một input không có name, chuyện gì xảy ra với giá trị input đó?
A. Input được gửi thành phần tử có key rỗng
B. FormData tự đặt tên bằng thuộc tính id của input
C. Input không có name không xuất hiện trong FormData
D. FormData gắn key bằng vị trí input trong form
Đáp án đúng: C

28. Một ô nhập có thuộc tính disabled và người dùng thấy dữ liệu ở đó nhưng không gửi khi tạo FormData từ form; nguyên nhân nào phù hợp?
A. Control disabled tự chuyển thành kiểu file upload
B. Control disabled bị loại khỏi dữ liệu được gửi
C. FormData chỉ lấy input đang nhận keyboard focus
D. FormData chỉ lấy những input có thuộc tính readonly
Đáp án đúng: B

29. Một form có input required còn rỗng; gọi form.requestSubmit() thay vì form.submit() dẫn tới khác biệt quan trọng nào?
A. submit buộc chạy submit event trước khi gửi
B. submit sẽ tự hủy nếu form có trường required
C. requestSubmit bỏ validation và không phát sự kiện
D. requestSubmit kiểm tra form và phát submit event
Đáp án đúng: D

30. Ứng dụng muốn hiển thị giao diện báo lỗi native cho trường không hợp lệ khi bấm Lưu; API nào phù hợp?
A. FormData tự bật thông báo lỗi trên từng input
B. checkValidity luôn hiển thị bong bóng lỗi native
C. setCustomValidity tự kiểm tra mọi trường trong form
D. reportValidity kiểm tra và hiện lỗi native
Đáp án đúng: D

31. Một input kiểu email cần kiểm tra quy tắc nghiệp vụ riêng và tích hợp với form validation native; API nào đặt lỗi tùy chỉnh?
A. setCustomValidity đặt thông báo lỗi cho input
B. setAttribute với aria-invalid tự chặn form submit
C. addEventListener input làm browser tự thêm lỗi
D. setSelectionRange tự đặt validation message
Đáp án đúng: A

32. Một người dùng đang gõ vào input tìm kiếm và muốn lọc tức thì theo từng thay đổi; sự kiện nào phù hợp hơn change khi chưa blur?
A. submit phát theo từng phím trong TextInput
B. input phát khi giá trị thay đổi trong lúc nhập
C. invalid phát sau mỗi ký tự đã được chấp nhận
D. change luôn phát sau mỗi ký tự trước blur
Đáp án đúng: B

33. Với checkbox có value là một chuỗi cố định, thuộc tính DOM nào phản ánh việc ô đang được đánh dấu?
A. textContent biểu thị trạng thái đánh dấu hiện tại
B. checked biểu thị trạng thái chọn của checkbox
C. value biểu thị luôn trạng thái true hoặc false
D. selectedIndex biểu thị trạng thái chọn checkbox
Đáp án đúng: B

34. Một label cần liên kết với input để người dùng click nhãn cũng focus input; hai thuộc tính HTML nào hỗ trợ liên kết rõ ràng?
A. name của label khớp value của input tương ứng
B. type của label khớp name của input tương ứng
C. for của label khớp id của input tương ứng
D. role của label khớp class của input tương ứng
Đáp án đúng: C

35. Một form có input type number và mã cần lấy giá trị dưới dạng số thay vì chuỗi; property nào hỗ trợ thao tác này?
A. valueAsNumber trả số hoặc NaN khi không hợp lệ
B. checked trả giá trị số hiện tại của input
C. step trả number đã nhập trong trường number
D. value trả number sau khi browser tự ép kiểu
Đáp án đúng: A

36. Một biểu mẫu có các checkbox nhiều lựa chọn dùng chung name; khi lấy từ FormData cần đọc tất cả giá trị cùng khóa bằng gì?
A. FormData.has trả mảng các giá trị của name
B. FormData.getAll lấy giá trị cùng name
C. FormData.get trả tất cả giá trị của name
D. FormData.keys trả giá trị cuối của mỗi name
Đáp án đúng: B

37. Một nhóm thêm role và aria-describedby cho ô nhập lỗi, nhưng chỉ đặt aria-invalid mà không liên kết thông báo; việc nào giúp screen reader biết nội dung lỗi?
A. aria-describedby liên kết thông báo lỗi với input
B. Dùng tabIndex âm trên toàn bộ phần thông báo
C. Dùng placeholder thay nhãn cho mọi ô nhập
D. Dùng CSS display none trên nội dung báo lỗi
Đáp án đúng: A

38. Tên của Web Component tự định nghĩa muốn được đăng ký với customElements.define thông thường cần đáp ứng quy tắc nào?
A. Tên phải giống tên class constructor của JS
B. Tên custom element phải chứa dấu gạch nối
C. Tên chỉ được dùng chữ thường không dấu nối
D. Tên bắt buộc bắt đầu bằng chữ viết hoa
Đáp án đúng: B

39. Một custom element cần khởi tạo listener hoặc đăng ký observer khi được đưa vào document; callback vòng đời nào phù hợp?
A. adoptedCallback chạy sau mỗi lần append vào DOM
B. constructor chạy lại mỗi lần nối lại element
C. attributeChangedCallback cho mọi lần gắn vào DOM
D. connectedCallback chạy khi element gắn vào document
Đáp án đúng: D

40. Một custom element được gỡ khỏi trang và còn observer đang theo dõi dữ liệu, callback nào thích hợp để làm sạch tài nguyên?
A. connectedCallback được gọi khi element bị gỡ
B. disconnectedCallback khi element rời document
C. adoptedCallback thay cho mọi loại cleanup
D. attributeChangedCallback luôn phát khi bị gỡ
Đáp án đúng: B

41. Một custom element muốn nhận callback khi thuộc tính status được thay đổi; khai báo nào xác định tập thuộc tính được quan sát?
A. connectedCallback trả về danh sách thuộc tính
B. static observedAttributes liệt kê thuộc tính theo dõi
C. shadowRoot.attributes chứa tên được quan sát
D. observedProperties liệt kê các property của instance
Đáp án đúng: B

42. Khi shadowRoot sử dụng mode closed, code bên ngoài truy cập element.shadowRoot thường nhận gì?
A. Một Promise chờ shadowRoot mở lại
B. Một ShadowRoot đọc được nhưng không sửa được
C. Một DocumentFragment chứa nội dung shadow
D. null dù cây shadow vẫn tồn tại bên trong
Đáp án đúng: D

43. Một widget trong Shadow DOM có CSS nội bộ và app bên ngoài dùng selector toàn cục; nguyên tắc nào giải thích việc selector không áp trực tiếp vào node shadow?
A. Shadow DOM mã hóa toàn bộ nội dung để bảo mật
B. Shadow DOM chuyển CSS thành inline style trong JS
C. Shadow DOM chỉ hoạt động với CSS Modules đã build
D. Shadow DOM tạo ranh giới style encapsulation
Đáp án đúng: D

44. Một custom element có thẻ slot trong Shadow DOM và caller truyền nội dung có thuộc tính slot; cơ chế nào quyết định vị trí nội dung phân phối?
A. DOM tự nối nội dung theo className trùng nhau
B. Nội dung phải đặt trong template.content mới phân phối
C. Tên slot của light DOM khớp slot name trong shadow
D. Node light DOM được phân phối theo thuộc tính class
Đáp án đúng: C

45. Một Web Component phát sự kiện báo lựa chọn với payload custom để trang ngoài nhận qua Shadow DOM; cách cấu hình nào phù hợp?
A. CustomEvent với detail, bubbles và composed
B. MutationObserver với event.detail và bubbles
C. Event với cancelable, passive và target mới
D. CustomEvent với capture và stopPropagation
Đáp án đúng: A

46. Một custom element muốn tham gia form như một control tùy chỉnh và báo validity theo chuẩn; API nào được thiết kế cho khả năng đó?
A. ElementInternals cho custom element tham gia form
B. MutationObserver kết hợp data-form trên host
C. FormData tự gắn mọi custom element thành input
D. ShadowRoot chỉ cần mode open để được gửi form
Đáp án đúng: A

47. Một thành phần cần chặn click từ code ngoài nhưng tin rằng mode closed của Shadow DOM đủ để bảo mật dữ liệu bí mật; kết luận nào đúng?
A. Shadow DOM thay thế authorization phía máy chủ
B. Closed shadow root không phải ranh giới bảo mật
C. Mode open tự áp chính sách CSP cho widget
D. Closed mode bảo đảm script ngoài không đọc dữ liệu
Đáp án đúng: B

48. Một lệnh fetch tới API trả HTTP 404, nhưng promise vẫn resolve khiến code coi như thành công; kiểm tra nào đúng với hợp đồng Fetch?
A. Kiểm tra response.ok hoặc status HTTP
B. Đọc response.type để biết mã lỗi HTTP
C. Bắt mọi phản hồi 404 bằng catch của fetch promise
D. Đọc response.bodyUsed để suy ra status HTTP
Đáp án đúng: A

49. Một response JSON đã được đọc bằng response.json(), sau đó gọi response.text() trên cùng body gặp lỗi; nguyên nhân nào phù hợp?
A. Response tự động hủy URL sau lần JSON parse đầu
B. Response luôn chuyển sang opaque sau khi json chạy
C. JSON parser khóa mọi header sau lần đọc dữ liệu
D. Body stream đã đọc nên không thể đọc lại
Đáp án đúng: D

50. Một ứng dụng cần vừa lưu response vào Cache API vừa đọc JSON để cập nhật UI; thao tác nào giúp có hai body stream có thể sử dụng?
A. Đặt header Accept thành application/json
B. Gọi response.text rồi thay response.body tự động
C. Gọi response.json hai lần trong hai promise
D. Tạo response.clone trước khi tiêu thụ body
Đáp án đúng: D

51. Khi người dùng rời màn hình tìm kiếm, client muốn hủy request Fetch đang chờ; cơ chế nào truyền tín hiệu hủy tới fetch?
A. removeEventListener hủy fetch đang chờ của page
B. Promise.race tự hủy mạng khi có kết quả nhanh
C. Dùng AbortController.signal rồi gọi abort
D. clearTimeout tự hủy mọi fetch đã khởi tạo
Đáp án đúng: C

52. Một chức năng gọi nhiều API độc lập và muốn nhận kết quả của mọi API kể cả khi một API lỗi; phương thức nào có hợp đồng trả từng trạng thái?
A. Promise.all trả mọi kết quả dù có reject
B. Promise.race luôn chờ mọi promise kết thúc
C. Promise.any trả danh sách cả fulfill và reject
D. Promise.allSettled trả trạng thái từng promise
Đáp án đúng: D

53. Một trang web tại origin A gọi endpoint ở origin B và trình duyệt từ chối đọc response dù server có trả dữ liệu; cơ chế nào cần cấu hình ở server B?
A. Gắn Access-Control-Allow-Origin vào request header
B. Đặt mode no-cors để đọc đầy đủ JSON response
C. CORS response headers cho phép origin A phù hợp
D. Thay Origin request header trực tiếp trong JavaScript
Đáp án đúng: C

54. Request cross-origin dùng method PUT và header riêng kích hoạt preflight; trình duyệt thường gửi loại request nào trước request chính?
A. GET để tải sẵn payload rồi mới gửi PUT
B. HEAD để lấy trước nội dung JSON của response
C. TRACE để server chọn HTTP method phù hợp
D. Preflight gửi OPTIONS để hỏi chính sách CORS
Đáp án đúng: D

55. Một fetch cross-origin cần gửi cookie phiên hợp lệ, phía client phải cân nhắc tùy chọn nào cùng cấu hình CORS của server?
A. mode no-cors cùng Access-Control-Allow-Origin wildcard
B. redirect manual cùng header Cookie do JavaScript đặt
C. cache force-cache thay cho cấu hình credential
D. credentials include cùng CORS allow-credentials
Đáp án đúng: D

56. Một endpoint nhận body JSON và server cần diễn giải đúng payload của POST, yêu cầu nên đặt header nào?
A. Access-Control-Allow-Origin đặt trong request
B. Content-Encoding json cho mọi body dạng JSON
C. Content-Type application/json cho body JSON
D. Accept application/json thay cho Content-Type
Đáp án đúng: C

57. Một URL có query parameter được tạo từ input tìm kiếm chứa ký tự đặc biệt; API nào giúp encode từng giá trị đúng cách?
A. URLSearchParams encode các giá trị truy vấn
B. JSON.stringify chuyển trực tiếp thành query URL
C. String.replace bỏ các ký tự đặc biệt khỏi input
D. decodeURIComponent dùng để encode input gửi đi
Đáp án đúng: A

58. Một client gửi request với If-None-Match và server nhận ETag phù hợp phiên bản cache; phản hồi HTTP nào cho phép dùng nội dung cache hiện có?
A. 201 Created báo tài nguyên đã có trong cache
B. 304 Not Modified báo đại diện chưa thay đổi
C. 206 Partial Content báo JSON chưa được tải
D. 307 Temporary Redirect báo cache hợp lệ
Đáp án đúng: B

59. Một ứng dụng cần đọc response dữ liệu lớn theo từng chunk mà không đợi toàn bộ tải xong; API nào phù hợp với Fetch streaming?
A. response.clone tự chuyển body thành mảng chunk
B. response.body.getReader để đọc ReadableStream
C. response.headers.values đọc nội dung body
D. response.json tự cung cấp từng chunk JSON
Đáp án đúng: B

60. Khi fetch tới cùng URL có dữ liệu cá nhân, tùy chọn cache nào thể hiện mong muốn bỏ qua HTTP cache của browser cho yêu cầu đó?
A. cache no-store yêu cầu không dùng HTTP cache
B. redirect follow tự làm mới nội dung cache
C. cache force-cache tự vô hiệu mọi cache cũ
D. mode same-origin tự buộc không lưu HTTP cache
Đáp án đúng: A

61. Một request bị chặn CORS khiến frontend không thấy response status như lỗi 401 thông thường; vì sao code không thể đọc status từ response đó?
A. Fetch luôn trả Response status 0 cùng body JSON
B. CORS chặn gọi mạng trước khi browser gửi request
C. Trình duyệt không trao Response đọc được cho script
D. Promise của fetch luôn resolve với status 403
Đáp án đúng: C

62. Một API trả 204 No Content mà frontend vẫn gọi response.json() và gặp lỗi parse, cách hiểu nào phù hợp?
A. Response 204 bắt buộc trả JSON rỗng hợp lệ
B. Response 204 không có body JSON để phân tích
C. Response 204 là redirect không cho đọc body
D. Response 204 luôn có body chứa chuỗi null
Đáp án đúng: B

63. Khi fetch bị hủy bởi AbortController trong lúc đang chờ, code xử lý cần phân biệt loại lỗi nào với lỗi mạng khác?
A. Promise tự trả undefined thay cho exception
B. HTTP status 499 luôn được trả về cho script
C. Lỗi hủy AbortError khi thao tác bị abort
D. Lỗi SyntaxError luôn xuất hiện khi hủy mạng
Đáp án đúng: C

64. Trong tab trình duyệt, localStorage.setItem được gọi ở main thread nhiều lần với dữ liệu lớn; giới hạn hiệu năng nào cần lưu ý?
A. localStorage là API async chạy hoàn toàn ở worker
B. localStorage đồng bộ, có thể chặn main thread
C. localStorage ghi trực tiếp xuống IndexedDB worker
D. localStorage tự chia tác vụ thành idle callbacks
Đáp án đúng: B

65. Một ứng dụng giữ bộ lọc tạm theo từng tab và muốn đóng tab là hết phiên lưu trữ; lựa chọn nào gần nhất với nhu cầu đó?
A. Cache API luôn xóa khi tab bị đóng
B. IndexedDB tự đóng và xóa dữ liệu theo tab
C. sessionStorage được phân vùng theo tab và origin
D. localStorage chỉ tồn tại trong vòng đời một tab
Đáp án đúng: C

66. Một ứng dụng phải lưu hàng nghìn bản ghi có cấu trúc và truy vấn theo chỉ mục khi offline; cơ chế nào phù hợp hơn localStorage?
A. Cache API cung cấp index theo thuộc tính JSON
B. localStorage có index và transaction chuẩn ACID
C. Cookie có thể truy vấn theo từng field của object
D. IndexedDB có object store, index, transaction
Đáp án đúng: D

67. Một thao tác IndexedDB cần ghi hai object store và hoặc cả hai thành công hoặc đều hủy; cơ chế nào cung cấp ranh giới nguyên tử?
A. Mở hai transaction readwrite độc lập nối tiếp
B. Dùng một readwrite transaction qua hai store
C. Dùng hai setItem trong localStorage cùng lúc
D. Dùng một Cache API put cho toàn database
Đáp án đúng: B

68. Một ứng dụng muốn lưu object có Date và ArrayBuffer vào IndexedDB, điểm khác với JSON.stringify quan trọng nào cần biết?
A. IndexedDB chỉ nhận object đã chuyển thành JSON text
B. IndexedDB tự tạo prototype tùy biến từ class gốc
C. IndexedDB luôn đổi Date và ArrayBuffer thành string
D. IndexedDB dùng structured clone để lưu dữ liệu
Đáp án đúng: D

69. Một nhóm dùng Cache API lưu response từ fetch và cho rằng lần fetch sau sẽ tự lấy bản lưu; nhận định nào đúng?
A. Cache API chỉ dùng được khi có IndexedDB cùng lúc
B. Cache API tự thay thế network fetch trong mọi trang
C. Cache API luôn vượt qua HTTP cache của browser
D. Cache API cần code đọc ghi, không tự thay fetch
Đáp án đúng: D

70. Một service worker mới được đăng ký trên trang vừa tải, nhưng request ở lần tải đó chưa đi qua fetch handler; vì sao có thể xảy ra?
A. Trang luôn bỏ qua worker nếu có file CSS
B. Trang lần đầu chưa được worker mới kiểm soát
C. Fetch handler chỉ hoạt động với POST request
D. Service worker phải chạy cùng cửa sổ mới có quyền
Đáp án đúng: B

71. Khi muốn cho app shell chạy offline qua Service Worker, sự kiện nào thường dùng để chuẩn bị tài nguyên trong giai đoạn cài đặt?
A. message event tự biến mọi response thành cache
B. push event chạy bất kể trang có kết nối mạng
C. install event có thể dùng waitUntil để cache sẵn
D. activate event là lúc duy nhất trình duyệt tải HTML
Đáp án đúng: C

72. Một website có service worker phiên bản mới đã install nhưng còn chờ trong khi các tab cũ đang dùng bản trước; trạng thái nào giải thích việc chưa activate?
A. Redundant worker được dùng làm bản mới chờ kích hoạt
B. Installing worker phải chờ trang mở lại trình soạn mã
C. Worker chờ client cũ thôi dùng bản trước
D. Activated worker luôn xử lý hai phiên bản song song
Đáp án đúng: C

73. Một ứng dụng nhận bản HTML cache cũ rồi làm mới cache trong nền khi mạng ổn, chiến lược cache nào tương ứng?
A. Network-only luôn trả cache rồi tải mạng âm thầm
B. Cache-only bắt buộc tải mạng trước khi trả dữ liệu
C. Cache-first tự xóa mọi entry trước khi đọc
D. Stale-while-revalidate: trả cache và cập nhật sau
Đáp án đúng: D

74. Một form đặt đơn được điền khi offline, app dự định gửi lại POST khi mạng có; biện pháp nào giảm nguy cơ tạo đơn trùng sau timeout?
A. Lưu nội dung POST vào Cache API như một response
B. Đổi URL của mỗi lần retry để tránh cache cũ
C. Lưu tác vụ bền vững cùng idempotency key ở server
D. Dựa vào navigator.onLine để bảo đảm không gửi trùng
Đáp án đúng: C

75. Ứng dụng thấy navigator.onLine true và quyết định đồng bộ thành công dù API nội bộ không truy cập được; nhận định nào chính xác?
A. onLine true chứng minh Service Worker đã activate
B. onLine true chứng minh mọi HTTP endpoint sẽ phản hồi
C. onLine không chứng minh API truy cập được
D. onLine true chứng minh response không bị chặn CORS
Đáp án đúng: C

76. Một Web Worker thực hiện tính toán CPU nặng để giao diện không bị chặn; giới hạn nào của Dedicated Worker cần nhớ?
A. Worker không thể chạy các phép toán JavaScript đồng bộ
B. Worker chỉ chạy khi tab không ở trạng thái visible
C. Worker được quyền truy cập DOM nhưng không có CSS
D. Worker không được thao tác trực tiếp với document DOM
Đáp án đúng: D

77. Một worker và main thread trao đổi đối tượng thuần bằng postMessage; thuật toán nào thường được dùng để sao chép dữ liệu?
A. DOM serialization sao chép toàn bộ cây giao diện
B. CSSOM clone tự chuyển mọi object thành node
C. postMessage dùng thuật toán structured clone
D. JSON.parse tự áp dụng cho mọi postMessage
Đáp án đúng: C

78. Một main thread muốn chuyển ArrayBuffer lớn tới worker mà tránh sao chép byte; khả năng nào của postMessage phù hợp?
A. Promise.resolve chuyển bộ nhớ giữa hai thread
B. MessageEvent.clone chép buffer theo tham chiếu
C. WeakMap chia sẻ buffer trực tiếp không cần gửi
D. Transfer list chuyển quyền sở hữu ArrayBuffer
Đáp án đúng: D

79. Sau khi transfer ArrayBuffer tới worker bằng postMessage, điều gì thường xảy ra với buffer ở phía gửi?
A. Buffer phía gửi bị detached khỏi vùng dữ liệu đã chuyển
B. Buffer phía gửi tiếp tục ghi cùng vùng nhớ theo mặc định
C. Buffer phía gửi tự được sao chép thêm một lần nữa
D. Buffer phía gửi trở thành SharedArrayBuffer tự động
Đáp án đúng: A

80. Một giao diện không còn cần worker xử lý biểu đồ sau khi đóng màn hình; API nào dừng Dedicated Worker từ main thread?
A. worker.terminate chấm dứt worker đang chạy
B. worker.removeEventListener tự đóng execution context
C. worker.dispatchEvent close dừng worker tự động
D. worker.postMessage(null) tự đóng worker ngay
Đáp án đúng: A

81. Một phép đo thời gian thao tác trong trình duyệt cần mốc thời gian độ phân giải cao không phụ thuộc giờ đồng hồ hệ thống; API nào phù hợp?
A. setTimeout trả thời gian CPU đã dùng của task
B. Date.now bảo đảm không bị thay đổi bởi đồng hồ hệ thống
C. performance.now trả mốc thời gian tương đối đơn điệu
D. new Date tự động cho thời gian monotonic trong trang
Đáp án đúng: C

82. Khi code ghi style liên tiếp rồi đọc offsetHeight ngay trong vòng lặp, trình duyệt có thể bị ép làm việc gì lặp lại?
A. Tính lại style và layout đồng bộ ngoài kế hoạch
B. Biên dịch lại JavaScript thành bytecode mỗi lượt
C. Tải lại CSS từ mạng sau mỗi lần đọc chiều cao
D. Xóa toàn bộ bitmap layer để giải phóng bộ nhớ
Đáp án đúng: A

83. Một trang phản hồi click chậm dù network nhanh, DevTools thấy main thread chạy tác vụ JavaScript liên tục trên 50 ms; vấn đề nào cần xem xét?
A. HTTP keep-alive làm chậm dispatch event trên main
B. CSS selector không được compile trên main thread
C. Long tasks làm chậm tương tác trên main thread
D. DOM event delegation luôn làm mất sự kiện click
Đáp án đúng: C

84. Nhóm muốn theo dõi độ trễ tương tác thực tế từ thao tác người dùng đến frame hiển thị tiếp theo theo Web Vitals; chỉ số nào phù hợp?
A. TTFB đo độ trễ cập nhật DOM sau click
B. LCP đo tổng thời gian mọi click đã xử lý
C. INP đo độ trễ tương tác tới lượt vẽ tiếp
D. CLS đo thời gian chờ các handler trong sự kiện
Đáp án đúng: C

85. Khi người dùng mới mở trang và ảnh chính tải chậm dù nội dung chữ đã hiện, chỉ số Core Web Vitals nào mô tả thời điểm phần tử nội dung lớn hiển thị?
A. LCP đo thời điểm nội dung lớn nhất được vẽ
B. INP đo thời điểm hình lớn tải vào HTTP cache
C. CLS đo thời gian ảnh cuối cùng hoàn thành
D. TTFB đo thời điểm ảnh lớn được paint trên UI
Đáp án đúng: A

86. Một module muốn theo dõi nhiều entry thuộc nhóm performance như longtask khi được hỗ trợ, API nào nhận bản ghi bất đồng bộ?
A. PerformanceObserver nhận các performance entries
B. IntersectionObserver cung cấp thời gian task chính
C. ResizeObserver cung cấp tổng thời gian JavaScript
D. MutationObserver cung cấp duration của longtask
Đáp án đúng: A

87. Một trang thêm hàng nghìn DOM node từng cái trong một vòng lặp và đọc layout ở giữa, thay đổi nào thường cải thiện chi phí thao tác?
A. Dùng setInterval để phân chia từng lần đọc layout
B. Gom DOM update và tách lượt đọc khỏi lượt ghi
C. Gọi getBoundingClientRect sau mỗi lần append node
D. Tạo listener riêng trên mọi node trước khi append
Đáp án đúng: B

88. Một nút mở menu nhưng sau nhiều lần mở đóng memory tăng vì listener vẫn giữ tham chiếu node đã gỡ; cách xác định nào phù hợp?
A. Rà listener và detached nodes trong heap snapshot
B. Tăng cache HTTP để ngăn mọi lần tạo DOM node
C. Đổi className thành id để browser tự thu gom
D. Giảm số CSS rule để xóa tham chiếu listener
Đáp án đúng: A
