# Kiểm tra dữ liệu và phản hồi lỗi tại đúng bước người dùng cần xử lý

## 1. Vì sao thời điểm kiểm tra và cách báo lỗi quan trọng?

Giao diện tự phục vụ của Internal Developer Platform (IDP) cho phép lập trình viên tạo dịch vụ, yêu cầu tài nguyên và triển khai qua portal, CLI hoặc API. Trong những hành trình này, người dùng nhập metadata, chọn template, khai báo môi trường, chọn resource profile và gửi yêu cầu để workflow thực hiện nhiều bước phía sau.

Một dữ liệu sai có thể khiến yêu cầu thất bại ngay khi gửi, sau vài phút provisioning hoặc thậm chí sau khi tài nguyên đã được tạo một phần. Nếu hệ thống chỉ báo lỗi chung ở cuối quy trình, người dùng phải tự đoán trường nào sai, quay lại nhiều bước hoặc nhờ đội nền tảng hỗ trợ. Nếu kiểm tra quá sớm hoặc quá nhiều, giao diện lại gây gián đoạn khi người dùng chưa nhập đủ thông tin.

**Validation tốt kiểm tra thông tin tại thời điểm có đủ ngữ cảnh để đưa ra kết luận đáng tin cậy; phản hồi lỗi tốt chỉ rõ vấn đề, vị trí cần xử lý và bước tiếp theo.** Mục tiêu là giúp người dùng hoàn thành công việc tự phục vụ an toàn, có thể dự đoán và ít phải làm lại.

## 2. Các lớp kiểm tra dữ liệu trong IDP

Không phải mọi quy tắc đều có thể kiểm tra tại cùng một nơi. Một giao diện tốt kết hợp nhiều lớp validation, mỗi lớp chịu trách nhiệm cho loại thông tin phù hợp.

| Lớp kiểm tra | Nội dung | Thời điểm phù hợp | Ví dụ |
|---|---|---|---|
| Cú pháp và định dạng | Kiểu dữ liệu, trường bắt buộc, độ dài, pattern | Khi nhập hoặc khi gửi form | Tên service chỉ dùng chữ thường, số và dấu gạch ngang |
| Ngữ nghĩa của trường | Giá trị có tồn tại và phù hợp với miền nghiệp vụ không | Khi người dùng chọn hoặc trước khi gửi | Runtime version có trong danh sách được hỗ trợ |
| Quan hệ giữa các trường | Các lựa chọn có tương thích với nhau không | Khi đủ các trường liên quan | Profile production yêu cầu phân loại dữ liệu và owner hợp lệ |
| Danh tính và quyền | Người dùng có được thực hiện hành động này không | Khi tải lựa chọn và kiểm tra lại trước hành động | Chỉ nhóm được phép mới tạo môi trường production |
| Chính sách và hạn mức | Yêu cầu có đáp ứng guardrails, quota và điều kiện tổ chức không | Khi gửi và ngay trước cấp phát | Resource profile không vượt quota của nhóm |
| Khả năng đáp ứng của hệ thống nguồn | Tài nguyên hoặc dependency có thể được cấp hay không | Khi thực thi workflow | Vùng cloud còn quota hoặc database service đang sẵn sàng |
| Trạng thái vận hành | Tài nguyên sau khi tạo có đạt trạng thái mong muốn không | Sau triển khai và trong quá trình vận hành | Health check đạt, endpoint sẵn sàng và policy được duy trì |

Kiểm tra phía client giúp phản hồi nhanh, nhưng không phải ranh giới bảo mật. API phía server luôn phải xác thực lại dữ liệu, quyền và policy vì request có thể đến từ CLI, script hoặc client không đáng tin cậy.

## 3. Chọn đúng thời điểm để kiểm tra

### 3.1. Khi người dùng nhập dữ liệu

Kiểm tra ngay những quy tắc đơn giản, độc lập và có thể giải thích mà không cần gọi hệ thống khác: trường bắt buộc, kiểu dữ liệu, độ dài, định dạng hoặc giới hạn ký tự. Ví dụ, nếu tên dịch vụ có ký tự không hợp lệ, giao diện có thể báo sau khi người dùng rời trường hoặc sau một khoảng dừng ngắn khi nhập.

