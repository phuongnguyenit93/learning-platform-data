# Cách ly mạng, môi trường và workload theo mức nhạy cảm

Trong hệ thống dữ liệu, việc chỉ đặt mật khẩu cho kho dữ liệu là chưa đủ. Một job Spark chạy sai quyền có thể đọc vùng dữ liệu cá nhân; một workflow thử nghiệm có thể dùng nhầm thông tin kết nối production; hoặc một container bị xâm nhập có thể kết nối ngang sang hệ thống khác trong cùng mạng. **Cách ly mạng, môi trường và workload theo mức nhạy cảm** nhằm thu hẹp phạm vi truy cập, giới hạn khả năng lan truyền sự cố và ngăn dữ liệu bị đưa ra ngoài nơi được phép xử lý.

Bài học thuộc chương **Bảo mật dữ liệu** của module **DATA_ENGINEERING**. Nội dung áp dụng cho thiết kế kho dữ liệu và kiến trúc lakehouse, pipeline thu thập/biến đổi theo lô hoặc thời gian thực, điều phối tác vụ, kiểm tra chất lượng, theo dõi nguồn gốc dữ liệu và vận hành bằng dbt, Spark cùng các công cụ DataOps. Các tên tài nguyên và cấu hình trong ví dụ là giả định để học kiến trúc; khi triển khai phải đối chiếu hạ tầng thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân loại dữ liệu theo tác động khi lộ lọt, sửa đổi hoặc mất khả năng truy cập, rồi xác định ranh giới tin cậy tương ứng.
2. Thiết kế phân đoạn mạng và luồng truy cập cho các vùng ingestion, Bronze, Silver, Gold, hệ thống điều phối và consumer.
3. Phân biệt cách ly **mạng**, **môi trường** và **workload**, cùng giới hạn của từng lớp kiểm soát.
4. Gắn danh tính workload, quyền dữ liệu và khóa mã hóa với mức nhạy cảm theo nguyên tắc đặc quyền tối thiểu.
5. Đề xuất kiểm soát và bằng chứng kiểm thử cho pipeline Spark/dbt, môi trường phát triển, môi trường vận hành và quá trình đưa dữ liệu ra ngoài.
6. Xử lý tình huống một pipeline hoặc môi trường ít tin cậy cố truy cập dữ liệu nhạy cảm.

## 2. Bắt đầu từ mức nhạy cảm của dữ liệu

Mức nhạy cảm phản ánh hậu quả nếu dữ liệu bị truy cập, sửa đổi hoặc truyền đi trái phép. Không nên chỉ nhìn tên bảng hoặc nơi lưu trữ; **cột, bản ghi, tập kết quả và sản phẩm dữ liệu dẫn xuất** đều có thể mang tính nhạy cảm.

Một khung phân loại minh họa:

| Mức | Ví dụ dữ liệu | Nguyên tắc xử lý |
|---|---|---|
| **Public (Công khai)** | Bộ dữ liệu đã được duyệt công bố rộng rãi | Vẫn cần bảo vệ tính toàn vẹn và tính sẵn sàng; quyền công bố phải được xác nhận. |
| **Internal (Nội bộ)** | Chỉ số vận hành chưa công bố, metadata kỹ thuật không nhạy cảm | Giới hạn cho tài khoản/ứng dụng nội bộ có nhu cầu hợp lệ. |
| **Confidential (Mật)** | Doanh thu chi tiết theo khách hàng, lịch sử giao dịch, thông tin đối tác | Kiểm soát quyền theo vai trò, mạng riêng, theo dõi truy cập và xuất dữ liệu. |
| **Restricted (Hạn chế nghiêm ngặt)** | Thông tin định danh cá nhân nhạy cảm, bí mật xác thực, dữ liệu được bảo vệ theo quy định/điều khoản riêng | Cách ly chặt chẽ; chỉ workload chuyên trách, danh tính riêng, hạn chế xuất dữ liệu, mã hóa và giám sát nghiêm ngặt. |

Đây là **mô hình đề xuất để học tập**, không phải thang phân loại bắt buộc của mọi tổ chức. Hệ thống thực tế cần chuẩn hóa tên mức độ, chủ sở hữu, nghĩa vụ pháp lý và thời gian lưu giữ. Không mặc định mọi dữ liệu cá nhân đều có cùng mức; đánh giá theo bối cảnh và rủi ro.

Ví dụ dòng sự kiện đơn hàng:

