Trong App Router, tệp nào định nghĩa nội dung trang có URL /products khi không có route group đặc biệt?
A. Tệp app/products/layout.tsx để render riêng trang
B. Tệp app/products/page.tsx tạo giao diện tại URL
C. Tệp app/products/route.ts để dựng giao diện React
D. Tệp app/products/loading.tsx để tạo trang chính
Đáp án đúng: B

Một trang sản phẩm cần URL /products/abc với phần abc thay đổi theo sản phẩm; cấu trúc thư mục nào phù hợp?
A. Đặt app/products/(slug)/page.tsx làm trang động
B. Đặt app/products/@slug/page.tsx làm trang động
C. Đặt app/products/_slug/page.tsx làm trang động
D. Dùng app/products/[slug]/page.tsx cho URL động
Đáp án đúng: D

Khi điều hướng giữa hai trang con chia sẻ layout trong App Router, bạn muốn giữ trạng thái cục bộ ở thanh điều hướng; lựa chọn nào phù hợp?
A. Đặt thanh điều hướng trong page.tsx từng trang
B. Đặt thanh điều hướng trong loading.tsx chung
C. Đặt thanh điều hướng trong layout.tsx chung
D. Đặt thanh điều hướng trong error.tsx từng trang
Đáp án đúng: C

Một biểu mẫu trong vùng giao diện cần được tạo lại và reset state khi đi sang trang con khác; dùng tệp nào thay layout tái sử dụng?
A. Dùng layout.tsx để luôn remount khi điều hướng
B. Dùng loading.tsx để lưu trạng thái form giữa trang
C. Đặt template.tsx để tạo cây UI mới khi đổi trang
D. Dùng default.tsx để giữ form khi đổi trang con
Đáp án đúng: C

Dự án muốn nhóm các route quản trị vào thư mục logic mà không thêm chữ admin vào URL; quy ước nào phù hợp?
A. Dùng dynamic segment dạng [admin] trong app
B. Dùng parallel route dạng @admin trong app
C. Dùng đường dẫn route-handler dạng api/admin
D. Đặt route group (admin) trong thư mục app
Đáp án đúng: D

Dashboard cần hiển thị hai vùng giao diện độc lập trong cùng layout, mỗi vùng có điều hướng riêng; App Router hỗ trợ qua cơ chế nào?
A. Dùng route groups để biến mọi trang thành slot
B. Dùng dynamic segments để chạy hai router riêng
C. Dùng parallel routes với slot @analytics
D. Dùng metadata files để ghép hai trang song song
Đáp án đúng: C

Danh sách ảnh mở ảnh chi tiết như modal khi điều hướng nội bộ, nhưng tải URL trực tiếp hiển thị trang ảnh đầy đủ; kỹ thuật nào thích hợp?
A. Dùng layout.tsx duy nhất thay mọi route con
B. Dùng rewrite tĩnh để luôn trả HTML modal
C. Dùng route handler GET để tự mở cửa sổ modal
D. Dùng intercepting routes và slot @modal
Đáp án đúng: D

Một trang tải dữ liệu Server Component chậm; bạn muốn hiển thị fallback sớm khi phân đoạn đang tải; tệp nào phù hợp?
A. Dùng template.tsx để nhận mọi lỗi bất đồng bộ
B. Dùng loading.tsx làm fallback cho segment
C. Dùng route.ts để trả component đang chờ dữ liệu
D. Dùng metadata.ts để phát giao diện placeholder
Đáp án đúng: B

Một phần UI có lỗi lúc render và cần nút thử lại mà không thay toàn bộ ứng dụng; công cụ nào phù hợp trong App Router?
A. Dùng error.tsx Client Component với hàm reset
B. Dùng not-found.tsx để bắt mọi ngoại lệ runtime
C. Dùng loading.tsx để thay màn hình lỗi render
D. Dùng route.ts để bắt lỗi từ mọi Server Component
Đáp án đúng: A

Trong một Server Component, sản phẩm không tồn tại và trang cần dùng giao diện not-found gần nhất; nên gọi gì?
A. Dùng notFound() từ next/navigation khi thiếu
B. Gọi redirect('/404') trong mọi trường hợp thiếu
C. Trả null để Next.js tự coi là HTTP 404
D. Chỉ khai báo error.tsx mà không ném lỗi
Đáp án đúng: A

