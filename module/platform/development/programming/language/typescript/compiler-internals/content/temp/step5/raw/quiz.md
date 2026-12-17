Khi scanner TypeScript đọc chuỗi mã nguồn, sản phẩm trực tiếp hữu ích nhất cho parser là gì?
A. Cây AST chứa các khai báo đã được phân giải kiểu
B. Chuỗi token có loại cú pháp và vị trí trong nguồn
C. Bảng symbol lưu mọi liên kết tên giữa các module
D. Tập tệp JavaScript đã được loại bỏ chú thích kiểu
Đáp án đúng: B

Khi cần dựng AST từ một tệp TypeScript độc lập, API nào phù hợp trước khi có Program?
A. ts.createProgram với toàn bộ rootNames và options
B. ts.createPrinter với kiểu xuống dòng mong muốn
C. ts.createScanner với cấu hình bỏ qua trivia
D. ts.createSourceFile với văn bản và ScriptTarget
Đáp án đúng: D

Một công cụ muốn phân biệt Identifier với PropertyAccessExpression trong AST; thuộc tính nào cho biết loại node?
A. node.flags ứng với nội dung type annotation
B. node.kind thuộc enum SyntaxKind tương ứng
C. node.pos ứng với định danh đã phân giải
D. node.parent ứng với tên của biểu thức cha
Đáp án đúng: B

Trước khi truy cập arguments trên một AST node, kiểm tra nào xác nhận đó là CallExpression?
A. ts.isIdentifier(node) kiểm tra đúng dạng nút
B. ts.isNewExpression(node) kiểm tra đúng dạng nút
C. ts.isCallExpression(node) kiểm tra đúng dạng nút
D. ts.isPropertyAccessExpression(node) kiểm tra nút
Đáp án đúng: C

Muốn thăm các node con trực tiếp trong AST mà không tự liệt kê trường cú pháp, API nào thích hợp?
A. ts.getPreEmitDiagnostics(program) để duyệt con
B. checker.getTypeAtLocation(node) để duyệt con
C. program.getSourceFiles() để duyệt node con
D. ts.forEachChild(node, visitor) để duyệt node con
Đáp án đúng: D

Khi hiển thị vị trí token bỏ khoảng trắng và comment đầu node, nên phân biệt getStart với pos ra sao?
A. getStart thường bỏ trivia đầu còn pos có thể gồm
B. pos luôn bỏ trivia đầu còn getStart giữ nguyên
C. getStart trả số dòng còn pos trả số cột
D. pos là byte offset còn getStart là ký tự UTF-8
Đáp án đúng: A

Một công cụ cần lần từ identifier con về node cha trong AST tạo bởi createSourceFile; cấu hình nào liên quan?
A. Bật noEmitOnError khi tạo SourceFile ban đầu
B. Bật declarationMap khi tạo SourceFile ban đầu
C. Bật setParentNodes khi tạo SourceFile ban đầu
D. Bật incremental khi tạo SourceFile ban đầu
Đáp án đúng: C

Một tệp thiếu dấu ngoặc khiến parser phát hiện lỗi cú pháp; Program cung cấp chẩn đoán phù hợp qua hàm nào?
A. program.getSyntacticDiagnostics(sourceFile)
B. program.getSemanticDiagnostics(sourceFile)
C. program.getDeclarationDiagnostics(sourceFile)
D. program.getOptionsDiagnostics() cho SourceFile
Đáp án đúng: A

Trong pipeline của TypeScript, binder chủ yếu làm việc gì với khai báo và phạm vi tên?
A. Chuyển AST sang mã JavaScript theo target
B. Tính kiểu cuối cùng cho mọi biểu thức đầu vào
C. Đọc dần ký tự nguồn và chia thành token
D. Liên kết khai báo vào symbol trong từng scope
Đáp án đúng: D

