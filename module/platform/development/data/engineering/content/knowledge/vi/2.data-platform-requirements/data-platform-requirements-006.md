# Khảo sát yêu cầu bảo mật, quyền riêng tư và giới hạn truy cập

Một bảng khách hàng có thể được bảo vệ tốt trong cơ sở dữ liệu nguồn nhưng xuất hiện ngoài dự kiến ở tệp tiếp nhận, vùng tạm, nhật ký tác vụ hoặc bản sao dùng để phát triển. Trong nền tảng dữ liệu, dữ liệu thường đi qua nhiều công cụ và được kết hợp theo nhiều cách. Vì vậy, khảo sát bảo mật không thể dừng ở câu hỏi “ai có mật khẩu cơ sở dữ liệu?”.

Cần biết dữ liệu gì được thu thập, vì mục đích nào, được phép đi đâu, ai có thể thực hiện thao tác gì và dữ liệu phải biến mất khỏi những bản sao nào khi hết nhu cầu sử dụng. Các câu trả lời này trở thành yêu cầu cho warehouse, lakehouse, pipeline theo lô hoặc liên tục, các phép biến đổi dbt và Spark, bộ điều phối và quy trình DataOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt bảo mật thông tin, quyền riêng tư và kiểm soát truy cập trong một luồng dữ liệu.
- Lập danh mục dữ liệu, mục đích sử dụng, chủ sở hữu, nơi lưu và đối tượng sử dụng.
- Chuyển mô tả “dữ liệu nhạy cảm” thành quy tắc cụ thể theo trường, hàng, tập dữ liệu và thao tác.
- Khảo sát quyền của cả con người lẫn tài khoản dịch vụ theo nguyên tắc quyền tối thiểu.
- Nhận diện các bản sao thường bị bỏ quên như nhật ký, cache, dữ liệu tạm và môi trường phát triển.
- Viết yêu cầu có tiêu chí nghiệm thu cho chia sẻ, lưu giữ, xóa, quan sát và quản lý thay đổi.

## 2. Ba nhóm yêu cầu có liên quan nhưng khác nhau

### 2.1. Bảo mật thông tin

Bảo mật thông tin bao gồm bảo vệ:

- **Tính bí mật:** dữ liệu chỉ được tiếp cận theo quyền đã cho phép.
- **Tính toàn vẹn:** dữ liệu và cấu hình không bị thay đổi trái phép hoặc ngoài kiểm soát.
- **Tính sẵn sàng:** người dùng và dịch vụ được phép có thể sử dụng tài nguyên khi cần.

Trong kỹ thuật dữ liệu, tính toàn vẹn đặc biệt quan trọng. Một tài khoản không được đọc thông tin khách hàng nhưng có quyền sửa bảng doanh thu vẫn có thể gây ảnh hưởng lớn. Tương tự, quyền sửa một mô hình dbt có thể gián tiếp thay đổi dữ liệu mà nhiều người dùng khác nhìn thấy.

### 2.2. Quyền riêng tư

Quyền riêng tư liên quan đến việc xử lý thông tin về cá nhân phù hợp với mục đích, phạm vi, sự cho phép và các yêu cầu áp dụng. Một người có quyền đọc bảng về mặt kỹ thuật chưa chắc được phép dùng dữ liệu đó cho mọi mục đích.

Ví dụ, thông tin liên hệ được dùng để giao hàng không tự trở thành dữ liệu được phép xuất cho mọi chiến dịch tiếp thị. Việc một phép nối có thể thực hiện bằng SQL cũng không tự chứng minh việc kết hợp hai tập dữ liệu là phù hợp.

Khảo sát cần xác định căn cứ và quy trình áp dụng cùng bên có trách nhiệm trong tổ chức. Bài này trình bày cách ghi nhận yêu cầu kỹ thuật, không giả định một danh mục nghĩa vụ giống nhau cho mọi tổ chức, địa điểm hoặc loại dữ liệu.

### 2.3. Kiểm soát truy cập

Kiểm soát truy cập chuyển chính sách thành quyết định cho phép hoặc từ chối một thao tác. Những yếu tố cần phân biệt gồm:

| Thành phần | Câu hỏi |
|---|---|
| Nhận dạng | Chủ thể đang yêu cầu là ai hoặc là dịch vụ nào? |
| Xác thực | Hệ thống kiểm chứng danh tính đó như thế nào? |
| Phân quyền | Danh tính này được thực hiện thao tác nào trên tài nguyên nào? |
| Điều kiện | Quyền có phụ thuộc môi trường, thời hạn, phạm vi tổ chức hoặc mục đích không? |
| Kiểm toán | Có bằng chứng để giải thích ai đã làm gì, vào lúc nào và theo quyền nào không? |

Đăng nhập thành công không có nghĩa là được phép đọc mọi bảng. Có quyền đọc bảng không có nghĩa là được sửa bảng, tạo bản sao, xuất tệp hoặc cấp lại quyền cho người khác.

## 3. Khảo sát theo luồng dữ liệu đầu cuối

Một sơ đồ đơn giản giúp tránh chỉ kiểm tra nơi lưu chính:

```mermaid
flowchart LR
    A[(Nguồn nghiệp vụ)] --> B[Tiếp nhận theo lô hoặc liên tục]
    B --> C[(Vùng dữ liệu nguồn)]
    C --> D[Biến đổi và kiểm tra]
    D --> E[(Warehouse hoặc lakehouse)]
    E --> F[Bảng phục vụ và báo cáo]
    E --> G[Dữ liệu cho học máy]
    F --> H[Tệp xuất hoặc hệ thống nhận]
    B --> I[Nhật ký và dữ liệu lỗi]
    D --> I
    E --> J[Snapshot, bản sao và sao lưu]
```

Mỗi mũi tên cần được khảo sát như một lần chuyển giao dữ liệu. Với từng điểm lưu hoặc xử lý, xác định:

1. Những trường nào đi qua và giữ nguyên hay đã biến đổi?
2. Danh tính nào có quyền đọc, ghi, xóa, cấp quyền hoặc xuất dữ liệu?
3. Dữ liệu nằm ở môi trường và vị trí nào?
4. Có bản sao tạm, bản cache hoặc lịch sử phiên bản không?
5. Mục đích và thời hạn lưu là gì?
6. Khi có thay đổi quyền hoặc yêu cầu xóa, điểm này xử lý thế nào?

Một nhãn “vùng an toàn” trên sơ đồ chưa đủ. Cần biết ranh giới được thực thi ở lớp lưu trữ, engine truy vấn, ứng dụng hay nhiều lớp kết hợp.

## 4. Lập danh mục dữ liệu và mục đích sử dụng

### 4.1. Danh mục tối thiểu

Với mỗi tập dữ liệu hoặc nhóm trường quan trọng, nên ghi:

| Thuộc tính | Nội dung cần làm rõ |
|---|---|
| Tên, grain và khóa | Mỗi dòng đại diện cho ai hoặc điều gì? |
| Nguồn có thẩm quyền | Hệ thống nào tạo và chịu trách nhiệm về dữ kiện? |
| Chủ sở hữu nghiệp vụ | Ai xác định mục đích và ý nghĩa sử dụng? |
| Đơn vị vận hành | Ai xây, chạy và sửa pipeline? |
| Nhóm dữ liệu | Nhận dạng, liên hệ, giao dịch, vị trí, hành vi hoặc loại khác |
| Mục đích sử dụng | Báo cáo, đối soát, vận hành, học máy hoặc mục đích cụ thể khác |
| Đối tượng sử dụng | Nhóm người và dịch vụ nào cần dữ liệu? |
| Phạm vi lưu trữ | Nguồn, vùng tiếp nhận, bảng, tệp, snapshot, cache, nhật ký |
| Thời hạn lưu và xóa | Quy tắc bắt đầu tính thời hạn, ngoại lệ và cách kiểm tra |
| Chia sẻ | Có bên nhận ngoài phạm vi hiện tại không, nhận trường nào và bằng cách nào? |

Không cần khảo sát mọi cột với cùng mức chi tiết ngay từ đầu. Có thể ưu tiên các nguồn chứa dữ liệu về cá nhân, dữ liệu tài chính, thông tin truy cập hoặc bí mật kinh doanh, rồi mở rộng theo rủi ro và mục tiêu nền tảng.

### 4.2. Nhận dạng trực tiếp và khả năng liên kết

Email, số điện thoại hoặc số định danh có thể trực tiếp gắn với một cá nhân. Một mã nội bộ có vẻ không nói lên điều gì vẫn có thể liên kết được với cá nhân nếu người dùng có bảng tra cứu hoặc dữ liệu bổ sung.

Các trường như thời gian, khu vực, tuổi, thiết bị và hành vi cũng cần xem xét trong bối cảnh kết hợp. Loại bỏ tên không tự bảo đảm một tập dữ liệu không còn khả năng nhận dạng.

Ví dụ, một tập có vị trí rất chi tiết và thời gian di chuyển có thể trở nên nhạy cảm dù không chứa tên. Ngược lại, một mã sản phẩm công khai có thể không cần cùng loại kiểm soát với số điện thoại. Phân loại cần dựa trên nội dung và khả năng sử dụng thực tế, không chỉ dựa vào tên cột.

### 4.3. Phân loại phải dẫn đến hành động

Một chính sách nội bộ có thể sử dụng các mức như công khai, nội bộ, hạn chế và đặc biệt hạn chế. Đây chỉ là ví dụ; tổ chức cần chọn định nghĩa phù hợp.

Với mỗi mức, phải chỉ rõ hệ quả:

- Có được đưa vào môi trường phát triển không?
- Có được xuất thành tệp không?
- Có cần che một số trường trước khi công bố không?
- Ai được phê duyệt quyền và trong bao lâu?
- Có cần hạn chế vị trí lưu, thời hạn hoặc cơ chế chia sẻ không?
- Các sự kiện truy cập nào phải ghi nhận?

Gắn nhãn `sensitive=true` mà không thay đổi quyền, cách ghi log hoặc quy trình sử dụng chỉ tạo thêm metadata; nó chưa tự bảo vệ dữ liệu.

## 5. Khảo sát quyền theo chủ thể, tài nguyên và thao tác

