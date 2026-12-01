# Khoanh vùng thành phần thuộc trách nhiệm vận hành của nhóm

Trong Operational Readiness Review (ORR), một câu hỏi phải được trả lời rõ ràng là: **khi một thành phần trong dịch vụ production gặp sự cố, nhóm nào chịu trách nhiệm vận hành và nhóm nào hỗ trợ?** Câu trả lời không thể chỉ dựa vào việc nhóm nào viết mã nguồn. Một dịch vụ còn có tiến trình chạy nền, cơ sở dữ liệu, hàng đợi, cấu hình, hạ tầng triển khai, hệ thống quan sát và các dịch vụ phụ thuộc. Mỗi thành phần cần có người chịu trách nhiệm phù hợp với công việc thực tế mà thành phần đó đòi hỏi.

Khoanh vùng trách nhiệm vận hành giúp nhóm biết mình phải theo dõi điều gì, nhận cảnh báo nào, có quyền truy cập nào, cần chuẩn bị runbook nào và phải phối hợp với ai khi xảy ra sự cố. Kết quả của bài học này là một bản kiểm kê thành phần cùng ma trận trách nhiệm đủ rõ để đưa vào hồ sơ dịch vụ và dùng làm bằng chứng trong ORR.

## 1. Phân biệt ranh giới dịch vụ và ranh giới trách nhiệm

**Ranh giới dịch vụ** mô tả những gì tạo nên dịch vụ và đường đi của một yêu cầu: điểm truy cập, ứng dụng, tiến trình nền, dữ liệu, tích hợp và nền tảng chạy dịch vụ. Ranh giới này trả lời câu hỏi “dịch vụ gồm những thành phần nào?”.

**Ranh giới trách nhiệm vận hành** xác định nhóm chịu trách nhiệm cho từng hoạt động trong vòng đời production: triển khai, cấu hình, giám sát, xử lý cảnh báo, ứng phó sự cố, khôi phục, bảo mật và quản lý năng lực. Ranh giới này trả lời câu hỏi “ai phải hành động khi cần vận hành thành phần đó?”.

Hai ranh giới có liên quan nhưng không nhất thiết trùng nhau. Nhóm phát triển có thể sở hữu mã nguồn và hành vi của một API, trong khi nhóm nền tảng vận hành cụm Kubernetes nơi API chạy. Với cơ sở dữ liệu được quản lý, nhóm dữ liệu có thể chịu trách nhiệm về dịch vụ cơ sở dữ liệu và sao lưu, còn nhóm ứng dụng chịu trách nhiệm về schema, truy vấn và khả năng tương thích của ứng dụng. Cần ghi rõ phần việc của mỗi bên thay vì gán toàn bộ thành phần cho một nhóm theo tên gọi.

Một thành phần được xem là đã có chủ sở hữu vận hành khi có thể xác định được:

- Nhóm chịu trách nhiệm cuối cùng khi thành phần ảnh hưởng đến production.
- Người hoặc kênh trực vận hành nhận cảnh báo và tiếp nhận sự cố.
- Các hoạt động mà nhóm đó thực hiện, cùng những việc cần chuyển cho nhóm khác.
- Quyền truy cập, công cụ và tài liệu cần thiết để thực hiện trách nhiệm.
- Đầu mối phối hợp và quy trình chuyển cấp khi vượt quá phạm vi xử lý.

## 2. Nguyên tắc xác định quyền sở hữu

### Một trách nhiệm phải có một đầu mối chịu trách nhiệm cuối cùng

Nhiều nhóm có thể cùng tham gia xử lý, nhưng mỗi hoạt động cần một nhóm hoặc vai trò chịu trách nhiệm cuối cùng (Accountable). Cụm từ “các nhóm cùng chịu trách nhiệm” không đủ để định tuyến cảnh báo hoặc quyết định trong sự cố. Nếu có nhiều bên tham gia, phải ghi rõ ai điều phối, ai thực hiện và ai được tham vấn.

### Gán trách nhiệm theo công việc vận hành

