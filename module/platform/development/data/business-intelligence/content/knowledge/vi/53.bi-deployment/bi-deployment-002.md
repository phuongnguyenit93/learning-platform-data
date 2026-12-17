# Tách môi trường phát triển, kiểm thử và sử dụng chính thức

Một thay đổi nhỏ trong dashboard có thể làm sai KPI của nhiều phòng ban nếu được sửa trực tiếp trên báo cáo đang sử dụng. Một kết nối dữ liệu thử nghiệm có thể vô tình trỏ sang nguồn thật; một measure mới có thể chạy đúng ở máy developer nhưng lỗi khi triển khai vì thiếu quyền hoặc khác cấu hình. Tách môi trường phát triển, kiểm thử và sử dụng chính thức giúp kiểm soát những rủi ro này.

Trong BI, môi trường (environment) là tập hợp tài nguyên, cấu hình, quyền truy cập, kết nối dữ liệu và quy trình vận hành phục vụ một giai đoạn của vòng đời sản phẩm. Tách môi trường không chỉ là tạo ba workspace có tên DEV, TEST và PROD. Mỗi môi trường cần có mục đích, dữ liệu, danh tính truy cập, cấu hình, quy trình triển khai và tiêu chí nghiệm thu riêng.

Bài học thuộc chương **Triển khai** của mô-đun **BUSINESS_INTELLIGENCE**. Nội dung hướng dẫn thiết kế ranh giới DEV/TEST/UAT/PROD, quản lý cấu hình và dữ liệu theo môi trường, triển khai có kiểm soát, kiểm thử trước phát hành, xử lý rollback và áp dụng nguyên tắc này trên Power BI, Tableau, Looker, Looker Studio, Excel và Google Sheets.

Sau khi hoàn thành, người học có thể:

1. Giải thích mục tiêu của việc tách môi trường BI.
2. Phân biệt Development, Test, UAT, Staging và Production.
3. Thiết kế ranh giới về workspace, project, dữ liệu, quyền và kết nối.
4. Quản lý cấu hình riêng cho từng môi trường mà không sửa logic nghiệp vụ.
5. Thiết lập quy trình promotion từ DEV tới PROD có phê duyệt.
6. Kiểm thử kỹ thuật, dữ liệu, nghiệp vụ, bảo mật và hiệu năng.
7. Lập kế hoạch triển khai, rollback và hotfix.
8. Xác định cách áp dụng theo khả năng của từng nền tảng BI.

## 1. Vì sao phải tách môi trường?

### 1.1. Giảm rủi ro thay đổi trực tiếp trên báo cáo đang dùng

Nếu developer sửa measure, quan hệ hoặc filter ngay trên dashboard Production, người dùng có thể nhìn thấy kết quả chưa kiểm tra. Khi lỗi xảy ra, khó xác định phiên bản nào đã thay đổi, ai phê duyệt và cách quay lại trạng thái trước.

Môi trường riêng giúp:

- Thử nghiệm logic mới mà không ảnh hưởng người dùng chính thức.
- Kiểm tra kết nối và quyền trước khi phát hành.
- Cho nghiệp vụ xác nhận kết quả trong một không gian có kiểm soát.
- Phát hiện lỗi hồi quy trước khi thay thế nội dung đang hoạt động.
- Lưu vết phiên bản, người triển khai và thời điểm triển khai.
- Giới hạn dữ liệu thật ở nơi thực sự cần thiết.

### 1.2. Tách môi trường là tách mục đích và quyền kiểm soát

| Môi trường | Mục đích | Người dùng chính |
|---|---|---|
| Development (DEV) | Tạo và sửa model, measure, report | Developer, Analytics Engineer |
| Test / QA | Kiểm thử kỹ thuật, dữ liệu, tích hợp và bảo mật | BI QA, Developer, Data Engineer |
| User Acceptance Test (UAT) | Nghiệp vụ xác nhận số liệu và trải nghiệm | Business Owner, Metric Owner, đại diện người dùng |
| Staging / Pre-production | Diễn tập phát hành gần giống PROD | Release Manager, Platform Admin, QA |
| Production (PROD) | Cung cấp báo cáo chính thức | Consumer được cấp quyền; nhóm vận hành |

Không phải tổ chức nào cũng cần năm môi trường độc lập. Nhóm nhỏ có thể kết hợp TEST và UAT hoặc dùng Staging như một bước trong quy trình triển khai. Tuy nhiên, mục đích và tiêu chí phê duyệt của từng giai đoạn vẫn cần được phân biệt.

### 1.3. Môi trường khác với workspace hoặc folder

Workspace, project, site hay folder là cấu trúc của nền tảng. Một workspace có thể đại diện cho một môi trường, một domain hoặc một nhóm cộng tác tùy cách thiết kế.

Không nên mặc định tạo workspace mới là đã có môi trường an toàn. Cần kiểm tra thêm:

- Workspace có dùng nguồn dữ liệu riêng không?
- Credentials và service account có tách biệt không?
- Quyền người dùng có giới hạn đúng không?
- Dữ liệu có bị sao chép từ PROD sang DEV không?
- Refresh, lịch chạy và notification có ảnh hưởng hệ thống thật không?
- Người dùng có thể vô tình truy cập nhầm môi trường không?

Một ranh giới môi trường đáng tin cậy phải được thể hiện ở cả cấu hình, quyền và luồng dữ liệu.

## 2. Vai trò của từng môi trường

### 2.1. Development — DEV

DEV là nơi xây dựng và thay đổi nội dung:

- Tạo semantic model, data model và dashboard.
- Viết SQL, DAX, LookML hoặc công thức bảng tính.
- Thử nghiệm layout, filter và calculation.
- Kiểm tra sơ bộ với dữ liệu mẫu hoặc dữ liệu đã được bảo vệ.
- Tạo nhánh thay đổi và lưu source version.

DEV nên cho phép thử nghiệm nhanh nhưng phải giới hạn quyền truy cập và không tự động phát hành tới người dùng Production.

Không dùng DEV làm nơi lưu báo cáo chính thức. Không coi một dashboard đang chạy được trong DEV là đã sẵn sàng phát hành.

### 2.2. Test / QA

