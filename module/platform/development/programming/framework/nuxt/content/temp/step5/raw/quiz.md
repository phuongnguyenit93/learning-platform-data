Trong Nuxt có file app/pages/index.vue; route nào thường được tạo?
A. Đường dẫn /index theo tên tệp.
B. Đường dẫn /pages theo tên thư mục.
C. Đường dẫn / ở gốc của ứng dụng.
D. Đường dẫn /app theo tên thư mục.
Đáp án đúng: C

Trang app/pages/users/[id].vue muốn lấy id từ /users/7; nguồn nào phù hợp?
A. Đọc route.query.id trong page component.
B. Đọc route.meta.id trong page component.
C. Đọc route.hash.id trong page component.
D. Đọc route.params.id trong page component.
Đáp án đúng: D

Muốn match nhiều đoạn phía sau /docs/ bằng file route; cách nào phù hợp?
A. Dùng file docs/[slug].vue cho catch-all.
B. Dùng file docs/_slug.vue cho catch-all.
C. Dùng file docs/slug.vue cho catch-all.
D. Dùng file docs/[...slug].vue cho catch-all.
Đáp án đúng: D

Trong template app.vue, thành phần nào render page của route đã khớp?
A. NuxtLink hiển thị page phù hợp với route.
B. NuxtLayout hiển thị page phù hợp với route.
C. NuxtPage hiển thị page phù hợp với route.
D. ClientOnly hiển thị page phù hợp với route.
Đáp án đúng: C

Muốn layout chung bao quanh page ở Nuxt, nên bố trí gì?
A. Bọc NuxtLink bằng NuxtLayout trong app.vue.
B. Bọc Head bằng NuxtLayout trong app.vue.
C. Bọc ClientOnly bằng NuxtLayout trong app.vue.
D. Bọc NuxtPage bằng NuxtLayout trong app.vue.
Đáp án đúng: D

Trang dashboard muốn chọn layout admin; cần khai báo ở đâu?
A. Đặt layout:'admin' trong useSeoMeta của page.
B. Đặt layout:'admin' trong useHead của page.
C. Đặt layout:'admin' trong useState của page.
D. Đặt layout:'admin' trong definePageMeta của page.
Đáp án đúng: D

Liên kết giữa hai page không muốn reload toàn bộ trang; dùng gì?
A. Dùng thẻ a với href tải lại toàn bộ trang.
B. Dùng useHead với link tới route đích cần mở.
C. Dùng NuxtLink với to là route đích cần mở.
D. Dùng server/api với URL route đích cần mở.
Đáp án đúng: C

Trang cha muốn chứa view của một nested route; nên đặt gì?
A. Đặt NuxtLink tại vị trí render trang con.
B. Đặt NuxtLayout tại vị trí render trang con.
C. Đặt NuxtPage tại vị trí render trang con.
D. Đặt NuxtPlugin tại vị trí render trang con.
Đáp án đúng: C

Component muốn đọc param slug đang có trong URL; composable nào phù hợp?
A. Dùng useRoute rồi đọc thuộc tính params.slug.
B. Dùng useRouter rồi đọc thuộc tính params.slug.
C. Dùng useState rồi đọc thuộc tính params.slug.
D. Dùng useHead rồi đọc thuộc tính params.slug.
Đáp án đúng: A

Sau khi submit thành công cần chuyển sang route khác; dùng API nào?
A. Gọi navigateTo với route cần điều hướng.
B. Gọi useSeoMeta với route cần điều hướng.
C. Gọi useAsyncData với route cần điều hướng.
D. Gọi definePageMeta với route cần điều hướng.
Đáp án đúng: A

Một page cần chạy middleware auth theo tên; nơi khai báo nào phù hợp?
A. Dùng useSeoMeta với middleware:'auth'.
B. Dùng useHead với middleware:'auth'.
C. Dùng definePageMeta với middleware:'auth'.
D. Dùng useFetch với middleware:'auth'.
Đáp án đúng: C

Cần middleware tự chạy trên toàn bộ route navigation; đặt file thế nào?
A. Đặt tên auth.global.ts trong thư mục middleware.
B. Đặt tên auth.client.ts trong thư mục middleware.
C. Đặt tên auth.server.ts trong thư mục middleware.
D. Đặt tên auth.layout.ts trong thư mục middleware.
Đáp án đúng: A