Không suy ra quyền sở hữu chỉ từ tên repository, sơ đồ tổ chức hoặc người tạo ra thành phần. Hãy xem ai có khả năng và quyền hạn để triển khai, thay đổi cấu hình, xem telemetry, khôi phục dữ liệu, xử lý lỗi và gọi hỗ trợ. Nếu một nhóm bị giao trách nhiệm nhưng không có quyền truy cập hoặc năng lực cần thiết, ranh giới đó chưa khả thi.

### Tách trách nhiệm dịch vụ khỏi trách nhiệm nền tảng

Nhóm sở hữu dịch vụ thường chịu trách nhiệm về hành vi ứng dụng, mức độ hoàn thành giao dịch, lỗi nghiệp vụ, SLI/SLO của dịch vụ và cách ứng dụng phản ứng khi phụ thuộc bị lỗi. Nhóm nền tảng thường chịu trách nhiệm về khả năng vận hành của nền tảng dùng chung như cụm chạy, mạng, hệ thống triển khai hoặc dịch vụ telemetry. Phạm vi thực tế phụ thuộc mô hình tổ chức; điều cần thiết là ghi rõ hợp đồng giữa hai bên.

### Phụ thuộc bên ngoài vẫn cần chủ sở hữu nội bộ

Nhà cung cấp có thể chịu trách nhiệm vận hành hệ thống bên ngoài, nhưng nhóm sở hữu dịch vụ vẫn phải quản lý tích hợp: thông tin liên hệ hỗ trợ, timeout, retry, giới hạn sử dụng, theo dõi lỗi, phương án suy giảm chức năng và cách truyền thông khi nhà cung cấp gián đoạn. Không được để một phụ thuộc quan trọng xuất hiện trên sơ đồ mà không có nhóm nội bộ theo dõi tác động của nó.

### Quyền sở hữu phải được duy trì khi dịch vụ thay đổi

Thêm worker, chuyển cơ sở dữ liệu, đổi nhà cung cấp hoặc chuyển workload sang nền tảng mới đều có thể làm thay đổi trách nhiệm. Bản kiểm kê phải được cập nhật trong quy trình thay đổi kiến trúc và trước mỗi lần bàn giao vận hành quan trọng.

## 3. Kiểm kê toàn bộ thành phần tham gia vào production

Bắt đầu từ một luồng sử dụng thực tế và lần theo đường đi của yêu cầu đến khi hoàn tất. Đừng chỉ đọc danh sách repository: một repository có thể tạo ra nhiều workload, và một workload có thể phụ thuộc vào nhiều dịch vụ được quản lý độc lập.

| Nhóm thành phần | Ví dụ cần kiểm kê | Câu hỏi vận hành |
|---|---|---|
| Điểm truy cập | DNS, CDN, WAF, load balancer, ingress, API gateway | Ai quản lý định tuyến, chứng chỉ, giới hạn lưu lượng và xử lý lỗi tại điểm vào? |
| Thành phần ứng dụng | API, web app, service, thư viện chạy cùng ứng dụng | Ai phát hành phiên bản, xử lý lỗi ứng dụng và chịu trách nhiệm về SLO dịch vụ? |
| Tiến trình nền | Worker, consumer, scheduler, cron job | Ai theo dõi backlog, retry, dead-letter queue, lịch chạy và tác vụ bị treo? |
| Dữ liệu và trạng thái | Database, object storage, cache, search index | Ai quản lý schema, dung lượng, sao lưu, khôi phục, tính nhất quán và vòng đời dữ liệu? |
| Giao tiếp bất đồng bộ | Message broker, queue, event bus, topic | Ai vận hành broker; ai chịu trách nhiệm về producer, consumer, thứ tự và xử lý thông điệp lỗi? |
| Nền tảng chạy | Kubernetes, VM, container runtime, service mesh | Ai quản lý cluster, node, scheduler, policy, nâng cấp và năng lực nền tảng? |
| Cấu hình và bí mật | Environment, feature flag, secret, certificate | Ai phê duyệt thay đổi, cấp quyền, xoay vòng và xử lý cấu hình sai? |
| Phân phối phần mềm | Repository, CI/CD, artifact registry, deployment pipeline | Ai duy trì pipeline, quyền phát hành, rollback và tính toàn vẹn của artifact? |
| Quan sát và cảnh báo | Log, metric, trace, dashboard, alert rule | Ai bảo đảm tín hiệu tồn tại, ngưỡng có ý nghĩa và cảnh báo đến đúng người trực? |
| Bảo mật và liên tục | IAM, audit log, backup, restore, disaster recovery | Ai xử lý quyền truy cập, bản vá, kiểm tra khôi phục và kế hoạch phục hồi? |
| Phụ thuộc bên ngoài | Payment API, email/SMS provider, SaaS, dịch vụ đối tác | Ai theo dõi tình trạng, quản lý hợp đồng hỗ trợ và kích hoạt phương án dự phòng? |

