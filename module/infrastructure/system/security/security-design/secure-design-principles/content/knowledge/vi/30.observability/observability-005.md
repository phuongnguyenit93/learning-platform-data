# Theo dõi hành vi bất thường

Một hệ thống có thể vượt qua các bài kiểm tra chức năng nhưng vẫn bị khai thác qua tài khoản hợp lệ, cấu hình sai, lạm dụng API hoặc thao tác ngoài quy trình. Vì vậy, trong thiết kế an toàn, cần xác định từ sớm **hành vi nào phải quan sát**, **điều gì được xem là bất thường**, **ai sẽ nhận tín hiệu** và **đội vận hành có thể kiểm chứng, phản ứng ra sao**.

Bài học thuộc chủ đề **Observability** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Trọng tâm là đưa theo dõi hành vi bất thường vào thiết kế kiến trúc: nhận diện ranh giới tin cậy, giới hạn quyền thu thập và xử lý dữ liệu, giảm bề mặt tấn công, bảo vệ bằng nhiều lớp và xử lý lỗi theo hướng an toàn. Phát hiện bất thường là một lớp giám sát bổ sung; các kiểm soát xác thực, phân quyền và giới hạn truy cập vẫn phải được thực thi trực tiếp tại nơi có thẩm quyền.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt hành vi bất thường, sự kiện bảo mật và sự cố đã được xác nhận; tránh đồng nhất một cảnh báo với một cuộc tấn công.
2. Chọn tín hiệu từ log, metric, trace và audit event để quan sát các hành vi có rủi ro cao tại ranh giới tin cậy.
3. Thiết kế quy tắc phát hiện dựa trên ngữ cảnh, đường cơ sở và tương quan nhiều tín hiệu; hiểu giới hạn của ngưỡng cố định và mô hình thống kê.
4. Xây dựng luồng cảnh báo, điều tra và phản ứng có người chịu trách nhiệm, có thể kiểm toán và không làm lộ dữ liệu nhạy cảm.
5. Đánh giá sự đánh đổi giữa độ bao phủ, chi phí vận hành, quyền riêng tư, tính sẵn sàng và nguy cơ báo động giả.

## 2. Hiểu đúng về bất thường

**Hành vi bình thường** là kiểu hoạt động được hệ thống mong đợi trong một ngữ cảnh cụ thể: nhóm người dùng, vai trò, chức năng, khung giờ, phiên bản triển khai và giai đoạn kinh doanh. **Hành vi bất thường** lệch khỏi kỳ vọng đó. **Hành vi đáng ngờ** là bất thường có thêm dấu hiệu liên quan đến lạm dụng hoặc vi phạm chính sách. **Sự cố bảo mật** đòi hỏi bằng chứng và quá trình xác minh, không được suy ra chỉ từ một con số vượt ngưỡng.

Ví dụ, lượng yêu cầu đăng nhập tăng gấp năm lần có thể do chiến dịch tiếp thị, lỗi ứng dụng tự gửi lại request hoặc một đợt dò mật khẩu. Ngược lại, kẻ tấn công dùng phiên đăng nhập đã bị đánh cắp có thể chỉ tạo rất ít request và không vượt ngưỡng lưu lượng. Vì vậy, thiết kế giám sát phải trả lời cả hai câu hỏi: *Hành vi có khác thường không?* và *Nếu đúng, sự khác biệt đó có liên quan đến rủi ro nào?*

| Khái niệm | Câu hỏi chính | Ví dụ | Hành động phù hợp |
| --- | --- | --- | --- |
| Sự kiện (event) | Điều gì đã xảy ra? | Người dùng gọi API xuất dữ liệu | Ghi lại sự kiện có cấu trúc |
| Tín hiệu bất thường (anomaly) | Điều gì lệch khỏi kỳ vọng? | Số lần xuất dữ liệu tăng mạnh so với nhóm cùng vai trò | Bổ sung ngữ cảnh, đánh giá |
| Dấu hiệu đáng ngờ (suspicious activity) | Có liên hệ với đường tấn công nào? | Xuất dữ liệu sau khi tạo token quyền cao từ thiết bị lạ | Tạo cảnh báo và điều tra |
| Sự cố đã xác nhận (confirmed incident) | Có chứng cứ cho thấy an toàn bị ảnh hưởng? | Token bị chiếm dụng và dữ liệu bị tải trái phép | Kích hoạt quy trình ứng phó |

Không có một đường cơ sở duy nhất cho tất cả người dùng hoặc tất cả dịch vụ. Việc dùng cùng một ngưỡng cho quản trị viên, tài khoản dịch vụ, người dùng mới và người dùng doanh nghiệp thường dẫn đến bỏ sót hoặc tạo quá nhiều cảnh báo.

## 3. Bắt đầu từ tài sản, ranh giới tin cậy và kịch bản lạm dụng

Trước khi chọn công cụ giám sát, hãy lập bản đồ những nơi hành vi có thể gây thiệt hại. Mỗi điểm có rủi ro cần gắn với **quyết định bảo mật** của hệ thống và **bằng chứng** cần có để đánh giá quyết định đó.