Hai khai báo interface hợp lệ cùng tên xuất hiện trong một module; binder thường thể hiện chúng thế nào?
A. Liên kết các khai báo vào một symbol chung
B. Tạo hai symbol độc lập cho hai tên giống nhau
C. Chọn khai báo cuối rồi xóa khai báo đầu
D. Chuyển cả hai interface thành class trong AST
Đáp án đúng: A

Khi dùng Compiler API để lấy symbol gắn với identifier đã được phân giải, lời gọi nào phù hợp?
A. checker.getTypeAtLocation(identifier)
B. checker.getSymbolAtLocation(identifier)
C. checker.typeToString(identifier)
D. program.getSyntacticDiagnostics(identifier)
Đáp án đúng: B

Khi cần tìm kiểu được checker suy ra tại một expression AST, API nào cung cấp đối tượng Type?
A. checker.getTypeAtLocation(expression)
B. checker.getSymbolAtLocation(expression)
C. program.getSourceFile(expression)
D. ts.getOriginalNode(expression)
Đáp án đúng: A

Muốn hiển thị kiểu đã suy luận dưới dạng chuỗi dễ đọc để gắn vào báo cáo, nên dùng API nào?
A. checker.typeToString(type) trên Type đã có
B. checker.getSymbolAtLocation(type) trên Type
C. program.getSourceFile(type) trên Type đã có
D. ts.createPrinter(type) trên Type đã có
Đáp án đúng: A

Với nhánh if kiểm tra typeof x === "string", checker sẽ xử lý kiểu union của x ra sao?
A. Giữ nguyên union x trong mọi nhánh điều khiển
B. Thay khai báo ban đầu của x thành kiểu string
C. Thu hẹp union ở nhánh đúng theo typeof
D. Xóa nhánh sai khỏi AST trước khi kiểm tra kiểu
Đáp án đúng: C

Khi tham số x của callback được suy ra từ chữ ký phương thức map, hiện tượng đó là gì?
A. Lexical scanning dựa trên tên biến trong callback
B. Contextual typing theo kiểu được kỳ vọng
C. Module binding dựa trên tên file đã import
D. Declaration emit dựa trên nội dung JavaScript
Đáp án đúng: B

Vì sao một object literal có đủ các trường cần thiết có thể gán cho kiểu interface tương ứng?
A. Checker yêu cầu cùng tên constructor lúc chạy
B. Checker xét cấu trúc các thành viên tương thích
C. Binder ép đối tượng thành instance của interface
D. Emitter tự thêm interface vào JavaScript được sinh
Đáp án đúng: B

Khi code thiếu dấu đóng ngoặc và đồng thời dùng sai kiểu đối số, phân loại nào khớp các chẩn đoán?
A. Semantic cho cú pháp, syntactic cho lỗi kiểu
B. Declaration cho cú pháp, options cho lỗi kiểu
C. Syntactic cho cú pháp, semantic cho lỗi kiểu
D. Options cho cú pháp, declaration cho lỗi kiểu
Đáp án đúng: C

Muốn lấy nhanh tập chẩn đoán trước khi phát sinh output cho toàn Program, dùng hàm tiện ích nào?
A. ts.createPrinter(program) lấy nhiều loại lỗi
B. ts.getPreEmitDiagnostics(program) tổng hợp lỗi
C. ts.createScanner(program) lấy nhiều loại lỗi
D. ts.factory.createNodeArray(program) lấy nhiều lỗi
Đáp án đúng: B

Trong tsconfig, tùy chọn target tác động chủ yếu đến điều gì ở bước emit JavaScript?
A. Kiểu thuật toán tra cứu module node_modules
B. Danh sách khai báo global thư viện nền tảng
C. Thư mục chứa kết quả .d.ts của package
D. Mức cú pháp JS đích và các phép hạ cấp phù hợp
Đáp án đúng: D

Khi muốn sinh module CommonJS thay vì ESM từ cùng mã TS, tùy chọn compiler nào liên quan nhất?
A. target điều khiển định dạng module được emit
B. lib điều khiển định dạng module được emit
C. module điều khiển định dạng module được emit
D. types điều khiển định dạng module được emit
Đáp án đúng: C

