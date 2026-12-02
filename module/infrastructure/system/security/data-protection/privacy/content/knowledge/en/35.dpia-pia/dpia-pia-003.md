# Mô tả hoạt động xử lý trong DPIA và PIA

Trước khi đánh giá một hoạt động xử lý dữ liệu cá nhân có cần thiết, tương xứng và an toàn hay không, nhóm thực hiện phải biết **điều gì thực sự xảy ra với dữ liệu**. Một mô tả như “ứng dụng thu thập thông tin khách hàng để cung cấp dịch vụ” không đủ để đánh giá quyền riêng tư: nó không cho biết thu thập trường nào, ở thời điểm nào, ai xem được, dữ liệu đi tới hệ thống nào, có chia sẻ ra ngoài hay không và bao giờ bị xóa.

Trong chương **DPIA và PIA**, *mô tả hoạt động xử lý* là nền tảng để thực hiện **Data Protection Impact Assessment (DPIA)** hoặc **Privacy Impact Assessment (PIA)**. Bài này thuộc mô-đun **SECURITY_DATA_PROTECTION_PRIVACY**, nhấn mạnh bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân: xác định mục đích, tối thiểu hóa thu thập, thông báo minh bạch, Privacy by Design, kiểm soát chia sẻ, lưu giữ/xóa và quyền của chủ thể dữ liệu.

**Nguyên tắc trung tâm:** Mô tả hoạt động xử lý phải đủ cụ thể, có thể đối chiếu với hệ thống thực tế và truy ra nguồn bằng chứng. Mô tả là **đầu vào của đánh giá rủi ro**, không phải kết luận rằng hoạt động đã tuân thủ hoặc đủ an toàn.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định **phạm vi, mục đích, các bên và công đoạn** của một hoạt động xử lý để đưa vào DPIA/PIA.
2. Lập danh mục **chủ thể dữ liệu, loại dữ liệu, nguồn thu thập, mục đích của từng nhóm trường, bên nhận và nơi lưu**.
3. Vẽ luồng dữ liệu có các ranh giới hệ thống, tổ chức và quốc gia; bao gồm luồng đồng bộ, bất đồng bộ, log, backup và nhà cung cấp.
4. Mô tả điều kiện truy cập, khả năng liên kết, thời hạn lưu, căn cứ kết thúc xử lý, xóa dữ liệu và cách thực hiện quyền chủ thể.
5. Phân biệt **thực tế đã xác minh, giả định, quyết định thiết kế và khoảng trống chưa có bằng chứng**.
6. Sử dụng mẫu mô tả để chuyển sang các bước đánh giá tính cần thiết, tính tương xứng và rủi ro còn lại.

## 2. DPIA/PIA là gì và mô tả nằm ở đâu?

**DPIA** thường là một đánh giá có cấu trúc về tác động của hoạt động xử lý dữ liệu cá nhân đối với quyền và tự do của con người, gắn với những yêu cầu của chế độ pháp lý áp dụng. **PIA** là thuật ngữ rộng hơn trong nhiều khuôn khổ quản trị để đánh giá tác động về quyền riêng tư của hệ thống, sản phẩm, chính sách hoặc quy trình.

Tên gọi, ngưỡng bắt buộc, thời điểm thực hiện, mẫu hồ sơ, bên phê duyệt và nghĩa vụ tham vấn **khác nhau theo pháp luật và tổ chức**. Không được suy ra rằng mọi PIA đều thay thế được hồ sơ DPIA bắt buộc, hoặc một biểu mẫu chung đã đáp ứng mọi yêu cầu pháp lý.

Một quy trình thực hiện điển hình:

```mermaid
flowchart TD
    A["Xác định thay đổi/sản phẩm cần đánh giá"] --> B["Sàng lọc nghĩa vụ và phạm vi"]
    B --> C["Mô tả hoạt động xử lý thực tế"]
    C --> D["Đánh giá cần thiết, tương xứng và quyền chủ thể"]
    D --> E["Nhận diện và ước lượng rủi ro"]
    E --> F["Biện pháp giảm thiểu và rủi ro còn lại"]
    F --> G{"Đủ điều kiện quyết định?"}
    G -- "Chưa" --> H["Bổ sung thiết kế, bằng chứng hoặc tham vấn"]
    H --> C
    G -- "Có" --> I["Phê duyệt và theo dõi thay đổi"]
```

Ở bước **mô tả**, người thực hiện tập trung vào những gì **có**, **sắp có** và **chưa biết**, tránh trộn lẫn với kết luận sớm như “rủi ro thấp”, “đã ẩn danh” hoặc “hoàn toàn hợp pháp”.

### 2.1. Phân biệt các hiện vật liên quan

| Hiện vật | Câu hỏi chính | Quan hệ với mô tả hoạt động xử lý |
|---|---|---|
| **Sơ đồ kiến trúc** | Các thành phần kỹ thuật kết nối với nhau thế nào? | Làm rõ đường truyền nhưng thường thiếu mục đích, căn cứ, quyền chủ thể và thời hạn lưu. |
| **Data inventory / data catalog** | Có những tập dữ liệu và trường nào? | Cung cấp danh sách dữ liệu; chưa chắc mô tả được hoạt động và dòng chảy. |
| **Record of Processing Activities (RoPA)** | Tổ chức đang thực hiện những hoạt động xử lý nào và thông tin quản trị liên quan? | Có thể tái sử dụng dữ liệu đầu vào; phạm vi và yêu cầu pháp lý không mặc nhiên giống DPIA. |
| **Mô tả xử lý trong DPIA/PIA** | Ai xử lý dữ liệu gì, vì sao, như thế nào, ở đâu, bao lâu, với bên nào và theo quy mô nào? | Kết hợp bản đồ dữ liệu, mục đích, vai trò, công nghệ và vòng đời. |
| **Đánh giá rủi ro** | Điều gì có thể gây hại, khả năng và mức độ tác động ra sao? | Dùng mô tả làm cơ sở; không thay thế bằng những tuyên bố chung chung. |
| **Thông báo quyền riêng tư** | Người dùng cần được giải thích thông tin nào về việc xử lý? | Phải nhất quán với thực tế nhưng không chứa toàn bộ chi tiết nội bộ nhạy cảm. |

## 3. Xác định đơn vị đánh giá và ranh giới phạm vi

Một tổ chức có thể có hàng chục hệ thống nhưng DPIA/PIA thường cần mô tả theo **một hoạt động xử lý hoặc nhóm hoạt động liên quan đến mục đích xác định**, thay vì chép lại cả kiến trúc doanh nghiệp.

### 3.1. Mẫu định nghĩa phạm vi

| Trường | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Tên hoạt động** | Tên ngắn gọn có thể dùng để quản lý hồ sơ? | Nhắc lịch hẹn khám qua ứng dụng. |
| **Mục đích kinh doanh** | Kết quả người dùng hoặc nghiệp vụ cần đạt? | Giúp người đại diện xem và nhận nhắc lịch đã đăng ký. |
| **Điểm bắt đầu** | Dữ liệu được đưa vào luồng từ đâu? | Người đại diện đặt lịch trong ứng dụng. |
| **Điểm kết thúc** | Khi nào hoạt động hoàn thành? | Lịch hẹn đã qua; hoàn tất thông báo và xử lý hậu kiểm theo chính sách. |
| **Kênh tham gia** | Web, mobile, API, quầy tiếp nhận, call center? | Mobile app và hệ thống phòng khám. |
| **Thành phần trong phạm vi** | Những hệ thống và nhà cung cấp nào xử lý dữ liệu? | App, API, scheduling DB, SMS provider, logging, backup. |
| **Ngoài phạm vi và lý do** | Các hệ thống liên quan nào được đánh giá riêng? | Hồ sơ điều trị y khoa, nếu được mô tả trong quy trình xử lý độc lập. |
| **Tình trạng** | Đang thiết kế, thử nghiệm, sản xuất, thay đổi lớn? | Thiết kế mới dự kiến triển khai. |
| **Chủ sở hữu** | Ai chịu trách nhiệm xác nhận mô tả? | Product owner cùng data owner và nhóm quyền riêng tư. |

