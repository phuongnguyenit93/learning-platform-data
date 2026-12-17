Một trang quản trị đặt script ở đầu tài liệu và truy vấn nút Lưu ngay khi tải, nhưng querySelector trả null ở lần truy cập đầu; nhóm cần phân tích thời điểm DOM được dựng và chiến lược khởi tạo giao diện.
Ứng dụng gắn cả script async và script defer cho hai module có phụ thuộc lẫn nhau, khiến callback đăng ký trước khi module tiện ích sẵn sàng ở một số lần tải; nhóm cần xác định hợp đồng thứ tự thực thi.
Một bảng động được tạo từ dữ liệu API nhưng selector theo id chỉ tìm thấy hàng đầu, do nhiều hàng vô tình dùng cùng id; nhóm cần rà tính duy nhất của id và phạm vi truy vấn DOM.
Một nhóm dùng getElementsByClassName rồi xóa phần tử trực tiếp trong lúc lặp, khiến một số hàng không bị xóa; nhóm cần phân biệt HTMLCollection sống và NodeList được chụp tại thời điểm truy vấn.
Một màn hình cập nhật 5.000 dòng bằng cách append từng node vào bảng đang hiển thị, khiến thao tác cuộn bị giật; nhóm cần phân tích chi phí dựng DOM và cách gom thay đổi.
Một bảng dùng innerHTML để render dữ liệu nhận từ đối tác, sau đó ô tên khách có chứa thẻ độc hại làm mã lạ chạy trong trang; nhóm cần xem ranh giới dữ liệu không tin cậy và cách hiển thị.
Một danh sách thông báo đã được cập nhật qua textContent nhưng đường dẫn liên kết do người dùng nhập vẫn chứa giao thức không mong muốn; nhóm cần rà quy tắc xác minh URL trước khi gắn vào DOM.
Một thành phần giao diện sử dụng thẻ template để tạo nhiều thẻ sản phẩm, nhưng thao tác trên template.content bị nhóm hiểu nhầm là cập nhật phần tử đang hiển thị; cần phân tích quan hệ giữa bản mẫu và node được nhân bản.
Một tiện ích dùng dataset đọc mã đơn dưới tên data-order-id, nhưng khi thao tác lại truy cập sai tên thuộc tính JavaScript khiến mã luôn undefined; nhóm cần đối chiếu cách ánh xạ tên dữ liệu.
Một trình biên tập chèn phần tử mới vào giữa đoạn văn nhưng con trỏ nhập liệu nhảy về đầu, khiến người dùng mất vị trí đang soạn; nhóm cần xác định tác động của việc thay node lên selection và focus.
Một biểu đồ dùng SVG được dựng động nhưng vài phần tử không xuất hiện khi tạo bằng API dành cho phần tử HTML; nhóm cần phân biệt namespace khi tạo node SVG trong tài liệu.
Một giao diện thay cả container bằng innerHTML mỗi khi số lượng giỏ đổi, khiến giá trị form và listener ở thành phần con mất; nhóm cần đánh giá ranh giới cập nhật và danh tính node.
Một bộ lọc dùng querySelectorAll để lấy các hàng ngay từ lúc trang tải, nhưng hàng thêm sau không nhận cùng logic điều khiển; nhóm cần thiết kế cách theo dõi hoặc áp dụng hành vi cho node mới.
Một thành phần cần đo kích thước ô dữ liệu ngay sau khi chỉnh class, nhưng kết quả đo không khớp khung hình tiếp theo; nhóm cần xem lịch cập nhật style, layout và thời điểm đo.
Một hộp thoại chuyển giữa nhiều vùng DOM bằng appendChild, khiến vị trí phần tử cũ trống đi và một số tham chiếu giao diện đổi hành vi; nhóm cần phân biệt di chuyển node với sao chép node.
Một thanh điều hướng có nút nằm trong thẻ cha cũng nhận click, khiến một lần nhấn tạo hai hành động; nhóm cần truy vết bubbling, capturing và nơi đặt listener.
Một bảng hàng nghìn dòng tạo một listener click cho từng nút Xóa và ngày càng chậm khi tải thêm dữ liệu; nhóm cần cân nhắc ủy quyền sự kiện và cách xác định hàng được nhấn.
Một nút Xóa nằm trong hàng có thể mở trang chi tiết, nhưng stopPropagation áp ở handler không đúng cấp nên việc mở chi tiết vẫn xảy ra; nhóm cần lập sơ đồ đường đi của sự kiện.
Một form tải dữ liệu bằng JavaScript nhưng bấm Enter vẫn gửi yêu cầu tải trang theo cách mặc định, tạo hai bản ghi; nhóm cần phân biệt sự kiện submit với click và hành vi mặc định.
Một ô nhập tìm kiếm gửi yêu cầu khi người dùng đang gõ tiếng Việt bằng bộ gõ IME, khiến API nhận các chuỗi ký tự chưa hoàn chỉnh; nhóm cần rà chuỗi input và composition event.
Một bộ lọc muốn chỉ thực thi khi giá trị select thực sự thay đổi, nhưng handler keyup chạy ở cả phím điều hướng không đổi lựa chọn; nhóm cần đối chiếu các sự kiện input và change.
Một trang có vùng cuộn vô hạn sử dụng wheel handler để theo dõi kéo, nhưng cảnh báo trình duyệt cho biết không thể chặn cuộn trong passive listener; nhóm cần đánh giá nhu cầu preventDefault.
Một ứng dụng di động xử lý touchstart và click cho cùng nút rồi phát lệnh thanh toán hai lần, khiến dữ liệu bị tạo trùng; nhóm cần phân tích sự kiện chạm, pointer và thao tác kích hoạt.
Một thành phần kéo thả sử dụng pointermove nhưng khi con trỏ ra khỏi nút, thao tác kéo không còn được theo dõi; nhóm cần xác định cách duy trì luồng pointer trong vòng đời kéo.
Một modal hiển thị bằng script nhưng người dùng nhấn Tab vẫn đi vào các nút ở nền và không quay lại nút mở khi đóng; nhóm cần xem quản lý focus và khả năng truy cập bằng bàn phím.
Một phần tử div được gắn handler click để hoạt động như nút, nhưng người dùng bàn phím không thể kích hoạt bằng Enter hoặc Space; nhóm cần xác định hợp đồng tương tác ngữ nghĩa.
Một vùng kết quả tìm kiếm đổi nội dung bằng DOM nhưng trình đọc màn hình không thông báo số bản ghi mới; nhóm cần rà cấu trúc và trạng thái ARIA được cập nhật sau render.
Một hộp thông báo lỗi được gắn ẩn hiện bằng class, nhưng aria-expanded trên nút và trạng thái hiển thị không đồng nhất; nhóm cần kiểm tra đồng bộ trạng thái trực quan và trợ năng.
Một handler bắt lỗi trình duyệt được gắn thêm mỗi khi mở một trang con, khiến cùng lỗi được ghi log nhiều lần sau khi chuyển trang; nhóm cần kiểm tra vòng đời addEventListener và removeEventListener.
Một bộ điều khiển dùng AbortController cho listener gắn với phiên mở hộp thoại, nhưng khi đóng vẫn để controller cũ sống và thêm listener mới; nhóm cần rà ranh giới giải phóng tài nguyên sự kiện.
Một trang yêu cầu cập nhật khi node bên thứ ba chèn vào khu vực quảng cáo, nhưng MutationObserver gây thêm lượt render liên tiếp khi callback tự sửa vùng đang theo dõi; nhóm cần xác định vòng lặp quan sát.
Một đồ thị cần thay bố cục khi kích thước vùng chứa đổi, nhưng chỉ nghe sự kiện resize của window nên bỏ sót thay đổi từ sidebar; nhóm cần xác định đối tượng được quan sát thích hợp.
Một danh sách tải thêm nội dung khi phần tử cuối xuất hiện, nhưng callback chạy nhiều lần do thay đổi cuộn và tạo yêu cầu API trùng; nhóm cần rà điểm quan sát và trạng thái tải.
Một trang dùng history.pushState để chuyển tab nhưng nút Back không khôi phục đúng nội dung, dù URL đã thay đổi; nhóm cần phân biệt cập nhật lịch sử và sự kiện popstate.
Một công cụ lấy tham số bộ lọc từ URL rồi nối trực tiếp vào chuỗi truy vấn mới, khiến khoảng trắng và ký tự đặc biệt làm URL sai; nhóm cần xem mã hóa và mô hình URLSearchParams.
Một iframe nhúng từ miền khác gửi thông điệp lựa chọn khách, nhưng trang cha tin mọi message và thực hiện hành động nhạy cảm; nhóm cần xác minh origin, source và cấu trúc payload.
Một widget nhúng mở liên kết ngoài bằng window.open, sau đó trang đích có thể điều khiển lại tab nguồn ngoài ý muốn; nhóm cần rà quyền truy cập giữa các cửa sổ.
Một chức năng sao chép mã giảm giá chỉ hoạt động khi người dùng bấm thật, còn gọi tự động lúc tải lại bị từ chối; nhóm cần kiểm tra ngữ cảnh bảo mật và quyền Clipboard API.
Một ứng dụng định kỳ cập nhật đồng hồ trong tab nền, nhưng bộ đếm chạy chậm hơn khi người dùng chuyển tab khác; nhóm cần đánh giá chính sách throttling và Page Visibility API.
Một trang dùng customElements.define để đăng ký thẻ tùy biến, nhưng tên tag không hợp lệ và việc đăng ký thất bại ở bản build mới; nhóm cần rà quy tắc tên của Custom Elements.
Một web component được thêm và bỏ khỏi DOM nhiều lần, nhưng mỗi lần kết nối lại gắn thêm một listener vào window; nhóm cần phân tích connectedCallback và disconnectedCallback.
Một custom element đọc thuộc tính trạng thái từ HTML, nhưng attributeChangedCallback không được gọi cho thuộc tính đó; nhóm cần xem cơ chế observedAttributes và phản chiếu thuộc tính.
Một thành phần tùy biến viết logic truy cập thuộc tính trong constructor và giả định các node con đã sẵn sàng, khiến lần nâng cấp phần tử có hành vi khác; nhóm cần rà thời điểm khởi tạo và kết nối.
Một ứng dụng tạo phần tử custom element trước khi định nghĩa được tải, rồi gọi phương thức công khai của phần tử quá sớm; nhóm cần đánh giá quá trình nâng cấp phần tử và điểm chờ sẵn sàng.
Một component dùng Shadow DOM để đóng gói bảng giá, nhưng CSS toàn cục không áp vào node bên trong như nhóm kỳ vọng; nhóm cần phân biệt phạm vi style và cơ chế cung cấp giao diện.
Một thẻ sản phẩm có slot tên action nhưng nội dung nút của trang cha xuất hiện ở slot mặc định, khiến bố cục sai; nhóm cần đối chiếu thuộc tính slot và tên vùng nhận.
Một custom element đọc assignedNodes tại thời điểm mới tạo, nhưng nội dung slot được trang cha bổ sung sau đó mà component không cập nhật; nhóm cần xác định vòng đời phân phối slot.
Một hộp nhập liệu custom element trông như input thường nhưng không tham gia dữ liệu gửi của form, khiến backend thiếu trường; nhóm cần đánh giá khả năng liên kết form của Web Components.
Một component dùng ElementInternals để thông báo trạng thái validation, nhưng trên trình duyệt mục tiêu khả năng hỗ trợ không giống môi trường phát triển; nhóm cần thiết kế kiểm thử tính năng.
Một nút bên trong Shadow DOM phát sự kiện tùy biến, nhưng trang cha không nhận khi listener đặt ngoài shadow root; nhóm cần kiểm tra composed, bubbles và ranh giới sự kiện.
Một bộ theme sử dụng CSS custom properties xuyên Shadow DOM nhưng giá trị dự phòng biến mất sau thay theme, khiến thẻ không nhận màu; nhóm cần xác định chuỗi kế thừa biến kiểu.
Một thư viện tạo nhiều instance web component nhưng mỗi instance sao chép bảng CSS dài và làm khởi tạo chậm; nhóm cần đánh giá chi phí dùng lại stylesheet và mức hỗ trợ trình duyệt.
Một trang gửi Fetch tới API đặt hàng và coi mọi Promise resolve là thành công, khiến HTTP 422 vẫn hiển thị trạng thái đã lưu; nhóm cần phân biệt lỗi HTTP và lỗi mạng ở Response.
Một API trả 204 No Content sau khi xóa thành công, nhưng đoạn xử lý luôn gọi response.json và rơi vào catch; nhóm cần phân tích hợp đồng body theo từng status.
Một chức năng gửi FormData có tệp đính kèm, nhưng nhóm tự đặt Content-Type multipart/form-data mà thiếu boundary, khiến server từ chối; nhóm cần rà trách nhiệm thiết lập header.
Một client gửi JSON qua Fetch nhưng quên chỉ rõ Content-Type phù hợp, khiến backend hiểu body khác với dự kiến; nhóm cần đối chiếu header yêu cầu và định dạng payload.
Một danh sách kết quả cho phép tìm liên tục, nhưng request từ khóa cũ về muộn và ghi đè kết quả mới; nhóm cần điều khiển vòng đời request và danh tính truy vấn hiện hành.
Một bộ lọc thay tham số trang nhiều lần và tạo các Fetch chưa hoàn tất, khiến tab dùng nhiều băng thông không cần thiết; nhóm cần xác định thời điểm hủy bằng AbortController.
Một giao diện dùng AbortController để hủy request khi chuyển trang, nhưng catch lại hiển thị lỗi đỏ như khi server gặp sự cố; nhóm cần phân biệt hủy chủ động với thất bại thật.
Một service gọi Fetch với timeout nghiệp vụ, nhưng thiết kế chỉ dùng setTimeout báo lỗi mà request nền vẫn tiếp tục; nhóm cần quản lý cả đồng hồ thời gian và việc hủy mạng.
Một ứng dụng retry tự động yêu cầu POST tạo thanh toán sau lỗi kết nối, nhưng server đã nhận lần đầu và tạo hai giao dịch; nhóm cần phân tích tính idempotent và khóa xử lý trùng.
Một API trả mã 429 cùng Retry-After nhưng frontend liên tục thử lại sau vài mili giây, làm tình trạng giới hạn nặng hơn; nhóm cần xem backoff và chính sách phản hồi quá tải.
Một ứng dụng tải hồ sơ người dùng với credentials chưa đúng chính sách, khiến cookie phiên không được gửi khi gọi API khác origin; nhóm cần rà Fetch credentials và chính sách cookie của server.
Một trang gửi yêu cầu có header tùy chỉnh sang API ngoài origin, nhưng trình duyệt chặn ở preflight dù gọi bằng công cụ dòng lệnh thành công; nhóm cần phân tích CORS trên môi trường browser.
Một nhóm muốn sửa lỗi CORS bằng cách thêm Access-Control-Allow-Origin trong request của trình duyệt, nhưng vẫn không truy cập được dữ liệu; nhóm cần xác định bên kiểm soát response header.
Một dịch vụ hiển thị thông tin cá nhân sau login và cache response theo URL chung, khiến người dùng khác đôi khi thấy dữ liệu cũ; nhóm cần rà chính sách cache và phân tách phiên.
Một client sử dụng If-None-Match để tiết kiệm băng thông, nhưng khi API trả 304 thì code lại cố parse body JSON rỗng; nhóm cần xem quan hệ giữa validator và dữ liệu cache.
Một ứng dụng tải tệp lớn bằng Fetch rồi gọi arrayBuffer ngay, làm peak memory tăng mạnh; nhóm cần phân tích khả năng xử lý ReadableStream và quản lý bộ đệm.
Một bộ xử lý streaming đọc response.body bằng reader nhưng không dừng khi người dùng hủy tác vụ, khiến kết nối vẫn chiếm tài nguyên; nhóm cần thiết kế cách đóng hoặc hủy luồng.
Một chức năng dùng Promise.all để tải sáu nguồn dữ liệu, nhưng một yêu cầu lỗi khiến giao diện mất toàn bộ kết quả còn lại; nhóm cần đánh giá hợp đồng xử lý lỗi của từng nguồn.
Một trang nhập liệu dùng Fetch lấy cấu hình nhưng dữ liệu nhận về có schema đổi, khiến template lỗi sâu trong DOM; nhóm cần thiết kế bước xác thực payload ở ranh giới mạng.
Một ứng dụng phụ thuộc vào fetch từ trang file:// khi demo, nhưng hoạt động khác sau khi chạy qua localhost; nhóm cần phân tích origin, secure context và chính sách truy cập tài nguyên.
Một nhóm lưu giỏ hàng vào localStorage sau mỗi ký tự nhập, khiến thao tác chính chậm trên thiết bị yếu; nhóm cần đo chi phí đồng bộ của Storage API trong luồng chính.
Một ứng dụng ghi dữ liệu lớn vào localStorage rồi bất ngờ gặp QuotaExceededError trong môi trường trình duyệt hạn chế; nhóm cần quản lý giới hạn và đường lỗi lưu trữ.
Một form dùng sessionStorage để nhớ bản nháp, nhưng người dùng mong mở tab mới vẫn thấy dữ liệu giống tab cũ; nhóm cần làm rõ phạm vi phiên của từng cơ chế storage.
Một giao diện mở hai tab cùng origin, nhưng tab đang xem không tự cập nhật khi tab khác sửa localStorage; nhóm cần xác định luồng thông báo storage và trường hợp tab ghi.
Một ứng dụng lưu access token nhạy cảm trong localStorage và đồng thời có một lỗ hổng DOM XSS, làm rủi ro chiếm phiên tăng; nhóm cần đánh giá mô hình bảo mật lưu token.
Một dự án chuyển cache dữ liệu đơn hàng từ localStorage sang IndexedDB để xử lý nhiều nghìn bản ghi, nhưng vẫn truy vấn tuần tự từng khóa; nhóm cần xem giao dịch và chỉ mục tra cứu.
Một ứng dụng nâng phiên bản schema IndexedDB, nhưng tab cũ vẫn giữ kết nối và lần mở database mới bị blocked; nhóm cần phân tích versionchange và phối hợp giữa các tab.
Một module ghi vào nhiều object store của IndexedDB nhưng tạo các transaction riêng, khiến dữ liệu dở dang khi một thao tác thất bại; nhóm cần xác định ranh giới nguyên tử.
Một chức năng mở IndexedDB transaction rồi await một thao tác không liên quan trước khi ghi tiếp, khiến transaction tự đóng và lệnh sau báo lỗi; nhóm cần kiểm tra vòng đời transaction.
Một giao diện dùng cursor để duyệt hàng chục nghìn bản ghi ngoại tuyến nhưng không phân trang, khiến tab đứng hình; nhóm cần đo chi phí duyệt và chiến lược giới hạn kết quả.
Một ứng dụng sử dụng Cache Storage để lưu phản hồi API nhưng gọi match với URL khác query string, khiến cache miss dù dữ liệu tương tự; nhóm cần rà quy tắc định danh request.
Một app cùng origin lưu dữ liệu phiên vào Cache Storage, nhưng sau logout dữ liệu vẫn còn và phiên kế tiếp có thể dùng lại bản cache; nhóm cần thiết kế cô lập và dọn dữ liệu.
Một ứng dụng cần lưu ảnh offline dài hạn, nhưng browser tự thu hồi dữ liệu khi thiếu dung lượng làm ảnh biến mất; nhóm cần đánh giá quota, persistence và phương án phục hồi.
Một dịch vụ chạy trong chế độ duyệt riêng tư và các thao tác storage có hành vi khác môi trường bình thường, khiến toàn bộ trang lỗi; nhóm cần xử lý khi lưu trữ không khả dụng.
Một trang có hai tab cùng cập nhật trạng thái đồng bộ dữ liệu, nhưng chỉ dùng biến trong bộ nhớ từng tab nên trạng thái lệch; nhóm cần cân nhắc kênh giao tiếp cùng origin.
Một ứng dụng muốn chặn hai tab cùng xử lý hàng đợi đồng bộ ngoại tuyến, nhưng cả hai đều đọc cờ localStorage là chưa xử lý; nhóm cần phân tích tính nguyên tử của cơ chế điều phối.
Một service worker đăng ký thất bại khi chạy bằng HTTP trên hostname thông thường nhưng hoạt động trên localhost, khiến offline mode không khởi tạo; nhóm cần rà yêu cầu secure context.
Một bản cập nhật service worker đã tải về nhưng trang đang mở vẫn chạy phiên bản cũ, dẫn đến dữ liệu và asset không tương thích; nhóm cần kiểm tra lifecycle installing, waiting và activation.
Một nhóm gọi skipWaiting ngay sau khi phát hành asset mới, khiến tab đang chạy nhận hai thế hệ code trong cùng phiên; nhóm cần xác định chiến lược cập nhật có kiểm soát.
Một service worker chỉ kiểm soát URL dưới phạm vi đăng ký nhưng nhóm mong toàn site đều được cache qua fetch handler; nhóm cần rà scope và trạng thái client control.
Một ứng dụng offline dùng cache-first cho tất cả dữ liệu API, khiến bảng giá cũ vẫn hiển thị nhiều ngày dù có mạng; nhóm cần thiết kế chính sách freshness theo loại tài nguyên.
Một app dùng network-first cho trang chính nhưng khi mất mạng chỉ hiện lỗi trình duyệt, dù đã cache shell; nhóm cần phân tích đường fallback của điều hướng.
Một bản phát hành đổi tên các file asset theo hash, nhưng service worker cũ vẫn giữ cache nhiều phiên bản làm đầy dung lượng; nhóm cần xác định chính sách xóa cache trong activate.
Một app cho phép người dùng tạo đơn khi offline và lưu vào hàng đợi cục bộ, nhưng sau khi kết nối lại một số đơn gửi hai lần; nhóm cần thiết kế danh tính tác vụ và xử lý gửi lặp.
Một nhóm dựa vào Background Sync để chắc chắn mọi trình duyệt sẽ tự gửi đơn khi đóng tab, nhưng thiết bị mục tiêu không hỗ trợ API đó; nhóm cần kiểm tra khả năng hỗ trợ và đường dự phòng.
Một service worker xử lý push notification nhưng cố truy cập document để cập nhật DOM đang mở, dẫn đến lỗi runtime; nhóm cần phân biệt ngữ cảnh worker và trang điều khiển.
Một app cache response chứa dữ liệu riêng của tài khoản trong service worker, nhưng đổi người dùng không thay khóa cache và dẫn tới sai nội dung; nhóm cần xem ranh giới danh tính và dữ liệu.
Một tính năng ngoại tuyến lưu ảnh từ bên thứ ba, nhưng một số response opaque không đọc được nội dung hoặc metadata như dự kiến; nhóm cần phân tích cơ chế fetch cross-origin và cache.
Một đội kiểm thử offline chỉ bằng cách tắt Wi-Fi sau khi trang đã tải, nhưng lần khởi động đầu khi không có mạng vẫn lỗi; nhóm cần thiết kế bài thử lifecycle và warm cache.
Một hệ thống muốn hỗ trợ PWA install nhưng manifest thiếu icon hoặc start_url hợp lệ, khiến khả năng cài đặt khác giữa các browser; nhóm cần rà yêu cầu installability từng môi trường.
Một trang xử lý tệp CSV lớn trực tiếp trong handler click, khiến người dùng không thể cuộn hoặc bấm Hủy trong vài giây; nhóm cần xác định chỗ chuyển CPU work khỏi main thread.
Một nhóm tạo Dedicated Worker để parse dữ liệu nhưng code worker lại gọi document.querySelector, làm tác vụ lỗi trước khi gửi kết quả; nhóm cần phân biệt các API có trong worker.
Một tính toán gửi mảng byte lớn qua postMessage tới Web Worker và thấy thời gian copy cao, trong khi sau đó trang chính không dùng mảng; nhóm cần đánh giá transferable ownership.
Một ứng dụng transfer ArrayBuffer sang worker rồi vẫn cố đọc buffer cũ trên main thread, khiến dữ liệu có độ dài không như dự kiến; nhóm cần phân tích việc chuyển quyền sở hữu vùng nhớ.
Một worker trả kết quả cho trang bằng postMessage nhưng kết quả của lệnh tìm kiếm cũ được xử lý sau lệnh mới, làm danh sách lùi trạng thái; nhóm cần thiết kế mã định danh yêu cầu.
Một app chạy nhiều Worker cho mỗi tệp tải lên, khiến số thread và RAM tăng mạnh trên máy di động; nhóm cần xây cơ chế giới hạn đồng thời và thu hồi worker.
Một service xử lý nền được khởi tạo bằng module worker nhưng đường dẫn import tương đối khác giữa dev server và bản phát hành; nhóm cần kiểm tra cách bundler đóng gói worker script.
Một ứng dụng gửi object có function và tham chiếu DOM qua postMessage sang worker, nhưng nhận DataCloneError; nhóm cần phân biệt dữ liệu có thể structured clone với dữ liệu không thể truyền.
Một bộ xử lý phối hợp SharedArrayBuffer giữa main thread và worker, nhưng tính năng bị khóa vì trang thiếu chính sách cross-origin isolation; nhóm cần rà điều kiện bảo mật để chia sẻ bộ nhớ.
Hai worker cùng sửa vùng nhớ chia sẻ mà không dùng Atomics khiến bộ đếm thi thoảng sai, dù mỗi phép cộng có vẻ rất ngắn; nhóm cần xác định hợp đồng đồng bộ.
Một worker thực hiện vòng lặp tính toán không có điểm ngắt, nên người dùng bấm Hủy nhưng tác vụ vẫn chạy tới cuối; nhóm cần xác định cơ chế hủy cộng tác hoặc terminate phù hợp.
Một ứng dụng vẽ ảnh bằng OffscreenCanvas trong worker nhưng trên một browser đích tính năng thiếu hoặc cách chuyển canvas khác; nhóm cần thiết kế kiểm tra hỗ trợ và fallback.
Một trang sử dụng SharedWorker để giữ kết nối chung nhiều tab, nhưng một số môi trường chặn mô hình này làm trạng thái đồng bộ hỏng; nhóm cần kiểm tra vòng đời và tương thích.
Một trang xử lý Promise.then liên tiếp hàng nghìn lần trong một vòng, khiến animation không được vẽ dù không chạy tác vụ đồng bộ dài; nhóm cần phân tích microtask và cơ hội trình duyệt paint.
Một animation dùng setInterval chỉnh vị trí phần tử liên tục, nhưng khung hình bị giật và tiêu thụ CPU khi tab nền; nhóm cần phân tích lịch vẽ và rAF.
Một bảng lớn đọc offsetHeight sau mỗi lần đổi style trong vòng lặp, khiến browser liên tục layout lại; nhóm cần tìm hiện tượng layout thrashing và kế hoạch gom đọc ghi.
Một trang đăng ký scroll listener thực hiện công việc nặng và ghi layout ngay trong sự kiện, khiến cuộn bị khựng trên điện thoại; nhóm cần xem cách giảm công việc ở luồng tương tác.
Một nút phản hồi chậm khi người dùng bấm trong lúc trang parse JSON lớn, dù mạng đã trả về sớm; nhóm cần phân biệt thời gian tải với long task trên main thread.
Một nhóm ghi nhận LCP tốt nhưng người dùng vẫn than tương tác đầu tiên bị đứng, khiến chỉ số tổng hợp đánh giá sai trải nghiệm; nhóm cần quan sát INP và thời điểm xử lý input.
Một màn hình hiển thị banner sau khi ảnh chưa có kích thước, khiến nội dung phía dưới dịch chuyển mạnh; nhóm cần đo CLS và xác định nguồn thay đổi bố cục.
Một đội chỉ dùng Date.now để đo tốc độ render hai phương án, nhưng số liệu nhiễu vì JIT, GC và animation; nhóm cần thiết kế benchmark dựa trên API thời gian phù hợp.
Một app dùng PerformanceObserver thu long task nhưng bỏ qua dữ liệu khi page unload, làm báo cáo thiếu các phiên chậm; nhóm cần rà vòng đời quan sát và cách gửi telemetry.
Một yêu cầu tải ảnh cross-origin xuất hiện trong giao diện nhưng Resource Timing thiếu các chi tiết mong muốn; nhóm cần kiểm tra chính sách timing cho tài nguyên ngoài origin.
Một thư viện kích hoạt fetch dữ liệu trong IntersectionObserver khi mục gần viewport, nhưng liên tục tải lại mục đã xem khi cuộn ngược; nhóm cần xác định trạng thái tải và ranh giới theo dõi.
Một widget thỉnh thoảng chậm do hàng trăm observer, timer và listener còn sống sau khi hủy màn hình, khiến bộ nhớ tăng theo thời gian; nhóm cần thiết kế kiểm thử vòng đời tài nguyên.
Một trang thêm dữ liệu người dùng vào HTML bằng innerHTML và CSP chặn một số đường thực thi, nhưng nhóm coi CSP là thay thế duy nhất cho encode đầu ra; cần đánh giá nhiều lớp bảo vệ DOM XSS.
Một app dùng Trusted Types để hạn chế sink HTML nguy hiểm nhưng plugin cũ vẫn viết chuỗi trực tiếp vào đó, làm tính năng lỗi sau khi bật chính sách; nhóm cần rà ranh giới thư viện và cập nhật an toàn.
Một form dùng input type=email và required nhưng backend vẫn nhận dữ liệu sai khi request bị gọi trực tiếp; nhóm cần phân biệt xác thực trình duyệt với xác thực ở server.
Một trang tải file từ người dùng và tạo object URL để xem trước, nhưng không thu hồi sau khi đóng hộp thoại khiến bộ nhớ tăng; nhóm cần rà lifetime của Blob và URL tạm.
Một giao diện nhập file nhầm giả định file input có thể được điền giá trị tùy ý bằng JavaScript, khiến luồng tải lên tự động thất bại; nhóm cần phân tích giới hạn bảo mật của browser.
Một trang dùng fetch với cookie phiên cho lệnh đổi mật khẩu, nhưng backend không có cơ chế chống CSRF và tin rằng CORS đã đủ; nhóm cần phân biệt quyền đọc response và quyền gửi request.
Một form có nút Lưu được nhấn nhiều lần trong lúc request chưa xong, tạo nhiều bản ghi giống nhau; nhóm cần thiết kế trạng thái UI và chống lặp cả ở frontend và server.
Một app gọi API từ browser rồi in toàn bộ lỗi HTTP và thông tin người dùng vào console production, làm lộ dữ liệu không cần thiết; nhóm cần rà mức thông tin chẩn đoán.
Một bài test unit chạy trong DOM giả lập đạt, nhưng phần thực tế dùng custom element và Shadow DOM có hành vi khác trên browser thật; nhóm cần xác định phạm vi kiểm thử mô phỏng và tích hợp.
Một bài test E2E nhấn nút rồi lập tức assert text, nhưng callback Fetch chưa hoàn tất nên thất bại ngẫu nhiên; nhóm cần chờ trạng thái quan sát được thay vì sleep cố định.
Một bộ test xác minh thành công Fetch bằng mock chỉ trả status 200, nên không phát hiện lỗi khi API thật trả 204 hoặc 429; nhóm cần thiết kế ma trận response và lỗi mạng.
Một nhóm kiểm thử service worker trong môi trường không có secure context nên test bỏ qua cả đường offline, nhưng pipeline vẫn báo xanh; nhóm cần xây môi trường browser phù hợp.
Một bài kiểm thử worker chỉ xác nhận kết quả tính đúng, nhưng không kiểm tra DataCloneError và đường hủy khi rời trang; nhóm cần mở rộng kịch bản worker lifecycle.
Một trang trước khi phát hành chạy tốt trên desktop nhưng thao tác nhập trên điện thoại chậm do CPU yếu và mạng cao độ trễ; nhóm cần thiết kế đo hiệu năng và kiểm thử điều kiện thiết bị.
Một bản triển khai thay phiên bản asset và service worker đồng thời, khiến vài người dùng đang mở tab cũ gặp lỗi chunk khi chuyển màn hình; nhóm cần kiểm thử nâng cấp giữa nhiều phiên bản client.