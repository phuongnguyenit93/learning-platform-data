# Phân loại dữ liệu nhạy cảm và gắn nhãn chính sách

Trong hệ thống dữ liệu, biết **dữ liệu đang nằm ở đâu** mới là bước đầu. Data engineer còn phải biết **dữ liệu nào cần bảo vệ, ai được dùng, được dùng để làm gì và quy tắc đó được thực thi ở đâu**. Phân loại dữ liệu nhạy cảm và gắn nhãn chính sách biến những câu hỏi này thành metadata có cấu trúc để catalog, pipeline, kho dữ liệu và hệ thống kiểm soát truy cập cùng sử dụng.

Bài học thuộc chủ đề **Metadata và catalog** của Data Engineering. Nội dung gắn với công việc thiết kế kho dữ liệu/lakehouse, xây dựng pipeline batch hoặc streaming, điều phối tác vụ, kiểm tra chất lượng, theo dõi lineage và vận hành DataOps cùng dbt, Spark và các công cụ liên quan.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện dữ liệu nhạy cảm ở cấp tập dữ liệu, bảng, cột, sự kiện và nội dung phi cấu trúc; giải thích vì sao tính nhạy cảm phụ thuộc cả ngữ cảnh sử dụng.
2. Thiết kế một bộ **mức độ nhạy cảm**, **nhãn loại dữ liệu** và **thuộc tính chính sách** đủ rõ để máy có thể kiểm tra.
3. Gắn nhãn vào catalog, metadata của mô hình dbt và tài sản dữ liệu ở các lớp bronze/silver/gold; duy trì nhãn khi schema hoặc lineage thay đổi.
4. Chuyển nhãn thành hành động kiểm soát thực tế: phân quyền, masking, lọc hàng, hạn chế xuất dữ liệu, lưu giữ/xóa và ghi nhật ký truy cập.
5. Kiểm thử một tình huống thay đổi schema, truy vấn trái quyền và dữ liệu dẫn xuất để phát hiện khoảng trống bảo vệ.

## 2. Ba khái niệm dễ bị nhầm lẫn

**Phân loại dữ liệu (data classification)** là quyết định một tài sản dữ liệu cần mức bảo vệ nào. Chẳng hạn, một bảng chứa số định danh cá nhân có thể mang mức **Restricted**.

**Nhãn metadata (data tag/label)** là cách biểu diễn quyết định đó theo cấu trúc. Ví dụ, cột **email** có các nhãn **classification = Confidential** và **category = pii.contact**. Một tài sản có thể mang nhiều nhãn thuộc các chiều khác nhau.

**Chính sách và điểm thực thi (policy/enforcement)** là quy tắc xử lý nhãn. Ví dụ: nếu nhãn **pii.contact** và người đọc không có quyền phù hợp với mục đích sử dụng, hệ thống trả về giá trị đã che hoặc từ chối truy cập. Catalog chỉ ghi nhãn **không tự động tạo ra bảo vệ**; phải kết nối nhãn với các cơ chế thực thi ở database, query engine, storage, API và kênh xuất dữ liệu.

Có thể hình dung:

~~~text
Dữ liệu thực tế
  → Phát hiện và phân loại
  → Lưu nhãn trong catalog / metadata
  → Ánh xạ nhãn sang chính sách
  → Thực thi tại điểm truy cập và ghi nhận kiểm toán
~~~

Phân loại trả lời **bảo vệ đến mức nào**; nhãn trả lời **hệ thống mô tả dữ liệu đó ra sao**; chính sách trả lời **hệ thống phải làm gì khi dữ liệu được sử dụng**.

## 3. Xây dựng taxonomy phân loại

### 3.1. Mức độ bảo vệ

Một taxonomy mẫu có bốn mức; tên và quy tắc cụ thể cần được tổ chức phê duyệt trước khi áp dụng:

| Mức | Ý nghĩa | Ví dụ | Kiểm soát điển hình |
| --- | --- | --- | --- |
| **Public** | Được phép công bố sau khi kiểm tra | Tài liệu sản phẩm đã phát hành, tập số liệu được phê duyệt công khai | Kiểm tra trước khi xuất bản, quản lý tính toàn vẹn |
| **Internal** | Phục vụ hoạt động nội bộ; không mặc định công khai | Thống kê vận hành tổng hợp, cấu hình không chứa bí mật | Quyền theo nhóm, hạn chế chia sẻ ngoài tổ chức |
| **Confidential** | Lộ lọt có thể ảnh hưởng đến cá nhân hoặc hoạt động kinh doanh | Email khách hàng, báo giá chưa công bố, bản ghi hỗ trợ | Quyền tối thiểu, masking theo vai trò, kiểm toán |
| **Restricted** | Cần hạn chế nghiêm ngặt do tác động cao hoặc nghĩa vụ đặc thù | Số định danh cá nhân, dữ liệu sức khỏe, bí mật truy cập, khóa thanh toán | Chặn truy cập mặc định, phê duyệt có điều kiện, tokenization/masking, giám sát và giới hạn xuất dữ liệu |

Không nên coi bốn mức này là quy tắc pháp lý phổ quát. Luật, hợp đồng, chính sách tổ chức và loại dữ liệu có thể yêu cầu cách phân loại hoặc kiểm soát khác. Chẳng hạn, một khóa API là **bí mật truy cập** dù không phải thông tin cá nhân.

### 3.2. Nhãn theo loại dữ liệu

Mức độ bảo vệ thường là một giá trị có thứ tự; **loại dữ liệu** có thể là danh sách nhiều giá trị:

| Nhãn loại | Nhận diện | Lưu ý |
| --- | --- | --- |
| **pii.direct_identifier** | Tên đầy đủ, địa chỉ email, số điện thoại khi liên kết được với cá nhân | Có thể nhận diện trực tiếp hoặc thông qua dữ liệu khác |
| **pii.government_id** | Số giấy tờ định danh, hộ chiếu | Đòi hỏi quy trình xử lý hạn chế |
| **pii.quasi_identifier** | Mã bưu chính, tuổi, vị trí, mốc thời gian | Kết hợp nhiều trường có thể tái nhận diện |
| **financial.payment** | Thông tin thanh toán, số tài khoản, token liên quan thanh toán | Token vẫn có thể nhạy cảm nếu liên kết được với chủ thể |
| **health** | Chẩn đoán, hồ sơ chăm sóc sức khỏe | Rủi ro cao khi liên kết với danh tính |
| **secret.credential** | Mật khẩu, private key, access token | Phải coi là bí mật kể cả khi ở log hoặc biến cấu hình |
| **business.confidential** | Giá hợp đồng, chiến lược, thuật toán nội bộ | Có thể không chứa PII nhưng vẫn hạn chế |

**Mức nhạy cảm không đồng nhất với loại dữ liệu.** Một cột có thể được gắn **Confidential + pii.direct_identifier**; cột khác là **Restricted + secret.credential**. Các nhãn như **owner**, **data_domain**, **retention**, **region** và **purpose** là những chiều bổ sung, không thay thế nhãn nhạy cảm.

### 3.3. Ngữ cảnh ảnh hưởng đến phân loại

- **Cấp cột và cấp bảng:** cột **national_id** có thể Restricted, khiến bảng chứa nó cần hàng rào Restricted; các cột khác không vì thế mà đều phải bị che theo cùng một cách.
- **Dữ liệu phi cấu trúc:** ghi chú hỗ trợ, tệp CSV đính kèm, JSON payload, log, nội dung lỗi và dead-letter queue có thể chứa thông tin nhạy cảm không thể nhận diện từ tên trường.
- **Dữ liệu dẫn xuất:** email đã băm cố định vẫn có khả năng nối bản ghi; dữ liệu vị trí và thời gian đã bỏ tên vẫn có thể nhận diện một người qua tổ hợp giá trị.
- **Tổng hợp và ẩn danh:** bỏ cột nhận diện chưa đủ để tuyên bố dữ liệu an toàn. Cần đánh giá kích thước nhóm, khả năng suy luận, tập tham chiếu bên ngoài và nguy cơ tái nhận diện.
- **Bối cảnh vận hành:** bản sao trong môi trường phát triển, tập huấn luyện mô hình, embedding, bản trích xuất BI và bộ nhớ đệm đều phải được kiểm kê.

## 4. Quy trình phân loại từ dữ liệu thật

### Bước 1 — Kiểm kê tài sản

Lập danh sách nguồn dữ liệu, bảng, cột, topic sự kiện, object storage, view, dashboard, notebook, log và các đường xuất dữ liệu. Với mỗi tài sản, xác định **owner**, **steward**, môi trường, nguồn phát sinh, nơi lưu, nơi tiêu thụ và lineage nếu đã có. Cần bao quát cả các bản sao trung gian.

