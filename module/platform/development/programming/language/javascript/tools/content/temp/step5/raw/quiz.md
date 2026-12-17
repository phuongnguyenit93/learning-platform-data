Ứng dụng dùng thư viện định dạng tiền khi chạy production; nên khai báo gói đó ở đâu trong package.json?
A. optionalDependencies để luôn bỏ qua khi cài production
B. devDependencies dành riêng cho công cụ lúc phát triển
C. dependencies để được cài cùng ứng dụng khi triển khai
D. peerDependencies để ứng dụng chủ tự cung cấp thư viện
Đáp án đúng: C

Một dự án dùng ESLint chỉ khi phát triển và trong CI; loại phụ thuộc nào phù hợp nhất?
A. dependencies vì lint chạy trên mã nguồn production
B. peerDependencies vì mọi consumer cần chạy ESLint
C. devDependencies vì không cần chạy trong ứng dụng
D. optionalDependencies vì CI có thể bỏ kiểm tra lint
Đáp án đúng: C

CI cần cài chính xác dependency tree theo package-lock.json đã commit; lệnh npm nào phù hợp?
A. npm audit fix để cập nhật cả dependency tree
B. npm update để lấy bản tương thích mới nhất
C. npm install --force để bỏ qua xung đột phiên bản
D. npm ci để cài theo lockfile và kiểm tra tính khớp
Đáp án đúng: D

package.json và package-lock.json không khớp, pipeline dùng npm ci; kết quả nào phù hợp hợp đồng lệnh?
A. Bước cài tự xóa dependency khác khỏi manifest
B. Bước cài sửa package.json để khớp lockfile
C. Báo lỗi nếu manifest không khớp lockfile
D. Bước cài bỏ qua manifest và lấy gói toàn cục
Đáp án đúng: C

Nhóm muốn cập nhật tập dependency rồi ghi lại thay đổi phiên bản vào lockfile; lệnh nào thích hợp?
A. npm install có thể đồng bộ manifest và lockfile
B. npm run build sẽ tự thay dải phiên bản trong manifest
C. npm cache verify sẽ viết lại dependency tree
D. npm ci sẽ cập nhật mọi phiên bản trong lockfile
Đáp án đúng: A

Một dependency dùng dải phiên bản ^1.4.2 theo SemVer thông thường; bản nâng cấp nào nằm trong miền được phép?
A. 0.9.9 là bản khác major nhưng có patch cao
B. 1.4.1 là bản patch cũ hơn mức tối thiểu
C. 1.8.0 cùng major và trên mức tối thiểu
D. 2.0.0 là bản major kế tiếp vẫn thuộc miền
Đáp án đúng: C

Một gói khai báo ~1.4.2 theo SemVer; cách hiểu dải phiên bản nào chính xác?
A. Các bản patch mới trong dòng phiên bản 1.4
B. Cho phép mọi phiên bản 1.x sau bản tối thiểu
C. Giới hạn chính xác bản 1.4.2 mà không nâng
D. Cho phép nâng tới mọi bản 2.x chưa có lỗi
Đáp án đúng: A

Một đội thay npm bằng pnpm và cần pin cả công cụ quản lý package; trường nào hỗ trợ việc ghi phiên bản công cụ?
A. engines khóa mọi phiên bản phụ thuộc gián tiếp
B. exports khai báo CLI phải tải khi cài gói
C. Trường packageManager kèm phiên bản công cụ
D. scripts quy định phiên bản Node cần được cài
Đáp án đúng: C

Mục đích chính của lockfile trong dự án JavaScript là gì?
A. Ghi phiên bản phụ thuộc đã giải quyết để tái tạo cài đặt
B. Ghi số lượng bản build đã phát hành lên registry
C. Ghi các quy tắc lint để đồng bộ chất lượng mã
D. Ghi danh sách tệp JS phải nhập khi ứng dụng chạy
Đáp án đúng: A

Một monorepo dùng pnpm, nhiều gói chia sẻ cùng nội dung phiên bản; cơ chế lưu trữ nào giúp giảm trùng dữ liệu?
A. Store chung theo nội dung cùng các liên kết
B. Sao chép đầy đủ gói vào từng workspace package
C. Đồng bộ toàn bộ cache bằng git submodule
D. Đưa source code mọi phụ thuộc vào bundle của app
Đáp án đúng: A

