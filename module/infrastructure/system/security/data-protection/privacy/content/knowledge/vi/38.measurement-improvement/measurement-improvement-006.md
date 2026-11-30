# Số bản sao chưa được lập bản đồ: Đo lường và giảm vùng mù dữ liệu cá nhân

## 1. Vì sao phải đo số bản sao chưa được lập bản đồ?

Một doanh nghiệp có cơ sở dữ liệu khách hàng được bảo vệ và ghi rõ trong hồ sơ quản trị dữ liệu. Nhưng cùng tập thông tin đó còn tồn tại trong **file CSV do nhân viên xuất ra**, **bản sao database phục vụ thử nghiệm**, **cache**, **log API**, **bảng phân tích**, **bản backup** và **kho dữ liệu của nhà cung cấp**. Nếu chỉ nhìn vào cơ sở dữ liệu chính, tổ chức có thể tin rằng đã kiểm soát được dữ liệu cá nhân dù thực tế không biết hết dữ liệu đang nằm ở đâu, ai truy cập được, dùng cho mục đích nào và khi nào cần xóa.

Chỉ số **số bản sao chưa được lập bản đồ** giúp nhận biết những vùng mù này. Nó không chỉ phản ánh mức độ hoàn thiện của một bảng inventory; nó cho thấy rủi ro thực tế của việc **thu thập vượt mục đích, chia sẻ ngoài ý muốn, lưu giữ quá hạn, không đáp ứng được yêu cầu quyền của chủ thể dữ liệu hoặc bỏ sót dữ liệu khi xảy ra sự cố**.

Bài học thuộc chương **Đo lường và cải tiến** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Mục tiêu của module là bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, quản lý chia sẻ, lưu giữ và xóa dữ liệu, thực hiện quyền của chủ thể và đánh giá tác động quyền riêng tư. Để thực hiện **Privacy by Design**, tổ chức cần biết không chỉ dữ liệu được tạo tại đâu mà còn **mọi bản sao và nơi phát sinh dữ liệu dẫn xuất** có thể được sử dụng hoặc liên kết lại với cá nhân.

Sau bài học, người học có thể:

1. Định nghĩa rõ **bản sao dữ liệu cá nhân**, **bản sao đã lập bản đồ** và **bản sao chưa lập bản đồ**.
2. Xây dựng phép đo có **phạm vi, đơn vị đếm, nguồn phát hiện, thời điểm và giới hạn độ bao phủ**.
3. Phát hiện bản sao qua data lineage, inventory, cloud, API, log, backup, phân tích, SaaS và thiết bị đầu cuối.
4. Tính KPI theo nhóm rủi ro và phân tích xu hướng mà không hiểu sai hiện tượng **càng tìm kỹ càng phát hiện nhiều bản sao**.
5. Chuyển kết quả phát hiện thành hành động xác minh, giảm thu thập, hạn quyền, hợp nhất, xóa và ngăn tái diễn.
6. Tôn trọng quyền riêng tư ngay trong hoạt động dò tìm và lập bản đồ dữ liệu.

> **Lưu ý:** Không có một ngưỡng “số bản sao chưa lập bản đồ tối đa” chung cho mọi tổ chức hoặc mọi khuôn khổ pháp lý. Cách đếm, mức ưu tiên và thời hạn xử lý phải dựa trên loại dữ liệu, mục đích, hệ thống, nghĩa vụ lưu giữ, mức độ nhạy cảm và rủi ro đối với cá nhân.

## 2. Các khái niệm cần phân biệt

### 2.1. Bản sao dữ liệu cá nhân là gì?

Trong bài này, một **bản sao (data copy/instance)** là một hiện thân có thể xác định riêng của dữ liệu cá nhân hoặc tập dữ liệu liên kết được tới cá nhân, tồn tại tại một vị trí hoặc phạm vi quản trị có ý nghĩa đối với quyền truy cập, mục đích, lưu giữ và xóa. Bản sao có thể là:

- Bản sao đọc của database (read replica), snapshot hoặc backup.
- Tập dữ liệu ETL, staging, bảng trong data warehouse, kết quả truy vấn được materialize.
- File CSV, Excel, JSON, báo cáo PDF hoặc tệp trích xuất do một tác vụ tạo ra.
- Cache, search index, queue, dead-letter queue hoặc bộ đệm chứa payload cá nhân.
- Log ứng dụng, log gateway, bản trace hoặc sự kiện phân tích chứa định danh và hành vi cá nhân.
- Bộ dữ liệu gửi nhà cung cấp, dịch vụ phân tích, đối tác thanh toán hoặc đơn vị hỗ trợ.
- Bản lưu cục bộ trên máy nhân viên, thư mục chia sẻ, notebook phân tích hoặc môi trường thử nghiệm.
- Dữ liệu dẫn xuất vẫn có thể liên kết với cá nhân, chẳng hạn hồ sơ sở thích, điểm dự đoán hoặc mã định danh giả.

**Không phải mọi bản ghi cùng giá trị là một bản sao độc lập.** Ví dụ, 100 hàng trong một bảng khách hàng không nhất thiết được đếm thành 100 bản sao. Nếu đo theo cấp **dataset instance**, một bảng hoặc một snapshot có thể được coi là một bản sao; nếu đo theo cấp **artifact**, mỗi file export độc lập có thể là một bản sao. Phải công bố đơn vị đếm và duy trì nhất quán.

### 2.2. “Đã lập bản đồ” khác với “được phát hiện”

| Trạng thái | Ý nghĩa | Đã đủ để coi là mapped? |
|---|---|---|
| **Chưa biết sự tồn tại** | Chưa có tín hiệu nào trong nguồn quan sát | Không thể đếm trực tiếp; là vùng mù của độ bao phủ |
| **Đã phát hiện** | Có bằng chứng một artifact/tập dữ liệu tồn tại | Chưa; chỉ biết có bản sao |
| **Đang xác minh** | Cần xác định nội dung, chủ sở hữu, mục đích hoặc nguồn | Chưa |
| **Đã lập bản đồ** | Có liên kết xác minh được tới nguồn, luồng, owner, mục đích, vị trí, bên nhận, quyền và vòng đời phù hợp | Có, trong phạm vi đã định nghĩa |
| **Ngoài phạm vi** | Có căn cứ cho thấy artifact không chứa dữ liệu cá nhân hoặc nằm ngoài phạm vi đã phê duyệt | Loại khỏi mẫu số, giữ lý do và bằng chứng |
| **Đã xử lý/xóa** | Bản sao được hợp nhất, hủy theo chính sách hoặc không còn tồn tại | Không còn trong số bản sao đang hoạt động; cần lưu dấu xử lý thích hợp |

Một file được gắn nhãn **personal-data** nhưng không ai biết ai tạo, dữ liệu đến từ đâu hay giữ bao lâu **chưa phải bản sao đã được lập bản đồ đầy đủ**. Ngược lại, một bản backup có owner, danh mục dữ liệu, vị trí, lịch giữ và quy trình phục hồi/xóa có thể đã được quản trị tốt dù thường không được truy vấn như một bảng nghiệp vụ.

### 2.3. Phân biệt “bản sao”, “nguồn dữ liệu” và “đường truyền”

- **Nguồn dữ liệu (source):** hệ thống hoặc tập dữ liệu phát sinh/được coi là nơi quản lý chính cho một mục đích.
- **Bản sao (copy):** một hiện thân khác hoặc bản dẫn xuất của dữ liệu, có thể cần chính sách vòng đời riêng.
- **Đường truyền (data flow):** hành động hoặc kênh chuyển dữ liệu từ nguồn sang đích; chưa chắc tạo bản lưu tồn tại lâu dài.
- **Bản đồ dữ liệu (data map/lineage):** mô tả các nguồn, bản sao, luồng, chủ thể, mục đích, quyền, bên nhận và vòng đời.
- **Inventory:** danh mục tài sản và metadata; là đầu vào quan trọng nhưng không tự bảo đảm đường truyền và quan hệ nguồn–đích đã được kiểm chứng.

Một API gọi dữ liệu theo thời gian thực có thể không tạo bản sao mới; nhưng API đó có thể ghi cache, log hoặc gửi sự kiện tới bên thứ ba. Khi kiểm kê, cần quan sát cả **đường truyền lẫn các bản sao thực sự tồn tại**.

## 3. Định nghĩa chỉ số thật chính xác trước khi đếm

Để hai kỳ đo có thể so sánh, thống nhất:

1. **Đơn vị đếm:** dataset instance, artifact hay nhóm bản sao thuộc cùng chính sách; không trộn tùy ý.
2. **Biên hệ thống:** ứng dụng, môi trường, tenant, khu vực và nhà cung cấp nào được tính.
3. **Phân loại dữ liệu:** dữ liệu cá nhân theo chính sách và luật áp dụng, kể cả dữ liệu giả định danh còn liên kết được.
4. **Trạng thái tồn tại:** active, archived, backup, pending deletion hay disposed.
5. **Điều kiện mapped:** các thuộc tính và bằng chứng nào bắt buộc để công nhận một bản sao đã lập bản đồ.
6. **Cửa sổ thời gian:** số lượng tại một mốc (snapshot) hay số bản sao mới được phát hiện trong một khoảng.
7. **Phương pháp khử trùng lặp:** khóa nào giúp tránh đếm cùng một artifact hai lần do nhiều công cụ cùng phát hiện.
8. **Độ bao phủ:** những nguồn nào đã được quét, không thể quét hoặc chưa có công cụ quan sát.

