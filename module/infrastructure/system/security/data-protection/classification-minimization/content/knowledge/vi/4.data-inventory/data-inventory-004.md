# Data steward

## 1. Data steward là ai trong inventory dữ liệu?

**Data steward (người quản trị nghiệp vụ dữ liệu)** là vai trò giúp dữ liệu được **hiểu đúng, mô tả đúng, phân loại nhất quán, sử dụng đúng mục đích và quản lý theo chính sách**. Data steward kết nối người tạo dữ liệu, nhóm nghiệp vụ, chủ sở hữu dữ liệu, kỹ sư hệ thống và các bộ phận an toàn thông tin/quyền riêng tư. Đối tượng mà steward quản lý không chỉ là một bảng database, mà còn là ý nghĩa, nguồn gốc, cách sử dụng và vòng đời của dữ liệu đó.

Trong chương **Inventory dữ liệu** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, data steward đặc biệt quan trọng vì muốn áp dụng chính sách phân loại và tối thiểu hóa thì tổ chức phải biết: **đang có dữ liệu gì, nằm ở đâu, ai chịu trách nhiệm, vì sao thu thập, được chia sẻ cho ai, lưu bao lâu và xóa thế nào**. Công việc kiểm kê là nền để triển khai gắn nhãn nhạy cảm, hạn chế thu thập, masking, retention, xóa dữ liệu, bảo vệ log, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời.

Data steward thường **điều phối và duy trì chất lượng quản trị**, chứ không mặc nhiên sở hữu dữ liệu hoặc có quyền quyết định mọi hoạt động xử lý. Quyền phê duyệt chính thức phải được quy định trong chính sách và phân quyền của tổ chức.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt trách nhiệm của **data steward**, **data owner**, **data custodian** và các vai trò liên quan.
2. Xác định bộ metadata tối thiểu để duy trì **data inventory** hữu dụng cho quản trị bảo mật.
3. Thiết kế quy trình data steward tiếp nhận, xác minh, phân loại, cập nhật và rà soát tài sản dữ liệu.
4. Kết nối inventory với **mục đích sử dụng, phạm vi chia sẻ, thời hạn lưu giữ và quy trình xóa**.
5. Phát hiện chỗ thiếu chủ sở hữu, luồng dữ liệu không rõ ràng, bản sao không quản lý hoặc dữ liệu thử nghiệm chứa thông tin thật.
6. Đo chất lượng inventory bằng những chỉ số có thể kiểm chứng và xử lý ngoại lệ theo đúng thẩm quyền.

## 2. Data stewardship là chức năng quản trị, không chỉ là một chức danh

Một doanh nghiệp có thể có data steward chuyên trách, steward kiêm nhiệm trong nhóm nghiệp vụ hoặc một mạng lưới steward theo từng miền dữ liệu. Cách bố trí khác nhau, nhưng các **trách nhiệm cần tồn tại**:

- **Diễn giải dữ liệu:** tên trường có nghĩa gì, đơn vị tính, cách sinh giá trị, quy tắc nghiệp vụ và ai được sử dụng?
- **Duy trì metadata:** tài sản, chủ sở hữu, nguồn, hệ thống lưu, nhãn phân loại, mục đích, người nhận, luồng và lịch giữ dữ liệu.
- **Kiểm tra sự phù hợp:** trường hoặc bản sao có còn cần cho mục đích đã duyệt không; việc chia sẻ có đúng phạm vi không?
- **Phối hợp bảo vệ:** xác định vị trí cần masking, nơi không nên log dữ liệu gốc, cách dùng dữ liệu giả trong test và cách dữ liệu được xóa.
- **Quản lý vấn đề:** ghi nhận tài sản chưa rõ chủ, trường nhạy cảm chưa gắn nhãn, chất lượng kém, bản sao ngoài kiểm soát; theo dõi tới khi có người chịu trách nhiệm xử lý.
- **Cung cấp bằng chứng:** giúp chứng minh inventory được cập nhật, quyết định đã được phê duyệt và kiểm soát có thể kiểm tra lại.

Điểm cốt lõi là **steward làm cho chính sách có dữ liệu để thực thi**. Ví dụ chính sách yêu cầu “không ghi dữ liệu liên hệ khách hàng vào log”; steward phải biết trường nào là dữ liệu liên hệ, nằm trong các payload nào, đi qua dịch vụ nào và nhóm nào phụ trách chỉnh sửa.

## 3. Phân biệt các vai trò liên quan

Tên gọi có thể thay đổi theo tổ chức, nhưng bảng dưới giúp phân định trách nhiệm để tránh việc không ai quyết định hoặc nhiều người cùng nghĩ người khác sẽ xử lý.

