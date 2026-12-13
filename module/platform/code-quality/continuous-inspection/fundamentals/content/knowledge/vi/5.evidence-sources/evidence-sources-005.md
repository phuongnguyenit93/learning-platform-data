# Kết quả phân tích mẫu lỗi và quan hệ phụ thuộc

Continuous inspection tạo ra nhiều loại bằng chứng: cảnh báo từ phân tích mã tĩnh, kết quả kiểm thử, chỉ số chất lượng, báo cáo bảo mật và thông tin về các thư viện mà ứng dụng sử dụng. Đọc từng cảnh báo riêng lẻ thường chưa đủ để quyết định mức độ rủi ro. Nhóm cần hiểu mẫu lỗi mà công cụ phát hiện, đường đi dữ liệu hoặc điều kiện khiến lỗi có thể xảy ra, và quan hệ phụ thuộc giữa mã của dự án với các thành phần bên ngoài.

Khi kết hợp các nguồn bằng chứng, nhóm có thể trả lời những câu hỏi quan trọng: lỗi nằm ở đâu, có thể xảy ra trong điều kiện nào, thành phần nào bị ảnh hưởng, thư viện nào liên quan, mức độ phơi nhiễm ra sao và thay đổi nào sẽ xử lý được nguyên nhân. Đây là cơ sở để phân loại cảnh báo, ưu tiên sửa lỗi, đánh giá tác động của cập nhật dependency và quyết định liệu một pull request có đáp ứng quality gate hay không.

## 1. Bằng chứng trong continuous inspection là gì?

Bằng chứng là dữ liệu có thể kiểm tra lại, giúp giải thích một kết luận về chất lượng hoặc rủi ro của phần mềm. Một finding từ scanner là tín hiệu ban đầu; để đưa ra quyết định, người phát triển cần xem thêm ngữ cảnh, đường đi dữ liệu, phiên bản thành phần, kết quả kiểm thử và phạm vi ảnh hưởng.

Các nguồn bằng chứng thường gặp:

| Nguồn | Dữ liệu cung cấp | Câu hỏi có thể trả lời |
| --- | --- | --- |
| Phân tích mã tĩnh | Rule ID, vị trí issue, loại vấn đề, severity, code flow hoặc vị trí nguồn và đích dữ liệu. | Mẫu mã nào có thể gây lỗi? Đường đi nào dẫn tới rủi ro? |
| Unit và integration test | Ca kiểm thử, assertion, log, kết quả chạy và dữ liệu đầu vào. | Hành vi có tái hiện được không? Trường hợp nào chưa được kiểm thử? |
| Dynamic hoặc runtime analysis | Stack trace, log, trace, metric runtime và hành vi khi chạy. | Vấn đề có xuất hiện trong môi trường thực tế không? |
| Dependency analysis | Danh sách package, phiên bản, quan hệ trực tiếp/gián tiếp, lỗ hổng đã biết và giấy phép. | Thành phần nào đưa rủi ro vào ứng dụng? Đường phụ thuộc đi qua đâu? |
| Build và lockfile | Phiên bản dependency thực tế được phân giải, nguồn package và cấu hình build. | Ứng dụng đang dùng phiên bản nào trong lần build này? |
| SBOM | Danh mục thành phần phần mềm và thông tin định danh của chúng. | Những thành phần nào hiện diện trong artifact hoặc sản phẩm? |
| Git và pull request | Commit, diff, tác giả, nhánh đích và lịch sử thay đổi. | Vấn đề xuất hiện từ thay đổi nào? Có thuộc mã mới không? |
| Quy tắc và hồ sơ phân tích | Phiên bản scanner, rule, quality profile và baseline. | Kết luận được tạo bằng chính sách và dữ liệu nào? |

Không phải mọi dự án đều có đủ các nguồn trên. Hãy ghi rõ nguồn nào thực sự có sẵn và giới hạn của nó. Ví dụ, phân tích mã tĩnh có thể phát hiện một đường dữ liệu đáng ngờ nhưng không chứng minh đường đó có thể được khai thác trong mọi cấu hình triển khai. Ngược lại, một ca kiểm thử thành công cũng không chứng minh các đường đi khác an toàn.

## 2. Đọc kết quả phân tích mẫu lỗi

Phân tích mã tĩnh so sánh cấu trúc và luồng xử lý trong mã với các rule đã cấu hình. Mỗi rule mô tả một mẫu cần phát hiện, chẳng hạn sử dụng giá trị có thể null mà không kiểm tra, bỏ qua việc giải phóng tài nguyên, xử lý ngoại lệ không đầy đủ hoặc đưa dữ liệu không tin cậy vào một thao tác nhạy cảm.

Một finding thường có các trường thông tin sau:

| Trường | Ý nghĩa | Cách sử dụng khi xem xét |
| --- | --- | --- |
| Rule ID và tên rule | Định danh mẫu lỗi hoặc chính sách bị vi phạm. | Đọc mô tả rule, điều kiện kích hoạt và ví dụ đúng/sai. |
| Loại issue | Bug, vulnerability, code smell hoặc loại riêng của công cụ. | Hiểu đây là lỗi hành vi, rủi ro bảo mật hay vấn đề bảo trì. |
| Severity | Mức độ nghiêm trọng theo thang của công cụ. | Dùng để sàng lọc ban đầu, sau đó đánh giá tác động thực tế. |
| Vị trí | Tệp, dòng hoặc đoạn mã liên quan. | Mở đúng revision và xem ngữ cảnh trước/sau đoạn mã. |
| Message | Giải thích ngắn về dấu hiệu được phát hiện. | Xác định hành vi mà rule đang cảnh báo. |
| Code flow | Chuỗi lời gọi hoặc đường dữ liệu từ nguồn tới điểm sử dụng. | Kiểm tra điều kiện đầu vào, bước biến đổi, kiểm tra và điểm đích. |
| Confidence hoặc certainty | Mức tin cậy nếu công cụ có cung cấp. | Biết kết quả cần xác minh thêm đến mức nào. |
| Trạng thái xử lý | Open, confirmed, resolved, false positive hoặc trạng thái tương đương. | Theo dõi quyết định và lịch sử xử lý. |
| Revision và thời điểm | Commit, branch, analysis ID và thời điểm quét. | Đảm bảo finding thuộc đúng mã và dữ liệu còn mới. |

Tên trường và thang severity khác nhau giữa các công cụ. Không nên coi nhãn của một scanner là tiêu chuẩn chung cho mọi sản phẩm. Hãy dùng định nghĩa chính thức của công cụ và quy ước phân loại của nhóm.

### 2.1. Mẫu lỗi thường được phát hiện

Một số nhóm mẫu lỗi có thể xuất hiện trong phân tích mã:

- **Null hoặc giá trị không hợp lệ:** mã sử dụng đối tượng có thể chưa được khởi tạo, dữ liệu đầu vào thiếu trường hoặc giá trị nằm ngoài miền dự kiến.
- **Xử lý ngoại lệ không đầy đủ:** lỗi bị nuốt, ngoại lệ bị chuyển đổi sai hoặc trạng thái không nhất quán sau khi một bước thất bại.
- **Quản lý tài nguyên:** file, socket, connection hoặc lock không được đóng/giải phóng đúng cách.
- **Luồng dữ liệu không an toàn:** dữ liệu không tin cậy đi tới truy vấn, lệnh hoặc API nhạy cảm mà thiếu kiểm tra hoặc xử lý phù hợp.
- **Kiểm soát truy cập:** thao tác nhạy cảm thiếu xác thực quyền hoặc dựa vào dữ liệu nhận diện do client tự cung cấp.
- **Đồng thời và trạng thái chia sẻ:** nhiều luồng hoặc tác vụ có thể cập nhật cùng trạng thái mà không có cơ chế đồng bộ phù hợp.
- **Logic điều kiện:** nhánh điều kiện sai thứ tự, thiếu trường hợp biên hoặc điều kiện luôn đúng/sai.
- **Maintainability:** hàm quá phức tạp, logic lặp lại hoặc trách nhiệm của thành phần không rõ ràng.

Danh sách này giúp định hướng đọc kết quả. Một mẫu chỉ trở thành lỗi thực tế khi có đủ điều kiện kích hoạt và gây ra hậu quả có ý nghĩa. Chẳng hạn, một đường đi dữ liệu có thể bị scanner cảnh báo, nhưng nếu dữ liệu đã được xác thực và mã hóa an toàn ở một lớp trước đó, cần kiểm tra bằng chứng của bước bảo vệ này trước khi kết luận.

### 2.2. Phân tích đường đi dữ liệu

Với một finding liên quan đến dữ liệu không tin cậy, hãy xác định:

1. **Source:** dữ liệu bắt đầu từ đâu, ví dụ request, message, file, biến môi trường hoặc dữ liệu từ hệ thống bên ngoài.
2. **Propagation:** dữ liệu được truyền qua những hàm, biến, lớp hoặc dịch vụ nào.
3. **Validation và sanitization:** có bước kiểm tra, chuẩn hóa hoặc chuyển đổi nào không; bước đó có phù hợp với ngữ cảnh sử dụng không.
4. **Sink:** dữ liệu đi tới thao tác nhạy cảm nào, chẳng hạn truy vấn cơ sở dữ liệu, lệnh hệ thống, truy cập file hoặc phản hồi trình duyệt.
5. **Reachability:** người dùng hoặc hệ thống bên ngoài có thể kích hoạt đường đi đó trong cấu hình thực tế không.
6. **Impact:** nếu điều kiện xảy ra, hậu quả là gì và phạm vi dữ liệu/thành phần bị ảnh hưởng ra sao.