Ứng dụng dùng pnpm báo không tìm thấy gói chỉ được phụ thuộc bắc cầu cài vào; sửa hợp lý nhất là gì?
A. Bật minify để trình bundler thêm gói còn thiếu
B. Chuyển các import sang đường dẫn cache của pnpm
C. Khai báo trực tiếp gói thực sự được import vào manifest
D. Tắt kiểm thử để Node tự tìm gói ở runtime
Đáp án đúng: C

Dự án dùng Yarn Plug'n'Play và không có node_modules thông thường; cơ chế phân giải nào đang được dùng?
A. Dựa vào danh sách URL được Vite sinh lúc khởi chạy
B. Dựa vào các thư mục node_modules lồng theo cấp
C. Dựa vào bản đồ phụ thuộc do PnP loader quản lý
D. Dựa vào Babel plugin để đổi tên mọi package import
Đáp án đúng: C

Một plugin cần dùng chung phiên bản framework với ứng dụng chủ; trường package.json nào phản ánh hợp đồng này?
A. files yêu cầu framework xuất hiện trong gói publish
B. bin yêu cầu framework được thực thi như chương trình CLI
C. bundledDependencies yêu cầu plugin tự chọn framework riêng
D. peerDependencies yêu cầu consumer cung cấp phiên bản tương thích
Đáp án đúng: D

Một thư viện gián tiếp có phiên bản lỗi bảo mật và nhóm muốn ép bản sửa trong cây phụ thuộc npm; cách nào hợp lý?
A. Dùng scripts để ghi lại mọi gói lỗi vào nhật ký
B. Dùng keywords để registry ưu tiên bản đã sửa lỗi
C. Dùng overrides có kiểm tra tương thích rồi chạy lại test
D. Dùng browser để thay version chỉ khi app lên production
Đáp án đúng: C

Khi npm audit không báo lỗ hổng được biết, đội an ninh nên kết luận gì?
A. Không cần quản lý phiên bản các dependency nữa
B. Chưa thấy cảnh báo từ cơ sở dữ liệu đang kiểm tra
C. Mọi đường mã runtime đã được chứng minh an toàn
D. Các API framework đều đã qua kiểm thử xâm nhập
Đáp án đúng: B

Trường engines trong package.json thường biểu đạt thông tin gì?
A. Nêu phiên bản runtime hoặc công cụ được hỗ trợ
B. Những file cần tree-shaking khỏi bản build cuối
C. Các bước test được phép chạy song song trên CI
D. Danh sách artifact phải được ký ở lúc publish
Đáp án đúng: A

Hai package trong monorepo cần sử dụng trực tiếp mã của nhau khi phát triển; cơ chế nào phù hợp?
A. Prettier linking tạo phụ thuộc thực thi giữa package
B. Babel preset linking tự viết lại dependency graph
C. Workspaces quản lý các gói local trong cùng dự án
D. Source map linking hợp nhất mọi thư mục source
Đáp án đúng: C

Một script package.json gọi vite mà không chỉ đường dẫn binary; tại sao lệnh thường chạy được?
A. Các binary local được thêm vào PATH của script
B. Node mặc định tải công cụ Vite từ npm registry mỗi lần
C. ESLint tạo file thực thi trong thư mục chứa script
D. Trình duyệt tạo lệnh vite từ các import trong mã
Đáp án đúng: A

Nhóm đổi phiên bản npm giữa các máy rồi nhận khác biệt lockfile dù source không đổi; nên chuẩn hóa phần nào?
A. Tên thư mục chứa source để tránh path thay đổi
B. Phiên bản CSS processor trong app production
C. Tên branch Git trước khi cài dependency
D. Pin package manager và cách cài theo lockfile
Đáp án đúng: D

Một package chuẩn bị publish nhưng chứa file test và thông tin nội bộ ngoài dự kiến; bước nào giúp kiểm tra payload?
A. Chạy npm cache verify để đọc file trong tarball
B. Chạy npm pack --dry-run để xem nội dung gói sẽ đóng
C. Chạy npm run lint để liệt kê artifact xuất bản
D. Chạy npm audit để in toàn bộ file sẽ phát hành
Đáp án đúng: B

Đội muốn phân biệt quy tắc code quality với quy tắc định dạng; cặp công cụ nào phù hợp?
A. Jest format source, Babel kiểm tra mọi API runtime
B. ESLint kiểm tra quy tắc mã, Prettier định dạng mã
C. Prettier kiểm tra type, ESLint chạy unit tests
D. Vite kiểm tra accessibility, Rollup kiểm tra dấu cách
Đáp án đúng: B

