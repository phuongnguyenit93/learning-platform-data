# Đánh giá giấy phép, dung lượng, mức sử dụng và vòng đời báo cáo

## 1. Vì sao phải quản lý báo cáo sau khi phát hành?

Một báo cáo Power BI có thể hoạt động tốt trong giai đoạn thử nghiệm nhưng trở nên tốn kém hoặc khó kiểm soát khi số người dùng tăng, dữ liệu lớn hơn và nhiều nhóm cùng truy cập. Nếu chỉ quan tâm đến việc tạo visual và bấm Publish, tổ chức có thể gặp các vấn đề:

- Người xem không mở được báo cáo vì thiếu giấy phép phù hợp.
- Workspace được đặt trên loại capacity không đáp ứng nhu cầu sử dụng.
- Semantic model chiếm nhiều dung lượng hoặc truy vấn chậm vào giờ cao điểm.
- Lịch refresh thường xuyên thất bại hoặc cạnh tranh tài nguyên.
- Không biết báo cáo nào đang được dùng, báo cáo nào đã lỗi thời.
- Quyền chia sẻ quá rộng hoặc người dùng có quyền chỉnh sửa không cần thiết.
- Không có người chịu trách nhiệm khi chủ báo cáo nghỉ việc.
- Nhiều bản báo cáo trùng lặp tiếp tục tồn tại sau khi quy trình kinh doanh thay đổi.

Quản trị Power BI Service cần xem xét đồng thời bốn câu hỏi:

1. **Giấy phép:** Ai tạo, chia sẻ và xem nội dung? Họ cần quyền sử dụng nào?
2. **Dung lượng:** Workspace và semantic model sử dụng storage và compute capacity ra sao?
3. **Mức sử dụng:** Báo cáo có được xem, refresh đúng hạn và đáp ứng người dùng không?
4. **Vòng đời:** Ai sở hữu, phê duyệt, vận hành, rà soát và ngừng báo cáo?

Bài thuộc chương **Power BI Service và phân quyền** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật với Excel, Power BI, Tableau hoặc Looker.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt license người dùng với capacity của tổ chức.
2. Đánh giá nhu cầu Pro, Premium Per User và capacity-based licensing.
3. Xác định điều kiện cấp license cho người tạo và người xem.
4. Phân biệt dung lượng lưu trữ với tài nguyên xử lý truy vấn.
5. Ước lượng nhu cầu capacity từ người dùng, dữ liệu, refresh và mức đồng thời.
6. Dùng Usage metrics, activity/audit logs và capacity metrics để đánh giá mức sử dụng.
7. Thiết lập quyền workspace, app audience, Build permission và RLS phù hợp.
8. Tổ chức quy trình Dev-Test-Prod, refresh và hỗ trợ vận hành.
9. Xây dựng tiêu chí rà soát, lưu trữ và ngừng báo cáo.
10. Lập hồ sơ quyết định giấy phép, capacity và vòng đời có thể kiểm tra lại.

## 2. Phân biệt license người dùng và capacity

Hai khái niệm này giải quyết hai vấn đề khác nhau.

- **License người dùng (per-user license):** xác định người dùng được tạo, xuất bản, chia sẻ hoặc xem nội dung theo quyền của license và loại workspace.
- **Capacity:** cung cấp tài nguyên dùng chung cho workspace và workload, bao gồm xử lý truy vấn, refresh và các hoạt động tương ứng với loại capacity.

Một người có license phù hợp vẫn có thể gặp trải nghiệm chậm nếu capacity quá tải. Ngược lại, capacity mạnh không tự động cấp quyền truy cập cho mọi người; quyền người dùng và quy tắc license vẫn phải được đáp ứng.

### 2.1. Các nhóm license thường gặp

| Nhóm | Mục đích tổng quát | Điểm cần đánh giá |
|---|---|---|
| Power BI Free | Cá nhân sử dụng nội dung và tính năng được phép theo phạm vi license; có thể tiêu thụ nội dung được lưu trên capacity đủ điều kiện theo quy tắc hiện hành. | Không mặc định có quyền chia sẻ và cộng tác như Pro. |
| Power BI Pro | Tạo, xuất bản, chia sẻ và cộng tác trong các kịch bản Power BI phổ biến. | Người tạo và người xem trong shared capacity thường cần license phù hợp. |
| Premium Per User (PPU) | Cung cấp một số tính năng Premium cho từng người dùng và workspace PPU. | Người truy cập nội dung trong PPU workspace cần PPU theo điều kiện hiện hành. |
| Capacity-based | Workspace chạy trên capacity của tổ chức, ví dụ Microsoft Fabric capacity; một số tenant có thể còn sử dụng Power BI Premium capacity đời trước. | Cần xem SKU, tính năng, quyền xem miễn phí và tải thực tế. |

Tên gói, tính năng, điều kiện cấp license, quyền xem miễn phí và cách bán SKU có thể thay đổi theo thời điểm, khu vực và hợp đồng tổ chức. Không dùng một bảng giá cũ hoặc tên SKU trong tài liệu nội bộ làm căn cứ duy nhất. Trước khi mua hoặc chuyển workspace, xác nhận thông tin tại trang licensing chính thức và với quản trị viên tenant.

### 2.2. Shared capacity và capacity-based workspace

Trong shared capacity, workload được phục vụ theo mô hình dùng chung của dịch vụ. Người dùng cần license phù hợp để xuất bản, chia sẻ và tiêu thụ nội dung theo chính sách hiện hành.

Trong capacity-based workspace, workspace được gán vào capacity của tổ chức. Điều này cho phép tổ chức quản lý tài nguyên xử lý và có thể mở ra kịch bản người xem dùng Free license nếu SKU và điều kiện phân phối nội dung đủ tiêu chuẩn.

Không suy luận rằng bất kỳ Fabric capacity nào cũng cho phép tất cả người dùng Free xem mọi báo cáo. Ngưỡng SKU, loại nội dung và điều kiện license cần được xác nhận theo tài liệu hiện hành.

### 2.3. PPU là mô hình license theo người dùng

