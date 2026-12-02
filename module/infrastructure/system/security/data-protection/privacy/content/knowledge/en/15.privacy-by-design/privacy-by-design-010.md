# Đánh giá privacy trước khi phát hành

> **Chương:** Privacy by Design  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: từ xác định mục đích, giảm thu thập, thông báo minh bạch, thực hiện quyền của chủ thể dữ liệu đến kiểm soát chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động. Bài này tập trung vào **quy trình đánh giá quyền riêng tư trước khi đưa tính năng, dữ liệu, mô hình hoặc tích hợp mới vào sử dụng thực tế**.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **privacy release review** là gì, vì sao đây là một phần của Privacy by Design chứ không phải bước ký duyệt văn bản ở phút cuối.
2. Xác định các **thay đổi kích hoạt đánh giá** như thu thêm trường dữ liệu, dùng mục đích mới, thêm SDK, đổi nhà cung cấp, áp dụng mô hình suy luận, mở quyền truy cập hoặc thay đổi thời hạn lưu.
3. Sử dụng **bản đồ luồng dữ liệu, sổ mục đích, ma trận bên nhận, phân loại rủi ro và hồ sơ bằng chứng** để đánh giá từng hoạt động trước phát hành.
4. Kiểm tra tính nhất quán giữa **cơ sở/điều kiện xử lý, thông báo quyền riêng tư, lựa chọn của cá nhân, kiểm soát kỹ thuật và quy trình thực hiện quyền**.
5. Viết **test case và tiêu chí chặn phát hành** cho dữ liệu ngoài phạm vi, rò rỉ chéo người dùng, lựa chọn không có hiệu lực, bản sao không được quản trị và yêu cầu quyền không được xử lý.
6. Phân biệt **đã có bằng chứng**, **đã chấp nhận rủi ro phù hợp thẩm quyền** và **chưa thể phát hành**; biết tổ chức hoạt động canary, rollback, giám sát và đánh giá lại sau khi triển khai.

## 1. Tình huống mở đầu: tính năng đã qua QA, liệu đã sẵn sàng về privacy?

Một nền tảng học trực tuyến chuẩn bị ra mắt tính năng **gợi ý bài học theo thói quen học tập**. Nhóm kỹ thuật xác nhận:

- API có kiểm soát đăng nhập và phân quyền.
- Giao diện hiển thị gợi ý đúng theo dữ liệu thử.
- Tải trang đủ nhanh; không có lỗi nghiêm trọng trong bộ kiểm thử chức năng.
- Database đã có mã hóa ở những điểm được cấu hình.
- Tính năng có nút “Tắt gợi ý”.

Nhưng khi rà soát luồng dữ liệu, nhóm phát hiện:

1. SDK mới tự gửi mã thiết bị và sự kiện tương tác tới một nhà cung cấp bên ngoài.
2. Event queue lưu payload gồm cả email, dù thuật toán chỉ cần mã tài khoản và trạng thái bài.
3. Mô hình huấn luyện bằng lịch sử học tập; mục đích này chưa được giải thích rõ trong thông báo hiện hành.
4. Bật/tắt trên UI chỉ thay đổi cờ hiển thị; consumer vẫn tiếp tục thu và xử lý sự kiện.
5. Bảng đặc trưng và log dự đoán không có thời hạn lưu được xác định.
6. Khi người học yêu cầu xóa, service chính xóa hồ sơ nhưng không điều phối cache và warehouse.

**Tính năng chạy đúng không có nghĩa đã sẵn sàng về quyền riêng tư.** Một đánh giá trước phát hành phải đặt câu hỏi: hoạt động xử lý này có mục đích được xác định, dữ liệu tối thiểu, điều kiện phù hợp, thông tin minh bạch và cơ chế kiểm soát vận hành **thực sự hoạt động** không?

Đội sản phẩm có thể phải **thiết kế lại việc thu thập**, bổ sung kiểm thử hoặc tạm chưa kích hoạt một mục đích — thay vì chỉ thêm một đoạn mô tả vào trang chính sách.

## 2. Privacy release review là gì?

**Đánh giá privacy trước khi phát hành (privacy pre-release review)** là một hoạt động có tổ chức nhằm xác định rủi ro quyền riêng tư, nghĩa vụ và điều kiện xử lý, mức độ sẵn sàng của các biện pháp bảo vệ **trước khi đưa thay đổi đến người dùng hoặc dữ liệu thật**.

Nó bao quát:

- **Điều gì sẽ thay đổi:** tính năng, mục đích, loại dữ liệu, nguồn, nơi lưu, bên nhận, thời hạn, quyền.
- **Ai có thể bị ảnh hưởng:** người dùng hiện tại, người mới, người ngoài hệ thống, nhóm dễ bị ảnh hưởng.
- **Điều kiện nào cần đáp ứng:** theo quy định, hợp đồng, chính sách tổ chức và mức rủi ro thực tế.
- **Biện pháp nào đã được triển khai:** cấu hình, code, quy trình con người, hợp đồng với nhà cung cấp.
- **Bằng chứng gì chứng minh:** kiểm thử, bản đồ dữ liệu, kết quả thẩm định, thông báo, quy trình quyền.
- **Quyết định phát hành:** được phép theo phạm vi, cần điều kiện bổ sung, tạm giữ hoặc không phát hành.

### 2.1. Không giống một buổi kiểm tra bảo mật

| Câu hỏi | Security review | Privacy review |
| --- | --- | --- |
| **Có ai truy cập trái quyền không?** | Phân quyền, xác thực, bí mật, tính toàn vẹn | Đồng thời xem dữ liệu và người nhận có phù hợp mục đích không |
| **Dữ liệu có mã hóa không?** | Cấu hình, quản trị khóa, truyền và lưu | Mã hóa không tự quyết định dữ liệu có cần thu hoặc được phép dùng không |
| **Có thu quá nhiều trường không?** | Có thể tăng bề mặt tấn công | Là câu hỏi trọng tâm về tối thiểu hóa và tính cần thiết |
| **Người dùng biết gì?** | Có thể liên quan cảnh báo bảo mật | Thông báo minh bạch, khả năng hiểu và lựa chọn theo ngữ cảnh |
| **Dữ liệu kết thúc vòng đời thế nào?** | Xóa an toàn, backup và khôi phục | Điều kiện giữ/xóa, quyền cá nhân, bản sao, xử lý tiếp và bên nhận |
| **Mô hình suy luận ra điều gì?** | Bảo vệ mô hình và input | Tác động, độ chính xác, mục đích, quyền và rủi ro suy luận nhạy cảm |

Hai hoạt động bổ trợ nhau; **PASS kiểm thử bảo mật không thay thế PASS kiểm soát quyền riêng tư**. Ngược lại, tài liệu privacy được duyệt không chứng minh rằng API đã an toàn.

### 2.2. Không chỉ là một mẫu checkbox

Đánh dấu “Đã có Privacy Policy” không chứng minh:

- Dữ liệu đang thu phù hợp lời mô tả.
- Có cơ sở hoặc điều kiện xử lý hợp lệ cho từng mục đích.
- Nút lựa chọn thực sự ảnh hưởng đến collector và consumer.
- Bộ nhớ đệm, log và bản sao có vòng đời phù hợp.
- Bên nhận thực tế đã được kiểm kê và quản trị.
- Các yêu cầu quyền có thể thực hiện đầu-cuối.

**Một privacy review có giá trị khi tạo ra thay đổi thiết kế và bằng chứng có thể kiểm chứng.**

## 3. Tinh thần Privacy by Design và Privacy by Default

**Privacy by Design** nghĩa là xem xét quyền riêng tư từ lúc hình thành nhu cầu, thiết kế kiến trúc, chọn dữ liệu, triển khai, vận hành, sửa đổi đến lúc ngừng xử lý.

**Privacy by Default** nhấn mạnh các lựa chọn và cài đặt mặc định phải được đánh giá để không xử lý dữ liệu rộng hơn mức cần thiết cho mục đích đã xác định, trong phạm vi điều kiện áp dụng. Không nên mặc định bật mọi công cụ theo dõi chỉ vì người dùng có thể tìm thấy nút tắt.

### 3.1. Ba thời điểm khác nhau

| Thời điểm | Câu hỏi | Kết quả mong đợi |
| --- | --- | --- |
| **Discovery / thiết kế** | Có cần dữ liệu đó và mục đích đó không? | Loại bỏ tính năng hoặc dữ liệu không cần, chọn phương án ít rủi ro |
| **Trước phát hành** | Điều kiện, kiểm soát và bằng chứng đã đáp ứng chưa? | Quyết định go/no-go có phạm vi, lý do và owner |
| **Sau phát hành** | Dữ liệu thực tế và cách sử dụng có còn như đã duyệt? | Theo dõi, sửa sai, phát hiện drift về mục đích/luồng dữ liệu |

Một buổi review trước phát hành **không thể sửa hoàn toàn** việc thiết kế sai từ đầu. Nếu pipeline đã phát tán dữ liệu vào nhiều hệ thống, việc sửa có thể khó hơn nhiều so với chọn đúng data schema khi thiết kế.

### 3.2. Privacy review như một vòng lặp

~~~~mermaid
flowchart LR
    A[Ý tưởng và mục đích] --> B[Data map và đánh giá tác động]
    B --> C[Thiết kế tối thiểu và mặc định]
    C --> D[Triển khai kiểm soát]
    D --> E[Pre-release privacy gate]
    E --> F{Đủ điều kiện theo phạm vi?}
    F -->|Chưa| G[Sửa thiết kế / bằng chứng / quy trình]
    G --> D
    F -->|Đủ| H[Phát hành có kiểm soát]
    H --> I[Giám sát và phản hồi]
    I --> A
~~~~

**Lưu ý:** sơ đồ không có nghĩa mọi dự án chỉ đi qua gate một lần. Thêm mục đích, nguồn dữ liệu, người nhận hoặc mô hình mới có thể yêu cầu đánh giá lại ngay cả khi phần mềm chưa đổi phiên bản lớn.