### 5.1. Bao gồm cả con người và danh tính máy

Các chủ thể thường gặp:

- Người phân tích, kỹ sư dữ liệu, nhà khoa học dữ liệu.
- Người vận hành, quản trị nền tảng và người hỗ trợ sự cố.
- Tài khoản tiếp nhận từ nguồn.
- Tài khoản chạy biến đổi dbt hoặc Spark.
- Tài khoản bộ điều phối.
- Tài khoản dashboard, API hoặc tác vụ xuất dữ liệu.
- Dịch vụ kiểm tra chất lượng và công cụ lập danh mục.

Dùng một tài khoản chung cho tất cả pipeline làm việc phân định trách nhiệm và thu hồi quyền khó hơn. Nên xác định danh tính theo ranh giới công việc đủ rõ để áp dụng quyền tối thiểu và lần được hoạt động, nhưng không tạo quá nhiều tài khoản đến mức không quản lý nổi.

### 5.2. Quyền tối thiểu là đủ để hoàn thành nhiệm vụ

Ví dụ, tài khoản tiếp nhận có thể cần đọc một tập bảng nguồn và ghi vào lớp tiếp nhận. Nó không tự cần quyền sửa schema nguồn, đọc toàn bộ dữ liệu nhân sự hoặc cấp quyền cho người khác.

Tài khoản biến đổi có thể cần đọc lớp tiếp nhận, tạo bảng trong schema đích và cập nhật một số bảng đã định danh. Nếu công cụ cần tạo bảng tạm hoặc thay thế bảng, phải khảo sát các thao tác đó cụ thể. Tránh cấp quyền quản trị rộng chỉ để vượt qua một lỗi thiếu quyền chưa được tìm hiểu.

Một quyền được coi là tối thiểu khi gắn với nhiệm vụ thực tế và được kiểm tra lại, không phải khi có tên vai trò trông có vẻ hạn chế.

### 5.3. Ma trận quyền mẫu

Giả sử các tài nguyên sau thuộc một nền tảng thực hành giả định:

| Chủ thể | Dữ liệu tiếp nhận hạn chế | Bảng giao dịch đã chọn trường | Báo cáo tổng hợp | Ghi đầu ra | Xuất tệp |
|---|---|---|---|---|---|
| Tài khoản tiếp nhận | Ghi đúng vùng phụ trách; không cần đọc lại nếu thiết kế không yêu cầu | Không | Không | Vùng tiếp nhận được giao | Không |
| Tài khoản biến đổi | Đọc các tập đầu vào được giao | Đọc/ghi schema được giao | Tạo hoặc cập nhật theo pipeline | Các bảng đích được giao | Không theo mặc định |
| Nhóm phân tích kinh doanh | Không | Đọc các hàng/cột được phép | Đọc | Không | Theo quyền và phạm vi được quy định riêng |
| Người vận hành | Metadata và nhật ký đã kiểm soát | Không mặc định | Theo nhiệm vụ | Theo quy trình vận hành | Không mặc định |
| Tài khoản xuất đối tác | Không | Chỉ đọc tập đầu ra đã duyệt | Theo hợp đồng nhận | Vị trí chuyển giao đã định danh | Chỉ gói dữ liệu và nơi nhận đã duyệt |

Đây là một ví dụ thiết kế, không phải ma trận áp dụng tự động. Một số nền tảng không tách được chính xác các thao tác như trong bảng; khi đó phải ghi rõ khả năng thật sự và kiểm soát bổ sung cần thiết.

### 5.4. RBAC, ABAC và giới hạn hàng/cột

**RBAC — Role-Based Access Control** gán quyền theo vai trò, chẳng hạn nhóm phân tích khu vực. **ABAC — Attribute-Based Access Control** dùng các thuộc tính và điều kiện, chẳng hạn khu vực của người dùng, nhãn dữ liệu hoặc môi trường.

Hai cách có thể kết hợp. Một người thuộc vai trò phân tích chỉ được đọc các dòng của khu vực phụ trách và không được thấy số điện thoại đầy đủ.

Cần khảo sát:

- Quyền lọc hàng được áp dụng tại đâu và danh tính người dùng có được truyền đúng không?
- Che cột áp dụng cho truy vấn tương tác, bảng sao chép, tác vụ nền và tệp xuất thế nào?
- Quyền trên view có thực sự ngăn đọc bảng gốc không?
- Ai có thể sửa chính sách hoặc tạo một bản sao ít hạn chế hơn?
- Khi một người đổi nhóm, quyền cũ được thu hồi ở những hệ thống nào?

Một dashboard dùng chung tài khoản dịch vụ có thể không tự áp dụng chính sách theo người đang xem. Cần biết dashboard thực thi quyền riêng, truyền danh tính hay chỉ truy vấn bằng một danh tính chung.

## 6. Kiểm soát dữ liệu trước và sau khi nạp

### 6.1. Không thu thập nếu không cần

Giảm dữ liệu ngay từ phạm vi thu thập có thể đơn giản hóa bảo vệ và xóa. Nếu báo cáo chỉ cần khu vực giao hàng, không nên mặc định phải lấy địa chỉ chi tiết và số điện thoại.