| Trường | Mức minh họa | Lưu ý khi chuyển đổi |
|---|---|---|
| `order_id` | Internal/Confidential | Có thể trở thành định danh gián tiếp khi kết hợp với dữ liệu khác. |
| `customer_email`, `phone` | Restricted | Giới hạn tại vùng dữ liệu có kiểm soát; không ghi vào log/debug. |
| `shipping_address` | Restricted | Không chuyển sang sandbox phân tích nếu không có phê duyệt và mục đích phù hợp. |
| `amount`, `currency` | Confidential | Dữ liệu tài chính chi tiết có thể bị suy ra theo khách hàng. |
| Doanh thu tổng hợp theo ngày | Internal hoặc Confidential | Mức độ phụ thuộc kích thước nhóm, khả năng tái định danh và chính sách công bố. |

**Quy tắc lan truyền nhãn:** dữ liệu dẫn xuất thường **kế thừa mức nhạy cảm cao nhất của đầu vào** cho đến khi có phép biến đổi giảm nhạy cảm được định nghĩa, kiểm thử và phê duyệt. Chỉ xóa tên cột hoặc băm email chưa đủ để kết luận ẩn danh; kết hợp thêm dữ liệu vẫn có thể tái định danh. Với tập tổng hợp có nhóm rất nhỏ, nguy cơ lộ thông tin cá nhân cũng có thể còn tồn tại.

## 3. Ba lớp cách ly và sự khác biệt

| Lớp cách ly | Mục đích | Biện pháp điển hình | Giới hạn cần hiểu |
|---|---|---|---|
| **Mạng (network)** | Ngăn kết nối không được phép giữa các vùng/trạm/workload | Subnet/VPC/VNet, firewall, security group, private endpoint, egress gateway, NetworkPolicy | Được kết nối mạng **không đồng nghĩa** có quyền đọc dữ liệu; ngược lại khóa truy cập bị lộ vẫn nguy hiểm nếu có đường mạng phù hợp. |
| **Môi trường (environment)** | Không cho hoạt động dev/test, CI hoặc thử nghiệm ảnh hưởng hay lấy dữ liệu production | Tách tài khoản/project, cluster, bucket, catalog, KMS key, secrets, danh tính và pipeline triển khai | Tách namespace hoặc đặt tên bucket khác nhau đơn thuần chưa đủ nếu quyền và mạng vẫn dùng chung. |
| **Workload** | Mỗi job chỉ chạy với quyền, tài nguyên và nguồn dữ liệu nó cần | Identity riêng, IAM/RBAC/ABAC, service account, admission policy, compute isolation, quota, sandbox, giới hạn egress | Hai job trong cùng cluster có thể vẫn chia sẻ nút, mạng hoặc control plane; phải hiểu mức cô lập thực tế. |

Ba lớp bổ trợ nhau theo nguyên tắc **phòng thủ theo chiều sâu**. Ví dụ job dbt chỉ cần bảng Silver đã khử định danh sẽ không được nhận quyền đọc toàn bộ vùng Bronze chứa PII, dù nằm trong một mạng riêng.

### 3.1. Nhận diện ranh giới tin cậy

Một ranh giới tin cậy hình thành khi mức nhạy cảm, chủ sở hữu hoặc đặc quyền quản trị thay đổi. Các điểm thường cần vạch ranh giới:

- Nguồn bên ngoài → cổng tiếp nhận sự kiện/file.
- Tác vụ ingestion → vùng raw/Bronze chứa dữ liệu nguồn.
- Bronze có PII → Silver đã chuẩn hóa hoặc giảm nhạy cảm.
- Silver/Gold → người dùng phân tích, BI, đối tác hoặc API.
- Môi trường CI/dev/test → tài nguyên production.
- Pod/container/job này → pod/container/job khác trong cùng cụm.
- Dịch vụ dữ liệu nội bộ → Internet, dịch vụ SaaS, kho lưu trữ ngoài tổ chức.

Nếu không xác định rõ các ranh giới này, một pipeline có thể được cấp quyền chung “để chạy được”, làm hỏng mục tiêu cách ly ngay từ thiết kế.

## 4. Thiết kế phân đoạn mạng cho pipeline dữ liệu

Đối với kiến trúc lakehouse điển hình, nên tổ chức luồng dữ liệu theo các **vùng có chức năng và độ tin cậy khác nhau**. Minh họa:

```mermaid
flowchart LR
    EXT["Nguồn / producer bên ngoài"]
    IN["Vùng ingestion<br/>API, broker, file gateway"]
    RAW["Vùng Restricted<br/>Bronze / raw PII"]
    TR["Workload chuyển đổi<br/>Spark chuẩn hóa, giảm nhạy cảm"]
    CUR["Vùng Confidential<br/>Silver"]
    GOLD["Vùng phục vụ<br/>Gold / data mart"]
    BI["BI / Consumer được cấp quyền"]
    CAT["Catalog + lineage + policy"]
    OBS["Logs / metrics / audit tập trung"]
    EXT -->|"TLS, xác thực và kiểm tra đầu vào"| IN
    IN -->|"kênh ghi giới hạn"| RAW
    RAW -->|"quyền đọc riêng của job"| TR
    TR -->|"đầu ra được kiểm thử"| CUR
    CUR -->|"dbt/Spark theo vai trò"| GOLD
    GOLD -->|"view/API kiểm soát"| BI
    CAT -. "metadata / nhãn / lineage" .-> RAW
    CAT -. "metadata / nhãn / lineage" .-> GOLD
    IN -. "audit" .-> OBS
    TR -. "audit" .-> OBS
    GOLD -. "audit" .-> OBS
```