Route middleware trong Nuxt nhận những tham số nào khi điều hướng?
A. Nhận req và res là hai đối tượng HTTP.
B. Nhận head và meta của layout đang hoạt động.
C. Nhận to và from là thông tin của hai route.
D. Nhận event và context của Nitro server.
Đáp án đúng: C

Middleware phát hiện khách chưa đăng nhập; để redirect tới /login, trả gì?
A. Trả useFetch('/login') từ route middleware.
B. Trả useHead('/login') từ route middleware.
C. Trả useState('/login') từ route middleware.
D. Trả navigateTo('/login') từ route middleware.
Đáp án đúng: D

Route middleware muốn hủy điều hướng theo điều kiện; dùng gì?
A. Dùng abortRequest() để dừng route change.
B. Dùng abortNavigation() để dừng route change.
C. Dùng clearNuxtData() để dừng route change.
D. Dùng cancelFetch() để dừng route change.
Đáp án đúng: B

Trang admin có guard nhưng API /api/admin vẫn truy cập trực tiếp; cần làm gì?
A. Kiểm tra authorization ở Nitro server endpoint.
B. Chỉ ẩn nút mở trang admin ở component.
C. Chỉ kiểm tra role trong Nuxt route middleware.
D. Chỉ đặt layout admin ở những trang có quyền.
Đáp án đúng: A

Một page cần nạp dữ liệu SSR bất đồng bộ; composable nào dành cho việc này?
A. Dùng useHead và handler lấy dữ liệu.
B. Dùng definePageMeta và handler lấy dữ liệu.
C. Dùng setPageLayout và handler lấy dữ liệu.
D. Dùng useAsyncData và handler lấy dữ liệu.
Đáp án đúng: D

useFetch có mối liên hệ nào với useAsyncData và $fetch?
A. Là tiện ích kết hợp nạp dữ liệu và HTTP fetch.
B. Là API thay Vue Router bằng một request HTTP.
C. Là API chạy chỉ trên client sau mounted.
D. Là API tạo server handler từ callback.
Đáp án đúng: A

Một click handler cần gửi POST ngay khi người dùng bấm Lưu; nên dùng gì?
A. Dùng $fetch với cấu hình method:'POST'.
B. Dùng useHead với cấu hình method:'POST'.
C. Dùng useState với cấu hình method:'POST'.
D. Dùng definePageMeta với method:'POST'.
Đáp án đúng: A

Tại sao dữ liệu SSR của useAsyncData không cần gọi lại ngay lúc hydrate?
A. Kết quả luôn được ghi vào localStorage browser.
B. Kết quả luôn được lưu vào Node module scope.
C. Kết quả tự chuyển thành một HTTP redirect.
D. Kết quả được gửi sang client trong Nuxt payload.
Đáp án đúng: D

Muốn yêu cầu useAsyncData nạp lại dữ liệu từ handler; nên dùng gì?
A. Gọi refresh() từ state trả về của composable.
B. Gọi resetRoute() từ state trả về của composable.
C. Gọi updateHead() từ state trả về của composable.
D. Gọi setLayout() từ state trả về của composable.
Đáp án đúng: A

useAsyncData khai báo server:false sẽ thay đổi fetch ban đầu thế nào?
A. Bắt buộc gọi handler ở SSR rồi bỏ client.
B. Chỉ gọi handler khi quá trình build kết thúc.
C. Bỏ gọi handler ở SSR và tải trên client.
D. Chỉ gọi handler trong middleware của Nitro.
Đáp án đúng: C

Page không muốn chặn navigation vì đang chờ dữ liệu; sử dụng gì?
A. Dùng useBlockingAsyncData để nạp không chặn route.
B. Dùng useServerOnlyData để nạp không chặn route.
C. Dùng useLazyAsyncData để nạp không chặn route.
D. Dùng useHeadData để nạp không chặn route.
Đáp án đúng: C

API trả object nhiều field nhưng SSR payload chỉ cần title và price; dùng option nào?
A. Dùng retry để chọn field được giữ lại trong data.
B. Dùng pick để chọn field được giữ lại trong data.
C. Dùng headers để chọn field được giữ lại trong data.
D. Dùng lazy để chọn field được giữ lại trong data.
Đáp án đúng: B