## 4. Thay đổi nào phải kích hoạt đánh giá?

Không phải mọi thay đổi CSS đều cần một quy trình giống như ra mắt hệ thống suy luận tác động lớn. Nên có **cơ chế phân loại thay đổi theo tín hiệu privacy**.

### 4.1. Các tín hiệu kích hoạt

| Thay đổi | Vì sao cần xem xét? | Ví dụ |
| --- | --- | --- |
| **Thu thập trường mới** | Thay đổi tính cần thiết, thông báo, quyền và rủi ro | Thêm ngày sinh, vị trí, thông tin sức khỏe |
| **Nguồn dữ liệu mới** | Có thể làm thay đổi kỳ vọng và nguồn gốc | Đồng bộ hồ sơ từ một đối tác |
| **Mục đích xử lý mới** | Có thể không cùng điều kiện với mục đích cũ | Dùng tiến độ học để quảng cáo |
| **Liên kết dữ liệu** | Tăng khả năng nhận diện/suy luận | Ghép sự kiện học với dữ liệu thiết bị |
| **Mô hình hoặc logic ra quyết định mới** | Tạo nhãn, dự đoán hoặc hệ quả mới | Chấm điểm nguy cơ ngừng học |
| **Bên nhận/SDK mới** | Có nơi nhận dữ liệu và điều kiện chia sẻ mới | Dịch vụ gửi email, phân tích, công cụ AI |
| **Chuyển địa điểm xử lý** | Có thể thay đổi nghĩa vụ và rủi ro chuyển dữ liệu | Đổi khu vực cloud hoặc nhà thầu phụ |
| **Vai trò/quyền truy cập mới** | Thay đổi ai xem và dùng được dữ liệu | Cho cố vấn xem điểm suy luận |
| **Retention, backup, export mới** | Dữ liệu tồn tại lâu hoặc ở nơi khác | Thêm lưu trữ sự kiện dài hạn |
| **Thay đổi mặc định/consent** | Có thể ảnh hưởng sự tự chủ và điều kiện xử lý | Bật tracking mặc định cho tài khoản mới |
| **Quy trình quyền mới hoặc thay đổi** | Có thể gây bỏ sót hoặc xử lý nhầm | Chuyển yêu cầu xóa sang vendor |
| **Sự cố hoặc phát hiện dữ liệu ngoài phạm vi** | Cần đánh giá lại mục đích và kiểm soát | SDK gửi payload dư dữ liệu |

### 4.2. Quyết định phạm vi rà soát

Một thay đổi có thể được đánh dấu:

- **Không làm thay đổi xử lý dữ liệu cá nhân đã xác minh:** ghi nhận lý do và phạm vi kiểm tra.
- **Có ảnh hưởng giới hạn:** rà soát đúng hoạt động và phụ thuộc liên quan.
- **Có ảnh hưởng đáng kể hoặc chưa rõ:** mở đánh giá đầy đủ, xem xét PIA/DPIA và đưa vào release gate có người thẩm định.

Phân loại này là **đề xuất quản trị**, không phải thang phân hạng pháp lý cố định. Đừng đặt “mức thấp” chỉ vì dữ liệu không có tên; ID, IP, embedding và dữ liệu suy luận có thể vẫn liên kết với cá nhân.

## 5. Đầu vào tối thiểu của một đợt review

Trước khi hỏi “đã an toàn để phát hành chưa?”, nhóm dự án cần cung cấp mô tả **thực tế và kiểm chứng được**:

1. Tên thay đổi, phạm vi release và môi trường sẽ chạy.
2. Mục đích nghiệp vụ và giá trị với cá nhân.
3. Nhóm người có dữ liệu; có người không trực tiếp dùng dịch vụ không?
4. Dữ liệu được cung cấp, quan sát, suy luận, nhận từ nguồn khác.
5. Luồng dữ liệu từ lúc thu đến nơi lưu, báo cáo, bản sao và kết thúc.
6. Người và hệ thống có quyền truy cập, các bên nhận hoặc nhà cung cấp.
7. Những thay đổi về điều kiện xử lý, thông báo, lựa chọn và quyền.
8. Cấu hình mặc định, thời hạn/tiêu chí lưu, xóa và khôi phục.
9. Khả năng ảnh hưởng đến cá nhân, mức độ không chắc chắn.
10. Kết quả kiểm thử, phần chưa có bằng chứng, người chịu trách nhiệm và kế hoạch khắc phục.

### 5.1. Không đánh giá dựa vào slide ý tưởng

Một sơ đồ đẹp trong tài liệu thiết kế **không đủ** nếu runtime vẫn chạy SDK khác, ghi full payload vào log hoặc tạo dữ liệu dẫn xuất ngoài phạm vi. Bản review nên đối chiếu cả:

- **Thiết kế dự kiến:** sơ đồ, contract, feature flags và chính sách.
- **Triển khai hiện hữu:** code, cấu hình, schema, network request, job, queue, quyền truy cập.
- **Bằng chứng vận hành:** test, kết quả đối soát, quản trị vendor, monitoring và workflow hỗ trợ.

Các khác biệt phải được ghi thành **issue có owner**, không chỉ đóng bằng một ghi chú “sẽ kiểm tra sau”.

## 6. Bản đồ luồng dữ liệu trước phát hành

Privacy review cần nhìn toàn chuỗi, không chỉ database chính.

### 6.1. Ví dụ luồng gợi ý bài học

~~~~mermaid
flowchart TD
    U[Người học] --> UI[Web / ứng dụng]
    UI --> API[API tài khoản và tiến độ]
    UI --> SDK[Telemetry SDK]
    API --> DB[(DB tài khoản / tiến độ)]
    API --> Q[(Event queue / retry / DLQ)]
    Q --> ETL[Consumer / biến đổi]
    ETL --> WH[(Warehouse)]
    ETL --> FS[(Feature store)]
    FS --> ML[Dịch vụ gợi ý]
    ML --> OUT[Danh sách gợi ý]
    OUT --> UI
    OUT --> LOG[(Log / cache dự đoán)]
    SDK --> EXT[Nhà cung cấp phân tích]
    DB --> BK[(Backup / replica)]
    WH --> EXP[Tệp báo cáo / bản export]
    EXP --> TEAM[Người nhận báo cáo]
    EXT --> MAP[Danh mục bên nhận]
    BK --> MAP
    LOG --> MAP
    TEAM --> MAP
    FS --> MAP
~~~~

Sơ đồ chỉ là minh họa. Trong hệ thống thật, không nên kết luận rằng mọi đối tác đều nhận tất cả dữ liệu hoặc tất cả dòng trong bảng đều chứa PII. Cần ghi rõ **payload, mục đích, ID liên kết, quyền và thời hạn/tiêu chí** của từng đường truyền.

### 6.2. Bảng kiểm kê theo luồng

| Điểm xử lý | Dữ liệu có thể có | Mục đích | Câu hỏi trước phát hành |
| --- | --- | --- | --- |
| Form và API | Email, mục tiêu, tiến độ | Tài khoản và chức năng học | Có trường thừa hoặc trường bị gửi ngoài mục đích? |
| SDK | Sự kiện, ID thiết bị, IP, metadata | Phân tích hoặc theo dõi lỗi | Đã kiểm tra payload thật, điều kiện và bên nhận chưa? |
| Queue/DLQ | Event gắn ID người học | Xử lý bất đồng bộ | Retention, replay, quyền consumer và xử lý xóa? |
| Warehouse | Sự kiện, bảng dẫn xuất, dữ liệu tổng hợp | Báo cáo | Ai có thể drill-down tới người học? |
| Feature store | Biến đặc trưng liên kết tài khoản | Gợi ý hoặc dự đoán | Có dữ liệu nhạy cảm/proxy? Retention? |
| Model service | Input, output, log | Phục vụ suy luận | Bên nhận nào, output ảnh hưởng tới ai, có lưu input? |
| Cache/replica | Bản đọc và kết quả cũ | Hiệu năng | Lệnh sửa/xóa có đồng bộ không? |
| Backup | Snapshot lịch sử | Phục hồi | Giữ theo chính sách nào, restore có tái sinh dữ liệu không? |
| Export/BI/email | CSV, báo cáo, thông báo | Hỗ trợ nghiệp vụ | Quyền mở, tệp tạm, người nhận và khả năng thu hồi? |
| Vendor/subprocessor | Payload theo tích hợp | Dịch vụ thuê ngoài | Có hợp đồng, vai trò, chuyển dữ liệu và quy trình quyền phù hợp? |

### 6.3. Không chỉ tìm tên hoặc email

Việc xóa cột tên không đủ để loại bỏ khả năng nhận diện nếu mã tài khoản, vị trí, lịch sự kiện hoặc bảng đối chiếu vẫn liên kết được về cá nhân. Khi kiểm kê, hãy xem:

- Định danh trực tiếp và định danh gián tiếp.
- Dữ liệu quan sát, metadata và dữ liệu suy luận.
- Bảng ánh xạ, khóa nối và log liên quan.
- Số nhóm nhỏ có nguy cơ nhận diện lại trong báo cáo tổng hợp.
- Dữ liệu người khác xuất hiện trong nội dung người học cung cấp.

## 7. Kiểm tra mục đích, cơ sở xử lý và minh bạch

### 7.1. Mỗi hoạt động cần một mục đích đủ rõ

Cùng tiến độ học tập có thể được dùng cho:

1. Lưu bài để người học tiếp tục.
2. Đề xuất bài ôn.
3. Tính thống kê chất lượng nội dung.
4. Tạo tín hiệu để cố vấn hỗ trợ.
5. Chọn đối tượng quảng bá một khóa học khác.

Không thể chỉ ghi **“nâng cao trải nghiệm”** rồi mặc định mọi hoạt động trên dùng cùng một cơ sở, cùng quyền truy cập và cùng thời hạn.

### 7.2. Ma trận mục đích trước release

