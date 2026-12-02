# Điểm chia sẻ

Trong chương **Data map** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, biết dữ liệu nằm ở đâu mới giải quyết được một nửa vấn đề. Muốn bảo vệ dữ liệu trong toàn bộ vòng đời, tổ chức phải biết **dữ liệu được chuyển cho ai, qua đường nào, nhằm mục đích gì, với phạm vi nào và tiếp tục tồn tại ở những nơi nào sau khi chuyển**. Những vị trí hoặc thao tác cho phép dữ liệu đi từ một chủ thể hay vùng kiểm soát sang chủ thể hoặc vùng khác được gọi là **điểm chia sẻ dữ liệu** (*data sharing point*).

Một điểm chia sẻ có thể là API cho dịch vụ khác truy xuất hồ sơ, một topic đưa sự kiện đến nhiều consumer, báo cáo tải xuống, pipeline phân tích, công cụ SaaS, bản sao phục vụ backup hoặc môi trường kiểm thử. Mỗi điểm có thể làm tăng số người đọc, quy mô dữ liệu, khả năng liên kết với thông tin khác và số bản sao phải bảo vệ. Vì vậy, **data map** cần gắn điểm chia sẻ với **kiểm kê, nhãn phân loại, mục đích, tối thiểu hóa, masking, retention, xóa dữ liệu, log, backup và dữ liệu test**.

Bài học hướng dẫn cách nhận diện và tài liệu hóa các điểm chia sẻ, kiểm soát dữ liệu trước và sau ranh giới chia sẻ, rồi kiểm chứng chính sách trên luồng thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt tài sản dữ liệu, hệ thống lưu trữ, luồng dữ liệu, điểm chia sẻ và ranh giới tin cậy.
2. Xác định điểm chia sẻ nội bộ, bên thứ ba, công khai, tự động, thủ công và gián tiếp.
3. Lập bản đồ nguồn, trường được chuyển, bên nhận, mục đích, nhãn dữ liệu và các bản sao phát sinh.
4. Xác định biện pháp kiểm soát phù hợp: xác thực, phân quyền theo bản ghi, hạn chế xuất, masking, mã hóa và audit.
5. Thiết kế chia sẻ tối thiểu theo mục đích, thay vì chuyển toàn bộ bản ghi chỉ vì có sẵn.
6. Quản lý retention, thay đổi, thu hồi và xóa dữ liệu đã chia sẻ, kể cả tại bên nhận.
7. Dùng data map để rà soát hệ thống, xử lý sự cố và phát hiện luồng chia sẻ ngoài chính sách.

## 2. Định nghĩa điểm chia sẻ trên data map

Một **điểm chia sẻ** là nơi một đối tượng nhận dữ liệu hoặc được cấp khả năng truy cập dữ liệu từ một đối tượng khác. Điểm này thường tương ứng với giao diện kỹ thuật hay thao tác nghiệp vụ có thể kiểm soát được, chẳng hạn:

- Một endpoint API trả thông tin khách hàng cho dịch vụ hỗ trợ.
- Một webhook gửi thông tin vận đơn đến đối tác vận chuyển.
- Một topic sự kiện cho phép nhiều dịch vụ subscribe.
- Một dashboard hay file CSV mà nhân viên, đối tác hoặc khách hàng có thể xem và tải.
- Một pipeline xuất dữ liệu từ hệ thống sản xuất sang kho phân tích.
- Một cơ chế replication hoặc snapshot tạo bản sao sang vùng lưu khác.
- Một SDK quan sát gửi sự kiện, traces hoặc payload lỗi đến nền tảng vận hành.

Điểm chia sẻ không chỉ là một mũi tên trên hình. Để ra quyết định bảo vệ, tối thiểu phải biết: **nguồn, bên nhận, loại dữ liệu, mục đích, ranh giới, quyền truy cập, nơi lưu sau khi nhận và cách kết thúc việc chia sẻ**.

### 2.1. Phân biệt các thành phần

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| **Data asset** | Tập dữ liệu hoặc thông tin được quản trị | Thông tin liên hệ người nhận hàng |
| **Data store/system** | Nơi dữ liệu được xử lý hoặc lưu | Cơ sở dữ liệu đơn hàng |
| **Data flow** | Hướng hoặc quá trình dữ liệu di chuyển | Đơn hàng → dịch vụ vận chuyển |
| **Sharing point** | Giao diện hoặc hành động trao quyền đọc/nhận dữ liệu | API tạo vận đơn |
| **Recipient/consumer** | Người, dịch vụ, nhóm hoặc tổ chức nhận | Đối tác giao vận |
| **Trust boundary** | Nơi quyền kiểm soát, môi trường, tổ chức hoặc mục đích thay đổi | Từ production nội bộ sang hệ thống đối tác |
| **Downstream copy** | Bản dữ liệu tại đích hoặc phát sinh tiếp | Kho đơn giao vận, log, backup |

Một data flow có thể qua nhiều điểm chia sẻ. Ví dụ, hồ sơ từ database đi vào API, sau đó được publish lên message broker và cuối cùng đến đối tác. API, broker và endpoint đối tác có thể có các chính sách, bản sao và quyền truy cập khác nhau.

### 2.2. Không phải mọi luồng kỹ thuật đều cần một bản ghi riêng

Mức chi tiết của data map nên phục vụ việc xác định trách nhiệm và kiểm soát. Trong cùng một thành phần, việc truyền dữ liệu giữa hai hàm có thể không phải điểm cần quản trị riêng. Nhưng khi dữ liệu đi tới hệ thống, danh tính, vùng mạng, môi trường, nhóm hoặc mục đích khác, nên ghi nhận rõ quan hệ chia sẻ.

Quy tắc thực hành: **nếu một thay đổi có thể khiến người mới đọc dữ liệu, bản sao mới xuất hiện hoặc mục đích xử lý thay đổi, hãy đánh giá liệu có cần thêm điểm chia sẻ trên bản đồ**.

## 3. Những loại điểm chia sẻ thường gặp

