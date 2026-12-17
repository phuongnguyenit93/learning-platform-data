# Lựa chọn triển khai tại chỗ, đám mây hoặc kết hợp

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt kiến trúc **tại chỗ (on-premises)**, **đám mây (cloud)** và **kết hợp (hybrid)** cho hệ thống data engineering; xác định thành phần nào ở đâu thay vì chỉ gắn một nhãn cho toàn bộ nền tảng.
2. Chuyển nhu cầu nghiệp vụ thành tiêu chí kiểm chứng về **vị trí và quyền sử dụng dữ liệu, độ trễ, tải xử lý, độ tin cậy, vận hành và tổng chi phí sở hữu**.
3. Phân biệt **điều kiện bắt buộc (hard gate)** với **tiêu chí đánh đổi (weighted trade-off)** khi lựa chọn phương án triển khai.
4. Đánh giá đường đi nguồn → ingestion → Bronze/Silver/Gold → BI/ML, kể cả network, CDC, Spark/dbt, catalog, phân quyền, backup và DataOps.
5. Tính toán sơ bộ khả năng truyền dữ liệu và TCO từ những giả định có đơn vị rõ ràng, nhận diện các biến nhạy cảm như egress, thời gian cluster nhàn rỗi và chi phí nhân sự.
6. Thiết kế thử nghiệm PoC và kế hoạch chuyển đổi có **chạy song song, đối chiếu, tiêu chí go/no-go, cutover và rollback**.
7. Trình bày đề xuất kiến trúc với lý do có thể kiểm toán thay vì kết luận một môi trường luôn tốt hơn môi trường khác.

Trong module **DATA_ENGINEERING**, đội kỹ thuật thiết kế kho dữ liệu/lakehouse, thu thập dữ liệu batch hoặc streaming, biến đổi bằng Spark và dbt, điều phối tác vụ, kiểm tra chất lượng, theo dõi lineage và vận hành bằng DataOps. Quyết định hạ tầng ảnh hưởng trực tiếp tới **sự sẵn có của nguồn, địa phương hóa dữ liệu, khả năng mở rộng, tính nhất quán, RPO/RTO, vận hành và chi phí trên từng workload**. Một lựa chọn tốt phải phù hợp yêu cầu **cụ thể** của tổ chức; không mặc định “cloud rẻ và nhanh hơn” hay “on-prem an toàn hơn”.

> **Phạm vi:** Các ví dụ về chính sách dữ liệu, mức băng thông, chi phí và mục tiêu dịch vụ trong bài đều là **giả định học tập**. Quy định pháp lý thực tế, hợp đồng với đối tác, nghĩa vụ lưu giữ và khả năng của từng nhà cung cấp phải được nhóm phụ trách xác minh tại thời điểm thiết kế. Không suy từ việc dữ liệu đặt ở một quốc gia rằng toàn bộ nghĩa vụ bảo mật hoặc riêng tư đã được đáp ứng.

## 1. Trước tiên cần xác định “triển khai” là triển khai những gì

Một nền tảng dữ liệu có nhiều thành phần vận hành khác nhau. Đặt storage ở cloud không nhất thiết có nghĩa toàn bộ pipeline chạy trên cloud; một dịch vụ quản lý dùng control plane cloud có thể quản lý compute hoặc dữ liệu ở khu vực khác theo kiến trúc sản phẩm.

| Thành phần | Câu hỏi phải trả lời |
| --- | --- |
| **Nguồn giao dịch** | Database/API/file ở đâu, ai sở hữu, log giao dịch có thể giữ bao lâu? |
| **Ingestion/CDC** | Connector, broker, offset và vùng landing chạy ở đâu? |
| **Data lake/warehouse** | Bronze, Silver, Gold và snapshot vật lý được lưu ở đâu? |
| **Compute** | Spark, SQL warehouse và job dbt thực thi ở đâu, ai cấp tài nguyên? |
| **Orchestrator** | Scheduler, worker, queue, task log và secrets nằm ở môi trường nào? |
| **Catalog và IAM** | Metadata, policy, identity, khóa mã hóa và đường cấp quyền được quản trị ở đâu? |
| **Serving/consumer** | Dashboard, API, export, ML/feature store và người dùng truy cập từ đâu? |
| **Backup/DR** | Bản sao độc lập và điểm phục hồi đặt ở vùng lỗi nào, đã thử restore chưa? |
| **Observability/DataOps** | Metric, lineage, audit, CI/CD, artifact, cấu hình và cảnh báo có thể vận hành khi một miền lỗi mất kết nối không? |

Ví dụ, một phương án có **nguồn giao dịch và Bronze ở trung tâm dữ liệu tại chỗ**, **Spark batch trên đám mây**, **Gold trong cloud warehouse** và **BI nội bộ** là hybrid. Nhưng vị trí compute không phải là toàn bộ câu chuyện: các bản tạm Spark, shuffle, log, checkpoint, catalog, cache, khóa và backup có thể chứa dữ liệu nhạy cảm. Nếu một chính sách yêu cầu loại dữ liệu này không rời khu vực nhất định, đội kiến trúc phải tính đến **tất cả bản sao**, không chỉ bảng chính.

### 1.1. Data plane và control plane

- **Data plane:** nơi dữ liệu thực sự được đọc/ghi/xử lý; ví dụ object storage, cluster Spark, warehouse, CDC broker và kết quả truy vấn.
- **Control plane:** nơi điều khiển tài nguyên, job, cấu hình, metadata, phân quyền, audit và triển khai.

Một dịch vụ “managed” có thể giảm việc vận hành worker/cluster nhưng vẫn có control-plane metadata, log hoặc hỗ trợ kỹ thuật theo điều khoản và phạm vi riêng. Cần kiểm tra **luồng dữ liệu và metadata** qua ranh giới tin cậy, quyền truy cập của nhà cung cấp, mã hóa, data residency, retention và quy trình ứng cứu. Không đồng nhất “private network” với “dữ liệu không bao giờ ra khỏi hệ thống”.

## 2. Ba mô hình triển khai

### 2.1. Tại chỗ (on-premises)

**On-prem** nghĩa là tổ chức tự vận hành hoặc trực tiếp kiểm soát hạ tầng vật lý/ảo hóa trong trung tâm dữ liệu được chọn. Có thể dùng máy ảo, Kubernetes, Spark, Kafka, object storage tương thích giao thức phổ biến, SQL engine và catalog; không nhất thiết chỉ dùng máy chủ thủ công.

**Lợi thế có điều kiện:**

- Có thể giữ dữ liệu và compute gần hệ thống nguồn nội bộ, giảm phụ thuộc mạng diện rộng.
- Kiểm soát trực tiếp một số lớp hạ tầng, chính sách mạng, thiết bị và chu kỳ thay thế.
- Có thể tận dụng tài sản/capacity sẵn có hoặc tải nền ổn định khi đã đầu tư.
- Thuận lợi khi yêu cầu hợp đồng/kiểm toán cần thiết bị và đường đi dữ liệu do tổ chức quản lý.