Nếu không chốt những quy ước này, một nhóm có thể báo “3 bản sao chưa lập bản đồ” theo cấp database, nhóm khác báo “30.000 bản sao” vì đếm từng file object, khiến chỉ số khó sử dụng trong quyết định quản trị.

### 3.1. Bộ tiêu chí tối thiểu để xác nhận “đã lập bản đồ”

| Thuộc tính | Câu hỏi | Bằng chứng có thể dùng |
|---|---|---|
| Định danh và vị trí | Bản sao nào, ở hệ thống/kho nào, thuộc môi trường và tenant nào? | Inventory ID, resource ARN/ID, object prefix, table ID |
| Phân loại | Nó chứa nhóm dữ liệu cá nhân nào? | Schema, data classification, kết quả kiểm tra mẫu có kiểm soát |
| Nguồn và lineage | Nó được tạo từ nguồn/dịch vụ nào, theo job nào? | ETL job, export ID, event topic, backup policy |
| Owner và trách nhiệm | Ai chịu trách nhiệm xử lý, bảo mật và xóa? | Asset owner, team, runbook, danh sách phân quyền |
| Mục đích và căn cứ | Vì sao bản sao tồn tại và hoạt động xử lý nào cho phép? | Processing inventory, policy reference, phê duyệt hoặc hợp đồng |
| Đường chia sẻ và bên nhận | Ai hoặc dịch vụ nào có thể truy cập hoặc nhận tiếp? | IAM, consumer list, vendor contract, transfer configuration |
| Lưu giữ và xóa | Khi nào hết hạn, cơ chế xóa ở đâu, xử lý backup/replica thế nào? | Retention rule, lifecycle job, kết quả thử/xác nhận |
| Hiệu lực kiểm soát | Phân quyền, mã hóa, giám sát có thực sự áp dụng? | Kiểm tra quyền hiệu lực, cấu hình runtime, audit và test |

**Có thể phân cấp độ hoàn thiện** (ví dụ phát hiện → gán owner → map luồng → kiểm chứng toàn vòng đời), nhưng chỉ đánh dấu **mapped** khi đạt ngưỡng chất lượng thống nhất. Tránh cách làm chỉ cần nhập tên file vào spreadsheet là chuyển trạng thái sang “đã lập bản đồ”.

## 4. Công thức đo và ý nghĩa của từng chỉ số

Tại thời điểm đo T, với **phạm vi S** và đơn vị đếm đã thống nhất:

**Số bản sao chưa lập bản đồ (N_unmapped):**

\[
N_{\text{unmapped}}(S,T)=\left|\left\{c\in D(S,T):\ \operatorname{personal}(c)\land\neg\operatorname{mapped}(c)\right\}\right|
\]

Trong đó:

- **D(S,T):** tập những bản sao đã được phát hiện và khử trùng lặp, còn thuộc phạm vi xử lý tại thời điểm T.
- **personal(c):** bản sao được xác định chứa dữ liệu cá nhân hoặc có căn cứ đáng tin cho thấy dữ liệu có thể liên kết cá nhân; bản ghi nghi vấn cần trạng thái xác minh riêng.
- **mapped(c):** bản sao đã đáp ứng các tiêu chí lập bản đồ được tổ chức phê duyệt.

**Tỷ lệ bản sao chưa lập bản đồ trên tập đã phát hiện:**

\[
R_{\text{unmapped}}=\frac{N_{\text{unmapped}}}{N_{\text{mapped}}+N_{\text{unmapped}}}\times100\%
\]

Chỉ tính khi mẫu số khác 0, các nhóm có cùng phạm vi và trạng thái đã được xác minh đủ để phân loại.

**Quan trọng:** N_unmapped là số bản sao **đã biết nhưng chưa map đủ**. Nó **không bằng số bản sao chưa hề được phát hiện**. Tỷ lệ trên chỉ phản ánh **tập đã phát hiện**, không phải toàn bộ thực tế nếu độ bao phủ kém.

### 4.1. Chỉ số đồng hành bắt buộc

| Chỉ số | Định nghĩa gợi ý | Tại sao cần? |
|---|---|---|
| **N_unmapped** | Số bản sao cá nhân đang tồn tại/được quản lý nhưng thiếu map theo tiêu chí | Định lượng backlog rủi ro |
| **R_unmapped_detected** | N_unmapped / tổng bản sao cá nhân đã phân loại trong phạm vi phát hiện | So sánh tương đối trong điều kiện coverage gần nhau |
| **Coverage nguồn** | Số nguồn/hệ thống đã kiểm tra / số nguồn/hệ thống đã xác định nằm trong phạm vi | Chống kết luận sai do quét không đủ |
| **N_suspected** | Số artifact nghi chứa dữ liệu cá nhân nhưng chưa xác minh | Không giấu vùng chưa biết bằng cách loại khỏi chỉ số |
| **N_unknown_sources** | Số nguồn trong phạm vi chưa thể kiểm kê bản sao | Minh bạch giới hạn của KPI |
| **Age_unmapped** | Thời gian từ lúc bản sao được phát hiện đến lúc có map hợp lệ hoặc được xử lý | Nhận diện backlog tồn đọng |
| **New_unmapped** | Số bản sao chưa map phát hiện mới trong kỳ | Theo dõi tốc độ phát sinh/vùng mù mới |
| **Resolved_unmapped** | Số bản sao được xác minh, lập bản đồ hoặc xóa hợp lệ trong kỳ | Đo khả năng giảm backlog |
| **Repeat_findings** | Số sai lệch cùng nguyên nhân tái xuất hiện | Đánh giá hiệu lực cải tiến |
| **Unmapped_high_risk** | Số bản sao chưa map chứa dữ liệu rủi ro cao hoặc có quyền quá rộng | Ưu tiên xử lý theo tác động tới cá nhân |

Nếu toàn bộ 10 hệ thống trong inventory đều được quét, coverage theo hệ thống là 100% **trong inventory đã biết**, nhưng chưa chứng minh không tồn tại **shadow IT** hoặc nhà cung cấp chưa đưa vào inventory. Báo cáo phải nêu ranh giới này.

### 4.2. Chỉ số tại một mốc và chỉ số theo dòng chảy

Không nên gộp:

- **Backlog tại ngày chốt:** bản sao chưa map vẫn tồn tại tại cuối kỳ.
- **Bản sao mới phát hiện trong kỳ:** có thể đã tồn tại từ nhiều tháng trước.
- **Bản sao mới được tạo trong kỳ:** đo hành vi sinh bản sao của hệ thống.
- **Bản sao đã giải quyết trong kỳ:** bao gồm map đủ hoặc loại bỏ theo quy trình.

Một bản sao được phát hiện tháng 11 nhưng tạo từ tháng 7 là **newly discovered**, không nhất thiết là **newly created**. Trường metadata nên lưu riêng hai mốc.

## 5. Những nơi dễ tạo ra bản sao bị bỏ sót

| Nguồn phát sinh | Ví dụ bản sao | Cách phát hiện | Rủi ro điển hình |
|---|---|---|---|
| Database và replica | Read replica, clone, snapshot tạm | Inventory DB, job backup, lịch sử cấp instance | Quyền truy cập và lịch giữ khác DB chính |
| Backup và khôi phục | Backup định kỳ, bản thử restore | Backup catalog, lifecycle, restore history | Dữ liệu đã xóa tái xuất hiện sau restore |
| Object storage | CSV export, file báo cáo, ảnh giấy tờ | Bucket inventory, object metadata, event tạo file | ACL public, signed URL tồn lâu |
| API và microservice | Cache response, payload được lưu tạm | API contract, tracing đã giảm dữ liệu, code path | Bản rõ trong cache, sai tenant |
| Queue và DLQ | Message chứa email, ID, số giao dịch | Schema registry, queue retention, consumer map | Retry hoặc replay sau khi đã phản đối/xóa |
| Log và APM | Request body, query string, token, trace | Logging config, canary test, DLP discovery | Tạo kho dữ liệu nhạy cảm thứ hai |
| BI và analytics | Bảng materialized, dữ liệu thô, notebook | Catalog, ETL lineage, query history, workspace inventory | Profiling, chia sẻ rộng, giữ quá hạn |
| Môi trường thử nghiệm | Database restore, seed từ production | CI/CD logs, snapshot inventory, test dataset catalog | Bảo vệ yếu hơn production |
| Email và tài liệu cộng tác | File đính kèm, bảng tính, link tải | DLP, inventory workspace theo quyền | Chia sẻ ngoài nhóm, bản sao khó xóa |
| Thiết bị đầu cuối | Downloads, thư mục đồng bộ, cache ứng dụng | Endpoint inventory, chính sách DLP được phép | Thiết bị mất, quyền sao chép khó kiểm soát |
| SaaS và nhà cung cấp | Dataset do vendor nhận và lưu | DPA/hợp đồng, cấu hình tích hợp, xác nhận vendor | Khó xác định vùng lưu, xử lý phụ và xóa |
| ML/AI pipeline | Dataset huấn luyện, feature store, đánh giá mô hình | Registry, job lineage, artifact store | Dữ liệu dẫn xuất gắn cá nhân, vòng đời khó truy |
| Search và indexing | Search index, autocomplete, cache truy vấn | Index catalog, job đồng bộ, TTL | Dữ liệu vẫn tìm được sau xóa nguồn |
| Báo cáo vận hành | File tạm, ticket hỗ trợ, ảnh chụp màn hình | Kho tài liệu, hệ thống ticket, export audit | Số định danh/bằng chứng bị giữ sai chỗ |