Premium Per User không đồng nghĩa với capacity dùng chung cho toàn tenant. Workspace PPU yêu cầu người truy cập có license PPU phù hợp theo quy định hiện hành. Nếu nhóm người xem rộng, chi phí và việc cấp phát PPU có thể không phù hợp bằng một phương án capacity-based.

Hãy lập danh sách người dùng thực tế và vai trò của họ trước khi chọn PPU.

## 3. Xác định license cho người tạo và người xem

Không nên chỉ đếm tổng số tài khoản. Hãy phân loại theo hành vi:

- **Author:** tạo báo cáo, semantic model hoặc nội dung trong workspace.
- **Publisher/Collaborator:** chỉnh sửa, kiểm tra và phát hành nội dung.
- **Consumer:** chỉ xem, tương tác slicer, drill và đọc dữ liệu.
- **Analyst/Builder:** tạo báo cáo mới dựa trên semantic model dùng chung.
- **Administrator:** quản trị workspace, tenant hoặc capacity.

Ví dụ:

| Nhóm | Số người | Nhu cầu |
|---|---:|---|
| BI developers | 5 | Tạo semantic model, báo cáo và triển khai. |
| Business analysts | 8 | Tạo nội dung mới từ semantic model dùng chung. |
| Managers | 40 | Xem dashboard và drill. |
| Store users | 120 | Xem một số báo cáo theo cửa hàng và quyền dữ liệu. |

Với từng nhóm, cần xác định:

1. Họ có cần chỉnh sửa hoặc Publish không?
2. Họ chỉ xem qua App hay cần quyền vào Workspace?
3. Nội dung nằm trên shared capacity, PPU hay capacity đủ điều kiện?
4. Có dùng tính năng Premium/PPU đặc thù không?
5. Có cần Build permission để tạo báo cáo mới từ semantic model?
6. Họ truy cập nội bộ hay là guest từ tổ chức khác?

### 3.1. Ví dụ lựa chọn theo kịch bản

| Kịch bản | Hướng đánh giá |
|---|---|
| Nhóm nhỏ, ít người tạo và người xem đều có Pro | Shared capacity có thể đáp ứng nếu tải và tính năng phù hợp. |
| Nhóm chuyên sâu cần tính năng PPU, số người truy cập được kiểm soát | Đánh giá PPU cho toàn bộ người cần truy cập PPU workspace. |
| Nhiều người chỉ xem, ít người tạo | So sánh chi phí license người dùng với capacity đủ điều kiện cho Free viewers. |
| Nhiều nhóm dùng chung workload và cần khả năng mở rộng | Đánh giá Fabric capacity theo tải thực tế, mức đồng thời và các workload khác. |
| Tenant đang có Premium capacity cũ | Kiểm tra hợp đồng, vòng đời SKU và phương án chuyển đổi trước khi lập kế hoạch dài hạn. |

Đây là hướng phân tích, không phải kết luận mua hàng. Cần đưa số lượng người dùng, license đã có sẵn, nhu cầu tính năng, khu vực thanh toán và chi phí capacity vào cùng một phép so sánh.

## 4. Quyền xem không chỉ phụ thuộc vào license

License phù hợp không tự động cho phép người dùng xem một báo cáo cụ thể. Họ còn cần được cấp quyền thông qua workspace, App, item permission hoặc cơ chế chia sẻ được tổ chức cho phép.

Các lớp cần kiểm tra:

- License của người dùng.
- Quyền truy cập workspace hoặc App.
- Quyền đối với report và semantic model.
- Build permission nếu cần tạo nội dung mới.
- RLS/OLS nếu dữ liệu cần giới hạn theo người dùng.
- Tenant settings, external sharing và chính sách bảo mật.

### 4.1. Phân biệt App với Workspace

Workspace thường là nơi nhóm phát triển và quản lý nội dung. Power BI App là kênh phân phối nội dung đã chọn tới người tiêu thụ.

Một cách tổ chức thường gặp:

- Developers có quyền làm việc trong workspace phát triển.
- Người phê duyệt kiểm tra nội dung trước phát hành.
- Consumers nhận quyền xem qua App audience.
- Người tiêu thụ không cần quyền chỉnh sửa workspace nếu chỉ có nhiệm vụ xem.

Không cấp quyền Member hoặc Contributor cho người chỉ cần xem. Quyền workspace cao hơn mức cần thiết làm tăng rủi ro sửa, xóa hoặc thay đổi nội dung.

### 4.2. App audience không thay thế bảo mật dữ liệu

App audience giúp phân phối những nội dung hoặc nhóm nội dung tới các nhóm người dùng khác nhau. Tuy nhiên, ẩn một report khỏi audience không phải là thay thế cho RLS, OLS hoặc item permission.

Nếu hai nhóm được xem cùng một report nhưng mỗi nhóm chỉ được xem dữ liệu của mình, cần thiết kế và kiểm thử RLS. Nếu một số cột nhạy cảm không được hiển thị cho một nhóm, xem xét OLS và các quyền liên quan.

### 4.3. Build permission

Build permission cho phép người dùng tạo nội dung mới dựa trên semantic model được chia sẻ trong phạm vi quyền và chính sách hiện hành.

Chỉ cấp Build cho analyst hoặc nhóm thực sự cần tạo report mới. Quyền Build rộng có thể làm tăng số bản báo cáo tự phát và khó kiểm soát vòng đời.

Build không đồng nghĩa với quyền chỉnh sửa workspace. Cũng không nên dùng Build như cách thay thế việc cấp quyền xem report hoặc thiết kế RLS.

## 5. Phân quyền workspace theo vai trò

Các vai trò workspace phổ biến gồm:

| Vai trò | Năng lực tổng quát | Đối tượng thường phù hợp |
|---|---|---|
| Admin | Quản lý workspace, thành viên và nội dung với quyền cao nhất trong workspace. | Workspace owner hoặc nhóm quản trị được ủy quyền. |
| Member | Có thể cộng tác và phát hành nội dung theo quyền của vai trò. | Người phụ trách vận hành hoặc phát hành. |
| Contributor | Có thể tạo/chỉnh sửa nội dung nhưng không có toàn bộ quyền quản trị workspace. | Developer và người xây dựng báo cáo. |
| Viewer | Xem nội dung trong workspace theo quyền được cấp. | Người tiêu thụ cần truy cập workspace thay vì chỉ App. |

