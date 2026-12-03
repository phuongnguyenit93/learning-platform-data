# Subcontractor risk

Trong chương **Vendor risk**, rủi ro nhà thầu phụ là rủi ro phát sinh khi nhà cung cấp hoặc đối tác sử dụng một tổ chức khác để thực hiện toàn bộ hay một phần dịch vụ, xử lý dữ liệu, vận hành hệ thống hoặc hỗ trợ hoạt động của tổ chức. Nhà thầu phụ có thể nằm ở nhiều tầng trong chuỗi cung ứng, khiến tổ chức không trực tiếp lựa chọn hoặc nhìn thấy đầy đủ những bên đang tiếp cận dữ liệu và tài sản của mình.

Trong module **SECURITY_GOVERNANCE_RISK**, quản trị rủi ro nhà thầu phụ giúp tổ chức hiểu dịch vụ thực sự được cung cấp qua những bên nào, dữ liệu đi qua đâu, ai có quyền truy cập, nghĩa vụ được chuyển tiếp ra sao và ai chịu trách nhiệm khi xảy ra sự cố. Quản lý nhà cung cấp chính là chưa đủ nếu nhà cung cấp đó tiếp tục thuê ngoài mà không có minh bạch, điều kiện phê duyệt và cơ chế giám sát. Tổ chức cần kiểm soát chuỗi phụ thuộc theo mức độ rủi ro, đồng thời duy trì khả năng điều tra, khắc phục và kết thúc quan hệ một cách an toàn.

## 1. Subcontractor risk là gì?

**Subcontractor risk (rủi ro nhà thầu phụ)** là khả năng một nhà thầu phụ hoặc bên tiếp tục thuê ngoài không đáp ứng yêu cầu, bị xâm phạm, gián đoạn hoặc thay đổi hoạt động, từ đó ảnh hưởng đến dịch vụ, dữ liệu, hệ thống, nghĩa vụ hay mục tiêu của tổ chức sử dụng dịch vụ.

Một nhà cung cấp chính có thể thuê một đơn vị khác để:
- Lưu trữ hoặc sao lưu dữ liệu.
- Vận hành trung tâm dữ liệu, hạ tầng mạng hoặc nền tảng cloud.
- Phát triển, kiểm thử, bảo trì hoặc hỗ trợ phần mềm.
- Cung cấp nhân sự hỗ trợ, tổng đài hoặc dịch vụ xử lý nghiệp vụ.
- Giám sát an ninh, phân tích log hoặc ứng cứu sự cố.
- Xử lý thanh toán, xác minh danh tính hoặc phân tích dữ liệu.
- Vận chuyển thiết bị, tiêu hủy phương tiện lưu trữ hoặc quản lý tài sản.

Rủi ro có thể xuất hiện ở bất kỳ tầng nào. Ví dụ, tổ chức ký hợp đồng với nhà cung cấp SaaS; nhà cung cấp SaaS sử dụng cloud provider để lưu trữ dữ liệu; cloud provider lại thuê đơn vị hỗ trợ vận hành tại một địa điểm khác. Dù tổ chức chỉ ký hợp đồng với SaaS provider, dữ liệu và dịch vụ vẫn phụ thuộc vào các bên ở tầng dưới.

Rủi ro nhà thầu phụ không chỉ là rủi ro bảo mật. Nó còn gồm tính sẵn sàng, toàn vẹn, quyền riêng tư, tuân thủ, chất lượng, khả năng phục hồi, tập trung, địa lý và khả năng thoát dịch vụ.

## 2. Phân biệt subcontractor, fourth party và supply chain

Thuật ngữ cần được định nghĩa thống nhất trong chính sách và hợp đồng. Cách gọi có thể khác nhau giữa các ngành, nhưng quan hệ và trách nhiệm cần được mô tả rõ.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Third party | Bên ngoài có quan hệ trực tiếp với tổ chức | Nhà cung cấp SaaS ký hợp đồng với doanh nghiệp |
| Primary vendor / main provider | Nhà cung cấp chính chịu trách nhiệm cung cấp dịch vụ theo hợp đồng | Công ty vận hành nền tảng SaaS |
| Subcontractor | Bên do nhà cung cấp chính thuê để thực hiện một phần công việc | Đơn vị hỗ trợ kỹ thuật do SaaS provider thuê |
| Fourth party | Cách gọi bên ở tầng tiếp theo trong chuỗi cung ứng của nhà cung cấp | Cloud provider được subcontractor sử dụng |
| nth party | Bên ở tầng sâu hơn trong chuỗi | Đơn vị vận hành hạ tầng cho cloud provider |
| Subprocessor | Bên xử lý dữ liệu cá nhân thay mặt cho processor hoặc theo chuỗi xử lý | Đơn vị phân tích hoặc lưu trữ dữ liệu được thuê lại |
| Supply chain | Toàn bộ mạng lưới các bên, thành phần và dịch vụ góp phần tạo ra dịch vụ | Nhà phát triển, cloud, CDN, SOC và nhà thầu hỗ trợ |

Một bên có thể vừa là subcontractor về mặt hợp đồng, vừa là subprocessor theo vai trò xử lý dữ liệu. Cần xác định vai trò thực tế, quyền quyết định, dữ liệu được xử lý và quan hệ hợp đồng thay vì chỉ dựa trên nhãn.

## 3. Vì sao rủi ro nhà thầu phụ quan trọng?

Việc thuê ngoài tạo ra các điểm phụ thuộc mà tổ chức có thể không trực tiếp kiểm soát. Một sự cố ở tầng sâu có thể lan truyền đến nhiều khách hàng hoặc nhiều dịch vụ.

Các lý do cần quản lý:

1. **Khả năng nhìn thấy hạn chế:** tổ chức có thể không biết đầy đủ bên nào đang xử lý dữ liệu hoặc vận hành thành phần dịch vụ.
2. **Quyền kiểm soát gián tiếp:** nhà cung cấp chính có thể không có quyền kỹ thuật hoặc hợp đồng đủ mạnh để buộc nhà thầu phụ khắc phục.
3. **Lan truyền sự cố:** một nhà thầu phụ dùng chung có thể ảnh hưởng đồng thời nhiều nhà cung cấp và khách hàng.
4. **Rủi ro dữ liệu:** dữ liệu có thể được sao chép, chuyển vùng hoặc xử lý bởi bên chưa được đánh giá.
5. **Khoảng trống nghĩa vụ:** điều khoản trong hợp đồng chính không được truyền xuống các tầng dưới.
6. **Khó điều tra:** log, bằng chứng và nhân sự liên quan có thể nằm ở nhiều tổ chức.
7. **Gián đoạn dịch vụ:** sự cố tài chính, nhân sự, công nghệ hoặc địa lý của nhà thầu phụ có thể ảnh hưởng dịch vụ chính.
8. **Khó thay thế:** chuỗi phụ thuộc sâu có thể làm tăng thời gian và chi phí chuyển đổi.
9. **Rủi ro tập trung:** nhiều dịch vụ có thể cùng phụ thuộc một cloud, thư viện, nhà cung cấp định danh hoặc đơn vị vận hành.
10. **Khó kết thúc quan hệ:** dữ liệu, bản sao lưu, tài khoản và kết nối có thể còn tồn tại sau khi hợp đồng chính kết thúc.

