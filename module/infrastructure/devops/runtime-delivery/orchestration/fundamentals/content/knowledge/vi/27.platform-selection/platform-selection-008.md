# Đánh giá tổng chi phí, độ phức tạp và rủi ro phụ thuộc nhà cung cấp

Khi chọn nền tảng điều phối container, một bảng giá hạ tầng chỉ cho biết một phần chi phí. Một nền tảng có thể rẻ ở hóa đơn máy chủ nhưng cần nhiều kỹ sư vận hành; nền tảng khác có thể giảm công sức quản trị nhưng tính phí theo request, lưu lượng hoặc dịch vụ độc quyền. Quyết định phù hợp cần xem đồng thời tổng chi phí sở hữu, độ phức tạp trong suốt vòng đời và khả năng chuyển đổi khi nhu cầu thay đổi.

Trong phạm vi DEVOPS_ORCHESTRATION_FUNDAMENTALS, các lựa chọn thường gặp gồm Kubernetes tự quản lý trên máy ảo hoặc máy chủ, Kubernetes được quản lý bởi nhà cung cấp, và nền tảng ứng dụng dạng PaaS hoặc serverless. Các lựa chọn này đều có thể chạy workload dạng container, nhưng phân chia trách nhiệm, mức kiểm soát và chi phí khác nhau.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Lập mô hình tổng chi phí sở hữu (Total Cost of Ownership – TCO) cho một nền tảng trong một khoảng thời gian xác định.
- Nhận diện độ phức tạp về kỹ thuật, vận hành và tổ chức phát sinh khi triển khai, mở rộng và xử lý sự cố.
- Phân tích các điểm phụ thuộc nhà cung cấp và ước lượng chi phí, thời gian, rủi ro khi rời nền tảng.
- So sánh các phương án theo cùng giả định và đưa ra quyết định có căn cứ.

## 1. Ba khía cạnh cần đánh giá cùng nhau

**Tổng chi phí** trả lời câu hỏi nền tảng tiêu tốn bao nhiêu nguồn lực trong toàn bộ thời gian sử dụng. **Độ phức tạp** cho biết đội ngũ cần bao nhiêu kiến thức, quy trình và công cụ để vận hành nền tảng an toàn. **Phụ thuộc nhà cung cấp** cho biết tổ chức sẽ khó khăn đến đâu nếu muốn thay đổi nhà cung cấp, chuyển sang nền tảng khác hoặc tự vận hành.

Ba khía cạnh liên quan chặt chẽ. Dịch vụ được quản lý có thể làm giảm số việc phải tự vận hành, nhưng tăng phí dịch vụ và mức phụ thuộc vào API riêng. Tự quản lý có thể tăng quyền kiểm soát và khả năng lựa chọn thành phần, nhưng tổ chức phải chịu trách nhiệm nâng cấp, bảo mật, tính sẵn sàng và trực vận hành. Không có phương án luôn rẻ nhất hoặc đơn giản nhất cho mọi workload.

Khi đánh giá, cần phân biệt hai loại điều kiện:

- **Điều kiện bắt buộc:** vị trí lưu trữ dữ liệu, quy định tuân thủ, yêu cầu bảo mật, độ sẵn sàng, độ trễ, khả năng kết nối mạng hoặc yêu cầu kỹ thuật mà nền tảng phải đáp ứng. Phương án không đạt điều kiện bắt buộc cần được loại khỏi danh sách.
- **Tiêu chí đánh đổi:** TCO, mức tự chủ, tốc độ triển khai, độ phức tạp, khả năng mở rộng và chi phí thoát nền tảng. Các tiêu chí này được so sánh giữa những phương án còn lại.

## 2. Đánh giá tổng chi phí sở hữu

TCO là tổng chi phí trực tiếp và gián tiếp để đưa nền tảng vào sử dụng, vận hành, thay đổi và kết thúc sử dụng trong một khoảng thời gian. Nên chọn cùng một thời hạn cho mọi phương án, thường là 3 đến 5 năm, và ghi rõ giả định về tải, số môi trường, mức sẵn sàng, tăng trưởng dữ liệu và nhân lực.

