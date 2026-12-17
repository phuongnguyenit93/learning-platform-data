TS 1.4 (2015) bổ sung cách diễn đạt biến nhận cả string và number; cú pháp tương ứng là gì?
A. Intersection type với string & number
B. Union type với string | number
C. Conditional type với T extends U
D. Kiểu unknown thay cho kiểu any
Đáp án đúng: B

Khi nâng TS 1.5 lên TypeScript 1.6 (2015), thay đổi nào cho phép biên dịch giao diện JSX?
A. Hỗ trợ JSX chỉ ở tệp khai báo .d.ts
B. Cho phép JSX ở tệp .ts không cần .tsx
C. Hỗ trợ cú pháp JSX trong tệp .tsx
D. Chỉ hỗ trợ JSX qua compiler của Babel
Đáp án đúng: C

Trong TypeScript 2.0 (2016), bật strictNullChecks ảnh hưởng phép gán null vào biến string ra sao?
A. Tự ép null thành chuỗi rỗng khi gán
B. Báo lỗi nếu kiểu string không có null
C. Suy ra mọi string đều có thêm null
D. Xóa phép gán null khỏi JavaScript emit
Đáp án đúng: B

Với TypeScript 2.1 (2016), tổ hợp nào dùng xây kiểu ánh xạ qua danh sách khóa của T?
A. Từ khóa infer cùng conditional types
B. Toán tử satisfies cùng const assertions
C. Utility Awaited cùng Promise generic
D. Toán tử keyof cùng mapped types
Đáp án đúng: D

TypeScript 2.3 (2017) giúp giảm số đối số kiểu phải ghi trong lời gọi generic nhờ tính năng nào?
A. Template literal types ở cấp kiểu
B. Giá trị mặc định cho tham số kiểu
C. Suy luận type predicate từ boolean
D. Decorator chuẩn cho generic class
Đáp án đúng: B

Trong TS 2.8 (2018), biểu thức kiểu T extends U ? X : Y biểu đạt cơ chế nào?
A. Conditional types xét quan hệ T với U
B. Mapped types qua danh sách thuộc tính
C. Union types kết hợp kiểu thành viên
D. Template literal types với chuỗi động
Đáp án đúng: A

TypeScript 3.0 (2018) bổ sung unknown; khác any ở điểm nào khi truy cập thuộc tính?
A. Truy cập trực tiếp mà không cần kiểm tra
B. Phải kiểm tra hoặc thu hẹp kiểu trước
C. Tự ép giá trị thành kiểu string trước
D. Tự bổ sung trường còn thiếu khi emit
Đáp án đúng: B

Sau khi nâng lên TypeScript 3.4 (2019), biểu thức [1, 2] as const được suy luận gần nhất thành kiểu gì?
A. Mảng number[] cho phép sửa mọi phần tử
B. Tuple [number, number] cho phép gán lại
C. Readonly tuple gồm hai literal 1 và 2
D. ReadonlyArray<number> đã mở rộng literal
Đáp án đúng: C

Một dự án TypeScript 3.4 (2019) muốn lưu dữ liệu trạng thái giữa hai lần build; nên bật cấu hình nào?
A. incremental tạo metadata .tsbuildinfo
B. isolatedModules tạo metadata .tsbuildinfo
C. declarationMap lưu metadata .tsbuildinfo
D. noEmit tạo metadata .tsbuildinfo
Đáp án đúng: A

Khi nâng lên TypeScript 3.7 (2019), user?.profile khác user && user.profile thế nào với user = 0?
A. Dừng với mọi giá trị falsy, kể cả số 0
B. Tự đổi số 0 sang một object hợp lệ
C. Chỉ kiểm tra thuộc tính profile có tồn tại
D. Chỉ dừng vì nullish chứ không vì số 0
Đáp án đúng: D