TEST xác minh thay đổi có đáp ứng yêu cầu kỹ thuật hay không:

- Kết nối đúng data source.
- Refresh hoặc pipeline chạy thành công.
- Schema, relationship và measure đúng.
- Kiểm tra row count, control totals và chất lượng dữ liệu.
- Kiểm tra RLS/OLS, quyền export và credentials.
- Kiểm tra hiệu năng và lỗi hồi quy.
- Kiểm tra tích hợp với tài sản liên quan.

TEST cần dữ liệu đủ đại diện để phát hiện lỗi. Nếu dữ liệu thật không được phép sử dụng, tạo dữ liệu synthetic hoặc bản sao đã masking phù hợp.

### 2.3. User Acceptance Test — UAT

UAT xác nhận sản phẩm đáp ứng cách nghiệp vụ sử dụng:

- KPI có đúng ý nghĩa không?
- Filter và drill-down có trả lời câu hỏi kinh doanh không?
- Số liệu có khớp báo cáo đối soát hoặc nguồn được duyệt không?
- Người dùng có hiểu nhãn, kỳ dữ liệu và trạng thái refresh không?
- Quyền của từng nhóm người dùng có đúng không?
- Có thể sử dụng report trong quy trình ra quyết định thực tế không?

UAT cần người đại diện nghiệp vụ và tiêu chí nghiệm thu cụ thể. Developer không tự ký UAT thay cho Metric Owner hoặc Report Owner.

### 2.4. Staging / Pre-production

Staging mô phỏng cấu hình Production để diễn tập phát hành:

- Kiểm tra artifact đóng gói.
- Xác minh biến môi trường, kết nối và credentials.
- Thử quyền, lịch refresh, gateway hoặc kết nối mạng.
- Kiểm tra quy trình deployment và rollback.
- Kiểm tra thay đổi schema hoặc dependency.

Staging càng gần PROD về cấu hình càng hữu ích, nhưng vẫn cần giữ ranh giới dữ liệu và danh tính. Không sao chép secrets hoặc quyền Production sang Staging một cách tự động.

### 2.5. Production — PROD

PROD phục vụ người dùng và quyết định chính thức:

- Chỉ chứa phiên bản đã được phê duyệt.
- Quyền chỉnh sửa bị giới hạn.
- Kết nối và credentials được quản lý.
- Refresh, monitoring và cảnh báo có owner.
- Thay đổi phải đi qua release process.
- Có phương án rollback hoặc khôi phục.
- Có tài liệu và canonical link cho người dùng.

Người dùng cuối nên truy cập qua kênh phân phối chính thức như app, project hoặc thư mục đã được quản trị, thay vì lấy link từ workspace phát triển.

## 3. Thiết kế ranh giới môi trường

### 3.1. Tách theo domain và theo giai đoạn

Một mẫu tổ chức:

~~~text
BI Platform
  DEV
    Sales
    Finance
    Operations
  TEST
    Sales
    Finance
    Operations
  UAT
    Sales
    Finance
    Operations
  PROD
    Sales
    Finance
    Operations
~~~

Mẫu này cho phép tìm nội dung theo cả giai đoạn và domain. Nếu nền tảng giới hạn số workspace hoặc project, có thể dùng quy ước tên và nhóm quyền để tạo ranh giới tương đương.

### 3.2. Quy ước tên

Tên cần thể hiện environment, domain và tài sản:

~~~text
DEV - Sales - Sales Model
TEST - Sales - Sales Model
UAT - Sales - Sales Executive Dashboard
PROD - Sales - Sales Executive Dashboard
~~~

Có thể dùng mã ngắn như dev-sales-model, test-sales-model, uat-sales-exec và prod-sales-exec. Tên phải nhất quán giữa workspace, semantic model, data source và pipeline. Tránh các tên mơ hồ như New, Final, Final2 hoặc Copy.

### 3.3. Ranh giới quyền

| Vai trò | DEV | TEST | UAT | PROD |
|---|---|---|---|---|
| BI Developer | Sửa nội dung | Sửa lỗi theo quyền | Hỗ trợ, không tự ký nghiệm thu | Không sửa trực tiếp theo quy trình chuẩn |
| BI QA | Xem/kiểm thử | Kiểm thử | Kiểm thử theo phạm vi | Xem trạng thái và log phù hợp |
| Business Reviewer | Có thể xem bản mẫu | Xem kết quả kiểm thử | Xác nhận nghiệp vụ | Sử dụng nội dung được duyệt |
| Platform Admin | Quản trị theo phạm vi | Cấu hình kiểm thử | Hỗ trợ UAT | Quản trị có kiểm soát |
| Consumer | Không cần quyền mặc định | Không cần quyền mặc định | Nhóm UAT được mời | Xem nội dung đã phát hành |

Quyền thực tế phụ thuộc nền tảng và chính sách. Tránh cấp quyền Admin rộng cho developer chỉ vì thuận tiện triển khai.

### 3.4. Tách danh tính và credentials

Mỗi môi trường nên có service account hoặc danh tính kết nối phù hợp với mục đích và quyền tối thiểu.

Ví dụ:

- DEV dùng tài khoản truy cập schema dev.
- TEST dùng service account chỉ đọc test warehouse.
- UAT dùng nguồn UAT đã được duyệt và dữ liệu phù hợp cho người kiểm thử.
- PROD dùng service principal/service account được quản lý, có quyền tối thiểu trên nguồn Production.

Không dùng chung credential cá nhân của developer cho lịch refresh Production. Không đưa mật khẩu, token hoặc connection secret vào file cấu hình được commit.

## 4. Tách dữ liệu theo môi trường

### 4.1. Không mặc định dùng chung dữ liệu Production

Dữ liệu DEV và TEST nên được chọn theo mức rủi ro và nhu cầu kiểm thử:

- Synthetic data: dữ liệu tạo mới, không đại diện cá nhân thật.
- Masked data: dữ liệu thật đã che hoặc biến đổi trường nhạy cảm.
- Sample data: tập con có phạm vi và quyền được phê duyệt.
- UAT data: dữ liệu được chọn để đại diện nghiệp vụ, có kiểm soát.
- Production data: chỉ dùng trong PROD hoặc môi trường được phê duyệt đặc biệt.

