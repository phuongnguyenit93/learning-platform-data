# Data flow map và hệ thống liên quan

Trong chương **Khám phá và lập bản đồ dữ liệu** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, một câu hỏi nền tảng là: **dữ liệu cá nhân bắt đầu từ đâu, đi qua những hệ thống và bên nhận nào, được biến đổi và lưu lại ở những đâu?** Không thể bảo vệ quyền riêng tư trong toàn bộ vòng đời nếu chỉ biết tên cơ sở dữ liệu chính mà không biết các đường đi, bản sao và kết quả phát sinh.

**Data flow map** (bản đồ luồng dữ liệu) biểu diễn **nguồn thu → bước xử lý → nơi lưu → nơi sử dụng/chia sẻ → nơi dữ liệu tiếp tục tồn tại hoặc kết thúc vòng đời**. Bản đồ cho phép nhóm sản phẩm, kỹ thuật, bảo mật và quyền riêng tư cùng nhìn một quy trình: loại dữ liệu nào được thu, vì mục đích gì, được gửi cho ai, có tạo dữ liệu suy diễn không, lưu bao lâu và cần xử lý những đâu khi chủ thể yêu cầu xem, sửa hoặc xóa dữ liệu.

Giả sử người học hoàn thành một bài. Một sự kiện có thể đi từ trình duyệt đến API, được ghi vào kho tiến độ, đồng bộ sang kho báo cáo, xuất cho người hướng dẫn, gửi thông báo qua nhà cung cấp email và được sao lưu. Nếu bản đồ chỉ vẽ “trình duyệt → API → database”, những luồng còn lại rất dễ bị bỏ quên khi đánh giá chia sẻ hoặc xóa dữ liệu.

> **Nguyên tắc:** Bản đồ tốt phản ánh **luồng xử lý thực tế và trách nhiệm tại mỗi điểm**, bao gồm cả log, cache, hàng đợi, bản xuất, bên thứ ba và dữ liệu tạo ra. Việc vẽ một sơ đồ không tự chứng minh rằng luồng dữ liệu được xử lý hợp lệ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt data flow map với sơ đồ kiến trúc, danh mục dữ liệu (data inventory), data lineage và hồ sơ hoạt động xử lý.
2. Nhận diện nguồn, tiến trình, kho dữ liệu, luồng có hướng, bên nhận và ranh giới tin cậy trong một hệ thống.
3. Vẽ một bản đồ luồng dữ liệu ở mức tổng quan và mở rộng đến từng hệ thống hoặc đường truyền có rủi ro.
4. Gắn metadata về loại dữ liệu, mục đích, người nhận, bảo vệ truy cập, lưu giữ và yêu cầu của chủ thể dữ liệu với từng luồng.
5. Dùng bản đồ để tìm dữ liệu thu thừa, luồng ngoài mục đích, bản sao thiếu quản trị và điểm nghẽn đính chính/xóa.
6. Duy trì bản đồ khi tính năng, mô hình phân tích hoặc nhà cung cấp thay đổi, và sử dụng nó làm đầu vào cho Privacy by Design và đánh giá tác động quyền riêng tư.

## 2. Data flow map là gì?

Bản đồ luồng dữ liệu là mô tả **sự di chuyển và biến đổi của dữ liệu** giữa tác nhân, tiến trình và nơi lưu. Trong ngữ cảnh quyền riêng tư, dữ liệu được quan tâm là những thông tin liên quan đến cá nhân đã hoặc có thể nhận diện, kể cả dữ liệu quan sát, dữ liệu tính toán, nhãn suy diễn và hồ sơ hành vi.

Một bản đồ có thể gồm sơ đồ DFD (Data Flow Diagram) và bảng thông tin bổ sung. Sơ đồ giúp thấy đường đi; bảng bổ sung giúp trả lời những câu hỏi sơ đồ khó ghi hết:

- Dữ liệu **từ nguồn nào** được chuyển sang **đích nào**?
- Đó là **trường hoặc nhóm dữ liệu** gì, có liên quan đến người nhận diện được không?
- Nó được xử lý **vì mục đích gì**, theo điều kiện nào cần đánh giá?
- Nó chỉ đi qua hay **được lưu, kết hợp, tính toán, suy diễn** thành dữ liệu mới?
- **Ai vận hành và ai nhận** dữ liệu ở từng điểm, có hệ thống bên thứ ba không?
- **Thời hạn lưu giữ, sao lưu và xóa** là gì?
- Yêu cầu **truy cập, đính chính, hạn chế hoặc xóa** của chủ thể dữ liệu ảnh hưởng những nơi nào?

### 2.1. Khác với sơ đồ kiến trúc và data lineage

| Công cụ | Câu hỏi chính | Giá trị | Nếu dùng riêng sẽ thiếu gì? |
| --- | --- | --- | --- |
| **Data inventory / data catalog** | Có tập dữ liệu nào, ở kho nào, do ai sở hữu? | Liệt kê tài sản, trường, phân loại dữ liệu. | Chưa chắc thấy đường dữ liệu đi giữa các hệ thống. |
| **Data flow map / DFD** | Dữ liệu đi từ đâu qua đâu và được xử lý ra sao? | Nhìn được đường truyền, nút xử lý, nơi lưu, bên nhận. | Có thể thiếu lineage chi tiết từng cột và metadata pháp lý nếu chỉ vẽ. |
| **Data lineage** | Một kết quả được tạo từ các nguồn và phép biến đổi nào? | Lần theo dữ liệu gốc, job và kết quả. | Không tự cho biết căn cứ xử lý, thông báo hoặc quyền của cá nhân. |
| **Sơ đồ kiến trúc / mạng** | Dịch vụ và tài nguyên kết nối thế nào? | Hiểu triển khai, giao thức, phân vùng, độ sẵn sàng. | Kết nối có thể tồn tại nhưng không nói rõ loại dữ liệu và mục đích. |
| **Hồ sơ hoạt động xử lý** | Ai xử lý loại dữ liệu nào, nhằm mục đích gì và cho ai? | Quản trị trách nhiệm, người nhận, lưu giữ, đánh giá. | Thường thiếu cách dữ liệu thực sự di chuyển qua API, queue, log, job. |
| **Threat model** | Luồng có thể bị tấn công hoặc lộ ở ranh giới nào? | Đánh giá rủi ro bảo mật. | Không thay thế xác định mục đích, tối thiểu hóa và quyền chủ thể. |