Dự án đặt lib bao gồm DOM để checker nhận diện document, nhưng chạy trên Node.js bị ReferenceError; giải thích nào đúng?
A. target mặc định xóa mọi global khi build sang JS
B. moduleResolution bỏ import tới runtime của DOM
C. sourceMap ẩn các thuộc tính DOM khỏi Node.js
D. lib chỉ thêm khai báo kiểu, không tạo DOM khi chạy
Đáp án đúng: D

Khi một import không tìm thấy module tương ứng, tùy chọn nào quyết định chiến lược tìm module trong dự án?
A. moduleResolution quyết định cách tìm import
B. module điều khiển cách tra đường dẫn import
C. target điều khiển cách tra đường dẫn import
D. sourceMap điều khiển cách tra đường dẫn import
Đáp án đúng: A

Một project cần kiểm tra kiểu và báo lỗi nhưng không xuất tệp JS hoặc khai báo; tùy chọn nào phù hợp?
A. noEmitOnError chỉ dừng emit nếu có lỗi
B. declaration chỉ chuyển output thành .d.ts
C. sourceMap chỉ chuyển output thành .map
D. noEmit dừng phát sinh các file đầu ra
Đáp án đúng: D

Thư viện muốn phát hành chữ ký kiểu để dự án TS khác sử dụng mà không lộ triển khai; tùy chọn nào sinh .d.ts?
A. sourceMap bật sinh file khai báo .d.ts
B. removeComments bật sinh khai báo .d.ts
C. allowJs bật sinh file khai báo .d.ts
D. declaration tạo ra file khai báo .d.ts
Đáp án đúng: D

Đã bật declaration và cần chỉ sinh .d.ts mà không xuất JavaScript; tùy chọn bổ sung nào phù hợp?
A. declarationMap chỉ emit phần khai báo
B. stripInternal chỉ emit phần khai báo
C. emitDeclarationOnly chỉ sinh khai báo kiểu
D. inlineSources chỉ emit phần khai báo
Đáp án đúng: C

Khi debug sử dụng tệp .d.ts của package và muốn bản đồ tới file nguồn khai báo, tùy chọn nào tạo .d.ts.map?
A. sourceMap tạo bản đồ cho declaration
B. inlineSourceMap tạo bản đồ declaration
C. declarationMap tạo bản đồ .d.ts.map
D. rootDir tạo bản đồ cho declaration
Đáp án đúng: C

Khi debugger cần ánh xạ JavaScript phát sinh trở lại TypeScript, compiler option nào tạo file .js.map?
A. sourceMap tạo bản đồ từ JS về nguồn TS
B. declarationMap tạo bản đồ từ JS về TS
C. inlineSources tự tạo file bản đồ .js.map
D. outDir tự tạo bản đồ từ JS về nguồn TS
Đáp án đúng: A

Nếu dự án không muốn phát sinh bất kỳ output mới nào khi có chẩn đoán lỗi, tùy chọn nào liên quan?
A. noEmit chỉ ngăn output khi gặp lỗi
B. skipLibCheck ngăn ghi output khi có lỗi
C. noEmitOnError chặn emit khi có lỗi
D. isolatedModules ngăn ghi output khi lỗi
Đáp án đúng: C

Một thuộc tính kiểu viết trong mã TypeScript biến mất khi xem JavaScript đã emit; diễn giải nào đúng?
A. Kiểu tĩnh được nhúng vào mọi object ở runtime
B. Kiểu tĩnh thường bị xóa khi phát sinh JavaScript
C. Binder chuyển annotation thành phép kiểm tra khi chạy
D. Checker tự viết validator JS cho từng interface
Đáp án đúng: B

Muốn viết transformer thay đổi AST trước khi in output mà không sửa trực tiếp node gốc, nên dùng phương pháp nào?
A. Sửa thủ công trường kind trên node đã parse
B. Thay symbol của checker bằng chuỗi mã nguồn
C. Dùng ts.factory và trả về node mới phù hợp
D. Cập nhật pos và end rồi bỏ mọi node con
Đáp án đúng: C

