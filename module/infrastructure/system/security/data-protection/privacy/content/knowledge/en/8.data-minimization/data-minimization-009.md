# Tối thiểu hóa bản sao và bản xuất

> **Chương:** Tối thiểu hóa dữ liệu  
> **Phạm vi:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong vòng đời dữ liệu cá nhân bằng cách xác định mục đích, giảm thu thập và xử lý, minh bạch, quản lý chia sẻ/lưu giữ/xóa, thực hiện quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **bản sao dữ liệu** với **bản xuất dữ liệu**, nhận diện các bản sao do hệ thống tự tạo và các bản xuất do người dùng, nhân viên hoặc tác vụ định kỳ tạo ra.
2. Giải thích vì sao giảm lượng dữ liệu trong bảng nguồn chưa đủ nếu dữ liệu vẫn được nhân bản, xuất, tải xuống hoặc chuyển cho nhiều hệ thống và bên nhận.
3. Vận dụng nguyên tắc tối thiểu hóa theo **trường dữ liệu, số bản ghi, độ chi tiết, phạm vi người nhận, tần suất tạo bản, thời gian lưu và khả năng sử dụng lại**.
4. Thiết kế quy trình yêu cầu, phê duyệt, tạo, phân phối, lưu giữ và kết thúc xử lý bản xuất phù hợp với mục đích và quyền truy cập.
5. Xây dựng bản kiểm kê bản sao/bản xuất để kiểm soát cache, log, snapshot, sao lưu, kho phân tích, tệp tải xuống và dữ liệu ở nhà cung cấp.
6. Nhận diện rủi ro tồn dư, bao gồm dữ liệu bị xuất ngoài phạm vi, chia sẻ tiếp, tái nhận diện, bản cũ không được cập nhật và dữ liệu xuất hiện lại sau khi đã xóa ở nguồn.

## 1. Tình huống mở đầu: một yêu cầu báo cáo tạo ra nhiều bản dữ liệu

Một nền tảng học trực tuyến lưu hồ sơ người học gồm tên, email, mã tài khoản, khóa học, tiến độ và kết quả đánh giá. Đội vận hành muốn biết **tỷ lệ hoàn thành theo khóa trong quý**.

Thay vì truy vấn số liệu tổng hợp, một nhân viên tải xuống toàn bộ bảng người học gồm 80.000 dòng và gửi tệp Excel qua email. Người nhận lưu tệp vào thư mục dùng chung; một người khác sao chép sang trang tính trực tuyến, một nhóm tạo bản PDF và bản gốc còn tồn tại trong thư mục Downloads của máy cá nhân. Sau một tháng, yêu cầu phân tích đã kết thúc nhưng không ai biết những tệp này được giữ ở đâu.

Vấn đề không chỉ là bảo vệ cơ sở dữ liệu nguồn:

- Người phân tích có **thực sự cần** tên và email từng người để tính tỷ lệ hoàn thành hay không?
- Một bản báo cáo tổng hợp có thể đáp ứng mục đích thay cho 80.000 bản ghi định danh không?
- Những tệp đã gửi, tải về và sao chép là trách nhiệm của ai, được phép truy cập bao lâu?
- Nếu người học sửa dữ liệu hoặc yêu cầu xóa hợp lệ, các bản xuất và bản sao liên quan sẽ được xử lý ra sao?
- Khi một tệp không còn phục vụ mục đích, ai xác minh việc kết thúc xử lý tại những nơi có thể kiểm soát?

Đây là bài toán **tối thiểu hóa bản sao và bản xuất**: làm giảm số lượng, phạm vi và tuổi thọ những hiện thân của dữ liệu cá nhân được tạo ngoài nơi xử lý chính, từ đó giảm rủi ro đối với cá nhân.

## 2. Khái niệm: bản sao và bản xuất là gì?

### 2.1. Bản sao dữ liệu

**Bản sao (data copy/replica)** là một hiện thân khác của cùng dữ liệu hoặc một phần dữ liệu, được tạo để đáp ứng nhu cầu vận hành, hiệu năng, phân tích, phục hồi hoặc tích hợp. Bản sao có thể tồn tại trong cùng hệ thống, giữa nhiều dịch vụ hoặc tại bên thứ ba.

Ví dụ:

- Bản sao đọc của cơ sở dữ liệu và bản snapshot dùng để phục hồi.
- Cache chứa hồ sơ hoặc kết quả tính toán gắn với người dùng.
- Sự kiện có dữ liệu cá nhân trong message broker, retry queue hoặc dead-letter queue.
- Log lỗi vô tình ghi nguyên payload, query string hoặc dữ liệu biểu mẫu.
- Dữ liệu đồng bộ từ hệ thống vận hành sang data warehouse hoặc data lake.
- Bảng tạm, bảng staging, notebook phân tích hoặc môi trường thử nghiệm chứa dữ liệu thật.
- Tệp được máy chủ tạo trong quá trình xử lý và bộ nhớ tạm của tác vụ xuất báo cáo.

Không phải bản sao nào cũng được tạo từ thao tác **Copy** của người dùng. Nhiều bản được tạo tự động và khó nhìn thấy từ giao diện.

### 2.2. Bản xuất dữ liệu

**Bản xuất (data export/extract)** là tập dữ liệu được đưa ra khỏi một phạm vi xử lý hoặc định dạng truy cập ban đầu để sử dụng, trao đổi, lưu trữ hoặc chuyển giao theo một quy trình. Bản xuất có thể là:

- Tệp CSV, XLSX, JSON, PDF hoặc định dạng tương tự do nhân viên tải xuống.
- Một tập bản ghi gửi qua API, email, webhook hoặc dịch vụ chia sẻ tệp.
- Bảng dữ liệu xuất sang hệ thống BI, đối tác hoặc công cụ phân tích khác.
- Báo cáo theo lịch tự tạo và chuyển cho danh sách người nhận.
- Bản xuất dùng để thực hiện yêu cầu truy cập dữ liệu của chủ thể dữ liệu, theo điều kiện áp dụng.

Một bản xuất có thể đồng thời là **một bản sao mới**. Ngược lại, không phải mọi bản sao nội bộ đều là bản xuất cho người nhận bên ngoài. Cần ghi nhận **thao tác và đích đến thực tế**, thay vì dựa vào tên tệp.

### 2.3. Tại sao hai nhóm này phải được kiểm kê cùng nhau?

| Khía cạnh | Bản sao hệ thống | Bản xuất |
| --- | --- | --- |
| Cách xuất hiện | Đồng bộ, sao lưu, cache, retry, logging hoặc pipeline | Truy vấn, tải xuống, API, chia sẻ, job báo cáo |
| Người tạo | Dịch vụ, scheduler, hạ tầng, operator | Nhân viên, người dùng, dịch vụ hoặc tác vụ tự động |
| Nơi tồn tại | Database replica, object store, cache, queue, kho phân tích, backup | Máy cá nhân, thư mục chia sẻ, email, dịch vụ nhận, tệp lưu tạm |
| Rủi ro chính | Tích lũy không nhìn thấy, khó cập nhật/xóa, thêm quyền đọc | Xuất quá nhiều, phát tán, dùng lại ngoài mục đích, không thu hồi được bản đã tải |
| Câu hỏi cần hỏi | Bản sao này có cần thiết, có chủ sở hữu và lịch lưu không? | Người nhận cần đúng dữ liệu này cho mục đích này trong bao lâu? |

**Điểm chung:** mọi bản sao và bản xuất có dữ liệu cá nhân đều cần được xem xét theo mục đích, cơ sở xử lý, quyền truy cập, thời gian lưu và cách kết thúc xử lý tương ứng.

