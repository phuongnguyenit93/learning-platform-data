# Dữ liệu trong môi trường phát triển và kiểm thử

Một bản sao cơ sở dữ liệu production có thể giúp tái hiện lỗi nhanh, nhưng cũng có thể đưa hàng nghìn hồ sơ khách hàng vào laptop lập trình viên, môi trường staging, kho sao lưu hoặc tệp đính kèm của hệ thống CI. Từ thời điểm đó, dữ liệu cá nhân tồn tại ở nhiều nơi hơn, được truy cập bởi những nhóm người khác và có thể không còn tuân theo cùng quy tắc lưu giữ, xóa và giám sát như hệ thống gốc.

Trong chương **Khám phá và lập bản đồ dữ liệu**, bài học này tập trung vào việc tìm, phân loại và kiểm soát dữ liệu trong **môi trường phát triển, kiểm thử và các môi trường phi production**. Đây là một phần của module **SECURITY_DATA_PROTECTION_PRIVACY**: bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, minh bạch và quyền của chủ thể dữ liệu đến *Privacy by Design*, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động.

Mục tiêu không phải khiến đội kỹ thuật không thể kiểm thử. Mục tiêu là **có dữ liệu đủ đại diện để kiểm chứng hệ thống, đồng thời giảm số người thật và thông tin thật bị đưa vào quy trình phát triển**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao môi trường phi production vẫn có thể chứa dữ liệu cá nhân và phát sinh nghĩa vụ quyền riêng tư.
2. Xác định những nơi dữ liệu có thể đi qua: máy phát triển, staging, QA, UAT, CI/CD, nhật ký, báo cáo lỗi, ảnh chụp, tệp kiểm thử, bản sao lưu và nhà cung cấp.
3. Lập bản đồ **nguồn, mục đích, loại dữ liệu, luồng chuyển, người nhận, bản sao, thời hạn và cách xóa** trong quy trình phát triển/kiểm thử.
4. Phân biệt dữ liệu giả lập (*synthetic*), dữ liệu đã che (*masked*), giả danh hóa (*pseudonymized*) và ẩn danh hóa (*anonymized*).
5. Chọn cách tạo bộ dữ liệu thử nghiệm đủ hữu ích, kiểm soát quyền truy cập và tránh đưa thông tin thật vào công cụ không được phép.
6. Xử lý trường hợp dữ liệu production đã xuất hiện ngoài dự kiến trong một môi trường phát triển.

## 2. Phạm vi: đâu là môi trường phát triển và kiểm thử?

**Production** là nơi hệ thống phục vụ hoạt động thực tế. **Non-production** (phi production) bao gồm các môi trường xây dựng, xác minh, trình diễn hoặc đánh giá chức năng trước và sau khi phát hành.

| Môi trường hoặc nơi lưu | Mục đích thông thường | Rủi ro quyền riêng tư điển hình |
| --- | --- | --- |
| Máy phát triển cá nhân | Viết mã, tái hiện lỗi, chạy dịch vụ local | Cơ sở dữ liệu copy, tệp cấu hình, ảnh chụp và nhật ký nằm trên thiết bị cá nhân. |
| Development dùng chung | Thử tích hợp sớm giữa các thành phần | Nhiều nhóm truy cập; cấu hình tạm thời hoặc dữ liệu chưa được rà soát. |
| QA/test | Kiểm thử chức năng, hồi quy, hiệu năng | Bộ dữ liệu kéo dài qua nhiều đợt kiểm thử hoặc bị đưa vào báo cáo kết quả. |
| Staging/pre-production | Kiểm tra cấu hình gần giống production | Có xu hướng sao chép dữ liệu thật để tạo tính đại diện. |
| UAT | Người dùng nghiệp vụ kiểm thử chấp nhận | Người kiểm thử ngoài đội kỹ thuật có thể xem dữ liệu cá nhân không cần thiết. |
| Môi trường tạm theo nhánh (*preview environment*) | Xem bản dựng ứng với mỗi thay đổi mã | Tạo nhiều bản sao ngắn hạn, quên xóa sau khi đóng nhánh. |
| CI/CD runner | Chạy kiểm thử và triển khai tự động | Log, ảnh chụp, kết quả test, cache và artifact lưu dữ liệu trong hệ thống pipeline. |
| Kho lỗi, ticket, chat, tài liệu | Phân tích và trao đổi lỗi | Payload, truy vấn, ảnh chụp chứa dữ liệu thật được chia sẻ rộng. |
| Công cụ quan sát và phân tích | Thu log, trace, crash dump, session replay | Ghi lại tiêu đề HTTP, ID, nội dung biểu mẫu hoặc thông tin người dùng. |
| Nhà cung cấp thử nghiệm | Test thiết bị, email/SMS, AI, bảo đảm chất lượng | Dữ liệu rời phạm vi kiểm soát trực tiếp của tổ chức; điều kiện sử dụng có thể khác. |

**Tên môi trường không quyết định loại dữ liệu.** Dù được gắn nhãn "dev", một bảng có mã người học liên kết được đến tài khoản thật vẫn có thể là dữ liệu cá nhân. Dù nhà cung cấp gọi dữ liệu là "test data", nguồn và khả năng nhận diện mới là điều cần đánh giá.

### 2.1. Vì sao non-production thường bị bỏ sót?

- Tài sản xuất hiện nhanh rồi biến mất: máy ảo tạm, container, môi trường preview, bản xuất phục vụ một lỗi.
- Dữ liệu được chuyển theo đường không chính thức: tệp CSV trong chat, ảnh chụp màn hình, ticket hoặc thư mục chia sẻ.
- Quyền xem môi trường kiểm thử có thể rộng hơn production vì mong muốn phát triển nhanh.
- Hệ thống nhật ký và báo cáo kiểm thử được quản lý bởi công cụ khác với cơ sở dữ liệu chính.
- Quy tắc xóa tài khoản và lịch lưu giữ thường chỉ được thiết kế cho production.
- Người phụ trách sản phẩm có thể không biết lập trình viên đã tạo một bản sao phục vụ sửa lỗi.

Điều này cho thấy **khám phá dữ liệu** và **lập bản đồ dữ liệu** phải bao gồm các luồng kỹ thuật, không chỉ biểu mẫu người dùng hoặc cơ sở dữ liệu nghiệp vụ.

## 3. Dữ liệu cá nhân xuất hiện trong non-production bằng những con đường nào?

### 3.1. Sao chép từ production

Cách phổ biến là lấy bản sao toàn bộ cơ sở dữ liệu hoặc một tập con để tái hiện lỗi. Nếu chứa thông tin liên quan đến cá nhân có thể xác định, bản sao thường vẫn cần được quản lý như dữ liệu cá nhân. Việc chuyển sang staging không làm mất đi mục đích ban đầu, trách nhiệm hoặc yêu cầu bảo vệ.

Một bản sao đôi khi bao gồm nhiều thông tin hơn lỗi thực sự cần: tài khoản, lịch sử hành vi, địa chỉ, dữ liệu thanh toán, phản hồi tự do, nhật ký xác thực hoặc dữ liệu của người khác được nhắc đến trong nội dung.