**Không cắt phạm vi để che khuất rủi ro.** Nếu ứng dụng gửi ID lịch hẹn đến dịch vụ thông báo thì đường gửi và bên nhận đó thuộc bản đồ xử lý, dù không trực tiếp quyết định nghiệp vụ. Nếu hai hoạt động có mục đích, người nhận hoặc cách lưu giữ khác nhau, có thể tách thành các mô tả riêng nhưng phải thể hiện mối liên hệ.

### 3.2. Ghi mục đích đủ cụ thể

Các mục đích quá chung như “nâng cao trải nghiệm” hoặc “phục vụ kinh doanh” khó dùng để đánh giá tính cần thiết.

Ví dụ mục đích cụ thể hơn:

- Xác nhận lịch hẹn do người đại diện tạo.
- Gửi một thông báo nhắc trước giờ hẹn theo lựa chọn phù hợp.
- Cho nhân viên được phân công xem danh sách lịch trong ca để chuẩn bị tiếp nhận.
- Ghi audit đối với thao tác xem/sửa lịch hẹn nhạy cảm.
- Tổng hợp tỷ lệ hủy lịch bằng số liệu ít nhận dạng, nếu đó là mục đích riêng đã xác định.

Mỗi mục đích cần chỉ ra **tập dữ liệu cần thiết**, bên xử lý, thời điểm sử dụng và nguyên tắc lưu giữ. Không dùng cùng một mục đích để tự động biện minh cho marketing, phân tích hành vi hoặc chia sẻ dữ liệu với một đối tác mới.

## 4. Liệt kê chủ thể dữ liệu và bối cảnh xử lý

DPIA/PIA cần biết **ai có dữ liệu bị xử lý** và quan hệ của họ với sản phẩm.

| Nhóm chủ thể | Ví dụ dữ liệu có thể liên quan | Lưu ý |
|---|---|---|
| Người dùng chính | Mã tài khoản, liên hệ, lựa chọn thông báo. | Có quyền lựa chọn và thao tác nào? |
| Trẻ em/người cần bảo vệ đặc biệt | Mã hồ sơ, lịch hẹn, thông tin liên quan chăm sóc. | Khả năng dễ bị tổn thương, quyền đại diện, mức độ nhạy cảm và ngoại lệ áp dụng. |
| Người đại diện hoặc người liên hệ | Thẩm quyền liên hệ, số điện thoại, quan hệ được xác minh. | Không mặc nhiên cho phép tiếp cận mọi trường dữ liệu. |
| Nhân viên thực hiện | Mã nhân viên, lịch phân công, audit thao tác. | Dữ liệu nhân viên trong log cũng là dữ liệu cá nhân. |
| Bên thứ ba có dữ liệu gián tiếp | Người nhận thông báo, người xuất hiện trong ghi chú. | Không phải lúc nào họ cũng trực tiếp cung cấp thông tin. |

Ngoài loại chủ thể, ghi thêm quy mô dự kiến (số chủ thể, số bản ghi, tần suất), địa bàn, kênh truy cập, thời gian dự kiến, tính thường xuyên/khối lượng lớn và liệu có phân tích hành vi, theo dõi hệ thống hay quyết định tự động không.

**Quy mô là dữ liệu đầu vào để đánh giá**, không phải kết luận về mức rủi ro. Một tập nhỏ nhưng chứa thông tin cực kỳ nhạy cảm hoặc thuộc nhóm dễ bị tổn thương vẫn cần được xem xét kỹ.

## 5. Lập danh mục dữ liệu theo trường và mục đích

Nên liệt kê những trường xử lý thực tế, tránh dùng một mục “thông tin cá nhân” chung cho mọi hệ thống.

| Nhóm trường | Ví dụ minh họa | Mục đích có thể phù hợp | Cần kiểm tra |
|---|---|---|---|
| **Định danh** | `account_ref`, `appointment_ref`. | Liên kết yêu cầu với tài khoản/lịch đúng quyền. | Mã có thể truy ngược hoặc nối giữa nhiều hệ thống? |
| **Liên hệ** | Số điện thoại hoặc địa chỉ email người nhận. | Gửi nhắc lịch theo kênh đã chọn. | Có cần gửi cho mọi bên xử lý không? |
| **Giao dịch** | Thời gian hẹn, địa điểm khám. | Sắp xếp lịch và gửi nhắc. | Chi tiết nào làm lộ tình trạng sức khỏe? |
| **Dữ liệu đặc biệt/nhạy cảm** | Nhóm dịch vụ y tế hoặc nhu cầu hỗ trợ. | Chỉ khi tính năng cụ thể thực sự cần. | Có thể loại khỏi thông báo và log không? |
| **Quyền đại diện** | `representative_relation_ref`, trạng thái xác minh. | Cho phép thao tác đúng chủ thể. | Hiệu lực, thu hồi, hạn chế tiết lộ? |
| **Thiết bị/telemetry** | Mã thiết bị, IP, log ứng dụng. | Bảo mật và xử lý lỗi ở mức cần thiết. | Thu thập tự động từ SDK nào, giữ bao lâu? |
| **Dữ liệu dẫn xuất** | Nhóm tỷ lệ hủy lịch, mã phân loại. | Thống kê vận hành có căn cứ. | Có còn khả năng nhận dạng từ nhóm nhỏ? |

### 5.1. Mẫu câu hỏi cho mỗi trường

1. Trường này được **lấy từ đâu**: người dùng nhập, hệ thống khác trả, đối tác gửi hay tự suy luận?
2. Trường phục vụ **mục đích nào** và bước nghiệp vụ cụ thể nào?
3. Bước đó có thực sự cần độ chi tiết hiện tại không?
4. Trường có được **xem như dữ liệu cá nhân hoặc nhạy cảm** theo bối cảnh và pháp luật áp dụng không?
5. Có đưa vào payload, token, log, cache, chỉ mục tìm kiếm, dữ liệu phân tích hoặc bản sao lưu không?
6. Ai được nhận, ai được truy cập, ai có thể tra lại danh tính?
7. Khi nào trường hết cần thiết và đường **xóa/chỉnh sửa** cụ thể là gì?

Có thể nhóm các trường có cùng mục đích/đường đi khi hợp lý, nhưng không nên gộp email, dữ liệu sức khỏe và mã kỹ thuật vào một nhãn “dữ liệu người dùng” vì các mức nhạy cảm và kiểm soát khác nhau.

### 5.2. Phân biệt dữ liệu gốc, suy ra và giả danh

Ví dụ `appointment_ref` thay tên bệnh nhân nhưng được liên kết với lịch khám ở server. Đây vẫn là **tham chiếu có thể liên kết tới cá nhân** trong bối cảnh thực tế. Việc hash hoặc thay ID không tự động khiến dữ liệu thành ẩn danh. Dữ liệu tổng hợp cũng phải xem xét nguy cơ suy luận từ ô nhỏ, phép truy vấn chênh lệch hoặc kết hợp nhiều nguồn.

Mô tả không chỉ liệt kê trường nhận từ client. Phải bao gồm **dữ liệu do hệ thống tạo** như score, nhãn phân nhóm, dự đoán, log truy cập, transaction ID và profile hành vi khi có.

## 6. Nhận diện các vai trò và trách nhiệm xử lý

Cần phân biệt **vai trò pháp lý trong việc quyết định mục đích/phương tiện xử lý** với **vai trò kỹ thuật quản trị hạ tầng**. Thuật ngữ cụ thể phụ thuộc chế độ pháp luật được áp dụng.