Với mỗi thành phần, ghi ít nhất tên và chức năng, môi trường hoặc workload sử dụng, mức độ quan trọng, nhóm sở hữu, các nhóm hỗ trợ và liên kết đến bằng chứng. Nếu một thành phần có nhiều phần vận hành độc lập, hãy tách thành các mục riêng. Ví dụ, “message broker” và “consumer của dịch vụ” không nên bị gộp nếu chúng do hai nhóm khác nhau vận hành.

### Lần theo cả luồng đồng bộ và bất đồng bộ

Một API có thể trả về thành công sau khi ghi sự kiện vào queue, trong khi worker xử lý sự kiện vài phút sau đó. Nếu chỉ kiểm kê API, nhóm sẽ bỏ sót worker, queue, dead-letter queue và cơ chế phát lại thông điệp. Tương tự, một yêu cầu có thể đi qua CDN, WAF, ingress và API gateway trước khi đến ứng dụng. Các điểm trung gian này có thể thuộc nhóm vận hành khác và đều có thể gây gián đoạn.

Hãy kiểm tra cả đường đi bình thường lẫn đường đi khi lỗi: timeout, retry, failover, chuyển vùng, phát lại sự kiện, rollback và khôi phục dữ liệu. Thành phần chỉ xuất hiện trong kịch bản lỗi vẫn cần được ghi nhận nếu nó ảnh hưởng đến khả năng phục hồi.

## 4. Phân loại mô hình sở hữu

Có thể phân loại mỗi thành phần theo một trong bốn mô hình sau để tránh nhầm lẫn giữa “sở hữu dịch vụ” và “trực tiếp vận hành hạ tầng”.

| Mô hình | Ý nghĩa | Ví dụ |
|---|---|---|
| Nhóm dịch vụ trực tiếp vận hành | Nhóm sở hữu cả hành vi thành phần và các thao tác production được giao | Nhóm ứng dụng quản lý API, worker, cấu hình ứng dụng và cảnh báo lỗi nghiệp vụ |
| Nhóm dịch vụ sở hữu, nhóm nền tảng vận hành | Nhóm dịch vụ chịu trách nhiệm kết quả của workload; nhóm nền tảng vận hành lớp hạ tầng dùng chung | Nhóm ứng dụng sở hữu deployment và SLO API; nhóm nền tảng quản lý Kubernetes cluster |
| Nhóm chuyên trách vận hành thành phần dùng chung | Một nhóm nền tảng, dữ liệu hoặc bảo mật chịu trách nhiệm cho dịch vụ dùng chung; nhóm ứng dụng quản lý cách tích hợp và mức tiêu thụ | Nhóm dữ liệu vận hành database service; nhóm ứng dụng quản lý schema và truy vấn |
| Nhà cung cấp bên ngoài | Nhà cung cấp vận hành hệ thống; một nhóm nội bộ vẫn sở hữu rủi ro tích hợp và điều phối | Nhà cung cấp vận hành payment API; nhóm thanh toán nội bộ theo dõi lỗi, timeout và phương án suy giảm |

Nếu chưa xác định được mô hình, hãy ghi trạng thái “chưa có chủ sở hữu” và xử lý như một khoảng trống readiness. Không tự gán một nhóm chỉ vì nhóm đó đang gần thành phần nhất.

## 5. Lập ma trận trách nhiệm theo hoạt động

Danh sách thành phần cho biết dịch vụ gồm những gì; ma trận trách nhiệm cho biết ai làm gì. Nên dùng RACI hoặc một bảng trách nhiệm tương đương:

- **R — Responsible:** trực tiếp thực hiện công việc.
- **A — Accountable:** chịu trách nhiệm cuối cùng và bảo đảm công việc được hoàn tất. Mỗi hoạt động nên có đúng một A.
- **C — Consulted:** được tham vấn trước hoặc trong khi thực hiện.
- **I — Informed:** được thông báo về kết quả hoặc thay đổi.

Ví dụ dưới đây minh họa một dịch vụ đặt hàng chạy trên Kubernetes, dùng PostgreSQL và queue. Tên nhóm chỉ mang tính minh họa; khi áp dụng cần thay bằng nhóm và vai trò thực tế của tổ chức.

| Hoạt động | Nhóm dịch vụ đặt hàng | Nhóm nền tảng | Nhóm dữ liệu | Ghi chú về ranh giới |
|---|---:|---:|---:|---|
| Sửa lỗi nghiệp vụ trong API và worker | A/R | I | C | Nhóm dịch vụ sở hữu hành vi ứng dụng |
| Phát hành phiên bản ứng dụng | A/R | C | I | Nhóm nền tảng hỗ trợ cơ chế triển khai nếu cần |
| Vận hành Kubernetes cluster và node | I | A/R | I | Nhóm dịch vụ vẫn theo dõi sức khỏe workload |
| Quản lý schema và migration | A/R | I | C | Phối hợp với nhóm dữ liệu để tránh ảnh hưởng hệ thống dùng chung |
| Sao lưu và khôi phục PostgreSQL service | I | I | A/R | Nhóm dịch vụ phải biết RPO/RTO và kiểm chứng khả năng khôi phục của ứng dụng |
| Theo dõi backlog và xử lý thông điệp lỗi | A/R | C | I | Nhóm dịch vụ sở hữu logic consumer; chủ sở hữu broker hỗ trợ sự cố nền tảng |
| Theo dõi tình trạng broker dùng chung | I | A/R | I | Nếu có nhóm messaging riêng, thay vai trò nền tảng bằng nhóm đó |
| Cảnh báo SLO API và luồng đặt hàng | A/R | C | C | Cảnh báo phải đến đúng lịch trực của nhóm dịch vụ |
| Nâng cấp hệ thống telemetry dùng chung | I | A/R | I | Nhóm dịch vụ vẫn duy trì dashboard và alert rule của dịch vụ |
| Ứng phó sự cố toàn dịch vụ | A/R | R/C | R/C | Nhóm dịch vụ điều phối; nhóm chuyên trách xử lý phần thuộc phạm vi của họ |

Ma trận này không thay thế quy trình ứng phó sự cố. Nó giúp các nhóm thống nhất trước ai điều phối, ai thao tác trên thành phần và ai cần được thông báo. Nếu tổ chức có incident commander riêng, hãy ghi vai trò đó trong quy trình sự cố và liên kết từ ma trận.

## 6. Ví dụ: xác định ranh giới cho một dịch vụ đặt hàng

Giả sử luồng đặt hàng gồm API nhận yêu cầu, PostgreSQL lưu đơn, queue phát sự kiện và worker gửi thông tin sang nhà cung cấp thanh toán. Bản đồ trách nhiệm có thể được mô tả như sau:

| Thành phần | Chủ sở hữu vận hành | Phần việc của nhóm dịch vụ | Bên phối hợp |
|---|---|---|---|
| Order API và worker | Nhóm dịch vụ đặt hàng | Phát hành, theo dõi lỗi, xử lý retry, duy trì runbook và SLO | Nhóm nền tảng hỗ trợ runtime |
| Kubernetes cluster | Nhóm nền tảng | Theo dõi trạng thái pod, resource request/limit và ảnh hưởng của workload | Nhóm nền tảng xử lý node và cluster |
| PostgreSQL service | Nhóm dữ liệu | Quản lý schema, migration, truy vấn và kiểm tra tương thích | Nhóm dữ liệu xử lý backup, restore và vận hành database |
| Queue dùng chung | Nhóm nền tảng hoặc nhóm messaging | Quản lý consumer, idempotency, retry policy và dead-letter handling | Chủ sở hữu broker xử lý năng lực và tình trạng broker |
| Payment API | Nhà cung cấp bên ngoài; nhóm dịch vụ là đầu mối nội bộ | Theo dõi tỷ lệ lỗi, timeout, giới hạn gọi, fallback và liên hệ hỗ trợ | Nhà cung cấp xử lý sự cố phía họ |
| Dashboard và alert rule của luồng đặt hàng | Nhóm dịch vụ đặt hàng | Định nghĩa tín hiệu, ngưỡng, định tuyến cảnh báo và cập nhật runbook | Nhóm nền tảng vận hành hệ thống thu thập telemetry |