Đây là danh mục gợi ý để thiết kế phương pháp tìm kiếm, **không phải hướng dẫn quét trái thẩm quyền** vào hộp thư cá nhân hoặc thiết bị riêng. Hoạt động discovery phải được phê duyệt, giới hạn mục đích, quyền truy cập và mức dữ liệu thu.

## 6. Bắt đầu bằng bản đồ nguồn và đường sinh bản sao

Để biết bản sao nào chưa map, trước hết cần sơ đồ mô tả **đường sinh bản sao**: nơi xuất dữ liệu, job chuyển đổi, dịch vụ nhận, vùng lưu và quy trình xóa. Sơ đồ nên chứa cả luồng được dự kiến và luồng phát hiện thực tế.

~~~mermaid
flowchart LR
    A[(Cơ sở dữ liệu chính)] --> B[API nghiệp vụ]
    A --> C[ETL / CDC]
    A --> D[Backup và snapshot]
    B --> E[File xuất theo yêu cầu]
    B --> F[Log / Cache / Queue]
    C --> G[(Data warehouse)]
    G --> H[Dashboard / Notebook]
    E --> I[Email / Shared drive]
    C --> J[Đối tác phân tích]
    K[Inventory và chính sách] -. đối chiếu .-> A
    K -. đối chiếu .-> D
    K -. đối chiếu .-> E
    K -. đối chiếu .-> G
    K -. đối chiếu .-> J
    L[Discovery và bằng chứng] -. tìm bản sao .-> F
    L -. tìm bản sao .-> I
    L -. cập nhật .-> K
~~~

Một file export đã biết nhưng không rõ owner, vị trí chia sẻ và lịch xóa là **bản sao cần map tiếp**. Một bản sao nhận bởi nhà cung cấp mà hồ sơ chỉ ghi “đã gửi dữ liệu cho vendor” cũng có thể chưa đáp ứng các thuộc tính tối thiểu: tập dữ liệu nào, mục đích, bên xử lý phụ, khu vực và điều kiện xóa.

### 6.1. Data lineage không tự động hoàn hảo

Một số công cụ lineage chỉ đọc được SQL/ETL có cấu trúc; chúng có thể bỏ qua:

- Nhân viên tải file xuống máy, đổi tên và gửi bằng email.
- Thao tác thủ công sao chép bảng sang notebook hoặc bảng tính.
- Công cụ SaaS tự lưu bản sao nội bộ không lộ ra trong pipeline.
- Log/debug ghi payload ngoài đường dữ liệu nghiệp vụ.
- Sao lưu tạo bản snapshot mới không được gắn lineage của hệ thống chính.

Vì vậy nên kết hợp **lineage tự động, inventory, audit sự kiện, cấu hình và xác minh của owner**. Không xem một sơ đồ đầy đủ về mặt hình thức là chứng cứ chắc chắn mọi bản sao đều được phát hiện.

## 7. Quy trình phát hiện và xác minh bản sao

### 7.1. Chuỗi thao tác tham chiếu

~~~mermaid
flowchart TD
    A[Chốt phạm vi và mục đích đo] --> B[Lập danh sách nguồn / hệ thống / chủ sở hữu]
    B --> C[Thu metadata và dấu hiệu từ nguồn được phép]
    C --> D[Khử trùng lặp, xác minh nghi chứa dữ liệu cá nhân]
    D --> E{Là bản sao dữ liệu cá nhân trong phạm vi?}
    E -->|Không, có bằng chứng| F[Loại khỏi phép đo, lưu lý do]
    E -->|Chưa rõ| G[Nghi vấn, cần phân loại có kiểm soát]
    E -->|Có| H[Đối chiếu lineage, owner, purpose, retention]
    H --> I{Đủ tiêu chí mapped?}
    I -->|Đủ| J[Mapped, gắn evidence và ngày xác minh]
    I -->|Thiếu| K[Unmapped, ghi thuộc tính còn thiếu và mức rủi ro]
    K --> L[Gán owner, chọn biện pháp map / hợp nhất / xóa]
    L --> M[Xác minh hành động và ngăn tái diễn]
    J --> N[Dashboard kèm độ bao phủ]
    M --> N
    G --> N
~~~

### 7.2. Các bước thực hiện cụ thể

1. **Chốt tiêu chí:** xác định dataset/copy thuộc phạm vi, người chịu trách nhiệm đo và những hệ thống chưa thể quét.
2. **Lập inventory nguồn:** DB, storage, log, queue, analytics, backup, tài liệu cộng tác, SaaS, thiết bị được phép quản trị và pipeline ML.
3. **Thu metadata trước:** tên tài nguyên, kích thước, schema, tag, owner, thời điểm tạo, ACL, nguồn tạo, đường đồng bộ và TTL. Không lấy toàn bộ bản rõ ngay.
4. **Phát hiện có kiểm soát:** dùng catalog, data classification, DLP, job audit và chính sách theo dữ liệu; xác minh nghi vấn bằng mẫu nhỏ khi cần.
5. **Khử trùng lặp:** gắn các phát hiện cùng một artifact vào một copy ID; tách các phiên bản hoặc bản sao độc lập theo chính sách đo.
6. **Truy nguồn và mục đích:** đối chiếu job tạo, request export, người gọi, hợp đồng và nơi nhận.
7. **Xác định trạng thái:** mapped, unmapped, suspected, out of scope hoặc disposed; ghi bằng chứng cho kết luận.
8. **Gán trách nhiệm và ưu tiên:** phân loại độ nhạy cảm, quyền truy cập, tuổi dữ liệu, quy mô và khả năng xóa.
9. **Khắc phục rồi kiểm chứng:** map đầy đủ nếu bản sao hợp lệ, hoặc xóa/hợp nhất/chặn sinh thêm nếu không cần.
10. **Đo lại:** số còn tồn tại và số mới phát hiện, độ bao phủ, độ tuổi backlog, xu hướng và phát sinh lặp lại.

### 7.3. Cần xử lý nghi vấn cẩn thận

Một tên file như **customer_export_final.csv** có thể không chứa dữ liệu cá nhân hoặc có thể chứa bản dữ liệu giả. Ngược lại, một bảng đặt tên **metrics_daily** có thể có ID người dùng. Việc phân loại chỉ dựa vào tên dễ tạo false positive/false negative.

Nếu chưa xác minh an toàn, giữ trạng thái **suspected** với độ tin cậy và người phụ trách; không tùy tiện ghi **mapped** hoặc loại khỏi phép đo. Các thử nghiệm phân loại nên giới hạn quyền đọc và tránh xuất dữ liệu nhạy cảm sang công cụ discovery chưa được phê duyệt.

## 8. Chọn đơn vị đếm và khử trùng lặp đúng cách

### 8.1. Một bản sao hay nhiều bản sao?

| Tình huống | Gợi ý cách đếm theo cấp dataset instance | Lưu ý |
|---|---|---|
| Bảng DB có 50.000 dòng khách hàng | Một dataset instance | Không đếm 50.000 hàng thành bản sao |
| Read replica ở vùng khác | Một bản sao độc lập | Khác vị trí, quyền và vòng đời |
| Snapshot DB theo từng ngày | Mỗi snapshot còn tồn tại là một instance nếu cấp đo là snapshot | Có thể nhóm theo backup set để phân tích bổ sung; phải công bố quy ước |
| Cùng file trên cloud được phát hiện bởi DLP và storage inventory | Một copy ID với hai nguồn phát hiện | Tránh cộng đôi |
| File CSV xuất rồi nhân viên tải xuống máy | Hai bản sao nếu file cloud và bản local được quản trị như hai vị trí độc lập | Mỗi bản có quyền/lifecycle khác nhau |
| File được đổi tên nhưng không di chuyển | Thường vẫn là một instance | Xác minh bằng ID object, version hoặc lineage |
| File được copy sang shared drive | Bản sao mới | Có đường chia sẻ/retention riêng |
| Một dataset phân tích chứa trường đã pseudonymize | Vẫn có thể là một bản sao cá nhân | Xác định khả năng liên kết, không gọi tự động là vô danh |
| Một job tạo nhiều partition cùng chung policy | Theo quy ước có thể là một nhóm dataset instance với partition inventory | Giữ thêm số partition/artifact phụ trợ để tránh che mất rủi ro |

Nên duy trì **hai cấp độ bổ trợ** khi hạ tầng nhiều đối tượng:

- **Logical copy group:** cùng dataset, owner, mục đích, hệ thống và chính sách vòng đời.
- **Physical/artifact instance:** từng snapshot, file, bảng, bản lưu hoặc vị trí độc lập có thể tồn tại/quản trị riêng.

Chỉ số chính phải ghi rõ cấp nào được dùng; có thể báo thêm cả hai để nhìn ra rủi ro. Số lượng artifact từ backup tự động không nên làm lu mờ vài bản sao dữ liệu trẻ em được chia sẻ ngoài quyền.

### 8.2. Khóa định danh ổn định

Một copy ID có thể được tạo từ ID tài nguyên đã được hệ thống cung cấp kết hợp môi trường và version; đừng coi đường dẫn hoặc tên file là khóa duy nhất vì chúng có thể đổi hoặc được tái sử dụng. Ví dụ:

~~~text
copy_id = inventory-assigned-stable-id
resource_id = cloud-resource-or-database-object-id
instance_version = object-generation-or-snapshot-id
environment = production | staging | development
logical_group_ref = customer-contact-export
~~~

Những trường này là metadata minh họa. Nếu dùng fingerprint hoặc hash để so bản sao, phải bảo vệ chúng khi có khả năng liên kết đến người và tránh coi nội dung hai file giống byte là bằng chứng chúng có cùng quyền hoặc vòng đời.

## 9. Thiết kế bản ghi inventory có thể kiểm toán

Một bản ghi tối thiểu nên đủ để truy về bằng chứng, xác minh quyền và chọn hành động, nhưng không chứa dữ liệu cá nhân bản rõ.

~~~yaml
# Ví dụ giả định; không dùng định danh khách hàng thật
copy_id: COPY-DEMO-024
logical_group_ref: learner-contact-export
resource_ref: storage-demo/export-2026-11-18
source_system_ref: student-service
created_by_process_ref: support-export-job
environment: production
location_category: object-storage
data_categories:
  - learner_contact
  - guardian_contact
includes_children_data: true
classification_confidence: confirmed
first_detected_at_utc: "2026-11-20T08:40:00Z"
created_at_utc: "2026-11-18T10:00:00Z"
last_verified_at_utc: "2026-11-30T02:00:00Z"
mapping:
  state: unmapped
  missing:
    - accountable_owner
    - approved_purpose_ref
    - retention_rule_ref
  data_flow_ref: null
controls:
  external_access: unknown
  encryption: enabled
  deletion_capability: pending_verification
evidence_refs:
  - EVID-DEMO-331
disposition:
  action: investigate_and_restrict
  owner_ref: privacy_data_owner_demo
  target_review_date: "2026-12-05"
  completed_at_utc: null
~~~

**Không bắt buộc đặt mọi thuộc tính ở một file YAML.** Hệ thống thật thường tách inventory, data catalog, quyền IAM, đăng ký hoạt động xử lý và bảng risk/finding. Điều quan trọng là **liên kết ổn định** giữa các nguồn và giữ được lịch sử đổi trạng thái. Những ID tham chiếu không nên đưa đến dữ liệu cá nhân nếu người đọc không có quyền.

### 9.1. Các trường cần được kiểm tra chất lượng

- **Owner** phải có trách nhiệm rõ, không chỉ là tài khoản hệ thống tự động.
- **Purpose** phải dẫn tới hoạt động xử lý được xác định; “analytics” chung chung có thể chưa đủ.
- **Retention** phải khớp loại dữ liệu và vị trí, kể cả phiên bản cũ, backup hoặc dữ liệu dẫn xuất nếu có.
- **Data flow** cần chỉ rõ nguồn/đích và cơ chế sinh bản sao; không đoán từ tên file.
- **Access scope** cần phản ánh quyền **hiệu lực**, không chỉ nhãn “private”.
- **Evidence** phải có nguồn, mốc thời gian và giới hạn; kiểm tra theo lịch nếu cấu hình có thể thay đổi.
- **Disposed** phải có bằng chứng xóa/hợp nhất, không tự chuyển trạng thái chỉ vì đã đóng ticket.

## 10. Ví dụ SQL tính KPI từ inventory

Giả sử môi trường đo có bảng quản trị **privacy_copy_inventory** với một hàng cho mỗi copy ID duy nhất ở mốc báo cáo, đã khử trùng lặp. Các cột gồm **copy_id, as_of_date, in_scope, contains_personal_data, lifecycle_status, mapping_status, risk_tier**. Bảng này là **mô hình giả định phục vụ học tập**, không phải schema được cung cấp của bất kỳ hệ thống nào.

Định nghĩa:

- **contains_personal_data = TRUE:** đã phân loại xác nhận là dữ liệu cá nhân.
- **lifecycle_status = 'active':** bản sao còn tồn tại và thuộc phạm vi xử lý; backup/archived vẫn được tính nếu chính sách quy định là active trong inventory.
- **mapping_status = 'mapped' hoặc 'unmapped':** đã kiểm tra theo bộ tiêu chí thống nhất.
- **mapping_status = 'suspected':** được báo riêng, chưa đưa vào tỷ lệ đã xác nhận.
- **as_of_date:** kỳ chụp ảnh inventory; cùng một copy ID ở nhiều ngày được tính riêng từng kỳ, không cộng chéo.

~~~sql
-- SQL minh họa cho hệ quản trị có hỗ trợ COUNT ... FILTER (ví dụ PostgreSQL).
-- Dữ liệu đầu vào là metadata quản trị, không phải bảng chứa hồ sơ cá nhân.
WITH scope_rows AS (
    SELECT DISTINCT
        copy_id, mapping_status, risk_tier
    FROM privacy_copy_inventory
    WHERE as_of_date = DATE '2026-11-30'
      AND in_scope = TRUE
      AND contains_personal_data = TRUE
      AND lifecycle_status = 'active'
),
totals AS (
    SELECT
        COUNT(*) FILTER (WHERE mapping_status = 'mapped') AS mapped_count,
        COUNT(*) FILTER (WHERE mapping_status = 'unmapped') AS unmapped_count,
        COUNT(*) FILTER (WHERE mapping_status = 'suspected') AS suspected_count,
        COUNT(*) FILTER (
            WHERE mapping_status = 'unmapped' AND risk_tier = 'high'
        ) AS high_risk_unmapped_count
    FROM scope_rows
)
SELECT
    mapped_count,
    unmapped_count,
    suspected_count,
    high_risk_unmapped_count,
    ROUND(
        100.0 * unmapped_count
        / NULLIF(mapped_count + unmapped_count, 0),
        2
    ) AS unmapped_pct_of_confirmed
FROM totals;
~~~

**Điều kiện áp dụng ví dụ:** bảng inventory phải bảo đảm mỗi copy ID tại một kỳ chỉ có một trạng thái đáng tin cậy. **SELECT DISTINCT** trên nhiều thuộc tính sẽ không tự khử được hai trạng thái mâu thuẫn của cùng copy ID; cần giải quyết xung đột nguồn ở bước ingestion, chẳng hạn chọn bản ghi hiệu lực đã được xác minh theo quy tắc định trước. Nếu dữ liệu còn thiếu phân loại, số liệu phải thể hiện nhóm **pending classification/unknown**, không âm thầm loại tất cả khỏi mẫu số.

### 10.1. Tránh tạo KPI “đẹp” bằng cập nhật trạng thái không có bằng chứng

Khi một bản sao chưa map được gắn owner và chuyển sang mapped nhưng **vẫn không rõ nơi dữ liệu đi tiếp hoặc thời hạn lưu**, KPI sẽ giảm trên dashboard mà rủi ro thực tế chưa giảm. Nên yêu cầu **mapping completeness test** và lưu lịch sử ai đổi trạng thái, dựa trên bằng chứng gì, vào thời điểm nào.

## 11. Ví dụ tính chỉ số và diễn giải xu hướng

Giả sử một tổ chức chốt báo cáo cuối tháng, phát hiện **40 bản sao dữ liệu cá nhân còn tồn tại** trong phạm vi đo, đã khử trùng lặp và xác nhận:

| Nhóm | Số bản sao |
|---|---:|
| Đã lập bản đồ đủ tiêu chí | 31 |
| Đã phát hiện nhưng chưa lập bản đồ đủ | 9 |
| Tổng đã phân loại xác nhận trong phạm vi | 40 |

Khi đó:

- **N_unmapped = 9 bản sao**.
- **R_unmapped_detected = 9 / 40 × 100% = 22,5%**.

Trong 9 bản sao chưa map:

| Loại thiếu sót | Số bản sao | Hướng ưu tiên |
|---|---:|---|
| Không xác định owner/mục đích | 3 | Xác minh nguồn tạo và người chịu trách nhiệm |
| Thiếu retention hoặc bằng chứng xóa | 2 | Kiểm tra lifecycle, bản sao và nghĩa vụ giữ |
| Không rõ bên nhận/quyền truy cập | 2 | Kiểm tra IAM, chia sẻ và tích hợp đối tác |
| Không rõ lineage nguồn–đích | 2 | Truy từ export job, ETL, sự kiện và audit |

