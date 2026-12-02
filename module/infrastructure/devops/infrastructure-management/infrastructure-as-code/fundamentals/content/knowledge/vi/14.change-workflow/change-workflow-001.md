# Chu trình khởi tạo, kiểm tra, xem trước, phê duyệt, áp dụng và xác minh

Một thay đổi hạ tầng được mô tả bằng Infrastructure as Code (IaC) vẫn có thể gây gián đoạn, mất dữ liệu hoặc mở rộng quyền truy cập nếu được áp dụng mà chưa hiểu rõ tác động. Vì vậy, nhóm cần một quy trình thống nhất để chuẩn bị môi trường thực thi, kiểm tra mã, xem trước thay đổi, phê duyệt đúng phạm vi, áp dụng có kiểm soát và xác minh kết quả sau triển khai.

Chu trình này tạo ra bằng chứng ở từng giai đoạn. Kiểm tra cú pháp cho biết cấu hình có hợp lệ; kế hoạch (plan) cho biết công cụ dự kiến thay đổi tài nguyên nào; phê duyệt xác nhận người có trách nhiệm chấp nhận tác động; apply thực hiện kế hoạch; kiểm tra sau triển khai xác nhận hạ tầng và dịch vụ thực tế đáp ứng yêu cầu. Không một giai đoạn riêng lẻ nào thay thế được toàn bộ chu trình.

Trong module DEVOPS_IAC_FUNDAMENTALS, quy trình thay đổi kết nối mã nguồn, dependency, state, kế hoạch thay đổi, kiểm soát bảo mật và CI/CD để các lần triển khai có thể lặp lại, truy vết và phục hồi.

## 1. Toàn cảnh chu trình thay đổi IaC

Một chu trình phổ biến gồm sáu giai đoạn chính:

1. **Khởi tạo:** chuẩn bị phiên bản công cụ, provider, module, backend và danh tính thực thi.
2. **Kiểm tra:** xác minh định dạng, cú pháp, kiểu dữ liệu, dependency và các quy tắc chính sách.
3. **Xem trước:** tạo plan để hiểu tài nguyên sẽ được tạo, cập nhật, thay thế hoặc xóa.
4. **Phê duyệt:** người có trách nhiệm rà soát thay đổi và chấp thuận dựa trên rủi ro, bằng chứng và phạm vi ảnh hưởng.
5. **Áp dụng:** thực hiện đúng kế hoạch đã được chấp thuận trong môi trường đích.
6. **Xác minh:** kiểm tra trạng thái tài nguyên, bảo mật, kết nối, chức năng và tín hiệu vận hành sau apply.

~~~mermaid
flowchart TD
    A["Thay đổi mã IaC"] --> B["Khởi tạo môi trường"]
    B --> C["Kiểm tra cấu hình và dependency"]
    C --> D["Tạo plan"]
    D --> E["Rà soát tác động và policy"]
    E --> F{"Được phê duyệt?"}
    F -->|Không| G["Sửa đổi hoặc đóng thay đổi"]
    G --> A
    F -->|Có| H["Áp dụng plan đã duyệt"]
    H --> I["Xác minh hạ tầng và dịch vụ"]
    I --> J{"Đạt tiêu chí?"}
    J -->|Có| K["Ghi nhận và hoàn tất"]
    J -->|Không| L["Chẩn đoán và phục hồi"]
    L --> D
~~~

Trong thực tế, kiểm tra tự động có thể chạy nhiều lần khi mã thay đổi. Phê duyệt và apply chỉ nên gắn với một phiên bản mã, một môi trường, một state và một plan xác định. Nếu một trong các yếu tố đó thay đổi, cần đánh giá lại bằng chứng trước khi tiếp tục.

## 2. Giai đoạn 1: Khởi tạo môi trường thực thi

Khởi tạo chuẩn bị công cụ và dependency để các bước sau chạy trong điều kiện có thể tái lập.

### 2.1. Xác định phiên bản công cụ và dependency

Trước khi chạy, cần biết:

- Phiên bản Terraform hoặc công cụ IaC đang dùng.
- Phiên bản provider và module được chọn.
- Hệ điều hành và kiến trúc của runner.
- Backend và workspace hoặc phạm vi state cần quản lý.
- Cấu hình đầu vào và biến môi trường được phép sử dụng.