Một hợp đồng với nhà cung cấp chính không tự động chứng minh mọi nhà thầu phụ đều tuân thủ. Tổ chức cần xác định cơ chế mà nhà cung cấp chính lựa chọn, thẩm định, ràng buộc và giám sát các bên đó.

## 4. Phạm vi quản lý nhà thầu phụ

Phạm vi cần dựa trên ảnh hưởng của nhà thầu phụ đến dữ liệu, hệ thống, dịch vụ và nghĩa vụ của tổ chức. Không nhất thiết mọi bên trong chuỗi đều cần thẩm định trực tiếp ở cùng mức độ, nhưng các bên trọng yếu phải được nhận diện và quản lý.

Các chiều phạm vi gồm:

- **Dịch vụ:** phần việc nhà thầu phụ thực hiện và mức độ thiết yếu đối với dịch vụ chính.
- **Dữ liệu:** loại dữ liệu được truy cập, lưu trữ, truyền, sao lưu hoặc phân tích.
- **Tài sản:** hệ thống, mạng, ứng dụng, thiết bị, khóa và thông tin xác thực.
- **Quyền truy cập:** quyền quản trị, truy cập từ xa, truy cập production hoặc hỗ trợ khẩn cấp.
- **Địa điểm:** quốc gia, vùng cloud, trung tâm dữ liệu và nơi nhân sự truy cập.
- **Nhà thầu sâu hơn:** bên tiếp tục được thuê lại và vai trò của họ.
- **Thời gian:** thời điểm bắt đầu, thay đổi, gia hạn và kết thúc việc tham gia.
- **Nghĩa vụ:** yêu cầu pháp lý, hợp đồng, khách hàng và chính sách có liên quan.

Nên ưu tiên các nhà thầu phụ có quyền truy cập dữ liệu nhạy cảm, vận hành thành phần trọng yếu, xử lý khối lượng lớn, nằm ở khu vực có yêu cầu pháp lý đặc thù hoặc khó thay thế.

## 5. Mô hình chuỗi dịch vụ và luồng dữ liệu

Để hiểu rủi ro, cần mô tả cách dịch vụ được tạo ra và dữ liệu đi qua từng bên. Một sơ đồ chỉ thể hiện nhà cung cấp chính thường chưa đủ.

Ví dụ:

~~~mermaid
flowchart TD
    A["Tổ chức sử dụng dịch vụ"] --> B["Nhà cung cấp SaaS"]
    B --> C["Cloud provider"]
    B --> D["SOC thuê ngoài"]
    C --> E["Nhà thầu vận hành hạ tầng"]
    B --> F["Dịch vụ hỗ trợ khách hàng"]
    F --> G["Đơn vị xử lý ticket thuê ngoài"]
    C --> H["Dịch vụ sao lưu"]
~~~

Sơ đồ cần làm rõ:
- Dữ liệu nào được chuyển cho mỗi bên?
- Bên nào lưu trữ, xử lý, quản trị hoặc có thể truy cập?
- Có dữ liệu bản sao, log, cache hoặc bản sao lưu không?
- Luồng dữ liệu đi qua vùng địa lý nào?
- Bên nào kiểm soát khóa mã hóa?
- Ai có thể truy cập môi trường production?
- Bên nào chịu trách nhiệm khi phát hiện sự cố?
- Có luồng dữ liệu ngược về tổ chức hoặc sang nhà cung cấp khác không?

Không nên giả định nhà thầu phụ chỉ xử lý dữ liệu mà nhà cung cấp chính đã mô tả. Cần xác minh luồng dữ liệu thực tế, bao gồm telemetry, log, dữ liệu hỗ trợ và bản sao lưu.

## 6. Xây dựng inventory nhà thầu phụ

Inventory giúp tổ chức biết ai tham gia chuỗi cung ứng, dịch vụ nào phụ thuộc vào họ và mức độ rủi ro ra sao.

Mỗi bản ghi nên có:
- Subcontractor ID và tên pháp lý.
- Primary vendor liên quan.
- Dịch vụ hoặc thành phần được thực hiện.
- Mô tả vai trò và trách nhiệm.
- Dữ liệu được truy cập hoặc xử lý.
- Tài sản, hệ thống và môi trường liên quan.
- Quyền truy cập và phương thức kết nối.
- Địa điểm hoạt động và lưu trữ dữ liệu.
- Nhà thầu phụ sâu hơn nếu có.
- Mức trọng yếu và tier.
- Ngày bắt đầu và ngày kết thúc tham gia.
- Căn cứ thông báo hoặc phê duyệt.
- Kết quả due diligence và phát hiện.
- Trạng thái giám sát, ngoại lệ và hành động.
- Ngày đánh giá gần nhất và ngày rà soát tiếp theo.

Inventory cần liên kết với Third-party Register, Contract Register, Asset Register, Data Inventory, Risk Register và danh mục quyền truy cập. Mã định danh ổn định giúp truy xuất từ nhà cung cấp chính đến các bên ở tầng sâu.

Cần xác định ai chịu trách nhiệm cập nhật inventory. Nhà cung cấp chính có thể phải khai báo và thông báo thay đổi; vendor manager hoặc TPRM function kiểm tra tính đầy đủ; business owner xác nhận ảnh hưởng đến dịch vụ.

## 7. Phân tầng mức độ trọng yếu của nhà thầu phụ

Mức thẩm định và giám sát cần tương xứng với tác động nếu nhà thầu phụ thất bại hoặc bị xâm phạm.

Các yếu tố đánh giá:
1. Mức nhạy cảm và khối lượng dữ liệu.
2. Quyền truy cập vào production hoặc hệ thống đặc quyền.
3. Mức độ thiết yếu của thành phần đối với dịch vụ.
4. Khả năng thay thế và thời gian phục hồi.
5. Mức phụ thuộc của nhiều dịch vụ vào cùng nhà thầu phụ.
6. Địa điểm xử lý và nghĩa vụ pháp lý liên quan.
7. Khả năng nhà thầu phụ tiếp tục thuê ngoài.
8. Lịch sử sự cố và chất lượng khắc phục.
9. Mức độ kiểm soát mà nhà cung cấp chính có thể áp đặt.
10. Khả năng cung cấp evidence và hỗ trợ điều tra.

Một mô hình phân tầng tham khảo:

| Tier | Đặc điểm | Ví dụ | Cách quản lý |
|---|---|---|---|
| Tier 1 — Trọng yếu | Có quyền truy cập dữ liệu nhạy cảm, vận hành thành phần thiết yếu hoặc có thể gây tác động lớn | Cloud hosting production, đơn vị xử lý dữ liệu khách hàng, SOC xử lý cảnh báo trọng yếu | Phê duyệt trước, thẩm định sâu, điều khoản flow-down, giám sát chặt và kế hoạch thay thế |
| Tier 2 — Cao | Hỗ trợ hệ thống quan trọng hoặc truy cập dữ liệu có kiểm soát | Nhà thầu bảo trì ứng dụng, dịch vụ sao lưu | Đánh giá theo miền, bằng chứng, rà soát định kỳ |
| Tier 3 — Trung bình | Phạm vi hạn chế, dữ liệu ít nhạy cảm hoặc có phương án thay thế | Đơn vị hỗ trợ nghiệp vụ | Thẩm định cơ bản, điều khoản chuẩn và giám sát theo kỳ |
| Tier 4 — Thấp | Không truy cập dữ liệu/hệ thống quan trọng và ít ảnh hưởng đến dịch vụ | Nhà cung cấp phụ trợ không tiếp xúc dữ liệu | Ghi nhận và sàng lọc đơn giản |

