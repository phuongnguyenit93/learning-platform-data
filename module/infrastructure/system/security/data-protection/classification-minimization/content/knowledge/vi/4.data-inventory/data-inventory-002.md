# Data asset trong kiểm kê dữ liệu

Một tổ chức khó bảo vệ hoặc tối thiểu hóa dữ liệu nếu không biết **mình đang có dữ liệu gì, dữ liệu nằm ở đâu, ai chịu trách nhiệm, phục vụ mục đích nào và được chia sẻ cho những ai**. Đơn vị cơ bản để trả lời những câu hỏi ấy là **data asset** (tài sản dữ liệu).

Bài học thuộc chương **Inventory dữ liệu** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Trong module này, người học xây dựng chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ tới masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử xuyên suốt vòng đời.

Sau bài học, người học có thể định nghĩa data asset; phân biệt tài sản dữ liệu với hệ thống lưu trữ và tài liệu mô tả; lựa chọn độ chi tiết kiểm kê phù hợp; lập hồ sơ tài sản có owner, phân loại, mục đích, lineage, bản sao và retention; đồng thời thiết kế quy trình duy trì inventory để các kiểm soát bảo vệ dữ liệu thực sự hoạt động.

## 1. Data asset là gì?

**Data asset** là một tập hợp hoặc đơn vị dữ liệu có thể nhận diện, quản lý và gán trách nhiệm, có giá trị hoặc vai trò đối với hoạt động của tổ chức. Tài sản dữ liệu có thể tồn tại ở dạng có cấu trúc, bán cấu trúc hoặc phi cấu trúc, trong một dịch vụ hoặc trải qua nhiều hệ thống.

Ví dụ:

- Bảng `customers` trong hệ quản trị cơ sở dữ liệu.
- Tập tin `orders_2026_10.parquet` trong object storage.
- Topic `order.events` của message broker.
- Bộ dữ liệu phân tích `monthly_revenue_summary`.
- Một tập hợp tài liệu đính kèm của hồ sơ hỗ trợ.
- Kho log chứa địa chỉ IP, user ID và đường dẫn truy cập.
- Một bản backup, snapshot hoặc bản dump dữ liệu kiểm thử.

Data asset không nhất thiết phải là một file vật lý. Một bảng, một luồng sự kiện hoặc một bộ dữ liệu logic được dựng từ nhiều nguồn đều có thể là tài sản cần quản lý. Ngược lại, một bảng lớn có những trường với độ nhạy cảm rất khác nhau đôi khi cần kiểm kê thêm ở **cấp cột/trường**.

### 1.1. Phân biệt các đối tượng dễ nhầm

| Khái niệm | Bản chất | Ví dụ |
|---|---|---|
| **Data asset** | Đơn vị dữ liệu được nhận diện và quản lý | Tập dữ liệu tài khoản khách hàng |
| **Data source** | Nơi phát sinh hoặc cung cấp dữ liệu | API đăng ký tài khoản |
| **Data store/system** | Hạ tầng hay dịch vụ lưu và xử lý dữ liệu | PostgreSQL, object storage, data warehouse |
| **Dataset** | Tập dữ liệu có phạm vi và cấu trúc xác định | Bảng `customer_profiles` |
| **Data catalog/inventory** | Danh mục metadata về các tài sản | Registry quản lý `asset_id`, owner, classification |
| **Data product** | Sản phẩm cung cấp dữ liệu cho người sử dụng với hợp đồng chất lượng và trách nhiệm | Bộ dữ liệu phân tích được phát hành cho nhóm kinh doanh |
| **Data classification** | Nhãn phản ánh độ nhạy cảm và yêu cầu xử lý | `RESTRICTED`, `PERSONAL_DATA` |

Một hệ thống có thể chứa nhiều data asset. Một data asset có thể có nhiều bản triển khai vật lý hoặc nhiều phiên bản; việc đặt tên rõ ràng và theo dõi các bản sao là cần thiết để tránh bỏ sót.

## 2. Vì sao cần nhìn dữ liệu theo từng asset?