**Khó khăn cần tính vào thiết kế:**

- Phải mua/sửa chữa, dự trù công suất cao điểm, điện/làm mát, bảo trì và dự phòng.
- Mở rộng nhanh một Spark cluster có thể bị giới hạn bởi phần cứng và quy trình mua sắm.
- Đội nội bộ chịu trách nhiệm lớn hơn cho patching, hardening, khả dụng, backup, IAM tích hợp và khôi phục.
- Nếu chỉ có **một** trung tâm dữ liệu, việc “đặt tại chỗ” không tự đảm bảo DR hoặc tính sẵn có cao.

### 2.2. Đám mây (cloud)

**Cloud** cung cấp hạ tầng và/hoặc dịch vụ quản lý theo vùng, loại tài nguyên và mô hình tính phí. Một kiến trúc data engineering có thể chạy Spark trên compute được cấp phát theo job, dùng object storage, managed streaming, SQL warehouse, orchestrator và catalog được cung cấp như dịch vụ.

**Lợi thế có điều kiện:**

- Cấp và thu hồi compute linh hoạt theo lịch batch, backfill hoặc burst; thuận lợi thử nghiệm.
- Có nhiều dịch vụ được quản lý giúp giảm một phần công việc vận hành hạ tầng.
- Có các cơ chế tự động hóa, giám sát, nhiều vùng lỗi và cấu hình bằng IaC.
- Dễ tổ chức môi trường dev/staging độc lập nếu chính sách và ngân sách cho phép.

**Khó khăn cần tính vào thiết kế:**

- Chi phí có thể biến động do chạy nhàn rỗi, retry, query scan, snapshot, egress, log, backup và capacity không được quản trị.
- Phải kiểm tra nơi lưu và xử lý dữ liệu, metadata, khóa, đường hỗ trợ kỹ thuật và các nghĩa vụ hợp đồng.
- Độ trễ hoặc độ sẵn có của mạng tới hệ thống nguồn/consumer có thể trở thành điểm nghẽn.
- Dùng dịch vụ quản lý có thể tạo phụ thuộc vào API, catalog, SQL dialect, identity hoặc định dạng riêng.

**Managed service không chuyển toàn bộ trách nhiệm bảo mật sang nhà cung cấp.** Nhà cung cấp và tổ chức có ranh giới trách nhiệm riêng: cấu hình IAM, phân loại dữ liệu, secret, code SQL/Spark, bảo vệ dữ liệu đầu ra và kiểm thử phục hồi vẫn cần owner rõ ràng.

### 2.3. Kết hợp (hybrid)

**Hybrid** dùng cả on-prem và cloud trong cùng chuỗi xử lý, với đường kết nối, chính sách và cơ chế vận hành xuyên các môi trường.

Một số mô hình thường gặp:

1. **Nguồn và vùng nhạy cảm ở on-prem, analytics đủ điều kiện lên cloud:** phù hợp khi chỉ một phần dữ liệu được phép vượt ranh giới.
2. **Lưu trữ tại chỗ, compute cloud theo đợt:** chỉ hợp lý nếu khối lượng chuyển dữ liệu, latency và bảo mật của dữ liệu tạm phù hợp.
3. **Raw ở cloud, nguồn tại chỗ:** CDC đẩy sự kiện liên tục qua kết nối an toàn; cần chú ý log retention, outage và replay.
4. **Hai môi trường hỗ trợ DR:** dữ liệu hoặc dịch vụ phục hồi tại một miền lỗi độc lập; phải chứng minh bằng diễn tập, không chỉ có replication.
5. **Nền tảng giai đoạn chuyển đổi:** v1 tiếp tục phục vụ trên một môi trường trong khi v2 được thử nghiệm ở môi trường khác.

Hybrid cho phép **đặt workload ở nơi phù hợp nhất**, nhưng thường làm tăng chi phí tích hợp và rủi ro ở ranh giới: hai hệ thống IAM, kết nối private, egress, đồng bộ catalog, nhiều phiên bản policy, độ trễ và việc chuyển giao incident.

### 2.4. So sánh sơ bộ

| Trục đánh giá | On-prem | Cloud | Hybrid |
| --- | --- | --- | --- |
| Cấp thêm compute nhanh | Phụ thuộc capacity/mua sắm | Thường linh hoạt hơn trong quota/vùng | Linh hoạt ở phần cloud nhưng phụ thuộc mạng |
| Vị trí và kiểm soát dữ liệu | Kiểm soát trực tiếp hơn một số lớp | Theo region, dịch vụ, contract và cấu hình | Phân tách được nhưng cần chứng minh luồng dữ liệu |
| Chi phí khi workload biến động | Có thể dùng kém hiệu quả capacity cố định | Tính theo mức dùng; dễ tăng bất ngờ | Vừa chi phí nền vừa chi phí kết nối/chia sẻ |
| Vận hành platform | Nhiều trách nhiệm phần cứng/hạ tầng | Giảm một số trách nhiệm qua managed services | Hai stack và cơ chế phối hợp |
| Network tới nguồn nội bộ | Thường thuận lợi nếu đồng vị trí | Phụ thuộc WAN/private connectivity | Rất nhạy với cách chia dữ liệu và compute |
| Mở rộng DR | Phải thiết kế trung tâm dự phòng | Có lựa chọn nhiều vùng lỗi theo cấu hình | Có thể tăng khả năng phục hồi, cũng tăng phức tạp |
| Lock-in | Có thể lock-in phần cứng/vendor nội bộ | Có thể lock-in dịch vụ/API/metadata | Có thể mắc cả hai dạng lock-in |

Đây là **đặc điểm cần kiểm chứng**, không phải thứ hạng tuyệt đối. Một cloud warehouse cấu hình sai có thể tốn kém và kém sẵn sàng; một cụm on-prem được tự động hóa tốt vẫn có thể mở rộng linh hoạt trong giới hạn đã đầu tư.

## 3. Xây yêu cầu thành hai tầng: điều kiện bắt buộc và tiêu chí tối ưu

### 3.1. Bắt đầu từ yêu cầu có thể kiểm tra

Trước khi chọn môi trường, ghi rõ:

- **Loại dữ liệu:** PII, dữ liệu giao dịch, dữ liệu đã khử định danh đủ tiêu chuẩn, log, metadata, backup.
- **Pháp lý/hợp đồng:** các vùng lưu trữ và xử lý được phép, người có quyền truy cập, mã hóa và giữ/xóa dữ liệu.
- **Tính kịp thời:** độ trễ từ source event đến Silver/Gold; phân biệt batch cutoff với streaming p95/p99.
- **Hiệu năng:** TB/ngày, peak events/s, số truy vấn đồng thời, kích thước shuffle, cửa sổ backfill.
- **Độ tin cậy:** RPO, RTO theo data product, availability SLO và phạm vi sự cố cần chịu được.
- **Vận hành:** năng lực đội trực, thời gian vá lỗi, tự động hóa triển khai, mức quan sát và runbook.
- **Chi phí:** giới hạn đầu tư, chi phí 3 năm, cam kết, egress, nhân lực, DR, chi phí di chuyển và rút lui.
- **Khả năng chuyển đổi:** định dạng bảng, catalog, giao diện người dùng, yêu cầu không gián đoạn và điểm rollback.