Các nhóm này được giả định **không chồng lấn** để tổng bằng 9. Trong thực tế một bản sao có thể thiếu nhiều thuộc tính; dashboard cần cho phép **nhiều lý do thiếu trên cùng copy ID**, còn chỉ số N_unmapped vẫn đếm **mỗi bản sao một lần**.

### 11.1. Vì sao số tăng có thể là tiến bộ?

Tháng trước phát hiện 25 bản sao, trong đó 6 chưa map. Tháng này phát hiện 40 bản sao, trong đó 9 chưa map. N_unmapped tăng từ 6 lên 9, nhưng có thể vì đội mới kiểm kê thêm kho BI và shared drive. Chưa thể kết luận kiểm soát trở nên tệ hơn.

Cần xem đồng thời:

- **Coverage nguồn** thay đổi bao nhiêu?
- **Số bản sao chưa map được giải quyết** trong kỳ?
- **Số bản sao mới được tạo trái quy trình** hay chỉ mới được phát hiện?
- **Số bản sao rủi ro cao** tăng hay giảm?
- **Tuổi của backlog** thay đổi ra sao?
- Có thay đổi **đơn vị đếm hoặc bộ tiêu chí mapped** không?

Khi phương pháp thay đổi, ghi **measurement_version** và giải thích sự đứt đoạn số liệu; có thể tính lại một baseline so sánh bằng cùng phương pháp nếu khả thi. Không sửa số liệu kỳ trước chỉ để tạo đường xu hướng đẹp.

### 11.2. Độ bao phủ phải xuất hiện bên cạnh tỷ lệ

Ví dụ báo cáo:

> “Tại 30/11/2026, 9/40 bản sao dữ liệu cá nhân đã xác nhận trong các nguồn được kiểm tra chưa được lập bản đồ đủ (22,5%). Độ bao phủ theo danh sách hệ thống đã biết là 8/10; hai nguồn SaaS chưa có bằng chứng kiểm kê. Số liệu không đại diện cho các bản sao chưa phát hiện trong hai nguồn đó hoặc shadow IT ngoài inventory.”

Cách trình bày này **đúng hơn** câu “22,5% dữ liệu cá nhân của công ty chưa quản lý”, vì mẫu số 40 chỉ thuộc tập đã biết.

## 12. Ưu tiên theo rủi ro, không chỉ theo số lượng

Không phải mọi bản sao chưa map có mức tác động như nhau. Một file nhỏ chứa thông tin định danh trẻ em được chia sẻ công khai có thể nguy hiểm hơn hàng trăm snapshot đã mã hóa, hạn quyền và có vòng đời rõ nhưng thiếu một trường metadata.

| Yếu tố | Câu hỏi | Dấu hiệu tăng ưu tiên |
|---|---|---|
| Loại dữ liệu | Có dữ liệu trẻ em, sức khỏe, tài chính, định danh chính thức hoặc hồ sơ nhạy cảm không? | Rủi ro gây hại cao nếu tiết lộ |
| Số người/tập bản ghi | Bản sao chứa bao nhiêu cá nhân hoặc mức độ tổng hợp? | Nhiều người hoặc dễ tái định danh |
| Khả năng truy cập | Ai có thể đọc/xuất? Có public link hay quyền rộng không? | Public, cross-tenant, tài khoản dùng chung |
| Vị trí | Có nằm ngoài vùng quản trị hoặc với nhà cung cấp chưa đánh giá không? | SaaS/shadow IT, vùng lưu không được duyệt |
| Mục đích | Có thể giải thích vì sao tồn tại không? | Không rõ hoặc có dấu hiệu dùng lại ngoài mục đích |
| Độ tuổi | Bản sao đã tồn tại bao lâu? Có quá hạn giữ không? | Tồn lâu, bỏ quên, không có chủ sở hữu |
| Vòng đời | Có thể xác định cách xóa/khôi phục không? | Không thể xóa, có bản sao phụ chưa kiểm soát |
| Biện pháp bảo vệ | Mã hóa, quyền, audit và DLP có hiệu lực không? | Không mã hóa, không log, quyền quá rộng |

### 12.1. Ví dụ phân tầng xử lý

**Ưu tiên khẩn:** bản sao có dữ liệu có nguy cơ cao, truy cập công khai, đang chuyển tới đích không được duyệt hoặc có dấu hiệu tiếp tục phát tán. Cần kích hoạt quy trình bảo mật/quyền riêng tư để **ngăn thiệt hại** và giữ chứng cứ khi thích hợp.

**Ưu tiên cao:** dữ liệu cá nhân quy mô lớn trong nơi lưu chưa có owner, quyền rộng, TTL chưa rõ, hoặc bản sao có thể bỏ sót yêu cầu xóa.

**Ưu tiên trung bình:** bản sao có chủ sở hữu và kiểm soát kỹ thuật, nhưng thiếu lineage hoặc chưa xác minh retention.

**Ưu tiên theo lịch:** thiếu metadata thứ yếu với quyền/retention đã có bằng chứng phù hợp; vẫn cần hoàn thiện theo tiêu chí mapped.

Phân tầng là ví dụ quản trị, không thay thế đánh giá rủi ro thực tế. Nếu phát hiện dấu hiệu lộ dữ liệu, không nên chỉ ghi backlog rồi chờ kỳ KPI tiếp theo.

## 13. Bảo vệ quyền riêng tư trong chính quá trình discovery

Quét để tìm dữ liệu cá nhân có thể tạo ra một **luồng xử lý dữ liệu cá nhân mới**. Nếu công cụ phát hiện tải toàn bộ số căn cước, email hoặc dữ liệu sức khỏe sang hệ thống tập trung, nỗ lực quản trị lại làm tăng bề mặt rủi ro.

### 13.1. Nguyên tắc quét giảm dữ liệu

1. **Xác định thẩm quyền và mục đích:** biết hệ thống nào được phép quét, theo công cụ nào và ai duyệt.
2. **Metadata-first:** ưu tiên schema, classification tag, log luồng dữ liệu, cấu hình lưu và ACL.
3. **Giới hạn nội dung mẫu:** chỉ khi metadata không đủ mới lấy mẫu nhỏ, được bảo vệ và xóa đúng hạn.
4. **Quét tại nơi dữ liệu tồn tại khi khả thi:** trả về kết quả phân loại hoặc mức tin cậy thay vì chuyển bản rõ ra ngoài.
5. **Không lưu chuỗi match nhạy cảm trong log:** ghi loại dữ liệu, số lượng ước tính, confidence và artifact ID.
6. **Bảo vệ chỉ mục quản trị:** inventory và data map cũng có thể tiết lộ hệ thống chứa dữ liệu của ai, ở đâu.
7. **Giảm thời hạn giữ bằng chứng phát hiện:** gắn retention riêng với mục đích kiểm toán và phân loại.
8. **Không quét thiết bị cá nhân trái thẩm quyền:** tuân thủ quy định và chính sách thiết bị, lao động và quyền riêng tư.

### 13.2. Ví dụ thiết kế kết quả phân loại

Thay vì trả về danh sách email và số định danh:

~~~json
{
  "resourceRef": "dataset_demo_118",
  "scanTimeUtc": "2026-11-30T02:15:00Z",
  "personalDataDetected": true,
  "categories": ["contact_information", "official_identifier"],
  "confidence": "high",
  "sampledRecordCount": 100,
  "rawValuesStored": false,
  "evidenceRef": "SCAN-DEMO-118"
}
~~~

**sampledRecordCount = 100** chỉ là số hàng giả định đã kiểm tra, không phải số cá nhân hay số bản sao. Bản scan có thể nhầm lẫn; cần cơ chế rà soát false positive/negative, đặc biệt với dữ liệu đa ngôn ngữ hoặc cấu trúc không chuẩn.

## 14. Liên kết bản sao chưa map với yêu cầu của chủ thể dữ liệu

Một người dùng có quyền yêu cầu truy cập, sửa, hạn chế xử lý hoặc xóa theo khuôn khổ áp dụng. Nếu doanh nghiệp không biết hết bản sao, việc xử lý có thể chỉ chạm database chính và bỏ sót **cache, BI, export, log, backup hoặc dữ liệu gửi cho đối tác**.

### 14.1. Bài kiểm tra cho quy trình yêu cầu xóa

Ví dụ trên dữ liệu thử nghiệm:

1. Tạo một chủ thể giả, cho dữ liệu đi qua đúng các luồng nghiệp vụ cần kiểm tra.
2. Kiểm tra inventory ghi nhận những bản sao nào đã sinh ở DB, queue, cache, search, analytics và đối tác thử nghiệm.
3. Gửi yêu cầu xóa hợp lệ qua API/quy trình.
4. Theo dõi trạng thái **đã tiếp nhận → đang xử lý → hoàn tất/ngoại lệ** cho từng nơi.
5. Xác minh bản sao trong phạm vi xóa được xử lý theo chính sách; đối với bản sao giữ lại có căn cứ khác, ghi lý do, quyền hạn chế và thời hạn.
6. Ghi lại bản sao **không được job xóa phát hiện** thành finding để cập nhật data map và luồng xóa.