| Ranh giới hoặc tài sản | Kiểm soát chính | Hành vi cần quan sát | Bằng chứng cần lưu |
| --- | --- | --- | --- |
| Internet → API gateway | Xác thực, rate limit, kiểm tra đầu vào | Dò endpoint, đột biến `401`/`403`, gọi API bị cấm | Route chuẩn hóa, kết quả, danh tính đã xác minh, nhãn mạng |
| Identity provider → ứng dụng | MFA, quản lý phiên, chính sách token | Thất bại liên tiếp rồi đăng nhập thành công, tạo nhiều token | Loại sự kiện, phương thức xác thực, phiên, thiết bị và mức tin cậy |
| Ứng dụng → API quản trị | RBAC/ABAC, đặc quyền tối thiểu | Tăng quyền ngoài quy trình, dùng quyền nhạy cảm bất thường | Chủ thể, quyền trước/sau, nguồn phê duyệt, kết quả |
| Ứng dụng → dữ liệu nhạy cảm | Kiểm soát truy cập theo đối tượng, giới hạn xuất | Quét nhiều bản ghi, tải hàng loạt, đọc dữ liệu ngoài phạm vi | Nhóm dữ liệu, lượng bản ghi, phạm vi được phép, quyết định phân quyền |
| Dịch vụ → dịch vụ | mTLS, service identity, policy mạng | Gọi đến đích chưa từng có, dùng sai danh tính dịch vụ | Danh tính workload, nguồn/đích, quyết định policy, trace ID |
| CI/CD → môi trường sản xuất | Phân tách nhiệm vụ, phê duyệt thay đổi | Vô hiệu hóa kiểm soát, thay đổi policy hoặc audit | Người/robot thực hiện, thay đổi trước/sau, commit và ticket |

Kỹ thuật hữu ích là viết một **abuse case** trước khi viết quy tắc: “Nếu kẻ tấn công chiếm phiên của nhân viên hỗ trợ, họ có thể truy xuất tài khoản khách hàng ra sao? Hệ thống sẽ tạo dấu vết gì? Dấu vết đó có bị thiếu khi request bị từ chối hoặc lỗi không?”. Abuse case giúp phân biệt tín hiệu bảo mật với số liệu vận hành chung.

Đặc biệt cần quan sát cả **hành động bị từ chối**. Chỉ ghi log khi thao tác thành công sẽ làm mất bằng chứng dò quyền, dò ID hoặc cố vượt ranh giới tin cậy. Đồng thời, không ghi bí mật chỉ để phục vụ điều tra.

## 4. Thiết kế khả năng quan sát ngay trong luồng xử lý

### 4.1. Bốn nguồn tín hiệu bổ trợ

- **Security/audit event** ghi nhận quyết định quan trọng: xác thực, phân quyền, thay đổi quyền, xuất dữ liệu, tạo khóa, cập nhật cấu hình. Đây thường là nguồn bằng chứng chính.
- **Log ứng dụng có cấu trúc** bổ sung ngữ cảnh về request, lỗi, nguồn gọi và bước xử lý. Log tự do không nhất quán khó dùng cho tương quan.
- **Metric** cho biết tỷ lệ, tốc độ và mức lệch: số lần thất bại đăng nhập, tỷ lệ từ chối phân quyền, lượng dữ liệu xuất, số request theo endpoint. Metric giúp nhận thấy xu hướng nhưng thường không đủ để xác định tác nhân.
- **Distributed trace** liên kết các bước qua nhiều dịch vụ để truy vết điểm khởi phát và tác động. Trace có thể bị sampling, nên các sự kiện audit quan trọng cần được ghi độc lập với quyết định lấy mẫu trace.

Luồng tham khảo:

```mermaid
flowchart LR
    C[Client hoặc workload] --> G[Gateway]
    G --> A[Dịch vụ ứng dụng]
    A --> I[Hệ thống định danh]
    A --> D[(Kho dữ liệu)]
    G --> E[Security events]
    A --> E
    I --> E
    D --> E
    E --> P[Collector và kiểm tra schema]
    P --> Q[Kho sự kiện có kiểm soát truy cập]
    Q --> R[Quy tắc phát hiện và tương quan]
    R --> N[Cảnh báo có ngữ cảnh]
    N --> S[Điều tra và ứng phó]
    S --> T[Điều chỉnh quy tắc và kiểm soát]
    T --> R
```

Điểm thu thập và lưu trữ telemetry là **ranh giới tin cậy mới**: dữ liệu từ ứng dụng có thể bị giả mạo hoặc chứa nội dung do người dùng kiểm soát. Collector cần xác thực nguồn gửi, kiểm tra schema, giới hạn kích thước, chống trùng và áp dụng chính sách truy cập. Mọi trường lấy từ request phải được xem là dữ liệu, không phải lệnh cho hệ thống xử lý log, truy vấn hoặc bảng điều khiển.

### 4.2. Hợp đồng sự kiện (event contract)

Một sự kiện nên trả lời được: *ai* thực hiện, *làm gì*, *với đối tượng nào*, *khi nào*, *ở đâu trong kiến trúc*, *hệ thống quyết định thế nào* và *dấu vết liên quan là gì*.

Ví dụ JSON minh họa cho một sự kiện truy cập bị từ chối:

```json
{
  "schema_version": "1.0",
  "event_id": "evt_7f2b9",
  "occurred_at": "2026-12-03T03:20:41Z",
  "observed_at": "2026-12-03T03:20:42Z",
  "environment": "production",
  "service": "customer-api",
  "event_type": "authorization.decision",
  "actor": {
    "principal_id": "usr_pseudonymous_8a4",
    "principal_type": "human",
    "role": "support_agent"
  },
  "action": "customer.export",
  "resource": { "type": "customer_dataset", "classification": "restricted" },
  "decision": "deny",
  "reason_code": "POLICY_SCOPE_MISMATCH",
  "request_id": "req_42e91",
  "trace_id": "3fa85f64b5ac4a5c9e2a1d8c1321afc4",
  "source_zone": "external",
  "client_context": { "device_trust": "unknown" }
}
```

