# Synthetic data: Tạo dữ liệu tổng hợp hữu dụng mà không sao chép bí mật và danh tính thật

> **Chương:** Analytics và AI  
> **Chủ đề:** Synthetic data  
> **Phạm vi mô-đun:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ. Người học áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **synthetic data** là dữ liệu được tạo ra theo quy tắc, mô hình hoặc quá trình mô phỏng, và phân biệt với **production copy, masking, pseudonymization, aggregation và anonymization**.
2. Xác định **mục đích sử dụng và ranh giới nguồn dữ liệu** trước khi sinh: unit tests, integration tests, performance tests, analytics, nghiên cứu, training/evaluation AI và demo.
3. Lựa chọn giữa **rule-based generation, constraint-based simulation, statistical sampling, generative models, LLM-assisted generation và hybrid methods** dựa trên yêu cầu tiện ích, rủi ro và khả năng kiểm chứng.
4. Xây dựng synthetic datasets giữ được **schema, foreign keys, constraints, phân phối, chuỗi thời gian, hành vi và trường hợp biên** nhưng không bê nguyên các bản ghi, free text hay định danh từ production.
5. Nhận biết rủi ro **memorization, duplicate/near-duplicate records, membership inference, attribute inference, linkage/reidentification, model inversion, prompt leakage và reconstruction**.
6. Hiểu ý nghĩa và giới hạn của **differential privacy**, privacy budget, clipping, noise, utility trade-off và rủi ro tích lũy khi công bố nhiều bộ dữ liệu.
7. Thiết kế quy trình **privacy–utility–fairness evaluation** với bộ kiểm thử và bằng chứng cụ thể, không kết luận “an toàn” từ một metric hoặc một công cụ.
8. Gắn **classification, data lineage, owner, purpose, recipient, retention, encryption, access policy và deletion** vào cả dữ liệu nguồn, mô hình generator, synthetic output và bản sao downstream.
9. Thực hành với **manifest JSON, YAML policy-as-code, Java/Spring Boot, SQL, pseudocode và case study giao vận** để tạo dữ liệu test/analytics an toàn hơn.
10. Phân biệt **synthetic generated, synthetic verified, approved for a named use, declassified after review** và **unverified/unacceptable**.

## 1. Synthetic data là gì?

**Synthetic data** là dữ liệu được **tạo bằng thuật toán, quy tắc, mô hình thống kê hoặc mô phỏng** để đại diện cho một số đặc tính hữu ích của dữ liệu hoặc quy trình thực tế. Tùy phương pháp, dữ liệu có thể hoàn toàn hư cấu hoặc được sinh bởi một mô hình học từ dữ liệu thật.

Ví dụ, để kiểm thử một ứng dụng giao vận, ta có thể tạo:

~~~text
orderRef       = DEMO-ORDER-000041
recipientName  = Test Recipient 041
recipientPhone = 000-TEST-000041
deliveryZone   = ZONE-SYN-03
totalAmount    = 125000
status         = DELIVERED
~~~

Các giá trị trên chỉ minh họa, **không phải số điện thoại hợp lệ có thể liên hệ ngoài đời**. Hệ thống cần tránh vô tình phát SMS/email hoặc gọi API thanh toán bằng dữ liệu synthetic; các endpoint tích hợp phải ở môi trường sandbox/mocks.

**Synthetic** mô tả **cách tạo hoặc tính chất dữ liệu**, không tự là cam kết pháp lý rằng dữ liệu **anonymous, không chứa PII hoặc được phép chia sẻ công khai**. Một model sinh từ dữ liệu thật vẫn có thể ghi nhớ và tái hiện đúng một record hiếm.

### 1.1. Hai ví dụ trái ngược

- **Tạo hoàn toàn từ rules không đọc production:** tạo 100.000 đơn với ID giả, lượng hàng theo kịch bản, địa chỉ chỉ là tên vùng giả, quan hệ khóa ngoại hợp lệ. Rủi ro rò trực tiếp từ training records thấp hơn vì không có training source raw, nhưng vẫn phải kiểm tra generator đã sinh địa chỉ/định danh vô tình trùng thật hay chưa, và tránh endpoint thật.
- **Generative model học từ production:** tạo 100.000 đơn “có phân phối giống thật”, nhưng model có thể xuất nguyên customer ID/phone hiếm. Cần kiểm soát nguồn, quyền huấn luyện, đánh giá privacy leakage, và hạn chế chia sẻ kết quả nếu chưa review.

### 1.2. Câu hỏi đầu tiên là “dùng để làm gì?”

Nếu cần kiểm thử validation, **rule-based synthetic data** thường đủ. Nếu cần benchmark phân phối lưu lượng, có thể cần **mô phỏng thống kê**. Nếu cần đánh giá mô hình dự đoán trên các tương quan phức tạp, đôi khi mới cân nhắc **generative model**; trade-off privacy–utility phải được chứng minh.

## 2. Phân biệt synthetic, masked, pseudonymized, anonymized và production clones

| Loại dữ liệu | Cách hình thành | Rủi ro và lưu ý |
| --- | --- | --- |
| **Production clone** | Sao chép bản thật sang môi trường khác | Vẫn là dữ liệu thật, cần đầy đủ quyền/mục đích/retention |
| **Masked data** | Che hoặc thay một phần giá trị | Có thể còn liên kết, metadata, free text, nhóm nhỏ |
| **Pseudonymized data** | Thay định danh bằng token/ref, còn khả năng liên kết | Thường vẫn có tính chất dữ liệu cá nhân nếu liên kết lại được |
| **Aggregated data** | Tổng hợp theo nhóm | Nhóm nhỏ, differencing hoặc join có thể suy ra cá nhân |
| **Synthetic rule-based** | Sinh từ quy tắc, dữ liệu hư cấu, seed thử nghiệm | Có thể thiếu độ thực tế; cần kiểm tra dữ liệu hợp lệ/không trùng thật |
| **Synthetic model-trained** | Mô hình học từ dữ liệu nguồn rồi sinh mẫu | Có thể memorize hoặc leak thành viên dữ liệu huấn luyện |
| **Anonymized output** | Xử lý, đánh giá để không còn khả năng nhận diện theo chuẩn áp dụng | Không tự suy từ tên thuật toán hoặc label synthetic |
| **Synthetic with formal privacy guarantee** | Generator có cơ chế/bằng chứng đảm bảo privacy cụ thể | Phải kiểm tra giả định, tham số, toàn pipeline, composition |

**Không đồng nhất synthetic data với anonymous data.** Với dữ liệu có thể liên kết tới cá nhân hoặc được tạo từ nguồn nhạy cảm, các yêu cầu bảo vệ và căn cứ xử lý vẫn cần được đánh giá theo ngữ cảnh.

### 2.1. “Thay tên và số điện thoại” chưa tạo synthetic theo nghĩa đầy đủ

Nếu giữ nguyên **địa chỉ, chuỗi thời gian, lịch sử giao dịch, free text note** rồi chỉ thay tên và phone, dataset vẫn mang dấu vết từ bản ghi thật. Nó phù hợp hơn với khái niệm **pseudonymized/masked production data**, không nên gắn nhãn synthetic verified khi chưa có đánh giá.

### 2.2. Gắn tiền tố DEMO không biến dữ liệu thành synthetic

Một row có ID DEMO-1 nhưng tất cả fields khác copy từ production vẫn là bản sao nhạy cảm. **Provenance** (nguồn gốc và quá trình tạo) quan trọng hơn tên file/schema.

## 3. Những bài toán nên và không nên dùng synthetic data

| Use case | Giá trị chính | Điều dễ bị đánh giá sai |
| --- | --- | --- |
| Unit tests | Trường hợp đúng/sai, boundary | Không cần học distribution thật |
| Integration tests | Foreign keys, workflow, concurrency | Generator phải giữ referential integrity |
| Contract/API tests | Schema và response shaping | Không để raw fixtures trong snapshots |
| Performance/load tests | Volume, skew, traffic patterns | Kết quả synthetic có thể lệch production |
| UI demo/training | Thông tin minh họa không nhạy cảm | Không để email/phone giả trùng người thật |
| Analytics prototyping | Query logic, join, dashboards | Không suy kết quả kinh doanh từ mẫu hư cấu |
| Data pipeline migration | Schema và transformation | Edge cases, nulls, timestamp, duplicates |
| ML training bổ trợ | Tăng ví dụ hiếm hoặc giảm phụ thuộc raw | Synthetic bias/memorization và dataset shift |
| ML evaluation | Smoke tests, benchmark cố định | Không thay hoàn toàn holdout thực có quyền |
| Fraud/anomaly simulation | Các mẫu tấn công/hành vi hiếm | Không mặc định giống hành vi adversary thật |
| LLM/RAG evaluation | Prompt/documents giả, retrieval tests | Generated “facts” không là nguồn sự thật |
| Privacy-preserving sharing | Giảm mức tiết lộ khi đủ kiểm chứng | Synthetic không mặc nhiên an toàn để công khai |

### 3.1. Có trường hợp không nên thay nguồn thật hoàn toàn

Synthetic data có thể bỏ sót **long-tail distributions, bias, lỗi nhập liệu, tín hiệu hiếm hoặc hành vi đối kháng**. Với đánh giá mô hình ảnh hưởng quyết định quan trọng, cần plan đánh giá thực tế phù hợp quyền và chính sách, không tự tuyên bố synthetic validation bảo đảm kết quả trên người thật.

## 4. Lifecycle của một synthetic dataset

Một bộ synthetic data có vòng đời và owner riêng:

~~~mermaid
flowchart TD
    A[Use-case + purpose + owner] --> B[Source selection or no-source simulation]
    B --> C[Data minimization + classification]
    C --> D[Generator design and approval]
    D --> E[Generate synthetic candidate]
    E --> F[Privacy / duplication / leakage tests]
    F --> G[Utility / schema / fairness tests]
    G --> H{Accepted for intended use?}
    H -->|No| I[Reject / retune / regenerate]
    I --> D
    H -->|Yes| J[Versioned manifest and approval]
    J --> K[Scoped distribution: test / analytics / AI]
    K --> L[Monitor drift and downstream copies]
    L --> M[Retention / revoke / deletion / re-review]
~~~

**Không nên đi thẳng từ một CSV production sang “synthetic.csv” mà bỏ qua mục đích, đánh giá và retention.**

### 4.1. Bốn tài sản khác nhau cần inventory

1. **Nguồn dữ liệu thật** (nếu được dùng): owner, categories, labels, purpose, consent/legal context áp dụng, ACL và retention.
2. **Generator artifacts:** code, parameters, trained weights, statistics/profiles, prompts, seeds, mappings, temporary samples.
3. **Synthetic output:** data product, schema, release version, metrics, scope, classification, recipient.
4. **Downstream copies:** CI fixtures, test database, analytics warehouse, vector index, reports, notebooks, vendor storage, backups.

Một trained generator có thể mang rủi ro leak riêng; xóa file CSV synthetic không tự xóa weights hoặc source snapshots.

## 5. Data minimization trước khi sinh: Có thật sự cần dùng production không?

Một quy trình tốt thường bắt đầu từ lựa chọn **ít nguồn nhạy cảm nhất đủ đáp ứng use case**.

| Câu hỏi | Quyết định có thể phù hợp |
| --- | --- |
| Chỉ test validation và schema? | Rules/fixtures tự sinh không dùng nguồn thật |
| Cần behavior của thời gian/traffic? | Parametric simulation hoặc aggregate stats được review |
| Cần correlation giữa nhiều fields? | Constrained probabilistic generator hoặc model có đánh giá |
| Cần edge cases hiếm? | Handcrafted scenarios, không copy real outlier |
| Cần benchmark thật? | Chạy trong isolated authorized evaluation environment |
| Cần “real-looking” free text? | Template/hư cấu với scanner và dedup checks |
| Cần sample for vendor demo? | Ưu tiên zero-production-source fixtures |
| Cần data để phát triển AI? | Đánh giá purpose/model leakage trước khi đào tạo trên production |