Các tài liệu trên **bổ sung cho nhau**. Một bản đồ dữ liệu hữu dụng cho quyền riêng tư cần nối được mục đích nghiệp vụ với đường đi kỹ thuật và nơi lưu dữ liệu thực tế.

### 2.2. Đơn vị cơ bản của bản đồ

Một sơ đồ thường có **nút (node)**, **luồng có hướng (edge)** và **ranh giới (boundary)**.

| Thành phần | Ví dụ | Cách hiểu |
| --- | --- | --- |
| **Tác nhân bên ngoài** | Học viên, người hướng dẫn, đối tác. | Người hoặc tổ chức cung cấp/nhận dữ liệu. |
| **Điểm thu** | Biểu mẫu, API, SDK, webhook, công cụ nhập CSV. | Dữ liệu đi vào quy trình đang xét. |
| **Tiến trình** | Dịch vụ xác thực, tính tiến độ, job phân tích, mô hình dự đoán. | Dữ liệu được kiểm tra, thay đổi hoặc tạo kết quả mới. |
| **Kho dữ liệu** | Cơ sở dữ liệu, cache, queue bền vững, log, backup, data warehouse. | Dữ liệu được giữ trong một khoảng thời gian. |
| **Đầu ra** | Dashboard, báo cáo, API xuất, thông báo. | Dữ liệu đến người dùng hoặc hệ thống nhận. |
| **Nhà cung cấp** | Dịch vụ email, phân tích, lưu trữ, hỗ trợ khách hàng. | Đơn vị/hệ thống bên ngoài cần đánh giá vai trò và chia sẻ. |
| **Luồng** | API gửi trạng thái hoàn thành vào cơ sở dữ liệu. | Mũi tên thể hiện chiều, loại dữ liệu và mục đích. |
| **Ranh giới** | Trình duyệt ↔ máy chủ, hệ thống nội bộ ↔ nhà cung cấp. | Nơi kiểm soát, quyền và trách nhiệm có thể thay đổi. |

**Lưu ý:** một hệ thống có thể vừa là tiến trình xử lý, vừa là nơi lưu. Nếu trong cùng dịch vụ có nhiều loại dữ liệu hoặc quyền truy cập khác nhau, có thể chia thành nhiều nút để đánh giá rõ ràng.

## 3. Luồng, nơi lưu và ranh giới cần thể hiện gì?

### 3.1. Mỗi mũi tên phải có chiều và nội dung

Mũi tên “A → B” mới cho biết chiều. Để kiểm tra được, nên gắn mã như **F01**, loại dữ liệu và ý nghĩa.

Ví dụ:

- **F01:** học viên gửi sự kiện hoàn thành từ ứng dụng đến API.
- **F02:** API đã xác thực ghi trạng thái hợp lệ vào kho tiến độ.
- **F03:** job đồng bộ chuyển các trường cần thiết sang kho phân tích.
- **F04:** hệ thống báo cáo trả dữ liệu giới hạn cho người hướng dẫn.
- **F05:** dịch vụ thông báo gửi email tới nhà cung cấp.

Các luồng **request** và **response** có thể chứa dữ liệu khác nhau. Nếu API nhận mã khóa học nhưng trả email, tiến độ và thông tin cá nhân, việc chỉ vẽ request có thể bỏ qua nơi dữ liệu được tiết lộ.

### 3.2. Những nơi lưu dễ bị quên

Ngoài cơ sở dữ liệu chính, cần kiểm tra:

- Log ứng dụng, log truy cập, công cụ giám sát và thông báo lỗi.
- Cache, hàng đợi, hàng đợi lỗi (dead-letter queue), tác vụ chạy lại.
- Data warehouse, data lake, kho đặc trưng, chỉ mục tìm kiếm.
- Tệp CSV/Excel xuất báo cáo, thư mục dùng chung, máy nhân viên.
- Sao lưu, snapshot, kho khôi phục thảm họa.
- Dữ liệu thử nghiệm được sao chép từ sản xuất.
- Nơi lưu tại nhà cung cấp và dữ liệu họ tự tạo, ví dụ nhật ký gửi email.
- Kết quả suy diễn, nhãn phân nhóm và dữ liệu tạo bởi AI nếu liên quan đến cá nhân.

**Lưu tạm thời cũng có thể cần quản trị.** Một hàng đợi tồn tại ngắn vẫn có thể bị truy cập trái phép hoặc lưu lại nội dung trong log lỗi. Việc hết hạn bản ghi nguồn không tự động xóa dữ liệu phái sinh.

### 3.3. Ranh giới tin cậy và trách nhiệm

Ranh giới cho biết nơi mức tin cậy hoặc trách nhiệm quản trị thay đổi:

1. **Thiết bị → máy chủ:** dữ liệu từ client phải được xác minh; không tin định danh hoặc quyền do client tự khai.
2. **Dịch vụ nội bộ → dịch vụ nội bộ:** cần phân quyền và giới hạn trường dữ liệu dù cùng tổ chức.
3. **Tổ chức → nhà cung cấp:** xem xét vai trò, hợp đồng, mục đích, người nhận và biện pháp bảo vệ.
4. **Sản xuất → thử nghiệm:** tránh sao chép dữ liệu cá nhân thật khi không cần.
5. **Khu vực xử lý này → khu vực khác:** có thể cần đánh giá vị trí lưu, quyền truy cập và yêu cầu chuyển giao theo luật áp dụng.
6. **Hệ thống vận hành → người dùng/nhân viên:** phân quyền theo từng tài nguyên, lớp và nhiệm vụ.

**Ranh giới tin cậy khác ranh giới địa lý.** Một nhà cung cấp dùng cùng vùng đám mây vẫn có trách nhiệm và quyền khác; dữ liệu chuyển đến nơi khác không thể được đánh giá chỉ qua tên máy chủ.

## 4. Vẽ theo nhiều mức chi tiết

Bản đồ quá tổng quát sẽ bỏ sót nơi xử lý; bản đồ quá chi tiết dễ khó đọc. Nên bắt đầu từ bối cảnh và mở rộng các luồng quan trọng.

### 4.1. Mức 0 — Bối cảnh nghiệp vụ

Trình bày người/đơn vị nào trao đổi dữ liệu với quy trình.