Sơ đồ thể hiện **luồng được mong đợi**, không hàm ý mỗi mũi tên đều mở truy cập hai chiều. Tùy nền tảng, một service có thể cần kết nối điều khiển/giám sát riêng; mọi luồng cần được liệt kê trong ma trận allowlist.

### 4.1. Các nguyên tắc phân đoạn

1. **Default deny:** chặn lưu lượng liên vùng theo mặc định; chỉ mở đúng kết nối được xác định từ nguồn tới đích.
2. **Chọn đường vào và đường ra:** ingestion có thể nhận từ gateway được chỉ định, trong khi nơi lưu dữ liệu Restricted không trực tiếp nhận kết nối từ Internet.
3. **Tách data plane và control plane:** quyền điều phối job, quản lý hạ tầng và đọc payload không nên cùng một danh tính hoặc cùng một tuyến truy cập không kiểm soát.
4. **Ưu tiên private connectivity:** với object storage, database, registry, secret manager và dịch vụ nền tảng có hỗ trợ, ưu tiên endpoint riêng và giới hạn egress.
5. **Kiểm tra cả chiều thoát:** job có thể đọc dữ liệu nhạy cảm nhưng không được tự gửi payload tới địa chỉ bên ngoài tùy ý; cổng egress và chính sách domain/dịch vụ là lớp kiểm soát quan trọng.
6. **Mã hóa vẫn bắt buộc:** mạng riêng không thay thế TLS, xác thực hai đầu khi phù hợp, kiểm soát identity và mã hóa dữ liệu lưu trữ.

Ví dụ ma trận kết nối tối thiểu:

| Nguồn | Đích | Cho phép? | Điều kiện |
|---|---|---|---|
| Gateway ingestion | Broker/service tiếp nhận | Có | TLS và xác thực producer, cổng dịch vụ cụ thể. |
| Workload transform Restricted | Bucket Bronze Restricted | Có | Chỉ identity job đã phê duyệt, thao tác đọc theo prefix/bảng cần thiết. |
| Workload transform Restricted | Bucket Silver đã chuẩn hóa | Có | Chỉ quyền ghi output được phê duyệt; có kiểm thử xử lý dữ liệu nhạy cảm. |
| Job BI thông thường | Bucket Bronze Restricted | **Không** | Chỉ được đọc Gold hoặc view đã cấp quyền. |
| Sandbox dev | Database/secret production | **Không** | Sử dụng dữ liệu tổng hợp hoặc dữ liệu thử nghiệm riêng. |
| Pod xử lý PII | Internet tùy ý | **Không** | Chỉ egress theo danh sách dịch vụ được duyệt, thông qua gateway nếu cần. |
| Hệ thống giám sát | Dịch vụ thu audit | Có, có kiểm soát | Chỉ gửi metadata và chỉ số đã được sàng lọc, tránh lộ payload/secret. |

**Cấp quyền mạng và cấp quyền dữ liệu là hai quyết định khác nhau.** Dù policy cho phép kết nối tới storage, identity của ứng dụng vẫn phải bị giới hạn thao tác trên đúng tài nguyên. Tương tự, có IAM permission nhưng không có tuyến mạng phù hợp sẽ không tự tạo được một kết nối.

### 4.2. Egress và rủi ro đi đường vòng

Kiểm soát kết nối ra ngoài thường bị bỏ sót vì pipeline cần tải thư viện, gửi log, gọi dịch vụ bên thứ ba hoặc đồng bộ metadata. Cần phân loại từng điểm đến:

- Kho phụ thuộc/phần mềm: nên dùng artifact registry nội bộ hoặc mirror được kiểm soát cho runtime production.
- Dịch vụ metadata, secrets, object storage: ưu tiên đường riêng, kiểm soát identity và log truy cập.
- Kênh hỗ trợ/debug: không cho phép tự do sao chép dữ liệu Restricted vào ticket, chat, email hoặc log.
- Dịch vụ xuất bản dữ liệu: chỉ mở cho workload egress chuyên trách, có duyệt mục đích, masking/aggregation và ghi lại bản xuất.

Chỉ kiểm soát theo IP hoặc DNS chưa đủ trong mọi tình huống. Phải kiểm tra khả năng đổi đích, proxy, dịch vụ trung gian, token bị lộ và những cách xuất dữ liệu thông qua hệ thống vốn đã được cho phép. Việc giám sát phải tuân theo quy định lưu giữ và quyền riêng tư.