Một trang chủ chỉ tải dữ liệu bằng truy vấn DB phía server, không có sự kiện tương tác React; nên đặt mặc định component ở đâu?
A. Đánh dấu 'use client' để mọi truy vấn chạy browser
B. Chuyển kết nối DB vào useEffect của trình duyệt
C. Đưa mật khẩu DB vào prop gửi cho Client Component
D. Giữ làm Server Component để giữ truy vấn ở server
Đáp án đúng: D

Một nút lọc cần useState và onClick trong App Router; chỉ dẫn nào phải có ở ranh giới component tương tác?
A. Đặt 'use server' đầu module của nút lọc
B. Đặt 'use cache' đầu module của nút lọc
C. Đặt 'use client' đầu module của nút lọc
D. Đặt 'use strict' đầu module của nút lọc
Đáp án đúng: C

Server Component truyền prop tới Client Component; giá trị nào thích hợp hơn một hàm JavaScript tùy ý không thể tuần tự hóa?
A. Truyền callback closure giữ kết nối DB nội bộ
B. Truyền plain object chứa id và nhãn sản phẩm
C. Truyền instance class có phương thức server
D. Truyền hàm truy vấn DB chưa đánh dấu action
Đáp án đúng: B

Một khung tab tương tác là Client Component nhưng nội dung bên trong muốn tiếp tục render ở server; cách ghép nào phù hợp?
A. Client Component import trực tiếp module server nội bộ
B. Đưa Server Component qua prop children của khung
C. Client Component chạy truy vấn DB trong onClick
D. Server Component gửi mã truy cập DB cho Client
Đáp án đúng: B

Khi người dùng chuyển qua /catalog bằng Link trong App Router, cơ chế nào giúp giữ trải nghiệm điều hướng phía client?
A. Link mặc định luôn reload toàn bộ document HTML
B. Link buộc mọi route thành Client Component
C. Link tự xóa toàn bộ cache dữ liệu server
D. Dùng Link cho client navigation và prefetch
Đáp án đúng: D

Người dùng bấm Làm mới trong Client Component và bạn gọi router.refresh(); điều nào đúng về cache dữ liệu phía server?
A. router.refresh() không xóa server data cache
B. Router luôn xóa mọi cache tag của cả ứng dụng
C. Router luôn xóa cookie phiên đăng nhập hiện tại
D. Router luôn chạy lại build production trước khi tải
Đáp án đúng: A

Một ô tìm kiếm Client Component cần đọc tham số ?q=abc từ URL hiện tại; hook nào đúng với App Router?
A. Dùng useRouter từ next/router của Pages Router
B. Dùng useParams để lấy mọi query từ URL
C. Dùng usePathname để trả về giá trị query q
D. Dùng useSearchParams từ next/navigation
Đáp án đúng: D

API /api/orders trong App Router cần xử lý GET và POST với Request/Response Web API; vị trí nào thích hợp?
A. Định nghĩa GET và POST trong app/api/orders/page.tsx
B. Định nghĩa GET và POST tại app/api/orders/layout.tsx
C. Định nghĩa GET và POST tại app/api/orders/route.ts
D. Định nghĩa GET và POST tại app/api/orders/loading.tsx
Đáp án đúng: C

Nhóm đặt page.tsx và route.ts ở cùng một route segment để dùng chung URL; Next.js xử lý cấu trúc này ra sao?
A. Hai tệp xung đột khi cùng khai báo một route
B. Hai tệp tự được gộp thành GET và React page
C. Route Handler chỉ hoạt động sau khi có page
D. page.tsx chỉ bị bỏ qua khi method là POST
Đáp án đúng: A

Route Handler tạo bản ghi mới cần trả JSON kèm HTTP 201 theo chuẩn Web Response; cách nào đúng?
A. Dùng Response.json(data, { status: 200 }) trong POST
B. Dùng redirect('/items') để trả JSON HTTP 201
C. Dùng Response.json(data, { status: 201 }) trong POST
D. Dùng Response.redirect('/items', 201) để trả JSON
Đáp án đúng: C

Một form Server Action ghi bản nháp vào DB từ App Router; yếu tố nào là ranh giới quan trọng trước khi ghi?
A. Xác thực và kiểm quyền ở Server Action trước ghi
B. Chỉ ẩn nút Save trong Client Component cho khách
C. Chỉ dựa vào kiểm tra required của form HTML
D. Chỉ dùng middleware để thay mọi kiểm tra trong action
Đáp án đúng: A

