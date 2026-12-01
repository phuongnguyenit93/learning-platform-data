# Mô tả một hành động tự phục vụ bằng điều kiện, đầu vào và kết quả

Trong Internal Developer Platform (IDP), một hành động tự phục vụ là một khả năng có hợp đồng rõ ràng để lập trình viên yêu cầu nền tảng thực hiện một công việc mà trước đây thường phải gửi phiếu hoặc nhờ nhóm vận hành. Ví dụ, lập trình viên có thể tạo một dịch vụ mới từ template đã được chuẩn hóa, kết nối kho mã nguồn, cấp môi trường phát triển và thiết lập đường dẫn triển khai.

Để hành động này có thể được thực hiện nhất quán, hệ thống cần mô tả ba phần cốt lõi: **điều kiện** xác định ai được yêu cầu và khi nào yêu cầu hợp lệ; **đầu vào** mô tả thông tin mà người dùng hoặc hệ thống phải cung cấp; **kết quả** cho biết nền tảng đã tiếp nhận, thực hiện và tạo ra những gì. Ba phần này tạo thành hợp đồng của hành động. Chúng giúp người dùng biết trước điều gì sẽ xảy ra, đồng thời giúp nền tảng kiểm tra chính sách, tự động hóa quy trình và ghi nhận kết quả.

## 1. Chọn một hành động có phạm vi rõ ràng

Hãy xét hành động **Tạo dịch vụ mới từ template chuẩn**. Người dùng chọn hành động trong service catalog, điền tên dịch vụ, nhóm sở hữu, template và môi trường cần dùng. IDP kiểm tra quyền, dữ liệu đầu vào và chính sách; sau đó tạo kho mã nguồn, cấu hình pipeline, đăng ký dịch vụ vào catalog và khởi tạo tài nguyên cần thiết.

Phạm vi hành động cần được giới hạn đủ rõ để người dùng hiểu họ đang yêu cầu điều gì. “Tạo dịch vụ mới” có thể bao gồm nhiều bước nội bộ, nhưng đối với người dùng đó vẫn là một yêu cầu có điểm bắt đầu và tiêu chí hoàn tất cụ thể. Hành động không nên hứa rằng dịch vụ đã sẵn sàng ngay khi người dùng bấm gửi nếu các bước tạo tài nguyên và triển khai còn chạy bất đồng bộ.

Một mô tả hành động tốt trả lời được các câu hỏi sau:

- Ai có thể thực hiện hành động và cần đáp ứng điều kiện gì?
- Người dùng phải cung cấp dữ liệu nào, dữ liệu nào được lấy từ danh tính hoặc cấu hình nền tảng?
- Nền tảng kiểm tra và thực hiện những bước nào?
- Thành công được xác định bằng trạng thái hoặc tài nguyên cụ thể nào?
- Nếu không thể hoàn tất, người dùng nhận được lỗi và hướng xử lý nào?

## 2. Xác định điều kiện trước khi nhận yêu cầu

Điều kiện là các quy tắc phải đúng để hành động được phép bắt đầu hoặc tiếp tục. Với hành động tạo dịch vụ, điều kiện thường thuộc ba nhóm: danh tính và quyền, tính hợp lệ của yêu cầu, và khả năng đáp ứng của nền tảng.

| Nhóm điều kiện | Ví dụ | Cách nền tảng kiểm tra |
|---|---|---|
| Danh tính | Người dùng đã đăng nhập bằng danh tính tổ chức | Xác thực token hoặc phiên đăng nhập |
| Quyền sở hữu | Người dùng là thành viên của nhóm được chọn | Đối chiếu thành viên nhóm và quyền trên service catalog |
| Quyền hành động | Nhóm được phép tạo dịch vụ trong môi trường yêu cầu | Kiểm tra quyền theo vai trò và phạm vi môi trường |
| Tên định danh | Tên dịch vụ chưa được sử dụng và tuân theo quy ước | Kiểm tra định dạng và tính duy nhất |
| Template | Template còn được hỗ trợ và người dùng có quyền sử dụng | Kiểm tra trạng thái, phiên bản và quyền truy cập template |
| Hạn mức | Nhóm còn quota tài nguyên hoặc ngân sách phù hợp | Đối chiếu quota, chính sách chi phí và tài nguyên hiện có |
| Chính sách | Cấu hình yêu cầu đáp ứng quy định bảo mật và vận hành | Đánh giá policy dưới dạng mã hoặc bộ quy tắc của nền tảng |

