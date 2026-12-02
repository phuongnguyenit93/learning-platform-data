# Đánh giá mức trưởng thành của IaC bằng khả năng kiểm chứng và phục hồi

Infrastructure as Code (IaC) trưởng thành không chỉ là việc nhiều tài nguyên đã được mô tả trong mã. Một tổ chức có thể có hàng trăm module Terraform nhưng vẫn khó biết một thay đổi sẽ tác động tới đâu, không thể chứng minh cấu hình đáp ứng chính sách, hoặc không khôi phục được dịch vụ khi state hay dữ liệu gặp sự cố.

Mức trưởng thành cần được đánh giá qua khả năng **kiểm chứng trạng thái mong muốn trước khi triển khai, phát hiện sai lệch sau triển khai, truy nguyên quyết định và phục hồi có kiểm soát khi thay đổi thất bại**. Những khả năng này thể hiện chất lượng thực tế của quy trình IaC: nhóm có thể giải thích điều gì sẽ thay đổi, ai đã phê duyệt, tài nguyên nào chịu tác động và làm thế nào đưa hệ thống về trạng thái hoạt động.

Bài viết xây dựng mô hình đánh giá maturity dựa trên bằng chứng. Mô hình bao gồm chất lượng cấu hình, kiểm thử và policy, quản lý state, quyền sở hữu, quan sát runtime, backup và khả năng phục hồi. Có thể điều chỉnh trọng số theo quy mô và mức độ quan trọng của hệ thống; các cấp độ được dùng để xác định bước cải tiến tiếp theo, không phải chứng nhận tuân thủ tự động.

## 1. Maturity của IaC có nghĩa là gì?

Maturity là mức độ ổn định, có thể lặp lại và có thể kiểm chứng của cách tổ chức quản lý hạ tầng bằng mã. Một quy trình trưởng thành cần trả lời được các câu hỏi:

- **Tái tạo được không?** Có thể tạo lại môi trường từ repository, phiên bản module, provider và đầu vào đã kiểm soát không?
- **Kiểm chứng được không?** Có thể phát hiện lỗi cú pháp, policy violation, drift và tác động phá hủy trước khi apply không?
- **Truy nguyên được không?** Có thể biết ai thay đổi, ai review, plan nào được duyệt và artifact nào đã được áp dụng không?
- **Phục hồi được không?** Có thể khôi phục state, dữ liệu và dịch vụ trong mục tiêu RPO/RTO đã thống nhất không?
- **Cải tiến được không?** Có số liệu để biết lỗi nào lặp lại, thời gian khôi phục ra sao và kiểm soát nào đang thiếu không?

Một hệ thống có tỷ lệ IaC coverage cao nhưng apply bằng tài khoản dùng chung, không có plan review và chưa từng thử restore vẫn có maturity thấp ở những khía cạnh quan trọng.

## 2. Đánh giá bằng bằng chứng, không chỉ bằng tuyên bố

Maturity không nên được chấm chỉ dựa trên câu trả lời như “đã có CI”, “đã bật backup” hoặc “đã dùng Terraform”. Cần thu thập bằng chứng cho thấy cơ chế đó hoạt động và được sử dụng thường xuyên.

Ví dụ:

| Tuyên bố | Bằng chứng mạnh hơn |
|---|---|
| Mọi thay đổi đều được review | Pull request có plan, policy result, reviewer và approval gắn với commit |
| State được bảo vệ | Backend có access control, encryption, locking và lịch sử version; quyền được rà soát |
| Có backup | Job backup có trạng thái thành công, retention rõ và bản sao có thể truy cập |
| Có thể khôi phục database | Biên bản restore drill ghi thời gian, dữ liệu phục hồi và lỗi phát hiện |
| Có phát hiện drift | Kết quả scan định kỳ, cảnh báo có owner và ticket xử lý |
| Có kiểm soát policy | Policy bundle có version, test pass và log lần thực thi |
| Có thể tái tạo môi trường | Một lần rebuild được thực hiện từ mã và artifact đã version hóa |