~~~mermaid
flowchart LR
    U["Học viên"] -->|"F01: đăng nhập, hoạt động học"| P["Nền tảng học tập"]
    P -->|"F02: hiển thị tiến độ"| U
    P -->|"F03: báo cáo giới hạn"| T["Người hướng dẫn"]
    P -->|"F04: dữ liệu thông báo tối thiểu"| V["Nhà cung cấp email"]
    V -->|"F05: thông báo"| U
~~~

Ở mức này chưa thấy các kho, job và bản sao. Sơ đồ hữu ích để thống nhất phạm vi và nhóm người nhận, nhưng **chưa đủ cho yêu cầu xóa dữ liệu**.

### 4.2. Mức 1 — Hệ thống và kho lưu

Mở nền tảng thành những thành phần chính:

~~~mermaid
flowchart LR
    U["Học viên"] -->|"F01"| WEB["Ứng dụng web/mobile"]
    subgraph CORE["Các dịch vụ thuộc phạm vi nền tảng"]
        WEB -->|"F02: yêu cầu đã xác thực"| API["API tiến độ"]
        API -->|"F03: trạng thái hợp lệ"| DB[("Kho tiến độ")]
        DB -->|"F04: thay đổi cần đồng bộ"| Q[("Hàng đợi")]
        Q -->|"F05: sự kiện giới hạn"| ETL["Job xử lý"]
        ETL -->|"F06: chỉ số tiến độ"| WH[("Kho báo cáo")]
        API -->|"F07: nhật ký tối thiểu"| LOG[("Log vận hành")]
        DB -->|"F08: sao lưu"| BAK[("Kho backup")]
        WH -->|"F09"| REPORT["Cổng báo cáo"]
        API -->|"F10"| NOTIFY["Tích hợp thông báo"]
    end
    REPORT -->|"F11: báo cáo đúng quyền"| T["Người hướng dẫn"]
    NOTIFY -->|"F12: nội dung gửi tối thiểu"| EMAIL["Dịch vụ email bên ngoài"]
~~~

Cần mô tả rõ các ranh giới: thiết bị/người dùng với API, kho báo cáo với người hướng dẫn, tổ chức với nhà cung cấp email, và các quyền truy cập ở log/sao lưu. Sơ đồ không tự chứng minh các kết nối đã có kiểm soát.

### 4.3. Mức 2 — Trường, phép biến đổi và quyền

Phóng to luồng từ hàng đợi đến kho báo cáo. Ví dụ:

- Đầu vào: mã học viên, mã khóa học, mã bài, trạng thái hoàn thành, thời điểm.
- Kiểm tra: sự kiện có hợp lệ, có bị gửi lặp, thời điểm có phù hợp không?
- Biến đổi: đếm số bài hoàn thành; tính tỷ lệ trên số bài của khóa.
- Đầu ra: mã học viên, mã khóa, số bài/tỷ lệ hoàn thành, thời điểm tính.
- Nơi lưu: kho báo cáo, cache của dashboard nếu có.
- Nơi nhận: người hướng dẫn được phân quyền theo lớp/khóa.
- Mục đích: hiển thị tiến độ để hỗ trợ học tập.
- Quyền: khi nguồn bị đính chính, báo cáo cần cập nhật hoặc tính lại; khi dữ liệu đủ điều kiện xóa, kho báo cáo cũng phải được rà soát.

Những trường chính xác và quy tắc tính phải được xác minh với triển khai thực tế. Có thể giữ bảng ở mức từng trường thay vì đưa toàn bộ cột lên hình.

## 5. Ví dụ xuyên suốt: dữ liệu tiến độ học tập

**Phạm vi minh họa:** tính năng xem tiến độ và cấp chứng chỉ, đồng bộ số liệu cho người hướng dẫn, gửi thông báo liên quan và sao lưu.

### 5.1. Phân loại dữ liệu xuất hiện

| Nhóm | Ví dụ | Điểm cần lưu ý |
| --- | --- | --- |
| Định danh | Mã học viên, email. | Mã nội bộ vẫn có thể nhận diện gián tiếp; không tự xem là ẩn danh. |
| Sự kiện học | Hoàn thành bài, thời điểm cập nhật. | Giới hạn độ chi tiết và tần suất cần thiết. |
| Dữ liệu tính toán | Tổng số bài hoàn thành, tỷ lệ tiến độ. | Truy nguồn và đồng bộ sau đính chính. |
| Báo cáo | Tiến độ theo lớp, kỳ học. | Kiểm tra quyền từng lớp; nhóm rất nhỏ có thể lộ dữ liệu. |
| Thông báo | Email nhận, nội dung tối thiểu, trạng thái gửi. | Nhà cung cấp có thể tạo log và bản sao riêng. |
| Vận hành | Mã tương quan, trạng thái lỗi. | Tránh đưa token, nội dung cá nhân hoặc payload đầy đủ vào log. |
| Bản sao | Backup, cache, CSV tải xuống. | Cần lịch giữ và đường xử lý yêu cầu phù hợp. |

### 5.2. Danh sách luồng khớp với sơ đồ

| Mã | Nguồn → đích | Dữ liệu và mục đích | Điểm kiểm soát |
| --- | --- | --- | --- |
| **F01–F02** | Học viên → ứng dụng → API | Yêu cầu cập nhật tiến độ. | Thông báo phù hợp, xác thực và kiểm tra quyền phía máy chủ. |
| **F03** | API → kho tiến độ | Trạng thái đã kiểm tra. | Chống ghi trùng, giới hạn quyền ghi, toàn vẹn. |
| **F04–F05** | Kho → queue → job | Sự kiện để đồng bộ. | Chỉ truyền trường cần; quản lý thời hạn và đường lỗi. |
| **F06** | Job → kho báo cáo | Chỉ số tiến độ mới tạo. | Lưu lineage, lịch giữ riêng và quy trình sửa sai. |
| **F07** | API → log | Sự kiện vận hành tối thiểu. | Lọc dữ liệu nhạy cảm, giới hạn truy cập và thời hạn. |
| **F08** | Kho tiến độ → backup | Bản sao khôi phục. | Mã hóa/quyền phù hợp, thời hạn và kiểm thử phục hồi. |
| **F09–F11** | Kho báo cáo → cổng → người hướng dẫn | Báo cáo trong phạm vi công việc. | Quyền theo lớp, kiểm tra từng bản ghi, kiểm soát xuất. |
| **F10–F12** | API → tích hợp → dịch vụ email | Địa chỉ người nhận, nội dung thông báo. | Đánh giá nhà cung cấp, mục đích, hợp đồng, nơi lưu và yêu cầu quyền. |

