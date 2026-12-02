# Data asset

Một ứng dụng có thể lưu thông tin khách hàng trong cơ sở dữ liệu, nhận tệp qua API, tạo báo cáo trong kho phân tích, gửi dữ liệu cho đối tác và giữ bản sao trong hệ thống sao lưu. Những nơi chứa dữ liệu này thường được quản lý bởi các nhóm khác nhau. Nếu tổ chức chỉ biết tên máy chủ hoặc tên cơ sở dữ liệu mà không biết dữ liệu nào đang nằm ở đó, ai chịu trách nhiệm và dữ liệu được sử dụng ra sao, việc bảo vệ bề mặt tấn công sẽ có nhiều khoảng trống.

**Data asset (tài sản dữ liệu)** là dữ liệu hoặc tập hợp dữ liệu có giá trị đối với hoạt động của tổ chức và cần được quản lý, bảo vệ trong suốt vòng đời. Tài sản dữ liệu có thể là một tập hồ sơ khách hàng, bảng giao dịch, kho tài liệu, luồng sự kiện, bộ dữ liệu phân tích, bản sao lưu hoặc dữ liệu được chia sẻ với một dịch vụ bên ngoài. Nó có thể tồn tại ở dạng có cấu trúc, bán cấu trúc hoặc phi cấu trúc, được lưu trữ lâu dài hoặc chỉ xuất hiện trong quá trình truyền và xử lý.

Trong quản lý attack surface, nhận diện tài sản dữ liệu giúp trả lời: dữ liệu quan trọng nào tồn tại, nằm ở đâu, ai có thể truy cập, đi qua những thành phần nào, được chia sẻ với ai và điều gì xảy ra nếu dữ liệu bị lộ, sửa đổi, mất hoặc không thể truy cập. Đây là cơ sở để ưu tiên kiểm soát truy cập, mã hóa, giám sát, kiểm thử và xử lý thay đổi.

## 1. Nhận diện tài sản dữ liệu

Không phải mọi tệp hay mọi bản ghi đều cần quản lý như một tài sản riêng biệt. Tổ chức thường nhóm dữ liệu theo mục đích, nội dung, chủ sở hữu, yêu cầu bảo vệ và cách sử dụng. Một nhóm dữ liệu có ranh giới và trách nhiệm rõ ràng có thể được quản lý như một data asset.

Ví dụ:

- Hồ sơ khách hàng gồm thông tin liên hệ, định danh và tùy chọn dịch vụ.
- Dữ liệu giao dịch gồm đơn hàng, thanh toán, hoàn tiền và lịch sử đối soát.
- Hồ sơ nhân sự gồm thông tin nhân viên, hợp đồng, lương và đánh giá.
- Dữ liệu xác thực gồm thông tin tài khoản, thông tin xác minh và lịch sử đăng nhập.
- Dữ liệu vận hành gồm log ứng dụng, telemetry, sự kiện bảo mật và chỉ số hệ thống.
- Dữ liệu phân tích gồm tập dữ liệu tổng hợp, feature, mô hình và kết quả báo cáo.
- Dữ liệu kỹ thuật gồm mã nguồn, cấu hình, sơ đồ kiến trúc và bản kê thành phần phần mềm.
- Dữ liệu hỗ trợ gồm yêu cầu trợ giúp, nội dung trao đổi và tệp khách hàng gửi lên.

Tài sản dữ liệu không chỉ là dữ liệu đang nằm trong một cơ sở dữ liệu. Nó còn có thể xuất hiện trong tệp tải xuống, email, bộ nhớ đệm, hàng đợi, bản sao lưu, thiết bị đầu cuối, môi trường thử nghiệm, kho dữ liệu và dịch vụ của nhà cung cấp.

### 1.1. Phân biệt data asset với tài sản hạ tầng

Một máy chủ, bucket, database cluster hoặc dịch vụ lưu trữ là tài sản công nghệ. Dữ liệu bên trong đó là tài sản dữ liệu. Hai loại tài sản liên quan chặt chẽ nhưng không thể thay thế cho nhau.

| Đối tượng | Vai trò | Ví dụ |
|---|---|---|
| Data asset | Thông tin có giá trị cần bảo vệ | Hồ sơ khách hàng, giao dịch, dữ liệu định danh |
| Data store | Nơi lưu dữ liệu | PostgreSQL, object storage, data warehouse |
| Data flow | Đường dữ liệu di chuyển hoặc được xử lý | API gửi đơn hàng sang dịch vụ thanh toán |
| Processing asset | Thành phần xử lý dữ liệu | Worker, ETL pipeline, notebook phân tích |
| Infrastructure asset | Hạ tầng hỗ trợ lưu trữ và xử lý | Máy chủ, cluster, mạng, tài khoản cloud |