Bằng chứng cần có thời điểm, phạm vi, owner và liên kết tới hệ thống hoặc lần triển khai liên quan. Một ảnh chụp màn hình cũ không chứng minh kiểm soát vẫn hoạt động hôm nay.

## 3. Mô hình maturity năm cấp độ

Có thể dùng năm cấp độ từ 1 đến 5 để mô tả tiến trình phát triển:

| Cấp độ | Tên | Đặc điểm |
|---|---|---|
| 1 | Thủ công | Thay đổi chủ yếu qua console hoặc script rời rạc; cấu hình và state khó truy nguyên |
| 2 | Có cấu trúc | Một phần hạ tầng được quản lý bằng mã; có repository, module và quy trình cơ bản |
| 3 | Có kiểm soát | Plan, review, test, policy và phân quyền được tích hợp vào pipeline |
| 4 | Có thể đo lường và phục hồi | Drift, lỗi và recovery được theo dõi; backup và restore được kiểm thử định kỳ |
| 5 | Liên tục cải tiến | Kiểm soát tự động theo rủi ro; có bằng chứng liên tục, diễn tập phục hồi và cải tiến dựa trên số liệu |

Các cấp độ này là mô hình tham khảo. Một tổ chức có thể ở cấp 4 về quản lý state nhưng chỉ cấp 2 về observability. Vì vậy, nên chấm theo từng chiều năng lực trước khi đưa ra nhận định tổng thể.

## 4. Sáu chiều năng lực cần đánh giá

Một scorecard hữu ích có thể gồm sáu chiều:

1. **Cấu hình và khả năng tái tạo:** mã nguồn, module, version, biến và dependency có thể kiểm soát.
2. **Kiểm chứng thay đổi:** plan, test, policy, approval và artifact có thể truy nguyên.
3. **Quản trị và quyền sở hữu:** owner, state boundary, quyền truy cập và trách nhiệm được phân định.
4. **Phát hiện trạng thái thực tế:** drift, compliance, health và chi phí được quan sát.
5. **Bảo vệ và phục hồi:** state, dữ liệu, khóa và dịch vụ có backup, restore và runbook.
6. **Đo lường và cải tiến:** sự cố, lead time, change failure, recovery time và mức tuân thủ được theo dõi.

Không nên để một chiều có điểm cao che lấp một chiều có rủi ro nghiêm trọng. Ví dụ, tự động hóa deploy tốt không bù được việc không thể khôi phục database production.

## 5. Chiều 1: Cấu hình có thể tái tạo

Đánh giá xem repository có mô tả đầy đủ tài nguyên và phụ thuộc cần thiết để tạo lại môi trường hay không.

Các câu hỏi:

- Hạ tầng quan trọng có được quản lý bằng mã không?
- Cấu hình có tách module theo trách nhiệm và vòng đời không?
- Provider, module và toolchain có được khóa phiên bản không?
- Input có validation, default và kiểu dữ liệu rõ ràng không?
- Secret có được lấy từ cơ chế quản lý bí mật phù hợp không?
- Môi trường có thể được tạo từ mã trong một workspace hoặc account sạch không?
- Có tài nguyên thủ công hoặc ngoại lệ ngoài IaC chưa được ghi nhận không?

Bằng chứng có thể gồm repository, provider lock file, module version, dependency graph, inventory tài nguyên và kết quả rebuild một môi trường đại diện.

### Dấu hiệu theo cấp độ

- Cấp 1: thao tác console chiếm ưu thế; script và cấu hình không được version hóa.
- Cấp 2: tài nguyên chính có mã nhưng còn nhiều thao tác thủ công hoặc biến đầu vào không rõ nguồn.
- Cấp 3: module, version và input được chuẩn hóa; thay đổi đi qua review.
- Cấp 4: có kiểm tra tái tạo môi trường định kỳ và đo tỷ lệ thành công.
- Cấp 5: môi trường có thể tái tạo tự động từ artifact tin cậy; sai lệch được phát hiện và xử lý theo quy trình.

