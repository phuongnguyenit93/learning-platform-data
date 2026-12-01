# Phân biệt thao tác được phép tự động với thao tác cần phê duyệt

Internal Developer Platform (IDP) giúp lập trình viên tự thực hiện nhiều công việc vốn trước đây phải gửi ticket cho đội nền tảng hoặc vận hành: tạo repository, yêu cầu database, cấp namespace, cấu hình pipeline, triển khai dịch vụ và điều chỉnh tài nguyên. Tự động hóa làm giảm thời gian chờ và công việc lặp lại, nhưng không có nghĩa mọi thao tác đều nên được thực hiện ngay khi người dùng nhấn nút.

Một số thao tác có phạm vi nhỏ, dễ đảo ngược và nằm trong giới hạn đã được phê duyệt trước. Nền tảng có thể xác thực quyền, kiểm tra chính sách rồi thực hiện tự động. Những thao tác khác có thể ảnh hưởng tới production, dữ liệu nhạy cảm, quyền quản trị, chi phí lớn hoặc nhiều nhóm. Chúng cần thêm quyết định của người có thẩm quyền trước khi thực thi.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, thiết kế tốt cần phân biệt rõ thao tác nào được tự động hóa, điều kiện nào phải được kiểm tra và trường hợp nào cần phê duyệt. Mục tiêu là để yêu cầu thông thường được xử lý nhanh, trong khi những thay đổi có rủi ro cao vẫn có người chịu trách nhiệm và có bằng chứng quyết định.

## 1. Tự động hóa và phê duyệt giải quyết hai vấn đề khác nhau

Tự động hóa trả lời câu hỏi: **“Hệ thống có thể thực hiện thao tác này một cách nhất quán và an toàn theo quy tắc đã định nghĩa hay không?”** Phê duyệt trả lời câu hỏi: **“Người hoặc vai trò có thẩm quyền đã chấp nhận thay đổi cụ thể này trong bối cảnh hiện tại hay chưa?”**

Một thao tác có thể được tự động thực hiện sau khi đáp ứng điều kiện mà tổ chức đã phê duyệt từ trước. Ví dụ, nhóm được phép tự tạo database development trong quota và cấu hình chuẩn. Hệ thống xác minh danh tính, quyền, quota, vùng và chính sách rồi cấp database mà không cần người duyệt từng yêu cầu.

Một thao tác khác có thể cần quyết định theo từng trường hợp. Ví dụ, mở kết nối từ Internet vào một endpoint production có thể làm tăng bề mặt tấn công. Nền tảng cần kiểm tra cấu hình, đánh giá chính sách và yêu cầu người có thẩm quyền chấp thuận trước khi áp dụng.

Điểm quan trọng là tự động hóa và phê duyệt không đối lập nhau. Một workflow có thể tự động thu thập thông tin, kiểm tra điều kiện, chuẩn bị thay đổi, gửi yêu cầu phê duyệt và tự thực thi sau khi được chấp thuận. Con người quyết định ở điểm cần phán đoán; hệ thống xử lý các bước có thể chuẩn hóa.

## 2. Phân biệt xác thực, phân quyền, kiểm tra chính sách và phê duyệt

Bốn khái niệm thường bị gộp thành một bước “kiểm tra quyền”, nhưng chúng có mục đích khác nhau.

| Cơ chế | Câu hỏi | Ví dụ |
|---|---|---|
| Xác thực (authentication) | Ai đang gửi yêu cầu? | Người dùng đăng nhập qua hệ thống danh tính và có phiên hợp lệ |
| Phân quyền (authorization) | Danh tính này được phép thực hiện hành động nào trên tài nguyên nào? | Thành viên `team-finance` được tạo database trong project của nhóm |
| Kiểm tra chính sách (policy evaluation) | Yêu cầu có đáp ứng quy tắc, giới hạn và điều kiện bắt buộc không? | Database phải nằm trong vùng được phép, có backup và không vượt quota |
| Phê duyệt (approval) | Người có thẩm quyền đã chấp thuận thay đổi cụ thể này chưa? | Chủ sở hữu môi trường production chấp thuận tăng quota vượt ngưỡng |

Một yêu cầu hợp lệ thường cần đi qua các kiểm tra phù hợp theo thứ tự. Người dùng đã xác thực không có nghĩa họ được quyền thay đổi mọi tài nguyên. Người dùng có quyền thao tác cũng không có nghĩa yêu cầu đáp ứng policy. Một yêu cầu đáp ứng policy vẫn có thể cần phê duyệt nếu chính sách yêu cầu người chịu trách nhiệm chấp nhận rủi ro hoặc chi phí cụ thể.

Phê duyệt cũng không thay thế policy. Người duyệt không nên có khả năng tùy ý bỏ qua các kiểm soát bắt buộc chỉ bằng một nút “Approve”. Nếu chính sách cho phép ngoại lệ, đó là một quy trình riêng có phạm vi, thẩm quyền, thời hạn và bằng chứng rõ ràng.

## 3. Tiêu chí phân loại thao tác

