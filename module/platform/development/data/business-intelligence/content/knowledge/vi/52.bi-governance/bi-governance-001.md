# Thiết lập vai trò chủ sở hữu dữ liệu, chỉ số và báo cáo

Một chương trình BI có thể có kho dữ liệu tốt, dashboard đẹp và công cụ hiện đại nhưng vẫn gặp tranh cãi mỗi khi doanh thu giữa hai phòng ban không khớp. Finance định nghĩa doanh thu theo hóa đơn đã ghi nhận; Sales dùng giá trị đơn đã xác nhận; Operations tính đơn đã giao. Nếu không có người chịu trách nhiệm thống nhất định nghĩa và phê duyệt cách sử dụng, mỗi nhóm sẽ tiếp tục tạo một con số riêng.

Quản trị BI xác định ai có quyền quyết định về dữ liệu, ai duy trì chất lượng và metadata, ai chịu trách nhiệm về định nghĩa chỉ số, ai sở hữu báo cáo và ai vận hành nền tảng. Các vai trò này cần phối hợp nhưng không nên bị gộp thành một chức danh mơ hồ. Người quản trị nền tảng không tự động có quyền quyết định ý nghĩa KPI; người phát triển dashboard cũng không nên tự phê duyệt số liệu nghiệp vụ do mình xây dựng.

Bài học thuộc chương **Quản trị BI** của mô-đun **BUSINESS_INTELLIGENCE**. Nội dung hướng dẫn thiết kế mô hình trách nhiệm, phân quyền quyết định, sử dụng ma trận RACI, quản lý vòng đời dữ liệu/chỉ số/báo cáo và thiết lập cơ chế phối hợp giữa nghiệp vụ, BI, dữ liệu và công nghệ.

Sau khi hoàn thành, người học có thể:

1. Giải thích mục tiêu và phạm vi của quản trị BI.
2. Phân biệt Data Owner, Data Steward, Metric Owner, Report Owner và Platform Admin.
3. Xác định quyền quyết định và trách nhiệm của từng vai trò.
4. Thiết kế ma trận RACI cho các hoạt động BI thường gặp.
5. Tổ chức quy trình đề xuất, định nghĩa, phê duyệt và thay đổi KPI.
6. Thiết lập quyền sở hữu và vòng đời báo cáo từ yêu cầu tới lưu trữ.
7. Xử lý xung đột định nghĩa, chất lượng và quyền truy cập.
8. Đo hiệu quả quản trị bằng chỉ số vận hành và rà soát định kỳ.

## 1. Quản trị BI là gì?

### 1.1. Khái niệm

Quản trị BI (Business Intelligence Governance) là tập hợp nguyên tắc, vai trò, quyền quyết định, quy trình và biện pháp kiểm soát để bảo đảm dữ liệu và báo cáo được quản lý nhất quán, đáng tin cậy, an toàn và có người chịu trách nhiệm.

Quản trị BI trả lời các câu hỏi:

- Ai có quyền quyết định định nghĩa một chỉ số?
- Ai xác nhận dữ liệu nguồn phù hợp với nghiệp vụ?
- Ai chịu trách nhiệm khi dữ liệu sai hoặc dashboard ngừng cập nhật?
- Ai được phê duyệt việc chia sẻ báo cáo cho nhóm mới?
- Ai quyết định thay đổi logic KPI đang được nhiều phòng ban sử dụng?
- Ai duy trì metadata, lineage, tài liệu và quyền truy cập?
- Khi các phòng ban bất đồng, ai đưa ra quyết định cuối cùng?

Quản trị BI không chỉ là quản trị công cụ. Nó kết nối mục tiêu kinh doanh, định nghĩa dữ liệu, kiến trúc kỹ thuật, bảo mật và vận hành báo cáo.

### 1.2. Kết quả cần đạt

Một mô hình quản trị BI có hiệu quả cần giúp tổ chức:

- Dùng chung định nghĩa KPI và tránh nhiều phiên bản số liệu chính thức.
- Biết nguồn dữ liệu nào là nguồn chuẩn cho từng mục đích.
- Có người chịu trách nhiệm chất lượng và xử lý vấn đề.
- Cấp quyền đúng đối tượng, đúng mục đích và đúng thời hạn.
- Thay đổi model/report có kiểm soát và có thể truy vết.
- Tìm được báo cáo đáng tin cậy và biết cách sử dụng.
- Giảm dashboard trùng lặp, chi phí vận hành và công việc đối soát thủ công.

### 1.3. Quản trị không có nghĩa là tập trung mọi việc vào một nhóm

BI Center of Excellence (BI CoE) có thể xây dựng tiêu chuẩn, nền tảng và hướng dẫn chung. Tuy nhiên, nghiệp vụ vẫn phải chịu trách nhiệm về ý nghĩa dữ liệu và quyết định kinh doanh. Nhóm dữ liệu chịu trách nhiệm triển khai kỹ thuật và vận hành pipeline; nhóm bảo mật chịu trách nhiệm tiêu chuẩn kiểm soát; người dùng chịu trách nhiệm sử dụng đúng mục đích.

Một mô hình tốt phân quyền quyết định rõ ràng, đồng thời cho phép các nhóm thực hiện công việc trong phạm vi được giao.

## 2. Các vai trò cốt lõi

### 2.1. Data Owner — Chủ sở hữu dữ liệu

Data Owner là người đại diện nghiệp vụ chịu trách nhiệm cuối cùng về một miền dữ liệu hoặc tập dữ liệu trong phạm vi được giao.

Trách nhiệm thường gồm:

- Xác định mục đích sử dụng và phạm vi nghiệp vụ của dữ liệu.
- Phê duyệt quyền truy cập theo nhu cầu công việc.
- Xác nhận yêu cầu chất lượng và mức độ quan trọng.
- Quyết định cách xử lý vấn đề nghiệp vụ ảnh hưởng tới dữ liệu.
- Phê duyệt chia sẻ hoặc sử dụng dữ liệu cho mục đích mới theo chính sách.
- Chỉ định Data Steward và phối hợp với các nhóm liên quan.
- Xác nhận thời hạn lưu trữ và quy tắc sử dụng theo chính sách tổ chức.

Data Owner không nhất thiết là người trực tiếp viết SQL, vận hành database hoặc quản trị workspace. Họ chịu trách nhiệm về quyết định nghiệp vụ và mức sử dụng được phép.

Ví dụ: Finance Controller có thể là Data Owner của miền dữ liệu sổ cái; Sales Operations Lead có thể là Data Owner của miền dữ liệu đơn hàng.