Quyền thực tế còn chịu ảnh hưởng của license, tenant setting, item permission và loại workspace. Kiểm tra bảng quyền chính thức của Microsoft trước khi cấp quyền sản xuất.

### 5.1. Nguyên tắc least privilege

Cấp quyền tối thiểu đủ để hoàn thành công việc:

- Người xem: App hoặc Viewer nếu có lý do.
- Người tạo báo cáo: Contributor ở workspace phát triển.
- Người duyệt/phát hành: Member hoặc vai trò phù hợp với quy trình.
- Người quản trị: Admin với số lượng hạn chế.

Không thêm tất cả nhân viên vào workspace với quyền Member để giải quyết nhanh một yêu cầu xem báo cáo.

### 5.2. RLS và vai trò workspace

RLS giới hạn dữ liệu theo người dùng hoặc vai trò trong semantic model. Khi thiết kế cần nhớ rằng RLS áp dụng cho người tiêu thụ có quyền xem phù hợp; các vai trò workspace có quyền chỉnh sửa như Admin, Member và Contributor không bị RLS giới hạn theo cách của Viewer.

Vì vậy:

- Không đưa người cần bị giới hạn dữ liệu vào vai trò chỉnh sửa workspace.
- Dùng Viewer/App cho nhóm tiêu thụ và kiểm thử RLS bằng tài khoản/role thực tế.
- Kiểm tra cả Build permission và khả năng truy cập semantic model.
- Không coi slicer hoặc filter ẩn trong report là biện pháp bảo mật.

## 6. Dung lượng lưu trữ và capacity xử lý là hai vấn đề khác nhau

Khi đánh giá Power BI Service, cần tách ít nhất hai khái niệm:

**Storage (lưu trữ):**

- Dung lượng semantic model.
- Report và các item liên quan.
- Dataflow hoặc dữ liệu khác trong workspace tùy loại dịch vụ.
- Nội dung và bản sao phục vụ triển khai.

**Compute capacity (tài nguyên xử lý):**

- Truy vấn của người dùng.
- Refresh semantic model.
- Tải đồng thời từ nhiều người.
- Các hoạt động xử lý và workload khác trên capacity.
- Bộ nhớ và tài nguyên được phân bổ theo SKU/cấu hình.

Một semantic model có dung lượng lưu trữ nhỏ vẫn có thể gây tải truy vấn cao nếu nhiều người dùng cùng mở dashboard hoặc measure phức tạp. Một model lớn cũng có thể hoạt động ổn định nếu được tối ưu và tải truy cập phù hợp.

### 6.1. Đừng dùng dung lượng file PBIX làm đại diện duy nhất

Kích thước PBIX khi tải xuống không phải lúc nào cũng phản ánh đầy đủ:

- Kích thước semantic model sau khi nạp.
- Bộ nhớ cần khi refresh hoặc truy vấn.
- Mức nén dữ liệu trong VertiPaq.
- Tải CPU do measure, relationship và query.
- Số truy vấn đồng thời.
- Các workload khác dùng chung capacity.

Đánh giá cả kích thước model, tốc độ refresh, query duration, peak utilization và lỗi do quá tải.

### 6.2. Dung lượng của workspace

Workspace là đơn vị tổ chức nội dung và có thể được gán vào capacity theo chính sách của tenant. Hãy theo dõi:

- Workspace nào chứa nội dung sản xuất?
- Workspace nào đang dùng capacity nào?
- Semantic model nào chiếm dung lượng lớn?
- Có bản sao hoặc nội dung thử nghiệm không còn dùng?
- Ai là owner và ai chịu trách nhiệm khi cần dọn dẹp?

Không xóa semantic model chỉ vì thấy dung lượng lớn. Trước hết phải xác minh phụ thuộc, report đang dùng model, lịch refresh và nhu cầu lưu trữ.

## 7. Đánh giá Fabric capacity và tải xử lý

Khi dùng capacity-based licensing, hãy đánh giá tải theo thời gian thay vì chọn SKU chỉ dựa vào số người dùng.

Các yếu tố quan trọng:

- Số lượng người dùng đồng thời.
- Số report được mở trong giờ cao điểm.
- Kích thước và độ phức tạp semantic model.
- Số lần refresh và thời điểm refresh.
- DAX query nặng, visual nhiều hoặc tương tác liên tục.
- Các workload Fabric khác dùng chung capacity.
- Mức tăng trưởng dữ liệu và người dùng dự kiến.

Capacity có thể đủ vào ban đêm nhưng quá tải khi nhiều nhóm cùng mở dashboard đầu giờ làm việc.

### 7.1. Đọc capacity metrics

Dùng công cụ quản trị capacity và ứng dụng metrics phù hợp với loại capacity để xem:

- Mức sử dụng theo thời gian.
- Workload hoặc item đóng góp vào tải.
- Khoảng thời gian có utilization cao.
- Query hoặc refresh có thời gian kéo dài.
- Sự kiện throttling hoặc overload nếu có.
- Tác động của các workload chạy đồng thời.

Tên công cụ, cách cấp quyền và số liệu hiển thị phụ thuộc loại capacity và phiên bản dịch vụ. Chỉ người có quyền quản trị phù hợp mới có thể xem một số thông tin.

### 7.2. Phân biệt storage pressure và compute pressure

| Dấu hiệu | Vấn đề có thể liên quan | Hướng kiểm tra |
|---|---|---|
| Gần giới hạn dung lượng | Storage pressure | Dọn nội dung không còn dùng, tối ưu model, đánh giá quota/capacity. |
| Query chậm vào giờ cao điểm | Compute pressure hoặc query/model kém hiệu quả | Xem capacity metrics, DAX, model và concurrency. |
| Refresh kéo dài hoặc thất bại | Nguồn, gateway, model hoặc compute | Kiểm tra refresh history, gateway và capacity. |
| Chỉ một report chậm | Model, visual, DAX hoặc nguồn dữ liệu của report đó | Phân tích query và model trước khi tăng capacity. |
| Nhiều workspace cùng chậm | Capacity hoặc nguồn dùng chung | Đối chiếu thời điểm và workload trên capacity. |