Một mô hình khái quát:

```text
TCO = Chi phí đầu tư ban đầu
    + Chi phí hạ tầng và dịch vụ định kỳ
    + Chi phí nhân lực vận hành
    + Chi phí bảo mật, quan sát và tích hợp
    + Chi phí thay đổi, đào tạo và di chuyển
    + Chi phí thoát nền tảng
    - Giá trị thu hồi có thể xác định
```

Không phải tổ chức nào cũng có thể quy đổi mọi yếu tố thành tiền chính xác. Khi chưa có số liệu, hãy ghi rõ ước lượng, khoảng dao động và người chịu trách nhiệm xác nhận. Không nên dùng một con số chính xác giả tạo để che đi giả định chưa chắc chắn.

### 2.1. Những khoản chi phí thường bị bỏ sót

| Nhóm chi phí | Nội dung cần tính |
|---|---|
| Compute | CPU, RAM, GPU, node dự phòng, tài nguyên nhàn rỗi và phần công suất dành cho nâng cấp |
| Lưu trữ | Volume, snapshot, backup, bản sao đa vùng, IOPS, dung lượng tăng theo thời gian và phí truy xuất |
| Mạng | Load balancer, IP công cộng, NAT, kết nối liên vùng, lưu lượng ra Internet và lưu lượng giữa các vùng |
| Nền tảng | Phí control plane, phí quản lý cluster, license, registry, service mesh hoặc tính năng bổ sung |
| Nhân lực | Thiết kế, triển khai, trực ca, nâng cấp, vá lỗi, xử lý sự cố, tối ưu chi phí và quản lý năng lực |
| Bảo mật và quan sát | IAM, secret management, quét image, audit log, metrics, tracing, lưu log và công cụ cảnh báo |
| Tích hợp | CI/CD, DNS, hệ thống định danh, ticket, backup, hệ thống dữ liệu và công cụ nội bộ |
| Chuyển đổi | Đào tạo, viết lại pipeline, chuyển dữ liệu, kiểm thử tương thích và chạy song song |
| Thoát nền tảng | Xuất dữ liệu, thay API, di chuyển workload, chấm dứt hợp đồng và duy trì hệ thống trong giai đoạn chuyển tiếp |

Nhân lực thường là khoản đáng kể nhưng dễ bị ẩn trong ngân sách hiện có. Nếu một nhóm phải dành hai ngày mỗi tuần để nâng cấp cluster và xử lý sự cố, thời gian đó vẫn là chi phí của nền tảng dù không xuất hiện trên hóa đơn cloud. Cần tính cả chi phí cơ hội khi kỹ sư dành thời gian cho vận hành thay vì phát triển sản phẩm.

### 2.2. Chuẩn hóa giả định trước khi so sánh

So sánh công bằng đòi hỏi các phương án cùng phục vụ một workload và cùng mức dịch vụ. Trước khi lập bảng, hãy thống nhất:

- Số lượng dịch vụ, số cluster và số môi trường như development, staging, production.
- Tải trung bình, tải đỉnh, tốc độ tăng trưởng và tỷ lệ sử dụng tài nguyên dự kiến.
- Mục tiêu SLO, RTO, RPO, số bản sao và yêu cầu triển khai đa vùng.
- Dung lượng dữ liệu, thời gian lưu giữ log, backup và lưu lượng ra ngoài nền tảng.
- Phạm vi hỗ trợ, giờ trực, yêu cầu tuân thủ và trách nhiệm giữa đội ứng dụng với đội nền tảng.
- Thời hạn tính TCO, tỷ lệ tăng giá giả định và cách quy đổi chi phí nhân lực.