| Hoạt động | Dữ liệu dự kiến | Cơ sở/điều kiện cần đánh giá | Rủi ro nếu thiếu kiểm soát |
| --- | --- | --- | --- |
| Lưu tiến độ | ID tài khoản, bài đã hoàn thành | Xác định theo luật và quan hệ dịch vụ áp dụng | Thu quá nhiều sự kiện hoặc giữ không cần thiết |
| Gợi ý bài ôn | Mục tiêu, bài đã hoàn thành, kết quả suy luận | Xem mục đích, tính cần thiết, lựa chọn và điều kiện | Suy luận sai hoặc dùng kết quả ngoài phạm vi |
| Báo cáo nhóm | Số liệu tổng hợp và dữ liệu thô cần thiết | Xem cơ sở và cách tổng hợp, nhóm nhỏ | Tái nhận diện hoặc nhân viên truy cập dữ liệu thô |
| Gửi email | Địa chỉ nhận và nội dung cần gửi | Phân biệt thông báo dịch vụ và tiếp thị nếu liên quan | Dùng email sang mục đích mới ngoài điều kiện |
| Chống gian lận | Tín hiệu đăng nhập tối thiểu | Đánh giá mục đích, điều kiện, lưu và quyền | Giám sát quá mức hoặc kết luận sai |

**Không tự kết luận rằng mọi hoạt động đều cần đồng ý, hoặc chỉ cần có đồng ý là đủ.** Cơ sở và điều kiện phải được người có thẩm quyền đánh giá theo hoạt động, dữ liệu, đối tượng và luật áp dụng.

### 7.3. Câu hỏi về consent và lựa chọn

Nếu hoạt động dựa trên sự đồng ý:

- Người dùng đã được thông báo **đúng mục đích, loại dữ liệu và bên nhận** chưa?
- Lựa chọn có đáp ứng điều kiện áp dụng, không bị gộp sai hoặc đánh lừa?
- Có ghi nhận trạng thái gắn với phạm vi/phiên bản khi cần chứng minh?
- Thay đổi hoặc rút lại có cập nhật **collector, queue, consumer, SDK và vendor** liên quan không?
- Có xử lý sự kiện đã xếp hàng trước khi thay đổi lựa chọn theo đúng phạm vi?

**Một checkbox hiển thị đúng không chứng minh luồng xử lý đã dừng.** Pre-release test phải theo dấu một sự kiện cụ thể đi qua pipeline.

### 7.4. Kiểm tra privacy notice

Đối chiếu bản thông báo tại điểm thu thập và trang chi tiết với:

- Dữ liệu người dùng nhập, hệ thống quan sát và mô hình suy luận.
- Mục đích riêng, cách lựa chọn và hậu quả khi không cung cấp.
- Người nhận, chia sẻ và địa điểm xử lý khi có yêu cầu.
- Thời hạn hoặc tiêu chí lưu theo nhóm hoạt động.
- Quyền cá nhân, kênh thực hiện và các điều kiện/ngoại lệ cần giải thích.
- Hoạt động tự động hóa có tác động, nếu có.

Không được đưa câu **“chúng tôi không chia sẻ dữ liệu”** vào UI trong khi payload đang gửi cho một SDK. Câu chữ ngắn nhưng sai còn gây hiểu nhầm hơn một bản mô tả đầy đủ.

## 8. Kiểm tra tối thiểu hóa dữ liệu theo từng chiều

**Tối thiểu hóa** không chỉ giảm số cột. Cần xem xét:

| Chiều | Câu hỏi | Cách giảm có thể thực hiện |
| --- | --- | --- |
| **Trường** | Có cần email/địa chỉ IP trong event gợi ý? | Chỉ gửi các trường cần thiết |
| **Số bản ghi** | Có cần toàn bộ lịch sử khi chỉ xem giai đoạn gần đây? | Giới hạn phạm vi sự kiện |
| **Độ chi tiết** | Có cần timestamp tới mili-giây? | Theo ngày/tuần khi phù hợp |
| **Số bản sao** | Có cần trích xuất nhiều bảng và file CSV? | Dùng view hoặc truy vấn tổng hợp |
| **Người nhận** | Ai thật sự cần dữ liệu cấp cá nhân? | Quyền theo mục đích, tách báo cáo tổng hợp |
| **Tần suất** | Có cần ghi sự kiện mỗi giây? | Giảm tần suất hoặc xử lý tại thiết bị |
| **Thời gian lưu** | Vì sao giữ dữ liệu thô sau khi đã tổng hợp? | Xác định hạn lưu cho từng kho |
| **Khả năng liên kết** | Có cần khóa nối bền vững giữa các mục đích? | Giới hạn liên kết hoặc giả danh có kiểm soát |

### 8.1. Ví dụ event gửi quá mức

**Event ban đầu:**

~~~~json
{
  "event": "lesson_completed",
  "account_id": "learner-demo-042",
  "email": "learner-42@example.test",
  "full_name": "Learner Example",
  "device_id": "device-demo-1",
  "ip_address": "192.0.2.25",
  "lesson_id": "lesson-108",
  "completion_status": "completed",
  "free_text_notes": "some optional user text"
}
~~~~

Nếu consumer chỉ cần cập nhật tiến độ cho tài khoản, có thể xem xét:

~~~~json
{
  "event": "lesson_completed",
  "account_ref": "learner-demo-042",
  "lesson_id": "lesson-108",
  "completion_status": "completed"
}
~~~~

Không được mặc định event thứ hai đã ẩn danh hoặc hoàn toàn phù hợp pháp luật. **Account_ref vẫn có thể nhận diện cá nhân** thông qua bảng ánh xạ; cần bảo vệ, kiểm soát retention và cơ sở xử lý thích hợp.

### 8.2. So sánh một giải pháp ít thu thập hơn

Đôi khi thay vì gửi sự kiện hành vi chi tiết sang vendor, sản phẩm có thể tính số liệu tổng hợp trong phạm vi hệ thống do mình kiểm soát và chỉ chia sẻ số liệu cần thiết. Cần đánh giá lại **giá trị nghiệp vụ, độ tin cậy, khả năng tái nhận diện và chi phí vận hành**. Giải pháp ít dữ liệu hơn phải được xem xét thực sự, không chỉ ghi “đã cân nhắc” rồi chọn phương án mặc định thu tất cả.

## 9. Kiểm tra privacy defaults và quyền truy cập

### 9.1. Cài đặt mặc định

Ví dụ, khi người học tạo tài khoản:

- Quyền xem tiến độ chỉ dành cho chính người học và những vai trò được xác định theo mục đích.
- Tính năng chia sẻ công khai tiến độ không nên mặc định hiển thị dữ liệu vượt nhu cầu đã thẩm định.
- Những hoạt động tùy chọn cần lựa chọn theo điều kiện pháp lý phải có trạng thái mặc định phù hợp.
- Không tự bật kết nối vendor mà pipeline chưa có căn cứ/điều kiện cho phép.

Không có một cấu hình mặc định áp dụng y hệt cho mọi hoạt động: cần đánh giá theo **mục đích, điều kiện và hệ quả**. Điều trọng yếu là không cho dữ liệu đi rộng hơn chỉ vì người dùng chưa tìm tới mục cài đặt.

### 9.2. Ma trận truy cập theo purpose và role

| Vai trò | Hồ sơ cá nhân | Tiến độ của người học khác | Báo cáo tổng hợp | Điểm suy luận cá nhân |
| --- | --- | --- | --- | --- |
| Người học | Của mình theo chức năng | Không mặc định | Khi được công khai phù hợp | Của mình nếu chức năng cung cấp |
| Giảng viên | Theo phạm vi nhiệm vụ | Học viên thuộc trách nhiệm và mục đích được phép | Khi có nhiệm vụ | Chỉ khi đã đánh giá mục đích/tác động |
| Nội dung học tập | Thường không cần hồ sơ định danh | Thường không cần | Có thể cần | Không mặc định |
| Marketing | Không mặc định | Không mặc định | Tùy mục đích hợp lệ | Không mặc định được sử dụng lại |
| Support | Theo yêu cầu/ticket và quyền tối thiểu | Không truy vấn hàng loạt | Chỉ khi cần | Chỉ theo nghiệp vụ đã được duyệt |

Đây là mẫu gợi ý để thẩm định, **không phải chính sách RBAC có hiệu lực**. Quyền phải được triển khai ở API, database, service account, BI và bản export, không chỉ ẩn nút trong giao diện.

### 9.3. Những bài thử âm tính cần có

- Người B thay account ID trong request để đọc tiến độ A.
- Tenant C dùng link báo cáo của tenant A.
- Nhân viên không thuộc nhóm phụ trách cố mở dashboard score cá nhân.
- Service account gợi ý thử đọc thông tin thanh toán không cần cho mục đích.
- Người dùng tắt tính năng nhưng một job batch vẫn xuất dữ liệu cho vendor.
- Bản export được tạo có thêm hidden sheet hoặc metadata chứa thông tin ngoài phạm vi.

Một thiết kế chỉ vượt qua test trường hợp hợp lệ mà không thử các trường hợp trái quyền **chưa đủ** để đưa ra kết luận sẵn sàng.

## 10. Retention, xóa và khả năng khôi phục

Pre-release review phải xác định **kết thúc vòng đời dữ liệu ngay từ trước khi thu thập**, kể cả khi tính năng chưa có nhiều người dùng.

### 10.1. Retention theo loại dữ liệu và nơi lưu

| Dữ liệu | Có thể lưu ở đâu? | Điều cần xác nhận |
| --- | --- | --- |
| Hồ sơ tài khoản | Primary DB, replica, backup | Thời hạn hoặc tiêu chí, sửa/xóa và restore |
| Sự kiện học tập | Queue, log, warehouse, snapshot | Độ chi tiết, retention theo topic/table, mục đích |
| Dữ liệu gợi ý | Feature store, model logs, cache | Ai đọc, mục đích, tính lại và xử lý yêu cầu |
| Báo cáo | BI, export CSV/XLSX/PDF | Định danh, quyền xem, tệp tạm, lịch kết thúc |
| Dữ liệu nhà cung cấp | Hệ thống vendor, subprocessor | Hợp đồng, quyền, thời hạn và xác nhận thực hiện |
| Hồ sơ DSAR | Ticket, audit, file phản hồi | Giới hạn dữ liệu chứng cứ và thời hạn lưu |