| Nhóm điểm chia sẻ | Tình huống | Rủi ro cần chú ý |
|---|---|---|
| **API giữa các dịch vụ** | Dịch vụ hỗ trợ gọi API lấy thông tin đơn | Quyền quá rộng, lộ dữ liệu khác đơn hoặc tenant |
| **Sự kiện và hàng đợi** | Topic phát cập nhật đơn hàng | Subscriber mới, replay dữ liệu cũ, thông điệp tồn tại lâu |
| **ETL và phân tích** | Job chuyển bảng sang data warehouse | Sao chép hàng loạt, tích lũy nhiều năm, đổi mục đích |
| **Giao diện người dùng** | Nhân viên tra cứu, xem hoặc tải hồ sơ | Khả năng xem hàng loạt, tải xuống, chia sẻ ảnh màn hình |
| **File và báo cáo** | CSV gửi đối tác hoặc lưu thư mục chung | Tệp tồn tại ngoài hệ thống nguồn, khó thu hồi |
| **SaaS/nhà cung cấp** | Công cụ CRM, hỗ trợ, giao vận | Bên nhận tiếp theo, điều kiện sử dụng, retention ở đích |
| **Dashboard công khai** | Công bố dữ liệu tổng hợp | Suy ngược danh tính, chỉnh sửa số liệu |
| **Log và telemetry** | Gửi request/response đến hệ thống giám sát | Vô tình ghi token, địa chỉ, payload nhạy cảm |
| **Backup và snapshot** | Sao lưu dữ liệu sang kho hoặc vùng khác | Quyền restore, mã hóa, thời hạn và bản sao cũ |
| **Dev/test** | Copy dữ liệu sản xuất sang test | Môi trường yếu bảo vệ hơn, tài khoản dùng chung |

Một điểm chia sẻ có thể là **push** (nguồn gửi), **pull** (bên nhận truy vấn), **stream** (nhận liên tục), **batch** (định kỳ), hoặc **manual** (do con người thực hiện). Data map nên chỉ ra kiểu truyền vì nó ảnh hưởng đến khả năng giới hạn lượng dữ liệu và thu hồi.

**Nội bộ không đồng nghĩa mặc nhiên được phép.** Dịch vụ phân tích thuộc cùng tổ chức vẫn cần mục đích và quyền phù hợp để đọc dữ liệu người dùng. Tương tự, dữ liệu gửi đến một tổ chức ngoài chưa chắc có tác động cao nếu chỉ là thông tin tổng hợp được phê duyệt công bố; phải đánh giá nội dung thực tế.

## 4. Tìm điểm chia sẻ từ data inventory

Hãy bắt đầu từ **tài sản dữ liệu đã kiểm kê**: tên tài sản, trường, mức phân loại, mục đích, Data owner, Data custodian và nơi lưu. Sau đó lần theo toàn bộ đường sử dụng dữ liệu.

Một quy trình có thể áp dụng:

1. **Chọn tài sản:** ví dụ dữ liệu liên hệ giao hàng, chứng từ giao dịch hoặc log sự kiện.
2. **Ghi nơi dữ liệu hình thành:** form, API đầu vào, batch import, hệ thống đối tác.
3. **Liệt kê nơi dữ liệu được đọc và gửi đi:** API, event, ETL, dashboard, export, webhook, công cụ quản trị.
4. **Xác định bên nhận thực tế:** tài khoản dịch vụ, vai trò người dùng, đội nội bộ, đối tác, hệ thống SaaS.
5. **Truy vết bản sao tại đích:** database, cache, search index, file, log, backup, bảng phân tích.
6. **Xác định ranh giới và trách nhiệm:** nguồn/đích thuộc ai, ai có thể cấu hình quyền, ai được duyệt mục đích.
7. **Đối chiếu với hoạt động thật:** quyền IAM, danh sách consumer topic, cấu hình job, contract tích hợp, audit.
8. **Ghi nhận khoảng trống:** điểm chưa rõ người nhận, không có retention hoặc không biết cách xóa bản sao.
9. **Xác minh và rà soát:** Data owner, steward và custodian cùng xác nhận phạm vi theo thẩm quyền.

Một số nguồn để đối chiếu:

| Nguồn chứng cứ | Hỗ trợ phát hiện | Giới hạn |
|---|---|---|
| API specification và gateway | Endpoint, method, client, schema | Không bao quát file xuất thủ công |
| Cấu hình IAM/service account | Ai có quyền truy cập | Quyền được cấp chưa chắc đã được dùng |
| Danh sách topic và subscriber | Luồng sự kiện, consumer | Cần kiểm tra replay, DLQ và nơi lưu |
| Pipeline ETL và scheduler | Copy định kỳ, điểm nhận | Có thể không mô tả quyền downstream |
| Audit truy cập | Chủ thể và thời điểm đã truy cập | Không được ghi lại payload nhạy cảm chỉ để audit |
| Data catalog/lineage | Quan hệ tài sản và owner | Metadata có thể cũ |
| Hợp đồng/tài liệu đối tác | Mục đích và điều kiện xử lý | Phải kiểm tra triển khai thực tế |
| Quy trình của người dùng | Export, report, trao đổi thủ công | Cần xác minh các kênh thực sự được dùng |

**Lưu ý:** metadata kiểm kê chỉ cần mô tả loại thông tin, không cần lưu bản sao dữ liệu khách hàng thật, mật khẩu hoặc khóa API vào data map.

## 5. Metadata cần có cho một điểm chia sẻ

Một bản ghi điểm chia sẻ có thể được xem là một cạnh trên đồ thị dữ liệu, có ID ổn định và các thuộc tính sau:

| Nhóm | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | sharing_point_id, name, status, version | Nhận diện và quản lý thay đổi |
| Nguồn | source_asset, source_system, source_custodian | Biết dữ liệu từ đâu và ai trông coi |
| Bên nhận | recipient, recipient_system, recipient_owner | Biết ai được phép nhận và chịu trách nhiệm |
| Mục đích | approved_purpose, decision_reference | Xác định lý do chia sẻ và phê duyệt |
| Phạm vi | fields, row_filter, transforms, frequency | Chia sẻ chính xác bao nhiêu dữ liệu |
| Nhãn | classification, impact_C, impact_I, impact_A | Quyết định bảo vệ theo hậu quả |
| Kênh | channel, direction, trust_boundary, environment | Biết cách và ranh giới truyền dữ liệu |
| Bảo vệ | authn, authz, encryption, masking, audit | Kiểm chứng các kiểm soát |
| Vòng đời | retention_policy, delete_trigger, downstream | Quản lý dữ liệu ở nguồn và đích |
| Quản trị | owner, review_date, evidence, review_triggers | Biết ai kiểm tra và khi nào cần đánh giá lại |

Nếu một topic có nhiều subscriber khác mục đích, không nên chỉ ghi một dòng “internal consumers”. Cần thể hiện quyền và dữ liệu cho từng consumer hoặc nhóm tiêu thụ có chính sách giống nhau. Với API đa đối tác, nên ghi rõ **client identity, scope, operation và phạm vi bản ghi** của từng đối tác.

### 5.1. Data owner và custodian

- **Data owner** xác định mục đích và yêu cầu sử dụng hợp lệ, phạm vi được chia sẻ và phê duyệt trong thẩm quyền.
- **Data steward** giữ nhất quán metadata, định nghĩa dữ liệu, danh mục và data lineage.
- **Data custodian** vận hành nguồn/đích, cấu hình quyền, bảo vệ kênh, lọc trường, log, retention và xóa.
- **Security/Privacy** tham vấn hoặc phê duyệt kiểm soát theo chính sách tổ chức.
- **Bên nhận** sử dụng và bảo vệ dữ liệu trong phạm vi nghĩa vụ được áp dụng.