Handler useAsyncData trả undefined sau khi chạy thành công; rủi ro nào?
A. Nitro tự biến handler thành route trả HTTP 404.
B. Nuxt tự chuyển undefined thành cache của browser.
C. Client có thể phải fetch lại vì thiếu payload data.
D. Router sẽ tự đăng ký một endpoint thay thế.
Đáp án đúng: C

Bộ lọc reactive đổi và page cần gọi lại fetch; dùng option nào?
A. Dùng layout để theo dõi nguồn reactive cần refetch.
B. Dùng watch để theo dõi nguồn reactive cần refetch.
C. Dùng middleware để theo dõi nguồn reactive cần refetch.
D. Dùng routeRules để theo dõi nguồn reactive cần refetch.
Đáp án đúng: B

Một page SSR gọi API nội bộ có cookie xác thực; lợi ích của useFetch là gì?
A. Tự gửi cookie tới mọi domain ngoài theo mặc định.
B. Có thể chuyển tiếp ngữ cảnh request phù hợp.
C. Tự tạo quyền quản trị server cho mỗi yêu cầu.
D. Chỉ phát request sau khi trình duyệt hydrate.
Đáp án đúng: B

Dùng $fetch thuần lúc SSR gọi API cần cookie user mà không forward; hệ quả nào?
A. Yêu cầu tự có quyền admin do chạy trong Nitro.
B. Yêu cầu luôn được CDN cache chung cho mọi user.
C. Yêu cầu sẽ tự động trở thành POST tới API.
D. Yêu cầu có thể thiếu cookie xác thực của user.
Đáp án đúng: D

Ứng dụng SSR cần state chia sẻ giữa component mà tách theo request; dùng gì?
A. Dùng biến module scope dùng cho mọi request.
B. Dùng object global trên Node server cho user.
C. Dùng useState trong ngữ cảnh ứng dụng Nuxt.
D. Dùng CSS custom properties để giữ state.
Đáp án đúng: C

Biến module scope ghi user hiện tại trên server Nuxt có rủi ro gì?
A. Chỉ tồn tại trong tab trình duyệt của một user.
B. Nuxt reset tất cả module sau mỗi HTTP request.
C. Có thể lẫn dữ liệu giữa các request đồng thời.
D. State sẽ tự được mã hóa vào session cookie.
Đáp án đúng: C

Một widget dùng window trong lúc render SSR; cách tách phần browser nào?
A. Dùng ClientOnly bọc widget chỉ chạy client.
B. Dùng NuxtPage bọc widget chỉ chạy client.
C. Dùng NuxtLayout bọc widget chỉ chạy client.
D. Dùng NuxtLink bọc widget chỉ chạy client.
Đáp án đúng: A

SSR render thời gian ngẫu nhiên khác client; dấu hiệu nào có thể xuất hiện?
A. Router tự mất toàn bộ route vì thời gian đổi.
B. Hydration mismatch giữa markup server và client.
C. Nitro luôn trả 404 khi DOM chứa timestamp.
D. Build không hỗ trợ biểu thức liên quan thời gian.
Đáp án đúng: B

Trang chào người dùng được cache chung cho mọi phiên; rủi ro chính?
A. Chỉ tăng chi phí CSS nhưng không sai nội dung.
B. HTML cá nhân hóa có thể bị trả cho user khác.
C. Client tự xóa session khi nhận HTML được cache.
D. Chỉ khiến canonical URL không còn được nhận biết.
Đáp án đúng: B

Trong Nuxt, Nitro thường cung cấp chức năng chính nào?
A. Dịch vụ biên dịch CSS cho component client.
B. Chương trình lưu state browser của mọi người dùng.
C. Thư viện thay thế Vue Router lúc navigation.
D. Server handlers và output cho mục tiêu triển khai.
Đáp án đúng: D

File server/api/ping.get.ts thường tạo endpoint nào?
A. HTTP POST /api/ping do Nitro xử lý.
B. HTTP GET /ping do Nitro xử lý.
C. HTTP GET /api/ping.get do Nitro xử lý.
D. HTTP GET /api/ping do Nitro xử lý.
Đáp án đúng: D

