Khai báo let mode = "read" không annotation, TypeScript thường chọn kiểu nào?
A. Literal "read" nên mọi phép gán khác đều lỗi.
B. unknown vì biến có thể được gán lại về sau.
C. string để có thể nhận các giá trị chuỗi khác.
D. never vì chưa có return type của expression.
Đáp án đúng: C

Với biến unknown, muốn gọi phương thức của string cần làm gì?
A. Thu hẹp sang string trước khi gọi phương thức.
B. Truy cập trực tiếp vì unknown có mọi method.
C. Đổi tên biến thành text để compiler hiểu.
D. Dùng optional chaining là luôn đủ an toàn.
Đáp án đúng: A

Bật strictNullChecks, một biến string không khai báo union với null có thể nhận null không?
A. Có, null luôn hợp lệ cho mọi primitive.
B. Có, compiler tự thay null bằng chuỗi rỗng.
C. Không, vì JavaScript runtime cấm giá trị null.
D. Không, phép gán null bị từ chối ở typecheck.
Đáp án đúng: D

Với tuple [string, number], dữ liệu có dạng nào?
A. Một number ở vị trí đầu và string ở vị trí sau.
B. Hai phần tử đều được chọn giữa string và number.
C. Một object có field string và field number.
D. Một string ở vị trí đầu và number ở vị trí sau.
Đáp án đúng: D

Khi viết const result = raw as User, TypeScript xác thực điều gì lúc chạy?
A. Không tự thực hiện bước validation cho raw.
B. Thực thi validator User trên mọi field của raw.
C. Chuyển raw thành instance được tạo bằng new User.
D. Tự throw TypeError nếu raw thiếu field bắt buộc.
Đáp án đúng: A

Trong TypeScript, type assertion khác type conversion runtime ở điểm nào?
A. Assertion luôn tạo bản sao runtime đã được ép kiểu.
B. Assertion tự gọi JSON.parse để chuyển đối tượng.
C. Assertion thay đổi prototype để khớp class.
D. Assertion chỉ ảnh hưởng cách compiler nhìn kiểu.
Đáp án đúng: D

Kiểu readonly cho property có cam kết nào?
A. Tự Object.freeze object tại thời điểm xây dựng.
B. Cấm mọi alias khác sửa object lúc chạy.
C. Bảo vệ đệ quy toàn bộ property lồng nhau.
D. Không cho gán lại qua type đó lúc biên dịch.
Đáp án đúng: D

Khi dùng as const trên object literal, hiệu ứng kiểu thường là gì?
A. Tự sinh enum runtime cho mọi giá trị trong object.
B. Giữ literal types và readonly cho các property.
C. Biến object thành Proxy chống mutate khi chạy.
D. Mở rộng các string literal về string thường.
Đáp án đúng: B

Kiểu union string literal "yes" hoặc "no" hữu ích nhất khi nào?
A. Giới hạn giá trị hợp lệ của một trường ở typecheck.
B. Tự tạo dropdown HTML cho hai giá trị runtime.
C. Mã hóa hai chuỗi thành enum numeric khi build.
D. Tự xác minh mọi dữ liệu JSON do server trả.
Đáp án đúng: A

Một biến kiểu bigint được cộng trực tiếp với number có kết quả typecheck thường là gì?
A. Hợp lệ, number tự được chuyển thành bigint.
B. Lỗi vì hai loại số không được trộn trực tiếp.
C. Hợp lệ, bigint tự được chuyển thành number.
D. Trả string vì toán tử cộng hoạt động trên cả hai.
Đáp án đúng: B

Khi typeof value === "object" và value có thể null, cần chú ý điều gì?
A. null trả "null" riêng nên không phải xét nữa.
B. null cũng trả "object" nên cần điều kiện khác.
C. typeof luôn chuyển null thành object rỗng.
D. typeof bị xóa hoàn toàn nên không dùng runtime.
Đáp án đúng: B

Một biến có kiểu never có thể nhận giá trị string bình thường không?
A. Có, never là supertype của mọi kiểu khác.
B. Có, compiler tự tạo literal string tương ứng.
C. Không, string không thể được gán cho never.
D. Không, chỉ vì string cần const mới được gán.
Đáp án đúng: C