Một nhà cung cấp dịch vụ có thể vận hành hạ tầng nhận dữ liệu, nhưng tổ chức gửi vẫn cần đầu mối chịu trách nhiệm cho việc chia sẻ, kiểm soát và theo dõi yêu cầu xử lý sau đó.

## 6. Xác định ranh giới tin cậy

Điểm chia sẻ có thể đi qua nhiều loại ranh giới:

1. **Ranh giới danh tính:** từ một service account sang tài khoản hoặc vai trò khác.
2. **Ranh giới dịch vụ:** từ dịch vụ quản lý dữ liệu sang consumer với quyền và lỗi riêng.
3. **Ranh giới môi trường:** production, analytics, staging, dev hoặc test.
4. **Ranh giới mạng:** từ mạng riêng ra môi trường public hoặc kết nối đối tác.
5. **Ranh giới tổ chức:** chuyển dữ liệu sang nhà cung cấp hoặc bên xử lý khác.
6. **Ranh giới địa lý/pháp lý:** chuyển lưu trữ hoặc xử lý sang khu vực có quy định áp dụng khác.
7. **Ranh giới mục đích:** dùng dữ liệu thu thập để giao hàng cho một mục đích mới như quảng cáo.

Một kênh truyền đã dùng TLS chỉ giải quyết một phần bảo vệ trên đường truyền. Bên nhận vẫn có thể lưu bản sao, cấp quyền rộng hoặc chuyển tiếp dữ liệu. Do đó, **không hạ nhãn phân loại chỉ vì có mã hóa, masking giao diện hoặc kết nối nội bộ**.

### 6.1. Kiểm tra tác động C, I, A

- **Confidentiality (C):** nếu dữ liệu bị đọc ngoài phạm vi, ai bị ảnh hưởng, quy mô bao nhiêu và có thể liên kết với nguồn khác không?
- **Integrity (I):** nếu payload bị sửa sai, việc giao hàng, thanh toán, báo cáo hay quyết định của hệ thống bị ảnh hưởng thế nào?
- **Availability (A):** nếu bên nhận không thể truy cập dữ liệu đúng thời điểm, dịch vụ có bị gián đoạn nghiêm trọng không?

Ví dụ, dữ liệu báo giá đã công khai có C thấp nhưng có thể có I cao vì thay đổi giá ngoài thẩm quyền gây thiệt hại. Một bảng tổng hợp chứa nhóm quá nhỏ cũng có thể làm lộ thông tin cá nhân khi kết hợp dữ liệu phụ.

Đánh giá tác động là **mức độ hậu quả**, khác với xác suất xảy ra sự cố. Một điểm được bảo vệ tốt vẫn có thể mang tác động cao nếu cơ chế bảo vệ thất bại.

## 7. Tối thiểu hóa tại điểm chia sẻ

Tối thiểu hóa được thực hiện bằng cách giới hạn **đúng dữ liệu phục vụ đúng tác vụ**, không đơn giản là che tên hoặc cắt bớt một số cột.

Cần xem xét sáu chiều:

- **Trường:** chỉ thuộc tính thật sự cần.
- **Bản ghi:** chỉ đơn, khách, tenant, hồ sơ được phép xử lý.
- **Độ chi tiết:** dùng tổng hợp hoặc khoảng thay cho chi tiết khi phù hợp.
- **Số lượng/tần suất:** không gửi cả bảng mỗi ngày nếu chỉ cần sự kiện thay đổi.
- **Thời hạn:** bên nhận được lưu bao lâu theo mục đích và nghĩa vụ thực tế.
- **Khả năng liên kết:** mã tham chiếu có thể nhận diện cá nhân nếu bên nhận có bảng ánh xạ.

Ví dụ, dịch vụ thông báo trạng thái đơn có thể chỉ cần mã đơn, trạng thái và kênh liên lạc được phê duyệt; dịch vụ phân tích xu hướng đơn có thể chỉ cần số lượng theo ngày và nhóm sản phẩm. Không nên gửi nguyên hồ sơ khách hàng vào cả hai vì thuận tiện dùng chung một entity.

### 7.1. Một ví dụ giảm trường

| Trường dữ liệu nguồn | Đối tác giao hàng có cần? | Quy tắc minh họa |
|---|---|---|
| Mã vận đơn | Có | Truyền mã tham chiếu theo đơn |
| Tên người nhận | Có thể cần | Chỉ truyền khi cần xác nhận giao nhận |
| Số điện thoại | Có thể cần | Truyền trong phạm vi xử lý đơn; cân nhắc số trung gian nếu khả thi |
| Địa chỉ giao | Cần | Chỉ cho đơn được phân công |
| Email marketing | Không | Loại khỏi payload |
| Ngày sinh | Không | Loại khỏi payload |
| Lịch sử mua hàng | Không | Loại khỏi payload |
| Session token | Không | Tuyệt đối không đưa vào payload |
| Ghi chú tự do | Có thể chứa thông tin dư | Giảm hoặc lọc, cấu trúc lại nếu cần |

Nếu bên nhận chỉ cần trạng thái vận đơn sau khi giao thành công, không nên tiếp tục truyền số điện thoại và địa chỉ.

### 7.2. Biến đổi dữ liệu trước khi chia sẻ

**Masking/redaction** che hoặc bỏ một phần giá trị khi bên nhận không cần toàn bộ. Nên thực hiện trước ranh giới chia sẻ; che ở UI không ngăn API trả dữ liệu gốc.

**Pseudonymization** thay định danh bằng mã có thể liên kết lại; có thể giảm phơi lộ nhưng không tự động làm dữ liệu vô danh.

**Aggregation** giảm độ chi tiết; vẫn phải kiểm tra khả năng suy ngược khi nhóm quá nhỏ hoặc có dữ liệu phụ.

**Anonymization** đòi hỏi đánh giá khả năng tái nhận diện trong ngữ cảnh thực tế; chỉ điều chỉnh nhãn và quyền sử dụng đầu ra khi có cơ sở kiểm chứng.

Dù đã biến đổi, **mục đích chia sẻ, người nhận và thời hạn giữ vẫn phải rõ ràng**.

## 8. Vẽ data map thể hiện từng điểm chia sẻ

Giả sử hệ thống bán hàng có các đường ra sau:

~~~mermaid
flowchart LR
    O["Dịch vụ đơn hàng / DB\nPII liên hệ giao hàng"] -->|SP-01: API hỗ trợ\ntrường theo tác vụ| S["Dịch vụ hỗ trợ"]
    O -->|SP-02: API giao vận\ntrường được duyệt| P["Đối tác vận chuyển"]
    O -->|SP-03: ETL lọc trường| W["Kho phân tích"]
    O -->|SP-04: Event mã đơn| B["Message broker"]
    B -->|SP-05: Consumer| N["Dịch vụ thông báo"]
    O -->|SP-06: Backup mã hóa| K["Kho sao lưu"]
    S -->|SP-07: Audit đã giảm dữ liệu| L["Hệ thống log"]
    W -->|SP-08: Báo cáo tổng hợp| D["Dashboard"]
~~~

Mỗi **SP** là một điểm cần mô tả chi tiết, bao gồm phạm vi trường, người nhận và nghĩa vụ lưu giữ. Một API nội bộ và một API đối tác không thể dùng chung kết luận bảo vệ nếu quyền và mục đích khác nhau.

Sơ đồ nên hiển thị:

1. Nút nguồn, nút nhận và các hệ thống trung gian quan trọng.
2. Mũi tên có hướng, ID ổn định và loại dữ liệu được truyền.
3. Ranh giới production/test, nội bộ/bên ngoài hoặc vùng quyền khác nhau.
4. Bản sao và đường dùng tiếp nếu có ảnh hưởng đến classification/retention.
5. Đường liên kết từ ID điểm chia sẻ tới metadata đầy đủ.

Với hệ thống lớn, có thể dùng một sơ đồ tổng quan và nhiều sơ đồ chi tiết theo tài sản hoặc luồng nghiệp vụ. Giữ ID và quan hệ nguồn–đích nhất quán.

## 9. Quy trình đánh giá và phê duyệt điểm chia sẻ

Điểm chia sẻ mới hoặc thay đổi phạm vi lớn cần trải qua quá trình xác định và duyệt theo thẩm quyền.

~~~mermaid
flowchart TD
    A["Yêu cầu chia sẻ mới hoặc thay đổi"] --> B["Xác định nguồn, bên nhận, mục đích"]
    B --> C["Đối chiếu inventory, nhãn và tác động"]
    C --> D["Giảm trường, hàng, tần suất, thời gian giữ"]
    D --> E["Đánh giá ranh giới, quyền và nghĩa vụ"]
    E --> F{"Được phê duyệt?"}
    F -->|Không| G["Sửa yêu cầu hoặc dừng"]
    G --> B
    F -->|Có| H["Triển khai kiểm soát tại điểm chia sẻ"]
    H --> I["Kiểm thử quyền, payload, log, xóa"]
    I --> J["Ghi ID, evidence và review date trong data map"]
    J --> K["Giám sát và rà soát khi có thay đổi"]
~~~

Một yêu cầu có thể thiếu thông tin nếu chỉ viết “chia sẻ cho đối tác để phục vụ nghiệp vụ”. Cần nêu **đối tác cụ thể, tập dữ liệu, trường, phạm vi bản ghi, điều kiện truy cập, mục đích, kênh truyền, tần suất, retention và cơ chế thu hồi**.

Quyền quyết định mục đích và phạm vi thường thuộc Data owner hoặc người có thẩm quyền; custodian hiện thực hóa kỹ thuật. Security/Privacy có thể cần tham vấn hoặc phê duyệt tùy chính sách và nghĩa vụ áp dụng. Không dùng quyền quản trị API làm căn cứ tự cho phép chia sẻ.

### 9.1. Trách nhiệm minh họa

| Hoạt động | Data owner | Data steward | Data custodian | Security/Privacy |
|---|---|---|---|---|
| Đề xuất mục đích, phạm vi | A/R | C | C | C |
| Ghi và đối chiếu metadata | A | R | R phần hệ thống | C |
| Đánh giá nhãn dữ liệu | A | R | C | C |
| Thiết kế quyền, mã hóa, masking, log | C | C | R | A/C theo quy trình |
| Phê duyệt mở điểm chia sẻ | A theo thẩm quyền | C | C | C hoặc đồng phê duyệt |
| Triển khai và kiểm chứng | I | C | A/R kỹ thuật | C |
| Rà soát/đóng điểm | A | R catalog | R kỹ thuật | C |

Bảng chỉ minh họa, cần điều chỉnh theo phân công thực tế. Khi bên nhận nằm ngoài tổ chức, các trách nhiệm giữ, dùng, xóa, thông báo sự cố và chuyển tiếp phải được làm rõ theo thỏa thuận và yêu cầu áp dụng.

## 10. Các biện pháp kiểm soát kỹ thuật tại điểm chia sẻ

### 10.1. Xác thực và phân quyền

**Authentication** xác minh ai đang truy cập; **authorization** quyết định người đó được thao tác gì và trên bản ghi nào.

Điểm chia sẻ cần kiểm tra:

- Mỗi client/bên nhận có danh tính riêng, có thể thu hồi độc lập.
- Quyền được giới hạn theo scope, operation, tenant, đơn hoặc đối tượng khi cần.
- Quyền đọc một bản ghi khác với quyền tìm kiếm hoặc tải hàng loạt.
- Kiểm tra quyền diễn ra ở server, không dựa vào giá trị client tự nhập.
- Token, chứng thực và mật khẩu không được xuất hiện trong URL, log, file export hoặc tài liệu data map.
- Có quy trình rà soát đặc quyền và tài khoản dịch vụ không còn dùng.

Ví dụ, client giao vận A không được lấy đơn thuộc đối tác B chỉ bằng cách thay mã đơn trong URL.

### 10.2. Kênh và lưu trữ ở đích

- Bảo vệ truyền tải bằng giao thức được phê duyệt như HTTPS/TLS, thêm xác thực lẫn nhau khi phù hợp.
- Giới hạn endpoint, danh tính máy chủ và môi trường được phép kết nối.
- Kiểm soát mã hóa tại nơi lưu, quyền giải mã, khóa và quyền export của bên nhận.
- Làm rõ vùng lưu, backup, log và hệ thống downstream.
- Với file, bảo vệ cả giai đoạn tạo, truyền, lưu tạm, tải về và hết hạn.

**TLS không thể thay cho phân quyền tại đích:** file đã được tải xuống hoặc phản hồi API đã được lưu lại vẫn cần được quản lý trong vòng đời riêng.

### 10.3. Allowlist và kiểm thử schema

Ưu tiên schema đầu ra riêng cho từng mục đích hoặc nhóm bên nhận. Tạo payload từ danh sách trường được duyệt thay vì tự serialize toàn bộ entity nội bộ.

Cần kiểm thử:

- Thêm cột nhạy cảm vào database không làm tự xuất hiện trong response.
- API không trả dữ liệu tenant khác hoặc bản ghi ngoài quyền.
- Header, error, trace và log không vô tình chứa payload/secret.
- Limit, phân trang và quyền export không bị bỏ qua qua endpoint quản trị.
- Đường truy cập dự phòng không bỏ qua chính sách.

### 10.4. Audit vừa đủ