Đây là dữ liệu mẫu, không phải định dạng bắt buộc của một nền tảng cụ thể. Hệ thống thực tế cần xác định hợp đồng schema, danh sách giá trị hợp lệ, phiên bản và chính sách loại bỏ hoặc che dữ liệu nhạy cảm. Nên sử dụng mã lý do ổn định (`reason_code`) thay cho thông điệp lỗi tùy ý để truy vấn đáng tin cậy.

Các trường `event_id`, `request_id` và `trace_id` phục vụ ba mục đích khác nhau: nhận diện một sự kiện, nhận diện một request và liên kết chuỗi xử lý. Với thao tác bất đồng bộ, cần bổ sung correlation ID xuyên qua hàng đợi hoặc workflow. Timestamps nên dùng UTC; lưu riêng thời điểm sự kiện phát sinh và thời điểm bộ thu nhận được để xác định độ trễ, sự kiện đến muộn và sai lệch đồng hồ.

### 4.3. Danh tính phải được xác thực trước khi gắn vào sự kiện

Chỉ gắn `actor.principal_id` từ danh tính đã được thành phần có thẩm quyền xác minh. Không coi header do client tự gửi là căn cứ để kết luận ai đã thực hiện hành động. Với tài khoản dịch vụ, ghi rõ workload identity; với tác vụ thay mặt người dùng, cần phân biệt *service thực thi*, *người yêu cầu* và *quyền ủy nhiệm*.

Ví dụ: một worker xử lý yêu cầu xuất dữ liệu có thể chạy bằng tài khoản dịch vụ. Nếu sự kiện chỉ ghi `actor=export-worker`, người điều tra không biết ai khởi tạo tác vụ. Sự kiện phải liên kết đến request đã được xác thực ban đầu và quyết định phân quyền tương ứng, nhưng không được tin tưởng mù quáng vào thông tin ủy nhiệm không có chữ ký hoặc không có nguồn gốc kiểm chứng.

## 5. Xây dựng đường cơ sở có ngữ cảnh

Một cách phát hiện cơ bản là so sánh mức quan sát hiện tại với mức kỳ vọng của nhóm tương đồng. Đường cơ sở có thể là quy tắc nghiệp vụ, ngưỡng vận hành, thống kê lịch sử hoặc kết hợp các loại đó.

### 5.1. Phân đoạn trước khi so sánh

Hãy xem xét các chiều sau khi đủ dữ liệu và phù hợp rủi ro:

- Loại chủ thể: người dùng, admin, tài khoản hệ thống, workload tự động.
- Vai trò và phạm vi quyền: nhân viên hỗ trợ, tài chính, vận hành; quyền xuất dữ liệu hay chỉ xem.
- Chức năng: đăng nhập, quản trị, tra cứu, xuất dữ liệu, thay đổi cấu hình.
- Môi trường và ngữ cảnh: production/staging, khung giờ kinh doanh, ngày làm việc, lịch bảo trì, đợt phát hành.
- Nguồn truy cập: thiết bị có quản lý hay chưa rõ, vùng mạng nội bộ hay bên ngoài; không mặc định địa chỉ IP tương đương một người.

Nếu chia nhóm quá nhỏ, dữ liệu ít khiến đường cơ sở bất ổn. Nếu gộp nhóm quá lớn, thao tác nguy hiểm có thể bị che bởi lưu lượng bình thường. Với tài khoản mới hoặc tính năng mới chưa đủ lịch sử, áp dụng **quy tắc cố định theo chính sách** và đánh dấu mức tin cậy thấp của ước lượng thống kê.

### 5.2. Một số kỹ thuật phát hiện

| Kỹ thuật | Ý tưởng | Khi hữu ích | Giới hạn |
| --- | --- | --- | --- |
| Ngưỡng tuyệt đối | Cảnh báo nếu quá số lần hoặc giá trị cho phép | Chính sách rõ ràng, như số lần tạo khóa trong khoảng thời gian ngắn | Không thích ứng với biến động hợp lệ |
| Tỷ lệ trên tổng | So sánh thất bại/tổng request thay vì chỉ đếm thất bại | Lưu lượng giữa dịch vụ khác nhau | Mẫu nhỏ dễ tạo biến động lớn |
| Cửa sổ trượt | Đếm hoặc tổng hợp trong 5, 15, 60 phút gần nhất | Phát hiện burst và tốc độ tăng bất thường | Dễ phát cảnh báo trùng khi cửa sổ chồng lấp |
| Đường cơ sở theo mùa vụ | So với cùng giờ/ngày của những tuần trước | Hệ thống có chu kỳ ngày đêm hoặc chiến dịch theo lịch | Cần đủ lịch sử và xử lý ngày lễ, thay đổi sản phẩm |
| Thống kê bền vững | Dùng trung vị và độ lệch tuyệt đối trung vị (MAD) | Dữ liệu có đỉnh hiếm, khó áp dụng trung bình | Không phù hợp nếu số mẫu quá ít hoặc phân phối đổi mạnh |
| Tương quan chuỗi sự kiện | Ghép nhiều bước thể hiện một giả thuyết tấn công | Đăng nhập lạ → tăng quyền → xuất dữ liệu | Phụ thuộc correlation ID, chất lượng và độ trễ sự kiện |

Ví dụ đối với số lần gọi API xuất dữ liệu mỗi giờ: trong các ngày làm việc tương đương, một tài khoản thường gọi 0–2 lần; hôm nay gọi 30 lần. Đây là một bất thường rõ rệt, nhưng muốn nâng mức cảnh báo cần kiểm tra vai trò, quy trình được duyệt, số bản ghi thực xuất và thông tin phiên đăng nhập.

Một công thức đơn giản, *chỉ để minh họa*, cho độ lệch chuẩn hóa là:

```text
anomaly_score = (observed - expected) / max(scale, epsilon)

observed : giá trị trong cửa sổ hiện tại
expected : mức nền cho phân đoạn và khung thời gian tương ứng
scale    : độ biến thiên ước lượng từ dữ liệu lịch sử
epsilon  : giá trị dương nhỏ để tránh chia cho 0
```

Điểm cao không tự động chứng minh tấn công. Cần đặt ngưỡng dựa trên hậu quả và kiểm thử bằng dữ liệu lịch sử. Với dữ liệu thưa, không nên dựa duy nhất vào công thức trên; các quy tắc chính sách và tín hiệu tương quan đáng tin cậy thường có giá trị hơn.

### 5.3. Chống sai lệch đường cơ sở

Đường cơ sở có thể bị ảnh hưởng bởi đợt triển khai, thay đổi chính sách, sự kiện doanh nghiệp hoặc hành vi tấn công kéo dài. Không nên tự động coi mọi hoạt động kéo dài là bình thường. Ghi nhận thay đổi theo phiên bản, giữ dữ liệu tham chiếu đã được xem xét và kiểm tra định kỳ quy tắc đã mất hiệu lực (rule drift). Không huấn luyện hoặc điều chỉnh ngưỡng tự động từ dữ liệu chưa được đánh giá chất lượng, đặc biệt trong thời gian đang xảy ra sự cố.

## 6. Từ giả thuyết rủi ro đến quy tắc phát hiện

Mỗi quy tắc cần có **mục tiêu**, **đầu vào**, **điều kiện kích hoạt**, **ngoại lệ có kiểm soát**, **người sở hữu** và **cách kiểm chứng**. Đừng bắt đầu bằng câu “phát hiện mọi điều bất thường”: phạm vi mơ hồ rất khó đánh giá.

### 6.1. Kịch bản A: dò mật khẩu và chiếm quyền phiên

Giả thuyết: kẻ tấn công thử nhiều thông tin xác thực, sau đó đăng nhập thành công và sử dụng chức năng nhạy cảm từ ngữ cảnh chưa quen thuộc.

Tín hiệu:

1. Nhiều `authentication.failure` trong cùng cửa sổ 5 phút, nhóm theo tài khoản hoặc dấu hiệu nguồn phù hợp.
2. Có `authentication.success` nối tiếp và thuộc cùng chuỗi hành vi đáng ngờ.
3. Phiên mới có mức tin cậy thiết bị thấp, thay đổi phương thức xác thực hoặc thực hiện thao tác nhạy cảm.

Ví dụ cấu hình *giả mã*, không phải cú pháp thực thi sẵn của một SIEM:

```yaml
rule_id: AUTH-ABUSE-001
title: Dang nhap thanh cong sau chuoi that bai bat thuong
window: 5m
group_by: [principal_id]
signal_a:
  event_type: authentication.failure
  count_gte: 10
signal_b:
  event_type: authentication.success
  occurs_after: signal_a
context_boost:
  - device_trust == unknown
  - privileged_action_within == 10m
dedup_key: [rule_id, principal_id]
action: alert_for_investigation
```

Ngưỡng 10 lần chỉ là số minh họa, cần hiệu chỉnh theo dữ liệu và chính sách thực tế. Đừng nhóm duy nhất theo IP: NAT, proxy và thiết bị dùng chung có thể khiến nhiều người hợp lệ trông như một nguồn. Một nguồn phân tán có thể thử mật khẩu với tốc độ thấp trên nhiều tài khoản; cần thêm góc nhìn theo dải tài khoản, thiết bị, loại client và thời gian dài hơn. Các tín hiệu kết hợp phải liên kết đúng danh tính và thứ tự sự kiện, tránh ghép nhầm hai người dùng độc lập.

### 6.2. Kịch bản B: lạm dụng đặc quyền

Giả thuyết: một tài khoản bị chiếm quyền hoặc quy trình tự động lỗi đã cấp quyền vượt phạm vi cần thiết.

Các chuỗi cần quan sát gồm `role.grant`, `policy.update`, `service_account.key.create`, `audit.configuration.disable` và việc dùng quyền nhạy cảm ngay sau thay đổi. Khi phát hiện cấp quyền quản trị ngoài cửa sổ thay đổi được duyệt, ưu tiên kiểm tra nguồn phê duyệt, tài khoản thực hiện, quyền trước/sau và log bất biến. Một lệnh cấp quyền **hợp lệ về cú pháp** vẫn có thể vi phạm quy trình hoặc yêu cầu đặc quyền tối thiểu.

Ở đây, sự kiện thay đổi quyền có giá trị cao hơn chỉ số CPU hoặc độ trễ. Nên phát cảnh báo độ ưu tiên cao khi nhật ký audit bị vô hiệu hóa hoặc đường xuất telemetry bị thay đổi trái phép, vì mất giám sát có thể là một phần của chuỗi tấn công.

### 6.3. Kịch bản C: truy cập và xuất dữ liệu bất thường

Giả thuyết: tài khoản có quyền đọc một phần dữ liệu đã quét hoặc tải dữ liệu vượt nhu cầu công việc.

Tín hiệu có thể gồm số đối tượng duy nhất truy cập, khối lượng dữ liệu trả về, tỷ lệ đọc so với hoạt động sửa, phạm vi nhóm khách hàng, tốc độ phân trang, thao tác xuất dữ liệu và nơi nhận. Cần so sánh với **quyền được phép**, **vai trò** và **mục đích nghiệp vụ**, không chỉ dựa trên số request.