## 5. Cách ly môi trường dev, test, staging và production

Mục đích của cách ly môi trường là tránh để việc phát triển và thử nghiệm sở hữu đặc quyền production.

| Thành phần | Dev/test | Production |
|---|---|---|
| **Dữ liệu** | Synthetic, đã giảm nhạy cảm hoặc snapshot được phê duyệt, tối thiểu hóa trường | Dữ liệu thật theo phân loại và retention policy. |
| **Identity** | Tài khoản/service account riêng, quyền trên tài nguyên test | Danh tính machine riêng cho mỗi job production, không dùng credential chung. |
| **Network** | Vùng mạng/cluster/project tách biệt; mặc định không truy cập trực tiếp storage production | Hạn chế ingress/egress, có giám sát và cổng quản trị riêng. |
| **Secrets và khóa** | Secrets, KMS key, kết nối và token riêng | Secrets/khóa production chỉ cấp cho workload production đã phê duyệt. |
| **CI/CD** | Quyền xây dựng/test và đọc dữ liệu mẫu | Cấp quyền triển khai theo pipeline đã kiểm soát, có phê duyệt cho thay đổi nhạy cảm. |
| **Catalog/lineage** | Có thể dùng môi trường metadata giả lập, gắn nhãn thử nghiệm | Metadata có owner, phân loại, nguồn gốc và dấu vết kiểm toán thật. |

Với dữ liệu Restricted, tách **tài khoản/project và tài nguyên lưu trữ** thường tạo ranh giới rõ ràng hơn chỉ tách database/schema hay Kubernetes namespace. Nếu vì điều kiện thực tế cần dùng chung hạ tầng, phải đánh giá rủi ro chia sẻ control plane, quản trị viên, node, network và secret storage; kiểm soát bù trừ cần được phê duyệt.

### 5.1. Không tự sao chép dữ liệu production vào test

Quy trình ưu tiên:

1. Xác định tình huống cần tái hiện (lỗi schema, hiệu năng, dữ liệu bất thường).
2. Tạo dữ liệu **synthetic** phản ánh cấu trúc và phân phối quan trọng mà không dùng thông tin định danh thật, nếu đáp ứng được mục tiêu test.
3. Nếu bắt buộc dùng bản trích từ nguồn thật, xác định căn cứ cho phép, giảm trường, masking/tokenization, kiểm tra nguy cơ tái định danh và áp chính sách truy cập tương ứng.
4. Chuyển dữ liệu qua pipeline xuất có kiểm soát, ghi lại source, người duyệt, mục đích, phạm vi và hạn xóa.
5. Kiểm tra rằng log, cache, notebook, artifact CI, file tạm và backup không giữ lại dữ liệu ngoài thời hạn.

**Pseudonymization/tokenization** giúp giảm phơi lộ nhưng thường không mặc nhiên làm dữ liệu hết nhạy cảm, nhất là khi còn bảng ánh xạ hoặc có thể liên kết các tập dữ liệu.

### 5.2. Hạn chế quyền triển khai từ CI/CD

Pipeline CI có thể chạy `dbt compile`, unit test, kiểm tra schema và build image bằng thông tin test. Công đoạn deploy production cần một identity có phạm vi rõ, quyền ngắn hạn khi có thể và cấu hình đã qua review. Không đưa file credential production vào repository, artifact build hoặc biến môi trường hiển thị công khai trong log.

Tách vai trò **người sửa mã**, **người phê duyệt triển khai**, **runtime identity** và **người quản trị secrets** giúp hạn chế khả năng một tài khoản đơn lẻ vừa thay đổi mã vừa đọc hoặc xuất toàn bộ dữ liệu nhạy cảm.

## 6. Cách ly workload: Spark, dbt, ingestion và orchestration

Workload là đơn vị thực thi như pod, container, job, notebook, workflow hoặc tác vụ batch. Mỗi workload cần có **danh tính riêng**, quyền đúng dữ liệu, tuyến kết nối được chỉ định và giới hạn tài nguyên phù hợp.