Một database có thể chứa nhiều data asset với mức độ nhạy cảm và chủ sở hữu khác nhau. Ngược lại, một data asset có thể được sao chép qua nhiều hệ thống. Vì vậy, kiểm kê chỉ dựa trên tên máy chủ hoặc vị trí lưu trữ sẽ không mô tả đầy đủ phạm vi dữ liệu cần bảo vệ.

### 1.2. Dữ liệu có cấu trúc và phi cấu trúc

Dữ liệu có cấu trúc thường có schema hoặc trường xác định, chẳng hạn bảng giao dịch, bản ghi người dùng và dữ liệu quan hệ. Dữ liệu bán cấu trúc có thể dùng JSON, XML hoặc định dạng sự kiện. Dữ liệu phi cấu trúc gồm tài liệu, ảnh, bản ghi âm, video, email, bản trình bày và tệp đính kèm.

Kiểu dữ liệu ảnh hưởng đến cách phát hiện, phân loại và bảo vệ. Một cột cơ sở dữ liệu có thể được gắn nhãn rõ ràng, trong khi một tài liệu tải lên có thể chứa thông tin nhạy cảm nằm trong nội dung, metadata hoặc phần bình luận. Không nên mặc định rằng tệp không có schema là dữ liệu ít rủi ro.

## 2. Vì sao data asset quan trọng với attack surface?

Dữ liệu thường là mục tiêu cuối cùng của một cuộc tấn công. Kẻ tấn công có thể không cần chiếm quyền điều khiển toàn bộ ứng dụng nếu chỉ cần truy cập một API, một tài khoản dịch vụ hoặc một bản sao lưu để lấy dữ liệu có giá trị.

Hiểu tài sản dữ liệu giúp tổ chức:

1. **Xác định điều cần bảo vệ:** nhận biết dữ liệu khách hàng, tài chính, nhân sự, xác thực, bí mật kinh doanh và dữ liệu vận hành quan trọng.
2. **Tìm nơi dữ liệu đang tồn tại:** bao gồm hệ thống chính, bản sao, môi trường thử nghiệm, dịch vụ bên thứ ba và thiết bị đầu cuối.
3. **Hiểu đường tiếp cận:** liên kết dữ liệu với API, danh tính, mạng, ứng dụng, pipeline và các dịch vụ có thể truy cập nó.
4. **Ưu tiên kiểm soát:** dành mức bảo vệ tương xứng với độ nhạy, tác động và khả năng bị tiếp cận.
5. **Quản lý chia sẻ và lưu giữ:** biết dữ liệu được gửi cho ai, giữ trong bao lâu và cần xóa ở những nơi nào.
6. **Ứng phó sự cố chính xác:** xác định loại dữ liệu, chủ sở hữu, phạm vi ảnh hưởng và nghĩa vụ xử lý khi có sự cố.

Nếu không biết dữ liệu nào tồn tại và ai chịu trách nhiệm, tổ chức khó đánh giá chính xác tác động của một điểm phơi lộ hoặc xác định ai có quyền quyết định biện pháp khắc phục.

## 3. Phân loại tài sản dữ liệu

Phân loại giúp xác định yêu cầu bảo vệ phù hợp. Có thể phân loại theo độ nhạy, tác động kinh doanh, nghĩa vụ pháp lý, tính toàn vẹn và thời hạn sử dụng. Nhãn phân loại phải có định nghĩa thống nhất để các nhóm hiểu và áp dụng giống nhau.

Một mô hình minh họa:

| Mức | Đặc điểm | Ví dụ | Định hướng bảo vệ |
|---|---|---|---|
| Công khai | Được phép công bố rộng rãi | Tài liệu hướng dẫn, thông tin sản phẩm công khai | Kiểm soát tính toàn vẹn và quy trình công bố |
| Nội bộ | Chỉ dành cho hoạt động trong tổ chức | Quy trình vận hành, báo cáo nội bộ thông thường | Xác thực người dùng, giới hạn chia sẻ và lưu trữ |
| Bí mật | Việc tiết lộ có thể gây thiệt hại đáng kể | Dữ liệu khách hàng, hợp đồng, kế hoạch kinh doanh | Phân quyền chặt, mã hóa, ghi log và kiểm soát xuất dữ liệu |
| Rất nhạy cảm | Việc tiết lộ hoặc thay đổi có thể gây tác động nghiêm trọng | Bí mật xác thực, dữ liệu định danh đặc biệt, khóa mã hóa | Quyền tối thiểu, bảo vệ chuyên biệt, giám sát tăng cường và quy trình truy cập đặc biệt |