Không phải mọi điều kiện đều cần được kiểm tra tại cùng một thời điểm. Một số điều kiện có thể kiểm tra khi hiển thị biểu mẫu, chẳng hạn danh sách template đang được hỗ trợ. Các điều kiện có thể thay đổi như quyền, quota hoặc trạng thái môi trường cần được kiểm tra lại ở phía máy chủ khi xử lý yêu cầu. Việc kiểm tra ở giao diện giúp người dùng sửa lỗi sớm, còn kiểm tra ở phía máy chủ bảo đảm yêu cầu không vượt qua chính sách khi dữ liệu hoặc quyền đã thay đổi.

Nên phân biệt **điều kiện tiên quyết** với **đầu vào**. “Người dùng thuộc nhóm có quyền tạo dịch vụ” là điều kiện; “tên nhóm là `team-commerce`” là đầu vào hoặc ngữ cảnh được hệ thống xác định. Nếu thiếu điều kiện, nền tảng phải từ chối yêu cầu và giải thích nguyên nhân. Không nên âm thầm bỏ qua điều kiện hoặc tự nâng quyền để hoàn tất yêu cầu.

## 3. Thiết kế đầu vào thành một hợp đồng dữ liệu

Đầu vào là dữ liệu cần thiết để nền tảng thực hiện hành động. Mỗi trường nên có tên dễ hiểu, kiểu dữ liệu, yêu cầu bắt buộc hay tùy chọn, quy tắc hợp lệ và nguồn cung cấp. Chỉ yêu cầu người dùng nhập thông tin mà họ có thể biết hoặc quyết định; các giá trị như mã người dùng, thời điểm gửi, request ID và nhóm quyền hiệu lực nên được lấy từ ngữ cảnh đã xác thực.

Ví dụ về đầu vào của hành động tạo dịch vụ:

| Trường | Bắt buộc | Quy tắc hoặc mục đích |
|---|---|---|
| `serviceName` | Có | Chữ thường, số và dấu gạch nối; duy nhất trong phạm vi catalog |
| `description` | Có | Mô tả ngắn về trách nhiệm của dịch vụ |
| `ownerTeam` | Có | Nhóm chịu trách nhiệm vận hành và nhận thông báo |
| `templateId` | Có | Template được chọn từ catalog |
| `templateVersion` | Có | Phiên bản cụ thể để kết quả có thể tái lập |
| `repositoryName` | Có | Tên kho mã nguồn cần tạo; phải tuân theo quy tắc đặt tên |
| `targetEnvironments` | Có | Một hoặc nhiều môi trường được phép, ví dụ `dev` và `staging` |
| `resourceProfile` | Tùy chọn | Cấu hình tài nguyên theo các mức nền tảng hỗ trợ |
| `costCenter` | Theo chính sách | Mã chi phí dùng cho phân bổ và theo dõi ngân sách |

Một yêu cầu API minh họa có thể có dạng sau. Đường dẫn và tên trường chỉ nhằm mô tả cấu trúc của hợp đồng, không đại diện cho một API bắt buộc của mọi IDP.

```http
POST /api/platform/v1/services
Authorization: Bearer <access-token>
Idempotency-Key: 6a6f1c8e-7b6a-4b70-9e5f-1d8a9a7d1234
Content-Type: application/json
```

