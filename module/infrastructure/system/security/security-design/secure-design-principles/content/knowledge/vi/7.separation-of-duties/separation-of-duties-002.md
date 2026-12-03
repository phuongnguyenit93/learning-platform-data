# Tách người tạo và người phê duyệt trong Separation of Duties

## 1. Vì sao người tạo không nên tự phê duyệt?

Trong các nghiệp vụ nhạy cảm, một người có thể thực hiện sai hoặc cố ý lạm dụng quyền nếu họ vừa **đề xuất thay đổi**, vừa **xác nhận thay đổi đó là hợp lệ**, rồi cho phép hệ thống thực thi. Nguyên tắc **Separation of Duties (SoD – phân tách nhiệm vụ)** giảm rủi ro này bằng cách phân chia các bước có khả năng xung đột về trách nhiệm và quyền hạn.

Một hình thức phổ biến của SoD là **maker–checker**:

- **Maker – người tạo:** lập yêu cầu, mô tả tác động và cung cấp dữ liệu cần thiết.
- **Checker/approver – người kiểm tra, phê duyệt:** có quyền xem xét yêu cầu và đưa ra quyết định chấp thuận hoặc từ chối, theo phạm vi được giao.
- **Executor – thành phần thực thi:** chỉ thực hiện đúng nội dung đã được phê duyệt và thỏa điều kiện thực thi; có thể là một dịch vụ tự động, không nhất thiết là người thứ ba.

Ví dụ, kỹ sư đề xuất cấp quyền quản trị production cho một tài khoản. Nếu cùng kỹ sư đó có thể tự phê duyệt, một lỗi hoặc một tài khoản bị chiếm có thể dẫn đến leo thang đặc quyền mà không qua đánh giá độc lập. Thiết kế an toàn yêu cầu một **chủ thể khác, đủ thẩm quyền** xem xét đúng thay đổi trước khi áp dụng.

Trong module **Secure Design Principles**, tách người tạo và người phê duyệt gắn với:

- **Least privilege:** maker chỉ có quyền tạo yêu cầu, approver chỉ có quyền phê duyệt trong phạm vi, executor chỉ có quyền thực thi đúng thao tác đã duyệt.
- **Secure by default:** thay đổi nhạy cảm có trạng thái ban đầu **chờ phê duyệt**, không tự động được xem là chấp thuận.
- **Defense in depth:** phân quyền theo vai trò, xác thực danh tính, kiểm tra ràng buộc nhiệm vụ, kiểm soát tính toàn vẹn thay đổi và audit hỗ trợ nhau.
- **Fail securely:** lỗi xác minh người phê duyệt, trạng thái phê duyệt hoặc kết nối policy phải dẫn đến từ chối thao tác nhạy cảm.
- **Giảm bề mặt tấn công:** không mở đường thực thi trực tiếp bỏ qua quy trình phê duyệt.

Mục tiêu không phải thêm một nút “Approve” vào giao diện. Mục tiêu là **không có đường thực thi hợp lệ nào cho phép một người tự tạo và tự thông qua thay đổi cần kiểm soát độc lập**.

## 2. Khi nào cần cơ chế người tạo – người phê duyệt?

Không phải mọi thao tác đều cần hai người. SoD có chi phí về độ trễ, công sức vận hành và khả năng gián đoạn khi thiếu approver. Do đó cần áp dụng theo mức rủi ro, thiệt hại tiềm tàng và yêu cầu nghiệp vụ.

| Nghiệp vụ | Maker | Approver phù hợp | Điều kiện quan trọng |
|---|---|---|---|
| Cấp vai trò quản trị production | Người yêu cầu cấp quyền | Chủ sở hữu hệ thống hoặc người phụ trách bảo mật có thẩm quyền | Không tự phê duyệt; quyền cấp có phạm vi và thời hạn |
| Thay đổi chính sách IAM hoặc network nhạy cảm | Kỹ sư đề xuất thay đổi | Người chịu trách nhiệm hệ thống/phạm vi tác động | Phê duyệt gắn với đúng policy và phiên bản |
| Chuyển tiền hoặc cập nhật người thụ hưởng | Nhân viên lập giao dịch | Người duyệt giao dịch theo ngưỡng thẩm quyền | Kiểm tra số tiền, bên nhận và hạn mức |
| Phát hành thay đổi production có rủi ro cao | Người tạo bản thay đổi | Reviewer đủ quyền và độc lập theo quy tắc tổ chức | Không cho thay nội dung đã duyệt trước khi deploy |
| Xóa dữ liệu hoặc backup quan trọng | Người yêu cầu xóa | Chủ dữ liệu và/hoặc người được ủy quyền | Phạm vi dữ liệu và hậu quả phải rõ; có thể cần thêm xác nhận |
| Thay đổi cấu hình khóa hoặc bí mật đặc biệt | Người đề xuất xoay/chuyển khóa | Người có quyền kiểm soát an toàn khóa | Tránh một người nắm toàn bộ khả năng thao tác nhạy cảm |

Ví dụ, việc xem tài liệu nội bộ thông thường thường có thể được kiểm soát bằng phân quyền truy cập. Việc xóa toàn bộ bản sao lưu production hay cấp đặc quyền toàn cục có tác động lớn hơn, nên có thể cần **hai hoặc nhiều danh tính có thẩm quyền** xác nhận.

### SoD, two-person rule và dual control có giống nhau?

Các khái niệm có quan hệ nhưng không hoàn toàn đồng nghĩa:

- **Separation of duties:** thiết kế tổng thể để các nhiệm vụ xung đột không tập trung vào một chủ thể.
- **Maker–checker / four-eyes review:** một người đề xuất, một người khác đánh giá và phê duyệt.
- **Dual control / two-person rule:** trong một số nghiệp vụ đặc biệt, hành động chỉ được thực hiện khi có sự tham gia hoặc chấp thuận của hai chủ thể độc lập theo quy tắc cụ thể.