Không tự chọn một con số retention cho toàn bộ dữ liệu chỉ để lấp khoảng trống trong biểu mẫu. Thời hạn hoặc tiêu chí cần **được xác định, thẩm định và thực thi** theo mục đích và nghĩa vụ áp dụng.

### 10.2. Kiểm thử xóa đầu-cuối

Nếu quyền xóa hoặc hạn chế xử lý phù hợp trong tình huống thử:

1. Tạo fixture với dữ liệu ở nguồn chính và những nơi thực sự thuộc phạm vi.
2. Kích hoạt yêu cầu qua kênh hỗ trợ, API hoặc UI đã được xác minh.
3. Xác minh quyền, scope và ngoại lệ.
4. Thực hiện lệnh và đối soát từng dịch vụ, không chỉ dựa vào HTTP 200.
5. Kiểm tra cache, index, queue, warehouse và bản xuất theo chính sách.
6. Mô phỏng replay hoặc restore trong sandbox; dữ liệu cũ không được tái sử dụng trái trạng thái hiện hành.
7. Kiểm tra phản hồi người dùng **không tuyên bố đã hoàn tất vượt bằng chứng**.

Một bản backup được lưu theo lịch có căn cứ **không mặc nhiên là lỗi**, nhưng cần quản trị quyền truy cập, lịch kết thúc và cách khôi phục để tránh đưa dữ liệu bị hạn chế trở lại luồng sử dụng trái phạm vi.

### 10.3. Chống data resurrection

**Data resurrection** xảy ra khi thông tin cũ xuất hiện lại sau sửa/xóa/hạn chế, chẳng hạn consumer replay event cũ hoặc job import bản snapshot vào nguồn đang hoạt động.

Trong review, hãy hỏi:

- Có version/tombstone hoặc quy tắc ngăn cập nhật cũ ghi đè mới không?
- Các consumer có kiểm tra trạng thái quyền hoặc mục đích khi xử lý sự kiện đến muộn không?
- Có quy trình đối soát sau restore, khôi phục thảm họa hoặc di chuyển dữ liệu không?
- Bản export và vendor có cơ chế phối hợp cần thiết theo điều kiện áp dụng không?

## 11. Bên thứ ba, SDK, chia sẻ và xử lý ở nơi khác

Thêm SDK không đơn thuần là thay thư viện. Nó có thể thay đổi nơi nhận dữ liệu, loại thông tin gửi đi và mục đích xử lý.

### 11.1. Câu hỏi due diligence trước tích hợp

| Nhóm | Câu hỏi |
| --- | --- |
| **Vai trò** | Đơn vị nào xử lý, vai trò và trách nhiệm theo quy định liên quan là gì? |
| **Payload** | Những trường nào thật sự gửi đi, cả tự động và trong trường hợp lỗi? |
| **Mục đích** | Bên nhận được xử lý vì nhiệm vụ nào, có sử dụng tiếp cho mục đích riêng không? |
| **Nhà thầu phụ** | Có các nhà cung cấp tiếp theo nhận dữ liệu hoặc truy cập không? |
| **Địa điểm** | Dữ liệu được lưu/chuyển/xử lý ở đâu; có điều kiện pháp lý bổ sung không? |
| **Kiểm soát** | Phân quyền, mã hóa, thông báo sự cố và giới hạn truy cập ra sao? |
| **Vòng đời** | Dữ liệu có được trả/xóa/hạn chế sau khi ngừng dịch vụ hoặc nhận yêu cầu phù hợp không? |
| **Bằng chứng** | Cấu hình, test payload, tài liệu, hợp đồng và cơ chế xác minh nào có thể kiểm tra? |

### 11.2. Kiểm thử network thật và trạng thái lựa chọn

Trong môi trường kiểm soát, kiểm tra request tạo bởi SDK:

- Khi mới mở ứng dụng trước khi có thao tác liên quan.
- Khi người dùng bật/tắt tính năng hoặc thay lựa chọn.
- Khi ứng dụng offline rồi kết nối lại và gửi sự kiện tồn đọng.
- Khi phát sinh exception/log tự động.
- Khi người dùng đăng xuất, chuyển tài khoản hoặc xóa tài khoản.

Đừng chỉ kiểm tra hàm gọi SDK trong code. Thư viện có thể tự thu metadata hoặc gửi dữ liệu theo cấu hình mặc định không được mô tả trong tài liệu sản phẩm.

### 11.3. Không đồng nhất chứng nhận bảo mật với sự phù hợp privacy

Một chứng nhận hoặc báo cáo kiểm toán của nhà cung cấp có thể hỗ trợ xác minh một số kiểm soát bảo mật trong phạm vi của họ. Nó **không tự chứng minh** mục đích xử lý của sản phẩm, điều kiện chia sẻ, việc sử dụng tiếp dữ liệu hoặc quyền của cá nhân đã được đáp ứng.

## 12. Mô hình phân tích, suy luận và quyết định tự động

Trước khi phát hành model hoặc analytics mới, cần làm rõ:

- Dữ liệu đầu vào, feature, embedding, dữ liệu được quan sát/suy luận có liên kết tới cá nhân không?
- Mục đích huấn luyện có khác với mục đích suy luận hiện tại?
- Output được hiển thị cho ai và có ảnh hưởng đến cơ hội, quyền lợi hoặc cách đối xử với cá nhân không?
- Score có được hiệu chỉnh, metric có phản ánh cách dùng thật và lỗi theo nhóm không?
- Có kênh phản hồi, sửa dữ liệu đầu vào hoặc xem xét kết quả theo quyền áp dụng không?
- Mô hình, log input/output, feature store và bản snapshot được giữ và kiểm soát thế nào?

### 12.1. Hai mức tác động khác nhau

**Gợi ý bài ôn:** người học có thể bỏ qua. Rủi ro thường tập trung vào dữ liệu đầu vào, sự minh bạch, độ chính xác, bên nhận và mục đích dùng tiếp.

**Điểm xét học bổng:** mô hình có thể tác động đến cơ hội đáng kể. Cần đánh giá sâu hơn về cơ sở/điều kiện, sai lệch, mức tự động hóa, sự tham gia thực chất của con người, biện pháp bảo vệ và nghĩa vụ pháp lý theo hoàn cảnh.

Không nên cho mô hình được duyệt để **gợi ý nội dung** tự động sử dụng score để **từ chối học bổng**, kể cả khi không thay đổi thuật toán. Đó là **thay đổi mục đích và hệ quả**, phải được rà soát riêng.

### 12.2. Minh bạch không đồng nghĩa công bố toàn bộ mã nguồn

Người có dữ liệu cần được thông tin về hoạt động, tác động và quyền theo điều kiện áp dụng. Họ không nhất thiết cần từng trọng số mô hình. Một bảng feature importance cũng **không tự chứng minh quan hệ nhân quả**, và không thay thế sự kiểm chứng về tính công bằng hoặc quyền riêng tư.

## 13. Xác định mức rủi ro và nhu cầu đánh giá tác động

Một hoạt động **privacy risk triage** giúp phân bổ nguồn lực đánh giá đúng nơi. Với trường hợp có nghĩa vụ **PIA/DPIA** hoặc thẩm định tương tự theo quy định áp dụng, cần thực hiện đúng yêu cầu đó; không coi điểm rủi ro nội bộ thay cho nghĩa vụ pháp lý.

### 13.1. Những câu hỏi định hướng

1. **Quy mô:** số người bị ảnh hưởng, tần suất và lượng dữ liệu?
2. **Tính nhạy cảm:** dữ liệu trực tiếp hoặc suy luận có thể tiết lộ điều nhạy cảm?
3. **Khả năng nhận diện:** liên kết qua hệ thống và theo thời gian dễ đến đâu?
4. **Tính bất ngờ:** người dùng có thể hợp lý dự đoán mục đích và cách sử dụng không?
5. **Mức độ tự nguyện:** cá nhân có lựa chọn thực chất khi được yêu cầu không?
6. **Tác động:** có rủi ro mất cơ hội, phân biệt đối xử, giám sát ngoài mong đợi hoặc gây thiệt hại?
7. **Khả năng đảo ngược:** kết quả sai có thể sửa, dừng hoặc khắc phục trước khi gây hậu quả không?
8. **Người nhận:** dữ liệu được chuyển cho bao nhiêu đơn vị và nơi xử lý?
9. **Vòng đời:** dữ liệu lan sang backup, event, export hoặc mô hình khó thu hồi không?
10. **Người dễ bị ảnh hưởng:** có người chưa thành niên hoặc nhóm cần bảo vệ đặc thù không?

### 13.2. Ma trận rủi ro minh họa

| Tình huống | Khả năng / phạm vi | Mức tác động tiềm tàng | Hướng phản ứng |
| --- | --- | --- | --- |
| Lưu tiến độ tối thiểu, chỉ người học xem | Giới hạn | Thường thấp hơn, vẫn cần kiểm soát | Rà soát dữ liệu, quyền, notice, retention |
| SDK gửi ID thiết bị cho vendor khi chưa rõ mục đích | Có thể rộng và ẩn | Rủi ro giám sát/chia sẻ ngoài kỳ vọng | Dừng phát dữ liệu không rõ, xác minh điều kiện và payload |
| Dashboard hiện nhãn “nguy cơ bỏ học” cho nhiều người | Có suy luận và chia sẻ | Có thể ảnh hưởng cách đối xử | Đánh giá tác động, vai trò xem, giải thích và phản hồi |
| Tự động từ chối học bổng bằng model | Có thể tác động cơ hội đáng kể | Cao trong bối cảnh giả định | Không phát hành trước khi thẩm định điều kiện và safeguards phù hợp |
| Export dữ liệu cá nhân của nhiều lớp qua link công khai | Phạm vi rộng | Rủi ro lộ dữ liệu | Chặn phát hành và sửa quyền/kênh tải |