Tuy nhiên, việc loại trường sớm có thể ảnh hưởng đối soát hoặc xử lý lại. Cần chọn tập trường tối thiểu đủ cho mục đích đã thống nhất, có khóa đối chiếu phù hợp, thay vì xóa ngẫu nhiên để bảng trông ít nhạy cảm hơn.

### 6.2. ETL, ELT và ranh giới được phép

Nếu một trường không được phép xuất hiện ở vùng phân tích, nạp nguyên bản vào đó rồi che trong một view là quá muộn đối với yêu cầu này. Cần biến đổi hoặc loại bỏ trước ranh giới đã xác định.

Ngược lại, nếu được phép lưu dữ liệu gốc trong một vùng hạn chế để đối soát và tái xử lý, kiến trúc có thể nạp trước rồi tạo các bảng giảm trường cho người dùng. Khi đó, quyền ở vùng gốc, dữ liệu tạm và tài khoản biến đổi phải phản ánh mức hạn chế.

Lựa chọn ETL hay ELT vì vậy phụ thuộc một phần vào vị trí dữ liệu được phép tồn tại, không chỉ vào hiệu năng hoặc sự tiện lợi khi viết SQL.

### 6.3. Dữ liệu dẫn xuất vẫn cần phân loại

Một bảng doanh thu tổng hợp có thể ít nhạy cảm hơn bảng giao dịch, nhưng không tự trở thành công khai. Nó có thể tiết lộ thông tin kinh doanh hoặc chứa các nhóm quá nhỏ để bảo vệ danh tính trong bối cảnh cụ thể.

Một tập đặc trưng học máy có thể giữ mã cá nhân, lịch sử hành vi và khả năng liên kết về nguồn. Thay tên cột thành `feature_1` không làm mất ý nghĩa hoặc rủi ro của dữ liệu.

Cần xem xét phân loại sau từng phép biến đổi. Nhãn nguồn có thể được kế thừa để tránh bỏ sót, nhưng việc hạ mức hạn chế cần căn cứ và quy trình rõ ràng.

## 7. Che dữ liệu, thay thế định danh và mã hóa

### 7.1. Các cơ chế phục vụ các mục đích khác nhau

| Cơ chế | Mục đích thường gặp | Giới hạn cần hiểu |
|---|---|---|
| Che khi hiển thị | Chỉ cho thấy một phần hoặc giá trị thay thế tùy quyền | Dữ liệu gốc có thể vẫn nằm trong bảng hoặc bản sao |
| Thay thế bằng token | Dùng mã thay thế; ánh xạ được quản lý riêng khi cần | Quyền vào nơi ánh xạ hoặc khả năng liên kết vẫn quan trọng |
| Biến đổi định danh để liên kết | Giữ khả năng nối giữa những tập được phép | Không tự tạo ra dữ liệu ẩn danh; có thể còn khả năng nhận dạng |
| Mã hóa khi truyền | Bảo vệ đường truyền giữa các thành phần | Không hạn chế người dùng đã được quyền đọc tại đích |
| Mã hóa khi lưu | Bảo vệ dữ liệu lưu trữ theo mô hình khóa của hệ thống | Không thay thế quyền truy vấn hoặc kiểm soát ứng dụng |
| Tổng hợp hoặc giảm độ chi tiết | Giảm lượng chi tiết được chia sẻ | Nhóm nhỏ hoặc dữ liệu phụ trợ vẫn có thể tạo rủi ro liên kết |

Không nên gọi một tập dữ liệu là ẩn danh chỉ vì đã bỏ tên hoặc băm email. Email và số điện thoại có không gian giá trị có thể đoán hoặc liên kết; giá trị biến đổi ổn định cũng có thể cho phép theo dõi cùng một cá nhân qua nhiều tập dữ liệu.

Nếu cần tuyên bố dữ liệu đã ẩn danh cho một mục đích chia sẻ, cần đánh giá khả năng nhận dạng lại trong bối cảnh và áp dụng quy trình có thẩm quyền tương ứng. Bài thực hành nên dùng dữ liệu tổng hợp khi không cần thông tin thật.

### 7.2. Khảo sát quản lý khóa và bí mật

Đối với mã hóa và thông tin truy cập, cần biết:

- Ai quản lý khóa, token và tài khoản dịch vụ?
- Pipeline lấy thông tin truy cập bằng cơ chế nào?
- Có phân tách giữa môi trường phát triển, thử nghiệm và vận hành không?
- Khi luân chuyển hoặc thu hồi bí mật, những tác vụ nào cần cập nhật?
- Nhật ký có vô tình in chuỗi kết nối hoặc giá trị bí mật không?
- Sao lưu khóa và quyền khôi phục được quản lý ra sao?

Không lưu mật khẩu trong mô hình SQL, notebook, mã pipeline hoặc cấu hình mẫu được chia sẻ. Một bí mật bị xóa khỏi phiên bản code hiện tại vẫn có thể còn trong lịch sử hoặc nhật ký; cách xử lý cần bao gồm thu hồi hoặc thay thế theo tình huống.

## 8. Những nơi dữ liệu thường bị bỏ quên