Một quy trình maker–checker chỉ thực sự thực thi SoD khi **kiểm tra được danh tính, thẩm quyền, tính độc lập theo chính sách và nội dung đã phê duyệt**. Hai lần bấm nút, hai tài khoản do một người sở hữu, hoặc hai chữ ký không ràng buộc nội dung thay đổi đều không tạo được bảo đảm mong muốn.

## 3. Xác định tác nhân, tài sản và ranh giới tin cậy

Giả sử doanh nghiệp có cổng quản trị dùng để cấp quyền truy cập dữ liệu báo cáo. Thành phần gồm giao diện người dùng, dịch vụ xác thực, API yêu cầu thay đổi, bộ quyết định policy, cơ sở dữ liệu workflow, hàng đợi và dịch vụ thực thi quyền.

Các tài sản cần bảo vệ là **quyền truy cập**, **danh tính**, **nội dung yêu cầu**, **quyết định phê duyệt**, **lịch sử thay đổi** và **quyền thực thi cuối cùng**.

```mermaid
flowchart LR
    M["Maker: tạo yêu cầu"] -->|"Đề xuất thay đổi"| A["Workflow API"]
    C["Approver: phê duyệt"] -->|"Duyệt / từ chối"| A
    A --> P["Policy: vai trò, phạm vi, SoD"]
    A --> S[("Lưu yêu cầu, phiên bản, quyết định")]
    A --> Q["Outbox / hàng đợi thực thi"]
    Q --> E["Executor có quyền giới hạn"]
    E --> T["Tài nguyên đích: IAM / dữ liệu"]
    A --> L["Audit độc lập"]
    E --> L
```

Điểm cần xác định không chỉ là danh tính maker và approver, mà còn là **nguồn đáng tin** cho việc liên kết họ với một con người thực tế và quyền được duyệt.

| Ranh giới | Đầu vào có thể bị giả mạo hoặc sử dụng sai | Kiểm soát cần đặt |
|---|---|---|
| Trình duyệt → API | `makerId`, `approverId`, `role`, tenant, trạng thái, cờ `approved=true` | Xác thực người gọi; lấy danh tính từ phiên đã xác minh; không tin các trường tự khai |
| API → policy/nguồn nhân sự | Vai trò người dùng đã hết hiệu lực, thông tin ủy quyền cũ | Kiểm tra quyền tại thời điểm quyết định theo chính sách nhất quán |
| API → kho workflow | Yêu cầu bị sửa sau duyệt, trạng thái chuyển trái phép | Ghi phiên bản, ràng buộc trạng thái, transaction và kiểm tra quyền |
| Kho workflow → executor | Sự kiện giả hoặc bị phát lại; nội dung không giống bản được duyệt | Xác minh phiên bản, trạng thái, nội dung; idempotency và quyền thực thi tối thiểu |
| Executor → tài nguyên đích | Tài khoản executor có quyền quản trị quá rộng | Danh tính dịch vụ riêng, kiểm soát mục tiêu, giới hạn action và resource |
| Ứng dụng → audit | Maker/approver xóa hoặc sửa lịch sử | Audit có cấu trúc, hạn chế quyền sửa/xóa, giám sát bất thường |

**Thiết kế phải bảo vệ cả đường API và mọi đường thực thi phụ**: tác vụ nền, script nội bộ, webhook, nút retry, công cụ hỗ trợ vận hành và giao diện quản trị. Nếu có một API trực tiếp cấp quyền mà không kiểm tra phê duyệt, quy trình maker–checker tại giao diện không ngăn được bypass.

## 4. Xây dựng vòng đời yêu cầu và phê duyệt

Hệ thống nên có trạng thái rõ ràng, không dùng một trường boolean `isApproved` để đại diện tất cả kết quả.

```mermaid
flowchart TD
    A["DRAFT: Maker soạn"] --> B["PENDING: Gửi xét duyệt"]
    B -->|"Checker đủ quyền đồng ý"| C{"Đủ số người phê duyệt?"}
    C -->|"Chưa"| B
    C -->|"Đủ"| D["APPROVED: Khóa phiên bản được duyệt"]
    B -->|"Từ chối"| R["REJECTED"]
    B -->|"Maker hủy"| X["CANCELLED"]
    B -->|"Hết hạn"| H["EXPIRED"]
    B -->|"Thay đổi nội dung"| A
    D -->|"Kiểm tra điều kiện thực thi"| E["EXECUTING"]
    E -->|"Thành công"| F["EXECUTED"]
    E -->|"Lỗi"| G["EXECUTION_FAILED / cần xử lý"]
```

### 4.1. Tạo yêu cầu

Maker được tạo yêu cầu đúng **loại hành động** và **phạm vi tài nguyên** mà mình được phép đề xuất. Ví dụ, người của tenant A không được tạo yêu cầu cấp quyền trên tài sản của tenant B nếu chính sách không cho phép.

Một yêu cầu nên lưu:

- `request_id`: định danh ổn định.
- `maker_person_id`: danh tính người tạo đã xác minh, không lấy từ body.
- `tenant_id` hoặc phạm vi tổ chức/tài nguyên chịu tác động.
- `action`, `target_resource` và `payload` mô tả chính xác thay đổi dự kiến.
- `revision` và dấu kiểm tính toàn vẹn nội dung nếu cần.
- `created_at`, `expires_at`, lý do thay đổi và mã liên kết phiếu nghiệp vụ.
- `status` và yêu cầu số lượng/mức thẩm quyền phê duyệt.

Maker có thể sửa nháp; sau khi gửi duyệt, mọi sửa đổi có ý nghĩa bảo mật phải **tạo phiên bản mới và làm mất hiệu lực các phê duyệt dành cho phiên bản cũ**.

### 4.2. Phê duyệt