**Không tính điểm ưu/nhược trước khi loại các phương án không đáp ứng điều kiện không thể đánh đổi.**

### 3.2. Hard gate – không đạt là không hợp lệ

Ví dụ giả định một doanh nghiệp có chính sách nội bộ đã được phê duyệt: **bản ghi nhận diện cá nhân ở trạng thái raw phải được lưu và xử lý tại hạ tầng tại chỗ đã kiểm soát**, còn chỉ số tổng hợp không thể nhận diện được có thể dùng cloud sau khi có duyệt riêng.

Nếu một phương án gửi nguyên raw CDC có PII lên cloud thì **không đạt gate** trong phạm vi giả định này, dù có điểm mở rộng hoặc chi phí tốt. Có thể sửa kiến trúc: phân loại, tokenization hoặc tổng hợp đủ điều kiện tại chỗ rồi mới chuyển phần được phép; cần đánh giá lại vì tokenization không tự đồng nghĩa dữ liệu hoàn toàn vô danh.

| Gate | Bằng chứng cần có | Kết luận |
| --- | --- | --- |
| Vị trí xử lý/lưu dữ liệu theo chính sách | DFD, inventory raw/derived/log/backups, region và flow review | PASS / FAIL / UNKNOWN |
| IAM, khóa và quyền truy cập | Threat model, principal matrix, audit, mô hình vận hành | PASS / FAIL / UNKNOWN |
| Freshness bắt buộc | Benchmark theo peak và thử mạng lỗi | PASS / FAIL / UNKNOWN |
| RPO/RTO tối thiểu | Runbook, backup/replica policy và kết quả drill | PASS / FAIL / UNKNOWN |
| Có đường kết nối và khả năng vận hành | Capacity, network tests, on-call/incident owner | PASS / FAIL / UNKNOWN |

`UNKNOWN` **không** được tự đổi thành `PASS`. Phương án chỉ được đưa vào vòng chấm điểm chính thức khi đủ điều kiện theo quy trình chấp thuận. Có thể làm PoC để thu bằng chứng cho hạng mục đang UNKNOWN, nhưng không tuyên bố production-ready.

### 3.3. Tiêu chí đánh đổi sau hard gate

Sau khi loại phương án không hợp lệ, có thể dùng các trục chấm **1–5** (5 là tốt hơn), kèm trọng số theo ưu tiên nghiệp vụ. Mọi điểm đều phải có giả định và bằng chứng.

| Tiêu chí | Trọng số minh họa | On-prem | Cloud | Hybrid |
| --- | ---: | ---: | ---: | ---: |
| Kiểm soát vị trí và chính sách dữ liệu | 30% | 5 | 2 | 5 |
| Freshness/latency cho luồng chính | 20% | 4 | 3 | 4 |
| Khả năng phục hồi và DR | 15% | 3 | 5 | 4 |
| TCO trong phạm vi đã định | 15% | 4 | 4 | 3 |
| Khả năng co giãn cho batch/backfill | 10% | 2 | 5 | 4 |
| Mức độ sẵn sàng của đội vận hành | 10% | 4 | 3 | 3 |
| **Tổng trọng số** | **100%** | | | |

Tính điểm theo công thức:

\[
\mathrm{Score}(x)=\sum_i \frac{w_i}{100}\times s_{i,x},
\quad \sum_i w_i=100.
\]

Trong ví dụ:

- **On-prem:** \((30×5+20×4+15×3+15×4+10×2+10×4)/100=\mathbf{3,95}/5\).
- **Cloud:** \((30×2+20×3+15×5+15×4+10×5+10×3)/100=\mathbf{3,35}/5\).
- **Hybrid:** \((30×5+20×4+15×4+15×3+10×4+10×3)/100=\mathbf{4,05}/5\).

Ở bảng **chỉ để học phương pháp**, hybrid nhỉnh hơn on-prem **0,10 điểm**, chưa phải bằng chứng đủ để chọn. Nếu gate về raw PII khiến kiến trúc cloud toàn phần **FAIL**, không được dùng điểm 3,35 để hợp thức hóa nó. Nếu điểm hybrid cao vì kỳ vọng RPO/RTO nhưng chưa có drill, score phải gắn nhãn **chưa xác minh**. Nên chạy **sensitivity analysis**: thay trọng số, chi phí kết nối, nhu cầu tăng trưởng để xem kết luận có đảo chiều không.

## 4. Dữ liệu và compute phải được đặt theo đường đi thực tế

### 4.1. Một sơ đồ hybrid tham khảo

~~~mermaid
flowchart LR
    subgraph SITE["Khu vực tại chỗ được kiểm soát"]
      DB[("OLTP / raw PII")]
      CDC["CDC broker + log"]
      RAW[("Bronze raw")]
      SAFE["Kiểm tra quyền, masking/aggregation<br/>và điều kiện cho phép xuất"]
      DB --> CDC --> RAW --> SAFE
    end
    LINK["Private connectivity/VPN<br/>TLS, bandwidth, monitoring"]
    subgraph CLOUD["Khu vực cloud được phê duyệt"]
      LAND[("Landing: dữ liệu đủ điều kiện")]
      SP["Spark batch/stream"]
      SIL[("Silver / Gold")]
      SQL["dbt/SQL serving"]
      LAND --> SP --> SIL --> SQL
    end
    SAFE -->|"approved data only"| LINK --> LAND
    SQL --> BI["BI / consumer đã cấp quyền"]
    CTRL["Catalog / lineage / IAM / CI-CD"] -. "chính sách + version" .-> SAFE
    CTRL -. "chính sách + version" .-> SP
    CTRL -. "quyền" .-> SQL
~~~

Sơ đồ **chỉ là phương án tham khảo**, không khẳng định quá trình masking/aggregation tạo dữ liệu đủ điều kiện xuất ở mọi chính sách. Cần đánh giá trường gián tiếp nhận diện được, join keys, payload lỗi, dead-letter queue, Spark scratch files, query results, log và backup tại cả hai môi trường. Hệ thống nào có metadata nhạy cảm phải đưa metadata đó vào đánh giá ranh giới.

### 4.2. Quy tắc “đặt compute gần dữ liệu” có ngoại lệ

Đọc một bảng 100 TB qua đường WAN cho mỗi truy vấn Spark có thể kém hiệu quả hơn đẩy phép biến đổi **tới nơi lưu dữ liệu** hoặc xuất một tập kết quả nhỏ hơn đã được phép. Nhưng điều đó còn phụ thuộc:

- **Đặc tính workload:** scan toàn bảng, lookup nhỏ, incremental CDC hay join/shuffle lớn.
- **Dữ liệu di chuyển thực sự:** logical bytes, bytes đã nén, file format, partition pruning và caching.
- **Compute cao điểm:** nếu on-prem không đủ tài nguyên cho backfill theo hạn, chuyển một tập dữ liệu được phép và đã lọc lên cloud có thể hợp lý.
- **Phép toán bắt buộc gần nguồn:** tokenization, phân loại hoặc lọc trước khi đi qua ranh giới.
- **Chi phí đầu ra:** kết quả tính ở cloud nhưng dashboard nội bộ tải lượng lớn về có thể tạo egress lặp lại.

**Không lấy số GB dữ liệu lưu trữ làm số GB truyền** khi không có kiểm chứng. Truy vấn có thể đọc rất ít nhờ pruning, hoặc truyền nhiều hơn do retry, replication và intermediate results.

### 4.3. Ước lượng sơ bộ băng thông

Giả sử cần truyền **40 GB** dữ liệu theo quy ước thập phân (1 GB = 1.000 MB), trên đường truyền hữu dụng tối đa **200 Mb/s**. Bỏ qua protocol overhead, kiểm soát tốc độ, mã hóa và retry:

\[
T_{\min}=\frac{40\times1000\times8\ \mathrm{Mb}}{200\ \mathrm{Mb/s}}
=1600\ \mathrm{s}=26\ \mathrm{phút}\ 40\ \mathrm{giây}.
\]

Nếu pipeline có cửa sổ **15 phút** để giao đủ 40 GB, đường truyền 200 Mb/s **không thể đáp ứng trong trường hợp lý tưởng**, chưa nói tới kiểm thử thực tế. Băng thông tối thiểu theo lý thuyết phải là:

\[
B_{\min}=\frac{40\times1000\times8}{15\times60}
\approx355{,}6\ \mathrm{Mb/s}.
\]

Cần **headroom** cho overhead, lưu lượng khác, burst, retry và độ biến động throughput; không chỉ mua đúng 356 Mb/s rồi coi SLO được bảo đảm.

Nếu cùng 40 GB được truyền **đều trong 24 giờ**, băng thông trung bình theo lý thuyết khoảng \(40×1000×8/86400\approx3,70\) Mb/s. Đó là một bài toán rất khác: **bandwidth trung bình không suy ra p95 latency**, nhất là khi sự kiện đến theo đợt hoặc có sự cố kết nối.

### 4.4. CDC và streaming qua hai môi trường

Phải kiểm tra đồng thời:

1. **Mốc thời gian:** source event, publish, ingress, Silver commit và Gold available; định nghĩa SLO end-to-end.
2. **Độ tin cậy đường truyền:** packet loss, jitter, băng thông tối thiểu, VPN/private link failover và DNS/route.
3. **Log retention:** đủ thời gian để consumer ngừng, hồi phục và replay; kiểm soát backlog trước khi log hết hạn.
4. **Offset/checkpoint:** Kafka partition offset hoặc CDC LSN, trạng thái Spark stream và sink commit có thể đối chiếu.
5. **Idempotency:** event có thể đến lặp hoặc theo thứ tự khác do retry; không đếm booking hai lần.
6. **Schema evolution:** producer thay field/enum phải có contract và consumer readiness, không làm nghẽn DLQ.
7. **Quyền và khóa:** không copy secret thẳng qua môi trường; service identity, TLS, egress allowlist và key rotation có owner.
8. **Sự cố partial:** nếu network đứt nhưng on-prem vẫn phát event, quyết định backlog, cảnh báo và điều kiện mở lại đường đồng bộ.

**Exactly-once đầu-cuối** không tự xuất hiện chỉ vì dùng một engine streaming. Cần chứng minh qua source identity, offset range, transaction/idempotent sink và kiểm thử replay trên ranh giới mạng.

## 5. Storage, catalog và khả năng di chuyển

### 5.1. Tách dữ liệu vật lý và giao diện phục vụ

Một kiến trúc ít lock-in hơn có thể sử dụng object storage, định dạng file mở như Parquet và table format có cơ chế snapshot, nhưng vẫn phải xét:

- **Table metadata và catalog:** namespace, grants, table locations, snapshots, compatibility và lock/transaction semantics.
- **Engine semantics:** SQL dialect, MERGE/DELETE, timestamp/timezone, complex type và feature cụ thể của Spark/dbt/warehouse.
- **Metadata của serving:** view, semantic model, materialized outputs, BI caching, data contract và query clients.
- **Managed integrations:** identity, secrets, workflow, observability và connector API có thể không tương thích khi chuyển môi trường.

Việc cùng đọc Parquet **không bảo đảm** hai engine cùng giải thích transaction table, delete files hoặc security policies như nhau. Với Delta Lake, Iceberg hoặc Hudi, cần xác minh **phiên bản cụ thể, catalog và thao tác cần thiết**; không coi chỉ có tên table format là đủ để di chuyển không gián đoạn.

### 5.2. Giao diện ổn định cho downstream

Khi chuyển từ on-prem warehouse sang cloud hoặc ngược lại, downstream có thể đang phụ thuộc:

~~~text
gold.booking_daily
  booking_date DATE
  eligible_requests BIGINT
  confirmed_requests BIGINT
  source_snapshot_id STRING
~~~

Kế hoạch di chuyển nên giữ hợp đồng trên trong một lớp **view/API được quản trị** hoặc phát hành contract mới với thời gian tương thích. So sánh cùng input snapshot, schema, grain, giá trị và quyền đọc. Một lần copy dữ liệu thành công không có nghĩa dashboard, dbt models và export downstream sẽ tiếp tục đúng.

### 5.3. Danh sách chuyển đổi metadata

| Tài sản | Cần kiểm tra trước cutover |
| --- | --- |
| Dữ liệu/partition | Row count, checksum có nghĩa, định dạng, compression và metadata |
| Transaction log/snapshot | Khả năng đọc phiên bản nhất quán, retention và cleanup |
| Table/catalog | Tên bảng, path, column types, comments, owner, schema evolution |
| IAM và governance | Service principals, row/column policy, masking, audit, mục đích |
| dbt/Spark | Code commit, dependencies, image, profile, connection, time semantics |
| Orchestrator | Trigger, retry, task state, backfill, schedule timezone |
| CDC/stream | Offset/LSN, checkpoint, source schema, dedup, log retention |
| Lineage | Input/output versions, source mapping, run ID, data contracts |
| Consumer | SQL endpoints, BI cache, export, APIs, feature store và alert |
| Backup/DR | Bản sao có thể restore, keys, độc lập miền lỗi, thử phục hồi |

## 6. Tổng chi phí sở hữu (TCO): so đúng phạm vi và đúng kỳ

**TCO** (*Total Cost of Ownership*) không chỉ gồm tiền máy chủ hoặc giá niêm yết cloud. Cần đưa các khoản tương ứng vào cùng phạm vi, kỳ và phương pháp kế toán.

\[
\mathrm{TCO}_{N\ \mathrm{năm}}
=\mathrm{Chi\ phí\ vận\ hành\ theo\ kỳ}
+\mathrm{Chi\ phí\ chuyển\ đổi\ một\ lần}
+\mathrm{Chi\ phí\ ngừng/chấm\ dứt\ nếu\ có}.
\]

