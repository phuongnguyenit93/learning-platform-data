# Tổ chức BI tự phục vụ trong phạm vi được kiểm soát

## Mục tiêu bài học

BI tự phục vụ (self-service BI) giúp bộ phận kinh doanh tự khám phá dữ liệu, xây dựng phân tích và trả lời câu hỏi vận hành mà không phải chờ đội dữ liệu tạo mọi báo cáo. Tuy nhiên, nếu mỗi nhóm tự kết nối nguồn, định nghĩa KPI, sao chép bảng tính và chia sẻ dashboard theo cách riêng, tổ chức có thể tạo ra nhiều con số khác nhau cho cùng một chỉ tiêu, mở rộng quyền truy cập quá mức và khó xác định ai chịu trách nhiệm khi dữ liệu sai.

Mô hình BI tự phục vụ cần cân bằng quyền chủ động của người dùng với các tiêu chuẩn dùng chung. Đội dữ liệu quản trị nền tảng, dữ liệu chuẩn, semantic layer, bảo mật và vòng đời phát hành. Các domain team hiểu nghiệp vụ, sở hữu định nghĩa chỉ số và xác nhận chất lượng. Người dùng nghiệp vụ được quyền khám phá và tạo phân tích trong phạm vi được cấp.

Bài học này hướng dẫn **tổ chức BI tự phục vụ trong phạm vi được kiểm soát**. Bạn sẽ thiết kế mô hình vận hành, phân vai trò và quyền sở hữu, phân tầng dữ liệu và báo cáo, quản lý metric, tạo quy trình yêu cầu truy cập và chứng nhận, thiết lập workspace, đào tạo người dùng, giám sát mức độ sử dụng và xử lý ngoại lệ.

Sau bài học, bạn có thể:

- Giải thích lợi ích và rủi ro của self-service BI.
- Phân biệt dữ liệu được chứng nhận, dữ liệu được tuyển chọn và vùng thử nghiệm.
- Xác định vai trò của BI platform team, data owner, steward, analyst, report owner và viewer.
- Xây dựng ma trận trách nhiệm và quyền quyết định.
- Thiết kế quy trình yêu cầu truy cập, tạo dataset và phát hành báo cáo.
- Chuẩn hóa KPI, business glossary, semantic model và certified data source.
- Quản lý workspace theo môi trường và mức độ tin cậy.
- Đặt tiêu chí chứng nhận cho dataset và dashboard.
- Thiết lập kiểm soát chất lượng, freshness, bảo mật và lineage.
- Đào tạo người dùng để tự phục vụ đúng cách.
- Theo dõi adoption, usage, chất lượng và chi phí.
- Quản lý thay đổi, ngoại lệ và vòng đời ngừng sử dụng tài sản BI.

Bài thuộc chương **Quản trị BI** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Tình huống minh họa:** Sales, Marketing và Finance đều cần phân tích doanh thu. Sales muốn tự tạo dashboard theo khu vực; Marketing cần phân tích theo chiến dịch; Finance cần số liệu đối soát. Tổ chức muốn các nhóm tự khám phá dữ liệu nhưng phải dùng định nghĩa doanh thu đã thống nhất, truy cập đúng phạm vi và biết báo cáo nào đủ tin cậy để dùng trong cuộc họp điều hành.

## 1. Self-service BI và ranh giới quản trị

### 1.1. Self-service BI là gì?

Self-service BI là cách tổ chức cho phép người dùng nghiệp vụ tự truy cập dữ liệu được phê duyệt, khám phá, lọc, trực quan hóa và tạo báo cáo mà không cần đội BI thực hiện từng thao tác thay họ.

Self-service có thể gồm:

- Dùng dashboard đã được phát hành.
- Khám phá dữ liệu trong semantic model hoặc Explore được quản trị.
- Tạo báo cáo cá nhân hoặc báo cáo nhóm.
- Kết hợp dataset được phê duyệt trong phạm vi cho phép.
- Xuất dữ liệu theo chính sách.
- Chia sẻ insight với đúng nhóm người nhận.

Self-service không có nghĩa mọi người được tự do truy cập mọi bảng, tạo KPI mới rồi công bố như số liệu chính thức.

### 1.2. Ba vùng hoạt động

Một mô hình thực tế có thể chia tài sản BI thành ba vùng:

| Vùng | Mục đích | Quyền và kỳ vọng |
|---|---|---|
| Certified / Governed | Báo cáo và dataset dùng cho quyết định chính thức | Có owner, định nghĩa chuẩn, kiểm thử, bảo mật, SLA và quy trình thay đổi |
| Curated / Team | Phân tích do domain team tuyển chọn, có thể dùng trong phạm vi nhóm | Có nguồn rõ, mô tả, owner và kiểm tra phù hợp với rủi ro |
| Sandbox / Personal | Khám phá, thử giả thuyết, tạo bản nháp | Có giới hạn truy cập, không mặc định là số liệu chính thức, có thời hạn lưu |

Tên gọi và tính năng hỗ trợ các vùng này khác nhau theo nền tảng. Có thể triển khai bằng workspace, folder, project, catalog tag, permission group hoặc quy ước quản trị.

### 1.3. Ranh giới giữa tự phục vụ và quản trị

Người dùng có thể tự chọn biểu đồ, bộ lọc và góc phân tích trong phạm vi dataset được cấp. Những thay đổi có thể ảnh hưởng định nghĩa KPI, bảo mật, dữ liệu nguồn hoặc báo cáo điều hành cần owner và quy trình review.

Ví dụ:

- Tạo biểu đồ doanh thu theo tháng từ certified model: thường thuộc self-service.
- Đổi định nghĩa doanh thu thuần: cần data owner và finance owner phê duyệt.
- Kết hợp dữ liệu khách hàng định danh với dữ liệu marketing: cần kiểm tra mục đích và quyền truy cập.
- Phát hành dashboard dùng trong họp điều hành: cần quy trình kiểm thử và certification.

## 2. Nguyên tắc thiết kế mô hình vận hành

### 2.1. Một định nghĩa, nhiều cách phân tích

KPI chuẩn cần được định nghĩa và quản lý tập trung. Người dùng có thể phân tích cùng KPI theo nhiều chiều nhưng không tự ý thay đổi công thức nền.

Ví dụ, Net Revenue có một định nghĩa chuẩn về doanh thu sau giảm giá, hoàn tiền và điều chỉnh. Sales có thể xem theo Region, Marketing theo Campaign, Finance theo Accounting Period. Ba góc nhìn dùng cùng metric definition.

### 2.2. Phân quyền theo vai trò và mục đích

Quyền cần dựa trên công việc thực tế và mục đích sử dụng:

- Viewer xem báo cáo được chia sẻ.
- Analyst khám phá dataset đã được cấp.
- Creator tạo báo cáo trong workspace cho phép.
- Data steward quản lý mô tả, chất lượng và định nghĩa.
- Data owner chịu trách nhiệm nghiệp vụ và phê duyệt truy cập.
- Platform administrator vận hành nền tảng và quyền kỹ thuật.

Không cấp quyền quản trị chỉ vì người dùng cần tạo chart.

### 2.3. Ưu tiên tài sản dùng chung

Khi nhiều nhóm cần cùng dữ liệu hoặc metric, ưu tiên curated dataset, semantic model hoặc certified data source có owner. Điều này giảm việc sao chép logic và tạo nhiều phiên bản KPI.

### 2.4. Phân tầng theo mức độ rủi ro

Mức kiểm soát phải tương xứng với tác động:

- Phân tích cá nhân từ dữ liệu tổng hợp có thể dùng quy trình nhẹ.
- Dashboard team dùng dữ liệu vận hành cần owner, mô tả và kiểm tra chất lượng.
- Báo cáo tài chính, nhân sự, dữ liệu cá nhân hoặc chỉ tiêu điều hành cần review chặt hơn, quyền hạn rõ và audit.

Không áp dụng cùng một quy trình phê duyệt nặng cho mọi chart cá nhân; cũng không phát hành báo cáo quan trọng theo cách không có kiểm soát.

## 3. Vai trò và quyền sở hữu

### 3.1. BI Platform Team

Chịu trách nhiệm:

- Vận hành nền tảng BI và các kết nối dùng chung.
- Quản lý workspace, nhóm quyền và tiêu chuẩn kỹ thuật.
- Cung cấp semantic layer, catalog và mẫu báo cáo.
- Quản lý triển khai, backup, monitoring và hỗ trợ nền tảng.
- Thiết lập guardrails về bảo mật, hiệu năng và chi phí.

Platform team không tự quyết định ý nghĩa nghiệp vụ của mọi KPI. Domain owner cần xác nhận logic nghiệp vụ.

### 3.2. Data Owner

Data owner chịu trách nhiệm cuối cùng về dữ liệu thuộc domain:

- Xác định mục đích sử dụng được phép.
- Phê duyệt truy cập theo chính sách.
- Xác nhận định nghĩa dữ liệu và KPI quan trọng.
- Chấp nhận rủi ro chất lượng trong phạm vi domain.
- Chỉ định steward và owner vận hành.

### 3.3. Data Steward