| Vai trò/bên liên quan | Nội dung cần ghi | Câu hỏi kiểm tra |
|---|---|---|
| Đơn vị quyết định mục đích/phương tiện | Tên đơn vị, trách nhiệm, đầu mối liên hệ. | Ai quyết định lý do thu thập, trường dữ liệu, thời hạn? |
| Đơn vị xử lý theo chỉ dẫn | Dịch vụ cloud, nhắn tin, hỗ trợ vận hành khi có xử lý theo chỉ dẫn. | Bên nào xử lý dữ liệu, theo chỉ dẫn/hợp đồng nào? |
| Đơn vị cùng quyết định, nếu có | Những quyết định thực sự do nhiều bên phối hợp đưa ra. | Có quyết định chung về mục đích/phương tiện không? |
| Đơn vị nhận dữ liệu độc lập | Bên thứ ba dùng dữ liệu theo vai trò, mục đích của họ khi hợp lệ. | Ai là người nhận và mục đích xử lý tiếp là gì? |
| Các nhóm nội bộ | Chăm sóc khách hàng, chuyên môn, vận hành, an ninh. | Ai chỉ cần metadata, ai được xem dữ liệu gốc? |
| Chủ thể và người đại diện | Người cung cấp thông tin, người được phép đại diện theo điều kiện phù hợp. | Thẩm quyền được xác minh và cập nhật thế nào? |

Một nhà cung cấp công nghệ **không mặc nhiên luôn là bên xử lý theo chỉ dẫn**; phải xác minh thực chất họ sử dụng dữ liệu thế nào. Việc mô tả “lưu trong cloud” chưa đủ: cần xác định nhà cung cấp, loại dịch vụ, nơi lưu và quyền truy cập hỗ trợ.

**Đầu mối cần phỏng vấn:** product owner, data owner, kiến trúc sư, đội backend/mobile, security, vận hành log/backup, đội mua sắm/quản lý nhà cung cấp, đại diện chuyên môn và bộ phận quyền riêng tư/pháp chế.

## 7. Mô tả từng công đoạn của vòng đời xử lý

Không chỉ ghi “thu thập và lưu trữ”. Một hoạt động thường gồm nhiều **operation** với mục đích hoặc bên nhận khác nhau:

| Công đoạn | Câu hỏi kỹ thuật/nghiệp vụ | Ví dụ |
|---|---|---|
| **Tạo/thu thập** | Ai nhập, nguồn nào, chủ thể nào, trường bắt buộc/tùy chọn? | Người đại diện chọn giờ hẹn trong ứng dụng. |
| **Truyền** | Qua API/TLS/queue nào? Có gửi qua bên trung gian? | App → API gateway → scheduling service. |
| **Xác thực/đối chiếu** | Nguồn nào xác minh quan hệ, quyền và độ chính xác? | Hệ thống tài khoản xác minh người đại diện. |
| **Lưu** | Database, file, cache, app local storage, vùng địa lý? | DB lịch hẹn, cache mobile. |
| **Sử dụng** | Ai xem/sửa dữ liệu, ra quyết định nào? | Nhân viên được phân công xem lịch trong ca. |
| **Liên kết/dẫn xuất** | Kết hợp với bảng khác hoặc tính thêm thuộc tính? | Liên kết mã lịch hẹn với mã hồ sơ. |
| **Chia sẻ** | Người nhận, mục đích, trường được chuyển, quốc gia? | SMS gateway chỉ nhận số điện thoại và lời nhắc tối thiểu. |
| **Ghi log/audit** | Sự kiện nào được tạo, có PII/secret trong log không? | Audit actor ref, action, resource ref, outcome. |
| **Lưu giữ/backup** | Tồn tại bao lâu ở từng hệ thống, có phiên bản phụ? | DB chính, archive, backup và retry queue. |
| **Xóa/giảm nhận dạng** | Tác nhân kích hoạt, phạm vi và bằng chứng? | Dọn cache khi logout, TTL log, xóa bản ghi theo chính sách. |

### 7.1. Luồng dữ liệu phải có nguồn và đích

Mỗi đường chuyển dữ liệu nên được mô tả như một bản ghi riêng:

```text
Source -> Destination
Trigger / operation:
Purpose:
Data fields / sensitivity:
Subject categories:
Legal/permission conditions to verify:
Protocol / transfer method:
Authentication / authorization:
Store or transient:
Retention / deletion:
Recipient organization and location:
Evidence / owner:
```

Bằng cách này, sơ đồ và bảng inventory có thể đối chiếu được. Không chỉ vẽ một hộp “third party”: phải ghi tên dịch vụ hoặc vai trò thực tế của bên nhận khi xác minh được.

### 7.2. Ranh giới cần chú ý

- Giữa thiết bị người dùng và backend.
- Giữa các microservice/tenant/môi trường.
- Giữa kho xử lý nghiệp vụ và kho analytics hoặc quảng cáo.
- Giữa hệ thống nội bộ và nhà cung cấp cloud, messaging, crash reporting.
- Giữa vùng lưu trữ, quốc gia hoặc khu vực pháp lý.
- Giữa dữ liệu online và bản offline, log, backup, export hoặc báo cáo.
- Giữa việc xử lý cho mục đích ban đầu và **mục đích mới**.

Luồng gửi tới nhà cung cấp chỉ là một phần của câu chuyện. Nhà cung cấp có thể giữ dữ liệu trong queue, hệ thống hỗ trợ, log lỗi hoặc backup theo thời hạn khác; mô tả cần nêu phần nào đã kiểm chứng và phần nào đang chờ xác nhận.

## 8. Tình huống xuyên suốt: dịch vụ nhắc lịch khám cho trẻ

**Giả định:** Một ứng dụng đặt lịch do phòng khám vận hành cho phép người đại diện đã xác minh đặt lịch cho trẻ và chọn nhận nhắc hẹn qua SMS. Các tên, mã và dữ liệu dưới đây đều **giả lập**, không đại diện cho một hệ thống đang tồn tại.

Đây là ví dụ để **học cách mô tả** một hoạt động, không khẳng định mọi hình thức nhắc lịch đều phải xử lý theo cùng căn cứ pháp lý hoặc phải thu thập các trường như nhau.

### 8.1. Ranh giới chức năng

**Trong phạm vi:** tạo và quản lý lịch hẹn, xác minh quyền người đại diện, lưu lịch, gửi nhắc SMS khi được phép, audit thao tác đọc/sửa, xử lý hủy và hết hạn dữ liệu.

**Ngoài phạm vi nhưng có liên quan:** toàn bộ hồ sơ khám chữa bệnh/chẩn đoán, thanh toán, quảng cáo và nghiên cứu. Nếu luồng nhắc lịch lấy bất kỳ dữ liệu nào từ các hệ thống đó, **đường nhận dữ liệu** vẫn phải được ghi trong mô tả.

### 8.2. Sơ đồ luồng có điểm kiểm soát

```mermaid
flowchart LR
    A["Người đại diện / Ứng dụng"] -->|"Mã trẻ được ủy quyền, thời gian hẹn"| B["API Gateway"]
    B --> C["Scheduling Service"]
    D["Identity / quyền đại diện"] -->|"Quyết định quyền tối thiểu"| C
    C <-->|"Lịch hẹn / trạng thái"| E[("Scheduling DB")]
    C -->|"Mã lịch, thời điểm, kênh"| F["Notification Queue"]
    F --> G["Notification Worker"]
    G -->|"Số nhận + tin nhắn ít thông tin"| H["Nhà cung cấp SMS"]
    C -->|"Mã sự kiện, kết quả, ref kiểm soát"| I[("Audit Log")]
    E -.->|"Theo chính sách"| J[("Backup")]
    K["TTL / yêu cầu chủ thể / kết thúc mục đích"] -.-> E
    K -.-> F
    K -.-> I
```

