Một dự án TypeScript vừa tạo chỉ có tsconfig.json mặc định, bạn sẽ xác định các mục tiêu biên dịch và môi trường runtime trước khi chọn compilerOptions như thế nào?
Khi ứng dụng chạy trên trình duyệt hiện đại nhưng phải hỗ trợ một số thiết bị cũ, bạn sẽ phân biệt vai trò của target và lib trong tsconfig như thế nào?
Một thư viện Node.js cấu hình lib chứa DOM dù không dùng API trình duyệt; bạn sẽ đánh giá các ambient type không phù hợp có thể che giấu lỗi ra sao?
Một file TypeScript được tsc biên dịch thành JavaScript hợp lệ nhưng runtime không hỗ trợ API mới; bạn sẽ giải thích giới hạn của target và việc cung cấp polyfill như thế nào?
Khi bật strict cho một codebase JavaScript lâu năm, bạn sẽ chia nhỏ các kiểm tra nghiêm ngặt và xác định tiêu chí hoàn thành từng giai đoạn ra sao?
Một service có nhiều tham số không ghi kiểu và noImplicitAny bắt đầu báo lỗi, bạn sẽ xác định hợp đồng kiểu đúng thay vì thêm any đại trà như thế nào?
Khi strictNullChecks được bật, bạn sẽ tổ chức narrowing cho một giá trị lấy từ DOM có thể là null để giữ luồng xử lý an toàn ra sao?
Một ứng dụng dùng thuộc tính tùy chọn để biểu diễn dữ liệu vắng mặt, bạn sẽ đánh giá tác động của exactOptionalPropertyTypes tới việc ghi undefined như thế nào?
Khi truy cập một phần tử mảng theo chỉ số từ yêu cầu người dùng, bạn sẽ ứng dụng noUncheckedIndexedAccess và xử lý khả năng undefined ra sao?
Một đoạn mã bắt exception rồi đọc thuộc tính message trực tiếp, bạn sẽ sử dụng useUnknownInCatchVariables và kiểm tra kiểu lỗi như thế nào?
Một dự án dùng forceConsistentCasingInFileNames để tránh lỗi chỉ xuất hiện trên Linux, bạn sẽ kiểm tra đường import và cách đặt tên file khác nhau giữa hệ điều hành ra sao?
Khi bật noFallthroughCasesInSwitch cho luồng xử lý trạng thái, bạn sẽ phân biệt kiểm tra luồng điều khiển với kiểm tra exhaustiveness của union như thế nào?
Một server có mã async vô tình trả về Promise không được await, bạn sẽ xác định phần nào compiler TypeScript kiểm tra và phần nào cần lint rule hoặc test ra sao?
Khi một CLI muốn có source map để điều tra lỗi runtime sau build, bạn sẽ phối hợp sourceMap và source-map support của môi trường thực thi như thế nào?
Một thư viện tách thư mục src và dist nhưng rootDir, outDir bị cấu hình không đồng nhất, bạn sẽ chẩn đoán cấu trúc file đầu ra ra sao?
Một repo có file test và script tool nằm ngoài src nhưng include và exclude trong tsconfig không như mong muốn, bạn sẽ giải thích cách compiler xác định tập source như thế nào?
Khi tsconfig dùng extends từ một cấu hình chung, bạn sẽ nhận diện thứ tự ghi đè compilerOptions và tác động của đường dẫn tương đối ở mỗi config ra sao?
Một nhóm có nhiều cấu hình tsconfig.base.json, tsconfig.build.json và tsconfig.test.json, bạn sẽ phân chia trách nhiệm để không vô tình emit file test vào package ra sao?
Khi noEmitOnError được bật và build vẫn còn file dist cũ từ lần trước, bạn sẽ tổ chức làm sạch artifact để không triển khai nhầm code ra sao?
Một dự án chỉ dùng tsc --noEmit để kiểm tra kiểu nhưng lại mong có file JavaScript trong dist, bạn sẽ tách type-check và transpile/build theo cách nào?
Một thư viện muốn hỗ trợ người dùng đi từ .d.ts tới source TypeScript trong IDE và truy vết lỗi runtime, bạn sẽ phối hợp declarationMap và sourceMap như thế nào?
Khi một cấu hình dùng skipLibCheck để giảm thời gian build, bạn sẽ đánh giá nguy cơ bỏ qua lỗi trong declaration files của dependency ra sao?
Một dự án thấy noUnusedLocals và noUnusedParameters báo cảnh báo hàng loạt sau khi đổi API, bạn sẽ chọn phạm vi áp dụng và giải quyết code cũ như thế nào?
Khi tích hợp JSX vào TypeScript, bạn sẽ lựa chọn jsx mode phù hợp với framework và công cụ bundler thay vì để compiler phát hành mã ngoài dự kiến như thế nào?
Một codebase cần kiểm tra CSS Modules bằng import có kiểu, bạn sẽ thiết kế declaration cho module CSS và phân biệt type checking với khả năng tải file thật ra sao?
Một project khai báo types trong compilerOptions rồi mất tự động nhận type của test runner, bạn sẽ phân tích cách types giới hạn ambient packages được đưa vào chương trình ra sao?
Khi code Node.js dùng global process nhưng compiler không tìm được định nghĩa, bạn sẽ xác định cần package @types/node và cấu hình module phù hợp như thế nào?
Một dự án cài @types cho thư viện đã tự cung cấp typings gây khai báo chồng lấn, bạn sẽ kiểm tra nguồn declaration và chính sách cập nhật dependency ra sao?
Khi hai thư viện định nghĩa tên global giống nhau trong ambient declarations, bạn sẽ giảm xung đột bằng cấu trúc module và giới hạn phạm vi type như thế nào?
Một monorepo dùng tsconfig paths trỏ vào src của package nội bộ nhưng JavaScript phát hành vẫn giữ alias không giải được, bạn sẽ giải thích giới hạn của paths và cấu hình runtime ra sao?
Một công cụ test và bundler dùng các alias khác với paths của tsc, bạn sẽ thiết kế kiểm tra đồng bộ phân giải import trên cả ba lớp như thế nào?
Khi một project có baseUrl và paths, bạn sẽ phân biệt lựa chọn module của TypeScript với đường dẫn nhập được runtime hoặc bundler chấp nhận như thế nào?
Một codebase dùng rootDirs để trình biên dịch coi mã sinh và mã viết tay là một cây logic, bạn sẽ xác định điều gì không được thay đổi ở file đầu ra ra sao?
Khi file entry trong ứng dụng được xác định sai do moduleDetection, bạn sẽ phân biệt script toàn cục với module và ảnh hưởng của import/export như thế nào?
Một package phải chạy trên Node.js ESM nhưng file TS sử dụng cấu hình CommonJS, bạn sẽ xác định các lựa chọn module và package.json type phối hợp ra sao?
Khi chọn moduleResolution nodenext thay cho bundler, bạn sẽ giải thích quy tắc Node.js về extension và exports khiến một số import trước đây không hợp lệ ra sao?
Một ứng dụng Vite dùng moduleResolution bundler và import không có đuôi mở rộng, bạn sẽ đánh giá khác biệt khi đem cùng output chạy trực tiếp bằng Node.js ESM như thế nào?
Khi module trong package type module dùng đuôi .mts và .cts, bạn sẽ giải thích liên hệ giữa định dạng module đầu ra và tên file được sinh ra ra sao?
Một thư viện TypeScript xuất ESM nhưng declaration của một entrypoint bị hiểu theo CommonJS, bạn sẽ kiểm tra đuôi .d.mts và .d.cts trong môi trường NodeNext như thế nào?
Khi một ứng dụng ESM import file TypeScript qua đường dẫn tương đối có hậu tố .js, bạn sẽ giải thích cách TypeScript tìm mã nguồn và giữ specifier runtime ra sao?
Một codebase muốn import trực tiếp đuôi .ts trong source, bạn sẽ đánh giá allowImportingTsExtensions cùng mô hình emit hoặc runtime hỗ trợ như thế nào?
Khi bundler tự xử lý extension và asset, bạn sẽ xác định trường hợp nào moduleResolution bundler hợp lý hơn node16 hoặc nodenext ra sao?
Một gói phân phối dual ESM/CommonJS có exports map cho import và require, bạn sẽ xác định nhánh types cần khớp từng môi trường tiêu thụ ra sao?
Khi package.json exports chặn deep import trước đây vẫn hoạt động, bạn sẽ thiết kế subpath exports và kế hoạch tương thích cho người dùng như thế nào?
Một thư viện giữ main, module, types và exports khác nhau, bạn sẽ điều tra tại sao tsc, Node.js và bundler nạp các entrypoint khác nhau ra sao?
Khi điều kiện custom trong exports quyết định phân giải một package, bạn sẽ kiểm tra customConditions trên TypeScript và cấu hình bundler tương ứng như thế nào?
Một dự án phát hành package có nhánh browser và node, bạn sẽ tránh để type declaration của môi trường server mô tả sai API đang được dùng trong browser ra sao?
Khi TypeScript hiện lỗi Cannot find module dù package đã cài, bạn sẽ dùng traceResolution để tìm điều kiện exports hoặc type root gây sai lệch như thế nào?
Một package công khai có typesVersions cho khách dùng TypeScript cũ, bạn sẽ kiểm tra tương tác với exports map và giới hạn tương thích của trình phân giải ra sao?
Khi cài package CommonJS qua cú pháp default import nhưng runtime trả về hình dạng đối tượng khác, bạn sẽ phân biệt allowSyntheticDefaultImports và esModuleInterop như thế nào?
Một ứng dụng dùng import type để chỉ lấy interface từ package khác, bạn sẽ xác định cách verbatimModuleSyntax giúp quản lý import bị xóa hay giữ sau biên dịch ra sao?
Khi bật isolatedModules cho code chạy qua Babel hoặc SWC, bạn sẽ phát hiện những cú pháp không thể được biến đổi an toàn nếu thiếu phân tích toàn chương trình như thế nào?
Một package sử dụng const enum xuyên biên giới thư viện, bạn sẽ cân nhắc isolatedModules, preserveConstEnums và nguy cơ phiên bản runtime không khớp như thế nào?
Khi TypeScript chỉ loại bỏ annotation còn Babel xử lý JSX, bạn sẽ tổ chức pipeline để không có bước nào giả định type checker đã kiểm chứng runtime ra sao?
Một module có side-effect import để đăng ký plugin, bạn sẽ đánh giá các điều kiện làm import bị loại hoặc giữ trong pipeline emit và tree shaking như thế nào?
Khi một ứng dụng dùng import động theo tên đường dẫn biến đổi ở runtime, bạn sẽ phân biệt type checking với khả năng bundler thu thập các module cần đóng gói ra sao?
Một Node.js service đang dùng require trong dự án type module, bạn sẽ chọn cách chuyển đổi file hoặc ranh giới interop mà vẫn duy trì đường nạp module ổn định như thế nào?
Khi hai bản package cùng chứa singleton state nhưng được nạp qua ESM và CommonJS, bạn sẽ kiểm tra nguy cơ dual-package hazard ở ứng dụng khách hàng ra sao?
Một thư viện sử dụng package.json imports cho alias nội bộ, bạn sẽ tổ chức specifier và điều kiện phân giải để runtime Node và TypeScript cùng chấp nhận như thế nào?
Khi source package import file JSON dưới môi trường Node ESM, bạn sẽ kiểm tra sự khác nhau giữa hỗ trợ type của TypeScript và yêu cầu runtime về JSON module ra sao?
Một repo dùng resolveJsonModule để lấy dữ liệu tĩnh nhưng file cấu hình thực tế có thể đổi lúc chạy, bạn sẽ phân biệt kiểu suy luận từ JSON và validation runtime thế nào?
Một ứng dụng muốn khai báo kiểu cho ảnh SVG được import, bạn sẽ chỉ ra ranh giới giữa ambient module declaration, bundler loader và output thực tế như thế nào?
Khi một plugin build bổ sung virtual modules không tồn tại trên ổ đĩa, bạn sẽ tạo hợp đồng typing và kiểm thử import trong cả dev và production ra sao?
Một package có thể được import từ browser và server nhưng một dependency có top-level access tới window, bạn sẽ tổ chức entrypoint và kiểm tra tương thích module ra sao?
Một ứng dụng dùng TypeScript với API Node.js nhưng bundler browser thay thế hoặc bỏ module built-in, bạn sẽ phát hiện nguy cơ type check xanh mà runtime lỗi như thế nào?
Khi có nhiều bản TypeScript compiler khác nhau giữa IDE và CI, bạn sẽ kiểm tra version thực tế và chẩn đoán kết quả type-check bất đồng ra sao?
Một monorepo vừa nâng TypeScript major và phát sinh lỗi từ package dependency, bạn sẽ xác định đây là thay đổi type lib, compiler flag hay bug trong declaration ra sao?
Khi công cụ đóng gói thư viện xử lý tree shaking khác tsc, bạn sẽ giải thích vì sao tsc không thay thế hoàn toàn bundler trong quy trình phát hành như thế nào?
Một package muốn phát hành type declarations cùng JavaScript, bạn sẽ cấu hình declaration và kiểm tra cấu trúc dist sao cho mọi public entrypoint đều có typing như thế nào?
Khi một thư viện chỉ cần tạo declaration mà không muốn emit JavaScript qua tsc, bạn sẽ dùng emitDeclarationOnly và xác định bước nào tạo runtime artifact ra sao?
Một function công khai dựa vào kiểu suy luận từ thư viện private, bạn sẽ nhận diện declaration emit không thể biểu đạt tên kiểu và thiết kế lại API công khai thế nào?
Khi một package xuất interface trong index.ts nhưng bỏ sót export từ đường dẫn entrypoint, bạn sẽ kiểm tra .d.ts được phát hành để phát hiện API biến mất ra sao?
Một thư viện dùng export * từ các module con và vô tình công khai kiểu nội bộ, bạn sẽ kiểm soát tập public exports và tương thích API khi tái cấu trúc như thế nào?
Khi xuất overload của hàm ra file declaration, bạn sẽ kiểm tra mức tương thích của các chữ ký khai báo với implementation và runtime như thế nào?
Một thư viện JavaScript thuần muốn có .d.ts cho khách TypeScript, bạn sẽ so sánh JSDoc với declaration emit từ allowJs/checkJs theo yêu cầu dự án như thế nào?
Khi declaration của thư viện tham chiếu một type từ dependency chưa khai báo trong dependencies, bạn sẽ xác định yêu cầu cài đặt của khách hàng như thế nào?
Một package dùng namespace global augmentation trong declaration và làm thay đổi môi trường type của ứng dụng tiêu thụ, bạn sẽ giới hạn tác động và kiểm thử tích hợp ra sao?
Khi tạo module augmentation cho thư viện bên ngoài, bạn sẽ xác định vị trí declaration và cách bảo đảm augmentation được nạp đúng trong các dự án sử dụng như thế nào?
Một package xuất API qua export = trong declaration nhưng JavaScript thực tế là ESM, bạn sẽ kiểm tra sự tương thích giữa kiểu và runtime loader ra sao?
Khi tạo package hỗ trợ nhiều entrypoint như core và adapters, bạn sẽ thiết kế exports map và types để mỗi subpath có declaration tương ứng như thế nào?
Một package đã publish có file .d.ts import tương đối tới thư mục src không được đóng gói, bạn sẽ kiểm tra tính hợp lệ của declaration bằng cách cài tarball npm vào dự án sạch như thế nào?
Khi declarationMap trỏ về source không được publish, bạn sẽ cân nhắc trải nghiệm IDE và giới hạn điều hướng mã của người tiêu dùng như thế nào?
Một thư viện xuất React component với props phụ thuộc generic, bạn sẽ thiết kế type declarations để inference từ JSX của khách hàng không bị mất như thế nào?
Khi build thư viện bằng esbuild chỉ sinh JavaScript mà package.json types trỏ đến dist/index.d.ts, bạn sẽ tổ chức pipeline tạo declaration độc lập ra sao?
Một team dùng công cụ rollup declaration làm một file .d.ts nhưng loại mất module augmentation, bạn sẽ thiết kế smoke test typing cho artifact đã đóng gói như thế nào?
Một package công khai enum và const enum rồi thay đổi giá trị số ở bản phát hành mới, bạn sẽ đánh giá sự lệch nhau giữa declaration và mã JavaScript khách đang chạy ra sao?
Khi package.json chỉ có types tại root mà khách import subpath, bạn sẽ điều tra tại sao editor không tìm được kiểu của module con dù runtime chạy đúng ra sao?
Một thư viện cần hỗ trợ phiên bản TypeScript cũ không hiểu cú pháp declaration mới, bạn sẽ cân nhắc mức compiler tối thiểu và tập khách hàng tương thích như thế nào?
Khi người dùng import một package rồi TypeScript báo kiểu any do thiếu declaration, bạn sẽ so sánh việc dùng @types, viết shim tạm và yêu cầu package upstream bổ sung typings ra sao?
Một đội thêm declare module cho mọi package không có type và gán any, bạn sẽ kiểm soát phạm vi shim để tránh bỏ sót lỗi tích hợp về sau như thế nào?
Một tổ chức muốn kiểm tra backward compatibility của public .d.ts giữa hai phiên bản, bạn sẽ thiết kế ứng dụng mẫu và test type-level để phát hiện breaking changes ra sao?
Khi library có API thực thi đúng nhưng declaration sai kiểu Promise hoặc tuple, bạn sẽ tổ chức test cả runtime lẫn compile-time để phát hiện sự khác biệt như thế nào?
Một package được cài qua workspace symlink nhưng declaration publish lại import bằng đường dẫn private của monorepo, bạn sẽ kiểm chứng bằng npm pack và clean install ra sao?
Khi một ứng dụng Node.js dùng module resolution nodenext, bạn sẽ thiết kế phép thử tiêu thụ thư viện trong cả project ESM và CommonJS để kiểm tra d.ts ra sao?
Một monorepo có package ui phụ thuộc package domain và cả hai bật composite, bạn sẽ cấu hình references để tsc --build dựng đúng thứ tự thế nào?
Khi TypeScript báo project references yêu cầu composite và declaration, bạn sẽ xác định file tsconfig của package thư viện cần cung cấp những tùy chọn nào?
Một repository gọi tsc -p ở package ứng dụng rồi kỳ vọng tự build toàn bộ dependencies, bạn sẽ phân biệt cơ chế tsc -p với tsc --build như thế nào?
Khi thay đổi một interface công khai của package nền tảng, bạn sẽ tổ chức kiểm tra type cho các project tham chiếu phụ thuộc để phát hiện breaking change trước khi merge như thế nào?
Một monorepo có vòng phụ thuộc giữa hai package TypeScript, bạn sẽ phát hiện vòng tham chiếu và đề xuất ranh giới API để tháo vòng như thế nào?
Khi package chỉ xuất code type-level và package tiêu thụ build ra import runtime không tồn tại, bạn sẽ tổ chức import type và hợp đồng build giữa các package ra sao?
Một repository có tsconfig references nhưng script CI chạy các package song song không tôn trọng quan hệ phụ thuộc, bạn sẽ bố trí build DAG để tránh artifact cũ như thế nào?
Khi dùng incremental build và tsBuildInfoFile, bạn sẽ kiểm soát đường dẫn cache và tính hợp lệ của cache giữa Node, TypeScript version và compilerOptions ra sao?
Một team lưu .tsbuildinfo từ branch khác để tăng tốc CI, bạn sẽ xác định chiến lược cache key và tình huống phải clean build như thế nào?
Khi app có project references nhưng tsconfig paths vẫn trỏ import vào src nội bộ của thư viện thay vì public package entrypoint, bạn sẽ rà tính nhất quán của build và type declarations như thế nào?
Một monorepo dùng pnpm workspaces nhưng tsc paths trỏ đến package ở root ngẫu nhiên, bạn sẽ thiết kế cơ chế phân giải theo package exports để tiêu thụ như khách hàng thật như thế nào?
Khi một thư viện trong workspace đã build nhưng app vẫn đọc .d.ts cũ, bạn sẽ chẩn đoán thứ tự task, stale outputs và tsc --build --verbose như thế nào?
Một package có rootDir tại src nhưng source generated nằm ngoài src, bạn sẽ thiết kế vị trí codegen hoặc cấu hình biên dịch để không phá layout dist ra sao?
Khi một package TypeScript có test đặt cạnh source, bạn sẽ tách tsconfig test và build để giữ phát hành không chứa bài test như thế nào?
Một monorepo chứa nhiều phiên bản @types/react và TypeScript, bạn sẽ điều tra lỗi incompatibility JSX hoặc hai bản identity của cùng kiểu như thế nào?
Một gói nội bộ khai báo dependency theo workspace nhưng khi publish nhận version hoặc exports không đúng, bạn sẽ kiểm tra quy trình chuyển metadata trước khi phát hành ra sao?
Khi chạy tsc --build --clean để làm mới artifact, bạn sẽ xác định phạm vi được phép xóa và bảo vệ các tệp sinh bởi công cụ khác trong dist như thế nào?
Một dự án chuyển từ node_modules truyền thống sang pnpm strict linking, bạn sẽ kiểm tra package nào đang import dependency chưa khai báo trực tiếp như thế nào?
Khi cùng một tên kiểu của package domain xuất hiện từ hai bản dependency trong workspace, bạn sẽ kiểm tra tính tương thích structural và các class mang private member ra sao?
Một nhóm muốn chia tsconfig base giữa browser, Node.js và worker, bạn sẽ xác định tùy chọn chung và từng lib môi trường để tránh lộ ambient globals sai chỗ ra sao?
Khi cấu hình TypeScript của server cùng kế thừa jsx mode dành cho client, bạn sẽ thiết kế ranh giới config để kiểm tra đúng môi trường ra sao?
Một repo có package CommonJS và ESM đồng thời, bạn sẽ xác định module/moduleResolution tương ứng cho mỗi package và smoke test runtime thế nào?
Khi thực hiện publish từ một package con của monorepo, bạn sẽ kiểm tra rằng tất cả type declaration chỉ tham chiếu tới các dependency có thể cài độc lập ra sao?
Một công cụ codegen sinh TypeScript từ OpenAPI trong package riêng, bạn sẽ quản lý version của schema và thứ tự build để client luôn dùng hợp đồng mới như thế nào?
Một nhóm muốn giảm thời gian tsc trong monorepo bằng project references, bạn sẽ đánh giá lợi ích incremental và chi phí duy trì declaration boundary ra sao?
Khi IDE mở một monorepo rất lớn và máy sử dụng nhiều RAM, bạn sẽ kiểm tra tsserver, số lượng project và giới hạn tập file trong tsconfig ra sao?
Một đội chuyển dự án JavaScript sang TypeScript nhưng muốn biên dịch tăng dần, bạn sẽ kết hợp allowJs và checkJs để chuyển đổi theo module như thế nào?
Một file .js có chú thích JSDoc @typedef và @param nhưng editor vẫn suy luận any, bạn sẽ kiểm tra cách nạp JSDoc và config kiểm tra JS ra sao?
Khi dùng // @ts-check trên một file JavaScript trong dự án chưa bật checkJs toàn cục, bạn sẽ xác định phạm vi kiểm tra và vấn đề cần chuyển đổi ra sao?
Một nhóm đưa // @ts-nocheck vào nhiều tệp để vượt qua CI, bạn sẽ định nghĩa chính sách loại bỏ các ngoại lệ này và đo nợ kiểu theo thời gian như thế nào?
Một module JavaScript dùng CommonJS module.exports nhưng dự án chuyển dần sang ESM và TypeScript, bạn sẽ xây ranh giới interop không phá code đang chạy như thế nào?
Khi chuyển file .jsx sang .tsx trong ứng dụng React, bạn sẽ xử lý JSX.IntrinsicElements, props và event handler type mà không dùng any tràn lan như thế nào?
Một ứng dụng được viết bằng JavaScript dựa vào biến global từ script tag, bạn sẽ định nghĩa declaration toàn cục và kiểm tra thứ tự nạp script runtime ra sao?
Một đoạn JavaScript lấy dữ liệu API rồi gán thẳng vào object typed, bạn sẽ chọn điểm đưa unknown, runtime validator và chuẩn hóa dữ liệu như thế nào?
Khi thêm strictNullChecks vào codebase đang dùng non-null assertion quá nhiều, bạn sẽ thiết lập nguyên tắc chuyển đổi để không che mất lỗi null thật ra sao?
Một ứng dụng di chuyển dần từ callback sang Promise, bạn sẽ thiết kế chữ ký TypeScript sao cho cả API cũ và mới được kiểm thử và deprecate có kiểm soát ra sao?
Khi thư viện JavaScript bên thứ ba thiếu typings, bạn sẽ lựa chọn @types, declaration tạm và wrapper có runtime test tùy theo mức độ sử dụng như thế nào?
Một module có biến được gán nhiều kiểu khác nhau trong JS, bạn sẽ dùng discriminated union và narrowing để mô hình hóa state trước khi chuyển sang .ts ra sao?
Một team dùng Babel chuyển cú pháp TypeScript mà không chạy tsc, bạn sẽ giải thích vì sao lỗi type vẫn lọt vào production và bổ sung bước kiểm tra ra sao?
Khi SWC hoặc esbuild chỉ transpile từng file, bạn sẽ thiết kế tsconfig để tránh dùng những cấu trúc cần semantic analysis khi emit như thế nào?
Một codebase dùng decorator thuộc nhiều thế hệ cú pháp, bạn sẽ xác định version compiler, emit strategy và runtime framework trước khi nâng TypeScript ra sao?
Khi tsc kiểm tra kiểu thành công nhưng module được bundle không chạy trên browser cũ, bạn sẽ phân biệt syntax transform, runtime polyfill và compatibility testing thế nào?
Một nhóm chuyển từ ts-jest sang Vitest và esbuild, bạn sẽ kiểm tra sự thay đổi module mocking, transform và bước type-check độc lập như thế nào?
Khi phát hiện một kiểu bị suy ra thành any sau chuyển đổi, bạn sẽ truy ngược nguồn xuất hiện any qua dependency, declaration và JSDoc ra sao?
Một dự án vẫn chạy JavaScript runtime trong khi TypeScript chỉ được dùng để type-check qua JSDoc, bạn sẽ cân nhắc lợi ích và giới hạn trước khi chuyển sang .ts như thế nào?
Khi chuẩn hóa dần mã JS, bạn sẽ chọn tiêu chí module nào ưu tiên chuyển đổi dựa trên độ phụ thuộc, số lỗi runtime và khả năng kiểm thử như thế nào?
Một API Fetch được gán interface cho kết quả response.json nhưng server có thể trả dữ liệu bất kỳ, bạn sẽ giải thích vì sao annotation không chứng minh dữ liệu runtime an toàn ra sao?
Khi ứng dụng nhận dữ liệu JSON từ mạng dưới kiểu unknown, bạn sẽ tổ chức parse, validation và ánh xạ thành domain object typed như thế nào?
Một thư viện dùng Zod hoặc Valibot để xác thực payload, bạn sẽ phân biệt kiểu TypeScript được suy ra với hành vi parse và transform ở runtime như thế nào?
Khi ứng dụng dùng Ajv để kiểm tra JSON Schema nhưng TypeScript interface thay đổi độc lập, bạn sẽ quản lý hai nguồn sự thật của hợp đồng dữ liệu như thế nào?
Một client API được sinh từ OpenAPI nhưng backend phát hành trường mới và bỏ một trường cũ, bạn sẽ thiết kế kiểm tra schema drift giữa CI backend và frontend như thế nào?
Một handler nhận sự kiện webhook từ đối tác, bạn sẽ phân biệt xác thực chữ ký nguồn gửi với validation cấu trúc payload và narrowing type như thế nào?
Khi đọc localStorage rồi parse JSON theo kiểu của cấu hình người dùng, bạn sẽ xử lý dữ liệu từ phiên bản cũ hoặc bị sửa thủ công như thế nào?
Một ứng dụng khôi phục state từ IndexedDB có version migration, bạn sẽ thiết kế bộ kiểm tra runtime trước khi gán state vào model TypeScript như thế nào?
Một service dùng enum TypeScript để mô tả trạng thái do API gửi về nhưng API trả giá trị chưa biết, bạn sẽ thiết kế nhánh fallback mà không bỏ dữ liệu sai như thế nào?
Khi server trả ngày dưới chuỗi ISO nhưng interface client ghi Date, bạn sẽ xử lý parse và kiểm tra timezone tại boundary như thế nào?
Một chương trình nhận message từ Web Worker theo một discriminated union, bạn sẽ xác thực dữ liệu và bảo đảm xử lý hết các biến thể message như thế nào?
Khi ứng dụng dùng postMessage giữa các origin, bạn sẽ kiểm tra origin và định dạng payload thay vì tin type assertion trong client ra sao?
Một thư viện TypeScript cung cấp wrapper cho process.env, bạn sẽ xác định các biến bắt buộc, parse number/boolean và xử lý thiếu config khi khởi động thế nào?
Khi dữ liệu URLSearchParams được dùng trực tiếp làm số trang, bạn sẽ thiết kế kiểm tra số nguyên, giới hạn và giá trị mặc định theo hợp đồng kiểu như thế nào?
Một ứng dụng upload tệp rồi nhận metadata từ dịch vụ ngoài, bạn sẽ kiểm soát kiểu MIME, giới hạn dung lượng và trường thiếu ở runtime như thế nào?
Một hệ thống gửi lệnh qua WebSocket và có nhiều loại thông điệp, bạn sẽ thiết kế versioning, validation và xử lý message không hỗ trợ ra sao?
Khi dùng tRPC hoặc typed RPC giữa hai dự án, bạn sẽ xác định trường hợp nào vẫn cần runtime validation và kiểm tra quyền truy cập như thế nào?
Một package tạo API client từ schema rồi dùng kiểu sinh tự động trên mọi module, bạn sẽ phân chia DTO và domain model để tránh schema ngoài lan khắp codebase ra sao?
Một hàm nhận JSON từ plugin chưa tin cậy và dùng as Config để ép kiểu, bạn sẽ thiết kế type guard và thông báo lỗi có ngữ cảnh như thế nào?
Khi một API trả danh sách record mà trong đó có phần tử lỗi định dạng, bạn sẽ lựa chọn fail-fast hay thu thập lỗi từng phần và phản ánh trong kiểu kết quả ra sao?
Một nhóm cần bảo vệ nội dung form khỏi dữ liệu từ trình duyệt bị sửa, bạn sẽ xác định trách nhiệm validation của TypeScript frontend và server như thế nào?
Một hệ thống tích hợp với nhiều phiên bản API ngoài, bạn sẽ thiết kế bộ giải mã phiên bản và kiểm thử hợp đồng tương thích ngược thế nào?
Khi log kết quả validation thất bại chứa dữ liệu cá nhân, bạn sẽ thiết kế thông báo lỗi typed mà không để lộ payload nhạy cảm như thế nào?
Một thư viện tạo parser từ schema để có cả static type và runtime check, bạn sẽ kiểm tra trường hợp default, coercion và transform làm input/output types khác nhau ra sao?
Một team viết test kiểu chỉ bằng expect ở runtime, bạn sẽ thiết kế compile-time type assertions để kiểm tra chữ ký hàm công khai như thế nào?
Khi dùng @ts-expect-error để xác nhận một lời gọi API phải thất bại khi type-check, bạn sẽ giải thích lợi ích nếu lời gọi sau này không còn tạo lỗi như thế nào?
Một bộ test type-level có nhiều conditional type phức tạp, bạn sẽ tổ chức Assert và Equal để phát hiện thay đổi union hoặc generic inference ra sao?
Một dự án dùng tsd hoặc expect-type cho type tests của package, bạn sẽ phân biệt kiểm thử declaration phát hành với kiểm thử source trong repository như thế nào?
Khi một API overload thay đổi làm type tests chạy xanh nhưng runtime tests lỗi, bạn sẽ xác định cách kết hợp hai lớp kiểm tra để không bỏ sót contract ra sao?
Một dự án dùng Jest với ts-jest nhưng production dùng ESM, bạn sẽ tổ chức môi trường module của test để tránh chỉ kiểm thử bản CommonJS như thế nào?
Khi Vitest chạy mã TypeScript đã transpile nhưng không type-check, bạn sẽ tích hợp tsc --noEmit vào pipeline mà không trùng trách nhiệm build như thế nào?
Một ứng dụng có module alias dùng trong tsconfig, Vite và Jest, bạn sẽ xác định nguyên nhân test không resolve được import dù tsc thành công như thế nào?
Khi test cần mock một package có exports map khác nhau giữa Node và browser, bạn sẽ thiết kế test environments để kiểm tra đúng entrypoint như thế nào?
Một library phát hành .d.ts cùng JavaScript nhưng test chỉ import src, bạn sẽ xây clean-install smoke test từ npm pack để bắt lỗi metadata và entrypoint ra sao?
Một hệ thống dùng snapshots cho object typed nhưng đổi type không làm snapshot thay đổi, bạn sẽ phân biệt runtime snapshot với compile-time type contract như thế nào?
Khi test API dùng dữ liệu hợp lệ được định nghĩa bằng TypeScript mà không có ca dữ liệu sai, bạn sẽ thiết kế fuzz/property tests cho validator ở runtime ra sao?
Một CI cần hỗ trợ TypeScript ở nhiều version cho thư viện công khai, bạn sẽ chọn ma trận compiler và kiểm thử declaration backward compatibility như thế nào?
Khi package cần chạy trên nhiều Node LTS, bạn sẽ kiểm tra cú pháp JavaScript emit và API runtime thay vì chỉ dựa vào kết quả tsc như thế nào?
Một repository chỉ chạy type check khi build release chứ không chạy trên pull request, bạn sẽ tổ chức gate CI để phát hiện lỗi trước merge ra sao?
Khi CI lưu cache node_modules và .tsbuildinfo, bạn sẽ xác định khóa cache theo lockfile, TypeScript version, tsconfig và nền tảng như thế nào?
Một ứng dụng đạt type-check nhưng sai thứ tự build các package nội bộ, bạn sẽ kết hợp workflow DAG và test thực tế từ dist để xác nhận bản phát hành như thế nào?
Khi chạy tsc --extendedDiagnostics phát hiện số type instantiations tăng mạnh sau refactor, bạn sẽ cô lập generic gây tốn thời gian như thế nào?
Một type recursion lớn làm IDE chậm nhưng tsc vẫn hoàn thành, bạn sẽ sử dụng trace hoặc profile của TypeScript để tìm nút thắt như thế nào?
Khi project references chia nhỏ chương trình nhưng editor vẫn mở nhiều project cùng lúc, bạn sẽ đánh giá ranh giới package và cấu hình tsserver cho trải nghiệm phát triển ra sao?
Một thư viện đổi declaration khiến editor báo lỗi chỉ trên máy lập trình viên, bạn sẽ kiểm tra cache language server, bản TypeScript IDE chọn và dependency tree ra sao?
Khi build báo duplicate identifier từ hai @types packages, bạn sẽ truy ra phiên bản type lib và giới hạn scope của ambient type như thế nào?
Một ứng dụng được build bằng SWC và chạy type checking ở bước khác, bạn sẽ bảo đảm lỗi kiểm tra kiểu không bị bỏ qua nếu bước transpile thành công như thế nào?
Khi bản build sản phẩm sử dụng source map nhưng không upload đúng artifact theo commit, bạn sẽ thiết kế versioning và debug stack trace cho lỗi trong thực tế ra sao?
Một package làm release bằng workflow tự động nhưng chỉ kiểm tra tsc --noEmit trên source, bạn sẽ bổ sung kiểm thử đóng gói, declaration và import thực tế thế nào?
Khi một bộ kiểm thử runtime sử dụng mock API có kiểu TypeScript nhưng schema backend đổi độc lập, bạn sẽ tổ chức contract test từ schema hoặc API staging ra sao?
Một ứng dụng cần nâng TypeScript compiler và moduleResolution trong cùng lần phát hành, bạn sẽ thiết kế ma trận thử nghiệm để tách lỗi phân giải và lỗi kiểu mới ra sao?
Một thư viện có nhiều package tiêu thụ dùng tsconfig không đồng nhất, bạn sẽ công bố mức hỗ trợ module và declaration để tránh lỗi chỉ xuất hiện ở khách hàng ra sao?