Một tập dữ liệu đã bỏ tên vẫn có thể tái nhận diện nếu còn mã liên kết hoặc tổ hợp thuộc tính hiếm. Cần đánh giá masking/anonymization trước khi đưa sang môi trường ít kiểm soát hơn.

### 4.2. Giữ cùng cấu trúc, tách dữ liệu

Để kiểm thử có ý nghĩa, các môi trường có thể dùng schema hoặc cấu trúc tương tự nhưng dữ liệu khác nhau.

| Môi trường | Database/schema | Dữ liệu |
|---|---|---|
| DEV | bi_dev.sales | Synthetic hoặc masked |
| TEST | bi_test.sales | Bộ dữ liệu QA có tình huống biên |
| UAT | bi_uat.sales | Bộ dữ liệu nghiệp vụ đã duyệt |
| PROD | bi_prod.sales | Giao dịch thật |

Tên schema chỉ là ví dụ. Không dùng tên mẫu này như cấu hình thật khi chưa xác minh.

### 4.3. Bộ dữ liệu kiểm thử cần có tình huống biên

Một bộ dữ liệu test tốt không chỉ chứa vài dòng thông thường. Nó nên có:

- Đơn có nhiều dòng hàng.
- Giao dịch bị hủy hoặc hoàn trả.
- Giá trị NULL và giá trị bằng 0.
- Ngày ở biên kỳ báo cáo.
- Giao dịch đến muộn.
- Khóa dimension không tìm thấy.
- Khác biệt tiền tệ hoặc timezone.
- Nhóm nhỏ để kiểm tra quyền và suy luận.
- Người dùng thuộc các nhóm quyền khác nhau.

Các tình huống phải phản ánh logic nghiệp vụ được đặc tả. Không tạo dữ liệu ngẫu nhiên khiến người kiểm thử không biết kết quả kỳ vọng.

### 4.4. Không để TEST gây tác động lên hệ thống thật

Kiểm tra các tác động ngoài dashboard:

- Email hoặc scheduled delivery.
- Webhook và notification.
- API gọi hệ thống nghiệp vụ.
- Refresh làm tăng tải database Production.
- Ghi dữ liệu ngược vào CRM/ERP.
- File xuất vào thư mục người dùng thật.
- Gateway hoặc service account dùng chung.

TEST cần endpoint, mailbox hoặc recipient giả lập khi có thể. Nếu phải kiểm thử tích hợp với hệ thống thật, giới hạn quyền và dữ liệu tác động, đồng thời có phê duyệt.

## 5. Quản lý cấu hình theo môi trường

### 5.1. Phân biệt logic và cấu hình

Logic nghiệp vụ nên nhất quán giữa các môi trường. Cấu hình kết nối và vận hành thay đổi theo môi trường.

| Thành phần | Thường giữ giống nhau | Thường khác theo môi trường |
|---|---|---|
| KPI definition | Công thức và ý nghĩa đã duyệt | Không đổi nếu không có phiên bản KPI mới |
| Semantic model | Cấu trúc, measure, relationship | Tham số nguồn và endpoint |
| SQL transformation | Logic biến đổi | Database/schema, catalog |
| Data source | Schema contract | Server, database, project |
| Credentials | Cách quản lý secret | Secret và identity riêng |
| Refresh schedule | Quy tắc nghiệp vụ | Lịch chạy và mức ưu tiên |
| Audience | Quy tắc phân quyền | Nhóm người dùng được cấp |
| Notification | Điều kiện cảnh báo | Recipient và kênh theo môi trường |

Không sửa công thức KPI chỉ để làm cho dữ liệu TEST khớp. Nếu định nghĩa nghiệp vụ thay đổi, phải quản lý như một thay đổi có version và phê duyệt.

### 5.2. Dùng parameter hoặc biến môi trường

Ví dụ manifest minh họa:

~~~yaml
environment: test
data_source:
  server: test-sql.example.internal
  database: bi_test
  schema: sales
authentication:
  identity_ref: secret-manager://bi/test/sales-reader
refresh:
  enabled: false
  schedule: null
distribution:
  audience_group: BI-Testers
  external_sharing: false
~~~

Cấu hình Production có thể dùng server/database, identity và audience khác. Giá trị bí mật chỉ tham chiếu tới secret manager; không ghi secret trực tiếp vào YAML, source code hoặc repository.

Manifest trên là ví dụ khái niệm, không phải schema được một nền tảng cụ thể hỗ trợ nguyên trạng.

### 5.3. Kiểm tra cấu hình trước khi triển khai

Trước promotion, xác minh:

- Environment name đúng.
- Data source endpoint đúng.
- Database/schema đúng.
- Credentials reference hợp lệ.
- Gateway hoặc network route đúng.
- Audience và group đúng.
- Refresh schedule đúng.
- Email recipient và notification đúng.
- External sharing và export policy đúng.
- Không còn tham chiếu tới DEV/TEST trong artifact PROD.

### 5.4. Tránh cấu hình bị trôi (configuration drift)

Configuration drift xảy ra khi các môi trường lệch nhau ngoài dự kiến, ví dụ ai đó sửa trực tiếp connection hoặc quyền ở PROD nhưng không cập nhật cấu hình chuẩn.

Để giảm drift:

- Lưu cấu hình có kiểm soát phiên bản.
- Ghi nhận thay đổi thủ công.
- So sánh cấu hình định kỳ.
- Giới hạn chỉnh sửa trực tiếp trên PROD.
- Dùng deployment pipeline hoặc script chuẩn nếu nền tảng hỗ trợ.
- Đưa thay đổi khẩn cấp trở lại source of truth sau khi xử lý.

## 6. Quy trình promotion từ DEV tới PROD

### 6.1. Promotion là gì?

Promotion là quá trình đưa một phiên bản nội dung đã được kiểm tra từ môi trường này sang môi trường tiếp theo. Không nên hiểu promotion là sao chép file thủ công rồi hy vọng mọi kết nối và quyền vẫn đúng.

Một luồng tham khảo:

~~~mermaid
flowchart LR
    D["DEV<br/>Build"] --> T["TEST<br/>Technical QA"]
    T --> U["UAT<br/>Business Sign-off"]
    U --> S["STAGING<br/>Release rehearsal"]
    S --> P["PROD<br/>Publish"]
    T -->|Fail| D
    U -->|Reject| D
    S -->|Fail| D
~~~

Tùy quy mô, có thể bỏ Staging hoặc gộp TEST/UAT. Mỗi lần chuyển môi trường phải có tiêu chí đạt và người chịu trách nhiệm.

### 6.2. Chuẩn bị release candidate

Trước khi promotion, tạo một release candidate có:

- Mã release hoặc version.
- Danh sách artifact thay đổi.
- Source commit hoặc version được duyệt.
- Data model/measure version.
- Migration hoặc schema change nếu có.
- Cấu hình cần áp dụng theo môi trường.
- Test evidence.
- UAT sign-off.
- Release owner và thời gian dự kiến.
- Rollback plan.

Không promotion một trạng thái DEV đang thay đổi liên tục. Chốt một phiên bản cụ thể để mọi người kiểm thử và triển khai cùng một artifact.

### 6.3. Triển khai theo thứ tự dependency

Một thứ tự phổ biến:

1. Chuẩn bị database object, view hoặc schema cần thiết.
2. Cập nhật data pipeline hoặc data source.
3. Triển khai semantic model.
4. Cập nhật report/dashboard phụ thuộc.
5. Cấu hình quyền, audience và refresh.
6. Chạy smoke test.
7. Mở quyền cho audience theo kế hoạch.
8. Theo dõi sau phát hành.

Thứ tự cụ thể tùy nền tảng và dependency. Nếu report phụ thuộc model mới, model phải sẵn sàng trước khi report được mở cho người dùng.

### 6.4. Kiểm tra sau promotion

Sau mỗi lần chuyển môi trường, kiểm tra:

- Artifact đúng version.
- Kết nối trỏ đúng môi trường.
- Refresh hoặc query hoạt động.
- Measure và filter trả kết quả đúng.
- Quyền người dùng được áp dụng.
- Không có notification gửi nhầm.
- Link và navigation đúng.
- Log deployment được lưu.

Không chỉ kiểm tra ở DEV rồi coi PROD tự động đúng. Cấu hình, quyền và dữ liệu khác nhau có thể làm kết quả khác.

## 7. Kiểm thử trước khi phát hành

### 7.1. Unit test và kiểm tra logic

Kiểm tra thành phần nhỏ:

- SQL transformation.
- DAX measure hoặc LookML calculation.
- Quy tắc làm sạch.
- Mapping dimension.
- Công thức Excel.
- Parameter và filter.

Dùng dữ liệu nhỏ có kết quả kỳ vọng rõ. Kiểm tra trường hợp bình thường, rỗng, NULL, số 0 và giá trị biên.

### 7.2. Integration test

Xác minh các thành phần hoạt động cùng nhau:

- Data source kết nối được.
- Pipeline nạp đúng schema.
- Semantic model đọc đúng dữ liệu.
- Relationship và join không nhân bản.
- Report gọi đúng model.
- Credentials và gateway hoạt động.
- Refresh hoàn tất và không vượt SLA.

### 7.3. Data reconciliation

Đối soát các chỉ số trước và sau thay đổi:

- Row count.
- Distinct business key.
- Quantity.
- Gross, discount và net amount.
- Tổng theo ngày, khu vực, trạng thái.
- Các KPI có liên quan.

Nếu chênh lệch có chủ đích, ghi rõ nguyên nhân, phạm vi và người phê duyệt. Không dùng một tolerance tùy tiện để che sai lệch.

### 7.4. Regression test

Regression test xác nhận thay đổi mới không làm hỏng chức năng đang hoạt động:

- Dashboard khác dùng chung semantic model.
- KPI đã được chứng nhận.
- Filter và drill-through cũ.
- Export và scheduled report.
- RLS/OLS của các nhóm người dùng.
- Hiệu năng truy vấn trọng yếu.

Khi model dùng chung cho nhiều report, kiểm tra dependency trước khi phát hành.

### 7.5. UAT và sign-off

UAT cần kịch bản cụ thể:

| Kịch bản | Kết quả mong đợi | Người xác nhận |
|---|---|---|
| Xem Net Sales theo tháng | Khớp metric definition và control total | Metric Owner |
| Lọc theo khu vực | Chỉ hiển thị dữ liệu thuộc phạm vi | Business Reviewer |
| Drill xuống dòng hàng | Grain và tổng không bị nhân bản | BI QA / Data Steward |
| Người dùng Sales North | Chỉ xem dữ liệu được cấp | Data Owner / Security |
| Mở dashboard sau refresh | Số liệu và timestamp cập nhật đúng | Report Owner |
| Export theo quyền | Không xuất được trường ngoài quyền | Security / QA |

Sign-off cần ghi người xác nhận, version, ngày, phạm vi kiểm thử và ngoại lệ còn mở.

### 7.6. Performance test

Với dashboard quan trọng, đo:

- Thời gian mở trang.
- Thời gian chạy query.
- Thời gian refresh.
- Số dòng/cột đọc.
- Tải lên database hoặc gateway.
- Hành vi khi nhiều người dùng đồng thời.

So sánh trong điều kiện tương đương và ghi baseline. Không đánh giá hiệu năng bằng một lần chạy duy nhất nếu cache hoặc tải hệ thống có thể thay đổi.

### 7.7. Security test

Kiểm tra bằng tài khoản thuộc từng nhóm:

- Viewer và Editor.
- Người dùng thuộc từng region/domain.
- Người không có quyền.
- Người có quyền Build hoặc export.
- Danh tính credentials của data source.

Xác minh RLS/OLS ở tầng thực thi dữ liệu. Không chỉ kiểm tra filter đang hiển thị trên dashboard.

## 8. CI/CD và quản lý phiên bản

### 8.1. Source of truth

Các tài sản dạng mã nên được quản lý trong version control khi nền tảng hỗ trợ:

- SQL transformation.
- DAX hoặc model definition ở dạng source.
- LookML.
- Script triển khai.
- Metadata và manifest cấu hình không chứa secret.
- Tài liệu release và test.