Sơ đồ chưa nói dữ liệu nằm ở quốc gia nào, SMS gateway giữ log bao lâu, ai phê duyệt hoặc cách thực hiện yêu cầu xóa. **Những thông tin đó phải có trong bảng luồng và hồ sơ bằng chứng**; sơ đồ riêng không đủ.

### 8.3. Danh mục trường theo mục đích

| Trường | Nơi xuất hiện | Mục đích | Nhận xét minimization |
|---|---|---|---|
| `child_ref` | Scheduling service/DB | Gắn lịch đúng chủ thể và kiểm tra quyền. | Là mã có thể liên kết, không gọi là vô danh. |
| `representative_ref` | Identity/scheduling | Xác minh người thao tác và quyền liên hệ. | Không gửi mã này cho SMS gateway nếu không cần. |
| `appointment_ref` | Scheduling, queue, audit | Tham chiếu giao dịch và xử lý hủy/đổi lịch. | Dùng scope phù hợp, bảo vệ khả năng tra ngược. |
| `appointment_time` | Scheduling, notification | Đặt lịch và nhắc đúng thời điểm. | Chỉ gửi mức chi tiết cần để nhắc. |
| `clinic_location` | Scheduling/notification khi cần | Hướng dẫn địa điểm. | Không bổ sung loại bệnh/chuyên khoa nếu tin nhắn không cần. |
| `contact_phone` | Profile liên hệ/notification worker/SMS gateway | Chuyển SMS tới người nhận được phép. | Chỉ tải lúc gửi; không đưa vào log ứng dụng. |
| `message_status` | Notification status/log đã tối thiểu | Phát hiện lỗi gửi và tránh gửi trùng. | Không cần giữ toàn bộ body tin nhắn trong log lâu dài. |
| `actor_ref`, `action`, `outcome` | Audit store | Điều tra ai đã tạo/sửa/hủy lịch. | Phân quyền audit, TTL theo mục đích. |

Giả sử sản phẩm ban đầu yêu cầu **ngày sinh đầy đủ, địa chỉ nhà và tiền sử bệnh** để *chỉ* tạo nhắc lịch: nhóm thực hiện phải giải thích từng trường có phục vụ chức năng này không. Nếu không, nên bỏ khỏi request hoặc thu thập trong hoạt động chuyên môn riêng có phạm vi được xác định.

### 8.4. Bảng dòng chảy thực thi

| Mã luồng | Nguồn → đích | Dữ liệu | Điều kiện / hành động | Điểm cần xác minh |
|---|---|---|---|---|
| F1 | App → Scheduling API | Mã tham chiếu trẻ, slot hẹn | Tạo lịch sau khi kiểm tra người đại diện. | Payload thật không chứa hồ sơ sức khỏe dư. |
| F2 | Scheduling → Identity/Authorization | Actor, resource, action | Kiểm tra quan hệ và quyền hiện hành. | Dữ liệu quyền không do client tự khai báo. |
| F3 | Scheduling → DB | Mã lịch, mã trẻ, giờ và trạng thái | Lưu để quản lý cuộc hẹn. | Quyền đọc theo người/ca, backup, TTL. |
| F4 | Scheduling → Queue → Worker | Mã lịch, thời gian/kênh cần gửi | Kích hoạt nhắc lịch theo điều kiện. | Retry, dead-letter và thời hạn lưu queue. |
| F5 | Worker → SMS provider | Số điện thoại, nội dung nhắc tối thiểu | Gửi thông báo. | Hợp đồng, nơi xử lý, log của bên nhận, giới hạn nội dung. |
| F6 | API → Audit store | Actor ref, action, resource ref, outcome | Truy vết thao tác quan trọng. | Không ghi nội dung hồ sơ, quyền tra cứu và thời hạn. |
| F7 | DB → Backup | Bản sao dữ liệu được chọn | Khôi phục khi có sự cố. | Vùng backup, hạn lưu, điều kiện phục hồi/xóa. |

Cần bổ sung F8, F9... khi phát hiện một SDK phân tích, crash reporter, dashboard, email gửi nhân viên hay bản xuất CSV cũng đang nhận dữ liệu. **Không được ghi “không chia sẻ” chỉ vì chưa xem cấu hình hệ thống thực tế.**

### 8.5. Ví dụ payload tối thiểu

```http
POST /api/appointments HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "child_ref": "child_demo_17",
  "slot_ref": "slot_demo_2026_12_02_0900",
  "reminder_channel": "sms"
}
```

Server lấy số điện thoại liên hệ từ nguồn đã xác minh, xác định quyền người đại diện và kiểm tra slot hẹn. Nếu nghiệp vụ cần nhập số nhận mới, phải có luồng xác minh và mục đích riêng; không dùng toàn bộ hồ sơ bệnh án làm đầu vào cho tính năng nhắc lịch.

**Lưu ý:** `child_ref` trong request không tự cấp quyền. Hệ thống phải kiểm tra actor có được thao tác cho đúng trẻ và đúng thời điểm. Nội dung `Authorization` và số điện thoại không được tự động sao chép vào log/trace.

### 8.6. Mẫu audit minh họa

```json
{
  "event": "appointment.created",
  "time": "2026-11-30T09:00:00Z",
  "actor_ref": "representative_demo_2",
  "resource_type": "appointment",
  "resource_ref": "appointment_demo_19",
  "action": "create",
  "outcome": "success",
  "policy_version": "v1",
  "request_ref": "req_demo_8"
}
```

Audit không ghi tên hoặc bệnh trạng của trẻ và không tự sao chép body của API. Tuy nhiên, tham chiếu vẫn có thể là dữ liệu cá nhân; phải bảo vệ riêng kho audit và không tuyên bố đã ẩn danh chỉ vì dùng mã.

## 9. Mô tả cơ sở xử lý, quyền lựa chọn và tính minh bạch

Một bản mô tả cần ghi **cơ sở hoặc điều kiện xử lý được xác định theo luật áp dụng**, kèm người xác minh và bằng chứng liên quan, chứ không chỉ nêu “người dùng đã đồng ý”.

| Hạng mục | Nội dung cần trình bày | Lưu ý |
|---|---|---|
| **Điều kiện xử lý** | Mỗi mục đích dựa trên căn cứ nào theo quy định áp dụng? | Không lấy một căn cứ duy nhất cho mọi hoạt động phụ. |
| **Thông báo minh bạch** | Chủ thể được biết loại dữ liệu, mục đích, người nhận, lưu giữ và quyền ra sao? | Nội dung thông báo phải khớp luồng hệ thống đã xác minh. |
| **Đồng ý (khi áp dụng)** | Ai đồng ý, cho mục đích nào, khi nào, cách chứng minh/rút lại? | Điều kiện đồng ý của trẻ/người đại diện phải xem xét theo luật và hoàn cảnh. |
| **Cơ chế từ chối/tùy chọn** | Tắt SMS có dừng luồng gửi không? Có thay đổi chức năng cốt lõi không? | Quyền lựa chọn phải có hiệu lực kỹ thuật, không chỉ là UI. |
| **Quyền của chủ thể** | Truy cập, chỉnh sửa, xóa, hạn chế hoặc các quyền khác theo luật áp dụng? | Có đầu mối, cách xác minh, phạm vi hệ thống và ngoại lệ hợp lệ. |
| **Ngoại lệ/nghĩa vụ giữ dữ liệu** | Có hoạt động phải giữ vì nghĩa vụ chuyên môn hoặc pháp lý? | Ghi rõ loại dữ liệu, căn cứ, thời hạn; không hứa xóa vô điều kiện. |