Trong TypeScript 3.8 (2020), import type { User } có ảnh hưởng gì tới JavaScript được phát sinh?
A. Được đổi thành require để giữ side effect
B. Chỉ dùng làm kiểu và bị xóa khỏi JS
C. Được giữ như một import giá trị ở runtime
D. Tự sinh class User ở JavaScript đầu ra
Đáp án đúng: B

TypeScript 3.9 (2020) sửa suy luận Promise.all có một Promise<X | undefined>; hiệu quả nào đúng?
A. Promise khác không bị nhiễm undefined
B. Ép mọi Promise<Y> thành Promise<never>
C. Thêm undefined vào mọi vị trí của tuple
D. Bắt mọi phần tử gộp chung một kiểu union
Đáp án đúng: A

TypeScript 4.0 (2020) giảm nhu cầu tạo nhiều overload khi nối tuple generic nhờ tính năng nào?
A. Template literal types cho phép nối chuỗi
B. Variadic tuple types cho phép trải tuple
C. Mapped types chỉ hỗ trợ readonly array
D. Conditional type chỉ dùng kiểu cơ bản
Đáp án đúng: B

TypeScript 4.1 (2020) cho phép ghép tiền tố và tên thuộc tính ngay ở cấp kiểu chuỗi nhờ gì?
A. Import attributes định nghĩa dạng file JSON
B. Decorators tự tạo tên thuộc tính lúc emit
C. Top-level await đánh giá kiểu khi chạy
D. Template literal types cho chuỗi ở cấp kiểu
Đáp án đúng: D

Trong TypeScript 4.3 (2021), muốn đánh dấu method của class con ghi đè method cha, dùng gì?
A. Từ khóa override và noImplicitOverride
B. satisfies và exactOptionalPropertyTypes
C. asserts và tùy chọn strictNullChecks
D. using và Symbol.dispose của resource
Đáp án đúng: A

Với TS 4.4 (2021), biến const lưu kết quả typeof x === "string" ảnh hưởng narrowing ra sao?
A. Checker theo dõi narrowing qua alias const
B. Checker chỉ hiểu nếu kiểm tra trực tiếp ở if
C. Checker đổi kiểu x vĩnh viễn thành string
D. Checker loại toàn bộ nhánh còn lại ở emit
Đáp án đúng: A

TypeScript 4.5 (2021) suy ra Awaited<Promise<Promise<number>>> thành kiểu nào?
A. Promise<number> vì chỉ gỡ một lớp
B. Promise<Promise<number>> không thay đổi
C. number vì gỡ Promise lồng nhiều lớp
D. unknown vì không suy luận được Promise
Đáp án đúng: C

Khi chuyển sang TypeScript 4.7 (2022), tổ hợp module cho dự án Node ESM/CJS nào phù hợp?
A. module và target đều bắt buộc commonjs
B. module hỗ trợ node16 hoặc nodenext
C. strict và lib buộc nhận node16 hoặc nodenext
D. jsx và noEmit cùng phải nhận nodenext
Đáp án đúng: B

TypeScript 4.9 (2022) có toán tử satisfies; ưu điểm khi đối chiếu object literal với kiểu đích là gì?
A. Kiểm tra tương thích mà giữ kiểu suy ra
B. Bỏ kiểm tra các thuộc tính thừa của object
C. Bỏ kiểm tra gán kiểu cho từng thuộc tính
D. Tự tạo mã JavaScript ép kiểu khi runtime
Đáp án đúng: A

Trong TypeScript 5.0 (2023), thay decorators legacy bằng decorators chuẩn mới cần lưu ý gì?
A. Chữ ký và output luôn y hệt bản legacy
B. Mọi decorator đều cần emitDecoratorMetadata
C. Ngữ nghĩa và chữ ký decorator khác legacy
D. Decorators chỉ còn dùng trong tệp .d.ts
Đáp án đúng: C