Một endpoint trả **200/202** không chứng minh mọi bản sao đã được xóa. Ngược lại, quyền xóa không phải lúc nào cũng đòi hủy ngay các chứng từ hay bằng chứng bắt buộc lưu theo luật áp dụng. Cần phân loại mục đích, ngoại lệ và giới hạn thực thi trước khi ra quyết định.

### 14.2. Liên kết với DPIA/PIA và bản đồ chia sẻ

Khi tìm thấy bản sao mới:

- Đối chiếu bản sao với hoạt động xử lý và thông báo minh bạch hiện hành.
- Xem có phát sinh **bên nhận, nơi lưu, loại dữ liệu, thời hạn hoặc khả năng suy luận** chưa đánh giá không.
- Kiểm tra hiệu lực lựa chọn phản đối/rút đồng ý nếu bản sao dùng cho tracking/marketing.
- Xác định có cần cập nhật DPIA/PIA, hợp đồng, retention và thủ tục quyền chủ thể không.
- Không mặc định “đã tồn tại” đồng nghĩa “được phép giữ hoặc sử dụng tiếp”.

Mục tiêu cuối cùng của KPI là làm cho **data map đủ tin cậy để thực thi quyền**, không chỉ giảm số lỗi metadata trên dashboard.

## 15. Từ phát hiện đến khắc phục: map, hợp nhất, xóa hoặc cô lập

Khi một bản sao đã được xác minh là chưa lập bản đồ, không phải lúc nào giải pháp tốt nhất cũng là “điền thêm trường owner”. Có bốn hướng xử lý chính:

| Hướng | Khi nào phù hợp | Kiểm chứng kết quả |
|---|---|---|
| **Lập bản đồ bổ sung** | Bản sao hợp lệ, có mục đích và cần tiếp tục tồn tại | Owner, lineage, bên nhận, quyền và retention đầy đủ, có evidence |
| **Giảm/hợp nhất bản sao** | Có nhiều bản lưu không cần thiết cho chức năng | Không còn bản dư; hệ thống dùng nguồn được duyệt |
| **Xóa theo quy trình** | Không có mục đích/căn cứ giữ, quá hạn hoặc đã bị thay thế | Bằng chứng dọn ở nơi lưu, cache, index và đường liên quan |
| **Cô lập/hạn chế khẩn** | Có truy cập ngoài quyền hoặc rủi ro lộ dữ liệu đang tiếp diễn | Không còn đường truy cập/chia sẻ nguy hiểm; điều tra tiếp nếu cần |

### 15.1. Ví dụ hồ sơ xử lý

~~~text
Finding: FIND-DEMO-029
Copy: COPY-DEMO-024
Issue: Export contact data not mapped to approved retention or owner
Affected data: learner/guardian contact metadata (no raw values in ticket)
Immediate action: restrict download permission pending review
Owner: customer-support-data-owner
Decision: delete stale export if no retention obligation applies
Verification: storage metadata + deletion job result + access test
Prevent recurrence: short-lived export storage with approved lifecycle policy
Closure criteria: verified disposition AND cause control deployed
~~~

Đóng finding chỉ khi đã xác minh kết quả và quản lý được nguyên nhân phát sinh. Nếu file đã xóa nhưng chức năng export vẫn tự tạo file mới ở cùng nơi lưu không kiểm soát, rủi ro sẽ nhanh chóng quay lại.

### 15.2. Tìm nguyên nhân gốc

Các nguyên nhân phổ biến:

- Tính năng export không đăng ký artifact với data catalog.
- Pipeline ETL không khai báo đầu ra trong lineage.
- Sao chép dữ liệu production sang staging để debug không qua quy trình.
- Nhà cung cấp mới nhận dữ liệu nhưng chưa cập nhật danh sách bên nhận.
- Job backup/restore tạo instance mới không được thu gom metadata.
- Người dùng tự xuất và tải file ra shared drive.
- Log/debug ghi payload do thay đổi thư viện hoặc cấu hình.
- Thời hạn giữ dữ liệu không áp dụng cho version cũ, queue hoặc bản dẫn xuất.

Biện pháp bền vững là sửa **điểm sinh bản sao**, quy trình phê duyệt và luồng tự đăng ký, thay vì chỉ xử lý một lần số bản sao đang thấy.

## 16. Phòng ngừa bản sao mới bằng Privacy by Design

### 16.1. Kiểm soát tại thời điểm tạo bản sao

- **Export-by-design:** API tạo file gắn owner, mục đích, nhóm dữ liệu, quyền tải, thời hạn và copy ID; không dùng link công khai kéo dài.
- **ETL/data pipeline:** mỗi job khai báo nguồn/đích, schema, consumer và retention, tự cập nhật lineage sau khi triển khai.
- **Backup policy:** snapshot theo chính sách, inventory tự động, quyền restore và thời hạn giữ rõ.
- **Logging:** không ghi payload thô khi chỉ cần metadata; ngăn tạo bản sao nhạy cảm trong SIEM/APM.
- **Test environments:** ưu tiên synthetic data; cấm hoặc kiểm soát việc phục hồi dữ liệu thật ngoài phạm vi.
- **Vendor integration:** thay đổi nhà cung cấp/đích nhận phải kích hoạt kiểm tra phạm vi dữ liệu và cập nhật data map.
- **Shared workspaces:** hạn chế xuất dữ liệu nhạy cảm, DLP phù hợp, link chia sẻ có hạn và quyền tối thiểu.
- **AI/analytics:** kiểm tra dataset/feature store, dữ liệu dẫn xuất và mục đích sử dụng, không tự sao chép raw records.

### 16.2. Luồng ngăn phát sinh chưa quản trị

~~~mermaid
flowchart LR
    A[Yêu cầu tạo dataset / export / tích hợp] --> B[Kiểm tra mục đích và tối thiểu hóa]
    B --> C[Áp phân loại, owner, lineage và retention]
    C --> D{Đủ điều kiện phát hành?}
    D -->|Chưa| E[Chặn hoặc yêu cầu review]
    D -->|Đủ| F[Tạo bản sao trong vùng được duyệt]
    F --> G[Đăng ký copy ID vào inventory]
    G --> H[Kiểm tra cấu hình và vòng đời]
    H --> I[Giám sát drift, xóa hoặc cập nhật map]
~~~

**Tự động đăng ký không đồng nghĩa tự động hợp lệ.** Công cụ có thể tạo entry nhưng vẫn thiếu căn cứ xử lý, quyền người nhận hoặc thời hạn giữ phù hợp. Cần kiểm tra chất lượng mapping và kiểm thử hành vi, không chỉ kiểm tra entry tồn tại.

## 17. Governance: ai chịu trách nhiệm cho từng phần của KPI?

| Vai trò | Trách nhiệm |
|---|---|
| Data owner / chủ hoạt động xử lý | Xác định mục đích, nhóm dữ liệu, quy tắc quản trị và quyết định có cần bản sao không |
| Data steward / data governance | Quản trị inventory, metadata, chuẩn copy ID, lineage và chất lượng mapping |
| SRE / Platform / Cloud | Cung cấp inventory hạ tầng, backup, storage, queue và cấu hình hiệu lực |
| Engineering / nhóm sản phẩm | Khai báo điểm sinh bản sao, tích hợp đăng ký và sửa nguồn gây phát sinh |
| Security | Kiểm tra IAM, DLP, mã hóa, rủi ro lộ dữ liệu và ứng phó khi phát hiện quyền nguy hiểm |
| Privacy / DPO hoặc chức năng tương ứng | Đánh giá mục đích, tối thiểu hóa, chia sẻ, quyền chủ thể và tác động cần cập nhật |
| Legal / Compliance | Đánh giá nghĩa vụ, căn cứ lưu giữ và ngoại lệ khi cần |
| Vendor management | Xác minh nhà cung cấp, bên xử lý phụ, nơi lưu, khả năng xóa và bằng chứng |
| Internal audit / kiểm toán độc lập | Đánh giá phương pháp KPI, độ bao phủ, chất lượng chứng cứ và tính hiệu lực khắc phục |

Nếu một bản sao không có owner, **đó là phát hiện cần giải quyết**, không phải lý do loại khỏi báo cáo. Chủ hệ thống hoặc người phụ trách hoạt động xử lý có thể tạm thời điều phối cho đến khi xác định được người chịu trách nhiệm cuối cùng.

### 17.1. Cơ chế rà soát và chuyển cấp

Thiết lập chu kỳ rà soát theo rủi ro; tại mỗi kỳ cần:

1. Kiểm tra nguồn nào mới có hoặc chưa được quét.
2. Xem bản sao high-risk chưa map và tuổi của chúng.
3. Xác định bản sao quá hạn xử lý hoặc có quyền rộng.
4. Kiểm tra số đã xử lý và bằng chứng đóng finding.
5. Phân tích nguyên nhân tái diễn, đề xuất kiểm soát trong SDLC.
6. Chuyển vấn đề tới người có thẩm quyền nếu nguy cơ, nghĩa vụ hoặc nguồn lực vượt khả năng nhóm quản trị.

Không nên dùng KPI để gây áp lực “đóng nhanh” bằng cách đổi trạng thái từ unmapped sang mapped mà chưa kiểm chứng.