```json
{
  "serviceName": "orders-api",
  "description": "API xử lý đơn hàng",
  "ownerTeam": "team-commerce",
  "templateId": "http-service",
  "templateVersion": "2.3.0",
  "repositoryName": "orders-api",
  "targetEnvironments": ["dev", "staging"],
  "resourceProfile": "small",
  "costCenter": "CC-042"
}
```

Nền tảng cần xác thực kiểu dữ liệu, trường bắt buộc, giới hạn độ dài, giá trị cho phép và quan hệ giữa các trường. Ví dụ, môi trường `production` có thể yêu cầu phê duyệt bổ sung hoặc một resource profile khác. Các giá trị mặc định phải được công bố để người dùng hiểu cấu hình thực tế sẽ được tạo ra. Với dữ liệu nhạy cảm, biểu mẫu nên nhận tham chiếu đến secret trong hệ thống quản lý bí mật thay vì yêu cầu người dùng gửi mật khẩu hoặc khóa truy cập dạng văn bản.

Đối với API có thể được gọi lại do timeout hoặc lỗi mạng, nên hỗ trợ khóa idempotency. Nếu cùng một người dùng gửi lại cùng một yêu cầu với cùng khóa, nền tảng trả về yêu cầu đã tạo trước đó thay vì tạo thêm kho mã nguồn hoặc tài nguyên trùng lặp. Khóa này cần được ràng buộc với danh tính và nội dung yêu cầu phù hợp; không dùng nó để bỏ qua bước kiểm tra quyền hoặc chính sách.

## 4. Xác định kết quả và trạng thái hoàn tất

Kết quả phải mô tả cả phản hồi ngay sau khi gửi và trạng thái cuối cùng của công việc. Tạo dịch vụ thường gồm nhiều thao tác phụ thuộc nhau, vì vậy API có thể xác nhận đã tiếp nhận yêu cầu trước khi các tài nguyên thực sự sẵn sàng.

Một luồng trạng thái đơn giản có thể gồm:

| Trạng thái | Ý nghĩa đối với người dùng |
|---|---|
| `accepted` | Nền tảng đã tiếp nhận yêu cầu và cấp mã theo dõi |
| `validating` | Nền tảng đang kiểm tra quyền, dữ liệu và chính sách |
| `provisioning` | Nền tảng đang tạo kho mã nguồn, cấu hình và tài nguyên |
| `ready` | Các tiêu chí hoàn tất đã đạt; người dùng có thể bắt đầu sử dụng dịch vụ |
| `rejected` | Yêu cầu không đáp ứng điều kiện hoặc chính sách |
| `failed` | Một bước thực thi gặp lỗi và quy trình không thể tự hoàn tất |

Phản hồi ngay khi tiếp nhận có thể như sau:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
```

```json
{
  "requestId": "req-01J8X4M2K7",
  "status": "accepted",
  "statusUrl": "/api/platform/v1/requests/req-01J8X4M2K7",
  "serviceName": "orders-api",
  "submittedAt": "2026-12-01T02:30:00Z"
}
```

Người dùng có thể dùng `statusUrl` hoặc giao diện portal để theo dõi tiến trình. Khi hoàn tất, kết quả nên cung cấp các liên kết và thông tin đủ để tiếp tục công việc, chẳng hạn URL kho mã nguồn, trang dịch vụ trong catalog, môi trường đã được tạo, trạng thái pipeline và nhóm sở hữu. Nền tảng cũng nên ghi lại phiên bản template, cấu hình thực tế và mã yêu cầu để hỗ trợ kiểm toán và xử lý sự cố.

Điều kiện `ready` cần được định nghĩa bằng tiêu chí kiểm chứng được. Ví dụ, chỉ tạo xong repository chưa có nghĩa dịch vụ đã sẵn sàng nếu pipeline chưa được cấu hình hoặc catalog chưa ghi nhận chủ sở hữu. Ngược lại, nếu hành động chỉ cam kết tạo repository thì không nên kéo dài trạng thái chờ đến khi một lần triển khai production hoàn tất. Tiêu chí phải khớp với lời hứa của hành động trên giao diện.

## 5. Tổ chức quy trình xử lý phía sau hành động

Giao diện tự phục vụ thường chỉ là điểm bắt đầu. Phía sau, một request API hoặc workflow engine điều phối các bước có thứ tự, lưu trạng thái và xử lý lỗi. Một luồng tham khảo cho hành động tạo dịch vụ như sau:

```mermaid
flowchart TD
    A[Người dùng chọn template và nhập thông tin] --> B[IDP xác thực danh tính và quyền]
    B --> C{Điều kiện và dữ liệu hợp lệ?}
    C -- Không --> D[Từ chối và trả lỗi có thể xử lý]
    C -- Có --> E[Tạo request và ghi audit event]
    E --> F[Tạo repository và cấu hình CI/CD]
    F --> G[Cấp tài nguyên theo policy]
    G --> H[Đăng ký dịch vụ vào service catalog]
    H --> I{Các tiêu chí hoàn tất đạt?}
    I -- Có --> J[Đánh dấu ready và thông báo kết quả]
    I -- Không --> K[Đánh dấu failed hoặc chờ xử lý tiếp]