Ví dụ: nhân viên hỗ trợ bình thường xem vài hồ sơ trong mỗi ca; một phiên đột ngột đọc hàng nghìn hồ sơ và tạo tệp xuất sau khi thay đổi thiết bị. Truy vết giúp xác định các API và tài nguyên liên quan; audit event chỉ cần ghi nhóm dữ liệu và số lượng, không ghi nội dung hồ sơ vào hệ thống giám sát.

Đối với tín hiệu mạng, lượng byte truyền ra tăng có thể do sao lưu định kỳ hoặc đồng bộ hợp lệ. Chỉ nâng độ ưu tiên khi có thêm thông tin đích, loại dữ liệu, thay đổi quyền, thời điểm và chính sách cho phép.

### 6.4. Kịch bản D: hoạt động bất thường giữa các dịch vụ

Một workload thường chỉ gọi `inventory-api` nhưng đột nhiên bắt đầu gọi `admin-api` với danh tính dịch vụ mới. Đây có thể là sai cấu hình, thay đổi triển khai hợp lệ hoặc di chuyển ngang. Để phân biệt cần lưu service identity đã xác thực, ranh giới mạng, đích gọi, kết quả policy và liên kết đến phiên bản triển khai. Các lời gọi bị từ chối bởi service mesh hoặc API authorization layer cũng cần được đếm và liên kết theo nguồn.

## 7. Tương quan nhiều tín hiệu để tăng độ tin cậy

Một dấu hiệu đơn lẻ thường có độ chính xác thấp. Xây dựng phát hiện theo chuỗi giúp giải thích nguyên nhân cảnh báo và giảm báo động giả.

```mermaid
flowchart TD
    A[Đăng nhập từ ngữ cảnh chưa quen thuộc] --> B{Có hành vi rủi ro bổ sung?}
    B -- Không --> C[Lưu bằng chứng, theo dõi thêm]
    B -- Có --> D[Thay đổi quyền hoặc tạo token nhạy cảm]
    D --> E{Có truy xuất dữ liệu bất thường?}
    E -- Không --> F[Cảnh báo mức cần điều tra]
    E -- Có --> G[Cảnh báo ưu tiên cao]
    G --> H[Xác minh danh tính, quyền, yêu cầu nghiệp vụ]
    H --> I{Sự cố đã được xác nhận?}
    I -- Chưa --> J[Tiếp tục thu thập chứng cứ]
    I -- Có --> K[Kích hoạt ứng phó theo quy trình]
```

Tương quan cần có **giới hạn thời gian** và **khóa liên kết đáng tin cậy**. `request_id`, `principal_id`, `session_id` và `workload_id` có các ý nghĩa khác nhau; không được trộn chúng tùy tiện. Cũng cần quy định xử lý sự kiện đến muộn, trùng lặp và thiếu trường. Nếu chỉ có metric tổng hợp mà không có căn cứ xác định chủ thể, cảnh báo phải nói rõ độ bất định đó.

Để ưu tiên cảnh báo, có thể đánh giá theo các chiều: mức nhạy cảm của tài sản, quyền của chủ thể, số kiểm soát bị vượt qua, số nguồn độc lập xác nhận, độ mới của hành vi và quy mô tác động. Mô hình chấm điểm nên giải thích được *vì sao* cảnh báo ở mức cao, tránh “điểm rủi ro 93” không có bằng chứng kèm theo.

## 8. Thiết kế cảnh báo và luồng xử lý

### 8.1. Một cảnh báo hữu ích phải cho phép hành động

Trường tối thiểu:

- **Điều gì**: tên quy tắc, phiên bản, thời điểm và hành vi quan sát được.
- **Liên quan đến ai/cái gì**: principal/workload đã xác minh, tài sản, dịch vụ, môi trường, phạm vi tác động dự kiến.
- **Tại sao đáng ngờ**: ngưỡng so sánh, chuỗi sự kiện, chính sách liên quan và mức tin cậy của kết luận.
- **Đi đâu để kiểm tra**: tham chiếu sự kiện gốc, trace hoặc truy vấn lưu sẵn có giới hạn truy cập.
- **Ai xử lý**: nhóm trực, mức ưu tiên, runbook và cơ chế chuyển cấp khi quá hạn.

Nội dung alert gửi qua chat, email hoặc ticket không nên chứa token, password, dữ liệu khách hàng thô hoặc URL có secret. Link điều tra phải dẫn đến hệ thống được bảo vệ bằng xác thực và phân quyền. Không sử dụng log đầu vào như câu lệnh tự động có quyền cao.

### 8.2. Phân loại và ứng phó

| Mức ưu tiên minh họa | Tình huống | Hành động |
| --- | --- | --- |
| Thông tin | Một tín hiệu lệch nhẹ, chưa có tác động rõ | Lưu và kiểm tra theo đợt |
| Cần điều tra | Nhiều thất bại đăng nhập rồi thành công từ ngữ cảnh lạ | Kiểm tra danh tính, nguồn và phiên; tìm tín hiệu bổ sung |
| Cao | Cấp quyền nhạy cảm trái quy trình, kèm hành vi truy cập dữ liệu khác thường | Chuyển đến người trực bảo mật, cân nhắc biện pháp kiểm soát theo runbook |
| Khẩn cấp | Bằng chứng rõ về truy xuất trái phép đang diễn ra hoặc telemetry bảo mật bị vô hiệu hóa trái phép | Kích hoạt quy trình ứng phó sự cố và bảo toàn chứng cứ |