Với Terraform, **terraform init** khởi tạo thư mục làm việc, backend và các dependency. Trong pipeline triển khai, có thể dùng chế độ chỉ đọc lock file để bảo đảm CI không tự ý chọn phiên bản provider mới:

~~~bash
terraform version
terraform init -lockfile=readonly
~~~

Tệp **.terraform.lock.hcl** cần được quản lý cùng mã nguồn. Phiên bản Terraform CLI và module cần được kiểm soát bằng cơ chế riêng. Không nên chạy **terraform init -upgrade** trong mỗi lần deploy vì lựa chọn dependency có thể thay đổi theo thời điểm.

### 2.2. Kết nối backend và state

Backend xác định nơi lưu state và cách nhiều lần chạy chia sẻ trạng thái quản lý. Trước khi tiếp tục, cần xác minh:

- Pipeline đang trỏ đúng backend, account, project và môi trường.
- Danh tính thực thi có quyền tối thiểu cần thiết.
- State locking được hỗ trợ và bật theo cơ chế backend.
- Quyền đọc/ghi state và bản sao lưu được bảo vệ.
- Không có tiến trình khác đang thay đổi cùng state.

State có thể chứa dữ liệu nhạy cảm. Không nên đưa state vào log hoặc artifact có quyền truy cập rộng. Khi có nhiều môi trường, cần xác định rõ state key hoặc workspace tương ứng để tránh apply nhầm phạm vi.

### 2.3. Chuẩn bị đầu vào và bí mật

Đầu vào nên được xác định theo môi trường, có kiểu dữ liệu và validation phù hợp. Những giá trị nhạy cảm cần lấy từ secret manager hoặc cơ chế cấp credential được tổ chức phê duyệt.

Không ghi mật khẩu, token hoặc private key vào mã nguồn. Không in toàn bộ biến môi trường khi debug. Đánh dấu **sensitive** giúp hạn chế hiển thị trong một số đầu ra, nhưng không tự mã hóa giá trị hoặc loại bỏ nó khỏi state và plan.

## 3. Giai đoạn 2: Kiểm tra cấu hình trước khi lập kế hoạch

Kiểm tra sớm giúp phát hiện lỗi ít tốn kém trước khi công cụ truy cập hoặc thay đổi hạ tầng.

### 3.1. Format và validate

Với Terraform, các bước cơ bản:

~~~bash
terraform fmt -check -recursive
terraform validate
~~~

**terraform fmt -check** kiểm tra định dạng theo quy tắc của Terraform. **terraform validate** kiểm tra cấu hình và tham chiếu trong phạm vi module đã khởi tạo. Các bước này không chứng minh quyền truy cập API đúng, quota còn đủ hay tài nguyên có thể được tạo trong môi trường đích.

### 3.2. Kiểm tra chất lượng và chính sách

Tùy quy mô dự án, pipeline có thể bổ sung:

- Lint để phát hiện cấu hình khó hiểu, lỗi thường gặp hoặc cách dùng không khuyến nghị.
- Kiểm tra module và provider theo phiên bản đã khóa.
- Quét secret trong mã nguồn và lịch sử thay đổi.
- Quét cấu hình bảo mật, ví dụ quyền truy cập công khai, mã hóa, logging và backup.
- Policy as code để áp dụng quy tắc tổ chức trước khi triển khai.
- Kiểm thử module, kiểm thử đầu vào và kiểm thử tích hợp.

Các kiểm tra cần có tiêu chí rõ ràng và thông báo đủ cụ thể để người sửa hiểu lỗi nằm ở đâu. Không nên biến cảnh báo không liên quan thành điều kiện chặn, nhưng những vi phạm về quyền, dữ liệu hoặc tài nguyên quan trọng cần có chính sách xử lý nhất quán.

### 3.3. Kiểm tra đầu vào theo môi trường

Một cấu hình hợp lệ vẫn có thể trỏ nhầm vùng, account, project hoặc tên tài nguyên. Trước khi tạo plan, pipeline cần xác nhận các giá trị định danh môi trường và những biến bắt buộc.

Ví dụ, có thể kiểm tra rằng production dùng backend production, provider nhận đúng account và biến môi trường không chứa giá trị staging. Việc kiểm tra này đặc biệt quan trọng khi cùng một module được dùng ở nhiều môi trường.

## 4. Giai đoạn 3: Tạo plan và hiểu tác động

Plan mô tả các thay đổi mà công cụ dự định thực hiện sau khi đối chiếu cấu hình với state và dữ liệu đọc từ provider. Đây là bằng chứng trung tâm để review trước apply.