Một Server Component đọc thông tin phiên để render trang riêng tư; phương án nào giữ bí mật xác thực khỏi mã JavaScript client?
A. Đưa access token vào biến NEXT_PUBLIC_SESSION
B. Truyền secret ký JWT cho Client Component kiểm tra
C. Đọc session ở server, chỉ gửi dữ liệu được phép
D. Lưu DB credentials vào localStorage trong browser
Đáp án đúng: C

Ứng dụng dùng cookie phiên đăng nhập và muốn giảm truy cập của JavaScript client vào token; thuộc tính nào quan trọng nhất?
A. Đặt Path='/' để mọi script đọc giá trị token
B. Đặt HttpOnly cho cookie phiên đăng nhập
C. Đặt Max-Age dài để token ít phải làm mới
D. Đặt SameSite=None mà không cần Secure
Đáp án đúng: B

Một Route Handler cập nhật dữ liệu của người dùng đăng nhập; ngoài việc xác thực session, cần xác minh điều gì trước thao tác?
A. Tin rằng nút Edit đã được ẩn khỏi người khác
B. Tin rằng route chỉ có thể gọi từ trang nội bộ
C. Kiểm tra quyền trên tài nguyên của người dùng đó
D. Tin rằng TypeScript đã kiểm tra quyền trên client
Đáp án đúng: C

Một Server Action lưu thành công và cần điều hướng người dùng sang trang chi tiết; API nào phù hợp ở phía server?
A. Gọi useRouter().push trong Server Action
B. Dùng redirect('/items/123') ở Server Action
C. Gọi window.location.href trực tiếp từ server
D. Gọi usePathname() để tự đổi URL trả về
Đáp án đúng: B

Dự án Next.js 16 đã bật cacheComponents: true; hàm lấy danh sách sản phẩm muốn opt-in lưu cache rõ ràng; cơ chế nào phù hợp?
A. Dùng chỉ dẫn 'use cache' trong phạm vi hàm dữ liệu
B. Dùng chỉ dẫn 'use client' để cache query trên server
C. Dùng chỉ dẫn 'use server' để cache mọi dữ liệu gọi
D. Dùng chỉ dẫn 'use strict' để tự tạo cache entry
Đáp án đúng: A

Trong Next.js dùng Cache Components, một hàm có 'use cache' cần đặt vòng đời cache theo hồ sơ giờ; API nào phù hợp?
A. Gọi revalidatePath('hours') trong hàm cached
B. Gọi updateTag('hours') trước khi fetch dữ liệu
C. Gọi router.refresh('hours') trong Server Action
D. Gọi cacheLife('hours') trong hàm 'use cache'
Đáp án đúng: D

Một hàm cached lấy danh sách sản phẩm và muốn nhóm dữ liệu theo nhãn để vô hiệu hóa từ nhiều trang; nên khai báo gì?
A. Dùng revalidatePath('products') để tạo cache tag
B. Dùng cacheTag('products') trong 'use cache'
C. Dùng redirect('products') để đặt nhãn cached data
D. Dùng headers('products') để gắn tag vào dữ liệu
Đáp án đúng: B

Webhook từ CMS gọi Route Handler và có thể chấp nhận hiển thị dữ liệu cũ ngắn hạn khi tải mới; cách nào đúng với Next.js 16?
A. Gọi revalidateTag('posts', 'max') theo SWR
B. Gọi updateTag('posts') trong Route Handler
C. Gọi router.refresh() ở server để xóa cache
D. Gọi cacheLife('posts') để đánh dấu tag cũ
Đáp án đúng: A

Server Action vừa cập nhật tên sản phẩm và cần người dùng đọc ngay dữ liệu mới, không nhận bản cũ lúc cache làm mới; nên dùng gì?
A. Gọi revalidateTag('product-123', 'max') để thấy ngay
B. Gọi router.refresh() để bỏ qua mọi cached function
C. Gọi updateTag('product-123') sau khi ghi thành công
D. Gọi cacheTag('product-123') để tự xóa bản cũ
Đáp án đúng: C

