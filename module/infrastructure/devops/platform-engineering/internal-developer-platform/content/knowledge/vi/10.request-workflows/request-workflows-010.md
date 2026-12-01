# Giữ phê duyệt và thông tin nhạy cảm nhất quán giữa portal, CLI và API

Internal Developer Platform (IDP) cho phép lập trình viên tạo dịch vụ, cấp tài nguyên và triển khai qua các hành trình tự phục vụ. Một hành động có thể được khởi chạy từ developer portal, dòng lệnh (CLI), API hoặc pipeline tự động. Dù người dùng chọn kênh nào, các yêu cầu về quyền, phê duyệt, bảo vệ thông tin nhạy cảm và kết quả xử lý phải nhất quán. Nếu portal yêu cầu phê duyệt nhưng CLI có thể bỏ qua, hoặc portal che secret trong khi API trả secret trong phản hồi, nền tảng sẽ tạo ra đường đi không an toàn và làm người dùng mất niềm tin.

Muốn giữ sự nhất quán, tổ chức cần định nghĩa một hợp đồng yêu cầu dùng chung và thực thi nó ở phía máy chủ. Các kênh chỉ đảm nhiệm cách nhập và trình bày thông tin. Hệ thống xử lý chuẩn hóa yêu cầu, xác thực danh tính, kiểm tra quyền và policy, quản lý trạng thái approval, bảo vệ secret, tạo workflow và trả kết quả theo cùng quy tắc. Nhờ đó, một yêu cầu được phê duyệt trong portal vẫn phải đáp ứng cùng điều kiện nếu được theo dõi bằng CLI hoặc truy vấn qua API.

## 1. Nhận diện những khác biệt có thể tạo ra lỗ hổng

Khi mỗi kênh được phát triển độc lập, quy tắc dễ bị phân tán. Portal có thể bắt buộc chọn owner và xác nhận chi phí, trong khi API chỉ kiểm tra vài trường bắt buộc. CLI có thể dùng một token đặc quyền rộng hơn token của người dùng trên portal. Một tích hợp pipeline có thể gửi mật khẩu trực tiếp trong payload vì không có giao diện nhập secret an toàn.

Các sai lệch thường gặp gồm:

- **Approval không đồng nhất:** một kênh yêu cầu phê duyệt, kênh khác cho phép thực thi trực tiếp hoặc dùng lại approval đã hết hạn.
- **Nội dung được duyệt không khớp nội dung thực thi:** người dùng thay đổi environment, resource profile hoặc artifact sau khi approval được cấp.
- **Secret bị lộ qua kênh:** giá trị bí mật xuất hiện trong URL, log, lịch sử shell, thông báo lỗi, output CI hoặc phản hồi API.
- **Quyền khác nhau theo kênh:** portal kiểm tra nhóm sở hữu nhưng API hoặc CLI dùng service account có quyền rộng và không ràng buộc với người yêu cầu.
- **Trạng thái khác nhau:** portal hiển thị `approved`, API coi request là `ready`, còn CLI tiếp tục thực thi một yêu cầu đã bị thu hồi.
- **Retry tạo hành động trùng:** người dùng gửi lại sau timeout và tạo thêm tài nguyên hoặc workflow trong khi yêu cầu đầu tiên vẫn đang chạy.

Đây không chỉ là vấn đề trải nghiệm. Sự khác biệt giữa các kênh có thể làm sai lệch quyền, bỏ qua kiểm soát production, tạo chi phí ngoài dự kiến hoặc làm lộ dữ liệu xác thực.

## 2. Xây dựng một hợp đồng yêu cầu dùng chung

Portal, CLI và API nên biểu diễn cùng một hành động bằng một schema chuẩn. Hợp đồng cần xác định tên hành động, tài nguyên, môi trường, chủ sở hữu, cấu hình, tham chiếu secret, điều kiện approval và các metadata cần thiết. Mỗi trường phải có kiểu dữ liệu, nguồn có thẩm quyền, quy tắc validation và mức độ nhạy cảm.