**Không tự động khóa tất cả tài khoản** chỉ vì một tín hiệu thống kê. Phản ứng tự động có thể trở thành công cụ gây từ chối dịch vụ nếu kẻ tấn công cố tình tạo cảnh báo cho tài khoản người khác. Những hành động ít rủi ro như tăng ghi nhận sự kiện, yêu cầu xác thực lại có điều kiện hoặc giới hạn tốc độ có thể phù hợp trong một số hệ thống; quyết định phải dựa trên chính sách được phê duyệt và đánh giá ảnh hưởng đến người dùng.

### 8.3. Ví dụ runbook cho cảnh báo đăng nhập đáng ngờ

1. Xác minh quy tắc kích hoạt và kiểm tra tính đầy đủ, thứ tự thời gian của sự kiện gốc.
2. Đối chiếu phiên đăng nhập, thông tin thiết bị, loại MFA và các request có cùng danh tính đã xác thực.
3. Kiểm tra hoạt động tiếp theo: thay đổi quyền, tạo token, gọi API nhạy cảm, truy xuất dữ liệu.
4. Liên hệ người chịu trách nhiệm theo quy trình, xác định hoạt động hợp lệ hoặc cần xử lý sự cố.
5. Nếu xác nhận lạm dụng, thực thi phương án đã phê duyệt: thu hồi phiên, đổi thông tin xác thực, cô lập workload hoặc chặn đường truy cập cụ thể; lưu bằng chứng trước khi xóa trạng thái cần điều tra.
6. Ghi lại kết luận, nguyên nhân báo động giả nếu có, và việc cập nhật kiểm soát hoặc quy tắc phát hiện.

## 9. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục ở giai đoạn thiết kế |
| --- | --- | --- |
| Chỉ giám sát lỗi hệ thống hoặc CPU | Không thấy thao tác hợp lệ bị lạm dụng | Bổ sung security/audit event theo quyết định truy cập |
| Không ghi quyết định từ chối | Bỏ sót dò quyền và thử API | Ghi kết quả `allow`/`deny` có chọn lọc, bảo vệ dữ liệu |
| Tin vào danh tính từ client header | Gán nhầm tác nhân, bị giả mạo log | Lấy danh tính từ cơ chế xác thực và propagation đã kiểm chứng |
| Dùng một ngưỡng cho toàn bộ tổ chức | Báo động giả hoặc bỏ sót hành vi tinh vi | Chia nhóm theo vai trò, workflow, khung thời gian; kiểm thử ngưỡng |
| Chỉ dựa vào IP hoặc vị trí địa lý | Nhầm người dùng VPN/NAT, bỏ sót thiết bị giả mạo | Tương quan thêm danh tính, phiên, mức tin cậy thiết bị, hành động |
| Log chứa token, dữ liệu cá nhân thô | Tạo điểm rò rỉ mới và mở rộng phạm vi truy cập nhạy cảm | Giảm dữ liệu, masking, giới hạn quyền và thời gian lưu |
| Mọi cảnh báo đều có độ ưu tiên cao | Người trực bỏ qua cảnh báo, chậm phát hiện sự cố thật | Xếp hạng theo rủi ro, gom cảnh báo trùng, phản hồi chất lượng |
| Pipeline giám sát là điểm lỗi duy nhất | Mất dấu vết khi collector quá tải hoặc bị vô hiệu | Dự phòng, hàng đợi hữu hạn, cảnh báo mất telemetry, giám sát sức khỏe pipeline |
| Tự điều chỉnh nền khi đang bị tấn công | Hành vi lạm dụng dần trở thành “bình thường” | Quản lý phiên bản, xem xét drift và loại dữ liệu bất thường |

## 10. Bảo vệ chính hệ thống quan sát

Giám sát bảo mật thường chứa metadata nhạy cảm về hành vi người dùng, cấu trúc nội bộ, quyền truy cập và tài nguyên quan trọng. Thiết kế an toàn phải áp dụng các nguyên tắc bảo mật cho chính đường truyền, kho lưu trữ và công cụ phân tích.

### 10.1. Đặc quyền tối thiểu và giảm dữ liệu

- Chỉ thu thập trường cần thiết cho mục tiêu phát hiện, không ghi access token, khóa riêng, mật khẩu, cookie phiên hoặc toàn bộ payload nhạy cảm.
- Dùng định danh ổn định đã được bảo vệ hoặc mã giả khi không cần hiện danh tính trực tiếp. Phải có quy trình phân quyền khi cần giải mã hoặc tra cứu liên kết.
- Phân quyền riêng cho người xem dashboard, người viết quy tắc, người thay đổi cấu hình thu thập và người quản trị lưu trữ; ghi audit những lần truy cập dữ liệu giám sát nhạy cảm.
- Áp dụng chính sách lưu giữ, xóa và chia sẻ theo yêu cầu pháp lý/tổ chức, cân bằng nhu cầu điều tra với quyền riêng tư và chi phí.

### 10.2. Tính toàn vẹn, nguồn gốc và khả năng phục hồi

Các quyết định nhạy cảm cần audit event có tính toàn vẹn cao, ví dụ kho có chính sách ghi bổ sung (append-only), kiểm soát quyền sửa/xóa và kiểm tra tính toàn vẹn khi phù hợp. Mã hóa khi truyền và khi lưu bảo vệ tính bí mật; tự nó **không chứng minh** sự kiện không bị thay đổi bởi một tác nhân có quyền ghi.

Pipeline cần giám sát chính nó: tỷ lệ sự kiện bị loại, lỗi xác thực nguồn, độ trễ thu thập, dung lượng hàng đợi, thời gian mất tín hiệu và sự thay đổi chính sách logging. Phải cảnh báo khi một nguồn quan trọng đột ngột **im lặng**, vì không có dữ liệu chưa chắc đồng nghĩa không có tấn công.