Trong ví dụ nhắc lịch, hồ sơ mô tả phải tách rõ việc quản lý lịch hẹn với việc gửi nhắc qua SMS, và tách tiếp nếu dữ liệu được dùng cho analytics hay marketing. Không được tự suy ra rằng việc tạo lịch hẹn đã cho phép dùng số liên hệ để quảng cáo.

**Mô tả không thay tư vấn pháp lý.** Trường hợp quy định địa phương yêu cầu hồ sơ đánh giá tác động, nộp báo cáo hoặc xử lý đặc biệt đối với dữ liệu trẻ em/nhạy cảm/chuyển ra nước ngoài, cần đánh giá yêu cầu cụ thể bằng nguồn pháp lý hiện hành do tổ chức áp dụng.

## 10. Nơi lưu, chuyển giao và quyền truy cập

### 10.1. Bản đồ nơi lưu

| Kho/điểm xử lý | Dữ liệu dự kiến | Đơn vị vận hành | Vị trí/địa bàn | Quyền truy cập và sao lưu |
|---|---|---|---|---|
| App trên thiết bị | Cache lịch hẹn tối thiểu. | Người dùng + nhà phát triển app. | Thiết bị; có thể backup tùy cấu hình. | Phân tách tài khoản, khóa phiên, xóa khi logout. |
| Scheduling DB | Lịch, mã trẻ, trạng thái. | Đơn vị cung cấp dịch vụ. | Ghi vùng lưu thực tế. | Vai trò nghiệp vụ, DB admin, bản sao dự phòng. |
| Notification queue | Dữ liệu cần gửi, trạng thái retry. | Đơn vị/nhà cung cấp hạ tầng. | Xác minh vùng queue và DLQ. | TTL, retry policy, giới hạn người đọc. |
| SMS provider | Số nhận, nội dung SMS, trạng thái. | Nhà cung cấp được lựa chọn. | Xác minh nơi xử lý và các nhà thầu phụ. | Điều khoản sử dụng, log, xóa/hợp đồng. |
| Audit/monitoring | Metadata truy cập, request refs. | Nhóm bảo mật/vận hành. | Ghi vùng lưu và bên cung cấp. | Quyền điều tra riêng, chống chỉnh sửa phù hợp. |
| Backup/archive | Bản sao có thể chứa dữ liệu gốc. | Nhóm vận hành/nhà cung cấp. | Xác minh vị trí backup/restore. | Hạn giữ, mã hóa, khả năng xóa và phục hồi. |

Nếu không biết nơi lưu hoặc vùng xử lý, ghi **“Chưa xác minh” cùng chủ sở hữu và hạn xác minh**. Tránh tự điền tên quốc gia hay khẳng định “dữ liệu chỉ nằm trong nước” khi chưa kiểm tra cơ sở hạ tầng, CDN, APM, subprocessor và backup.

### 10.2. Cấp quyền cho ai?

Nên mô tả **nhóm người/ứng dụng được truy cập**, điều kiện cấp quyền và phạm vi trường:

- Người đại diện hợp lệ: chỉ lịch của trẻ thuộc quan hệ đã xác minh; phân biệt xem, sửa, hủy và xem dữ liệu nhạy cảm.
- Nhân viên được phân công: chỉ lịch phục vụ ca hoặc đơn vị; không mặc nhiên xem tất cả dữ liệu y tế.
- Quản trị vận hành: chỉ metadata và thao tác cần bảo trì; truy cập hồ sơ gốc khi thực sự có thẩm quyền và được kiểm soát.
- Service worker: chỉ nhận dữ liệu tối thiểu để gửi thông báo, không cần query toàn bộ hồ sơ.
- Nhân viên nhà cung cấp: chỉ quyền hỗ trợ được phê duyệt và có bằng chứng, nếu có.

**Quyền truy cập phải phản ánh thực tế**: kiểm tra role và policy, tài khoản kỹ thuật, quyền export, truy vấn trực tiếp DB, bảng analytics và quyền hỗ trợ của nhà cung cấp. Không chỉ chép quyền được kỳ vọng trong tài liệu thiết kế.

## 11. Lưu giữ và xóa dữ liệu phải có quy tắc cụ thể

Một ghi chú “lưu theo chính sách công ty” chưa đủ để DPIA/PIA xác minh giới hạn lưu giữ.

Với mỗi kho dữ liệu, cần chỉ ra:

1. **Thời điểm bắt đầu:** lúc thu thập, tạo sự kiện, kết thúc giao dịch hay thời điểm khác?
2. **Điều kiện hết cần thiết:** khi hủy lịch, qua giờ hẹn, kết thúc quan hệ hay hết hạn pháp lý?
3. **Mốc/điều kiện xóa:** TTL, tác vụ cleanup, trạng thái yêu cầu được phê duyệt; thời hạn có thể khác nhau theo loại hồ sơ.
4. **Đơn vị thực thi:** dịch vụ hoặc nhóm nào chạy xóa?
5. **Bản sao:** cache thiết bị, log, index, queue, dead-letter queue, data warehouse, backup, bản xuất, nhà cung cấp.
6. **Ngoại lệ:** lưu giữ bắt buộc, tranh chấp, điều tra có căn cứ; cần cơ chế giới hạn quyền và thời gian.
7. **Bằng chứng:** cấu hình TTL, test xóa, log job, kết quả xác minh ở các hệ thống.

### 11.1. Ví dụ retention matrix theo điều kiện

| Tập dữ liệu | Điểm kết thúc mục đích | Quy tắc để hoàn thiện | Khoảng trống cần xác minh |
|---|---|---|---|
| Lịch hẹn đang hoạt động | Lịch được hoàn tất/hủy. | Xác định mốc lưu hậu kiểm theo căn cứ áp dụng. | Lịch sử chăm sóc có nghĩa vụ lưu riêng không? |
| Queue gửi nhắc | Đã gửi/hủy hoặc quá hạn gửi. | Xóa payload sau khi xử lý và giới hạn retry/DLQ. | Có log nội dung ở SMS provider? |
| Cache trên mobile | Đăng xuất, đổi tài khoản, TTL cache hoặc thu hồi quyền. | Dọn theo tài khoản và ngăn đọc cache cũ. | Backup/restore có khôi phục dữ liệu không? |
| Audit thao tác nhạy cảm | Hoàn thành mục đích chứng minh/điều tra hợp lệ. | Chọn thời hạn theo nghĩa vụ và rủi ro, bảo vệ tra cứu. | Thời hạn khác giữa audit và app log? |
| Backup | Kết thúc chu kỳ backup được phê duyệt. | Hết hạn bản sao, kiểm soát restore và hạn xử lý yêu cầu xóa. | Có hỗ trợ xóa chọn lọc hay không? |

**Không đặt con số ngày lưu giữ tùy ý** chỉ để hoàn thiện biểu mẫu. Nếu chưa được phê duyệt, ghi trạng thái chờ quyết định, cơ sở lựa chọn và người có trách nhiệm xác nhận. Cũng không khẳng định xóa một bản ghi trong DB đồng nghĩa dữ liệu đã biến mất ngay khỏi toàn bộ backup.

## 12. Thực tế, dự kiến và giả định phải được phân biệt

Một tài liệu phục vụ quyết định cần cho người đọc thấy **độ tin cậy của thông tin**.

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| **Đã xác minh** | Có bằng chứng từ triển khai, cấu hình, hợp đồng hoặc kiểm thử. | Cấu hình gateway không log request body. |
| **Thiết kế dự kiến** | Chưa triển khai nhưng có quyết định hoặc yêu cầu thiết kế. | SDK thông báo mới dự kiến chỉ nhận số và thời gian. |
| **Giả định** | Tạm dùng để phân tích, cần chứng minh. | Nhà cung cấp không lưu nội dung SMS sau khi gửi. |
| **Chưa rõ** | Thiếu thông tin quan trọng. | Vùng lưu trữ của queue dự phòng. |
| **Không áp dụng** | Có lý do rõ vì sao yếu tố không thuộc hoạt động. | Không dùng thông tin vị trí nếu nghiệp vụ thật sự không xử lý. |