Khi tổ chức chỉ kiểm kê theo tên ứng dụng, câu trả lời thường dừng ở “dịch vụ A chứa dữ liệu khách hàng”. Câu trả lời này chưa đủ cho kiểm soát truy cập, masking hoặc xóa dữ liệu vì trong dịch vụ A có thể đồng thời tồn tại email, trạng thái đơn hàng, token tạm, log và dữ liệu tổng hợp với nghĩa vụ xử lý khác nhau.

Định danh data asset giúp:

1. **Xác định phạm vi bảo vệ.** Biết tập dữ liệu nào có thông tin cá nhân, dữ liệu bí mật và mức độ nhạy cảm ở từng phần.
2. **Quy trách nhiệm.** Có data owner phê duyệt mục đích, chia sẻ và retention; có người vận hành xử lý tác vụ kỹ thuật.
3. **Kiểm soát mục đích.** Liên kết dữ liệu với lý do thu thập, các cách dùng được phép và người/nhóm nhận.
4. **Tìm bản sao và đường đi.** Dữ liệu có thể nằm trong event, ETL, report, CSV, cache, log, backup hoặc môi trường test.
5. **Thực hiện tối thiểu hóa.** Nhận ra cột thừa, bản sao không còn cần hoặc thời gian lưu giữ kéo dài quá nhu cầu.
6. **Phản ứng khi có yêu cầu xóa/sự cố.** Khoanh vùng tài sản và hệ thống liên quan thay vì tìm kiếm thủ công từng nơi.

Inventory là **đầu vào cho việc áp dụng chính sách**. Bản ghi metadata đầy đủ không tự mã hóa dữ liệu hay tự ngăn truy cập; ứng dụng và hệ thống kiểm soát phải sử dụng thông tin đó để thực thi quyết định.

## 3. Lựa chọn ranh giới và độ chi tiết của tài sản

Không có một cấp độ kiểm kê duy nhất phù hợp cho mọi hệ thống. Cần chọn cấp độ đủ để quản lý rủi ro mà vẫn có thể duy trì.

| Cấp kiểm kê | Khi nào hữu ích | Hạn chế nếu chỉ dừng ở cấp này |
|---|---|---|
| Hệ thống/dịch vụ | Sơ đồ tổng quan và owner hạ tầng | Khó phân biệt từng loại dữ liệu và thời hạn |
| Database/bucket | Kiểm kê vùng chứa và quyền truy cập | Dữ liệu trong một vùng có thể rất khác độ nhạy cảm |
| Dataset/bảng/tệp/topic | Đơn vị quản lý phổ biến cho ingestion, lineage và quyền chia sẻ | Một bảng có thể chứa cả dữ liệu thường và nhạy cảm |
| Cột/trường | Email, số định danh, token, thuộc tính riêng tư cần policy khác nhau | Tăng số metadata cần duy trì |
| Bản ghi/đối tượng cụ thể | Khi nhãn hoặc điều kiện xóa thay đổi theo người dùng/giao dịch | Tốn chi phí theo dõi, yêu cầu cơ chế định danh chính xác |

Ví dụ, `customer_profile` là một asset ở cấp bảng, nhưng `email` và `phone_number` có thể là trường nhạy cảm cần metadata riêng. Một file xuất dữ liệu từ bảng là **một bản sao vật lý** phải được liên kết với nguồn; nếu được phát hành và dùng độc lập, file có thể trở thành asset được quản lý riêng.

Một cách chọn ranh giới thực dụng là hỏi: **“Nếu owner, mục đích, độ nhạy cảm, người nhận hoặc retention khác nhau, có cần tách asset hay metadata cấp trường không?”** Nếu có, inventory phải thể hiện được sự khác biệt này.

### 3.1. Định danh bền vững

Nên cấp một `asset_id` ổn định, duy nhất trong phạm vi tổ chức, chẳng hạn `customer-platform/customer-profiles`, thay vì dùng riêng tên file hoặc hostname có thể đổi.

Định danh cần đi kèm:

- Tên hiển thị dễ hiểu và mô tả nghiệp vụ.
- Loại đối tượng (bảng, topic, file, bucket, tập tài liệu...).
- Môi trường và nơi chứa (production, staging, analytics).
- Đường dẫn định vị có thể kiểm chứng, không chứa bí mật hoặc dữ liệu người dùng.
- Phiên bản schema hoặc hợp đồng dữ liệu nếu có.
- Trạng thái vòng đời: hoạt động, ngừng sử dụng, dự kiến xóa, đã xóa.

Việc đổi tên, chuyển cluster hoặc đổi công nghệ lưu trữ không nên làm mất lịch sử và trách nhiệm của asset.

## 4. Metadata thiết yếu của data asset

Metadata là thông tin mô tả tài sản. Một bảng inventory thực tế nên có ít nhất các nhóm sau:

| Nhóm | Trường gợi ý | Giá trị khi quản trị |
|---|---|---|
| Nhận diện | `asset_id`, tên, mô tả, loại asset | Tránh nhầm lẫn; liên kết các bản ghi quản trị |
| Vị trí | System, môi trường, database/topic/bucket, vùng lưu | Biết nơi cần áp dụng kiểm soát và tác vụ xóa |
| Trách nhiệm | `owner`, `steward`, đội vận hành, người phê duyệt | Có nơi quyết định và xử lý sai lệch |
| Nguồn gốc | Nguồn thu thập, producer, schema, thời điểm tạo | Xác định đầu vào và rủi ro |
| Phân loại | Mức nhạy cảm, loại dữ liệu, cột nhạy cảm | Làm đầu vào cho phân quyền, masking, chia sẻ |
| Mục đích | Mục đích thu thập, mục đích sử dụng hợp lệ | Đánh giá việc dùng lại dữ liệu và loại bỏ dữ liệu thừa |
| Truy cập/chia sẻ | Nhóm dùng, điểm xuất, processor/recipient | Kiểm soát đối tượng nhận và phạm vi sử dụng |
| Lineage | Nguồn đầu vào, đích downstream, phép biến đổi | Tìm bản sao và tác động khi thay đổi/xóa |
| Retention | Quy tắc, mốc bắt đầu, ngoại lệ, hành động hết hạn | Xác định dữ liệu phải xử lý khi nào |
| Biện pháp kiểm soát | Mã hóa, masking, hạn chế export, audit | Đánh giá trạng thái bảo vệ đang có |
| Chất lượng metadata | Ngày kiểm tra, nguồn chứng cứ, phiên bản, độ tin cậy | Ngăn inventory lỗi thời mà vẫn được dùng như sự thật |

**Owner** là người hoặc vai trò chịu trách nhiệm đối với quyết định quản trị asset; **steward** thường hỗ trợ chất lượng metadata, phân loại và tuân thủ quy ước; **custodian/đội vận hành** chịu trách nhiệm triển khai kiểm soát kỹ thuật. Trong tổ chức nhỏ, một người có thể kiêm nhiều vai trò, nhưng trách nhiệm phê duyệt nên được mô tả rõ.

Một số trường có thể chưa xác định được lúc bắt đầu kiểm kê. Khi đó nên ghi `unknown`, trạng thái cần rà soát và người chịu trách nhiệm bổ sung. Không giả định dữ liệu là công khai chỉ vì chưa có nhãn.

## 5. Ví dụ một bản ghi asset trong inventory

Giả sử dịch vụ tài khoản quản lý một bảng PostgreSQL chứa hồ sơ khách hàng. Bản ghi dưới đây chỉ minh họa **metadata**, không chứa thông tin cá nhân thật:

```yaml
asset_id: customer-platform/customer-profiles
display_name: Hồ sơ tài khoản khách hàng
asset_type: relational_table
description: Dữ liệu cần để tạo và vận hành tài khoản
system: customer-platform
environment: production
locator:
  engine: postgresql
  database: customerdb
  schema: public
  object: customer_profiles

owner: customer-data-owner
steward: customer-data-steward
technical_custodian: customer-platform-ops
source: registration-api
schema_version: 4

classification: RESTRICTED
data_categories:
  - PERSONAL_DATA
sensitive_fields:
  - field: email
    classification: RESTRICTED
    purposes: [account_notification, account_recovery]
  - field: phone_number
    classification: RESTRICTED
    purposes: [account_recovery]

allowed_purposes:
  - account_management
  - account_notification
  - account_recovery
authorized_consumers:
  - account-service
  - notification-service

downstream_assets:
  - customer-platform/account-events
  - analytics/account-activity-aggregate
retention:
  policy_id: CUSTOMER_PROFILE_V2
  start_event: account_closure
  exception_review_required: true

controls:
  encryption_at_rest: required
  access_control: purpose_scoped
  export_requires_approval: true
  masking_in_lower_environments: required

inventory_metadata:
  owner_review_state: approved
  last_verified_on: "2026-11-30"
  catalog_version: 2
```