Đây chỉ là ví dụ về hệ thống nhãn. Tổ chức cần điều chỉnh tên mức, tiêu chí và kiểm soát theo chính sách nội bộ, lĩnh vực hoạt động và nghĩa vụ áp dụng. Không nên gán nhãn chỉ dựa trên tên bảng hoặc loại tệp; cần xét nội dung thực tế, khả năng liên kết và bối cảnh sử dụng.

### 3.1. Xem xét nhiều thuộc tính của dữ liệu

Độ nhạy không phải yếu tố duy nhất. Khi đánh giá một data asset, hãy xem:

- **Tính bảo mật:** hậu quả nếu người không có quyền đọc được dữ liệu.
- **Tính toàn vẹn:** hậu quả nếu dữ liệu bị sửa, xóa hoặc làm sai lệch.
- **Tính sẵn sàng:** hậu quả nếu dữ liệu không thể truy cập khi cần.
- **Tính xác thực và nguồn gốc:** khả năng chứng minh dữ liệu đến từ đâu và có bị thay đổi hay không.
- **Khả năng liên kết:** dữ liệu tưởng như vô danh có thể trở nên nhận diện được khi ghép với nguồn khác hay không.
- **Nghĩa vụ lưu giữ và xóa:** dữ liệu cần được giữ bao lâu, có yêu cầu xóa hoặc hạn chế xử lý nào không.

Ví dụ, log hệ thống có thể không chứa tên khách hàng nhưng lại chứa token, địa chỉ IP, định danh phiên hoặc truy vấn nhạy cảm. Vì thế, log vẫn có thể là tài sản dữ liệu cần phân loại và bảo vệ.

### 3.2. Phân loại dữ liệu dẫn xuất

Báo cáo, dữ liệu tổng hợp, bản sao, bản trích xuất và tập dữ liệu dùng cho huấn luyện hoặc phân tích vẫn cần được xem xét. Việc loại bỏ một trường định danh trực tiếp không tự động làm dữ liệu trở nên vô danh. Tổ chức cần đánh giá khả năng tái nhận diện, các khóa liên kết và nguồn dữ liệu có thể kết hợp.

## 4. Kiểm kê data asset

Kiểm kê là quá trình lập và duy trì danh mục có thể kiểm chứng về tài sản dữ liệu. Một danh mục tốt cần đủ thông tin để xác định dữ liệu, người chịu trách nhiệm, vị trí, cách sử dụng, mức độ quan trọng và các kết nối liên quan.

### 4.1. Trường thông tin nên có

Một bản ghi tài sản dữ liệu thường gồm:

| Trường | Mục đích | Ví dụ |
|---|---|---|
| Asset ID | Định danh ổn định | DATA-CUSTOMER-001 |
| Tên tài sản | Tên dễ nhận biết | Hồ sơ khách hàng |
| Mô tả và mục đích | Giải thích nội dung và lý do xử lý | Quản lý tài khoản và hỗ trợ dịch vụ |
| Chủ sở hữu | Người hoặc vai trò chịu trách nhiệm cuối cùng | Trưởng bộ phận dữ liệu khách hàng |
| Data steward | Người quản lý định nghĩa và chất lượng dữ liệu | Data steward của CRM |
| Custodian | Nhóm vận hành nơi lưu trữ hoặc xử lý | Nhóm nền tảng dữ liệu |
| Phân loại | Mức độ nhạy và tác động | Bí mật |
| Vị trí | Hệ thống, vùng, tài khoản hoặc nhà cung cấp | CRM production, vùng triển khai được phê duyệt |
| Định dạng | Kiểu và cấu trúc dữ liệu | Bảng quan hệ và tệp đính kèm |
| Data subjects | Cá nhân hoặc tổ chức được dữ liệu mô tả | Khách hàng và người liên hệ |
| Nguồn và đích | Nơi dữ liệu phát sinh và được chuyển tới | Web app, CRM, kho phân tích |
| Quyền truy cập | Nhóm, vai trò và dịch vụ có quyền | Nhân viên hỗ trợ, dịch vụ CRM |
| Lưu giữ và xóa | Thời hạn và quy tắc xử lý cuối vòng đời | Theo lịch lưu giữ dữ liệu khách hàng |
| Kiểm soát | Biện pháp bảo vệ hiện có | Mã hóa, RBAC, audit log |
| Phụ thuộc | Ứng dụng, API, job và tích hợp sử dụng dữ liệu | API khách hàng, báo cáo doanh thu |
| Trạng thái xác minh | Mức tin cậy và ngày rà soát gần nhất | Đã xác minh trong kỳ rà soát hiện tại |