### Bước 2 — Phát hiện dấu hiệu nhạy cảm

Kết hợp nhiều tín hiệu để tránh lệ thuộc vào một cách quét:

1. **Schema và tên trường:** gợi ý từ **email**, **phone**, **passport_no**, **token**, **diagnosis**; nhanh nhưng dễ bỏ sót trường tên chung như **value**.
2. **Kiểu dữ liệu và mẫu giá trị:** định dạng email, số điện thoại, pattern định danh; chỉ là dấu hiệu, vì chuỗi khớp regex chưa chắc là PII và PII có thể không khớp regex.
3. **Định nghĩa nghiệp vụ và nguồn gốc:** product owner xác nhận **customer_ref** có thể quy chiếu về cá nhân; **order_amount** có thuộc dữ liệu tài chính cần bảo mật hay không.
4. **Kiểm tra nội dung có kiểm soát:** quét mẫu đã giới hạn quyền, xử lý tại vùng an toàn, không đưa giá trị nhạy cảm vào log hoặc báo cáo phát hiện.
5. **Lineage:** dữ liệu bắt nguồn từ nguồn có nhãn Restricted phải được theo dõi qua phép nối, ánh xạ, nhân bản và xuất bản.

Hệ thống phát hiện tự động nên trả về **nhãn đề xuất, độ tin cậy, bằng chứng an toàn và phiên bản bộ luật**. Một người có trách nhiệm hoặc một quy trình phê duyệt cần xử lý trường hợp chưa rõ. Không coi regex, classifier hay mô hình AI là nguồn chân lý duy nhất.

### Bước 3 — Xét mức độ và chính sách

Đối chiếu tác động nếu lộ lọt, khả năng liên kết danh tính, nguồn gốc, nghĩa vụ hợp đồng/pháp lý, mục đích sử dụng và thời gian cần lưu. Khi chưa đủ dữ kiện, ưu tiên phạm vi truy cập hẹp và gắn trạng thái **pending_review** cho đến khi owner/steward xác nhận.

### Bước 4 — Công bố, thực thi và rà soát

Lưu nhãn vào metadata có phiên bản, gắn owner và ngày rà soát; đồng bộ sang catalog/policy engine; kiểm tra quyền khi query, tải xuống hoặc chia sẻ; theo dõi thay đổi schema, nguồn mới và ngoại lệ. Phân loại là một vòng đời vận hành liên tục, không phải công việc gắn nhãn một lần.

## 5. Thiết kế nhãn chính sách có thể dùng trong hệ thống

Một bản ghi metadata tối thiểu nên có:

| Thuộc tính | Vai trò | Ví dụ minh họa |
| --- | --- | --- |
| **asset_id** | Định danh ổn định của tài sản | lakehouse.silver.customer_profile |
| **owner** / **steward** | Quyền quyết định và người duy trì nhãn | customer_domain / privacy_steward |
| **classification** | Mức nhạy cảm | Restricted |
| **categories** | Loại dữ liệu | pii.direct_identifier, pii.government_id |
| **purposes_allowed** | Mục đích được phê duyệt | support_case, fraud_investigation |
| **controls** | Các nghĩa vụ kỹ thuật | mask, deny_export, audit_access |
| **retention_rule** | Chính sách lưu giữ/xóa tham chiếu | customer_retention_v2 |
| **review_status**, **policy_version** | Trạng thái và dấu vết thay đổi | approved, 3 |

Ví dụ YAML dưới đây là **mô hình metadata minh họa**, chưa phải cú pháp áp dụng trực tiếp cho một catalog cụ thể:

~~~yaml
assets:
  lakehouse.silver.customer_profile:
    owner: customer_domain
    steward: privacy_steward
    classification: Restricted
    categories: [pii.direct_identifier, pii.government_id]
    purposes_allowed: [support_case, fraud_investigation]
    retention_rule: customer_retention_v2
    policy_version: 3
    review_status: approved
    columns:
      customer_id:
        classification: Internal
        categories: [pseudonymous_identifier]
      email:
        classification: Confidential
        categories: [pii.direct_identifier]
        controls: [mask_by_role, audit_access]
      national_id:
        classification: Restricted
        categories: [pii.government_id]
        controls: [deny_by_default, tokenize, deny_export]