Không nên hiển thị lỗi ngay khi form vừa mở nếu người dùng chưa có cơ hội nhập dữ liệu. Trạng thái ban đầu nên trung tính; validation hiển thị sau tương tác hoặc khi người dùng gửi form.

### 3.2. Khi người dùng rời trường hoặc thay đổi lựa chọn

Với trường cần kiểm tra sau khi nhập xong, có thể validate khi blur. Với lựa chọn ảnh hưởng tới trường khác, hãy cập nhật các lựa chọn phụ thuộc và kiểm tra lại phần liên quan.

Ví dụ, khi người dùng chọn môi trường `production`, giao diện có thể hiển thị yêu cầu về owner, phân loại dữ liệu, backup profile và quyền phê duyệt. Khi họ đổi sang `development`, một số yêu cầu khác có thể được áp dụng. Không nên giữ lỗi cũ nếu người dùng đã thay đổi dữ liệu khiến lỗi không còn đúng.

### 3.3. Khi gửi form

Khi người dùng nhấn gửi, server cần kiểm tra toàn bộ request theo schema, quy tắc nghiệp vụ, quyền và policy hiện hành. Đây là thời điểm phù hợp để kiểm tra các điều kiện liên trường hoặc dữ liệu có thể đã thay đổi kể từ lúc form được tải.

Nếu có lỗi, giữ lại các giá trị hợp lệ để người dùng chỉ sửa phần cần thiết. Đưa con trỏ hoặc focus tới lỗi đầu tiên khi phù hợp, đồng thời hiển thị bản tóm tắt lỗi ở đầu form nếu có nhiều lỗi.

### 3.4. Trước thao tác quan trọng

Một số điều kiện cần được kiểm tra lại ngay trước khi thực hiện hành động có tác động, như cấp tài nguyên, thay đổi quyền hoặc triển khai production. Quota, membership, trạng thái phê duyệt và policy có thể thay đổi trong thời gian người dùng điền form hoặc operation chờ xử lý.

Thông báo cần nêu rõ điều kiện nào vừa thay đổi và người dùng cần làm gì. Ví dụ: “Quota của nhóm đã được sử dụng hết trước khi yêu cầu này được cấp. Hãy giảm resource profile hoặc gửi yêu cầu tăng quota.”

### 3.5. Trong công việc bất đồng bộ và sau khi hoàn tất

Provisioning, build và deployment thường diễn ra sau khi API đã tiếp nhận request. Những lỗi chỉ có thể biết khi workflow gọi hệ thống nguồn cần được gắn với đúng operation và bước thực thi. Giao diện phải phân biệt rõ yêu cầu đã được tiếp nhận, đang xử lý, cần phê duyệt, hoàn tất hay thất bại.

Sau khi tạo tài nguyên, hệ thống còn có thể kiểm tra health, kết nối, backup hoặc trạng thái rollout. Đây là kết quả vận hành của tài nguyên, không phải lỗi nhập form; cần hiển thị ở trang chi tiết dịch vụ hoặc operation phù hợp.

## 4. Phản hồi lỗi tại trường và toàn biểu mẫu

### 4.1. Lỗi gắn với một trường

Đặt thông báo gần trường liên quan để người dùng không phải tìm vị trí cần sửa. Một thông báo tốt thường có ba phần:

1. **Vấn đề:** điều gì không hợp lệ hoặc còn thiếu.
2. **Điều kiện chấp nhận:** giá trị hoặc quy tắc cần đáp ứng.
3. **Cách khắc phục:** hành động cụ thể để tiếp tục.

Ví dụ:

| Thông báo kém hữu ích | Thông báo có thể hành động |
|---|---|
| “Invalid name” | “Tên dịch vụ chỉ được dùng chữ thường, số và dấu gạch ngang; không bắt đầu hoặc kết thúc bằng dấu gạch ngang.” |
| “Owner error” | “Không tìm thấy nhóm `team-commerce-2`. Chọn một nhóm đang hoạt động trong danh sách owner.” |
| “Quota exceeded” | “Profile `large` vượt quota CPU còn lại của nhóm. Chọn `standard` hoặc yêu cầu tăng quota.” |
| “Not allowed” | “Bạn chưa có quyền triển khai vào production. Hãy yêu cầu service owner hoặc người được ủy quyền phê duyệt.” |

Thông báo cần dùng ngôn ngữ quen thuộc với người dùng, tránh mã lỗi nội bộ hoặc stack trace. Nếu có mã tham chiếu để hỗ trợ, đặt mã đó bên cạnh hướng dẫn và cho phép sao chép.

### 4.2. Lỗi toàn biểu mẫu

Một số lỗi không thuộc về một trường riêng, ví dụ request chứa hai lựa chọn xung đột hoặc dịch vụ không còn đủ điều kiện tạo mới. Hiển thị thông báo ở đầu form, giải thích ảnh hưởng và liên kết tới phần cần xem lại.

Nếu có nhiều lỗi, hiển thị danh sách có thể điều hướng tới từng trường. Không chỉ đổi màu viền; cần có nội dung văn bản và trạng thái mà công nghệ hỗ trợ có thể nhận biết.

### 4.3. Lỗi liên quan nhiều trường

Khi quy tắc phụ thuộc nhiều giá trị, thông báo nên giải thích mối quan hệ. Ví dụ: “Môi trường production với dữ liệu confidential yêu cầu profile backup `enhanced`. Hãy đổi backup profile hoặc chọn môi trường phù hợp.”

Đặt thông báo tại nhóm trường liên quan hoặc ở phần form summary và liên kết tới các trường đó. Không gán lỗi tùy tiện cho một trường nếu nguyên nhân nằm ở tổ hợp lựa chọn.

### 4.4. Phân biệt lỗi chặn và cảnh báo

- **Lỗi chặn (error):** yêu cầu không thể tiếp tục vì dữ liệu sai, thiếu quyền hoặc vi phạm policy.
- **Cảnh báo (warning):** người dùng có thể tiếp tục nhưng cần hiểu một tác động đáng kể, chẳng hạn profile lớn làm tăng chi phí.
- **Thông tin (info):** giải thích mặc định, điều kiện hoặc kết quả được áp dụng, không yêu cầu sửa.

Không dùng cảnh báo cho điều kiện bắt buộc vì người dùng có thể bỏ qua. Cũng không dùng lỗi chặn cho thông tin chỉ mang tính khuyến nghị.

## 5. Mẫu phản hồi lỗi thống nhất giữa UI và API

Portal, CLI và các tích hợp khác nên nhận cùng một cấu trúc lỗi có thể phân tích bằng máy. Nội dung hiển thị có thể được diễn đạt phù hợp với từng giao diện, nhưng mã lỗi, trường liên quan và ngữ nghĩa phải nhất quán.

Ví dụ response minh họa:

```json
{
  "type": "https://idp.example/errors/validation",
  "title": "Request validation failed",
  "status": 422,
  "code": "RESOURCE_PROFILE_NOT_ALLOWED",
  "detail": "The selected profile is not available for this environment.",
  "errors": [
    {
      "field": "resourceProfile",
      "code": "PROFILE_ENVIRONMENT_MISMATCH",
      "message": "Profile large is not available in production for this service tier.",
      "action": "Choose standard or request an exception."
    }
  ],
  "correlationId": "req-71a92"
}
```

Các trường trong ví dụ là cấu trúc khái niệm. Một hợp đồng lỗi nên quy định:

- HTTP status hoặc trạng thái operation phù hợp.
- Mã lỗi ổn định để client xử lý theo logic.
- Mô tả ngắn, an toàn và có thể hiển thị cho người dùng.
- Danh sách lỗi theo trường hoặc theo bước nếu có nhiều lỗi.
- Hành động khắc phục hoặc hướng dẫn tài liệu khi có thể.
- Correlation ID hoặc request ID để hỗ trợ tra cứu.
- Thông tin retryable hoặc thời điểm thử lại nếu lỗi có tính tạm thời.

