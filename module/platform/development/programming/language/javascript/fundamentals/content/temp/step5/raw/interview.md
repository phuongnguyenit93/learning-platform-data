Trong JavaScript, var, let và const khác nhau như thế nào về phạm vi, khả năng gán lại và khai báo trùng tên trong một block?
Khi một biến được khai báo bằng let nhưng bị đọc trước dòng khai báo trong cùng block, bạn sẽ giải thích lỗi đó và khái niệm temporal dead zone ra sao?
Hoisting đối với function declaration khác gì với function expression gán vào biến const khi mã gọi hàm xuất hiện trước phần định nghĩa?
Một vòng lặp for tạo callback bằng var khiến mọi callback đọc cùng giá trị cuối, bạn sẽ giải thích nguyên nhân và tác động khi thay var bằng let như thế nào?
Tại sao một biến khai báo bằng const vẫn có thể chứa một object mà các property của object đó tiếp tục bị thay đổi?
Khi truyền number và object lần lượt vào một hàm rồi thay đổi tham số bên trong, điều gì quyết định thay đổi nào có thể nhìn thấy từ caller?
Bạn sẽ phân biệt undefined, null, một property không tồn tại và một property tồn tại nhưng có giá trị undefined bằng những kiểm tra nào?
Vì sao typeof null trả về "object", và khi cần kiểm tra một giá trị null thực sự bạn sẽ tránh dựa hoàn toàn vào typeof như thế nào?
Khi typeof được dùng để kiểm tra array, function và giá trị primitive, kết quả có thể gây nhầm lẫn ở những trường hợp nào?
Bạn sẽ giải thích khác biệt giữa kiểu Number và BigInt, cũng như rủi ro khi dùng chúng chung trong các phép tính như thế nào?
Một API trả doanh thu rất lớn dưới dạng số JSON, khi nào JavaScript có thể mất độ chính xác số nguyên và bạn sẽ phát hiện giới hạn ấy ra sao?
Giá trị NaN có đặc điểm gì khi so sánh với chính nó, và bạn sẽ chọn cách kiểm tra NaN ra sao để không nhầm với chuỗi nhập sai?
Khi so sánh 0, -0 và NaN, các toán tử === và Object.is khác nhau ở những điểm nào quan trọng đối với kiểm thử?
Bạn sẽ mô tả cách JavaScript chuyển đổi kiểu trong hai biểu thức "5" + 2 và "5" - 2, và rủi ro khi nhận số dưới dạng chuỗi từ form là gì?
Một bộ lọc nhận cả 0, false và chuỗi rỗng là giá trị hợp lệ, vì sao dùng toán tử || để cấp mặc định có thể làm sai dữ liệu?
Toán tử ?? khác || như thế nào khi cung cấp giá trị mặc định cho trường có thể bằng 0, false, null hoặc undefined?
Khi dùng toán tử == thay cho === để so dữ liệu nhận từ API, những chuyển kiểu ngầm nào dễ khiến logic quyền truy cập hoặc lọc bản ghi sai?
Vì sao so sánh hai object có cùng property bằng === vẫn thường trả false, và điều đó ảnh hưởng thế nào đến việc kiểm tra thay đổi dữ liệu?
Bạn sẽ phân tích các giá trị truthy và falsy của chuỗi "0", mảng rỗng, object rỗng, số 0 và NaN trong một điều kiện if ra sao?
Khi điều kiện sử dụng && và || với các biểu thức có tác dụng phụ, bạn sẽ giải thích cơ chế short-circuit và giá trị biểu thức trả về như thế nào?
Một hàm nhận input do người dùng nhập rồi dùng parseInt để xử lý số, bạn sẽ kiểm tra các trường hợp có ký tự thừa, cơ số và khoảng trắng ra sao?
Number, parseFloat và parseInt khác nhau thế nào khi nhận chuỗi rỗng, chuỗi có đơn vị đo hoặc chuỗi chứa phần thập phân?
Khi một biến số chứa Infinity hoặc -Infinity, bạn sẽ lựa chọn kiểm tra nào trước khi dùng trong phép tính tiền và vì sao?
Bạn sẽ giải thích tính bất biến của string trong JavaScript và hậu quả của việc coi thao tác thay một ký tự theo index như đang sửa mảng ra sao?
Một ứng dụng cắt tên có emoji theo độ dài string và hiển thị ký tự bị vỡ, bạn sẽ phân biệt độ dài UTF-16 với số ký tự người dùng nhìn thấy như thế nào?
Trong trường hợp cần khóa property không xung đột giữa các thư viện cùng sửa một object, Symbol đem lại khả năng gì và có những giới hạn nào?
Bạn sẽ giải thích chuỗi template literal và phép nội suy khác nối chuỗi bằng dấu cộng như thế nào khi dựng thông báo từ nhiều loại giá trị?
Khi JSON.stringify gặp object chứa undefined, function, Symbol hoặc BigInt, bạn sẽ dự đoán và xử lý các trường hợp đó theo hợp đồng dữ liệu như thế nào?
Khi một biến được gán từ property có thể không tồn tại, optional chaining giúp gì và khi nào việc trả undefined có thể che giấu lỗi nghiệp vụ?
Toán tử typeof và phép kiểm tra property bằng in khác nhau như thế nào khi kiểm tra một object kế thừa property từ prototype?
Khi code cần xác nhận một property do object tự sở hữu chứ không kế thừa, bạn sẽ chọn phép kiểm tra nào và vì sao?
Một switch xử lý các mã trạng thái nhưng quên break ở một nhánh, bạn sẽ giải thích fall-through và cách kiểm thử những trường hợp liền kề như thế nào?
Khi duyệt object và array, for...in với for...of khác nhau ra sao về đối tượng được duyệt, thứ tự và kiểu giá trị thu được?
Trong một vòng lặp lồng nhau tìm giao dịch lỗi, break và continue chỉ ảnh hưởng vòng lặp nào và khi nào việc dùng nhãn vòng lặp cần được cân nhắc?
Bạn sẽ giải thích sự khác nhau giữa return, throw và break trong luồng điều khiển hàm, đặc biệt khi đang ở một vòng lặp như thế nào?
Khi một hàm có nhiều nhánh if trả về các kiểu dữ liệu khác nhau, bạn sẽ thiết kế hợp đồng giá trị trả về và kiểm tra trường hợp thiếu return ra sao?
Một tham số hàm được khai báo giá trị mặc định, khi caller truyền undefined hoặc null thì giá trị mặc định được áp dụng khác nhau như thế nào?
Nếu tham số mặc định là một biểu thức gọi hàm tạo ID, khi nào biểu thức đó được thực thi và cách nào kiểm tra tác dụng phụ của nó?
Một hàm cần nhận số lượng đối số tùy ý, rest parameter khác việc đọc arguments ở khả năng sử dụng array và cú pháp khai báo như thế nào?
Spread syntax và rest syntax dùng dấu ba chấm nhưng có vai trò khác nhau ra sao trong lời gọi hàm, khai báo tham số và phép gán destructuring?
Khi một hàm nhận callback rồi gọi callback nhiều lần, bạn sẽ giải thích trách nhiệm kiểm soát lỗi, thứ tự gọi và tác dụng phụ giữa caller với callee như thế nào?
Một hàm được khai báo bên trong hàm khác vẫn đọc biến bên ngoài sau khi hàm bao đã kết thúc, bạn sẽ giải thích closure và vòng đời dữ liệu bị giữ lại ra sao?
Một ứng dụng tạo hàng nghìn callback closure giữ tham chiếu tới object lớn, bạn sẽ tìm nguyên nhân duy trì bộ nhớ và phương án giảm vùng dữ liệu bị capture như thế nào?
Trong cùng một module, lexical scope khác việc tìm biến theo call stack tại thời điểm chạy như thế nào và vì sao nhầm hai cơ chế này dễ gây lỗi?
Nếu hàm nội bộ khai báo biến trùng tên biến bên ngoài, bạn sẽ giải thích shadowing và cách xác định biểu thức đang đọc binding nào ra sao?
Một hàm arrow được dùng làm phương thức trong object nhưng this không trỏ tới object ấy, bạn sẽ giải thích cách this của arrow được xác định như thế nào?
Khi trích một phương thức từ object sang biến rồi gọi riêng, vì sao giá trị this có thể thay đổi và bạn sẽ thiết kế callback để tránh phụ thuộc ngữ cảnh gọi ra sao?
Bạn sẽ so sánh call, apply và bind qua cách chỉ định this, truyền đối số và thời điểm thực sự thực thi hàm như thế nào?
Một callback được truyền vào setTimeout rồi mất this của instance ban đầu, bạn sẽ đánh giá những phương án giữ ngữ cảnh hàm ra sao?
Một constructor function được gọi có và không có new, các khác biệt trong tạo object và this có thể gây lỗi gì khi chạy strict mode?
Khi arrow function được dùng với new, điều gì xảy ra và đặc tính nào của arrow function dẫn tới giới hạn đó?
Bạn sẽ giải thích function declaration, function expression và arrow function khác nhau như thế nào về cú pháp, hoisting và this?
Một hàm đệ quy xử lý dữ liệu lồng sâu đến hàng chục nghìn mức, bạn sẽ phân tích giới hạn call stack và cách thay bằng cấu trúc duyệt lặp ra sao?
Một hàm tạo mã sản phẩm dựa vào biến global bị sửa giữa các lời gọi, bạn sẽ đánh giá tính thuần, khả năng tái hiện kết quả và cách tách dependency như thế nào?
Khi hàm sửa trực tiếp object nhận từ tham số, bạn sẽ xác định ai sở hữu dữ liệu, quyền thay đổi và ảnh hưởng tới các phần khác của ứng dụng như thế nào?
Một hàm nhận destructuring object ở tham số, nhưng caller truyền undefined làm hàm lỗi trước khi vào thân; bạn sẽ thiết kế giá trị mặc định và validation như thế nào?
Bạn sẽ sử dụng destructuring để lấy trường lồng nhau của dữ liệu API như thế nào mà vẫn xử lý an toàn trường cha không tồn tại?
Một hệ thống có nhiều hàm cùng tên nhưng đối số khác loại và lập trình viên kỳ vọng overload theo signature, bạn sẽ giải thích JavaScript giải quyết tên hàm và đề xuất thiết kế API ra sao?
Một hàm trả về hàm khác để cấu hình bộ lọc theo từng tenant, bạn sẽ phân tích cách closure giữ cấu hình và các rủi ro khi cấu hình thay đổi sau khi tạo hàm như thế nào?
Khi dùng IIFE để cô lập biến trong một script cũ, giải pháp đó khác block scope và ECMAScript modules trong việc cô lập tên như thế nào?
Một hàm được gọi qua biểu thức điều kiện hoặc optional call, bạn sẽ phân biệt trường hợp hàm không tồn tại với trường hợp hàm tồn tại nhưng trả về undefined ra sao?
Khi một hàm chạy trong strict mode, các lỗi do gán nhầm vào biến chưa khai báo và hành vi this trong lời gọi hàm độc lập thay đổi thế nào?
Một báo cáo dùng Array.prototype.sort trực tiếp trên mảng số và cho kết quả 1, 10, 2, bạn sẽ giải thích quy tắc sắp xếp mặc định và cách thiết kế comparator như thế nào?
Khi một hàm được truyền mảng dữ liệu dùng chung, slice và splice khác nhau như thế nào về việc thay đổi mảng nguồn và giá trị trả về?
Một đoạn code dùng push, pop, shift và unshift trong một hàng đợi lớn, bạn sẽ đánh giá chi phí và hướng thay đổi cấu trúc dữ liệu ra sao?
Khi sử dụng map, filter và forEach trên một mảng, bạn sẽ phân biệt mục đích, giá trị trả về và những trường hợp callback có tác dụng phụ như thế nào?
Một hàm dùng reduce để tính tổng tiền của mảng có thể rỗng, bạn sẽ chọn accumulator khởi tạo và xử lý lỗi kiểu dữ liệu đầu vào ra sao?
Find và filter khác nhau như thế nào về dữ liệu trả về và chi phí duyệt khi chỉ cần một bản ghi thỏa điều kiện?
Trong một mảng chứa nhiều object, indexOf và includes có giới hạn gì nếu muốn tìm object theo một trường ID chứ không phải cùng tham chiếu?
Một mảng được tạo thưa với các vị trí trống, bạn sẽ phân biệt hole với phần tử có giá trị undefined và ảnh hưởng của chúng tới map, forEach và for...of ra sao?
Khi cần kiểm tra giá trị nhận từ API có thực sự là array, vì sao Array.isArray đáng tin cậy hơn typeof hoặc instanceof trong một số môi trường?
Một hàm dùng concat để tạo danh sách mới và một hàm khác dùng push để sửa danh sách cũ, bạn sẽ kiểm tra tính bất biến và hợp đồng ownership ra sao?
Khi dùng spread để sao chép array chứa object lồng nhau, những thay đổi nào vẫn ảnh hưởng tới cả hai mảng và vì sao?
Một bản sao object được tạo bằng Object.assign hoặc object spread, bạn sẽ giải thích shallow copy và điểm khác biệt khi dữ liệu có nested object như thế nào?
Nếu dùng structuredClone để sao chép một object có function, class instance hoặc resource bên ngoài, bạn sẽ đánh giá giới hạn của phép sao chép và lựa chọn khác ra sao?
Khi hợp nhất hai object bằng spread có các property trùng tên, quy tắc ưu tiên giá trị ra sao và việc hợp nhất nông có thể gây lỗi cấu hình gì?
Một API trả object chứa property có tên động, bạn sẽ chọn truy cập bằng dấu chấm hay dấu ngoặc vuông như thế nào để tránh nhầm tên biến với khóa literal?
Khi truy cập obj[key] với key là object hoặc number, JavaScript chuyển khóa property thế nào và tại sao Map có thể phù hợp hơn cho một số kiểu khóa?
Object.keys, Object.values, Object.entries và Reflect.ownKeys khác nhau như thế nào trong việc liệt kê string key, Symbol và property không enumerable?
Khi một object được dùng làm dictionary và có key từ người dùng, bạn sẽ đánh giá rủi ro tên khóa đụng prototype và lựa chọn Object.create(null) hoặc Map ra sao?
Bạn sẽ so sánh Map với object thường về kiểu khóa, thứ tự duyệt, kích thước và yêu cầu serialize dữ liệu như thế nào?
Một bộ lọc cần loại bỏ ID trùng trong mảng lớn, Set mang lại lợi ích và giới hạn gì khi phần tử là number, string hoặc object?
Khi dùng WeakMap để gắn metadata vào object DOM hoặc object ứng dụng, vòng đời key và khả năng duyệt dữ liệu khác Map như thế nào?
Một object chứa getter dùng để tính trường total, khi đọc property nhiều lần getter có thể gây vấn đề gì về hiệu năng và tác dụng phụ?
Object.freeze và Object.seal khác nhau như thế nào, và tại sao một object đã freeze vẫn có thể chứa nested object còn chỉnh sửa được?
Khi một property được định nghĩa với writable, enumerable và configurable, bạn sẽ giải thích tác động của từng descriptor đối với gán, liệt kê và xóa ra sao?
Một object lấy giá trị property từ prototype thay vì từ chính nó, cơ chế lookup diễn ra như thế nào và khi nào việc shadow property gây kết quả khó hiểu?
Khi một class JavaScript dùng extends và super, bạn sẽ giải thích cơ chế prototype chain và điều gì xảy ra khi override phương thức của lớp cha như thế nào?
Trong một class, private field bắt đầu bằng dấu # khác quy ước đặt tên bằng dấu gạch dưới ở khả năng truy cập và kiểm soát ranh giới như thế nào?
Một phương thức class được truyền làm callback và mất this, bạn sẽ thiết kế cách ràng buộc hoặc thay đổi giao diện gọi thế nào để tránh lỗi?
Khi một đối tượng được tạo từ constructor, bạn sẽ phân biệt prototype của constructor với prototype thực tế của instance bằng những phép kiểm tra nào?
Bạn sẽ giải thích destructuring array và object kèm rename, default và rest như thế nào khi xử lý dữ liệu API có phần tử hoặc property tùy chọn?
Một module giao diện lưu danh sách items trong một object rồi các thành phần khác giữ tham chiếu cùng mảng, bạn sẽ thiết kế API cập nhật để tránh mutation ngoài ý muốn như thế nào?
Khi một thao tác JSON.parse nhận payload sai cú pháp từ API, bạn sẽ tổ chức try/catch để phân biệt lỗi đầu vào với lỗi lập trình như thế nào?
Bạn sẽ giải thích thứ tự thực thi của try, catch và finally khi thân try trả giá trị, khi throw lỗi hoặc khi catch cũng throw lỗi ra sao?
Một hàm có return bên trong finally và trước đó đã throw trong try, điều gì có thể xảy ra với lỗi ban đầu và vì sao đây là thiết kế nguy hiểm?
Khi cần ném lỗi từ hàm xác thực dữ liệu, bạn sẽ so sánh throw new Error với throw một string hoặc object tùy ý về khả năng gỡ lỗi như thế nào?
Một tầng service bắt lỗi từ thư viện rồi ném lại một lỗi nghiệp vụ, bạn sẽ giữ nguyên nguyên nhân gốc và ngữ cảnh mà không làm lộ dữ liệu nhạy cảm ra sao?
Bạn sẽ thiết kế custom Error class thế nào để caller có thể phân biệt lỗi validation, lỗi tài nguyên không tồn tại và lỗi hạ tầng mà không dựa vào chuỗi message?
Một hàm chỉ catch tất cả lỗi rồi trả null khiến dữ liệu sai bị coi như không tìm thấy, bạn sẽ phân tích rủi ro và thiết kế lại hợp đồng lỗi như thế nào?
Trong một vòng lặp xử lý nhiều bản ghi, bạn sẽ xác định khi nào nên dừng cả batch bằng throw và khi nào nên ghi nhận lỗi từng bản ghi để tiếp tục ra sao?
Một hàm mở tài nguyên bên ngoài rồi phát sinh exception ở giữa quá trình xử lý, bạn sẽ bố trí phần cleanup để tài nguyên vẫn được giải phóng ra sao?
Bạn sẽ giải thích Error.stack có thể hỗ trợ điều tra sự cố như thế nào và vì sao không nên coi định dạng stack trace là giao diện dữ liệu ổn định?
Một callback bị gọi trong một lượt event loop khác và ném lỗi, vì sao try/catch đặt quanh lời gọi đăng ký callback có thể không bắt được lỗi phát sinh muộn?
Khi một Promise bị reject, cơ chế catch cho Promise khác gì với try/catch đồng bộ và cần đặt ranh giới xử lý lỗi tại đâu?
Nếu một hàm async gọi await trên Promise bị reject, bạn sẽ phân tích cách lỗi truyền lên caller và cách bắt lỗi phù hợp như thế nào?
Một ứng dụng bỏ qua rejected Promise ở tác vụ nền, bạn sẽ tổ chức ghi nhận và xử lý thất bại để không làm mất lỗi vận hành như thế nào?
Khi dùng optional chaining ở nhiều tầng của dữ liệu API rồi trả mặc định cho mọi giá trị thiếu, bạn sẽ xác định khi nào nên báo lỗi schema thay vì che lỗi như thế nào?
Một chương trình chạy ở strict mode ném TypeError khi ghi vào property không writable, bạn sẽ kiểm tra nguyên nhân và cân nhắc hợp đồng bất biến dữ liệu ra sao?
Trong ECMAScript modules, named export và default export khác nhau như thế nào ở cách công bố API và cách import từ một module khác?
Khi một module export let counter và cập nhật counter bên trong, module khác import counter sẽ quan sát thay đổi thế nào và có được gán lại binding import trực tiếp không?
Một module xuất nhiều hàm, caller import toàn bộ dưới dạng namespace object; bạn sẽ so sánh với named import về cách sử dụng và ranh giới API ra sao?
Vì sao biến được khai báo ở top level của một ECMAScript module không mặc nhiên trở thành property của global object như một số đoạn script cũ?
Một dự án tách file config.js, service.js và main.js nhưng dependency bị import vòng, bạn sẽ xác định rủi ro initialization và thiết kế lại ranh giới module như thế nào?
Khi hai module import lẫn nhau và một module đọc binding kia trước khi được khởi tạo, bạn sẽ giải thích lỗi temporal dead zone trong chu kỳ phụ thuộc như thế nào?
Một module thực thi thao tác đăng ký listener ngay tại top level, bạn sẽ phân tích side effect của import và cách tổ chức init/cleanup cho kiểm thử ra sao?
Khi cùng một module được import từ nhiều nơi trong cùng môi trường module loader, bạn sẽ mô tả quá trình đánh giá module và việc dùng chung state ở mức module như thế nào?
Bạn sẽ phân biệt static import với dynamic import() về thời điểm tải, cách xử lý kết quả và trường hợp chia nhỏ mã nguồn theo tính năng ra sao?
Một dynamic import() tải module không thành công do đường dẫn sai hoặc lỗi mạng, bạn sẽ thiết kế xử lý lỗi và trạng thái giao diện gọi module như thế nào?
Khi một file dùng export từ module khác để xây public API tập trung, re-export giúp gì và nguy cơ vòng phụ thuộc hoặc tên export trùng cần xem xét ra sao?
Một thư viện dự kiến chạy ở cả trình duyệt và Node.js, bạn sẽ kiểm tra khác biệt về đường dẫn import, cách resolve package và môi trường runtime như thế nào?
Khi dự án Node.js trộn CommonJS require với ECMAScript import/export, bạn sẽ đánh giá ranh giới tương thích và cấu hình package trước khi chuyển đổi ra sao?
Một ECMAScript module dùng top-level await trong quá trình khởi tạo, bạn sẽ phân tích tác động đến các module phụ thuộc và thời gian khởi động ứng dụng như thế nào?
Bạn sẽ xây bộ kiểm thử ra sao để phát hiện lỗi do thứ tự import, shared module state và side effect giữa các bài test?
Một nhóm chỉ dựa vào tree shaking để chắc rằng import sẽ không thực thi mã phụ ngoài ý muốn, bạn sẽ giải thích giới hạn của công cụ build và ý nghĩa side effect của module ra sao?