Approver cần đăng nhập bằng danh tính có thể quy về một chủ thể thực tế theo mô hình tổ chức và phải đáp ứng các điều kiện:

1. **Không phải maker của yêu cầu** nếu policy yêu cầu hai người khác nhau.
2. Có quyền `approve` với **loại yêu cầu, tenant và tài nguyên cụ thể**.
3. Thỏa điều kiện độc lập bổ sung nếu có, chẳng hạn không thuộc nhóm xung đột lợi ích hoặc không được duyệt yêu cầu do chính mình ủy quyền.
4. Quyết định trên **phiên bản và nội dung cụ thể**, không chỉ trên một mã request.
5. Chỉ phê duyệt yêu cầu còn hiệu lực, ở trạng thái `PENDING`, không bị hủy/từ chối/hết hạn.
6. Không dùng lặp lại một danh tính để đếm đủ hai hoặc nhiều lượt duyệt.

Nếu người tạo cũng là quản trị viên, chỉ kiểm tra người đó có quyền `approve` vẫn **không đủ**. Cần ràng buộc SoD ở bước ra quyết định: `approver.person_id != request.maker_person_id` và các điều kiện độc lập bổ sung.

### 4.3. Thực thi đúng nội dung đã được chấp thuận

Executor chỉ được thực thi sau khi hệ thống xác minh request ở trạng thái được phép và **bản payload thực thi trùng với bản mà checker đã duyệt**. Không cho phép maker thay đổi `target_user`, `role`, `tenant`, `amount` hay `resource` giữa lúc duyệt và lúc thi hành.

Đối với tác vụ bất đồng bộ, sự kiện queue nên chứa ID, phiên bản và tham chiếu tới snapshot đã được phê duyệt; executor cần xác minh lại trạng thái và thông tin theo yêu cầu thiết kế. **Thông điệp queue không tự nó là bằng chứng phê duyệt hợp lệ.**

## 5. Các bất biến bảo mật phải giữ

**Bất biến (security invariant)** là điều bắt buộc vẫn đúng qua mọi cách gọi API, trạng thái, phiên bản và lỗi hệ thống. Có thể ghi thành bảng yêu cầu trước khi triển khai:

| Mã | Bất biến | Cách kiểm chứng |
|---|---|---|
| SOD-01 | Maker không thể phê duyệt chính yêu cầu mình tạo | Dùng cùng danh tính gọi API phê duyệt phải bị từ chối |
| SOD-02 | Checker phải có quyền phê duyệt **trên tài nguyên/phạm vi liên quan** | Checker tenant B không duyệt được thay đổi tenant A nếu thiếu ủy quyền hợp lệ |
| SOD-03 | Mỗi phê duyệt tính cho một người độc lập theo chính sách | Không đếm hai tài khoản của cùng người hoặc một quyết định gửi lại |
| SOD-04 | Phê duyệt ràng buộc đúng `request_id`, `revision` và nội dung | Đổi payload sau duyệt làm mất hiệu lực phê duyệt cũ |
| SOD-05 | Không thực thi trước khi đủ phê duyệt hợp lệ | Mọi endpoint, queue consumer và script executor đều kiểm tra trạng thái |
| SOD-06 | Request bị hủy, từ chối, hết hạn hoặc đã thực thi không được duyệt/thực thi như mới | Kiểm thử chuyển trạng thái trái phép và replay |
| SOD-07 | Lỗi policy, thiếu danh tính hoặc thiếu thông tin quyền không biến thành chấp thuận | Fault injection vào auth/policy, quan sát không có tác dụng phụ |
| SOD-08 | Quyền thực thi của service chỉ đủ cho action/resource đã duyệt | Kiểm tra IAM và thử thao tác ngoài phạm vi |
| SOD-09 | Các quyết định và thực thi có dấu vết không dễ bị sửa/xóa bởi chính chủ thể liên quan | Đối chiếu log audit và quyền truy cập nơi lưu sự kiện |
| SOD-10 | Hai yêu cầu đồng thời không thể tạo hai lần thực thi ngoài chủ đích | Test đồng thời, retry và idempotency |

Những bất biến này có ý nghĩa **mạnh hơn** việc thấy hai tên người trong bảng phê duyệt. Nếu cả hai tên do client tự khai hoặc một request đã sửa sau duyệt vẫn được thực thi, SoD chưa đạt mục tiêu.

## 6. Quyền theo vai trò và tài nguyên phải được kiểm tra cùng lúc

Một hệ thống có thể dùng **RBAC** để định nghĩa người tạo/người duyệt, **ABAC** để xét phạm vi tenant, ngưỡng giao dịch và trạng thái, hoặc **ReBAC** để kiểm tra mối quan hệ với dự án, tài nguyên hoặc chủ sở hữu.

Ví dụ với hệ thống cấp quyền production:

| Vai trò | `access-change:create` | `access-change:approve` | `access-change:execute` |
|---|---|---|---|
| Người yêu cầu quyền | Có, trong phạm vi nghiệp vụ được cho phép | Không hoặc phải đáp ứng SoD với yêu cầu do người khác tạo | Không |
| Reviewer được ủy quyền | Có thể có tùy chính sách | Có, trên scope được giao; không tự duyệt | Không |
| Executor service | Không | Không | Có, chỉ trên thao tác có approval hợp lệ |
| Quản trị kiểm toán | Chỉ khi có quyền tác nghiệp riêng | Không mặc nhiên được duyệt | Không mặc nhiên được thực thi |

Một reviewer có vai trò `security-approver` toàn cục chưa chắc được quyền duyệt **mọi tài nguyên**; cần xác định tenant, dự án, ứng dụng, cấp độ nhạy cảm và ngưỡng quyền.

### Trường hợp một người mang nhiều vai trò