File server/api/orders.post.ts phù hợp với request nào?
A. HTTP GET /api/orders đến Nitro server.
B. HTTP POST /api/orders đến Nitro server.
C. HTTP POST /orders đến Nitro server.
D. HTTP POST /api/orders.post đến Nitro.
Đáp án đúng: B

Một server route GET /ping không có prefix /api nên đặt ở đâu?
A. Đặt file server/api/ping.get.ts phù hợp.
B. Đặt file app/pages/ping.get.ts phù hợp.
C. Đặt file server/routes/ping.get.ts phù hợp.
D. Đặt file app/layouts/ping.get.ts phù hợp.
Đáp án đúng: C

Một Nitro handler cần khai báo callback xử lý event HTTP; dùng gì?
A. Dùng defineEventHandler cho callback nhận event.
B. Dùng definePageMeta cho callback nhận event.
C. Dùng defineNuxtPlugin cho callback nhận event.
D. Dùng defineRouteRules cho callback nhận event.
Đáp án đúng: A

Endpoint Nitro cần đọc tham số ?page=2 từ URL; hàm nào phù hợp?
A. Dùng readBody(event) để đọc tham số query.
B. Dùng getQuery(event) để đọc tham số query.
C. Dùng getCookie(event) để đọc tham số query.
D. Dùng getHeader(event) để đọc tham số query.
Đáp án đúng: B

Endpoint Nitro nhận JSON body khi POST; hàm nào dùng để đọc dữ liệu?
A. Dùng getQuery(event) để xử lý request body.
B. Dùng getCookie(event) để xử lý request body.
C. Dùng readBody(event) để xử lý request body.
D. Dùng getHeaders(event) để xử lý request body.
Đáp án đúng: C

Server route có param id trong path; hàm nào lấy được giá trị đó?
A. Dùng getQuery(event, 'id') trong handler.
B. Dùng readBody(event, 'id') trong handler.
C. Dùng getCookie(event, 'id') trong handler.
D. Dùng getRouterParam(event, 'id') trong handler.
Đáp án đúng: D

Logic cần chạy trên HTTP request phía server kể cả khi client gọi API; nên đặt ở đâu?
A. Dùng app/middleware của Vue route.
B. Dùng server/middleware của Nitro server.
C. Dùng app/layouts của Nuxt pages.
D. Dùng app/plugins chỉ dành cho browser.
Đáp án đúng: B

Nitro API có dữ liệu riêng từng tài khoản; việc kiểm tra quyền nên thực hiện ở đâu?
A. Chỉ trong layout client trước khi hiện trang.
B. Trong handler server hoặc middleware tin cậy.
C. Chỉ trong route middleware của frontend.
D. Chỉ bằng ẩn NuxtLink tới endpoint đó.
Đáp án đúng: B

Cần gắn user đã xác thực vào ngữ cảnh của một request Nitro; nên dùng gì?
A. Dùng event.context để chứa dữ liệu per-request.
B. Dùng module scope để chứa dữ liệu per-request.
C. Dùng appConfig để chứa dữ liệu per-request.
D. Dùng routeRules để chứa dữ liệu per-request.
Đáp án đúng: A

Một API base URL công khai cho client cần lưu trong cấu hình nào?
A. Đưa giá trị vào runtimeConfig private của Nuxt.
B. Đưa giá trị vào runtimeConfig.public của Nuxt.
C. Đưa giá trị vào bí mật chỉ chạy tại Nitro.
D. Đưa giá trị vào module scope trong server.
Đáp án đúng: B

Muốn ghi đè runtimeConfig.public.apiBase khi deploy; tên env nào phù hợp?
A. Dùng VITE_PRIVATE_API_BASE cho biến runtime.
B. Dùng NITRO_SERVER_API_BASE cho biến runtime.
C. Dùng NUXT_PUBLIC_API_BASE cho biến runtime.
D. Dùng NUXT_BUILD_API_BASE cho biến runtime.
Đáp án đúng: C