### 2.2. Data Steward — Người quản lý dữ liệu

Data Steward làm việc hằng ngày để duy trì định nghĩa, metadata và chất lượng trong phạm vi Data Owner giao.

Trách nhiệm thường gồm:

- Duy trì data dictionary, glossary và metadata.
- Theo dõi quy tắc chất lượng dữ liệu.
- Phân tích và điều phối xử lý lỗi dữ liệu.
- Ghi nhận lineage, nguồn gốc và các thay đổi.
- Hỗ trợ người dùng hiểu đúng trường và chỉ số.
- Theo dõi trạng thái chứng nhận và rà soát tài sản.
- Chuẩn bị bằng chứng để Data Owner hoặc Metric Owner phê duyệt.

Steward có thể đề xuất thay đổi và điều phối công việc, nhưng không tự ý thay đổi định nghĩa nghiệp vụ trọng yếu nếu chưa được người có thẩm quyền phê duyệt.

### 2.3. Metric Owner — Chủ sở hữu chỉ số

Metric Owner chịu trách nhiệm về ý nghĩa nghiệp vụ và cách diễn giải một KPI hoặc metric cụ thể.

Trách nhiệm thường gồm:

- Viết định nghĩa nghiệp vụ và mục đích sử dụng.
- Xác định tử số, mẫu số, grain, phạm vi và điều kiện loại trừ.
- Thống nhất kỳ đo, timezone, đơn vị và quy tắc làm tròn.
- Xác định nguồn chuẩn và cách xử lý ngoại lệ.
- Phê duyệt thay đổi định nghĩa hoặc phiên bản KPI.
- Xác nhận chỉ số phù hợp với quyết định mà nó hỗ trợ.
- Phối hợp với Data Steward và BI Developer để kiểm tra kết quả.

Metric Owner thường thuộc bộ phận nghiệp vụ có chuyên môn về chỉ số. Ví dụ Finance Controller sở hữu định nghĩa Net Revenue cho báo cáo tài chính; Head of Sales Operations sở hữu định nghĩa Sales Pipeline Coverage cho quản trị bán hàng.

Một metric có thể được sử dụng bởi nhiều dashboard. Vì vậy, không nên để mỗi Report Owner tự định nghĩa lại cùng một KPI.

### 2.4. Report Owner — Chủ sở hữu báo cáo

Report Owner chịu trách nhiệm về mục đích, audience, nội dung và vòng đời của một report/dashboard.

Trách nhiệm thường gồm:

- Xác định câu hỏi nghiệp vụ và nhóm người dùng.
- Xác nhận KPI sử dụng đúng Metric Definition đã được duyệt.
- Duy trì mô tả, hướng dẫn, nguồn và thời điểm cập nhật.
- Thu thập phản hồi và ưu tiên yêu cầu thay đổi.
- Kiểm tra nội dung trước khi phát hành.
- Phối hợp xử lý báo cáo lỗi, cũ hoặc không còn được sử dụng.
- Thông báo khi định nghĩa hoặc nội dung report thay đổi.

Report Owner có thể là quản lý nghiệp vụ hoặc người đại diện phân tích. Họ không nhất thiết là người tạo dashboard.

### 2.5. BI Developer / Analytics Engineer

Vai trò kỹ thuật này chuyển yêu cầu nghiệp vụ thành mô hình, truy vấn, measure, report và dashboard.

Trách nhiệm thường gồm:

- Thiết kế semantic model và data model theo chuẩn.
- Viết SQL, DAX, LookML hoặc công thức bảng tính.
- Triển khai quan hệ, phép tính và filter.
- Tối ưu hiệu năng và kiểm thử hồi quy.
- Ghi lại thay đổi kỹ thuật và phụ thuộc.
- Phối hợp Data Steward xác minh chất lượng.
- Hỗ trợ triển khai theo quy trình phát hành.

Developer chịu trách nhiệm về chất lượng triển khai kỹ thuật, nhưng không tự quyết định ý nghĩa nghiệp vụ của KPI khi có tranh chấp.

### 2.6. Platform Admin — Quản trị nền tảng

Platform Admin chịu trách nhiệm vận hành và cấu hình nền tảng BI hoặc hệ thống dữ liệu.

Trách nhiệm thường gồm:

- Quản lý workspace, project, site, folder và nhóm người dùng.
- Cấu hình xác thực, vai trò và quyền nền tảng.
- Quản lý kết nối, credentials và chính sách tenant.
- Theo dõi dung lượng, hiệu năng, refresh và tính sẵn sàng.
- Quản lý backup, audit log và cấu hình vận hành.
- Hỗ trợ triển khai, phân quyền và xử lý sự cố nền tảng.

Platform Admin không tự động có quyền xem hoặc quyết định sử dụng mọi dữ liệu nghiệp vụ. Quyền kỹ thuật cần tách khỏi quyền phê duyệt mục đích truy cập.

### 2.7. Security / Privacy / Compliance

Các vai trò này xác định hoặc tư vấn yêu cầu bảo mật, quyền riêng tư và tuân thủ.

Trách nhiệm có thể gồm:

- Ban hành tiêu chuẩn phân loại và kiểm soát dữ liệu.
- Tư vấn cơ sở và mục đích xử lý dữ liệu cá nhân.
- Rà soát chia sẻ dữ liệu nhạy cảm hoặc ra bên ngoài.
- Xác định yêu cầu logging, retention, encryption và incident response.
- Tham gia đánh giá rủi ro hoặc phê duyệt ngoại lệ theo thẩm quyền.

Không thay thế Data Owner trong quyết định nghiệp vụ, cũng không thay thế Legal/Privacy trong việc diễn giải nghĩa vụ pháp lý.

### 2.8. Consumer — Người sử dụng báo cáo

Consumer là người dùng báo cáo để phân tích và ra quyết định.

Trách nhiệm thường gồm:

- Sử dụng đúng report và định nghĩa được công bố.
- Kiểm tra kỳ dữ liệu, filter và phạm vi trước khi diễn giải.
- Không tự chia sẻ hoặc xuất dữ liệu vượt quyền.
- Báo cáo số liệu bất thường và lỗi truy cập.
- Không dùng KPI ngoài mục đích đã được mô tả nếu chưa xác nhận.

Người dùng cũng có trách nhiệm phản hồi khi báo cáo không còn đáp ứng câu hỏi nghiệp vụ.

## 3. Phân biệt quyền sở hữu và quyền thực hiện

Một người có thể kiêm nhiều vai trò trong nhóm nhỏ, nhưng từng loại quyết định phải có chủ thể chịu trách nhiệm rõ.