Không nên phân loại chỉ dựa trên tên tài nguyên hoặc màn hình nơi người dùng thao tác. Cùng một loại hành động có thể có mức rủi ro khác nhau tùy môi trường, phạm vi ảnh hưởng, dữ liệu, quyền và khả năng đảo ngược.

Ví dụ, tạo database development rỗng trong quota có thể được tự động hóa. Tạo database production chứa dữ liệu nhạy cảm, cần kết nối từ nhiều mạng hoặc có chi phí lớn có thể cần phê duyệt bổ sung. Vì vậy, quyết định nên dựa trên thuộc tính của yêu cầu cụ thể.

### 3.1. Phạm vi ảnh hưởng (blast radius)

Hỏi thay đổi ảnh hưởng tới một người dùng, một dịch vụ, một nhóm, một môi trường hay toàn nền tảng. Thay đổi cấu hình của namespace riêng thường có phạm vi nhỏ hơn thay đổi network policy ở cấp cluster. Thao tác có thể làm gián đoạn nhiều tenant cần mức kiểm soát cao hơn.

### 3.2. Mức độ nhạy cảm của dữ liệu

Thao tác liên quan dữ liệu công khai hoặc dữ liệu thử nghiệm thường có rủi ro khác với dữ liệu cá nhân, tài chính, xác thực hoặc dữ liệu chịu yêu cầu lưu giữ. Đọc, xuất, chia sẻ, xóa hoặc thay đổi quyền truy cập dữ liệu nhạy cảm cần được đánh giá theo chính sách dữ liệu áp dụng.

### 3.3. Quyền và mức đặc quyền

Thao tác dùng quyền của chính dịch vụ hoặc nhóm có thể có rủi ro thấp hơn thao tác cấp quyền quản trị, tạo service account có đặc quyền rộng hoặc thay đổi danh tính có thể truy cập nhiều hệ thống. Các hành động nâng quyền cần được kiểm soát chặt, có thời hạn và có thể truy vết.

### 3.4. Khả năng đảo ngược

Một thay đổi có thể được hoàn tác dễ dàng nếu cấu hình cũ được lưu và việc rollback không làm mất dữ liệu. Xóa dữ liệu, thu hồi khóa mã hóa, thay đổi schema không tương thích hoặc công bố endpoint ra Internet có thể khó đảo ngược hoàn toàn. Mức độ khó phục hồi là yếu tố quan trọng khi quyết định có cần phê duyệt.

### 3.5. Tác động tài chính và năng lực

Tạo tài nguyên nhỏ trong quota có thể tự động. Tăng mạnh số node, cấp GPU, mở rộng database lớn hoặc bật dịch vụ tính phí cao có thể vượt ngân sách đã dự kiến. Cần xét chi phí hiện tại, chi phí định kỳ, thời gian tồn tại và đơn vị chịu chi phí.

### 3.6. Nghĩa vụ và chính sách

Một số thao tác phải tuân theo yêu cầu kiểm toán, bảo vệ dữ liệu, quản lý thay đổi hoặc phân tách nhiệm vụ. Nếu chính sách yêu cầu phê duyệt trước, workflow phải thực thi điều kiện đó ngay cả khi thao tác có vẻ đơn giản về kỹ thuật.

### 3.7. Mức độ chuẩn hóa

Thao tác đã có mẫu, giới hạn và kiểm thử rõ ràng thường phù hợp với tự động hóa. Thay đổi mới, chưa có quy trình chuẩn hoặc yêu cầu vượt khỏi golden path có thể cần review để hiểu tác động trước khi thực hiện.

## 4. Ma trận phân loại tham khảo

Bảng dưới đây là điểm khởi đầu để thiết kế policy. Tổ chức cần điều chỉnh theo rủi ro, nghĩa vụ và mô hình vận hành thực tế.

| Đặc điểm yêu cầu | Cách xử lý thường phù hợp | Ví dụ |
|---|---|---|
| Phạm vi nhỏ, trong sandbox hoặc development, dễ hoàn tác, nằm trong quota | Tự động sau khi kiểm tra quyền và policy | Tạo namespace development, tạo repository từ template |
| Thao tác chuẩn, đã được kiểm thử, rủi ro thấp hoặc trung bình, có giới hạn rõ | Tự động và ghi audit; có thể thông báo owner | Tạo database staging theo cấu hình chuẩn, cấp queue trong quota |
| Ảnh hưởng production nhưng đã nằm trong quy trình phát hành được kiểm soát | Tự động khi các gate bắt buộc đạt; phê duyệt theo policy nếu yêu cầu | Triển khai production qua pipeline đã được phê duyệt |
| Tác động lớn, khó đảo ngược, chi phí vượt ngưỡng hoặc ảnh hưởng nhiều nhóm | Cần phê duyệt trước khi thực thi | Tăng mạnh capacity, thay đổi mạng dùng chung, xóa database production |
| Thay đổi quyền đặc quyền hoặc truy cập dữ liệu nhạy cảm | Phê duyệt có phân tách nhiệm vụ hoặc kiểm soát tăng cường | Cấp quyền admin, xuất dữ liệu nhạy cảm, thay đổi chính sách truy cập |
| Yêu cầu ngoài chuẩn hoặc cần chấp nhận rủi ro | Review ngoại lệ theo quy trình riêng | Dùng vùng triển khai chưa nằm trong danh mục được hỗ trợ |