So với dấu ||, toán tử ?? chỉ kích hoạt fallback khi nào?
A. Khi giá trị là falsy kể cả số 0.
B. Khi giá trị là chuỗi rỗng hoặc false.
C. Khi giá trị là null hoặc undefined.
D. Khi giá trị là object hoặc array rỗng.
Đáp án đúng: C

Một hàm có tham số name?: string, caller có thể làm gì?
A. Bỏ qua đối số name khi gọi hàm.
B. Bắt buộc truyền null cho đối số name.
C. Chỉ truyền chuỗi rỗng thay cho name.
D. Luôn phải truyền undefined tường minh.
Đáp án đúng: A

Một tham số ...scores: number[] mô tả lời gọi nào?
A. Bắt buộc truyền một array trong một argument.
B. Chỉ nhận một tuple gồm number và string.
C. Có thể truyền nhiều giá trị number riêng rẽ.
D. Không cho phép hàm được gọi với không tham số.
Đáp án đúng: C

Function luôn trả number nhưng thiếu return annotation thì TypeScript làm gì?
A. Tự đặt any cho mọi function không annotation.
B. Luôn báo lỗi dù compiler không bật strict.
C. Suy luận return type dựa trên đường đi của hàm.
D. Bắt buộc suy luận return type là unknown.
Đáp án đúng: C

Một callback được truyền vào Array.map và không gắn type cho item, kiểu item đến từ đâu?
A. Tên biến item được compiler phân tích theo quy ước.
B. Chữ ký method map và kiểu phần tử array.
C. Giá trị chạy của callback đầu tiên trong process.
D. Return type của function gọi bao quanh map.
Đáp án đúng: B

Một hàm khai báo overload signatures cùng tên, lời gọi được kiểm dựa vào đâu?
A. Chỉ implementation signature của hàm có body.
B. Các chữ ký overload công khai phù hợp đối số.
C. Mọi type alias trùng tên trong các import khác.
D. Runtime kiểm tra từng overloaded function riêng.
Đáp án đúng: B

Hàm async được ghi return type Promise<User>, khi await kết quả sẽ có type gì?
A. Promise<User> lồng thêm một tầng mới.
B. void vì async không trả dữ liệu trực tiếp.
C. User nếu Promise hoàn tất thành công.
D. unknown do TypeScript xóa Promise khi emit.
Đáp án đúng: C

Generic identity<T>(value: T): T đem lại ràng buộc nào?
A. Runtime tự chuyển input thành class T.
B. Type output giữ quan hệ với type input.
C. Output luôn thuộc kiểu object bất kể input.
D. Input luôn được suy ra là unknown.
Đáp án đúng: B

Vì sao callback trả string không khớp type yêu cầu trả number?
A. TypeScript chỉ kiểm tra parameter types.
B. Return type của callback không tương thích.
C. Return được JavaScript tự đổi sang number.
D. Mọi callback đều được cho phép trả any.
Đáp án đúng: B

Một hàm luôn throw exception, kiểu trả về được suy luận có thể là gì?
A. void do lệnh throw trả undefined.
B. Error vì throw sinh Error object.
C. never do không có kết thúc bình thường.
D. boolean vì throw cho kết quả thất bại.
Đáp án đúng: C

Khi caller truyền undefined vào default parameter, điều gì xảy ra?
A. Default chỉ chạy khi caller truyền null tường minh.
B. Default luôn bỏ qua mọi đối số caller cung cấp.
C. Undefined trở thành chuỗi literal "undefined".
D. Giá trị default có thể được dùng thay cho undefined.
Đáp án đúng: D

Với tham số optional, type bên trong thường chứa thành phần nào ở strictNullChecks?
A. Có thể gồm undefined khi đối số không được truyền.
B. Luôn gồm null ngay cả khi không khai báo nullable.
C. Luôn suy ra any do tham số không bắt buộc.
D. Không thể truy cập trong thân hàm vì optional.
Đáp án đúng: A