Tier có thể thay đổi khi vai trò, dữ liệu, quyền truy cập hoặc mức phụ thuộc thay đổi. Một nhà thầu phụ ban đầu chỉ hỗ trợ kỹ thuật có thể trở thành Tier 1 nếu được cấp quyền quản trị production.

## 8. Đánh giá rủi ro vốn có và rủi ro còn lại

Rủi ro vốn có (inherent risk) phản ánh rủi ro trước khi xét đến các kiểm soát cụ thể. Rủi ro còn lại (residual risk) là mức rủi ro sau khi xem xét kiểm soát của nhà thầu phụ, nhà cung cấp chính và tổ chức sử dụng dịch vụ.

Các kịch bản cần xem xét:
- Nhà thầu phụ truy cập dữ liệu ngoài phạm vi được phép.
- Nhân sự của nhà thầu phụ sử dụng tài khoản dùng chung hoặc không được thu hồi.
- Dữ liệu được chuyển sang địa điểm chưa được chấp thuận.
- Nhà thầu phụ bị ransomware hoặc mất khả năng vận hành.
- Bản cập nhật phần mềm hoặc thành phần chuỗi cung ứng bị xâm phạm.
- Nhà thầu phụ không thông báo sự cố kịp thời cho nhà cung cấp chính.
- Nhà thầu phụ không xóa dữ liệu sau khi kết thúc.
- Một nhà thầu phụ dùng chung tạo điểm lỗi tập trung.
- Nhà cung cấp chính không thể buộc nhà thầu phụ cung cấp bằng chứng.
- Nhà thầu phụ tiếp tục thuê bên khác mà không thông báo.

Đánh giá cần ghi:
- Kịch bản và tài sản/dịch vụ bị ảnh hưởng.
- Khả năng xảy ra và tác động.
- Kiểm soát hiện có tại từng tầng.
- Bằng chứng xác minh.
- Khoảng trống và giả định.
- Residual risk và chủ sở hữu.
- Biện pháp bổ sung, thời hạn và thẩm quyền phê duyệt.

Không nên lấy chứng nhận của nhà cung cấp chính làm bằng chứng rằng mọi nhà thầu phụ đều được bao phủ. Cần kiểm tra phạm vi báo cáo, danh sách dịch vụ, carve-out, nhà thầu phụ được bao gồm và các kiểm soát mà khách hàng phải tự thực hiện.

## 9. Due diligence đối với nhà thầu phụ

Due diligence có thể được thực hiện trực tiếp bởi tổ chức, thông qua nhà cung cấp chính hoặc kết hợp. Cách tiếp cận phụ thuộc vào mức trọng yếu, quyền hợp đồng và khả năng tiếp cận.

### 9.1. Miền thẩm định

| Miền | Nội dung cần xác minh |
|---|---|
| Quản trị | Chính sách, owner, quy trình quản lý rủi ro và trách nhiệm với nhà cung cấp |
| Danh tính và truy cập | MFA, quyền tối thiểu, tài khoản đặc quyền, rà soát và thu hồi |
| Bảo vệ dữ liệu | Phân loại, mã hóa, quản lý khóa, lưu giữ, xóa và phân tách khách hàng |
| Hạ tầng và cấu hình | Kiểm soát cloud, mạng, endpoint, hardening và quản lý thay đổi |
| Vận hành bảo mật | Vá lỗi, giám sát, logging, phát hiện và ứng phó |
| Phát triển an toàn | Quản lý mã nguồn, dependency, pipeline, kiểm thử và phát hành |
| Liên tục kinh doanh | Backup, DR, RTO/RPO, phụ thuộc và diễn tập |
| Sự cố | Thời hạn thông báo, phối hợp điều tra, bảo toàn evidence và khắc phục |
| Nhân sự | Sàng lọc phù hợp, bảo mật, đào tạo và quản lý nhân sự rời tổ chức |
| Nhà thầu sâu hơn | Khai báo, thẩm định, flow-down và giám sát |
| Tuân thủ | Nghĩa vụ pháp lý, hợp đồng, chứng nhận và báo cáo assurance |
| Khả năng duy trì | Tài chính, nhân lực, năng lực kỹ thuật và khả năng thay thế |

### 9.2. Bằng chứng cần yêu cầu

Có thể yêu cầu:
- Hồ sơ pháp nhân và mô tả dịch vụ.
- Sơ đồ kiến trúc, luồng dữ liệu và danh sách địa điểm.
- Danh sách nhà thầu phụ và vai trò.
- Chính sách, quy trình và ma trận trách nhiệm.
- Báo cáo assurance hoặc chứng nhận có phạm vi phù hợp.
- Báo cáo kiểm thử, quét lỗ hổng và khắc phục.
- Kết quả diễn tập khôi phục và ứng phó.
- Mô tả IAM, MFA, PAM và logging.
- Quy trình thông báo sự cố và đầu mối liên hệ.
- Bằng chứng xóa hoặc hoàn trả dữ liệu khi cần.

### 9.3. Xác minh thay vì chỉ dựa vào tự khai

Câu trả lời trong bảng hỏi cần được đối chiếu với bằng chứng. Cần làm rõ:
- Báo cáo có bao phủ đúng pháp nhân, dịch vụ và địa điểm không?
- Kỳ báo cáo có đủ mới không?
- Có ngoại lệ, ý kiến sửa đổi hoặc carve-out không?
- Nhà thầu phụ có nằm trong phạm vi báo cáo không?
- Các phát hiện có kế hoạch và bằng chứng khắc phục không?
- Nhà cung cấp chính có kiểm tra việc thực hiện flow-down không?

Nếu không thể thẩm định trực tiếp, cần ghi rõ nguồn thay thế và giới hạn. Với nhà thầu phụ trọng yếu, thiếu khả năng xác minh có thể là một yếu tố làm tăng residual risk hoặc điều kiện không chấp thuận.

## 10. Quyền phê duyệt và nghĩa vụ thông báo

Tổ chức cần xác định nhà cung cấp chính được tự do lựa chọn nhà thầu phụ đến đâu. Quyền này nên phụ thuộc mức rủi ro và loại dữ liệu/dịch vụ.

Các mô hình thường gặp:

| Mô hình | Cách áp dụng | Phù hợp khi |
|---|---|---|
| Phê duyệt trước (prior approval) | Nhà cung cấp phải nhận chấp thuận trước khi bổ sung hoặc thay đổi nhà thầu phụ | Dữ liệu nhạy cảm, dịch vụ trọng yếu hoặc nghĩa vụ yêu cầu kiểm soát chặt |
| Thông báo trước (prior notice) | Nhà cung cấp thông báo trước trong thời hạn đã thỏa thuận; tổ chức có quyền phản đối theo điều kiện hợp đồng | Cần minh bạch và có thời gian đánh giá |
| Danh sách đã phê duyệt | Chỉ được dùng các nhà thầu phụ có tên trong danh sách hoặc phụ lục | Chuỗi tương đối ổn định và dễ kiểm soát |
| Thông báo sau (post-change notice) | Thông báo sau khi thay đổi theo thời hạn nhất định | Chỉ phù hợp với thay đổi ít trọng yếu và có biện pháp bù đắp |

Quyền phản đối cần có quy trình xử lý. Tổ chức cần đánh giá rủi ro, yêu cầu biện pháp giảm thiểu, thay thế nhà thầu phụ hoặc chấm dứt dịch vụ nếu không đạt thỏa thuận. Không nên quy định quyền phê duyệt mà không có thời hạn phản hồi hoặc người có thẩm quyền, vì điều đó có thể làm gián đoạn hoạt động.

## 11. Flow-down — truyền nghĩa vụ xuống nhà thầu phụ

Flow-down là việc yêu cầu nhà cung cấp chính đưa các nghĩa vụ liên quan vào hợp đồng hoặc thỏa thuận với nhà thầu phụ để duy trì mức bảo vệ tương ứng trong toàn chuỗi.

Các nhóm nghĩa vụ nên được truyền xuống khi phù hợp:
- Bảo mật thông tin và giới hạn mục đích sử dụng.
- Phân loại, xử lý, lưu trữ và truyền dữ liệu.
- Mã hóa và quản lý khóa.
- Quyền truy cập, MFA, quyền tối thiểu và thu hồi.
- Logging, giám sát và bảo toàn bằng chứng.
- Quản lý lỗ hổng, bản vá và thay đổi.
- Phát triển phần mềm an toàn và quản lý thành phần.
- Thông báo, phối hợp và hỗ trợ xử lý sự cố.
- Nghĩa vụ hỗ trợ audit và cung cấp bằng chứng.
- Quản lý nhân sự và bảo mật.
- Kiểm soát nhà thầu phụ sâu hơn.
- Hoàn trả, xóa dữ liệu và hỗ trợ offboarding.
- Lưu giữ hồ sơ và hợp tác với cơ quan có thẩm quyền khi áp dụng.

Không phải mọi điều khoản của hợp đồng chính đều có thể sao chép nguyên văn xuống hợp đồng phụ. Cần chuyển nghĩa vụ thành yêu cầu tương đương, có thể kiểm tra và phù hợp với vai trò của nhà thầu phụ. Ví dụ, nhà thầu phụ chỉ lưu trữ dữ liệu có thể không chịu trách nhiệm quyết định thông báo cho khách hàng cuối, nhưng cần có nghĩa vụ thông báo ngay cho nhà cung cấp chính và hỗ trợ điều tra.

Flow-down cần được kiểm tra bằng bằng chứng như điều khoản hợp đồng phụ, xác nhận của nhà cung cấp chính, kết quả rà soát hoặc báo cáo assurance. Chỉ ghi “nhà cung cấp bảo đảm các bên phụ tuân thủ” mà không có cơ chế xác minh sẽ tạo khoảng trống.

## 12. Shared responsibility trong chuỗi nhà thầu phụ

Trách nhiệm cần được xác định theo hoạt động thực tế. Nhà cung cấp chính thường chịu trách nhiệm quản lý hợp đồng và giám sát nhà thầu phụ; nhà thầu phụ chịu trách nhiệm thực hiện kiểm soát thuộc phạm vi của mình; tổ chức sử dụng dịch vụ chịu trách nhiệm về quyết định, cấu hình và nghĩa vụ thuộc phạm vi của mình.

| Hoạt động | Tổ chức sử dụng | Nhà cung cấp chính | Nhà thầu phụ |
|---|---|---|---|
| Phê duyệt dịch vụ và rủi ro | Accountable | Consulted | Informed |
| Khai báo chuỗi nhà thầu phụ | Review/approve theo hợp đồng | Accountable | Responsible cung cấp thông tin |
| Bảo vệ hạ tầng nhà thầu phụ | Oversight theo rủi ro | Accountable theo hợp đồng | Responsible vận hành |
| Cấu hình tenant của khách hàng | Accountable/Responsible | Hỗ trợ theo dịch vụ | Chỉ tham gia nếu được giao |
| Thông báo sự cố cho tổ chức | Nhận và đánh giá | Accountable truyền đạt đúng hạn | Responsible thông báo cho nhà cung cấp chính |
| Cung cấp evidence | Yêu cầu và đánh giá | Accountable điều phối | Responsible cung cấp phần thuộc phạm vi |
| Thu hồi quyền khi kết thúc | Xác nhận và giám sát | Accountable điều phối | Responsible thực hiện phần quyền của mình |

Bảng này là ví dụ. RACI chính thức phải được xây theo hợp đồng, kiến trúc, vai trò xử lý dữ liệu và mô hình dịch vụ. Tổ chức không nên mặc định việc nhà cung cấp chính chịu trách nhiệm hợp đồng đồng nghĩa tổ chức không cần giám sát.

## 13. Điều khoản hợp đồng liên quan đến nhà thầu phụ

Hợp đồng chính và phụ lục bảo mật nên mô tả rõ cách quản lý chuỗi.

Các nội dung cần xem xét:

| Nhóm điều khoản | Yêu cầu cần làm rõ |
|---|---|
| Khai báo | Danh sách nhà thầu phụ, dịch vụ, dữ liệu và địa điểm |
| Phê duyệt/thông báo | Quy trình bổ sung, thay đổi hoặc thay thế nhà thầu phụ |
| Flow-down | Nghĩa vụ bảo mật, dữ liệu, truy cập, sự cố và audit được truyền xuống |
| Trách nhiệm | Nhà cung cấp chính chịu trách nhiệm với hoạt động của nhà thầu phụ theo hợp đồng |
| Kiểm tra | Quyền nhận thông tin, báo cáo, evidence hoặc audit theo phạm vi |
| Sự cố | Thời hạn thông báo, đầu mối, nội dung và hỗ trợ điều tra |
| Dữ liệu | Mục đích, vị trí, lưu giữ, chuyển giao, hoàn trả và xóa |
| Nhà thầu sâu hơn | Điều kiện thuê tiếp, khai báo và flow-down tiếp tục |
| Thay đổi | Thông báo thay đổi sở hữu, địa điểm, dịch vụ hoặc kiểm soát |
| Khắc phục | Kế hoạch, thời hạn, bằng chứng và quyền yêu cầu hành động |
| Chấm dứt | Quyền yêu cầu thay thế, tạm dừng hoặc chấm dứt khi rủi ro không thể chấp nhận |
| Exit | Chuyển dữ liệu, thu hồi quyền, xóa bản sao và hỗ trợ chuyển đổi |

