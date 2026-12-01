# Quản lý tham số được phép tùy biến và cấu hình hạ tầng do nền tảng kiểm soát

Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, yêu cầu tài nguyên và triển khai theo những lộ trình chuẩn. Khi cấp phát hạ tầng, người dùng cần đủ quyền lựa chọn để phù hợp với nhu cầu của ứng dụng, nhưng nền tảng vẫn phải giữ được các tiêu chuẩn chung về bảo mật, mạng, danh tính, sao lưu, quan sát và chi phí.

Vì vậy, mỗi hành động cấp phát cần phân định rõ hai nhóm dữ liệu: **tham số được phép tùy biến** do người dùng lựa chọn trong phạm vi đã công bố và **cấu hình nền tảng kiểm soát** do nhóm nền tảng quản lý, áp dụng nhất quán. Nếu mọi cấu hình đều mở cho người dùng sửa, các lộ trình chuẩn sẽ mất ý nghĩa và dễ tạo ra hạ tầng không an toàn. Nếu mọi lựa chọn đều bị khóa, IDP lại không đáp ứng được các nhu cầu khác nhau của dịch vụ. Thiết kế tốt xác định ranh giới bằng schema, profile, policy và quy trình thay đổi có kiểm soát.

## 1. Phân biệt tham số tùy biến và cấu hình do nền tảng quản lý

Tham số tùy biến là các lựa chọn mà người yêu cầu được phép quyết định vì chúng phản ánh nhu cầu hợp lệ của dịch vụ. Ví dụ: tên tài nguyên, kích thước instance trong một tập profile được hỗ trợ, dung lượng lưu trữ trong giới hạn, môi trường đích hoặc thời gian lưu giữ dữ liệu không nhạy cảm.

Cấu hình nền tảng kiểm soát là những giá trị hoặc quy tắc mà nhóm nền tảng sở hữu để bảo đảm các tiêu chuẩn dùng chung. Ví dụ: cấu hình mạng riêng, mã hóa khi lưu trữ, danh tính workload, chính sách truy cập, vùng triển khai được phép, nhãn chi phí bắt buộc, logging và cấu hình sao lưu tối thiểu.

| Nhóm | Ví dụ | Ai quyết định? | Cách thay đổi |
|---|---|---|---|
| Tham số do người dùng chọn | Tên database, môi trường `dev`, profile `small` | Người yêu cầu trong danh sách được hỗ trợ | Biểu mẫu hoặc API self-service |
| Tham số có giới hạn | Dung lượng lưu trữ, số replica, thời gian lưu giữ | Người dùng chọn trong khoảng hoặc tập giá trị được policy cho phép | Validation và policy ở phía máy chủ |
| Giá trị mặc định của nền tảng | Tag chuẩn, cấu hình health check, mức logging mặc định | Nhóm nền tảng | Thay đổi qua phiên bản template hoặc module |
| Cấu hình bắt buộc | Mã hóa, private network, audit, workload identity | Nhóm nền tảng và bảo mật | Thay đổi qua quy trình quản lý cấu hình |
| Cấu hình nhạy cảm | Secret, khóa truy cập, quyền đặc quyền | Chủ sở hữu hệ thống chuyên trách | Secret manager hoặc quy trình cấp quyền được kiểm soát |

Một trường có thể thuộc nhiều nhóm theo ngữ cảnh. Chẳng hạn, người dùng chọn vùng triển khai trong danh sách được hỗ trợ, nhưng danh sách vùng hợp lệ do nền tảng và chính sách dữ liệu quy định. Người dùng chọn profile tài nguyên, còn giới hạn CPU, memory và loại instance cụ thể của profile do nền tảng duy trì.

## 2. Công bố hợp đồng tham số cho từng hành động cấp phát

Mỗi hành động self-service nên có một hợp đồng dữ liệu công khai, mô tả các trường người dùng được gửi và cách nền tảng xử lý chúng. Hợp đồng cần được thiết kế như API sản phẩm: có tên rõ ràng, kiểu dữ liệu, giá trị hợp lệ, mặc định, mô tả, mức độ nhạy cảm và quy tắc tương thích phiên bản.

Ví dụ, hành động tạo database có thể công bố các trường sau:

| Trường | Quyền tùy biến | Kiểu và quy tắc minh họa | Nguồn quyết định |
|---|---|---|---|
| `databaseName` | Có | Chuỗi theo quy ước tên, duy nhất trong project | Người dùng; nền tảng kiểm tra |
| `environment` | Có giới hạn | `dev`, `staging`; `production` cần quyền và approval riêng | Người dùng trong danh sách policy cho phép |
| `sizeProfile` | Có giới hạn | `small`, `medium`, `large` | Người dùng chọn; catalog profile do nền tảng quản lý |
| `storageGiB` | Có giới hạn | Số nguyên trong khoảng được hỗ trợ theo profile | Người dùng; quota và policy xác nhận |
| `backupEnabled` | Không được tắt dưới mức bắt buộc | Boolean; bắt buộc `true` với môi trường quy định | Policy nền tảng |
| `encryptionAtRest` | Không | Phải bật theo chuẩn bảo mật | Nền tảng và policy |
| `networkMode` | Chỉ chọn từ lựa chọn được công bố | Ví dụ `private` hoặc profile kết nối được phê duyệt | Policy và cấu hình nền tảng |
| `ownerTeam` | Có giới hạn | Phải là nhóm mà người yêu cầu có quyền đại diện | Service catalog/identity provider |
| `costCenter` | Theo chính sách | Mã hợp lệ và được phép dùng cho project | Hệ thống quản lý chi phí |

Không nên công bố các biến nội bộ của Terraform, tên subnet, role cloud hoặc đường dẫn module như thể đó là lựa chọn sản phẩm. Người dùng cần khai báo ý định ở mức phù hợp với công việc; nền tảng ánh xạ ý định đó thành cấu hình hạ tầng cụ thể.

## 3. Dùng schema để xác định kiểu, giới hạn và mặc định

Schema là hợp đồng máy có thể kiểm tra cho dữ liệu đầu vào. Schema tốt ngăn giá trị sai kiểu, trường không hỗ trợ và cấu hình thiếu trước khi workflow bắt đầu tạo tài nguyên.