Đơn giá thấp hơn chưa chắc tạo ra TCO thấp hơn. Ví dụ, node rẻ nhưng phải chạy dư công suất để đáp ứng khả năng chịu lỗi; lưu trữ rẻ nhưng phí truy xuất cao; dịch vụ có phí theo request thấp ở tải hiện tại nhưng tăng nhanh khi lưu lượng tăng. Hãy mô hình hóa ít nhất ba kịch bản: tải dự kiến, tải tăng trưởng và tải đỉnh hoặc suy giảm bất thường.

### 2.3. Ví dụ tính TCO trong ba năm

Giả sử một nhóm cần chạy các dịch vụ container với cùng tải, cùng yêu cầu backup và cùng mục tiêu sẵn sàng. Nhóm đang cân nhắc ba phương án: Kubernetes tự quản lý, Kubernetes được quản lý và PaaS. Bảng sau dùng số liệu giả định để minh họa cách lập mô hình; đơn vị là triệu đồng trong ba năm, không phải bảng giá của nhà cung cấp.

| Khoản mục trong 3 năm | Kubernetes tự quản lý | Kubernetes được quản lý | PaaS |
|---|---:|---:|---:|
| Compute, lưu trữ và mạng | 600 | 600 | 480 |
| License, phí quản lý hoặc phí nền tảng | 90 | 150 | 300 |
| Nhân lực vận hành nội bộ | 720 | 360 | 240 |
| Bảo mật, quan sát và tích hợp | 180 | 150 | 120 |
| Di chuyển ban đầu và đào tạo | 120 | 90 | 60 |
| Ước lượng chi phí thoát nền tảng | 60 | 120 | 240 |
| **TCO ước lượng** | **1.770** | **1.470** | **1.440** |

Trong ví dụ này, PaaS có TCO ước lượng thấp nhất, nhưng chỉ thấp hơn Kubernetes được quản lý 30 triệu đồng trong ba năm. Chênh lệch nhỏ này có thể nằm trong sai số của ước lượng. PaaS cũng có chi phí thoát nền tảng cao hơn do có thể sử dụng API, dịch vụ dữ liệu và cơ chế triển khai riêng. Kubernetes tự quản lý có chi phí nhân lực cao hơn vì nhóm phải chịu trách nhiệm cho nhiều thành phần của control plane và vòng đời cluster.

Không nên kết luận PaaS luôn tốt nhất từ bảng này. Nếu nhóm có kỹ năng vận hành Kubernetes, cần tùy chỉnh sâu hoặc muốn giữ quyền kiểm soát workload, Kubernetes được quản lý có thể là lựa chọn cân bằng. Nếu ứng dụng đơn giản, cần đưa sản phẩm ra nhanh và không cần kiểm soát sâu hạ tầng, PaaS có thể tạo ra giá trị lớn hơn phần chênh lệch TCO. Nếu yêu cầu tuân thủ hoặc kiến trúc bắt buộc tự quản lý, phương án Kubernetes tự quản lý có thể là phương án khả thi dù chi phí cao hơn.

### 2.4. Đo chi phí theo giá trị workload

TCO toàn nền tảng giúp lập ngân sách, nhưng chưa đủ để biết workload nào đang tiêu thụ nhiều tài nguyên. Có thể bổ sung các chỉ số đơn vị:

- Chi phí trên mỗi request hoặc mỗi nghìn request thành công.
- Chi phí trên mỗi giao dịch nghiệp vụ hoàn tất.
- Chi phí trên mỗi giờ môi trường hoặc mỗi nhóm người dùng.
- Chi phí trên mỗi GB dữ liệu được lưu và backup trong một tháng.
- Chi phí trên mỗi workload đạt SLO.

Chỉ số đơn vị cần đi cùng chất lượng dịch vụ. Giảm chi phí bằng cách hạ replica, bỏ backup hoặc giảm thời gian lưu log có thể làm giảm độ tin cậy. Mục tiêu là giảm chi phí cho cùng một mức dịch vụ, hoặc hiểu rõ phần chi phí tăng thêm để đạt mức dịch vụ cao hơn.

## 3. Đánh giá độ phức tạp