Một mục có thể dùng định dạng:

```text
Claim: Nhà cung cấp SMS không lưu nội dung tin nhắn quá thời hạn xử lý.
Status: CHƯA XÁC MINH
Evidence: chưa có hợp đồng / tài liệu retention được kiểm tra.
Owner: Vendor Management + Privacy
Action: xác nhận dữ liệu log, vùng xử lý, subprocessor và retention.
Decision impact: không thể kết luận phạm vi lưu/chia sẻ đã đủ rõ.
```

**Không đổi “chưa xác minh” thành “không có”**. Những khoảng trống về loại dữ liệu nhạy cảm, bên nhận hoặc xóa dữ liệu có thể làm đánh giá rủi ro không đáng tin cậy, dù các phần còn lại trình bày đẹp.

## 13. Mẫu hồ sơ mô tả hoạt động xử lý có cấu trúc

Dưới đây là mẫu YAML **để học và tùy biến**, không phải định dạng bắt buộc của một cơ quan quản lý. Các giá trị được viết minh họa và có trường phải xác minh trước khi dùng.

```yaml
processing_activity:
  id: "PIA-DEMO-APPOINTMENT-001"
  title: "Nhac lich hen bang SMS"
  version: "draft-1"
  status: "DESIGN_REVIEW"
  owner: "Product Owner"
  reviewed_by: ["Data Owner", "Security", "Privacy"]
  business_context: "Ung dung dat lich, nguoi dai dien quan ly lich cho tre"
  purposes:
    - id: "P1"
      description: "Tao va quan ly lich hen"
      fields: ["child_ref", "slot_ref", "appointment_ref"]
    - id: "P2"
      description: "Gui nhac hen theo kenh duoc phep"
      fields: ["contact_phone", "appointment_time"]
  subjects: ["child", "verified_representative", "staff"]
  sensitive_data:
    present: "requires_verification"
    notes: "Xem xet thong tin y te suy ra tu lich hen"
  sources:
    - "mobile_client"
    - "identity_relation_service"
  systems:
    - "api_gateway"
    - "scheduling_service"
    - "scheduling_database"
    - "notification_queue"
    - "sms_provider"
    - "audit_store"
    - "backup"
  recipients:
    - id: "sms_provider"
      fields: ["contact_phone", "minimal_reminder_text"]
      role: "to_be_verified"
      processing_location: "to_be_verified"
      retention: "to_be_verified"
  storage:
    - store: "scheduling_database"
      fields: ["child_ref", "appointment_ref", "appointment_time"]
      retention_rule: "pending_approval"
      deletion_owner: "service_owner"
    - store: "notification_queue"
      fields: ["appointment_ref", "send_state"]
      retention_rule: "delete_after_delivery_or_expiry"
      deletion_owner: "messaging_owner"
  access:
    model: "relation_and_purpose_based"
    summary: "Nguoi dai dien hop le va nhan vien duoc phan cong"
  legal_and_notice:
    applicable_requirements: "to_be_assessed"
    transparency_reference: "draft_privacy_notice"
    rights_handling: "to_be_verified"
  evidence:
    - "API contract draft"
    - "Dataflow diagram draft"
  open_questions:
    - "SMS vendor data retention and location"
    - "Backup retention and restore deletion"
  change_triggers:
    - "new_recipient"
    - "new_purpose"
    - "new_sensitive_field"
    - "new_processing_location"
```

YAML trên giúp thống nhất thông tin giữa product, engineering và privacy. Nó **không tự động chứng minh tuân thủ**: các giá trị `to_be_verified`, `pending_approval` và `requires_verification` là khoảng trống thật phải được giải quyết hoặc quản lý trước quyết định phù hợp.

### 13.1. Dạng bảng ngắn cho các hệ thống không hỗ trợ YAML

| Mã | Purpose | Data category | Source | Operation | Destination | Retention | Owner | Evidence |
|---|---|---|---|---|---|---|---|---|
| P1-F1 | Tạo lịch | Mã trẻ + giờ hẹn | App + identity | Nhận/xác minh/lưu | Scheduling DB | Chờ phê duyệt | Scheduling owner | API schema |
| P2-F1 | Gửi nhắc | Số nhận + thời gian | Contact service | Gửi | SMS gateway | Chờ xác minh | Notification owner | Hợp đồng/flow |
| P3-F1 | Audit | Actor/resource ref | API | Ghi event | Audit store | Chờ phê duyệt | Security owner | Event schema |

Đây là phiên bản rút gọn của ví dụ; tài liệu triển khai thực tế phải bổ sung ranh giới quốc gia, quyền truy cập, trạng thái xác minh và các trường đã nêu ở phần trên.

## 14. Thu thập bằng chứng bằng phỏng vấn, contract và kiểm thử

Một hoạt động xử lý thường không thể mô tả chính xác chỉ bằng một buổi họp với nhóm sản phẩm. Nên phối hợp nhiều loại bằng chứng:

| Nguồn | Giúp xác minh điều gì? | Hạn chế |
|---|---|---|
| Product requirement và flow UI | Tính năng, mục đích và thao tác của người dùng. | Có thể khác hành vi thực tế. |
| API contract / schema / SDK config | Những trường dự kiến được gửi/nhận. | Runtime có thể thêm metadata hoặc log tự động. |
| Sơ đồ kiến trúc và dataflow | Đường dữ liệu giữa các hệ thống. | Dễ bỏ sót queue, cache, backup, tác vụ nền. |
| Log và cấu hình telemetry đã được phép kiểm tra | Event, nguồn gửi, nhãn, nơi nhận. | Bằng chứng kiểm tra không được làm lộ PII/secret. |
| Data catalog và cấu hình database | Tập dữ liệu, bảng, trường và nơi lưu. | Không đủ mô tả mục đích từng truy cập. |
| IAM/policy và kiểm thử phân quyền | Ai được truy cập dữ liệu ở mức nào. | Quyền trên giấy có thể khác quyền thực tế. |
| Hợp đồng và tài liệu nhà cung cấp | Phạm vi, vai trò, vùng xử lý, subprocessor, retention. | Cần xác minh phần triển khai/configuration cụ thể. |
| Test xóa/backup/restore | Dữ liệu còn lại ở đâu sau lifecycle event. | Một lần thử không chứng minh mọi trường hợp. |
| Phỏng vấn nghiệp vụ, bảo mật và quyền riêng tư | Mục đích, căn cứ, trách nhiệm và ngoại lệ. | Cần đối chiếu với bằng chứng kỹ thuật. |

**Không cần sao chép dữ liệu cá nhân thật vào hồ sơ DPIA/PIA** để chứng minh schema. Dùng tên trường, dữ liệu giả lập và mô tả loại dữ liệu; lưu bằng chứng cấu hình, kết quả kiểm thử đã che giá trị. Hồ sơ đánh giá cũng cần phân quyền vì có thể chứa sơ đồ hệ thống, danh sách nhà cung cấp và thông tin nhạy cảm về kiểm soát.

### 14.1. Bộ câu hỏi phỏng vấn nhanh