| Vai trò | Trách nhiệm chính | Quyết định hoặc đầu ra điển hình |
| --- | --- | --- |
| **Data owner (chủ sở hữu dữ liệu)** | Chịu trách nhiệm quản trị và mức rủi ro của tập dữ liệu trong phạm vi được giao | Phê duyệt phân loại, mục đích, quyền chia sẻ và ngoại lệ theo thẩm quyền |
| **Data steward** | Diễn giải quy tắc nghiệp vụ, duy trì inventory và chất lượng metadata, điều phối thực thi chính sách | Đề xuất nhãn, kiểm tra căn cứ sử dụng, ghi nhận và theo dõi vấn đề |
| **Data custodian (bên vận hành/lưu giữ kỹ thuật)** | Quản lý hạ tầng, hệ thống lưu, bảo vệ, sao lưu, kiểm soát truy cập kỹ thuật | Thực thi cấu hình quyền, mã hóa, backup, lịch xóa, ghi log |
| **Data producer (bên tạo/cung cấp dữ liệu)** | Tạo hoặc cập nhật dữ liệu, mô tả thay đổi schema và chất lượng đầu vào | Cung cấp định nghĩa trường, nguồn, tần suất và kiểm thử thay đổi |
| **Data consumer (bên sử dụng dữ liệu)** | Sử dụng dữ liệu đúng mục đích, đúng quyền và báo lỗi chất lượng | Mô tả nhu cầu trường/bản ghi, không chia sẻ vượt phạm vi |
| **Nhóm an toàn thông tin** | Thiết kế hoặc rà soát biện pháp kiểm soát dựa trên rủi ro | Khuyến nghị bảo vệ, đánh giá kỹ thuật, phối hợp xử lý sự cố |
| **Nhóm quyền riêng tư/pháp chế** | Diễn giải nghĩa vụ xử lý dữ liệu và các yêu cầu áp dụng theo bối cảnh | Tư vấn mục đích, chia sẻ, lưu giữ, quyền của chủ thể dữ liệu |

**Phân biệt quan trọng:** steward có thể **đề xuất** nâng nhãn một bảng do phát hiện trường thông tin mới, nhưng việc **phê duyệt** thường thuộc data owner hoặc người được ủy quyền theo chính sách. Custodian có thể cấu hình xóa file sau một thời hạn được duyệt, nhưng không tự đặt thời hạn khi chưa rõ yêu cầu nghiệp vụ và pháp lý.

Trong tổ chức nhỏ, một người có thể đảm nhiệm nhiều vai trò. Tuy nhiên, hệ thống vẫn nên lưu **vai trò và quyền quyết định**, tránh chỉ ghi tên người mà không biết ai có thẩm quyền phê duyệt.

### 3.1. Ví dụ RACI theo hoạt động

RACI: **R (Responsible)** là người thực hiện; **A (Accountable)** là người chịu trách nhiệm/phê duyệt cuối cùng; **C (Consulted)** là người được tham vấn; **I (Informed)** là người được thông báo.

| Hoạt động | Data owner | Data steward | Custodian/Engineering | Security/Privacy |
| --- | --- | --- | --- | --- |
| Đăng ký tài sản và cập nhật data catalog | A | **R** | C | I |
| Xác định định nghĩa nghiệp vụ và mục đích | A | **R** | C | C |
| Đề xuất nhãn nhạy cảm | A | **R** | C | C |
| Phê duyệt quyền chia sẻ mới | **A/R** | C | C | C |
| Thực thi giới hạn quyền và masking | A | C | **R** | C |
| Chọn lịch giữ/xóa theo yêu cầu áp dụng | **A** | **R** (điều phối) | C | C |
| Chạy xóa theo lịch và xác minh kỹ thuật | A | C | **R** | C |
| Rà soát độ đầy đủ và tính đúng của inventory | A | **R** | C | C |

Đây là **ma trận minh họa**, cần điều chỉnh theo quy mô, ủy quyền và cơ cấu quản trị của hệ thống thực tế. RACI không có nghĩa steward tự phê duyệt mục đích mới hoặc bỏ qua yêu cầu pháp lý.

## 4. Steward cần quản lý những gì trong data inventory?

**Data inventory** là danh mục có cấu trúc về các tài sản và luồng dữ liệu, kết hợp metadata nghiệp vụ với metadata kỹ thuật đủ để đưa ra quyết định và vận hành kiểm soát. Một inventory tốt phải giúp truy ra **nguồn, người chịu trách nhiệm, nơi lưu, điểm đến, phạm vi truy cập và vòng đời**.

Không nên chỉ liệt kê tên database hoặc tên bảng. Một bản ghi inventory có thể biểu diễn ở nhiều mức:

| Cấp độ | Ví dụ | Tác dụng |
| --- | --- | --- |
| **Hệ thống** | Order Service, CRM, kho BI | Xác định ranh giới vận hành và đội phụ trách |
| **Tài sản logic** | Hồ sơ khách hàng, lịch sử giao nhận | Thống nhất ý nghĩa nghiệp vụ giữa nhiều hệ thống |
| **Tài sản vật lý** | Bảng `orders`, object `shipments/*.parquet`, topic sự kiện | Tìm vị trí kỹ thuật cần thực thi kiểm soát |
| **Trường và thuộc tính** | `recipient_phone`, `delivery_address`, `customer_id` | Nhận diện dữ liệu nhạy cảm và mức tối thiểu cần dùng |
| **Dữ liệu dẫn xuất** | Tổng số đơn theo tháng, bảng phân tích hành vi | Đánh giá khả năng tái nhận dạng hoặc kết hợp với nguồn khác |
| **Bản sao/điểm đến** | Log, cache, backup, CSV export, staging, đối tác | Tránh bỏ sót nơi chứa dữ liệu ngoài kho chính |

Với tài sản quan trọng, steward thường cần nhóm metadata sau:

| Nhóm metadata | Trường đề xuất | Câu hỏi mà thông tin trả lời |
| --- | --- | --- |
| **Định danh** | `asset_id`, tên hiển thị, loại tài sản, phiên bản | Đang nói đến tài sản nào? |
| **Trách nhiệm** | `data_owner`, `data_steward`, `technical_owner` | Ai quyết định, ai duy trì, ai triển khai? |
| **Nghiệp vụ** | định nghĩa, mục đích, nguồn tạo, quy tắc chất lượng | Dữ liệu có ý nghĩa gì, vì sao tồn tại? |
| **Nhạy cảm** | mức phân loại, trường nhạy cảm, căn cứ nhãn, ngày rà soát | Hậu quả nếu lộ hoặc bị sửa là gì? |
| **Vị trí và luồng** | nguồn, nơi lưu, API, pipeline, bên nhận, bản sao | Dữ liệu đi từ đâu đến đâu? |
| **Truy cập/chia sẻ** | vai trò được phép, mục đích sử dụng, điều kiện export | Ai cần biết và có thể nhận trường nào? |
| **Vòng đời** | retention rule, trigger xóa, phương pháp xóa, backup policy | Dữ liệu sống tới khi nào và xóa thế nào? |
| **Vận hành** | trạng thái, `last_verified_at`, tài liệu chứng minh, vấn đề mở | Thông tin còn đáng tin và được kiểm chứng không? |

Một số trường như **phạm vi chia sẻ**, **mục đích** và **lịch lưu giữ** nên gắn với **luồng xử lý hoặc bản sao cụ thể**, thay vì chỉ gắn một giá trị duy nhất cho toàn bộ bảng. Ví dụ, nguồn đơn hàng có thể phải giữ lâu hơn cache báo cáo; một đối tác chỉ được nhận trường giao hàng trong khi BI chỉ nhận dữ liệu đã tổng hợp.

### 4.1. Phân biệt tài sản logic, vật lý và luồng dữ liệu

Ví dụ hệ thống có dữ liệu logic **“Thông tin liên hệ người nhận”**:

~~~mermaid
flowchart LR
    A[Thông tin liên hệ người nhận\nTài sản logic] --> B[(orders database\nNguồn vật lý)]
    B --> C[Delivery API\nTrường phục vụ giao nhận]
    C --> D[Đối tác vận chuyển\nNgười nhận bên ngoài]
    B --> E[Kho phân tích\nChỉ dữ liệu cần thiết]
    B --> F[Backup\nKế thừa bảo vệ nguồn]
    B --> G[Log\nKhông ghi liên hệ gốc]
~~~

Steward không thể kết luận chỉ từ bảng `orders` rằng dữ liệu được quản lý đầy đủ. Phải biết **đường đi** của các trường nhạy cảm và từng bản sao được phép tồn tại. Dữ liệu xuất hiện trong log do một lỗi cấu hình vẫn là một điểm cần kiểm kê và khắc phục, dù nhóm nghiệp vụ chưa từng yêu cầu lưu ở đó.

## 5. Vai trò của steward trong phân loại và tối thiểu hóa

Inventory có thể được sử dụng như **bảng điều khiển quyết định**: dữ liệu nào có rủi ro, có cần lưu, có cần gửi và ai được quyền hành động.

### 5.1. Gắn nhãn nhạy cảm có căn cứ

Steward phối hợp với owner và các bộ phận liên quan để xem:

- Dữ liệu có xác định hoặc suy ra danh tính cá nhân không? Có secret, credential, thông tin thương mại hoặc dữ liệu vận hành trọng yếu không?
- Tác động nếu dữ liệu bị truy cập, tiết lộ, sửa đổi, sử dụng sai mục đích hoặc mất khả dụng là gì?
- Số lượng bản ghi, khả năng ghép với nguồn khác hoặc tính chi tiết về vị trí/thời gian có làm hậu quả tăng lên không?
- Có yêu cầu từ chính sách, hợp đồng hay quy định áp dụng khiến phải nâng mức bảo vệ không?
- Tập dữ liệu có chứa nhiều mức nhạy cảm và cần tách thành các nhóm quyền khác nhau không?

Steward **ghi nguyên nhân và phiên bản quyết định**, không chỉ điền một nhãn `Confidential` vào catalog. Nếu chưa biết dữ liệu nào nhạy cảm, có thể áp dụng nhãn tạm thận trọng và mở vấn đề yêu cầu owner xác nhận.

### 5.2. Chứng minh một trường dữ liệu là cần thiết

Mỗi trường nên có quan hệ rõ ràng với mục đích. Ví dụ:

| Trường | Mục đích xét đến | Quyết định steward đề xuất |
| --- | --- | --- |
| Địa chỉ giao hàng đầy đủ | Thực hiện giao nhận | Cần ở dịch vụ giao nhận trong thời gian phù hợp |
| Địa chỉ giao hàng đầy đủ | Đếm đơn theo tỉnh mỗi tháng | Không cần; chỉ truyền vùng/tỉnh hoặc thống kê tổng hợp |
| Số điện thoại người nhận | Liên lạc khi giao hàng | Có thể cần với người giao được ủy quyền |
| Số điện thoại người nhận | Debug thời gian đáp ứng API | Không cần trong log |
| API key của nhà vận chuyển | Xác thực tích hợp | Lưu trong kho secret, không có trong data catalog dưới dạng giá trị thô |
| `customer_id` | Ghép các đơn thuộc khách | Chỉ dùng khi thật sự cần; kiểm soát khả năng liên kết |

Khi nhóm sản phẩm muốn thêm trường “để phòng sau này cần”, steward yêu cầu mô tả mục đích hiện tại và đề xuất phương án ít dữ liệu hơn. Nếu mục đích hợp lệ phát sinh về sau, đó là **sự kiện cần đánh giá lại** chứ không phải lý do để thu thập vô hạn từ đầu.