Độ phức tạp không chỉ là số lượng thành phần trong sơ đồ kiến trúc. Nó thể hiện lượng kiến thức, thao tác, phối hợp và quyết định mà đội ngũ phải duy trì để hệ thống hoạt động ổn định.

### 3.1. Bốn nguồn độ phức tạp

**Độ phức tạp kỹ thuật** gồm số lớp trừu tượng, số API, loại workload, mạng, lưu trữ, cơ chế định danh và các tích hợp. Một cluster có nhiều CRD, admission controller, service mesh và operator có thể giải quyết bài toán chuyên biệt, nhưng cũng làm tăng số thành phần cần hiểu và nâng cấp.

**Độ phức tạp vận hành** gồm cài đặt, nâng cấp, vá bảo mật, backup, phục hồi, quản lý capacity, xử lý sự cố, quan sát và trực ca. Hãy hỏi ai chịu trách nhiệm khi node mất kết nối, control plane lỗi, chứng chỉ hết hạn hoặc phiên bản mới gây thay đổi hành vi.

**Độ phức tạp tổ chức** xuất hiện khi nhiều nhóm cùng sở hữu nền tảng. Vai trò không rõ ràng có thể khiến nhóm ứng dụng chờ nhóm hạ tầng xử lý, trong khi nhóm hạ tầng không có đủ thông tin về tác động của workload. Cần xác định quyền tự phục vụ, quy trình thay đổi, ranh giới hỗ trợ và trách nhiệm theo ca trực.

**Độ phức tạp phát triển và chuyển giao** gồm thời gian để lập trình viên tạo môi trường, triển khai bản mới, đọc log, khôi phục phiên bản và tái tạo sự cố. Một nền tảng mạnh nhưng cần nhiều bước thủ công có thể làm chậm mọi nhóm sử dụng nó.

### 3.2. Câu hỏi kiểm tra độ phức tạp

| Chủ đề | Câu hỏi đánh giá |
|---|---|
| Kỹ năng | Nhóm đã có kinh nghiệm với nền tảng và công cụ này chưa? Cần đào tạo bao lâu? |
| Vận hành | Có thể tự động hóa cài đặt, nâng cấp, backup và khôi phục đến mức nào? |
| Sự cố | Có đủ metrics, logs, traces và quyền truy cập để tìm nguyên nhân không? |
| Tích hợp | Có bao nhiêu hệ thống bên ngoài phải kết nối và ai duy trì từng kết nối? |
| Phát triển | Một lập trình viên mới mất bao lâu để triển khai dịch vụ an toàn? |
| Mở rộng | Tăng số cluster, vùng hoặc nhóm sử dụng có làm quy trình phức tạp theo cấp số nhân không? |
| Quản trị | Ai phê duyệt thay đổi, quản lý quyền và chịu trách nhiệm khi có sự cố? |

Có thể chấm mỗi tiêu chí theo thang 1–5, trong đó 1 là ít phức tạp và 5 là rất phức tạp. Điểm số chỉ có ý nghĩa khi kèm mô tả bằng chứng, ví dụ số thao tác thủ công, thời gian nâng cấp, số hệ thống tích hợp hoặc số giờ trực. Tránh đánh giá dựa trên cảm giác rằng một nền tảng “dễ dùng”. Khi đưa điểm này vào ma trận có chiều điểm cao là tốt, hãy đảo thang bằng công thức `điểm thuận lợi = 6 - điểm phức tạp`.

## 4. Phân tích rủi ro phụ thuộc nhà cung cấp

Phụ thuộc nhà cung cấp (vendor lock-in) xảy ra khi chi phí, thời gian hoặc rủi ro để chuyển khỏi một nền tảng tăng cao do ứng dụng, dữ liệu, quy trình hoặc kỹ năng đã gắn chặt với các đặc điểm riêng của nền tảng đó.

Phụ thuộc không tự động là điều xấu. Một dịch vụ quản lý cơ sở dữ liệu có thể giúp nhóm giảm đáng kể công sức backup, nâng cấp và đảm bảo sẵn sàng. Vấn đề là tổ chức có hiểu rõ phần giá trị nhận được, chi phí chuyển đổi và phương án ứng phó nếu điều kiện thương mại hoặc kỹ thuật thay đổi hay không.