## 18. Tình huống thực hành: dữ liệu học sinh và người giám hộ

### 18.1. Bối cảnh

Một nền tảng giáo dục quản lý hồ sơ học sinh, kết quả học tập và thông tin liên hệ người giám hộ. Khi triển khai tính năng báo cáo học kỳ, các nhóm tạo nhiều bản sao dữ liệu. Đội quản trị muốn đo KPI **số bản sao chưa được lập bản đồ** để giảm nguy cơ lộ dữ liệu trẻ em và bảo đảm các yêu cầu xóa hoặc hạn chế xử lý được thực hiện đúng nơi.

Trong phạm vi thử nghiệm, nhóm phát hiện **12 bản sao** độc lập, xác nhận có dữ liệu cá nhân và còn tồn tại tại mốc đo.

| Copy ID | Vị trí/bản sao | Trạng thái map | Thiếu sót hoặc bằng chứng |
|---|---|---|---|
| C-01 | DB hồ sơ chính | Mapped | Có owner, mục đích, quyền, retention và lineage |
| C-02 | Read replica DB | Mapped | Có chính sách backup/replica và quyền truy cập |
| C-03 | Backup định kỳ | Mapped | Có inventory, lịch giữ và runbook restore |
| C-04 | Search index | Mapped | Có lineage và xử lý xóa đồng bộ |
| C-05 | Dataset BI tổng hợp theo học kỳ | Mapped | Đã xác minh tính liên kết và phạm vi sử dụng |
| C-06 | Kho lưu chứng từ học phí | Mapped | Có mục đích/retention và owner riêng |
| C-07 | Event queue thông báo | Mapped | Có schema, TTL và consumer map |
| C-08 | File CSV xuất từ hỗ trợ | **Unmapped** | Không rõ chủ sở hữu và thời hạn giữ |
| C-09 | Shared drive của một nhóm | **Unmapped** | Chưa rõ ai được truy cập, liên kết nguồn |
| C-10 | Bảng thử nghiệm dữ liệu thật | **Unmapped** | Mục đích và biện pháp bảo vệ chưa được duyệt |
| C-11 | Dataset bên cung cấp analytics | **Unmapped** | Thiếu bằng chứng về bên nhận và deletion |
| C-12 | Log chứa request body | **Unmapped** | Thiếu đánh giá loại dữ liệu và retention |

Trong ví dụ trên, **7 mapped** và **5 unmapped**:

\[
N_{\text{unmapped}}=5,\quad
R_{\text{unmapped}}=\frac{5}{12}\times100\%\approx41{,}7\%.
\]

Đây chỉ là số liệu của **12 bản sao đã phát hiện**, chưa nói gì về hệ thống ngoài phạm vi hoặc bản sao chưa biết. Nhóm cần gắn tỷ lệ với độ bao phủ từng hệ thống và dữ liệu phát hiện bổ sung.

### 18.2. Ưu tiên khắc phục

**C-10 – Bảng thử nghiệm dùng dữ liệu thật:** nếu nằm trong môi trường bảo vệ yếu hoặc dùng ngoài mục đích, cần hạn chế truy cập trước, xác minh căn cứ tồn tại và ưu tiên thay bằng synthetic data. Xóa bản thử nghiệm khi không còn căn cứ, có bằng chứng dọn và ngăn dữ liệu production bị copy lại.

**C-09 – Shared drive:** xác minh phạm vi người xem, link chia sẻ, nguồn file và nhu cầu còn tồn tại. Không di chuyển một file chứa dữ liệu trẻ em sang chỗ công khai hơn chỉ để “thuận tiện kiểm toán”.

**C-11 – Nhà cung cấp analytics:** xác minh dataset nhận, mục đích, hợp đồng, nơi lưu, quyền sử dụng, retention và cách xử lý quyền của chủ thể. Nếu có khả năng gửi dữ liệu ngoài mục đích, phải xử lý luồng mới đồng thời đánh giá bản đã gửi.

**C-12 – Log chứa request body:** cần giảm dữ liệu tại nguồn, đối chiếu những bản log đã tạo và chính sách giữ; không chỉ xóa một log rồi tiếp tục ghi payload ở các bản mới.

**C-08 – File export hỗ trợ:** xác minh lý do tạo, owner, người có quyền tải và hạn dùng. Nếu không còn cần, dọn an toàn; bổ sung chính sách tự đăng ký và TTL cho export.

### 18.3. Sau một chu kỳ cải tiến

Giả sử đội đã **xóa hợp lệ 2 bản sao** không cần thiết, **lập bản đồ đủ cho 2 bản sao**, và vẫn còn **1 bản sao đang chờ xác minh bên nhận**. Nếu không phát hiện bản sao mới và đơn vị/phạm vi đo không đổi, số bản sao đang tồn tại là **10**, trong đó **9 mapped, 1 unmapped**. KPI trở thành:

- **N_unmapped: 5 → 1**.
- **R_unmapped_detected: 5/12 ≈ 41,7% → 1/10 = 10%**.
- **2 bản sao đã xóa** được ghi ở chỉ số disposition/resolved, không âm thầm tính như mapped.

Kết quả này có ý nghĩa chỉ khi hành động có bằng chứng, quyền truy cập/xóa đã được xác minh và **coverage không giảm**. Nếu đợt quét mới lại phát hiện ba bản sao khác, cần đưa chúng vào KPI kỳ sau, không giấu để bảo vệ mục tiêu số học.

### 18.4. Câu hỏi thảo luận

Nếu báo cáo cho thấy **N_unmapped = 0** nhưng 40% hệ thống SaaS chưa cung cấp inventory, có thể kết luận không còn bản sao chưa được quản trị không?

**Không.** Giá trị 0 chỉ có nghĩa không thấy bản sao chưa map trong **phần đã xác minh**. Phải báo rõ vùng chưa kiểm kê, lý do và kế hoạch mở rộng độ bao phủ.

## 19. Thiết kế dashboard đo lường phục vụ cải tiến

Một dashboard hữu ích không chỉ là một con số nổi bật. Nên thể hiện các chiều thông tin giúp người quản lý **chọn hành động**.

| Thành phần dashboard | Nội dung | Câu hỏi quản trị |
|---|---|---|
| Backlog chưa map | N_unmapped cuối kỳ và xu hướng | Vùng mù đã biết đang lớn lên hay nhỏ đi? |
| Độ bao phủ | Nguồn đã quét/chưa quét và lý do | Có thể tin mức độ đại diện của KPI không? |
| High-risk backlog | Số bản sao chưa map theo mức nhạy cảm/quyền | Cần xử lý nơi nào trước? |
| Tuổi backlog | Số ngày từ phát hiện; nhóm tuổi 0–7, 8–30, trên 30 ngày (ví dụ) | Bản sao nào tồn lâu không có quyết định? |
| New vs resolved | Số mới phát hiện, map đủ, xóa hợp lệ theo kỳ | Quy trình ngăn phát sinh và xử lý có hiệu lực không? |
| Phân bố theo nguồn | DB, cloud, SaaS, log, BI, thiết bị | Nhóm/hạ tầng nào cần cải tiến? |
| Thuộc tính thiếu | Owner, purpose, lineage, retention, sharing, deletion | Quy trình metadata đang yếu ở bước nào? |
| Finding tái diễn | Cùng nguyên nhân sau khi đã “đóng” | Biện pháp gốc có thực sự hiệu lực không? |
| Chất lượng inventory | Tỷ lệ xác minh lại đúng hạn, suspected, duplicate, stale evidence | KPI có bị nhiễu do metadata cũ không? |

**Ngưỡng ngày trong bảng là ví dụ quản trị**, không phải quy định pháp lý. Cần đặt mục tiêu và thời hạn theo rủi ro: bản sao có dữ liệu nhạy cảm chia sẻ công khai cần phản ứng nhanh hơn nhiều so với thiếu thông tin lineage của một backup có quyền hạn chế.

### 19.1. Báo cáo quản trị mẫu

~~~text
Kỳ báo cáo: 2026-11
Phạm vi: Các nguồn dữ liệu cá nhân đã được phê duyệt trong inventory
Đơn vị đếm: Physical/dataset copy instance, copy_id duy nhất tại ngày chốt
Confirmed mapped: 31
Confirmed unmapped: 9
Unmapped rate within detected confirmed set: 22.5%
Suspected personal-data copies pending verification: 4
Coverage: 8/10 known systems reviewed; 2 SaaS sources unavailable
High-risk unmapped: 3
Newly discovered unmapped in period: 5
Resolved unmapped in period: 2
Key limitation: unknown copies outside scanned inventory not measurable
Next action: prioritize high-risk copies and close SaaS discovery gaps
~~~

Các số liệu là ví dụ minh họa cho một kỳ báo cáo riêng. Không diễn giải **31 + 9 + 4** là toàn bộ số bản sao tổ chức có nếu vẫn còn nguồn chưa quét.

