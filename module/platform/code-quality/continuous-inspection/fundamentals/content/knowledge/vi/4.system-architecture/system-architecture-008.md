# Phân biệt công cụ độc lập, dịch vụ tự quản lý và dịch vụ đám mây

Khi đưa continuous inspection vào quy trình phát triển, nhóm cần chọn cách cung cấp công cụ phân tích và nơi lưu trữ, quản lý kết quả. Một số nhóm chỉ cần công cụ dòng lệnh chạy trong IDE hoặc CI. Nhóm khác cần một dịch vụ tập trung để quản lý rule, quality profile, quality gate và lịch sử phân tích. Dịch vụ đó có thể được tổ chức tự vận hành trong hạ tầng của mình hoặc sử dụng dưới dạng dịch vụ đám mây do nhà cung cấp quản lý.

Ba mô hình có cách phân chia trách nhiệm, luồng dữ liệu và chi phí vận hành khác nhau. Lựa chọn phù hợp phụ thuộc quy mô nhóm, yêu cầu bảo mật, khả năng vận hành, tích hợp CI/SCM, nhu cầu báo cáo và mức độ kiểm soát cần thiết. Bài học này thuộc phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, tập trung vào cách chọn kiến trúc để áp dụng rule, quality profile, quality gate và theo dõi coverage, duplication, complexity một cách nhất quán.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt công cụ phân tích độc lập, dịch vụ tự quản lý và dịch vụ đám mây.
- Nhận diện các thành phần thường có trong kiến trúc continuous inspection.
- Mô tả luồng từ mã nguồn đến kết quả phân tích và quality gate.
- So sánh trách nhiệm vận hành, bảo mật, tích hợp, khả năng mở rộng và chi phí của từng mô hình.
- Đánh giá nơi xử lý mã nguồn, metadata và báo cáo trước khi chọn dịch vụ.
- Chọn mô hình hoặc cách kết hợp phù hợp với ràng buộc của dự án.

## 2. Ba mô hình triển khai

### Công cụ độc lập (standalone tool)

Công cụ độc lập là chương trình phân tích có thể chạy trực tiếp trên máy lập trình viên hoặc trong một job CI mà không bắt buộc phải kết nối tới một máy chủ quản lý phân tích trung tâm. Công cụ có thể là CLI, plugin IDE hoặc bộ phân tích được gọi từ script build. Kết quả thường được xuất ra terminal, file báo cáo hoặc định dạng mà pipeline có thể đọc.

Ví dụ, một job CI gọi linter và bộ phân tích tĩnh, sau đó lưu báo cáo dạng JSON hoặc SARIF làm artifact. Nhóm có thể dùng trạng thái exit code để làm job thất bại khi phát hiện điều kiện không đạt.

Đặc điểm thường gặp:

- Cài đặt và chạy gần với mã nguồn hoặc môi trường build.
- Phản hồi nhanh, dễ tích hợp vào script, hook và IDE.
- Có thể hoạt động trong mạng nội bộ hoặc môi trường hạn chế kết nối.
- Nhóm chịu trách nhiệm cài đặt, cập nhật phiên bản, quản lý cấu hình và tập hợp kết quả giữa các lần chạy.
- Khả năng quản lý tập trung, lịch sử dài hạn và dashboard phụ thuộc vào hệ thống bổ sung mà nhóm xây dựng hoặc tích hợp.

“Độc lập” mô tả cách công cụ có thể thực thi mà không cần dịch vụ phân tích trung tâm. Nó không có nghĩa công cụ nhất thiết phải miễn phí, mã nguồn mở, hoặc không bao giờ gửi dữ liệu ra ngoài. Cần kiểm tra giấy phép, cách hoạt động của plugin và chính sách telemetry của từng sản phẩm.

### Dịch vụ tự quản lý (self-managed service)

Dịch vụ tự quản lý là hệ thống phân tích tập trung do tổ chức cài đặt và vận hành trên hạ tầng mà tổ chức kiểm soát, chẳng hạn máy chủ tại trung tâm dữ liệu, máy ảo hoặc cụm trong cloud account riêng. Nhóm phát triển chạy scanner trong IDE hoặc CI rồi gửi kết quả về dịch vụ. Dịch vụ lưu trữ dự án, rule, quality profile, quality gate, issue và lịch sử phân tích.