Ví dụ, yêu cầu triển khai dịch vụ có thể có cấu trúc như sau:

```json
{
  "action": "deployment.create",
  "serviceId": "svc-orders-api",
  "environment": "production",
  "artifact": {
    "uri": "registry.example/orders-api",
    "digest": "sha256:0123456789abcdef"
  },
  "resourceProfile": "standard",
  "secretRefs": [
    {
      "name": "orders-api-db",
      "secretRef": "vault://commerce/orders-api/database",
      "version": "current"
    }
  ],
  "changeReason": "Phát hành bản sửa lỗi tính toán đơn hàng"
}
```

Đây là ví dụ minh họa schema. `secretRef` là tham chiếu đến secret trong hệ thống quản lý bí mật, không phải giá trị mật khẩu hoặc token. Hệ thống cần xác định rõ `artifact.digest` là định danh bất biến của artifact sẽ triển khai; nếu chỉ dùng tag có thể thay đổi như `latest`, nội dung được phê duyệt có thể khác nội dung thực thi.

Hợp đồng cần quy định các trường do máy chủ xác định. Ví dụ, `requesterId`, nhóm hiệu lực, thời điểm gửi, policy version và trạng thái approval không được tin từ dữ liệu do trình duyệt hoặc CLI tự khai báo. Máy chủ lấy chúng từ danh tính đã xác thực và hệ thống có thẩm quyền.

## 3. Dùng chung bộ xử lý phía máy chủ cho mọi kênh

Mỗi kênh có thể có trải nghiệm riêng, nhưng tất cả phải gọi cùng một dịch vụ xử lý yêu cầu hoặc cùng một lớp nghiệp vụ có quy tắc giống nhau. Portal không nên tự quyết định rằng người dùng được phép triển khai; CLI cũng không nên chứa một bản sao policy khác.

```mermaid
flowchart TD
    P[Developer portal] --> G[API gateway / adapters]
    C[CLI] --> G
    A[API client / pipeline] --> G
    G --> N[Chuẩn hóa request]
    N --> I[Xác thực và dựng ngữ cảnh danh tính]
    I --> Z[Authorization và policy]
    Z --> V[Approval service]
    V --> S[Kiểm tra secret reference và điều kiện thực thi]
    S --> W[Request store và workflow engine]
    W --> R[Trạng thái, audit và kết quả chuẩn]
    R --> P
    R --> C
    R --> A
```

Các adapter chỉ nên chuyển đổi cách nhập của kênh sang hợp đồng chuẩn và định dạng phản hồi phù hợp. Logic kiểm tra quyền, policy, approval và secret phải nằm ở dịch vụ phía máy chủ hoặc thư viện dùng chung được quản lý tập trung. Mọi endpoint có khả năng tạo thay đổi cần đi qua cùng điểm thực thi chính sách (Policy Enforcement Point).

Nếu một số tích hợp cần quyền workload thay cho quyền người dùng, hệ thống phải xác định rõ danh tính workload, người hoặc hệ thống khởi tạo và phạm vi ủy quyền. Service account không được tự động kế thừa quyền rộng hơn chỉ vì nó chạy trong pipeline.

## 4. Chuẩn hóa dữ liệu trước khi đánh giá và phê duyệt

Hai payload có thể mang cùng ý nghĩa nhưng khác thứ tự thuộc tính, cách viết mặc định hoặc định dạng. Nếu approval được gắn với chuỗi JSON thô, một thay đổi định dạng vô hại có thể làm sai phép so sánh; ngược lại, nếu chuẩn hóa không đầy đủ, một thay đổi có ý nghĩa có thể bị bỏ sót.

Trước khi tạo approval, hệ thống nên:

1. Kiểm tra schema và từ chối trường không được hỗ trợ khi cần.
2. Chuẩn hóa định danh, enum, đơn vị, giá trị mặc định và định dạng môi trường.
3. Lấy các thuộc tính có thẩm quyền từ identity provider, service catalog, registry artifact và hệ thống quota.
4. Xác định rõ các trường có ảnh hưởng đến rủi ro hoặc kết quả thực thi.
5. Tạo biểu diễn chuẩn (canonical representation) ổn định cho nội dung cần phê duyệt.

Không nên đưa các trường chỉ phục vụ hiển thị như màu sắc, vị trí nút hoặc thời điểm trình duyệt mở trang vào nội dung approval. Ngược lại, environment, artifact digest, resource profile, quyền truy cập, phạm vi dữ liệu và tham chiếu secret có ảnh hưởng đến thực thi cần được ràng buộc.

## 5. Gắn approval với đúng nội dung sẽ thực thi

Approval cần xác nhận một yêu cầu cụ thể, không phải một lời cho phép chung chung. Người phê duyệt phải biết họ đang duyệt dịch vụ nào, môi trường nào, artifact nào, cấu hình tài nguyên nào, secret reference nào và lý do thay đổi là gì.

Một bản ghi approval nên gắn với:

- `requestId`: định danh duy nhất của yêu cầu.
- `requesterId`: danh tính người hoặc workload yêu cầu.
- `approverId`: danh tính người phê duyệt.
- `action` và `resource`: hành động và tài nguyên được duyệt.
- `environment`: môi trường áp dụng.
- `payloadDigest`: dấu kiểm tra của nội dung chuẩn hóa cần phê duyệt.
- `policyVersion`: phiên bản policy được đánh giá.
- `approvedAt` và `expiresAt`: thời điểm cấp và hết hạn.
- `approvalScope`: phạm vi hoặc điều kiện giới hạn của quyết định.

`payloadDigest` có thể được tạo từ biểu diễn chuẩn của các trường có ảnh hưởng đến thực thi. Nếu nội dung yêu cầu thay đổi sau khi phê duyệt, hệ thống phải tính lại digest và yêu cầu approval mới khi digest không còn khớp. Không được giữ trạng thái `approved` chỉ vì request ID vẫn như cũ.

Với secret, approval thường nên ràng buộc vào định danh secret, phạm vi sử dụng và phiên bản hoặc chính sách phiên bản được phép, không đưa giá trị secret vào payload phê duyệt hay digest hiển thị. Nếu hệ thống dùng alias `current`, cần quyết định rõ việc secret được xoay vòng giữa lúc duyệt và thực thi có làm thay đổi phạm vi đã duyệt hay không. Với hành động nhạy cảm, có thể khóa vào một phiên bản cụ thể hoặc kiểm tra lại quyền và trạng thái secret ngay trước khi sử dụng.

## 6. Quản lý vòng đời approval

Approval nên có trạng thái và chuyển đổi được định nghĩa rõ. Một luồng phổ biến gồm:

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| `pending_approval` | Yêu cầu đã được ghi nhận nhưng chưa được phép thực thi | Chờ người có thẩm quyền xem xét |
| `approved` | Approval hợp lệ với nội dung, policy và phạm vi hiện tại | Có thể tiếp tục sau khi kiểm tra điều kiện cuối |
| `rejected` | Người phê duyệt từ chối | Thông báo lý do phù hợp; yêu cầu thay đổi phải tạo phiên bản mới |
| `expired` | Approval đã hết thời hạn | Yêu cầu phê duyệt lại nếu vẫn cần thực hiện |
| `revoked` | Approval bị thu hồi | Dừng hoặc chặn bước thực thi tiếp theo |
| `superseded` | Có phiên bản yêu cầu mới thay thế | Theo dõi approval của phiên bản mới |

Không nên cho phép chuyển trạng thái tùy ý. Ví dụ, approval đã bị `revoked` không được tự trở lại `approved`; cần một quyết định mới có người phê duyệt và dấu vết riêng. Việc từ chối hoặc thu hồi cũng cần được ghi nhận cùng người thực hiện, thời điểm và lý do.