Không nên suy luận rằng mọi thao tác production đều cần người bấm duyệt. Một triển khai production có thể tự động nếu thay đổi đã qua kiểm thử, policy gate và cơ chế phát hành được tổ chức chấp nhận. Ngược lại, một thao tác trên môi trường test vẫn có thể cần phê duyệt nếu nó truy cập dữ liệu production hoặc cấp quyền rộng.

## 5. Ví dụ về thao tác tự động

Thao tác phù hợp với tự động hóa thường có mục đích rõ, đầu vào được xác thực, giới hạn đã công bố, cách thực hiện lặp an toàn và khả năng quan sát.

### 5.1. Tạo repository từ template

Người dùng chọn template được hỗ trợ, nhập tên dịch vụ và nhóm sở hữu. IDP xác thực người dùng, kiểm tra quyền tạo repository trong namespace tương ứng, kiểm tra tên chưa bị sử dụng và xác thực metadata. Nếu hợp lệ, workflow tạo repository, áp dụng quyền nhóm, đăng ký service catalog và trả liên kết.

Đây là thao tác thường có thể tự động vì các điều kiện được chuẩn hóa và kết quả có thể kiểm tra. Nếu người dùng muốn tạo repository trong tổ chức hoặc nhóm mà họ không quản lý, yêu cầu phải bị từ chối hoặc chuyển sang quy trình cấp quyền thích hợp.

### 5.2. Tạo tài nguyên development trong quota

Một nhóm yêu cầu database development theo cấu hình chuẩn. IDP kiểm tra owner, môi trường, quota, vùng được phép, chính sách backup và giới hạn chi phí. Khi tất cả điều kiện đạt, hệ thống tự cấp database, tạo tham chiếu secret và ghi quan hệ tài nguyên vào catalog.

Người dùng không cần chờ người duyệt từng database nếu tổ chức đã cho phép nhóm tự quản lý tài nguyên development trong giới hạn xác định. Nếu yêu cầu vượt quota hoặc chọn vùng không được phép, workflow dừng và giải thích điều kiện không đạt.

### 5.3. Triển khai qua golden path

Pipeline có thể tự chạy lint, test, quét dependency, build artifact, kiểm tra policy và triển khai lên staging. Với production, pipeline có thể tiếp tục tự động nếu thay đổi đáp ứng các điều kiện phát hành và mô hình kiểm soát của tổ chức cho phép. Việc tự động hóa giúp giảm thao tác thủ công và giữ cùng một quy trình cho mọi lần triển khai.

### 5.4. Mở rộng trong giới hạn được cấp

Một dịch vụ có thể tự tăng replica hoặc dung lượng trong giới hạn quota và autoscaling policy đã được phê duyệt. Hệ thống quan sát mức sử dụng và tự điều chỉnh để đáp ứng tải. Khi vượt ngưỡng đã cho phép hoặc phát sinh chi phí lớn, workflow có thể yêu cầu review hoặc phê duyệt bổ sung.

## 6. Ví dụ về thao tác cần phê duyệt

Phê duyệt phù hợp khi cần một người có thẩm quyền xem xét bối cảnh, chấp nhận tác động hoặc xác nhận sự phân tách trách nhiệm.

### 6.1. Thay đổi mạng dùng chung

Một nhóm yêu cầu mở cổng từ Internet vào load balancer dùng chung hoặc thêm rule cho phép kết nối tới nhiều namespace. Thay đổi có thể ảnh hưởng tới nhiều dịch vụ và tạo bề mặt tấn công mới. Workflow nên thu thập nguồn, đích, cổng, giao thức, lý do nghiệp vụ, thời hạn và các dịch vụ bị ảnh hưởng. Sau khi policy kiểm tra, owner mạng hoặc vai trò bảo mật có thẩm quyền xem xét trước khi thực thi.

### 6.2. Cấp quyền đặc quyền

Yêu cầu cấp quyền quản trị cluster, quyền đọc secret production hoặc quyền truy cập dữ liệu nhạy cảm cần kiểm soát tăng cường. Phê duyệt nên dựa trên nhiệm vụ cụ thể, phạm vi tối thiểu và thời hạn. Nếu phù hợp, sử dụng quyền tạm thời (just-in-time access) thay vì cấp quyền vĩnh viễn.

### 6.3. Xóa dữ liệu production

Xóa database, bucket hoặc dữ liệu nghiệp vụ có thể không thể phục hồi đầy đủ. Workflow cần xác minh owner, phụ thuộc, backup, retention, yêu cầu lưu giữ và kế hoạch ngừng dịch vụ. Người có thẩm quyền cần xác nhận phạm vi và thời điểm trước khi thao tác xóa được thực hiện.

### 6.4. Vượt quota hoặc tăng chi phí đáng kể