## 3. Vì sao nhân bản dữ liệu làm tăng tác động đến cá nhân?

Giả sử hệ thống nguồn có chính sách bảo vệ chặt chẽ: phân quyền theo nhiệm vụ, audit log, mã hóa và quy trình xóa. Khi cùng dữ liệu xuất hiện trong nhiều bản sao, mỗi nơi có thể:

1. Có **danh sách người truy cập khác**, chẳng hạn đội hỗ trợ, đội phân tích, nhà cung cấp hoặc người có quyền với thư mục dùng chung.
2. Dùng **thời hạn lưu khác** so với nguồn; một snapshot hoặc báo cáo xuất có thể tồn tại sau khi bản ghi chính đã bị xóa.
3. Giữ **phiên bản cũ** của thông tin, khiến quyết định mới dựa trên dữ liệu không còn chính xác.
4. Ghi thêm **metadata và dấu vết riêng** như tên tệp, tác giả, thời điểm, liên kết chia sẻ hoặc ID thiết bị.
5. Dễ bị **sử dụng lại cho mục đích khác**, đặc biệt khi một tệp đầy đủ được phát ra mà không còn chính sách kiểm soát ở mức trường hoặc bản ghi.
6. Khiến việc thực hiện **quyền truy cập, sửa đổi, xóa hoặc hạn chế xử lý** phức tạp hơn vì dữ liệu phân tán.

Không thể đo rủi ro chỉ bằng số lượng bản sao: một bản xuất nhỏ chứa dữ liệu có tính nhạy cảm gửi sai người có thể gây hậu quả nghiêm trọng hơn hàng triệu số liệu thống kê không thể nhận diện. Tuy vậy, **mỗi hiện thân bổ sung làm tăng các đường dữ liệu cần quản trị**, trừ khi có lý do rõ và kiểm soát tương xứng.

### 3.1. Bảo mật tốt chưa chứng minh bản xuất là cần thiết

Một tệp được mã hóa, có mật khẩu và gửi qua kết nối an toàn vẫn có thể vi phạm nguyên tắc tối thiểu hóa nếu mục đích chỉ cần số liệu tổng hợp nhưng tệp chứa thông tin định danh, kết quả học và nhật ký chi tiết. Bảo mật giúp giảm nguy cơ truy cập trái phép; **tối thiểu hóa đặt câu hỏi dữ liệu có cần xuất và giữ nhiều đến thế không**.

### 3.2. Tối thiểu hóa không đồng nghĩa xóa mọi bản sao

Một số bản sao có thể cần cho tính sẵn sàng, phục hồi, điều tra sự cố hoặc nghĩa vụ lưu giữ có căn cứ. Mục tiêu là **xác định và kiểm soát** thay vì xóa tùy tiện. Ví dụ, bản sao lưu hệ thống có mục đích khác với bảng CSV lưu trên máy phân tích; chúng cần lịch, quyền và cách kết thúc vòng đời khác nhau.

## 4. Tối thiểu hóa theo bảy chiều

Trước khi tạo bản sao hoặc bản xuất, hãy xem xét bảy chiều sau:

| Chiều giảm thiểu | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Số trường (columns)** | Người nhận cần chính xác các thuộc tính nào? | Bỏ email, số điện thoại và ngày sinh khỏi báo cáo tỷ lệ hoàn thành |
| **Số bản ghi (rows)** | Có cần toàn bộ người dùng hay chỉ nhóm và thời kỳ liên quan? | Chỉ lấy các khóa được giao trong quý thay vì mọi khóa từ trước đến nay |
| **Độ chi tiết (granularity)** | Cần dữ liệu cấp cá nhân, cấp sự kiện hay tổng hợp? | Báo cáo số người hoàn thành theo khóa thay vì lịch sử nhấn nút từng người |
| **Số bản sao (copies)** | Có thể đọc qua truy vấn có kiểm soát thay vì tạo tệp mới không? | Dashboard theo quyền thay cho CSV gửi cho nhiều người |
| **Người nhận và phạm vi (recipients)** | Ai phải nhận, được chia sẻ tiếp hay không? | Chỉ nhóm được phân công; không gửi mặc định cho toàn bộ bộ phận |
| **Tần suất (frequency)** | Cần bản mới mỗi giờ hay chỉ khi có nhu cầu? | Tạo báo cáo theo tháng thay vì xuất dữ liệu thô hằng giờ |
| **Thời gian lưu (retention)** | Bản xuất cần tồn tại sau khi công việc hoàn thành không? | Tệp phục vụ một yêu cầu có thời hạn và quy trình xử lý kết thúc rõ ràng |

Các chiều có quan hệ với nhau. Giảm trường nhưng vẫn xuất mỗi phút có thể tạo số lượng bản sao lớn; giảm tần suất nhưng giữ dữ liệu định danh vô thời hạn vẫn còn rủi ro.

### 4.1. Thứ tự ưu tiên khi quyết định tạo bản

Khi một đội đề nghị “xuất tất cả để phân tích”, hãy xem xét theo thứ tự:

1. **Không tạo bản sao:** có thể trả lời bằng chỉ số, câu trả lời hoặc thao tác ngay trong hệ thống nguồn không?
2. **Tạo kết quả ít nhận diện:** báo cáo tổng hợp hoặc view có giới hạn có đáp ứng được không?
3. **Tạo dữ liệu giảm chi tiết:** chỉ chọn trường, bản ghi và khoảng thời gian cần thiết.
4. **Tạo bản xuất có kiểm soát:** nếu thật sự cần dữ liệu cấp bản ghi, giới hạn người nhận, phương tiện, lịch lưu và quyền sử dụng tiếp.
5. **Giám sát kết thúc:** xác minh bản tạm và bản nhận không còn được xử lý sau khi hết mục đích, trừ trường hợp có căn cứ lưu giữ.

~~~~mermaid
flowchart TD
    A[Phát sinh yêu cầu dữ liệu] --> B[Kiểm tra mục đích, người nhận và điều kiện]
    B --> C{Có thể trả lời ngay trong nguồn?}
    C -->|Có| D[Truy vấn / dashboard theo quyền]
    C -->|Không| E{Có thể tổng hợp hoặc giảm chi tiết?}
    E -->|Có| F[Kết quả tổng hợp hoặc tập giới hạn]
    E -->|Không| G[Đánh giá nhu cầu bản xuất cấp bản ghi]
    G --> H{Có căn cứ và kiểm soát phù hợp?}
    H -->|Không| I[Từ chối hoặc thiết kế lại]
    H -->|Có| J[Tạo bản xuất tối thiểu, có chủ sở hữu]
    F --> K[Giới hạn người nhận, lưu giữ và kiểm tra]
    J --> K
    K --> L[Kết thúc xử lý / xóa / giữ theo căn cứ]
~~~~

Sơ đồ là cách hỗ trợ quyết định sản phẩm, **không phải thuật toán pháp lý**. Điều kiện xử lý hợp lệ phải được đánh giá theo quy định, mục đích và bối cảnh áp dụng.

## 5. Lập bản đồ bản sao: bắt đầu từ đâu?

Một bản sao khó kiểm soát nhất thường là bản sao **không được ghi nhận trong sơ đồ dữ liệu**. Việc khám phá cần đi từ nơi dữ liệu được tạo, qua mọi luồng sao chép, đến nơi dữ liệu kết thúc xử lý.

### 5.1. Sơ đồ hành trình bản sao