Audit nên ghi **ai, khi nào, điểm nào, yêu cầu gì, phạm vi nào, chính sách phiên bản nào và kết quả ra sao**, tránh lưu nguyên nội dung nhạy cảm.

~~~text
sharing_point=SP-DELIVERY-02
client_ref=partner_delivery_service
operation=create_shipment
shipment_ref=SHIP-2048
policy_version=3
decision=allowed
result=accepted
~~~

Mã tham chiếu có thể liên kết tới cá nhân và vẫn cần được phân loại, phân quyền, có retention. Không ghi số điện thoại, địa chỉ đầy đủ hoặc token chỉ để tiện debug.

## 11. Đặc điểm riêng của từng kênh chia sẻ

### 11.1. API đồng bộ

Điểm chia sẻ là endpoint/operation và chính sách client được truy cập. Ngoài xác thực và phân quyền, cần giới hạn bản ghi, trường, tần suất và kích thước kết quả. Đánh giá việc cache response ở client hoặc tại gateway.

Một payload đã giảm trường:

~~~json
{
  "shipment_ref": "SHIP-2048",
  "recipient_name": "Nguyen A",
  "recipient_phone": "09xxxxxxxx",
  "shipping_address": "[dia chi giao hang]"
}
~~~

Đây là dữ liệu giả để minh họa. Nếu người giao hàng thật sự cần số điện thoại đầy đủ, phải ghi mục đích, giới hạn quyền và thời gian sử dụng phù hợp. Masking không nên cản trở tác vụ hợp lệ; thay vào đó cần giới hạn ai nhận giá trị đầy đủ.

### 11.2. Event bus và queue

Một thông điệp có thể tồn tại lâu, được đọc bởi nhiều subscriber hoặc replay sau sự cố. Cần ghi nguồn publish, schema, danh sách consumer, quyền subscribe, thời hạn của topic, DLQ và các bản sao.

Với sự kiện đơn đã giao, có thể phát mã đơn, thời gian và trạng thái thay vì toàn bộ hồ sơ khách hàng. Nếu consumer cần thêm dữ liệu, truy xuất theo quyền ở một điểm riêng.

### 11.3. ETL, data warehouse và BI

Pipeline có thể chuyển nhiều bản ghi, làm tăng tác động do tích lũy và kết hợp dữ liệu. Cần kiểm tra biến đổi **trước khi chia sẻ**, danh sách trường, tần suất và thời hạn giữ trong kho phân tích.

Nếu báo cáo chỉ cần số đơn theo ngày và nhóm sản phẩm, nên tính kết quả tổng hợp trước khi chuyển. Khi công bố dashboard, đánh giá lại khả năng suy ngược cá nhân từ những nhóm quá nhỏ.

### 11.4. File export và thao tác của con người

Một file CSV có thể được lưu trên máy cá nhân, thư mục chia sẻ hoặc gửi qua ứng dụng liên lạc. Điểm xuất file cần ghi quyền tải, trường được xuất, giới hạn hàng, người nhận, nơi lưu dự kiến và hạn xử lý.

Cần phân biệt quyền **xem trên giao diện** với quyền **tải toàn bộ dữ liệu**. Việc đăng nhập hợp lệ không mặc nhiên cấp quyền xuất hàng loạt.

### 11.5. Log, trace và SDK quan sát

Gửi request/response body vào log hoặc công cụ giám sát cũng là chia sẻ, đặc biệt nếu nền tảng thuộc nhà cung cấp khác. Cần lọc tại nguồn; không ghi mật khẩu, session token, thông tin liên hệ hoặc payload cá nhân không cần thiết.

Nếu đã ghi nhầm, cần xem log là một kho chứa dữ liệu nhạy cảm, phân loại lại theo nội dung thực tế, giới hạn truy cập và xử lý phạm vi bị ảnh hưởng.

### 11.6. Backup, snapshot và dev/test

Bản backup có thể chứa dữ liệu như nguồn, dù đã mã hóa. Cần ghi điểm sao chép, vùng lưu, người giữ khóa, quyền restore, chu kỳ quay vòng và kiểm chứng dữ liệu đã xóa không tái xuất hiện.

Sao chép production sang test là điểm chia sẻ qua ranh giới môi trường. Ưu tiên dữ liệu giả lập hoặc dữ liệu đã biến đổi và đánh giá. Nếu thật sự cần dữ liệu sản xuất theo ngoại lệ, phải áp kiểm soát tương xứng và có hạn xóa, bao gồm cả snapshot, log và file export.

## 12. Ví dụ hoàn chỉnh: gửi dữ liệu cho đối tác giao hàng

Giả sử một nền tảng bán hàng dùng thông tin đơn để tạo vận đơn. Chủ sở hữu nghiệp vụ xác định mục đích: **chuyển những thông tin cần để giao đúng đơn trong thời gian thực hiện dịch vụ**.

### 12.1. Thiết kế sai: gửi toàn bộ khách hàng

~~~json
{
  "order_ref": "ORD-2048",
  "customer": {
    "name": "Nguyen A",
    "phone": "09xxxxxxxx",
    "shipping_address": "[dia chi]",
    "email": "example@example.invalid",
    "birth_date": "1990-01-01",
    "purchase_history": ["ORD-1001", "ORD-1002"],
    "marketing_preferences": {"email_opt_in": true}
  },
  "session_token": "[khong duoc chia se]"
}
~~~

Payload có ngày sinh, lịch sử mua, sở thích tiếp thị và token phiên không phục vụ giao hàng. Mã hóa đường truyền không giải quyết việc dữ liệu dư đã tới đối tác.

### 12.2. Thiết kế theo trường tối thiểu

~~~json
{
  "shipment_ref": "SHIP-2048",
  "recipient_name": "Nguyen A",
  "recipient_phone": "09xxxxxxxx",
  "shipping_address": "[dia chi giao hang]",
  "delivery_instruction": "[huong dan da loc neu can]"
}
~~~

Những quyết định phải ghi trong data map:

1. Chỉ gửi khi đơn được giao cho đúng đối tác và vẫn trong trạng thái hợp lệ.
2. Xác thực đối tác bằng danh tính riêng và giới hạn quyền theo vận đơn.
3. Áp danh sách trường được duyệt, loại dữ liệu marketing, lịch sử và secrets.
4. Cấu hình API/kênh được bảo vệ; audit metadata thay vì ghi payload.
5. Xác định bên nhận có thể lưu bản nào và trong bao lâu theo căn cứ được duyệt.
6. Làm rõ đối tác có chuyển dữ liệu cho đơn vị giao phụ hoặc SaaS khác không.
7. Xác định quy trình sửa thông tin, hủy đơn, dừng chia sẻ và xóa tại đích.
8. Kiểm thử quyền, log, file xuất, backup và dữ liệu test.
9. Rà soát khi thêm trường, đối tác, mục đích, vùng lưu hoặc thay đổi retention.