Một nhóm yêu cầu tăng dung lượng database gấp nhiều lần hoặc cấp thêm node có chi phí cao. Hệ thống có thể tự tính chi phí dự kiến, kiểm tra ngân sách và đưa thông tin cho cost owner hoặc người quản lý có thẩm quyền. Việc phê duyệt cần xác định thời hạn và chi phí định kỳ, không chỉ chi phí tạo ban đầu.

### 6.5. Ngoại lệ chính sách

Nếu dịch vụ cần dùng một vùng, loại dữ liệu hoặc cấu hình nằm ngoài tiêu chuẩn, yêu cầu phải nêu rõ lý do, phạm vi, rủi ro và biện pháp giảm thiểu. Người có thẩm quyền về chính sách hoặc rủi ro quyết định ngoại lệ. Phê duyệt ngoại lệ không nên được hiểu là miễn trừ vĩnh viễn; cần có ngày hết hạn và kế hoạch xem xét.

## 7. Phê duyệt dựa trên thuộc tính của yêu cầu

Một mô hình policy tốt không gắn cứng “resource type = approval” cho mọi trường hợp. Nó đánh giá các thuộc tính của yêu cầu và bối cảnh.

Ví dụ, cùng là yêu cầu tạo database:

| Thuộc tính | Trường hợp A | Trường hợp B |
|---|---|---|
| Môi trường | Development | Production |
| Phân loại dữ liệu | Test data | Dữ liệu tài chính nhạy cảm |
| Kích thước | Nhỏ, trong quota | Lớn, vượt quota |
| Truy cập mạng | Nội bộ trong namespace | Nhiều mạng và đối tác bên ngoài |
| Backup / retention | Theo mặc định development | Yêu cầu lưu giữ và khôi phục đặc thù |
| Cách xử lý | Tự động sau policy checks | Cần phê duyệt của owner dữ liệu và cost owner theo policy |

Để ra quyết định, policy engine có thể xem xét:

- `environment`: development, staging hay production.
- `data_classification`: loại dữ liệu mà tài nguyên xử lý.
- `resource_scope`: phạm vi tài nguyên và số consumer bị ảnh hưởng.
- `requested_privileges`: quyền mà thao tác cần sử dụng hoặc cấp mới.
- `estimated_cost`: chi phí một lần và chi phí định kỳ.
- `reversibility`: khả năng hoàn tác và khôi phục.
- `policy_exception`: yêu cầu có nằm ngoài tiêu chuẩn hay không.
- `change_window`: thời điểm và điều kiện triển khai.
- `owner` và `approver_role`: các vai trò chịu trách nhiệm.

Không nhất thiết phải tạo một điểm số rủi ro phức tạp. Một tập quy tắc rõ ràng, có giải thích và được kiểm thử thường dễ quản trị hơn một điểm tổng hợp mà không ai hiểu vì sao yêu cầu bị chuyển sang phê duyệt. Nếu sử dụng risk score, cần công bố các yếu tố, ngưỡng, cách xử lý trường hợp thiếu dữ liệu và người sở hữu mô hình.

## 8. Kiến trúc workflow yêu cầu và phê duyệt

Một workflow thường có lớp tiếp nhận, xác thực, đánh giá policy, quyết định tự động hoặc chờ duyệt, thực thi và ghi nhận kết quả.

```mermaid
flowchart TD
    A[Người dùng gửi yêu cầu] --> B[Xác thực danh tính]
    B --> C[Kiểm tra quyền và dữ liệu]
    C --> D[Đánh giá policy và rủi ro]
    D -->|Không hợp lệ| E[Từ chối và giải thích]
    D -->|Tự động được phép| F[Thực thi tự động]
    D -->|Cần phê duyệt| G[Tạo approval request]
    G --> H[Người có thẩm quyền xem xét]
    H -->|Từ chối| I[Thông báo lý do]
    H -->|Chấp thuận| J[Kiểm tra lại điều kiện]
    J --> K[Thực thi thay đổi]
    F --> L[Kiểm tra kết quả]
    K --> L
    E --> M[Ghi audit]
    I --> M
    L --> M
    M --> N[Thông báo trạng thái]
```

### 8.1. Thu thập yêu cầu có cấu trúc

Yêu cầu nên có ID, người gửi, dịch vụ, tài nguyên, môi trường, hành động, trạng thái mong muốn, lý do, thời hạn và dữ liệu cần thiết để đánh giá. Tránh dùng một ô văn bản tự do duy nhất cho mọi thông tin vì khó xác thực và khó áp dụng policy nhất quán.

### 8.2. Đánh giá tự động trước khi gửi duyệt

Trước khi gửi tới người duyệt, workflow nên thực hiện các kiểm tra có thể tự động: danh tính, quyền gửi yêu cầu, schema, quota, phạm vi, policy và ước tính tác động. Điều này giúp người duyệt nhận một yêu cầu đã được chuẩn hóa thay vì phải tự tìm thông tin cơ bản.

### 8.3. Chọn đúng người duyệt