Với Terraform:

~~~bash
terraform plan -out=tfplan
terraform show -no-color tfplan
~~~

Lệnh đầu tạo một plan file có thể được dùng cho bước apply. Lệnh thứ hai hiển thị nội dung để người review đọc. Cần bảo vệ cả plan file lẫn đầu ra hiển thị vì chúng có thể chứa dữ liệu nhạy cảm.

### 4.1. Hiểu ký hiệu thay đổi

Kết quả plan thường phân biệt:

| Dấu hiệu | Ý nghĩa thường gặp | Điều cần xem xét |
| --- | --- | --- |
| + | Tạo tài nguyên | Tài nguyên mới có đúng môi trường, quyền và chi phí không? |
| ~ | Cập nhật tại chỗ | Thuộc tính nào thay đổi và có ảnh hưởng runtime không? |
| - | Xóa tài nguyên | Có mất dữ liệu hoặc làm gián đoạn dịch vụ không? |
| -/+ | Xóa rồi tạo lại | Có downtime, thay đổi ID hoặc mất dữ liệu không? |
| +/- | Tạo mới rồi xóa cũ theo cách thay thế | Có đủ quota và khả năng chạy song song trong thời gian chuyển đổi không? |
| <= | Đọc data source | Giá trị đọc được có làm thay đổi tài nguyên phụ thuộc không? |

Ký hiệu cụ thể có thể thay đổi theo công cụ và ngữ cảnh. Người review cần đọc chi tiết thuộc tính, lý do thay thế và dependency thay vì chỉ nhìn tổng số tài nguyên.

### 4.2. Những câu hỏi khi review plan

Người review nên xác minh:

- Plan đang nhắm đúng backend, workspace, account và môi trường không?
- Những tài nguyên được tạo, cập nhật, thay thế hoặc xóa có nằm trong phạm vi yêu cầu không?
- Có thao tác destroy hoặc replace nào ngoài dự kiến không?
- Có thay đổi quyền truy cập, firewall, mạng, mã hóa hoặc chính sách dữ liệu không?
- Có thay đổi default làm tăng chi phí hoặc thay đổi khả năng sẵn sàng không?
- Dependency và thứ tự thao tác có hợp lý không?
- Provider có đề xuất thay đổi do drift hoặc thay đổi phiên bản không?
- Có tài nguyên nào không được quản lý hoặc có kết quả chưa xác định không?

Một plan ít thay đổi không tự động có nghĩa là an toàn. Một dòng thay đổi trong policy mạng hoặc quyền IAM có thể có ảnh hưởng lớn hơn hàng chục tài nguyên phụ trợ được tạo mới.

### 4.3. Phân loại rủi ro

Nhóm có thể phân loại thay đổi để xác định mức review và phê duyệt:

| Mức rủi ro | Ví dụ | Kiểm soát gợi ý |
| --- | --- | --- |
| Thấp | Thêm tag, cập nhật mô tả hoặc tài nguyên thử nghiệm không quan trọng | Review thông thường và kiểm tra tự động |
| Trung bình | Thay đổi compute, cấu hình ứng dụng, rule nội bộ hoặc dung lượng | Review của owner kỹ thuật, plan và smoke test |
| Cao | Thay đổi IAM, mạng biên, mã hóa, database, backup hoặc tài nguyên production quan trọng | Review chuyên trách, policy check, phê duyệt bổ sung và kế hoạch phục hồi |
| Rất cao | Xóa dữ liệu, thay thế database, đổi ranh giới mạng hoặc thay đổi quyền quản trị rộng | Đánh giá tác động, backup/restore, cửa sổ thay đổi và phê duyệt theo quy định |

Mức phân loại cụ thể phải theo chính sách của tổ chức. Có thể tự động gắn nhãn rủi ro dựa trên loại tài nguyên hoặc thuộc tính thay đổi, nhưng người chịu trách nhiệm vẫn cần xem xét ngữ cảnh.

## 5. Giai đoạn 4: Phê duyệt thay đổi

Phê duyệt là quyết định chấp nhận một kế hoạch cụ thể trong một môi trường cụ thể. Người phê duyệt cần có đủ thông tin để hiểu phạm vi, tác động, rủi ro và phương án xử lý nếu triển khai không đạt.

### 5.1. Bằng chứng cần có