Điều khoản cần có tính khả thi. Quyền audit trực tiếp tại mọi nhà thầu phụ có thể không khả thi trong một số mô hình cloud hoặc dịch vụ dùng chung. Khi đó, cần xác định cơ chế thay thế như báo cáo độc lập, kiểm tra theo phạm vi, quyền yêu cầu thông tin và nghĩa vụ hỗ trợ khắc phục. Giới hạn của cơ chế thay thế cần được ghi nhận trong đánh giá rủi ro.

## 14. Quản lý truy cập của nhà thầu phụ

Nhân sự nhà thầu phụ có thể được cấp quyền vào hệ thống của nhà cung cấp chính hoặc tổ chức sử dụng dịch vụ. Quyền cần được giới hạn theo nhu cầu, thời hạn và phạm vi.

Các yêu cầu:
- Xác định cá nhân và tổ chức sử dụng tài khoản.
- Cấp tài khoản định danh riêng, tránh tài khoản dùng chung.
- Bật MFA và phương thức xác thực phù hợp.
- Cấp quyền tối thiểu và giới hạn theo hệ thống.
- Phê duyệt trước khi cấp quyền nhạy cảm.
- Dùng kênh truy cập từ xa được quản lý.
- Giám sát phiên truy cập và thao tác đặc quyền.
- Rà soát quyền định kỳ và theo sự kiện.
- Thu hồi ngay khi nhân sự rời dự án hoặc thay đổi vai trò.
- Kiểm tra tài khoản khẩn cấp và quyền nhà thầu phụ sâu hơn.

Tổ chức nên biết ai có thể truy cập trực tiếp hoặc gián tiếp vào dữ liệu và môi trường của mình. Nếu nhà cung cấp chính không thể cung cấp danh sách nhân sự cụ thể do mô hình vận hành, cần có cơ chế xác minh tương đương, chẳng hạn định danh phiên, log truy cập và xác nhận kiểm soát nhân sự.

## 15. Quản lý dữ liệu và vị trí xử lý

Dữ liệu có thể đi qua nhiều tổ chức và khu vực địa lý. Cần xác định dữ liệu nào được phép chuyển, ai xử lý, mục đích, vị trí và điều kiện lưu giữ.

Các câu hỏi:
- Nhà thầu phụ có truy cập dữ liệu thật hay dữ liệu đã giảm định danh?
- Có bản sao, cache, log hoặc bản sao lưu không?
- Dữ liệu được mã hóa khi truyền và khi lưu không?
- Ai kiểm soát khóa mã hóa?
- Dữ liệu có thể được chuyển sang quốc gia hoặc vùng khác không?
- Nhà thầu phụ có dùng dữ liệu cho mục đích riêng không?
- Có chia sẻ dữ liệu với bên tiếp theo không?
- Thời hạn lưu và cơ chế xóa được thực hiện thế nào?
- Có bằng chứng hoàn trả hoặc xóa khi kết thúc không?

Nếu có dữ liệu cá nhân, cần xác định vai trò của từng bên trong chuỗi xử lý và nghĩa vụ tương ứng. Việc thuê nhà thầu phụ không tự động làm mất trách nhiệm của bên kiểm soát hoặc bên xử lý chính. Các yêu cầu về chuyển dữ liệu, thông báo, quyền của chủ thể dữ liệu và lưu giữ cần được pháp chế hoặc chức năng privacy xác minh theo luật và hợp đồng áp dụng.

## 16. Giám sát nhà thầu phụ trong suốt vòng đời

Đánh giá ban đầu không đủ vì nhà thầu phụ có thể thay đổi nhân sự, địa điểm, công nghệ, nhà thầu sâu hơn và trạng thái kiểm soát.

Hoạt động giám sát gồm:
- Theo dõi danh sách và thay đổi nhà thầu phụ.
- Rà soát báo cáo assurance và chứng nhận.
- Theo dõi phát hiện, lỗ hổng và hành động khắc phục.
- Kiểm tra SLA và chất lượng dịch vụ.
- Theo dõi sự cố, cảnh báo và thông báo.
- Rà soát quyền truy cập và tài khoản.
- Kiểm tra thay đổi vị trí dữ liệu và kiến trúc.
- Theo dõi việc thực hiện flow-down.
- Rà soát kết quả kiểm tra hoặc audit.
- Đánh giá lại tier và residual risk.

Tần suất cần dựa trên mức trọng yếu và tốc độ thay đổi. Nhà thầu phụ Tier 1 có thể cần thông báo thay đổi theo sự kiện, rà soát phát hiện thường xuyên và tái thẩm định định kỳ. Nhà thầu phụ Tier thấp có thể được giám sát qua xác nhận của nhà cung cấp chính và rà soát theo chu kỳ dài hơn.

## 17. Xử lý sự cố liên quan đến nhà thầu phụ

Sự cố có thể được phát hiện bởi tổ chức, nhà cung cấp chính hoặc nhà thầu phụ. Chuỗi thông báo cần đủ ngắn để tổ chức đánh giá tác động và thực hiện nghĩa vụ của mình.

Khi có sự cố:
1. Xác định nhà thầu phụ, nhà cung cấp chính và dịch vụ bị ảnh hưởng.
2. Xác định dữ liệu, hệ thống, tài sản và khách hàng liên quan.
3. Ghi nhận thời điểm phát hiện, thời điểm xảy ra ước tính và nguồn thông tin.
4. Kích hoạt quy trình ứng phó sự cố của tổ chức.
5. Yêu cầu nhà cung cấp chính điều phối containment và bảo toàn bằng chứng.
6. Xác định nhà thầu phụ nào nắm giữ log, hệ thống hoặc dữ liệu cần điều tra.
7. Đánh giá nghĩa vụ thông báo và thời hạn áp dụng.
8. Theo dõi cập nhật, quyết định và biện pháp khắc phục.
9. Đánh giá nguyên nhân gốc và khả năng ảnh hưởng đến các dịch vụ khác.
10. Cập nhật Risk Register, Vendor Register và hồ sơ phát hiện.

Hợp đồng cần quy định nhà thầu phụ thông báo cho nhà cung cấp chính trong thời hạn đủ ngắn để nhà cung cấp chính đáp ứng nghĩa vụ với tổ chức. Không nên chỉ quy định thời hạn thông báo cho tổ chức cuối cùng mà bỏ qua thời gian truyền thông tin qua các tầng.

## 18. Quản lý thay đổi nhà thầu phụ

Thay đổi có thể làm thay đổi đáng kể rủi ro. Các sự kiện cần được thông báo và đánh giá gồm:
- Bổ sung hoặc thay thế nhà thầu phụ.
- Thay đổi dịch vụ hoặc phạm vi xử lý.
- Chuyển địa điểm lưu trữ hoặc xử lý dữ liệu.
- Thêm nhà thầu phụ sâu hơn.
- Thay đổi quyền truy cập hoặc phương thức kết nối.
- Thay đổi chủ sở hữu, sáp nhập hoặc mua lại.
- Mất chứng nhận hoặc thay đổi kết quả assurance.
- Thay đổi nhân sự vận hành trọng yếu.
- Thay đổi điều kiện tài chính hoặc năng lực cung cấp dịch vụ.

