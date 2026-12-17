Một dịch vụ JavaScript cũ được chuyển sang TypeScript nhưng nhóm vẫn giữ mọi biến ở kiểu any, khiến giá tiền dạng chuỗi lọt vào phép cộng số, bạn thiết kế cách thay dần bằng kiểu cụ thể và kiểm tra lỗi tại compile time như thế nào?
Một hàm TypeScript nhận JSON từ đối tác rồi ép trực tiếp sang kiểu Order bằng as Order, nhưng runtime đôi lúc thiếu orderId, bạn phân biệt type assertion với kiểm tra dữ liệu thực và thiết kế ranh giới xác thực như thế nào?
Một biến lưu trạng thái đơn hàng được khai báo bằng let và khởi tạo bằng chuỗi pending, nhưng sau đó nhận nhầm giá trị khác không thuộc tập trạng thái, bạn chọn kiểu literal union và cách khai báo để giới hạn giá trị như thế nào?
Một cấu hình dùng const mode = "readonly" rồi truyền vào hàm chỉ chấp nhận literal type tương ứng, trong khi cùng giá trị khai báo bằng let bị mở rộng thành string, bạn phân tích literal inference và lựa chọn khai báo phù hợp ra sao?
Một ứng dụng ghi nhận mã khách hàng có các chữ số 0 ở đầu nhưng mô hình TypeScript dùng number làm mất định dạng khi parse, bạn quyết định kiểu biểu diễn và phép kiểm tra dữ liệu nhập như thế nào?
Một hàm tính tổng số tiền nhận giá dưới dạng string từ form, nhưng khai báo tham số number và caller dùng as number để loại lỗi, bạn phát hiện hợp đồng kiểu sai và tổ chức bước chuyển đổi có kiểm chứng ra sao?
Một mảng giao dịch được khởi tạo rỗng và TypeScript suy luận kiểu không như mong đợi trong các cấu hình strict khác nhau, bạn khai báo phần tử và kiểm thử những thao tác thêm dữ liệu sai kiểu như thế nào?
Một mô hình Product dùng trường price?: number nhưng component lại tính toán trực tiếp product.price * quantity, bạn thiết kế xử lý trường tùy chọn mà vẫn phân biệt thiếu dữ liệu với giá trị 0 ra sao?
Một API trả giá trị null khi chưa tìm thấy người dùng và undefined khi trường chưa được cung cấp, nhưng code TypeScript đang gộp tất cả thành chuỗi rỗng, bạn mô hình hóa từng trường hợp và điều kiện nghiệp vụ như thế nào?
Một nhóm bật strictNullChecks sau nhiều tháng phát triển và xuất hiện lỗi tại hàng trăm vị trí đọc thuộc tính có thể null, bạn tổ chức thứ tự sửa theo nguồn dữ liệu và tránh lạm dụng toán tử non-null assertion như thế nào?
Một hàm nhận giá trị unknown từ localStorage hoặc JSON rồi gọi trực tiếp phương thức toUpperCase, bạn thiết kế kiểm tra runtime bằng typeof trước khi dùng giá trị như string như thế nào?
Một script dùng any cho payload API rồi gửi payload.user.email đi mọi nơi mà không kiểm tra, bạn chuyển sang unknown và xác định thời điểm thu hẹp kiểu để ngăn lỗi bị che khuất như thế nào?
Một hàm TypeScript khai báo trả void nhưng caller cố dùng kết quả đó như số dòng đã xử lý, bạn xác định hợp đồng giá trị trả về và cách tách thao tác side effect khỏi dữ liệu kết quả ra sao?
Một hàm báo lỗi luôn ném exception nhưng được khai báo trả string khiến các nhánh xử lý phía gọi hiểu sai, bạn đánh giá vai trò của never trong biểu diễn luồng không trả về bình thường như thế nào?
Một biểu thức tính số lượng trong TypeScript dùng Number cho cả dữ liệu số nguyên lớn ngoài giới hạn an toàn, bạn xác định khả năng của kiểu number, BigInt và điều kiện chuyển đổi khi giao tiếp JSON như thế nào?
Một phần mềm nhận một chuỗi trạng thái có thể là empty string hợp lệ, nhưng caller dùng toán tử || để đặt mặc định và thay mất giá trị đó, bạn phân biệt truthiness với nullish coalescing khi xử lý kiểu union như thế nào?
Một cấu trúc cấu hình có boolean false là giá trị tắt chủ động nhưng ứng dụng coi false như trường thiếu, bạn thiết kế check presence và biểu diễn optional property để giữ đủ ba trạng thái như thế nào?
Một danh sách ID kiểu string[] được đọc theo index từ request nhưng trong runtime index có thể vượt quá độ dài, bạn xác định lợi ích của noUncheckedIndexedAccess và điều kiện kiểm tra biên ra sao?
Một tuple biểu diễn tọa độ [number, number] nhưng API cũ trả array có một hoặc ba phần tử, bạn dùng kiểu tuple cùng validation runtime để giữ đúng độ dài dữ liệu như thế nào?
Một tuple chỉ đọc được truyền vào hàm dùng tham số mutable array rồi TypeScript từ chối, bạn phân biệt readonly tuple với array có thể sửa và điều chỉnh hợp đồng hàm ra sao?
Một hàm nhận readonly string[] chỉ để duyệt sản phẩm nhưng implementation mới muốn sort trực tiếp mảng đó, bạn xác định nguyên nhân lỗi kiểu và cách tạo bản sắp xếp không làm đổi dữ liệu caller như thế nào?
Một mảng trạng thái được khai báo as const để giữ literal types, sau đó code cố push giá trị mới và bị từ chối, bạn phân biệt suy luận tuple readonly với nhu cầu danh sách có thể cập nhật như thế nào?
Một object cấu hình có trường timeout được gán bằng null để tắt timeout, nhưng type hiện chỉ cho phép number hoặc undefined, bạn thiết kế union rõ nghĩa và ca kiểm thử các trạng thái hợp lệ ra sao?
Một ứng dụng dùng Object.keys của một đối tượng đã khai báo type rồi ép mỗi khóa thành keyof để truy cập, nhưng object runtime có thể chứa khóa ngoài dự kiến, bạn đánh giá giới hạn type assertion và thiết kế đọc khóa an toàn như thế nào?
Một bảng dữ liệu có khóa chuỗi động và giá trị number, nhưng nhóm khai báo mọi khóa bắt buộc tồn tại qua Record<string, number>, bạn đánh giá index signature và tác động khi đọc khóa không có thật như thế nào?
Một hàm nhận Date từ object khai báo kiểu nhưng dữ liệu đến từ JSON vẫn là chuỗi, bạn phân biệt cấu trúc kiểu lúc biên dịch với instance runtime và tổ chức chuyển đổi ngày tháng như thế nào?
Một DTO có trường metadata kiểu object nên implementation không thể đọc metadata.version mà không thu hẹp, bạn chọn type có thuộc tính rõ ràng hoặc Record với unknown để biểu diễn cấu trúc thật ra sao?
Một object được tạo bằng object literal có trường thừa và bị excess property check khi truyền trực tiếp vào hàm, trong khi gán qua biến trung gian có thể qua, bạn phân tích structural typing và kiểm soát dữ liệu đầu vào như thế nào?
Một service trả Customer có các trường bổ sung nhưng hàm chỉ yêu cầu interface Person gồm id và name, bạn giải thích vì sao phép gán theo cấu trúc hợp lệ và lúc nào không nên phụ thuộc vào các trường dư như thế nào?
Một nhóm định nghĩa hai interface độc lập có cùng thành viên và cho rằng TypeScript luôn phân biệt chúng theo tên, bạn xây ca kiểm tra assignability và quyết định có cần cơ chế nominal branding như thế nào?
Một interface khai báo id là readonly nhưng object runtime vẫn bị sửa qua một tham chiếu khác, bạn phân tích giới hạn của readonly ở compile time và thiết kế bất biến thực tế ra sao?
Một object có nhiều thuộc tính lồng nhau được gán vào biến Readonly<Config>, nhưng một mảng con vẫn bị sửa, bạn phân biệt readonly nông và chiến lược bảo vệ dữ liệu lồng nhau như thế nào?
Một interface User có age bắt buộc nhưng dữ liệu từ API đôi khi thiếu age, trong khi nhóm sửa bằng cách thêm dấu ? cho mọi field, bạn đánh giá tác động đến các consumer và thiết kế DTO riêng như thế nào?
Một đối tượng gửi yêu cầu cập nhật người dùng chỉ chứa vài trường thay đổi, nhưng API TypeScript đang yêu cầu đầy đủ User, bạn thiết kế kiểu cập nhật bằng Partial hoặc một contract chuyên biệt như thế nào?
Một màn hình hiển thị chỉ cần id, name và status từ User, nhưng component nhận toàn bộ User có trường nhạy cảm, bạn dùng Pick hoặc interface riêng để giới hạn dữ liệu được truyền như thế nào?
Một API muốn loại passwordHash khỏi thông tin User trả về nhưng đoạn code chỉ ép kiểu Omit<User, "passwordHash"> mà không xóa dữ liệu runtime, bạn phân biệt việc tạo kiểu với lọc thuộc tính thực tế như thế nào?
Một đối tượng có trường địa chỉ optional nhưng có cấu hình exactOptionalPropertyTypes, phép gán trực tiếp undefined cho thuộc tính lại không hợp lệ, bạn giải thích khác biệt giữa thiếu trường và giá trị undefined ra sao?
Một nhóm cố ghép hai kiểu đối tượng có cùng trường status nhưng một bên yêu cầu string và bên kia number bằng intersection, bạn xác định khi nào kiểu giao thu hẹp tới never và thiết kế lại miền dữ liệu như thế nào?
Một thư viện khai báo interface Response trong phạm vi toàn cục trùng tên type của môi trường web, gây tác động ngoài dự kiến do declaration merging, bạn thiết kế tên và phạm vi module để tránh va chạm như thế nào?
Một interface được mở rộng ở hai file qua cùng tên và thành viên không tương thích gây lỗi khó tìm, bạn phân tích interface merging và quyết định lúc nào nên dùng type alias độc lập như thế nào?
Một mô hình TypeScript cần biểu diễn kết quả thành công hoặc thất bại bằng hai hình dạng object riêng, bạn thiết kế discriminated union với tag ổn định thay cho object chứa nhiều trường optional như thế nào?
Một API dùng union kiểu string | number cho id, nhưng hàm lại gọi toFixed mà không kiểm tra, bạn chọn typeof narrowing và chuyển đổi hợp lệ để tránh lỗi biên dịch như thế nào?
Một giá trị đầu vào có thể là string[] hoặc string, nhưng code luôn gọi map và thất bại ở nhánh string, bạn thiết kế thu hẹp bằng Array.isArray và xử lý từng nhánh như thế nào?
Một hàm chấp nhận Date | string nhưng code dùng instanceof Date để phân nhánh, trong khi dữ liệu đi qua JSON rồi mất prototype, bạn thiết kế kiểm tra tại biên và ngữ nghĩa ngày hợp lệ như thế nào?
Một hàm nhận Error | string rồi truy cập message trực tiếp, bạn phân tích cách instanceof hoặc typeof thu hẹp và hạn chế khi lỗi đến từ nhiều realm như thế nào?
Một object kết quả có thể chứa error hoặc data nhưng cả hai type đều có thuộc tính message optional, bạn đánh giá tại sao kiểm tra "message" in value có thể chưa đủ để phân biệt các nhánh như thế nào?
Một union gồm Admin và Guest có trường role tương ứng literal, nhưng code kiểm tra role bằng truthiness rồi truy cập permissions, bạn thay bằng điều kiện discriminant chính xác để compiler thu hẹp như thế nào?
Một xử lý trạng thái tải có ba nhánh loading, success, error nhưng tất cả field của một object đều khai báo optional, bạn thiết kế union gắn tag để ngăn tồn tại trạng thái mâu thuẫn như thế nào?
Một hàm xử lý PaymentResult có nhiều nhánh switch theo kind, sau khi bổ sung loại refunded thì một phần mã vẫn biên dịch nhưng bỏ sót trường hợp mới, bạn thiết kế exhaustive check với never như thế nào?
Một đoạn code trong nhánh if kiểm tra typeof value === "string" nhưng sau đó truyền value cho callback có thể thay đổi trạng thái ngoài, bạn đánh giá khả năng duy trì thu hẹp kiểu và ranh giới dữ liệu được chụp lại như thế nào?
Một hàm có parameter item: Product | undefined và trả về ngay khi item không tồn tại, nhưng code sau return vẫn dùng optional chaining khắp nơi, bạn áp dụng control-flow narrowing để làm rõ bất biến như thế nào?
Một ứng dụng đọc property nullable của object, kiểm tra khác null rồi gọi hàm bất đồng bộ trước khi truy cập lại property có thể bị cập nhật, bạn thiết kế local snapshot hoặc validation để tránh giả định trạng thái không đổi như thế nào?
Một biến có kiểu "pending" | "done" được gán trong nhiều nhánh if, và compiler loại những nhánh không thể xảy ra tại điểm dùng, bạn kiểm tra control-flow analysis và tránh ép kiểu để che nhánh lỗi ra sao?
Một component dùng điều kiện if (count) để kiểm tra count thuộc number | undefined, nhưng count = 0 bị coi là không có dữ liệu, bạn chọn kiểu kiểm tra nullish và giải thích kết quả narrowing như thế nào?
Một hàm nhận string | null | undefined rồi so sánh value == null để loại hai trường hợp nullish, bạn xây ca kiểm thử và giải thích kiểu còn lại trong nhánh sau so sánh như thế nào?
Một callback nhận unknown, kiểm tra bằng typeof value === "object" rồi truy cập field mà không xử lý null, bạn bổ sung điều kiện nào để đảm bảo thu hẹp kiểu an toàn như thế nào?
Một API trả object unknown nhưng nhóm viết phép kiểm tra "id" in value ngay khi value có thể là null hoặc primitive, bạn xây guard theo thứ tự và xác minh kiểu của thuộc tính id ra sao?
Một đội dùng non-null assertion ở mọi nơi để thoát lỗi strictNullChecks, rồi production gặp undefined ở một dữ liệu hiếm, bạn xây chiến lược loại assertion và bổ sung validation đúng nguồn như thế nào?
Một phép ép kiểu as User được dùng để chuyển object thiếu trường sang giao diện đủ field, khiến TypeScript không còn cảnh báo, bạn xác định khi nào type assertion hợp lý và khi nào bắt buộc kiểm tra dữ liệu ra sao?
Một thư viện tạo type predicate isUser nhưng implementation chỉ kiểm tra có field name mà không kiểm tra field id, khiến compiler tin sai kiểu, bạn tổ chức test chứng minh tính đúng của custom guard như thế nào?
Một hàm assertion khai báo asserts value is Config nhưng trên đường kiểm tra lỗi lại không throw, khiến caller dùng dữ liệu không hợp lệ, bạn xác định hợp đồng runtime của assertion function như thế nào?
Một array dữ liệu kiểu (User | null)[] được lọc bằng Boolean nhưng type được suy luận không còn như nhóm mong muốn, bạn thiết kế type guard có predicate rõ để thu được User[] như thế nào?
Một đối tượng có union giữa hai loại kết quả cùng chứa status: "ok" nhưng khác shape dữ liệu, bạn chọn discriminant đủ duy nhất để TypeScript loại đúng nhánh như thế nào?
Một hàm kiểm tra x instanceof Class rồi nhận thấy object JSON có cùng field vẫn không qua kiểm tra, bạn phân biệt identity prototype với cấu trúc dữ liệu và lựa chọn guard như thế nào?
Một phương thức trả dữ liệu từ map có kiểu Value | undefined nhưng caller dựa vào việc vừa gọi has trước đó để ép non-null, bạn đánh giá khả năng dữ liệu thay đổi và thiết kế API trả kết quả nhất quán như thế nào?
Một nhóm muốn nhận dữ liệu theo trạng thái "success" | "failure" nhưng lại dùng boolean success và các field optional, bạn lựa chọn literal discriminant để compiler bảo đảm chỉ trường hợp hợp lệ như thế nào?
Một ứng dụng có ba trạng thái kết quả và lặp lại các điều kiện if phức tạp trong nhiều component, bạn thiết kế hàm phân nhánh hoặc exhaustiveness helper để giảm lỗi khi thêm trạng thái mới như thế nào?
Một hàm nhận một callback dự kiến thao tác với User nhưng caller truyền callback chỉ xử lý Admin, TypeScript báo không tương thích ở chế độ kiểm tra tham số hàm nghiêm ngặt, bạn phân tích an toàn kiểu tham số và thiết kế callback phù hợp ra sao?
Một hàm TypeScript có tham số optional nằm trước tham số bắt buộc và không thể khai báo theo ý định, bạn thay đổi chữ ký bằng object options hoặc overload để caller không bị nhầm như thế nào?
Một hàm nhận timeout mặc định nhưng caller truyền 0 để tắt chờ, implementation lại gán lại giá trị mặc định theo toán tử ||, bạn sửa logic và chữ ký để giữ nghĩa của 0 như thế nào?
Một hàm callback nhận hai tham số nhưng thư viện gọi chỉ với một tham số ở một nhánh, bạn thiết kế chữ ký callback hoặc object tham số để compiler báo trước trường hợp thiếu dữ liệu như thế nào?
Một tiện ích concat nhận số lượng phần tử biến động bằng rest parameter nhưng được gõ nhầm thành tuple cố định, bạn phân biệt kiểu danh sách tham số và trường hợp cần tuple rest như thế nào?
Một hàm parse nhận string và number qua hai overload nhưng implementation signature chỉ nhận string, gây lỗi khai báo, bạn tổ chức overload signatures và implementation đủ rộng như thế nào?
Một SDK dùng overloads để trả các kiểu khác nhau tùy chế độ, nhưng caller truyền union của hai chế độ làm không khớp overload nào, bạn xây chữ ký hoặc generic giữ đủ các khả năng như thế nào?
Một hàm có nhiều overload nhận các kiểu khác nhau và fallback any, làm mất thông tin ở một số trường hợp, bạn đánh giá khi nào nên dùng union signature hoặc generic thay overload như thế nào?
Một hàm async được khai báo trả User nhưng implementation dùng async khiến caller nhận Promise, bạn chỉnh hợp đồng Promise<User> và xử lý lỗi bất đồng bộ ở nơi gọi như thế nào?
Một handler được khai báo () => void nhưng thực tế truyền vào hàm async có thể reject, khiến lỗi không được quan sát, bạn xây hợp đồng callback và quy tắc bắt lỗi phù hợp như thế nào?
Một phương thức nhận tham số this kiểu Service và được gọi dưới dạng callback không bind, khiến context runtime sai dù khai báo hàm đúng, bạn thiết kế this parameter hoặc wrapper để phát hiện vấn đề như thế nào?
Một thư viện áp dụng strictFunctionTypes và phát hiện callback nhận tham số quá hẹp so với kiểu sự kiện mà API có thể phát, bạn thiết kế trường hợp test để chứng minh nhánh sự kiện không được xử lý như thế nào?
Một nhóm thêm annotation any cho giá trị trả về của hàm công khai để tránh lỗi, nhưng consumer không còn được kiểm tra đầy đủ, bạn xác định nơi nên để inference và nơi cần hợp đồng trả về tường minh ra sao?
Một hàm có nhánh return number và nhánh khác không trả gì, compiler suy kiểu number | undefined, bạn xác định cách ràng buộc return type và kiểm soát mọi đường thực thi như thế nào?
Một nhóm dùng callback có thể ném Error nhưng khai báo kiểu trả boolean, caller nhầm failure thành false, bạn quyết định mô hình hóa lỗi bằng exception, union result hoặc Promise rejection như thế nào?
Một hàm chọn item từ collection muốn giữ kiểu phần tử thay vì trả unknown, bạn thiết kế generic function với tham số kiểu T để liên hệ đầu vào và đầu ra như thế nào?
Một hàm generic identity<T> được viết nhưng bên trong ép tất cả dữ liệu sang string, làm mất cam kết trả lại T, bạn phân tích tính đúng của generic và kiểm thử các kiểu number, object như thế nào?
Một hàm lấy phần tử đầu của T[] nhưng trả T mặc dù mảng có thể rỗng, bạn thiết kế kiểu kết quả với undefined và kiểm tra cho caller như thế nào?
Một generic helper có constraint T extends { id: string } nhưng caller truyền object chỉ có numeric id, bạn xác định có nên chuẩn hóa dữ liệu ở biên hay nới hợp đồng generic như thế nào?
Một hàm sắp xếp generic dùng toán tử trừ trực tiếp trên T, trong khi T có thể là string, bạn chọn ràng buộc, comparator hoặc overload để tránh phép toán không hợp lệ như thế nào?
Một generic function nhận hai tham số kiểu T và U nhưng chỉ một tham số thực sự được dùng, khiến người gọi phải ghi type argument khó hiểu, bạn đơn giản hóa tham số kiểu dựa trên mối liên hệ nào?
Một helper đọc thuộc tính object bằng khóa string bất kỳ rồi bị lỗi vì không bảo đảm khóa tồn tại, bạn dùng K extends keyof T và kiểu trả T[K] để giữ quan hệ key-value như thế nào?
Một API cập nhật property muốn từ chối giá trị sai kiểu khi key = "age" hoặc "name", bạn thiết kế hàm generic với T, K và T[K] thay việc nhận value: any như thế nào?
Một generic wrapper trả { data: T } nhưng lỗi do API có thể trả data null, bạn định nghĩa kết quả với trạng thái discriminated hoặc Nullable<T> để caller không đọc nhầm như thế nào?
Một thư viện phân trang khai báo Page<T> nhưng có chỗ trả Page<any> làm mất kiểm tra item type ở consumer, bạn xác định chiến lược truyền type parameter xuyên suốt các tầng như thế nào?
Một repository<T> có phương thức save nhưng caller dùng repository cho nhiều loại record không có id, bạn quyết định đặt constraint trên T hoặc tách interface tối thiểu ra sao?
Một hàm generic filter nhận predicate và muốn TypeScript hiểu đầu ra hẹp hơn đầu vào, bạn dùng predicate dạng value is S và bảo đảm S extends T như thế nào?
Một object mapping trạng thái được khai báo Record<string, string> nên compiler không báo lỗi khi code đọc nhầm khóa, bạn dùng union keys và Record<K, V> để giới hạn tập khóa như thế nào?
Một ứng dụng dùng generic type Result<T, E> để biểu diễn thành công hoặc thất bại, nhưng thiết kế cho phép cả data và error cùng tồn tại, bạn kết hợp generic với union để ngăn trạng thái bất hợp lệ như thế nào?
Một hàm tạo phần tử từ constructor generic chỉ biết T mà vẫn gọi new T(), dẫn đến lỗi vì type parameter không phải constructor value, bạn thiết kế tham số constructor có kiểu phù hợp ra sao?
Một thư viện muốn tạo typed event emitter để sự kiện login nhận User nhưng logout không nhận payload, bạn dùng mapping event-to-payload và generics cho hàm on/emit như thế nào?
Một API có hai đầu vào phụ thuộc nhau là kind và payload nhưng khai báo hai union riêng khiến TypeScript không giữ được liên hệ, bạn tổ chức generic mapping hoặc discriminated object parameter như thế nào?
Một nhóm định nghĩa generic Stack<T> nhưng method pop luôn trả T, dù stack có thể rỗng, bạn thiết kế hợp đồng pop và trường hợp kiểm thử empty-stack như thế nào?
Một component nhận danh sách các phần tử và hàm render theo kiểu T, nhưng dùng any cho render khiến gọi sai field mà không báo lỗi, bạn liên kết hai props bằng generic như thế nào?
Một class Cache<K, V> dùng Map<K, V> nhưng hàm get được khai báo trả V, bỏ qua trường hợp cache miss, bạn giữ kiểu K/V và xử lý undefined trong hợp đồng như thế nào?
Một type utility cố biến mọi field của T thành optional nhưng lại phải bảo đảm trường id luôn bắt buộc, bạn kết hợp Pick, Omit hoặc các mapped type phù hợp để giữ bất biến ra sao?
Một generic API dùng conditional type để thay đổi kiểu kết quả theo tùy chọn, nhưng implementation trả một shape cố định, bạn xác định giới hạn giữa tính toán kiểu và hành vi runtime như thế nào?
Một thư viện sử dụng interface để biểu diễn đối tượng có phương thức run, nhưng dữ liệu truyền vào chỉ có run là một string, bạn kiểm tra structural compatibility và validation ở điểm vào như thế nào?
Một class TypeScript khai báo implements Repository nhưng implementation thiếu phương thức delete, bạn dựa vào kiểm tra compile-time như thế nào và cần lưu ý gì về runtime contract?
Một class khai báo private token nhưng JS bên ngoài vẫn có thể truy cập thuộc tính sinh ra ở runtime, bạn phân biệt TypeScript private với ECMAScript #private và lựa chọn mức bảo vệ phù hợp như thế nào?
Một class dùng protected method cho lớp con, nhưng caller bên ngoài muốn gọi trực tiếp method đó để tái sử dụng, bạn xác định ranh giới kế thừa và thiết kế public API thay thế như thế nào?
Một class gán readonly cho field id và muốn đổi id sau khi khởi tạo vì nghiệp vụ phát sinh, bạn đánh giá bất biến danh tính và thiết kế object cập nhật thay thế như thế nào?
Một lớp con override phương thức base với kiểu tham số không phù hợp khiến compiler báo lỗi, bạn kiểm tra khả năng thay thế lớp cha và điều chỉnh contract của hierarchy như thế nào?
Một class kế thừa Base nhưng constructor lớp con dùng this trước super, bạn phân tích thứ tự khởi tạo và quy tắc TypeScript áp đặt cho derived constructor như thế nào?
Một abstract class yêu cầu subclass triển khai calculateTotal nhưng một lớp con không cung cấp phương thức, bạn thiết kế dùng abstract method và kiểm thử tính đầy đủ ở compile time như thế nào?
Một service dùng parameter properties trong constructor để tạo field nhưng developer không nhận ra field đang public, bạn cân nhắc phạm vi truy cập và hợp đồng class khi khai báo constructor như thế nào?
Một class có field khởi tạo khi khai báo và constructor cha cùng ghi field liên quan, khiến giá trị runtime khác giả định, bạn kiểm tra thứ tự khởi tạo class fields và ảnh hưởng của target build như thế nào?
Một interface chỉ mô tả hình dạng instance nhưng nhóm cố dùng nó như constructor ở runtime, bạn phân biệt kiểu constructor với instance type và thiết kế factory phù hợp ra sao?
Một class được dùng để tạo object qua new nhưng hàm factory nhận type parameter T rồi cố gọi new T, bạn gắn generic với construct signature của giá trị đầu vào như thế nào?
Một lớp Base có phương thức xử lý với callback nhận subtype hẹp, nhưng derived override áp đặt điều kiện mạnh hơn cho đầu vào, bạn phân tích nguyên tắc substitutability và kiểm tra kiểu hàm như thế nào?
Một component định nghĩa interface Props với onSelect bắt buộc nhưng caller bỏ qua trường này và TypeScript báo lỗi, bạn quyết định field optional, giá trị mặc định hay yêu cầu caller cung cấp dựa trên hợp đồng nào?
Một thư viện có interface và type alias cùng biểu diễn object, nhưng nhóm muốn tạo union nhiều dạng phản hồi và dùng interface cho tất cả, bạn quyết định trường hợp nào type alias thích hợp hơn như thế nào?
Một class đang được truyền vào hàm nhận interface structurally compatible dù không khai báo implements, bạn phân tích cách TypeScript kiểm tra instance shape và lúc nào implements giúp phát hiện lỗi sớm như thế nào?
Một đội chia DTO giữa frontend và backend qua package TypeScript, nhưng backend trả thêm field nhạy cảm ngoài type public, bạn xác định trách nhiệm loại bỏ dữ liệu runtime và kiểm tra contract như thế nào?
Một form địa chỉ có field province tùy chọn theo quốc gia, nhưng type hiện yêu cầu province cho mọi địa chỉ, bạn mô hình hóa địa chỉ bằng union theo country để tránh giả định sai như thế nào?
Một API báo cáo trả doanh thu có thể là number hoặc string formatted và consumer trộn phép tính với hiển thị, bạn tách transport model, normalized domain model và bước kiểm tra hợp lệ ra sao?
Một hệ thống nhận payload từ queue, đưa vào function được khai báo param: Task mà chưa kiểm tra, khiến TypeScript không phát hiện dữ liệu malformed, bạn thiết kế validation layer và cách chuyển unknown sang Task như thế nào?
Một nhóm dùng schema validation ở runtime rồi ép kiểu dữ liệu bằng as ở nơi khác, nhưng type TypeScript và schema dần sai khác, bạn thiết kế cách suy kiểu từ schema hoặc kiểm thử đồng bộ hai hợp đồng như thế nào?
Một hàm xử lý lựa chọn giao diện truyền raw string vào union "grid" | "list", compiler báo lỗi, bạn thiết kế parser/guard và xử lý giá trị không được hỗ trợ như thế nào?
Một API cho phép tìm sản phẩm theo id: string | number nhưng hai nguồn có thể trùng giá trị sau khi chuyển sang chuỗi, bạn xác định chính sách canonical ID và trường hợp TypeScript không thể kiểm chứng như thế nào?
Một dự án bật noImplicitAny và phát sinh lỗi ở callback không có type context, bạn thiết kế type annotation hoặc generic signature ở nguồn cao nhất để các điểm gọi được suy luận như thế nào?
Một callback trong array.map suy luận đúng item type khi mảng typed, nhưng khi mảng khai báo any[] thì callback mất kiểm tra, bạn xác định nguồn mất kiểu và chiến lược khôi phục từ dữ liệu gốc ra sao?
Một cấu hình tsconfig bật strict nhưng project chứa file JavaScript chưa được kiểm tra, bạn phân biệt allowJs, checkJs và phạm vi mà TypeScript thực sự có thể cảnh báo như thế nào?
Một chương trình chạy tsc thành công nhưng khi chạy Node lại lỗi vì code TS sử dụng type-only import như giá trị runtime, bạn thiết kế ranh giới type import và runtime import như thế nào?
Một thư viện chạy JavaScript cũ nhưng chỉ bổ sung file .d.ts để mô tả API, người dùng tin rằng khai báo mới sẽ tự sửa runtime cũ, bạn giải thích vai trò declaration file và quy trình xác minh triển khai như thế nào?
Một gói npm có declaration cho phiên bản API mới nhưng thực tế runtime cũ không có method tương ứng, bạn xây bộ test phối hợp compile-time và integration runtime để phát hiện sai lệch ra sao?
Một nhóm đổi target của TypeScript xuống ES2017 để hỗ trợ trình duyệt cũ rồi giả định mọi API mới như Promise.any đều tự có polyfill, bạn tách transpilation, lib typings và hỗ trợ runtime như thế nào?
Một ứng dụng dùng DOM API trong môi trường server nhưng tsconfig kéo theo lib.dom nên vẫn biên dịch, bạn xác định cách tổ chức tsconfig theo runtime mục tiêu và kiểm thử sự tồn tại của API như thế nào?
Một workspace có package dùng ES modules và package dùng CommonJS nhưng import/export bị lỗi khi chạy dù typecheck sạch, bạn xác định cách nhất quán cấu hình module, moduleResolution và môi trường chạy ra sao?
Một monorepo có hai phiên bản TypeScript khác nhau và cùng file được suy luận kiểu khác ở CI và máy dev, bạn thiết kế pin dependency và test compiler để giữ kết quả chẩn đoán ổn định như thế nào?
Một dự án sửa lỗi bằng @ts-ignore trước mọi dòng TypeScript báo đỏ, nhưng mã vẫn có crash ở dữ liệu hiếm, bạn đánh giá trường hợp cần chú thích ngoại lệ có giải trình và cách loại bỏ dần suppression như thế nào?
Một nhóm dùng @ts-expect-error trong test để khẳng định lời gọi không hợp lệ phải báo lỗi, khi nâng phiên bản compiler lời gọi được chấp nhận và test cảnh báo directive không còn cần thiết, bạn xử lý thay đổi hợp đồng kiểu như thế nào?
Một package được phát hành chỉ với file .ts mà không có entry JavaScript phù hợp khiến ứng dụng người dùng không chạy được, bạn xác định artifact JS, declaration và export map cần kiểm chứng như thế nào?
Một script CI chạy TypeScript typecheck nhưng vẫn phát sinh output dù có lỗi vì cấu hình phát hành chưa ngăn emit, bạn xác định vai trò noEmit, noEmitOnError và gate build như thế nào?
Một nhóm bật skipLibCheck để CI nhanh hơn rồi cho rằng mọi declaration của dependency chắc chắn chính xác, bạn phân biệt phạm vi bỏ kiểm tra và rủi ro của typings bên ngoài như thế nào?
Một ứng dụng lưu kiểu Error của catch trực tiếp rồi truy cập message trong cấu hình useUnknownInCatchVariables, bạn thiết kế narrowing cho unknown và trường hợp throw không phải Error như thế nào?
Một bảng thông báo lỗi dùng union Result<T> nhưng một nhánh có success: true và error không hợp lệ, bạn xây test compile-time cho discriminated result và runtime validation ở biên như thế nào?
Một nhóm muốn đảm bảo tính đúng của parser bằng unit test runtime nhưng bỏ qua việc kiểm tra các case không được phép về mặt kiểu, bạn kết hợp kiểm thử hành vi với type-level assertions như thế nào?
Một dự án đang chuyển JavaScript sang TypeScript nhưng chỉ annotate những API public, bên trong vẫn dùng nhiều ép kiểu và suppression, bạn lập kế hoạch nâng strictness theo module và tiêu chí QA từng giai đoạn như thế nào?
Một ứng dụng TypeScript có nhiều union và generic lồng nhau nhưng báo lỗi quá phức tạp khi compile, bạn tổ chức type aliases, hợp đồng nhỏ và ví dụ sử dụng tối thiểu để cải thiện khả năng bảo trì như thế nào?
Một dịch vụ cần bảo đảm compiler không chấp nhận nhánh truy cập payment.cardNumber khi phương thức thanh toán là chuyển khoản, bạn thiết kế discriminated union, control-flow narrowing và ca kiểm thử thất bại lúc biên dịch như thế nào?
Một nhóm vừa đổi TypeScript strictness vừa sửa nhiều luồng nghiệp vụ trong cùng pull request, khiến lỗi khó quy nguyên nhân, bạn phân chia migration theo thay đổi hợp đồng kiểu, test runtime và checkpoint như thế nào?
