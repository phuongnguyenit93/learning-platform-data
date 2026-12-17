Trang sản phẩm cần có nội dung trong HTML đầu tiên trước khi tải JavaScript; cách kết xuất nào phù hợp?
A. Render React ra HTML ngay trên server
B. Render React chỉ sau khi bundle tải về browser
C. Trả div rỗng rồi chờ effect gọi API ở client
D. Chuyển toàn bộ JSX thành DOM bằng browser trước
Đáp án đúng: A

Server dùng Node.js và muốn gửi HTML theo từng đoạn; API React DOM nào phù hợp?
A. Dùng renderToReadableStream thay Node.js stream
B. Dùng renderToStaticMarkup rồi pipe Suspense
C. Dùng renderToPipeableStream với Node.js stream
D. Dùng hydrateRoot để phát HTML từ máy chủ
Đáp án đúng: C

Ứng dụng SSR chạy trong runtime dùng Web Streams; API nào cung cấp kết quả dạng ReadableStream?
A. Dùng renderToReadableStream trên server
B. Dùng renderToPipeableStream với Web Response
C. Dùng createRoot trả ReadableStream từ DOM
D. Dùng hydrateRoot trả nội dung Web Response
Đáp án đúng: A

Một thành phần suspend khi trang dùng renderToString; kết quả nào đúng với giới hạn API này?
A. HTML được gửi dần khi promise hoàn tất
B. HTML có thể chứa fallback của Suspense
C. HTML sẽ tự đính kèm các event handler
D. HTML luôn chờ mọi dữ liệu rồi mới trả về
Đáp án đúng: B

Trang biên nhận chỉ cần HTML tĩnh, không có yêu cầu React tiếp quản tương tác; lựa chọn nào phù hợp?
A. Dùng hydrateRoot với markup mới để tránh JS
B. Dùng createRoot trong server để sinh HTML
C. Dùng useEffect phía server để kết xuất HTML
D. Dùng renderToStaticMarkup cho HTML tĩnh
Đáp án đúng: D

HTML trang đã được SSR nhưng nút bấm chưa có tương tác; client cần khởi động React bằng gì?
A. Gọi createRoot rồi render để giữ HTML cũ
B. Gọi renderToString ngay tại browser để hydrate
C. Gọi hydrateRoot trên vùng chứa HTML từ server
D. Gọi renderToPipeableStream trên DOM hiện tại
Đáp án đúng: C

SSR in giờ hiện tại bằng Date.now() ngay trong JSX; vì sao dễ phát sinh hydration mismatch?
A. Client không thể hiển thị bất kỳ nội dung giờ nào
B. Server luôn loại bỏ mọi node chứa timestamp
C. React tự chuyển timestamp thành một static file
D. Giờ server và client khác giữa hai lượt render
Đáp án đúng: D

Giá hiển thị theo ngôn ngữ của máy chủ nhưng browser dùng locale khác; cách xử lý nào giảm lỗi hydration?
A. Dùng cùng locale khi server và client render
B. Ép browser thay đổi locale chỉ sau mọi click
C. Để React tự đoán locale từ nội dung HTML
D. Vô hiệu hóa toàn bộ hydration của trang giá
Đáp án đúng: A

Một widget đọc localStorage để quyết định nội dung ngay trong render; cách nào tránh khác biệt HTML SSR?
A. Đọc localStorage ở server như biến toàn cục
B. Dùng typeof window để đổi nội dung render đầu
C. Đọc dữ liệu browser khi tạo HTML server
D. Đọc dữ liệu browser sau mount trong effect
Đáp án đúng: D

Nhiều field cần ID ổn định để liên kết label và input giữa SSR và client; nên chọn gì?
A. Dùng Math.random trong mỗi lượt render
B. Dùng Date.now trong mỗi lần dựng field
C. Sinh ID nhất quán bằng useId của React
D. Dùng số thứ tự toàn cục của mỗi request
Đáp án đúng: C