### 8.1. Nhật ký, dữ liệu lỗi và kết quả kiểm tra

Một phép kiểm tra chất lượng có thể ghi ra bản ghi vi phạm. Nếu bản ghi đó có email hoặc định danh, kho kết quả kiểm tra cũng trở thành nơi lưu dữ liệu cần bảo vệ.

Với dbt, Spark hoặc bộ điều phối, cần khảo sát các thành phần thực sự được cấu hình: thông điệp lỗi, tham số tác vụ, query history, tệp biên dịch, bảng ghi bản ghi lỗi và nhật ký hệ thống. Không mặc định chúng luôn chứa dữ liệu nhạy cảm; cũng không mặc định chúng không chứa gì cần bảo vệ.

Nhật ký thường chỉ cần định danh lần chạy, tên nguồn, số lượng, mã lỗi và định danh đối chiếu phù hợp. Chỉ lưu payload chi tiết khi có mục đích, quyền và thời hạn rõ ràng.

### 8.2. Tệp tạm, cache và dữ liệu spill

Phép nối hoặc sắp xếp lớn có thể tạo dữ liệu tạm trên môi trường xử lý. Notebook có thể lưu kết quả hiển thị trong tệp. Dashboard hoặc ứng dụng có thể cache đầu ra.

Yêu cầu cần bao phủ nơi dữ liệu tạm tồn tại, thời gian dọn dẹp và ai có thể đọc. Việc xóa bảng chính không bảo đảm mọi đầu ra phát sinh đã được xóa.

### 8.3. Môi trường phát triển và kiểm thử

Sao chép cơ sở dữ liệu vận hành sang máy cá nhân có thể tạo một ranh giới mới với quyền và kiểm soát khác. Hãy khảo sát có thật sự cần dữ liệu thật không, trường nào cần giữ, ai được tiếp cận và bản sao được xóa khi nào.

Dữ liệu tổng hợp nên là lựa chọn thực hành thông thường khi nó đáp ứng mục tiêu kiểm tra. Nếu cần dùng dữ liệu đã biến đổi từ nguồn thật, cần đánh giá cơ chế và quyền sử dụng cụ thể; gọi là “đã che” chưa đủ để kết luận mọi rủi ro đã hết.

### 8.4. Bản sao, snapshot và lịch sử bảng

Warehouse hoặc lakehouse có thể giữ phiên bản cũ, snapshot, bản clone hoặc dữ liệu phục vụ khôi phục. Chính sách xóa trên trạng thái hiện tại không tự giải thích vòng đời của các bản lịch sử.

Cần biết engine và lớp lưu trữ thực sự hỗ trợ gì, thời hạn lịch sử và bảo vệ khôi phục ra sao. Thay đổi thời hạn để đáp ứng một yêu cầu xóa cũng có thể ảnh hưởng khả năng phục hồi; các bên phải thống nhất đánh đổi trước khi vận hành.

## 9. Lưu giữ, xóa và giới hạn tái xuất hiện

### 9.1. Thời hạn lưu cần có điểm bắt đầu

“Giữ dữ liệu 90 ngày” còn thiếu thông tin:

- Tính từ thời điểm sự kiện, tiếp nhận, kết thúc giao dịch hay hết quan hệ nghiệp vụ?
- Xóa trường, xóa bản ghi hay xóa toàn bộ phân vùng?
- Áp dụng cho nguồn gốc, dữ liệu chuẩn hóa, bảng tổng hợp, nhật ký và bản sao thế nào?
- Có ngoại lệ lưu giữ nào và ai có quyền quyết định?
- Bằng chứng hoàn tất và hạn xử lý là gì?

Không tự đặt thời hạn từ khả năng lưu trữ hoặc một con số quen thuộc. Thời hạn cần phù hợp mục đích, chính sách và nghĩa vụ áp dụng đã được xác định cho tổ chức.

### 9.2. Dùng lineage để xác định phạm vi xóa

Một định danh có thể xuất hiện trong bảng tiếp nhận, bảng chiều, bảng sự kiện, tập đặc trưng và tệp xuất. Để thực thi thay đổi hoặc xóa, cần theo được các đầu ra liên quan và những bản sao do bên nhận quản lý.

Không phải mọi bảng tổng hợp đều phải được xử lý giống nhau; điều này phụ thuộc nội dung còn lại, khả năng liên kết và yêu cầu áp dụng. Quyết định đó cần được ghi nhận, thay vì suy ra từ việc bảng có chữ “aggregate”.

### 9.3. Tránh đưa dữ liệu đã xóa trở lại khi backfill

Một pipeline có thể xóa đúng ở bảng phục vụ rồi vô tình tạo lại dữ liệu từ vùng gốc hoặc bản sao lưu. Vì vậy, yêu cầu phải mô tả cách backfill và khôi phục tôn trọng các quyết định xóa còn hiệu lực.

Một thiết kế có thể cần thông tin tối thiểu để chặn tái nhập, được quản lý với mục đích và thời hạn riêng. Cần cân nhắc cẩn thận: dữ liệu dùng để thực thi xóa cũng có thể là thông tin cần bảo vệ, không phải một danh sách được phép chia sẻ rộng.