## 6. Chiều 2: Kiểm chứng trước khi thay đổi

Một quy trình trưởng thành cần kiểm tra nhiều lớp trước khi cho phép apply:

- Format và validate cấu hình.
- Static analysis và kiểm tra module.
- Unit hoặc contract test cho logic module.
- Integration test trên môi trường phù hợp.
- Plan/preview để xem create, update, replace và destroy.
- Policy-as-code cho region, tag, network, encryption và quyền.
- Review thủ công theo mức rủi ro.
- Approval được gắn với commit và plan cụ thể.

Plan thành công không chứng minh apply chắc chắn thành công. Provider API, quota, quyền, mạng và trạng thái dịch vụ có thể thay đổi. Kiểm chứng tốt giúp giảm bất định và phát hiện hành động không mong muốn trước khi thực thi.

Bằng chứng cần thu thập:

- Log validate và test.
- Plan artifact và plan summary.
- Policy bundle version cùng kết quả.
- Danh tính reviewer và approver.
- Commit SHA và môi trường đích.
- Kết quả apply tương ứng với plan đã duyệt.

### Đánh giá mức kiểm chứng

| Cấp độ | Thực hành |
|---|---|
| 1 | Thay đổi được thực hiện trực tiếp; ít hoặc không có plan review |
| 2 | Có validate cơ bản và review thủ công nhưng chưa đồng nhất |
| 3 | Plan, policy và approval là điều kiện bắt buộc cho thay đổi quan trọng |
| 4 | Test và policy có coverage, artifact có provenance, lỗi được đo lường |
| 5 | Kiểm soát liên tục theo rủi ro, có kiểm thử failure mode và tự động ngăn thay đổi không an toàn |

## 7. Chiều 3: State, ownership và governance

State là một phần quan trọng của khả năng tái tạo. Nếu state bị mất, sai lệch hoặc nhiều công cụ cùng quản lý một tài nguyên, nhóm có thể không biết resource address nào đại diện cho đối tượng thật.

Đánh giá:

- Mỗi resource hoặc phạm vi thuộc tính có nguồn quản lý có thẩm quyền không?
- Backend state có encryption, access control và locking không?
- Có backup hoặc versioning state không?
- Quyền đọc và ghi state có tách theo pipeline hoặc nhóm không?
- Có quy trình import, move và chuyển giao resource không?
- Có ownership map cho tài nguyên dùng chung không?
- Có kiểm soát việc thay đổi thủ công và đưa thay đổi về source of truth không?
- Có audit log để truy nguyên người và pipeline đã ghi state không?

State backend cần được bảo vệ như dữ liệu nhạy cảm vì có thể chứa thông tin cấu hình, ID và secret. Không cấp quyền đọc toàn bộ state cho mọi consumer chỉ để lấy một vài output.

Maturity cao thể hiện ở việc nhóm có thể trả lời ngay ai sở hữu tài nguyên, state nằm ở đâu, ai được apply và cách phục hồi state nếu backend gặp sự cố.

## 8. Chiều 4: Quan sát drift và trạng thái runtime

IaC mô tả trạng thái mong muốn, nhưng trạng thái thực tế có thể thay đổi sau triển khai. Người vận hành cần biết tài nguyên có còn tuân thủ cấu hình, policy và yêu cầu dịch vụ hay không.

Các năng lực cần đánh giá:

- Refresh hoặc drift detection có chạy theo lịch không?
- Có phân biệt drift có chủ đích với thay đổi ngoài kiểm soát không?
- Cảnh báo có owner và thời hạn xử lý không?
- Có theo dõi health, availability, capacity và lỗi ứng dụng không?
- Có phát hiện tài nguyên public ngoài dự kiến, thiếu tag hoặc tắt encryption không?
- Có log audit để xác định nguồn thay đổi không?
- Có quan sát chi phí và mức sử dụng để phát hiện tài nguyên nhàn rỗi hoặc tăng bất thường không?