| Vai trò | Quyết định chính | Công việc thực hiện thường ngày |
|---|---|---|
| Data Owner | Mục đích, quyền sử dụng và yêu cầu nghiệp vụ của miền dữ liệu | Phê duyệt, ưu tiên, xử lý ngoại lệ |
| Data Steward | Áp dụng tiêu chuẩn metadata và chất lượng trong miền được giao | Duy trì glossary, rule, lineage và issue |
| Metric Owner | Ý nghĩa và định nghĩa KPI | Viết đặc tả, xác nhận logic, duyệt thay đổi |
| Report Owner | Mục đích, audience và vòng đời report | Thu thập yêu cầu, review, thông báo |
| BI Developer | Cách triển khai kỹ thuật trong tiêu chuẩn đã duyệt | Model, query, measure, test, tune |
| Platform Admin | Cấu hình và vận hành nền tảng | Access, workspace, connection, monitoring |
| Security/Privacy | Tiêu chuẩn và phê duyệt kiểm soát theo thẩm quyền | Risk review, policy, incident support |
| Consumer | Không có quyền sửa định nghĩa chính thức | Sử dụng, phản hồi, báo vấn đề |

**Quy tắc quan trọng:** quyền triển khai không đồng nghĩa quyền phê duyệt. Người có thể sửa measure trong công cụ không mặc nhiên có quyền thay đổi KPI chính thức.

## 4. Thiết kế mô hình quản trị BI

### 4.1. Mô hình tập trung

Một nhóm BI CoE tập trung sở hữu phần lớn hoạt động:

- Phát triển semantic model.
- Xây dựng dashboard.
- Quản lý chuẩn kỹ thuật.
- Điều phối quyền và phát hành.
- Duy trì catalog.

Phù hợp khi tổ chức nhỏ, yêu cầu kiểm soát cao hoặc cần thống nhất nhanh. Hạn chế là nhóm BI dễ trở thành nút thắt và có thể thiếu hiểu biết chi tiết về nghiệp vụ từng domain.

### 4.2. Mô hình liên bang (federated)

Mỗi domain có Data Owner, Steward và Metric Owner riêng; BI CoE duy trì nền tảng, chuẩn kỹ thuật và cơ chế phối hợp chung.

Ví dụ:

- Finance quản lý dữ liệu tài chính và định nghĩa báo cáo ngân sách.
- Sales quản lý dữ liệu đơn hàng và pipeline.
- Operations quản lý giao hàng, tồn kho và SLA.
- BI CoE quản lý semantic standards, workspace và deployment.

Mô hình này tăng tính chủ động của domain nhưng cần quy ước chung để tránh mỗi domain xây một cách định nghĩa và bảo mật khác nhau.

### 4.3. Mô hình kết hợp

Nhiều tổ chức dùng mô hình kết hợp:

- Chính sách, nền tảng và tiêu chuẩn chung do nhóm trung tâm quản lý.
- Data Owner và Metric Owner nằm tại domain nghiệp vụ.
- Steward làm việc gần nhóm dữ liệu và nghiệp vụ.
- Developer có thể thuộc BI CoE hoặc domain team.
- Quyết định rủi ro cao được đưa lên hội đồng quản trị dữ liệu/BI.

Đây thường là điểm khởi đầu thực tế cho tổ chức có nhiều phòng ban và nhiều hệ thống dữ liệu.

### 4.4. Cấu trúc phối hợp

~~~mermaid
flowchart TD
    C["BI / Data Governance Council<br/>Chính sách, ưu tiên, tranh chấp"] --> O["Domain Data Owners<br/>Quyết định nghiệp vụ và quyền sử dụng"]
    O --> S["Data Stewards<br/>Metadata, chất lượng, lineage"]
    O --> M["Metric Owners<br/>Định nghĩa KPI"]
    M --> D["BI Developers / Analytics Engineers<br/>Model, SQL, measures, dashboards"]
    S --> D
    D --> R["Report Owners<br/>Audience, nội dung, vòng đời"]
    P["Platform Admin + Security / Privacy"] --> D
    P --> R
    R --> U["Consumers<br/>Sử dụng và phản hồi"]
~~~

Sơ đồ thể hiện quan hệ phối hợp, không phải sơ đồ cấp bậc nhân sự. Quyền quyết định cụ thể phải được ghi trong charter và RACI.

## 5. Quyền quyết định theo từng loại tài sản

### 5.1. Quyết định về dữ liệu

Data Owner quyết định mục đích, phạm vi sử dụng và audience nghiệp vụ. Data Steward duy trì metadata và quy tắc chất lượng. Data Engineering hoặc BI Developer triển khai pipeline và model. Security/Privacy tư vấn hoặc phê duyệt kiểm soát theo chính sách.

Các quyết định cần ghi nhận:

- Nguồn nào là nguồn chuẩn?
- Trường nào bắt buộc, trường nào tùy chọn?
- Quy tắc xử lý NULL, duplicate và late-arriving data?
- Ai được truy cập dữ liệu chi tiết?
- Dữ liệu được lưu trong bao lâu?
- Khi chất lượng không đạt, có được tiếp tục phát hành báo cáo không?

### 5.2. Quyết định về KPI/metric

Metric Owner chịu trách nhiệm về ý nghĩa và công thức nghiệp vụ. Data Owner xác nhận metric phù hợp với miền dữ liệu và mục đích sử dụng. BI Developer triển khai và chứng minh logic hoạt động theo đặc tả.

Một metric chính thức nên có:

- Metric ID và tên chuẩn.
- Business definition.
- Công thức tử số/mẫu số.
- Grain.
- Đơn vị và currency.
- Time basis và timezone.
- Filter/include/exclude rules.
- Source và lineage.
- Owner, steward và người phê duyệt.
- Phiên bản và ngày hiệu lực.

### 5.3. Quyết định về report/dashboard

Report Owner quyết định câu hỏi nghiệp vụ, audience, bố cục và vòng đời. Metric Owner xác nhận KPI được sử dụng đúng định nghĩa. Data Owner phê duyệt audience hoặc mục đích dữ liệu nếu có yêu cầu. Developer triển khai; Reviewer kiểm tra; Platform Admin phát hành theo quyền được giao.

### 5.4. Quyết định về nền tảng và quyền

Platform Admin quyết định cách cấu hình kỹ thuật trong phạm vi chính sách. Data Owner xác nhận nhu cầu truy cập dữ liệu nghiệp vụ. Security/Privacy tham gia khi có dữ liệu nhạy cảm, chia sẻ ngoài hoặc ngoại lệ. Người phê duyệt quyền và người thực hiện cấp quyền nên được tách khi mức rủi ro yêu cầu.