Giả sử backlog của queue tăng nhanh và đơn hàng bị xử lý chậm. Nhóm dịch vụ nhận cảnh báo từ SLI về độ trễ xử lý đơn, kiểm tra tốc độ consumer, lỗi ứng dụng và dead-letter queue. Nếu metric cho thấy broker không khả dụng, nhóm dịch vụ chuyển sự cố cho chủ sở hữu broker theo kênh đã thống nhất, đồng thời tiếp tục điều phối tác động lên khách hàng và kiểm tra khả năng phục hồi của worker. Như vậy, ranh giới được xác định theo từng lớp công việc; sự cố vẫn có một đầu mối điều phối rõ ràng.

## 7. Ghi nhận quyền sở hữu thành hồ sơ có thể kiểm chứng

Không để ma trận chỉ tồn tại trong ghi chú của một cá nhân. Hồ sơ dịch vụ nên có một bản kiểm kê có thể tra cứu, với các trường tối thiểu sau:

| Trường | Nội dung cần ghi |
|---|---|
| Component ID và tên | Tên ổn định để liên kết với sơ đồ, cảnh báo và ticket |
| Vai trò trong dịch vụ | Thành phần làm gì và luồng nào sử dụng nó |
| Môi trường và mức độ quan trọng | Production/staging, vùng triển khai, mức ảnh hưởng khi lỗi |
| Operational owner | Nhóm chịu trách nhiệm cuối cùng |
| Responsible contacts | Kênh trực, nhóm hỗ trợ và cách chuyển cấp |
| Phạm vi trách nhiệm | Triển khai, cấu hình, giám sát, ứng phó, khôi phục, bảo mật hoặc năng lực |
| Phụ thuộc và giao diện | Thành phần upstream/downstream, API hoặc hợp đồng vận hành liên quan |
| Bằng chứng | Repository, pipeline, dashboard, alert, runbook, lịch trực, tài liệu backup/restore |
| Ngày xác nhận và người xác nhận | Thời điểm các nhóm thống nhất quyền sở hữu |

Các bằng chứng cần truy cập được khi diễn ra sự cố. Một tên nhóm trong bảng chưa đủ nếu không có lịch trực, kênh liên hệ hoặc quy trình chuyển cấp đang hoạt động. Một runbook cũng chưa đủ nếu nhóm được giao không có quyền thực hiện các bước trong đó.

Trong ORR, có thể đối chiếu hồ sơ với các nguồn sau:

- Service catalog hoặc hồ sơ dịch vụ: tên dịch vụ, owner, mức độ quan trọng và kênh hỗ trợ.
- Sơ đồ kiến trúc và dependency map: các workload, luồng dữ liệu, tích hợp và thành phần dùng chung.
- Repository và pipeline: nhóm duy trì mã nguồn, quyền phát hành, quy trình rollback.
- Dashboard và alert rule: tín hiệu vận hành, người nhận cảnh báo và liên kết runbook.
- Runbook và lịch trực: thao tác xử lý, quyền truy cập, người trực và tuyến chuyển cấp.
- Hồ sơ dữ liệu: chính sách backup, kết quả thử restore, RPO/RTO và người chịu trách nhiệm.
- Hợp đồng hoặc tài liệu nhà cung cấp: SLA, kênh hỗ trợ, giới hạn dịch vụ và phương án khi nhà cung cấp gián đoạn.

## 8. Cách tổ chức buổi xác nhận quyền sở hữu

Một buổi rà soát ngắn với các nhóm liên quan có thể đi theo trình tự sau:

1. **Chọn một luồng nghiệp vụ quan trọng.** Bắt đầu từ hành động của người dùng và lần theo request, dữ liệu, sự kiện cùng các phụ thuộc đến khi luồng hoàn tất.
2. **Đối chiếu với môi trường production.** Kiểm tra workload, job, tài nguyên và dịch vụ thực sự được triển khai; cập nhật các thành phần bị bỏ sót trên sơ đồ.
3. **Tách thành phần theo đơn vị vận hành.** Tách những phần có owner, lịch trực, quy trình thay đổi hoặc cơ chế khôi phục khác nhau.
4. **Gán owner theo từng hoạt động.** Hỏi ai phát hành, ai nhận cảnh báo, ai xử lý, ai khôi phục và ai chuyển cấp. Ghi một đầu mối Accountable cho mỗi hoạt động.
5. **Kiểm chứng khả năng thực hiện.** Xác nhận nhóm có quyền truy cập, công cụ, runbook và người trực phù hợp. Kiểm tra một cảnh báo mẫu hoặc diễn tập bàn giao nếu cần.
6. **Giải quyết khoảng trống.** Ghi owner còn thiếu, trách nhiệm chồng lấn, phụ thuộc chưa có đầu mối và quyết định cần cấp quản lý.
7. **Xác nhận và cập nhật hồ sơ.** Đại diện các nhóm xác nhận phạm vi; cập nhật service catalog, sơ đồ, ma trận và các liên kết bằng chứng.

Trong buổi rà soát, hãy đặt câu hỏi theo tình huống thay vì chỉ hỏi “nhóm nào sở hữu thành phần này?”:

- Khi API trả về lỗi 5xx, ai nhận cảnh báo đầu tiên và ai có quyền rollback?
- Khi worker ngừng tiêu thụ queue, ai kiểm tra consumer và ai kiểm tra broker?
- Khi database hết dung lượng, ai mở rộng tài nguyên và ai xử lý dữ liệu hoặc truy vấn gây tăng trưởng?
- Khi secret hết hạn, ai nhận thông báo, ai xoay vòng và ai xác nhận ứng dụng đã dùng secret mới?
- Khi nhà cung cấp bên ngoài gián đoạn, ai kích hoạt fallback và ai cập nhật tình trạng cho các bên liên quan?
- Khi cần khôi phục dữ liệu, ai thực hiện restore, ai kiểm tra tính đúng đắn nghiệp vụ và ai quyết định cho phép dịch vụ hoạt động lại?

Những câu hỏi này giúp phát hiện khoảng trống giữa trách nhiệm trên giấy và khả năng xử lý thực tế.

## 9. Tiêu chí hoàn tất và các khoảng trống phải xử lý

Phần khoanh vùng trách nhiệm có thể được xem là sẵn sàng để đưa vào ORR khi:

- Tất cả thành phần ảnh hưởng đến production đã xuất hiện trong inventory và dependency map.
- Mỗi thành phần có owner vận hành hoặc có mô tả rõ ràng về chủ sở hữu bên ngoài cùng đầu mối nội bộ quản lý phụ thuộc.
- Các hoạt động quan trọng có một đầu mối Accountable; vai trò thực hiện, tham vấn và thông báo đã rõ.
- Nhóm nhận cảnh báo có lịch trực, kênh liên hệ, quyền truy cập và runbook phù hợp.
- Trách nhiệm giữa nhóm dịch vụ, nhóm nền tảng và nhóm chuyên trách không có khoảng trống hoặc chồng lấn chưa được giải quyết.
- Có bằng chứng để kiểm tra owner và phạm vi trách nhiệm; các nhóm liên quan đã xác nhận.

Các tình huống sau cần được ghi thành blocker hoặc rủi ro cần quyết định trước khi triển khai:

- Thành phần production quan trọng chưa có owner hoặc không biết liên hệ ai khi xảy ra sự cố.
- Cảnh báo đi đến một nhóm không trực hoặc không có quyền xử lý.
- Có trách nhiệm khôi phục dữ liệu nhưng chưa rõ ai thực hiện, ai xác nhận kết quả hoặc chưa có bằng chứng thử restore.
- Một phụ thuộc quan trọng không có đầu mối nội bộ, kênh hỗ trợ hoặc phương án khi lỗi.
- Nhiều nhóm cùng nhận trách nhiệm nhưng không có người điều phối và quyền quyết định rõ ràng.
- Nhóm chịu trách nhiệm không có quyền truy cập, công cụ hoặc năng lực để thực hiện runbook.

Nếu chấp nhận một khoảng trống có thời hạn, hồ sơ phải nêu rõ người chịu rủi ro, hành động giảm thiểu, hạn hoàn tất và điều kiện phải hoàn tất trước mốc nào. Không đánh dấu một thành phần là “đã có owner” chỉ vì đã tạo ticket giao việc.

## 10. Những sai lầm thường gặp

**Chỉ liệt kê repository.** Repository không phản ánh đầy đủ workload, job, queue, dữ liệu và hạ tầng đang chạy. Hãy kiểm kê từ luồng production và đối chiếu với tài nguyên triển khai.

**Đồng nhất người phát triển với người vận hành mọi lớp.** Nhóm ứng dụng có thể sở hữu hành vi dịch vụ nhưng không có quyền quản trị cluster hoặc database service. Phân rã trách nhiệm theo từng hoạt động và thỏa thuận điểm bàn giao.

**Ghi “Platform chịu trách nhiệm tất cả”.** Nhóm nền tảng có thể vận hành hạ tầng, nhưng thường không thể quyết định lỗi nghiệp vụ, tính đúng đắn dữ liệu hay cách ứng dụng suy giảm chức năng. Hãy giữ trách nhiệm dịch vụ ở nhóm hiểu hành vi của dịch vụ.

**Gọi một phụ thuộc bên ngoài là “không thuộc phạm vi”.** Nhà cung cấp vận hành hệ thống của họ, nhưng nhóm nội bộ vẫn phải quản lý tác động, cảnh báo, fallback và giao tiếp hỗ trợ.

**Có owner nhưng thiếu khả năng hành động.** Nếu nhóm không nhận alert, không có quyền truy cập hoặc runbook không dùng được, quyền sở hữu chỉ tồn tại trên tài liệu. Cần kiểm tra đường đi từ cảnh báo đến hành động thực tế.

**Không cập nhật sau thay đổi.** Thành phần mới hoặc thay đổi nhà cung cấp có thể làm mất hiệu lực ma trận cũ. Gắn việc cập nhật owner và dependency map vào quy trình thay đổi dịch vụ.

## 11. Mẫu kiểm kê dùng trong ORR

Có thể dùng bảng rút gọn dưới đây để bắt đầu; mỗi dòng là một thành phần hoặc một phần vận hành có owner riêng.

| Thành phần | Vai trò/luồng liên quan | Owner vận hành | Hoạt động owner chịu trách nhiệm | Nhóm hỗ trợ/chuyển cấp | Cảnh báo và runbook | Bằng chứng/xác nhận |
|---|---|---|---|---|---|---|
| Order API | Nhận và tạo đơn | Nhóm dịch vụ | Phát hành, lỗi ứng dụng, SLO, rollback | Nhóm nền tảng | Alert API 5xx; runbook API | Dashboard, pipeline, lịch trực |
| PostgreSQL | Lưu trạng thái đơn | Nhóm dữ liệu | Backup, restore, vận hành database | Nhóm dịch vụ | Alert dung lượng; runbook DB | Chính sách backup, kết quả restore |
| Queue consumer | Xử lý sự kiện đơn | Nhóm dịch vụ | Consumer lag, retry, dead-letter, phát lại | Nhóm messaging | Alert backlog; runbook worker | Dashboard queue, hướng dẫn replay |

Trước khi chốt hồ sơ, thay các ví dụ bằng thành phần và tên nhóm thực tế, bổ sung mọi workload còn thiếu, rồi yêu cầu các owner xác nhận. Bản kiểm kê này là đầu vào cho quyết định ORR: nhóm có biết mình đang vận hành những gì, có đủ năng lực xử lý và có thể gọi đúng người khi dịch vụ gặp sự cố hay không.