### 4.1. Các dạng phụ thuộc phổ biến

1. **API và control plane:** workload dựa vào CRD, operator, scheduler, autoscaler hoặc extension chỉ có trên một nền tảng.
2. **Dịch vụ dữ liệu:** ứng dụng phụ thuộc vào API riêng của database, message queue, object storage, cache hoặc dịch vụ phân tích dữ liệu.
3. **Định danh và bảo mật:** quyền truy cập gắn với IAM riêng, secret manager, chính sách mạng hoặc cơ chế mã hóa đặc thù.
4. **Triển khai và tự động hóa:** pipeline, template, policy, hệ thống IaC hoặc quy trình release gọi trực tiếp API riêng của nhà cung cấp.
5. **Quan sát và vận hành:** dashboard, alert, log format, tracing hoặc công cụ quản trị khó xuất và tái sử dụng ở nơi khác.
6. **Dữ liệu và vị trí:** dữ liệu lớn, backup, bản sao và lưu lượng ra ngoài làm tăng thời gian hoặc chi phí di chuyển.
7. **Thương mại và hệ sinh thái:** hợp đồng dài hạn, mức chi tiêu cam kết, license, quota, vùng triển khai và khả năng hỗ trợ.

### 4.2. Đánh giá khả năng rời nền tảng

Với mỗi điểm phụ thuộc, hãy ghi nhận:

- Thành phần nào đang phụ thuộc và workload nào bị ảnh hưởng.
- API, định dạng dữ liệu hoặc giao thức có tiêu chuẩn thay thế hay không.
- Có thể xuất dữ liệu đầy đủ và kiểm tra tính toàn vẹn không.
- Cần viết lại bao nhiêu cấu hình, pipeline và tích hợp.
- Thời gian chạy song song, thời gian gián đoạn cho phép và thứ tự chuyển đổi.
- Chi phí egress, license còn lại, hỗ trợ chuyển đổi và nhân lực cần thiết.
- Ai sở hữu kế hoạch thoát và bằng chứng nào cho thấy kế hoạch khả thi.

Có thể lập sổ đăng ký phụ thuộc với các trường: thành phần, nhà cung cấp, loại phụ thuộc, mức độ quan trọng, phương án thay thế, ước lượng chi phí thoát và người phụ trách. Phân loại mức độ ảnh hưởng theo workload: thấp nếu có thể thay bằng cấu hình chuẩn; trung bình nếu cần thay adapter hoặc pipeline; cao nếu phải thay đổi logic ứng dụng hoặc di chuyển lượng dữ liệu lớn.

### 4.3. Khả năng di chuyển không chỉ đến từ container

Đóng gói ứng dụng thành OCI image giúp chuyển image giữa các môi trường tương thích, nhưng không bảo đảm toàn bộ ứng dụng có thể chuyển đổi dễ dàng. Ứng dụng vẫn có thể phụ thuộc vào load balancer, storage class, DNS, IAM, database, queue, secret manager hoặc API riêng của nhà cung cấp.

Các cách giảm phụ thuộc thường gồm:

- Dùng Kubernetes API và định dạng image tiêu chuẩn khi chúng đáp ứng nhu cầu.
- Đặt lớp adapter quanh dịch vụ riêng để phần nghiệp vụ không gọi trực tiếp API nhà cung cấp ở mọi nơi.
- Quản lý hạ tầng bằng mã và lưu cấu hình trong hệ thống quản lý phiên bản.
- Ưu tiên giao thức và định dạng dữ liệu có thể xuất, nhập và kiểm thử độc lập.
- Chuẩn hóa telemetry bằng các giao diện phổ biến như OpenTelemetry khi phù hợp.
- Duy trì backup có thể khôi phục ở môi trường khác, đồng thời kiểm thử quá trình khôi phục.
- Ghi lại quy trình chuyển đổi và ước lượng chi phí thoát trong hợp đồng hoặc hồ sơ kiến trúc.