~~~

Ví dụ trên dùng tên chính sách **customer_retention_v2** thay vì tự đặt số ngày lưu giữ. Thời hạn thực tế phải đến từ quy định được xác nhận cho tập dữ liệu và mục đích sử dụng.

**Nguyên tắc thiết kế:** dùng một từ điển nhãn có quản trị; phân biệt giá trị thuộc taxonomy và chuỗi tùy ý; có người chịu trách nhiệm, phiên bản, ngày hiệu lực, lịch sử thay đổi và cơ chế ngoại lệ. Nếu mỗi nhóm tự tạo nhãn như **sensitive**, **private**, **PII**, **pii_data** mà không ánh xạ nhất quán, chính sách sẽ thiếu phạm vi bao phủ.

## 6. Từ nhãn đến kiểm soát truy cập

Giả sử doanh nghiệp có ba nhóm người dùng: nhân viên hỗ trợ, nhà phân tích và nhân viên kiểm toán. Đây là **ma trận chính sách minh họa**, không phải quyền mặc định cho mọi tổ chức:

| Tài nguyên/hành động | Hỗ trợ có ca xử lý hợp lệ | Phân tích báo cáo | Kiểm toán |
| --- | --- | --- | --- |
| Xem email theo khách hàng được phân công | Cho phép có điều kiện, ghi log | Từ chối hoặc chỉ xem bản che | Thường chỉ xem metadata |
| Đọc số định danh gốc | Từ chối; xử lý qua quy trình đặc biệt nếu cần | Từ chối | Từ chối nếu không có quyền riêng |
| Xem tổng hợp doanh thu đã kiểm duyệt | Theo vai trò được cấp | Cho phép | Theo nhiệm vụ |
| Xuất bảng khách hàng chứa PII | Từ chối theo mặc định | Từ chối | Từ chối theo mặc định |
| Xem lịch sử truy cập và thay đổi nhãn | Có giới hạn | Có giới hạn | Cho phép theo quyền kiểm toán |

Chỉ dựa vào **RBAC** (vai trò) có thể chưa đủ: nhân viên hỗ trợ không nên xem dữ liệu của mọi khách hàng. Cần thêm điều kiện **ABAC** hoặc tương đương dựa trên mục đích đã xác thực, quan hệ với đối tượng, môi trường, thiết bị, phạm vi ca xử lý và thời gian. Giá trị **purpose** phải được cấp/xác nhận bởi ứng dụng hoặc hệ thống định danh; không thể chỉ tin một tham số do người truy vấn tự khai.

Một quá trình thực thi thường gồm:

1. Bộ máy xác thực nhận diện người hoặc service principal, thuộc tính phiên làm việc và mục đích đã được xác nhận.
2. Catalog/policy registry cung cấp nhãn của bảng và cột, cùng phiên bản chính sách có hiệu lực.
3. Policy engine kết hợp thuộc tính chủ thể, tài sản, hành động và ngữ cảnh để quyết định **allow**, **deny** hoặc **allow with transformation**.
4. Query engine, storage gateway, API hoặc hệ thống xuất dữ liệu **thi hành** quyết định; truy cập và ngoại lệ được ghi nhận để kiểm toán.

~~~mermaid
flowchart LR
    A[Nguồn và pipeline] --> B[Quét, phân loại]
    B --> C[Catalog: nhãn, owner, lineage]
    C --> D[Policy engine]
    E[Định danh, vai trò, mục đích] --> D
    D --> F[Warehouse / lakehouse / API]
    F --> G[Audit log và cảnh báo]
    G --> H[Rà soát nhãn và quy tắc]
    H --> C
~~~

**Các cơ chế thực thi thường gặp:**