Data steward duy trì business glossary, metadata, phân loại dữ liệu, quy tắc chất lượng và lineage. Steward phối hợp với analyst để giải thích trường dữ liệu và điều tra vấn đề.

### 3.4. BI Analyst / Report Developer

- Tạo model, metric hoặc report trong phạm vi quyền.
- Ghi rõ nguồn, filter, grain và định nghĩa.
- Kiểm thử số liệu trước khi chia sẻ.
- Tuân thủ chuẩn thiết kế, bảo mật và hiệu năng.
- Duy trì tài liệu và xử lý lỗi của tài sản mình sở hữu.

### 3.5. Business User / Viewer

- Dùng tài sản đã được phê duyệt.
- Kiểm tra freshness và phạm vi dữ liệu trước khi ra quyết định.
- Không chia sẻ lại dữ liệu ngoài phạm vi.
- Báo lỗi và đề xuất cải tiến theo quy trình.
- Phân biệt bản nháp với báo cáo đã chứng nhận.

### 3.6. Ma trận trách nhiệm mẫu

| Hoạt động | Platform Team | Data Owner | Steward | Analyst | Viewer |
|---|---|---|---|---|---|
| Cấp workspace | A/R | C | I | I | I |
| Phê duyệt truy cập dữ liệu domain | C | A | R/C | I | I |
| Định nghĩa KPI nghiệp vụ | C | A | R | C | I |
| Xây semantic model | R | A/C | C | R | I |
| Kiểm thử dashboard | C | A/C | C | R | C |
| Chứng nhận dataset | C | A | R | C | I |
| Vận hành nền tảng | A/R | I | I | C | I |
| Sử dụng báo cáo | I | C | C | C | R |

A = Accountable, R = Responsible, C = Consulted, I = Informed. Một hoạt động nên có một vai trò accountable rõ ràng; tổ chức cần điều chỉnh ma trận theo quy mô và cơ cấu thực tế.

## 4. Phân tầng dữ liệu và tài sản BI

### 4.1. Raw / Restricted

Dữ liệu thô hoặc dữ liệu nhạy cảm được giới hạn cho nhóm kỹ thuật và người được phê duyệt. Không khuyến khích người dùng nghiệp vụ truy vấn trực tiếp nếu chưa có kiểm soát.

### 4.2. Curated

Dữ liệu đã làm sạch, chuẩn hóa tên trường, kiểu dữ liệu, grain và quy tắc chất lượng. Domain analyst có thể sử dụng để tạo phân tích nhóm.

### 4.3. Certified

Dataset hoặc semantic model được owner chứng nhận:

- Có mục đích sử dụng rõ.
- Có business owner và technical owner.
- Có định nghĩa metric và dimension.
- Có kiểm thử chất lượng.
- Có freshness expectation.
- Có phân loại bảo mật và quyền truy cập.
- Có tài liệu và lineage.
- Có quy trình thay đổi.

### 4.4. Sandbox

Vùng thử nghiệm cho phép analyst kiểm tra giả thuyết. Nên dùng dữ liệu đã masking hoặc dữ liệu tổng hợp khi có thể. Sandbox cần giới hạn dung lượng, quyền chia sẻ và thời gian tồn tại.

Không để sandbox trở thành kho báo cáo production không có owner. Nếu phân tích được sử dụng thường xuyên, cần chuyển qua quy trình curated hoặc certified.

## 5. Chuẩn hóa KPI và semantic layer

### 5.1. Business glossary

Mỗi KPI quan trọng cần có:

- Tên chuẩn và tên thay thế.
- Mô tả nghiệp vụ.
- Công thức hoặc quy tắc tính.
- Grain.
- Đơn vị và currency.
- Quy tắc loại trừ, hoàn tiền và điều chỉnh.
- Dimension được phép phân tích.
- Owner và người phê duyệt.
- Ngày hiệu lực và phiên bản.

Ví dụ:

| Thuộc tính | Net Revenue |
|---|---|
| Định nghĩa | Giá trị bán hàng sau giảm giá và hoàn tiền theo chính sách tài chính |
| Grain nguồn | Order line hoặc accounting line đã được chuẩn hóa |
| Đơn vị | VND |
| Aggregation | Sum ở grain hợp lệ |
| Owner | Finance |
| Steward | Finance Data Steward |
| Sử dụng | Sales, Finance, Management |

Định nghĩa cụ thể phải theo chính sách tổ chức; bảng trên chỉ minh họa cấu trúc metadata.

### 5.2. Semantic layer

Semantic layer cung cấp metric, dimension, relationship và quyền truy cập thống nhất cho nhiều báo cáo.

Lợi ích:

- Một định nghĩa KPI được dùng lại.
- Giảm công thức trùng lặp ở chart.
- Dễ quản lý access và lineage.
- Thay đổi có thể được review tập trung.
- Người dùng khám phá dữ liệu bằng thuật ngữ nghiệp vụ.

Không phải mọi trường hợp đều cần một semantic layer phức tạp. Có thể bắt đầu với warehouse view và data source được quản lý, sau đó mở rộng khi số lượng report và domain tăng.

### 5.3. Metric change control

Khi thay đổi KPI:

1. Mô tả vấn đề và lý do.
2. Xác định report, model và người dùng phụ thuộc.
3. Nêu công thức hiện tại và đề xuất.
4. Phân tích ảnh hưởng lịch sử và so sánh xu hướng.
5. Xin xác nhận owner nghiệp vụ.
6. Cập nhật phiên bản và ngày hiệu lực.
7. Kiểm thử dashboard và downstream.
8. Thông báo người dùng.
9. Theo dõi sau phát hành.

Không âm thầm đổi công thức KPI dùng trong báo cáo điều hành.

## 6. Quy trình yêu cầu truy cập và tạo tài sản

### 6.1. Yêu cầu truy cập dataset

Một request nên nêu:

- Người yêu cầu và nhóm.
- Dataset hoặc report cần truy cập.
- Mục đích nghiệp vụ.
- Loại dữ liệu và phạm vi thời gian.
- Mức độ chi tiết cần thiết.
- Quyền cần có: viewer, explore, create hoặc edit.
- Thời hạn sử dụng nếu là quyền tạm thời.
- Người quản lý phê duyệt.

Không yêu cầu quyền truy cập rộng hơn nhu cầu. Nếu một dashboard tổng hợp đủ để giải quyết câu hỏi, không cần cấp quyền vào dữ liệu chi tiết định danh.

### 6.2. Quy trình phê duyệt

~~~mermaid
flowchart TD
    A["Người dùng gửi yêu cầu"] --> B["Kiểm tra mục đích và phạm vi"]
    B --> C["Data Owner / Steward review"]
    C --> D{"Đủ điều kiện?"}
    D -->|Không| E["Từ chối hoặc yêu cầu bổ sung"]
    D -->|Có| F["Platform cấp quyền tối thiểu"]
    F --> G["Kiểm thử bằng tài khoản người dùng"]
    G --> H["Ghi nhận owner và ngày review"]
~~~

Quyền chỉ được cấp sau khi phê duyệt theo chính sách. Ghi lại người duyệt, phạm vi, ngày cấp và thời hạn review.

### 6.3. Yêu cầu tạo dashboard

Trước khi xây dashboard dùng chung, làm rõ:

- Câu hỏi kinh doanh cần trả lời.
- Người dùng và quyết định sẽ hỗ trợ.
- KPI, dimension và grain.
- Nguồn dữ liệu đã được chứng nhận.
- Freshness cần thiết.
- Quyền truy cập.
- Người chịu trách nhiệm nội dung và bảo trì.
- Tiêu chí chấp nhận và lịch review.

## 7. Workspace và vòng đời phát hành

### 7.1. Tách môi trường

Có thể dùng ba môi trường:

| Môi trường | Mục đích | Quyền điển hình |
|---|---|---|
| Development | Xây dựng và thử nghiệm | Analyst/Developer |
| Test / UAT | Kiểm tra nghiệp vụ và quyền | Tester, Data Owner, đại diện user |
| Production | Báo cáo được phát hành | Viewer; thay đổi qua quy trình release |

Tên workspace, project hoặc folder tùy công cụ. Điều quan trọng là tách nội dung thử nghiệm khỏi nội dung người dùng đang dựa vào.

### 7.2. Quy trình phát hành

1. Tạo trong Development.
2. Kiểm tra nguồn và quyền.
3. Kiểm thử KPI, filter, RLS và freshness.
4. Review bởi owner/steward.
5. Đưa sang Test/UAT.
6. Người dùng nghiệp vụ xác nhận.
7. Phát hành sang Production.
8. Ghi version, owner, release note và ngày phát hành.
9. Theo dõi lỗi sau phát hành.
10. Rollback nếu thay đổi gây sai số hoặc ảnh hưởng quyền.

### 7.3. Không chỉnh sửa trực tiếp production tùy tiện

Nếu nền tảng cho phép chỉnh sửa trực tiếp, giới hạn người có quyền và ghi audit. Với báo cáo quan trọng, dùng quy trình versioning hoặc deployment được nền tảng hỗ trợ.

### 7.4. Tài sản cá nhân và tài sản nhóm

