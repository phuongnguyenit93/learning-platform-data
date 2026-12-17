Câu 1: Một dự án TypeScript bật strict trong tsconfig để tăng an toàn kiểu; thay đổi chính của tùy chọn này là gì?
A. Buộc tất cả dependency có mã nguồn TypeScript
B. Bật một nhóm kiểm tra kiểu nghiêm ngặt mặc định
C. Tự chuyển mọi type assertion thành phép kiểm tra runtime
D. Từ chối build nếu thiếu mọi comment giải thích
Đáp án đúng: B

Câu 2: Một nhóm muốn chạy tsc như bước kiểm tra kiểu mà không tạo tệp đầu ra; cấu hình nào đáp ứng trực tiếp yêu cầu?
A. Dùng declaration để chỉ ghi các kiểu trong source
B. Dùng noEmit để không sinh tệp sau bước kiểm tra
C. Dùng outDir để xóa kết quả đã biên dịch trước
D. Dùng sourceMap để loại mọi JavaScript đầu ra
Đáp án đúng: B

Câu 3: Khi hạ target của TypeScript xuống một mức ECMAScript cũ hơn, kết quả nào cần được dự kiến?
A. Mọi package dùng phiên bản Node thấp nhất hiện có
B. Mọi API mới đều được tự động thêm polyfill runtime
C. Tất cả import trở thành câu lệnh require cố định
D. Cú pháp JavaScript phát ra có thể được biến đổi
Đáp án đúng: D

Câu 4: Một ứng dụng chạy trong trình duyệt gặp lỗi kiểu không nhận ra document dù JavaScript vẫn chạy; mục đích của lib DOM là gì?
A. Cung cấp khai báo kiểu cho API của môi trường DOM
B. Thay bộ phân giải module bằng trình duyệt thật
C. Tự đưa toàn bộ DOM API vào trình chạy Node.js
D. Buộc quá trình build chép HTML vào tệp đầu ra
Đáp án đúng: A

Câu 5: Một hàm chấp nhận string nhưng caller truyền null; khi bật strictNullChecks, điều nào phản ánh chính xác hơn?
A. Mọi chuỗi đầu vào mặc định có thể là undefined
B. Null được chuyển thành chuỗi rỗng ngay lúc gọi
C. Kiểm tra kiểu tự sinh câu lệnh throw ở runtime
D. Null cần được khai báo hoặc xử lý tường minh
Đáp án đúng: D

Câu 6: Một ứng dụng truy cập phần tử qua index từ một mảng; noUncheckedIndexedAccess giúp phát hiện khả năng nào?
A. Mọi phần tử của mảng đều bị coi là kiểu any
B. Giá trị đọc theo index có thể là undefined
C. Mảng bị cấm sử dụng các chỉ số số nguyên âm
D. Phép truy cập tự phát sinh lỗi nếu vượt giới hạn
Đáp án đúng: B

Câu 7: Một interface khai báo thuộc tính option?: string, dự án bật exactOptionalPropertyTypes; quy tắc nào đáng chú ý?
A. Mọi optional property trở thành readonly ngầm định
B. Giá trị string được tự động chuyển sang null
C. Thiếu property khác với gán undefined tường minh
D. Property tùy chọn luôn buộc phải có trong object
Đáp án đúng: C

Câu 8: Một tham số hàm không khai báo kiểu và cũng không thể suy luận từ ngữ cảnh; noImplicitAny được dùng để làm gì?
A. Buộc mọi tham số hàm mang một generic type
B. Thay tự động any bằng unknown khi phát hành
C. Cấm dùng từ khóa any ở tất cả chỗ khai báo
D. Báo lỗi cho những vị trí có kiểu any ngầm định
Đáp án đúng: D

Câu 9: Một khối catch đọc trực tiếp message trên biến lỗi sau khi bật useUnknownInCatchVariables; vì sao TypeScript yêu cầu xử lý thêm?
A. TypeScript cấm bắt ngoại lệ nếu không có finally
B. Mọi ngoại lệ được chuyển về chuỗi khi bị bắt
C. Biến catch là unknown và cần thu hẹp kiểu trước
D. Biến catch luôn có kiểu Error với message hợp lệ
Đáp án đúng: C

Câu 10: Một đội bật skipLibCheck để tăng tốc build; phạm vi kiểm tra nào chủ yếu bị bỏ qua?
A. Kiểm tra cú pháp của mọi tệp JavaScript được emit
B. Kiểm tra module import và đường dẫn đầu vào
C. Kiểm tra kiểu trong toàn bộ mã nguồn ứng dụng
D. Kiểm tra kiểu bên trong các tệp khai báo .d.ts
Đáp án đúng: D