Ví dụ JSON Schema rút gọn cho một yêu cầu cấp database:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["databaseName", "environment", "sizeProfile"],
  "properties": {
    "databaseName": {
      "type": "string",
      "pattern": "^[a-z][a-z0-9-]{2,39}$"
    },
    "environment": {
      "type": "string",
      "enum": ["dev", "staging", "production"]
    },
    "sizeProfile": {
      "type": "string",
      "enum": ["small", "medium", "large"]
    },
    "storageGiB": {
      "type": "integer",
      "minimum": 10,
      "maximum": 500
    }
  }
}
```

Schema trên chỉ kiểm tra cấu trúc và một số giới hạn tĩnh. Các điều kiện phụ thuộc danh tính, quota, môi trường, chi phí hoặc trạng thái hiện tại của tài nguyên vẫn cần được đánh giá ở phía máy chủ. Ví dụ, `large` có thể hợp lệ với nhóm này nhưng vượt quota của nhóm khác.

Nên dùng `additionalProperties: false` hoặc cơ chế tương đương cho các hợp đồng nhạy cảm để từ chối trường không được hỗ trợ. Nếu API âm thầm bỏ qua một trường như `publicAccess: true`, người dùng có thể tưởng rằng yêu cầu đã được áp dụng trong khi hệ thống xử lý theo cấu hình khác. Thông báo validation cần chỉ rõ trường, giá trị mong đợi và cách sửa.

Giá trị mặc định cần được thể hiện trong tài liệu và kết quả sau cấp phát. Nếu `backupEnabled` mặc định là `true`, người dùng cần biết điều đó trước khi gửi yêu cầu. Với cấu hình bắt buộc, tốt hơn là biểu diễn rõ thành policy hoặc giá trị do máy chủ áp dụng, thay vì giả vờ đó là một lựa chọn người dùng có thể thay đổi.

## 4. Thiết kế profile thay cho việc mở mọi tham số kỹ thuật

Profile là tập hợp cấu hình được nền tảng kiểm thử và hỗ trợ như một lựa chọn sản phẩm. Ví dụ, thay vì cho người dùng tự chọn hàng chục biến CPU, memory, disk type, IOPS, zone và autoscaling, IDP có thể cung cấp các profile `small`, `standard` và `high-throughput`.

| Profile | Đặc điểm minh họa | Tình huống sử dụng |
|---|---|---|
| `small` | Tài nguyên thấp, chi phí thấp, phù hợp môi trường phát triển | Thử nghiệm và dịch vụ có tải nhỏ |
| `standard` | Cấu hình cân bằng, giới hạn và quan sát theo chuẩn | Phần lớn dịch vụ nội bộ |
| `high-throughput` | Năng lực xử lý và I/O cao hơn, có giới hạn quota riêng | Dịch vụ có nhu cầu tải lớn đã được đánh giá |

Các giá trị CPU, memory, IOPS hoặc loại instance thực tế nằm trong định nghĩa profile do nhóm nền tảng quản lý. Portal có thể giải thích đặc điểm, giới hạn và chi phí tương đối để người dùng chọn đúng nhu cầu mà không phải hiểu chi tiết của từng nhà cung cấp hạ tầng.

Profile không nên chỉ là nhãn hiển thị. Mỗi profile cần có phiên bản, cấu hình triển khai, giới hạn, policy liên quan, chủ sở hữu và trạng thái hỗ trợ. Khi profile thay đổi đáng kể, cần đánh giá ảnh hưởng đến dịch vụ hiện có và thông báo lộ trình nâng cấp.

## 5. Xác định cấu hình bắt buộc và cấu hình có thể mở rộng

Nhóm nền tảng nên phân loại cấu hình theo mức độ bắt buộc:

- **Bắt buộc:** yêu cầu phải được áp dụng cho mọi tài nguyên thuộc phạm vi, chẳng hạn mã hóa, audit, nhãn owner hoặc private endpoint.
- **Mặc định có thể thay đổi trong giới hạn:** người dùng có thể chọn giá trị khác nếu policy cho phép, chẳng hạn số replica hoặc dung lượng.
- **Tùy chọn:** tính năng không bắt buộc, có thể bật khi phù hợp, chẳng hạn một tích hợp quan sát bổ sung.
- **Bị cấm:** cấu hình không được phép, chẳng hạn public exposure ngoài phạm vi được phê duyệt hoặc image không rõ nguồn.

Các nhóm này cần được mô tả rõ trong hợp đồng. Một lựa chọn tùy chọn không có nghĩa là không có giới hạn; một tùy chọn có thể chỉ được phép ở `dev` hoặc khi đáp ứng điều kiện nhất định.

Ví dụ, ứng dụng có thể chọn số replica từ 2 đến 6, nhưng không thể tắt health check hoặc bỏ nhãn chủ sở hữu. Nếu muốn dùng public ingress, người dùng phải chọn một hành trình riêng với điều kiện phê duyệt và kiểm soát bổ sung. Cách phân loại giúp người dùng hiểu ranh giới và giúp nhóm nền tảng kiểm tra được cấu hình thực tế.

## 6. Áp dụng thứ tự hợp nhất cấu hình có thể dự đoán

Hạ tầng thường được tạo từ nhiều lớp cấu hình: module nền tảng, profile, giá trị môi trường, tham số yêu cầu và policy. Nếu thứ tự ưu tiên không rõ, người dùng và nhóm vận hành khó biết giá trị cuối cùng đến từ đâu.

Một mô hình hợp nhất có thể gồm:

1. **Cấu hình nền tảng bắt buộc:** các thuộc tính bảo vệ và vận hành không thể bị ghi đè từ yêu cầu người dùng.
2. **Policy theo tổ chức hoặc môi trường:** giới hạn vùng, mạng, loại tài nguyên, quota và yêu cầu tuân thủ.
3. **Profile được hỗ trợ:** cấu hình tài nguyên đã được kiểm thử và công bố.
4. **Tham số người dùng:** lựa chọn trong schema và giới hạn được phép.
5. **Giá trị mặc định:** chỉ áp dụng cho trường tùy chọn không được chỉ định.

Đây là thứ tự khái niệm; hệ thống cụ thể có thể triển khai cách kết hợp khác. Điều quan trọng là cấu hình bắt buộc và policy phải có quyền ưu tiên rõ ràng, không bị giá trị đầu vào ghi đè. Khi hai lớp xung đột, nền tảng cần trả lỗi hoặc áp dụng quy tắc đã công bố, không âm thầm chọn một giá trị tùy tiện.

Sau khi hợp nhất, hệ thống nên lưu một bản tóm tắt cấu hình hiệu lực cùng nguồn gốc từng giá trị. Điều này giúp trả lời vì sao tài nguyên có kích thước, network mode hoặc retention như hiện tại và hỗ trợ điều tra khi có sai lệch.

## 7. Tách giao diện sản phẩm khỏi chi tiết triển khai IaC

Infrastructure as Code (IaC) như Terraform, OpenTofu, Pulumi hoặc các công cụ tương tự là phương tiện triển khai hạ tầng. Người dùng self-service không nên phải hiểu mọi biến nội bộ của module IaC. API của IDP cần thể hiện ý định ở mức sản phẩm, sau đó lớp điều phối ánh xạ sang module đã được nền tảng kiểm soát.

Ví dụ, yêu cầu người dùng gửi:

```yaml
databaseName: orders-db
environment: staging
sizeProfile: standard
storageGiB: 100
```

Lớp nền tảng có thể ánh xạ thành cấu hình IaC gồm loại database, subnet riêng, encryption key, backup policy, monitoring, security group và nhãn quản lý. Những giá trị như subnet ID, IAM role, key ARN hoặc policy attachment được lấy từ cấu hình nền tảng và registry có thẩm quyền.

Module IaC nên có interface nhỏ, có kiểu, validation và tài liệu. Tránh đưa trực tiếp toàn bộ input người dùng vào biến IaC hoặc ghép chuỗi thành lệnh shell. Workflow cần kiểm tra schema, policy và mapping trước khi gọi công cụ cấp phát.

## 8. Bảo vệ cấu hình qua policy và kiểm tra nhiều lớp

Validation schema chỉ xác định đầu vào có đúng cấu trúc. Policy đánh giá liệu cấu hình có được phép trong ngữ cảnh cụ thể hay không. Kiểm tra sau render xác minh cấu hình thực tế mà IaC tạo ra có đáp ứng các tiêu chuẩn hay không.

Có thể tổ chức kiểm tra theo ba lớp:

| Lớp | Nội dung kiểm tra | Ví dụ |
|---|---|---|
| Request validation | Kiểu, trường, định dạng và giới hạn đầu vào | `storageGiB` là số nguyên trong khoảng cho phép |
| Policy evaluation | Quyền, môi trường, quota, vùng và điều kiện tổ chức | Nhóm chỉ được dùng profile `large` khi có quota và approval |
| Rendered infrastructure validation | Cấu hình IaC cuối cùng và tài nguyên dự kiến | Database phải mã hóa, không public, có backup và owner tag |

Các kiểm tra nên chạy trước khi tạo tài nguyên thật. Với IaC, có thể thực hiện plan, policy check trên plan hoặc kiểm tra manifest đã render. Không nên chỉ kiểm tra input rồi giả định module luôn tạo cấu hình đúng, vì module, provider hoặc default có thể thay đổi.

Policy có thể quy định default deny đối với cấu hình không được nhận diện. Các ngoại lệ cần có owner, phạm vi, lý do, thời hạn và approval; không nên thêm một cờ `skipPolicy` mà người dùng có thể tự gửi.

## 9. Quản lý secret và tham số nhạy cảm

Secret, token, private key và mật khẩu không phải tham số cấu hình thông thường. Không đưa giá trị bí mật vào form thông thường, file YAML của yêu cầu, state không được bảo vệ, log hoặc output của IaC.

Nên dùng secret reference trỏ đến secret manager. Hệ thống xác minh người yêu cầu có quyền sử dụng tham chiếu đó, sau đó cấp quyền đọc cho workload identity ở bước thực thi. Quyền nên được giới hạn theo service, environment và thời gian cần thiết.

Các tham số như `encryptionKeyRef`, `secretRef` hoặc `certificateRef` có thể xuất hiện trong hợp đồng, nhưng phải là tham chiếu có kiểm soát. Không cho người dùng truyền tùy ý một key hoặc secret bất kỳ nếu việc đó có thể phá vỡ quy tắc mã hóa, ownership hoặc phạm vi truy cập.

## 10. Phiên bản hóa hợp đồng, profile và module IaC

Hợp đồng API, profile và module IaC đều có thể thay đổi theo thời gian. Nếu không quản lý phiên bản, một template cũ có thể tạo hạ tầng khác với dự kiến hoặc workflow đang chạy có thể bị ảnh hưởng khi module được cập nhật.

Nên xác định:

- Phiên bản schema của request.
- Phiên bản profile và ngày bắt đầu/ngừng hỗ trợ.
- Phiên bản module IaC và provider tương thích.
- Quy tắc tương thích ngược đối với trường được thêm, đổi hoặc loại bỏ.
- Lộ trình migration cho tài nguyên hiện có.
- Quy tắc pin phiên bản cho workflow để cùng một request có thể tái lập.

Thay đổi nhỏ như thêm một trường tùy chọn có thể tương thích nếu có default rõ ràng. Đổi ý nghĩa một trường, thu hẹp enum hoặc thay đổi cấu hình mặc định có thể là thay đổi phá vỡ và cần phiên bản mới hoặc migration. Không nên tự động nâng cấp tài nguyên production chỉ vì phiên bản module mới đã được phát hành.

## 11. Phân biệt cấu hình mong muốn và cấu hình thực tế

Sau khi cấp phát, tài nguyên có thể bị thay đổi ngoài IDP qua console cloud, CLI của nhà cung cấp hoặc một pipeline khác. Đây là configuration drift: cấu hình thực tế khác với cấu hình mong muốn được quản lý.

Nền tảng cần lưu cấu hình mong muốn, phiên bản module/profile và trạng thái áp dụng. Cơ chế kiểm tra drift có thể so sánh trạng thái thực tế với cấu hình đã khai báo, sau đó phân loại sai lệch:

- Sai lệch được phép, ví dụ thay đổi tạm thời trong một quy trình bảo trì đã phê duyệt.
- Sai lệch cần cảnh báo, ví dụ một nhãn không bắt buộc bị thiếu.
- Sai lệch vi phạm policy, ví dụ database production bị bật public access hoặc tắt encryption.

Không nên tự động ghi đè mọi thay đổi thủ công mà không đánh giá tác động. Với sai lệch nghiêm trọng, cần cảnh báo, khoanh vùng và dùng quy trình remediation có phê duyệt khi cần. Với cấu hình bắt buộc có thể tự sửa an toàn, nền tảng có thể tự động đưa tài nguyên về trạng thái mong muốn theo policy đã công bố.

## 12. Xử lý thay đổi và ngoại lệ có kiểm soát

Người dùng có thể gặp nhu cầu vượt khỏi profile chuẩn. Ví dụ, dịch vụ cần storage lớn hơn giới hạn thông thường hoặc một kết nối mạng đặc biệt. IDP nên cung cấp quy trình ngoại lệ rõ ràng thay vì cho phép người dùng sửa trực tiếp cấu hình nền tảng.

Một yêu cầu ngoại lệ nên bao gồm:

- Tài nguyên, môi trường và tham số muốn thay đổi.
- Giá trị hiện tại và giá trị đề xuất.
- Lý do kỹ thuật hoặc nghiệp vụ.
- Tác động đến bảo mật, độ tin cậy và chi phí.
- Người sở hữu và người phê duyệt.
- Phạm vi và thời hạn ngoại lệ.
- Kế hoạch quay lại cấu hình chuẩn hoặc ngày đánh giá lại.

Ngoại lệ cần được ghi audit và gắn với policy hoặc resource cụ thể. Khi hết hạn, hệ thống phải nhắc đánh giá, yêu cầu gia hạn hoặc đưa tài nguyên về cấu hình chuẩn theo quy trình. Không nên biến ngoại lệ tạm thời thành cấu hình mặc định không có thời hạn.

## 13. Ví dụ: cấp database từ profile chuẩn

Một nhóm phát triển muốn tạo database cho `orders-api` trong môi trường `staging`. Người dùng chọn `standard`, dung lượng 100 GiB và nhóm sở hữu. IDP xử lý như sau:

1. Xác thực người yêu cầu và kiểm tra quyền đại diện nhóm.
2. Kiểm tra schema, tên database và môi trường.
3. Kiểm tra profile `standard` đang được hỗ trợ và dung lượng 100 GiB nằm trong giới hạn.
4. Kiểm tra quota, cost center và policy của môi trường `staging`.
5. Lấy cấu hình nền tảng: subnet riêng, mã hóa, backup, monitoring, owner tag và workload identity.
6. Render cấu hình IaC với phiên bản module đã pin.
7. Chạy policy check trên cấu hình dự kiến trước khi apply.
8. Tạo tài nguyên, lưu trạng thái và liên kết database vào service catalog.
9. Trả thông tin kết quả, cấu hình hiệu lực và request ID.

Ví dụ cấu hình hiệu lực được tóm tắt cho người dùng:

```yaml
database:
  name: orders-db
  environment: staging
  profile: standard
  storageGiB: 100
  encryption: enabled
  network: private
  backup: enabled
  monitoring: enabled
  ownerTeam: team-commerce
  platformModuleVersion: 3.2.1