Một dự án dùng ESLint flat config hiện đại; tên tệp cấu hình chuẩn nào thường được tìm?
A. package-lock.json để chứa các rule kiểm tra
B. prettier.config.js để thay mọi quy tắc lint
C. vite.config.js để định nghĩa plugin của ESLint
D. eslint.config.js tại phạm vi dự án cần lint
Đáp án đúng: D

Một lỗi lint có thể sửa tự động bằng quy tắc có hỗ trợ fixer; thao tác nào phù hợp?
A. Chạy Vitest với --coverage để định dạng mã
B. ESLint --fix tự sửa các quy tắc có fixer
C. Chạy npm ci để viết lại source theo quy tắc
D. Chạy Prettier với --check rồi coi như đã sửa
Đáp án đúng: B

CI cần phát hiện file chưa theo quy tắc Prettier nhưng không tự sửa source; lệnh nào phù hợp?
A. prettier --write để ghi đè file chưa format
B. vite build để bỏ qua mọi khác biệt dấu cách
C. prettier --check để báo file lệch cấu hình
D. eslint --fix để thay thế bước kiểm tra format
Đáp án đúng: C

Một thư mục dist sinh ra mỗi lần build và chứa mã đã minify; cách lint phù hợp là gì?
A. Loại mã sinh khỏi phạm vi lint để kiểm tra nguồn
B. Thêm file build vào cấu hình TypeScript để xóa lỗi
C. Chạy Prettier sau build để xác nhận file JS runtime
D. Bật lint strict cho file sinh trước khi lint source
Đáp án đúng: A

Nhóm thêm quy tắc sắp xếp import nhưng Prettier không thay đổi thứ tự import; công cụ nào nên chịu trách nhiệm?
A. Babel runtime helper tự thay thứ tự import khi chạy
B. npm registry phân loại import theo phiên bản package
C. Vite dev server mặc định sắp import của source
D. ESLint rule hoặc công cụ sắp import được cấu hình
Đáp án đúng: D

Một dự án dùng ESLint no-unused-vars nhưng vẫn gặp lỗi gán string cho tham số number ở TypeScript; thiếu lớp kiểm tra nào?
A. Type checker của TypeScript kiểm tra ràng buộc kiểu
B. Prettier kiểm tra kiểu ngay trước khi ghi file
C. ESLint no-unused-vars phân tích mọi kiểu dữ liệu
D. Rollup compression đảm bảo kiểu hàm tương thích
Đáp án đúng: A

Một pull request có 12 ESLint warnings trong khi đội yêu cầu không còn warning; cách enforce nào thích hợp?
A. Dùng ESLint --max-warnings 0 trong bước CI
B. Dùng Prettier --write trong job publish release
C. Dùng npm install --ignore-scripts để ẩn warnings
D. Dùng Babel parser để bỏ các nhánh điều kiện
Đáp án đúng: A

Một dự án nâng cấp major của ESLint và plugin cũ ngừng hoạt động; nguyên nhân nào cần kiểm tra trước?
A. Phiên bản webpack dev server đã cấu hình WebSocket
B. Kích thước source map do công cụ build tạo ra
C. Phiên bản CDN nơi ứng dụng tải font production
D. Kiểm tra plugin và config tương thích ESLint
Đáp án đúng: D

Nhóm muốn giữ cùng cách format trên editor và CI; bước nào giúp giảm khác biệt nhiều nhất?
A. Bật watch mode trong pipeline phát hành chính thức
B. Đổi mọi tệp JS thành JSX dù không có giao diện
C. Dùng chung config format và kiểm tra tại CI
D. Đặt tên component giống tên package npm hiện tại
Đáp án đúng: C

Một ứng dụng Vite dev tải module JS trực tiếp qua trình duyệt; cơ chế nào giải thích tốc độ cập nhật khi phát triển?
A. Dev server chạy minifier trên toàn bộ ứng dụng khi sửa
B. Dev server phục vụ module qua native ESM của browser
C. Dev server dùng bundle chung được build lại khi sửa mã
D. Dev server nạp module bằng CommonJS require của Node
Đáp án đúng: B

Trong Vite, bước optimizeDeps chủ yếu nhằm giải quyết việc gì trong phát triển?
A. Tạo lại mọi asset production khi HMR kích hoạt
B. Tự cấp quyền publish package khi chạy dev server
C. Chuyển test coverage thành các JS module riêng
D. Pre-bundle dependency khi phát triển bằng Vite
Đáp án đúng: D