Không tăng capacity ngay khi một report chậm. Trước tiên xác định nguyên nhân nằm ở nguồn dữ liệu, gateway, mô hình, DAX, visual hay capacity.

## 8. Ước lượng capacity theo nhu cầu thực tế

Không có một công thức đơn giản chuyển trực tiếp “số người dùng” thành một SKU capacity. Tuy nhiên, có thể lập hồ sơ tải để so sánh phương án.

Một bảng ước lượng ban đầu:

| Thành phần | Câu hỏi cần ghi nhận |
|---|---|
| Người dùng | Có bao nhiêu người dùng tổng và bao nhiêu người đồng thời vào giờ cao điểm? |
| Report | Có bao nhiêu report quan trọng và bao nhiêu visual trên mỗi trang? |
| Semantic model | Model có bao nhiêu dòng, cột, quan hệ và measure phức tạp? |
| Refresh | Bao nhiêu model refresh mỗi ngày, thời gian và thời điểm chạy? |
| Gateway | Có bao nhiêu nguồn on-premises và tải dùng chung? |
| Workload | Có dùng các workload Fabric khác trên cùng capacity không? |
| SLA | Người dùng chấp nhận thời gian mở report và thời gian refresh bao lâu? |
| Tăng trưởng | Số người dùng, dữ liệu và report dự kiến tăng thế nào? |

### 8.1. Đo baseline trước khi mua hoặc nâng cấp

Thu thập dữ liệu trong một chu kỳ kinh doanh đủ đại diện, bao gồm:

- Ngày thường và ngày cao điểm.
- Thời điểm đầu ngày/cuối ngày.
- Ngày chốt tháng hoặc chạy báo cáo quản trị.
- Thời điểm refresh nhiều model.
- Số người truy cập đồng thời.

Ghi lại p50 và p95 thời gian mở/truy vấn nếu có công cụ đo phù hợp; theo dõi refresh duration và số lần thất bại. Chỉ dùng trung bình có thể che giấu các đỉnh tải ngắn nhưng ảnh hưởng lớn đến người dùng.

### 8.2. Thử nghiệm và xác nhận

Sau khi chọn phương án capacity:

1. Gán một nhóm workspace đại diện.
2. Đo tải truy vấn và refresh.
3. Thử số lượng người dùng đồng thời gần với giờ cao điểm.
4. Quan sát utilization và sự kiện throttling.
5. Kiểm tra thời gian phản hồi và SLA.
6. Điều chỉnh lịch refresh hoặc tối ưu model trước khi mở rộng.
7. Lặp lại trong điều kiện có tải tương đương sản xuất.

Không dùng một lần mở report thành công để kết luận capacity đủ cho cả tổ chức.

## 9. Theo dõi mức sử dụng báo cáo

Mức sử dụng cho biết nội dung có đang tạo giá trị và được người dùng truy cập hay không.

Các câu hỏi quản trị:

- Report nào có nhiều lượt xem?
- Người dùng chính là nhóm nào?
- Report có người xem thường xuyên hay chỉ được mở khi có cuộc họp?
- Có nhiều report cùng phục vụ một KPI không?
- Report nào không được sử dụng trong thời gian dài?
- Người dùng có thường xuyên mở report rồi xuất dữ liệu ra ngoài không?
- Có lỗi truy cập hoặc phản ánh về hiệu suất không?

### 9.1. Usage metrics report

Power BI cung cấp Usage metrics cho report để theo dõi các chỉ số sử dụng theo phạm vi và khả năng hiện hành, ví dụ lượt xem, người dùng và hoạt động theo thời gian.

Dùng usage metrics để:

- Xác định report quan trọng.
- Nhìn xu hướng sử dụng.
- So sánh mức sử dụng giữa các báo cáo.
- Tìm nội dung ít được dùng để đưa vào quy trình rà soát.

Usage metrics không phải nhật ký kiểm toán đầy đủ. Nó có thể không trả lời mọi câu hỏi về ai đã thực hiện một thao tác quản trị, ai đã thay đổi quyền hoặc dữ liệu nào được xuất ra. Với yêu cầu audit, cần dùng activity/audit logs theo chính sách tổ chức.

### 9.2. Activity log và audit log

Nhật ký hoạt động có thể hỗ trợ điều tra các sự kiện như:

- Publish hoặc update nội dung.
- Chia sẻ report hoặc thay đổi quyền.
- Tạo, xóa hoặc sửa workspace/item.
- Hoạt động truy cập hoặc export theo sự kiện được ghi nhận.
- Các thay đổi quản trị và vòng đời nội dung.

Khả năng ghi nhận, trường dữ liệu, thời gian lưu, quyền truy cập và cách xuất log phụ thuộc tenant, dịch vụ và cấu hình. Không coi Usage metrics thay thế audit logs, và không giả định audit log lưu vô thời hạn.

### 9.3. Bảo vệ quyền riêng tư khi phân tích usage

Chỉ người có vai trò quản trị hoặc nhiệm vụ phù hợp mới nên truy cập dữ liệu sử dụng chi tiết. Khi báo cáo usage cho quản lý:

- Ưu tiên tổng hợp theo report, workspace hoặc nhóm.
- Không công bố danh sách hành vi cá nhân nếu không có mục đích hợp lệ.
- Thông báo chính sách giám sát theo quy định tổ chức.
- Giới hạn quyền truy cập và thời gian lưu log.
- Dùng dữ liệu audit theo mục đích kiểm soát đã được phê duyệt.

## 10. Theo dõi refresh và tính sẵn sàng

Một báo cáo chỉ hữu ích khi dữ liệu được cập nhật đúng lịch và người dùng biết dữ liệu đang phản ánh thời điểm nào.

Các thành phần cần theo dõi:

- Refresh history của semantic model.
- Trạng thái gateway.
- Credentials và quyền truy cập nguồn.
- Lịch refresh và thời gian chạy.
- Lỗi timeout, throttling hoặc nguồn dữ liệu.
- Thời điểm dữ liệu cuối cùng được cập nhật thành công.

### 10.1. Định nghĩa SLA refresh