- Ai đề xuất hoạt động và người nào có quyền quyết định?
- Từng bước trên giao diện làm điều gì và phát sinh request nào?
- Có bước tự động chạy nền khi người dùng không mở ứng dụng không?
- Hệ thống sử dụng loại định danh nào để liên kết người dùng?
- Dữ liệu đến từ chính chủ thể, đại diện, đối tác hay suy luận?
- Có gửi dữ liệu sang analytics, logs, alerts, crash reporting, quảng cáo hoặc support không?
- Nhà cung cấp có được dùng dữ liệu cho mục đích độc lập không?
- Ai được xem dữ liệu gốc, ai được xuất hàng loạt, ai sửa quyền?
- Dữ liệu có thể được tải xuống thiết bị, đưa vào email, báo cáo hoặc backup không?
- Ai chịu trách nhiệm dọn dữ liệu theo TTL và xử lý yêu cầu chủ thể?
- Có trường hợp trẻ em, dữ liệu nhạy cảm, quy mô lớn, tự động ra quyết định hoặc chuyển qua biên giới không?
- Lần thay đổi gần nhất có bổ sung trường, bên nhận, vùng xử lý hoặc mục đích mới không?

## 15. Giới hạn thu thập và các hoạt động phát sinh ngầm

Một số dòng dữ liệu không có trong mô tả nghiệp vụ ban đầu nhưng vẫn được thu thập:

- Trình duyệt hoặc SDK gắn cookie, device ID, advertising ID, push token.
- API gateway log URL đầy đủ, query string hoặc header `Authorization`.
- Tracing và APM tự capture parameter, span attribute hoặc lỗi chứa dữ liệu.
- Crash reporting tạo screenshot hoặc context chứa thông tin người dùng.
- Dịch vụ gửi SMS/email lưu nội dung thông báo trong bảng trạng thái hoặc ticket lỗi.
- Database tạo WAL/journal, index, snapshot và bản sao phục vụ khôi phục.
- Dữ liệu được xuất sang CSV, BI, data lake, dashboard hoặc thư mục chia sẻ.
- Mobile app giữ bản cache offline kể cả sau khi tài khoản đã bị thu hồi quyền.

**Phương pháp xác minh:** Khi mô tả luồng “nhận rồi xóa”, hãy kiểm tra dữ liệu có đi qua nơi nào khác trong quá trình thực thi. Một payload đã được rút gọn ở service chính chưa chứng minh dữ liệu thô không từng bị ghi ở gateway hoặc thư viện trước đó.

## 16. Mối liên hệ với đánh giá tính cần thiết và rủi ro

Khi mô tả đầy đủ, nhóm có thể chuyển sang đặt các câu hỏi đánh giá. Không nên chấm điểm rủi ro chỉ vì đã hoàn tất danh mục trường.

| Kết quả mô tả | Câu hỏi ở bước DPIA/PIA tiếp theo |
|---|---|
| Thu thập ngày sinh chính xác để gửi nhắc lịch. | Có cần chính xác đến ngày hay có thể không thu thập ở hoạt động này? |
| SMS provider nhận nội dung liên quan tên chuyên khoa. | Có thể gửi thông báo ít tiết lộ hơn, và ai có thể đọc nội dung? |
| Hồ sơ lưu trên thiết bị và cloud backup. | Thiết kế bảo vệ và xóa có xử lý cả bản offline/backup không? |
| Nhân viên hỗ trợ có quyền query toàn bộ lịch của trẻ. | Quyền có quá rộng so với nhiệm vụ và có biện pháp thu hẹp không? |
| Audit giữ actor ref/child ref dài hạn. | Có nguy cơ theo dõi hành vi, truy cập trái phép hoặc tái nhận dạng không? |
| Bên nhận và nơi lưu quốc tế chưa xác minh. | Có thể đánh giá điều kiện chuyển giao, chia sẻ và rủi ro còn lại chưa? |
| Hệ thống kết hợp lịch hẹn với analytics. | Mục đích mới có căn cứ, thông báo và nguyên tắc minimization phù hợp không? |

Ở đây, **mô tả** cung cấp sự kiện và bằng chứng; **đánh giá** xác định liệu xử lý có cần thiết/tương xứng, hậu quả nào có thể xảy ra và biện pháp nào phù hợp. Các đề xuất giảm dữ liệu mới phải được chuyển thành **quyết định thiết kế có owner**, cập nhật lại bản đồ dữ liệu và thử nghiệm sau triển khai.

## 17. Quản lý phiên bản và thay đổi

Mô tả hoạt động xử lý là tài liệu sống. Ngay cả khi DPIA/PIA ban đầu đã được phê duyệt, hệ thống có thể thay đổi.

### 17.1. Thông tin phải quản lý phiên bản

```text
Activity ID:
Version / status:
Date of snapshot:
Owner and reviewers:
System and API versions:
Purpose and data categories:
External recipients / regions:
Retention and deletion rules:
Evidence references:
Open assumptions:
Decision / next review trigger:
```

Tránh ghi mô tả “vĩnh viễn đúng” nếu chỉ khảo sát một môi trường staging. Nêu môi trường và mốc thời gian được kiểm tra.

### 17.2. Những thay đổi nên kích hoạt rà soát

- Thêm mục đích như marketing, huấn luyện mô hình, scoring hoặc phân tích hành vi.
- Thêm trường nhạy cảm, thu thập từ nguồn mới hoặc mở rộng nhóm chủ thể.
- Thêm SDK/nhà cung cấp/subprocessor hoặc chuyển vùng xử lý/lưu trữ.
- Chuyển từ thống kê tổng hợp sang dữ liệu hành vi cấp cá nhân.
- Mở quyền tra cứu, export, self-service hoặc phân quyền mới.
- Tăng thời hạn lưu hoặc bắt đầu ghi log/tracing chi tiết.
- Thay đổi cách thực hiện quyền chủ thể, cơ chế xóa/backup/restore.
- Bổ sung xử lý tự động có ảnh hưởng đáng kể hoặc thay đổi khả năng liên kết dữ liệu.
- Phát hiện dữ liệu đang được chuyển/ghi ngoài sơ đồ đã phê duyệt.

Rà soát thường bắt đầu từ **điểm thay đổi**, sau đó lan tới các thành phần liên quan để xác định có cần cập nhật đánh giá hoặc thực hiện thủ tục bổ sung theo luật/chính sách hay không.

## 18. Các sai sót phổ biến khi lập mô tả

| Sai sót | Hậu quả | Cách khắc phục |
|---|---|---|
| “Thu thập thông tin để cải thiện dịch vụ.” | Không xác định được trường cần thiết. | Viết mục đích theo thao tác và ánh xạ từng nhóm trường. |
| Chỉ mô tả biểu mẫu người dùng nhìn thấy. | Bỏ sót SDK, log, IP, ID, backup và dữ liệu suy ra. | Kiểm tra cả luồng kỹ thuật và nguồn tự động. |
| Chỉ vẽ DB chính, không vẽ queue/cache/export. | Không xác định đủ nơi xử lý và xóa. | Dataflow theo toàn bộ vòng đời và bản sao. |
| Gọi ID giả danh là dữ liệu ẩn danh. | Đánh giá thiếu nguy cơ liên kết/tra ngược. | Ghi khả năng liên kết và đường ánh xạ thực tế. |
| Đánh đồng người có quyền đăng nhập với người được xử lý dữ liệu. | Bỏ qua cấp quyền theo đối tượng, trường và mục đích. | Mô tả IAM và quyền ở từng operation. |
| Ghi “đối tác tuân thủ” nhưng không biết họ nhận gì. | Không thể đánh giá chia sẻ và retention. | Xác nhận payload, vai trò, vùng xử lý, hợp đồng, subprocessor. |
| Ghi TTL chung cho toàn hệ thống. | Không tính log, DLQ, archive, backup và xuất dữ liệu. | Retention matrix theo store và trigger. |
| Mọi ô trống bị điền “không áp dụng”. | Che giấu khoảng trống thông tin. | Ghi trạng thái chưa xác minh, owner và hành động tiếp theo. |
| Trộn kết luận rủi ro vào mô tả. | Người đánh giá khó kiểm chứng dữ kiện. | Tách các phần facts, assumptions, assessment và decision. |
| Chép lại tài liệu cũ khi sản phẩm đổi. | Kết quả DPIA/PIA không còn phản ánh hệ thống. | Version hóa và thiết lập trigger rà soát. |
| Đưa hồ sơ người dùng thật vào tài liệu đánh giá. | Tạo thêm bản sao dữ liệu nhạy cảm. | Dùng field names, dữ liệu mẫu và bằng chứng đã che thông tin. |

