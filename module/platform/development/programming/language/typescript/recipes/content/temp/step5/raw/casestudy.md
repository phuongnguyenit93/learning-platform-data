Một ứng dụng quản lý đơn hàng nhận danh sách gồm id dạng chuỗi, total dạng số và status thuộc ba giá trị cố định; bạn thiết kế mẫu lọc đơn đã thanh toán rồi tính tổng sao cho kiểu status được giữ và kiểm thử dữ liệu rỗng như thế nào?
Một bảng nhân sự cho phép sắp xếp theo tên, tuổi hoặc ngày vào làm nhưng không được thay đổi mảng đầu vào; bạn xây hàm sắp xếp có khóa được suy ra từ kiểu bản ghi và kiểm tra thứ tự khi có giá trị trùng như thế nào?
Dữ liệu sự kiện từ API có thể chứa null và undefined xen lẫn giá trị 0, false, chuỗi rỗng; bạn viết mẫu lọc giá trị thiếu mà kiểu kết quả được thu hẹp chính xác và có test bảo toàn các giá trị falsy hợp lệ như thế nào?
Một hệ thống nhập 500 sản phẩm có mã SKU trùng và thời điểm cập nhật khác nhau; bạn xây hàm khử trùng theo SKU chỉ giữ bản mới nhất, không mutate nguồn và xác minh cả trường hợp trùng timestamp như thế nào?
Một dashboard cần nhóm giao dịch theo currency từ mảng đối tượng có amount và currency hợp lệ; bạn tổ chức phép nhóm giữ được kiểu key và kiểm tra tổng số giao dịch trước sau biến đổi ra sao?
Bộ lọc đặt phòng nhận tập tham số optional gồm minPrice, maxPrice, city và petFriendly; bạn thiết kế hàm áp dụng chỉ những điều kiện được khai báo mà không loại sai giá trị 0 hoặc false như thế nào?
Một chức năng xuất CSV lấy dữ liệu người dùng có dấu phẩy, xuống dòng và dấu ngoặc kép trong tên; bạn thiết kế mẫu chuyển đổi đúng kiểu đầu vào, escape chuẩn và kiểm thử round-trip như thế nào?
Một báo cáo bán hàng cần nối danh sách sản phẩm với bảng tồn kho theo productId trong khi một số mã không có tồn kho; bạn thiết kế biến đổi kiểu kết quả phản ánh missing stock và kiểm thử cardinality như thế nào?
Một batch dữ liệu đơn hàng chứa giá trị total dưới dạng chuỗi thập phân và chuỗi sai định dạng; bạn xây quy trình parse có kiểu phân biệt thành công với lỗi và kiểm chứng không làm tròn sai tiền như thế nào?
Một component nhận danh sách người dùng có profile lồng nhau và cần tạo snapshot chỉ sửa displayName; bạn thiết kế phép biến đổi không làm thay đổi object gốc và kiểm tra reference ở các tầng lồng như thế nào?
Một dịch vụ hợp nhất mảng bản ghi theo id từ cache và API, ưu tiên bản có version lớn hơn; bạn định nghĩa kiểu tổng quát cho id và version, quy tắc hòa và test thứ tự đầu ra như thế nào?
Một công cụ phân trang client nhận mảng 103 kết quả với pageSize bằng 20 và yêu cầu page bắt đầu từ 1; bạn thiết kế tiện ích cắt trang có kiểu đầu ra giữ T và test trang cuối, page 0 cùng size 0 ra sao?
Một biểu đồ cần biến chuỗi thời gian thưa thành các ngày liên tiếp kèm giá trị thiếu, trong khi timestamp có múi giờ; bạn xác định kiểu giá trị missing, quy tắc ngày và kiểm thử qua ranh giới tháng như thế nào?
Một API trả dữ liệu danh mục dạng cây với parentId có thể null, ứng dụng cần dựng cây để hiển thị; bạn thiết kế kiểu node, phát hiện chu kỳ và cha không tồn tại, rồi kiểm thử dữ liệu lỗi như thế nào?
Một thư viện cần lấy các key duy nhất từ danh sách bản ghi mà thuộc tính key có thể là string hoặc number; bạn xây hàm generic giữ đúng kiểu phần tử và xác minh input rỗng hoặc key thiếu như thế nào?
Một form cấu hình gửi giá trị boolean, number và string nhưng backend muốn tất cả thành cặp tên-giá trị; bạn tổ chức chuyển đổi không mất phân biệt 0, false và chuỗi rỗng, cùng test cho ký tự Unicode như thế nào?
Một công cụ import muốn chuẩn hóa email, cắt khoảng trắng và loại trùng không phân biệt hoa thường mà vẫn lưu bản gốc để đối chiếu; bạn thiết kế output type và phép kiểm tra một email không hợp lệ ra sao?
Một trang thương mại cần tính số lượng sản phẩm theo category nhưng mỗi sản phẩm thuộc nhiều category; bạn tạo hàm tổng quát tránh đếm trùng trong cùng category và kiểm chứng tổng đếm như thế nào?
Một form chỉnh sửa hồ sơ chỉ gửi các field thay đổi của User, nhưng không được cập nhật id hoặc createdAt; bạn thiết kế kiểu payload từ Pick, Omit và Partial để compiler chặn field cấm như thế nào?
Một endpoint cập nhật đơn hàng yêu cầu orderId bắt buộc, còn note và deliveryDate tùy chọn; bạn tạo kiểu kết hợp Required với Partial có ví dụ hợp lệ và trường hợp compiler từ chối như thế nào?
Một bảng hiển thị lựa chọn sắp xếp chỉ được nhận các key có giá trị number của Product; bạn thiết kế utility type lọc key theo value type và minh họa kiểu được suy ra như thế nào?
Một lớp cấu hình ứng dụng cần bản chỉ đọc sâu cho flags và nested endpoints; bạn xây type DeepReadonly và phân biệt lỗi compile với việc object vẫn có thể bị mutate tại runtime như thế nào?
Một thư viện có object cấu hình với khóa môi trường dev, staging và prod; bạn dùng Record trên union key để buộc đủ môi trường và test việc thừa một khóa lạ ra sao?
Một hàm nhận union của ba DTO từ API nhưng chỉ cho phép thuộc tính chia sẻ giữa chúng; bạn phân tích keyof trên union và xây kiểu key hợp lệ để tránh đọc field không có như thế nào?
Một SDK muốn biến các phương thức bất đồng bộ của service thành bảng tên phương thức và kiểu giá trị sau await; bạn xây mapped type và Awaited kết hợp ReturnType, rồi kiểm tra inference như thế nào?
Một hệ thống biểu mẫu cần loại tất cả thuộc tính function từ một model trước khi serialize; bạn dùng mapped type và conditional type để tính các key dữ liệu, rồi viết trường hợp compile-fail ra sao?
Một REST client cần phân biệt object có field optional thật sự với field bắt buộc nhưng chấp nhận undefined; bạn thiết kế type utility phát hiện optional key và kiểm tra compiler chấp nhận/từ chối như thế nào?
Một component có config được định nghĩa bằng object literal nhưng không muốn các string literal bị widen thành string; bạn dùng satisfies hoặc const assertion như thế nào để vừa kiểm tra shape vừa giữ suy luận chính xác?
Một thư viện trạng thái muốn tạo các action creator từ bản đồ payload, có action không payload và action có payload; bạn thiết kế mapped/conditional types để signature tương ứng và kiểm chứng compile-time như thế nào?
Một model Order có status theo union literal nhưng API trả về string bất kỳ; bạn xác định giới hạn của assertion và thiết kế bước kiểm chứng runtime trước khi gán vào kiểu Order như thế nào?
Một hàm chỉ được phép nhận keys thuộc string của một object có cả Symbol keys; bạn thiết kế generic constraint dựa trên Extract và keyof để loại các key khác như thế nào?
Một SDK muốn tạo loại Result có hai biến thể success và error, đồng thời lấy kiểu dữ liệu từ Promise trả về; bạn kết hợp discriminated union và Awaited để giữ được type inference như thế nào?
Một chương trình cần chuyển các field date string của DTO sang Date trong domain model nhưng giữ nguyên những field còn lại; bạn thiết kế mapped type đi kèm runtime mapper và kiểm chứng sự khác biệt compile/runtime như thế nào?
Một API có các tên event cố định và kiểu payload tương ứng; bạn dùng Record và keyof để bảo đảm tên sự kiện sai bị compiler từ chối khi đăng ký handler như thế nào?
Một cấu hình đa ngôn ngữ yêu cầu đủ khóa cho vi và en, không cho phép locale lạ; bạn dùng satisfies với Record và kiểm thử các object thiếu/thừa key như thế nào?
Một helper lấy trường lồng sâu trong User trả về kiểu khác nhau theo path; bạn cân nhắc generic path, indexed access types và giới hạn độ phức tạp của type checker như thế nào?
Một tiện ích selectKey nhận mảng đối tượng và key của từng phần tử, cần trả mảng đúng kiểu giá trị của key; bạn thiết kế generic signature và tình huống key không tồn tại phải bị từ chối như thế nào?
Một hàm zip ghép hai mảng độ dài khác nhau thành tuple theo vị trí, và dừng tại mảng ngắn hơn; bạn xác định generic return type cùng test khi hai mảng không cùng kích thước như thế nào?
Một hàm pipe nhận hai phép biến đổi đầu ra/đầu vào nối tiếp, cần suy ra kiểu trung gian; bạn tổ chức overload hoặc generics để compiler từ chối cặp hàm không tương thích như thế nào?
Một công cụ cache.getOrCompute nhận key và factory bất đồng bộ, phải trả Promise đúng kiểu factory; bạn thiết kế generic API tránh ép kiểu tùy tiện và kiểm thử factory thất bại ra sao?
Một constructor helper nhận tên class và các tham số khởi tạo, cần giữ kiểu instance trả về; bạn sử dụng ConstructorParameters và InstanceType để từ chối args sai như thế nào?
Một wrapper debounce được áp dụng cho callback có hai tham số và kiểu this riêng; bạn thiết kế helper giữ Parameters, ThisParameterType và cách hủy timer mà không làm mất typing như thế nào?
Một object repository có getById trả Promise<User | undefined> và list trả Promise<User[]>; bạn xây adapter generic bảo toàn từng kiểu trả về mà không biến mọi kết quả thành unknown như thế nào?
Một hàm groupBy nhận callback tạo khóa dạng literal union, muốn result là Record của các nhóm có thể vắng mặt; bạn làm rõ khác biệt Partial<Record> và Record, rồi kiểm tra nhóm rỗng ra sao?
Một component table nhận columns chứa field của T cùng formatter nhận đúng kiểu T[K]; bạn định nghĩa generic columns tránh formatter số được gán vào field string như thế nào?
Một utility lấy phần tử đầu tiên từ readonly tuple và từ mảng thường, yêu cầu giữ literal type khi có thể; bạn thiết kế overload hoặc conditional inference và viết ví dụ compile-time ra sao?
Một hàm pick nhận object và tuple key as const, cần output chỉ có keys được chọn; bạn dùng K extends keyof T cùng Pick<T, K> để kiểm chứng các key hợp lệ như thế nào?
Một helper mapValues áp dụng callback khác nhau cho giá trị number và string trong object, bạn tổ chức generic type thế nào để đầu ra không bị suy rộng thành any như thế nào?
Một thư viện pagination cho mọi entity cần Page<T> gồm items, cursor và total optional; bạn tạo generic model và kiểm tra khi một Page<User> bị đưa vào vị trí Page<Order> như thế nào?
Một mock builder cho unit test tạo dữ liệu mặc định T rồi cho phép override Partial<T>; bạn xử lý object lồng nhau và giải thích vì sao shallow merge cần test riêng như thế nào?
Một tiện ích assertNever dùng trong switch trên discriminated union, bạn tổ chức function nhận never để compiler phát hiện variant mới chưa xử lý như thế nào?
Một API registerPlugin nhận object có name literal, input schema và output schema; bạn thiết kế generic constraint để suy ra kiểu plugin mà không làm mất string literals như thế nào?
Một endpoint trả object có type được khai báo là unknown từ JSON.parse; bạn thiết kế type guard kiểm tra field id, name và role trước khi dùng, cùng negative test cho null như thế nào?
Một payload notification có biến thể email, sms và push, mỗi loại yêu cầu field riêng; bạn xây discriminated union và xác minh compiler không cho đọc deviceToken trên biến thể email như thế nào?
Một API trả status là active, paused hoặc deleted và một status lạ khi nâng phiên bản; bạn thiết kế validator runtime và fallback có kiểm soát thay vì ép type assertion như thế nào?
Một biểu mẫu đăng ký có trường age từ input HTML luôn là string, nhưng domain model yêu cầu number nguyên từ 18 trở lên; bạn thiết kế parser trả Result và kiểm thử NaN, chuỗi rỗng như thế nào?
Một utility parseDate nhận dữ liệu không tin cậy có thể null, string ISO, hoặc number timestamp; bạn định nghĩa kiểu đầu ra thể hiện lỗi và test múi giờ cùng Invalid Date như thế nào?
Một hệ thống nhận tuple [kind, value] với kind quyết định kiểu value; bạn thiết kế union của tuple để compiler phân biệt payload và kiểm chứng branch narrowing như thế nào?
Một component cần gọi callback chỉ khi một property tồn tại và có kiểu function; bạn dùng guard với typeof cùng optional chaining và phân tích input lạ ở runtime như thế nào?
Một API có error union gồm validation, unauthorized và rateLimit, mỗi loại có metadata riêng; bạn xây switch exhaustiveness và test thông báo khi xuất hiện loại lỗi mới như thế nào?
Một thư viện cần kiểm chứng chuỗi trong tập role literal nhưng tập nguồn có thể thay đổi; bạn thiết kế nguồn sự thật nhất quán giữa runtime set và type union để tránh lệch như thế nào?
Một response API có trường items đôi khi là array và đôi khi null, bạn tạo decoder chuyển về dạng chuẩn nhưng không che giấu lỗi schema nghiêm trọng như thế nào?
Một ứng dụng nhận dữ liệu địa chỉ có postalCode đôi khi là number hoặc string; bạn chuẩn hóa về chuỗi mà vẫn phân biệt giá trị thiếu với số 0 như thế nào?
Một hệ thống nhận object có field nested optional profile.avatar, bạn dùng optional chaining để hiển thị nhưng cần báo lỗi nếu profile bắt buộc khi đăng ký; bạn tách validation với UI fallback ra sao?
Một bộ lọc search nhận query là string hoặc string[] từ URL; bạn thu hẹp và chuẩn hóa về string[] mà không chấp nhận object lạ như thế nào?
Một serializer cần lưu BigInt trong object nhưng JSON.stringify mặc định không hỗ trợ trực tiếp; bạn thiết kế encoding có tag và kiểm thử decode không mất giá trị như thế nào?
Một helper tính discount nhận number và currency, có thể bị gọi với NaN, Infinity hoặc số âm từ API; bạn chọn ràng buộc runtime và kiểu kết quả để kiểm chứng lỗi đầu vào như thế nào?
Một parser đọc JSON Schema từ nguồn bên ngoài, bạn phân biệt kiểm tra schema tại runtime với loại TypeScript chỉ có ý nghĩa compile-time để tránh tin sai vào DTO như thế nào?
Một màn hình tìm kiếm gửi request mỗi lần người dùng nhập và response cũ có thể về sau response mới; bạn thiết kế mẫu latest-request-wins kết hợp AbortController và test thứ tự hoàn tất ra sao?
Một công cụ tải 500 URL nhưng backend giới hạn năm request đồng thời; bạn thiết kế concurrency pool giữ thứ tự kết quả, phát hiện lỗi và đo số request đồng thời tối đa như thế nào?
Một workflow cần chạy ba tác vụ độc lập rồi tổng hợp dữ liệu, nhưng nếu một task thất bại vẫn cần giữ kết quả của hai task còn lại; bạn chọn mô hình settle và kiểu kết quả ra sao?
Một helper withTimeout bọc Promise<T> nhưng công việc nền có thể còn chạy sau timeout; bạn thiết kế API phân biệt timeout với cancellation và kiểm tra tài nguyên còn sống như thế nào?
Một hàm retry<T> chạy callback async khi gặp network error, giới hạn số lần, backoff và jitter; bạn xác định loại lỗi có thể retry và test bằng đồng hồ giả như thế nào?
Một hệ thống gửi email có hành động tạo side effect, nếu Promise reject sau khi server đã nhận request, bạn thiết kế retry an toàn dựa trên idempotency key như thế nào?
Một công cụ xử lý batch chọn chế độ fail-fast hoặc thu thập toàn bộ lỗi theo yêu cầu người gọi; bạn xây kiểu kết quả cho từng chế độ và test không bỏ Promise rejection như thế nào?
Một pipeline bất đồng bộ tải, parse rồi lưu 10.000 bản ghi, trong khi tốc độ lưu chậm hơn tốc độ tải; bạn xây bounded queue để tránh tăng RAM không giới hạn như thế nào?
Một ứng dụng có hai nguồn data cache và network, cần hiển thị bản cache trước rồi cập nhật bằng network nếu mới hơn; bạn thiết kế async iterator hoặc callback và test trình tự trạng thái như thế nào?
Một wrapper async memoize dùng cache chung cho các request cùng key, nhưng cần xóa Promise đã reject để cho phép retry sau; bạn thiết kế key và quy tắc eviction như thế nào?
Một tiện ích sleep nhận AbortSignal để hủy khi người dùng rời trang, bạn thiết kế cleanup timer, trạng thái reject và test tín hiệu abort trước lúc gọi như thế nào?
Một thao tác upload tệp lớn hỗ trợ pause và resume, mỗi chunk có thể thất bại; bạn định nghĩa state machine và kiểu progress event, cùng test retry không gửi trùng như thế nào?
Một function mapAsync cần chạy tuần tự hoặc song song có giới hạn theo tùy chọn, mà kết quả phải giữ đúng thứ tự index; bạn thiết kế generic API và test task hoàn tất lộn xộn ra sao?
Một màn hình thống kê phải cập nhật từ hai endpoint, nhưng chỉ được hiển thị khi cả hai phù hợp cùng snapshotId; bạn thiết kế điều phối async để ngăn phối trộn dữ liệu khác thời điểm như thế nào?
Một ứng dụng desktop-web cần tự động làm mới access token khi nhiều request cùng gặp 401; bạn xây cơ chế single-flight refresh và kiểm tra không lặp request vô hạn ra sao?
Một tác vụ polling kiểm tra trạng thái xử lý đơn hàng mỗi vài giây, cần dừng khi completed, failed, timeout hoặc component unmount; bạn thiết kế control flow và kiểm thử số lần gọi như thế nào?
Một helper raceCandidates thử nhiều mirror server được phép, chọn response hợp lệ đầu tiên và hủy phần còn lại; bạn xây cơ chế xác minh payload và cleanup AbortController ra sao?
Một job chạy trong Node.js cần xử lý queue với shutdown có tín hiệu SIGTERM, bạn tổ chức ngừng nhận việc, hoàn tất công việc đang chạy và lưu checkpoint bằng Promise như thế nào?
Một form tạo tài khoản có email, password và confirmPassword, nhưng DTO gửi lên server không được chứa confirmPassword; bạn thiết kế type cho form values và submit payload, cùng compile-fail test ra sao?
Một form sản phẩm có giá input dạng string, checkbox enabled và category select có giá trị ngoài enum; bạn xây parser/validator trả lỗi từng field mà không dùng type assertion mù như thế nào?
Một form hồ sơ có field optional website, nhưng khi người dùng nhập chuỗi rỗng phải chuyển thành undefined trước khi gửi; bạn thiết kế rule và kiểm tra khả năng giữ các giá trị khác như thế nào?
Một biểu mẫu nhiều bước lưu dữ liệu tạm của step1 và step2, nhưng chỉ submit khi mọi field bắt buộc đủ; bạn định nghĩa Partial ở giai đoạn nháp và validated type ở lúc gửi như thế nào?
Một input số cho phép giá trị 0, còn thông báo mặc định chỉ xuất hiện khi null hoặc undefined; bạn thiết kế xử lý nullish thay vì truthy và test với 0, false như thế nào?
Một form điều chỉnh khoảng ngày có startDate và endDate, cần kiểm tra start không sau end nhưng không được tự ép chuỗi ngày mơ hồ; bạn thiết kế validation liên trường và test múi giờ ra sao?
Một giao diện có động tác thêm/xóa nhiều dòng sản phẩm, mỗi dòng có clientId tạm và serverId optional; bạn quản lý kiểu identity, lỗi theo dòng và tránh mất dữ liệu khi reorder như thế nào?
Một form báo cáo lỗi cho phép đính kèm File nhưng JSON API chỉ nhận metadata, còn upload dùng multipart riêng; bạn tách DTO type và luồng xử lý với kiểm thử file không chọn như thế nào?
Một form có field phụ thuộc nhau: nếu giao hàng tận nơi thì địa chỉ bắt buộc, nếu nhận tại cửa hàng thì storeId bắt buộc; bạn xây discriminated union và kiểm chứng compiler từ chối tổ hợp sai ra sao?
Một giao diện sửa danh sách người nhận có thể thay đổi nhiều input đồng thời, cần debounce autosave và báo lỗi theo field; bạn thiết kế typed update handler cùng flush/cancel khi rời trang như thế nào?
Một form được hydrate từ draft trên localStorage có thể lưu phiên bản schema cũ; bạn tạo migration runtime và typed form state đảm bảo không dùng trực tiếp JSON.parse dưới dạng form model như thế nào?
Một form tìm kiếm đa điều kiện cần đồng bộ state với URLSearchParams, đảm bảo mở lại URL vẫn khôi phục được kiểu number, boolean và array; bạn viết mẫu encode/decode và test round-trip như thế nào?
Một nút submit bị nhấn hai lần trong lúc request đang chạy, bạn điều phối trạng thái submitting để tránh gửi trùng và ghi lại idempotency key nếu cần như thế nào?
Một form có lỗi validation từ frontend và từ server theo tên field, nhưng server có thể trả field lạ; bạn thiết kế type an toàn cho mapping lỗi và hiển thị lỗi tổng quát như thế nào?
Một component form reusable nhận schema của T và callback submit yêu cầu T đã validate; bạn thiết kế generic props và test compiler từ chối callback nhận sai model như thế nào?
Một field nhập tên người dùng cần kiểm tra uniqueness qua API, response có thể đến không đúng thứ tự; bạn xây async validation với AbortSignal và kiểm chứng chỉ hiển thị lỗi của giá trị mới nhất như thế nào?
Một ứng dụng có ba endpoint GET users, GET orders và POST orders, mỗi route có kiểu params, body và response khác nhau; bạn thiết kế typed API client để compiler từ chối body ở GET như thế nào?
Một HTTP client nhận JSON với content type sai hoặc body rỗng 204, bạn thiết kế generic decode có kiểm tra runtime và test không gọi parse JSON khi không có body như thế nào?
Một wrapper fetch chỉ reject khi lỗi mạng còn HTTP 404 trả Response; bạn thiết kế response handling phân biệt network, status và schema errors bằng Result union như thế nào?
Một API phân trang cursor trả items và nextCursor nullable, cần lấy toàn bộ trang mà không vòng lặp vô hạn; bạn thiết kế generic paginator và test cursor trùng lặp như thế nào?
Một bộ lọc sản phẩm gồm keyword có ký tự & và khoảng trắng, minPrice bằng 0 và categories dạng array; bạn xây hàm query với URLSearchParams và kiểm tra encode/decode như thế nào?
Một ứng dụng gọi cùng endpoint nhiều lần với ETag, cần gửi If-None-Match và tận dụng response 304; bạn thiết kế cache typed theo URL và cơ chế giữ bản hợp lệ cũ như thế nào?
Một API trả validation error có mảng issue và rate limit error có retryAfter, bạn chuẩn hóa lỗi bằng discriminated union để UI chỉ đọc field hợp lệ theo từng loại ra sao?
Một client cần thêm Authorization token nhưng không ghi token vào log khi retry, bạn thiết kế request middleware và test redaction trên lỗi HTTP như thế nào?
Một endpoint upload sử dụng FormData và không được đặt multipart boundary thủ công; bạn thiết kế hàm gửi file có typed metadata và test trường hợp tệp rỗng như thế nào?
Một API backend mới thêm thuộc tính không có trong kiểu DTO hiện tại, bạn quyết định quy tắc chấp nhận field dư, validate field bắt buộc và quản lý schema evolution như thế nào?
Một hệ thống có API trả date theo ISO UTC, còn UI hiển thị theo timezone người dùng; bạn thiết kế tầng chuyển DTO sang model Date và kiểm chứng serializing lại không lệch thời điểm như thế nào?
Một API client hỗ trợ endpoint khác base URL theo môi trường dev, staging, production; bạn thiết kế config có kiểu literal và kiểm tra không gửi request đến domain không được cho phép như thế nào?
Một SDK dùng generic request<T> nhưng dữ liệu HTTP thực tế không tin cậy, bạn thêm decoder runtime vào signature để đảm bảo kiểu T không chỉ do caller tự khẳng định như thế nào?
Một endpoint có thể trả 202 Accepted kèm URL theo dõi, bạn thiết kế hàm polling có trạng thái cancel, timeout và typed result cho completed/failed như thế nào?
Một thư viện API client muốn giữ tên method trong mapping operationId và tự suy ra params/response, bạn tổ chức mapped types và kiểm chứng compiler từ chối method không tồn tại ra sao?
Một service gọi endpoint có retry cho 429 và 503 nhưng không retry lỗi 400, bạn thiết kế retry policy có giới hạn và kiểm thử Retry-After bằng fake server như thế nào?
Một API client nhận access token có thể hết hạn trong 20 request đồng thời, bạn xây refresh lock để chỉ làm mới một lần và phát lại request hợp lệ như thế nào?
Một endpoint truyền dữ liệu nhạy cảm qua query string và bị ghi vào analytics, bạn thay đổi API client để dùng body phù hợp, đồng thời kiểm tra log và trace tránh lộ dữ liệu ra sao?
Một hệ thống thông báo có event userCreated, orderPaid và paymentFailed, mỗi event có payload khác nhau; bạn xây typed event emitter để compiler từ chối handler sai payload như thế nào?
Một component đăng ký click và keydown khi mount rồi bị tháo khỏi DOM, bạn xây tiện ích đăng ký có unsubscribe và kiểm thử listener không còn hoạt động sau cleanup như thế nào?
Một ứng dụng cần gửi typed CustomEvent chứa detail của CartItem, bạn thiết kế helper dispatch/subscribe và validate runtime khi event đến từ mã ngoài TypeScript như thế nào?
Một event bus có nhiều subscriber và một handler ném exception, bạn xác định chính sách tiếp tục gọi handler còn lại và cách thu thập lỗi không làm hỏng trạng thái ra sao?
Một utility onOnce phải gọi listener tối đa một lần kể cả khi sự kiện phát đồng bộ lồng nhau, bạn thiết kế thời điểm gỡ listener và kiểm thử reentrancy như thế nào?
Một ứng dụng muốn quản lý sự kiện từ WebSocket gồm connected, data và disconnected, bạn xây discriminated union và test khi server gửi event type không biết như thế nào?
Một component phát sự kiện formChanged với fieldName và value phụ thuộc field type, bạn thiết kế generic callback tương quan key/value và compile-fail example cho giá trị sai như thế nào?
Một hệ thống cần throttle sự kiện scroll nhưng flush giá trị cuối khi ngừng cuộn, bạn thiết kế lifecycle timer và kiểm thử số lần gọi với đồng hồ giả như thế nào?
Một ứng dụng phát telemetry event từ nhiều module nhưng không cho phép event chứa password hoặc token, bạn xây typed payload allowlist và test runtime redaction như thế nào?
Một helper Observable đơn giản hỗ trợ subscribe/unsubscribe, complete và error, bạn xác định hợp đồng không gửi next sau complete và test subscriber đăng ký muộn như thế nào?
Một giao diện có nút được thêm động vào container sau render, bạn thiết kế event delegation type-safe từ EventTarget đến HTMLElement và test click lên phần tử con như thế nào?
Một tiện ích đồng bộ giữa hai tab qua BroadcastChannel cần phân biệt sự kiện cartUpdated và authExpired, bạn định nghĩa message schema, dedup id và kiểm chứng nguồn message như thế nào?
Một hệ thống có nhiều loại action từ reducer và muốn log mọi action kèm timestamp nhưng không làm biến mất type narrowing, bạn thiết kế wrapper middleware và test payload từng loại như thế nào?
Một module nhận dữ liệu từ third-party event emitter không có type definitions, bạn xây adapter kiểm chứng unknown payload trước khi đưa vào event bus có type rõ ràng như thế nào?
Một event stream có thể gửi hàng nghìn tiến độ upload mỗi giây, bạn dùng batching hoặc sample để giới hạn render và vẫn giữ giá trị progress cuối như thế nào?
Một app cần ngăn handler lỗi hoặc chậm khiến UI không phản hồi khi dispatch event, bạn lựa chọn sync/async dispatch và tài liệu hóa thứ tự xử lý, exception semantics như thế nào?
Một giỏ hàng có actions addItem, removeItem và updateQuantity, bạn xây reducer bằng discriminated union để compiler báo lỗi khi thiếu variant hoặc sai payload như thế nào?
Một store chứa danh sách user và selectedUserId, cần cập nhật user bất biến nhưng giữ reference của bản ghi không đổi; bạn xây recipe và test selectors không render lại thừa như thế nào?
Một ứng dụng có state loading, success, empty và error, bạn thiết kế state union sao cho success luôn có data và error luôn có message, rồi kiểm thử UI theo từng trạng thái như thế nào?
Một thao tác optimistic update đổi số lượng sản phẩm trước khi server trả lời, nhưng khi lỗi phải rollback đúng phiên bản không ghi đè thao tác mới hơn; bạn thiết kế state transition và test race như thế nào?
Một bảng có bộ lọc được đồng bộ trong URL và cache, nhưng khi người dùng bấm Back state phải khôi phục; bạn xác định nguồn sự thật, typed parser và kiểm thử lịch sử điều hướng như thế nào?
Một store hỗ trợ subscribe(selector, listener) với selector trả giá trị kiểu khác nhau; bạn định nghĩa generic signature và equality comparator để chỉ báo khi slice thực sự thay đổi như thế nào?
Một ứng dụng có state lồng sâu gồm project.tasks[id].status, bạn thiết kế cập nhật bất biến cho một task mà không mutate state cũ, rồi test reference equality trên các nhánh như thế nào?
Một tab chỉnh sửa form có local draft và remote snapshot, khi server cập nhật thì không được ghi đè field đang sửa; bạn thiết kế cơ chế merge có dirtyFields và test conflict như thế nào?
Một state manager cho wizard lưu mỗi bước một union hợp lệ, chỉ cho phép chuyển sang bước checkout khi address và payment đủ dữ liệu; bạn biểu diễn transition có type guard và test illegal transition ra sao?
Một ứng dụng có danh sách thông báo dài, selectors cần tính countUnread nhưng không nên tính lại khi theme thay đổi; bạn xây memoization recipe và kiểm chứng recomputation như thế nào?
Một module state tồn tại trên localStorage với schema version 1 nhưng app chạy version 3, bạn viết bước migrate và validate trước hydrate, rồi test JSON lỗi hoặc field thiếu như thế nào?
Một hệ thống xử lý request có status idle, pending, fulfilled và rejected, người dùng có thể gửi request mới khi request trước chưa xong; bạn dùng requestId để tránh response cũ ghi đè state mới như thế nào?
Một store cần hỗ trợ undo/redo cho 20 thao tác gần nhất, bạn thiết kế history có giới hạn, giữ object bất biến và test redo bị xóa sau thao tác mới như thế nào?
Một màn hình danh sách có derived state từ sort, filter và pagination, bạn quyết định đâu là dữ liệu gốc, đâu là tính toán suy ra để tránh state không đồng bộ như thế nào?
Một ứng dụng cần reset state khi đăng xuất, nhưng một số settings không nhạy cảm phải giữ lại; bạn xây type-safe reset action và test dữ liệu user cũ không còn sau login lại ra sao?
Một thư viện muốn log transition mà không lộ nội dung PII trong state, bạn thiết kế snapshot logging giới hạn field và test không đưa email, token vào log như thế nào?
Một client hỗ trợ SSR và hydration, state chứa Date, Map và undefined không serialize nguyên vẹn qua JSON; bạn thiết kế codec state và test hydration tương đương trên client như thế nào?
Một ứng dụng dùng queue pending commands khi offline và cần replay khi online, bạn xây typed action log với idempotency key và kiểm thử replay không nhân đôi side effect như thế nào?
Một công cụ lưu preferences dạng object trong localStorage phải xử lý JSON hỏng và dữ liệu từ phiên bản cũ; bạn thiết kế parse/validate/migrate có typed fallback và test quota errors như thế nào?
Một ứng dụng lưu lịch sử tìm kiếm vào IndexedDB và muốn truy vấn theo timestamp, bạn định nghĩa type dữ liệu, index và migration khi thêm field mới rồi kiểm thử transaction lỗi như thế nào?
Một tiện ích đọc file CSV trong trình duyệt nhận File có encoding có thể khác UTF-8, bạn thiết kế parser báo lỗi dòng và trả TypedResult, cùng kiểm thử chunk có ký tự đa byte như thế nào?
Một chức năng tải JSON đã chuyển đổi cần tạo Blob và object URL, người dùng nhấn tải nhiều lần; bạn thiết kế cleanup và kiểm tra không để rò URL hoặc lưu dữ liệu sai MIME như thế nào?
Một service worker cache phản hồi HTTP nhưng ứng dụng muốn giữ kiểu DTO tin cậy; bạn thiết kế tầng parse/validate sau khi lấy từ cache và test response hết hạn như thế nào?
Một component nhập tệp ảnh chấp nhận png/jpeg và giới hạn kích thước, nhưng file extension và MIME do client cung cấp có thể sai; bạn xác định kiểm tra phía client và server rồi phản ánh lỗi qua kiểu kết quả ra sao?
Một module gửi thông điệp qua postMessage giữa iframe và trang cha, bạn định nghĩa typed protocol, kiểm tra origin và validate message runtime trước khi cập nhật store như thế nào?
Một ứng dụng dùng Web Workers để chạy biến đổi mảng lớn, bạn thiết kế message request/response có id và discriminant, đồng thời xử lý transferables và cancellation như thế nào?
Một PWA mất kết nối giữa chừng khi lưu form nháp, bạn thiết kế typed offline queue và chính sách xử lý conflict với dữ liệu server sau khi online như thế nào?
Một ứng dụng cho phép export dữ liệu từ bảng bằng CSV và JSON, bạn thiết kế reusable serializer có kiểu định dạng, quy tắc escape và test số lượng bản ghi không đổi như thế nào?
Một tính năng drag-and-drop nhận nhiều File cùng tên, cần phân biệt file theo nội dung hoặc metadata mà không dựa chỉ vào name; bạn xây typed file queue và test duplicate handling như thế nào?
Một màn hình chia sẻ cài đặt giữa hai tab qua storage event có thể nhận JSON không đúng schema, bạn thiết kế typed notification và tránh vòng cập nhật qua lại như thế nào?
Một biểu mẫu đa bước dùng sessionStorage để lưu tạm nhưng không muốn lưu password, bạn tổ chức whitelist field và test dữ liệu bị xóa khi tab kết thúc như thế nào?
Một trang có danh sách rất lớn cần virtualize để giảm DOM, bạn xây typed item renderer và bảo toàn key identity khi reorder, rồi kiểm thử selection state như thế nào?
Một ứng dụng chạy server-side rendering nhưng helper thao tác window hoặc localStorage được import vào server, bạn tách môi trường runtime và test module không truy cập DOM khi SSR như thế nào?
Một ứng dụng cần tạo tên tệp tải về từ tiêu đề người dùng, bạn sanitize ký tự nguy hiểm và hạn chế độ dài mà vẫn giữ Unicode, rồi kiểm thử tên trống hoặc trùng như thế nào?
Một nhóm phát hành thư viện TypeScript hỗ trợ cả Node.js và browser, bạn thiết kế package exports và type declarations để bundler chọn đúng entry và kiểm thử import ESM/CJS như thế nào?
Một reusable helper chỉ hoạt động khi strictNullChecks bật, nhưng dự án tiêu thụ tắt strict mode; bạn xác định compiler config được hỗ trợ và thử trường hợp nullable qua type tests như thế nào?
Một utility type phức tạp suy ra đúng trên editor nhưng typecheck chậm đáng kể, bạn tổ chức benchmark compile-time và rút gọn conditional recursion mà vẫn giữ API như thế nào?
Một thư viện có ví dụ cần được compiler từ chối khi truyền string cho tham số number; bạn viết negative type tests có chú thích mong đợi mà không tắt lỗi bằng any như thế nào?
Một recipe có kết quả đúng khi typecheck nhưng sai lúc chạy với JSON từ API, bạn thiết kế test chia tách compile-time inference và runtime validation bằng fixture như thế nào?
Một hàm biến đổi object trông pure nhưng mutate nested arrays của input; bạn tạo test với object freeze/snapshot và xác minh không có thay đổi ngoài ý muốn như thế nào?
Một helper retry phải không đợi thời gian thực khi chạy CI, bạn dùng fake timers, fake transport và kiểm tra lịch retry, số lần gọi cùng thứ tự lỗi như thế nào?
Một API client có generic response nhưng người dùng có thể truyền kiểu sai để ép compile thành công; bạn xác định type assertion nào phải tránh và test decoder với payload không đúng schema như thế nào?
Một recipe state được yêu cầu chạy cả dưới SSR và browser, bạn kiểm thử hydration, khả năng serialize và absence of window trên server trong ma trận môi trường như thế nào?
Một tiện ích xử lý ngày có kết quả khác nhau theo timezone máy CI, bạn thiết kế test bằng input có offset rõ ràng và cấu hình timezone nhất quán như thế nào?
Một helper parse số dùng dấu chấm hoặc dấu phẩy theo locale, bạn định nghĩa contract và bảng test đầu vào hợp lệ/sai thay vì chỉ tin vào Number coercion như thế nào?
Một thư viện event bus gây rò listener khi component unmount, bạn viết runtime test đo subscriber count sau nhiều vòng mount/unmount và test type của unsubscribe như thế nào?
Một recipe typed form có field mới bắt buộc nhưng các fixture cũ chưa cập nhật, bạn dùng type tests và runtime regression để bảo đảm cập nhật đầy đủ các nơi gọi như thế nào?
Một phiên bản TypeScript mới thay đổi mức suy luận literal của generic function, bạn xây bộ kiểm tra inferred types trong CI và đánh giá thay đổi semantic version cho thư viện như thế nào?
Một gói mã cần xuất type rõ ràng và đồng thời tree-shake được khi build production, bạn thiết kế module boundaries và kiểm tra output bundle không kéo theo browser polyfills không cần thiết như thế nào?
Một thư viện chạy tốt trên dữ liệu nhỏ nhưng chậm với 100.000 bản ghi, bạn tạo benchmark đo allocation, thời gian và tính đúng đắn, phân biệt tối ưu runtime với type-level như thế nào?
Một recipe dựa trên AbortController nhưng trình duyệt cũ không hỗ trợ đầy đủ, bạn xác định compatibility matrix, feature detection và đường fallback có test như thế nào?
Một đội cần viết tài liệu cho từng recipe gồm dữ liệu đầu vào, kiểu suy ra, ví dụ compile fail và runtime output; bạn thiết kế mẫu review để tránh tài liệu khẳng định hành vi chưa được kiểm chứng như thế nào?