Đây là đánh giá **định tính nhằm ưu tiên**, không phải kết luận pháp lý hay điểm rủi ro chuẩn. Một trường hợp “rủi ro thấp” vẫn cần đáp ứng các nghĩa vụ liên quan.

### 13.3. Không lấy lời hứa để giảm điểm rủi ro

“Chúng tôi sẽ xóa sau 30 ngày” không phải biện pháp đã có nếu job xóa chưa được triển khai và test. “Chỉ người được phép xem” không có giá trị như bằng chứng nếu nhân viên marketing vẫn truy vấn được dashboard.

Mỗi biện pháp giảm rủi ro cần:

- Owner thực hiện.
- Hành vi kỹ thuật/quy trình rõ.
- Test hoặc bằng chứng xác minh.
- Ngày, phiên bản và phạm vi áp dụng.
- Tình trạng chưa hoàn thành, hoàn thành hoặc cần đánh giá lại.

## 14. Bảng kiểm soát (control-to-evidence matrix)

Một review có thể dùng bảng đối chiếu để không biến các câu trả lời “Có/Không” thành cảm giác an toàn giả.

| Kiểm soát | Bằng chứng kỳ vọng | Ai xác nhận? | Thời điểm kiểm tra |
| --- | --- | --- | --- |
| Mục đích được xác định | Danh mục hoạt động, điều kiện đã thẩm định | Product + Privacy/Legal | Khi thiết kế/đổi mục đích |
| Thu thập tối thiểu | Schema, request, thử payload, so sánh phương án | Engineering + Data | Trước phát hành |
| Thông báo đúng | Bản notice, điểm hiển thị, đối chiếu runtime | Product/UX + Privacy | Trước khi dữ liệu được thu |
| Quyền và trạng thái lựa chọn | Test thu thập/xử lý khi bật/tắt, event/retry | Engineering + QA + Privacy | Trước phát hành |
| Phân quyền | Role matrix, negative tests, kiểm tra tenant | Security + Engineering | Trước phát hành |
| Vendor và bên nhận | Data flow, hợp đồng, cấu hình, test payload | Vendor owner + Privacy | Trước khi kích hoạt tích hợp |
| Retention | Chính sách có căn cứ, cấu hình, thử vòng đời | Data/Operations | Trước phát hành và định kỳ |
| Sửa/xóa/DSAR | E2E theo phạm vi trên nguồn và bản liên quan | Operations + Engineering | Trước phát hành nếu thay đổi luồng |
| Phân tích/model | Model card, test chất lượng, tác động và giới hạn | Data Science + Product + Privacy | Trước triển khai model |
| Incident/rollback | Runbook, quyền tắt luồng, diễn tập hợp lý | SRE + Security + Product | Trước phát hành |
| Bằng chứng và sign-off | Hồ sơ phát hành, issue còn lại và quyết định | Những người có thẩm quyền | Tại release gate |

### 14.1. Tính chất của bằng chứng

Ưu tiên bằng chứng:

- Có thể truy ngược đến phiên bản build, cấu hình hoặc chính sách.
- Đã kiểm tra trên luồng **thực sự đại diện** cho phần sẽ phát hành.
- Có phạm vi được nêu: tenant, khu vực, nhóm người dùng, feature flag.
- Không chứa dữ liệu cá nhân thật vượt nhu cầu của hồ sơ đánh giá.
- Thể hiện rõ phần **chưa kiểm chứng hoặc được giả lập**.

Không gọi một tài liệu dự định triển khai là “đã kiểm thử”. Không coi kết quả test trong sandbox là bằng chứng mọi môi trường đang có cùng cấu hình nếu chưa kiểm tra.

## 15. Kiểm thử privacy trước khi bật feature flag

Kiểm thử phải đi từ giao diện người dùng đến **hệ thống downstream** và kết quả vận hành.

### 15.1. Ma trận kịch bản trọng yếu

| ID | Kịch bản | Kỳ vọng trước phát hành |
| --- | --- | --- |
| PR-01 | Người dùng mới chưa dùng tính năng gợi ý | Không phát sinh thu thập ngoài phạm vi mặc định đã thẩm định |
| PR-02 | Người dùng bật tính năng hợp lệ | Chỉ xử lý dữ liệu, mục đích và người nhận đã được phép |
| PR-03 | Người dùng tắt/rút lựa chọn cho mục đích liên quan | Collector/consumer/vendor phản ánh đúng phạm vi thay đổi |
| PR-04 | Sự kiện cũ được retry sau khi thay trạng thái | Không tiếp tục xử lý trái với trạng thái có hiệu lực |
| PR-05 | Người dùng B đoán ID để truy cập dữ liệu A | Bị từ chối, không lộ dữ liệu qua API hoặc lỗi |
| PR-06 | Tenant C mở báo cáo tenant A | Bị từ chối, không truy cập chéo |
| PR-07 | SDK ở trạng thái mặc định mới cài | Payload được đối chiếu, không gửi trường ngoài phạm vi |
| PR-08 | Dữ liệu có trong queue, warehouse và cache | Danh mục bao phủ đúng các hệ thống tham gia |
| PR-09 | Người học yêu cầu sửa tiến độ | Nguồn có thẩm quyền và dẫn xuất cần thiết được cập nhật/hạn chế |
| PR-10 | Yêu cầu xóa thuộc phạm vi đã thẩm định | Đối soát thực tế trên điểm xử lý liên quan, không chỉ HTTP 200 |
| PR-11 | Phát lại event đã cũ sau xóa/sửa | Không tái tạo hoặc ghi đè dữ liệu trái trạng thái hiện hành |
| PR-12 | Vendor timeout khi xử lý yêu cầu | Không ghi hoàn thành giả; có owner và cơ chế theo dõi |
| PR-13 | Xóa hoặc sửa dữ liệu có ngoại lệ lưu giữ hợp lệ trong fixture | Chỉ giữ phần có căn cứ; giới hạn mục đích và quyền |
| PR-14 | Xuất CSV/XLSX/PDF | Không lộ sheet ẩn, metadata, dữ liệu người khác hoặc link công khai |
| PR-15 | Bật logging khi có lỗi SDK | Không phát tán payload nhạy cảm ngoài phạm vi |
| PR-16 | Khôi phục thử từ snapshot trong sandbox | Không đưa dữ liệu đã bị hạn chế vào sử dụng trái phạm vi |
| PR-17 | Thêm role hoặc nhóm support | Quyền tối thiểu, audit và mục đích được xác minh |
| PR-18 | Dịch vụ model tạo score sai do tiến độ lỗi | Có đường sửa nguồn và xử lý kết quả bị ảnh hưởng |
| PR-19 | Người dùng xem privacy notice trên thiết bị nhỏ | Thông tin trọng yếu dễ thấy, link và lựa chọn hoạt động |
| PR-20 | Tắt khẩn cấp feature flag / SDK | Ngừng luồng liên quan theo thiết kế, có kế hoạch cho dữ liệu đã thu |

**Test fixture:** dùng dữ liệu tổng hợp, ít nhất hai người dùng và hai tenant khi hệ thống đa tenant; đặt bản cũ có chủ đích trong queue/cache/warehouse và xác minh nó thật sự tồn tại trước khi chạy test.

### 15.2. Một kịch bản Given–When–Then

~~~~gherkin
Feature: Quyền riêng tư trước khi phát hành tính năng gợi ý

  Scenario: Thay đổi lựa chọn được áp dụng ở các điểm xử lý liên quan
    Given tài khoản thử A có trạng thái và mục đích được cấu hình hợp lệ
    And các luồng SDK và consumer đang trong sandbox kiểm soát
    When A thay đổi lựa chọn theo quy trình đã thẩm định
    And một sự kiện cũ của A được phát lại từ hàng đợi
    Then các điểm xử lý thuộc phạm vi phải dừng không tiếp tục xử lý
    And những điểm còn được phép xử lý tuân thủ đúng phạm vi riêng
    And trạng thái hiển thị và nhật ký đối soát thống nhất với kết quả thật

  Scenario: Người B thử truy cập kết quả gợi ý của A
    Given A và B là hai tài khoản thử có quyền độc lập
    When B gọi endpoint kết quả bằng định danh của A
    Then B không nhận dữ liệu thuộc quyền riêng tư của A
    And hệ thống không lộ metadata nhạy cảm qua thông báo lỗi
~~~~

### 15.3. Mã giả kiểm thử release gate

~~~~python
def privacy_release_gate(change, evidence):
    # Ví dụ mô tả luồng quản trị, không phải bộ quy tắc pháp lý tự động.
    if change.has_personal_data_change and not evidence.data_flow_verified:
        return "BLOCKED: DATA_FLOW_NOT_VERIFIED"

    if change.has_new_purpose and not evidence.purpose_review_approved:
        return "BLOCKED: PURPOSE_REVIEW_MISSING"

    if change.has_new_vendor and not evidence.vendor_scope_verified:
        return "BLOCKED: VENDOR_SCOPE_MISSING"

    if not evidence.high_risk_privacy_tests_passed:
        return "BLOCKED: PRIVACY_TESTS_FAILED"

    if evidence.unresolved_critical_privacy_findings:
        return "BLOCKED: CRITICAL_FINDING_OPEN"

    if evidence.required_impact_review_pending:
        return "BLOCKED: IMPACT_REVIEW_PENDING"

    # Approval vẫn phải do người có thẩm quyền và trong đúng phạm vi.
    return "READY_FOR_AUTHORIZED_HUMAN_DECISION"
~~~~

Đây là **pseudocode**; không được dùng như engine tự quyết định tuân thủ. Một release gate tự động có thể kiểm tra điều kiện kỹ thuật, nhưng đánh giá pháp lý, mức tác động và rủi ro còn lại cần được người có thẩm quyền xem xét.

## 16. Go / Conditional go / No-go

Mục tiêu của review không phải “tìm mọi cách để đạt PASS”. Cần có tiêu chí rõ để quyết định **có triển khai đến dữ liệu/người thật hay chưa**.