~~~~mermaid
flowchart TD
    U[Người học] --> API[Ứng dụng / API]
    API --> DB[(Kho vận hành)]
    DB --> READ[(Read replica)]
    DB --> BK[(Backup / snapshot)]
    API --> MQ[(Event queue / retry / DLQ)]
    MQ --> W[Consumer]
    W --> DW[(Kho phân tích)]
    API --> CA[(Cache / log)]
    DW --> R[Báo cáo / dashboard]
    R --> X[Tệp CSV / XLSX / PDF]
    X --> S[Máy người dùng / thư mục chia sẻ / email]
    S --> V[Bên nhận / đối tác nếu có]
    DB -. Thay đổi hoặc xóa .-> D[Quy trình cập nhật / kết thúc xử lý]
    D -. Kiểm tra các bản liên quan .-> BK
    D -. Kiểm tra các bản liên quan .-> MQ
    D -. Kiểm tra các bản liên quan .-> DW
    D -. Kiểm tra các bản liên quan .-> X
~~~~

Mỗi cạnh trong sơ đồ có thể tạo thêm một nơi lưu hoặc một bên có quyền sử dụng. Cần kiểm tra thực tế, vì hệ thống thường còn có object storage tạm, notebook, kho sự kiện, bản xuất thủ công và bản sao của nhà cung cấp.

### 5.2. Bảng kiểm kê mẫu

| Vị trí/loại bản | Tại sao được tạo? | Có thể chứa gì? | Chủ sở hữu và người nhận | Câu hỏi về giảm thiểu và vòng đời |
| --- | --- | --- | --- | --- |
| Read replica | Tăng khả năng đọc | Hồ sơ giống kho nguồn, tùy replication | Đội nền tảng và dịch vụ truy vấn | Ai có quyền đọc, có cần mọi bảng và trường không? |
| Backup/snapshot | Khôi phục khi xảy ra sự cố | Bản dữ liệu tại một thời điểm | Đội vận hành phục hồi | Lịch lưu, quyền phục hồi, kiểm soát sau restore thế nào? |
| Cache | Giảm độ trễ | Hồ sơ, trạng thái, quyền và kết quả cá nhân hóa | Dịch vụ và tài khoản vận hành | Có thể giữ ít thuộc tính hơn; TTL/invalidation ra sao? |
| Queue/retry/DLQ | Phân phối và xử lý lại | Payload, header, key, log lỗi | Producer, broker, consumer | Có cần nguyên hồ sơ không; DLQ giữ bao lâu? |
| Data warehouse | Phân tích | Bản sao sự kiện và hồ sơ, bảng dẫn xuất | Nhóm dữ liệu | Có thể nạp tập trường tối thiểu hoặc tổng hợp từ nguồn? |
| Bảng tạm/notebook | Xử lý thử hoặc truy vấn ngắn hạn | Dữ liệu cấp bản ghi | Người phân tích | Có hạn xóa, không tải dữ liệu tùy tiện sang máy cá nhân? |
| Tệp xuất báo cáo | Gửi kết quả cho người nhận | Dữ liệu tổng hợp hoặc danh sách chi tiết | Chủ báo cáo và người nhận | Người nhận có cần từng dòng/định danh; hạn sử dụng? |
| Email và thư mục chia sẻ | Phân phối tệp hoặc liên kết | Tệp đính kèm, bản xem trước, lịch sử phiên bản | Người gửi, người nhận, quản trị viên | Có thể chia sẻ truy cập có hạn thay vì đính kèm cố định? |
| Nhà cung cấp | Gửi thông báo, xử lý yêu cầu hoặc phân tích | Trường và sự kiện được chuyển | Đơn vị xử lý và nhà thầu phụ | Quyền dùng tiếp, lịch lưu, yêu cầu xóa/chấm dứt? |

Không điền thời hạn lưu theo “mặc định của công nghệ” nếu chưa xác minh. Bảng phải ghi **cấu hình thực tế, chủ sở hữu, tài liệu chính sách và bằng chứng kiểm tra**.

### 5.3. Metadata của một bản sao hoặc bản xuất cần lưu gì?

Một mục trong danh mục quản trị có thể gồm:

- **Mã bản xuất/loại bản sao**, nguồn, thời điểm, phiên bản dữ liệu hoặc khoảng kỳ báo cáo.
- **Mục đích và người yêu cầu**, người phê duyệt khi cần, chủ sở hữu nghiệp vụ và kỹ thuật.
- **Chủ thể dữ liệu, nhóm trường và độ nhạy cảm** (không cần ghi giá trị cá nhân thô vào danh mục).
- **Bộ lọc, số bản ghi và phạm vi**, mức tổng hợp hoặc giả danh.
- **Nơi lưu, luồng truyền và người nhận**, kể cả nhà thầu phụ nếu có.
- **Cơ sở xử lý và các điều kiện áp dụng**, trạng thái lựa chọn hoặc hạn chế sử dụng khi phù hợp.
- **Thời hạn/tiêu chí lưu và thời điểm kết thúc xử lý**, phương thức xử lý bản tạm, bản nhận và bản sao.
- **Quyền truy cập, biện pháp bảo vệ và bằng chứng kiểm toán** ở mức cần thiết.
- **Trạng thái hiện tại:** dự kiến, đã tạo, đã chia sẻ, đã hết mục đích, đang xử lý xóa hoặc giữ lại theo căn cứ.

Danh mục quản trị cũng phải được bảo vệ; nó có thể tiết lộ các mối quan hệ, luồng dữ liệu và định danh nếu ghi quá chi tiết.

## 6. Giảm bản sao tại các tầng hạ tầng và xử lý

### 6.1. Database replica và snapshot

Replica có thể phục vụ hiệu năng hoặc tính sẵn sàng. Khi phân quyền:

- Không mặc định cấp người phân tích quyền đọc toàn bộ replica chỉ vì đó là bản sao.
- Xác định dataset/view theo mục đích cho người dùng báo cáo, hạn chế truy vấn bảng định danh.
- Kiểm soát snapshot thủ công, bản clone môi trường, quyền tải xuống hoặc khôi phục.
- Nếu cần dữ liệu thử nghiệm, ưu tiên **dữ liệu tổng hợp/synthetic phù hợp** hoặc tập đã được giảm rủi ro thay vì sao chép nguyên dữ liệu thật.
- Kiểm tra lịch giữ và vòng đời của bản clone tạm; snapshot có thể tồn tại ngoài lịch backup chính.

**Không nên xóa bản sao phục hồi tùy tiện:** mục đích phục hồi có thể cần giữ trong một thời hạn được xác định. Thực hành đúng là thu hẹp phạm vi, giới hạn quyền, đặt lịch, kiểm soát phục hồi và đánh giá ngoại lệ.

### 6.2. Cache

Cache có thể giữ dữ liệu sau khi bản chính được cập nhật hoặc xóa. Các biện pháp gồm:

- Chỉ lưu trường cần cho tính năng; tránh cache toàn bộ hồ sơ khi chỉ hiển thị tên.
- Tránh dùng email, số giấy tờ hoặc truy vấn nhạy cảm làm cache key.
- Tách dữ liệu theo tenant, người dùng, phạm vi quyền hoặc điều kiện phù hợp để tránh trả nhầm kết quả.
- Đặt TTL theo nhu cầu, kết hợp **invalidation** khi hồ sơ, lựa chọn, quyền hoặc trạng thái tài khoản thay đổi.
- Kiểm tra cache trình duyệt/CDN và chế độ persistence, replica/backup nếu có.

**TTL chỉ nói về vòng đời của một cache entry**, không chứng minh dữ liệu đã bị xử lý kết thúc ở nguồn, log hay nơi khác.

### 6.3. Message queue và event stream

Một producer gửi sự kiện `user.updated` chứa nguyên hồ sơ cho mọi consumer tạo nhiều bản sao và mở rộng bên nhận. Hãy:

- Thiết kế **event theo mục đích** với các trường tối thiểu; tránh phát full object theo thói quen.
- Kiểm kê payload, header, message key, retry, DLQ, quyền đọc, replay và log lỗi.
- Hạn chế subscriber/consumer theo mục đích và tài khoản dịch vụ.
- Kiểm tra retention và cách xử lý lại sự kiện cũ để không **tái tạo dữ liệu** đã xử lý xóa.
- Chọn chiến lược chỉ gửi mã tham chiếu và lấy trường cần qua API khi phù hợp, đồng thời đánh giá phụ thuộc vận hành và quyền của API.

### 6.4. Log, trace và lỗi

Log cần thiết cho bảo mật và vận hành, nhưng in toàn bộ request/response, token, URL có tham số hoặc nội dung biểu mẫu có thể tạo những bản sao khó kiểm soát.

Ví dụ log chưa tối thiểu:

~~~~text
ERROR /support/ticket failed; learner_email=learner@example.test;
message_body="Nội dung người dùng gửi"; authorization="Bearer ..."
~~~~

Biến thể giảm dữ liệu cho mục đích khắc phục sự cố:

~~~~json
{
  "event": "support_request_failed",
  "error_code": "UPSTREAM_TIMEOUT",
  "request_ref": "req-demo-42",
  "service": "support-api",
  "retryable": true
}
~~~~

Ví dụ thứ hai không tự chứng minh đã ẩn danh: mã tham chiếu có thể liên kết đến người cụ thể. Vẫn cần xác định quyền đọc log, thời gian giữ, bên nhận và loại dữ liệu có thể phát sinh ở hệ thống giám sát.

### 6.5. Data warehouse, notebook và môi trường thử nghiệm

Các bản sao phục vụ phân tích có thể có độ phủ rộng hơn nhu cầu thực tế:

- Giữ tập dữ liệu phân tích **theo mục đích**, chọn trường và độ chi tiết phù hợp tại bước nạp.
- Tách dữ liệu thô cần cho xử lý được phép khỏi báo cáo tổng hợp cho nhiều người dùng.
- Quản lý bảng staging và tệp xuất từ notebook bằng lịch dọn dẹp có chủ sở hữu.
- Giới hạn quyền xem bảng nguồn và cơ chế drill-down đến từng cá nhân.
- Kiểm tra các bản copy, snapshot và export do nhân viên phân tích tự tạo trong workspace.
- Không chuyển dữ liệu cá nhân thật sang công cụ hoặc môi trường mới mà chưa đánh giá bên nhận và mục đích.

## 7. Thiết kế quy trình xuất dữ liệu có kiểm soát

Một hệ thống có chức năng **Export** nên quản trị toàn bộ vòng đời của tệp, từ yêu cầu đến xử lý kết thúc.

### 7.1. Trước khi cho phép xuất

Xác định:

1. **Mục đích cụ thể:** báo cáo nào, quyết định hoặc tác vụ nào cần được thực hiện?
2. **Tập người có dữ liệu:** tài khoản, lớp, khóa, khu vực hoặc kỳ dữ liệu liên quan.
3. **Nhóm trường cần thiết:** dữ liệu tổng hợp có đủ không; trường nào bắt buộc cho mục đích?
4. **Người nhận và phạm vi chia sẻ:** bên trong hay ngoài tổ chức, có quyền chuyển tiếp không?
5. **Cơ sở và điều kiện xử lý:** mục đích đó có được phép, có cần thông báo hoặc lựa chọn liên quan không?
6. **Thời gian và nơi lưu:** tạo tệp trong bao lâu, tải qua kênh nào, xử lý xóa thế nào?
7. **Hậu quả nếu sai:** tệp lớn, thông tin nhạy cảm, đối tượng dễ bị ảnh hưởng hoặc khả năng sử dụng ngoài mục đích?

Quy trình không nhất thiết phải yêu cầu phê duyệt thủ công cho mọi báo cáo. Có thể thiết kế **chính sách tự động** cho bản xuất ít rủi ro và cơ chế đánh giá bổ sung khi rủi ro cao hơn.

### 7.2. Khi tạo bản xuất

- Áp dụng **lọc bản ghi và trường ở phía máy chủ**, dựa trên quyền, mục đích và ngữ cảnh tin cậy; không dựa vào danh sách trường client tự khai.
- Giới hạn số lượng dòng, khoảng thời gian hoặc số lần export theo nhu cầu và chính sách tương ứng.
- Ưu tiên tổng hợp khi không cần định danh; cân nhắc ngưỡng nhóm nhỏ và rủi ro tái nhận diện.
- Tạo tệp tại nơi lưu tạm được kiểm soát, có hạn tồn tại và biện pháp truy cập phù hợp.
- Tránh đưa thông tin nhạy cảm vào **tên tệp, URL, đường dẫn hoặc nhãn log**.
- Kiểm tra nội dung phát sinh như sheet ẩn, cột phụ, metadata, chú thích hoặc file đính kèm không cần thiết.

### 7.3. Khi phân phối

- Chỉ gửi cho **người nhận phù hợp**, xác minh danh tính/phạm vi và quyền nhận.
- Khi phù hợp, dùng nơi chia sẻ có kiểm soát với hạn truy cập và danh sách người xem thay vì tạo nhiều email đính kèm.
- Giới hạn quyền chia sẻ tiếp, tải xuống và thời gian truy cập bằng cơ chế thực sự được hỗ trợ.
- Khi thông tin có tính nhạy cảm, áp dụng kênh truyền và mã hóa tương xứng; mật khẩu hoặc mã hóa không thay thế việc giảm dữ liệu.
- Ghi nhận việc cấp quyền, tạo bản và người nhận ở mức cần để kiểm toán.

**Giới hạn quan trọng:** hủy liên kết hoặc thu hồi quyền truy cập **không tự xóa** các bản đã được tải xuống, sao chép hoặc chụp lại. Tuyên bố “thu hồi toàn bộ dữ liệu đã phát” chỉ nên đưa ra nếu có cơ chế và bằng chứng thực tế tương ứng.

### 7.4. Sau khi kết thúc công việc

- Vô hiệu hóa link hoặc quyền truy cập đúng thời điểm nếu còn áp dụng.
- Xử lý bản tạm, job staging, bản export trong object storage và các bản tại nơi nhận có thể quản trị.
- Gửi yêu cầu hoàn trả/xóa hoặc giới hạn sử dụng đến bên nhận khi có nghĩa vụ và khả năng thực hiện.
- Đánh giá các ngoại lệ lưu giữ có căn cứ; tách việc giữ bằng chứng ở mức cần thiết khỏi tiếp tục sử dụng dữ liệu cho mục đích cũ.
- Ghi nhận kết quả, bản chưa xử lý và người chịu trách nhiệm theo dõi.

## 8. Ví dụ kỹ thuật: xuất ít dữ liệu hơn ngay từ truy vấn

**Mục đích:** đội nội dung cần biết tỷ lệ hoàn thành theo khóa trong một kỳ báo cáo. Nếu chỉ cần tỷ lệ, không nhất thiết xuất từng bản ghi người học.

### 8.1. Truy vấn chi tiết có phạm vi vượt nhu cầu

~~~~sql
-- Ví dụ minh họa: truy vấn lấy định danh cá nhân dù mục đích
-- chỉ cần tỷ lệ hoàn thành theo khóa.
SELECT
    learner.email,
    learner.full_name,
    progress.course_id,
    progress.completed,
    progress.last_activity_at
FROM learning_progress AS progress
JOIN learner_accounts AS learner
  ON learner.id = progress.learner_id;
~~~~

Truy vấn này làm lộ định danh không cần thiết trong bản xuất báo cáo. Việc có quyền chạy truy vấn cũng không chứng minh mọi trường đều cần cho mục đích.