| Workload | Nhu cầu hợp lệ | Ranh giới nên áp dụng |
|---|---|---|
| **Ingestion batch/stream** | Nhận dữ liệu nguồn và ghi raw/Bronze | Identity chỉ ghi vùng raw phù hợp; không đọc toàn kho Gold, không tùy ý gọi Internet. |
| **Spark xử lý Restricted** | Đọc raw PII, chuẩn hóa, làm sạch, tạo output được phép | Compute riêng hoặc pool được kiểm soát; đọc prefix/table có phạm vi; writer chỉ ghi vùng đã phê duyệt. |
| **dbt transform Gold** | Đọc bảng Silver đã chuẩn hóa, ghi mô hình Gold | Warehouse role không đọc raw PII nếu không cần; schema đích và quyền DDL rõ ràng. |
| **Data quality job** | Kiểm tra rule, phát số liệu trạng thái | Cấp quyền tối thiểu để đo; kết quả kiểm thử tránh chứa mẫu dữ liệu nhạy cảm không cần thiết. |
| **Orchestrator** | Lập lịch, kích hoạt job, ghi trạng thái | Identity điều phối khác identity đọc dữ liệu; mỗi tác vụ dùng service account riêng nếu nền tảng hỗ trợ. |
| **Notebook/sandbox** | Khám phá dữ liệu được cấp | Cách ly session, giới hạn idle/egress, không truy cập vùng Restricted qua quyền mặc định. |

### 6.1. Spark cần xem xét gì?

Spark thường có **driver, executor và giao tiếp nội bộ**. Nếu chạy trên Kubernetes hoặc cụm có autoscaling, pod/node có thể thay đổi theo phiên chạy:

- Phân biệt identity của driver, executor và identity dùng truy cập storage; tránh cấp quyền rộng cho cả cụm chỉ vì một job cần đọc PII.
- Giới hạn nơi job gửi log, shuffle, checkpoint, spill, temporary files và output. Các tệp trung gian có thể chứa dữ liệu nhạy cảm dù bảng Gold cuối cùng đã tổng hợp.
- Kiểm soát thư viện, UDF, package và image thực thi để tránh đưa mã chưa được duyệt vào workload Restricted.
- Nếu Spark phải giao tiếp driver–executor, bổ sung allowlist đúng cổng/nhãn thực tế; chính sách quá chặt có thể làm job fail, còn mở toàn bộ mạng sẽ phá mục tiêu cách ly.
- Khi retry hoặc backfill, sử dụng danh tính và vùng lưu trữ đúng môi trường, bảo đảm không ghi đè sang vùng ít nhạy cảm.

Tách node pool hoặc compute cluster cho workload Restricted giúp giảm chia sẻ tài nguyên với notebook không tin cậy. Tuy nhiên, tách compute **không thay thế** IAM, mã hóa, bảo vệ scheduler và kiểm soát dữ liệu đầu ra.

### 6.2. dbt và warehouse cần xem xét gì?

Chạy dbt thường do một identity kết nối tới warehouse. Với pipeline phục vụ Gold:

- Tách role chạy production khỏi role phát triển; đặt quyền ở mức schema/table/view và thao tác cần thiết.
- Mô hình Gold nên đọc từ các bảng Silver đã được giảm nhạy cảm khi có thể.
- Cấm job dbt thông thường truy vấn bảng PII raw chỉ để “dễ join”; nếu có nhu cầu, tạo mô hình chuyên trách và kiểm soát thêm.
- Rà soát artifact như `manifest.json`, `run_results.json`, compiled SQL, log test và query history: chúng có thể chứa tên tài sản, cấu trúc hoặc đôi khi giá trị đầu vào nhạy cảm.
- Dùng contract tests, data tests, lineage và grants để kiểm chứng việc thay đổi mô hình không mở rộng phạm vi dữ liệu nhạy cảm ngoài dự kiến.

Ví dụ **mẫu phân quyền mang tính thiết kế**, không phải lệnh SQL áp dụng nguyên xi cho mọi warehouse:

```text
principal: svc_dbt_gold_prod
environment: production
allowed_read:
  - silver.orders_masked
  - silver.dim_dates
allowed_write:
  - gold.fct_orders
denied_read:
  - bronze.customer_raw
  - security.token_mapping
allowed_egress:
  - warehouse_endpoint
  - approved_telemetry
```

Danh sách này cần được chuyển thành IAM/GRANT/firewall hoặc policy tương ứng của nền tảng và được kiểm thử bằng danh tính thật.

### 6.3. Orchestrator không nên trở thành siêu tài khoản

Các công cụ điều phối thường giữ kết nối, parameter, metadata và cơ chế kích hoạt hàng loạt job. Không nên dùng một credential có quyền đọc/ghi mọi vùng dữ liệu cho tất cả tác vụ. Thay vào đó, cấp mỗi tác vụ identity riêng hoặc ủy quyền ngắn hạn, kiểm soát quyền tạo job, truy cập secrets và khả năng chỉnh sửa DAG. Audit phải ghi được ai thay đổi workflow, job chạy bằng danh tính nào và phiên bản mã nào.

## 7. Ví dụ NetworkPolicy cho vùng dữ liệu nhạy cảm trên Kubernetes

Đây là ví dụ **từng phần** nhằm minh họa ý tưởng `default deny` rồi mở riêng một luồng đã duyệt. Giả sử namespace `restricted-data` chứa pod gắn nhãn `app=pii-transform`; dịch vụ metadata ở namespace `catalog-services` có pod gắn nhãn `app=catalog-api`, lắng nghe TCP 443.

