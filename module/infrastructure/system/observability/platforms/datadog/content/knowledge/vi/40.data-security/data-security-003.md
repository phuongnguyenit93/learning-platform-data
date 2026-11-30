# Kiểm soát truy cập logs bằng cơ chế phù hợp với tổ chức

Logs giúp đội vận hành tìm lỗi, nối request với trace và dựng diễn biến sự cố. Cũng chính vì có nhiều ngữ cảnh, một bản ghi có thể chứa dữ liệu mà không phải mọi người trong tổ chức đều cần đọc.

Kiểm soát truy cập logs cần trả lời rõ: ai được đọc tập bản ghi nào, được thực hiện thao tác gì và được đi qua những đường truy cập nào. Một dashboard lọc theo team hoặc một tài khoản không có quyền sửa cấu hình chưa đủ để trả lời các câu hỏi đó.

Bài học trình bày cách lựa chọn giữa các cơ chế Datadog, xây phạm vi dữ liệu từ tags đáng tin cậy và kiểm tra quyền thực tế. Các team, roles, nhãn và bản ghi mẫu đều là dữ liệu học tập, không phải cấu hình có sẵn của Datadog.

## 1. Bắt đầu từ nhu cầu công việc

Trước khi tạo role hoặc policy, mô tả công việc cần làm.

| Nhóm | Nhu cầu đọc hợp lý trong ví dụ | Điều không tự được suy ra |
| --- | --- | --- |
| Developer Commerce | Logs phát triển của service mình phụ trách | Mọi logs production |
| Commerce on-call | Logs production cần cho service đang trực | Logs của mọi domain |
| Payments on-call | Logs phục vụ thanh toán theo phạm vi đã chọn | Logs kiểm toán của mọi hệ thống |
| Security investigators | Dữ liệu bảo mật phục vụ nhiệm vụ được giao | Mọi người trong team có quyền vô hạn |
| Platform configuration | Quản lý đường xử lý log theo trách nhiệm | Tự động cần đọc nội dung mọi log |
| Automation | Tập dữ liệu cần cho tác vụ cụ thể | Dùng quyền của người quản trị chung |

Bảng là chính sách minh họa. Tổ chức thật có thể cần phạm vi khác.

Một yêu cầu rõ:

> Developer Commerce được đọc logs development của Commerce. Người trực có thể được cấp phạm vi production tương ứng. Người chỉ quản lý pipeline không nhận quyền đọc nội dung rộng hơn vì vai trò cấu hình.

Yêu cầu mơ hồ:

> Mọi người chỉ thấy logs của mình.

“Mình” có thể là team, service, environment hoặc tenant. Cần chọn ranh giới dữ liệu có thể thực thi và có owner.

## 2. Phân biệt xác thực, quyền thao tác và phạm vi dữ liệu

| Lớp | Câu hỏi |
| --- | --- |
| Xác thực | Danh tính nào đang đăng nhập hoặc gọi API? |
| Quyền tính năng | Danh tính được đọc logs, sửa pipelines hay tạo archive không? |
| Phạm vi dữ liệu | Trong logs, bản ghi nào được phép đọc? |
| Quyền tài sản | Ai được sửa dashboard, notebook hoặc cấu hình cụ thể? |
| Nội dung nhạy cảm | Dữ liệu nào cần được loại bỏ hoặc xử lý trước khi sử dụng? |
| Vòng đời | Khi nào quyền được cấp, xem lại và thu hồi? |