### 5.3. Quản lý phạm vi chia sẻ

Không chỉ hỏi “đối tác A có quyền truy cập bảng nào?”. Cần mô tả:

1. **Ai** nhận dữ liệu: hệ thống, nhóm, vai trò hoặc đối tác cụ thể.
2. **Vì sao**: mục đích được duyệt; không để client tự khai báo mục đích rồi mặc nhiên được phép.
3. **Nhận gì**: trường, tập bản ghi, độ chi tiết, khả năng tổng hợp và giới hạn export.
4. **Bằng cách nào**: API, sự kiện, file, dashboard, dữ liệu trao đổi định kỳ.
5. **Giữ tới khi nào**: thời hạn của bản sao tại bên nhận, khả năng xóa và nghĩa vụ liên quan.
6. **Dựa trên phê duyệt nào**: owner, quy trình chia sẻ, hợp đồng hoặc căn cứ tương ứng.

Steward duy trì dấu vết quyết định; nhóm kỹ thuật triển khai lọc field, giới hạn quyền và giám sát thực tế. Khi một bên nhận không còn nhu cầu, steward điều phối thu hồi quyền, ngừng luồng và xử lý bản sao theo chính sách.

## 6. Quy trình làm việc của data steward

Một quy trình có thể dùng cho mỗi tài sản mới hoặc mỗi thay đổi đáng kể:

~~~mermaid
flowchart TD
    A[Phát hiện hoặc đăng ký tài sản] --> B[Định danh, gắn owner và steward]
    B --> C[Thu thập metadata, vị trí, luồng và mục đích]
    C --> D[Đề xuất phân loại và đánh giá tối thiểu hóa]
    D --> E{Đủ căn cứ và phê duyệt?}
    E -->|Chưa| X[Đưa vào hàng đợi vấn đề, bổ sung bằng chứng]
    X --> C
    E -->|Có| F[Liên kết kiểm soát truy cập, chia sẻ, retention, xóa]
    F --> G[Kiểm chứng bằng đối chiếu hệ thống]
    G --> H[Theo dõi thay đổi và rà soát định kỳ]
    H -->|Schema/luồng/mục đích thay đổi| C
~~~

### Bước 1 – Phát hiện và đăng ký

Nguồn phát hiện có thể là sơ đồ hệ thống, data catalog, schema database, pipeline, topic thông điệp, dịch vụ cloud, kho đối tượng, bản sao lưu hoặc khai báo từ nhóm nghiệp vụ. Với mỗi tài sản, tạo **định danh ổn định** để tránh một bảng được nhập nhiều lần dưới các tên khác nhau.

Inventory không chỉ bao gồm database sản xuất. Bản export gửi qua email, đối tượng trong bucket, snapshot tạm, dead-letter queue, log, dữ liệu thử nghiệm và bản sao tại nhà cung cấp đều có thể là nơi phơi lộ dữ liệu.

### Bước 2 – Gắn vai trò và kiểm tra căn cứ

Yêu cầu rõ ai là data owner, steward và technical owner. Nếu nhóm tạo dữ liệu không còn tồn tại, tài sản không thể được xem là đã quản trị đầy đủ chỉ vì tài khoản kỹ thuật vẫn đang chạy. Steward đưa tài sản **không có chủ** vào danh sách cần xử lý và trình người có thẩm quyền phân công.

### Bước 3 – Mô tả nghiệp vụ và đường đi

Ghi định nghĩa từng trường nhạy cảm, nguồn dữ liệu, mục đích, tần suất cập nhật, người nhận và sự khác nhau giữa bản gốc với dữ liệu dẫn xuất. Sơ đồ lineage cần thể hiện **bản sao thực** đang hoạt động; tài liệu kiến trúc cũ chưa chắc phản ánh chính xác trạng thái hiện tại.

### Bước 4 – Đề xuất nhãn và yêu cầu tối thiểu hóa

Steward đánh giá tác động khi dữ liệu lộ, bị sửa hoặc không sẵn sàng; xem trường, bản ghi, người nhận và khoảng thời gian nào thực sự cần thiết. Đánh giá khả năng tái nhận dạng đối với dữ liệu đã tách tên hoặc tổng hợp theo nhóm nhỏ. Đề xuất xử lý nhưng chuyển quyết định vượt quyền hạn cho owner hoặc bộ phận được giao thẩm quyền.

### Bước 5 – Kết nối chính sách với kiểm soát

Từ metadata, tạo các yêu cầu có thể thực thi: lọc trường trong API, kiểm tra quyền theo vai trò và mục đích, không log secret, giới hạn export, dùng synthetic data khi test, retention cho từng bản sao, cơ chế xóa/khử nhận dạng và kiểm soát backup.

### Bước 6 – Đối chiếu với hệ thống thật

Xác minh các API đang trả đúng trường, quyền thực tế khớp danh sách người nhận, dữ liệu có mặt tại các nơi đã kê khai, lịch xóa hoạt động và log không chứa payload nhạy cảm không cần thiết. Khi có khác biệt, mở vấn đề quản trị kèm bằng chứng, người phụ trách và mốc xử lý.

### Bước 7 – Duy trì theo sự kiện thay đổi

Cần rà soát khi thêm bảng/trường, đổi mục đích, tăng số bản ghi đáng kể, thêm đối tác, mở API, chuyển môi trường lưu, phát hiện dữ liệu thật trong test, thay chính sách retention, di chuyển cloud hoặc xảy ra sự cố. Bên cạnh rà soát theo sự kiện, tổ chức có thể đặt kỳ rà soát định kỳ theo nhãn và mức rủi ro.