Không đưa thông tin nhạy cảm, token, secret, nội dung truy vấn nội bộ hoặc chi tiết hạ tầng có thể giúp vượt qua kiểm soát vào response. Log nội bộ có thể chứa thêm chẩn đoán nhưng phải tuân theo quyền truy cập và chính sách dữ liệu.

## 6. Ví dụ xuyên suốt: tạo dịch vụ qua self-service form

Giả sử lập trình viên tạo dịch vụ API mới qua IDP. Form gồm tên dịch vụ, owner, runtime, môi trường, phân loại dữ liệu và resource profile.

### Bước 1: nhập thông tin cơ bản

Người dùng nhập `order-status-api`. Giao diện kiểm tra định dạng tên và hiển thị ngay nếu có ký tự không hợp lệ. Khi chọn owner, danh sách chỉ hiển thị nhóm mà người dùng có thể chọn theo quyền hiện tại.

### Bước 2: chọn runtime và môi trường

Người dùng chọn runtime `java` và môi trường `production`. Giao diện hiển thị phiên bản runtime được hỗ trợ. Nếu production yêu cầu thêm metadata hoặc phê duyệt, form giải thích ngay tại nhóm trường liên quan.

### Bước 3: chọn phân loại dữ liệu và profile

Người dùng khai báo phân loại dữ liệu `confidential` và chọn resource profile. Giao diện có thể kiểm tra các quy tắc tương thích đã biết. Nếu profile `large` không được hỗ trợ cho tier dịch vụ này, thông báo chỉ rõ lựa chọn hợp lệ hoặc cách yêu cầu ngoại lệ.

### Bước 4: gửi yêu cầu

Server xác thực lại toàn bộ dữ liệu, quyền, policy và quota. Nếu request không hợp lệ, API trả lỗi theo trường và giao diện giữ nguyên các giá trị khác. Nếu hợp lệ, API tiếp nhận operation và trả mã theo dõi.

### Bước 5: theo dõi workflow

Portal hiển thị từng bước: tạo repository, cấp tài nguyên, thiết lập pipeline, kiểm tra bảo mật và triển khai. Nếu provisioning thất bại vì quota của cloud đã hết, lỗi được gắn với bước cấp phát, có correlation ID và hướng xử lý. Người dùng có thể thử lại sau khi điều kiện được khắc phục mà không phải nhập lại toàn bộ form.

```mermaid
flowchart TD
    A[Người dùng nhập form] --> B[Kiểm tra cú pháp tại trường]
    B --> C[Kiểm tra quan hệ và lựa chọn]
    C --> D[Submit request]
    D --> E[Server kiểm tra schema, quyền và policy]
    E -->|Không hợp lệ| F[Trả lỗi gắn với trường hoặc form]
    F --> A
    E -->|Hợp lệ| G[Tiếp nhận operation]
    G --> H[Workflow provisioning và deployment]
    H --> I{Kết quả bước?}
    I -->|Thất bại| J[Thông báo lỗi theo operation và hướng khắc phục]
    I -->|Thành công| K[Hiển thị kết quả và liên kết vận hành]
```

## 7. Giữ lại dữ liệu và giúp người dùng phục hồi sau lỗi

Một lỗi validation không nên buộc người dùng nhập lại toàn bộ thông tin. Giao diện cần giữ các trường hợp lệ, đánh dấu phần cần sửa và tránh làm mất nội dung khi tải lại dữ liệu hoặc chuyển bước.

Với workflow nhiều bước:

- Lưu trạng thái draft hoặc dữ liệu đã xác thực theo quyền và thời hạn phù hợp.
- Cho biết bước nào đã hoàn tất, bước nào thất bại và bước nào đang chờ.
- Phân biệt thao tác có thể retry với thao tác cần sửa request hoặc cần phê duyệt.
- Khi retry, sử dụng operation hoặc request reference phù hợp để tránh tạo tài nguyên trùng.
- Nếu workflow tạo tài nguyên một phần, hiển thị những tài nguyên đã được tạo và kế hoạch tiếp tục hoặc bù trừ.
- Cho phép người dùng quay lại sửa dữ liệu mà không làm mất các lựa chọn không liên quan.