Tài sản cá nhân phù hợp cho khám phá riêng. Dashboard được dùng trong họp, được gửi định kỳ hoặc hỗ trợ quyết định lặp lại cần owner nhóm, quyền truy cập được quản lý và tài liệu tối thiểu.

## 8. Tiêu chí chứng nhận dataset và dashboard

### 8.1. Certified dataset

Dataset có thể được chứng nhận khi đáp ứng:

- Owner và steward rõ ràng.
- Mục đích và phạm vi sử dụng được ghi.
- Grain, schema và metric được mô tả.
- Primary key, relationship và quality checks được kiểm tra.
- Freshness và SLA được công bố.
- Classification và access policy được áp dụng.
- Lineage và nguồn upstream được ghi.
- Có kiểm thử thay đổi và lịch review.

### 8.2. Certified dashboard

Dashboard cần:

- KPI có định nghĩa và owner.
- Nguồn dữ liệu được phê duyệt.
- Kết quả đã đối soát.
- Filter và interaction hoạt động đúng.
- RLS/CLS được kiểm tra.
- Timestamp freshness hiển thị rõ.
- Có owner và kênh hỗ trợ.
- Có hướng dẫn diễn giải và giới hạn.
- Hiệu năng đáp ứng nhu cầu sử dụng.
- Có ngày review và phiên bản.

### 8.3. Nhãn tin cậy

Nhãn có thể gồm:

- Certified: đã qua quy trình chứng nhận.
- Curated: được domain team tuyển chọn, phạm vi sử dụng đã mô tả.
- Draft: đang phát triển, chưa được dùng làm nguồn chính thức.
- Deprecated: đang chờ thay thế hoặc ngừng sử dụng.

Nhãn phải có ý nghĩa rõ và được quản lý tập trung. Không gắn Certified chỉ vì dashboard có giao diện hoàn chỉnh.

## 9. Chất lượng dữ liệu, bảo mật và lineage

### 9.1. Data quality controls

Các kiểm soát thường cần:

- Tính đầy đủ: trường bắt buộc có giá trị.
- Tính duy nhất: khóa không bị trùng ngoài quy tắc.
- Tính hợp lệ: giá trị nằm trong miền cho phép.
- Tính nhất quán: cùng metric cho kết quả tương thích giữa các nguồn.
- Tính kịp thời: dữ liệu nằm trong SLA.
- Tính toàn vẹn tham chiếu: foreign key có đối tượng tương ứng.

Dataset certified cần ghi test, kết quả gần nhất và owner xử lý lỗi.

### 9.2. Data classification

Phân loại dữ liệu theo chính sách tổ chức, ví dụ Public, Internal, Confidential và Restricted. Mỗi mức cần quy định quyền xem, chia sẻ, export, lưu trữ và thời hạn.

Dữ liệu cá nhân, tài chính, nhân sự hoặc bí mật kinh doanh cần kiểm soát theo quy định áp dụng. Không đưa dữ liệu nhạy cảm vào sandbox chỉ vì mục đích thử nghiệm.

### 9.3. Row-Level Security (RLS) và Column-Level Security (CLS)

RLS giới hạn dòng dữ liệu; CLS hoặc masking giới hạn cột. Cần xác định lớp nào thực thi và kiểm tra bằng tài khoản viewer thực tế.

Filter trên chart không phải biện pháp bảo mật nếu người dùng có thể thay đổi hoặc xóa filter.

### 9.4. Lineage

Lineage giúp biết dashboard dùng semantic model nào, model phụ thuộc view/table nào và nguồn dữ liệu đến từ hệ thống nào.

Khi một bảng hoặc metric thay đổi, lineage giúp xác định report downstream bị ảnh hưởng. Tài sản quan trọng cần owner chịu trách nhiệm cập nhật lineage khi thay đổi.

## 10. Đào tạo và hỗ trợ người dùng

### 10.1. Năng lực tối thiểu

Người dùng self-service cần biết:

- Đọc định nghĩa KPI và đơn vị.
- Kiểm tra data-as-of và freshness.
- Phân biệt dimension, metric và grain.
- Dùng filter và date range đúng cách.
- Nhận biết dữ liệu tổng hợp và dữ liệu chi tiết.
- Không cộng các tỷ lệ hoặc snapshot theo cách sai.
- Hiểu giới hạn của dashboard và nguồn dữ liệu.
- Chia sẻ report đúng quyền.

### 10.2. Học theo vai trò