Không phải mọi khác biệt runtime đều cần tự động hoàn nguyên. HPA thay đổi replica, controller cập nhật status hoặc dịch vụ cloud cấp phát endpoint có thể là hành vi bình thường. Cần biết field nào do IaC sở hữu và field nào do controller hoặc runtime sở hữu.

Một quy trình drift trưởng thành không chỉ tạo báo cáo. Nó phân loại mức độ ảnh hưởng, gán owner, xác định cách xử lý và xác minh trạng thái sau khi khắc phục.

## 9. Chiều 5: Bảo vệ và phục hồi state, dữ liệu, dịch vụ

Khả năng phục hồi phải được đánh giá riêng theo ba lớp:

1. **State recovery:** khôi phục bản ghi quản lý để Terraform hoặc công cụ IaC tiếp tục hiểu tài nguyên nào đang tồn tại.
2. **Data recovery:** khôi phục dữ liệu nghiệp vụ từ backup, snapshot hoặc replication.
3. **Service recovery:** đưa ứng dụng, network, identity và các phụ thuộc trở lại trạng thái phục vụ.

Khôi phục state không tự khôi phục database. Khôi phục database không tự khôi phục DNS, IAM, network hoặc ứng dụng. Runbook cần mô tả thứ tự và phụ thuộc giữa các lớp.

### State recovery

Cần xác định:

- Backend có versioning hoặc snapshot không?
- Có backup state độc lập và được bảo vệ không?
- Ai được phép phục hồi state?
- Làm sao xác định phiên bản state đúng?
- Sau restore, làm sao đối chiếu remote resource và tránh create/destroy ngoài ý muốn?
- Có diễn tập khôi phục state trong môi trường thử nghiệm không?

Một quy trình state recovery cần dừng các writer, xác định bản backup phù hợp, khôi phục theo hướng dẫn backend, kiểm tra state list và remote identity, sau đó chạy plan để xác minh. Không tự sửa JSON state bằng tay như thao tác thường ngày.

### Data recovery

Backup phải đáp ứng mục tiêu nghiệp vụ. Cần có RPO (mức mất dữ liệu tối đa chấp nhận được) và RTO (thời gian tối đa để khôi phục dịch vụ hoặc dữ liệu).

Bằng chứng quan trọng không chỉ là job backup thành công mà còn là restore test:

- Bản backup có thể truy cập và giải mã.
- Dữ liệu khôi phục có tính toàn vẹn.
- Ứng dụng có thể đọc dữ liệu.
- Thời gian restore nằm trong RTO.
- Điểm dữ liệu khôi phục đáp ứng RPO.
- Quyền, key và dependency cần thiết đều có sẵn.

### Service recovery

Dịch vụ có thể cần khôi phục theo thứ tự: identity và key, network, data foundation, compute/platform, ứng dụng, DNS/traffic và quan sát. Thứ tự thực tế phụ thuộc kiến trúc; phải được kiểm tra bằng diễn tập thay vì chỉ ghi trong tài liệu.

## 10. Phân biệt backup, replication và high availability

Ba cơ chế này có vai trò khác nhau:

| Cơ chế | Mục tiêu chính | Giới hạn |
|---|---|---|
| Backup | Khôi phục về một điểm dữ liệu trước đó | Có thể cần thời gian restore; backup có thể lỗi hoặc không nhất quán |
| Replication | Duy trì bản sao dữ liệu ở nơi khác | Lỗi logic hoặc xóa nhầm có thể được nhân bản |
| High availability | Duy trì phục vụ khi một thành phần hỏng | Không nhất thiết bảo vệ khỏi mất dữ liệu hoặc thao tác sai |

