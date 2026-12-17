Khi bắt đầu một ứng dụng Next.js dùng App Router, bạn sẽ thiết kế cấu trúc thư mục app để phản ánh các đường dẫn công khai và các khu vực dùng chung layout như thế nào?
Nếu hai trang con cùng dùng navigation và trạng thái của layout cha, bạn sẽ giải thích sự khác biệt vòng đời giữa layout, page và template khi người dùng chuyển route ra sao?
Trong một dashboard có layout quản trị và layout tài khoản riêng, bạn sẽ tổ chức nested layouts để không lặp giao diện và không làm sai cấu trúc URL như thế nào?
Khi cần gom các route thuộc cùng một nhóm kỹ thuật nhưng không muốn tên nhóm xuất hiện trong URL, bạn sẽ cân nhắc route groups và rủi ro xung đột đường dẫn ra sao?
Đối với trang chi tiết sản phẩm nhận slug động, bạn sẽ thiết kế dynamic segments, validate tham số và phản hồi khi không tìm thấy sản phẩm như thế nào?
Nếu ứng dụng cần xử lý nhiều phần đường dẫn cho trang tài liệu có cấu trúc cây, bạn sẽ phân biệt catch-all và optional catch-all routes theo tình huống sử dụng ra sao?
Khi một segment động có thể đại diện cho hàng nghìn tài nguyên, bạn sẽ quyết định tài nguyên nào được chuẩn bị trước lúc build và tài nguyên nào xử lý theo request như thế nào?
Trong một ứng dụng có cả trang công khai và trang riêng theo người dùng, bạn sẽ xác định ranh giới route và layout để tránh vô tình chia sẻ dữ liệu phiên đăng nhập ra sao?
Nếu chuyển một phần chức năng từ Pages Router sang App Router, bạn sẽ đánh giá những khác biệt về lifecycle, fetching và routing trước khi di chuyển như thế nào?
Khi liên kết tới route động bằng Link, bạn sẽ xử lý encoding của slug và tạo URL nhất quán để tránh sai đường dẫn với ký tự đặc biệt như thế nào?
Một trang danh sách hỗ trợ lọc qua query string, bạn sẽ xác định state nào nằm trong URL và state nào chỉ nằm trong component để hỗ trợ back/forward như thế nào?
Khi người dùng mở modal chi tiết từ danh sách nhưng tải lại URL trực tiếp phải thấy trang chi tiết đầy đủ, bạn sẽ thiết kế intercepted routes và hành vi điều hướng như thế nào?
Trong giao diện dùng parallel routes cho nhiều vùng nội dung, bạn sẽ xác định default view và ứng xử của từng slot khi reload hoặc điều hướng không khớp như thế nào?
Nếu ứng dụng hiển thị loading skeleton cho một segment đang tải chậm, bạn sẽ lựa chọn ranh giới loading và Suspense để phần layout còn lại vẫn phản hồi như thế nào?
Khi một component con ném lỗi lúc render trên máy chủ hoặc phía client, bạn sẽ đặt error boundary ở cấp segment nào để lỗi không làm mất toàn bộ trang ra sao?
Đối với một URL động không còn tài nguyên tương ứng, bạn sẽ phân biệt điều hướng tới not-found với lỗi không mong muốn và phản hồi HTTP phù hợp như thế nào?
Nếu một nested layout chứa tác vụ tải dữ liệu chậm, bạn sẽ phân tích tác động của nó tới streaming và lựa chọn vị trí Suspense để tránh chặn toàn trang ra sao?
Khi muốn khôi phục vị trí cuộn và state biểu mẫu giữa các lần điều hướng, bạn sẽ đánh giá những phần tử nào được giữ lại nhờ layout và phần nào bị mount lại ra sao?
Trong một ứng dụng đa ngôn ngữ, bạn sẽ tổ chức segment locale, canonical URL và redirect để không tạo nội dung trùng lặp giữa các ngôn ngữ như thế nào?
Khi một tuyến có nhiều điều kiện chuyển hướng phụ thuộc xác thực và vai trò, bạn sẽ phân chia nhiệm vụ giữa xử lý ở lớp request, server render và logic trong page ra sao?
Nếu route có thể được prefetch trước khi người dùng bấm liên kết, bạn sẽ kiểm tra chi phí tải dữ liệu và nguy cơ hiển thị state cũ sau một thao tác ghi như thế nào?
Trong App Router, bạn sẽ giải thích vì sao phân biệt Server Component và Client Component quan trọng hơn việc gọi mọi component là SSR hay CSR ra sao?
Khi một component cần useState, useEffect và sự kiện click, bạn sẽ xác định ranh giới dùng client component mà không đẩy cả layout lên client như thế nào?
Nếu một thư viện UI cần window hoặc document ngay lúc import, bạn sẽ xử lý việc tích hợp trong môi trường có server render để tránh lỗi runtime như thế nào?
Đối với một trang chứa form tương tác bên trong phần mô tả sản phẩm tĩnh, bạn sẽ chia server và client components như thế nào để giảm JavaScript tải xuống?
Khi truyền dữ liệu từ Server Component sang Client Component, bạn sẽ kiểm tra khả năng serialize của props và cách biểu diễn những kiểu dữ liệu đặc biệt ra sao?
Nếu một Client Component cần hiển thị nội dung từ Server Component, bạn sẽ thiết kế ranh giới composition để không buộc nội dung server chạy lại trên client như thế nào?
Khi developer thêm chỉ thị client ở một component nằm rất cao trong cây giao diện, bạn sẽ đo thay đổi bundle size và lượng mã được chuyển xuống trình duyệt ra sao?
Một trang Next.js hiển thị thời gian hiện tại và số ngẫu nhiên khác nhau giữa server và client, bạn sẽ điều tra nguyên nhân hydration mismatch theo cách nào?
Nếu một thành phần render khác nhau tùy kích thước cửa sổ, bạn sẽ thiết kế giao diện ban đầu và bước cập nhật sau hydration để tránh chênh lệch markup như thế nào?
Khi một ứng dụng dùng thư viện xử lý dữ liệu chỉ được phép chạy ở máy chủ, bạn sẽ bảo đảm module không bị import nhầm vào client bundle bằng cách nào?
Đối với một dashboard phụ thuộc cả dữ liệu dùng chung và dữ liệu riêng của tài khoản, bạn sẽ tách các thành phần server và client cùng ranh giới cache như thế nào?
Nếu client component gọi một API nội bộ chỉ để lấy dữ liệu server đã có khi render, bạn sẽ phân tích đường đi của request và cơ hội giảm round trip ra sao?
Khi một page có nhiều truy vấn độc lập, bạn sẽ thiết kế các phép fetch song song và ranh giới streaming để tránh tạo chuỗi chờ tuần tự như thế nào?
Nếu dữ liệu từ một hệ thống ngoài trả rất chậm, bạn sẽ quyết định render phần nào trước và phần nào hiện placeholder bằng Suspense như thế nào?
Trong ứng dụng có nhiều tác vụ async trên máy chủ, bạn sẽ bảo đảm lỗi của một nguồn dữ liệu không làm toàn bộ layout thất bại ngoài ý muốn ra sao?
Đối với dữ liệu được lấy trực tiếp từ database trong Server Component, bạn sẽ kiểm soát thông tin xác thực và tránh truyền secret sang props của client ra sao?
Khi một người dùng chuyển tài khoản trên cùng trình duyệt, bạn sẽ bảo đảm thông tin hiện trong Server Component không lấy lại kết quả đã cache của tài khoản cũ như thế nào?
Nếu thành phần client vừa quản lý state form vừa cần dữ liệu mới từ server sau submit, bạn sẽ phối hợp cập nhật lạc quan, refresh và xử lý rollback ra sao?
Khi một ứng dụng dùng dynamic import cho thành phần nặng, bạn sẽ đánh giá ranh giới tải theo tương tác và tác động đến trải nghiệm lần mở đầu như thế nào?
Đối với UI có nhiều component tái sử dụng, bạn sẽ xác định những package phụ thuộc browser API cần được cách ly khỏi cây server components như thế nào?
Nếu một trang chỉ cần hiển thị dữ liệu đã có trong request, bạn sẽ phân biệt trường hợp server render là đủ với trường hợp cần client-side fetching vì tương tác liên tục ra sao?
Khi một component client cần lắng nghe thay đổi URL, bạn sẽ phối hợp hook điều hướng với state để tránh chạy lại side effect vô hạn như thế nào?
Trong cùng một trang, bạn sẽ cân nhắc trade-off giữa SSR, static generation và dynamic rendering theo tính mới của dữ liệu và yêu cầu cá nhân hóa ra sao?
Nếu một trang được prerender khi build nhưng client vẫn thấy dữ liệu cập nhật sau hydration, bạn sẽ mô tả cách kiểm tra nội dung ban đầu và nguồn cập nhật phía client như thế nào?
Khi Next.js thay đổi mặc định caching giữa các phiên bản, bạn sẽ xác minh hành vi thực của fetch và route bằng tài liệu phiên bản cùng kiểm thử nào?
Đối với danh mục sản phẩm ít thay đổi, bạn sẽ xác định TTL, chiến lược làm mới và chỉ số độ cũ chấp nhận được cho dữ liệu cache như thế nào?
Nếu dữ liệu giá bán thay đổi bất thường trong ngày, bạn sẽ quyết định nên dùng revalidation theo thời gian hay kích hoạt làm mới từ sự kiện thay đổi ra sao?
Khi một Server Component lấy dữ liệu người dùng bằng cookie, bạn sẽ bảo vệ ranh giới cache để dữ liệu không trở thành kết quả dùng chung cho mọi phiên như thế nào?
Đối với các nguồn dữ liệu khác nhau trong cùng một page, bạn sẽ chọn policy cache riêng cho dữ liệu công khai và dữ liệu thời gian thực như thế nào?
Nếu một mutation cập nhật sản phẩm thành công nhưng trang chi tiết vẫn hiện giá cũ, bạn sẽ xác định cache tier nào cần được làm mới theo đường dẫn hoặc tag ra sao?
Khi dữ liệu được dùng bởi trang danh sách và trang chi tiết, bạn sẽ chọn quy ước cache tag để invalidation trúng đủ các nơi sử dụng mà không xóa thừa ra sao?
Nếu người quản trị cập nhật thông tin hàng loạt, bạn sẽ xây chiến lược revalidation nhằm tránh cùng lúc tái tạo quá nhiều trang và tăng tải database như thế nào?
Trong một ứng dụng có CDN, cache phía server và cache điều hướng trong trình duyệt, bạn sẽ mô tả cách kiểm tra từng tầng khi người dùng báo dữ liệu cũ ra sao?
Khi một Route Handler trả JSON có Cache-Control, bạn sẽ phân biệt HTTP cache của client/CDN với các cơ chế caching dữ liệu phía Next.js như thế nào?
Nếu một route vừa đọc cookies vừa truy cập dữ liệu có thể cache, bạn sẽ xác định ảnh hưởng của request-specific APIs lên khả năng prerender và caching ra sao?
Khi một trang được xem nhiều nhưng nội dung mới xuất hiện rất hiếm, bạn sẽ cân nhắc chi phí tính toán và tính nhất quán của stale-while-revalidate như thế nào?
Đối với dữ liệu có ràng buộc đọc ngay sau khi ghi, bạn sẽ bảo đảm người vừa cập nhật thấy dữ liệu mới trong khi các client khác vẫn dùng cache phù hợp ra sao?
Nếu dùng cache theo user ID, bạn sẽ thiết kế cache key và chính sách xóa dữ liệu sau khi quyền truy cập bị thu hồi như thế nào?
Khi phiên đăng nhập hết hạn nhưng router vẫn giữ payload của một trang cũ, bạn sẽ thiết kế hành vi điều hướng và làm mới state xác thực ra sao?
Một phiên bản ứng dụng có cơ chế cache mới hoặc tùy chọn opt-in riêng, bạn sẽ kiểm tra cấu hình build và thay đổi semantic trước khi áp lại các mẹo tối ưu cũ như thế nào?
Nếu đặt thời gian revalidation rất ngắn cho nhiều tài nguyên được truy cập đồng thời, bạn sẽ đo độ nóng cache và nguy cơ thác request vào hệ thống nguồn ra sao?
Đối với một ứng dụng chạy nhiều instance, bạn sẽ đánh giá nơi lưu cache, cơ chế chia sẻ invalidation và hiện tượng hai instance trả dữ liệu khác nhau ra sao?
Khi phát hành phiên bản mới thay đổi schema dữ liệu cache, bạn sẽ xác định cách cô lập khóa theo phiên bản và xử lý dữ liệu cũ còn tồn tại như thế nào?
Nếu build ứng dụng trên CI không có quyền truy cập dữ liệu production, bạn sẽ quyết định route nào không được fetch dữ liệu động tại build time như thế nào?
Khi dùng generateStaticParams cho tập route lớn, bạn sẽ chọn quy mô prerender và ứng xử với tham số chưa được tạo sẵn như thế nào?
Một hệ thống giới thiệu sản phẩm theo vùng cần nội dung khác nhau theo cookie hoặc header, bạn sẽ đánh giá khả năng caching và tránh dùng cache công khai sai đối tượng ra sao?
Khi phân tích hiệu năng, bạn sẽ phân biệt thời gian tạo HTML, thời gian truyền RSC payload, hydration và thời gian dữ liệu đã cache được đọc như thế nào?
Nếu một Server Action thay đổi dữ liệu nhưng client không cập nhật đúng, bạn sẽ phân biệt invalidation trên server và refresh phần giao diện hiện tại như thế nào?
Trong ứng dụng cần báo trạng thái đồng bộ theo thời gian thực, bạn sẽ quyết định giới hạn của cache định kỳ và khi nào cần push hoặc polling phía client ra sao?
Khi một phần nội dung công khai có thể static nhưng phần giỏ hàng phụ thuộc người dùng, bạn sẽ tổ chức ranh giới render để tối ưu cache mà không lộ dữ liệu cá nhân ra sao?
Nếu một trang dùng fetch với nhiều options và dữ liệu từ database trực tiếp, bạn sẽ xác định những nơi cần cơ chế cache tường minh theo phiên bản framework đang dùng ra sao?
Khi Client Component gửi POST tới Route Handler, bạn sẽ thiết kế đường đi của HTTP request, kiểm tra dữ liệu và phản hồi lỗi có cấu trúc như thế nào?
Đối với một Route Handler nhận tham số động từ URL và query string, bạn sẽ chuẩn hóa parsing và validation để không tin tưởng dữ liệu do client cung cấp ra sao?
Nếu Route Handler dùng GET để thay đổi trạng thái nghiệp vụ, bạn sẽ giải thích rủi ro prefetch và tính chất safe method của HTTP trong thiết kế endpoint như thế nào?
Khi API tạo tài nguyên từ POST thành công, bạn sẽ lựa chọn status code, Location và body response nhằm giữ hợp đồng nhất quán với client như thế nào?
Đối với endpoint upload file lớn, bạn sẽ kiểm tra giới hạn runtime, kích thước body và cách stream dữ liệu thay vì gom toàn bộ vào RAM ra sao?
Nếu client gửi form-data và JSON tới hai endpoint khác nhau, bạn sẽ xử lý Content-Type và parser trong Route Handler để không báo lỗi sai ngữ nghĩa như thế nào?
Khi một endpoint cần đọc token trong Authorization header, bạn sẽ tách logic xác thực khỏi logic xử lý dữ liệu và hạn chế trả thông tin nhạy cảm trong lỗi ra sao?
Đối với Route Handler tạo response tùy chỉnh, bạn sẽ xây quy ước status code, content type và cache headers tương ứng với từng tình huống như thế nào?
Nếu một dịch vụ ngoài chậm làm Route Handler timeout, bạn sẽ thiết kế timeout, cancellation và retry có giới hạn để tránh tăng tải hệ thống ra sao?
Khi Route Handler phát sinh exception sau khi đã bắt đầu streaming response, bạn sẽ phân tích giới hạn thay đổi header và cách kết thúc luồng an toàn ra sao?
Trong ứng dụng có API công khai và API dùng nội bộ bởi giao diện, bạn sẽ quyết định khi nào server component gọi trực tiếp service thay vì tự gọi HTTP tới chính ứng dụng ra sao?
Nếu một Route Handler chạy trên Edge runtime nhưng thư viện phụ thuộc Node.js API, bạn sẽ phát hiện giới hạn tương thích và lựa chọn runtime cho route như thế nào?
Khi client tải báo cáo CSV lớn từ Route Handler, bạn sẽ bảo vệ bộ nhớ, phản hồi ngắt kết nối và dọn tài nguyên khi người dùng hủy download ra sao?
Đối với request có idempotency key, bạn sẽ tổ chức xử lý mutation ở Route Handler và dữ liệu bền vững để retry không tạo hai giao dịch như thế nào?
Nếu nhiều Route Handlers có cùng quy tắc xác thực và logging, bạn sẽ chia sẻ service hoặc wrapper mà vẫn giữ trách nhiệm riêng của mỗi endpoint như thế nào?
Trong ứng dụng có webhook từ hệ thống thanh toán, bạn sẽ kiểm tra chữ ký payload, xử lý body nguyên bản và tính chống xử lý lặp như thế nào?
Nếu webhook cần xử lý lâu hơn thời gian phản hồi cho phép, bạn sẽ thiết kế đường đi lưu sự kiện vào hàng đợi bền vững và xác nhận đã nhận như thế nào?
Khi một endpoint cần gắn cookie mới vào response, bạn sẽ xác định nơi thiết lập HttpOnly, Secure, SameSite và thời hạn phù hợp như thế nào?
Đối với phản hồi API có dữ liệu riêng của người dùng, bạn sẽ thiết lập Cache-Control để tránh proxy trung gian lưu và phát dữ liệu qua tài khoản khác ra sao?
Nếu một Route Handler chỉ dành cho internal requests nhưng URL có thể truy cập từ Internet, bạn sẽ xây cơ chế authentication và authorization thay vì tin header tự đặt ra sao?
Khi người dùng submit form qua Server Action, bạn sẽ xác định dữ liệu nào cần validate lại trên server dù UI đã kiểm tra trước đó như thế nào?
Nếu một Server Action đang dùng để sửa tài nguyên theo ID, bạn sẽ kiểm tra quyền sở hữu ngay trong action để không tin vào việc nút sửa bị ẩn trên client ra sao?
Trong ứng dụng xử lý đặt hàng, bạn sẽ lựa chọn Server Action hay Route Handler dựa trên client tiêu thụ, hợp đồng HTTP công khai và yêu cầu tích hợp ra sao?
Khi người dùng bấm submit hai lần do mạng chậm, bạn sẽ thiết kế chống ghi trùng bằng trạng thái UI và ràng buộc bền vững phía server như thế nào?
Nếu người dùng cập nhật profile bằng optimistic UI nhưng server từ chối vì validation, bạn sẽ xử lý rollback và hiển thị lỗi theo trường thế nào?
Khi thao tác cập nhật làm thay đổi dữ liệu hiện ở nhiều route, bạn sẽ kết hợp mutation, revalidation và điều hướng để người dùng không thấy dữ liệu cũ ra sao?
Nếu Server Action gửi email và ghi database trong một thao tác, bạn sẽ tổ chức transaction và side effect để tránh gửi email cho giao dịch đã thất bại ra sao?
Khi một Server Action được tham chiếu từ Client Component, bạn sẽ giải thích ranh giới tin cậy và vì sao cần kiểm tra auth trong chính thao tác server ra sao?
Nếu thao tác xóa cần xác nhận của người dùng, bạn sẽ thiết kế UI pending state và xử lý response để tránh nhầm lỗi mạng với xóa thành công như thế nào?
Đối với form có nhiều bước và người dùng có thể refresh, bạn sẽ xác định dữ liệu nào lưu tạm phía client và dữ liệu nào cần ghi bền vững trên server ra sao?
Khi một form tải file kèm metadata, bạn sẽ phân biệt trách nhiệm upload, kiểm tra file và lưu trữ với phần mutation của Server Action như thế nào?
Nếu thao tác thay đổi mật khẩu cần vô hiệu hóa phiên đăng nhập cũ, bạn sẽ thiết kế luồng mutation, cookie và invalidation trạng thái xác thực ra sao?
Trong ứng dụng có dữ liệu bị sửa đồng thời bởi nhiều người, bạn sẽ xử lý optimistic concurrency và thông báo conflict tại form như thế nào?
Khi phân tích lỗi Server Action, bạn sẽ giới hạn nội dung exception trả về client và giữ trace ID phục vụ quan sát phía server ra sao?
Nếu form được dùng khi JavaScript tải chậm hoặc không hoạt động, bạn sẽ quyết định trải nghiệm progressive enhancement và hành vi submit dự phòng như thế nào?
Trong một ứng dụng đăng nhập bằng cookie session, bạn sẽ thiết kế chỗ tạo, xác minh và thu hồi session phù hợp với App Router như thế nào?
Khi người dùng truy cập trang quản trị trực tiếp qua URL, bạn sẽ kiểm tra quyền tại tầng lấy dữ liệu hoặc server render thay vì chỉ redirect từ client như thế nào?
Nếu kiểm tra quyền truy cập ở layout cha nhưng endpoint API con có đường vào riêng, bạn sẽ xác định vị trí cần kiểm tra lại authorization cho từng operation ra sao?
Khi một user có thể thuộc nhiều tổ chức, bạn sẽ truyền tenant context đáng tin cậy tới truy vấn database và ngăn user tự chọn tenant khác qua tham số URL như thế nào?
Đối với một Route Handler trả thông tin hồ sơ theo ID, bạn sẽ thiết kế object-level authorization thay vì chỉ kiểm tra request đã đăng nhập ra sao?
Nếu nội dung HTML được cache trước khi đăng nhập nhưng sau đó chứa tên người dùng, bạn sẽ xác định nguyên nhân rò rỉ dữ liệu và kiểm tra cache key như thế nào?
Khi cookie phiên được thiết lập qua HTTPS ở load balancer, bạn sẽ kiểm tra thuộc tính cookie và headers do proxy chuyển tới Next.js như thế nào?
Nếu ứng dụng cần CSRF protection với cookie authentication, bạn sẽ đánh giá những loại mutation và mô hình request nào cần được bảo vệ như thế nào?
Khi một người dùng mở đường dẫn next do client cung cấp sau login, bạn sẽ ngăn open redirect và kiểm tra miền đích hợp lệ ra sao?
Trong ứng dụng có quyền chỉnh sửa được lưu ở database, bạn sẽ xác định cách làm mới quyền sau khi quản trị viên thu hồi mà không dựa vào client state cũ như thế nào?
Nếu một environment variable chứa secret được dùng trong module có thể nhập vào client bundle, bạn sẽ phát hiện nguy cơ rò rỉ và tổ chức mã server-only như thế nào?
Khi cấu hình biến môi trường public được đóng vào bundle lúc build, bạn sẽ phân biệt thay đổi có hiệu lực tại build time với runtime ở nhiều môi trường ra sao?
Đối với truy vấn tới dịch vụ bên ngoài, bạn sẽ tránh gửi token riêng người dùng tới domain do client nhập bằng cách kiểm tra allowlist và đích request như thế nào?
Nếu ứng dụng render nội dung Markdown/HTML do user nhập, bạn sẽ kiểm tra sanitization và ngữ cảnh hiển thị để phòng ngừa XSS như thế nào?
Trong một ứng dụng có middleware hoặc Proxy xử lý request tùy phiên bản Next.js, bạn sẽ đánh giá giới hạn của kiểm tra sơ bộ và vì sao endpoint vẫn phải tự xác thực ra sao?
Khi server đọc dữ liệu riêng và truyền xuống client, bạn sẽ kiểm soát serializer để không phát tán field ẩn, token hoặc metadata nội bộ trong RSC payload như thế nào?
Nếu API chấp nhận tham số sort hoặc filter từ query, bạn sẽ giới hạn danh sách field được phép để tránh truy vấn tùy ý hoặc làm lộ thuộc tính nhạy cảm ra sao?
Khi ứng dụng dùng dịch vụ xác thực bên thứ ba, bạn sẽ kiểm tra callback URL, state và cách liên kết phiên sau đăng nhập để tránh login confusion như thế nào?
Đối với một dashboard cá nhân, bạn sẽ phân biệt logic bảo vệ UI và logic bảo vệ dữ liệu khi thiết kế test cho người chưa đăng nhập và người khác tổ chức ra sao?
Nếu cần kiểm soát rate limiting với ứng dụng nhiều instance, bạn sẽ thiết kế nơi lưu bộ đếm chung và xác định danh tính request đáng tin cậy như thế nào?
Trong App Router, bạn sẽ tổ chức metadata tĩnh ở layout và metadata động ở trang chi tiết để mỗi URL có title, description phù hợp như thế nào?
Nếu metadata của trang sản phẩm phụ thuộc dữ liệu fetched trên server, bạn sẽ phối hợp generateMetadata và dữ liệu render để tránh request trùng hoặc metadata cũ ra sao?
Khi nhiều trang dùng ảnh Open Graph mặc định nhưng trang chiến dịch có ảnh riêng, bạn sẽ xác định quy tắc kế thừa và override metadata như thế nào?
Đối với ứng dụng đa ngôn ngữ, bạn sẽ thiết kế canonical URL và hreflang hoặc metadata tương ứng để các biến thể ngôn ngữ không bị hiểu là bản sao ra sao?
Nếu một trang có query string dùng để sắp xếp sản phẩm nhưng nội dung chính không đổi, bạn sẽ chọn canonical URL để tránh lập chỉ mục nhiều biến thể không cần thiết như thế nào?
Khi cần tạo sitemap cho danh mục hàng trăm nghìn sản phẩm, bạn sẽ phân chia dữ liệu, cập nhật và giới hạn chi phí sinh sitemap như thế nào?
Nếu có khu vực admin không nên xuất hiện trong kết quả tìm kiếm, bạn sẽ phân biệt robots metadata, robots.txt và cơ chế bắt buộc xác thực ra sao?
Khi một trang dùng ảnh kích thước lớn làm nội dung chính, bạn sẽ kết hợp image optimization, kích thước hiển thị và ưu tiên tải để cải thiện LCP ra sao?
Nếu font web gây thay đổi bố cục lúc tải, bạn sẽ xác định chiến lược nhúng font, fallback và đo CLS của trang Next.js như thế nào?
Khi nội dung chính hiển thị sớm nhưng tương tác mất nhiều thời gian, bạn sẽ đo INP, JavaScript hydration và third-party scripts để tìm nút thắt ra sao?
Trong một trang có dữ liệu động cần SEO, bạn sẽ kiểm tra HTML ban đầu, metadata và nội dung được gửi cho bot thay vì chỉ dựa vào ảnh chụp trên browser như thế nào?
Nếu một lỗi dữ liệu làm trang product trả nội dung không tồn tại nhưng vẫn HTTP 200, bạn sẽ đánh giá ảnh hưởng tới SEO và cách trả status thích hợp ra sao?
Khi phát hành trang mới thay thế URL cũ, bạn sẽ chọn redirect 301 hoặc 308 phù hợp và kiểm soát chuỗi redirect để giữ liên kết hợp lệ ra sao?
Đối với trang cần schema.org structured data, bạn sẽ tạo JSON-LD an toàn và kiểm tra trường đầu vào trước khi nhúng vào HTML như thế nào?
Nếu nhiều route động tạo metadata ở runtime, bạn sẽ đánh giá chi phí lấy dữ liệu và khả năng caching metadata theo cùng chính sách dữ liệu trang ra sao?
Khi một page Next.js có cả unit test và end-to-end test, bạn sẽ xác định hành vi nào thuộc component thuần và hành vi nào phải xác minh qua request thật ra sao?
Nếu component có cả server data fetching và client interaction, bạn sẽ chia test để kiểm tra server output, hydrate và thao tác sau hydration như thế nào?
Đối với Route Handler yêu cầu authentication, bạn sẽ xây test cho thiếu phiên, phiên hết hạn, người thiếu quyền và request hợp lệ như thế nào?
Khi kiểm thử thao tác Server Action, bạn sẽ mô phỏng payload không hợp lệ và cố sửa tài nguyên thuộc người dùng khác để kiểm tra quyền phía server ra sao?
Nếu một trang route động chỉ lỗi khi refresh trực tiếp mà hoạt động khi chuyển bằng Link, bạn sẽ thiết kế end-to-end test bao phủ cả hai đường điều hướng như thế nào?
Trong kiểm thử data caching, bạn sẽ kiểm tra kết quả trước và sau revalidation bằng cách cố định thời gian và nguồn dữ liệu ra sao?
Khi một mutation thành công nhưng UI vẫn hiển thị dữ liệu cũ, bạn sẽ viết test tích hợp để xác minh cache invalidation và hành vi refresh như thế nào?
Nếu một loading skeleton biến mất trước khi dữ liệu thật hoàn tất, bạn sẽ xác định phép thử nào kiểm tra ranh giới Suspense và thứ tự streaming như thế nào?
Đối với trang cá nhân hóa, bạn sẽ thiết kế test qua hai phiên người dùng để phát hiện việc cache hoặc render lộ dữ liệu chéo tài khoản như thế nào?
Khi một extension hoặc thư viện browser chỉ lỗi trong server build, bạn sẽ thiết kế kiểm tra CI để phát hiện import module không tương thích trước khi deploy ra sao?
Nếu lỗi hydration chỉ xuất hiện trên browser với timezone khác CI, bạn sẽ tạo test bao phủ locale, timezone và giá trị thời gian không quyết định như thế nào?
Trong bài test SEO, bạn sẽ kiểm tra title, description, canonical, Open Graph và status code của URL động bằng những kịch bản dữ liệu nào?
Khi ứng dụng có cả môi trường preview và production, bạn sẽ cấu hình test chống gọi nhầm dịch vụ thật và kiểm soát secret theo từng deployment ra sao?
Nếu một API client được mock trong unit test nhưng Route Handler production dùng data service thật, bạn sẽ bổ sung integration test nhằm kiểm tra validation và lỗi downstream ra sao?
Khi đo hiệu năng sau release, bạn sẽ phân biệt Core Web Vitals từ người dùng thật với kết quả Lighthouse trong lab để quyết định ưu tiên tối ưu như thế nào?
Đối với build Next.js cần chạy trong CI và container, bạn sẽ xác định phiên bản Node.js, lockfile và chế độ cài dependency để bảo đảm kết quả lặp lại ra sao?
Nếu production triển khai bằng Node.js server còn staging dùng môi trường serverless, bạn sẽ đối chiếu runtime APIs, filesystem và vòng đời xử lý request như thế nào?
Khi một Route Handler cần native Node.js module, bạn sẽ xác định môi trường runtime và giới hạn triển khai trước khi chọn Edge hay Node như thế nào?
Nếu ứng dụng phụ thuộc file được tạo trong lúc chạy, bạn sẽ phân tích sự khác biệt giữa filesystem tồn tại lâu dài trên máy chủ và filesystem tạm trong serverless/container ra sao?
Đối với container production, bạn sẽ tổ chức multi-stage build, artifact cần thiết và quyền chạy không phải root để giảm dung lượng cùng bề mặt tấn công như thế nào?
Khi cần đóng gói ứng dụng ở chế độ standalone, bạn sẽ kiểm tra các tệp static, public assets và dependency runtime cần đi cùng artifact như thế nào?
Nếu môi trường production dùng reverse proxy trước Next.js, bạn sẽ kiểm tra forwarded headers, host, HTTPS và các URL tuyệt đối được tạo trong ứng dụng ra sao?
Khi ứng dụng được gắn dưới một đường dẫn con thay vì gốc domain, bạn sẽ đánh giá ảnh hưởng tới routing, asset path, redirect và link nội bộ như thế nào?
Nếu nhiều instance cùng phục vụ nội dung có cache, bạn sẽ kiểm tra chiến lược shared cache và invalidation để tránh mỗi instance hiển thị dữ liệu khác nhau ra sao?
Khi serverless function cold start làm p99 API tăng, bạn sẽ tách thời gian khởi động runtime, tải dependency và thực thi dữ liệu để tìm cơ hội cải thiện như thế nào?
Nếu tăng số worker trong môi trường tự host khiến số kết nối database vượt ngưỡng, bạn sẽ đánh giá connection pooling và giới hạn concurrency trên từng instance ra sao?
Trong ứng dụng chạy ở nhiều vùng địa lý, bạn sẽ xác định độ trễ giữa người dùng, server render và database để quyết định nơi đặt runtime phù hợp như thế nào?
Khi phát hành phiên bản mới nhưng người dùng còn giữ client bundle cũ, bạn sẽ thiết kế tương thích giữa endpoint, Server Action và dữ liệu đang cache trong giai đoạn rollout ra sao?
Nếu ứng dụng có background task lâu hơn thời gian request cho phép, bạn sẽ lựa chọn hàng đợi bền vững thay vì giữ tác vụ trong request handler như thế nào?
Khi một process Next.js bị tắt do deploy, bạn sẽ xác định hành vi dừng nhận request, hoàn tất công việc đang chạy và đóng connection như thế nào?
Nếu health check chỉ trả 200 từ một trang tĩnh dù database đã mất kết nối, bạn sẽ phân biệt liveness và readiness theo phụ thuộc thực tế ra sao?
Khi hệ thống báo lỗi 502 tại proxy nhưng application log không có request, bạn sẽ lần theo kết nối upstream, port lắng nghe và trạng thái tiến trình như thế nào?
Đối với một trang bị chậm trong production, bạn sẽ kết hợp trace server, log Route Handler, chi phí fetch và chỉ số browser để khoanh vùng nguồn trễ ra sao?
Nếu một ứng dụng chỉ mắc lỗi khi bật tối ưu build production, bạn sẽ so sánh hành vi caching, chunking và server/client boundaries với chế độ development như thế nào?
Khi ứng dụng cần quản lý secrets ở nhiều môi trường, bạn sẽ phân định những giá trị chỉ có trên server với biến public được biên dịch vào client bundle ra sao?
Nếu người dùng mở ứng dụng qua CDN và bị giữ HTML của phiên bản trước, bạn sẽ thiết kế cache policy của HTML, assets có hash và cơ chế đổi bản phát hành như thế nào?
Khi tệp ảnh và font được tối ưu tại runtime, bạn sẽ theo dõi tài nguyên, cache và giới hạn dịch vụ lưu ảnh để tránh tăng thời gian phản hồi ở lưu lượng cao ra sao?
Trước khi phát hành một thay đổi App Router lớn, bạn sẽ xây checklist gồm kiểm thử route, quyền, cache revalidation, metadata, hiệu năng và rollback deployment như thế nào?