Đội cần thu thập lỗi có thể phục hồi trong hydration mà không chỉ dựa console; cấu hình nào phù hợp?
A. Truyền onRecoverableError vào hydrateRoot
B. Truyền onShellReady vào createRoot ở client
C. Truyền onAllReady vào event handler của button
D. Truyền onPostRender vào component đầu tiên
Đáp án đúng: A

Node.js stream có shell HTML sẵn, nhưng các phần tử trong Suspense còn đang tải; callback nào thường bắt đầu pipe response?
A. Bắt đầu pipe trong mỗi callback onError
B. Bắt đầu pipe sau callback onShellError
C. Pipe response khi onShellReady được gọi
D. Bắt đầu pipe khi hydrateRoot hoàn tất
Đáp án đúng: C

Một crawler cần HTML đã hoàn tất thay vì nhận shell và đoạn cập nhật; callback nào được dùng để chờ nội dung stream?
A. Đợi onAllReady trước khi bắt đầu pipe
B. Đợi onShellReady rồi hủy stream ngay
C. Đợi onRecoverableError từ browser
D. Đợi useEffect của component trên server
Đáp án đúng: A

Sidebar chậm vì phải truy vấn dữ liệu, nhưng khung trang cần xuất hiện sớm; cấu trúc nào hỗ trợ streaming?
A. Đưa Sidebar ra ngoài tất cả Suspense
B. Đợi Sidebar xong mới render cả trang
C. Bọc Sidebar trong Suspense kèm fallback
D. Chuyển CSS sidebar thành script blocking
Đáp án đúng: C

Danh sách chỉ tải API trong useEffect ở client; vì sao SSR Suspense không tự chờ yêu cầu này?
A. Effect luôn chạy trong render của server
B. Suspense chỉ quan sát HTTP status từ API
C. Effect không chạy khi SSR render HTML
D. Suspense tự chặn mọi promise ở event click
Đáp án đúng: C

Một trang có biểu đồ tải chậm và phần tiêu đề tải nhanh; thay đổi nào cải thiện tốc độ hiện khung trang?
A. Tách vùng biểu đồ chậm với Suspense riêng
B. Đặt toàn bộ ứng dụng dưới một vùng chờ lớn
C. Đồng bộ mọi truy vấn trước khi tạo shell
D. Chuyển tất cả component sang client render
Đáp án đúng: A

Lỗi xảy ra trước khi shell HTML được tạo trong streaming Node; callback nào giúp server phát trang lỗi thay thế?
A. Bắt lỗi chỉ qua onAllReady ở browser
B. Bắt lỗi shell tại onShellError trước HTTP
C. Đợi onRecoverableError từ component client
D. Ghi tiếp HTML bằng res.send sau khi pipe
Đáp án đúng: B

Một thành phần con trong Suspense lỗi khi render trên server nhưng shell đã sẵn; React có thể khôi phục theo cách nào?
A. Luôn hủy toàn bộ response HTTP đang mở
B. Bỏ nội dung lỗi và đánh dấu luôn thành công
C. Gửi fallback rồi thử render lại trên client
D. Tự retry truy vấn dữ liệu vô hạn trên server
Đáp án đúng: C

SSR streaming bị treo vì dịch vụ phụ thuộc không trả lời; sau deadline cần chủ động ngắt phần render còn lại bằng gì?
A. Gọi hydrateRoot để hủy job server
B. Gọi abort() của stream tại server
C. Gọi useLayoutEffect để ngắt HTTP
D. Gọi createRoot để giải phóng stream
Đáp án đúng: B

Trong lúc JavaScript còn tải, người dùng nhấn nút ở vùng HTML từ Suspense; React có thể ưu tiên quá trình nào?
A. Hydrate vùng được tương tác khi mã đã sẵn
B. Render lại toàn bộ trang bằng API server
C. Hủy tất cả Suspense boundary còn lại
D. Bỏ sự kiện tương tác cho mọi vùng chưa tải
Đáp án đúng: A