## 6. Ma trận RACI cho hoạt động BI

### 6.1. RACI là gì?

RACI phân định trách nhiệm theo bốn ký hiệu:

- **R — Responsible:** người trực tiếp thực hiện công việc.
- **A — Accountable:** người chịu trách nhiệm cuối cùng và có quyền quyết định kết quả.
- **C — Consulted:** người cần được tham vấn trước khi quyết định.
- **I — Informed:** người cần được thông báo.

Mỗi hoạt động nên có một A rõ ràng. Có thể có nhiều R hoặc C. Tránh gán nhiều A cho cùng một đầu việc vì sẽ không rõ ai đưa ra quyết định cuối.

### 6.2. RACI mẫu

Ký hiệu vai trò:

- DO: Data Owner.
- DS: Data Steward.
- MO: Metric Owner.
- RO: Report Owner.
- DEV: BI Developer/Analytics Engineer.
- PA: Platform Admin.
- SP: Security/Privacy.
- CON: Consumer.

| Hoạt động | DO | DS | MO | RO | DEV | PA | SP | CON |
|---|---|---|---|---|---|---|---|---|
| Xác định mục đích sử dụng miền dữ liệu | A | R | C | C | I | I | C | I |
| Duy trì metadata và data dictionary | A | R | C | I | C | I | C | I |
| Định nghĩa KPI nghiệp vụ | C | C | A/R | C | C | I | I | I |
| Triển khai measure trong semantic model | I | C | C | C | A/R | I | I | I |
| Phê duyệt audience dữ liệu | A | C | I | R | I | C | C | I |
| Xây dựng dashboard | I | C | C | A | R | I | C | C |
| Kiểm thử KPI và đối soát | C | R | A | C | R | I | I | I |
| Cấp quyền nền tảng | C | I | I | C | I | A/R | C | I |
| Đánh giá chia sẻ dữ liệu nhạy cảm | A | C | I | R | C | C | R | I |
| Phát hành dashboard | I | I | C | A | R | R | C | I |
| Xử lý lỗi chất lượng dữ liệu | A | R | C | I | R | I | C | I |
| Ngừng sử dụng/Archive report | I | C | C | A/R | C | R | C | I |

Đây là mẫu khởi đầu. Tổ chức cần điều chỉnh theo cơ cấu và chính sách. Ví dụ, việc cấp quyền nền tảng có thể cần Data Owner làm A cho mục đích truy cập và Platform Admin làm R cho thao tác kỹ thuật; không nên để RACI che khuất hai quyết định khác nhau này. Có thể tách thành hai hoạt động riêng nếu cần.

### 6.3. Cách kiểm tra RACI

Với mỗi dòng:

1. Có đúng một A không?
2. Có ít nhất một R không?
3. Người A có đủ thẩm quyền và hiểu kết quả cần đạt không?
4. Người R có đủ quyền và nguồn lực để thực hiện không?
5. Người C có thực sự cần tham gia trước quyết định không?
6. Người I có được thông báo ở thời điểm phù hợp không?

RACI không thay thế mô tả công việc, quy trình phê duyệt hoặc chính sách bảo mật. Nó là bản đồ trách nhiệm cho từng hoạt động cụ thể.

## 7. Quản lý vòng đời KPI

### 7.1. Đề xuất metric mới

Yêu cầu metric nên bắt đầu từ câu hỏi nghiệp vụ và quyết định cần hỗ trợ, không chỉ từ yêu cầu “thêm một cột vào dashboard”.

Đề xuất cần nêu:

- Tên dự kiến và mục đích.
- Người dùng và quyết định liên quan.
- Định nghĩa nghiệp vụ.
- Nguồn dữ liệu.
- Grain và kỳ đo.
- Cách tính, filter và ngoại lệ.
- Owner và người xác nhận.
- Mức độ quan trọng và deadline.

### 7.2. Viết đặc tả KPI

Ví dụ metric Net Sales:

| Thuộc tính | Định nghĩa mẫu |
|---|---|
| Metric ID | SALES-NET-001 |
| Tên | Net Sales |
| Owner | Sales Finance Controller |
| Business definition | Giá trị hàng bán sau chiết khấu, theo quy tắc ghi nhận đã phê duyệt |
| Công thức | Gross Sales − Discount − Returns theo chính sách ghi nhận |
| Grain | Order line |
| Time basis | Ngày ghi nhận doanh thu |
| Currency | VND sau quy đổi theo chính sách tỷ giá |
| Exclusions | Đơn thử nghiệm; trạng thái chưa đủ điều kiện ghi nhận |
| Source | Curated Sales Fact |
| Refresh | Hằng ngày |
| Effective date | Ngày bắt đầu áp dụng định nghĩa |
| Version | 1.0 |

Đây chỉ là ví dụ. Công thức thực tế phải do Metric Owner và Finance/Data Owner xác nhận; không tự suy ra quy tắc kế toán từ tên Net Sales.

### 7.3. Review và phê duyệt

Trước khi metric được chứng nhận:

1. Metric Owner xác nhận định nghĩa.
2. Data Owner xác nhận nguồn và phạm vi sử dụng.
3. Data Steward kiểm tra metadata và khả năng truy vết.
4. BI Developer triển khai phép tính.
5. Reviewer đối chiếu với dữ liệu kiểm soát hoặc ví dụ chuẩn.
6. Metric được ghi vào glossary/catalog với version và effective date.

Nếu metric ảnh hưởng báo cáo tài chính, tuân thủ hoặc cam kết bên ngoài, cần thêm cấp phê duyệt theo quy trình tổ chức.

### 7.4. Thay đổi metric

Không sửa định nghĩa KPI âm thầm. Mọi thay đổi quan trọng cần ghi:

- Lý do thay đổi.
- Định nghĩa cũ và mới.
- Báo cáo/model bị ảnh hưởng.
- Ngày hiệu lực.
- Có cần tính lại lịch sử hay không.
- Tác động tới mục tiêu, SLA hoặc báo cáo đã công bố.
- Người phê duyệt và người nhận thông báo.

Nếu định nghĩa mới không tương thích với lịch sử, cân nhắc version metric hoặc hiển thị điểm chuyển tiếp rõ ràng.

## 8. Quản lý vòng đời report và dashboard

### 8.1. Tiếp nhận yêu cầu

Report Owner xác định:

- Câu hỏi cần trả lời.
- Audience và vai trò người dùng.
- KPI/metric đã được duyệt.
- Nguồn và grain.
- Bộ lọc và mức chi tiết.
- Tần suất cập nhật và SLA.
- Mức nhạy cảm và quyền export.
- Tiêu chí nghiệm thu.

### 8.2. Phát triển và kiểm thử

BI Developer triển khai theo chuẩn model, naming, version control và môi trường. Data Steward hỗ trợ kiểm tra nguồn và metadata. Metric Owner xác nhận phép tính. Report Owner xác nhận report trả lời đúng câu hỏi.

Kiểm thử cần gồm:

- Đối soát tổng và mẫu dữ liệu.
- Filter, timezone và drill-through.
- RLS/OLS và quyền export.
- Hiệu năng và refresh.
- Tính tương thích với dashboard hoặc report phụ thuộc.

### 8.3. Phê duyệt và phát hành

Trước khi phát hành, xác nhận:

- Nội dung và KPI đã được duyệt.
- Audience đã được phê duyệt.
- Quyền truy cập đã kiểm tra.
- Owner, nguồn, refresh và mô tả có đầy đủ.
- Có canonical link và trạng thái chính thức.
- Có kế hoạch hỗ trợ khi refresh hoặc truy vấn lỗi.

Report Owner chịu trách nhiệm nội dung và audience trong phạm vi được giao; Platform Admin/Developer thực hiện triển khai kỹ thuật theo quy trình.

### 8.4. Rà soát và nghỉ hưu

Định kỳ kiểm tra:

- Report còn được sử dụng không?
- KPI có thay đổi định nghĩa không?
- Nguồn có còn hoạt động?
- Owner còn chịu trách nhiệm?
- Quyền có còn phù hợp?
- Có report chuẩn mới thay thế không?

Khi archive, xác định người dùng phụ thuộc, tài sản downstream, yêu cầu lưu trữ và cách thông báo. Không xóa dashboard chỉ vì số lượt xem thấp nếu nó phục vụ một quy trình kiểm soát quan trọng theo kỳ.

## 9. Quy trình xử lý vấn đề và tranh chấp

### 9.1. Tranh chấp định nghĩa KPI

Ví dụ Sales và Finance có hai con số Net Sales khác nhau.

Quy trình:

1. Ghi nhận hai định nghĩa và mục đích sử dụng.
2. So sánh grain, ngày ghi nhận, trạng thái, chiết khấu, hoàn trả và currency.
3. Xác định KPI phục vụ báo cáo nào và quyết định nào.
4. Metric Owner và Data Owner liên quan cùng đánh giá.
5. Nếu là hai khái niệm nghiệp vụ khác nhau, tạo hai metric có tên và định nghĩa riêng.
6. Nếu cùng một metric nhưng khác cách triển khai, thống nhất một định nghĩa chuẩn.
7. Cập nhật glossary, semantic model và report.
8. Thông báo ngày hiệu lực và báo cáo bị ảnh hưởng.

Không ép hai con số thành một nếu chúng đo hai khái niệm khác nhau. Mục tiêu là làm rõ và đặt tên chính xác, không phải tạo sự đồng nhất giả.

### 9.2. Vấn đề chất lượng dữ liệu

Khi phát hiện số liệu thiếu hoặc trùng:

- Consumer/Report Owner ghi nhận triệu chứng và phạm vi.
- Data Steward phân tích rule, batch và lineage.
- Data Owner quyết định mức ảnh hưởng nghiệp vụ và có tiếp tục sử dụng báo cáo không.
- Data Engineering/BI Developer sửa pipeline hoặc model.
- Metric Owner xác nhận KPI sau sửa.
- Người có trách nhiệm đóng issue sau khi có bằng chứng đối soát.

### 9.3. Vấn đề quyền truy cập

Khi người dùng yêu cầu quyền:

1. Xác định report, dataset và trường cần truy cập.
2. Xác định mục đích và thời hạn.
3. Data Owner hoặc người được ủy quyền phê duyệt quyền dữ liệu.
4. Security/Privacy xem xét nếu dữ liệu nhạy cảm hoặc ngoại lệ.
5. Platform Admin cấp quyền nền tảng.
6. Người yêu cầu kiểm tra bằng tài khoản thực tế.
7. Ghi nhận thời điểm hết hạn hoặc lịch rà soát.

Không cấp quyền chỉ vì người yêu cầu là quản lý hoặc đã có quyền xem một dashboard khác.

### 9.4. Cơ chế escalation

Đưa vấn đề lên BI/Data Governance Council khi:

- Hai domain không thống nhất nguồn chuẩn.
- KPI ảnh hưởng nhiều phòng ban hoặc báo cáo chính thức.
- Có ngoại lệ bảo mật hoặc chia sẻ dữ liệu mới.
- Không xác định được owner có thẩm quyền.
- Vấn đề chất lượng lặp lại hoặc ảnh hưởng SLA.
- Thay đổi gây tác động lớn tới báo cáo đang vận hành.

Hội đồng không cần giải quyết mọi lỗi kỹ thuật nhỏ. Chỉ escalation khi cần quyết định liên domain, thay đổi chính sách hoặc ưu tiên nguồn lực.

## 10. BI/Data Governance Council và nhịp vận hành

### 10.1. Thành phần

Một hội đồng phù hợp có thể gồm:

- Đại diện lãnh đạo nghiệp vụ.
- Domain Data Owners.
- BI/Data Governance Lead.
- Data Steward đại diện domain.
- Metric Owner cho KPI trọng yếu.
- Platform/Data Engineering.
- Security/Privacy/Compliance khi cần.

Không cần tất cả thành viên tham gia mọi phiên họp. Có thể mời theo chủ đề và quyền quyết định.

### 10.2. Charter của hội đồng

Charter nên xác định:

- Mục tiêu và phạm vi.
- Quyền quyết định.
- Thành viên chính và đại biểu.
- Tần suất họp.
- Cách gửi đề xuất và tài liệu trước họp.
- Quy tắc biểu quyết hoặc người quyết định cuối.
- Cách ghi biên bản và theo dõi action.
- Cách xử lý xung đột lợi ích.
- Cơ chế escalation lên cấp lãnh đạo.

### 10.3. Nhịp vận hành gợi ý

| Nhịp | Hoạt động | Chủ trì |
|---|---|---|
| Hằng ngày | Theo dõi refresh, lỗi pipeline, issue dữ liệu trọng yếu | Data/BI Operations |
| Hằng tuần | Rà soát yêu cầu KPI/report và issue đang mở | BI Lead / Stewards |
| Hằng tháng | Rà soát KPI, chất lượng, quyền và thay đổi liên domain | Governance Council hoặc nhóm đại diện |
| Hằng quý | Rà soát owner, catalog, tài sản trùng, quyền và chính sách | Data Owners / Governance Lead |
| Khi có sự cố | Incident review, quyết định phạm vi và hành động | Incident Lead / Security / Data Owner |