Quy trình thay đổi:
1. Nhà cung cấp chính thông báo theo điều khoản.
2. Tổ chức xác định dịch vụ, dữ liệu và tài sản bị ảnh hưởng.
3. TPRM đánh giá mức trọng yếu và rủi ro mới.
4. Security, privacy, legal và business owner xem xét phần chuyên môn.
5. Yêu cầu thẩm định bổ sung hoặc bằng chứng.
6. Phê duyệt, phản đối hoặc yêu cầu phương án thay thế.
7. Cập nhật inventory, contract, risk và control mapping.
8. Theo dõi triển khai và xác minh sau thay đổi.

Không nên cho phép nhà thầu phụ mới tiếp cận dữ liệu hoặc hệ thống trước khi điều kiện phê duyệt và kiểm soát cần thiết được đáp ứng.

## 19. Rủi ro tập trung trong chuỗi nhà thầu phụ

Một nhà thầu phụ có thể phục vụ nhiều nhà cung cấp chính. Do đó, tổ chức có thể chịu rủi ro tập trung dù các nhà cung cấp trực tiếp có vẻ độc lập.

Ví dụ:
- Nhiều SaaS provider cùng sử dụng một cloud region.
- Nhiều dịch vụ xác thực phụ thuộc cùng một identity provider.
- Nhiều ứng dụng sử dụng chung một thư viện hoặc pipeline phát hành.
- Nhiều nhà cung cấp SOC phụ thuộc cùng nguồn telemetry.
- Nhiều đơn vị xử lý dữ liệu dùng chung một nền tảng sao lưu.

Cần lập bản đồ phụ thuộc và đánh giá:
- Số dịch vụ trọng yếu phụ thuộc vào một bên.
- Mức độ tương quan của sự cố.
- Khả năng thay thế hoặc chuyển đổi.
- Thời gian phục hồi nếu nhà thầu phụ ngừng dịch vụ.
- Khả năng truy xuất và di chuyển dữ liệu.
- Phương án dự phòng độc lập.
- Mức độ tập trung địa lý và hạ tầng.

Biện pháp có thể gồm đa dạng hóa, kiến trúc dự phòng, bản sao lưu độc lập, chuẩn hóa dữ liệu xuất, phương án chuyển đổi và diễn tập. Đa dạng hóa không phải lúc nào cũng giảm rủi ro nếu tổ chức không đủ năng lực quản lý thêm nhà cung cấp; cần đánh giá cả chi phí và độ phức tạp.

## 20. Quản lý phát hiện và khắc phục

Phát hiện tại nhà thầu phụ cần được theo dõi qua nhà cung cấp chính và liên kết với rủi ro của tổ chức.

Hồ sơ phát hiện nên có:
- Finding ID và Subcontractor ID.
- Nhà cung cấp chính và dịch vụ liên quan.
- Mô tả phát hiện, nguồn và thời điểm.
- Tiêu chí hoặc điều khoản bị ảnh hưởng.
- Tài sản, dữ liệu và phạm vi liên quan.
- Mức độ nghiêm trọng và rủi ro.
- Biện pháp containment hoặc bù đắp.
- Root cause và kế hoạch khắc phục.
- Owner, thời hạn và mốc trung gian.
- Bằng chứng hoàn tất và người xác minh.
- Quyết định tiếp tục, hạn chế hoặc chấm dứt quan hệ.

Không nên đóng phát hiện khi nhà cung cấp chỉ gửi kế hoạch. Cần xác minh hành động đã triển khai và có hiệu lực. Với phát hiện nghiêm trọng hoặc lặp lại, tổ chức có thể yêu cầu kiểm tra độc lập, hạn chế quyền, tạm dừng luồng dữ liệu hoặc xem xét chấm dứt theo hợp đồng.

## 21. Gia hạn và tái thẩm định

Trước khi gia hạn dịch vụ có nhà thầu phụ, cần đánh giá lại chuỗi thay vì chỉ xem xét nhà cung cấp chính.

Nội dung rà soát:
- Danh sách nhà thầu phụ có còn chính xác?
- Có bên mới hoặc thay đổi vị trí dữ liệu không?
- Các báo cáo assurance còn hiệu lực và đúng phạm vi không?
- Có phát hiện nghiêm trọng hoặc hành động quá hạn không?
- Sự cố trong kỳ có được xử lý và rút kinh nghiệm không?
- SLA và chất lượng dịch vụ có đáp ứng không?
- Rủi ro tập trung hoặc phụ thuộc có tăng không?
- Có thể thay thế nhà thầu phụ nếu cần không?
- Điều khoản flow-down và quyền audit có còn phù hợp không?
- Residual risk có nằm trong khẩu vị và thẩm quyền phê duyệt không?

Nếu nhà cung cấp chính không thể cung cấp thông tin cần thiết hoặc nhà thầu phụ trọng yếu có rủi ro không thể chấp nhận, tổ chức cần xem xét điều kiện gia hạn, phương án thay thế hoặc kế hoạch thoát.

## 22. Offboarding và kết thúc sự tham gia của nhà thầu phụ

Nhà thầu phụ có thể ngừng tham gia trong khi hợp đồng chính vẫn tiếp tục. Vì vậy, cần quản lý cả trường hợp thay thế một nhà thầu phụ và trường hợp kết thúc toàn bộ dịch vụ.

Các bước:
1. Xác nhận ngày và phạm vi kết thúc tham gia.
2. Xác định dữ liệu, hệ thống, tài sản và quyền liên quan.
3. Thu hồi tài khoản, token, khóa, chứng thư và kết nối.
4. Hoàn trả hoặc chuyển giao dữ liệu theo thỏa thuận.
5. Xác nhận xóa dữ liệu và bản sao khi phù hợp nghĩa vụ lưu giữ.
6. Thu hồi thiết bị, tài liệu và quyền truy cập vật lý.
7. Chuyển giao kiến thức và tài liệu vận hành.
8. Xác minh nhà thầu phụ thay thế đã được thẩm định và phê duyệt.
9. Kiểm tra không còn luồng dữ liệu hoặc quyền truy cập ngoài dự kiến.
10. Cập nhật inventory, hợp đồng, risk và control register.
11. Lưu bằng chứng hoàn tất và xác nhận của nhà cung cấp chính.

Cần xử lý bản sao lưu, log, dữ liệu lưu giữ theo luật hoặc dữ liệu cần bảo toàn làm bằng chứng. Nếu chưa thể xóa ngay do chu kỳ kỹ thuật, phải ghi rõ thời hạn, biện pháp bảo vệ và cách xác minh khi hoàn tất.

## 23. Tích hợp với quản trị rủi ro và quy trình nội bộ

Quản trị subcontractor cần kết nối với các quy trình khác để không bỏ sót thay đổi hoặc hành động.