Câu 11: Một project còn type error nhưng vẫn sinh JavaScript; tùy chọn nào chặn emit khi có lỗi biên dịch?
A. Dùng pretty để tắt toàn bộ kết quả compiler
B. Dùng allowJs để không phân tích các tệp .ts
C. Dùng noEmitOnError để ngăn xuất khi có lỗi
D. Dùng removeComments để xóa thông báo chẩn đoán
Đáp án đúng: C

Câu 12: Một sản phẩm cần debug mã TypeScript trong trình duyệt sau khi build; sourceMap được dùng để làm gì?
A. Sao chép trực tiếp nội dung .ts vào trình duyệt
B. Ngăn bundler rút gọn tên hàm trong mã JavaScript
C. Tạo ánh xạ từ JavaScript đầu ra về source gốc
D. Chuyển mọi stack trace thành JSON trước khi chạy
Đáp án đúng: C

Câu 13: Một ứng dụng đặt outDir là dist trong tsconfig; tác dụng trực tiếp của cấu hình này là gì?
A. Chỉ định thư mục chứa toàn bộ dependency tải về
B. Chỉ định nơi lưu kiểm thử unit và integration
C. Chỉ định nơi trình chạy bắt buộc tìm mọi import
D. Chỉ định thư mục chứa các tệp compiler xuất ra
Đáp án đúng: D

Câu 14: Một monorepo muốn đặt rootDir cho package TypeScript; tùy chọn này chủ yếu kiểm soát điều gì?
A. Cấu trúc thư mục nguồn tương ứng khi emit đầu ra
B. Phiên bản Node được phép chạy tệp đầu ra
C. Quyền truy cập private giữa các package trong repo
D. Danh sách mọi tệp source được đưa vào chương trình
Đáp án đúng: A

Câu 15: Một nhóm thêm thư mục fixtures vào exclude nhưng file source vẫn import một module trong đó; điều nào đúng với TypeScript?
A. Tệp được import vẫn có thể thuộc chương trình biên dịch
B. Exclude xóa import trước khi compiler kiểm tra kiểu
C. Mọi tệp bị exclude chỉ được nạp vào lúc runtime
D. Exclude chặn tuyệt đối import đến mọi tệp bị liệt kê
Đáp án đúng: A

Câu 16: Một hệ thống dùng transpiler biến đổi từng tệp .ts độc lập và bật isolatedModules; tùy chọn này hỗ trợ điều gì?
A. Chạy mỗi tệp trong một process JavaScript riêng
B. Cảnh báo cấu trúc không an toàn khi biên dịch từng tệp
C. Tách kiểu khai báo ra ngoài mọi tệp đầu vào
D. Buộc toàn bộ project chỉ có một module TypeScript
Đáp án đúng: B

Câu 17: Một thư viện bật verbatimModuleSyntax để kiểm soát import; tác động mong đợi với import type là gì?
A. Import type tự tạo một tệp declaration mới
B. Import type được biến thành require tại thời điểm chạy
C. Mọi import đều được giữ nguyên kể cả type-only
D. Import chỉ dành cho kiểu được loại khỏi JavaScript xuất
Đáp án đúng: D

Câu 18: Một dự án lớn bật incremental trong tsconfig; tác dụng chính của tùy chọn là gì?
A. Làm mọi phép kiểm tra kiểu trở thành kiểm tra runtime
B. Tự chia một package thành nhiều workspace độc lập
C. Lưu thông tin build để tái dùng ở lần biên dịch sau
D. Tự chọn phiên bản compiler mới nhất trong mỗi lần
Đáp án đúng: C

Câu 19: Một dự án TypeScript cần tương tác default import với module CommonJS cũ; esModuleInterop giải quyết phần nào?
A. Biến mọi package CommonJS thành ESM ngay trên ổ đĩa
B. Điều chỉnh cách biên dịch và helper để tương thích import
C. Bảo đảm mọi module CommonJS có default export thật
D. Thay toàn bộ dependency cũ bằng bản TypeScript gốc
Đáp án đúng: B

Câu 20: Một ứng dụng React chọn jsx: react-jsx trong tsconfig; trình biên dịch chủ yếu dùng cấu hình này để làm gì?
A. Dùng cơ chế JSX transform tự động của React runtime
B. Giữ mọi JSX nguyên trạng để browser tự biên dịch
C. Loại mọi React dependency khỏi bundle đầu ra
D. Biến tất cả component thành React class component
Đáp án đúng: A