TypeScript 5.0 (2023) thêm const type parameters giúp lời gọi generic suy luận theo hướng nào?
A. Giữ tuple và literal types cụ thể hơn
B. Mở rộng mọi literal thành string và number
C. Ép toàn bộ tham số kiểu thành any
D. Bỏ kiểm tra readonly với mọi tuple
Đáp án đúng: A

Một dự án Vite dùng extensionless imports và nâng lên TypeScript 5.0 (2023); moduleResolution nào hợp với bundler?
A. node10 mô hình hóa cách phân giải của bundler
B. classic mô hình hóa cách phân giải của bundler
C. node16 mô hình hóa cách phân giải của bundler
D. moduleResolution: bundler cho môi trường này
Đáp án đúng: D

TypeScript 5.2 (2023) thêm using với Symbol.dispose; khi thoát scope, code được phát sinh làm gì?
A. Giải phóng tất cả tham chiếu trong heap ngay
B. Gọi Symbol.dispose khi rời scope
C. Chỉ cleanup nếu khối không phát sinh lỗi
D. Bỏ cleanup khi dùng return để thoát sớm
Đáp án đúng: B

Khi chuyển import JSON sang TypeScript 5.3 (2023), cú pháp mới nào thay import assertions cũ?
A. Dùng using { type: "json" } sau import
B. Dùng satisfies { type: "json" } sau import
C. Dùng extends { type: "json" } sau import
D. Dùng with { type: "json" } sau import
Đáp án đúng: D

TypeScript 5.4 (2024) cung cấp NoInfer<T> để làm gì trong một hàm generic?
A. Buộc mọi giá trị T phải mang kiểu any
B. Buộc T thành một literal string duy nhất
C. Ngăn vị trí đó đóng góp vào suy luận T
D. Chuyển tham số T thành validator khi chạy
Đáp án đúng: C

Sau khi nâng TS 5.4 lên 5.5 (2024), filter(x => x !== undefined) có thể được suy luận ra sao?
A. Vẫn chỉ suy luận boolean, không thu hẹp
B. Biến mọi phần tử sau lọc thành unknown
C. Predicate làm hẹp kiểu phần tử nếu phù hợp
D. Chỉ hẹp khi có type assertion trong callback
Đáp án đúng: C

Tùy chọn isolatedDeclarations ở TypeScript 5.5 (2024) đòi điều gì để công cụ sinh .d.ts độc lập?
A. Phải xóa mọi khai báo export khỏi module
B. Phải bỏ toàn bộ kiểu generic trong module
C. Chỉ được biên dịch file JavaScript thuần
D. Cần khai báo kiểu rõ hơn cho export
Đáp án đúng: D

Trong TypeScript 5.6 (2024), đoạn if (/abc/) không gọi regex.test được xử lý thế nào?
A. Compiler tự thêm .test(input) khi emit
B. Compiler xóa điều kiện và giữ body
C. Compiler báo điều kiện luôn truthy
D. Compiler ép RegExp thành boolean ở runtime
Đáp án đúng: C

TypeScript 5.6 (2024) thêm tùy chọn nào giúp bắt import "./missing.css" không tìm thấy khi chỉ import side effect?
A. noUncheckedIndexedAccess kiểm tra module
B. verbatimModuleSyntax kiểm tra module
C. isolatedDeclarations kiểm tra module
D. noUncheckedSideEffectImports báo thiếu module
Đáp án đúng: D

Với TypeScript 5.7 (2024), khi bật rewriteRelativeImportExtensions, import "./util.ts" emit thành gì?
A. Đường dẫn bare package "util" trong JS
B. Đường dẫn "./util.d.ts" trong output JS
C. Đường dẫn "./util.ts" không bị thay đổi
D. Đường dẫn "./util.js" trong output JS
Đáp án đúng: D