Ví dụ minh họa một truy vấn cơ sở dữ liệu:

~~~text
HTTP request
    |
    v
query parameter (source)
    |
    v
service method
    |
    v
query construction
    |
    v
database execution (sink)
~~~

Nếu query parameter được nối trực tiếp vào chuỗi truy vấn, scanner có thể phát hiện một đường dữ liệu đáng ngờ. Người review cần xác minh dữ liệu có được đưa vào câu lệnh bằng tham số hay không, lớp truy cập dữ liệu có áp dụng cơ chế an toàn không và có đường gọi nào bỏ qua lớp đó không. Chỉ nhìn dòng được đánh dấu có thể bỏ lỡ bước kiểm soát nằm ở một hàm khác.

Đối với lỗi logic, thay vì source/sink, có thể cần xem điều kiện tiền đề, trạng thái trước thao tác, nhánh xử lý và hậu điều kiện. Đối với lỗi quản lý tài nguyên, hãy xem toàn bộ vòng đời mở, sử dụng, đóng và các nhánh thoát sớm.

### 2.3. Phân biệt issue, pattern và nguyên nhân gốc

Một pattern có thể tạo ra nhiều issue ở các vị trí khác nhau. Ví dụ, nhiều hàm cùng xây dựng truy vấn theo cách không an toàn có thể xuất phát từ một helper dùng chung. Nếu chỉ sửa từng vị trí mà bỏ qua helper, vấn đề có thể tiếp tục xuất hiện.

Ngược lại, nhiều finding có thể là biểu hiện khác nhau của một nguyên nhân gốc, như một cấu hình phân quyền sai khiến nhiều endpoint bị ảnh hưởng. Nhóm nên nhóm finding theo rule, thành phần, luồng dữ liệu và nguyên nhân chung để tìm cách sửa có phạm vi phù hợp.

Không nên đóng nhiều issue chỉ vì chúng cùng một rule. Cần xác minh mỗi đường đi có thực sự được sửa hoặc đã được bảo vệ bởi cùng một thay đổi. Khi một issue đại diện cho nhiều vị trí hoặc nhiều đường gọi, ghi rõ phạm vi đã kiểm tra.

## 3. Hiểu quan hệ phụ thuộc của phần mềm

Ứng dụng thường sử dụng thư viện và package bên ngoài để xử lý HTTP, mã hóa, dữ liệu, logging, giao tiếp dịch vụ hoặc các tác vụ nền. Quan hệ giữa ứng dụng và những package này tạo thành một đồ thị phụ thuộc.

**Dependency trực tiếp** là package được khai báo trực tiếp trong manifest hoặc cấu hình dependency của dự án. **Dependency gián tiếp (transitive dependency)** là package được kéo vào bởi một dependency khác. Một package có thể xuất hiện qua nhiều đường phụ thuộc và nhiều thành phần có thể cùng yêu cầu các phiên bản khác nhau.

Ví dụ:

~~~text
Ứng dụng
  ├── framework-web (trực tiếp)
  │     ├── http-core (gián tiếp)
  │     └── json-parser (gián tiếp)
  └── reporting-sdk (trực tiếp)
        └── json-parser (gián tiếp)
~~~

Trong ví dụ, ứng dụng khai báo framework-web và reporting-sdk. Hai package này cùng phụ thuộc json-parser. Vì vậy, một lỗ hổng trong json-parser có thể ảnh hưởng đến ứng dụng dù nhóm không khai báo package đó trực tiếp.

### 3.1. Các loại quan hệ phụ thuộc

| Loại quan hệ | Ý nghĩa | Điều cần xác minh |
| --- | --- | --- |
| Direct dependency | Package được dự án khai báo trực tiếp. | Manifest, version constraint, scope và mục đích sử dụng. |
| Transitive dependency | Package được kéo vào qua package khác. | Đường phụ thuộc đầy đủ và thành phần nào yêu cầu nó. |
| Runtime dependency | Thành phần cần thiết khi ứng dụng chạy. | Có được đóng gói hoặc triển khai trong artifact không. |
| Build/development dependency | Thành phần dùng để biên dịch, test, lint hoặc đóng gói. | Có được đưa vào môi trường runtime không; công cụ build có được bảo vệ không. |
| Optional dependency | Chỉ được nạp trong một tính năng hoặc cấu hình nhất định. | Tính năng nào bật nó và môi trường nào sử dụng. |
| Platform dependency | Package hoặc thành phần phụ thuộc hệ điều hành, kiến trúc hay runtime cụ thể. | Phiên bản nền tảng và cấu hình triển khai thực tế. |