Trong đội nhỏ, một nhân viên có thể vừa có role maker vừa có role checker. Đây không nhất thiết là lỗi nếu mỗi request được kiểm tra **maker và approver là hai người khác nhau** và các ràng buộc độc lập khác được đáp ứng. Với nghiệp vụ có rủi ro lớn, tổ chức có thể yêu cầu tách nhiệm vụ mạnh hơn: một người **không được đồng thời nắm hai role xung đột** trong cùng phạm vi, kể cả ở các request khác nhau.

Cần phân biệt:

- **Static SoD:** ngăn gán đồng thời những vai trò xung đột cho cùng một chủ thể.
- **Dynamic SoD:** cho phép một người có nhiều vai trò nhưng ngăn người đó thực hiện cả hai bước xung đột trên cùng một yêu cầu.

Chọn mức nào phải được ghi trong chính sách. Chỉ so `user_id` giữa hai tài khoản vẫn không đáp ứng yêu cầu nếu chính sách kiểm soát **con người** hoặc mối quan hệ lợi ích đứng sau những tài khoản đó.

### Ủy quyền và thay người duyệt

Nếu reviewer vắng mặt, có thể ủy quyền cho người khác theo chính sách, nhưng phải xác nhận người nhận ủy quyền đủ thẩm quyền, độc lập với maker, có phạm vi và thời hạn rõ ràng. Quyền được ủy quyền phải được kiểm tra ở thời điểm phê duyệt; không dùng “duyệt hộ” bằng tài khoản dùng chung hoặc nhập mật khẩu của người vắng mặt.

## 7. Ví dụ thực tế: yêu cầu cấp quyền quản trị production

### 7.1. Bối cảnh và mối đe dọa

Một doanh nghiệp sử dụng cổng quản lý quyền nội bộ. Kỹ sư Lan muốn cấp quyền `production-admin` cho một danh tính dịch vụ của dự án P trong 30 phút để xử lý sự cố. Lan phải lập yêu cầu với mục tiêu, lý do, thời hạn và ticket liên quan. Anh Minh là người được giao phê duyệt trong phạm vi dự án P.

Các rủi ro chính:

- **Tự phê duyệt:** Lan được cấp quyền reviewer và tự chấp thuận thay đổi của mình.
- **Vượt scope:** Reviewer dự án Q chấp thuận cấp quyền quản trị dự án P.
- **Sửa sau duyệt:** Ban đầu phê duyệt quyền `read-only`, sau đó thay thành `production-admin`.
- **Phát lại:** Sự kiện duyệt hoặc thực thi cũ được gửi lại để kéo dài quyền hoặc cấp lại ngoài thời hạn.
- **Đường tắt:** Một endpoint quản trị hoặc script cấp quyền trực tiếp không kiểm tra trạng thái workflow.
- **Tài khoản dùng chung:** Lan thao tác bằng hai tài khoản cùng chủ sở hữu để tạo cảm giác có hai người tham gia.
- **Quyền quá rộng của executor:** Service thực thi có thể cấp quyền trên mọi dự án, bất chấp scope được duyệt.

### 7.2. Tạo bản ghi thay đổi rõ phạm vi

```json
{
  "request_id": "chg-731",
  "maker_person_id": "person-lan",
  "tenant_id": "tenant-internal",
  "project_id": "project-p",
  "action": "iam:grant-temporary-role",
  "target_principal": "service-worker-p",
  "role": "production-admin",
  "duration_minutes": 30,
  "reason": "Khắc phục sự cố đã được ghi nhận",
  "revision": 1,
  "status": "PENDING",
  "required_distinct_approvers": 1
}
```

Đây là bản ghi **minh họa**, không phải một yêu cầu thực tế. `maker_person_id` được lấy từ danh tính người tạo đã xác minh tại máy chủ. Các trường thay đổi quyền được lưu trong bản ghi có phiên bản; reviewer phải nhìn thấy **toàn bộ nội dung có tác động bảo mật**, không chỉ tiêu đề hoặc lời giải thích.

### 7.3. Chính sách phê duyệt có thể diễn đạt thành quy tắc

```text
ALLOW approve(request) khi đồng thời:
  - người duyệt được xác thực bằng danh tính cá nhân hợp lệ;
  - request.state == PENDING và chưa hết hạn;
  - người duyệt khác người tạo theo quy tắc nhận diện con người;
  - người duyệt có quyền approve trên project-p;
  - thẩm quyền người duyệt đủ cho mức production-admin;
  - không tồn tại xung đột lợi ích/ủy quyền bị cấm;
  - người duyệt chấp thuận đúng revision và snapshot hiện hành.
Mọi trường hợp khác: DENY.
```

Nếu thay đổi có tác động đặc biệt cao, policy có thể đòi **hai reviewer khác nhau**, ví dụ một người sở hữu hệ thống và một người chịu trách nhiệm bảo mật. Khi đó `required_distinct_approvers` phải đi cùng yêu cầu về **vai trò/phạm vi riêng của từng nhóm**, không đơn thuần đếm hai lần duyệt bất kỳ.

### 7.4. Mã giả kiểm soát phê duyệt tại API

Mã dưới đây thể hiện các điều kiện quan trọng và một transaction chống hai request ghi trạng thái mâu thuẫn. Nó là **mã giả thiết kế**, không phải giải pháp production đầy đủ.