- **Quyền tối thiểu:** cấp quyền theo nhóm, vai trò, dịch vụ và mục đích; mặc định từ chối dữ liệu chưa được phê duyệt.
- **Column masking:** hiển thị email dạng che hoặc trả về NULL với người không đủ quyền. Chỉ hiệu quả nếu người dùng không thể truy cập bảng gốc hoặc một đường truy vấn bỏ qua masking.
- **Row-level security:** chỉ đọc hồ sơ thuộc khu vực, bộ phận hoặc khách hàng được phân công.
- **Tokenization/pseudonymization:** thay định danh bằng token, giữ bảng ánh xạ trong vùng được bảo vệ. Token có thể vẫn là dữ liệu nhạy cảm.
- **Mã hóa và quản lý khóa:** bảo vệ dữ liệu khi lưu/truyền, giới hạn quyền giải mã; mã hóa không tự giải quyết việc người đã được giải mã sử dụng sai mục đích.
- **DLP/egress control:** kiểm soát tải xuống, sao chép sang notebook, chia sẻ dashboard, gửi ra bên ngoài hoặc xuất từ dịch vụ tự động.
- **Retention/deletion:** áp dụng chính sách cho dữ liệu gốc, bản sao, snapshot, backup và tệp tạm theo khả năng kỹ thuật cùng quy trình được phê duyệt.

SQL minh họa dưới đây mô tả **ý tưởng masking**, dùng các hàm giả định nên cần thay bằng cú pháp/chức năng của engine thực tế:

~~~sql
SELECT
    customer_id,
    CASE
        WHEN can_read_pii(current_identity(), verified_purpose(), customer_id)
        THEN email
        ELSE NULL
    END AS email
FROM silver.customer_profile;
~~~

Nếu chỉ tạo view này mà vẫn để nhà phân tích có quyền **SELECT** trực tiếp trên bảng gốc, chính sách có thể bị vượt qua. Kiểm tra quyền trên mọi đường truy cập quan trọng là yêu cầu bắt buộc khi triển khai.

## 7. Gắn nhãn và lan truyền qua pipeline batch/streaming

Một pipeline thường đi qua nhiều tầng:

~~~text
Ứng dụng / CRM / sự kiện
    └── bronze: raw payload, thay đổi schema
          └── silver: chuẩn hóa và ghép khóa định danh
                ├── mart.customer_contact: phục vụ hỗ trợ
                └── mart.sales_daily: tổng hợp cho phân tích
~~~

Tại **bronze**, dữ liệu gốc có thể chưa biết hết cấu trúc, đặc biệt khi ingestion nhận JSON hoặc log tự do. Đặt vùng truy cập hạn chế và quét nhãn trước khi phân phối rộng. Tại **silver**, metadata phải gắn tới cột sau chuẩn hóa và join. Tại **gold**, xem xét mức nhạy cảm của kết quả thực tế, kể cả tổng hợp và view BI.

Quy tắc an toàn thường dùng là **mặc định kế thừa mức bảo vệ cao nhất từ đầu vào có ảnh hưởng**, sau đó cho phép giảm mức *chỉ khi* có bằng chứng và phê duyệt rằng phép biến đổi thực sự giảm khả năng nhận diện hoặc tác động. Không hạ nhãn chỉ vì đổi tên, băm không có biện pháp chống dò, thay customer_id bằng UUID, hoặc bỏ trường tên khi vẫn có thể nối lại với dữ liệu khác.

Ví dụ:

| Phép biến đổi | Cách đánh giá nhãn đầu ra |
| --- | --- |
| Sao chép **national_id** từ bronze sang silver | Giữ **Restricted**, kể cả khi đổi tên cột |
| Join **email** với lịch sử đơn hàng | Ít nhất giữ hạn chế từ email; xét rủi ro hồ sơ hành vi kết hợp |
| Băm email với cùng thuật toán trên mọi bảng | Vẫn có khả năng liên kết/dò đoán; không tự động công bố |
| Tổng hợp doanh thu theo ngày với nhóm nhỏ | Có thể suy ngược cá nhân; đánh giá kích thước nhóm và dữ liệu bổ trợ |
| Tạo số liệu nhóm lớn, kiểm tra tái nhận diện và duyệt phát hành | Có thể gắn mức thấp hơn theo quy trình phê duyệt có lưu bằng chứng |

**Lineage** nên thể hiện quan hệ nguồn → biến đổi → đích ở cấp bảng và, khi có thể, cấp cột. Khi nguồn tăng mức nhạy cảm hoặc phát hiện một trường mới, hệ thống cần tìm các tài sản phụ thuộc để đánh giá lại nhãn, chính sách, cache và các bản trích xuất đã phát hành.