Không phải mọi trường đều cần được điền theo cùng mức chi tiết cho mọi tài sản. Tuy nhiên, chủ sở hữu, mục đích, phân loại, vị trí, quyền truy cập và thời điểm xác minh là các thông tin quan trọng để quản trị hiệu quả.

### 4.2. Ví dụ bản ghi kiểm kê

Ví dụ dưới đây minh họa cấu trúc thông tin. Các giá trị chỉ là dữ liệu giả định:

~~~yaml
asset_id: DATA-CUSTOMER-001
name: Ho so khach hang
purpose: Quan ly tai khoan va ho tro dich vu
owner_role: Customer Data Owner
steward_role: CRM Data Steward
custodian_team: Data Platform
classification: confidential
format:
  - relational_records
  - uploaded_documents
locations:
  - crm-production
  - approved-analytics-store
access:
  - customer-support
  - crm-service
  - approved-analytics-job
retention_policy: customer-data-retention
last_verified: 2026-10-15
status: active
~~~

Danh mục không nên chứa bản sao dữ liệu nhạy cảm chỉ để mô tả tài sản. Chỉ lưu metadata cần thiết và liên kết tới hệ thống quản lý có thẩm quyền. Quyền truy cập danh mục cũng cần được kiểm soát vì nó có thể tiết lộ vị trí dữ liệu quan trọng, tên hệ thống và cấu trúc vận hành.

### 4.3. Nguồn phát hiện tài sản

Không nên phụ thuộc vào một nguồn duy nhất. Có thể đối chiếu:

- Danh mục hệ thống và dịch vụ do các nhóm kỹ thuật quản lý.
- Cấu hình database, object storage, data warehouse và nền tảng phân tích.
- API gateway, event broker, ETL pipeline và công cụ tích hợp.
- Cloud inventory, container, máy chủ và tài khoản dịch vụ.
- Kho mã, cấu hình triển khai, Infrastructure as Code và pipeline CI/CD.
- Hợp đồng, hồ sơ xử lý dữ liệu, danh sách nhà cung cấp và quy trình nghiệp vụ.
- Log truy cập và luồng dữ liệu được quan sát trong vận hành.
- Phỏng vấn chủ sở hữu quy trình và nhóm vận hành.

Các công cụ discovery có thể tìm thấy database, bucket hoặc dữ liệu có mẫu nhạy cảm, nhưng kết quả tự động cần được xác minh. Một phát hiện có thể là dữ liệu thử nghiệm, dữ liệu trùng lặp hoặc một tài sản đã ngừng sử dụng. Ngược lại, dữ liệu nằm trong tệp, SaaS hoặc luồng sự kiện có thể không xuất hiện trong công cụ kiểm kê hạ tầng.

## 5. Chủ sở hữu và trách nhiệm quản lý dữ liệu

Tài sản dữ liệu cần có người chịu trách nhiệm. Chủ sở hữu không nhất thiết là người trực tiếp vận hành database hoặc viết truy vấn. Đây là vai trò có thẩm quyền quyết định mục đích sử dụng, mức độ quan trọng, quyền truy cập phù hợp và yêu cầu bảo vệ.

Các vai trò thường gặp:

| Vai trò | Trách nhiệm chính |
|---|---|
| Data owner | Chịu trách nhiệm cuối cùng về mục đích, phân loại, quyền truy cập và rủi ro của tài sản |
| Data steward | Duy trì định nghĩa, metadata, chất lượng, quy tắc và tính nhất quán của dữ liệu |
| Data custodian | Vận hành hệ thống lưu trữ/xử lý và triển khai các kiểm soát kỹ thuật được yêu cầu |
| Data user / consumer | Sử dụng dữ liệu đúng mục đích, phạm vi và điều kiện được cấp |
| Security / privacy team | Tư vấn kiểm soát, đánh giá rủi ro, yêu cầu bảo vệ và hỗ trợ giám sát |
| System owner | Chịu trách nhiệm hệ thống kỹ thuật chứa hoặc xử lý tài sản dữ liệu |

Một người có thể kiêm nhiều vai trò ở tổ chức nhỏ, nhưng trách nhiệm cần được nêu rõ. Tránh tình trạng mọi người cho rằng nhóm hạ tầng là chủ sở hữu dữ liệu chỉ vì nhóm đó vận hành máy chủ.

### 5.1. Quyết định nào thuộc về data owner?