Phân tách nhiệm vụ (separation of duties) có thể yêu cầu người phê duyệt khác người yêu cầu đối với production hoặc hành động đặc quyền. Approval phải hết hạn theo thời gian hoặc khi điều kiện quan trọng thay đổi. Nếu policy version mới làm thay đổi điều kiện rủi ro, nền tảng cần xác định approval cũ có còn hiệu lực hay phải đánh giá lại.

## 7. Bảo vệ thông tin nhạy cảm bằng secret reference

Các kênh tự phục vụ thường xử lý thông tin nhạy cảm như mật khẩu database, API key, token, chứng thư, khóa ký hoặc dữ liệu cá nhân. Giá trị bí mật không nên đi qua biểu mẫu thông thường, tham số dòng lệnh, query string hoặc trường metadata của service catalog.

Thiết kế nên ưu tiên:

- Lưu secret trong secret manager được tổ chức phê duyệt.
- Yêu cầu người dùng chọn hoặc tạo tham chiếu secret theo quyền được cấp.
- Gửi `secretRef` và thông tin phiên bản cần thiết trong request thay vì giá trị bí mật.
- Cấp quyền đọc secret cho workload identity ở đúng bước thực thi và trong phạm vi tối thiểu.
- Tránh trả giá trị secret về portal, CLI hoặc API sau khi đã lưu.
- Cho phép xoay vòng và thu hồi secret mà không cần đưa giá trị mới vào lịch sử request.

Ví dụ CLI an toàn hơn là nhận tên tham chiếu hoặc đọc secret qua một cơ chế tương tác được bảo vệ. Không nên khuyến khích lệnh như `deploy --password my-secret`, vì tham số có thể xuất hiện trong shell history, danh sách tiến trình, log CI hoặc telemetry. Nếu công cụ cần nhận secret trực tiếp trong trường hợp đặc biệt, phải dùng input ẩn hoặc file descriptor/secret store được bảo vệ và không ghi lại giá trị.

## 8. Xử lý dữ liệu nhạy cảm khác nhau theo kênh

Mặc dù hợp đồng phía máy chủ giống nhau, mỗi kênh có những nguy cơ riêng. Cần thiết kế cách nhập, lưu và hiển thị phù hợp.

| Kênh | Rủi ro thường gặp | Cách bảo vệ |
|---|---|---|
| Portal | Secret còn trong form, lưu trong local state lâu, hiển thị trong lỗi hoặc ảnh chụp màn hình | Dùng secret manager, trường nhập phù hợp, xóa giá trị khỏi state sau khi gửi, không lưu secret trong browser storage |
| CLI | Secret nằm trong command argument, shell history, output hoặc file cấu hình không bảo vệ | Ưu tiên secret reference, input ẩn, credential helper hoặc file được bảo vệ; không echo giá trị |
| API | Secret xuất hiện trong JSON request/response, URL, proxy log hoặc trace | Dùng TLS, body thay vì URL, redaction ở gateway và ứng dụng, không trả secret trong response |
| Pipeline | Secret in ra log, artifact, biến môi trường bị dump hoặc được chia sẻ giữa job | Dùng secret injection của CI, scope theo job, masking và quyền workload tối thiểu |

Các biện pháp ở kênh chỉ giảm nguy cơ vô tình lộ dữ liệu. Máy chủ vẫn phải áp dụng quyền, policy và kiểm soát truy cập secret. Việc ẩn trường trong portal hoặc che output của CLI không thay thế authorization.

## 9. Bảo vệ secret trong truyền tải, lưu trữ và xử lý

Thông tin nhạy cảm cần được bảo vệ trong toàn bộ vòng đời:

- **Khi truyền tải:** dùng TLS và xác minh chứng thư; không gửi secret qua URL hoặc redirect parameter.
- **Khi lưu trữ:** dùng secret manager hoặc kho được mã hóa, có kiểm soát quyền và audit; tránh lưu secret dạng rõ trong request database.
- **Khi xử lý:** giới hạn vùng nhớ và thời gian tồn tại; không đưa secret vào exception, debug dump hoặc telemetry.
- **Khi ghi log:** redaction theo schema và tên trường nhạy cảm; không chỉ dựa vào regex ở cuối pipeline.
- **Khi chia sẻ:** chỉ truyền secret reference hoặc token ngắn hạn đến workload được ủy quyền.
- **Khi hết nhu cầu:** thu hồi, xoay vòng hoặc xóa theo chính sách lưu giữ.

Redaction cần áp dụng ở nhiều lớp: client, API gateway, application logger, workflow engine, CI runner và hệ thống quan sát. Một secret có thể bị biến đổi hoặc mã hóa trong một trường lồng nhau, vì vậy cần xác định schema nhạy cảm và kiểm thử log thực tế. Không nên ghi toàn bộ request body rồi hy vọng bộ lọc sẽ loại đúng mọi secret.

## 10. Giữ phản hồi và thông báo nhất quán nhưng không tiết lộ quá mức

Portal, CLI và API cần dùng cùng mã trạng thái và reason code. Cách diễn đạt có thể khác theo giao diện, nhưng ý nghĩa không được mâu thuẫn. Ví dụ, nếu request đang chờ approval, portal hiển thị “Đang chờ phê duyệt”, CLI trả `pending_approval` và API trả cùng trạng thái trong resource request.

Một cấu trúc phản hồi chuẩn có thể gồm:

```json
{
  "requestId": "req-01J9QWERTY",
  "status": "pending_approval",
  "approval": {
    "required": true,
    "state": "pending",
    "expiresAt": "2026-12-02T12:00:00Z"
  },
  "statusUrl": "/api/platform/v1/requests/req-01J9QWERTY"
}
```

Phản hồi không chứa secret, token hoặc chi tiết policy nội bộ. API có thể cung cấp reason code ổn định như `APPROVAL_REQUIRED`, `APPROVAL_EXPIRED`, `PAYLOAD_CHANGED`, `SECRET_REFERENCE_FORBIDDEN` hoặc `POLICY_DENIED`. Portal dùng reason code để hiển thị hướng dẫn; CLI có thể in thông điệp ngắn và mã yêu cầu; client API có thể xử lý bằng logic máy.

Thông báo cho người dùng cần đủ rõ để họ biết bước tiếp theo nhưng không tiết lộ cấu trúc quyền, điều kiện bảo mật nhạy cảm hoặc dữ liệu của người khác. Chi tiết điều tra có thể được ghi trong audit log có phân quyền.

## 11. Bảo đảm trạng thái nhất quán khi request được gửi lại

Portal, CLI và API đều có thể gặp timeout sau khi máy chủ đã nhận yêu cầu. Người dùng có thể gửi lại và vô tình tạo hai workflow. Cần hỗ trợ idempotency key hoặc request key có phạm vi phù hợp để một lần gửi lại được nhận diện là cùng một yêu cầu.

Idempotency cần gắn với danh tính, hành động và nội dung chuẩn hóa. Nếu cùng key được dùng với payload khác, máy chủ phải trả lỗi xung đột thay vì âm thầm dùng request cũ hoặc tạo request mới. API trả lại cùng request ID và trạng thái hiện tại khi nhận lại một yêu cầu trùng hợp lệ.

Các cập nhật trạng thái cần được ghi nhận tại một nguồn có thẩm quyền. Portal và CLI nên đọc trạng thái từ request service hoặc API trạng thái, không tự suy diễn từ việc lệnh đã gửi thành công. Nếu approval bị thu hồi hoặc request bị hủy, mọi kênh phải phản ánh cùng trạng thái ở lần đọc tiếp theo.

## 12. Kiểm tra lại approval và quyền ngay trước khi thực thi