### 16.1. Các trạng thái quyết định

| Trạng thái | Ý nghĩa | Điều kiện sử dụng |
| --- | --- | --- |
| **GO** | Các điều kiện và bằng chứng cần thiết cho phạm vi đã xác định đạt | Phát hành đúng phiên bản, vùng, người dùng và mục đích đã duyệt |
| **CONDITIONAL GO** | Chỉ một phạm vi giới hạn được phép khi điều kiện kiểm soát và thẩm quyền cho phép | Feature flag, giới hạn dữ liệu/người dùng, owner, mốc hoàn tất và giám sát |
| **NO-GO** | Không được kích hoạt trong trạng thái hiện tại | Rủi ro/điều kiện bắt buộc chưa giải quyết, bằng chứng trọng yếu thiếu |
| **REVIEW REQUIRED** | Chưa đủ dữ kiện để quyết định | Bổ sung bản đồ, test hoặc thẩm định pháp lý/tác động |

**Conditional go không phải cách hợp thức hóa việc bỏ qua nghĩa vụ bắt buộc.** Không được dùng chấp nhận rủi ro nội bộ để tự miễn cơ sở xử lý, yêu cầu thông báo hay biện pháp bảo vệ pháp lý nếu chúng áp dụng.

### 16.2. Một số tình huống cần xem xét NO-GO nghiêm túc

- Chưa xác định mục đích hoặc điều kiện xử lý cho hoạt động thu dữ liệu mới.
- SDK đã quan sát gửi dữ liệu cá nhân ra ngoài phạm vi dự kiến và chưa thể kiểm soát.
- Có lỗ hổng cho phép truy cập chéo người dùng hoặc tenant.
- Lựa chọn được công bố cho người dùng nhưng hệ thống không thực thi.
- Tính năng có ảnh hưởng đáng kể đến cơ hội cá nhân mà nghĩa vụ/biện pháp bảo vệ vẫn chưa được thẩm định.
- Quy trình xóa/sửa bị lỗi tái tạo dữ liệu từ queue/restore và có thể gây tiếp tục xử lý ngoài phạm vi.
- Nhà cung cấp đang nhận dữ liệu nhưng vai trò/mục đích/điều kiện chưa được xác định.
- Không thể nêu nơi dữ liệu được lưu hoặc ai có quyền truy cập do thiếu data inventory đáng kể.

Ngưỡng và thẩm quyền quyết định cần được tổ chức định nghĩa rõ. Với vấn đề trọng yếu, **tắt luồng dữ liệu có rủi ro** thường an toàn hơn việc phát hành rồi hứa sẽ bổ sung giấy tờ.

### 16.3. Mẫu decision record

~~~~yaml
privacy_release_review:
  change_id: PBD-REVIEW-DEMO-010
  feature: learning_recommendations
  version: candidate-v1
  scope:
    environment: preproduction
    audience: internal_synthetic_testers
  processing_purposes:
    - personalized_learning_suggestions
  evidence:
    data_map: verified_for_test_scope
    notice_review: pending
    lawful_basis_review: pending
    vendor_review: pending
    privacy_impact_review: pending
    rights_e2e_tests: not_complete
    retention_tests: not_complete
  findings:
    - id: P-001
      issue: sdk_payload_exceeds_approved_scope
      severity: blocking
      owner: engineering
  decision:
    status: NO_GO
    rationale: "Chưa đủ điều kiện để phát hành tới dữ liệu thật"
    approver: not_assigned
    revisit_when:
      - finding_P_001_resolved_and_verified
      - required_reviews_complete
~~~~

Đây là hồ sơ **minh họa chưa được phê duyệt**. Không thay các giá trị pending bằng approved nếu chỉ mới có kế hoạch; cần giữ đúng trạng thái và nguồn bằng chứng.

## 17. Phân công trách nhiệm và thời điểm ký duyệt

### 17.1. Vai trò

| Vai trò | Trách nhiệm |
| --- | --- |
| **Product owner** | Mục đích, giá trị, tác động lên người dùng, điều kiện phát hành sản phẩm |
| **Engineering / Architecture** | Luồng dữ liệu, schema, pipeline, quyền, SDK, retention, sửa/xóa và test |
| **Privacy / Legal** | Phạm vi pháp luật, cơ sở/điều kiện xử lý, minh bạch, quyền, nghĩa vụ và ngoại lệ |
| **Security** | Xác thực, phân quyền, an ninh nhà cung cấp, monitoring, incident response |
| **Data / ML** | Feature, dữ liệu suy luận, nguồn huấn luyện, model card, sai lệch và kết quả đầu ra |
| **Design / Content** | Thông báo theo ngữ cảnh, lựa chọn dễ hiểu, khả năng tiếp cận |
| **SRE / Operations** | Cấu hình môi trường, rollback, log, backup, retention và khôi phục |
| **Support / Rights operations** | Kênh yêu cầu quyền, xác minh, điều phối và phản hồi |
| **Release decision owner** | Kết luận go/no-go trong phạm vi thẩm quyền, ghi nhận các điều kiện và rủi ro còn lại |

### 17.2. Giao trách nhiệm theo bằng chứng

Đừng bắt một người chỉ thuộc nhóm QA ký “mọi luật đã được đáp ứng” nếu họ chỉ kiểm tra chức năng. Mỗi người xác nhận đúng **phần mình đủ thông tin và thẩm quyền**:

- Engineering xác nhận payload và hệ thống được kiểm tra.
- Privacy/Legal xác nhận đánh giá pháp lý theo phạm vi chuyên môn.
- Operations xác nhận quy trình quyền và backup hoạt động.
- Product xác nhận mục đích và nội dung người dùng nhìn thấy.
- Người ra quyết định phát hành đối chiếu những phần đã được kiểm chứng với điều kiện phát hành.

### 17.3. Không được ký duyệt chỉ từ một bản release cũ

Nếu bản trước có model A dùng dữ liệu tiến độ, bản mới thêm vị trí thiết bị hoặc vendor B, kết quả duyệt trước **không mặc nhiên bao phủ thay đổi**. Cần đánh giá vùng tác động (impact diff) và điều kiện mới.

## 18. Phát hành có kiểm soát, rollback và giám sát sau release

Một release gate tốt không chấm dứt trách nhiệm khi bấm “Deploy”.

### 18.1. Feature flag không tự bảo đảm luồng dữ liệu dừng

Ẩn giao diện hoặc chặn người dùng truy cập **không nhất thiết dừng**:

- Job batch tự chạy.
- SDK khởi tạo trong nền.
- Event consumer xử lý backlog.
- Kết nối tự động tới vendor.
- Sự kiện được ghi từ phiên bản cũ hoặc ứng dụng offline.

Vì vậy, cờ tắt khẩn cấp cần được kiểm thử ở **điểm thu và điểm xử lý**, không chỉ ở UI.

### 18.2. Canary và phạm vi kiểm soát

Nếu luật/điều kiện cho phép và rủi ro đã được đánh giá, có thể phát hành giới hạn theo:

- Môi trường không có dữ liệu thật.
- Nhóm người dùng nội bộ có dữ liệu tổng hợp.
- Vùng hoặc tenant đã được thẩm định.
- Một mục đích hẹp, trong khi mục đích rủi ro hơn vẫn tắt.

**Không dùng canary với dữ liệu người thật để kiểm chứng một hoạt động chưa có cơ sở xử lý hoặc điều kiện bắt buộc.** Canary là phương tiện giảm phạm vi tác động trong điều kiện đã được cho phép, không phải lý do thử nghiệm ngoài quyền.

### 18.3. Runbook khi phát hiện privacy drift

Privacy drift xảy ra khi luồng xử lý thực tế khác với phạm vi đã đánh giá: ví dụ vendor SDK cập nhật và bắt đầu gửi một trường mới.

Runbook có thể gồm:

1. Phát hiện qua giám sát payload/schema, yêu cầu người dùng, review code hoặc cảnh báo.
2. Xác định phiên bản, khoảng thời gian, dữ liệu và người bị ảnh hưởng.
3. Dừng hoặc giới hạn hoạt động không phù hợp theo thẩm quyền.
4. Bảo toàn bằng chứng cần thiết, đồng thời tránh nhân thêm PII vào ticket.
5. Phối hợp các nhóm kỹ thuật, privacy, legal, security, vendor khi phù hợp.
6. Xác định nghĩa vụ xử lý sự cố, thông báo hoặc khắc phục theo quy định áp dụng.
7. Sửa luồng, xử lý dữ liệu đã đi sai phạm vi, test lại và cập nhật quyết định.

Không tự gọi mọi drift là “sự cố phải công bố”, cũng không tự bỏ qua vì chưa thấy bị truy cập trái phép. Phải đánh giá loại thông tin và nghĩa vụ thực tế.

### 18.4. Tín hiệu giám sát sau phát hành

| Tín hiệu | Có thể giúp phát hiện |
| --- | --- |
| Schema drift và payload mới | Thu thêm trường ngoài inventory |
| New outbound endpoint | SDK hoặc service gửi dữ liệu tới bên nhận khác |
| Quyền đọc tăng bất thường | Role hoặc service account truy cập quá mục đích |
| Job retention thất bại | Dữ liệu bị giữ lâu ngoài thiết kế |
| DSAR pending/failed | Quyền chưa được đáp ứng theo quy trình |
| Model output thay đổi lớn | Mô hình hoặc dữ liệu không còn như lúc đánh giá |
| Tỷ lệ sai lệch của nhóm | Tác động không mong muốn và tính không công bằng cần xem xét |
| Số lần rollback hoặc lỗi consumer | Dữ liệu cũ có thể tái xuất hiện |
| Khiếu nại về minh bạch | Người dùng không hiểu hoặc thông báo không phản ánh sự thật |

## 19. Case study: đánh giá trước phát hành tính năng cá nhân hóa

### 19.1. Bối cảnh dự án

Một nền tảng học đã có:

- Hồ sơ người học gồm email, tên hiển thị và mục tiêu học.
- Dữ liệu tiến độ và điểm luyện tập.
- Dịch vụ email gửi thông báo khóa học.
- Data warehouse cho nhóm nội dung.

Nhóm sản phẩm muốn thêm:

1. **Recommendation service** sử dụng tiến độ học và kết quả luyện tập.
2. **Telemetry SDK** hỗ trợ đo chất lượng gợi ý.
3. **Feature store** và một công cụ BI cho báo cáo kết quả.
4. Cài đặt **“Bật/tắt gợi ý cá nhân hóa”** trên ứng dụng.

Bản mô tả release nói:

> “Dữ liệu đã được mã hóa và chúng tôi tuân thủ hoàn toàn quyền riêng tư. Khi người dùng tắt gợi ý, mọi dữ liệu được xóa vĩnh viễn ngay.”

Đánh giá trước release phải chỉ ra câu này thiếu căn cứ: mã hóa không quyết định cơ sở xử lý; trạng thái tắt chưa có bằng chứng đồng bộ pipeline; lưu giữ dữ liệu theo các mục đích khác nhau cần được phân biệt.

### 19.2. Ghi nhận thay đổi trước/sau

| Khía cạnh | Trước | Sau dự kiến | Câu hỏi |
| --- | --- | --- | --- |
| Dữ liệu | Hồ sơ, tiến độ | Thêm event tương tác và feature dẫn xuất | Có cần toàn bộ event chi tiết? |
| Mục đích | Lưu tiến độ, báo cáo nội dung | Thêm cá nhân hóa và đo chất lượng | Các mục đích có điều kiện xử lý riêng không? |
| Bên nhận | Email vendor và hạ tầng hiện tại | Thêm SDK/vendor phân tích | Payload và hợp đồng thế nào? |
| Quyền | Người học và vai trò hỗ trợ cần thiết | Model service và analyst | Có giới hạn theo purpose? |
| Lưu giữ | Theo cơ sở dữ liệu hiện tại | Feature, model log, cache và export | Có retention, xóa và restore? |
| Trải nghiệm | Hiển thị tiến độ | Gợi ý, nút lựa chọn | Có thông báo và lựa chọn đúng thực tế? |
| Quyền của cá nhân | Quy trình hiện hữu | Thêm dữ liệu suy luận/bản sao | DSAR có bao phủ dữ liệu mới? |

### 19.3. Phát hiện và quyết định

**Phát hiện P-01 — SDK thu quá mức:** payload có mã thiết bị và email khi nhóm phân tích chỉ cần sự kiện tổng hợp. **Hành động:** giới hạn schema/SDK hoặc tạm ngừng tích hợp, test network.

**P-02 — Trạng thái tắt không có hiệu lực downstream:** consumer tiếp tục tạo feature. **Hành động:** thống nhất chính sách theo purpose, sửa consumer và thử event cũ.

**P-03 — Chưa rõ retention:** log suy luận, snapshot và warehouse chưa có thời hạn/tiêu chí lưu. **Hành động:** xác định chính sách, triển khai, đối soát và thử lifecycle.

**P-04 — Quyền truy cập BI quá rộng:** nhân viên nội dung xem được tiến độ từng học viên ngoài nhiệm vụ. **Hành động:** dùng báo cáo tổng hợp, giới hạn quyền và kiểm thử chéo.

**P-05 — Notice chưa mô tả việc huấn luyện và bên nhận:** người học chỉ biết dữ liệu dùng để lưu tiến độ. **Hành động:** đánh giá mục đích/cơ sở, sửa thông báo và kiểm tra điểm hiển thị trước khi xử lý.

**P-06 — DSAR không bao phủ feature store:** yêu cầu sửa/xóa tại database chính không xử lý đầu ra gắn tài khoản. **Hành động:** bổ sung inventory, orchestration và E2E.

Quyết định minh họa: **NO-GO đối với việc bật xử lý dữ liệu người học thật** cho đến khi giải quyết các phát hiện trọng yếu và có bằng chứng. Nhóm có thể tiếp tục kiểm thử trong môi trường tổng hợp được kiểm soát.

### 19.4. Thiết kế bản sửa

- Giảm event về dữ liệu cần cho một chức năng xác định; không gửi email nếu không cần.
- Rà soát việc dùng dữ liệu cho huấn luyện độc lập với suy luận trực tuyến.
- Tách mục đích vận hành và phân tích, với quyền truy cập/điều kiện và retention phù hợp.
- Đưa thông báo ngắn tại điểm bật tính năng, dẫn tới bản chi tiết đã thẩm định.
- Khi trạng thái lựa chọn thay đổi, đồng bộ collector và consumer theo phạm vi áp dụng.
- Giảm truy cập BI đến số liệu tổng hợp; test khả năng nhận diện lại nhóm nhỏ.
- Thiết kế sửa/xóa/hạn chế trong feature store và hệ thống dẫn xuất khi liên quan.
- Bảo đảm rollback có thể dừng SDK, job batch và vendor traffic tương ứng.

### 19.5. Lặp lại bài thử trước GO

| Test | Tình huống | Bằng chứng cần |
| --- | --- | --- |
| 1 | Tạo tài khoản mới, chưa bật gợi ý | Network và event trong phạm vi mặc định |
| 2 | Bật tính năng | Chỉ trường cần thiết tới đúng người nhận |
| 3 | Tắt/đổi lựa chọn | Collector, consumer, backlog và vendor phù hợp trạng thái |
| 4 | Nhân viên content truy vấn bảng cá nhân | Bị chặn ngoài phạm vi quyền |
| 5 | Yêu cầu sửa tiến độ | Dữ liệu nguồn và đầu ra liên quan được xử lý |
| 6 | Yêu cầu xóa có điều kiện | Đối soát nguồn, cache, queue, feature store và bên nhận |
| 7 | Replay event cũ | Không tái tạo hoạt động trái phạm vi |
| 8 | Vendor bị timeout | Có trạng thái chờ, không báo hoàn tất giả |
| 9 | Tắt release flag | Luồng thu/nhận dữ liệu dừng theo phạm vi đã thiết kế |
| 10 | Đọc notice như người học mới | Hiểu dữ liệu nào, mục đích, bên nhận, quyền và lựa chọn |

### 19.6. Tiêu chí nghiệm thu

1. Có danh mục **data flow và processing purpose** được xác minh theo phiên bản.
2. Mọi trường mới có lý do cần thiết, nguồn và nơi nhận, không giữ payload thừa.
3. Cơ sở/điều kiện, thông báo, quyền và nghĩa vụ đã được thẩm định theo phạm vi liên quan.
4. Chức năng lựa chọn được triển khai thật ở frontend và downstream.
5. Bên nhận/SDK được đánh giá, payload và cấu hình kiểm tra trong môi trường đại diện.
6. Quyền truy cập theo role/tenant được thử cả trường hợp trái phép.
7. Retention và quy trình sửa/xóa/hạn chế bao phủ các hệ thống liên quan.
8. Log, backup và replay không gây tái xử lý sai phạm vi.
9. Có hồ sơ rủi ro và quyền phê duyệt phát hành, không giấu công việc chưa hoàn tất.
10. Có runbook tắt/rollback, monitoring và người chịu trách nhiệm sau release.

## 20. Bài tập thực hành

Một nền tảng học muốn ra mắt mô hình **“khả năng hoàn thành chương trình”**. Hệ thống:

- Lấy tiến độ, điểm kiểm tra, khung giờ đăng nhập và loại thiết bị.
- Gọi API của một nhà cung cấp AI để tính score.
- Lưu score trong cache, database và data warehouse.
- Hiển thị score cho giảng viên để “chăm sóc người học”.
- Có kế hoạch dùng score để quyết định ưu tiên học bổng.
- Chưa xác định cách tiếp nhận người học yêu cầu xem lại kết quả.
- Trang thông báo chỉ ghi “chúng tôi dùng dữ liệu để cải thiện dịch vụ”.
- Khi tắt chức năng trên UI, API model vẫn được gọi bởi batch.

### Yêu cầu

1. Tách ít nhất **ba mục đích** đang hoặc dự kiến xuất hiện và chỉ ra vì sao không thể duyệt một lần cho toàn bộ.
2. Lập bảng **data flow** tối thiểu gồm nguồn, feature, model vendor, output, người nhận, bản sao và thời hạn cần xác minh.
3. Tìm ít nhất **tám vấn đề hoặc khoảng trống** có thể khiến release bị giữ lại.
4. Chọn các trường có thể là **proxy** hoặc không cần thiết; đề xuất cách giảm thu thập.
5. Nêu những câu hỏi **pháp lý và đánh giá tác động** cần thẩm định trước khi dùng score cho học bổng.
6. Viết bốn test E2E, ít nhất một bài thử **chéo người dùng/tenant**, một bài thử **tắt tính năng rồi replay event**, một bài thử **sửa dữ liệu nguồn** và một bài thử **vendor timeout**.
7. Đề xuất nội dung thông báo lớp ngắn giúp người học hiểu score là dự đoán chứ không phải kết luận chắc chắn, đồng thời ghi rõ phần nào cần xác minh trước khi công bố.
8. Tạo một quyết định **GO/NO-GO/CONDITIONAL GO** có owner, những bằng chứng còn thiếu, phạm vi và điều kiện xem xét lại.
9. Thiết kế runbook khi phát hiện nhà cung cấp bắt đầu lưu một trường dữ liệu chưa có trong inventory.
10. Nêu cách kiểm tra rằng **bản review không chỉ là giấy tờ**, mà đã làm thay đổi cấu hình và hệ thống thật.

<details>
<summary>Gợi ý đối chiếu</summary>