Không nên theo đuổi tính di động tuyệt đối bằng mọi giá. Việc tránh mọi dịch vụ đặc thù có thể khiến hệ thống phải tự xây dựng và vận hành nhiều thành phần. Cần chọn rõ nơi chấp nhận phụ thuộc vì giá trị dịch vụ lớn hơn chi phí thoát dự kiến, và nơi cần giữ khả năng thay thế cao vì rủi ro kinh doanh lớn.

## 5. Quy trình so sánh và ra quyết định

Có thể dùng quy trình sau cho một quyết định lựa chọn nền tảng:

1. **Xác định workload và ràng buộc.** Mô tả ứng dụng, dữ liệu, tải, SLO, yêu cầu tuân thủ, kỹ năng hiện có và thời hạn sử dụng.
2. **Chọn các phương án khả thi.** Ví dụ Kubernetes tự quản lý, Kubernetes được quản lý và PaaS. Loại phương án không đáp ứng điều kiện bắt buộc.
3. **Chuẩn hóa giả định.** Dùng cùng thời hạn, tải, số môi trường, yêu cầu sẵn sàng, chính sách backup và phạm vi hỗ trợ.
4. **Lập mô hình TCO.** Tách chi phí ban đầu, định kỳ, nhân lực, tích hợp, thay đổi và thoát nền tảng. Tạo kịch bản tải thấp, cơ sở và cao.
5. **Đánh giá độ phức tạp.** Chấm theo kỹ năng, vận hành, sự cố, tích hợp, phát triển và quản trị; ghi rõ bằng chứng cho từng điểm.
6. **Lập bản đồ phụ thuộc.** Xác định API và dịch vụ riêng, chi phí xuất dữ liệu, phần cần viết lại và thời gian chuyển đổi.
7. **Thử nghiệm workload đại diện.** Kiểm tra đường đi từ commit đến production, mở rộng, quan sát, backup, phục hồi và triển khai lại ở môi trường khác nếu cần.
8. **Ghi quyết định và điều kiện xem xét lại.** Nêu lý do chọn, giả định quan trọng, rủi ro được chấp nhận, chủ sở hữu và tín hiệu khiến tổ chức cần đánh giá lại.

### 5.1. Ma trận đánh giá có trọng số

Với các phương án đã qua điều kiện bắt buộc, nhóm có thể dùng ma trận điểm để làm rõ ưu tiên. Ví dụ trọng số dưới đây chỉ là điểm khởi đầu; tổ chức cần điều chỉnh theo mục tiêu của mình.

| Tiêu chí | Trọng số minh họa | Câu hỏi chính |
|---|---:|---|
| TCO trong thời hạn đánh giá | 30% | Tổng chi phí và độ nhạy với tải, nhân lực, lưu lượng ra ngoài là bao nhiêu? |
| Độ phức tạp vận hành | 25% | Nhóm có thể triển khai, nâng cấp, quan sát và khôi phục ổn định không? |
| Phụ thuộc và chi phí thoát | 20% | Có thể chuyển workload và dữ liệu trong thời gian chấp nhận được không? |
| Bảo mật và độ tin cậy | 15% | Nền tảng đáp ứng yêu cầu kiểm soát, backup, phục hồi và SLO không? |
| Mức phù hợp và khả năng phát triển | 10% | Nền tảng có hỗ trợ kiến trúc, kỹ năng và kế hoạch tăng trưởng không? |

Chấm điểm 1–5 và quy ước rõ chiều điểm. Với TCO, điểm 5 có thể biểu thị chi phí thấp và ít biến động; với độ phức tạp, điểm 5 biểu thị dễ vận hành; với phụ thuộc, điểm 5 biểu thị dễ thay thế và chi phí thoát thấp. Điểm tổng có thể tính bằng tổng của điểm tiêu chí nhân trọng số.