Một database có replica đồng bộ vẫn cần backup để phục hồi sau lỗi logic hoặc xóa nhầm. Một snapshot có thể tồn tại nhưng không đáp ứng RTO nếu restore mất nhiều giờ. Một cụm HA có thể tiếp tục chạy nhưng vẫn giữ dữ liệu đã bị ghi sai.

Maturity cao thể hiện ở việc chọn cơ chế dựa trên failure mode, RPO/RTO và kết quả thử nghiệm.

## 11. Xây dựng scorecard có thể kiểm chứng

Có thể chấm từng chiều theo thang 1–5. Mỗi điểm phải có bằng chứng tương ứng.

Ví dụ scorecard:

| Chiều năng lực | Điểm | Bằng chứng cần có |
|---|---:|---|
| Cấu hình và tái tạo | 1–5 | Repository, version pinning, rebuild test |
| Kiểm chứng thay đổi | 1–5 | CI logs, plan, test, policy, approval |
| State và governance | 1–5 | Backend controls, ownership map, audit log |
| Drift và runtime | 1–5 | Drift report, alerts, tickets, health metrics |
| Backup và recovery | 1–5 | Backup history, restore drill, RPO/RTO |
| Đo lường và cải tiến | 1–5 | Trend metrics, postmortem, action tracking |

Không chấm 4 hoặc 5 chỉ vì quy trình được mô tả trong tài liệu. Điểm cao cần có bằng chứng lặp lại qua nhiều lần triển khai và diễn tập.

Có thể dùng trọng số để phản ánh rủi ro. Ví dụ, hệ thống xử lý dữ liệu quan trọng có thể đặt trọng số cao hơn cho state/data recovery và access governance. Không có một bộ trọng số đúng cho mọi tổ chức; cần được service owner, platform team và security thống nhất.

### Ví dụ công thức tổng hợp

Nếu cần một điểm tổng hợp để theo dõi xu hướng, có thể tính trung bình có trọng số:

\[
M = \frac{\sum_{i=1}^{n} w_i s_i}{\sum_{i=1}^{n} w_i}
\]

Trong đó:

- \(s_i\) là điểm của chiều năng lực thứ \(i\).
- \(w_i\) là trọng số đã thống nhất cho chiều đó.
- \(M\) là điểm tổng hợp tham khảo.

Điểm tổng hợp không được phép che một lỗ hổng nghiêm trọng. Có thể đặt điều kiện chặn: nếu data recovery hoặc access control dưới mức tối thiểu, hệ thống không được xếp maturity tổng thể ở mức cao dù các chiều khác đạt điểm tốt.

## 12. Ví dụ đánh giá một hệ thống

Giả sử một nhóm quản lý nền tảng web bằng Terraform:

- Network, VM và database đều nằm trong repository.
- Pull request chạy fmt, validate và plan.
- Một kỹ sư có thể apply production bằng credential cá nhân.
- State nằm trên remote backend nhưng chưa có restore drill.
- Backup database chạy hằng ngày, chưa từng thử khôi phục.
- Drift được phát hiện khi có người chạy plan thủ công.
- Không có dashboard về chi phí theo service.

Một đánh giá minh họa:

| Chiều | Điểm giả định | Nhận xét |
|---|---:|---|
| Cấu hình và tái tạo | 3 | Tài nguyên chính đã có mã và version control |
| Kiểm chứng thay đổi | 3 | Có plan và review nhưng approval/identity còn yếu |
| State và governance | 2 | Backend có nhưng quyền apply tập trung ở cá nhân |
| Drift và runtime | 2 | Chưa có lịch phát hiện drift |
| Backup và recovery | 2 | Có backup nhưng chưa kiểm thử restore |
| Đo lường và cải tiến | 1 | Thiếu cost/quality/recovery metrics |