```

Người dùng có thể thay đổi `storageGiB` trong giới hạn hoặc chọn profile khác nếu policy cho phép. Các thuộc tính encryption, network, backup và monitoring được quản lý bởi nền tảng. Nếu cần public endpoint hoặc tắt backup, người dùng phải đi theo quy trình ngoại lệ và phê duyệt tương ứng.

## 14. Theo dõi chất lượng của hợp đồng cấp phát

Quản lý tham số và cấu hình nền tảng cũng cần được đo lường. Một số chỉ số hữu ích:

- Tỷ lệ yêu cầu bị từ chối do schema hoặc validation.
- Tỷ lệ yêu cầu bị policy từ chối theo loại tham số hoặc môi trường.
- Tỷ lệ cấp phát thành công theo profile và phiên bản module.
- Số lần cấu hình drift và thời gian xử lý.
- Tỷ lệ tài nguyên đáp ứng đầy đủ cấu hình bắt buộc.
- Số ngoại lệ đang hiệu lực, sắp hết hạn hoặc quá hạn.
- Chi phí thực tế theo profile so với dự kiến.
- Số yêu cầu phải nhờ nhóm nền tảng điều chỉnh thủ công.

Tỷ lệ validation lỗi cao có thể cho thấy schema hoặc hướng dẫn chưa rõ. Drift tăng có thể phản ánh giao diện không đáp ứng nhu cầu hoặc quyền thay đổi ngoài IDP quá rộng. Ngoại lệ thường xuyên lặp lại có thể là tín hiệu cần bổ sung profile mới. Dữ liệu đo nên giúp cải thiện hợp đồng và sản phẩm, không chỉ dùng để đếm lỗi người dùng.

## 15. Mẫu rà soát tham số và cấu hình trước khi phát hành

Trước khi công bố một hành động cấp phát, nhóm nền tảng có thể dùng mẫu sau:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Mục đích | Người dùng đang cố hoàn thành công việc gì? |
| Tham số tùy biến | Những trường nào người dùng được phép chọn và trong giới hạn nào? |
| Cấu hình bắt buộc | Những thuộc tính nào nền tảng luôn áp dụng? |
| Schema | Kiểu, enum, range, pattern, default và trường không hỗ trợ được xác định ra sao? |
| Profile | Có lựa chọn chuẩn nào giúp người dùng không phải nhập chi tiết kỹ thuật? |
| Policy | Quyền, quota, môi trường, chi phí và ràng buộc bảo mật được kiểm tra thế nào? |
| IaC | Tham số sản phẩm được ánh xạ sang module và phiên bản nào? |
| Secret | Dữ liệu nhạy cảm có dùng secret reference và quyền tối thiểu không? |
| Validation sau render | Cấu hình hạ tầng cuối cùng được kiểm tra bằng cách nào? |
| Drift | Phát hiện, phân loại và xử lý sai lệch ra sao? |
| Ngoại lệ | Ai phê duyệt, ngoại lệ có thời hạn và cách thu hồi thế nào? |
| Quan sát | Có thể truy vết request, cấu hình hiệu lực, profile và module version không? |

Quản lý rõ tham số tùy biến và cấu hình nền tảng giúp IDP vừa linh hoạt vừa giữ được chuẩn vận hành. Khi người dùng chọn trong một hợp đồng minh bạch, còn nền tảng kiểm soát các thuộc tính bắt buộc qua policy và IaC đã phiên bản hóa, việc cấp phát trở nên dễ hiểu, có thể lặp lại và có thể kiểm toán. Đây là nền tảng để lập trình viên tự phục vụ mà không làm suy yếu các tiêu chuẩn chung của tổ chức.