```

Mỗi bước nên có trạng thái, thời gian bắt đầu và kết thúc, kết quả, mã lỗi và mã tương quan (correlation ID). Workflow engine có thể thử lại các thao tác tạm thời thất bại, nhưng chỉ nên retry khi thao tác an toàn để lặp hoặc đã có cơ chế chống tạo trùng. Với thao tác không thể hoàn tác tự động, chẳng hạn cấp một tài nguyên có chi phí, quy trình cần xác định cách bù trừ hoặc chuyển sang trạng thái cần người vận hành xử lý.

Việc thực thi nên dùng danh tính dịch vụ với quyền tối thiểu cần thiết. Người dùng được quyền yêu cầu tạo dịch vụ không đồng nghĩa với việc họ được cấp quyền quản trị trên mọi tài nguyên mà workflow sử dụng. IDP phải kiểm tra chính sách ở ranh giới thực thi và ghi lại ai yêu cầu, hành động nào được chạy, tài nguyên nào được tạo và quyết định chính sách nào đã áp dụng.

## 6. Trả lỗi rõ ràng và hỗ trợ thử lại an toàn

Một hành động tự phục vụ chỉ hữu ích khi người dùng hiểu vì sao yêu cầu không thành công và biết bước tiếp theo. Thông báo lỗi nên chỉ rõ trường hoặc điều kiện có vấn đề, giải thích ngắn gọn và gợi ý cách khắc phục phù hợp với quyền của người dùng.

| Tình huống | Phản hồi phù hợp |
|---|---|
| Thiếu trường hoặc sai định dạng | Nêu tên trường, giá trị mong đợi và cách sửa |
| Chưa đăng nhập hoặc thông tin xác thực hết hạn | Yêu cầu xác thực lại |
| Không có quyền với nhóm hoặc môi trường | Nêu phạm vi quyền còn thiếu và nơi yêu cầu quyền theo quy trình tổ chức |
| Tên dịch vụ đã tồn tại | Báo xung đột và hướng dẫn chọn tên khác hoặc mở dịch vụ hiện có |
| Vượt quota | Hiển thị quota liên quan và hướng xử lý như giảm cấu hình hoặc xin tăng hạn mức |
| Dịch vụ phụ thuộc tạm thời không khả dụng | Giữ mã yêu cầu, trạng thái và cho biết nền tảng sẽ thử lại hay cần thao tác tiếp theo |

Không đưa token, secret, thông tin nội bộ nhạy cảm hoặc chi tiết hạ tầng không cần thiết vào thông báo cho người dùng. Thông tin kỹ thuật chi tiết có thể được ghi trong log có kiểm soát truy cập và liên kết với request ID để nhóm vận hành điều tra.

Khi một bước thất bại, nền tảng cần xác định trạng thái tài nguyên đã tạo trước đó. Nếu workflow đã tạo repository nhưng thất bại khi cấp môi trường, giao diện nên thể hiện rõ phần nào đã hoàn tất, phần nào chưa hoàn tất và liệu có thể tiếp tục từ bước lỗi hay cần dọn dẹp. Không báo `ready` khi chỉ một phần quy trình thành công.

## 7. Đo chất lượng của hành động

IDP cần theo dõi cả độ tin cậy của workflow lẫn trải nghiệm của lập trình viên. Một số chỉ số hữu ích gồm:

- **Tỷ lệ hoàn tất:** số yêu cầu đạt trạng thái `ready` trên tổng số yêu cầu hợp lệ đã tiếp nhận.
- **Thời gian hoàn tất:** thời gian từ lúc tiếp nhận đến khi đạt tiêu chí `ready`, có thể phân tích theo template hoặc môi trường.
- **Tỷ lệ từ chối:** số yêu cầu bị từ chối theo từng điều kiện, giúp phát hiện biểu mẫu khó hiểu hoặc quyền được cấu hình chưa phù hợp.
- **Tỷ lệ lỗi thực thi:** số workflow thất bại theo từng bước phụ thuộc, giúp xác định dịch vụ nền tảng không ổn định.
- **Tỷ lệ phải can thiệp thủ công:** số yêu cầu cần nhóm vận hành xử lý ngoài luồng tự động.

Các chỉ số cần được diễn giải cùng bối cảnh. Tỷ lệ từ chối cao có thể phản ánh chính sách đang hoạt động đúng, nhưng cũng có thể cho thấy người dùng không hiểu điều kiện hoặc portal hiển thị lựa chọn không hợp lệ. Vì vậy, nên kết hợp số liệu vận hành với phản hồi của người dùng, số lần họ phải thử lại và thời gian từ lúc có nhu cầu đến khi bắt đầu phát triển.

## 8. Mẫu ngắn để đặc tả một hành động tự phục vụ

Khi thiết kế một hành động khác, có thể dùng mẫu sau để thống nhất cách mô tả giữa nhóm sản phẩm nền tảng, nhóm bảo mật và nhóm vận hành:

| Thành phần | Nội dung cần ghi |
|---|---|
| Tên hành động | Động từ và đối tượng rõ ràng, ví dụ “Tạo dịch vụ từ template chuẩn” |
| Mục đích | Công việc của lập trình viên được rút ngắn hoặc tự động hóa |
| Người được phép | Vai trò, nhóm sở hữu và phạm vi môi trường |
| Điều kiện | Các quy tắc phải đúng trước hoặc trong khi thực thi |
| Đầu vào | Trường bắt buộc, tùy chọn, kiểu dữ liệu, nguồn và giá trị mặc định |
| Chính sách | Quy tắc bảo mật, quota, chi phí và tiêu chuẩn vận hành được áp dụng |
| Các bước thực hiện | Những thao tác theo thứ tự và các phụ thuộc bên ngoài |
| Kết quả thành công | Trạng thái hoàn tất, tài nguyên được tạo và liên kết để sử dụng |
| Kết quả thất bại | Mã lỗi, phần việc đã hoàn thành, khả năng retry và hướng xử lý |
| Theo dõi | Request ID, audit log, sự kiện, chỉ số và người nhận thông báo |

Một hành động tự phục vụ được đặc tả tốt giúp lập trình viên tự tin gửi yêu cầu vì họ biết điều kiện, dữ liệu cần cung cấp và kết quả có thể nhận được. Với đội ngũ nền tảng, cùng một hợp đồng giúp triển khai workflow có kiểm soát, áp dụng chính sách nhất quán, xử lý lỗi an toàn và cải thiện trải nghiệm dựa trên dữ liệu thực tế.