Trong TypeScript 5.8 (2025), tùy chọn nào cảnh báo cú pháp không chỉ xóa kiểu được như enum khi Node strip types?
A. erasableSyntaxOnly chặn cú pháp không xóa được
B. isolatedModules biến enum thành JS tự động
C. verbatimModuleSyntax tự hạ cấp toàn bộ enum
D. skipLibCheck vô hiệu hóa mọi kiểu enum
Đáp án đúng: A

TypeScript 5.8 (2025) có module: node18; khác nodenext khi CommonJS require ESM như thế nào?
A. node18 không hỗ trợ, nodenext chấp nhận
B. node18 chấp nhận, nodenext không hỗ trợ
C. Cả hai tự chuyển ESM thành AMD tương đương
D. Cả hai chỉ cho phép import từ CommonJS
Đáp án đúng: A

Khi nâng từ TS 5.8 lên 5.9 (2025), tsc --init tạo tsconfig mới theo định hướng nào?
A. Dài hơn, target es5 và tắt strict
B. Bỏ compilerOptions, chỉ giữ include
C. Cấu hình gọn, dùng nodenext và strict
D. Dùng module commonjs và strict false
Đáp án đúng: C

TypeScript 5.9 (2025) hỗ trợ import defer dạng namespace; điều nào đúng về mã JS phát sinh?
A. Luôn hạ cấp thành require khi biên dịch
B. Luôn chuyển thành dynamic import() lúc emit
C. Không downlevel; runtime phải tự hỗ trợ
D. Chỉ dùng được với module commonjs mặc định
Đáp án đúng: C

Nâng TypeScript 5.9 (2025) khiến code Node Buffer báo lỗi BufferSource; loại thay đổi nào cần rà lại?
A. Khai báo TypedArray và ArrayBuffer thay đổi
B. Kiểm tra loại bỏ hoàn toàn Buffer của Node
C. Chuyển mọi Uint8Array thành string runtime
D. Xóa toàn bộ DOM API khỏi lib TypeScript
Đáp án đúng: A

Từ TS 5.9 lên TypeScript 6.0 (2026), dự án bỏ trống strict trong config chịu thay đổi nào?
A. strict mặc định tắt và bỏ kiểm tra nghiêm
B. strict chỉ còn áp dụng với tệp TSX JSX
C. strict bị xóa và thay thành noEmit
D. strict bật mặc định, thêm chẩn đoán kiểu
Đáp án đúng: D

Ở TypeScript 6.0 (2026), chạy tsc foo.ts cạnh tsconfig.json gặp TS5112; nếu chủ ý không tải config nên làm gì?
A. Chạy tsc --noEmit foo.ts
B. Chạy tsc --ignoreConfig foo.ts
C. Chạy tsc --incremental foo.ts
D. Chạy tsc --declaration foo.ts
Đáp án đúng: B

Một dự án dùng moduleResolution node10 khi nâng lên TS 6.0 (2026); để chuyển tiếp lên TS 7.0 nên làm gì?
A. Giữ node10 vì TS 7.0 vẫn mặc định chọn nó
B. Thêm skipLibCheck để node10 luôn được giữ
C. Thêm sourceMap để bỏ cảnh báo node10
D. Đổi sang nodenext hoặc bundler trước TS 7.0
Đáp án đúng: D

TypeScript 7.0 phát hành tháng 7/2026 có thay đổi kiến trúc nổi bật nào?
A. Trình biên dịch cũ được viết lại bằng Rust
B. Trình biên dịch native được viết lại bằng Go
C. Giữ compiler JavaScript và chỉ thêm Go plugin
D. Giữ compiler JS và bổ sung luồng Web Worker
Đáp án đúng: B

TypeScript 7.1 RC tháng 12/2026 mở rộng kiểm tra kiểu trong trường hợp nào?
A. Import attributes ở import statement thông thường
B. Import assertions trong module NodeNext hiện đại
C. Import attributes ở ambient module declarations
D. Import type với resolution-mode kiểu module
Đáp án đúng: C