Một component cần useState và xử lý click trong ứng dụng hỗ trợ React Server Components; file nên đánh dấu gì?
A. Đặt chỉ thị 'use server' tại module tương tác
B. Dùng 'use client' cho module có tương tác
C. Đặt renderToString ở đầu component tương tác
D. Đặt Suspense thay cho toàn bộ state client
Đáp án đúng: B

Một Server Component đang cố gọi useState khi lấy dữ liệu trên máy chủ; nhận định nào đúng?
A. Server Component tự lưu state giữa các client
B. Server Component không hỗ trợ state tương tác
C. Server Component dùng useEffect thay cho useState
D. Server Component tự hydrate mà không cần JS
Đáp án đúng: B

Nhóm gắn 'use server' lên file chỉ để đánh dấu tất cả export là Server Components; vấn đề ở đâu?
A. 'use server' khai báo mọi component là client
B. 'use server' chỉ bật CSS rendering trên Node
C. 'use server' thay thế lệnh tạo Suspense boundary
D. 'use server' dùng đánh dấu Server Functions
Đáp án đúng: D

Trang catalog là Server Component nhưng cần nút mở giỏ có state; cấu trúc nào được hỗ trợ?
A. Server Component tự xử lý onClick trong browser
B. Client Component tự import mọi server-only module
C. Server Component render Client Component của giỏ
D. Chỉ được đặt Client Component ở root toàn app
Đáp án đúng: C

Một Client Component cần bao nội dung Server Component nhưng không thể import trực tiếp nó; cách phối hợp nào phù hợp?
A. Import server-only database module vào client
B. Gọi server component như hook trong trình duyệt
C. Truyền server element qua children từ cha
D. Dùng useEffect để render trực tiếp mã server
Đáp án đúng: C

Một file có 'use client' import thêm nhiều thư viện giao diện; hệ quả nào cần xem xét khi tối ưu bundle?
A. Mọi dependency tự chuyển thành Server Component
B. Toàn bộ import chỉ thực thi trong process server
C. Chỉ HTML của vùng client được tải về browser
D. Các dependency của vùng client có thể vào bundle JS
Đáp án đúng: D

Server Component cần truyền dữ liệu sản phẩm sang Client Component tương tác; nhóm nên thiết kế prop thế nào?
A. Truyền kết nối database trực tiếp qua props
B. Truyền hàm server tùy ý mà không có reference
C. Truyền object request gốc cho code browser
D. Truyền prop dạng serializable qua client boundary
Đáp án đúng: D

Provider server có khóa API bí mật để lấy giá; cách nào ngăn lộ thông tin qua kết quả gửi xuống trình duyệt?
A. Đưa khóa API vào props nếu client không hiển thị
B. Giữ khóa trên server, chỉ gửi dữ liệu công khai
C. Đặt khóa API trong tên Server Component
D. Đưa token vào HTML comment thay vì JSON
Đáp án đúng: B

Đội nghĩ React Server Components luôn đồng nghĩa HTML SSR ở request đầu; phân biệt nào chính xác?
A. RSC luôn bắt browser render HTML đầu tiên
B. SSR luôn yêu cầu JavaScript Server Functions
C. RSC và SSR là hai tên của cùng một API
D. RSC tạo payload; SSR tạo HTML ban đầu
Đáp án đúng: D

Một Client Component gọi hàm cập nhật đơn hàng nhưng logic cần chạy tại máy chủ; cơ chế nào khai báo hàm đó?
A. Đánh dấu Server Function bằng 'use server'
B. Đánh dấu handler browser bằng 'use client'
C. Đánh dấu resolver bằng renderToStaticMarkup
D. Đánh dấu request bằng useEffect trên server
Đáp án đúng: A

Server Function được import vào Client Component và gọi khi bấm nút; điều gì thực sự xảy ra?
A. Hàm chạy trực tiếp trên browser cùng DB
B. Client gửi request để server thực thi hàm
C. Hàm được nhúng nguyên source trong HTML
D. React tự lưu dữ liệu mới chỉ vào localStorage
Đáp án đúng: B