Ví dụ SLA cho báo cáo bán hàng:

| Nội dung | Cam kết mẫu |
|---|---|
| Tần suất | Refresh theo lịch đã thống nhất trong ngày. |
| Thời điểm sẵn sàng | Trước giờ họp điều hành buổi sáng. |
| Độ trễ dữ liệu | Ghi rõ dữ liệu đến thời điểm nào. |
| Khi thất bại | Owner nhận thông báo và điều tra. |
| Khi chậm kéo dài | Có quy trình thông báo người dùng và phương án dữ liệu thay thế. |

Đây là ví dụ chính sách, không phải giới hạn kỹ thuật mặc định của Power BI. Lịch và số lần refresh khả dụng phụ thuộc license, capacity, loại semantic model, nguồn và tính năng được sử dụng.

### 10.2. Phân biệt refresh thất bại và dữ liệu sai

Refresh thành công chỉ xác nhận thao tác cập nhật hoàn tất theo dịch vụ; nó không chứng minh dữ liệu nguồn đúng.

Cần thêm kiểm tra chất lượng:

- Row count có thay đổi bất thường không?
- Tổng doanh thu có lệch so với nguồn kiểm soát không?
- Ngày dữ liệu mới nhất có đúng không?
- Có bản ghi trùng khóa hoặc thiếu dimension không?
- Tỷ lệ BLANK/0 có tăng đột biến không?

Một refresh thành công nhưng dữ liệu sai vẫn là sự cố báo cáo.

## 11. Quản trị workspace và cấu trúc môi trường

Không nên phát triển, kiểm thử và phát hành báo cáo trực tiếp trong cùng một workspace sản xuất nếu quy trình cần kiểm soát thay đổi.

Một cấu trúc phổ biến:

- **Development:** developer tạo và chỉnh sửa model/report.
- **Test/UAT:** business owner xác nhận số liệu, quyền, refresh và trải nghiệm.
- **Production:** phát hành cho người dùng cuối qua App hoặc phương thức phân phối được phê duyệt.

Mỗi môi trường cần xác định:

- Owner và người dự phòng.
- Nhóm có quyền Admin/Member/Contributor/Viewer.
- Capacity được gán.
- Nguồn dữ liệu và credentials.
- Gateway và lịch refresh.
- RLS/OLS và nhóm người dùng.
- App hoặc audience phát hành.

### 11.1. Deployment pipeline

Deployment pipelines hỗ trợ di chuyển nội dung qua các giai đoạn khi tổ chức có điều kiện và license/capacity phù hợp.

Quy trình nên kiểm tra:

1. Semantic model và report có đúng phiên bản không?
2. Data source và parameter có trỏ đúng môi trường không?
3. Credentials/gateway có sẵn ở đích không?
4. RLS role và mapping nhóm người dùng có đúng không?
5. Refresh sau triển khai có thành công không?
6. App hoặc audience có phát hành đúng không?
7. Có phương án quay lại phiên bản trước nếu phát hiện lỗi không?

Deployment không tự bảo đảm toàn bộ cấu hình môi trường, quyền hoặc kết nối nguồn đều đúng. Cần có checklist sau triển khai.

### 11.2. Quản lý thay đổi

Với báo cáo quan trọng, ghi nhận:

- Mã phiên bản hoặc ngày phát hành.
- Người yêu cầu và người phê duyệt.
- Measure hoặc KPI thay đổi.
- Semantic model và report phụ thuộc.
- Kết quả kiểm thử.
- Kế hoạch triển khai và rollback.
- Người thông báo cho người dùng.

Có thể dùng Power BI Project (PBIP) và hệ thống source control phù hợp nếu quy trình kỹ thuật của nhóm hỗ trợ. Không lưu thông tin đăng nhập hoặc bí mật nguồn dữ liệu trong repository.

## 12. Chứng nhận và độ tin cậy của nội dung

Khi có nhiều semantic model và report, người dùng cần biết nội dung nào là nguồn đáng tin cậy.

Power BI hỗ trợ các cơ chế endorsement như:

- **Promoted:** nội dung được khuyến nghị dùng rộng hơn.
- **Certified:** nội dung được quy trình tổ chức phê duyệt/chứng nhận theo quyền và chính sách quản trị.

Tên, điều kiện và giao diện endorsement có thể thay đổi theo phiên bản dịch vụ và tenant. Quan trọng là phải có quy trình nội bộ xác định ai được quyền Promote/Certify và tiêu chí nào cần đạt.

Một report được Certified không có nghĩa số liệu sẽ luôn đúng trong mọi ngữ cảnh tương lai. Vẫn cần owner, refresh monitoring, kiểm soát thay đổi và rà soát định kỳ.

### 12.1. Tiêu chí đề xuất trước khi Promote hoặc Certify

- KPI có định nghĩa và owner.
- Semantic model có tài liệu và grain rõ.
- Measure được kiểm tra với nguồn đối soát.
- RLS/OLS và quyền chia sẻ được kiểm thử.
- Refresh có SLA và người chịu trách nhiệm.
- Nguồn dữ liệu và lineage được ghi nhận.
- Có quy trình xử lý sự cố.
- Không trùng lặp với nguồn báo cáo chính thức khác.
- Có ngày rà soát tiếp theo.

## 13. Bảo mật và chia sẻ bên ngoài

Trước khi chia sẻ report ra ngoài tổ chức, cần xác định:

- Người nhận có phải guest được quản lý qua Microsoft Entra B2B không?
- Tenant cho phép external sharing theo chính sách nào?
- License của người gửi và người nhận có phù hợp không?
- Workspace/capacity có đáp ứng điều kiện tiêu thụ không?
- RLS có giới hạn dữ liệu theo khách hàng/đối tác không?
- Có dữ liệu cá nhân, tài chính hoặc bí mật thương mại không?
- Có cần sensitivity label hoặc chính sách DLP không?

Không gửi PBIX hoặc cấp Build permission chỉ để người ngoài xem dashboard. Dùng phương thức phân phối được tổ chức phê duyệt, kiểm tra danh tính và quyền dữ liệu trước khi cấp.