Người duyệt cần có thẩm quyền đối với loại thay đổi và phạm vi bị ảnh hưởng. Cost owner có thể duyệt chi phí; owner môi trường có thể duyệt thay đổi production; security owner có thể duyệt ngoại lệ kiểm soát. Không nên gửi mọi yêu cầu tới một nhóm quản trị chung nếu nhóm đó không có đủ ngữ cảnh hoặc quyền quyết định.

### 8.4. Kiểm tra lại trước khi thực thi

Điều kiện có thể thay đổi trong lúc chờ phê duyệt: quota đã được dùng, tài nguyên đã bị xóa, phiên bản cấu hình đã thay đổi hoặc quyền của người yêu cầu đã bị thu hồi. Sau khi được duyệt, hệ thống cần đánh giá lại các điều kiện quan trọng và xác nhận yêu cầu vẫn khớp với nội dung đã được chấp thuận.

Nếu nội dung thay đổi đáng kể sau khi duyệt, cần yêu cầu phê duyệt lại. Không nên dùng một approval cũ để thực thi một thay đổi có phạm vi hoặc tác động khác.

## 9. Trạng thái của yêu cầu

Trạng thái rõ ràng giúp người dùng biết yêu cầu đang ở đâu và ai cần hành động.

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Draft | Người dùng đang chuẩn bị yêu cầu | Hoàn thiện dữ liệu và gửi |
| Submitted | Yêu cầu đã được tiếp nhận | Hệ thống xác thực và đánh giá |
| Validating | Đang kiểm tra quyền, policy và dữ liệu | Chờ kết quả kiểm tra |
| Rejected | Không đáp ứng điều kiện hoặc bị từ chối | Xem lý do và sửa hoặc gửi yêu cầu mới |
| Auto-approved | Được policy cho phép thực hiện tự động | Workflow bắt đầu thực thi |
| Pending approval | Đang chờ người có thẩm quyền | Người duyệt xem xét trong thời hạn |
| Approved | Đã được chấp thuận | Kiểm tra lại điều kiện và thực thi |
| Approval denied | Người duyệt không chấp thuận | Hiển thị lý do và lựa chọn tiếp theo |
| Executing | Đang áp dụng thay đổi | Theo dõi tiến trình |
| Succeeded | Thao tác hoàn tất và đã xác minh kết quả | Trả thông tin tài nguyên hoặc thay đổi |
| Failed | Thực thi thất bại | Xem lỗi, thử lại an toàn hoặc chuyển hỗ trợ |
| Expired / Cancelled | Hết hạn hoặc bị hủy | Gửi yêu cầu mới nếu vẫn cần |

Tên trạng thái có thể khác tùy hệ thống, nhưng cần phân biệt “đã được duyệt” với “đã thực thi thành công”. Một người bấm Approve không có nghĩa tài nguyên đã được tạo hoặc cấu hình đã được áp dụng.

## 10. Thiết kế trải nghiệm cho người duyệt

Người duyệt cần đủ thông tin để ra quyết định mà không phải điều tra lại từ đầu. Một approval request nên trình bày:

- Người gửi và nhóm sở hữu.
- Hành động cụ thể, tài nguyên và môi trường bị ảnh hưởng.
- Giá trị hiện tại và giá trị được đề xuất.
- Lý do nghiệp vụ và thời điểm cần hoàn thành.
- Kết quả kiểm tra quyền và policy.
- Phạm vi ảnh hưởng, dependency và các consumer liên quan.
- Chi phí ước tính hoặc tác động tới capacity nếu có.
- Khả năng rollback, backup và phương án khôi phục.
- Các yêu cầu hoặc bằng chứng liên quan.
- Thời hạn phê duyệt và điều gì xảy ra khi hết hạn.

Người duyệt cần có các lựa chọn rõ: chấp thuận, từ chối với lý do hoặc yêu cầu bổ sung thông tin. Không nên có nút “Approve” mà không hiển thị chính xác thay đổi sẽ được thực thi.

Nếu yêu cầu bị từ chối, lý do cần đủ cụ thể để người gửi biết cách sửa. Ví dụ, “không đáp ứng chính sách” ít hữu ích hơn “yêu cầu mở truy cập công khai cho database production; chính sách chỉ cho phép kết nối qua private endpoint”.

## 11. Phân tách nhiệm vụ và tránh phê duyệt hình thức

Với thao tác có rủi ro cao, người gửi không nên tự phê duyệt yêu cầu của chính mình nếu chính sách yêu cầu kiểm soát độc lập. Đây là nguyên tắc phân tách nhiệm vụ (separation of duties).

Một số cách áp dụng:

- Người yêu cầu và người duyệt phải là hai danh tính khác nhau đối với loại thay đổi được quy định.
- Người duyệt phải thuộc vai trò hoặc nhóm có thẩm quyền cho tài nguyên và môi trường tương ứng.
- Thay đổi bảo mật cần người có trách nhiệm bảo mật hoặc owner kiểm soát xem xét.
- Thay đổi chi phí lớn cần cost owner hoặc người có ngân sách phê duyệt.
- Quyền đặc quyền có thể cần hai người hoặc cơ chế xác nhận bổ sung tùy mức rủi ro.