Không phải mọi dashboard đều có thể biểu diễn đầy đủ bằng file text. Với nội dung dạng nhị phân hoặc chỉnh sửa qua giao diện, cần dùng lịch sử phiên bản, export artifact hoặc cơ chế deployment được nền tảng hỗ trợ.

### 8.2. Branch và pull request

Một luồng đơn giản:

~~~text
main
  |
  +-- feature/net-sales-adjustment
  |
  +-- fix/region-filter
~~~

Quy tắc:

- Feature branch cho thay đổi riêng.
- Pull request ghi mục tiêu, phạm vi và ảnh hưởng.
- Reviewer kiểm tra logic và bảo mật.
- Merge vào nhánh phát hành sau khi đạt.
- Gắn version/tag cho release candidate.
- Không commit secret hoặc file export chứa dữ liệu nhạy cảm.

### 8.3. Pipeline tự động

Một pipeline có thể gồm:

1. Kiểm tra format và cấu trúc.
2. Chạy unit test cho SQL/logic.
3. Kiểm tra schema và dependency.
4. Đóng gói artifact.
5. Deploy lên TEST.
6. Chạy integration và regression test.
7. Chờ UAT approval.
8. Deploy lên PROD theo lịch.
9. Chạy smoke test và ghi kết quả.

Các bước cần hỗ trợ thủ công như phê duyệt nghiệp vụ hoặc cấp quyền phải có điểm kiểm soát rõ. Tự động hóa không đồng nghĩa bỏ qua phê duyệt.

### 8.4. Promotion cùng artifact

Tốt nhất là build một release candidate và promotion cùng artifact qua các môi trường, chỉ thay cấu hình môi trường được phép.

Nếu build lại riêng ở mỗi môi trường, có nguy cơ code hoặc model khác nhau dù cùng số version. Khi nền tảng buộc phải publish lại, ghi nhận version nguồn và so sánh artifact sau mỗi lần triển khai.

## 9. Quản lý thay đổi database và semantic model

### 9.1. Thay đổi schema

Các thay đổi như đổi tên cột, xóa field, đổi kiểu dữ liệu hoặc thay khóa có thể làm hỏng nhiều report.

Trước khi triển khai:

- Kiểm tra lineage và dependency.
- Xác định consumer của bảng/view.
- Đánh giá backward compatibility.
- Có kế hoạch migration.
- Thử trên TEST/UAT.
- Chỉ loại bỏ cột cũ sau khi consumer đã chuyển đổi.

### 9.2. Thay đổi tương thích ngược

Một thay đổi additive như thêm cột mới thường ít rủi ro hơn đổi tên hoặc xóa cột đang dùng. Tuy nhiên, thêm cột cũng có thể ảnh hưởng SELECT *, mapping tự động hoặc export.

Khi cần thay đổi breaking:

1. Tạo field/view mới.
2. Duy trì field cũ trong giai đoạn chuyển tiếp nếu có thể.
3. Cập nhật consumer.
4. Xác nhận không còn dependency cũ.
5. Gỡ field cũ theo release riêng.

### 9.3. Semantic model và metric version

Nếu thay đổi công thức KPI làm thay đổi ý nghĩa, ghi version và effective date. Xác định có cần tính lại lịch sử hay hiển thị hai phiên bản metric trong giai đoạn chuyển đổi.

Không để dashboard cũ và mới dùng cùng tên nhưng khác logic mà không có mô tả.

## 10. Kế hoạch phát hành và rollback

### 10.1. Release plan

Một release plan nên có:

| Trường | Nội dung |
|---|---|
| Release ID | Mã phát hành |
| Scope | Model, report, pipeline và cấu hình thay đổi |
| Version | Phiên bản artifact |
| Owner | Release Owner |
| Approver | Người duyệt nghiệp vụ/kỹ thuật |
| Window | Thời gian triển khai |
| Dependencies | Data source, schema, gateway, model |
| Test evidence | Unit, integration, UAT, security, performance |
| Rollback trigger | Điều kiện phải quay lui |
| Rollback method | Các bước khôi phục |
| Communication | Người nhận thông báo |
| Monitoring | KPI vận hành cần theo dõi |

### 10.2. Khi nào cần rollback?

Ví dụ điều kiện kích hoạt:

- Dashboard không truy cập được sau phát hành.
- KPI trọng yếu sai ngoài tolerance.
- RLS/OLS cho phép người dùng xem dữ liệu ngoài phạm vi.
- Refresh thất bại liên tục hoặc vượt SLA.
- Query gây tải bất thường lên nguồn.
- Report phụ thuộc bị lỗi hàng loạt.
- Notification hoặc scheduled delivery gửi nhầm audience.

Ngưỡng cụ thể phải được xác định trước trong release plan. Không chờ tới khi người dùng báo lỗi mới quyết định rollback.

### 10.3. Rollback nội dung và rollback dữ liệu là hai việc khác nhau

Khôi phục dashboard hoặc semantic model về version trước không tự động hoàn tác thay đổi database hoặc pipeline.

Cần phân biệt:

- Artifact rollback: trả report/model về phiên bản trước.
- Configuration rollback: khôi phục endpoint, parameter hoặc quyền.
- Data rollback: phục hồi dữ liệu hoặc xử lý lại batch.
- Schema rollback: khôi phục schema hoặc dùng migration tương thích.
- Access rollback: thu hồi quyền mới hoặc khôi phục policy trước.

Với dữ liệu đã ghi đè hoặc migration phá hủy, có thể cần restore từ backup hoặc chạy compensating migration. Không giả định thao tác undo luôn khả dụng.

### 10.4. Trình tự rollback

1. Kích hoạt release incident và thông báo người chịu trách nhiệm.
2. Dừng promotion hoặc lịch chạy gây lỗi nếu an toàn.
3. Xác định phạm vi artifact, dữ liệu và người dùng bị ảnh hưởng.
4. Khôi phục artifact/configuration đã biết là tốt.
5. Phục hồi dữ liệu/schema nếu cần theo runbook.
6. Kiểm tra kết nối, quyền, refresh và KPI.
7. Chạy smoke test và đối soát.
8. Thông báo trạng thái cho audience.
9. Ghi nguyên nhân và kế hoạch sửa trước lần release tiếp theo.