Cần bổ sung luồng dữ liệu **phản hồi**, bản sao và trường thực tế sau khi đối chiếu với hệ thống. Ví dụ, nếu nhà cung cấp lưu kết quả gửi email và trả về mã lỗi chứa thông tin cá nhân, luồng đó cũng cần được ghi nhận.

### 5.3. Hồ sơ chi tiết cho một luồng

Bản đồ bằng hình nên được liên kết với metadata. Ví dụ YAML sau chỉ minh họa cấu trúc mô tả luồng thông báo, chưa phải dữ liệu đã được phê duyệt:

~~~yaml
flow_id: F12
name: learning_notification_delivery
source: notification_integration
destination: external_email_provider
data_subject_categories:
  - learner
data_categories:
  - recipient_email
  - minimal_message_content
purpose: deliver_learning_related_notification
trigger: approved_notification_event
transformation: build_message_with_necessary_fields
recipient:
  category: external_service
  legal_role: requires_review
storage:
  at_destination: requires_verification
  retention: follow_approved_schedule
security:
  - authenticated_connection
  - protected_transport
  - scoped_service_credentials
rights_handling:
  identify_access_correction_deletion_paths: true
geographic_processing:
  actual_locations: requires_verification
  transfer_requirements: assess_if_applicable
owner: assigned_notification_service_owner
verification:
  status: pending
  last_verified_at: null
~~~

Các trường “requires_review”, “requires_verification” và “pending” phải được xử lý bằng việc xác minh thực tế. Không tự điền một căn cứ pháp lý, khu vực lưu trữ hay thời hạn theo suy đoán chỉ để hồ sơ trông hoàn chỉnh.

## 6. Quy trình tám bước xây dựng data flow map

### Bước 1 — Xác định mục đích lập bản đồ và ranh giới phạm vi

Một đề bài tốt: “Tìm tất cả nơi **trạng thái và dữ liệu tiến độ học** được thu, tạo, truyền, lưu, chia sẻ để hỗ trợ minh bạch, đính chính và xóa theo phạm vi áp dụng.”

Ghi rõ chức năng, nhóm chủ thể dữ liệu, loại dữ liệu, hệ thống nằm trong phạm vi, người chịu trách nhiệm và mức chi tiết cần thiết. Nếu phạm vi quá rộng, có thể tách thành các quy trình nhỏ rồi liên kết với nhau qua hệ thống chung.

### Bước 2 — Liệt kê nút và các bên có liên quan

Phỏng vấn nhóm sản phẩm, kỹ thuật, vận hành, hỗ trợ, dữ liệu, bảo mật và quyền riêng tư; thu thập danh mục hệ thống, kết nối, kho, công cụ phân tích, dịch vụ thuê ngoài và quy trình xuất dữ liệu thủ công.

Không chỉ hỏi “database chính là gì?”. Hãy hỏi thêm: **log lỗi ở đâu**, có SDK nào thu sự kiện, job chạy theo lịch nào, nhân viên có xuất tệp về máy không, bản sao vào môi trường thử nghiệm có tồn tại không, và khi ngừng dùng dịch vụ đối tác dữ liệu còn ở phía họ không?

Đầu ra: danh sách nút, loại nút và **chủ sở hữu**.

### Bước 3 — Liệt kê và định danh luồng

Với mỗi cặp nguồn–đích, xác định chiều truyền và đặt mã luồng ổn định; ghi trường hoặc loại dữ liệu, mục đích, điều kiện kích hoạt, tần suất, khối lượng tương đối và phép biến đổi.

Ví dụ, tên một API “track” không đủ chứng minh nó chỉ gửi trạng thái bài học; nó có thể chứa định danh thiết bị, URL, thời gian chính xác hoặc toàn bộ payload. Cần đối chiếu với cấu hình và hành vi thực tế.

### Bước 4 — Vẽ nơi lưu và bản sao

Bổ sung cơ sở dữ liệu chính, queue bền vững, cache, log, dữ liệu phân tích, kho huấn luyện, bản xuất, backup và hệ thống nhà cung cấp. Vẽ luồng **xử lý lỗi, thử lại, phục hồi**, vì chúng có thể tạo bản sao mới.

Phân biệt **dữ liệu không còn hiển thị**, **đã xóa khỏi kho chính**, và **đã xử lý bản sao liên quan**. Những trạng thái này không giống nhau.

### Bước 5 — Gắn mục đích, trách nhiệm và ranh giới

Mỗi luồng cần có mục đích xử lý, người nhận, vị trí hoặc điều kiện chuyển giao cần xem xét, vai trò tổ chức, dữ liệu tối thiểu, biện pháp bảo vệ, lịch giữ và cách thực hiện quyền. Phân biệt **người có quyền vận hành hệ thống** với **người có thẩm quyền sử dụng dữ liệu cho mục đích mới**.

**Không tự suy vai trò pháp lý từ sơ đồ kỹ thuật.** Trách nhiệm của nhà cung cấp hoặc bên nhận phải được đánh giá theo hoạt động, hợp đồng và pháp luật áp dụng.

### Bước 6 — Đi xuyên một giao dịch mẫu

Dùng tài khoản thử nghiệm hoặc dữ liệu giả để kiểm tra luồng:

1. Gửi một sự kiện hoàn thành bài hợp lệ.
2. Xác định bản ghi tại API và kho tiến độ.
3. Theo dõi queue/job đồng bộ.
4. Kiểm tra chỉ số được tạo trong kho báo cáo.
5. Kiểm tra nội dung hiển thị cho người hướng dẫn có đúng phạm vi không.
6. Tìm log, cache, bản xuất và bản sao liên quan.
7. Mô phỏng sửa trạng thái và xem các hệ thống phụ thuộc có cập nhật không.
8. Mô tả đường xử lý nếu chủ thể yêu cầu xóa hợp lệ.

Walkthrough giúp phát hiện những luồng mà tài liệu cũ hoặc phỏng vấn chưa đề cập.

### Bước 7 — Xác minh từng luồng

Người sở hữu hệ thống đối chiếu bản đồ với cấu hình API, cấu trúc sự kiện, job, metadata lưu trữ, danh sách nhà cung cấp, cơ chế xuất dữ liệu và quy trình vận hành; chỉ dùng dữ liệu thật khi có quyền và nhu cầu phù hợp.

Có thể gán trạng thái:

| Trạng thái | Ý nghĩa |
| --- | --- |
| **Đã xác minh** | Có người chịu trách nhiệm và chứng cứ phù hợp với triển khai hiện tại. |
| **Cần xác minh** | Luồng mới được nhận diện, chưa đủ thông tin hoặc chưa đối chiếu. |
| **Đang thay đổi** | Có thay đổi trường dữ liệu, mục đích, bên nhận hoặc kiến trúc. |
| **Ngừng hoạt động** | Không còn truyền dữ liệu mới; vẫn phải kiểm tra bản sao hoặc quyền truy cập tồn đọng. |

“Đã vẽ” không có nghĩa “đã xác minh”. Nếu chưa biết bên nhận lưu bao lâu, ghi **chưa xác minh** và chỉ định ai sẽ làm rõ.

### Bước 8 — Biến khoảng trống thành hành động

Bản đồ cần dẫn đến quyết định cụ thể:

- Loại bỏ trường, sự kiện hoặc luồng thu thập không cần thiết.
- Đánh giá mục đích, căn cứ xử lý, minh bạch và người nhận đối với luồng mới.
- Bổ sung kiểm soát truy cập, dữ liệu truyền, log hoặc bản xuất.
- Thiết lập lịch giữ cho kho, bản sao và dữ liệu suy diễn.
- Hoàn thiện đường đính chính, xóa/hạn chế và khôi phục.
- Khởi động hoặc cập nhật PIA/DPIA khi mức rủi ro hoặc điều kiện áp dụng yêu cầu.

Mỗi việc nên có **chủ sở hữu, ưu tiên và tiêu chí hoàn thành**. Việc chỉ sửa nét vẽ mà không xử lý luồng có rủi ro sẽ không cải thiện quyền riêng tư.

## 7. Những rủi ro thường thấy qua bản đồ

### 7.1. Dữ liệu bị dùng ngoài mục đích

Nhóm vận hành thu tiến độ để hỗ trợ học viên; một nhóm khác muốn sao chép sang hệ thống tiếp thị. Trên sơ đồ xuất hiện đường mới từ kho tiến độ đến đối tác.

Cần hỏi: mục đích mới có được đánh giá chưa, dữ liệu nào thật sự cần, người nhận dùng ra sao, thông báo và quyền lựa chọn nào áp dụng, có thể gửi thống kê ít liên kết cá nhân hơn không?

### 7.2. Bản xuất thủ công biến thành kho dữ liệu mới

Dashboard cho phép nhân viên xuất CSV, sau đó gửi qua email và giữ trong thư mục dùng chung. Nếu bản đồ chỉ vẽ “database → dashboard”, đường dữ liệu thực tế còn “dashboard → CSV → máy nhân viên → email/thư mục”.

Cần quản lý quyền xuất, trường dữ liệu, người nhận, nơi lưu và lịch xử lý bản sao. Không giả định dữ liệu ra khỏi database thì không còn thuộc phạm vi trách nhiệm.

### 7.3. Suy diễn phát sinh từ dữ liệu quan sát

Từ sự kiện truy cập, hệ thống tạo điểm “khả năng bỏ dở”. Khi điểm gắn với mã học viên, nó có thể là dữ liệu cá nhân, dù là dự đoán và có thể sai.

Cần vẽ **đầu vào → xử lý → điểm/nhãn → nơi sử dụng**, gắn mục đích, độ tin cậy, giới hạn sử dụng, hậu quả, lịch giữ và đường xử lý khi dữ liệu nguồn sai.

### 7.4. Luồng lỗi làm rò rỉ hoặc giữ dữ liệu lâu hơn

Hàng đợi chỉ cần giữ sự kiện trong thời gian ngắn, nhưng bản ghi lỗi chứa toàn bộ payload được chuyển sang công cụ giám sát có lịch giữ dài hơn.

Cần vẽ nhánh lỗi và log, lọc dữ liệu dư thừa, xác định quyền truy cập và lịch giữ riêng. Đây thường là **luồng chưa nhìn thấy trong sơ đồ nghiệp vụ**.

### 7.5. Nhà cung cấp giữ dữ liệu và kết quả phụ trợ

Dịch vụ email có thể lưu địa chỉ người nhận, nội dung thông báo, trạng thái gửi, mã lỗi hoặc yêu cầu hỗ trợ. Cần đánh giá thực tế nhà cung cấp nhận gì, lưu bao lâu, ai có quyền và cách xử lý yêu cầu dữ liệu cá nhân khi áp dụng.

Khi chưa xác minh được, ghi nhận **khoảng trống thông tin** thay vì khẳng định dữ liệu đã được xóa hoặc không bao giờ rời một khu vực.

## 8. Data flow map trong toàn bộ vòng đời dữ liệu

Bản đồ giúp nối **quyết định thiết kế ban đầu** với trách nhiệm sau khi dữ liệu đã được sử dụng.

| Giai đoạn | Cách dùng bản đồ |
| --- | --- |
| **Xác định mục đích** | Liệt kê mục đích của từng luồng và kết quả tạo ra. |
| **Tối thiểu hóa** | Phát hiện biểu mẫu, SDK, log, API hoặc bản sao nhận dữ liệu vượt nhu cầu. |
| **Minh bạch** | Xác định nhóm dữ liệu, mục đích và người nhận cần giải thích phù hợp. |
| **Sử dụng** | Giới hạn hệ thống/bộ phận tiếp cận đúng vai trò, đúng dữ liệu. |
| **Chia sẻ** | Xác định chuyển giao nội bộ, cho đối tác và điều kiện liên quan đến vị trí xử lý. |
| **Lưu giữ** | Áp lịch theo từng kho, dữ liệu phái sinh, log, cache, bản xuất, backup. |
| **Đính chính** | Tìm kết quả tính toán, báo cáo hoặc nhãn phụ thuộc dữ liệu sai. |
| **Xóa/hạn chế** | Biết các hệ thống và bên nhận cần xem xét khi giải quyết yêu cầu hợp lệ. |
| **Đánh giá tác động** | Phân tích mức cần thiết, rủi ro, biện pháp, người chịu trách nhiệm. |

### 8.1. Yêu cầu xem dữ liệu

Khi một người yêu cầu tiếp cận dữ liệu cá nhân theo quyền áp dụng, bản đồ giúp nhóm tìm những hệ thống cần tra cứu: tài khoản, tiến độ, báo cáo, nhật ký, dữ liệu suy diễn và hệ thống hỗ trợ.