## 19. Checklist hoàn thành phần mô tả trước khi đánh giá rủi ro

- [ ] Hoạt động có tên, phạm vi, mục đích, điểm bắt đầu/kết thúc, owner và version.
- [ ] Nhóm chủ thể và bối cảnh dễ bị tổn thương (nếu có) đã xác định.
- [ ] Danh sách loại dữ liệu bao gồm trực tiếp, gián tiếp, nhạy cảm, dữ liệu suy ra và audit/telemetry.
- [ ] Mỗi trường hoặc nhóm trường được gắn với mục đích, nguồn, thao tác và bên nhận.
- [ ] Đã phân biệt vai trò, trách nhiệm và đầu mối xử lý của các tổ chức liên quan.
- [ ] Có sơ đồ luồng dữ liệu bao trùm client, API, DB, các dịch vụ, queue, log, backup và vendor.
- [ ] Mỗi đường truyền quan trọng có data fields, mục đích, quyền và hệ thống đích.
- [ ] Địa điểm xử lý/lưu trữ và những đường chuyển giao có phạm vi quốc tế đã được mô tả hoặc đánh dấu chờ xác minh.
- [ ] Đã mô tả người/nhóm/service được truy cập, export, sửa và xóa dữ liệu.
- [ ] Thời hạn lưu và điều kiện xóa được ghi theo từng kho, bao gồm bản sao dẫn xuất khi có.
- [ ] Điều kiện pháp lý, minh bạch, quyền lựa chọn và xử lý quyền chủ thể có chủ sở hữu xác minh.
- [ ] Các trường hợp ngoại lệ, dữ liệu trẻ em/nhạy cảm, theo dõi hoặc quyết định tự động được mô tả nếu có.
- [ ] Bằng chứng từ contract, cấu hình, hợp đồng và kiểm thử được ghi theo phiên bản/hệ thống.
- [ ] Giả định và khoảng trống thông tin chưa được coi là sự thật đã xác minh.
- [ ] Có danh sách thay đổi kích hoạt rà soát và người phê duyệt tài liệu.
- [ ] Hồ sơ DPIA/PIA không chứa dữ liệu cá nhân thật khi chỉ cần ví dụ giả lập.

## 20. Câu hỏi vận dụng

**Tình huống 1 — Analytics nằm ngoài sơ đồ.** Nhóm sản phẩm viết rằng ứng dụng chỉ lưu lịch hẹn trong DB nội bộ. Kỹ sư phát hiện SDK analytics gửi `appointment_ref`, device ID và sự kiện mở màn hình tới một bên ngoài.

*Hướng trả lời:* Bổ sung SDK, các trường, nguồn, bên nhận, vùng xử lý, mục đích, khả năng liên kết, retention và điều kiện xử lý vào mô tả. Không chỉ thêm một câu “có analytics”: cần xác minh luồng kỹ thuật và hợp đồng, rồi đánh giá lại tính cần thiết và rủi ro.

**Tình huống 2 — Chưa biết retention của nhà cung cấp.** Công cụ SMS gửi thông báo thành công nhưng nhà cung cấp không công bố trong tài liệu đang có họ giữ payload bao lâu.

*Hướng trả lời:* Ghi “chưa xác minh”, chỉ rõ owner liên hệ nhà cung cấp, bằng chứng cần thu thập và quyết định bị ảnh hưởng. Không điền “xóa ngay” nếu chưa có bằng chứng; phải rà soát kết quả trước khi hoàn tất đánh giá liên quan.

**Tình huống 3 — Có vẻ đã xóa.** Khi người dùng hủy lịch, database xóa bản ghi ngay. Tuy nhiên queue và backup còn payload cũ.

*Hướng trả lời:* Thêm queue, retry, DLQ, backup và cơ chế restore vào bản đồ; mô tả TTL, điều kiện xóa và phạm vi xử lý yêu cầu chủ thể cho từng kho. Xóa DB chính không đủ để kết luận dữ liệu đã hết tồn tại.

**Tình huống 4 — Mục đích mới.** Sau khi hệ thống ổn định, doanh nghiệp muốn dùng lịch hẹn để dự đoán khả năng khách hủy trong tương lai.

*Hướng trả lời:* Đây có thể là hoạt động xử lý mới hoặc thay đổi đáng kể. Cần mô tả mục đích dự đoán, trường dữ liệu và dữ liệu suy ra, quyết định tự động (nếu có), quyền truy cập, thời hạn, căn cứ/thông báo phù hợp và đánh giá tác động bổ sung theo quy định/chính sách.

**Tình huống 5 — Trẻ em và người đại diện.** Một tài khoản phụ huynh có thể xem toàn bộ lịch của trẻ ngay cả khi quan hệ đại diện đã hết hiệu lực.

*Hướng trả lời:* Mô tả chi tiết nguồn kiểm tra quan hệ, điều kiện cấp quyền, thời điểm thu hồi, cache/offline, các đường truy cập còn tồn tại và điều kiện tiết lộ. Kết quả mô tả là đầu vào để kiểm tra rủi ro và thiết kế lại quyền truy cập.

## 21. Ghi nhớ cốt lõi

**Một mô tả hoạt động xử lý tốt cho phép người không trực tiếp xây hệ thống hiểu và kiểm chứng: ai xử lý dữ liệu của ai, dữ liệu nào, vì mục đích gì, qua hệ thống và bên nhận nào, ở đâu, trong bao lâu, theo quyền gì và được xóa ra sao.** Mô tả phải bao gồm những đường dữ liệu thường bị bỏ sót như log, cache, event, backup, SDK và nhà cung cấp bên ngoài.

Mô tả đầy đủ chưa đồng nghĩa hoạt động đã an toàn; nhưng nếu mô tả không đầy đủ, các bước đánh giá tính cần thiết, rủi ro và biện pháp giảm thiểu sẽ thiếu căn cứ. Cần giữ tài liệu **trung thực về điều đã xác minh và điều còn chưa biết**, đồng thời cập nhật khi mục đích, công nghệ hoặc người nhận thay đổi.

### Tài liệu định hướng đọc thêm

- **GDPR, Điều 35(7)(a):** trong trường hợp chịu phạm vi áp dụng, nội dung DPIA bao gồm mô tả có hệ thống hoạt động xử lý dự kiến và mục đích xử lý. Các khoản khác liên quan đánh giá tính cần thiết, rủi ro và biện pháp dự kiến.
- **ISO/IEC 29134 — Guidelines for privacy impact assessment:** hướng dẫn phương pháp lập và thực hiện PIA.
- **NIST Privacy Framework:** cách nhận diện luồng xử lý dữ liệu, vai trò, rủi ro và kết quả quản trị quyền riêng tư.
- **Hướng dẫn của cơ quan bảo vệ dữ liệu có thẩm quyền tại nơi triển khai:** đối chiếu ngưỡng, mẫu hồ sơ, nghĩa vụ lập/nộp/duy trì đánh giá và các trường hợp xử lý đặc biệt.

Các nguồn trên hỗ trợ phương pháp. Với một dự án cụ thể, phải xác định **quy định pháp luật đang có hiệu lực, phạm vi áp dụng, nghĩa vụ hồ sơ và quy trình phê duyệt của tổ chức** trước khi kết luận việc mô tả và đánh giá đã đáp ứng yêu cầu.