Với ví dụ đơn giản, không chiết khấu dòng tiền:

\[
\mathrm{TCO}_{3y}=3\times \mathrm{Cost}_{annual}
+\mathrm{Migration\ Cost}.
\]

Ở phân tích đầu tư thực tế, có thể cần tính NPV, tăng trưởng usage, thời điểm đầu tư, lạm phát, giá điện, tỷ giá, chi phí vốn và residual value; không được coi phép cộng đơn giản là mô hình tài chính cuối cùng.

### 6.1. Nhóm chi phí phải tính

| Nhóm | On-prem | Cloud | Hybrid |
| --- | --- | --- | --- |
| Compute | Mua/khấu hao, ảo hóa, bảo trì | VM/managed compute, credits, idle/burst | Cả hai miền |
| Storage | Thiết bị, nhân bản, thay thế | GB-tháng, requests, snapshot/restore | Hai loại storage + copies |
| Network | WAN, thiết bị, link và hỗ trợ | Egress, cross-region/cross-zone tùy bảng giá | Private link/VPN + egress hai chiều |
| Software/platform | License, support, upgrade | Managed service fees và license nếu có | Khả năng phải giữ hai stack |
| Nhân lực | SRE/DBA/storage/network/security | Cloud/data platform, FinOps, security | Vận hành, tích hợp và ứng cứu hai miền |
| Backup/DR | Site dự phòng, backup media, diễn tập | Cross-region, immutable copy, DR compute | Phương án phục hồi xuyên miền |
| Migration | Thiết lập, đào tạo, dual run | Di chuyển dữ liệu, rewrite, test | Đồng bộ/cutover/phức tạp hơn |
| Rủi ro | Thiếu capacity, hỏng phần cứng | Vượt quota/chi phí, mất region/API | Cross-boundary outage, sai mapping |

### 6.2. Ví dụ TCO 3 năm

Giả sử cùng một phạm vi dịch vụ, dữ liệu và SLO đã được quy chuẩn; chi phí **USD giả định**, đã tính khấu hao phần cứng on-prem và không tính trùng đầu tư ban đầu:

| Khoản hằng năm | On-prem | Cloud | Hybrid |
| --- | ---: | ---: | ---: |
| Compute hoặc khấu hao compute | 84.000 | 90.000 | 96.000 |
| Storage hoặc khấu hao storage | 36.000 | 45.000 | 28.000 |
| License/managed SQL/platform | 24.000 | 22.000 | 57.000 |
| Năng lượng/network/egress | 18.000 | 28.000 | 22.000 |
| Nhân sự vận hành | 48.000 | 30.000 | 43.000 |
| Backup/DR | 20.000 | 18.000 | 20.000 |
| **Tổng hằng năm** | **230.000** | **233.000** | **266.000** |
| Chi phí migration một lần | 50.000 | 100.000 | 120.000 |
| **TCO 3 năm, không chiết khấu** | **740.000** | **799.000** | **918.000** |

Kiểm tra: on-prem \(230.000×3+50.000=740.000\); cloud \(233.000×3+100.000=799.000\); hybrid \(266.000×3+120.000=918.000\).

**Không suy ra on-prem luôn tốt nhất từ bảng giả định này.** Nếu on-prem không đạt RTO hoặc không còn capacity cho đợt backfill quan trọng, chi phí vận hành rẻ hơn không làm phương án tự động hợp lệ. Ngược lại, hybrid có lợi ích compliance và khả năng co giãn nhưng phải chứng minh giá trị đó đủ lớn so với phần chênh lệch TCO.

### 6.3. Độ nhạy với egress và kết nối

Giả sử một đường tích hợp có phí cố định giả định **750 USD/tháng**, và mức giá truyền đi được giả định **0,08 USD/GB**. Quy ước \(1\ \mathrm{TB}=1000\ \mathrm{GB}\):

| Lượng outbound/tháng | Phí dữ liệu | Phí cố định | Tổng/tháng | Tổng/năm |
| --- | ---: | ---: | ---: | ---: |
| 8 TB | 640 USD | 750 USD | **1.390 USD** | **16.680 USD** |
| 25 TB | 2.000 USD | 750 USD | **2.750 USD** | **33.000 USD** |

Chênh lệch giữa hai mức là **16.320 USD/năm**. Đây là **kịch bản độ nhạy riêng**, không cộng thêm vào bảng TCO ba năm nếu chi phí egress đó **đã nằm trong** dòng network/egress của bảng trên.

Trong thực tế, phí có thể khác nhau theo chiều dữ liệu, vùng, tier, dịch vụ, kết nối chuyên dụng và cam kết; chỉ dùng billing thực, không nhân một đơn giá giả định cho mọi tình huống.

## 7. Bảo mật, quyền riêng tư và quản trị xuyên môi trường

### 7.1. Ranh giới tin cậy phải đi cùng luồng dữ liệu

Một lựa chọn triển khai cần mô hình hóa:

- **Dữ liệu phân loại ra sao:** raw PII, thuộc tính gián tiếp nhận diện, metrics đã tổng hợp, dữ liệu công khai, secrets.
- **Ai có quyền:** workload/service identity, người vận hành, analyst, bên cung cấp, support access.
- **Luồng nào được phép:** source → CDC → landing, cloud → BI, backup → DR, log/observability → nơi lưu.
- **Dữ liệu nào tồn tại ở vị trí ngoài dự kiến:** Spark temp/shuffle, container logs, query cache, notebook, export, ML feature store.
- **Điểm phải xác minh:** region cụ thể, quản lý khóa, data-at-rest/in-transit, retention, audit và incident response.

On-prem không mặc nhiên an toàn chỉ vì “không dùng cloud”; cloud cũng không tự đáp ứng yêu cầu pháp lý chỉ vì đặt region gần nguồn. Cả ba phương án đều cần bảo vệ quyền tối thiểu, mạng riêng khi thích hợp, mã hóa, phân đoạn tenant, giám sát và xử lý sự cố.

### 7.2. IAM và secret khi chạy hybrid

| Vấn đề | Biện pháp |
| --- | --- |
| Hai nguồn identity khác nhau | Federation hoặc mapping có kiểm soát; định nghĩa chủ thể và nhóm sở hữu |
| Workload cần đọc ở cả hai phía | Workload identity ngắn hạn, quyền đúng nguồn và phạm vi dữ liệu |
| Token/credential bị ghi vào code | Secret manager, rotation, kiểm soát log và pipeline CI/CD |
| Metadata có thể nhạy cảm | Phân loại catalog, SQL history, log, lineage, hạn chế quyền hỗ trợ |
| Cloud compute phát sinh vùng tạm | Kiểm tra disk, checkpoint, cache, backup và cleanup theo policy |
| DR sử dụng quyền đặc biệt | Tách quyền backup, restore, cutover, có quy trình cấp quyền và audit |

Tag tài nguyên không phải policy bảo mật. Gắn `environment=prod` hoặc `classification=restricted` chỉ là metadata; cơ chế IAM, encryption, data masking và network policy phải được kiểm chứng độc lập.