Không nên yêu cầu hai người duyệt cho mọi tác vụ. Số lượng và vai trò người duyệt cần tương xứng với tác động. Nếu mọi yêu cầu nhỏ đều cần nhiều người phê duyệt, thời gian chờ tăng mà không tạo thêm giá trị kiểm soát.

Phê duyệt cũng cần có ý nghĩa thực chất. Người duyệt phải có đủ thông tin, thời gian hợp lý và khả năng từ chối. Nếu người duyệt chỉ nhấn nút theo thói quen vì không hiểu thay đổi, workflow đang tạo ra một bước hình thức.

## 12. Thời hạn, nhắc việc và xử lý yêu cầu chờ

Approval request cần có thời hạn hợp lý. Yêu cầu có thể hết hạn khi bối cảnh thay đổi hoặc không còn cần thiết. Workflow nên nhắc người duyệt theo mức ưu tiên, có cơ chế chuyển cấp khi quá hạn và thông báo cho người gửi về trạng thái.

Một số nguyên tắc:

- Xác định SLA phản hồi theo mức rủi ro và mức độ khẩn cấp.
- Nhắc người duyệt trước khi quá hạn.
- Escalate tới vai trò dự phòng nếu người duyệt chính không sẵn sàng.
- Tự hết hạn yêu cầu sau thời gian đã công bố nếu chưa có quyết định.
- Không tự động coi im lặng là chấp thuận đối với thay đổi rủi ro cao.
- Khi yêu cầu hết hạn, yêu cầu người dùng gửi lại nếu điều kiện đã thay đổi.

Với các thao tác được phép tự động, không nên tạo approval giả chỉ để có dấu vết. Hãy ghi nhận kết quả policy evaluation và danh tính đã thực hiện. Audit của quyết định tự động khác với audit của quyết định do con người phê duyệt.

## 13. Tính an toàn của thực thi sau phê duyệt

Phê duyệt chỉ có giá trị nếu workflow thực thi đúng thay đổi đã được xem xét. Cần bảo vệ mối liên hệ giữa nội dung yêu cầu, quyết định và thao tác cuối cùng.

### 13.1. Đóng băng nội dung được duyệt

Khi gửi duyệt, tạo một phiên bản hoặc snapshot của các thuộc tính quan trọng: tài nguyên, môi trường, cấu hình, phạm vi mạng, chi phí dự kiến và người chịu trách nhiệm. Nếu người dùng sửa các trường đó, approval cũ không còn áp dụng cho nội dung mới.

### 13.2. Kiểm tra lại điều kiện

Ngay trước khi thực thi, kiểm tra quyền hiện tại, policy, quota, trạng thái tài nguyên và hiệu lực phê duyệt. Điều này tránh tình huống người dùng mất quyền sau khi gửi yêu cầu nhưng workflow vẫn thực thi theo quyền cũ.

### 13.3. Idempotency và retry

Nếu workflow timeout sau khi hệ thống đích đã áp dụng thay đổi, lần thử lại không được tạo tác động trùng. Dùng request ID hoặc idempotency key, lưu trạng thái từng bước và kiểm tra trạng thái thực tế trước khi lặp thao tác.

### 13.4. Rollback và phục hồi

Với thay đổi có thể đảo ngược, xác định cấu hình trước đó, cách khôi phục và điều kiện kích hoạt rollback. Với thao tác không thể đảo ngược như xóa dữ liệu, cần backup, xác minh phạm vi, thời gian chờ hoặc cơ chế xác nhận bổ sung trước khi thực hiện theo chính sách.

### 13.5. Ghi audit

Audit record nên lưu người yêu cầu, người duyệt, vai trò, thời điểm, nội dung được duyệt, kết quả policy, phiên bản workflow, thao tác thực thi và kết quả. Không ghi secret hoặc dữ liệu nhạy cảm không cần thiết vào log. Bằng chứng cần đủ để tái dựng ai đã quyết định điều gì và hệ thống đã làm gì.

## 14. Quy trình khẩn cấp và break-glass

Sự cố nghiêm trọng có thể đòi hỏi thao tác nhanh vượt khỏi luồng phê duyệt thông thường, ví dụ thu hồi credential bị lộ hoặc chặn một luồng mạng đang gây rủi ro. Cơ chế break-glass cho phép một vai trò được chỉ định thực hiện hành động khẩn cấp trong điều kiện giới hạn.

Break-glass không nên là đường tắt tiện lợi cho công việc thường ngày. Cần có:

- Danh sách hành động khẩn cấp được phép và vai trò có thể sử dụng.
- Xác thực tăng cường và lý do bắt buộc.
- Quyền tối thiểu, thời hạn ngắn và phạm vi tài nguyên xác định.
- Ghi audit không thể bị người thực hiện tự xóa hoặc sửa.
- Thông báo ngay cho các owner và nhóm chịu trách nhiệm.
- Review sau sự cố trong thời hạn quy định.
- Thu hồi quyền tạm thời và xác minh hệ thống trở lại trạng thái kiểm soát.