Data owner hoặc vai trò được ủy quyền cần quyết định:

- Dữ liệu được thu thập và sử dụng cho mục đích nghiệp vụ nào.
- Ai cần truy cập, loại hành động nào được phép và điều kiện cấp quyền.
- Mức phân loại, tác động nếu dữ liệu bị lộ hoặc sai lệch.
- Dữ liệu có thể chia sẻ với hệ thống hoặc nhà cung cấp nào.
- Thời hạn lưu giữ, tiêu chí lưu trữ dài hạn và điều kiện xóa.
- Yêu cầu kiểm soát bổ sung, giám sát và rà soát định kỳ.
- Người chịu trách nhiệm khi phát hiện dữ liệu không có chủ sở hữu hoặc sử dụng ngoài mục đích.

Các quyết định này nên được ghi nhận để có thể kiểm tra lại. Khi chủ sở hữu thay đổi vai trò hoặc rời tổ chức, cần chuyển giao trách nhiệm và cập nhật danh mục.

### 5.2. Quyền truy cập phải gắn với mục đích

Một người có quyền truy cập vào hệ thống không đồng nghĩa họ cần truy cập mọi data asset trong hệ thống đó. Quyền nên được cấp theo vai trò, nhiệm vụ, tenant, tập dữ liệu và hành động cụ thể. Việc cấp quyền cần có chủ sở hữu phê duyệt, thời hạn hoặc điều kiện rà soát, và cơ chế thu hồi khi nhu cầu kết thúc.

Với truy cập đặc quyền hoặc dữ liệu rất nhạy cảm, có thể cần phê duyệt kép, truy cập just-in-time, xác thực tăng cường, ghi hình phiên hoặc kiểm tra sau truy cập tùy mức rủi ro. Nhóm vận hành cũng cần có quy trình khẩn cấp được kiểm soát để xử lý sự cố mà không tạo quyền thường trực quá rộng.

## 6. Liên kết data asset với luồng dữ liệu

Một data asset hiếm khi nằm yên trong một hệ thống. Nó có thể được thu thập từ ứng dụng, xác thực qua dịch vụ danh tính, lưu trong database, gửi qua message broker, tổng hợp trong kho phân tích và xuất ra nhà cung cấp. Mỗi lần di chuyển hoặc sao chép đều có thể tạo thêm điểm tiếp xúc.

Khi lập bản đồ luồng dữ liệu, cần ghi nhận:

- Nguồn tạo dữ liệu và phương thức thu thập.
- Thành phần nhận, xác thực, biến đổi và lưu trữ dữ liệu.
- Giao thức, API, queue, file transfer hoặc cơ chế đồng bộ được sử dụng.
- Danh tính và quyền của thành phần gửi/nhận.
- Ranh giới tin cậy và mạng đi qua.
- Dữ liệu được mã hóa, lọc, ẩn danh hoặc biến đổi như thế nào.
- Bên thứ ba nhận dữ liệu và điều kiện xử lý.
- Bản sao, cache, log, backup và tập dữ liệu dẫn xuất được tạo ra.

Ví dụ luồng dữ liệu khách hàng:

~~~mermaid
flowchart LR
  customer["Khách hàng"] --> web["Ứng dụng web"]
  web --> api["API tiếp nhận"]
  api --> crm["CRM / cơ sở dữ liệu"]
  crm --> event["Event broker"]
  event --> analytics["Kho phân tích"]
  crm --> support["Công cụ hỗ trợ"]
  crm --> backup["Hệ thống sao lưu"]
  analytics --> report["Báo cáo"]
  crm --> partner["Nhà cung cấp được phê duyệt"]
~~~

Sơ đồ chỉ có giá trị khi phản ánh các đường đi thực tế. Cần xác minh cả luồng chính và luồng phụ như log, export, đồng bộ định kỳ, bản sao lưu và dữ liệu gửi cho nhà cung cấp.

## 7. Đánh giá rủi ro của data asset

Rủi ro của tài sản dữ liệu phụ thuộc vào giá trị dữ liệu, khả năng tiếp cận, mức độ phơi lộ, điểm yếu của thành phần xử lý và hậu quả nếu xảy ra sự cố.

Một cách đánh giá thực tế là lần lượt xem:

1. **Giá trị và tác động:** dữ liệu có liên quan đến khách hàng, tài chính, hoạt động trọng yếu, bí mật kinh doanh hoặc nghĩa vụ pháp lý không?
2. **Phạm vi tồn tại:** dữ liệu có bao nhiêu bản sao, môi trường, vị trí lưu trữ và nhà cung cấp đang giữ?
3. **Khả năng tiếp cận:** những danh tính, API, ứng dụng, mạng và tác vụ nào có thể truy cập?
4. **Mức quyền:** thành phần có thể đọc, sửa, xóa, xuất hoặc chia sẻ dữ liệu không?
5. **Kiểm soát hiện có:** xác thực, phân quyền, mã hóa, logging, backup và giám sát có phù hợp không?
6. **Phụ thuộc và lan rộng:** nếu một tài khoản hoặc hệ thống bị xâm phạm, những data asset nào có thể bị ảnh hưởng tiếp?
7. **Khả năng phát hiện và khôi phục:** tổ chức có thể phát hiện truy cập bất thường, xác định phạm vi và khôi phục dữ liệu đáng tin cậy không?

Ví dụ, một tập dữ liệu khách hàng được lưu trong database production có thể có rủi ro cao nếu API công khai cho phép truy cập quá rộng, nhiều service account dùng chung quyền và bản export được lưu trong bucket công khai. Một bản sao dữ liệu đã giảm định danh trong môi trường cô lập có thể có rủi ro thấp hơn, nhưng vẫn cần đánh giá khả năng tái nhận diện và đường truy cập thực tế.

Không nên chỉ dùng nhãn phân loại để quyết định mức ưu tiên. Một tài sản nội bộ có thể rất quan trọng với tính sẵn sàng; một tập dữ liệu tưởng như ít nhạy cảm có thể trở nên nhạy cảm khi kết hợp với dữ liệu khác.

## 8. Kiểm soát bảo vệ data asset

Kiểm soát cần được chọn theo loại dữ liệu, cách sử dụng và bối cảnh triển khai. Một số nhóm kiểm soát thường gặp:

### 8.1. Kiểm soát truy cập

- Áp dụng xác thực mạnh cho người dùng và workload.
- Cấp quyền theo vai trò, thuộc tính, tenant và mục đích nghiệp vụ.
- Giới hạn quyền đọc, sửa, xóa, export và chia sẻ riêng biệt.
- Rà soát quyền định kỳ và thu hồi quyền không còn cần thiết.
- Kiểm soát tài khoản đặc quyền, service account và quyền truy cập của nhà cung cấp.

### 8.2. Bảo vệ dữ liệu

- Mã hóa dữ liệu khi truyền và khi lưu trữ theo yêu cầu.
- Quản lý khóa tách biệt với dữ liệu, giới hạn quyền sử dụng và theo dõi thao tác với khóa.
- Che giấu, token hóa hoặc giảm định danh khi mục đích xử lý không cần dữ liệu gốc.
- Kiểm soát export, tải xuống, in, sao chép và chia sẻ ra ngoài.
- Xác minh tính toàn vẹn, nguồn gốc và khả năng khôi phục của bản sao lưu.

### 8.3. Bảo vệ trong quá trình xử lý

- Kiểm tra dữ liệu đầu vào và giới hạn loại dữ liệu được chấp nhận.
- Tránh đưa secret, token hoặc dữ liệu nhạy cảm vào log, thông báo lỗi và telemetry.
- Cô lập môi trường phát triển, kiểm thử và production; dùng dữ liệu thử nghiệm phù hợp.
- Bảo vệ pipeline ETL, notebook, job định kỳ và công cụ phân tích.
- Kiểm soát dữ liệu tạm, file trung gian, cache và bộ nhớ khi xử lý.

### 8.4. Giám sát và phản ứng

- Ghi nhận ai truy cập data asset, từ đâu, khi nào và thực hiện hành động gì.
- Phát hiện truy cập hàng loạt, truy vấn bất thường và export ngoài mẫu thông thường.
- Cảnh báo khi tài sản nhạy cảm được chuyển vị trí hoặc chia sẻ với đích mới.
- Duy trì khả năng điều tra mà không thu thập quá mức dữ liệu nhạy cảm.
- Có quy trình khoanh vùng, thu hồi quyền, đánh giá ảnh hưởng và thông báo theo nghĩa vụ áp dụng.

## 9. Vòng đời của data asset

Tài sản dữ liệu cần được quản lý từ khi hình thành đến khi được xóa hoặc lưu trữ dài hạn.