## 7. Ví dụ inventory do steward duy trì

Giả sử nền tảng giao hàng dùng thông tin người nhận để hoàn thành đơn. Bảng dưới là một **mẫu metadata minh họa**, không phải cấu trúc bắt buộc của công cụ catalog:

~~~yaml
asset_id: order.delivery_contact
display_name: "Thông tin liên hệ người nhận"
business_definition: "Tên, số điện thoại và địa chỉ phục vụ giao hàng"
data_owner: order-operations-owner
data_steward: order-domain-steward
technical_owner: order-service-team
system_of_record: order-service
physical_locations:
  - id: orders-db
    kind: database
  - id: orders-backup
    kind: backup
classification: CONFIDENTIAL
classification_reason: "Có dữ liệu liên hệ và địa chỉ gắn với đơn hàng"
fields:
  - name: recipient_name
    sensitivity: personal_data
  - name: recipient_phone
    sensitivity: personal_data
  - name: delivery_address
    sensitivity: personal_data
allowed_purposes:
  - fulfill_delivery
  - authorized_order_support
recipients:
  - name: delivery-partner
    purpose: fulfill_delivery
    field_scope:
      - recipient_name
      - recipient_phone
      - delivery_address
    record_scope: assigned_orders_only
log_policy: "Không ghi dữ liệu liên hệ dạng thô hoặc credential"
test_data_policy: "Ưu tiên synthetic data; ngoại lệ phải phê duyệt"
retention_rule_ref: "approved-orders-retention-policy"
deletion_rule_ref: "approved-orders-erasure-workflow"
review:
  last_verified_at: "2026-11-25"
  verified_by: order-domain-steward
  next_review_basis: "Theo kỳ và khi có thay đổi luồng/mục đích"
evidence_refs:
  - "order-api-field-contract"
  - "access-review-record"
  - "backup-lifecycle-configuration"
~~~

Ở hệ thống thật, mã owner, mã chính sách và tài liệu chứng minh phải trỏ đến bản ghi xác thực. YAML trên **không chứa số điện thoại hay địa chỉ thật**; catalog nên lưu metadata cần thiết thay vì trở thành bản sao dữ liệu nhạy cảm.

### 7.1. Ba câu hỏi kiểm tra bản ghi

**Câu hỏi 1: Nguồn nào là nguồn đáng tin cậy?** Nếu nhiều dịch vụ cùng chứa `recipient_phone`, steward cần phân biệt nơi có quyền cập nhật gốc với nơi sao chép chỉ để đọc. Nhờ đó, khi sửa hoặc xóa có thể tìm đúng nguồn và các điểm nhận liên quan.

**Câu hỏi 2: Dữ liệu xuất hiện ở những nơi nào ngoài dự kiến?** Khi phát hiện log HTTP vô tình ghi nguyên payload, steward cập nhật danh mục phơi lộ, xác định team chịu trách nhiệm và phối hợp khắc phục. Đây có thể là vấn đề an toàn thông tin cần xử lý sự cố, không chỉ là lỗi tài liệu.

**Câu hỏi 3: Ai chứng minh dữ liệu còn cần thiết?** Với bản export lưu trong bucket sau đợt đối soát, steward yêu cầu owner xác nhận mục đích và thời hạn. Nếu hết nhu cầu và không có nghĩa vụ giữ, điều phối xóa theo quy trình; nếu bắt buộc giữ thì giới hạn truy cập và ghi lịch hết hạn.

## 8. Steward xử lý các điểm phơi lộ thường bị bỏ sót

### 8.1. Log và tracing

Steward cùng nhóm kỹ thuật xác định **trường nào tuyệt đối không được ghi** và những định danh nào chỉ nên ghi dưới dạng có kiểm soát. Không lưu mật khẩu, token, API key hoặc payload chứa liên hệ đầy đủ để tiện debug. Metadata nên nêu rõ chính sách và nơi kiểm thử quy tắc lọc.

Ví dụ bản ghi log phù hợp với mục tiêu vận hành:

~~~text
INFO shipment.updated request_id=evt-28fa
     order_ref=ORD-1024 status=accepted duration_ms=42
~~~

`order_ref` vẫn có thể là định danh liên kết với cá nhân trong hệ thống, nên quyền truy cập log và thời hạn giữ phải được xác định theo mức nhạy cảm thực tế. Masking tại giao diện tìm kiếm log không thay thế việc **tránh ghi dữ liệu thừa ngay từ nguồn**.

### 8.2. Bản sao, backup và phục hồi

Inventory cần ghi nhận các lớp backup và bản sao quan trọng theo khả năng truy cập, vị trí, thời hạn và người chịu trách nhiệm. Có trường hợp backup bất biến không hỗ trợ xóa chọn lọc tức thời; steward phối hợp xác định lịch hết hạn được duyệt, cách hạn chế truy cập và quy trình ngăn dữ liệu đã xóa khỏi hệ thống chính bị đưa trở lại khi phục hồi.

### 8.3. Dữ liệu phân tích và dữ liệu dẫn xuất

Tập dữ liệu đã bỏ cột tên có thể vẫn nhận dạng cá nhân qua thời gian, vị trí và mã khách hàng. Steward cần ghi **nguồn dẫn xuất, cách biến đổi, nhóm được quyền nhận và đánh giá khả năng tái nhận dạng**. Chỉ hạ nhãn khi có đủ căn cứ; tổng hợp theo nhóm nhỏ có thể vẫn tiết lộ thông tin của từng người.