### 8.2. Truy vấn tổng hợp theo phạm vi cần thiết

~~~~sql
-- Giả định mỗi dòng tương ứng một trạng thái học của một người
-- trong một khóa và dữ liệu có trường report_date.
SELECT
    course_id,
    COUNT(*) AS enrolled_count,
    SUM(CASE WHEN completed = TRUE THEN 1 ELSE 0 END) AS completed_count
FROM learning_progress
WHERE report_date >= DATE '2026-10-01'
  AND report_date < DATE '2027-01-01'
GROUP BY course_id;
~~~~

**Giải thích:** truy vấn trả số lượng theo khóa và không đưa email/tên người học vào kết quả. Tỷ lệ có thể được tính bằng `completed_count / enrolled_count` khi mẫu số được xác định đúng nghiệp vụ. Trong ứng dụng thực, cần kiểm tra định nghĩa “đã đăng ký”, trạng thái hoàn thành, bản ghi trùng và mục đích báo cáo.

**Không đồng nhất kết quả tổng hợp với ẩn danh tuyệt đối.** Nhóm chỉ có một hoặc vài người, bộ lọc kết hợp với dữ liệu công khai hoặc các lần xuất khác có thể khiến người nhận suy ra thông tin cá nhân. Cần xem xét ngưỡng hiển thị, khả năng drill-down, truy vấn lặp và quy tắc sử dụng.

### 8.3. Ví dụ chính sách bản xuất

~~~~json
{
  "export_type": "course_completion_summary",
  "purpose_id": "CONTENT_METRICS",
  "allowed_roles": ["CONTENT_ANALYST"],
  "scope": {
    "assigned_courses_only": true
  },
  "allowed_fields": [
    "course_id",
    "enrolled_count",
    "completed_count"
  ],
  "row_level_identifiers": false,
  "requires_server_side_authorization": true,
  "delivery": {
    "authenticated_link": true,
    "limit_recipients": true
  },
  "retention": {
    "policy_ref": "report-retention-policy"
  }
}
~~~~

Đây là **cấu trúc minh họa**, không phải một cấu hình tự động có hiệu lực hoặc cách thay thế nghĩa vụ pháp lý. Giá trị `purpose_id` và vai trò phải gắn với policy, điều kiện xử lý và quyền truy cập được đánh giá; máy chủ phải kiểm tra thực tế tài nguyên và người nhận trước khi xuất.

### 8.4. Phân biệt “masking”, giả danh và ẩn danh

| Kỹ thuật | Tác dụng | Giới hạn |
| --- | --- | --- |
| **Loại bỏ trường** | Không chuyển trường không phục vụ mục đích | Dữ liệu còn lại vẫn có thể nhận diện gián tiếp |
| **Che một phần (masking)** | Giảm mức hiển thị như `a***@example.test` | Có thể khôi phục/suy đoán khi kết hợp dữ liệu khác |
| **Giả danh (pseudonymization)** | Thay định danh trực tiếp bằng mã tham chiếu | Nếu còn khả năng liên kết hoặc tra ngược, vẫn có thể là dữ liệu cá nhân |
| **Tổng hợp** | Tạo số liệu theo nhóm thay vì theo từng người | Nhóm nhỏ và lọc chéo có thể làm suy ra thông tin |
| **Ẩn danh hiệu quả** | Giảm khả năng nhận diện theo tiêu chuẩn và bối cảnh áp dụng | Cần đánh giá nghiêm túc về nguy cơ tái nhận diện; chỉ bỏ họ tên không đủ |
| **Dữ liệu tổng hợp giả lập (synthetic)** | Cung cấp dữ liệu phục vụ thử nghiệm mà không dùng trực tiếp bản ghi thật | Cần kiểm tra khả năng ghi nhớ/tiết lộ dữ liệu nguồn nếu được tạo từ dữ liệu thật |

Mục tiêu là chọn phương án **ít rủi ro mà vẫn đủ đáp ứng mục đích**, không chỉ thay tên cột hoặc băm một định danh rồi tuyên bố “an toàn”.

## 9. Bản xuất qua CSV, Excel, PDF và API có rủi ro gì riêng?

### 9.1. CSV/XLSX

- Tệp có thể chứa các **sheet ẩn, cột ẩn, comment, lịch sử chỉnh sửa hoặc metadata** tùy định dạng và công cụ.
- Dữ liệu người dùng nhập bắt đầu bằng ký tự công thức có thể được chương trình bảng tính diễn giải là công thức; cần áp dụng **biện pháp phòng chống CSV/formula injection** phù hợp khi xuất, đặc biệt nếu tệp được mở bằng ứng dụng spreadsheet.
- Gửi tệp rộng với hàng nghìn dòng thường khiến người nhận có thể lọc, kết hợp và sao chép ngoài phạm vi dự kiến.
- Khi cần công thức tổng hợp, có thể tạo **bảng thống kê đã giảm chi tiết** thay vì đưa toàn bộ dữ liệu thô vào workbook và ẩn sheet nguồn.

### 9.2. PDF

- PDF có thể chứa văn bản và dữ liệu gốc trong metadata, biểu mẫu, chú thích, file đính kèm hoặc các layer khác ngoài phần nhìn thấy.
- Che bằng hình chữ nhật màu đen không mặc nhiên xóa văn bản phía dưới. Nếu cần loại bỏ nội dung nhạy cảm, phải dùng quy trình **redaction thực sự** và xác minh kết quả.
- Một bản PDF đã gửi đi có thể tiếp tục được lưu, chuyển tiếp hoặc sao chép nội dung. Đừng coi “khó sửa” là một kiểm soát vòng đời dữ liệu.

### 9.3. JSON/API

- Một endpoint trả **full object** dễ lộ trường nội bộ ngay cả khi giao diện chỉ hiển thị một phần.
- Phải kiểm tra danh tính, mục đích, quyền, phạm vi và **field-level filtering** ở máy chủ.
- Phân trang giúp giảm tải mỗi lần truy vấn, nhưng không tự hạn chế người gọi tải hết dữ liệu qua nhiều trang.
- Tệp xuất và response có thể bị ghi vào proxy, log, công cụ giám sát hoặc cache; cần kiểm tra các bản phát sinh này.

### 9.4. Thư mục chia sẻ, chat và email

- Tệp đính kèm tạo bản tại nhiều hộp thư, thiết bị và hệ thống lưu trữ.
- Liên kết “bất kỳ ai có link” có thể mở rộng người nhận hơn dự kiến.
- Đồng bộ lên công cụ cá nhân hoặc thư mục mặc định có thể gây khó khăn cho việc thu hồi và kết thúc xử lý.
- Giải pháp thay thế có thể là **dashboard theo quyền, link có thời hạn, báo cáo tổng hợp** và quy trình chia sẻ có ghi nhận người nhận thực tế.

## 10. Vòng đời bản xuất: hết mục đích, sửa dữ liệu và xóa

Trong một hệ thống có trách nhiệm, tạo bản xuất phải đi kèm **kế hoạch kết thúc xử lý**, thay vì hy vọng người nhận tự xóa khi không cần nữa.

### 10.1. Phân biệt các thao tác