Nếu collector không khả dụng, lựa chọn xử lý phải theo mức độ trọng yếu. Nên thiết kế bộ đệm hữu hạn, retry có giới hạn và cơ chế gửi lại tránh nhân đôi sự kiện. Với quyết định nghiệp vụ nhạy cảm có yêu cầu audit bắt buộc, kiến trúc phải định rõ khi nào từ chối thao tác để tránh hoạt động không thể kiểm toán; không áp dụng chính sách dừng toàn bộ hệ thống một cách máy móc. Các quyết định phân quyền vẫn phải an toàn ngay cả khi pipeline phát hiện bị gián đoạn.

### 10.3. Khả năng chống thao túng tín hiệu

Kẻ tấn công có thể tạo nhiễu để che dấu hiệu thật, gửi dữ liệu có ký tự đặc biệt để phá bảng điều khiển, làm tăng chi phí lưu trữ, giả mạo nhãn metric hoặc cố làm sai đường cơ sở. Biện pháp bao gồm validation schema, giới hạn kích thước, hạn chế cardinality của nhãn metric, xác thực nguồn phát, escape dữ liệu khi hiển thị và quota phù hợp. Không cho trường do client kiểm soát trở thành nhãn metric có số giá trị vô hạn.

## 11. Đo hiệu quả, không chỉ đo số cảnh báo

Hệ thống giám sát tốt phải phát hiện được tình huống quan trọng trong khoảng thời gian hữu ích và giúp đội ứng phó kiểm chứng nhanh. Số alert tăng không mặc nhiên nghĩa là bảo mật tốt hơn.

| Chỉ số | Ý nghĩa | Lưu ý khi sử dụng |
| --- | --- | --- |
| Độ bao phủ kịch bản | Bao nhiêu abuse case trọng yếu có tín hiệu và quy tắc kiểm thử được | Cần danh sách kịch bản đã ưu tiên, không đếm rule đơn thuần |
| Tỷ lệ cảnh báo hữu ích (precision) | Trong các alert đã phân loại, phần nào thực sự cần hành động | Phụ thuộc chất lượng nhãn và cách phân loại |
| Tỷ lệ phát hiện (recall) | Trong các tình huống tấn công được biết/diễn tập, bao nhiêu được cảnh báo | Khó đo đủ với sự cố thực tế ít xảy ra; dùng diễn tập có kiểm soát |
| Thời gian phát hiện (MTTD) | Từ lúc hành vi xảy ra đến khi hệ thống nhận ra | Cần thống nhất mốc thời gian và sai lệch đồng hồ |
| Thời gian điều tra/ứng phó | Từ cảnh báo đến khi xác minh hoặc triển khai biện pháp | Phụ thuộc phân loại mức ưu tiên và đội trực |
| Độ trễ và tỷ lệ mất telemetry | Dữ liệu có đến đầy đủ và đủ nhanh để phát hiện không | Theo từng nguồn và loại sự kiện trọng yếu |
| Tỷ lệ cảnh báo trùng/lặp | Bao nhiêu alert cùng phản ánh một tình huống | Giúp giảm mệt mỏi cảnh báo |

Ví dụ giả định: trong tuần có 200 cảnh báo, sau điều tra chỉ 24 cảnh báo cần hành động. Precision trên các cảnh báo đã phân loại là `24 / 200 = 12%`. Đây là tín hiệu nên rà soát chất lượng quy tắc, ngưỡng, phân đoạn và cơ chế khử trùng lặp; không đủ để kết luận hệ thống bỏ sót bao nhiêu cuộc tấn công vì chưa có mẫu đánh giá recall.

Khi đánh giá một quy tắc mới, chuẩn bị các bộ dữ liệu hoặc mô phỏng đại diện: hoạt động bình thường giờ cao điểm, ngày bảo trì, sự kiện tấn công đã biết và chuỗi giả lập an toàn. Kiểm tra khả năng phát hiện, nguyên nhân cảnh báo, tác động chi phí và mức độ giải thích được. Sau triển khai, duy trì vòng phản hồi từ người điều tra để cập nhật rule có kiểm soát phiên bản.

## 12. Ví dụ thiết kế xuyên suốt: dịch vụ xuất dữ liệu khách hàng

Giả sử hệ thống cung cấp chức năng xuất báo cáo cho nhân viên được phân quyền. Yêu cầu bảo mật là nhân viên chỉ được xuất dữ liệu trong phạm vi trách nhiệm, thao tác phải có dấu vết điều tra, và hành vi hàng loạt đáng ngờ phải được phát hiện sớm.

**Bước 1 — Xác định ranh giới và kiểm soát.** Gateway xác thực token, dịch vụ kiểm tra quyền và phạm vi dữ liệu ở cấp đối tượng, job worker sử dụng danh tính riêng và kho lưu trữ chỉ cho phép xuất ra đích được duyệt. Việc thêm giám sát không thay thế bất kỳ kiểm soát nào trong số này.

**Bước 2 — Gắn sự kiện tại điểm quyết định.** Gateway ghi kết quả xác thực; authorization layer ghi `allow/deny` và reason code; dịch vụ ghi `export.requested`; worker ghi `export.started`, `export.completed` hoặc `export.failed`, nhóm dữ liệu, số bản ghi, dung lượng và người khởi tạo đã được xác minh. Các bước liên kết bằng correlation ID.

**Bước 3 — Đặt giả thuyết phát hiện.** Trong một khoảng thời gian ngắn, cùng một principal tạo nhiều job xuất hơn nền thông thường, truy xuất vượt nhóm khách hàng được giao, hoặc tạo job xuất ngay sau khi có thay đổi quyền/phiên. Quy tắc kết hợp các tín hiệu, có xét lịch xuất báo cáo định kỳ và phê duyệt đặc biệt.