### 5.1. Data requirements thay vì yêu cầu “xin full DB”

Hãy viết **data contract**: schema nào, constraints nào, phân phối/tương quan ở độ chi tiết nào, cần bao nhiêu rows, có trường hợp invalid nào, là single-tenant hay multi-tenant, thời gian giả lập bao lâu. Một file gồm đúng các thông tin đó thường đủ để thiết kế generator mà không cần đọc record thật.

### 5.2. Nếu dùng thống kê từ production

Các histogram, quantile và frequency tables vẫn có thể leak nếu chứa **rare categories, very small groups, exact outliers**. Áp thresholds/coarsening, có thể dùng differential privacy khi phù hợp, hạn truy cập vào intermediate aggregates. Không công bố phân phối chính xác của một nhóm có một người rồi coi là không có PII.

## 6. Chọn phương pháp tạo synthetic data theo rủi ro và mục tiêu

| Phương pháp | Điểm mạnh | Giới hạn/chú ý |
| --- | --- | --- |
| **Rule-based** | Dễ kiểm soát, tái lập, không cần raw training | Thiếu correlations/long tail thật |
| **Constraint-based simulation** | Giữ business invariants, workflow đa trạng thái | Cần model đúng logic nghiệp vụ |
| **Parametric statistical** | Giữ mean/variance/distribution mô phỏng | Không tự ngăn inference từ tham số nguồn |
| **Bootstrap/resampling** | Dễ giữ mẫu thật | **Có thể copy record nguyên vẹn, không đủ để gọi privacy-safe synthetic** |
| **Copula/graphical approaches** | Mô phỏng dependencies giữa variables | Có thể leak rare combos và dùng source stats nhạy cảm |
| **GAN/VAE/diffusion** | Sinh các mẫu phức tạp, đa chiều | Memorization, mode collapse, bias, evaluate khó |
| **Autoregressive/LLM** | Sinh văn bản/hồ sơ linh hoạt | Hallucination, training/prompt leakage, fabricated sensitive text |
| **Hybrid** | Rules cho schema + model cho patterns | Cần quản trị từng stage và provenance |
| **Differentially private generator** | Có thể cung cấp bảo đảm riêng tư xác định theo giả định | Utility giảm; phải tính toàn pipeline/budget |

**Không có “mô hình synthetic tốt nhất” chung**. Với một bộ test đơn hàng, rule-based thường đơn giản và dễ kiểm chứng hơn một LLM nhận dữ liệu thật. Với một bài toán analytics phức tạp, có thể cần mô hình thống kê nhưng phải đánh giá disclosure risk.

### 6.1. Không nhận lời hứa của công cụ thay evidence

Các cụm “privacy preserving”, “anonymous synthetic” hoặc “enterprise-grade generator” là mô tả sản phẩm, **không thay kiểm chứng bản ghi, tính liên kết, data lineage, model leakage, retention và provider access**.

## 7. Rule-based synthetic data: Tạo hoàn toàn từ dữ liệu giả

Một generator rule-based có thể chỉ cần schema và business rules:

~~~text
Order:
  orderRef: DEMO-ORDER-<sequence>
  tenantRef: DEMO-TENANT-<small allowed set>
  recipientRef: DEMO-RECIPIENT-<sequence>
  zoneCode: ZONE-SYN-01 ... ZONE-SYN-06
  status: CREATED | ASSIGNED | DELIVERING | DELIVERED | CANCELLED
  totalAmount: positive bounded integer
  createdAt: timestamps within synthetic test window

Shipment:
  shipmentRef: DEMO-SHIPMENT-<sequence>
  orderRef: valid generated order
  courierRef: DEMO-COURIER-<sequence>
  assignedAt >= order.createdAt
  completedAt >= assignedAt only when completed

Evidence:
  docRef: DEMO-DOC-<sequence>
  orderRef: valid generated order
  content: text/PDF with clearly fictitious details
  lifecycle: policy-controlled
~~~

### 7.1. Ưu điểm

- Không phụ thuộc vào raw production records.
- Có thể cố định seed để reproducing bugs.
- Có thể tạo **trường hợp invalid có chủ đích**.
- Không cần chuyển dữ liệu thật vào CI hoặc vendor.
- Dễ định nghĩa **do-not-use-real-endpoints** cho email, SMS, payment, OCR và LLM.

### 7.2. Rủi ro còn lại

- Một generator có thể tạo **email/số điện thoại trùng người thật** nếu dùng các định dạng liên hệ có thể gửi.
- Người phát triển có thể vô tình đọc config production để lựa chọn address lists.
- Shared seeded fixtures có thể tạo **test collisions** ở nhiều môi trường.
- Quá đơn giản khiến test bỏ sót thực tế như null, skew, unicode hoặc concurrency.
- Synthetic data vẫn có thể chứa **security-sensitive test secrets** nếu dùng API keys thật trong fixture.

### 7.3. Địa chỉ email và số liên hệ

Dùng **domain được dành cho tài liệu/kiểm thử** hoặc mail sink, **không dùng địa chỉ email/người nhận thật**. Với phone, tốt nhất dùng **opaque contactRef**, mock gateway hoặc số mà tổ chức đã xác minh thuộc test allocation; không gửi SMS/cuộc gọi tới số ngẫu nhiên “trông hợp lệ”.

## 8. Constraint-based simulation: Giữ các bất biến nghiệp vụ

Để test API hoặc transaction flows, **tính đúng của quan hệ và trạng thái** thường quan trọng hơn việc giống phân phối production.

| Constraint | Ví dụ | Negative test cần |
| --- | --- | --- |
| Unique PK | Mỗi orderRef duy nhất | Duplicated orderRef |
| FK | Shipment.orderRef phải tồn tại | Orphan shipment |
| Tenant isolation | Order và shipment cùng tenant | Cross-tenant FK |
| Time ordering | assignedAt >= createdAt | completedAt trước assignedAt |
| Status transition | CREATED → ASSIGNED → DELIVERED | Invalid jump |
| Amount limits | totalAmount >= 0 và bounded | Negative/overflow |
| Optional fields | deliveryNote có thể null | Empty/huge unicode strings |
| Classification | Restricted evidence bị chặn ở public API | Accidental raw export |
| Access | Courier chỉ đọc assigned orders | Stale assignment |
| Retention | Cohort active/expired/held khác nhau | Delete despite hold |
| Idempotency | Retry request không tạo double shipment | Duplicate event |
| Snapshot consistency | Backup restore theo version | Stale revocation |

### 8.1. Sinh dữ liệu cố ý sai nhưng được cô lập

Một generator có thể tạo **test-only invalid fixtures** để kiểm tra validation. Không trộn chúng vào demo analytics như thể đó là dữ liệu thật; ghi metadata **fixture_type=negative_test**, expected failure và environment scope.

### 8.2. Multi-tenant testing

Tạo ít nhất hai tenants hư cấu có identifiers nhìn giống nhau để bắt lỗi query thiếu tenant. Cần một tenant có same local order sequence, người truy cập không có quyền, và nhiều combinations của actions/roles. Nhưng không đưa **tenant IDs thật** vào fixtures hoặc logs test.

## 9. Statistical synthetic data: Khớp phân phối không có nghĩa an toàn

Một dữ liệu tổng hợp theo thống kê có thể cần khớp:

- Phân phối **số đơn theo giờ**, tỷ lệ status.
- Median/P95 latency, số dòng trên invoice, size các file.
- Tỷ lệ null/missing fields, duplicates do race có chủ đích.
- Tương quan giữa zone, weather category, duration.
- Mùa vụ và burst traffic.
- Long-tail/error categories.

### 9.1. Điểm trade-off

Nếu khớp **quá chi tiết từng điểm dữ liệu hiếm**, generator có thể vô tình tái tạo cá nhân hoặc sự kiện cụ thể. Nếu làm mượt/coarsen quá mức, dữ liệu có thể không còn hữu ích cho benchmark. Cần chọn **độ chính xác được phép** theo purpose.

### 9.2. Ví dụ phân phối mô phỏng

~~~text
arrival_rate_per_minute:
  baseline: 12
  peak: 45
  peak_hours: [11, 12, 18, 19]
  weekend_factor: 0.82

status_weights:
  delivered: 0.74
  cancelled: 0.08
  returned: 0.05
  other: 0.13

max_records: 100000
seed: 20261130
~~~

**Tất cả tham số trên là giả định minh họa**, không phải thống kê của bất kỳ doanh nghiệp thực nào. Nếu tham số được trích từ production, chúng là **generator inputs có provenance và privacy review riêng**.

### 9.3. Không dùng bootstrap raw records để “sinh” dữ liệu an toàn

Lấy mẫu có thay thế trực tiếp từ production có thể sao lại record nguyên vẹn, thậm chí lặp nhiều lần. **Bootstrap** hữu ích trong thống kê, nhưng bản thân nó **không mang bảo đảm synthetic privacy**.

## 10. Generative AI và dữ liệu synthetic được học từ dữ liệu thật

Generative model như VAE, GAN, diffusion, autoregressive transformer có thể học phân phối phức tạp và tạo những mẫu mới. Rủi ro tăng khi:

- Training set ít record nhưng nhiều chi tiết định danh.
- Mỗi cá nhân có một chuỗi sự kiện hiếm.
- Model overfit hoặc bị train quá lâu.
- Một số examples bị lặp nhiều lần.
- Prompt yêu cầu tái hiện case cụ thể.
- Có **exact-match / nearest-neighbor records** trong output.
- Generator weights và checkpoints được chia sẻ rộng.
- Output có metadata nối ngược về training subjects.

### 10.1. Huấn luyện generator cũng là một hoạt động xử lý dữ liệu

Trước khi train, cần xác minh **purpose, quyền sử dụng, data minimization, labels, owner, retention và nơi xử lý**. Không xem model training là “chỉ tạo dữ liệu giả” để né governance.

### 10.2. Trained weights không tự vô hại

Một model có thể ghi nhớ các mẫu hoặc cung cấp tín hiệu membership. Checkpoints, optimizer states, generated samples, prompts và evaluation logs cần được xem là **artifacts có mức nhạy cảm theo rủi ro**, không mặc định Public sau khi training xong.

### 10.3. Model evaluation khác output evaluation

Một generator có thể không leak trong 10 mẫu thử nhưng vẫn leak khi hỏi nhiều lần hoặc thay seed. Cần đánh giá **privacy exposure của model qua nhiều queries**, output release và khả năng attacker dùng auxiliary information.

## 11. LLM sinh văn bản synthetic: Không lấy “hư cấu” làm bảo đảm

LLM có thể tạo các đoạn hỗ trợ test OCR, chatbot, email workflows, RAG và document processing. Nên thiết kế prompt với:

- **Fictitious setting** và business rules không có dữ liệu thật.
- Placeholder thay cho phone/address/email.
- Hướng dẫn không tạo ID/credential có thể sử dụng.
- **Schema output** và validator để kiểm tra format.
- Scanner/dedup để phát hiện tài liệu giống source thật nếu có đánh giá.
- Sandbox tool use: không gửi email, chuyển tiền hay ghi production.
- Review người phụ trách khi dùng trong demo bên ngoài.

Ví dụ một yêu cầu hợp lý: “Sinh ba phiếu giao nhận hư cấu, mã TEST-DOC, tên người nhận Test Recipient, vùng ZONE-SYN, trạng thái và timestamp hợp lệ; không dùng địa chỉ, số liên hệ thật.”

### 11.1. Không đưa tài liệu thật vào prompt để “đổi vài từ”

Gửi một chứng từ khách hàng thật rồi yêu cầu LLM “viết lại thành synthetic” vẫn có thể chuyển raw data đến provider, prompt logs, tool traces hoặc output còn tên/địa chỉ. Đánh giá **external recipient/region/retention** nếu bắt buộc phải dùng dữ liệu thật.