Với **streaming**, việc chuyển nhãn cần xảy ra khi schema registry hoặc cấu trúc sự kiện thay đổi, không chỉ trong lần build catalog hằng đêm. Nếu xuất hiện trường mới chưa có nhãn như **passport_no**, pipeline có thể tách sự kiện vào vùng cách ly hoặc chặn xuất sang consumer chưa được phê duyệt. Cần thiết kế đường xử lý lỗi để dữ liệu bí mật không bị ghi nguyên payload vào log.

## 8. Áp dụng với dbt, Spark và catalog

### 8.1. Metadata trong dbt

dbt có thể mô tả owner và mức nhạy cảm trong metadata của model/cột. Ví dụ dưới đây là nội dung **minh họa trong tệp mô tả model của dbt**, không phải thao tác chỉnh sửa một dự án thực:

~~~yaml
version: 2

models:
  - name: dim_customer
    description: "Thông tin khách hàng đã chuẩn hóa"
    config:
      meta:
        owner: customer_domain
        classification: Restricted
        policy_version: 3
    columns:
      - name: customer_id
        description: "Khóa khách hàng nội bộ"
        config:
          meta:
            classification: Internal
      - name: email
        description: "Email dùng cho các quy trình được phê duyệt"
        config:
          meta:
            classification: Confidential
            categories: [pii.direct_identifier]
            controls: [mask_by_role]
      - name: national_id
        description: "Định danh cần kiểm soát nghiêm ngặt"
        config:
          meta:
            classification: Restricted
            categories: [pii.government_id]
            controls: [deny_export]
~~~

**Meta của dbt là mô tả**. Nó không mặc nhiên bật column masking, row filter hay kiểm soát truy cập của warehouse. Cần một bước đồng bộ metadata, đối soát mapping tên bảng/cột và triển khai policy trên engine tương ứng. Các bài kiểm tra schema như **unique**, **not_null** hữu ích cho chất lượng dữ liệu nhưng **không chứng minh chính sách bảo mật đã được áp dụng**.

### 8.2. Spark và lakehouse

Với Spark, tên trường có thể được gắn metadata lúc xử lý, nhưng metadata trong schema của một DataFrame không bảo đảm được lưu hoặc thực thi nhất quán khi ghi sang mọi định dạng và hệ thống catalog. Cần xác định **nguồn nhãn chuẩn** (catalog/registry), cách cập nhật sau mỗi job, cách gắn nhãn tài sản đích và điểm chặn truy cập thực tế. Quyền truy cập object storage cũng phải phù hợp với quyền đọc bảng trong lakehouse để tránh lối đi vòng.

Trong batch orchestration, thêm bước kiểm tra trước khi publish mart: tài sản có owner hay chưa, cột mới đã phân loại chưa, nhãn downstream có phù hợp lineage không, chính sách truy cập đã được triển khai chưa. Nếu một kiểm tra trọng yếu thất bại, job xuất dữ liệu cần dừng hoặc chuyển sang vùng cách ly theo thiết kế.

### 8.3. Vai trò của catalog

Một catalog hữu ích cho phép người dùng tìm **bảng chứa dữ liệu cá nhân**, xác định **người chịu trách nhiệm**, xem **dữ liệu đi từ đâu đến đâu**, biết **quyền truy cập cần xin**, tra **ngày rà soát và chính sách hiện hành**, và theo dõi tác động khi phân loại thay đổi. Catalog còn hỗ trợ kiểm kê tài sản chưa có nhãn hoặc không có owner. Các chức năng này không thay thế IAM, kiểm soát ở query engine hay audit log.

## 9. Bài thực hành: phân loại một luồng khách hàng

**Bối cảnh giả định:** Nhóm dữ liệu đang xây dựng lakehouse cho một ứng dụng thương mại. Dữ liệu đi từ ingestion vào bronze, sau đó chuẩn hóa tại silver và tạo mart cho hỗ trợ khách hàng và báo cáo doanh thu. Dữ liệu mẫu chỉ dùng để học tập, không đại diện cho khách hàng thực.

Các tài sản đầu vào:

| Bảng/topic | Trường | Ghi chú |
| --- | --- | --- |
| **bronze.customer_events** | customer_id, email, phone, national_id, event_time | Sự kiện có thể phát sinh trường mới |
| **bronze.order_events** | order_id, customer_id, amount, order_time | customer_id nối được với bảng khách hàng |
| **bronze.support_tickets** | ticket_id, customer_id, free_text | free_text có thể chứa thông tin do người dùng nhập |
| **silver.customer_profile** | customer_id, email, phone, national_id | Kết quả làm sạch từ customer_events |
| **gold.sales_daily** | day, order_count, total_amount | Tổng hợp theo ngày, chưa có kiểm tra tái nhận diện |