Một yêu cầu phê duyệt nên liên kết tới:

- Commit hoặc phiên bản mã nguồn được kiểm tra.
- Môi trường, backend và phạm vi state.
- Phiên bản Terraform, provider và module.
- Plan file cùng bản hiển thị đã được bảo vệ.
- Kết quả format, validate, lint, security scan và policy check.
- Tóm tắt tài nguyên sẽ tạo, cập nhật, thay thế và xóa.
- Mức rủi ro, thời gian triển khai và tác động dự kiến.
- Kế hoạch backup, rollback hoặc phục hồi khi cần.

Nếu thay đổi ảnh hưởng dữ liệu hoặc quyền truy cập, cần nêu rõ dữ liệu nào có thể bị ảnh hưởng, quyền nào được thêm/bớt và cách xác minh sau triển khai.

### 5.2. Phân tách vai trò

Ở môi trường quan trọng, người tạo thay đổi không nên là người duy nhất tự phê duyệt và áp dụng thay đổi đó. Có thể phân tách:

- Người đề xuất chịu trách nhiệm giải thích mục đích và mã nguồn.
- Người review kiểm tra chất lượng, plan và tác động.
- Người phê duyệt xác nhận rủi ro phù hợp với chính sách.
- Pipeline dùng danh tính triển khai được kiểm soát để apply.

Với thay đổi rủi ro thấp, tổ chức có thể dùng cơ chế review gọn hơn. Với production hoặc thao tác phá hủy, cần điều kiện phê duyệt chặt chẽ hơn.

### 5.3. Phê duyệt phải gắn với đúng plan

Một lỗi thường gặp là review plan, sau đó pipeline tạo một plan khác để apply. Plan mới có thể khác với nội dung đã được chấp thuận nếu state, đầu vào hoặc tài nguyên thay đổi.

Với Terraform, có thể lưu plan file làm artifact được bảo vệ và dùng chính file đó ở bước apply:

~~~bash
terraform apply tfplan
~~~

Artifact cần được liên kết với commit, môi trường và phiên bản công cụ. Chỉ người hoặc job có quyền phù hợp mới được tải và sử dụng.

Plan có thể trở nên stale nếu state thay đổi sau lúc tạo. Terraform có thể từ chối áp dụng plan cũ. Khi đó, cần tạo plan mới, review lại và xin phê duyệt lại theo chính sách. Không nên bỏ qua cảnh báo stale hoặc tự động tạo plan mới rồi apply mà không có bước review tương ứng.

## 6. Giai đoạn 5: Áp dụng thay đổi có kiểm soát

Apply là lúc công cụ gửi thao tác đến API của nền tảng. Đây là giai đoạn có thể tạo chi phí, thay đổi quyền, làm gián đoạn dịch vụ hoặc xóa dữ liệu.

Trước khi apply, cần xác minh:

- Đúng plan đã được phê duyệt và đúng commit.
- Đúng môi trường, backend và state.
- Plan chưa stale và đầu vào không thay đổi.
- Không có tiến trình khác đang apply cùng state.
- Danh tính pipeline có quyền tối thiểu và đúng phạm vi.
- Các điều kiện phê duyệt và cửa sổ thay đổi vẫn còn hiệu lực.

Với Terraform, nếu đã tạo saved plan và review chính plan đó, dùng:

~~~bash
terraform apply tfplan
~~~

Không truyền thêm biến hoặc tạo lại plan theo cách làm thay đổi nội dung đã duyệt. Nếu cần thay đổi đầu vào, phải tạo plan mới và thực hiện lại review.

### 6.1. State locking và chạy đồng thời

State locking giúp ngăn nhiều tiến trình đồng thời ghi vào cùng state khi backend hỗ trợ. Cần để công cụ quản lý lock theo cơ chế chính thức. Không xóa lock thủ công chỉ vì job hiển thị thất bại; trước tiên phải xác minh tiến trình giữ lock đã kết thúc và không còn thao tác đang chạy.

Nếu nhiều môi trường dùng chung một backend, cần thiết kế state key hoặc workspace để giảm xung đột và xác định rõ phạm vi. Không nên cho phép hai pipeline apply cùng state chỉ vì chúng chạy trên hai nhánh khác nhau.

### 6.2. Theo dõi trong khi apply

Pipeline cần lưu log hoạt động, trạng thái từng bước và mã thoát. Log phải đủ để chẩn đoán nhưng không được ghi secret, token hoặc dữ liệu nhạy cảm.