```python
def approve_change(request_context, change_id, expected_revision):
    actor = authenticate(request_context)
    if actor is None:
        raise Unauthorized()

    with database.transaction() as tx:
        change = tx.load_change_for_update(change_id)
        if change is None or change.state != "PENDING":
            raise Conflict("Change is not awaiting approval")
        if change.revision != expected_revision:
            raise Conflict("Requested revision is no longer current")
        if clock.now() >= change.expires_at:
            raise Conflict("Approval window has expired")

        # So sánh danh tính con người đã xác minh, không so form input.
        if actor.person_id == change.maker_person_id:
            raise Forbidden("Maker cannot approve own change")

        # Bao gồm phạm vi tài nguyên, mức quyền và xung đột lợi ích.
        if not policy.can_approve(actor, change):
            raise Forbidden("Approver lacks authority")

        if tx.has_valid_approval(change.id, actor.person_id, change.revision):
            raise Conflict("This person already approved this revision")

        # Quyết định gắn với đúng snapshot đã được xem xét.
        tx.insert_approval(
            change_id=change.id,
            revision=change.revision,
            content_digest=change.content_digest,
            approver_person_id=actor.person_id,
            outcome="APPROVED",
        )
        tx.append_audit("approval_recorded", actor.person_id, change.id)

        if policy.quorum_met(tx.approvals(change.id), change):
            tx.set_state(change.id, "APPROVED")
            # Outbox ghi cùng transaction, tránh mất sự kiện gửi đi.
            tx.enqueue_outbox(
                "approved_change",
                change.id,
                change.revision,
                change.content_digest,
            )
```

Phần `policy.can_approve` cần áp dụng quy tắc **deny by default** nếu dữ liệu quyền thiếu, service tra cứu lỗi hoặc không xác định được thẩm quyền. `policy.quorum_met` phải kiểm tra **người duyệt duy nhất**, role cần thiết, tính hiệu lực của quyết định và chính sách áp dụng. Trong hệ thống có thể thay đổi quyền approver giữa lúc duyệt và lúc thực thi, cần quy định rõ điều kiện kiểm tra lại.

Sau khi được duyệt, executor phải xác nhận `change_id`, `revision`, `content_digest` và trạng thái tương ứng trước khi thực hiện. Việc gọi hệ thống IAM bên ngoài không thể luôn gói trong cùng transaction cơ sở dữ liệu, vì vậy cần **outbox, idempotency key, kiểm tra lại trạng thái và xử lý retry**. Không được đánh dấu “đã thực thi” chỉ dựa trên việc đưa sự kiện vào queue.

### 7.5. Ngăn thay đổi nội dung sau phê duyệt

Một phê duyệt nên ràng buộc tới bản nội dung **bất biến** hoặc một bản chuẩn hóa có dấu kiểm toàn vẹn (digest) và version. Nếu maker đổi `target_principal`, `role`, `project_id`, thời hạn hoặc bất kỳ trường quan trọng nào, hệ thống phải tạo `revision` mới và đưa lại về `PENDING`.

Kiểm tra bằng phép thử:

1. Gửi yêu cầu cấp `read-only`, để Minh phê duyệt phiên bản 1.
2. Sửa `role` thành `production-admin` trên cùng mã yêu cầu.
3. Xác minh phê duyệt phiên bản 1 **không áp dụng** cho phiên bản 2.
4. Gửi thông điệp queue cũ cho phiên bản 1; executor phải từ chối nếu phiên bản đó không còn đủ điều kiện thực thi.

Chỉ tính hash của phần ghi chú nhưng bỏ qua `role` hay `target_principal` là lỗi thiết kế. Việc chuẩn hóa nội dung phải bao phủ **toàn bộ trường ảnh hưởng đến tác động bảo mật**.

## 8. Tính toàn vẹn, tính đồng thời và những đường lách phổ biến

### 8.1. Hai request phê duyệt đến cùng lúc

Hai API call có thể chạy đồng thời, hoặc một approver bấm nhiều lần vì mạng chậm. Nếu hệ thống đếm số dòng approval mà không ràng buộc người duyệt, cùng một người có thể tạo nhiều bản ghi và làm hệ thống tưởng đã đủ quorum.

Nên có **unique constraint** phù hợp, ví dụ tổ hợp `(request_id, revision, approver_person_id)`; cập nhật trạng thái qua transaction hoặc cơ chế compare-and-set; và kiểm thử chạy song song. Với chính sách nhiều reviewer, phải kiểm tra tính độc lập ngay cả khi hai request tới gần như đồng thời.

### 8.2. Thay quyền trong lúc yêu cầu chờ duyệt

Người duyệt có thể mất quyền, chuyển dự án, bị vô hiệu hóa tài khoản hoặc thay đổi quan hệ ủy quyền giữa khi nhận thông báo và khi bấm duyệt. Quyền cần được kiểm tra **tại thời điểm quyết định**. Với thay đổi rủi ro cao, tổ chức có thể yêu cầu quyền tiếp tục còn hiệu lực khi thực thi hoặc đặt thời hạn phê duyệt ngắn.

Một request bị từ chối hoặc hết hạn không được “sống lại” nhờ một approval cũ. Việc gia hạn hoặc mở lại cần quy trình và điều kiện bảo mật rõ ràng.

### 8.3. Thực thi trước khi phê duyệt hoặc sau khi yêu cầu đã hủy

Một nút “Execute” ẩn trên UI không đủ. Endpoint thao tác cuối, worker, hệ thống IAM và script vận hành phải kiểm tra trạng thái/phạm vi. Khi maker hủy request trong lúc executor đang chuẩn bị thao tác, thiết kế cần định nghĩa rõ **điểm chốt thực thi** và cách giải quyết tranh chấp trạng thái, tránh cùng một thay đổi vừa bị hủy vừa được áp dụng ngoài dự kiến.

### 8.4. Dùng tài khoản chung hoặc tài khoản thứ hai

Hai username không tự chứng minh có hai người. Cần dùng danh tính cá nhân đủ tin cậy, liên kết tới mã con người/nhân sự khi yêu cầu, cấm tài khoản chia sẻ cho phê duyệt và có cơ chế phát hiện việc một người kiểm soát nhiều danh tính nếu đó là ràng buộc của hệ thống.

SoD **không loại bỏ được mọi khả năng thông đồng** giữa hai người. Nó tăng tính độc lập trong kiểm tra và khả năng quy trách nhiệm, nên vẫn cần audit, giám sát bất thường và rà soát định kỳ.