Một tham số destructuring function ({id}: User) được typecheck theo đâu?
A. Kiểu tự suy từ tên id thành number.
B. Kiểu User của object argument chứa id.
C. Kiểu của property id lúc runtime đọc.
D. Các field khác của User tự được xóa đi.
Đáp án đúng: B

Một interface được TypeScript kiểm tra theo đặc trưng nào?
A. Cấu trúc thuộc tính thay vì tên constructor.
B. Tên class phải trùng chính xác tên interface.
C. Object phải được tạo bởi class implements.
D. Prototype phải kế thừa một base interface.
Đáp án đúng: A

Hai interface khác tên nhưng có cùng field tương thích được coi thế nào?
A. Không bao giờ tương thích do nominal typing.
B. Chỉ tương thích nếu import cùng module.
C. Có thể tương thích nhờ structural typing.
D. Tự chuyển thành union khi gán biến.
Đáp án đúng: C

Khi object literal trực tiếp có field thừa so với interface đích, có thể bị gì?
A. Field thừa được runtime tự loại trước khi gán.
B. Compiler tự thêm field vào interface đã khai báo.
C. Mọi field của interface sẽ thành optional.
D. Excess property check đánh dấu field chưa biết.
Đáp án đúng: D

Một interface khai báo nickname?: string khiến đọc nickname ra type gì?
A. string luôn vì property được ghi trong interface.
B. string hoặc undefined khi bật strictNullChecks.
C. number hoặc string do optional marker.
D. null bắt buộc nếu property không tồn tại.
Đáp án đúng: B

Readonly property id được gán lại sau khởi tạo, compiler phản ứng sao?
A. Tự gọi Object.freeze trước khi ghi giá trị.
B. Tự thay id bằng setter an toàn tại runtime.
C. Báo lỗi khi gán qua reference kiểu readonly.
D. Chỉ cảnh báo nếu gán từ ngoài module.
Đáp án đúng: C

Từ khóa private trong class TypeScript khác #field native ở điểm nào?
A. Private TypeScript luôn phát sinh #field trong output.
B. Private TypeScript chủ yếu kiểm tra truy cập khi compile.
C. Private TypeScript luôn bị Proxy runtime che lại.
D. Private TypeScript cho mọi caller đọc khi dùng bracket.
Đáp án đúng: B

Method protected trong TypeScript có thể gọi ở đâu?
A. Từ tất cả function thuộc cùng module.
B. Từ mọi object có tên method giống nhau.
C. Chỉ từ bên ngoài class khi có implements.
D. Trong class và lớp con theo access checking.
Đáp án đúng: D

Class con của abstract class còn method abstract, điều kiện để instantiate class con là gì?
A. Phải triển khai các abstract members chưa có body.
B. Phải giữ nguyên mọi method abstract không triển khai.
C. Chỉ khai báo thêm extends mà không cần làm gì.
D. Chỉ gọi super một lần trước khi new class con.
Đáp án đúng: A

Hai interface declarations trùng tên trong cùng scope hợp lệ có thể làm gì?
A. Merge members nếu khai báo tương thích.
B. Tạo ra hai runtime constructors độc lập.
C. Luôn bị cấm như mọi duplicate type alias.
D. Chỉ dùng phần declaration được viết sau.
Đáp án đúng: A

Hai type aliases được khai báo cùng tên trong một scope có kết quả gì?
A. Được merge tự động thành union rộng nhất.
B. Lỗi khai báo trùng thay vì interface merging.
C. Type alias đầu tự đổi thành any khi compile.
D. Sinh hai object types runtime riêng biệt.
Đáp án đúng: B

Một object type có index signature [key: string]: number cho phép gì?
A. Chỉ những field khai báo tên key được dùng.
B. Mọi key dạng number phải có value string.
C. Các string keys có value type number.
D. Runtime tự chuyển value sang number mỗi lần gán.
Đáp án đúng: C

Record<string, number> mô tả loại dữ liệu nào?
A. Tuple có một string và một number cố định.
B. Object mapping string keys sang number values.
C. Class runtime bắt buộc khởi tạo bằng new.
D. Set chứa number được index bằng string.
Đáp án đúng: B