Nếu apply thất bại giữa chừng, một số tài nguyên có thể đã được tạo hoặc cập nhật. Không nên giả định toàn bộ thay đổi đã tự rollback. Cần giữ state và log, đọc trạng thái thực tế, tạo plan mới rồi mới quyết định tiếp tục hoặc phục hồi.

## 7. Giai đoạn 6: Xác minh sau apply

Khi công cụ báo apply thành công, điều đó cho biết các thao tác mà công cụ theo dõi đã hoàn tất theo kết quả trả về. Nó chưa chứng minh ứng dụng hoạt động đúng hoặc toàn bộ yêu cầu vận hành đã đạt.

Việc xác minh nên gồm nhiều lớp:

### 7.1. Xác minh trạng thái hạ tầng

- Đọc lại trạng thái tài nguyên qua provider hoặc API.
- Xác nhận ID, vùng, kích thước, mạng, nhãn và thuộc tính bảo mật.
- Kiểm tra quyền truy cập, mã hóa, backup và logging.
- Xác nhận tài nguyên đã đạt trạng thái sẵn sàng.
- Kiểm tra các thay đổi ngoài dự kiến hoặc drift mới phát sinh.

### 7.2. Xác minh chức năng và kết nối

- Smoke test endpoint hoặc health check.
- Kiểm tra DNS, route, firewall và security group.
- Kiểm tra kết nối tới database, queue, storage và dependency.
- Chạy integration test hoặc kiểm tra luồng nghiệp vụ quan trọng.
- Xác nhận ứng dụng dùng đúng cấu hình và secret của môi trường.

### 7.3. Xác minh khả năng vận hành

- Monitoring và alerting đã nhận diện tài nguyên mới chưa?
- Log và metric có được thu thập không?
- Backup có được cấu hình và có thể khôi phục không?
- Quyền truy cập có đúng nhóm chịu trách nhiệm không?
- Chi phí và quota có nằm trong giới hạn không?
- Có tài liệu, inventory và thông tin phiên bản để truy vết không?

Kết quả xác minh cần được ghi nhận cùng commit, plan, môi trường và thời điểm triển khai. Nếu kiểm tra thất bại, môi trường cần được đánh dấu chưa đạt hoặc cần điều tra; không nên báo thành công chỉ dựa trên exit code của apply.

## 8. Xử lý khi kiểm tra sau triển khai thất bại

Khi một kiểm tra không đạt, trước tiên cần xác định lỗi thuộc lớp nào:

| Triệu chứng | Lớp cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Tài nguyên không tồn tại hoặc sai thuộc tính | IaC, provider, API và state | Đọc state, truy vấn API, tạo plan mới |
| Máy đã tạo nhưng dịch vụ chưa sẵn sàng | Hệ điều hành, bootstrap, dependency | Kiểm tra log, readiness, quyền và thứ tự khởi động |
| Ứng dụng không kết nối được database | Mạng, DNS, secret và cấu hình ứng dụng | Kiểm tra endpoint, route, firewall, danh tính và credential |
| Quyền truy cập quá rộng | IAM hoặc policy | Hạn chế quyền, review lại policy và xác minh hoạt động |
| Apply dừng giữa chừng | Provider, API, state và dependency | Xác định tài nguyên đã thay đổi, refresh/plan và phục hồi có kiểm soát |
| Plan mới khác plan đã duyệt | State, đầu vào hoặc dependency đã thay đổi | Dừng apply, tạo plan mới và review lại |

### 8.1. Rollback không phải lúc nào cũng là apply ngược

Một số thay đổi có thể được đảo ngược bằng cách khôi phục cấu hình trước đó. Nhưng thay đổi database, xóa dữ liệu, thay thế tài nguyên hoặc luân chuyển secret có thể không thể hoàn tác đơn giản.

Trước khi rollback, cần xem:

- Tài nguyên cũ còn tồn tại hay đã bị xóa?
- Dữ liệu có thay đổi hoặc mất mát không?
- Phiên bản ứng dụng cũ có tương thích với schema hiện tại không?
- Secret cũ còn hiệu lực không?
- Có backup hoặc snapshot hợp lệ không?
- Rollback có tạo thêm downtime hoặc ảnh hưởng người dùng không?