Điểm thấp nhất cho thấy các bước cải tiến nên ưu tiên: tách apply identity, thiết lập approval, kiểm thử restore và tự động phát hiện drift. Việc viết thêm module có thể hữu ích nhưng không giải quyết những lỗ hổng có tác động lớn nhất trong ví dụ này.

## 13. Chọn chỉ số để theo dõi tiến bộ

Maturity cần được theo dõi bằng một nhóm chỉ số cân bằng. Không nên dùng một con số duy nhất như tỷ lệ tài nguyên có mã.

Một số chỉ số:

| Chỉ số | Cách hiểu |
|---|---|
| IaC coverage | Tỷ lệ tài nguyên trong phạm vi được quản lý bằng mã |
| Plan review coverage | Tỷ lệ thay đổi có plan được review |
| Policy pass rate | Tỷ lệ plan pass policy ngay lần đầu |
| Drift age | Thời gian từ khi phát hiện drift tới khi xử lý |
| Change failure rate | Tỷ lệ thay đổi gây rollback, incident hoặc hotfix |
| Mean time to recovery | Thời gian trung bình để phục hồi sau sự cố |
| Restore test success | Tỷ lệ restore drill đạt tiêu chí |
| RPO/RTO attainment | Tỷ lệ diễn tập hoặc sự cố đáp ứng mục tiêu |
| Rebuild success rate | Tỷ lệ lần tái tạo môi trường thành công |
| Cost variance | Chênh lệch estimate và actual cost |

Mỗi chỉ số cần có định nghĩa, phạm vi, nguồn dữ liệu, chu kỳ đo và owner. Ví dụ, drift age chỉ có ý nghĩa nếu thời điểm phát hiện và thời điểm xử lý được ghi nhận nhất quán.

Không khuyến khích tối ưu chỉ số bằng cách giảm số lần ghi nhận sự cố hoặc bỏ qua drift nhỏ. Chỉ số cần phản ánh khả năng kiểm soát thực tế, không tạo động lực che giấu vấn đề.

## 14. Đánh giá recovery bằng diễn tập

Một runbook chưa từng được thực hiện không phải bằng chứng mạnh về khả năng phục hồi. Cần tổ chức diễn tập theo phạm vi và rủi ro.

Các kịch bản có thể thử:

- State backend không truy cập được.
- State bị ghi sai hoặc cần phục hồi phiên bản trước.
- Database bị xóa nhầm hoặc dữ liệu bị hỏng logic.
- Encryption key bị disable hoặc quyền giải mã bị mất.
- Region hoặc availability zone gặp sự cố.
- Một lần apply thất bại giữa chừng.
- Drift nghiêm trọng do thao tác ngoài IaC.
- Pipeline hoặc credential triển khai bị lộ và cần thu hồi.

Mỗi diễn tập cần xác định:

1. Mục tiêu và phạm vi.
2. Người điều phối và người có quyền quyết định.
3. Dữ liệu hoặc môi trường thử nghiệm.
4. Điều kiện bắt đầu và tiêu chí thành công.
5. Thời gian phát hiện, phục hồi và xác minh.
6. Tác động ngoài dự kiến.
7. Bài học và hành động cải tiến có owner/deadline.

Không nên bắt đầu bằng cách cố tình phá hủy production. Có thể dùng môi trường cách ly, bản sao dữ liệu hoặc mô phỏng lỗi để xác minh runbook. Những diễn tập có tác động thật cần được phê duyệt và thiết kế riêng.

## 15. Từ kết quả đánh giá tới roadmap cải tiến

Một assessment chỉ hữu ích khi dẫn đến hành động. Nên ưu tiên theo rủi ro, tần suất và khả năng giảm thiểu sự cố.

Một roadmap mẫu:

| Giai đoạn | Ưu tiên | Kết quả mong đợi |
|---|---|---|
| Bước 1 | Inventory resource, owner và state | Biết phạm vi, trách nhiệm và nguồn quản lý |
| Bước 2 | Chuẩn hóa version, module, backend và secrets | Tăng khả năng tái tạo, giảm sai khác |
| Bước 3 | Bắt buộc plan, policy và approval | Kiểm chứng thay đổi trước apply |
| Bước 4 | Drift detection và audit trail | Phát hiện và truy nguyên thay đổi |
| Bước 5 | Backup state/data và restore drill | Chứng minh khả năng phục hồi |
| Bước 6 | Dashboard metrics và postmortem actions | Theo dõi xu hướng và cải tiến liên tục |

Không cần triển khai tất cả cùng lúc. Với hệ thống có dữ liệu quan trọng, backup và restore test có thể phải ưu tiên trước việc tăng coverage của module. Với môi trường nhiều nhóm, ownership và quyền apply có thể là lỗ hổng cấp bách nhất.

## 16. Governance: ai chịu trách nhiệm cho maturity?

Maturity là trách nhiệm phối hợp, không chỉ của nhóm viết Terraform.

| Vai trò | Trách nhiệm điển hình |
|---|---|
| Service owner | Xác định mức độ quan trọng, SLA/SLO, RPO/RTO và chấp nhận rủi ro |
| Platform/IaC team | Module, backend, pipeline, policy và tiêu chuẩn triển khai |
| Security | Identity, secrets, encryption, policy và audit |
| Operations/SRE | Monitoring, incident response, runbook và recovery drill |
| Data owner | Backup, retention, restore và tính toàn vẹn dữ liệu |
| FinOps | Budget, allocation, cost variance và unit cost |
| Reviewer/approver | Đánh giá plan và chấp thuận thay đổi trong phạm vi quyền |

Một người có thể giữ nhiều vai trò trong nhóm nhỏ, nhưng trách nhiệm cần được nêu rõ. Thay đổi rủi ro cao nên có kiểm tra độc lập phù hợp; người tạo thay đổi không nên tự phê duyệt mọi thao tác có thể xóa dữ liệu hoặc làm gián đoạn production.

## 17. Liên kết maturity với mức độ quan trọng của hệ thống

Không phải mọi môi trường cần cùng mức kiểm soát. Một môi trường thử nghiệm có thể chấp nhận thời gian phục hồi dài và dữ liệu có thể tạo lại. Một nền tảng thanh toán hoặc hệ thống lưu dữ liệu quan trọng cần mức kiểm chứng, bảo vệ và recovery cao hơn.

Có thể phân loại:

- **Sandbox/dev:** ưu tiên tốc độ, giới hạn chi phí và cleanup; dữ liệu thường có thể tạo lại.
- **Staging/pre-production:** gần với production về cấu hình; dùng để kiểm tra migration, policy và restore.
- **Production tiêu chuẩn:** plan review, approval, backup, monitoring và runbook bắt buộc.
- **Production trọng yếu:** phân quyền chặt, kiểm soát thay đổi độc lập, recovery drill định kỳ và mục tiêu RPO/RTO nghiêm ngặt.

Mức maturity cần tương xứng với blast radius và tác động nghiệp vụ. Không nên áp dụng cùng một quy trình nặng cho mọi resource, nhưng các yêu cầu bảo vệ dữ liệu và danh tính vẫn phải được giữ.

## 18. Những dấu hiệu maturity giả

Một số chỉ báo có vẻ tích cực nhưng không chứng minh quy trình đã trưởng thành:

- Nhiều dòng Terraform nhưng không biết resource nào đang được quản lý.
- Pipeline xanh nhưng không có policy hoặc plan review.
- Backup job thành công nhưng chưa từng restore.
- Có dashboard nhưng alert không có owner hoặc không được xử lý.
- Có approval nhưng approver không xem plan cụ thể.
- Có state backend nhưng mọi người dùng chung credential.
- Có module chuẩn nhưng console vẫn được dùng để thay đổi trực tiếp.
- Có runbook nhưng không ai biết nơi lưu hoặc lần cuối kiểm thử.
- Có cost estimate nhưng không so sánh với billing thực tế.