```text
Điểm tổng = Σ (điểm tiêu chí × trọng số tiêu chí)

Ví dụ: TCO 4 điểm × 30%
      + Vận hành 3 điểm × 25%
      + Thoát nền tảng 2 điểm × 20%
      + Bảo mật và độ tin cậy 4 điểm × 15%
      + Mức phù hợp 4 điểm × 10%
      = 3,35 / 5
```

Điểm tổng không được phép che khuất một rủi ro nghiêm trọng. Một phương án có điểm trung bình cao nhưng không đáp ứng vị trí lưu trữ dữ liệu hoặc RPO bắt buộc vẫn không phù hợp. Cần trình bày cả điểm số, giả định, độ tin cậy của dữ liệu và các rủi ro không thể quy đổi thành điểm.

### 5.2. Kiểm thử bằng proof of concept

Proof of concept (PoC) nên kiểm tra một workload đại diện, không chỉ một ứng dụng mẫu quá đơn giản. Một PoC hữu ích có thể thực hiện các việc sau:

- Triển khai ứng dụng qua pipeline và tái tạo môi trường từ mã nguồn.
- Tăng tải, scale replica hoặc node, sau đó đo thời gian phản hồi và chi phí.
- Mô phỏng mất node, lỗi kết nối hoặc lỗi một thành phần phụ thuộc.
- Thu thập metrics, logs và traces; kiểm tra khả năng tìm nguyên nhân sự cố.
- Backup và khôi phục dữ liệu, xác nhận RPO và RTO thực tế.
- Xuất cấu hình và dữ liệu cần thiết, thử triển khai workload ở môi trường đích dự kiến.

Ghi lại thời gian thực hiện, số bước thủ công, lỗi gặp phải, lượng hỗ trợ cần thiết và các khoản phí phát sinh. Kết quả PoC là bằng chứng để hiệu chỉnh mô hình TCO và điểm độ phức tạp.

## 6. Tình huống minh họa

Một nhóm sản phẩm có tám dịch vụ container, một nhóm nền tảng nhỏ và nhu cầu mở rộng theo mùa. Nhóm cần triển khai nhanh, nhưng cũng phải duy trì backup, quan sát tập trung và khả năng khôi phục dịch vụ. Ba phương án đều đáp ứng yêu cầu kỹ thuật tối thiểu.

Kết quả mô hình ba năm cho thấy PaaS có TCO thấp nhất, nhưng chỉ thấp hơn Kubernetes được quản lý một khoản nhỏ. Nhóm phát hiện một số dịch vụ PaaS dùng API dữ liệu riêng; việc rời nền tảng sẽ cần chuyển dữ liệu và viết lại tích hợp. Kubernetes tự quản lý giữ quyền kiểm soát cao hơn, nhưng đội ngũ chưa có đủ thời gian trực và nâng cấp control plane.

Nhóm có thể chọn Kubernetes được quản lý nếu cần Kubernetes API, muốn giữ quyền kiểm soát cách đóng gói và triển khai workload, đồng thời muốn giảm công việc quản trị control plane. Nhóm có thể chọn PaaS nếu ưu tiên tốc độ ra mắt, ứng dụng phù hợp với mô hình của nền tảng và chấp nhận được chi phí thoát đã ước lượng. Kubernetes tự quản lý chỉ nên được chọn khi quyền kiểm soát bổ sung giải quyết một yêu cầu cụ thể đủ quan trọng để bù chi phí vận hành.

Quyết định cần kèm điều kiện xem xét lại, chẳng hạn khi chi phí PaaS tăng vượt ngưỡng đã thống nhất, dịch vụ dữ liệu riêng trở thành điểm nghẽn, workload cần chạy ở môi trường khác hoặc nhóm đã xây dựng đủ năng lực vận hành Kubernetes.

## 7. Những sai lầm thường gặp