Đặc điểm thường gặp:

- Tổ chức kiểm soát vị trí triển khai, mạng, lưu trữ, chính sách truy cập và lịch nâng cấp.
- Có thể tập trung cấu hình và kết quả của nhiều repository, nhóm và pipeline.
- Có thể kết nối với SCM, hệ thống CI, xác thực doanh nghiệp và công cụ quản lý công việc qua mạng nội bộ.
- Tổ chức chịu trách nhiệm về hạ tầng, bản vá, backup, phục hồi, giám sát, dung lượng, tính sẵn sàng và nâng cấp.
- Cần người có chuyên môn vận hành dịch vụ và xử lý sự cố.

Self-managed không nhất thiết có nghĩa phải đặt máy chủ vật lý tại văn phòng. Một dịch vụ chạy trên hạ tầng cloud do chính tổ chức sở hữu và quản trị vẫn có thể là self-managed. Điểm phân biệt chính là ai chịu trách nhiệm vận hành nền tảng và ai kiểm soát môi trường triển khai.

### Dịch vụ đám mây (cloud service / SaaS)

Dịch vụ đám mây dạng SaaS được nhà cung cấp vận hành trên hạ tầng của họ. Tổ chức đăng ký dịch vụ, cấu hình tổ chức và dự án, cấp quyền truy cập, kết nối SCM/CI, sau đó gửi dữ liệu phân tích theo cơ chế sản phẩm hỗ trợ.

Đặc điểm thường gặp:

- Nhà cung cấp quản lý phần lớn hạ tầng, cập nhật nền tảng, tính sẵn sàng và mở rộng dịch vụ.
- Nhóm có thể bắt đầu nhanh mà không phải dựng và bảo trì máy chủ phân tích riêng.
- Dễ tiếp cận dashboard và quản lý tập trung qua giao diện web.
- Tổ chức vẫn chịu trách nhiệm về quyền truy cập, cấu hình rule, quality gate, token, tích hợp và việc chọn dữ liệu được gửi lên.
- Cần đánh giá nơi lưu trữ và xử lý dữ liệu, khu vực địa lý, điều khoản dịch vụ, thời hạn lưu trữ, quy trình xóa dữ liệu và yêu cầu tuân thủ.

Sử dụng SaaS không tự động có nghĩa toàn bộ mã nguồn được tải lên nhà cung cấp. Một số kiến trúc chỉ gửi kết quả, metadata hoặc một phần dữ liệu; một số loại scanner cần tải hoặc xử lý mã trong môi trường nhất định. Phải xác minh tài liệu kỹ thuật và chính sách dữ liệu của sản phẩm cụ thể trước khi kết luận.

## 3. Kiến trúc tham chiếu của continuous inspection

Một hệ thống thường có các thành phần logic sau, dù cách đóng gói khác nhau giữa công cụ:

| Thành phần | Vai trò |
|---|---|
| **Repository / SCM** | Lưu mã nguồn, commit, branch và thông tin thay đổi để xác định phạm vi phân tích. |
| **IDE hoặc local scanner** | Cung cấp phản hồi khi lập trình viên viết mã hoặc chạy kiểm tra cục bộ. |
| **CI pipeline** | Điều phối build, test, scanner và các bước kiểm tra khi có commit hoặc PR. |
| **Analysis engine / scanner** | Đọc mã, áp dụng rule, thu thập kết quả và tạo báo cáo phân tích. |
| **Analysis service** | Quản lý project, rule, quality profile, quality gate, issue và lịch sử nếu kiến trúc có máy chủ tập trung. |
| **Database / storage** | Lưu cấu hình, kết quả và dữ liệu lịch sử theo thiết kế của dịch vụ. |
| **PR integration / dashboard** | Hiển thị trạng thái gate, báo cáo, chú thích và xu hướng cho nhóm. |

Luồng điển hình khi PR được tạo:

```mermaid
flowchart TD
    A[Developer sửa mã và push branch] --> B[SCM phát sự kiện PR]
    B --> C[CI checkout mã và xác định baseline]
    C --> D[Build và test]
    D --> E[Scanner chạy với quality profile]
    E --> F[Phân tích mã và tạo kết quả]
    F --> G[Analysis service hoặc bộ xử lý báo cáo]
    G --> H[Đánh giá quality gate]
    H --> I[Trạng thái và báo cáo trên PR]
    I --> J[Developer và reviewer xử lý cảnh báo]
```