Tên scope khác nhau giữa các package manager. Một dependency được đánh dấu development ở manifest không tự động bảo đảm nó không xuất hiện trong artifact. Hãy kiểm tra dependency graph đã phân giải và nội dung artifact được phát hành.

### 3.2. Manifest, lockfile và dependency graph

Manifest mô tả dependency mà dự án muốn sử dụng, thường kèm version range hoặc constraint. Lockfile ghi lại phiên bản cụ thể và thông tin phân giải mà package manager đã chọn. Dependency graph được tạo từ các quan hệ này, thường bao gồm cả dependency gián tiếp.

Ba nguồn này trả lời các câu hỏi khác nhau:

- Manifest cho biết nhóm khai báo điều gì và cho phép những phiên bản nào.
- Lockfile cho biết lần cài đặt/build đã khóa phiên bản cụ thể nào.
- Dependency graph cho biết package nào phụ thuộc package nào và qua đường nào.

Khi điều tra lỗ hổng, cần dùng dữ liệu của build thực tế. Một version range trong manifest có thể cho phép nhiều phiên bản; chỉ lockfile hoặc kết quả phân giải tương ứng mới xác định phiên bản đã được chọn trong lần build đó. Nếu lockfile không được cập nhật hoặc không được dùng trong CI, kết quả trên máy lập trình viên và runner có thể khác nhau.

### 3.3. Định danh package và phiên bản

Tên package đơn thuần có thể không đủ để xác định thành phần. Hệ sinh thái khác nhau có thể có package trùng tên, namespace khác nhau hoặc cách đánh số phiên bản khác nhau. Khi có thể, báo cáo nên ghi hệ sinh thái, namespace, tên, phiên bản, nguồn phân phối và định danh chuẩn như Package URL (PURL).

Đối với mỗi dependency quan trọng, nên lưu:

- Hệ sinh thái và package name.
- Phiên bản khai báo và phiên bản đã phân giải.
- Nguồn registry hoặc repository.
- Scope và đường phụ thuộc.
- License và thông tin nhà cung cấp nếu có.
- Hash hoặc định danh artifact khi quy trình yêu cầu.
- Trạng thái cập nhật và thông tin lỗ hổng đã biết.

## 4. Đọc kết quả phân tích dependency

Dependency scanner đối chiếu danh sách package và phiên bản với dữ liệu về lỗ hổng, license, phiên bản lỗi thời hoặc chính sách nội bộ. Kết quả có thể chứa:

| Trường bằng chứng | Ý nghĩa |
| --- | --- |
| Package identity | Hệ sinh thái, namespace, tên và định danh package. |
| Resolved version | Phiên bản thực tế trong dependency graph hoặc artifact. |
| Dependency path | Chuỗi package dẫn từ ứng dụng tới package bị cảnh báo. |
| Vulnerability ID | Định danh lỗ hổng trong nguồn dữ liệu được scanner sử dụng. |
| Affected/fixed versions | Dải phiên bản bị ảnh hưởng và phiên bản được ghi nhận đã sửa. |
| Severity hoặc risk score | Mức độ theo nguồn dữ liệu hoặc chính sách của scanner. |
| Published/updated date | Thời điểm thông tin lỗ hổng được công bố hoặc cập nhật. |
| Reachability/usage evidence | Bằng chứng cho biết mã dễ bị ảnh hưởng có được gọi hoặc được đóng gói hay không, nếu công cụ hỗ trợ. |
| License finding | License được phát hiện và quy tắc tương thích của tổ chức. |
| Source of advisory | Cơ sở dữ liệu hoặc nhà cung cấp cung cấp thông tin. |

### 4.1. Lỗ hổng trong dependency

Một advisory thường xác định package, dải phiên bản bị ảnh hưởng, điều kiện khai thác và phiên bản hoặc biện pháp khắc phục được công bố. Khi nhận cảnh báo, hãy kiểm tra:

1. Package và phiên bản trong báo cáo có khớp với dependency graph của commit đang build không?
2. Package là direct hay transitive dependency? Đường phụ thuộc đi qua thành phần nào?
3. Package có nằm trong artifact hoặc môi trường runtime không, hay chỉ dùng trong build/test?
4. Tính năng hoặc đoạn mã bị ảnh hưởng có được bật và có thể được gọi không?
5. Có cấu hình hoặc biện pháp giảm thiểu nào đang áp dụng không?
6. Phiên bản sửa lỗi có tương thích với các package liên quan và có thay đổi hành vi không?