Datadog dùng roles để cấp permissions; người có nhiều roles nhận các permissions được cấp từ các roles đó. Có custom roles và mapping từ hệ thống danh tính theo cấu hình của tổ chức. [Access Control](https://docs.datadoghq.com/account_management/rbac/).

Từ đó, “read-only” phải được đọc đúng nghĩa. Không được sửa không có nghĩa chỉ được xem một tập dữ liệu nhỏ. Quyền đọc và phạm vi đọc là hai điều cần xác định riêng.

Tương tự, đăng nhập qua SSO chỉ xác định và cấp quyền theo mapping đã cấu hình. Nó không tự tạo chính sách “chỉ logs của team”.

## 3. Tách đọc logs khỏi quản lý hệ thống logs

Một mô hình chức năng:

```mermaid
flowchart LR
    U[Danh tính người hoặc dịch vụ] --> R[Roles và permissions]
    R --> D[Quyền đọc dữ liệu logs]
    R --> C[Quyền cấu hình]
    D --> B[Ranh giới dữ liệu có hiệu lực]
    B --> L[Bản ghi được trả về]
    C --> P[Pipelines, indexes, archives và tài sản liên quan]
```

Các permissions về pipelines, indexes, archives hoặc generated metrics có mục đích khác quyền đọc dữ liệu. Datadog có danh sách quyền riêng cho các thao tác logs; một số quyền có thể cấp theo tài sản/phạm vi được hỗ trợ. [Logs RBAC Permissions](https://docs.datadoghq.com/logs/guide/logs-rbac-permissions/).

Thiết kế vai trò theo tác vụ:

| Vai trò gợi ý | Quyền cần xem xét | Không cấp mặc định chỉ vì tiện |
| --- | --- | --- |
| Log reader | Đọc tập dữ liệu phù hợp | Sửa đường ingest |
| Log configuration maintainer | Thao tác cấu hình được giao | Đọc mọi nội dung |
| Archive operator | Truy cập archive theo nhiệm vụ | Mọi archive và dữ liệu khác |
| Access administrator | Quản lý ranh giới và membership | Tác vụ ứng dụng không liên quan |
| Incident reader tạm thời | Phạm vi phục vụ sự cố | Quyền thường trực toàn tổ chức |

Bảng là cách phân tách trách nhiệm, không phải tên built-in role. Đối chiếu permission thực tế trước khi tạo role.

Nếu một sản phẩm không cho tách một khả năng ở độ chi tiết mong muốn, ghi đó là giới hạn thiết kế. Không mô tả một ranh giới chi tiết hơn điều hệ thống đang thực thi.

## 4. Hai cơ chế giới hạn dữ liệu logs cần phân biệt

Datadog có log restriction queries và Data Access Control với Restricted Datasets. Chúng là các cơ chế khác nhau. Tài liệu khuyến nghị chọn một giải pháp chính cho logs; nếu áp dụng cả hai, cả hai cùng có hiệu lực. [Data Access Control](https://docs.datadoghq.com/account_management/rbac/data_access/).

Một cách chọn theo mục tiêu:

| Tình huống tổ chức | Cơ chế cần đánh giá |
| --- | --- |
| Đang vận hành logs RBAC theo role và query | Restriction queries cùng các quyền logs liên quan |
| Muốn quản lý ranh giới dữ liệu theo nhóm được chỉ định | Restricted Datasets theo khả năng hiện có |
| Có cấu hình cũ theo index | Kiểm tra legacy permissions trước khi thay |
| Đang chuyển cơ chế | Kế hoạch migration và thử quyền hiệu lực |
| Cần che một phần nội dung trong bản ghi | Cơ chế xử lý dữ liệu phù hợp, không chỉ lọc bản ghi |

Không chuyển cơ chế chỉ vì một tên nghe mới hơn. Chọn theo policy, độ bao phủ, khả năng vận hành và tính năng đang có trong organization.

Không cấu hình đồng thời nhiều lớp mà không biết tác động. Khi người dùng thiếu dữ liệu, phải hiểu lớp nào đang chặn và lớp nào đang cho phép.

## 5. Restriction query giới hạn tập bản ghi như thế nào?

Restriction query thu hẹp các logs mà quyền `logs_read_data` cho phép đọc. Tài liệu API nêu truy vấn log của người dùng chỉ trả các events khớp một trong các restriction queries của họ, áp dụng trên các bề mặt như Explorer, Live Tail, rehydration và dashboard widget. Cơ chế hỗ trợ reserved attributes, message và tags. [Logs Restriction Queries](https://docs.datadoghq.com/api/latest/logs-restriction-queries/).

Ví dụ policy của bài:

```text
team:commerce env:dev
```

Ý định là tập logs vừa thuộc Commerce vừa thuộc development theo tags đáng tin cậy. Dùng cú pháp và bộ lọc được cơ chế hỗ trợ, kiểm tra trên dữ liệu mẫu trước khi gắn vào role.

Một quy trình cấu hình gợi ý:

1. Xác định role cần đọc.
2. Tạo query mô tả tập dữ liệu được phép.
3. Gắn role với query.
4. Xem tất cả roles của tài khoản mục tiêu.
5. Kiểm tra truy cập được và không được.
6. Ghi owner và cách xem lại.

Trong Datadog, một role chỉ gắn tối đa một restriction query; gắn query mới thay thế liên kết cũ. [Logs RBAC Permissions](https://docs.datadoghq.com/logs/guide/logs-rbac-permissions/).

Không tách từng điều kiện vào nhiều roles rồi mong chúng tự tạo giao của các điều kiện.

## 6. Hiểu cộng quyền với nhiều roles

Giả sử dùng cơ chế restriction queries:

```text
Role A: được đọc team:commerce
Role B: được đọc env:prod
```

Theo mô hình cộng quyền, tài khoản có cả hai có thể đọc tập được cấp bởi A hoặc B. Nó không tự bị giới hạn thành “Commerce production”.

Datadog mô tả dữ liệu từ nhiều roles theo hợp của quyền; ví dụ một role theo service và một role theo environment tạo phạm vi hợp. [Logs RBAC Permissions](https://docs.datadoghq.com/logs/guide/logs-rbac-permissions/).

Mô hình tập hợp cho ví dụ:

```text
A = logs Commerce ở mọi môi trường
B = logs production của mọi team

A ∪ B:
- Commerce development
- Commerce production
- Payments production
- các logs production khác thuộc B

A ∩ B:
- chỉ Commerce production
```

Nếu policy mong A giao B, cần biểu diễn đúng ranh giới đó trong cơ chế được chọn, không dựa vào một role thứ hai để “giảm” role đầu.

Một role không có quyền đọc cũng không thu hồi quyền đọc đã nhận từ role khác.

Đặc biệt, nếu tài khoản còn một role đọc không hạn chế, thêm role hẹp chưa chắc tạo kết quả hạn chế như mong muốn. Xem quyền hiệu lực của toàn bộ danh tính.

## 7. Restricted Datasets có mô hình phạm vi khác

Với Data Access Control, có thể giới hạn Logs trong Restricted Dataset và chỉ định Teams/Roles được truy cập. Ngoài dataset, mặc định Unrestricted cho phép người có quyền phù hợp xem; có chế độ Restricted để ẩn dữ liệu ngoài phạm vi được cấp. Nhóm Unrestricted được cấp theo telemetry. Mỗi telemetry dùng một tag/attribute key nhất quán cho chiến lược dataset. [Data Access Control](https://docs.datadoghq.com/account_management/rbac/data_access/).

Để tránh nhầm với query nhiều điều kiện, ví dụ này đề xuất một tag riêng:

```text
access_scope:commerce-dev
access_scope:commerce-prod
access_scope:payments-prod
access_scope:security-prod
```

Các giá trị là quy ước của bài, không phải tags tự sinh.

Ý tưởng là mã hóa ranh giới tổ chức đã chọn vào một chiều dữ liệu ổn định. Tags vận hành khác như `service` và `env` vẫn có thể tồn tại phục vụ điều tra.

Nếu tổ chức đã dùng một key khác cho cùng telemetry, phải xem chiến lược hiện có trước khi thêm dataset mới. Không tự trộn các cách phân chia mâu thuẫn.

## 8. Chọn hành vi cho logs ngoài phạm vi đã phân loại

Policy phải nói rõ điều gì xảy ra khi:

- Log mới chưa có tag ranh giới.
- Service mới xuất hiện.
- Một giá trị tag mới chưa được cấu hình.
- Tag bị viết sai.
- Dữ liệu có nhiều giá trị ranh giới.
- Pipeline không xử lý được log như kỳ vọng.

Có hai ý định tổ chức thường gặp:

| Ý định | Điều cần bảo đảm |
| --- | --- |
| Chỉ bảo vệ một số tập nhạy cảm đã biết | Tập được bảo vệ có đầy đủ và đúng nhãn |
| Chỉ cho thấy những tập đã được cấp rõ | Dữ liệu chưa được phân loại không được vô tình mở rộng quyền |

Hai ý định cần cấu hình phù hợp, không chỉ tên dataset giống nhau.

Trước khi đổi chế độ hiển thị dữ liệu ngoài dataset, kiểm kê nhóm người và automation nào đang phụ thuộc các logs đó. Một thay đổi làm dữ liệu không còn thấy có thể ảnh hưởng điều tra nếu chưa chuẩn bị.

Kế hoạch của đội nên chỉ ra đường truy cập quản trị đã được phép để khôi phục khi cấu hình sai. Đây là một phần thiết kế thay đổi quyền, không phải lý do giữ quyền đọc rộng cho mọi người.

## 9. Chất lượng tags là một phần của ranh giới truy cập

Nếu policy dựa vào tag, cần biết ai và thành phần nào quyết định tag đó.

Một đường phân loại gợi ý:

```text
Nguồn log
→ metadata của môi trường thu thập đã được quản lý
→ chuẩn hóa và gắn nhãn ranh giới
→ kiểm tra giá trị hợp lệ
→ gửi/lưu theo thiết kế
→ policy đọc theo nhãn đã xác định
```

Không lấy một trường do client bên ngoài tự gửi rồi coi đó là sự thật về team hoặc mức nhạy cảm.

Ví dụ, request body có `team=commerce` không có nghĩa bản ghi được phép phân loại thành Commerce. Nhãn dùng cho access cần được gắn theo nguồn đáng tin cậy của hệ thống.

Các câu hỏi thiết kế:

| Câu hỏi | Ví dụ quyết định |
| --- | --- |
| Ai sở hữu schema nhãn? | Nhóm observability phối hợp data owner |
| Ai được đổi mapping? | Vai trò cấu hình đã chỉ định |
| Giá trị thiếu xử lý ra sao? | Theo policy chưa phân loại |
| Giá trị lạ có được chấp nhận không? | Có validation và đầu mối xử lý |
| Có nhiều nhãn trên một log không? | Định nghĩa rõ ý nghĩa và thử quyền |
| Có giữ nhãn trong archive không? | Kiểm tra đường lưu và đọc lịch sử |

Không dùng wildcard rộng để che một vấn đề phân loại chưa được hiểu. Một query gọn hơn chưa chắc phản ánh ranh giới đúng hơn.

## 10. Xây ma trận truy cập mong muốn trước khi cấu hình

Ma trận ví dụ:

| Danh tính | Commerce dev | Commerce prod | Payments prod | Security prod | Sửa policy |
| --- | --- | --- | --- | --- | --- |
| Commerce developer | Có | Không | Không | Không | Không |
| Commerce on-call | Theo nhiệm vụ | Có | Không | Không | Không |
| Payments on-call | Không | Không | Có | Không | Không |
| Security investigator được giao | Theo phạm vi cấp | Theo phạm vi cấp | Theo phạm vi cấp | Có | Không mặc định |
| Configuration maintainer | Không mặc định | Không mặc định | Không mặc định | Không mặc định | Theo trách nhiệm |
| Access administrator | Theo policy quản trị | Theo policy quản trị | Theo policy quản trị | Theo policy quản trị | Có theo quyền |
| Automation đọc Commerce prod | Không | Có | Không | Không | Không |

“Có” là ý định chính sách, không phải kết quả đã được xác nhận. Sau cấu hình cần điền kết quả thực tế ở ma trận kiểm tra.

Nếu một người cần cả vai trò developer và on-call, xác định phạm vi kết hợp có chủ đích. Không cố dùng role on-call như một “deny role” cho quyền developer.

Nếu Security cần một phần logs ứng dụng, cấp đúng phạm vi đó theo nhiệm vụ thay vì tự hiểu quyền trên security logs đồng nghĩa quyền trên mọi logs.

## 11. Chọn một cơ chế chính cho pilot

Với tổ chức đã dùng restriction queries, pilot có thể là:

```text
Một role CommerceDevReader.
Một query team:commerce env:dev.
Tài khoản thử không có role đọc logs rộng khác.
Tập marker có cả Commerce dev, Commerce prod và team khác.
```

Với tổ chức chọn Restricted Datasets, pilot có thể là:

```text
Một key access_scope theo chiến lược logs hiện có.
Một tập dữ liệu thử nghiệm với giá trị commerce-dev.
Nhóm được cấp đúng theo ma trận.
Hành vi ngoài phạm vi được quyết định rõ.
Tài khoản thử và marker cho các giá trị không được cấp.
```

Đây là hai phương án học tập. Không cần triển khai cả hai để hoàn tất một pilot.

Ghi trạng thái ban đầu: cơ chế nào đã có, legacy index permissions nào còn hiệu lực và ai sở hữu. Nếu không biết hệ thống đang dùng cơ chế gì, tiến hành kiểm kê trước khi áp thêm cấu hình.

Datadog có hướng dẫn logs RBAC theo team, bao gồm tags, roles và quyền trên tài sản logs. Dùng làm điểm bắt đầu cho luồng tương ứng. [How to Set Up RBAC for Logs](https://docs.datadoghq.com/logs/guide/logs-rbac/).

## 12. Index, retention và quyền đọc có mục tiêu khác nhau

Index có thể phục vụ routing, lưu giữ và quản lý lượng dữ liệu. Việc tách index tự nó chưa chứng minh đã có policy người dùng chỉ được đọc index tương ứng.

Nếu organization còn dùng Logs Read Index Data dạng legacy, cần kiểm tra quyền đó cùng các giới hạn đọc khác. [Logs RBAC Permissions](https://docs.datadoghq.com/logs/guide/logs-rbac-permissions/).

Phân biệt:

| Thay đổi | Câu hỏi được giải quyết |
| --- | --- |
| Tách index | Dữ liệu được tổ chức/lưu ở đâu |
| Đổi retention | Dữ liệu được giữ bao lâu |
| Exclusion filter | Dữ liệu nào được index theo cấu hình |
| Read policy | Danh tính được đọc bản ghi nào |
| Pipeline processing | Nội dung/metadata được biến đổi ra sao |

Không đổi routing hoặc loại bỏ dữ liệu chỉ để một người không còn tìm thấy nó, khi nhu cầu thực sự là kiểm soát quyền.

Cũng không kéo dài retention để “giữ quyền” cho người điều tra. Vòng đời dữ liệu và vòng đời quyền cần được quyết định riêng, rồi phối hợp trong ca sử dụng cụ thể.

## 13. Quyền trên dashboard không thay thế quyền dữ liệu

Datadog có granular access control cho các tài sản được hỗ trợ như dashboards, notebooks và monitors. Phạm vi principal và khả năng kiểm soát phụ thuộc loại tài sản. [Granular Access Control](https://docs.datadoghq.com/account_management/rbac/granular_access/).

Khi thiết kế, kiểm tra hai câu hỏi:

```text
Ai được mở hoặc sửa tài sản này theo cơ chế của nó?
Khi tài sản đọc/hiển thị dữ liệu, dữ liệu nào thực sự được trả về?
```

Một saved view có filter `team:commerce` chỉ mô tả góc nhìn đã lưu. Người có quyền dữ liệu rộng có thể tìm bằng cách khác; người có quyền hẹp không nên được mở rộng dữ liệu chỉ vì nhận một URL.

Một dashboard dành cho Commerce nên có query phù hợp nhu cầu, nhưng query hiển thị không phải ranh giới truy cập duy nhất.

Khi thử, mở một liên kết trực tiếp tới dữ liệu ngoài phạm vi bằng tài khoản thử được giao. Mục tiêu là kiểm tra policy, không tìm cách vượt quyền. Kết quả mong đợi là không trả nội dung không được cấp theo cơ chế đang dùng.

Không dùng tài khoản admin để kiểm tra trải nghiệm của người đọc hẹp. Kết quả của admin không phản ánh quyền hiệu lực của tài khoản mục tiêu.

## 14. API và automation phải có danh tính được kiểm tra riêng

Một script có thể đọc logs bằng credentials của danh tính khác người vận hành script. Vì vậy, kiểm tra:

- Endpoint và cơ chế xác thực đang dùng.
- Danh tính hoặc service account đứng sau credentials.
- Roles/scopes có hiệu lực.
- Ranh giới dữ liệu của danh tính đó.
- Nơi output được ghi.
- Ai có thể chạy hoặc sửa script.

Datadog service accounts là tài khoản không tương tác, có thể sở hữu tài nguyên và credentials dùng chung cho automation. [Service Accounts](https://docs.datadoghq.com/account_management/org_settings/service_accounts/).

Mô hình ví dụ:

```text
Automation Commerce:
Mục tiêu: tổng hợp lỗi Commerce production.
Danh tính: tài khoản dịch vụ có owner.
Phạm vi dữ liệu: chỉ tập phục vụ tác vụ.
Output: nơi đã xác định và có người tiếp nhận phù hợp.
Quyền sửa access policy: không thuộc nhu cầu tác vụ.
```

Không dùng credentials quản trị trong script rồi đánh giá bảo mật chỉ bằng query hẹp trong code. Người sửa query có thể thay phạm vi yêu cầu; quyền phía hệ thống vẫn cần phù hợp.

Nếu một workflow chạy dưới Owner hoặc service account, đầu ra phải được xem theo chính danh tính thực thi đó. Không mặc định quyền của người bấm nút là quyền duy nhất có tác dụng.

Bài thực hành không yêu cầu tạo hoặc in credentials. Có thể kiểm tra bằng một integration thử đã được tổ chức cho phép.

## 15. Logs lịch sử cần kiểm tra đường archive và rehydration

Rehydration đưa logs từ archive của khách hàng trở lại Datadog để phân tích; thao tác này cần archive và xác thực/phân quyền phù hợp với nơi lưu. Archive Search cũng có cơ chế truy cập dữ liệu lịch sử theo cấu hình. [Rehydrating from Archives](https://docs.datadoghq.com/logs/archives/rehydrating/).

Một mô hình kiểm tra đầy đủ:

```text
Đọc logs đang có trong Datadog.
Đọc/search archive qua Datadog nếu được hỗ trợ và cấp quyền.
Tạo historical view hoặc rehydration nếu được phép.
Đọc storage trực tiếp bằng quyền cloud.
Đọc bản dữ liệu được xuất ở hệ thống khác.
```

Không suy từ “không thấy trong Explorer” rằng người dùng không có một đường đọc storage trực tiếp. Policy Datadog và quyền tại kho cloud cần được quản lý theo đúng hệ thống thực thi.

Với dữ liệu cũ, kiểm tra nhãn ranh giới có còn không. Nếu policy hiện tại cần `access_scope` nhưng archive trước đó chưa có nhãn, cần một kế hoạch phân loại lịch sử hoặc giới hạn truy cập tương ứng.

Không gắn nhãn tất cả logs rehydrate thành một team chỉ để người yêu cầu đọc được. Nếu archive chứa nhiều domain, hành động đó có thể làm sai ranh giới dữ liệu.

Nhu cầu rehydrate cũng có thể tạo chi phí và dữ liệu giữ thêm. Cấp quyền theo tác vụ cần thiết và ghi owner của historical view.

## 16. Link, CSV và bản ghi lưu trong notebook có vòng đời khác nhau

Log Explorer có chức năng chia sẻ view, xuất CSV và lưu log riêng vào notebook. Phần hiển thị log lưu trong notebook có thể còn sau khi log gốc hết retention. [Export Logs](https://docs.datadoghq.com/logs/explorer/export/).

Vì vậy, phân biệt:

| Hình thức | Điều cần quản lý |
| --- | --- |
| Link tới Log Explorer | Danh tính người mở và policy ở nguồn |
| CSV đã tải | Bản sao trên thiết bị hoặc hệ thống nhận |
| Log trong notebook | Nội dung đã lưu và quyền của tài sản đó |
| Ảnh chụp | Những gì đã hiển thị tại thời điểm chụp |
| Trích trong incident/chat | Người nhận và vòng đời bản sao |
| Automation report | Danh tính tạo, tập dữ liệu và đích ghi |

Không mặc định đổi quyền log gốc sẽ thu hồi mọi bản sao đã được tạo. Chọn nơi chia sẻ và lượng dữ liệu cần thiết ngay khi tạo bản sao.

Nếu một incident cần bằng chứng từ logs nhạy cảm, có thể ghi kết luận kỹ thuật và liên kết nguồn thay vì dán toàn bộ payload. Nếu cần một bản trích, giữ đúng phần có ý nghĩa và kiểm tra quyền nơi lưu.

Không dùng chat hoặc notebook như một đường vòng cho người không được cấp dữ liệu. Mục tiêu là chia sẻ thông tin cần thiết theo policy, không làm cho mọi người có thể đọc cùng nội dung bằng một hình thức khác.

## 17. Quyền đọc bản ghi không đồng nghĩa xử lý từng trường

Giới hạn tập logs trả về và xử lý dữ liệu nhạy cảm trong một log là hai vấn đề khác nhau.

Ví dụ:

```text
Một bản ghi lỗi chứa:
- service và thời gian
- loại timeout
- định danh kỹ thuật cần điều tra
- một giá trị nhạy cảm không cần thiết
```

Không nên giải quyết giá trị không cần thiết chỉ bằng cách cho ít người đọc log hơn. Cần xem liệu nguồn có nên gửi giá trị đó hay không.

Datadog Sensitive Data Scanner có các khả năng phát hiện/tag và xử lý dữ liệu theo cấu hình. Với mask action, người có quyền Data Scanner Unmask có thể xem lại dữ liệu đã che trên các bề mặt được hỗ trợ. Mask không đồng nghĩa xóa hoặc redaction không thể khôi phục. [Manage Sensitive Logs Data Access](https://docs.datadoghq.com/logs/guide/manage-sensitive-logs-data-access/).

Một chính sách của đội nên tách:

| Câu hỏi | Loại quyết định |
| --- | --- |
| Bản ghi này thuộc nhóm nào? | Ranh giới truy cập |
| Trường này có cần thu không? | Thiết kế logging |
| Cần che hoặc loại bỏ thế nào? | Xử lý dữ liệu |
| Ai cần xem lại nếu cơ chế cho phép? | Quyền đặc biệt |
| Dữ liệu cũ đã nằm ở đâu? | Xử lý vòng đời và bản sao |

Không mô tả một bộ lọc bản ghi như field-level masking. Kiểm tra đúng khả năng trước khi đưa ra cam kết cho người sở hữu dữ liệu.

## 18. Monitors và đầu ra tổng hợp cần được xét riêng

Trong Data Access Control, tài liệu Datadog nêu monitor chạy như system user có quyền dữ liệu đầy đủ; vì vậy cần xem quyền tạo monitor đọc dữ liệu nhạy cảm cùng cách theo dõi các monitors đó. [Data Access Control](https://docs.datadoghq.com/account_management/rbac/data_access/#monitors).

Đối với thiết kế tổ chức, đặt thêm các câu hỏi:

- Ai được tạo hoặc sửa query?
- Query có đọc tập dữ liệu cần hạn chế không?
- Thông báo chứa count, mẫu log, thuộc tính hoặc link nào?
- Người nhận và kênh nhận có phù hợp không?
- Tài sản nào giữ lại nội dung sau thông báo?
- Có automation đọc dữ liệu rộng rồi xuất sang nơi hẹp quyền không?

Không suy quyền của mọi background evaluator từ quyền truy vấn tương tác của người tạo. Đọc mô hình thực thi của tính năng được dùng.

Một count tổng hợp có thể ít chi tiết hơn raw log, nhưng vẫn cần đánh giá theo nội dung và policy. Một bộ số quá nhỏ hoặc một nhóm quá đặc thù có thể tiết lộ thông tin mà người nhận không cần biết.

Không phải mọi metric hay monitor đều nhạy cảm. Phân loại theo dữ liệu và công việc cụ thể, tránh chặn toàn bộ quan sát vận hành chỉ vì có một tập logs cần bảo vệ.

## 19. Tạo dữ liệu marker để thử quyền

Dùng bản ghi tổng hợp không có dữ liệu thật nhạy cảm. Ví dụ tập marker:

| Marker | team | env | access_scope | Mục đích |
| --- | --- | --- | --- | --- |
| M1 | commerce | dev | commerce-dev | Phạm vi được phép của developer |
| M2 | commerce | prod | commerce-prod | Cùng team, khác môi trường |
| M3 | payments | prod | payments-prod | Team khác |
| M4 | security | prod | security-prod | Nhóm bảo mật |
| M5 | thiếu | thiếu | thiếu | Dữ liệu chưa phân loại |
| M6 | commerce | dev | giá trị lạ | Sai hoặc mới nhãn ranh giới |

Mỗi marker nên có định danh thử nghiệm dễ tìm trong cửa sổ cố định. Không dùng token, tên khách hàng hoặc thông tin cá nhân thật.

Trước khi kiểm tra tài khoản hẹp, người được phép cần xác nhận markers thực sự đã đến và nằm trong phạm vi dữ liệu khả dụng. Nếu M3 chưa từng được ingest, việc tài khoản hẹp không thấy M3 không chứng minh policy chặn đúng.

Khi thử dữ liệu thiếu hoặc sai nhãn, ghi kết quả theo cơ chế đã chọn. Không tự điền “bị chặn” chỉ vì đó là điều mong muốn.

## 20. Kiểm tra cả quyền được phép và quyền bị từ chối

Ma trận thử cho Commerce developer:

| Trường hợp | Kỳ vọng minh họa |
| --- | --- |
| Tìm M1 | Có thể đọc |
| Tìm M2 | Không trả nội dung |
| Tìm M3 | Không trả nội dung |
| Tìm M4 | Không trả nội dung |
| Bỏ filter team khỏi query | Không mở rộng ngoài policy |
| Mở URL trực tiếp tới M3 | Không nhận nội dung ngoài quyền |
| Tìm M5/M6 | Theo policy dữ liệu chưa phân loại đã quyết định |
| Live Tail nếu được cấp tính năng | Phạm vi đúng theo cơ chế đang áp dụng |
| API với danh tính thử | Không dùng nhầm credentials rộng |
| Logs lịch sử nếu trong scope | Policy hoạt động theo thiết kế lịch sử |

Kỳ vọng là ý định của ví dụ. Kết quả phải được kiểm tra thực tế.

Một phiếu ghi:

```text
Danh tính thử:
Tổng roles/teams hiện có:
Cơ chế và policy đang áp dụng:
Marker đã được xác nhận tồn tại:
Bề mặt truy cập:
Thời gian:
Kỳ vọng:
Kết quả:
Bằng chứng không chứa nội dung nhạy cảm:
```

Không chỉ chụp màn hình role configuration. Cấu hình và kết quả hiệu lực cần được đối chiếu.

Nếu một bề mặt không có trong môi trường học tập, ghi “chưa kiểm tra” và giới hạn kết luận. Không cần bật thêm tính năng ngoài nhu cầu để điền đủ một bảng.

## 21. Thử riêng tài khoản có nhiều roles

Tạo hoặc chọn tài khoản thử theo quy trình được phép, rồi kiểm tra các tổ hợp mà người thật sẽ có.

| Tổ hợp trong ví dụ | Điều cần chứng minh |
| --- | --- |
| Chỉ CommerceDevReader | Không vượt Commerce dev |
| CommerceDevReader + role không có read | Không nhầm role thứ hai là deny |
| CommerceDevReader + CommerceProdReader | Phạm vi kết hợp đúng chủ đích |
| Role hẹp + role đọc rộng | Nhận diện quyền rộng còn lại |
| Người thuộc hai teams được cấp khác nhau | Quyền hiệu lực phù hợp cơ chế |
| Role tạm đã thu hồi | Không còn đường cấp khác ngoài dự kiến |

Đây là phép kiểm tra được quản trị cho tài khoản thử, không phải yêu cầu dò quyền của người khác.

Đặc biệt, khi role hẹp thử đúng nhưng người thật vẫn thấy rộng, hãy so toàn bộ membership và credentials. Có thể còn mapping hoặc role nền chưa được xem.

Nếu cần quyền dev và prod của cùng team, định nghĩa đúng tập kết hợp. Nếu mục tiêu là giảm quyền khi đổi nhiệm vụ, phải thu hồi đường cấp cũ; thêm một role mới hẹp không thực hiện việc đó.

## 22. Chẩn đoán “không thấy logs” mà không mở rộng quyền tùy tiện

Datadog nêu restriction queries và legacy permissions là những nguyên nhân có thể khiến logs không xuất hiện trong Explorer hoặc Live Tail. [Logs Troubleshooting](https://docs.datadoghq.com/logs/troubleshooting/).

Một quy trình tìm lỗi:

1. Xác nhận đúng organization/site.
2. Xác nhận time range và nguồn log.
3. Xác nhận bản ghi đã được ingest bằng danh tính được phép.
4. Kiểm tra tags thực tế.
5. Kiểm tra permission đọc tính năng/dữ liệu cần thiết.
6. Kiểm tra toàn bộ roles/teams và policy.
7. Nếu có nhiều cơ chế, đọc tác động của từng lớp.
8. Sửa đúng nguyên nhân rồi thử lại.

Không cấp Admin chỉ để xem liệu logs có xuất hiện không. Việc đó có thể che nguyên nhân và làm quyền thử không còn đại diện.

Một kết luận có thể là:

> Log đã tồn tại nhưng nhãn access_scope không khớp policy. Quyền đọc của tài khoản thử đang hoạt động đúng với nhãn hiện tại. Cần sửa đường phân loại, không mở toàn bộ logs.

Hoặc:

> Policy đúng nhưng nguồn chưa gửi dữ liệu trong cửa sổ. Chưa có bằng chứng về lỗi phân quyền.

## 23. Quyền phục vụ sự cố cần có vòng đời

Trong sự cố liên team, một người có thể cần thêm logs để điều tra dependency. Quyền tạm phải có:

- Incident hoặc lý do công việc.
- Tập dữ liệu cần đọc.
- Danh tính được cấp.
- Người chịu trách nhiệm quyết định theo policy.
- Thời gian cần dùng.
- Cách thu hồi và xác minh sau thu hồi.
- Cách xử lý bản trích đã tạo.

Ví dụ:

```text
Yêu cầu:
Commerce on-call cần xem một tập logs Payments để điều tra lỗi liên dịch vụ.

Phạm vi:
Logs liên quan service và môi trường đã xác định.

Thời hạn:
Theo thời gian của nhiệm vụ; có owner xem lại.

Kết thúc:
Thu hồi đường cấp tạm, kiểm tra membership còn lại
và giữ hồ sơ điều tra theo policy.
```

Bài không giả định Datadog tự tạo TTL cho mọi membership hoặc restriction. Nếu tổ chức dùng tự động hóa cấp/thu hồi, phải kiểm tra nó thực sự thực hiện điều kiện thời gian.

Không cấp quyền toàn tổ chức thường trực chỉ vì một lần cần điều tra liên team. Cũng không giữ người trực không có dữ liệu cần thiết mà không có đường cấp quyền theo policy.

## 24. SSO và mapping phải phản ánh vòng đời người dùng

Datadog có SAML group mapping để ánh xạ thuộc tính IdP sang roles hoặc Teams. Mapping phụ thuộc giá trị thực mà IdP gửi và có tác động đến quyền khi người dùng đăng nhập. [SAML Group Mapping](https://docs.datadoghq.com/account_management/saml/mapping/).

Với tổ chức dùng cơ chế này, ghi:

| Tình huống | Điều cần kiểm tra |
| --- | --- |
| Nhân viên mới | Nhóm IdP nào cấp role/team nào |
| Chuyển team | Quyền cũ có bị thu hồi đúng không |
| Bắt đầu/kết thúc trực | Đường cấp tạm hoạt động ra sao |
| Rời tổ chức | Tài khoản và credentials liên quan được xử lý thế nào |
| Nhà thầu | Phạm vi và thời gian công việc |
| Automation thay owner | Service account và người quản lý còn đúng không |

Không suy rằng membership đã đổi tức thời ở mọi session hoặc credentials nếu chưa kiểm tra hành vi thực tế của môi trường.

Trước khi thay mapping dùng chung, xác nhận cả tài khoản quản trị và người dùng điển hình có đường đăng nhập/phân quyền đúng. Một thay đổi mapping sai có thể làm mất khả năng truy cập cần thiết.

Bài này tập trung vào logs; không cần sửa toàn bộ cấu hình danh tính để hoàn tất một pilot đọc logs hẹp.

## 25. Migration giữa hai cơ chế cần được xem như thay đổi quyền

Nếu tổ chức muốn chuyển từ restriction queries sang Restricted Datasets hoặc điều chỉnh cấu hình legacy:

1. Chụp lại ma trận quyền hiện tại theo phạm vi được phép.
2. Lập ma trận mục tiêu.
3. Kiểm kê roles/teams, dữ liệu và đường đọc.
4. Chuẩn hóa nhãn cần dùng.
5. Tạo pilot với dữ liệu tổng hợp.
6. Kiểm tra quyền hiệu lực khi các lớp đang cùng tồn tại.
7. Chọn kế hoạch chuyển đổi có thể kiểm tra.
8. Thử các tài khoản và automation liên quan.
9. Thu hồi cấu hình cũ theo quyết định của đội.
10. Kiểm tra lại trạng thái cuối.

Không xóa policy cũ trước rồi dựa vào hy vọng policy mới đã đúng. Cũng không để hai cơ chế tồn tại lâu mà không có owner giải thích quyền hiệu lực.

Nếu người dùng mất quyền giữa migration, chỉ ra lớp đang gây ra và khôi phục theo kế hoạch. Không bỏ toàn bộ giới hạn như một cách sửa chung.

Hồ sơ hoàn tất cần nêu cơ chế chính hiện tại và các legacy permissions còn tồn tại, thay vì chỉ ghi “RBAC đã cập nhật”.

## 26. Theo dõi thay đổi quyền và cấu hình liên quan

Datadog Audit Trail cung cấp dữ liệu về hoạt động người dùng/API và thay đổi tài nguyên, gồm các trường hợp như role, pipelines hoặc index settings. Khả năng truy cập cần permissions tương ứng. [Datadog Audit Trail](https://docs.datadoghq.com/account_management/audit_trail/).

Một chương trình theo dõi của đội có thể tập trung vào:

- Cấp hoặc thu hồi role/team liên quan logs.
- Đổi restriction query hoặc dataset.
- Thêm nhóm có quyền rộng.
- Sửa pipeline gắn nhãn ranh giới.
- Thay credentials của automation đọc dữ liệu.
- Đổi archive/historical access.
- Tạo cơ chế xuất hoặc chia sẻ dữ liệu mới.

Đây là danh sách yêu cầu giám sát gợi ý. Xác nhận từng loại event có sẵn và được thu thập trước khi cam kết khả năng audit.

Một audit record nên cho biết ai, làm gì, với đối tượng nào và khi nào. Không cần chép nội dung log nhạy cảm vào audit note để chứng minh đã đổi policy.

Định kỳ so policy với ma trận nhu cầu hiện tại. Một team đã chuyển service hoặc một script không còn dùng có thể để lại quyền dư nếu chỉ xem cấu hình ban đầu.

## 27. Bảo đảm quyền cấu hình không làm sai ranh giới dữ liệu

Nếu một người được sửa pipeline gắn `access_scope`, họ có thể thay đổi cách logs được phân loại. Vì vậy, cần đánh giá đường quản lý metadata cùng quyền đọc.

Một mô hình phân công:

```text
Data owner:
Quyết định tập dữ liệu và nhu cầu.

Observability maintainer:
Triển khai và vận hành cách gắn nhãn.

Access administrator:
Quản lý đường cấp quyền.

Người dùng:
Đọc dữ liệu theo nhiệm vụ và báo nhãn sai.

Automation owner:
Giữ credentials, output và vòng đời tác vụ.
```

Không phải tổ chức nào cũng cần năm nhóm riêng. Một người có thể giữ nhiều trách nhiệm, nhưng cần biết trách nhiệm nào đang được thực hiện.

Nếu team ứng dụng tự gửi nhãn, quy trình triển khai phải có kiểm tra phù hợp để tránh thay nhãn làm dữ liệu đi sang phạm vi khác ngoài ý định. Chất lượng metadata ở đây ảnh hưởng trực tiếp tính đúng của policy.

Khi dữ liệu có nhiều tag cùng key, cần thử kết quả theo cơ chế thật. Không giả định luôn có một giá trị “chính” mà hệ thống sẽ tự chọn đúng.

## 28. Cân bằng khả năng điều tra và phạm vi dữ liệu

Giới hạn hợp lý cần cho người trực đủ ngữ cảnh để làm việc:

- Đọc logs của service chịu trách nhiệm.
- Nối tới trace hoặc lỗi liên quan trong phạm vi được phép.
- Có đường yêu cầu dữ liệu dependency khi cần.
- Có thông tin tổng hợp phù hợp để nhìn ảnh hưởng rộng.
- Có cách biết thiếu dữ liệu do quyền hay do nguồn.

Không giải quyết bằng một trong hai cực: mọi người đọc mọi thứ hoặc mọi người chỉ thấy vài trường không đủ điều tra.

Có thể tách output theo nhu cầu. Ví dụ, dashboard tổng hợp lỗi liên dịch vụ không cần chứa raw payload; người điều tra chi tiết mở nguồn theo quyền phù hợp.

Việc giảm dữ liệu không cần thiết trước khi gửi giúp bớt nhu cầu giới hạn phức tạp về sau. Datadog mô tả các công cụ hỗ trợ strip/obfuscate dữ liệu không cần thiết trong chiến lược giảm rủi ro dữ liệu. [Reducing Data Related Risks](https://docs.datadoghq.com/data_security/).

Cần giữ nguyên thông tin kỹ thuật có giá trị như service, error type và định danh truy vết phù hợp. Mục tiêu là dữ liệu đủ dùng theo nhiệm vụ.

## 29. Mẫu hồ sơ thiết kế và xác minh

```text
Mục tiêu:
Ai cần logs để làm việc gì?

Tập dữ liệu:
Service/domain, environment và mức phân loại.

Cơ chế chính:
Restriction queries hoặc Restricted Datasets theo quyết định.

Metadata ranh giới:
Key, giá trị, nguồn gắn và hành vi khi thiếu/sai.

Danh tính:
Roles/teams, người dùng điển hình và service accounts.

Quyền thao tác:
Đọc, Live Tail, cấu hình, archive hoặc hành động khác trong scope.

Quyền hiệu lực:
Các roles/mappings rộng hơn và legacy permissions còn có.

Đường dữ liệu:
Explorer, API, lịch sử, tài sản chứa bản sao và output tự động.

Kiểm tra:
Markers tồn tại; ca được phép và bị từ chối; tài khoản nhiều roles.

Vòng đời:
Owner, quyền tạm, thu hồi và thời điểm xem lại.

Giới hạn:
Bề mặt chưa kiểm tra, metadata lịch sử hoặc khả năng chưa hỗ trợ.
```

Hồ sơ này giúp người quản trị sau hiểu vì sao một policy tồn tại và bằng chứng nào cho thấy nó hoạt động.

Không ghi nội dung bí mật, tokens hoặc toàn bộ dữ liệu thử thật vào hồ sơ. Định danh marker và kết quả đủ cho phần xác minh.

## 30. Bài thực hành trong môi trường được phép

### Bước 1: Chọn một nhu cầu nhỏ

Ví dụ Commerce developer chỉ đọc development. Viết ma trận có cả tập được cấp và tập phải bị từ chối.

### Bước 2: Xác định cơ chế hiện có

Kiểm tra organization đang dùng restriction queries, Restricted Datasets và legacy permissions nào. Không tự áp thêm cơ chế thứ hai.

### Bước 3: Chuẩn bị markers

Dùng bản ghi tổng hợp cho cùng team khác env, team khác, nhãn thiếu và nhãn lạ. Xác nhận chúng đã tồn tại bằng nguồn được phép.

### Bước 4: Chuẩn bị danh tính thử

Danh tính có đúng các roles/teams cần kiểm tra, không dùng tài khoản admin làm đại diện. Ghi mọi quyền nền liên quan.

### Bước 5: Áp dụng policy trong phạm vi pilot

Thực hiện theo quyền và quy trình quản trị đã được giao. Ghi cấu hình và thời điểm; không mở rộng sang mọi người dùng khi pilot chưa có kết quả.

### Bước 6: Thử đọc

Thử marker được cấp, marker bị từ chối, query rộng và link trực tiếp. Nếu có API hoặc dữ liệu lịch sử trong scope, thử đúng danh tính tương ứng.

### Bước 7: Thử nhiều roles

Xác nhận trường hợp cộng quyền và đường cấp rộng hơn. Nếu kết quả ngoài ý định, sửa mô hình quyền thay vì chỉ sửa saved query.

### Bước 8: Viết hồ sơ kết quả

Ghi ma trận mong muốn/thực tế, phần chưa thử và owner. Nếu dùng quyền tạm, thu hồi và xác nhận trạng thái cuối.

Sản phẩm là một policy nhỏ có bằng chứng hoạt động và có đường vận hành tiếp. Không cần thay đổi toàn tổ chức để chứng minh một ca sử dụng.

## 31. Những cách hiểu cần điều chỉnh

| Cách hiểu | Điều cần phân biệt |
| --- | --- |
| “Read-only nghĩa là không thấy dữ liệu nhạy cảm” | Không sửa khác với phạm vi đọc |
| “Dashboard đã lọc team nên đã cách ly logs” | Góc nhìn khác với policy dữ liệu |
| “Role hẹp sẽ giảm role rộng” | Kiểm tra cộng quyền và toàn bộ membership |
| “Một role theo team, một role theo env sẽ tạo giao” | Với restriction-query roles, phạm vi kết hợp là hợp |
| “Restricted Dataset mới tự bảo vệ mọi log chưa có nhãn” | Hành vi ngoài dataset phụ thuộc chế độ |
| “Một query có thể dùng ở mọi cơ chế” | Khả năng và chiến lược tag của mỗi cơ chế khác nhau |
| “Index riêng tự là ranh giới đọc” | Cần quyền có hiệu lực, kể cả legacy nếu có |
| “Không thấy log nghĩa là policy đúng” | Phải xác nhận log tồn tại và nằm trong cửa sổ |
| “API dùng query hẹp là đủ” | Danh tính và credentials cần được giới hạn |
| “Archive tự kế thừa mọi quyền storage” | Kiểm tra từng đường và hệ thống thực thi |
| “Đổi quyền nguồn sẽ thu hồi CSV đã xuất” | Bản sao có vòng đời riêng |
| “Mask nghĩa là không ai xem lại được” | Kiểm tra loại xử lý và quyền unmask |
| “Tài khoản tạo monitor bị hạn chế thì evaluator cũng giống vậy” | Kiểm tra mô hình thực thi của tính năng |
| “Quyền tạm sẽ tự hết hạn” | Cần cơ chế thu hồi thật và xác minh |
| “Thêm nhiều lớp luôn tốt hơn” | Cần hiểu quyền hiệu lực và có owner vận hành |

Kiểm soát truy cập logs đạt mục đích khi người cần dữ liệu làm được công việc của mình, người không có nhiệm vụ không nhận tập bản ghi ngoài phạm vi, và tổ chức có thể giải thích kết quả đó bằng cấu hình cùng phép kiểm tra cụ thể. Ranh giới tags, danh tính, quyền thao tác và các đường chia sẻ cần được quản lý cùng nhau để duy trì trạng thái này.