Trong mô hình độc lập, bước xử lý kết quả có thể nằm ngay trong job CI: công cụ tạo báo cáo và pipeline kiểm tra exit code hoặc áp dụng script để quyết định trạng thái. Trong mô hình có dịch vụ tập trung, scanner gửi kết quả lên analysis service; dịch vụ tính toán hoặc lưu kết quả, áp dụng quality gate và cung cấp trạng thái cho CI/PR theo tích hợp của sản phẩm.

Một sản phẩm có thể kết hợp nhiều mô hình. Ví dụ, scanner là CLI chạy trong runner của tổ chức, còn nơi lưu trữ và dashboard là SaaS. Hoặc scanner chạy trong CI nội bộ và gửi kết quả đến dịch vụ self-managed. Vì vậy, hãy phân loại riêng nơi chạy scanner, nơi xử lý/lưu kết quả và bên chịu trách nhiệm vận hành từng thành phần.

## 4. So sánh ba mô hình

| Tiêu chí | Công cụ độc lập | Dịch vụ tự quản lý | Dịch vụ đám mây |
|---|---|---|---|
| Vị trí thực thi | Máy cá nhân hoặc runner CI. | Scanner trên máy cá nhân/runner; dịch vụ trên hạ tầng tổ chức. | Scanner theo kiến trúc nhà cung cấp hỗ trợ; nền tảng SaaS do nhà cung cấp vận hành. |
| Quản lý cấu hình | Thường qua file cấu hình, script hoặc thiết lập IDE; cần đồng bộ giữa repository. | Tập trung trên dịch vụ, có thể gắn profile/gate theo project. | Tập trung qua tenant hoặc tổ chức trên nền tảng SaaS. |
| Lịch sử và dashboard | Cần artifact hoặc hệ thống bổ sung. | Dịch vụ lưu lịch sử và cung cấp dashboard. | Thường có sẵn trong dịch vụ. |
| Vận hành nền tảng | Nhóm quản lý cài đặt và cập nhật công cụ ở từng môi trường. | Tổ chức quản lý hạ tầng và ứng dụng. | Nhà cung cấp quản lý hạ tầng và nền tảng; khách hàng quản lý cấu hình sử dụng. |
| Kiểm soát môi trường | Cao tại nơi chạy, nhưng kết quả phân tán nếu không có hệ thống tổng hợp. | Cao đối với vị trí triển khai, mạng và lưu trữ. | Phụ thuộc tính năng, hợp đồng và cấu hình của nhà cung cấp. |
| Khởi đầu | Thường đơn giản cho một repository hoặc nhóm nhỏ. | Cần chuẩn bị hạ tầng, cài đặt và vận hành. | Thường nhanh nếu đáp ứng yêu cầu kết nối và chính sách dữ liệu. |
| Mở rộng | Mở rộng bằng runner, script hoặc hệ thống báo cáo bổ sung. | Tổ chức phải lập kế hoạch năng lực và mở rộng dịch vụ. | Nhà cung cấp quản lý phần lớn khả năng mở rộng; giới hạn phụ thuộc gói dịch vụ. |
| Chi phí cần tính | License nếu có, thời gian tích hợp và bảo trì script. | Hạ tầng, lưu trữ, nhân lực vận hành, license và dự phòng. | Subscription/usage, tích hợp, quản trị tenant và chi phí phụ trợ. |

Không có mô hình tốt nhất cho mọi trường hợp. Công cụ độc lập phù hợp khi cần phản hồi cục bộ và kiểm tra gọn. Dịch vụ tự quản lý phù hợp khi cần nền tảng tập trung nhưng phải kiểm soát môi trường. SaaS phù hợp khi muốn giảm gánh nặng vận hành nền tảng và các yêu cầu dữ liệu, mạng, hợp đồng cho phép.

## 5. Trách nhiệm vận hành và quản trị