Severity của advisory là tín hiệu quan trọng nhưng chưa đủ để quyết định ưu tiên cuối cùng. Mức rủi ro của ứng dụng còn phụ thuộc khả năng tiếp cận từ bên ngoài, điều kiện khai thác, việc sử dụng chức năng bị ảnh hưởng, quyền mà tiến trình đang có và tác động nghiệp vụ.

Không nên kết luận một dependency an toàn chỉ vì scanner không thấy đường gọi trực tiếp. Có thể có reflection, plugin loading, dynamic import hoặc cơ chế nạp module mà công cụ không theo dõi đầy đủ. Nếu reachability analysis không hỗ trợ ngôn ngữ hoặc kiểu nạp đó, hãy ghi nhận giới hạn thay vì coi kết quả “không reachable” là bằng chứng tuyệt đối.

### 4.2. License và chính sách sử dụng

Dependency analysis còn giúp nhận diện license và kiểm tra chính sách sử dụng của tổ chức. Một package có thể không chứa lỗ hổng bảo mật nhưng license của nó vẫn cần được pháp chế hoặc bộ phận phụ trách tuân thủ xem xét.

Hãy phân biệt:

- License được khai báo bởi package.
- License được scanner nhận diện từ metadata hoặc tệp license.
- Chính sách nội bộ về license được chấp nhận, cần xem xét hoặc bị hạn chế.
- Nghĩa vụ phân phối hoặc ghi nhận phát sinh khi sử dụng package.

Kết quả nhận diện license có thể không đầy đủ hoặc mơ hồ, đặc biệt với package thiếu metadata hoặc chứa nhiều license. Không tự kết luận tương thích pháp lý chỉ dựa trên một nhãn scanner; cần chuyển trường hợp chưa rõ cho người có trách nhiệm đánh giá.

### 4.3. Package lỗi thời và rủi ro bảo trì

Package cũ có thể thiếu bản vá, không còn được hỗ trợ hoặc không tương thích với runtime mới. Tuy nhiên, “có phiên bản mới hơn” không tự động có nghĩa phải cập nhật ngay. Cần xem phiên bản hiện tại, chính sách hỗ trợ, nội dung thay đổi, tương thích ngược, mức độ phơi nhiễm và khả năng kiểm thử.

Một kế hoạch nâng cấp tốt nên xác định package cần cập nhật, đường phụ thuộc bị tác động, thay đổi API hoặc cấu hình có thể xảy ra và kiểm thử hồi quy cần chạy. Với thay đổi lớn, hãy nâng cấp theo từng bước nhỏ để dễ xác định nguyên nhân nếu build hoặc test thất bại.

## 5. Kết nối mẫu lỗi trong mã với đồ thị dependency

Phân tích mã và phân tích dependency thường được xem như hai báo cáo riêng, nhưng chúng có thể mô tả cùng một rủi ro ở hai lớp khác nhau.

- Phân tích mã cho biết ứng dụng gọi package ở đâu, truyền dữ liệu nào và xử lý kết quả ra sao.
- Dependency analysis cho biết package đó là phiên bản nào, được kéo vào qua đường nào và có advisory hoặc chính sách nào liên quan.
- Runtime evidence cho biết chức năng có được kích hoạt trong môi trường thực tế hay không.
- Test evidence cho biết các đường xử lý quan trọng có được kiểm tra hay không.

Ví dụ, scanner dependency phát hiện một package xử lý file có phiên bản nằm trong dải bị ảnh hưởng. Đồ thị cho thấy package được kéo vào gián tiếp qua một SDK. Phân tích mã cho thấy ứng dụng gọi chức năng đọc file khi người dùng tải tài liệu. Báo cáo triển khai cho thấy endpoint được công khai. Những bằng chứng này kết hợp giúp nhóm đánh giá đường đi và mức phơi nhiễm rõ hơn so với chỉ nhìn tên package và severity.

Sơ đồ quan hệ:

~~~text
Pull request / commit
       |
       +-------------------------+
       |                         |
       v                         v
Phân tích mã                Dependency analysis
       |                         |
       v                         v
Finding tại vị trí mã       Package + version + advisory
       |                         |
       v                         v
Source -> call -> sink      Direct/transitive path
       |                         |
       +------------+------------+
                    |
                    v
             Đánh giá rủi ro
                    |
                    v
       Hành động sửa và kiểm chứng
                    |
                    v
             Quality gate
~~~

Kết hợp bằng chứng cần giữ đúng mối liên hệ. Không nên gắn một finding mã nguồn với một advisory chỉ vì chúng xuất hiện trong cùng repository. Cần xác minh package thực sự liên quan tới đường gọi, phiên bản bị ảnh hưởng và điều kiện kích hoạt.

## 6. Đánh giá độ tin cậy và chất lượng bằng chứng