### 8.5. Quyền thực thi của service quá rộng

Executor có quyền thay đổi IAM trên toàn tổ chức có thể bị lạm dụng ngoài quy trình. Hạn chế vai trò theo scope và loại thao tác, xác minh chính xác target theo bản phê duyệt, hạn chế quyền sửa/xóa dấu vết và dùng danh tính riêng cho luồng thực thi có rủi ro.

## 9. Ngoại lệ khẩn cấp và cách duy trì khả năng vận hành

Một sự cố production có thể cần xử lý trước khi reviewer thường trực phản hồi. Nếu nghiệp vụ cần cơ chế **emergency access / break-glass**, phải xem đây là **một luồng bảo mật riêng được thiết kế trước**, có điều kiện rõ ràng, thay vì một cờ `skip_approval=true` có thể bật tùy ý.

Các đặc điểm nên có theo mức rủi ro:

- Danh tính khẩn cấp chuyên biệt và được kiểm soát, thời hạn/điều kiện truy cập chặt chẽ.
- Lý do sự cố hoặc ticket bắt buộc và quyền giới hạn trong phạm vi khắc phục.
- Thông báo ngay tới người chịu trách nhiệm; audit không thể dễ dàng bị xóa bởi người sử dụng.
- Thu hồi quyền sau thời hạn hoặc khi sự cố kết thúc; rà soát độc lập **sau hành động** với thời hạn cụ thể.
- Diễn tập và kiểm thử để bảo đảm emergency access không trở thành kênh mặc định vượt qua SoD.

Việc cho phép hậu kiểm thay vì tiền kiểm là **quyết định chấp nhận rủi ro** cần được phê duyệt bởi người có thẩm quyền. Với một số nghiệp vụ như chuyển tài sản tài chính hoặc hoạt động pháp lý đặc biệt, chính sách có thể không cho phép ngoại lệ này.

Khi không có checker, giải pháp thông thường là quy trình **ủy quyền có giới hạn** hoặc hàng đợi chờ; không tự động phê duyệt vì hệ thống hết thời gian chờ.

## 10. Bằng chứng và kiểm thử quy trình maker–checker

Kiểm thử cần chứng minh **người tạo không tự phê duyệt, reviewer đủ thẩm quyền, payload không bị đổi sau duyệt và executor không có đường vượt quy trình**.

| Test ID | Kịch bản | Kết quả mong đợi | Invariant |
|---|---|---|---|
| T01 | Lan tạo request rồi tự gọi API `approve` | Bị từ chối, không sinh approval | SOD-01 |
| T02 | Minh đúng quyền duyệt request của Lan tại dự án P | Approval được ghi cho đúng revision, chưa hoặc đã đạt quorum theo policy | SOD-02, SOD-04 |
| T03 | Người có role approver chỉ ở Q cố duyệt yêu cầu P | Bị từ chối, không chuyển trạng thái | SOD-02 |
| T04 | Một người dùng hai tài khoản thuộc cùng người để đủ quorum | Không được đếm là hai người nếu chính sách yêu cầu hai người độc lập | SOD-03 |
| T05 | Gửi cùng quyết định duyệt nhiều lần, kể cả đồng thời | Không tăng số người phê duyệt và không nhân đôi thực thi | SOD-03, SOD-10 |
| T06 | Maker sửa mục tiêu/role/số tiền sau khi có approval | Phê duyệt cũ không còn hiệu lực; phải xem xét revision mới | SOD-04 |
| T07 | Gọi API thực thi trực tiếp khi request đang `PENDING` | Từ chối, không tác động lên tài nguyên đích | SOD-05 |
| T08 | Gửi lại sự kiện queue của request đã `CANCELLED` hoặc `EXPIRED` | Không thực thi | SOD-06 |
| T09 | Policy service timeout khi approver gửi quyết định | Không được mặc định chấp thuận | SOD-07 |
| T10 | Executor thử sửa một project khác hoặc role khác bản duyệt | Bị từ chối bởi kiểm tra scope/IAM | SOD-08 |
| T11 | Maker hoặc approver thử sửa/xóa audit nhạy cảm | Không được làm nếu không có quyền quản trị audit riêng | SOD-09 |
| T12 | Hai reviewer khác nhau phê duyệt đồng thời | Chỉ đủ quorum khi đúng role/người/phạm vi; trạng thái nhất quán | SOD-03, SOD-10 |
| T13 | Reviewer bị thu hồi quyền trước lúc bấm duyệt | Quyết định bị từ chối theo policy hiệu lực | SOD-02 |
| T14 | Cùng sự kiện `approved_change` được phát lại sau khi thực thi | Không tạo thêm quyền hoặc kéo dài thời hạn ngoài chủ đích | SOD-05, SOD-10 |
| T15 | Người dùng gọi thao tác qua endpoint phụ hoặc script nội bộ | Vẫn phải qua kiểm tra phê duyệt hoặc chính sách tương đương | SOD-05 |

### 10.1. Kiểm thử không chỉ nhìn HTTP status

API có thể trả `403` nhưng đã kịp ghi approval, tạo outbox event hoặc áp dụng quyền trước khi trả phản hồi. Vì vậy, khi test từ chối cần đối chiếu **workflow state, approvals, outbox/queue, tài nguyên đích và audit**; không chỉ kiểm tra response.

### 10.2. Bài kiểm thử hành vi theo kịch bản