Với thay đổi có rủi ro cao, cần xác định phương án phục hồi trước khi apply. Có thể dùng triển khai thay thế từng bước, giữ phiên bản cũ trong thời gian chuyển tiếp hoặc khôi phục từ backup theo runbook.

### 8.2. Retry và reconciliation

Nếu lỗi có tính tạm thời, retry có giới hạn với backoff có thể phù hợp. Nếu không biết API đã hoàn tất thao tác hay chưa, cần truy vấn tài nguyên trước khi gửi lại yêu cầu tạo. Với lỗi từng phần, cần đối chiếu state với nền tảng và lập plan mới.

Không chạy lại apply một cách mù quáng. Tính an toàn phụ thuộc vào idempotency của thao tác, provider, API và các tác động phụ trong script hoặc provisioner.

## 9. Thiết kế chu trình trong CI/CD

Một pipeline có thể tách thành hai luồng chính: kiểm tra khi có pull request và triển khai sau khi thay đổi được chấp thuận.

### 9.1. Luồng pull request

Khi có pull request, pipeline có thể:

1. Checkout commit cần kiểm tra.
2. Cài đúng phiên bản công cụ và khởi tạo dependency ở chế độ lock file readonly.
3. Chạy format, validate, lint, quét secret và kiểm tra policy.
4. Tạo plan cho môi trường được phép kiểm tra.
5. Lưu plan và bản hiển thị như artifact có quyền truy cập hạn chế.
6. Đưa tóm tắt thay đổi và kết quả kiểm tra vào yêu cầu review.
7. Yêu cầu người có trách nhiệm rà soát theo mức rủi ro.

Không nên để pull request từ nguồn không đáng tin cậy nhận credential production hoặc quyền ghi state. Nếu cần plan, hãy dùng danh tính chỉ đọc hoặc môi trường thử nghiệm được cô lập theo chính sách.

### 9.2. Luồng triển khai

Sau khi merge hoặc được phê duyệt:

1. Xác nhận commit và môi trường đích.
2. Lấy plan artifact đúng với commit, môi trường và phiên bản công cụ.
3. Kiểm tra plan còn hợp lệ; nếu stale thì tạo plan mới và yêu cầu review lại.
4. Chờ approval gate theo chính sách.
5. Apply plan bằng danh tính triển khai được bảo vệ.
6. Chạy xác minh hạ tầng, smoke test và integration test.
7. Lưu kết quả, metadata và bằng chứng triển khai.
8. Thông báo trạng thái theo cơ chế nội bộ đã được cấp quyền.

~~~mermaid
flowchart LR
    A["Pull request"] --> B["Format / Validate / Scan"]
    B --> C["Plan và policy check"]
    C --> D["Review"]
    D --> E["Merge"]
    E --> F["Approval gate"]
    F --> G["Apply saved plan"]
    G --> H["Post-deploy tests"]
    H --> I["Record evidence"]
~~~

### 9.3. Bảo vệ artifact và bằng chứng

Plan file, state, log và kết quả kiểm tra có thể chứa thông tin nhạy cảm. Cần:

- Hạn chế quyền đọc và tải artifact.
- Đặt thời hạn lưu giữ phù hợp.
- Liên kết artifact với commit và môi trường.
- Không ghi secret vào log hoặc báo cáo.
- Không dùng lại plan cho môi trường hoặc state khác.
- Lưu bằng chứng phê duyệt và kết quả xác minh theo chính sách.

## 10. Một ví dụ hoàn chỉnh: thay đổi cấu hình mạng production

Giả sử nhóm cần thêm một subnet riêng cho dịch vụ worker trong production.

**Khởi tạo:** pipeline dùng phiên bản Terraform và provider đã khóa, kết nối backend production bằng danh tính triển khai phù hợp, xác nhận state key đúng.

**Kiểm tra:** format, validate, lint và policy check. Kiểm tra CIDR mới không trùng với các mạng đã kết nối và quy tắc định tuyến phù hợp.

**Xem trước:** tạo plan. Review xác nhận subnet mới được tạo, route table được cập nhật và không có security group hoặc subnet hiện tại bị thay thế ngoài dự kiến.

**Phê duyệt:** nhóm mạng xác nhận dải địa chỉ và kết nối; owner dịch vụ xác nhận phạm vi; người có thẩm quyền production chấp thuận kế hoạch.

**Áp dụng:** pipeline apply đúng saved plan đã được review, giữ state lock và ghi log không chứa secret.