Plugin cung cấp $api qua hệ thống Nuxt injection; khai báo bằng gì?
A. Dùng defineNuxtPlugin và trả provide.
B. Dùng definePageMeta và trả provide.
C. Dùng defineRouteRules và trả provide.
D. Dùng defineEventHandler và trả provide.
Đáp án đúng: A

Component muốn sử dụng $api do plugin provide; API nào giúp truy cập?
A. Dùng useRoute() để lấy tiện ích $api.
B. Dùng useHead() để lấy tiện ích $api.
C. Dùng getQuery() để lấy tiện ích $api.
D. Dùng useNuxtApp() để lấy tiện ích $api.
Đáp án đúng: D

Trang cần title và description hiển thị trên công cụ tìm kiếm; API nào phù hợp?
A. Dùng definePageMeta với các trường tương ứng.
B. Dùng useState với các trường tương ứng.
C. Dùng useSeoMeta với các trường tương ứng.
D. Dùng useRoute với các trường tương ứng.
Đáp án đúng: C

Cần canonical link trong HTML head để tránh URL nội dung trùng; dùng gì?
A. Dùng useHead khai báo link rel=canonical.
B. Dùng definePageMeta khai báo rel=canonical.
C. Dùng routeRules khai báo link rel=canonical.
D. Dùng NuxtLink khai báo link rel=canonical.
Đáp án đúng: A

Mô tả SEO của trang chi tiết cần thay sau khi fetch product; nên làm gì?
A. Dùng title cố định lúc build cho mọi product.
B. Dùng route middleware ghi description vào cookie.
C. Dùng Cache-Control header làm meta description.
D. Dùng useSeoMeta với giá trị reactive từ product.
Đáp án đúng: D

Trang bài viết công khai ít thay đổi cần phát HTML sẵn từ CDN; nên chọn gì?
A. Prerender route ra HTML tĩnh tại thời điểm build.
B. Chỉ dùng CSR để đợi JS render ở mỗi client.
C. Chạy SSR riêng cho từng người xem mà bỏ cache.
D. Chỉ xuất dữ liệu JSON từ API mà không có HTML.
Đáp án đúng: A

Trang dashboard riêng tư chỉ render trên client; routeRules nào phù hợp?
A. Đặt prerender:true cho đường dẫn dashboard.
B. Đặt ssr:false cho đường dẫn dashboard.
C. Đặt isr:true cho đường dẫn dashboard.
D. Đặt cache:true cho đường dẫn dashboard.
Đáp án đúng: B

routeRules của Nuxt hỗ trợ nhóm hành vi nào theo URL?
A. Thiết lập Vue props, events và slots.
B. Thiết lập rendering, caching và redirect.
C. Thiết lập TypeScript types cho mọi component.
D. Thiết lập việc import của mọi composable.
Đáp án đúng: B

Muốn redirect /old tới /new bằng routeRules, dùng thuộc tính nào?
A. Gán middleware:'/new' cho route /old.
B. Gán layout:'/new' cho route /old.
C. Gán payload:'/new' cho route /old.
D. Gán redirect:'/new' cho route /old.
Đáp án đúng: D

Cache stale-while-revalidate thường trả dữ liệu theo cách nào?
A. Trả cache hiện có rồi làm mới nền khi cần.
B. Bỏ cache và chờ backend trước mỗi response.
C. Chờ build lại toàn site trước khi cho request.
D. Trả nội dung của session gần nhất từ CDN.
Đáp án đúng: A

ISR của Nuxt cần kiểm tra điều kiện nào khi chuyển sang host khác?
A. Phiên bản CSS đang dùng trong trang blog.
B. Khả năng hỗ trợ cache của adapter và host.
C. Số lượng NuxtLink trong giao diện trang.
D. Trình duyệt có bật quyền thông báo không.
Đáp án đúng: B

HTML theo phiên người dùng không nên áp dụng cache nào?
A. Cache private được tách cho từng user hợp lệ.
B. Cache có chính sách không lưu dữ liệu nhạy cảm.
C. Cache công khai chung mà không phân biệt phiên.
D. Cache được đánh dấu không chia sẻ cho người khác.
Đáp án đúng: C