### 8.4. Staging và môi trường kiểm thử

Steward phối hợp đội phát triển ưu tiên **dữ liệu tổng hợp giả lập (synthetic data)**, secret riêng cho môi trường test, quyền truy cập và hạn dọn dẹp. Nếu có ngoại lệ dùng dữ liệu thật, cần ghi rõ lý do, phê duyệt, biện pháp giảm chi tiết, phạm vi và thời điểm xóa. Dữ liệu “đã băm email” chưa chắc là ẩn danh nếu còn các trường kết hợp hoặc có thể đối chiếu.

### 8.5. Đối tác và hệ thống ngoài tổ chức

Một record inventory có `recipients` chỉ đủ khi biết đối tác nào nhận trường nào, mục đích, phương thức truyền, quyền chia sẻ tiếp, lưu giữ và cơ chế yêu cầu xóa hoặc kết thúc hợp tác. Steward giữ bằng chứng phê duyệt và liên hệ vận hành; không tự kết luận việc chia sẻ hợp pháp chỉ vì có API kết nối thành công.

## 9. Xử lý vấn đề: từ phát hiện đến đóng

Data steward cần một **issue register** đơn giản để tránh các vấn đề bị quên giữa nhiều nhóm. Ví dụ:

| ID | Phát hiện | Mức ưu tiên tham khảo | Bên chịu trách nhiệm | Tiêu chí đóng |
| --- | --- | --- | --- | --- |
| INV-101 | Bảng khách hàng chưa có data owner | Cao | Lãnh đạo miền dữ liệu | Owner nhận trách nhiệm, catalog được cập nhật |
| INV-102 | API báo cáo trả thêm số điện thoại | Cao | Nhóm API | Contract loại trường dư, kiểm thử xác nhận |
| INV-103 | Log lưu request có địa chỉ giao | Cao | Nhóm vận hành | Ngừng ghi, đánh giá dữ liệu đã lưu và hoàn tất xử lý |
| INV-104 | Staging chứa bản sao production | Cao | Nhóm phát triển | Thay bộ dữ liệu test, xác minh dọn bản sao và backup liên quan |
| INV-105 | File CSV export không có hạn hết | Trung bình/Cao theo dữ liệu | Nhóm lưu trữ và owner | Có lịch hết hạn, quyền truy cập và bằng chứng xóa |

Mức ưu tiên phụ thuộc **phân loại, khả năng bị lộ, tác động, phạm vi và quy trình phản ứng** của tổ chức; bảng chỉ minh họa. Khi phát hiện secret đang hoạt động trong log, cần **chuyển ngay sang quy trình xử lý sự cố thích hợp**, bao gồm kiểm tra phạm vi phơi lộ và thu hồi/luân chuyển credential. Không chờ đến kỳ rà soát catalog tiếp theo.

Một ticket đủ để theo dõi thường bao gồm: tài sản và hệ thống liên quan, bằng chứng, tác động tiềm năng, người nhận xử lý, mức ưu tiên, hành động khắc phục, thời hạn, người xác nhận và liên kết kiểm thử sau sửa.

## 10. Kiểm soát chất lượng inventory

Chất lượng metadata là điều kiện để dùng inventory cho phân loại và minimization. Steward cần kiểm tra các chiều sau:

| Chiều chất lượng | Tín hiệu vấn đề | Phương pháp kiểm tra |
| --- | --- | --- |
| **Completeness – độ đầy đủ** | Tài sản thiếu owner, mục đích, nhãn, nơi lưu hoặc retention | Quy tắc trường bắt buộc theo loại tài sản |
| **Accuracy – tính chính xác** | Catalog ghi API chỉ trả ID nhưng phản hồi thật có số điện thoại | Đối chiếu schema, contract, cấu hình và luồng thực |
| **Consistency – tính nhất quán** | Cùng trường có ý nghĩa khác nhau hoặc nhãn khác nhau ở bản sao | So định nghĩa, nguồn gốc, mức phân loại và các ngoại lệ |
| **Currency – tính cập nhật** | Schema đổi nhưng `last_verified_at` đã cũ | Đối chiếu sự kiện triển khai và lịch xác minh |
| **Traceability – khả năng truy vết** | Không rõ dữ liệu đi từ nguồn nào sang BI hoặc đối tác nào | Xây và xác minh lineage với pipeline, API, sự kiện |
| **Actionability – khả năng thực thi** | Có nhãn “Mật” nhưng không xác định ai triển khai giới hạn truy cập | Gắn metadata với owner, chính sách, ticket và bằng chứng |

### 10.1. Một bộ quy tắc kiểm tra catalog

Sau đây là **pseudocode Python** thể hiện kiểm tra metadata, không phải chương trình sẵn sàng chạy trong production:

~~~python
REQUIRED = {
    "asset_id",
    "data_owner",
    "data_steward",
    "technical_owner",
    "classification",
    "allowed_purposes",
    "retention_rule_ref",
    "review",
}

def audit_asset(asset):
    issues = []
    for key in REQUIRED:
        if not asset.get(key):
            issues.append(f"missing:{key}")

    if asset.get("classification") in ("CONFIDENTIAL", "RESTRICTED"):
        if not asset.get("evidence_refs"):
            issues.append("missing:evidence_refs")

    for recipient in asset.get("recipients", []):
        if not recipient.get("purpose"):
            issues.append("recipient_missing_purpose")
        if not recipient.get("field_scope"):
            issues.append("recipient_missing_field_scope")

    return issues