Approval có thể hợp lệ khi được cấp nhưng không còn hợp lệ khi workflow chạy. Người yêu cầu có thể mất quyền, approver có thể thu hồi approval, artifact có thể thay đổi hoặc policy có thể được cập nhật. Đây là dạng rủi ro time-of-check to time-of-use.

Trước bước thực thi nhạy cảm, workflow nên kiểm tra:

1. Approval còn hiệu lực và chưa bị thu hồi.
2. `payloadDigest` vẫn khớp với nội dung yêu cầu đang thực thi.
3. Artifact digest, environment và resource profile đúng với nội dung được duyệt.
4. Secret reference còn tồn tại, được phép dùng và thuộc đúng phạm vi.
5. Các điều kiện quyền và policy cần kiểm tra lại vẫn hợp lệ.
6. Request chưa bị hủy, thay thế hoặc xử lý thành công trước đó.

Nếu bất kỳ điều kiện trọng yếu nào thay đổi, workflow cần dừng trước hành động rủi ro và chuyển request sang trạng thái cần đánh giá lại. Không được tiếp tục chỉ vì đã có một approval record trong database.

## 13. Ghi audit mà không lưu bí mật

Audit log cần cho phép tái dựng vòng đời yêu cầu và approval: ai yêu cầu, ai phê duyệt, hành động nào, tài nguyên nào, policy version nào, payload digest nào và kết quả thực thi ra sao. Log không cần lưu giá trị secret để đạt mục tiêu này.

Các trường hữu ích gồm:

- `requestId`, `correlationId` và idempotency key đã được bảo vệ hoặc dạng tham chiếu phù hợp.
- Subject ID, workload identity và kênh khởi tạo (`portal`, `cli`, `api` hoặc `pipeline`).
- Action, resource ID, environment và artifact digest.
- Approval ID, requester, approver, trạng thái, thời điểm và reason code.
- Payload digest, policy ID và policy version.
- Secret reference ID hoặc phiên bản tham chiếu nếu cần truy vết; tuyệt đối không ghi secret value.
- Các chuyển trạng thái, kết quả workflow và thao tác thu hồi.

Audit log cần có kiểm soát truy cập, tính toàn vẹn và thời gian lưu giữ phù hợp. Không ghi bearer token, cookie, private key, mật khẩu hoặc toàn bộ request body nếu body có thể chứa dữ liệu nhạy cảm. Cần kiểm tra cả log từ gateway, workflow engine, runner và client để tránh một lớp khác vô tình lưu dữ liệu đã được redaction ở lớp ứng dụng.

## 14. Kiểm thử tính nhất quán giữa portal, CLI và API

Không đủ nếu chỉ kiểm thử từng kênh riêng lẻ. Cần kiểm thử cùng một kịch bản qua tất cả kênh và so sánh quyết định, trạng thái, reason code và dữ liệu trả về.

| Kịch bản | Portal | CLI | API | Kết quả mong đợi |
|---|---|---|---|---|
| Người dùng không có quyền | Không cho gửi hoặc hiển thị lý do | Trả lỗi quyền | Trả `403` và reason code tương ứng | Không tạo workflow |
| Production cần approval | Tạo yêu cầu chờ duyệt | Trả request ID và `pending_approval` | Trả cùng trạng thái | Chưa thực thi trước approval |
| Payload đổi sau approval | Yêu cầu duyệt lại | Lệnh tiếp tục bị từ chối | Trả `PAYLOAD_CHANGED` | Không dùng approval cũ |
| Approval hết hạn | Hiển thị cần duyệt lại | Trả `APPROVAL_EXPIRED` | Trả cùng reason code | Không thực thi |
| Secret reference không có quyền | Không cho chọn hoặc báo lỗi | Trả lỗi tham chiếu | Trả lỗi tương ứng | Không lộ secret value |
| Gửi lại cùng idempotency key | Hiển thị cùng request | Trả cùng request ID | Trả cùng request resource | Không tạo workflow trùng |
| Policy engine không sẵn sàng | Thông báo tạm thời không thể tiếp tục | Trả lỗi phụ thuộc | Trả `503` hoặc trạng thái quy định | Hành động nhạy cảm không fail open |