| Nhóm | Nội dung đào tạo |
|---|---|
| Viewer | Đọc KPI, freshness, filter, drill-down và cảnh báo |
| Analyst | Grain, metric, join, data quality, chart design và quyền |
| Report owner | Certification, release, support, usage và change management |
| Steward | Glossary, metadata, lineage, quality rules và review |
| Platform admin | Identity, workspace, connector, monitoring và audit |

### 10.3. Mẫu và hướng dẫn

Cung cấp:

- Dashboard template có layout và freshness indicator chuẩn.
- Certified dataset catalog.
- KPI glossary.
- Hướng dẫn request access.
- Quy ước đặt tên và mô tả.
- Checklist phát hành.
- Hướng dẫn báo lỗi và yêu cầu thay đổi.

Mẫu tốt giúp người dùng làm đúng ngay từ đầu và giảm yêu cầu hỗ trợ lặp lại.

### 10.4. Kênh hỗ trợ

Phân loại yêu cầu:

- Access request.
- Data quality issue.
- Metric definition question.
- Report defect.
- New analysis request.
- Platform/connectivity incident.

Mỗi loại cần owner hoặc queue phù hợp. Không để mọi câu hỏi đều chuyển cho một BI developer.

## 11. Theo dõi adoption và hiệu quả quản trị

### 11.1. Chỉ số sử dụng

Có thể theo dõi:

- Active users theo tuần/tháng.
- Số report và dataset được dùng thường xuyên.
- Tỷ lệ sử dụng certified assets.
- Số nhóm/domain có hoạt động self-service.
- Tỷ lệ request được xử lý trong SLA.
- Tỷ lệ dashboard có owner.
- Tỷ lệ asset có freshness và quality metadata.
- Số report trùng lặp hoặc không còn người dùng.

Không đánh giá thành công chỉ bằng số dashboard được tạo. Dashboard nhiều nhưng không được dùng có thể làm tăng chi phí và khó quản trị.

### 11.2. Chỉ số chất lượng và rủi ro

- Số sự cố KPI không nhất quán.
- Số lần refresh thất bại.
- Số asset quá hạn review.
- Số quyền truy cập thừa bị phát hiện.
- Số dashboard không có owner.
- Tỷ lệ dữ liệu certified đáp ứng SLA.
- Chi phí truy vấn và dung lượng lưu trữ.
- Số lần vi phạm policy hoặc chia sẻ sai phạm vi.

### 11.3. Cân bằng adoption với trust

Một chương trình self-service tốt cần tăng khả năng tự giải quyết câu hỏi nhưng vẫn giữ số liệu đáng tin cậy. Theo dõi song song adoption, quality, security, freshness và chi phí.

Nếu adoption tăng nhưng số metric trùng lặp và sự cố tăng nhanh, cần cải thiện semantic layer, training hoặc quy trình certification.

## 12. Quản lý thay đổi, ngoại lệ và vòng đời tài sản

### 12.1. Thay đổi định nghĩa hoặc nguồn

Mọi thay đổi có thể ảnh hưởng KPI, quyền hoặc downstream report cần có:

- Change request.
- Lý do nghiệp vụ.
- Tác động và tài sản phụ thuộc.
- Người phê duyệt.
- Kế hoạch kiểm thử.
- Ngày hiệu lực.
- Release note.
- Kế hoạch rollback.

### 12.2. Ngoại lệ có thời hạn

Nếu cần truy cập ngoài chuẩn:

- Ghi lý do và phạm vi.
- Chỉ định người phê duyệt.
- Giới hạn dữ liệu và thời gian.
- Ghi biện pháp giảm thiểu.
- Đặt ngày hết hạn.
- Rà soát và thu hồi khi hết nhu cầu.

Không biến quyền tạm thời thành quyền vĩnh viễn do quên review.

### 12.3. Deprecation và retirement

Khi dataset hoặc dashboard không còn phù hợp:

1. Xác định người dùng và tài sản phụ thuộc.
2. Thông báo ngày ngừng hỗ trợ.
3. Chỉ định tài sản thay thế.
4. Chuyển người dùng và lịch refresh.
5. Lưu metadata và lịch sử cần thiết.
6. Thu hồi quyền và connection không còn dùng.
7. Đánh dấu Deprecated rồi Retired theo quy trình.

Không xóa dashboard quan trọng trước khi xác nhận không còn lịch gửi, embed hoặc phụ thuộc.

## 13. Ví dụ xây dựng mô hình self-service cho Sales

### 13.1. Nhu cầu

Sales cần phân tích doanh thu theo Region và Channel. Marketing cần theo Campaign. Finance cần số liệu đối soát theo kỳ kế toán.

### 13.2. Tài sản dùng chung

BI Platform Team công bố:

- Certified Sales semantic model.
- Metric Net Revenue do Finance owner xác nhận.
- Dimension Date, Region, Channel và Product.
- Freshness metadata và SLA.
- Quyền truy cập theo nhóm.

Marketing có thể dùng dataset campaign riêng đã được duyệt và kết hợp theo quy tắc attribution được thống nhất.

### 13.3. Phạm vi tự phục vụ

- Sales analyst tạo dashboard theo Region và Channel.
- Marketing analyst tạo phân tích campaign trong workspace Marketing.
- Finance viewer dùng dashboard đối soát đã chứng nhận.
- Sandbox dùng cho thử nghiệm công thức hoặc layout.

Nếu Marketing muốn thay định nghĩa Net Revenue, yêu cầu phải qua Finance owner. Nếu Sales muốn xuất dữ liệu khách hàng chi tiết, cần phê duyệt quyền và mục đích.

### 13.4. Cách đánh giá

Sau một chu kỳ vận hành, xem:

- Bao nhiêu analyst dùng certified model.
- Bao nhiêu report dùng chung metric chuẩn.
- Request access được xử lý trong SLA không.
- Dashboard có owner và freshness indicator không.
- Có metric trùng hoặc báo cáo không dùng không.
- Người dùng có thể tự trả lời câu hỏi phổ biến không.
- Sự cố quyền và chất lượng có tăng hay giảm.

## 14. Checklist triển khai BI tự phục vụ

### Governance

- [ ] Có charter nêu mục tiêu và phạm vi self-service.
- [ ] Có data owner, steward, platform owner và report owner.
- [ ] Có ma trận vai trò và quyền quyết định.
- [ ] Có vùng Certified, Curated và Sandbox.
- [ ] Có quy trình yêu cầu truy cập và phê duyệt.

### Data and metrics

- [ ] KPI chuẩn có định nghĩa, grain, đơn vị và owner.
- [ ] Semantic model hoặc curated source có tài liệu.
- [ ] Có quality checks và freshness expectation.
- [ ] Có lineage và phân loại dữ liệu.
- [ ] Thay đổi metric có version và review.

### Platform and security

- [ ] Workspace tách theo môi trường và domain.
- [ ] Quyền được cấp theo least privilege.
- [ ] RLS/CLS được kiểm tra bằng viewer account.
- [ ] Export, sharing và download theo policy.
- [ ] Có audit, monitoring và quy trình thu hồi quyền.

### Adoption and operations

- [ ] Có training theo vai trò.
- [ ] Có template và catalog dễ tìm.
- [ ] Có kênh hỗ trợ theo loại yêu cầu.
- [ ] Dashboard quan trọng có owner và SLA.
- [ ] Usage, quality, security và cost được theo dõi.
- [ ] Có quy trình deprecation và retirement.

## 15. Bài tập thực hành

Dùng tình huống Sales, Marketing và Finance ở phần mở đầu.

### Bài 1 — Phân tầng tài sản

Phân loại các tài sản sau thành Certified, Curated hoặc Sandbox: Sales semantic model, dashboard cá nhân đang thử nghiệm, báo cáo Finance dùng trong họp tháng, dataset campaign do Marketing tuyển chọn.

Giải thích điều kiện để nâng một tài sản lên Certified.

### Bài 2 — Xác định vai trò

Chỉ định Data Owner, Steward, Platform Team, Report Owner và Viewer cho Sales semantic model. Nêu trách nhiệm của mỗi vai trò khi KPI Net Revenue thay đổi.

### Bài 3 — Thiết kế request access

Soạn các trường bắt buộc trong form yêu cầu truy cập dataset khách hàng. Giải thích cách giới hạn quyền theo mục đích và thời hạn.

### Bài 4 — Chuẩn hóa KPI

Viết metadata tối thiểu cho Net Revenue gồm định nghĩa, grain, đơn vị, aggregation, owner, quy tắc refund và ngày hiệu lực.

### Bài 5 — Quy trình phát hành

Thiết kế các bước đưa dashboard Sales từ Development sang Production, gồm kiểm thử số liệu, RLS, freshness, owner review và rollback.

### Bài 6 — Đánh giá certification

Một dashboard có giao diện đẹp nhưng không có owner, KPI chưa được xác nhận và không hiển thị freshness. Có nên gắn Certified không? Nêu các điều kiện còn thiếu.

### Bài 7 — Theo dõi adoption

Đề xuất ít nhất năm chỉ số để đánh giá self-service BI. Trong đó phải có chỉ số sử dụng, chất lượng, bảo mật hoặc chi phí.

### Bài 8 — Quản lý ngoại lệ và retirement