Tần suất cần điều chỉnh theo quy mô và mức độ rủi ro. Không tạo cuộc họp chỉ để báo cáo trạng thái nếu dashboard vận hành có thể cung cấp thông tin đó.

## 11. Tài liệu và hồ sơ quản trị cần duy trì

Một chương trình BI cần các hồ sơ tối thiểu:

| Hồ sơ | Nội dung | Owner thường gặp |
|---|---|---|
| Governance Charter | Phạm vi, nguyên tắc, quyền quyết định | BI/Data Governance Lead |
| Role Register | Danh sách vai trò, người thay thế và domain | Governance Lead |
| Data Catalog | Tài sản, nguồn, owner, sensitivity, lineage | Data Steward |
| Business Glossary | Thuật ngữ và định nghĩa nghiệp vụ | Data Steward / Domain Owner |
| Metric Registry | KPI, công thức, grain, version, effective date | Metric Owner |
| Data Quality Rules | Quy tắc, ngưỡng, kết quả và issue | Data Steward |
| Report Catalog | Report owner, audience, refresh, status, link | Report Owner |
| Access Register | Ai được cấp quyền, mục đích, thời hạn và approver | Data Owner / Platform Admin |
| Change Log | Thay đổi, lý do, tác động và phê duyệt | Developer / Owner |
| Issue Register | Vấn đề, severity, owner, resolution | Data Steward / BI Operations |
| Certification Evidence | Kiểm tra KPI, quyền, refresh và sign-off | Reviewer / Report Owner |

Tài liệu nên có một vị trí chuẩn và đường dẫn ổn định. Tránh nhiều bản sao không rõ bản nào là mới nhất.

## 12. Đo hiệu quả quản trị BI

### 12.1. Chỉ số về ownership

- Tỷ lệ dataset quan trọng có Data Owner.
- Tỷ lệ KPI chính thức có Metric Owner.
- Tỷ lệ dashboard Production có Report Owner.
- Tỷ lệ owner đã xác nhận vai trò trong kỳ rà soát.
- Số tài sản không có owner hoặc owner không còn hoạt động.

### 12.2. Chỉ số về chất lượng và định nghĩa

- Tỷ lệ KPI trọng yếu có định nghĩa chuẩn.
- Số trường hợp cùng tên KPI nhưng công thức khác nhau.
- Tỷ lệ data quality rule đạt ngưỡng.
- Số issue chất lượng quá hạn.
- Thời gian trung bình từ phát hiện đến khắc phục.
- Tỷ lệ dashboard đã đối soát trước phát hành.

### 12.3. Chỉ số về quyền và vòng đời

- Tỷ lệ quyền truy cập được rà soát đúng hạn.
- Số quyền ngoại lệ hoặc chia sẻ ngoài còn hiệu lực.
- Tỷ lệ report được rà soát owner/refresh.
- Số dashboard trùng lặp hoặc không còn sử dụng.
- Tỷ lệ tài sản có metadata đầy đủ.
- Tỷ lệ yêu cầu truy cập được xử lý trong SLA.

### 12.4. Đo kết quả thay vì chỉ đo số lượng tài liệu

Có nhiều policy hoặc nhiều dashboard không đồng nghĩa quản trị tốt. Cần xem liệu người dùng có tìm đúng KPI, có hiểu đúng định nghĩa, số liệu có được tin cậy và issue có được xử lý đúng hạn hay không.

Đặt baseline, mục tiêu và người chịu trách nhiệm cho từng chỉ số. Tránh dùng một tỷ lệ tổng hợp che giấu nhóm rủi ro cao.

## 13. Mẫu charter và hồ sơ vai trò

### 13.1. Mẫu mô tả vai trò

~~~yaml
role_id: METRIC_OWNER_SALES_NET
role_name: Metric Owner - Net Sales
domain: Sales
scope:
  - metric: SALES-NET-001
responsibilities:
  - approve_business_definition
  - approve_metric_change
  - confirm_business_reconciliation
decision_rights:
  - business_formula
  - inclusion_exclusion_rules
consulted:
  - Data Owner
  - Data Steward
  - BI Developer
accountable_for:
  - metric_semantic_correctness
backup_owner: Sales Finance Delegate
review_cycle: quarterly
~~~

Đây là mẫu minh họa. Có thể lưu trong catalog, governance register hoặc hệ thống quản lý nội bộ. Không đưa thông tin cá nhân hoặc phân quyền thật vào tài liệu mẫu dùng công khai.

### 13.2. Mẫu hồ sơ quyết định KPI

~~~text
Decision ID: GOV-METRIC-2026-014
Metric: SALES-NET-001 — Net Sales
Request: Điều chỉnh cách ghi nhận hoàn trả
Current definition: Gross Sales - Discount
Proposed definition: Gross Sales - Discount - Recognized Returns
Business impact: Lịch sử doanh thu và dashboard Sales thay đổi
Metric Owner: Sales Finance Controller
Data Owner: Sales Data Owner
Consulted: Finance, Data Steward, BI Developer
Approval: Pending / Approved / Rejected
Effective date: YYYY-MM-DD
Historical restatement: Required / Not required
Affected reports: Sales Executive, Regional Sales
Communication owner: Report Owner
~~~

Mẫu này giúp quyết định có thể truy vết. Nếu yêu cầu ảnh hưởng báo cáo tài chính, thêm approver theo quy trình Finance/Compliance.

### 13.3. Mẫu charter ngắn

Một charter tối thiểu nên có:

- Tên domain và phạm vi dữ liệu.
- Data Owner và người thay thế.
- Data Steward.
- Metric Owners của KPI trọng yếu.
- Report Owners của tài sản chính thức.
- Platform Admin và đầu mối Security/Privacy.
- Quyền quyết định và giới hạn thẩm quyền.
- RACI cho hoạt động chính.
- Quy trình issue, escalation và thay đổi.
- Nhịp review và chỉ số quản trị.