### 10.5. Hotfix

Hotfix là thay đổi khẩn cấp để xử lý lỗi Production. Hotfix vẫn cần:

- Mã change/incident.
- Phạm vi tối thiểu.
- Người phê duyệt theo mức rủi ro.
- Kiểm tra bắt buộc trước và sau deploy.
- Ghi lại vào source of truth.
- Đồng bộ lại nhánh phát triển để tránh mất thay đổi.

Không để hotfix chỉ tồn tại trong Production mà không được đưa về nhánh chính.

## 11. Monitoring sau triển khai

### 11.1. Theo dõi kỹ thuật

- Refresh success/failure.
- Thời gian refresh.
- Query latency.
- Gateway hoặc connector health.
- Lỗi xác thực.
- Dung lượng và concurrency.
- Job, schedule và pipeline status.

### 11.2. Theo dõi nghiệp vụ

- Tổng KPI so với baseline.
- Dữ liệu mới nhất đã đến chưa.
- Chênh lệch theo ngày/khu vực.
- Tỷ lệ bản ghi lỗi hoặc bị loại.
- Các báo cáo phụ thuộc có hiển thị đúng không.

### 11.3. Hypercare

Sau một release lớn, có thể áp dụng giai đoạn hypercare với:

- Người trực xử lý.
- Kênh tiếp nhận lỗi.
- Dashboard monitoring.
- Lịch rà soát ngắn hơn.
- Tiêu chí kết thúc hypercare.

Không cần hypercare dài cho mọi thay đổi nhỏ. Chọn theo mức ảnh hưởng và độ phức tạp.

## 12. Áp dụng theo nền tảng BI

Tính năng, license và quy trình triển khai thay đổi theo phiên bản và cấu hình tenant. Dùng các mô tả sau như nguyên tắc tổ chức, sau đó xác minh chức năng cụ thể trong môi trường thực tế.

### 12.1. Power BI

Có thể tổ chức DEV/TEST/PROD bằng các workspace riêng và sử dụng deployment pipelines khi tenant/capacity/license hỗ trợ.

Cần kiểm tra:

- Semantic model và report được promotion đúng thứ tự.
- Data source parameters hoặc cấu hình kết nối được ánh xạ đúng môi trường.
- Credentials và gateway connection phù hợp.
- Workspace roles và app audience không bị mở rộng ngoài dự kiến.
- Refresh schedule và RLS/OLS hoạt động sau deployment.
- Version/source được lưu và có thể tái triển khai.

Deployment pipeline giúp quản lý promotion nhưng không tự động bảo đảm dữ liệu, credentials, quyền và UAT đều đúng. Kiểm thử từng phần sau deployment.

### 12.2. Tableau

Có thể tách site hoặc project theo môi trường và dùng quy trình promotion cho workbook, view và published data source. Một số tổ chức dùng content migration hoặc API/script để chuyển nội dung; khả năng và yêu cầu cấp phép phụ thuộc phiên bản.

Cần kiểm tra:

- Workbook và published data source đúng version.
- Connection và credentials trỏ đúng nguồn.
- Extract refresh và schedule hoạt động.
- Project permissions và user filters đúng.
- Link tới workbook/view chuẩn được cập nhật.
- Các dependency và data source được chuyển cùng hoặc theo thứ tự phù hợp.

Không chỉ sao chép workbook rồi bỏ qua published data source mà nó đang tham chiếu.

### 12.3. Looker

Looker hỗ trợ quy trình phát triển dựa trên Git và Development Mode trong các cấu hình phù hợp. Developer có thể làm việc trên nhánh, kiểm tra thay đổi rồi deploy lên môi trường người dùng theo quy trình.

Cần kiểm tra:

- Branch và commit đã được review.
- LookML validation và content validation phù hợp.
- Model/Explore và quyền truy cập đúng.
- Connection trỏ đúng database/schema.
- PDT hoặc lịch cập nhật hoạt động theo cấu hình.
- Dashboard và Look phụ thuộc không bị lỗi.
- Quy trình deploy/rollback theo khả năng của instance.

Không deploy trực tiếp thay đổi chưa review chỉ vì query chạy trong Development Mode.

### 12.4. Looker Studio

Looker Studio không có cùng mô hình promotion môi trường như mọi nền tảng BI khác. Có thể tạo bản DEV/TEST/PROD bằng bản sao report được quản lý, thư mục Drive riêng, quy ước tên và data source tương ứng.

Cần kiểm tra:

- Report copy có đúng connector và data source không.
- Credentials mode và owner của nguồn có đúng không.
- Quyền Drive/report và quyền data source được kiểm tra riêng.
- Filter, parameter, blend và calculated field hoạt động.
- Lịch gửi hoặc chia sẻ report không gửi bản thử nghiệm cho người dùng chính thức.
- Link Production được công bố sau UAT.

Không coi việc copy report là một quy trình release đầy đủ nếu chưa kiểm tra data source, credentials và audience.

### 12.5. Excel và Google Sheets

Với workbook, có thể dùng thư mục riêng cho Working, Test và Published; lưu trên SharePoint/OneDrive hoặc Google Drive có kiểm soát; dùng version history và quy trình review.

Cần kiểm tra:

- Query connection và named range trỏ đúng nguồn.
- Power Query parameter hoặc cấu hình kết nối đúng môi trường.
- PivotTable/Data Model refresh thành công.
- Công thức và named range không bị mất.
- Sheet ẩn, dữ liệu cache và comment không làm lộ thông tin.
- Quyền file, folder và link chia sẻ đúng audience.
- Bản Published có owner và ngày cập nhật.

Không dùng bản sao workbook trên máy cá nhân làm nguồn phát hành chính thức.