| Thao tác | Ý nghĩa | Giới hạn cần hiểu |
| --- | --- | --- |
| **Thu hồi quyền truy cập** | Ngừng cho người nhận mở dữ liệu trên hệ thống có quản trị | Không xóa bản đã tải hoặc đã sao chép |
| **Xóa tệp tạm** | Loại bản trên server, staging hoặc thư mục được kiểm soát | Chưa chứng minh xóa ở email, laptop, backup hay đối tác |
| **Hết hạn link** | Ngừng phân phối tệp qua đường dẫn | Không đảm bảo bản nội dung đã mất ở nơi nhận |
| **Cache invalidation** | Loại bỏ bản dữ liệu cũ khỏi cache theo phạm vi | Không xóa toàn bộ bản xuất hoặc nguồn |
| **Xóa/ẩn danh khi hết căn cứ** | Kết thúc hoặc giảm khả năng liên kết theo quy trình | Phải đánh giá bản sao liên quan và ngoại lệ có căn cứ |
| **Retention của backup** | Bản sao phục hồi được quản trị theo lịch | Không đồng nghĩa có thể dùng bản sao lưu cho mọi mục đích mới |

### 10.2. Khi dữ liệu nguồn được sửa

Giả sử người học sửa họ tên. Bảng nguồn được cập nhật, nhưng tệp danh sách lớp đã xuất tuần trước vẫn ghi tên cũ. Cần xác định:

- Báo cáo đã xuất có cần được **cập nhật, thay thế, thu hồi hoặc thông báo người nhận** không?
- Bản nào đang được dùng để ra quyết định đối với cá nhân?
- Người nhận có trách nhiệm sử dụng dữ liệu còn phù hợp và xử lý bản cũ thế nào?
- Một bản ghi lịch sử có cần giữ do nghĩa vụ có căn cứ không, và có phải giới hạn cách sử dụng không?

Một tệp xuất đã rời hệ thống có thể không được cập nhật tự động. Vì thế, **giảm số lượng bản xuất ngay từ đầu** giúp giảm gánh nặng sửa sai về sau.

### 10.3. Khi có yêu cầu xóa hợp lệ

Các bước khái niệm:

1. Tiếp nhận và xác minh người yêu cầu ở mức phù hợp; xác định **phạm vi và điều kiện** theo quy định.
2. Tra cứu **bản kiểm kê** để tìm nguồn, bản sao, bản xuất và các bên nhận có liên quan.
3. Xác định dữ liệu nào cần xóa, ẩn danh, hạn chế, hoặc tiếp tục lưu theo căn cứ/ngoại lệ.
4. Thực thi trên các hệ thống thuộc quyền kiểm soát; phối hợp với bên nhận/bên xử lý khi cần.
5. Xem xét **cache, queue, retry, DLQ, báo cáo, data lake, tệp tạm, backup và khả năng khôi phục**.
6. Xác minh kết quả và ghi nhận phần chưa hoàn tất hoặc ngoại lệ, rồi phản hồi theo quy trình.

Hệ thống phải tránh **data resurrection**: sau khi dữ liệu đã bị xử lý xóa ở kho hiện tại, một consumer replay message cũ hoặc restore backup làm dữ liệu xuất hiện trở lại và tiếp tục được sử dụng trái với phạm vi cho phép.

Có thể cần cơ chế trạng thái xóa, kiểm soát replay và xử lý bản khôi phục; chính cơ chế trạng thái này cũng phải **giảm dữ liệu và có mục đích, thời hạn, quyền phù hợp**, không nên giữ toàn bộ hồ sơ “để phòng tái tạo”.

### 10.4. Sao lưu phục hồi có cách quản trị riêng

Backup có thể cần duy trì để phục hồi sau sự cố và không phải lúc nào cũng có thể chỉnh từng bản ghi ngay. Điều đó không có nghĩa sao lưu là nơi giữ dữ liệu vô hạn hoặc được tự do dùng lại.

Thiết kế cần xác định lịch retention, phạm vi người có quyền phục hồi, điều kiện khôi phục, cách ngăn tái sử dụng dữ liệu đã xóa và khả năng áp dụng thay đổi/xóa sau restore. Nghĩa vụ cụ thể phụ thuộc vào luật, hợp đồng, mục đích và điều kiện áp dụng.

## 11. Case study: giảm bản xuất trong hệ thống học trực tuyến

### 11.1. Bối cảnh và phương án ban đầu

Đội nội dung cần báo cáo hiệu quả học theo tháng. Giải pháp cũ:

1. Mỗi đêm export toàn bộ `learner_accounts` và `learning_progress` sang tệp CSV.
2. Đưa tệp vào thư mục chia sẻ của nhiều bộ phận.
3. Người phân tích tự tạo workbook, lọc theo khóa và gửi bảng kết quả bằng email.
4. Tệp nguồn giữ 12 tháng “cho tiện”, còn bản xuất thứ cấp không có thời hạn.

**Rủi ro:** đội nội dung nhận nhiều trường định danh không cần, có nhiều bản sao khó kiểm kê, dữ liệu thô tồn tại dài hơn nhu cầu báo cáo, người nhận tiếp tục sử dụng ngoài mục đích và khó thực hiện yêu cầu sửa/xóa.

### 11.2. Phân rã mục đích

| Nhu cầu | Dữ liệu tối thiểu có thể đáp ứng | Có cần bản xuất cá nhân không? |
| --- | --- | --- |
| Theo dõi tỷ lệ hoàn thành theo khóa | ID khóa, số người đăng ký và số người hoàn thành theo kỳ | Thường **không**, có thể dùng báo cáo tổng hợp |
| Tìm bài học khó | ID bài, số lượt bắt đầu/hoàn thành hoặc chỉ số tổng hợp phù hợp | Thường **không**, phải kiểm tra rủi ro nhóm nhỏ |
| Hỗ trợ một người học cụ thể | Trạng thái bài thuộc người học có yêu cầu được phân công | Có thể cần **truy cập giới hạn theo ticket**, không nhất thiết cần xuất tệp |
| Thực hiện quyền truy cập dữ liệu của một người | Dữ liệu nằm trong phạm vi yêu cầu và quy định áp dụng | Có thể cần **bản cung cấp có kiểm soát** cho đúng cá nhân |
| Kiểm tra sự cố bảo mật | Bản ghi liên quan đến tình huống sự cố | Có thể cần bản lưu phục vụ điều tra, với điều kiện và thời hạn riêng |

Không phải mọi nhu cầu đều có một thiết kế duy nhất. Điểm quyết định là **tại sao phải tạo bản sao**, và có phương án ít dữ liệu hơn mà vẫn đạt mục đích không.

### 11.3. Thiết kế cải tiến

**Bước 1 — Giảm dữ liệu trước khi sao chép:** pipeline chỉ tạo tập tổng hợp phục vụ đội nội dung. Dữ liệu nhận diện để ghi tiến độ vẫn ở hệ thống vận hành với quyền khác.

**Bước 2 — Dùng dashboard thay cho tệp thô:** đội nội dung xem báo cáo theo phạm vi được phân công; quyền drill-down vào cá nhân được kiểm soát riêng.

**Bước 3 — Có chính sách xuất rõ:** khi cần CSV tổng hợp để họp, hệ thống tạo tệp với các trường được phép và hạn truy cập được xác định; không xuất email theo mặc định.

**Bước 4 — Hạn chế bản tạm:** tệp staging do tác vụ tạo được xóa theo lịch đã định; tệp lỗi và log không ghi toàn bộ dữ liệu.

**Bước 5 — Phân phối đúng người:** tệp không bị gửi hàng loạt; nhà cung cấp hoặc bên nhận mới phải được đánh giá về mục đích và quyền sử dụng tiếp.

**Bước 6 — Xử lý kết thúc:** có chủ sở hữu cho mỗi bản xuất, lịch lưu, kiểm tra bản đã phân phối trong phạm vi quản trị được và cơ chế hỗ trợ yêu cầu của chủ thể dữ liệu.

### 11.4. So sánh trước và sau