Khi có Program hợp lệ và muốn phát sinh JS theo CompilerOptions và writeFile, API chính nào được gọi?
A. program.getTypeChecker() để phát sinh file
B. program.emit() tạo đầu ra theo cấu hình
C. program.getRootFileNames() để phát sinh file
D. program.getSourceFiles() để phát sinh file
Đáp án đúng: B

Trong build tăng dần của TypeScript, API nào hỗ trợ tái sử dụng trạng thái biên dịch khi nguồn thay đổi?
A. ts.createIncrementalProgram tái dùng trạng thái
B. ts.createSourceFile với parse options
C. ts.createScanner với scanner options
D. ts.createPrinter với printer options
Đáp án đúng: A

File .tsbuildinfo được tạo bởi cấu hình incremental dùng để lưu dạng thông tin gì giữa các lần build?
A. Metadata trạng thái và phụ thuộc cho build
B. Tập JS runtime dùng thay thế toàn bộ output cũ
C. Bản đồ source map liên kết JS với file TS
D. Danh sách test case và kết quả của chương trình
Đáp án đúng: A

Trong monorepo có nhiều thư viện TS phụ thuộc nhau, cặp project references và composite hữu ích để làm gì?
A. Tự động tải mọi dependency từ npm registry
B. Biến toàn bộ import thành biến global ở runtime
C. Thay mọi khai báo type bằng JavaScript runtime
D. Quản lý phụ thuộc dự án và build từng phần
Đáp án đúng: D

Khi Language Service cần đọc nội dung mở trong editor và phát hiện phiên bản mới, host cần cung cấp gì?
A. ScriptSnapshot và version của từng tệp
B. Emitter và transpile output của mỗi file
C. File sourcemap và declarationMap mỗi file
D. Symbol table và kiểu đã suy ra mỗi file
Đáp án đúng: A

Editor thay nội dung một tệp nhưng Language Service vẫn trả kết quả cũ; tín hiệu nào giúp làm mất hiệu lực cache phù hợp?
A. Giữ getScriptVersion và đổi tên compiler option
B. Tăng getScriptVersion và cung cấp snapshot mới
C. Chỉ gọi createPrinter mà không cập nhật snapshot
D. Chỉ đổi sourceMap mà không cập nhật phiên bản
Đáp án đúng: B

Khi IDE cần gợi ý tên biến hay thuộc tính tại vị trí con trỏ, API Language Service nào phù hợp?
A. getDefinitionAtPosition(file, position) tại vị trí
B. getCompletionsAtPosition(file, position, options)
C. getRenameInfo(file, position, options) tại vị trí
D. getFormattingEditsForRange(file, start, end)
Đáp án đúng: B

Khi người dùng bấm Go to Definition lên identifier, Language Service dùng lời gọi nào phù hợp?
A. getCompletionsAtPosition(file, position)
B. getQuickInfoAtPosition(file, position)
C. getReferencesAtPosition(file, position)
D. getDefinitionAtPosition(file, position)
Đáp án đúng: D

Muốn phân biệt lỗi thiếu dấu ngoặc với lỗi gán sai kiểu trong editor, Language Service có thể lấy loại diagnostics nào?
A. Declaration diagnostics và suggestion diagnostics
B. Config diagnostics và global diagnostics
C. Emitter diagnostics và declaration diagnostics
D. Syntactic diagnostics và semantic diagnostics
Đáp án đúng: D

Một công cụ muốn tự theo dõi thay đổi file và biên dịch lại bằng cơ chế watch của Compiler API, API nào phù hợp?
A. ts.createPrinter với host theo dõi file
B. ts.createScanner với host theo dõi file
C. ts.createWatchProgram với host theo dõi
D. ts.createSourceFile với host theo dõi file
Đáp án đúng: C
