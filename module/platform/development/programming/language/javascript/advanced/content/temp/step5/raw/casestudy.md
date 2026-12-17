Một ứng dụng thương mại điện tử khai báo biến cấu hình bằng let trong module ES, nhưng một script cũ đọc biến đó qua window và nhận undefined; nhóm chưa phân biệt global lexical binding với thuộc tính của global object.
Một trang dùng nhiều file script cổ điển và khai báo var cùng tên ở hai nơi; sau khi thay đổi thứ tự tải, một hàm tiện ích đọc cấu hình của thư viện khác khiến lỗi chỉ xuất hiện ở bản production.
Một developer gọi hàm được khai báo theo function declaration trước vị trí định nghĩa và thấy chạy được, nhưng sau refactor sang const chứa arrow function thì mã gặp lỗi khởi tạo sớm trong cùng scope.
Một module xây công cụ validation có biến let tên status bên ngoài và biến cùng tên trong nhánh if; một biểu thức đọc status trước dòng khai báo bên trong nhánh gây ReferenceError dù biến ngoài đã có giá trị.
Một chương trình dùng typeof để kiểm tra tên chưa khai báo thì không lỗi, nhưng khi thêm lexical declaration cùng tên ở phía sau trong block, phép kiểm tra trước đó lại vướng temporal dead zone.
Một ứng dụng đóng gói một hàm parse trong IIFE để tránh lộ tên toàn cục, nhưng plugin cũ dựa vào window.parse để gọi; việc thay đổi execution context làm giao thức tích hợp ngừng hoạt động.
Một trình xử lý đơn hàng gọi một hàm lồng nhau trước khi gán biến được khai báo bằng var; hàm nhìn thấy undefined thay vì dữ liệu từ API và ghi một bản log sai mà không ném exception.
Một trang có hàm khởi tạo tạo một closure giữ mã tenant, sau đó tenant được đổi trong phiên; callback vẫn dùng mã tenant lúc tạo và gọi API vào tổ chức cũ.
Một dashboard tạo hàng nghìn callback trong vòng lặp dùng var cho biến chỉ số, rồi chạy callback sau khi vòng lặp kết thúc; tất cả callback truy cập cùng giá trị chỉ số cuối.
Một nhóm chuyển vòng lặp var sang let rồi thấy callback gắn với từng hàng hoạt động khác; họ cần phân tích khi nào mỗi vòng lặp có lexical environment riêng và khi nào chỉ một binding được dùng chung.
Một bộ lọc báo cáo có hàm bên trong đọc searchTerm từ scope ngoài; khi người dùng cập nhật searchTerm trước lúc hàm chạy, kết quả thay đổi so với giả định callback đã chụp giá trị ban đầu.
Một module tạo bộ đếm qua closure và trả hai hàm increment, getCount; nhóm thử tạo nhiều instance rồi nhận thấy trạng thái chỉ độc lập khi mỗi instance được tạo bởi lời gọi factory riêng.
Một ứng dụng dùng closure để giấu khóa cấu hình trong biến local nhưng sau đó xuất hàm có thể đọc khóa ấy; nhóm bảo mật nhầm rằng biến ngoài scope sẽ tự biến mất khi factory đã return.
Một form đăng ký dùng debounce bằng closure giữ timer ID, nhưng component được mount nhiều lần và timer từ instance trước tiếp tục gửi request sau khi giao diện đã chuyển trang.
Một thư viện cache tạo closure nắm giữ Map với dữ liệu khách hàng, rồi gán closure vào singleton; kể cả khi toàn bộ trang con bị unmount, dữ liệu vẫn reachable và bộ nhớ không giảm.
Một hệ thống nhận callback xử lý giao dịch và tạo closure giữ nguyên object request kích thước lớn; callback được lưu trong queue hàng giờ dù chỉ cần một mã định danh nhỏ.
Một ứng dụng tạo hai closure từ cùng một execution context, một hàm sửa biến counter và hàm kia đọc biến đó; nhóm tưởng mỗi closure có bản sao riêng nên báo cáo trạng thái sai.
Một developer tái sử dụng cùng closure cho nhiều user session và lưu trạng thái xác thực trong biến bị capture; request của người dùng khác nhìn thấy thông tin của phiên trước.
Một bộ lập lịch gọi callback ở thời điểm sau và closure dùng một object cấu hình mutable; khi cấu hình được sửa giữa lúc lên lịch và lúc thực thi, nhiệm vụ chạy với điều kiện khác lúc đăng ký.
Một endpoint Node.js tạo hàm xử lý lỗi giữ reference tới response object của request; hàm đó vô tình được đăng ký vào event emitter sống lâu, khiến các response cũ không được thu hồi.
Một UI tạo closure bên trong render cho từng dòng dữ liệu, rồi lưu các callback vào registry mà không xóa khi đổi bộ lọc; heap snapshot cho thấy cây DOM cũ vẫn được giữ qua các closure.
Một người viết thư viện memoization lưu mọi cặp argument object và kết quả trong Map, nhưng không giới hạn kích thước; các object từng truyền vào tiếp tục sống vì bị giữ làm khóa.
Một thư viện dùng WeakMap làm cache gắn dữ liệu phụ với object key, rồi vô tình lưu chính các key đó trong một danh sách theo dõi mạnh; bộ nhớ vẫn tăng dù nghĩ rằng WeakMap đã ngăn leak.
Một factory tạo handler từ tham số options mặc định; một số caller truyền undefined và một số truyền null nên nhánh sử dụng giá trị mặc định chạy khác với kỳ vọng, ảnh hưởng closure được tạo.
Một hàm phân tích cú pháp khai báo biến cùng tên trong catch block và outer scope; sau khi đổi biến trong catch, tác giả dự đoán biến ngoài đã thay đổi nhưng thực tế hai binding khác nhau.
Một ứng dụng chạy mã của plugin bằng eval trực tiếp trong một hàm và phát hiện tên local có thể bị truy cập ngoài ý đồ; nhóm cần đánh giá ranh giới lexical scope và rủi ro môi trường thực thi.
Một công cụ phân tích mã sử dụng new Function để xây bộ lọc từ chuỗi, nhưng hàm sinh ra không nhìn thấy biến helper trong scope tạo ra nó như một closure bình thường.
Một trang triển khai module ES và kỳ vọng giá trị this tại top level là window; một plugin đọc thuộc tính từ this gặp undefined sau khi đổi định dạng đóng gói.
Một ứng dụng mix code strict và non-strict, trong đó hàm không khai báo biến khi gán và vô tình tạo thuộc tính toàn cục; sau khi thêm strict mode, đường xử lý đó ném ReferenceError.
Một thư viện sử dụng biến global để lưu requestId theo thao tác đang xử lý; hai lời gọi bất đồng bộ xen kẽ ghi đè requestId khiến log của các request bị gắn sai tương quan.
Một module dịch vụ tạo closure giữ một biến trạng thái loading và trả hàm trigger cho nhiều đối tượng; vì tất cả dùng cùng closure, thao tác trên một widget làm widget khác bị khóa.
Một hệ thống đăng ký hàng trăm listener trong một vòng khởi tạo và mỗi listener capture object cấu hình toàn phần; sau khi cập nhật cấu hình, bộ nhớ vẫn giữ cả những phiên bản cũ.
Một developer chuyển code từ function scope sang block scope trong nhánh switch nhưng khai báo const trùng tên ở hai case không có block riêng; build thất bại vì hai binding cùng lexical scope.
Một lớp quản lý worker tự tạo callback closure giữ this và truyền sang module bên ngoài; sau khi đóng worker, callback còn được lưu nên instance và dữ liệu liên quan không được GC thu hồi.
Một ứng dụng phân tích performance thấy nhiều closure nhỏ được tạo trên hot path, nhưng trước khi tối ưu nhóm chưa phân biệt chi phí tạo function object với chi phí giữ tham chiếu và lifetime dữ liệu.
Một component quản trị truyền trực tiếp method của object làm callback cho setTimeout, nhưng khi timer chạy thì this không còn là instance và thao tác đọc trạng thái báo lỗi dù method gọi trực tiếp vẫn đúng.
Một thư viện UI tạo object có method save rồi gán method vào biến cục bộ trước khi gọi; đường xử lý mất implicit receiver và giá trị this thay đổi so với lời gọi qua object.
Một ứng dụng bật strict mode trong module và gọi hàm thông thường như function độc lập; code cũ dựa vào this là global object gặp TypeError khi cố ghi dữ liệu vào thuộc tính.
Một hệ thống truyền method tính hóa đơn qua Array.map mà không truyền ngữ cảnh; callback truy cập this.taxRate không như khi gọi trên đối tượng nên tổng tiền bị tính sai.
Một nhóm dùng arrow function làm method trong object literal và kỳ vọng this tham chiếu tới chính object; khi đọc thuộc tính role, arrow dùng lexical this từ nơi định nghĩa gây kết quả bất thường.
Một class có field arrow handler để giữ this khi truyền cho event emitter, nhưng hàng nghìn instance tạo riêng từng function object; memory profiler cho thấy footprint tăng so với method trên prototype.
Một thư viện định dùng Function.prototype.bind cho handler click rồi gọi removeEventListener bằng method gốc; listener vẫn tồn tại vì hai function reference không trùng nhau.
Một lập trình viên gọi bind để cố thay this của một arrow function đã được tạo trong constructor; callback vẫn dùng lexical this và không nhận đối tượng mới như nhóm mong muốn.
Một hàm ghi log đã được bind với context A và được bind thêm với context B ở lớp adapter; log vẫn mang thông tin A vì ràng buộc this đầu tiên không bị thay thế theo kỳ vọng.
Một factory cho phép truyền object context vào callback bằng call, nhưng callback đôi khi là arrow function nên context đưa vào không được sử dụng, làm phân quyền theo tổ chức sai.
Một service sử dụng apply để truyền danh sách đối số lớn từ dữ liệu nhập vào; khi danh sách lên đến hàng trăm nghìn phần tử, lời gọi thất bại do giới hạn số arguments của engine.
Một module dùng call để mượn method từ object tương tự nhưng object đích thiếu một thuộc tính mà method trông cậy; bug chỉ xuất hiện trên một loại dữ liệu đặc biệt.
Một UI đăng ký handler bằng cách truyền object.method tới Promise.then; khi Promise resolve, callback không còn receiver ban đầu khiến hàm xử lý kết quả cập nhật nhầm state.
Một class controller có method async được truyền trực tiếp cho router framework; khi request tới, this không trỏ tới instance controller và hàm không truy cập được service phụ thuộc.
Một nhóm destructure method validate từ class instance để dùng trong form pipeline; method đọc this.rules nên thất bại sau khi tách dù việc destructure dữ liệu thường vẫn hợp lệ.
Một bộ kiểm thử gọi method của object qua optional chaining nhưng không tách khỏi object; khi refactor thành biến function riêng rồi gọi, this thay đổi và snapshot hành vi không còn giống trước.
Một API lưu callback arrow trong biến global và sau đó dùng call để đưa user object vào làm this; các lời gọi nhìn thấy cùng ngữ cảnh lexical ban đầu, gây lẫn metadata giữa phiên.
Một module định nghĩa getter dùng this để đọc field private từ class instance, nhưng getter được gọi qua một proxy khác receiver và truy cập private field báo lỗi.
Một class dùng phương thức kế thừa gọi super để đọc dữ liệu base, sau khi chuyển method sang một object khác bằng gán property thì super vẫn dựa trên home object của method ban đầu.
Một đối tượng cấu hình có getter trả về function thường dựa trên this, sau đó consumer gọi function trả ra ở nơi khác; context của getter và context của function kết quả bị nhầm lẫn.
Một hệ thống tạo class bằng cú pháp constructor function và quên từ khóa new ở một điểm gọi; strict mode làm this không có giá trị object như mong đợi và tạo lỗi khởi tạo.
Một factory kiểm tra new.target để phân biệt gọi bằng new và gọi thường, nhưng sau refactor hàm được bọc bởi Reflect.construct; nhánh phát hiện cách khởi tạo thay đổi.
Một constructor JavaScript trả về object thay thế sau khi dùng new, làm các field được gán lên this không xuất hiện trên giá trị cuối; client không hiểu vì sao object trả về khác instance ban đầu.
Một lớp kế thừa class cơ sở bắt đầu đọc this trong constructor trước khi gọi super; việc bổ sung một field mới tạo ReferenceError ngay trên đường khởi tạo derived instance.
Một thư viện plugin tạo subclass động rồi dùng Reflect.construct với newTarget khác để tạo instance; prototype của object nhận được khác định dạng mà code kiểm tra instanceof mong đợi.
Một component class dùng method không bind trong event handler của DOM; trong listener function thường, this trỏ tới phần tử phát sự kiện và không còn trỏ tới state của component.
Một framework tự gọi callback với một context do nó quyết định, nhưng nhóm thay callback sang arrow function; hành vi này khiến quy ước this của framework không còn được tôn trọng.
Một ứng dụng dùng forEach với thisArg để xử lý các item, rồi chuyển callback sang arrow function; tham số thisArg trở thành vô hiệu và callback tiếp tục truy cập scope cũ.
Một class chứa getter total được truy cập qua object proxy, nhưng getter sử dụng this để đọc thuộc tính khác; giá trị có thể thay đổi tùy receiver được Reflect.get truyền vào.
Một method được lấy bằng Reflect.get với receiver tùy chỉnh rồi gọi như function độc lập; người viết nhầm receiver của bước đọc property với this ở thời điểm thực sự gọi function.
Một hệ thống có nhiều overload mô phỏng bằng function nhận options, trong đó method bị chuyển qua Function.prototype.call với this khác; nhánh kiểm tra this.config sử dụng chính sách sai.
Một nhóm dùng event emitter đăng ký callback đã bind tới service singleton, nhưng khi service được thay thế lúc hot reload, callback vẫn giữ instance cũ và xử lý dữ liệu đã ngừng sử dụng.
Một lớp triển khai method trên prototype dùng chung giữa instance, nhưng một plugin ghi đè method riêng trên một instance; cách lấy method và this khi gọi tạo hành vi khác giữa các đối tượng.
Một API expose function constructor làm utility và cho phép gọi bằng new, nhưng code nội bộ dùng this để kiểm tra quyền; cách gọi khác nhau có thể tạo object mới thay vì thao tác trên context hiện có.
Một bộ kiểm thử gọi hàm xử lý có this bằng cách bọc trong arrow rồi assert kết quả, trong khi production truyền method reference trực tiếp; test pass nhưng không tái hiện lỗi mất binding thật.
Một ứng dụng dùng object thường làm bảng tra cứu thuộc tính tùy ý từ người dùng; khi một khóa trùng tên toString, phép kiểm tra tồn tại nhận method kế thừa thay vì bản ghi thật.
Một hệ thống dùng toán tử in để xác định trường permission có được người dùng gửi lên hay không; kết quả true vì thuộc tính nằm trên prototype, dù payload không có own property đó.
Một module chỉ dùng obj.hasOwnProperty để kiểm tra khóa do client cung cấp, nhưng client gửi một thuộc tính tên hasOwnProperty có giá trị chuỗi; phép gọi kiểm tra ném lỗi thay vì trả boolean.
Một thư viện lưu dictionary bằng Object.create(null) để loại prototype chain, rồi một formatter mặc định gọi toString lên dictionary và thất bại vì object không có method kế thừa đó.
Một đội xây cơ chế kế thừa bằng Object.create từ một object cấu hình có dữ liệu nhạy cảm; client đọc thuộc tính qua prototype dù họ tưởng chỉ các field tự khai báo được công khai.
Một plugin thêm method vào Array.prototype để tiện thao tác, khiến một vòng for...in ở module khác liệt kê cả method mới bên cạnh các index và xử lý dữ liệu sai.
Một ứng dụng dùng Object.keys để xuất cấu hình nhưng một vài field quan trọng được tạo bằng Object.defineProperty với enumerable false; tệp xuất thiếu dữ liệu dù truy cập trực tiếp vẫn hoạt động.
Một nhóm so sánh Object.getOwnPropertyNames với Object.keys để kiểm tra cấu hình và nhận số lượng trường khác nhau; các trường không enumerable gây sai giả định về cấu trúc object.
Một framework lưu metadata bằng Symbol key để tránh xung đột tên thuộc tính, nhưng utility chỉ dùng Object.keys để clone; metadata biến mất sau bước chuyển object.
Một module dùng Object.assign để nhân bản object có getter đọc dữ liệu từ API cache; thao tác copy khiến getter được thực thi và snapshot chỉ lưu giá trị tại thời điểm copy.
Một hệ thống clone object bằng spread syntax rồi kỳ vọng giữ getter, setter và cờ writable; object đích trở thành các data property thông thường và không còn cùng hành vi.
Một class dùng accessor property trên prototype để kiểm soát assignment, nhưng client định nghĩa own data property cùng tên; việc shadow property khiến validation trong setter không chạy.
Một thư viện định nghĩa field bằng Object.defineProperty mà bỏ các cờ thuộc tính; mặc định writable, enumerable, configurable là false, làm bản ghi không thể sửa hoặc xuất như dự kiến.
Một ứng dụng dùng Object.freeze cho object chứa mảng permissions, rồi vẫn có thể push vào mảng con; nhóm tưởng freeze bảo vệ toàn bộ graph object khỏi thay đổi.
Một service gửi object đã Object.seal tới plugin và tin rằng mọi field đều readonly; plugin vẫn sửa giá trị ở các property writable, gây thay đổi cấu hình sau khi kiểm duyệt.
Một thư viện nhận object đã Object.preventExtensions và cố bổ sung thuộc tính mới trong strict mode; thao tác ném TypeError chỉ khi xử lý một loại cấu hình được đóng từ trước.
Một ứng dụng định đổi prototype của object đang dùng thường xuyên qua Object.setPrototypeOf sau khi tạo; benchmark cho thấy property access chậm đi do shape tối ưu bị vô hiệu.
Một chương trình gán method lên prototype sau khi đã tạo nhiều instance; mọi instance bắt đầu thấy method mới, kể cả các object đã tồn tại trước khi plugin được nạp.
Một lớp constructor được thay hoàn toàn thuộc tính prototype bằng object mới sau khi tạo một số instance; các instance cũ vẫn nối tới prototype trước đó và hành vi method khác nhau.
Một test kiểm tra instance instanceof Constructor sau khi module hot reload tạo constructor function mới; object từ phiên bản cũ không còn vượt qua kiểm tra dù có dữ liệu tương thích.
Một ứng dụng nhận object từ iframe khác realm và dùng instanceof Array để kiểm tra danh sách; dữ liệu mảng hợp lệ bị từ chối vì constructor của realm kia không giống realm hiện tại.
Một thư viện chuyển đối tượng class thành JSON rồi parse lại, sau đó gọi method được khai báo trên prototype; object mới chỉ có dữ liệu thuần nên method không tồn tại như trước.
Một hệ thống dùng for...in để copy các thiết lập từ object nhận bên ngoài; những thuộc tính enumerable ở prototype cũng bị duyệt và ghi vào cấu hình đích.
Một endpoint Node.js merge object người dùng vào cấu hình bằng cơ chế đệ quy không lọc khóa đặc biệt; một payload thao tác __proto__ làm thay đổi cách tra cứu thuộc tính của các object khác.
Một utility xử lý tham số __proto__ như key dữ liệu bình thường trong object literal, nhưng cú pháp đặc biệt và đường gán qua setter tạo kết quả khác so với khóa own data property dự định.
Một bộ lọc cho phép chọn sort field theo chuỗi và đọc trực tiếp obj[field] từ bản ghi; một field nằm trên prototype bị đọc thay vì thuộc tính nghiệp vụ do chính bản ghi chứa.
Một thư viện dùng getter tính tổng tiền và getter này có side effect cập nhật cache; chỉ việc debugger hoặc công cụ serialize đọc property cũng làm thay đổi trạng thái ứng dụng.
Một ứng dụng định nghĩa setter chuẩn hóa mã quốc gia, nhưng Object.defineProperty tạo data property ở instance cùng tên khiến lần gán sau không gọi setter được kế thừa như tác giả chờ đợi.
Một đối tượng có property descriptor configurable false và writable true; nhóm cố đổi data property thành accessor bằng defineProperty và gặp TypeError dù trước đó vẫn sửa value được.
Một API dùng Object.defineProperties để tạo field readonly chứa object mutable, rồi truyền object ra ngoài; client không thể gán field mới nhưng vẫn thay đổi trạng thái bên trong giá trị đó.
Một hệ thống quản lý quyền gắn thuộc tính non-configurable lên object, sau đó plugin cố delete trường đó trong strict mode và làm cả quá trình khởi tạo plugin bị hủy.
Một thư viện viết hàm kiểm tra equality bằng cách duyệt Object.keys, nhưng dữ liệu có symbol properties mang ý nghĩa nghiệp vụ; hai object bị coi là bằng nhau dù metadata khác.
Một ứng dụng dùng Object.getPrototypeOf để lấy method rồi gọi trực tiếp mà không gắn receiver; method đọc this.owner và thất bại dù truy xuất qua instance ban đầu vẫn hoạt động.
Một component serialize object bằng JSON.stringify rồi tin rằng mọi thuộc tính own đều được ghi; undefined values, functions và symbol-keyed fields bị bỏ qua gây mất cấu hình.
Một module ghi đè toJSON trên một đối tượng trả dữ liệu người dùng, nhưng khi gọi JSON.stringify, logic toJSON bị thực thi và thêm trường mà consumer không dự kiến trong bản xuất.
Một ứng dụng tạo collection tự định nghĩa với phương thức next nhưng dùng for...of thất bại vì object chưa cung cấp Symbol.iterator theo hợp đồng iterable mà JavaScript yêu cầu.
Một thư viện lưu một iterator object duy nhất và trả lại nó từ Symbol.iterator; hai vòng for...of lồng nhau dùng chung vị trí duyệt khiến vòng bên trong tiêu thụ phần tử của vòng ngoài.
Một trình xử lý báo cáo tạo iterable có phương thức Symbol.iterator trả iterator mới mỗi lần; khi dữ liệu nguồn là stream chỉ đọc một lượt, vòng lặp thứ hai không thể khởi động từ đầu như API đã hứa.
Một công cụ đọc log implement next trả value nhưng quên thuộc tính done khi nguồn đã kết thúc; vòng for...of tiếp tục tạo các lượt đọc hoặc lấy giá trị không hợp lệ.
Một module dùng generator để duyệt cây theo chiều sâu, nhưng dữ liệu có chu trình tham chiếu giữa các node; generator chạy mãi vì không có cơ chế nhận diện node đã thăm.
Một iterator tùy chỉnh tự mở file ở lần gọi next đầu tiên nhưng không triển khai return; khi consumer break khỏi for...of giữa chừng, file handle không được đóng kịp thời.
Một generator dùng try/finally để giải phóng tài nguyên khi consumer kết thúc sớm, nhưng một wrapper iterator tùy chỉnh không chuyển tiếp return nên cleanup không được gọi đúng lúc.
Một ứng dụng tạo generator chứa các bước ghi audit, rồi chỉ tạo generator object mà không gọi next; tác giả tưởng các bước đầu đã chạy và báo cáo thiếu log nghiệp vụ.
Một service dùng yield* để ủy quyền sang iterator con, nhưng iterator con ném exception khi tải dữ liệu; chương trình không xác định được nơi xử lý lỗi và trạng thái iterator cha sau đó.
Một UI dùng spread operator để chuyển một custom iterable thành array, nhưng iterable có thể sinh hàng triệu phần tử; bộ nhớ tăng đột biến vì spread materialize toàn bộ sequence.
Một thư viện dùng destructuring để lấy hai phần tử đầu từ generator và kỳ vọng generator luôn chạy hết; các công việc nằm sau yield thứ hai không được thực hiện khi iterator bị đóng sớm.
Một hệ thống truyền generator object cho hai thành phần cùng gọi next xen kẽ; mỗi component nhìn thấy các phần tử khác nhau do cả hai chia sẻ một iterator có trạng thái.
Một công cụ phân trang có generator đồng bộ nhưng trang dữ liệu phải lấy qua HTTP; việc đặt Promise trong value làm for...of nhận Promise thay vì bản ghi đã resolve.
Một API đọc dữ liệu streaming trả async iterable nhưng consumer dùng for...of thông thường; vòng lặp không chấp nhận giao thức Symbol.asyncIterator và client không nhận được bản ghi.
Một ứng dụng dùng for await...of trên nguồn bất đồng bộ và dừng sau khi nhận đủ dữ liệu, nhưng async iterator không cleanup kết nối khi bị break nên socket còn sống.
Một bộ streaming tạo async generator tải từng trang API, nhưng consumer đọc chậm còn producer tự prefetch không giới hạn; hàng đợi bộ nhớ tăng dù mỗi lần chỉ yield một record.
Một component lặp qua async generator bằng vòng lặp không gắn AbortSignal; khi chuyển trang, các request đã bắt đầu vẫn tiếp tục chạy và dữ liệu cũ xuất hiện sau lần điều hướng mới.
Một ứng dụng custom iterator trả kết quả next không phải object theo giao thức; vòng lặp ném TypeError chỉ ở lần duyệt đặc biệt sau khi nguồn đã rỗng.
Một generator nhận giá trị bằng next(value) để điều chỉnh bộ lọc giữa các lần yield, nhưng caller gửi giá trị ở lần next đầu tiên và không thấy bộ lọc được áp dụng như mong muốn.
Một nhà phát triển dùng generator return để kết thúc với tổng số bản ghi và mong for...of hiển thị luôn giá trị return; báo cáo cuối bị thiếu tổng mặc dù generator tính đúng.
Một hệ thống muốn kiểm soát truy cập property qua Proxy get trap, nhưng trap chỉ trả dữ liệu từ target và bỏ qua receiver; getter kế thừa sử dụng this nên đọc sai trạng thái của object đại diện.
Một công cụ kiểm toán dùng Proxy set trap để ghi nhật ký các lần thay đổi, nhưng trap trả false sau khi đã ghi thành công; ở strict mode client nhận TypeError dù giá trị target đã thay đổi.
Một lớp tạo proxy bao quanh một object có thuộc tính non-configurable và non-writable; get trap cố trả giá trị đã che giấu khác với target, làm engine ném TypeError do vi phạm invariant.
Một proxy dùng ownKeys để ẩn một trường không được phép hiển thị, nhưng trường đó là non-configurable; khi Object.keys được gọi, engine phát hiện bất biến bị vi phạm và ném lỗi.
Một ứng dụng định tạo object readonly bằng Proxy set trap từ chối thay đổi, nhưng đối tượng nested bên trong không được proxy; client vẫn sửa được thuộc tính con ngoài kiểm soát.
Một nhóm đặt validate trong Proxy set và trả true dù không cập nhật target, khiến form tin rằng phép gán đã thành công nhưng giá trị đọc lại vẫn là dữ liệu cũ.
Một thư viện dùng Proxy để ghi log mọi property access, nhưng debugger, serializer và console cũng gây get trap; số lần đọc và side effect tăng mạnh ngoài dự đoán.
Một API dùng Reflect.get(target, key, receiver) trong get trap, nhưng một trường hợp khác gọi trực tiếp target[key]; getter phụ thuộc receiver có hành vi khác giữa hai nhánh.
Một thư viện viết Proxy set trap dùng Reflect.set(target, key, value, receiver) để chuyển tiếp, nhưng lại thực hiện ghi lần nữa lên proxy; các thao tác set bị đệ quy không dứt.
Một module hỗ trợ tên thuộc tính động qua Proxy get và luôn trả giá trị mặc định cho mọi key; cơ chế kiểm tra tính tồn tại của promise-like then vô tình coi proxy là thenable.
Một service chuyển object model sang Proxy để giám sát, rồi truyền proxy vào method của class có private fields; method thất bại vì private brand check trên proxy không giống instance gốc.
Một team dùng Proxy apply trap để ghi thời gian gọi hàm nhưng xử lý argumentsList sai thứ tự; kết quả lời gọi không còn giống hàm gốc trong một số callback quan trọng.
Một lớp proxy hóa constructor để quan sát việc tạo instance, nhưng construct trap trả primitive thay vì object; cú pháp new thất bại vì kết quả không đáp ứng hợp đồng của trap.
Một framework sử dụng Proxy để giả lập object từ remote service, nhưng thao tác Object.getOwnPropertyDescriptor không được triển khai nhất quán; thư viện clone object bỏ qua các trường động.
Một nhóm dùng Proxy has trap để chặn quyền truy cập vào trường private của dữ liệu, nhưng các thao tác đọc trực tiếp thông qua target gốc vẫn tiếp diễn và chính sách bảo vệ không có hiệu lực.
Một ứng dụng dùng Proxy deleteProperty để ngăn xóa field bắt buộc, nhưng trap trả true đối với một property non-configurable; lệnh delete có thể bị engine từ chối vì bất biến của target.
Một module dùng Proxy getOwnPropertyDescriptor để báo một thuộc tính ảo là non-configurable dù target không có thuộc tính tương ứng; lời gọi Reflect.ownKeys và descriptor inspection gặp TypeError.
Một thư viện dùng Proxy defineProperty trap để kiểm tra schema nhưng trả true trong khi không tạo thuộc tính non-configurable như yêu cầu; engine phát hiện trạng thái target không phù hợp và ném lỗi.
Một nhóm tạo Proxy cho object đã Object.preventExtensions, nhưng ownKeys trap tiếp tục thêm khóa ảo để hiển thị metadata; việc liệt kê thuộc tính thất bại vì target không thể mở rộng.
Một hệ thống tạo revocable Proxy cho phiên chỉnh sửa tài liệu; sau khi người dùng lưu và revoke, callback validation chạy muộn vẫn truy cập proxy và phát sinh TypeError.
Một module truyền proxy vào thư viện dùng Map để giữ reference; sau khi revoke proxy, reference vẫn còn trong Map và memory retention không biến mất chỉ vì quyền truy cập đã bị thu hồi.
Một bộ quản lý form dùng Proxy set để chặn dữ liệu sai, nhưng khi setter kế thừa trên prototype có side effect, nhóm gọi trực tiếp target[key] thay vì Reflect.set và bỏ qua hành vi accessor.
Một thư viện dùng Reflect.apply để gọi callback với context và danh sách tham số, nhưng callback là arrow function nên this vẫn lấy từ lexical environment và kết quả phân quyền bị sai.
Một đối tượng public API được đóng băng bằng Object.freeze rồi bọc Proxy để giấu giá trị bí mật; get trap đổi nội dung thuộc tính readonly khiến engine từ chối do vi phạm invariant.
Một proxy hỗ trợ Object.keys bằng ownKeys nhưng không đồng bộ getOwnPropertyDescriptor để đánh dấu enumerable; những trường hiện trong log truy cập lại không xuất hiện trong phần xuất JSON.
Một service dùng Reflect.construct để dựng các plugin với newTarget tùy chỉnh; instance được khởi tạo nhưng prototype chain và kiểm tra instanceof khác với constructor thực sự đang chạy.
Một ứng dụng lồng nhiều lớp Proxy để kiểm toán cùng một object; một lần đọc property kích hoạt nhiều tầng trap và đệ quy ngoài ý muốn khiến CPU tăng mạnh khi serializer duyệt object.
Một component gỡ khỏi DOM nhưng event listener được đăng ký ở window vẫn giữ closure tham chiếu tới component; heap snapshot thấy detached DOM tree tiếp tục tồn tại sau nhiều lần điều hướng.
Một thư viện đăng ký listener bằng hàm được tạo mới ở mỗi render, nhưng cleanup cũng tạo hàm mới có cùng nội dung; removeEventListener không tìm thấy function reference trước đó.
Một giao diện có tooltip dùng setInterval để cập nhật vị trí, nhưng mỗi lần mở tooltip lại tạo interval mới và không clear khi đóng; số callback tăng theo thời gian sử dụng.
Một ứng dụng gửi request fetch với callback then giữ object trang cũ trong closure; sau khi route đổi, request mạng còn pending và cây dữ liệu cũ vẫn nằm trên retaining path.
Một trang dùng AbortController để hủy fetch khi unmount nhưng giữ danh sách các controller trong singleton; các object và callback liên quan tiếp tục sống dù request đã kết thúc.
Một dashboard lưu toàn bộ response lịch sử vào biến module để debug nhưng không đặt giới hạn; heap used tăng liên tục theo số lần cập nhật dù UI chỉ hiển thị một trang dữ liệu.
Một module dùng Map với object key cho từng phần tử DOM để gắn metadata; khi node bị xóa khỏi trang, Map vẫn giữ reference mạnh khiến node không được garbage collector thu hồi.
Một thư viện chuyển từ Map sang WeakMap để gắn trạng thái vào object DOM, nhưng vẫn giữ các node trong một Set khác để thống kê; heap snapshot cho thấy các node cũ vẫn reachable.
Một chương trình sử dụng WeakRef để lấy cache item, rồi giả định deref luôn trả object trong suốt phiên; sau GC, một nhánh truy cập field của undefined và tạo lỗi không ổn định.
Một dịch vụ dùng FinalizationRegistry để đóng socket khi owner object bị thu gom; thời điểm cleanup không được bảo đảm nên số kết nối còn mở tăng mạnh trước khi callback được chạy.
Một đội đăng ký hàng nghìn object vào FinalizationRegistry nhưng callback cleanup lại giữ reference tới object được theo dõi trong held value; cơ chế theo dõi vô tình cản quá trình giải phóng.
Một ứng dụng có cấu trúc graph chứa chu trình tham chiếu giữa các object và nhóm cho rằng mọi cycle đều là memory leak; heap profile cho thấy chỉ các cycle vẫn reachable từ root mới duy trì bộ nhớ sống.
Một server Node.js lưu các promise đang chờ vào một Map theo requestId nhưng không xóa entry khi timeout; các closure và response data tiếp tục sống dù request đã bị hủy.
Một ứng dụng dùng async function chờ một Promise không bao giờ settle trong khi closure giữ buffer lớn; bộ nhớ vẫn có thể bị giữ qua các reference từ bộ quản lý tác vụ hoặc callback liên quan.
Một widget đăng ký MutationObserver để theo dõi thay đổi DOM nhưng không gọi disconnect khi bị gỡ; observer còn giữ callback và các node liên quan, làm bộ nhớ tăng khi mở nhiều widget.
Một trình theo dõi layout dùng ResizeObserver trên hàng nghìn element và không unobserve khi danh sách thay đổi; các callback cũ vẫn xử lý những node không còn trong giao diện.
Một thư viện canvas dùng requestAnimationFrame để vẽ mỗi frame và tạo lịch mới ngay trong callback; sau khi màn hình đóng, vòng vẽ vẫn chạy vì cleanup không hủy ID đã được đặt lịch.
Một ứng dụng truyền object chứa dữ liệu lớn vào Web Worker rồi giữ cả bản sao tại main thread trong cache; tổng RAM tăng vì hai vùng dữ liệu tồn tại đồng thời dù UI chỉ cần kết quả cuối.
Một chương trình tải file vào ArrayBuffer rồi tạo nhiều TypedArray view để xử lý; một view nhỏ được giữ trong closure khiến toàn bộ backing buffer lớn không được giải phóng.
Một service liên tục tạo Blob URL cho ảnh preview và thay src của thẻ img, nhưng không gọi URL.revokeObjectURL cho URL cũ; browser giữ tài nguyên của các preview đã bỏ.
Một heap snapshot cho thấy nhiều object do thư viện UI giữ nhưng nhóm chỉ xem shallow size; retained size và đường giữ tham chiếu cho biết một closure nhỏ đang giữ cả subtree lớn chưa được giải phóng.
Một ứng dụng chạy stress test và thấy heap tăng sau vài lượt đầu rồi ổn định, trong khi nhóm tuyên bố có leak ngay lập tức; họ chưa so sánh heap sau GC và số object còn reachable qua các lượt.
Một nhóm tối ưu leak bằng cách xóa callback khỏi registry nhưng GC vẫn chưa giảm RSS tức thời; họ cần phân biệt khả năng thu gom object, bộ nhớ heap đã cấp phát và việc trình duyệt trả trang nhớ cho hệ điều hành.