Sao lưu không nhất thiết được sửa từng bản ghi ngay theo cùng cách với bảng đang hoạt động. Tuy nhiên, phải có chính sách vòng đời và quy trình khi khôi phục để dữ liệu không quay lại trạng thái sử dụng trái với yêu cầu đã thống nhất.

## 10. Chia sẻ và xuất dữ liệu là một ranh giới riêng

Một truy vấn có quyền đọc không tự đồng nghĩa được phép gửi kết quả đi nơi khác. Với tác vụ xuất, cần xác định:

- Bên nhận, mục đích và người chịu trách nhiệm.
- Trường, hàng, thời gian và mức độ chi tiết được phép.
- Định dạng, kênh chuyển, vị trí nhận và cơ chế xác thực.
- Cách bảo vệ tệp, thời hạn truy cập và thời hạn lưu.
- Việc bên nhận được phép tạo bản sao hoặc chia sẻ tiếp hay không.
- Cách thay đổi, thu hồi hoặc thông báo điều chỉnh dữ liệu đã giao.

Có thể cung cấp một bảng hoặc view chuyên cho việc xuất thay vì để tác vụ chọn trực tiếp từ dữ liệu gốc. Nhưng cần kiểm tra quyền vào nguồn, nơi ghi tệp và trạng thái tệp trung gian; đặt tên `approved_export` chưa chứng minh nội dung đã được kiểm soát.

Khi công cụ cho phép tải xuống dữ liệu qua giao diện, chính sách chỉ nằm trong tác vụ xuất tự động có thể không bao phủ con đường đó. Phạm vi khảo sát phải phản ánh những cách sử dụng được hệ thống hỗ trợ thực tế.

## 11. Tình huống xuyên suốt: nền tảng phân tích đơn hàng

Đây là tình huống học tập giả định, không sử dụng dữ liệu cá nhân thật.

### 11.1. Dữ liệu và mục đích

Nguồn có:

```text
customers(customer_id, full_name, email, phone, region)
orders(order_id, customer_id, order_date, amount_vnd, status)
```

Các nhu cầu đã được thống nhất cho bài tập:

1. Nhóm phân tích theo khu vực cần doanh thu và số đơn của khu vực mình, có thể xem chi tiết đơn nhưng không cần tên, email hoặc số điện thoại.
2. Nhóm chăm sóc khách hàng cần thông tin liên hệ cho những đơn thuộc phạm vi công việc được giao, thông qua hệ thống phục vụ riêng.
3. Tài khoản pipeline cần liên kết đơn với khu vực khách hàng để tạo bảng phân tích.
4. Môi trường thực hành phát triển chỉ dùng dữ liệu tổng hợp.
5. Một đối tác chỉ nhận số liệu tổng hợp theo ngày và khu vực, không nhận mã khách hoặc mã đơn.

Những điều kiện này chưa quy định rằng bảng tổng hợp được công khai. Nó vẫn là dữ liệu chia sẻ cho một đối tác và mục đích cụ thể.

### 11.2. Phác thảo đầu ra

```text
Vùng nguồn hạn chế:
- customers_source: có các trường theo hợp đồng tiếp nhận được phép
- orders_source: có đơn hàng và metadata tiếp nhận

Bảng phân tích chi tiết:
- order_id, customer_key_for_analytics, order_date, region, amount_vnd, status

Đầu ra đối tác:
- order_date, region, order_count, total_amount_vnd
```

`customer_key_for_analytics` là một khóa phục vụ liên kết được quản lý theo chính sách của bài tập. Nó không tự làm bảng chi tiết trở thành dữ liệu ẩn danh. Nếu nhu cầu phân tích không cần theo khách, nên xem lại việc đưa khóa đó vào đầu ra.

### 11.3. Các yêu cầu cần ghi

| Mã | Yêu cầu cụ thể | Bằng chứng nghiệm thu |
|---|---|---|
| SEC-01 | Tài khoản phân tích không được đọc vùng nguồn có thông tin liên hệ | Thử truy vấn được phép và bị từ chối bằng tài khoản kiểm thử tương ứng |
| SEC-02 | Người phân tích chỉ đọc được đơn thuộc khu vực được giao | Bộ dữ liệu tổng hợp có nhiều khu vực; so sánh tập dòng trả về |
| SEC-03 | Tài khoản tiếp nhận không có quyền sửa dữ liệu nguồn | Kiểm tra quyền hiệu lực và một thao tác kiểm thử không gây thay đổi ngoài phạm vi |
| PRI-01 | Bảng phân tích không có tên, email hoặc số điện thoại | Kiểm tra schema và nội dung của những đầu ra được định danh |
| PRI-02 | Bảng đối tác không có khóa khách hoặc đơn | Kiểm tra schema và gói dữ liệu thực sự được xuất |
| DEV-01 | Phát triển chỉ dùng dữ liệu tổng hợp | Kiểm tra nguồn tạo bộ dữ liệu và cấu hình môi trường |
| OPS-01 | Log không chứa thông tin liên hệ hoặc bí mật | Chạy các ca thành công/lỗi bằng giá trị đánh dấu tổng hợp rồi kiểm tra log |
| GOV-01 | Quyền có chủ sở hữu, phạm vi và quy trình thu hồi | Hồ sơ cấp quyền và diễn tập đổi khu vực hoặc thu hồi danh tính kiểm thử |