### 3.2. Hệ thống tự tạo thêm dữ liệu khi kiểm thử

Ngay cả khi bộ dữ liệu thử nghiệm ban đầu là giả, ứng dụng có thể ghi **địa chỉ IP, token, dấu vết thiết bị, mã tài khoản, thời điểm truy cập hoặc dữ liệu phiên** của nhân viên kiểm thử. Những thông tin mới này có thể liên quan đến người thật đang thực hiện kiểm thử.

Chẳng hạn, tài khoản giả \`student-demo-01\` có dữ liệu học tập giả, nhưng nhật ký đăng nhập lại gắn với laptop và tài khoản SSO của một nhân viên thật. Khi đó tập log vẫn cần được xem xét như dữ liệu có thể liên quan đến cá nhân.

### 3.3. Dữ liệu chảy qua công cụ phụ trợ

Ảnh chụp màn hình test, kết quả so sánh giao diện, báo cáo độ bao phủ, file \`HAR\`, crash dump, bản ghi truy vấn và artifact CI có thể chứa thông tin riêng tư. Vị trí lưu cuối cùng đôi khi là hệ thống ticket, kho artifact hoặc nền tảng giám sát của nhà cung cấp, không phải database thử nghiệm.

### 3.4. Tích hợp môi trường thật và giả

Một môi trường test có thể dùng tài khoản giả nhưng lại kết nối đến dịch vụ email, SMS, phân tích hoặc hỗ trợ khách hàng thật. Kết quả là dữ liệu kiểm thử có thể được gửi đến người thật, tạo hồ sơ mới ở nhà cung cấp hoặc tạo sự kiện trong hệ thống production.

**Cần phân biệt hai loại rủi ro:** dữ liệu thật bị mang sang môi trường test, và dữ liệu test bị gửi ra hệ thống/đối tượng thật. Kiểm soát tích hợp phải xét cả hai hướng.

## 4. Khám phá dữ liệu: cần tìm chính xác những gì?

*Data discovery* trong bối cảnh quyền riêng tư là quá trình tìm các nguồn dữ liệu, nhận diện loại thông tin liên quan đến con người, xác định người chịu trách nhiệm và những nơi dữ liệu được sao chép hoặc truy cập.

### 4.1. Kiểm kê theo tài sản và luồng

Một bản kiểm kê hữu ích cần trả lời:

| Trường cần ghi nhận | Câu hỏi | Ví dụ minh họa |
| --- | --- | --- |
| Tài sản | Dữ liệu nằm trong hệ thống hoặc tệp nào? | CSDL \`qa-learning\`, kho artifact CI, bộ fixture trong repository. |
| Môi trường | Production, dev, QA, staging, UAT hay preview? | QA dùng chung. |
| Nguồn | Dữ liệu bắt nguồn từ đâu? | Sinh giả, import từ production, nhập tay, nhận từ đối tác. |
| Mục đích | Vì sao dữ liệu cần hiện diện tại đây? | Kiểm thử logic tiếp tục bài học. |
| Chủ thể | Dữ liệu liên quan đến ai? | Người học, nhân viên kiểm thử, người được nhắc trong phản hồi. |
| Loại và mức nhạy cảm | Có định danh, hành vi, dữ liệu nhạy cảm hoặc suy luận không? | Mã tài khoản và lịch sử học. |
| Phương thức xử lý | Giả lập, che, giả danh, tổng hợp hay giữ nguyên? | Bộ dữ liệu được tạo mới bằng quy tắc kiểm thử. |
| Người truy cập | Nhóm nào có quyền và theo nhiệm vụ nào? | QA và hai kỹ sư phụ trách lỗi. |
| Luồng chuyển | Dữ liệu đi đâu và bên nào nhận? | QA → log → kho artifact CI. |
| Thời hạn | Từ sự kiện nào tính hạn và khi nào hết? | Khi kết thúc đợt kiểm thử theo chính sách đã duyệt. |
| Xóa/ẩn danh | Ai thực hiện và kiểm chứng phạm vi nào? | Xóa DB tạm, object lưu log, artifact và cache liên quan. |
| Đầu mối | Ai chịu trách nhiệm nghiệp vụ và kỹ thuật? | Chủ sản phẩm, QA lead, nhóm vận hành. |

Ghi "không có PII" mà không nêu cơ sở kiểm tra, nguồn và khả năng liên kết thường chưa đủ. Dữ liệu cá nhân có thể nằm trong cột tên chung như \`payload\`, \`comment\`, \`metadata\`, \`headers\` hoặc \`raw_event\`.

### 4.2. Cách tìm các nguồn bị bỏ quên

Trong phạm vi được phép, nhóm kiểm kê có thể kết hợp:

1. **Phỏng vấn người vận hành luồng dữ liệu:** hỏi cách họ tái hiện lỗi, xuất báo cáo, gửi tệp và tạo môi trường.
2. **Rà soát cấu hình và kiến trúc:** nhận diện database, bucket, cache, pipeline, hệ thống log, webhook và công cụ bên ngoài.
3. **Xem cấu trúc dữ liệu:** bảng, tên trường, schema API, loại tệp, định danh và các thuộc tính liên kết.
4. **Kiểm tra mẫu có kiểm soát:** đánh giá một lượng dữ liệu tối thiểu, che nội dung không cần thiết và hạn chế người được phép xem.
5. **Đối chiếu luồng thực tế:** xem job sao chép, nhiệm vụ đồng bộ, bản xuất của CI và luồng dữ liệu đến nhà cung cấp.
6. **Rà soát vòng đời:** tìm bản sao không còn chủ sở hữu, môi trường preview đã đóng nhánh, dữ liệu test cũ và kho backup.

Công cụ dò tìm tự động có thể hỗ trợ phát hiện email, số định danh và cấu trúc nhạy cảm. Tuy nhiên, nó có thể bỏ sót dữ liệu ngữ cảnh, mã định danh hoặc thông tin suy luận; cũng có thể nhận nhầm chuỗi dữ liệu vô hại. Cần **kết hợp kết quả quét với hiểu biết về nguồn và nghiệp vụ**.

### 4.3. Lập bản đồ dữ liệu, không chỉ liệt kê tên kho

*Data mapping* mô tả dữ liệu **đi từ đâu đến đâu, biến đổi thế nào và ai có thể nhận**. Với non-production, hãy vẽ cả các nhánh ít hiển nhiên:

~~~mermaid
flowchart LR
    P["Production<br/>(dữ liệu cá nhân thật)"] -->|"Yêu cầu xuất dữ liệu"| G{"Có cần dữ liệu thật?"}
    G -- "Không" --> S["Sinh dữ liệu giả<br/>theo kịch bản"]
    G -- "Có, ngoại lệ đã duyệt" --> M["Giảm dữ liệu, biến đổi,<br/>kiểm tra rủi ro"]
    S --> Q["Môi trường QA / staging"]
    M --> Q
    Q --> L["Log, trace, ảnh chụp"]
    Q --> A["CI artifact / báo cáo test"]
    Q --> V["Dịch vụ tích hợp / nhà cung cấp"]
    Q --> R["Xóa khi hết hạn"]
    L --> R
    A --> R
    V --> R
~~~

Sơ đồ là mô hình minh họa. Mỗi mũi tên cần có **điều kiện cho phép, người thực hiện, nơi lưu và cách kiểm soát**. Một bước "biến đổi" phải được kiểm chứng về hiệu quả giảm nhận diện; bản sao đã che một vài trường không mặc nhiên trở thành dữ liệu phi cá nhân.

## 5. Phân loại và đánh giá nguồn dữ liệu kiểm thử

### 5.1. Những nhóm nguồn thường gặp

| Nguồn dữ liệu | Khả năng chứa dữ liệu cá nhân | Lưu ý kiểm soát |
| --- | --- | --- |
| Dữ liệu **giả lập hoàn toàn** | Thường thấp nếu sinh độc lập với dữ liệu cá nhân thật. | Vẫn kiểm tra dữ liệu sinh ra không trùng định danh hoặc được gắn với người kiểm thử thật. |
| Fixture do lập trình viên viết | Phụ thuộc nguồn ví dụ. | Tránh sao chép nguyên payload lỗi, hồ sơ khách hàng hoặc token vào mã nguồn. |
| Dữ liệu công khai | Có thể là dữ liệu cá nhân nếu liên quan đến người có thể nhận diện. | Không coi "công khai" đồng nghĩa được tự do dùng trong mọi mục đích. |
| Dữ liệu từ production đã **che một phần** | Thường vẫn có thể nhận diện qua mã, liên kết, văn bản tự do, thuộc tính hiếm. | Đánh giá rủi ro tái nhận diện và các trường bị bỏ sót. |
| Dữ liệu **giả danh hóa** | Vẫn thường là dữ liệu cá nhân khi có khóa liên kết. | Bảo vệ khóa/ánh xạ và giới hạn phạm vi sử dụng. |
| Dữ liệu được **ẩn danh hóa hiệu quả** | Có thể là dữ liệu phi cá nhân theo bối cảnh đánh giá. | Cần kiểm tra khả năng nhận diện hợp lý, nguồn bổ trợ và thay đổi công nghệ. |
| Bản sao production nguyên trạng | Rủi ro cao vì có dữ liệu thật với phạm vi rộng. | Chỉ xem xét theo ngoại lệ có mục đích, căn cứ và kiểm soát phù hợp. |

**Dữ liệu synthetic** có thể được sinh từ quy tắc độc lập hoặc bằng mô hình học từ dữ liệu gốc. Nếu mô hình sinh học từ dữ liệu thật, cần đánh giá nguy cơ ghi nhớ hoặc tái tạo bản ghi cá nhân. Tên gọi "synthetic" **không tự động chứng minh** dữ liệu không thể liên hệ đến cá nhân.

### 5.2. Chọn nguồn theo mục tiêu kiểm thử

| Mục tiêu test | Phương án thường phù hợp | Điều phải xác minh |
| --- | --- | --- |
| Test xử lý biểu mẫu | Fixture giả có các giá trị hợp lệ/không hợp lệ. | Kiểm thử đủ ranh giới độ dài, định dạng, ký tự Unicode. |
| Test quyền truy cập | Tài khoản giả theo nhiều vai trò và phạm vi dữ liệu. | Quyền thực tế ở API, không chỉ giao diện. |
| Test phân trang hoặc hiệu năng | Sinh dữ liệu lớn theo phân bố cần thiết. | Dữ liệu giả có đủ quy mô và phân bố để phản ánh hành vi hệ thống. |
| Test báo cáo tổng hợp | Tập dữ liệu tổng hợp có nhóm nhỏ, nhóm lớn và ngoại lệ. | Test nguy cơ suy ra cá nhân và bộ lọc giao diện. |
| Tái hiện lỗi phụ thuộc dữ liệu cụ thể | Trước tiên mô phỏng cấu trúc gây lỗi bằng fixture tối thiểu. | Nếu buộc dùng dữ liệu thật, cần kiểm soát ngoại lệ và phạm vi. |
| UAT nghiệp vụ | Tình huống giả có ngữ nghĩa gần nghiệp vụ. | Không dùng hồ sơ của nhân viên/khách hàng thật làm ví dụ mặc định. |
| Thử xóa dữ liệu | Bản ghi giả phân bố trên DB, log, index, cache và backup giả lập. | Kiểm tra xóa trên các hệ thống có liên quan và tránh khôi phục lại. |

Một bộ dữ liệu giả có ích cần **đúng hình dạng và trường hợp ranh giới**, không cần tái tạo danh tính người thật.

## 6. Tạo dữ liệu kiểm thử an toàn và đủ đại diện

### 6.1. Thiết kế từ yêu cầu kiểm thử

Trước khi tạo dữ liệu, viết rõ:

- Chức năng và điều kiện cần kiểm chứng là gì?
- Có cần quan hệ giữa các bảng, lịch sử theo thời gian hay phân bố đặc biệt không?
- Trường nào phải giữ đúng định dạng, độ dài, tính duy nhất hoặc phụ thuộc lẫn nhau?
- Có cần mô phỏng nhiều người dùng, trạng thái quyền, dữ liệu lỗi và trường hợp hiếm không?
- Kết quả kiểm thử có thể xác minh bằng dữ liệu không liên quan đến cá nhân thật không?

Ví dụ, để kiểm thử tiến độ bài học, chỉ cần các bản ghi giả thể hiện "chưa bắt đầu", "đang học", "hoàn thành" và các trường hợp thiếu liên kết. Không cần lịch sử học thực tế của học viên.

### 6.2. Fixture hoàn toàn hư cấu

Ví dụ dùng tên và email giả có miền \`.invalid\`, mã không liên kết đến hệ thống thật:

~~~json
[
  {
    "learner_id": "TEST-L-001",
    "display_name": "Nguoi Hoc Gia Lap 01",
    "email": "learner01@example.invalid",
    "lesson_id": "privacy-lesson-01",
    "progress_percent": 0
  },
  {
    "learner_id": "TEST-L-002",
    "display_name": "Nguoi Hoc Gia Lap 02",
    "email": "learner02@example.invalid",
    "lesson_id": "privacy-lesson-01",
    "progress_percent": 65
  },
  {
    "learner_id": "TEST-L-003",
    "display_name": "Nguoi Hoc Gia Lap 03",
    "email": "learner03@example.invalid",
    "lesson_id": "privacy-lesson-01",
    "progress_percent": 100
  }
]
~~~

Đây là dữ liệu minh họa; khi triển khai cần tránh các địa chỉ email/điện thoại thật hoặc định danh có thể vô tình gửi thông báo đến người thật. Việc dùng miền thử nghiệm không tự chặn email nếu hệ thống vẫn cấu hình gửi ra ngoài; cần cấu hình kênh thông báo test riêng.

### 6.3. Tính đại diện nằm ở quy tắc, không nằm ở thông tin nhận diện

Để test hiệu năng, hãy sinh đủ số lượng và quy mô bản ghi. Để test phân loại, tạo các giá trị trong/ngoài ranh giới. Để test cơ chế quyền, tạo tài khoản theo vai trò khác nhau với quan hệ rõ ràng.

Một số lỗi khó tái hiện cần phân bố gần thực tế: nhiều giao dịch cùng thời điểm, giá trị bị thiếu, tên rất dài, ký tự đa ngôn ngữ, nhóm chỉ một thành viên hoặc trường liên kết bị lệch. Có thể mô phỏng **đặc tính thống kê và quan hệ nghiệp vụ** mà không mang thông tin nhận diện của cá nhân thật.

### 6.4. Khi phải biến đổi một mẫu dữ liệu thật

Không chỉ xóa \`full_name\` rồi kết luận an toàn. Một quy trình biến đổi cần xét:

1. **Giảm số cột và số dòng:** chỉ giữ phần cần để tái hiện lỗi.
2. **Xóa hoặc thay thế định danh trực tiếp:** email, số điện thoại, tên riêng, số định danh.
3. **Xử lý định danh gián tiếp:** mã tài khoản, ID thiết bị, IP, khóa liên kết, dấu thời gian chi tiết.
4. **Rà soát trường tự do:** ghi chú, bình luận, địa chỉ, nội dung chat có thể chứa nhiều người.
5. **Giữ tính nhất quán cần thiết:** khóa ngoại và quan hệ bảng có thể phải được chuyển đổi cùng quy tắc.
6. **Kiểm tra thuộc tính hiếm:** tổ hợp tuổi, địa điểm, chức danh, thời gian có thể nhận diện lại người.
7. **Kiểm tra kết quả:** thử phát hiện lại định danh, xem mẫu thủ công theo quyền cho phép và đánh giá nguồn bổ trợ.
8. **Đánh giá lại khi chuyển bên nhận:** bên ngoài có thể có dữ liệu liên kết mà đội nội bộ không biết.

Masking, tokenization hoặc giả danh hóa giúp giảm rủi ro trong những điều kiện phù hợp. Chúng **không tự bảo đảm ẩn danh** hoặc thay thế căn cứ xử lý và nghĩa vụ minh bạch.

## 7. Điểm kiểm soát trước khi đưa dữ liệu production vào test

Nguyên tắc thiết kế là **ưu tiên dữ liệu giả đủ đại diện**. Trường hợp không thể đạt mục tiêu bằng phương án ít dữ liệu hơn, tổ chức cần quy trình đánh giá và phê duyệt ngoại lệ phù hợp trước khi chuyển dữ liệu thật.

| Câu hỏi bắt buộc | Ý nghĩa | Bằng chứng nên có |
| --- | --- | --- |
| Lỗi hoặc nhu cầu test cụ thể là gì? | Chặn yêu cầu “copy toàn bộ để tiện thử”. | Ticket lỗi, kế hoạch kiểm thử, tiêu chí hoàn thành. |
| Vì sao fixture giả không đủ? | Kiểm tra sự cần thiết của dữ liệu thật. | Kết quả thử phương án thay thế và giới hạn của chúng. |
| Cần loại dữ liệu và số lượng bao nhiêu? | Giảm phạm vi người bị ảnh hưởng. | Danh mục trường, phạm vi trích xuất, lý do từng nhóm dữ liệu. |
| Có dữ liệu nhạy cảm/người dễ bị tổn thương không? | Đánh giá mức độ rủi ro và nghĩa vụ tăng cường. | Phân loại dữ liệu, nhận xét rủi ro và điều kiện kiểm soát. |
| Căn cứ, mục đích và minh bạch đã phù hợp chưa? | Xác định điều kiện xử lý. | Hồ sơ đánh giá theo pháp luật/chính sách áp dụng. |
| Ai có quyền truy cập và dữ liệu sẽ đến đâu? | Giới hạn luồng, bản sao và bên nhận. | Danh sách người được cấp quyền, sơ đồ nơi lưu. |
| Khi nào xóa, ai xác nhận? | Tránh dữ liệu thật tồn tại sau khi xong lỗi. | Thời hạn/tiêu chí hết hạn, người chịu trách nhiệm, kế hoạch kiểm chứng. |
| Rủi ro còn lại có chấp nhận được không? | Quyết định có được triển khai không. | Kết quả đánh giá và người có thẩm quyền phê duyệt. |

**Điểm chặn:** Nếu thiếu mục đích cụ thể, lý do cần dữ liệu thật hoặc khả năng bảo vệ và xóa phù hợp, không tiếp tục sao chép cho đến khi vấn đề được giải quyết theo quy trình tổ chức.

Trong trường hợp pháp luật hoặc nội quy yêu cầu đánh giá tác động quyền riêng tư, đánh giá chuyển dữ liệu hoặc hồ sơ xử lý bổ sung, phải thực hiện theo đúng điều kiện áp dụng. Bài học không đặt một ngưỡng pháp lý chung cho mọi ngành và quốc gia.

## 8. Kiểm soát kỹ thuật trong môi trường phát triển

### 8.1. Phân tách môi trường và định danh

- Tách tài khoản, quyền và bí mật truy cập giữa production với non-production khi phù hợp kiến trúc.
- Tránh cấu hình dịch vụ test có thể ghi nhầm vào kho dữ liệu hoặc gửi thông báo production.
- Không dùng trực tiếp thông tin xác thực thật trong fixture, file cấu hình hoặc log.
- Có quy trình cấp và thu hồi quyền cho lập trình viên, QA, nhà thầu và tài khoản dịch vụ.
- Kiểm soát mạng và quyền kết nối giữa các môi trường theo nhu cầu thực tế.

Chỉ gắn một tiền tố \`test-\` cho cơ sở dữ liệu không tạo ra ranh giới bảo vệ. Ranh giới phải được thực thi bằng cấu hình, quyền và các kiểm tra phù hợp.

### 8.2. Máy cá nhân và không gian làm việc tạm

Đối với dữ liệu được phép sử dụng trong môi trường local, cần xem xét thiết bị được quản lý, mã hóa ổ đĩa, quyền truy cập, cách lưu, đồng bộ thư mục, chia sẻ màn hình và cơ chế xóa khi kết thúc. Không nên tạo bản sao dữ liệu thật trên thiết bị cá nhân hoặc kênh lưu trữ không thuộc phạm vi được phép.

Môi trường preview theo nhánh cần có chủ sở hữu, mức dữ liệu cho phép và cơ chế tự dọn khi nhánh đóng. Tạo rồi quên một môi trường test có thể để lại cả database, bucket, snapshot và artifact lâu hơn mong muốn.

### 8.3. Bảo vệ truy cập và xuất dữ liệu

Quyền truy cập dữ liệu test cần tương xứng với vai trò và mục đích. Với tập dữ liệu còn khả năng nhận diện cá nhân, nên cân nhắc truy cập theo thời hạn, giới hạn người xuất dữ liệu, ghi dấu truy cập cần thiết và phân tách môi trường xử lý với môi trường xem kết quả.

Nếu cần cung cấp dữ liệu cho một nhà cung cấp kiểm thử, hãy đánh giá vai trò, mục đích, phạm vi trường, nơi xử lý, điều kiện hợp đồng, nhà cung cấp phụ và việc kết thúc xử lý. Không tự suy luận rằng "chỉ dùng để test" nên có thể bỏ qua quản lý chia sẻ.

## 9. CI/CD, nhật ký và artifact: các bản sao ít được chú ý

### 9.1. Những đường rò thường gặp

- Test thất bại in ra toàn bộ body HTTP có họ tên, email, token hoặc phản hồi.
- Công cụ chụp màn hình tự động ghi thông tin tài khoản đang hiển thị.
- Tệp \`HAR\` chứa URL, header, cookie, mã phiên hoặc thông tin biểu mẫu.
- Trình theo dõi lỗi đính kèm crash dump, stack trace hoặc biến môi trường.
- Pipeline giữ cache, artifact, bản chạy lại hoặc báo cáo HTML trong thời gian dài.
- Dữ liệu sản xuất vô tình xuất hiện trong snapshot test và được commit vào repository.
- Công cụ AI hỗ trợ debug nhận nguyên log hoặc payload lỗi có thông tin người thật.

Một bản ghi có thời hạn giữ ngắn ở database có thể tồn tại lâu trong artifact hoặc bản xuất ticket nếu thiếu quản trị riêng.

### 9.2. Điểm kiểm soát cho pipeline

| Điểm kiểm soát | Ví dụ thực hiện | Cách xác minh |
| --- | --- | --- |
| Dữ liệu đầu vào | Job test chỉ dùng fixture giả theo mặc định. | Rà soát job import và nguồn dữ liệu. |
| Log và thông báo lỗi | Tránh in token, body nhạy cảm và thông tin cá nhân không cần thiết. | Kiểm thử các nhánh thất bại, không chỉ nhánh thành công. |
| Screenshot và video | Dùng tài khoản giả; giới hạn nội dung và đối tượng xem. | Kiểm tra mẫu artifact thực sự tạo ra. |
| Artifact và cache | Quy định thời hạn, quyền đọc và xóa tự động phù hợp. | Kiểm tra cấu hình và sự kiện hết hạn. |
| Thông tin xác thực | Quản lý bí mật bằng cơ chế được phê duyệt; không đưa vào tệp kết quả. | Kiểm tra quyền của runner và các đầu ra có thể lộ bí mật. |
| Tích hợp bên ngoài | Dùng endpoint test hoặc sandbox phù hợp. | Thử nghiệm không gửi thông báo tới người thật. |
| Quy trình xử lý lỗi | Không dán payload chứa dữ liệu thật vào ticket hoặc chat công khai rộng. | Rà soát mẫu thông tin lỗi và quyền truy cập. |

Điểm kiểm soát phải bao gồm cả **kết quả không mong muốn**: lỗi test, timeout, crash, retry và khôi phục, vì các nhánh này thường ghi nhiều thông tin hơn vận hành bình thường.

## 10. Quyền riêng tư trong kiểm thử AI và dữ liệu phân tích

Công cụ AI có thể hỗ trợ sinh fixture, viết test hoặc phân loại lỗi. Nhưng việc người dùng đưa dữ liệu thật vào lời nhắc, tệp đính kèm hoặc công cụ đánh giá có thể tạo ra một luồng dữ liệu mới tới nhà cung cấp hoặc hệ thống ghi log của công cụ.

### Những câu hỏi cần trả lời

1. **Đầu vào** gồm những trường nào? Có tên, mã tài khoản, lịch sử học, bình luận hoặc thông tin về người không trực tiếp sử dụng công cụ không?
2. **Mục đích** của công cụ là tạo test, tóm tắt lỗi hay huấn luyện/đánh giá mô hình? Các mục đích khác nhau cần được phân biệt.
3. **Bên nhận** có thể giữ hoặc dùng dữ liệu đầu vào/đầu ra như thế nào? Có hệ thống phụ hoặc nhà cung cấp nào tham gia?
4. **Kết quả** có thể lặp lại dữ liệu nhạy cảm, suy luận về một người hoặc đưa thông tin riêng tư vào báo cáo test không?
5. **Lưu giữ** bản nhắc, tệp tải lên, phản hồi và nhật ký theo cơ chế nào? Có hỗ trợ xóa và thực hiện quyền liên quan không?

**Ví dụ hợp lý:** yêu cầu công cụ tạo 30 hồ sơ người học giả theo tập quy tắc: 3 trạng thái tiến độ, tên hư cấu, miền email thử nghiệm, không dùng dữ liệu cá nhân thật.

**Ví dụ cần đánh giá và tránh mặc định thực hiện:** dán tệp export chứa lịch sử học từng nhân viên vào công cụ AI bên ngoài để yêu cầu "tạo ca kiểm thử giống thật".

Sự lựa chọn phù hợp phụ thuộc chính sách tổ chức, cấu hình công cụ, điều kiện xử lý và tính cần thiết. Cần xác minh bằng điều khoản và cấu hình thực tế thay vì dựa vào quảng cáo rằng công cụ "an toàn cho doanh nghiệp".

## 11. Lưu giữ và xóa dữ liệu trong non-production

Dữ liệu test có thể cần tồn tại trong vài giờ, một đợt phát hành hoặc một thời hạn đã được phê duyệt. Không có một mốc lưu giữ chung phù hợp mọi trường hợp; phải dựa trên **mục đích cụ thể, yêu cầu kiểm thử, nghĩa vụ và quy định áp dụng**.

### 11.1. Các điểm kiểm soát vòng đời

| Giai đoạn | Câu hỏi |
| --- | --- |
| Tạo tập dữ liệu | Ai tạo, nguồn nào, phạm vi nào, thuộc mục đích gì? |
| Phân phối | Ai nhận bản sao, ở đâu, có tạo artifact hay dữ liệu gửi đối tác không? |
| Sử dụng | Những ai xem, chỉnh sửa, xuất dữ liệu; có phát sinh dữ liệu mới liên quan đến người thật không? |
| Rà soát | Mục đích test đã hoàn thành chưa; bản sao nào không còn cần thiết? |
| Kết thúc | Điều kiện xóa là gì, ai thực hiện và bằng chứng kết quả ra sao? |
| Khôi phục | Khi restore hoặc chạy lại pipeline, dữ liệu đã xóa có xuất hiện lại không? |

Nếu dữ liệu đã được gửi cho đối tác, cần phối hợp phạm vi và nghĩa vụ xử lý ở bên nhận. Nếu bản sao lưu không thể sửa trực tiếp, cần quản lý quyền, vòng đời sao lưu và cơ chế ngăn dữ liệu đã hết hạn bị tái đưa vào hệ thống hoạt động sau khôi phục.

### 11.2. Bản mô tả chính sách mẫu

~~~yaml
dataset: qa_learning_fixture
environment: qa
source: independently_generated_synthetic_data
purpose: validate_learning_progress_workflows
owner: qa_team
allowed_recipients:
  - authorized_developers
  - authorized_testers
retention:
  trigger: test_cycle_completed
  duration: defined_by_approved_policy
  action: delete_dataset_and_related_artifacts
review_when:
  - production_data_requested
  - new_external_recipient
  - new_data_fields
  - environment_scope_changed
~~~

Đây là **ví dụ mô tả thông tin cần quản trị**, không phải file cấu hình có thể dùng ngay hoặc một thời hạn hợp lệ mặc định. \`defined_by_approved_policy\` cần được thay bằng quy tắc cụ thể đã được xét duyệt.

### 11.3. Xóa cả luồng, không chỉ một bảng

Quy trình dọn dữ liệu có thể cần kiểm tra: database, bucket, snapshot, bản xuất CSV, log, trace, screenshot, CI artifact, cache, máy phát triển, kho chia sẻ, nhà cung cấp và các môi trường preview đã tạo. Kết quả phải được kiểm chứng ở mức phù hợp, đồng thời tránh ghi lại toàn bộ dữ liệu bị xóa như "bằng chứng".

## 12. Thực hiện quyền chủ thể khi dữ liệu nằm trong test

Người có dữ liệu có thể đưa ra yêu cầu truy cập, chỉnh sửa, xóa hoặc các quyền khác theo quy định áp dụng. Nếu tổ chức đã đưa dữ liệu có thể nhận diện vào non-production, bản sao đó cần được xem xét khi xử lý yêu cầu, ngay cả khi không xuất hiện trên giao diện người dùng.

Ví dụ: một học viên yêu cầu xóa dữ liệu và hệ thống production thực hiện xóa, nhưng database QA vẫn giữ bản sao hồ sơ từ tháng trước. Quy trình thực hiện quyền có nguy cơ không đầy đủ nếu không biết bản sao này tồn tại.

Điểm kiểm soát cần có:

1. **Khả năng tìm dữ liệu liên quan:** danh mục tài sản và khóa liên kết cần thiết phải đủ để tra cứu trong phạm vi quyền cho phép.
2. **Phân biệt dữ liệu thật và giả:** tránh cố tìm dữ liệu của người yêu cầu trong fixture hoàn toàn hư cấu.
3. **Đánh giá yêu cầu và ngoại lệ:** quyền, điều kiện và nghĩa vụ lưu giữ theo quy định áp dụng.
4. **Điều phối các kho và bên nhận:** bản sao ở QA, artifact, bản xuất, nhà cung cấp khi có liên quan.
5. **Phản hồi có căn cứ:** giải thích phạm vi đã xử lý, giới hạn phù hợp và lưu dấu ở mức cần thiết.

Một bản sao đã giả danh hóa có thể vẫn phải được xem xét nếu tổ chức giữ khóa ánh xạ. Không nên coi việc bỏ họ tên khỏi môi trường test là đủ để loại tập dữ liệu khỏi phạm vi quản lý quyền chủ thể.

## 13. Tình huống thực hành: tái hiện lỗi ở nền tảng học tập

### 13.1. Bối cảnh

Người học A báo lỗi: khi quay lại một bài học dang dở, tiến độ nhảy từ 65% về 0%. Kỹ sư đề nghị copy toàn bộ database production sang staging để điều tra. Database có tài khoản, email, lịch sử học, ghi chú tự do và thông tin của nhiều người khác.

Yêu cầu nghiệp vụ là **tìm nguyên nhân lỗi khôi phục tiến độ**, không phải phân tích lịch sử học của mọi người.

### 13.2. Phân tích theo chuỗi kiểm soát

| Bước | Câu hỏi | Hành động hợp lý |
| --- | --- | --- |
| Mục đích | Lỗi cụ thể xuất hiện trong điều kiện nào? | Mô tả thao tác, trạng thái trước/sau, phiên bản và kỳ vọng. |
| Dữ liệu cần | Có cần danh tính hoặc ghi chú của người học thật không? | Bắt đầu bằng bản ghi giả có quan hệ và trạng thái tương tự. |
| Dữ liệu nguồn | Có thể dựng lại tình huống từ event và quy tắc chuyển trạng thái không? | Tạo fixture mô phỏng 65% → mở lại → lỗi 0%. |
| Quyền và môi trường | Ai cần tái hiện, ở đâu? | Dùng môi trường QA được phân quyền và tách tích hợp thật. |
| Nhật ký | Log có ghi toàn bộ thông tin tài khoản không? | Chỉ giữ thông tin chẩn đoán cần thiết; tránh in token và payload riêng tư. |
| Ngoại lệ | Nếu dữ liệu giả không tái hiện được thì sao? | Lập yêu cầu có căn cứ, giảm dữ liệu tối đa, đánh giá và phê duyệt theo quy trình. |
| Kết thúc | Các dữ liệu và artifact sẽ được xử lý ra sao? | Gắn thời hạn, dọn khi đóng lỗi, kiểm tra bản sao. |

### 13.3. Fixture mẫu tái hiện lỗi

~~~json
{
  "case_id": "TEST-RESUME-65",
  "user_id": "TEST-LEARNER-007",
  "lesson_id": "LESSON-PRIVACY-09",
  "saved_progress_percent": 65,
  "previous_session_closed": true,
  "action": "resume_lesson",
  "expected_progress_percent": 65,
  "observed_bug_progress_percent": 0
}
~~~

Fixture không cần email, số điện thoại, tên thật, kết quả kiểm tra cá nhân hay dữ liệu người học khác. Nó chỉ biểu diễn **trạng thái kỹ thuật liên quan đến lỗi**.

### 13.4. Nếu lỗi chỉ xảy ra trên dữ liệu production?

Lúc này nhóm cần nêu rõ vì sao fixture không tái hiện, xác định **tập con tối thiểu** có thể giúp chẩn đoán, loại bỏ trường không liên quan và đánh giá các biện pháp biến đổi. Nếu vẫn cần thông tin thật, phải thực hiện đúng quy trình ngoại lệ, giới hạn người truy cập, môi trường, mục đích, thời hạn và bằng chứng xóa. Không tự ý chép toàn bộ database sang laptop hay chia sẻ qua chat để tiết kiệm thời gian.

Trong một số trường hợp, có thể điều tra **tại môi trường có kiểm soát** và chỉ đưa ra ngoài kết quả kỹ thuật đã giảm thông tin. Cần cân nhắc phương án này cùng các yêu cầu bảo mật và vận hành thực tế.

## 14. Tình huống thực hành bổ sung

### Tình huống A — Snapshot test vô tình lưu email thật

Một bài kiểm thử giao diện so sánh ảnh chụp trước/sau. Lập trình viên chạy test bằng tài khoản production rồi commit ảnh có email cá nhân vào repository.

**Cần làm:** ngừng lan truyền và xử lý theo quy trình dữ liệu/sự cố thích hợp; xác định các nơi ảnh đã sao chép, người có quyền truy cập và biện pháp gỡ hoặc hạn chế. Sau đó sửa fixture và cấu hình test để chỉ dùng tài khoản giả. Việc xóa file ở nhánh hiện tại có thể chưa xử lý bản sao trong lịch sử repository, cache hoặc artifact.

### Tình huống B — Staging gửi email đến khách hàng

QA kiểm thử quy trình nhắc hoàn thành khóa. Staging kết nối nhầm dịch vụ gửi email thật và dùng danh sách địa chỉ từ bản sao production.

**Cần làm:** ngắt hoặc giới hạn kênh gửi, đánh giá phạm vi người nhận, nội dung email và tác động; kích hoạt quy trình xử lý sự cố nếu cần. Bổ sung endpoint test, miền thử nghiệm, chặn gửi ra ngoài hoặc phương án tương đương phù hợp.

### Tình huống C — Log lỗi chứa nội dung biểu mẫu

Khi kiểm thử một endpoint, hệ thống ghi toàn bộ request body vào log để dễ debug. Payload chứa phần phản hồi tự do có dữ liệu của người khác.

**Cần làm:** xác định mức dữ liệu thực sự cần để chẩn đoán; giảm hoặc bỏ trường nhạy cảm trong log, kiểm soát truy cập và thời hạn, kiểm tra kho quan sát và các bản sao. Đừng coi việc tệp log nằm ngoài database chính là lý do bỏ qua quản trị dữ liệu cá nhân.

### Tình huống D — Dữ liệu test tồn tại sau khi đóng nhánh

Một môi trường preview được tạo tự động với cơ sở dữ liệu mẫu lấy từ staging. Nhánh đã đóng nhưng database, log và bucket vẫn hoạt động.

**Cần làm:** lập lại quan hệ sở hữu và nguồn dữ liệu, đánh giá dữ liệu còn hiện diện, xử lý theo lịch/xác nhận xóa phù hợp. Thiết kế cơ chế hết hạn gắn với vòng đời nhánh và rà soát ngoại lệ có căn cứ.

## 15. Quy trình khám phá và lập bản đồ dữ liệu non-production

Một quy trình khả thi có thể thực hiện theo bảy bước:

**Bước 1 — Xác định phạm vi.** Liệt kê các môi trường, nhóm sử dụng và công cụ hỗ trợ phát triển: local, dev, QA, staging, UAT, preview, CI/CD, log, artifact, ticket, tích hợp và backup. Ghi rõ phạm vi kiểm kê.

**Bước 2 — Xác định chủ sở hữu.** Với mỗi môi trường và luồng, tìm người chịu trách nhiệm nghiệp vụ, kỹ thuật và điểm liên hệ khi có yêu cầu quyền riêng tư.

**Bước 3 — Lập danh mục nguồn.** Phân loại dữ liệu sinh giả, dữ liệu nhập tay, bản copy production, dữ liệu từ đối tác, dữ liệu tự tạo trong test và dữ liệu hệ thống phụ trợ.

**Bước 4 — Vẽ luồng và bản sao.** Theo dõi từ nơi tạo đến DB, log, báo cáo, artifact, nhà cung cấp và nơi lưu sau khi test. Đánh dấu nơi biến đổi, liên kết và xuất dữ liệu.

**Bước 5 — Đánh giá mức cần thiết và khả năng nhận diện.** Xem xét loại dữ liệu, đối tượng bị ảnh hưởng, mục đích, nguồn liên kết, quyền truy cập, thời hạn, mức nhạy cảm và tác động.

**Bước 6 — Áp dụng kiểm soát.** Ưu tiên synthetic; giới hạn trích xuất dữ liệu thật khi có căn cứ và duyệt phù hợp; cấu hình phân quyền, log, kiểm soát tích hợp, thời hạn và xóa.

**Bước 7 — Kiểm chứng và cập nhật.** Thử bằng môi trường thực tế, rà soát mẫu artifact và bản xuất, kiểm tra dữ liệu còn sót; cập nhật bản đồ khi thay pipeline, công cụ, bên nhận hoặc loại dữ liệu.

### Mẫu bản ghi data map

~~~yaml
asset_id: QA-LEARNING-PROGRESS
environment: qa
asset_type: relational_database
source: generated_test_fixtures
purpose: validate_resume_and_completion_flows
data_subjects:
  - fictional_test_profiles
data_categories:
  - synthetic_account_ids
  - synthetic_learning_progress
linked_systems:
  - test_application
  - ci_test_reporting
access:
  - authorized_qa
  - authorized_developers
retention_basis: approved_test_cycle_policy
deletion_owner: qa_environment_owner
review_triggers:
  - source_changes
  - new_integration
  - new_data_category
  - production_import_requested
~~~

Mẫu trên chỉ mô tả một tập fixture giả. Trong môi trường thật, các mục như *source*, *data_subjects*, *linked_systems* và *retention_basis* phải phản ánh dữ liệu thực tế, không chỉ mô tả dự định.

### Ma trận kiểm tra theo điểm chuyển

| Khi nào | Điều phải biết trước khi tiếp tục |
| --- | --- |
| Trước khi tạo bộ dữ liệu | Mục tiêu kiểm thử, dạng dữ liệu cần, phương án giả lập. |
| Trước khi import production | Lý do ngoại lệ, phạm vi tối thiểu, căn cứ, người duyệt, thời hạn. |
| Trước khi chia sẻ file lỗi | Có dữ liệu thật hoặc bí mật trong file, người nhận và kênh chia sẻ được phép. |
| Trước khi xuất artifact CI | Quyền truy cập, thông tin hiện diện, thời hạn và cách xóa. |
| Trước khi kết nối nhà cung cấp | Dữ liệu được gửi, mục đích, điều kiện và vị trí xử lý. |
| Khi đóng ticket/nhánh/test cycle | Những môi trường, bản sao, log, file và tích hợp nào phải được dọn. |
| Khi thay công nghệ hoặc mục đích | Cần cập nhật nguồn, luồng, phân loại, đánh giá rủi ro và thông báo hay không. |

## 16. Vai trò và trách nhiệm phối hợp

| Vai trò | Trách nhiệm điển hình |
| --- | --- |
| Chủ sản phẩm hoặc chủ nghiệp vụ | Xác định mục tiêu kiểm thử, loại dữ liệu thực sự cần và người bị ảnh hưởng. |
| Kỹ sư phát triển | Xây fixture, hạn chế log/payload, giữ cấu hình môi trường và loại bỏ bản sao tự tạo. |
| QA/test lead | Thiết kế kịch bản đại diện, kiểm soát bộ dữ liệu, kết quả test và artifact. |
| DevOps/platform | Quản lý quyền môi trường, pipeline, kho, sao lưu, hết hạn và hạ tầng tạm. |
| Data engineer | Theo dõi nguồn, pipeline import, biến đổi dữ liệu và khả năng tái nhận diện. |
| Bảo mật | Hỗ trợ phân quyền, bảo vệ kênh truyền, kiểm soát bí mật và ứng phó sự cố. |
| Phụ trách quyền riêng tư/pháp lý | Đánh giá căn cứ và nghĩa vụ, hỗ trợ ngoại lệ, thực hiện quyền chủ thể và đánh giá tác động khi cần. |
| Quản lý nhà cung cấp | Xác định điều kiện chia sẻ, vai trò bên nhận và kết thúc hợp tác. |

Các chức danh thực tế có thể khác nhau. Điều cần thiết là **mỗi bản sao và luồng chuyển có người chịu trách nhiệm**; không để một môi trường test tồn tại ngoài bản đồ vì “chắc nhóm khác quản lý”.

## 17. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Dev và QA không chứa dữ liệu thật nên không cần kiểm kê.” | Cần kiểm tra nguồn import, log, tài khoản kiểm thử và công cụ phụ trợ thay vì suy từ tên môi trường. |
| “Bản sao production chỉ phục vụ test nên luôn hợp lý.” | Phải chứng minh sự cần thiết, phạm vi, điều kiện xử lý và cách bảo vệ/xóa. |
| “Xóa tên hoặc thay ID là đã ẩn danh.” | Khóa ánh xạ, chuỗi hành vi, dữ liệu bổ trợ và trường tự do vẫn có thể nhận diện cá nhân. |
| “Dữ liệu synthetic luôn an toàn.” | Dữ liệu sinh từ nguồn thật có thể tái tạo thông tin; log test có thể ghi dữ liệu người kiểm thử thật. |
| “Chỉ cần bảo vệ database staging.” | CI artifact, screenshot, ticket, log, cache, bản sao lưu và công cụ ngoài có thể giữ dữ liệu. |
| “Đã xóa production thì bản sao QA tự biến mất.” | Bản sao thường cần quy trình riêng hoặc liên kết với hoạt động thực hiện quyền. |
| “Test xong thì không cần quản lý thời hạn nữa.” | Cần dọn bản sao, môi trường tạm và dữ liệu phụ trợ theo lịch phù hợp. |
| “Dữ liệu test không thể gửi nhầm tới người thật.” | Tích hợp email/SMS hoặc API production có thể còn hoạt động và gây tác động thực tế. |

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Lập trình viên tải toàn bộ bảng người học từ production sang máy cá nhân để sửa một lỗi hiển thị trạng thái. Cần kiểm tra điều gì trước tiên?

**Gợi ý:** Mục đích cụ thể và dữ liệu thực sự cần, khả năng tái hiện bằng fixture giả hoặc tập con đã giảm thiểu, điều kiện phê duyệt, quyền truy cập, nơi lưu và kế hoạch xóa.

**Câu 2.** Database QA chỉ chứa người dùng giả, nhưng hệ thống log ghi email nhân viên đang đăng nhập bằng SSO. Có thể kết luận toàn bộ môi trường không có dữ liệu cá nhân không?

**Gợi ý:** Không. Log có thể chứa dữ liệu liên quan đến nhân viên thật dù dữ liệu nghiệp vụ là giả.

**Câu 3.** Một file CSV đã xóa \`name\` nhưng giữ \`employee_id\`, ngày hoàn thành khóa và bộ phận. Có phải dữ liệu phi cá nhân không?

**Gợi ý:** Chưa thể kết luận. Cần xét khả năng liên kết mã nhân viên, thuộc tính hiếm và dữ liệu bổ trợ; đây có thể vẫn là dữ liệu cá nhân.

**Câu 4.** Vì sao cần đưa kho artifact CI và hệ thống ticket vào bản đồ dữ liệu?

**Gợi ý:** Vì screenshot, log, báo cáo lỗi hoặc payload có thể chứa dữ liệu cá nhân và tồn tại ngoài database chính, với quyền và thời hạn lưu khác.

**Câu 5.** Một môi trường preview đã đóng nhánh nhưng còn hoạt động. Điểm kiểm soát nào còn thiếu?

**Gợi ý:** Quản trị chủ sở hữu, quy tắc hết hạn gắn với sự kiện đóng nhánh, dọn dữ liệu/bản sao và xác minh kết quả.

**Câu 6.** Khi nào nên cân nhắc đánh giá tác động quyền riêng tư trong kiểm thử?

**Gợi ý:** Khi hoạt động xử lý có rủi ro đáng kể, sử dụng dữ liệu nhạy cảm, quy mô lớn, chia sẻ mới, công nghệ hoặc suy luận ảnh hưởng đến cá nhân, và trong những trường hợp quy định áp dụng yêu cầu.

**Câu 7.** Có thể đạt mục tiêu kiểm thử hiệu năng mà không dùng tài khoản thật bằng cách nào?

**Gợi ý:** Sinh dữ liệu giả đủ lớn và có phân bố, quan hệ, trường hợp ranh giới gần với điều kiện hệ thống cần kiểm tra; xác minh độ đại diện bằng tiêu chí kỹ thuật.

## 19. Checklist cuối bài

Trước khi đưa một bộ dữ liệu vào môi trường phát triển hoặc kiểm thử, hãy xác nhận:

- [ ] Đã xác định mục đích và tiêu chí kiểm thử cụ thể.
- [ ] Đã đánh giá khả năng sử dụng dữ liệu giả hoặc ít chi tiết hơn.
- [ ] Đã xác định nguồn, loại dữ liệu, chủ thể và khả năng nhận diện.
- [ ] Nếu có dữ liệu thật, đã đánh giá căn cứ, sự cần thiết, phê duyệt và nghĩa vụ áp dụng.
- [ ] Đã lập bản đồ từ nguồn đến database, log, ticket, artifact, backup và bên nhận.
- [ ] Đã giới hạn truy cập theo nhiệm vụ và tách kết nối production không cần thiết.
- [ ] Đã kiểm tra đường gửi email/SMS, endpoint tích hợp và các tác động ra ngoài.
- [ ] Đã kiểm tra dữ liệu trong log, ảnh chụp, report và các nhánh lỗi của pipeline.
- [ ] Đã đặt thời hạn hoặc tiêu chí kết thúc, người phụ trách và cơ chế dọn dữ liệu.
- [ ] Đã xem xét cơ chế hỗ trợ quyền chủ thể khi môi trường chứa dữ liệu thật.
- [ ] Đã xác định các tình huống phải đánh giá lại khi thay nguồn, mục đích, công cụ hoặc bên nhận.
- [ ] Đã có bằng chứng phù hợp để kiểm chứng những điểm kiểm soát quan trọng.

Không nên xem checklist là chứng nhận tự động rằng một hệ thống đã tuân thủ đầy đủ. Tác dụng của nó là giúp **phát hiện thiếu sót sớm**, phân công xử lý và xác minh kết quả.

## 20. Kết luận

Môi trường phát triển và kiểm thử là một phần của **vòng đời dữ liệu**, không phải vùng ngoại lệ của quyền riêng tư. Dữ liệu cá nhân có thể đi từ production sang QA, được sinh trong log test, nằm trong artifact CI, đi tới nhà cung cấp hoặc tồn tại trong môi trường preview sau khi mục đích đã kết thúc.

Với module **SECURITY_DATA_PROTECTION_PRIVACY**, công việc quan trọng là **khám phá đúng dữ liệu đang có, lập bản đồ đầy đủ nguồn và bên nhận, giảm dữ liệu ngay từ thiết kế, đặt kiểm soát theo từng bước, bảo đảm minh bạch và quyền chủ thể, quản lý chia sẻ, lưu giữ và xóa**. Những hoạt động có rủi ro cao hoặc thay đổi đáng kể cần được xem xét bổ sung, bao gồm đánh giá tác động quyền riêng tư khi phù hợp.

**Một đội kỹ thuật hiểu rõ luồng dữ liệu test có thể kiểm thử hiệu quả hơn và giải thích được: dữ liệu đến từ đâu, vì sao cần, ai được xem, ở đâu còn bản sao và khi nào sẽ được xử lý hết hạn.**