Không nên tự động retry một lỗi do policy, quyền hoặc dữ liệu sai. Hãy hướng dẫn người dùng sửa nguyên nhân trước. Với lỗi tạm thời từ hệ thống nguồn, cung cấp thời điểm thử lại hoặc nút retry khi hệ thống đã xác định thao tác đó an toàn.

## 8. Khả năng truy cập và trải nghiệm nhất quán

Phản hồi lỗi phải dùng được với bàn phím, trình đọc màn hình và các chế độ hiển thị khác nhau.

- Không chỉ dùng màu đỏ hoặc biểu tượng để báo lỗi; luôn có nội dung văn bản.
- Gắn nhãn rõ ràng với trường và thông báo tương ứng.
- Khi submit có nhiều lỗi, thông báo tổng hợp cần được công nghệ hỗ trợ nhận biết; có thể đưa focus tới phần tổng hợp hoặc lỗi đầu tiên.
- Giữ thứ tự focus hợp lý khi lỗi xuất hiện động.
- Không làm biến mất thông báo quá nhanh; người dùng cần đủ thời gian đọc và xử lý.
- Dùng từ ngữ cụ thể, tránh chỉ nói “có lỗi” hoặc yêu cầu người dùng liên hệ hỗ trợ mà không cung cấp bước tiếp theo.
- Duy trì cùng ngữ nghĩa lỗi giữa portal, CLI và API để tài liệu và hướng dẫn hỗ trợ không mâu thuẫn.

Với tác vụ dài, trạng thái cần được công bố rõ ràng và cập nhật có thể nhận biết. Ví dụ, “Đang cấp database” khác với “Database đã sẵn sàng”; “Đang chờ phê duyệt” cần chỉ ra ai có quyền phê duyệt và nơi thực hiện.

## 9. Bảo mật khi validation và hiển thị lỗi

Validation cũng là một phần của ranh giới bảo vệ. Một số nguyên tắc cần duy trì:

- Kiểm tra phía server mọi dữ liệu có ảnh hưởng tới quyền, tài nguyên hoặc policy, kể cả khi client đã validate.
- Không tiết lộ liệu một tài nguyên nhạy cảm có tồn tại hay không cho người không có quyền tra cứu.
- Không trả stack trace, tên máy nội bộ, địa chỉ private hoặc thông tin credential trong lỗi người dùng nhìn thấy.
- Làm sạch dữ liệu đầu vào trước khi ghi log hoặc đưa vào giao diện để tránh injection và log forging.
- Giới hạn tần suất các thao tác kiểm tra có thể bị lạm dụng, như tra cứu tên hoặc kiểm tra trạng thái tài nguyên.
- Kiểm tra lại quyền ở thời điểm thực thi, vì quyền và policy có thể thay đổi sau khi form được tải.
- Ghi audit cho hành động nhạy cảm và quyết định policy, nhưng không ghi secret hoặc payload không cần thiết.

Thông báo nên đủ cụ thể để người dùng sửa lỗi nhưng không cung cấp chi tiết giúp dò tìm tài nguyên hoặc vượt qua kiểm soát. Nếu cần điều tra sâu, cung cấp correlation ID để đội hỗ trợ tra log nội bộ có phân quyền.

## 10. Kiểm thử chất lượng validation và phản hồi lỗi

Kiểm thử cần bao phủ dữ liệu hợp lệ, dữ liệu sai, quyền khác nhau, thay đổi trạng thái và lỗi từ hệ thống nguồn.