~~~

Quy tắc này chỉ bắt được **thiếu metadata**, chưa chứng minh dữ liệu thực tế đã được bảo vệ. Steward phải phối hợp đối chiếu quyền, API response, log, bucket, backup, cấu hình TTL và hoạt động xóa trên hệ thống. Quy tắc kiểm tra nên phân biệt trường bắt buộc theo loại tài sản; chẳng hạn một bảng công khai có thể có yêu cầu khác với bộ dữ liệu nhận dạng cá nhân.

### 10.2. Chỉ số thực thi có thể đo

| Chỉ số | Cách tính minh họa | Điều cần kiểm tra thêm |
| --- | --- | --- |
| Tỷ lệ tài sản có owner | Số tài sản có owner hợp lệ / tổng tài sản được phát hiện | Owner còn hoạt động và xác nhận trách nhiệm? |
| Tỷ lệ đủ metadata tối thiểu | Tài sản đạt mọi trường bắt buộc / tổng tài sản trong phạm vi | Metadata phản ánh thực tế hay chỉ điền cho đủ? |
| Tỷ lệ tài sản nhạy cảm có mục đích được duyệt | Tài sản nhạy cảm có ít nhất một mục đích hợp lệ / tổng tài sản nhạy cảm | Có luồng chia sẻ nào nằm ngoài mục đích đó? |
| Tỷ lệ bản sao có retention | Bản sao có lịch lưu giữ / tổng bản sao phát hiện | Lịch có được thực thi và có bằng chứng xóa? |
| Tỷ lệ rà soát đúng hạn | Tài sản được xác minh đúng lịch / tài sản tới hạn | Các thay đổi đột xuất có được đánh giá ngay? |
| Thời gian xử lý vấn đề metadata nghiêm trọng | Thời gian từ mở ticket đến xác minh đóng | Có tình trạng đóng ticket mà chưa sửa hệ thống? |

Chỉ số phần trăm cần có **mẫu số đáng tin cậy**. Nếu chỉ biết 20 tài sản trong khi còn nhiều database và file chưa được phát hiện, báo cáo “100% catalog có owner” không có nhiều ý nghĩa. Nên kết hợp phát hiện tự động với xác nhận nghiệp vụ.

## 11. Công việc hằng ngày, định kỳ và khi có thay đổi

### Hằng ngày hoặc theo luồng công việc

- Xem tài sản, trường, topic, pipeline hoặc luồng chia sẻ mới được khai báo.
- Trả lời câu hỏi của kỹ sư và nhà phân tích về định nghĩa trường, chủ sở hữu, nhãn và mục đích.
- Theo dõi issue có mức ưu tiên cao, đặc biệt phát hiện dữ liệu nhạy cảm trong log, staging hoặc nơi xuất dữ liệu không kiểm soát.
- Cập nhật catalog sau quyết định được duyệt; giữ bằng chứng và lịch sử thay đổi.

### Theo kỳ quản trị

- Rà soát tài sản nhạy cảm, các bản sao và bên nhận; đối chiếu đặc quyền thực tế.
- Tìm tài sản không còn người sử dụng, dữ liệu không có thời hạn lưu hoặc nơi sao chép không có owner.
- Làm việc với data owner để xác nhận mục đích còn hiệu lực và quyết định tiếp tục giữ, thu hẹp hoặc xóa.
- Báo cáo độ bao phủ inventory, độ chính xác metadata, thay đổi dòng dữ liệu và các ngoại lệ chưa xử lý.

### Khi có sự kiện thay đổi

Các sự kiện nên kích hoạt xem xét gồm: tính năng mới thu thập thêm trường, tích hợp đối tác, thay đổi mục đích xử lý, tăng quy mô dữ liệu, mở API, tạo dataset phân tích, di chuyển cloud, bổ sung log hoặc môi trường test, đổi lịch lưu giữ, yêu cầu xóa hợp lệ và sự cố bảo mật. Steward cần có mặt sớm trong luồng thiết kế và thay đổi để vấn đề được ngăn từ trước khi triển khai.

## 12. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Gán steward là người tự phê duyệt mọi quyền chia sẻ | Mơ hồ trách nhiệm và vượt thẩm quyền | Xác định data owner, người duyệt và cơ chế ủy quyền |
| Chỉ inventory tên bảng và database | Bỏ sót dữ liệu nhạy cảm trong trường, log, file và đối tác | Bổ sung tầng logic, trường, luồng và bản sao |
| Metadata không gắn mục đích cụ thể | Khó biết dữ liệu nào đang thu thừa hoặc được chia sẻ sai | Ghi mục đích theo từng luồng và nhóm người nhận |
| Xem catalog là bản ghi tĩnh | Schema, quyền và điểm đến thay đổi nhưng inventory lỗi thời | Gắn rà soát với sự kiện triển khai và đánh giá định kỳ |
| Gắn nhãn theo vị trí lưu | Dữ liệu ở mạng nội bộ bị hạ mức dù vẫn nhạy cảm | Gắn nhãn theo tác động, ngữ cảnh và nghĩa vụ áp dụng |
| Đánh dấu “đã ẩn danh” sau khi xóa tên | Dữ liệu vẫn có thể bị tái nhận dạng | Kiểm tra khả năng liên kết với nguồn khác |
| Giữ mọi bản sao “để dự phòng” | Tăng điểm phơi lộ và khó đáp ứng xóa | Yêu cầu mục đích, owner, quyền và retention cho từng bản |
| Tuyên bố “đã xóa” khi chỉ xóa khỏi bảng nguồn | Dữ liệu còn trong backup, cache, log hoặc đối tác | Theo dõi lineage, quy trình xóa và ngoại lệ phục hồi |
| Tập trung vào điền đủ trường catalog | Thông tin có thể sai so với hệ thống thật | Kiểm chứng bằng cấu hình, quyền, API và bằng chứng vận hành |