**Bước 1 — chặn mặc định cả ingress và egress của các pod trong namespace:**

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: restricted-data
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

**Bước 2 — chỉ cho pod transform kết nối tới API metadata đã chỉ định:**

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-transform-to-catalog
  namespace: restricted-data
spec:
  podSelector:
    matchLabels:
      app: pii-transform
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: catalog-services
          podSelector:
            matchLabels:
              app: catalog-api
      ports:
        - protocol: TCP
          port: 443
```

Ý nghĩa:

- Policy thứ nhất chọn **tất cả pod** trong `restricted-data` và không khai báo luồng ingress/egress nào được phép.
- Policy thứ hai chỉ mở egress TCP 443 từ pod `pii-transform` tới pod `catalog-api` trong namespace đích có nhãn tương ứng. Kubernetes cộng các luồng allow giữa các policy áp dụng, không có thứ tự “deny ghi đè allow”.
- Để kết nối giữa hai pod thực sự hoạt động, **policy ingress ở phía đích** cũng phải cho phép khi namespace/pod đích bị cô lập ingress.
- Ví dụ chưa mở DNS, storage, driver–executor, API server, metrics hay các luồng vận hành khác; muốn chạy workload thật phải liệt kê và kiểm tra từng luồng cần thiết.

**Giới hạn quan trọng:** Kubernetes `NetworkPolicy` chỉ phát huy tác dụng khi plugin mạng/CNI thực thi chính sách; không đảm nhiệm IAM, bảo vệ secrets, mã hóa hay cấp quyền object storage. Nó thường không cung cấp allowlist theo FQDN một cách gốc và đầy đủ; cần giải pháp mạng/egress phù hợp nếu muốn kiểm soát đích ngoài cluster. Không đưa hai manifest trên vào production mà không kiểm tra đường giao tiếp và biện pháp bảo vệ bổ sung.

Việc sử dụng Kubernetes namespace cho tổ chức workload hữu ích nhưng **namespace đơn lẻ không phải ranh giới bảo mật tuyệt đối**: vẫn cần RBAC, Pod Security, node/runtime isolation, kiểm soát admission, secrets và lớp mạng. Với workload Restricted có mức rủi ro cao, cân nhắc cluster hoặc tài khoản/cloud project riêng tùy yêu cầu.

## 8. Gắn phân loại dữ liệu với policy và tự động hóa DataOps

Để kiểm soát không lệ thuộc vào việc nhớ cấu hình thủ công, catalog và pipeline triển khai nên liên kết **mức nhạy cảm → vùng thực thi → identity → quyền đọc/ghi → tuyến mạng → giám sát**.

Ví dụ bản mô tả chính sách giả định, **không phải định dạng chuẩn của sản phẩm**:

```yaml
dataset: bronze.customer_events
classification: restricted
owner: customer-domain
environment: production
approved_workloads:
  - id: svc_customer_ingest_prod
    permissions: [write]
    zone: ingest-restricted
  - id: svc_customer_transform_prod
    permissions: [read]
    zone: compute-restricted
denied_environments: [dev, test, sandbox]
export:
  approval_required: true
  target_classification: restricted
  deidentification_review: required
observability:
  audit_access: true
  detect_unusual_egress: true
  avoid_sensitive_payload_in_logs: true