| Tiêu chí | Trước | Sau |
| --- | --- | --- |
| Dữ liệu cung cấp cho đội nội dung | Hồ sơ, email, tiến độ chi tiết | Chỉ số theo khóa/bài ở mức cần thiết |
| Cách truy cập | CSV toàn bộ dữ liệu | Dashboard theo quyền và bản xuất giới hạn khi cần |
| Số lượng bản sao | Bản export hằng đêm, workbook, email đính kèm | Giảm số lần tạo bản và số người nhận |
| Thời hạn lưu | Bản thô nhiều tháng, bản thứ cấp không kiểm soát | Chính sách theo từng loại bản, có người chịu trách nhiệm |
| Xóa/sửa | Khó biết dữ liệu đã đi đâu | Danh mục luồng dữ liệu và điểm xử lý kết thúc rõ hơn |
| Rủi ro còn lại | Phơi lộ và dùng lại khó theo dõi | Vẫn phải kiểm tra nhóm nhỏ, phân quyền, tệp đã tải và quyền bên nhận |

### 11.5. Tiêu chí nghiệm thu

- Đội nội dung không có quyền đọc tên/email qua luồng báo cáo mặc định.
- Tập dữ liệu tổng hợp phản ánh đúng định nghĩa nghiệp vụ và giới hạn phạm vi.
- Người dùng có quyền xuất phù hợp chỉ tạo được các cột/hàng được chính sách cho phép.
- Không thể mở rộng truy vấn bằng cách sửa tham số client hoặc gọi trực tiếp API export khác.
- Có log về yêu cầu, người nhận và trạng thái bản xuất ở mức cần thiết.
- Bản tạm và liên kết chia sẻ được xử lý kết thúc theo lịch, có kiểm tra.
- Quy trình thử sửa/xóa dữ liệu xử lý được các bản liên quan hoặc ghi nhận rõ giới hạn.
- Không phát sinh bản xuất chi tiết mới từ tác vụ cũ sau khi hệ thống được đổi thiết kế.

## 12. Đánh giá tác động quyền riêng tư khi tạo bản sao hoặc bản xuất mới

Khi đề xuất dữ liệu sang data lake mới, nhà cung cấp ngoài hoặc tệp định danh quy mô lớn, nhóm cần đánh giá mức độ tác động và nghĩa vụ PIA/DPIA nếu phù hợp.

| Câu hỏi | Tại sao cần hỏi? |
| --- | --- |
| **Mục đích gì?** | Tránh tạo bản chỉ vì tiện có sẵn dữ liệu |
| **Vì sao không thể đọc ở nguồn hoặc dùng số liệu tổng hợp?** | Kiểm tra tính cần thiết và lựa chọn ít dữ liệu hơn |
| **Những cá nhân nào bị ảnh hưởng?** | Bao gồm cả người trong tài liệu upload hoặc bên thứ ba được nhắc đến |
| **Dữ liệu nào và độ chi tiết ra sao?** | Đánh giá tính nhạy cảm và khả năng nhận diện |
| **Ai nhận và ai có thể chia sẻ tiếp?** | Xác định mở rộng phạm vi quyền và bên xử lý |
| **Tạo bao nhiêu bản, theo chu kỳ nào, giữ bao lâu?** | Ước lượng mức tích lũy và tính khả thi của kết thúc xử lý |
| **Có thể bị lạm dụng hoặc kết hợp với nguồn khác không?** | Đánh giá phân loại, theo dõi, sai lệch hoặc tái nhận diện |
| **Khi thông tin bị sửa hoặc có yêu cầu xóa thì sao?** | Đánh giá năng lực thực hiện quyền và giới hạn kỹ thuật |
| **Biện pháp và rủi ro còn lại là gì?** | Xác định trách nhiệm, bằng chứng kiểm tra và điều kiện chấp nhận |

Không phải mọi bản sao đều cần cùng thủ tục đánh giá chính thức. Cần áp dụng cách tiếp cận tương xứng với mục đích, quy mô, nội dung dữ liệu và quy định áp dụng; các thay đổi lớn về người nhận hoặc mục đích cần được xem xét lại.

## 13. Những hiểu lầm thường gặp

**“Bản xuất chỉ nằm trong nội bộ nên không có vấn đề quyền riêng tư.”**  
Người có quyền hợp lệ vẫn có thể nhận dữ liệu vượt nhiệm vụ. Bản xuất còn có thể được gửi tiếp hoặc lưu quá lâu.

**“Mã hóa CSV là đã tối thiểu hóa.”**  
Mã hóa giảm nguy cơ truy cập trái phép, nhưng không giảm số trường, số bản ghi, số người nhận hoặc mục đích xử lý.

**“Chỉ cần bỏ cột tên là dữ liệu ẩn danh.”**  
ID, mã thiết bị, kết hợp thuộc tính, nhóm nhỏ hoặc nhiều tệp khác có thể giúp nhận diện lại.

**“Ẩn sheet nguồn trong Excel là đủ.”**  
Sheet ẩn vẫn có thể tồn tại trong tệp. Nếu không cần dữ liệu gốc, phải **loại khỏi bản xuất**, không chỉ che ở giao diện.

**“Link hết hạn nghĩa là mọi bản sao đều bị xóa.”**  
Người nhận có thể đã tải tệp. Thu hồi liên kết chỉ kiểm soát điểm chia sẻ còn nằm trong quyền quản trị.

**“Backup lưu lâu thì mặc nhiên không thể đáp ứng quyền xóa.”**  
Phải xác định quy định áp dụng, khả năng kỹ thuật, lịch vòng đời và cách ngăn dữ liệu đã xử lý xóa bị sử dụng lại khi phục hồi.

**“Lọc một cột email ở UI là đủ.”**  
API export hoặc câu truy vấn ở phía máy chủ vẫn có thể trả email. Giảm dữ liệu cần thực thi ở nơi dữ liệu được chọn và tạo bản.

**“Một báo cáo tổng hợp luôn không thể nhận diện.”**  
Nhóm nhỏ, lọc chéo hoặc nhiều lần xuất có thể cho phép suy luận về cá nhân; cần đánh giá bối cảnh nhận diện lại.

**“Tệp chỉ dùng một lần nên không cần xác định vòng đời.”**  
Một lần xuất có thể tồn tại rất lâu trong Downloads, hộp thư hoặc phiên bản lưu trữ. Nếu chỉ dùng ngắn hạn, càng nên thiết kế thời hạn và cơ chế kết thúc rõ.

## 14. Bài tập tình huống

Một đơn vị đào tạo có 5.000 học viên. Hệ thống cần gửi ba loại thông tin:

1. **Báo cáo tổng hợp hàng tháng** cho ban quản lý về tỷ lệ hoàn thành theo khóa.
2. **Danh sách người học cần hỗ trợ** cho cố vấn được phân công.
3. **Tệp dữ liệu** cho một đối tác làm công cụ khảo sát, chỉ nhằm đo mức hài lòng sau khóa học.

Thiết kế hiện tại là xuất một tệp XLSX gồm mã học viên, họ tên, email, số điện thoại, ngày sinh, địa chỉ, từng lần đăng nhập, kết quả thi và câu trả lời khảo sát, rồi gửi cùng tệp đó cho cả ba nhóm. Tệp được lưu trên thư mục dùng chung vô thời hạn, có một sheet nguồn bị ẩn.

### Câu hỏi

