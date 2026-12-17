Một ứng dụng Nuxt cần có trang danh sách sản phẩm, trang chi tiết theo mã và trang chỉnh sửa lồng bên dưới; bạn sẽ tổ chức các tệp trong pages để URL phản ánh đúng cấu trúc này như thế nào?
Khi người dùng chuyển liên tiếp giữa hai sản phẩm có slug khác nhau nhưng cùng một trang động được tái sử dụng, bạn sẽ theo dõi thay đổi tham số route để tải lại dữ liệu đúng sản phẩm ra sao?
Một tính năng tài liệu cần hỗ trợ đường dẫn nhiều cấp với số lượng phân đoạn chưa biết, bạn sẽ lựa chọn quy tắc file-based routing nào và xử lý trường hợp không có phân đoạn như thế nào?
Hai trang được tạo từ những cấu trúc tệp có thể ánh xạ tới đường dẫn tương tự, bạn sẽ kiểm tra thứ tự khớp route và thiết kế lại tên tệp để tránh xung đột như thế nào?
Bạn sẽ phân chia giao diện giữa layout dùng chung, page component và component trình bày như thế nào khi khu vực quản trị có thanh điều hướng khác khu vực khách hàng?
Một trang thanh toán cần chuyển từ layout thông thường sang layout tối giản trong một số bước, bạn sẽ tổ chức metadata của trang và trạng thái đổi layout như thế nào?
Khi người dùng truy cập trực tiếp một URL cần xác thực trong lần SSR đầu, bạn sẽ thiết kế route middleware để kiểm tra phiên mà không giả định chỉ chạy trên trình duyệt ra sao?
Bạn sẽ phân biệt named middleware, global middleware và kiểm tra quyền tại server API như thế nào để việc ẩn hoặc chuyển hướng trang không bị coi là biện pháp bảo vệ dữ liệu duy nhất?
Một middleware xác thực chuyển người dùng sang trang đăng nhập nhưng cũng áp dụng chính trên trang đăng nhập, bạn sẽ nhận diện và ngăn vòng redirect liên tục như thế nào?
Ứng dụng có cả middleware kiểm tra locale và middleware kiểm tra quyền, bạn sẽ xác định thứ tự xử lý, dữ liệu phụ thuộc và trường hợp một middleware đã chuyển hướng như thế nào?
Khi middleware cần biết người dùng nào đang gọi trong SSR, bạn sẽ lấy thông tin từ request hiện tại như thế nào để không trộn phiên giữa các khách truy cập đồng thời?
Một trang chi tiết đang hiển thị mã đơn hàng cũ sau khi chỉ có query parameter trên URL thay đổi, bạn sẽ theo dõi các trường route cần thiết và cập nhật state ra sao?
Màn hình tìm kiếm bắt đầu tải dữ liệu khi query thay đổi nhưng người dùng điều hướng đi trước khi hoàn tất, bạn sẽ quản lý tác vụ và trạng thái UI còn hợp lệ như thế nào?
Bạn sẽ xây dựng cơ chế khôi phục vị trí cuộn của trang danh sách khi người dùng trở lại từ chi tiết như thế nào trong lúc nội dung phân trang đang được tải bất đồng bộ?
Một API trả đường dẫn đích để ứng dụng điều hướng sau đăng nhập, bạn sẽ xác minh đích nội bộ và kiểm soát trường hợp chuyển hướng ra website ngoài như thế nào?
Bạn sẽ giải thích cách dùng useState để giữ trạng thái dùng chung giữa component trong Nuxt SSR mà vẫn bảo đảm mỗi HTTP request có phạm vi dữ liệu riêng như thế nào?
Hai composable ở hai tính năng vô tình sử dụng cùng key của useState và ghi đè state của nhau, bạn sẽ thiết kế quy tắc đặt key hoặc tách phạm vi dữ liệu ra sao?
Một nhóm lưu thông tin người dùng vào biến module toàn cục được import bởi server renderer, bạn sẽ phân tích nguy cơ chia sẻ dữ liệu giữa các request và thiết kế lại như thế nào?
Bạn sẽ tách logic tái sử dụng thành composable Nuxt như thế nào để nó không phụ thuộc vào một page cụ thể và không tự gửi request ngoài ý muốn lúc được import?
Một composable đọc runtimeConfig để lấy địa chỉ dịch vụ, bạn sẽ phân biệt phần cấu hình có thể gửi tới trình duyệt với phần bí mật chỉ được đọc ở server như thế nào?
Một plugin truy cập localStorage trong lúc app đang được render trên server gây lỗi, bạn sẽ tổ chức phần mã chỉ chạy ở client và kiểm tra khác biệt hai môi trường ra sao?
Khi hai plugin Nuxt cần chạy theo thứ tự vì plugin sau phụ thuộc service do plugin trước cung cấp, bạn sẽ mô tả và kiểm tra thứ tự khởi tạo như thế nào?
Một dự án có nhiều composable được auto-import trùng tên với tiện ích nội bộ của module, bạn sẽ tìm nguồn phân giải import và tránh sự nhập nhằng về tên như thế nào?
Bạn sẽ thiết kế Nuxt Layer dùng chung cho nhiều ứng dụng và kiểm soát thứ tự override config, component và page như thế nào để không làm mất các tùy biến của từng sản phẩm?
Một tính năng cần mở rộng cấu hình Nuxt lúc build còn một tính năng khác chỉ cung cấp dependency khi app khởi tạo, bạn sẽ phân biệt module với runtime plugin theo tiêu chí nào?
Một page có lỗi dữ liệu không tìm thấy nhưng ứng dụng vẫn trả màn trắng, bạn sẽ phân biệt lỗi ở tầng page, error boundary và trang lỗi toàn ứng dụng ra sao?
Khi KeepAlive giữ lại component của một trang chi tiết sau khi người dùng chuyển route, bạn sẽ phát hiện và xử lý dữ liệu cũ hoặc subscription còn hoạt động như thế nào?
Một thành phần hiển thị thời gian theo múi giờ trình duyệt gây khác HTML do server tạo khi hydration, bạn sẽ xác định nguồn sai khác và tổ chức phần render phụ thuộc client như thế nào?
Một trang danh sách sản phẩm cần có dữ liệu trong HTML trả về để công cụ tìm kiếm đọc được, bạn sẽ lựa chọn useAsyncData hoặc useFetch trong giai đoạn setup thay vì chỉ gọi API sau onMounted như thế nào?
Khi một API sản phẩm được gọi bằng useFetch ở hai component trên cùng trang, bạn sẽ thiết kế key và cách chia sẻ trạng thái để tránh truy vấn trùng nhưng không trộn bộ lọc khác nhau ra sao?
Hai useAsyncData dùng cùng key nhưng handler và tùy chọn xử lý dữ liệu khác nhau, bạn sẽ giải thích nguy cơ chia sẻ state ngoài ý muốn và thống nhất hợp đồng dữ liệu như thế nào?
Người dùng đổi nhanh từ khóa khiến nhiều lần fetch đang chờ, bạn sẽ lựa chọn cơ chế dedupe và cách hủy hoặc bỏ qua response cũ để chỉ hiển thị kết quả mới như thế nào?
Một trang sử dụng reactive query parameter để lọc dữ liệu nhưng việc đổi tham số không tự cập nhật danh sách, bạn sẽ xác định dependency cần theo dõi trong useAsyncData như thế nào?
Bạn sẽ giải thích quá trình dữ liệu từ useAsyncData được lấy trên server, đưa vào Nuxt payload rồi tái sử dụng khi hydration để tránh tải lặp không cần thiết như thế nào?
Một endpoint cần cookie đăng nhập từ request SSR nhưng truy vấn server-side tới API ngoài không có cookie đó, bạn sẽ xác định ranh giới chuyển tiếp header và bảo vệ bí mật ra sao?
Trang báo cáo nhận payload API rất lớn nhưng template chỉ cần vài trường, bạn sẽ cân nhắc transform, pick và phân chia endpoint để giảm kích thước dữ liệu chuyển tới client như thế nào?
Một khu vực bên dưới màn hình không quan trọng với HTML ban đầu nhưng đang chặn điều hướng do phải chờ mạng, bạn sẽ đánh giá lazy data fetching và trạng thái placeholder như thế nào?
Một nút mở modal mới được phép tải dữ liệu sau khi người dùng bấm, bạn sẽ tổ chức các tùy chọn khởi tạo không chạy ngay và lời gọi thực thi dữ liệu theo yêu cầu ra sao?
Danh sách sản phẩm thay đổi sau khi người dùng thêm mặt hàng mới nhưng useAsyncData vẫn hiển thị dữ liệu cũ, bạn sẽ xác định key cần làm mới và cách invalidation phù hợp như thế nào?
Người dùng đăng xuất khỏi tài khoản A rồi đăng nhập tài khoản B trong cùng tab, bạn sẽ quản lý cache hoặc state của các lời gọi lấy dữ liệu cá nhân để không hiện thông tin của A ra sao?
Một request trả 404 cho mã sản phẩm không tồn tại, bạn sẽ phân biệt trạng thái lỗi của useAsyncData với lỗi cần chuyển thành HTTP 404 và trang lỗi Nuxt như thế nào?
Dashboard dùng giá trị pending để hiện loading nhưng nhấp nháy spinner ngay khi có dữ liệu được hydrate, bạn sẽ kiểm tra thời điểm tải và trạng thái giữa SSR với client như thế nào?
Một người dùng đổi giữa ba bộ lọc trước khi request đầu kết thúc, bạn sẽ thiết kế quản lý AbortSignal hoặc hủy tác vụ để tránh response cũ ghi đè UI như thế nào?
Handler trong useAsyncData trả undefined ở trường hợp dữ liệu rỗng, khiến ứng dụng có lúc gọi lại trên client sau SSR, bạn sẽ xác định hợp đồng giá trị trả về và xử lý trường hợp không có kết quả ra sao?
Một thao tác POST cập nhật hồ sơ được đặt trực tiếp trong useAsyncData và bị thực thi lại khi trang refresh, bạn sẽ tách luồng mutation khỏi data fetching có cache như thế nào?
Trong handler nút bấm cần gọi endpoint một lần rồi xử lý response, bạn sẽ lựa chọn $fetch so với useFetch dựa trên vòng đời composable và yêu cầu chia sẻ state như thế nào?
Một useAsyncData vừa tải dữ liệu vừa ghi analytics khi được thực thi trên cả server và client, bạn sẽ phân biệt thao tác thuần lấy dữ liệu với side effect và ngăn ghi trùng như thế nào?
Trang tổng hợp cần chờ ba API độc lập trước khi render, bạn sẽ cân nhắc chạy song song, xử lý lỗi từng phần và giới hạn thời gian chờ khi dùng useAsyncData như thế nào?
Hai trang cùng dùng một data key cố định cho kết quả tìm kiếm nhưng nhận các query khác nhau, bạn sẽ đưa những tham số nào vào key để tránh hiện kết quả của trang trước ra sao?
Khi API đột ngột bị giới hạn tốc độ và trả 429, bạn sẽ thiết kế thông báo, retry có kiểm soát và tránh tạo cơn bão request từ các component cùng trang như thế nào?
Một API trả Date dưới dạng chuỗi JSON và code dùng phương thức Date ngay sau hydration, bạn sẽ chuẩn hóa hoặc chuyển kiểu dữ liệu như thế nào qua ranh giới serialization?
Ứng dụng truyền object chứa phương thức class và kết nối database qua state dự kiến đưa vào SSR payload, bạn sẽ phân tích giới hạn serialization và dữ liệu nào tuyệt đối không được gửi ra sao?
Một phần biểu đồ chỉ cần lấy dữ liệu sau khi trình duyệt có kích thước khung vẽ, bạn sẽ chọn thời điểm fetch và giải thích giới hạn render phía server như thế nào?
Khi người dùng chuyển route trong lúc useAsyncData đang refresh, bạn sẽ xác định lúc nào cần duy trì cache dùng chung và lúc nào phải dọn tài nguyên không còn ai sử dụng như thế nào?
Một API server cung cấp danh mục có thời gian đổi rất dài nhưng useFetch được gọi lại ở mỗi lần vào trang, bạn sẽ quyết định caching và cơ chế refresh phù hợp với độ mới dữ liệu ra sao?
Bạn sẽ xây dựng test cho useAsyncData với phản hồi thành công, lỗi mạng, trạng thái dữ liệu rỗng và thay đổi key như thế nào để xác minh giao diện luôn nhất quán qua SSR và hydration?
Một trang Nuxt cần API lấy danh sách sản phẩm trong cùng dự án thay vì gọi dịch vụ bên ngoài trực tiếp từ trình duyệt, bạn sẽ tổ chức tệp route Nitro trong server/api và phân tách logic nghiệp vụ như thế nào?
Khi một đường dẫn API chỉ được phép xử lý POST còn client gọi GET, bạn sẽ quy định phương thức ở cấu trúc tệp server route và chuẩn hóa phản hồi lỗi ra sao?
Bạn sẽ phân biệt server route của Nitro và page route của Nuxt khi hai đường dẫn có tên giống nhau nhưng cần phục vụ loại nội dung khác nhau như thế nào?
Một API cập nhật giỏ hàng nhận id trong tham số đường dẫn, bạn sẽ lấy và xác thực route params ở tầng server trước khi truy cập cơ sở dữ liệu ra sao?
Khi endpoint tìm kiếm nhận số trang và bộ lọc từ query string, bạn sẽ xây dựng validation và giới hạn khoảng giá trị để tránh query tốn kém như thế nào?
Một endpoint Nitro nhận JSON tạo đơn hàng nhưng client gửi body thiếu trường hoặc sai kiểu, bạn sẽ thiết kế thông báo lỗi có cấu trúc và không để exception lộ chi tiết nội bộ như thế nào?
Bạn sẽ phân biệt các trường hợp dùng server middleware của Nitro và route middleware của Nuxt để xử lý log, xác thực hoặc chuyển hướng như thế nào?
Một server middleware chạy cho cả API và trang HTML nhưng đọc body của mọi request, bạn sẽ xác định tác động hiệu năng và rủi ro làm tiêu thụ request body trước handler như thế nào?
Khi API Nitro dùng runtimeConfig chứa API key bí mật để gọi dịch vụ thanh toán, bạn sẽ ngăn khóa này đi vào payload, log hoặc thuộc tính public trên client ra sao?
Một ứng dụng Nuxt vừa gọi API nội bộ từ server renderer vừa gọi API đó từ trình duyệt, bạn sẽ đánh giá sự khác biệt về cookie, header và cơ chế xác thực ở hai đường đi như thế nào?
Bạn sẽ thiết kế cơ chế lấy danh tính người dùng từ request event ở Nitro như thế nào để handler không tin vào userId tùy ý do client gửi lên?
Một API trả đơn hàng theo id nhưng chỉ kiểm tra người dùng đã đăng nhập, bạn sẽ bổ sung kiểm tra quyền truy cập theo bản ghi để chặn truy xuất dữ liệu khách hàng khác ra sao?
Một endpoint thay đổi dữ liệu dùng cookie phiên và được frontend gọi từ trình duyệt, bạn sẽ đánh giá nguy cơ CSRF và lựa chọn cách bảo vệ phù hợp với kiến trúc xác thực như thế nào?
Khi website có frontend trên domain khác cần gọi API Nitro, bạn sẽ thiết kế CORS theo origin, phương thức và credential để không mở rộng quyền quá mức ra sao?
Một endpoint đăng nhập bị thử mật khẩu hàng nghìn lần mỗi phút qua nhiều instance, bạn sẽ phối hợp rate limit dùng bộ nhớ chung, theo dõi và phản hồi hợp lý như thế nào?
Bạn sẽ quản lý lỗi từ dịch vụ HTTP ngoài trong Nitro như thế nào để phân biệt timeout, dữ liệu không hợp lệ, mất kết nối và lỗi 5xx khi trả response cho trình duyệt?
Một endpoint gửi yêu cầu tạo thanh toán đến nhà cung cấp, nhưng client timeout rồi tự gửi lại, bạn sẽ quản lý khóa idempotency và kết quả của request cũ ra sao?
Một webhook thanh toán yêu cầu xác thực chữ ký của body gốc, bạn sẽ tổ chức đọc dữ liệu thô, kiểm tra chữ ký và ngăn xử lý trùng sự kiện như thế nào?
Một endpoint upload ảnh nhận tệp dung lượng lớn và metadata, bạn sẽ kiểm soát kích thước, định dạng, vị trí lưu và tài nguyên bộ nhớ của worker Nitro ra sao?
Khi API xuất một báo cáo CSV chứa hàng trăm nghìn dòng, bạn sẽ đánh giá streaming response so với gom toàn bộ báo cáo vào bộ nhớ trước khi trả như thế nào?
Một tác vụ tạo báo cáo mất vài phút khiến request Nitro thường hết timeout, bạn sẽ thiết kế API khởi tạo job, theo dõi tiến độ và lấy kết quả theo kiến trúc bất đồng bộ ra sao?
Bạn sẽ tổ chức truy cập cơ sở dữ liệu từ các handler Nitro như thế nào để quản lý kết nối, vòng đời tài nguyên và transaction trong từng yêu cầu?
Trong một thao tác chuyển điểm giữa hai tài khoản, hai câu lệnh ghi có thể lỗi ở giữa, bạn sẽ thiết kế giao dịch phía server và phản hồi rollback nhất quán như thế nào?
Một Nitro handler được dùng đồng thời cho nhiều request, nhưng dữ liệu tài khoản được giữ trong biến module dùng chung, bạn sẽ phát hiện nguy cơ lộ dữ liệu xuyên người dùng và sửa kiến trúc ra sao?
Bạn sẽ xác định ranh giới cache dữ liệu công khai và dữ liệu phụ thuộc cookie trong server Nitro như thế nào để tránh trả nội dung riêng tư từ cache dùng chung?
Khi phản hồi API được cache qua nhiều instance nhưng một bản ghi vừa cập nhật, bạn sẽ chọn nơi lưu cache, cache key và cách vô hiệu hóa dựa trên độ mới dữ liệu ra sao?
Một route Nitro trả lỗi 500 nhưng log thiếu request ID nên khó tìm dấu vết qua nhiều dịch vụ, bạn sẽ xây dựng correlation ID và log có cấu trúc không chứa thông tin nhạy cảm như thế nào?
Bạn sẽ tạo kiểm thử cho handler Nitro với request hợp lệ, lỗi validation, quyền không đủ và lỗi dịch vụ ngoài như thế nào để không cần gọi database production hoặc API thật?
Một website Nuxt có trang marketing công khai, trang danh mục ít đổi và dashboard cá nhân hóa, bạn sẽ chọn SSR, prerender hoặc chỉ render client cho từng loại route dựa trên SEO và dữ liệu như thế nào?
Khi trang tài liệu được prerender lúc build nhưng nội dung CMS đã thay đổi sau đó, bạn sẽ thiết kế cơ chế phát hành lại hoặc làm mới nội dung để không phục vụ bản cũ quá lâu ra sao?
Một trang phụ thuộc cookie tài khoản nhưng bị cấu hình cache công khai theo đường dẫn, bạn sẽ xác định rủi ro lộ HTML SSR và xây dựng chính sách cache có xét danh tính như thế nào?
Bạn sẽ giải thích khác biệt giữa cache dữ liệu của useAsyncData, cache phản hồi Nitro và cache HTTP tại CDN bằng ví dụ trang danh mục có giá thay đổi như thế nào?
Khi bật chiến lược stale-while-revalidate cho route sản phẩm, bạn sẽ xác định khoảng chấp nhận dữ liệu cũ và cách bảo đảm thay đổi khẩn cấp được cập nhật ra sao?
Một trang có nội dung phụ thuộc query string nhưng CDN chỉ cache theo pathname, bạn sẽ thiết kế cache key và phân biệt các tham số thực sự ảnh hưởng tới phản hồi như thế nào?
Bạn sẽ phân biệt routeRules của Nuxt với quy tắc cache đặt ở reverse proxy để tránh hai tầng cùng giữ bản sao cũ không đồng bộ như thế nào?
Một dự án có nhiều route động theo slug nhưng chỉ một tập hữu hạn trang cần HTML tĩnh lúc build, bạn sẽ tổ chức danh sách prerender và kiểm tra đường dẫn bị bỏ sót ra sao?
Khi chuyển một route từ SSR sang render phía client để giảm tải server, bạn sẽ đánh giá tác động tới SEO, trải nghiệm tải đầu và yêu cầu xác thực như thế nào?
Một component phụ thuộc window, kích thước màn hình và localStorage nên gây lỗi trong SSR, bạn sẽ lựa chọn cách tách phần chỉ chạy phía client mà vẫn giữ HTML hữu ích như thế nào?
Một trang hiển thị giờ hiện tại bằng đồng hồ client nhưng server render giờ ở múi khác, bạn sẽ xác định nguồn hydration mismatch và tránh chênh lệch DOM ban đầu ra sao?
Khi một trang dùng Math.random để đặt id DOM trong cả server lẫn client, bạn sẽ tìm nguyên nhân hydration warning và thiết kế id ổn định giữa hai phía như thế nào?
Bạn sẽ thiết kế title và description động theo sản phẩm bằng useHead hoặc useSeoMeta như thế nào để metadata đúng ngay ở HTML trả về từ SSR?
Một trang được chia sẻ trên mạng xã hội nhưng ảnh Open Graph của sản phẩm hiển thị sai sau khi thay sản phẩm, bạn sẽ kiểm tra metadata server render và bộ nhớ đệm của bên chia sẻ ra sao?
Khi nhiều URL có tham số lọc dẫn đến nội dung gần giống nhau, bạn sẽ quyết định canonical URL, index/noindex và cấu trúc liên kết nội bộ để hạn chế trùng lặp SEO như thế nào?
Một trang danh sách có phân trang server-side, bạn sẽ bảo đảm công cụ tìm kiếm tìm thấy các trang nội dung sâu mà không phụ thuộc duy nhất vào thao tác cuộn vô hạn như thế nào?
Website phục vụ nhiều ngôn ngữ và vùng địa lý, bạn sẽ thiết kế URL, hreflang, canonical và thời điểm tải bản dịch để công cụ tìm kiếm nhận diện đúng từng phiên bản như thế nào?
Bạn sẽ lựa chọn dữ liệu cấu trúc phù hợp cho trang chi tiết sản phẩm và xác minh rằng thông tin được đưa vào HTML SSR khớp dữ liệu thực mà người dùng nhìn thấy như thế nào?
Một trang hồ sơ riêng tư vô tình xuất hiện trong sitemap được tạo từ danh sách route, bạn sẽ rà soát quy tắc robots, noindex và khả năng bảo vệ nội dung phía server ra sao?
Bạn sẽ thiết kế sitemap cho hàng trăm nghìn sản phẩm với những URL động để tránh sinh file quá lớn hoặc chứa URL đã bị xóa như thế nào?
Một trang trả mã HTTP 200 và nội dung thông báo không tìm thấy sản phẩm thay vì mã 404, bạn sẽ phân tích ảnh hưởng tới SEO và thay đổi cơ chế lỗi từ Nitro hoặc page ra sao?
Khi CDN lưu HTML SSR của trang khuyến mại quá lâu sau khi chương trình kết thúc, bạn sẽ phối hợp TTL, cache purge và kiểm tra thời điểm hết hạn để giảm rủi ro ra sao?
Một route cần gửi header bảo mật và cache khác các route còn lại, bạn sẽ xác định chỗ cấu hình trong Nuxt hoặc tầng proxy và cách kiểm thử header cuối cùng tới client ra sao?
Bạn sẽ đánh giá tác động của image optimization, kích thước ảnh responsive và lazy loading tới LCP trên trang sản phẩm SSR như thế nào để không làm chậm ảnh chính?
Một trang tài liệu có nhiều JavaScript không cần ngay khi tải đầu, bạn sẽ lựa chọn dynamic import, lazy component và giảm bundle theo route dựa trên số đo nào như thế nào?
Khi cùng một trang đạt điểm tốc độ tốt trong browser có cache ấm nhưng chậm với người dùng mới, bạn sẽ phân biệt TTFB, hydration time và thời gian tải asset như thế nào?
Bạn sẽ đo và so sánh tốc độ trang trước và sau khi đổi chiến lược render bằng những chỉ số trải nghiệm thực như LCP, INP và CLS cùng kết quả tải phía server như thế nào?
Một số bot tìm kiếm không chạy đầy đủ JavaScript nhưng vẫn cần đọc nội dung sản phẩm, bạn sẽ kiểm chứng HTML trả về, metadata và liên kết thực trên bản deploy như thế nào?
Một ứng dụng Nuxt dùng Nitro server API và SSR cần triển khai trên hạ tầng Node, bạn sẽ chọn output và runtime preset dựa trên khả năng chạy tiến trình dài hạn của nền tảng như thế nào?
Một nhóm muốn xuất toàn bộ website thành tệp tĩnh nhưng vẫn có các endpoint trong server/api, bạn sẽ xác định những chức năng nào không thể chạy trực tiếp trên static hosting ra sao?
Khi triển khai Nitro dưới mô hình serverless, các lượt yêu cầu đầu có độ trễ cao, bạn sẽ đo cold start và đánh giá tác động của dependency nặng lúc khởi tạo như thế nào?
Một API Nitro được chuyển sang edge runtime nhưng thư viện phụ thuộc API Node hoặc kết nối TCP không còn hoạt động, bạn sẽ xác định giới hạn runtime và tách phần triển khai ra sao?
Bạn sẽ phân biệt cấu hình có hiệu lực lúc build với runtimeConfig được cung cấp khi tiến trình chạy để một artifact Nuxt có thể dùng an toàn qua môi trường staging và production như thế nào?
Khi một API key cần thay đổi mà không muốn build lại toàn bộ frontend, bạn sẽ xác định phần cấu hình chỉ tồn tại phía server và tổ chức quy trình xoay secret ra sao?
Ứng dụng chạy trên nhiều instance nhưng trạng thái đăng nhập đang được lưu trong bộ nhớ một tiến trình Nitro, bạn sẽ đánh giá nguy cơ khi load balancer đổi instance và thiết kế lại như thế nào?
Một website có route cache tại nhiều instance nhưng không có cơ chế vô hiệu hóa chung, bạn sẽ thiết kế vị trí lưu trữ và phát tín hiệu cập nhật để nội dung nhất quán như thế nào?
Ứng dụng được phục vụ dưới tiền tố /portal qua reverse proxy, nhưng liên kết static asset và điều hướng client bị lỗi, bạn sẽ kiểm tra baseURL, routing và proxy header như thế nào?
Khi container Nuxt vừa được khởi động nhưng chưa sẵn sàng nhận request do tài nguyên phụ còn đang kết nối, bạn sẽ xây dựng liveness và readiness checks để tránh phục vụ lỗi ra sao?
Một bản phát hành cần thêm cột dữ liệu dùng bởi Nitro API trong lúc các instance phiên bản cũ vẫn hoạt động, bạn sẽ phối hợp migration và thứ tự rollout để hỗ trợ rollback như thế nào?
Sau deploy, browser đang mở bản HTML cũ cố tải chunk JavaScript đã bị xóa khỏi CDN, bạn sẽ thiết kế chiến lược giữ asset, xử lý lỗi tải chunk và chuyển phiên bản ra sao?
Bạn sẽ tổ chức kiểm thử route middleware có chuyển hướng theo phiên đăng nhập như thế nào để bao phủ cả tải URL trực tiếp qua SSR và điều hướng client giữa các trang?
Một trang useAsyncData có dữ liệu server khác dữ liệu giả lập trên client trong test, bạn sẽ kiểm tra SSR payload và quá trình hydration để phát hiện tải trùng hoặc nội dung lệch như thế nào?
Bạn sẽ xây dựng unit test cho composable dùng useState và useNuxtApp như thế nào để mỗi test có ngữ cảnh Nuxt độc lập và không dùng state còn sót từ test trước?
Một endpoint Nitro cần kiểm thử quyền, validation và lỗi dịch vụ phụ, bạn sẽ tổ chức fixture request, dependency giả và assertion status code, body, header ra sao?
Bạn sẽ thiết kế luồng end-to-end đi từ trang danh sách, mở chi tiết theo slug rồi trở lại với bộ lọc còn giữ, trong cả trường hợp điều hướng client và tải URL mới như thế nào?
Một trang hoạt động khi chạy JavaScript nhưng HTML SSR ban đầu không chứa nội dung quan trọng, bạn sẽ kiểm tra kết quả response thực tế và phân biệt lỗi fetch với lỗi render như thế nào?
Bạn sẽ kiểm thử SEO cho sản phẩm đã hết hàng và sản phẩm bị xóa như thế nào để xác minh title, canonical, dữ liệu cấu trúc và HTTP status tương ứng?
Một CDN giữ kết quả tìm kiếm theo query nhưng người dùng đăng nhập nhận bản cache của người khác, bạn sẽ tạo test bao phủ key, cookie và Cache-Control để ngăn lỗi rò dữ liệu ra sao?
Ứng dụng Nuxt có TTFB tăng khi lưu lượng lớn, bạn sẽ dùng số đo tracing để phân biệt thời gian chạy renderer, Nitro handler, database và dịch vụ bên ngoài như thế nào?
Khi bundle của một route tăng mạnh sau khi thêm thư viện biểu đồ, bạn sẽ phân tích kết quả build, kích thước chunk và chiến lược tải theo nhu cầu như thế nào?
Một tiến trình SSR có mức RAM tăng đều theo nhiều giờ và không giảm sau khi request hoàn tất, bạn sẽ tìm các tham chiếu giữ ngoài request context và cache không giới hạn ra sao?
Bạn sẽ tổ chức structured logging và correlation ID qua reverse proxy, SSR renderer, API Nitro và dịch vụ downstream như thế nào mà không ghi token hoặc dữ liệu cá nhân?
Một lỗi xảy ra sau khi server đã bắt đầu streaming HTML response, bạn sẽ phân tích khả năng thay đổi status code, hiển thị fallback và ghi nhận lỗi cho vận hành như thế nào?
Khi thêm Content Security Policy nghiêm ngặt khiến hydration hoặc script của ứng dụng không chạy, bạn sẽ kiểm tra các tài nguyên hợp lệ và cơ chế nonce hoặc hash ra sao?
Một route SSR phụ thuộc thông tin tenant lấy từ domain nhưng tầng cache chỉ dùng pathname, bạn sẽ thiết kế cách xác thực tenant và phân tách cache dữ liệu theo tenant như thế nào?
Một đợt phát hành Nuxt gây lỗi 500 trên production nhưng route đã được prerender và CDN đang giữ bản cũ, bạn sẽ xây dựng quy trình khoanh vùng, rollback, purge cache và xác minh dịch vụ ra sao?