Đánh giá nên hỏi “có thể chứng minh bằng cách nào?” thay vì chỉ hỏi “đã có chưa?”.

## 19. Quy trình assessment định kỳ

Một buổi assessment có thể theo trình tự:

1. Chọn hệ thống và xác định phạm vi tài nguyên.
2. Xác định owner, mức độ quan trọng và yêu cầu phục hồi.
3. Thu thập repository, pipeline, state backend, policy và monitoring evidence.
4. Chấm từng chiều theo rubric đã thống nhất.
5. Ghi nhận điểm chưa có bằng chứng như một khoảng trống, không tự suy đoán là đạt.
6. Xác định failure mode có tác động cao.
7. Chọn một số hành động cải tiến có owner và thời hạn.
8. Đặt chỉ số baseline và ngày đánh giá lại.
9. Xem lại kết quả sau thay đổi hoặc diễn tập.

Kết quả assessment nên gồm điểm theo từng chiều, bằng chứng, rủi ro, ngoại lệ, hành động và ngày review tiếp theo. Không nên chỉ lưu một điểm tổng hợp mà không có giải thích.

## 20. Những lỗi thường gặp

**Đánh giá maturity bằng tỷ lệ IaC coverage.** Tài nguyên có mã chưa chắc được kiểm chứng, phân quyền hoặc phục hồi tốt. Dùng nhiều chiều năng lực.

**Chấm điểm dựa trên tài liệu.** Quy trình có thể tồn tại trên giấy nhưng không chạy. Yêu cầu log, artifact, test và restore evidence.

**Coi backup thành công là recovery thành công.** Chỉ restore drill mới chứng minh được khả năng đọc, giải mã và sử dụng dữ liệu phục hồi.

**Gộp state, data và service recovery thành một.** Ba lớp có phụ thuộc và cách phục hồi khác nhau. Xây runbook riêng và kiểm tra thứ tự.

**Dùng điểm tổng hợp để che lỗ hổng nghiêm trọng.** Một hệ thống có điểm cao vẫn có thể không khôi phục được database. Dùng minimum threshold cho các năng lực trọng yếu.

**Đo quá nhiều chỉ số không có owner.** Dashboard lớn nhưng không dẫn đến quyết định. Chọn chỉ số gắn với rủi ro và hành động cụ thể.

**Chỉ đánh giá một lần.** Maturity thay đổi theo kiến trúc, nhóm, policy và mức sử dụng. Đánh giá lại theo chu kỳ và sau sự cố lớn.

**Tổ chức diễn tập nhưng không ghi hành động.** Lỗi đã phát hiện sẽ lặp lại nếu không có owner, deadline và xác minh khắc phục.

**Áp dụng cùng tiêu chuẩn cho mọi môi trường.** Mức kiểm soát cần dựa trên blast radius, dữ liệu và mục tiêu dịch vụ. Dùng phân loại môi trường và mức độ quan trọng.

## 21. Ghi nhớ

Mức trưởng thành của IaC được thể hiện qua khả năng tái tạo, kiểm chứng, quản trị, quan sát và phục hồi. Đánh giá cần dựa trên bằng chứng vận hành: plan và policy result, approval gắn với commit, state controls, drift records, audit log, backup history và restore drill.

Hãy chấm theo từng chiều năng lực, đặt ngưỡng tối thiểu cho các rủi ro trọng yếu và dùng chỉ số để theo dõi xu hướng. Đặc biệt, phải chứng minh được ba khả năng riêng: phục hồi state để tiếp tục quản lý tài nguyên, phục hồi dữ liệu để bảo vệ nghiệp vụ và phục hồi dịch vụ để đưa hệ thống trở lại hoạt động. Từ các khoảng trống đã xác minh, xây roadmap có owner và thời hạn rồi đánh giá lại sau mỗi chu kỳ cải tiến.