Bản đồ **không tự xác định mọi dữ liệu đều phải cung cấp**. Còn phải xác minh người yêu cầu, phạm vi quyền, ngoại lệ và dữ liệu của người thứ ba.

### 8.2. Yêu cầu đính chính

Nếu học viên chứng minh một bài đã hoàn thành nhưng dữ liệu ghi “chưa hoàn thành”, việc sửa kho nguồn có thể chưa đủ. Báo cáo, cache và điểm gợi ý có thể dùng trạng thái cũ.

~~~mermaid
flowchart TD
    R["Yêu cầu đính chính hợp lệ"] --> A["Xác minh bản ghi nguồn"]
    A --> B["Sửa theo quy trình"]
    B --> C["Tra data flow map và lineage"]
    C --> D["Tính lại kết quả phụ thuộc khi cần"]
    C --> E["Cập nhật cache, báo cáo, chỉ mục"]
    C --> F["Xem xét hệ thống và bên nhận liên quan"]
    D --> G["Xác minh kết quả, phản hồi"]
    E --> G
    F --> G
~~~

Cần phân biệt **đính chính dữ liệu nguồn** với **xem xét độ phù hợp của kết quả suy diễn**. Một dự đoán không có “đáp án đúng” tuyệt đối; trong trường hợp phù hợp có thể cần gắn cờ lỗi thời, tính lại hoặc hạn chế dùng thay vì sửa bằng tay thành một giá trị bất kỳ.

### 8.3. Yêu cầu xóa hoặc hạn chế xử lý

Đường đi trên bản đồ giúp xác định:

1. Nguồn chính và các bảng liên quan.
2. Dữ liệu phái sinh: chỉ số, nhãn, hồ sơ hành vi, báo cáo liên kết cá nhân.
3. Cache, queue, chỉ mục tìm kiếm, log và bản xuất.
4. Hệ thống/đối tác nhận dữ liệu cùng các điều kiện xử lý liên quan.
5. Sao lưu và việc tái áp dụng trạng thái xóa/hạn chế khi phục hồi.

Không nên khẳng định **xóa tức thì mọi bản sao** nếu chưa kiểm tra kiến trúc và nghĩa vụ lưu giữ. Việc xóa phụ thuộc quyền và ngoại lệ theo pháp luật, cùng quy trình hợp lệ; bản đồ giúp biết nơi phải đánh giá, nơi đã xử lý và nơi còn tồn đọng.

### 8.4. Thay đổi mục đích hoặc nhà cung cấp

Thêm SDK, trường dữ liệu mới, nhà cung cấp email, pipeline AI hay vùng lưu trữ có thể tạo **luồng mới hoặc nơi nhận mới**. Mỗi thay đổi cần rà soát lại bản đồ và các quyết định quyền riêng tư.

Một quy trình minh họa:

~~~text
Nếu thay đổi làm phát sinh:
    - dữ liệu cá nhân hoặc đặc trưng mới;
    - mục đích mới hoặc dự đoán mới;
    - hệ thống, kho, bản sao hoặc nơi nhận mới;
    - khu vực xử lý hay điều kiện chuyển giao mới;
    - cách lưu giữ, sửa hoặc xóa mới;
thì:
    cập nhật bản đồ và metadata;
    đánh giá quyền riêng tư và an toàn thông tin;
    phân công xử lý khoảng trống trước khi phát hành.
~~~

## 9. Dùng bản đồ để đánh giá tác động quyền riêng tư

Đánh giá tác động quyền riêng tư (PIA/DPIA tùy khung áp dụng) cần hiểu dữ liệu và hoạt động xử lý thực tế. Bản đồ hỗ trợ phân tích đặc biệt khi có **dữ liệu nhạy cảm, giám sát hành vi, dữ liệu trẻ em, lập hồ sơ, chia sẻ phức tạp hoặc quyết định có tác động đáng kể**.

| Quan sát trên bản đồ | Câu hỏi đánh giá | Kiểm soát có thể cân nhắc |
| --- | --- | --- |
| SDK gửi nhiều sự kiện | Mọi tín hiệu có cần cho mục đích không? | Giảm trường, giảm tần suất, tắt luồng không cần. |
| Hợp nhất nhiều nguồn | Có thể suy ra thông tin nhạy cảm hoặc tái nhận diện không? | Giới hạn nguồn, mục đích, độ chi tiết và quyền truy cập. |
| Job tạo điểm dự đoán | Điểm có chính xác, phù hợp và có ảnh hưởng gì đến con người? | Kiểm tra chất lượng, cách giải thích, quy trình xem xét lại. |
| Xuất dữ liệu sang đối tác | Người nhận, vai trò, hợp đồng và điều kiện xử lý là gì? | Rà soát hợp đồng, căn cứ, minh bạch, giới hạn chia sẻ. |
| Kho phân tích và backup | Những bản sao này được giữ bao lâu? | Thời hạn theo mục đích, kiểm tra quyền và khôi phục. |
| Luồng qua ranh giới tin cậy | Ai có thể đọc/sửa dữ liệu khi chuyển giao? | Xác thực, phân quyền, mã hóa, kiểm soát khóa. |
| Đường xóa thiếu điểm đến | Yêu cầu có được xử lý hết các hệ thống liên quan không? | Giao chủ sở hữu, bổ sung luồng xóa, kiểm chứng kết quả. |

**Không suy vai trò pháp lý chỉ từ mũi tên kỹ thuật.** Một nhà cung cấp có thể xử lý theo chỉ dẫn hoặc có vai trò khác tùy hoạt động, hợp đồng và pháp luật. Cơ sở xử lý, nghĩa vụ thông báo, điều kiện chuyển giao và ngưỡng PIA/DPIA phải được xác định theo bối cảnh thực tế.

Kết quả đánh giá nên dẫn đến **thay đổi rõ ràng**: bỏ luồng thừa, giảm trường, giới hạn người nhận, đặt lịch giữ, bảo vệ bản xuất hoặc hoàn thiện xử lý quyền. Ghi người phụ trách và thời hạn; không coi bản đồ “đã được vẽ” là kết quả giảm rủi ro.

## 10. Bảo trì bản đồ như tài liệu sống

Data flow map có thể lỗi thời ngay khi nhóm thêm công cụ phân tích, đổi pipeline, sửa cách ghi log hoặc chuyển nhà cung cấp. Cần cơ chế quản lý thay đổi:

- **Chủ sở hữu nghiệp vụ** xác nhận mục đích, nhóm người nhận, tính cần thiết và lịch giữ.
- **Chủ sở hữu kỹ thuật** xác nhận API, kho, queue, log, SDK, job và cấu hình triển khai.
- **Người phụ trách bảo mật/quyền riêng tư** rà soát luồng có rủi ro hoặc thay đổi đáng kể.
- **Mã luồng ổn định** liên kết bản đồ, bảng metadata, quyết định và vấn đề còn mở.
- **Ngày xác minh/phiên bản** cho biết sơ đồ phản ánh thời điểm nào.
- **Điểm rà soát trước phát hành** khi thêm trường, tích hợp, nơi nhận, mục đích hoặc luồng chia sẻ.
- **Rà soát sau sự cố hoặc yêu cầu quyền bị thiếu** để sửa bản đồ và quy trình vận hành.

### 10.1. Mẫu metadata cho một bản đồ

~~~yaml
map_id: learner_progress_flow
scope: learner_progress_and_related_reports
version: 1
business_owner: assigned_product_owner
technical_owner: assigned_engineering_owner
privacy_review_status: pending
systems:
  - id: progress_api
    type: processing_service
  - id: progress_db
    type: primary_data_store
  - id: analytics_job
    type: transformation_service
  - id: reporting_db
    type: derived_data_store
  - id: email_provider
    type: external_recipient
flows:
  - id: F03
    from: progress_api
    to: progress_db
    purpose: maintain_authorized_completion_status
    categories: [learner_id, course_id, lesson_id, status]
    retention_ref: approved_progress_data_schedule
  - id: F06
    from: analytics_job
    to: reporting_db
    purpose: create_progress_reports
    categories: [learner_id, course_id, completion_summary]
    rights_handling: update_after_source_correction_if_applicable
  - id: F12
    from: progress_api
    to: email_provider
    purpose: deliver_approved_notifications
    categories: [recipient_email, minimal_message_content]
    recipient_review: required
last_verified_at: null
review_trigger:
  - new_field
  - changed_purpose
  - new_provider
  - new_storage_or_retention_rule
~~~

Mẫu này chỉ mô tả **cách ghi nhận**. Các trường “pending”, “required” và “null” cần có người xác minh trước khi sử dụng bản đồ trong phê duyệt; ví dụ không phản ánh một hệ thống thật.

### 10.2. Tiêu chí chất lượng

Bản đồ **đủ dùng cho mục đích đánh giá đã xác định** khi:

1. Phạm vi, người chịu trách nhiệm, ngày rà soát rõ ràng.
2. Có các nguồn thu, hệ thống xử lý, kho, bên nhận và luồng quan trọng.
3. Mỗi luồng có mã, dữ liệu, mục đích và điểm đi/đến.
4. Có đánh dấu dữ liệu cá nhân, dữ liệu phái sinh và ranh giới.
5. Không bỏ quên cache, log, bản xuất, sao lưu có ý nghĩa.
6. Có đường truy nguồn và xử lý quyền đính chính/xóa theo phạm vi.
7. Đã đối chiếu với nguồn chứng cứ và người sở hữu hệ thống.
8. Các phần chưa xác minh có trạng thái và người chịu trách nhiệm.
9. Có quy trình cập nhật khi thay đổi thực tế.

Không nhất thiết phải vẽ **từng gói tin mạng**. Mức chi tiết phải đủ để trả lời câu hỏi quyền riêng tư và kiểm soát rủi ro, phù hợp chức năng đang xét.

## 11. Các lỗi thường gặp

| Sai sót | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ vẽ kiến trúc mạng. | Không biết dữ liệu cá nhân hay mục đích từng luồng. | Ghi dữ liệu, mục đích và người nhận theo mũi tên. |
| Bỏ qua log và SDK. | Không nhận diện nguồn thu hoặc kho dữ liệu nhạy cảm. | Kiểm kê sự kiện, log, đường lỗi và công cụ giám sát. |
| Không vẽ kết quả suy diễn. | Bỏ sót hồ sơ hành vi, điểm số và nơi sử dụng. | Gắn lineage đầu vào–biến đổi–đầu ra. |
| Gộp mọi nhà cung cấp thành “cloud”. | Không phân biệt vai trò, điều kiện chia sẻ, thời hạn. | Tách dịch vụ và bên nhận theo mức cần đánh giá. |
| Coi mã nội bộ là ẩn danh. | Đánh giá sai rủi ro tái nhận diện. | Xem khả năng liên kết đến người và dữ liệu phụ trợ. |
| Xem xóa khỏi DB chính là xóa hoàn tất. | Cache, báo cáo, bản xuất, backup vẫn còn dữ liệu. | Gắn điểm lưu và cách xử lý từng bản sao. |
| Chỉ vẽ luồng tự động. | Bỏ sót CSV, email, thao tác thủ công. | Phỏng vấn nhóm vận hành và hỗ trợ. |
| Điền thời hạn/lãnh thổ xử lý theo suy đoán. | Bản đồ thể hiện sự chắc chắn sai. | Đánh dấu cần xác minh và giao người làm rõ. |
| Không cập nhật bản đồ sau thay đổi. | Ra quyết định trên dữ liệu cũ. | Nối rà soát bản đồ với phát hành và thay đổi nhà cung cấp. |

## 12. Bài tập thực hành: phát hiện luồng bị bỏ sót

Một nhóm phát hiện rằng mỗi đêm có tác vụ xuất dữ liệu từ kho tiến độ đến công cụ phân tích của bên thứ ba. Tệp chứa mã học viên, email, tổng thời gian hoạt động và điểm dự đoán “cần hỗ trợ”. Luồng này chưa từng có trên sơ đồ.

### 12.1. Những gì cần tìm hiểu

- Job nào chạy, do ai quản lý, kích hoạt khi nào? Có đang hoạt động thật không?
- Tệp chứa những trường nào; có dữ liệu suy diễn hoặc thông tin nhạy cảm không?
- Mục đích tạo tệp và sử dụng tại nhà cung cấp là gì?
- Có thể bỏ email và dùng thống kê tổng hợp thay vì từng người không?
- Dữ liệu được lưu ở nơi nào, ai có thể tải, thời hạn giữ và nơi xử lý thực tế?
- Quyền hoặc cơ sở chia sẻ đã được đánh giá, thông báo có phản ánh hoạt động không?
- Khi một học viên được đính chính hoặc xóa dữ liệu hợp lệ, tệp và dữ liệu đã gửi được xử lý thế nào?
- Luồng đó có thể được tạm dừng hoặc giảm dữ liệu trong lúc đánh giá không?