Chọn mô hình cũng là chọn cách phân chia trách nhiệm. Nếu không chỉ rõ chủ sở hữu, các việc như nâng cấp scanner, xử lý token hết hạn hoặc backup dữ liệu có thể bị bỏ sót.

| Hoạt động | Công cụ độc lập | Dịch vụ tự quản lý | Dịch vụ đám mây |
|---|---|---|---|
| Cài đặt scanner và tích hợp CI | Nhóm phát triển / DevEx. | Nhóm phát triển / DevEx. | Nhóm phát triển / DevEx theo hướng dẫn nhà cung cấp. |
| Quản lý phiên bản scanner | Nhóm phát triển / DevEx. | Nhóm phát triển / DevEx; phối hợp tương thích với server. | Nhóm phát triển / DevEx theo ma trận tương thích được hỗ trợ. |
| Vận hành máy chủ phân tích | Không có máy chủ trung tâm bắt buộc. | Platform / SRE / đội vận hành. | Nhà cung cấp. |
| Backup và phục hồi dữ liệu dịch vụ | Chỉ cần nếu nhóm tự xây dựng nơi lưu trữ. | Đội vận hành của tổ chức. | Nhà cung cấp theo cam kết; khách hàng cần hiểu khả năng xuất và khôi phục dữ liệu. |
| Rule, profile và gate | Chủ sở hữu chất lượng mã / DevEx qua cấu hình. | Chủ sở hữu chất lượng mã cấu hình; đội vận hành duy trì nền tảng. | Chủ sở hữu chất lượng mã cấu hình trong tenant. |
| Tài khoản, token và quyền truy cập | Nhóm quản lý secret trong từng môi trường. | Tổ chức quản lý xác thực, secret và phân quyền. | Tổ chức quản lý danh tính, token và quyền; nhà cung cấp vận hành lớp nền tảng. |
| Sự cố nền tảng | Nhóm xử lý môi trường chạy công cụ. | Đội vận hành của tổ chức. | Nhà cung cấp xử lý nền tảng; khách hàng xử lý tích hợp và cấu hình của mình. |

Nên ghi rõ các trách nhiệm này trong mô hình vận hành hoặc tài liệu service ownership. Ví dụ, đội Platform chịu trách nhiệm cập nhật server và backup; đội DevEx quản lý phiên bản scanner trong pipeline; nhóm phát triển chịu trách nhiệm sửa issue và duy trì test; chủ sở hữu bảo mật rà soát quyền và dữ liệu được gửi đi.

## 6. Bảo mật và luồng dữ liệu

Kết quả phân tích chất lượng có thể chứa thông tin nhạy cảm. Báo cáo issue có thể tiết lộ cấu trúc hệ thống, tên module, đường dẫn nội bộ, đoạn mã liên quan hoặc điểm yếu bảo mật. Token tích hợp SCM và CI cũng có thể cấp quyền truy cập rộng nếu cấu hình không đúng.

Trước khi chọn mô hình, hãy lập sơ đồ dữ liệu và trả lời các câu hỏi sau:

- **Dữ liệu nào được xử lý?** Mã nguồn, diff, tên repository, branch, commit, kết quả issue, coverage report, log, thông tin người dùng hay metadata dự án?
- **Dữ liệu được xử lý ở đâu?** Máy lập trình viên, runner CI, máy chủ nội bộ, VPC riêng hay hạ tầng nhà cung cấp?
- **Dữ liệu nào rời khỏi mạng tổ chức?** Chỉ metadata, báo cáo hay cả mã nguồn? Có file tạm hoặc log nào được tải lên không?
- **Ai có thể truy cập?** Developer, reviewer, quản trị viên, nhà cung cấp hoặc hệ thống tích hợp?
- **Dữ liệu được giữ bao lâu?** Có cơ chế xóa, export, backup và khôi phục không?
- **Secret được quản lý thế nào?** Token có quyền tối thiểu, thời hạn phù hợp, được lưu trong secret manager và có thể thu hồi không?

### Các biện pháp cần xem xét