Hai nhóm người dùng gồm **support_agent**, chỉ xử lý khách hàng được phân công khi có ca hỗ trợ hợp lệ, và **sales_analyst**, chỉ cần báo cáo xu hướng doanh thu. Bảng **gold.sales_daily** mới được dự kiến dùng nội bộ.

### Yêu cầu

1. Gắn mức **Public/Internal/Confidential/Restricted** và nhãn loại cho từng trường của **silver.customer_profile**. Nêu rõ vì sao **customer_id** không đương nhiên là dữ liệu công khai.
2. Đề xuất cách phân loại **bronze.support_tickets.free_text** khi chưa quét nội dung; chọn một biện pháp ngăn rò rỉ qua log và bảng tạm.
3. Xây dựng hai chính sách truy cập: **support_agent** xem email khi có ca hợp lệ, và **sales_analyst** chỉ xem **gold.sales_daily**. Nêu điểm thực thi và cách chứng minh quyền đọc bảng gốc không bị bỏ sót.
4. Giả sử schema của **bronze.customer_events** thêm **passport_no** trong một bản tin mới. Mô tả cách phát hiện, cách xử lý trước khi đồng bộ xuống silver, và cách cập nhật catalog/lineage.
5. Đề xuất điều kiện trước khi được giảm nhãn cho **gold.sales_daily** hoặc chia sẻ báo cáo ra bên ngoài.

### Gợi ý tự đối chiếu

| Thành phần | Một cách xử lý phù hợp |
| --- | --- |
| **customer_id** | **Internal + pseudonymous_identifier**; có thể liên kết với email và lịch sử mua hàng, cần giới hạn truy cập |
| **email**, **phone** | **Confidential + pii.direct_identifier**; che hoặc chỉ hiện khi người dùng có quyền và mục đích hợp lệ |
| **national_id** | **Restricted + pii.government_id**; từ chối mặc định, tokenization nếu thực sự cần xử lý |
| **free_text** | Coi là khu vực nhạy cảm chưa xác minh, hạn chế quyền; quét có kiểm soát, tránh log payload nguyên văn |
| **support_agent** | Kiểm tra vai trò + ca được phân công + mục đích đã xác thực; áp masking qua lớp truy cập bắt buộc và audit |
| **sales_analyst** | Chỉ đọc mart đã phê duyệt; không có quyền trực tiếp tới bronze/silver chứa PII |
| **passport_no** mới | Phát hiện schema drift, phân loại Restricted, ngăn phát tán khi chưa được phê duyệt, cập nhật lineage và chính sách downstream |
| **sales_daily** | Giữ **Internal** tới khi có đánh giá nhóm nhỏ/tái nhận diện, kiểm tra dữ liệu bổ trợ và phê duyệt công bố |

Không có một bảng gắn nhãn đúng cho mọi tổ chức. Điều quan trọng là **lý do phân loại có thể giải thích**, **quy tắc có thể thực thi** và **kết quả kiểm tra có thể tái hiện**.

## 10. Kiểm tra chất lượng nhãn và chính sách trong DataOps

Phân loại nhạy cảm cần được đưa vào CI/CD và giám sát vận hành như các kiểm tra chất lượng dữ liệu khác:

| Tình huống kiểm tra | Tín hiệu đạt | Hành động nếu không đạt |
| --- | --- | --- |
| Mô hình mới được publish | Có owner, classification và trạng thái phê duyệt | Chặn publish hoặc đưa vào vùng cách ly |
| Cột mới được thêm vào schema | Có nhãn hợp lệ trước khi cấp truy cập rộng | Tạm gắn mức hạn chế, yêu cầu rà soát |
| Một cột từ nguồn Restricted được sao chép | Nhãn downstream vẫn đủ hạn chế hoặc có phê duyệt giảm mức | Báo lỗi kiểm tra lineage |
| Người dùng thiếu quyền đọc email | Query bị từ chối hoặc trả dữ liệu che như chính sách đã định | Cảnh báo và sửa policy/permission |
| Xuất dữ liệu nhạy cảm ra storage ngoài phạm vi | Export bị ngăn, có sự kiện kiểm toán | Dừng đường xuất và điều tra |
| Quá hạn lưu giữ theo policy | Có bằng chứng xử lý xóa/ẩn và các ngoại lệ hợp lệ | Tạo công việc khắc phục |