Một thành viên sửa code và trình duyệt cập nhật module mà không tải lại toàn trang; cơ chế nào đang hoạt động?
A. Hot Module Replacement cập nhật module trong phiên dev
B. Tree shaking loại module khỏi trang sau khi thay đổi
C. Source map upload đổi phiên bản ứng dụng production
D. Semantic versioning cập nhật dependency đang chạy
Đáp án đúng: A

Dự án chạy Vite dev thành công nhưng lỗi khi xuất bản; bước nào phải được kiểm chứng riêng?
A. Chạy dev server thêm lần nữa với browser mới
B. Chạy production build và thử artifact đầu ra
C. Chạy formatter cho file cấu hình Vite riêng
D. Xóa cache trình duyệt trên máy phát triển
Đáp án đúng: B

Một dự án webpack phải chuyển tệp CSS hoặc TypeScript thành module phù hợp pipeline; thành phần nào thường xử lý biến đổi này?
A. Source map đọc package.json và bỏ mọi loader
B. Loader áp dụng biến đổi lên resource khi build
C. Runtime chunk xác nhận đúng kiểu TypeScript
D. Plugin tự thay mọi import thành lời gọi async
Đáp án đúng: B

Một dự án webpack cần tạo HTML đầu ra và tích hợp asset vào quá trình compilation; cơ chế nào phù hợp?
A. Loader đọc từng token source để sinh HTML template
B. Source map hook trực tiếp vào HTML trong browser
C. Chunk hash tự sinh HTML template theo mọi module
D. Plugin hook vào vòng đời biên dịch và tạo artifact
Đáp án đúng: D

Màn hình chỉ dùng thư viện editor khi người dùng mở chế độ soạn thảo; kỹ thuật nào giảm mã tải ban đầu?
A. Dynamic import giúp tách chunk tải khi cần
B. Type annotation chuyển editor thành CSS runtime
C. Module alias buộc editor được tải cùng entry
D. Static import bắt mọi trình duyệt bỏ qua editor
Đáp án đúng: A

Các tệp bundle có nội dung đổi qua từng release, nhóm muốn cache dài hạn mà vẫn cập nhật đúng; cách đặt tên nào phù hợp?
A. Dùng tên branch cục bộ làm khóa cache của browser
B. Dùng một tên bundle cố định và cache vĩnh viễn
C. Dùng số dòng mã nguồn làm version độc lập
D. Dùng contenthash gắn tên file với nội dung
Đáp án đúng: D

Một đoạn mã dùng ESM static imports/exports và có phần export không dùng; cơ chế nào cho phép bundler loại bỏ phần đó?
A. Source maps bỏ các export khỏi artifact deploy
B. Tree shaking từ cấu trúc phụ thuộc ESM tĩnh
C. HMR chỉ tải lại các export đã được truy cập
D. Test runner xóa các câu lệnh trước khi chạy
Đáp án đúng: B

Thư viện build bằng Rollup không muốn đóng gói React vào output vì consumer đã cung cấp; cấu hình nào phù hợp?
A. Đánh dấu React là external dependency khi bundle
B. Thêm React vào define để thay bằng số phiên bản
C. Chuyển React thành alias của file test fixture
D. Tắt tất cả output format trong Rollup config
Đáp án đúng: A

Một thư viện cần output ESM và CommonJS cho hai môi trường consumer; Rollup điều khiển kiểu module qua đâu?
A. Đổi package name theo giao diện Vite dev server
B. Chuyển file source thành .test.js để xuất hai format
C. Tăng số worker trong Vitest để có hai artifact
D. Khai báo output formats phù hợp cho các bản build
Đáp án đúng: D

Đội dùng esbuild chuyển mã TypeScript nhưng không phát hiện gán sai kiểu; vì sao cần bước bổ sung?
A. Esbuild cần Jest mới đọc được mọi interface
B. esbuild transpile mà không kiểm tra kiểu TS
C. Esbuild chỉ biên dịch code chạy trong trình duyệt
D. Esbuild luôn bỏ qua tất cả file TypeScript đầu vào
Đáp án đúng: B

Một ứng dụng build với esbuild cho browser mục tiêu cũ và gặp lỗi cú pháp; tùy chọn nào cần kiểm tra?
A. Target của output syntax theo môi trường chạy
B. Entry point của unit tests trong thư mục mocks
C. Mức coverage của test trước khi chạy bundle
D. Version của npm cache đã dùng ở dev server
Đáp án đúng: A