## 20. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ đếm DB chính | Bỏ sót export, log, backup, SaaS và BI | Lập bản đồ toàn bộ đường sinh bản sao |
| Đếm mỗi bản ghi dữ liệu thành một “bản sao” | Con số tăng theo khối lượng khách hàng, không phản ánh vị trí rủi ro | Chốt đơn vị dataset/copy instance |
| Coi việc thêm tên file vào catalog là “mapped” | KPI giảm nhưng không rõ mục đích, quyền, xóa | Định nghĩa metadata bắt buộc và bằng chứng |
| Coi N_unmapped=0 là đã bao phủ toàn công ty | Che mất nguồn chưa quét/shadow IT | Báo coverage, suspected và unknown riêng |
| Chỉ chọn những nơi dễ quét | Tỷ lệ đẹp nhưng bỏ qua rủi ro cao ở nhà cung cấp/thiết bị | Ưu tiên coverage theo rủi ro |
| Đếm trùng cùng artifact từ nhiều công cụ | KPI bị phóng đại | Gắn stable copy ID, nguồn phát hiện và quy tắc dedupe |
| Dùng một bảng inventory cũ nhiều năm | Bỏ qua drift, version, retention và owner đã đổi | Xác minh theo lịch và trigger thay đổi |
| Dùng DLP quét rồi lưu bản rõ match | Tạo thêm điểm lộ dữ liệu cá nhân | Metadata-first, scan tại nguồn, giới hạn bằng chứng |
| Xóa file mà không sửa job sinh ra | Bản sao xuất hiện lại ở kỳ sau | Xử lý nguyên nhân gốc và kiểm thử tái phát |
| Đổi status sang mapped để đạt KPI | Báo cáo tốt giả nhưng rủi ro còn nguyên | Đòi evidence và review độc lập theo rủi ro |
| Không phân biệt mới tạo với mới phát hiện | Diễn giải sai tốc độ phát sinh | Ghi created_at và first_detected_at riêng |
| Xóa mà bỏ qua nghĩa vụ giữ | Có thể phá hủy chứng từ/bằng chứng phải lưu | Thẩm định mục đích, luật và legal hold trước disposition |
| Chỉ xóa nguồn, không kiểm tra bản sao | Bỏ sót DSAR, backup, cache và đối tác | Bổ sung lineage và xác minh toàn đường |
| So xu hướng khi thay công cụ/đơn vị đếm | Kết luận sai về cải tiến | Ghi phiên bản phương pháp và baseline |

## 21. Checklist triển khai KPI

- [ ] Đã định nghĩa **bản sao, đơn vị đếm, trạng thái active/disposed, phạm vi và mốc chốt số liệu**.
- [ ] Đã định nghĩa **mapped** theo owner, mục đích, nguồn, vị trí, quyền, chia sẻ, retention và deletion.
- [ ] Đã phân biệt **discovered-unmapped**, **suspected** và **chưa thể phát hiện**.
- [ ] Có inventory nguồn gồm DB, replica, backup, storage, API, queue, log, BI, test, SaaS, export và các kênh chia sẻ phù hợp.
- [ ] Đã công bố **độ bao phủ**, các nguồn chưa quét và giới hạn diễn giải KPI.
- [ ] Có copy ID ổn định và cách xử lý artifact được phát hiện lặp từ nhiều nguồn.
- [ ] Metadata ghi nguồn tạo, thời điểm tạo, thời điểm phát hiện, thời điểm xác minh và mốc report.
- [ ] Quá trình discovery được cấp quyền, giảm dữ liệu thu, không lưu match bản rõ thừa và bảo vệ inventory.
- [ ] Có ma trận ưu tiên dựa trên nhạy cảm, trẻ em, quy mô, quyền truy cập, vị trí và khả năng gây hại.
- [ ] Mỗi bản sao chưa map có owner xử lý, lý do thiếu, hành động, hạn và bằng chứng.
- [ ] Đã liên kết bản sao tới data lineage, retention, quyền của chủ thể và DPIA/PIA khi phù hợp.
- [ ] Khi xóa/hợp nhất, đã xác minh xử lý ở nguồn và các bản sao phụ trong phạm vi.
- [ ] Đã ngăn tái phát tại export API, ETL, backup, log, môi trường thử nghiệm và vendor integration.
- [ ] Dashboard thể hiện N_unmapped, coverage, suspected, high-risk, age, new/resolved và repeat findings.
- [ ] Có review xu hướng theo cùng phương pháp đo và ghi rõ khi đơn vị/coverage thay đổi.
- [ ] Có cơ chế chuyển cấp khi phát hiện bản sao nguy hiểm hoặc dấu hiệu vi phạm dữ liệu.

## 22. Câu hỏi tự kiểm tra

**Câu 1.** Một công cụ DLP và một công cụ cloud inventory cùng phát hiện một file CSV. N_unmapped tăng bao nhiêu nếu file chưa được lập bản đồ?

**Gợi ý:** Thông thường **tăng một** nếu đó là cùng một bản sao theo copy ID ổn định. Hai phát hiện là hai nguồn chứng cứ, không phải hai bản sao độc lập.

**Câu 2.** Vì sao tỷ lệ bản sao chưa map 0% chưa đủ để khẳng định quyền riêng tư được bảo vệ?

**Gợi ý:** Có thể còn nguồn chưa quét, bản sao hoàn toàn chưa phát hiện, mapping thiếu chất lượng hoặc biện pháp chưa hiệu lực. Cần báo coverage, suspected, kiểm tra hành vi và rủi ro còn lại.

**Câu 3.** Một bản backup đã có tên trong inventory nhưng chưa rõ thời hạn giữ và cách xử lý yêu cầu xóa. Có được đánh dấu mapped không?

**Gợi ý:** Chưa, nếu tiêu chí mapping yêu cầu retention và deletion. Cần làm rõ căn cứ giữ, thời hạn, quy trình restore và giới hạn thực hiện quyền.

**Câu 4.** N_unmapped tăng sau khi đội bổ sung kiểm kê shared drive. Có phải chương trình quản trị đi xuống?

**Gợi ý:** Không thể kết luận chỉ dựa vào số tăng. Discovery tốt hơn có thể làm hiện ra bản sao cũ chưa biết. So sánh coverage, newly created, newly discovered, resolved, độ tuổi và rủi ro.

**Câu 5.** Một bản CSV không còn lý do lưu nhưng đã được gắn owner, purpose và retention “vô thời hạn”. Có nên xem đó là mapped thành công?

**Gợi ý:** Không đủ. Việc điền metadata không làm mục đích hoặc retention trở nên hợp lệ. Cần đánh giá tính cần thiết và căn cứ lưu; nếu không có, xử lý bản sao theo quy trình.

**Câu 6.** Đội audit muốn tải toàn bộ số căn cước và email về máy cá nhân để kiểm tra phân loại. Có phù hợp Privacy by Design không?

**Gợi ý:** Không. Ưu tiên metadata, kiểm tra tại nguồn, mẫu tối thiểu và môi trường được phân quyền. Tránh tạo thêm bản sao có rủi ro chỉ để tìm bản sao.

**Câu 7.** Hai bản sao đều “unmapped”: một snapshot mã hóa, hạn quyền nhưng thiếu người xác minh lần cuối; một file chứa dữ liệu trẻ em ở thư mục chia sẻ công khai. Nên xử lý thế nào?

**Gợi ý:** Ưu tiên ngăn truy cập nguy hiểm ở file công khai và kích hoạt xử lý sự cố nếu cần. Snapshot cũng cần hoàn thiện map, nhưng mức ưu tiên dựa trên tác hại thực tế, không chỉ nhãn unmapped.

**Câu 8.** Xóa được hai file export đã phát hiện, nhưng API vẫn tự tạo chúng khi nhân viên nhấn “Xuất dữ liệu”. Có coi cải tiến hoàn tất không?

**Gợi ý:** Chưa. Backlog có thể giảm tạm thời, nhưng nguyên nhân sinh bản sao chưa được xử lý. Cần kiểm soát export theo thiết kế, tự đăng ký, TTL, phân quyền và kiểm thử tái phát.

## 23. Ghi nhớ

**Số bản sao chưa được lập bản đồ** là một chỉ số quan trọng để đo **vùng mù đã được phát hiện** trong quản trị dữ liệu cá nhân. Để chỉ số có giá trị, phải định nghĩa rõ đơn vị đếm, tiêu chí mapped, phạm vi và độ bao phủ; tìm cả bản sao trong backup, log, API, queue, BI, xuất file, môi trường thử nghiệm và nhà cung cấp; khử trùng lặp; ưu tiên theo rủi ro; rồi kiểm chứng việc lập bản đồ, hợp nhất hoặc xóa. **Không thể đếm trực tiếp những bản sao chưa hề được phát hiện**, nên luôn báo giới hạn của phép đo và cải thiện độ bao phủ song song với giảm backlog. Khi được kết nối với **Privacy by Design, tối thiểu hóa, quyền của chủ thể dữ liệu, giới hạn chia sẻ, lưu giữ, xóa và DPIA/PIA**, KPI này trở thành một vòng phản hồi giúp tổ chức không chỉ biết dữ liệu đang ở đâu mà còn kiểm soát được vì sao dữ liệu tồn tại và khi nào dữ liệu phải được xử lý.