## 14. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không ai nhận trách nhiệm khi số liệu sai | Owner không được chỉ định hoặc trách nhiệm mơ hồ | Gán Data Owner, Metric Owner, Report Owner và Steward theo phạm vi |
| Developer tự thay đổi KPI | Nhầm quyền triển khai với quyền quyết định nghiệp vụ | Yêu cầu Metric Owner phê duyệt và lưu version |
| Một KPI có nhiều con số chính thức | Không có registry hoặc các định nghĩa khác nhau dùng chung tên | Chuẩn hóa glossary; tách metric nếu thực sự khác ý nghĩa |
| Data Steward bị giao quyền quyết định mọi thứ | Nhầm vai trò duy trì với vai trò chịu trách nhiệm cuối | Xác định quyền của Data Owner và Metric Owner |
| Platform Admin tự duyệt truy cập dữ liệu | Gộp quyền kỹ thuật với quyền nghiệp vụ | Tách phê duyệt mục đích khỏi thao tác cấp quyền |
| Dashboard không có người bảo trì | Chỉ có developer, không có Report Owner | Gán owner nghiệp vụ và người thay thế |
| RACI có nhiều A | Không rõ người quyết định cuối | Tách hoạt động hoặc chọn một A cho mỗi đầu việc |
| Hội đồng họp quá nhiều nhưng không quyết định | Không có charter, agenda và decision log | Chỉ đưa vấn đề cần quyết định lên hội đồng |
| Thay đổi KPI không thông báo | Không có change process và effective date | Dùng version, impact analysis và communication plan |
| Quyền cũ không được thu hồi | Không có access review và owner | Lập lịch rà soát và expiry cho quyền ngoại lệ |
| Tài liệu quản trị lỗi thời | Không có steward và review cycle | Gán owner cho từng hồ sơ và theo dõi ngày review |

## 15. Checklist thiết lập quản trị BI

### 15.1. Vai trò và thẩm quyền

- [ ] Mỗi domain dữ liệu có Data Owner.
- [ ] Có Data Steward cho metadata và chất lượng.
- [ ] KPI trọng yếu có Metric Owner.
- [ ] Dashboard Production có Report Owner.
- [ ] BI Developer và Platform Admin có phạm vi quyền rõ.
- [ ] Security/Privacy/Compliance được tham gia đúng trường hợp.
- [ ] Có người thay thế khi owner vắng mặt hoặc rời tổ chức.

### 15.2. Quyết định và quy trình

- [ ] Có Governance Charter.
- [ ] Có RACI cho hoạt động chính.
- [ ] Mỗi hoạt động có một A rõ ràng.
- [ ] Có quy trình đề xuất và duyệt KPI.
- [ ] Có quy trình thay đổi report/model và đánh giá ảnh hưởng.
- [ ] Có quy trình cấp quyền, rà soát và thu hồi.
- [ ] Có quy trình issue và escalation.
- [ ] Có decision log và change log.

### 15.3. Vận hành và đo lường

- [ ] Data Catalog, Metric Registry và Report Catalog có owner.
- [ ] KPI có định nghĩa, grain, source và effective date.
- [ ] Dashboard có audience, refresh và trạng thái.
- [ ] Có kiểm tra chất lượng và đối soát trước phát hành.
- [ ] Có lịch review ownership, quyền và nội dung.
- [ ] Có chỉ số đo hiệu quả quản trị và người chịu trách nhiệm.

## 16. Bài tập thực hành

Một doanh nghiệp bán lẻ có ba domain: Sales, Finance và Operations. Họ đang dùng nhiều dashboard với các vấn đề:

- Sales và Finance định nghĩa Net Sales khác nhau.
- Dashboard Sales Executive không có người chịu trách nhiệm nội dung.
- BI Developer tự sửa measure khi nhận yêu cầu qua chat.
- Platform Admin cấp quyền xem dữ liệu khách hàng theo yêu cầu miệng.
- Data dictionary không được cập nhật.
- Khi refresh lỗi, các nhóm không biết ai phải xử lý.
- Lãnh đạo muốn lập một BI/Data Governance Council.

### Bài 1 — Chỉ định vai trò

Đề xuất Data Owner, Data Steward, Metric Owner, Report Owner, BI Developer, Platform Admin và Security/Privacy cho ba domain. Giải thích vai trò nào có thể kiêm nhiệm ở nhóm nhỏ.

### Bài 2 — Giải quyết tranh chấp Net Sales

Sales và Finance có hai định nghĩa Net Sales. Hãy liệt kê dữ kiện cần so sánh và trình tự để quyết định nên thống nhất một KPI hay duy trì hai metric khác nhau.

### Bài 3 — Lập RACI

Tạo RACI cho các hoạt động: định nghĩa KPI, triển khai measure, phê duyệt audience, cấp quyền nền tảng, kiểm thử số liệu, phát hành dashboard và xử lý lỗi refresh. Mỗi hoạt động phải có một A.

### Bài 4 — Xử lý yêu cầu cấp quyền

Một Sales Manager muốn xem doanh thu từng khách hàng. Mô tả quy trình từ yêu cầu tới cấp quyền, bao gồm Data Owner, Security/Privacy và Platform Admin.

### Bài 5 — Quản lý thay đổi KPI

Metric Owner yêu cầu trừ thêm hoàn trả vào Net Sales. Nêu thông tin cần ghi nhận, các dashboard bị ảnh hưởng, kiểm tra hồi quy và cách thông báo ngày hiệu lực.

### Bài 6 — Xây dựng council

Đề xuất thành viên, charter, quyền quyết định, tần suất họp và loại vấn đề cần escalation lên BI/Data Governance Council.

### Bài 7 — Thiết lập chỉ số quản trị

Chọn ít nhất sáu KPI để đo mức trưởng thành quản trị BI. Với mỗi KPI, nêu công thức, owner và tần suất đo.

### Bài 8 — Lập kế hoạch 90 ngày

Đề xuất kế hoạch 90 ngày để đưa quản trị BI vào vận hành: gán owner, tạo metric registry, chuẩn hóa report catalog, triển khai RACI, thiết lập issue process và tổ chức review đầu tiên.

## 17. Gợi ý tự đối chiếu

### Bài 1

Một phương án:

- Sales Data Owner: Sales Operations Lead.
- Finance Data Owner: Finance Controller.
- Operations Data Owner: Operations Director.
- Data Steward: đại diện dữ liệu của từng domain.
- Metric Owner: Finance Controller cho Net Sales dùng trong báo cáo tài chính; Sales Analytics Lead cho pipeline và KPI bán hàng.
- Report Owner: quản lý nghiệp vụ chịu trách nhiệm dashboard.
- BI Developer: nhóm BI/Analytics Engineering.
- Platform Admin: nhóm IT/BI Platform.
- Security/Privacy: đầu mối kiểm soát bảo mật và quyền riêng tư.