Không phải kết quả nào cũng có độ tin cậy như nhau. Trước khi ưu tiên hoặc đóng finding, hãy xem nguồn dữ liệu, thời điểm tạo, revision, phạm vi phân tích và khả năng tái hiện.

### 6.1. Nguồn và thời điểm

Thông tin vulnerability thay đổi khi advisory được cập nhật, dải phiên bản bị ảnh hưởng được điều chỉnh hoặc có biện pháp khắc phục mới. Một báo cáo dependency tạo từ dữ liệu cũ có thể bỏ sót advisory mới hoặc vẫn hiển thị trạng thái đã được cập nhật.

Với mỗi lần phân tích, nên biết:

- Commit SHA và thời điểm build.
- Phiên bản scanner và cấu hình rule/profile.
- Phiên bản lockfile hoặc dependency graph.
- Nguồn advisory và thời điểm đồng bộ dữ liệu.
- Phiên bản SBOM hoặc artifact được phân tích.
- Analysis ID và trạng thái hoàn tất.

Điều này giúp nhóm phân biệt thay đổi thực sự trong mã với thay đổi do dữ liệu vulnerability hoặc rule được cập nhật.

### 6.2. False positive và trường hợp chưa đủ bằng chứng

Một finding có thể không áp dụng trong ngữ cảnh thực tế, ví dụ scanner không nhận diện được bước validation ở lớp khác hoặc dependency graph không phản ánh profile build đang triển khai. Tuy nhiên, chưa tái hiện được lỗi không đồng nghĩa với false positive.

Khi xem xét false positive:

1. Đọc điều kiện kích hoạt của rule hoặc advisory.
2. Xác minh revision và phiên bản package.
3. Theo dõi đường dữ liệu hoặc dependency path.
4. Tìm bằng chứng về validation, cấu hình, reachability hoặc cơ chế giảm thiểu.
5. Ghi rõ lý do, phạm vi và người xác nhận.

Nếu thiếu dữ liệu để kết luận, giữ trạng thái cần điều tra hoặc chuyển cho người có chuyên môn. Không hạ severity hay đóng issue chỉ để làm dashboard sạch.

### 6.3. Mức độ ưu tiên

Khi xếp thứ tự xử lý, hãy xem đồng thời:

- **Severity:** hậu quả tiềm tàng theo rule hoặc advisory.
- **Exploitability:** điều kiện và độ khó để kích hoạt vấn đề.
- **Exposure:** thành phần có thể truy cập từ mạng, người dùng hoặc hệ thống nào.
- **Reachability:** đường gọi hoặc đường dữ liệu có thể đi tới đoạn bị ảnh hưởng không.
- **Privilege và data sensitivity:** tiến trình có quyền gì và xử lý dữ liệu nhạy cảm nào.
- **Business impact:** hậu quả với dịch vụ, người dùng và hoạt động vận hành.
- **Fix availability:** đã có bản vá, workaround hoặc biện pháp giảm thiểu được xác nhận chưa.

Không nên cộng các yếu tố này thành một điểm số tùy ý nếu tổ chức chưa định nghĩa phương pháp chấm điểm. Có thể dùng chúng như tiêu chí để giải thích quyết định và ghi lại lý do ưu tiên.

## 7. Quy trình xử lý một finding từ lúc phát hiện đến khi đóng

Một quy trình thống nhất giúp kết quả phân tích trở thành hành động có thể kiểm chứng.

### Bước 1: Xác nhận nguồn dữ liệu

Mở đúng analysis ID, commit SHA và pull request. Xác minh scanner version, rule/profile, dependency lockfile và thời điểm dữ liệu advisory được cập nhật.

### Bước 2: Phân loại finding

Xác định finding thuộc lỗi mã, vulnerability, code smell, security hotspot, dependency vulnerability, license hay package lỗi thời. Tách rõ issue mới và issue tồn tại từ trước.

### Bước 3: Tìm đường ảnh hưởng

Với issue mã nguồn, xem code flow, điều kiện và vị trí sử dụng. Với dependency, xem direct/transitive path, scope, phiên bản đã phân giải và việc package có mặt trong artifact/runtime không. Khi có liên hệ giữa hai báo cáo, xác minh chúng thuộc cùng một luồng.

### Bước 4: Đánh giá rủi ro và chọn hành động

Xác định mức độ ảnh hưởng, khả năng kích hoạt, phạm vi người dùng và phương án sửa. Hành động có thể là sửa mã, nâng cấp package, loại bỏ dependency không cần thiết, điều chỉnh cấu hình, bổ sung kiểm thử hoặc áp dụng biện pháp giảm thiểu có kiểm soát.

### Bước 5: Kiểm chứng thay đổi