**Xác minh:** truy vấn API xác nhận subnet và route; kiểm tra worker có thể kết nối tới dependency cần thiết; kiểm tra firewall không mở thêm nguồn không mong muốn; xác nhận monitoring nhận diện subnet và tài nguyên liên quan.

Nếu worker không kết nối được, nhóm kiểm tra route, DNS, firewall và quyền trước khi thay đổi tiếp. Không xóa subnet vừa tạo chỉ vì một smoke test thất bại nếu chưa hiểu nguyên nhân và tác động của việc xóa.

## 11. Các nguyên tắc giúp chu trình đáng tin cậy

- **Một nguồn mã có thẩm quyền:** commit được review là nguồn mô tả thay đổi.
- **Dependency có phiên bản:** CLI, provider và module được kiểm soát để giảm khác biệt giữa các lần chạy.
- **State có ranh giới:** backend, workspace hoặc state key phải gắn với đúng môi trường.
- **Plan có thể truy vết:** plan liên kết với commit, đầu vào, môi trường và phiên bản công cụ.
- **Review theo rủi ro:** thay đổi quyền, mạng, dữ liệu và tài nguyên quan trọng cần mức kiểm soát phù hợp.
- **Phê duyệt đúng artifact:** apply đúng plan đã duyệt; plan stale phải được tạo và review lại.
- **Danh tính tối thiểu:** pipeline chỉ có quyền cần thiết cho bước đang thực hiện.
- **Xác minh sau apply:** kiểm tra cả hạ tầng lẫn dịch vụ thực tế.
- **Phục hồi có chuẩn bị:** backup, runbook và cách xử lý lỗi từng phần phải được xác định trước với thay đổi rủi ro cao.
- **Bằng chứng đầy đủ:** lưu kết quả kiểm tra, phê duyệt, phiên bản và trạng thái sau triển khai để kiểm toán.

## 12. Checklist trước, trong và sau một lần thay đổi

**Trước khi tạo plan**

- Đúng commit, môi trường, backend và state chưa?
- Phiên bản công cụ, provider và module đã được khóa chưa?
- Đầu vào và secret có được cung cấp từ nguồn phù hợp không?
- Format, validate, lint, scan và policy check đã đạt chưa?

**Trước khi phê duyệt**

- Plan có giải thích được mọi thao tác create, update, replace và destroy không?
- Có thay đổi ảnh hưởng quyền, mạng, dữ liệu, chi phí hoặc tính sẵn sàng không?
- Có dependency hoặc drift chưa được giải thích không?
- Plan artifact có được bảo vệ và gắn với đúng commit/môi trường không?
- Phương án backup, rollback hoặc phục hồi đã sẵn sàng chưa?

**Trước khi apply**

- Plan còn hợp lệ và đúng với nội dung đã duyệt không?
- State lock và điều kiện chạy đồng thời có được kiểm soát không?
- Danh tính triển khai có đúng quyền và phạm vi không?
- Cửa sổ thay đổi và approval gate còn hiệu lực không?

**Sau khi apply**

- Tài nguyên có đúng trạng thái và thuộc tính mong muốn không?
- Kết nối, health check và kiểm thử chức năng có đạt không?
- Chính sách bảo mật, logging, backup và monitoring có hoạt động không?
- State, inventory và bằng chứng triển khai đã được cập nhật chưa?
- Có drift hoặc tài nguyên ngoài dự kiến cần điều tra không?

## Kết luận

Chu trình thay đổi IaC đi từ khởi tạo môi trường thực thi, kiểm tra cấu hình, tạo và rà soát plan, phê duyệt, apply đến xác minh sau triển khai. Mỗi bước cung cấp một loại bằng chứng và kiểm soát khác nhau. Plan giúp nhìn thấy tác động dự kiến; phê duyệt chấp nhận rủi ro; apply thực hiện thay đổi; kiểm tra sau triển khai xác nhận hệ thống thực tế đáp ứng yêu cầu.

Một quy trình CI/CD đáng tin cậy giữ nhất quán phiên bản công cụ và dependency, bảo vệ state và plan, giới hạn quyền pipeline, áp dụng đúng plan đã duyệt và có phương án xử lý khi thay đổi chỉ hoàn tất một phần. Khi kết quả được xác minh và lưu lại cùng thông tin commit, môi trường và phiên bản, nhóm có thể triển khai hạ tầng có kiểm soát và truy vết qua toàn bộ vòng đời thay đổi.