| Quy trình | Điểm tích hợp |
|---|---|
| Third-party risk management | Inventory, tier, due diligence và giám sát nhà cung cấp chính |
| Procurement | Yêu cầu khai báo nhà thầu phụ trước khi cam kết |
| Contract management | Quản lý thông báo, phê duyệt, flow-down, audit và exit |
| Privacy governance | Theo dõi subprocessor, luồng dữ liệu, địa điểm và nghĩa vụ |
| IAM / PAM | Quản lý danh tính, quyền và thu hồi truy cập |
| Change management | Đánh giá thay đổi nhà thầu phụ, kiến trúc và địa điểm |
| Incident response | Chuỗi thông báo, điều tra và phối hợp xử lý |
| Business continuity | Đánh giá phụ thuộc, thay thế và phục hồi |
| Compliance management | Mapping nghĩa vụ và điều khoản hợp đồng |
| Risk Register | Theo dõi rủi ro vốn có, residual risk và concentration |
| Audit and assurance | Evidence, quyền kiểm tra và theo dõi phát hiện |
| Asset / Data inventory | Liên kết tài sản, dữ liệu và luồng xử lý với các bên |

Mỗi thay đổi nhà thầu phụ cần tạo sự kiện cập nhật các hồ sơ liên quan. Không nên chỉ cập nhật vendor register mà bỏ qua Data Inventory, Risk Register hoặc IAM.

## 24. Hồ sơ và bằng chứng cần duy trì

Một chương trình quản lý nhà thầu phụ cần lưu bằng chứng về việc nhận diện, phê duyệt, thẩm định, giám sát và kết thúc.

| Hồ sơ | Nội dung |
|---|---|
| Subcontractor inventory | Tên, vai trò, dịch vụ, dữ liệu, địa điểm, tier và trạng thái |
| Supply-chain map | Quan hệ giữa tổ chức, nhà cung cấp chính và các tầng dưới |
| Data-flow map | Luồng dữ liệu, nơi lưu, bên xử lý và điểm chuyển |
| Due diligence record | Bảng hỏi, báo cáo, bằng chứng, phát hiện và xác minh |
| Approval / notice record | Thông báo, phản đối, phê duyệt và điều kiện |
| Contract flow-down | Điều khoản áp dụng và bằng chứng truyền nghĩa vụ |
| Responsibility matrix | Owner và trách nhiệm của từng bên |
| Access register | Tài khoản, quyền, thời hạn và log truy cập |
| Monitoring record | SLA, chứng nhận, phát hiện, sự cố và rà soát |
| Finding/action register | Hành động, owner, hạn và bằng chứng đóng |
| Incident record | Timeline, thông báo, điều tra và khắc phục |
| Exit record | Thu hồi quyền, hoàn trả/xóa dữ liệu và chuyển giao |
| Audit trail | Người cập nhật, thời điểm, thay đổi và lý do |

Evidence cần có nguồn, kỳ, phạm vi, người cung cấp và quyền truy cập phù hợp. Tài liệu nhạy cảm của nhà thầu phụ cần được lưu trong kho được phê duyệt, giới hạn người xem và tuân thủ thời hạn lưu giữ.

## 25. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Executive management | Phê duyệt chính sách, khẩu vị rủi ro và quyết định đối với rủi ro trọng yếu |
| Third-party risk function | Quản lý phương pháp, inventory, tier, đánh giá và báo cáo |
| Business owner | Chịu trách nhiệm nhu cầu, mục tiêu dịch vụ và rủi ro nghiệp vụ |
| Vendor manager | Điều phối nhà cung cấp chính và yêu cầu thông tin về nhà thầu phụ |
| Procurement | Bảo đảm quy trình mua sắm kích hoạt khai báo và thẩm định |
| Legal | Rà soát quyền phê duyệt, flow-down, trách nhiệm và chấm dứt |
| Security | Đánh giá truy cập, hạ tầng, logging, lỗ hổng và sự cố |
| Privacy / Data protection | Đánh giá vai trò xử lý, dữ liệu, địa điểm và nhà thầu phụ |
| Compliance / GRC | Mapping nghĩa vụ, theo dõi gap và bằng chứng |
| Primary vendor | Khai báo, thẩm định, ràng buộc và giám sát nhà thầu phụ |
| Subcontractor | Thực hiện kiểm soát và nghĩa vụ thuộc phạm vi của mình |
| Risk owner | Đánh giá residual risk và đề xuất xử lý |
| Internal audit | Đánh giá độc lập chương trình theo phạm vi audit |

Nhà cung cấp chính cần có trách nhiệm rõ trong việc quản lý các bên mà họ thuê. Tổ chức sử dụng dịch vụ vẫn cần xác minh rằng cơ chế này hoạt động và rủi ro còn lại được chấp nhận đúng thẩm quyền.

## 26. Chỉ số theo dõi rủi ro nhà thầu phụ

| Chỉ số | Cách đo tham khảo | Ý nghĩa |
|---|---|---|
| Tỷ lệ nhà cung cấp trọng yếu khai báo đầy đủ nhà thầu phụ | Hồ sơ có danh sách và vai trò được xác minh / tổng nhà cung cấp trọng yếu | Đo khả năng nhìn thấy chuỗi |
| Tỷ lệ nhà thầu phụ trọng yếu được thẩm định | Nhà thầu phụ Tier 1/2 có due diligence còn hiệu lực / tổng nhà thầu phụ Tier 1/2 | Đo mức bao phủ |
| Tỷ lệ thay đổi được thông báo đúng hạn | Thay đổi được thông báo theo hợp đồng / tổng thay đổi đã xác định | Đo tuân thủ thông báo |
| Tỷ lệ flow-down được xác minh | Nhà thầu phụ có bằng chứng điều khoản tương ứng / tổng nhà thầu phụ cần flow-down | Đo hiệu lực hợp đồng |
| Tỷ lệ phát hiện quá hạn | Finding quá hạn chưa đóng / tổng finding đang mở | Theo dõi tồn đọng |
| Tỷ lệ nhà thầu phụ có evidence hợp lệ | Hồ sơ có evidence đủ phạm vi và kỳ / tổng hồ sơ cần evidence | Đo khả năng kiểm chứng |
| Tỷ lệ sự cố thông báo đúng hạn | Sự cố được thông báo trong SLA / tổng sự cố thuộc phạm vi | Đo hiệu lực chuỗi thông báo |
| Tỷ lệ offboarding đầy đủ | Quan hệ kết thúc có xác minh quyền và dữ liệu / tổng quan hệ kết thúc | Đo kết thúc an toàn |
| Mức tập trung nhà thầu phụ | Số dịch vụ trọng yếu phụ thuộc cùng một bên hoặc nền tảng | Phát hiện điểm lỗi tập trung |
| Tỷ lệ tái diễn | Finding lặp lại cùng nguyên nhân / tổng finding đã đóng | Đánh giá khắc phục nguyên nhân |

Cần xác định mẫu số, nguồn dữ liệu, kỳ đo và cách xử lý nhà thầu phụ không áp dụng. Tỷ lệ khai báo cao không chứng minh inventory đầy đủ nếu tổ chức không có cách đối chiếu độc lập hoặc không kiểm tra các tầng sâu.

## 27. Ví dụ: nhà cung cấp SaaS sử dụng cloud và đơn vị hỗ trợ

Một tổ chức thuê nền tảng SaaS để quản lý hồ sơ khách hàng. Nhà cung cấp SaaS sử dụng cloud provider để lưu trữ dữ liệu và thuê đơn vị hỗ trợ kỹ thuật xử lý ticket. Đơn vị hỗ trợ có thể xem một phần thông tin khách hàng khi điều tra lỗi.