Ở đây, `RESTRICTED` là mức phân loại minh họa. Tên vai trò, mốc rà soát và định danh policy cũng là ví dụ, không phải chuẩn bắt buộc. Các danh sách `authorized_consumers` và `allowed_purposes` mô tả phạm vi chính sách; **hệ thống thực thi vẫn phải kiểm tra quyền và ngữ cảnh ở thời điểm truy cập**.

Bản ghi trên chưa đủ để kết luận rằng việc xóa dữ liệu được triển khai. Nhóm vận hành phải liên kết `CUSTOMER_PROFILE_V2` với chính sách chi tiết và xác nhận các downstream assets, bản sao, log và backup có quy trình tương ứng.

### 5.1. Không đặt dữ liệu nhạy cảm vào inventory

Inventory chỉ cần những thông tin **mô tả hoặc định vị** tài sản. Không sao chép danh sách email, access token, mật khẩu, dữ liệu nguyên bản hoặc chuỗi kết nối chứa credential vào catalog. Một số metadata như tên khách hàng, đường dẫn chi tiết, tên dataset nội bộ và sơ đồ luồng cũng có thể nhạy cảm; phải giới hạn quyền xem và lịch sử thay đổi catalog phù hợp.

## 6. Quy trình xây dựng data asset inventory

```mermaid
flowchart TD
    A["Khám phá hệ thống và nguồn dữ liệu"] --> B["Liệt kê asset và cấp chi tiết"]
    B --> C["Cấp ID, ghi vị trí và schema"]
    C --> D["Xác định owner, nguồn và mục đích"]
    D --> E["Phân loại và rà soát trường nhạy cảm"]
    E --> F["Vẽ lineage, nơi nhận và bản sao"]
    F --> G["Liên kết retention và kiểm soát"]
    G --> H["Owner xác nhận, lưu bằng chứng"]
    H --> I["Giám sát thay đổi và rà soát định kỳ"]
    I --> B
```

### Bước 1: Khám phá tài sản đang tồn tại

Kết hợp nhiều nguồn kiểm kê: danh sách database/schema, object storage, service registry, API contract, message broker, pipeline ETL, job xuất file, công cụ phân tích, hệ thống log, backup và quy trình tạo dữ liệu kiểm thử.

Công cụ có thể tự quét **metadata** như tên bảng, cột hoặc object; tuy nhiên không nên quét nội dung nhạy cảm một cách tùy tiện. Nếu cần kiểm tra mẫu dữ liệu để hỗ trợ phân loại, phải áp dụng quyền truy cập, mục đích và ghi nhận phù hợp.

### Bước 2: Chuẩn hóa và tránh trùng lặp

Đặt quy ước `asset_id`, tên, loại, môi trường và quan hệ giữa dataset logic với các bản sao vật lý. Khi một bảng được đổi tên nhưng dữ liệu vẫn cùng asset, cập nhật locator và lịch sử thay vì tạo bản ghi tách rời không có liên kết.

Một asset có thể được triển khai ở nhiều môi trường. Cần phân biệt:

- **Tài sản gốc ở production:** nơi dữ liệu chính được vận hành.
- **Replica/backup:** bản sao kỹ thuật có mục đích khôi phục hoặc sẵn sàng cao.
- **Export/warehouse:** dữ liệu được chia sẻ hoặc biến đổi để phục vụ mục đích khác.
- **Dev/test:** môi trường phải tránh dùng dữ liệu thật nếu không cần; nếu có, phải kiểm kê và giới hạn thời gian sử dụng.

### Bước 3: Xác định trách nhiệm và mục đích