```gherkin
Feature: Người tạo không thể tự duyệt yêu cầu nhạy cảm

Scenario: Maker tự phê duyệt bị từ chối
  Given Lan đã tạo yêu cầu chg-731 và gửi vào trạng thái PENDING
  When Lan gọi API approve cho chg-731 bằng phiên của mình
  Then hệ thống từ chối và không ghi quyết định chấp thuận
  And không tạo sự kiện yêu cầu executor áp dụng quyền

Scenario: Checker có quyền theo đúng phạm vi
  Given Lan tạo yêu cầu thay đổi quyền cho dự án P
  And Minh có quyền approve cho dự án P
  When Minh phê duyệt đúng revision hiện tại
  Then hệ thống ghi quyết định gắn với Minh và revision đó
  And chỉ mở đường thực thi nếu đủ các điều kiện phê duyệt

Scenario: Sửa nội dung đã được chấp thuận
  Given Minh đã chấp thuận revision 1 của yêu cầu chg-731
  When Maker sửa vai trò đích trong yêu cầu
  Then yêu cầu chuyển sang revision mới cần phê duyệt lại
  And executor không thể dùng quyết định của revision 1 cho revision mới
```

### 10.3. Bằng chứng cần lưu

Một gói bằng chứng thiết kế nên gồm:

- **Threat model**: đường tự duyệt, giả mạo reviewer, thay sau duyệt, replay, xung đột quyền, bypass executor.
- **Ma trận quyền**: ai được tạo/duyệt/thực thi, phạm vi nào, quy tắc độc lập và những trường hợp ngoại lệ.
- **Sơ đồ trạng thái** và ràng buộc transaction/version.
- **Testcase**: gồm thao tác hợp lệ, thao tác bị từ chối, lỗi policy, đồng thời, sửa revision và truy cập qua đường phụ.
- **Kết quả quan sát được**: build/version, môi trường, trạng thái DB, log đã lọc bí mật, audit và trạng thái quyền cuối.
- **Rủi ro tồn dư**: thông đồng, tài khoản bị chiếm, chậm thu hồi quyền, reviewer thiếu độc lập hoặc phụ thuộc chung.

Một bản ghi `APPROVED` chỉ là **dữ liệu trạng thái**; chưa chứng minh rằng chính sách SoD được cưỡng chế ở tất cả đường thực thi. Kết luận cần dựa trên bằng chứng về hành vi đầu-cuối.

## 11. Đánh giá thiết kế trước khi triển khai

Khi review kiến trúc, có thể dùng ma trận ngắn:

| Mối đe dọa | Quyết định bảo vệ | Control | Bằng chứng chấp nhận |
|---|---|---|---|
| Maker tự duyệt | Danh tính người duyệt phải khác maker | Kiểm tra `person_id` tại API/policy | T01 và rà soát nguồn danh tính |
| Reviewer ngoài scope duyệt được | Phân quyền gắn tenant/project/action | RBAC/ABAC + kiểm tra nguồn quyền | T02–T03, T13 |
| Một người chiếm đủ quorum | Đếm người duyệt độc lập, ràng buộc identity | Ràng buộc approval duy nhất và policy quorum | T04–T05, T12 |
| Payload bị đổi sau duyệt | Phê duyệt đúng snapshot và revision | Khóa bản đã duyệt, revision/digest, invalidation | T06, test thay từng trường nhạy cảm |
| Thực thi trái trạng thái hoặc replay | Executor chỉ nhận bản đã phê duyệt hợp lệ | Transaction, outbox, idempotency, kiểm tra trạng thái | T07–T08, T14–T15 |
| Executor có đặc quyền quá rộng | Giới hạn quyền theo tài nguyên/loại hành động | Workload IAM, kiểm tra scope tại đích | T10, đánh giá quyền hiệu lực |
| Policy/audit không sẵn sàng | Định nghĩa rõ trạng thái thất bại an toàn | Default deny, kiểm soát audit theo mức yêu cầu | T09, kiểm thử mất kết nối và log |

Đặc biệt chú ý **ranh giới tin cậy**: giao diện có thể hiển thị người duyệt và kết quả, nhưng **backend** phải tự quyết định dựa trên session, policy và state đáng tin. Một hệ thống “hai người xem xét” trên giấy không đảm bảo SoD nếu cùng một tài khoản có thể ghi trực tiếp trạng thái APPROVED vào DB hoặc tự gửi lệnh cho executor.

### Cân bằng tính an toàn và khả năng vận hành

Đo lường thời gian chờ phê duyệt, số yêu cầu bị trả lại, tỷ lệ ngoại lệ khẩn cấp, số quyền quá hạn và tỷ lệ thực thi sai phiên bản. Tần suất quá cao của `break-glass` hoặc phê duyệt hàng loạt không xem xét có thể là dấu hiệu workflow không phù hợp thực tế; cần cải thiện quy trình nhưng vẫn giữ các bất biến bảo mật.

## 12. Những sai lầm hay gặp

| Sai lầm | Vì sao nguy hiểm | Cách xử lý |
|---|---|---|
| Maker tự bấm duyệt nhờ có cả hai role | Role hợp lệ không đồng nghĩa độc lập trên request đó | Kiểm tra ràng buộc maker ≠ checker theo danh tính người |
| Hai tài khoản dùng chung một mật khẩu hoặc cùng chủ sở hữu | Hai tài khoản không thực sự là hai người | Dùng danh tính cá nhân, cấm shared account, kiểm soát mapping |
| Chỉ ẩn nút Approve ở UI | API vẫn có thể bị gọi trực tiếp | Xác thực, kiểm tra SoD và scope tại backend |
| Approval lưu mà không lưu revision | Nội dung có thể thay sau duyệt | Snapshot bất biến hoặc version/digest, reset phê duyệt khi sửa |
| Đếm số bản ghi thay vì reviewer độc lập | Một người gửi lại tạo đủ quorum | Unique constraint, đếm distinct reviewer, transaction |
| Phê duyệt rồi executor nhận mọi lệnh | Queue bị giả mạo hoặc phát lại có thể cấp quyền ngoài ý muốn | Đối chiếu trạng thái/version/nội dung ở executor, idempotency |
| Policy engine lỗi thì tạm cho phép | Mất lớp bảo vệ trong lúc xảy ra sự cố | Default deny, xử lý timeout an toàn và cảnh báo |
| Quên quyền của người duyệt trên tài nguyên cụ thể | Reviewer của dự án này duyệt nhầm dự án khác | RBAC theo scope, ABAC và ràng buộc tenant/resource |
| Bỏ qua ủy quyền hoặc quyền hết hạn | Dùng quyền duyệt cũ trái chính sách | Kiểm tra quyền hiệu lực và thời hạn tại lúc phê duyệt |
| Có log nhưng không thể quy trách nhiệm | Người dùng có thể sửa/xóa log hoặc dùng tài khoản chung | Audit chống sửa/xóa phù hợp, giới hạn quyền và giám sát |