Một analyst được cấp quyền xem dữ liệu chi tiết trong 30 ngày. Nêu cách ghi nhận, review và thu hồi. Đồng thời lập quy trình ngừng một dashboard đã bị thay thế.

## 16. Gợi ý tự đối chiếu

### Bài 1

- Sales semantic model: Certified nếu có owner, KPI, quality, freshness, security và lineage.
- Dashboard cá nhân thử nghiệm: Sandbox.
- Finance monthly report: Certified sau khi được Finance owner xác nhận và kiểm thử.
- Campaign dataset: Curated khi Marketing đã tuyển chọn, ghi owner và phạm vi; Certified nếu qua đầy đủ tiêu chí chứng nhận.

### Bài 2

Finance có thể là owner của định nghĩa Net Revenue; Sales Data Steward quản lý metadata; BI Platform Team vận hành semantic model; BI Analyst là report owner; Viewer chỉ xem tài sản được chia sẻ.

Khi KPI đổi, Finance xác nhận ý nghĩa nghiệp vụ, steward cập nhật glossary, analyst kiểm tra report phụ thuộc và platform team hỗ trợ release.

### Bài 3

Các trường nên có: người yêu cầu, nhóm, dataset, mục đích, trường cần dùng, mức chi tiết, phạm vi thời gian, quyền cần có, lý do, thời hạn, người quản lý phê duyệt. Cấp quyền thấp nhất đủ giải quyết mục đích; đặt ngày hết hạn cho quyền tạm thời.

### Bài 4

Metadata tối thiểu gồm tên Net Revenue, định nghĩa sau giảm giá/hoàn tiền theo chính sách Finance, grain nguồn, đơn vị VND, aggregation hợp lệ, owner Finance, steward, quy tắc refund, nguồn dữ liệu và ngày hiệu lực. Cần ghi rõ cách xử lý điều chỉnh và kỳ kế toán.

### Bài 5

- Xây dashboard ở Development.
- Dùng certified source.
- Kiểm tra KPI và filter.
- Test RLS bằng nhiều viewer.
- Kiểm tra freshness và hiệu năng.
- Review bởi owner/steward.
- UAT với người dùng nghiệp vụ.
- Phát hành qua quy trình release.
- Ghi version và release note.
- Theo dõi sau phát hành và rollback khi cần.

### Bài 6

Không nên gắn Certified. Thiếu owner, xác nhận KPI và freshness; cũng cần kiểm tra nguồn, quyền, quality, lineage, hiệu năng và support contact.

### Bài 7

Ví dụ chỉ số:

- Active self-service users theo tháng.
- Tỷ lệ report sử dụng certified dataset.
- Tỷ lệ request access đúng SLA.
- Tỷ lệ dashboard quan trọng có owner và freshness.
- Số lỗi KPI hoặc sự cố dữ liệu.
- Số vi phạm quyền và ngoại lệ quá hạn.
- Chi phí truy vấn hoặc dung lượng theo domain.

### Bài 8

Quyền 30 ngày phải có request, mục đích, owner phê duyệt, phạm vi, ngày hết hạn và audit. Trước khi hết hạn, owner đánh giá nhu cầu; nếu không gia hạn thì thu hồi và xác nhận quyền đã mất.

Với dashboard retirement: kiểm kê người dùng và phụ thuộc, thông báo ngày ngừng, chỉ định dashboard thay thế, chuyển schedule/embed, lưu lịch sử cần thiết, thu hồi quyền/connection và đánh dấu tài sản đã nghỉ.

## Ghi nhớ để áp dụng

BI tự phục vụ hiệu quả khi người dùng có thể tự khám phá dữ liệu đáng tin cậy trong phạm vi được quản trị. Hãy phân tầng tài sản Certified, Curated và Sandbox; xác định owner, steward, platform team, analyst và viewer; chuẩn hóa KPI trong glossary hoặc semantic layer; cấp quyền theo mục đích và least privilege.

Mỗi tài sản dùng chung cần có định nghĩa, nguồn, grain, freshness, quality, security, lineage và owner. Dashboard quan trọng cần qua review, UAT và release; quyền tạm thời phải có ngày hết hạn; tài sản cũ cần quy trình deprecation. Theo dõi adoption cùng chất lượng, bảo mật và chi phí để biết chương trình self-service có tạo giá trị bền vững hay không.

Trước khi mở rộng self-service, hãy xác nhận: **người dùng tìm được dataset chuẩn ở đâu? ai chịu trách nhiệm KPI? vùng thử nghiệm có tách khỏi production không? quyền được cấp theo mục đích nào? dashboard đã có owner, freshness và quality chưa? thay đổi và ngoại lệ được review ra sao?**