| Giai đoạn | Câu hỏi quản trị | Bằng chứng nên có |
|---|---|---|
| Tạo hoặc thu thập | Có mục đích hợp lệ và chủ sở hữu chưa? | Mô tả mục đích, nguồn, phê duyệt |
| Tiếp nhận | Dữ liệu đến từ nguồn nào và có đáng tin không? | Nguồn gốc, xác minh, kiểm tra đầu vào |
| Lưu trữ | Lưu ở đâu, phân loại gì, ai có quyền? | Asset inventory, cấu hình lưu trữ, policy |
| Sử dụng | Ai dùng dữ liệu và cho mục đích nào? | Quyền, log, tài liệu quy trình |
| Chia sẻ | Dữ liệu được gửi cho ai và theo điều kiện gì? | Thỏa thuận, cấu hình tích hợp, danh sách đích |
| Sao chép / dẫn xuất | Có thêm bản sao hoặc tập dữ liệu mới nào? | Quan hệ nguồn-gốc, metadata của bản sao |
| Lưu giữ | Khi nào dữ liệu cần được rà soát hoặc hết hạn? | Chính sách lưu giữ, lịch rà soát |
| Xóa / ngừng sử dụng | Dữ liệu đã được xóa hoặc vô hiệu hóa ở mọi nơi cần thiết chưa? | Biên bản xóa, trạng thái backup, xác nhận nhà cung cấp |

Khi tạo data asset mới, cần đăng ký chủ sở hữu, mục đích, phân loại và vị trí trước khi đưa vào sử dụng rộng rãi. Khi dữ liệu được sao chép, chuyển vùng hoặc gửi cho nhà cung cấp mới, cần cập nhật danh mục và đánh giá lại quyền truy cập. Khi hệ thống ngừng hoạt động, không nên giả định rằng dữ liệu đã tự động biến mất khỏi backup, cache, log hoặc bản export.

## 10. Quản lý data asset trong môi trường cloud và chuỗi cung ứng

Cloud và SaaS giúp triển khai nhanh nhưng làm dữ liệu phân tán qua nhiều tài khoản, vùng, dịch vụ và nhà cung cấp. Tài sản dữ liệu có thể được tạo tự động bởi ứng dụng, pipeline hoặc người dùng, sau đó tồn tại ngoài danh mục chính.

Các tình huống cần chú ý:

- Bucket hoặc database được tạo tự động mà không đăng ký chủ sở hữu.
- Bản snapshot, backup hoặc export được sao chép sang tài khoản khác.
- Data warehouse nhận dữ liệu từ nhiều hệ thống nhưng không giữ metadata nguồn.
- SaaS của bên thứ ba lưu dữ liệu khách hàng theo cấu hình mặc định.
- Pipeline CI/CD có quyền truy cập dataset production hoặc secret dùng để kết nối dữ liệu.
- Notebook và môi trường thử nghiệm chứa bản trích xuất dữ liệu thật.
- Nhà cung cấp phụ tiếp tục lưu bản sao sau khi tích hợp chính đã bị gỡ bỏ.

Với mỗi nhà cung cấp, cần xác định loại dữ liệu được chia sẻ, mục đích, vị trí xử lý, quyền truy cập của nhân viên nhà cung cấp, cơ chế mã hóa, lưu giữ, xóa, thông báo sự cố và quyền kiểm tra theo thỏa thuận. Việc tổ chức không trực tiếp vận hành hạ tầng không làm mất trách nhiệm hiểu dữ liệu nào đang được xử lý thay mặt mình.

## 11. Duy trì chất lượng và độ tin cậy của danh mục

Danh mục dữ liệu chỉ hữu ích nếu phản ánh đủ gần trạng thái thực tế. Tài sản mới, thay đổi chủ sở hữu, thêm tích hợp hoặc xóa hệ thống đều có thể làm thông tin lỗi thời.

Nên kết hợp:

- **Cập nhật theo sự kiện:** yêu cầu đăng ký hoặc cập nhật asset khi tạo database, bucket, pipeline, tích hợp hay luồng dữ liệu mới.
- **Đối chiếu định kỳ:** so sánh danh mục với cloud inventory, cấu hình storage, hệ thống quản lý quyền và danh sách nhà cung cấp.
- **Xác nhận của chủ sở hữu:** yêu cầu owner xác nhận mục đích, phân loại, quyền và thời hạn lưu giữ theo chu kỳ.
- **Phát hiện sai lệch:** tìm tài sản không có owner, vị trí không rõ, quyền quá rộng, nhãn thiếu hoặc tài sản không còn được sử dụng.
- **Theo dõi nguồn dữ liệu:** ghi nhận nguồn phát hiện và ngày xác minh để đánh giá độ tin cậy.

Một số chỉ số có thể theo dõi:

- Tỷ lệ data asset quan trọng có owner và steward được chỉ định.
- Tỷ lệ tài sản có phân loại và mục đích xử lý được xác nhận.
- Tỷ lệ tài sản được rà soát trong thời hạn quy định.
- Số tài sản nhạy cảm chưa rõ vị trí hoặc có quyền truy cập chưa được phê duyệt.
- Số bản sao hoặc tích hợp chưa được ghi nhận.
- Thời gian xử lý tài sản không có chủ sở hữu.

Các chỉ số cần được xem cùng chất lượng dữ liệu kiểm kê. Tỷ lệ hoàn thành cao không chứng minh danh mục đầy đủ nếu các nguồn phát hiện quan trọng chưa được đối chiếu.

## 12. Ví dụ thực hành: lập hồ sơ data asset cho dữ liệu khách hàng

Giả sử một dịch vụ bán hàng trực tuyến lưu hồ sơ khách hàng, lịch sử đơn hàng và yêu cầu hỗ trợ. Nhóm bảo mật cùng chủ sở hữu dữ liệu có thể thực hiện:

1. Xác định tập dữ liệu và mục đích sử dụng: quản lý tài khoản, giao hàng, thanh toán và hỗ trợ.
2. Chỉ ra nguồn phát sinh: website, ứng dụng di động, API đối tác và nhân viên hỗ trợ.
3. Tìm nơi lưu trữ: CRM, database giao dịch, object storage, kho phân tích, log và backup.
4. Xác định các bản sao và luồng: event broker, báo cáo, export, email và nhà cung cấp hỗ trợ.
5. Chỉ định data owner, steward và custodian; xác nhận nhóm được phép truy cập.
6. Phân loại dữ liệu theo nội dung và hậu quả nếu bị lộ hoặc sửa đổi.
7. Ghi nhận kiểm soát hiện tại và các khoảng trống như bucket chưa rõ owner, quyền export quá rộng hoặc dữ liệu thử nghiệm dùng bản sao production.
8. Lập hành động khắc phục, người chịu trách nhiệm và ngày cần xác minh lại.

Sản phẩm của hoạt động này không chỉ là một dòng trong bảng kiểm kê. Nó là hồ sơ liên kết dữ liệu với chủ sở hữu, hệ thống, luồng, quyền, kiểm soát và rủi ro, đủ để đội ngũ đưa ra quyết định và kiểm tra lại.

## 13. Những sai lầm thường gặp

- **Chỉ kiểm kê hệ thống lưu trữ:** bỏ qua dữ liệu trong log, cache, email, thiết bị đầu cuối, backup và dịch vụ bên thứ ba.
- **Nhầm data asset với database:** một nơi lưu trữ có thể chứa nhiều nhóm dữ liệu và nhiều chủ sở hữu.
- **Không có owner cụ thể:** nhóm vận hành được xem là chủ sở hữu dù không có thẩm quyền quyết định mục đích và quyền sử dụng.
- **Phân loại theo tên gọi:** dữ liệu bị đánh giá thấp vì tên bảng hoặc tệp không thể hiện nội dung nhạy cảm.
- **Bỏ qua bản sao:** dữ liệu export hoặc bản sao thử nghiệm tiếp tục tồn tại sau khi nguồn chính được bảo vệ.
- **Danh mục không gắn luồng:** biết dữ liệu nằm ở đâu nhưng không biết nó được gửi tới những dịch vụ nào.
- **Không cập nhật vòng đời:** tài sản cũ, chủ sở hữu đã rời tổ chức hoặc tích hợp đã ngừng vẫn còn quyền truy cập.
- **Thu thập quá nhiều dữ liệu trong inventory:** danh mục chứa nội dung nhạy cảm không cần thiết và tự trở thành mục tiêu có giá trị.

## 14. Tự kiểm tra

1. Vì sao một database không thể đại diện cho toàn bộ tài sản dữ liệu của tổ chức?
2. Data owner khác data custodian ở trách nhiệm nào?
3. Những thông tin tối thiểu nào giúp xác định một data asset và mức độ quan trọng của nó?
4. Vì sao bản export, log và backup vẫn phải được quản lý như những nơi có thể chứa tài sản dữ liệu?
5. Khi một data asset được gửi sang nhà cung cấp mới, danh mục và đánh giá rủi ro cần thay đổi ra sao?

Quản lý data asset bắt đầu từ việc nhận diện đúng dữ liệu và mục đích của nó, tiếp tục bằng phân loại, chỉ định trách nhiệm, kiểm kê vị trí và luồng, rồi duy trì qua kiểm soát truy cập, lưu giữ, chia sẻ và xóa. Khi danh mục có chủ sở hữu và được xác minh thường xuyên, tổ chức có thể liên kết dữ liệu với attack surface và ưu tiên bảo vệ dựa trên tác động thực tế.
