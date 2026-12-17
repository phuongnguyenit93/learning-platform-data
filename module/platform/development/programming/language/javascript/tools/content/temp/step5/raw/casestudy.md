Một nhóm bắt đầu ứng dụng JavaScript bằng npm init nhưng để trống trường engines trong package.json, khiến người dùng cài đặt với phiên bản Node.js cũ và gặp lỗi cú pháp lúc chạy.
Một dự án cài các thư viện bằng npm install không giữ lại package-lock.json, khiến cùng một commit được triển khai trên hai máy nhưng nhận các phiên bản phụ thuộc gián tiếp khác nhau.
Một pipeline CI dùng npm install thay vì npm ci và tự cập nhật lockfile khi cài đặt, làm bản build không còn khớp với cây phụ thuộc đã được review.
Một ứng dụng khai báo phụ thuộc bằng dấu mũ trong semver, nhưng lần cài mới nhận bản minor chứa thay đổi hành vi khiến giao diện bị lỗi mà package.json không đổi.
Một package dùng phiên bản 0.x với dấu mũ và nhóm tưởng quy tắc tương thích của semver giống các bản từ 1.0 trở lên, khiến cập nhật dependency gây lỗi ngoài dự kiến.
Một thư viện có peerDependencies yêu cầu bản React cũ nhưng ứng dụng đã nâng React mới, khiến npm báo xung đột khi cài đặt trong dự án của khách hàng.
Một plugin chỉ dùng ở môi trường phát triển bị đặt trong dependencies, khiến bản phát hành cài thêm công cụ test và tăng diện tích phụ thuộc runtime.
Một thư viện dùng trực tiếp một package chỉ xuất hiện trong devDependencies, nên chạy trong môi trường chỉ cài production dependencies gặp lỗi không tìm thấy module.
Một dự án buộc dùng npm audit fix --force để xóa mọi cảnh báo, nhưng lệnh nâng một thư viện qua major version làm API hiện tại không còn tương thích.
Một báo cáo bảo mật đánh dấu lỗ hổng ở dependency gián tiếp không được import trực tiếp, khiến nhóm không biết cần cập nhật package gốc hay dùng overrides.
Một ứng dụng dùng npm overrides để ép phiên bản phụ thuộc gián tiếp, nhưng bản mới có API không tương thích với package đang sử dụng nó.
Một dự án dùng dependency lấy trực tiếp từ nhánh Git chưa cố định commit, khiến các bản build được gọi là cùng phiên bản nhưng nội dung package khác nhau.
Một nhóm cài package bằng một tag phát hành thử rồi không khóa phiên bản chính xác, khiến lần dựng lại môi trường nhận bản prerelease mới ngoài kế hoạch.
Một repository lưu file .npmrc chứa token đăng nhập registry cá nhân, dẫn đến secret có mặt trong lịch sử commit và image CI.
Một ứng dụng lấy package từ private registry nhưng cấu hình registry toàn cục cho mọi scope, khiến thư viện công khai cũng được yêu cầu qua máy chủ nội bộ.
Một tổ chức có package nội bộ trùng tên với package công khai, tạo rủi ro dependency confusion khi cấu hình scope và registry không nhất quán.
Một pipeline phát hành chạy lifecycle script của package không tin cậy trước khi kiểm tra nội dung phụ thuộc, khiến bước cài đặt có thể thực thi mã ngoài dự kiến.
Một thư viện JavaScript khai báo optionalDependencies cho module native tăng tốc, nhưng ứng dụng hiểu việc cài đặt tùy chọn thất bại là lỗi bắt buộc và dừng toàn bộ tiến trình.
Một ứng dụng dùng thư viện native có prebuilt binary cho Windows nhưng không có cho Linux ARM, khiến npm install thành công ở máy lập trình nhưng thất bại trên máy triển khai.
Một dự án cập nhật phiên bản Node.js trên CI nhưng không kiểm tra phiên bản npm đi kèm, làm cấu trúc lockfile và hành vi peer dependency thay đổi.
Một package đặt scripts.build khác scripts.prepare, nhưng quy trình đóng gói và cài từ Git chạy những lifecycle script khác so với mong đợi.
Một ứng dụng sử dụng npm link khi phát triển thư viện cục bộ, nhưng trong môi trường đóng gói có hai bản phụ thuộc singleton khiến state bị nhân đôi.
Một package được công bố lên registry với trường files bỏ sót thư mục dist, nên người dùng cài được package nhưng import entrypoint báo thiếu file.
Một nhóm thử package bằng cách import trực tiếp từ thư mục workspace, nhưng artifact do npm pack tạo thiếu asset quan trọng và chỉ lỗi sau khi publish.
Một repository dùng npm cache để tăng tốc CI nhưng cache key không phân biệt phiên bản Node.js và hệ điều hành, khiến dữ liệu build native tái sử dụng sai mục tiêu.
Một dự án chuyển từ npm sang pnpm mà giữ cả package-lock.json và pnpm-lock.yaml, khiến lập trình viên và CI cài hai cây phụ thuộc không giống nhau.
Một monorepo pnpm có package import thư viện chỉ được package khác khai báo, nên mã chạy được với node_modules hoisted trước đây nhưng bị lỗi khi dùng cách liên kết phụ thuộc nghiêm ngặt.
Một ứng dụng cài bằng pnpm và một công cụ cũ tự tìm package bằng cách duyệt thư mục node_modules phẳng, khiến công cụ không thấy cấu trúc liên kết symbolic link.
Một nhóm dùng pnpm install --frozen-lockfile trong CI nhưng vừa sửa package.json mà chưa cập nhật pnpm-lock.yaml, khiến bước cài đặt bị chặn.
Một monorepo chạy pnpm -r --parallel run build dù package ứng dụng phụ thuộc artifact được tạo từ package thư viện, khiến các bước chạy đồng thời đọc output cũ khi CI build từ sạch.
Một dự án pnpm dùng workspace:* để buộc phụ thuộc nội bộ, nhưng một package con được xuất bản riêng và metadata dependency khi đóng gói không đúng kỳ vọng.
Một monorepo pnpm có nhiều version của cùng package transitively, khiến hai phần chạy chung ứng dụng sử dụng các phiên bản khác nhau của thư viện trạng thái.
Một ứng dụng dùng pnpm overrides ở root để sửa lỗi bảo mật, nhưng package con được build độc lập ngoài workspace vẫn kéo phiên bản cũ.
Một nhóm xóa store của pnpm sau mỗi job CI trong khi cũng khôi phục node_modules từ cache, khiến thời gian cài đặt và tính ổn định thấp hơn dự kiến.
Một workspace pnpm dùng package có peer dependency chưa được cung cấp đúng phạm vi, nên bản build của một app chạy được nhưng app khác gặp lỗi phân giải module.
Một dự án chuyển từ Yarn Classic sang Yarn Berry mà không thống nhất cấu hình nodeLinker, khiến IDE, bundler và script tìm node_modules với những giả định khác nhau.
Một package phát triển với Yarn Plug'n'Play không thể resolve module trong một công cụ đời cũ vốn đọc node_modules trực tiếp, khiến lint và build thất bại dù lockfile hợp lệ.
Một repo có yarn.lock nhưng developer cài bằng npm theo thói quen, dẫn đến package-lock.json mới và kết quả kiểm thử khác với CI.
Một ứng dụng dùng Yarn resolutions để ép package gián tiếp, nhưng thay đổi chưa được review với peerDependencies và tương thích runtime của package cha.
Một nhóm nâng Yarn qua Corepack trên CI nhưng không cố định trường packageManager, nên cùng repository dùng các phiên bản trình quản lý gói khác nhau.
Một workspace Yarn có script chạy trong package con nhưng kỳ vọng tìm binary ở package root, khiến command chạy được tại thư mục gốc nhưng lỗi khi gọi từ workspace.
Một package nội bộ dùng npm, package khác dùng pnpm và nhóm dùng chung một thư mục node_modules trên máy phát triển, khiến việc liên kết và lockfile không phản ánh đúng trạng thái.
Một monorepo khai báo workspace theo glob quá rộng, vô tình bao gồm thư mục examples cũ có dependencies lỗi thời và làm bước cài đặt bị xung đột.
Một CLI trong monorepo dùng npx để chạy công cụ chưa được khai báo dependency, khiến CI có thể lấy phiên bản trên registry khác với bản máy phát triển.
Một dự án muốn xuất bản package được hoist trong workspace, nhưng bản npm pack không bao gồm một package nội bộ đang được tham chiếu qua đường dẫn tương đối.
Một nhóm cấu hình caching theo hash package.json nhưng không tính lockfile, nên thay đổi dependency gián tiếp vẫn tái sử dụng cache không phù hợp.
Một repo cho phép cả npm, pnpm và Yarn mà không có hướng dẫn hoặc gate, khiến số lượng lỗi liên quan lockfile gia tăng sau mỗi lần merge.
Một dự án JavaScript có file .eslintrc cũ nhưng nâng lên ESLint bản dùng flat config, khiến lệnh lint không tải cấu hình như nhóm dự kiến.
Một monorepo có nhiều file eslint.config.js trong các thư mục và người chạy lint từ root nhận tập rule khác khi chạy trong package con.
Một dự án bật rule no-unused-vars cho JavaScript nhưng dùng một công cụ chuyển mã sinh ra nhiều binding tự động, khiến lệnh lint thất bại trong thư mục generated.
Một ứng dụng dùng ESLint với parser đặt sai sourceType, nên file ES module chứa import bị phân tích thành script thông thường và báo lỗi cú pháp.
Một repository có file cấu hình Node.js CommonJS và mã ứng dụng ESM, nhưng ESLint áp cùng bộ globals cho toàn bộ file dẫn đến cảnh báo process hoặc window sai bối cảnh.
Một nhóm thêm plugin ESLint theo hướng dẫn của phiên bản cũ nhưng flat config không nạp plugin đúng cấu trúc, khiến rule custom không được tìm thấy.
Một dự án bật no-undef cho môi trường browser nhưng test chạy trong Node, khiến các biến describe và test bị báo lỗi trong file test.
Một codebase dùng ESLint --fix cho mọi rule ngay trong CI, làm pipeline thay đổi file nguồn thay vì chỉ báo diff cần sửa.
Một dự án tắt toàn bộ rule bằng eslint-disable ở đầu file chỉ để vượt một cảnh báo, khiến lỗi khác trong cùng file không còn được phát hiện.
Một bộ lint dùng rule có hỗ trợ type information nhưng cấu hình parser không chỉ tới project TypeScript phù hợp, khiến lint chậm hoặc thất bại khi phân tích kiểu.
Một repository có ESLint và Prettier cùng áp quy tắc thụt lề khác nhau, khiến hai bước kiểm tra thay đổi qua lại cùng một file không bao giờ ổn định.
Một nhóm cài eslint-config-prettier nhưng vẫn giữ plugin định dạng cũ chạy với cấu hình riêng, nên kết quả prettier --check và ESLint vẫn bất đồng.
Một project thiết lập prettier --write ở máy developer nhưng CI chỉ lint mà không chạy prettier --check, khiến code chưa định dạng vẫn được merge.
Một monorepo có package dùng dấu nháy đơn và package dùng dấu nháy kép, nhưng Prettier root config ghi đè mọi lựa chọn khiến diff tăng mạnh.
Một dự án lưu file .prettierrc dưới thư mục con nhưng editor luôn chạy formatter từ workspace root, khiến một số file bị áp quy tắc khác với CI.
Một ứng dụng có file JSON, CSS và Markdown do công cụ sinh ra; script format tự chạy trên toàn bộ dist làm thay đổi artifact build không mong muốn.
Một dự án dùng .prettierignore không loại file minified và snapshot lớn, khiến quá trình định dạng mất nhiều thời gian và tạo diff không có giá trị.
Một codebase trộn CRLF và LF giữa Windows với Linux, khiến prettier --check liên tục thất bại mặc dù logic chương trình không thay đổi.
Một nhóm thêm plugin Prettier cho template mới nhưng CI không cài plugin này, khiến cú pháp của file được định dạng khác trên từng máy.
Một repository muốn dùng ESLint cache để giảm thời gian CI nhưng cache được chia sẻ qua các nhánh với cấu hình rule khác nhau, gây kết quả kiểm tra không ổn định.
Một công cụ lint chạy trên mã đã bundle thay vì source, khiến hàng nghìn cảnh báo xuất hiện từ dependency và mã máy sinh mà nhóm không sở hữu.
Một nhóm coi không có lỗi lint đồng nghĩa mã đúng, nhưng dữ liệu API thiếu trường vẫn làm runtime crash vì kiểm tra tĩnh không bao phủ hợp đồng dữ liệu bên ngoài.
Một tổ chức yêu cầu rule custom chặn import từ module nội bộ cấm sử dụng nhưng rule lại so theo chuỗi tên file tương đối, khiến alias import lách qua kiểm tra.
Một ứng dụng nâng plugin ESLint lên bản major mới nhưng giữ cấu hình rule cũ, khiến pipeline dừng ở bước cấu hình thay vì phát hiện vấn đề trong mã.
Một nhóm cho phép editor tự format khi save nhưng pre-commit hook cũng format những file khác ngoài phần được stage, khiến commit chứa thay đổi không được review.
Một dự án dùng Vite dev server và import một package CommonJS có side effect, nhưng tối ưu hóa dependency ở dev khác với bản build production khiến lỗi chỉ xuất hiện sau deploy.
Một ứng dụng dùng import.meta.env cho URL API nhưng đặt tên biến thiếu tiền tố VITE_, khiến giá trị không tồn tại trong mã trình duyệt sau build.
Một developer đưa secret backend vào biến VITE_PRIVATE_KEY với suy nghĩ chỉ tồn tại trong môi trường CI, khiến giá trị được nhúng vào bundle public.
Một dự án tạo hai file .env.production và .env.staging nhưng script build chạy sai mode, khiến bản staging gọi API production.
Một ứng dụng Vite hoạt động ở domain gốc nhưng khi đưa lên subpath /portal thì file JS và CSS bị 404 do cấu hình base không khớp đường triển khai.
Một SPA dùng router với history mode và Vite nhưng server production không fallback về index.html, khiến refresh route sâu trả 404.
Một app dùng Vite alias @ trỏ tới src trên máy local nhưng cấu hình kiểm tra module của IDE không hiểu alias, khiến lint/test và build phân giải đường dẫn khác nhau.
Một nhóm chỉ kiểm thử HMR trong dev rồi phát hành mà chưa build production, nên lỗi tree shaking và chunk loading không được phát hiện.
Một ứng dụng dùng import động để tải widget nặng khi cần nhưng yêu cầu import path do người dùng cung cấp, khiến bundler không thể xác định tập module đưa vào build.
Một project Vite nhập CSS từ package bên ngoài nhưng build production loại bớt CSS do cách import và điều kiện tree shaking, làm giao diện thiếu kiểu sau triển khai.
Một ứng dụng tải ảnh bằng đường dẫn string được ghép từ biến runtime trong src/assets, nên Vite không nhận diện để đưa các ảnh vào manifest build.
Một nhóm dựa vào import.meta.glob để nạp route, nhưng glob quá rộng làm bundle chứa cả các file chỉ dành cho kiểm thử và công cụ nội bộ.
Một app Vite cần proxy API trong dev nhưng bản production không có proxy tương đương, khiến request CORS bị lỗi khi deploy lên hai origin khác nhau.
Một nhóm chỉnh server.proxy của Vite rồi tin rằng endpoint thật đã được bảo vệ, trong khi API production chưa có kiểm tra xác thực và phân quyền tương ứng.
Một thư viện ESM dùng top-level await nhưng Vite build target quá cũ, khiến một số trình duyệt được hỗ trợ nhận lỗi cú pháp ở runtime.
Một ứng dụng phụ thuộc thư viện dùng Node built-ins trong trình duyệt, khiến Vite build hoặc thực thi báo module không phù hợp môi trường.
Một dự án dùng Vite define để thay đổi hằng số môi trường nhưng vô tình đặt cả token nhạy cảm vào cấu hình build công khai.
Một thư viện dùng Vite library mode nhưng đầu ra chỉ có ESM trong khi người tiêu dùng cũ dùng require, khiến việc nạp package thất bại ở Node CommonJS.
Một package xây bằng Vite library mode nhưng không externalize React, làm bundle thư viện chứa thêm một bản React và gây lỗi hooks trong ứng dụng tiêu thụ.
Một ứng dụng có hàng trăm entrypoint build từ Vite nhưng chưa xác định quy tắc chunking, khiến việc phát hành thay đổi nhiều asset không liên quan.
Một bản phát hành Vite có hash mới cho entrypoint nhưng CDN vẫn giữ HTML cũ trỏ tới chunk đã bị xóa, gây lỗi import động sau khi deploy.
Một nhóm muốn dùng Vite trong dự án nhiều entry HTML nhưng chỉ cấu hình một entry, làm các trang phụ không xuất hiện trong thư mục dist.
Một dev server Vite dùng plugin biến đổi mã tùy chỉnh nhưng plugin chạy khác giữa serve và build, khiến ứng dụng production mất một import quan trọng.
Một ứng dụng dùng Vitest với môi trường test Node nhưng module giao diện truy cập document ngay khi import, khiến suite thất bại trước khi có thể thiết lập DOM giả.
Một package thư viện dùng Rollup để xuất ESM và CommonJS nhưng package.json exports trỏ cả import và require tới cùng một file ESM.
Một thư viện Rollup khai báo React là external nhưng không khai báo peer dependency, khiến người dùng cài package không nhận được cảnh báo thiếu React.
Một dự án dùng Rollup tree shaking và đánh dấu mọi module không có side effect, khiến file đăng ký Custom Element bị loại bỏ khỏi bundle dù tính năng cần nó.
Một module chỉ thực hiện đăng ký sự kiện trong top-level side effect nhưng import không sử dụng giá trị nào, nên Rollup loại import khi cấu hình package sai.
Một thư viện tạo nhiều entry trong Rollup nhưng cấu hình tên file output cho các entry trùng nhau, khiến bước build phát sinh xung đột tên artifact và không xuất được gói như dự kiến.
Một ứng dụng Rollup dùng dynamic import cho module phụ nhưng đặt output.inlineDynamicImports theo cách làm thay đổi số bundle và hành vi lazy loading.
Một library dùng Rollup với preserveModules để giữ cây module, nhưng exports map chỉ liệt kê một đường dẫn nên nhiều module deep import không được hỗ trợ.
Một nhóm đóng gói thư viện có CSS và font bên cạnh module JS, nhưng bước publish chỉ lấy file .js nên ứng dụng tiêu thụ thiếu tài nguyên.
Một package Rollup muốn hỗ trợ trình duyệt và Node nhưng external hóa module fs, khiến bản browser bundle vẫn chứa import fs không chạy được.
Một thư viện dựa vào biến process.env.NODE_ENV nhưng Rollup không thay thế trước khi minify, khiến nhánh development vẫn tồn tại trong bản production.
Một package Rollup dùng plugin resolve và commonjs theo thứ tự không phù hợp, làm một dependency CommonJS không được đưa vào bundle đúng cách.
Một dự án áp plugin Babel sau bước minify của Rollup, khiến mã được sinh lại không còn tối ưu và source map khó đối chiếu.
Một thư viện xuất các file .d.ts tách riêng với JS nhưng trường types trỏ sai đường dẫn, khiến project TypeScript tiêu thụ không đọc được declaration.
Một package Dual ESM/CJS có singleton module state, nhưng ứng dụng import bằng ESM và require bằng CommonJS trong cùng tiến trình nên tạo hai instance khác nhau.
Một thư viện dùng trường main, module và exports không đồng nhất, khiến Node, bundler và test runner tải các entrypoint khác nhau của cùng package.
Một package xuất default và named exports khác nhau giữa ESM/CJS, khiến ứng dụng Jest nhận giá trị undefined dù Vite dev chạy đúng.
Một nhóm muốn minify bundle Rollup nhưng nội dung bao gồm chuỗi bản quyền và thông báo license bắt buộc, khiến công cụ loại phần comment cần giữ.
Một dự án đánh giá kích thước bundle chỉ qua tổng byte chưa nén, không tính gzip, brotli và tần suất tải lại chunk thực tế.
Một thư viện đánh dấu sideEffects false trong package.json dù import file CSS thực hiện tác động lên giao diện, khiến ứng dụng tiêu thụ mất style ở bản production.
Một package Rollup xây cho Node vẫn đưa dependency đã có sẵn trong runtime vào bundle, gây tăng kích thước và xung đột phiên bản khi cập nhật.
Một nhóm cần giữ nguyên tên biến hoặc class để plugin runtime tìm bằng reflection, nhưng bước minification thay đổi tên và làm logic phát hiện thất bại.
Một ứng dụng webpack có module JS và CSS nhưng thiếu loader hoặc rule phù hợp, khiến build không phân tích được cú pháp của stylesheet.
Một dự án webpack xử lý ảnh và font bằng file-loader đời cũ trong khi cấu hình mới dùng asset modules, khiến cùng tài nguyên bị emit hai lần.
Một app webpack dùng splitChunks để tối ưu cache nhưng tách quá nhiều chunk nhỏ, làm tải lần đầu tăng số request và chậm trên mạng di động.
Một trang dùng webpack dynamic import để tải editor sau khi người dùng mở modal, nhưng publicPath sai làm runtime request chunk từ domain phát triển.
Một build webpack dùng contenthash cho asset nhưng HTML được cache quá lâu, dẫn tới browser tham chiếu tới chunk không còn trên CDN.
Một đội bật webpack devtool cho source map production nhưng vô tình công bố file map chứa đường dẫn nội bộ và mã nguồn không mong muốn.
Một ứng dụng webpack cấu hình DefinePlugin với giá trị string không được JSON-stringify đúng cách, khiến bundle bị lỗi hoặc định nghĩa không như dự kiến.
Một module React được chia sẻ qua Module Federation nhưng host và remote không thống nhất yêu cầu singleton và phiên bản React, dẫn đến lỗi hook sau cập nhật remote.
Một ứng dụng Module Federation tải remote tại runtime nhưng không có cơ chế fallback khi remote không khả dụng, khiến cả trang host bị lỗi.
Một nhóm bật persistent filesystem cache của webpack nhưng dùng cache cũ sau khi đổi loader tùy biến, khiến kết quả build không phản ánh mã mới.
Một cấu hình webpack chứa cả babel-loader và swc-loader áp lên cùng file, khiến file được transpile hai lần với thiết lập target khác nhau.
Một project webpack dùng externals để bỏ dependency khỏi bundle nhưng HTML production không cung cấp global tương ứng, làm runtime báo lỗi thiếu thư viện.
Một ứng dụng webpack gọi webpack-dev-server và dựa vào proxy để xử lý CORS, nhưng server phát hành chưa có cấu hình API hoặc reverse proxy.
Một team chạy webpack build trong CI với một plugin phân tích mã quá nặng, làm bộ nhớ tiến trình Node vượt giới hạn runner và job bị dừng.
Một thư viện webpack được bundle theo định dạng UMD để chạy trong browser và Node, nhưng global name xung đột với một thư viện khác trên trang.
Một SPA webpack phục vụ từ CDN khác origin nhưng chính sách CSP không cho phép script tải từ CDN, khiến chỉ bản production bị chặn.
Một build webpack dùng một chunk vendor lớn cho mọi route, khiến người dùng trang đăng nhập phải tải code thư viện chỉ dùng ở dashboard.
Một đội bật webpack watch trong môi trường không hỗ trợ filesystem events ổn định, khiến thay đổi file không kích hoạt rebuild và developer xem mã cũ.
Một ứng dụng webpack có module plugin import được qua alias trong build nhưng Jest không map alias, khiến cùng source thất bại trong test.
Một thư viện sử dụng esbuild để bundling rất nhanh nhưng plugin trước đây phụ thuộc đầy đủ Babel AST, khiến việc chuyển công cụ phá hỏng phép biến đổi tùy chỉnh.
Một nhóm dùng esbuild target es2019 cho mã chứa tính năng runtime không có ở trình duyệt mục tiêu, khiến build thành công nhưng ứng dụng vẫn lỗi tại runtime.
Một ứng dụng esbuild cần CSS Modules với cơ chế tên class cụ thể, nhưng pipeline cũ dựa trên loader riêng của webpack không còn tương thích.
Một build esbuild tạo sourcemap nhưng hệ thống báo lỗi production không giữ bản map khớp với commit được phát hành, khiến stack trace khó tra cứu.
Một dự án dùng Babel để chuyển đổi cú pháp cho browser cũ nhưng không bổ sung polyfill API mới, nên lỗi chỉ xảy ra ở thiết bị thiếu Web APIs.
Một nhóm cấu hình @babel/preset-env với targets quá rộng, làm bundle chứa nhiều phép biến đổi không cần thiết và kích thước tăng bất thường.
Một thư viện dùng Babel plugin đề xuất cú pháp chưa ổn định, nhưng cập nhật phiên bản plugin làm output thay đổi giữa developer và CI.
Một đội chuyển từ Babel sang SWC để giảm thời gian build nhưng không đối chiếu cách xử lý decorators và class fields, khiến trạng thái runtime thay đổi.
Một test runner dùng SWC để biến đổi TypeScript nhưng không thực hiện kiểm tra kiểu, làm CI xanh dù dự án vẫn có lỗi type checking.
Một chương trình dùng esbuild làm minifier rồi thay bằng Terser mà không đo benchmark hay kiểm tra source maps, khiến thời gian build tăng và stack trace sai.
Một package xây bằng SWC phát ESM nhưng không thống nhất extensions với package.json type, khiến Node hiểu một số file theo CommonJS.
Một pipeline Babel chuyển các import động thành require theo preset không phù hợp, khiến code splitting dự định trong bundler không còn diễn ra.
Một dự án cấu hình Babel transform cho test nhưng Vite dev dùng esbuild, dẫn đến một tính năng cú pháp chỉ được phép ở test hoặc dev mà production không hiểu.
Một team chuyển các config build sang TypeScript nhưng runtime CI không tải được file cấu hình vì thiếu bộ chuyển đổi trước khi bundler được khởi tạo.
Một bộ test dùng Jest trong môi trường Node nhưng code UI truy cập window tại lúc import, khiến suite thất bại dù logic không cần DOM.
Một suite Jest dùng testEnvironment jsdom cho mọi file, kể cả module filesystem, khiến test phụ thuộc DOM giả và khó phát hiện lỗi khác biệt môi trường.
Một ứng dụng Vitest chạy unit test với fake timers nhưng không hoàn nguyên đồng hồ, khiến các test sau sử dụng Date.now đã bị thay đổi.
Một nhóm dùng vi.mock cho module phụ thuộc nhưng mock được hoist khác thời điểm tạo dữ liệu trong test, làm factory đọc biến chưa khởi tạo.
Một test Vitest so khớp snapshot toàn bộ component và cập nhật snapshot hàng loạt mà không review diff, khiến lỗi hiển thị bị chấp nhận như hành vi mới.
Một dự án Jest tạo mock cho Fetch chỉ trả response thành công, khiến các nhánh retry, timeout và HTTP 500 không được kiểm thử.
Một suite test dùng spy trên một hàm nhưng không restore sau từng test, khiến các case phụ thuộc thứ tự và thất bại ngẫu nhiên.
Một module có cache singleton trong phạm vi module, nhưng Jest dùng chung module registry giữa các test và dữ liệu của test trước ảnh hưởng test sau.
Một dự án chạy Vitest trên nhiều worker nhưng các test ghi cùng một đường dẫn file tạm, khiến chạy song song làm hỏng fixture của nhau.
Một ứng dụng dùng Jest transform mã ESM với package có exports map phức tạp, khiến Jest chọn entry CJS khác với Vite production.
Một bộ test của thư viện ESM dùng Jest mà không thống nhất cấu hình transform và runtime, khiến syntax import bị báo lỗi trước khi chạy assertion.
Một hệ thống giả lập request mạng bằng MSW trong test nhưng handler không reset giữa các case, khiến request mong đợi nhận phản hồi của test trước.
Một bộ test Vitest dùng Browser Mode để kiểm tra layout thực nhưng chạy trên một loại trình duyệt, khiến lỗi tương tác xảy ra ở engine khác không được phát hiện.
Một dự án kiểm tra component có thời gian debounce nhưng dùng sleep thật thay vì fake timers, khiến CI chậm và test flakiness tăng.
Một pipeline đo coverage bằng số dòng nhưng yêu cầu kiểm tra mã lỗi không có test, khiến báo cáo đẹp không phản ánh nguy cơ sản phẩm.
Một suite có mutation làm thay đổi object fixture dùng chung giữa các test, khiến kết quả phụ thuộc vào thứ tự chạy mà không dễ phát hiện.
Một nhóm chỉ chạy unit test của package bị sửa nhưng không chạy integration test của app phụ thuộc, khiến thay đổi contract nội bộ gây lỗi sau merge.
Một project dùng cả Jest và Vitest với cấu hình alias và mock khác nhau, khiến cùng test có kết quả khác giữa hai runner.
Một bài kiểm thử import package trực tiếp từ src thay vì package được đóng gói, nên không phát hiện thiếu file dist và exports map sai.
Một bộ test chạy trên Node bản mới nhưng ứng dụng phải hỗ trợ Node LTS cũ, khiến tính năng API mới lọt qua toàn bộ pipeline.
Một test E2E được chạy với dev server Vite nhưng không chạy trên production build, nên không phát hiện đường dẫn asset và fallback route sai.
Một pipeline dùng snapshots có timestamp hoặc ID ngẫu nhiên, khiến mỗi lần chạy tạo diff mới và kiểm thử không ổn định.
Một dự án dùng Vitest kiểm tra thao tác đăng ký side effect ở module nguồn nhưng không thử artifact production, nên lỗi tree shaking loại bỏ phần đăng ký không được phát hiện.
Một CI chạy hàng nghìn test tuần tự và hết thời gian, trong khi nhóm chưa đo chi phí setup chung hoặc phân nhóm test theo phạm vi ảnh hưởng.
Một monorepo chứa app web, server và thư viện chia sẻ nhưng mỗi package cài một bản dependency khác, khiến behavior thay đổi theo ứng dụng tiêu thụ.
Một workspace package phụ thuộc vào source của package khác nhưng script build không khai báo thứ tự, khiến build sạch trên CI lỗi dù build lặp trên máy cũ thành công.
Một monorepo dùng pnpm filter để chạy build chỉ một package nhưng không dựng các package dependency mới sửa, khiến artifact được kiểm thử không khớp mã nguồn.
Một pipeline monorepo cache kết quả build theo branch name thay vì đầu vào, lockfile và toolchain, dẫn đến dùng artifact cũ sau khi đổi package nội bộ.
Một repo chia sẻ eslint.config.js giữa nhiều workspace nhưng package config không được công bố như dependency, khiến package build độc lập không tìm được cấu hình.
Một nhóm muốn tách một package nội bộ thành thư viện công khai nhưng đường import vẫn trỏ trực tiếp src của workspace, khiến npm pack thiếu entrypoint đã dùng.
Một monorepo chứa nhiều package publish riêng nhưng chỉ tăng version của package được sửa, bỏ qua dependency range của package tiêu thụ và làm publish không tương thích.
Một nhóm phát hành phiên bản npm qua CI nhưng job đồng thời trên hai nhánh cùng cố xuất bản một version, khiến một pipeline thất bại sau khi tag đã tạo.
Một pipeline publish chạy npm publish trước khi kiểm tra npm pack, khiến package công khai có thể thiếu file dist hoặc chứa tệp cấu hình riêng.
Một thư viện phát hành cả ESM và CJS nhưng exports map không hỗ trợ subpath API từng được tài liệu hóa, khiến khách hàng nâng version rồi import không được.
Một package đang được tiêu thụ từ browser lẫn Node nhưng dùng dependency truy cập fs ngay khi import, khiến browser bundle lỗi sau khi nâng bản release.
Một monorepo chạy pnpm install --frozen-lockfile trên máy có phiên bản pnpm khác bản tạo lockfile, khiến bước CI không dựng được môi trường.
Một pipeline Node matrix xây trên Windows, macOS và Linux nhưng chỉ publish artifact từ Linux không xác minh file cuối chạy đúng với nền tảng khác.
Một CI có job build và test chạy song song nhưng test lấy artifact từ cache không được nối với job build hiện tại, khiến kết quả xanh không chứng minh bản phát hành vừa tạo.
Một workflow CI khởi chạy trên pull request từ fork và có quyền truy cập token publish package, tạo nguy cơ lộ credential khi code không tin cậy được chạy.
Một dự án có job kiểm tra bảo mật dependency nhưng lấy kết quả npm audit của cây dependency khác với lockfile dùng để tạo bản phát hành.
Một nhóm cài dependency bằng cách cho phép script postinstall không kiểm soát trong CI có secret, khiến rủi ro chuỗi cung ứng tăng ngay trước bước publish.
Một package phát hành kèm source map public chứa file đường dẫn riêng tư và thông tin nội bộ chưa được rà soát, gây lộ nội dung ngoài ý muốn.
Một workflow phát hành gắn tag Git nhưng không đối chiếu tag với commit build, khiến file xuất bản khác mã nguồn mà release notes mô tả.
Một dự án muốn dùng provenance cho package npm nhưng pipeline chưa xác định rõ quyền token và môi trường build đáng tin cậy, khiến metadata nguồn gốc không đầy đủ.
Một monorepo áp versioning độc lập cho package nhưng tự động tạo release notes từ mọi commit trong repo, khiến khách hàng không biết thay đổi thuộc package nào.
Một CI lint và test trên PR nhưng không thực hiện build production với minifier và code splitting, khiến lỗi bundling chỉ xuất hiện ở bước triển khai.
Một deployment chuyển CDN sang asset mới rồi xóa ngay chunk cũ, khiến phiên trình duyệt còn mở không tải được dynamic import khi người dùng chuyển route.
Một nhóm muốn đóng gói thư viện tree-shakeable nhưng không kiểm tra ứng dụng mẫu import một symbol, dẫn đến mọi dependency vẫn bị kéo vào bundle.
Một ứng dụng có nhiều biến môi trường build cho từng khách hàng và CI ghi chúng vào artifacts công khai, khiến dữ liệu không dành cho client bị phát hành ngoài ý muốn.
Một đợt nâng cấp từ webpack sang Vite giảm thời gian khởi động dev nhưng test alias, asset URL và polyfill chưa được đối chiếu, khiến production thiếu tính năng.
Một pipeline tự cập nhật lockfile theo lịch rồi tự merge nếu unit test xanh, nhưng không chạy smoke test bundle hoặc kiểm tra tác động peer dependency.
Một package được publish với trường engines rộng hơn mức thực tế mà SWC hoặc Babel đã chuyển đổi, khiến người dùng Node cũ gặp lỗi cú pháp ngay khi import.
Một hệ thống CI dùng các runner thay đổi phiên bản Node, pnpm và hệ điều hành không kiểm soát, khiến các kết quả build cùng commit không tái lập được.
Một nhóm chuyển nhiều package trong monorepo sang exports map chặt chẽ nhưng ứng dụng cũ vẫn deep import đường dẫn nội bộ, làm các bản phát hành cập nhật bị lỗi.
Một thư viện kiểm thử hoạt động với module ESM trong Vitest nhưng bản CJS được publish lại thiếu export tương ứng, khiến sự cố chỉ được phát hiện khi khách hàng require package.
Một công cụ release chạy Prettier và ESLint --fix sau khi tạo tag, khiến package được publish không đúng nội dung commit và không thể tái hiện khi kiểm tra sự cố.