### 13.1. RLS không thay thế bảo vệ toàn bộ nền tảng

RLS giới hạn hàng dữ liệu trong semantic model theo vai trò/người dùng. Nó không thay thế:

- Quyền workspace và item.
- OLS cho cột/bảng cần hạn chế.
- Tenant settings.
- Sensitivity label.
- Chính sách export/download.
- Kiểm soát chia sẻ guest.
- Bảo vệ nguồn dữ liệu và credentials.

Kiểm tra cả quyền truy cập report, semantic model, export và các phương thức kết nối khác.

## 14. Theo dõi chi phí và tối ưu

Chi phí Power BI/Fabric có thể đến từ license người dùng, capacity, storage và các dịch vụ liên quan theo hợp đồng. Đánh giá chi phí phải gắn với giá trị kinh doanh và tải thực tế.

Các câu hỏi:

- Có license Pro/PPU chưa được sử dụng?
- Có nhiều người được cấp license cao hơn nhu cầu?
- Có capacity chạy liên tục nhưng tải thấp?
- Có peak usage cần mở rộng theo thời gian?
- Có semantic model trùng lặp?
- Có refresh không cần thiết?
- Có report không ai dùng nhưng vẫn duy trì?
- Có thể tối ưu model/query trước khi tăng SKU?

### 14.1. Bảng theo dõi tối ưu

| Dấu hiệu | Hành động điều tra |
|---|---|
| Người được cấp license không hoạt động | Xác minh nhu cầu, chuyển giao hoặc thu hồi theo quy trình. |
| Capacity utilization thấp kéo dài | Đánh giá giảm/điều chỉnh capacity theo giờ và hợp đồng. |
| Capacity quá tải theo khung giờ | Tối ưu query/refresh, phân lịch, rồi mới xem xét mở rộng. |
| Nhiều model trùng dữ liệu | Hợp nhất semantic model dùng chung khi phù hợp. |
| Refresh chạy quá thường xuyên | Xác định SLA thật sự và giảm lịch không cần thiết. |
| Report không có lượt xem | Liên hệ owner/người dùng, xác minh trước khi retire. |
| Model lớn bất thường | Kiểm tra cột không dùng, cardinality, lịch sử và dữ liệu dư thừa. |

Không thu hồi license hoặc xóa capacity chỉ dựa trên một khoảng thời gian ít hoạt động. Cần xem chu kỳ kinh doanh, báo cáo theo mùa và nhu cầu kiểm toán.

## 15. Vòng đời báo cáo từ yêu cầu đến ngừng sử dụng

Một báo cáo nên có vòng đời rõ ràng:

~~~mermaid
flowchart TD
    A["Yêu cầu kinh doanh"] --> B["Thiết kế KPI và dữ liệu"]
    B --> C["Phát triển"]
    C --> D["Kiểm thử/UAT"]
    D --> E["Phê duyệt và phát hành"]
    E --> F["Theo dõi usage, refresh, capacity"]
    F --> G{"Còn giá trị và owner?"}
    G -->|Có| H["Rà soát và cải tiến"]
    H --> F
    G -->|Không| I["Thông báo và đánh giá phụ thuộc"]
    I --> J["Archive / Retire"]
~~~

### 15.1. Intake và thiết kế

Trước khi tạo report:

- Xác định người dùng và quyết định cần hỗ trợ.
- Định nghĩa KPI, grain và nguồn dữ liệu.
- Xác định yêu cầu refresh và SLA.
- Ước lượng license và số người xem.
- Xác định dữ liệu nhạy cảm, RLS/OLS.
- Chỉ định business owner và technical owner.

### 15.2. Phát triển và kiểm thử

Trong Development:

- Dùng dữ liệu thử nghiệm phù hợp.
- Kiểm tra DAX, model và visual.
- Kiểm tra quyền và RLS.
- Kiểm tra refresh, gateway và credentials.
- Ghi nhận kết quả kiểm thử và người phê duyệt.

Trong Test/UAT, business owner xác nhận định nghĩa KPI và số liệu. Không chỉ kiểm tra giao diện.

### 15.3. Phát hành và vận hành

Trong Production:

- Publish hoặc deploy theo quy trình.
- Phát hành App cho audience đã xác định.
- Theo dõi usage, refresh, capacity và phản hồi.
- Ghi nhận sự cố và thay đổi.
- Duy trì owner và người dự phòng.
- Rà soát quyền định kỳ.

### 15.4. Retire và archive

Khi report không còn giá trị:

1. Xác định owner và lý do ngừng.
2. Kiểm tra report hoặc semantic model có phụ thuộc nào không.
3. Kiểm tra subscription, link, App audience và báo cáo downstream.
4. Thông báo người dùng và thời điểm ngừng.
5. Xác định có cần giữ dữ liệu hoặc bản lưu theo chính sách lưu trữ không.
6. Gỡ khỏi App hoặc ngừng phân phối.
7. Xóa hoặc lưu trữ nội dung theo phê duyệt và retention policy.
8. Thu hồi quyền, credentials hoặc lịch refresh không còn cần.
9. Cập nhật catalog/report inventory.
10. Ghi lại người phê duyệt và ngày hoàn tất.

Không xóa semantic model chỉ vì report liên quan đã bị gỡ khỏi App. Một semantic model có thể được nhiều report khác sử dụng.

## 16. Thiết lập chu kỳ rà soát định kỳ

Một lịch rà soát thực tế có thể chia theo tần suất:

| Chu kỳ | Nội dung rà soát | Người chịu trách nhiệm |
|---|---|---|
| Hàng ngày hoặc theo SLA | Refresh lỗi, báo cáo trọng yếu không truy cập được, capacity incident. | Technical owner/BI operations. |
| Hàng tháng | Usage, dung lượng, report chậm, license không hoạt động, model tăng trưởng bất thường. | BI owner và admin. |
| Hàng quý | Quyền workspace, App audience, RLS, owner, report trùng lặp và giá trị sử dụng. | Data governance và business owner. |
| Hàng năm hoặc theo hợp đồng | License/capacity strategy, chi phí, retention và danh mục báo cáo. | IT leadership, finance và BI governance. |