Một package Babel cần đổi cú pháp hiện đại cho browser cũ dựa trên targets; cấu hình nào thường phù hợp?
A. preset-react chuyển toàn bộ API browser sang polyfill
B. preset-env kết hợp danh sách môi trường mục tiêu
C. preset-typescript tự thêm mọi API web cần thiết
D. transform-runtime tự chạy unit tests trong CI
Đáp án đúng: B

Ứng dụng đã hạ cú pháp bằng Babel nhưng browser cũ vẫn thiếu Promise.allSettled; cần phân tích tiếp điều gì?
A. Dùng preset-env với browser targets phù hợp
B. Đổi output sang sourcemap sẽ tạo API runtime
C. Chuyển JSX sang function sẽ bỏ thiếu API Promise
D. Bật minify sẽ tự thêm mọi API JavaScript chưa có
Đáp án đúng: A

Một dự án dùng Babel xử lý TypeScript và nghĩ đã kiểm tra các lỗi kiểu; bước nào còn cần?
A. Chạy Vite HMR để phát hiện mọi lỗi null-runtime
B. Bổ sung polyfill cho các API runtime còn thiếu
C. Chạy npm audit để phân tích sai kiểu trong mã
D. Chạy Prettier để xác nhận kiểu tham số và generic
Đáp án đúng: B

Một nhóm thay Babel transform bằng SWC để giảm thời gian biên dịch; điểm nào phải được kiểm chứng?
A. Các phụ thuộc npm bị xóa khỏi lockfile khi chuyển
B. Các snapshot cũ tự được ghi lại bởi SWC compiler
C. Các phép biến đổi cùng plugin và target tương đương
D. Mọi Node API đều được polyfill theo cách mặc định
Đáp án đúng: C

Ứng dụng dùng SWC để chuyển TypeScript và chạy nhanh hơn, nhưng cần bảo đảm type safety; công cụ nào bổ sung hợp lý?
A. Dùng npm ci --silent để phát hiện lỗi type inference
B. Dùng SWC minify để kiểm tra logic kiểu lúc runtime
C. Dùng Prettier --write làm lớp kiểm tra kiểu cuối
D. Tách type-check bằng tsc --noEmit hoặc tương đương
Đáp án đúng: D

Một bundler xuất một file JS hợp lệ cú pháp nhưng lỗi vì browser không có API Web mới; cách phân biệt nào đúng?
A. Module splitting sẽ loại mọi API không được hỗ trợ
B. Biến đổi cú pháp và bổ sung API runtime là hai việc khác
C. Source map và tree shaking tự tái tạo mọi browser API
D. Minify và type-check luôn bảo đảm đầy đủ API runtime
Đáp án đúng: B

Dự án muốn chọn API và cú pháp theo hỗ trợ browser; cơ sở nào hữu ích cho build tooling?
A. Transpile cú pháp khác với polyfill API runtime
B. Tên package trong workspace xác định API có sẵn
C. Số lượng unit tests quyết định mức ECMAScript dùng
D. Tên thư mục assets quyết định phiên bản browser hỗ trợ
Đáp án đúng: A

Một project dùng Vitest và import alias định nghĩa trong cấu hình Vite; điểm nào nên xác minh để test khớp dev build?
A. Snapshot tự tạo alias mới khi chạy file kiểm thử
B. npm publish tự thay module resolver khi Vitest chạy
C. Gói Jest tự đọc mọi biến cấu hình của Vite project
D. Dùng targets/Browserslist cho trình duyệt đích
Đáp án đúng: D

Một dự án Jest dùng cú pháp TypeScript/JSX nhưng runner báo không đọc được file; giải pháp nào nên cân nhắc?
A. Đồng bộ resolve alias với test runner Vitest
B. Tăng timeout để parser tự hiểu cú pháp JS mới
C. Chạy Prettier để biến JSX thành bundle runtime
D. Thêm package-lock vào thư mục test để parser đọc
Đáp án đúng: A

Bài test truy cập document và window nhưng đang chạy trong môi trường Node thuần; cấu hình nào phù hợp?
A. Chọn bundle output ESM để Node tự tạo document
B. Chọn môi trường Node thuần và bật test isolation
C. Chọn Babel preset-env để tự mở cửa sổ browser
D. Chọn môi trường DOM giả lập như jsdom cho test UI
Đáp án đúng: D