- Mục đích có thể gồm gợi ý/hỗ trợ học tập, phân tích chất lượng và ưu tiên học bổng. Mỗi mục đích khác nhau về dữ liệu, bên nhận và tác động; không nên gộp thành “cải thiện dịch vụ”.
- Rủi ro gồm: dữ liệu giờ truy cập/thiết bị không rõ tính cần thiết, biến proxy, vendor AI và địa điểm xử lý, thiếu notice/cơ sở, score sai, dùng lại score cho học bổng, quyền truy cập quá rộng, tắt UI nhưng batch vẫn chạy, retention không rõ, chưa có đường sửa/xem xét, cache/warehouse không trong quy trình quyền, model log có thể lưu PII.
- Trước khi dùng score cho học bổng, cần đánh giá tác động đáng kể, phạm vi quyết định tự động, tính cần thiết/công bằng, minh bạch, cơ sở hoặc điều kiện pháp lý, human review thực chất và quyền liên quan theo luật áp dụng.
- Test nên tạo synthetic user A/B/C và vendor sandbox, xác minh trạng thái trước/sau ở các hệ thống. Không chỉ kiểm tra API trả 200.
- Một đoạn thông báo để thẩm định có thể là: “Hệ thống có thể sử dụng một số dữ liệu tiến độ đã xác định để tạo tín hiệu giúp giảng viên nhận biết nhu cầu hỗ trợ. Tín hiệu có thể sai và không phải kết luận về năng lực. Bạn có thể tìm hiểu mục đích, người được xem và cách phản hồi tại phần thông tin tính năng.” Chỉ dùng nếu phản ánh đúng hệ thống và nghĩa vụ áp dụng.
- Với hiện trạng nêu trong đề, **NO-GO cho việc dùng dữ liệu thật** là hướng thận trọng cho đến khi đánh giá và sửa các điểm trọng yếu; tiếp tục test trong môi trường có kiểm soát. Conditional go không thể thay thế cơ sở hoặc nghĩa vụ bắt buộc.
- Kiểm chứng kết quả sửa gồm schema event tối thiểu, network request thực, test quyền, đồng bộ trạng thái lựa chọn, retention job chạy đúng, DSAR E2E và bằng chứng phê duyệt theo scope.

</details>

## 21. Checklist privacy trước phát hành

### A. Mục đích và phạm vi

- [ ] Mục đích xử lý và giá trị cho người dùng được mô tả **cụ thể**, không chỉ “nâng cao trải nghiệm”.
- [ ] Thay đổi đã được phân loại: trường dữ liệu, nguồn, mục đích, bên nhận, quyền, retention, model hay default.
- [ ] Có người chịu trách nhiệm của từng hoạt động và nhóm người có dữ liệu.
- [ ] Cơ sở/điều kiện và nghĩa vụ theo phạm vi pháp luật liên quan đã được thẩm định.
- [ ] Mục đích sử dụng tiếp dữ liệu được đánh giá riêng; không mặc định được phép từ mục đích ban đầu.

### B. Dữ liệu và thiết kế

- [ ] Có sơ đồ dữ liệu thực tế gồm API, SDK, queue, cache, log, warehouse, backup, export và vendor.
- [ ] Dữ liệu được phân loại **cung cấp, quan sát, dẫn xuất và suy luận**.
- [ ] Từng trường có lý do cần thiết, độ chi tiết và thời hạn phù hợp.
- [ ] Các thiết lập mặc định đã được rà soát, không thu/chia sẻ dữ liệu rộng hơn mức cho phép.
- [ ] Các quyền đọc/ghi, tenant isolation và service account được đối chiếu với mục đích.
- [ ] Các mô hình và tính năng tự động đã được đánh giá theo dữ liệu, độ chính xác, tác động và giới hạn.

### C. Minh bạch và quyền

- [ ] Privacy notice, point-of-collection notice và giao diện lựa chọn **phản ánh đúng runtime**.
- [ ] Khi dùng consent, cách thu thập/ghi nhận/thay đổi/rút lại đáp ứng điều kiện áp dụng.
- [ ] Người dùng có đường thực hiện quyền, kênh hỗ trợ và thông tin rõ ràng.
- [ ] Quy trình quyền được thử trên các nguồn và bản liên quan, có kiểm soát ngoại lệ.
- [ ] Không có lời hứa “100%”, “luôn ẩn danh”, “không bao giờ chia sẻ”, “xóa ngay” thiếu căn cứ.

### D. Chia sẻ và vòng đời

- [ ] Bên nhận/SDK/vendor đã được kiểm kê, xác minh payload, vai trò và điều kiện xử lý.
- [ ] Các yêu cầu về chuyển dữ liệu hoặc nhà thầu phụ đã được xem xét khi liên quan.
- [ ] Có retention/tiêu chí xóa riêng cho database, queue, log, feature store, snapshot và export.
- [ ] Đã thử tình huống sửa/xóa/hạn chế và dữ liệu cũ quay lại từ replay/restore.
- [ ] Backup và bản xuất không bị bỏ qua vì nằm ngoài luồng truy vấn thường ngày.

### E. Bằng chứng và release gate

- [ ] Kiểm thử dùng dữ liệu tổng hợp, có positive/negative/security/E2E phù hợp rủi ro.
- [ ] Những bằng chứng bắt buộc có phạm vi, phiên bản, owner, thời điểm và kết quả kiểm chứng.
- [ ] PIA/DPIA hoặc đánh giá tác động khác đã được thực hiện khi nghĩa vụ/rủi ro yêu cầu.
- [ ] Những phát hiện nghiêm trọng có người xử lý; chưa được đánh dấu resolved nếu chưa retest.
- [ ] Quyết định **GO / CONDITIONAL GO / NO-GO** có lý do, phạm vi và thẩm quyền rõ.
- [ ] Feature flag, kill switch, rollback và giám sát các luồng dữ liệu đã được kiểm tra.
- [ ] Có kế hoạch đánh giá lại khi thay mục đích, model, schema, vendor, quyền, retention hoặc quy định.

## 22. Thuật ngữ cần ghi nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Privacy by Design** | Tích hợp bảo vệ quyền riêng tư từ hình thành nhu cầu, thiết kế đến vận hành và kết thúc |
| **Privacy by Default** | Cài đặt mặc định được thiết kế để không xử lý rộng hơn mức cần thiết/được phép theo bối cảnh |
| **Pre-release privacy review** | Đánh giá phạm vi xử lý, kiểm soát, bằng chứng và quyết định trước khi triển khai |
| **Release gate** | Điểm kiểm soát quyết định cho phép, giới hạn hoặc chặn phát hành |
| **Processing purpose** | Mục đích cụ thể mà một hoạt động xử lý dữ liệu phục vụ |
| **Lawful basis / processing condition** | Cơ sở hoặc điều kiện xử lý theo luật áp dụng; không đồng nhất giữa mọi quốc gia |
| **Data minimization** | Giới hạn trường, bản ghi, độ chi tiết, người nhận, bản sao, tần suất và thời gian lưu |
| **Data inventory / lineage** | Danh mục và đường đi/nguồn gốc của dữ liệu qua hệ thống |
| **Data subject rights / DSAR** | Các quyền và yêu cầu liên quan dữ liệu cá nhân, phạm vi phụ thuộc luật áp dụng |
| **PIA / DPIA** | Đánh giá tác động/rủi ro quyền riêng tư và bảo vệ dữ liệu khi phù hợp |
| **Privacy default / feature flag** | Cài đặt mặc định / cơ chế kiểm soát bật tắt một khả năng trong release |
| **Retention / deletion** | Thời hạn/tiêu chí giữ dữ liệu và kết thúc xử lý theo điều kiện phù hợp |
| **Data resurrection** | Dữ liệu cũ xuất hiện lại sau sửa/xóa/hạn chế do replay, bản sao hoặc khôi phục |
| **Subprocessor** | Đơn vị tham gia xử lý tiếp dữ liệu cho một bên xử lý theo quan hệ liên quan |
| **Residual risk** | Rủi ro còn lại sau biện pháp bảo vệ; cần xác định owner và mức chấp nhận phù hợp |
| **Go / No-go** | Quyết định phát hành hoặc chặn dựa trên điều kiện, bằng chứng và thẩm quyền |
| **Privacy drift** | Luồng xử lý thực tế thay đổi so với phạm vi privacy đã được đánh giá |

**Ghi nhớ:** đánh giá privacy trước phát hành không phải thủ tục “tick đủ ô”. Đó là quá trình **xác minh mục đích, dữ liệu, điều kiện, người nhận, trải nghiệm, quyền, vòng đời và tác động thực tế**. Một tính năng chỉ nên xử lý dữ liệu trong phạm vi đã được đánh giá và cho phép khi các kiểm soát bắt buộc **hoạt động thật**, bằng chứng đủ, trách nhiệm rõ và có khả năng dừng/sửa khi thay đổi.

### Tài liệu tham khảo định hướng

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — khung quản trị rủi ro quyền riêng tư trong quy trình, dữ liệu và công nghệ.
- [NIST AI Risk Management Framework](https://www.nist.gov/itl/ai-risk-management-framework) — hướng dẫn quản trị rủi ro với hệ thống AI khi tính năng có phân tích hoặc suy luận.
- [OWASP Privacy Risks](https://owasp.org/www-project-top-10-privacy-risks/) — các nhóm rủi ro quyền riêng tư hữu ích khi rà soát ứng dụng.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — tham khảo nguyên tắc phân quyền, quyền trên đối tượng và kiểm thử truy cập trái phép.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — ví dụ khung pháp lý quy định các nguyên tắc xử lý, bảo vệ dữ liệu từ thiết kế/mặc định, quyền và đánh giá tác động khi áp dụng.

> **Lưu ý áp dụng:** đây là tài liệu đào tạo về thiết kế và kiểm chứng kỹ thuật/quy trình, không phải ý kiến pháp lý cho một dự án cụ thể. Nghĩa vụ, thời hạn, căn cứ xử lý, quyền, ngoại lệ và yêu cầu PIA/DPIA thay đổi theo pháp luật, hợp đồng, vai trò các bên và dữ liệu/hệ quả thực tế. Không dùng mẫu checklist, mã giả hoặc quyết định minh họa để tuyên bố một sản phẩm “đã tuân thủ mọi quy định” khi chưa có đánh giá có thẩm quyền và bằng chứng phù hợp.