Hỏi owner: vì sao cần giữ asset, nhóm nào dùng, trường nào được phép xuất, người nhận nào được phê duyệt, khi nào mục đích kết thúc. Câu trả lời như “để phân tích trong tương lai” thường chưa đủ cụ thể để duy trì toàn bộ dữ liệu nhận diện.

### Bước 4: Phân loại và liên kết rủi ro

Gắn nhãn theo khả năng gây thiệt hại khi lộ, sửa hoặc sử dụng sai. Một tài sản có thể có nhãn tổng thể và nhãn riêng cho trường nhạy cảm. Nếu một bảng có nhiều loại dữ liệu, cần policy bảo vệ **ít nhất đủ nghiêm ngặt cho phần nhạy cảm đang được xử lý**.

Không suy ra rằng tất cả dữ liệu đã được masking đều là dữ liệu công khai; pseudonymization, tokenization và tổng hợp vẫn cần đánh giá khả năng liên kết/tái nhận diện trước khi thay đổi phân loại.

### Bước 5: Theo vết nguồn và đích

Tạo quan hệ `produces`, `copies`, `transforms`, `exports` giữa các asset. Mỗi quan hệ nên có điểm chịu trách nhiệm, loại dữ liệu chuyển đi và mục đích.

Ví dụ:

```mermaid
flowchart LR
    A["registration-api"] --> B["customer_profiles<br/>RESTRICTED"]
    B --> C["account.events<br/>metadata giữ nhãn"]
    B --> D["analytics.aggregate<br/>đánh giá lại nhãn"]
    B --> E["encrypted backup<br/>giới hạn retention"]
    C --> F["notification-service<br/>purpose check"]
    B -. "Không đưa email gốc" .-> G["application logs"]
```

Sơ đồ thể hiện cả **luồng dữ liệu** và các giới hạn chủ định. Để bảo vệ dữ liệu thực tế, cần chứng minh event có metadata tương thích, pipeline hạn chế trường dữ liệu và backup có vòng đời được kiểm soát.

### Bước 6: Liên kết chính sách và có người xác nhận

Sau khi xác định mức nhạy cảm, nơi dùng và bản sao, gắn `retention_policy_id`, cơ chế masking, phân quyền, hạn chế export và kế hoạch xóa theo từng asset hoặc trường. Owner phê duyệt thông tin ở những phần thuộc trách nhiệm của mình; đội kỹ thuật kiểm tra metadata có khớp hệ thống thật hay không.

## 7. Data asset và các phép biến đổi dữ liệu

Một asset mới sinh từ phép biến đổi không đương nhiên độc lập khỏi những ràng buộc của asset nguồn.

| Hoạt động | Câu hỏi quản trị bắt buộc |
|---|---|
| Sao chép nguyên bản | Bản sao có giữ nhãn, owner, giới hạn truy cập và retention phù hợp? |
| Join các nguồn | Có sinh ra dữ liệu nhạy cảm hơn, hoặc tạo khả năng tái nhận diện? |
| Làm sạch dữ liệu | Có còn dữ liệu cá nhân trong trường tự do, cột phụ hoặc file trung gian? |
| Masking/tokenization | Ai có thể khôi phục hoặc nối token về người dùng? |
| Tổng hợp | Nhóm quá nhỏ có làm lộ thông tin một cá nhân? |
| Xuất CSV/báo cáo | Ai nhận file, file tồn tại bao lâu, có đi qua kênh chia sẻ ngoài hệ thống? |
| Cấp dữ liệu cho AI/ML | Dữ liệu đã được phép dùng cho mục đích này chưa, có bản sao training và cache cần quản lý không? |
| Xóa tài khoản | Những asset downstream nào cần loại bỏ dữ liệu hoặc đánh giá lại retention? |

Ví dụ: `customer_profiles` có trường email nhạy cảm. Pipeline tạo `analytics.active_accounts_by_month` chỉ chứa số lượng tài khoản theo tháng. Asset kết quả cần một bản ghi inventory và đánh giá phân loại riêng dựa trên khả năng suy luận, phạm vi chia sẻ và mục đích. Việc không còn cột `email` chưa đủ để tự động kết luận kết quả là `PUBLIC`.