Một bảng quyết định rút gọn:

| Thuộc tính | Ví dụ |
|---|---|
| Sharing point | SP-DELIVERY-02 |
| Nguồn | Thông tin liên hệ giao hàng của đơn hợp lệ |
| Đích | Dịch vụ giao nhận đã được phê duyệt |
| Mục đích | Tạo và thực hiện vận đơn |
| Ranh giới | Production nội bộ → hệ thống bên ngoài |
| Phạm vi | Chỉ đơn được phân công; trường giao nhận cần thiết |
| Nhãn | Mật theo mô hình minh họa, đánh giá C/I/A riêng |
| Kiểm soát | Quyền theo đối tác/đơn, kênh bảo vệ, giới hạn export |
| Retention | Theo chính sách và nghĩa vụ được xác minh tại bên nhận |
| Xóa/thu hồi | Có yêu cầu xử lý và cách theo dõi kết quả |
| Rà soát | Khi đổi schema, đối tác, mục đích, kênh hoặc hạn lưu |

## 13. Mẫu metadata cho một điểm chia sẻ

Ví dụ YAML sau **chỉ minh họa record trong data catalog/data map**. Đây không phải cấu trúc file YAML bài học hay tiêu chuẩn bắt buộc. Các mức tác động T0–T3 và tên đơn vị là giả định để luyện tập.

~~~yaml
sharing_point_id: SP-DELIVERY-02
name: outbound_shipment_creation
status: approved
source:
  asset_id: orders.delivery_contact
  system: order_service
  environment: production
  owner: order_business
  custodian: order_platform
destination:
  type: approved_external_processor
  system: delivery_partner_api
  contact_role: integration_operations
channel:
  type: outbound_https_api
  direction: push
  operation: create_shipment
  trust_boundary: internal_to_external
purpose:
  id: fulfill_customer_delivery
  approval_reference: governance_record
data_scope:
  row_filter: assigned_active_shipments_only
  fields_allowlist:
    - shipment_ref
    - recipient_name
    - recipient_phone
    - shipping_address
    - approved_delivery_instruction
  excluded_fields:
    - date_of_birth
    - purchase_history
    - marketing_preferences
    - session_token
classification:
  confidentiality: T2
  integrity: T2
  availability: T1
  label: T2
  scheme: illustrative_only
controls:
  authentication: dedicated_client_identity
  authorization: partner_and_shipment_scope
  transport: approved_encrypted_channel
  bulk_export: separately_approved
  audit: references_only
  monitoring: unusual_access_and_volume
lifecycle:
  destination_retention: separately_approved_policy
  deletion_scope:
    - destination_primary_store
    - logs_if_containing_personal_data
    - downstream_processors
    - backups_under_rotation_policy
  confirm_delete_or_restrict: required
governance:
  review_triggers:
    - purpose_change
    - schema_change
    - recipient_change
    - classification_change
    - retention_change
  evidence_reference: controlled_governance_record
~~~

Nội dung ví dụ yêu cầu **kiểm tra thực tế**. Một trường khai báo rằng đã hạn chế bulk export không chứng minh hệ thống đã chặn export; phải kiểm tra cấu hình, hành vi và quyền truy cập.

Không lưu credential, token hoặc dữ liệu khách hàng thực vào record metadata. Có thể dùng ID tham chiếu tới kho bí mật hoặc bằng chứng có phân quyền.

## 14. Ví dụ kiểm soát trường và quyền ở nguồn

Một truy vấn chỉ chọn các trường phục vụ vận chuyển:

~~~sql
-- Ví dụ học tập: caller phải được xác thực và có quyền đối với vận đơn.
-- :partner_id phải lấy từ danh tính đã xác thực, không tin client tự khai.
SELECT
    shipment_ref,
    recipient_name,
    recipient_phone,
    shipping_address
FROM approved_delivery_shipment_view
WHERE shipment_ref = :shipment_ref
  AND assigned_partner_id = :partner_id
  AND shipment_status IN ('READY_FOR_DELIVERY', 'IN_TRANSIT');
~~~

Trong ứng dụng thật còn cần kiểm tra tenant, scope, quyền tìm kiếm, kích thước response, lỗi và những kênh truy cập khác. Quan trọng là **các trường được phép phải được xác định trước**, không tự serialize mọi trường trong entity nguồn.

Pseudocode tối giản:

~~~text
function shareShipment(clientIdentity, shipmentRef):
    policy = loadApprovedSharingPolicy("SP-DELIVERY-02")
    assert policy.isActive()
    assert clientIdentity.isAuthorizedFor(shipmentRef, policy)

    data = loadAllowlistedFields(shipmentRef, policy)
    assert data.matchesApprovedPurpose()

    payload = validateAndMinimize(data, policy)
    response = sendOverApprovedChannel(clientIdentity, payload)

    recordAuditMetadata(
        sharingPointId = policy.id,
        clientRef = clientIdentity.reference,
        shipmentRef = shipmentRef,
        policyVersion = policy.version,
        result = response.status
    )
    return response
~~~

Khi triển khai thực tế phải xử lý retry, idempotency, lỗi tạm thời, giới hạn tốc độ, quyền theo bản ghi, lệnh hủy/thu hồi, log của middleware và việc không lặp thông tin nhạy cảm trong thông báo lỗi.

### 14.1. Các kiểm thử quan trọng

- Đối tác A không đọc được vận đơn của đối tác B dù biết mã vận đơn.
- Token đã thu hồi không truy cập được bất kỳ operation thuộc điểm chia sẻ.
- Thêm một trường vào model nguồn không làm tự xuất hiện ở payload đích.
- API, log, trace, queue và thông báo lỗi không ghi secrets hoặc dữ liệu dư.
- Quyền xem một vận đơn không đồng nghĩa quyền export hàng nghìn vận đơn.
- Trường không được duyệt luôn bị loại, kể cả khi có null hoặc nested object mới.
- Khi dừng điểm chia sẻ, các job gửi dữ liệu mới bị vô hiệu hóa.
- Yêu cầu xóa có thể theo dõi đến từng hệ thống nhận có liên quan.

## 15. Retention và xóa sau khi chia sẻ

**Xóa dữ liệu ở nguồn không đồng nghĩa đã xóa ở đích.** Một file, message, bản sao CRM, kho phân tích hoặc backup có thể vẫn chứa dữ liệu ngay cả khi database nguồn đã xóa.

Tại từng điểm chia sẻ cần trả lời:

- Bên nhận dùng dữ liệu theo mục đích nào và có căn cứ giữ lại khác không?
- Hạn giữ tính từ sự kiện gì, có khác thời hạn tại nguồn không?
- Dữ liệu còn ở đâu: primary store, cache, index, log, export, backup hay bên nhận tiếp theo?
- Khi sửa dữ liệu sai, đích cập nhật thế nào để bảo đảm tính toàn vẹn?
- Khi có yêu cầu xóa hợp lệ, bên nào gửi, nhận, thực hiện và xác nhận?
- Có ngoại lệ giữ lại/hold nào được phê duyệt và phạm vi cụ thể là gì?
- Restore hoặc replay có thể tái tạo dữ liệu đã xóa không?

~~~mermaid
sequenceDiagram
    participant O as Đầu mối yêu cầu/owner
    participant S as Custodian nguồn
    participant R as Custodian đích
    participant C as Catalog/tracking
    O->>S: Yêu cầu xử lý được duyệt
    S->>S: Kiểm tra retention và hold hợp lệ
    S->>C: Xác định điểm chia sẻ và hệ thống nhận
    S->>S: Xóa hoặc hạn chế ở nguồn
    S->>R: Gửi yêu cầu xử lý đến đích
    R->>R: Xử lý bản chính và bản sao trong phạm vi
    R-->>S: Kết quả, mã xác nhận và ngoại lệ
    S->>C: Ghi trạng thái từng đích
    S-->>O: Trả kết quả và phần còn cần xử lý
~~~

Cần có cơ chế retry và idempotency, tức chạy lại lệnh không tạo hiệu ứng sai. Bằng chứng xóa nên giữ mã tham chiếu, phạm vi, policy version và kết quả cần thiết, không sao chép lại payload đã xóa.

### 15.1. Backup và xóa sau restore

Backup bất biến có thể không cho phép xóa một bản ghi riêng. Trong trường hợp đó, cần xác định lịch hết hạn, quyền truy cập, kiểm soát sử dụng và cách **tái áp yêu cầu xóa sau restore**. Cách xử lý phải tương thích nghĩa vụ thực tế, không mặc định mọi backup đều được miễn xóa.

Mã hóa backup bảo vệ tính bí mật; chưa tự chứng minh dữ liệu đã được tiêu hủy. Nếu định dùng hủy khóa như biện pháp xóa, cần kiểm tra bản sao khóa và khả năng phục hồi.

### 15.2. Đóng điểm chia sẻ

Thu hồi token hoặc tắt webhook chủ yếu **ngăn chia sẻ tiếp theo**, không xóa những dữ liệu đã chuyển. Quy trình đóng điểm nên:

1. Dừng API, job, topic subscription hoặc quyền download tương ứng.
2. Kiểm tra và thu hồi credential/quyền của bên nhận không còn hợp lệ.
3. Liệt kê dữ liệu và bản sao đã chuyển theo phạm vi có thể truy vết.
4. Yêu cầu xử lý/xóa ở đích và các downstream thuộc trách nhiệm áp dụng.
5. Ghi ngoại lệ, thời hạn backup và xác nhận kỹ thuật.
6. Đổi trạng thái điểm chia sẻ thành ngừng hoạt động cùng ngày hiệu lực và bằng chứng.

## 16. Rà soát điểm chia sẻ khi hệ thống thay đổi

Data map cần phản ánh hoạt động hiện tại. Các thay đổi sau nên kích hoạt đánh giá lại:

| Thay đổi | Điều cần kiểm tra |
|---|---|
| Thêm trường dữ liệu | Trường mới có tự xuất sang đích, có tăng tác động không? |
| Thêm consumer/đối tác | Có mục đích, quyền, kênh và retention riêng chưa? |
| Mở quyền export | Có tăng khả năng truy xuất hàng loạt không? |
| Đổi mục đích sử dụng | Mục đích mới có được chấp thuận, có thể giảm dữ liệu không? |
| Đổi môi trường/vùng lưu | Có ranh giới mới, bản sao mới hoặc nghĩa vụ áp dụng không? |
| Tăng quy mô/tần suất | Dữ liệu tích lũy có khiến mức tác động thay đổi không? |
| Đổi chính sách retention | Có cần sửa đích và cơ chế xóa/downstream không? |
| Thêm SDK hoặc SaaS | Có payload/log chuyển tới hệ thống mới không? |
| Phát hiện dữ liệu lộ qua log | Phải xử lý kho phụ và kiểm soát nguồn log thế nào? |
| Dừng tích hợp | Dữ liệu đã gửi được thu hồi, hạn chế và xóa ở đâu? |

Khi API schema hoặc hợp đồng xử lý dữ liệu thay đổi, nên đồng thời kiểm tra **cấu hình kỹ thuật, metadata data map, nhãn phân loại và chính sách retention**. Không chỉ cập nhật hình vẽ mà bỏ qua hệ thống thật.

### 16.1. Chỉ số giúp phát hiện khoảng trống

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ điểm chia sẻ có bên nhận và owner xác định | Đo mức rõ ràng trách nhiệm |
| Tỷ lệ có purpose, classification và field allowlist | Đo khả năng giới hạn dữ liệu |
| Số điểm không rõ retention ở đích | Phát hiện tồn tại dữ liệu ngoài vòng đời |
| Số điểm có quyền export quá rộng | Ưu tiên kiểm soát truy cập |
| Chênh lệch schema thực tế với schema được duyệt | Phát hiện dữ liệu dư |
| Kết quả xóa theo từng đích | Xác minh khả năng xử lý downstream |
| Kết quả thu hồi credential và quyền | Phát hiện quyền còn hoạt động sau khi đóng |
| Tỷ lệ điểm được rà soát sau thay đổi | Giảm sai lệch giữa data map và hệ thống |

Không nên chỉ đếm số mũi tên đã vẽ. Một điểm chia sẻ có metadata và sơ đồ hoàn chỉnh nhưng thiếu kiểm soát thực tế vẫn cần được xử lý.

## 17. Những lỗi phổ biến

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ ghi hệ thống nguồn–đích | Không biết mục đích, phạm vi dữ liệu, người nhận | Gắn ID và metadata cho điểm chia sẻ |
| Coi mọi chia sẻ nội bộ là hợp lệ | Quyền dịch vụ nhận có thể rộng hơn nhu cầu | Phân quyền theo tác vụ, resource và client |
| Gửi cả entity vì dễ triển khai | Trường mới tự lộ; payload dư đến đích | Allowlist trường và schema đầu ra riêng |
| Chỉ masking trong UI | API, log hoặc export vẫn chứa giá trị gốc | Giảm dữ liệu trước ranh giới thật sự |
| Nhiều đối tác dùng chung credential | Không thu hồi hoặc theo dõi riêng | Danh tính và quyền theo bên nhận |
| Bỏ qua event replay/DLQ | Dữ liệu cũ tồn tại hoặc đến consumer ngoài dự kiến | Ghi subscriber, retention và quyền đọc |
| Không kiểm kê file export | Dữ liệu thoát khỏi hệ thống có TTL | Ghi điểm tải và đầu mối quản lý bản sao |
| Cho rằng dữ liệu tổng hợp luôn công khai | Có thể suy ngược cá nhân từ nhóm nhỏ | Đánh giá lại tập dữ liệu đầu ra |
| Coi mã giả là dữ liệu vô danh | Vẫn có khả năng liên kết lại | Xét bảng ánh xạ, nguồn phụ và ngữ cảnh |
| Xóa nguồn là hoàn tất yêu cầu | SaaS, backup, cache vẫn giữ dữ liệu | Theo dõi xử lý và xác nhận ở từng đích |
| Tắt API là đã đóng chia sẻ | Dữ liệu cũ ở đích không được xử lý | Kiểm kê bản đã chuyển và quy trình chấm dứt |
| Không sửa data map khi thêm trường | Schema thực tế khác chính sách | Gắn review vào thay đổi và kiểm thử |
| Lưu token trong catalog | Catalog trở thành nguồn lộ bí mật | Chỉ lưu metadata và tham chiếu có kiểm soát |