Chu kỳ trên là gợi ý. Báo cáo tài chính, pháp lý hoặc vận hành trọng yếu có thể cần kiểm tra thường xuyên hơn.

### 16.1. Mẫu inventory báo cáo

| Trường | Ví dụ |
|---|---|
| Report name | Sales Overview |
| Workspace | Sales Production |
| Business owner | Sales Operations |
| Technical owner | BI Team |
| Audience | Regional Managers |
| License/capacity | Theo workspace và tenant entitlement |
| Data source | ERP Sales |
| Refresh SLA | Trước giờ họp điều hành |
| Last successful refresh | Ngày/giờ gần nhất |
| Usage | Lượt xem và nhóm người dùng |
| RLS | Theo Region/Store |
| Sensitivity | Internal |
| Last review | Ngày rà soát |
| Next review | Ngày dự kiến |
| Lifecycle status | Active / Review / Retiring / Archived |

Inventory giúp tổ chức trả lời report nào đang hoạt động, ai sở hữu, ai dùng và chi phí vận hành thuộc đâu.

## 17. Tình huống thực hành: chọn license và rà soát vòng đời

Một doanh nghiệp bán lẻ có:

- 6 BI developers.
- 10 business analysts cần tạo report mới từ semantic model dùng chung.
- 60 regional managers chỉ xem dashboard.
- 180 store users xem báo cáo theo cửa hàng.
- 12 workspace cho Development, Test và Production.
- Một số semantic model refresh nhiều lần trong ngày.
- Báo cáo doanh thu quan trọng phải sẵn sàng trước giờ họp buổi sáng.

Sau một thời gian vận hành:

- Một số workspace có nhiều semantic model trùng lặp.
- Capacity tăng tải vào đầu ngày.
- Có report ít lượt xem nhưng chưa rõ còn được dùng trong quy trình tháng hay không.
- Một workspace Production có nhiều người được cấp Member dù phần lớn chỉ xem.

### 17.1. Yêu cầu

1. Phân nhóm người dùng theo Author, Builder, Consumer và Administrator.
2. Nêu các phương án license cần so sánh, không cần giả định giá.
3. Xác định dữ kiện cần kiểm tra trước khi dùng Free viewers trên capacity.
4. Phân biệt storage và compute trong tình huống capacity tăng tải đầu ngày.
5. Nêu dữ liệu cần thu thập từ Usage metrics, activity log và capacity metrics.
6. Đề xuất cách giảm quyền Member cho người chỉ xem.
7. Đề xuất quy trình xử lý semantic model trùng lặp.
8. Xác định cách rà soát report ít lượt xem trước khi retire.
9. Đề xuất một chu kỳ rà soát quyền và usage.
10. Nêu điều kiện nghiệm thu trước khi phát hành thay đổi.

### 17.2. Đáp án tự đối chiếu

**Phân nhóm:**

- 6 BI developers: Author.
- 10 business analysts: Builder/Author tùy mức chỉnh sửa và phát hành.
- 60 regional managers và 180 store users: Consumer.
- Administrator: nhóm quản trị tenant/workspace/capacity được chỉ định riêng; không mặc định mọi developer là admin.

**Phương án license cần so sánh:**

- Shared capacity với license Pro cho người tạo và người xem theo quy định.
- PPU nếu nhóm truy cập PPU workspace đều có license PPU phù hợp và cần tính năng tương ứng.
- Capacity-based nếu lượng consumer lớn và SKU đủ điều kiện cho mô hình phân phối phù hợp.
- Kiểm tra license hiện có từ hợp đồng hoặc gói tổ chức trước khi mua thêm.

Để dùng Free viewers, phải xác nhận chính xác SKU capacity, entitlement hiện hành, loại workspace/nội dung và quyền truy cập. Không giả định mọi Fabric capacity đều đáp ứng điều kiện.

**Capacity tăng tải đầu ngày:**

- Xem capacity metrics theo khung giờ.
- So sánh truy vấn và refresh đồng thời.
- Xác định model/report gây tải.
- Kiểm tra gateway và nguồn.
- Tối ưu DAX, model và visual.
- Phân tán lịch refresh nếu phù hợp.
- Chỉ mở rộng capacity sau khi đã có bằng chứng tải.

**Quyền workspace:**

- Giữ số Admin nhỏ và có người dự phòng.
- Developers dùng Contributor ở Development.
- Người phát hành có quyền phù hợp theo quy trình.
- Regional managers/store users tiêu thụ qua App hoặc Viewer khi cần.
- Kiểm thử RLS bằng tài khoản thực tế; không dựa vào slicer để bảo mật.

**Report ít lượt xem:**

Không retire chỉ dựa vào usage thấp. Liên hệ business owner, kiểm tra báo cáo tháng/quý, subscription, downstream dependency và yêu cầu audit. Sau khi xác nhận không còn nhu cầu, thông báo, archive hoặc retire theo chính sách.

## 18. Lỗi thường gặp khi quản trị Power BI Service

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Người xem không mở được report | License hoặc quyền truy cập không phù hợp. | Kiểm tra license, workspace/App permission và capacity entitlement. |
| Người xem được cấp Member dù chỉ cần đọc | Dùng workspace role để chia sẻ nhanh. | Chuyển sang App audience hoặc Viewer theo chính sách. |
| PPU workspace có người không truy cập được | Người dùng thiếu PPU hoặc entitlement không phù hợp. | Kiểm tra license của mọi người truy cập. |
| Capacity chậm vào giờ cao điểm | Query/refresh đồng thời hoặc capacity thiếu tài nguyên. | Xem metrics, tối ưu và phân lịch trước khi tăng SKU. |
| Dung lượng tăng liên tục | Model trùng, dữ liệu dư hoặc nội dung cũ. | Kiểm tra storage, dependency và owner trước khi dọn. |
| Refresh thành công nhưng số liệu sai | Không có kiểm tra chất lượng dữ liệu. | Đối soát row count, tổng và ngày dữ liệu mới nhất. |
| Report ít lượt xem nhưng vẫn quan trọng | Usage thấp do tính mùa vụ hoặc chỉ dùng định kỳ. | Xác minh với owner và chu kỳ nghiệp vụ. |
| App audience nhìn thấy report nhưng dữ liệu không được giới hạn | Chưa thiết kế hoặc kiểm thử RLS. | Thiết kế RLS/OLS và thử dưới đúng tài khoản. |
| Người dùng có Build nhưng không hiểu nguồn dữ liệu | Semantic model thiếu tài liệu hoặc quyền cấp rộng. | Tài liệu hóa model và rà soát Build permission. |
| Không biết ai chịu trách nhiệm report | Thiếu owner và backup owner. | Bắt buộc owner trong inventory và quy trình phát hành. |
| Xóa report làm hỏng báo cáo khác | Không kiểm tra dependency của semantic model. | Kiểm tra lineage, downstream report và subscription trước khi xóa. |
| Không thể khôi phục phiên bản trước | Không có version/change control. | Dùng quy trình source control/deployment và kế hoạch rollback. |