Không dùng kiểm thử phủ định để sửa hoặc xóa dữ liệu thật. Dùng tài nguyên và danh tính thực hành đã xác định, hoặc kiểm tra chính sách hiệu lực cùng phương thức không gây tác động phù hợp với nền tảng.

### 11.4. Những câu hỏi còn cần làm rõ

- Khu vực là khu vực hiện tại của khách hay khu vực tại thời điểm đặt hàng?
- Có được phân tích cùng một khách qua nhiều khu vực không?
- Ai quản lý ánh xạ khóa và có trường hợp nào được tra ngược?
- Các hàng tổng hợp có nhóm quá nhỏ cần xử lý riêng không, và tiêu chí do ai xác định?
- Đối tác giữ dữ liệu bao lâu, có nhận bản sửa và cách thu hồi quyền thế nào?
- Khi một người chuyển khu vực, quyền cũ hết hiệu lực trong khoảng thời gian nào?
- Khi có yêu cầu xóa hợp lệ, những bảng và tệp nào phải được xử lý theo chính sách?

Các câu hỏi này có thể thay đổi mô hình dữ liệu, lịch sử cần lưu và cách phân quyền. Không nên đợi đến khi pipeline hoàn tất mới hỏi.

## 12. Quy trình khảo sát và bàn giao yêu cầu

### 12.1. Bước 1: mô tả mục đích và quyết định cần hỗ trợ

Làm việc với chủ sở hữu nghiệp vụ để hiểu đầu ra, nhóm người dùng và mục đích. Hỏi trường nào thật sự cần và trường nào chỉ được lấy vì nguồn sẵn có.

### 12.2. Bước 2: lập bản đồ dữ liệu và bản sao

Vẽ đường đi từ nguồn đến người dùng hoặc bên nhận. Bao gồm xử lý tạm, công cụ kiểm tra, notebook, log, cache, sao lưu và phát triển. Đánh dấu ranh giới giữa môi trường hoặc đơn vị vận hành.

### 12.3. Bước 3: lập ma trận quyền hiệu lực

Ghi quyền hiện tại và quyền mong muốn cho người, dịch vụ, nhóm và vai trò. Xem cả quyền kế thừa, quyền quản trị và quyền có thể cấp lại. Một bảng cấp quyền đơn lẻ có thể không phản ánh toàn bộ quyền hiệu lực.

### 12.4. Bước 4: chốt vòng đời và chia sẻ

Ghi thời hạn lưu, điểm bắt đầu tính, cách xử lý xóa, bản sao lịch sử và khôi phục. Với bên nhận, ghi phạm vi, trách nhiệm, kênh chuyển và điều kiện chấm dứt sử dụng.

### 12.5. Bước 5: chuyển thành yêu cầu và bằng chứng

Mỗi yêu cầu nên có mã, tài nguyên, chủ thể, thao tác, điều kiện, chủ sở hữu, cách kiểm tra và trạng thái còn thiếu. Những yêu cầu chưa được giải quyết phải được thể hiện như điểm cần quyết định, không để ngầm trong code.

### 12.6. Bước 6: gắn vào quy trình thay đổi

Khi thêm cột, nguồn, người dùng hoặc tệp xuất, cần xem lại yêu cầu liên quan. Trong DataOps, việc kiểm tra schema đầu ra, cấu hình quyền và khả năng log lộ dữ liệu có thể trở thành một phần kiểm tra thay đổi phù hợp.

Lineage và catalog hỗ trợ phát hiện phạm vi ảnh hưởng, nhưng không tự xác định chính sách. Công cụ có thể cho biết một cột đi tới đâu; con người có trách nhiệm vẫn phải quyết định nó được phép đi tới đâu.

## 13. Mẫu ghi nhận yêu cầu ngắn

```text
Mã yêu cầu:
Mục đích nghiệp vụ:
Tập dữ liệu, grain, trường và phân loại:
Nguồn, vùng lưu, môi trường và vị trí:

Chủ thể và thao tác:
- Ai hoặc tài khoản dịch vụ nào?
- Đọc, ghi, xóa, xuất, sửa schema, cấp quyền?
- Phạm vi hàng/cột và điều kiện theo thời gian/môi trường?

Giảm dữ liệu và bảo vệ:
- Trường không thu thập hoặc không công bố
- Cơ chế che/thay thế/mã hóa theo nhu cầu
- Chủ sở hữu khóa, cấu hình và bí mật

Vòng đời:
- Mốc bắt đầu, thời hạn, ngoại lệ
- Xóa, dữ liệu lịch sử, sao lưu, khôi phục và backfill

Chia sẻ:
- Bên nhận, mục đích, phạm vi, kênh và thời hạn

Vận hành:
- Nhật ký và bằng chứng truy cập
- Cấp, xem lại, thu hồi và quyền khẩn cấp nếu có
- Chủ sở hữu xử lý sự cố và thay đổi

Nghiệm thu:
- Ca được phép và ca phải bị từ chối
- Dữ liệu tổng hợp, bằng chứng và giới hạn kiểm tra
- Điểm còn cần quyết định
```