## 18. Tình huống luyện tập

### Tình huống A — Topic dùng chung

Ba consumer nhận sự kiện cập nhật đơn. Một consumer chỉ cần trạng thái, một consumer tính tổng số đơn, một consumer gửi thông báo; event lại chứa toàn bộ thông tin liên hệ và địa chỉ.

**Câu hỏi:** điểm chia sẻ nào cần rà soát, và nên giảm payload thế nào?

**Gợi ý:** Xem quyền publish và quan hệ với từng consumer theo mục đích. Có thể phát mã đơn, trạng thái và thời điểm; consumer có nhu cầu hợp lệ sẽ lấy trường khác qua API được phân quyền. Kiểm tra retention, replay, DLQ và log.

### Tình huống B — Đối tác muốn giữ dữ liệu vô thời hạn

Đối tác giao hàng muốn nhận lịch sử mua hàng để “tối ưu vận chuyển” và lưu không giới hạn.

**Câu hỏi:** có thể phê duyệt ngay không?

**Gợi ý:** Chưa. Cần làm rõ mục đích, nhu cầu từng trường, phạm vi, căn cứ, thời hạn, quyền chuyển tiếp và khả năng xóa. Lịch sử mua hàng có thể không cần cho vận chuyển. Không dùng nhãn dữ liệu để tự đặt thời hạn hoặc phê duyệt mục đích mới.

### Tình huống C — Báo cáo công khai

Dashboard công bố số đơn theo quận và nhóm tuổi; một nhóm chỉ có một khách hàng. Người phát triển cho rằng không có tên nên đã an toàn.

**Câu hỏi:** điểm chia sẻ là gì và cần đánh giá điều gì?

**Gợi ý:** Dashboard và API export là điểm chia sẻ. Kiểm tra khả năng suy ngược, nhóm nhỏ, dữ liệu phụ, quyền công bố và tính toàn vẹn. Có thể gộp nhóm hoặc loại ô quá nhỏ trước khi phát hành.

### Tình huống D — Ngừng SaaS nhưng bản sao còn lại

Tổ chức thu hồi token của một SaaS hỗ trợ khách hàng nhưng phía SaaS vẫn lưu file đính kèm, log và backup cũ.

**Câu hỏi:** điểm chia sẻ đã đóng hoàn toàn chưa?

**Gợi ý:** Chưa. Thu hồi token mới ngăn kết nối mới. Cần đối chiếu dữ liệu cũ, xác định nghĩa vụ và thời hạn ở đích, yêu cầu xóa/hạn chế, nhận xác nhận và ghi ngoại lệ phù hợp cho backup.

### Tình huống E — Sao chép production sang test

Một job đêm chuyển toàn bộ khách hàng sang test. Test dùng account chung và ghi request body vào log.

**Câu hỏi:** các điểm chia sẻ và biện pháp ưu tiên là gì?

**Gợi ý:** Production → test, test → log, snapshot và export là các quan hệ cần kiểm kê. Ưu tiên dữ liệu giả lập, bỏ trường không cần, giới hạn account, kiểm soát log, đặt hạn xóa và kiểm tra bản sao.

### Tình huống F — Thêm trường vào API không chủ ý

API dùng serializer tự động. Khi entity bổ sung số giấy tờ định danh, trường này xuất hiện trong response của đối tác.

**Câu hỏi:** lỗi thuộc lớp nào?

**Gợi ý:** Thiếu allowlist/schema đầu ra, thiếu review thay đổi dữ liệu và kiểm thử regression. Cần xử lý dữ liệu đã chuyển theo quy trình, sửa API, rà soát classification, cập nhật data map và tăng kiểm tra.

## 19. Checklist điểm chia sẻ

- [ ] Có ID, tên, trạng thái và vị trí rõ trên data map.
- [ ] Xác định được tài sản nguồn, bên nhận và các hệ thống trung gian quan trọng.
- [ ] Có Data owner, custodian nguồn, đầu mối/custodian đích và người duyệt.
- [ ] Có mục đích được xác định, phạm vi sử dụng và bên nhận được phép.
- [ ] Có allowlist trường, lọc bản ghi, tần suất và phép biến đổi phù hợp.
- [ ] Đánh giá classification và tác động C/I/A theo bối cảnh.
- [ ] Ghi ranh giới dịch vụ, môi trường, tổ chức, vùng lưu hoặc mục đích khi liên quan.
- [ ] Xác thực và phân quyền ở server; hạn chế truy cập hàng loạt.
- [ ] Bảo vệ kênh truyền, lưu trữ và thông tin xác thực.
- [ ] Log, error, trace và file export không chứa trường nhạy cảm ngoài nhu cầu.
- [ ] Có retention ở nguồn và đích, xác định trigger, trách nhiệm và bản sao.
- [ ] Có quy trình thu hồi quyền, xử lý yêu cầu xóa và xác nhận từ downstream.
- [ ] Có phương án xử lý hold, backup, restore và retry.
- [ ] Có kiểm thử payload, quyền, schema thay đổi và hành vi thu hồi.
- [ ] Có lịch rà soát, bằng chứng thực thi và quy trình đóng điểm chia sẻ.

---

**Điểm cần ghi nhớ:** Trên data map, một **điểm chia sẻ** là nơi dữ liệu chuyển quyền tiếp cận hoặc đi sang một vùng kiểm soát khác. Mỗi điểm phải trả lời được **ai nhận, nhận để làm gì, nhận trường và bản ghi nào, qua quyền và kênh nào, lưu trong bao lâu và xử lý thế nào khi mục đích kết thúc**. Gắn các câu trả lời này với inventory, classification, minimization, masking, retention và các bản sao giúp chính sách bảo vệ dữ liệu có thể thực thi và kiểm chứng xuyên suốt vòng đời.