### 27.1. Nhận diện chuỗi

Tổ chức lập sơ đồ:
- Tổ chức: bên sử dụng dịch vụ và xác định dữ liệu được đưa vào.
- SaaS provider: vận hành ứng dụng, quản lý tenant và điều phối nhà thầu phụ.
- Cloud provider: cung cấp hạ tầng và lưu trữ dữ liệu.
- Support subcontractor: xử lý ticket và có thể truy cập dữ liệu theo từng trường hợp.

### 27.2. Đánh giá trọng yếu

Cloud provider được đánh giá Tier 1 vì lưu trữ dữ liệu và hỗ trợ dịch vụ production. Support subcontractor được đánh giá dựa trên khả năng xem dữ liệu, phương thức truy cập và mức độ cần thiết của hoạt động hỗ trợ.

### 27.3. Thẩm định và hợp đồng

Tổ chức yêu cầu SaaS provider:
- Khai báo tên, vai trò và địa điểm của các nhà thầu phụ.
- Cung cấp báo cáo assurance có phạm vi phù hợp.
- Xác nhận MFA, quyền tối thiểu và logging cho nhân sự hỗ trợ.
- Chứng minh điều khoản bảo mật và thông báo sự cố được truyền xuống.
- Thông báo trước khi thay đổi nhà thầu phụ hoặc địa điểm xử lý.
- Cung cấp evidence và hỗ trợ điều tra khi xảy ra sự cố.

### 27.4. Onboarding và giám sát

Tổ chức chỉ đưa dữ liệu thật vào sau khi điều kiện phê duyệt được đáp ứng. SaaS provider dùng quyền hỗ trợ theo ticket, thời hạn ngắn và ghi log. GRC theo dõi thay đổi, báo cáo assurance và phát hiện; security rà soát quyền và các phiên truy cập nhạy cảm.

### 27.5. Xử lý thay đổi

Nếu SaaS provider muốn thay đơn vị hỗ trợ bằng một công ty ở địa điểm khác, tổ chức đánh giá lại luồng dữ liệu, nghĩa vụ, quyền truy cập và điều khoản hợp đồng. Việc thay đổi chỉ được triển khai sau khi đáp ứng quy trình thông báo hoặc phê duyệt đã thống nhất.

### 27.6. Kết thúc

Khi support subcontractor không còn tham gia, SaaS provider phải thu hồi quyền, xác nhận xử lý dữ liệu hỗ trợ và cập nhật inventory. Tổ chức lưu bằng chứng xác minh và rà soát xem còn tài khoản, log hoặc bản sao dữ liệu nào cần xử lý không.

Ví dụ cho thấy nhà thầu phụ có thể không vận hành dịch vụ chính nhưng vẫn tạo rủi ro đáng kể nếu có quyền tiếp cận dữ liệu hoặc hệ thống.

## 28. Những sai lầm thường gặp

- **Chỉ quản lý nhà cung cấp ký hợp đồng:** bỏ qua các tầng dưới của chuỗi.
- **Không yêu cầu khai báo:** không biết dữ liệu và dịch vụ đi qua những bên nào.
- **Chỉ lưu tên nhà thầu phụ:** thiếu vai trò, dữ liệu, địa điểm và quyền truy cập.
- **Không đánh giá theo mức trọng yếu:** áp dụng cùng một thủ tục cho mọi bên.
- **Dựa hoàn toàn vào lời cam kết của nhà cung cấp chính:** không xác minh flow-down hoặc evidence.
- **Không có quyền thông báo/phê duyệt:** nhà cung cấp tự thay đổi chuỗi mà tổ chức không biết.
- **Flow-down chung chung:** điều khoản không chuyển thành nghĩa vụ có thể kiểm tra.
- **Không quản lý nhà thầu phụ sâu hơn:** chỉ xem tầng đầu rồi dừng.
- **Không làm rõ shared responsibility:** không biết ai thông báo, điều tra hoặc khắc phục.
- **Bỏ qua vị trí dữ liệu:** thay đổi địa điểm làm phát sinh nghĩa vụ nhưng không được đánh giá.
- **Không kiểm soát quyền truy cập:** nhân sự nhà thầu phụ giữ quyền sau khi công việc kết thúc.
- **Không giám sát thay đổi:** danh sách và báo cáo assurance đã lỗi thời.
- **Không đánh giá rủi ro tập trung:** nhiều nhà cung cấp cùng phụ thuộc một bên.
- **Đóng finding khi mới có kế hoạch:** chưa có bằng chứng hiệu lực.
- **Không kiểm tra offboarding:** dữ liệu, tài khoản và kết nối còn tồn tại.
- **Coi hợp đồng là đủ:** không kiểm tra việc thực hiện nghĩa vụ trong vận hành.

## 29. Tự kiểm tra chương trình quản lý subcontractor risk

1. Tổ chức có yêu cầu nhà cung cấp chính khai báo các nhà thầu phụ tham gia dịch vụ không?
2. Inventory có ghi vai trò, dịch vụ, dữ liệu, quyền truy cập và địa điểm không?
3. Có nhận diện nhà thầu phụ sâu hơn và các điểm phụ thuộc quan trọng không?
4. Tier có phản ánh dữ liệu, mức truy cập, tính trọng yếu và khả năng thay thế không?
5. Due diligence có xác minh báo cáo, phạm vi, kỳ, ngoại lệ và bằng chứng không?
6. Hợp đồng có quy định thông báo, phê duyệt và quyền phản đối thay đổi không?
7. Các nghĩa vụ bảo mật, dữ liệu, sự cố, audit và exit có được flow-down phù hợp không?
8. Có ma trận shared responsibility giữa tổ chức, nhà cung cấp chính và nhà thầu phụ không?
9. Quyền truy cập của nhân sự nhà thầu phụ có định danh, giới hạn, giám sát và thu hồi không?
10. Luồng dữ liệu và vị trí xử lý có được cập nhật khi thay đổi không?
11. Có giám sát chứng nhận, SLA, phát hiện, sự cố và thay đổi trong suốt vòng đời không?
12. Có đánh giá rủi ro tập trung và phương án thay thế không?
13. Finding có owner, hạn, biện pháp bù đắp và xác minh đóng không?
14. Offboarding có xác nhận thu hồi quyền, hoàn trả/xóa dữ liệu và cập nhật inventory không?
15. Hồ sơ có đủ bằng chứng để truy nguyên quyết định và trách nhiệm không?

Quản trị rủi ro nhà thầu phụ giúp tổ chức nhìn thấy những bên tham gia phía sau nhà cung cấp chính và hiểu cách họ ảnh hưởng đến dữ liệu, hệ thống và dịch vụ. Khi chuỗi được lập bản đồ, mức trọng yếu được phân loại, nghĩa vụ được truyền xuống, thay đổi được thông báo và hoạt động được giám sát bằng bằng chứng, tổ chức có thể quản lý rủi ro xuyên suốt chuỗi cung ứng và duy trì trách nhiệm đối với dịch vụ mình sử dụng.