## 8. Data asset hỗ trợ tối thiểu hóa và retention như thế nào?

**Giảm lượng thu thập.** Khi biết từng trường được ai sử dụng và vì sao, tổ chức có thể tìm các trường không còn mục đích. Inventory cũng ghi nhận dữ liệu dư thừa trong biểu mẫu, sự kiện hoặc log.

**Giảm phạm vi chia sẻ.** Quan hệ producer–consumer cho thấy đội nhận thực sự cần trường nào. Có thể xây dựng view, API response hoặc export chỉ chứa dữ liệu tối thiểu.

**Giảm thời gian lưu giữ.** Retention nên gắn với nhóm dữ liệu, mục đích và mốc sự kiện cụ thể. Nếu email cần xóa sau khi đóng tài khoản nhưng một tập thống kê được giữ theo policy riêng, inventory phải mô tả rõ khác biệt và nguyên tắc chuyển đổi.

**Xử lý yêu cầu xóa.** Khi nhận một yêu cầu xóa hợp lệ, dùng lineage tìm nguồn, bản sao, cache, search index, event, object storage và dữ liệu thử nghiệm liên quan. Backup cần cơ chế hết hạn và kiểm soát dữ liệu có thể được khôi phục, kể cả danh sách xóa phải áp dụng lại sau restore.

**Bảo vệ dữ liệu trong log và test.** Nếu hệ thống chỉ lập inventory cho các bảng nghiệp vụ, những bản sao ở log, dead-letter queue hoặc staging dễ bị bỏ sót. Một inventory có ích phải bao gồm hoặc ít nhất có mapping rõ các nơi này với nguồn dữ liệu nhạy cảm.

## 9. Tình huống mẫu: kiểm kê dữ liệu của dịch vụ bán hàng

Một hệ thống bán hàng có các thành phần:

- API tạo tài khoản và đơn hàng.
- Database PostgreSQL lưu hồ sơ và giao dịch.
- Event broker gửi thông báo đơn hàng.
- Data warehouse tổng hợp doanh thu.
- Log quan sát và backup hàng ngày.

Đội ngũ bắt đầu với ba asset chính:

| Asset | Mục đích | Phân loại giả định | Điểm cần kiểm tra |
|---|---|---|---|
| `sales/customer-profile` | Quản lý tài khoản và liên hệ | `RESTRICTED` | Email, số điện thoại, quyền chia sẻ, xóa tài khoản |
| `sales/order-records` | Xử lý, đối soát và hỗ trợ giao dịch | `CONFIDENTIAL` hoặc cao hơn tùy trường | Nghĩa vụ giữ hồ sơ, trường định danh, file xuất |
| `analytics/sales-by-month` | Báo cáo số liệu theo kỳ | Cần đánh giá dựa trên kết quả tổng hợp | Nhóm có quá nhỏ không, quyền xuất, retention |

Sau khi quét hạ tầng, nhóm phát hiện thêm `order.created` topic, một bucket chứa export CSV, log có trường email, backup và bản dump dùng cho test. Đây là các **đối tượng lưu/luồng bổ sung cần có mapping chính thức**: có thể ghi thành asset riêng hoặc bản sao có ID tham chiếu tới asset gốc.

Nếu bucket export không có owner và thời hạn xóa, thì ngay cả khi chính sách đối với database chính đầy đủ, tổ chức vẫn chưa quản lý được toàn bộ dữ liệu. Nhóm phải xác định người chịu trách nhiệm, điều kiện xuất và thời gian xóa, hạn chế tạo thêm bản sao không cần thiết.

### Một ví dụ kiểm tra trước khi chia sẻ

Pseudocode minh họa luồng sử dụng metadata asset:

```text
share(assetId, actor, recipient, purpose, requestedFields):
    asset = inventory.getVerified(assetId)

    if asset is missing or asset.owner is unknown:
        deny("Asset inventory is incomplete")

    if not policy.allows(actor, recipient, purpose, asset):
        deny("Purpose or recipient is not authorized")

    safeFields = policy.minimizeFields(asset, requestedFields, purpose)
    output = dataSource.readAllowedFields(asset, safeFields, actor)
    output = policy.maskWhenRequired(output, asset.classification)

    derivedAsset = inventory.registerDerivedAsset(
        sourceId = asset.asset_id,
        recipient = recipient,
        purpose = purpose,
        classification = policy.deriveClassification(asset, output),
        retentionPolicy = policy.chooseRetention(asset, purpose)
    )

    deliverOnlyIfControlsSupported(output, derivedAsset, recipient)
    auditMetadataOnly(assetId, derivedAsset.asset_id, purpose)
```

Đây là mô hình học tập, không phải mã sản xuất hoàn chỉnh. Việc kiểm tra quyền truy cập phải diễn ra ở điểm thực thi; không nên tin hoàn toàn vào một trường metadata do client tự truyền. Audit chỉ ghi định danh và quyết định cần thiết, không ghi payload chứa thông tin nhạy cảm.

## 10. Duy trì inventory luôn đúng với thực tế

Một danh mục được tạo một lần rồi bỏ quên sẽ nhanh chóng sai: schema đổi, service mới thêm topic, nhân viên tải CSV, hoặc pipeline tạo dataset mới. Nên tổ chức quản trị inventory như một quy trình vận hành:

- **Tự động phát hiện metadata:** quét schema, object, topic, data pipeline trong phạm vi quyền được cấp; so sánh với danh mục hiện có.
- **Kiểm soát thay đổi:** khi tạo bảng, topic hoặc luồng dữ liệu mới, yêu cầu khai báo asset và owner; thay đổi trường nhạy cảm phải kích hoạt rà soát phân loại.
- **Xác nhận của owner:** định kỳ rà soát mục đích, người nhận, chính sách retention, tình trạng bản sao và độ tin cậy metadata.
- **Phát hiện asset mồ côi:** tìm asset không có owner, lâu không được truy cập, không có policy hoặc không rõ nguồn.
- **Quản lý vòng đời:** đánh dấu `ACTIVE`, `DEPRECATED`, `PENDING_DELETION`, `DELETED`; giữ bằng chứng tối thiểu về việc xử lý theo quy định.
- **Giới hạn quyền catalog:** phân quyền đọc và sửa metadata, ghi lịch sử, bảo vệ thông tin sơ đồ nội bộ nhạy cảm.

Mỗi thay đổi như thêm cột `national_identifier` hoặc xuất dữ liệu sang nhà cung cấp mới phải được coi là sự kiện cần đánh giá lại inventory và policy liên quan. Catalog không tự bảo đảm rằng tất cả dữ liệu đã được tìm ra; cần đối chiếu với hạ tầng và bằng chứng hoạt động.

## 11. Đo chất lượng kiểm kê

Có thể kiểm tra hiệu quả bằng một số chỉ số:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ asset phát hiện có `asset_id` và owner | Mức độ bao phủ và trách nhiệm |
| Tỷ lệ asset có phân loại được phê duyệt | Mức sẵn sàng áp dụng bảo vệ theo rủi ro |
| Tỷ lệ asset có mục đích/consumer được xác nhận | Mức rõ ràng về nhu cầu sử dụng và chia sẻ |
| Tỷ lệ asset có retention policy | Khả năng xác định vòng đời dữ liệu |
| Tỷ lệ asset có mapping downstream/bản sao | Khả năng truy vết khi xóa hoặc có sự cố |
| Số asset chưa rõ nguồn hoặc không có owner | Rủi ro kiểm soát bị bỏ sót |
| Thời gian từ khi có asset mới đến khi vào catalog | Độ trễ cập nhật inventory |
| Tỷ lệ sai lệch giữa catalog và hệ thống thực tế | Độ chính xác của inventory |

Chỉ số “100% asset đã được gắn nhãn” chỉ có ý nghĩa khi danh sách asset đã được khám phá đầy đủ và các nhãn đó được dùng ở những nơi ra quyết định.

### Kiểm thử nghiệm thu tối thiểu