Câu 21: Một package Node.js có điều kiện exports cho cả ESM và CommonJS; moduleResolution: nodenext giúp TypeScript làm gì?
A. Bỏ qua hoàn toàn trường exports trong package.json
B. Phân giải import theo điều kiện ESM/CJS của Node
C. Chỉ tìm kiểu trong thư mục node_modules/@types
D. Biến tất cả tệp CommonJS thành ESM lúc biên dịch
Đáp án đúng: B

Câu 22: Một ứng dụng dùng bundler hiện đại xử lý import tương đối không ghi phần mở rộng; moduleResolution: bundler phù hợp vì sao?
A. Theo quy tắc phân giải module của công cụ bundler
B. Buộc mọi import tương đối phải ghi đuôi .js như Node
C. Tự đóng gói toàn bộ dependency thay cho công cụ build
D. Luôn chuyển mọi import thành require trong đầu ra
Đáp án đúng: A

Câu 23: Một file TypeScript được phát ra thành ESM trên NodeNext, source muốn import module lân cận; dạng đường dẫn nào thường phù hợp Node ESM?
A. Dùng đuôi .ts bất kể JavaScript đầu ra là gì
B. Dùng đuôi .js tương ứng với tệp sau khi emit
C. Dùng tên package tuyệt đối cho mọi file cùng thư mục
D. Bỏ đuôi vì Node ESM tự dò như CommonJS
Đáp án đúng: B

Câu 24: Một thư viện sử dụng file helper.mts trong chế độ NodeNext; phần mở rộng JavaScript tương ứng khi emit thường là gì?
A. Tệp helper.cjs theo quy ước CommonJS của Node
B. Tệp helper.jsx theo quy ước JSX của trình duyệt
C. Tệp helper.ts giữ nguyên để Node tự biên dịch
D. Tệp helper.mjs theo định dạng ESM của Node.js
Đáp án đúng: D

Câu 25: Trong package.json đặt type là module và dùng module NodeNext; cấu hình này có ảnh hưởng chính nào tới file .ts thông thường?
A. Ảnh hưởng cách xác định ngữ cảnh ESM của file .ts
B. Tự chuyển tất cả dependency sang bản ESM mới nhất
C. Đánh dấu mọi import đều là kiểu và bị xóa khi emit
D. Buộc TypeScript xuất cả hai định dạng ESM và CJS
Đáp án đúng: A