### 11.2. Hallucination không làm sạch dữ liệu

LLM đôi khi tạo ra chi tiết thực hoặc giống sự kiện/người thật. **Bịa ra nội dung** không đồng nghĩa **đã ẩn danh**; cần scanner và kiểm duyệt tùy use case.

### 11.3. Prompt injection trong nguồn training

Nếu sử dụng nguồn text ngoài để tạo synthetic documents, nội dung có thể chứa chỉ dẫn nhằm lấy secrets hoặc gây gọi tool. Generator phải coi **source content là data không đáng tin**, không cho nó thay policy hoặc quyền tool; tách instruction hierarchy, disable side effects và validate output.

## 12. Dữ liệu synthetic có quan hệ nhiều bảng

Analytics và integration tests thường cần **nhiều bảng có khóa ngoại và business semantics nhất quán**.

~~~mermaid
flowchart LR
    A[Scenario/specification] --> B[Generate tenants]
    B --> C[Generate synthetic customers]
    C --> D[Generate orders]
    D --> E[Generate shipments]
    E --> F[Generate events and evidence]
    F --> G[Validate FK, tenant, times, states]
    G --> H[Privacy / integrity / utility test]
    H --> I[Approved scoped release]
~~~

### 12.1. Không chỉ bảo đảm unique row IDs

Một generator có thể sinh foreign keys đúng nhưng vẫn có:

- Shipment thuộc tenant A trỏ order tenant B.
- Event time trước order creation.
- Invoice total không bằng line items.
- Return được tạo cho đơn chưa giao.
- Chứng từ OCR nói status khác bảng giao dịch.
- Một courier được gán đồng thời quá nhiều chuyến bất khả thi.
- Customer “synthetic” có email thật copy từ file seed.

Cần **domain invariants** và negative tests, không chỉ SQL schema validation.

### 12.2. Nguồn giá trị phân loại và mục đích

Có thể sinh các **labels minh họa** Internal, Confidential, Restricted để test authorization/masking. Tuy nhiên không gắn **Restricted** lên mọi field và coi đó là logic production; test phải kiểm chứng **policy engine thực thi row/field/action** và không mở quyền raw theo role đơn thuần.

### 12.3. Sinh hình dạng và mô phỏng phân phối

Một bộ tích hợp có thể dùng 20 khách/100 đơn nhỏ gọn. Bộ performance có thể sinh 1 triệu orders theo rate/zone phân phối giả. Không cần **100 triệu records** chỉ vì có thể tạo: chọn dữ liệu tối thiểu đủ test và xóa sau khi xong.

## 13. Synthetic time-series và event streams

Đối với hệ thống vận hành, **thời gian và thứ tự sự kiện** có thể quan trọng hơn từng giá trị riêng lẻ. Một bộ synthetic time-series có thể mô phỏng order arrivals, processing time, queue lag, retry, device metrics và delivery events.

### 13.1. Các đặc tính cần bảo toàn theo mục tiêu

| Đặc tính | Ví dụ | Vì sao cần |
| --- | --- | --- |
| Temporal ordering | created → assigned → delivered | Validate trạng thái/workflow |
| Seasonality | Tải tăng vào giờ cao điểm | Performance planning |
| Burstiness | Nhiều requests trong một khoảng ngắn | Test backpressure |
| Autocorrelation | Thời gian xử lý phụ thuộc tình trạng queue | Test forecasting |
| Sparse events | Thất bại thanh toán giả, timeout | Test recovery |
| Retry/duplicate | At-least-once delivery | Test idempotency |
| Out-of-order | CDC update đến trước create | Test reconciliation |
| Multi-tenant skew | Một tenant giả có nhiều đơn hơn | Test quotas/isolation |
| Time zone/DST | Chuyển vùng giờ và daylight saving | Test parser/scheduler |
| Negative conditions | Event không thể có hoặc mâu thuẫn | Test validators |

### 13.2. Không chép real timeline hiếm

Một chuỗi sự kiện dài của một người có thể **độc nhất** dù đã thay tên. Copy nguyên timestamps và sequence từ production rồi chỉ gán customerRef khác có nguy cơ tái nhận diện. Nên tạo kịch bản mô phỏng, **jitter có căn cứ** hoặc model đã đánh giá leakage, không lấy “đổi thời gian 1 phút” làm bảo đảm privacy.

### 13.3. Khi cần tính xác định

Với integration test, seed và clock giả cố định giúp tái lập lỗi. Với disclosure/privacy đánh giá trên distribution nguồn, **seed cố định không tự tạo bảo đảm riêng tư**, và public seed có thể hỗ trợ đối thủ lặp lại generator. Tách yêu cầu test reproducibility khỏi mục tiêu bảo vệ dữ liệu.

## 14. Synthetic text, ảnh, tài liệu và đa phương thức

Dữ liệu unstructured khó hơn bảng vì có thể chứa tên người, địa chỉ, biển số, QR, metadata, EXIF, chữ viết tay, giọng nói và các tín hiệu nhận diện khác.

| Loại | Cách tạo hữu ích | Những gì cần kiểm tra |
| --- | --- | --- |
| Text support ticket | Template + tình huống hư cấu | Không sao raw complaint/PII |
| Email notification | Placeholder + test mail sink | Không gửi đến địa chỉ ngoài sandbox |
| PDF invoice/delivery proof | Renderer dùng data giả + watermark | PDF metadata, embedded text, QR/code |
| OCR sample | Ảnh tổng hợp chứa text giả | Không chụp ID card thật/biển số thật |
| Image test | Hình vẽ mô phỏng lỗi crop/blur | Không dùng ảnh cá nhân thật trái scope |
| Audio sample | TTS giọng tổng hợp có quyền | Không clone tiếng nói người thật tùy tiện |
| Chat transcript | Kịch bản hư cấu/LLM với validators | Không mô phỏng tài khoản thật, nội dung thật |
| RAG corpus | Documents giả có cross-references | Embeddings, citations và chunk cleanup |
| Multimodal document | Hình + văn bản đồng nhất | Text ẩn, alt text, thumbnails, EXIF |

### 14.1. Synthetic PDF không chỉ là ảnh nhìn thấy

Một PDF có thể chứa **metadata, text layer, annotations, form fields, hyperlinks và embedded files**. Một ảnh đã thay chữ nhưng text layer vẫn còn khách hàng thật không phải synthetic safe. Review cả **file bytes và derived OCR/search indexes**, không chỉ screenshot giao diện.

### 14.2. Không dùng mô phỏng người thật làm cách kiểm thử mặc định

Nếu mục tiêu test face detection hoặc speech pipeline, ưu tiên **synthetic assets không liên hệ người thật** theo policy. Tài liệu có người/giọng thật cần đánh giá quyền, mục đích, điều kiện cấp phép, data subject scope và bảo mật riêng; không gọi deepfake/voice clone là synthetic “đương nhiên được phép”.

### 14.3. AI-generated outputs có thể tái hiện source ngoài dự kiến

Công cụ sinh ảnh/text có thể tạo nội dung trông giống thật hoặc lặp câu/chi tiết nguồn. Dùng **content/similarity checks, human review** khi rủi ro cao, và không khẳng định mức an toàn tuyệt đối khi chỉ xem vài mẫu.

## 15. Schema, contract và scenario manifest

Một **synthetic data contract** mô tả người nhận cần gì trước khi tạo và chia sẻ file.

~~~yaml
datasetRef: SYN-DELIVERY-DEMO-V4
purposeRef: integration_and_performance_testing
generatorKind: rule_and_constraint_based
sourceDataUsed: false
modelTrainingSourceRefs: []
ownerRef: QA-DATA-OWNER-DEMO
schemaVersion: delivery-test-v3
rowTargets:
  tenants: 3
  orders: 10000
  shipments: 9000
constraints:
  - tenant_fk_consistent
  - ordered_lifecycle_timestamps
  - amount_nonnegative
  - no_real_outbound_contacts
  - no_production_credentials
scenarios:
  - normal_delivery
  - cancelled_order
  - cross_tenant_access_denied
  - duplicate_event_retry
  - retention_expired_without_hold
  - retention_expired_with_hold
release:
  recipients: [test-runner, performance-lab]
  allowedEnvironments: [ci-sandbox, perf-sandbox]
  approvalRef: SYN-APPROVAL-DEMO
  retentionRef: approved_test_dataset_lifecycle
~~~

Mẫu YAML chỉ là **hợp đồng học tập**, không phải quyết định tự động cho phép phát hành. **sourceDataUsed=false** phải có provenance thực; một config tự khai không chứng minh generator chưa đọc production.

### 15.1. Giữ format nhưng không giữ danh tính

Có thể giữ **string length, unicode, nullability, enum, timestamp format**, nhưng không lấy nguyên values chứa danh tính. Nếu một field được mô tả là “address”, generator có thể dùng **zoneCode hoặc ký hiệu địa điểm giả** khi test không cần geocoding thật.

### 15.2. Consumer contract theo nhu cầu

Analytics developer có thể cần **distribution and joinable synthetic keys**. AI evaluation có thể cần **query–answer pairs** đã được duyệt. UI demo có thể chỉ cần vài records với placeholder. Không phát full generator artifact cho mọi recipient.

## 16. Threat model: Synthetic data vẫn có những kênh rò rỉ nào?

| Rủi ro | Cơ chế | Control chính |
| --- | --- | --- |
| **Exact record memorization** | Model lặp lại một training record | Dedup, privacy tests, training controls |
| **Near-duplicate exposure** | Output gần bản ghi hiếm | Similarity/nearest-neighbor review |
| **Membership inference** | Đoán một người có nằm trong training không | Attack-based evaluation, training minimization |
| **Attribute inference** | Suy ra thuộc tính bí mật từ phần công khai | Correlation, conditional risk checks |
| **Linkage/reidentification** | Join với nguồn công khai/khác | Granularity, unique combinations, release scope |
| **Model inversion/extraction** | Khai thác generator qua queries | Query controls, privacy-aware model, rate limits |
| **Prompt leakage** | LLM output hoặc log lộ nguồn/prompt | No raw prompts, provider controls |
| **Accidental real identifier** | Faker sinh email/phone có thể liên hệ | Safe placeholders, mock sinks |
| **Training set bias** | Generator tái tạo lệch nhóm | Subgroup utility/fairness evaluation |
| **Rare-event leakage** | Outlier gần cá nhân cụ thể | Rare-category handling, coarse grouping |
| **Duplicate source in output** | “Synthetic” file chứa copied rows | Provenance/overlap checks |
| **Intermediate artifacts** | Stats/checkpoints/logs còn raw | Artifact inventory, ACL, retention |
| **Provider egress** | Source đưa tới SaaS chưa duyệt | Recipient/purpose/region approval |
| **Over-trusting labels** | Synthetic tag → Public | Per-release classification review |

### 16.1. Mô hình attacker quan trọng

Một đánh giá phải ghi rõ **đối thủ biết gì, có thể query generator bao nhiêu lần, có auxiliary data không, có xem model weights không, và mục tiêu inference là gì**. Kết quả “low risk” trong bối cảnh nội bộ không tự áp cho việc **publish data/model công khai**.

### 16.2. Risk không chỉ ở output dataset

Ngay cả khi CSV synthetic được kiểm tra tốt, **model weights, training cache, optimizer state, debug logs, prompts và feature statistics** có thể chứa thông tin nguồn. Cần phân loại tất cả artifacts, không chỉ file phát hành.

## 17. Memorization, duplicates và nearest-neighbor leakage

Một generator được train trên 10.000 hồ sơ có thể trả lại hồ sơ gần giống bản thật. Điều này đặc biệt đáng lo khi một trường hợp có **tập thuộc tính hiếm hoặc free text dài**.

### 17.1. Những phép kiểm tra nên kết hợp