1. **Giới hạn quyền.** Dùng token riêng cho từng integration, cấp đúng phạm vi repository và quyền cần thiết. Tránh dùng tài khoản cá nhân có quyền quản trị làm token CI.
2. **Bảo vệ đường truyền và lưu trữ.** Xác minh mã hóa kết nối, cơ chế mã hóa dữ liệu lưu trữ và cách quản lý khóa theo yêu cầu của tổ chức.
3. **Kiểm soát truy cập.** Tích hợp SSO/SCIM nếu có, áp dụng vai trò phù hợp và rà soát quyền định kỳ.
4. **Kiểm soát dữ liệu.** Xác minh data residency, thời hạn lưu trữ, telemetry, subprocessors và quy trình xóa dữ liệu theo hợp đồng/chính sách.
5. **Bảo vệ log và artifact.** Không đưa secret, source code ngoài phạm vi cần thiết hoặc chi tiết lỗ hổng vào log công khai của pipeline.
6. **Theo dõi audit.** Lưu lại thay đổi rule, quality profile, quality gate, quyền truy cập và các ngoại lệ quan trọng.

Với SaaS, cần đánh giá điều khoản xử lý dữ liệu và cấu hình thực tế thay vì chỉ dựa vào tên gọi “cloud”. Với self-managed, việc dữ liệu ở trong hạ tầng tổ chức không tự động bảo đảm an toàn; tổ chức vẫn cần vá lỗi, phân quyền, giám sát, backup và bảo vệ mạng. Với công cụ độc lập, cần xem xét cả báo cáo artifact và dữ liệu mà plugin/CLI gửi ra ngoài.

## 7. Tích hợp với IDE, CI, SCM và quality gate

Mô hình triển khai không thay đổi mục tiêu chất lượng: rule và cách diễn giải kết quả phải nhất quán ở những điểm kiểm tra quan trọng.

### IDE và máy lập trình viên

IDE thường dùng plugin hoặc local analyzer để đưa cảnh báo đến gần thời điểm viết mã. Nếu có analysis service, plugin có thể đồng bộ rule hoặc lấy thông tin dự án từ server. Nếu dùng công cụ độc lập, nhóm cần quản lý cấu hình và phiên bản plugin để kết quả không lệch đáng kể so với CI.

### CI và PR

CI là nơi thực hiện kiểm tra có thể tái lập trên môi trường được kiểm soát. Pipeline thường checkout đúng branch và baseline, chạy build/test, gọi scanner, sau đó công bố báo cáo hoặc gửi kết quả đến analysis service. Tích hợp PR hiển thị trạng thái quality gate để người viết và reviewer biết điều kiện nào chưa đạt.

### Sau merge

Sau khi merge, pipeline trên nhánh chính có thể chạy phân tích để cập nhật báo cáo tổng thể và baseline mới. Dịch vụ tập trung thuận tiện cho dashboard và theo dõi xu hướng coverage, duplication, complexity. Nếu chỉ dùng công cụ độc lập, nhóm cần lưu artifact và tổng hợp dữ liệu theo cách riêng để có thể so sánh giữa các lần chạy.

### Giữ kết quả nhất quán

- Dùng phiên bản scanner và cấu hình tương thích với dịch vụ phân tích.
- Quản lý rule và quality profile có kiểm soát; thông báo thay đổi ảnh hưởng tới dự án.
- Xác định đúng source, test, mã sinh tự động và thư mục loại trừ.
- Cấu hình SCM/baseline để đánh giá mã mới chính xác.
- Đặt quality gate tập trung vào điều kiện đo được và có ý nghĩa với dự án.
- Lưu artifact hoặc lịch sử đủ lâu để điều tra và so sánh xu hướng.

## 8. Ưu điểm và rủi ro theo từng mô hình

### Công cụ độc lập

**Phù hợp khi:** nhóm nhỏ, một vài repository, cần kiểm tra nhanh trong IDE hoặc CI, môi trường không thể gửi dữ liệu ra ngoài, hoặc muốn bắt đầu với các rule cơ bản.

**Rủi ro cần quản lý:** cấu hình dễ phân tán giữa repository; phiên bản công cụ có thể lệch giữa máy; báo cáo và issue có thể không có lịch sử tập trung; nhóm phải tự xây dựng dashboard, tổng hợp kết quả và cơ chế quality gate nếu cần.

### Dịch vụ tự quản lý

**Phù hợp khi:** tổ chức cần quản lý tập trung nhiều nhóm và repository, yêu cầu kiểm soát vị trí dữ liệu hoặc mạng, cần tích hợp xác thực nội bộ và có đội vận hành đủ năng lực.