Chạy lại test liên quan, build, scanner mã và dependency analysis. Kiểm tra dependency graph sau cập nhật để bảo đảm phiên bản mới thực sự được phân giải. Với thay đổi logic, xác nhận cả trường hợp hợp lệ và trường hợp biên. Với thay đổi cấu hình, xác thực schema và policy.

### Bước 6: Cập nhật trạng thái và lưu quyết định

Đánh dấu resolved khi bằng chứng mới xác nhận vấn đề đã được xử lý. Nếu finding không áp dụng, ghi lý do false positive hoặc accepted risk theo quy trình của nhóm. Với rủi ro được chấp nhận, cần ghi người phê duyệt, phạm vi, thời hạn hoặc điều kiện xem xét lại.

## 8. Ví dụ: vulnerability trong dependency gián tiếp

Giả sử ứng dụng khai báo trực tiếp một SDK tạo báo cáo. SDK này phụ thuộc vào một package phân tích file. Dependency scanner phát hiện phiên bản package phân tích file nằm trong dải bị ảnh hưởng bởi một advisory.

Nhóm điều tra theo các nguồn:

1. **Lockfile:** xác nhận phiên bản package thực tế được cài trong commit của pull request.
2. **Dependency graph:** xác định package là dependency gián tiếp và đường đi bắt đầu từ SDK tạo báo cáo.
3. **Advisory:** xác minh dải phiên bản bị ảnh hưởng, điều kiện khai thác và phiên bản sửa lỗi theo nguồn dữ liệu hiện hành.
4. **Phân tích mã:** xác định ứng dụng có gọi chức năng đọc/giải nén file qua SDK hay không và dữ liệu đầu vào đến từ đâu.
5. **Cấu hình triển khai:** xác minh chức năng có được bật trong môi trường triển khai và endpoint có thể tiếp cận từ đâu.
6. **Kiểm thử:** xác định test hiện có kiểm tra file hợp lệ, file sai định dạng và các trường hợp biên cần thiết hay chưa.

Nếu phiên bản sửa lỗi tương thích, nhóm có thể cập nhật SDK hoặc dùng cơ chế override phiên bản dependency theo hướng dẫn của package manager. Sau đó chạy lại build, test và dependency scan để xác nhận lockfile đã chọn phiên bản an toàn. Nếu chưa thể nâng cấp ngay, nhóm cần đánh giá workaround được nhà cung cấp khuyến nghị, giới hạn chức năng bị ảnh hưởng và ghi nhận rủi ro còn lại cùng người chịu trách nhiệm.

Không thể kết luận ứng dụng có thể bị khai thác chỉ từ tên package và severity. Cũng không thể kết luận an toàn chỉ vì nhóm không gọi package trực tiếp: SDK có thể gọi nó thay mặt ứng dụng. Cần kết hợp advisory, dependency path, code flow và cấu hình triển khai.

## 9. Đưa kết quả phân tích vào pull request và quality gate

Kết quả phân tích nên được gắn với pull request để reviewer nhìn thấy finding và bằng chứng tại thời điểm ra quyết định. Tùy năng lực nền tảng, có thể hiển thị:

- Trạng thái quality gate và các điều kiện thất bại.
- Issue mới gắn với tệp và dòng mã.
- Dependency bị ảnh hưởng, phiên bản và đường phụ thuộc.
- Liên kết tới advisory hoặc báo cáo chi tiết.
- Tóm tắt coverage, duplication và complexity của mã mới.
- Thông tin commit, analysis ID và thời điểm quét.

Quality gate có thể đặt điều kiện cho issue nghiêm trọng mới, coverage mã mới hoặc các vulnerability dependency theo chính sách của tổ chức. Với dependency, nhóm cần quyết định rõ phạm vi áp dụng: chỉ runtime dependencies, tất cả dependency trong artifact hay cả build tooling. Công cụ có thể cung cấp nhiều loại gate hoặc chỉ một trạng thái tổng hợp; hãy xác nhận khả năng thực tế trước khi thiết kế chính sách.

Không nên dùng một ngưỡng severity duy nhất cho mọi package mà không xem xét phơi nhiễm và khả năng khai thác. Tuy nhiên, ngoại lệ cũng cần được kiểm soát. Nếu một advisory được chấp nhận tạm thời, cần lưu lý do và thời hạn xem xét; tránh để ngoại lệ tồn tại vô thời hạn.

## 10. Dữ liệu đầu ra minh họa

Đoạn JSON sau chỉ mô tả một cấu trúc báo cáo khái niệm để minh họa các mối liên hệ. Đây không phải schema chuẩn của scanner hoặc nền tảng cụ thể:

~~~json
{
  "project": "billing-service",
  "revision": "commit-sha",
  "analysisId": "analysis-123",
  "codeFindings": [
    {
      "ruleId": "example-data-flow-rule",
      "type": "vulnerability",
      "severity": "high",
      "location": "src/payment/PaymentHandler.ts",
      "flow": {
        "source": "request parameter",
        "sink": "database query",
        "validation": "requires review"
      },
      "status": "open"
    }
  ],
  "dependencies": [
    {
      "package": "example-parser",
      "version": "1.2.3",
      "scope": "runtime",
      "direct": false,
      "path": [
        "billing-service",
        "reporting-sdk",
        "example-parser"
      ],
      "advisory": "EXAMPLE-ADVISORY",
      "status": "review-required"
    }
  ],
  "qualityGate": {
    "status": "review-required",
    "reasons": [
      "new high severity finding",
      "dependency advisory requires triage"
    ]
  }
}
~~~

Trong hệ thống thật, không tự tạo ID advisory, severity hay trạng thái thay cho dữ liệu nguồn. Hãy giữ liên kết tới báo cáo gốc và lưu thông tin thời điểm tạo để người review có thể xác minh.

## 11. Những sai lầm thường gặp khi đọc bằng chứng

**Chỉ nhìn severity:** severity không cho biết đầy đủ điều kiện khai thác, exposure hoặc tác động của ứng dụng. Hãy xem code flow, dependency path và cấu hình triển khai.

**Chỉ nhìn dòng mã bị đánh dấu:** nguyên nhân có thể nằm ở hàm gọi, helper dùng chung hoặc bước validation trước đó. Hãy xem toàn bộ đường đi liên quan.

**Chỉ kiểm tra dependency trực tiếp:** package gián tiếp có thể được đóng gói và chạy trong ứng dụng. Hãy kiểm tra dependency graph và artifact.

**Dùng manifest thay cho phiên bản thực tế:** version range không xác định chính xác package được build. Hãy kiểm tra lockfile hoặc dependency graph của đúng commit.

**Coi package không reachable là chắc chắn an toàn:** reflection, plugin và dynamic loading có thể vượt khả năng phân tích. Ghi rõ giới hạn của công cụ và xác minh bằng cấu hình hoặc runtime evidence.

**Dùng dữ liệu advisory cũ:** kết luận có thể không còn đúng sau khi dải phiên bản hoặc hướng dẫn khắc phục được cập nhật. Lưu nguồn và thời điểm đồng bộ dữ liệu.

**Đóng issue vì không tái hiện được:** không tái hiện có thể do thiếu điều kiện, dữ liệu hoặc môi trường. Chỉ kết luận false positive khi có bằng chứng giải thích vì sao rule không áp dụng.

**Nâng cấp dependency mà không kiểm tra đồ thị sau thay đổi:** package manager có thể vẫn chọn phiên bản cũ do constraint của package khác. Hãy xem lockfile và đường phụ thuộc sau cập nhật.

**Không ghi lại quyết định chấp nhận rủi ro:** nhóm mất khả năng theo dõi ngoại lệ và thời điểm cần xem xét lại. Lưu người phê duyệt, phạm vi và thời hạn.

## 12. Checklist đọc kết quả phân tích

Khi review một finding hoặc cảnh báo dependency, hãy xác nhận:

- [ ] Finding thuộc đúng project, commit, branch và analysis ID.
- [ ] Đã đọc mô tả rule/advisory và điều kiện kích hoạt.
- [ ] Đã xác định loại issue, severity và mức độ tin cậy theo công cụ.
- [ ] Đã xem vị trí mã, code flow hoặc điều kiện logic liên quan.
- [ ] Đã xác định source, propagation, validation và sink nếu là vấn đề luồng dữ liệu.
- [ ] Đã kiểm tra dependency trực tiếp/gián tiếp, phiên bản phân giải và dependency path.
- [ ] Đã xác minh package có trong artifact/runtime và tính năng bị ảnh hưởng có được sử dụng hay không.
- [ ] Đã kiểm tra nguồn và thời điểm cập nhật dữ liệu advisory.
- [ ] Đã đánh giá exposure, reachability, impact và phương án khắc phục.
- [ ] Đã chạy lại build, test và scan cần thiết sau khi sửa.
- [ ] Đã ghi lý do nếu đánh dấu false positive hoặc chấp nhận rủi ro.
- [ ] Kết quả mới đã được phản ánh trong pull request và quality gate.

Khi mẫu lỗi, đường đi dữ liệu và đồ thị dependency được đọc cùng nhau, nhóm có thể chuyển cảnh báo thành quyết định dựa trên bằng chứng. Kết quả phân tích khi đó giúp xác định nguyên nhân, hiểu phạm vi ảnh hưởng, chọn cách sửa và xác nhận thay đổi đã cải thiện chất lượng mã cũng như mức độ an toàn của dependency.