Một unit test cho hàm đọc file Node không cần DOM, nhưng suite mặc định jsdom; môi trường nào hợp lý?
A. Môi trường service worker để chạy React components
B. Môi trường node để kiểm thử các API runtime Node
C. Môi trường CSS loader để đọc các snapshot text
D. Môi trường browser để kiểm thử window và document
Đáp án đúng: B

Một test async đã gọi fetch nhưng không await kết quả và kết thúc sớm; cách sửa nào phù hợp?
A. Đổi tên test file để Vitest tự xử lý network
B. Return hoặc await Promise để runner chờ assertion
C. Thêm snapshot cho dữ liệu trước khi fetch kết thúc
D. Tăng số worker cho Jest để Promise tự hoàn tất
Đáp án đúng: B

Một module dùng setTimeout cho debounce, đội muốn test nhanh và ổn định; công cụ kiểm thử nào hữu ích?
A. Bundle minify để rút ngắn thời gian chờ runtime
B. Snapshot update để đổi độ trễ của timer thực
C. Lint auto-fix để callback timeout chạy ngay
D. Return hoặc await Promise để runner đợi
Đáp án đúng: D

Một bài test mock HTTP chỉ kiểm tra số lần gọi mà bỏ qua status và body; cải thiện nào đúng?
A. Mô phỏng cả tình huống thành công, lỗi và timeout
B. Bật watch mode để assertion tự xuất hiện
C. Bỏ xử lý rejected Promise khỏi test runner
D. Chạy cùng một request thật nhiều lần nhưng không assert
Đáp án đúng: A

Một snapshot test lớn luôn đổi khi thay format không ảnh hưởng hành vi; làm gì để tăng giá trị test?
A. Tắt toàn bộ test UI và chỉ chạy build production
B. Thêm nhiều ảnh chụp cùng DOM cho mỗi test case
C. Bật prettier --write trước mọi snapshot update
D. Dùng assertion hành vi có mục tiêu và review snapshot
Đáp án đúng: D

Một pipeline đạt coverage 95% nhưng không có ca lỗi khi dependency reject; đánh giá nào phù hợp?
A. Độ phủ cao có thể thay kiểm tra tích hợp thực tế
B. Độ phủ cao tự bảo đảm không còn lỗi race condition
C. Độ phủ cao không thay thế kiểm tra nhánh lỗi trọng yếu
D. Độ phủ cao chứng minh toàn bộ asynchronous flow đúng
Đáp án đúng: C

Một test sửa global mock và không reset khiến test sau thất bại ngẫu nhiên; cách xử lý nào phù hợp?
A. Chạy mọi test song song hơn để tránh đụng state
B. Coverage cao không thay test nhánh lỗi
C. Tăng giới hạn nhớ để biến mock hết tác động
D. Bỏ assertions của test chạy sau trong suite
Đáp án đúng: B

Một bộ test Promise hiếm khi thất bại do timer và microtask chạy khác thứ tự; cách kiểm tra nào tốt hơn?
A. Tăng timeout của CI để cấm microtask đến muộn
B. Cố định thứ tự test file thay cho đồng bộ task
C. Tăng sleep thật dài trong mọi test có Promise
D. Điều khiển deferred Promise và lịch trình thay vì sleep
Đáp án đúng: D

Một test API dùng Vitest nhưng lẫn cấu hình ESM không tương thích với Jest đang cài cùng repo; nên làm gì?
A. Dùng phiên bản Prettier để tự chuyển runner config
B. Bỏ mọi script test và dựa vào HMR khi phát triển
C. Tách cấu hình runner và kiểm tra module transform từng bộ
D. Trộn cả hai file cấu hình vào một object không phân biệt
Đáp án đúng: C

Monorepo có package UI và app cùng dùng một phiên bản lockfile; lợi ích chính của workspace là gì?
A. Tự triển khai mỗi package lên CDN khi commit
B. Đảm bảo mọi package đều có cùng runtime entry point
C. Tách config phù hợp với từng test runner
D. Thay toàn bộ module import bằng liên kết HTTP
Đáp án đúng: C

Một dự án pnpm có nhiều workspace package nhưng gói mới không được nhận diện; file nào cần kiểm tra?
A. package-lock.json chứa tên package cho pnpm workspace
B. pnpm-workspace.yaml chứa pattern chọn workspace
C. vite.config.js chứa các thư mục workspace để link
D. eslint.config.js chứa danh sách package được publish
Đáp án đúng: B