Dùng interface User trong biểu thức runtime "value instanceof User" có gì sai?
A. Interface không tồn tại như constructor runtime.
B. Interface luôn được compiler emit thành class.
C. instanceof tự kiểm tra shape của interface.
D. Interface được chuyển sang một symbol runtime.
Đáp án đúng: A

Một union có kind là "circle" hoặc "square", kiểm tra kind giúp gì?
A. Tự sinh subclass tại runtime từ literal kind.
B. Tự đổi object thành class trùng tên kind.
C. Thu hẹp về variant có discriminant tương ứng.
D. Xóa những field không thuộc cả hai variants.
Đáp án đúng: C

Khi r.ok được khai báo literal true trong Success và false trong Failure, kiểm tra r.ok giúp gì?
A. Biến Result thành boolean trong mọi nhánh.
B. Trộn hai variant thành intersection chung.
C. Tự gọi hàm deserialize success payload.
D. Narrow r về variant Success ở nhánh true.
Đáp án đúng: D

Toán tử "name" in value dùng với union object có thể phục vụ mục đích nào?
A. Xác minh name chắc chắn là string và nonnull.
B. Tạo property name khi object thiếu field đó.
C. Narrow các dạng object phù hợp property name.
D. Buộc type value thành class Name runtime.
Đáp án đúng: C

Array.isArray(x) giúp ích ra sao với union string hoặc string[]?
A. Narrow giá trị sang array ở nhánh true.
B. Tự biến string thành array khi check.
C. Loại tất cả item không phải string.
D. Tự đóng băng array sau khi kiểm tra.
Đáp án đúng: A

Một giá trị string hoặc undefined được kiểm tra x !== undefined, nhánh true có type gì?
A. unknown vì compiler không biết giá trị.
B. never vì undefined không phải primitive.
C. string hoặc undefined không đổi dù điều kiện.
D. string sau khi điều kiện thu hẹp union.
Đáp án đúng: D

Hàm return sớm khi x === null, trên đường chạy còn lại với x: string | null, type gì?
A. string | null vì TypeScript không theo dõi return.
B. string vì nhánh null đã kết thúc bằng return.
C. never vì mọi đường chạy đều đã kết thúc.
D. unknown do compiler không biết có call sau.
Đáp án đúng: B

Một custom type guard khai báo x is User và trả true, compiler xử lý x thế nào?
A. Tin predicate để narrow trong nhánh true.
B. Tự kiểm tra toàn bộ field User bằng runtime.
C. Tạo constructor User để chạy instanceof.
D. Đổi user payload thành object bất biến.
Đáp án đúng: A

Trong switch union, một function assertNever(x: never) giúp phát hiện điều gì?
A. Object runtime thiếu discriminator property.
B. Tình trạng function không có default return.
C. JSON thiếu mọi trường bắt buộc của API.
D. Variant mới chưa được xử lý ở các nhánh.
Đáp án đúng: D

Dùng if (amount) với amount: number | undefined có nguy cơ gì?
A. Loại nhầm số âm vì mọi số âm đều falsy.
B. Loại nhầm số 0 vì falsy dù vẫn hợp lệ.
C. Chấp nhận undefined vì mọi value đều truthy.
D. Ép tất cả số lớn thành boolean tại compile.
Đáp án đúng: B

Một biểu thức value?.length với value có type string | undefined cho kết quả type nào?
A. number vì optional chaining đảm bảo property.
B. string | undefined theo type của value.
C. never vì property có thể không tồn tại.
D. number | undefined trong strictNullChecks.
Đáp án đúng: D

Trong intersection A & B, khi các kiểu object tương thích, có thể đọc field nào?
A. Chỉ các field có mặt trong cả hai type.
B. Chỉ một nhóm field sau kiểm tra typeof.
C. Các field được yêu cầu bởi cả A và B.
D. Không có field nào vì luôn là never.
Đáp án đúng: C