## 13. Bài tập: quy trình phê duyệt chuyển tiền

Một hệ thống doanh nghiệp cho phép nhân viên tạo lệnh chuyển tiền. Ngân là maker, Bình là approver. Với khoản chuyển từ 100 triệu đồng trở lên, chính sách yêu cầu **hai người duyệt độc lập**, một người thuộc bộ phận tài chính và một người phụ trách kiểm soát rủi ro. Hiện tại API kiểm tra `role=approver` nhưng không kiểm tra danh tính người tạo; lệnh chuyển được đặt vào queue ngay khi có **một** dòng approval. Maker có thể sửa tài khoản thụ hưởng trước khi worker chạy.

**Câu hỏi:**

1. Xác định ít nhất bốn lỗi SoD và các tài sản có nguy cơ.
2. Viết policy chấp thuận riêng cho giao dịch dưới và trên ngưỡng.
3. Đề xuất ràng buộc DB/API để tránh duyệt trùng, sửa sau duyệt và thực thi trước khi đủ điều kiện.
4. Thiết kế bốn testcase âm tính và một testcase đồng thời.

### Gợi ý lời giải

**Lỗi:** maker tự duyệt nếu cùng có role approver; người duyệt không đúng bộ phận/không có scope vẫn duyệt; một dòng approval đã khởi động lệnh dù cần hai người; sửa số tài khoản thụ hưởng sau approval; thiếu ràng buộc chống replay hoặc duyệt trùng.

**Policy minh họa:**

```text
Tất cả giao dịch:
  - request đang PENDING, chưa hết hạn;
  - approver khác maker và có quyền trên tài khoản nguồn;
  - quyết định gắn với số tiền, tiền tệ, người thụ hưởng và revision.
Nếu số tiền >= 100.000.000 VND:
  - bắt buộc có ít nhất hai người duyệt khác nhau;
  - một approval hợp lệ của tài chính và một của kiểm soát rủi ro;
  - một người có cả hai vai trò không được đếm thành hai người.
Nếu số tiền < 100.000.000 VND:
  - áp dụng số lượng/mức duyệt theo chính sách đã phê duyệt.
Chỉ thực thi khi đạt đúng quorum trên snapshot hiện hành.
```

**Test:** Ngân tự duyệt bị từ chối; hai approval cùng người không được tính hai; chỉ một người tài chính duyệt khoản lớn chưa tạo lệnh; đổi số tài khoản thụ hưởng yêu cầu duyệt lại; người ngoài quyền tài khoản nguồn không thể duyệt; hai API call song song không tạo hai lệnh; phát lại sự kiện queue không chuyển tiền lần nữa. Trong nghiệp vụ tài chính thực, quy tắc ngưỡng, số người phê duyệt, giới hạn số tiền, kiểm soát giao dịch và đối soát phải theo quy định của hệ thống và tổ chức.

## 14. Checklist triển khai và kiểm thử

- [ ] Xác định nghiệp vụ rủi ro cao nào phải tách người tạo và người phê duyệt.
- [ ] Định nghĩa rõ maker, checker, executor và nguồn danh tính đáng tin.
- [ ] Lập ma trận role/action/resource và quy tắc độc lập, thẩm quyền, ủy quyền.
- [ ] Hệ thống từ chối tự duyệt ở backend; không tin ID/role/`approved` do client gửi.
- [ ] Request có trạng thái, version và snapshot nội dung gắn với quyết định.
- [ ] Sửa nội dung nhạy cảm làm mất hiệu lực phê duyệt cũ và yêu cầu duyệt lại.
- [ ] Quorum đếm người khác nhau và vai trò/phạm vi riêng theo chính sách.
- [ ] Executor kiểm tra đúng trạng thái, revision, payload và quyền hiệu lực trước khi thực thi.
- [ ] Transaction, outbox và idempotency xử lý đồng thời, lỗi mạng và replay.
- [ ] Không có endpoint, script hoặc job nào bypass kiểm tra phê duyệt.
- [ ] Policy và workflow lỗi phải xử lý an toàn, không tự cho phép.
- [ ] Audit ghi được người, thời điểm, request/revision, quyết định và kết quả thực thi mà không lộ bí mật.
- [ ] Cơ chế khẩn cấp hoặc thay người duyệt (nếu có) được giới hạn và review độc lập.
- [ ] Có test hợp lệ, test tự duyệt, vượt scope, sửa sau duyệt, timeout, đồng thời và replay.
- [ ] Quyết định thiết kế, bằng chứng kiểm thử và rủi ro tồn dư được ghi trước khi triển khai.

**Điểm cần nhớ:** Tách người tạo và người phê duyệt là cách **chia quyền quyết định đối với một thao tác nhạy cảm** giữa các chủ thể độc lập theo chính sách. Một workflow đạt yêu cầu phải kiểm tra danh tính và phạm vi, giữ nguyên nội dung đã được chấp thuận, không thực thi khi chưa đủ điều kiện và duy trì dấu vết có thể kiểm chứng. Kết hợp với **least privilege**, **secure by default**, **defense in depth** và **fail securely**, cơ chế maker–checker biến nguyên tắc phân tách nhiệm vụ thành quyết định kiến trúc thực thi được và kiểm thử được trước khi đưa vào production.