## 8. RPO/RTO, HA/DR và khả năng tiếp tục khi một miền lỗi mất

Chọn môi trường mà không xem **điểm khôi phục và thời gian khôi phục toàn chuỗi** sẽ dễ đánh giá sai độ tin cậy.

**RPO** là mức mất dữ liệu tối đa được chấp nhận theo thời gian; **RTO** là thời gian dịch vụ tối đa được phép gián đoạn theo phạm vi đã định. Không đồng nhất chúng với thời gian chạy lệnh restore hoặc sự tồn tại của một bản backup.

### 8.1. Những câu hỏi cần giải đáp

1. Nếu **cloud region** mất, Gold/BI có tiếp tục phục vụ từ một bản độc lập? Có thể đổi route/catalog/IAM an toàn không?
2. Nếu **trung tâm dữ liệu tại chỗ** mất, cloud có còn nhận được bản raw/derived đủ hợp lệ để tiếp tục hay phải chờ nguồn?
3. Nếu **WAN/private link** đứt 2 giờ, topic/log có đủ retention và consumer có cách replay không?
4. Nếu một **pipeline sai logic** ghi ra số sai, backup/snapshot có giữ bản tốt chưa bị lỗi đồng bộ?
5. Nếu **khóa giải mã** hoặc identity provider lỗi, khả năng restore có thực sự độc lập?
6. Nếu có **yêu cầu xóa/chỉnh sửa dữ liệu cá nhân** sau khi snapshot được tạo, restore có áp lại ledger trước khi mở dịch vụ?

### 8.2. Thiết kế diễn tập theo phạm vi dịch vụ

Một data product chỉ được coi là phục hồi khi:

- Có **đầu vào nhất quán** đến mốc dữ liệu được duyệt.
- Code Spark/dbt và workflow có thể triển khai lại từ artifact đã xác minh.
- Gold đúng schema, grain và metric; consumer truy vấn thành công.
- Quyền và ranh giới dữ liệu vẫn đúng, kể cả privacy suppression.
- Streaming/batch tiếp tục từ checkpoint hoặc nguồn có kiểm soát, không mất/lặp ngoài quy tắc.
- RPO và RTO thực tế được đo bằng timestamp và manifest.

Hybrid đôi khi hỗ trợ DR tốt hơn nhưng không có nghĩa **hai địa điểm = HA**. Nếu cả hai cùng phụ thuộc một IAM, một catalog hoặc một đường mạng duy nhất, chúng có **single point of failure chung**. Một kiến trúc cloud đa vùng cũng có thể dùng chung phần mềm/config sai và nhân bản lỗi logic. Cần diễn tập cả **sự cố hạ tầng** và **sự cố dữ liệu**.

## 9. Từ lựa chọn đến PoC và kế hoạch di chuyển

Một đề xuất có điểm đẹp nhưng chưa đo bằng dữ liệu thật chỉ là **giả thuyết kiến trúc**. PoC cần mô phỏng workload đủ đại diện, không chỉ chạy một Spark job nhỏ.

### 9.1. Lộ trình triển khai đề xuất

~~~mermaid
flowchart TD
    A["Inventory: data, workload, consumers"] --> B["Hard gates: security, policy, RPO/RTO"]
    B --> C["Phương án đủ điều kiện và cost model"]
    C --> D["PoC với data volume/peak đại diện"]
    D --> E{"Đạt gate + benchmark?"}
    E -- "Chưa" --> F["Sửa thiết kế hoặc dừng phương án"]
    F --> C
    E -- "Đạt" --> G["Chạy song song, dual validation"]
    G --> H["Dry-run cutover + rollback"]
    H --> I{"Owners sign-off?"}
    I -- "Chưa" --> G
    I -- "Có" --> J["Cutover có kiểm soát"]
    J --> K["Post-cutover SLO, quality, cost, security"]
~~~

### 9.2. Bước 1 — kiểm kê và baseline

Ghi cho từng asset/workload:

| Nhóm trường | Ví dụ |
| --- | --- |
| Asset identity | booking_events, booking_daily, catalog owner |
| Phân loại | raw PII/derived allowed/confidential metadata |
| Dung lượng | Dữ liệu vật lý, tốc độ tăng, peak events/s |
| SLA/SLO | Ingestion p95 ≤5 phút; Gold sẵn trước 08:00 |
| RPO/RTO | RPO ≤15 phút; RTO ≤2 giờ theo phạm vi dịch vụ |
| Phụ thuộc | CDC topic, Silver, Spark job, dbt model, BI |
| Operations | Người trực, alert, checkpoint, backup/restore |
| Billing | Compute-hour, GB storage, egress, license, support |
| Rủi ro di chuyển | API, schema, catalog, quyền, dữ liệu không thể chuyển |

Khi thu số liệu, phân biệt **trung bình và cao điểm**. Khối lượng 3 TB/ngày có thể đến dồn 70% trong hai giờ; thiết kế theo throughput trung bình sẽ không đáp ứng batch window.

### 9.3. Bước 2 — PoC có kiểm thử tính đúng và vận hành

**Workload thử nghiệm tối thiểu:**

- Batch: Spark xử lý partition đại diện, shuffle/join/skew, backfill và retry.
- Streaming: source event → CDC → Silver, đo lag p95/p99, duplicate, out-of-order và network outage.
- Warehouse/dbt: build Gold, chạy data tests, query của BI, kiểm tra quyền.
- Storage: snapshot/compaction, file nhỏ, retention, chi phí đọc/ghi/egress và catalog operation.
- DR: failover/restore, replay, time to service recovered và kiểm chứng privacy.

**Tiêu chí go/no-go** phải được phê duyệt trước khi chạy thử. Ví dụ không công bố “thành công” nếu chỉ đo runtime Spark mà chưa so số booking hoặc không có negative test quyền truy cập.

### 9.4. Bước 3 — chạy song song với đối chiếu

Trong giai đoạn dual run:

1. Pin **input snapshot/offset range** cho cả phiên bản cũ và mới.
2. Sử dụng cùng code/metric contract hoặc ghi rõ thay đổi có chủ ý.
3. Đối chiếu số lượng theo khóa/partition, tổng hợp metric, schema, data quality và bản ghi lỗi.
4. Ghi code SHA, config, input/output versions, run ID và người xác nhận.
5. Kiểm tra quyền và mask/PII ở cả hai môi trường, gồm log và bảng tạm.
6. Chỉ bật consumer sau khi dữ liệu **và** giao diện ổn định; cập nhật BI cache/semantic layer.

Không nên chạy hai pipeline đồng thời ghi vào **một** bảng production nếu chưa có cơ chế commit, idempotency và ownership rõ. Chạy bản mới vào **candidate dataset** riêng rồi promote qua view/API nếu nền tảng hỗ trợ.

### 9.5. Bước 4 — cutover và rollback

**Kế hoạch cutover** cần:

- Thời điểm thay đổi, change ticket, on-call, người duyệt, kênh thông báo.
- Baseline đã xác minh, schema, SLO và những tiêu chí dừng/phục hồi.
- Bản sao và artifact v1 còn khả dụng trong **rollback window**.
- Phương pháp đổi endpoint/view, quyền, DNS/cấu hình và cache.
- Cơ chế giữ dữ liệu không bị mất khi quay lại: CDC offset, backlog, replay và checkpoint.
- Kiểm thử sau cutover và trách nhiệm xử lý export/downstream đã nhận kết quả mới.

Quay lại mã cũ **không tự** khôi phục bảng/offset đã bị ghi đè. Nếu pipeline mới có nhiều giao dịch hợp lệ kể từ cutover, restore snapshot cũ mù quáng có thể làm mất dữ liệu mới. Phải xác định **rollback serving, rollback code, data repair hoặc forward fix** phù hợp với tình huống.

## 10. Hồ sơ quyết định kiến trúc (Architecture Decision Record)

Một kết luận “chọn hybrid” không đủ cho đội khác duy trì. Nên lập hồ sơ có giả định, chứng cứ, điều kiện duyệt và điểm kiểm tra lại.

~~~yaml
# Mẫu ADR phục vụ đào tạo, không phải định dạng bắt buộc của công cụ.
decision_id: ADR-DATA-PLATFORM-001
title: Evaluate on-prem cloud and hybrid deployment
service: booking_analytics
status: PROPOSED
constraints:
  raw_personal_data_location: approved_on_prem_zone
  allowed_cloud_outputs: approved_non_identifying_aggregates_only
  ingestion_rpo_minutes: 5
  service_rto_minutes: 120
candidate_options:
  - on_prem
  - cloud
  - hybrid
assessment:
  hard_gate_status:
    on_prem: PENDING_DR_PROOF
    cloud: FAIL_RAW_LOCATION
    hybrid: PENDING_NETWORK_AND_DR_PROOF
  scored_options_after_gates: []
evidence_required:
  - actual_data_flow_and_copy_inventory
  - network_peak_benchmark
  - representative_spark_and_dbt_tests
  - consumer_schema_metric_comparison
  - restore_failover_drill_result
  - three_year_tco_and_sensitivity
rollback:
  serving_target: current_platform
  replay_strategy: pin_offsets_and_reconcile
decision_owner: data_platform_architecture_owner
reviewers:
  - security_privacy
  - business_data_owner
  - operations
  - finance
review_after: production_poc_and_drill
~~~

**Không** ghi `ACCEPTED` khi các gate đang `PENDING`. Khi được phê duyệt, thay trạng thái theo quy trình, kèm ngày, phiên bản và bằng chứng thực tế; không lấy các placeholder hay số minh họa trong bài làm kết quả thử nghiệm production.

## 11. Bài thực hành: chọn mô hình cho dữ liệu đặt thuê

### 11.1. Dữ kiện

Một doanh nghiệp **giả định** đang vận hành database giao dịch tại chỗ và muốn đưa dữ liệu vào nền tảng phân tích bằng CDC → lakehouse → Spark/dbt → BI.

**Yêu cầu được giả định là đã phê duyệt:**

- Raw dữ liệu giao dịch có PII phải lưu và xử lý **tại chỗ**. Chỉ các **aggregate không thể nhận diện theo đánh giá và phê duyệt nội bộ** mới được chuyển lên cloud.
- Data product ingestion trọng yếu cần **RPO ≤5 phút** và **RTO ≤2 giờ**.
- Dashboard tổng hợp cần đúng schema/metric hiện tại; các thay đổi phải đi qua shadow run và kiểm thử consumer.
- Có dữ liệu nguồn 12 TB đang lưu tại chỗ, tốc độ CDC **120 GB/ngày**; phần tổng hợp đủ điều kiện đưa lên cloud là **40 GB/ngày**.
- Một job batch cần chuyển **40 GB** này trong cửa sổ **15 phút** mỗi ngày.
- Kết nối hiện tại đo được băng thông hữu dụng tối đa **200 Mb/s**, tính theo đơn vị thập phân, bỏ qua overhead trong phép tính tối thiểu.
- Không có nguồn dữ liệu khác hoặc khoản phí nằm ngoài dữ kiện chi phí bên dưới.

**Ba phương án và thông tin kiểm tra giả định:**

| Phương án | Mô tả | RPO đã đo | RTO đã đo | Chính sách raw |
| --- | --- | --- | --- | --- |
| **A – On-prem** | Toàn bộ lakehouse/compute tại chỗ | 30 phút | 4 giờ | Đạt |
| **B – Cloud toàn phần** | Raw CDC và processing chuyển lên cloud | 3 phút | 1 giờ | **Không đạt** |
| **C – Hybrid** | Raw/CDC tại chỗ; aggregate được duyệt đưa lên cloud; có DR plan | 5 phút | 1,5 giờ | Đạt |

Đối với C, các kết quả RPO/RTO được xem là **số đã kiểm tra trên diễn tập có phạm vi đúng**; chưa có bằng chứng rằng cửa sổ truyền 15 phút đạt, vì kết nối vẫn là 200 Mb/s.

**Dự toán TCO**, tất cả là **nghìn USD** cho cùng phạm vi dịch vụ, không chiết khấu, dùng một kỳ **24 tháng**:

| Phương án | Chi phí vận hành mỗi tháng | Migration một lần |
| --- | ---: | ---: |
| A | 8 | 36 |
| B | 7,5 | 60 |
| C | 9 | 75 |

**Yêu cầu người học:**

1. Tính lượng **CDC toàn phần** và **aggregate được phép đưa lên cloud** trong 30 ngày, theo TB thập phân.
2. Tính thời gian tối thiểu để truyền 40 GB qua đường 200 Mb/s. Kết luận cửa sổ 15 phút có đạt không; ước lượng băng thông tối thiểu lý thuyết cần thiết.
3. Tính TCO 24 tháng của A, B, C. Giải thích vì sao phương án có TCO thấp hơn chưa chắc là phương án hợp lệ.
4. Áp **hard gate** về vị trí raw PII, RPO/RTO và thời gian truyền. Phương án nào có thể đưa vào production ngay **theo đầy đủ dữ kiện**?
5. Đề xuất ít nhất **hai cách sửa C** để có thể đáp ứng cửa sổ 15 phút mà vẫn giữ đúng chính sách; chỉ ra cách phải kiểm chứng.
6. Thiết kế tối thiểu **sáu phép thử PoC** liên quan tới schema/metric, mạng, CDC, quyền, DR và chi phí.
7. Nêu **ba rủi ro** của hybrid và hành động khắc phục; mô tả một rollback khi cloud Gold tính sai nhưng Bronze tại chỗ còn nguyên.

### 11.2. Đáp án tự đối chiếu

**1. Dung lượng 30 ngày:**

- Full CDC: \(120\ \mathrm{GB/day}×30=3600\ \mathrm{GB}=\mathbf{3,6\ TB}\).
- Aggregate đủ điều kiện: \(40×30=1200\ \mathrm{GB}=\mathbf{1,2\ TB}\).