1. Mục đích xử lý nào khác nhau giữa ba người nhận? Loại dữ liệu nào có thể cần cho từng mục đích?
2. Chỉ ra ít nhất **sáu rủi ro hoặc quyết định không phù hợp** với nguyên tắc tối thiểu hóa bản sao và bản xuất.
3. Đề xuất phương án không cần tạo tệp chi tiết cho báo cáo tổng hợp.
4. Thiết kế bản dữ liệu hỗ trợ cố vấn với phạm vi theo người học và nhiệm vụ, đồng thời giải thích vì sao vẫn phải quản lý quyền xuất.
5. Những câu hỏi gì cần hỏi đối tác khảo sát về dữ liệu nhận, mục đích sử dụng tiếp, quyền truy cập và thời hạn lưu?
6. Nếu một người học yêu cầu xử lý xóa dữ liệu hợp lệ, hệ thống phải rà soát các bản ở đâu? Những ngoại lệ nào có thể cần được đánh giá?

<details>
<summary>Gợi ý đối chiếu</summary>

- Ban quản lý thường có thể dùng tỷ lệ hoàn thành theo khóa với số lượng đủ lớn và giới hạn nhóm nhỏ phù hợp. Cố vấn có thể cần danh sách thuộc phạm vi phụ trách cùng tín hiệu tiến độ cần cho hỗ trợ. Đối tác khảo sát cần dữ liệu vừa đủ để gửi khảo sát và nhận phản hồi đúng mục đích, không mặc nhiên cần ngày sinh, địa chỉ hay kết quả thi.
- Các vấn đề gồm xuất quá nhiều trường, quá nhiều dòng, gửi một tệp cho các mục đích khác nhau, nhiều bên nhận, sheet ẩn vẫn giữ dữ liệu nguồn, lịch lưu vô hạn, thiếu cơ chế xử lý sau xuất, nguy cơ chia sẻ tiếp, dữ liệu đăng nhập quá chi tiết, không kiểm soát quyền export và khó sửa/xóa bản đã phát.
- Một dashboard theo quyền hoặc bảng tổng hợp theo kỳ có thể đáp ứng nhu cầu ban quản lý. Không cần phát định danh ở báo cáo mặc định.
- Cố vấn chỉ nên xem người học được phân công với trường cần hỗ trợ. Nếu cần bản xuất, phải có chính sách cột/hàng/đích nhận và thời hạn tương xứng.
- Với đối tác, phải làm rõ cơ sở và mục đích xử lý, dữ liệu cần nhận, khả năng xử lý bằng mã tham chiếu hoặc link do hệ thống gửi, việc dùng tiếp/chia sẻ tiếp, nơi xử lý, thời hạn, quy trình xóa và xử lý yêu cầu của chủ thể dữ liệu.
- Rà soát kho nguồn, job xuất, object storage, tệp trên máy được quản trị, thư mục chia sẻ, email, báo cáo thứ cấp, kho phân tích, cache/backup, nhà cung cấp. Phạm vi và ngoại lệ xóa phải theo quy định và nghĩa vụ áp dụng; không tự suy ra có thể hoặc phải xóa mọi bản ngay lập tức.

</details>

## 15. Checklist trước khi tạo bản sao hoặc bản xuất

- [ ] Mục đích xử lý được **xác định cụ thể**, có người chịu trách nhiệm và điều kiện xử lý phù hợp.
- [ ] Đã cân nhắc **không tạo bản sao**, dùng truy vấn/dashboards theo quyền hoặc số liệu tổng hợp.
- [ ] Chỉ chọn **trường, bản ghi, thời kỳ và độ chi tiết** thật sự cần.
- [ ] Đã giảm **số lần xuất, số bản được tạo và số người nhận** theo nhu cầu.
- [ ] Có kiểm soát **vai trò, mục đích, ngữ cảnh và phạm vi** ở API/truy vấn server.
- [ ] Đã xem xét dữ liệu nhận diện gián tiếp, nhóm tổng hợp nhỏ và nguy cơ ghép các bản xuất.
- [ ] Đã xác định kênh phân phối, quyền chia sẻ tiếp, tải xuống và người nhận.
- [ ] Đã kiểm tra metadata, sheet/cột ẩn, nội dung nhạy cảm trong tên tệp và rủi ro công thức CSV.
- [ ] Có bản kiểm kê gồm source, owner, nơi lưu, người nhận, số bản và thời hạn/tiêu chí lưu.
- [ ] Đã kiểm soát **bản tạm, cache, queue, retry/DLQ, log, snapshot, backup, notebook** nếu thuộc luồng dữ liệu.
- [ ] Có quy trình xử lý **sửa đổi, hạn chế, xóa và kết thúc mục đích** trên các bản liên quan.
- [ ] Đã thử **restore/replay** để tránh tái tạo dữ liệu không còn được phép xử lý.
- [ ] Đã xem xét các nghĩa vụ với nhà cung cấp và bên nhận khi chia sẻ dữ liệu.
- [ ] Có bằng chứng kiểm tra, cơ chế giám sát và lịch đánh giá lại khi mục đích hoặc luồng xuất thay đổi.

## 16. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa ngắn |
| --- | --- |
| **Data copy/replica** | Một hiện thân khác của dữ liệu hoặc một phần dữ liệu nhằm phục vụ xử lý, hiệu năng, phân tích hay phục hồi |
| **Data export/extract** | Tập dữ liệu được đưa khỏi phạm vi truy cập/định dạng ban đầu để dùng, chia sẻ hoặc chuyển giao |
| **Data minimization** | Chỉ xử lý dữ liệu cần thiết, phù hợp, tương xứng với mục đích |
| **Field/row filtering** | Giới hạn cột và bản ghi có thể đọc hoặc xuất |
| **Aggregation** | Tổng hợp dữ liệu để phục vụ chỉ số theo nhóm thay vì từng bản ghi cá nhân |
| **Pseudonymization** | Giả danh định danh; vẫn có thể là dữ liệu cá nhân nếu liên kết ngược được |
| **Retention / TTL** | Thời hạn hoặc tiêu chí giữ dữ liệu / thời gian hết hạn của đối tượng trong một cơ chế nhất định |
| **Revocation** | Thu hồi quyền truy cập hoặc liên kết; không tự xóa bản đã tải |
| **Data lineage/inventory** | Dòng nguồn gốc và danh mục nơi dữ liệu được sao chép, xử lý, xuất và lưu |
| **Data resurrection** | Dữ liệu xuất hiện lại từ backup, replay hoặc bản sao cũ sau khi đã xử lý xóa |
| **Privacy by Design** | Đưa yêu cầu quyền riêng tư vào kiến trúc, quy trình, dữ liệu và mặc định từ đầu |

**Điều cần ghi nhớ:** chỉ xuất hoặc sao chép dữ liệu cá nhân khi có mục đích và điều kiện phù hợp, với **ít trường, ít bản ghi, ít bản sao, ít người nhận và thời gian cần thiết nhất**. Mỗi bản mới đều phải có một nơi quản trị, một mục đích rõ ràng và một cách kết thúc xử lý có thể kiểm chứng.

### Tài liệu tham khảo định hướng

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — cách tiếp cận quản trị rủi ro quyền riêng tư trong hệ thống.
- [OECD Privacy Guidelines](https://www.oecd.org/en/topics/sub-issues/privacy-and-data-protection.html) — những nguyên tắc về mục đích, sử dụng và bảo vệ thông tin cá nhân.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — nguyên tắc kiểm soát quyền đối với dữ liệu và thao tác xuất.
- [OWASP CSV Injection](https://owasp.org/www-community/attacks/CSV_Injection) — rủi ro dữ liệu không đáng tin được diễn giải như công thức trong tệp xuất bảng tính.

> **Lưu ý áp dụng:** bài học trình bày phương pháp thiết kế và quản trị; không tự khẳng định một cơ sở xử lý, thời hạn lưu hoặc ngoại lệ pháp lý áp dụng cho mọi trường hợp. Khi triển khai phải xác định quy định, hợp đồng và chính sách cụ thể về minh bạch, quyền của chủ thể dữ liệu, chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.