| Nhóm kiểm thử | Trường hợp nên kiểm tra |
|---|---|
| Giá trị biên | Tên ở độ dài tối thiểu/tối đa, quota đúng ngưỡng và vượt ngưỡng |
| Trường bắt buộc | Bỏ trống owner, môi trường hoặc phân loại dữ liệu bắt buộc |
| Quan hệ trường | Tổ hợp runtime, environment, profile và data classification không tương thích |
| Quyền | Người dùng không có quyền, quyền thay đổi sau khi mở form, service owner và approver khác nhau |
| Dữ liệu thay đổi | Owner bị vô hiệu hóa hoặc quota thay đổi giữa lúc nhập và submit |
| Hệ thống nguồn | Timeout, rate limit, quota cloud hết hoặc dependency không sẵn sàng |
| Workflow một phần | Repository tạo thành công nhưng database hoặc deployment thất bại |
| Truy cập | Bàn phím, focus, trình đọc màn hình và thông báo lỗi động |
| Bảo mật | Payload độc hại, dữ liệu nhạy cảm trong response/log và dò tìm tài nguyên |

Đo lường sau khi đưa vào sử dụng cũng quan trọng. Các chỉ số gợi ý:

- Tỷ lệ submit thất bại theo mã lỗi và theo bước.
- Tỷ lệ người dùng sửa lỗi thành công mà không cần hỗ trợ.
- Số lần submit lặp hoặc bỏ dở form.
- Thời gian từ lúc phát hiện lỗi đến khi hoàn tất yêu cầu.
- Tỷ lệ lỗi phát sinh ở client, server, policy và hệ thống nguồn.
- Số ticket hỗ trợ liên quan đến thông báo không rõ hoặc trạng thái không minh bạch.

Nếu một lỗi xuất hiện thường xuyên, đội nền tảng nên xem lại thiết kế form, lựa chọn mặc định, catalog, policy hoặc tài liệu. Không nên chỉ bổ sung thêm thông báo mà không xử lý nguyên nhân khiến người dùng mắc lỗi.

## 11. Những sai lầm thường gặp

- **Chỉ validate ở client:** request có thể bị gọi trực tiếp hoặc sửa đổi. Hãy kiểm tra lại ở server.
- **Chờ đến cuối workflow mới báo lỗi dữ liệu:** người dùng phải chờ lâu và khó tìm nguyên nhân. Hãy kiểm tra sớm những điều kiện có thể xác định.
- **Validate ngay khi form vừa mở:** tạo nhiều lỗi trước khi người dùng có cơ hội nhập. Hãy chọn thời điểm phù hợp với tương tác.
- **Thông báo chỉ có mã lỗi:** người dùng không biết cần sửa gì. Hãy nêu vấn đề, điều kiện và hành động tiếp theo.
- **Chỉ đánh dấu màu:** người dùng có thể không nhận biết lỗi. Hãy dùng nội dung và liên kết rõ ràng.
- **Xóa dữ liệu khi submit thất bại:** buộc người dùng nhập lại. Hãy giữ giá trị hợp lệ và đánh dấu phần cần sửa.
- **Gộp mọi lỗi thành một thông báo chung:** che khuất lỗi theo trường hoặc theo bước. Hãy phân loại và gắn lỗi đúng vị trí.
- **Hiển thị chi tiết nội bộ:** có thể làm lộ thông tin hệ thống. Hãy dùng thông báo an toàn và correlation ID.
- **Retry tự động cả lỗi policy:** không giải quyết được nguyên nhân và có thể gây tải không cần thiết. Hãy phân loại lỗi trước khi retry.

## 12. Kết luận

Giao diện tự phục vụ cần kiểm tra dữ liệu theo nhiều lớp: cú pháp, ngữ nghĩa, quan hệ giữa trường, quyền, policy, khả năng cấp phát và trạng thái vận hành. Kiểm tra đơn giản nên xuất hiện gần nơi người dùng nhập; các điều kiện phụ thuộc hệ thống cần được xác thực phía server hoặc trong workflow; trạng thái sau triển khai cần được theo dõi như một phần vòng đời dịch vụ.

Phản hồi tốt cho biết lỗi nằm ở đâu, vì sao xảy ra và người dùng có thể làm gì tiếp theo. Khi kết hợp hợp đồng lỗi nhất quán, giữ lại dữ liệu hợp lệ, khả năng truy cập, thông báo an toàn và đo lường theo bước, IDP giúp lập trình viên tự giải quyết vấn đề với ít vòng lặp hỗ trợ hơn.