**Các chỉ số có thể theo dõi:** tỷ lệ tài sản có owner và classification được phê duyệt, tỷ lệ cột mới đã phân loại trước khi publish, số chính sách không đồng bộ với catalog, số ngoại lệ quá hạn, số truy cập bị từ chối, độ trễ cập nhật nhãn và tỷ lệ test policy thực sự chạy. Tỷ lệ gắn nhãn cao không bảo đảm an toàn nếu nhãn không được nối với điểm thực thi.

Khi thử nghiệm, dùng dữ liệu tổng hợp hoặc giả lập. Một bộ test có ý nghĩa bao gồm cả **negative test**: truy vấn bằng danh tính không có quyền phải bị chặn; nhân viên phân tích không thể lấy cùng trường nhạy cảm bằng đường truy cập khác; bản export và truy vấn qua service account cũng tuân theo chính sách. Đồng thời thử **positive test** để tránh chặn nhầm luồng công việc đã được phê duyệt.

## 11. Lỗi thường gặp và cách xử lý

1. **Chỉ gắn nhãn ở bảng gốc:** bảng staging, cache, materialized view hoặc notebook đã sao chép dữ liệu nhưng không được phân loại. Cách xử lý: gắn tài sản đầu ra với lineage và kiểm tra trước publish.
2. **Coi biến đổi tên/băm là ẩn danh:** dữ liệu vẫn nối hoặc suy luận được. Cách xử lý: đánh giá tái nhận diện và yêu cầu duyệt khi giảm mức.
3. **Tin hoàn toàn vào phát hiện tự động:** dữ liệu từ free_text hoặc tên trường lạ bị bỏ sót. Cách xử lý: kết hợp scan, hiểu biết nghiệp vụ, rà soát và cơ chế cách ly.
4. **Catalog có nhãn nhưng engine chưa thực thi:** mọi người vẫn đọc được bảng gốc. Cách xử lý: kiểm tra quyền thực tế qua tất cả điểm truy cập.
5. **Quyền cố định quá rộng:** một tài khoản được phép đọc toàn bộ PII dù chỉ xử lý một ca. Cách xử lý: thêm điều kiện mục đích, quan hệ với hồ sơ và hạn thời gian.
6. **Bỏ qua thay đổi schema và dữ liệu dẫn xuất:** trường mới đi qua pipeline streaming trước đợt quét định kỳ. Cách xử lý: kiểm tra thay đổi ngay khi ingest, rà soát ảnh hưởng theo lineage.
7. **Ghi nhãn nhạy cảm vào chính log hoặc dashboard:** quá trình phát hiện và kiểm toán vô tình sao chép dữ liệu. Cách xử lý: lưu định danh tài sản, loại phát hiện và bằng chứng đã giảm nhạy cảm thay cho giá trị thô.

## 12. Câu hỏi ôn tập

1. Một bảng không có tên và email nhưng chứa mã khách hàng, ngày sinh và lịch sử địa điểm. Có thể coi bảng là Public không? Những bằng chứng nào cần kiểm tra?
2. Khi catalog báo một cột **Restricted**, những thành phần nào phải tham gia để quyết định này thực sự hạn chế truy vấn?
3. Cần xử lý ra sao nếu một phép JOIN làm đầu ra chứa thêm khả năng nhận diện cá nhân dù các cột đầu vào được gắn nhãn riêng biệt?
4. Vì sao một test **not_null** của dbt không chứng minh rằng column masking đã hoạt động?
5. Bạn sẽ kiểm thử gì khi một trường nhạy cảm mới xuất hiện trong luồng streaming nhưng các dashboard downstream vẫn hoạt động bình thường?

**Điểm cần nhớ:** phân loại giúp hiểu rủi ro; nhãn giúp biểu diễn rủi ro dưới dạng metadata có thể quản trị; chính sách biến hiểu biết đó thành kiểm soát ở những nơi dữ liệu thực sự được đọc, biến đổi và xuất đi. Một hệ thống Data Engineering đáng tin cậy duy trì cả ba xuyên suốt vòng đời dữ liệu, kèm lineage, kiểm thử và bằng chứng kiểm toán.