Khi thêm variant mới vào discriminated union, kiểm tra nào bắt lỗi switch thiếu case?
A. Type assertion any ở cuối switch statement.
B. Thêm nhánh default không dùng giá trị x.
C. Exhaustiveness check qua giá trị kiểu never.
D. Đổi discriminant thành kiểu string rộng.
Đáp án đúng: C

Với biến unknown, typeof x === "function" cho phép gì trong nhánh if?
A. Đảm bảo x có return type string cụ thể.
B. Gọi x như một callable sau khi narrowing.
C. Tự tạo implementation nếu x chỉ là object.
D. Chuyển x thành class Function theo type.
Đáp án đúng: B

Generic identity<T>(x: T): T mang lại quan hệ kiểu gì?
A. Return type luôn unknown bất kể kiểu input.
B. Return type gắn với type argument từ input.
C. Return type luôn là object của class T.
D. Return type được ép thành string ở runtime.
Đáp án đúng: B

Gọi identity(123) không truyền type argument, compiler thường làm gì?
A. Bắt buộc viết identity<number> cho mọi call.
B. Chọn any cho T dù đã biết đối số.
C. Sinh một type runtime mới tại lúc gọi.
D. Suy luận T từ đối số 123 theo ngữ cảnh.
Đáp án đúng: D

Với T extends { id: string }, body của function có thể làm gì?
A. Đọc mọi field khác không khai báo.
B. Tự gọi new T() dù không có constructor.
C. Gán bất kỳ string nào cho giá trị T.
D. Đọc trường id dưới kiểu string.
Đáp án đúng: D

K extends keyof T trong getField<T, K> giới hạn đối số key thế nào?
A. Key phải thuộc tập khóa của type T.
B. Key luôn phải là string chứ không number.
C. Key phải là value type của một field.
D. Key được phép là mọi string bất kỳ.
Đáp án đúng: A

Box<T> có property value: T, Box<number> yêu cầu value kiểu gì?
A. number theo type argument được truyền.
B. string hoặc number theo mặc định.
C. unknown vì generic type bị xóa khi emit.
D. Instance của constructor Box runtime.
Đáp án đúng: A

Pick<User, "id"> dùng để tạo kiểu gì?
A. Một type gồm User ngoại trừ id.
B. Một type giữ mọi field rồi readonly id.
C. Một type chỉ có field id của User.
D. Một runtime object được clone từ User.
Đáp án đúng: C

Omit<User, "secret"> dùng để tạo kiểu gì?
A. Một type chỉ giữ field secret.
B. Một type User không có field secret.
C. Một class User bị xóa field runtime.
D. Một type đặt secret thành null.
Đáp án đúng: B

Partial<User> có tác động nào tới type User?
A. Biến các property thành readonly.
B. Biến các property thành private.
C. Biến mọi property thành unknown.
D. Biến các property thành optional.
Đáp án đúng: D

Required<User> được dùng nhằm mục đích gì?
A. Loại bỏ các property có kiểu undefined.
B. Chuyển tất cả property thành string.
C. Tạo runtime validator từ interface.
D. Biến property optional thành required.
Đáp án đúng: D

NonNullable<string | null | undefined> cho ra type nào?
A. string khi loại null và undefined.
B. null khi giữ thành phần nullable.
C. unknown vì phép lọc làm mất type.
D. never vì có nhiều phần tử trong union.
Đáp án đúng: A

Parameters<typeof fn> thường trả ra kiểu gì?
A. Return type của fn dưới dạng Promise.
B. Object có key là tên các tham số.
C. Union chứa mọi value mà fn đã trả.
D. Tuple chứa các parameter types của fn.
Đáp án đúng: D

ReturnType<typeof fn> thường tính ra kiểu gì?
A. Return type tĩnh được suy ra từ fn.
B. Tuple đối số dùng để gọi function fn.
C. Instance type của class chứa fn.
D. Một literal string là tên function fn.
Đáp án đúng: A

Generic function lấy key từ object có thể dùng keyof để bảo đảm gì?
A. Chỉ cho phép property có value number trong object.
B. Tự kiểm tra key có thật trong object ở runtime.
C. Tự thêm property chưa tồn tại vào object trước khi đọc.
D. Giới hạn key theo tên thuộc tính hợp lệ của object type.
Đáp án đúng: D