1. Tạo một bảng hoặc topic test mới: hệ thống phát hiện asset và yêu cầu khai báo owner.
2. Thêm một cột nhạy cảm: metadata và policy được đánh giá lại, không tự động xem cột là công khai.
3. Xuất một bản sao sang object storage: inventory ghi nhận bản sao, người nhận, mục đích và thời hạn.
4. Xóa dữ liệu nguồn: có cách xác định downstream nào cần xóa hoặc kiểm tra.
5. Đổi tên bảng hoặc chuyển cluster: `asset_id` và lịch sử owner vẫn có thể truy vết.
6. Thu hồi quyền của người dùng: catalog không trở thành đường vòng để xem giá trị dữ liệu thật.

## 12. Sai lầm thường gặp

- **Kiểm kê hệ thống thay cho tài sản.** “Có một database khách hàng” chưa giải thích tài sản nào chứa dữ liệu nhạy cảm và mục đích cụ thể.
- **Không có owner rõ ràng.** Nếu chỉ ghi tên nhóm chung mà không có trách nhiệm phê duyệt, thay đổi và retention sẽ bị treo.
- **Chỉ lưu metadata ở một trang tài liệu.** Không tích hợp quy trình cập nhật khi hệ thống thay đổi khiến thông tin nhanh lỗi thời.
- **Xem mọi bảng là đồng nhất.** Bỏ sót trường nhạy cảm hoặc khác biệt retention trong cùng bảng.
- **Quên các bản sao kỹ thuật.** Backup, log, message queue, CSV export, cache và dữ liệu test vẫn là nơi dữ liệu tồn tại.
- **Tự kết luận dữ liệu đã an toàn sau khi masking.** Nguy cơ liên kết và tái nhận diện cần được đánh giá riêng.
- **Đưa nội dung dữ liệu thật vào catalog.** Dễ làm lộ thông tin qua một công cụ được nhiều nhóm sử dụng.
- **Cho rằng inventory tự thực thi policy.** Các hệ thống truy cập, xuất và xóa vẫn phải nối với chính sách và cơ chế thực thi.
- **Giữ asset đã ngừng dùng vô thời hạn.** Inventory cần hỗ trợ kế hoạch giảm bớt dữ liệu và chấm dứt vòng đời.

## 13. Bài tập áp dụng

**Bối cảnh:** Một ứng dụng đặt lịch khám thu thập họ tên, email, ghi chú tự do và thời gian đặt hẹn; có API, database, dịch vụ gửi thông báo, kho phân tích, log và backup. Nhóm phát triển chỉ ghi nhận “appointment database” trong inventory.

Hãy thực hiện các bước:

1. Xác định các data asset hoặc bản sao cần quản lý riêng, kể cả thông tin trong ghi chú tự do.
2. Đề xuất `asset_id`, owner, nguồn, mục đích và mức phân loại sơ bộ cho từng asset.
3. Vẽ luồng dữ liệu từ API qua database, thông báo, phân tích và backup; chỉ rõ dữ liệu nào không cần chuyển tiếp.
4. Xác định trường nào nên hạn chế thu thập hoặc xóa sớm, và metadata nào cần thêm để thực thi retention.
5. Đề xuất hai phép kiểm tra giúp phát hiện asset mới hoặc bản sao chưa được quản lý.

**Gợi ý hướng giải:** Không coi toàn bộ ứng dụng là một asset duy nhất. Tách dữ liệu đặt hẹn, nội dung ghi chú, sự kiện thông báo, dữ liệu tổng hợp và các bản sao; chú ý ghi chú tự do có thể chứa dữ liệu nhạy cảm cao hơn dự đoán. Chỉ gửi các trường tối thiểu cho dịch vụ thông báo, hạn chế log payload, gắn retention theo mục đích, và đưa asset/bản sao mới vào quy trình kiểm kê khi triển khai.

**Ghi nhớ:** Data asset là **đơn vị dữ liệu có thể nhận diện, quản lý và quy trách nhiệm**. Inventory tốt mô tả được data asset, phân loại, nguồn, vị trí, mục đích, người nhận, lineage, bản sao và thời hạn xử lý. Những thông tin này giúp tổ chức thu thập ít hơn, chia sẻ đúng phạm vi, áp dụng masking và quản lý xóa dữ liệu trong toàn bộ vòng đời.