**Bước 4 — Cảnh báo có bằng chứng.** Alert trình bày số job và số đối tượng so với đường cơ sở, vai trò, phạm vi quyền, request/trace tham chiếu và trạng thái từng lần xuất. Không đính kèm tệp dữ liệu khách hàng trong thông báo.

**Bước 5 — Kiểm thử và xử lý khi hỏng.** Diễn tập trường hợp xuất hợp lệ vào ngày chốt số, tài khoản bị chiếm dùng chức năng xuất, và collector bị ngắt. Xác minh quy tắc vẫn hoạt động khi sự kiện đến trễ; dịch vụ tiếp tục thực thi phân quyền và có chính sách rõ ràng cho thao tác cần audit khi hệ thống ghi nhận không sẵn sàng.

**Bước 6 — Đánh giá cải tiến.** Sau mỗi lần triage, ghi kết quả xác minh, đo thời gian phát hiện và cảnh báo giả, cập nhật rule hoặc kiểm soát chính khi phát hiện một lỗ hổng thiết kế. Lưu bằng chứng của thay đổi để người khác kiểm toán được.

## 13. Bài tập vận dụng

### Tình huống

Một công ty có API quản trị cho phép thay đổi hạn mức chuyển tiền. Trong một đêm, hệ thống ghi nhận tài khoản quản trị đăng nhập thành công từ thiết bị chưa được quản lý, thay đổi quyền của một tài khoản dịch vụ, rồi tài khoản dịch vụ đó gọi API tăng hạn mức nhiều lần. Đồng thời tỷ lệ request `403` đến một endpoint nội bộ tăng mạnh. Đội ứng dụng cho biết có một bản phát hành vào cùng đêm.

**Yêu cầu thực hành:**

1. Chỉ ra ít nhất ba ranh giới tin cậy và kiểm soát phải được thực thi tại từng ranh giới.
2. Liệt kê các event, metric, correlation ID và thông tin thay đổi triển khai cần có để điều tra.
3. Đề xuất một quy tắc tương quan có cửa sổ thời gian; nêu ít nhất hai nguyên nhân có thể gây báo động giả.
4. Chỉ ra mức ưu tiên sơ bộ của cảnh báo và ba bước đầu tiên trong runbook. Phân biệt hành vi nghi vấn với sự cố đã xác nhận.
5. Đề xuất cách kiểm thử trường hợp không nhận được log từ dịch vụ quản trị mà vẫn bảo vệ quyết định phân quyền.

### Gợi ý đối chiếu

Các ranh giới chính có thể là client → IdP/API, quản trị viên → API quyền cao, service identity → API hạn mức và dịch vụ → kho audit. Cần các sự kiện xác thực, MFA, cấp quyền, quyết định phân quyền và thay đổi hạn mức; đối chiếu trace/request ID cùng change ticket, phiên bản triển khai, thông tin thiết bị. Quy tắc tương quan “đăng nhập ngữ cảnh lạ → thay đổi quyền → thao tác hạn mức” đáng ưu tiên hơn mỗi đột biến `403` riêng lẻ. Bản phát hành có thể tạo request bị từ chối hoặc dùng service identity mới, nhưng không tự chứng minh thay đổi quyền và thao tác nhạy cảm là hợp lệ. Điều tra phải kiểm tra phê duyệt, phạm vi quyền và tác động thực tế trước khi kết luận.

## 14. Checklist đưa vào thiết kế kiến trúc

- [ ] Có danh sách tài sản, ranh giới tin cậy và abuse case ưu tiên cho hệ thống.
- [ ] Các quyết định xác thực, phân quyền, cấp quyền và thao tác dữ liệu nhạy cảm tạo audit event đủ ngữ cảnh.
- [ ] Danh tính, session và workload được liên kết từ nguồn đã xác minh, không tin vào trường do client tự khai.
- [ ] Sự kiện có schema, thời gian UTC, ID duy nhất, correlation ID, outcome và mã lý do ổn định.
- [ ] Quy tắc có mục tiêu, ngưỡng hoặc đường cơ sở phù hợp phân đoạn, cửa sổ thời gian và giới hạn rõ ràng.
- [ ] Cảnh báo cung cấp bằng chứng, người nhận, mức ưu tiên, runbook và cơ chế khử trùng lặp.
- [ ] Pipeline telemetry được xác thực, phân quyền, giảm dữ liệu, bảo vệ toàn vẹn và theo dõi sức khỏe.
- [ ] Đã xác định cách ứng xử với sự kiện đến muộn, trùng lặp, mất log và collector không khả dụng.
- [ ] Có kiểm thử bằng tình huống hợp lệ lẫn tình huống lạm dụng, đo cả báo động giả và độ trễ phát hiện.
- [ ] Các kiểm soát quyền, giới hạn truy cập và trạng thái lỗi an toàn hoạt động độc lập với cơ chế phát cảnh báo.

## 15. Ghi nhớ

Theo dõi hành vi bất thường có giá trị khi nó gắn chặt với **rủi ro cụ thể**, **ranh giới tin cậy**, **sự kiện đủ ngữ cảnh** và **quy trình điều tra có trách nhiệm**. Bắt đầu từ abuse case để chọn tín hiệu, dùng đường cơ sở phù hợp để phát hiện độ lệch, kết hợp nhiều tín hiệu để đánh giá mức đáng ngờ, rồi liên tục kiểm chứng qua diễn tập và phản hồi vận hành. Chính hệ thống quan sát cũng phải tuân thủ đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và các yêu cầu về tính riêng tư, toàn vẹn, khả dụng.