Nếu cần cho phép thực thi trước rồi review sau, chính sách phải định nghĩa rõ điều kiện khẩn cấp và vai trò chịu trách nhiệm. Không áp dụng cơ chế này cho mọi yêu cầu chỉ vì người dùng ghi “urgent”.

## 15. Ví dụ xuyên suốt: yêu cầu mở rộng database cho `invoice-api`

Giả sử `team-finance` đang vận hành `invoice-api` và muốn tăng dung lượng database staging để chạy kiểm thử tải.

**Trường hợp A: tăng trong quota.** Người dùng có quyền trên dịch vụ, chọn staging, nhập mức dung lượng nằm trong quota của nhóm. IDP xác thực, kiểm tra policy, capacity và chi phí dự kiến. Nếu đạt, workflow tự thay đổi cấu hình, xác minh database sẵn sàng và cập nhật catalog. Audit ghi nhận yêu cầu và kết quả policy. Không cần người duyệt từng lần.

**Trường hợp B: vượt quota và tạo chi phí định kỳ lớn.** Người dùng yêu cầu tăng dung lượng vượt giới hạn. IDP tính chi phí dự kiến, xác định cost owner và gửi yêu cầu phê duyệt. Người duyệt thấy mức hiện tại, mức mới, lý do kiểm thử, thời gian cần sử dụng và cách thu hồi sau thử nghiệm. Sau khi chấp thuận, workflow kiểm tra lại quota hoặc quyết định điều chỉnh quota theo đúng thẩm quyền, rồi mới thực hiện.

**Trường hợp C: yêu cầu truy cập dữ liệu production.** Nếu nhóm muốn sao chép dữ liệu production sang staging, đây là một yêu cầu khác với tăng dung lượng. Policy cần đánh giá phân loại dữ liệu, masking, quyền truy cập và retention. Có thể phải từ chối nếu không đáp ứng điều kiện, hoặc yêu cầu phê duyệt của data owner và security owner theo chính sách. Việc đã được duyệt tăng dung lượng không đồng nghĩa đã được duyệt truy cập dữ liệu production.

Ví dụ này cho thấy quyết định phụ thuộc vào mục đích, môi trường, dữ liệu, chi phí và quyền. Không nên gắn một quyết định phê duyệt duy nhất cho toàn bộ yêu cầu database.

## 16. Đo lường chất lượng workflow

Một workflow tốt cần giảm thời gian chờ mà vẫn duy trì chất lượng kiểm soát. Nên đo cả luồng tự động và luồng phê duyệt.

| Chỉ số | Cách đo | Ý nghĩa |
|---|---|---|
| Auto-fulfillment rate | Tỷ lệ yêu cầu hợp lệ được hoàn tất tự động | Cho biết bao nhiêu tác vụ chuẩn đã tự phục vụ được |
| Approval rate | Tỷ lệ yêu cầu được chấp thuận trên tổng yêu cầu cần duyệt | Giúp phát hiện policy hoặc hướng dẫn tạo ra yêu cầu không phù hợp |
| Approval lead time | Thời gian từ lúc gửi duyệt đến lúc có quyết định | Đo thời gian chờ người duyệt |
| End-to-end fulfillment time | Thời gian từ khi gửi yêu cầu đến khi xác minh hoàn tất | Đo trải nghiệm thực tế, bao gồm cả thời gian thực thi |
| Rejection rate by reason | Tỷ lệ từ chối theo lý do hoặc mã policy | Tìm vấn đề về quyền, đầu vào hoặc chính sách |
| Manual intervention rate | Tỷ lệ workflow cần người vận hành can thiệp ngoài thiết kế | Đánh giá mức độ tự động hóa và độ tin cậy |
| Approval expiry rate | Tỷ lệ yêu cầu hết hạn mà không có quyết định | Phát hiện thiếu người duyệt hoặc SLA không phù hợp |
| Change failure rate | Tỷ lệ thay đổi gây lỗi hoặc cần rollback | Kiểm tra chất lượng quyết định và thực thi |
| Policy violation / incident rate | Số vi phạm hoặc sự cố liên quan tới loại thao tác | Đánh giá hiệu quả kiểm soát |

Phân tích theo loại hành động, môi trường, nhóm và mức rủi ro. Một approval lead time cao có thể do thiếu người duyệt, yêu cầu thiếu thông tin hoặc quá nhiều bước không cần thiết. Auto-fulfillment rate thấp có thể cho thấy quy trình chưa được chuẩn hóa; không nên tăng tỷ lệ tự động bằng cách bỏ các kiểm tra bắt buộc.

Đặt chỉ số bảo vệ cùng với chỉ số tốc độ. Ví dụ, giảm thời gian cấp tài nguyên cần được xem cùng tỷ lệ cấp sai quyền, sự cố do cấu hình và chi phí vượt dự kiến. Mục tiêu là giảm ma sát cho yêu cầu hợp lệ, không phải tối đa hóa số thao tác được tự động thực hiện.

## 17. Những sai lầm thường gặp

**Yêu cầu phê duyệt cho mọi thao tác.** Cách làm này tạo hàng đợi, làm giảm giá trị tự phục vụ và khiến người duyệt phải xử lý nhiều yêu cầu ít rủi ro. Hãy tự động hóa những tác vụ chuẩn trong giới hạn đã định.