Một monorepo có A phụ thuộc B, pipeline build A trước khi build B sinh declaration files; điều gì cần sửa?
A. Kiểm tra pattern trong pnpm-workspace.yaml
B. Tăng parallelism mà không xét quan hệ giữa gói
C. Chạy formatter cho A để sinh declarations của B
D. Đổi tên A theo thứ tự alphabet trước B
Đáp án đúng: A

Một thay đổi chỉ chạm package docs, nhưng pipeline chạy tất cả app builds tốn kém; chiến lược nào phù hợp?
A. Dựa vào tên branch để đo mức ảnh hưởng của source
B. Bỏ tất cả test vì source app không thay đổi trực tiếp
C. Chạy test trong package docs rồi bỏ qua consumer
D. Xác định package bị ảnh hưởng và dependency liên quan
Đáp án đúng: D

Một gói workspace khai báo dependency runtime thiếu nhưng chạy được do node_modules được hoist; cách cải thiện nào đúng?
A. Bật hoisting nhiều hơn để lỗi không xuất hiện ở CI
B. Đổi tất cả peerDependencies thành optionalDependencies
C. Gộp mọi package vào một thư mục source duy nhất
D. Khai báo dependency trong manifest của package sử dụng
Đáp án đúng: D

Một monorepo có nhiều ứng dụng dùng version React khác nhau gây xung đột peer deps; cần kiểm tra gì?
A. Đổi tên thư mục package để Node chọn đúng React
B. Thay kích thước bundle output trong webpack
C. Ràng buộc peer và policy phiên bản tại ranh giới gói
D. Thiết lập Prettier indent giống nhau giữa các ứng dụng
Đáp án đúng: C

Thư viện UI muốn tránh đóng kèm React vào bundle phát hành; cấu hình gói nào phù hợp?
A. Dùng bundledDependencies để copy React vào tarball
B. Dùng devDependencies rồi bundle React vào mọi output
C. Dùng optionalDependencies để tạo React runtime riêng
D. Dùng peerDependencies và externalize React khi build
Đáp án đúng: D

Một thư viện JavaScript phát hành ESM và CommonJS cần cho resolver chọn đúng file; trường nào hỗ trợ nhánh điều kiện?
A. funding chỉ định entry point cho mỗi môi trường
B. Khai báo React peer và externalize khi build
C. scripts chọn định dạng theo lệnh npm install
D. keywords liệt kê file cần chọn khi chạy runtime
Đáp án đúng: B

Gói npm cung cấp TypeScript declarations bên cạnh JavaScript build; metadata nào giúp consumer tìm khai báo kiểu?
A. Trường engines xác định đường dẫn đến type definitions
B. Trường bin phân loại module chỉ dùng khi build
C. Trường types hoặc exports điều hướng tới declarations
D. Trường license phân biệt kiểu TypeScript và JavaScript
Đáp án đúng: C

Một thư viện phát hành hai module format và giữ state singleton trong cả hai, consumer import lẫn require; rủi ro nào cần xử lý?
A. Hai bản module có thể tạo hai instance state riêng biệt
B. ESLint sẽ tự trộn hai version singleton lúc chạy
C. Prettier sẽ sửa định dạng để nhập chung cùng state
D. Hai bản module chắc chắn dùng chung một bộ nhớ module
Đáp án đúng: A

Một package khai báo sideEffects:false nhưng import CSS chỉ để áp dụng style bị xóa trong build; nên điều chỉnh gì?
A. Đổi tên CSS thành JSX để module luôn được include
B. Tắt mọi ESM exports để CSS được tải vô điều kiện
C. Thêm snapshot test để build tự thêm stylesheet
D. Hai module có thể tạo state singleton riêng
Đáp án đúng: D

Một package muốn giới hạn entry points public thay vì cho import file nội bộ tùy ý; trường nào phù hợp?
A. scripts định nghĩa đường import của mọi file runtime
B. exports công khai rõ các đường import được hỗ trợ
C. dependencies khóa đường truy cập từ package khác
D. engines liệt kê các source file được phép import
Đáp án đúng: B

Một ứng dụng browser dùng gói phụ thuộc trực tiếp vào Node fs nhưng build lỗi; nên đánh giá gì đầu tiên?
A. Tăng độ rộng output chunk để browser đọc được fs
B. Đổi Prettier line endings để bật quyền filesystem
C. Khả năng chạy trên browser và bản thay thế phù hợp
D. Tắt Vitest mocks để bundler chấp nhận Node fs
Đáp án đúng: C