Câu 26: Một monorepo khai báo paths alias @lib/* trong tsconfig, nhưng ứng dụng Node chạy file JS đầu ra không hiểu alias; nhận định nào đúng?
A. Paths biến toàn bộ import alias thành đường dẫn tương đối
B. Paths tự tạo các package thật dưới node_modules khi build
C. Paths bảo đảm Node chạy được alias mà không cần cấu hình
D. Paths hỗ trợ compiler phân giải, không tự sửa import emit
Đáp án đúng: D

Câu 27: Một project sử dụng baseUrl để hỗ trợ module specifier không tương đối; baseUrl chủ yếu xác định điều gì?
A. Nơi compiler lưu bản đồ source để debug
B. Thư mục để ghi JavaScript sau khi biên dịch
C. Phiên bản ECMAScript thấp nhất của ứng dụng
D. Thư mục gốc được xem xét trong phân giải import
Đáp án đúng: D

Câu 28: Một package chỉ công bố các subpath qua trường exports của package.json; consumer import đường dẫn nội bộ không được công bố thì sao?
A. Import có thể bị từ chối do thiếu subpath công bố
B. Compiler tự mở rộng exports cho các file trong package
C. Mọi đường dẫn nội bộ mặc nhiên hợp lệ nếu có file thật
D. Import được biên dịch thành require để bỏ qua exports
Đáp án đúng: A

Câu 29: Một thư viện JavaScript xuất bản kèm file định nghĩa kiểu riêng và đặt trường types trong package.json; trường này nhằm mục đích gì?
A. Kích hoạt kiểm tra dữ liệu runtime của thư viện
B. Chỉ định file JavaScript được Node thực thi đầu tiên
C. Đường dẫn tới tệp khai báo kiểu TypeScript chuẩn
D. Yêu cầu bundler xóa mọi lời gọi dùng kiểu dữ liệu
Đáp án đúng: C

Câu 30: Một nhóm xây thư viện TypeScript cho ứng dụng bên ngoài và bật declaration; loại artifact quan trọng nào được tạo thêm?
A. Tệp .json mô tả mọi giá trị được kiểm tra runtime
B. Tệp .map chỉ chứa vị trí breakpoint khi debug
C. Tệp .md chứa toàn bộ tài liệu API tự động
D. Tệp .d.ts mô tả bề mặt kiểu của mã đã biên dịch
Đáp án đúng: D

Câu 31: Một pipeline đã dùng công cụ khác để tạo JavaScript, nhưng muốn tsc chỉ xuất kiểu; emitDeclarationOnly cần kết hợp với điều gì?
A. Bật noEmit để chặn toàn bộ tệp declaration
B. Bật sourceMap để giữ nguyên mọi JavaScript nguồn
C. Bật allowJs để tự đổi mọi tệp thành ESM
D. Bật declaration để xuất khai báo mà không xuất JS
Đáp án đúng: D

Câu 32: Một thư viện bật declarationMap cùng declaration, và consumer cần tìm định nghĩa qua IDE; lợi ích chính là gì?
A. Tạo bản đồ các package npm đang được cài trên máy
B. Ánh xạ declaration tới source TypeScript
C. Tự cung cấp source code TypeScript cho mọi dependency
D. Lưu log thay đổi cấu hình type qua từng lần build
Đáp án đúng: B

Câu 33: Một module chỉ cần tham chiếu đến interface của package khác, không dùng giá trị khi chạy; import type giúp mục tiêu nào?
A. Bắt package đích chạy trước khi module hiện tại tải
B. Biến interface thành lớp runtime kiểm tra dữ liệu
C. Tách tham chiếu kiểu để import được loại lúc phát JS
D. Chuyển import thành dynamic import ở thời điểm chạy
Đáp án đúng: C

Câu 34: Một team viết file declarations.d.ts với declare module cho thư viện JavaScript cũ chưa có kiểu; tệp này thực sự bổ sung điều gì?
A. Thông tin kiểu tại compile time chứ không tạo mã triển khai
B. File JavaScript mới để Node thực thi khi module được import
C. Một bundler tự động gộp tất cả dependency thành một
D. Phép kiểm tra dữ liệu được chèn ở mỗi lần gọi API
Đáp án đúng: A

Câu 35: Một package muốn bổ sung thuộc tính của Window toàn cục bằng TypeScript declaration trong module; cấu trúc nào phù hợp?
A. Chỉ tạo một interface local không khai báo global
B. Dùng export default cho một object Window mới
C. Dùng declare global trong tệp được coi là module
D. Đặt type assertion ở nơi đọc để sửa global thật
Đáp án đúng: C

Câu 36: Một dự án dùng một thư viện JavaScript chưa kèm kiểu và tìm được gói @types tương ứng; cách xử lý nào hợp lý?
A. Thêm gói khai báo kiểu @types vào dependency phát triển
B. Bật noImplicitAny để compiler tự tạo mọi kiểu thiếu
C. Bật skipLibCheck để tự tải schema từ package
D. Dùng target ESNext để sinh declaration của thư viện
Đáp án đúng: A

Câu 37: Một thư viện có file .d.ts mô tả hàm trả string nhưng JavaScript thực tế trả number; điều nào đúng về độ tin cậy của kiểu?
A. Tsc luôn kiểm tra mọi giá trị trả về khi chạy thư viện
B. File .d.ts tự chuyển number thành string lúc chạy
C. Compiler có thể chấp nhận kiểu dù runtime sai
D. Trình chạy Node ưu tiên thực thi type declaration
Đáp án đúng: C

Câu 38: Một barrel module dùng export * from './core' để re-export mọi thành phần; export mặc định ở core được xử lý thế nào?
A. Default export không được chuyển tiếp qua export * thông thường
B. Default export được tự chuyển thành export của namespace
C. Default export luôn được đổi thành named export tên default
D. Default export bị cấm trong mọi module chứa export *
Đáp án đúng: A

Câu 39: Một nhóm đổi module trong tsconfig từ commonjs sang esnext và thấy JavaScript đầu ra thay đổi; module chủ yếu quy định gì?
A. Số lượng worker chạy khi TypeScript phân tích kiểu
B. Thư mục mà Node tìm package trong node_modules
C. Hình thức cú pháp module trong JavaScript đầu ra
D. Cách compiler lựa chọn các tệp nguồn từ include
Đáp án đúng: C

Câu 40: Một ứng dụng cần import file cấu hình JSON và nhận kiểu được suy luận từ nội dung; tùy chọn TypeScript nào liên quan trực tiếp?
A. Dùng esModuleInterop để tự xác thực mọi JSON runtime
B. Dùng resolveJsonModule để hỗ trợ phân giải JSON import
C. Dùng noEmitOnError để ép JSON thành biến toàn cục
D. Dùng declarationMap để chuyển JSON sang file .d.ts
Đáp án đúng: B

Câu 41: Một monorepo chia mã thành các TypeScript project có references và cần build tăng dần; cấu hình nào thường bắt buộc ở project được tham chiếu?
A. Bật composite cho project được tham chiếu
B. Bật allowJs cho tất cả file trong workspace
C. Bật isolatedModules chỉ ở root workspace
D. Bật noEmit để ngăn mọi artifact của project
Đáp án đúng: A

Câu 42: Một ứng dụng tham chiếu hai thư viện TypeScript nội bộ và muốn build theo phụ thuộc; lệnh nào phù hợp hơn tsc thường tại root?
A. Dùng tsc -b để build đúng thứ tự phụ thuộc
B. Dùng tsc --init để compiler tự liên kết các package
C. Dùng tsc --noEmit để tự dựng artifacts thư viện
D. Dùng tsc --watch để chạy mọi project song song mãi
Đáp án đúng: A

Câu 43: Một project dùng tsc -b lần đầu và lần sau không đổi source; cơ chế giúp giảm công việc lặp lại là gì?
A. Tự thay thế kiểm tra kiểu bằng kiểm tra JavaScript runtime
B. Lấy binary đã build từ registry npm công khai
C. Bỏ qua hoàn toàn mọi dependency trong graph thư viện
D. Tái dùng metadata biên dịch từ lần trước
Đáp án đúng: D

Câu 44: Một dự án dùng project references, nhưng tệp .d.ts đầu ra của package nền bị lỗi hoặc đã cũ; downstream có thể bị ảnh hưởng vì sao?
A. References không cho phép package nền tạo file .d.ts
B. Dựa trên declaration đã build của package nền
C. Project chỉ dùng tệp .js và bỏ qua mọi khai báo
D. References tự chuyển mọi type thành kiểu any ở runtime
Đáp án đúng: B

Câu 45: Một build pipeline muốn dọn tệp đã sinh bởi chế độ project build trước khi build sạch; lệnh nào tương ứng?
A. Dùng tsc --noEmit để xóa các kết quả cũ
B. Dùng tsc --strict để dọn mọi tệp trong dist
C. Dùng tsc -b --clean với cấu hình project phù hợp
D. Dùng tsc -b --watch để xóa source đã cũ
Đáp án đúng: C

Câu 46: Một package con extends tsconfig.base.json nằm ở thư mục khác và dùng include tương đối; đường dẫn trong cấu hình kế thừa thường được hiểu thế nào?
A. Theo thư mục output của project nằm ngoài workspace
B. Theo vị trí của tệp cấu hình nơi đường dẫn được viết
C. Theo thư mục node_modules gần nhất của package con
D. Theo working directory của mọi lệnh chạy compiler
Đáp án đúng: B

Câu 47: Một nhóm cần chỉ định tệp lưu dữ liệu biên dịch tăng dần ngoài dist; tùy chọn nào hỗ trợ cấu hình đường dẫn đó?
A. Dùng tsBuildInfoFile để chọn nơi lưu thông tin
B. Dùng lib để điều chỉnh đường dẫn tệp .tsbuildinfo
C. Dùng sourceRoot để chỉ định registry lưu cache
D. Dùng declarationMap để thay đổi vị trí metadata
Đáp án đúng: A

Câu 48: Một workspace có project references hợp lệ nhưng JavaScript chạy bằng Node vẫn không tìm được alias của package; điều nào đúng về references?
A. References tạo gói npm thật ở mọi thư mục liên kết
B. References tự sửa mọi import path trong JS đã emit
C. References tự đăng ký mọi alias trong Node loader
D. References không tự thiết lập phân giải alias khi runtime
Đáp án đúng: D

Câu 49: Một ứng dụng đặt rootDirs gồm thư mục source và mã sinh ra; tính chất chính của rootDirs là gì?
A. Chỉ định thư mục ghi file declaration sau build
B. Tự tạo symlink giữa các thư mục khi chạy tsc
C. Hợp nhất các thư mục vật lý trước lúc chạy chương trình
D. Xem nhiều thư mục như gốc ảo khi phân giải module
Đáp án đúng: D

Câu 50: Một nhóm muốn tsc theo dõi file để báo type error mỗi lần source đổi; chế độ nào phù hợp?
A. Dùng tsc --version để kích hoạt kiểm tra liên tục
B. Dùng tsc --watch để cập nhật kết quả khi file thay đổi
C. Dùng tsc --init để tự chạy lại sau mỗi lần chỉnh sửa
D. Dùng tsc --build --clean để theo dõi mọi source
Đáp án đúng: B

Câu 51: Một công ty đang đưa các file JavaScript sẵn có vào dự án TypeScript; allowJs được sử dụng chủ yếu để làm gì?
A. Tự thêm schema kiểm tra dữ liệu runtime vào file
B. Buộc mọi file JavaScript thành file .ts trước khi build
C. Cho phép tệp .js nằm trong project TypeScript
D. Loại tất cả định nghĩa kiểu TypeScript khỏi project
Đáp án đúng: C

Câu 52: Một dự án đã bao gồm JavaScript và muốn nhận chẩn đoán kiểu trong file .js; checkJs chủ yếu bật điều gì?
A. Kiểm tra và báo lỗi kiểu trong mã JavaScript
B. Xóa các comment JSDoc khỏi JavaScript khi chạy
C. Dừng biên dịch mọi source có phần mở rộng .ts
D. Chuyển các câu lệnh require thành import ESM
Đáp án đúng: A

Câu 53: Một file JavaScript cần kiểm tra kiểu riêng mà toàn bộ dự án chưa bật checkJs; chỉ thị nào thường được dùng?
A. Đặt comment @returns lên mọi biến trong file
B. Đặt comment @ts-nocheck ở đầu file JavaScript đó
C. Đặt comment @ts-check ở đầu tệp JavaScript đó
D. Đặt comment @deprecated cho mọi hàm trong file
Đáp án đúng: C

Câu 54: Một hàm JavaScript trong quá trình migration muốn mô tả kiểu tham số mà không đổi sang .ts; cách nào có thể dùng ngay?
A. Dùng console.assert làm type annotation của hàm
B. Chỉ đổi phần mở rộng file thành .json để khai báo
C. Tạo sourceMap để compiler tự suy luận API runtime
D. Bổ sung JSDoc @param để mô tả tham số
Đáp án đúng: D

Câu 55: Một test TypeScript có dòng cố ý tạo lỗi kiểu để xác minh API từ chối input; @ts-expect-error có đặc tính nào đáng chú ý?
A. Chỉ hoạt động khi toàn bộ project tắt strict mode
B. Cảnh báo khi dòng sau không còn lỗi như đã mong đợi
C. Luôn bỏ qua mọi lỗi của cả file kể cả lỗi cú pháp
D. Tự biến dòng sai thành mã JavaScript hợp lệ runtime
Đáp án đúng: B

Câu 56: Một lập trình viên đặt @ts-ignore trước một dòng rồi sau đó lỗi ở dòng đó biến mất; hành vi nào có thể xảy ra?
A. Compiler chuyển nó thành @ts-expect-error tự động
B. Comment vẫn tồn tại và không báo thiếu lỗi mong đợi
C. Compiler luôn báo lỗi vì không còn chẩn đoán cần ẩn
D. Comment tự bị xóa khi tsc phát JavaScript ra
Đáp án đúng: B

Câu 57: Một file JavaScript legacy có hàng trăm chẩn đoán gây nhiễu trong quá trình migration; @ts-nocheck tác động ở phạm vi nào?
A. Tắt toàn bộ type checking trong mọi package workspace
B. Chuyển file sang định dạng module không cần import
C. Bỏ kiểm tra kiểu đối với file được gắn chỉ thị
D. Chỉ ẩn một lỗi ngay sau vị trí khai báo comment
Đáp án đúng: C

Câu 58: Một developer thêm type assertion vào đối tượng nhận từ API và kỳ vọng sai dữ liệu bị chặn khi chạy; điều nào chính xác?
A. Assertion tự sinh validator kiểm tra mọi property runtime
B. Assertion thay thế mọi kiểm tra null trong runtime
C. Assertion làm server trả dữ liệu theo đúng type mới
D. Assertion không kiểm tra giá trị tại runtime
Đáp án đúng: D

Câu 59: Một thư viện JavaScript dùng JSDoc @typedef để định nghĩa cấu trúc payload; lợi ích chính khi checkJs được bật là gì?
A. Tự sinh một class runtime để kiểm tra mọi thuộc tính
B. Buộc payload truyền qua bước JSON.parse mới được dùng
C. Cung cấp kiểu cho mã JavaScript qua JSDoc
D. Thay mọi function expression bằng constructor chuẩn
Đáp án đúng: C

Câu 60: Một monorepo có nhiều tsconfig con và developer muốn kiểm tra duy nhất package api; lệnh tsc nào chỉ rõ file cấu hình cần dùng?
A. Dùng tsc --init trong package api để chạy toàn bộ
B. Dùng tsc -p trỏ tới tsconfig của package api
C. Dùng tsc --watch không cần chỉ ra project nào
D. Dùng tsc --version với tên package api ở cuối
Đáp án đúng: B

Câu 61: Một service TypeScript nhận JSON từ API bên ngoài dưới dạng unknown; bước nào cần thực hiện trước khi đọc các thuộc tính nghiệp vụ?
A. Gán dữ liệu sang any rồi gọi các method dự kiến
B. Bật declaration để JSON khớp interface khi nhận
C. Đổi target thành ESNext để dữ liệu được ép kiểu
D. Kiểm tra kiểu dữ liệu thực tế trước khi dùng
Đáp án đúng: D

Câu 62: Một developer ép kết quả JSON thành User bằng biểu thức as User và tin rằng API luôn trả đúng cấu trúc; điều nào đúng?
A. Assertion không hề xác thực dữ liệu tại runtime
B. Type assertion tự loại mọi thuộc tính không thuộc User
C. Type assertion tự ném lỗi khi thiếu property runtime
D. Compiler tự tạo một bản sao User hợp lệ từ JSON
Đáp án đúng: A

Câu 63: Một ứng dụng cần phân biệt giá trị payload.items là mảng hay object thường trước khi duyệt; kiểm tra nào phù hợp?
A. Dùng type annotation Item[] trên biến nguồn
B. Dùng typeof items bằng chuỗi "array" trong code
C. Dùng Array.isArray trên giá trị items tại runtime
D. Dùng instanceof interface Item[] khi chạy JavaScript
Đáp án đúng: C

Câu 64: Một package khai báo interface Invoice và client muốn dùng instanceof Invoice để kiểm tra JSON; vì sao cách này không hợp lệ?
A. Interface không tồn tại như constructor lúc chạy
B. Interface tự tạo hàm validate ở thời điểm import
C. Interface luôn được xuất thành một class JavaScript
D. Interface chỉ có thể được dùng trong file .d.ts
Đáp án đúng: A

Câu 65: Một hàm kiểm tra dữ liệu tự khai báo return type predicate value is User; TypeScript xử lý lời khẳng định đó như thế nào?
A. Luôn kiểm chứng predicate bằng schema khi emit JS
B. Tin type predicate nhưng logic cần chính xác
C. Tự tạo toàn bộ kiểm tra thuộc tính cho predicate
D. Chỉ chấp nhận predicate nếu input đã là User
Đáp án đúng: B

Câu 66: Một hàm xác thực ném lỗi nếu payload sai và khai báo asserts value is Payload; sau khi hàm trả về bình thường thì TypeScript làm gì?
A. Chèn kiểm tra schema thứ hai tại mỗi lần đọc
B. Biến payload thành bản sao mới có schema hợp lệ
C. Thu hẹp kiểu sau khi assertion function trả về
D. Gắn object prototype Payload vào giá trị đã nhận
Đáp án đúng: C

Câu 67: Một object cấu hình được kiểm tra bằng toán tử satisfies Config trong TypeScript; tác dụng chính của satisfies là gì?
A. Chỉ chấp nhận các property có giá trị kiểu string
B. Kiểm tra kiểu và giữ suy luận của biểu thức
C. Chuyển object thành instance của class Config lúc chạy
D. Bảo đảm dữ liệu JSON bên ngoài phù hợp schema Config
Đáp án đúng: B

Câu 68: Một hệ thống có interface mô tả API response nhưng server có thể đổi kiểu trường; biện pháp nào bảo vệ dữ liệu lúc chạy?
A. Chỉ thêm .d.ts vào thư viện client để sửa server
B. Chỉ bật strict và bỏ mọi xử lý dữ liệu không hợp lệ
C. Dùng kiểm tra schema runtime tại ranh giới dữ liệu
D. Chỉ dùng as Response trước khi lưu dữ liệu nhận
Đáp án đúng: C

Câu 69: Một API trả ngày dưới dạng chuỗi ISO trong JSON, nhưng code khai báo field là Date; sau JSON.parse điều gì đúng?
A. Giá trị ngày vẫn là chuỗi tới khi chuyển thành Date
B. JSON.parse tự tạo Date đúng múi giờ của người dùng
C. TypeScript chuyển chuỗi thành Date nhờ annotation
D. Date instance tự được truyền qua JSON như nguyên gốc
Đáp án đúng: A

Câu 70: Một form nhận trường age từ hệ thống bên ngoài có thể là null dù schema khai báo number; cần làm gì khi xử lý input?
A. Dùng non-null assertion để tự loại null trong dữ liệu
B. Đổi trường thành readonly để tránh nhận null
C. Kiểm tra và xử lý null ở runtime trước phép tính
D. Bật skipLibCheck để compiler thay null thành số
Đáp án đúng: C

Câu 71: Một pipeline CI chạy tsc --noEmit đã pass, nhưng một hàm tính tiền có lỗi logic; kết luận nào đúng về bước kiểm tra này?
A. Type checking không đảm bảo logic nghiệp vụ
B. Không cần unit test nếu dự án bật strict và noEmit
C. Tsc sẽ bảo đảm phép tính nghiệp vụ luôn chính xác
D. Tsc đã thực thi tất cả unit test trong repository
Đáp án đúng: A

Câu 72: Một dự án dùng test runner biến đổi file TypeScript nhưng không kiểm tra đầy đủ kiểu; gate CI nào nên bổ sung?
A. Chạy riêng tsc để phát hiện type error trước phát hành
B. Chỉ tạo sourceMap rồi dùng kết quả test làm type check
C. Tắt strict để test runner dùng cùng thiết lập đơn giản
D. Chỉ tăng timeout của test runner để bắt type error
Đáp án đúng: A

Câu 73: Một ứng dụng test client API bằng mock chỉ trả response hợp lệ; rủi ro quan trọng nào vẫn chưa được kiểm chứng?
A. Khả năng bộ phân giải tìm file TypeScript nguồn
B. Đường xử lý response thiếu trường hay sai kiểu
C. Khả năng test runner load các import type-only
D. Khả năng compiler tạo declaration cho mọi API
Đáp án đúng: B

Câu 74: Một dự án dùng snapshot test để so sánh output giao diện nhưng không thử dữ liệu JSON sai; hạn chế chính của cách kiểm thử này là gì?
A. Snapshot buộc server trả data đúng interface công bố
B. Snapshot không chứng minh kiểm tra dữ liệu xấu
C. Snapshot tự tạo toàn bộ trường hợp đầu vào lỗi
D. Snapshot luôn chạy type checker thay cho unit test
Đáp án đúng: B

Câu 75: Một thư viện TypeScript chạy unit test thành công trong source repo nhưng muốn kiểm tra người dùng cài gói; kiểm thử nào sát thực tế hơn?
A. Chỉ mở file package.json để xem tên và version
B. Chỉ so sánh số dòng của các file declaration
C. Chỉ chạy tsc trong thư mục src của package nguồn
D. Cài thử gói đã đóng bằng npm pack trong consumer sạch
Đáp án đúng: D

Câu 76: Một thư viện publish package có tệp JavaScript nhưng cấu hình files loại các tệp .d.ts; tác động nào đáng dự kiến?
A. Mọi file JavaScript tự bị biến thành kiểu any khi publish
B. Tsc tự tạo lại tệp khai báo khi consumer cài package
C. Consumer TypeScript có thể thiếu tệp declaration .d.ts
D. Node từ chối chạy JavaScript vì thiếu .d.ts runtime
Đáp án đúng: C

Câu 77: Một package phát hành cả ESM lẫn CommonJS qua các điều kiện exports; thử nghiệm nào hữu ích trước publish?
A. Chỉ chạy bundler trên một entrypoint kiểu declaration
B. Chỉ so README với package version trong manifest
C. Chỉ kiểm tra cú pháp tệp .ts trong môi trường source
D. Import gói từ consumer ESM và require từ consumer CJS
Đáp án đúng: D

Câu 78: Một thư viện công bố tương thích nhiều phiên bản TypeScript nhưng CI chỉ dùng compiler mới nhất; cần bổ sung gì để bảo vệ cam kết?
A. Thử matrix các phiên bản TypeScript đã công bố
B. Chỉ dùng ESNext target để compiler cũ hiểu cú pháp
C. Chỉ tăng version của package dù API không thay đổi
D. Dùng skipLibCheck để mọi phiên bản tự nhận kiểu mới
Đáp án đúng: A

Câu 79: Một ứng dụng dùng lockfile và chạy npm ci trong CI; mục tiêu trực tiếp của cách cài phụ thuộc này là gì?
A. Tự đồng bộ tất cả package lên bản mới nhất ở registry
B. Cài đúng dependency graph đã khóa trong repository
C. Tự đổi mô-đun CommonJS sang ESM trong node_modules
D. Bắt compiler phát sinh kiểm tra runtime cho mọi thư viện
Đáp án đúng: B

Câu 80: Một thư viện phát hành sau khi nâng TypeScript và đổi output từ ESM sang CommonJS; bước xác minh nào cần ưu tiên?
A. Chỉ so kích thước tệp tsconfig trước và sau nâng
B. Chỉ tăng số lượng comment về các type annotation
C. Chỉ kiểm tra thời gian biên dịch của mã TypeScript
D. Test exports và artifacts trong consumer thực tế
Đáp án đúng: D