## 13. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| DEV sửa nhưng PROD không đổi | Chưa promotion hoặc nhầm artifact | Kiểm tra release version và deployment log |
| PROD dùng nguồn TEST | Parameter hoặc connection mapping sai | Kiểm tra endpoint sau deploy và chạy smoke test |
| UAT đạt nhưng PROD lỗi quyền | Group, identity hoặc policy khác nhau | Test bằng tài khoản PROD tương đương |
| Refresh thất bại sau deploy | Credentials, gateway hoặc schema không đúng | Kiểm tra identity, connection và dependency |
| Dashboard thay đổi ngoài dự kiến | Deploy nhầm branch hoặc artifact chưa chốt | Dùng release candidate/tag cố định |
| TEST gửi email cho người dùng thật | Recipient hoặc schedule dùng cấu hình PROD | Dùng mailbox giả lập và tắt delivery mặc định |
| Dữ liệu cá nhân xuất hiện trong DEV | Sao chép dữ liệu PROD không kiểm soát | Dùng synthetic/masked data và rà soát bản sao |
| KPI sai sau promotion | Logic measure hoặc model không cùng version | Kiểm tra artifact, metric version và đối soát |
| Rollback không khôi phục được dữ liệu | Chỉ backup report, không có kế hoạch schema/data | Tách rollback artifact, config, schema và data |
| Hotfix bị mất ở lần deploy sau | Không merge lại vào source of truth | Backport/fix-forward vào nhánh chính |
| Workspace PROD có nhiều editor | Quyền triển khai và quyền sử dụng bị trộn | Tách consumer, developer và admin |
| Không biết release nào đang chạy | Thiếu version và release log | Gắn release ID, commit và timestamp |

## 14. Checklist nghiệm thu tách môi trường và phát hành

### 14.1. Ranh giới môi trường

- [ ] DEV, TEST, UAT và PROD có mục đích rõ.
- [ ] Workspace/project/site và naming được chuẩn hóa.
- [ ] Quyền developer, reviewer và consumer được tách.
- [ ] Credentials và service identity phù hợp từng môi trường.
- [ ] Data source endpoint và schema không bị trỏ nhầm.
- [ ] Dữ liệu DEV/TEST được masking hoặc synthetic khi cần.
- [ ] TEST không vô tình gửi notification hoặc ghi dữ liệu vào hệ thống thật.

### 14.2. Promotion và kiểm thử

- [ ] Có release candidate/version cố định.
- [ ] Dependency và thứ tự triển khai được xác định.
- [ ] Unit, integration và regression test đạt.
- [ ] Data reconciliation có bằng chứng.
- [ ] UAT có sign-off của người có thẩm quyền.
- [ ] RLS/OLS, export và credentials được kiểm thử.
- [ ] Hiệu năng và refresh đạt tiêu chí.
- [ ] Smoke test sau promotion đạt.

### 14.3. Rollback và vận hành

- [ ] Có release plan và rollback trigger.
- [ ] Có artifact/configuration version trước đó.
- [ ] Schema/data migration có kế hoạch phục hồi riêng.
- [ ] Có người chịu trách nhiệm và kênh incident.
- [ ] Monitoring và alert được bật.
- [ ] Release log và change record được lưu.
- [ ] Hotfix được đưa lại source of truth.
- [ ] Audience được thông báo đúng thời điểm.

## 15. Bài tập thực hành

Một doanh nghiệp có dashboard doanh thu dùng chung cho Sales và Finance. Nhóm BI đang phát triển phiên bản mới với các thay đổi:

- Thêm measure Net Sales có trừ khoản hoàn trả.
- Thêm filter khu vực.
- Thay nguồn dữ liệu từ bảng staging sang curated view.
- Cập nhật quyền để Sales Manager chỉ xem khu vực được giao.
- Lên lịch refresh mỗi ngày.
- Report hiện tại đang được lãnh đạo sử dụng trên Production.

Hãy giả định doanh nghiệp có DEV, TEST, UAT và PROD. Các bài độc lập trừ khi đề bài yêu cầu dùng cùng tình huống.

### Bài 1 — Xác định mục đích môi trường

Nêu việc nào được thực hiện ở DEV, TEST, UAT và PROD. Giải thích vì sao không sửa dashboard đang sử dụng trực tiếp trên PROD.

### Bài 2 — Thiết kế ranh giới

Đề xuất workspace/project, nhóm người dùng, data source và credentials cho bốn môi trường. Nêu cách tránh TEST gửi email hoặc ghi dữ liệu vào hệ thống thật.

### Bài 3 — Chuẩn bị dữ liệu kiểm thử

Đề xuất dữ liệu cần có để kiểm tra Net Sales sau hoàn trả, filter khu vực và giao dịch biên kỳ. Nêu cách bảo vệ dữ liệu khách hàng trong DEV/TEST.

### Bài 4 — Lập quy trình promotion

Viết các bước từ chốt release candidate ở DEV tới triển khai PROD. Xác định artifact, dependency, người duyệt và bằng chứng cần lưu.

### Bài 5 — Xây dựng bộ kiểm thử

Lập ít nhất tám test case gồm logic KPI, filter, refresh, RLS, quyền export, kết nối nguồn, regression và hiệu năng. Nêu kết quả mong đợi và người xác nhận.

### Bài 6 — Phân tích sự cố sau deploy

Sau khi deploy, dashboard PROD kết nối được nhưng Net Sales cao hơn control 6% và Sales Manager North xem được dữ liệu South. Nêu thứ tự điều tra, biện pháp khống chế và điều kiện rollback.

### Bài 7 — Lập rollback plan

Giả sử release mới đổi cả semantic model và schema view. Viết rollback plan bao gồm artifact, configuration, schema/data và quyền. Nêu cách xác minh sau rollback.

### Bài 8 — So sánh nền tảng

Chọn Power BI, Tableau, Looker hoặc Looker Studio. Mô tả cách tổ chức DEV/TEST/PROD theo khả năng nền tảng và các phần phải kiểm tra thủ công.

## 16. Gợi ý tự đối chiếu

### Bài 1

- DEV: tạo measure Net Sales, filter khu vực, cập nhật model và kết nối curated view trên dữ liệu dev.
- TEST: kiểm tra SQL/model, số liệu hoàn trả, refresh, filter, RLS, export và regression.
- UAT: Sales và Finance xác nhận KPI, cách dùng filter, số liệu và audience.
- PROD: triển khai phiên bản đã duyệt, kiểm tra smoke test và theo dõi refresh.