Một màn hình hiếm dùng kéo theo thư viện đồ họa lớn làm bundle đầu nặng; giải pháp nào phù hợp?
A. Đổi source map thành inline để giảm tải mạng
B. Gộp tất cả JS vào một file để tăng hiệu quả cache
C. Tách lazy chunk bằng dynamic import tại điểm cần
D. Tăng mức logging của bundler để giảm mã tải đầu
Đáp án đúng: C

CI yêu cầu cài dependency không sửa lockfile, dự án dùng pnpm; tùy chọn nào phù hợp?
A. pnpm update --latest để chọn bản mới tương thích
B. pnpm install --frozen-lockfile để cài theo lockfile
C. pnpm add -D để tự thêm tool mới khi chạy CI
D. pnpm install --no-lockfile để bỏ qua mọi phiên bản
Đáp án đúng: B

Một pipeline cache node_modules giữa các job khác OS rồi xuất hiện binary native sai kiến trúc; nên cải thiện gì?
A. Bật Prettier để đổi kiến trúc dependency khi cài
B. Dùng một khóa cache toàn tổ chức cho mọi runner
C. Bỏ lockfile để mỗi máy tự chọn binary mới
D. pnpm install --frozen-lockfile theo lockfile
Đáp án đúng: D

Một nhóm chạy lint và unit tests nhưng chưa build production artifact trước merge; bổ sung kiểm tra nào có giá trị nhất?
A. Chạy build sản phẩm và kiểm thử smoke trên đầu ra
B. Tăng số snapshot mà không kiểm tra entry runtime
C. Kiểm tra định dạng package.json trên nhánh chính
D. Bật HMR lâu hơn để phát hiện mọi lỗi build
Đáp án đúng: A

Pipeline CI ghi API token vào biến VITE_PUBLIC_TOKEN để dùng trong mã browser; đánh giá nào chính xác?
A. Source map ở chế độ tắt bảo đảm không ai đọc token
B. Package manager sẽ xóa token khỏi JavaScript runtime
C. Biến đưa vào client bundle không phải nơi chứa bí mật
D. Minifier sẽ tự mã hóa API token trước khi publish
Đáp án đúng: C

Bản production phát hành public source map chứa source có thông tin nội bộ; bước nào cần xem xét?
A. Tăng cache-control cho mọi file source map trên CDN
B. Chính sách tạo và cung cấp source map theo độ nhạy
C. Chuyển source map sang định dạng JSON compact hơn
D. Bật hot reload cho source map để giảm rủi ro
Đáp án đúng: B

Trước khi publish thư viện npm, nhóm cần kiểm tra file thực sự đi vào package; bước nào phù hợp?
A. npm audit --fix để in toàn bộ nội dung tarball
B. npm pack --dry-run rồi review danh sách file đóng gói
C. npm cache clean để loại file nội bộ khỏi release
D. npm test --watch để giữ package mở trước publish
Đáp án đúng: B

Release dùng tag v2.0.0 nhưng package.json còn v1.9.0; việc nào nên làm trước publish?
A. Chạy Prettier để sửa số version trong git tag
B. Bỏ tất cả peerDependencies để tránh lỗi version
C. Đồng bộ version, tag và kiểm tra hợp đồng SemVer
D. Đổi source map để chứa tên tag mới trong runtime
Đáp án đúng: C

Sau khi build, nhóm muốn truy xuất nguồn và checksum artifact trong tình huống rollback; nên lưu những dữ liệu nào?
A. Đồng bộ version, release tag và SemVer
B. Số lượng warnings trong lúc chạy npm install
C. Độ dài của tên package ở npm registry
D. Danh sách thay đổi định dạng của file source
Đáp án đúng: A

Một package version mới được publish nhưng thiếu file ESM entry và consumer lỗi import; kiểm chứng nào hữu ích nhất?
A. Kiểm tra tên branch trong metadata artifact
B. Cài thử tarball đóng gói và test cả import lẫn require
C. Chạy lại dev server trên repo gốc để xem HMR
D. So sánh coverage của unit test trước publish
Đáp án đúng: B

Một pipeline publish npm cần chứng minh artifact được build từ workflow đáng tin; phương án nào phù hợp?
A. Dùng provenance và quyền CI giới hạn theo workflow
B. Tắt audit logs để lệnh publish chạy ít lỗi
C. Gắn tên release vào comments của mọi file source
D. Đưa long-lived registry token vào public repository
Đáp án đúng: A