Muốn chuyển toàn app Nuxt sang CSR thay cho SSR; cấu hình nào đúng?
A. Đặt lazy:true trong nuxt.config của app.
B. Đặt ssr:false trong nuxt.config của app.
C. Đặt watch:false trong nuxt.config của app.
D. Đặt prerender:false trong nuxt.config app.
Đáp án đúng: B

Trang nội dung cần có HTML để bot lập chỉ mục ngay lần tải đầu; render nào phù hợp?
A. CSR chỉ lấy nội dung sau onMounted.
B. ClientOnly bọc toàn bộ phần nội dung.
C. Fetch chỉ thực thi sau tương tác click.
D. SSR hoặc prerender cho nội dung công khai.
Đáp án đúng: D

Chỉ deploy Nuxt static lên CDN; server/api có tự chạy khi người dùng gọi không?
A. Không, cần triển khai chức năng server riêng.
B. Có, CDN tự tạo Nitro worker từ HTML.
C. Có, browser tự chạy server/api khi fetch.
D. Có, tệp JS frontend là WSGI handler.
Đáp án đúng: A

Khi Nuxt build output cho Node, artifact thường nằm ở đâu?
A. Thư mục .nuxt chỉ chứa production server.
B. Thư mục .output với server và public.
C. Thư mục app/pages chứa server entrypoint.
D. Thư mục components chứa Node runtime.
Đáp án đúng: B

Một app chạy nhiều instance Node nhưng session lưu tại memory của từng process; rủi ro gì?
A. Nitro luôn đồng bộ mọi biến module giữa process.
B. Dữ liệu phiên có thể lệch giữa các instance.
C. Proxy tự sao chép state của mỗi worker vào RAM.
D. Nuxt tự lưu toàn bộ state vào cookie session.
Đáp án đúng: B

Cần publish Nuxt cho môi trường serverless khác Node server truyền thống; nên chọn gì?
A. Nitro preset thích hợp với đích triển khai.
B. Vue layout thích hợp với đích triển khai.
C. NuxtLink thích hợp với đích triển khai.
D. Route param thích hợp với đích triển khai.
Đáp án đúng: A

Một trang đã prerender nhưng cần cập nhật dữ liệu sau khi mở; cách phối hợp nào đúng?
A. HTML tĩnh tự đọc database sau khi render.
B. CDN tự chạy API Nitro bên trong trang HTML.
C. CSS mới tự buộc browser cập nhật nội dung.
D. Dùng HTML tĩnh và fetch mới trên client.
Đáp án đúng: D

Kiểm thử auth middleware để đảm bảo đúng khi click và refresh URL cần làm gì?
A. Test direct SSR load và client navigation.
B. Chỉ test click NuxtLink sau khi đăng nhập.
C. Chỉ kiểm tra source file của middleware.
D. Chỉ test build output khi chưa có request.
Đáp án đúng: A

Một trang gặp hydration mismatch khi refresh trực tiếp nhưng điều hướng client bình thường; nên kiểm tra gì?
A. So tên lớp CSS trong các component link.
B. So số lượng file ảnh trong thư mục public.
C. So markup và state render ở server/client.
D. So thời gian nén bundle ở môi trường build.
Đáp án đúng: C

Một API Nitro chứa dữ liệu riêng nhưng cấu hình cache dùng chung; ưu tiên khắc phục gì?
A. Đổi URL /api thành /private nhưng vẫn dùng cache.
B. Đưa nội dung riêng vào runtimeConfig.public.
C. Chỉ dùng gzip để giảm khả năng xem response.
D. Tách cache theo quyền hoặc bỏ cache công khai.
Đáp án đúng: D

useFetch trả error khi API bị lỗi 500; màn hình nên dùng state nào?
A. Theo dõi route.params và path từ useRoute.
B. Theo dõi error và pending từ useFetch.
C. Theo dõi useSeoMeta và title của page.
D. Theo dõi runtimeConfig và giá trị API URL.
Đáp án đúng: B

Một API Nitro không tìm thấy bản ghi; hợp đồng lỗi nào hợp lý nhất?
A. Trả HTTP 404 với payload lỗi có kiểm soát.
B. Trả HTTP 200 với một object dữ liệu rỗng.
C. Trả HTTP 302 tới trang chủ Nuxt hiện hành.
D. Trả HTTP 500 với traceback đầy đủ.
Đáp án đúng: A