## 19. Checklist quản trị giấy phép, capacity và vòng đời

### Giấy phép và quyền

- [ ] Đã phân nhóm Author, Builder, Consumer và Administrator.
- [ ] Đã kiểm tra license hiện có của từng nhóm.
- [ ] Đã xác nhận điều kiện Free viewer theo đúng SKU/capacity và tenant.
- [ ] Đã xác định workspace nào dùng shared, PPU hoặc capacity-based.
- [ ] Đã kiểm tra quyền App, workspace và item.
- [ ] Đã cấp workspace role theo least privilege.
- [ ] Đã kiểm tra Build permission và nhu cầu thực tế.
- [ ] Đã thiết kế/kiểm thử RLS, OLS khi cần.
- [ ] Đã kiểm tra external sharing và guest access.

### Storage và capacity

- [ ] Đã đo dung lượng semantic model và workspace.
- [ ] Đã phân biệt storage với compute utilization.
- [ ] Đã thu thập tải vào giờ cao điểm.
- [ ] Đã đo refresh duration và concurrency.
- [ ] Đã kiểm tra capacity metrics và overload/throttling.
- [ ] Đã xem xét workload Fabric khác nếu dùng chung capacity.
- [ ] Đã tối ưu model/query trước khi tăng capacity.
- [ ] Đã có giả định tăng trưởng người dùng và dữ liệu.

### Usage và vận hành

- [ ] Đã xem Usage metrics của report quan trọng.
- [ ] Đã dùng activity/audit logs cho nhu cầu kiểm toán.
- [ ] Đã giới hạn quyền truy cập usage và audit data.
- [ ] Đã có refresh SLA và owner.
- [ ] Đã kiểm tra gateway, credentials và nguồn dữ liệu.
- [ ] Đã có cảnh báo hoặc quy trình xử lý refresh thất bại.
- [ ] Đã đối soát chất lượng dữ liệu sau refresh.

### Vòng đời

- [ ] Mỗi report có business owner và technical owner.
- [ ] Có Development, Test/UAT và Production phù hợp.
- [ ] Có kiểm thử trước khi deploy và sau khi deploy.
- [ ] Có quy trình phê duyệt thay đổi.
- [ ] Có tiêu chí Promote/Certify.
- [ ] Có inventory report và ngày review tiếp theo.
- [ ] Đã rà soát report trùng lặp và ít sử dụng.
- [ ] Đã kiểm tra dependency trước khi archive/delete.
- [ ] Có thông báo người dùng và kế hoạch lưu trữ khi retire.
- [ ] Đã cập nhật quyền, capacity và lịch refresh sau khi retire.

## 20. Tài liệu tham khảo kỹ thuật

Đối chiếu tài liệu Microsoft hiện hành trước khi quyết định license, SKU hoặc cấu hình tenant:

1. [Power BI licensing for users in your organization](https://learn.microsoft.com/power-bi/enterprise/service-admin-licensing-organization) — mô hình license và cách sử dụng nội dung trong tổ chức.
2. [Power BI pricing](https://powerbi.microsoft.com/pricing/) — thông tin gói và điều kiện thương mại hiện hành.
3. [Microsoft Fabric licenses](https://learn.microsoft.com/fabric/enterprise/licenses) — loại license và capacity trong Fabric.
4. [Power BI Premium per user](https://learn.microsoft.com/power-bi/enterprise/service-premium-per-user-faq) — đặc điểm và điều kiện PPU.
5. [Manage workspaces](https://learn.microsoft.com/power-bi/collaborate-share/service-new-workspaces) — workspace và vai trò cộng tác.
6. [Power BI apps](https://learn.microsoft.com/power-bi/collaborate-share/service-create-distribute-apps) — phân phối nội dung qua App và audience.
7. [Row-level security](https://learn.microsoft.com/power-bi/enterprise/service-admin-rls) — quản lý bảo mật cấp hàng.
8. [Power BI usage metrics](https://learn.microsoft.com/power-bi/collaborate-share/service-usage-metrics) — theo dõi mức sử dụng report.
9. [Power BI activity log](https://learn.microsoft.com/power-bi/enterprise/service-admin-auditing) — hoạt động và kiểm toán trong tenant.
10. [Microsoft Fabric Capacity Metrics app](https://learn.microsoft.com/fabric/enterprise/metrics-app) — theo dõi tải và sử dụng capacity.
11. [Deployment pipelines](https://learn.microsoft.com/fabric/cicd/deployment-pipelines/intro-to-deployment-pipelines) — triển khai nội dung qua các giai đoạn.
12. [Endorsement](https://learn.microsoft.com/power-bi/collaborate-share/service-endorsement-overview) — Promoted và Certified content.

**Ghi nhớ:** License trả lời ai được tạo, chia sẻ và xem; capacity trả lời workload được xử lý trên tài nguyên nào; usage cho biết nội dung có được dùng và vận hành ra sao; lifecycle xác định ai chịu trách nhiệm từ lúc yêu cầu đến khi ngừng báo cáo. Hãy ra quyết định dựa trên người dùng thực tế, entitlement của SKU, tải đo được, quyền tối thiểu và owner rõ ràng. Trước khi mua hoặc thay đổi license/capacity, luôn xác nhận điều kiện thương mại và kỹ thuật hiện hành với Microsoft và quản trị viên tenant.
