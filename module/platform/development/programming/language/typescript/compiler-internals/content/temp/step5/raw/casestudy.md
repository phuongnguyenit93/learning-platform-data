Một công cụ phân tích TypeScript tự chia mã theo dấu cách, gặp template literal chứa xuống dòng và dấu ngoặc rồi đếm sai token; cần lần theo trách nhiệm của scanner và ranh giới token.
Một plugin editor nhận file có ký tự Unicode trong định danh, scanner tùy chỉnh báo lỗi dù TypeScript biên dịch được; cần đối chiếu quy tắc định danh và vị trí token mà compiler trả về.
Một bộ tô màu cú pháp coi mọi từ await là keyword, nhưng cùng từ xuất hiện trong những ngữ cảnh khác nhau; cần xác định vai trò tokenization và contextual parsing.
Một file TypeScript có comment đứng trước export, tiện ích AST làm mất nội dung comment sau khi in lại; cần phân biệt trivia của scanner với node cú pháp.
Một công cụ tạo chỉ mục đếm token bằng cách quét file gồm chuỗi có escape; số cột hiển thị không khớp editor, cần xác định cách scanner theo dõi offset và line break.
Một đoạn mã có dấu gạch chéo dùng cho toán tử hoặc regular expression literal; scanner độc lập cho kết quả khác parser, cần tìm điều kiện ngữ cảnh quyết định cách đọc.
Một file có chuỗi template kèm biểu thức lồng nhau, tokenizer tự viết nhầm dấu đóng ngoặc với phần văn bản; cần xác định trạng thái quét template và điểm parser phối hợp.
Một dự án có file bắt đầu bằng shebang, formatter nội bộ coi dấu thăng là token lỗi; cần xác định sự khác nhau giữa scanner hợp lệ và tokenizer đơn giản.
Một thư viện sinh diagnostic gắn vào comment đầu file nhưng vị trí hiển thị lệch nhiều ký tự; cần xem khác biệt giữa fullStart, getStart() và end trong biểu diễn nguồn.
Một plugin đếm độ dài SourceFile theo số ký tự người dùng nhìn thấy, nhưng diagnostic dùng offset khác khi có emoji; cần làm rõ đơn vị offset trong TypeScript.
Một mã nguồn có CRLF và LF trộn lẫn khiến highlight vị trí lỗi lệch một dòng; cần kiểm tra cách tạo line map và chuyển offset sang dòng/cột.
Một tệp TypeScript còn dấu BOM đầu file, plugin parser nội bộ tạo token lạ; cần đánh giá cách trình quét xử lý ký tự mở đầu và dữ liệu Unicode.
Một file chứa escape Unicode trong tên định danh, trình phân tích tên hiển thị khác văn bản nguồn; cần phân biệt text gốc của token với giá trị tên mà AST biểu diễn.
Một trình kiểm tra cú pháp gọi scanner để xác nhận biểu thức hoàn chỉnh, nhưng scanner không báo lỗi ngữ pháp; cần xác định điểm chuyển từ token sang parse tree.
Một công cụ đọc SyntaxKind số rồi hardcode bảng tên token; khi nâng TypeScript một số node bị nhận diện sai, cần đánh giá tính ổn định của API và phép ánh xạ kind.
Một formatter viết lại dấu chấm phẩy từ danh sách token nhưng bỏ qua quy tắc xuống dòng trong cú pháp; cần kiểm chứng giới hạn của token stream so với AST.
Một ứng dụng hiển thị comment JSDoc như node thông thường trong mọi cây AST, nhưng việc duyệt thực tế không thấy chúng ở cùng chỗ; cần xác định quan hệ giữa comment và node.
Một file TSX có dấu nhỏ hơn được dùng trong JSX và trong so sánh, scanner của plugin phân loại sai; cần xác định ảnh hưởng của ScriptKind đến quá trình parse.
Một trình phân tích import trong file JavaScript dùng cấu hình parse của TypeScript và chấp nhận sai type annotation; cần xác định parse goal theo phần mở rộng tệp.
Một công cụ dựng AST bằng createSourceFile nhưng không chỉ định đúng ScriptKind, file TSX bị chẩn đoán lỗi cú pháp hàng loạt; cần tìm điểm truyền thông tin ngôn ngữ.
Một mã nguồn thiếu dấu ngoặc kết thúc, parser vẫn tạo SourceFile và một phần AST; tiện ích cho rằng cây thành công tuyệt đối, cần kiểm tra cơ chế phục hồi lỗi cú pháp.
Một ứng dụng phân tích file lỗi mà chỉ kiểm tra số lượng statement trong AST; những node được phục hồi làm kết quả không tin cậy, cần kết hợp parse diagnostics.
Một formatter xem mọi node AST là biểu thức có vị trí liên tục và tự cắt source theo pos/end, nhưng khoảng trắng bị lấy dư; cần phân biệt ranh giới node và token.
Một đoạn biểu thức toán tử có nhiều mức ưu tiên, parser tùy chỉnh nhóm sai và emitter cho kết quả khác; cần quan sát cấu trúc BinaryExpression trước khi kết luận về kiểu.
Một dự án dùng biểu thức gọi hàm nối với optional chaining, bộ đếm node tự viết bỏ sót nhánh chain; cần xác định các node và flag biểu thị cấu trúc đó.
Một file có kiểu union và dấu lớn hơn bên trong generic lồng nhau, tokenizer của plugin hiểu nhầm là toán tử dịch bit; cần xác định parser tái diễn giải token.
Một công cụ viết AST walker chỉ duyệt property được khai báo thủ công, sau nâng version bỏ sót node mới; cần cân nhắc cách dùng forEachChild và giới hạn của nó.
Một plugin dùng forEachChild để tìm mọi token, nhưng mất dấu câu không được biểu diễn như child node thông thường; cần phân biệt duyệt cú pháp với tokenization.
Một AST transform tạo nút mới không thiết lập đúng ngữ cảnh parent, plugin truy ngược cây gặp undefined; cần xác định lúc nào compiler duy trì liên kết cha.
Một tiện ích gọi getText trên node vừa được tạo tổng hợp mà không có SourceFile nguồn tương ứng; kết quả không như kỳ vọng, cần phân biệt node nguồn với synthetic node.
Một trình in mã nguồn với factory node dùng printer, nhưng không tái hiện khoảng trắng và comment đúng từng byte; cần xác định cam kết của AST printing so với sao chép source.
Một tool lint kiểm tra node mang SyntaxKind.Identifier nhưng bỏ qua tên trong string literal của property; cần xác định biểu diễn cú pháp của các dạng tên khác nhau.
Một tệp dùng cú pháp satisfies nhưng parser plugin từ bản compiler khác báo token bất ngờ; cần xác định ranh giới phiên bản parser và schema AST trước khi xử lý.
Một đoạn mã có decorator trước class và lỗi parse tại dấu @ trên một cấu hình cụ thể; cần kiểm tra tương quan giữa cú pháp được hỗ trợ, ngữ cảnh và compiler options.
Một AST transform thay CallExpression bằng chuỗi statement ở vị trí chỉ chấp nhận expression; emitter phát sinh mã sai, cần xác định giới hạn loại node tại chỗ thay thế.
Một công cụ tìm khai báo chỉ kiểm tra SourceFile.statements và bỏ sót khai báo nằm trong namespace; cần xác định đường duyệt AST đầy đủ và phạm vi cú pháp.
Một dự án dùng comment để chỉ thị compiler bỏ qua lỗi trên dòng kế, công cụ dịch chuyển comment khi format; diagnostic khác trước, cần đánh giá tương quan comment và vị trí.
Một file có syntax error đầu dòng nhưng nhiều lỗi type ở cuối file; ứng dụng chỉ chạy parser rồi cho rằng đã thấy toàn bộ chẩn đoán, cần phân biệt các giai đoạn lỗi.
Một tiện ích clone các node AST giữa hai SourceFile và giữ nguyên offset cũ; thông báo lỗi trỏ sang tệp khác, cần xác định sự gắn kết node với nguồn và mapping vị trí.
Một trình phân tích cú pháp tự đánh giá type annotation là biểu thức runtime và giữ trong output JavaScript; cần xác định ranh giới AST TypeScript-only với phép emit.
Một hàm gọi nhiều overload có tên giống nhau trong cùng tệp, công cụ dùng text search kết luận có nhiều biến độc lập; cần phân biệt declaration với symbol binding.
Một biến khai báo trong block trùng tên với biến ngoài, plugin tra symbol bằng tên chuỗi và chọn sai; cần lần theo scope mà binder thiết lập cho mỗi identifier.
Một module xuất lại tên từ thư viện khác bằng export alias, công cụ chỉ đọc symbol cục bộ và hiển thị sai định nghĩa; cần xác định bước phân giải alias symbol.
Một project có hai declaration interface cùng tên được merge hợp lệ, công cụ báo duplicate vì đếm AST node; cần đánh giá declaration merging và symbol table.
Một class có namespace cùng tên dùng pattern hợp lệ, plugin ánh xạ mỗi tên thành một file riêng; cần phân tích các loại declaration có thể liên kết một symbol.
Một variable được khai báo bằng let trong block, editor completion ngoài block vẫn đề xuất nó; cần xác định binder tạo lexical scope và biểu diễn symbol khả dụng.
Một function parameter có cùng tên với một binding gần đó và xảy ra lỗi declaration conflict; cần tìm giai đoạn binder phát hiện trùng với kiểm tra semantic.
Một file có khai báo namespace lồng nhau, công cụ tra module exports chỉ xem bảng global; cần xác định quan hệ locals, exports và members của symbol.
Một plugin dùng node.symbol trên mọi cú pháp biểu thức và nhận undefined ở nhiều nơi; cần phân biệt symbol được gắn ở binder với symbol phân giải qua checker.
Một codebase có nhiều symbol trùng escapedName ở module khác nhau, công cụ cache theo tên gây nhầm; cần xác định danh tính symbol theo phạm vi và declaration.
Một editor thực hiện rename import alias nhưng vô tình đổi cả tên export gốc ở package khác; cần phân biệt local alias với target symbol được tham chiếu.
Một biến được import dưới tên mới rồi xuất lại, công cụ đi từ identifier tới declaration sai chặng; cần kiểm tra chuỗi alias và quyền sở hữu tên public.
Một file script không có import/export khai báo tên ở cấp top-level, khi thêm export rỗng thì tên không còn global; cần phân tích ảnh hưởng tới bind scope.
Một dự án dùng declaration file với global augmentation, plugin tra symbol chỉ trong module không thấy kiểu toàn cục; cần xác định cách binder liên kết khai báo ambient.
Một chương trình chứa interface và type alias cùng tên trong một scope, nhưng hành vi không giống interface merging; cần phân biệt quy tắc khai báo có thể hợp nhất.
Một enum và namespace cùng tên dùng để thêm helper, công cụ phân tích tưởng có hai đối tượng độc lập; cần xác định biểu diễn merge và kết quả symbol.
Một bộ sinh tài liệu gọi symbol.declarations nhưng chỉ dùng declaration đầu, làm thiếu thông tin từ các phần khai báo hợp nhất; cần xác định cách tổng hợp đầy đủ.
Một chương trình dùng import type nên không có giá trị runtime, plugin binder vẫn phân loại như import value thường; cần xác định không gian tên kiểu và giá trị.
Một tên định danh hợp lệ ở vị trí type nhưng không phải value, bộ kiểm tra tự viết chấp nhận cả hai; cần phân biệt các meaning flags khi giải quyết symbol.
Một project references nhiều package, hai package cùng export một tên và barrel export gây mơ hồ; cần xác định xử lý module exports và báo lỗi tên xung đột.
Một plugin phân tích tên generic type parameter và nhầm với kiểu global trùng tên; cần xác định phạm vi được binder thiết lập cho tham số kiểu.
Một editor tra definition của property thông qua checker rồi so với binder symbol tại property access; hai kết quả không trùng như dự kiến, cần xác định lúc type checking phân giải property.
Một module có export default và export bằng tên, công cụ thống kê symbol chỉ xem tên khai báo ở SourceFile; cần xác định biểu diễn export trong symbol table.
Một package đổi entrypoint qua exports map, binder vẫn thấy import statement hợp lệ nhưng module resolution thất bại; cần phân biệt bind với tìm module thực tế.
Một biểu thức khai báo biến không gắn annotation nhưng checker suy luận kiểu từ initializer; plugin chỉ đọc syntax node rồi báo any, cần xác định nguồn type inference.
Một hàm trả về giá trị từ hai nhánh điều kiện khác kiểu, công cụ suy diễn kiểu bằng nhánh đầu tiên; cần phân tích quá trình kết hợp return type của checker.
Một callback trong array.map có tham số không ghi kiểu nhưng vẫn được gợi ý chính xác trong editor; cần xác định contextual typing từ chữ ký hàm gọi.
Một object literal truyền cho hàm có nhiều overload tạo lỗi không khớp; cần phân tích thứ tự áp dụng contextual type và overload resolution.
Một giá trị literal ban đầu suy luận là kiểu hẹp nhưng sau gán vào let được nới rộng; plugin coi mọi literal luôn giữ kiểu ban đầu, cần kiểm tra type widening.
Một biến const có literal type khác biến let cùng initializer, editor hiển thị type khác; cần xác định vai trò của khai báo và ngữ cảnh suy luận kiểu.
Một generic function nhận hai đối số thuộc union khác nhau, checker suy ra type parameter không như tác giả dự đoán; cần tìm nguồn inference candidate và constraint.
Một generic builder dùng default type parameter, khi caller truyền argument dạng unknown kết quả inference khác mong đợi; cần xác định thứ tự inference và fallback.
Một hàm generic có constraint extends object nhưng vẫn được truyền array, tác giả tưởng chỉ chấp nhận plain object; cần đánh giá cấu trúc type constraint thực sự.
Một thư viện dùng conditional type phân phối qua union và tạo union kết quả nhiều nhánh, công cụ tự tính một lần trên cả union; cần xác định quy tắc phân phối.
Một mapped type biến toàn bộ field thành readonly, plugin chỉ in object shape trước chuyển đổi; cần xác định nơi checker áp dụng modifier type.
Một kiểu sử dụng indexed access theo key union, công cụ suy luận thành any dù compiler trả union giá trị; cần xác định phép tra type tại checker.
Một chương trình chọn overload qua parameter type và return type, người viết công cụ kiểm tra chữ ký đầu rồi kết luận sai; cần xác định quy trình chọn overload.
Một hàm overload có implementation signature rộng hơn các chữ ký public, bộ sinh tài liệu xuất nhầm implementation signature; cần phân biệt callable signatures quan sát được.
Một hệ thống dùng structural typing cho hai interface có cùng shape nhưng tên khác, plugin bắt buộc tên phải giống; cần xác định quy tắc assignability.
Một method generic có variance phức tạp, khi thay loại callback lỗi chỉ xuất hiện dưới strictFunctionTypes; cần xác định ảnh hưởng compiler option tới kiểm tra tương thích.
Một class có private member giống tên nhưng khai báo ở class khác, plugin dự đoán assignable từ public shape; cần xác định ngoại lệ đối với thành viên private/protected.
Một biểu thức có biến optional sau if kiểm tra null, checker cho phép truy cập field, plugin không hiểu lý do; cần phân tích control-flow narrowing.
Một đối tượng có discriminated union được kiểm tra qua tag, checker narrowing theo nhánh switch nhưng tool vẫn hiển thị union nguyên; cần đọc flow node và type tại vị trí.
Một callback bất đồng bộ sửa biến giữa hai lần đọc, tác giả giả định narrowing từ kiểm tra trước luôn được giữ; cần xác định giới hạn phân tích control flow.
Một biến được kiểm tra bằng typeof trước phép gọi nhưng checker vẫn báo lỗi vì union chứa object callable và không callable; cần xác định điều kiện narrowing.
Một hàm có nhánh luôn throw, checker suy luận loại nhánh chết khỏi union return, công cụ đếm mọi return như nhau; cần phân tích reachability và never.
Một API dùng assertion function để xác minh dữ liệu, phía sau checker tin kiểu đã được thu hẹp; cần xác định tác động signature assertions tới control-flow graph.
Một đoạn mã dùng type predicate sai so với runtime behavior, compiler vẫn chấp nhận narrowing; cần phân biệt bảo đảm của checker với kiểm chứng logic runtime.
Một function generic dùng keyof và lookup type, plugin không tính ràng buộc giữa key và value nên báo false positive; cần quan sát constraint propagation.
Một biến type unknown được gán vào string không qua kiểm tra và checker báo lỗi, nhưng plugin coi unknown giống any; cần phân biệt semantics của hai loại type.
Một optional property được gán undefined, lỗi chỉ xuất hiện khi bật exactOptionalPropertyTypes; cần đối chiếu cấu hình và trạng thái trường vắng mặt.
Một phép tra phần tử mảng theo index không kiểm tra biên, checker thêm undefined khi bật noUncheckedIndexedAccess; cần xác định đường tạo type kết quả.
Một codebase bật strictNullChecks và nhận lỗi mới ở các truy cập có thể null, plugin không cập nhật loại type; cần xác định ảnh hưởng option tới flow analysis.
Một dự án đổi target và lib làm một API toàn cục xuất hiện trong completion hoặc mất đi; cần xác định vai trò declaration lib tiêu chuẩn trong chương trình.
Một thư viện phụ thuộc DOM type trong môi trường Node.js, editor gợi ý window dù runtime không có; cần phân biệt type checker với đối tượng môi trường chạy.
Một package có d.ts tuyên bố hàm trả string nhưng runtime trả number, type checker pass; cần đánh giá giới hạn của khai báo kiểu và bài kiểm thử hành vi.
Một biến any đi qua nhiều helper làm checker không phát hiện sai property, nhà phát triển tưởng compiler đã chứng minh đúng; cần xác định điểm mất thông tin kiểu.
Một biểu thức as Type xóa lỗi checker nhưng runtime vẫn không chuyển đổi giá trị; cần phân biệt type assertion với thao tác được emitter sinh ra.
Một API dùng satisfies để giữ type hẹp của object mà vẫn kiểm tra shape, plugin cho rằng đó là cast thay đổi object; cần xác định ảnh hưởng type-checking và emit.
Một kiểu recursive conditional quá sâu gây thông báo instantiation excessively deep, dự án tưởng lỗi cú pháp; cần phân loại nguyên nhân ở type checker.
Một file dùng template literal types kết hợp nhiều union và checker phản hồi chậm, cần xác định nguồn bùng nổ số kết hợp kiểu và phép đo thời gian check.
Một chương trình có generic inference thay đổi sau refactor nhưng đầu ra JavaScript không đổi, cần xác định chỗ nào của compiler gây thay đổi diagnostic.
Một thư viện đổi phương thức overload mà vẫn giữ runtime logic, hàng loạt caller nhận lỗi type; cần xác định trách nhiệm checker và tác động tương thích API.
Một project có circular type alias được báo lỗi trong khi kiểu recursive qua property hợp lệ; cần phân biệt ngữ nghĩa tham chiếu vòng của hệ kiểu.
Một lớp dùng definite assignment assertion cho field, checker không báo chưa gán nhưng runtime đôi lúc undefined; cần phân biệt hợp đồng static và invariant runtime.
Một kiểu const enum được compile khác theo cấu hình hoặc nguồn import .d.ts, output gây lệch giá trị runtime; cần xác định ranh giới inline type-level và codegen.
Một IDE hiển thị hai lỗi cùng dòng, một lỗi có code parse và lỗi còn lại type mismatch; cần phân loại giai đoạn cung cấp từng diagnostic trước khi gộp.
Một công cụ CI dùng getSyntacticDiagnostics để quyết định pass build, bỏ lọt lỗi assignability; cần xác định đầy đủ các loại diagnostic cần thu thập.
Một plugin editor chỉ gọi getSemanticDiagnostics mà bỏ qua parse error, lỗi dấu ngoặc không xuất hiện; cần thiết kế thứ tự thu thập diagnostic từ compiler.
Một build có lỗi cấu hình tsconfig nhưng source không có lỗi, CI báo thành công vì chỉ kiểm tra diagnostics của file; cần xác định nơi nhận option và global diagnostics.
Một ứng dụng hiển thị diagnostic chỉ dùng messageText như string, khi message là DiagnosticMessageChain lại in object; cần xác định cách flatten nội dung thông báo.
Một lỗi compiler liên quan nhiều file và một diagnostic có relatedInformation, UI chỉ hiển thị vị trí chính gây khó sửa; cần xác định dữ liệu liên kết lỗi.
Một extension gạch chân vị trí diagnostic bằng offset byte UTF-8, dấu tiếng Việt làm vùng bôi lệch; cần xác định đơn vị start và length được compiler dùng.
Một công cụ sửa lỗi tự động dựa hoàn toàn vào văn bản tiếng Anh của diagnostic, phiên bản mới đổi wording làm mất rule; cần xác định vai trò diagnostic code.
Một môi trường nhiều tsconfig nhận lỗi khác nhau cho cùng file, nhóm so sánh kết quả mà không lưu compiler options; cần xác định bối cảnh Program ảnh hưởng chẩn đoán.
Một project khai báo types package nhưng TypeScript không tìm thấy declaration dù import path tồn tại, cần điều tra type roots và module resolution thay vì sửa parser.
Một module ESM dùng package exports và moduleResolution khác nhau giữa editor với CLI, import hợp lệ nơi này nhưng lỗi nơi kia; cần xác định thuật toán phân giải module.
Một monorepo dùng paths alias trỏ về source nhưng runtime Node.js không hiểu alias, type checker pass và chương trình lỗi khi chạy; cần phân biệt resolution lúc build và runtime.
Một thư viện có hai bản khai báo type cho ESM và CommonJS, consumer nhận type không đúng nhánh; cần xác định ảnh hưởng module format và điều kiện package resolution.
Một chương trình thêm ambient declaration cho thư viện chưa có type, checker hết lỗi nhưng code runtime vẫn thiếu hàm; cần phân biệt declaration augmentation với implementation.
Một project bật skipLibCheck, lỗi bên trong .d.ts của dependency không còn hiển thị như trước; cần xác định phạm vi kiểm tra bị bỏ qua và rủi ro.
Một test compiler ghi nhận semantic diagnostic trùng sau nhiều lần update SourceFile, cần xác định quản lý vòng đời Program và cache diagnostic.
Một codebase bật noEmitOnError, khi có lỗi kiểu thì không tạo file JavaScript; cần phân biệt diagnostic phase và chính sách emit trong cấu hình.
Một tool viết compiler API trực tiếp nhưng luôn gọi program.emit ngay cả khi diagnostic có lỗi, dẫn đến output JS vẫn sinh; cần xác định điều kiện phát sinh code.
Một thư viện dùng type annotation phức tạp, output JavaScript không còn bất cứ type nào; cần xác định trách nhiệm của emitter đối với type-only syntax.
Một lớp dùng optional chaining trên target cũ, bản JS output có nhiều biểu thức kiểm tra null hơn source; cần truy ngược phép hạ cú pháp theo target.
Một build thay target từ ESNext xuống ES5 làm cú pháp class và async thay đổi mạnh, nhưng tác giả chỉ so file nguồn; cần xác định pha transformation trong emitter.
Một module dùng import type nhưng output JavaScript không có import tương ứng; runtime không tải dependency như mong đợi, cần kiểm tra loại import và chính sách emit.
Một file TypeScript chỉ import type từ module có side effect, sau biên dịch side effect không chạy; cần phân biệt type dependency với runtime dependency.
Một project bật verbatimModuleSyntax, các import/export không phù hợp với module config tạo lỗi khác trước; cần xác định sự phối hợp giữa checker và emitter.
Một ứng dụng đổi module output từ CommonJS sang ES modules nhưng package.json không đổi, Node.js báo lỗi runtime; cần phân biệt codegen module và cách nạp module.
Một project bật esModuleInterop khiến một số import default được emit với helper mới, output khác snapshot; cần xác định trách nhiệm interop transform.
Một ứng dụng TSX dùng jsx option khác trong tsconfig, output chuyển từ lời gọi JSX runtime này sang runtime khác; cần đối chiếu parser AST và phép biến đổi emit.
Một thư viện dùng decorator và metadata phụ thuộc cờ cấu hình, sau nâng toolchain JS output khác mong đợi; cần tách syntax parsing với cách compiler phát sinh code.
Một build dùng downlevelIteration cho vòng lặp trên iterable khi target cũ, output tăng helper và kích thước bundle; cần đánh giá điều kiện emit và hành vi runtime.
Một dự án dùng const enum qua dependency được khai báo ambient, output có biểu thức giá trị không như kỳ vọng; cần kiểm tra cấu hình và giới hạn emit của enum.
Một extension muốn chèn logging vào mọi function qua AST transform, nhưng biến đổi làm rơi source map; cần xác định bước liên kết node gốc và vị trí mới.
Một tool dùng transformer thay expression nhưng tạo node với cấu trúc không hợp lệ, printer phát sinh mã vỡ; cần xác định bất biến của AST trước emit.
Một transform xóa import dùng ở runtime vì chỉ tra tên type qua checker, ứng dụng báo module missing; cần xác định ranh giới type-only và value usage.
Một chương trình muốn emit riêng .d.ts nhưng hiện tsc tạo thêm JS, cần xác định quan hệ declaration, emitDeclarationOnly và noEmit trong cấu hình.
Một thư viện xuất hàm generic nhưng .d.ts được sinh mất constraint khi đi qua code generator tùy chỉnh; cần so sánh signature type với declaration emit.
Một class có private field dùng kiểu nội bộ không export, declaration emitter báo không đặt tên được type; cần xác định điều kiện các kiểu public diễn đạt được trong .d.ts.
Một package muốn giữ API public ổn định nhưng declaration emit vô tình lộ tên kiểu nội bộ, bản sau khó đổi; cần xác định phạm vi public surface của .d.ts.
Một dự án dùng stripInternal cùng chú thích đặc biệt rồi thấy vài member không xuất hiện trong .d.ts; cần đánh giá cam kết của cờ và an toàn API sau emit.
Một thư viện xuất default function qua re-export phức tạp, .d.ts generated khác hướng dẫn sử dụng; cần truy vết declaration và alias qua binder, checker, emitter.
Một nhóm chạy emitDeclarationOnly khi project có lỗi semantic vẫn thấy tệp khai báo được tạo, cần xác định noEmitOnError và mức tin cậy đầu ra.
Một dự án tạo sourcemap nhưng khi debug JavaScript được transform, điểm dừng trỏ sai TypeScript line; cần phân tích ánh xạ giữa node nguồn và emitted code.
Một file .d.ts được copy thủ công không tương ứng JS build mới khiến editor gợi ý API không tồn tại; cần thiết kế kiểm chứng đồng bộ hai artifact.
Một compiler plugin chèn import sau khi checker chạy nhưng không cập nhật symbol table, output JS chạy được song editor không hiểu symbol; cần xác định vị trí tích hợp.
Một tool muốn lấy AST rồi format lại theo style ban đầu, nhưng TypeScript printer không tái tạo mọi trivia; cần xác định tiêu chí output thay vì sao chép source.
Một project có module kết nối vòng tròn, compiler vẫn emit file dù runtime loader có thể không xử lý đúng; cần phân biệt kiểm tra module với ngữ nghĩa khi chạy.
Một gói dùng declarationMap để editor từ .d.ts chuyển tới file .ts gốc, nhưng mapping sai sau publish; cần xác định các artifact và đường dẫn nguồn.
Một ứng dụng bật sourceMap cùng inlineSources nhưng công cụ bảo mật phát hiện code gốc trong bundle; cần đánh giá nội dung artifact phát hành và cấu hình build.
Một compiler host ghi file emit vào đường dẫn ảo, nhưng tsc mặc định tạo file ở đĩa ngoài ý muốn; cần xác định trách nhiệm writeFile và nơi nhận output.
Một package có hai output ESM và CommonJS nhưng dùng chung .d.ts cho module resolution khác nhau, consumer thấy import lỗi; cần xác định quan hệ giữa declaration và từng entrypoint.
Một pipeline tạo API docs bằng cách in trực tiếp AST type node, bỏ qua kiểu suy luận trong declaration emitter; cần xác định nguồn kiểu public được xuất ra.
Một thư viện xuất kiểu alias có phụ thuộc private module, khi emit .d.ts consumer không resolve được tên; cần xác định phụ thuộc public trong declaration output.
Một nhóm thay đổi outDir khi build nhưng declarationMap vẫn trỏ đường dẫn cũ, go-to-definition lỗi sau publish; cần đối chiếu cấu hình emit và cấu trúc package.
Một công cụ gắn source map cho các transform tự viết nhưng giữ vị trí node cũ sau khi xóa biểu thức, debugger bị lệch; cần đánh giá hợp đồng vị trí synthetic node.
Một thư viện chỉ kiểm tra JavaScript được emit mà quên kiểm tra .d.ts, bản nâng cấp vô tình làm hỏng type API của consumer; cần định nghĩa tiêu chí build đầu ra kép.
Một project cấu hình incremental nhưng build thứ hai vẫn check toàn bộ source, cần xác định điều kiện cache hợp lệ và trạng thái .tsbuildinfo.
Một pipeline xóa file .tsbuildinfo giữa các lần chạy rồi thắc mắc vì sao không nhanh lên; cần xác định vai trò dữ liệu build và vòng đời cache.
Một monorepo dùng project references và tsc --build, sửa package nhỏ nhưng nhiều package downstream rebuild; cần đánh giá phụ thuộc public signature và invalidation.
Một package chỉ thay phần thân hàm không đổi .d.ts, nhưng consumer bị check lại toàn bộ; cần xác định chiến lược kiểm chứng signature và trạng thái builder.
Một file .d.ts của package thay tên export, incremental compiler không nhận ra vì build cache bị chia sẻ sai; cần xác định ranh giới cache theo dự án.
Một service liên tục sinh tệp khai báo cùng đường dẫn, watcher bỏ lỡ thay đổi nhanh; editor báo kiểu cũ, cần đánh giá phát hiện thay đổi và invalidation.
Một IDE truyền snapshot source mới nhưng không cập nhật getScriptVersion cho file đã sửa, Language Service trả completion cũ; cần xác định hợp đồng version.
Một plugin tạo LanguageServiceHost nhưng getScriptSnapshot luôn trả dữ liệu cũ sau thay đổi buffer, diagnostic không cập nhật; cần xác định trách nhiệm host.
Một tool tạo Program mới cho từng lần gõ mà không tái sử dụng SourceFile, CPU và RAM tăng mạnh; cần xác định khả năng dùng incremental program hoặc Language Service.
Một ứng dụng tổ chức dự án ảo với CompilerHost tùy chỉnh nhưng fileExists trả khác readFile, module resolution lỗi ngẫu nhiên; cần xác định hợp đồng filesystem.
Một build mở nhiều phiên compiler trên cùng cache .tsbuildinfo và ghi đè nhau, một số lần nhận diagnostics cũ; cần xác định phạm vi sở hữu cache và đồng bộ.
Một monorepo thay đổi tsconfig paths nhưng watcher chỉ nghe file .ts, Language Service vẫn giải quyết import theo map cũ; cần xác định invalidation cấu hình.
Một plugin không khai báo getCompilationSettings đúng với CLI, cùng source cho kết quả diagnostics khác; cần xác định cấu hình Program trong môi trường editor.
Một dự án dùng createIncrementalProgram nhưng bỏ qua thông tin build trạng thái cũ, lần chạy nào cũng tốn CPU; cần kiểm tra đường dữ liệu builder tái sử dụng.
Một task compiler nhận thay đổi của một file nhưng cũng đổi option strict, vẫn reuse check cache cũ; cần xác định phạm vi option làm vô hiệu kết quả.
Một monorepo có hàng nghìn file, Language Service giữ DocumentRegistry chung, plugin lại tạo registry riêng cho từng tab và RAM tăng; cần đánh giá chia sẻ SourceFile.
Một extension mở hai project có compiler options khác nhau nhưng chia sẻ snapshot thiếu khóa phân biệt, AST của file bị parse sai; cần xác định ranh giới cache.
Một build sửa declaration file của dependency trong node_modules nhưng watch mode không phát hiện, cần đánh giá chiến lược theo dõi file và ảnh hưởng hiệu năng.
Một compiler custom dùng watchProgram nhưng giữ tham chiếu Program cũ sau lần rebuild; diagnostics không tương ứng editor, cần xác định vòng đời builder mới.
Một package dùng composite project refs nhưng rootDir không bao phủ source được tham chiếu, build báo lỗi khác tsc đơn; cần xác định điều kiện build graph.
Một pipeline sửa public type của một package và test ở package khác, nhưng chỉ build package hiện tại; báo pass dù consumer lỗi, cần xác định mức kiểm chứng references.
Một compiler host tùy chỉnh lưu signature cache nhưng dựa vào mtime ổ mạng có độ phân giải thấp, chỉnh sửa bị bỏ sót; cần chiến lược versioning tin cậy.
Một code action áp dụng sửa mã vào editor rồi ngay lập tức yêu cầu diagnostics, Language Service vẫn trả lỗi cũ; cần xác định thứ tự snapshot update và request.
Một plugin autocomplete sau dấu chấm trong union type bỏ qua narrowing tại vị trí con trỏ; cần xác định checker context mà completions sử dụng.
Một editor tra quick info cùng identifier trước và sau if type guard cho kết quả khác; cần xác định sự phụ thuộc thông tin semantic vào node position.
Một dự án điều hướng definition của import alias nhưng đi tới file khai báo cục bộ thay vì symbol gốc; cần phân biệt definition và alias target.
Một thao tác find references theo text bắt cả string literal không liên quan, trong khi Language Service chính xác hơn; cần xác định cách dùng symbol.
Một extension rename exported symbol nhưng không cập nhật hết consumer, cần kiểm tra graph tham chiếu và các trường hợp alias hoặc re-export.
Một IDE cung cấp completion thiếu member generic sau khi người dùng sửa type parameter, có thể đang dùng Program cũ; cần xác định hợp đồng cập nhật cache types.
Một Language Service dùng DocumentRegistry từ hai editor instance nhưng không release source file đã đóng, RAM tăng nhiều ngày; cần xác định lifecycle và cleanup.
Một plugin lưu Node AST trong cache qua nhiều lần edit rồi gọi checker của Program mới, kết quả sai hoặc crash; cần xác định danh tính node gắn với Program.
Một ứng dụng gọi Language Service getSemanticDiagnostics sau mỗi phím gõ, độ trễ editor tăng; cần xác định debounce và phân tầng syntactic/semantic diagnostics.
Một editor cần inlay hints cho generic inference, nhưng plugin chỉ đọc annotation trong source; cần xác định cách hỏi checker lấy type suy luận.
Một code fix sửa nhiều import bằng text edit từ version file cũ, chồng lên code mới gõ; cần xác định cách kiểm chứng version trước áp thay đổi.
Một project có hàng nghìn declaration files, editor khởi động chậm nhưng tsc build bình thường; cần đánh giá cách Language Service lập chỉ mục và quản lý cache.
Một IDE mở file TypeScript chưa lưu ra đĩa, CompilerHost chỉ đọc file hệ thống nên check bản cũ; cần xác định ưu tiên snapshot buffer trên disk.
Một editor hỗ trợ JavaScript checkJs và JSDoc nhưng plugin ép file thành ScriptKind.TS, diagnostics không khớp tsc; cần phân biệt cấu hình ngôn ngữ.
Một chức năng go-to-definition trong JS project bật allowJs nhưng thiếu declaration type cho dependency, đi sai vị trí; cần xác định đồ thị symbol và file nguồn.
Một plugin tìm module references dùng đường dẫn tương đối thay vì canonical path; Windows coi hai file khác hoa thường là hai module, cần xác định chuẩn hóa.
Một chương trình xây plugin LanguageServiceHost không cập nhật script file names khi thêm tệp mới, completion không thấy symbol; cần xác định lúc invalidation project graph.
Một tool CLI lấy chữ ký export qua checker.getTypeAtLocation ở declaration nhưng API public cần kiểu của symbol ở vị trí khác; cần xác định cách chọn type có ngữ cảnh.
Một công cụ dùng checker.typeToString để sinh API docs, kết quả hiển thị khác giữa các bản TypeScript dù ngữ nghĩa tương đương; cần đánh giá độ ổn định format.
Một bài kiểm tra compiler dùng createSourceFile rồi hỏi type mà không tạo Program hoặc checker, kết quả rỗng; cần xác định dữ liệu từng pha cung cấp.
Một lint rule cần phát hiện property access tới API nguy hiểm theo symbol thay vì tên, nhưng chỉ duyệt AST node text; cần thiết kế đường lấy symbol từ checker.
Một transform plugin tạo SourceFile mới nhưng bỏ qua setParentNodes ở chế độ phân tích, traversal cần parent không hoạt động; cần xác định yêu cầu cấu trúc AST.
Một chương trình gọi createProgram với custom module resolution host nhưng chỉ triển khai readFile, import thất bại; cần xác định giao diện CompilerHost.
Một công cụ sinh declaration bằng Printer trực tiếp từ AST nguồn, nhưng output vẫn có method body và không đúng hợp đồng .d.ts; cần phân biệt printing và declaration emit.
Một plugin tách import bằng regex rồi chỉnh sửa mã, làm hỏng import có comment và import assertion; cần xác định vì sao AST và checker đáng tin hơn.
Một CI dùng tsconfig giống editor nhưng compiler version khác, lỗi conditional type chỉ xuất hiện một nơi; cần xác định cách ghi nhận compiler version và reproduction.
Một thư viện custom transformer chỉ được test trên vài SyntaxKind, khi gặp node syntax mới bị bỏ qua; cần thiết kế fallback và test tương thích.
Một hệ thống cần đo thời gian scanner, parser, binder, checker, emitter nhưng chỉ quan sát tổng build time; cần thiết kế performance instrumentation theo pha.
Một dự án sau refactor có parse time giảm nhưng checker time tăng mạnh, tổng build chậm hơn; cần phân biệt kích thước AST với độ phức tạp type computation.
Một editor có nhiều language-service request đồng thời trên dự án đang thay đổi, diagnostics và completion từ hai version bị trộn; cần xác định quản lý phiên bản.
Một công cụ compiler API sinh JS và .d.ts từ source động nhưng output emit thành công dù lỗi semantic; cần định nghĩa cổng chất lượng trước publish.
Một hệ thống xây SourceFile cache theo đường dẫn nhưng không theo ScriptTarget, dùng lại AST sau khi đổi compiler option; cần xác định khóa cache và trường hợp phải parse lại.
Một ứng dụng phân tích symbol từ checker.getSymbolAtLocation nhưng lưu object Symbol lâu hơn Program được cập nhật; cần xác định giới hạn tái sử dụng semantic data.
Một plugin editor ghi diagnostics sang LSP nhưng chuyển sai line/character từ compiler, gặp emoji sẽ tô sai đoạn; cần xác định hệ tọa độ của hai giao thức.
Một build tăng dần được đo nhanh hơn nhưng artifact .d.ts vẫn cũ sau khi thay signature, cần xác định độ đúng output trước khi chấp nhận tối ưu cache.
Một dự án dùng compiler API để chuyển TSX sang JavaScript, nhưng công cụ bỏ qua parsing context của JSX và emitter tạo output sai; cần so sánh AST trước và sau transform.
Một nhóm muốn kiểm chứng behavior của compiler trên nhiều version, nhưng chỉ so chuỗi diagnostic và số dòng output; cần định nghĩa tiêu chí semantic, AST và emit ổn định.