**Rủi ro cần quản lý:** dịch vụ có thể trở thành điểm phụ thuộc chung; cần dự phòng dung lượng và tính sẵn sàng; nâng cấp server có thể đòi hỏi nâng cấp scanner; backup không được kiểm chứng có thể làm mất lịch sử; vận hành tốn thời gian nếu không có chủ sở hữu rõ ràng.

### Dịch vụ đám mây

**Phù hợp khi:** tổ chức muốn triển khai nhanh, không muốn vận hành máy chủ phân tích, cần khả năng mở rộng theo nhu cầu và các điều khoản dữ liệu đáp ứng chính sách.

**Rủi ro cần quản lý:** phụ thuộc kết nối và nhà cung cấp; giới hạn gói dịch vụ, quota hoặc tính năng có thể ảnh hưởng pipeline; thay đổi dịch vụ nằm một phần ngoài quyền kiểm soát; cần kế hoạch cho export dữ liệu, thay đổi hợp đồng, gián đoạn dịch vụ và khả năng chuyển nhà cung cấp.

Không nên chọn chỉ dựa trên số lượng tính năng. Hãy đánh giá tổng chi phí sở hữu (TCO), bao gồm license/subscription, hạ tầng, nhân lực, thời gian tích hợp, hỗ trợ, lưu trữ, bảo mật và chi phí gián đoạn.

## 9. Ví dụ kiến trúc trong một tổ chức

Giả sử một tổ chức có nhiều repository, pipeline CI tập trung và yêu cầu kiểm soát truy cập theo nhóm. Nhóm Platform muốn có dashboard chất lượng chung; nhóm phát triển cần phản hồi ngay trong IDE và trên PR.

Một phương án có thể là:

1. Developer chạy plugin hoặc CLI tương thích với quality profile của tổ chức.
2. Khi tạo PR, CI runner lấy mã, test và chạy scanner.
3. Scanner gửi kết quả tới dịch vụ phân tích tập trung.
4. Dịch vụ áp dụng quality profile và quality gate, lưu issue và lịch sử.
5. Tích hợp SCM hiển thị trạng thái gate và báo cáo trong PR.
6. Sau merge, pipeline nhánh chính cập nhật kết quả tổng thể; dashboard giúp theo dõi coverage, duplication và complexity.

Nếu dữ liệu không được phép rời khỏi môi trường kiểm soát, tổ chức có thể cân nhắc self-managed trong mạng riêng. Nếu chính sách cho phép SaaS và đội Platform muốn giảm gánh nặng vận hành, có thể dùng SaaS với scanner chạy trong runner của tổ chức nếu sản phẩm hỗ trợ. Nếu nhu cầu chỉ là lint và một số rule cục bộ, công cụ độc lập có thể đáp ứng mà không cần triển khai dịch vụ tập trung ngay.

```mermaid
flowchart LR
    DEV[Developer / IDE] --> SCM[SCM: repository và PR]
    SCM --> CI[CI runner]
    CI --> SCAN[Scanner]
    SCAN --> SVC[Analysis service]
    SVC --> DB[(Analysis storage)]
    SVC --> GATE[Quality gate]
    GATE --> PR[PR status / report]
    SVC --> DASH[Dashboard và xu hướng]
```

Sơ đồ là kiến trúc tham chiếu. Trong một sản phẩm cụ thể, scanner và service có thể được gộp, một số dữ liệu có thể xử lý ngay trong CI, hoặc kết quả được gửi qua một integration agent. Cần kiểm tra tài liệu triển khai của sản phẩm trước khi biến sơ đồ khái niệm thành cấu hình thực tế.

## 10. Cách lựa chọn mô hình

Hãy đánh giá theo thứ tự sau:

1. **Xác định yêu cầu dữ liệu và tuân thủ.** Có được gửi mã hoặc kết quả ra ngoài tổ chức không? Có yêu cầu vùng lưu trữ, lưu giữ, audit hoặc xóa dữ liệu không?
2. **Xác định nhu cầu tập trung.** Một nhóm chỉ cần linter cục bộ hay nhiều nhóm cần chung profile, gate, dashboard và lịch sử?
3. **Đánh giá năng lực vận hành.** Tổ chức có đội ngũ chịu trách nhiệm nâng cấp, backup, giám sát và xử lý sự cố cho dịch vụ self-managed không?
4. **Đánh giá tích hợp.** Scanner có hoạt động với ngôn ngữ, build system, CI, SCM, IDE và quy trình PR đang dùng không?
5. **Đánh giá quy mô và độ sẵn sàng.** Pipeline cần chạy bao nhiêu phân tích đồng thời? Hệ thống có cần HA, khả năng phục hồi và SLA nào?
6. **Tính tổng chi phí.** Bao gồm chi phí nền tảng, license, nhân lực, tích hợp, bảo mật và chuyển đổi trong tương lai.
7. **Thử nghiệm với một nhóm đại diện.** Đo thời gian pipeline, độ hữu ích của cảnh báo, độ ổn định tích hợp và mức độ dễ vận hành trước khi mở rộng.

Một quyết định có thể kết hợp nhiều mô hình. Ví dụ, dùng CLI độc lập để kiểm tra nhanh trước commit, đồng thời gửi phân tích PR đến một dịch vụ tập trung. Điều quan trọng là xác định rõ nguồn sự thật cho rule, quality profile, quality gate và lịch sử kết quả để các nhóm không nhận các quyết định mâu thuẫn.

## 11. Checklist trước khi triển khai

### Kiến trúc và trách nhiệm

- [ ] Đã xác định scanner chạy ở đâu và kết quả được xử lý/lưu ở đâu.
- [ ] Đã xác định ai vận hành từng thành phần và ai sở hữu cấu hình chất lượng.
- [ ] Đã xác định cơ chế khi dịch vụ hoặc kết nối bị gián đoạn.
- [ ] Đã đánh giá năng lực mở rộng, backup, phục hồi và giám sát nếu có dịch vụ tập trung.

### Dữ liệu và bảo mật

- [ ] Đã liệt kê dữ liệu được xử lý và dữ liệu rời khỏi mạng tổ chức.
- [ ] Đã kiểm tra data residency, thời hạn lưu trữ, telemetry và điều khoản xử lý dữ liệu.
- [ ] Token có quyền tối thiểu, được lưu an toàn và có thể thu hồi.
- [ ] Quyền truy cập, audit và chính sách xóa dữ liệu đã được xác định.

### Tích hợp và chất lượng

- [ ] Scanner tương thích với IDE, CI, SCM và ngôn ngữ của dự án.
- [ ] Rule, quality profile và quality gate có chủ sở hữu rõ ràng.
- [ ] Baseline và phạm vi mã mới được cấu hình chính xác.
- [ ] Coverage, duplication, complexity được báo cáo theo phạm vi có ý nghĩa.
- [ ] Kết quả trên PR và nhánh chính có thể truy vết và so sánh.

### Chi phí và vận hành

- [ ] Đã tính subscription/license, hạ tầng, nhân lực và chi phí hỗ trợ.
- [ ] Có quy trình nâng cấp scanner và dịch vụ.
- [ ] Có phương án xử lý khi nhà cung cấp thay đổi tính năng, quota hoặc điều khoản.
- [ ] Có kế hoạch xuất dữ liệu và chuyển đổi nếu cần thay mô hình.

## 12. Kết luận

Công cụ độc lập giúp nhóm bắt đầu với kiểm tra cục bộ và CI đơn giản. Dịch vụ tự quản lý cung cấp nền tảng tập trung với quyền kiểm soát môi trường cao hơn, đi kèm trách nhiệm vận hành của tổ chức. Dịch vụ đám mây giảm công việc quản lý nền tảng nhưng đòi hỏi đánh giá kỹ dữ liệu, hợp đồng, quyền truy cập và mức độ phụ thuộc nhà cung cấp.

Để continuous inspection hoạt động bền vững, hãy xem toàn bộ kiến trúc từ nơi scanner chạy, nơi kết quả được xử lý và lưu trữ, đến cách quality gate phản hồi về PR. Chọn mô hình phù hợp với ràng buộc thực tế, phân công trách nhiệm rõ ràng và giữ rule, quality profile, baseline cùng quality gate nhất quán giữa các điểm kiểm tra.