```

Định nghĩa chính sách chỉ hữu ích khi được **chuyển thành enforcement thực tế**: tài khoản/role, access control trên catalog và storage, network segmentation, egress control, admission policies, data masking, logging. Việc gắn nhãn `restricted` trong YAML mà không đồng bộ quyền và kiểm thử là chưa đủ.

### 8.1. Cổng kiểm tra trước triển khai

| Cổng kiểm tra | Câu hỏi cần trả lời | Bằng chứng |
|---|---|---|
| Phân loại & lineage | Input/derived data có đúng nhãn; output có thực sự giảm nhạy cảm? | Catalog, mapping cấp cột, review biện pháp giảm nhạy cảm. |
| Danh tính & quyền | Workload được cấp đúng nguồn/đích và thao tác cần thiết? | Policy diff, IAM/GRANT review, kết quả kiểm thử truy cập. |
| Mạng & egress | Chỉ có những luồng đã duyệt? | NetworkPolicy/firewall diff, kiểm tra kết nối cho phép và bị từ chối. |
| Môi trường | Dev/test/CI có đường vào production hoặc secrets thật không? | Kết quả kiểm thử cách ly, inventory secrets và tài khoản. |
| Runtime | Image/package, node pool, sandbox và secrets đáp ứng rủi ro? | Build provenance, scan, admission log và cấu hình compute. |
| Logs & audit | Có nhận diện được truy cập, xuất dữ liệu và thay đổi quyền không? | Audit event có timestamp, identity, resource, kết quả và retention. |

Trong CI/CD, các kiểm tra tĩnh giúp chặn policy bất thường trước khi deploy. Tuy nhiên, **kiểm tra âm tính ở runtime** vẫn cần thiết: dùng identity thử nghiệm cố đọc dữ liệu Restricted từ sandbox, thực hiện kết nối trái phép và xác nhận hệ thống **từ chối**. Chỉ chứng minh job được phép chạy thành công chưa đủ chứng minh cách ly.

### 8.2. Quan sát và xử lý sự cố

Các tín hiệu nên theo dõi:

- Truy vấn bất thường vào bảng Restricted, thay đổi quyền IAM/GRANT, tạo token hoặc policy mới.
- Workload mới chạy ở namespace/cluster nhạy cảm, image hoặc package chưa được duyệt.
- Egress từ vùng Restricted tới endpoint chưa có trong allowlist; khối lượng truyền ra tăng đột biến.
- Lỗi xác thực dồn dập, truy cập chéo môi trường, thay đổi cấu hình firewall/NetworkPolicy.
- Bản sao dữ liệu bất ngờ xuất hiện trong notebook, log, checkpoint, object storage phụ hoặc artifact của pipeline.

Khi có nghi vấn:

1. Xác định identity, workload, phiên bản mã, tài nguyên, thời gian và phạm vi truy cập từ audit.
2. Giới hạn hoặc thu hồi quyền/đường mạng liên quan theo quy trình sự cố; tránh làm mất bằng chứng cần điều tra.
3. Kiểm tra các bản sao đã được sinh ra, bao gồm output, cache, temp, checkpoint và hệ thống nhận log.
4. Xử lý nguyên nhân, xoay secrets nếu bị lộ, sửa chính sách và chạy lại test cho luồng được phép/bị chặn.
5. Cập nhật lineage, phân loại, trạng thái sự cố và hành động phòng ngừa; chỉ mở lại sau khi đã xác minh an toàn.

## 9. Tình huống thực tế: một workflow thử nghiệm muốn đọc PII

Giả sử hệ thống xử lý đơn hàng có ba vùng:

| Vùng | Dữ liệu | Workload được phê duyệt |
|---|---|---|
| **A — Production Restricted** | `bronze.orders_raw` chứa `customer_email`, `shipping_address`, `amount` | `svc_ingest_prod` ghi và `svc_mask_prod` đọc để giảm nhạy cảm. |
| **B — Production Confidential** | `silver.orders_masked` giữ `order_id`, `amount`, vùng địa lý đã tổng quát hóa; bỏ email/địa chỉ chi tiết | `svc_mask_prod` ghi; `svc_dbt_prod` đọc để tạo Gold. |
| **C — Dev sandbox** | `orders_synthetic` mô phỏng dữ liệu đơn hàng, không dùng định danh thật | Notebook của developer và job kiểm thử. |

Một developer tạo notebook ở C, thử truy vấn thẳng `bronze.orders_raw` vì tập synthetic không có trường email để tái hiện một lỗi mapping. Notebook có thể được gọi qua một orchestrator chạy chung với production.

**Phân tích rủi ro:**

- Nhu cầu debug hợp lệ **không tự tạo quyền** đọc PII production.
- Nếu orchestrator dùng một credential có quyền đọc tất cả nguồn, notebook có thể lợi dụng đường quản trị để truy cập A dù mạng C đã tách.
- Nếu có tuyến mạng C → A nhưng IAM chặn, ranh giới quyền đang giúp giảm rủi ro; nên đóng cả tuyến không cần thiết để tránh lệ thuộc vào một lớp kiểm soát.
- Việc xuất bản một bản masked từ A sang B cần được kiểm tra cả dữ liệu đầu ra, log, checkpoint và nguy cơ tái định danh.

**Hướng xử lý:** tái hiện lỗi bằng synthetic fixture. Nếu không đủ, nhóm sở hữu dữ liệu có thể tạo một **bộ mẫu được phê duyệt và giảm nhạy cảm** thông qua workload trong A, kiểm tra đầu ra trước khi đưa sang C; không cấp notebook quyền truy cập trực tiếp A. Các thay đổi quyền ngoại lệ cần được phê duyệt, giới hạn thời gian và ghi audit.

## 10. Bài thực hành thiết kế kiểm soát

Bạn được giao đề xuất ranh giới bảo mật cho hệ thống gồm Kafka tiếp nhận sự kiện khách hàng, Spark chuyển đổi vào lakehouse, dbt tạo data mart và dashboard BI.

**Thông tin tình huống:**

- Sự kiện chứa `customer_id`, `email`, `order_id`, `amount`, `event_time`.
- `email` được tổ chức phân loại **Restricted**; `amount` gắn với khách hàng được phân loại **Confidential**.
- Spark job `pii-transform` cần đọc raw, loại bỏ email khỏi bảng Silver, nhưng lưu được `customer_id` để phục vụ một phép join theo quy tắc đã duyệt.
- dbt job `gold-orders` cần tổng hợp doanh thu theo ngày từ Silver; không cần email.
- Developer có notebook trong dev sandbox để kiểm thử logic tổng hợp bằng dữ liệu synthetic.
- Dashboard BI chỉ cần Gold đã tổng hợp và được phê duyệt.

**Yêu cầu:**

1. Vẽ sơ đồ ít nhất bốn vùng: ingestion, raw Restricted, compute chuyển đổi, Gold/BI; bổ sung dev sandbox và đường dữ liệu đi qua ranh giới.
2. Lập ma trận allow/deny cho ít nhất sáu cặp nguồn–đích, gồm đường truy cập hợp lệ và tối thiểu hai trường hợp bị từ chối.
3. Xác định identity riêng cho Kafka ingestion, Spark transform, dbt Gold, notebook và BI. Ghi rõ vùng dữ liệu mỗi identity được đọc/ghi.
4. Đề xuất cách làm sạch dữ liệu để dev kiểm thử mapping email mà không nhận trực tiếp PII production.
5. Chọn ít nhất bốn kiểm thử có thể tự động hóa: ví dụ kiểm tra IAM, truy cập chéo môi trường, egress, dữ liệu nhạy cảm xuất hiện trong Gold, log hoặc file tạm.
6. Nêu ba nguồn bằng chứng phục vụ audit và cách xử lý khi phát hiện một đường kết nối trái phép.

### Gợi ý tự đối chiếu

- Kafka ingestion chỉ nên ghi raw được chỉ định; không nhận đặc quyền quản trị storage hoặc quyền đọc Gold.
- Spark transform Restricted cần quyền đọc raw, quyền ghi Silver đã duyệt và luồng kết nối điều hành/metadata cần thiết. Phải xét checkpoint, spill và log.
- dbt `gold-orders` đọc Silver, ghi Gold; **không có quyền** đọc `email` trong raw. BI chỉ đọc view/tables Gold được cấp.
- Dev sandbox sử dụng dữ liệu synthetic hoặc một bản trích đã được phê duyệt/giảm nhạy cảm. Không chia sẻ secrets hay service account với production.
- Ít nhất một test phải chứng minh truy cập **bị từ chối**: chẳng hạn notebook C không đọc được bảng A, kể cả qua identity điều phối.
- Sơ đồ mạng không đủ nếu IAM còn quyền quá rộng; kết hợp network policy, quyền storage/catalog, identity và audit để khẳng định cách ly.

## 11. Checklist triển khai

- [ ] Có bảng phân loại dữ liệu, owner, danh sách trường nhạy cảm và quy tắc kế thừa nhãn cho dữ liệu dẫn xuất.
- [ ] Đã vẽ ranh giới tin cậy, định nghĩa đúng luồng được phép/bị cấm cho ingestion, Bronze, Silver, Gold, BI và công cụ quản trị.
- [ ] Áp dụng default deny và chỉ mở ingress/egress tối thiểu; kiểm tra cả private endpoint, DNS, metadata, logging và đường ra ngoài.
- [ ] Dev/test/CI tách biệt với production về tài nguyên, identity, secrets, khóa và quyền dữ liệu.
- [ ] Mỗi job Spark/dbt/ingestion/orchestration dùng danh tính riêng với quyền đọc/ghi chính xác; không cấp tài khoản quản trị chung.
- [ ] Kiểm soát dữ liệu trung gian: log, temp, cache, checkpoint, snapshot, notebook, artifact CI và backup.
- [ ] Có test truy cập hợp lệ **và** truy cập bị từ chối trong CI/staging hoặc môi trường thử nghiệm có kiểm soát.
- [ ] Ghi audit theo identity, workload, phiên bản mã, dữ liệu đích, timestamp và kết quả; có quy trình điều tra, thu hồi và khôi phục.
- [ ] Đã rà soát tác động của việc giảm nhạy cảm và nguy cơ tái định danh trước khi chuyển dữ liệu sang vùng ít hạn chế hơn.

**Kết luận:** Cách ly hiệu quả bắt đầu từ **mức nhạy cảm và luồng dữ liệu thực tế**. Mạng giới hạn đường kết nối; môi trường ngăn thử nghiệm tác động production; workload identity giới hạn điều mà mỗi job được phép làm. Khi ba lớp được gắn với phân loại dữ liệu, lineage, kiểm thử và audit, kiến trúc data warehouse/lakehouse có thể phục vụ phân tích mà vẫn kiểm soát sự lan truyền và truy cập trái phép đối với dữ liệu nhạy cảm.