Quyền khẩn cấp, nếu tổ chức cần, phải có phạm vi, thời hạn, người chịu trách nhiệm và cách xem lại sau sử dụng. Nó không nên trở thành một tài khoản dùng chung thường xuyên để bỏ qua quy trình cấp quyền.

## 14. Bài tập tự kiểm tra

Các tình huống dưới đây độc lập và dùng dữ kiện học tập.

### Bài 1: View che cột có đủ không?

Một nhóm tạo view không có email cho người phân tích. Người phân tích vẫn có quyền đọc bảng gốc chứa email và có thể tải dữ liệu thành tệp.

Hãy chỉ ra yêu cầu nào chưa được thực thi và những quyền hoặc đường sử dụng nào cần được khảo sát lại.

### Bài 2: Mã hóa có thay quyền không?

Một warehouse mã hóa dữ liệu khi lưu. Tài khoản dashboard được cấp quyền đọc mọi bảng khách hàng, dù dashboard chỉ cần doanh thu theo khu vực.

Mã hóa đã giải quyết vấn đề gì trong phạm vi cơ chế đó? Vấn đề quyền tối thiểu nào vẫn tồn tại? Đề xuất đầu ra và phạm vi quyền phù hợp hơn cho dashboard.

### Bài 3: Xóa rồi dữ liệu quay lại

Một mã khách đã được xử lý xóa khỏi bảng phục vụ theo yêu cầu hợp lệ của tình huống. Tuần sau, một backfill đọc tệp gốc cũ và tạo lại bản ghi đó.

Khảo sát ban đầu đã thiếu những điểm nào về vòng đời, lineage và xử lý lại? Cần nghiệm thu lại loại tình huống nào?

### Bài 4: Kiểm tra chất lượng cũng tạo bản sao

Một tác vụ kiểm tra dữ liệu ghi toàn bộ bản ghi lỗi, gồm số điện thoại, vào một bảng mà mọi kỹ sư đều có thể đọc. Bảng nguồn chỉ cho một nhóm nhỏ truy cập.

Hãy giải thích vì sao đây là thay đổi ranh giới dữ liệu. Đề xuất những yêu cầu về nội dung, quyền, thời hạn và truy vết cho bảng kết quả kiểm tra.

## 15. Gợi ý tự đối chiếu

**Bài 1:** View chỉ giới hạn một cách truy vấn, trong khi quyền vào bảng gốc vẫn cho phép tiếp cận email. Cần xem quyền hiệu lực trên bảng, schema, vai trò kế thừa và các khả năng tạo bản sao hoặc xuất. Nghiệm thu phải dùng danh tính người phân tích để chứng minh cả đường được phép lẫn đường bị từ chối theo chính sách đã xác định.

**Bài 2:** Mã hóa khi lưu bảo vệ dữ liệu lưu trữ theo cơ chế và quản lý khóa tương ứng; nó không thu hẹp quyền truy vấn của tài khoản đã được phép đọc. Dashboard nên đọc một bảng hoặc view đúng mục đích, với các hàng/cột và thao tác cần thiết. Cần khảo sát thêm danh tính người xem và việc cache hoặc tải xuống nếu chúng thuộc phạm vi sử dụng.

**Bài 3:** Thiếu phạm vi xóa ở các bản nguồn/lịch sử hoặc thiếu quy tắc ngăn tái tạo khi backfill và khôi phục. Cần biết những bản sao nào được giữ theo chính sách, cơ chế nào tiếp tục thực thi quyết định xóa và cách đối chiếu sau xử lý lại. Ca nghiệm thu cần bao gồm xóa rồi chạy backfill hoặc khôi phục trong môi trường kiểm thử xác định.

**Bài 4:** Bản ghi lỗi là một bản sao của dữ liệu, không chỉ là metadata vận hành. Quyền đọc rộng hơn làm thay đổi đối tượng được tiếp cận. Có thể chỉ ghi mã lỗi, khóa đối chiếu phù hợp và thông tin tối thiểu; khi thật sự cần lưu chi tiết thì đặt vào vùng hạn chế với thời hạn, chủ sở hữu và cơ chế truy vết. Cũng cần biết tác vụ dọn dẹp có xử lý đúng bảng này không.

## 16. Ghi nhớ

Khảo sát bảo mật và quyền riêng tư phải theo dữ liệu đi từ nguồn đến mọi nơi được lưu, xử lý và chia sẻ. Câu trả lời cần cụ thể đến mục đích, chủ thể, thao tác, trường, hàng, môi trường và thời hạn.

Đối với kỹ thuật dữ liệu, các yêu cầu này tác động trực tiếp đến ranh giới ETL/ELT, cấu trúc warehouse và lakehouse, danh tính chạy dbt hoặc Spark, dữ liệu trong log, chính sách backfill và công bố đầu ra. Một thiết kế có thể kiểm chứng khi nó mô tả được cả việc ai làm được điều cần làm và vì sao những thao tác ngoài phạm vi bị giới hạn theo chính sách đã thống nhất.