## 13. Bài tập tình huống: tìm tài sản chưa được quản trị

**Tình huống.** Một nền tảng thương mại điện tử có bảng đơn hàng sản xuất chứa tên người nhận, điện thoại và địa chỉ giao. Nhóm hỗ trợ sao chép một phần bảng vào CRM; nhóm phân tích xuất toàn bộ dữ liệu vào kho BI; staging dùng snapshot production; log API ghi toàn bộ JSON khi gặp lỗi. Data catalog chỉ có mục `orders-db`, không ghi người duyệt chia sẻ, chính sách retention hay các bản sao. Nhóm muốn bổ sung đối tác mới nhận dữ liệu để tối ưu tuyến giao.

**Yêu cầu thực hành:**

1. Lập danh sách **tài sản/luồng** đang thiếu trong inventory, bao gồm nơi lưu gián tiếp.
2. Phân công người cần quyết định và người cần thực thi cho mỗi vấn đề.
3. Đề xuất metadata tối thiểu bổ sung trước khi kết nối đối tác mới.
4. Chỉ ra những trường có thể **không cần chuyển** sang BI và staging.
5. Xác định các bằng chứng để steward có thể xác nhận vấn đề đã được xử lý.

### Đáp án định hướng

**Bước 1 – Mở rộng inventory.** Thêm tài sản logic “Thông tin liên hệ người nhận”, bảng nguồn và các bản sao CRM, BI, staging/snapshot, API response, log lỗi, backup, CSV export nếu có, cùng luồng chia sẻ đối tác mới. Gắn nguồn gốc, trạng thái và đội kỹ thuật vận hành cho từng điểm.

**Bước 2 – Rõ vai trò.** Data owner của đơn hàng phê duyệt mục đích và phạm vi chia sẻ; steward chuẩn hóa metadata, đề xuất nhãn và theo dõi thiếu sót; các nhóm CRM/BI/API/DevOps triển khai thu hẹp trường, quyền và lưu giữ; security/privacy tham vấn yêu cầu bảo vệ và nghĩa vụ liên quan.

**Bước 3 – Bổ sung căn cứ.** Catalog cần ít nhất `asset_id`, owner, steward, định nghĩa, trường nhạy cảm, mức phân loại, vị trí lưu, data lineage, mục đích, bên nhận, phạm vi trường/bản ghi, retention, quy trình xóa, trạng thái phê duyệt, ngày rà soát và liên kết bằng chứng.

**Bước 4 – Tối thiểu hóa.** BI tính tổng đơn hoặc xu hướng tuyến vận chuyển có thể dùng dữ liệu đã tổng hợp, không cần họ tên hay điện thoại từng khách. Staging nên ưu tiên dữ liệu giả lập; log lỗi không ghi payload liên hệ. Đối tác mới chỉ nhận những trường và đơn hàng thực sự cần cho mục đích được duyệt.

**Bước 5 – Kiểm chứng.** Thu thập contract API sau sửa, mẫu response đã được kiểm tra, kiểm thử không có thông tin liên hệ trong log, danh sách quyền BI/CRM, bằng chứng staging đã thay dữ liệu, cấu hình retention/TTL và xác nhận của owner đối với luồng chia sẻ.

### Checklist cho data steward trước khi đánh dấu tài sản “đã kiểm kê”

- [ ] Có **định danh**, định nghĩa nghiệp vụ, nguồn dữ liệu và technical owner.
- [ ] Có **data owner** và **data steward** được phân công rõ.
- [ ] Đã mô tả trường nhạy cảm và căn cứ phân loại; không chỉ gắn nhãn chung.
- [ ] Có mục đích sử dụng và người/bên nhận được phê duyệt.
- [ ] Có sơ đồ hoặc bảng **luồng đi, bản sao, nơi lưu dữ liệu dẫn xuất**.
- [ ] Đã xem xét trường thừa, mức chi tiết, số bản ghi và phạm vi export.
- [ ] Có chính sách truy cập, masking, log và dữ liệu kiểm thử tương ứng.
- [ ] Có retention, trigger xóa và cách xử lý backup hoặc bản sao khi hết mục đích.
- [ ] Đã đối chiếu metadata với hệ thống thực tế, lưu bằng chứng và ngày xác minh.
- [ ] Mọi thiếu sót có ticket, người chịu trách nhiệm và quy trình theo dõi.

**Ghi nhớ:** data steward là mắt xích biến một danh sách tài sản thành **inventory có thể hành động**. Khi steward duy trì được ý nghĩa dữ liệu, chủ sở hữu, mục đích, nhãn nhạy cảm, đường đi và thời hạn tồn tại, tổ chức mới có cơ sở để thu thập ít hơn, chia sẻ đúng phạm vi, bảo vệ log/bản sao/test và xóa dữ liệu theo quy định. Người thực thi, người phê duyệt và người kiểm chứng phải được xác định rõ để các quyết định này trở thành kiểm soát thật.