Không nhầm 12 TB lưu trữ ban đầu với tốc độ CDC/ngày; không lấy 3,6 TB raw làm dữ liệu được phép xuất cloud.

**2. Băng thông:**

- Tổng bit: \(40×1000×8=320000\ \mathrm{Mb}\).
- Thời gian tối thiểu tại 200 Mb/s: \(320000/200=1600\ \mathrm{s}=\mathbf{26\ phút\ 40\ giây}\).
- Cửa sổ **15 phút không đạt** ngay cả trong điều kiện lý tưởng.
- Băng thông tối thiểu: \(320000/(15×60)\approx\mathbf{355,6\ Mb/s}\); thực tế cần cao hơn cho overhead và biên an toàn.

Nếu data truyền theo streaming đều suốt 24 giờ thay vì dồn trong 15 phút, yêu cầu băng thông trung bình khác; phải thương lượng lại contract vận hành và tính latency end-to-end, không đổi giả định âm thầm.

**3. TCO 24 tháng:**

| Phương án | Phép tính, nghìn USD | TCO |
| --- | --- | ---: |
| A | 8 × 24 + 36 | **228 nghìn USD** |
| B | 7,5 × 24 + 60 | **240 nghìn USD** |
| C | 9 × 24 + 75 | **291 nghìn USD** |

A rẻ nhất trên bộ số giả định nhưng RPO và RTO **không đạt**; B vi phạm gate raw dữ liệu. Chi phí không được dùng để đánh đổi điều kiện đã được phê duyệt.

**4. Các gate:**

- **A:** PASS vị trí raw, nhưng **FAIL RPO 30 > 5 phút** và **FAIL RTO 4 > 2 giờ**.
- **B:** đạt RPO/RTO nhưng **FAIL vị trí raw PII**, nên không được chọn nguyên dạng.
- **C:** PASS raw và đạt RPO/RTO theo diễn tập, nhưng **FAIL cửa sổ 15 phút** với kết nối hiện tại.

Kết luận: **chưa phương án nào đủ điều kiện production theo nguyên trạng dữ kiện**. C là **ứng viên để sửa và PoC lại**, không phải quyết định triển khai ngay.

**5. Các cách sửa C có thể cân nhắc:**

- Tăng băng thông hữu dụng đủ lớn **và có headroom**, sau đó đo thực tế với tải peak/overhead, mất gói, retry, yêu cầu mã hóa và cùng môi trường runtime.
- Thực hiện **lọc/tổng hợp/nén thêm tại chỗ** để giảm bytes truyền mà vẫn giữ chính xác metric, lineage và đánh giá “không nhận diện được”; nếu đầu ra từ 40 GB giảm xuống **20 GB**, thời gian lý thuyết tại 200 Mb/s còn **13 phút 20 giây**. Vẫn phải kiểm tra overhead và biên để bảo đảm 15 phút.
- Có thể điều chỉnh kiến trúc để truyền **incremental streaming** suốt ngày và chỉ chốt batch tại thời điểm yêu cầu, **nếu** data contract/SLO thực sự cho phép; đo peak lag và khả năng hồi phục khi link đứt.

**6. PoC cần ít nhất:** (a) trace raw/derived/log/storage qua ranh giới và kiểm thử quyền; (b) network throughput p95/p99, packet loss và failure/reconnect; (c) CDC end-to-end latency, duplicate/out-of-order, backlog và offset replay; (d) Spark/dbt cùng input snapshot, schema/metric regression và row counts; (e) DR drill đo actual RPO/RTO cho data product; (f) tính phí compute, storage, egress, đường truyền và retry; (g) consumer BI query và quyền masking, (h) dữ liệu tạm/backup không lọt khỏi vùng được phép.

**7. Hybrid:** rủi ro đường mạng thành điểm nghẽn (dự phòng link, retention/replay); IAM/catalog lệch (federation, policy-as-code và kiểm thử negative permissions); chi phí hai stack/egress khó kiểm soát (tagging, actual billing và TCO sensitivity). Khi cloud Gold lỗi mà Bronze on-prem còn tốt, có thể **dừng publish candidate**, chuyển consumer về bản Gold tốt được kiểm chứng (nếu còn tươi và hợp đồng đạt), pin input/offset, sửa code và rebuild candidate riêng; đối chiếu metric/schema và chỉ cutover lại sau khi consumer sign-off. Quay về code cũ không tự sửa những bảng cloud đã ghi sai.

## 12. Checklist chốt phương án hạ tầng

- [ ] Đã xác định đầy đủ **nguồn, ingestion, Bronze/Silver/Gold, Spark/dbt, serving, catalog, IAM, log, backup** sẽ ở đâu?
- [ ] Có phân loại raw/PII/derived/metadata và **DFD qua mọi ranh giới**; trách nhiệm phê duyệt luồng đã rõ?
- [ ] Các **hard gate** được kiểm chứng, không biến UNKNOWN thành PASS hoặc dùng điểm TCO để bỏ qua vi phạm?
- [ ] SLO có định nghĩa **event time, publish, Silver, Gold, BI** và đã đo peak chứ không chỉ trung bình?
- [ ] Có tính nhu cầu **bandwidth, burst, latency, outage, egress, CDC retention, offset/checkpoint và retry**?
- [ ] Có đối chiếu **data contract, schema, metric, Spark/dbt semantics** giữa hai môi trường?
- [ ] Có phương án cho catalog/transaction logs, phiên bản table format, quyền và chuyển đổi metadata?
- [ ] Có **RPO/RTO** được đo qua diễn tập service recovery, không chỉ tồn tại bản sao hoặc cluster dự phòng?
- [ ] Có **TCO cùng phạm vi và kỳ**, gồm nhân lực, migration, hai stack, DR, network và độ nhạy với tăng trưởng?
- [ ] Có owner nguồn/platform/analytics/security/FinOps và runbook cho sự cố xuyên môi trường?
- [ ] Có PoC **đại diện tải thật**, kiểm thử bảo mật, chất lượng, chi phí và hành vi khi mạng lỗi?
- [ ] Có kế hoạch **dual run, cutover, rollback**, bản dữ liệu/artifact tốt và điều kiện go/no-go đã được duyệt?
- [ ] Có ADR nêu **giả định, bằng chứng, quyết định, ngoại lệ và mốc đánh giá lại** khi dữ liệu hoặc nhu cầu thay đổi?

**Kết luận:** Lựa chọn giữa **tại chỗ, đám mây và kết hợp** không phải cuộc thi công nghệ có đáp án chung. Nó là quyết định **đặt dữ liệu, compute và trách nhiệm ở đâu** để đáp ứng các ràng buộc được kiểm chứng với hiệu năng, độ tin cậy và chi phí chấp nhận được. Khi dùng hard gates, mô hình TCO, thử nghiệm workload thực, data contract và vòng đời DataOps, đội kỹ thuật có thể chọn một kiến trúc có căn cứ, biết khi nào cần sửa giả định và đủ khả năng vận hành, phục hồi hoặc chuyển đổi về sau.
