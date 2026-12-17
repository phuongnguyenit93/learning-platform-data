Một đoạn JavaScript gọi hàm khai báo trước vị trí định nghĩa vẫn chạy, nhưng gọi biểu thức hàm gán cho const trước dòng khai báo lại lỗi, bạn giải thích các giai đoạn tạo execution context và khởi tạo binding như thế nào?
Một module đọc biến let trước dòng khai báo trong cùng khối và gặp ReferenceError dù có biến cùng tên ở phạm vi ngoài, bạn phân tích lexical environment và temporal dead zone ra sao?
Trong một hàm, khai báo var trùng với tên biến ở phạm vi ngoài khiến phép đọc trước dòng gán nhận undefined thay vì giá trị bên ngoài, bạn lần theo quá trình phân giải identifier như thế nào?
Một biểu thức typeof cho tên chưa hề được khai báo hoạt động, nhưng typeof cho biến lexical chưa khởi tạo lại ném lỗi, bạn giải thích khác biệt hai trạng thái ràng buộc như thế nào?
Một thư viện thực thi dưới chế độ strict nhận lỗi khi gán cho một định danh chưa khai báo, trong khi một đoạn mã cũ trước đó tạo biến toàn cục ngầm, bạn xác định cơ chế và tác động lên phạm vi toàn cục ra sao?
Mã chạy như classic script gắn var vào đối tượng toàn cục nhưng khi chuyển sang ES module không còn thấy thuộc tính đó, bạn phân biệt phạm vi module với global environment như thế nào?
Một ứng dụng được ghép nhiều script và các khai báo top-level let cùng tên làm phát sinh lỗi khi nạp trang, bạn phân tích phạm vi lexical toàn cục và cách tách module ra sao?
Một hàm đệ quy gọi sâu khiến trình duyệt báo vượt ngưỡng call stack, bạn mô tả các execution context đang tồn tại và xác định hướng chuyển thuật toán để tránh giữ stack quá sâu như thế nào?
Một hàm gọi callback đồng bộ trong lúc còn đang tạo dữ liệu trung gian, khiến callback đọc trạng thái chưa hoàn tất, bạn phân tích thứ tự thực thi và cách xác định điểm công bố trạng thái hợp lệ ra sao?
Một chương trình dùng eval để tạo biến rồi mong biến đó xuất hiện tại phạm vi bao ngoài, nhưng kết quả khác giữa strict mode và non-strict mode, bạn phân tích biến thể môi trường thực thi và rủi ro của thiết kế này như thế nào?
Một hàm có tham số mặc định tham chiếu tới biến được khai báo trong thân hàm và gặp ReferenceError, bạn phân biệt môi trường khởi tạo tham số với môi trường thân hàm như thế nào?
Một hàm có tham số mặc định là một hàm đóng trên tham số khác, nhưng khi sửa biến trong thân hàm kết quả callback không như mong đợi, bạn lần theo binding mà closure thực sự giữ như thế nào?
Một ứng dụng dùng vòng lặp for với var để đăng ký nhiều callback, đến khi callback chạy thì tất cả đều đọc cùng chỉ số cuối, bạn giải thích phạm vi biến và lựa chọn per-iteration binding như thế nào?
Một vòng for dùng let tạo callback cho mỗi phần tử và kết quả giữ chỉ số riêng, bạn phân tích cách tạo môi trường từ vựng theo từng lượt và trường hợp nào vẫn chia sẻ object được capture ra sao?
Một factory function trả hai closure cùng đọc và sửa một biến private, nhưng bên gọi cho rằng mỗi closure sở hữu bản sao riêng, bạn mô tả cách hai closure dùng chung lexical binding như thế nào?
Một counter được tạo từ cùng factory function hai lần và đôi lúc bị nhầm trạng thái giữa các instance vì có biến đặt ngoài factory, bạn xác định ranh giới dữ liệu dùng chung và dữ liệu riêng cho mỗi closure ra sao?
Một callback lưu biến options rồi chạy sau khi object options bị sửa thuộc tính ở nơi khác, bạn phân biệt capture binding với snapshot giá trị và thiết kế dữ liệu bất biến như thế nào?
Một helper trả về closure chỉ dùng một thuộc tính nhỏ của object cấu hình lớn nhưng object vẫn bị giữ trong bộ nhớ, bạn xác định chuỗi tham chiếu và cách giảm retained state như thế nào?
Một handler tạo closure bắt node DOM rồi đăng ký vào event bus có vòng đời toàn ứng dụng, khi xóa node khỏi tài liệu bộ nhớ vẫn tăng, bạn thiết kế hủy đăng ký và kiểm tra retaining path như thế nào?
Một vòng lặp tạo hàng nghìn closure trong mỗi lượt render của ứng dụng, bạn xác định khi nào việc tạo hàm thực sự gây chi phí và khi nào nguồn vấn đề là các tham chiếu được giữ lại ra sao?
Một hàm trả callback dùng biến let rồi thay biến đó bằng object khác sau khi callback đã được tạo, bạn phân tích callback đọc binding hiện thời hay giá trị tại lúc tạo như thế nào?
Một tính năng lưu callback trong cache toàn cục để tránh tạo lại hàm nhưng callback giữ tham chiếu đến dữ liệu phiên trước, bạn thiết kế khóa cache và quy tắc làm hết hạn closure ra sao?
Một closure lưu biến đếm trong module và được dùng bởi nhiều tab giao diện trong cùng realm, bạn phân tích vì sao các nơi gọi có thể thấy cùng trạng thái và cách phân vùng dữ liệu thế nào?
Một hàm nhận callback từ bên ngoài rồi bọc bằng closure có thêm quyền truy cập dữ liệu nội bộ, bạn xác định nguy cơ rò rỉ năng lực và giới hạn dữ liệu đưa vào phạm vi closure ra sao?
Một đoạn mã khai báo hàm bên trong khối if rồi có hành vi khác giữa môi trường script cũ và ES module strict, bạn xác định ảnh hưởng của chế độ thực thi và cách viết ít phụ thuộc môi trường như thế nào?
Một hàm thường được gọi như phương thức object nên this trỏ đúng object, nhưng khi tách phương thức ra biến rồi gọi độc lập thì this thay đổi, bạn xác định quy tắc call-site binding như thế nào?
Một phương thức object được truyền trực tiếp cho setTimeout rồi đọc this bị sai, bạn phân tích cơ chế gọi callback của môi trường và các cách duy trì đối tượng nhận như thế nào?
Một callback dùng arrow function bên trong method để đọc this của instance, bạn giải thích cách arrow function chọn this theo lexical scope và giới hạn của kỹ thuật này ra sao?
Một arrow function được đặt làm thuộc tính trực tiếp trong object literal và nhóm phát triển tin rằng this tự trỏ về object đó, bạn xác định giá trị this từ nơi khai báo và cách kiểm tra như thế nào?
Một lớp gắn arrow function làm instance field cho từng object để tự bind this, nhưng lượng instance rất lớn làm bộ nhớ tăng, bạn đánh giá trade-off với method trên prototype và thao tác bind khi cần ra sao?
Một method dùng call để chọn this mới nhưng có tham số null và kết quả khác khi strict mode bật, bạn giải thích cách xác định this của hàm thường trong các chế độ như thế nào?
Một callback đã được bind với object A nhưng bên gọi cố dùng call để thay this thành object B và không thành công, bạn phân tích đặc tính của bound function và lựa chọn giao diện khác ra sao?
Một hàm được gọi bằng new dù trước đó đã bind this vào object khác, bạn xác định quy tắc ưu tiên của phép gọi constructor so với explicit binding như thế nào?
Một constructor thường được gọi thiếu new, trong strict mode this không phải instance dự kiến, bạn lựa chọn cách xây lớp hoặc factory để tránh phụ thuộc cách gọi như thế nào?
Một phương thức đối tượng dùng super để gọi triển khai cha rồi được chép sang object khác, khiến hành vi truy cập super không thay đổi như kỳ vọng, bạn phân tích home object của method như thế nào?
Một class con gọi this trước super trong constructor rồi gặp ReferenceError, bạn xác định quy tắc khởi tạo instance kế thừa và thời điểm được phép dùng this như thế nào?
Một callback dùng hàm thường trong một event listener DOM và cho rằng this luôn là object chứa hàm ban đầu, bạn phân biệt event.currentTarget, this và lexical capture như thế nào?
Một phương thức của object được gọi bằng optional chaining sau khi tách thành biến, kết quả this khác phép gọi trực tiếp trên object, bạn phân tích ảnh hưởng của biểu thức gọi và cách kiểm chứng như thế nào?
Một method gắn private field của class được truyền làm callback cho đối tượng khác và ném lỗi khi đọc private field, bạn xác định yêu cầu brand của receiver và cách bảo toàn ngữ cảnh gọi ra sao?
Một hàm trong object được định nghĩa bằng cú pháp method shorthand rồi dùng làm callback ở nơi khác, bạn kiểm tra sự khác nhau giữa vị trí định nghĩa và cách gọi quyết định this ra sao?
Một ứng dụng dùng Proxy làm wrapper đối tượng rồi gọi method có kiểm tra danh tính this, dẫn đến method không còn hoạt động, bạn xác định vai trò receiver và hạn chế của Proxy đối với method nhạy cảm danh tính như thế nào?
Một thư viện kế thừa sử dụng constructor function và gán đối tượng mới vào prototype, khiến thuộc tính constructor trên instance không còn như kỳ vọng, bạn xác định chuỗi prototype và cách duy trì metadata như thế nào?
Một object được tạo bằng Object.create với prototype tùy chỉnh, nhưng một thuộc tính đọc được qua object không xuất hiện trong Object.keys, bạn phân biệt sở hữu thuộc tính và khả năng enumerable như thế nào?
Một object có thuộc tính own với giá trị undefined và một object khác không có thuộc tính đó, nhưng phép đọc trả cùng kết quả, bạn thiết kế cách kiểm tra sự tồn tại của thuộc tính như thế nào?
Một chương trình dùng toán tử in để kiểm tra quyền của object và vô tình nhận cả thuộc tính kế thừa từ prototype, bạn phân biệt kiểm tra thuộc tính riêng với tra cứu dọc chuỗi prototype ra sao?
Một cấu hình được trộn từ dữ liệu không tin cậy có khóa giống thuộc tính kế thừa, làm phép kiểm tra thuộc tính hoạt động khác dự kiến, bạn lựa chọn cấu trúc dữ liệu và kiểm tra own property như thế nào?
Một object tự định nghĩa thuộc tính có tên hasOwnProperty rồi mã gọi obj.hasOwnProperty bị lỗi, bạn xác định cách kiểm tra thuộc tính sở hữu không phụ thuộc method của object như thế nào?
Một lớp bổ sung method lên prototype sau khi nhiều instance đã được tạo, các instance cũ cũng gọi được method mới, bạn giải thích cơ chế lookup và hệ quả khi sửa prototype dùng chung ra sao?
Một ứng dụng dùng Object.setPrototypeOf để thay prototype cho nhiều object sau khởi tạo và hiệu năng truy cập thuộc tính suy giảm, bạn đánh giá chi phí thay đổi cấu trúc object và lựa chọn thiết kế khác như thế nào?
Một class con kế thừa method qua extends nhưng một object cùng tên method được đặt trực tiếp trên instance, bạn phân tích thứ tự tìm thuộc tính và thời điểm method prototype bị che khuất như thế nào?
Một object có getter tạo request mỗi lần được đọc, khiến thao tác log hoặc serialize vô tình phát sinh hiệu ứng phụ, bạn xác định nguyên tắc thiết kế accessor và cách kiểm tra descriptor ra sao?
Một thuộc tính được định nghĩa bằng Object.defineProperty nhưng không truyền enumerable, writable hay configurable, khiến vòng lặp và phép gán khác kỳ vọng, bạn phân tích các giá trị descriptor mặc định như thế nào?
Một developer muốn ngăn gán lại thuộc tính nhưng vẫn cho phép thay đổi các trường bên trong object mà thuộc tính trỏ tới, bạn phân biệt tính writable của property với tính bất biến của object lồng bên trong ra sao?
Một object sử dụng accessor property có setter để kiểm tra dữ liệu, nhưng mã chuyển object thành bản sao qua spread làm mất hành vi setter, bạn xác định spread sao chép những gì so với property descriptor như thế nào?
Một object có thuộc tính non-enumerable chứa metadata, khi dùng Object.assign để tạo bản sao thì metadata mất, bạn xác định cách sao chép thuộc tính theo đúng descriptor và yêu cầu sở hữu như thế nào?
Một object chứa khóa Symbol để lưu trạng thái nội bộ, nhưng Object.keys không liệt kê được khóa này, bạn chọn cách kiểm tra các nhóm khóa bằng Reflect.ownKeys và API liên quan ra sao?
Một object có một thuộc tính không configurable rồi có thao tác delete trong strict mode dẫn đến lỗi, bạn phân tích các ràng buộc descriptor và ý nghĩa của kết quả thao tác xóa như thế nào?
Một object bị Object.freeze nhưng trường address là object con vẫn sửa được, bạn giải thích shallow freeze và thiết kế chính sách bất biến dữ liệu nhiều cấp ra sao?
Một ứng dụng dùng Object.seal rồi cố thêm thuộc tính mới, trong khi vẫn muốn sửa giá trị thuộc tính hiện có, bạn phân biệt preventExtensions, seal và freeze theo mục tiêu nào?
Một object có prototype chứa getter cùng tên thuộc tính, phép gán vào instance không tạo own property như mong đợi, bạn phân tích quy tắc [[Set]] và vai trò của receiver ra sao?
Một getter trên prototype truy cập this.id, khi đọc qua object con kết quả dùng id của object con, bạn giải thích cách xác định receiver trong chuỗi tra cứu thuộc tính như thế nào?
Một thư viện dùng Object.create(null) làm từ điển khóa người dùng, nhưng các tiện ích gọi toString trực tiếp trên từ điển bị lỗi, bạn cân nhắc ưu nhược điểm của null-prototype object so với Map như thế nào?
Một ứng dụng muốn giữ quyền truy cập method của lớp nhưng clone instance bằng JSON parse/stringify làm mất prototype, bạn xác định phần dữ liệu và hành vi cần được khôi phục như thế nào?
Một object có private field của class, nhưng khi lấy prototype của object khác rồi gắn cùng method thì truy cập private field thất bại, bạn phân biệt chuỗi prototype với private brand của instance ra sao?
Một component quản lý cấu hình dùng Proxy để ghi log mọi phép đọc property, nhưng trường hợp đọc qua optional chaining hoặc destructuring không xuất hiện như dự kiến, bạn thiết kế phép thử các con đường truy cập thuộc tính như thế nào?
Một lớp có getter trên prototype bị Proxy bao ngoài, và handler get dùng target[property] khiến this trong getter khác với đối tượng nhận proxy, bạn xác định vai trò của Reflect.get và receiver như thế nào?
Một Proxy handler trả true cho phép set dù target có thuộc tính dữ liệu non-writable, non-configurable với giá trị khác, bạn xác định invariant bị vi phạm và cách xử lý thao tác không thành công ra sao?
Một Proxy handler trả danh sách khóa không chứa thuộc tính non-configurable của target, khiến Reflect.ownKeys(proxy) ném TypeError, bạn mô tả nguyên tắc toàn vẹn của các trap như thế nào?
Một Proxy có trap ownKeys trả khóa trùng nhau hoặc khóa không hợp lệ, bạn kiểm tra kiểu, tính duy nhất và invariant của danh sách khóa như thế nào?
Một Proxy của target đã preventExtensions cố công bố thêm khóa ảo mà target không có, bạn phân tích hạn chế của ownKeys và getOwnPropertyDescriptor khi object không mở rộng được ra sao?
Một Proxy handler getOwnPropertyDescriptor trả descriptor cho thuộc tính mới với configurable false trong khi target chưa có thuộc tính, bạn xác định invariant và chiến lược mô hình hóa thuộc tính ảo an toàn như thế nào?
Một Proxy có trap has cố giấu một thuộc tính non-configurable khỏi toán tử in, bạn xác định giới hạn của thao tác che giấu thuộc tính và quy tắc phản hồi như thế nào?
Một thư viện áp dụng Proxy để chặn xóa thuộc tính bắt buộc, nhưng deleteProperty trap báo thành công với target non-configurable, bạn đánh giá quy tắc thông báo kết quả và bảo toàn invariant như thế nào?
Một Proxy dùng set trap để xác thực giá trị nhưng chỉ trả undefined dù đã cập nhật target, trong strict mode phép gán lại ném TypeError, bạn phân tích hợp đồng giá trị trả về của trap như thế nào?
Một ứng dụng muốn ghi nhật ký lời gọi hàm thông qua Proxy apply trap, bạn xác định cách giữ thisArg, argumentsList và các hiệu ứng phụ khi chuyển tiếp bằng Reflect.apply như thế nào?
Một Proxy bọc constructor để ghi nhận số instance, nhưng construct trap trả giá trị nguyên khiến lời gọi new thất bại, bạn xác định kết quả hợp lệ của trap và cách giữ prototype của instance ra sao?
Một Proxy bao Map rồi code gọi mapProxy.get(key) bị lỗi internal slot, bạn giải thích giới hạn của Proxy thông thường với built-in có kiểm tra receiver và cách thiết kế facade như thế nào?
Một Proxy bao Date rồi code gọi method lấy thời gian bị lỗi incompatible receiver, bạn xác định vì sao chuyển tiếp thuộc tính chưa đủ để bảo đảm tương thích method nội tại như thế nào?
Một class có private field được bao Proxy, gọi method qua Proxy làm thao tác đọc field thất bại, bạn giải thích sự khác nhau giữa proxy và target đối với kiểm tra private brand như thế nào?
Một validator dùng Proxy set để kiểm tra mọi lần thay đổi object, nhưng mã khác sửa object target trực tiếp làm bỏ qua kiểm tra, bạn xác định ranh giới bảo đảm mà Proxy thực sự cung cấp như thế nào?
Một Proxy chỉ ghi log get và set nhưng chương trình dùng Object.defineProperty để thay dữ liệu, bạn thiết kế các trap cần quan sát và thử nghiệm theo nhóm thao tác phản chiếu như thế nào?
Một Proxy handler sử dụng Reflect.set với receiver không phù hợp rồi gọi lại trap của chính proxy nhiều lần, bạn xác định đường chuyển tiếp và nguy cơ đệ quy vô hạn như thế nào?
Một ứng dụng tạo Proxy cho mỗi dòng trong danh sách và mỗi Proxy giữ closure tham chiếu đến toàn bộ bảng, khiến bộ nhớ tăng sau khi xóa dòng, bạn phân tích vòng đời proxy, target và handler như thế nào?
Một thư viện cần quyết định có dùng Proxy hay property descriptor truyền thống để giám sát dữ liệu, bạn so sánh khả năng quan sát, invariant và chi phí vận hành ở các thao tác nào?
Một object quản lý nghiệp vụ tạo iterable tùy biến nhưng for...of báo không thể lặp, bạn xác định hợp đồng của Symbol.iterator và iterator trả về như thế nào?
Một iterable tự định nghĩa có phương thức next trả object thiếu done khi đã hết dữ liệu, khiến vòng lặp tiếp tục không mong muốn, bạn thiết kế trạng thái kết thúc theo iterator protocol như thế nào?
Một iterator phát từng trang kết quả nhưng giữ kết nối database, khi consumer dùng break giữa vòng lặp kết nối không được đóng, bạn thiết kế iterator.return và quy tắc cleanup khi kết thúc sớm như thế nào?
Một generator dùng try/finally để dọn tài nguyên nhưng consumer gọi next một lần rồi bỏ object mà không đóng iterator, bạn phân biệt bảo đảm dọn khi close tường minh với hành vi garbage collection ra sao?
Một hàm generator trả về object iterator một lần nhưng nhóm phát triển giữ cùng iterator cho hai lượt duyệt, khiến lượt sau không có dữ liệu, bạn phân biệt iterable tái sử dụng được với iterator tiêu thụ một lần như thế nào?
Một bộ sưu tập muốn hỗ trợ nhiều vòng for...of độc lập mà không chia sẻ vị trí hiện tại, bạn thiết kế Symbol.iterator tạo iterator mới theo mỗi lượt gọi như thế nào?
Một generator dùng yield* chuyển tiếp iterator con nhưng cần nhận giá trị trả về cuối cùng của iterator con, bạn phân biệt giá trị yield với giá trị return trong giao thức generator ra sao?
Một generator nhận giá trị từ lần gọi next tiếp theo để điều chỉnh phép tính nhưng kết quả của next đầu tiên không như kỳ vọng, bạn phân tích trình tự pause/resume và vai trò của giá trị đưa vào như thế nào?
Một generator xử lý ngoại lệ bằng try/catch quanh yield nhưng consumer dùng iterator.throw để báo lỗi, bạn mô tả cách ngoại lệ đi vào generator và những điều kiện tiếp tục lặp như thế nào?
Một collection thay đổi nội dung khi đang được duyệt bằng iterator tùy biến, khiến phần tử bị bỏ qua hoặc lặp, bạn xác định chính sách snapshot, fail-fast hoặc live iteration như thế nào?
Một iterable dùng getter cho Symbol.iterator và getter có side effect, khi dùng spread và destructuring số lần gọi khác mong đợi, bạn thiết kế kiểm thử đường lặp và tác động phụ như thế nào?
Một async generator phát sự kiện mạng qua for await...of nhưng consumer thoát sớm khi nhận đủ dữ liệu, bạn thiết kế finally, hủy yêu cầu và chính sách đóng tài nguyên như thế nào?
Một async iterable trả Promise trong next nhưng không thực hiện dừng hợp tác khi người dùng hủy thao tác, bạn bổ sung tín hiệu hủy và điều kiện dừng của nguồn dữ liệu như thế nào?
Một API muốn cho phép duyệt cả iterable đồng bộ và bất đồng bộ, bạn kiểm tra cơ chế for await...of lấy async iterator hoặc bọc sync iterator và hệ quả khi giá trị là Promise như thế nào?
Một async generator bắt lỗi từ API rồi nuốt lỗi và kết thúc bình thường, khiến consumer coi dữ liệu thiếu là kết quả hoàn chỉnh, bạn thiết kế hợp đồng lan truyền lỗi và trạng thái kết thúc như thế nào?
Một luồng xử lý duyệt iterable vô hạn nhưng muốn giới hạn tối đa một nghìn phần tử, bạn tổ chức điều kiện break và cleanup nguồn lặp để tránh giữ tài nguyên như thế nào?
Một ứng dụng cần biến object chứa dữ liệu phân cấp thành iterable, nhưng có tham chiếu vòng trong đồ thị, bạn thiết kế quy tắc duyệt và phát hiện chu trình thế nào?
Một iterator tùy biến phát cặp key-value nhưng dữ liệu nguồn thay đổi ngay giữa lượt duyệt, bạn xác định tính ổn định thứ tự và chính sách xử lý bản ghi mới như thế nào?
Một chương trình sử dụng destructuring để lấy hai phần tử đầu của iterable có tài nguyên, bạn xác định điều kiện gọi return cho iterator chưa duyệt hết và phép thử cần thực hiện ra sao?
Một ứng dụng dùng Promise chain để gọi callback sau khi hàm hiện tại kết thúc nhưng log cho thấy microtask chạy trước timer đã đặt, bạn phân tích event loop, task queue và microtask checkpoint như thế nào?
Một hàm async trả Promise nhưng đoạn code gọi nó trong try/catch mà không await nên lỗi bị bỏ sót, bạn thiết kế cách quan sát rejection và thời điểm lan truyền ngoại lệ như thế nào?
Một chuỗi microtask tự lên lịch thêm microtask liên tục làm timer và thao tác hiển thị chậm, bạn xác định cơ chế starvation và cách chia công việc để nhường event loop như thế nào?
Một request được hủy bằng AbortController nhưng callback xử lý dữ liệu của Promise đã hoàn tất vẫn cập nhật giao diện, bạn xác định quyền sở hữu kết quả và cách kiểm tra trạng thái hủy ra sao?
Một trang web cài listener lên một node DOM rồi gỡ node khỏi tài liệu nhưng không gỡ listener được giữ trong registry, bạn thiết kế quy trình tháo listener và phân tích retaining path như thế nào?
Một ứng dụng dùng setInterval trong component và tạo interval mới mỗi lần mở màn hình mà không dừng cái cũ, bạn xác định nguồn giữ callback và quy trình dọn khi unmount ra sao?
Một thư viện tạo cache Map với key là object của request cũ, nhưng cache không có chính sách giới hạn, khiến heap tăng dần sau nhiều giờ, bạn lựa chọn eviction hoặc WeakMap theo mục tiêu tra cứu như thế nào?
Một nhóm thay Map bằng WeakMap để tránh rò rỉ nhưng sau đó muốn liệt kê tất cả khóa để hiển thị bảng quản trị, bạn phân biệt tính chất weak keys với nhu cầu enumeration và thiết kế lại dữ liệu ra sao?
Một hàm đăng ký listener qua closure giữ reference tới object phiên lớn, rồi callback được lưu trong biến global, bạn xác định đường giữ sống object và cách giảm capture không cần thiết như thế nào?
Một ứng dụng có WeakRef đến object rồi mong deref luôn trả được object cho tới khi tự gọi cleanup, bạn phân tích tính không xác định của garbage collection và cách tránh phụ thuộc WeakRef cho nghiệp vụ ra sao?
Một hệ thống dùng FinalizationRegistry để đóng kết nối quan trọng nhưng đôi lúc callback dọn dẹp không chạy trước khi tiến trình thoát, bạn xác định giới hạn của finalizer và cơ chế close tường minh như thế nào?
Một cache lớn chứa WeakRef và thỉnh thoảng deref trả undefined ngay khi code cần dữ liệu, bạn thiết kế logic nạp lại hoặc quản lý sở hữu rõ ràng mà không coi GC là tín hiệu nghiệp vụ ra sao?
Một tính năng giữ nhiều bản sao closure trong event emitter và quên gỡ theo cùng reference lúc hủy đăng ký, bạn xác định cách lưu hàm handler ổn định để remove listener chính xác như thế nào?
Một ứng dụng dùng bound function mỗi lần gọi addEventListener rồi tạo bound function khác khi removeEventListener, khiến listener cũ còn tồn tại, bạn phân tích danh tính hàm và cách dọn dẹp ra sao?
Một đối tượng xử lý tài liệu được lưu trong registry toàn cục để debug, dù tài liệu đã đóng vẫn bị giữ lại, bạn xác định root reference và chính sách xóa registry ở thời điểm nào?
Một thư viện dùng Proxy để theo dõi object và lưu cả target lẫn proxy trong Set toàn cục, khiến vùng nhớ cũ không được thu hồi, bạn xác định đường giữ tham chiếu và phương án giám sát không sở hữu đối tượng ra sao?
Một tính năng memoization giữ kết quả tính toán của mọi tham số từng gặp trong một Map không giới hạn, bạn thiết kế chính sách bộ nhớ và cách đo hit-rate so với dung lượng cache ra sao?
Một ứng dụng bị tăng bộ nhớ khi chuyển route, bạn dùng heap snapshot trước và sau các chu kỳ mở-đóng để phân biệt object thật sự rò rỉ với object chưa được garbage collect như thế nào?
Trong DevTools, đối tượng đã rời DOM vẫn xuất hiện dưới nhóm detached elements, bạn lần theo retaining path và xác định listener, closure hay cache đang giữ nó như thế nào?
Một hệ thống có heap usage tăng đều rồi giảm sau mỗi lần GC nhưng RSS của tiến trình ít giảm, bạn phân biệt live object, bộ nhớ đã được allocator giữ và rò rỉ thực sự ra sao?
Một ứng dụng Node.js bị tràn heap sau nhiều ngày vì các callback pending trong hàng đợi giữ payload lớn, bạn thiết kế giới hạn hàng đợi, timeout và giải phóng reference như thế nào?
Một đoạn mã tạo reference vòng giữa hai object rồi được cho là chắc chắn gây leak dù không object nào còn reachable, bạn giải thích reachability và lý do chu trình đơn thuần không đủ gây rò rỉ như thế nào?
Một ứng dụng cố tránh mọi closure vì lo rò rỉ bộ nhớ, bạn xác định tiêu chí phân tích thời gian sống của môi trường lexical và dữ liệu được capture dựa trên bằng chứng nào?
Một lỗi ReferenceError chỉ xảy ra khi nhánh cấu hình được bật và truy cập tên biến không tồn tại, bạn tổ chức phép kiểm tra tĩnh, test nhánh và logging ngữ cảnh để tìm lỗi như thế nào?
Một chương trình bắt ReferenceError từ đoạn mã tự viết rồi trả giá trị mặc định, khiến lỗi lập trình bị coi như dữ liệu người dùng thiếu, bạn phân biệt lỗi tham chiếu với tình huống hợp lệ cần xử lý như thế nào?
Một đoạn code phân biệt sai ReferenceError với TypeError khi đọc thuộc tính của biến có giá trị undefined, bạn xác định đối tượng nào được tra cứu trước và bước nào tạo ra từng loại lỗi như thế nào?
Một phép destructuring lồng nhau trên đối tượng có trường bị thiếu gây lỗi khi giải cấu trúc, bạn thiết kế giá trị mặc định và hợp đồng cấu trúc đầu vào để tránh che giấu dữ liệu sai ra sao?
Một hàm truy cập trường tùy chọn bằng optional chaining nhưng sau đó vẫn dùng kết quả như object bắt buộc, gây lỗi ở bước kế tiếp, bạn xác định ranh giới kiểm tra nullish và nơi cần validation như thế nào?
Một chương trình dùng nullish coalescing để giữ giá trị 0 và false hợp lệ nhưng mã cũ dùng toán tử || làm thay bằng mặc định, bạn xây ca kiểm thử các giá trị falsy và thiết kế hợp đồng dữ liệu ra sao?
Một thư viện dựa vào prototype và descriptor động nên khi đổi một thuộc tính từ getter sang data property thì ghi log không còn xảy ra, bạn thiết kế phép kiểm tra hình dạng object và quan sát side effect như thế nào?
Một bộ debug chỉ ghi tên biến khi lỗi ReferenceError nhưng cùng tên có thể thuộc nhiều lexical scope, bạn xác định phương pháp tái hiện và lần theo execution context để tìm binding sai như thế nào?
Một ứng dụng cần bọc dữ liệu người dùng bằng Proxy để kiểm tra gán thuộc tính và đồng thời dùng iterator tùy biến, bạn thiết kế kiểm thử phối hợp Reflect, Symbol.iterator và thuộc tính kế thừa để giữ invariant như thế nào?
Một nhóm tối ưu hiệu năng JS bằng cách đổi mọi object sang Proxy để quan sát truy cập, nhưng ứng dụng chậm dù số lượng dữ liệu không đổi, bạn thiết kế benchmark phân biệt chi phí trap, getter và lookup prototype như thế nào?
Một thư viện công bố API cho object có closure, getter và iterator được nhiều module dùng chung, bạn lập ma trận kiểm thử ranh giới this, lifetime, exception và cleanup khi consumer dùng sai giao thức như thế nào?
Khi rà soát một ứng dụng JavaScript có hiện tượng callback sai this và bộ nhớ tăng sau mỗi lần mở trang, bạn thiết kế quy trình đo, tái hiện và phân loại nguyên nhân giữa binding, closure và reference retention như thế nào?