**Tự động hóa mà không kiểm tra ngữ cảnh.** Một thao tác được phép ở development có thể không được phép ở production. Policy cần đánh giá môi trường, dữ liệu, quyền, chi phí và phạm vi.

**Nhầm phân quyền với phê duyệt.** Có quyền thực hiện không đồng nghĩa đã có quyết định chấp nhận rủi ro; có phê duyệt cũng không cấp cho workflow quyền vượt quá phạm vi được phép.

**Để người gửi tự duyệt thay đổi rủi ro cao.** Điều này làm mất tính độc lập của kiểm soát khi chính sách yêu cầu phân tách nhiệm vụ. Hãy xác định vai trò người duyệt và kiểm tra xung đột danh tính.

**Phê duyệt không gắn với nội dung cụ thể.** Nếu cấu hình thay đổi sau khi duyệt, workflow có thể thực thi nội dung mà người duyệt chưa xem. Hãy snapshot yêu cầu và kiểm tra lại trước khi thực thi.

**Không phân biệt approved và succeeded.** Người dùng tưởng thay đổi đã hoàn tất trong khi workflow còn lỗi. Hãy hiển thị trạng thái phê duyệt và trạng thái thực thi riêng.

**Không có thời hạn hoặc escalation.** Yêu cầu bị treo vô thời hạn. Hãy đặt SLA, nhắc việc, chuyển cấp và quy tắc hết hạn.

**Dùng break-glass cho công việc thường ngày.** Đường khẩn cấp mất ý nghĩa và khó kiểm soát. Hãy giới hạn điều kiện, quyền, thời hạn và review sau sử dụng.

**Đo tốc độ mà bỏ qua chất lượng.** Tăng tỷ lệ tự động nhưng gây sự cố hoặc cấp quyền quá rộng là kết quả xấu. Hãy theo dõi chỉ số bảo vệ và sự cố cùng với thời gian hoàn thành.

## 18. Danh sách kiểm tra thiết kế

- [ ] Mỗi loại thao tác có mục đích, phạm vi và owner rõ ràng.
- [ ] Xác thực, phân quyền, policy evaluation và approval được tách biệt.
- [ ] Quyết định tự động hay cần duyệt dựa trên rủi ro và bối cảnh cụ thể.
- [ ] Tiêu chí gồm blast radius, dữ liệu, đặc quyền, khả năng đảo ngược, chi phí và nghĩa vụ.
- [ ] Tác vụ tự động có giới hạn, idempotency, trạng thái và audit.
- [ ] Yêu cầu cần duyệt có dữ liệu đủ để người duyệt ra quyết định.
- [ ] Người duyệt có đúng thẩm quyền và tuân thủ separation of duties khi cần.
- [ ] Nội dung được duyệt được đóng băng hoặc version hóa.
- [ ] Workflow kiểm tra lại quyền, policy và trạng thái trước khi thực thi.
- [ ] Approved và succeeded là hai trạng thái riêng.
- [ ] Có SLA, nhắc việc, escalation và expiration.
- [ ] Break-glass có quyền tối thiểu, thời hạn ngắn và review sau sử dụng.
- [ ] Audit lưu đủ quyết định và kết quả nhưng không chứa secret.
- [ ] Có chỉ số tốc độ, chất lượng, sự cố và mức can thiệp thủ công.

## 19. Bài tập áp dụng

Chọn năm thao tác trong IDP: tạo repository, tạo database staging, tăng quota production, mở rule mạng dùng chung và cấp quyền đọc secret. Với mỗi thao tác, xác định môi trường, owner, phạm vi ảnh hưởng, dữ liệu, đặc quyền, khả năng đảo ngược và tác động chi phí. Sau đó quyết định thao tác nào được tự động, thao tác nào cần phê duyệt và ai có thẩm quyền quyết định.

Thiết kế một workflow cho thao tác cần phê duyệt. Mô tả dữ liệu người dùng phải cung cấp, các kiểm tra tự động trước khi gửi duyệt, nội dung người duyệt nhìn thấy, điều kiện kiểm tra lại sau khi được duyệt và trạng thái nếu thực thi thất bại. Cuối cùng, chọn một chỉ số tốc độ và một chỉ số bảo vệ để đánh giá hiệu quả.

## Kết luận

IDP cần tự động hóa những thao tác chuẩn, có phạm vi rõ và nằm trong giới hạn được phép, đồng thời yêu cầu phê duyệt khi thay đổi có rủi ro, tác động, chi phí hoặc nghĩa vụ cần người có thẩm quyền chấp nhận. Quyết định phải dựa trên ngữ cảnh của từng yêu cầu và được thực thi nhất quán qua xác thực, phân quyền, policy, workflow và audit. Khi người dùng hiểu vì sao một yêu cầu được tự động hoặc phải chờ duyệt, còn người duyệt có đủ thông tin và trách nhiệm, nền tảng có thể giảm thời gian chờ mà vẫn duy trì kiểm soát đáng tin cậy.