1. **Exact duplicates** giữa synthetic và training records theo fields có liên quan.
2. **Near-duplicates** theo khoảng cách số, categorical encoding, text embeddings hoặc edit distance có kiểm soát.
3. **Rare combinations** có độ duy nhất cao trong nguồn và output.
4. **Train–holdout distance gap:** generated samples gần train hơn holdout bất thường?
5. **Canary testing có quyền:** kiểm tra khả năng model tái hiện canary *synthetic* đã được chèn để đánh giá, không đưa canary secret thật.
6. **Repeated generation:** kiểm tra nhiều seeds/prompts, không chỉ 20 samples đầu.
7. **Outlier/small subgroup review:** record cực hiếm thường có rủi ro cao.
8. **Output scanning:** PII patterns, credentials, signed URLs, file metadata, raw case references.

### 17.2. Cách hiểu distance

**Distance lớn** không chứng minh không bị suy ra thông tin thành viên; **distance nhỏ** cũng không tự chứng minh đó là rò rỉ, vì dữ liệu bình thường có thể có các mẫu chung. Cần thiết kế threshold trên data type, baseline, unique fields, threat model và review kết quả bằng người có thẩm quyền.

### 17.3. Không cần đưa training data cho mọi người kiểm tra

Một **privacy evaluation service** trong môi trường nguồn có quyền có thể chạy overlap/nearest-neighbor checks rồi trả **aggregate score, pass/fail có giải thích và evidenceRef**, không xuất training rows ra máy developer hoặc CI.

## 18. Membership inference, attribute inference và reidentification

**Membership inference** cố suy đoán record/cá nhân có tham gia training set; **attribute inference** cố suy ra thông tin chưa biết của một chủ thể từ thông tin đã biết và output/model; **reidentification** cố nối record synthetic với danh tính thật từ thông tin phụ.

### 18.1. Ví dụ suy luận thành viên

Một attacker có access generator và biết một vài trường hiếm của người X, tạo nhiều samples rồi so sánh. Nếu model overfit và thiên về X so với một tập control tương ứng, có thể làm lộ tín hiệu participation. Cần đánh giá **khả năng phân biệt trên member/non-member phù hợp**, không chỉ tỷ lệ duplicate.

### 18.2. Ví dụ suy luận thuộc tính

Một bộ dữ liệu tưởng đã bỏ phone nhưng giữ **zone rất nhỏ, timestamp chính xác và lịch giao hàng**. Bằng cách join với một nguồn khác, attacker có thể suy ra người nhận hoặc lịch trình. Phân tích **conditional distributions, small groups và joinability** là quan trọng.

### 18.3. Các giới hạn của phương pháp đánh giá

- Một attack test không thành công **không chứng minh không có attack khác**.
- Một accuracy tổng thể cao/thấp có thể che rủi ro của nhóm hiếm.
- Knowledge của attacker thay đổi theo thời gian; nguồn công khai mới có thể xuất hiện.
- Thực nghiệm trên một seed/model snapshot không đại diện toàn bộ lần sinh.
- DP, nếu được áp đúng với bảo đảm rõ, giải quyết một loại rủi ro qua định nghĩa cụ thể nhưng không biến dữ liệu thành không có rủi ro.

### 18.4. Phát hành tăng diện tấn công

Dataset chỉ dùng trong sandbox có ACL khác rất nhiều dataset tải công khai không giới hạn. **Cùng một output** có thể cần quyết định release khác nhau theo recipient, purpose, retention và khả năng đối thủ tải/truy vấn lặp lại.

## 19. Differential privacy (DP): Bảo đảm và điều kiện áp dụng

**Differential privacy** là một khuôn khổ bảo đảm riêng tư cho cơ chế ngẫu nhiên: đầu ra không thay đổi quá nhiều khi một đơn vị dữ liệu được thêm hoặc bớt/đổi theo định nghĩa **neighboring datasets** đã chọn.

Một dạng **(ε, δ)-DP**:

\[
\Pr[M(D)\in S] \le e^{\varepsilon}\Pr[M(D')\in S]+\delta
\]

Trong đó:

- **M** là cơ chế ngẫu nhiên, có thể là quá trình training/generation.
- **D và D'** là hai dataset lân cận theo định nghĩa cụ thể.
- **ε** (epsilon) đo mức phân biệt được giới hạn theo cơ chế; giá trị nhỏ thường cho bảo đảm chặt hơn trong bối cảnh định nghĩa đó.
- **δ** (delta) là phần xác suất ngoại lệ bổ sung.
- **S** là một tập đầu ra có thể quan sát.

### 19.1. Privacy unit là một quyết định thiết kế

- **Record-level DP:** bảo vệ sự hiện diện của **một record** theo adjacency đã định.
- **User-level DP:** nhằm bảo vệ toàn bộ dữ liệu của **một người** khi người đó có nhiều records, thường cần clipping/contribution bounds riêng.

Nếu một người có 1000 đơn hàng, record-level DP chưa tự cho cùng bảo đảm user-level khi đối thủ quan tâm cả lịch sử người đó.

### 19.2. DP training không đồng nghĩa “cứ thêm noise” là đủ

Một generator dùng DP-SGD hoặc DP statistics cần xác minh **clipping, noise calibration, random sampling assumptions, accounting, adjacency, delta, preprocessing và release mechanism**. Thêm một lượng noise bất kỳ vào output rồi gắn nhãn DP là sai.

### 19.3. Privacy budget và composition

Nếu cùng nguồn được dùng để công bố nhiều query/generator releases, rủi ro có thể **tích lũy theo privacy accounting**. Không dùng cùng một epsilon như phép bảo đảm độc lập vô hạn mỗi khi phát hành bản mới. Quy trình governance phải ghi **budget consumed, mechanism/version, unit, accountant và planned releases**.

### 19.4. DP có giới hạn

- Không bảo đảm synthetic output sẽ không có chuỗi **trùng ngẫu nhiên với người thật**.
- Không làm mọi inference về population trở thành vô hại.
- Bảo đảm chỉ đúng với **định nghĩa, cơ chế và assumptions** được kiểm chứng.
- Nếu raw preprocessing, debugging, checkpoint hoặc non-DP queries đã leak, DP release không xóa được leak cũ.
- Privacy tốt hơn thường đi kèm **utility trade-offs**, nhất là long-tail groups.

### 19.5. Không tuyên bố dataset anonymous chỉ nhờ epsilon

Phân loại và chia sẻ còn phải xét **phạm vi đầu ra, attacker model, nguồn phụ, luật/chính sách áp dụng và dữ liệu khác đi kèm**. DP là một bằng chứng kỹ thuật mạnh trong các trường hợp phù hợp, nhưng không thay toàn bộ data governance.

## 20. Data source governance trước khi training generator

Khi phải dùng nguồn thật, cần bảo vệ **tại thời điểm thu và tiền xử lý**:

| Yếu tố | Câu hỏi xác minh |
| --- | --- |
| Ownership | Ai là data owner và ai phê duyệt training? |
| Purpose | Mục đích synthetic generation có nằm trong phạm vi được duyệt? |
| Categories | Field nào là PII, sensitive, credentials, free text? |
| Necessity | Có cần toàn bộ lịch sử hay chỉ statistics/projection? |
| Tenant/row scope | Có dùng dữ liệu tenant khác ngoài nhu cầu không? |
| Time scope | Cần bao nhiêu khoảng thời gian và records? |
| Legal/contractual context | Có điều kiện hoặc hạn chế về xử lý/processor không? |
| Data quality | Source lỗi, duplicates, outliers có làm generator sai lệch? |
| Security boundary | Data processing region, training account, KMS, ACL? |
| Secrets | Có token/keys/URLs trong logs, notes hoặc JSON columns? |
| Deletion/holds | Có records cần xóa, hạn xử lý hoặc preservation hold? |
| Data subject requests | Khi source sửa/xóa, generator/model có nghĩa vụ xử lý tiếp theo nào? |
| Third parties | Có SaaS/model API nào đọc raw không? |
| Intermediate copies | Staging files, feature stores, checkpoints, caches và backups? |

### 20.1. Không gửi toàn bộ production DB vào notebook

Data scientist có thể cần feature statistics, không cần account/token/address. Dùng **approved view, row/field projections, isolated compute, time-bound grants và safe output egress**. Tránh dump raw source vào local CSV hoặc cloud drive ngoài policy.

### 20.2. Free text cần review riêng

Một field ghi chú có thể chứa **phone, tên, địa chỉ, vấn đề sức khỏe hoặc secrets** dù schema chỉ nói VARCHAR. Không dựa vào tên cột note để coi Low Risk. Nên hạn chế ingest, chạy scanner theo phạm vi, phân loại uncertain và owner review.

### 20.3. Không đưa nguồn đã bị xóa vào generator mới

Tập training cần được chốt theo **snapshot/version, approved source inventory, deletion/retention decisions**. Re-run từ backup cũ có thể tái dùng records đã bị loại; phải có **training allowlist/reconciliation** trước fit.

## 21. Đánh giá data quality và tính toàn vẹn

Một bộ synthetic data có thể “an toàn” theo scanner nhưng **vô dụng** nếu sai constraints. Ngược lại, data khớp production tốt vẫn có nguy cơ riêng tư.

### 21.1. Các tầng kiểm thử

1. **Schema validity:** datatype, nullability, enum, length, JSON schema.
2. **Referential integrity:** FK, uniqueness, tenant boundaries.
3. **Business constraints:** status transitions, time ordering, totals, currencies.
4. **Statistical properties:** marginals, distributions, correlations, seasonality.
5. **Scenario coverage:** normal, edge, rare-but-simulated, invalid negative fixtures.
6. **Behavioral realism:** model/pipeline phản ứng theo patterns mong muốn.
7. **Privacy checks:** overlap, identifiers, inference/reidentification risk.
8. **Fairness checks:** nhóm giả được đại diện; không tái tạo bias làm kết luận sai.
9. **Operational validation:** performance, CI determinism, data lifecycle.
10. **Release controls:** owner approval, label, purpose, recipient và retention.

### 21.2. Valid data khác valid test scenario

Một negative fixture cố ý tạo **invalid state** vẫn hợp lệ với mục đích test validator. Cần gắn **scenarioType=NEGATIVE_TEST và expectedOutcome**, không thống kê nó như production-like sample.

### 21.3. Ràng buộc không nên viết để “lừa kiểm tra”

Nếu policy nói minimum age hay hóa đơn thanh toán phải đúng, generator cần mô phỏng domain rule thật đã phê duyệt. Không sửa checker để data rác “pass” rồi tuyên bố model quality đạt.

## 22. Utility evaluation: Synthetic có ích đến mức nào?

**Utility** đo dữ liệu tổng hợp có đáp ứng **nhiệm vụ được xác định** không, không chỉ giống hình dạng dữ liệu.

| Use case | Metric/kiểm tra gợi ý | Giới hạn |
| --- | --- | --- |
| API/DB test | Constraint passes, expected error coverage | Không nói gì về real-world distribution |
| Performance | P50/P95 latency, queue lag under synthetic load | Giả định traffic có thể sai |
| Analytics SQL | Query results/joins stable, missing-case coverage | Không suy doanh thu thật |
| Visualization | Layout, filters, drill-down behavior | Không dùng sample counts làm báo cáo kinh doanh |
| ML train | Train-on-synthetic, test-on-authorized-real holdout | Test holdout có quyền, không đưa raw ra ngoài |
| Forecasting | Trend/seasonality/autocorrelation checks | Rare regime shifts có thể bị mất |
| Classification AI | Precision/recall trên labeled benchmark giả | Không thay validation thực có căn cứ |
| RAG | Retrieval accuracy trên fictitious documents | Không kiểm chứng factuality thế giới thật |
| Workflow simulator | State coverage, retry handling, latency | Fault model giả không bao trùm mọi failure |

### 22.1. TSTR và TRTS

Có thể dùng **Train on Synthetic, Test on Real (TSTR)** để xem mô hình học từ synthetic có chuyển giao tốt sang một **real holdout trong môi trường được phép** hay không. **Train on Real, Test on Synthetic (TRTS)** có thể cung cấp góc nhìn khác, nhưng không cần trong mọi use case. Cả hai **không tự đo privacy**.

### 22.2. Marginal giống nhưng joint distribution sai

Hai datasets có cùng tỷ lệ DELIVERED và cùng trung bình thời gian giao vẫn có thể khác mạnh **liên hệ giữa zone, peak load và delay**. Với ML analytics, kiểm tra **joint/conditional distributions** liên quan use case, không chỉ thống kê từng cột.

### 22.3. Không áp metric giống production vô điều kiện

Với **security negative tests**, dữ liệu synthetic cố ý tạo tỷ lệ truy cập trái quyền cao hơn thực tế để test PEP. Metric realism không nên đánh rớt những fixtures này; tách **production-like dataset** và **adversarial test dataset**.

## 23. Privacy evaluation: Chứng cứ theo threat model

Đánh giá privacy không thể dựa một kiểm tra “no direct phone matches”. Một chương trình nên kết hợp:

| Kiểm tra | Phát hiện | Giới hạn |
| --- | --- | --- |
| Direct identifier scanner | Email/phone/token patterns | False positives/negatives, data không có pattern |
| Exact/near duplicates | Copy hoặc gần training records | Không chứng minh inference không thể |
| Nearest-neighbor distance | Mẫu gần nguồn/holdout | Phụ thuộc metric và feature encoding |
| Membership-inference attack | Tín hiệu thành viên training set | Một attack không bao trùm tất cả |
| Attribute-inference probes | Khả năng suy secret từ observed fields | Cần mô hình attacker và auxiliary data |
| Small-cell/rare-group review | Unique records, rare combinations | Threshold phải theo bối cảnh |
| Linkage test | Ghép với auxiliary datasets được duyệt | Không mô phỏng mọi nguồn ngoài |
| Repeated-query evaluation | Model leak qua nhiều lần gọi | Có thể bỏ sót attack chiến lược |
| DP accounting audit | Bảo đảm formal của cơ chế | Chỉ đúng dưới assumptions và scope |
| Human risk review | Ngữ cảnh, yếu tố mới, downstream use | Có thể chủ quan; cần evidence |

### 23.1. Privacy metrics cần một bộ holdout có quyền

Privacy evaluator nên chạy trong trusted environment, so training và non-training samples mà **không xuất raw source** cho developer. Kết quả có thể là **counts/score bands, pass/fail với confidence và evidenceRef**, có hạn chế truy cập.

### 23.2. Không dùng k-anonymity như bảo đảm phổ quát cho synthetic

Các nhóm có kích thước k lớn có thể giảm một số rủi ro liên kết trong mô hình giả định, nhưng **không bảo đảm chống attribute inference, auxiliary data hay model memorization**. Với synthetic model outputs, k-anonymity chỉ là một tín hiệu phụ thuộc ngữ cảnh, không thay attack-based tests.

### 23.3. Định nghĩa PASS theo recipient/use case

Một bộ dataset có thể đủ cho sandbox CI nội bộ nhưng **không đủ để chia sẻ công khai hoặc external provider**. Mỗi release phải có **data class, purpose, recipient, access, retention và threshold** riêng.

## 24. Fairness, bias và đại diện cho nhóm hiếm

Một generator học từ dữ liệu thật có thể **sao chép hoặc khuếch đại sự thiên lệch**. Trong một số use cases, synthetic data còn xóa mất mẫu hiếm làm mô hình hoạt động kém với nhóm ít đại diện.

### 24.1. Cần đánh giá gì?

- Phân phối nhóm và điều kiện theo use case, không chỉ tổng chung.
- Performance theo **subgroups** khi phù hợp và đã được phép đánh giá.
- Rare outcomes/long-tail events có bị mode collapse không.
- Dữ liệu thiếu và lỗi nhập liệu có gây lệch huấn luyện.
- Những correlations không hợp lý về nghiệp vụ.
- Synthetic records có cố ý mô phỏng stereotypes không.
- Mô hình downstream có thay đổi bất lợi khi train bằng synthetic không.
- Có nguy cơ disclosure cao hơn ở nhóm ít người không.

### 24.2. Không hy sinh privacy nhóm hiếm để tăng realism

Một nhóm chỉ có vài training records dễ bị tái hiện hơn nếu ép model khớp exact details. Có thể dùng **scenario-based synthetic examples không có nguồn thật**, coarsening hoặc DP theo thiết kế; không công bố raw subgroup statistics khi có khả năng nhận diện.

### 24.3. Synthetic để cân bằng lớp không tự sửa mọi bias

Tăng số ví dụ lớp thiểu số có thể hữu ích cho một bài toán, nhưng nếu examples được tạo từ rules phi thực tế, downstream fairness/accuracy vẫn xấu. Cần test trên tập đánh giá có căn cứ và kiểm soát quyền.

## 25. Từ candidate đến approved release: Review nhiều cổng

~~~mermaid
flowchart TD
    A[Generate candidate + manifest] --> B[Automated schema and integrity checks]
    B --> C[PII / duplicate / membership / linkage evaluation]
    C --> D[Utility / distribution / bias evaluation]
    D --> E{All required gates passed?}
    E -->|No| F[Quarantine + report + retune]
    F --> A
    E -->|Yes| G[Owner/privacy/security approval]
    G --> H[Set classification, allowed purpose and recipients]
    H --> I[Release through approved store or API]
    I --> J[Monitor copies, changes and retention]
    J --> K[Expiry, revoke, deletion or re-evaluation]
~~~

### 25.1. Một release decision tối thiểu

- **datasetRef, version, generatorRef/version**.
- **Source provenance** (no-source, approved aggregate, trained on approved dataset).
- **Data categories, classification, intended purpose, recipients**.
- **Privacy threat model**, risk metrics và reviewer/evidenceRef.
- **Utility target**, constraint coverage và fairness considerations.
- **Model/data generation params**, environment và seed handling policy.
- **Retention, cleanup, deletion trigger**, external copying constraints.
- **Explicit approval/denial** theo từng use case.

### 25.2. Candidate không nên tự động Public

Khi nguồn hoặc model đã dùng dữ liệu nhạy cảm và chưa đánh giá, candidate nên ở **restricted/quarantine state**. Sau khi PASS, classification có thể được điều chỉnh **theo dữ liệu thực tế và ngữ cảnh phát hành**, không tự hạ thành Public chỉ vì label synthetic.

### 25.3. Release rồi vẫn phải theo dõi

Khi thêm source, thay generator version, đổi output schema, thêm recipient hoặc nâng quyền downstream, **kết quả đánh giá cũ có thể không còn áp dụng**. Cần trigger re-review và khả năng thu hồi dataset/API/model access.

## 26. Provenance, lineage và phân loại dữ liệu synthetic

Một synthetic dataset cần **data lineage** không chỉ từ file đầu ra tới generator, mà tới **mỗi nguồn và artifact có thể chứa thông tin nguồn**.

~~~text
Approved use-case / purpose
  -> source metadata & owner approval
      -> optional real data subset / stats / features
          -> preprocessing / temporary data
          -> generator model & checkpoints
              -> synthetic candidate
                  -> privacy/utility/fairness evaluation
                      -> approved release version
                          -> test DB / analytics workspace / ML / vendor
                              -> exports / logs / backups
~~~

### 26.1. Phân loại theo từng giai đoạn

| Asset | Có thể chứa thông tin gì? | Review cần |
| --- | --- | --- |
| Raw training source | PII, secrets, confidential notes | Giữ nhãn/quyền nguồn |
| Feature/aggregate stats | Rare distributions, IDs/linkage | Privacy review và constraints |
| Training cache/checkpoints | Bản sao features, learned signals | Model privacy, key, ACL, retention |
| Generator code/prompt | Rules, patterns, possibly schema secrets | Source control, secret scan |
| Candidate output | Data mới nhưng chưa verified | Restricted/quarantine theo rủi ro |
| Approved output | Dữ liệu qua release gate theo use case | Classification theo nội dung và recipient |
| Evaluation reports | Counts, scores, possibly nearest neighbors | Metadata minimization, ACL |
| CI/test copy | Synthetic rows và test secrets | Environment, cleanup, no prod endpoints |
| External vendor copy | Dataset/model đã chia sẻ | Contract, region, onward copying |
| Search/vector derivative | Index, chunks, embeddings | Lineage/retention riêng |
| Backup/snapshot | Các phiên bản cũ của synthetic/model | Restore/deletion planning |

**Không có suy luận “nguồn Restricted → mọi dữ liệu synthetic vĩnh viễn Restricted”**, cũng không có suy luận ngược “synthetic → tự động Public”. Phải đánh giá nội dung, phương pháp và rủi ro của **mỗi asset và release**.

### 26.2. Tài sản được tạo từ nhiều nguồn

Nếu một model training kết hợp data từ nhiều tenants, sourceRefs và approvals cần phân tách; **không biến kết quả thành dataset có thể gửi mọi tenant** chỉ vì model có một output schema chung.

### 26.3. Inventory không tạo thêm raw copy

Lưu **assetRef, sourceRef, transformationRef, modelVersion, privacyEvidenceRef, recipientRefs**, không lưu snapshot raw source hoặc nearest-neighbor matches trong manifest được chia sẻ rộng.

## 27. Security architecture cho synthetic generation pipeline

Một pipeline thực tế có thể tách **control plane và data plane**:

~~~mermaid
flowchart TD
    A[Approved synthetic use case] --> B[Policy decision + source inventory]
    B --> C{Needs real data?}
    C -->|No| D[Rule/constraint generator sandbox]
    C -->|Yes| E[Restricted processing environment]
    E --> F[Minimal approved features or stats]
    F --> G[Generator training / synthesis]
    D --> H[Candidate quarantine]
    G --> H
    H --> I[Privacy + utility + fairness gates]
    I --> J{Release approved?}
    J -->|No| K[Reject / refine / regenerate]
    K --> D
    K --> G
    J -->|Yes| L[Versioned synthetic artifact store]
    L --> M[Recipient-specific scoped distribution]
    M --> N[Lifecycle / monitoring / disposal]
~~~

### 27.1. Những biện pháp quan trọng

1. **Purpose-bound source access:** read chỉ fields/rows cần và có timebox.
2. **Network egress controls:** không cho notebook/generator tự gửi raw tới SaaS ngoài policy.
3. **Isolation:** training trong account/environment được phép, tách production/test.
4. **Identity:** service account riêng cho data extraction, generator, verifier, publisher.
5. **Encryption/key scope:** bảo vệ source, intermediates, weights và outputs theo classification.
6. **Quarantine:** chưa publish candidate trước khi privacy evaluation pass.
7. **Output validation:** schema, leakage scan, duplicates, inference risk, utility.
8. **Approvals:** separation of duties khi sử dụng source Restricted hoặc public release.
9. **Metadata-only audit:** log actor/policy/assetRefs và outcomes, không log rows.
10. **Copy lifecycle:** temporary data, checkpoints, disk caches, notebook outputs và backups.
11. **Fail-safe:** khi evaluation hoặc catalog unavailable, không tự chuyển output sang Public.
12. **Revocation:** access/links/model endpoints có thể bị dừng khi incident hoặc policy đổi.

### 27.2. Không đánh đồng sandbox với môi trường ít rủi ro

Một sandbox có dữ liệu production bị copy có thể rủi ro hơn production do developer access rộng, outbound network và logs chi tiết. Synthetic pipeline phải bảo vệ **trước khi output được verified**.

### 27.3. Không chuyển dữ liệu qua LLM chỉ để tạo YAML test

Nếu bài toán là tạo order fixtures có quan hệ PK/FK, một rule-based generator có thể làm việc đó không cần raw data hoặc external model API. Dùng AI khi có lý do cần **language realism hoặc complex correlations** và đã xem xét privacy/recipient.

## 28. Retention, deletion, correction và model lifecycle

Dữ liệu synthetic cũng có **retention policy** theo mục đích và copy graph. Đặc biệt generator đã học từ dữ liệu thật có liên quan tới các yêu cầu sửa/xóa nguồn cần được đánh giá.

### 28.1. Tách các loại asset phải xử lý

- **Raw source training subset** và staging/intermediate tables.
- **Preprocessed features/statistics**.
- **Generator weights/checkpoints** và optimizer state.
- **Synthetic output versions**.
- **Privacy evaluation samples/reports**.
- **Synthetic copies ở CI, staging, BI, notebooks, AI and vendor systems**.
- **Search index/vector store** của synthetic documents.
- **Logs, trace payloads, provider caches và backup/snapshots**.

### 28.2. Xóa một record nguồn không có nghĩa đã xóa khỏi model

Nếu một training record bị xóa ở source, model đã học từ tập cũ có thể cần đánh giá **điều kiện tiếp tục sử dụng, khả năng extraction, retraining, model retirement hoặc unlearning techniques**. Không hứa rằng chỉ xóa CSV training là mọi ảnh hưởng tới weights đã biến mất.

### 28.3. Unlearning không phải nút xóa tuyệt đối

Các kỹ thuật unlearning có giới hạn và phải có **validation** phù hợp với mô hình/cơ chế. Khi không thể chứng minh unlearning theo yêu cầu, có thể cần **retrain từ nguồn được phép hoặc ngừng chia sẻ model/output**, theo governance cụ thể.

### 28.4. Retention exception và preservation hold

Không xóa một artifact đang cần giữ hợp lệ trong scope đã được kiểm tra, nhưng **hold không tự trao quyền tiếp tục dùng raw training data cho mục đích mới**. Mỗi hold có owner, reason, scope, review due và release condition.

### 28.5. Restore phải đối soát

Khôi phục snapshot synthetic dataset/generator cũ có thể tái phát **output chứa raw hoặc model đã bị revoke**. Trước khi đưa vào CI/API/analytics, nạp **current release approvals, deletion ledger, classification policy** và kiểm tra lại versions.

### 28.6. Phân biệt trạng thái xóa

~~~text
DISPOSITION_REQUESTED
 -> SCOPE_AND_HOLD_REVIEWED
 -> APPROVED
 -> TARGETS_DISCOVERED
 -> EXECUTED_PER_TARGET
 -> VERIFIED_PER_TARGET
 -> COPIES_AND_RESTORE_RECONCILED
 -> CLOSED_WITH_EVIDENCE

Nhánh: PARTIAL, BLOCKED_BY_HOLD, EXTERNAL_PENDING, FAILED, UNKNOWN
~~~

Một artifact store báo DELETE accepted không tự chứng minh provider backups, CI caches hay model checkpoints đã bị xóa vật lý.

## 29. Chia sẻ synthetic data cho analytics, AI và đối tác

Synthetic data có thể giúp **giảm nhu cầu xuất production** cho đối tác, nhưng vẫn cần **recipient-specific policy**.

| Recipient | Nhu cầu có thể có | Không nên tự gửi |
| --- | --- | --- |
| Frontend developer | 20 orders và response scenarios | 1 triệu rows hoặc real case history |
| CI pipeline | Deterministic fixtures, invalid cases | Live credentials, production dumps |
| Performance team | Volume, skew, rate distribution | Raw customer notes |
| BI analyst | Schema, joinable synthetic keys | Real subject identifiers |
| AI evaluation team | Fictitious query/answer pairs | Real prompts/case documents |
| Support training | Fictitious cases, screenshots | Customer messages và contact thật |
| Vendor integration | Minimal API examples theo contract | Entire synthetic model/training source |
| Public demo | Curated safe examples | Unverified generated records/traces |
| External researcher | Approved release dataset/model | Raw nearest-neighbor evidence |

### 29.1. Một approval không áp cho mọi use case

Một dataset được phép trong **internal sandbox** không mặc nhiên được phép **public download hoặc external model training**. Re-review khi recipient, purpose hoặc license/contract thay đổi.

### 29.2. Model access khác file access

Nếu cho đối tác query generator model nhiều lần, diện tấn công khác gửi một dataset tĩnh. Cần kiểm soát **query rate, output filtering, model extraction risk, logging, provider region, response retention**; model serving có thể leak qua nhiều output mà một lần review file không thấy.

### 29.3. Có thể cần DLP trên synthetic outputs

DLP không chỉ áp cho production. Quét candidate và released data để phát hiện **secrets, real-looking contact values, raw copied snippets, signed URLs, credentials và unapproved identifiers**. False positives cần người review, không tự sửa bằng cách tắt detector.

## 30. Policy-as-code cho synthetic data

Pseudo YAML dưới đây là **mẫu logic**, không phải cấu hình sẵn có của một engine:

~~~yaml
policy_id: synthetic_data_governance
version: 6
taxonomy_ref: approved_data_classification_v3

defaults:
  unapproved_source_access: deny
  missing_purpose_or_owner: deny_and_review
  candidate_without_privacy_evaluation: quarantine
  unknown_lineage: restricted_review
  model_weights_assumed_anonymous: false
  unverified_output_public_release: deny
  production_credentials_in_output: reject
  real_email_sms_payment_endpoints_in_test: deny

generation:
  prefer:
    - rule_and_constraint_based_without_real_source
    - reviewed_aggregate_statistics_when_needed
  when_real_training_source_used:
    require:
      - data_owner_approval
      - approved_purpose_and_recipient
      - field_and_record_minimization
      - source_retention_and_hold_check
      - isolated_compute_and_key_scope
      - model_and_intermediate_artifact_inventory
      - privacy_threat_model_and_evaluation_plan
  when_external_generator_used:
    require:
      - approved_provider_region_contract
      - data_minimization_and_egress_review
      - prompt_output_log_retention_review

quality_gates:
  - schema_and_business_constraints
  - referential_integrity_and_tenant_isolation
  - no_live_contact_or_credential
  - duplicate_near_duplicate_assessment
  - membership_attribute_inference_review_if_applicable
  - relevant_utility_and_bias_evaluation
  - reviewer_approved_risk_thresholds

release:
  allowed_states: [SYNTHETIC_VERIFIED, APPROVED_FOR_NAMED_USE]
  require:
    - immutable_dataset_and_generator_version
    - source_and_transformation_refs
    - per_recipient_purpose
    - classification_and_access_policy
    - evidence_ref
    - retention_and_disposal_plan
  public_release_requires_separate_approval: true
  release_new_model_version_requires_recheck: true

operation:
  test_environments_must_use_sandbox_integrations: true
  copy_inventory_includes_checkpoints_and_provider_logs: true
  raw_training_samples_in_audit: forbidden
  restore_rechecks_deletion_and_release_status: true
  external_status_distinguishes_ack_applied_verified: true
~~~

### 30.1. Policy cần điểm thực thi

Quy tắc phải nối tới **source access gateway, training job orchestrator, container/network policies, output validator, publisher, artifact store, IAM/KMS, CI sandbox, DLP và lifecycle jobs**. Một file YAML đúng cú pháp không tự chứng minh generator chưa đọc production hoặc output không leak.

### 30.2. Không hardcode ngưỡng privacy phổ quát

Các metric thresholds phải xuất phát từ **threat model, dataset size, sensitivity, use case và release audience**. Ví dụ có trường hợp exact overlap = 0 là yêu cầu, nhưng **0 exact duplicates không đảm bảo không có linkage/inference**.

### 30.3. Quyết định release phải có version

Nếu output thay 100 records, thay prompt/model hoặc training sources, approval của release cũ không tự áp cho version mới. Dùng **content hash, schema version, generator version, sourceRefs và evaluationRef**.

## 31. Java/Spring Boot: Tạo fixtures không đụng production

Ví dụ Java 17 sau **tự sinh dữ liệu giả từ rules**, không dùng production source và không gửi SMS/email. Nó minh họa test fixture có ID rõ ràng, seed cố định và tenant scope.

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.SplittableRandom;

public final class SyntheticOrderFactory {
    public record SyntheticOrder(
            String orderRef,
            String tenantRef,
            String recipientRef,
            String zoneCode,
            String status,
            long amount,
            Instant createdAt) {}

    private static final String[] STATUSES = {
        "CREATED", "ASSIGNED", "DELIVERED", "CANCELLED"
    };

    public List<SyntheticOrder> generate(
            String tenantRef, int count, long seed) {
        if (tenantRef == null ||
                !tenantRef.matches("SYN-TENANT-[A-Z0-9]+")) {
            throw new IllegalArgumentException(
                "synthetic tenant required");
        }
        if (count < 1 || count > 100_000) {
            throw new IllegalArgumentException(
                "row count outside test budget");
        }

        var random = new SplittableRandom(seed);
        var orders = new ArrayList<SyntheticOrder>(count);
        Instant base = Instant.parse("2026-01-01T00:00:00Z");

        for (int i = 0; i < count; i++) {
            String id = tenantRef + "-ORDER-" +
                    String.format("%06d", i);
            orders.add(new SyntheticOrder(
                id,
                tenantRef,
                tenantRef + "-RECIP-" + i,
                "ZONE-SYN-" + (1 + random.nextInt(6)),
                STATUSES[random.nextInt(STATUSES.length)],
                10_000L + random.nextLong(300_000L),
                base.plusSeconds(i * 300L)
            ));
        }
        return orders;
    }
}
~~~

### 31.1. Vì sao ví dụ này phù hợp CI

- Không kết nối nguồn dữ liệu thật.
- Không tạo email hoặc số điện thoại để nhầm gửi.
- Có giới hạn số records và giá trị.
- ID gồm synthetic tenant scope.
- Seed giúp test reproducible, không phải privacy certificate.
- Có thể mở rộng để tạo FK orders→shipments với kiểm thử constraints.

### 31.2. Ví dụ Spring Boot wiring

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("synthetic")
public class SyntheticFixturesConfiguration {
    @Bean
    SyntheticOrderFactory syntheticOrderFactory() {
        return new SyntheticOrderFactory();
    }
}
~~~

**Profile** là một lớp kiểm soát hữu ích, không đủ để đảm bảo môi trường production không thể chạy generator. Production cần **deployment policy/IAM, database sandbox configuration, no-live-contact gateways và CI tests**. Không cấp generator principal quyền production DB hoặc KMS key chỉ vì có @Profile.

### 31.3. Không log synthetic entity bừa bãi

Một generator có thể dùng placeholder nhưng business code khác có thể vô tình merge fields từ production vào object. Logs và APM vẫn cần **attribute allowlist/masking**, tránh serialize cả DTO vào exception hay trace.

### 31.4. Seed quản trị thế nào?

Với pure rule-based fixtures, một seed cố định tiện tái lập. Với model training dùng source nhạy cảm, seed/reproducibility không loại disclosure risk và có thể cần bảo vệ **training config, source snapshot ref và model checkpoints**. Không trình bày seed như biện pháp privacy độc lập.

## 32. SQL: Schema và phép kiểm tra tính đúng của synthetic data

Một ví dụ schema SQL có FK và tenant scope (cú pháp được minh họa, có thể cần điều chỉnh theo hệ quản trị CSDL):

~~~sql
CREATE TABLE syn_orders (
    tenant_ref   VARCHAR(64) NOT NULL,
    order_ref    VARCHAR(128) NOT NULL,
    status       VARCHAR(24) NOT NULL,
    amount       BIGINT NOT NULL CHECK (amount >= 0),
    created_at   TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_ref, order_ref)
);

CREATE TABLE syn_shipments (
    tenant_ref   VARCHAR(64) NOT NULL,
    shipment_ref VARCHAR(128) NOT NULL,
    order_ref    VARCHAR(128) NOT NULL,
    assigned_at  TIMESTAMP NOT NULL,
    completed_at TIMESTAMP NULL,
    PRIMARY KEY (tenant_ref, shipment_ref),
    FOREIGN KEY (tenant_ref, order_ref)
        REFERENCES syn_orders (tenant_ref, order_ref),
    CHECK (completed_at IS NULL OR completed_at >= assigned_at)
);
~~~

### 32.1. Kiểm tra orphan/cross-tenant references

~~~sql
SELECT s.tenant_ref, s.shipment_ref
FROM syn_shipments s
LEFT JOIN syn_orders o
  ON o.tenant_ref = s.tenant_ref
 AND o.order_ref = s.order_ref
WHERE o.order_ref IS NULL;
~~~

Kết quả kỳ vọng **0 rows** nếu schema/fixtures tuân FK và không có orphan. Nếu DB đã enforced FK, phép query là regression check bổ sung; không thay việc thử các trường hợp âm tính.

### 32.2. Kiểm tra timestamp

~~~sql
SELECT tenant_ref, shipment_ref
FROM syn_shipments
WHERE completed_at IS NOT NULL
  AND completed_at < assigned_at;
~~~

Kỳ vọng 0 rows cho bộ valid fixtures. Để test rejection, tạo invalid cases trong sandbox và xác minh DB/API từ chối, không trộn vào bảng dùng cho demo.

### 32.3. Kiểm tra tenant isolation là hành vi, không chỉ PK

Composite FK giảm nguy cơ liên kết order khác tenant nhưng không thay **row-level authorization ở API/DB**. Integration tests cần actor tenant A cố đọc/orderRef thuộc B, kỳ vọng DENY; không suy rằng PK đã đủ bảo vệ.

### 32.4. Mục đích giả lập không phải dữ liệu kinh doanh

Queries trên syn_orders không dùng cho báo cáo doanh thu thật. Namespace/schema, credentials và data catalog phải phân biệt rõ **synthetic dataset** với **business production source**.

## 33. Orchestration: Từ yêu cầu tới synthetic release được xác minh

~~~text
function createSyntheticRelease(request, actor):
    authenticate(actor)
    purpose = resolveApprovedUseCase(request.purposeRef)
    requireGeneratorAuthorization(actor, purpose)

    contract = resolveApprovedSchemaAndScenarios(
        request.contractRef)
    sources = resolveTrustedSourceInventory(contract)

    if sources.includeRealData:
        requireOwnerAndPrivacyApproval(sources, purpose)
        checkRetentionAndAllowedProcessing(sources)
        isolateComputeAndMinimizeSourceFeatures(sources)

    candidate = generator.generate(contract, approvedEnvironment)

    quarantine(candidate)
    schemaResult = validateSchemaAndDomainConstraints(candidate)
    privacyResult = evaluateDisclosureRisk(
        candidate, sources, approvedThreatModel)
    utilityResult = evaluateUseCaseUtility(candidate, contract)
    fairnessResult = evaluateRelevantSubgroups(
        candidate, contract)

    if not allRequiredGatesPass(
        schemaResult, privacyResult,
        utilityResult, fairnessResult):
        recordSafeEvidenceAndReject(candidate)
        return REJECTED

    decision = requireScopedReleaseApproval(
        actor, contract, candidate, evaluationEvidence)
    manifest = createVersionedManifest(
        candidate, sources, decision)

    publishToApprovedRecipientAndStore(
        candidate, manifest, decision)

    scheduleCopyInventoryAndRetention(
        manifest, decision)
    return APPROVED_FOR_NAMED_USE
~~~

### 33.1. Các điểm phải có quyền kiểm soát thật

- **request.purposeRef** không tự là purpose được duyệt.
- **sources** phải truy xuất từ inventory tin cậy, không từ client-supplied path.
- **generator** không có quyền network egress tới nơi không được duyệt.
- **evaluation** phải thực thi trên nguồn có quyền, không tự set pass từ request.
- **decision** có approver, version, recipient và retention, không chỉ trường approved=true.
- **publish** chỉ đúng path/dataset; không tự copy source/checkpoints vào output.
- **cleanup** gồm temporary files, logs, caches, checkpoint stores, notebooks.

### 33.2. Trạng thái workflow

~~~text
REQUESTED
 -> PURPOSE_AND_SOURCE_APPROVED
 -> GENERATING
 -> CANDIDATE_QUARANTINED
 -> EVALUATING
 -> AWAITING_RELEASE_APPROVAL
 -> APPROVED_FOR_NAMED_USE
 -> DISTRIBUTED
 -> MONITORING
 -> EXPIRED_OR_REVOKED
 -> DISPOSITION_PENDING
 -> VERIFIED_DISPOSED

Nhánh:
  REJECTED
  PRIVACY_REVIEW_REQUIRED
  UTILITY_INADEQUATE
  MODEL_LEAKAGE_SUSPECTED
  FAILED_GENERATION
  PARTIAL_DISTRIBUTION
  EXTERNAL_CONFIRMATION_PENDING
~~~

### 33.3. Trạng thái synthetic nên có ngữ nghĩa cụ thể

- **GENERATED:** algorithm đã sinh output.
- **EVALUATED:** đã có metrics/tests theo threat model.
- **SYNTHETIC_VERIFIED:** phép kiểm định đã đạt theo phạm vi và version.
- **APPROVED_FOR_NAMED_USE:** được phép dùng cho purpose/recipient cụ thể.
- **PUBLIC_RELEASE_APPROVED:** được review riêng cho công bố rộng nếu áp dụng.
- **REVOKED:** không tiếp tục dùng/chia sẻ, nhưng không tự có nghĩa mọi copy đã xóa.

Không tạo một bool isSynthetic=true rồi tự bỏ tất cả authorization, retention và DLP.

## 34. Bộ kiểm thử end-to-end cho synthetic data

| Test | Kết quả mong muốn |
| --- | --- |
| Rule-based generator không dùng raw production | Không có network/query production, output chỉ giả |
| SourceDatasetRef chưa được duyệt | DENY trước ingestion |
| Generator cần source nhưng owner thiếu | BLOCK/NEEDS_REVIEW |
| Schema sai type/nullability | REJECT |
| Trùng primary keys | REJECT hoặc negative fixture có metadata |
| Shipment trỏ order khác tenant | Test fail |
| CompletedAt trước assignedAt | Reject valid fixture, giữ riêng negative test |
| Amount âm/overflow | Valid fixture không chứa |
| Email trùng domain thật/có thể gửi | Chặn outbound, placeholder/mail sink |
| Phone giả có thể gọi được | Mock gateway, không gửi live |
| API credentials trong synthetic output | DLP scanner reject |
| Synthetic candidate copy trực tiếp source row | Duplicate checker flag/review |
| Near-duplicate rare record | Privacy review và threshold có căn cứ |
| Model tái sinh canary synthetic | Memorization finding |
| Membership inference cao theo threat model | Release bị chặn/điều chỉnh |
| Attribute inference qua rare combinations | Review granularity/transform |
| k-anonymity metric PASS nhưng overlap lớn | Không coi toàn bộ privacy PASS |
| DP claim thiếu accounting/adjacency | Không ghi DP_VERIFIED |
| DP run nhiều lần vượt budget | Accounting/approval chặn |
| Model weights có training signals | Hạn access/retention và evaluation |
| Model input chứa raw free-text secrets | Source scanner/gateway chặn |
| LLM prompt chứa real customer record | External egress policy chặn |
| Model hallucinate real-looking ID | Output validation và no-live endpoints |
| Synthetic PDF chứa real metadata layer | File scanner phát hiện |
| Synthetic OCR có phone text thật | Reviewer/scan và reject |
| Historical backup được dùng huấn luyện lại | Reconcile source deletion/holds |
| Source được sửa/xóa sau training | Trigger model/data lifecycle review |
| Unlearning claim không có evidence | Không tự đóng VERIFIED |
| TSTR đánh giá trên real holdout | Chạy trong vùng được phép, không export raw |
| Utility distribution hợp nhưng constraints sai | Không approve use case |
| Subgroup hiếm bị loại hết | Fairness/utility review |
| CI dùng profile synthetic nhưng production DB credentials | Deployment guardrail chặn |
| Perf test gây gửi SMS thật | Sandbox outbound policy chặn |
| Release approved nội bộ gửi vendor ngoài | Recipient check DENY |
| Public release không có approval riêng | DENY |
| Generator version đổi | Reevaluate và version output |
| Dataset copy sang BI và AI indexes | Lineage/retention ghi đủ |
| Delete output nhưng checkpoints còn | PARTIAL, không VERIFIED |
| Provider chỉ ACK xóa | PENDING_EXTERNAL_VERIFICATION |
| Restore snapshot đã revoked | Reapply current approval/deletion state |
| Audit lưu raw nearest neighbor examples | Reject/safe evidence only |
| Catalog/validator timeout | Quarantine, không fail-open Public |
| Multi-tenant generator gặp ID collision | Kiểm tra namespace/PK |
| Retry generation sau timeout | Idempotent, không phát hành trùng |
| Model/API cho truy vấn không giới hạn | Query controls và leakage evaluation |
| Analytics dùng synthetic để công bố doanh thu thực | Ngăn sai mục đích/claim |

### 34.1. Given–When–Then

~~~text
Given:
  - một team cần test Shipment Service và Order Service
  - không có nhu cầu dùng production raw data
When:
  - synthetic generator chạy theo schema v3
Then:
  - tạo tenant/order/shipment refs hư cấu
  - giữ FK, time ordering, status transitions
  - không có real phone, email hoặc production token
  - deployment network không gửi SMS/email thật

Given:
  - model sinh candidate đã học từ hồ sơ nguồn Restricted
  - output chứa một record gần trùng trường hợp hiếm
When:
  - privacy evaluation chạy theo threat model approved
Then:
  - candidate bị quarantine, không tự Public
  - owner/reviewer nhận evidenceRef và risk description
  - pipeline không đưa training source raw vào ticket

Given:
  - dataset V2 được duyệt cho internal CI
  - team mới muốn publish V2 và generator qua public endpoint
When:
  - request public distribution được gửi
Then:
  - cần threat model/recipient/approval riêng
  - quyền CI cũ không tự mở rộng sang Public
  - có per-release evidence và lifecycle plan

Given:
  - nguồn dùng train đã có disposition decision mới
  - checkpoint cũ tồn tại ở backup
When:
  - chuẩn bị restore generator và sinh lại data
Then:
  - phải re-evaluate current source/retention/deletion policy
  - không tự huấn luyện từ snapshot cũ
  - output/model version được kiểm tra trước publish
~~~

### 34.2. Tách test privacy khỏi test utility

**Privacy PASS** không chứng minh dữ liệu tốt cho ML; **Utility PASS** không chứng minh dữ liệu không leak. Cả hai là các gates độc lập, cộng thêm **schema, security, fairness và approval** theo risk.

## 35. Case study: Synthetic data cho nền tảng giao vận và phân tích AI

Một doanh nghiệp vận hành hệ thống:

~~~text
orders(
  order_ref, tenant_ref, customer_ref,
  status, total_amount,
  delivery_zone, recipient_phone,
  delivery_note, created_at
)

shipments(
  shipment_ref, tenant_ref, order_ref,
  courier_ref, assignment_state,
  assigned_at, completed_at
)

delivery_evidence(
  document_ref, tenant_ref, order_ref,
  object_ref, ocr_text_ref, label
)

events(
  event_ref, tenant_ref, order_ref,
  event_type, payload, occurred_at
)
~~~

### 35.1. Nhu cầu

- QA cần **integration fixtures** với 3 tenants, 1000 orders, nhiều trạng thái.
- Performance team cần **mô phỏng burst traffic và retries**.
- BI team cần **analytics sandbox** cho query/report.
- AI team muốn **thử mô hình dự báo thời gian giao**, cần time-series và correlations.
- Support cần **demo OCR/tài liệu giao nhận** hư cấu.
- Một vendor muốn **sample API data** để tích hợp.
- Security yêu cầu **không xuất phone, address, notes thật**, không dùng production tokens, và mọi synthetic release phải có lifecycle.

### 35.2. Sai lầm ban đầu

Một đội export 50.000 production orders, đổi tên khách thành “Test User”, thay phone, nhưng giữ **deliveryZone chính xác, timestamps chi tiết, free text notes, document metadata và export links**. Sau đó lưu vào shared staging bucket dưới nhãn Synthetic/Public.

**Đây chưa được chứng minh là synthetic an toàn.** Nó vẫn là production-derived data với linkage, free text và khả năng giữ thông tin cá nhân; phải xử lý như dữ liệu nguồn nhạy cảm cho tới khi đánh giá.

### 35.3. Thiết kế cải tiến theo use case

| Consumer | Dataset mới | Phương pháp | Cổng kiểm tra |
| --- | --- | --- | --- |
| QA | 1000 orders và shipments giả | Rule/constraint-based, no real source | FK/tenant/security tests |
| Performance | Nhiều orders và burst events | Simulated statistical parameters | P95 latency, rate limits, safe endpoints |
| BI | Zone/status/amount synthetic | Rule + approved aggregate-shaped profiles | Query correctness, no raw source |
| AI forecast | Synthetic sequences theo mô phỏng | Time-series generator, nếu train từ real thì source approval | Utility + privacy risk + drift |
| Support/OCR | PDF/ảnh/notes hư cấu | Templates/renderer, synthetic text | Metadata/text layer/QR checks |
| Vendor | Minimal example payloads | Curated deterministic fixtures | Recipient-specific schema and approval |

### 35.4. Ma trận phân loại asset

| Asset | Classification approach | Quyền và retention |
| --- | --- | --- |
| Source production | Giữ nhãn hiện hành theo category/field | Chỉ data owner/approved pipeline |
| Approved source aggregates | Review small groups và inference | Access giới hạn cho generator |
| Generator weights | Theo training provenance và leakage risk | Restricted until evaluated |
| Candidate dataset | Quarantine | Không có public/vender access |
| Verified rule-based QA fixtures | Theo nội dung thật và use case | QA/CI sandbox, thời hạn test |
| AI synthetic sequences | Theo evaluation và training source | AI sandbox / approved scope |
| PDF/OCR assets | Review file bytes, metadata và text layer | Support test, cleanup |
| Vendor demo payloads | Curated release khác | API contract, no real outbound |
| Test logs/snapshots | Có thể chứa derived data và secrets | Separate lifecycle/ACL |

### 35.5. Kế hoạch triển khai

1. Viết **data contract** theo consumer, bỏ yêu cầu “dump toàn bộ DB cho test”.
2. Đặt **sourceDataUsed=false** cho QA/performance rule-based; cấm production connection.
3. Sinh keys/IDs mang namespace SYN và composite tenant relationships.
4. Tạo event time, status transitions, totals và error scenarios đã được mô tả.
5. Dùng test mail sink/SMS mock, fake document refs, sandbox payment endpoints.
6. Với analytics, mô phỏng distribution theo scenarios; nếu dùng real stats, review source/cell sizes trước.
7. Với AI, đánh giá thật sự cần train từ source không; nếu có, cấp tối thiểu và isolated compute.
8. Quét exact/near-duplicates, rare combinations, identifiers và leakage qua multi-query.
9. Đánh giá model utility, drift và subgroup performance theo mục đích.
10. Với OCR PDF, kiểm tra **text layers, metadata, QR, thumbnail, OCR index và embedded files**.
11. Cấm tạo public link trước khi privacy/security/owner approval.
12. Viết manifest: sourceRefs, generator version, schema, risk evidence, recipients, retention.
13. Phát hành các artifacts riêng cho QA, BI, AI và vendor, không một dump chung.
14. Inventory downstream CI/BI/vector/provider copies và deletion dependencies.
15. Khi generator cập nhật/training source đổi, trigger re-evaluation.
16. Test restore/replay không hồi sinh data/model đã bị revoked.
17. Báo cáo privacy/utility outcomes trung thực theo scope và các phần PENDING.

### 35.6. Release manifest minh họa

~~~json
{
  "releaseRef": "SYN-DELIVERY-DEMO-V4",
  "generatorRef": "RULE-CONSTRAINT-GEN-V3",
  "sourceDataUsed": false,
  "sourceRefs": [],
  "schemaRef": "delivery-test-v3",
  "dataCategories": [
    "synthetic.order",
    "synthetic.workflow",
    "synthetic.tenant"
  ],
  "classificationDecisionRef": "SYN-CLASSIFICATION-DEMO",
  "privacyEvaluationRef": "SYN-EVAL-PRIV-DEMO",
  "utilityEvaluationRef": "SYN-EVAL-UTILITY-DEMO",
  "allowedPurposeRefs": [
    "integration_testing",
    "performance_testing"
  ],
  "recipientRefs": [
    "CI-SANDBOX",
    "PERFORMANCE-LAB"
  ],
  "retentionPolicyRef": "approved_test_data_retention",
  "releaseState": "APPROVED_FOR_NAMED_USE"
}
~~~

**Đây là manifest giả**, chưa phản ánh approval thật. Production implementation phải ràng buộc **content hash/version, actor authority, evidence, artifact store và key/access controls**.

### 35.7. Nghiệm thu

- Test fixtures không dùng dữ liệu production thật khi không cần.
- Không chứa live contacts, credentials, signed URLs hoặc raw notes.
- Keys và workflow events đồng nhất theo tenant.
- Privacy checks không cho near-duplicate/memorized records bị phát hành ngoài scope.
- Utility checks phù hợp từng use case, không giả định một bộ data dùng cho mọi thứ.
- Document/PDF/text layer/metadata và embeddings được review.
- Generator/model/intermediate artifacts có owner và lifecycle.
- BI/AI/vendors nhận đúng release, không tự xem raw source.
- Không dùng synthetic dashboards làm báo cáo nghiệp vụ thật.
- Khi revoke, copies/checkpoints/provider snapshots được xử lý theo target evidence.
- Public release, nếu có, cần approval riêng.
- Validation khẳng định **trong scope đã kiểm tra**, không hứa “không thể tái nhận diện trong mọi điều kiện”.

### 35.8. Câu hỏi thực hành

1. Vì sao đổi tên khách và phone không đủ biến production clone thành synthetic?
2. Khi nào rule-based generator phù hợp hơn GAN/LLM?
3. Vì sao nearest-neighbor overlap cao cần review nhưng overlap bằng 0 chưa đủ?
4. Differential privacy bảo vệ đơn vị nào và cần accounting ra sao?
5. Nếu generator chỉ dùng aggregate stats, khi nào vẫn có risk?
6. Tại sao time-series hiếm dễ gợi lại sự kiện thực?
7. Ràng buộc tenant/order/shipment nào quan trọng cho security tests?
8. Vì sao text layer PDF có thể làm lộ dữ liệu dù ảnh đã thay?
9. Một model đã train từ source sau khi source xóa cần review gì?
10. Vì sao dữ liệu được duyệt cho CI không tự được public?
11. TSTR giúp đánh giá utility nào, có đo privacy không?
12. Khi vendor có quyền query generator nhiều lần, rủi ro khác gửi CSV thế nào?
13. Vì sao một seed cố định không phải privacy guarantee?
14. Khi làm RAG demo, phải quản lý embeddings/chunks thế nào?
15. Những artifact nào thường bị quên trong deletion?
16. Một đánh giá fairness tốt có thay đánh giá privacy không?

## 36. Checklist trước khi phát hành synthetic data

- **Purpose:** Mục đích cụ thể, recipient và hành động cho phép được mô tả.
- **Source necessity:** Có thể dùng rules/no-source thay production không?
- **Owner:** Data owner/generator owner/privacy reviewer có thẩm quyền.
- **Categories:** Source và generated content được phân loại theo nội dung.
- **Scope:** Tenant/record/field/time window chỉ đủ cho task.
- **Consent/legal/contractual:** Ngữ cảnh sử dụng dữ liệu nguồn được kiểm tra khi áp dụng.
- **Generator:** Rule, statistical, ML hoặc LLM được chọn có lý do.
- **Provenance:** SourceRefs, model/parameters, transformations và versions được ghi.
- **No-live-contact:** Email/SMS/payment integrations dùng sandbox/mocks.
- **Credentials:** Không có token, password, KMS key hay signed URL trong data.
- **Schema:** Datatypes/nullability/enums đúng contract.
- **Integrity:** PK/FK, tenant isolation, sums, time ordering và state transitions.
- **Scenarios:** Normal, edge, invalid, retries, out-of-order và hold/deletion.
- **Realism:** Distribution/correlations đủ theo mục tiêu, không overfit nguồn.
- **Privacy:** Exact/near duplicates, rare records, inference/linkage đánh giá.
- **DP:** Nếu công bố DP, có adjacency, epsilon/delta, clipping, accounting và assumptions.
- **LLM:** Không gửi raw prompt/source ra bên ngoài trái scope; output scan.
- **Unstructured:** PDF/OCR/text layer/EXIF/hidden files được kiểm tra.
- **AI:** Embeddings, chunks, model weights/checkpoints và provider logs có lifecycle.
- **Fairness:** Subgroups/risk và mode collapse được xem xét khi phù hợp.
- **Release gate:** Từng evaluation pass, owner approval và evidenceRef.
- **Classification:** Không mặc định Synthetic = Public/anonymous.
- **Isolation:** Sandbox accounts, IAM, KMS, network egress và CI guards.
- **Recipients:** QA, BI, AI, vendor, public có releases/permissions riêng.
- **Distribution:** Signed link/API hạn quyền và thời gian theo policy.
- **Monitoring:** Model/source drift, invalid release, duplicate detection.
- **Audit:** Metadata-only, không copy nearest real record vào ticket.
- **Retention:** Dataset, source caches, checkpoints, logs, backup và CI copies.
- **Deletion:** Source changes/revoke/hold được đối soát theo model/output.
- **Restoration:** Không đưa revoked artifacts vào serving sau restore.
- **Unknowns:** Residual risks và limits được ghi, không tự coi hoàn toàn an toàn.
- **Next review:** Schema, model version, training source, provider hoặc purpose đổi.

## 37. Tổng kết

**Synthetic data** là công cụ giúp giảm nhu cầu sao chép dữ liệu thật vào môi trường phân tích, AI, kiểm thử và demo. Nó có thể được tạo hoàn toàn từ quy tắc hoặc được mô hình học từ dữ liệu nguồn. **Tạo ra bản ghi mới không tự đồng nghĩa dữ liệu đã ẩn danh**, và utility cao cũng không chứng minh privacy tốt.

Chuỗi triển khai đáng tin cậy là **định nghĩa use case → ưu tiên generator không dùng raw source → tối thiểu hóa và phân loại nguồn nếu phải dùng → thiết kế constraints/generator → tạo candidate trong môi trường hạn quyền → kiểm tra schema, integrity, realism, privacy leakage và fairness → ghi manifest, version và approval theo recipient → phát hành có scope → quản lý logs, checkpoints, model, bản sao, retention, deletion và restore**.

Một kết quả tốt phải **đủ hữu dụng cho nhiệm vụ đã được chứng minh, không tự tạo thêm raw copies hoặc hành vi gửi dữ liệu tới endpoint thật, hạn chế rủi ro ghi nhớ/suy luận theo threat model và có bằng chứng rõ về giới hạn đánh giá**. Khi chưa chứng minh được mức bảo vệ cho một mục đích hoặc người nhận, giữ trạng thái **quarantine/review/restrict** thay vì gắn nhãn Public hoặc tuyên bố “hoàn toàn an toàn”.