Sau khi cập nhật nội dung trang /news, bạn muốn vô hiệu hóa phần được cache cho đường dẫn đó mà không cần biết các tag; API nào phù hợp?
A. Gọi useSearchParams('/news') để xóa cache route
B. Gọi revalidatePath('/news') trên phía server
C. Gọi Link.prefetch('/news') để làm mới cached data
D. Gọi cacheTag('/news') trực tiếp từ trình duyệt
Đáp án đúng: B

Một fetch trong App Router cần dữ liệu thay đổi theo mỗi yêu cầu ở dự án không bật Cache Components; nhận định nào đúng về mặc định hiện đại?
A. Fetch luôn cache mọi GET request vô thời hạn
B. Fetch chỉ được thực thi một lần trong đời server
C. Fetch chỉ cache khi request đến từ Client Component
D. Fetch mặc định không tự lưu cache ở App Router
Đáp án đúng: D

Một trang riêng tư hiển thị số dư tài khoản; đội muốn bật cache nhưng tránh trả nhầm dữ liệu của người dùng khác; nguyên tắc nào quan trọng?
A. Dùng chung một key cache vì có cookie đăng nhập
B. Không cache chung dữ liệu riêng tư của nhiều user
C. Dùng cacheLife('max') cho mọi tài khoản người dùng
D. Để browser tự loại kết quả nhầm của người khác
Đáp án đúng: B

Trang chi tiết sản phẩm cần title và description theo dữ liệu truy vấn server; API metadata nào phù hợp?
A. Gọi useEffect để viết thẻ title trong Client Component
B. Export generateMetadata bất đồng bộ từ page hoặc layout
C. Export metadata trực tiếp từ Client Component có hook
D. Đặt một Route Handler GET để tự sửa head của React
Đáp án đúng: B

Trang cần hiển thị ảnh Open Graph khi chia sẻ link mà không viết thẻ meta thủ công; quy ước nào Next.js hỗ trợ?
A. Dùng tệp opengraph-image.png ở segment phù hợp
B. Đặt social-preview.txt để sinh ảnh chia sẻ tự động
C. Đặt image.tsx trong thư mục api để sửa mọi metadata
D. Đặt preview.json ở public để sinh thẻ OG tương ứng
Đáp án đúng: A

Một trang danh mục có ảnh hero lớn dễ gây dịch chuyển bố cục; khi dùng next/image, cấu hình nào giúp giữ chỗ ảnh?
A. Khai báo width/height hoặc fill với khung định cỡ
B. Chỉ đặt priority mà không quy định vùng ảnh hiển thị
C. Chỉ đặt alt mà không quy định tỷ lệ khung ảnh
D. Chỉ đặt quality thật cao để tránh CLS
Đáp án đúng: A

Một Client Component có bộ lọc sản phẩm và cần unit test thao tác click; tổ hợp nào phù hợp?
A. Dùng next build để mô phỏng mọi sự kiện click UI
B. Dùng next lint để kiểm tra phản hồi của bộ lọc
C. Dùng React Testing Library kiểm thử click của UI
D. Dùng route handler test để render DOM trong browser
Đáp án đúng: C

Ứng dụng cần kiểm thử luồng đăng nhập, điều hướng qua trang bảo vệ và tạo đơn qua API; dạng kiểm thử nào phù hợp nhất?
A. Chỉ chạy unit test hàm định dạng ngày tháng
B. Chỉ snapshot component tĩnh không có phiên
C. Chỉ phân tích type-check của trường trong form
D. Dùng Playwright để chạy kiểm thử end-to-end
Đáp án đúng: D

Ứng dụng Next.js dùng SSR động, Route Handlers và server-side authentication cần chạy tại hạ tầng tự quản; phương án triển khai nào phù hợp?
A. Chỉ dùng output: 'export' làm mọi API chạy động
B. Chỉ đưa thư mục public lên CDN để chạy Server Actions
C. Chỉ mở tệp page.tsx trực tiếp trong trình duyệt
D. Chạy next build rồi next start trên Node.js server
Đáp án đúng: D

Một ứng dụng dùng biến môi trường cho khóa bí mật JWT và URL public của frontend; quy tắc đặt tên nào bảo vệ khóa phía server?
A. Chỉ biến public mới dùng tiền tố NEXT_PUBLIC_
B. Gắn NEXT_PUBLIC_ cho cả secret để mọi runtime đều đọc
C. Lưu secret vào prop Client Component để tránh cấu hình
D. Đưa secret vào CSS variable để bundler tự mã hóa
Đáp án đúng: A