Ở nhóm nhỏ, Data Owner có thể kiêm Metric Owner nếu đủ chuyên môn và thẩm quyền. Report Owner có thể kiêm Data Steward cho một số tài sản ít phức tạp, nhưng cần tránh để developer tự phê duyệt thay đổi nghiệp vụ của mình.

### Bài 2

So sánh:

- Grain: order, order line hay invoice line.
- Thời điểm ghi nhận: order date, delivery date hay accounting date.
- Trạng thái được tính.
- Chiết khấu, hoàn trả, hủy và điều chỉnh.
- Thuế, phí và currency conversion.
- Kỳ báo cáo và timezone.
- Nguồn chuẩn và mục đích KPI.

Nếu hai định nghĩa đo hai mục đích khác nhau, tạo hai metric có tên rõ, ví dụ Sales Net Value và Accounting Net Revenue. Nếu cùng một mục đích nhưng khác logic do triển khai, Metric Owner thống nhất một định nghĩa chuẩn và chuyển đổi có version/effective date.

### Bài 3

Một RACI tham khảo:

| Hoạt động | DO | DS | MO | RO | DEV | PA | SP |
|---|---|---|---|---|---|---|---|
| Định nghĩa KPI | C | C | A/R | C | C | I | I |
| Triển khai measure | I | C | A | C | R | I | I |
| Phê duyệt audience | A | C | I | R | I | C | C |
| Cấp quyền nền tảng | C | I | I | C | I | A/R | C |
| Kiểm thử số liệu | C | R | A | C | R | I | I |
| Phát hành dashboard | I | I | C | A | R | R | C |
| Xử lý lỗi refresh | I | C | I | C | R | A | I |

Với lỗi refresh, có thể tách thành lỗi nền tảng và lỗi pipeline: Platform Admin là A cho incident nền tảng; Data Engineering là A cho pipeline nếu tổ chức phân công riêng. Không dùng một dòng RACI chung cho hai loại nguyên nhân nếu quyền xử lý khác nhau.

### Bài 4

1. Ghi report, dataset, trường khách hàng, mục đích, thời hạn và phạm vi khu vực.
2. Data Owner xác nhận Sales Manager có nhu cầu hợp lệ và được phép xem chi tiết.
3. Security/Privacy đánh giá nếu dữ liệu cá nhân hoặc chia sẻ vượt phạm vi thông thường.
4. Xác định RLS/OLS, masking và export policy.
5. Platform Admin cấp quyền nền tảng theo phê duyệt.
6. Người dùng kiểm tra bằng tài khoản thật; owner xác nhận phạm vi dữ liệu.
7. Ghi ngày review hoặc expiry cho quyền ngoại lệ.

### Bài 5

Ghi metric ID, định nghĩa cũ/mới, công thức, lý do, nguồn hoàn trả, grain, effective date, có restate lịch sử không và người phê duyệt. Xác định semantic model, dashboard, workbook và báo cáo downstream phụ thuộc Net Sales. Chạy đối soát trước/sau, kiểm tra kỳ cũ, filter và tổng theo domain. Report Owner thông báo thay đổi và ngày áp dụng cho audience.

### Bài 6

Thành viên gồm lãnh đạo nghiệp vụ, Data Owners, BI/Data Governance Lead, Data Stewards, Metric Owners, Data/Platform Engineering và Security/Privacy khi cần. Charter xác định phạm vi, quyền quyết định, quy tắc họp, cách chuẩn bị đề xuất, biên bản và escalation. Họp hằng tháng cho chính sách/KPI liên domain; issue vận hành theo dõi hằng ngày hoặc hằng tuần. Chỉ escalation vấn đề cần quyết định liên domain, ngoại lệ chính sách hoặc ưu tiên nguồn lực.

### Bài 7

Ví dụ KPI quản trị:

| KPI | Công thức | Owner | Tần suất |
|---|---|---|---|
| Dataset có Data Owner | Dataset trọng yếu có owner / Tổng dataset trọng yếu | Governance Lead | Hằng quý |
| KPI có Metric Owner | KPI chính thức có owner / Tổng KPI chính thức | Metric Governance Lead | Hằng tháng |
| Report có Owner | Dashboard Production có owner / Tổng dashboard Production | BI Lead | Hằng tháng |
| Metadata đầy đủ | Tài sản đạt trường metadata bắt buộc / Tổng tài sản Production | Data Steward Lead | Hằng tháng |
| Quyền được review đúng hạn | Quyền đã review / Tổng quyền đến hạn review | Platform/Security | Hằng quý |
| Issue chất lượng quá SLA | Issue quá hạn / Tổng issue đang mở | Data Quality Lead | Hằng tuần |
| KPI được đối soát trước phát hành | KPI/report có bằng chứng kiểm tra / Tổng KPI/report mới | Metric Owner / BI QA | Mỗi lần phát hành |

Mỗi KPI cần định nghĩa mẫu số và phạm vi rõ để tránh thay đổi cách tính giữa các kỳ.

### Bài 8

Một kế hoạch tham khảo:

- Ngày 1–15: lập danh mục domain, dataset, KPI và dashboard trọng yếu; xác định Data Owners và Report Owners.
- Ngày 16–30: bổ nhiệm Data Stewards và Metric Owners; phê duyệt charter, quyền quyết định và RACI.
- Ngày 31–45: tạo Metric Registry, Data Catalog và Report Catalog cho tài sản ưu tiên; chuẩn hóa metadata bắt buộc.
- Ngày 46–60: triển khai quy trình yêu cầu KPI, cấp quyền, thay đổi report và issue chất lượng; chọn một domain thí điểm.
- Ngày 61–75: kiểm tra ownership, KPI, quyền và đối soát; đào tạo người dùng và developer.
- Ngày 76–90: tổ chức governance review đầu tiên, xem KPI quản trị, xử lý khoảng trống và mở rộng sang domain tiếp theo.

Không cần hoàn thiện toàn bộ catalog trong 90 ngày. Ưu tiên dữ liệu nhạy cảm, KPI quan trọng và dashboard được dùng để ra quyết định.

**Ghi nhớ:** Data Owner chịu trách nhiệm về miền dữ liệu và quyền sử dụng; Data Steward duy trì metadata và chất lượng; Metric Owner quyết định định nghĩa KPI; Report Owner chịu trách nhiệm nội dung và vòng đời báo cáo; BI Developer triển khai kỹ thuật; Platform Admin vận hành nền tảng. Ghi rõ quyền quyết định bằng RACI, lưu các quyết định và thay đổi, rồi rà soát ownership định kỳ để báo cáo có người chịu trách nhiệm từ nguồn tới người dùng.