Interface declarations TypeScript đi đâu trong JavaScript thông thường được emit?
A. Được phát hành thành constructor function.
B. Được xóa vì chỉ cần cho type checking.
C. Được giữ để validator runtime truy cập.
D. Được chuyển thành JSON schema tự động.
Đáp án đúng: B

Tại sao gắn type User cho dữ liệu JSON ngoài mạng chưa đảm bảo an toàn?
A. Type checker luôn đọc body JSON từ server.
B. Interface tự thực thi guard cho mọi property.
C. Generic User tự tạo parser trước khi access.
D. Type annotation không validate payload khi chạy.
Đáp án đúng: D

compilerOptions.strict trong tsconfig có ý nghĩa nào?
A. Bật một nhóm kiểm tra kiểu chặt chẽ hơn.
B. Biến toàn bộ code thành strict mode runtime.
C. Tự cấm mọi lời gọi function không generic.
D. Tự thêm unit tests cho mọi đường code.
Đáp án đúng: A

strictNullChecks chủ yếu thay đổi kiểm tra kiểu nào?
A. Null và undefined được xét rõ trong hệ kiểu.
B. Cấm hoàn toàn giá trị null tại runtime.
C. Xóa mọi phép so sánh null trong source.
D. Tạo default object khi variable là undefined.
Đáp án đúng: A

target và module trong compilerOptions khác nhau thế nào?
A. Target chọn OS; module chọn type checker.
B. Target chọn JS syntax; module chọn module output.
C. Target chọn UI framework; module chọn database.
D. Target chọn source folder; module chọn dist folder.
Đáp án đúng: B

declaration: true có thể sinh ra loại file nào?
A. File .map chứa toàn bộ binary code có thể chạy.
B. File .wasm chuyển mọi TypeScript thành WebAssembly.
C. File .d.ts công bố thông tin kiểu cho consumer.
D. File .json ghi lại giá trị runtime mọi variable.
Đáp án đúng: C

Một package JS thiếu type declarations, giải pháp nào phù hợp?
A. Bắt buộc sửa source package thành .ts trước khi chạy.
B. Chỉ đổi file package.json thành interface.ts.
C. Thêm typings tương ứng hoặc tự viết file .d.ts.
D. Bỏ strict để compiler tự tạo typings chính xác.
Đáp án đúng: C

Muốn typecheck TypeScript mà không tạo JS artifact trong CI, dùng gì?
A. Chạy tsc --noEmit để chỉ kiểm tra mã.
B. Chạy tsc --declaration để bỏ tất cả JS.
C. Chạy node --check để kiểm kiểu TypeScript.
D. Chạy prettier để kiểm mọi generic constraint.
Đáp án đúng: A

TypeScript báo compile thành công có bảo đảm không xuất hiện runtime bug không?
A. Không, dữ liệu ngoài và logic vẫn có thể lỗi.
B. Có, mọi truy cập null được compiler chặn lúc chạy.
C. Có, JSON response luôn khớp interface đã khai báo.
D. Không, nhưng chỉ có thể lỗi ở giao diện UI.
Đáp án đúng: A

Bật exactOptionalPropertyTypes giúp phân biệt trường hợp nào?
A. Property number với property string cùng tên.
B. Property readonly với một property private.
C. Property trong class với static property.
D. Property không có với gán undefined tường minh.
Đáp án đúng: D

lib trong tsconfig.json được dùng để điều chỉnh điều gì?
A. Phiên bản thư viện cài đặt bằng npm install.
B. Danh sách module được chạy ở runtime startup.
C. Bộ khai báo chuẩn cho API JavaScript và host.
D. Đường dẫn đến native binary của Node.js.
Đáp án đúng: C

skipLibCheck thường ảnh hưởng tới phần nào của typechecking?
A. Bỏ kiểm tra mọi file TypeScript được import.
B. Tự sửa lỗi có trong source .ts của ứng dụng.
C. Bỏ kiểm tra chi tiết các declaration files nhất định.
D. Tự tắt tất cả kiểm tra generic trong project.
Đáp án đúng: C