Một Server Function xóa đơn chỉ dựa vào ID do client gửi, dù người dùng đã đăng nhập; kiểm tra nào còn bắt buộc?
A. Tin ID đã được tạo bởi giao diện client
B. Chỉ ẩn nút Delete ngoài danh sách đơn
C. Chỉ dựa vào type của tham số JavaScript
D. Kiểm tra quyền xóa đơn ở server
Đáp án đúng: D

Form gọi Server Function để tạo thanh toán, nhưng trường số lượng có thể bị sửa ngoài giao diện; nên làm gì?
A. Tin form HTML đã khai báo thuộc tính min
B. Validate dữ liệu ở Server Function
C. Tin state của Client Component đã an toàn
D. Chỉ kiểm tra dữ liệu khi dựng HTML SSR
Đáp án đúng: B

Một form React cần hiển thị lỗi nghiệp vụ được Server Function trả về và trạng thái submit; hook nào phù hợp?
A. Dùng useId để giữ kết quả và lỗi submit
B. Dùng useMemo để gọi lại Server Function
C. Dùng useContext để tự retry form bất kỳ
D. Dùng useActionState cho trạng thái action
Đáp án đúng: D

Nút gửi nằm trong component con của form và cần biết khi nào form action đang chạy; dùng gì?
A. Dùng useId để đọc request đang pending
B. Dùng useFormStatus trong cây con của form
C. Dùng useDeferredValue để biết status form
D. Dùng useLayoutEffect để đọc trạng thái server
Đáp án đúng: B

Người dùng thêm sản phẩm vào danh sách và muốn thấy thay đổi tạm trước khi mutation hoàn tất; hook nào phù hợp?
A. Dùng useId để thay đổi dữ liệu ngay trên server
B. Dùng useRef làm thay toàn bộ state từ backend
C. Dùng useOptimistic cho trạng thái hiển thị tạm
D. Dùng useMemo để ghi dữ liệu ngay xuống database
Đáp án đúng: C

Server Function đã ghi thành công nhưng UI dựng từ dữ liệu cache vẫn hiện giá trị cũ; cần xem xét gì?
A. Đợi React tự bỏ mọi cache sau mỗi mutation
B. Tăng số Suspense boundary để xoá cache cũ
C. Chỉ thêm CSS animation khi action hoàn tất
D. Làm mới cache qua router hoặc framework
Đáp án đúng: D

Trang tài khoản được SSR chứa tên và lịch sử riêng, nhưng CDN đang lưu cache chung cho mọi người; cần thay đổi gì?
A. Tách cache theo tài khoản hoặc tắt cache chung
B. Lưu HTML theo một khóa chung cho mọi tài khoản
C. Chuyển mọi dữ liệu cá nhân vào thẻ meta ẩn
D. Chỉ đổi màu giao diện sau khi người dùng login
Đáp án đúng: A

Sau deploy, server gửi HTML từ bản build mới nhưng CDN vẫn phục vụ bundle JS cũ, gây hydration mismatch; cần kiểm tra gì?
A. Chỉ tăng timeout fetch dữ liệu của trình duyệt
B. Khớp bản build HTML SSR với JavaScript client
C. Chỉ chuyển toàn bộ CSS thành inline styles
D. Chỉ tắt mọi cảnh báo hydration trên browser
Đáp án đúng: B

Một đội muốn kiểm thử trang streaming có dữ liệu chậm và nút tương tác; kịch bản nào kiểm chứng đủ luồng?
A. Kiểm HTML ban đầu, từng chunk và hydration
B. Chỉ kiểm tra response HTTP status 200 của server
C. Chỉ snapshot một component ở chế độ client-only
D. Chỉ kiểm tra CSS rồi bỏ qua luồng request server
Đáp án đúng: A