- **Chỉ so sánh giá compute.** Cách này bỏ qua nhân lực, mạng, lưu trữ, observability, backup và phí chuyển dữ liệu.
- **Dùng giả định tải khác nhau.** Một phương án chạy ít replica hoặc không có dự phòng sẽ trông rẻ hơn nhưng không cung cấp cùng mức dịch vụ.
- **Coi thời gian kỹ sư là miễn phí.** Công việc trực, nâng cấp và xử lý sự cố vẫn tiêu tốn ngân sách và năng lực phát triển.
- **Đánh đồng container với khả năng di chuyển.** Image có thể portable trong khi dữ liệu, IAM, mạng và dịch vụ nền tảng vẫn bị ràng buộc.
- **Chấm điểm mà không có bằng chứng.** Điểm số thiếu giả định và tiêu chí rõ ràng dễ biến thành ý kiến chủ quan.
- **Bỏ qua chi phí thoát.** Một nền tảng có giá thấp khi bắt đầu có thể tạo ra chi phí chuyển đổi lớn về sau.
- **Tối ưu cho một workload duy nhất.** Nền tảng cần được đánh giá theo danh mục workload thực tế và nhu cầu tăng trưởng.
- **Cố tránh mọi phụ thuộc.** Tự xây dựng tất cả thành phần có thể làm tăng chi phí và độ phức tạp hơn giá trị mà tính di động mang lại.

## 8. Kết luận

Lựa chọn nền tảng là quyết định về tổng chi phí và trách nhiệm trong toàn bộ vòng đời. TCO cần tính cả hạ tầng, dịch vụ, nhân lực, bảo mật, tích hợp, chuyển đổi và thoát nền tảng. Độ phức tạp cần được kiểm tra qua công việc thực tế mà đội ngũ phải thực hiện. Rủi ro phụ thuộc cần được mô tả theo từng API, dịch vụ, dữ liệu và quy trình có thể làm việc chuyển đổi trở nên khó khăn.

Một quyết định tốt nêu rõ workload nào được hỗ trợ, giả định nào đang dùng, rủi ro nào được chấp nhận và khi nào cần xem xét lại. Mô hình chi phí, ma trận đánh giá và PoC giúp biến lựa chọn nền tảng thành một quyết định có thể kiểm chứng và cập nhật.

## 9. Câu hỏi tự kiểm tra

1. Vì sao giá compute thấp không đồng nghĩa TCO thấp?
2. Hãy nêu ba khoản chi phí gián tiếp thường bị bỏ sót khi so sánh Kubernetes tự quản lý và Kubernetes được quản lý.
3. Vì sao sử dụng OCI image chưa đủ để bảo đảm ứng dụng có thể chuyển sang nhà cung cấp khác?
4. Khi nào tổ chức có thể chấp nhận phụ thuộc vào một dịch vụ dữ liệu riêng của nhà cung cấp?
5. Nếu hai phương án có TCO gần bằng nhau, những yếu tố nào có thể quyết định lựa chọn?

## 10. Bài tập thực hành

Chọn một workload container mà nhóm đang vận hành hoặc một ứng dụng giả định. So sánh ba phương án triển khai: Kubernetes tự quản lý, Kubernetes được quản lý và PaaS.

1. Mô tả tải, số môi trường, SLO, backup, lưu lượng mạng và thời hạn đánh giá.
2. Lập bảng TCO trong ba năm, ghi rõ nguồn số liệu và giả định cho từng khoản mục.
3. Chấm độ phức tạp theo kỹ thuật, vận hành, tổ chức và trải nghiệm phát triển; đưa ra bằng chứng cho điểm số.
4. Liệt kê ít nhất năm điểm phụ thuộc và ước lượng cách thức, thời gian, chi phí để thay thế.
5. Tạo ma trận có trọng số, xác định điều kiện bắt buộc và viết một bản ghi quyết định ngắn gồm phương án chọn, lý do, rủi ro chấp nhận và điều kiện đánh giá lại.

Khi trình bày kết quả, hãy giải thích độ nhạy của quyết định: nếu tải tăng gấp đôi, chi phí nhân lực tăng, hoặc nhà cung cấp thay đổi giá, kết luận có còn đúng không?