Không sửa trực tiếp PROD vì thay đổi chưa qua kiểm tra có thể ảnh hưởng quyết định đang diễn ra, thiếu bằng chứng và khó khôi phục.

### Bài 2

Một phương án:

| Thành phần | DEV | TEST | UAT | PROD |
|---|---|---|---|---|
| Workspace | BI-DEV | BI-TEST | BI-UAT | BI-PROD |
| Data source | dev curated schema | test curated schema | UAT snapshot | production curated view |
| Identity | dev reader | test reader | uat reader | prod service identity |
| Audience | Developers | QA | Business reviewers | Approved consumers |
| Delivery | Tắt | Mailbox giả lập | Nhóm UAT | Lịch chính thức |

Dùng recipient giả lập, tắt schedule mặc định ở DEV/TEST và không cấp quyền ghi vào hệ thống nghiệp vụ thật.

### Bài 3

Bộ test nên có:

- Đơn Paid không hoàn trả.
- Đơn có hoàn trả toàn phần.
- Đơn có hoàn trả một phần.
- Đơn bị hủy hoặc chưa đủ điều kiện ghi nhận.
- Nhiều dòng hàng trong cùng đơn.
- Giao dịch sát biên ngày/tháng.
- Giao dịch đến muộn.
- Khu vực North và South.
- Người dùng thuộc hai khu vực khác nhau.

Dùng synthetic data hoặc dữ liệu đã masking. Nếu UAT cần số liệu gần thực tế, chỉ dùng tập dữ liệu được phê duyệt, giới hạn người truy cập và thời hạn.

### Bài 4

1. Chốt branch/commit và release ID.
2. Kiểm tra dependency của curated view, semantic model và report.
3. Build artifact và cấu hình không chứa secret.
4. Deploy TEST, chạy integration/regression/security/performance test.
5. Ghi test evidence và xử lý lỗi.
6. Deploy UAT, Metric Owner/Report Owner xác nhận KPI và trải nghiệm.
7. Ghi sign-off, release plan và rollback plan.
8. Promotion lên PROD trong release window.
9. Kiểm tra endpoint, credentials, RLS, refresh và smoke test.
10. Theo dõi hypercare và đóng release khi đạt.

### Bài 5

Ví dụ test case:

| Test | Kết quả mong đợi | Người xác nhận |
|---|---|---|
| Net Sales không hoàn trả | Gross − Discount | Metric Owner |
| Hoàn trả một phần | Trừ đúng số tiền hoàn trả được ghi nhận | Metric Owner |
| Hoàn trả toàn phần | Net Sales theo chính sách bằng 0 hoặc giá trị điều chỉnh tương ứng | Finance |
| Filter North/South | Mỗi vùng chỉ hiển thị số liệu đúng vùng | QA |
| Refresh hằng ngày | Hoàn tất trong SLA và timestamp cập nhật | BI Operations |
| RLS Sales Manager North | Không truy cập dữ liệu South kể cả qua drill/export | Security/QA |
| Export | Chỉ có field và dòng được phép | Security/QA |
| Curated view connection | Không trỏ staging hoặc endpoint DEV | Developer/Platform Admin |
| Regression dashboard Finance | KPI và filter hiện có không bị hỏng | Report Owner |
| Performance | Thời gian tải trong ngưỡng đã thống nhất | BI QA |

### Bài 6

Thứ tự xử lý:

1. Tạm dừng promotion hoặc hạn chế truy cập dashboard bị ảnh hưởng.
2. Kiểm tra release version, endpoint và metric definition.
3. Đối soát row count, distinct order, gross, discount, returns và net theo ngày/khu vực.
4. Kiểm tra join fan-out, trạng thái và logic hoàn trả.
5. Kiểm tra RLS identity, mapping user-to-region và quyền export.
6. Nếu dữ liệu hoặc quyền có rủi ro, rollback hoặc disable report theo runbook đã duyệt.
7. Sau khống chế, sửa ở DEV/TEST, chạy lại test và UAT.
8. Chỉ phát hành lại khi KPI và quyền đều đạt.

Lỗi RLS cho phép xem vùng khác là điều kiện nghiêm trọng; không chờ điều tra xong toàn bộ mới hạn chế truy cập.

### Bài 7

Rollback plan cần có:

- Artifact: version semantic model/report trước release.
- Configuration: endpoint, parameter, credentials reference và refresh schedule trước đó.
- Schema: migration ngược hoặc giữ tương thích view cũ.
- Data: backup/snapshot hoặc quy trình reprocess nếu migration đã thay đổi dữ liệu.
- Access: policy RLS/OLS và audience trước release.
- Verification: smoke test, đối soát KPI, kiểm tra người dùng đại diện và refresh.
- Communication: thông báo sự cố, trạng thái và thời gian khôi phục.

Khôi phục report cũ không đủ nếu view hoặc schema cũ đã bị xóa. Cần kiểm tra dependency trước khi release để rollback có thể thực hiện.

### Bài 8

Ví dụ Power BI:

- Tách workspace DEV, TEST/UAT và PROD theo chính sách tổ chức.
- Dùng deployment pipelines nếu license/capacity hỗ trợ.
- Cấu hình source parameters và credentials theo từng stage.
- Kiểm tra gateway, refresh, app audience và RLS/OLS sau promotion.
- Lưu release ID, commit và test evidence.
- Xác minh bằng tài khoản người dùng thực tế.

Nếu dùng Tableau, Looker hoặc Looker Studio, ánh xạ sang project/site, Git/Development Mode hoặc bản report được quản lý. Không giả định mọi nền tảng có cùng pipeline; ghi rõ bước thủ công và người chịu trách nhiệm.

**Ghi nhớ:** Tách môi trường là tách mục đích, dữ liệu, quyền, cấu hình và quy trình phát hành. Giữ logic nghiệp vụ nhất quán, promotion một phiên bản đã chốt, kiểm thử bằng dữ liệu và danh tính đại diện, yêu cầu sign-off trước PROD, rồi theo dõi và chuẩn bị rollback. Môi trường riêng chỉ có tác dụng khi ranh giới được thực thi và mọi thay đổi đều có thể truy vết.