### 12.2. Mở rộng sơ đồ

~~~mermaid
flowchart LR
    DB[("Kho tiến độ")] -->|"F13: đọc theo lịch"| JOB["Job xuất"]
    JOB -->|"F14: tệp CSV"| EXPORT[("Kho bản xuất")]
    EXPORT -->|"F15: truyền tới bên ngoài"| EXT["Dịch vụ phân tích"]
    JOB -->|"F16: trạng thái chạy tối thiểu"| LOG[("Log vận hành")]
    EXT -. "F17: kết quả nếu có, cần xác minh" .-> USE["Hệ thống sử dụng kết quả"]
~~~

Mũi tên F17 được đánh dấu **chưa xác minh**. Không nên tự khẳng định bên thứ ba có gửi kết quả về nếu chưa thấy chứng cứ. Sau khi kiểm tra thực tế, cập nhật sơ đồ và bảng metadata tương ứng.

### 12.3. Kết quả cần đạt

Đầu ra không chỉ là sơ đồ có mũi tên mới. Phải có chủ sở hữu luồng, dữ liệu, mục đích, điều kiện chia sẻ, bên nhận, nơi lưu, thời hạn, bảo vệ truy cập và cách thực hiện quyền. Nếu phát hiện luồng xử lý không phù hợp, cần giao hành động khắc phục hoặc dừng/giới hạn luồng theo quy trình thích hợp.

## 13. Tự kiểm tra kiến thức

**Câu hỏi 1.** Sơ đồ ứng dụng chỉ có trình duyệt, API và cơ sở dữ liệu. Nhóm nói đã đủ để giải quyết mọi yêu cầu xóa. Bạn hỏi gì thêm?

**Gợi ý:** Có phân tích, cache, queue, log, bản xuất, sao lưu, dữ liệu suy diễn hoặc đối tác không? Có lịch giữ, ngoại lệ và đường xử lý yêu cầu tại các điểm đó chưa?

**Câu hỏi 2.** Tên nhà cung cấp xuất hiện trên sơ đồ có đủ để biết vai trò pháp lý và căn cứ chia sẻ không?

**Gợi ý:** Chưa. Cần đánh giá hợp đồng, hoạt động thực tế, mục đích, vai trò và luật áp dụng. Sơ đồ hỗ trợ tìm nơi xử lý, không tự kết luận thẩm quyền.

**Câu hỏi 3.** Vì sao phải biểu diễn bước tính tỷ lệ hoàn thành, dù chỉ là một phép chia?

**Gợi ý:** Tỷ lệ là dữ liệu phát sinh có thể gắn với cá nhân; cần biết nguồn, phép tính, độ mới, nơi lưu và điều gì xảy ra khi dữ liệu nguồn bị sửa.

**Câu hỏi 4.** Một SDK không có tài liệu rõ về các trường được gửi. Bạn đánh dấu “đã xác minh” được không?

**Gợi ý:** Không. Ghi trạng thái “cần xác minh”, người phụ trách và phương pháp đối chiếu cấu hình/hành vi thực tế trước khi sử dụng kết luận.

**Câu hỏi 5.** Vẽ xong bản đồ có nghĩa đã bảo đảm quyền riêng tư chưa?

**Gợi ý:** Chưa. Cần tiếp tục kiểm tra mục đích, cơ sở, tối thiểu hóa, minh bạch, người nhận, an toàn thông tin, lưu giữ, quyền chủ thể và biện pháp giảm rủi ro thực tế.

## 14. Danh sách kiểm tra

- [ ] Có phạm vi, mục đích bản đồ, chủ sở hữu, phiên bản, ngày rà soát.
- [ ] Đã nhận diện các nhóm chủ thể và loại dữ liệu cá nhân, gồm dữ liệu quan sát/suy diễn.
- [ ] Có nguồn thu: biểu mẫu, API, SDK, webhook, tệp nhập và nguồn bên thứ ba.
- [ ] Có hệ thống xử lý, kho, cache, queue, log, bản xuất, backup và dữ liệu tạo ra.
- [ ] Mỗi mũi tên có chiều, mã, loại dữ liệu và mục đích rõ ràng.
- [ ] Có ranh giới tin cậy, tổ chức và khu vực xử lý khi liên quan.
- [ ] Có đánh giá người nhận, vai trò, chia sẻ và điều kiện chuyển giao phù hợp.
- [ ] Có metadata quyền truy cập, biện pháp bảo vệ và lịch giữ.
- [ ] Có data lineage hoặc đường tìm từ nguồn đến kết quả phái sinh khi cần.
- [ ] Đã xét đính chính, xóa/hạn chế, hệ thống phụ thuộc và khôi phục sau sao lưu.
- [ ] Đã xác minh ít nhất một luồng đầu–cuối và rà soát nguồn chứng cứ cần thiết.
- [ ] Các điểm chưa rõ được đánh dấu, có chủ sở hữu và kế hoạch làm rõ.
- [ ] Có hành động xử lý rủi ro, quản trị thay đổi và thời điểm rà soát lại.

## 15. Ghi nhớ

**Data flow map** cho thấy dữ liệu được **thu, tạo, truyền, xử lý, lưu và chia sẻ** qua những hệ thống/bên nhận nào. Nó cần kết hợp **nút, mũi tên, ranh giới, kho dữ liệu và metadata**, đồng thời liên kết với danh mục dữ liệu, data lineage và hồ sơ hoạt động xử lý khi cần.

Một bản đồ đáng dùng phải **được xác minh với hệ thống thực tế, ghi rõ phần chưa chắc chắn và duy trì khi có thay đổi**. Đặc biệt, đừng bỏ qua log, bản xuất, dữ liệu suy diễn, nhà cung cấp và sao lưu — những nơi dễ bị quên khi một người yêu cầu sửa hoặc xóa dữ liệu.

Trong **SECURITY_DATA_PROTECTION_PRIVACY**, lập bản đồ luồng dữ liệu là nền tảng của **Privacy by Design**: hiểu dữ liệu đi đâu và tạo ra điều gì để giảm thu thập, giải thích minh bạch, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư trong toàn bộ vòng đời.