Ngoài kiểm thử chức năng, cần kiểm tra log và telemetry để chắc chắn secret không xuất hiện trong shell history, output CI, API gateway, trace hoặc thông báo lỗi. Nên dùng secret giả có mẫu nhận diện trong môi trường thử nghiệm để tìm kiếm dấu vết ngoài ý muốn.

## 15. Ví dụ một yêu cầu triển khai production xuyên suốt các kênh

Một service owner muốn triển khai `orders-api` lên production. Người dùng có thể bắt đầu từ portal, chạy lệnh CLI hoặc gửi API request. Các kênh chuyển thông tin về cùng một hợp đồng gồm service ID, environment, artifact digest, resource profile, secret references và change reason.

Hệ thống phía máy chủ xác thực danh tính, kiểm tra quyền triển khai, đánh giá policy và tạo request. Vì production cần approval, request chuyển sang `pending_approval`; chưa có deployment job nào được thực thi. Người phê duyệt xem đúng artifact digest, môi trường và cấu hình đã chuẩn hóa. Khi phê duyệt, hệ thống lưu approval cùng payload digest và policy version.

Trước khi rollout, workflow kiểm tra approval còn hiệu lực, payload không đổi, artifact digest đúng và workload identity có quyền đọc các secret reference cần thiết. Secret manager cấp dữ liệu cho workload ở bước sử dụng; giá trị không quay lại portal, CLI hoặc response API. Workflow ghi audit các chuyển trạng thái và kết quả, rồi trả cùng request ID để mọi kênh có thể theo dõi.

Nếu người dùng thay artifact digest hoặc resource profile sau approval, request phải quay lại bước phê duyệt. Nếu approval bị thu hồi hoặc secret reference không còn quyền truy cập, workflow dừng trước khi triển khai. Nhờ dùng cùng hợp đồng và cùng bộ xử lý, không có kênh nào được bỏ qua các điều kiện này.

## 16. Mẫu rà soát trước khi phát hành một hành trình đa kênh

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Hợp đồng yêu cầu | Portal, CLI và API dùng cùng schema và định nghĩa trường chưa? |
| Nguồn thuộc tính | Danh tính, nhóm, owner và resource context lấy từ nguồn có thẩm quyền nào? |
| Quyền và policy | Mọi kênh có đi qua cùng điểm thực thi phía máy chủ không? |
| Approval | Approval gắn với request, payload digest, policy version, phạm vi và thời hạn nào? |
| Thay đổi payload | Thay đổi trường nào làm approval mất hiệu lực và yêu cầu duyệt lại? |
| Secret | Kênh có dùng secret reference; secret value có bị lưu hoặc hiển thị ngoài ý muốn không? |
| Quyền workload | Workload identity chỉ có quyền tối thiểu và được ràng buộc với request nào? |
| Phản hồi | Status, reason code và request ID có nhất quán giữa các kênh không? |
| Idempotency | Retry có tránh tạo workflow hoặc tài nguyên trùng không? |
| Thực thi | Approval, quyền và secret reference có được kiểm tra lại trước bước nhạy cảm không? |
| Audit | Có thể truy vết requester, approver, policy, digest và kết quả mà không lưu secret không? |
| Kiểm thử | Có bộ test chạy cùng kịch bản qua portal, CLI và API không? |

Giữ phê duyệt và thông tin nhạy cảm nhất quán giữa portal, CLI và API giúp IDP cung cấp nhiều cách sử dụng mà vẫn duy trì một chuẩn kiểm soát. Khi các kênh cùng dựa trên hợp đồng yêu cầu, approval gắn với nội dung bất biến, secret được tham chiếu từ hệ thống chuyên trách và trạng thái được quản lý tập trung, lập trình viên có thể chọn công cụ phù hợp mà không làm thay đổi mức bảo vệ của nền tảng.
